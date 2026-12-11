"""AI分類の対象制限と、任意の分類ラベルの付与を検証する。"""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "assets/runtime"))
import issue_classification as triage

spec = importlib.util.spec_from_file_location("generator", ROOT / "scripts/generate.py")
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)


def settings():
    return {"enabled": True, "wbs_level1": ["課題"], "parent_title": "課題管理（例）", "bot_login": "example-wbs[bot]",
            "labels": [{"name": "設計課題", "description": "設計の不備"},
                       {"name": "仕様課題", "description": "仕様の調整"}]}


class ScopeTests(unittest.TestCase):
    def test_wbs_issue_and_existing_child(self):
        issue = {"body": "WBS から起票した Issue です。\n| 階層 | 課題 ＞ 詳細 ＞ 作業 |"}
        self.assertTrue(triage.target(issue, None, settings()))
        self.assertFalse(triage.target({"body": issue["body"].replace("課題 ＞", "改善 ＞")}, None, settings()))
        self.assertTrue(triage.target({"body": ""}, {"title": "課題管理（例）"}, settings()))
        self.assertFalse(triage.target({"body": "課題"}, None, settings()))

    def test_classified_issue_is_not_reclassified(self):
        issue = {"title": "例", "body": "", "labels": [{"name": "仕様課題"}]}
        with patch.object(triage, "github", side_effect=[issue, {"title": "課題管理（例）"}]):
            self.assertIsNone(triage.prepare("org/repo", 3, settings()))

    def test_generic_categories_not_fixed_to_two(self):
        options = settings()
        options["labels"] = [{"name": "性能", "description": "速度"},
                             {"name": "表示", "description": "画面"},
                             {"name": "運用", "description": "運用手順"}]
        self.assertEqual(triage.validate(options), ["性能", "表示", "運用"])


class ApplyTests(unittest.TestCase):
    def test_inconclusive_and_invalid_never_write(self):
        with patch.object(triage.subprocess, "run") as run:
            triage.apply("org/repo", 3, settings(), {"choice": None})
            with self.assertRaises(ValueError):
                triage.apply("org/repo", 3, settings(), {"choice": 9})
            run.assert_not_called()

    def test_valid_label_added_only_if_not_already_classified(self):
        with patch.object(triage, "inspect", return_value=({}, True)), \
             patch.object(triage, "github", return_value=[{"name": "設計課題"}, {"name": "仕様課題"}]), \
             patch.object(triage.subprocess, "run") as run:
            triage.apply("org/repo", 3, settings(), {"choice": 1})
            run.assert_called_once_with(["gh", "issue", "edit", "3", "--repo", "org/repo", "--add-label", "仕様課題"], check=True)

    def test_label_deleted_or_issue_changed_does_not_write(self):
        with patch.object(triage, "inspect", return_value=({}, True)), \
             patch.object(triage, "github", return_value=[]), patch.object(triage.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "ありません"):
                triage.apply("org/repo", 3, settings(), {"choice": 0})
            run.assert_not_called()
        with patch.object(triage, "inspect", return_value=({}, False)), patch.object(triage.subprocess, "run") as run:
            triage.apply("org/repo", 3, settings(), {"choice": 0})
            run.assert_not_called()


class GeneratorTests(unittest.TestCase):
    def test_opt_in_and_arbitrary_labels(self):
        cfg = {"paths": {"runtime_dir": "runtime", "data_dir": "data", "workflow": ".github/workflows/sync.yml",
                         "operation_skill_dir": ".claude/skills/operation"}, "actions": {}}
        self.assertNotIn(Path("runtime/issue_classification.py"), generator.build_files(cfg))
        cfg["issue_classification"] = settings()
        files = generator.build_files(cfg)
        self.assertIn(Path("runtime/issue_classification.py"), files)
        workflow = files[Path(".github/workflows/wbs-issue-classify.yml")]
        self.assertIn("workflow_dispatch", workflow)
        self.assertIn("example-wbs[bot]", workflow)
        self.assertIn("structured_output", workflow)

    def test_setup_reuses_existing_and_plans_only_missing_labels(self):
        path = ROOT / "scripts/setup_label.py"
        module_spec = importlib.util.spec_from_file_location("setup_label", path)
        setup = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(setup)
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.json"
            config.write_text(json.dumps({"issue_classification": settings()}, ensure_ascii=False), encoding="utf-8")
            result = type("Result", (), {"stdout": "wbs-issue\n設計課題\n"})()
            with patch.object(sys, "argv", ["setup_label.py", "--repo", "org/repo", "--config", str(config), "--dry-run"]), \
                 patch.object(setup.subprocess, "run", return_value=result) as run:
                setup.main()
            self.assertEqual(run.call_count, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
