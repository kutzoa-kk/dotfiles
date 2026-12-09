#!/bin/bash
# Claude 環境の月次監査 — env-audit Workflow をヘッドレス実行し docs/reports/ へ保存する
# launchd (com.kkmclab.claude-env-audit) から毎月1日 9:17 に起動される。手動実行も可。
# 導入手順:
#   cp .bin/com.kkmclab.claude-env-audit.plist ~/Library/LaunchAgents/
#   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.kkmclab.claude-env-audit.plist
set -euo pipefail

REPO="$HOME/dotfiles"
DATE="$(date +%Y-%m-%d)"
OUT="docs/reports/env-audit-${DATE}.md"
LOG="/tmp/claude-env-audit-${DATE}.log"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
# GateGuard(ecc) は無人実行では対話応答できないため、公式案内の変数で当スクリプトに限り外す
# （env-audit は読み取り専用監査 + レポート1ファイル保存のみ）
export ECC_DISABLED_HOOKS="pre:bash:gateguard-fact-force,pre:edit-write:gateguard-fact-force"

cd "$REPO"

# 取り込んだスキルと ECC の規則の写しが取得元から遅れていないかを点検する（.bin/skills-upstream.json）。
# gh の認証やネットで失敗しても監査は成功扱いにし、失敗したことだけを残す。
# レポートには取り込み元ごとの1行だけを書き、取り込み元の差分（他人が書いた文）は書かない。
# 下の無人の claude -p が同じリポジトリを読むため、差分に紛れた指示を読ませないようにする。
UP="docs/reports/upstream-check-${DATE}.md"
if UP_TEXT="$(python3 .bin/skills-upstream.py check 2>&1)"; then
  UP_STATUS=ok
  UP_BODY="$(printf '%s\n' "$UP_TEXT" | grep -E '^[A-Za-z0-9._-]+: (変化なし（|取得元が進んでいます [0-9a-f]{12} → [0-9a-f]{12}（)' || true)"
else
  UP_STATUS=failed
  UP_BODY="$(printf '%s\n' "$UP_TEXT" | tail -3)"
fi
printf '# 取り込み元との差分 %s（%s）\n\n差分の中身は make skills-check で見る。手を入れた写しは差分を見て手で反映し、記録の commit を更新する。\n\n```\n%s\n```\n' \
  "$DATE" "$UP_STATUS" "$UP_BODY" >"$UP"
echo "upstream-check ${DATE}: ${UP_STATUS}, 進んでいる取り込み元 $(grep -c '取得元が進んでいます' "$UP" || true) 件 -> $UP"

claude -p "Workflow ツールで名前 'env-audit'、args: { \"date\": \"${DATE}\" } を実行し、返り値の findings を重大度順の日本語 Markdown レポートに整形して ${OUT} に保存してください。保存後、所見の総数と severity 内訳を1行で出力して終了。" \
  --model sonnet \
  --allowedTools "Workflow" "Read" "Write" "Glob" "Grep" "Bash" \
  >"$LOG" 2>&1

# レポートが生成されたことを確認（無ければ非0終了で launchd 側のログに残る）
test -s "$REPO/$OUT"
echo "env-audit ${DATE}: OK -> $OUT"
