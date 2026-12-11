"""承認済みの設定から、実行プログラム・設定・Actions（同期・日次レポート）・運用スキル（作業計画・進捗レポート）を、対象リポジトリへ配置する。

既存のファイルと内容が違う場合は上書きせずに知らせる（--force のときだけ上書きする）。

使い方:
    python generate.py --config <work_dir>/config.json [--repo-root .] [--dry-run] [--force]
"""

import argparse
import json
import re
import sys
from pathlib import Path

# スキルの assets のフォルダ
ASSETS = Path(__file__).resolve().parent.parent / "assets"

# 配置する実行プログラム
RUNTIME_FILES = [
    "wbs_analyze.py",
    "link_table.py",
    "gh_client.py",
    "decisions.py",
    "sync.py",
    "wbs_issue.py",
    "alerts.py",
    "business_days.py",
    "progress_report.py",
    "pyproject.toml",
]

# 既定の実行時刻（日本時間）
DEFAULT_SCHEDULE = ["08:00", "12:30", "17:00"]

# 日次の進捗レポートの既定の実行時刻（日本時間。朝の同期のあと）
DEFAULT_DAILY_REPORT_TIME = "08:30"

# GitHub アプリの Client ID を入れる変数と、秘密鍵を入れるシークレットの既定の名前
DEFAULT_APP_CLIENT_ID_VARIABLE = "WBS_APP_CLIENT_ID"
DEFAULT_APP_PRIVATE_KEY_SECRET = "WBS_APP_PRIVATE_KEY"

# 日次レポートのワークフローと、進捗レポートの運用スキルの既定の置き場
DEFAULT_DAILY_REPORT_WORKFLOW = ".github/workflows/wbs-daily-report.yml"
DEFAULT_PROGRESS_REPORT_SKILL_DIR = ".claude/skills/wbs-progress-report"

# 日本時間と UTC の差（時間）
JST_OFFSET_HOURS = 9


def cron_lines(times: list[str], weekdays_only: bool) -> str:
    """日本時間の時刻の一覧を、UTC の cron の行にする。

    日本時間の 9 時より前は UTC では前日になるため、平日の指定（月〜金）を1日ずらす。
    """
    lines = []
    for text in times:
        hour, minute = (int(v) for v in text.split(":"))
        utc_hour = hour - JST_OFFSET_HOURS
        days = "1-5" if weekdays_only else "*"
        if utc_hour < 0:
            utc_hour += 24
            days = "0-4" if weekdays_only else "*"
        lines.append(f'    - cron: "{minute} {utc_hour} * * {days}"  # 日本時間 {text}')
    return "\n".join(lines)


def render(template: str, values: dict[str, str]) -> str:
    """テンプレートの {{名前}} を値に置き換える。置き換え残しはエラーにする。"""
    for name, value in values.items():
        template = template.replace("{{" + name + "}}", value)
    if "{{" in template.replace("${{", ""):
        raise ValueError("テンプレートに置き換えていない値があります")
    return template


def wbs_auth_steps(actions: dict) -> str:
    """WBS の取得に必要な認証の steps（YAML。6文字の字下げ）を作る。

    手書きの `wbs_auth_steps` があれば、それを優先する。
    `wbs_auth` が `google_wif` なら、Workload Identity 連携の認証の steps を組み立てる。
    どちらも無ければ、空（認証が要らない WBS）。
    """
    # 手書きの steps（特殊な認証用）
    if actions.get("wbs_auth_steps"):
        return actions["wbs_auth_steps"]

    # 簡単な指定から組み立てる
    auth = actions.get("wbs_auth")
    if not auth:
        return ""
    if auth.get("type") != "google_wif":
        raise ValueError("actions.wbs_auth.type は google_wif だけを指定できます")
    names = {}
    for key in ("provider_variable", "service_account_variable"):
        value = auth.get(key, "")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
            raise ValueError(
                f"actions.wbs_auth.{key} は変数名（英数字と _）で指定してください"
            )
        names[key] = value
    return "\n".join(
        [
            "      - name: Authenticate to Google Cloud",
            "        id: auth",
            "        uses: google-github-actions/auth@v2",
            "        with:",
            "          workload_identity_provider: ${{ vars."
            + names["provider_variable"]
            + " }}",
            "          service_account: ${{ vars."
            + names["service_account_variable"]
            + " }}",
            "",
        ]
    )


def app_names(actions: dict) -> tuple[str, str]:
    """GitHub アプリの Client ID の変数名と、秘密鍵のシークレット名を返す。名前の形が違えばエラーにする。"""
    names = (
        actions.get("app_client_id_variable", DEFAULT_APP_CLIENT_ID_VARIABLE),
        actions.get("app_private_key_secret", DEFAULT_APP_PRIVATE_KEY_SECRET),
    )
    for key, value in zip(("app_client_id_variable", "app_private_key_secret"), names):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
            raise ValueError(f"actions.{key} は変数名（英数字と _）で指定してください")
    return names


def setup_notes(actions: dict, with_wbs_auth: bool) -> str:
    """ワークフローの冒頭に書く、必要な設定のコメント（YAML のコメント行）を作る。

    Args:
        actions: 設定の actions。
        with_wbs_auth: WBS の取得の認証の設定も書くか（同期のワークフローだけ書く）。
    """
    client_id, private_key = app_names(actions)
    lines = [
        "# 必要な設定：",
        f"#   ・Issue と組織の Project を操作する GitHub アプリの、リポジトリの変数 {client_id}（Client ID）とシークレット {private_key}（秘密鍵）。",
    ]
    if not with_wbs_auth:
        return "\n".join(lines)
    auth = actions.get("wbs_auth")
    if actions.get("wbs_auth_steps"):
        lines.append("#   ・WBS の取得の認証（設定の actions.wbs_auth_steps）に必要な設定。")
    elif auth:
        lines.append(
            f"#   ・リポジトリの変数 {auth.get('provider_variable', '')}（Workload Identity プロバイダー）と"
            f" {auth.get('service_account_variable', '')}（WBS 読み取り用のサービスアカウント）。"
        )
        lines.append("#   ・上のサービスアカウントに、WBS のスプレッドシートの読み取り権限があること。")
    return "\n".join(lines)


def build_files(cfg: dict) -> dict[Path, str]:
    """配置するファイルの、相対パスと内容を作る。"""
    paths = cfg["paths"]
    run = cfg.get("run", {})
    actions = cfg.get("actions", {})
    values = {
        "RUNTIME_DIR": paths["runtime_dir"],
        "CONFIG": f"{paths['runtime_dir']}/config.json",
        "DATA_DIR": paths["data_dir"],
        "DATA_BRANCH": paths.get("data_branch", "wbs-issue-planning-state"),
        "CRON_LINES": cron_lines(
            run.get("schedule_jst", DEFAULT_SCHEDULE), run.get("weekdays_only", True)
        ),
        "DAILY_CRON_LINES": cron_lines(
            [actions.get("daily_report_time", DEFAULT_DAILY_REPORT_TIME)],
            run.get("weekdays_only", True),
        ),
        "APP_CLIENT_ID_VARIABLE": app_names(actions)[0],
        "APP_PRIVATE_KEY_SECRET": app_names(actions)[1],
        "WBS_AUTH_STEPS": wbs_auth_steps(actions),
        "SETUP_NOTES": setup_notes(actions, with_wbs_auth=True),
        "DAILY_SETUP_NOTES": setup_notes(actions, with_wbs_auth=False),
        "DAILY_REPORT_WORKFLOW": paths.get(
            "daily_report_workflow", DEFAULT_DAILY_REPORT_WORKFLOW
        ),
        "PROGRESS_REPORT_SKILL_DIR": paths.get(
            "progress_report_skill_dir", DEFAULT_PROGRESS_REPORT_SKILL_DIR
        ),
    }
    files: dict[Path, str] = {}

    # 対話で使う MCP 設定は、認証情報の値を含めずに生成する。
    tracker = cfg.get("issue_tracker", {})
    if tracker.get("type") == "mcp":
        name = tracker["server_name"]
        server = tracker["server"]
        secret_env = tracker.get("secret_env", {})
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise ValueError("課題管理 MCP サーバー名が不正です")
        for variable, secret in secret_env.items():
            if not re.fullmatch(r"[A-Z_][A-Z0-9_]*", variable) or not re.fullmatch(
                r"[A-Z_][A-Z0-9_]*", secret
            ):
                raise ValueError("環境変数名または GitHub Secret 名が不正です")
            expected = "${" + variable + "}"
            serialized = json.dumps(server, ensure_ascii=False)
            if expected not in serialized:
                raise ValueError(f"{variable} の参照が MCP サーバー設定にありません")
        server_env = server.get("env", {})
        for variable, value in server_env.items():
            if re.search(r"(?:KEY|TOKEN|SECRET|PASSWORD)", variable, re.IGNORECASE):
                if variable not in secret_env or value != "${" + variable + "}":
                    raise ValueError(
                        f"{variable} は値を保存せず、環境変数参照と secret_env を設定してください"
                    )
        for header, value in server.get("headers", {}).items():
            if re.search(r"(?:AUTHORIZATION|KEY|TOKEN|SECRET)", header, re.IGNORECASE):
                references = re.findall(r"\$\{([A-Z_][A-Z0-9_]*)\}", value)
                if not references or any(
                    variable not in secret_env for variable in references
                ):
                    raise ValueError(
                        f"{header} は値を保存せず、secret_env の環境変数を参照してください"
                    )
        mcp_path = Path(
            paths.get("tracker_mcp_config", ".github/wbs-issue-planning-mcp.json")
        )
        files[mcp_path] = (
            json.dumps({"mcpServers": {name: server}}, ensure_ascii=False, indent=4)
            + "\n"
        )

    # 実行プログラム
    for name in RUNTIME_FILES:
        files[Path(paths["runtime_dir"]) / name] = (
            ASSETS / "runtime" / name
        ).read_text(encoding="utf-8")

    # 設定（下書きの設定を、実行プログラムの置き場へ）
    files[Path(paths["runtime_dir"]) / "config.json"] = (
        json.dumps(cfg, ensure_ascii=False, indent=4) + "\n"
    )

    # Actions
    workflow = (ASSETS / "workflows" / "wbs-issue-sync.yml.tmpl").read_text(
        encoding="utf-8"
    )
    files[Path(paths["workflow"])] = render(workflow, values)
    daily = (ASSETS / "workflows" / "wbs-daily-report.yml.tmpl").read_text(
        encoding="utf-8"
    )
    files[Path(values["DAILY_REPORT_WORKFLOW"])] = render(daily, values)

    comments = cfg.get("wbs_comments", {})
    if comments.get("enabled", False):
        if not comments.get("spreadsheet_id") or actions.get("wbs_auth", {}).get("type") != "google_wif":
            raise ValueError("WBS コメントには spreadsheet_id と Google WIF 認証が必要です。")
        runtime = Path(paths["runtime_dir"])
        files[runtime / "wbs_comments.py"] = (ASSETS / "runtime" / "wbs_comments.py").read_text(encoding="utf-8")
        files[runtime / "pyproject.toml"] = files[runtime / "pyproject.toml"].replace(
            '    "openpyxl>=3.1,<4",',
            '    "openpyxl>=3.1,<4",\n    "google-auth>=2,<3",\n    "requests>=2,<3",',
        )
        template = (ASSETS / "workflows" / "wbs-comment-check.yml.tmpl").read_text(encoding="utf-8")
        files[Path(".github/workflows/wbs-comment-check.yml")] = render(template, values)

    classification = cfg.get("issue_classification", {})
    if classification.get("enabled", False):
        import importlib.util

        source = ASSETS / "runtime" / "issue_classification.py"
        spec = importlib.util.spec_from_file_location("issue_classification", source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.validate(classification)
        bot_login = classification.get("bot_login", "")
        if not re.fullmatch(r"[A-Za-z0-9-]+\[bot\]", bot_login):
            raise ValueError("issue_classification.bot_login に信頼する GitHub アプリのBot名を指定してください。")
        values["TRIAGE_BOT_LOGIN"] = bot_login
        files[Path(paths["runtime_dir"]) / "issue_classification.py"] = source.read_text(encoding="utf-8")
        template = (ASSETS / "workflows" / "wbs-issue-classify.yml.tmpl").read_text(encoding="utf-8")
        files[Path(".github/workflows/wbs-issue-classify.yml")] = render(template, values)

    # 運用スキル（作業計画・進捗レポート）
    skill = (ASSETS / "operation-skill" / "SKILL.md.tmpl").read_text(encoding="utf-8")
    files[Path(paths["operation_skill_dir"]) / "SKILL.md"] = render(skill, values)
    guide = (ASSETS / "operation-skill" / "references" / "記載要領.md.tmpl").read_text(
        encoding="utf-8"
    )
    files[Path(paths["operation_skill_dir"]) / "references" / "記載要領.md"] = render(
        guide, values
    )
    report_skill = (ASSETS / "progress-report-skill" / "SKILL.md.tmpl").read_text(
        encoding="utf-8"
    )
    files[Path(values["PROGRESS_REPORT_SKILL_DIR"]) / "SKILL.md"] = render(
        report_skill, values
    )
    return files


def claude_workflow_changes(cfg: dict) -> str:
    """既存の `@claude` ワークフローへの追記案（YAML の断片と説明）を作る。

    `@claude` で運用スキルを動かすには、実行環境に uv を入れ、スクリプトを動かす許可と、
    Issue・Project を操作する GitHub アプリのトークンを渡す必要がある。
    ワークフローは、リポジトリごとに違うため、このスクリプトは書き換えない。
    AI が、この案を、利用者に見せてから、既存の設定を壊さずに反映する。
    """
    runtime = cfg["paths"]["runtime_dir"]
    client_id, private_key = app_names(cfg.get("actions", {}))
    args = ['--allowedTools "Bash(uv run:*),Bash(git:*)"']
    tracker = cfg.get("issue_tracker", {})
    if tracker.get("type") == "mcp":
        mcp = cfg["paths"].get(
            "tracker_mcp_config", ".github/wbs-issue-planning-mcp.json"
        )
        args.append(f"--mcp-config {mcp}")
    # 添付画像は、認証が必要で、直接は読めない。保存して読む方法を、システムメッセージで伝える
    image_hint = (
        "コメントの添付画像が直接読めないとき（404 など）は、次のコマンドで画像を保存してから、画像として読む。"
        f"uv run --project {runtime} python {runtime}/wbs_issue.py --config {runtime}/config.json "
        "fetch-images --issue <Issue番号> --out /tmp/issue-images 。"
        "保存された png を読み、内容を文章で書き起こして返信に載せる。"
        "それでも読めないときは、理由を書き、内容をテキストで貼り直すよう依頼する。"
    )
    args.append(f'--append-system-prompt "{image_hint}"')
    claude_args = " ".join(args)
    lines = [
        "既存の `@claude` のワークフローへの追記案（既存の設定は、置き換えず、足す）",
        "",
        "1. permissions（書き込みの権限。専用ブランチへの保存と、Issue の変更に使う。ジョブの `permissions` の値を変える）",
        "",
        "```yaml",
        "permissions:",
        "  contents: write   # contents: read から変える",
        "  issues: write     # issues: read から変える",
        "```",
        "",
        "2. 実行環境に uv を入れる（claude-code-action の手順の前に足す）",
        "",
        "```yaml",
        "      - uses: astral-sh/setup-uv@v5",
        "```",
        "",
        "3. GitHub アプリのトークンを作る（claude-code-action の手順の前に足す）",
        "",
        "```yaml",
        "      - name: Create GitHub App token",
        "        id: wbs-app-token",
        "        uses: actions/create-github-app-token@v3",
        "        with:",
        "          client-id: ${{ vars." + client_id + " }}",
        "          private-key: ${{ secrets." + private_key + " }}",
        "          permission-issues: write",
        "          permission-organization-projects: write",
        "```",
        "",
        "4. claude-code-action の手順に、トークンと許可を足す",
        "",
        "```yaml",
        "      - uses: anthropics/claude-code-action@v1",
        "        env:",
        "          WBS_ISSUE_TOKEN: ${{ steps.wbs-app-token.outputs.token }}",
        "        with:",
        f"          claude_args: '{claude_args}'",
        "```",
        "",
        "5. 継続監視の通知のコメントでは、動かさない（ジョブの `if` の、Issue のコメントの条件に足す。通知は、編集で `@claude` の例文を足すため、これが無いと、通知のたびにジョブが起動する）",
        "",
        "```yaml",
        "(github.event_name == 'issue_comment' && contains(github.event.comment.body, '@claude') && !contains(github.event.comment.body, '<!-- wbs-alert -->'))",
        "```",
        "",
        "- `WBS_ISSUE_TOKEN` は、運用スクリプトが、`gh` に使う（Project の操作に必要）。中身は GitHub アプリのトークンで、運用スクリプトの書き込みは、アプリの名前になる。`GH_TOKEN` に直接渡さないのは、実行環境が `GH_TOKEN` を置き換える場合があるため。",
        "- 進捗レポートの運用スキルも、同じ許可（`uv run` と `git`）で動く。",
        f"- 運用スクリプトは `{runtime}/` にある。`uv run` の許可で、動かせる。",
        "- 既存の `env`・`with`・`claude_args` がある場合は、置き換えずに、値を足す。",
        "- Backlog の API キー（`BACKLOG_API_KEY`）を渡す `env` がある場合は、そのまま残す。",
    ]
    return "\n".join(lines)


def main() -> None:
    """コマンドラインから実行する。"""
    parser = argparse.ArgumentParser(
        description="実行プログラム・Actions・運用スキルを配置する"
    )
    parser.add_argument(
        "--config", type=Path, required=True, help="設定ファイル（config.json）"
    )
    parser.add_argument(
        "--repo-root", type=Path, default=Path("."), help="対象リポジトリの手元のルート"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="書き込まずに、配置の予定を表示する"
    )
    parser.add_argument(
        "--force", action="store_true", help="内容が違う既存のファイルも上書きする"
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    # 配置する内容
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    files = build_files(cfg)

    # WBS の取得コマンドがあるのに、認証の指定が無いとき（定期実行が、認証できずに失敗する）
    actions = cfg.get("actions", {})
    if (
        cfg.get("wbs", {}).get("fetch_command")
        and not actions.get("wbs_auth")
        and not actions.get("wbs_auth_steps")
    ):
        print(
            "注意：wbs.fetch_command があるのに、actions.wbs_auth（または actions.wbs_auth_steps）がありません。"
            "生成するワークフローに、WBS の取得の認証が入りません。取得に認証が要るなら、設定に足してください。"
        )

    # 配置
    for rel, content in files.items():
        path = args.repo_root / rel
        if path.exists() and path.read_text(encoding="utf-8") == content:
            status = "同じ内容のため変更なし"
        elif path.exists() and not args.force:
            status = "既存のファイルと内容が違うため上書きしない（--force で上書き）"
        else:
            status = (
                ("上書き予定" if path.exists() else "作成予定")
                if args.dry_run
                else ("上書きした" if path.exists() else "作成した")
            )
            if not args.dry_run:
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("w", encoding="utf-8", newline="\n") as f:
                    f.write(content)
        print(f"{rel.as_posix()}: {status}")

    # 既存の `@claude` ワークフローへの追記案（書き換えない。AI が利用者に見せてから反映する）
    print()
    print("== " + claude_workflow_changes(cfg))


if __name__ == "__main__":
    main()
