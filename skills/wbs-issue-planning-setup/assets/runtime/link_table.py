"""紐づけ表（Issue 表）の読み書きと、起票する Issue の計画づくり。

Revision History:
    2026/11/30: 統合元の WBS キーと関連 Issue の履歴を記録する。
    2026/12/04: issue #697 WSS 永田道拓 継続監視の通知を記録するため、次の確認日と最後に通知した日の列を足した。

紐づけ表は Issue の階層を軸にした表で、1行が1つの Issue（予定を含む）に対応する。
WBS の行に対応する子 Issue の行は、WBS キーを持つ。

使い方（初期の紐づけ表を作る）:
    python link_table.py plan --config config.json [--snapshot wbs_snapshot.csv] [--out link_table.csv]
"""

import argparse
import csv
import json
import os
import re
import sys
import tempfile
from pathlib import Path

from wbs_analyze import data_dir, read_snapshot, work_dir

# 紐づけ表の列
FIELDS = [
    "row_id",
    "kind",
    "project",
    "feature",
    "title",
    "parent_row_id",
    "wbs_key",
    "owner",
    "assignee",
    "issue_number",
    "project_item_id",
    "steps",
    "state",
    "related",
    "moved_to",
    "moved_keys",
    "side",
    # 計画の確認を、次に出す日（YYYY-MM-DD 形式。空なら、すぐ出せる）
    "next_check_date",
    # 期限切れの通知を、最後に出した日（YYYY-MM-DD 形式）
    "last_notified_date",
]

# 1つの Issue に複数の WBS キーを持たせるときの区切り（統合したとき）
KEY_JOIN = " || "

# この仕組みが管理する Issue（紐づけ表にあるもの）に付けるラベル
WBS_LABEL = "wbs-issue"
WBS_LABEL_DESCRIPTION = "WBS の行から自動生成した Issue"

# 同期が、起票も更新もしない状態（作り直しを防ぐため、行と WBS キーは残す）
INACTIVE_STATES = {"dropped", "merged", "handed_off", "deleted", "unlinked"}

# 同期が、日付・担当の更新をしない状態（INACTIVE_STATES に、閉じられた Issue を足したもの）
NO_UPDATE_STATES = INACTIVE_STATES | {
    "closed",
    "unavailable",
    "drop_pending",
    "merge_pending",
    "handoff_pending",
}

# 種別：Project ごとの設計課題の親
KIND_DESIGN_PARENT = "design_parent"
# 種別：Project ごとの仕様課題の親
KIND_SPEC_PARENT = "spec_parent"
# 種別：機能の親
KIND_FEATURE_PARENT = "feature_parent"
# 種別：機能の中の区分（フロントエンド・バックエンドなど）の親（機能の親の子）
KIND_SIDE_PARENT = "side_parent"
# 種別：WBS の作業の行（機能の親、または区分の親の子）
KIND_TASK = "task"
# 種別：WBS の課題の行（設計課題・仕様課題の親の子）
KIND_ISSUE = "issue"
# 種別：対話で追加した子 Issue
KIND_CHILD = "child"

# 親の種別
PARENT_KINDS = (
    KIND_DESIGN_PARENT,
    KIND_SPEC_PARENT,
    KIND_FEATURE_PARENT,
    KIND_SIDE_PARENT,
)

# 既定のタイトルの様式
DEFAULT_TITLES = {
    KIND_DESIGN_PARENT: "設計課題（{project_base}）",
    KIND_SPEC_PARENT: "仕様課題（{project_base}）",
    KIND_FEATURE_PARENT: "{feature}（{project_base}）",
    KIND_SIDE_PARENT: "{side}：{feature}（{project_base}）",
    KIND_TASK: "{item}",
    KIND_ISSUE: "{item}",
}

# 親 Issue の本文
PARENT_BODIES = {
    KIND_DESIGN_PARENT: "{project} の設計課題をまとめる親 Issue です。\n具体的な課題は、この Issue の子 Issue にします。\n",
    KIND_SPEC_PARENT: "{project} の仕様課題（要仕様調整）をまとめる親 Issue です。\n設計課題のうち、仕様の調整が必要なものを、この Issue の子に付け替えます。\n",
    KIND_FEATURE_PARENT: "{project} の機能「{feature}」の作業をまとめる親 Issue です。\n作業は、この Issue の子 Issue にします。\n",
    KIND_SIDE_PARENT: "{project} の機能「{feature}」の{side}の作業をまとめる親 Issue です。\n作業は、この Issue の子 Issue にします。\n",
}


class _Blank(dict):
    """様式の差し込みで、無い名前を空文字にする辞書。"""

    def __missing__(self, key):
        """無い名前は空文字。"""
        return ""


def read_table(path: Path) -> list[dict]:
    """紐づけ表を読む。無ければ空。"""
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for name in FIELDS:
            row.setdefault(name, "")
    return rows


def write_table(path: Path, rows: list[dict]) -> None:
    """紐づけ表を UTF-8（BOM なし）・LF で書く。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False
        ) as f:
            temp_path = Path(f.name)
            writer = csv.DictWriter(
                f, fieldnames=FIELDS, lineterminator="\n", extrasaction="ignore"
            )
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def flags(value: str) -> set[str]:
    """`;` 区切りの値を集合にする。"""
    return {v for v in value.split(";") if v}


def set_flag(row: dict, column: str, flag: str, on: bool = True) -> None:
    """`;` 区切りの列に、印を付ける・外す。"""
    current = flags(row[column])
    current = current | {flag} if on else current - {flag}
    row[column] = ";".join(sorted(current))


def keys_of(row: dict) -> list[str]:
    """行の WBS キーの一覧（統合した Issue は複数）。"""
    return [k.strip() for k in row["wbs_key"].split(KEY_JOIN.strip()) if k.strip()]


def set_keys(row: dict, keys: list[str]) -> None:
    """行の WBS キーを設定する。"""
    row["wbs_key"] = KEY_JOIN.join(keys)


def key_index(table: list[dict]) -> dict[str, dict]:
    """WBS キーから行への対応（状態に関わらず、すべての行）。"""
    result = {}
    for row in table:
        for key in keys_of(row):
            if key in result:
                raise ValueError(f"WBS キーが紐づけ表に重複しています: {key}")
            result[key] = row
    return result


def has_state(row: dict, states: set[str]) -> bool:
    """行の状態に、指定の印のどれかが付いているか。"""
    return bool(flags(row["state"]) & states)


def span(row: dict, snaps: dict[str, dict]) -> tuple[str, str]:
    """行の WBS キーすべての、最も早い開始と最も遅い終了（日付は YYYY-MM-DD 形式の文字列）。"""
    found = [snaps[k] for k in keys_of(row) if k in snaps]
    starts = [s["start"] for s in found if s["start"]]
    ends = [s["end"] for s in found if s["end"]]
    return (min(starts) if starts else "", max(ends) if ends else "")


def project_base(project: str, cfg: dict) -> str:
    """接頭辞を除いた Project 名。"""
    prefix = cfg.get("projects", {}).get("prefix", "")
    return project[len(prefix) :] if prefix and project.startswith(prefix) else project


def _level_name(snap: dict, cfg: dict, level_key: str, names_key: str) -> str:
    """階層（設定の issues.<level_key>、1始まり）の値を、表示名（issues.<names_key>）に直して返す。"""
    issues = cfg.get("issues", {})
    level = issues.get(level_key)
    if not level:
        return ""
    levels = snap["levels"].split("｜") if snap["levels"] else []
    value = levels[level - 1] if 0 < level <= len(levels) else ""
    return issues.get(names_key, {}).get(value, value)


def stage_name(snap: dict, cfg: dict) -> str:
    """工程（設計・実装など）の表示名。設定が無ければ空。"""
    return _level_name(snap, cfg, "stage_level", "stage_names")


def side_name(snap: dict, cfg: dict) -> str:
    """区分（フロントエンド・バックエンドなど）の表示名。設定が無ければ空。"""
    return _level_name(snap, cfg, "side_level", "side_names")


def render_title(kind: str, cfg: dict, values: dict) -> str:
    """種別の様式で、タイトルを作る。工程を設定していれば、作業の既定は「【工程】項目」。"""
    default = DEFAULT_TITLES.get(kind, "{item}")
    if kind == KIND_TASK and cfg.get("issues", {}).get("stage_level"):
        default = "【{stage}】{item}"
    if cfg.get("issues", {}).get("side_first"):
        # 区分を最上位に置くときは、区分の親は「区分（Project）」、機能の親は「機能（区分／Project）」
        if kind == KIND_SIDE_PARENT:
            default = "{side}（{project_base}）"
        elif kind == KIND_FEATURE_PARENT and values.get("side"):
            default = "{feature}（{side}／{project_base}）"
    template = cfg.get("issues", {}).get("titles", {}).get(kind, default)
    return template.format_map(_Blank(values))


def snapshot_values(snap: dict, cfg: dict) -> dict:
    """スナップショットの1行から、様式に差し込む値を作る。"""
    levels = snap["levels"].split("｜") if snap["levels"] else []
    values = {f"level{i + 1}": v for i, v in enumerate(levels)}
    values.update(
        item=snap["item"],
        project=snap["project"],
        project_base=project_base(snap["project"], cfg),
        feature=snap["feature"],
        levels=" ＞ ".join(v for v in levels if v),
        stage=stage_name(snap, cfg),
        side=side_name(snap, cfg),
    )
    return values


def parent_body(row: dict, cfg: dict) -> str:
    """親 Issue の本文を作る。"""
    values = {
        "project": row["project"],
        "project_base": project_base(row["project"], cfg),
        "feature": row["feature"],
        "side": row.get("side", ""),
    }
    # 区分の親を最上位に置くときの、区分の親の本文
    if row["kind"] == KIND_SIDE_PARENT and not row["feature"]:
        return "{project} の{side}の作業をまとめる親 Issue です。\n機能ごとの親 Issue を、この Issue の子にします。\n".format_map(
            _Blank(values)
        )
    return PARENT_BODIES[row["kind"]].format_map(_Blank(values))


def child_body(snap: dict, cfg: dict) -> str:
    """WBS の行に対応する Issue の本文を作る。"""
    levels = " ＞ ".join(v for v in snap["levels"].split("｜") if v)
    remark = snap["remark"].replace("\n", "<br/>") or "（なし）"
    lines = [
        "WBS から起票した Issue です。",
        "作業内容・範囲・完了条件は、担当者と AI の対話で具体化します。",
        "",
        "| 項目 | 値 |",
        "| --- | --- |",
        f"| WBS キー | `{snap['wbs_key']}` |",
        f"| 階層 | {levels or '（なし）'} |",
        f"| 項目 | {snap['item']} |",
        f"| 担当（WBS） | {snap['owner'] or '（空欄）'} |",
        f"| ステータス（WBS） | {snap['status'] or '（空欄）'} |",
        f"| 開始 | {snap['start'] or '（未定）'} |",
        f"| 終了 | {snap['end'] or '（未定）'} |",
        f"| 備考 | {remark} |",
        "",
    ]
    # 工程・区分を設定していれば、表に足す
    item_line = f"| 項目 | {snap['item']} |"
    for label, value in (
        ("区分", side_name(snap, cfg)),
        ("工程", stage_name(snap, cfg)),
    ):
        if value:
            lines.insert(lines.index(item_line) + 1, f"| {label} | {value} |")
    # WBS に Backlog 課題キーがある場合、内容を取得せずリンクだけを載せる。
    tracker = cfg.get("issue_tracker", {})
    if tracker.get("system", "").lower() == "backlog":
        domain = tracker.get("server", {}).get("env", {}).get("BACKLOG_DOMAIN", "")
        projects = tracker.get("projects", [])
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", domain) or not projects:
            raise ValueError("Backlog のドメインと対象 Project キーを確認してください")
        if any(not re.fullmatch(r"[A-Z][A-Z0-9_]*", project) for project in projects):
            raise ValueError("Backlog の対象 Project キーの形式が不正です")
        # 階層（小項目など）・項目・備考の、複数行のセルを含む全文から探す
        text = "\n".join([snap.get("levels", ""), snap["item"], snap["remark"]])
        pattern = (
            r"(?<![A-Za-z0-9_])("
            + "|".join(re.escape(project) for project in projects)
            + r")-[1-9][0-9]*(?![A-Za-z0-9_])"
        )
        keys = list(
            dict.fromkeys(match.group(0) for match in re.finditer(pattern, text))
        )
        # 番号だけでも Backlog と明記され、対象 Project が一つなら特定できる。
        if len(projects) == 1:
            numbers = re.findall(r"(?i)\bbacklog\s*(?:#|No\.?\s*)([1-9][0-9]*)\b", text)
            keys = list(
                dict.fromkeys(keys + [f"{projects[0]}-{number}" for number in numbers])
            )
        if keys:
            lines.extend(["## 関連する Backlog 課題", ""])
            lines.extend(f"- [{key}](https://{domain}/view/{key})" for key in keys)
            lines.append("")
    return "\n".join(lines)


def _parent_row_id(
    kind: str, project: str, feature: str = "", side: str = "", side_first: bool = False
) -> str:
    """親の行の ID。区分を最上位に置く（side_first）ときは、機能の ID にも区分を含める。"""
    if kind == KIND_SIDE_PARENT:
        return f"S:{project}:{side}" if side_first else f"S:{project}:{feature}:{side}"
    if kind == KIND_FEATURE_PARENT:
        return (
            f"F:{project}:{side}:{feature}"
            if side_first and side
            else f"F:{project}:{feature}"
        )
    return f"P:{project}:{'design' if kind == KIND_DESIGN_PARENT else 'spec'}"


def plan(table: list[dict], targets: list[dict], cfg: dict) -> list[str]:
    """対象の WBS 行のうち、紐づけ表に無いものの行を、親を含めて足す。

    Args:
        table: 紐づけ表（この関数の中で行を足す）。
        targets: 対象のスナップショットの行。
        cfg: 設定。
    Returns:
        足した行の row_id の一覧。
    """
    by_id = {r["row_id"]: r for r in table}
    by_key = key_index(table)
    added: list[str] = []
    side_first = bool(cfg.get("issues", {}).get("side_first"))

    def _add(row: dict) -> None:
        """行を足す。"""
        full = {name: "" for name in FIELDS}
        full.update(row)
        table.append(full)
        by_id[full["row_id"]] = full
        added.append(full["row_id"])

    def _ensure_parent(
        kind: str,
        project: str,
        feature: str = "",
        side: str = "",
        parent_row_id: str = "",
    ) -> str:
        """親の行が無ければ足し、その row_id を返す。"""
        row_id = _parent_row_id(kind, project, feature, side, side_first)
        if row_id not in by_id:
            values = {
                "project": project,
                "project_base": project_base(project, cfg),
                "feature": feature,
                "side": side,
            }
            _add(
                {
                    "row_id": row_id,
                    "kind": kind,
                    "project": project,
                    "feature": feature,
                    "side": side,
                    "parent_row_id": parent_row_id,
                    "title": render_title(kind, cfg, values),
                }
            )
        return row_id

    for snap in targets:
        # すでにある行は足さない
        if snap["wbs_key"] in by_key:
            continue

        # Project ごとの設計課題・仕様課題の親は、常に用意する
        project = snap["project"]
        design_id = _ensure_parent(KIND_DESIGN_PARENT, project)
        _ensure_parent(KIND_SPEC_PARENT, project)

        # 親の決定（課題は設計課題の親、作業は機能の親）
        kind = snap["kind"]
        if kind == KIND_ISSUE:
            parent_id = design_id
        else:
            side = side_name(snap, cfg)
            if side and side_first:
                # 区分の親を最上位に置く：区分の親 → 機能の親 → 子
                side_id = _ensure_parent(KIND_SIDE_PARENT, project, "", side)
                parent_id = _ensure_parent(
                    KIND_FEATURE_PARENT, project, snap["feature"], side, side_id
                )
            else:
                parent_id = _ensure_parent(
                    KIND_FEATURE_PARENT, project, snap["feature"]
                )
                # 区分を設定していれば、機能の親の下に、区分の親を置く：機能の親 → 区分の親 → 子
                if side:
                    parent_id = _ensure_parent(
                        KIND_SIDE_PARENT, project, snap["feature"], side, parent_id
                    )

        # 子の行
        state = set()
        if not snap["account"]:
            state.add("unassigned")
        if not snap["status"]:
            state.add("status_blank")
        _add(
            {
                "row_id": f"W:{snap['wbs_key']}",
                "kind": kind,
                "project": project,
                "feature": snap["feature"] if kind == KIND_TASK else "",
                "title": render_title(kind, cfg, snapshot_values(snap, cfg)),
                "parent_row_id": parent_id,
                "wbs_key": snap["wbs_key"],
                "owner": snap["owner"],
                "assignee": snap["account"],
                "state": ";".join(sorted(state)),
            }
        )
        by_key[snap["wbs_key"]] = by_id[f"W:{snap['wbs_key']}"]
    return added


def main() -> None:
    """コマンドラインから実行する。"""
    parser = argparse.ArgumentParser(description="紐づけ表を作る")
    parser.add_argument(
        "command", choices=["plan"], help="plan：対象の WBS 行から初期の紐づけ表を作る"
    )
    parser.add_argument(
        "--config", type=Path, required=True, help="設定ファイル（config.json）"
    )
    parser.add_argument(
        "--snapshot",
        type=Path,
        help="WBS スナップショット（省略時は作業途中の置き場の中）",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="紐づけ表の置き場（省略時は設定の paths.data_dir）",
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    # 入力
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    snapshot = read_snapshot(args.snapshot or work_dir(cfg) / "wbs_snapshot.csv")
    out = data_dir(cfg, args.data_dir) / "link_table.csv"
    table = read_table(out)

    # 計画
    targets = [s for s in snapshot.values() if s["target"] == "1"]
    added = plan(table, targets, cfg)
    write_table(out, table)

    # 概要
    kinds: dict[str, int] = {}
    for row_id in added:
        kind = next(r["kind"] for r in table if r["row_id"] == row_id)
        kinds[kind] = kinds.get(kind, 0) + 1
    print(f"紐づけ表: {out}")
    print(f"追加した行: {len(added)} {json.dumps(kinds, ensure_ascii=False)}")
    print(
        f"全体の行: {len(table)}（Issue 番号あり {sum(1 for r in table if r['issue_number'])}）"
    )


if __name__ == "__main__":
    main()
