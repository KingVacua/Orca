# AGENTS.md - KingVacua/Orca

## Process rules

- Work on a branch; never commit to `main`.
- Open a pull request; merge only when every job passed (green). Never merge red.
- Never weaken, skip or remove a check, a guard or a gate count.
- Leave deploy workflows, other workflows and branch protection alone unless the task names them.
- Do not edit shared copies (`.github/workflows/self-check.yml`, `.github/workflows/self-check-template.yml`, `.github/workflows/heal-schedules.yml`, `scripts/self_check.py`, `scripts/heal_missed_schedules.py`); their canonical files live in `KingVacua/pre-push-audit`.
- This repository has no `plans/knowledge/ci-causes.md`; record a CI cause in the pull request description and in `README.md` when a check changes.
- Heartbeat, self-check and heal write snapshots to the `status` branch only; never push them to `main`.
- No bypass, no token in argv, no force-push, no `--no-verify` in CI, no `|| true` on a push.

## Local checks before push

- One-time setup: `make setup` (creates `.venv` with PyYAML).
- All checks: `make test` (preflight, unit tests, registry validate, demo).
- Registry only: `make validate`; demo only: `make demo`; audit gates: `bash hooks/pre-push-audit.sh --check`.

## When a job fails

- Read the failing job log (Actions -> the red job), reproduce locally with `make test`, fix the cause, never silence the job, then push and wait for every job to pass.
- `test (3.10)`, `test (3.11)` and `test (3.12)` run `ci.yml`; `audit` runs the pre-push audit gates; `Render the template and compare` compares the self-check template.

## Required checks on main

- `test (3.10)`, `test (3.11)`, `test (3.12)`, `Render the template and compare`, `audit`.
