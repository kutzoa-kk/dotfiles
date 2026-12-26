---
name: game-audio
description: iOS ゲーム（Swift）で使う BGM と効果音を、この Mac の中で動くモデルで作る。BGM は ACE Music v1 Flash、効果音は Stable Audio 3 で生成し、ループ加工・音量合わせをして、iOS で鳴らせる CAF と編集用の WAV にする。トリガー：「ゲームの BGM を作って」「効果音を作って」「ジャンプ音が欲しい」「ボス戦の曲」「タイトル画面の音楽」「SE を作って」「ループする曲」。Do NOT trigger for: 録音・動画の中身を読む依頼（gemini-media）、読み上げ・声の生成、歌入りの曲の作り込み、手持ちの音声ファイルの編集だけの依頼。
---

# game-audio：ゲームの BGM と効果音を作る

## 手順

1. 依頼から、種類（BGM か効果音か）・場面・長さを読み取る。長さの指定が無ければ既定のまま進める。
2. 英語の指示文を書く（下の「指示文」）。
3. スクリプトを実行する。BGM は時間がかかるので、裏で実行する（30秒の曲2案で約2分。初回のモデル読み込みを含む）。

   ```bash
   S=~/.claude/skills/game-audio/scripts
   $S/make-audio.sh sfx --name chest-open --prompt "…" --seconds 2
   $S/make-audio.sh bgm --name cave-stage --prompt "…" --bpm 90 --seconds 90
   ```

4. 保存先と、「注意」「失敗」の表示があればその内容を伝える。Claude は音を聴けないので、音の良し悪しは述べず、本人に聴いて選んでもらう。`afplay <ファイル>` で鳴らせる。
5. 選ばれなかった案は、本人に確かめてから消す。
6. BGM を作り終えたら `~/.local/bin/acemusic service stop` でメモリを空ける。ほかの会話や本人が使っていないかを、先に `~/.local/bin/acemusic ps` で確かめる。

ループする BGM には `--bpm` が必ず要る。指示文の BPM と同じ値にする。長さは4小節の倍数に丸めるので、指定と数秒ずれる（90 BPM なら約10.7秒きざみ）。拍子は4拍子だけに対応する。

全部の引数は `make-audio.sh --help` で見られる。同じ名前のファイルがあると止まるので、作り直すときは名前を変えるか、本人の了解を得て `--force` を付ける。

## 指示文

英語で、具体的に書く。実在の曲名・作曲家名・ゲーム名は入れない（似すぎた曲を避けるため）。

- **BGM**：場面 → ジャンル → 楽器 → 雰囲気 → テンポ（BPM）の順。歌なしは設定でも固定しているが、指示文にも `instrumental, no vocals` を入れる。ループさせる曲は `steady energy throughout, no intro, no fade out` を加える。
  例：`Mysterious crystal cave stage, ambient electronic, soft marimba, deep synth pad, curious and calm, 90 BPM, instrumental, no vocals, steady energy throughout, no intro, no fade out`
- **効果音**：何が・どうなる音か → 質感 → `game sound effect, dry, no music`。1つの指示に音は1つか2つまで。
  例：`Short cartoon jump, quick upward whoosh, game sound effect, dry, no music`

勝利・ゲームオーバーなど1回だけ鳴らす曲は、`--no-loop --seconds 10` のようにする。
気に入った案に近いものが欲しいときは、`.json` の `prompt` を少し変え、同じ `seed` で作る。

## できるファイル

| ファイル | 用途 |
|---|---|
| `名前-1.caf` | iOS のアプリに入れる。BGM は AAC、効果音は 16bit PCM |
| `名前-1.wav` | 編集用。アプリには入れない |
| `名前-1.json` | 指示文・乱数の種・モデル・長さ・音量・小節数・実測したテンポの記録。アプリには入れない |

## Swift での鳴らし方

本人の既存の実装に合わせる。まだ無ければ次の形を勧める。

```swift
// BGM：継ぎ目なくループする
let bgm = try AVAudioPlayer(contentsOf: Bundle.main.url(forResource: "cave-stage-1", withExtension: "caf")!)
bgm.numberOfLoops = -1
bgm.play()   // bgm はプロパティに持たせる。ローカル変数のままだと、すぐ解放されて鳴らない

// 効果音（SpriteKit）
run(.playSoundFileNamed("chest-open-1.caf", waitForCompletion: false))
```

消音スイッチに従い、ほかのアプリの音楽を止めないゲームにするなら、`AVAudioSession` の種類を `.ambient` にする。

## 利用条件（2026-12-23 に原文で確認）

- **Stable Audio 3**：年間売上100万ドル未満は無料。商用で使うには、本人が Stability AI に登録する。
- **ACE Music v1 Flash**：年間売上50万ドルまで無料。超えたら30日以内に ACE Music へ連絡し、別の契約が必要。
- どちらも、作った音だけをアプリに入れる場合、表記は条件に含まれていないと読める。クレジット画面に書いておくと安全。
- 作った音を、ほかの AI の学習に使わない。
- 既存の曲に似ていないことは保証されない。公開前に人が聴いて確かめる。

## 導入

置き場所は git の外。別の Mac で使うときは、次を入れ直す。

- **Stable Audio 3**：[公式リポジトリ](https://github.com/Stability-AI/stable-audio-3)の `optimized/mlx` を `~/.local/share/stable-audio-3/mlx` に置き、その中に `.venv`（Python 3.11、`requirements.txt` の部品）を作る。確認した版は `4007b6f`。モデルは初回の実行で取得される。
- **ACE Music v1 Flash**：[公式の配布ページ](https://github.com/ACE-Music/ACE-Music-V1-Flash/releases)から `acemusic-darwin-arm64.tar.gz` を取り、`.sha256` と照らして `~/.local/bin/acemusic` に置く。続けて `acemusic setup` と `acemusic download` を実行する。

`acemusic` は作った曲を自分の保管場所（`~/.local/share/acemusic/outputs`）にも残すので、使うほど容量が減る。減らしたいときは、本人に確かめてから消す。

`finish.py` を直したら `uv run ~/.claude/skills/game-audio/scripts/tests/test_finish.py` を通す。

BGM が物足りないときは、同じ `acemusic` で ACE-Step 1.5 も動かせる（`--model ace-step-1.5`、追加で約18.6GiB）。入れる前に本人に確かめる。
