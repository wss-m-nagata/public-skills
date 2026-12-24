"""画面単体・結合テスト仕様書の生成結果と互換性を確認する。"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = next((ROOT / "assets/templates/フォーマット").glob("単体テスト仕様書(画面)*.xlsx"))
BUILDER = ROOT / "scripts/build_unit_test_spec.py"
EXAMPLES = ROOT / "assets/examples"


class ScreenTestSpecTest(unittest.TestCase):
    def test_integration_and_unit_modes(self):
        """対象外の続き行、変更箇所、既存の様式とケース一覧を確認する。"""
        definition = json.loads((EXAMPLES / "screen-it.json").read_text(encoding="utf-8"))
        definition["cases"][2]["想定結果"].append("-")
        definition["cases"][2]["changed"] = ["対象外理由"]
        definition["cases"][0]["changed_result_rows"] = [2]
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            source = directory / "spec.json"
            source.write_text(json.dumps(definition, ensure_ascii=False), encoding="utf-8")
            for mode, title in (
                ("--screen-it", "結合テスト仕様書(画面)"),
                ("--screen-e2e", "単体テスト仕様書(画面)"),
            ):
                with self.subTest(mode=mode):
                    output = directory / f"{mode}.xlsx"
                    cases_file = directory / f"{mode}.json"
                    result = subprocess.run(
                        [sys.executable, str(BUILDER), str(TEMPLATE), str(source),
                         str(output), mode, "--cases-json", str(cases_file)],
                        check=True, capture_output=True, text=True, encoding="utf-8",
                    )
                    if mode == "--screen-it":
                        self.assertIn("実行対象 2 件 / 対象外 1 件", result.stdout)
                    wb = load_workbook(output)
                    try:
                        self.assertEqual(wb["表紙"]["J14"].value, title)
                        self.assertEqual(wb["変更履歴"]["S1"].value, title)
                        ws = wb["取引単体"]
                        self.assertEqual([ws.cell(row, 1).value for row in range(11, 17)],
                                         ["1", "1-2", "2", "2-2", "3", "3-2"])
                        self.assertIn("単体テスト仕様書", ws["F15"].value)
                        self.assertIn("product-it.spec.ts", ws["I11"].value)
                        for row in (15, 16):
                            self.assertIsNone(ws.cell(row, 1).fill.patternType)
                            for column in range(2, 18):
                                fill = ws.cell(row, column).fill
                                self.assertEqual(fill.patternType, "solid")
                                self.assertEqual(fill.fgColor.theme, 0)
                                self.assertAlmostEqual(fill.fgColor.tint, -0.499984740745262)
                            self.assertIsNone(ws.cell(row, 15).value)
                        for row in range(11, 15):
                            for column in range(1, 18):
                                self.assertIsNone(ws.cell(row, column).fill.patternType)
                        for cell in (ws["F15"], ws["J12"], wb["表紙"]["J19"]):
                            self.assertTrue(cell.font.color.rgb.endswith("FF0000"))
                        self.assertIn("試験データ", wb.sheetnames)
                    finally:
                        wb.close()
                    cases = json.loads(cases_file.read_text(encoding="utf-8"))["取引単体"]
                    self.assertEqual([case["ケースNo"] for case in cases], ["1", "2", "3"])
                    self.assertEqual(cases[2]["区分"], "対象外")

    def test_existing_unit_example(self):
        """既存の画面E2E定義を変更せず生成できることを確認する。"""
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "unit.xlsx"
            subprocess.run(
                [sys.executable, str(BUILDER), str(TEMPLATE), str(EXAMPLES / "screen-e2e.json"),
                 str(output), "--screen-e2e"],
                check=True, capture_output=True, text=True, encoding="utf-8",
            )
            wb = load_workbook(output)
            try:
                self.assertEqual(wb["表紙"]["J14"].value, "単体テスト仕様書(画面)")
                self.assertIn("条件マトリックス", wb.sheetnames)
                self.assertIn("試験データ", wb.sheetnames)
                self.assertEqual(wb["取引単体"]["A12"].value, "1-2")
            finally:
                wb.close()
