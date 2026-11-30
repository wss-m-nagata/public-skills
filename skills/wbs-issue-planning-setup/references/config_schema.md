# 設定ファイル（config.json）の項目

設定ファイルは、対象リポジトリの `<runtime_dir>/config.json`（既定は `scripts/wbs-issue-planning/config.json`）に置く。
セットアップの間は、作業途中の置き場（`work_dir`）に下書きする。
WBS ごとに変わる内容（見出しの文字、対象の条件、Project と機能の対応、担当者の対応）は、すべてここに書く。
プログラムには書かない。

## 全体の例

```json
{
    "repository": "example-org/example-repo",
    "project_owner": "example-org",
    "paths": {
        "runtime_dir": "scripts/wbs-issue-planning",
        "data_dir": "scripts/wbs-issue-planning/data",
        "data_branch": "wbs-issue-planning-state",
        "work_dir": ".agents/state/wbs-issue-planning",
        "workflow": ".github/workflows/wbs-issue-sync.yml",
        "operation_skill_dir": ".claude/skills/wbs-issue-planning"
    },
    "wbs": {
        "sheet": "WBS",
        "xlsx_path": "tmp/wbs/wbs.xlsx",
        "fetch_command": "python tools/download_wbs.py",
        "labels": {
            "hierarchy": ["大分類", "中分類", "作業"],
            "id": "WBS番号",
            "remark": "備考",
            "owner": "担当",
            "status": "状態",
            "plan": "予定",
            "start": "開始",
            "review": "",
            "end": "終了"
        }
    },
    "targets": {
        "exclude_status": ["完了", "対応なし"],
        "exclude_hierarchy": [["テスト"], ["設計", "資料作成"]],
        "exclude_owner": ["外部委託"],
        "exclude_level_prefix": [{"level": 3, "prefix": "調査"}],
        "exclude_numeric_level": {"level": 3, "under": ["課題"]},
        "exclude_keys": {"<WBS キー>": "利用者の指示により対象外"}
    },
    "status_blank_as": "未着手",
    "kinds": {"issue_level1": ["課題"]},
    "projects": {
        "prefix": "test_",
        "remark_pattern": "優先[①②③④⑤]",
        "by_priority": {"優先①": "Release1", "優先②": "Release2"},
        "by_key": {"<WBS キー>": "Release2"},
        "default": ""
    },
    "features": {
        "by_project": {"Release1": "ログイン機能"},
        "by_key": {},
        "default_level": 3
    },
    "owners": {"開発 山田": "yamada-gh", "開発": "yamada-gh"},
    "issues": {"titles": {"task": "{item}"}},
    "project_fields": {"start": "開始日", "end": "終了日"},
    "notify": {
        "confirm_issue_title": "WBS 紐づけの確認",
        "confirmers": ["yamada-gh"],
        "templates": {}
    },
    "run": {"max_items": 20, "schedule_jst": ["08:00", "12:30", "17:00"], "weekdays_only": true},
    "actions": {"token_secret": "WBS_ISSUE_TOKEN", "wbs_auth_steps": ""}
}
```

## 各項目

| 項目 | 内容 |
| --- | --- |
| `repository` | 起票するリポジトリ（owner/name）。 |
| `project_owner` | Project の所有者（組織またはユーザー）。 |
| `paths.runtime_dir` | 実行プログラムと設定ファイルの置き場（既定のブランチ）。 |
| `paths.data_dir` | 紐づけ表とスナップショットの置き場（専用のブランチの中のパス）。各プログラムの `--data-dir` で、取り出した場所を渡せる。 |
| `paths.data_branch` | 紐づけ表とスナップショットを置く専用のブランチ。 |
| `paths.work_dir` | 作業途中のもの（提案書・指摘一覧・概要・調査結果）の置き場。コミットしない。 |
| `paths.workflow` | 同期の Actions のファイル。 |
| `paths.operation_skill_dir` | 運用スキルの置き場。 |
| `paths.tracker_mcp_config` | 課題管理 MCP の設定ファイル。省略時は `.github/wbs-issue-planning-mcp.json`。 |
| `wbs.sheet` | WBS のシート名。 |
| `wbs.xlsx_path` | WBS の Excel の置き場（取得コマンドの保存先と同じにする）。 |
| `wbs.fetch_command` | WBS を取得するコマンド。同期で `--fetch` を付けたときに実行する。 |
| `wbs.labels.hierarchy` | 階層の見出しの文字（上位から順）。見出しが複数列の結合セルなら、その全列を階層として読む。最後の列が項目。 |
| `wbs.labels.id` | 項目 ID の見出し。空なら、階層の値を連結したキーで識別する。 |
| `wbs.labels.section_prefix` | 項目の列にある区切りの行の目印（例：`■`）。区切りの行を最上位の階層として読み、項目にはしない。階層の番号（`level`）は、区切りを1として数える。無ければ空。 |
| `wbs.labels.project` | Project の区分の専用の列の見出し（例：リリース、フェーズ）。あれば、備考より優先して使う。無ければ空。 |
| `wbs.labels.remark`・`owner`・`status` | 備考・担当・ステータスの見出し。 |
| `wbs.labels.plan` | 日付の見出しをまとめる上の見出し（結合セル）。無ければ空。 |
| `wbs.labels.start`・`end`・`review` | 開始・終了・レビュー日の見出し。`review` は空でもよい。 |
| `targets.exclude_status` | 対象外にするステータス。 |
| `targets.exclude_hierarchy` | 対象外にする階層（上位からの一致。`["テスト"]` は大分類が「テスト」の行すべて）。 |
| `targets.exclude_owner` | 対象外にする担当の値。 |
| `targets.exclude_level_prefix` | 指定の階層（1始まり）の値が、指定の文字で始まる行を対象外にする。 |
| `targets.exclude_numeric_level` | `under` の大分類の下で、指定の階層が数値の行（既存の Issue 番号）を対象外にする。 |
| `targets.exclude_blank_rows` | `true` なら、担当・ステータス・日付がすべて空の行（「■ 設計」のような区切りの行）を対象外にする。 |
| `targets.exclude_keys` | 個別に対象外にする WBS キーと理由。 |
| `status_blank_as` | ステータスが空欄の行の扱い。 |
| `kinds.issue_level1` | 課題として扱う大分類（設計課題の親の子にする）。それ以外は作業（機能の親の子にする）。 |
| `projects.prefix` | Project 名の接頭辞（試験では `test_`）。 |
| `projects.remark_pattern` | 備考から Project の区分を取り出す正規表現。 |
| `projects.by_priority` | 区分から Project 名への対応。区分の専用の列を使う場合、対応に無い値は、その値を Project 名にする。 |
| `projects.by_key` | 区分の無い行の、WBS キーごとの Project 名。 |
| `projects.default` | どれにも当たらない行の Project 名（空なら、指摘一覧に出す）。 |
| `features.by_project` | Project ごとの機能名（Project の中を1つの機能にまとめる場合）。 |
| `features.by_key` | WBS キーごとの機能名。 |
| `features.default_level` | 上の指定が無い行で、機能名に使う階層（1始まり）。 |
| `owners` | 担当の値から GitHub アカウントへの対応。無い値は未アサイン。 |
| `issues.titles` | 種別ごとのタイトルの様式。差し込める名前は `{project}`、`{project_base}`、`{feature}`、`{item}`、`{levels}`、`{level1}` など。 |
| `project_fields` | Project の日付項目の名前。 |
| `notify.confirm_issue_title` | 確認用 Issue のタイトル。 |
| `notify.confirmers` | 確認用 Issue でメンションする人。 |
| `notify.templates` | 通知の文面（`assigned`、`reminder`、`confirm_header`）。省略時は既定の文面。 |
| `run.max_items` | 1回に起票する Issue の上限。 |
| `run.schedule_jst` | 定期実行の時刻（日本時間）。 |
| `run.weekdays_only` | 平日だけ実行するか。 |
| `actions.token_secret` | Actions で使うトークンのシークレット名。 |
| `actions.wbs_auth_steps` | WBS の取得に必要な認証の手順（Actions の steps の YAML。6文字の字下げ）。 |
| `issue_tracker.type` | Backlog の接続方式。利用する場合は `mcp`、利用しない場合は省略。 |
| `issue_tracker.system`・`projects` | システムの名前と、参照対象とするプロジェクトの一覧。 |
| `issue_tracker.server_name`・`server` | MCP のサーバー名と起動設定。`type` が `mcp` の場合に指定する。秘密値を含めず、必要な環境変数は `${変数名}` で参照する。 |
| `issue_tracker.secret_env` | 対話ワークフローに渡す環境変数名と GitHub Secret 名の対応。値そのものは記録しない。 |
Backlog MCP の設定例と、手元および Actions の対話ワークフローへの接続は `external_issue_tracker.md` を参照する。
外部の課題管理を使わない場合は `issue_tracker` を省略する。MCP 設定も Secret も不要。
