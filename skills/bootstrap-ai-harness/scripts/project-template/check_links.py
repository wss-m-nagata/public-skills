"""対象プロジェクトの、Markdownの相対リンクが、実在するファイルを指すか検査する。

http(s)、mailto、ページ内リンク（#...）は検査しない。コードブロックとインラインコードの中は読まない。
壊れたリンクがあれば終了コード1。
使い方: python check_links.py <対象プロジェクト>
"""

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote

from _common import iter_files, setup_stdout

_LINK = re.compile(r"(?<!!)\[[^\]\n]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)|!\[[^\]\n]*\]\(([^)\s]+)\)")
_SKIP = ("http://", "https://", "mailto:", "#")


def _strip_code(text: str) -> str:
    """コードブロックとインラインコードを、同じ行数の空行・空文字に置き換える。"""
    text = re.sub(r"```.*?```", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)


def main() -> None:
    """引数を読み、壊れたリンクを一覧にする。"""
    setup_stdout()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", type=Path, help="対象プロジェクトのルート")
    args = parser.parse_args()

    broken = 0
    for path, rel in iter_files(args.target, {".md"}):
        text = _strip_code(path.read_text(encoding="utf-8"))
        for n, line in enumerate(text.splitlines(), start=1):
            for m in _LINK.finditer(line):
                link = m.group(1) or m.group(2)
                if link.startswith(_SKIP):
                    continue
                dest = (path.parent / unquote(link.split("#", 1)[0])).resolve()
                if not dest.exists():
                    broken += 1
                    print(f"{rel}:{n}: {link}")
    print(f"壊れたリンク: {broken} 件")
    sys.exit(1 if broken else 0)


if __name__ == "__main__":
    main()
