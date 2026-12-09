---
name: lint-config-guard
description: >
  lint・型検査の設定をエージェントが緩めるのを止める PreToolUse フックを、プロジェクトにコミットできる形で作る。
  ECC の pre:config-protection が守らない部分が対象：pyproject.toml の [tool.ruff]・[tool.mypy] など共用ファイルの一部、
  Cargo.toml の [lints]、tsconfig の厳しさの設定、mypy・pyright・golangci・clippy の設定、husky・lefthook・pre-commit。
  共用ファイルは編集後の内容を組み立てて比べるので、依存関係の追加などは止めない。
  トリガー：「protect linter config」「lint guard」「prevent config tampering」「stop agent from disabling rules」、
  エージェントが lint のエラーをコードでなく設定で黙らせようとしたとき。
  Do NOT trigger for: 整形・lint を走らせるフック（それは auto-format-hook）、lint ルールそのものを作る依頼（それは custom-lint-rules）。
---

# Lint Config Guard

When a lint or type check fails, an agent is tempted to relax the rule instead of fixing the code. This PreToolUse hook refuses those edits and tells the agent what to do instead. Humans can still edit configs directly.

## Scope: what ECC does not already do

ECC's `pre:config-protection` blocks edits to standalone ESLint, Prettier, Biome, Ruff, Stylelint and markdownlint configs and their ignore files. It deliberately leaves out `pyproject.toml` and other shared files, and does not know type-checker, Go, Rust or git-hook-manager configs. This skill covers those, and gives teammates without ECC the same protection from inside the repository. The split is in [protected-configs.md](references/protected-configs.md).

## Steps

1. **List the configs the project has.** Check the tables in [protected-configs.md](references/protected-configs.md) against the repo; for shared files, check which protected sections exist.
2. **Write `.claude/scripts/hooks/lint-config-guard.py`** from [hook-script-template.md](references/hook-script-template.md). For a personal setup where ECC is enabled, remove the entries marked ECC; for a team repo, keep them.
3. **Register it** in the project's `.claude/settings.json`, merging into any existing `hooks`:

   ```json
   {
     "hooks": {
       "PreToolUse": [
         {
           "matcher": "Edit|Write|MultiEdit",
           "hooks": [
             { "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR\"/.claude/scripts/hooks/lint-config-guard.py", "timeout": 10 }
           ]
         }
       ]
     }
   }
   ```

4. **Test with fake payloads** before handing over, at least: a dependency added to `pyproject.toml` passes (exit 0); a narrowed `[tool.ruff.lint] select` is blocked (exit 2); an edit to ordinary source passes.

   ```bash
   printf '{"tool_name":"Edit","tool_input":{"file_path":"%s","old_string":"strict = true","new_string":"strict = false"}}' \
     "$PWD/pyproject.toml" | python3 .claude/scripts/hooks/lint-config-guard.py; echo "exit=$?"
   ```

## Contract the script must keep

- Read the tool input from stdin JSON. Hooks receive no `$TOOL_INPUT` argument or file-path environment variable.
- Block with exit 2 and a message on stderr that says why and what to do instead (fix the code, or ask the user).
- Judge shared files by their content after the edit, not by the file name, so unrelated edits go through.
- Allow creating a config that does not exist yet; the guard protects settings the project already chose.
- When the file cannot be parsed, allow and leave it to the project's own checks.

## Related

- Running formatters and linters after each edit: `auto-format-hook`.
- Project-specific rules with instructive messages: `custom-lint-rules`.
- Whole-project harness setup: `/mvh-setup` (the user runs it; it is not auto-invoked).
