# -*- coding: utf-8 -*-
"""行や項目を消さずに、取り消し線と赤字で「削除した」と示す（論理削除）スクリプト。

行を物理的に消す `delete_rows.py` と使い分ける。

- 論理削除（本スクリプト）… レビューする人に、何が無くなったかを見せたいとき。行は残るため、行の位置は変わらない。
- 物理削除（`delete_rows.py`）… 消えたことを見せなくてよいとき、前の版で論理削除した行を片づけるとき。

指定した行のうち、値のあるセル（結合セルは左上のセル）に、取り消し線を付け、文字色を赤にする。
空欄のセルは、そのままにする。
取り消し線のセルは、設計書を読むとき「削除済み」として扱う（`extract_structure.py` が一覧にする）。

使い方（スクリプトとして）:
    python strike_rows.py <元xlsxパス> <シート名> <行の指定...> --output <出力xlsxパス>
    行の指定は、12 または 18-57 の形（複数可）。

呼び出し側で使う場合は `strike_rows(ws, first_row, last_row)` を使う。
"""

import argparse
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parent))
from xlsx_common import ensure_utf8_stdio, mark_strike_red, save_with_shapes  # noqa: E402


def strike_rows(ws, first_row, last_row):
    """first_row から last_row の、値のあるセルに、取り消し線と赤字を付ける。付けたセルの座標の一覧を返す。"""
    cells = []
    for r in range(first_row, last_row + 1):
        for c in range(1, ws.max_column + 1):
            anchor = mark_strike_red(ws, ws.cell(row=r, column=c).coordinate)
            if anchor and anchor not in cells:
                cells.append(anchor)
    return cells


def parse_rows(text):
    """「12」「18-57」を、(先頭の行, 最後の行) にする。"""
    if "-" in str(text):
        a, b = str(text).split("-", 1)
        return int(a), int(b)
    return int(text), int(text)


def main():
    ensure_utf8_stdio()
    ap = argparse.ArgumentParser(description="行に取り消し線と赤字を付ける（論理削除）")
    ap.add_argument("xlsx")
    ap.add_argument("sheet")
    ap.add_argument("rows", nargs="+", help="12 または 18-57")
    ap.add_argument("--output", required=True)
    ap.add_argument("--emit-cells", help="取り消し線を付けたセルの一覧を書き出すJSON（変更履歴の突き合わせに使う）")
    args = ap.parse_args()
    wb = openpyxl.load_workbook(args.xlsx)
    ws = wb[args.sheet]
    cells = []
    for spec in args.rows:
        first, last = parse_rows(spec)
        cells += strike_rows(ws, first, last)
    save_with_shapes(wb, args.xlsx, args.output)
    if args.emit_cells:
        import json
        Path(args.emit_cells).write_text(json.dumps({args.sheet: cells}, ensure_ascii=False), encoding="utf-8")
    print("struck %d cells of %s -> %s" % (len(cells), args.sheet, args.output))


if __name__ == "__main__":
    main()
