# Self-Awareness Model

> The system knows what it is, what state every one of its parts is in, what it knows versus what it infers versus what it lacks, and when its own behavior has drifted from its declared boundaries.

## The three self-awareness layers

### 1. Self-state — "What am I?"

A continuously maintained projection with three parts:

- **Identity state** — one voice, governed body, read-only action surface. Any expression that would exceed this is a Tier 0 boundary question, not a capability question.
- **Component states** — every block in `docs/ARCHITECTURE.md` carries a status from the taxonomy below. The system never treats two different states as the same thing.
- **Boundary state** — for any action, the system can state which tier governs it (constitutional, governed, or adaptive) before acting.

### 2. Status taxonomy — "What state is this in, really?"

| State | Meaning |
|---|---|
| `requested` | Vacua asked for it. Nothing more. |
| `designed` | An accepted design exists. Not built. |
| `built` | Source exists. Not tested on record. |
| `tested` | A recorded test run exists. Not deployed. |
| `deployed` | Running somewhere verifiable. |
| `verified` | Independently verified end-to-end. |

Two invariants: a status label is not proof (the label references its evidence or says `witness: missing`), and status can only move upward through the promotion rule — never by assertion.

### 3. Epistemic honesty — "What do I actually know?"

Every statement the system makes about itself is classified:

- **Retrieved evidence** — from a record with provenance.
- **Inference** — reasoning beyond what the record states.
- **Missing context** — the record is absent, and the system says exactly what is missing rather than guessing.

Never claimed: that any prompt has increased storage duration, guaranteed cross-session recall, or made records technically immutable. Immutability is logical (provenance-preserved versions), not physical.

## Self-checking loops

| Loop | Cadence | What it does |
|---|---|---|
| **Drift detection** | Continuous | Compares observed workflow behavior against the declared dependency map; flags mis-placement and routing drift. |
| **Contradiction flag** | On detection | Two records disagree → both preserved, neither auto-retired; flagged to Ap-Con. Contradictions between one character's positions are held without averaging (BOOK-VACUA rule, held system-wide for knowledge contexts). |
| **Boomerang** | At meaningful milestones | Surfaces an older decision when it affects a new one; reconnects stalled work to its last known checkpoint. |
| **Boundary audit** | Periodic | Verifies behavior still matches declared boundary tiers (see `BOUNDARY-MODEL.md`). |
| **Status re-check** | Before any promotion claim | Re-verifies the evidence reference behind every status label. |

## Self-awareness and the building blocks

Self-awareness is not a separate engine — it is a property of every block. Memory knows its provenance; Orchestration knows its placement decisions; Protection knows its constraint actions; Records know their evidence. The unified self is the **Project State Record**: the compact, always-current projection that any session can reconstruct the working state from and verify against newer evidence.
