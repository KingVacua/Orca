from pathlib import Path

with Path("tests/test_robustness.py").open("a", encoding="utf-8") as handle:
    handle.write('\n        out = io.StringIO()\n        with contextlib.redirect_stdout(out):\n            code = cli.main(argv)\n        return code, out.getvalue()\n\n    def test_unhashable_name_is_an_error_not_a_traceback(self):\n        for name in ([], {}, ["a"]):\n            errors = validator.validate_registry(registry([engine(name=name)]))\n            self.assertTrue(any("slug" in error for error in errors), name)\n\n    def test_heartbeat_handles_non_list_engines(self):\n        with tempfile.TemporaryDirectory() as tmp:\n')
