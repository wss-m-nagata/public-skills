"""`gh` コマンドで GitHub の Issue・サブ Issue・Project を操作する。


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

# コメントの投稿・編集に使うトークンの環境変数名。あれば、コメントはそのトークンの持ち主（Actions のボットなど）が投稿する。
# 無ければ、GH_TOKEN を使う。
COMMENT_TOKEN_ENV = "WBS_COMMENT_TOKEN"

# レート制限と判断するエラーの文言
RATE_LIMIT_MARKERS = ("rate limit", "secondary rate", "abuse detection", "HTTP 429")


# Project の選択肢に使える色
STATUS_COLORS = {"GRAY", "BLUE", "GREEN", "YELLOW", "ORANGE", "RED", "PINK", "PURPLE"}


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

    def _run(
        self, args: list[str], stdin: str | None = None, token: str | None = None
    ) -> str:
        """`gh` を実行し、標準出力を返す。

        Args:
            args: `gh` の引数。
            stdin: 標準入力に渡す文字列。
            token: この実行だけに使うトークン。None なら、環境の GH_TOKEN を使う。
        """
        env = {**os.environ, "GH_TOKEN": token} if token else None
        proc = subprocess.run(
            ["gh", *args],
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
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
        self._run(["issue", "edit", str(number), "--repo", self.repo, "--title", title])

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

    def comment(self, number: int, body: str) -> int:
        """コメントを投稿し、コメントの ID を返す。

        Args:
            number: Issue 番号。
            body: コメントの本文。

        Returns:
            投稿したコメントの ID（`edit_comment` で使う）。
        """
        # 投稿（gh は、コメントの URL を標準出力に返す）
        url = self._run(
            ["issue", "comment", str(number), "--repo", self.repo, "--body-file", "-"],
            stdin=body,
            token=os.environ.get(COMMENT_TOKEN_ENV),
        ).strip()

        # URL の末尾（#issuecomment-<ID>）から ID を取り出す
        marker = "#issuecomment-"
        if marker not in url:
            raise GhError(f"コメントの URL から ID を取り出せません: {url}")
        return int(url.rsplit(marker, 1)[-1])

    def edit_comment(self, comment_id: int, body: str) -> None:
        """コメントの本文を置き換える（編集では、Claude のワークフローは起動しない）。

        Args:
            comment_id: コメントの ID（`comment` の戻り値）。
            body: 新しい本文。
        """
        self._run(
            [
                "api",
                "-X",
                "PATCH",
                f"repos/{self.repo}/issues/comments/{comment_id}",
                "-F",
                "body=@-",
            ],
            stdin=body,
            token=os.environ.get(COMMENT_TOKEN_ENV),
        )

    def issue_comments(self, number: int) -> list[dict]:
        """Issue の全コメントを、投稿順に返す。

        Args:
            number: Issue 番号。

        Returns:
            コメントの一覧。各要素は id（GraphQL の node id）、url、author（アカウント名）、
            body、isMinimized（最小化済みか）を持つ。
        """
        data = self._json(
            ["issue", "view", str(number), "--repo", self.repo, "--json", "comments"]
        )
        return [
            {
                "id": c["id"],
                "url": c["url"],
                "author": (c.get("author") or {}).get("login", ""),
                "body": c["body"],
                "isMinimized": c["isMinimized"],
            }
            for c in data["comments"]
        ]

    def comment_log(self, number: int) -> list[dict]:
        """Issue のコメントを、投稿者の種類と投稿日時つきで、投稿順に返す。

        `gh issue view` はボットの名前から `[bot]` を外すため、REST API で投稿者の種類を取る。

        Args:
            number: Issue 番号。

        Returns:
            コメントの一覧。各要素は author（アカウント名）、is_bot（ボットの投稿か）、
            body、createdAt（投稿日時。ISO 8601 の UTC）を持つ。
        """
        out = self._run(
            [
                "api",
                f"repos/{self.repo}/issues/{number}/comments",
                "--paginate",
                "--jq",
                ".[] | {author: .user.login, is_bot: (.user.type == \"Bot\"), body: .body, createdAt: .created_at}",
            ]
        )
        return [json.loads(line) for line in out.splitlines() if line.strip()]

    def all_issues(self, limit: int = 5000) -> list[dict]:
        """リポジトリの Issue を、開閉を問わず返す。

        Args:
            limit: 取得する件数の上限。

        Returns:
            Issue の一覧。各要素は number、title、state（OPEN / CLOSED）、
            stateReason（COMPLETED / NOT_PLANNED など）、closedAt（閉じた日時。ISO 8601 の UTC）、
            assignees（アカウント名の一覧）を持つ。
        """
        data = self._json(
            [
                "issue",
                "list",
                "--repo",
                self.repo,
                "--state",
                "all",
                "--limit",
                str(limit),
                "--json",
                "number,title,state,stateReason,closedAt,assignees",
            ]
        )
        return [
            {**issue, "assignees": [a["login"] for a in issue["assignees"]]}
            for issue in data
        ]

    def minimize_comment(self, node_id: str, classifier: str) -> None:
        """コメントを最小化（折りたたみ）する。内容は残る。

        Args:
            node_id: コメントの GraphQL の node id（`issue_comments` の id）。
            classifier: 最小化の理由。RESOLVED（解決済み）または OUTDATED（古い）。
        """
        self._run(
            [
                "api",
                "graphql",
                "-f",
                "query=mutation($id:ID!,$c:ReportedContentClassifiers!){"
                "minimizeComment(input:{subjectId:$id,classifier:$c})"
                "{minimizedComment{isMinimized}}}",
                "-f",
                f"id={node_id}",
                "-f",
                f"c={classifier}",
            ]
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

    def project_statuses(self, ref: ProjectRef) -> dict[int, str]:
        """Project の項目ごとの Status を、Issue 番号から引ける辞書で返す。

        Args:
            ref: Project の参照情報。

        Returns:
            Issue 番号から Status（例 Todo）への対応。Status が未設定の項目は空文字。
        """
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
        return {
            item["content"]["number"]: item.get("status", "")
            for item in listed["items"]
            if item.get("content", {}).get("number") is not None
        }

    def project_items(self, ref: ProjectRef) -> list[dict]:
        """Project にある Issue の項目を返す（下書き・Pull Request は除く）。

        Args:
            ref: Project の参照情報。

        Returns:
            項目の一覧。各要素は number、title、repository（owner/name）、status（未設定は空文字）を持つ。
        """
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
        return [
            {
                "number": item["content"]["number"],
                "title": item["content"].get("title", ""),
                "repository": item["content"].get("repository", ""),
                "status": item.get("status", ""),
            }
            for item in listed["items"]
            if item.get("content", {}).get("type") == "Issue"
        ]

    def status_options(self, ref: ProjectRef) -> tuple[str, list[dict]]:
        """Project の Status 項目の ID と、選択肢の一覧（id・name・color・description）を返す。"""
        data = self._json(
            [
                "api",
                "graphql",
                "-f",
                "query=query($id:ID!){node(id:$id){... on ProjectV2{"
                'field(name:"Status"){... on ProjectV2SingleSelectField{'
                "id options{id name color description}}}}}}",
                "-f",
                f"id={ref.node_id}",
            ]
        )
        found = (data["data"]["node"] or {}).get("field")
        if not found:
            raise GhError(f"Project（{ref.number}）に、選択式の Status 項目がありません")
        return found["id"], found["options"]

    def ensure_status_options(
        self, ref: ProjectRef, specs: list, apply: bool
    ) -> tuple[list[str], list[str]]:
        """Status の選択肢を、指定どおりにそろえる。足りないものを足し、説明・色が違うものを更新する。

        既存の選択肢は、id を保ったまま残す。指定にない既存の選択肢は、最後に残す。
        説明・色は、指定したものだけを反映する（指定がなければ、既存の値を残す）。

        Args:
            ref: 対象の Project。
            specs: あるべき選択肢（この順に並べる）。名前の文字列、または name・description・color の辞書。
                名前の大文字小文字は区別しない。
            apply: True なら書き込む。False なら、予定を返すだけ。

        Returns:
            （足した名前, 更新した名前）。書き込まないときは、足す・更新する予定。
        """
        # 指定の読み込みと検査
        wanted = [{"name": s} if isinstance(s, str) else dict(s) for s in specs]
        for w in wanted:
            if w.get("color") is not None and w["color"] not in STATUS_COLORS:
                raise GhError(f"色「{w['color']}」は使えません: {sorted(STATUS_COLORS)}")

        field_id, current = self.status_options(ref)
        by_name = {o["name"].lower(): o for o in current}

        # 新しい一覧（既存は id を引き継ぎ、指定された説明・色だけを反映する）
        added, updated, options = [], [], []
        for w in wanted:
            old = by_name.get(w["name"].lower())
            if old is None:
                added.append(w["name"])
                options.append(
                    {
                        "name": w["name"],
                        "color": w.get("color") or "GRAY",
                        "description": w.get("description") or "",
                    }
                )
                continue
            merged = dict(old)
            for key in ("description", "color"):
                if w.get(key) is not None:
                    merged[key] = w[key]
            if merged != old:
                updated.append(old["name"])
            options.append(merged)
        keys = {w["name"].lower() for w in wanted}
        options += [o for o in current if o["name"].lower() not in keys]
        if (not added and not updated) or not apply:
            return added, updated

        # 書き込み
        body = {
            "query": "mutation($f:ID!,$o:[ProjectV2SingleSelectFieldOptionInput!]!){"
            "updateProjectV2Field(input:{fieldId:$f,singleSelectOptions:$o})"
            "{projectV2Field{... on ProjectV2SingleSelectField{id}}}}",
            "variables": {"f": field_id, "o": options},
        }
        self._run(["api", "graphql", "--input", "-"], stdin=json.dumps(body))

        # 既存の選択肢の id が変わっていないことを確かめる（変わると、項目の値が外れる）
        _, after = self.status_options(ref)
        after_ids = {o["name"].lower(): o["id"] for o in after}
        changed = [
            o["name"] for o in current if after_ids.get(o["name"].lower()) != o["id"]
        ]
        if changed:
            raise GhError(
                f"既存の選択肢の id が変わりました（項目の値が外れた恐れがあります）: {changed}"
            )
        return added, updated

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

    def remove_from_project(self, ref: ProjectRef, item_id: str) -> bool:
        """Project から項目を外す（Issue は消さない）。

        Args:
            ref: 外す元の Project。
            item_id: Project の項目 ID。

        Returns:
            外したら True。項目がすでに無かった（人が外した場合など）なら False。
        """
        try:
            self._run(
                [
                    "project",
                    "item-delete",
                    str(ref.number),
                    "--owner",
                    self.project_owner,
                    "--id",
                    item_id,
                ]
            )
        except RateLimited:
            raise
        except GhError as e:
            if "Could not resolve to a node" not in str(e):
                raise
            return False
        return True

    def set_status(self, ref: ProjectRef, item_id: str, name: str) -> None:
        """Project の項目の Status を、選択肢の名前で設定する。

        Args:
            ref: 対象の Project。
            item_id: Project の項目 ID。
            name: Status の選択肢の名前（大文字小文字は区別しない）。

        Raises:
            GhError: その名前の選択肢が、Project に無いとき。
        """
        field_id, options = self.status_options(ref)
        found = [o for o in options if o["name"].lower() == name.lower()]
        if not found:
            raise GhError(f"Project（{ref.number}）の Status に「{name}」がありません")
        self._run(
            [
                "project",
                "item-edit",
                "--id",
                item_id,
                "--project-id",
                ref.node_id,
                "--field-id",
                field_id,
                "--single-select-option-id",
                found[0]["id"],
            ]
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
