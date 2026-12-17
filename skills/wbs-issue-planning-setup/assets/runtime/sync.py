"""WBS と紐づけ表を比べ、Issue と Project に反映する（WBS 同期）。


処理の分け方:
    新規      : 対象になった WBS 行の Issue を起票し、親に付け、Project に追加し、日付を設定する。
    予定変更  : Project の開始日・終了日を更新し、Issue の期間が変わったら、変更前後の表を付けて担当者に知らせる（作業計画の確定は外さない）。
    担当変更  : 未アサイン→個人は担当者に設定して本人へメンション。個人→別の個人は、今の担当者へ一度だけ催促する。
    確認      : 行の消失・対象外への変化・名称変更の可能性は、確認用 Issue にまとめて投稿する（自動クローズはしない）。
    通知      : 継続監視の 6 種類の通知を、決めた条件で出す（判定は alerts.py）。1 回に出す数には上限がある。

1回の起票数には上限がある。待ち処理は入れず、レート制限に当たったら、その時点で打ち切って保存する。
Issue ごとに済んだ手順を紐づけ表に残すので、次回の実行で続きから進む。

使い方:
    python sync.py --config config.json [--fetch] [--xlsx wbs.xlsx] [--dry-run] [--max-items 20]
"""

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import alerts as al
import business_days as bd
import decisions as dc
import link_table as lt
from gh_client import Gh, RateLimited
from wbs_analyze import (
    KEY_SEPARATOR,
    REASON_ISSUE_NUMBER,
    SNAPSHOT_FIELDS,
    analyze,
    data_dir,
    read_snapshot,
    snapshot_record,
    write_csv,
    work_dir,
    write_outputs,
)

# 手順の済み印
STEP_CREATED = "created"
STEP_PARENTED = "parented"
STEP_PROJECTED = "projected"
STEP_DATED = "dated"
STEP_NOTIFIED = "notified"

# 既定の通知の文面
DEFAULT_TEMPLATES = {
    "assigned": (
        "@{account} WBS から起票した、この Issue の担当になりました。\n"
        "作業計画を具体化します。\n"
        "WBS で分かっていること（担当・日付・備考）は、本文の表にあります。\n"
        "次の点を、このコメントへの返信で教えてください（決まっているものだけで構いません）。\n"
        "\n"
        "- 作業内容と範囲\n"
        "- 必要な工程\n"
        "- 作業の見込み日\n"
        "- レビューの有無と時期\n"
        "- 完了条件\n"
        "- 子 Issue への分割の要否\n"
        "\n"
        "AI に頼むときは、コメントに `＠claude`（投稿済みのこの文では、起動しないよう全角の ＠ にしています。実際は半角の @ で書く）と、スキル名 `wbs-issue-planning` を書いてください。\n"
        "確実に動かすためです。\n"
        "例：`＠claude wbs-issue-planning スキルを使って、作業計画を具体化してください`\n"
        "\n"
        "`wbs-issue-planning` で頼めること：\n"
        "\n"
        "- 作業計画の具体化\n"
        "- 子 Issue への分割\n"
        "- 設計課題から仕様課題への格上げ\n"
        "- 別の Issue への統合・申し送り、合わせて対応\n"
        "- 対象外への変更、親の付け替え、WBS との紐づけの変更\n"
        "\n"
        "WBS と無関係な Issue を新しく立てるときは、`/create-github-issue` を使ってください。\n"
    ),
    "content_changed": (
        "{mention} WBS の内容が変わりました。\n"
        "\n"
        "| 項目 | 変更前 | 変更後 |\n"
        "| --- | --- | --- |\n"
        "{diff}"
        "\n"
        "この Issue の本文にある WBS の表は、変更前の値のままです。\n"
        "作業計画（作業内容・範囲・完了条件）は、まだ見直していません。\n"
        "{project_note}{unconfirmed}次のどれにしますか。\n"
        "\n"
        "1. WBS に合わせて、計画を見直す\n"
        "2. 今の計画のままにする（WBS の変更が、この作業に影響しない場合）\n"
        "3. その他（コメントで指示）\n"
        "\n"
        "返信の例：`＠claude wbs-issue-planning スキルを使って、1 で進めてください`\n"
        "（この文の ＠ は、Claude が起動しないよう全角にしています。実際に頼むときは、半角の @ で書いてください）\n"
    ),
    "schedule_changed": (
        "{mention} WBS の予定が変わりました。\n"
        "\n"
        "| 項目 | 変更前 | 変更後 |\n"
        "| --- | --- | --- |\n"
        "{diff}"
        "\n"
        "Project の開始日・終了日は、変更後の日付に合わせました。\n"
        "作業計画の確定は、そのままです。\n"
        "作業の見込みに影響がある場合は、見直してください。\n"
        "\n"
        "見直しを頼む例：`＠claude wbs-issue-planning スキルを使って、作業見込みを見直してください`\n"
        "（この文の ＠ は、Claude が起動しないよう全角にしています。実際に頼むときは、半角の @ で書いてください）\n"
    ),
    "unconfirmed_note": "作業計画の確定を外しました。見直しが済むまで、着手の案内は止まります。"
    + "\n\n",
    "project_changed_note": (
        "WBS 上の Project が「{old}」から「{new}」に変わりました。Issue の Project は移していません。\n"
        "移すときは、機能の親 Issue（#{parent}）で、次のように依頼してください（起動しないよう全角の ＠ にしています。実際は半角の @ で書く）。\n"
        "例：`＠claude wbs-issue-planning スキルを使って、この Issue を子ごと Project「{new}」に移してください。理由：〇〇`\n"
        "\n"
    ),
    "reminder": (
        "@{current} WBS で、この Issue の担当が「{new_owner}」（{new_account}）に変わりました。\n"
        "Issue の担当者の変更をお願いします。\n"
    ),
    "confirm_header": (
        "{mentions} WBS と Issue の紐づけで、人の確認が必要なものがあります。\n"
        "それぞれ、このコメントへの返信で、要否を指示してください。\n"
        "AI に頼むときは、コメントに `＠claude`（投稿済みのこの文では、起動しないよう全角の ＠ にしています。実際は半角の @ で書く）と、スキル名 `wbs-issue-planning` を書いてください。\n"
        "例：`＠claude wbs-issue-planning スキルを使って、「○○」を対象外にしてください`\n"
        "例：`＠claude wbs-issue-planning スキルを使って、「○○」を Project ○○ で起票してください`\n"
        "例：`＠claude wbs-issue-planning スキルを使って、「○○」を #123 に紐づけてください`\n"
        "決定は、紐づけのルールとして記録され、次回の同期から反映されます。\n"
        "WBS の行が消えても、Issue は自動ではクローズしません。\n"
    ),
    # 継続監視の通知：1 行目に【通知名】とタイトル、太字で頼みたいこと、状況、（計画に関するものは）最後に計画の説明
    "plan_note": (
        "作業計画とは、作業内容と範囲、必要な工程、作業の見込み日、レビューの時期、完了条件のことです。\n"
        "担当者と AI で内容を決め、合意したら「確定」します（ラベル `plan:confirmed` が付きます）。\n"
        "確定した作業が、着手してよい作業として扱われます。\n"
    ),
    "alert_confirm_plan": (
        "{mention} 【計画の確認】{title}\n"
        "**いつまでに、計画を具体化して確定できますか。日付だけ返事をください。**\n"
        "この作業の計画が、まだ確定していません。\n"
        "返事の日付までは、確認しません。\n"
        "返事がなければ、{days} 営業日ごとに確認します。\n"
        "\n"
        "{plan_note}"
    ),
    "alert_warn_state": (
        "{mention} 【状態の警告】{title}\n"
        "**作業計画を具体化して、確定してください。**\n"
        "この Issue は In Progress ですが、作業計画が確定していません（ラベル `plan:confirmed` がありません）。\n"
        "Status と計画の状態が合っていません。\n"
        "\n"
        "{plan_note}"
    ),
    "alert_next_task": (
        "{mention} 【次の作業】{title}\n"
        "**開始日（{start}）になったら、着手をお願いします。**\n"
        "#{done_number}（{done_title}）が完了しました。\n"
        "次の作業は、この Issue です。\n"
    ),
    "alert_next_task_unconfirmed": (
        "{mention} 【次の作業】{title}\n"
        "**開始日（{start}）までに、計画の具体化と確定をお願いします。**\n"
        "#{done_number}（{done_title}）が完了しました。\n"
        "次の作業は、この Issue です。\n"
        "この作業の計画は、まだ確定していません。\n"
        "\n"
        "{plan_note}"
    ),
    "alert_start_near": (
        "{mention} 【開始が近い】{title}\n"
        "**開始日（{start}）が近づいています。着手をお願いします。**\n"
        "まだ着手されていません（Status：Todo）。\n"
    ),
    "alert_start_near_unconfirmed": (
        "{mention} 【開始が近い】{title}\n"
        "**開始日（{start}）が近づいています。先に、計画の具体化と確定をお願いします。**\n"
        "まだ着手されていません（Status：Todo）。\n"
        "この作業の計画は、まだ確定していません。\n"
        "\n"
        "{plan_note}"
    ),
    "alert_overdue": (
        "{mention} 【期限切れ】{title}\n"
        "**終了日（{end}）を過ぎています。優先して対応するか、予定の見直し（リスケ）を検討してください。**\n"
        "急ぎの対応が必要です。\n"
        "完了するまで、この通知は毎営業日に出ます。\n"
    ),
    "alert_end_today": (
        "{mention} 【本日終了予定】{title}\n"
        "**今日が終了予定日です。完了できない場合は、予定の見直し（リスケ）を検討してください。**\n"
        "終了日：{end}\n"
    ),
    # 投稿のあとに、編集で追記する例文（編集では、Claude のワークフローが起動しない）
    "appendix_header": "AI に頼むときは、コメントに `@claude` と、スキル名を書いてください。\n",
    "appendix_confirm_plan": (
        "返事の日付を記録する例：`@claude wbs-issue-planning スキルを使って、次の確認日を {example_date} にしてください`\n"
        "先に計画を具体化する例：`@claude wbs-issue-planning スキルを使って、作業計画を具体化してください`\n"
    ),
    "appendix_plan": "例：`@claude wbs-issue-planning スキルを使って、作業計画を具体化してください`\n",
    "appendix_reschedule": "作業見込みを見直す例：`@claude wbs-issue-planning スキルを使って、作業見込みを見直してください`\n",
}

# 内容の変更として、担当者に知らせる WBS の項目（スナップショットの列名と、表示名）
CONTENT_FIELDS = {"levels": "階層", "item": "項目", "remark": "備考"}

# 移した・統合した WBS 行の変更として、関連先に知らせる項目（スナップショットの列名と、表示名）。行番号など、内容でない列は含めない。
NOTICE_FIELDS = {
    "levels": "階層",
    "item": "項目",
    "remark": "備考",
    "status": "ステータス",
    "start": "開始",
    "end": "終了",
    "review": "レビュー",
    "owner": "担当",
    "target": "対象",
}

# 変更点の表の見出し（Markdown）
DIFF_TABLE_HEAD = "| 項目 | 変更前 | 変更後 |\n| --- | --- | --- |\n"

# 既定の確認用 Issue のタイトル
DEFAULT_CONFIRM_TITLE = "WBS 紐づけの確認"

# 計画の確認を、聞き直すまでの営業日数の既定
NOTIFY_RECHECK_DAYS_DEFAULT = 3
# 開始が近いを、開始日の何営業日前から出すかの既定
NOTIFY_START_NOTICE_DAYS_DEFAULT = 2
# 1 回の同期で出す通知の上限の既定
RUN_MAX_ALERTS_DEFAULT = 20

# 通知の種類の表示名（dry-run の表示に使う）
ALERT_LABELS = {
    al.ALERT_CONFIRM_PLAN: "計画の確認",
    al.ALERT_WARN_STATE: "状態の警告",
    al.ALERT_NEXT_TASK: "次の作業",
    al.ALERT_START_NEAR: "開始が近い",
    al.ALERT_OVERDUE: "期限切れ",
    al.ALERT_END_TODAY: "本日終了予定",
}


class BudgetReached(Exception):
    """1回の起票数の上限に達した。"""


@dataclass
class SyncPlan:
    """比較の結果（反映する内容）。"""

    # 新規に起票する WBS 行（スナップショットの行）
    new: list[dict] = field(default_factory=list)
    # 起票済みで、手順が残っている紐づけ表の行
    resume: list[dict] = field(default_factory=list)
    # 予定変更（紐づけ表の行, 新しいスナップショットの行）
    schedule: list[tuple[dict, dict]] = field(default_factory=list)
    # 担当変更（紐づけ表の行, 前回の行, 新しい行）
    assign: list[tuple[dict, dict, dict]] = field(default_factory=list)
    # 催促済みで、担当者が変わったか確かめる紐づけ表の行
    reminded: list[dict] = field(default_factory=list)
    # 確認が必要なもの（紐づけ表の行または None, 印, 文面）
    confirm: list[tuple[dict | None, str, str]] = field(default_factory=list)
    # 関連先や申し送り先へ知らせる WBS の変更
    notices: list[tuple[int, str]] = field(default_factory=list)
    # 内容の変更（紐づけ表の行, 前回の行, 新しい行）
    content: list[tuple[dict, dict, dict]] = field(default_factory=list)
    # 担当者に知らせる予定変更（紐づけ表の行, 変更前の期間, 変更後の期間）
    schedule_notices: list[tuple[dict, tuple[str, str], tuple[str, str]]] = field(
        default_factory=list
    )
    # 変更なしの件数
    unchanged: int = 0


def _find_held(judged: list) -> tuple[list[str], list[tuple[None, str, str]]]:
    """紐づけを決められない WBS キーと、確認用 Issue への投稿の内容を返す。

    決められないもの：WBS キーが重複している行、対象なのに Project が決まらない行。
    """
    rows_by_key: dict[str, list] = {}
    for item in judged:
        rows_by_key.setdefault(item.row.key, []).append(item)
    held: list[str] = []
    items: list[tuple[None, str, str]] = []
    for key, rows in rows_by_key.items():
        if len(rows) > 1 and any(r.target for r in rows):
            numbers = "・".join(str(r.row.row_no) for r in rows)
            held.append(key)
            items.append(
                (
                    None,
                    f"held:{key}:duplicate",
                    f"WBS キー `{key}` が重複しています（行 {numbers}）。どちらも起票を保留しました。WBS を直すか、対象外にしてください。",
                )
            )
        elif rows[0].target and not rows[0].project:
            held.append(key)
            items.append(
                (
                    None,
                    f"held:{key}:project",
                    f"`{key}`（行 {rows[0].row.row_no}）の Project を決められません。起票を保留しました。Project を指定するか、対象外にしてください。",
                )
            )
    return held, items


def _changed_fields(
    before: dict, after: dict, fields: dict[str, str]
) -> list[tuple[str, str, str]]:
    """前回と今回のスナップショットの行を比べ、変わった項目（表示名, 変更前, 変更後）を返す。

    値は文字列にそろえて比べる（保存した CSV から読んだ値は、すべて文字列のため）。

    Args:
        before: 前回のスナップショットの行。
        after: 今回のスナップショットの行。
        fields: 比べる項目（スナップショットの列名から、表示名）。
    """
    changes = []
    for name, label in fields.items():
        old = "" if before.get(name) is None else str(before[name])
        new = "" if after.get(name) is None else str(after[name])
        if old != new:
            changes.append((label, old, new))
    return changes


def _diff_table(changes: list[tuple[str, str, str]]) -> str:
    """変わった項目の一覧を、Markdown の表の本体（見出しなし）にする。"""

    def _cell(value: str) -> str:
        """表のセルに入れる値（改行は <br/>、縦線は退避）。"""
        return (value or "（空欄）").replace("|", "／").replace(chr(10), "<br/>")

    return "".join(
        f"| {label} | {_cell(old)} | {_cell(new)} |" + chr(10)
        for label, old, new in changes
    )


def _upper(snap: dict) -> tuple:
    """名称変更の判定に使う、項目より上の階層と担当。"""
    return (snap["levels"], snap["owner"])


def apply_number_feedback(
    table: list[dict],
    prev: dict[str, dict],
    new_all: dict[str, dict],
    numeric: dict | None,
) -> list[tuple[str, str, str]]:
    """起票した Issue の番号を WBS に書き戻した行を、その Issue に紐づけ直す。

    番号の階層が空欄のキーで起票した Issue について、その階層に Issue 番号を入れたキーが
    今回の WBS にあれば、紐づけ表のキーを替える。前回のスナップショットも新しいキーに移し、
    番号を書いたことを内容の変更として扱わないようにする。

    Args:
        table: 紐づけ表（キーを書き換える）。
        prev: 前回のスナップショット（新しいキーの前回値を足す）。
        new_all: 今回の WBS の全行。
        numeric: Issue 番号の階層の設定（targets.exclude_numeric_level）。

    Returns:
        紐づけ直した (Issue 番号, 前のキー, 新しいキー) の一覧。
    """
    if not numeric:
        return []
    index = numeric["level"] - 1
    linked = lt.key_index(table)
    relinked: list[tuple[str, str, str]] = []
    for row in table:
        # 単独のキーで起票済み、かつ今回の WBS に無い行だけ
        keys = lt.keys_of(row)
        if (
            len(keys) != 1
            or not row["issue_number"]
            or keys[0] in new_all
            or lt.has_state(row, lt.INACTIVE_STATES)
        ):
            continue
        old_key = keys[0]
        parts = old_key.split(KEY_SEPARATOR)
        if (
            index >= len(parts) - 1
            or parts[0] not in numeric["under"]
            or parts[index] != ""
        ):
            continue

        # 番号の階層に Issue 番号を入れたキー
        parts[index] = row["issue_number"]
        new_key = KEY_SEPARATOR.join(parts)
        if new_key not in new_all or new_key in linked:
            continue
        lt.set_keys(row, [new_key])
        linked[new_key] = row
        if old_key in prev:
            prev[new_key] = {
                **prev[old_key],
                "wbs_key": new_key,
                "levels": new_all[new_key]["levels"],
            }
        relinked.append((row["issue_number"], old_key, new_key))
    return relinked


def apply_number_links(
    table: list[dict],
    prev: dict[str, dict],
    new_all: dict[str, dict],
    numeric: dict | None,
) -> list[tuple[dict, str]]:
    """既存の Issue の番号を書いた WBS の行を、その Issue の WBS キーに足す。

    番号の階層に、紐づけ表にある Issue の番号が入っていて、まだどの Issue にも紐づいていない行が対象。
    足した行の日付が、Issue の期間に反映されるよう、前回のスナップショットの日付は空にしておく。

    Args:
        table: 紐づけ表（キーを足す）。
        prev: 前回のスナップショット（足したキーの前回値を置く）。
        new_all: 今回の WBS の全行。
        numeric: Issue 番号の階層の設定（targets.exclude_numeric_level）。

    Returns:
        キーを足した (紐づけ表の行, 足したキー) の一覧。
    """
    if not numeric:
        return []
    index = numeric["level"] - 1
    linked = lt.key_index(table)
    by_number = {
        row["issue_number"]: row
        for row in table
        if row["issue_number"]
        and row["kind"] not in lt.PARENT_KINDS
        and not lt.has_state(row, lt.INACTIVE_STATES)
    }
    added: list[tuple[dict, str]] = []
    for key in new_all:
        # 番号の階層に、紐づけ表にある Issue の番号が入った、未紐づけの行
        parts = key.split(KEY_SEPARATOR)
        if (
            key in linked
            or index >= len(parts) - 1
            or parts[0] not in numeric["under"]
            or parts[index] not in by_number
        ):
            continue
        row = by_number[parts[index]]
        lt.set_keys(row, lt.keys_of(row) + [key])
        linked[key] = row
        prev[key] = {**prev.get(key, new_all[key]), "start": "", "end": ""}
        added.append((row, key))
    return added


def _is_own_number(link: dict | None, snap: dict) -> bool:
    """紐づいた Issue の番号を書き戻しただけで対象外になった行か。"""
    return (
        link is not None
        and bool(link["issue_number"])
        and snap["exclude_reasons"] == REASON_ISSUE_NUMBER
        and link["issue_number"] in snap["levels"].split(KEY_SEPARATOR)
    )


def build_plan(
    table: list[dict],
    prev: dict[str, dict],
    new_all: dict[str, dict],
    held: frozenset[str] | set[str] = frozenset(),
) -> SyncPlan:
    """前回のスナップショット・今回の WBS・紐づけ表を比べて、反映する内容を決める。

    Args:
        held: 紐づけを決められず、確認に回した WBS キー。起票も更新もしない。
    """
    result = SyncPlan()
    by_key = lt.key_index(table)

    # 消えた行（起票済みで、今回の WBS に無い）
    missing = [
        r
        for r in table
        if len(lt.keys_of(r)) == 1
        and r["issue_number"]
        and r["wbs_key"] not in new_all
        and not lt.has_state(r, lt.INACTIVE_STATES)
    ]
    missing_upper = {
        _upper(prev[r["wbs_key"]]): r for r in missing if r["wbs_key"] in prev
    }
    for row in missing:
        if "confirm:missing" not in lt.flags(row["state"]):
            result.confirm.append(
                (
                    row,
                    "confirm:missing",
                    f"#{row['issue_number']} の WBS 行が見つかりません（削除、または名称の変更）。キー: `{row['wbs_key']}`",
                )
            )

    for row in table:
        keys = lt.keys_of(row)
        if len(keys) > 1:
            for key in keys:
                if key not in new_all and key in prev:
                    result.confirm.append(
                        (
                            None,
                            f"merged_missing:{key}",
                            f"#{row['issue_number']} に統合された WBS 行が見つかりません。キー: `{key}`",
                        )
                    )
        if row.get("moved_to") and row.get("moved_keys"):
            for key in row["moved_keys"].split(lt.KEY_JOIN):
                changes = (
                    _changed_fields(prev[key], new_all[key], NOTICE_FIELDS)
                    if key in prev and key in new_all
                    else []
                )
                if changes:
                    result.notices.append(
                        (
                            int(row["moved_to"]),
                            f"#{row['issue_number']} から統合した WBS 行 `{key}` に変更があります。\n\n"
                            f"{DIFF_TABLE_HEAD}{_diff_table(changes)}\n内容を確認してください。",
                        )
                    )

    for key, snap in new_all.items():
        link = by_key.get(key)

        # 紐づけを決められない行は、確認の結果が出るまで、何もしない
        if key in held:
            continue

        # 対象外などにした Issue は再起票・自動更新しない。
        if link is not None and lt.has_state(link, lt.NO_UPDATE_STATES):
            before = prev.get(key)
            changes = (
                _changed_fields(before, snap, NOTICE_FIELDS)
                if before is not None and link.get("moved_to")
                else []
            )
            if changes:
                result.notices.append(
                    (
                        int(link["moved_to"]),
                        f"#{link['issue_number']} から移した WBS 行 `{key}` に変更があります。\n\n"
                        f"{DIFF_TABLE_HEAD}{_diff_table(changes)}\n内容を確認してください。",
                    )
                )
            continue

        # 起票済みの行が対象外になった（Issue 番号を書き戻しただけの行は、対象のまま扱う）
        if snap["target"] != "1" and not _is_own_number(link, snap):
            if (
                link
                and link["issue_number"]
                and "confirm:excluded" not in lt.flags(link["state"])
            ):
                result.confirm.append(
                    (
                        link,
                        "confirm:excluded",
                        f"#{link['issue_number']} の WBS 行が対象外になりました（{snap['exclude_reasons']}）。",
                    )
                )
            continue

        # 未起票（名称変更の可能性があるものは起票しない）
        if link is None or not link["issue_number"]:
            old = missing_upper.get(_upper(snap))
            if old is not None:
                if "confirm:missing" not in lt.flags(old["state"]):
                    result.confirm.append(
                        (
                            None,
                            f"rename:{key}",
                            f"`{key}` は、#{old['issue_number']} の名称変更の可能性があるため、起票を保留しました。",
                        )
                    )
                continue
            result.new.append(snap)
            continue

        # 起票済みで手順が残っている
        steps = lt.flags(link["steps"])
        if not {STEP_CREATED, STEP_PARENTED, STEP_PROJECTED} <= steps or (
            link["kind"] in (lt.KIND_TASK, lt.KIND_ISSUE) and STEP_DATED not in steps
        ):
            result.resume.append(link)

        # 催促済みの確認
        if any(f.startswith("reminded:") for f in lt.flags(link["state"])):
            result.reminded.append(link)

        # 前回との比較
        before = prev.get(key)
        if before is None:
            result.unchanged += 1
            continue
        changed = False
        if any(before[name] != snap[name] for name in CONTENT_FIELDS):
            result.content.append((link, before, snap))
            changed = True
        if (before["start"], before["end"]) != (snap["start"], snap["end"]):
            if all(linked_key in new_all for linked_key in lt.keys_of(link)):
                start, end = lt.span(link, new_all)
                if not any(existing is link for existing, _ in result.schedule):
                    result.schedule.append((link, {**snap, "start": start, "end": end}))
                    # 担当者への通知（Issue 全体の期間が変わったときだけ）
                    before_span = lt.span(link, prev)
                    if before_span != (start, end):
                        result.schedule_notices.append(
                            (link, before_span, (start, end))
                        )
            changed = True
        if before["account"] != snap["account"] or before["owner"] != snap["owner"]:
            if len(lt.keys_of(link)) > 1:
                result.confirm.append(
                    (
                        None,
                        f"merged_owner:{link['issue_number']}",
                        f"#{link['issue_number']} に統合された WBS 行の担当が変更されました。担当を確認してください。",
                    )
                )
            else:
                result.assign.append((link, before, snap))
            changed = True
        if changed:
            for related in lt.flags(link.get("related", "")):
                result.notices.append(
                    (
                        int(related),
                        f"関連する #{link['issue_number']} の WBS 上の予定または担当が変更されました。",
                    )
                )
        if not changed:
            result.unchanged += 1
    return result


class Runner:
    """反映の実行（起票数の上限と、手順の済み印の管理）。"""

    def __init__(
        self,
        gh: Gh,
        cfg: dict,
        table: list[dict],
        table_path: Path,
        snaps: dict[str, dict],
        max_items: int,
        today: date,
        holidays: set[date],
        recheck_days: int,
    ):
        """初期化する。

        Args:
            today: 今日の日付（日本時間）。
            holidays: 祝日の集合（営業日の計算に使う）。
            recheck_days: 計画の確認を聞き直すまでの営業日数。
        """
        self.today = today
        self.holidays = holidays
        self.recheck_days = recheck_days
        self.gh = gh
        self.cfg = cfg
        self.table = table
        self.table_path = table_path
        self.snaps = snaps
        self.by_id = {r["row_id"]: r for r in table}
        self.budget = max_items
        self.created = 0
        self.templates = {
            **DEFAULT_TEMPLATES,
            **cfg.get("notify", {}).get("templates", {}),
        }
        fields = cfg.get("project_fields", {})
        self.start_field = fields.get("start", "開始日")
        self.end_field = fields.get("end", "終了日")

    def save(self) -> None:
        """紐づけ表を保存する（1件の操作ごとに呼ぶ）。"""
        lt.write_table(self.table_path, self.table)

    def _project(self, row: dict):
        """行の Project を取得する（無ければ作る）。"""
        return self.gh.project(
            row["project"],
            [self.start_field, self.end_field],
            create=True,
            link_repository=bool(self.cfg.get("projects", {}).get("link_repository")),
        )

    def ensure_issue(self, row: dict) -> None:
        """行の Issue を、起票・親付け・Project 追加・日付・通知まで済ませる。"""
        # 親を先に済ませる
        parent = self.by_id.get(row["parent_row_id"]) if row["parent_row_id"] else None
        if parent is not None:
            if lt.has_state(
                parent,
                {"unavailable", "drop_pending", "merge_pending", "handoff_pending"},
            ):
                raise RuntimeError(
                    f"親 Issue #{parent['issue_number']} は取得不能または構成変更中のため、子を同期できません"
                )
            self.ensure_issue(parent)
        snap = self.snaps.get(row["wbs_key"]) if row["wbs_key"] else None
        steps = lt.flags(row["steps"])

        # 起票
        if not row["issue_number"]:
            if self.created >= self.budget:
                raise BudgetReached()
            body = (
                lt.child_body(snap, self.cfg) if snap else lt.parent_body(row, self.cfg)
            )
            row["issue_number"] = str(
                self.gh.create_issue(row["title"], body, row["assignee"], lt.WBS_LABEL)
            )
            self.created += 1
            lt.set_flag(row, "steps", STEP_CREATED)
            self.save()

        # 親付け
        if parent is not None and STEP_PARENTED not in steps:
            self.gh.add_sub_issue(int(parent["issue_number"]), int(row["issue_number"]))
        if STEP_PARENTED not in steps:
            lt.set_flag(row, "steps", STEP_PARENTED)
            self.save()

        # Project への追加
        if STEP_PROJECTED not in steps:
            row["project_item_id"] = self.gh.add_to_project(
                self._project(row), int(row["issue_number"])
            )
            lt.set_flag(row, "steps", STEP_PROJECTED)
            self.save()

        # 日付（WBS の行のみ）
        if snap and STEP_DATED not in steps:
            ref = self._project(row)
            self.gh.set_date(
                ref, row["project_item_id"], self.start_field, snap["start"]
            )
            self.gh.set_date(ref, row["project_item_id"], self.end_field, snap["end"])
            lt.set_flag(row, "steps", STEP_DATED)
            self.save()

        # 担当者への通知（作業計画の具体化の開始）
        if snap and row["assignee"] and STEP_NOTIFIED not in steps:
            self.gh.comment(
                int(row["issue_number"]),
                self.templates["assigned"].format(account=row["assignee"]),
            )
            lt.set_flag(row, "steps", STEP_NOTIFIED)
            self.save()

    def update_schedule(self, row: dict, snap: dict) -> None:
        """Project の日付を更新する。"""
        ref = self._project(row)
        self.gh.set_date(ref, row["project_item_id"], self.start_field, snap["start"])
        self.gh.set_date(ref, row["project_item_id"], self.end_field, snap["end"])

    def update_assignee(self, row: dict, before: dict, snap: dict) -> None:
        """担当変更を反映する。"""
        number = int(row["issue_number"])
        row["owner"] = snap["owner"]
        new_account = snap["account"]

        # 個人に決まらない担当になった
        if not new_account:
            lt.set_flag(row, "state", "unassigned")
            return

        # 未アサインから個人に決まった
        if not before["account"]:
            self.gh.add_assignee(number, new_account)
            self.gh.comment(
                number, self.templates["assigned"].format(account=new_account)
            )
            row["assignee"] = new_account
            lt.set_flag(row, "state", "unassigned", on=False)
            return

        # 個人から別の個人に変わった
        current = self.gh.assignees(number)
        if new_account in current:
            row["assignee"] = new_account
            return
        if f"reminded:{new_account}" not in lt.flags(row["state"]):
            mention = current[0] if current else before["account"]
            self.gh.comment(
                number,
                self.templates["reminder"].format(
                    current=mention, new_owner=snap["owner"], new_account=new_account
                ),
            )
            lt.set_flag(row, "state", f"reminded:{new_account}")

    def check_reminded(self, row: dict) -> None:
        """催促済みの行で、担当者が変わっていれば、紐づけ表を更新する。"""
        current = self.gh.assignees(int(row["issue_number"]))
        for flag in [f for f in lt.flags(row["state"]) if f.startswith("reminded:")]:
            account = flag.split(":", 1)[1]
            if account in current:
                row["assignee"] = account
                lt.set_flag(row, "state", flag, on=False)

    def notify_content_change(self, row: dict, before: dict, snap: dict) -> None:
        """WBS の内容の変更を、差つきで担当者に送る。設定が有効なら、作業計画の確定も外す。"""
        number = int(row["issue_number"])

        # 変更点の表
        diff = _diff_table(_changed_fields(before, snap, CONTENT_FIELDS))

        # 作業計画の確定を外す（設定が有効で、確定済みのとき）
        unconfirmed = ""
        label_name = self.cfg.get("handoff", {}).get("label", "plan:confirmed")
        if self.cfg.get("handoff", {}).get(
            "unconfirm_on_content_change", True
        ) and "plan_confirmed" in lt.flags(row["state"]):
            self.gh.remove_label(number, label_name)
            lt.set_flag(row, "state", "plan_confirmed", on=False)
            self._defer_plan_check(row)
            unconfirmed = self.templates["unconfirmed_note"]

        # 担当者がいなければ、確認用 Issue の宛先に送る
        account = row["assignee"] or ""
        confirmers = self.cfg.get("notify", {}).get("confirmers", [])
        mention = f"@{account}" if account else " ".join(f"@{a}" for a in confirmers)
        # Project の変更（Issue は移さず、移し方を知らせる）
        project_note = ""
        if snap["project"] and snap["project"] != row["project"]:
            parent = self.by_id.get(row["parent_row_id"]) or {}
            project_note = self.templates["project_changed_note"].format(
                old=row["project"],
                new=snap["project"],
                parent=parent.get("issue_number") or row["issue_number"],
            )
        self.gh.comment(
            number,
            self.templates["content_changed"].format(
                mention=mention,
                diff=diff,
                unconfirmed=unconfirmed,
                project_note=project_note,
            ),
        )

    def notify_schedule_change(
        self, row: dict, before: tuple[str, str], after: tuple[str, str]
    ) -> None:
        """WBS の予定（Issue の期間）の変更を、差つきで担当者に送る。作業計画の確定は外さない。

        Args:
            row: 紐づけ表の行。
            before: 変更前の期間（開始日, 終了日）。
            after: 変更後の期間（開始日, 終了日）。
        """
        # 変更点の表（変わった日付だけ）
        diff = _diff_table(
            [
                (label, old, new)
                for label, old, new in zip(("開始日", "終了日"), before, after)
                if old != new
            ]
        )

        # 担当者がいなければ、確認用 Issue の宛先に送る
        account = row["assignee"] or ""
        confirmers = self.cfg.get("notify", {}).get("confirmers", [])
        mention = f"@{account}" if account else " ".join(f"@{a}" for a in confirmers)
        self.gh.comment(
            int(row["issue_number"]),
            self.templates["schedule_changed"].format(mention=mention, diff=diff),
        )

    def _defer_plan_check(self, row: dict) -> None:
        """計画の確認を、聞き直す日（今日から設定の営業日数あと）に延ばす。"""
        row["next_check_date"] = bd.add_business_days(
            self.today, self.recheck_days, self.holidays
        ).isoformat()

    def _mention(self, row: dict) -> str:
        """通知の宛先。担当者がいなければ、確認用 Issue の宛先にする。"""
        accounts = [a for a in row["assignee"].split(";") if a]
        if not accounts:
            accounts = self.cfg.get("notify", {}).get("confirmers", [])
        return " ".join(f"@{a}" for a in accounts)

    def _alert_texts(self, alert: al.Alert) -> tuple[str, str]:
        """通知の本文と、編集で追記する例文を作る。

        Args:
            alert: 出す通知。

        Returns:
            （投稿する本文, 追記する例文。追記が無ければ空文字）。
        """
        # 通知の種類ごとの、本文の様式と、追記する例文の様式
        unconfirmed = not alert.confirmed
        key, appendix_keys = {
            al.ALERT_CONFIRM_PLAN: ("alert_confirm_plan", ["appendix_confirm_plan"]),
            al.ALERT_WARN_STATE: ("alert_warn_state", ["appendix_plan"]),
            al.ALERT_NEXT_TASK: (
                "alert_next_task_unconfirmed" if unconfirmed else "alert_next_task",
                ["appendix_plan"] if unconfirmed else [],
            ),
            al.ALERT_START_NEAR: (
                "alert_start_near_unconfirmed" if unconfirmed else "alert_start_near",
                ["appendix_plan"] if unconfirmed else [],
            ),
            al.ALERT_OVERDUE: ("alert_overdue", ["appendix_reschedule"]),
            al.ALERT_END_TODAY: ("alert_end_today", ["appendix_reschedule"]),
        }[alert.kind]

        # 差し込む値
        done = alert.done_row or {}
        values = {
            "mention": self._mention(alert.row),
            "title": alert.row["title"],
            "start": alert.start,
            "end": alert.end,
            "days": self.recheck_days,
            "done_number": done.get("issue_number", ""),
            "done_title": done.get("title", ""),
            "plan_note": self.templates["plan_note"],
            "example_date": bd.add_business_days(
                self.today, self.recheck_days, self.holidays
            ).isoformat(),
        }
        # 本文の最後に、Claude のワークフローが反応しないための印を入れる
        body = self.templates[key].format(**values) + al.ALERT_MARKER + "\n"
        if not appendix_keys:
            return body, ""
        appendix = self.templates["appendix_header"] + "".join(
            self.templates[k] for k in appendix_keys
        )
        return body, appendix.format(**values)

    def send_alert(self, alert: al.Alert) -> None:
        """通知を投稿し、紐づけ表に記録してから、編集で例文を追記する。

        記録を追記より先にするのは、追記に失敗しても、同じ通知を重ねて出さないため。

        Args:
            alert: 出す通知。
        """
        row = alert.row
        body, appendix = self._alert_texts(alert)

        # 投稿
        comment_id = self.gh.comment(int(row["issue_number"]), body)

        # 記録
        if alert.kind == al.ALERT_WARN_STATE:
            lt.set_flag(row, "state", al.FLAG_WARNED)
        elif alert.kind == al.ALERT_OVERDUE:
            row["last_notified_date"] = self.today.isoformat()
        elif alert.kind == al.ALERT_END_TODAY:
            lt.set_flag(row, "state", f"{al.FLAG_END_NOTIFIED}{alert.end}")
        elif alert.kind == al.ALERT_START_NEAR:
            lt.set_flag(row, "state", f"{al.FLAG_START_NOTIFIED}{alert.start}")
        elif alert.kind == al.ALERT_NEXT_TASK:
            lt.set_flag(alert.done_row, "state", al.FLAG_FOLLOWUP_PENDING, on=False)
        # 計画が未確定の Issue へは、どの通知でも、同じ日に計画の確認を重ねない
        if not alert.confirmed:
            self._defer_plan_check(row)
        self.save()

        # 編集で例文を追記
        if appendix:
            self.gh.edit_comment(comment_id, body + "\n" + appendix)

    def post_confirm(self, items: list[tuple[dict | None, str, str]]) -> None:
        """確認が必要なものを、確認用 Issue にまとめて投稿する。"""
        notify = self.cfg.get("notify", {})
        title = notify.get("confirm_issue_title", DEFAULT_CONFIRM_TITLE)
        # 置き場：すでにある Issue の番号の指定があれば、それを使う。無ければ、タイトルで探し、無ければ作る。
        number = notify.get("confirm_issue_number") or self.gh.find_open_issue(title)
        if number is None:
            number = self.gh.create_issue(
                title,
                "WBS と Issue の紐づけで、人の確認が必要なものを、この Issue のコメントで知らせます。\n",
                label=lt.WBS_LABEL,
            )
            # 見える場所に置くため、指定の Project に入れる
            holder = notify.get("confirm_issue_project")
            if holder:
                fields = self.cfg.get("project_fields", {})
                ref = self.gh.project(
                    holder,
                    [fields.get("start", "開始日"), fields.get("end", "終了日")],
                    create=True,
                    link_repository=bool(
                        self.cfg.get("projects", {}).get("link_repository")
                    ),
                )
                self.gh.add_to_project(ref, number)
        fallback = notify.get("confirmers", [])
        assignees_by_number: dict[int, list[str]] = {}
        lines = []
        for row, _, text in items:
            numbers = [int(row["issue_number"])] if row and row.get("issue_number") else [
                int(number) for number in re.findall(r"#(\d+)\b", text)
            ]
            accounts = []
            for issue_number in numbers:
                if issue_number not in assignees_by_number:
                    assignees_by_number[issue_number] = self.gh.assignees(issue_number)
                accounts.extend(assignees_by_number[issue_number])
            mentions = " ".join(f"@{a}" for a in dict.fromkeys(accounts or fallback))
            lines.append(f"- {mentions} {text}" if mentions else f"- {text}")
        body = (
            self.templates["confirm_header"].format(mentions="")
            + "\n"
            + "\n".join(lines)
            + "\n"
        )
        self.gh.comment(number, body)
        for row, flag, _ in items:
            if row is not None and flag:
                lt.set_flag(row, "state", flag)


def _project_statuses(gh: Gh, cfg: dict, table: list[dict]) -> dict[int, str]:
    """紐づけ表の Issue が入っている Project の Status を、Issue 番号から引ける辞書で返す。"""
    fields = cfg.get("project_fields", {})
    statuses: dict[int, str] = {}
    for title in sorted(
        {r["project"] for r in table if r["project"] and r["issue_number"]}
    ):
        # Project の取得（無ければ、飛ばす）
        ref = gh.project(
            title,
            [fields.get("start", "開始日"), fields.get("end", "終了日")],
            create=False,
        )
        if ref is not None:
            statuses.update(gh.project_statuses(ref))
    return statuses


def _print_alerts(alert_plan: al.AlertPlan, max_alerts: int) -> None:
    """出す通知を表示する（dry-run）。"""
    print(f"継続監視の通知: {len(alert_plan.alerts)}（1回の上限 {max_alerts} 件）")
    for alert in alert_plan.alerts:
        done = f"（#{alert.done_row['issue_number']} の完了）" if alert.done_row else ""
        print(
            f"  - 【{ALERT_LABELS[alert.kind]}】#{alert.row['issue_number']} "
            f"{alert.row['title']}{done}"
        )
    print(f"次の作業を案内せずに終える完了: {len(alert_plan.finished_followups)}")


def _print_plan(sync_plan: SyncPlan, table: list[dict], max_items: int) -> None:
    """反映する内容を表示する（dry-run）。"""
    # 設計課題・仕様課題の親は、課題対応の子が出たとき（または格上げのとき）に作るため、今回は起票しない
    has_child = {r["parent_row_id"] for r in table if r["parent_row_id"]}
    deferred = [
        r
        for r in table
        if not r["issue_number"]
        and r["kind"] in (lt.KIND_DESIGN_PARENT, lt.KIND_SPEC_PARENT)
        and r["row_id"] not in has_child
    ]
    planned = [r for r in table if not r["issue_number"] and r not in deferred]
    print("== 反映する内容（dry-run：書き込みはしていない）")
    print(
        f"新規に起票する WBS 行: {len(sync_plan.new)}（親を含む起票予定 {len(planned)} 件。1回の上限 {max_items} 件）"
    )
    for kind in (
        lt.KIND_DESIGN_PARENT,
        lt.KIND_SPEC_PARENT,
        lt.KIND_FEATURE_PARENT,
        lt.KIND_SIDE_PARENT,
        lt.KIND_TASK,
        lt.KIND_ISSUE,
    ):
        rows = [r for r in planned if r["kind"] == kind]
        if rows:
            print(f"  {kind}: {len(rows)}")
            for r in rows[:50]:
                print(
                    f"    - [{r['project']}] {r['title']}{'' if r['kind'] in lt.PARENT_KINDS else '（担当: ' + (r['assignee'] or '未アサイン') + '）'}"
                )
    if deferred:
        print(
            f"課題対応の行が出たとき（または格上げのとき）に作る親: {len(deferred)}（設計課題・仕様課題。今回は起票しない）"
        )
    print(f"手順の続き: {len(sync_plan.resume)}")
    print(f"予定変更: {len(sync_plan.schedule)}")
    for row, snap in sync_plan.schedule:
        print(f"  - #{row['issue_number']} {snap['start']}〜{snap['end']}")
    print(f"予定変更（担当者へ送る）: {len(sync_plan.schedule_notices)}")
    for row, before_span, after_span in sync_plan.schedule_notices:
        print(
            f"  - #{row['issue_number']} {before_span[0]}〜{before_span[1]} → {after_span[0]}〜{after_span[1]}"
        )
    print(f"担当変更: {len(sync_plan.assign)}")
    for row, before, snap in sync_plan.assign:
        print(f"  - #{row['issue_number']} {before['owner']} → {snap['owner']}")
    print(f"内容の変更（担当者へ送る）: {len(sync_plan.content)}")
    for row, before, snap in sync_plan.content:
        names = "・".join(
            label
            for name, label in CONTENT_FIELDS.items()
            if before[name] != snap[name]
        )
        print(f"  - #{row['issue_number']} {names}")
    print(f"確認が必要: {len(sync_plan.confirm)}")
    for _, _, text in sync_plan.confirm:
        print(f"  - {text}")
    # 送り先が閉じているかの確認は、投稿時に行うため、ここでは確認しない
    print(f"関連先への通知: {len(sync_plan.notices)}")
    for number, message in sync_plan.notices:
        print(f"  - #{number}: {message}")
    print(f"変更なし: {sync_plan.unchanged}")


def _send_notices(gh: Gh, notices: list[tuple[int, str]]) -> int:
    """関連先や申し送り先への通知を投稿する。閉じた Issue と、無い Issue には送らない。

    Args:
        gh: GitHub 操作。
        notices: 通知（Issue 番号, 本文）。

    Returns:
        投稿した件数。
    """
    sent = 0
    for number, message in notices:
        # 送り先の状態の確認（通知は、記録を持たないため、送らなかったものは、あとから出ない）
        info = gh.issue_info(number)
        if info is None or info["state"] == "closed":
            print(f"  - #{number} は閉じている（または無い）ため、通知を送りません")
            continue
        gh.comment(number, message)
        sent += 1
    return sent


def main() -> int:
    """コマンドラインから実行する。"""
    parser = argparse.ArgumentParser(description="WBS を Issue と Project に反映する")
    parser.add_argument(
        "--config", type=Path, required=True, help="設定ファイル（config.json）"
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="紐づけ表・スナップショットの置き場（専用のブランチを取り出した場所。省略時は設定の paths.data_dir）",
    )
    parser.add_argument(
        "--xlsx", type=Path, help="WBS の Excel（省略時は設定の wbs.xlsx_path）"
    )
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="設定の取得コマンドで WBS を取得してから始める",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="書き込まずに、反映する内容を表示する"
    )
    parser.add_argument(
        "--max-items",
        type=int,
        help="1回に起票する Issue の上限（省略時は設定の run.max_items）",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="上限なしで、最後まで反映する（セットアップの完了時に、手元から、今の時点のものを一括で反映するときに使う）",
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    # 設定と入力
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    data = data_dir(cfg, args.data_dir)
    table_path = data / "link_table.csv"
    snapshot_path = data / "wbs_snapshot.csv"
    max_items = args.max_items or cfg.get("run", {}).get("max_items", 20)
    if args.all:
        # 初回の一括反映：上限なし（レート制限に当たったら、その時点で止まり、次の実行で続きから進む）
        max_items = 10**9
    if args.fetch:
        subprocess.run(cfg["wbs"]["fetch_command"], shell=True, check=True)
    xlsx = args.xlsx or Path(cfg["wbs"]["xlsx_path"])

    # WBS の解析と、人の決定の反映
    layout, judged, sheet_findings = analyze(xlsx, cfg)
    decisions_path = data / "decisions.csv"
    dc.apply_decisions(
        judged,
        dc.read_decisions(decisions_path),
        cfg.get("projects", {}).get("prefix", ""),
    )

    # 紐づけを決められない行（キーの重複、Project 未確定）は、確認に回して、ほかの行の同期は続ける
    held, held_items = _find_held(judged)
    targets = [j for j in judged if j.target]
    run_cfg = cfg.get("run", {})
    if len(held) > len(targets) * run_cfg.get("max_held_ratio", 0.3):
        raise SystemExit(
            f"紐づけを決められない行が多すぎます（{len(held)} / 対象 {len(targets)} 行）。"
            "WBS の構造が変わったか、識別の設定が合っていない可能性があるため、同期を止めました。"
        )
    blank_as = cfg.get("status_blank_as", "未着手")
    new_all = {j.row.key: snapshot_record(j, blank_as) for j in judged}
    prev = read_snapshot(snapshot_path)
    if prev and len(new_all) < len(prev) * run_cfg.get("min_row_ratio", 0.5):
        raise SystemExit(
            f"WBS の行数が前回から大きく減りました（{len(prev)} → {len(new_all)}）。"
            "WBS の構造が変わった可能性があるため、同期を止めました。"
        )
    table = lt.read_table(table_path)
    missing_issues = []
    if not args.dry_run:
        # 画面上で変更された Issue の状態を、同期の前に照合する。
        from wbs_issue import _reconcile

        missing_issues = _reconcile(
            Gh(cfg["repository"], cfg["project_owner"]), table, table_path
        )
    # Issue 番号を WBS に書き戻した行は、確認に回さずに紐づけ直す
    relinked = apply_number_feedback(
        table, prev, new_all, cfg.get("targets", {}).get("exclude_numeric_level")
    )
    for number, old_key, new_key in relinked:
        print(f"#{number} の WBS キーを、書き戻した番号に合わせました: {old_key} → {new_key}")
    # 既存の Issue の番号を書いた行は、その Issue の WBS キーに足す
    added_links = apply_number_links(
        table, prev, new_all, cfg.get("targets", {}).get("exclude_numeric_level")
    )
    sync_plan = build_plan(table, prev, new_all, held=set(held))
    for row, key in added_links:
        print(f"#{row['issue_number']} に WBS キーを足しました: {key}")
        mention = f"@{row['assignee']} " if row["assignee"] else ""
        sync_plan.notices.append(
            (
                int(row["issue_number"]),
                f"{mention}WBS の {new_all[key]['row_no']} 行目（`{key}`）に、この Issue の番号が書かれたため、"
                "この Issue の WBS の行に足しました。\n"
                "Issue の期間は、紐づいた行のうち、最も早い開始から最も遅い終了になります。\n"
                "作業の範囲が増えた場合は、作業計画を見直してください。",
            )
        )
    sync_plan.confirm.extend(held_items)

    # 投稿済みの確認は、重複して投稿しない（解決した確認待ちの記録は消す）
    log_path = data / "confirm_log.csv"
    held_tokens = {token for _, token, _ in held_items}
    confirm_log = [
        r
        for r in dc.read_confirm_log(log_path)
        if not r["token"].startswith("held:") or r["token"] in held_tokens
    ]
    reported = {r["token"] for r in confirm_log}
    sync_plan.confirm = [
        item
        for item in sync_plan.confirm
        if item[0] is not None or item[1] not in reported
    ]
    for number in missing_issues:
        row = next(r for r in table if r["issue_number"] == str(number))
        if "confirm:unavailable" not in lt.flags(row["state"]):
            sync_plan.confirm.append(
                (
                    row,
                    "confirm:unavailable",
                    f"#{number} を取得できません。削除またはアクセス権限を確認してください。",
                )
            )
    added = lt.plan(table, sync_plan.new, cfg)

    # 継続監視の通知の準備（今日の日付は日本時間。祝日は、dry-run では保存しない）
    today = datetime.now(timezone(timedelta(hours=9))).date()
    notify_cfg = cfg.get("notify", {})
    recheck_days = notify_cfg.get("recheck_business_days", NOTIFY_RECHECK_DAYS_DEFAULT)
    start_notice_days = notify_cfg.get(
        "start_notice_business_days", NOTIFY_START_NOTICE_DAYS_DEFAULT
    )
    max_alerts = run_cfg.get("max_alerts", RUN_MAX_ALERTS_DEFAULT)
    holidays = bd.load_holidays(data / "holidays.csv", today, save=not args.dry_run)

    # dry-run は表示だけ
    if args.dry_run:
        _print_plan(sync_plan, table, max_items)
        _print_alerts(
            al.build_alerts(
                table,
                new_all,
                _project_statuses(
                    Gh(cfg["repository"], cfg["project_owner"]), cfg, table
                ),
                today,
                holidays,
                start_notice_days,
            ),
            max_alerts,
        )
        return 0

    # 反映
    gh = Gh(cfg["repository"], cfg["project_owner"])
    runner = Runner(
        gh, cfg, table, table_path, new_all, max_items, today, holidays, recheck_days
    )
    pending: set[str] = set()
    stopped = ""
    alerts_sent = 0
    try:
        # 確認
        if sync_plan.confirm:
            runner.post_confirm(sync_plan.confirm)
            runner.save()
            dc.write_confirm_log(
                log_path,
                dc.log_reported(
                    confirm_log,
                    [
                        (token, text)
                        for row, token, text in sync_plan.confirm
                        if row is None and token
                    ],
                ),
            )

        _send_notices(runner.gh, sync_plan.notices)

        # 催促済みの確認と担当変更
        for row in sync_plan.reminded:
            runner.check_reminded(row)
        for row, before, snap in sync_plan.assign:
            pending.update(lt.keys_of(row))
            runner.update_assignee(row, before, snap)
            runner.save()
            pending.difference_update(lt.keys_of(row))

        # 内容の変更を担当者に送る
        for row, before, snap in sync_plan.content:
            pending.update(lt.keys_of(row))
            runner.notify_content_change(row, before, snap)
            runner.save()
            pending.difference_update(lt.keys_of(row))

        # 手順の続きと予定変更
        for row in sync_plan.resume:
            runner.ensure_issue(row)
        for row, snap in sync_plan.schedule:
            pending.update(lt.keys_of(row))
            runner.update_schedule(row, snap)
            pending.difference_update(lt.keys_of(row))

        # 予定変更を担当者に送る
        for row, before_span, after_span in sync_plan.schedule_notices:
            pending.update(lt.keys_of(row))
            runner.notify_schedule_change(row, before_span, after_span)
            runner.save()
            pending.difference_update(lt.keys_of(row))

        # 新規
        by_key = lt.key_index(table)
        for snap in sync_plan.new:
            runner.ensure_issue(by_key[snap["wbs_key"]])

        # 継続監視の通知（次の作業を案内せずに終える完了は、案内待ちの印を外す）
        alert_plan = al.build_alerts(
            table,
            new_all,
            _project_statuses(gh, cfg, table),
            today,
            holidays,
            start_notice_days,
        )
        for row in alert_plan.finished_followups:
            lt.set_flag(row, "state", al.FLAG_FOLLOWUP_PENDING, on=False)
        runner.save()
        for alert in alert_plan.alerts:
            if alerts_sent >= max_alerts:
                stopped = (
                    f"通知の上限（{max_alerts} 件）に達したため、残りは次回に回します。"
                )
                break
            runner.send_alert(alert)
            alerts_sent += 1
    except BudgetReached:
        stopped = f"1回の上限（{max_items} 件）に達したため、残りは次回に回します。"
    except RateLimited as e:
        stopped = (
            f"レート制限に当たったため、打ち切りました（{e}）。残りは次回に回します。"
        )
        pending.update(key for row, _ in sync_plan.schedule for key in lt.keys_of(row))
        pending.update(key for row, _, _ in sync_plan.assign for key in lt.keys_of(row))

    # 起票していない予定の行は、紐づけ表に残さない
    table[:] = [r for r in table if r["issue_number"] or r["row_id"] not in added]
    runner.save()

    # スナップショット（反映できなかった行は前回の値のまま）
    next_snap = {k: v for k, v in new_all.items() if k not in pending}
    next_snap.update({k: prev[k] for k in pending if k in prev})
    # 消えた行の前回値を残し、名称変更候補を次回以降も誤って新規起票しない。
    for row in table:
        for key in lt.keys_of(row):
            if key not in new_all and key in prev:
                next_snap[key] = prev[key]
    write_outputs(work_dir(cfg), cfg, layout, judged, sheet_findings)
    write_csv(snapshot_path, SNAPSHOT_FIELDS, list(next_snap.values()))

    # 結果
    print(
        f"起票: {runner.created} 件、予定変更: {len(sync_plan.schedule)}、担当変更: {len(sync_plan.assign)}、内容の変更: {len(sync_plan.content)}、確認: {len(sync_plan.confirm)}、通知: {alerts_sent}"
    )
    if stopped:
        print(stopped)
    return 0


if __name__ == "__main__":
    sys.exit(main())
