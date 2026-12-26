# 修正履歴
# 2026/12/21: --description の \\n も改行として扱い、変更内容を複数行で書けるようにした。
# 2026/12/08: 新規作成。設計内容.jsonの版数と変更履歴を、手で書かずに更新する。
"""
画面共通部品の設計内容JSONの、版数、日付、変更履歴を更新する。

使い方:
    python -X utf8 bump_ui_component_history.py <部品のフォルダ> --kind 変更 \\
        --sections "1. 概要\\n4. 入力属性" --description "開いたときのフォーカスの移動を追加。" [--author 例示担当者A]

- 新規作成中は --kind 新規 で第1.0版の1行を更新する。
- 確定後の変更は revision.task と revision.base_version を固定し、--kind 変更 を使う。
  前版から一度だけ改版し、以降は同じ版の履歴と日付を更新する。
  --sections と --description には前版からの変更全体を渡す。
- revision のない旧定義で --kind 変更 を使うと毎回改版する。
- --author を省略したときは、最後の履歴の担当者にする。
- 保存の形式は、`ui_component_json.dump_content_json` に従う（インデント2、全角スペースは \\u3000、LF）。

--sections と --description の `\\n` は、改行として扱う。
書き方は、記入要領_共通シート.md の「「変更箇所」「変更内容」は、セル内改行で1行ずつ書き、行の高さを合わせる」に従う。
  --sections    : シート名の行と、その下に `  - 項番` の行を並べる。
  --description : 1行目に対応内容、2行目以降に、変更箇所ごとの「追加／変更／削除」の行を並べる。
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ui_component_json import HISTORY_KINDS, bump_history, save_content_json  # noqa: E402


def main():
    """設計内容JSONを更新して保存する。"""
    parser = argparse.ArgumentParser(description="設計内容JSONの版数と変更履歴を更新する")
    parser.add_argument("component_dir", help="設計内容.json があるフォルダ")
    parser.add_argument("--kind", required=True, choices=HISTORY_KINDS, help="履歴の種別")
    parser.add_argument("--sections", required=True, help="変更したシート（例: \"1. 概要\\n4. 入力属性\"）")
    parser.add_argument("--description", required=True, help="変更の内容")
    parser.add_argument("--author", help="担当者（省略時は、最後の履歴の担当者）")
    args = parser.parse_args()

    path = Path(args.component_dir) / "設計内容.json"
    if not path.exists():
        raise SystemExit(f"見つかりません: {path}")
    content = json.loads(path.read_text(encoding="utf-8"))
    try:
        updated = bump_history(
            content, args.kind, args.sections.replace("\\n", "\n"), args.description.replace("\\n", "\n"), args.author
        )
    except ValueError as error:
        raise SystemExit(f"更新できません: {error}")
    save_content_json(path, updated)
    print(f"更新しました: {path}（{content['meta']['version']} → {updated['meta']['version']}）")


if __name__ == "__main__":
    main()
