#!/usr/bin/env python3
"""PC の種類（personal / work）に合うスキル・MCP・Codex の設定を、この PC に反映する。

.bin/machines/common.json に、PC の種類ごとの JSON を足したものを「あるべき設定」とする。
- 先に変更点を表示し、確認の後に書き込む。確認の前には何も書き換えない。
- 人が手で足した設定は消さない。登録済みの MCP は、内容が違っても上書きしない。
- 初回だけ PC の種類を指定する: make machine-sync PROFILE=personal
"""

from __future__ import annotations

import argparse
from functools import partial
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib


REPO_ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()
PROFILES = {"personal": "個人の Mac", "work": "業務 PC"}
PROFILE_FILE = HOME / ".config/dotfiles/profile"
CLAUDE_SETTINGS = HOME / ".claude/settings.json"
SHARED_SKILLS = HOME / ".agents/skills"
CODEX_CONFIG = Path(os.environ.get("CODEX_HOME") or HOME / ".codex") / "config.toml"
AGY_MCP = HOME / ".gemini/config/mcp_config.json"
MCP_TOOLS = ("codex", "agy")


def read_json(path: Path) -> dict:
    """無いファイルと空のファイルは、設定なしとして扱う。"""
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    return json.loads(text) if text.strip() else {}


def read_codex() -> str:
    return CODEX_CONFIG.read_text(encoding="utf-8") if CODEX_CONFIG.exists() else ""


def read_profile(given: str | None) -> str:
    name = given or (PROFILE_FILE.read_text(encoding="utf-8").strip() if PROFILE_FILE.exists() else "")
    if name not in PROFILES:
        raise SystemExit("PC の種類を指定してください: make machine-sync PROFILE=personal（個人の Mac）か PROFILE=work（業務 PC）")
    return name


def load_wanted(machines: Path, profile: str) -> dict:
    common, own = (json.loads((machines / f"{n}.json").read_text(encoding="utf-8")) for n in ("common", profile))
    off = set(common.get("skillsOff", [])) | set(own.get("skillsOff", []))
    shared = set(common.get("sharedSkills", [])) | set(own.get("sharedSkills", []))
    return {
        "off": sorted(off),
        "shared": sorted(shared - off),
        "codex": {**common.get("codexConfig", {}), **own.get("codexConfig", {})},
        "mcp": {**common.get("mcp", {}), **own.get("mcp", {})},
    }


def write_text(path: Path, text: str) -> None:
    """一時ファイル + rename で書く。リンクはリンク先の実体に書き、リンクを残す。"""
    target = path.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".machine-sync.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    if target.exists():
        shutil.copymode(target, tmp)
    os.replace(tmp, target)


def set_toml(text: str, dotted: str, value: object) -> str:
    """[節] の 項目 の行だけを書き換える。無ければ足す。ほかの行と注釈はそのまま残す。"""
    section, key = dotted.rsplit(".", 1)
    line = f"{key} = {json.dumps(value, ensure_ascii=False)}"
    lines = text.splitlines()
    start = next((i for i, s in enumerate(lines) if re.match(rf"\s*\[\s*{re.escape(section)}\s*\]", s)), None)
    if start is None:
        return "\n".join([*lines, *([""] if lines else []), f"[{section}]", line]) + "\n"
    end = next((i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
    found = next((i for i in range(start + 1, end) if re.match(rf"\s*{re.escape(key)}\s*=", lines[i])), None)
    replaced = [*lines[:start + 1], line, *lines[start + 1:]] if found is None else [*lines[:found], line, *lines[found + 1:]]
    return "\n".join(replaced) + "\n"


def toml_get(data: dict, dotted: str) -> object:
    for part in dotted.split("."):
        data = data.get(part) if isinstance(data, dict) else None
    return data


def toml_with(data: dict, dotted: str, value: object) -> dict:
    head, _, rest = dotted.partition(".")
    return {**data, head: toml_with(data.get(head, {}), rest, value) if rest else value}


def write_codex_config(values: dict) -> None:
    text = read_codex()
    expected = tomllib.loads(text)
    for dotted, value in values.items():
        text = set_toml(text, dotted, value)
        expected = toml_with(expected, dotted, value)
    if tomllib.loads(text) != expected:
        raise ValueError(f"{CODEX_CONFIG} の書き方に対応していないため、書き換えませんでした。手で直してください")
    write_text(CODEX_CONFIG, text)


def expand(value: str) -> str:
    return str(HOME / value[2:]) if value.startswith("~/") else value


def mcp_shape(entry: dict) -> dict:
    return {"command": expand(entry.get("command", "")), "args": [expand(a) for a in entry.get("args") or []],
            "env": entry.get("env") or {}}


def mcp_command(tool: str, name: str, entry: dict) -> list[str]:
    env = [part for k, v in entry["env"].items() for part in ("--env", f"{k}={v}")]
    head = [name, *env] if tool == "codex" else [*env, name]
    return [tool, "mcp", "add", *head, "--", entry["command"], *entry["args"]]


def registered_mcp(tool: str) -> dict:
    return tomllib.loads(read_codex()).get("mcp_servers", {}) if tool == "codex" else read_json(AGY_MCP).get("mcpServers", {})


def register_mcp(tool: str, name: str, entry: dict) -> None:
    # どちらの add も同じ名前を上書きするため、実行の直前にもう一度確かめる
    if name in registered_mcp(tool):
        raise ValueError("確認を待つ間に登録されたため、変えませんでした")
    subprocess.run(mcp_command(tool, name, entry), check=True)


def plan_skills(want: dict, skills: Path) -> tuple[list, list]:
    actions, notes = [], []
    overrides = read_json(CLAUDE_SETTINGS).get("skillOverrides", {})
    to_hide = [n for n in want["off"] if overrides.get(n) != "off"]
    if to_hide:
        def hide() -> None:
            settings = read_json(CLAUDE_SETTINGS)
            merged = {**settings.get("skillOverrides", {}), **dict.fromkeys(to_hide, "off")}
            write_text(CLAUDE_SETTINGS, json.dumps({**settings, "skillOverrides": merged}, indent=2, ensure_ascii=False) + "\n")
        actions.append((f"Claude で使わない: {', '.join(to_hide)}", hide))
    for name in sorted(n for n, v in overrides.items() if v == "off" and n not in want["off"]):
        notes.append(f"この PC でだけ無効のスキル（Claude）: {name}")

    def ours(link: Path) -> bool:
        return link.is_symlink() and link.resolve() == (skills / link.name).resolve()

    def unshare(link: Path) -> None:
        if not ours(link):
            raise ValueError("確認を待つ間に別のものに変わったため、外しませんでした")
        link.unlink()

    for name in want["shared"]:
        link, source = SHARED_SKILLS / name, skills / name
        if not (source / "SKILL.md").exists():
            notes.append(f"dotfiles に無いため共有できません: {name}")
        elif ours(link):
            continue
        elif link.is_symlink() or link.exists():
            notes.append(f"別の場所から入れたスキルがあるため変えません: {name}")
        else:
            def share(link: Path = link, source: Path = source) -> None:
                link.parent.mkdir(parents=True, exist_ok=True)
                link.symlink_to(source)
            actions.append((f"Codex・agy に共有: {name}", share))
    for link in sorted(SHARED_SKILLS.iterdir()) if SHARED_SKILLS.is_dir() else []:
        if link.name in want["shared"]:
            continue
        if link.name in want["off"]:
            if ours(link):
                actions.append((f"Codex・agy への共有をやめる: {link.name}", partial(unshare, link)))
            else:
                notes.append(f"別の場所から入れたスキルのため外しません: {link.name}")
        elif ours(link):
            notes.append(f"この PC でだけ共有しているスキル: {link.name}")
    return actions, notes


def plan_codex_config(want: dict) -> tuple[list, list]:
    if not want["codex"]:
        return [], []
    if not shutil.which("codex"):
        return [], ["codex コマンドが無いため、Codex の設定は変えません"]
    current = tomllib.loads(read_codex())
    changed = {k: v for k, v in want["codex"].items() if toml_get(current, k) != v}
    if not changed:
        return [], []
    label = "、".join(f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in changed.items())
    return [(f"Codex のスキル一覧の設定: {label}", lambda: write_codex_config(changed))], []


def plan_mcp(want: dict) -> tuple[list, list]:
    actions, notes = [], []
    if not want["mcp"]:
        return actions, notes
    registered = {tool: registered_mcp(tool) for tool in MCP_TOOLS}
    for tool in MCP_TOOLS:
        entries = {n: mcp_shape(e) for n, e in want["mcp"].items() if tool in e.get("tools", MCP_TOOLS)}
        if entries and not shutil.which(tool):
            notes.append(f"{tool} コマンドが無いため、MCP は登録しません")
            continue
        for name, entry in entries.items():
            if name in registered[tool]:
                if mcp_shape(registered[tool][name]) != entry:
                    notes.append(f"内容が違うため変えません: {name}（{tool}）")
            elif not shutil.which(entry["command"]):
                notes.append(f"プログラムがこの PC で実行できないため登録しません: {name}（{tool}）: {entry['command']}")
            else:
                actions.append((f"{tool} の MCP: {name}", partial(register_mcp, tool, name, entry)))
        for name in sorted(set(registered[tool]) - set(want["mcp"])):
            notes.append(f"この PC にだけある MCP: {name}（{tool}）")
    return actions, notes


def plan(want: dict, profile: str, skills: Path) -> tuple[list, list]:
    """(反映する操作, 表示だけの情報) を返す。操作は (説明, 実行する関数) の組。"""
    recorded = PROFILE_FILE.exists() and PROFILE_FILE.read_text(encoding="utf-8").strip() == profile
    record = [] if recorded else [(f"PC の種類を記録: {profile}", lambda: write_text(PROFILE_FILE, profile + "\n"))]
    parts = [(record, []), plan_skills(want, skills), plan_codex_config(want), plan_mcp(want)]
    return [a for actions, _ in parts for a in actions], [n for _, notes in parts for n in notes]


def confirm() -> bool:
    try:
        with open("/dev/tty", encoding="utf-8") as tty:
            sys.stderr.write("\nこの内容で反映しますか? [y/N]: ")
            sys.stderr.flush()
            return tty.readline().strip().lower() in ("y", "yes")
    except OSError:
        print("確認の入力を受け取れません。--yes を付けて実行してください。")
        return False


def apply(actions: list) -> int:
    failures = 0
    for label, action in actions:
        try:
            action()
            print(f"完了: {label}")
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            print(f"失敗しました: {label}: {error}")
            failures += 1
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--profile", help="PC の種類（personal か work）。初回だけ必要")
    parser.add_argument("--machines", type=Path, default=REPO_ROOT / ".bin/machines", help="設定ファイルのフォルダ（テスト用）")
    parser.add_argument("--skills", type=Path, default=REPO_ROOT / "dotdir/.claude/skills", help="スキルの正本のフォルダ（テスト用）")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="変更点を表示するだけで書き込まない")
    mode.add_argument("--yes", action="store_true", help="確認せずに反映する")
    args = parser.parse_args()

    profile = read_profile(args.profile)
    print(f"この PC の種類: {profile}（{PROFILES[profile]}）")
    actions, notes = plan(load_wanted(args.machines, profile), profile, args.skills)
    for note in notes:
        print(f"[情報] {note}")
    if not actions:
        print("差分なし。設定はすべて反映済みです。")
        if not args.dry_run:
            PROFILE_FILE.touch()
        return 0
    print("\n反映する内容:")
    for label, _ in actions:
        print(f"  - {label}")
    if args.dry_run:
        print("\n[dry-run] 書き込みませんでした。")
        return 0
    if not args.yes and not confirm():
        print("中止しました。")
        return 0
    failures = apply(actions)
    if not failures:
        PROFILE_FILE.touch()  # .zshrc が、設定ファイルのほうが新しいかをこの時刻と比べて知らせる
    print("\nClaude Code・Codex・agy は、新しい会話から反映されます。")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
