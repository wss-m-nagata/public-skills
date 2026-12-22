# 修正履歴
# 2026/12/22: 新規作成。使わない画面（unused）、章番号の警告、変更履歴の下書きの検証を追加した。
"""function_design_extras.py と、組み立て（build_screen_function_design.py）への組み込みを検証する。"""

import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_screen_function_design as build_mod  # noqa: E402
import function_design_extras as extras  # noqa: E402

TEMPLATE = ROOT / "assets" / "templates" / "フォーマット" / "システム機能設計書(画面)_(取引ID)_(取引名).xlsx"


def _screen(sid, name):
    """検査に通る、最小の画面の定義を返す。"""
    return {
        "id": sid, "name": name,
        "layouts": [{"caption": "初期表示"}],
        "list_areas": [],
        "regions": [{"name": "領域", "items": [
            {"name": "項目", "type": "label", "source": "-", "edit": "-", "initial": "-", "required": "-",
             "domain": "-", "phys": "-", "item_id": "item-a", "phys_note": "-"}]}],
        "io": [],
        "events": [{"name": "初期表示", "timing": "画面を開いたとき", "summary": "表示する。", "next": "-",
                    "server": "なし", "detail": [{"h1": "(1) 状態更新・表示処理"}, {"text": "・表示する。"}]}],
    }


def _definition(*screens):
    return {
        "tx_id": "T01", "tx_name": "試験", "overview": ["概要。"], "users": ["利用者"],
        "header": {"pj": "P", "system": "S", "subsystem": "SS", "author": "A", "date": "2026-12-22",
                   "company": "C", "dept": "D"},
        "screens": list(screens),
    }


class UnusedScreenTest(unittest.TestCase):
    """使わない画面（unused）の補い方。"""

    def test_fills_missing_sections_and_makes_image(self):
        d = _definition({"id": "S01", "name": "使わない子画面", "unused": "初回リリースでは使わない。"})
        with tempfile.TemporaryDirectory() as tmp:
            warns = extras.expand_unused(d, tmp)
            s = d["screens"][0]
            self.assertEqual(s["list_areas"], [])
            self.assertEqual(s["io"], [])
            self.assertTrue(s["regions"] and s["events"])
            self.assertEqual(s["events"][0]["summary"], "初回リリースでは使わない。")
            if warns:
                # 日本語フォントが無い環境では、画像を作れず、警告になる
                self.assertIn("日本語フォント", warns[0])
            else:
                self.assertTrue(os.path.exists(s["layouts"][0]["image"]))

    def test_keeps_written_sections(self):
        d = _definition({**_screen("S01", "画面"), "unused": "使わない。"})
        before = copy.deepcopy(d["screens"][0])
        with tempfile.TemporaryDirectory() as tmp:
            extras.expand_unused(d, tmp)
        s = d["screens"][0]
        self.assertEqual(s["regions"], before["regions"])
        self.assertEqual(s["events"], before["events"])
        self.assertEqual(s["layouts"], before["layouts"])

    def test_non_string_unused_is_error_in_validation(self):
        d = _definition({**_screen("S01", "画面"), "unused": True})
        errs = build_mod._validate(d, ".")
        self.assertTrue(any("unused" in e for e in errs))


class ChapterWarningTest(unittest.TestCase):
    """章番号のずれと、文中の参照の検査。"""

    def test_shift_and_removed(self):
        old = _definition(_screen("A", "a"), _screen("B", "b"), _screen("C", "c"))
        new = _definition(_screen("A", "a"), _screen("C", "c"))
        warns = extras.chapter_shift_warnings(new, old)
        self.assertEqual(len(warns), 2)
        self.assertTrue(any("[C]" in w and "4 章から 3 章" in w for w in warns))
        self.assertTrue(any("[B]" in w and "なくなります" in w for w in warns))

    def test_no_shift_without_change(self):
        d = _definition(_screen("A", "a"), _screen("B", "b"))
        self.assertEqual(extras.chapter_shift_warnings(d, copy.deepcopy(d)), [])

    def test_reference_check(self):
        a = _screen("A", "a")
        a["events"][0]["detail"] = [
            {"text": "・「3.3. 画面項目定義」の区分に従う。"},  # 3 章は B。節の名前も合う
            {"text": "・「3.4. 画面項目定義」を見る。"},  # 4 節は入出力一覧。節の名前が合わない
            {"text": "・「9.3. 画面項目定義」を見る。"},  # 9 章はない
            {"text": "・1.1. 取引概要を見る。"},  # 正しい
        ]
        d = _definition(a, _screen("B", "b"))
        warns = extras.chapter_reference_warnings(d)
        self.assertEqual(len(warns), 2)
        self.assertTrue(any("3.4. 画面項目定義" in w and "入出力一覧" in w for w in warns))
        self.assertTrue(any("9.3. 画面項目定義" in w and "2〜3 章" in w for w in warns))


class HistoryDraftTest(unittest.TestCase):
    """変更履歴の where の下書き。"""

    def test_draft_lists_changed_sections(self):
        s = _screen("A", "a")
        s["regions"][0]["items"][0]["changed"] = ["source"]
        s["events"][0]["detail"][1]["changed"] = True
        d = _definition(s)
        d["_overview_changed"] = [0]
        lines = extras.history_draft(d, ["取引概要: 消えた文"], lambda n, sc: "%d. %s(%s)" % (n, sc["id"], sc["name"]))
        self.assertEqual(lines[0], "1.1. 取引概要")
        self.assertIn("2. A(a)", lines)
        self.assertIn("  - 2.3. No.1 項目", lines)
        self.assertIn("  - 2.6.1. 初期表示イベント", lines)
        self.assertIn("  - 取引概要: 消えた文", lines)

    def test_no_change_no_draft(self):
        self.assertEqual(extras.history_draft(_definition(_screen("A", "a")), [], lambda n, sc: ""), [])


class BuildIntegrationTest(unittest.TestCase):
    """組み立て全体で、使わない画面を警告なしで作れること。"""

    def test_build_with_unused_screen(self):
        d = _definition(_screen("A", "a"), {"id": "B", "name": "使わない子画面", "unused": "初回リリースでは使わない。"})
        with tempfile.TemporaryDirectory() as tmp:
            definition = os.path.join(tmp, "d.json")
            with open(definition, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            output = os.path.join(tmp, "out.xlsx")
            report = build_mod.build(str(TEMPLATE), definition, output)
            self.assertTrue(os.path.exists(output))
            # 通常の画面（A）は画像が無く警告になるが、使わない画面（B）は警告が出ない
            self.assertEqual([w for w in report["warnings"] if "[B(" in w], [])
            self.assertEqual(len(report["sheets"]), 2)


if __name__ == "__main__":
    unittest.main()
