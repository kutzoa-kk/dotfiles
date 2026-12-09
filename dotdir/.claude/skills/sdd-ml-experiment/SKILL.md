---
name: sdd-ml-experiment
description: >
  Set up a specification-driven ML project and its phase-gated experiments with anti-leakage and
  anti-p-hacking safeguards. Part A (new project) interviews the user and generates CLAUDE.md prime
  rules (anti-sycophancy, pre-registration), feature_availability.yaml, Pandera validation, a leakage
  checker, specs (00_HYPOTHESES, 02_METRICS with multiple-comparison correction, 05_SPLIT_POLICY) and
  experiment config. Part B (new experiment) adds Phase A/B/C gates, per-phase run scripts, pytest
  fixtures and Polars-first pipelines. Use when: "init ML project", "create ML scaffold", "new data
  analysis project", "new experiment", "create experiment", "set up ML experiment", "add experiment
  to project", setting up leakage-proof ML pipelines or a validation → prediction → holdout pipeline,
  or the user wants to "try a new model" or "test a hypothesis".
---

# SDD ML Project and Experiment Setup

Sets up a leakage-proof, p-hacking-resistant, specification-driven ML project (Part A) and phase-gated experiments inside it (Part B), each through a structured interview.

## Step 0: Detect Context

Check the target directory for the project scaffold:

```
project-root/
├── CLAUDE.md                          ← prime directives present?
├── src/schema/feature_availability.yaml
└── docs/specs/00_HYPOTHESES.md
```

| Scaffold | Request | Do |
|---|---|---|
| Absent | New project ("init ML project") | Part A only; offer Part B afterwards |
| Absent | New experiment | Part A, then Part B. Do not ask again what Part A already answered (task type, experiment tool, subject ID, compliance level) |
| Present | New experiment | Part B only; reuse the project's schema and specs |

Projects scaffolded earlier by the former `sdd-ml-init` skill have the same layout and count as "present".

---

# Part A: Project Setup

## A1. Interview

Read [references/project/interview_guide.md](references/project/interview_guide.md) for the full question set.

**Round 1** (single AskUserQuestion, 4 questions):
- Project name + task type (classification/regression/multi-task)
- Data modality + subject grouping field + constraints
- Experiment tool (Hydra+MLflow / W&B / Neptune / Custom)
- Compliance level (medical / research / minimal)

**Round 2** (up to 4 targeted questions based on Round 1):
- Feature lists (inference_available vs inference_unavailable)
- Split policy (CV strategy, hold-out strategy)
- Metrics, gate thresholds, and multiple comparison correction needs
- Primary hypothesis and analysis plan (for pre-registration)

After the interview, summarize all answers in a table and confirm before generating.

## A2. Create Directory Structure

```bash
python ~/.claude/skills/sdd-ml-experiment/scripts/init_project.py <project-dir>
```

This creates:

```
project-root/
├── docs/specs/   docs/experiments/
├── src/schema/   src/features/   src/models/
├── conf/
├── data/raw/     data/processed/
└── notebooks/
```

## A3. Generate Files

Generate in this order, reading the reference for each template.

- **Prime rules (`CLAUDE.md`)** — [references/project/prime_rules.md](references/project/prime_rules.md). 10 prime directives: rules 1-7 technical safeguards (routing, immutability, leakage, validation, tracking, split, gate); rule 8 anti-sycophancy; rule 9 pre-registration; rule 10 full reporting.
- **Pre-registration (`docs/specs/00_HYPOTHESES.md`)** — [references/project/spec_templates.md](references/project/spec_templates.md), section "00_HYPOTHESES.md": primary and secondary hypotheses, exploratory vs confirmatory separation, deviation log.
- **Schemas (`src/schema/`)** — [references/project/schema_templates.md](references/project/schema_templates.md): `feature_availability.yaml` (inference_available / inference_unavailable) and `data_validation.py` (Pandera: subject ID, feature columns, value ranges).
- **Specs (`docs/specs/`)** — [references/project/spec_templates.md](references/project/spec_templates.md): `05_SPLIT_POLICY.md`, `02_METRICS.md` (metrics, calibration, gate conditions, multiple comparison correction, hold-out one-shot protocol, reporting checklist), `01_DATA_DICTIONARY.md`, and `04_COMPLIANCE.md` only when compliance_level is "medical" or "research".
- **Experiment config (`conf/`)** — [references/project/experiment_config.md](references/project/experiment_config.md): `config.yaml` (Hydra, or the W&B variant), `model/baseline.yaml`, `features/default.yaml`, `split/group_kfold.yaml`.
- **Data access and enforcement (`src/`)** — from the same reference, `src/data_access.py` (centralized read-only raw data access). Copy `scripts/leakage_check.py` from this skill to `src/schema/leakage_check.py`.

## A4. Run Integrity Checks

If a feature matrix or split index already exists:

```bash
python src/schema/leakage_check.py \
    --schema src/schema/feature_availability.yaml \
    --features data/processed/feature_matrix.parquet \
    --split data/processed/split_index.json \
    --subject-col {{subject_id_field}}
```

## A5. Verify

- [ ] `feature_availability.yaml` lists match the interview answers
- [ ] `CLAUDE.md` contains all 10 prime directives (including anti-sycophancy, pre-registration, full reporting)
- [ ] `00_HYPOTHESES.md` has the primary hypothesis and exploratory/confirmatory separation
- [ ] `02_METRICS.md` has the multiple comparison correction section and reporting checklist
- [ ] Split policy matches the subject ID field and constraints
- [ ] Gate thresholds match the agreed values
- [ ] No `04_COMPLIANCE.md` when compliance_level is "minimal"
- [ ] `leakage_check.py` is present in `src/schema/`

Print the directory tree. Then continue to Part B if an experiment was requested.

---

# Part B: Experiment Setup

Adds to the project:
- **Phase-based progression** (A → B → C) with explicit gate conditions
- **Per-phase run scripts** and evaluator modules
- **Test infrastructure** (conftest.py, pytest.ini, test templates)
- **Polars-first** data processing templates
- **Feature engineering patterns** (builder + aggregator)

## B1. Interview

Read [references/experiment_interview.md](references/experiment_interview.md) for the full question set.

**Round 1** (single AskUserQuestion, up to 4 questions):
- Experiment name + location in project tree (e.g., `code/gcrs/kknb/exp002`)
- Prediction target + task type (regression / classification / multi-task)
- Phase structure: how many phases? What does each validate?
- Data sources: what raw data feeds this experiment?

**Round 2** (up to 4 targeted questions):
- Feature engineering: builder pattern, aggregation needs
- Model candidates + hyperparameter strategy
- Phase-specific gate conditions (metric + threshold per phase)
- Holdout protocol (one-shot? temporal? facility-based?)

After the interview, summarize all answers in a table and confirm before generating.

## B2. Create Experiment Directory

Run `python ~/.claude/skills/sdd-ml-experiment/scripts/init_structure.py <experiment-dir>` or create manually:

```
experiment-root/           # e.g., code/gcrs/kknb/exp002
├── CLAUDE.md              # Experiment-specific prime directives
├── conf/
│   ├── config.yaml        # Main Hydra config
│   ├── model/             # Model configs per phase
│   ├── features/          # Feature set definitions
│   └── split/             # Split strategy configs
├── src/
│   ├── data_access.py     # Centralized data loading
│   ├── split_generator.py # Split creation + validation
│   ├── features/          # Feature engineering
│   │   ├── __init__.py
│   │   └── feature_matrix_builder.py
│   ├── models/            # Phase evaluators + trainers
│   │   ├── __init__.py
│   │   ├── phase_a_evaluator.py
│   │   ├── phase_b_evaluator.py
│   │   └── direction_trainer.py  (or relevant trainer)
│   ├── analysis/          # Post-hoc analysis modules
│   │   └── __init__.py
│   └── schema/
│       ├── feature_availability.yaml
│       ├── data_validation.py
│       └── leakage_check.py
├── scripts/               # Phase run scripts
│   ├── run_phase_a.py
│   ├── run_phase_b.py
│   └── run_phase_c.py
├── tests/                 # Test infrastructure
│   ├── conftest.py        # Shared fixtures
│   └── test_*.py          # Per-module tests
├── data/
│   ├── raw/               # Read-only external data
│   └── processed/         # Generated artifacts
├── docs/
│   ├── specs/             # Pre-registered specs
│   │   ├── 00_HYPOTHESES.md
│   │   ├── 01_DATA_DICTIONARY.md
│   │   ├── 02_METRICS.md
│   │   └── 05_SPLIT_POLICY.md
│   └── experiments/       # Experiment reports
├── notebooks/             # EDA only (no implementation)
├── conftest.py            # Root pytest config
└── pytest.ini             # pytest settings
```

## B3. Generate Experiment Files

Generate in this order, reading the reference for each template.

### Experiment CLAUDE.md

Read [references/experiment_prime_rules.md](references/experiment_prime_rules.md). Generate an experiment-level CLAUDE.md with the same 10 prime directives as the project (Part A) plus:
- Phase progression rules (which phases exist, gate conditions)
- Data source paths
- Feature engineering constraints

### Phase Run Scripts

Read [references/phase_scripts.md](references/phase_scripts.md). Generate a `scripts/run_phase_X.py` for each phase. Each script loads config via Hydra, runs the phase evaluator/trainer, checks gate conditions, logs results to MLflow, and prints a PASS/FAIL verdict.

### Phase Evaluators and Trainers

Read [references/model_templates.md](references/model_templates.md). Generate in `src/models/`:
- **Phase A evaluator**: score construction, internal consistency, batch effects
- **Phase B evaluator**: CV training and prediction performance
- **Phase C evaluator**: one-shot holdout evaluation (gated by Phase B pass)
- **Trainer**: model training with CV, feature importance, OOF predictions

### Feature Engineering

Read [references/feature_templates.md](references/feature_templates.md). Generate in `src/features/`:
- **feature_matrix_builder.py**: combines data sources into the training matrix
- Additional builders as needed (e.g., step_aggregator for time series)

### Schema and Validation

Reuse the project templates from Part A ([references/project/schema_templates.md](references/project/schema_templates.md); `feature_availability.yaml`, `data_validation.py`, `leakage_check.py`) with Polars-compatible validation where appropriate.

### Specification Documents

Reuse the project spec templates ([references/project/spec_templates.md](references/project/spec_templates.md); `00_HYPOTHESES.md`, `02_METRICS.md`, `05_SPLIT_POLICY.md`), adding phase-specific gate conditions to `02_METRICS.md`.

### Hydra Configuration

Read [references/hydra_config.md](references/hydra_config.md). Generate Hydra configs adapted to the experiment's phase structure.

## B4. Generate Test Infrastructure

Read [references/test_templates.md](references/test_templates.md).

### pytest.ini
```ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = -v --tb=short
```

### conftest.py (root)
```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
```

### tests/conftest.py
Shared fixtures providing:
- Minimal synthetic datasets (Polars DataFrames)
- Mock config objects (OmegaConf DictConfig)
- Temporary directories for outputs
- Feature availability schema fixtures

### Test stubs for each generated module
For every `src/**/*.py` file generated, create a corresponding `tests/test_*.py` with:
- At least one test class
- Fixture-based setup
- Placeholder test that asserts the module is importable

The test stubs follow the TDD pattern: they should FAIL initially, guiding the user to implement the actual logic.

## B5. Run Integrity Checks

1. Run `python -m pytest tests/ --collect-only` to verify test discovery
2. Run `leakage_check.py` if the feature schema exists
3. Verify all generated files are syntactically valid Python

## B6. Verify

- [ ] Experiment directory matches the expected structure
- [ ] CLAUDE.md contains all 10 prime directives + phase rules
- [ ] Phase run scripts exist for each defined phase
- [ ] Test files exist for each src module
- [ ] feature_availability.yaml matches the interview answers
- [ ] Gate conditions in 02_METRICS.md match the interview answers
- [ ] pytest.ini and conftest.py are in place
- [ ] `pytest --collect-only` discovers all test files

Print the final directory tree, the test collection output, and confirm completion.

## Design Principles

These principles guide the templates; understanding them helps when adapting to edge cases.

### Phase Gates Prevent P-Hacking
Each phase must pass its gate conditions before the next phase begins. This prevents the common pattern of "trying everything until something works on holdout."

### One Module, One Responsibility
Each src module does exactly one thing. Evaluators evaluate, trainers train, builders build feature matrices. This keeps testing straightforward and prevents god-objects.

### Polars Over Pandas
Templates default to Polars for data processing. Polars is immutable by default, which aligns with the no-mutation principle and prevents accidental data corruption.
Exception: the Pandera schemas from Part A use the pandas API. To validate Polars frames directly, use `pandera.polars` (pandera>=0.20), as ml-experiment-traceability does.

Row order: joins and `group_by` do not guarantee row order (Polars 2 made the streaming engine the default for `collect()`, so this now shows up in practice). Model inputs and CV index arrays are built from row positions, so the templates sort by the key columns after every join or aggregation to keep runs reproducible. Keep that `.sort()` when adapting them. Polars 2 also removed several 1.x APIs and needs Python 3.11+; check the project's pinned Polars major version before copying code from older experiments, and run the validation tests once after a Polars upgrade (Pandera's Polars 2 support is not stated in its release notes).

### Tests As Documentation
The generated test stubs serve as executable documentation of expected behavior. When a new team member reads `test_phase_a_evaluator.py`, they immediately understand what Phase A is supposed to do.
