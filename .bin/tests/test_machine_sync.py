"""machine-sync.py を一時フォルダの HOME と偽物の codex・agy で動かす。本物の設定には触らない。"""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest import mock


SCRIPT = Path(__file__).resolve().parents[2] / ".bin/machine-sync.py"

# 偽物の codex・agy。受け取った引数を FAKE_LOG に書き、名前が broken の登録だけ失敗する。
FAKE_CLI = """#!/bin/sh
echo "$(basename "$0") $*" >> "$FAKE_LOG"
case "$*" in *broken*) exit 1;; esac
"""

COMMON = {
    "sharedSkills": ["alpha"],
    "codexConfig": {"features.omit": False, "skills.max": 10000, "skills.layout": "names"},
}


class MachineSyncTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "home"
        self.skills = self.root / "skills"
        self.machines = self.root / "machines"
        self.bin = self.root / "bin"
        self.log = self.root / "log.txt"
        for d in (self.home / ".claude", self.home / ".codex", self.home / ".gemini/config",
                  self.home / ".agents/skills", self.machines, self.bin):
            d.mkdir(parents=True)
        for name in ("alpha", "beta", "docs"):
            (self.skills / name).mkdir(parents=True)
            (self.skills / name / "SKILL.md").write_text("x")
        for name in ("codex", "agy"):
            (self.bin / name).write_text(FAKE_CLI)
            (self.bin / name).chmod(0o755)
        self.tool = self.home / "tool.sh"
        self.tool.write_text("x")
        self.tool.chmod(0o755)
        self.settings = self.home / ".claude/settings.json"
        self.settings.write_text('{"model": "m"}')
        self.config = self.home / ".codex/config.toml"
        self.config.write_text('model = "g"  # keep\n')
        self.shared = self.home / ".agents/skills"
        self.profile = self.home / ".config/dotfiles/profile"
        self.write(COMMON)

    def write(self, common, personal=None, work=None):
        for name, data in (("common", common), ("personal", personal or {}), ("work", work or {})):
            (self.machines / f"{name}.json").write_text(json.dumps(data))

    def run_sync(self, *flags, **extra):
        env = {**{k: v for k, v in os.environ.items() if k != "CODEX_HOME"}, **extra, "HOME": str(self.home), "FAKE_LOG": str(self.log),
               "PATH": f"{self.bin}:/usr/bin:/bin"}
        cmd = [sys.executable, str(SCRIPT), "--machines", str(self.machines), "--skills", str(self.skills), *flags]
        return subprocess.run(cmd, env=env, capture_output=True, text=True, start_new_session=True)

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def snapshot(self):
        return {str(p): (os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else None)
                for p in self.home.rglob("*")}

    def test_requires_profile_on_first_run(self):
        result = self.run_sync("--yes")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PROFILE=personal", result.stderr)

    def test_dry_run_and_unconfirmed_run_write_nothing(self):
        before = self.snapshot()
        for flags in (("--dry-run",), ()):
            result = self.run_sync("--profile", "personal", *flags)
            self.assertIn("alpha", result.stdout)
            self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.calls(), [])

    def test_applies_and_second_run_has_no_diff(self):
        self.write(COMMON, personal={"skillsOff": ["docs"]}, work={"sharedSkills": ["docs"]})
        self.assertEqual(self.run_sync("--profile", "personal", "--yes").returncode, 0)
        self.assertEqual(self.profile.read_text().strip(), "personal")
        self.assertEqual((self.shared / "alpha").resolve(), self.skills / "alpha")
        self.assertFalse((self.shared / "docs").exists())
        self.assertEqual(json.loads(self.settings.read_text()), {"model": "m", "skillOverrides": {"docs": "off"}})
        self.assertIn("差分なし", self.run_sync().stdout)

    def test_work_profile_shares_its_own_skills(self):
        self.write(COMMON, personal={"skillsOff": ["docs"]}, work={"sharedSkills": ["docs"]})
        self.run_sync("--profile", "work", "--yes")
        self.assertTrue((self.shared / "docs").is_symlink())
        self.assertNotIn("skillOverrides", json.loads(self.settings.read_text()))

    def test_skills_off_removes_only_dotfiles_link(self):
        other = self.root / "other"
        other.mkdir()
        (self.shared / "docs").symlink_to(self.skills / "docs")
        (self.shared / "beta").symlink_to(other)
        self.write(COMMON, personal={"skillsOff": ["docs", "beta"]})
        self.run_sync("--profile", "personal", "--yes")
        self.assertFalse((self.shared / "docs").is_symlink())
        self.assertEqual((self.shared / "beta").resolve(), other)
        self.assertTrue((self.skills / "docs/SKILL.md").exists())

    def test_keeps_hand_made_link_and_foreign_skill(self):
        (self.shared / "beta").symlink_to(self.skills / "beta")
        (self.shared / "alpha").mkdir()
        result = self.run_sync("--profile", "personal", "--yes")
        self.assertTrue((self.shared / "beta").is_symlink())
        self.assertFalse((self.shared / "alpha").is_symlink())
        self.assertIn("alpha", result.stdout)

    def test_codex_config_changes_only_listed_keys_and_keeps_symlink(self):
        real = self.root / "real.toml"
        real.write_text('model = "g"  # keep\n\n[features]\nomit = true\nother = 1\n\n[skills.extra]\nmax = 5\n')
        self.config.unlink()
        self.config.symlink_to(real)
        self.run_sync("--profile", "personal", "--yes")
        self.assertTrue(self.config.is_symlink())
        self.assertIn("# keep", real.read_text())
        self.assertEqual(tomllib.loads(real.read_text()), {
            "model": "g", "features": {"omit": False, "other": 1},
            "skills": {"max": 10000, "layout": "names", "extra": {"max": 5}}})

    def test_registers_mcp_with_home_expanded_and_empty_agy_file(self):
        (self.home / ".gemini/config/mcp_config.json").write_text("")
        self.write({"mcp": {"lab": {"command": "~/tool.sh", "args": ["mcp"], "env": {"A": "1"}}}})
        self.run_sync("--profile", "personal", "--yes")
        self.assertEqual(self.calls(), [
            f"codex mcp add lab --env A=1 -- {self.tool} mcp",
            f"agy mcp add --env A=1 lab -- {self.tool} mcp"])

    def test_tools_limits_where_mcp_is_registered(self):
        self.write({"mcp": {"lab": {"command": "~/tool.sh", "tools": ["agy"]}}})
        self.run_sync("--profile", "personal", "--yes")
        self.assertEqual(self.calls(), [f"agy mcp add lab -- {self.tool}"])

    def test_does_not_overwrite_registered_mcp(self):
        self.config.write_text('[mcp_servers.lab]\ncommand = "mine"\n')
        (self.home / ".gemini/config/mcp_config.json").write_text(
            json.dumps({"mcpServers": {"lab": {"command": str(self.tool), "disabled": False}}}))
        self.write({"mcp": {"lab": {"command": "~/tool.sh"}}})
        result = self.run_sync("--profile", "personal", "--yes")
        self.assertEqual(self.calls(), [])
        self.assertIn("内容が違うため変えません: lab（codex）", result.stdout)

    def test_skips_mcp_when_program_is_missing(self):
        self.write({"mcp": {"lab": {"command": "~/missing.sh"}}})
        result = self.run_sync("--profile", "personal", "--yes")
        self.assertEqual(self.calls(), [])
        self.assertIn("missing.sh", result.stdout)

    def test_skips_mcp_when_program_is_not_executable(self):
        self.tool.chmod(0o644)
        self.write({"mcp": {"lab": {"command": "~/tool.sh"}}})
        self.run_sync("--profile", "personal", "--yes")
        self.assertEqual(self.calls(), [])

    def test_uses_codex_home_when_set(self):
        custom = self.root / "codex-home"
        custom.mkdir()
        (custom / "config.toml").write_text('[mcp_servers.lab]\ncommand = "mine"\n')
        self.write({"mcp": {"lab": {"command": "~/tool.sh", "tools": ["codex"]}}})
        self.run_sync("--profile", "personal", "--yes", CODEX_HOME=str(custom))
        self.assertEqual(self.calls(), [])

    def test_leaves_what_a_person_changed_while_waiting_for_confirmation(self):
        (self.shared / "docs").symlink_to(self.skills / "docs")
        self.write({"mcp": {"lab": {"command": "~/tool.sh", "tools": ["codex"]}}}, personal={"skillsOff": ["docs"]})
        env = {"HOME": str(self.home), "FAKE_LOG": str(self.log), "PATH": f"{self.bin}:/usr/bin:/bin"}
        with mock.patch.dict(os.environ, env):
            os.environ.pop("CODEX_HOME", None)
            spec = importlib.util.spec_from_file_location("machine_sync", SCRIPT)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            actions, _ = module.plan(module.load_wanted(self.machines, "personal"), "personal", self.skills)
            (self.shared / "docs").unlink()
            (self.shared / "docs").write_text("mine")
            self.config.write_text('[mcp_servers.lab]\ncommand = "mine"\n')
            with mock.patch("builtins.print"):
                self.assertEqual(module.apply(actions), 2)
        self.assertEqual((self.shared / "docs").read_text(), "mine")
        self.assertEqual(self.calls(), [])

    def notices(self, then=""):
        """本物の .zshrc の末尾の部分だけを読み込み、入力待ちの直前の処理を呼ぶ。"""
        text = (SCRIPT.parents[1] / ".zshrc").read_text()
        rc = self.root / ".zshrc"
        rc.write_text(text[text.index("zmodload -F zsh/stat b:zstat"):])
        (self.root / ".bin").mkdir(exist_ok=True)
        link = self.root / ".bin/machines"
        if not link.exists():
            link.symlink_to(self.machines)
        script = f"source {rc}; _machine_sync_notice; _machine_sync_notice; {then}"
        result = subprocess.run(["/bin/zsh", "-fc", script], env={"HOME": str(self.home), "PATH": "/usr/bin:/bin"},
                                capture_output=True, text=True)
        self.assertEqual(result.stderr, "")
        return result.stdout.splitlines()

    def test_shell_tells_once_until_settings_are_applied(self):
        first = self.notices()
        self.assertEqual(len(first), 1)
        self.assertIn("machine-sync PROFILE=work", first[0])
        self.run_sync("--profile", "work", "--yes")
        self.assertEqual(self.notices(), [])
        future = self.profile.stat().st_mtime + 60
        os.utime(self.machines / "personal.json", (future, future))
        self.assertEqual(self.notices(), [])
        os.utime(self.machines / "common.json", (future, future))
        self.assertEqual(len(self.notices()), 1)
        self.run_sync("--dry-run")
        self.assertEqual(len(self.notices()), 1)
        past = self.profile.stat().st_mtime - 60
        os.utime(self.profile, (past, past))
        os.utime(self.machines / "common.json", (past + 30, past + 30))
        self.assertIn("差分なし", self.run_sync().stdout)
        self.assertEqual(self.notices(), [])

    def test_continues_after_failure_and_returns_nonzero(self):
        self.write({"mcp": {"broken": {"command": "~/tool.sh"}, "lab": {"command": "~/tool.sh"}}})
        result = self.run_sync("--profile", "personal", "--yes")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(self.calls()), 4)


if __name__ == "__main__":
    unittest.main()
