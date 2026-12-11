"""紐づけ済み Issue の完了と Google スプレッドシートの差を通知する。"""

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import quote

from gh_client import Gh
from link_table import NO_UPDATE_STATES, keys_of, read_table
from wbs_analyze import analyze, data_dir

SCOPE = "https://www.googleapis.com/auth/spreadsheets"
PREFIX = "【進捗管理AI】"


def candidates(judged, table, completed, issue_number=None):
    """一意な ID の WBS 行と、有効な紐づけだけを候補にする。"""
    rows = [j.row for j in judged]
    target_keys = {j.row.key for j in judged if j.target}
    counts = Counter(row.key for row in rows)
    links = {}
    for link in table:
        if link.get("kind") not in {"task", "issue"} or not link.get("issue_number"):
            continue
        if set(link.get("state", "").split(";")) & (NO_UPDATE_STATES - {"closed"}):
            continue
        number = int(link["issue_number"])
        if issue_number is not None and number != issue_number:
            continue
        for key in keys_of(link):
            links.setdefault(key, []).append(number)
    return [
        (row, links[row.key][0])
        for row in rows
        if row.wbs_id and row.key in target_keys and counts[row.key] == 1 and len(links.get(row.key, [])) == 1
        and row.status not in completed
    ]


def already_open(threads, anchors, sheet_id, row_index, col_index, marker):
    """同じセル・Issue の未解決コメントがあれば再投稿しない。"""
    for thread in threads:
        anchor = anchors.get(thread.get("anchorId"), {})
        cell = anchor.get("range", {})
        post = thread.get("headPost", {})
        if (thread.get("status") == "OPEN" and marker in post.get("content", "")
                and cell.get("sheetId") == sheet_id
                and cell.get("startRowIndex") == row_index
                and cell.get("startColumnIndex") == col_index):
            return True
    return False


def request(session, method, url, **kwargs):
    response = session.request(method, url, timeout=60, **kwargs)
    response.raise_for_status()
    return response.json()


def run(cfg, data, *, issue_number=None, dry_run=False):
    settings = cfg.get("wbs_comments", {})
    if not settings.get("enabled", False):
        print("WBS コメント機能は無効です。")
        return
    sheet_id = settings["spreadsheet_id"]
    if not cfg["wbs"].get("fetch_command"):
        raise ValueError("WBS の取得コマンドが必要です。")
    subprocess.run(cfg["wbs"]["fetch_command"], shell=True, check=True)
    layout, judged, _ = analyze(Path(cfg["wbs"]["xlsx_path"]), cfg)
    if not layout.id_col:
        raise ValueError("セルの誤認を防ぐため、WBS の項目 ID 列が必要です。")
    table = read_table(data / "link_table.csv")
    options = candidates(judged, table, set(settings.get("completed_statuses", ["完了"])), issue_number)
    if not options:
        print("確認対象はありません。")
        return

    import google.auth
    from google.auth.transport.requests import AuthorizedSession

    creds, _ = google.auth.default(scopes=[SCOPE])
    session = AuthorizedSession(creds)
    base = f"https://sheets.googleapis.com/v4/spreadsheets/{quote(sheet_id, safe='')}"
    metadata = request(session, "GET", base, params={
        "commentsViewMode": "COMMENTS_VIEW_MODE_INCLUDED",
        "fields": "comments(commentId,anchorId,status,headPost(content)),sheets(properties(sheetId,title),commentAnchors)",
    })
    sheets = [s for s in metadata.get("sheets", []) if s["properties"]["title"] == cfg["wbs"]["sheet"]]
    if len(sheets) != 1:
        raise ValueError("WBS のシートを一意に特定できません。")
    sheet = sheets[0]
    numeric_id = sheet["properties"]["sheetId"]
    anchors = {a["anchorId"]: a for a in sheet.get("commentAnchors", [])}
    threads = metadata.get("comments", [])
    gh = Gh(cfg["repository"], cfg["project_owner"])
    from openpyxl.utils import get_column_letter

    name = "'" + cfg["wbs"]["sheet"].replace("'", "''") + "'"
    for row, number in options:
        issue = gh.issue_info(number)
        if not issue or issue.get("state") != "closed" or issue.get("state_reason") != "completed":
            continue
        marker = f"{PREFIX} [WBS:{row.key} Issue:#{number}]"
        if already_open(threads, anchors, numeric_id, row.row_no - 1, layout.status_col - 1, marker):
            continue
        id_cell = f"{get_column_letter(layout.id_col)}{row.row_no}"
        status_cell = f"{get_column_letter(layout.status_col)}{row.row_no}"
        ranges = [f"{name}!{id_cell}", f"{name}!{status_cell}"]
        live = request(session, "GET", base + "/values:batchGet", params={"ranges": ranges})
        values = [r.get("values", [[]]) for r in live["valueRanges"]]
        current_id = str(values[0][0][0]) if values[0] and values[0][0] else ""
        current_status = str(values[1][0][0]) if values[1] and values[1][0] else ""
        if current_id != row.wbs_id or current_status != row.status:
            raise ValueError(f"WBS の {row.row_no} 行が取得後に変更されたため、コメントを停止しました。")
        content = (f"{marker}\n対応する Issue #{number} は完了していますが、"
                   f"WBS は「{current_status or '空欄'}」です。\n"
                   f"この作業は完了に変更できますか？\n{gh.issue_url(number)}")
        print(f"{cfg['wbs']['sheet']}!{status_cell}: #{number} の確認コメント")
        if dry_run:
            continue
        result = request(session, "POST", base + ":batchUpdate", json={"requests": [{
            "insertComment": {"content": content, "coordinate": {
                "sheetId": numeric_id, "rowIndex": row.row_no - 1, "columnIndex": layout.status_col - 1,
            }},
        }]})
        if result.get("commentUpdateState") != "ALL_SAVED" or not result.get("replies", [{}])[0].get("insertComment"):
            raise RuntimeError("WBS コメントの保存を確認できません。")


def main():
    parser = argparse.ArgumentParser(description="WBS の進捗確認コメント")
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--issue-number", type=int)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    run(cfg, data_dir(cfg, args.data_dir), issue_number=args.issue_number, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
