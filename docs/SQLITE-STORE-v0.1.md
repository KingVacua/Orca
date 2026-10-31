# SQLite review store v0.1

Local candidate; not deployed enforcement. events.py refactors the previously delivered local module while retaining its public API. No existing registry CLI, build loop, workflow or governance file is changed.

Controls: BEGIN IMMEDIATE; atomic event/projection updates; expected versions; unique event IDs and per-task sequences; separate receipt metadata; parameterized SQL; immutable event/evidence triggers; foreign keys; synchronous FULL; trusted_schema OFF; extension loading disabled. Explicit creation in owner-private POSIX directories, database mode 0600; reject symlinks, hardlinked/shared files and unsupported schemas. Evidence intake is caller_reported only. Bootstrap is store.task_created, distinct from full task.created envelopes.

Limits: trusted local operator and store internals; no authentication, encryption, protected ledger, runner, time/resource budgets or SEEL installation. Same-user/privileged attackers can bypass triggers or replace files; path checks do not prove immunity to filesystem races. Replay checks state consistency, not authenticity or deleted tails. TaskProjection does not bind repository/paths; do not expose this slice to untrusted producers. No secrets in records. Store owns connections per thread. No automatic migration.

Local tests: 30 store contract tests and 12 envelope regressions passed. Prior 32 repository tests and original 30 memory-store tests were not rerun here; no remote CI claim. Failure tests include child exit before commit, projection failure, two-connection conflict and reopen. See attached execution log.

Workflow direction: draft, test, reassess/fix, retest, prepare exact commit, confirm, write, inspect CI/review. This does not grant standing write authority or amend confirmed baselines. CLI task: docs/tasks/CLI-TASK-001.md.
