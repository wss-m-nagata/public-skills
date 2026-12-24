# 修正履歴
# <YYYY/MM/DD>: <会社の略称><氏名>: 新規作成。テストレポートの索引を生成する。
"""テストのレポートを、1つの index.html にまとめる。

指定した日（既定は今日）の、次のレポートを探し、リンクを並べた index.html を evidence/ の下に作る。

- 単体テスト：tests/output/report/unit/<実行日>/index.html と、同じフォルダの <名前>.html（仕様書ごとのレポート）
- APIのテスト（Playwright）：evidence/<試験ファイル名>/<実行日>/index.html

リンクは相対パスで書く（フォルダごと移しても開ける）。
APIのテストのレポート（monocart）は、ファイルを直接開いて表示されないことがある。
そのときの開き方を、ページの末尾に書く。

使い方（サービスのフォルダで実行する）：
    uv run --locked python tests/make_report_index.py                          # 今日の分
    uv run --locked python tests/make_report_index.py --date 20260101          # 日付を指定
    uv run --locked python tests/make_report_index.py --api-only "CT1001_" "CT1002_"   # 試験ファイル名の先頭で絞る
"""

import argparse
import html
import os
import sys
import urllib.parse
from datetime import date
from pathlib import Path

# サービスのフォルダ（このファイルは tests/ の直下にある）
SERVICE_DIR = Path(__file__).resolve().parent.parent
# APIのテストの証跡の置き場所。索引もここに作る
EVIDENCE_DIR = SERVICE_DIR / "evidence"
# 単体テストのレポートの置き場所
UNIT_REPORT_DIR = SERVICE_DIR / "tests" / "output" / "report" / "unit"

# Windowsのコンソールの文字コードによる文字化けを避ける
if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")


def _link(label: str, path: Path) -> str:
    """相対パスのリンクの行を作る。

    Args:
        label: 表示する文字。
        path: リンク先のファイル。

    Returns:
        str: li 要素。
    """
    # 索引（evidence/index.html）から見た相対パスにする。単体テストのレポートは evidence/ の外にあるため、../ を含む
    href = urllib.parse.quote(Path(os.path.relpath(path, EVIDENCE_DIR)).as_posix())
    return f'<li><a href="{href}">{html.escape(label)}</a></li>'


def main() -> int:
    """レポートを探して index.html を作る。

    Returns:
        int: 終了コード。レポートが1つも無いときは1。
    """
    parser = argparse.ArgumentParser(description="テストのレポートを1つの index.html にまとめる")
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y%m%d"),
        help="日付（YYYYMMDD。既定は今日）",
    )
    parser.add_argument("--title", default="テストレポート", help="ページの題名")
    parser.add_argument(
        "--api-only",
        nargs="*",
        default=None,
        help="APIのテストは、この文字で始まる試験ファイル名だけにする",
    )
    args = parser.parse_args()
    stamp = args.date

    # 単体テスト（索引と、仕様書ごとのレポート）
    unit_lines = []
    unit_dir = UNIT_REPORT_DIR / stamp
    if (unit_dir / "index.html").exists():
        unit_lines.append(_link("単体テスト：全体の結果と、仕様書ごとのレポートへのリンク", unit_dir / "index.html"))
    for report in sorted(unit_dir.glob("*.html")) if unit_dir.exists() else []:
        if report.name != "index.html":
            unit_lines.append(_link(f"単体テスト：{report.stem}", report))

    # APIのテスト（Playwright）
    api_lines = []
    for folder in sorted(EVIDENCE_DIR.iterdir()) if EVIDENCE_DIR.exists() else []:
        report = folder / stamp / "index.html"
        if not folder.is_dir() or not report.exists():
            continue
        if args.api_only is not None and not any(folder.name.startswith(prefix) for prefix in args.api_only):
            continue
        api_lines.append(_link(f"APIのテスト：{folder.name}", report))

    if not unit_lines and not api_lines:
        print(f"{stamp} のレポートが見つかりません（{EVIDENCE_DIR}、{UNIT_REPORT_DIR}）", file=sys.stderr)
        return 1

    sections = []
    if unit_lines:
        sections.append("<h2>単体テスト（pytest）</h2>\n<ul>\n" + "\n".join(unit_lines) + "\n</ul>")
    if api_lines:
        sections.append("<h2>APIのテスト（Playwright）</h2>\n<ul>\n" + "\n".join(api_lines) + "\n</ul>")

    title = html.escape(f"{args.title}（{stamp}）")
    page = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><title>{title}</title>
<style>body{{font-family:sans-serif;margin:2em;line-height:1.8}}</style></head>
<body>
<h1>{title}</h1>
{chr(10).join(sections)}
<p>APIのテストのレポートが表示されないときは、サービスのフォルダで <code>pnpm exec monocart show-report &lt;index.html のパス&gt;</code> を実行して開く。</p>
</body></html>
"""
    output = EVIDENCE_DIR / "index.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, encoding="utf-8", newline="\n")
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
