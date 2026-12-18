# Hook Script Template

One script for all stacks. Copy it to `<project>/.claude/scripts/hooks/post-edit-autoformat.sh`, `chmod +x`, and delete the branches the project does not use.

Input contract (Claude Code hooks reference): the hook receives JSON on **stdin**; for `Edit`/`Write`/`MultiEdit` the edited file is `.tool_input.file_path` (absolute). There is no `CLAUDE_FILE_PATH` or `TOOL_INPUT` environment variable. `CLAUDE_PROJECT_DIR` is set to the project root.

Output contract: to feed text back to Claude without blocking, print `{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":"..."}}` and exit 0. `hookEventName` is required whenever `hookSpecificOutput` is used.

```bash
#!/usr/bin/env bash
# .claude/scripts/hooks/post-edit-autoformat.sh — PostToolUse hook (matcher: Edit|Write|MultiEdit)
# Formats the edited file, auto-fixes what the linter can fix, and reports the
# remaining findings to Claude. Never blocks: always exits 0.
set -uo pipefail

command -v jq >/dev/null 2>&1 || exit 0
file=$(jq -r '.tool_input.file_path // empty' 2>/dev/null)
[[ -n "$file" && -f "$file" ]] || exit 0

root="${CLAUDE_PROJECT_DIR:-$PWD}"
case "$file" in "$root"/*) ;; *) exit 0 ;; esac   # only files inside this project
rel="${file#"$root"/}"
cd "$root" || exit 0

has() { command -v "$1" >/dev/null 2>&1; }
bin() { [[ -x "node_modules/.bin/$1" ]] && echo "node_modules/.bin/$1"; }  # project-pinned JS tools only
report=""

case "$file" in
  *.py|*.pyi)
    if has ruff; then
      # Fix first (removals can leave blank lines). Never auto-remove unused imports (F401): an agent often
      # adds the import in one edit and uses it in the next; it is still reported below.
      ruff check --fix --unfixable F401 --quiet "$file" >/dev/null 2>&1
      ruff format --quiet "$file" >/dev/null 2>&1
      report=$(ruff check --output-format concise "$file" 2>&1) && report=""
    fi
    ;;
  *.ts|*.tsx|*.js|*.jsx|*.mjs|*.cjs|*.mts|*.cts)
    if biome=$(bin biome); then
      "$biome" check --write "$file" >/dev/null 2>&1
      report=$("$biome" lint "$file" 2>&1) && report=""
    elif prettier=$(bin prettier); then
      "$prettier" --write --log-level warn "$file" >/dev/null 2>&1
      if eslint=$(bin eslint); then report=$("$eslint" "$file" 2>&1) && report=""; fi
    fi
    if oxlint=$(bin oxlint); then
      out=$("$oxlint" "$file" 2>&1) || report="${report}${out}"
    fi
    ;;
  *.go)
    has gofmt && gofmt -w "$file" 2>/dev/null
    has goimports && goimports -w "$file" 2>/dev/null
    if has golangci-lint; then
      report=$(golangci-lint run "./$(dirname "$rel")" 2>&1) && report=""
    elif has go; then
      report=$(go vet "./$(dirname "$rel")" 2>&1) && report=""
    fi
    ;;
  *.rs)
    # Clippy checks the whole crate and is slow: run it in a Stop hook or CI, not here.
    has cargo && cargo fmt --quiet 2>/dev/null
    ;;
  *) exit 0 ;;
esac

report=$(printf '%s' "$report" | perl -pe 's/\e\[[0-9;]*[A-Za-z]//g' | sed '/^[[:space:]]*$/d' | head -30)
[[ -n "$report" ]] || exit 0
jq -n --arg ctx "Lint findings left in ${rel} after auto-format (fix the code, not the lint config):
${report}" '{hookSpecificOutput: {hookEventName: "PostToolUse", additionalContext: $ctx}}'
exit 0
```

## Design choices

- **Never block.** PostToolUse runs after the edit has happened; blocking cannot undo it. Report, and let the agent fix.
- **Project-pinned JS tools only** (`node_modules/.bin`). `npx --yes` would download and run whatever version the registry serves, on every edit.
- **Report only on failure.** Each linter's exit status decides whether there is anything to say; a clean run prints nothing and adds no context.
- **Strip ANSI with perl, not sed.** BSD sed on macOS does not understand `\x1b`.
- **Cap the output** (`head -30`) so one bad file cannot flood the context.
- **Stay inside the project.** Files outside `$CLAUDE_PROJECT_DIR` (scratch files, `~/.claude`) are skipped.

## Testing without a session

Pipe a fake payload in, from the project root:

```bash
printf '{"tool_name":"Write","tool_input":{"file_path":"%s"}}' "$PWD/src/bad.py" \
  | CLAUDE_PROJECT_DIR="$PWD" .claude/scripts/hooks/post-edit-autoformat.sh | jq .
```

Expect the file to be reformatted on disk, and JSON with `hookEventName: "PostToolUse"` only if findings remain.
