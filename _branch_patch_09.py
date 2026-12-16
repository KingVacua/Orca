from pathlib import Path

with Path("tests/test_robustness.py").open("a", encoding="utf-8") as handle:
    handle.write('        self.assertEqual(snapshot["engines"], [])\n\n    def test_heartbeat_handles_non_mapping_engine_entry(self):\n        with tempfile.TemporaryDirectory() as tmp:\n            path = os.path.join(tmp, "bad.yaml")\n            with open(path, "w") as handle:\n                handle.write(\n                    "version: 1\\n"\n                    "updated: 2026-10-31\\n"\n                    "engines:\\n"\n                    "  - just-a-string\\n"\n                )\n            target = os.path.join(tmp, "heartbeat.json")\n')
