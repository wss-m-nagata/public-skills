"""承認済みの設定から、実行プログラム・設定・Actions・運用スキルを、対象リポジトリへ配置する。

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
    "sync.py",
    "wbs_issue.py",
    "pyproject.toml",
]

# 既定の実行時刻（日本時間）
DEFAULT_SCHEDULE = ["08:00", "12:30", "17:00"]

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
        "TOKEN_SECRET": actions.get("token_secret", "WBS_ISSUE_TOKEN"),
        "WBS_AUTH_STEPS": actions.get("wbs_auth_steps", ""),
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
            if not re.fullmatch(r"[A-Z_][A-Z0-9_]*", variable) or not re.fullmatch(r"[A-Z_][A-Z0-9_]*", secret):
                raise ValueError("環境変数名または GitHub Secret 名が不正です")
            expected = "${" + variable + "}"
            serialized = json.dumps(server, ensure_ascii=False)
            if expected not in serialized:
                raise ValueError(f"{variable} の参照が MCP サーバー設定にありません")
        server_env = server.get("env", {})
        for variable, value in server_env.items():
            if re.search(r"(?:KEY|TOKEN|SECRET|PASSWORD)", variable, re.IGNORECASE):
                if variable not in secret_env or value != "${" + variable + "}":
                    raise ValueError(f"{variable} は値を保存せず、環境変数参照と secret_env を設定してください")
        for header, value in server.get("headers", {}).items():
            if re.search(r"(?:AUTHORIZATION|KEY|TOKEN|SECRET)", header, re.IGNORECASE):
                references = re.findall(r"\$\{([A-Z_][A-Z0-9_]*)\}", value)
                if not references or any(variable not in secret_env for variable in references):
                    raise ValueError(f"{header} は値を保存せず、secret_env の環境変数を参照してください")
        mcp_path = Path(paths.get("tracker_mcp_config", ".github/wbs-issue-planning-mcp.json"))
        files[mcp_path] = json.dumps({"mcpServers": {name: server}}, ensure_ascii=False, indent=4) + "\n"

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

    # 運用スキル
    skill = (ASSETS / "operation-skill" / "SKILL.md.tmpl").read_text(encoding="utf-8")
    files[Path(paths["operation_skill_dir"]) / "SKILL.md"] = render(skill, values)
    return files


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


if __name__ == "__main__":
    main()
