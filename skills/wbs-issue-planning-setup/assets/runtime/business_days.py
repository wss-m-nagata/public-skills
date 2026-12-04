"""営業日（土日と祝日を除く日）の計算と、祝日の CSV の取得・保存。

Revision History:
    2026/12/04: issue #697 WSS 永田道拓 新規作成。継続監視の通知で使う営業日の計算を足した。

祝日は、内閣府の「国民の祝日」CSV から取る。
CSV は、保存した日から一定の日数が過ぎたら取り直す（Actions は毎回新しい環境で動くため、
保存先は、紐づけ表と同じ専用のブランチのデータ置き場にする）。
"""

import csv
import os
import tempfile
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

# 内閣府の「国民の祝日」CSV（文字コードは cp932、1 行目は見出し、2 行目から「YYYY/M/D,名称」）
HOLIDAY_CSV_URL = "https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv"

# 保存した祝日を取り直すまでの日数の既定
HOLIDAY_REFRESH_DAYS_DEFAULT = 30

# 保存ファイルの 1 行目の印（取得した日を書く）
_FETCHED_PREFIX = "# fetched: "


def _fetch_holiday_csv() -> str:
    """内閣府の祝日 CSV を取得し、文字列で返す。"""
    with urllib.request.urlopen(HOLIDAY_CSV_URL, timeout=30) as response:
        return response.read().decode("cp932")


def _parse_holiday_csv(text: str) -> list[tuple[date, str]]:
    """内閣府の CSV の本文を、（日付, 名称）の一覧にする。

    Args:
        text: CSV の本文（1 行目は見出し）。

    Returns:
        日付の昇順の一覧。
    """
    rows = list(csv.reader(text.splitlines()))
    # 見出しの確認（形式が変わったら、気づけるようにする）
    if not rows or rows[0][0] != "国民の祝日・休日月日":
        raise ValueError(
            "祝日 CSV の見出しが想定と違います（形式が変わった可能性があります）"
        )
    result = []
    for row in rows[1:]:
        if not row:
            continue
        result.append((datetime.strptime(row[0], "%Y/%m/%d").date(), row[1]))
    return sorted(result)


def _read_saved(path: Path) -> tuple[date, set[date]] | None:
    """保存した祝日を読む。無ければ None。

    Returns:
        （取得した日, 祝日の集合）。
    """
    if not path.exists():
        return None
    fetched = None
    holidays: set[date] = set()
    with path.open(encoding="utf-8", newline="") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith(_FETCHED_PREFIX):
                fetched = date.fromisoformat(line[len(_FETCHED_PREFIX) :])
            elif line and not line.startswith("#") and line != "date,name":
                holidays.add(date.fromisoformat(line.split(",", 1)[0]))
    if fetched is None:
        raise ValueError(f"{path} に、取得した日の記録がありません")
    return fetched, holidays


def _write_saved(path: Path, fetched: date, rows: list[tuple[date, str]]) -> None:
    """祝日を UTF-8（BOM なし）・LF で保存する（1 行目に取得した日を書く）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False
        ) as f:
            temp_path = Path(f.name)
            f.write(f"{_FETCHED_PREFIX}{fetched.isoformat()}\n")
            f.write("date,name\n")
            for day, name in rows:
                f.write(f"{day.isoformat()},{name}\n")
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def load_holidays(
    path: Path,
    today: date,
    refresh_days: int = HOLIDAY_REFRESH_DAYS_DEFAULT,
    fetch=_fetch_holiday_csv,
    save: bool = True,
) -> set[date]:
    """保存した祝日を返す。無い・古い・今年をカバーしていないときは、取り直して保存する。

    取得に失敗したときは、保存したものを使う。保存したものも無ければ、例外にする。

    Args:
        path: 祝日の保存先（holidays.csv）。
        today: 今日の日付。
        refresh_days: 取り直すまでの日数。
        fetch: CSV の本文を返す関数（試験で差し替える）。
        save: 取得したものを保存するか（dry-run では保存しない）。

    Returns:
        祝日の集合。
    """
    saved = _read_saved(path)

    # 取り直すか判定
    stale = (
        saved is None
        or (today - saved[0]).days > refresh_days
        or max(saved[1], default=date.min).year < today.year
    )
    if not stale:
        return saved[1]

    # 取得して保存（失敗したら、保存したものを使う）
    try:
        rows = _parse_holiday_csv(fetch())
    except Exception as e:
        if saved is None:
            raise RuntimeError(f"祝日 CSV を取得できず、保存したものもありません: {e}")
        print(f"祝日 CSV を取得できなかったため、保存したものを使います: {e}")
        return saved[1]
    if save:
        _write_saved(path, today, rows)
    return {day for day, _ in rows}


def is_business_day(day: date, holidays: set[date]) -> bool:
    """営業日（土日と祝日以外）か。"""
    return day.weekday() < 5 and day not in holidays


def add_business_days(day: date, count: int, holidays: set[date]) -> date:
    """count 営業日あとの日付を返す（day 自身は数えない）。

    Args:
        day: 起点の日付。
        count: 進める営業日の数（1 以上）。
        holidays: 祝日の集合。

    Returns:
        count 営業日あとの日付。
    """
    if count < 1:
        raise ValueError("営業日の数は 1 以上で指定してください")
    current = day
    remaining = count
    while remaining > 0:
        current += timedelta(days=1)
        if is_business_day(current, holidays):
            remaining -= 1
    return current
