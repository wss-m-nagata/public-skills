# 人が行う作業の手順 

セットアップ前は、先に[セットアップ前の準備](setup_preparation.md)を行う。  
この資料の専用ブランチのプッシュは、AI が設定と紐づけ表を用意した後に行う。  

セットアップで AI が行えるのは、調査、提案、ファイルの生成、承認を得た上での GitHub への書き込みまでである。  
次の作業は、権限や秘密の値が絡むため、利用者が行う。  
AI は、パスワード・トークン・認証コードを、聞いたり入力したりしない。  

この手順書は、開く画面（URL）、押すボタン、入れる値、確認の方法の順に書く。  
Google や GitHub の画面は変わることがあるため、ラベルが違うときは、目的に合う項目を選ぶ。  

## 目次 <!-- omit in toc -->
- [人が行う作業の手順](#人が行う作業の手順)
  - [全体の流れ](#全体の流れ)
  - [手順0：用意する値](#手順0用意する値)
  - [手順1：専用ブランチをプッシュする](#手順1専用ブランチをプッシュする)
  - [手順2：Actions 用の GitHub アプリを登録する](#手順2actions-用の-github-アプリを登録する)
  - [手順3：生成したファイルをコミットして、マージする](#手順3生成したファイルをコミットしてマージする)
    - [3-1　コミットとプッシュ](#3-1コミットとプッシュ)
    - [3-2　マージ](#3-2マージ)
  - [手順4：手元の `gh` にログインして、権限を付ける](#手順4手元の-gh-にログインして権限を付ける)
  - [手順5：`@claude` の対話の設定を確認する](#手順5claude-の対話の設定を確認する)
  - [手順6：外部の連携を準備する](#手順6外部の連携を準備する)
  - [手順7：Project の自動化「Auto-close issue」をオフにする](#手順7project-の自動化auto-close-issueをオフにする)
  - [完了の確認](#完了の確認)

## 全体の流れ

| 順 | 作業 | 必要な場面 |
| --- | --- | --- |
| 1 | 専用ブランチをプッシュする | 常に |
| 2 | Actions 用の GitHub アプリを登録する | 常に（定期同期・日次レポート・`@claude` の対話を使う場合） |
| 3 | 生成したファイルをコミットして、マージする | 常に |
| 4 | 手元の `gh` にログインして、権限を付ける | 手元で同期・操作する場合 |
| 5 | `@claude` の対話の設定を確認する | `@claude` で対話する場合 |
| 6 | 外部の連携を準備する | Google スプレッドシート、Backlog などを使う場合 |
| 7 | Project の自動化「Auto-close issue」をオフにする | Status を設定し、オフにすると決めた場合（オフを推奨） |

順番に意味がある。  
手順1 と手順2 を終えてから、手順3 のマージをする。  
定期実行は、既定のブランチに入った時点で始まる。  
紐づけ表が無いまま動くと、二重に起票するおそれがある。  

## 手順0：用意する値

以降の手順で使う。  
控えておく。  

| 名前 | 例 | 分かる場所 |
| --- | --- | --- |
| リポジトリ | `<組織>/<リポジトリ名>` | GitHub のリポジトリの URL |
| 専用ブランチ名 | `wbs-issue-planning-state` | 設定の `paths.data_branch` |
| 紐づけ表のフォルダ | `scripts/wbs-issue-planning/data` | 設定の `paths.data_dir` |
| 作業用のフォルダ | `.wbs-issue-data` | 完了の報告に出る |
| Client ID の変数名 | `WBS_APP_CLIENT_ID` | 設定の `actions.app_client_id_variable` |
| 秘密鍵のシークレット名 | `WBS_APP_PRIVATE_KEY` | 設定の `actions.app_private_key_secret` |

## 手順1：専用ブランチをプッシュする

紐づけ表は、専用ブランチに置く。  
この手順は、WBS の分析と設定の確認が終わり、紐づけ表を作成した後に行う。  
通常、作業用のフォルダと紐づけ表はセットアップ時に AI が用意する。  
フォルダだけでは、コミットやプッシュはできない。  

### 作業用フォルダを作成する場合

セットアップ前の場合は、ここでは作成せず、WBS の分析と設定の確認を先に行う。  
セットアップ後にフォルダがない場合は、AI に確認する。  
以下は、専用ブランチがローカルとリモートのどちらにも存在しない場合に、セットアップで使うコマンドである。  
すでにブランチやフォルダがある場合は実行しない。  

```powershell
git worktree add --orphan -b wbs-issue-planning-state .wbs-issue-data
uv run --project .claude/skills/wbs-issue-planning-setup/assets/runtime python .claude/skills/wbs-issue-planning-setup/assets/runtime/link_table.py plan --config <確認済みの設定ファイル> --data-dir .wbs-issue-data/scripts/wbs-issue-planning/data
```

`<確認済みの設定ファイル>` は、セットアップで作成した設定ファイルのパスに置き換える。  
ブランチ名と紐づけ表のフォルダは、設定で変更した場合は、その値に置き換える。  
既存のブランチを使う場合は、このコマンドで新規作成せず、AI に確認する。  

### 紐づけ表をプッシュする

作業用のフォルダに紐づけ表ができたら、次を実行する。  

1. リポジトリのルートで、PowerShell を開く。  
2. 次を、1 行ずつ実行する。  
`scripts/wbs-issue-planning/data` は、手順0 の「紐づけ表のフォルダ」に置き換える。  

   ```powershell
   git -C .wbs-issue-data add scripts/wbs-issue-planning/data
   git -C .wbs-issue-data commit -m "WBS 同期の初回の結果を記録する"
   git -C .wbs-issue-data push -u origin wbs-issue-planning-state
   ```

3. 確認：次を実行して、1 行出れば、できている。  

   ```powershell
   git ls-remote --heads origin wbs-issue-planning-state
   ```

注意：作業用のフォルダは、開発のブランチにはコミットしない（`.gitignore` に入っている）。  

## 手順2：Actions 用の GitHub アプリを登録する

[セットアップ前の準備](setup_preparation.md)の手順2を行う。  

## 手順3：生成したファイルをコミットして、マージする

### 3-1　コミットとプッシュ

1. 完了の報告の「生成・変更したファイル」の一覧を、確認する。  
2. 通常の作業ブランチで、そのファイルだけを `git add` する。  
専用ブランチの作業用のフォルダ（`.wbs-issue-data`）は、含めない。  
3. コミットして、プッシュする。  

   ```powershell
   git add <一覧のファイル>
   git commit -m "<メッセージ>"
   git push
   ```

対象の例（既定の置き場）：

- `scripts/wbs-issue-planning/`（`uv.lock` を含む。  
`.venv` は対象外）
- `.github/workflows/wbs-issue-sync.yml`
- `.github/workflows/wbs-daily-report.yml`
- `.claude/skills/wbs-issue-planning/`
- `.claude/skills/wbs-progress-report/`
- 変更した既存のファイル（`@claude` のワークフローなど）

### 3-2　マージ

1. 手順1 と手順2 が、できていることを確かめる。  
2. `https://github.com/<組織>/<リポジトリ名>/pulls` を開き、「New pull request」から、既定のブランチ宛ての PR を作る。  
3. レビューを受けて、「Merge pull request」を押す。  
4. 確認：`https://github.com/<組織>/<リポジトリ名>/actions` を開き、左の一覧に、同期のワークフロー（`WBS Issue Sync`）と、日次レポートのワークフロー（`WBS Daily Report`）が出ていれば、できている。  
5. 「WBS Issue Sync」を選び、「Run workflow」を押す。  
「dry_run」にチェックが入っている状態で、実行する。  
成功すれば、つながっている。  

ワークフローが一覧に出ない場合は、既定のブランチに、ファイルがあるかを確かめる。  

## 手順4：手元の gh にログインして、権限を付ける

[セットアップ前の準備](setup_preparation.md)の手順3を行う。  

## 手順5：`@claude` の対話の設定を反映する

`@claude` で、運用スキルを呼ぶ場合に要る。  
既存の `@claude` のワークフロー（claude-code-action など）を、使う。  

セットアップが、このワークフローへの追記案を、表示する。  
内容は、次の 4 つ。  

- `permissions`：`contents` と `issues` を、`write` にする。  
- `astral-sh/setup-uv`：実行環境に、`uv` を入れる。  
- GitHub アプリのトークンを作る手順（`actions/create-github-app-token`）を足す。  
- claude-code-action の手順：`WBS_ISSUE_TOKEN` にアプリのトークンを渡し、`uv run` と `git` の許可を足す。  

1. AI が、既存の設定を壊さずに、ワークフローに反映し、変更の差分を、報告に載せる（人の作業は、要らない）。  
2. 手順3 のコミットに、変更したワークフローも、含める。  
3. マージの後、動作を確認する。  
担当の Issue を開き、コメント欄に、半角の `@claude` で始まる、次のコメントを書く。  

   `@claude wbs-issue-planning スキルを使って、この Issue の紐づけの情報を教えてください`

4. 数分後に、Claude の返信が付き、紐づけの情報（親、WBS の行など）が出れば、つながっている。  
5. 投稿済みの通知のコメントの `＠claude`（全角の ＠）は、起動を避けるために、そうしてある。  
実際に頼むときは、半角の @ で書く。  

前提となる、手順1（専用ブランチ）と、手順2（GitHub アプリ）が、済んでいること。  

## 手順6：外部の連携を準備する

- Google スプレッドシートの WBS：`references/google_sheets_wbs_access.md`
- Backlog：`references/external_issue_tracker.md`（API キーの登録を含む）

## 手順7：Project の自動化「Auto-close issue」をオフにする

Status を Done にすると Issue が閉じる自動化を、止める。  
Issue を閉じるのは、完了を判断した人にするためである。  
オンのままにする場合は、この手順は要らない。  

Project ごとに、次の操作をする。  

1. Project を開く。  
2. 右上の「…」を押して、「Workflows」を選ぶ。  
3. 左の一覧から「Auto-close issue」を選ぶ。  
4. 右上の「Enabled」を、オフにする。  
5. 変更を保存する。  

「Item closed」（Issue が閉じたら Status を Done にする）は、そのままでよい。  

## 完了の確認

セットアップの完了の前に、利用者に、次の確認を依頼する。  
利用者が「できた」と答えた項目は、AI が、読み取りのコマンドで、確かめる。  
確かめられなかった項目は、できていないものとして、利用者に知らせる。  

| 順 | 確認すること | AI が確かめる方法（読み取りのみ） |
| --- | --- | --- |
| 1 | 専用ブランチが、リモートにある | `git ls-remote --heads origin <専用ブランチ名>` に結果が出る |
| 2 | GitHub アプリの Client ID と秘密鍵が、登録されている | `gh variable list --repo <リポジトリ>` に Client ID の変数名が、`gh secret list --repo <リポジトリ>` に秘密鍵のシークレット名が出る |
| 3 | 生成したファイルが、既定のブランチに入っている | `git ls-tree -r --name-only origin/<既定のブランチ> -- <生成したファイルの場所>` に結果が出る |
| 3 | 同期と日次レポートのワークフローが、Actions に出ている | `gh workflow list --repo <リポジトリ>` に出る |
| 4 | 手元の権限が、足りている | `gh auth status` の Token scopes に、`repo`・`project`・`read:org` が出る |
| 5 | `@claude` の対話が、つながっている | 利用者の報告（Claude の返信が付いたか）。<br>AI は、コメントの内容を、読み取りで確かめる |
| 6 | 外部の連携が、できている | 該当する手順書の確認の項目 |
| 7 | 「Auto-close issue」が、オフになっている（オフにした場合） | `gh api graphql` で Project の `workflows` を読み、「Auto-close issue」の `enabled` が `false` になっている |

この確認が終わるまで、手順10（後片付け）には、進まない。  
