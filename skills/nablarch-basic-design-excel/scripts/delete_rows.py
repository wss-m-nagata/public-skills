# -*- coding: utf-8 -*-
"""シートの途中の行を削除して、下の内容を詰めるスクリプト。

`insert_rows.py` の逆の操作。
openpyxl の `delete_rows` は結合セル・行高・入力規則・印刷範囲を動かさないため、本スクリプトで補う。

- 削除する行の中に収まる結合セルは、削除する。
- 削除する範囲と一部だけ重なる結合セルがあるときは、壊れた表になるため、エラーで止める。
- 削除した行より下にある結合セル・行高・入力規則は、削除した行数だけ上へずらす。
- 印刷範囲は、最終行が削除位置以降にあるときは、削除した行数だけ縮める。
- 数式は書き換えない。削除する範囲を参照する数式や、下のセルを参照する数式があるシートでは使わない。

使い方（スクリプトとして）:
    python delete_rows.py <元xlsxパス> <シート名> <削除する先頭の行番号> <削除する行数> <出力xlsxパス>

呼び出し側で使う場合は `delete_rows_keep_layout(ws, at_row, count)` を使う。

例（『【レコード名】』シートの17行目から3行を削除する場合）:
    python delete_rows.py 外部インタフェース設計書_xxx.xlsx "【レコード名】" 17 3 出力.xlsx
"""

from openpyxl.worksheet.cell_range import CellRange


class DeleteRowsError(Exception):
    """行を削除できないときのエラー。"""


def delete_rows_keep_layout(ws, at_row, count):
    """at_row から count 行を削除し、下の結合セル・行高・入力規則・印刷範囲を詰める。"""
    if count <= 0:
        return
    last = at_row + count - 1

    # 1) 結合セルを記録する。削除範囲と一部だけ重なるものがあれば止める
    merges = []
    for m in list(ws.merged_cells.ranges):
        rng = CellRange(str(m))
        inside = at_row <= rng.min_row and rng.max_row <= last
        outside = rng.max_row < at_row or rng.min_row > last
        if not (inside or outside):
            raise DeleteRowsError(
                f"シート「{ws.title}」の結合セル {rng} が、削除する行（{at_row}〜{last}）と一部だけ重なっている。"
                "削除する範囲を、結合セルの境目に合わせること。"
            )
        if outside:
            merges.append(rng)
    for m in list(ws.merged_cells.ranges):
        ws.unmerge_cells(str(m))

    # 2) 入力規則を記録して外す
    validations = []
    for dv in list(ws.data_validations.dataValidation):
        validations.append((dv, [str(r) for r in dv.sqref.ranges]))
        ws.data_validations.dataValidation.remove(dv)

    # 3) 行高を記録する
    heights = {r: d.height for r, d in ws.row_dimensions.items() if d.height is not None}

    ws.delete_rows(at_row, count)

    # 4) 結合セルを戻す（削除範囲より下はずらす）
    for rng in merges:
        if rng.min_row > last:
            rng.shift(row_shift=-count)
        ws.merge_cells(str(rng))

    # 5) 入力規則を戻す（削除範囲より下はずらし、またぐものは縮め、中に収まるものは外す）
    for dv, ranges in validations:
        kept = []
        for r in ranges:
            rng = CellRange(r)
            if rng.min_row > last:
                rng.shift(row_shift=-count)
            elif rng.max_row < at_row:
                pass
            elif at_row <= rng.min_row and rng.max_row <= last:
                continue
            else:
                top = min(rng.min_row, at_row)
                bottom = rng.max_row - count if rng.max_row > last else at_row - 1
                rng = CellRange(min_col=rng.min_col, max_col=rng.max_col, min_row=top, max_row=bottom)
            kept.append(str(rng))
        if kept:
            dv.sqref = " ".join(kept)
            ws.add_data_validation(dv)

    # 6) 印刷範囲の最終行が、削除位置以降にあるときは縮める
    if ws.print_area:
        area = ws.print_area.split("!")[-1].replace("$", "")
        if ":" in area and "," not in area:
            first, end = area.split(":")
            column = "".join(ch for ch in end if ch.isalpha())
            end_row = int("".join(ch for ch in end if ch.isdigit()))
            if end_row >= at_row:
                ws.print_area = f"{first}:{column}{max(at_row - 1, end_row - count)}"

    # 7) 行高を戻す
    for r in list(ws.row_dimensions.keys()):
        if r >= at_row:
            ws.row_dimensions[r].height = None
    for r, h in heights.items():
        if r < at_row:
            continue
        if r > last:
            ws.row_dimensions[r - count].height = h


if __name__ == "__main__":
    import sys
    from pathlib import Path

    import openpyxl

    sys.path.insert(0, str(Path(__file__).parent))
    from xlsx_common import ensure_utf8_stdio, save_with_shapes

    ensure_utf8_stdio()
    src, sheet, at_row, count, out = sys.argv[1:6]
    wb = openpyxl.load_workbook(src)
    delete_rows_keep_layout(wb[sheet], int(at_row), int(count))
    save_with_shapes(wb, src, out)
    print("deleted %s rows from %s of %s -> %s" % (count, at_row, sheet, out))
