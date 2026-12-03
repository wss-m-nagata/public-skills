"""対象プロジェクトの、日付と担当者の記入用の表記を置き換える。

置き換える表記は、次のとおり。
  {{作成日}}、<YYYY/MM/DD>  → --date（既定: 今日。YYYY/MM/DD）
  <会社の略称><氏名>        → --author（入力シートの「レビュー・コミットする人」。AIは推測しない）
  --set "{{名前}}=値"       → 指定した表記（何度でも指定できる）

既定は確認だけで、--apply を付けたときに書き換える。
使い方:
  python fill_placeholders.py <対象プロジェクト> --author "<会社の略称><氏名>" [--date 2026/12/03] [--apply]
"""

import argparse
import sys
from datetime import date
from pathlib import Path

from _common import iter_files, setup_stdout

_DATE_KEYS = ("{{作成日}}", "<YYYY/MM/DD>")
_AUTHOR_KEY = "<会社の略称><氏名>"


def main() -> None:
    """引数を読み、対象の表記を置き換える（または、置き換える予定を出す）。"""
    setup_stdout()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", type=Path, help="対象プロジェクトのルート")
    parser.add_argument("--author", required=True, help="改版履歴の担当者（会社の略称＋氏名）")
    parser.add_argument("--date", default=date.today().strftime("%Y/%m/%d"), help="日付（既定: 今日）")
    parser.add_argument("--set", action="append", default=[], metavar="表記=値", help="追加で置き換える表記")
    parser.add_argument("--apply", action="store_true", help="書き換える（省略時は確認だけ）")
    args = parser.parse_args()

    pairs = [(k, args.date) for k in _DATE_KEYS] + [(_AUTHOR_KEY, args.author)]
    for item in args.set:
        key, sep, value = item.partition("=")
        if not sep or not key:
            sys.exit(f"--set は「表記=値」の形で指定してください: {item}")
        pairs.append((key, value))

    changed = 0
    for path, rel in iter_files(args.target):
        raw = path.read_bytes().decode("utf-8")
        text = raw
        for key, value in pairs:
            text = text.replace(key, value)
        if text == raw:
            continue
        changed += 1
        print(f"  [{'書き換えた' if args.apply else '書き換える予定'}] {rel}")
        if args.apply:
            path.write_bytes(text.encode("utf-8"))
    if not args.apply:
        print("確認だけです。反映するときは --apply を付けて、もう一度実行してください。")
    print(f"対象のファイル: {changed} 件")


if __name__ == "__main__":
    main()
