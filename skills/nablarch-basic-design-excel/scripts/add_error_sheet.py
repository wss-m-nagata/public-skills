# -*- coding: utf-8 -*-
"""
外部インタフェース設計書(JSON)に、エラーの一覧を書いた補足シート（4.<番号>. 補足（エラー））を足すスクリプト。

エラーのメッセージID・ステータス・発生条件・文言は、応答電文の設計書に定義する（別のエラー一覧のファイルは作らない）。
補足シートは、レコードのシート（3.x.）の後ろ、『データ』の前に置く。

使い方:
    python add_error_sheet.py <元xlsx> <エラー定義json> <出力xlsx>

エラー定義JSONの形式:
{
  "sheet_name": "4.1. 補足（エラー）",
  "heading": "4.1.1. エラー",
  "lead": "エラーの本文は、API共通仕様の error_code、message、detail で返す。",   # 省略可
  "errors": [
    {"id": "EPR1003001", "status": 400, "condition": "商品分類コードが半角数字8桁でない",
     "message": "「商品分類の編集」の商品分類コードを、半角数字8桁で入力してください。"}
  ],
  "notes": [                                                                   # 省略可
    "・メッセージの {…} は、画面の商品分類名・商品分類コードに置き換える。"
  ]
}

notes は、表の下に、1行あけて、1要素を1行として書く（置き換え文字の決まりなど、このシートのメッセージの注記）。
"""

import argparse
import json
import math
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

sys.path.insert(0, str(Path(__file__).parent))
from xlsx_common import ensure_utf8_stdio, save_with_shapes

# 列の幅（A:No. B:メッセージID C:ステータス D:発生条件 E:メッセージ）
_WIDTHS = {"A": 6, "B": 16, "C": 12, "D": 46, "E": 70}
_THIN = Side(style="thin", color="000000")


def _width(text):
    """文字列の表示幅（半角=1、全角=2）を返す。"""
    return sum(2 if ord(ch) > 0x7F else 1 for ch in text)


def add_error_sheet(xlsx_path, spec, output_path):
    """エラーの補足シートを、『データ』の前に足して保存する。"""
    wb = openpyxl.load_workbook(xlsx_path)
    name = spec["sheet_name"]
    if name in wb.sheetnames:
        raise SystemExit("同名のシートが既にあります: %s" % name)
    before = wb["データ"] if "データ" in wb.sheetnames else None
    ws = wb.create_sheet(name, wb.sheetnames.index("データ") if before else None)
    ws.sheet_view.showGridLines = False
    for col, w in _WIDTHS.items():
        ws.column_dimensions[col].width = w

    # 1. 見出しと導入文
    ws["A1"] = spec["heading"]
    ws["A1"].font = Font(bold=True, size=12)
    row = 3
    if spec.get("lead"):
        ws.cell(row, 1, spec["lead"])
        row += 2

    # 2. 表の見出し
    for i, title in enumerate(["No.", "メッセージID", "ステータス", "発生条件", "メッセージ"], 1):
        c = ws.cell(row, i, title)
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="D9D9D9")
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = Border(top=_THIN, bottom=_THIN, left=_THIN, right=_THIN)

    # 3. エラーの行
    for n, e in enumerate(spec["errors"], 1):
        row += 1
        values = [n, e["id"], e["status"], e["condition"], e["message"]]
        for i, v in enumerate(values, 1):
            c = ws.cell(row, i, v)
            c.alignment = Alignment(
                horizontal="center" if i <= 3 else "left", vertical="top", wrap_text=True
            )
            c.border = Border(top=_THIN, bottom=_THIN, left=_THIN, right=_THIN)
        # 折り返した行数に合わせて、行の高さを決める（全角は幅2として数える）
        lines = max(
            math.ceil(_width(e["condition"]) / (_WIDTHS["D"] - 2)),
            math.ceil(_width(e["message"]) / (_WIDTHS["E"] - 2)),
            1,
        )
        ws.row_dimensions[row].height = 16 * lines + 2

    # 4. 表の下の注記（1行あけて、1要素を1行として書く）
    row += 1
    for note in spec.get("notes", []):
        row += 1
        ws.cell(row, 1, note)

    save_with_shapes(wb, xlsx_path, output_path)
    return len(spec["errors"])


def main():
    ensure_utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xlsx_path")
    ap.add_argument("spec_json")
    ap.add_argument("output_path")
    a = ap.parse_args()
    spec = json.loads(Path(a.spec_json).read_text(encoding="utf-8"))
    n = add_error_sheet(a.xlsx_path, spec, a.output_path)
    print("エラーの補足シートを追加しました（%d件）: %s" % (n, a.output_path))


if __name__ == "__main__":
    main()
