#!/bin/sh
# RTK の書き換えの hook（PreToolUse・Bash）。自動モードの会話では書き換えない。
# 書き換えると、自動の許可の判定が書き換えた後のコマンドを審査できずに断るため
# （rtk-ai/rtk#4627、anthropics/claude-code#109300。2026-11-29 時点でどちらも未修正）。
# 自動モードの会話は、自分で頭に rtk を付けて打つ（RTK.md）。
# 入力を読めないときは、今までどおり rtk に渡す（書き換えが効かなくなるより、断りが残るほうが害が小さい）。
input=$(cat)
mode=$(printf '%s' "$input" | jq -r '.permission_mode // empty' 2>/dev/null)
if [ "$mode" = "auto" ]; then
  exit 0
fi
printf '%s' "$input" | rtk hook claude
