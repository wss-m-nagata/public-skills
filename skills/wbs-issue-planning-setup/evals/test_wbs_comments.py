"""WBS 進捗コメントの判定と生成物を検証する。"""

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "assets" / "runtime"))
import wbs_comments as wc

spec = importlib.util.spec_from_file_location("generator", ROOT / "scripts" / "generate.py")
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)


def item(key, status="未着手", row=3):
    return types.SimpleNamespace(target=True, row=types.SimpleNamespace(key=key, wbs_id=key, status=status, row_no=row))


def link(key="A", number="7", state="", kind="task"):
    return {"wbs_key": key, "issue_number": number, "state": state, "kind": kind}


class CandidateTests(unittest.TestCase):
    def test_only_explicit_unambiguous_active_links(self):
        judged = [item("A"), item("B"), item("C"), item("D"), item("E"), item("E")]
        table = [link(), link("B", "8", "dropped"), link("C", "9", kind="feature_parent"),
                 link("D", "10"), link("D", "11"), link("E", "12")]
        self.assertEqual([(x.key, n) for x, n in wc.candidates(judged, table, {"完了"})], [("A", 7)])

    def test_completed_and_event_filter(self):
        judged = [item("A", "完了"), item("B"), item("C")]
        table = [link("A", "1"), link("B", "2"), link("C", "3")]
        self.assertEqual([(x.key, n) for x, n in wc.candidates(judged, table, {"完了"}, 2)], [("B", 2)])

    def test_closed_link_is_checked_but_pending_link_is_not(self):
        judged = [item("A"), item("B")]
        table = [link("A", "1", "closed"), link("B", "2", "drop_pending")]
        self.assertEqual([(x.key, n) for x, n in wc.candidates(judged, table, {"完了"})], [("A", 1)])

    def test_excluded_row_is_not_notified(self):
        row = item("A")
        row.target = False
        self.assertEqual(wc.candidates([row], [link()], {"完了"}), [])

    def test_open_comment_only_at_same_cell_for_same_issue(self):
        anchors = {"x": {"range": {"sheetId": 1, "startRowIndex": 2, "startColumnIndex": 8}}}
        thread = {"anchorId": "x", "status": "OPEN", "headPost": {"content": "【進捗管理AI】 [WBS:A Issue:#7]"}}
        self.assertTrue(wc.already_open([thread], anchors, 1, 2, 8, "[WBS:A Issue:#7]"))
        self.assertFalse(wc.already_open([thread], anchors, 1, 3, 8, "[WBS:A Issue:#7]"))
        thread["status"] = "RESOLVED"
        self.assertFalse(wc.already_open([thread], anchors, 1, 2, 8, "[WBS:A Issue:#7]"))


class RuntimeTests(unittest.TestCase):
    def run_case(self, live_id="A", live_status="未着手", issue_state="closed", dry_run=False):
        calls = []
        row = item("A").row
        layout = types.SimpleNamespace(id_col=1, status_col=9)
        cfg = {"wbs_comments": {"enabled": True, "spreadsheet_id": "sheet"},
               "wbs": {"fetch_command": "fetch", "xlsx_path": "x", "sheet": "WBS"},
               "repository": "org/repo", "project_owner": "org"}
        metadata = {"sheets": [{"properties": {"title": "WBS", "sheetId": 1}}]}

        def fake_request(session, method, url, **kwargs):
            calls.append((method, url, kwargs))
            if method == "POST":
                return {"commentUpdateState": "ALL_SAVED", "replies": [{"insertComment": {"commentThread": {"commentId": "1"}}}]}
            if url.endswith("batchGet"):
                return {"valueRanges": [{"values": [[live_id]]}, {"values": [[live_status]]}]}
            return metadata

        gh = types.SimpleNamespace(issue_info=lambda n: {"state": issue_state, "state_reason": "completed"},
                                   issue_url=lambda n: f"https://github.com/org/repo/issues/{n}")
        auth = types.ModuleType("google.auth")
        auth.default = lambda **kwargs: (object(), None)
        google = types.ModuleType("google")
        google.auth = auth
        transport = types.ModuleType("google.auth.transport")
        requests = types.ModuleType("google.auth.transport.requests")
        requests.AuthorizedSession = lambda credentials: object()
        modules = {"google": google, "google.auth": auth, "google.auth.transport": transport,
                   "google.auth.transport.requests": requests}
        with patch.dict(sys.modules, modules), patch.object(wc.subprocess, "run"), \
             patch.object(wc, "analyze", return_value=(layout, [types.SimpleNamespace(row=row, target=True)], [])), \
             patch.object(wc, "read_table", return_value=[link()]), patch.object(wc, "request", side_effect=fake_request), \
             patch.object(wc, "Gh", return_value=gh):
            wc.run(cfg, Path("."), dry_run=dry_run)
        return calls

    def test_post_points_to_status_cell(self):
        calls = self.run_case()
        post = [x for x in calls if x[0] == "POST"][0]
        comment = post[2]["json"]["requests"][0]["insertComment"]
        self.assertEqual(comment["coordinate"], {"sheetId": 1, "rowIndex": 2, "columnIndex": 8})
        self.assertIn("【進捗管理AI】", comment["content"])

    def test_dry_run_and_open_issue_do_not_post(self):
        for kwargs in ({"dry_run": True}, {"issue_state": "open"}):
            self.assertFalse(any(x[0] == "POST" for x in self.run_case(**kwargs)))

    def test_changed_live_row_stops(self):
        with self.assertRaisesRegex(ValueError, "変更"):
            self.run_case(live_id="B")
        with self.assertRaisesRegex(ValueError, "変更"):
            self.run_case(live_status="完了")

    def test_disabled_does_not_fetch(self):
        with patch.object(wc.subprocess, "run") as fetch:
            wc.run({}, Path("."))
        fetch.assert_not_called()


class GeneratorTests(unittest.TestCase):
    def test_feature_only_generated_when_enabled(self):
        cfg = {"paths": {"runtime_dir": "runtime", "data_dir": "data", "workflow": ".github/workflows/sync.yml",
                         "operation_skill_dir": ".claude/skills/operation"}, "actions": {}}
        files = generator.build_files(cfg)
        self.assertNotIn(Path("runtime/wbs_comments.py"), files)
        cfg["wbs_comments"] = {"enabled": True, "spreadsheet_id": "test"}
        cfg["actions"]["wbs_auth"] = {"type": "google_wif", "provider_variable": "PROVIDER", "service_account_variable": "ACCOUNT"}
        files = generator.build_files(cfg)
        self.assertIn(Path("runtime/wbs_comments.py"), files)
        workflow = files[Path(".github/workflows/wbs-comment-check.yml")]
        self.assertIn("types: [closed]", workflow)
        self.assertIn("--dry-run", workflow)
        self.assertIn("google-auth", files[Path("runtime/pyproject.toml")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
