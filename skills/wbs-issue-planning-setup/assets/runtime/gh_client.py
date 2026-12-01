"""`gh` コマンドで GitHub の Issue・サブ Issue・Project を操作する。

Revision History:
    2026/11/30: WBS 由来の Issue にラベルを付けられるようにした。

レート制限に当たったときは RateLimited を送出し、呼び出し側は待たずに打ち切る。
"""

import json
import os
import subprocess
from dataclasses import dataclass, field

# Actions では、実行環境が GH_TOKEN を別のトークンに置き換える場合があるため、
# Issue と Project を操作するトークンは WBS_ISSUE_TOKEN で受け取り、あれば gh に使う。
if os.environ.get("WBS_ISSUE_TOKEN"):
    os.environ["GH_TOKEN"] = os.environ["WBS_ISSUE_TOKEN"]

# レート制限と判断するエラーの文言
RATE_LIMIT_MARKERS = ("rate limit", "secondary rate", "abuse detection", "HTTP 429")


class GhError(RuntimeError):
    """`gh` コマンドの失敗。"""


class RateLimited(GhError):
    """レート制限に当たった。"""


@dataclass
class ProjectRef:
    """Project の参照情報。"""

    # Project の番号
    number: int
    # Project のノード ID
    node_id: str
    # 項目名から項目 ID への対応
    fields: dict[str, str] = field(default_factory=dict)


class Gh:
    """リポジトリと Project の所有者を固定して `gh` を呼ぶ。"""

    def __init__(self, repo: str, project_owner: str):
        """初期化する。

        Args:
            repo: 対象リポジトリ（owner/name）。
            project_owner: Project の所有者（組織またはユーザー）。
        """
        self.repo = repo
        self.project_owner = project_owner
        self._projects: dict[str, ProjectRef] = {}

    def _run(self, args: list[str], stdin: str | None = None) -> str:
        """`gh` を実行し、標準出力を返す。"""
        proc = subprocess.run(
            ["gh", *args], input=stdin, capture_output=True, text=True, encoding="utf-8"
        )
        if proc.returncode != 0:
            message = (proc.stderr or proc.stdout).strip()
            if any(m.lower() in message.lower() for m in RATE_LIMIT_MARKERS):
                raise RateLimited(message)
            raise GhError(f"gh {' '.join(args[:3])} ...: {message}")
        return proc.stdout

    def _json(self, args: list[str]):
        """`gh` を実行し、JSON として返す。"""
        return json.loads(self._run(args) or "null")

    # ---- Issue ----

    def issue_url(self, number: int) -> str:
        """Issue の URL。"""
        return f"https://github.com/{self.repo}/issues/{number}"

    def create_issue(
        self, title: str, body: str, assignee: str = "", label: str = ""
    ) -> int:
        """Issue を作り、番号を返す。"""
        args = [
            "issue",
            "create",
            "--repo",
            self.repo,
            "--title",
            title,
            "--body-file",
            "-",
        ]
        if assignee:
            args += ["--assignee", assignee]
        if label:
            args += ["--label", label]
        url = self._run(args, stdin=body).strip().splitlines()[-1]
        return int(url.rstrip("/").rsplit("/", 1)[-1])

    def find_open_issue(self, title: str) -> int | None:
        """タイトルが完全に一致する未完了の Issue を探す。"""
        found = self._json(
            [
                "issue",
                "list",
                "--repo",
                self.repo,
                "--state",
                "open",
                "--search",
                f'"{title}" in:title',
                "--json",
                "number,title",
                "--limit",
                "50",
            ]
        )
        for issue in found or []:
            if issue["title"] == title:
                return issue["number"]
        return None

    def edit_body(self, number: int, body: str) -> None:
        """Issue の本文を置き換える。"""
        self._run(
            ["issue", "edit", str(number), "--repo", self.repo, "--body-file", "-"],
            stdin=body,
        )

    def edit_title(self, number: int, title: str) -> None:
        """Issue のタイトルを置き換える。"""
        self._run(
            ["issue", "edit", str(number), "--repo", self.repo, "--title", title]
        )

    def add_assignee(self, number: int, account: str) -> None:
        """担当者を追加する。"""
        self._run(
            [
                "issue",
                "edit",
                str(number),
                "--repo",
                self.repo,
                "--add-assignee",
                account,
            ]
        )

    def assignees(self, number: int) -> list[str]:
        """現在の担当者のアカウント一覧。"""
        data = self._json(
            ["issue", "view", str(number), "--repo", self.repo, "--json", "assignees"]
        )
        return [a["login"] for a in data["assignees"]]

    def comment(self, number: int, body: str) -> None:
        """コメントを投稿する。"""
        self._run(
            ["issue", "comment", str(number), "--repo", self.repo, "--body-file", "-"],
            stdin=body,
        )

    def _issue_id(self, number: int) -> int:
        """サブ Issue の API で使う Issue の ID。"""
        return int(
            self._run(
                ["api", f"repos/{self.repo}/issues/{number}", "--jq", ".id"]
            ).strip()
        )

    def add_sub_issue(
        self, parent: int, child: int, replace_parent: bool = False
    ) -> None:
        """子 Issue を親に付ける。replace_parent なら、今の親から付け替える。"""
        args = [
            "api",
            "-X",
            "POST",
            f"repos/{self.repo}/issues/{parent}/sub_issues",
            "-F",
            f"sub_issue_id={self._issue_id(child)}",
        ]
        if replace_parent:
            args += ["-F", "replace_parent=true"]
        self._run(args)

    def ensure_label(self, name: str, description: str) -> None:
        """ラベルが無ければ作る（あるときは、既存の設定を変えない）。"""
        try:
            self._run(["api", f"repos/{self.repo}/labels/{name}", "--jq", ".name"])
        except RateLimited:
            raise
        except GhError as e:
            if not any(m in str(e) for m in ("404", "Not Found")):
                raise
            self._run(
                [
                    "label",
                    "create",
                    name,
                    "--repo",
                    self.repo,
                    "--description",
                    description,
                ]
            )

    def add_label(self, number: int, name: str) -> None:
        """Issue にラベルを付ける。"""
        self._run(
            ["issue", "edit", str(number), "--repo", self.repo, "--add-label", name]
        )

    def remove_label(self, number: int, name: str) -> None:
        """Issue からラベルを外す。"""
        self._run(
            ["issue", "edit", str(number), "--repo", self.repo, "--remove-label", name]
        )

    def close_issue(self, number: int, reason: str) -> None:
        """Issue を閉じる。reason は completed（完了）または not planned（計画しない）。"""
        self._run(
            ["issue", "close", str(number), "--repo", self.repo, "--reason", reason]
        )

    def get_body(self, number: int) -> str:
        """Issue の本文。"""
        data = self._json(
            ["issue", "view", str(number), "--repo", self.repo, "--json", "body"]
        )
        return data["body"] or ""

    def issue_info(self, number: int) -> dict | None:
        """Issue の現状（開閉・タイトル・親・担当者）。存在しなければ None。"""
        try:
            out = self._run(
                [
                    "api",
                    f"repos/{self.repo}/issues/{number}",
                    "--jq",
                    "{state, state_reason, title, assignees: [.assignees[].login]}",
                ]
            )
        except RateLimited:
            raise
        except GhError as e:
            if any(m in str(e) for m in ("404", "410", "Not Found", "Gone")):
                return None
            raise
        info = json.loads(out)
        # 親は専用エンドポイントで取得する。親のない Issue は 404 を返す。
        try:
            parent = self._json(["api", f"repos/{self.repo}/issues/{number}/parent"])
            info["parent"] = parent["number"]
        except RateLimited:
            raise
        except GhError as e:
            if "404" not in str(e):
                raise
            info["parent"] = None
        return info

    # ---- Project ----

    def project(
        self,
        title: str,
        date_fields: list[str],
        create: bool,
        link_repository: bool = False,
    ) -> ProjectRef | None:
        """タイトルの Project を探す。create なら、無いときに作り、日付項目をそろえる。

        link_repository が真なら、Project をリポジトリに紐づける（すでに紐づいていれば何もしない）。
        """
        if title in self._projects:
            return self._projects[title]

        # 既存の Project を探す
        listed = self._json(
            [
                "project",
                "list",
                "--owner",
                self.project_owner,
                "--format",
                "json",
                "--limit",
                "200",
            ]
        )
        ref = None
        for p in listed["projects"]:
            if p["title"] == title:
                ref = ProjectRef(number=p["number"], node_id=p["id"])
        if ref is None:
            if not create:
                return None
            made = self._json(
                [
                    "project",
                    "create",
                    "--owner",
                    self.project_owner,
                    "--title",
                    title,
                    "--format",
                    "json",
                ]
            )
            ref = ProjectRef(number=made["number"], node_id=made["id"])

        # 日付項目をそろえる
        fields = self._json(
            [
                "project",
                "field-list",
                str(ref.number),
                "--owner",
                self.project_owner,
                "--format",
                "json",
            ]
        )
        ref.fields = {f["name"]: f["id"] for f in fields["fields"]}
        for name in date_fields:
            if name not in ref.fields:
                if not create:
                    raise GhError(f"Project「{title}」に日付項目「{name}」がありません")
                made = self._json(
                    [
                        "project",
                        "field-create",
                        str(ref.number),
                        "--owner",
                        self.project_owner,
                        "--name",
                        name,
                        "--data-type",
                        "DATE",
                        "--format",
                        "json",
                    ]
                )
                ref.fields[name] = made["id"]
        if link_repository:
            self.link_project(ref)
        self._projects[title] = ref
        return ref

    def link_project(self, ref: ProjectRef) -> None:
        """Project をリポジトリに紐づける。すでに紐づいていれば何もしない。"""
        owner, name = self.repo.split("/", 1)
        query = (
            "query($owner:String!,$name:String!){repository(owner:$owner,name:$name)"
            "{projectsV2(first:100){nodes{number}}}}"
        )
        linked = self._json(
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
        )["data"]["repository"]["projectsV2"]["nodes"]
        if ref.number in {n["number"] for n in linked}:
            return
        self._run(
            [
                "project",
                "link",
                str(ref.number),
                "--owner",
                self.project_owner,
                "--repo",
                self.repo,
            ]
        )

    def add_to_project(self, ref: ProjectRef, number: int) -> str:
        """Issue を Project に追加し、項目 ID を返す。

        すでに入っているとき（Project の自動設定が、先に追加した場合など）は、成功とみなす。
        1回やり直し、それでも同じエラーなら、Project の項目の一覧から、項目 ID を探す。
        """
        args = [
            "project",
            "item-add",
            str(ref.number),
            "--owner",
            self.project_owner,
            "--url",
            self.issue_url(number),
            "--format",
            "json",
        ]
        for attempt in range(2):
            try:
                return self._json(args)["id"]
            except RateLimited:
                raise
            except GhError as e:
                if "already exists" not in str(e):
                    raise
        # 追加ではなく、すでにある項目の ID を探す
        listed = self._json(
            [
                "project",
                "item-list",
                str(ref.number),
                "--owner",
                self.project_owner,
                "--format",
                "json",
                "--limit",
                "1000",
            ]
        )
        for item in listed["items"]:
            if item.get("content", {}).get("number") == number:
                return item["id"]
        raise GhError(
            f"#{number} は Project に入っているはずですが、項目が見つかりません"
        )

    def set_date(
        self, ref: ProjectRef, item_id: str, field_name: str, value: str
    ) -> None:
        """Project の日付項目を設定する。value が空なら値を消す。"""
        args = [
            "project",
            "item-edit",
            "--id",
            item_id,
            "--project-id",
            ref.node_id,
            "--field-id",
            ref.fields[field_name],
        ]
        args += ["--date", value] if value else ["--clear"]
        self._run(args)
