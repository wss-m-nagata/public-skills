"""進捗レポート（日次・期間）を作る。

Revision History:
    2026/12/05: issue #698 WSS 永田道拓 新規作成。
      - 2026/12/08 期間の進捗レポートの返信に付ける、保存したファイルへのリンクの形を表示するようにした。

日次（daily）:
    計画管理ブランチの紐づけ表・WBS のスナップショットと、GitHub の Issue・進捗ボードを読み、
    基準日の状態を、AI が読む JSON（reports/daily/YYYY-MM-DD.json）に書き出す。
    作成済みなら何もしない。保管日数を過ぎた日次レポートは消す。

期間（period）:
    期間の始めと終わりの日次レポートを比べ、人が読む進捗レポートの下書き（Markdown）と、
    「状況」を書く材料（JSON）を作る。まとめと「状況」の欄は【要記入】にして、Claude が埋める。

使い方:
    python progress_report.py daily --config config.json --data-dir <紐づけ表の置き場> --reports-dir <reports> [--date YYYY-MM-DD]
    python progress_report.py period --config config.json --reports-dir <reports> --out draft.md --facts facts.json [--from YYYY-MM-DD] [--to YYYY-MM-DD] [--today YYYY-MM-DD]
"""

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import alerts as al
import business_days as bd
import link_table as lt
from gh_client import Gh
from wbs_analyze import data_dir, read_snapshot

# 日本時間
JST = timezone(timedelta(hours=9))

# 日次レポートの保管日数の既定値（設定 reports.daily_retention_days）
REPORTS_DAILY_RETENTION_DAYS_DEFAULT = 31

# 日次レポートの形式の版
DAILY_FORMAT_VERSION = 1

# 担当者の返事として残す、本文の先頭の文字数
REPLY_TEXT_LENGTH = 200

# 下書きで、Claude が書く欄に入れる印
TO_FILL = "【要記入】"

# 状態：未着手
STATUS_TODO = "todo"
# 状態：作業中
STATUS_IN_PROGRESS = "in_progress"
# 状態：レビュー中
STATUS_IN_REVIEW = "in_review"
# 状態：完了
STATUS_DONE = "done"

# 進捗ボードの Status から、レポートの状態への対応
BOARD_STATUS = {
    al.STATUS_TODO: STATUS_TODO,
    al.STATUS_IN_PROGRESS: STATUS_IN_PROGRESS,
    al.STATUS_IN_REVIEW: STATUS_IN_REVIEW,
    al.STATUS_DONE: STATUS_DONE,
}

# レポートの状態の表示名
STATUS_LABELS = {
    STATUS_TODO: "未着手",
    STATUS_IN_PROGRESS: "作業中",
    STATUS_IN_REVIEW: "レビュー中",
    STATUS_DONE: "完了",
}

# 遅れ：終了遅れ（終了日を過ぎても、完了していない）
DELAY_END = "end"
# 遅れ：開始遅れ（開始日を過ぎても、着手していない）
DELAY_START = "start"

# 遅れの表示名
DELAY_LABELS = {DELAY_END: "終了遅れ", DELAY_START: "開始遅れ"}

# 日次レポートの作業の行にする、紐づけ表の種別
_TASK_KINDS = (lt.KIND_TASK, lt.KIND_ISSUE)

# 曜日の表示名（月曜が 0）
_WEEKDAYS = "月火水木金土日"

# 日次レポートの各項目の意味（JSON に一緒に書き、読む AI が迷わないようにする）
DAILY_DEFINITIONS = {
    "status": "進捗ボードの Status。todo=未着手、in_progress=作業中、in_review=レビュー中、done=完了（Issue を完了として閉じたものも done）。",
    "delay": "end=終了遅れ（終了日を過ぎても完了していない）、start=開始遅れ（開始日を過ぎても未着手）、null=遅れなし。",
    "delay_days": "遅れの営業日数。終了遅れは終了日の翌営業日から、開始遅れは開始日の翌営業日から、基準日までを数える。",
    "last_comment": "人が書いた最後のコメント（通知のコメントとボットの投稿は除く）。",
    "last_reply": f"GitHub 担当者が書いた最後のコメント。text は先頭 {REPLY_TEXT_LENGTH} 文字。",
}


# ---- 共通 ----


def _jst_date(iso_utc: str | None) -> str | None:
    """GitHub の日時（ISO 8601 の UTC）を、日本時間の日付（YYYY-MM-DD 形式）にする。"""
    if not iso_utc:
        return None
    moment = datetime.fromisoformat(iso_utc.replace("Z", "+00:00"))
    return moment.astimezone(JST).date().isoformat()


def business_days_after(since: str, until: date, holidays: set[date]) -> int:
    """since の翌日から until まで（until を含む）の営業日の数。

    Args:
        since: 起点の日付（YYYY-MM-DD 形式。この日は数えない）。
        until: 終わりの日付。
        holidays: 祝日の集合。

    Returns:
        営業日の数。since が until 以後なら 0。
    """
    day = date.fromisoformat(since) + timedelta(days=1)
    count = 0
    while day <= until:
        if bd.is_business_day(day, holidays):
            count += 1
        day += timedelta(days=1)
    return count


def report_status(board_status: str, issue: dict | None) -> str:
    """進捗ボードの Status と Issue の開閉から、レポートの状態を決める。

    Args:
        board_status: 進捗ボードの Status（未設定・ボードに無いときは空文字）。
        issue: Issue の情報（all_issues の要素）。Issue が無ければ None。

    Returns:
        レポートの状態（STATUS_...）。完了として閉じた Issue は、Status によらず完了。
    """
    if issue and issue["state"] == "CLOSED" and issue["stateReason"] == "COMPLETED":
        return STATUS_DONE
    return BOARD_STATUS.get(board_status, STATUS_TODO)


def delay_of(
    status: str, start: str, end: str, base: date, holidays: set[date]
) -> tuple[str | None, int]:
    """遅れの種類と営業日数を決める。

    完了していない作業で、終了日を過ぎていれば終了遅れ（着手していなくても終了遅れ）、
    そうでなく未着手で開始日を過ぎていれば開始遅れ。

    Args:
        status: レポートの状態。
        start: 開始日（YYYY-MM-DD 形式。無ければ空）。
        end: 終了日（YYYY-MM-DD 形式。無ければ空）。
        base: 基準日。
        holidays: 祝日の集合。

    Returns:
        遅れの種類（DELAY_... か None）と営業日数。
    """
    if status == STATUS_DONE:
        return None, 0
    base_text = base.isoformat()
    if end and end < base_text:
        return DELAY_END, business_days_after(end, base, holidays)
    if status == STATUS_TODO and start and start < base_text:
        return DELAY_START, business_days_after(start, base, holidays)
    return None, 0


def comment_summary(
    comments: list[dict], assignees: list[str]
) -> tuple[dict | None, dict | None]:
    """コメントから、人が書いた最後のコメントと、担当者の最後の返事を取り出す。

    Args:
        comments: Issue のコメント（投稿順。Gh.comment_log の戻り値）。
        assignees: 担当者のアカウント名。

    Returns:
        最後のコメント（date・author）と、担当者の最後の返事（date・text）。無ければ None。
    """
    human = [
        c
        for c in comments
        if al.ALERT_MARKER not in c["body"] and not c["is_bot"]
    ]
    last_comment = None
    if human:
        last = human[-1]
        last_comment = {"date": _jst_date(last["createdAt"]), "author": last["author"]}

    # 担当者の返事（改行はまとめて 1 行にする）
    replies = [c for c in human if c["author"] in assignees]
    last_reply = None
    if replies:
        reply = replies[-1]
        text = " ".join(reply["body"].split())
        last_reply = {
            "date": _jst_date(reply["createdAt"]),
            "text": text[:REPLY_TEXT_LENGTH],
        }
    return last_comment, last_reply


def _kept(issue: dict | None, oldest: str) -> bool:
    """日次レポートに載せる Issue か（開いている、または保管期間内に完了として閉じた）。"""
    if issue is None or issue["state"] == "OPEN":
        return True
    closed = _jst_date(issue["closedAt"])
    return (
        issue["stateReason"] == "COMPLETED" and closed is not None and closed >= oldest
    )


# ---- 日次 ----


def build_task(
    row: dict,
    snaps: dict[str, dict],
    cfg: dict,
    board_status: str,
    issue: dict | None,
    comments: list[dict],
    base: date,
    holidays: set[date],
) -> dict:
    """紐づけ表の作業の行 1 つを、日次レポートの作業の項目にする。

    Args:
        row: 紐づけ表の行（WBS キーを持つ作業の行）。
        snaps: WBS のスナップショット（WBS キーから行）。
        cfg: 設定。
        board_status: 進捗ボードの Status。
        issue: Issue の情報（all_issues の要素）。まだ起票していなければ None。
        comments: Issue のコメント。
        base: 基準日。
        holidays: 祝日の集合。

    Returns:
        日次レポートの作業の項目。
    """
    keys = lt.keys_of(row)
    snap = next((snaps[k] for k in keys if k in snaps), None)
    if snap is None:
        raise ValueError(f"WBS のスナップショットに行がありません: {row['row_id']}")
    start, end = lt.span(row, snaps)

    # 工程は、WBS の階層の値をそのまま使う（Issue の題名用の短い名前にはしない）
    levels = snap["levels"].split("｜") if snap["levels"] else []
    stage_level = cfg.get("issues", {}).get("stage_level")
    process = (
        levels[stage_level - 1] if stage_level and stage_level <= len(levels) else ""
    )

    status = report_status(board_status, issue)
    delay, delay_days = delay_of(status, start, end, base, holidays)
    assignees = [a for a in row["assignee"].split(";") if a]
    last_comment, last_reply = comment_summary(comments, assignees)
    return {
        "wbs_row": int(snap["row_no"]) if snap["row_no"] else None,
        "wbs_key": keys[0],
        "process": process,
        "feature": snap["feature"],
        "task": snap["item"],
        "project": row["project"],
        "wbs_owner": snap["owner"],
        "assignee": ";".join(assignees),
        "issue": int(row["issue_number"]) if row["issue_number"] else None,
        "start": start or None,
        "end": end or None,
        "wbs_status": snap["status"],
        "status": status,
        "plan_confirmed": al.FLAG_PLAN_CONFIRMED in lt.flags(row["state"]),
        "delay": delay,
        "delay_days": delay_days,
        "closed_date": _jst_date(issue["closedAt"]) if issue else None,
        "last_comment": last_comment,
        "last_reply": last_reply,
    }


def build_other(
    item: dict, issue: dict | None, comments: list[dict], project: str
) -> dict:
    """WBS と紐づかない Issue 1 つを、日次レポートの項目にする。

    Args:
        item: 進捗ボードの項目（project_items の要素）。
        issue: Issue の情報（all_issues の要素）。
        comments: Issue のコメント。
        project: 進捗ボードの名前。

    Returns:
        日次レポートの、WBS と紐づかない Issue の項目。
    """
    assignees = issue["assignees"] if issue else []
    last_comment, last_reply = comment_summary(comments, assignees)
    return {
        "issue": item["number"],
        "title": item["title"],
        "project": project,
        "assignee": ";".join(assignees),
        "status": report_status(item["status"], issue),
        "closed_date": _jst_date(issue["closedAt"]) if issue else None,
        "last_comment": last_comment,
        "last_reply": last_reply,
    }


def _daily(args: argparse.Namespace, cfg: dict) -> int:
    """日次レポートを作る（daily）。"""
    base = date.fromisoformat(args.date) if args.date else datetime.now(JST).date()
    data = data_dir(cfg, args.data_dir)
    daily_dir = args.reports_dir / "daily"
    out = daily_dir / f"{base.isoformat()}.json"

    # 営業日でない・作成済みなら、何もしない
    holidays = bd.load_holidays(data / "holidays.csv", base, save=False)
    if not bd.is_business_day(base, holidays):
        print(f"{base} は営業日ではないため、日次レポートを作りません。")
        return 0
    if out.exists():
        print(f"{out} は作成済みのため、作りません。")
        return 0

    retention = cfg.get("reports", {}).get(
        "daily_retention_days", REPORTS_DAILY_RETENTION_DAYS_DEFAULT
    )
    oldest = (base - timedelta(days=retention)).isoformat()

    # 入力を集める
    table = lt.read_table(data / "link_table.csv")
    snaps = read_snapshot(data / "wbs_snapshot.csv")
    gh = Gh(cfg["repository"], cfg["project_owner"])
    issues = {i["number"]: i for i in gh.all_issues()}
    items: dict[int, tuple[dict, str]] = {}
    for title in sorted(
        {r["project"] for r in table if r["project"] and r["issue_number"]}
    ):
        ref = gh.project(title, [], create=False)
        if ref is None:
            continue
        for item in gh.project_items(ref):
            if item["repository"] == cfg["repository"]:
                items[item["number"]] = (item, title)

    # 作業の行（対象外にした行と、保管期間より前に閉じた Issue は載せない）
    tasks = []
    for row in table:
        if (
            row["kind"] not in _TASK_KINDS
            or not row["wbs_key"]
            or lt.has_state(row, lt.INACTIVE_STATES)
        ):
            continue
        number = int(row["issue_number"]) if row["issue_number"] else None
        issue = issues.get(number) if number else None
        if not _kept(issue, oldest):
            continue
        board_status = items[number][0]["status"] if number in items else ""
        comments = gh.comment_log(number) if number else []
        tasks.append(
            build_task(row, snaps, cfg, board_status, issue, comments, base, holidays)
        )

    # WBS と紐づかない Issue（紐づけ表で、対話で足した子 Issue 以外の行にある Issue は除く）
    linked = {
        int(r["issue_number"])
        for r in table
        if r["issue_number"] and r["kind"] != lt.KIND_CHILD
    }
    others = []
    for number, (item, title) in sorted(items.items()):
        issue = issues.get(number)
        if number in linked or not _kept(issue, oldest):
            continue
        others.append(build_other(item, issue, gh.comment_log(number), title))

    # 書き出し
    report = {
        "format_version": DAILY_FORMAT_VERSION,
        "base_date": base.isoformat(),
        "generated_at": datetime.now(JST).isoformat(timespec="seconds"),
        "repository": cfg["repository"],
        "definitions": DAILY_DEFINITIONS,
        "wbs_tasks": tasks,
        "other_issues": others,
    }
    daily_dir.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        f"日次レポートを作りました: {out}（作業 {len(tasks)} 件、WBS と紐づかない Issue {len(others)} 件）"
    )

    # 保管日数を過ぎた日次レポートを消す
    for path in sorted(daily_dir.glob("*.json")):
        if path.stem < oldest:
            path.unlink()
            print(f"保管日数を過ぎたため、消しました: {path}")
    return 0


# ---- 期間 ----


def choose_period(
    daily_dates: list[str],
    weekly_names: list[str],
    today: date,
    start: str | None,
    end: str | None,
) -> tuple[str, str] | None:
    """期間（開始日・終了日）を決める。

    指定がなければ、前回の進捗レポートの終了日の翌日（前回が無ければ、いちばん古い日次レポートの日）から、
    今日以前でいちばん新しい日次レポートの日まで。

    Args:
        daily_dates: 日次レポートの日付（YYYY-MM-DD 形式）。
        weekly_names: 期間の進捗レポートのファイル名の本体（<開始日>_<終了日>）。
        today: 今日。
        start: 指定の開始日（無ければ None）。
        end: 指定の終了日（無ければ None）。

    Returns:
        開始日と終了日。期間に日次レポートが無ければ None。
    """
    dates = sorted(d for d in daily_dates if d <= today.isoformat())
    if start is None:
        ends = sorted(name.split("_")[1] for name in weekly_names)
        if ends:
            start = (date.fromisoformat(ends[-1]) + timedelta(days=1)).isoformat()
        elif dates:
            start = dates[0]
        else:
            return None
    if end is None:
        end = dates[-1] if dates else start
    if not any(start <= d <= end for d in dates):
        return None
    return start, end


def _md_date(iso: str | None) -> str:
    """日付を、表に書く短い形（M/D）にする。"""
    if not iso:
        return "－"
    day = date.fromisoformat(iso)
    return f"{day.month}/{day.day}"


def _span_text(task: dict) -> str:
    """予定（開始日〜終了日）の表示。"""
    return f"{_md_date(task['start'])}〜{_md_date(task['end'])}"


def _delay_text(task: dict) -> str:
    """遅れの表示（例：終了遅れ 2 日、なし）。"""
    if not task["delay"]:
        return "なし"
    return f"{DELAY_LABELS[task['delay']]} {task['delay_days']} 日"


def _issue_link(repo: str, number: int | None) -> str:
    """関連 Issue のリンク。Issue が無ければ「－」。"""
    if number is None:
        return "－"
    return f"[#{number}](https://github.com/{repo}/issues/{number})"


def _owner(task: dict) -> str:
    """表の担当の欄（WBS の担当。無ければ GitHub の担当）。"""
    return (
        task.get("wbs_owner") or task["assignee"].replace(";", "、") or "（未割り当て）"
    )


def _completed(task: dict, first: dict | None, start: str, end: str) -> bool:
    """期間中に完了した作業か。

    閉じた日があれば、それが期間内か。閉じた日が無く完了になっているものは、
    期間の始めの日次レポートで完了していなかったもの。
    """
    if task["status"] != STATUS_DONE:
        return False
    if task["closed_date"]:
        return start <= task["closed_date"] <= end
    return first is None or first["status"] != STATUS_DONE


def classify_period(first: dict, last: dict, start: str, end: str) -> dict:
    """期間の始めと終わりの日次レポートから、表に載せる作業を振り分ける。

    Args:
        first: 期間の始めの日次レポート。
        last: 期間の終わりの日次レポート。
        start: 期間の開始日。
        end: 期間の終了日。

    Returns:
        open（未完了の作業）、done（期間中に完了した作業）、others（動きのあった、WBS と紐づかない Issue。
        各要素は (始めの項目か None, 終わりの項目)）を持つ辞書。
    """
    first_tasks = {t["wbs_key"]: t for t in first["wbs_tasks"]}

    # 未完了：完了しておらず、開始日が期間の終わりまでに来ている（遅れの重い順）
    delay_order = {DELAY_END: 0, DELAY_START: 1, None: 2}
    open_tasks = [
        t
        for t in last["wbs_tasks"]
        if t["status"] != STATUS_DONE and t["start"] and t["start"] <= end
    ]
    open_tasks.sort(
        key=lambda t: (
            delay_order[t["delay"]],
            -t["delay_days"],
            _owner(t),
            t["wbs_row"] or 0,
        )
    )

    # 期間中に完了
    done = [
        t
        for t in last["wbs_tasks"]
        if _completed(t, first_tasks.get(t["wbs_key"]), start, end)
    ]
    done.sort(key=lambda t: (t["closed_date"] or "", _owner(t), t["wbs_row"] or 0))

    # 動きのあった、WBS と紐づかない Issue（状態の変化・期間中のコメント・新しく出てきた）
    first_others = {o["issue"]: o for o in first["other_issues"]}
    others = []
    for item in last["other_issues"]:
        before = first_others.get(item["issue"])
        commented = (
            item["last_comment"] and start <= item["last_comment"]["date"] <= end
        )
        if before is None or before["status"] != item["status"] or commented:
            others.append((before, item))
    return {"open": open_tasks, "done": done, "others": others}


def render_period(
    groups: dict, start: str, end: str, repo: str, generated: datetime
) -> str:
    """期間の進捗レポートの下書き（Markdown）を作る。

    Args:
        groups: classify_period の戻り値。
        start: 期間の開始日。
        end: 期間の終了日。
        repo: リポジトリ（owner/name）。
        generated: 作成日時。

    Returns:
        下書きの本文。まとめと「状況」の欄は【要記入】。
    """
    s_day, e_day = date.fromisoformat(start), date.fromisoformat(end)
    span = f"{_md_date(start)}〜{_md_date(end)}"
    lines = [
        f"# 進捗レポート（{start}〜{end}）",
        "",
        f"期間：{start}（{_WEEKDAYS[s_day.weekday()]}）〜{end}（{_WEEKDAYS[e_day.weekday()]}）  ",
        f"作成：{generated.strftime('%Y-%m-%d %H:%M')}",
        "",
        "## まとめ",
        "",
        f"- 計画：{TO_FILL}",
        f"- 問題の作業：{TO_FILL}",
        f"- 管理者が動くこと：{TO_FILL}",
        f"- 確認が要る作業：{TO_FILL}",
        f"- リスク：{TO_FILL}",
        "",
        "<details>",
        "<summary>？ まとめの書き方</summary>",
        "",
        "Claude が、下の表と担当者のコメントを読んで書きます。  ",
        "項目は、計画・問題の作業・管理者が動くこと・確認が要る作業・リスクの 5 つで、各 1 行です。  ",
        "当てはまるものがない項目は、「なし」と書きます。  ",
        "リスクには、今の遅れが、まだ始まっていない後の作業に及ぶおそれを書きます。  ",
        "作業どうしのつながりは WBS に書かれていないため、同じ機能の前後の工程から推し量っています。  ",
        "計画に響くかも、同じ機能の次の工程の開始日までに終わるかで判断しています。",
        "",
        "</details>",
        "",
        "## 担当者ごとの状況",
        "",
        f"| 担当 | {span} に完了 | {_md_date(end)} 時点で未完了 | うち遅れ | うち終了遅れ | うち開始遅れ |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    # 担当者ごとの件数（完了と未完了のどちらか一方にだけ数える）
    counts: dict[str, list[int]] = {}
    for task in groups["done"]:
        counts.setdefault(_owner(task), [0, 0, 0, 0, 0])[0] += 1
    for task in groups["open"]:
        c = counts.setdefault(_owner(task), [0, 0, 0, 0, 0])
        c[1] += 1
        if task["delay"]:
            c[2] += 1
            c[3 if task["delay"] == DELAY_END else 4] += 1
    total = [0, 0, 0, 0, 0]
    for owner in sorted(counts):
        lines.append(f"| {owner} | " + " | ".join(str(n) for n in counts[owner]) + " |")
        total = [a + b for a, b in zip(total, counts[owner])]
    lines.append("| 合計 | " + " | ".join(str(n) for n in total) + " |")
    lines += [
        "",
        "<details>",
        "<summary>？ 数え方</summary>",
        "",
        "1 つの作業は、「完了」と「未完了」のどちらか一方にだけ数えます。  ",
        "未完了の作業と遅れの決め方は、次の表の説明を見てください。",
        "",
        "</details>",
        "",
        f"## {_md_date(end)} 時点で未完了の作業",
        "",
        "| 担当 | WBS 行 | 工程 | 機能 | 作業 | 予定 | 遅れ | 状態 | 状況 | 関連 Issue |",
        "|---|---:|---|---|---|---|---|---|---|---|",
    ]
    for t in groups["open"]:
        lines.append(
            f"| {_owner(t)} | {t['wbs_row'] or '－'} | {t['process']} | {t['feature']} | {t['task']} "
            f"| {_span_text(t)} | {_delay_text(t)} | {STATUS_LABELS[t['status']]} | {TO_FILL} "
            f"| {_issue_link(repo, t['issue'])} |"
        )
    if not groups["open"]:
        lines.append("| なし | | | | | | | | | |")
    lines += [
        "",
        "<details>",
        "<summary>？ 載せている作業と、遅れの決め方</summary>",
        "",
        "完了していない作業のうち、次のどちらかに当たるものを載せています。  ",
        "開始日がまだ来ていない作業は載せません。",
        "",
        "- 予定の期間内にある（開始日から終了日までの間）",
        "- 終了日を過ぎている",
        "",
        "遅れは、次の 2 種類です。  ",
        "日数は営業日で数えます。",
        "",
        "- 開始遅れ：開始日を過ぎても、着手していない（開始日の翌営業日から数える）",
        "- 終了遅れ：終了日を過ぎても、完了していない（着手していない場合も、こちらにする）",
        "",
        "遅れているものを上に並べています。  ",
        "状況は、Claude が担当者のコメントを読んで書いています。",
        "",
        "</details>",
        "",
        f"## {span} に完了した作業",
        "",
        "| 担当 | WBS 行 | 工程 | 機能 | 作業 | 予定 | 完了日 | 状況 | 関連 Issue |",
        "|---|---:|---|---|---|---|---|---|---|",
    ]
    for t in groups["done"]:
        lines.append(
            f"| {_owner(t)} | {t['wbs_row'] or '－'} | {t['process']} | {t['feature']} | {t['task']} "
            f"| {_span_text(t)} | {_md_date(t['closed_date'])} | {TO_FILL} | {_issue_link(repo, t['issue'])} |"
        )
    if not groups["done"]:
        lines.append("| なし | | | | | | | | |")
    lines += [
        "",
        f"## {span} に動きがあった、WBS と紐づかない Issue",
        "",
        "| 担当 | Issue | 状態 | 状況 |",
        "|---|---|---|---|",
    ]
    for before, item in groups["others"]:
        after = STATUS_LABELS[item["status"]]
        state = (
            after
            if before is None or before["status"] == item["status"]
            else (f"{STATUS_LABELS[before['status']]} → {after}")
        )
        owner = item["assignee"].replace(";", "、") or "（未割り当て）"
        lines.append(
            f"| {owner} | {item['title']}（{_issue_link(repo, item['issue'])}） | {state} | {TO_FILL} |"
        )
    if not groups["others"]:
        lines.append("| なし | | | |")
    lines += [
        "",
        "<details>",
        "<summary>？ この表について</summary>",
        "",
        "進捗ボードに載っていて、WBS の作業と紐づいていない Issue です。  ",
        "WBS に予定がないので、遅れは判定していません。  ",
        "状態は、期間の始め → 終わりです。",
        "",
        "</details>",
        "",
    ]
    return "\n".join(lines)


def collect_facts(groups: dict, dailies: list[dict]) -> dict:
    """「状況」を書く材料として、表の各行の、期間中の担当者の返事を集める。

    Args:
        groups: classify_period の戻り値。
        dailies: 期間中の日次レポート（日付順）。

    Returns:
        Issue 番号（文字列）から、表の情報と返事の一覧（日付・本文。重複は除く）への対応。
    """
    replies: dict[int, list[dict]] = {}
    for daily in dailies:
        for entry in daily["wbs_tasks"] + daily["other_issues"]:
            reply = entry["last_reply"]
            if entry["issue"] is None or reply is None:
                continue
            found = replies.setdefault(entry["issue"], [])
            if reply not in found:
                found.append(reply)

    facts = {}
    rows = [("未完了", t) for t in groups["open"]] + [
        ("完了", t) for t in groups["done"]
    ]
    rows += [("WBS と紐づかない", item) for _, item in groups["others"]]
    for table, entry in rows:
        if entry["issue"] is None:
            continue
        facts[str(entry["issue"])] = {
            "table": table,
            "name": entry.get("task") or entry.get("title"),
            "status": entry["status"],
            "delay": entry.get("delay"),
            "delay_days": entry.get("delay_days", 0),
            "plan_confirmed": entry.get("plan_confirmed"),
            "last_comment": entry["last_comment"],
            "replies": replies.get(entry["issue"], []),
        }
    return facts


def _period(args: argparse.Namespace, cfg: dict) -> int:
    """期間の進捗レポートの下書きと材料を作る（period）。"""
    today = date.fromisoformat(args.today) if args.today else datetime.now(JST).date()
    daily_dir = args.reports_dir / "daily"
    weekly_dir = args.reports_dir / "weekly"
    daily_dates = [p.stem for p in daily_dir.glob("*.json")]
    weekly_names = [p.stem for p in weekly_dir.glob("*_*.md")]

    # 期間を決める
    period = choose_period(daily_dates, weekly_names, today, args.start, args.end)
    if period is None:
        print("前回の進捗レポートのあとの日次レポートがないため、作れません。")
        return 2
    start, end = period
    inside = sorted(d for d in daily_dates if start <= d <= end)
    dailies = [
        json.loads((daily_dir / f"{d}.json").read_text(encoding="utf-8"))
        for d in inside
    ]

    # 振り分けて書き出す
    groups = classify_period(dailies[0], dailies[-1], start, end)
    draft = render_period(groups, start, end, cfg["repository"], datetime.now(JST))
    args.out.write_text(draft, encoding="utf-8", newline="\n")
    args.facts.write_text(
        json.dumps(collect_facts(groups, dailies), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"期間：{start}〜{end}（日次レポート {len(inside)} 日分）")
    print(f"保存先のファイル名：{start}_{end}.md")
    # 返信に付ける詳細へのリンク（<コミット> は push したコミットに置き換える）
    print(
        f"詳細のリンク：https://github.com/{cfg['repository']}/blob/<コミット>/reports/weekly/{start}_{end}.md"
    )
    print(f"下書き：{args.out}")
    print(f"材料：{args.facts}")
    return 0


def main() -> int:
    """コマンドラインから実行する。"""
    parser = argparse.ArgumentParser(description="進捗レポート（日次・期間）を作る")
    parser.add_argument(
        "--config", type=Path, required=True, help="設定ファイル（config.json）"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_daily = sub.add_parser("daily", help="日次レポートを作る")
    p_daily.add_argument(
        "--data-dir",
        type=Path,
        help="紐づけ表・スナップショットの置き場（省略時は設定の paths.data_dir）",
    )
    p_daily.add_argument(
        "--reports-dir", type=Path, required=True, help="レポートの置き場（reports）"
    )
    p_daily.add_argument(
        "--date", help="基準日（YYYY-MM-DD 形式。省略時は日本時間の今日）"
    )

    p_period = sub.add_parser("period", help="期間の進捗レポートの下書きを作る")
    p_period.add_argument(
        "--reports-dir", type=Path, required=True, help="レポートの置き場（reports）"
    )
    p_period.add_argument(
        "--out", type=Path, required=True, help="下書きの書き出し先（Markdown）"
    )
    p_period.add_argument(
        "--facts", type=Path, required=True, help="材料の書き出し先（JSON）"
    )
    p_period.add_argument("--from", dest="start", help="開始日（YYYY-MM-DD 形式）")
    p_period.add_argument("--to", dest="end", help="終了日（YYYY-MM-DD 形式）")
    p_period.add_argument(
        "--today", help="今日の日付（YYYY-MM-DD 形式。省略時は日本時間の今日）"
    )

    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    if args.command == "daily":
        return _daily(args, cfg)
    return _period(args, cfg)


if __name__ == "__main__":
    sys.exit(main())
