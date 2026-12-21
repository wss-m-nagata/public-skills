# -*- coding: utf-8 -*-
# 修正履歴
# 2026/12/21: 画面共通部品の設計内容JSONを扱えるようにした。印を付けた行を元の配列に戻し、決まった形式で保存する。
"""
定義JSONから、赤字の印（"changed"）をすべて外す。

【背景】定義JSONの changed は、その版で変えた行・セルを赤字にする印である。
前の版の印を残したまま組み立てると、前の版の変更まで赤字になる。
そのため、版を上げるときは、内容を直す前に、このスクリプトで印を外し、今回変えたところにだけ付け直す。

処理内容:
    - JSONのすべての階層をたどり、キーが "changed" のものを消す。
    - 消した件数を表示する。印が無ければ、ファイルを書き換えない。
    - 書き出しは、元のインデント（--indent。既定は1）、UTF-8、改行LFで行う。
    - 画面共通部品の設計内容JSON（overview と layout を持つもの）は、次のように扱う。
      - 印を付けた行（{"cells": [...], "changed": ...}）は、元の配列に戻す。
      - ui_component_json.save_content_json の形式（インデント2、全角スペースは \\u3000）で保存する。--indent は使わない。

使い方:
    python clear_changed_flags.py <定義json> [--indent 1]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from xlsx_common import ensure_utf8_stdio  # noqa: E402
from ui_component_json import save_content_json  # noqa: E402


def clear(node):
    """node の中の changed を消し、消した件数を返す。"""
    count = 0
    if isinstance(node, dict):
        if "changed" in node:
            del node["changed"]
            count += 1
        for value in node.values():
            count += clear(value)
    elif isinstance(node, list):
        for value in node:
            count += clear(value)
    return count


def _unwrap_rows(node):
    """印を外したあとに残る {"cells": [...]} の行を、元の配列に戻す（画面共通部品の設計内容JSONだけで使う）。"""
    if isinstance(node, dict):
        return {key: _unwrap_rows(value) for key, value in node.items()}
    if isinstance(node, list):
        return [item["cells"] if isinstance(item, dict) and set(item) == {"cells"} else _unwrap_rows(item) for item in node]
    return node


def main():
    """定義JSONを受け取り、changed を外して書き戻す。"""
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("definition")
    parser.add_argument("--indent", type=int, default=1)
    args = parser.parse_args()
    path = Path(args.definition)
    data = json.loads(path.read_text(encoding="utf-8"))
    count = clear(data)
    # 画面共通部品の設計内容JSONは、行を配列に戻し、決まった形式で保存する
    is_ui_component = isinstance(data, dict) and "overview" in data and "layout" in data
    if count and is_ui_component:
        save_content_json(path, _unwrap_rows(data))
    elif count:
        with path.open("w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(data, ensure_ascii=False, indent=args.indent) + "\n")
    print(f"changed を {count} 件、外しました: {path}")


if __name__ == "__main__":
    main()
