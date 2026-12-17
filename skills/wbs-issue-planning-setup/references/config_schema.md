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
        "operation_skill_dir": ".claude/skills/wbs-issue-planning",
        "daily_report_workflow": ".github/workflows/wbs-daily-report.yml",
        "progress_report_skill_dir": ".claude/skills/wbs-progress-report"
    },
    "wbs": {
        "sheet": "WBS",
        "no_inherit_levels": [{"level": 3, "under": ["課題"]}],
        "xlsx_path": "path/to/wbs.xlsx",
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
        "exclude_hierarchy": [["大分類A"], ["大分類B", "中分類C"]],
        "exclude_owner": ["外部委託"],
        "include_owner": ["山田"],
        "exclude_level_prefix": [{"level": 3, "prefix": "調査"}],
        "exclude_numeric_level": {"level": 3, "under": ["課題"]},
        "exclude_keys": {"<WBS キー>": "利用者の指示により対象外"}
    },
    "status_blank_as": "未着手",
    "kinds": {"issue_level1": ["課題"]},
    "projects": {
        "prefix": "",
        "remark_pattern": "P[1-3]",
        "by_priority": {"P1": "Release1", "P2": "Release2"},
        "by_key": {"<WBS キー>": "Release2"},
        "default": ""
    },
    "features": {
        "by_project": {"Release1": "ログイン機能"},
        "by_key": {},
        "default_level": 3
    },
    "owners": {"開発 山田": "yamada-gh", "開発": "yamada-gh"},
    "issues": {
        "stage_level": 2,
        "stage_names": {"設計": "設計", "実装・単体テスト": "実装"},
        "side_level": 1,
        "side_names": {"FE": "フロントエンド", "BE": "バックエンド"},
        "titles": {}
    },
    "project_fields": {"start": "開始日", "end": "終了日"},
    "notify": {
        "confirm_issue_title": "WBS 紐づけの確認",
        "confirmers": ["yamada-gh"],
        "templates": {}
    },
    "run": {"max_items": 20, "schedule_jst": ["08:00", "12:30", "17:00"], "weekdays_only": true, "max_held_ratio": 0.3, "min_row_ratio": 0.5},
    "handoff": {"label": "plan:confirmed", "unconfirm_on_content_change": true},
    "reports": {"daily_retention_days": 31},
    "wbs_comments": {"enabled": false, "spreadsheet_id": "<スプレッドシート ID>", "completed_statuses": ["完了"]},
    "actions": {
        "app_client_id_variable": "WBS_APP_CLIENT_ID",
        "app_private_key_secret": "WBS_APP_PRIVATE_KEY",
        "daily_report_time": "08:30",
        "wbs_auth": {"type": "google_wif", "provider_variable": "GCP_WIF_PROVIDER", "service_account_variable": "GCP_SERVICE_ACCOUNT"}
    }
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
| `paths.operation_skill_dir` | 運用スキル（作業計画の具体化）の置き場。 |
| `paths.daily_report_workflow` | 日次の進捗レポートの Actions のファイル。省略時は `.github/workflows/wbs-daily-report.yml`。 |
| `paths.progress_report_skill_dir` | 運用スキル（期間の進捗レポート）の置き場。省略時は `.claude/skills/wbs-progress-report`。 |
| `paths.tracker_mcp_config` | 課題管理 MCP の設定ファイル。省略時は `.github/wbs-issue-planning-mcp.json`。 |
| `wbs.sheet` | WBS のシート名。 |
| `wbs.xlsx_path` | WBS の Excel の置き場（取得コマンドの保存先と同じにする）。 |
| `wbs.fetch_command` | WBS を取得するコマンド。同期で `--fetch` を付けたときに実行する。 |
| `wbs.no_inherit_levels` | 上の行の値を引き継がない階層。`level` は階層の番号（1 始まり）、`under` は大分類の値。大分類が `under` に当たる行で、その階層が空欄なら、空欄のまま読む。Issue 番号のように、行ごとに違う値が入る階層に使う。指定しない階層は、空欄なら上の行の値を引き継ぐ。 |
| `wbs.ignore_strikethrough` | `true`（既定）なら、セルの取り消し線の部分を、ないものとして読む。セル全体に取り消し線があれば、そのセルは空として扱う（項目の列なら、その行は読み飛ばす）。一部だけなら、その部分を除いた文字列にする。 |
| `wbs.labels.hierarchy` | 階層の見出しの文字（上位から順）。見出しが複数列の結合セルなら、その全列を階層として読む。最後の列が項目。例：見出しが「大項目」「中項目」「小項目（2列の結合）」なら、階層は4つ（大・中・小・項目）で、`features.default_level` は、小項目なら 3、項目なら 4。`issues.stage_level` も同じ数え方（中項目なら 2）。 |
| `wbs.labels.id` | 項目 ID の見出し。空なら、階層の値を連結したキーで識別する。 |
| `wbs.labels.section_prefix` | 項目の列にある区切りの行の目印（例：`■`）。区切りの行を最上位の階層として読み、項目にはしない。階層の番号（`level`）は、区切りを1として数える。無ければ空。 |
| `wbs.labels.project` | Project の区分の専用の列の見出し（例：リリース、フェーズ）。あれば、備考より優先して使う。無ければ空。 |
| `wbs.labels.remark`・`owner`・`status` | 備考・担当・ステータスの見出し。 |
| `wbs.labels.plan` | 日付の見出しをまとめる上の見出し（結合セル）。無ければ空。 |
| `wbs.labels.start`・`end`・`review` | 開始・終了・レビュー日の見出し。`review` は空でもよい。 |
| `targets.exclude_status` | 対象外にするステータス。 |
| `targets.exclude_hierarchy` | 対象外にする階層（上位からの一致。`["テスト"]` は大分類が「テスト」の行すべて、`["設計", "補足資料"]` は大分類が「設計」で中分類が「補足資料」の行）。上位から順に書く。大分類を問わず、2階層目だけで除外したいときは、使えない（その場合は、大分類ごとに書くか、`exclude_level_prefix` を使う）。 |
| `targets.exclude_owner` | 対象外にする担当の値。 |
| `targets.include_owner` | 対象にする担当の値。指定すると、これ以外の担当（空欄を含む）の行はすべて対象外になる。「この担当の行だけを管理する」ときに使う（担当の値が増えても、漏れない）。 |
| `targets.exclude_level_prefix` | 指定の階層（1始まり）の値が、指定の文字で始まる行を対象外にする。上位の階層を問わず、特定の階層の値だけで除外したいときに使う（例：2階層目が「補足資料」で始まる行すべて）。 |
| `targets.exclude_numeric_level` | `under` の大分類の下で、指定の階層が数値の行（既存の Issue 番号）を対象外にする。この階層が空欄の行は起票し、利用者が起票した Issue の番号を WBS に書き戻すと、同期がその行に紐づけ直す（確認用 Issue には回さない）。すでに WBS キーを持つ Issue の番号を、別の行のこの階層に書くと、同期がその行を、その Issue の WBS キーに足す（担当者に知らせる）。この階層は、`wbs.no_inherit_levels` にも指定する（引き継ぐと、上の行の番号の Issue と同じ扱いになる）。 |
| `targets.exclude_blank_rows` | `true` なら、担当・ステータス・日付がすべて空の行（「■ 設計」のような区切りの行）を対象外にする。 |
| `targets.exclude_keys` | 個別に対象外にする WBS キーと理由。 |
| `status_blank_as` | ステータスが空欄の行の扱い。 |
| `kinds.issue_level1` | 課題として扱う大分類（設計課題の親の子にする）。それ以外は作業（機能の親の子にする）。 |
| `projects.prefix` | Project 名の接頭辞（試験なら `test_` など。付けないなら空文字 `""`）。 |
| `projects.remark_pattern` | 備考から Project の区分を取り出す正規表現。優先度の専用の列がなく、備考の先頭に「P1」のように書いてある場合に使う。取り出した値（`P1` など）が、`by_priority` のキーになる。 |
| `projects.by_priority` | 区分から Project 名への対応。キーは、専用の列の値、または `remark_pattern` で取り出した値（例：`"P1": "Release1"`）。同じ Project に、複数の区分を割り当ててよい。区分の専用の列を使う場合、対応に無い値は、その値を Project 名にする。 |
| `projects.by_key` | 区分の無い行の、WBS キーごとの Project 名。 |
| `projects.default` | どれにも当たらない行の Project 名（空なら、指摘一覧に出す）。 |
| `features.by_project` | Project ごとの機能名（Project の中を1つの機能にまとめる場合）。 |
| `features.by_key` | WBS キーごとの機能名。 |
| `features.default_level` | 上の指定が無い行で、機能名に使う階層（1始まり）。 |
| `owners` | 担当の値から GitHub アカウントへの対応。無い値は未アサイン。 |
| `issues.stage_level` | 工程（設計・実装など）にあたる階層（1始まり。区切りの行を使うときは、区切りを1として数える）。設定すると、作業の子 Issue のタイトルが「【工程】項目」になり、本文の表に「工程」の行が入る。同じ機能の中で、設計と実装のタイトルが重なるときは、必ず設定する。 |
| `issues.stage_names` | 工程の値から、Issue に出す表示名への対応（例：「実装・単体テスト」→「実装」）。無い値は、そのまま出す。 |
| `issues.side_level` | 区分（フロントエンド・バックエンドなど、担当が分かれる単位）にあたる階層。設定すると、機能の親の下に、区分ごとの親 Issue（構成2）が入る。無ければ、機能の親の下に、直接、子が付く（構成1）。 |
| `issues.side_names` | 区分の値から、表示名への対応（例：「FE」→「フロントエンド」）。無い値は、そのまま出す。 |
| `issues.side_first` | `true` なら、区分の親を、最上位（Project の直下）に置き、その下に機能の親を置く（Project → 区分 → 機能 → 設計・実装）。`false` または無しなら、機能の親の下に区分の親を置く（Project → 機能 → 区分 → 設計・実装）。区分ごとに担当が分かれ、区分ごとの進み具合を見たいときは、`true` を推奨する。 |
| `features.default_level` | 機能の親にする階層（1始まり）。最後の階層（項目）を指定すると、機能の親が項目ごとになり、機能の下に設計と実装が1件ずつ付く（粒度 B）。1つ上の階層（小項目など）なら、項目のまとまりごとの親になる（粒度 A）。 |
| `issues.titles` | 種別ごとのタイトルの様式。差し込める名前は `{project}`、`{project_base}`、`{feature}`、`{item}`、`{levels}`、`{level1}` など。 |
| `project_fields` | Project の日付項目の名前。 |
| `notify.confirm_issue_title` | 確認用 Issue のタイトル。同じタイトルの未完了の Issue があれば、それに集め、無ければ作る（作るときは `wbs-issue` ラベルを付ける）。 |
| `notify.confirm_issue_number` | すでにある Issue の番号。指定すると、確認用 Issue を作らず、その Issue のコメントに集める。 |
| `notify.confirm_issue_project` | Project の名前。指定すると、新しく作った確認用 Issue を、その Project に入れる（見える場所に置く）。 |
| `projects.link_repository` | `true` なら、Project を作ったとき・見つけたときに、リポジトリに紐づける（`gh project link`）。すでに紐づいていれば、何もしない。既定は `false`。 |
| `projects.status_options` | Project の Status の選択肢（この順に並べる）。名前の文字列、または `{"name": "In Review", "color": "ORANGE", "description": "説明"}` の辞書で書く（`color` は GRAY・BLUE・GREEN・YELLOW・ORANGE・RED・PINK・PURPLE。`color`・`description` は省略でき、省略した項目は既存の値を残す。新しく足す選択肢の既定は、色 GRAY・説明なし）。`wbs_issue.py ensure-status` が、足りない選択肢を足し、指定した説明・色が違うものを更新する。既存の選択肢の id は変わらない。省略すると、何もしない。<br/>説明に作業計画の確定の印を書くときは、ラベルであることが分かるように、「ラベル `plan:confirmed`（`handoff.label` の値）が付いていない」と書く。 |
| `notify.confirmers` | 紐づけの確認で、元の Issue に担当者がいない場合や Issue がない場合にメンションする人。元の Issue に担当者がいれば、その担当者にメンションする。 |
| `notify.templates` | 通知の文面（`assigned`、`reminder`、`confirm_header`、`content_changed`、`project_changed_note`、`schedule_changed` など）。省略時は既定の文面。既定の文面では、`@claude` の例の ＠ を、全角にしている。半角の `@claude` を含むコメントを投稿すると、既存の `@claude` ワークフローが、起票のたびに動いてしまうため。文面を変えるときも、同じ理由で、半角の `@claude` を入れない（案内の文には、「実際は半角の @ で書く」と添える）。 |
| `notify.recheck_business_days` | 計画の確認を、聞き直すまでの営業日数（既定 3）。営業日は、土日と祝日を除く。祝日は、内閣府の「国民の祝日」CSV を、データ置き場の `holidays.csv` に保存し、30 日を超えたら取り直す。 |
| `notify.start_notice_business_days` | 開始が近いを、開始日の何営業日前から出すか（既定 2）。 |
| `run.max_items` | 1回に起票する Issue の上限。 |
| `run.max_alerts` | 1回の同期で出す継続監視の通知の上限（既定 20）。超えた分は、次の同期に回る。 |
| `run.schedule_jst` | 定期実行の時刻（日本時間）。 |
| `run.max_held_ratio` | 紐づけを決められない行（キーの重複、Project 未確定）が、対象の行に占める割合の上限（既定 0.3）。超えたら、WBS の構造が変わった疑いとして、同期全体を止める。下回るうちは、その行だけを確認用 Issue に回して、ほかの同期は続ける。 |
| `run.min_row_ratio` | 前回の WBS の行数に対する、今回の行数の下限（既定 0.5）。下回ったら、構造が変わった疑いとして、同期全体を止める。 |
| `handoff.unconfirm_on_content_change` | `true` なら、WBS の内容（階層・項目・備考）が変わったとき、確定済みの Issue から確定のラベルを自動で外す（既定は `true`）。`false` なら外さない。予定・担当の変更では、どちらの場合も外さない（予定の変更は、Issue の期間が変わったときに、変更前後の表を付けて担当者に知らせる）。 |
| `handoff.label` | 作業計画の確定を示すラベル（既定 `plan:confirmed`）。`confirm-plan` が付ける・外す。後続の作業進行の着手判断が見る。 |
| `run.weekdays_only` | 平日だけ実行するか。 |
| `actions.app_client_id_variable` | GitHub アプリの Client ID を入れる、リポジトリの変数の名前（既定 `WBS_APP_CLIENT_ID`）。 |
| `actions.app_private_key_secret` | GitHub アプリの秘密鍵を入れる、リポジトリのシークレットの名前（既定 `WBS_APP_PRIVATE_KEY`）。 |
| `actions.daily_report_time` | 日次の進捗レポートを作る時刻（日本時間、既定 `08:30`）。朝の同期のあとにする。平日だけにするかは `run.weekdays_only` に従う。 |
| `reports.daily_retention_days` | 日次の進捗レポートを残す日数（既定 31）。過ぎたものは、日次レポートを作るときに消す。 |
| `actions.wbs_auth` | WBS の取得に必要な認証。`type` は `google_wif`（Google の Workload Identity 連携）。`provider_variable` と `service_account_variable` に、GitHub の Variables の名前を書く。生成するワークフローに、認証の steps が入る。認証が要らない WBS では省略する。手順は `references/google_sheets_wbs_access.md`。 |
| `wbs_comments.enabled` | 利用者が WBS への AI コメントを希望した場合だけ `true`。省略時は無効。 |
| `wbs_comments.spreadsheet_id` | コメント対象の Google スプレッドシートの ID。`wbs.xlsx_path` で取得する WBS と同じものを指定する。 |
| `wbs_comments.completed_statuses` | WBS の完了状態の一覧。省略時は `["完了"]`。 |
| `issue_classification.enabled` | 利用者が AI による Issue 分類を希望した場合だけ `true`。省略時は無効。 |
| `issue_classification.wbs_level1` | 分類対象とする WBS の第1階層の値の一覧。 |
| `issue_classification.parent_title` | 既存 Issue の分類時に対象を判定する、親 Issue の完全なタイトル。 |
| `issue_classification.labels` | 分類候補の一覧。各要素にラベルの `name` と判定基準の `description` を指定する。種類や件数は案件ごとに決める。 |
| `issue_classification.bot_login` | WBS用 GitHub アプリのBot名。`[bot]` まで指定する。`*` は指定できない。 |
| `actions.wbs_auth_steps` | `wbs_auth` で足りない認証用に、Actions の steps の YAML（6文字の字下げ）を直接書く。指定があれば、`wbs_auth` より優先する。 |
| `issue_tracker.type` | Backlog の接続方式。利用する場合は `mcp`、利用しない場合は省略。 |
| `issue_tracker.system`・`projects` | システムの名前と、参照対象とするプロジェクトの一覧。 |
| `issue_tracker.server_name`・`server` | MCP のサーバー名と起動設定。`type` が `mcp` の場合に指定する。秘密値を含めず、必要な環境変数は `${変数名}` で参照する。 |
| `issue_tracker`（課題キーの探し方） | 課題キーは、WBS の階層（小項目など）・項目名・備考の全文（複数行のセルの2行目以降を含む。括弧で囲まれていてもよい）から探す。探す列を限定する設定はない。 |
| `issue_tracker.secret_env` | 対話ワークフローに渡す環境変数名と GitHub Secret 名の対応。値そのものは記録しない。 |
Backlog MCP の設定例と、手元および Actions の対話ワークフローへの接続は `external_issue_tracker.md` を参照する。
外部の課題管理を使わない場合は `issue_tracker` を省略する。MCP 設定も Secret も不要。
