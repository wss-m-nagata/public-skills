"""継続監視の通知（計画の確認・状態の警告・次の作業の案内・開始が近い・期限切れ・本日終了予定）の判定。

Revision History:
    2026/12/04: issue #697 WSS 永田道拓 新規作成。継続監視の通知を出す対象の判定を足した。
      - 通知のコメントに見えない印を入れ、Claude のワークフローが反応しないようにした。
      - 状態の警告を、初回のあとも、次回確認日（通知のたびに 3 営業日後へ延びる）が来るたびに出すようにした。

このモジュールは、紐づけ表・WBS のスナップショット・Project の Status から、
「どの Issue に、どの通知を出すか」だけを決める（書き込み・投稿はしない）。
投稿と、紐づけ表への記録は、sync.py の Runner が行う。
"""

from dataclasses import dataclass, field
from datetime import date

import business_days as bd
import link_table as lt

# 通知の種類：計画の確認（計画が未確定の Issue に、いつ確定するかを聞く）
ALERT_CONFIRM_PLAN = "confirm_plan"
# 通知の種類：状態の警告（計画が未確定なのに、作業が始まっている）
ALERT_WARN_STATE = "warn_state"
# 通知の種類：次の作業の案内（担当者の作業が完了したあと、次の作業を知らせる）
ALERT_NEXT_TASK = "next_task"
# 通知の種類：開始が近い（未着手のまま、開始日が近づいた）
ALERT_START_NEAR = "start_near"
# 通知の種類：期限切れ（終了日を過ぎても、完了していない）
ALERT_OVERDUE = "overdue"
# 通知の種類：本日終了予定（終了日が今日で、完了していない）
ALERT_END_TODAY = "end_today"

# 同じ Issue に複数の通知が当てはまるときの優先順（先のものを出す）
ALERT_PRIORITY = [
    ALERT_WARN_STATE,
    ALERT_OVERDUE,
    ALERT_END_TODAY,
    ALERT_NEXT_TASK,
    ALERT_START_NEAR,
    ALERT_CONFIRM_PLAN,
]

# Project の Status：着手前（Status が未設定の項目も、着手前として扱う）
STATUS_TODO = "Todo"
# Project の Status：作業中
STATUS_IN_PROGRESS = "In Progress"
# Project の Status：レビュー依頼後、承認まで
STATUS_IN_REVIEW = "In Review"
# Project の Status：人が完了を判断したあと
STATUS_DONE = "Done"

# 紐づけ表の state の印：計画が確定している
FLAG_PLAN_CONFIRMED = "plan_confirmed"
# 紐づけ表の state の印：閉じられたあと、次の作業の案内がまだ済んでいない
FLAG_FOLLOWUP_PENDING = "followup_pending"
# 紐づけ表の state の印：状態の警告を出した
FLAG_WARNED = "warned_in_progress"
# 紐づけ表の state の印の前半：開始が近いを出した（後ろに開始日を付ける）
FLAG_START_NOTIFIED = "start_notified:"
# 紐づけ表の state の印の前半：本日終了予定を出した（後ろに終了日を付ける）
FLAG_END_NOTIFIED = "end_today_notified:"

# 通知のコメントの本文に入れる、見えない印（Claude のワークフローは、この印のあるコメントでは動かない）
ALERT_MARKER = "<!-- wbs-alert -->"

# 通知の対象になる行の種別（親 Issue は対象にしない）
_TARGET_KINDS = (lt.KIND_TASK, lt.KIND_ISSUE, lt.KIND_CHILD)


@dataclass
class Alert:
    """出す通知 1 件。"""

    # 通知の種類（ALERT_...）
    kind: str
    # 通知を出す Issue の、紐づけ表の行
    row: dict
    # 通知を出す Issue の計画が確定済みか
    confirmed: bool
    # 開始日（YYYY-MM-DD 形式。無ければ空）
    start: str = ""
    # 終了日（YYYY-MM-DD 形式。無ければ空）
    end: str = ""
    # 次の作業の案内のとき、完了した作業の行
    done_row: dict | None = None


@dataclass
class AlertPlan:
    """通知の判定の結果。"""

    # 出す通知（優先順、同じ優先順では紐づけ表の順）。1 つの Issue に 1 件まで。
    alerts: list[Alert] = field(default_factory=list)
    # 次の作業の案内を出さずに終える、完了した作業の行（followup_pending を外す）
    finished_followups: list[dict] = field(default_factory=list)


def _status_of(row: dict, statuses: dict[int, str]) -> str:
    """行の Issue の Project の Status。未設定は Todo として扱う。"""
    return statuses.get(int(row["issue_number"])) or STATUS_TODO


def _is_target(row: dict) -> bool:
    """通知の対象の行か（Issue があり、閉じていない・対象外でもない作業の行）。"""
    return (
        row["kind"] in _TARGET_KINDS
        and bool(row["issue_number"])
        and not lt.has_state(row, lt.NO_UPDATE_STATES)
    )


def _accounts(row: dict) -> set[str]:
    """行の担当者のアカウントの集合。"""
    return {a for a in row["assignee"].split(";") if a}


def _find_next_task(
    done_row: dict, table: list[dict], snaps: dict[str, dict]
) -> dict | None:
    """完了した作業の、次の作業（同じ担当者の、開始日が次に近い開いている作業）を探す。

    Args:
        done_row: 完了した作業の行。
        table: 紐づけ表。
        snaps: WBS のスナップショット。

    Returns:
        次の作業の行。見つからなければ None。
    """
    done_start, _ = lt.span(done_row, snaps)
    done_accounts = _accounts(done_row)
    if not done_start or not done_accounts:
        return None

    # 開始日が完了した作業より後の、同じ担当者の作業を、開始日の近い順（同日は表の順）に並べる
    candidates = []
    for row in table:
        if (
            row is done_row
            or not _is_target(row)
            or not (_accounts(row) & done_accounts)
        ):
            continue
        start, _ = lt.span(row, snaps)
        if start and start > done_start:
            candidates.append((start, row))
    if not candidates:
        return None
    return min(candidates, key=lambda c: c[0])[1]


def build_alerts(
    table: list[dict],
    snaps: dict[str, dict],
    statuses: dict[int, str],
    today: date,
    holidays: set[date],
    start_notice_days: int,
) -> AlertPlan:
    """今日出す通知を決める。

    今日が営業日でなければ、何も出さない（次の作業の案内の待ちは、そのまま残る）。
    同じ Issue に複数の通知が当てはまるときは、優先順（ALERT_PRIORITY）の先のもの 1 件だけを出す。

    Args:
        table: 紐づけ表。
        snaps: WBS のスナップショット（WBS キーから行）。
        statuses: Project の Status（Issue 番号から Status）。
        today: 今日の日付（日本時間）。
        holidays: 祝日の集合。
        start_notice_days: 開始日の何営業日前から、開始が近いを出すか。

    Returns:
        通知の判定の結果。
    """
    plan = AlertPlan()
    if not bd.is_business_day(today, holidays):
        return plan

    today_text = today.isoformat()
    near_limit = bd.add_business_days(today, start_notice_days, holidays).isoformat()

    # 行ごとの通知の候補を集める（行 → 通知の一覧）
    found: dict[str, list[Alert]] = {}

    def _add(alert: Alert) -> None:
        """候補を追加する。"""
        found.setdefault(alert.row["row_id"], []).append(alert)

    for row in table:
        # 完了した作業の、次の作業の案内
        if lt.has_state(row, {FLAG_FOLLOWUP_PENDING}):
            next_row = _find_next_task(row, table, snaps)
            if next_row is not None and _status_of(next_row, statuses) == STATUS_TODO:
                start, end = lt.span(next_row, snaps)
                _add(
                    Alert(
                        ALERT_NEXT_TASK,
                        next_row,
                        FLAG_PLAN_CONFIRMED in lt.flags(next_row["state"]),
                        start,
                        end,
                        done_row=row,
                    )
                )
            else:
                plan.finished_followups.append(row)
            continue

        if not _is_target(row):
            continue
        status = _status_of(row, statuses)
        flags = lt.flags(row["state"])
        confirmed = FLAG_PLAN_CONFIRMED in flags
        start, end = lt.span(row, snaps)
        make = lambda kind: Alert(kind, row, confirmed, start, end)  # noqa: E731

        # 状態の警告（計画が未確定なのに、作業が始まっている）。初回は即時、以降は次回確認日が来たら出す
        if not confirmed and status in (STATUS_IN_PROGRESS, STATUS_IN_REVIEW):
            due = not row["next_check_date"] or row["next_check_date"] <= today_text
            if FLAG_WARNED not in flags or due:
                _add(make(ALERT_WARN_STATE))

        # 期限切れ・本日終了予定
        if status != STATUS_DONE and end:
            if end < today_text and row["last_notified_date"] != today_text:
                _add(make(ALERT_OVERDUE))
            if end == today_text and f"{FLAG_END_NOTIFIED}{end}" not in flags:
                _add(make(ALERT_END_TODAY))

        # 開始が近い
        if (
            status == STATUS_TODO
            and start
            and start <= near_limit
            and f"{FLAG_START_NOTIFIED}{start}" not in flags
        ):
            _add(make(ALERT_START_NEAR))

        # 計画の確認
        if (
            not confirmed
            and status == STATUS_TODO
            and (not row["next_check_date"] or row["next_check_date"] <= today_text)
        ):
            _add(make(ALERT_CONFIRM_PLAN))

    # 1 つの Issue に 1 件（優先順の先のもの）にして、優先順・表の順に並べる
    order = {row["row_id"]: i for i, row in enumerate(table)}
    chosen = []
    for alerts in found.values():
        alerts.sort(key=lambda a: ALERT_PRIORITY.index(a.kind))
        chosen.append(alerts[0])
        # 優先順で負けた、次の作業の案内は、案内せずに終える
        plan.finished_followups.extend(
            a.done_row for a in alerts[1:] if a.kind == ALERT_NEXT_TASK
        )
    chosen.sort(key=lambda a: (ALERT_PRIORITY.index(a.kind), order[a.row["row_id"]]))
    plan.alerts = chosen
    return plan
