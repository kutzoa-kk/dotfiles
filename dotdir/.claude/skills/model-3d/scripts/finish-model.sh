#!/bin/bash
# GLB を Blender で仕上げ、点検に通ったものだけを iOS 用の USDZ として保存する。
# 使い方は --help を参照。処理の中身は finish.py、USDZ を読み込んでの点検は check_usdz.swift。
set -euo pipefail

SCRIPTS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/model-3d"
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT

die() { echo "失敗：$1" >&2; exit 1; }

# 点検の道具は、元のファイルが変わったときだけ作り直す
export MODEL_3D_CHECKER="$CACHE/check_usdz"
if [ ! "$MODEL_3D_CHECKER" -nt "$SCRIPTS/check_usdz.swift" ]; then
  mkdir -p "$CACHE"
  xcrun swiftc -parse-as-library -O "$SCRIPTS/check_usdz.swift" -o "$work/check_usdz" 2> "$work/swift.log" \
    || { cat "$work/swift.log" >&2; die "点検の道具（check_usdz.swift）を作れませんでした"; }
  mv -f "$work/check_usdz" "$MODEL_3D_CHECKER"
fi

if [ "${1:-}" = "--check-only" ]; then
  [ $# -eq 3 ] || die "使い方：finish-model.sh --check-only フォルダ report.json"
  "$MODEL_3D_CHECKER" "$2" "$3"; exit
fi

[ -x "$BLENDER" ] || die "Blender がありません（${BLENDER}）"
export MODEL_3D_WORK="$work/out"; mkdir "$MODEL_3D_WORK"
# Blender 自身の表示は記録に回し、finish.py が人に向けて書く文だけを 3番と4番から出す
code=0
"$BLENDER" -b --factory-startup --python-exit-code 70 -P "$SCRIPTS/finish.py" -- "$@" \
  3>&1 4>&2 > "$work/log" 2>&1 < /dev/null || code=$?
case "$code" in
  0|2) exit "$code" ;;
  10) exit 1 ;;  # finish.py が理由を伝えて止めた
  *) tail -20 "$work/log" >&2; die "Blender での処理が途中で止まりました（終了コード ${code}）" ;;
esac
