# 伝わる報告（readable-report）の導入 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Claude が人に見せる日本語を、送る前に Gemini Neon（agy 経由）に点検させ、Claude が直してから出す仕組みを入れる。

**Architecture:** 点検スクリプト `neon-check.sh` が、本文に点検の指示文と読み手の情報を添えて、空のフォルダで `agy --print --sandbox` に渡し、指摘だけを返す。HTML は `html-text.py` で本文だけにしてから送る。スキル `readable-report` が報告の形と文書の点検手順を決め、決まりのファイル `rules/readable-report.md` が毎回の会話の返事に点検を課す。決まりのファイルは最後に置く。

**Tech Stack:** bash（macOS の `/usr/bin/timeout`）、Python 3 標準ライブラリ（`html.parser`、`unittest`）、agy、jq（確認用）

**Spec:** `docs/superpowers/specs/2026-12-18-readable-report-design.md`（人の判断用は同名の `.html`、回答済みの計画は `docs/superpowers/plans/2026-12-18-readable-report.html`）

## Global Constraints

- 既定のモデル：`Gemini Neon (Medium)`（agy 1.6.1 での名前。それ以前の `Gemini 4 Neon (Medium)` は通らない）。時間切れ：chat 90 秒、doc 300 秒。
- 呼び方：`neon-check.sh --kind chat|doc --text <ファイル> [--user <ファイル>] [--model <名前>]`。
- 終了コード：0＝点検できた、1＝agy の失敗・時間切れ、2＝引数の誤り。
- 標準出力：Neon の指摘をそのまま（1件1行 `- 『該当箇所』：理由`、または「問題なし」）。
- agy には本文を引数で渡す（標準入力は読まない）。空の一時フォルダで `--sandbox` を付けて動かす。
- 記録：`~/.claude/logs/neon-check/YYYY-MM.jsonl` に1回1行 `{"at","kind","chars","sec","flags","status"}`。本文は残さない。`at` は `+09:00` 付きの ISO 8601。`status` は `ok` か `fail`。
- HTML から除くもの：`script`・`style`・`nav`・`button`・`pre`（Mermaid の図の中身）。`figcaption` は残す。
- Neon に送らない：個人情報、患者・被験者の情報、被験者ごとの生データ、顧客の情報、秘密。未発表の研究の結果（論文の数値）は送ってよい。
- 印：送らなかったとき「（外部の点検なし）」、失敗したとき「（Neon の点検に失敗したため未点検）」。
- 報告の HTML の置き場所：`~/claude-reports/<リポジトリ名>/YYYY-MM-DD-<主題>.html`。
- HTML で判断を仰ぐときは、判断ごとに自由記述の欄を置く。
- 文はすべて `japanese-style-guide.md` に従う。
- コミットと push は、本人に頼まれたときだけ行う。各タスクの終わりは差分の確認までにする。
- 自動モードでは `bash …` で始まるコマンドが禁止されている。テストのスクリプトは実行権を付け、パスで直接動かす。
- `dotdir/.claude/skills` と `dotdir/.claude/rules` は `~/.claude` へフォルダごとリンクされている。作った時点で全部の会話に効く。

## Review Focus

- 本文に `$(…)`・バッククォート・引用符・`%` が入っていても、そのまま Neon に届き、シェルに解釈されない（Task 2 のテスト `test_shell_chars`）。
- 空のファイル、存在しないファイル、chat なのに `--user` が無いときは、agy を呼ばずに終了コード 2 で止まる（Task 2 の `test_arg_errors`）。
- 本文と指示文を合わせて 900,000 バイトを超えたら、agy を呼ばずに終了コード 2 で止まる。引数の上限は 1,048,576 バイト（Task 2 の `test_too_long`）。
- 記録のフォルダが無くても作って書き、記録の書き込みに失敗しても点検の結果は返す（Task 2 の `test_log_dir_created`）。
- 入れ子の `script`・文字参照（`&amp;`）・表を含む HTML でも、本文だけが読める順に残る（Task 1 の `test_nested_and_entities`）。

---

## ファイルの構成

| ファイル | 役割 |
|---|---|
| Create `dotdir/.claude/skills/readable-report/scripts/html-text.py` | HTML から点検する本文だけを取り出す |
| Create `dotdir/.claude/skills/readable-report/scripts/neon-check.sh` | 指示文と本文を agy に渡し、指摘を返し、記録を1行書く |
| Create `dotdir/.claude/skills/readable-report/references/prompt-chat.md` | 会話の返事の点検項目と出力形式 |
| Create `dotdir/.claude/skills/readable-report/references/prompt-doc.md` | 文書の点検項目と出力形式 |
| Create `dotdir/.claude/skills/readable-report/references/reader.md` | 本人が知っている名前の一覧 |
| Create `dotdir/.claude/skills/readable-report/tests/test_html_text.py` | html-text.py のテスト |
| Create `dotdir/.claude/skills/readable-report/tests/test_neon_check.sh` | 偽の agy を使った neon-check.sh のテスト |
| Create `dotdir/.claude/skills/readable-report/SKILL.md` | 形の選び方、文書の点検、記録と反映 |
| Modify `dotdir/.claude/skills/html-report-generator/SKILL.md:191-203`（Verifying） | 点検の1行を足す |
| Modify `dotdir/.claude/skills/design-doc/SKILL.md:91-110`（点検） | 点検の1行を足す |
| Modify `dotdir/.claude/skills/html-plan/SKILL.md:110-118`（Steps） | 点検の1行を足す |
| Modify `dotdir/.claude/settings.json` と `~/.claude/settings.json`（`permissions.allow`） | 点検スクリプトを許可の一覧に足す |
| Modify `~/.claude/settings.json`（`autoMode.environment`、稼働中のファイルだけ） | 外部の校正を信頼する1行を足す |
| Create `dotdir/.claude/rules/readable-report.md`（最後） | 毎回の返事に点検を課す決まり |

---

### Task 1: HTML から本文を取り出す html-text.py

**Files:**
- Create: `dotdir/.claude/skills/readable-report/scripts/html-text.py`
- Test: `dotdir/.claude/skills/readable-report/tests/test_html_text.py`

**Interfaces:**
- Produces: `html_to_text(html: str) -> str`（モジュール内の関数）。コマンドとしては `python3 -I html-text.py <ファイル>` で本文を標準出力に書く。終了コード 0。ファイルが読めなければ 2。
- 本文の形：`p`・`li`・`tr`・`h1`〜`h4`・`figcaption`・`br`・`div` の前で改行、`td`・`th` の前に ` | `。空行が3つ以上続けば2つにまとめ、前後の空白を落とす。

- [ ] **Step 1: 失敗するテストを書く**

テストは `importlib` でファイル名 `html-text.py` から読み込む（名前にハイフンがあるため）。

```python
def test_skips_script_style_nav_button_pre(self):
    html = '<nav>目次</nav><p>本文</p><script>var a=1</script><style>p{}</style><button>Respond</button><pre class="mermaid">A-->B</pre>'
    self.assertEqual(html_to_text(html), "本文")

def test_keeps_figcaption_and_breaks(self):
    out = html_to_text('<h2>題</h2><p>一つ目</p><figure><pre class="mermaid">x</pre><figcaption>図の説明</figcaption></figure>')
    self.assertEqual(out.split("\n"), ["題", "一つ目", "図の説明"])

def test_table_cells(self):
    out = html_to_text("<table><tr><th>場面</th><th>形</th></tr><tr><td>報告</td><td>HTML</td></tr></table>")
    self.assertIn("| 場面 | 形", out)
    self.assertIn("| 報告 | HTML", out)

def test_nested_and_entities(self):
    out = html_to_text("<div><script>if(a<b){}</script><p>A &amp; B</p><nav><ul><li>x</li></ul></nav><p>後</p></div>")
    self.assertEqual(out.split("\n"), ["A & B", "後"])

def test_cli_missing_file_exits_2(self):
    r = subprocess.run([sys.executable, "-I", SCRIPT, "/nonexistent.html"], capture_output=True)
    self.assertEqual(r.returncode, 2)
```

- [ ] **Step 2: テストが失敗することを確かめる**

Run: `python3 -m unittest discover -s dotdir/.claude/skills/readable-report/tests -p 'test_html_text.py' -v`
Expected: FAIL（`html-text.py` が無い）

- [ ] **Step 3: `html_to_text(html: str) -> str` を `html-text.py` に書く**

`html.parser.HTMLParser` を継承し、除くタグの中にいる深さを数える。`convert_charrefs=True` のまま使う。`__main__` で引数のファイルを UTF-8 で読み、`OSError` なら標準エラーに理由を書いて終了コード 2。

- [ ] **Step 4: テストが通ることを確かめる**

Run: Step 2 と同じ
Expected: 5 tests OK

- [ ] **Step 5: 実物で確かめる**

Run: `python3 -I dotdir/.claude/skills/readable-report/scripts/html-text.py docs/superpowers/specs/2026-12-18-readable-report-design.html | head -20`
Expected: 見出しと本文の日本語が並び、`<`・`mermaid`・`flowchart` が出ない。

---

### Task 2: 点検スクリプト neon-check.sh と指示文

**Files:**
- Create: `dotdir/.claude/skills/readable-report/scripts/neon-check.sh`（実行権を付ける）
- Create: `dotdir/.claude/skills/readable-report/references/prompt-chat.md`
- Create: `dotdir/.claude/skills/readable-report/references/prompt-doc.md`
- Create: `dotdir/.claude/skills/readable-report/references/reader.md`
- Test: `dotdir/.claude/skills/readable-report/tests/test_neon_check.sh`（実行権を付ける）

**Interfaces:**
- Consumes: Task 1 の `html-text.py`（`--text` が `.html` のとき）
- Produces: Global Constraints のとおりの呼び方・出力・終了コード・記録。テスト用に次の環境変数で既定を上書きできる：`NEON_CHECK_LOG_DIR`（既定 `~/.claude/logs/neon-check`）、`NEON_CHECK_TIMEOUT`（秒。既定は chat 90・doc 300）。
- agy に渡す1つの引数の中身（この順）：`prompt-<kind>.md` の全文 → `reader.md` の全文 → `## 利用者の発言` と `--user` の中身（無ければ見出しごと省く）→ `## 本文` と本文。

- [ ] **Step 1: 指示文と読み手の情報を書く**

`reader.md` は計画の HTML の下書き（主張 1.3）のとおり。

```
読み手：医学研究者で、開発もする人。
次の名前は知っているので、説明なしでも指摘しない：
Claude、Claude Code、Codex、agy、Gemini、Neon、HTML、Markdown、git、GitHub、
スキル、フック、MCP、自動モード、Orca、ECC、dotfiles、dotdir、settings.json、jsonl、
Backlog、InvenTree。
これ以外のスキル名・ファイル名・設定名・略語は知らない前提で読む。
```

`prompt-chat.md` は、次の点検項目と出力形式をこの文のまま書く。

```
あなたは日本語の校正係です。下の「本文」は、AI が利用者に送ろうとしている返事の下書きです。
書き直しはせず、問題のある箇所の指摘だけを返してください。

点検すること：
1. 造語：辞書にも一般の用法にも無い言葉、存在しない物を指す名前。
2. 意味の通らない文：主語と述語が合わない、何を指すか分からない、読み手が知らない前提に頼る。
3. つながりの切れ：前の文と次の文の関係が分からない。
4. 発言との食い違い：「利用者の発言」の問いや指示に答えていない、ずれている。

出力の形：
- 1件1行で「- 『該当箇所』：理由」と書く。該当箇所は本文からそのまま写す。
- 問題が無ければ「問題なし」とだけ書く。
- 前置き・まとめ・書き直した文は書かない。
```

`prompt-doc.md` は同じ形で、冒頭を「AI が利用者に渡す報告・計画・設計書の本文です」に変え、点検項目に「5. 見出しと本文の食い違い：見出しが言うことを本文が述べていない。」を足す。「本文は HTML からタグを除いたもので、表のセルは ` | ` で区切ってある。区切り方や改行の位置は指摘しない。」と1文添える。

- [ ] **Step 2: 偽の agy を使う失敗するテストを書く**

`test_neon_check.sh` は `#!/usr/bin/env bash` と `set -u`。一時フォルダに偽の `agy` を作って `PATH` の先頭に置く。偽の agy は、受け取った `--print` の値を `$FAKE_OUT/prompt.txt` に書き、`$FAKE_MODE` に応じて動く（`ok`：「- 『造語』：理由」を2行出して 0、`fail`：1、`sleep`：10 秒眠る）。各テストは関数で、最後に通った数と落ちた数を出し、1つでも落ちたら終了コード 1。

| テスト | 入力 | 期待 |
|---|---|---|
| `test_chat_ok` | 本文「こんにちは」、発言「元気？」、`FAKE_MODE=ok` | 終了 0。標準出力が偽の agy の2行。prompt.txt に「## 利用者の発言」「元気？」「## 本文」「こんにちは」と reader.md の1行目がこの順で入る。記録の最後の行を jq で読み、`kind=="chat"`・`chars==5`・`flags==2`・`status=="ok"`、`at` が `+09:00` で終わる |
| `test_doc_html` | `<p>本文</p><script>x</script>` の `.html`、`--kind doc`、`--user` なし | 終了 0。prompt.txt に「本文」があり `<script>` と「## 利用者の発言」が無い。prompt-doc.md の1行目が入る |
| `test_default_model` | `test_chat_ok` と同じ | 偽の agy が受け取った `--model` が `Gemini Neon (Medium)`。`--sandbox` も受け取る |
| `test_agy_fail` | `FAKE_MODE=fail` | 終了 1。記録の最後の行が `status=="fail"` |
| `test_timeout` | `FAKE_MODE=sleep`、`NEON_CHECK_TIMEOUT=2` | 5 秒以内に終了 1。`status=="fail"` |
| `test_arg_errors` | `--kind` なし／`--kind mail`／存在しない `--text`／空の `--text`／chat で `--user` なし | どれも終了 2、prompt.txt が作られない |
| `test_shell_chars` | 本文 `` 値は $(rm -rf x) と `id` と "引用" と 100% `` | 終了 0。prompt.txt に本文がそのまま1文字も変わらず入る |
| `test_too_long` | 900,001 バイトの本文 | 終了 2、prompt.txt が作られない |
| `test_log_dir_created` | `NEON_CHECK_LOG_DIR` に存在しないフォルダ | 終了 0。そのフォルダに `YYYY-MM.jsonl` ができる |
| `test_runs_in_empty_dir` | 偽の agy が `pwd` と `ls -A` の結果を `$FAKE_OUT/cwd.txt` に書く | フォルダが今の作業場所と違い、中身が空 |

- [ ] **Step 3: テストが失敗することを確かめる**

Run: `chmod +x dotdir/.claude/skills/readable-report/tests/test_neon_check.sh && dotdir/.claude/skills/readable-report/tests/test_neon_check.sh`
Expected: FAIL（`neon-check.sh` が無い）

- [ ] **Step 4: `neon-check.sh` を書く**

計画の HTML の下書き（主張 1.2.1）の形に従う。決めておくこと：

- `set -euo pipefail`。引数は `while`＋`case` で読む。誤りは標準エラーに日本語の理由を書いて `exit 2`。
- スクリプトの場所は `here=$(cd "$(dirname "$0")" && pwd)`、指示文は `$here/../references/`。
- 本文の字数 `chars` は Python で数える（`python3 -I -c 'import sys;print(len(sys.stdin.read()))'`）。バイト数の上限 900,000 は指示文を足した後の `prompt` で見る。
- agy は `out=$(cd "$tmp" && timeout -k 5 "$limit" agy --print "$prompt" --model "$model" --sandbox 2>"$tmp.err")` で呼ぶ。`$tmp` は `mktemp -d`。終わりに `trap` で消す。
- `flags` は出力のうち `- ` で始まる行の数。
- 記録は `mkdir -p` してから `printf` で1行追記する。追記に失敗しても標準エラーに一言書くだけで、点検の結果は返す。
- 失敗のときは agy の標準エラーの末尾5行を標準エラーに出して `exit 1`。

- [ ] **Step 5: テストが通ることを確かめる**

Run: `chmod +x dotdir/.claude/skills/readable-report/scripts/neon-check.sh && dotdir/.claude/skills/readable-report/tests/test_neon_check.sh`
Expected: 10 件すべて通る、終了 0。

- [ ] **Step 6: 本物の agy で1回確かめる**

本文に「造語の一覧を守って書く。」を含む3文の返事を作業用のフォルダに書き、発言に「どうやって守るの？」を書いて実行する。

Run: `dotdir/.claude/skills/readable-report/scripts/neon-check.sh --kind chat --text <本文> --user <発言>; echo "exit=$?"; tail -1 ~/.claude/logs/neon-check/$(date +%Y-%m).jsonl`
Expected: 90 秒以内に `exit=0`。指摘に『造語の一覧』が入る。記録の最後の行が `status":"ok"`。

---

### Task 3: スキル本体 SKILL.md

**Files:**
- Create: `dotdir/.claude/skills/readable-report/SKILL.md`

**Interfaces:**
- Consumes: Task 2 のスクリプトの呼び方。
- Produces: 3つのスキルと決まりのファイルが指す手順の名前（「readable-report の文書の点検」）。

- [ ] **Step 1: SKILL.md を書く**

フロントマターの `name: readable-report`。`description` は日本語で、トリガー（作業の完了の報告、レポート、人に判断を仰ぐ、計画を渡す）と対象外（サブエージェント・`claude -p`・Orca の作業者、Codex・agy）を書く。本文の節と中身：

1. 形の選び方：計画の HTML の下書き（主張 2.1）の表。「判断の依頼（比べる項目が多い）」の行は「HTML。判断ごとに選択肢と自由記述の欄を置き、答えは会話で受け取る」にする。表の下に報告の置き場所と `open` で開くこと。
2. 文書の点検：作ったら `neon-check.sh --kind doc --text <ファイル> --user <依頼の文のファイル>` を実行し、指摘を読んで Claude が直す。2回まで。採らなかった指摘は理由を会話に書かない。
3. 会話の3行：何をしたか／判断してほしいこと／ファイルの場所。この3行も会話の返事として点検する（決まりのファイルの手順）。
4. 送らない条件と印：Global Constraints のとおり。
5. 直した言い回しの記録：直したら `~/.claude/logs/neon-check/fixes.jsonl` に1行（`at`・`before`・`after`・`reason`）を足す。同じ `before` が2回目になったら、本人に聞かずに `japanese-style-guide.md` の対応表に1行足し、足したことを返事で1文伝える。
6. 守り忘れの数え方：本人に頼まれたら、点検の記録と会話の記録を突き合わせ、点検すべきだった返事のうち点検しなかった数を数える。

- [ ] **Step 2: 読み込めることを確かめる**

Run: `head -5 ~/.claude/skills/readable-report/SKILL.md`
Expected: フロントマターが見え、リンク先から読める。

- [ ] **Step 3: SKILL.md の本文を Neon で点検し、直す**

Run: `dotdir/.claude/skills/readable-report/scripts/neon-check.sh --kind doc --text dotdir/.claude/skills/readable-report/SKILL.md --user <依頼の文>`
Expected: 終了 0。指摘を読み、採るものを直す。

---

### Task 4: 既存の3つのスキルに点検の1行を足す

**Files:**
- Modify: `dotdir/.claude/skills/html-report-generator/SKILL.md`（Verifying の番号付きの一覧の最後に5番目として）
- Modify: `dotdir/.claude/skills/design-doc/SKILL.md`（点検の節の箇条書きの最後）
- Modify: `dotdir/.claude/skills/html-plan/SKILL.md`（Steps の 5 と 6 の間）

**Interfaces:**
- Consumes: Task 3 の「readable-report の文書の点検」。

- [ ] **Step 1: 3か所に1行ずつ足す**

足す文（各ファイルの言語に合わせる）：

- html-report-generator（英語）：`5. Run the readable-report document check on the finished file (\`~/.claude/skills/readable-report/scripts/neon-check.sh --kind doc --text <file> --user <request>\`) and fix what it flags, up to two rounds.`
- design-doc（日本語）：`- 仕上げに readable-report の文書の点検（\`neon-check.sh --kind doc\`）を HTML にかけ、指摘を直す（2回まで）`
- html-plan（英語、番号を振り直す）：`6. **Check the Japanese.** Run the readable-report document check on \`plan.html\` and fix what it flags, up to two rounds. Pack again.` 以降を 7・8 にする。

- [ ] **Step 2: 差分を確かめる**

Run: `git diff --stat dotdir/.claude/skills/html-report-generator dotdir/.claude/skills/design-doc dotdir/.claude/skills/html-plan`
Expected: 3つのスキルのファイル。html-plan は、今回の回答で入れた自由記述の欄の変更（決まり6と `references/blocks.md`）と、この Steps の1行だけ。

---

### Task 5: 許可の一覧と自動モードの説明に足す

**Files:**
- Modify: `dotdir/.claude/settings.json`（`permissions.allow` の最後）
- Modify: `~/.claude/settings.json`（`permissions.allow` の最後、`autoMode.environment` の最後）

**Interfaces:**
- Produces: 許可の行 `"Bash(/Users/kkmac/.claude/skills/readable-report/scripts/neon-check.sh:*)"`。

- [ ] **Step 1: 両方の allow の最後に許可の行を足す**

`docs/settings-ownership.md` のとおり、`permissions` は git が正なので、dotdir 側と稼働中の側の両方を Edit で直す。symlink にしない。`make settings-pull` は使わない。

- [ ] **Step 2: 稼働中のファイルの `autoMode.environment` の最後に1行足す**

計画の HTML の下書き（主張 4.1）の英文をそのまま使う。dotdir 側には足さない（`autoMode` はマシンごと）。

- [ ] **Step 3: 確かめる**

Run: `for f in dotdir/.claude/settings.json ~/.claude/settings.json; do jq -e '.permissions.allow | index("Bash(/Users/kkmac/.claude/skills/readable-report/scripts/neon-check.sh:*)")' "$f"; done; jq -e '.autoMode.environment[-1] | startswith("**Trusted external proofreading**")' ~/.claude/settings.json; jq -e '.autoMode' dotdir/.claude/settings.json`
Expected: 2つの数（位置）、`true`、最後は `null` で終了 1（dotdir 側に autoMode が無い）。

- [ ] **Step 4: 許可を求める画面が出ないことを確かめる**

Run: `~/.claude/skills/readable-report/scripts/neon-check.sh --kind chat --text <短い本文> --user <発言>`
Expected: 許可の確認が出ずに終了 0。

---

### Task 6: 決まりのファイルを置き、この会話で使う（最後）

**Files:**
- Create: `dotdir/.claude/rules/readable-report.md`

**Interfaces:**
- Consumes: Task 2 のスクリプト、Task 3 のスキル、Task 5 の許可。

- [ ] **Step 1: 前のタスクがすべて済んでいることを確かめる**

Run: `dotdir/.claude/skills/readable-report/tests/test_neon_check.sh && python3 -m unittest discover -s dotdir/.claude/skills/readable-report/tests -p 'test_*.py'`
Expected: どちらも通る。

- [ ] **Step 2: 決まりのファイルを書く**

計画の HTML の下書き（主張 1.1）の13行のとおり。手順の行のスクリプトは `~/.claude/skills/readable-report/scripts/neon-check.sh` と完全な場所で書く。

- [ ] **Step 3: この会話の締めの返事で使う**

実装の完了報告を、決まりのとおり下書き→点検→直す→送るの順で出す。記録の最後の行が `kind":"chat"` で増えていることを確かめる。

Run: `tail -2 ~/.claude/logs/neon-check/$(date +%Y-%m).jsonl`
Expected: 締めの返事の点検の行がある。
