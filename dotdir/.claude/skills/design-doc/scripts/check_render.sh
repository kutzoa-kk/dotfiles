#!/usr/bin/env bash
# 設計書 HTML をヘッドレス Chrome で開き、Mermaid の図が描けたかを数える。
# 使い方: check_render.sh <file.html>
# 終了コード: 0 = すべて描けた / 1 = 描けない図か構文エラーがある / 2 = 使い方・環境の誤り
set -euo pipefail

file="${1:-}"
if [[ -z "$file" || ! -f "$file" ]]; then
  echo "使い方: $0 <file.html>" >&2
  exit 2
fi

chrome="${CHROME_BIN:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
if [[ ! -x "$chrome" ]]; then
  echo "Chrome が見つかりません: $chrome（CHROME_BIN で指定できます）" >&2
  exit 2
fi

abs="$(cd "$(dirname "$file")" && pwd)/$(basename "$file")"
profile="$(mktemp -d)"
trap 'rm -rf "$profile"' EXIT

# CDN から Mermaid を読むため、描画を待つ時間を長めに取る
dom="$("$chrome" --headless=new --disable-gpu --no-first-run --user-data-dir="$profile" \
  --virtual-time-budget=15000 --dump-dom "file://$abs" 2>/dev/null || true)"

if [[ -z "$dom" ]]; then
  echo "Chrome で開けませんでした: $abs" >&2
  exit 2
fi

# 一致が0件でも止まらないよう、数えるだけの grep は失敗を無視する
count() { { grep -oE "$1" <<<"$dom" || true; } | wc -l | tr -d ' '; }
total="$(count 'class="mermaid"')"
rendered="$(count 'data-processed="true"')"
errors="$(count 'Syntax error in text|Parse error on line')"

ng=0
echo "Mermaid の図: ${total} 個 / 描けた: ${rendered} 個 / 構文エラー: ${errors} 個"
if [[ "$total" -eq 0 ]]; then
  echo "注意: Mermaid の図がありません。設計書なら図を置いてください。"
fi
if [[ "$rendered" -ne "$total" || "$errors" -ne 0 ]]; then
  echo "NG: 描けていない図があります。ブラウザで開いてエラーの出た図を直してください。"
  ng=1
fi

# エージェント用の md（同じ名前）と、互いの参照を確かめる
html_name="$(basename "$abs")"
md="${abs%.*}.md"
md_name="$(basename "$md")"
if [[ ! -f "$md" ]]; then
  echo "注意: エージェント用の ${md_name} がありません（ユーザーが不要と言った場合だけ省けます）。"
else
  if grep -qF "$md_name" "$abs"; then
    echo "対の md: ${md_name} を HTML から参照しています"
  else
    echo "NG: HTML に ${md_name} へのリンクがありません。冒頭の節に置いてください。"
    ng=1
  fi
  if grep -qF "$html_name" "$md"; then
    echo "対の HTML: ${md_name} の中で ${html_name} を参照しています"
  else
    echo "NG: ${md_name} に ${html_name} への参照がありません。冒頭の1行を戻してください。"
    ng=1
  fi
fi

if [[ "$ng" -ne 0 ]]; then
  exit 1
fi
echo "OK"
