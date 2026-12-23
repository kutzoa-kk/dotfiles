# game-audio Implementation Plan

> **For agentic workers:** この計画は superpowers:executing-plans の形で、主担当が同じ会話で実装する。

**Goal:** 日本語の依頼から、iOS ゲーム用の BGM と効果音のファイルを作るスキルを作る。

**Architecture:** 生成は公式の2つ（`acemusic`、`sa3`）を呼ぶ。`finish.py` が点検・ループ加工・音量合わせ・書き出し・記録を受け持つ。

**Tech Stack:** Python 3.12（uv の単体スクリプト、numpy・soundfile・pyloudnorm）、afconvert、bash

**Spec:** docs/superpowers/specs/2026-12-23-game-audio-design.md

## Global Constraints

- 置き場所は `dotdir/.claude/skills/game-audio/`。モデルと生成した音は git に入れない。
- BGM は -16 LUFS・CAF（AAC 192kbps）、効果音はピーク -1 dB・CAF（16bit PCM）。
- 点検の失敗は 0 以外で終わり、ファイルを書き出さない。既存のファイルは上書きしない（`--force` を除く）。
- コミットはユーザーに頼まれてから行う。

## Review Focus

- 無音の入力：失敗として伝える
- フェードアウトで終わる曲：ループに向かないと警告する
- クロスフェードより短い曲：失敗として伝える
- 同じ名前のファイルがある：上書きせずに止まる
- モノラルの入力：そのまま処理できる

### Task 1: finish.py

**Files:** Create `scripts/finish.py`、Test `scripts/tests/test_finish.py`

**Interfaces（Produces）:**
- `check(x, sr, expect_seconds) -> list[str]`（失敗の理由。空なら合格）
- `make_loop(x, sr, crossfade) -> ndarray`（長さは n - crossfade*sr）
- `trim_silence(x, sr, threshold_db=-50) -> ndarray`
- `normalize_bgm(x, sr, lufs) -> ndarray`、`normalize_sfx(x, peak_db) -> ndarray`
- CLI：`finish.py --kind bgm|sfx --in F --name N --out-dir D --prompt P --seed S --model M [--no-loop] [--crossfade 2] [--expect-seconds N] [--force]`

- [x] 失敗するテストを書く（ループの継ぎ目の段差、長さ、無音、音割れ、音量、上書き、CAF の往復での長さ）
- [x] 失敗を確かめる → 実装する → 通ることを確かめる

### Task 2: make-audio.sh

**Interfaces（Produces）:** `make-audio.sh bgm|sfx --name N --prompt P --seconds S [--count 3] [--seed 1] [--out-dir GameAudio]`。生成して `finish.py` に渡す。どれか1案でも失敗したら 0 以外で終わる。

- [x] 引数の誤り・モデル未導入で止まることを確かめる
- [x] 効果音と BGM を実際に1つずつ作り、長さ・音量・CAF が Apple の再生機能で開けることを確かめる

### Task 3: SKILL.md

- [x] 指示文の作り方、使い方、Swift での鳴らし方、利用条件を書く。リンクを張り、スキルとして見えることを確かめる。
