"""Corrupt-input handling for the registry validator and heartbeat CLI."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from orca_registry import validator  # noqa: E402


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


class RobustnessTests(unittest.TestCase):
    def run_cli(self, argv):
        from orca_registry import cli

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(argv)
        return code, out.getvalue()

    def test_unhashable_name_is_an_error_not_a_traceback(self):
        for name in ([], {}, ["a"]):
            errors = validator.validate_registry(registry([engine(name=name)]))
            self.assertTrue(any("slug" in error for error in errors), name)

    def test_heartbeat_handles_non_list_engines(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.yaml")
            with open(path, "w") as handle:
                handle.write(
                    "version: 1\n"
                    "updated: 2026-10-31\n"
                    "engines: not-a-list\n"
                )
            target = os.path.join(tmp, "heartbeat.json")
            code, out = self.run_cli(["heartbeat", path, target])
            with open(target) as handle:
                snapshot = json.load(handle)
        self.assertEqual(code, 1)
        self.assertEqual(snapshot["validation"], "fail")
        self.assertEqual(snapshot["engines"], [])

    def test_heartbeat_handles_non_mapping_engine_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.yaml")
            with open(path, "w") as handle:
                handle.write(
                    "version: 1\n"
                    "updated: 2026-10-31\n"
                    "engines:\n"
                    "  - just-a-string\n"
                )
            target = os.path.join(tmp, "heartbeat.json")
            code, out = self.run_cli(["heartbeat", path, target])
            with open(target) as handle:
                snapshot = json.load(handle)
        self.assertEqual(code, 1)
        self.assertEqual(snapshot["validation"], "fail")
        self.assertEqual(snapshot["engines"], [])


if __name__ == "__main__":
    unittest.main()
