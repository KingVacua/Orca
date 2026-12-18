"""Command-line interface for the Orca engine registry.

Usage:
    python -m orca_registry validate <registry.yaml>
    python -m orca_registry summary <registry.yaml>
    python -m orca_registry heartbeat <registry.yaml> <output.json>
"""

import datetime as _datetime
import json
import os
import stat
import sys
import tempfile

import yaml

from .validator import validate_registry, summarize

MAX_REGISTRY_BYTES = 1024 * 1024

_USAGE = {
    "validate": "usage: python -m orca_registry validate <registry.yaml>",
    "summary": "usage: python -m orca_registry summary <registry.yaml>",
    "heartbeat": (
        "usage: python -m orca_registry heartbeat <registry.yaml> <output.json>"
    ),
}
_TOP_USAGE = (
    "usage: python -m orca_registry "
    "{validate|summary|heartbeat} <registry.yaml> [output.json]"
)


class RegistryError(Exception):
    """The registry file cannot be read or parsed. Message is user-facing."""


def _load(path):
    """Read the registry, raising RegistryError with one clear line on failure."""
    try:
        with open(path, "rb") as handle:
            raw = handle.read(MAX_REGISTRY_BYTES + 1)
    except FileNotFoundError:
        raise RegistryError(f"registry not found: {path}") from None
    except IsADirectoryError:
        raise RegistryError(f"registry is a directory, not a file: {path}") from None
    except PermissionError:
        raise RegistryError(f"registry is not readable: {path}") from None
    except (TypeError, ValueError):
        raise RegistryError(f"invalid registry path: {path}") from None
    except OSError as exc:
        raise RegistryError(f"cannot read {path}: {exc.strerror or exc}") from None
    if len(raw) > MAX_REGISTRY_BYTES:
        raise RegistryError(
            f"registry is too large (limit {MAX_REGISTRY_BYTES} bytes): {path}"
        )
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise RegistryError(f"registry is not valid UTF-8: {path}") from None
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        problem = getattr(exc, "problem", None) or "invalid YAML"
        raise RegistryError(f"invalid YAML in {path}{where}: {problem}") from None
    except RecursionError:
        raise RegistryError(f"invalid YAML in {path}: nesting too deep") from None


def _print_findings(path, errors):
    for error in errors:
        print(f"INVALID: {path}: {error}")


def _validate_command(argv):
    if len(argv) != 1:
        print(_USAGE["validate"])
        return 2
    path = argv[0]
    data = _load(path)
    errors = validate_registry(data)
    if errors:
        _print_findings(path, errors)
        return 1
    summary = summarize(data)
    print(f"engines: {summary['engine_count']}")
    for status, count in sorted(summary["by_status"].items()):
        print(f"  {status}: {count}")
    print("\nVALID — every engine fully defined with an honest status.")
    return 0


def _summary_command(argv):
    if len(argv) != 1:
        print(_USAGE["summary"])
        return 2
    path = argv[0]
    data = _load(path)
    errors = validate_registry(data)
    if errors:
        _print_findings(path, errors)
        return 1
    print(json.dumps(summarize(data), indent=2, sort_keys=True))
    return 0


def _ensure_no_symlink(path, label):
    if os.path.islink(path):
        raise RegistryError(f"{label} is a symlink: {path}")
    parent = os.path.dirname(path)
    if parent and os.path.islink(parent):
        raise RegistryError(f"{label} directory is a symlink: {parent}")


def _write_output(path, content):
    """Write one file atomically; a failed write keeps the previous file intact."""
    try:
        target = os.path.abspath(os.fspath(path))
    except (TypeError, ValueError):
        raise RegistryError(f"invalid output path: {path}") from None
    if "\x00" in target:
        raise RegistryError(f"invalid output path: {path}")
    try:
        _ensure_no_symlink(target, "heartbeat output")
        if os.path.exists(target):
            info = os.stat(target)
            if stat.S_ISDIR(info.st_mode):
                raise RegistryError(f"heartbeat output is a directory: {path}")
            if not stat.S_ISREG(info.st_mode):
                raise RegistryError(
                    f"heartbeat output is not a regular file: {path}"
                )
            if stat.S_IMODE(info.st_mode) & 0o222 == 0:
                raise RegistryError(f"heartbeat output is not writable: {path}")
            mode = stat.S_IMODE(info.st_mode)
        else:
            mode = 0o644
        parent = os.path.dirname(target)
        os.makedirs(parent, exist_ok=True)
        _ensure_no_symlink(target, "heartbeat output")
        parent_info = os.stat(parent)
        if not stat.S_ISDIR(parent_info.st_mode):
            raise RegistryError(f"heartbeat directory is not a directory: {parent}")
        if stat.S_IMODE(parent_info.st_mode) & 0o222 == 0:
            raise RegistryError(f"heartbeat directory is not writable: {parent}")
        temp_path = None
        try:
            fd, temp_path = tempfile.mkstemp(
                prefix=".heartbeat.", suffix=".tmp", dir=parent
            )
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temp_path, mode)
            os.replace(temp_path, target)
            temp_path = None
        finally:
            if temp_path is not None:
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass
    except RegistryError:
        raise
    except (OSError, ValueError) as exc:
        reason = getattr(exc, "strerror", None) or str(exc)
        raise RegistryError(f"cannot write {path}: {reason}") from None


def _heartbeat_command(argv):
    """Validate the registry and write a machine-readable status snapshot.

    The heartbeat is Apollyon's pulse while the system is being built: a
    timestamped, evidence-honest projection of what exists right now. The
    snapshot records whether validation passed — it never converts a
    validation pass into a deployment claim.
    """
    if len(argv) != 2:
        print(_USAGE["heartbeat"])
        return 2
    registry_path, output_path = argv
    data = _load(registry_path)
    errors = validate_registry(data)
    if not isinstance(data, dict):
        # Nothing to project: report the shape error instead of crashing.
        print(
            f"INVALID: {registry_path}: registry is not a mapping "
            "at the top level"
        )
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
    text = json.dumps(snapshot, indent=2, sort_keys=True, default=str) + "\n"
    _write_output(output_path, text)
    print(f"heartbeat written: {output_path} ({snapshot['validation']})")
    return 0 if not errors else 1


_COMMANDS = {
    "validate": _validate_command,
    "summary": _summary_command,
    "heartbeat": _heartbeat_command,
}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(_TOP_USAGE)
        return 2
    if argv[0] in ("-h", "--help"):
        print(_TOP_USAGE)
        return 0
    if argv[0] not in _COMMANDS:
        print(_TOP_USAGE)
        return 2
    if argv[1:] in (["-h"], ["--help"]):
        print(_USAGE[argv[0]])
        return 0
    try:
        return _COMMANDS[argv[0]](argv[1:])
    except RegistryError as exc:
        print(f"error: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
