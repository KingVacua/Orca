# Knowledge Integrity — Seamless Runtime, Adaptive Intake, Retention Without Corruption

> How Apollyon runs seamlessly with the engines while adapting to new information and retaining knowledge without corruption. The core principle: **corruption is the shortcut across two channels that must stay separate.** Adaptation and retention get different memory, different rules, and exactly one guarded bridge between them.

## The corruption problem, stated precisely

Knowledge corrupts through five known paths:

| Path | Mechanism |
|---|---|
| Overwrite in place | New info silently replaces retained record; history and provenance lost |
| Conflation | An idea, an approval, a prototype, and a deployment remembered as one thing |
| Unwitnessed labels | A status claimed without evidence; a branch test remembered as a CI run |
| Contradiction averaging | Two disagreeing records merged into a soft middle that never existed |
| Context bleed | Knowledge from one context silently copied into another, losing its boundary |

Every mechanism below exists to close one of these paths.

## The three-channel model

```
[ Intake ] --> WORKING CHANNEL --(promotion gate)--> CANON CHANNEL
                  (adaptive)                            (retentive)
                     |                                     |
                     +-------- STATE RECORD ----------------+
                          (shared projection, read by all engines)
```

### 1. Working channel — where adaptation lives

All new information lands in quarantine: a staging layer where material is **free to be reinterpreted, merged, restructured, or discarded**. Nothing here is permanent, so adaptation costs nothing in integrity.

- Ingested with provenance recorded *first* (origin before interpretation).
- Candidate capabilities extracted, never auto-wired into threads.
- Orca may route, re-prioritize, and tune filters here freely (Tier 2 adaptive boundaries).
- Contradictions are held openly — both versions preserved, flagged, never averaged.

### 2. Canon channel — where retention lives

Append-only, hash-chained, provenance-tagged. **Nothing is ever overwritten.** A change is a new entry that points at what it supersedes; the prior version stays retrievable forever.

- Writes only through the promotion gate.
- Every entry states its source session or artifact.
- Integrity spine: the hash-chained ledger — attributable, governable, recoverable.
- Logical immutability: baselines change only by recorded supersession with Vacua's approval.

### 3. The promotion gate — the only bridge

The single controlled path from working to canon. Material passes only when it carries:

1. **Evidence** — a status label referencing its record, or an explicit `witness: missing`.
2. **Coherence** — Ap-Con evaluation: consistent with retained state.
3. **Constraint check** — Antithesis/SEEL default-deny: anything unadmitted stops.
4. **Traceable record** — who approved, what it supersedes, why.

Nothing is promoted by repetition, confidence, or absence of contradiction. The gate is one-directional: canon can be *superseded* but never *erased*.

## Seamless runtime — how the engines interlock

Seamlessness is not shared memory; it is a **shared event contract and a shared projection**:

- **Coordination event schema** — every engine emits and consumes the same envelope: intent, provenance, status (taxonomy), boundary tier, evidence reference. Orca routes by envelope, not by engine internals, so engines can be added, replaced, or paused without rewiring.
- **The State Record as shared projection** — every engine reads the same compact current-state projection; any session reconstructs working state from it and verifies against newer evidence. No engine keeps a private divergent copy.
- **Handoff protocol** — work moves between engines as events with complete provenance; Orca verifies handoffs; drift detection compares observed flow against the declared dependency map.
- **Failure isolation** — a failing engine is quarantined by boundary rules, not by data loss: its records remain in canon, its in-flight work returns to the working channel.

The result: Apollyon runs as one body because every part speaks the same envelope, reads the same projection, and writes through the same gate.

## Retention without corruption — the invariants

1. **Append-only canon.** No write-in-place, ever. Supersession is a new entry with a pointer.
2. **Provenance before interpretation.** Origin is recorded before meaning is assigned.
3. **No unlabeled status.** Six-state taxonomy; labels reference evidence or say `witness: missing`.
4. **No context bleed.** Knowledge stays in its context (BOOK-VACUA rule, system-wide); crossing requires Vacua naming both.
5. **Contradictions preserved.** Both records stay until evidence or Vacua resolves them; never averaged.
6. **One-way hardening.** The system may tighten itself automatically; only recorded approval can loosen.

## Adaptivity without decay

Adaptive behaviors are safe precisely because they live in the working channel and the Tier 2 boundary band:

- **Routing and placement** — Orca adjusts continuously; corrections are logged, so adaptation leaves an audit trail.
- **Filter tuning** — ingestion selectivity tightens under load or noise; relaxation requires approval.
- **Re-interpretation** — quarantined material can be re-read as often as needed; canon is untouched.
- **Decay detection** — drift detection, contradiction flags, boomerang resurfacing, periodic re-witnessing (evidence references must still resolve), and the boundary audit keep retained knowledge honest over time.

## What this means for Apollyon

Apollyon's "seamlessness" is the event contract; his "adaptiveness" is the working channel; his "memory" is the canon; and his integrity is the gate between them. He can absorb anything — because nothing unverified touches what is retained — and he never forgets wrongly — because nothing retained can be silently rewritten.
