---
description: 今の会話を分岐し、Orca の同じワークツリーの新しいタブで開く
argument-hint: "[タブの名前]"
allowed-tools: Bash(orca terminal create:*)
---

!`orca terminal create --worktree active --focus --title "分岐 $ARGUMENTS" --command "claude --resume $CLAUDE_CODE_SESSION_ID --fork-session" --json`

上の結果は、今の会話を写した分岐を Orca の新しいタブで開いた結果です。成功していれば「新しいタブで分岐を開きました」と1行だけ伝えてください。失敗していれば、エラーの文をそのまま示してください。ほかの作業はしないでください。
