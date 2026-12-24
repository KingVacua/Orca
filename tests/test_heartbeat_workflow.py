"""Guard the Apollyon heartbeat workflow writer against protected main."""

from __future__ import annotations

import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HEARTBEAT = REPO / ".github" / "workflows" / "heartbeat.yml"
README = REPO / "README.md"
STATUS_README = REPO / "status" / "README.md"


class HeartbeatWorkflowTests(unittest.TestCase):
    def test_every_push_targets_the_status_branch(self):
        text = HEARTBEAT.read_text(encoding="utf-8")
        push_lines = [line.strip() for line in text.splitlines() if "git push" in line]
        self.assertGreaterEqual(len(push_lines), 2, push_lines)
        for line in push_lines:
            self.assertIn("origin HEAD:status", line)
        self.assertNotIn("HEAD:main", text)
        self.assertNotIn("origin/main", text)
        self.assertIn("group: status-writers-main", text)
        self.assertIn("origin status:refs/remotes/origin/status", text)

    def test_docs_point_to_the_status_branch(self):
        link = "https://raw.githubusercontent.com/KingVacua/Orca/status/status/heartbeat.json"
        self.assertIn(link, README.read_text(encoding="utf-8"))
        self.assertIn(link, STATUS_README.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
