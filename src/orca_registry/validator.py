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

# Bounded input: refuse oversized records before looping over them.
MAX_ENGINES = 1000
MAX_FIELD_CHARS = 4096
MAX_NAME_CHARS = 128
MAX_LIST_ITEMS = 128

_SAFE_FIELD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_-]{0,31}\Z")
_CANONICAL_HOME_RE = re.compile(
    r"https://github\.com/KingVacua/[A-Za-z0-9._-]+/?\Z"
)
_SECRET_PREFIXES = (
    "ghp_",
    "gho_",
    "ghu_",
    "ghs_",
    "ghr_",
    "github_pat_",
    "sk-",
    "xox",
    "akia",
)


def _is_slug(value):
    """A name is a slug: lowercase letters, digits and inner hyphens only."""
    return isinstance(value, str) and _SLUG_RE.fullmatch(value) is not None


def _safe_field_name(value):
    """Return a short identifier safe to echo; never raw hostile text."""
    if (
        isinstance(value, str)
        and _SAFE_FIELD_RE.fullmatch(value) is not None
        and not value.lower().startswith(_SECRET_PREFIXES)
    ):
        return value
    return "<unsafe>"


def _safe_related(value):
    """Echo only a short slug-like related name; refuse hostile raw text."""
    if (
        isinstance(value, str)
        and _SLUG_RE.fullmatch(value) is not None
        and len(value) <= MAX_NAME_CHARS
    ):
        return value
    return None


def _label(name, index):
    """Engine label for messages. Invalid names are never echoed raw."""
    if isinstance(name, str) and len(name) <= MAX_NAME_CHARS and _is_slug(name):
        return f"engine {name}"
    return f"engine #{index + 1}"


def _valid_updated(value):
    if isinstance(value, (date, datetime)):
        return True
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not text or len(text) > 64:
        return False
    try:
        datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def _list_error(label, field, value):
    if not isinstance(value, list) or not value:
        return f"{label}: {field} must be a non-empty list"
    if len(value) > MAX_LIST_ITEMS:
        return (
            f"{label}: {field} must contain at most {MAX_LIST_ITEMS} items"
        )
    for item in value:
        if not isinstance(item, str) or not item:
            return f"{label}: {field} must contain only non-empty strings"
        if len(item) > MAX_FIELD_CHARS:
            return (
                f"{label}: {field} item is too long "
                f"(limit {MAX_FIELD_CHARS} characters)"
            )
    return None


def validate_registry(data):
    """Return a list of validation errors. Empty list means the registry is valid.

    Rules (each closes a corruption path from docs/KNOWLEDGE-INTEGRITY.md):
    - full definition: every required field present and non-empty
    - status honesty: status must come from the taxonomy
    - boundary legality: tier must be 0, 1, or 2
    - identity: names are unique slugs
    - provenance: canonical_home, when present, must be a KingVacua GitHub URL
    - references: related, when present, must name an existing engine
    - bounds: entry count, list lengths and field lengths are capped
    """
    errors = []

    if not isinstance(data, dict):
        return ["registry must be a mapping at the top level"]

    for field in REQUIRED_TOP_LEVEL:
        if field not in data:
            errors.append(f"missing required top-level field: {field}")
    for field in data:
        if field not in ALLOWED_TOP_LEVEL:
            errors.append(
                f"unknown top-level field: {_safe_field_name(field)}"
            )

    version = data.get("version")
    if "version" in data and (type(version) is not int or version < 1):
        errors.append("version must be a positive integer")

    updated = data.get("updated")
    if "updated" in data and not _valid_updated(updated):
        errors.append("updated must be an ISO date or timestamp string")

    engines = data.get("engines")
    if not isinstance(engines, list) or not engines:
        errors.append("engines must be a non-empty list")
        return errors
    if len(engines) > MAX_ENGINES:
        errors.append(
            f"engines must contain at most {MAX_ENGINES} entries "
            f"(got {len(engines)})"
        )
        return errors

    seen_names = set()
    related_refs = []
    for i, engine in enumerate(engines):
        label = f"engine #{i + 1}"
        if not isinstance(engine, dict):
            errors.append(f"{label}: entry must be a mapping")
            continue

        name = engine.get("name")
        label = _label(name, i)

        for field in engine:
            if field not in ALLOWED_ENGINE_FIELDS:
                errors.append(
                    f"{label}: unknown field: {_safe_field_name(field)}"
                )

        for field in REQUIRED_ENGINE_FIELDS:
            if field not in engine:
                errors.append(f"{label}: missing required field: {field}")

        if "name" in engine:
            if isinstance(name, str) and len(name) > MAX_NAME_CHARS:
                errors.append(
                    f"{label}: name is too long "
                    f"(limit {MAX_NAME_CHARS} characters)"
                )
            elif not _is_slug(name):
                errors.append(
                    f"{label}: name must be a slug matching {SLUG_PATTERN} "
                    "(lowercase letters, digits and hyphens)"
                )
            else:
                if name in seen_names:
                    errors.append(f"{label}: duplicate engine name")
                else:
                    seen_names.add(name)

        status = engine.get("status")
        if "status" in engine and (
            not isinstance(status, str) or status not in STATUS_TAXONOMY
        ):
            errors.append(
                f"{label}: status is not in the taxonomy "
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
            if not isinstance(value, str) or not value:
                errors.append(f"{label}: {field} must be a non-empty string")
            elif len(value) > MAX_FIELD_CHARS:
                errors.append(
                    f"{label}: {field} is too long "
                    f"(limit {MAX_FIELD_CHARS} characters)"
                )
            elif not value.strip():
                errors.append(f"{label}: {field} must be a non-empty string")

        for field in LIST_FIELDS:
            if field not in engine:
                continue
            problem = _list_error(label, field, engine.get(field))
            if problem:
                errors.append(problem)

        for field in ("related", "note"):
            if field in engine:
                value = engine.get(field)
                if not isinstance(value, str) or not value:
                    errors.append(f"{label}: {field} must be a non-empty string")
                elif len(value) > MAX_FIELD_CHARS:
                    errors.append(
                        f"{label}: {field} is too long "
                        f"(limit {MAX_FIELD_CHARS} characters)"
                    )
                elif not value.strip():
                    errors.append(f"{label}: {field} must be a non-empty string")

        if "related" in engine:
            value = engine.get("related")
            if isinstance(value, str) and len(value) <= MAX_FIELD_CHARS:
                related_refs.append((label, value))

        if "blockers" in engine:
            value = engine.get("blockers")
            if not isinstance(value, list) or len(value) > MAX_LIST_ITEMS or not all(
                isinstance(item, str)
                and item
                and len(item) <= MAX_FIELD_CHARS
                for item in value
            ):
                errors.append(
                    f"{label}: blockers must be a list of non-empty strings"
                )

        if "canonical_home" in engine:
            home = engine.get("canonical_home")
            if not (
                isinstance(home, str)
                and len(home) <= MAX_FIELD_CHARS
                and _CANONICAL_HOME_RE.fullmatch(home) is not None
            ):
                errors.append(
                    f"{label}: canonical_home must be a https URL under "
                    "github.com/KingVacua/"
                )

    for label, related in related_refs:
        if related in seen_names:
            continue
        target = _safe_related(related)
        if target is None:
            errors.append(f"{label}: related must name an existing engine")
        else:
            errors.append(
                f"{label}: related engine does not exist: {target}"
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
