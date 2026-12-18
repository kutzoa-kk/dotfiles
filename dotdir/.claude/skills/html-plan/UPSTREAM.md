# 取得元

- リポジトリ：anthropics/claude-plugins-community の `html-plan`（作者 Thariq Shihipar、MIT、版 1.0.0）
- 写したもの：プラグイン `html-plan@claude-community` 1.0.0 の `skills/html-plan`（2026-12-18 時点の取得元のコミット `d384e89be45cda3353221d11b877b9b2c869d7b6`）
- 取得元の更新は `make skills-check` で確かめる（台帳 `.bin/skills-upstream.json` の `html-plan`）。手を入れた写し（adapted）なので、差分を見て手で取り込む。

## この写しで変えたこと

- 起動の条件（description）を、複数ファイルにまたがる実装・設計変更の計画に絞った。設計書・仕様書・RFC は design-doc の担当として外した。
- 文の書き方を、ASD-STE100（簡易技術英語）から日本語の決まり（japanese-style-guide.md に従う）に差し替えた。主張・題名の長さの基準を字数にした。ページの言語を `lang="ja"` にした。
- 保存場所を `docs/superpowers/plans/YYYY-MM-DD-<名前>.html` にし、返答を受けたら superpowers:writing-plans で同じ名前の実行用の md を作ってから実装する手順にした。
- `runtime/pack.mjs`：主張が文かどうか、題名が文になっていないかの判定に、日本語の「。？！」を足した（元の版は英語の句点だけを見るため、日本語の主張がすべて「見出しになっている」と誤って警告された）。

## ライセンス

プラグインの設定（`.claude-plugin/plugin.json`）では、作者 Thariq Shihipar・MIT と表示されている。取得元には MIT の本文ファイルが無く、リポジトリ直下の LICENSE は Apache License 2.0。2026-12-18 時点の事実として記録する。
