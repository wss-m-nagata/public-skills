# -*- coding: utf-8 -*-
"""
外部インタフェース設計書(JSON/CSV)テンプレートの『目次』シートを、
実際のレコード詳細シート名に機械的に同期するスクリプト。

【背景】
duplicate_sheet.py・rename_sheet.pyでレコード詳細シート（「3.1. [レコード名]」等）を
作成・改名しても、『目次』シート（C12, C13, ...）への反映は自動化されておらず、
両スクリプトの実行後メッセージでも「目次シートは自動更新されません。手動で追記してください」
と案内されるのみだった。この手動フォローが漏れると、目次だけがテンプレートの
プレースホルダー（「3.1. 【レコード名】」）のまま取り残される。
このスクリプトはその同期を機械的に行い、手動での更新漏れを防ぐ。

【前提】
- 『目次』『2. レコード構成』『データ』の3シートが存在すること。
- レコード詳細シートは、シート順で「2. レコード構成」の直後から「データ」の直前までにあること。
  この範囲に配置される「4.」で始まる補足シートはレコード詳細として扱わない。
- 目次のC12を1件目として、以降1行ずつ（C13, C14, ...）に対応させる。
  レコードが2件以上ある場合の目次側の行の書式（フォント等）はテンプレート側に
  あらかじめ用意されているため、このスクリプト側で罫線・書式のコピーは行わない
  （値の書き込みのみ）。レコード数が減った場合は、記入欄に残った古い名称を消す。
  想定を超える件数（既定8件）を検出した場合はエラーで止める。
  B列の次の章見出しや、C列のレコード記入欄以外の値を境界とし、その先は変更しない。

使い方:
    python sync_toc_record_sheets.py <元xlsxパス> <出力xlsxパス> [--max-records N]

例:
    python sync_toc_record_sheets.py 外部インタフェース設計書_ORD002_注文一覧応答_(CSV).xlsx 出力.xlsx
"""

import sys
import argparse
import re
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parent))
from xlsx_common import save_with_shapes, ensure_utf8_stdio

TOC_SHEET = "目次"
RECORD_LIST_SHEET = "2. レコード構成"
DATA_SHEET = "データ"
FIRST_RECORD_ROW = 12
CHAPTER_COL = 2  # B列
RECORD_COL = 3  # C列
DEFAULT_MAX_RECORDS = 8
RECORD_ENTRY = re.compile(r"^3\.\d+\.")


def record_section_end(ws, record_sheets, supplementary_sheets, max_records):
    """レコード記入欄の終了行（この行以降は変更しない）を返す。"""
    limit = FIRST_RECORD_ROW + max_records
    for row in range(FIRST_RECORD_ROW, ws.max_row + 1):
        # 上限が拡張されていても、次章の見出しには到達しない。
        if ws.cell(row=row, column=CHAPTER_COL).value is not None:
            return row
        value = ws.cell(row=row, column=RECORD_COL).value
        if value is None:
            continue
        if isinstance(value, str) and (
            RECORD_ENTRY.match(value)
            or value == "【レコード名】"
            or value in record_sheets
            # 旧版がレコード欄に誤って書いた、見出しのない補足名のみ除去対象とする。
            or (row < limit and value in supplementary_sheets)
        ):
            continue
        # 章見出しがなくても、用途が分からない記載は上書きしない。
        return row
    return max(ws.max_row + 1, limit)


def sync_toc_record_sheets(xlsx_path, output_path, max_records=DEFAULT_MAX_RECORDS):
    wb = openpyxl.load_workbook(xlsx_path)
    for required in (TOC_SHEET, RECORD_LIST_SHEET, DATA_SHEET):
        if required not in wb.sheetnames:
            raise ValueError(
                f"シートが見つかりません: {required}（現在のシート構成: {wb.sheetnames}）\n"
                f"このスクリプトは外部インタフェース設計書(JSON/CSV)テンプレート専用です。"
            )

    names = wb.sheetnames
    start = names.index(RECORD_LIST_SHEET) + 1
    end = names.index(DATA_SHEET)
    if start >= end:
        raise ValueError(
            f"『{RECORD_LIST_SHEET}』と『{DATA_SHEET}』の間にレコード詳細シートが見つかりません"
            f"（シート順: {names}）。duplicate_sheet.pyの`--before-sheet データ`の慣習どおりに"
            f"シートが並んでいるか確認してください。"
        )
    supplementary_sheets = [name for name in names[start:end] if name.startswith("4.")]
    record_sheets = [name for name in names[start:end] if name not in supplementary_sheets]
    if not record_sheets:
        raise ValueError("レコード詳細シートが見つかりません。")
    if len(record_sheets) > max_records:
        raise ValueError(
            f"レコード詳細シートが{len(record_sheets)}件検出されましたが、想定上限（{max_records}件）を"
            f"超えています。『{RECORD_LIST_SHEET}』と『{DATA_SHEET}』の間に想定外のシートが紛れていないか"
            f"確認してください。意図的にこの件数を扱いたい場合は--max-recordsで上限を引き上げてください。"
        )

    ws = wb[TOC_SHEET]
    section_end = record_section_end(ws, record_sheets, supplementary_sheets, max_records)
    if FIRST_RECORD_ROW + len(record_sheets) > section_end:
        raise ValueError(
            f"目次のレコード記入欄が不足しています（{section_end}行目が次の章または別の記載）。"
            "次の章を上書きせず、目次の記入欄を広げてください。"
        )
    written = []
    for i, sheet_name in enumerate(record_sheets):
        row = FIRST_RECORD_ROW + i
        cell = ws.cell(row=row, column=RECORD_COL)
        before = cell.value
        cell.value = sheet_name
        written.append((cell.coordinate, before, sheet_name))

    # 以前に上限を引き上げていた場合も、記入欄の境界までの旧レコード名だけを消す。
    last_row = min(ws.max_row, section_end - 1)
    for row in range(FIRST_RECORD_ROW + len(record_sheets), last_row + 1):
        cell = ws.cell(row=row, column=RECORD_COL)
        if cell.value is not None:
            before = cell.value
            cell.value = None
            written.append((cell.coordinate, before, None))

    save_with_shapes(wb, xlsx_path, output_path)
    return {"record_sheets": record_sheets, "written": written}


def main():
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("xlsx_path")
    parser.add_argument("output_path")
    parser.add_argument("--max-records", type=int, default=DEFAULT_MAX_RECORDS)
    args = parser.parse_args()

    result = sync_toc_record_sheets(args.xlsx_path, args.output_path, args.max_records)
    print(f"=== 目次シート同期結果: {args.output_path} ===")
    print(f"検出したレコード詳細シート: {result['record_sheets']}")
    for coord, before, after in result["written"]:
        print(f"  目次!{coord} : {before!r} -> {after!r}")


if __name__ == "__main__":
    main()
