"""入力シートの項目正本と生成物、既定値の読み取りの整合性を検証する。"""

import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "project-intake"))
from build_intake import COL_ID, COL_INPUT, build_guide, build_xlsx, load_items
from read_intake import read_intake


ITEMS = ROOT / "assets" / "project-intake" / "items.toml"
XLSX = ITEMS.with_name("プロジェクト入力シート.xlsx")
GUIDE = ROOT / "references" / "intake-guide.md"


class IntakeGenerationTest(unittest.TestCase):
    def test_generated_workbook_and_guide_match_source(self):
        data = load_items(ITEMS)
        with tempfile.TemporaryDirectory() as folder:
            xlsx = Path(folder) / XLSX.name
            guide = Path(folder) / GUIDE.name
            build_xlsx(data, xlsx)
            build_guide(data, guide)
            self.assertEqual(GUIDE.read_bytes(), guide.read_bytes())
            distributed = load_workbook(XLSX, read_only=True)
            generated = load_workbook(xlsx, read_only=True)
            try:
                self.assertEqual(distributed.sheetnames, generated.sheetnames)
                for name in distributed.sheetnames:
                    self.assertEqual(
                        list(distributed[name].values),
                        list(generated[name].values),
                        f"{name}の記載が項目正本からの生成結果と一致しません",
                    )
            finally:
                distributed.close()
                generated.close()

    def test_role_default_and_explicit_override(self):
        def role_from(path):
            result = read_intake(path)
            return next(item for item in result["items"] if item["id"] == "dev.roles")

        role = role_from(XLSX)
        self.assertEqual(role["status"], "既定値")
        self.assertIn("コミットは原則人（明示指示でAI可）", role["resolved"])
        self.assertIn("PR作成は人またはAI", role["resolved"])

        # 任意の既定値を使う欄は、プロジェクト固有の入力があればその値を優先する。
        explicit_role = "このプロジェクトでは人がPRを作成する"
        for input_value, expected_role in ((None, role["resolved"]), (explicit_role, explicit_role)):
            with self.subTest(input_value=input_value), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / XLSX.name
                wb = load_workbook(XLSX)
                try:
                    sheet = wb["開発の進め方"]
                    row = next(
                        row for row in range(1, sheet.max_row + 1)
                        if sheet.cell(row, COL_ID).value == "dev.roles"
                    )
                    sheet.cell(row, COL_INPUT).value = input_value
                    wb.save(path)
                finally:
                    wb.close()
                actual = role_from(path)
                self.assertEqual(actual["resolved"], expected_role)
                if input_value is None:
                    self.assertEqual(actual["status"], "既定値")


if __name__ == "__main__":
    unittest.main()
