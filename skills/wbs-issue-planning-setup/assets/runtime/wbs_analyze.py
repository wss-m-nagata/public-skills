"""WBS（ガントチャート形式の Excel）を読み、Issue 化の対象を判定する。

見出しの文字と結合セルから、見出し行・列の役割・階層・データ範囲を特定する。
対象・対象外の判定、Project と機能の割り当て、担当者の紐づけは、設定ファイル（config.json）に従う。
結果は WBS スナップショット（CSV）、指摘一覧（CSV）、概要（テキスト）として書き出す。

使い方:
    python wbs_analyze.py --config config.json --xlsx wbs.xlsx --out <出力先>
    python wbs_analyze.py --xlsx wbs.xlsx --sheet WBS --dump-head 12
    python wbs_analyze.py --config config.json --xlsx wbs.xlsx --profile

Revision History:
    2026/12/08: issue #698 WSS 永田道拓 指定した階層の空欄は、上の行の値を引き継がないようにした（設定 wbs.no_inherit_levels）。
"""

import argparse
import csv
import datetime
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import openpyxl
from openpyxl.cell.rich_text import CellRichText
from openpyxl.utils import get_column_letter

# 階層の値を連結するときの区切り（WBS キーに使う）
KEY_SEPARATOR = "｜"

# すでに Issue 番号がある行の対象外の理由（同期で、番号の書き戻しの判定にも使う）
REASON_ISSUE_NUMBER = "すでに Issue 番号がある"

# 見出しを探す最大の行数
HEADER_SEARCH_MAX_ROW = 30

# 文字列の日付（YYYY/M/D、YYYY-M-D、YYYY.M.D。後ろの時刻や曜日は無視する）
DATE_TEXT = re.compile(r"^(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})")

# 種別：作業（機能の親の子になる）
KIND_TASK = "task"

# 種別：課題（設計課題の親の子になる）
KIND_ISSUE = "issue"


@dataclass
class Layout:
    """WBS シートの構成（見出しから特定した列・行の位置）。"""

    # 階層の見出しの先頭行
    header_row: int
    # 見出しの最終行（結合セルの下端）
    header_end_row: int
    # 階層の列（左から順。最後の列が項目）
    level_cols: list[int]
    # 項目 ID の列（無ければ None）
    id_col: int | None
    # Project の区分の列（無ければ None）
    project_col: int | None
    # 備考の列
    remark_col: int
    # 担当の列
    owner_col: int
    # ステータスの列
    status_col: int
    # 開始日の列
    start_col: int
    # レビュー日の列（無ければ None）
    review_col: int | None
    # 終了日の列
    end_col: int
    # ガントチャートの最初の列
    gantt_first_col: int
    # データの最初の行
    data_first_row: int
    # データの最後の行
    data_last_row: int
    # 区切りの行の目印（例：「■」。無ければ空。区切りの行は最上位の階層として読む）
    section_prefix: str = ""


@dataclass
class WbsRow:
    """WBS の1行（階層の空欄は上の値で埋めた後の値）。"""

    # シート上の行番号
    row_no: int
    # 階層の値（左から順。最後が項目）
    levels: list[str | None]
    # 階層の値が数値だったか（levels と同じ並び）
    numeric_levels: list[bool]
    # 階層の空欄を、上の行の値で埋めたか
    inherited: bool
    # 項目 ID（ID 列が無ければ None）
    wbs_id: str | None
    # Project の区分の列の値（列が無ければ空）
    project_value: str
    # 備考
    remark: str
    # 担当の値
    owner: str
    # ステータス
    status: str
    # 開始日
    start: datetime.date | None
    # レビュー日
    review: datetime.date | None
    # 終了日
    end: datetime.date | None

    @property
    def key(self) -> str:
        """WBS キー（ID があれば ID、無ければ階層の値を連結した文字列）。"""
        if self.wbs_id:
            return self.wbs_id
        return KEY_SEPARATOR.join("" if v is None else v for v in self.levels)


@dataclass
class Judged:
    """判定済みの WBS の1行。"""

    # 元の行
    row: WbsRow
    # 対象か
    target: bool
    # 対象外の理由
    reasons: list[str] = field(default_factory=list)
    # 備考から取り出した区分（例：優先）
    priority: str = ""
    # 割り当てた Project 名（接頭辞つき）
    project: str = ""
    # 割り当てた機能名
    feature: str = ""
    # 種別（task または issue）
    kind: str = KIND_TASK
    # 担当者の GitHub アカウント（未アサインなら空）
    account: str = ""
    # 指摘（推奨様式との差分など）
    findings: list[str] = field(default_factory=list)


def load_config(path: Path) -> dict:
    """設定ファイルを読む。"""
    return json.loads(path.read_text(encoding="utf-8"))


def data_dir(cfg: dict, override: Path | None = None) -> Path:
    """紐づけ表とスナップショットの置き場（専用のブランチを取り出した場所を渡せる）。"""
    return override or Path(cfg["paths"]["data_dir"])


def work_dir(cfg: dict) -> Path:
    """作業途中のもの（指摘一覧・概要・提案書・調査結果）の置き場。"""
    return Path(cfg["paths"]["work_dir"])


def _text(value) -> str | None:
    """セルの値を文字列にする。空は None、整数の数値は整数の文字列にする。"""
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).strip()
    return text or None


def _date(value, row_no: int) -> datetime.date | None:
    """日付セルを日付にする。空は None。

    WBS は人が手で書くため、日付型のほか、文字列の YYYY/M/D・YYYY-M-D・YYYY.M.D も受け付ける。
    それ以外の値はエラーにする。
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    match = DATE_TEXT.match(str(value).strip())
    if match:
        return datetime.date(*(int(v) for v in match.groups()))
    raise ValueError(f"{row_no} 行目の日付が読めません: {value!r}")


def _find_cell(
    ws,
    label: str,
    row_from: int,
    row_to: int,
    col_from: int = 1,
    col_to: int | None = None,
):
    """指定の範囲から、見出しの文字に一致するセルを探す。なければ None。"""
    col_to = col_to or ws.max_column
    for row in ws.iter_rows(
        min_row=row_from, max_row=row_to, min_col=col_from, max_col=col_to
    ):
        for cell in row:
            if isinstance(cell.value, str) and cell.value.strip() == label:
                return cell
    return None


def _merged_range(ws, cell):
    """セルを含む結合範囲を返す。結合されていなければ None。"""
    for rng in ws.merged_cells.ranges:
        if cell.coordinate in rng:
            return rng
    return None


def _require(cell, label: str):
    """見出しのセルが見つからなければエラーにする。"""
    if cell is None:
        raise ValueError(f"見出し「{label}」が見つかりません")
    return cell


def find_layout(ws, labels: dict) -> Layout:
    """見出しの文字と結合セルから、シートの構成を特定する。

    Args:
        ws: WBS のシート。
        labels: 見出しの文字の設定（config.json の wbs.labels）。
    Returns:
        特定した構成。必須の見出しが見つからない場合は ValueError。
    """
    # 階層の先頭の見出しから、見出し行の範囲を特定
    first_label = labels["hierarchy"][0]
    first = _require(_find_cell(ws, first_label, 1, HEADER_SEARCH_MAX_ROW), first_label)
    header_row = first.row
    first_range = _merged_range(ws, first)
    header_end_row = first_range.max_row if first_range else header_row

    def _header(label: str):
        """見出し行の範囲から、見出しのセルを探す。"""
        return _find_cell(ws, label, header_row, header_end_row)

    # 階層の列（結合セルが複数列なら、その全列）
    level_cols: list[int] = []
    for label in labels["hierarchy"]:
        cell = _require(_header(label), label)
        rng = _merged_range(ws, cell)
        level_cols.extend(range(rng.min_col, rng.max_col + 1) if rng else [cell.column])

    # 単独の列
    id_cell = _header(labels["id"]) if labels.get("id") else None
    project_cell = (
        _require(_header(labels["project"]), labels["project"])
        if labels.get("project")
        else None
    )
    remark_col = _require(_header(labels["remark"]), labels["remark"]).column
    owner_col = _require(_header(labels["owner"]), labels["owner"]).column
    status_col = _require(_header(labels["status"]), labels["status"]).column

    # 日付の列（計画の見出しがあれば、その範囲の中から探す）
    col_from, col_to = 1, ws.max_column
    if labels.get("plan"):
        plan_cell = _require(_header(labels["plan"]), labels["plan"])
        plan_range = _merged_range(ws, plan_cell)
        col_from = plan_range.min_col if plan_range else plan_cell.column
        col_to = plan_range.max_col if plan_range else plan_cell.column

    def _date_col(label: str) -> int | None:
        """日付の見出しの列を探す。"""
        cell = _find_cell(ws, label, header_row, header_end_row, col_from, col_to)
        return cell.column if cell else None

    start_col = _require(_date_col(labels["start"]), labels["start"])
    end_col = _require(_date_col(labels["end"]), labels["end"])
    review_col = _date_col(labels["review"]) if labels.get("review") else None

    # データ範囲（項目の列に値がある最後の行まで）
    item_col = level_cols[-1]
    data_first_row = header_end_row + 1
    data_last_row = max(
        (
            r
            for r in range(data_first_row, ws.max_row + 1)
            if _text(ws.cell(r, item_col).value) is not None
        ),
        default=data_first_row - 1,
    )

    return Layout(
        header_row=header_row,
        header_end_row=header_end_row,
        level_cols=level_cols,
        id_col=id_cell.column if id_cell else None,
        project_col=project_cell.column if project_cell else None,
        remark_col=remark_col,
        owner_col=owner_col,
        status_col=status_col,
        start_col=start_col,
        review_col=review_col,
        end_col=end_col,
        gantt_first_col=max(c for c in (start_col, end_col, review_col or 0)) + 1,
        data_first_row=data_first_row,
        data_last_row=data_last_row,
        section_prefix=labels.get("section_prefix", ""),
    )


def strike_map(xlsx: Path, sheet: str) -> dict[tuple[int, int], str | None]:
    """取り消し線のあるセルの、取り消し線の部分を除いた値（(行, 列) → 値）。

    セル全体に取り消し線があれば None（ないものとして扱う）。
    一部だけにあれば、その部分を除いた文字列。
    """
    wb = openpyxl.load_workbook(xlsx, rich_text=True)
    result: dict[tuple[int, int], str | None] = {}
    for row in wb[sheet].iter_rows():
        for cell in row:
            value = cell.value
            if value is None:
                continue
            if isinstance(value, CellRichText):
                kept = "".join(
                    b if isinstance(b, str) else b.text
                    for b in value
                    if isinstance(b, str)
                    or b.font is None
                    or not b.font.strike
                )
                if kept != str(value):
                    result[(cell.row, cell.column)] = kept.strip() or None
            elif cell.font is not None and cell.font.strike:
                result[(cell.row, cell.column)] = None
    return result


def _cell(ws, row: int, col: int, struck: dict | None):
    """セルの値。取り消し線の部分は、ないものとして除く。"""
    if struck and (row, col) in struck:
        return struck[(row, col)]
    return ws.cell(row, col).value


def read_rows(
    ws,
    layout: Layout,
    struck: dict | None = None,
    no_inherit: list[dict] | None = None,
) -> list[WbsRow]:
    """データ範囲を読み、階層の空欄を上の値で埋めた行の一覧を返す。

    項目（階層の最後の列）が空の行は、見出しや区切りとして読み飛ばす。

    Args:
        no_inherit: 上の値を引き継がない階層の条件（設定 wbs.no_inherit_levels）。
            要素は {"level": 階層の番号（1 始まり）, "under": [大分類の値, ...]}。
            大分類が under に当たる行で、その階層が空欄なら、空欄のまま読む。
    """
    rows: list[WbsRow] = []
    upper = len(layout.level_cols) - 1
    current: list[str | None] = [None] * upper
    numeric: list[bool] = [False] * upper
    section: list[str | None] = [None] if layout.section_prefix else []
    for r in range(layout.data_first_row, layout.data_last_row + 1):
        raw = [_cell(ws, r, c, struck) for c in layout.level_cols]

        # 階層の空欄を上の値で埋める（上位が変わったら下位をリセット）
        inherited = any(
            _text(raw[i]) is None and current[i] is not None for i in range(upper)
        )
        for i in range(upper):
            if _text(raw[i]) is not None:
                current[i] = _text(raw[i])
                numeric[i] = isinstance(raw[i], (int, float))
                for j in range(i + 1, upper):
                    current[j] = None
                    numeric[j] = False

        # 項目が空の行は読み飛ばす
        item = _text(raw[-1])
        if item is None:
            continue

        # 区切りの行は、最上位の階層として読む（項目にはしない）
        if layout.section_prefix and item.startswith(layout.section_prefix):
            section = [item[len(layout.section_prefix) :].strip()]
            continue

        # 引き継がない階層は、この行の値（空欄なら空欄）で読む
        levels = [*section, *current, item]
        numeric_levels = [*(False for _ in section), *numeric, False]
        for cond in no_inherit or []:
            index = cond["level"] - 1
            raw_index = index - len(section)
            if (
                levels[0] in cond["under"]
                and 0 <= raw_index < upper
                and _text(raw[raw_index]) is None
            ):
                levels[index] = None
                numeric_levels[index] = False

        rows.append(
            WbsRow(
                row_no=r,
                levels=levels,
                numeric_levels=numeric_levels,
                inherited=inherited,
                wbs_id=(
                    _text(_cell(ws, r, layout.id_col, struck)) if layout.id_col else None
                ),
                project_value=(
                    _text(_cell(ws, r, layout.project_col, struck)) or ""
                    if layout.project_col
                    else ""
                ),
                remark=_text(_cell(ws, r, layout.remark_col, struck)) or "",
                owner=_text(_cell(ws, r, layout.owner_col, struck)) or "",
                status=_text(_cell(ws, r, layout.status_col, struck)) or "",
                start=_date(_cell(ws, r, layout.start_col, struck), r),
                review=(
                    _date(_cell(ws, r, layout.review_col, struck), r)
                    if layout.review_col
                    else None
                ),
                end=_date(_cell(ws, r, layout.end_col, struck), r),
            )
        )
    return rows


def _is_blank_row(row: WbsRow) -> bool:
    """担当・ステータス・日付がすべて空の行か（区切りの行の可能性）。"""
    return not row.owner and not row.status and row.start is None and row.end is None


def _exclude_reasons(row: WbsRow, rules: dict) -> list[str]:
    """設定の対象外の条件に当たる理由の一覧を返す。空なら対象。"""
    reasons: list[str] = []

    # ステータス
    if row.status in rules.get("exclude_status", []):
        reasons.append(f"ステータス「{row.status}」")

    # 階層（上位からの一致）
    for prefix in rules.get("exclude_hierarchy", []):
        if all(
            i < len(row.levels) and row.levels[i] == p for i, p in enumerate(prefix)
        ):
            reasons.append("対象外の階層（" + "＞".join(prefix) + "）")

    # 担当
    if row.owner in rules.get("exclude_owner", []):
        reasons.append(f"対象外の担当（{row.owner}）")

    # 担当（指定の担当だけを対象にする）
    include_owner = rules.get("include_owner")
    if include_owner and row.owner not in include_owner:
        reasons.append(f"対象の担当ではない（{row.owner or '空欄'}）")

    # 特定の階層の前方一致
    for cond in rules.get("exclude_level_prefix", []):
        value = row.levels[cond["level"] - 1]
        if value and value.startswith(cond["prefix"]):
            reasons.append(f"対象外の{cond['level']}階層目（{cond['prefix']}）")

    # 既存の Issue 番号（指定の階層が数値）
    numeric = rules.get("exclude_numeric_level")
    if (
        numeric
        and row.levels[0] in numeric.get("under", [])
        and row.numeric_levels[numeric["level"] - 1]
    ):
        reasons.append(REASON_ISSUE_NUMBER)

    # 区切りの行（担当・ステータス・日付がすべて空）
    if rules.get("exclude_blank_rows") and _is_blank_row(row):
        reasons.append("区切りの行（担当・ステータス・日付が空）")

    # キーの指定
    if row.key in rules.get("exclude_keys", {}):
        reasons.append(rules["exclude_keys"][row.key])

    return reasons


def judge(row: WbsRow, cfg: dict) -> Judged:
    """1行の対象判定、Project・機能・種別の割り当て、担当者の紐づけを行う。"""
    judged = Judged(row=row, target=False)
    judged.reasons = _exclude_reasons(row, cfg.get("targets", {}))
    judged.target = not judged.reasons

    # 担当者の紐づけ
    judged.account = cfg.get("owners", {}).get(row.owner, "")

    # 種別
    kinds = cfg.get("kinds", {})
    judged.kind = (
        KIND_ISSUE if row.levels[0] in kinds.get("issue_level1", []) else KIND_TASK
    )

    # 区分（専用の列があれば、その値。無ければ備考から取り出す）
    projects = cfg.get("projects", {})
    pattern = projects.get("remark_pattern")
    found = sorted(set(re.findall(pattern, row.remark))) if pattern else []
    if row.project_value:
        found = [row.project_value]
    elif len(found) > 1:
        judged.findings.append("備考に複数の区分がある（" + "、".join(found) + "）")
    judged.priority = found[0] if len(found) == 1 else ""

    # Project（キーの指定 → 区分の対応 → 既定の順）
    base = projects.get("by_key", {}).get(row.key)
    if base:
        judged.findings.append("備考に区分がなく、キーの指定で Project を決めた")
    elif judged.priority:
        base = projects.get("by_priority", {}).get(
            judged.priority, judged.priority if row.project_value else ""
        )
    if not base:
        base = projects.get("default", "")
    if base:
        judged.project = projects.get("prefix", "") + base
    elif judged.target:
        judged.findings.append("Project を決められない（備考に区分がない）")

    # 機能（キーの指定 → Project ごとの指定 → 指定の階層の値）
    features = cfg.get("features", {})
    judged.feature = (
        features.get("by_key", {}).get(row.key)
        or features.get("by_project", {}).get(base or "", "")
        or (
            row.levels[features["default_level"] - 1] or ""
            if features.get("default_level")
            else ""
        )
    )
    return judged


def _row_findings(judged: Judged, key_count: Counter) -> None:
    """推奨様式との差分を、行の指摘として足す。"""
    row = judged.row
    if key_count[row.key] > 1:
        judged.findings.append("WBS キーが重複している")
    if row.start is None or row.end is None:
        judged.findings.append("開始または終了の日付がない")
    if not row.owner:
        judged.findings.append("担当が空欄")
    elif not judged.account:
        judged.findings.append("担当が個人に決まらない（未アサイン）")
    if not row.status:
        judged.findings.append("ステータスが空欄（未着手として扱う）")
    if _is_blank_row(row):
        judged.findings.append("担当・ステータス・日付がすべて空（区切りの行の可能性）")


def analyze(xlsx: Path, cfg: dict) -> tuple[Layout, list[Judged], list[str]]:
    """WBS を読み、判定済みの行と、シート全体の指摘を返す。"""
    # シートの読み込み
    wb = openpyxl.load_workbook(xlsx, data_only=True)
    ws = wb[cfg["wbs"]["sheet"]]

    # 構成の特定と行の読み込み
    layout = find_layout(ws, cfg["wbs"]["labels"])
    # 取り消し線の部分は、ないものとして扱う（設定 wbs.ignore_strikethrough。既定は true）
    struck = (
        strike_map(xlsx, cfg["wbs"]["sheet"])
        if cfg["wbs"].get("ignore_strikethrough", True)
        else None
    )
    rows = read_rows(ws, layout, struck, cfg["wbs"].get("no_inherit_levels"))

    # 判定と指摘
    key_count = Counter(r.key for r in rows)
    judged = [judge(r, cfg) for r in rows]
    for j in judged:
        _row_findings(j, key_count)

    # シート全体の指摘
    sheet_findings: list[str] = []
    if layout.id_col is None:
        sheet_findings.append(
            "項目 ID の列がない（階層の値を連結したキーで識別する。名称の変更で紐づけが切れる）"
        )
    if any(r.inherited for r in rows):
        sheet_findings.append("階層の値が空の行がある（上の行の値を引き継いで読んだ）")
    if struck:
        # 取り消し線で、値を変えた・空にしたセルの位置（提案書の根拠にする）
        whole = [k for k, v in struck.items() if v is None]
        part = [k for k, v in struck.items() if v is not None]

        def _names(cells: list) -> str:
            shown = [f"{get_column_letter(c)}{r}" for r, c in sorted(cells)[:20]]
            return "、".join(shown) + ("…" if len(cells) > 20 else "")

        if whole:
            sheet_findings.append(
                f"取り消し線で、セル全体を空として読んだ（{len(whole)} セル：{_names(whole)}）"
            )
        if part:
            sheet_findings.append(
                f"取り消し線の部分を除いて読んだ（{len(part)} セル：{_names(part)}）"
            )
    return layout, judged, sheet_findings


SNAPSHOT_FIELDS = [
    "wbs_key",
    "row_no",
    "levels",
    "item",
    "remark",
    "owner",
    "status",
    "status_effective",
    "start",
    "review",
    "end",
    "priority",
    "project",
    "feature",
    "kind",
    "account",
    "target",
    "exclude_reasons",
]


def snapshot_record(judged: Judged, status_blank_as: str) -> dict:
    """スナップショットの1行を作る。"""
    row = judged.row
    return {
        "wbs_key": row.key,
        "row_no": row.row_no,
        "levels": KEY_SEPARATOR.join("" if v is None else v for v in row.levels[:-1]),
        "item": row.levels[-1],
        "remark": row.remark,
        "owner": row.owner,
        "status": row.status,
        "status_effective": row.status or status_blank_as,
        "start": row.start.isoformat() if row.start else "",
        "review": row.review.isoformat() if row.review else "",
        "end": row.end.isoformat() if row.end else "",
        "priority": judged.priority,
        "project": judged.project,
        "feature": judged.feature,
        "kind": judged.kind,
        "account": judged.account,
        "target": "1" if judged.target else "0",
        "exclude_reasons": "、".join(judged.reasons),
    }


def write_csv(path: Path, fields: list[str], records: list[dict]) -> None:
    """CSV を UTF-8（BOM なし）・LF で書く。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def read_snapshot(path: Path) -> dict[str, dict]:
    """スナップショットを読み、WBS キーごとの辞書を返す。無ければ空。"""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        return {r["wbs_key"]: r for r in csv.DictReader(f)}


def write_outputs(
    out: Path,
    cfg: dict,
    layout: Layout,
    judged: list[Judged],
    sheet_findings: list[str],
) -> str:
    """スナップショット・指摘一覧・概要を書き出し、概要の文字列を返す。"""
    blank_as = cfg.get("status_blank_as", "未着手")

    # スナップショット
    write_csv(
        out / "wbs_snapshot.csv",
        SNAPSHOT_FIELDS,
        [snapshot_record(j, blank_as) for j in judged],
    )

    # 指摘一覧
    findings = [
        {
            "row_no": j.row.row_no,
            "wbs_key": j.row.key,
            "target": "対象" if j.target else "対象外",
            "finding": text,
        }
        for j in judged
        for text in j.findings
    ]
    write_csv(
        out / "findings.csv", ["row_no", "wbs_key", "target", "finding"], findings
    )

    # 概要
    targets = [j for j in judged if j.target]
    summary = "\n".join(
        [
            f"見出し: {layout.header_row}〜{layout.header_end_row}行目",
            f"階層の列: {layout.level_cols}（最後が項目）",
            f"ID の列: {layout.id_col or 'なし'}",
            f"備考・担当・ステータスの列: {layout.remark_col}, {layout.owner_col}, {layout.status_col}",
            f"開始・レビュー日・終了の列: {layout.start_col}, {layout.review_col or 'なし'}, {layout.end_col}",
            f"ガントの最初の列: {layout.gantt_first_col}",
            f"データ範囲: {layout.data_first_row}〜{layout.data_last_row}行目",
            f"項目の行数: {len(judged)}",
            f"対象: {len(targets)}",
            f"対象外: {len(judged) - len(targets)}",
            "対象外の理由別: "
            + json.dumps(
                dict(Counter(r for j in judged for r in j.reasons).most_common()),
                ensure_ascii=False,
            ),
            "Project 別: "
            + json.dumps(
                dict(sorted(Counter(j.project for j in targets).items())),
                ensure_ascii=False,
            ),
            "機能別: "
            + json.dumps(
                dict(
                    sorted(
                        Counter(
                            f"{j.project}／{j.feature}"
                            for j in targets
                            if j.kind == KIND_TASK
                        ).items()
                    )
                ),
                ensure_ascii=False,
            ),
            "種別: "
            + json.dumps(dict(Counter(j.kind for j in targets)), ensure_ascii=False),
            "担当者別: "
            + json.dumps(
                dict(
                    sorted(Counter(j.account or "未アサイン" for j in targets).items())
                ),
                ensure_ascii=False,
            ),
            "指摘（対象の行）: "
            + json.dumps(
                dict(Counter(f for j in targets for f in j.findings).most_common()),
                ensure_ascii=False,
            ),
            "シート全体の指摘: " + ("／".join(sheet_findings) or "なし"),
        ]
    )
    (out / "summary.txt").write_text(summary + "\n", encoding="utf-8")
    return summary


def dump_head(xlsx: Path, sheet: str, rows: int) -> str:
    """シートの先頭の行を、セル番地つきで文字列にする（見出しの特定の手がかり）。"""
    wb = openpyxl.load_workbook(xlsx, data_only=True)
    ws = wb[sheet] if sheet else wb.worksheets[0]
    lines = [
        f"シート一覧: {wb.sheetnames}",
        f"対象シート: {ws.title}（{ws.max_row}行 × {ws.max_column}列）",
    ]
    lines.append(
        "結合セル（先頭20）: "
        + ", ".join(str(r) for r in list(ws.merged_cells.ranges)[:20])
    )
    for row in ws.iter_rows(min_row=1, max_row=rows):
        cells = [
            f"{c.coordinate}={str(c.value)[:20]}" for c in row if c.value is not None
        ]
        lines.append(" | ".join(cells))
    return "\n".join(lines)


def profile(judged: list[Judged], depth: int) -> str:
    """提案書づくりの材料として、階層・担当・ステータス・備考の分布を文字列にする。"""
    lines = ["# 階層の組み合わせ（行数・ステータス別）"]
    groups: dict[tuple, Counter] = {}
    for j in judged:
        k = tuple(j.row.levels[:depth])
        groups.setdefault(k, Counter())[j.row.status or "空欄"] += 1
    for k, c in groups.items():
        lines.append(
            f"- {' ＞ '.join(v or '（なし）' for v in k)}: {sum(c.values())}行 {dict(c)}"
        )
    lines.append("\n# 担当の値（全行／完了以外）")
    for owner, n in Counter(j.row.owner for j in judged).most_common():
        open_n = sum(
            1 for j in judged if j.row.owner == owner and j.row.status not in ("完了",)
        )
        lines.append(f"- {owner or '（空欄）'}: {n} / {open_n}")
    lines.append("\n# 備考の先頭の語（上位30）")
    heads = Counter(
        (j.row.remark.split()[0] if j.row.remark.split() else "（空欄）")[:20]
        for j in judged
    )
    for head, n in heads.most_common(30):
        lines.append(f"- {head}: {n}")
    return "\n".join(lines)


def main() -> None:
    """コマンドラインから実行する。"""
    parser = argparse.ArgumentParser(description="WBS を読み、Issue 化の対象を判定する")
    parser.add_argument("--config", type=Path, help="設定ファイル（config.json）")
    parser.add_argument(
        "--xlsx", type=Path, help="WBS の Excel（省略時は設定の wbs.xlsx_path）"
    )
    parser.add_argument("--sheet", default="", help="--dump-head で見るシート名")
    parser.add_argument("--out", type=Path, help="出力先のフォルダ")
    parser.add_argument(
        "--dump-head", type=int, default=0, help="先頭の行を表示して終わる"
    )
    parser.add_argument("--profile", action="store_true", help="分布を表示して終わる")
    parser.add_argument(
        "--profile-depth", type=int, default=2, help="分布を見る階層の深さ"
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    # 先頭の行の表示
    if args.dump_head:
        print(dump_head(args.xlsx, args.sheet, args.dump_head))
        return

    # 解析
    cfg = load_config(args.config)
    xlsx = args.xlsx or Path(cfg["wbs"]["xlsx_path"])
    layout, judged, sheet_findings = analyze(xlsx, cfg)

    # 分布の表示
    if args.profile:
        print(profile(judged, args.profile_depth))
        return

    # 書き出し
    out = args.out or work_dir(cfg)
    print(write_outputs(out, cfg, layout, judged, sheet_findings))


if __name__ == "__main__":
    main()
