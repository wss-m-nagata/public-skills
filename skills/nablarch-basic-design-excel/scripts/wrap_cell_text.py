# -*- coding: utf-8 -*-
"""
結合されていないセルの長文を、枠の幅で折り返して表示する。

【背景】システム機能設計書(バッチ)の「取得条件」（2.5.2 などの E72）のように、結合されていないセルに長い文を書くと、
Excelは右の空きセルへあふれさせて1行で表示する。枠（表の右端）をはみ出し、読みにくい。
結合セルに直すだけでは折り返されず、行の高さも自動では広がらない。
そこで、このスクリプトが次の3つを一度に行う。

処理内容:
    - 指定したセルのうち、次のどちらかに当たるものだけを処理する（どちらでもないセルは、何も変えない）。
        a. 条件が「AND」「OR」でつながっている（条件が2つ以上ある）。
        b. 文の表示幅（半角1・全角2）が、枠の幅（開始列から終了列までの列幅の合計×0.9）を超える。
    - セルを、同じ行の開始列から終了列まで結合し、「折り返して全体を表示」「上揃え」にする。
    - 改行（LF）を、次の規則で入れる。
        1. 条件は、「AND」「OR」の前で、1条件ずつ別の行にする（AND ～＝～ AND ～＝～ のように1行に連ねない）。
        1b. 2つ目以降の条件（AND・OR で始まる行）は、先頭に半角スペースを1つ足して、条件のまとまりが見えるようにする。
        2. 条件の終わり（最初の「。」）のあとに、空行を1行入れる。条件が1つだけのときは、空行を入れない。
        3. 補足の説明は、「。」ごとに、1文ずつ別の行にする。
        4. すでに改行（LF）がある文は、書いた人が整えたものとして、行の分け方を変えない。
        5. 1行が枠の幅を超える行は、Excel が折り返すため、その分の行数を数える。
    - 行の高さを、「1行の高さ×行数」にする（空行も1行に数える）。1行の高さは、--line-height の指定、無ければシートの既定の行の高さ（11.25）である。

使い方:
    python wrap_cell_text.py <入力xlsxパス> <出力xlsxパス> --sheet <シート名> --cells E72 [E73 ...] --end-col AH
        [--sheet-prefix <前方一致>] [--line-height <高さ>]

    --sheet        : 対象のシート名。複数指定できる。
    --sheet-prefix : 対象のシート名の前方一致。複数指定できる（例：「2. SVB」）。
    --cells        : 対象のセル。同じ列・同じ行の組み合わせは、1セルずつ指定する。
    --end-col      : 結合する終了列（枠の右端の列）。表の見出し行（例：E71:AH71）の右端に合わせる。
    --line-height  : 1行の高さ（ポイント）。省略時は、シートの既定の行の高さ。

実行後は、構造の検証で、結合セルの追加と行の高さの変化を許す指定を付ける:
    python verify_layout.py <入力xlsxパス> <出力xlsxパス> --allow-wrap-merges --allow-row-height-changes

終了コード:
    0 = 正常終了（処理したセルが無い場合も含む）
    1 = 入力が正しくない／結合する範囲の右側に、値が入っているセルがある
"""

import argparse
import re
import sys
import unicodedata
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment
from openpyxl.utils import column_index_from_string, get_column_letter

sys.path.insert(0, str(Path(__file__).parent))
from xlsx_common import ensure_utf8_stdio, save_with_shapes  # noqa: E402

# 1行に入る表示幅の見積もりに掛ける係数（fit_row_heights.py と同じ）
WIDTH_RATIO = 0.9
# 条件のつなぎ。「AND 」「OR 」の直前で切る（直前が英字のとき、例：ORDER の途中では切らない）
_CONDITION_BREAK = re.compile(r"(?<![A-Za-z])(?=(?:AND|OR) )")


def _display_width(text):
    """文字列の表示幅を返す。半角は1、全角は2として数える。

    Args:
        text (str): 文字列。

    Returns:
        int: 表示幅。
    """
    return sum(2 if unicodedata.east_asian_width(ch) in "WFA" else 1 for ch in text)


def _column_width(ws, index):
    """列の幅を返す。列ごとの指定が無ければ、シートの既定の列幅を使う。

    Args:
        ws (Worksheet): シート。
        index (int): 列番号（1始まり）。

    Returns:
        float: 列幅。
    """
    for dim in ws.column_dimensions.values():
        if (
            dim.min is not None
            and dim.min <= index <= (dim.max or dim.min)
            and dim.width
        ):
            return dim.width
    return ws.sheet_format.defaultColWidth or 8.43


def _layout_lines(text):
    """文を、条件は1条件ずつ、補足は1文ずつの行に分ける。

    Args:
        text (str): 元の文。セル内改行（LF）があれば、書いた人が整えたものとして、そのまま行に分ける。

    Returns:
        list[str]: 行。条件のあとの空行は、空文字列で表す。
    """
    if "\n" in text:
        return text.split("\n")
    end = text.find("。")
    head, rest = (text, "") if end < 0 else (text[: end + 1], text[end + 1 :])
    conditions = [c.strip() for c in _CONDITION_BREAK.split(head) if c.strip()]
    sentences = [x.strip() for x in re.split(r"(?<=。)", rest) if x.strip()]
    if len(conditions) > 1:
        # 2つ目以降の条件（AND・OR で始まる行）は、先頭に半角スペース1つを足して、条件のまとまりが見えるようにする
        conditions = conditions[:1] + [" " + c for c in conditions[1:]]
        # 条件が複数あるときは、条件と補足の間に空行を入れる
        return conditions + ([""] if sentences else []) + sentences
    # 条件が1つ以下のときは、文ごとに分ける（空行は入れない）
    return [x.strip() for x in re.split(r"(?<=。)", text) if x.strip()]


def _row_count(lines, capacity):
    """行の一覧が、枠の幅に折り返されたときの、表示される行数を返す。

    Args:
        lines (list[str]): 行。
        capacity (float): 1行に入る表示幅。

    Returns:
        int: 表示される行数。空行は1行に数える。
    """
    return sum(max(1, -(-_display_width(line) // int(capacity))) for line in lines)


def wrap_cells(wb, targets, end_col, line_height=None):
    """長文のセルを、結合・折り返し・改行・行の高さの調整で、枠の中に収める。

    Args:
        wb (Workbook): ブック。
        targets (list[tuple[Worksheet, str]]): 対象のシートとセル座標。
        end_col (str): 結合する終了列。
        line_height (float | None): 1行の高さ。None ならシートの既定の行の高さ。

    Returns:
        list[str]: 処理したセルの報告（「シート名!セル 行数」）。

    Raises:
        ValueError: 結合する範囲の右側に値があるセルがあるとき。
    """
    end_index = column_index_from_string(end_col)
    done = []
    for ws, coord in targets:
        cell = ws[coord]
        if not isinstance(cell.value, str) or not cell.value:
            continue
        # 結合済みなら、その範囲の幅を使う。結合されていなければ、開始列から終了列までを枠とする
        merged = next((m for m in ws.merged_cells.ranges if coord in m), None)
        last = merged.max_col if merged else end_index
        capacity = (
            sum(_column_width(ws, i) for i in range(cell.column, last + 1))
            * WIDTH_RATIO
        )
        lines = _layout_lines(cell.value)
        rows = _row_count(lines, capacity)
        # 条件が1行に収まり、改行も要らない（1行のまま）セルは、変えない
        if len(lines) <= 1 and rows <= 1:
            continue

        if merged is None:
            for i in range(cell.column + 1, end_index + 1):
                if ws.cell(cell.row, i).value not in (None, ""):
                    raise ValueError(
                        f"{ws.title}!{get_column_letter(i)}{cell.row} に値があるため、{coord} を結合できません。"
                    )
            ws.merge_cells(
                start_row=cell.row,
                start_column=cell.column,
                end_row=cell.row,
                end_column=end_index,
            )
        cell.value = "\n".join(lines)
        old = cell.alignment
        cell.alignment = Alignment(
            horizontal=old.horizontal, vertical="top", wrap_text=True, indent=old.indent
        )
        height = line_height or ws.sheet_format.defaultRowHeight or 11.25
        ws.row_dimensions[cell.row].height = height * rows
        done.append(f"{ws.title}!{coord} {rows}行")
    return done


def main():
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(
        description="結合されていないセルの長文を、枠の幅で折り返す"
    )
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--sheet", action="append", default=[])
    parser.add_argument("--sheet-prefix", action="append", default=[])
    parser.add_argument("--cells", nargs="+", required=True)
    parser.add_argument("--end-col", required=True)
    parser.add_argument("--line-height", type=float)
    args = parser.parse_args()

    if not args.sheet and not args.sheet_prefix:
        print("NG: --sheet か --sheet-prefix を指定してください。")
        sys.exit(1)
    wb = openpyxl.load_workbook(args.input)
    sheets = [
        ws
        for ws in wb
        if ws.title in args.sheet
        or any(ws.title.startswith(p) for p in args.sheet_prefix)
    ]
    if not sheets:
        print("NG: 対象のシートが見つかりません。")
        sys.exit(1)
    try:
        done = wrap_cells(
            wb,
            [(ws, c) for ws in sheets for c in args.cells],
            args.end_col,
            args.line_height,
        )
    except ValueError as error:
        print(f"NG: {error}")
        sys.exit(1)
    save_with_shapes(wb, args.input, args.output)
    print(f"OK: {len(done)} セルを折り返しました。")
    for line in done:
        print(f"  {line}")


if __name__ == "__main__":
    main()
