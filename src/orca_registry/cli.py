"""Command-line interface for the Orca engine registry.

Usage:
    python -m orca_registry validate <registry.yaml>
    python -m orca_registry summary <registry.yaml>
    python -m orca_registry heartbeat <registry.yaml> <output.json>
"""

import datetime as _datetime
import json
import os
import sys

import yaml

from .validator import validate_registry, summarize


class RegistryError(Exception):
    """The registry file cannot be read or parsed. Message is user-facing."""


def _load(path):
    """Read the registry, raising RegistryError with one clear line on failure."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return yaml.safe_load(handle)
    except FileNotFoundError:
        raise RegistryError(f"registry not found: {path}") from None
    except IsADirectoryError:
        raise RegistryError(f"registry is a directory, not a file: {path}") from None
    except PermissionError:
        raise RegistryError(f"registry is not readable: {path}") from None
    except OSError as exc:
        raise RegistryError(f"cannot read {path}: {exc.strerror or exc}") from None
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        problem = getattr(exc, "problem", None) or "invalid YAML"
        raise RegistryError(f"invalid YAML in {path}{where}: {problem}") from None


def _validate_command(argv):
    if len(argv) != 1:
        print("usage: python -m orca_registry validate <registry.yaml>")
        return 2
    data = _load(argv[0])
    errors = validate_registry(data)
    summary = summarize(data)
    print(f"engines: {summary['engine_count']}")
    for status, count in sorted(summary["by_status"].items()):
        print(f"  {status}: {count}")
    if errors:
        print(f"\nINVALID — {len(errors)} error(s):")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("\nVALID — every engine fully defined with an honest status.")
    return 0


def _summary_command(argv):
    if len(argv) != 1:
        print("usage: python -m orca_registry summary <registry.yaml>")
        return 2
    data = _load(argv[0])
    print(json.dumps(summarize(data), indent=2))
    return 0


def _heartbeat_command(argv):
    """Validate the registry and write a machine-readable status snapshot.

    The heartbeat is Apollyon's pulse while the system is being built: a
    timestamped, evidence-honest projection of what exists right now. The
    snapshot records whether validation passed — it never converts a
    validation pass into a deployment claim.
    """
    if len(argv) != 2:
        print(
            "usage: python -m orca_registry heartbeat <registry.yaml> <output.json>"
        )
        return 2
    registry_path, output_path = argv
    data = _load(registry_path)
    errors = validate_registry(data)
    if not isinstance(data, dict):
        # Nothing to project: report the shape error instead of crashing.
        for error in errors:
            print(f"  - {error}")
        print(f"heartbeat not written: registry is not a mapping ({registry_path})")
        return 1
    # YAML may parse dates (e.g. `updated: 2026-10-31`) into date objects;
    # the snapshot is JSON, so coerce them to ISO strings.
    registry_updated = data.get("updated")
    if hasattr(registry_updated, "isoformat"):
        registry_updated = registry_updated.isoformat()
    engines = data.get("engines")
    if not isinstance(engines, list):
        engines = []
    snapshot = {
        "recorded_at": _datetime.datetime.now(
            _datetime.timezone.utc
        ).isoformat(),
        "registry": registry_path,
        "registry_version": data.get("version"),
        "registry_updated": registry_updated,
        "validation": "pass" if not errors else "fail",
        "validation_errors": errors,
        "summary": summarize(data),
        "engines": [
            {
                "name": engine.get("name"),
                "status": engine.get("status"),
                "boundary_tier": engine.get("boundary_tier"),
            }
            for engine in engines
            if isinstance(engine, dict)
        ],
    }
    parent = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(parent, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump(snapshot, handle, indent=2)
        handle.write("\n")
    print(f"heartbeat written: {output_path} ({snapshot['validation']})")
    return 0 if not errors else 1


_COMMANDS = {
    "validate": _validate_command,
    "summary": _summary_command,
    "heartbeat": _heartbeat_command,
}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in _COMMANDS:
        print(
            "usage: python -m orca_registry "
            "{validate|summary|heartbeat} <registry.yaml> [output.json]"
        )
        return 2
    try:
        return _COMMANDS[argv[0]](argv[1:])
    except RegistryError as exc:
        print(f"error: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
