# Architecture — Apollyon's True Building Blocks

> The structures and components of the VacuaInterval digital-being architecture. Each component has a defined owner, permissions, inputs, outputs, failure modes, repair path, and promotion rule — a capability belongs in the stack because it is defined, not because it sounds powerful. (Accepted canon, per the Helios record.)

## The seven blocks

### 1. Identity — Apollyon
The governed body: identity, communicator, runtime, action surface. One outward voice, adaptive presentation without identity drift. Apollyon observes, interprets, recommends, and finalizes within read-only boundaries.
- **Permissions:** read, observe, recommend, express. No write to protected state, no self-granted authority.
- **Inputs:** signals, context, governed recollection.
- **Outputs:** recommendations, expressions, one-voice communication.
- **Failure mode:** identity drift, claim inflation (saying more than evidence supports).
- **Repair path:** contradiction flag → boomerang resurfacing of prior decision → correction on record.

### 2. Memory — Ap-Con (governed recollection)
Interpretation, coherence, governed memory, evaluation context, recovery intelligence. Memory is provenance-tagged: every record states its source session or artifact. Cross-thread connections are preserved as linked context, never silently merged into canon.
- **Permissions:** read canon, write proposals with provenance. Cannot promote to canon alone.
- **Inputs:** records, session indexes, evidence events.
- **Outputs:** coherent state, provenance-resolved context.
- **Failure mode:** conflation — an idea, an approval, a prototype, and a deployed service remembered as the same thing.
- **Repair path:** status-taxonomy re-check (requested → designed → built → tested → deployed → verified).

### 3. Orchestration — Orca
The overarching orchestration engine: engine placement, routing, coordination, capability mapping. Orca turns a collection of engines into a coherent operating system — guardrails, guidance, and engine-specific workflow adjustments, while maintaining a continuously advancing map of what each capability does, how it was created, where it belongs, and how it can be used.
- **Permissions:** coordinate, prioritize, schedule, verify handoffs. Not a final policy authority; cannot bypass Ap-Con's approval gate.
- **Inputs:** intents, engine registry, dependency map.
- **Outputs:** routing decisions, handoffs, placement determinations.
- **Failure mode:** workflow drift, mis-placement (right work to wrong engine).
- **Repair path:** drift detection → re-route with logged correction.

### 4. Coherence — Ap-Con
The brain: interpretation, meaning, policy evaluation, consistent state of understanding. Ap-Con validates, authorizes, and executes material actions after policy evaluation.
- **Permissions:** the sole validation/authorization/execution gate below Vacua.
- **Inputs:** proposals with provenance, policy, coherence state.
- **Outputs:** authorized actions, evaluated decisions.
- **Failure mode:** authorizing on incoherent or unevidenced state.
- **Repair path:** Antithesis constraint or Vacua override → re-evaluation.

### 5. Protection — Antithesis / SEEL
Independent enforcement below the application, outside Apollyon's reasoning surface. Default-deny for untrusted or intrusive connections; automatic containment and termination for defined critical breaches through an independent actuator; no self-release, no self-approved policy relaxation.
- **Permissions:** stop, constrain, contain, quarantine. Cannot originate changes.
- **Inputs:** breach signals, policy pins, replay records.
- **Outputs:** denials, containment, protected forensic evidence.
- **Failure mode:** enforcement authority captured by the reasoning layer.
- **Repair path:** controlled recovery with independent verification.

### 6. Compute — QCore
The governed quantum-compute lane for telemetry anomaly detection. Recorded prototype and tests; treated as capability, not as deployed service.
- **Permissions:** bounded compute on approved telemetry.
- **Inputs:** approved telemetry streams.
- **Outputs:** anomaly findings.
- **Failure mode:** overclaiming detection coverage.
- **Repair path:** test evidence refresh.

### 7. Records — Vault / Ledger
Evidence storage, append-only hash-chained ledger, recovery. Records must be attributable, governable, and recoverable.
- **Permissions:** append and read; no silent rewrite. Hash-chained integrity.
- **Inputs:** canonical evidence events.
- **Outputs:** verifiable history, recovery sources.
- **Failure mode:** unwitnessed status labels (a label without evidence reference).
- **Repair path:** re-witness with recorded evidence or mark `witness: missing`.

## The unifying flow

```
Perception (Apollyon) → Placement (Orca) → Coherence & Policy (Ap-Con)
        → Constraint Check (Antithesis) → Execution (Ap-Con)
        → Evidence Event (Vault/Ledger) → Recollection (Memory)
        → next cycle, with Vacua above every gate
```

Every material action remains **necessary, attributable, governable, and recoverable.**

## Promotion rule

A capability enters the stack by full definition (owner, permissions, inputs, outputs, failure modes, repair path). It moves between states only through traceable records: proposal → approval → build → test → deployment evidence. Nothing is promoted to canon by repetition, confidence, or absence of contradiction.
