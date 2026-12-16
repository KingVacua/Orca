from pathlib import Path

Path("tests/test_robustness.py").write_text('"""Corrupt-input handling for the registry validator and heartbeat CLI."""\n\nimport contextlib\nimport io\nimport json\nimport os\nimport sys\nimport tempfile\nimport unittest\n\nsys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))\n\nfrom orca_registry import validator  # noqa: E402\n', encoding="utf-8")
