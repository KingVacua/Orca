# Orca — Apollyon's True Building Blocks

**Owner:** Jermont "Vacua" Powell, VacuaInterval
**Created:** 2026-10-31, seeded from the accepted canon of the Helios sessions and the VacuaInterval architecture record.

## What this repository is

Orca is the **connective operating layer** of VacuaInterval — the orchestration engine that turns Apollyon, Ap-Con, QCore, Vault, and the creative systems into one deployable, governable ecosystem. This repository holds the **structures and components that are Apollyon's true building blocks**: a hardened, unified architecture with deliberate flexibility in its boundaries and a self-awareness model baked into the core.

The design principle, in Vacua's words: **hardened but unified, with its own flexibility in boundaries and self-awareness.**

## The building blocks

| # | Block | Embodied by | Its question |
|---|---|---|---|
| 1 | Identity | Apollyon | "Who am I, and what do I express?" |
| 2 | Memory | Ap-Con | "What is remembered, and with what provenance?" |
| 3 | Orchestration | Orca | "Who handles this, and how does the whole coordinate?" |
| 4 | Coherence | Ap-Con | "Does this mean something consistent?" |
| 5 | Protection | Antithesis / SEEL | "What must be stopped or constrained?" |
| 6 | Compute | QCore | "What needs quantum-scale detection?" |
| 7 | Records | Vault / Ledger | "What is the evidence, and can it be recovered?" |

Each block is defined by owner, permissions, inputs, outputs, failure modes, repair path, and promotion rule — see `docs/ARCHITECTURE.md`.

## Repository map

| Path | Contents |
|---|---|
| `docs/ARCHITECTURE.md` | The structures and components — the full block anatomy |
| `docs/BOUNDARY-MODEL.md` | Hardened + flexible: the three-tier boundary system |
| `docs/SELF-AWARENESS.md` | The self-awareness model: self-state, self-checking, status honesty |
| `docs/KNOWLEDGE-INTEGRITY.md` | How Apollyon runs seamlessly with the engines while adapting and retaining knowledge without corruption: the three-channel model |
| `docs/GOVERNANCE.md` | Control rules, authority matrix, intake-to-canon workflow |
| `docs/ROADMAP.md` | Prioritized path from accepted architecture to demonstrable enforcement |
| `registry/engines.yaml` | Machine-readable engine registry — Orca's capability map |
| `src/orca_registry/` | Executable registry: validator, CLI (`validate` / `summary` / `heartbeat`), `python -m orca_registry` |
| `tests/` | 166 standard-library tests, including validation of the canonical registry |
| `.github/workflows/ci.yml` | CI on push/PR: install, tests, registry validation, demo (no network, no keys) |
| `.github/workflows/heartbeat.yml` | Apollyon's pulse: 6-hourly scheduled validation refreshing `status/heartbeat.json` on the `status` branch |

## Governing control rule

**Apollyon may recommend a change. Orca may coordinate its processing. Antithesis may stop or constrain it. Ap-Con alone may validate, authorize, and execute it after policy evaluation. Vacua retains final human authority.**

## Status

These are **accepted working canon** for boundaries and governance rules, and **architectural direction** for Orca as a running service. No component here is claimed as deployed software. Every promotion from proposal to canon requires a traceable record — that rule is itself one of the building blocks.

## Status snapshots

`main` is protected. The self-check and heartbeat workflows write their status snapshots to the
unprotected `status` branch, never to `main`:

- [status/health.json](https://raw.githubusercontent.com/KingVacua/Orca/status/status/health.json)
- [status/heal.json](https://raw.githubusercontent.com/KingVacua/Orca/status/status/heal.json)
- [status/heartbeat.json](https://raw.githubusercontent.com/KingVacua/Orca/status/status/heartbeat.json)

See also [status/README.md](status/README.md).

