import unittest
from dataclasses import replace
from orca_registry.build_loop import Task, advance, checkpoint, resume, lesson_candidate

class BuildLoopTests(unittest.TestCase):
    def task(self):
        return Task("t1", "orca", "abc", "review change", "inspect source", ("bounded",), "may fail", ("test passes",))
    def challenged(self):
        return advance(advance(self.task(), "abc"), "abc")
    def ready(self):
        return advance(self.challenged(), "abc", checks_passed=True, evidence=("local:test1",))
    def test_missing_objective(self):
        with self.assertRaises(ValueError): replace(self.task(), objective="")
    def test_challenge_required(self):
        self.assertEqual(advance(self.task(), "abc").state, "PLANNED")
    def test_stale_revision(self):
        self.assertEqual(advance(self.task(), "new").state, "BLOCKED")
    def test_failed_checks(self):
        self.assertNotEqual(advance(self.challenged(), "abc").state, "REVIEW_READY")
    def test_missing_evidence(self):
        self.assertNotEqual(advance(self.challenged(), "abc", checks_passed=True).state, "REVIEW_READY")
    def test_attempt_limit(self):
        t=self.challenged()
        for _ in range(3): t=advance(t, "abc")
        self.assertEqual(t.state, "BLOCKED")
    def test_ready(self): self.assertEqual(self.ready().state, "REVIEW_READY")
    def test_resume(self):
        t=self.challenged()
        self.assertEqual(resume(checkpoint(t), "abc"), t)
    def test_resume_stale(self):
        self.assertEqual(resume(checkpoint(self.ready()), "new").state, "BLOCKED")
    def test_no_replay(self):
        with self.assertRaises(ValueError): advance(self.ready(), "abc")
    def test_no_execution_state(self):
        with self.assertRaises(ValueError): replace(self.task(), state="RUNNING")
    def test_lesson_candidate(self):
        self.assertEqual(lesson_candidate(self.ready(), "worked", ("local:test1",))["status"], "CANDIDATE")
    def test_cross_context(self):
        with self.assertRaises(ValueError): lesson_candidate(self.ready(), "worked", ("local:test1",), "other")
    def test_lesson_evidence(self):
        with self.assertRaises(ValueError): lesson_candidate(self.ready(), "worked", ("invented",))
    def test_bad_checkpoint(self):
        with self.assertRaises(ValueError): resume('{"schema": 2}', "abc")

if __name__ == "__main__": unittest.main()
