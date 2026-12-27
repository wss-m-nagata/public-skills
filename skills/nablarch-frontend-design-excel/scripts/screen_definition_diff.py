# -*- coding: utf-8 -*-
# 修正履歴
# 2026/12/21: 新規作成。前の版の定義JSONと比べ、変わった箇所に changed を付ける。
#   - 表を見出し階層・列構成・出現順で対応づけ、削除した表の行、想定利用ユーザ、引継ぎ項目を報告する。
"""
システム機能設計書(画面)の定義JSONを、前の版の定義JSONと比べ、変わった箇所に "changed" を付ける部品。

版を上げるときに、変えた箇所へ手で "changed" を付けると、付け漏れが起きる（イベントに付けても、
2.6 の詳細の文や表は赤字にならない、など）。前の版の定義と比べて自動で付ければ、赤字と変更が
ずれない。build_screen_function_design.py の --previous から使う。単独でも、比べた結果を表示できる。

付け方（前の版に無いもの、値が違うものを赤字にする。消えたものは、赤字にできないため一覧に出す）:
    取引概要・想定利用ユーザ   : 前の版に同じ文が無い行（_overview_changed / _users_changed に添え字を入れる）
    2.2 一覧表示              : 領域名で対応づけ、列の値が違えば行を赤字
    2.3 画面項目定義          : 領域名・項目名（同じ名前は出てくる順）で対応づけ、値が違う列だけを赤字
    2.4 入出力一覧            : 入出力名と I/O（同じものは出てくる順）で対応づけ、値が違えば行を赤字
    2.5 画面イベント一覧      : イベント名で対応づけ、値が違う列だけを赤字
    2.6 画面イベント詳細      : 同じイベントの前の版に、同じ見出し・文が無いブロックを赤字。
                               表は、見出し階層・列構成・出現順で対応づけ、同じ行が無い行を赤字（changed_rows）
    画面引継ぎ項目            : イベント名・項目グループ・引継ぎ項目名で対応づけ、値が違えば行を赤字
    画面（シート）            : 画面IDが前の版に無ければ、その画面の全部を赤字

使い方（単独で、比べた結果を表示する）:
    python screen_definition_diff.py <前の版の定義json> <今の版の定義json>
"""

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# 2.3 画面項目定義で比べる列（build_screen_function_design.py の ITEM_COLS のキーのうち、No. を除く）
ITEM_KEYS = ["name", "type", "source", "edit", "initial", "required", "domain", "phys", "item_id", "phys_note"]
# 2.2 一覧表示で比べる列
LIST_KEYS = ["name", "paging", "sort", "note"]
# 2.4 入出力一覧で比べる列
IO_KEYS = ["name", "kind", "io", "c", "r", "u", "d", "lock", "note"]
# 2.5 画面イベント一覧で比べる列
EV_KEYS = ["name", "timing", "summary", "next", "server"]
# 画面引継ぎ項目で比べる列
HAND_KEYS = ["name", "store", "value", "desc", "note"]


def _norm(v):
    """比べるための値。未指定と「-」は同じに扱う（組み立てでは、どちらも「-」を書くため）。"""
    if v is None or v == "":
        return "-"
    return v


def _short(text, n=40):
    """一覧に出す文を、先頭の n 文字に切る。"""
    return text if len(text) <= n else text[:n] + "…"


def _diff_keys(new, old, keys):
    """値が違う列の名前の一覧を返す。"""
    return [k for k in keys if _norm(new.get(k)) != _norm(old.get(k))]


def _keyed(rows, key_fn):
    """行に、出てくる順の番号付きのキーを付ける（同じキーの行を、順に対応づけるため）。"""
    seen = Counter()
    out = {}
    for row in rows:
        k = key_fn(row)
        out[(k, seen[k])] = row
        seen[k] += 1
    return out


def _block_sig(b):
    """2.6 の見出し・文のブロックを比べるための値（表は除く）。"""
    kind = next(k for k in ("h1", "h2", "h3", "text") if k in b)
    return (kind, b[kind], b.get("indent"))


def _tables(blocks):
    """表を、直前の見出し階層・列構成・同じ構成の表の出現順で対応づける。"""
    headings = {}
    tables = []
    for b in blocks:
        for level in (1, 2, 3):
            key = "h%d" % level
            if key in b:
                headings = {n: title for n, title in headings.items() if n < level}
                headings[level] = b[key]
        if "table" in b:
            t = b["table"]
            head = json.dumps(t.get("columns") or t.get("preset"), ensure_ascii=False, sort_keys=True)
            tables.append(((tuple(sorted(headings.items())), head), b))
    return _keyed(tables, lambda entry: entry[0])


def _row_signature(row):
    """表の行を比較できる値にする。"""
    return json.dumps(row, ensure_ascii=False, sort_keys=True)


def _lines_changed(new_lines, old_lines):
    """前の版に同じ文が無い行の添え字を返す。"""
    pool = Counter(old_lines)
    out = []
    for i, ln in enumerate(new_lines):
        if pool[ln] > 0:
            pool[ln] -= 1
        else:
            out.append(i)
    return out


def _strip_changed(d):
    """定義に残っている changed をすべて外す（前の版の赤字を残さないため）。"""
    if isinstance(d, dict):
        for k in ("changed", "changed_rows", "_overview_changed", "_users_changed"):
            d.pop(k, None)
        for v in d.values():
            _strip_changed(v)
    elif isinstance(d, list):
        for v in d:
            _strip_changed(v)


def _mark_screen_all(sc):
    """前の版に無い画面は、全部を赤字にする。"""
    if sc.get("error_display"):
        sc["error_display"]["changed"] = True
    for a in sc.get("list_areas") or []:
        a["changed"] = True
    for reg in sc.get("regions") or []:
        for it in reg.get("items") or []:
            it["changed"] = True
    for o in sc.get("io") or []:
        o["changed"] = True
    for e in sc.get("events") or []:
        e["changed"] = True
        for b in e.get("detail") or []:
            b["changed"] = True
        for g in e.get("handover") or []:
            for it in g.get("items") or []:
                it["changed"] = True


def annotate(new, old):
    """new（今の版の定義）に、old（前の版の定義）と比べた changed を付ける。

    Args:
        new: 今の版の定義（書き換える）。
        old: 前の版の定義（書き換えない）。
    Returns:
        list[str]: 消えた箇所の一覧（赤字にできないため、変更履歴に書くときの手がかりにする）。
    """
    _strip_changed(new)
    removed = []

    # --- 取引概要・想定利用ユーザ ---
    new["_overview_changed"] = _lines_changed(new.get("overview") or [], old.get("overview") or [])
    new["_users_changed"] = _lines_changed(new.get("users") or [], old.get("users") or [])
    for field, label in (("overview", "取引概要"), ("users", "想定利用ユーザ")):
        for ln in (Counter(old.get(field) or []) - Counter(new.get(field) or [])).elements():
            if ln:
                removed.append("%s: %s" % (label, _short(ln)))

    old_screens = {sc["id"]: sc for sc in old.get("screens") or []}
    for chapter, sc in enumerate(new.get("screens") or [], 2):
        osc = old_screens.get(sc["id"])
        if osc is None:
            _mark_screen_all(sc)
            continue
        sid = sc["id"]

        # --- 2.7 エラー表示 ---
        rows = Counter(_row_signature(r) for r in (osc.get("error_display") or {}).get("rows") or [])
        current = sc.get("error_display")
        if current:
            changed_rows = []
            for i, row in enumerate(current.get("rows") or []):
                signature = _row_signature(row)
                if rows[signature] > 0:
                    rows[signature] -= 1
                else:
                    changed_rows.append(i)
            if changed_rows:
                current["changed_rows"] = changed_rows
        removed += ["[%s] %d.7 エラー表示: 行 %s" % (sid, chapter, row) for row in rows.elements()]

        # --- 2.2 一覧表示 ---
        olist = _keyed(osc.get("list_areas") or [], lambda a: a.get("name"))
        nlist = _keyed(sc.get("list_areas") or [], lambda a: a.get("name"))
        for k, a in nlist.items():
            if k not in olist or _diff_keys(a, olist[k], LIST_KEYS):
                a["changed"] = True
        removed += ["[%s] 2.2 一覧表示: %s" % (sid, k[0]) for k in olist if k not in nlist]

        # --- 2.3 画面項目定義 ---
        def _items(s):
            rows = []
            for reg in s.get("regions") or []:
                for it in reg.get("items") or []:
                    rows.append((reg.get("name"), it))
            return rows

        oitems = _keyed(_items(osc), lambda p: (p[0], p[1].get("name") or p[1].get("item_id")))
        nitems = _keyed(_items(sc), lambda p: (p[0], p[1].get("name") or p[1].get("item_id")))
        for k, (_, it) in nitems.items():
            if k not in oitems:
                it["changed"] = True
                continue
            cols = _diff_keys(it, oitems[k][1], ITEM_KEYS)
            if cols:
                it["changed"] = cols
        removed += ["[%s] 2.3 画面項目定義: %s / %s" % (sid, k[0][0], k[0][1]) for k in oitems if k not in nitems]

        # --- 2.4 入出力一覧 ---
        oio = _keyed(osc.get("io") or [], lambda o: (o.get("name"), o.get("io")))
        nio = _keyed(sc.get("io") or [], lambda o: (o.get("name"), o.get("io")))
        for k, o in nio.items():
            if k not in oio or _diff_keys(o, oio[k], IO_KEYS):
                o["changed"] = True
        removed += ["[%s] 2.4 入出力一覧: %s（%s）" % (sid, k[0][0], k[0][1]) for k in oio if k not in nio]

        # --- 2.5 画面イベント一覧 / 2.6 画面イベント詳細 / 画面引継ぎ項目 ---
        oev = {e["name"]: e for e in osc.get("events") or []}
        for e in sc.get("events") or []:
            oe = oev.get(e["name"])
            if oe is None:
                e["changed"] = True
                for b in e.get("detail") or []:
                    b["changed"] = True
                for g in e.get("handover") or []:
                    for it in g.get("items") or []:
                        it["changed"] = True
                continue
            cols = _diff_keys(e, oe, EV_KEYS)
            if cols:
                e["changed"] = cols

            # 詳細：見出し・文は、前の版の同じイベントに同じものが無ければ赤字
            pool = Counter(_block_sig(b) for b in oe.get("detail") or [] if "table" not in b)
            old_tables = _tables(oe.get("detail") or [])
            new_tables = _tables(e.get("detail") or [])
            # 各表で旧行の残数を個別に管理し、他の表の行を一致扱いにしない。
            for key in dict.fromkeys([*old_tables, *new_tables]):
                old_block = old_tables.get(key)
                new_block = new_tables.get(key)
                rows = Counter(
                    _row_signature(row) for row in old_block[1]["table"].get("rows") or []
                ) if old_block else Counter()
                if new_block:
                    block = new_block[1]
                    changed_rows = []
                    for i, row in enumerate(block["table"].get("rows") or []):
                        signature = _row_signature(row)
                        if rows[signature] > 0:
                            rows[signature] -= 1
                        else:
                            changed_rows.append(i)
                    if changed_rows:
                        block["changed_rows"] = changed_rows
                (headings, columns), number = key
                location = " / ".join(title for _, title in headings) or "見出しなし"
                for row in rows.elements():
                    removed.append("[%s] 2.6 %s: %s / 表 %s（%d） / 行 %s"
                                   % (sid, e["name"], location, columns, number + 1, row))
            for b in e.get("detail") or []:
                if "table" in b:
                    continue
                sig = _block_sig(b)
                if pool[sig] > 0:
                    pool[sig] -= 1
                else:
                    b["changed"] = True
            for sig, n in pool.items():
                for _ in range(n):
                    removed.append("[%s] 2.6 %s: %s" % (sid, e["name"], _short(sig[1])))

            # 画面引継ぎ項目
            def _hand(ev):
                return [(g.get("group"), it) for g in ev.get("handover") or [] for it in g.get("items") or []]

            ohand = _keyed(_hand(oe), lambda p: (p[0], p[1].get("name")))
            nhand = _keyed(_hand(e), lambda p: (p[0], p[1].get("name")))
            for k, (_, it) in nhand.items():
                if k not in ohand or _diff_keys(it, ohand[k][1], HAND_KEYS):
                    it["changed"] = True
            removed += ["[%s] 画面引継ぎ項目: %s / %s / %s" % (sid, e["name"], k[0][0], k[0][1])
                        for k in ohand if k not in nhand]
        removed += ["[%s] 2.5 画面イベント一覧: %s" % (sid, n) for n in oev if n not in {e["name"] for e in sc.get("events") or []}]

    removed += ["画面: %s" % sid for sid in old_screens if sid not in {sc["id"] for sc in new.get("screens") or []}]
    return removed


def main():
    """前の版と今の版を比べ、赤字にする箇所と、消えた箇所を表示する。"""
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    old = json.load(open(sys.argv[1], encoding="utf-8"))
    new = json.load(open(sys.argv[2], encoding="utf-8"))
    removed = annotate(new, old)
    print(json.dumps(new, ensure_ascii=False, indent=2))
    if removed:
        print("消えた箇所（赤字にできないため、変更履歴に書く）:", file=sys.stderr)
        for r in removed:
            print("  -", r, file=sys.stderr)


if __name__ == "__main__":
    main()
