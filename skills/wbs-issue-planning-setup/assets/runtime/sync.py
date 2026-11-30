"""WBS と紐づけ表を比べ、Issue と Project に反映する（WBS 同期）。

Revision History:
    2026/11/30: WBS 行から起票する Issue に識別用ラベルを付ける。

処理の分け方:
    新規      : 対象になった WBS 行の Issue を起票し、親に付け、Project に追加し、日付を設定する。
    予定変更  : Project の開始日・終了日を更新する。
    担当変更  : 未アサイン→個人は担当者に設定して本人へメンション。個人→別の個人は、今の担当者へ一度だけ催促する。
    確認      : 行の消失・対象外への変化・名称変更の可能性は、確認用 Issue にまとめて投稿する（自動クローズはしない）。

1回の起票数には上限がある。待ち処理は入れず、レート制限に当たったら、その時点で打ち切って保存する。
Issue ごとに済んだ手順を紐づけ表に残すので、次回の実行で続きから進む。

使い方:
    python sync.py --config config.json [--fetch] [--xlsx wbs.xlsx] [--dry-run] [--max-items 20]
"""

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import link_table as lt
from gh_client import Gh, RateLimited
from wbs_analyze import (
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
        "AI に頼むときは、コメントに `@claude` と、スキル名 `wbs-issue-planning` を書いてください。\n"
        "確実に動かすためです。\n"
        "例：`@claude wbs-issue-planning スキルを使って、作業計画を具体化してください`\n"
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
    "reminder": (
        "@{current} WBS で、この Issue の担当が「{new_owner}」（{new_account}）に変わりました。\n"
        "Issue の担当者の変更をお願いします。\n"
    ),
    "confirm_header": (
        "{mentions} WBS の変更のうち、確認が必要なものがあります。\n"
        "対応を、このコメントへの返信で指示してください。"
        "WBS の行が消えても、Issue は自動ではクローズしません。\n"
    ),
}

# 既定の確認用 Issue のタイトル
DEFAULT_CONFIRM_TITLE = "WBS 紐づけの確認"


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
    # 変更なしの件数
    unchanged: int = 0


def _upper(snap: dict) -> tuple:
    """名称変更の判定に使う、項目より上の階層と担当。"""
    return (snap["levels"], snap["owner"])


def build_plan(
    table: list[dict], prev: dict[str, dict], new_all: dict[str, dict]
) -> SyncPlan:
    """前回のスナップショット・今回の WBS・紐づけ表を比べて、反映する内容を決める。"""
    result = SyncPlan()
    by_key = lt.key_index(table)

    # 消えた行（起票済みで、今回の WBS に無い）
    missing = [
        r
        for r in table
        if len(lt.keys_of(r)) == 1 and r["issue_number"] and r["wbs_key"] not in new_all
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
                    result.confirm.append((None, "", f"#{row['issue_number']} に統合された WBS 行が見つかりません。キー: `{key}`"))
        if row.get("moved_to") and row.get("moved_keys"):
            for key in row["moved_keys"].split(lt.KEY_JOIN):
                if key in prev and prev.get(key) != new_all.get(key):
                    result.notices.append((int(row["moved_to"]), f"#{row['issue_number']} から統合した WBS 行 `{key}` に変更があります。内容を確認してください。"))

    for key, snap in new_all.items():
        link = by_key.get(key)

        # 対象外などにした Issue は再起票・自動更新しない。
        if link is not None and lt.has_state(link, lt.NO_UPDATE_STATES):
            before = prev.get(key)
            if before is not None and before != snap and link.get("moved_to"):
                result.notices.append((int(link["moved_to"]), f"#{link['issue_number']} から移した WBS 行 `{key}` に変更があります。内容を確認してください。"))
            continue

        # 起票済みの行が対象外になった
        if snap["target"] != "1":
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
                            "",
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
        if (before["start"], before["end"]) != (snap["start"], snap["end"]):
            if all(linked_key in new_all for linked_key in lt.keys_of(link)):
                start, end = lt.span(link, new_all)
                if not any(existing is link for existing, _ in result.schedule):
                    result.schedule.append((link, {**snap, "start": start, "end": end}))
            changed = True
        if before["account"] != snap["account"] or before["owner"] != snap["owner"]:
            if len(lt.keys_of(link)) > 1:
                result.confirm.append((None, "", f"#{link['issue_number']} に統合された WBS 行の担当が変更されました。担当を確認してください。"))
            else:
                result.assign.append((link, before, snap))
            changed = True
        if changed:
            for related in lt.flags(link.get("related", "")):
                result.notices.append((int(related), f"関連する #{link['issue_number']} の WBS 上の予定または担当が変更されました。"))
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
    ):
        """初期化する。"""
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
            row["project"], [self.start_field, self.end_field], create=True
        )

    def ensure_issue(self, row: dict) -> None:
        """行の Issue を、起票・親付け・Project 追加・日付・通知まで済ませる。"""
        # 親を先に済ませる
        parent = self.by_id.get(row["parent_row_id"]) if row["parent_row_id"] else None
        if parent is not None:
            if lt.has_state(parent, {"unavailable", "drop_pending", "merge_pending", "handoff_pending"}):
                raise RuntimeError(f"親 Issue #{parent['issue_number']} は取得不能または構成変更中のため、子を同期できません")
            self.ensure_issue(parent)
        snap = self.snaps.get(row["wbs_key"]) if row["wbs_key"] else None
        steps = lt.flags(row["steps"])

        # 起票
        if not row["issue_number"]:
            if self.created >= self.budget:
                raise BudgetReached()
            body = lt.child_body(snap, self.cfg) if snap else lt.parent_body(row, self.cfg)
            row["issue_number"] = str(
                self.gh.create_issue(row["title"], body, row["assignee"], "wbs-issue")
                if snap else self.gh.create_issue(row["title"], body, row["assignee"])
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

    def post_confirm(self, items: list[tuple[dict | None, str, str]]) -> None:
        """確認が必要なものを、確認用 Issue にまとめて投稿する。"""
        notify = self.cfg.get("notify", {})
        title = notify.get("confirm_issue_title", DEFAULT_CONFIRM_TITLE)
        number = self.gh.find_open_issue(title)
        if number is None:
            number = self.gh.create_issue(
                title,
                "WBS と Issue の紐づけで、人の確認が必要なものを、この Issue のコメントで知らせます。\n",
            )
        mentions = " ".join(f"@{a}" for a in notify.get("confirmers", []))
        body = (
            self.templates["confirm_header"].format(mentions=mentions)
            + "\n"
            + "\n".join(f"- {text}" for _, _, text in items)
            + "\n"
        )
        self.gh.comment(number, body)
        for row, flag, _ in items:
            if row is not None and flag:
                lt.set_flag(row, "state", flag)


def _print_plan(sync_plan: SyncPlan, table: list[dict], max_items: int) -> None:
    """反映する内容を表示する（dry-run）。"""
    planned = [r for r in table if not r["issue_number"]]
    print("== 反映する内容（dry-run：書き込みはしていない）")
    print(
        f"新規に起票する WBS 行: {len(sync_plan.new)}（親を含む起票予定 {len(planned)} 件。1回の上限 {max_items} 件）"
    )
    for kind in (
        lt.KIND_DESIGN_PARENT,
        lt.KIND_SPEC_PARENT,
        lt.KIND_FEATURE_PARENT,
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
    print(f"手順の続き: {len(sync_plan.resume)}")
    print(f"予定変更: {len(sync_plan.schedule)}")
    for row, snap in sync_plan.schedule:
        print(f"  - #{row['issue_number']} {snap['start']}〜{snap['end']}")
    print(f"担当変更: {len(sync_plan.assign)}")
    for row, before, snap in sync_plan.assign:
        print(f"  - #{row['issue_number']} {before['owner']} → {snap['owner']}")
    print(f"確認が必要: {len(sync_plan.confirm)}")
    for _, _, text in sync_plan.confirm:
        print(f"  - {text}")
    print(f"関連先への通知: {len(sync_plan.notices)}")
    for number, message in sync_plan.notices:
        print(f"  - #{number}: {message}")
    print(f"変更なし: {sync_plan.unchanged}")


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
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    # 設定と入力
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    data = data_dir(cfg, args.data_dir)
    table_path = data / "link_table.csv"
    snapshot_path = data / "wbs_snapshot.csv"
    max_items = args.max_items or cfg.get("run", {}).get("max_items", 20)
    if args.fetch:
        subprocess.run(cfg["wbs"]["fetch_command"], shell=True, check=True)
    xlsx = args.xlsx or Path(cfg["wbs"]["xlsx_path"])

    # WBS の解析と比較
    layout, judged, sheet_findings = analyze(xlsx, cfg)
    # キーの重複や Project 未確定を放置すると、誤った紐づけ・起票につながる。
    keys_seen = set()
    duplicate_keys = set()
    unresolved_rows = []
    for item in judged:
        if item.row.key in keys_seen:
            duplicate_keys.add(item.row.key)
        keys_seen.add(item.row.key)
        if item.target and not item.project:
            unresolved_rows.append(item.row.row_no)
    if duplicate_keys:
        raise SystemExit("WBS キーが重複しています: " + ", ".join(sorted(duplicate_keys)))
    if unresolved_rows:
        raise SystemExit("対象行の Project が未確定です。設定を確認してください: " + ", ".join(map(str, unresolved_rows)))
    blank_as = cfg.get("status_blank_as", "未着手")
    new_all = {j.row.key: snapshot_record(j, blank_as) for j in judged}
    prev = read_snapshot(snapshot_path)
    table = lt.read_table(table_path)
    missing_issues = []
    if not args.dry_run:
        # 画面上で変更された Issue の状態を、同期の前に照合する。
        from wbs_issue import _reconcile

        missing_issues = _reconcile(Gh(cfg["repository"], cfg["project_owner"]), table, table_path)
    sync_plan = build_plan(table, prev, new_all)
    for number in missing_issues:
        row = next(r for r in table if r["issue_number"] == str(number))
        if "confirm:unavailable" not in lt.flags(row["state"]):
            sync_plan.confirm.append((row, "confirm:unavailable", f"#{number} を取得できません。削除またはアクセス権限を確認してください。"))
    added = lt.plan(table, sync_plan.new, cfg)

    # dry-run は表示だけ
    if args.dry_run:
        _print_plan(sync_plan, table, max_items)
        return 0

    # 反映
    gh = Gh(cfg["repository"], cfg["project_owner"])
    runner = Runner(gh, cfg, table, table_path, new_all, max_items)
    pending: set[str] = set()
    stopped = ""
    try:
        # 確認
        if sync_plan.confirm:
            runner.post_confirm(sync_plan.confirm)
            runner.save()

        for number, message in sync_plan.notices:
            runner.gh.comment(number, message)

        # 催促済みの確認と担当変更
        for row in sync_plan.reminded:
            runner.check_reminded(row)
        for row, before, snap in sync_plan.assign:
            pending.update(lt.keys_of(row))
            runner.update_assignee(row, before, snap)
            runner.save()
            pending.difference_update(lt.keys_of(row))

        # 手順の続きと予定変更
        for row in sync_plan.resume:
            runner.ensure_issue(row)
        for row, snap in sync_plan.schedule:
            pending.update(lt.keys_of(row))
            runner.update_schedule(row, snap)
            pending.difference_update(lt.keys_of(row))

        # 新規
        by_key = lt.key_index(table)
        for snap in sync_plan.new:
            runner.ensure_issue(by_key[snap["wbs_key"]])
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
        f"起票: {runner.created} 件、予定変更: {len(sync_plan.schedule)}、担当変更: {len(sync_plan.assign)}、確認: {len(sync_plan.confirm)}"
    )
    if stopped:
        print(stopped)
    return 0


if __name__ == "__main__":
    sys.exit(main())
