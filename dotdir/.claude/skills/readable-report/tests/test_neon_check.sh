#!/usr/bin/env bash
# Tests for scripts/neon-check.sh with a fake agy on PATH. Run it directly (it is executable).
# Each assertion is a condition followed by `check <test> <what>`, which reads the condition's status.
set -u
here=$(cd "$(dirname "$0")" && pwd)
SCRIPT="$here/../scripts/neon-check.sh"
REFS="$here/../references"
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin"
cat > "$T/bin/agy" <<'FAKE'
#!/usr/bin/env bash
prompt= model= sandbox=no
while [ $# -gt 0 ]; do
  case "$1" in
    --print) prompt=$2; shift 2 ;;
    --model) model=$2; shift 2 ;;
    --sandbox) sandbox=yes; shift ;;
    *) shift ;;
  esac
done
printf '%s' "$prompt" > "$FAKE_OUT/prompt.txt"
printf '%s\n%s\n' "$model" "$sandbox" > "$FAKE_OUT/args.txt"
{ pwd; ls -A; } > "$FAKE_OUT/cwd.txt"
case "${FAKE_MODE:-ok}" in
  ok) printf -- '- 『造語』：理由1\n- 『造語2』：理由2\n' ;;
  fail) echo "boom" >&2; exit 1 ;;
  sleep) exec sleep 10 ;;
esac
FAKE
chmod +x "$T/bin/agy"
export PATH="$T/bin:$PATH"

passed=0 failed=0
check() { # call right after a condition: check <test> <what>
  local s=$?
  if [ "$s" -eq 0 ]; then passed=$((passed + 1)); else failed=$((failed + 1)); echo "FAIL $1: $2" >&2; fi
}
fresh() { # new fake-output and log dirs for one test
  export FAKE_OUT="$T/out.$1" NEON_CHECK_LOG_DIR="$T/log.$1" FAKE_MODE=ok
  unset NEON_CHECK_TIMEOUT
  mkdir -p "$FAKE_OUT"
}
run() { out=$("$SCRIPT" "$@" 2>"$T/err"); rc=$?; }
last_log() { tail -1 "$NEON_CHECK_LOG_DIR/$(date +%Y-%m).jsonl" 2>/dev/null; }
write() { printf '%s\n' "$2" > "$T/$1"; }

test_chat_ok() {
  fresh chat_ok; write body.txt "こんにちは"; write user.txt "元気？"
  run --kind chat --text "$T/body.txt" --user "$T/user.txt"
  [ "$rc" -eq 0 ]; check chat_ok "exit 0"
  [ "$out" = "$(printf -- '- 『造語』：理由1\n- 『造語2』：理由2')" ]; check chat_ok "stdout is agy output"
  local p r1; p=$(cat "$FAKE_OUT/prompt.txt" 2>/dev/null); r1=$(head -1 "$REFS/reader.md")
  [[ "$p" == *"$r1"*"## 利用者の発言"*"元気？"*"## 本文"*"こんにちは"* ]]; check chat_ok "prompt order"
  last_log | jq -e '.kind=="chat" and .chars==5 and .flags==2 and .status=="ok" and (.at|endswith("+09:00"))' >/dev/null 2>&1
  check chat_ok "log line"
}

test_doc_html() {
  fresh doc_html; printf '<p>本文</p><script>x</script>\n' > "$T/r.html"
  run --kind doc --text "$T/r.html"
  [ "$rc" -eq 0 ]; check doc_html "exit 0"
  local p; p=$(cat "$FAKE_OUT/prompt.txt" 2>/dev/null)
  [[ "$p" == *"本文"* ]]; check doc_html "body kept"
  [[ "$p" != *"<script>"* ]]; check doc_html "script dropped"
  [[ "$p" != *"## 利用者の発言"* ]]; check doc_html "no user section"
  [[ "$p" == *"$(head -1 "$REFS/prompt-doc.md")"* ]]; check doc_html "doc prompt used"
}

test_default_model() {
  fresh model; write body.txt "こんにちは"; write user.txt "元気？"
  run --kind chat --text "$T/body.txt" --user "$T/user.txt"
  [ "$(cat "$FAKE_OUT/args.txt" 2>/dev/null)" = "$(printf 'Gemini Neon (Medium)\nyes')" ]; check default_model "model and sandbox"
}

test_agy_fail() {
  fresh fail; export FAKE_MODE=fail; write body.txt "文"; write user.txt "問い"
  run --kind chat --text "$T/body.txt" --user "$T/user.txt"
  [ "$rc" -eq 1 ]; check agy_fail "exit 1"
  last_log | jq -e '.status=="fail"' >/dev/null 2>&1; check agy_fail "status fail"
}

test_timeout() {
  fresh timeout; export FAKE_MODE=sleep NEON_CHECK_TIMEOUT=2; write body.txt "文"; write user.txt "問い"
  local start=$SECONDS
  run --kind chat --text "$T/body.txt" --user "$T/user.txt"
  [ "$rc" -eq 1 ]; check timeout "exit 1"
  [ $((SECONDS - start)) -le 5 ]; check timeout "within 5 seconds"
  last_log | jq -e '.status=="fail"' >/dev/null 2>&1; check timeout "status fail"
}

test_arg_errors() {
  fresh args; write body.txt "文"; write user.txt "問い"; : > "$T/empty.txt"
  run --text "$T/body.txt" --user "$T/user.txt";             [ "$rc" -eq 2 ]; check arg_errors "no --kind"
  run --kind mail --text "$T/body.txt" --user "$T/user.txt"; [ "$rc" -eq 2 ]; check arg_errors "bad --kind"
  run --kind chat --text "$T/nope.txt" --user "$T/user.txt"; [ "$rc" -eq 2 ]; check arg_errors "missing --text"
  run --kind chat --text "$T/empty.txt" --user "$T/user.txt"; [ "$rc" -eq 2 ]; check arg_errors "empty --text"
  run --kind chat --text "$T/body.txt";                      [ "$rc" -eq 2 ]; check arg_errors "chat without --user"
  run --kind chat --text;                                    [ "$rc" -eq 2 ]; check arg_errors "flag without value"
  [ ! -e "$FAKE_OUT/prompt.txt" ]; check arg_errors "agy never called"
}

test_shell_chars() {
  fresh shell; local body='値は $(rm -rf x) と `id` と "引用" と 100% と \n'
  printf '%s\n' "$body" > "$T/body.txt"; write user.txt "問い"
  run --kind chat --text "$T/body.txt" --user "$T/user.txt"
  [ "$rc" -eq 0 ]; check shell_chars "exit 0"
  [[ "$(cat "$FAKE_OUT/prompt.txt" 2>/dev/null)" == *"$body" ]]; check shell_chars "body reaches agy unchanged"
}

test_too_long() {
  fresh long; head -c 900001 /dev/zero | tr '\0' 'a' > "$T/long.txt"
  run --kind doc --text "$T/long.txt"
  [ "$rc" -eq 2 ]; check too_long "exit 2"
  [ ! -e "$FAKE_OUT/prompt.txt" ]; check too_long "agy never called"
}

test_log_dir_created() {
  fresh logdir; export NEON_CHECK_LOG_DIR="$T/new/deeper"; write body.txt "文"; write user.txt "問い"
  run --kind chat --text "$T/body.txt" --user "$T/user.txt"
  [ "$rc" -eq 0 ]; check log_dir_created "exit 0"
  [ -s "$T/new/deeper/$(date +%Y-%m).jsonl" ]; check log_dir_created "log file made"
}

test_runs_in_empty_dir() {
  fresh cwd; write body.txt "文"; write user.txt "問い"
  run --kind chat --text "$T/body.txt" --user "$T/user.txt"
  [ -s "$FAKE_OUT/cwd.txt" ] && [ "$(head -1 "$FAKE_OUT/cwd.txt")" != "$PWD" ]; check runs_in_empty_dir "not the caller's dir"
  [ "$(wc -l < "$FAKE_OUT/cwd.txt" 2>/dev/null | tr -d ' ')" = 1 ]; check runs_in_empty_dir "dir is empty"
}

for t in test_chat_ok test_doc_html test_default_model test_agy_fail test_timeout \
         test_arg_errors test_shell_chars test_too_long test_log_dir_created test_runs_in_empty_dir; do
  "$t"
done
echo "passed: $passed  failed: $failed"
[ "$failed" -eq 0 ]
