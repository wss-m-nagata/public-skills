# 修正履歴
# 2026/12/07: 新規作成。既存の画面共通部品設計書を、設計内容.jsonから作り直す手順をまとめた。
# 2026/12/08: 部品名が変わったとき、設計書のファイル名も新しい名前にするようにした。
"""
既存の画面共通部品設計書（xlsx）を、設計内容JSONと画像配置JSONから作り直して上書きする。

使い方:
    python -X utf8 rebuild_ui_component_design.py <生成元の部品フォルダ> <設計書xlsx> [--images <画像フォルダ>]

手順:
  1. 画像のフォルダが指定されなければ、既存のxlsxから、画像配置JSONの枠にある画像を取り出す。
  2. 設計内容JSONから、土台のxlsxを作る。
  3. 画像と要素IDを配置して、作業版を作る。
  4. 作業版で、既存のxlsxを置き換える。
  5. 設計内容JSONの部品IDと部品名から求めたファイル名が、既存のxlsxと違うときは、新しい名前で作り、古い名前のxlsxは、置き換えたあとに取り除く。

xlsxがExcelで開かれている（`~$`で始まるロックファイルがある）ときは、何も変更せずに止める。
古い名前と新しい名前の、どちらが開かれていても、止める。
新しい名前のxlsxが、すでに別にあるときも、上書きせずに止める。
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ui_component_json import check_terms, workbook_name  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent


def _run(script, *arguments):
    """スクリプトを実行し、失敗したときは、出力を示して止める。"""
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(SCRIPTS / script), *map(str, arguments)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
    )
    if result.returncode != 0:
        raise SystemExit(f"{script} が失敗しました。\n{result.stdout}")
    return result.stdout


def main():
    """設計書を作り直す。"""
    parser = argparse.ArgumentParser(description="既存の画面共通部品設計書を、JSONから作り直す")
    parser.add_argument("component_dir", help="設計内容.json と 画像配置.json があるフォルダ")
    parser.add_argument("workbook", help="作り直して上書きする設計書のxlsx")
    parser.add_argument("--images", help="画像を取り出し済みのフォルダ（省略時は、既存のxlsxから取り出す）")
    parser.add_argument("--baseline", help="対応開始前の確定版Excel")
    args = parser.parse_args()

    component = Path(args.component_dir)
    workbook = Path(args.workbook)
    content = component / "設計内容.json"
    layout = component / "画像配置.json"
    for path in (content, layout, workbook):
        if not path.exists():
            raise SystemExit(f"見つかりません: {path}")
    # 部品IDと部品名から、設計書のファイル名を求める。部品名が変わっていれば、新しい名前で作る
    definition_json = json.loads(content.read_text(encoding="utf-8"))
    target = workbook.parent / workbook_name(definition_json)
    revision = definition_json.get("revision")
    if revision is not None:
        from issue_revision import check_revision
        meta = definition_json["meta"]
        check_revision(revision, meta["version"], args.baseline, target, meta["history"])
        if workbook.resolve() == Path(args.baseline).resolve():
            raise ValueError("前版の写しを作業用に使ってください。")
    renamed = target.name != workbook.name
    if renamed and target.exists():
        raise SystemExit(f"新しい名前のファイルが、すでにあります。確認してください: {target}")
    # Excelで開かれている間は、上書きできない（古い名前と新しい名前の両方を調べる）
    for path in (workbook, target):
        if (path.parent / f"~${path.name}").exists():
            raise SystemExit(f"Excelで開かれています。閉じてから、もう一度実行してください: {path}")

    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        images = Path(args.images) if args.images else work / "images"
        if not args.images:
            images.mkdir()
            _run("extract_ui_layout_images.py", workbook, layout, images)
        base = work / "base.xlsx"
        _run("build_ui_component_design.py", base, "--content", content)
        # 画像の名前は、画像配置JSONと同じフォルダを基準に探すため、画像のフォルダにJSONを置く
        definition = images / "画像配置.json"
        if definition.resolve() != layout.resolve():
            shutil.copy(layout, definition)
        manifest = work / "jobs.json"
        final = work / "final.xlsx"
        manifest.write_text(json.dumps({"jobs": [{"source": str(base), "definition": str(definition), "output": str(final)}]}), encoding="utf-8")
        _run("batch_annotate_ui_layout.py", manifest)
        comparisons = (revision or {}).get("comparisons", [])
        if comparisons:
            from layout_comparison import add_comparisons
            add_comparisons(final, target, args.baseline, comparisons)
        else:
            shutil.copy(final, target)
    # 名前が変わったときは、古い名前のファイルを取り除く（新しい名前のファイルを作れたあとに行う）
    if renamed:
        workbook.unlink()
        print(f"部品名の変更に合わせて、ファイル名を変えました: {workbook.name} → {target.name}")
    print(f"作り直しました: {target}")
    # 用語の規則に反しそうな語は、警告として示す（作り直しは止めない）
    for path, word, reason, around in check_terms(definition_json):
        print(f"警告: 「{word}」{path}: …{around}…（{reason}）", file=sys.stderr)


if __name__ == "__main__":
    main()
