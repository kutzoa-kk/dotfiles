# Claude を基準に、Codex と agy の環境をそろえる（2026-12-26）

## 結論

Codex と agy で使える自作スキルを Claude に近づけた。Codex では、共有したスキルの多くが一覧から消えていたので、一覧の見せ方の設定を変えて直した。判断が要るのは、Codex の許可の求め方を自動の審査に固定するかどうかである。ほかに、共有するかを決めていないスキルが3つある（下の表）。

## 変えたこと

| 対象 | 変更 | 元に戻す方法 |
|---|---|---|
| `~/.agents/skills`（Codex と agy の共有先） | リンクを11個追加 | 足したリンクだけを `rm` で消す（実体は消えない） |
| `~/.codex/config.toml` | `[skills]` に `max_context_tokens = 10000`（一覧に使える量の上限）と `catalog_layout = "descriptions_and_names"`（プラグインのスキルを1行にまとめる）、`[features]` に `omit_skill_descriptions = false`（説明文を戻す）を追加 | 足した行を消す |
| `~/.gemini/config/mcp_config.json` | `secondbrain`・`assetfurnace`・`solidcraft` を登録（元は空のファイル） | `agy mcp remove <名前>` |

足したスキル：`backlog-workflow`、`deliverable-storage`、`using-bee`、`backlog-notation`、`adr-authoring`、`domain-modeling`、`grilling`、`game-audio`、`medical-ai-compliance`、`ml-experiment-traceability`、`storytelling-with-data`。最初の2つは、共通の指示書が使うよう求めているのに共有されていなかった。

## Codex のスキル一覧を測った結果

`codex debug prompt-input` で、モデルに渡る一覧を数えた。共有先にあるスキルは44個で、そのうち `understand`（説明を付箋で聞き返すスキル）は人が明示して呼ぶ専用のため、一覧に出ないのが正しい。1行目以外は、12個を足した後の値である（その後 `document-manager` を外したので、今は43個中42個）。「写しで試験」は、本番の設定を変えずに、`config.toml` の写しで測ったもの。説明文は、Codex の既定の設定（`omit_skill_descriptions`）で省かれている。

| 状態 | 一覧の件数 | 説明文が付いた件数 | 共有スキル |
|---|---|---|---|
| 作業前（共有スキル32個） | 315 | 0 | 6 |
| リンクを足しただけ | 317 | 0 | 12 |
| 上限を上げた | 441 | 0 | 43 |
| 上限を上げ、説明文を戻す（写しで試験） | 440 | 440（十数文字で切れる） | 43 |
| 上限を上げ、ECC を7個に絞り、説明文を戻す（写しで試験） | 87 | 87 | 43 |
| 上限を上げ、プラグインを1行にまとめ、説明文を戻す（今の状態） | プラグインは1行ずつ | 共有スキルの全件 | 43 |

ECC は360件あり、一覧の大半を占めていた。今の形では ECC が1行になり、一覧全体は約3万字から約1.8万字に減った。ECC のスキルは1つも止めていない。ただし、個々の ECC のスキル名は一部しか一覧に出ないので、Codex が自分で選ぶ機会は減る可能性がある。

## Codex が許可を何度も求める理由

11〜12月の会話の記録で、許可を求めうる設定で動いた回（1回の依頼と応答を1と数える）を、許可の審査役ごとに数えた。

| 起動の仕方 | 自動の審査 | 人に聞く |
|---|---|---|
| Codex アプリ | 43 | 0 |
| ターミナルの `codex` | 26 | 44 |
| `codex exec` | 5 | 28 |

`config.toml` には審査役の指定（`approvals_reviewer`）が無い。ターミナルで「人に聞く」になる会話がある理由は、記録からは分からなかった。12月に許可を求めたコマンドは112件あり、iPhone シミュレータと Xcode の操作、ディスクやプロセスの確認、`.git` への書き込みが目立つ。どれも Codex の保護された実行環境の外に出る操作である。

対策は、審査役を自動の審査に固定すること。許可の要る操作を別の AI が審査し、人には聞かなくなる。Claude の自動モードに近い。許可の出し方が変わる設定なので、まだ変えていない。

## agy で確かめたこと

- 足したスキルと3つの MCP の名前が、agy から見えた。
- 「はい」と答えるだけの応答時間は、登録前が 8.3〜12.8 秒、登録後が 7.3〜8.8 秒だった（各3回）。遅くなってはいない。
- MCP の道具を呼ぶ試験は、1回だけ答えて終わる実行方法（`--print`）では許可を聞けないため断られた。対話の画面での確認を依頼文に入れた。

## Document Manager は、この Mac では使わない

`document-manager` は業務 PC だけで使うと本人が決めた（2026-12-26）。この Mac では、Claude は `~/.claude/settings.json` の `skillOverrides` で非表示にし、Codex と agy には共有しない。共通の指示書の「作業の手引き」の節は、接続先が設定された PC でだけ適用する条件を付けた。

## 共有しなかったスキル

| スキル | 理由 |
|---|---|
| `html-plan` | Claude Code だけの決まり（`rules/html-plan.md`） |
| `readable-report`、`humanize-ja`、`stop-ai-slop`、`japanese-output-review` | Claude の日本語を直すためのもの。ほかのツールには渡さないと 2026-11-07 に決めている |
| `chatgpt-bridge` | Claude Code に登録したブラウザ操作の MCP が前提 |
| `second-opinion` | Claude が裁定する前提。呼び出し役のスクリプトに Claude を呼ぶ機能が無い |
| `design-doc` | 仕上げに `readable-report` とスタイルガイドを使う。共有するなら書き換えが要る |
| `grill-with-docs` | Claude の Skill ツールを呼ぶ書き方。中で使う `grilling` と `domain-modeling` は共有した |
| `gemini-media` | 動画を読めない Claude のために agy を呼ぶもの。Codex に共有するかは未決定 |
| `codex-image-gen` | Codex の画像生成を外から呼ぶもの。agy に共有するかは未決定 |
| `slack-dm-summary` | DM の要約が OpenAI・Google のモデルに渡るため、本人の判断が要る |
| `orca-cli`、`orchestration` | 追加は不要。Orca が置いた同じ内容の写しが、すでに共有先にある（`check_sharing.py` は「競合」と表示する） |

## 今回そろえていないもの

プラグイン、フック、サブエージェント、許可の設定は、ツールごとに形式が違うため変えていない。危ないコマンドを止める規則だけは、案の作成を依頼文に入れた。

## Codex への依頼文

```text
Claude Code・Codex・agy の環境をそろえる作業の、Codex 側の担当分をお願いします。作業場所は /Users/kkmac/dotfiles2 です。

【Claude が済ませたこと（2026-12-26）】
- ~/.agents/skills に、Claude と同じ実体へのリンクを11個足した：backlog-workflow、deliverable-storage、using-bee、backlog-notation、adr-authoring、domain-modeling、grilling、game-audio、medical-ai-compliance、ml-experiment-traceability、storytelling-with-data
- ~/.codex/config.toml に次の3つを足した。スキル一覧が上限を超え、自作スキルの多くと superpowers が一覧から消えていたため。ECC は止めていない。
  [features] に omit_skill_descriptions = false
  [skills] に max_context_tokens = 10000 と catalog_layout = "descriptions_and_names"

【お願いしたいこと】
1. 新しい会話で、スキルの一覧が正しく働くかを確かめる
   - codex debug prompt-input の出力で、~/.agents/skills のうち、出ていないものと説明文が無いものを数える。understand は明示して呼ぶ専用なので、出なくて正しい。
   - 新しい会話で「この作業を Backlog に起票して」「この設計の決定を ADR にして」「手持ちの部品で足りる？」と聞かれたとき、backlog-workflow・adr-authoring・inventree を選べるかを確かめる。どのスキルを使うかを答えるところで止め、起票や登録はしない。
   - ECC の frontend-design-direction と google-workspace-ops（過去に使った記録があるもの）を、一覧に名前が無くても見つけて読めるかを確かめる。
   - Codex を起動し直した後も、足した設定が config.toml に残っているかを確かめる。
2. 許可を求める回数を減らす（この依頼をもって承認とします）
   - 11〜12月の記録では、ターミナルの codex は70回のうち44回が「人に聞く」設定（approvals_reviewer が user）で動いていた。アプリは43回すべてが auto_review だった。
   - ターミナルで user になる理由を調べる。
   - config.toml の一番上の階層（最初の [ ] の見出しより前）に approvals_reviewer = "auto_review" を足す。approval_policy と sandbox_mode は変えない。
   - 新しいターミナルの会話で、審査役が auto_review になったことを確かめる。
3. 危ないコマンドを止める規則の案を作る（案を見せるところまで。適用は私の了承後）
   - 今の ~/.codex/rules/default.rules は gh で始まるコマンドをすべて許可している。
   - Claude 側（~/.claude/settings.json の permissions.deny）で止めている gh repo delete、gh release delete、gh secret set、gh secret delete、gh auth logout、sudo、git reset --hard を、Codex でも止める規則を書く。
   - codex execpolicy check で、案が狙いどおりに止めることと、gh pr view などの普段の操作を止めないことを確かめる。

【触らないもの】
- ~/.agents/skills の orca-cli・orchestration・orca-computer-use（Orca が管理している）
- Claude 専用のスキル：html-plan、readable-report、humanize-ja、stop-ai-slop、japanese-output-review、chatgpt-bridge
- 作業前からある未コミットの変更。コミットと push もしない。

【返してほしいこと】
変えたこと、確かめた結果（件数は前と後）、できなかったこと、元に戻す方法を、短い日本語で。
```

## agy への依頼文

```text
Claude Code・Codex・agy の環境をそろえる作業の、agy 側の担当分をお願いします。作業場所は /Users/kkmac/dotfiles2 です。対話の画面で実行してください（--print では MCP の許可を聞けず、自動で断られるため）。

【Claude が済ませたこと（2026-12-26）】
- ~/.agents/skills に、Claude と同じ実体へのリンクを11個足した：backlog-workflow、deliverable-storage、using-bee、backlog-notation、adr-authoring、domain-modeling、grilling、game-audio、medical-ai-compliance、ml-experiment-traceability、storytelling-with-data。agy の一覧に11個とも出ることは確認済み。
- agy mcp add で、MCP を3つ登録した：secondbrain、assetfurnace、solidcraft。名前が見えることは確認済み。道具を実際に呼べるかは未確認。

【お願いしたいこと】
1. MCP が動くかを、読み取りだけで確かめる
   - secondbrain：project_context を project_path=/Users/kkmac/dotfiles2 で呼ぶ
   - assetfurnace：status を呼ぶ（生成やダウンロードはしない）
   - solidcraft：inspect_design を measure=false、sketches=false で呼ぶ（設計は変えない）
   - 許可を聞かれたら、その場で私が答える。許可の設定は自分で書き換えない。
2. スキルを正しく選べるかを確かめる
   - 「この作業を Backlog に起票して」「この設計の決定を ADR にして」「手持ちの部品で足りる？」と聞かれたとき、どのスキルを使うかを答える。起票や登録はしない。
3. 危ないコマンドを止める方法の案を作る（案を見せるところまで。適用は私の了承後）
   - Claude 側（~/.claude/settings.json の permissions.deny）で止めている gh repo delete、gh release delete、gh secret set、gh secret delete、gh auth logout、sudo、git reset --hard を、agy でも止める方法を、agy の公式の手引きで調べる。
   - 許可の設定（permissions）とフック（~/.gemini/config/hooks.json）のどちらが向くかを、理由を1つ添えて示す。hooks.json には Orca の設定が入っているので、消さない案にする。

【触らないもの】
- ~/.gemini/config/skills と ~/.agents/skills の orca-cli・orchestration・orca-computer-use（Orca が管理している）
- plugin import claude は実行しない（Claude のプラグインを丸ごと取り込むと、共有済みのスキルと重なるため）
- 作業前からある未コミットの変更。コミットと push もしない。

【返してほしいこと】
確かめた結果（MCP とスキルごとに、できた・できない）、エラーの文、3 の案を、短い日本語で。
```
