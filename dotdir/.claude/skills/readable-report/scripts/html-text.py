#!/usr/bin/env python3
"""Turn an HTML report into the plain text that the Neon check reads.

Drops markup, scripts, styles, navigation, buttons and diagram sources (<pre>),
keeps figure captions, and puts block elements on their own lines.

Usage: python3 -I html-text.py <file.html>   (exit 2 if the file cannot be read)
"""
import re
import sys
from html.parser import HTMLParser

SKIP = frozenset({"script", "style", "nav", "pre", "button", "svg"})  # pre/svg: diagram sources and labels
BREAK = frozenset({"p", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "figcaption", "br", "div",
                   "dt", "dd", "section", "label"})
CELL = frozenset({"td", "th"})


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.out: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in SKIP:
            self.skip += 1
        elif self.skip:
            return
        elif tag in BREAK:
            self.out.append("\n")
        elif tag in CELL:
            self.out.append(" | ")

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP and self.skip:
            self.skip -= 1

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.out.append(data)


def html_to_text(html: str) -> str:
    parser = _Text()
    parser.feed(html)
    parser.close()
    text = "\n".join(line.strip() for line in "".join(parser.out).split("\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("使い方: html-text.py <file.html>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as f:
            html = f.read()
    except OSError as e:
        print(f"html-text.py: ファイルを読めません: {e}", file=sys.stderr)
        return 2
    print(html_to_text(html))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
