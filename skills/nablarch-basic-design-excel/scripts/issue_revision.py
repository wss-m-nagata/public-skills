"""対応開始前の版を基準に、設計書の改版を検証する。"""
import re
from pathlib import Path

from openpyxl import load_workbook


def check_revision(revision, version, source, output, history=None):
    """確定版の上書きと同一対応内の二重改版を防ぐ。"""
    if revision is None:
        return
    if not isinstance(revision, dict) or not str(revision.get("task") or "").strip():
        raise ValueError("revision.task に対応を識別する番号または目的が必要です。")
    base = revision.get("base_version")
    match = re.fullmatch(r"第(\d+)\.(\d+)版", base or "")
    if not match or not source:
        raise ValueError("revision.base_version と対応開始前の確定版Excelを指定してください。")
    if Path(source).resolve() == Path(output).resolve():
        raise ValueError("比較元の確定版と出力先を分けてください。")
    book = load_workbook(source, read_only=True)
    try:
        if book["表紙"]["J19"].value != base:
            raise ValueError("比較元の表紙が revision.base_version と一致しません。")
    finally:
        book.close()
    expected = f"第{match[1]}.{int(match[2]) + 1}版"
    if version != expected:
        raise ValueError(f"{revision['task']} の改版は {base} から {expected} の1回です。")
    if history is not None:
        versions = [row["version"] for row in history]
        while versions and versions[-1] == expected:
            versions.pop()
        if not versions or versions[-1] != base or history[-1]["version"] != expected:
            raise ValueError("履歴の前版・最新版を確認してください。同じ版の行は連続させます。")

