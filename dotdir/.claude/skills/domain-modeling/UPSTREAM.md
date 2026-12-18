# 取得元

- リポジトリ：mattpocock/skills（MIT）
- 元の場所：`skills/engineering/domain-modeling`
- 写したコミット：`61703f8f71d668e40369940cc95e0d758d02e67b`（2026-12-18 に取得）

## この写しで変えたこと

- ADR を書く・直す・置き換える作業を `adr-authoring` に任せるようにした。元の版は古い ADR を消す方式で、この dotfiles の規約（置き換え済みの印を付けて残す）とぶつかるため。
- 起動の条件から「ADR を記録・編集するとき」を外し、`adr-authoring` との取り合いを防いだ。
- `ADR-FORMAT.md` を `ADR-BAR.md` に置き換えた。「いつ ADR を提案するか」の基準だけを残し、書式の雛形と古い ADR を消す節を除いた。
- 用語集（`GLOSSARY.md`）は、そのリポジトリの文書の言語で書く一文を足した。
