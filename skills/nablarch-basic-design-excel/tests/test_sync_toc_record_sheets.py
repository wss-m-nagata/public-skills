import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from sync_toc_record_sheets import sync_toc_record_sheets


class SyncTocRecordSheetsTest(unittest.TestCase):
    def sync(self, record_names, old_entries, supplementary=False, max_records=8,
             next_chapter=None):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "before.xlsx"
            output = Path(directory) / "after.xlsx"
            wb = Workbook()
            toc = wb.active
            toc.title = "目次"
            wb.create_sheet("2. レコード構成")
            for name in record_names:
                wb.create_sheet(name)
            if supplementary:
                wb.create_sheet("4.1. 補足（エラー）")
            wb.create_sheet("データ")
            for row, name in enumerate(old_entries, start=12):
                toc.cell(row, 3, name)
            other_row = max(20, 12 + len(old_entries))
            if next_chapter:
                other_row, heading, entry = next_chapter
                toc.cell(other_row, 2, heading)
                toc.cell(other_row, 3, entry)
            else:
                toc.cell(other_row, 3, "その他の章")
            wb.save(source)
            wb.close()
            result = sync_toc_record_sheets(source, output, max_records)
            result_book = load_workbook(output)
            try:
                entries = [result_book["目次"].cell(row, 3).value for row in range(12, other_row + 1)]
                if next_chapter:
                    self.assertEqual(result_book["目次"].cell(other_row, 2).value, heading)
            finally:
                result_book.close()
            return result, entries

    def test_updates_renamed_and_multiple_records(self):
        names = ["3.1. 顧客", "3.2. 注文"]
        result, entries = self.sync(names, ["3.1. 【レコード名】"])
        self.assertEqual(result["record_sheets"], names)
        self.assertEqual(entries[:2], names)

    def test_clears_deleted_records_without_touching_other_sections(self):
        _, entries = self.sync(
            ["3.1. 顧客"], ["3.1. 顧客", "3.2. 削除済み", "3.3. 削除済み"]
        )
        self.assertEqual(entries[:3], ["3.1. 顧客", None, None])
        self.assertEqual(entries[8], "その他の章")

    def test_excludes_supplementary_sheet_already_present(self):
        result, entries = self.sync(
            ["3.1. 顧客"], ["3.1. 顧客", "4.1. 補足（エラー）"], supplementary=True
        )
        self.assertEqual(result["record_sheets"], ["3.1. 顧客"])
        self.assertEqual(entries[:2], ["3.1. 顧客", None])

    def test_clears_entries_from_previous_larger_record_limit(self):
        _, entries = self.sync(
            ["3.1. 顧客"], [f"3.{i}. 旧レコード" for i in range(1, 11)]
        )
        self.assertEqual(entries[:10], ["3.1. 顧客"] + [None] * 9)
        self.assertEqual(entries[10], "その他の章")

    def test_preserves_next_chapter_inside_expanded_limit(self):
        result, entries = self.sync(
            ["3.1. 明細"], ["3.1. 明細", "3.2. 削除済み"],
            supplementary=True, max_records=10,
            next_chapter=(20, "4. 補足", "4.1. 補足（エラー）"),
        )
        self.assertEqual(entries[:2], ["3.1. 明細", None])
        self.assertEqual(entries[8], "4.1. 補足（エラー）")
        self.assertNotIn("C20", [item[0] for item in result["written"]])

    def test_refuses_to_overwrite_next_chapter_when_records_grow(self):
        with self.assertRaisesRegex(ValueError, "目次のレコード記入欄"):
            self.sync(
                [f"3.{i}. レコード" for i in range(1, 10)], [],
                supplementary=True, max_records=10,
                next_chapter=(20, "4. 補足", "4.1. 補足（エラー）"),
            )

    def test_preserves_unrelated_text_inside_expanded_limit(self):
        _, entries = self.sync(
            ["3.1. 明細"], ["3.1. 明細", "3.2. 削除済み"], max_records=10
        )
        self.assertEqual(entries[:2], ["3.1. 明細", None])
        self.assertEqual(entries[8], "その他の章")

    def test_rejects_workbook_without_record_sheet(self):
        with self.assertRaisesRegex(ValueError, "レコード詳細シートが見つかりません"):
            self.sync([], [], supplementary=True)

    def test_rejects_too_many_record_sheets(self):
        with self.assertRaisesRegex(ValueError, "想定上限"):
            self.sync(["3.1. 顧客", "3.2. 注文"], [], max_records=1)


if __name__ == "__main__":
    unittest.main()
