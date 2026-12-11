"""設定された分類ラベルだけを Issue に付ける。"""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path


def github(*args, allow_missing=False):
    result = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        if allow_missing and ("404" in result.stderr or "No parent issue" in result.stderr):
            return None
        raise RuntimeError(f"GitHub の読み取りまたはラベル付与に失敗しました: {result.stderr.strip()}")
    return json.loads(result.stdout) if result.stdout.strip() else None


def validate(settings):
    labels = settings.get("labels", [])
    if not labels or any(not isinstance(x.get("name"), str) or not x["name"].strip()
                         or not isinstance(x.get("description"), str) or not x["description"].strip()
                         for x in labels):
        raise ValueError("分類ラベルごとに名前と判定基準を指定してください。")
    names = [item["name"] for item in labels]
    if len(set(names)) != len(names):
        raise ValueError("分類ラベル名が重複しています。")
    levels = settings.get("wbs_level1")
    parent = settings.get("parent_title")
    if (not isinstance(levels, list) or not levels
            or any(not isinstance(value, str) or not value.strip() for value in levels)
            or not isinstance(parent, str) or not parent.strip()):
        raise ValueError("対象のWBS区分と親Issue名を指定してください。")
    return names


def target(issue, parent, settings):
    """WBS行の区分か、実際に紐づく親Issueで対象を確認する。"""
    body = issue.get("body") or ""
    if "WBS から起票した Issue です。" in body:
        for line in body.splitlines():
            match = re.fullmatch(r"\|\s*階層\s*\|\s*(.*?)\s*\|", line)
            if match and match.group(1).split(" ＞ ")[0].strip() in settings["wbs_level1"]:
                return True
    return bool(parent and parent.get("title") == settings["parent_title"])


def inspect(repo, number, settings):
    issue = github("issue", "view", str(number), "--repo", repo, "--json", "number,title,body,labels")
    parent = github("api", f"repos/{repo}/issues/{number}/parent", allow_missing=True)
    names = set(validate(settings))
    assigned = {label["name"] for label in issue.get("labels", [])}
    return issue, target(issue, parent, settings) and not (names & assigned)


def prepare(repo, number, settings):
    issue, allowed = inspect(repo, number, settings)
    if not allowed:
        return None
    return {"issue": {"title": issue["title"], "body": issue.get("body") or ""},
            "labels": settings["labels"]}


def apply(repo, number, settings, result):
    names = validate(settings)
    choice = result.get("choice")
    if choice is None:
        print("判定できないため、ラベルを付けません。")
        return
    if isinstance(choice, bool) or not isinstance(choice, int) or not 0 <= choice < len(names):
        raise ValueError("AI の判定結果が設定されたラベルの範囲外です。")
    _, allowed = inspect(repo, number, settings)
    if not allowed:
        print("対象外または分類済みのため、変更しません。")
        return
    existing = github("label", "list", "--repo", repo, "--limit", "1000", "--json", "name")
    if names[choice] not in {x["name"] for x in existing}:
        raise ValueError("判定されたラベルがリポジトリにありません。")
    subprocess.run(["gh", "issue", "edit", str(number), "--repo", repo, "--add-label", names[choice]], check=True)


def main():
    parser = argparse.ArgumentParser(description="Issue の分類ラベルを準備・反映する")
    parser.add_argument("mode", choices=["prepare", "apply"])
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    settings = cfg["issue_classification"]
    if not settings.get("enabled"):
        raise ValueError("Issue のAI分類は有効になっていません。")
    raw = os.environ.get("ISSUE_NUMBER", "")
    if not re.fullmatch(r"[1-9][0-9]*", raw):
        raise ValueError("Issue 番号が不正です。")
    if args.mode == "prepare":
        context = prepare(cfg["repository"], int(raw), settings)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            output.write("eligible=" + ("true" if context else "false") + "\n")
            if context:
                output.write("context=" + json.dumps(context, ensure_ascii=True, separators=(",", ":")) + "\n")
    else:
        apply(cfg["repository"], int(raw), settings, json.loads(os.environ.get("TRIAGE_RESULT", "{}")))


if __name__ == "__main__":
    main()
