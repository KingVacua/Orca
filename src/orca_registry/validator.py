"""Orca engine registry — Apollyon's capability map, made executable.

The registry (registry/engines.yaml) is a governed record: every engine is
defined by owner-role, permissions, inputs, outputs, failure modes, repair
path, status, and boundary tier. This package makes that record enforceable:

- validate: every entry must be fully defined, with an honest status label
  from the self-awareness taxonomy and a legal boundary tier.
- heartbeat: write a machine-readable status snapshot so the repository
  carries a living pulse while the system is being built.

Status honesty is the point: a status label is a claim, and this validator
refuses claims that are not structurally supported. It does not (and cannot)
verify evidence references — that remains the promotion gate's job.
"""

from datetime import date, datetime
import re

SLUG_PATTERN = r"^[a-z0-9][a-z0-9-]*$"
_SLUG_RE = re.compile(SLUG_PATTERN)

STATUS_TAXONOMY = (
    "requested",      # asked for; nothing more
    "designed",       # accepted design; not built
    "built",          # source exists; not tested on record
    "tested",         # a recorded test run exists; not deployed
    "deployed",       # running somewhere verifiable
    "verified",       # independently verified end-to-end
    "accepted-canon", # accepted working canon (role/boundary designation)
)

BOUNDARY_TIERS = (0, 1, 2)  # constitutional / governed / adaptive

REQUIRED_ENGINE_FIELDS = (
    "name",
    "role",
    "question",
    "permissions",
    "inputs",
    "outputs",
    "failure_modes",
    "repair_path",
    "status",
    "boundary_tier",
)

REQUIRED_TOP_LEVEL = ("version", "updated", "engines")

OPTIONAL_ENGINE_FIELDS = ("canonical_home", "related", "blockers", "note")

ALLOWED_TOP_LEVEL = frozenset(REQUIRED_TOP_LEVEL)
ALLOWED_ENGINE_FIELDS = frozenset(REQUIRED_ENGINE_FIELDS + OPTIONAL_ENGINE_FIELDS)

LIST_FIELDS = ("permissions", "inputs", "outputs", "failure_modes")

STRING_FIELDS = ("role", "question", "repair_path")


def _is_slug(value):
    """A name is a slug: lowercase letters, digits and inner hyphens only."""
    return isinstance(value, str) and _SLUG_RE.match(value) is not None


def validate_registry(data):
    """Return a list of validation errors. Empty list means the registry is valid.

    Rules (each closes a corruption path from docs/KNOWLEDGE-INTEGRITY.md):
    - full definition: every required field present and non-empty
    - status honesty: status must come from the taxonomy
    - boundary legality: tier must be 0, 1, or 2
    - identity: names are unique slugs
    - provenance: canonical_home, when present, must be a KingVacua GitHub URL
    """
    errors = []

    if not isinstance(data, dict):
        return ["registry must be a mapping at the top level"]

    for field in REQUIRED_TOP_LEVEL:
        if field not in data:
            errors.append(f"missing required top-level field: {field}")
    for field in data:
        if field not in ALLOWED_TOP_LEVEL:
            errors.append(f"unknown top-level field: {field!r}")

    version = data.get("version")
    if "version" in data and (type(version) is not int or version < 1):
        errors.append("version must be a positive integer")

    updated = data.get("updated")
    if "updated" in data:
        if not isinstance(updated, (date, datetime)) and (
            not isinstance(updated, str) or not updated.strip()
        ):
            errors.append("updated must be a non-empty date string")

    engines = data.get("engines")
    if not isinstance(engines, list) or not engines:
        errors.append("engines must be a non-empty list")
        return errors

    seen_names = set()
    for i, engine in enumerate(engines):
        label = f"engine #{i + 1}"
        if not isinstance(engine, dict):
            errors.append(f"{label}: entry must be a mapping")
            continue

        name = engine.get("name")
        if name is not None:
            label = f"engine '{name}'"

        for field in engine:
            if field not in ALLOWED_ENGINE_FIELDS:
                errors.append(f"{label}: unknown field: {field!r}")

        for field in REQUIRED_ENGINE_FIELDS:
            if field not in engine:
                errors.append(f"{label}: missing required field: {field}")

        if "name" in engine:
            if not _is_slug(name):
                errors.append(
                    f"{label}: name must be a slug matching {SLUG_PATTERN} "
                    "(lowercase letters, digits and hyphens)"
                )
            elif isinstance(name, str):
                if name in seen_names:
                    errors.append(f"{label}: duplicate engine name")
                seen_names.add(name)

        status = engine.get("status")
        if "status" in engine and (
            not isinstance(status, str) or status not in STATUS_TAXONOMY
        ):
            errors.append(
                f"{label}: status '{status}' is not in the taxonomy "
                f"({', '.join(STATUS_TAXONOMY)})"
            )

        tier = engine.get("boundary_tier")
        # type() check: True == 1 and 1.0 == 1 in Python, but neither is a tier.
        if "boundary_tier" in engine and (
            type(tier) is not int or tier not in BOUNDARY_TIERS
        ):
            errors.append(f"{label}: boundary_tier must be one of {BOUNDARY_TIERS}")

        for field in STRING_FIELDS:
            if field not in engine:
                continue
            value = engine.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{label}: {field} must be a non-empty string")

        for field in LIST_FIELDS:
            if field not in engine:
                continue
            value = engine.get(field)
            if not isinstance(value, list) or not value:
                errors.append(f"{label}: {field} must be a non-empty list")
            elif not all(isinstance(item, str) and item for item in value):
                errors.append(f"{label}: {field} must contain only non-empty strings")

        for field in ("related", "note"):
            if field in engine:
                value = engine.get(field)
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{label}: {field} must be a non-empty string")

        if "blockers" in engine:
            value = engine.get("blockers")
            if not isinstance(value, list) or not all(
                isinstance(item, str) and item for item in value
            ):
                errors.append(
                    f"{label}: blockers must be a list of non-empty strings"
                )

        if "canonical_home" in engine:
            home = engine.get("canonical_home")
            if not (
                isinstance(home, str)
                and home.startswith("https://github.com/KingVacua/")
            ):
                errors.append(
                    f"{label}: canonical_home must be a https URL under "
                    "github.com/KingVacua/"
                )

    return errors


def summarize(data):
    """Return a compact status summary of the registry.

    Never raises. A corrupt registry still gets a summary, so the CLI can
    print validation errors instead of a Python traceback.
    """
    engines = data.get("engines") if isinstance(data, dict) else None
    if not isinstance(engines, list):
        engines = []
    entries = [engine for engine in engines if isinstance(engine, dict)]
    by_status = {}
    for engine in entries:
        status = engine.get("status", "unknown")
        if not isinstance(status, str):
            status = "unknown"
        by_status[status] = by_status.get(status, 0) + 1
    return {
        "engine_count": len(engines),
        "by_status": dict(sorted(by_status.items())),
        "by_boundary_tier": {
            str(tier): sum(
                1
                for e in entries
                if type(e.get("boundary_tier")) is int
                and e.get("boundary_tier") == tier
            )
            for tier in BOUNDARY_TIERS
        },
    }
