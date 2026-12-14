# Orca Roadmap — Prioritized Suggestions

> From accepted architecture to demonstrable enforcement. Ordered by dependency: each item unblocks the next. Status labels follow the self-awareness taxonomy.

## Milestone: one integrated, inspectable release candidate

The single step that moves Apollyon from well-developed design to demonstrable enforcement:

`critical breach → denial → containment → process/access stop → independent verification → protected evidence → controlled recovery`

Nothing counts until that path passes end-to-end on recorded evidence.

## Phase 0 — Close the record gaps (no new code)

| # | Item | Why first |
|---|---|---|
| 0.1 | Restore or re-attach the missing source artifacts: Inheritance Atlas v1.0/v2.0, Inner Workings Checkpoint 1.1, prototype packages 0.1–0.6 | The state record says these are approved but not source-verifiable; every later claim inherits that hole |
| 0.2 | Resolve the legacy `AP-SRC` identifier collisions with an approved mapping | Prevents evidence references from pointing at the wrong artifact |
| 0.3 | Reconcile the Atlas-v2.0 discrepancy (generated in-thread, unattached, no successor approval) | A standing contradiction in the canon |
| 0.4 | Close or rework VacuaInterval PR #1 (its index overclaimed absent governance records) | Open PRs with overclaiming indexes violate status honesty |

## Phase 1 — Make the registry executable (designed → built)

| # | Item | Notes |
|---|---|---|
| 1.1 | ~~Turn `registry/engines.yaml` into a validated artifact~~ **DONE 2026-10-31** — `orca-registry` package: validator, CLI, 17 tests, CI on push/PR (matrix 3.10–3.12) | First code in this repo; the CI watch covers it |
| 1.2 | Implement the coordination event envelope as a library (intent, provenance, status, boundary tier, evidence reference) | The seamlessness contract, made concrete |
| 1.3 | Implement the three-channel model's promotion gate as a check: material crosses to canon only with evidence + coherence + constraint + record | The anti-corruption bridge, made enforceable |

## Phase 2 — Close the six deployment blockers

1. Select the runtime host and operating system (SEEL's unsatisfied deployment gate).
2. Publish inspectable source with reproducible tests (ApollyonCore kernel is the seed).
3. Establish authenticated owner/workload identities and protected keys.
4. Install independent network, process, and IPC enforcement.
5. Deploy the protected ledger, policy reference, and recovery procedure.
6. Run end-to-end containment tests: descendants, restart, replay, false-positive recovery.

## Phase 3 — Prove the milestone

Run the release-candidate path above under SEEL's eight acceptance tests (the pass criteria are in `docs/SEEL-ACCEPTANCE-TESTS.md`; the tests are backend access, spoofing/replay, privilege separation, containment, restart persistence, retention, evidence failure, recovery). Required tests, not reported passes. Record every run in the hash-chained ledger.

## Standing suggestions

- **Extend the CI watch** to this repository once Phase 1.1 lands code and workflows.
- **Repoint the Apollyon daily-status automation** to read from Helios's State Record on GitHub instead of the archived Perplexity Project.
- **Give QCore a telemetry feed** — it is the only engine already at `tested` status; a live approved feed would make it the first deployed engine and validate the promotion gate on real material.
- **Keep Orca itself Tier 2**: its service, when built, should be the demonstration that adaptive flexibility never becomes authority.
