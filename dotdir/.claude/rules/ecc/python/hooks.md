---
paths:
  - "**/*.py"
  - "**/*.pyi"
---
# Python Hooks

> This file extends [common/hooks.md](../common/hooks.md) with Python specific content.

## PostToolUse Hooks

Format and lint each edited `.py` file with Ruff (`ruff check --fix`, then `ruff format`) and report what remains; the `auto-format-hook` skill sets this up as a project hook. Type-check the whole project (mypy/pyright) in a Stop hook or CI rather than after every edit.

## Warnings

- Warn about `print()` statements in edited files (use `logging` module instead)
