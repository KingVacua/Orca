"""Standard-library tests for the Orca engine registry validator."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from orca_registry import validator


def valid_engine(**overrides):
    engine = {
        "name": "test-engine",
        "role": "test — exercising the validator",
        "question": "Does validation work?",
        "permissions": ["read"],
        "inputs": ["signals"],
        "outputs": ["findings"],
        "failure_modes": ["overclaiming"],
        "repair_path": "status-recheck",
        "status": "designed",
        "boundary_tier": 2,
    }
    engine.update(overrides)
    return engine


def valid_registry(engines):
    return {"version": 1, "updated": "2026-10-31", "engines": engines}


class ValidateRegistryTests(unittest.TestCase):
    def test_valid_registry_passes(self):
        self.assertEqual(validator.validate_registry(valid_registry([valid_engine()])), [])

    def test_real_registry_passes(self):
        """The canonical registry/engines.yaml must always validate."""
        import yaml

        repo_root = os.path.join(os.path.dirname(__file__), "..")
        with open(os.path.join(repo_root, "registry", "engines.yaml")) as handle:
            data = yaml.safe_load(handle)
        errors = validator.validate_registry(data)
        self.assertEqual(errors, [])

    def test_missing_required_field_fails(self):
        engine = valid_engine()
        del engine["repair_path"]
        errors = validator.validate_registry(valid_registry([engine]))
        self.assertTrue(any("repair_path" in e for e in errors))

    def test_status_outside_taxonomy_fails(self):
        engine = valid_engine(status="mostly-working")
        errors = validator.validate_registry(valid_registry([engine]))
        self.assertTrue(any("taxonomy" in e for e in errors))

    def test_all_taxonomy_states_pass(self):
        for status in validator.STATUS_TAXONOMY:
            engine = valid_engine(status=status)
            self.assertEqual(
                validator.validate_registry(valid_registry([engine])), []
            )

    def test_boundary_tier_outside_legal_values_fails(self):
        engine = valid_engine(boundary_tier=3)
        errors = validator.validate_registry(valid_registry([engine]))
        self.assertTrue(any("boundary_tier" in e for e in errors))

    def test_duplicate_names_fail(self):
        registry = valid_registry([valid_engine(), valid_engine()])
        errors = validator.validate_registry(registry)
        self.assertTrue(any("duplicate" in e for e in errors))

    def test_non_slug_name_fails(self):
        engine = valid_engine(name="Has Space")
        errors = validator.validate_registry(valid_registry([engine]))
        self.assertTrue(any("slug" in e for e in errors))

    def test_non_list_field_fails(self):
        engine = valid_engine(permissions="read")
        errors = validator.validate_registry(valid_registry([engine]))
        self.assertTrue(any("permissions" in e for e in errors))

    def test_bad_canonical_home_fails(self):
        engine = valid_engine(canonical_home="http://example.com/x")
        errors = validator.validate_registry(valid_registry([engine]))
        self.assertTrue(any("canonical_home" in e for e in errors))

    def test_kingvacua_home_passes(self):
        engine = valid_engine(canonical_home="https://github.com/KingVacua/Orca")
        self.assertEqual(validator.validate_registry(valid_registry([engine])), [])

    def test_empty_engines_fails(self):
        errors = validator.validate_registry(valid_registry([]))
        self.assertTrue(any("engines" in e for e in errors))

    def test_top_level_not_mapping_fails(self):
        errors = validator.validate_registry(["not", "a", "mapping"])
        self.assertTrue(errors)


class SummarizeTests(unittest.TestCase):
    def test_summary_counts_statuses_and_tiers(self):
        registry = valid_registry(
            [
                valid_engine(name="one", status="designed", boundary_tier=2),
                valid_engine(name="two", status="deployed", boundary_tier=1),
                valid_engine(name="three", status="deployed", boundary_tier=0),
            ]
        )
        summary = validator.summarize(registry)
        self.assertEqual(summary["engine_count"], 3)
        self.assertEqual(summary["by_status"]["deployed"], 2)
        self.assertEqual(summary["by_boundary_tier"]["2"], 1)


class HeartbeatTests(unittest.TestCase):
    def test_heartbeat_writes_passing_snapshot(self):
        from orca_registry import cli

        with tempfile.TemporaryDirectory() as tmp:
            registry_path = os.path.join(tmp, "registry.yaml")
            import yaml

            with open(registry_path, "w") as handle:
                yaml.dump(valid_registry([valid_engine()]), handle)
            output_path = os.path.join(tmp, "heartbeat.json")
            code = cli.main(["heartbeat", registry_path, output_path])
            self.assertEqual(code, 0)
            with open(output_path) as handle:
                snapshot = json.load(handle)
            self.assertEqual(snapshot["validation"], "pass")
            self.assertEqual(snapshot["engines"][0]["name"], "test-engine")

    def test_heartbeat_reports_failures(self):
        from orca_registry import cli

        with tempfile.TemporaryDirectory() as tmp:
            registry_path = os.path.join(tmp, "registry.yaml")
            import yaml

            broken = valid_registry([valid_engine(status="made-up")])
            with open(registry_path, "w") as handle:
                yaml.dump(broken, handle)
            output_path = os.path.join(tmp, "heartbeat.json")
            code = cli.main(["heartbeat", registry_path, output_path])
            self.assertEqual(code, 1)
            with open(output_path) as handle:
                snapshot = json.load(handle)
            self.assertEqual(snapshot["validation"], "fail")
            self.assertTrue(snapshot["validation_errors"])


    def test_heartbeat_handles_yaml_parsed_dates(self):
        from orca_registry import cli

        with tempfile.TemporaryDirectory() as tmp:
            registry_path = os.path.join(tmp, "registry.yaml")
            # Written as a bare YAML date; PyYAML parses it as a date object.
            with open(registry_path, "w") as handle:
                handle.write(
                    "version: 1\n"
                    "updated: 2026-10-31\n"
                    "engines:\n"
                    "  - name: test-engine\n"
                    "    role: test\n"
                    "    question: dates?\n"
                    "    permissions: [read]\n"
                    "    inputs: [signals]\n"
                    "    outputs: [findings]\n"
                    "    failure_modes: [overclaiming]\n"
                    "    repair_path: status-recheck\n"
                    "    status: designed\n"
                    "    boundary_tier: 2\n"
                )
            output_path = os.path.join(tmp, "heartbeat.json")
            code = cli.main(["heartbeat", registry_path, output_path])
            self.assertEqual(code, 0)
            with open(output_path) as handle:
                snapshot = json.load(handle)
            self.assertEqual(snapshot["registry_updated"], "2026-10-31")


if __name__ == "__main__":
    unittest.main()
