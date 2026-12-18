"""Adversarial hardening tests for the registry, CLI, events and store."""

import contextlib
from dataclasses import replace
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from orca_registry import cli, events, validator  # noqa: E402
from orca_registry.events import (  # noqa: E402
    EnvelopeError,
    EventConflict,
    EvidenceRecord,
    validate_envelope,
)
from orca_registry.store import SQLiteStore  # noqa: E402

REV = "7b840dc6bea389b56d2fbff53f5369abeed65d99"


def engine(**overrides):
    base = {
        "name": "test-engine",
        "role": "test",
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
    role: test
    question: does it hold?
    permissions: [read]
    inputs: [signals]
    outputs: [findings]
    failure_modes: [overclaiming]
    repair_path: status-recheck
    status: designed
    boundary_tier: 2
"""


def run_cli_proc(argv, cwd, extra_env=None):
    env = dict(os.environ)
    parts = [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p]
    if str(SRC) not in parts:
        parts.insert(0, str(SRC))
    env["PYTHONPATH"] = os.pathsep.join(parts)
    if extra_env:
        env.update(extra_env)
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


def event(kind="task.planned", eid="e1", cause="root", version=0):
    states = {
        "task.planned": ("DRAFT", "PLANNED"),
        "task.challenged": ("PLANNED", "CHALLENGED"),
        "task.review_ready": ("CHALLENGED", "REVIEW_READY"),
    }
    before, after = states[kind]
    ready = kind == "task.review_ready"
    return {
        "schema": "orca.coordination-event",
        "schema_version": "0.1.0",
        "event_id": eid,
        "event_type": kind,
        "context_id": "orca",
        "task_id": "t1",
        "correlation_id": "w1",
        "causation_id": cause,
        "producer": {
            "component": "tests",
            "component_version": "0.1.0",
            "actor_id": "operator",
            "identity_status": "unverified",
        },
        "time": {
            "occurred_at": "2026-10-31T16:19:00Z",
            "recorded_at": "2026-10-31T16:19:00Z",
        },
        "subject": {
            "repository": "KingVacua/Orca",
            "revision": REV,
            "paths": ["src/orca_registry/events.py"],
        },
        "transition": {
            "expected_task_version": version,
            "from": before,
            "to": after,
        },
        "claim": {
            "summary": "test report",
            "basis": "caller_reported",
            "evidence_refs": ["proof"] if ready else [],
            "limitations": ["caller reported"],
        },
        "governance": {
            "boundary_tier": 2,
            "policy_refs": [],
            "authorization_ref": None,
            "cross_context": False,
        },
        "payload": {
            "acceptance_check_ids": ["check"] if ready else [],
            "next_action": "review; never execute",
            "blockers": [],
        },
    }


class RegistryInputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, content):
        path = self.dir / name
        path.write_text(content, encoding="utf-8")
        return path

    def assert_plain_finding(self, path, needle):
        result = run_cli_proc(["validate", str(path)], cwd=self.dir)
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        self.assertNotIn("Traceback", output)
        self.assertIn(str(path), output)
        self.assertIn(needle, output, output)

    def test_missing_file_names_file_and_issue(self):
        path = self.dir / "missing.yaml"
        self.assert_plain_finding(path, "not found")

    def test_empty_file_names_file_and_issue(self):
        path = self.write("empty.yaml", "")
        self.assert_plain_finding(path, "mapping")

    def test_invalid_yaml_names_file_and_issue(self):
        path = self.write("bad.yaml", "engines: [unclosed\n")
        self.assert_plain_finding(path, "invalid YAML")

    def test_invalid_json_names_file_and_issue(self):
        path = self.write("bad.json", '{"version": 1, "engines": [}')
        self.assert_plain_finding(path, "invalid YAML")

    def test_list_registry_names_file_and_issue(self):
        path = self.write("list.yaml", "- one\n- two\n")
        self.assert_plain_finding(path, "mapping")

    def test_duplicate_engine_id_names_file_and_issue(self):
        data = registry([engine(), engine()])
        path = self.write("dupe.yaml", json.dumps(data))
        self.assert_plain_finding(path, "duplicate")

    def test_missing_required_field_names_file_and_issue(self):
        broken = engine()
        del broken["role"]
        path = self.write("missing.yaml", json.dumps(registry([broken])))
        self.assert_plain_finding(path, "role")

    def test_unknown_engine_field_names_file_and_issue(self):
        path = self.write(
            "unknown.yaml", json.dumps(registry([engine(unexpected="value")]))
        )
        self.assert_plain_finding(path, "unexpected")

    def test_unknown_top_level_field_names_file_and_issue(self):
        path = self.write(
            "unknown-top.yaml",
            json.dumps(registry([engine()], extra_top_level=1)),
        )
        self.assert_plain_finding(path, "extra_top_level")

    def test_wrong_engine_field_type_names_file_and_issue(self):
        path = self.write(
            "wrong-engine-type.yaml",
            json.dumps(registry([engine(boundary_tier="2")])),
        )
        self.assert_plain_finding(path, "boundary_tier")

    def test_wrong_top_level_field_type_names_file_and_issue(self):
        path = self.write(
            "wrong-top-type.yaml",
            json.dumps(registry([engine()], version=["one"])),
        )
        self.assert_plain_finding(path, "version")

    def test_null_engine_name_is_refused(self):
        path = self.write(
            "null-name.yaml", json.dumps(registry([engine(name=None)]))
        )
        self.assert_plain_finding(path, "name")

    def test_huge_file_names_file_and_issue(self):
        path = self.write(
            "huge.yaml", VALID_YAML + "\n#" + ("x" * (5 * 1024 * 1024)) + "\n"
        )
        self.assert_plain_finding(path, "large")

    def test_invalid_summary_is_nonzero_and_plain(self):
        path = self.write("empty.yaml", "")
        result = run_cli_proc(["summary", str(path)], cwd=self.dir)
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        self.assertNotIn("Traceback", output)
        self.assertNotIn("engine_count", output)
        self.assertIn(str(path), output)
        self.assertIn("mapping", output)

    def test_summary_is_deterministic_across_input_order(self):
        first = registry([engine(name="one", status="designed"),
                          engine(name="two", status="deployed")])
        second = {
            "engines": [
                dict(reversed(list(engine(name="two", status="deployed").items()))),
                dict(reversed(list(engine(name="one", status="designed").items()))),
            ],
            "updated": "2026-10-31",
            "version": 1,
        }
        path_a = self.write("a.json", json.dumps(first))
        path_b = self.write("b.json", json.dumps(second))
        result_a = run_cli_proc(["summary", str(path_a)], cwd=self.dir)
        result_b = run_cli_proc(["summary", str(path_b)], cwd=self.dir)
        self.assertEqual(result_a.returncode, 0, result_a.stdout + result_a.stderr)
        self.assertEqual(result_b.returncode, 0, result_b.stdout + result_b.stderr)
        self.assertEqual(result_a.stdout, result_b.stdout)
        summary = json.loads(result_a.stdout)
        self.assertEqual(summary["engine_count"], 2)
        self.assertEqual(summary["by_status"], {"deployed": 1, "designed": 1})


class EventAndStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.store = SQLiteStore(self.dir / "tasks.db", create=True)
        self.store.create_task("t1", "orca", REV, "w1", "root")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def evidence(self, **changes):
        return replace(
            EvidenceRecord(
                "proof", "t1", "orca", REV, "caller_reported", ("check",), "pass"
            ),
            **changes,
        )

    def test_malformed_event_is_refused_without_type_error(self):
        for bad in ({}, {"event_type": []}):
            with self.subTest(bad=bad):
                with self.assertRaises(EnvelopeError):
                    validate_envelope(bad)

    def test_malformed_event_through_store_changes_nothing(self):
        bad = event()
        bad["event_type"] = []
        with self.assertRaises(EnvelopeError):
            self.store.accept(bad)
        self.assertIsNone(self.store.get_event("e1"))
        self.assertEqual(self.store.get_task("t1").version, 0)

    def test_unknown_event_type_is_refused(self):
        bad = event()
        bad["event_type"] = "task.execute_shell"
        with self.assertRaises(EnvelopeError):
            self.store.accept(bad)
        self.assertIsNone(self.store.get_event("e1"))

    def test_missing_event_field_is_refused(self):
        bad = event()
        del bad["payload"]
        with self.assertRaises(EnvelopeError):
            self.store.accept(bad)
        self.assertIsNone(self.store.get_event("e1"))

    def test_conflicting_duplicate_event_and_evidence_ids_refused(self):
        self.store.accept(event())
        changed = event()
        changed["claim"]["summary"] = "changed"
        with self.assertRaises(EventConflict):
            self.store.accept(changed)
        self.store.register_evidence(self.evidence())
        with self.assertRaises(EventConflict):
            self.store.register_evidence(self.evidence(outcome="fail"))

    def test_path_like_store_keys_are_refused(self):
        for key in ("../escape", "/absolute/path", "..\\escape"):
            with self.subTest(key=key):
                with self.assertRaises(EnvelopeError):
                    self.store.get_event(key)
                with self.assertRaises(EnvelopeError):
                    self.store.create_task(key, "orca", REV, "w2", "root2")
                bad = event()
                bad["task_id"] = key
                with self.assertRaises(EnvelopeError):
                    validate_envelope(bad)
        self.assertEqual([p.name for p in self.dir.iterdir()], ["tasks.db"])

    def test_store_path_with_parent_traversal_is_refused(self):
        inner = self.dir / "inner"
        inner.mkdir(mode=0o700)
        path = inner / ".." / "escape.db"
        with self.assertRaises(EnvelopeError):
            SQLiteStore(path, create=True)
        self.assertFalse((self.dir / "escape.db").exists())

    def test_symlink_store_directory_outside_is_refused(self):
        outside = self.dir / "outside"
        outside.mkdir(mode=0o700)
        link = self.dir / "link-store"
        link.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(EnvelopeError):
            SQLiteStore(link / "tasks.db", create=True)
        self.assertFalse((outside / "tasks.db").exists())

    def test_failed_store_write_leaves_no_temp_file(self):
        before = sorted(p.name for p in self.dir.iterdir())
        original = self.store.put_task

        def fail(task):
            raise RuntimeError("injected")

        self.store.put_task = fail
        try:
            with self.assertRaises(RuntimeError):
                self.store.accept(event())
        finally:
            self.store.put_task = original
        after = sorted(p.name for p in self.dir.iterdir())
        self.assertEqual(before, after)
        self.assertIsNone(self.store.get_event("e1"))
        self.assertEqual(self.store.get_task("t1").version, 0)


class CliBehaviourTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.reg = self.dir / "registry.yaml"
        self.reg.write_text(VALID_YAML, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_unknown_command(self):
        result = run_cli_proc(["no-such-command"], cwd=self.dir)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage:", output)
        self.assertNotIn("Traceback", output)

    def test_missing_arguments(self):
        for command in ("validate", "summary", "heartbeat"):
            with self.subTest(command=command):
                result = run_cli_proc([command], cwd=self.dir)
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, 2)
                self.assertIn("usage:", output)
                self.assertNotIn("Traceback", output)

    def test_extra_argument(self):
        for argv in (
            ["validate", str(self.reg), "extra"],
            ["summary", str(self.reg), "extra"],
            ["heartbeat", str(self.reg), str(self.dir / "out.json"), "extra"],
        ):
            with self.subTest(argv=argv):
                result = run_cli_proc(argv, cwd=self.dir)
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, 2)
                self.assertIn("usage:", output)
                self.assertNotIn("Traceback", output)

    def test_help(self):
        for argv in (["--help"], ["validate", "--help"]):
            with self.subTest(argv=argv):
                result = run_cli_proc(argv, cwd=self.dir)
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, 0, output)
                self.assertIn("usage:", output)
                self.assertNotIn("Traceback", output)

    def test_bad_input_path_is_plain(self):
        directory = self.dir / "as-dir"
        directory.mkdir()
        result = run_cli_proc(["validate", str(directory)], cwd=self.dir)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(directory), output)
        self.assertNotIn("Traceback", output)

    def test_missing_arguments_write_nothing(self):
        before = sorted(p.name for p in self.dir.iterdir())
        for argv in (["validate"], ["summary"], ["heartbeat"], ["heartbeat", str(self.reg)]):
            with self.subTest(argv=argv):
                run_cli_proc(argv, cwd=self.dir)
        after = sorted(p.name for p in self.dir.iterdir())
        self.assertEqual(before, after)


class HeartbeatOutputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.reg = self.dir / "registry.yaml"
        self.reg.write_text(VALID_YAML, encoding="utf-8")
        self.out = self.dir / "heartbeat.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_success_replaces_file_without_temp_leftovers(self):
        self.out.write_text('{"previous": true}\n', encoding="utf-8")
        code, output = run_cli_inproc(
            ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
        )
        self.assertEqual(code, 0, output)
        snapshot = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual(snapshot["validation"], "pass")
        self.assertEqual(
            sorted(p.name for p in self.dir.iterdir()),
            ["heartbeat.json", "registry.yaml"],
        )

    def test_symlink_output_is_refused_without_touching_outside(self):
        outside = self.dir / "outside.json"
        outside.write_text('{"outside": true}\n', encoding="utf-8")
        before = outside.read_bytes()
        link = self.dir / "link.json"
        link.symlink_to(outside)
        code, output = run_cli_inproc(
            ["heartbeat", str(self.reg), str(link)], cwd=self.dir
        )
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", output)
        self.assertIn(str(link), output)
        self.assertEqual(outside.read_bytes(), before)
        self.assertTrue(link.is_symlink())

    def test_invalid_registry_keeps_previous_file(self):
        self.out.write_text('{"previous": true}\n', encoding="utf-8")
        before = self.out.read_bytes()
        self.reg.write_text("engines: [unclosed\n", encoding="utf-8")
        code, output = run_cli_inproc(
            ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
        )
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", output)
        self.assertIn(str(self.reg), output)
        self.assertEqual(self.out.read_bytes(), before)
        self.assertEqual(
            sorted(p.name for p in self.dir.iterdir()),
            ["heartbeat.json", "registry.yaml"],
        )

    def test_read_only_target_keeps_previous_file(self):
        self.out.write_text('{"previous": true}\n', encoding="utf-8")
        before = self.out.read_bytes()
        self.out.chmod(0o444)
        try:
            code, output = run_cli_inproc(
                ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
            )
        finally:
            self.out.chmod(0o644)
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", output)
        self.assertIn(str(self.out), output)
        self.assertEqual(self.out.read_bytes(), before)
        self.assertEqual(
            sorted(p.name for p in self.dir.iterdir()),
            ["heartbeat.json", "registry.yaml"],
        )

    def test_failed_write_keeps_previous_file_and_no_temp(self):
        self.out.write_text('{"previous": true}\n', encoding="utf-8")
        before = self.out.read_bytes()
        with mock.patch(
            "orca_registry.cli.os.replace",
            side_effect=OSError("disk full"),
        ):
            code, output = run_cli_inproc(
                ["heartbeat", str(self.reg), str(self.out)], cwd=self.dir
            )
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", output)
        self.assertIn(str(self.out), output)
        self.assertEqual(self.out.read_bytes(), before)
        self.assertEqual(
            sorted(p.name for p in self.dir.iterdir()),
            ["heartbeat.json", "registry.yaml"],
        )

    def test_output_path_directory_is_plain_error(self):
        target = self.dir / "target-dir"
        target.mkdir()
        code, output = run_cli_inproc(
            ["heartbeat", str(self.reg), str(target)], cwd=self.dir
        )
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", output)
        self.assertIn(str(target), output)
        self.assertTrue(target.is_dir())

    def test_non_mapping_registry_does_not_write(self):
        self.out.write_text('{"previous": true}\n', encoding="utf-8")
        before = self.out.read_bytes()
        list_reg = self.dir / "list.yaml"
        list_reg.write_text("- one\n- two\n", encoding="utf-8")
        code, output = run_cli_inproc(
            ["heartbeat", str(list_reg), str(self.out)], cwd=self.dir
        )
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", output)
        self.assertIn("not a mapping", output)
        self.assertIn(str(list_reg), output)
        self.assertEqual(self.out.read_bytes(), before)

    def test_heartbeat_without_output_writes_nothing_outside_temp(self):
        repo_status = ROOT / "status" / "heartbeat.json"
        repo_before = repo_status.read_bytes() if repo_status.exists() else None
        before = sorted(p.name for p in self.dir.iterdir())
        code, output = run_cli_inproc(["heartbeat", str(self.reg)], cwd=self.dir)
        self.assertEqual(code, 2)
        self.assertIn("usage:", output)
        self.assertNotIn("Traceback", output)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), before)
        repo_after = repo_status.read_bytes() if repo_status.exists() else None
        self.assertEqual(repo_before, repo_after)


class SafetyTests(unittest.TestCase):
    def test_no_network_sockets_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            reg = Path(tmp) / "registry.yaml"
            reg.write_text(VALID_YAML, encoding="utf-8")
            out = Path(tmp) / "heartbeat.json"
            with mock.patch("socket.socket", side_effect=AssertionError("network used")):
                self.assertEqual(
                    cli.main(["validate", str(reg)]), 0
                )
                self.assertEqual(cli.main(["summary", str(reg)]), 0)
                self.assertEqual(
                    cli.main(["heartbeat", str(reg), str(out)]), 0
                )

    def test_environment_secret_is_not_printed(self):
        secret = "super-secret-value-xyz"
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"ORCA_TEST_SECRET": secret}
        ):
            reg = Path(tmp) / "registry.yaml"
            reg.write_text(VALID_YAML, encoding="utf-8")
            missing = Path(tmp) / "missing.yaml"
            out = Path(tmp) / "heartbeat.json"
            for argv in (
                ["validate", str(missing)],
                ["validate", str(reg)],
                ["summary", str(reg)],
                ["heartbeat", str(reg), str(out)],
            ):
                code, output = run_cli_inproc(argv, cwd=tmp)
                self.assertNotIn(secret, output)
                self.assertNotIn("Traceback", output)


if __name__ == "__main__":
    unittest.main()
