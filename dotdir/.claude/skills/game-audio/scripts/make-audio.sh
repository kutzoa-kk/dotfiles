#!/bin/bash
# ゲームの BGM・効果音を、案の数だけ作って仕上げる。
# 使い方は --help を参照。
set -euo pipefail

usage() {
  cat <<'USAGE'
使い方: make-audio.sh <bgm|sfx> --name 名前 --prompt "英語の指示文" [オプション]

  --name NAME       ファイル名（英数字と - _）。案ごとに -1, -2 … が付く
  --prompt TEXT     英語の指示文
  --seconds N       長さ。既定は bgm 90、sfx 2
  --bpm N           BGM のテンポ。ループする BGM では必須。長さは4小節の倍数に丸める
  --count N         案の数。既定 3
  --seed N          最初の乱数の種。既定 1。案ごとに 1 ずつ増える
  --out-dir DIR     保存先。既定は ./GameAudio
  --no-loop         BGM をループ用に加工しない（勝利の曲など）
  --force           同じ名前のファイルを置き換える
USAGE
}

die() { echo "失敗：$1" >&2; exit 2; }

SCRIPTS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SA3="${GAME_AUDIO_SA3:-$HOME/.local/share/stable-audio-3/mlx/sa3}"
ACEMUSIC="${GAME_AUDIO_ACEMUSIC:-$HOME/.local/bin/acemusic}"
CROSSFADE=2
export HF_HUB_DISABLE_IMPLICIT_TOKEN=1   # 公開モデルなので、手元のトークンを送らない

case "${1:-}" in
  bgm) kind=bgm; seconds=90 ;;
  sfx) kind=sfx; seconds=2 ;;
  -h|--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac
shift

name="" prompt="" bpm="" count=3 seed=1 out_dir="GameAudio"; extra=()
while [ $# -gt 0 ]; do
  case "$1" in
    --no-loop|--force) extra+=("$1"); shift; continue ;;
    -h|--help) usage; exit 0 ;;
    --name|--prompt|--seconds|--bpm|--count|--seed|--out-dir) [ $# -ge 2 ] || die "$1 の値がありません" ;;
    *) die "知らない引数です：$1" ;;
  esac
  case "$1" in
    --name) name=$2 ;; --prompt) prompt=$2 ;; --seconds) seconds=$2 ;; --bpm) bpm=$2 ;;
    --count) count=$2 ;; --seed) seed=$2 ;; --out-dir) out_dir=$2 ;;
  esac
  shift 2
done
[ -n "$name" ] || die "--name が必要です"
[ -n "$prompt" ] || die "--prompt が必要です"
[[ "$name" =~ ^[A-Za-z0-9_-]+$ ]] || die "名前に使えるのは英数字と - _ だけです：$name"
[[ "$count" =~ ^[1-9][0-9]*$ ]] || die "--count は1以上の整数にしてください：$count"
[[ "$seed" =~ ^[0-9]+$ ]] || die "--seed は0以上の整数にしてください：$seed"
[[ "$seconds" =~ ^[0-9]+(\.[0-9]+)?$ ]] || die "--seconds は数で指定してください：$seconds"

loop=true
[[ " ${extra[*]-} " == *" --no-loop "* ]] && loop=false
[[ -z "$bpm" || "$bpm" =~ ^[1-9][0-9]*$ ]] || die "--bpm は1以上の整数にしてください：$bpm"
if [ "$kind" = bgm ]; then
  tool=$ACEMUSIC; model="ACE Music v1 Flash"; length=$seconds
  if $loop; then
    [ -n "$bpm" ] || die "ループする BGM には --bpm が必要です（1回だけ鳴らす曲なら --no-loop）"
    # 4小節の倍数に丸め、重ねる分と、テンポのずれや短めに終わる分の余裕を足す。
    length=$(awk -v s="$seconds" -v b="$bpm" -v c="$CROSSFADE" \
      'BEGIN{p=960/b; n=int(s/p+0.5); if(n<1)n=1; printf "%d", n*p*1.03+c+2}')
  fi
else
  tool=$SA3; model="Stable Audio 3 Small-SFX"; length=$seconds
fi
[ -x "$tool" ] || die "$model が入っていません（${tool}）。SKILL.md の「導入」を見てください"

work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
mkdir -p "$out_dir"
# 計画のうち、歌なし（zxx は言葉を含まないことを示す言語コード）・拍子・テンポを固定する。
{ echo "language: zxx"; echo "timesignature: 4"; [ -z "$bpm" ] || echo "bpm: $bpm"; } > "$work/plan.yaml"
failed=0
for ((i = 0; i < count; i++)); do
  id="$name-$((i + 1))"; s=$((seed + i)); raw="$work/$id.wav"
  if [ "$kind" = bgm ]; then
    cmd=("$tool" run "$prompt" --duration "$length" --seed "$s" --plan "$work/plan.yaml" -o "$raw" --json)
  else
    cmd=("$tool" --prompt "$prompt" --dit sm-sfx --decoder same-s --seconds "$length" --seed "$s" --out "$raw")
  fi
  if ! "${cmd[@]}" > "$work/log" 2>&1 < /dev/null; then
    echo "失敗（${id}）：$model が音を作れませんでした" >&2; tail -20 "$work/log" >&2
    failed=$((failed + 1)); continue
  fi
  uv run --quiet "$SCRIPTS/finish.py" --kind "$kind" --in "$raw" --name "$id" --out-dir "$out_dir" \
    --prompt "$prompt" --seed "$s" --model "$model" --crossfade "$CROSSFADE" --bpm "${bpm:-0}" \
    --expect-seconds "$length" ${extra[@]+"${extra[@]}"} || failed=$((failed + 1))
done
[ "$failed" -eq 0 ] || { echo "$count 案のうち $failed 案が失敗しました" >&2; exit 1; }
