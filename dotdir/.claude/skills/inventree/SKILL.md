---
name: inventree
description: 家の部品・機器・ケーブル・服・消耗品の在庫と置き場所、機器の清掃・点検の履歴を、自宅の InvenTree（1.7.4）の REST API で調べ・登録する。回路・配線・基板・筐体を設計するときは、部品を選ぶ前に必ずこれで手持ちを調べ、手持ちを優先する。トリガー：「在庫ある？」「手持ちで足りる？」「どこにしまった？」「登録して」「この写真の部品を入れて」「使った分を減らして」「点検した」、回路・配線・電子工作の設計や部品選び。Do NOT trigger for: 店の在庫や値段の調査だけ、業務の在庫システム、InvenTree の構築・更新そのもの（home-lab リポジトリの手順書で行う）。
---

# InvenTree（家の在庫）

自宅の InvenTree を API で使う。画面を作ったり別の仕組みを立てたりせず、この手引きの呼び方で直接読み書きする。

## 決まり

- 回路や配線を設計するときは、部品を選ぶ前に在庫を調べ、手持ちで足りる部品を優先する。手持ちを使わない場合は理由を言う
- 足りない部品は、店・型番・数の一覧にして本人に示す。**購入はしない**。発注の下書きを InvenTree に作るのは、本人に頼まれたときだけ
- 写真や言葉から登録するとき、読み取れない値（かすれた印字など）は空けて本人に聞く。推測で埋めない
- 鍵と住所は Mac のキーチェーンから読み、変数・ファイル・出力・コミットに書き出さない
- AI 用の利用者 `ai-agent` には、部品・在庫・置き場所などを消す権限と管理の権限が無い（閲覧・追加・変更だけ）。消したい物は、名前と pk を示して本人に画面で消してもらう。使った分を引く（`/api/stock/remove/`）のは変更の権限でできる。使い切った在庫も、記録として 0 のまま残す（「在庫の数を変える」）。パラメーターの値（`/api/parameter/`）だけはログインした誰でも消せるが、直すときは消さずに `PATCH` する
- InvenTree は自宅の PVE で動き、PVE は Windows と交互に起動する。つながらない（接続できない・タイムアウト）ときは、Windows の起動中の可能性があると本人に伝え、「つながらないとき」の写しで答える。推測で答えない

## 呼び方

鍵（`INVENTREE_API_TOKEN_mac-main`）と住所（`INVENTREE_URL_mac-main`、末尾の `/` なし）は、Mac のキーチェーンにある。シェルは呼び出しごとに新しいので、毎回この関数を先頭に置く。

```sh
inv() { local p=$1; shift; curl -sS --fail-with-body --max-time 20 \
  -H "Authorization: Token $(security find-generic-password -s INVENTREE_API_TOKEN_mac-main -w)" \
  -H 'Accept: application/json' -H 'Content-Type: application/json' \
  "$(security find-generic-password -s INVENTREE_URL_mac-main -w)$p" "$@"; }
inv /api/user/me/ | jq -r .username   # つながるかの確認
```

失敗（400・403・404 など）のときは `curl: (22) The requested URL returned error: <番号>` と、理由の本文（`{"detail": …}` や欄ごとのエラー）が出て、終了コードが 22 になる。後ろの `jq` が `Cannot iterate over null` などで止まったときも、まずこの行を見る。

書き込みは `-X POST`・`-X PATCH` と `-d` を付ける。次は形の例で、そのまま実行しない（`<親の分類のpk>` は先に一覧で調べる）。

```sh
inv /api/part/category/ -X POST -d '{"name":"<分類の名前>","parent":<親の分類のpk>}'
```

一覧の応答は `limit` を付けると `{"count", "results"}`、付けないと配列になる。全件を見るときは `limit=1000` を付け、`count` が上回れば `offset` で続きを取る。日本語の検索語は URL エンコードする（`jq -rn --arg q '電解' '$q|@uri'`）。

## 物の記録の形

- **部品**（`/api/part/`）は「それが何か」。分類（`category`）を持ち、電子部品は `component: true`
- **在庫**（`/api/stock/`）は「どこにいくつあるか」。同じ部品が 2 つの箱にあれば在庫が 2 行になる。iPad やカメラなど 1 台ずつ扱う物は、在庫に製造番号（`serial`）を付ける
- **置き場所**（`/api/stock/location/`）は入れ子にする（部屋 → 棚 → 箱 → 仕切り）。`location_detail=true` で `pathstring`（例 `箱A/仕切り1`）が返る
- **パラメーター**（容量・耐圧など）は、版 1.7 では共通の `/api/parameter/` と `/api/parameter/template/` を使う。部品用の `/api/part/parameter/` は無い

## パラメーター

型（`/api/parameter/template/`）は、名前・単位・対象（`model_type: "part.part"`）で作る。型を作る・直すには Staff の権限が要り、`ai-agent` では 403 になる。新しい型が要るときは、名前と単位を表にして示し、本人に Admin Center で作ってもらう。値を入れる（`/api/parameter/`）のは `ai-agent` でできる。電解コンデンサの型は次のとおり。

| 名前 | 単位（`units`） |
| --- | --- |
| 容量 | `uF` |
| 耐圧 | `V` |
| 上限温度 | `degC` |
| 直径 | `mm` |
| 高さ | `mm` |
| メーカー型番 | なし |

値は `POST /api/parameter/` に `{"template": 型のpk, "model_type": "part.part", "model_id": 部品のpk, "data": "1000uF"}` で入れる。InvenTree が型の単位に換算した数値を `data_numeric` に入れる。

- `1000uF`・`1mF`・`1000µF`・`1000μF`（マイクロ記号の 2 種類）・単位なしの `1000` は、どれも `data_numeric` が `1000.0` になる。`1000pF` は `0.001`
- 単位の大文字・小文字は区別される。`1000 uf` は断られる（`Could not convert`）。`uF`・`mF`・`pF`・`nF` と書く
- 単位の合わない値（耐圧に `25mm`）や文字（`abc`）は 400 で断られる
- 1 つの部品に同じ型は 1 つだけ。直すときは既存のパラメーターを `PATCH /api/parameter/<pk>/` する

## 条件で探す

部品の一覧（`/api/part/`）には、パラメーターの値で絞る条件が無い。分類の部品をパラメーターごと取り、`data_numeric` で絞る。

```sh
inv "/api/part/?category=<電解コンデンサのpk>&parameters=true&limit=1000" | jq -r '
  .results[]
  | ([.parameters[] | {(.template_detail.name): .data_numeric}] | add // {}) as $v
  | select(($v["容量"] // 0) >= 1000 and ($v["耐圧"] // 0) >= 25)
  | "\(.pk)\t\(.name)\t在庫 \(.in_stock)"'
```

登録だけあって在庫が 0 の部品も返る。手持ちだけを見るときは `select` に `and .in_stock > 0` を足す。`in_stock` は全部の置き場所の合計。どの箱にあるかは `inv "/api/stock/?part=<pk>&location_detail=true"` の `location_detail.pathstring` で見る。

## 在庫の数を変える

| したいこと | 呼び方 |
| --- | --- |
| 新しく入れる | `POST /api/stock/` に `{"part": pk, "quantity": 12, "location": 置き場所のpk, "delete_on_deplete": false}`。応答は 1 件でも配列（`.[0].pk`） |
| 使った分を引く | `POST /api/stock/remove/` に `{"items": [{"pk": 在庫のpk, "quantity": 2}], "notes": "何に使ったか"}` |
| 足す | `POST /api/stock/add/`（形は remove と同じ） |
| 数え直した数にする | `POST /api/stock/count/`（形は remove と同じで、`quantity` が数え直した数） |
| 別の箱へ移す | `POST /api/stock/transfer/` に `{"items": [...], "location": 移す先のpk}` |

変えた後は `GET /api/stock/<pk>/` の `quantity` で結果を確かめ、本人に報告する。

使い切った在庫は、行と履歴を 0 のまま残す（本人の決まり）。InvenTree は在庫ごとの `delete_on_deplete` が `true` だと 0 になった行を履歴ごと消すので、新しく入れるときは上のとおり `false` を付ける。引く前に `GET /api/stock/<pk>/` の `delete_on_deplete` が `true` なら、先に `PATCH` で `false` にする。手持ちだけを見るときは、在庫の一覧に `in_stock=true` を付けるか、`quantity > 0` で絞る。

## つながらないとき

Mac には、閲覧用の写し `~/.local/share/inventree-snapshot/snapshot.json` がある。毎日 06:00 とログインのときに API から作り直し、取れなかった日は前の写しが残る。

- 写しを読んで答える。中身は `categories`・`parts`（パラメーター付き）・`locations`・`stock`（置き場所付き）の 4 つの配列で、形は API の一覧の `results` と同じ
- いつの写しかを必ず添える（「12月1日 08:47 の写しでは」）。その後に使った・足した分は入っていない
- 書き込み（登録・数の変更）はしない。写しを直しても InvenTree には届かないので、つながってからやると本人に伝える
- 「条件で探す」の jq は、`.results[]` を `.parts[]` に替え、分類を `select(.category == …)` で絞って使う

```sh
s=~/.local/share/inventree-snapshot/snapshot.json
date -r "$(jq -r '.fetched_at|fromdate' "$s")" '+%-m月%-d日 %H:%M'   # いつの写しか
jq -r '.categories[] | "\(.pk)\t\(.pathstring)"' "$s"                # 分類の pk
jq -r --argjson c <電解コンデンサのpk> '
  .parts[] | select(.category == $c)
  | ([.parameters[] | {(.template_detail.name): .data_numeric}] | add // {}) as $v
  | select(($v["容量"] // 0) >= 1000 and ($v["耐圧"] // 0) >= 25)
  | "\(.pk)\t\(.name)\t在庫 \(.in_stock)"' "$s"
jq -r --argjson p <部品のpk> '.stock[] | select(.part == $p)
  | "\(.quantity)\t\(.location_detail.pathstring // "置き場所なし")"' "$s"   # どの箱にあるか
```

写しが無い（Mac 以外の機械など）ときは、つながらないことだけを伝え、推測で答えない。

## 確かめた版

この手引きの呼び方と結果は、InvenTree 1.7.4（API 版 570）で 2026-11-29 に確かめた。InvenTree の版を上げたら、`inv /api/ | jq '{version, apiVersion}'` で版を見て、変わっていれば `/api/schema/?format=json` で口の形を確かめ直す。部品表（`/api/bom/`）・組み立て（`/api/build/`）・発注（`/api/order/po/`）の手順は、使い始めるときに書き足す。
