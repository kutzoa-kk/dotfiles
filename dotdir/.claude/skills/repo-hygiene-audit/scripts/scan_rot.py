#!/usr/bin/env python3
"""Find documentation-rot candidates in a git repository.

Prints a JSON report with these lists:
  broken_links   relative Markdown links whose target does not exist
  missing_code_paths  backticked repo paths that do not exist (only with --code-paths; noisy
                 in docs that describe other projects, so review by hand)
  current_state  lines that describe "the current state" in prose, with the file's last commit age
  stale_files    Markdown files whose last commit is older than --days

Portable (no grep -P, no GNU find); uses git for file lists and dates, so a fresh clone
does not make every file look new.

Usage: python3 scan_rot.py [--root DIR] [--days 90] [--exclude GLOB ...] [--code-paths]
"""
import argparse
import fnmatch
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
CODE_PATH = re.compile(r"`((?:\.{0,2}/)?[\w.-]+(?:/[\w.-]+)+\.[A-Za-z0-9]{1,5})`")
CURRENT = re.compile(
    r"\b(currently|right now|at the moment|as of|we (?:now )?use|we are using|our (?:stack|architecture))\b"
    r"|現在(?:は|の)|今は|いまは|現時点",
    re.I,
)
INLINE_CODE = re.compile(r"`[^`]*`")
FENCE = re.compile(r"^\s*(```|~~~)")


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


def last_commit_days(root: Path, rel: str, now: datetime) -> int | None:
    out = git(root, "log", "-1", "--format=%cI", "--", rel).strip()
    if not out:
        return None
    return (now - datetime.fromisoformat(out)).days


def resolve(md: Path, target: str, root: Path) -> Path:
    target = target.split("#", 1)[0]
    return (root / target.lstrip("/")) if target.startswith("/") else (md.parent / target)


def scan(root: Path, days: int, exclude: list[str], code_paths: bool) -> dict:
    now = datetime.now(timezone.utc)
    files = [f for f in git(root, "ls-files", "*.md", "**/*.md").splitlines()
             if f and not any(fnmatch.fnmatch(f, g) for g in exclude)]
    report = {"root": str(root), "markdown_files": len(set(files)), "broken_links": [],
              "missing_code_paths": [], "current_state": [], "stale_files": []}
    for rel in sorted(set(files)):
        md = root / rel
        if not md.is_file():
            continue
        age = last_commit_days(root, rel, now)
        if age is not None and age > days:
            report["stale_files"].append({"file": rel, "days_since_commit": age})
        in_fence = False
        for no, line in enumerate(md.read_text(errors="ignore").splitlines(), 1):
            if FENCE.match(line):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for target in LINK.findall(INLINE_CODE.sub("", line)):  # notation examples in backticks are not links
                if re.match(r"^[a-z][a-z0-9+.-]*:|^#|^<", target, re.I):
                    continue  # URL, mailto, in-page anchor
                if not resolve(md, target, root).exists():
                    report["broken_links"].append({"file": rel, "line": no, "target": target})
            for target in CODE_PATH.findall(line) if code_paths else []:
                if target.startswith(("~", "$")):
                    continue
                if not (root / target).exists() and not resolve(md, target, root).exists():
                    report["missing_code_paths"].append({"file": rel, "line": no, "target": target})
            if CURRENT.search(line):
                report["current_state"].append(
                    {"file": rel, "line": no, "days_since_commit": age, "text": line.strip()[:160]})
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path.cwd())
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--exclude", nargs="*", default=[], help="glob(s) of Markdown files to skip, e.g. 'docs/archive/*'")
    ap.add_argument("--code-paths", action="store_true", help="also check backticked repo paths")
    args = ap.parse_args()
    try:
        root = Path(git(args.root, "rev-parse", "--show-toplevel").strip())
    except subprocess.CalledProcessError:
        print("not a git repository: " + str(args.root), file=sys.stderr)
        return 2
    json.dump(scan(root, args.days, args.exclude, args.code_paths), sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
