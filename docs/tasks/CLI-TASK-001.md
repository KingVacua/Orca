# CLI-TASK-001 — persistent local review workflow

Status: PROPOSED; not implemented. Depends on reviewed events/store commit and full-suite CI before merge.

Implement python -m orca_registry.tasks_cli using argparse. Preserve the existing registry CLI. Commands: init (explicit private DB creation), create (DRAFT bootstrap with task/context/revision/correlation/root ID), show, history, accept (event JSON), evidence-add (caller_reported only), verify (projection replay), export (consistent snapshot).

Rules: bounded UTF-8 JSON, duplicate-key rejection; no shell, eval, network, plugins, authorization grants, automatic merge or deployment. Read-only show/history connections; no silent chmod/migration. Explicit private export destination, no overwrite without flag, atomic output replacement. JSON output; stderr errors without private paths/tracebacks by default. Close all connections. Proposed exits: 0 success/duplicate, 2 invalid input, 3 conflict, 4 missing record, 5 storage/lock error.

Tests: subprocess coverage for every command; registry CLI regression; exit/reopen; duplicates/conflicts; missing task; malformed/oversized/duplicate-key JSON; schema refusal; read-only inspection; lock timeout; redaction; export collision and snapshot consistency; event replay. Run the entire repository suite and record exact commit/environment/results.

Done: create -> inspect -> accept -> exit -> reopen -> verify -> export, passing tests and inspected CI, approved branch/PR write. No deployment or independently witnessed evidence claim. Authentication, protected storage, independent enforcement, cross-context transfers and runner budgets remain excluded.
