"""紐づけ確認の通知先を検証する。"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "assets" / "runtime"))
import sync


class FakeGh:
    def __init__(self):
        self.sent = []
        self.lookups = []

    def find_open_issue(self, title):
        return 90

    def assignees(self, number):
        self.lookups.append(number)
        return {1: ["alice", "bob"], 2: []}[number]

    def comment(self, number, body):
        self.sent.append((number, body))


class ConfirmMentionTests(unittest.TestCase):
    def test_each_item_uses_current_assignees_or_fallback(self):
        runner = sync.Runner.__new__(sync.Runner)
        runner.cfg = {"notify": {"confirmers": ["fallback"]}}
        runner.templates = {"confirm_header": "{mentions}確認してください。"}
        runner.gh = FakeGh()
        items = [
            ({"issue_number": "1", "assignee": "old", "state": ""}, "", "#1 の確認"),
            ({"issue_number": "2", "assignee": "old", "state": ""}, "", "#2 の確認"),
            (None, "", "Issue がない行"),
            (None, "", "#1 の名称変更の可能性"),
        ]
        runner.post_confirm(items)
        body = runner.gh.sent[0][1]
        self.assertIn("- @alice @bob #1 の確認", body)
        self.assertIn("- @fallback #2 の確認", body)
        self.assertIn("- @fallback Issue がない行", body)
        self.assertIn("- @alice @bob #1 の名称変更の可能性", body)
        self.assertNotIn("@old", body)
        self.assertEqual(runner.gh.lookups, [1, 2])


if __name__ == "__main__":
    unittest.main()
