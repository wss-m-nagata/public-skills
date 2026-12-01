"""セットアップの前提と、リポジトリの現状を、`gh` で読み取って JSON にまとめる。

書き込みは一切しない。各項目の取得に失敗しても止まらず、エラーを結果に残す。

使い方:
    python survey_repo.py --repo owner/name --project-owner owner [--repo-root .] [--out survey.json]
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

# Project の操作に必要なトークンのスコープ
REQUIRED_SCOPES = ["repo", "project", "read:org"]

# Issue の作成・コメントで起動するワークフローの契機
ISSUE_TRIGGERS = re.compile(r"^\s+(issues|issue_comment)\s*:", re.MULTILINE)

# ワークフローの起動条件（行頭の `on:` から、次の最上位の項目まで）
ON_BLOCK = re.compile(r"^(?:on|\"on\"|'on')\s*:(.*?)(?=^\S)", re.MULTILINE | re.DOTALL)


def _gh(args: list[str]) -> str:
    """`gh` を実行し、標準出力を返す。失敗したら例外にする。"""
    proc = subprocess.run(
        ["gh", *args], capture_output=True, text=True, encoding="utf-8"
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout).strip())
    return proc.stdout


def _linked_projects(repo: str) -> list[dict]:
    """リポジトリに紐づいている Project の番号とタイトル（Project の一覧と突き合わせて使う）。"""
    owner, name = repo.split("/", 1)
    query = (
        "query($owner:String!,$name:String!){repository(owner:$owner,name:$name)"
        "{projectsV2(first:100){nodes{number title}}}}"
    )
    out = _gh(
        [
            "api",
            "graphql",
            "-f",
            f"query={query}",
            "-f",
            f"owner={owner}",
            "-f",
            f"name={name}",
        ]
    )
    return json.loads(out)["data"]["repository"]["projectsV2"]["nodes"]


def _section(result: dict, name: str, func) -> None:
    """1項目を調べ、失敗してもエラーとして残す。"""
    try:
        result[name] = func()
    except Exception as e:  # 調査は止めずに続ける
        result[name] = {"error": str(e)}


def _auth() -> dict:
    """ログインの状態とトークンのスコープ。"""
    proc = subprocess.run(
        ["gh", "auth", "status"], capture_output=True, text=True, encoding="utf-8"
    )
    text = proc.stdout + proc.stderr
    account = re.search(r"account (\S+)", text)
    scopes = re.search(r"Token scopes:\s*(.+)", text)
    found = [s.strip(" '\"") for s in scopes.group(1).split(",")] if scopes else []
    return {
        "logged_in": proc.returncode == 0,
        "account": account.group(1) if account else "",
        "scopes": found,
        "missing_scopes": [s for s in REQUIRED_SCOPES if s not in found],
    }


def _collaborators(repo: str) -> list[dict]:
    """共同作業者と表示名・書き込み権限。"""
    out = _gh(
        [
            "api",
            f"repos/{repo}/collaborators",
            "--paginate",
            "--jq",
            ".[]|{login, push: .permissions.push}",
        ]
    )
    people = [json.loads(line) for line in out.splitlines() if line.strip()]
    for person in people:
        person["name"] = _gh(
            ["api", f"users/{person['login']}", "--jq", '.name // ""']
        ).strip()
    return people


def _parents(repo: str) -> list[dict]:
    """子 Issue を持つ Issue（既存の親子関係）。"""
    out = _gh(
        [
            "api",
            f"repos/{repo}/issues?state=all&per_page=100",
            "--paginate",
            "--jq",
            ".[]|select(.pull_request|not)|select(.sub_issues_summary.total>0)|{number,title,state,total:.sub_issues_summary.total}",
        ]
    )
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def _issue_workflows(repo_root: Path) -> list[dict]:
    """Issue の作成・コメントで起動するワークフロー。"""
    found = []
    for path in sorted((repo_root / ".github" / "workflows").glob("*.y*ml")):
        text = path.read_text(encoding="utf-8")

        # 起動条件の中だけを見る（permissions の issues: write などと取り違えないため）
        block = ON_BLOCK.search(text + "\n_end:\n")
        on_text = block.group(1) if block else ""
        triggers = sorted(set(ISSUE_TRIGGERS.findall(on_text)))
        if triggers:
            found.append(
                {
                    "file": path.relative_to(repo_root).as_posix(),
                    "triggers": triggers,
                    "uses_claude_code_action": "claude-code-action" in text,
                }
            )
    return found


def main() -> None:
    """コマンドラインから実行する。"""
    parser = argparse.ArgumentParser(
        description="セットアップの前提とリポジトリの現状を調べる（読み取りのみ）"
    )
    parser.add_argument("--repo", required=True, help="対象リポジトリ（owner/name）")
    parser.add_argument(
        "--project-owner", required=True, help="Project の所有者（組織またはユーザー）"
    )
    parser.add_argument(
        "--repo-root", type=Path, default=Path("."), help="対象リポジトリの手元のルート"
    )
    parser.add_argument(
        "--out", type=Path, help="結果の JSON の保存先（省略時は表示のみ）"
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    repo = args.repo

    # 調査
    result: dict = {"repo": repo, "project_owner": args.project_owner}
    _section(result, "gh_version", lambda: _gh(["--version"]).splitlines()[0])
    _section(result, "auth", _auth)
    _section(
        result,
        "permissions",
        lambda: json.loads(_gh(["api", f"repos/{repo}", "--jq", ".permissions"])),
    )
    _section(result, "collaborators", lambda: _collaborators(repo))
    _section(
        result,
        "projects",
        lambda: json.loads(
            _gh(
                [
                    "project",
                    "list",
                    "--owner",
                    args.project_owner,
                    "--format",
                    "json",
                    "--limit",
                    "200",
                ]
            )
        )["projects"],
    )
    _section(result, "linked_projects", lambda: _linked_projects(repo))
    _section(
        result,
        "labels",
        lambda: [
            x["name"]
            for x in json.loads(
                _gh(
                    [
                        "label",
                        "list",
                        "--repo",
                        repo,
                        "--json",
                        "name",
                        "--limit",
                        "300",
                    ]
                )
            )
        ],
    )
    _section(
        result,
        "issue_count",
        lambda: json.loads(
            _gh(
                [
                    "api",
                    f"search/issues?q=repo:{repo}+is:issue&per_page=1",
                    "--jq",
                    "{total: .total_count}",
                ]
            )
        ),
    )
    _section(
        result,
        "issue_templates",
        lambda: sorted(
            p.name for p in (args.repo_root / ".github" / "ISSUE_TEMPLATE").glob("*")
        ),
    )
    _section(result, "issue_workflows", lambda: _issue_workflows(args.repo_root))
    _section(result, "parents", lambda: _parents(repo))

    # 出力
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
