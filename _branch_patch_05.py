from pathlib import Path

with Path("tests/test_robustness.py").open("a", encoding="utf-8") as handle:
    handle.write('\n\ndef engine(**overrides):\n    base = {\n        "name": "test-engine",\n        "role": "test",\n        "question": "does it hold?",\n        "permissions": ["read"],\n        "inputs": ["signals"],\n        "outputs": ["findings"],\n        "failure_modes": ["overclaiming"],\n        "repair_path": "status-recheck",\n        "status": "designed",\n')
