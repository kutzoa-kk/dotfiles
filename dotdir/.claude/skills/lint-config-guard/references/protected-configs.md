# Protected Configuration Files

What the template protects, and how. "ECC" marks files that ECC's `pre:config-protection` already guards in an environment where the plugin is enabled.

## Whole file

| Area | Files | ECC |
|---|---|---|
| ESLint | `.eslintrc*`, `eslint.config.{js,mjs,cjs,ts,mts,cts}`, `.eslintignore` | yes |
| Prettier | `.prettierrc*`, `prettier.config.*`, `.prettierignore` | yes |
| Biome | `biome.json`, `biome.jsonc` | yes |
| Ruff (standalone) | `ruff.toml`, `.ruff.toml` | yes |
| Oxlint | `.oxlintrc.json` | no |
| Python type checkers / linters | `mypy.ini`, `.mypy.ini`, `pyrightconfig.json`, `.pylintrc`, `pylintrc`, `.flake8` | no |
| Go | `.golangci.{yml,yaml,toml,json}` | no |
| Rust | `clippy.toml`, `.clippy.toml`, `rustfmt.toml`, `.rustfmt.toml` | no |
| Git hook managers | `lefthook.yml`, `.pre-commit-config.yaml`, everything under `.husky/` | no |

ECC also guards Stylelint and markdownlint configs and `.shellcheckrc`; add them to `WHOLE_FILES` if a team repo needs them without ECC.

## Protected part of a shared file

ECC does not guard these files at all, because most of their content is not lint config.

| File | Protected part | Free to edit |
|---|---|---|
| `pyproject.toml` | `[tool.ruff*]`, `[tool.mypy*]`, `[tool.pyright]`, `[tool.basedpyright]`, `[tool.pylint*]`, `[tool.ty*]` | dependencies, metadata, other tools |
| `setup.cfg` | sections starting with `mypy`, `flake8`, `pylint` | everything else |
| `Cargo.toml` | `[lints]`, `[workspace.lints]` | dependencies, package metadata |
| `package.json` | `eslintConfig`, `prettier` keys | scripts, dependencies |
| `tsconfig*.json` | strictness keys: `strict*`, `noImplicit*`, `noUnused*`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noFallthroughCasesInSwitch`, `allowUnreachableCode`, `allowUnusedLabels`, `skipLibCheck`, `checkJs` | paths, include, outDir, target |

## Adding a project-specific file

Add the basename to `WHOLE_FILES`, a regex to `WHOLE_PATTERNS`, or a directory name to `PROTECTED_DIRS`. For a new shared file, add a branch to `protected_view()` that returns only the part to protect.
