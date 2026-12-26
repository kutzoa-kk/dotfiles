# ゲーム用のモデルを作る手順

## 手順

1. 使い道・見た目・動き・大きさを依頼から読み取る。動きの指定が無ければ、待機・歩く・走る・ジャンプ・パンチの5つにする。二足の人型でないもの（動物、乗り物など）は、骨と動きを付けられないと先に伝える。
2. 箱・柵・看板のような単純な形は、AssetFurnace を使わず、Blender の Python で作って GLB に書き出し、5 へ進む。
3. 絵を作る（下の「絵の指示文」）。本人が絵を渡したら、それを使う。**ここで止まり、本人に選んでもらう。**「任せる」と言われていれば止めない。
4. AssetFurnace の MCP で3D化・面減らし・骨・動きを付ける。1つずつ動かし、`run_status {"run_id":…, "wait_seconds":50}` を `done` になるまで繰り返してから次へ進む。
   1. 絵（手順3）：`create {"want":"character", "stop_after":"picture", "picture_engine":"flux", "description":…}`。本人の絵を使うときは `image_path`。返ってくる `asset_id` を以後ずっと使う。
   2. 3D化から最初の動きまで：`continue_asset {"asset_id":…, "want":"character", "up_to":"animated", "move":"idle", "finish_detail":"game"}`。
   3. 残りの動きを1つずつ：`continue_asset {"asset_id":…, "up_to":"animated", "move":"walk"}`。基本の5つの名前は `idle`・`walk`・`run_b`・`jump`・`punch`（ほかは `list_moves`）。ジャンプとパンチは `"advanced":{"in_place":true}` を付ける。AssetFurnace の説明では、付けないと移動しながら動く。
   4. GLB の場所：骨入りの本体は `model_info {"asset_id":…, "stage":"rigged"}` の `path`（`…_rigged.glb`）。動きは同じフォルダの `…_<動き>.glb`（`run_status` の `made.animated` にも出る）。`model_info` の `moves` は空のままなので、当てにしない。

   人型なのに骨入れの判定に落ちたら、姿勢を直した絵で1回だけやり直す。だめなら骨なしで渡し、そう伝える。
5. 仕上げて点検する。

   ```bash
   ~/.claude/skills/model-3d/scripts/finish-model.sh --in <…_rigged.glb> --name knight --height 1.7 \
     --move idle=<GLB> --move walk=<GLB> --move run=<GLB> --move jump=<GLB> --move punch=<GLB> \
     --image <元の絵> --engine pixal3d --license "Pixal3D: MIT" --license "FLUX.2 klein: Apache-2.0"
   ```

   `--move` は、別の GLB から動きだけを取り出して本体に足す。骨が本体と合わなければ止まる。素材は `--kind prop`。全部の引数は `--help` で見られる。
6. `preview/` の4枚を見て、指・顔・穴・浮いた破片を確かめる。直せるものは Blender で直し、直らなければ絵か3D化からやり直す。やり直しは2回まで。
7. 保存先・点検の結果・残った崩れを伝える。良し悪しは本人が決める。

重い処理は同時に1つだけ動かす。終わったら、自分の作業で起動した AssetFurnace の画面を止める（`lsof -nP -iTCP:8777 -sTCP:LISTEN` で番号を調べ、`viewer/serve.py` であることを確かめて `kill`）。

## 絵の指示文

英語で、全身・正面・1体・無地の背景。腕は体から約45度離して下げ、手は開く。影は柔らかく、立体感が分かる明るさ。持ち物は入れず、武器は別に作る。実在の作品・キャラ・作者の名前は入れない。

例：`Full body front view of a young knight, chunky stylized game character, blue steel armor, short brown hair, standing in A-pose with arms 45 degrees away from the body, open hands, no weapon, soft even lighting, plain light gray background`

## かかる時間（この Mac で実測、2026-12-24）

絵 1枚 約75秒、3D化から骨と最初の動きまで 約6分、動きの追加は1つ1分以内、仕上げと点検 約10秒。`run_status` は最大50秒待つので、終わるまで裏で繰り返す。

残りやすい崩れ：開いた手のままパンチする、鎧のすそや腕に小さな黒い点が出る、「走る」（`run_b`）は小走りに見える（全力で走るなら `sprint`）。動きの途中は `preview` に `move` を付けて見る。

## できるファイル

保存先は、作業中のプロジェクトの `GameModels/<名前>/`。

| ファイル | 用途 |
|---|---|
| `<名前>.usdz` | 本体。アプリに入れる |
| `<名前>-<動き>.usdz` | 動きの供給元。アプリに入れるが、画面には出さない（画像は入っていない） |
| `<名前>.blend`、`<名前>.json`、`preview/` | 編集用、記録、画像。アプリに入れない |

点検に落ちたら何も保存しない。三角形（キャラ 20,000・素材 5,000）とテクスチャ（2048・1024）の超過だけは「注意」にとどめる。

## Swift での使い方

iOS 18 以上の RealityKit。本人の既存の実装に合わせる。

```swift
let knight = try await Entity(named: "knight")
let walk = try await Entity(named: "knight-walk")   // 画面には足さない
content.add(knight)
if let clip = walk.availableAnimations.first {
    knight.playAnimation(clip.repeat(), transitionDuration: 0.2)
}
```

- 動きは、読み込んだいちばん外側の `Entity` 同士で受け渡す。`position` と `scale` は、再生しても変わらない（iOS 27.3 のシミュレーターで確認、2026-12-24）。
- ジャンプやパンチのように1回で終わる動きは、`repeat()` を付けずに `clip` を渡す。
- 正面は +Z、足元の中心が原点、単位はメートル。
- `availableAnimations` の件数は、動きの数と一致しない。先頭の1つを使う。

## 利用条件（2026-12-23 に確認）

- 絵の FLUX.2 klein 4B は Apache-2.0、3D化の Pixal3D と骨入れの SkinTokens は MIT。
- Pixal3D の中の DINOv3 は独自の条件で、兵器・軍事・核・諜報の用途を禁じる。
- 付属の動きは NVIDIA の Kimodo 製。AssetFurnace の表記では問題ないが、NVIDIA の原文は未確認。アプリの公開前に確かめる。
- 背景の切り抜きに RMBG-2.0 を選ばない（非商用のため）。

## 導入

AssetFurnace は `~/.local/share/assetfurnace/` に `v0.7.0`（コミット `cb3d717`）を置く。

- 導入と更新：`install.sh` を保存して読み、本人が `I3D_NO_USAGE=1 DO_NOT_TRACK=1 I3D_NO_NOTICES=1 I3D_NO_UPDATE_CHECK=1` を付けて `--ref v0.7.0 --no-start --dir ~/.local/share/assetfurnace` で実行する。版を上げるときも、先に中身を読む。
- Pixal3D は Mac の中で組み立てるので、先に `cmake`・`ninja`・Metal Toolchain が要る。本人に `brew install cmake ninja && xcodebuild -downloadComponent MetalToolchain` を頼む。
- AI の準備は同時に1つしか動かない。絵や3Dを作っている間も始められない。
- MCP の登録にも同じ4つの変数を入れる。入れないと利用状況が送られる。
- AI のダウンロード（`install_backend`）は、容量を示して本人の了解を得てから行う。
- 追加機能（add-on）は入れない。ほかの人のプログラムが動くため。

`finish.py` や `check_usdz.swift` を直したら `uv run ~/.claude/skills/model-3d/scripts/tests/test_finish.py` を通す。
