"""セットアップ先に WBS 由来 Issue の識別ラベルを用意する。

Revision History:
    2026/11/30: 既存ラベルを変更せず、必要な場合だけ作成する。
      - 作業計画の確定を示すラベル（plan:confirmed）も用意する。
"""

import argparse
import subprocess
import sys


# 用意するラベル（名前, 説明）。確定のラベルの名前は、設定の handoff.label に合わせる。
LABELS = [
    ("wbs-issue", "WBS の行から自動生成した Issue"),
    ("plan:confirmed", "作業計画が確定した Issue（担当者と AI が合意済み）"),
]


def main() -> None:
    """対象リポジトリを調べ、同名ラベルがなければ作成する。"""
    parser = argparse.ArgumentParser(description="WBS 由来 Issue のラベルを用意する")
    parser.add_argument("--repo", required=True, help="対象リポジトリ（owner/name）")
    parser.add_argument("--dry-run", action="store_true", help="作成せずに予定を表示する")
    args = parser.parse_args()

    # 全ページから名前を取得し、既存ラベルの設定は変更しない。
    result = subprocess.run(
        ["gh", "api", "--paginate", f"repos/{args.repo}/labels?per_page=100", "--jq", ".[].name"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    existing = set(result.stdout.splitlines())
    for name, description in LABELS:
        if name in existing:
            print(f"{name} は作成済みです。既存のラベルを使用します。")
        elif args.dry_run:
            print(f"{name} を作成します（dry-run）。")
        else:
            subprocess.run(
                ["gh", "label", "create", name, "--repo", args.repo, "--description", description],
                check=True,
            )
            print(f"{name} を作成しました。")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
