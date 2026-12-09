---
name: repo-hygiene-audit
description: リポジトリの文書の腐り（コードと食い違った古い説明・リンク切れ・「現在は」と書いたまま放置された記述）を見つけ、ファイルごとに直し方（削除・参照先への置き換え・ADR 化・テスト化）を提案する。git の最終コミット日で古さを測る点検スクリプト付き。トリガー：「audit docs」「stale documentation」「repo hygiene」「documentation rot」「古いドキュメントを探して」「ドキュメント整理」、エージェントがリポジトリの古い記述を信じて誤った判断をしたとき、定期の点検。Do NOT trigger for: 文書の役割分担や置き場所の設計（ECC の living-docs-governance）、CLAUDE.md・スキル・規則の古いプロンプトの書き方の点検（/doctor prompt-audit）、ADR を書くこと自体（adr-authoring）。
---

# Repo Hygiene Audit

Agents trust every text file in a repository equally. A prose document that drifted from the code misleads them quietly. This skill finds those documents and proposes a fix for each one.

## Scope

| Question | Where it is answered |
|---|---|
| Which docs are stale, broken or contradicted by the code? | This skill |
| What role should each doc play, and where should it live? | `ecc:living-docs-governance` |
| Are CLAUDE.md, rules, skills and agent prompts written for older models? | `/doctor prompt-audit` |
| How do I write the ADR this audit recommends? | `adr-authoring` |

Factual drift inside CLAUDE.md or AGENTS.md (a command, path or directory that no longer exists) is in scope here.

## Workflow

### 1. Scan

```bash
python3 ~/.claude/skills/repo-hygiene-audit/scripts/scan_rot.py --root . --exclude 'docs/archive/*' > /tmp/rot.json
```

It lists Markdown files tracked by git and reports:

- `broken_links`: relative links whose target does not exist. Inline code is ignored, so `` `[text](url)` `` notation examples do not count.
- `current_state`: lines with "current state" wording in English or Japanese (currently, as of, 現在は, 今は, 現時点 …), with the file's last commit age.
- `stale_files`: files whose last commit is older than `--days` (default 90). Ages come from git, so a fresh clone does not reset them.
- `missing_code_paths`: backticked repo paths that do not exist. Only with `--code-paths`; noisy in docs that describe other projects.

The scan finds candidates. Whether a candidate is actually wrong needs reading the doc against the code.

### 2. Classify and verify

For each candidate, decide the type and check it against the source of truth (code, config, tests, manifests). Details and signals are in [rot-patterns.md](references/rot-patterns.md).

| Type | Risk | Default action |
|---|---|---|
| Executable artifact (test, schema, type def, lint config) | Low | Keep; breaks loudly when stale |
| ADR with status and date | Low | Keep |
| Prose description of the current system | High | Verify; replace with pointers or delete |
| Hand-written API list | High | Replace with a pointer to the OpenAPI spec or types |
| Inline architecture overview | Medium | Convert to an ADR or to tests |

Severity: **critical** when the doc contradicts the code; **warning** when it describes the current state and has not been touched for longer than `--days`; **info** when it is accurate now but will rot.

### 3. Report

Lead with counts (files scanned, broken links, critical, warning, info), then one block per flagged file:

```markdown
### <path>
- Type / Severity / Last commit: <type> / <severity> / YYYY-MM-DD
- Says: <the claim>
- Code shows: <the evidence, with file:line>
- Action: delete | replace with pointer | convert to ADR | convert to test
```

### 4. Propose fixes

- **Prose that duplicates code or config**: replace with pointers to the files that hold the truth, or delete.
- **A decision and its reasons**: convert to an ADR with `adr-authoring` (example in [adr-template.md](references/adr-template.md)).
- **A behavioral spec**: convert to a test, so CI enforces it.
- **A broken link**: fix the target or remove the link.

Apply fixes only when the user asks; the audit itself is read-only.

## Tips

- Run it monthly, or before handing a repository to a new agent setup.
- Put the broken-link check in CI: `scan_rot.py` exits 0 and prints JSON; fail the job when `broken_links` is not empty.
- Version numbers and counts written into prose ("42 checks", "v2.1") rot fastest. Point to where the number lives instead.
