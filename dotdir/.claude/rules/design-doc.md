# 設計書は、エージェント用の md と人の判断用の HTML に分ける

設計書・仕様書・RFC を新しく書くとき（brainstorming で設計を文書に残すときを含む）は、design-doc スキル（`~/.claude/skills/design-doc/`）を読み込み、同じ名前で2つ作る。`<名前>.md` はエージェントが読む正本で、短い箇条書きと表にする。`<名前>.html` は人が判断するための版で、構成・流れ・状態・データの関係を図にして読み手の負担を減らす。

対の HTML がある md を直したら、同じ作業の中で HTML も直す（md の冒頭に対の HTML の場所が書いてある）。

対象外：ADR（adr-authoring のとおり Markdown）、README・CLAUDE.md・AGENTS.md・SKILL.md、writing-plans の実装計画、Plan モードの計画、課題本文、対の HTML が無い既存の Markdown の設計書への追記、ほかのスキルやスクリプトが Markdown として読む文書（sdd 系の `docs/specs/`、`prereg.md` など）。プロジェクトの決まりが設計書の形式を指定しているときは、どうするかをユーザーに確かめる。
