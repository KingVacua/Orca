# Build-and-Learning Loop v0.1 — local review slice

Owner-endorsed direction; implementation candidate, not deployed enforcement.

Integration: additive module `orca_registry.build_loop` in the existing setuptools-discovered package; standard-library unittest coverage under tests/. No new dependencies, CLI changes, registry changes, or constitutional amendments.

Task briefs require objective, assumptions, objection, next action, source revision, and acceptance criteria. Proposal transitions are DRAFT -> PLANNED -> CHALLENGED -> REVIEW_READY; stale sources or exhausted attempts block progress. REVIEW_READY is not completed execution or authorization. Evidence is caller-reported; witness remains missing.

Persistence: checkpoint() returns JSON for a caller to store; resume() validates and reconstructs it without executing actions. This is neither durable storage by itself nor an authenticated/tamper-resistant ledger. Never ingest an untrusted checkpoint as authoritative evidence.

Lessons remain same-context CANDIDATE records with no authority. They cannot amend policy or promote themselves. Cross-context requests are rejected by this API.

Run: PYTHONPATH=src python -m unittest discover -s tests -p 'test_build_loop.py' -v

Limitations: no execution adapter, independent policy validation, elapsed-time/resource metering, protected checkpoint storage, or automatic recovery of external side effects. Bounded attempts are implemented; time and resource budgets remain future work. Acceptance checks are externally supplied, not independently verified. Intellectual challenge is structurally required but its quality is not automatically assessed. No claim of subjective motivation or increased intelligence.

Remaining acceptance work: full existing suite/CI compatibility; safe external-action reconciliation; independent stop evidence; protected recovery; reviewed lesson promotion; explicit time/resource budget enforcement. This first slice does not claim all fifteen original acceptance criteria are implemented.

Sources inspected: Orca docs/GOVERNANCE.md (68b81bd9cee0e7fb9d22cfb9481e3728a0867f72), pyproject.toml (948997c5cc5d8e1dcf3d66b8322eecd95f7a6c21); package directory listing. Existing source and full baseline suite were not downloaded or executed. No claim of remote CI success.
