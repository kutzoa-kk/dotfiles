# 出どころ

- 取得元：https://github.com/fkubota/understand-mode （MIT ライセンス。`LICENSE` を参照）
- コミット：`89ebc91d3826676b6523d31092d90b9018907b69`
- 写した日：2026-11-21
- 写した範囲：`skill/understand/` 以下と `LICENSE`。開発用の `dev/` は写していない

## 手を入れたファイル

分からなかった文を書き方の決まり（`~/.claude/japanese-style-guide.md`）へ戻す変更と、Codex の会話を分岐して使うための変更を入れた。

| ファイル | 変更 |
| --- | --- |
| `app/public/confusions.js` | 新規。付箋から「質問」「詳しく」「用語」の記録を組み立てる `collectConfusions` |
| `app/public/index.html` | `confusions.js` を `app.js` の前に読み込み、案内を両ツール共通の表現にする |
| `app/public/app.js` | `finishWith` で `confusions` を添えて送り、待機中の案内を共通化 |
| `app/server.js` | `sanitizeConfusions` と記録保存、`--provider claude\|codex` に応じた呼び出しと終了処理 |
| `app/codex-provider.js` | 新規。Codex app-server の分岐・追質問・権限制御・分岐削除 |
| `SKILL.md` | 記録を決まりへ戻す手順と、Claude Code / Codex それぞれの起動手順 |
| `agents/openai.yaml` | 新規。Codex でも明示的に呼び出すスキルとして扱う |
| `app/server.js` | 設計書の HTML を開く `--doc`。外枠のページ、読み取り用の合言葉で設計書のフォルダを配る `/files/`（sandbox の CSP 付き、文書と画像だけ）、橋の差し込み、答える側へ設計書と正本の場所を伝える `ASK_SYSTEM`。合言葉の比較を `sameToken`・`hostOk` に切り出した |
| `app/public/doc.html`・`doc.css`・`doc-frame.js` | 新規。設計書を sandbox の iframe に入れ、横の欄で質問・続けての質問・終了を行う外枠 |
| `app/public/doc-bridge.js` | 新規。設計書の中で、選んだ文を外枠へ送り、保存領域をその場限りの入れ物に差し替える |

試験は dotfiles の `.bin/tests/test_understand_*.py`（`make test-understand`）。参考リポジトリの新しい版を取り込むときは、上の変更箇所を見比べる。
