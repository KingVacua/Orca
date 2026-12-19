"""Command-line interface for the Orca engine registry.

Usage:
    python -m orca_registry validate <registry.yaml>
    python -m orca_registry summary <registry.yaml>
    python -m orca_registry heartbeat <registry.yaml> <output.json>
"""

from contextlib import contextmanager
import datetime as _datetime
import json
import os
import stat
import sys
import tempfile
import re

import yaml

try:
    import fcntl
except ImportError:  # pragma: no cover - POSIX CI covers locking
    fcntl = None

from .validator import validate_registry, summarize

MAX_REGISTRY_BYTES = 1024 * 1024
MAX_SNAPSHOT_BYTES = 1024 * 1024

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

_EMAIL_RE = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
)
_TOKEN_RE = re.compile(
    r"\b(?:ghp_|gho_|ghu_|ghs_|ghr_|github_pat_|sk-|xox[baprs]-|AKIA)"
    r"[A-Za-z0-9_\-]{4,}\b"
)


class RegistryError(Exception):
    """The registry file cannot be read or parsed. Message is user-facing."""


def _redact_sensitive(text):
    text = _EMAIL_RE.sub("[redacted-email]", text)
    return _TOKEN_RE.sub("[redacted-token]", text)


def _safe_report_text(value, limit=300):
    """Make text safe for one report line or JSON string.

    Redacts email addresses and token-like strings, escapes quotes, shell
    metacharacters, markdown links, mentions, control characters and
    non-ASCII characters. Valid slugs, dates and plain prose are unchanged.
    """
    if not isinstance(value, str):
        value = str(value)
    value = _redact_sensitive(value)
    out = []
    for char in value:
        if len(out) >= limit:
            break
        code = ord(char)
        if char.isascii() and (char.isalnum() or char in " _.,:/-^$[]()*+"):
            out.append(char)
        elif char == "\n":
            out.append("\\n")
        elif char == "\r":
            out.append("\\r")
        elif char == "\t":
            out.append("\\t")
        elif code <= 0xFFFF:
            out.append(f"\\u{code:04x}")
        else:
            out.append(f"\\U{code:08x}")
    return "".join(out)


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
    if len(raw) >= MAX_REGISTRY_BYTES:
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
    safe_path = _safe_report_text(os.fspath(path), limit=1000)
    safe_errors = [_safe_report_text(error, limit=500) for error in errors]
    if not safe_errors:
        safe_errors = ["invalid registry"]
    print(f"Error: INVALID: {safe_path}: {'; '.join(safe_errors)}")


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


@contextmanager
def _output_lock(target):
    """Serialize writers for one output file using its parent directory."""
    if fcntl is None:
        raise RegistryError("file locking is not supported on this platform")
    parent = os.path.dirname(target) or "."
    fd = os.open(parent, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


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
            raise RegistryError(
                f"heartbeat output directory is not writable: {path}"
            )
        temp_path = None
        try:
            with _output_lock(target):
                _ensure_no_symlink(target, "heartbeat output")
                fd, temp_path = tempfile.mkstemp(
                    prefix=".heartbeat.", suffix=".tmp", dir=parent
                )
                try:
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


def _now_utc():
    return _datetime.datetime.now(_datetime.timezone.utc)


def _validated_utc_now(value):
    if not isinstance(value, _datetime.datetime):
        raise RegistryError("system clock did not return a valid UTC timestamp")
    if value.tzinfo is None or value.utcoffset() != _datetime.timedelta(0):
        raise RegistryError("system clock did not return a valid UTC timestamp")
    return value


def _parse_recorded_at(value):
    if not isinstance(value, str) or "T" not in value or len(value) > 64:
        return None
    try:
        parsed = _datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() != _datetime.timedelta(0):
        return None
    return parsed


def _target_path(path):
    try:
        return os.path.abspath(os.fspath(path))
    except (TypeError, ValueError):
        return None


def _previous_recorded_at(path):
    target = _target_path(path)
    if target is None or os.path.islink(target):
        return None
    try:
        with open(target, "rb") as handle:
            raw = handle.read(MAX_SNAPSHOT_BYTES + 1)
        if len(raw) > MAX_SNAPSHOT_BYTES:
            return None
        data = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return _parse_recorded_at(data.get("recorded_at"))


def _should_replace_invalid_snapshot(path):
    """Replace only an existing healthy or unreadable snapshot.

    A previous non-healthy file is left alone; an absent target is not created.
    """
    target = _target_path(path)
    if target is None or os.path.islink(target):
        return False
    try:
        with open(target, "rb") as handle:
            raw = handle.read(MAX_SNAPSHOT_BYTES + 1)
    except OSError:
        return False
    if len(raw) > MAX_SNAPSHOT_BYTES:
        return True
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return True
    if not isinstance(data, dict):
        return True
    return data.get("validation") == "pass"


def _next_recorded_at(output_path):
    now = _validated_utc_now(_now_utc())
    previous = _previous_recorded_at(output_path)
    if previous is not None and now <= previous:
        now = previous + _datetime.timedelta(microseconds=1)
    return now


def _clean_snapshot_error(error, registry_path):
    text = str(error)
    raw_path = os.fspath(registry_path) if isinstance(registry_path, os.PathLike) else registry_path
    for candidate in (str(raw_path), os.path.abspath(str(raw_path))):
        if candidate:
            text = text.replace(candidate, "<registry>")
    return _safe_report_text(text, limit=300)


def _snapshot_text(registry_path, data, errors, recorded_at):
    valid = not errors and isinstance(data, dict)
    if isinstance(data, dict):
        version = data.get("version")
        if type(version) is not int or not 0 <= version <= 10**9:
            version = None
        updated = data.get("updated")
        if hasattr(updated, "isoformat"):
            updated = updated.isoformat()
        if isinstance(updated, str):
            updated = _safe_report_text(updated, limit=64)
        else:
            updated = None
    else:
        version = None
        updated = None
    if valid:
        summary = summarize(data)
        engines = [
            {
                "name": engine.get("name"),
                "status": engine.get("status"),
                "boundary_tier": engine.get("boundary_tier"),
            }
            for engine in data["engines"]
            if isinstance(engine, dict)
        ]
    else:
        raw_engines = data.get("engines") if isinstance(data, dict) else None
        engine_count = len(raw_engines) if isinstance(raw_engines, list) else 0
        summary = {
            "engine_count": engine_count,
            "by_status": {},
            "by_boundary_tier": {"0": 0, "1": 0, "2": 0},
        }
        engines = []
    label = os.path.basename(os.fspath(registry_path)) or "registry"
    snapshot = {
        "recorded_at": recorded_at.isoformat(),
        "registry": _safe_report_text(label, limit=128),
        "registry_version": version,
        "registry_updated": updated,
        "validation": "pass" if valid else "fail",
        "validation_errors": [
            _clean_snapshot_error(error, registry_path)
            for error in errors[:10]
        ],
        "summary": summary,
        "engines": engines,
    }
    return json.dumps(
        snapshot, indent=2, sort_keys=True, allow_nan=False, default=str
    ) + "\n"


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
    load_message = None
    data = None
    try:
        data = _load(registry_path)
    except RegistryError as exc:
        load_message = str(exc)

    if load_message is not None:
        if _should_replace_invalid_snapshot(output_path):
            try:
                recorded = _next_recorded_at(output_path)
                text = _snapshot_text(
                    registry_path, None, [load_message], recorded
                )
                _write_output(output_path, text)
            except RegistryError as exc:
                print(f"Error: {_safe_report_text(str(exc), limit=1000)}")
                return 1
        print(f"Error: {_safe_report_text(load_message, limit=1000)}")
        return 1

    if not isinstance(data, dict):
        message = (
            f"registry is not a mapping at the top level: {registry_path}"
        )
        if _should_replace_invalid_snapshot(output_path):
            try:
                recorded = _next_recorded_at(output_path)
                text = _snapshot_text(
                    registry_path,
                    None,
                    ["registry must be a mapping at the top level"],
                    recorded,
                )
                _write_output(output_path, text)
            except RegistryError as exc:
                print(f"Error: {_safe_report_text(str(exc), limit=1000)}")
                return 1
        print(f"Error: {_safe_report_text(message, limit=1000)}")
        return 1

    errors = validate_registry(data)
    try:
        recorded = _next_recorded_at(output_path)
        text = _snapshot_text(registry_path, data, errors, recorded)
        _write_output(output_path, text)
    except RegistryError as exc:
        print(f"Error: {_safe_report_text(str(exc), limit=1000)}")
        return 1

    if errors:
        print(
            f"Error: {_safe_report_text(os.fspath(registry_path), limit=1000)}: "
            "registry failed validation"
        )
        return 1
    print("heartbeat written (pass)")
    return 0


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
        print(f"Error: {_safe_report_text(str(exc), limit=1000)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
