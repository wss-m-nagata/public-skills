"""作業計画の具体化（対話）で、AI が使う決まった操作。

Issue と紐づけ表を、必ず同時に更新するために、操作をこのコマンドにまとめる。

使い方:
    python wbs_issue.py --config config.json show --issue 123
    python wbs_issue.py --config config.json promote --issue 123
    python wbs_issue.py --config config.json fetch-images --issue 123 --out <保存先>
    python wbs_issue.py --config config.json rename --issue 123 --title "新しい名称"
    python wbs_issue.py --config config.json add-parent --project "Project名" --title "機能名" [--body-file body.md]
    python wbs_issue.py --config config.json add-child --parent 123 --title "..." --body-file body.md [--assignee login]
    python wbs_issue.py --config config.json set-body --issue 123 --body-file body.md
    python wbs_issue.py --config config.json ensure-status --project "Project名" [--project "Project名" ...] [--apply]
    python wbs_issue.py --config config.json set-next-check --issue 123 --date 2026-12-10
    python wbs_issue.py --config config.json set-project --issue 123 --project "Project名" --reason "理由"
"""

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import date
from pathlib import Path

import alerts as al
import decisions as dc
import link_table as lt
from gh_client import Gh
from wbs_analyze import data_dir, read_snapshot


def _row_by_issue(table: list[dict], number: int) -> dict:
    """Issue 番号の行を返す。紐づけ表に無ければエラーにする。"""
    for row in table:
        if row["issue_number"] == str(number):
            return row
    raise SystemExit(
        f"#{number} は紐づけ表にありません（この仕組みで管理している Issue ではありません）"
    )


def _target_row(
    gh: Gh,
    table: list[dict],
    path: Path,
    source: dict,
    number: int,
    require_open: bool = True,
) -> dict:
    """管理対象外の既存 Issue は、関連先として紐づけ表に登録する。"""
    for row in table:
        if row["issue_number"] == str(number):
            return row
    info = gh.issue_info(number)
    if info is None:
        raise SystemExit(
            f"#{number} を取得できません。Issue 番号とアクセス権限を確認してください"
        )
    if require_open and info["state"] != "open":
        raise SystemExit(f"#{number} はクローズされています")
    row = {name: "" for name in lt.FIELDS}
    row.update(
        row_id=f"E:{number}",
        kind="external",
        project=source["project"],
        title=info["title"],
        assignee=";".join(info["assignees"]),
        issue_number=str(number),
        steps="created;parented;projected",
    )
    if info["state"] == "closed":
        lt.set_flag(row, "state", "closed")
    table.append(row)
    lt.write_table(path, table)
    return row


def _show(table: list[dict], snaps: dict[str, dict], number: int) -> None:
    """Issue の紐づけの情報（親、WBS の値）を表示する。"""
    row = _row_by_issue(table, number)
    by_id = {r["row_id"]: r for r in table}
    parent = by_id.get(row["parent_row_id"]) if row["parent_row_id"] else None
    children = [r for r in table if r["parent_row_id"] == row["row_id"]]
    print(
        json.dumps(
            {
                "issue": row,
                "parent": parent,
                "children": [
                    {
                        "issue_number": c["issue_number"],
                        "title": c["title"],
                        "kind": c["kind"],
                    }
                    for c in children
                ],
                "wbs": [snaps[key] for key in lt.keys_of(row) if key in snaps],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def _move(
    gh: Gh, table: list[dict], path: Path, number: int, parent_number: int
) -> None:
    """管理対象の Issue を別の親に付け替える。"""
    row = _row_by_issue(table, number)
    if number == parent_number:
        raise SystemExit("Issue 自身を親にはできません")
    parent = _target_row(gh, table, path, row, parent_number)
    if row["project"] != parent["project"]:
        raise SystemExit("異なる Project への付け替えには対応していません")
    by_id = {item["row_id"]: item for item in table}
    ancestor = parent
    visited = set()
    while ancestor:
        if ancestor["row_id"] == row["row_id"] or ancestor["row_id"] in visited:
            raise SystemExit("親子関係が循環するため付け替えできません")
        visited.add(ancestor["row_id"])
        ancestor = by_id.get(ancestor["parent_row_id"])
    gh.add_sub_issue(parent_number, number, replace_parent=True)
    row["parent_row_id"] = parent["row_id"]
    lt.write_table(path, table)
    print(f"#{number} の親を #{parent_number} に変更しました")


def _rekey(
    table: list[dict], path: Path, number: int, old_key: str, new_key: str
) -> None:
    """管理対象 Issue の WBS キーを、重複しない新しいキーに変更する。"""
    row = _row_by_issue(table, number)
    keys = lt.keys_of(row)
    if old_key not in keys:
        raise SystemExit("指定された旧キーは Issue に紐づいていません")
    if (
        not new_key.strip()
        or lt.KEY_JOIN.strip() in new_key
        or new_key in lt.key_index(table)
    ):
        raise SystemExit(
            "新しいキーが空、区切り文字を含む、またはすでに紐づけ表に存在します"
        )
    lt.set_keys(row, [new_key if key == old_key else key for key in keys])
    for source in table:
        moved = source.get("moved_keys", "")
        if moved and source.get("moved_to") == str(number):
            source["moved_keys"] = lt.KEY_JOIN.join(
                new_key if key == old_key else key for key in moved.split(lt.KEY_JOIN)
            )
    lt.write_table(path, table)
    print(f"#{number} の WBS キーを変更しました")


def _pair(
    gh: Gh, table: list[dict], path: Path, number: int, other_number: int
) -> None:
    """2 件の Issue を、両方を開いたまま関連付ける。"""
    row = _row_by_issue(table, number)
    if number == other_number:
        raise SystemExit("同じ Issue 同士は関連付けできません")
    other = _target_row(gh, table, path, row, other_number)
    # 投稿済みの印を保存し、途中停止後も処理を続けられるようにする。
    for source, target in ((row, other), (other, row)):
        target_number = target["issue_number"]
        flag = f"paired:{target_number}"
        if flag not in lt.flags(source["state"]):
            gh.comment(
                int(source["issue_number"]), f"#{target_number} と合わせて対応します。"
            )
            lt.set_flag(source, "state", flag)
            lt.set_flag(source, "related", target_number)
            lt.write_table(path, table)
    print(f"#{number} と #{other_number} を関連付けました")


def _drop(gh: Gh, table: list[dict], path: Path, number: int, reason: str) -> None:
    """不要な Issue を計画しない理由付きで閉じ、再起票を防ぐ印を残す。"""
    row = _row_by_issue(table, number)
    if not reason.strip():
        raise SystemExit("対象外にする理由を指定してください")
    if lt.has_state(
        row, {"merged", "handed_off", "unlinked", "merge_pending", "handoff_pending"}
    ):
        raise SystemExit("別の構成変更が完了または進行中のため、対象外にできません")
    lt.set_flag(row, "state", "drop_pending")
    lt.write_table(path, table)
    if "drop:commented" not in lt.flags(row["state"]):
        gh.comment(number, f"この作業は対象外とします。\n\n理由: {reason}")
        lt.set_flag(row, "state", "drop:commented")
        lt.write_table(path, table)
    if "dropped" not in lt.flags(row["state"]):
        info = gh.issue_info(number)
        if info is None:
            raise SystemExit("Issue を取得できません。状態を確認してください")
        if info["state"] == "open":
            gh.close_issue(number, "not planned")
        lt.set_flag(row, "state", "dropped")
        lt.set_flag(row, "state", "drop_pending", on=False)
        lt.write_table(path, table)
    else:
        lt.set_flag(row, "state", "drop_pending", on=False)
        lt.write_table(path, table)
    print(f"#{number} を対象外として記録しました")


def _transfer(
    gh: Gh,
    cfg: dict,
    table: list[dict],
    path: Path,
    snaps: dict,
    number: int,
    target_number: int,
    content: str,
    merge: bool,
) -> None:
    """合意された内容を別 Issue に移し、元 Issue を閉じる。"""
    source = _row_by_issue(table, number)
    if number == target_number:
        raise SystemExit("同じ Issue には移せません")
    if not content.strip():
        raise SystemExit("移す内容を指定してください")
    incompatible = {"dropped", "unlinked", "drop_pending"}
    incompatible |= (
        {"handed_off", "handoff_pending"} if merge else {"merged", "merge_pending"}
    )
    if lt.has_state(source, incompatible):
        raise SystemExit("別の構成変更が完了または進行中のため、操作できません")
    if source["moved_to"] and source["moved_to"] != str(target_number):
        raise SystemExit("すでに別の Issue への移動が記録されています")
    target = _target_row(gh, table, path, source, target_number)
    if lt.has_state(target, lt.NO_UPDATE_STATES):
        raise SystemExit("移動先は終了または対象外の Issue です")
    target_info = gh.issue_info(target_number)
    if target_info is None or target_info["state"] != "open":
        raise SystemExit("移動先の Issue を取得できないか、クローズされています")
    # 子孫へ統合すると循環するため、外部操作の前に拒否する。
    by_id = {row["row_id"]: row for row in table}
    ancestor = target
    seen = set()
    while ancestor:
        if ancestor["row_id"] == source["row_id"] or ancestor["row_id"] in seen:
            raise SystemExit("移動先が移動元の子孫か、親子関係に循環があります")
        seen.add(ancestor["row_id"])
        ancestor = by_id.get(ancestor["parent_row_id"])
    if merge and any(
        key not in snaps for key in lt.keys_of(source) + lt.keys_of(target)
    ):
        raise SystemExit(
            "統合対象の WBS 行がスナップショットにありません。先に内容を確認してください"
        )
    action = "merge" if merge else "handoff"
    pending_flag = f"{action}_pending"
    lt.set_flag(source, "state", pending_flag)
    source["moved_to"] = str(target_number)
    lt.write_table(path, table)
    if merge and not target["project_item_id"]:
        # 統合先を Project に入れ、WBS 日付を設定できるようにする。
        fields = cfg.get("project_fields", {})
        names = [fields.get("start", "開始日"), fields.get("end", "終了日")]
        ref = gh.project(target["project"], names, create=False)
        if ref is None:
            raise SystemExit("統合元の Project が見つかりません")
        target["project_item_id"] = gh.add_to_project(ref, target_number)
        lt.write_table(path, table)
    marker = f"<!-- wbs-issue-planning:{action}:{number}:{target_number} -->"
    body = gh.get_body(target_number)
    if marker not in body:
        heading = "統合した作業" if merge else "申し送り事項"
        transferred = content.strip()
        if not merge:
            transferred = "\n".join(
                line if line.lstrip().startswith("- [") else f"- [ ] {line}"
                for line in transferred.splitlines()
                if line.strip()
            )
        gh.edit_body(
            target_number,
            body.rstrip()
            + f"\n\n{marker}\n## {heading}（#{number}）\n\n"
            + transferred
            + "\n",
        )
    if f"{action}:commented" not in lt.flags(source["state"]):
        gh.comment(
            number, f"#{target_number} に{'統合' if merge else '申し送り'}します。"
        )
        lt.set_flag(source, "state", f"{action}:commented")
        source["moved_to"] = str(target_number)
        lt.write_table(path, table)
    if merge:
        # 元 Issue の子を統合先に移し、作業の親子関係を残す。
        for child in [r for r in table if r["parent_row_id"] == source["row_id"]]:
            if not child["issue_number"]:
                raise SystemExit("未起票の子があります。紐づけ表を確認してください")
            info = gh.issue_info(int(child["issue_number"]))
            if info is None:
                raise SystemExit(f"子 Issue #{child['issue_number']} を取得できません")
            if info["parent"] != target_number:
                gh.add_sub_issue(
                    target_number, int(child["issue_number"]), replace_parent=True
                )
            child["parent_row_id"] = target["row_id"]
            lt.write_table(path, table)
    info = gh.issue_info(number)
    if info is None:
        raise SystemExit("移動元 Issue を取得できません")
    if info["state"] == "open":
        gh.close_issue(number, "not planned" if merge else "completed")
    # 統合時だけ WBS キーを移す。申し送りでは元のキーを履歴として残す。
    if merge:
        if not source.get("moved_keys"):
            source["moved_keys"] = source["wbs_key"]
        lt.set_keys(
            target, list(dict.fromkeys(lt.keys_of(target) + lt.keys_of(source)))
        )
        lt.set_keys(source, [])
    lt.set_flag(source, "state", "merged" if merge else "handed_off")
    lt.set_flag(source, "state", pending_flag, on=False)
    source["moved_to"] = str(target_number)
    lt.write_table(path, table)
    if merge and target["project_item_id"]:
        start, end = lt.span(target, snaps)
        fields = cfg.get("project_fields", {})
        start_field = fields.get("start", "開始日")
        end_field = fields.get("end", "終了日")
        ref = gh.project(target["project"], [start_field, end_field], create=False)
        if ref is None:
            raise SystemExit("統合先の Project が見つかりません")
        gh.set_date(ref, target["project_item_id"], start_field, start)
        gh.set_date(ref, target["project_item_id"], end_field, end)
    print(f"#{number} から #{target_number} へ{'統合' if merge else '申し送り'}ました")


def _unlink(table: list[dict], path: Path, number: int) -> None:
    """WBS との自動同期を解除し、再起票防止のためキーの履歴を残す。"""
    row = _row_by_issue(table, number)
    lt.set_flag(row, "state", "unlinked")
    lt.write_table(path, table)
    print(f"#{number} の WBS との自動同期を解除しました")


def _reconcile(gh: Gh, table: list[dict], path: Path) -> list[int]:
    """GitHub の状態を照合し、取得できない Issue は確認対象として報告する。"""
    by_number = {r["issue_number"]: r for r in table if r["issue_number"]}
    missing = []
    for row in table:
        if not row["issue_number"]:
            continue
        # WBS に紐づかない人手作成 Issue は同期・確認通知の対象にしない。
        if row["kind"] == "external" and not lt.keys_of(row):
            continue
        number = int(row["issue_number"])
        info = gh.issue_info(number)
        if info is None:
            print(f"#{number} を取得できません。削除または権限を確認してください。")
            lt.set_flag(row, "state", "unavailable")
            lt.write_table(path, table)
            missing.append(number)
            continue
        lt.set_flag(row, "state", "unavailable", on=False)
        lt.set_flag(row, "state", "confirm:unavailable", on=False)
        # 閉じたとき、次の作業の案内の待ちにする（運用の開始前から閉じていたものは、対象にしない）
        was_closed = "closed" in lt.flags(row["state"])
        is_closed = info["state"] == "closed"
        lt.set_flag(row, "state", "closed", is_closed)
        if is_closed and not was_closed and not lt.has_state(row, lt.INACTIVE_STATES):
            lt.set_flag(row, "state", al.FLAG_FOLLOWUP_PENDING)
        row["title"] = info["title"]
        row["assignee"] = ";".join(info["assignees"])

        # 親付けがまだの行（起票のあと、親付けの前に止まった行）は、紐づけ表の親を書き換えない。
        # 付けるべき親が、次回の同期で親付けをするための手がかりになるため。
        if info["parent"] is None and "parented" not in lt.flags(row["steps"]):
            lt.write_table(path, table)
            continue
        parent = by_number.get(str(info["parent"])) if info["parent"] else None
        if info["parent"] and parent is None:
            parent = _target_row(
                gh, table, path, row, info["parent"], require_open=False
            )
            by_number[parent["issue_number"]] = parent
        row["parent_row_id"] = parent["row_id"] if parent else ""
        lt.write_table(path, table)
    print("GitHub の状態との照合を終えました")
    return missing


def _set_next_check(table: list[dict], path: Path, number: int, day: str) -> None:
    """計画の確認を次に出す日を、紐づけ表に記録する（その日までは、計画の確認を出さない）。

    Args:
        table: 紐づけ表。
        path: 紐づけ表のファイル。
        number: Issue 番号。
        day: 次に確認する日（YYYY-MM-DD 形式）。
    """
    row = _row_by_issue(table, number)
    if row["kind"] in lt.PARENT_KINDS:
        raise SystemExit("親 Issue には、次の確認日を記録できません")
    try:
        date.fromisoformat(day)
    except ValueError:
        raise SystemExit("日付は YYYY-MM-DD 形式で指定してください")
    row["next_check_date"] = day
    lt.write_table(path, table)
    print(f"#{number} の次の確認日を {day} にしました")


def _promote(gh: Gh, cfg: dict, table: list[dict], path: Path, number: int) -> None:
    """設計課題の子を、同じ Project の仕様課題の子へ付け替える（格上げ）。"""
    row = _row_by_issue(table, number)
    by_id = {r["row_id"]: r for r in table}
    parent = by_id.get(row["parent_row_id"])
    if parent is None or parent["kind"] != lt.KIND_DESIGN_PARENT:
        raise SystemExit(f"#{number} は設計課題の子ではありません")

    # 仕様課題の親（無ければ作る）
    spec_id = f"P:{row['project']}:spec"
    spec = by_id.get(spec_id)
    if spec is None:
        spec = {name: "" for name in lt.FIELDS}
        spec.update(
            row_id=spec_id,
            kind=lt.KIND_SPEC_PARENT,
            project=row["project"],
            title=lt.render_title(
                lt.KIND_SPEC_PARENT,
                cfg,
                {
                    "project": row["project"],
                    "project_base": lt.project_base(row["project"], cfg),
                },
            ),
        )
        table.append(spec)
    if not spec["issue_number"]:
        spec["issue_number"] = str(
            gh.create_issue(
                spec["title"], lt.parent_body(spec, cfg), label=lt.WBS_LABEL
            )
        )
        lt.set_flag(spec, "steps", "created")
        lt.write_table(path, table)

    # 付け替えと記録
    gh.add_sub_issue(int(spec["issue_number"]), number, replace_parent=True)
    row["parent_row_id"] = spec_id
    lt.write_table(path, table)
    print(
        f"#{number} を #{parent['issue_number']}（設計課題）から #{spec['issue_number']}（仕様課題）へ付け替えました"
    )


def _add_child(
    gh: Gh,
    cfg: dict,
    table: list[dict],
    path: Path,
    parent_number: int,
    title: str,
    body: str,
    assignee: str,
) -> None:
    """子 Issue を作り、親に付け、親と同じ Project に追加し、紐づけ表に記録する。"""
    parent = _row_by_issue(table, parent_number)

    # 起票と記録
    number = gh.create_issue(title, body, assignee, lt.WBS_LABEL)
    row = {name: "" for name in lt.FIELDS}
    row.update(
        row_id=f"C:{number}",
        kind=lt.KIND_CHILD,
        project=parent["project"],
        feature=parent["feature"],
        title=title,
        parent_row_id=parent["row_id"],
        assignee=assignee,
        issue_number=str(number),
        steps="created",
    )
    table.append(row)
    lt.write_table(path, table)

    # 親付けと Project への追加
    gh.add_sub_issue(parent_number, number)
    lt.set_flag(row, "steps", "parented")
    fields = cfg.get("project_fields", {})
    ref = gh.project(
        parent["project"],
        [fields.get("start", "開始日"), fields.get("end", "終了日")],
        create=False,
    )
    if ref is not None:
        row["project_item_id"] = gh.add_to_project(ref, number)
        lt.set_flag(row, "steps", "projected")
    lt.write_table(path, table)
    print(f"#{number} を #{parent_number} の子として作りました")


def _fetch_images(repo: str, number: int, out_dir: Path) -> list[Path]:
    """Issue の本文とコメントの画像を取得して保存する（読み取りのみ）。

    GitHub の添付画像は、認証が要るため、そのままでは取得できない。
    HTML 形式の本文に入っている、期限つきの URL を使うと、取得できる。
    """
    sources = [f"repos/{repo}/issues/{number}"]
    out = subprocess.run(
        [
            "gh",
            "api",
            "--paginate",
            f"repos/{repo}/issues/{number}/comments",
            "--jq",
            ".[].id",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if out.returncode != 0:
        raise SystemExit(f"コメントを取得できません：{out.stderr.strip()}")
    sources += [f"repos/{repo}/issues/comments/{cid}" for cid in out.stdout.split()]

    out_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for source in sources:
        res = subprocess.run(
            ["gh", "api", "-H", "Accept: application/vnd.github.full+json", source],
            capture_output=True,
        )
        if res.returncode != 0:
            raise SystemExit(f"取得できません：{source}")
        data = json.loads(res.stdout.decode("utf-8"))
        label = (
            "body" if source.endswith(f"/issues/{number}") else f"comment-{data['id']}"
        )
        for index, url in enumerate(
            re.findall(r'<img[^>]*\ssrc="([^"]+)"', data.get("body_html") or ""), 1
        ):
            path = out_dir / f"{label}-{index}.png"
            path.write_bytes(urllib.request.urlopen(url, timeout=30).read())
            saved.append(path)
    return saved


def _rename(gh: Gh, table: list[dict], path: Path, number: int, title: str) -> None:
    """Issue のタイトルを変え、紐づけ表の名称も合わせる。"""
    row = _row_by_issue(table, number)
    gh.edit_title(number, title)
    row["title"] = title
    lt.write_table(path, table)
    print(f"#{number} の名称を「{title}」に変えました")


def _add_parent(
    gh: Gh,
    cfg: dict,
    table: list[dict],
    path: Path,
    project: str,
    title: str,
    body: str,
) -> None:
    """機能の親 Issue を新しく作り、Project に追加し、紐づけ表に記録する。

    子の付け替え（move）で、新しい親として使う。
    """
    fields = cfg.get("project_fields", {})
    ref = gh.project(
        project,
        [fields.get("start", "開始日"), fields.get("end", "終了日")],
        create=False,
    )
    if ref is None:
        raise SystemExit(
            f"Project「{project}」が見つかりません。名前を確かめてください"
        )

    # 起票と記録
    number = gh.create_issue(title, body, "", lt.WBS_LABEL)
    row = {name: "" for name in lt.FIELDS}
    row.update(
        row_id=f"F:{project}:{title}",
        kind=lt.KIND_FEATURE_PARENT,
        project=project,
        feature=title,
        title=title,
        issue_number=str(number),
        steps="created",
    )
    table.append(row)
    lt.write_table(path, table)

    # Project への追加
    row["project_item_id"] = gh.add_to_project(ref, number)
    lt.set_flag(row, "steps", "projected")
    lt.write_table(path, table)
    print(f"機能の親 #{number}「{title}」を Project「{project}」に作りました")


def _renamed_row_id(row_id: str, old: str, new: str) -> str:
    """親の行 ID（例 F:<Project>:<機能>）の Project の部分を、新しい Project に替える。"""
    head, project, rest = row_id.split(":", 2)
    if project != old:
        raise SystemExit(f"行 ID `{row_id}` が、Project「{old}」のものではありません")
    return f"{head}:{new}:{rest}"


def _set_project(
    gh: Gh,
    cfg: dict,
    table: list[dict],
    path: Path,
    snaps: dict,
    number: int,
    project: str,
    reason: str,
) -> None:
    """Issue を別の Project に移す。WBS を直す前に、取り急ぎ Project を合わせるときに使う。

    機能の親・区分の親を指定したときは、その下の Issue をすべて一緒に移す。
    作業・課題を 1 件だけ指定したときは、移す先の Project にある、同じ機能の親（課題は設計課題・仕様課題の親）の下へ付け替える。
    Status と開始日・終了日は、移す先の Project に写してから、元の Project から外す（すでに外れていれば飛ばす）。
    移した Issue には、理由を書いたコメントを残す。
    """
    row = _row_by_issue(table, number)
    old = row["project"]
    if old == project:
        raise SystemExit(f"#{number} は、すでに Project「{project}」にあります")
    if row["kind"] in (lt.KIND_DESIGN_PARENT, lt.KIND_SPEC_PARENT):
        raise SystemExit("設計課題・仕様課題の親は、Project ごとにあるため、移せません")
    if row["kind"] not in lt.PARENT_KINDS and row["kind"] not in (
        lt.KIND_TASK,
        lt.KIND_ISSUE,
        lt.KIND_CHILD,
    ):
        raise SystemExit(f"#{number} は、この仕組みで起票した Issue ではないため、移せません")

    # 移す先・元の Project
    fields = cfg.get("project_fields", {})
    start_field, end_field = fields.get("start", "開始日"), fields.get("end", "終了日")
    new_ref = gh.project(project, [start_field, end_field], create=False)
    if new_ref is None:
        raise SystemExit(f"Project「{project}」が見つかりません。名前を確かめてください")
    old_ref = gh.project(old, [start_field, end_field], create=False)
    statuses = gh.project_statuses(old_ref) if old_ref else {}

    # 移す行（親なら、その下の行すべて）と、行 ID の付け替え
    by_id = {r["row_id"]: r for r in table}
    moving = [row]
    renamed: dict[str, str] = {}
    if row["kind"] in lt.PARENT_KINDS:
        for item in table:
            ancestor = by_id.get(item["parent_row_id"])
            while ancestor is not None and ancestor is not row:
                ancestor = by_id.get(ancestor["parent_row_id"])
            if ancestor is row:
                moving.append(item)
        for item in moving:
            if item["kind"] in lt.PARENT_KINDS:
                renamed[item["row_id"]] = _renamed_row_id(item["row_id"], old, project)
        clash = [new_id for new_id in renamed.values() if new_id in by_id]
        if clash:
            raise SystemExit(
                f"移す先に、同じ親の行（{'、'.join(clash)}）がすでにあります。"
                "子を 1 件ずつ set-project で移してください"
            )
        if row["parent_row_id"]:
            raise SystemExit(
                "上に親がある親は移せません。いちばん上の親を指定してください"
            )
        new_parent = None
    else:
        new_parent_id = _renamed_row_id(row["parent_row_id"], old, project)
        new_parent = by_id.get(new_parent_id)
        if new_parent is None or not new_parent["issue_number"]:
            raise SystemExit(
                f"移す先の Project に、親（`{new_parent_id}`）の Issue がありません。"
                "親ごと移すか、add-parent で親を作ってから移してください"
            )

    # Project の操作（移す先へ追加し、Status と日付を写し、元から外す）
    # 途中で止まっても、やり直せるように、紐づけ表とコメントは、すべて移したあとで書く
    new_item_ids: dict[str, str] = {}
    for item in moving:
        if not item["issue_number"] or not item["project_item_id"]:
            continue
        item_number = int(item["issue_number"])
        item_id = gh.add_to_project(new_ref, item_number)
        status = statuses.get(item_number, "")
        if status:
            gh.set_status(new_ref, item_id, status)
        if item["kind"] not in lt.PARENT_KINDS:
            start, end = lt.span(item, snaps)
            gh.set_date(new_ref, item_id, start_field, start)
            gh.set_date(new_ref, item_id, end_field, end)
        if old_ref is not None and not gh.remove_from_project(
            old_ref, item["project_item_id"]
        ):
            print(f"#{item_number} は、すでに Project「{old}」から外れていました")
        new_item_ids[item["row_id"]] = item_id
    if new_parent is not None:
        gh.add_sub_issue(int(new_parent["issue_number"]), number, replace_parent=True)

    # 紐づけ表（Project・項目 ID・親の行 ID と名称の付け替え）
    retitled: list[dict] = []
    for item in moving:
        item["project"] = project
        item["project_item_id"] = new_item_ids.get(item["row_id"], item["project_item_id"])
        if item["row_id"] in renamed and item["issue_number"]:
            values = {
                "project": old,
                "project_base": lt.project_base(old, cfg),
                "feature": item["feature"],
                "side": item["side"],
            }
            if item["title"] == lt.render_title(item["kind"], cfg, values):
                values.update(project=project, project_base=lt.project_base(project, cfg))
                item["title"] = lt.render_title(item["kind"], cfg, values)
                retitled.append(item)
    for item in table:
        if item["parent_row_id"] in renamed:
            item["parent_row_id"] = renamed[item["parent_row_id"]]
    for item in moving:
        if item["row_id"] in renamed:
            item["row_id"] = renamed[item["row_id"]]
    if new_parent is not None:
        row["parent_row_id"] = new_parent["row_id"]
    lt.write_table(path, table)

    # WBS の未修正の確認（前回の同期で読んだ WBS の Project が、移す先と違う行）
    stale = sorted(
        {
            snaps[key]["project"]
            for item in moving
            for key in lt.keys_of(item)
            if key in snaps and snaps[key]["project"] != project
        }
    )
    wbs_note = (
        f"前回の同期で読んだ WBS では、Project が「{'」「'.join(stale)}」のままです。"
        "WBS の Project（備考の優先など）も、合わせて直してください。\n"
        if stale
        else ""
    )

    # 名称の変更と、理由のコメント
    for item in retitled:
        gh.edit_title(int(item["issue_number"]), item["title"])
    for item in moving:
        if not item["issue_number"]:
            continue
        gh.comment(
            int(item["issue_number"]),
            f"Project を「{old}」から「{project}」に移しました。\n理由：{reason}\n{wbs_note}",
        )
        print(f"#{item['issue_number']} を Project「{project}」に移しました")


def _decide(
    path: Path, snaps: dict, key: str, action: str, value: str, reason: str
) -> None:
    """紐づけのルール（決定）を記録する。次回の同期から反映される。"""
    if snaps and key not in snaps:
        raise SystemExit(
            "指定の WBS キーが、前回取得した WBS にありません。キーを確かめてください"
        )
    try:
        dc.add_decision(path, key, action, value, reason)
    except ValueError as e:
        raise SystemExit(str(e)) from e
    print(f"決定を記録しました（{key}：{action}）。次回の同期から反映されます")


def _link(
    gh: Gh, cfg: dict, table: list[dict], path: Path, snaps: dict, number: int, key: str
) -> None:
    """WBS の行に、すでにある Issue を紐づける（新しい Issue は作らない）。"""
    snap = snaps.get(key)
    if snap is None:
        raise SystemExit(
            "指定の WBS キーが、前回取得した WBS にありません。キーを確かめてください"
        )
    if key in lt.key_index(table):
        raise SystemExit("その WBS キーは、すでに別の Issue に紐づいています")
    if not snap["project"]:
        raise SystemExit(
            "その WBS 行の Project が決まっていません。先に decide で Project を指定してください"
        )
    fields = cfg.get("project_fields", {})
    start_field, end_field = fields.get("start", "開始日"), fields.get("end", "終了日")
    ref = gh.project(snap["project"], [start_field, end_field], create=False)
    if ref is None:
        raise SystemExit(
            "その Project がありません。同期で Project を作ってから、紐づけてください"
        )

    # 既存 Issue の行（無ければ登録）に、WBS キーを付ける
    row = _target_row(
        gh, table, path, {"project": snap["project"]}, number, require_open=False
    )
    if row["kind"] in lt.PARENT_KINDS or lt.keys_of(row):
        raise SystemExit(
            "その Issue は親 Issue、またはすでに WBS キーを持っています（統合は merge を使います）"
        )
    lt.set_keys(row, [key])
    row.update(
        kind=snap["kind"],
        project=snap["project"],
        feature=snap["feature"],
        owner=snap["owner"],
        steps="created;parented;projected;dated;notified",
    )
    row["project_item_id"] = gh.add_to_project(ref, number)
    gh.set_date(ref, row["project_item_id"], start_field, snap["start"])
    gh.set_date(ref, row["project_item_id"], end_field, snap["end"])
    gh.ensure_label(lt.WBS_LABEL, lt.WBS_LABEL_DESCRIPTION)
    gh.add_label(number, lt.WBS_LABEL)
    lt.write_table(path, table)
    print(f"#{number} を WBS キー `{key}` に紐づけました（起票はしません）")


# 作業計画の要約コメントの目印（過去の要約を見分け、読む側が要約を探すのに使う）
PLAN_SUMMARY_MARKER = "<!-- wbs-plan-summary -->"


def _confirm_plan(
    gh: Gh,
    cfg: dict,
    table: list[dict],
    path: Path,
    number: int,
    on: bool,
    summary_file: Path | None = None,
    dry_run: bool = False,
) -> None:
    """作業計画の確定を記録する。

    確定時は、決定事項の要約と、最小化するコメントの一覧を、1 件のコメントで投稿する。
    そのうえで、確定前のコメントを最小化（折りたたみ）する。コメントの編集・削除はしない。
    確定の印は、Issue のラベルと紐づけ表の状態に残す。

    Args:
        gh: GitHub 操作。
        cfg: 設定。
        table: 紐づけ表。
        path: 紐づけ表の保存先。
        number: 対象の Issue 番号。
        on: True で確定、False で確定を取り消す。
        summary_file: 要約コメントの本文のファイル（確定時は必須）。
        dry_run: True なら何も書き込まず、投稿するコメントを表示する（確定時のみ）。
    """
    row = _row_by_issue(table, number)
    if row["kind"] in lt.PARENT_KINDS:
        raise SystemExit("親 Issue には、作業計画の確定を記録できません")
    label = cfg.get("handoff", {}).get("label", "plan:confirmed")

    # 取り消し：ラベルと状態だけを外す（最小化は戻さない）
    if not on:
        if summary_file or dry_run:
            raise SystemExit("--undo と一緒に、--summary-file・--dry-run は使えません")
        gh.remove_label(number, label)
        lt.set_flag(row, "state", "plan_confirmed", on=False)
        lt.write_table(path, table)
        print(f"#{number} の作業計画を未確定に戻しました（ラベル {label}）")
        return

    # 要約の読み込み
    if summary_file is None:
        raise SystemExit("確定には --summary-file（決定事項の要約）が必要です")
    summary = summary_file.read_text(encoding="utf-8").strip()
    if not summary:
        raise SystemExit("--summary-file の内容が空です")

    # 最小化の対象（確定前の、最小化されていないコメント）
    targets = [c for c in gh.issue_comments(number) if not c["isMinimized"]]

    # 要約と最小化の一覧の投稿
    body = f"{PLAN_SUMMARY_MARKER}\n{summary}"
    if targets:
        urls = "\n".join(f"- {c['url']}" for c in targets)
        body += f"\n\n作業計画の確定にあたり、次の {len(targets)} 件のコメントを最小化しました。\n{urls}"
    if dry_run:
        print(body)
        print("（--dry-run のため、何も書き込んでいません）")
        return
    gh.comment(number, body)

    # 確定の印
    gh.ensure_label(label, "作業計画が確定した Issue（担当者と AI が合意済み）")
    gh.add_label(number, label)
    lt.set_flag(row, "state", "plan_confirmed", on=True)
    lt.write_table(path, table)

    # 確定前のコメントの最小化（過去の要約は古いもの、それ以外は解決済みとする）
    for c in targets:
        outdated = c["body"].startswith(PLAN_SUMMARY_MARKER)
        gh.minimize_comment(c["id"], "OUTDATED" if outdated else "RESOLVED")
    print(
        f"#{number} の作業計画を確定しました（ラベル {label}、要約を投稿、{len(targets)} 件のコメントを最小化）"
    )


# 操作ごとの、権限を確認する Issue の引数名（主：その Issue の担当者だけが操作できる。相手：担当者が違えば合意が要る）
GUARDED = {
    "promote": ("issue", None),
    "set-body": ("issue", None),
    "move": ("issue", None),
    "rekey": ("issue", None),
    "pair": ("issue", "other"),
    "drop": ("issue", None),
    "merge": ("issue", "into"),
    "handoff": ("issue", "into"),
    "unlink": ("issue", None),
    "confirm-plan": ("issue", None),
    "set-next-check": ("issue", None),
    "link": ("issue", None),
    "add-child": ("parent", None),
    "rename": ("issue", None),
    "set-project": ("issue", None),
}


def _requester() -> str:
    """操作を依頼した人の GitHub アカウント。

    GitHub Actions では、実行環境が設定する値（コメントの投稿者、なければ起動した人）を使う。
    コメントの本文では決まらないので、文面で偽れない。
    手元では、ログイン中のアカウントを使う。
    """
    if os.environ.get("GITHUB_ACTIONS") == "true":
        event_path = os.environ.get("GITHUB_EVENT_PATH")
        if event_path and Path(event_path).exists():
            event = json.loads(Path(event_path).read_text(encoding="utf-8"))
            login = (event.get("comment") or {}).get("user", {}).get("login") or (
                event.get("sender") or {}
            ).get("login")
            if login:
                return login
        actor = os.environ.get("GITHUB_ACTOR")
        if actor:
            return actor
        raise SystemExit("依頼した人を特定できないため、操作できません")
    result = subprocess.run(
        ["gh", "api", "user", "--jq", ".login"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if result.returncode != 0 or not result.stdout.strip():
        raise SystemExit("ログイン中のアカウントを取得できないため、操作できません")
    return result.stdout.strip()


def _assignees(gh: Gh, number: int) -> list[str]:
    """Issue の、今の担当者（GitHub から取得する）。"""
    info = gh.issue_info(number)
    if info is None:
        raise SystemExit(
            f"#{number} を取得できません。Issue 番号とアクセス権限を確認してください"
        )
    return info["assignees"]


def _authorize(
    gh: Gh, requester: str, number: int, agreed: bool, other_number: int | None = None
) -> None:
    """担当者だけが操作できるようにする。

    - 担当者がいない Issue は、誰でも操作できる。
    - 依頼した人が、担当者でなければ、操作しない（担当者に依頼してもらう）。
    - 担当者が複数なら、合意済みの確認（--agreed）が要る。
    - 2つの Issue にまたがる操作で、相手の担当者が、依頼した人を含まなければ、合意済みの確認が要る。
    """
    owners = _assignees(gh, number)
    if owners:
        if requester not in owners:
            mention = "・".join(f"@{a}" for a in owners)
            raise SystemExit(
                f"#{number} の担当者は {mention} です。@{requester} は担当者ではないため、操作できません。"
                f"担当者に、依頼してもらってください"
            )
        if len(owners) > 1 and not agreed:
            raise SystemExit(
                f"#{number} には、担当者が複数（{'・'.join(f'@{a}' for a in owners)}）います。"
                "ほかの担当者と合意済みか、依頼した人に確認してください。合意済みなら、--agreed を付けて、もう一度実行します"
            )
    if other_number is not None:
        others = _assignees(gh, other_number)
        if others and requester not in others and not agreed:
            raise SystemExit(
                f"#{other_number} の担当者は {'・'.join(f'@{a}' for a in others)} です。"
                "相手の担当者と合意済みか、依頼した人に確認してください。合意済みなら、--agreed を付けて、もう一度実行します"
            )


def _ensure_status(cfg: dict, titles: list[str], apply: bool) -> None:
    """Project の Status の選択肢を、設定（projects.status_options）どおりにそろえる。

    足りない選択肢を足し、設定で指定した説明・色が違う選択肢は更新する。
    既存の選択肢は、id を保つ。--apply がなければ、予定を表示するだけ。

    Args:
        cfg: 設定。
        titles: 対象の Project の名前（接頭辞を含む正式な名前）。
        apply: True なら書き込む。
    """
    specs = cfg.get("projects", {}).get("status_options", [])
    if not specs:
        raise SystemExit("設定の projects.status_options がありません")
    gh = Gh(cfg["repository"], cfg["project_owner"])

    # Project ごとの確認と反映
    for title in titles:
        ref = gh.project(title, [], create=False)
        if ref is None:
            raise SystemExit(f"Project「{title}」がありません")
        added, updated = gh.ensure_status_options(ref, specs, apply)
        if not added and not updated:
            print(f"{title}: 変更はありません")
            continue
        verb = "しました" if apply else "する予定"
        parts = []
        if added:
            parts.append(f"追加{verb}: {', '.join(added)}")
        if updated:
            parts.append(f"説明・色を更新{verb}: {', '.join(updated)}")
        print(f"{title}: {' / '.join(parts)}" + ("" if apply else "（書き込むには --apply）"))


def main() -> None:
    """コマンドラインから実行する。"""
    parser = argparse.ArgumentParser(description="作業計画の具体化で使う操作")
    parser.add_argument(
        "--config", type=Path, required=True, help="設定ファイル（config.json）"
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="紐づけ表・スナップショットの置き場（専用のブランチを取り出した場所。省略時は設定の paths.data_dir）",
    )
    parser.add_argument(
        "--agreed",
        action="store_true",
        help="複数の担当者が絡む操作で、依頼した人が、ほかの担当者と合意済みと答えたときに付ける",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_show = sub.add_parser("show", help="紐づけの情報を表示する")
    p_show.add_argument("--issue", type=int, required=True)
    p_promote = sub.add_parser("promote", help="設計課題から仕様課題へ付け替える")
    p_promote.add_argument("--issue", type=int, required=True)
    p_child = sub.add_parser("add-child", help="子 Issue を作る")
    p_child.add_argument("--parent", type=int, required=True)
    p_child.add_argument("--title", required=True)
    p_child.add_argument("--body-file", type=Path, required=True)
    p_child.add_argument("--assignee", default="")
    p_body = sub.add_parser("set-body", help="本文を置き換える")
    p_body.add_argument("--issue", type=int, required=True)
    p_body.add_argument("--body-file", type=Path, required=True)
    p_move = sub.add_parser("move", help="Issue の親を付け替える")
    p_move.add_argument("--issue", type=int, required=True)
    p_move.add_argument("--parent", type=int, required=True)
    p_rekey = sub.add_parser("rekey", help="WBS キーを変更する")
    p_rekey.add_argument("--issue", type=int, required=True)
    p_rekey.add_argument("--old-key", required=True)
    p_rekey.add_argument("--new-key", required=True)
    p_pair = sub.add_parser("pair", help="2 件の Issue を合わせて対応する")
    p_pair.add_argument("--issue", type=int, required=True)
    p_pair.add_argument("--other", type=int, required=True)
    p_drop = sub.add_parser("drop", help="不要な Issue を対象外にする")
    p_drop.add_argument("--issue", type=int, required=True)
    p_drop.add_argument("--reason", required=True)
    for name in ("merge", "handoff"):
        p_transfer = sub.add_parser(name, help="別の Issue に統合または申し送る")
        p_transfer.add_argument("--issue", type=int, required=True)
        p_transfer.add_argument("--into", type=int, required=True)
        p_transfer.add_argument("--body-file", type=Path, required=True)
    p_unlink = sub.add_parser("unlink", help="WBS との自動同期を解除する")
    p_unlink.add_argument("--issue", type=int, required=True)
    sub.add_parser("reconcile", help="GitHub と紐づけ表を照合する")
    p_decide = sub.add_parser(
        "decide", help="紐づけのルール（対象外・対象・Project）を記録する"
    )
    p_decide.add_argument("--key", required=True)
    p_decide.add_argument("--action", required=True, choices=dc.ACTIONS)
    p_decide.add_argument("--value", default="")
    p_decide.add_argument("--reason", required=True)
    p_images = sub.add_parser(
        "fetch-images", help="Issue の本文・コメントの画像を取得して保存する"
    )
    p_images.add_argument("--issue", type=int, required=True)
    p_images.add_argument("--out", type=Path, required=True)
    p_rename = sub.add_parser("rename", help="Issue の名称を変える")
    p_rename.add_argument("--issue", type=int, required=True)
    p_rename.add_argument("--title", required=True)
    p_parent = sub.add_parser("add-parent", help="機能の親 Issue を新しく作る")
    p_parent.add_argument("--project", required=True)
    p_parent.add_argument("--title", required=True)
    p_parent.add_argument("--body-file", type=Path)
    p_link = sub.add_parser("link", help="WBS の行に、すでにある Issue を紐づける")
    p_link.add_argument("--issue", type=int, required=True)
    p_link.add_argument("--key", required=True)
    p_confirm = sub.add_parser("confirm-plan", help="作業計画の確定を記録する")
    p_confirm.add_argument("--issue", type=int, required=True)
    p_confirm.add_argument("--undo", action="store_true", help="確定を取り消す")
    p_confirm.add_argument(
        "--summary-file", type=Path, help="決定事項の要約コメントの本文（確定時は必須）"
    )
    p_confirm.add_argument(
        "--dry-run", action="store_true", help="書き込まず、投稿するコメントを表示する"
    )
    p_setp = sub.add_parser(
        "set-project", help="WBS を直す前に、取り急ぎ Issue の Project を付け替える"
    )
    p_setp.add_argument("--issue", type=int, required=True)
    p_setp.add_argument("--project", required=True, help="移す先の Project 名")
    p_setp.add_argument("--reason", required=True, help="移す理由（Issue のコメントに残す）")
    p_next = sub.add_parser(
        "set-next-check", help="計画の確認を、次に出す日を記録する"
    )
    p_next.add_argument("--issue", type=int, required=True)
    p_next.add_argument("--date", required=True, help="次に確認する日（YYYY-MM-DD 形式）")
    p_status = sub.add_parser(
        "ensure-status", help="Project の Status に、足りない選択肢を足す"
    )
    p_status.add_argument(
        "--project", action="append", required=True, help="対象の Project 名（複数可）"
    )
    p_status.add_argument(
        "--apply", action="store_true", help="書き込む（無ければ、予定の表示だけ）"
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    # 入力
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    # 画像の取得（読み取りのみ。紐づけ表は使わない）
    if args.command == "fetch-images":
        for path in _fetch_images(cfg["repository"], args.issue, args.out):
            print(path)
        return

    # Status の選択肢の追加（紐づけ表は使わない）
    if args.command == "ensure-status":
        _ensure_status(cfg, args.project, args.apply)
        return

    data = data_dir(cfg, args.data_dir)
    path = data / "link_table.csv"
    table = lt.read_table(path)

    # 権限の確認（担当者だけが操作できる）
    if args.command in GUARDED:
        primary, secondary = GUARDED[args.command]
        _authorize(
            Gh(cfg["repository"], cfg["project_owner"]),
            _requester(),
            getattr(args, primary),
            args.agreed,
            getattr(args, secondary) if secondary else None,
        )

    # 操作
    if args.command == "show":
        _show(table, read_snapshot(data / "wbs_snapshot.csv"), args.issue)
        return
    if args.command == "rekey":
        _rekey(table, path, args.issue, args.old_key, args.new_key)
        return
    if args.command == "unlink":
        _unlink(table, path, args.issue)
        return
    if args.command == "set-next-check":
        _set_next_check(table, path, args.issue, args.date)
        return
    if args.command == "decide":
        _decide(
            data / "decisions.csv",
            read_snapshot(data / "wbs_snapshot.csv"),
            args.key,
            args.action,
            args.value,
            args.reason,
        )
        return
    gh = Gh(cfg["repository"], cfg["project_owner"])
    if args.command == "move":
        _move(gh, table, path, args.issue, args.parent)
    elif args.command == "pair":
        _pair(gh, table, path, args.issue, args.other)
    elif args.command == "drop":
        _drop(gh, table, path, args.issue, args.reason)
    elif args.command in ("merge", "handoff"):
        _transfer(
            gh,
            cfg,
            table,
            path,
            read_snapshot(data / "wbs_snapshot.csv"),
            args.issue,
            args.into,
            args.body_file.read_text(encoding="utf-8"),
            args.command == "merge",
        )
    elif args.command == "reconcile":
        _reconcile(gh, table, path)
    elif args.command == "link":
        _link(
            gh,
            cfg,
            table,
            path,
            read_snapshot(data / "wbs_snapshot.csv"),
            args.issue,
            args.key,
        )
    elif args.command == "confirm-plan":
        _confirm_plan(
            gh,
            cfg,
            table,
            path,
            args.issue,
            not args.undo,
            args.summary_file,
            args.dry_run,
        )
    elif args.command == "set-project":
        _set_project(
            gh,
            cfg,
            table,
            path,
            read_snapshot(data / "wbs_snapshot.csv"),
            args.issue,
            args.project,
            args.reason,
        )
    elif args.command == "promote":
        _promote(gh, cfg, table, path, args.issue)
    elif args.command == "add-child":
        _add_child(
            gh,
            cfg,
            table,
            path,
            args.parent,
            args.title,
            args.body_file.read_text(encoding="utf-8"),
            args.assignee,
        )
    elif args.command == "rename":
        _rename(gh, table, path, args.issue, args.title)
    elif args.command == "add-parent":
        body = args.body_file.read_text(encoding="utf-8") if args.body_file else ""
        _add_parent(gh, cfg, table, path, args.project, args.title, body)
    elif args.command == "set-body":
        _row_by_issue(table, args.issue)
        gh.edit_body(args.issue, args.body_file.read_text(encoding="utf-8"))
        print(f"#{args.issue} の本文を置き換えました")


if __name__ == "__main__":
    main()
