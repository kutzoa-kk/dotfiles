# Hook Script Template

Copy to `<project>/.claude/scripts/hooks/lint-config-guard.py`. Needs Python 3.11+ (stdlib `tomllib`), no third-party packages.

How it decides: it rebuilds the file as it would look **after** the edit (Edit, MultiEdit or Write) and compares only the protected parts with the current file. Whole-file configs are protected entirely; shared files (`pyproject.toml`, `setup.cfg`, `Cargo.toml`, `package.json`, `tsconfig*.json`) only in their lint/type-check parts, so adding a dependency still goes through. Creating a file that does not exist yet is allowed.

Input contract: JSON on stdin with `tool_name` and `tool_input` (`file_path`, plus `old_string`/`new_string`/`replace_all`, `edits`, or `content`). Blocking: exit 2; stderr is shown to Claude.

```python
#!/usr/bin/env python3
"""PreToolUse guard (matcher: Edit|Write|MultiEdit): stop the agent from loosening lint/type-check configs."""
import configparser
import json
import re
import sys
import tomllib
from pathlib import Path

# Whole-file protection. Lines marked ECC are also covered by ECC's pre:config-protection;
# drop them for a personal ECC setup, keep them for teammates without ECC.
WHOLE_FILES = {
    "mypy.ini", ".mypy.ini", "pyrightconfig.json", ".pylintrc", "pylintrc", ".flake8",
    ".golangci.yml", ".golangci.yaml", ".golangci.toml", ".golangci.json",
    "clippy.toml", ".clippy.toml", "rustfmt.toml", ".rustfmt.toml",
    ".oxlintrc.json", "lefthook.yml", "lefthook.yaml", ".pre-commit-config.yaml",
    # ECC
    "biome.json", "biome.jsonc", "ruff.toml", ".ruff.toml", ".eslintignore", ".prettierignore",
}
WHOLE_PATTERNS = [r"^\.eslintrc(\..+)?$", r"^eslint\.config\.[cm]?[jt]s$",  # ECC
                  r"^\.prettierrc(\..+)?$", r"^prettier\.config\.[cm]?js$"]  # ECC
PROTECTED_DIRS = [".husky"]

PYPROJECT_TOOLS = ["ruff", "mypy", "pyright", "basedpyright", "pylint", "ty"]
SETUP_CFG_SECTIONS = re.compile(r"^(mypy|flake8|pylint)")
PACKAGE_JSON_KEYS = ["eslintConfig", "prettier"]
TSCONFIG_KEYS = re.compile(
    r'"(strict\w*|noImplicit\w+|noUnused\w+|noUncheckedIndexedAccess|exactOptionalPropertyTypes'
    r'|noFallthroughCasesInSwitch|allowUnreachableCode|allowUnusedLabels|skipLibCheck|checkJs)"\s*:\s*\w+')


def after_edit(path: Path, tool: str, ti: dict) -> str | None:
    if tool == "Write":
        return ti.get("content", "")
    text = path.read_text()
    edits = ti.get("edits") if tool == "MultiEdit" else [ti]
    for e in edits or []:
        old, new = e.get("old_string", ""), e.get("new_string", "")
        if not old or old not in text:
            return None  # the edit tool itself will reject this
        text = text.replace(old, new) if e.get("replace_all") else text.replace(old, new, 1)
    return text


def protected_view(name: str, text: str):
    """The part of a shared file this guard protects, or None if the file is not shared."""
    if name == "pyproject.toml":
        tool = tomllib.loads(text).get("tool", {})
        return {k: tool.get(k) for k in PYPROJECT_TOOLS}
    if name == "Cargo.toml":
        d = tomllib.loads(text)
        return [d.get("lints"), d.get("workspace", {}).get("lints")]
    if name == "setup.cfg":
        cp = configparser.ConfigParser(interpolation=None)
        cp.read_string(text)
        return {s: dict(cp[s]) for s in cp.sections() if SETUP_CFG_SECTIONS.match(s)}
    if name == "package.json":
        d = json.loads(text)
        return {k: d.get(k) for k in PACKAGE_JSON_KEYS}
    if re.fullmatch(r"tsconfig(\..+)?\.json", name):
        return sorted(re.sub(r"\s+", "", m.group(0)) for m in TSCONFIG_KEYS.finditer(text))
    return None


def block(path: str, what: str) -> None:
    print(
        f"BLOCKED: {what} in {path}\n"
        "WHY: Loosening lint or type-check settings hides the problem instead of fixing it.\n"
        "FIX: Change the code so the check passes. If the rule itself is wrong for this project,\n"
        "     stop and ask the user; they can edit the config directly.",
        file=sys.stderr,
    )
    sys.exit(2)


def main() -> None:
    data = json.load(sys.stdin)
    tool, ti = data.get("tool_name", ""), data.get("tool_input", {})
    path = Path(ti.get("file_path", ""))
    if not path.name or not path.exists():
        return  # first-time creation is allowed
    name = path.name
    if name in WHOLE_FILES or any(re.match(p, name) for p in WHOLE_PATTERNS) \
            or any(d in path.parts for d in PROTECTED_DIRS):
        block(str(path), "Editing a protected lint/format/hook config")
    try:
        before = protected_view(name, path.read_text())
        if before is None:
            return
        new_text = after_edit(path, tool, ti)
        if new_text is not None and protected_view(name, new_text) != before:
            block(str(path), "Changing the lint/type-check section")
    except (tomllib.TOMLDecodeError, json.JSONDecodeError, configparser.Error, UnicodeDecodeError):
        return  # cannot judge an unparsable file; the project's own checks will catch it


if __name__ == "__main__":
    main()
```

## Limits

- Only `Edit`, `Write` and `MultiEdit` are seen. A shell command (`sed -i`, `cat >`) bypasses it; ECC's Bash guards or a review step cover that.
- `tsconfig*.json` is compared on the listed strictness keys only, by text, so comments and trailing commas do not matter.
- Tightening a rule is blocked too. That is deliberate: config changes go through the user.
