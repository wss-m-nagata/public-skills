# 人が行う作業の手順 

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
    - [2-1　アプリを登録する](#2-1アプリを登録する)
    - [2-2　表示を整え、Client ID を控える](#2-2表示を整えclient-id-を控える)
    - [2-3　秘密鍵を作る](#2-3秘密鍵を作る)
    - [2-4　リポジトリに入れる](#2-4リポジトリに入れる)
    - [2-5　変数とシークレットに登録する](#2-5変数とシークレットに登録する)
      - [困ったとき](#困ったとき)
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

以降の手順で使う。控えておく。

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
手元には、そのブランチを取り出した作業用のフォルダができている。
その中で、紐づけ表をコミットして、プッシュする。

1. リポジトリのルートで、PowerShell を開く。
2. 次を、1 行ずつ実行する。`scripts/wbs-issue-planning/data` は、手順0 の「紐づけ表のフォルダ」に置き換える。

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

標準の `GITHUB_TOKEN` は、組織の Project を操作できない。
Issue と Project の操作と、通知のコメントの投稿には、専用の GitHub アプリを使う。
個人のトークンを使わないのは、持ち主の異動や有効期限で止まらないようにするためと、通知のコメントの投稿者を、担当者と分けるためである。
投稿者が担当者と同じアカウントだと、自分のコメントになり、担当者に通知が届かない。

この手順は、組織の Owner か、組織の GitHub アプリを管理する権限（GitHub App manager）を持つ人が行う。
シークレットと変数の登録には、リポジトリの Settings を開ける権限が要る。

### 2-1　アプリを登録する

1. `https://github.com/organizations/<組織>/settings/apps/new` を開く。
   - 画面で開く場合は、組織の「Settings」を開き、左のメニューの一番下の「Developer settings」→「GitHub Apps」を押し、「New GitHub App」を押す。
2. 次の表の値を、入力する・選ぶ。

   | 項目 | 値 |
   | --- | --- |
   | GitHub App name | 通知の投稿者として表示される名前（34 文字まで）。GitHub 全体で重複できないため、組織やプロジェクトの略称を入れる（例：`<略称>-wbs-notice`）。名前を控える |
   | Description | 例：WBS 同期の通知を投稿する |
   | Homepage URL | リポジトリの URL |
   | Callback URL・Setup URL | 空のまま |
   | Webhook の「Active」 | チェックを外す（イベントを受け取らないため） |
   | Where can this GitHub App be installed? | Only on this account |

3. 「Permissions」で、次の表の権限を付ける。表にない項目は、「No access」のままにする。

   | 種類 | 項目 | 値 | 使い道 |
   | --- | --- | --- | --- |
   | Repository permissions | Issues | Read and write | Issue の作成・変更、コメントの投稿と最小化（折りたたみ） |
   | Repository permissions | Contents | Read and write | 専用ブランチへの保存 |
   | Repository permissions | Metadata | Read-only（自動で付く。変えない） | 必須 |
   | Organization permissions | Projects | Read and write | 組織の Project の操作 |

   「Repository permissions」の「Projects」は、古い形式の Project 用である。
   組織の Project には使わないため、「No access」のままにする。
   権限をあとから足すと、インストール先で承認し直す必要がある。

4. 「Create GitHub App」を押す。

### 2-2　表示を整え、Client ID を控える

1. アプリの設定ページ（`https://github.com/organizations/<組織>/settings/apps/<アプリ名>`）の左の「General」を開く。
   - `https://github.com/apps/<アプリ名>` は公開ページで、設定はできない。
2. 「Display information」で、ロゴの画像を登録する（任意）。
   通知のコメントに、投稿者のアイコンとして表示される。
3. 上の「About」にある「Client ID」を控える。
   「App ID」とは別の値なので、取り違えない。

### 2-3　秘密鍵を作る

1. 設定ページの左の「Credentials」を押す。
2. 上のタブで「Key pairs」を選ぶ。
   隣の「Client secrets」は、利用者のログインに使うもので、使わない。
3. 「New key」を押す。
   `.pem` のファイルがダウンロードされる。
4. このファイルは、2-5 で登録したら、手元から消す。
   ほかの場所に置いたり、送ったりしない。
   AI にも見せない。

### 2-4　リポジトリに入れる

1. 設定ページの左の「Install App」を押し、組織の「Install」を押す。
2. 「Only select repositories」を選び、対象のリポジトリだけを選んで、「Install」を押す。

### 2-5　変数とシークレットに登録する

1. `https://github.com/<組織>/<リポジトリ名>/settings/variables/actions` を開き、「New repository variable」を押す。
   Name に、手順0 の「Client ID の変数名」を入れ、Value に、2-2 で控えた Client ID を入れて、「Add variable」を押す。
2. `https://github.com/<組織>/<リポジトリ名>/settings/secrets/actions` を開き、「New repository secret」を押す。
   Name に、手順0 の「秘密鍵のシークレット名」を入れ、Secret に、2-3 の `.pem` ファイルの中身すべて（`-----BEGIN` の行から `-----END` の行まで）を入れて、「Add secret」を押す。
   - PowerShell で行う場合は、`Get-Content <.pem のパス> -Raw -Encoding utf8 | gh secret set <秘密鍵のシークレット名> --repo <組織>/<リポジトリ名>` を実行する。
     値は、コマンドに直接書かない。
3. 2-3 の `.pem` ファイルを消す。
4. 確認：次を実行して、変数とシークレットの名前が出れば、できている（シークレットの値は出ない）。

   ```powershell
   gh variable list --repo <組織>/<リポジトリ名>
   gh secret list --repo <組織>/<リポジトリ名>
   ```

#### 困ったとき

| 症状 | 対応 |
| --- | --- |
| 組織の Settings に「Developer settings」が出ない | 組織の Owner か、GitHub App manager の権限が無い。組織の管理者に、作業か権限を依頼する |
| 「Key pairs」が無い | 画面が変わっている。設定ページの中で「private key」「New key」を探す |
| Actions の「Create GitHub App token」が失敗する | Client ID（App ID と取り違えていないか）、秘密鍵の中身（全行を入れたか）、アプリのインストール先（対象のリポジトリが選ばれているか）を確かめる |
| 同期で、組織の Project が読めない | アプリの「Organization permissions」の「Projects」が「Read and write」になっているか、権限を足した後にインストール先で承認したかを確かめる |

## 手順3：生成したファイルをコミットして、マージする

### 3-1　コミットとプッシュ

1. 完了の報告の「生成・変更したファイル」の一覧を、確認する。
2. 通常の作業ブランチで、そのファイルだけを `git add` する。専用ブランチの作業用のフォルダ（`.wbs-issue-data`）は、含めない。
3. コミットして、プッシュする。

   ```powershell
   git add <一覧のファイル>
   git commit -m "<メッセージ>"
   git push
   ```

対象の例（既定の置き場）：

- `scripts/wbs-issue-planning/`（`uv.lock` を含む。`.venv` は対象外）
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
5. 「WBS Issue Sync」を選び、「Run workflow」を押す。「dry_run」にチェックが入っている状態で、実行する。成功すれば、つながっている。

ワークフローが一覧に出ない場合は、既定のブランチに、ファイルがあるかを確かめる。

## 手順4：手元の `gh` にログインして、権限を付ける

手元で、同期や操作を行う場合に要る。Actions だけで運用するなら、不要。

1. PowerShell で、次を、順に実行する。

   ```powershell
   gh auth login
   gh auth refresh -s project,read:org
   ```

2. ブラウザが開いたら、画面の指示に従って、ログインする。
3. 確認：次を実行して、「Token scopes」の行に、`repo`、`project`、`read:org` が出れば、できている。

   ```powershell
   gh auth status
   ```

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
3. マージの後、動作を確認する。担当の Issue を開き、コメント欄に、半角の `@claude` で始まる、次のコメントを書く。

   `@claude wbs-issue-planning スキルを使って、この Issue の紐づけの情報を教えてください`

4. 数分後に、Claude の返信が付き、紐づけの情報（親、WBS の行など）が出れば、つながっている。
5. 投稿済みの通知のコメントの `＠claude`（全角の ＠）は、起動を避けるために、そうしてある。実際に頼むときは、半角の @ で書く。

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
| 5 | `@claude` の対話が、つながっている | 利用者の報告（Claude の返信が付いたか）。AI は、コメントの内容を、読み取りで確かめる |
| 6 | 外部の連携が、できている | 該当する手順書の確認の項目 |
| 7 | 「Auto-close issue」が、オフになっている（オフにした場合） | `gh api graphql` で Project の `workflows` を読み、「Auto-close issue」の `enabled` が `false` になっている |

この確認が終わるまで、手順10（後片付け）には、進まない。
