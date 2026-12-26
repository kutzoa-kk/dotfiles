# PC ごとの設定切り替え Implementation Plan

> **For agentic workers:** この計画は superpowers:executing-plans の形で、主担当が同じ会話で実装する。

**Goal:** `make machine-sync` の1つで、PC の種類（個人の Mac／業務 PC）に合うスキル・MCP・Codex のスキル一覧の設定を反映する。

**Architecture:** git の `.bin/machines/common.json` に、`personal.json` か `work.json` を足したものを「あるべき設定」とする。`.bin/machine-sync.py` が今の設定と比べ、差分を見せ、確認の後に書き込む。PC の種類は git の外の `~/.config/dotfiles/profile` に置く。

**Tech Stack:** Python 標準ライブラリだけ（`tomllib` のため 3.11 以上）、unittest、make

**Spec:** docs/superpowers/plans/2026-12-26-machine-profiles.html

## 人の回答（2026-12-26）

- 反映は、`git pull` の後に人がコマンドを実行する。起動時の通知は作らない。
- 業務 PC にも MCP を3つとも入れる。そのため `mcp` は `common.json` に置く。
- `gemini-media` は git に入れる。

## Global Constraints

- 確認の前には、どのファイルも書き換えない（PC の種類の記録も含む）。
- 人が手で足した設定は消さない。外すのは、`skillsOff` に書かれ、dotfiles のスキルを指すリンクだけ。
- 登録済みの MCP は、内容が違っても上書きしない。登録は `codex mcp add` と `agy mcp add` で行う。
- `config.toml` で書き換えるのは `codexConfig` に書いた項目だけ。秘密の情報は `.bin/machines/` に書かない。
- コミットと push は、本人の承認を得てから行う。

## Review Focus

- MCP のプログラムがその PC に無い：登録せずに知らせる（Task 1）
- `config.toml` がリンクである：リンクを残し、実体に書く（Task 1）
- `mcp_config.json` が空のファイルである：何も登録されていないとみなす（Task 1）
- 共有先に同じ名前の別の実体がある：触らずに知らせる（Task 1）
- 1つの登録が失敗する：残りを続け、最後に 0 以外で終わる（Task 1）

### Task 1: 反映するコマンド

**Files:** Create `.bin/machine-sync.py`, `.bin/machines/{common,personal,work}.json`; Test `.bin/tests/test_machine_sync.py`; Modify `Makefile`

**Interfaces:** `make machine-sync [PROFILE=personal|work]`、`python3 .bin/machine-sync.py [--profile P] [--dry-run|--yes] [--machines DIR] [--skills DIR]`。設定の鍵は `sharedSkills`（配列）、`skillsOff`（配列）、`codexConfig`（`節.項目` → 値）、`mcp`（名前 → `command`・`args`・`env`・`tools`。`tools` の既定は `["codex","agy"]`、`~/` はホームに読み替える）。

- [x] テストを書き、`python3 -m unittest discover -s .bin/tests -p 'test_machine_sync.py'` が失敗することを確かめる
- [x] `machine-sync.py` を書き、同じテストが通ることを確かめる
- [x] 3つの JSON を書く。`common.json` の `sharedSkills` は、今 `~/.agents/skills` から dotfiles を指す35個にする
- [x] `Makefile` に `machine-sync` と `test-machine-sync` を足す
- [x] この Mac で `--dry-run --profile personal` を実行し、PC の種類の記録のほかに差分が無いことを確かめる
- [x] 一時フォルダを HOME にして `work` の反映を試し、2回目に差分が無いことを確かめる

### Task 2: gemini-media と手引き

**Files:** Modify `.gitignore`, `README.md`, `docs/settings-ownership.md`, `dotdir/.codex/README.md`, `dotdir/.claude/skills/share-claude-skills/SKILL.md`

- [x] `.gitignore` に `gemini-media` の許可を足し、`git check-ignore` で外れたことを確かめる
- [x] 手でリンクする手順と、`config.toml` へ手で足す手順を、`make machine-sync` の説明に替える
- [x] `make test-machine-sync` と既存のテストを実行し、すべて通ることを確かめる
