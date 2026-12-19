"""Second-round adversarial tests for the Orca registry CLI and validator."""

import contextlib
from datetime import datetime, timedelta, timezone
import errno
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from orca_registry import cli, validator  # noqa: E402


def engine(**overrides):
    base = {
        "name": "test-engine",
        "role": "test role",
        "question": "does it hold?",
        "permissions": ["read"],
        "inputs": ["signals"],
        "outputs": ["findings"],
        "failure_modes": ["overclaiming"],
        "repair_path": "status-recheck",
        "status": "designed",
        "boundary_tier": 2,
    }
    base.update(overrides)
    return base


def registry(engines, **overrides):
    data = {"version": 1, "updated": "2026-10-31", "engines": engines}
    data.update(overrides)
    return data


VALID_YAML = """\
version: 1
updated: 2026-10-31
engines:
  - name: test-engine
    role: test role
    question: does it hold?
    permissions: [read]
    inputs: [signals]
    outputs: [findings]
    failure_modes: [overclaiming]
    repair_path: status-recheck
    status: designed
    boundary_tier: 2
"""


def run_cli_proc(argv, cwd, env_extra=None):
    env = dict(os.environ)
    parts = [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p]
    if str(SRC) not in parts:
        parts.insert(0, str(SRC))
    env["PYTHONPATH"] = os.pathsep.join(parts)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-m", "orca_registry", *argv],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )


def run_cli_inproc(argv, cwd=None):
    out = io.StringIO()
    err = io.StringIO()
    old = os.getcwd()
    try:
        if cwd is not None:
            os.chdir(str(cwd))
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
    finally:
        os.chdir(old)
    return code, out.getvalue() + err.getvalue()


def one_error_line(test, output):
    lines = [line for line in output.splitlines() if line.strip()]
    test.assertEqual(len(lines), 1, output)
    test.assertTrue(lines[0].startswith("Error:"), output)
    test.assertNotIn("Traceback", output)
    return lines[0]


class RegistryInputErrorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, content):
        path = self.dir / name
        path.write_text(content, encoding="utf-8")
        return path

    def assert_refused(self, path, needle):
        before = sorted(p.name for p in self.dir.iterdir())
        result = run_cli_proc(["validate", str(path)], cwd=self.dir)
        after = sorted(p.name for p in self.dir.iterdir())
        self.assertEqual(before, after, "a refused registry wrote a file")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        output = result.stdout + result.stderr
        self.assertIn(str(path), output)
        self.assertIn(needle, output, output)
        return one_error_line(self, output)

    def test_missing_file(self):
        self.assert_refused(self.dir / "missing.yaml", "not found")

    def test_empty_file(self):
        path = self.write("empty.yaml", "")
        self.assert_refused(path, "mapping")

    def test_not_json(self):
        path = self.write("broken.json", '{"version": 1, "engines": [}')
        self.assert_refused(path, "YAML")

    def test_duplicate_ids(self):
        path = self.write("dupe.json", json.dumps(registry([engine(), engine()])))
        self.assert_refused(path, "duplicate")

    def test_unknown_field(self):
        path = self.write("unknown.json", json.dumps(registry([engine(unexpected=1)])))
        self.assert_refused(path, "unexpected")

    def test_missing_required_field(self):
        broken = engine()
        del broken["role"]
        path = self.write("missing-field.json", json.dumps(registry([broken])))
        self.assert_refused(path, "role")

    def test_wrong_type_list_where_string_belongs(self):
        path = self.write(
            "wrong-type.json", json.dumps(registry([engine(role=["not", "a", "string"])]))
        )
        self.assert_refused(path, "role")

    def test_id_with_space_is_refused(self):
        path = self.write("space.json", json.dumps(registry([engine(name="bad name")])))
        self.assert_refused(path, "slug")

    def test_id_with_slash_is_refused(self):
        path = self.write("slash.json", json.dumps(registry([engine(name="bad/name")])))
        self.assert_refused(path, "slug")

    def test_dangling_related_entry_is_refused(self):
        path = self.write(
            "dangling.json",
            json.dumps(registry([engine(name="one", related="ghost-engine")])),
        )
        self.assert_refused(path, "does not exist")

    def test_summary_refuses_dangling_entry_and_writes_nothing(self):
        path = self.write(
            "dangling.json",
            json.dumps(registry([engine(name="one", related="ghost-engine")])),
        )
        before = sorted(p.name for p in self.dir.iterdir())
        result = run_cli_proc(["summary", str(path)], cwd=self.dir)
        after = sorted(p.name for p in self.dir.iterdir())
        self.assertEqual(before, after)
        self.assertEqual(result.returncode, 1)
        output = result.stdout + result.stderr
        self.assertIn("does not exist", output)
        self.assertNotIn("engine_count", output)
        one_error_line(self, output)


class RegistryWriteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.reg = self.dir / "registry.yaml"
        self.reg.write_text(VALID_YAML, encoding="utf-8")
        self.out = self.dir / "heartbeat.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_two_writers_wait_and_final_file_is_complete(self):
        real_replace = os.replace
        entered = threading.Event()
        release = threading.Event()
        counter = {"calls": 0}
        lock = threading.Lock()

        def guarded_replace(src, dst):
            with lock:
                counter["calls"] += 1
                first = counter["calls"] == 1
            if first:
                entered.set()
                release.wait(timeout=5)
            return real_replace(src, dst)

        codes = []
        errors = []

        def worker():
            try:
                codes.append(cli.main(["heartbeat", str(self.reg), str(self.out)]))
            except BaseException as exc:  # pragma: no cover - failure path
                errors.append(exc)

        with mock.patch("orca_registry.cli.os.replace", side_effect=guarded_replace):
            first = threading.Thread(target=worker)
            second = threading.Thread(target=worker)
            first.start()
            self.assertTrue(entered.wait(timeout=5), "first writer never reached replace")
            second.start()
            time.sleep(0.2)
            second_finished_before_release = not second.is_alive()
            release.set()
            first.join(timeout=10)
            second.join(timeout=10)

        self.assertEqual(errors, [])
        self.assertEqual(codes, [0, 0])
        self.assertFalse(
            second_finished_before_release,
            "second writer overlapped the first writer instead of waiting",
        )
        snapshot = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual(snapshot["validation"], "pass")
        self.assertEqual(
            sorted(p.name for p in self.dir.iterdir()),
            ["heartbeat.json", "registry.yaml"],
        )

    def test_full_disk_write_refuses_and_keeps_old_file(self):
        self.out.write_text('{"previous": true}\n', encoding="utf-8")
        before = self.out.read_bytes()
        with mock.patch(
            "orca_registry.cli.os.fsync",
            side_effect=OSError(errno.ENOSPC, "No space left on device"),
        ):
            code, output = run_cli_inproc(
                ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
            )
        self.assertEqual(code, 1)
        self.assertIn(str(self.out), output)
        one_error_line(self, output)
        self.assertEqual(self.out.read_bytes(), before)
        self.assertEqual(
            sorted(p.name for p in self.dir.iterdir()),
            ["heartbeat.json", "registry.yaml"],
        )

    def test_read_only_folder_refuses_and_keeps_old_file(self):
        self.out.write_text('{"previous": true}\n', encoding="utf-8")
        before = self.out.read_bytes()
        self.dir.chmod(0o555)
        try:
            code, output = run_cli_inproc(
                ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
            )
        finally:
            self.dir.chmod(0o755)
        self.assertEqual(code, 1)
        self.assertIn(str(self.out), output)
        one_error_line(self, output)
        self.assertEqual(self.out.read_bytes(), before)
        self.assertEqual(
            sorted(p.name for p in self.dir.iterdir()),
            ["heartbeat.json", "registry.yaml"],
        )

    def test_write_dies_halfway_leaves_old_file_and_no_temp(self):
        self.out.write_text('{"previous": true}\n', encoding="utf-8")
        before = self.out.read_bytes()
        real_fdopen = os.fdopen

        class HalfWriter:
            def __init__(self, handle):
                self.handle = handle

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                self.handle.close()
                return False

            def write(self, data):
                self.handle.write(data[: max(1, len(data) // 2)])
                self.handle.flush()
                raise OSError(errno.EIO, "I/O error")

            def fileno(self):
                return self.handle.fileno()

        def half_fdopen(fd, *args, **kwargs):
            return HalfWriter(real_fdopen(fd, *args, **kwargs))

        with mock.patch("orca_registry.cli.os.fdopen", side_effect=half_fdopen):
            code, output = run_cli_inproc(
                ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
            )
        self.assertEqual(code, 1)
        self.assertIn(str(self.out), output)
        one_error_line(self, output)
        self.assertEqual(self.out.read_bytes(), before)
        self.assertEqual(
            sorted(p.name for p in self.dir.iterdir()),
            ["heartbeat.json", "registry.yaml"],
        )


FIXED_NOW = datetime(2026, 12, 19, 12, 0, 0, tzinfo=timezone.utc)


class HeartbeatSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.reg = self.dir / "registry.yaml"
        self.reg.write_text(VALID_YAML, encoding="utf-8")
        self.out = self.dir / "heartbeat.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_invalid_registry_replaces_healthy_snapshot(self):
        healthy = {"validation": "pass", "recorded_at": FIXED_NOW.isoformat()}
        for name, bad_registry in (
            ("invalid.yaml", "engines: [unclosed\n"),
            ("list.yaml", "- one\n- two\n"),
        ):
            with self.subTest(name=name):
                self.out.write_text(json.dumps(healthy), encoding="utf-8")
                bad = self.dir / name
                bad.write_text(bad_registry, encoding="utf-8")
                code, output = run_cli_inproc(
                    ["heartbeat", str(bad), str(self.out)], cwd=self.dir
                )
                self.assertEqual(code, 1)
                one_error_line(self, output)
                snapshot = json.loads(self.out.read_text(encoding="utf-8"))
                self.assertEqual(snapshot["validation"], "fail")
                self.assertTrue(snapshot["validation_errors"])

    def test_wrong_clock_timestamp_refused_and_old_snapshot_kept(self):
        self.out.write_text('{"previous": true}\n', encoding="utf-8")
        before = self.out.read_bytes()
        for bad_now in (
            datetime(2026, 12, 19, 12, 0, 0),
            datetime(2026, 12, 19, 12, 0, 0, tzinfo=timezone(timedelta(hours=1))),
        ):
            with self.subTest(bad_now=bad_now), mock.patch.object(
                cli, "_now_utc", return_value=bad_now
            ):
                code, output = run_cli_inproc(
                    ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
                )
                self.assertEqual(code, 1)
                one_error_line(self, output)
                self.assertEqual(self.out.read_bytes(), before)
        self.assertEqual(
            sorted(p.name for p in self.dir.iterdir()),
            ["heartbeat.json", "registry.yaml"],
        )

    def test_wrong_previous_timestamp_is_replaced_with_readable_snapshot(self):
        self.out.write_text(
            json.dumps({"validation": "pass", "recorded_at": "not-a-time"}),
            encoding="utf-8",
        )
        with mock.patch.object(cli, "_now_utc", return_value=FIXED_NOW):
            code, output = run_cli_inproc(
                ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
            )
        self.assertEqual(code, 0, output)
        snapshot = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual(snapshot["validation"], "pass")
        recorded = datetime.fromisoformat(snapshot["recorded_at"])
        self.assertEqual(recorded.utcoffset(), timedelta(0))
        self.assertGreaterEqual(recorded, FIXED_NOW)

    def test_clock_jumps_back_snapshot_stays_readable(self):
        later = FIXED_NOW + timedelta(seconds=10)
        earlier = FIXED_NOW
        with mock.patch.object(cli, "_now_utc", side_effect=[later, earlier]):
            code_one, out_one = run_cli_inproc(
                ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
            )
            first = json.loads(self.out.read_text(encoding="utf-8"))
            code_two, out_two = run_cli_inproc(
                ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
            )
            second = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual((code_one, code_two), (0, 0), out_one + out_two)
        first_at = datetime.fromisoformat(first["recorded_at"])
        second_at = datetime.fromisoformat(second["recorded_at"])
        self.assertEqual(first_at.utcoffset(), timedelta(0))
        self.assertEqual(second_at.utcoffset(), timedelta(0))
        self.assertGreater(second_at, first_at)
        self.assertEqual(second["validation"], "pass")

    def test_two_heartbeats_in_same_second_stay_readable(self):
        with mock.patch.object(cli, "_now_utc", return_value=FIXED_NOW):
            code_one, out_one = run_cli_inproc(
                ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
            )
            first = self.out.read_text(encoding="utf-8")
            code_two, out_two = run_cli_inproc(
                ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
            )
            second = self.out.read_text(encoding="utf-8")
        self.assertEqual((code_one, code_two), (0, 0), out_one + out_two)
        first_json = json.loads(first)
        second_json = json.loads(second)
        self.assertEqual(first_json["validation"], "pass")
        self.assertEqual(second_json["validation"], "pass")
        self.assertGreater(
            datetime.fromisoformat(second_json["recorded_at"]),
            datetime.fromisoformat(first_json["recorded_at"]),
        )
        self.assertEqual(
            sorted(p.name for p in self.dir.iterdir()),
            ["heartbeat.json", "registry.yaml"],
        )

    def test_invalid_parseable_registry_snapshot_says_fail(self):
        self.reg.write_text(
            json.dumps(registry([engine(status="made-up")])), encoding="utf-8"
        )
        code, output = run_cli_inproc(
            ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
        )
        self.assertEqual(code, 1)
        one_error_line(self, output)
        snapshot = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual(snapshot["validation"], "fail")
        self.assertTrue(snapshot["validation_errors"])


class SizeAndCountTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_one_mib_registry_refused_plainly(self):
        base = VALID_YAML.encode("utf-8")
        limit = 1024 * 1024
        pad = b"\n#" + (b"x" * (limit - len(base) - 2))
        raw = base + pad[: limit - len(base)]
        self.assertEqual(len(raw), limit)
        path = self.dir / "one-mib.yaml"
        path.write_bytes(raw)
        start = time.monotonic()
        result = run_cli_proc(["validate", str(path)], cwd=self.dir)
        elapsed = time.monotonic() - start
        self.assertEqual(result.returncode, 1)
        output = result.stdout + result.stderr
        self.assertIn(str(path), output)
        self.assertIn("large", output)
        one_error_line(self, output)
        self.assertLess(elapsed, 5.0)

    def test_ten_thousand_entries_refused_before_loop(self):
        entries = [engine(name=f"engine-{i}") for i in range(10000)]
        start = time.monotonic()
        errors = validator.validate_registry(registry(entries))
        elapsed = time.monotonic() - start
        self.assertTrue(errors)
        self.assertTrue(
            any("at most" in error or "too many" in error for error in errors),
            errors[:3],
        )
        self.assertLess(elapsed, 1.0)

    def test_large_field_refused_plainly(self):
        huge = "x" * 500000
        errors = validator.validate_registry(registry([engine(role=huge)]))
        self.assertTrue(errors)
        self.assertTrue(any("too long" in error for error in errors), errors[:3])
        path = self.dir / "huge-field.json"
        path.write_text(
            json.dumps(registry([engine(role=huge)])), encoding="utf-8"
        )
        start = time.monotonic()
        result = run_cli_proc(["validate", str(path)], cwd=self.dir)
        elapsed = time.monotonic() - start
        self.assertEqual(result.returncode, 1)
        output = result.stdout + result.stderr
        self.assertIn(str(path), output)
        one_error_line(self, output)
        self.assertNotIn(huge[:100], output)
        self.assertLess(elapsed, 5.0)

    def test_name_with_control_or_right_to_left_text_refused(self):
        names = ("orca\n", "orca\x00", "orca\t", "\u202e", "orca\u202e", "orca\\line")
        for name in names:
            with self.subTest(name=repr(name)):
                errors = validator.validate_registry(
                    registry([engine(name=name)])
                )
                self.assertTrue(
                    any("slug" in error for error in errors),
                    (name, errors),
                )
        path = self.dir / "newline-name.json"
        path.write_text(
            json.dumps(registry([engine(name="orca\n")])), encoding="utf-8"
        )
        result = run_cli_proc(["validate", str(path)], cwd=self.dir)
        self.assertEqual(result.returncode, 1)
        output = result.stdout + result.stderr
        self.assertIn(str(path), output)
        one_error_line(self, output)


class HostileTextTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.marker = self.dir / "pwned"

    def tearDown(self):
        self.tmp.cleanup()

    def write_registry(self, entries):
        path = self.dir / "registry.json"
        path.write_text(json.dumps(registry(entries)), encoding="utf-8")
        return path

    def assert_not_raw(self, text, needles):
        for needle in needles:
            self.assertNotIn(needle, text, f"raw hostile text leaked: {needle!r}")

    def test_hostile_name_never_reaches_shell_or_raw_report(self):
        hostile = (
            f'bad $(touch {self.marker}) `touch {self.marker}` "\' \n'
            "[click](https://evil.example) @admin"
        )
        path = self.write_registry([engine(name=hostile)])
        for command in ("validate", "summary"):
            with self.subTest(command=command):
                result = run_cli_proc([command, str(path)], cwd=self.dir)
                self.assertEqual(result.returncode, 1)
                output = result.stdout + result.stderr
                one_error_line(self, output)
                self.assertIn(str(path), output)
                self.assert_not_raw(
                    output,
                    [
                        "$(touch",
                        "`touch",
                        "@admin",
                        "[click]",
                        "https://evil.example",
                    ],
                )
                self.assertIn("slug", output)
        self.assertFalse(self.marker.exists())

    def test_hostile_status_not_raw_in_error_or_snapshot(self):
        hostile = (
            f'$(touch {self.marker}) `id` @admin [link](https://evil.example) '
            "ghp_secret12345 user@example.com\nsecond-line"
        )
        path = self.write_registry([engine(status=hostile)])
        result = run_cli_proc(["validate", str(path)], cwd=self.dir)
        self.assertEqual(result.returncode, 1)
        output = result.stdout + result.stderr
        one_error_line(self, output)
        self.assert_not_raw(
            output,
            [
                "$(touch",
                "`id",
                "@admin",
                "[link]",
                "https://evil.example",
                "ghp_secret12345",
                "user@example.com",
            ],
        )
        self.assertIn("taxonomy", output)

        target = self.dir / "heartbeat.json"
        with mock.patch.object(cli, "_now_utc", return_value=FIXED_NOW):
            code, hout = run_cli_inproc(
                ["heartbeat", str(path), str(target)], cwd=self.dir
            )
        self.assertEqual(code, 1)
        one_error_line(self, hout)
        snapshot_text = target.read_text(encoding="utf-8")
        snapshot = json.loads(snapshot_text)
        self.assertEqual(snapshot["validation"], "fail")
        self.assert_not_raw(
            snapshot_text,
            [
                "$(touch",
                "`id",
                "@admin",
                "[link]",
                "https://evil.example",
                "ghp_secret12345",
                "user@example.com",
            ],
        )
        self.assertFalse(self.marker.exists())

    def test_hostile_name_not_raw_in_failure_snapshot(self):
        hostile = (
            f'$(touch {self.marker}) `id` @admin [link](https://evil.example)\n'
            "ghp_secret12345 user@example.com"
        )
        path = self.write_registry([engine(name=hostile)])
        target = self.dir / "heartbeat.json"
        with mock.patch.object(cli, "_now_utc", return_value=FIXED_NOW):
            code, output = run_cli_inproc(
                ["heartbeat", str(path), str(target)], cwd=self.dir
            )
        self.assertEqual(code, 1)
        one_error_line(self, output)
        snapshot_text = target.read_text(encoding="utf-8")
        snapshot = json.loads(snapshot_text)
        self.assertEqual(snapshot["validation"], "fail")
        self.assert_not_raw(
            snapshot_text,
            [
                "$(touch",
                "`id",
                "@admin",
                "[link]",
                "https://evil.example",
                "ghp_secret12345",
                "user@example.com",
            ],
        )
        self.assertFalse(self.marker.exists())

    def test_hostile_note_is_not_printed_or_written(self):
        hostile = (
            f'quote "\' $(touch {self.marker}) `id` @admin '
            "[link](https://evil.example)\nsecond-line"
        )
        path = self.write_registry([engine(note=hostile)])
        target = self.dir / "heartbeat.json"
        with mock.patch.object(cli, "_now_utc", return_value=FIXED_NOW):
            validate_result = run_cli_proc(["validate", str(path)], cwd=self.dir)
            summary_result = run_cli_proc(["summary", str(path)], cwd=self.dir)
            code, hout = run_cli_inproc(
                ["heartbeat", str(path), str(target)], cwd=self.dir
            )
        self.assertEqual(validate_result.returncode, 0)
        self.assertEqual(summary_result.returncode, 0)
        self.assertEqual(code, 0, hout)
        combined = (
            validate_result.stdout
            + validate_result.stderr
            + summary_result.stdout
            + summary_result.stderr
            + hout
            + target.read_text(encoding="utf-8")
        )
        self.assert_not_raw(
            combined,
            [
                "$(touch",
                "`id",
                "@admin",
                "[link]",
                "https://evil.example",
                "ghp_secret12345",
                "user@example.com",
            ],
        )
        self.assertFalse(self.marker.exists())


class OutputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_validate_and_summary_print_same_bytes_on_same_input(self):
        path = self.dir / "registry.json"
        path.write_text(
            json.dumps(
                registry(
                    [
                        engine(name="one", status="designed"),
                        engine(name="two", status="deployed"),
                    ]
                )
            ),
            encoding="utf-8",
        )
        for command in ("validate", "summary"):
            with self.subTest(command=command):
                first = run_cli_proc([command, str(path)], cwd=self.dir)
                second = run_cli_proc([command, str(path)], cwd=self.dir)
                self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
                self.assertEqual(first.stdout, second.stdout)
                self.assertEqual(first.stderr, second.stderr)

    def test_heartbeat_report_has_no_local_path_token_or_email(self):
        path = self.dir / "registry.json"
        path.write_text(
            json.dumps(
                registry(
                    [
                        engine(
                            note="token ghp_secret12345 email user@example.com"
                        )
                    ]
                )
            ),
            encoding="utf-8",
        )
        target = self.dir / "heartbeat.json"
        with mock.patch.object(cli, "_now_utc", return_value=FIXED_NOW):
            code, output = run_cli_inproc(
                ["heartbeat", str(path), str(target)], cwd=self.dir
            )
        self.assertEqual(code, 0, output)
        snapshot_text = target.read_text(encoding="utf-8")
        for text in (output, snapshot_text):
            self.assertNotIn(str(self.dir), text)
            self.assertNotIn("ghp_secret12345", text)
            self.assertNotIn("user@example.com", text)
        snapshot = json.loads(snapshot_text)
        self.assertEqual(snapshot["validation"], "pass")

    def test_heartbeat_same_fixed_clock_same_bytes(self):
        path = self.dir / "registry.json"
        path.write_text(json.dumps(registry([engine()])), encoding="utf-8")
        target = self.dir / "heartbeat.json"
        with mock.patch.object(cli, "_now_utc", return_value=FIXED_NOW):
            first_code, first_out = run_cli_inproc(
                ["heartbeat", str(path), str(target)], cwd=self.dir
            )
            first = target.read_bytes()
            second_code, second_out = run_cli_inproc(
                ["heartbeat", str(path), str(target)], cwd=self.dir
            )
        self.assertEqual((first_code, second_code), (0, 0), first_out + second_out)
        self.assertEqual(first_out, second_out)
        # The second run advances the timestamp; both snapshots stay readable.
        self.assertEqual(json.loads(first)["validation"], "pass")
        self.assertEqual(
            json.loads(target.read_bytes())["validation"], "pass"
        )


class GuardTests(unittest.TestCase):
    def test_guard_ci_step_and_overlap_atomic_write_rules(self):
        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("  test:", ci)
        self.assertIn("python -m unittest discover -s tests", ci)
        source = Path(cli.__file__).read_text(encoding="utf-8")
        for token in (
            "fcntl.flock",
            "LOCK_EX",
            "tempfile.mkstemp",
            "os.fsync",
            "os.replace",
        ):
            self.assertIn(
                token,
                source,
                f"required overlap/atomic-write rule is missing: {token}",
            )


if __name__ == "__main__":
    unittest.main()
