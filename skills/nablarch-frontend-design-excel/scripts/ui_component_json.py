# 修正履歴
# 2026/12/21: 変更履歴に、Issueなどの番号（#87 の形）を書けないようにした（記入要領_共通シート.md の変更履歴の書き方）。
# 2026/12/08: 新規作成。画面共通部品設計書の設計内容.jsonの、保存の形式、設計書のファイル名、版数と履歴の更新、用語の検査をまとめた。
"""
画面共通部品設計書の設計内容JSON（`設計内容.json`）を扱う共通の処理。

- dump_content_json / save_content_json: 決まった形式で保存する。
- workbook_name: JSONから、設計書のxlsxのファイル名を求める。
- bump_history: 初版または対応開始前の確定版を基準に履歴を更新する。
- check_terms: 記入要領の用語の規則に反しそうな語を探す。
"""

import datetime
import json
import re
from pathlib import Path

# 設計書のファイル名の前半
WORKBOOK_PREFIX = "画面共通部品設計書"

# 履歴の種別。記入要領の「変更履歴」と同じ
HISTORY_KINDS = ("新規", "変更")

# Issue・PR番号だけを検出する。画面設計書ではCSSのカラーコードも使う。
_EXPLICIT_ISSUE = re.compile(
    r"(?:(?<![0-9A-Za-z_])(?:Issue|PR|Pull Request)|課題|イシュー)\s*(?:番号)?\s*[:：]?\s*(#\d+)(?![0-9A-Za-z])",
    re.IGNORECASE,
)
_HASH_TOKEN = re.compile(r"#[0-9A-Za-z]+")
_HEX_COLOR_LENGTHS = (3, 4, 6, 8)
_HEX_DIGITS = re.compile(r"[0-9A-Fa-f]+")
# 数字だけのカラーコードは、直前・直後が色の指定を表す場合に限って許容する。
_COLOR_PREFIX = re.compile(
    r"(?:カラー(?:コード)?|背景色?|枠線(?:の色)?|色|(?<![0-9A-Za-z_])(?:color|rgb))"
    r"(?:の値)?\s*(?:を|は|が|[:：=])?\s*[（(]?\s*[`'\"「]?\s*$",
    re.IGNORECASE,
)
_COLOR_SUFFIX = re.compile(
    r"^\s*[`'\"」]?\s*(?:（|\()\s*(?:カラーコード|色の値|色)\s*(?:）|\))"
)
# 既に色と判定した値に続く「から」「→」などは、同じ色の変更の続きとして扱う。
_COLOR_TRANSITION = re.compile(r"\s*[`'\"」）)]?\s*(?:から|→|⇒|->|～|〜)\s*[`'\"「（(]?\s*")

# ファイル名に使えない文字
_INVALID_FILE_CHARS = re.compile(r'[\\/:*?"<>|]')

# 全角スペース。eslintの no-irregular-whitespace が指摘するため、保存では \\u3000 と書く
_IDEOGRAPHIC_SPACE = "\u3000"

# 用語の検査。（見出し語, 正規表現, 理由）
# 「重ねて開くもの」「部品が開くもの」は規約の用語なので、「開くもの」の単独の使用だけを探す。
# 「枠線」「外枠」「画像枠」「枠内」は、指す対象が分かるので除く。
TERM_CHECKS = (
    ("開くもの", re.compile(r"(?<!重ねて)(?<!が)開くもの"), "何を指すか分からない。「切り替え要素」など、役割が分かる名前にする"),
    ("中身", re.compile(r"中身"), "何を指すか分からない。「メニュー領域」など、役割が分かる名前にする"),
    ("枠", re.compile(r"(?<!画像)(?<![外内図窓])枠(?!線|内)"), "何を指すか分からない。「枠線」「外枠」など、どれかが分かる名前にする"),
    ("本文", re.compile(r"本文"), "画面中央の領域を指すなら「業務エリア」（パネルを除く左側は「本体」）にする。ダイアログや子画面の本文、文字スタイルの本文は、そのままでよい"),
)

# 用語の検査から外す項目。コードの記述例（usage）と、変更履歴（meta）は、そのまま書くため
_TERM_CHECK_SKIP_KEYS = ("usage", "meta")

# 設計内容JSONの最上位に置く、検査の例外。その部品が、規約に沿って使う語の一覧（例: ["本文"]）。
# 例: ダイアログや子画面の本文、文字スタイルの本文
TERM_EXCEPTIONS_KEY = "term_exceptions"


def dump_content_json(content):
    """設計内容を、決まった形式（インデント2、全角スペースは \\u3000、末尾に改行）の文字列にする。"""
    text = json.dumps(content, ensure_ascii=False, indent=2)
    return text.replace(_IDEOGRAPHIC_SPACE, chr(92) + "u3000") + "\n"


def save_content_json(path, content):
    """設計内容を、LF、BOMなしのUTF-8で保存する。"""
    Path(path).write_text(dump_content_json(content), encoding="utf-8", newline="\n")


def workbook_name(content):
    """設計内容から、設計書のxlsxのファイル名を求める（`画面共通部品設計書_<部品ID>_<部品名>.xlsx`）。"""
    overview = content["overview"]
    part_id = _INVALID_FILE_CHARS.sub("", overview["id"])
    part_name = _INVALID_FILE_CHARS.sub("", overview["name"])
    return f"{WORKBOOK_PREFIX}_{part_id}_{part_name}.xlsx"


def next_version(version):
    """「第1.3版」から「第1.4版」を求める。"""
    match = re.fullmatch(r"第(\d+)\.(\d+)版", version)
    if not match:
        raise ValueError(f"版数の形が「第1.0版」ではありません: {version}")
    return f"第{match.group(1)}.{int(match.group(2)) + 1}版"


def find_issue_number(text):
    """Issue・PR番号を返す。数字だけのカラーコードは直近の色指定で区別する。"""
    explicit = _EXPLICIT_ISSUE.search(text)
    if explicit:
        return explicit.group(1)

    for sentence in re.split(r"[。\r\n]", text):
        previous_color_end = None
        for match in _HASH_TOKEN.finditer(sentence):
            token = match.group()
            digits = token[1:]
            is_hex_color = (
                len(digits) in _HEX_COLOR_LENGTHS and _HEX_DIGITS.fullmatch(digits)
            )
            if not digits.isdigit():
                # #3460fb は色として扱うが、別の識別子を色の変更の起点にはしない。
                previous_color_end = match.end() if is_hex_color else None
                continue
            adjacent_color = (
                _COLOR_PREFIX.search(sentence[:match.start()])
                or _COLOR_SUFFIX.match(sentence[match.end():])
                or (
                    previous_color_end is not None
                    and _COLOR_TRANSITION.fullmatch(sentence[previous_color_end:match.start()])
                )
            )
            if is_hex_color and adjacent_color:
                previous_color_end = match.end()
                continue
            return token
    return None


def bump_history(content, kind, sections, description, author=None, today=None):
    """
    初版は第1.0版を維持し、改版時は対応開始前からの累積変更を受け取る。

    author を省略したときは、最後の履歴の担当者にする。担当者が決まらないときは、エラーにする。
    sections と description に、Issue・PRの番号（#87 の形）があるときも、エラーにする。
    """
    if kind not in HISTORY_KINDS:
        raise ValueError(f"種別は {' か '.join(HISTORY_KINDS)} のどちらかです: {kind}")
    if not description.strip():
        raise ValueError("変更の内容（description）が空です")
    for name, text in (("変更箇所（sections）", sections), ("変更の内容（description）", description)):
        issue_number = find_issue_number(text)
        if issue_number:
            raise ValueError(f"{name}に、Issue・PRの番号は書きません: {issue_number}")
    meta = json.loads(json.dumps(content["meta"], ensure_ascii=False))
    history = meta.get("history", [])
    person = author or (history[-1].get("author") if history else None) or meta.get("author")
    if not person or not person.strip():
        raise ValueError("担当者が決まりません。--author で指定してください")
    # 新規作成中は初版の1行だけを更新する。確定版からの変更と混在させない。
    revision = content.get("revision")
    if kind == "新規":
        version = "第1.0版"
        if revision is not None or meta.get("version", version) != version or len(history) > 1:
            raise ValueError("新規は初版の作成中だけ指定できます。")
        if history and (history[0]["version"] != version or history[0]["kind"] != "新規"):
            raise ValueError("初版の履歴を確認してください。")
        sections, description = "-", "新規作成"
    elif revision is not None:
        # 追加修正で作業中の版を再び繰り上げない。
        if not isinstance(revision, dict) or not str(revision.get("task") or "").strip():
            raise ValueError("revision.task に対応を識別する番号または目的が必要です。")
        base = revision.get("base_version") or ""
        version = next_version(base)
        if meta["version"] not in (base, version) or not history or history[-1]["version"] != meta["version"]:
            raise ValueError("対応開始前の確定版、表紙の版数、最新の履歴を確認してください。")
        if meta["version"] == version:
            if len(history) < 2 or history[-2]["version"] != base or history[-1]["kind"] != "変更":
                raise ValueError("前版を確認できません。最新版が複数行なら同じ版の履歴を直接更新してください。")
    else:
        # 従来の定義は、呼び出しごとに別の改版を行う。
        version = next_version(meta["version"])

    date = (today or datetime.date.today()).isoformat()
    entry = {
        "version": version, "date": date, "kind": kind,
        "sections": sections, "description": description, "author": person,
    }
    if history and history[-1]["version"] == version:
        history[-1].update(entry)
    else:
        history.append(entry)
    meta.update({"version": version, "date": date, "history": history, "author": person})
    return {**content, "meta": meta}


def check_terms(content):
    """
    用語の規則に反しそうな語を探す。見つけた（場所, 語, 理由, 前後の文字列）の一覧を返す。

    最上位の `term_exceptions` に書かれた語は、その部品では探さない。
    """

    def walk(value, path):
        if isinstance(value, str):
            yield path, value
        elif isinstance(value, dict):
            for key, item in value.items():
                if key not in _TERM_CHECK_SKIP_KEYS:
                    yield from walk(item, f"{path}/{key}")
        elif isinstance(value, list):
            for index, item in enumerate(value):
                yield from walk(item, f"{path}[{index}]")

    findings = []
    excepted = content.get(TERM_EXCEPTIONS_KEY, [])
    target = {key: value for key, value in content.items() if key != TERM_EXCEPTIONS_KEY}
    for path, text in walk(target, ""):
        for word, pattern, reason in TERM_CHECKS:
            if word in excepted:
                continue
            for match in pattern.finditer(text):
                start, end = max(match.start() - 12, 0), min(match.end() + 12, len(text))
                findings.append((path, word, reason, text[start:end].replace("\n", " ")))
    return findings
