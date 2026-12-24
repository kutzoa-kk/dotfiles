# 機械部品を作る手順（SolidCraft）

## 手順

1. 何に使い、何とつながるかを読み取る。相手の部品の寸法が分からなければ本人に聞く。推測で埋めない。
2. `inventree` スキルで、使うネジ・スイッチ・磁石などの手持ちを調べ、手持ちの寸法で設計する。
3. 点検表を先に書く。期待値は依頼から手で計算する。できた形から写すと、点検にならない。
4. SolidCraft の説明を読む：`skill_reference {"skill":"solidcraft-modeling"}`、まとめて作るときは `file:"code-mode.md"`、点検は `{"skill":"solidcraft-checking","file":"reference/check-loop.md"}`。
5. `inspect_design` で今の設計を見る。何か開いていたら、`file.new` の前に本人に確かめる（置き換わるため）。
6. `run_script` で一度に作る。寸法は `parameters.add` で変数にし、各手順に `{expect:{bodies, volume_mm3}}` を付ける。部品には `body_name` で名前を付ける。すき間は `fits.md` の値を使う。
7. 点検する。1つでも外れたら原因を直し、全部を測り直す。
8. 画像を見て、数値に出ない問題（目印が読みにくいなど）を確かめる。
9. 書き出して保存先へ移し、点検表・使ったすき間・「初期値」かどうかを伝える。

本人に画面で見せながら作るには、SolidCraft の Preferences > Assistant > Agents through MCP で「Let AI agents connect」を有効にしてもらう。作り始めた後はつながらないので、先に頼む。

## 点検

| 項目 | 道具 | 合格の条件 |
|---|---|---|
| 寸法 | `measure` の `items` に向かい合う2面 | 期待値 ±0.01 mm |
| 穴の数・位置・直径 | `inspect.holes` | 同上 |
| 重なり | `inspect.interference` | 意図しないもの 0 |
| すき間 | `inspect.clearance` | `fits.md` の値 |
| 厚み | `inspect.thickness {"min":"1.2 mm","edge_margin":"0.2 mm"}` | 1.2 mm 以上、`unmeasured` が 0 |
| 張り出し | `inspect.overhang.report {"angle":45}` | 一覧を本人に伝え、支えが要るかを書く。`unchecked` も伝える |
| 大きさ | `measure` の `bbox` | 350 mm 角に載る |
| 変数を変えても壊れない | `inspect.parameter_sweep` | `failed` 0 |

- 厚みは `edge_margin` を付ける。付けないと、浅いくぼみの縁で、くぼみの深さを厚みとして拾う。
- 測り終えたら `inspect.thickness {"clear":true}` で色を消す。残すと画像が塗りつぶされる。

## 書き出し

- 保存先は `~/Documents/3d/<名前>/`。リポジトリで作業中なら `3d/<名前>/`。既存のファイルは上書きしない。
- 画面につながっていない SolidCraft は、専用の一時フォルダにしか書けない。`file.save_as` に保存先を渡すと、エラー文に使えるフォルダが出る。そこへ書き出し、`cp -n` で保存先へ移す。一時フォルダは消えるので、必ず移す。
- `file.save_as`（`.sc`、編集用）、`file.export_step`（ほかの CAD 用）、`file.export_3mf {"quality":"fine"}`（印刷用）、`<名前>-checks.md`（点検表）の4つを残す。
- 印刷の向きは、広い平らな面を下にし、丸穴の軸を縦にする。最下層は少し広がるので、はめ合う軸の端は面取りする。
- スライサーの操作と印刷の開始は本人が行う。
