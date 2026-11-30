"""作業計画の具体化（対話）で、AI が使う決まった操作。

Revision History:
    2026/11/30: Issue の構成変更と紐づけの操作を追加した。

Issue と紐づけ表を、必ず同時に更新するために、操作をこのコマンドにまとめる。

使い方:
    python wbs_issue.py --config config.json show --issue 123
    python wbs_issue.py --config config.json promote --issue 123
    python wbs_issue.py --config config.json add-child --parent 123 --title "..." --body-file body.md [--assignee login]
    python wbs_issue.py --config config.json set-body --issue 123 --body-file body.md
"""

import argparse
import json
import sys
from pathlib import Path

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


def _target_row(gh: Gh, table: list[dict], path: Path, source: dict, number: int,
                require_open: bool = True) -> dict:
    """管理対象外の既存 Issue は、関連先として紐づけ表に登録する。"""
    for row in table:
        if row["issue_number"] == str(number):
            return row
    info = gh.issue_info(number)
    if info is None:
        raise SystemExit(f"#{number} を取得できません。Issue 番号とアクセス権限を確認してください")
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


def _move(gh: Gh, table: list[dict], path: Path, number: int, parent_number: int) -> None:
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


def _rekey(table: list[dict], path: Path, number: int, old_key: str, new_key: str) -> None:
    """管理対象 Issue の WBS キーを、重複しない新しいキーに変更する。"""
    row = _row_by_issue(table, number)
    keys = lt.keys_of(row)
    if old_key not in keys:
        raise SystemExit("指定された旧キーは Issue に紐づいていません")
    if not new_key.strip() or lt.KEY_JOIN.strip() in new_key or new_key in lt.key_index(table):
        raise SystemExit("新しいキーが空、区切り文字を含む、またはすでに紐づけ表に存在します")
    lt.set_keys(row, [new_key if key == old_key else key for key in keys])
    for source in table:
        moved = source.get("moved_keys", "")
        if moved and source.get("moved_to") == str(number):
            source["moved_keys"] = lt.KEY_JOIN.join(
                new_key if key == old_key else key for key in moved.split(lt.KEY_JOIN)
            )
    lt.write_table(path, table)
    print(f"#{number} の WBS キーを変更しました")


def _pair(gh: Gh, table: list[dict], path: Path, number: int, other_number: int) -> None:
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
            gh.comment(int(source["issue_number"]), f"#{target_number} と合わせて対応します。")
            lt.set_flag(source, "state", flag)
            lt.set_flag(source, "related", target_number)
            lt.write_table(path, table)
    print(f"#{number} と #{other_number} を関連付けました")


def _drop(gh: Gh, table: list[dict], path: Path, number: int, reason: str) -> None:
    """不要な Issue を計画しない理由付きで閉じ、再起票を防ぐ印を残す。"""
    row = _row_by_issue(table, number)
    if not reason.strip():
        raise SystemExit("対象外にする理由を指定してください")
    if lt.has_state(row, {"merged", "handed_off", "unlinked", "merge_pending", "handoff_pending"}):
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


def _transfer(gh: Gh, cfg: dict, table: list[dict], path: Path, snaps: dict,
              number: int, target_number: int, content: str, merge: bool) -> None:
    """合意された内容を別 Issue に移し、元 Issue を閉じる。"""
    source = _row_by_issue(table, number)
    if number == target_number:
        raise SystemExit("同じ Issue には移せません")
    if not content.strip():
        raise SystemExit("移す内容を指定してください")
    incompatible = {"dropped", "unlinked", "drop_pending"}
    incompatible |= {"handed_off", "handoff_pending"} if merge else {"merged", "merge_pending"}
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
    if merge and any(key not in snaps for key in lt.keys_of(source) + lt.keys_of(target)):
        raise SystemExit("統合対象の WBS 行がスナップショットにありません。先に内容を確認してください")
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
                for line in transferred.splitlines() if line.strip()
            )
        gh.edit_body(target_number, body.rstrip() + f"\n\n{marker}\n## {heading}（#{number}）\n\n" + transferred + "\n")
    if f"{action}:commented" not in lt.flags(source["state"]):
        gh.comment(number, f"#{target_number} に{'統合' if merge else '申し送り'}します。")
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
                gh.add_sub_issue(target_number, int(child["issue_number"]), replace_parent=True)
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
        lt.set_keys(target, list(dict.fromkeys(lt.keys_of(target) + lt.keys_of(source))))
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
        lt.set_flag(row, "state", "closed", info["state"] == "closed")
        row["title"] = info["title"]
        row["assignee"] = ";".join(info["assignees"])
        parent = by_number.get(str(info["parent"])) if info["parent"] else None
        if info["parent"] and parent is None:
            parent = _target_row(gh, table, path, row, info["parent"], require_open=False)
            by_number[parent["issue_number"]] = parent
        row["parent_row_id"] = parent["row_id"] if parent else ""
        lt.write_table(path, table)
    print("GitHub の状態との照合を終えました")
    return missing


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
            gh.create_issue(spec["title"], lt.parent_body(spec, cfg))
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
    number = gh.create_issue(title, body, assignee)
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
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    # 入力
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    data = data_dir(cfg, args.data_dir)
    path = data / "link_table.csv"
    table = lt.read_table(path)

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
    gh = Gh(cfg["repository"], cfg["project_owner"])
    if args.command == "move":
        _move(gh, table, path, args.issue, args.parent)
    elif args.command == "pair":
        _pair(gh, table, path, args.issue, args.other)
    elif args.command == "drop":
        _drop(gh, table, path, args.issue, args.reason)
    elif args.command in ("merge", "handoff"):
        _transfer(gh, cfg, table, path, read_snapshot(data / "wbs_snapshot.csv"),
                  args.issue, args.into, args.body_file.read_text(encoding="utf-8"),
                  args.command == "merge")
    elif args.command == "reconcile":
        _reconcile(gh, table, path)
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
    elif args.command == "set-body":
        _row_by_issue(table, args.issue)
        gh.edit_body(args.issue, args.body_file.read_text(encoding="utf-8"))
        print(f"#{args.issue} の本文を置き換えました")


if __name__ == "__main__":
    main()
