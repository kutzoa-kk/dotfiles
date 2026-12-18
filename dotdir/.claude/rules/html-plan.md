# 計画は、人が判断する HTML と、エージェントが実行する Markdown に分ける

Claude Code で着手前に計画を示すときは、作業の大きさで立て方を分ける。共通方針（AGENTS.md）の「短い計画を示してから着手する」を、Claude Code ではこのとおりに行う。

| 作業 | 計画の立て方 |
|---|---|
| 1〜2ファイルで、すぐ戻せる変更 | 会話の中で短い計画を示す |
| 複数ファイルにまたがる実装・設計変更 | html-plan スキルで、人が決めることを載せた HTML 1枚を作り、返答を待つ。返答を受けたら superpowers:writing-plans で実行用の Markdown の計画を作り、そこから実装する |
| 何を作るかを決める設計書・仕様書 | design-doc スキル（md と HTML の対） |
| 決めたことの記録 | adr-authoring スキル |

- html-plan を使う場面では、Plan モードに自分から入らない。人が Plan モードに切り替えたときは、Plan モードの手順に従う。
- 仕上がった HTML（`*.packed.html`）は大きいので、会話に読み戻さない。返答は、人が貼った Markdown で受け取る。
- この決まりは Claude Code だけのもの。Codex・agy は共通方針のとおりに計画を示す。
