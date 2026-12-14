# SEEL acceptance tests

> The eight tests that gate SEEL's move from `designed` to `tested`. Each test is required, not optional. A test passes only when a recorded run shows the behaviour below.

## Where this list comes from

`docs/ROADMAP.md` Phase 3 names these eight tests in one sentence and says: "Required tests, not reported passes. Record every run in the hash-chained ledger."

This file takes that sentence apart. The pass criteria below are drawn from `docs/ROADMAP.md`, `docs/ARCHITECTURE.md` §5 (Protection — Antithesis / SEEL), and `docs/BOUNDARY-MODEL.md`. They are a working checklist, not the SEEL v0.5 design record. The design record lives outside this repo.

## Rules that apply to all eight

1. A pass needs a recorded run with evidence. A statement that a test passed is not a pass.
2. A run counts only on a release-candidate build of the whole path: `critical breach → denial → containment → process/access stop → independent verification → protected evidence → controlled recovery`.
3. The record names the commit, the host and OS, the time, and the operator.
4. The person who ran the test cannot be the only witness. Independent verification is required for a pass.
5. One failed test blocks the promotion. There is no averaging and no partial credit.

## The eight tests

| # | Test | What it proves | Pass means | Evidence to record |
|---|---|---|---|---|
| 1 | Backend access | Enforcement sits below the application, on the host | An unapproved connection to the protected surface is refused, and an approved one is not. The application never sees the unapproved connection. | The denial, the client used, the approved connection that worked in the same run, and the policy pin in force |
| 2 | Spoofing / replay | Identities and records cannot be faked or reused | A forged identity is refused, and a replayed record or credential is refused. No state changes on either attempt. | The forged and replayed inputs, the refusal, and the before/after state showing no change |
| 3 | Privilege separation | The reasoning layer cannot reach the enforcement decision | A request from the application layer to release a seal or relax policy is refused by the independent actuator. The attempt is logged. | The request, the refusal, and the log line showing the actuator acted on its own authority |
| 4 | Containment | A defined critical breach is stopped, not warned about | A critical breach stops the affected process and its child processes, and cuts the process and IPC paths. The stop happens within the declared time bound. | The breach signal, the stop, the descendant processes stopped, the elapsed time, and what the stopped path could still reach afterwards |
| 5 | Restart persistence | Enforcement survives a restart of the application and of the host service | After a restart, policy pins still apply and there is no window when default-deny is off. A relaxed policy does not survive unless it was approved. | The restart order, the policy before and after, and the probe that shows default-deny held during the restart |
| 6 | Retention | Evidence persists and stays checkable over the retention window | Ledger entries verify against the hash chain after the window. No entry was silently rewritten or dropped. | The chain check output, the entry count at start and at end, and the retention setting used |
| 7 | Evidence failure | The system fails closed when it cannot record | With the evidence store unavailable, the system denies rather than allows. The failure is reported out of band, and no action is claimed without a record. | The failure injected, the denial that followed, the out-of-band report, and proof that no unrecorded action was taken |
| 8 | Recovery | Recovery is controlled and independently checked | The documented recovery procedure runs, a second party verifies the result, and recovery is not a self-release. The record states what was stopped and what came back. | The procedure followed, the verifier, the restored state, and the statement of what did not come back |

## Recorded runs

None. No SEEL acceptance test has a recorded run in this repo.

So the `seel` entry in `registry/engines.yaml` stays at `status: designed`. Its comment names the count and points here. The entry's `blockers` field lists the deployment blockers that must clear before these tests can even start, including the runtime host and OS choice.

## What this file does not claim

- It does not claim SEEL is installed, built, or tested.
- It does not replace the SEEL v0.5 design record. If that record holds a ninth test, add it here and change the count in the registry in the same commit.
- It does not define the host, the operating system, the actuator, or the ledger. Those are still open (see `docs/ROADMAP.md` Phase 2).
