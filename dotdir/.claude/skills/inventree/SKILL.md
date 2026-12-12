---
name: inventree
description: 家の部品・機器・ケーブル・服・消耗品の在庫と置き場所、機器の清掃・点検の履歴を、自宅の InvenTree（1.7.4）の REST API で調べ・登録する。回路・配線・基板・筐体を設計するときは、部品を選ぶ前に必ずこれで手持ちを調べ、手持ちを優先する。トリガー：「在庫ある？」「手持ちで足りる？」「どこにしまった？」「登録して」「この写真の部品を入れて」「使った分を減らして」「点検した」、回路・配線・電子工作の設計や部品選び。Do NOT trigger for: 店の在庫や値段の調査だけ、業務の在庫システム、InvenTree の構築・更新そのもの（home-lab リポジトリの手順書で行う）。
---

# InvenTree（家の在庫）

自宅の InvenTree を API で使う。画面を作ったり別の仕組みを立てたりせず、この手引きの呼び方で直接読み書きする。

## 決まり

- 回路や配線を設計するときは、部品を選ぶ前に在庫を調べ、手持ちで足りる部品を優先する。手持ちを使わない場合は理由を言う
- 足りない部品は、店ごとの発注の下書きを InvenTree に作り、店・型番・数の一覧にして本人に示す。**購入はしない**。作るかどうか決まっていない仮の問い（「あと N 個作るなら」など）では、何も作らずに読み取りだけで答える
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

登録だけあって在庫が 0 の部品も返る。手持ちだけを見るときは `select` に `and .in_stock > 0` を足す。`in_stock` は全部の置き場所の合計。どの箱にあるかは `inv "/api/stock/?part=<pk>&in_stock=true&location_detail=true"` の `location_detail.pathstring` で見る。

## 在庫の数を変える

| したいこと | 呼び方 |
| --- | --- |
| 新しく入れる | `POST /api/stock/` に `{"part": pk, "quantity": 12, "location": 置き場所のpk, "delete_on_deplete": false}`。応答は 1 件でも配列（`.[0].pk`） |
| 使った分を引く | `POST /api/stock/remove/` に `{"items": [{"pk": 在庫のpk, "quantity": 2}], "notes": "何に使ったか"}` |
| 足す | `POST /api/stock/add/`（形は remove と同じ） |
| 数え直した数にする | `POST /api/stock/count/`（形は remove と同じで、`quantity` が数え直した数） |
| 別の箱へ移す | `POST /api/stock/transfer/` に `{"items": [...], "location": 移す先のpk}` |

変えた後は `GET /api/stock/<pk>/` の `quantity` で結果を確かめ、本人に報告する。

使い切った在庫は、行と履歴を 0 のまま残す（本人の決まり）。InvenTree は在庫ごとの `delete_on_deplete` が `true` だと 0 になった行を履歴ごと消すので、新しく入れるときは上のとおり `false` を付ける。引く前に `GET /api/stock/<pk>/` の `delete_on_deplete` が `true` なら、先に `PATCH` で `false` にする。手持ちだけを見るときは、在庫の一覧に `in_stock=true` を付ける。`quantity > 0` では絞れない（組み立てで使った行は、数が残ったまま手持ちから外れる。「組み立て」）。

## 部品表と不足

組み立てる物（LED 配線など）の部品の一覧を InvenTree に置き、手持ちを当てて不足を出す。不足の発注は「発注と入庫」、組み立てて使った分を引くのは「組み立て」で行う。

| 物 | 口 | 作るときの中身 |
| --- | --- | --- |
| 組み立て品 | `/api/part/` | `{"name", "category", "description", "assembly": true, "component": false, "purchaseable": false}` |
| 部品 | `/api/part/` | `{"name", "category", "description", "units"}`。`component` と `purchaseable` は既定で `true`。電線など長さで使う物は `"units": "m"` |
| 店 | `/api/company/` | `{"name": "マルツ", "is_supplier": true}` |
| 店の部品 | `/api/company/part/` | `{"part", "supplier": 店, "SKU": 店の商品番号, "pack_quantity": "10"}`。`pack_quantity` は 1 パックの数（文字列。1 個売りは `"1"`）。値段は入れない（`ai-agent` に値段の権限が無い） |
| 部品表の行 | `/api/bom/` | `{"part": 組み立て品, "sub_part": 部品, "quantity": 1 つ作るのに要る数}`。`0.5` のような小数も入る |
| 代わりの部品 | `/api/bom/substitute/` | `{"bom_item": 行, "part": 代わりの部品}`。手持ちの別の部品で賄うとき。その在庫も不足の計算に入る |
| 組み立ての指示 | `/api/build/` | `{"part": 組み立て品, "quantity": 作る数, "reference": 番号, "title": "…"}`。番号は `inv /api/build/ -X OPTIONS \| jq -r .actions.POST.reference.default` が次の番号を返す |

`ai-agent` は消せないので、作る前に必ず探し、あればそれを使う。同じ手順を 2 回流しても重ならない。探す・作るが失敗したら（時間切れ・400 など）、そこで止める。失敗を「無い」と取り違えて作り進めると、消せない重複ができる。シェルは呼び出しごとに新しいので、止めるのは `|| exit 1` でよい。

```sh
# 一覧から条件に合う 1 件の pk を返す。無ければ空で成功、取れなければ失敗。条件の中の値は --arg・--argjson で渡す
pk_of() { local u=$1 f=$2 j; shift 2; j=$(inv "$u") || return 1; jq -r "$@" "[.results[] | select($f) | .pk][0] // empty" <<<"$j"; }
# 作って pk を返す（応答が配列でも 1 件でも）。失敗したら理由を見せて失敗を返す
make() { local j; j=$(inv "$1" -X POST -d "$2") || { printf '%s\n' "$j" >&2; return 1; }; jq -er 'if type == "array" then .[0].pk else .pk end' <<<"$j"; }

c=$(pk_of "/api/part/category/?parent=1&limit=1000" '.name == $n' --arg n 電源) || exit 1   # 最上位は parent= の代わりに top_level=true
[ -n "$c" ] || c=$(make /api/part/category/ "$(jq -cn --arg n 電源 '{name: $n, parent: 1}')") || exit 1
p=$(pk_of "/api/part/?search=$(jq -rn --arg q "$name" '$q|@uri')&limit=100" '.name == $n' --arg n "$name") || exit 1
shop=$(pk_of "/api/company/?is_supplier=true&limit=100" '.name == $n' --arg n マルツ) || exit 1
s=$(pk_of "/api/company/part/?supplier=$shop&SKU=$sku&limit=10" 'true') || exit 1
r=$(pk_of "/api/bom/?part=$asm&limit=1000" '.sub_part == $p' --argjson p "$p") || exit 1
x=$(pk_of "/api/bom/substitute/?bom_item=$r&limit=100" '.part == $p' --argjson p "$alt") || exit 1
b=$(pk_of "/api/build/?part=$asm&outstanding=true&limit=100" 'true') || exit 1   # 開いている組み立ての指示
```

組み立ての指示は、開いている物（`outstanding=true`）があればそれを使う。新しく作るのは、本人が作ると決めた物の部品をそろえるときで、開いている指示が無いときだけ。

この節から「組み立て」までの変数は pk で、`$shop` は店、`$asm` は組み立て品、`$b` は組み立ての指示、`$po` は発注、`$loc` は置き場所、`$alt` は代わりの部品。`$name`・`$sku` は作る部品の名前と店の商品番号。

部品の名前は「種類 規格 メーカー 型番」にする（例 `ヒューズ 7.5A ミニ平型 エスコ EA758ZR-12`）。規格は名前と説明（`description`）に書き、新しいパラメーターの型は作らない。

不足は、組み立ての指示の行（`/api/build/line/`）から出す。`quantity` は作る数の分の要る数で、手持ち（`available_stock`）、代わりの部品の手持ち（`available_substitute_stock`）、型違いの手持ち（`available_variant_stock`）と、割り当て済みの数（`allocated`）を引いた残りが不足になる。

```sh
inv "/api/build/line/?build=<組み立ての指示のpk>&part_detail=true&limit=1000" | jq -r '.results[]
  | (.quantity - .allocated - .available_stock - .available_substitute_stock - .available_variant_stock) as $s
  | select($s > 0) | "\(.part)\t\(.part_detail.name)\t不足 \($s) \(.part_detail.units)"'
```

「あと N 個作るなら何が足りないか」と聞かれただけのときは、組み立ての指示を作らず、部品表の行から読み取りだけで出す（指示は消せないので、仮の問いでは作らない）。`on_order` は、まだ届いていない発注の数で、注文前の下書きの分も含む（個数。10 個入りを 1 パック頼めば 10）。下書きか発注済みかは、発注の `status`（10 が下書き、20 が発注済み）で見分ける。手持ちの数は、開いている組み立ての指示の取り分を引いていない。開いている組み立ての指示（`/api/build/?part=$asm&outstanding=true`）があれば、その残りの数（`quantity - completed`）を N に足して出し、「今の指示の分を含めて」と添えて答える。

```sh
inv "/api/bom/?part=$asm&sub_part_detail=true&limit=1000" | jq -r --argjson n 1 '.results[]
  | (.quantity * $n - .available_stock - .available_substitute_stock - .available_variant_stock) as $s
  | select($s > 0) | "\(.sub_part_detail.name)\t不足 \($s) \(.sub_part_detail.units)\t発注中 \(.on_order // 0)"'
```

## 発注と入庫

本人が作ると決めた物の部品が足りなければ、頼まれなくても店ごとの発注の下書きを作り、手順 3 の表で本人に示す。注文（店での購入）は本人が行い、AI は買わない。

1. 下書きを作る。店ごとに 1 つ。同じ店の下書き（`status` が 10）が既にあれば、それに行を足す。同じ店に発注済みで届いていない発注（`status` が 20）があれば、不足の式は届いていない分を引かないので、同じ物を二重に頼まないよう、作らずに本人に聞く

   ```sh
   p20=$(pk_of "/api/order/po/?supplier=$shop&outstanding=true&limit=100" '.status == 20') || exit 1
   [ -z "$p20" ] || { echo "発注済みで届いていない発注（pk $p20）がある。本人に聞く"; exit 1; }
   po=$(pk_of "/api/order/po/?supplier=$shop&outstanding=true&limit=100" '.status == 10') || exit 1
   [ -n "$po" ] || po=$(make /api/order/po/ "$(jq -cn --argjson s $shop --arg r "$(inv /api/order/po/ -X OPTIONS | jq -r .actions.POST.reference.default)" \
     '{supplier: $s, reference: $r, description: "LED 配線の不足"}')") || exit 1
   ```

2. 不足の行を、店の部品のパックの数で割って切り上げ、行にする。行の `part` は店の部品の pk、`quantity` はパックの数（ヒューズ 10 個入りの不足 2 なら 1）。電線など長さの物も、売る単位に切り上がる（1 m 単位なら不足 0.5 m は 1）。値段は入れない。この店に店の部品が無い部品と、下書きに既にあって数が違う行は、作らずに「本人に示す」として出すので、表にして本人に見せる（別の店で頼むか、行を直すかを聞く）

   ```sh
   sp=$(inv "/api/company/part/?supplier=$shop&limit=1000" | jq -c '[.results[] | {key: (.part|tostring), value: {pk, pack: .pack_quantity_native}}] | from_entries') || exit 1
   have=$(inv "/api/order/po-line/?order=$po&limit=1000" | jq -c '[.results[] | {key: (.part|tostring), value: {pk, quantity}}] | from_entries') || exit 1
   lines=$(inv "/api/build/line/?build=$b&limit=1000" | jq -c --argjson sp "$sp" --argjson have "$have" '.results[]
     | (.quantity - .allocated - .available_stock - .available_substitute_stock - .available_variant_stock) as $s
     | select($s > 0) | .part as $part | $sp[$part|tostring] as $x
     | if $x == null then {show: "この店に無い", part: $part, short: $s}
       else {part: $x.pk, quantity: (($s / $x.pack) | ceil)} as $l | $have[$x.pk|tostring] as $h
       | if $h == null then $l elif $h.quantity == $l.quantity then empty
         else {show: "下書きの行と数が違う", line: $h.pk, now: $h.quantity, need: $l.quantity} end end') || exit 1
   printf '%s\n' "$lines" | while read -r l; do
     [ -n "$l" ] || continue
     if jq -e 'has("show")' <<<"$l" >/dev/null; then echo "本人に示す: $l"
     else make /api/order/po-line/ "$(jq -c --argjson o $po '. + {order: $o}' <<<"$l")" >/dev/null || exit 1; fi
   done
   ```

3. 本人に、店・商品番号・品名・数の表で示す。電線など長さで売る物は、店の売る単位と数が合うかを本人に確かめてもらう

   ```sh
   inv "/api/order/po-line/?order=$po&part_detail=true&limit=1000" | jq -r '.results[]
     | "| \(.supplier_part_detail.SKU // .part_detail.SKU) | \(.internal_part_name) | \(.quantity + 0) |"'
   ```

4. 本人が注文したと言ったら「発注済み」にする：`inv /api/order/po/$po/issue/ -X POST -d '{}'`（`status` が 20 になる）。注文の中身が下書きと違えば、先に行を `PATCH` で直す（1.7.4 では数だけを送ると 400 になり、`order`・`part`・`quantity` の 3 つをそろえて送る：`b=$(inv /api/order/po-line/$l/ | jq -c '{order, part, quantity: 5}')` の後 `inv /api/order/po-line/$l/ -X PATCH -d "$b"`）。下書きに無い物を本人が一緒に買っていれば、部品と店の部品を探してから作り、行を足す。店の注文番号は発注の `supplier_reference` に入れる
5. 届いたら、置き場所（本人の実物の箱の名前。無ければ聞いて `/api/stock/location/` に作る）へ受け入れる。`quantity` は行と同じパックの数で、在庫は個数（パック × 1 パックの数）で入る

   ```sh
   body=$(inv "/api/order/po-line/?order=$po&limit=1000" | jq -c --argjson loc $loc \
     '{location: $loc, items: [.results[] | select(.received < .quantity) | {line_item: .pk, quantity: (.quantity - .received), location: $loc}]}')
   inv /api/order/po/$po/receive/ -X POST -d "$body"
   ```

6. 受け入れた在庫は `delete_on_deplete: false` で入る（1.7.4 で確かめた）。念のため確かめ、`true` の行があれば `false` に直す（使い切っても行と履歴を残すため。「在庫の数を変える」）。全部の行を受け入れると、発注は自動で「完了」（`status` が 30）になる

   ```sh
   inv "/api/stock/?purchase_order=$po&limit=1000" | jq -r '.results[] | select(.delete_on_deplete) | .pk' |
     while read -r s; do inv /api/stock/$s/ -X PATCH -d '{"delete_on_deplete": false}' >/dev/null; done
   ```

## 組み立て

部品がそろったら、組み立ての指示で部品を割り当て、出来上がりを在庫に入れ、使った部品を引く。割り当てと完成は InvenTree の裏方の作業で動くので、すぐ返る応答（`task_id`）の後、結果が変わるまで数秒待って確かめる。

1. 割り当てる。代わりの部品（`substitutes`）も使い、置き場所をまたいでよい（`interchangeable`）

   ```sh
   inv /api/build/$b/auto-allocate/ -X POST -d '{"substitutes": true, "interchangeable": true}'
   # 全行が割り当て済みになれば 0。足りない行があれば、その部品の在庫が無いか、型番の違う部品
   inv "/api/build/line/?build=$b&limit=1000" | jq '[.results[] | select(.allocated < .quantity)] | length'
   ```

   1 行だけ手で割り当てるときは `POST /api/build/$b/allocate/` に `{"items": [{"build_line": 行, "stock_item": 在庫のpk, "quantity": 数}]}`。

2. 始める：`inv /api/build/$b/issue/ -X POST -d '{}'`（`status` が 10 から 20）
3. 出来上がりを作る：`inv /api/build/$b/create-output/ -X POST -d '{"quantity": <作る数>}'`。応答は配列で、`.[0].pk` が出来上がりの在庫（まだ組み立て中）。打ち直す前に `inv "/api/stock/?build=$b&is_building=true&limit=100"` で既にあるかを見る（二重に作らないため）
4. 完成にする：`inv /api/build/$b/complete/ -X POST -d '{"outputs": [{"output": <出来上がりのpk>}], "location": <置き場所のpk>}'`。組み立て品の在庫が増える。この時点では部品はまだ割り当てたままで、減らない
5. 閉じる：`inv /api/build/$b/finish/ -X POST -d '{}'`（`status` が 40）。割り当てた部品が、ここで全部引かれる。一部だけ先に引きたいときは `/api/build/$b/consume/` があるが、通常は使わない

使った部品の在庫は、数が 0 になるのではなく、「組み立ての指示で使った」印（`consumed_by`）が付いて手持ちから外れる（`in_stock: false`）。数と行はそのまま残り、一部だけ使ったときは使った分が別の行に分かれる。手持ちを数えるときは、在庫の一覧に `in_stock=true` を付ける。

## つながらないとき

Mac には、閲覧用の写し `~/.local/share/inventree-snapshot/snapshot.json` がある。1 時間おきとログインのときに API から作り直し、取れなかった回は前の写しが残る。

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
jq -r --argjson p <部品のpk> '.stock[] | select(.part == $p and .in_stock)
  | "\(.quantity)\t\(.location_detail.pathstring // "置き場所なし")"' "$s"   # どの箱にあるか
```

写しが無い（Mac 以外の機械など）ときは、つながらないことだけを伝え、推測で答えない。

## 確かめた版

この手引きの呼び方と結果は、InvenTree 1.7.4（API 版 570）で 2026-11-29 に確かめた。InvenTree の版を上げたら、`inv /api/ | jq '{version, apiVersion}'` で版を見て、変わっていれば `/api/schema/?format=json` で口の形を確かめ直す。「部品表と不足」「発注と入庫」「組み立て」は、2026-12-12 に本番の写しから戻した使い捨ての InvenTree で、LED 配線の 15 品を部品表から入庫・組み立てまで通して確かめた。
