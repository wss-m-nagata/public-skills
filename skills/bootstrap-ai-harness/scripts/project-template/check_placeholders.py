"""対象プロジェクトに、置き換え忘れの表記が残っていないかを検査する。

検出するもの:
  {{...}}（未置換の記入箇所）、<YYYY/MM/DD>、<会社の略称><氏名>、
  <!-- 条件: ... --> と <!-- /条件 -->（条件ブロックの目印の消し忘れ）
コードブロックの中の例も検出する。意図して残すものは、利用者に確認する。
あれば終了コード1。
使い方: python check_placeholders.py <対象プロジェクト>
"""

import argparse
import re
import sys
from pathlib import Path

from _common import iter_files, setup_stdout

_PATTERN = re.compile(r"\{\{[^{}\n]*\}\}|<YYYY/MM/DD>|<会社の略称><氏名>|<!--\s*/?条件[^>]*-->")


def main() -> None:
    """引数を読み、未置換の表記を一覧にする。"""
    setup_stdout()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", type=Path, help="対象プロジェクトのルート")
    args = parser.parse_args()

    found = 0
    for path, rel in iter_files(args.target):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            for m in _PATTERN.finditer(line):
                found += 1
                print(f"{rel}:{n}: {m.group(0)}")
    print(f"未置換の表記: {found} 件")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
