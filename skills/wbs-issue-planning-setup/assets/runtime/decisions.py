"""人の判断（確認用 Issue への回答）の記録と、同じ確認の重複投稿の防止。

決定の記録（decisions.csv）は、紐づけのルールとして、次回の同期から使う。
確認の記録（confirm_log.csv）は、同じ確認を、同期のたびに投稿しないために使う。
どちらも、紐づけ表と同じ置き場（専用のブランチ）に置く。
"""

import csv
import datetime
from pathlib import Path

# 決定の列
DECISION_FIELDS = ["wbs_key", "action", "value", "reason", "decided_at"]

# 決定：対象外にする
ACTION_EXCLUDE = "exclude"
# 決定：設定の対象外の条件に当たっても、対象にする
ACTION_INCLUDE = "include"
# 決定：Project を指定する
ACTION_PROJECT = "project"
# 決定の種類
ACTIONS = (ACTION_EXCLUDE, ACTION_INCLUDE, ACTION_PROJECT)

# 確認の記録の列
CONFIRM_FIELDS = ["token", "text", "reported_at"]


def _read(path: Path, fields: list[str]) -> list[dict]:
    """CSV を読む。無ければ空。足りない列は空にする。"""
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for name in fields:
            row.setdefault(name, "")
    return rows


def _write(path: Path, fields: list[str], rows: list[dict]) -> None:
    """CSV を UTF-8（BOM なし）・LF で、一時ファイルから置き換えて書く。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=fields, lineterminator="\n", extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def read_decisions(path: Path) -> dict[str, dict]:
    """決定の記録を、WBS キーごとに読む。"""
    return {r["wbs_key"]: r for r in _read(path, DECISION_FIELDS)}


def add_decision(path: Path, key: str, action: str, value: str, reason: str) -> None:
    """決定を記録する（同じ WBS キーの前の決定は置き換える）。"""
    if action not in ACTIONS:
        raise ValueError(f"決定の種類は {', '.join(ACTIONS)} のどれかです: {action}")
    if action == ACTION_PROJECT and not value:
        raise ValueError("Project を指定する決定には、Project 名が要ります")
    rows = [r for r in _read(path, DECISION_FIELDS) if r["wbs_key"] != key]
    rows.append(
        {
            "wbs_key": key,
            "action": action,
            "value": value,
            "reason": reason,
            "decided_at": datetime.date.today().isoformat(),
        }
    )
    _write(path, DECISION_FIELDS, rows)


def apply_decisions(
    judged: list, decisions: dict[str, dict], project_prefix: str
) -> None:
    """決定を、判定済みの行に反映する（設定の条件より、人の決定を優先する）。"""
    for item in judged:
        decision = decisions.get(item.row.key)
        if decision is None:
            continue
        if decision["action"] == ACTION_EXCLUDE:
            item.target = False
            item.reasons.append(f"決定により対象外（{decision['reason']}）")
        elif decision["action"] == ACTION_INCLUDE:
            item.target = True
            item.reasons = []
        if decision["action"] in (ACTION_INCLUDE, ACTION_PROJECT) and decision["value"]:
            item.project = project_prefix + decision["value"]


def read_confirm_log(path: Path) -> list[dict]:
    """確認の記録（投稿済みの確認）を読む。"""
    return _read(path, CONFIRM_FIELDS)


def write_confirm_log(path: Path, rows: list[dict]) -> None:
    """確認の記録を書く。"""
    _write(path, CONFIRM_FIELDS, rows)


def log_reported(
    rows: list[dict], tokens_and_texts: list[tuple[str, str]]
) -> list[dict]:
    """投稿した確認を、確認の記録に足す。"""
    today = datetime.date.today().isoformat()
    known = {r["token"] for r in rows}
    return rows + [
        {"token": token, "text": text, "reported_at": today}
        for token, text in tokens_and_texts
        if token not in known
    ]
