# 前提と認証

## 手元

| 前提 | 確かめ方 | 足りないとき |
| --- | --- | --- |
| `gh` が使える | `gh --version` | GitHub CLI を入れる。 |
| ログイン済み | `gh auth status` | `gh auth login`（利用者が自分で行う）。 |
| スコープ `repo`・`project`・`read:org` | `gh auth status` の Token scopes | `gh auth refresh -s project,read:org`（利用者が自分で行う）。 |
| リポジトリへの書き込み権限 | `survey_repo.py` の permissions | 管理者に依頼する。 |
| Project の作成・編集の権限 | 組織の設定 | 管理者に依頼する。 |
| Python 3.12 以上、openpyxl | `uv run --project <runtime_dir> python -c "import openpyxl"` | `uv` を入れる。 |

`survey_repo.py` が、上の多くをまとめて調べる。
ログインやトークンの操作は、利用者が自分で行う。
AI は、パスワード・トークン・認証コードを、聞いたり入力したりしない。

## 担当者

- Issue の担当者にできるのは、リポジトリで割り当て可能な人（書き込み権限のある人など）。
- 割り当てられない人は、確認に回す。

## GitHub Actions

| 前提 | 内容 |
| --- | --- |
| GitHub アプリ | 標準の `GITHUB_TOKEN` は、組織の Project を操作できない。Issue と Project の操作には、専用の GitHub アプリのトークンを使う（ワークフローの中で `actions/create-github-app-token` が、実行のたびに作る）。アプリには、Issues・Contents の書き込みと、組織の Projects の書き込みだけを付け、対象のリポジトリだけに入れる。個人のトークンは、持ち主の異動や有効期限で止まるため使わない。Client ID はリポジトリの変数（設定の `actions.app_client_id_variable`、既定 `WBS_APP_CLIENT_ID`）、秘密鍵はシークレット（設定の `actions.app_private_key_secret`、既定 `WBS_APP_PRIVATE_KEY`）に登録する。手順は `references/human_steps.md`。 |
| 既定のブランチ | 定期実行は、既定のブランチにあるワークフローだけが動く。ワークフロー・プログラム・設定は、既定のブランチに入れる（`main` とは限らない。`survey_repo.py` の結果やリポジトリの設定で確かめる）。 |
| コメントの投稿者 | 同期・運用スキルのコメントと Issue の変更は、GitHub アプリ（`<アプリ名>[bot]`）の名前になる。担当者と別のアカウントなので、担当者に通知が届く。アプリのトークンで書いたコメントは、ほかのワークフローを動かすため、`@claude` のワークフローは、通知の印（`<!-- wbs-alert -->`）のあるコメントを除く（生成する追記案に入っている）。 |
| 書き込み | 紐づけ表とスナップショットを、専用のブランチにコミットして push するため、ワークフローに `contents: write` を付ける（生成するワークフローには付いている）。専用のブランチへの push が拒まれる設定なら、利用者と運用を決める。 |
| 手元との併用 | Actions で運用を始めたら、手元では同期しない。手元で同期した紐づけ表をプッシュする前に Actions が動くと、二重に起票するおそれがある。 |
| WBS の取得 | 生成したワークフローに、認証の steps が入ったかを確かめる（入っていないと、定期実行が認証情報を読めずに失敗する。設定の `wbs.fetch_command` があるのに `actions.wbs_auth` が無いと、生成時に注意が出る）。取得に認証が要る場合（例：Google スプレッドシートを Drive API で取得）は、Workload Identity 連携などの手順を、設定の `actions.wbs_auth`（特殊な認証は `actions.wbs_auth_steps`）に書く。鍵のファイルはリポジトリに置かない。Google スプレッドシートの手順は `google_sheets_wbs_access.md` にある。 |
| 対話（③） | 既存の `@claude` で起動するワークフロー（claude-code-action など）があれば、それを使う。生成した運用スキルが、対話の手順を決める。紐づけ表を更新するには、そのワークフローにも書き込み権限が要る。 |
| Issue 作成で動く既存のワークフロー | 起票のたびに動くワークフロー（ラベル付けなど）があると、起票数だけ実行時間を使う。調査で見つかったら、利用者に知らせて扱いを決める。 |

## レート制限

- 1件の起票で、おおよそ6〜8回の API 呼び出しを使う（起票、ID の取得、親付け、Project への追加、日付2回、通知）。
- 1回の起票数の上限（既定20件）で、1回の実行の呼び出しを抑える。
- 待ち処理は入れない。制限に当たったら打ち切り、次回に続きから進む。
