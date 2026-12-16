from pathlib import Path

with Path("tests/test_robustness.py").open("a", encoding="utf-8") as handle:
    handle.write('            target = os.path.join(tmp, "heartbeat.json")\n            code, out = self.run_cli(["heartbeat", path, target])\n            with open(target) as handle:\n                snapshot = json.load(handle)\n        self.assertEqual(code, 1)\n        self.assertEqual(snapshot["validation"], "fail")\n        self.assertEqual(snapshot["engines"], [])\n\n\nif __name__ == "__main__":
    unittest.main()\n')
