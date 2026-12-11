# -*- coding: utf-8 -*-
"""
定義JSONから、赤字の印（"changed"）をすべて外す。

【背景】定義JSONの changed は、その版で変えた行・セルを赤字にする印である。
前の版の印を残したまま組み立てると、前の版の変更まで赤字になる。
そのため、版を上げるときは、内容を直す前に、このスクリプトで印を外し、今回変えたところにだけ付け直す。

処理内容:
    - JSONのすべての階層をたどり、キーが "changed" のものを消す。
    - 消した件数を表示する。印が無ければ、ファイルを書き換えない。
    - 書き出しは、元のインデント（--indent。既定は1）、UTF-8、改行LFで行う。

使い方:
    python clear_changed_flags.py <定義json> [--indent 1]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from xlsx_common import ensure_utf8_stdio  # noqa: E402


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
    if count:
        with path.open("w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(data, ensure_ascii=False, indent=args.indent) + "\n")
    print(f"changed を {count} 件、外しました: {path}")


if __name__ == "__main__":
    main()
