#!/usr/bin/env python3
"""Resolve a file/folder under the Google Drive for desktop mount to its Drive ID and URL.

Usage: drive_link.py <local path> [<local path> ...]
Prints "<id>\t<url>\t<local path>" per path. Exits 1 if any path cannot be resolved.

The mount layout is ~/Library/CloudStorage/GoogleDrive-<account>/{共有ドライブ|Shared drives}/<drive>/...
or .../{マイドライブ|My Drive}/... . The account in the mount name is passed to gog (-a), so
lookups never run against a different signed-in account. Each path segment is looked up by
exact name under its parent, so folders with the same name elsewhere do not cause mismatches.
Newly written files take ~20 s to appear in Drive, so lookups are retried.
"""
import json
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

MOUNT_PREFIX = "GoogleDrive-"
SHARED_ROOTS = {"共有ドライブ", "Shared drives"}
MY_ROOTS = {"マイドライブ", "My Drive"}
RETRY_SECONDS = 10
MAX_WAIT_SECONDS = 120


def gog_json(account: str, args: list[str]) -> dict:
    out = subprocess.run(["gog", "-a", account, *args, "-j"], capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"gog {' '.join(args)} failed: {out.stderr.strip()}")
    return json.loads(out.stdout)


def quote(name: str) -> str:
    return name.replace("\\", "\\\\").replace("'", "\\'")


def shared_drive_id(account: str, name: str) -> str:
    drives = gog_json(account, ["drive", "drives", "--max", "100"]).get("drives", [])
    ids = [d["id"] for d in drives if d.get("name") == name]
    if len(ids) != 1:
        raise RuntimeError(f"shared drive '{name}' matched {len(ids)} drives")
    return ids[0]


def child_id(account: str, parent_id: str, name: str) -> str | None:
    # macOS may return decomposed (NFD) names; Drive usually stores composed (NFC) names.
    for form in dict.fromkeys(unicodedata.normalize(f, name) for f in ("NFC", "NFD")):
        query = f"name = '{quote(form)}' and '{parent_id}' in parents and trashed = false"
        files = gog_json(account, ["drive", "search", query, "--raw-query", "--max", "10"]).get("files", [])
        if len(files) > 1:
            raise RuntimeError(f"'{name}' has {len(files)} items with the same name in one folder")
        if files:
            return files[0]["id"]
    return None


def split_mount(path: Path) -> tuple[str, str, tuple[str, ...]]:
    parts = tuple(unicodedata.normalize("NFC", p) for p in path.parts)
    for i, part in enumerate(parts):
        if part.startswith(MOUNT_PREFIX) and i + 1 < len(parts):
            return part[len(MOUNT_PREFIX):], parts[i + 1], parts[i + 2:]
    raise RuntimeError(f"not under a Google Drive for desktop mount: {path}")


def resolve(account: str, root: str, rest: tuple[str, ...]) -> str:
    if root in SHARED_ROOTS:
        if not rest:
            raise RuntimeError("path must be inside a shared drive")
        current, segments = shared_drive_id(account, rest[0]), rest[1:]
    elif root in MY_ROOTS:
        current, segments = "root", rest
    else:
        raise RuntimeError(f"unknown Drive root folder: {root}")

    for name in segments:
        waited = 0
        found = child_id(account, current, name)
        while found is None and waited < MAX_WAIT_SECONDS:
            time.sleep(RETRY_SECONDS)
            waited += RETRY_SECONDS
            found = child_id(account, current, name)
        if found is None:
            raise RuntimeError(f"'{name}' not found in Drive after {MAX_WAIT_SECONDS}s (not synced yet?)")
        current = found
    return current


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    status = 0
    for raw in argv:
        path = Path(raw).expanduser().resolve()
        try:
            account, root, rest = split_mount(path)
            file_id = resolve(account, root, rest)
            url_out = subprocess.run(
                ["gog", "-a", account, "drive", "url", file_id], capture_output=True, text=True, check=True
            )
            url = url_out.stdout.strip().split("\t")[-1]
            print(f"{file_id}\t{url}\t{path}")
        except (RuntimeError, subprocess.CalledProcessError) as err:
            print(f"error: {path}: {err}", file=sys.stderr)
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
