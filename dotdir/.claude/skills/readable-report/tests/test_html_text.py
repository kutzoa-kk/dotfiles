"""Tests for scripts/html-text.py (HTML → plain text for the Neon check)."""
import importlib.util
import pathlib
import subprocess
import sys
import unittest

SCRIPT = str(pathlib.Path(__file__).resolve().parent.parent / "scripts" / "html-text.py")


def _load():
    spec = importlib.util.spec_from_file_location("html_text", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class HtmlToTextTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html_to_text = staticmethod(_load().html_to_text)

    def test_skips_script_style_nav_button_pre(self):
        html = ('<nav>目次</nav><p>本文</p><script>var a=1</script><style>p{}</style>'
                '<button>Respond</button><pre class="mermaid">A-->B</pre>')
        self.assertEqual(self.html_to_text(html), "本文")

    def test_keeps_figcaption_and_breaks(self):
        out = self.html_to_text('<h2>題</h2><p>一つ目</p><figure><pre class="mermaid">x</pre>'
                                '<figcaption>図の説明</figcaption></figure>')
        self.assertEqual(out.split("\n"), ["題", "一つ目", "図の説明"])

    def test_table_cells(self):
        out = self.html_to_text("<table><tr><th>場面</th><th>形</th></tr>"
                                "<tr><td>報告</td><td>HTML</td></tr></table>")
        self.assertIn("| 場面 | 形", out)
        self.assertIn("| 報告 | HTML", out)

    def test_nested_and_entities(self):
        out = self.html_to_text("<div><script>if(a<b){}</script><p>A &amp; B</p>"
                                "<nav><ul><li>x</li></ul></nav><p>後</p></div>")
        self.assertEqual(out.split("\n"), ["A & B", "後"])

    def test_skips_svg_text(self):
        out = self.html_to_text('<p>前</p><figure><svg><text>図の文字</text></svg>'
                                '<figcaption>説明</figcaption></figure>')
        self.assertEqual(out.split("\n"), ["前", "説明"])

    def test_more_block_tags_break(self):
        out = self.html_to_text("<dl><dt>作成者</dt><dd>Claude</dd></dl><h5>小見出し</h5>"
                                "<section>次</section><h6>六</h6><label>欄</label>")
        self.assertEqual(out.split("\n"), ["作成者", "Claude", "小見出し", "次", "六", "欄"])

    def test_cli_missing_file_exits_2(self):
        r = subprocess.run([sys.executable, "-I", SCRIPT, "/nonexistent.html"], capture_output=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
