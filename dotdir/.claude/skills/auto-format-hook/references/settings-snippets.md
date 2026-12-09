# settings.json Hook Entry

Register the hook in the project's committed `.claude/settings.json`, so everyone who opens the repo gets it. `$CLAUDE_PROJECT_DIR` keeps the path valid whatever the current directory is.

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit",
        "hooks": [
          {
            "type": "command",
            "command": "\"$CLAUDE_PROJECT_DIR\"/.claude/scripts/hooks/post-edit-autoformat.sh",
            "timeout": 30
          }
        ]
      }
    ]
  }
}
```

Merge this into an existing `hooks` object rather than replacing it. A personal-only variant goes in `.claude/settings.local.json` (git-ignored) with the same shape.

## Living with ECC

When the ECC plugin is enabled in the same environment:

| Stack | ECC default | This hook |
|---|---|---|
| TS/JS | Records edited files; at Stop, formats them (Biome/Prettier) and runs `tsc --noEmit` | Drop the TS/JS branch unless teammates without ECC need it |
| Python | `ruff format --check` only; fixes only with `ECC_QUALITY_GATE_FIX=true`, logs only with `ECC_QUALITY_GATE_STRICT=true` | Formats, auto-fixes, reports remaining findings to Claude |
| Go | `gofmt` only with `ECC_QUALITY_GATE_FIX=true`; no lint | Formats and lints |
| Rust | Nothing | `cargo fmt` |

Both formatting the same file is harmless (formatters are idempotent), only slower.

## Verifying

1. Pipe a fake payload in (see [hook-patterns.md](./hook-patterns.md#testing-without-a-session)).
2. In a session, `/hooks` lists the registered hook; run `claude --debug` if it does not fire.

| Symptom | Likely cause |
|---|---|
| Never fires | Matcher typo, or the script is not executable |
| Fires but does nothing | Script reads a file path from an env var instead of stdin JSON |
| Output ignored | `hookSpecificOutput` without `hookEventName`, or non-JSON text on stdout |
| Slow edits | A crate- or repo-wide linter in the per-edit path; move it to a Stop hook or CI |
