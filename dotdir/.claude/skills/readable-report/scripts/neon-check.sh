#!/usr/bin/env bash
# neon-check.sh — have Gemini Neon (via agy) flag Japanese that a reader cannot follow.
# Neon only flags; Claude, who knows the context, does the fixing.
#
#   neon-check.sh --kind chat|doc --text <file> [--user <file>] [--model <name>]
#
# stdout: Neon's flags, one per line ("- 『…』：…"), or 「問題なし」.
# exit:   0 checked, 1 agy failed or timed out, 2 bad arguments.
# log:    one JSON line per run in ~/.claude/logs/neon-check/YYYY-MM.jsonl (never the text itself).
# env:    NEON_CHECK_LOG_DIR, NEON_CHECK_TIMEOUT (seconds) override the defaults (used by the tests).
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
refs="$here/../references"
MAX_PROMPT_BYTES=900000   # macOS ARG_MAX is 1048576; leave room for the environment

usage() {
  echo "neon-check.sh: $1" >&2
  echo "使い方: neon-check.sh --kind chat|doc --text <ファイル> [--user <ファイル>] [--model <名前>]" >&2
  exit 2
}

kind="" text="" user="" model="Gemini Neon (Medium)"
while [ $# -gt 0 ]; do
  [ $# -ge 2 ] || usage "$1 に値がありません"
  case "$1" in
    --kind) kind=$2 ;;
    --text) text=$2 ;;
    --user) user=$2 ;;
    --model) model=$2 ;;
    *) usage "知らない引数です: $1" ;;
  esac
  shift 2
done

case "$kind" in
  chat) limit=${NEON_CHECK_TIMEOUT:-90} ;;
  doc) limit=${NEON_CHECK_TIMEOUT:-300} ;;
  *) usage "--kind は chat か doc です" ;;
esac
[ -s "$text" ] || usage "--text のファイルが無いか、空です: $text"
[ -z "$user" ] || [ -s "$user" ] || usage "--user のファイルが無いか、空です: $user"
[ "$kind" = doc ] || [ -n "$user" ] || usage "chat では --user（直前の本人の発言）が要ります"
case "$model" in
  "Gemini Neon ("*")") ;;
  *) usage "--model は Gemini Neon だけです: $model" ;;
esac

# This script runs without a permission prompt and sends text to Google, so only files written
# for the check may go: the session scratchpads, the report folder, and files in a git work tree
# that .gitignore does not exclude. NEON_CHECK_EXTRA_DIRS (colon-separated) is for the tests.
realpath_of() { python3 -I -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$1"; }
allowed_file() {
  local real dir extra
  real=$(realpath_of "$1") || return 1
  case "$real" in
    "/private/tmp/claude-$(id -u)/"* | "$(realpath_of "$HOME")/claude-reports/"*) return 0 ;;
  esac
  while IFS= read -r extra; do
    [ -n "$extra" ] || continue
    case "$real" in "$(realpath_of "$extra")/"*) return 0 ;; esac
  done < <(printf '%s\n' "${NEON_CHECK_EXTRA_DIRS:-}" | tr ':' '\n')
  dir=$(dirname "$real")
  git -C "$dir" rev-parse --show-toplevel >/dev/null 2>&1 || return 1
  ! git -C "$dir" check-ignore -q "$real"
}
allowed_file "$text" || usage "このファイルは外部に送れません（作業用のフォルダ・~/claude-reports・git で管理するファイルだけ）: $text"
[ -z "$user" ] || allowed_file "$user" || usage "このファイルは外部に送れません: $user"

case "$text" in
  *.html | *.htm) body=$(python3 -I "$here/html-text.py" "$text") || usage "HTML から本文を取り出せません: $text" ;;
  *) body=$(cat "$text") ;;
esac
[ -n "$body" ] || usage "本文が空です: $text"

SECRET_RE='-----BEGIN [A-Z ]*PRIVATE KEY-----|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36}|sk-[A-Za-z0-9_-]{20,}|xox[abprs]-[A-Za-z0-9-]{10,}'
if printf '%s\n' "$body" | grep -Eq -- "$SECRET_RE" || { [ -n "$user" ] && grep -Eq -- "$SECRET_RE" "$user"; }; then
  usage "鍵やトークンに見える文字列があるので送りません。取り除いてから点検してください"
fi

prompt="$(cat "$refs/prompt-$kind.md")

$(cat "$refs/reader.md")
"
if [ -n "$user" ]; then
  prompt+="
## 利用者の発言
$(cat "$user")
"
fi
prompt+="
## 本文
$body"

bytes=$(printf '%s' "$prompt" | wc -c | tr -d ' ')
[ "$bytes" -le "$MAX_PROMPT_BYTES" ] || usage "長すぎます（${bytes} バイト。上限 ${MAX_PROMPT_BYTES}）。分けて点検してください"
chars=$(printf '%s' "$body" | python3 -I -c 'import sys; print(len(sys.stdin.read()))')

tmp=$(mktemp -d)   # empty folder: agy has nothing local to read
trap 'rm -rf "$tmp" "$tmp.err"' EXIT

status=ok
start=$(date +%s)
out=$(cd "$tmp" && timeout -k 5 "$limit" agy --print "$prompt" --model "$model" --sandbox 2>"$tmp.err") || status=fail
[ -n "$out" ] || status=fail
sec=$(($(date +%s) - start))
flags=$(printf '%s\n' "$out" | grep -c '^- ' || true)

log_dir=${NEON_CHECK_LOG_DIR:-$HOME/.claude/logs/neon-check}
at=$(date +%Y-%m-%dT%H:%M:%S%z | sed -E 's/([0-9]{2})([0-9]{2})$/\1:\2/')
{
  mkdir -p "$log_dir" &&
    printf '{"at":"%s","kind":"%s","chars":%d,"sec":%d,"flags":%d,"status":"%s"}\n' \
      "$at" "$kind" "$chars" "$sec" "$flags" "$status" >>"$log_dir/$(date +%Y-%m).jsonl"
} 2>/dev/null || echo "neon-check.sh: 記録を書けませんでした（$log_dir）" >&2

if [ "$status" != ok ]; then
  tail -5 "$tmp.err" >&2 || true
  echo "neon-check.sh: agy が失敗したか、${limit} 秒で終わりませんでした" >&2
  exit 1
fi
printf '%s\n' "$out"
