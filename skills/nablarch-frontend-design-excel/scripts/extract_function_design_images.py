# -*- coding: utf-8 -*-
"""
既存のシステム機能設計書(画面)から、2.1 画面レイアウトの画像を取り出し、定義JSONの layouts[].image に書き出す。

【背景】画像は、リポジトリに置かず、作業フォルダ（.agents/state/ の下）に置く決まりである（記入要領「2.1. 画面レイアウト」）。
そのため、既存の設計書を作り直すときは、作業フォルダに画像が無い。
画像は、設計書のxlsxに貼られているため、xlsx から取り出して使う。

処理内容:
    - 定義JSONの画面ごとに、シート名（build_screen_function_design.py と同じ求め方）を求める。
    - そのシートの drawing にある画像（xdr:pic。グループの中を含む）を、XMLの順に集める。
      組み立てスクリプトは layouts の順に画像を貼るため、この順が layouts の順になる。
    - 画像の数と、layouts のうち image を指定したものの数が合わないときは、何も書かずに止まる。
    - 出力先に、image のパス（定義JSONからの相対パス）のとおりに書き出す。同じパスのファイルがあれば止まる。

使い方:
    python extract_function_design_images.py <設計書xlsx> <定義json> <出力フォルダ>

    出力フォルダには、作業フォルダに写した定義JSONのあるフォルダを指定する（リポジトリの設計書のフォルダには指定しない）。
"""
import argparse
import json
import posixpath
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_screen_function_design import _sheet_name  # noqa: E402
from restore_shapes import NS_R, _find_drawing_for_sheet, _sheet_name_to_target  # noqa: E402
from xlsx_common import ensure_utf8_stdio  # noqa: E402

NS_XDR = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"


def _layout_pictures(root):
    """通常欄の画像だけを配置順に返す。"""
    for anchor in root:
        column = anchor.findtext(f"{{{NS_XDR}}}from/{{{NS_XDR}}}col")
        if column is not None and int(column) >= 38:
            continue
        yield from anchor.iter(f"{{{NS_XDR}}}pic")


def _pictures(zf, drawing):
    """drawing の画像の中身を、XMLの順に返す。"""
    root = ET.fromstring(zf.read(drawing))
    rels_path = posixpath.join(posixpath.dirname(drawing), "_rels", posixpath.basename(drawing) + ".rels")
    rels = {
        rel.attrib["Id"]: rel.attrib["Target"]
        for rel in ET.fromstring(zf.read(rels_path)).findall(f"{{{NS_RELS}}}Relationship")
    }
    contents = []
    # AM列以降の比較用画像は通常のレイアウトに数えない。グループ内の画像も対象。
    for pic in _layout_pictures(root):
        blip = pic.find(f".//{{{NS_A}}}blip")
        target = rels[blip.attrib[f"{{{NS_R}}}embed"]]
        # Target が絶対パス（/xl/media/...）なら先頭の / を外し、相対パスなら drawing のあるフォルダからたどる
        if target.startswith("/"):
            member = target.lstrip("/")
        else:
            member = posixpath.normpath(posixpath.join(posixpath.dirname(drawing), target))
        contents.append(zf.read(member))
    return contents


def extract(workbook_path, definition_path, output_dir):
    """画面ごとの画像を、layouts の順に取り出して書き出す。誤りがあれば、何も書かずに止まる。"""
    definition = json.loads(Path(definition_path).read_text(encoding="utf-8"))
    destination = Path(output_dir)
    files = []
    errors = []
    with zipfile.ZipFile(workbook_path) as zf:
        sheets = _sheet_name_to_target(zf)
        for i, screen in enumerate(definition["screens"]):
            # 画面のシートと、その画像を求める
            names = [lay["image"] for lay in screen.get("layouts") or [] if lay.get("image")]
            if not names:
                continue
            sheet = _sheet_name(i + 2, screen)
            if sheet not in sheets:
                errors.append(f"{sheet}: シートが見つかりません。")
                continue
            drawing = _find_drawing_for_sheet(zf, sheets[sheet])
            contents = _pictures(zf, drawing) if drawing else []
            if len(contents) != len(names):
                errors.append(f"{sheet}: 画像の数（{len(contents)}）が、layouts の画像の数（{len(names)}）と合いません。")
                continue
            files.extend((destination / name, content) for name, content in zip(names, contents))
    # 上書きしない（手で直した画像を消さないため）
    errors.extend(f"{path}: すでにあります。" for path, _ in files if path.exists())
    if errors:
        raise ValueError("\n".join(errors))
    for path, content in files:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return [path for path, _ in files]


def main():
    """設計書、定義JSON、出力フォルダを受け取る。"""
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("workbook")
    parser.add_argument("definition")
    parser.add_argument("output_dir")
    args = parser.parse_args()
    try:
        paths = extract(args.workbook, args.definition, args.output_dir)
    except ValueError as error:
        print(error, file=sys.stderr)
        sys.exit(1)
    print(f"画像を {len(paths)} 枚、書き出しました: {args.output_dir}")


if __name__ == "__main__":
    main()
