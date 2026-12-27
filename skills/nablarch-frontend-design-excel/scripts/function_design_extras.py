# -*- coding: utf-8 -*-
# 修正履歴
# 2026/12/22: 新規作成。システム機能設計書(画面)の組み立て（build_screen_function_design.py）を補う部品を足した。
#   - 使わない画面（unused）を、注記つきの最小の画面にそろえる。
#   - 画面の増減による章番号のずれと、文中の章番号の参照の誤りを、警告にする。
#   - 前の版との差分から、変更履歴の where の下書きを作る。
"""
システム機能設計書(画面)の組み立てを補う部品。

build_screen_function_design.py から使う。定義JSON（dict）だけを扱い、Excelは触らない。

部品:
    expand_unused          : 画面に "unused"（使わない理由）があるとき、足りない節と注記の画像を補う。
    chapter_shift_warnings : 前の版と比べて、画面の章番号が変わる（画面の増減・並べ替え）ときの警告を返す。
    chapter_reference_warnings : 文中の「7.3. 画面項目定義」のような章番号の参照が、実在しないときの警告を返す。
    history_draft          : 前の版と比べて changed が付いた箇所から、変更履歴の where の下書きを返す。
"""

import json
import os
import re

from PIL import Image as PILImage
from PIL import ImageDraw, ImageFont

# 節の番号と名前（テンプレートの見出し。章番号の参照の検査に使う）
SECTION_TITLES = {
    1: "画面レイアウト",
    2: "一覧表示",
    3: "画面項目定義",
    4: "入出力一覧",
    5: "画面イベント一覧",
    6: "画面イベント詳細",
    7: "エラー表示",
}

# 注記の画像に使う日本語フォントの候補（先に見つかったものを使う）
FONT_CANDIDATES = [
    "C:/Windows/Fonts/meiryo.ttc",
    "C:/Windows/Fonts/YuGothM.ttc",
    "C:/Windows/Fonts/msgothic.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
]

# 文中の章番号の参照。「7.3. 画面項目定義」「6.6.12. 更新イベント」ではなく、節の名前が続くものだけを対象にする
REFERENCE_RE = re.compile(
    r"(?<![\d.])(\d{1,2})\.(\d{1,2})\.\s*(取引概要|画面レイアウト|一覧表示|画面項目定義|入出力一覧|画面イベント一覧|画面イベント詳細)"
)


def _unused_image(reason, path):
    """使わない画面の注記を、画像にして書き出す。

    Args:
        reason: 使わない理由の文。
        path: 書き出す画像のパス（PNG）。
    Returns:
        bool: 書き出せたとき True。日本語フォントが見つからないときは False。
    """
    font_path = next((f for f in FONT_CANDIDATES if os.path.exists(f)), None)
    if font_path is None:
        return False
    width, height = 900, 260
    im = PILImage.new("RGB", (width, height), (245, 245, 245))
    dr = ImageDraw.Draw(im)
    title_font = ImageFont.truetype(font_path, 30)
    body_font = ImageFont.truetype(font_path, 24)
    # 理由の文を、画像の幅に収まるように折り返す
    lines, cur = [], ""
    for ch in reason:
        if dr.textlength(cur + ch, font=body_font) > width - 80:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    lines = lines[:4]
    block = ["この画面は、使わない"] + lines
    top = max(20, (height - (44 + 36 * len(lines))) // 2)
    y = top
    for k, text in enumerate(block):
        font = title_font if k == 0 else body_font
        w = dr.textlength(text, font=font)
        dr.text(((width - w) / 2, y), text, fill=(60, 60, 60), font=font)
        y += 44 if k == 0 else 36
    dr.rectangle([2, 2, width - 3, height - 3], outline=(160, 160, 160), width=2)
    im.save(path)
    return True


def expand_unused(d, image_dir):
    """使わない画面（"unused" に理由の文がある画面）の、足りない節を補う。

    使わない画面は、シートを残したまま（章番号を変えないため）、注記だけの最小の画面にする。
    定義の regions・events・layouts が空のときだけ補う（書いてあれば、そのまま使う）。
    "unused" が文字列でないときは、何もしない（定義の検査がエラーにする）。

    Args:
        d: 定義JSON（dict）。直接書き換える。
        image_dir: 注記の画像を書き出すフォルダ。
    Returns:
        list: 警告の文（注記の画像を作れなかったときなど）。
    """
    warns = []
    for s in d.get("screens") or []:
        reason = s.get("unused")
        if not (isinstance(reason, str) and reason.strip()):
            continue
        s.setdefault("list_areas", [])
        s.setdefault("io", [])
        if not s.get("regions"):
            s["regions"] = [
                {
                    "name": "使わない",
                    "items": [
                        {
                            "name": "使わない", "type": "-", "source": "-",
                            "edit": "＜表示条件＞\n" + reason,
                            "initial": "-", "required": "-", "domain": "-", "phys": "-",
                            "item_id": "-", "phys_note": "画面上にはない。",
                        }
                    ],
                }
            ]
        if not s.get("events"):
            s["events"] = [
                {
                    "name": "使わない", "timing": "-", "summary": reason, "next": "-", "server": "なし",
                    "detail": [{"h1": "(1) 状態更新・表示処理"}, {"text": "・" + reason}],
                }
            ]
        if not s.get("layouts"):
            path = os.path.join(image_dir, "unused_%s.png" % re.sub(r"[^\w-]", "_", str(s.get("id"))))
            if _unused_image(reason, path):
                s["layouts"] = [{"image": path, "caption": "使わない画面（%s）" % reason}]
            else:
                warns.append(
                    "[%s] 使わない画面の注記の画像を作れませんでした（日本語フォントが見つかりません）。"
                    "画像を用意して、layouts に指定してください。" % s.get("id")
                )
    return warns


def chapter_shift_warnings(new, old):
    """前の版と比べて、画面の章番号が変わるときの警告を返す。

    画面の増減や並べ替えで、画面の章番号（2、3、…）がずれると、章番号で参照している文書
    （単体テスト仕様書の「8.6.12」など）が、別の節を指したままになる。

    Args:
        new: 今の版の定義JSON。
        old: 前の版の定義JSON。
    Returns:
        list: 警告の文。
    """
    warns = []
    old_no = {s.get("id"): i + 2 for i, s in enumerate(old.get("screens") or [])}
    new_ids = set()
    for i, s in enumerate(new.get("screens") or []):
        new_ids.add(s.get("id"))
        before = old_no.get(s.get("id"))
        if before is not None and before != i + 2:
            warns.append(
                "[%s] 章番号が %d 章から %d 章に変わります。章番号で参照している文書（単体テスト仕様書の「%d.6.x」など）を直してください。"
                % (s.get("id"), before, i + 2, before)
            )
    for sid, before in old_no.items():
        if sid not in new_ids:
            warns.append(
                "[%s] 前の版にあった画面（%d 章）がなくなります。後ろの画面の章番号がずれます。章番号で参照している文書を直してください。"
                % (sid, before)
            )
    return warns


def _strings(o):
    """定義の中の文字列を、すべて取り出す。"""
    if isinstance(o, str):
        yield o
    elif isinstance(o, list):
        for x in o:
            yield from _strings(x)
    elif isinstance(o, dict):
        for v in o.values():
            yield from _strings(v)


def chapter_reference_warnings(d):
    """文中の章番号の参照（「7.3. 画面項目定義」など）が、実在しないときの警告を返す。

    画面の章は、2 章から画面の数だけ。節は 1〜6（取引概要は 1.1）。
    参照の章・節の組と、続く節の名前が合わないときに警告する。
    変更履歴（header）は、過去の版の章番号を書くため、対象にしない。

    Args:
        d: 定義JSON（dict）。
    Returns:
        list: 警告の文。
    """
    warns = []
    screens = d.get("screens") or []
    last = len(screens) + 1
    for s in screens:
        seen = set()
        for text in _strings(s):
            for m in REFERENCE_RE.finditer(text):
                chapter, section, title = int(m.group(1)), int(m.group(2)), m.group(3)
                ref = m.group(0)
                if ref in seen:
                    continue
                seen.add(ref)
                if chapter == 1:
                    ok = section == 1 and title == "取引概要"
                    why = "1 章の節は、1.1. 取引概要だけです"
                else:
                    ok = 2 <= chapter <= last and SECTION_TITLES.get(section) == title
                    if not (2 <= chapter <= last):
                        why = "画面の章は 2〜%d 章です" % last
                    else:
                        why = "%d.%d. は「%s」です" % (chapter, section, SECTION_TITLES.get(section, "（節なし）"))
                if not ok:
                    warns.append(
                        "[%s] 文中の「%s」が、実在する章・節と合いません（%s）。" % (s.get("id"), ref, why)
                    )
    return warns


def _flag(x):
    """changed が付いているか（真偽値、または列の名前の配列）。"""
    return bool(isinstance(x, dict) and x.get("changed"))


def _detail_changed(blocks):
    """イベント詳細に、changed が付いたブロックがあるか。"""
    for b in blocks or []:
        if b.get("changed"):
            return True
        t = b.get("table")
        if isinstance(t, dict) and (t.get("changed") or t.get("changed_rows")):
            return True
        if isinstance(b, dict) and b.get("changed_rows"):
            return True
    return False


def history_draft(d, removed, sheet_name):
    """変更履歴の where の下書きを作る。

    annotate_changes で changed を付けた定義から、変わった節を、変更履歴の書き方
    （正式なシート名を1行、その下に「  - 」で始めた項番）で並べる。
    下書きであり、人が内容を確かめて、変更履歴に書く（what は、人が書く）。

    Args:
        d: changed を付けた定義JSON（dict）。
        removed: 前の版から消えた箇所の一覧（annotate_changes の戻り値）。
        sheet_name: シート名を返す関数（章番号, 画面の定義）。
    Returns:
        list: where の下書きの行。変わった箇所がないときは空。
    """
    lines = []
    if d.get("_overview_changed") or d.get("_users_changed"):
        lines += ["1.1. 取引概要"]
    for i, s in enumerate(d.get("screens") or []):
        n = i + 2
        sub = []
        for k, a in enumerate(s.get("list_areas") or [], 1):
            if _flag(a):
                sub.append("  - %d.2. No.%d %s" % (n, k, a.get("name", "")))
        no = 0
        for r in s.get("regions") or []:
            for it in r.get("items") or []:
                if not it.get("cont"):
                    no += 1
                if _flag(it):
                    sub.append("  - %d.3. No.%d %s" % (n, no, it.get("name") or "（続きの行）"))
        for io in s.get("io") or []:
            if _flag(io):
                sub.append("  - %d.4. %s" % (n, io.get("name", "")))
        for k, e in enumerate(s.get("events") or [], 1):
            if _flag(e):
                sub.append("  - %d.5. No.%d %s" % (n, k, e.get("name", "")))
            if _detail_changed(e.get("detail")):
                sub.append("  - %d.6.%d. %sイベント" % (n, k, e.get("name", "")))
        if sub:
            lines += [sheet_name(n, s)] + sub
        display = s.get("error_display") or {}
        if display.get("changed") or display.get("changed_rows"):
            lines.append("%d.7. エラー表示(%s)" % (n, s["id"]))
    if removed:
        lines += ["（前の版から消えた箇所。変更履歴の what に書く）"] + ["  - " + r for r in removed]
    return lines


if __name__ == "__main__":
    # 単独で、2つの定義JSONの章番号のずれを表示する
    import sys

    if len(sys.argv) != 3:
        print("使い方: python function_design_extras.py <前の版の定義json> <今の版の定義json>")
        sys.exit(2)
    with open(sys.argv[1], encoding="utf-8") as f1, open(sys.argv[2], encoding="utf-8") as f2:
        o, n = json.load(f1), json.load(f2)
    for w in chapter_shift_warnings(n, o) + chapter_reference_warnings(n):
        print("!", w)
