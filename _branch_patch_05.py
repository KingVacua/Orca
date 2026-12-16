from pathlib import Path

with Path("tests/test_robustness.py").open("a", encoding="utf-8") as handle:
    handle.write('        "outputs": ["findings"],\n        "failure_modes": ["overclaiming"],\n        "repair_path": "status-recheck",\n        "status": "designed",\n        "boundary_tier": 2,\n    }\n    base.update(overrides)\n    return base\n\n\ndef registry(engines):\n    return {"version": 1, "updated": "2026-10-31", "engines": engines}\n\n\nclass RobustnessTests(unittest.TestCase):\n    def run_cli(self, argv):\n        from orca_registry import cli\n\n        out = io.StringIO()\n        with contextlib.redirect_stdout(out):\n            code = cli.main(argv)\n        return code, out.getvalue()\n')
