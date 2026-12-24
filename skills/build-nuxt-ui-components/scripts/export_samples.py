"""Nuxt の共通部品見本を、新しい作業フォルダへ取り出す。"""
import argparse
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[1] / "assets/samples"


def _test_path(name):
    """部品IDに対応するテストを返す。"""
    stem = "app" if name == "app.vue" else re.sub(r"(?<!^)([A-Z])", r"-\1", name).lower()
    return ROOT / "tests/nuxt" / f"{stem}.test.ts"


def _select(names, components):
    """実装とテストから参照される子部品を再帰的に追加する。"""
    pending = set(names)
    selected = set()
    while pending:
        name = pending.pop()
        selected.add(name)
        for source in (components[name], _test_path(name)):
            references = set(re.findall(r"\bApp[A-Z]\w*", source.read_text(encoding="utf-8")))
            pending.update((references & components.keys()) - selected)
    return selected


def main():
    """引数と同梱物を確認してから空の作業先にコピーする。"""
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--all", action="store_true", help="見本アプリ全体")
    mode.add_argument("--component", action="append", help="部品ID。複数指定可")
    parser.add_argument("destination", type=Path, help="まだ存在しない作業フォルダ")
    args = parser.parse_args()
    components = {p.stem: p for p in (ROOT / "app/components/app").glob("*/*.vue")}
    components["app.vue"] = ROOT / "app/app.vue"
    names = set(components if args.all else args.component)
    unknown = names - components.keys()
    if unknown:
        parser.error("未登録の部品ID " + ", ".join(sorted(unknown)))
    target = args.destination.resolve()
    if target.exists() or target.is_relative_to(ROOT):
        parser.error("見本の外にある未作成のフォルダを指定してください。")

    selected = _select(names, components)
    # 自動インポート、共通スタイル、型定義、日本語辞書とテスト設定をまとめて渡す。
    files = {ROOT / name for name in (
        "package.json", "tsconfig.json", "vitest.config.ts", "nuxt.config.ts",
        "vuetify.config.ts", "tests/nuxt/setup.ts",
    )}
    for folder in ("app/assets", "app/composables", "app/utils", "app/types", "i18n"):
        files.update(p for p in (ROOT / folder).rglob("*") if p.suffix in {".ts", ".css", ".json"})
    if args.all:
        files.update((ROOT / "app/pages/index.vue", ROOT / "README.md"))
    for name in selected:
        folder = ROOT / "docs" / name
        files.update((components[name], _test_path(name)))
        if name == "AppDataTree":
            files.add(ROOT / "tests/unit/data-tree-layout.test.ts")
        if name == "AppScreenPanelLayout":
            files.add(ROOT / "tests/nuxt/use-layer.test.ts")
        files.update(folder / file for file in ("設計内容.json", "画像配置.json", "単体テスト仕様書.json"))
        for prefix in ("画面共通部品設計書", "単体テスト仕様書"):
            matches = list(folder.glob(f"{prefix}*.xlsx"))
            if len(matches) != 1:
                parser.error(f"{name} の{prefix}が一意に決まりません。")
            files.add(matches[0])
    for source in files:
        if not source.is_file() or not source.resolve().is_relative_to(ROOT):
            parser.error(f"同梱ファイルを確認してください。{source}")

    # mkdir の排他作成で、同時に指定された作業先への混在を防ぐ。
    target.mkdir(parents=True)
    for source in sorted(files):
        dest = target / source.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
    print("取り出した部品 " + ", ".join(sorted(selected)))


if __name__ == "__main__":
    main()
