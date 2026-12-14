"""Tests for corrupt-input handling: errors, never a traceback."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from orca_registry import build_loop, validator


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


def registry(engines):
    return {"version": 1, "updated": "2026-10-31", "engines": engines}


class SummarizeToleranceTests(unittest.TestCase):
    def test_non_mapping_top_level(self):
        for data in (None, [], "text", 7):
            summary = validator.summarize(data)
            self.assertEqual(summary["engine_count"], 0)
            self.assertEqual(summary["by_status"], {})

    def test_non_mapping_engines(self):
        self.assertEqual(validator.summarize({"engines": [1, None]}), {
            "engine_count": 2,
            "by_status": {},
            "by_boundary_tier": {"0": 0, "1": 0, "2": 0},
        })

    def test_bad_status_type_counts_as_unknown(self):
        summary = validator.summarize({"engines": [{"status": ["a"]}]})
        self.assertEqual(summary["by_status"], {"unknown": 1})

    def test_bool_and_float_tier_not_counted(self):
        summary = validator.summarize(
            {"engines": [{"boundary_tier": True}, {"boundary_tier": 1.0}]}
        )
        self.assertEqual(summary["by_boundary_tier"], {"0": 0, "1": 0, "2": 0})


class StrictFieldTests(unittest.TestCase):
    def test_tier_requires_real_int(self):
        for tier in (True, False, 1.0, "2"):
            errors = validator.validate_registry(registry([engine(boundary_tier=tier)]))
            self.assertTrue(any("boundary_tier" in e for e in errors), tier)

    def test_blank_required_string_fails(self):
        for field in ("role", "question", "repair_path"):
            errors = validator.validate_registry(registry([engine(**{field: "  "})]))
            self.assertTrue(any(field in e and "non-empty" in e for e in errors), field)

    def test_slug_rejects_paths_case_and_space(self):
        for name in ("e/../etc", "-dash", "UPPER", "a b", "with\ttab"):
            errors = validator.validate_registry(registry([engine(name=name)]))
            self.assertTrue(any("slug" in e for e in errors), name)

    def test_slug_accepts_digits_and_inner_hyphens(self):
        for name in ("a", "engine-1", "orca2-core"):
            self.assertEqual(validator.validate_registry(registry([engine(name=name)])), [])

    def test_corrupt_entries_are_errors(self):
        self.assertTrue(validator.validate_registry(registry(["just-a-string"])))
        self.assertTrue(validator.validate_registry(None))


class CliErrorTests(unittest.TestCase):
    def run_cli(self, argv):
        from orca_registry import cli

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(argv)
        return code, out.getvalue()

    def test_missing_file(self):
        code, out = self.run_cli(["validate", "/nonexistent/registry.yaml"])
        self.assertEqual(code, 1)
        self.assertIn("not found", out)

    def test_broken_yaml(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.yaml")
            with open(path, "w") as handle:
                handle.write("engines: [unclosed\n")
            code, out = self.run_cli(["validate", path])
        self.assertEqual(code, 1)
        self.assertIn("invalid YAML", out)
        self.assertNotIn("Traceback", out)

    def test_empty_file_is_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "empty.yaml")
            open(path, "w").close()
            code, out = self.run_cli(["validate", path])
        self.assertEqual(code, 1)
        self.assertIn("INVALID", out)

    def test_heartbeat_refuses_non_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "list.yaml")
            with open(path, "w") as handle:
                handle.write("- one\n- two\n")
            target = os.path.join(tmp, "heartbeat.json")
            code, out = self.run_cli(["heartbeat", path, target])
            self.assertFalse(os.path.exists(target))
        self.assertEqual(code, 1)
        self.assertIn("not a mapping", out)


class ResumeTests(unittest.TestCase):
    def test_bad_checkpoints_raise_value_error(self):
        cases = (
            json.dumps([1, 2]),
            json.dumps({"schema": 1}),
            json.dumps({"schema": 2, "task": {}}),
            json.dumps({"schema": 1, "task": {"assumptions": []}}),
        )
        for snapshot in cases:
            with self.assertRaises(ValueError, msg=snapshot):
                build_loop.resume(snapshot, 0)


if __name__ == "__main__":
    unittest.main()
