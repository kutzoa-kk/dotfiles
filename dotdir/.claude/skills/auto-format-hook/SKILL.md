---
name: auto-format-hook
description: 編集のたびに整形と lint を走らせ、残った指摘を Claude に返す PostToolUse フックを、プロジェクトにコミットできる形（.claude/scripts/hooks/ と .claude/settings.json）で作る。ECC が既定で直さない Python・Go・Rust の整形と lint の指摘、および ECC を使わない仲間と共有するリポジトリが対象。トリガー：「format on save」「auto-format hook」「PostToolUse フック設定」「lint on save」「Ruff/golangci-lint/Biome のフック統合」「エージェントが毎回フォーマットを忘れる」。Do NOT trigger for: 手動でのコード整形そのもの、CI パイプライン設定、linter 設定ファイルの保護（それは lint-config-guard）、ECC が有効な個人の環境での TS/JS（ECC の stop:format-typecheck が担う）。
---

# Auto-Format PostToolUse Hook

A PostToolUse hook formats every edited file and hands the remaining lint findings back to Claude, so formatting no longer depends on the agent remembering an instruction.

## Scope: what ECC does not already do

With the ECC plugin enabled, TS/JS is formatted and type-checked at Stop. Python is only checked (`ruff format --check`), Go and Rust are not linted, and nothing reaches teammates who do not run ECC. This skill fills those gaps with a hook that lives in the repository. The full comparison is in [settings-snippets.md](./references/settings-snippets.md#living-with-ecc).

## Steps

1. **Detect the stack and tools.** Manifests: `package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`. Tools: Ruff (`ruff.toml` or `[tool.ruff]`), Biome (`biome.json[c]`), Prettier/ESLint/Oxlint in `node_modules/.bin`, `golangci-lint`, `cargo`. Keep only the branches the project uses.
2. **Write `.claude/scripts/hooks/post-edit-autoformat.sh`** from the template in [hook-patterns.md](./references/hook-patterns.md), then `chmod +x`.
3. **Register it** in `.claude/settings.json` as in [settings-snippets.md](./references/settings-snippets.md), merging into any existing `hooks`.
4. **Test before handing over**: pipe a fake payload for one bad and one clean file. The bad one must be reformatted on disk and produce JSON with `hookEventName: "PostToolUse"`; the clean one must print nothing.

## Contract the script must keep

- Read the edited path from stdin JSON `.tool_input.file_path`. Hooks get no file-path environment variable.
- Fix first, then format, then report only what the linter still flags. Do not auto-remove unused imports: the agent often adds an import in one edit and uses it in the next.
- Return findings as `{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":...}}`; print nothing when clean.
- Always exit 0. The edit has already happened; the hook informs.
- Use project-pinned tools (`node_modules/.bin`, the project's Ruff), never `npx --yes`.
- Keep per-edit work to one file. Crate- or repo-wide checks (Clippy, `tsc`) belong in a Stop hook or CI.

## Related

- Protecting lint configs from being loosened: `lint-config-guard`.
- Rules that standard linters cannot express: `custom-lint-rules`.
- Whole-project harness setup: `/mvh-setup` (the user runs it; it is not auto-invoked).
