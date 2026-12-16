from pathlib import Path

with Path("tests/test_robustness.py").open("a", encoding="utf-8") as handle:
    handle.write('    def test_heartbeat_handles_non_mapping_engine_entry(self):\n        with tempfile.TemporaryDirectory() as tmp:\n            path = os.path.join(tmp, "bad.yaml")\n            with open(path, "w") as handle:\n                handle.write(\n                    "version: 1\\n"\n                    "updated: 2026-10-31\\n"\n                    "engines:\\n"\n                    "  - just-a-string\\n"\n                )\n            target = os.path.join(tmp, "heartbeat.json")\n            code, out = self.run_cli(["heartbeat", path, target])\n            with open(target) as handle:\n                snapshot = json.load(handle)\n        self.assertEqual(code, 1)\n        self.assertEqual(snapshot["validation"], "fail")\n        self.assertEqual(snapshot["engines"], [])\n\n\nif __name__ == "__main__":
    unittest.main()\n')
