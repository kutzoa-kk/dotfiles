"""/understand の設計書モード（server.js --doc）の試験。

本物の Claude は呼ばない。偽の Claude は作り物の会話 ID だけを返す（終了時の後片付けで
実在する会話の記録を消さないため）。サーバーは一時フォルダを作業場所にして起動する。
"""

import json
import os
import re
import stat
import subprocess
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SERVER_JS = REPO / "dotdir" / ".claude" / "skills" / "understand" / "app" / "server.js"
URL_PATTERN = re.compile(r"http://127\.0\.0\.1:(\d+)/\?t=([0-9a-f]+)")
STARTUP_TIMEOUT_SEC = 5
FAKE_SESSION = "00000000-0000-4000-8000-000000000001"
DOC_HTML = "<!doctype html><html><head><title>設計</title></head><body><p>本文</p></body></html>"

FAKE_CLAUDE = f"""#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_CLAUDE_ARGS"], "w") as f:
    json.dump(sys.argv[1:], f)
print(json.dumps({{"result": "答え\\n```mermaid\\nflowchart LR\\n  A --> B\\n```", "session_id": "{FAKE_SESSION}", "is_error": False}}))
"""


def request(port, path, token=None, body=None):
    """(status, headers, body bytes) を返す。"""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Understand-Token"] = token
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, headers=headers,
                                 method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=5) as res:
            return res.status, res.headers, res.read()
    except urllib.error.HTTPError as err:
        with err:
            return err.code, err.headers, err.read()


class DocServerTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name).resolve()
        self.work_dir = root / "work"
        self.design = root / "design"
        self.work_dir.mkdir()
        self.design.mkdir()
        self.doc = self.design / "plan.html"
        self.doc.write_text(DOC_HTML, encoding="utf-8")
        (self.design / "plan.md").write_text("# 正本\n", encoding="utf-8")
        (root / "secret.md").write_text("外の秘密", encoding="utf-8")
        (root / "design-x").mkdir()
        (root / "design-x" / "secret.md").write_text("隣の秘密", encoding="utf-8")
        fake = root / "fake-claude"
        fake.write_text(FAKE_CLAUDE, encoding="utf-8")
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        self.args_file = root / "claude-args.json"
        env = {**os.environ, "UNDERSTAND_CLAUDE_BIN": str(fake), "FAKE_CLAUDE_ARGS": str(self.args_file)}
        self.proc = subprocess.Popen(
            ["node", str(SERVER_JS), "--dir", str(self.work_dir), "--session", "test-session",
             "--cwd", str(self.work_dir), "--doc", str(self.doc), "--port", "0", "--no-open"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
        )
        self.port, self.token = self._wait_url()
        status, _, body = request(self.port, "/api/init", self.token)
        self.assertEqual(status, 200)
        self.init = json.loads(body)
        self.src = self.init["doc"]["src"]
        self.read_token = self.src.split("/")[2]

    def _wait_url(self):
        url_file = self.work_dir / "url.txt"
        deadline = time.time() + STARTUP_TIMEOUT_SEC
        while time.time() < deadline:
            if url_file.exists():
                match = URL_PATTERN.match(url_file.read_text().strip())
                if match:
                    return int(match.group(1)), match.group(2)
            time.sleep(0.05)
        self.proc.kill()
        raise RuntimeError("サーバーが url.txt を書きませんでした")

    def tearDown(self):
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait(timeout=5)
        self._tmp.cleanup()

    def get_file(self, rel):
        return request(self.port, f"/files/{self.read_token}/{rel}")


class DocServeTest(DocServerTestCase):
    def test_root_is_outer_page(self):
        status, headers, body = request(self.port, "/")
        self.assertEqual(status, 200)
        self.assertIn(b"doc-frame.js", body)
        self.assertIn(b'sandbox="allow-scripts"', body)
        # 合言葉つきの URL を、設計書の枠へ参照元として渡さない
        self.assertIn(b'referrerpolicy="no-referrer"', body)
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")

    def test_init_reports_doc(self):
        self.assertEqual(self.init["doc"]["name"], "plan.html")
        self.assertTrue(self.init["doc"]["hasMd"])

    def test_doc_gets_bridge_and_sandbox_csp(self):
        status, headers, body = request(self.port, self.src)
        self.assertEqual(status, 200)
        self.assertIn(b'<head><script src="/doc-bridge.js"></script><title>', body)
        self.assertEqual(headers["Content-Security-Policy"], "sandbox allow-scripts")
        self.assertEqual(self.doc.read_text(encoding="utf-8"), DOC_HTML, "ディスク上の設計書が変わっています")

    def test_sibling_md_served_without_bridge(self):
        status, headers, body = self.get_file("plan.md")
        self.assertEqual(status, 200)
        self.assertEqual(body.decode(), "# 正本\n")
        self.assertTrue(headers["Content-Type"].startswith("text/plain"))

    def test_wrong_read_token(self):
        status, _, _ = request(self.port, f"/files/{'0' * len(self.read_token)}/plan.html")
        self.assertEqual(status, 404)

    def test_api_token_is_not_read_token(self):
        status, _, _ = request(self.port, f"/files/{self.token}/plan.html")
        self.assertEqual(status, 404)

    def test_read_token_cannot_call_api(self):
        status, _, body = request(self.port, "/api/ask", self.read_token, {"action": "question", "anchor": "本文"})
        self.assertEqual(status, 403)
        self.assertFalse(json.loads(body)["ok"])
        self.assertFalse(self.args_file.exists(), "読み取り用の合言葉で Claude が呼ばれました")

    def test_outside_paths_are_refused(self):
        # URL の「..」は Node が先に畳むので、守りの本体はシンボリックリンクで確かめる
        (self.design / "link.md").symlink_to(self.design.parent / "secret.md")
        (self.design / "sibling.md").symlink_to(self.design.parent / "design-x" / "secret.md")
        (self.design / ".hidden.md").write_text("隠し", encoding="utf-8")
        (self.design / "conf.json").write_text("{}", encoding="utf-8")
        for rel in ["../secret.md", "%2e%2e/secret.md", "%2E%2E%2Fsecret.md", "../design-x/secret.md",
                    "link.md", "sibling.md", ".hidden.md", "conf.json", "", "nothing.md"]:
            with self.subTest(rel=rel):
                status, _, body = self.get_file(rel)
                self.assertEqual(status, 404)
                self.assertNotIn("秘密".encode(), body)


class DocAskTest(DocServerTestCase):
    def test_ask_tells_claude_where_the_doc_is(self):
        status, _, body = request(self.port, "/api/ask", self.token, {"action": "question", "anchor": "本文"})
        self.assertEqual(status, 200)
        result = json.loads(body)
        self.assertTrue(result["ok"])
        self.assertIn("```mermaid", result["text"])
        argv = json.loads(self.args_file.read_text())
        system = argv[argv.index("--append-system-prompt") + 1]
        self.assertIn(str(self.doc), system)
        self.assertIn(str(self.design / "plan.md"), system)
        self.assertIn("--fork-session", argv)

    def test_return_writes_confusions(self):
        item = {"type": "question", "anchor": "本文", "question": "なぜ？", "answer": "答え",
                "code": False, "fromSticky": False}
        status, _, _ = request(self.port, "/api/return", self.token, {"text": "直してほしい", "confusions": [item]})
        self.assertEqual(status, 200)
        self.proc.wait(timeout=5)
        self.assertEqual((self.work_dir / "return.md").read_text(), "直してほしい\n")
        self.assertEqual(json.loads((self.work_dir / "confusions.json").read_text()), [item])


class DocOptionTest(unittest.TestCase):
    def run_server(self, *extra):
        with tempfile.TemporaryDirectory() as tmp:
            return subprocess.run(
                ["node", str(SERVER_JS), "--dir", tmp, "--session", "test-session", "--cwd", tmp,
                 "--port", "0", "--no-open", *extra],
                capture_output=True, text=True, timeout=10,
            )

    def test_codex_with_doc_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = Path(tmp) / "a.html"
            doc.write_text(DOC_HTML, encoding="utf-8")
            out = self.run_server("--provider", "codex", "--doc", str(doc))
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("--doc は Claude だけ", out.stderr)

    def test_doc_must_be_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = Path(tmp) / "a.md"
            doc.write_text("# md", encoding="utf-8")
            out = self.run_server("--doc", str(doc))
        self.assertNotEqual(out.returncode, 0)
        self.assertIn(".html のファイル", out.stderr)


if __name__ == "__main__":
    unittest.main()
