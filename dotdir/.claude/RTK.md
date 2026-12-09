# RTK - Rust Token Killer

**Usage**: Token-optimized CLI proxy (60-90% savings on dev operations)

## Meta Commands (always use rtk directly)

```bash
rtk gain              # Show token savings analytics
rtk gain --history    # Show command usage history with savings
rtk discover          # Analyze Claude Code history for missed opportunities
rtk proxy <cmd>       # Execute raw command without filtering (for debugging)
```

## Installation Verification

```bash
rtk --version         # Should show: rtk X.Y.Z
rtk gain              # Should work (not "command not found")
which rtk             # Verify correct binary
```

⚠️ **Name collision**: If `rtk gain` fails, you may have reachingforthejack/rtk (Rust Type Kit) installed instead.

## 自動モードでは自分で rtk を付ける

自動モード以外の会話では、hook（`~/.claude/scripts/rtk-hook-claude.sh`）が `git status` を `rtk git status` のように書き換えます。自動モードの会話では書き換えません。書き換えると、自動の許可の判定が書き換えた後のコマンドを審査できず、判定なしで止まるためです（rtk-ai/rtk#4627、anthropics/claude-code#109300。2026-11-29 時点で未修正）。

そのため、どのモードでも、出力の長いコマンドには自分で頭に `rtk` を付けて打ちます。

- `git status` → `rtk git status`、`cat ファイル` → `rtk read ファイル`
- `uv run pytest` → `uv run rtk pytest`（`uv run` の後ろに付ける）
- つないだコマンドは、それぞれに付ける（`rtk git add x && rtk git commit -m ...`）
- 形が分からないときは `rtk hook check '<コマンド>'` で、書き換えた形を確かめる
- 付け忘れても害はありません。出力が長くなるだけです
