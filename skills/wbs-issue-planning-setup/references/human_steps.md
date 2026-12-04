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
  - [手順2：Actions 用のトークンを登録する](#手順2actions-用のトークンを登録する)
    - [2-1　トークンを作る（Fine-grained tokens）](#2-1トークンを作るfine-grained-tokens)
      - [画面を開く](#画面を開く)
      - [設定する](#設定する)
      - [作成する](#作成する)
      - [困ったとき](#困ったとき)
    - [2-2　Secrets に登録する](#2-2secrets-に登録する)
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
| 2 | Actions 用のトークンを登録する | 常に（定期同期を使う場合） |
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
| トークンの Secret 名 | `WBS_ISSUE_TOKEN` | 設定の `actions.token_secret` |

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

## 手順2：Actions 用のトークンを登録する

標準の `GITHUB_TOKEN` は、組織の Project を操作できない。
Issue と Project を操作できるトークンを、作って、登録する。

### 2-1　トークンを作る（Fine-grained tokens）

このリポジトリだけに、必要な権限だけを付けたトークンを作る。
classic の「Tokens (classic)」は、アクセスできる全リポジトリに及ぶため、選ばない。

#### 画面を開く

1. `https://github.com/settings/personal-access-tokens` を開く。
   - 画面で開く場合は、右上の自分のアイコンを押し、「Settings」を選ぶ。左のメニューの一番下の「Developer settings」を押し、「Personal access tokens」を押し、「Fine-grained tokens」を選ぶ。
2. 画面の見出しが「Fine-grained personal access tokens」であることを確認する。「Personal access tokens (classic)」の画面なら、左のメニューで「Fine-grained tokens」を選び直す。
3. 右上の「Generate new token」を押す。

#### 設定する

画面の上から順に行う。
入力する値は、表に書いてある。操作は、箇条書きのとおりに行う。

**1. 上の欄**

- 次の表の値を、入力する・選ぶ。

  | 項目 | 値 |
  | --- | --- |
  | Token name | `WBS_ISSUE_TOKEN` |
  | Resource owner | リポジトリのある組織 |
  | Expiration | 有効期限（例：90 日）。日付を控える |

**2. Repository access**

- 「Only select repositories」を選ぶ。
- 「Select repositories」を押して、対象のリポジトリだけを選ぶ。

**3. Permissions（リポジトリの権限）**

- 「Permissions」の「Repository」タブが開いていることを確認する。
- 「Add permissions」を押す。
- 次の表の項目を、一覧から選んで、追加する。
- 追加した項目の「Access」を、表の値にする。

  | 項目 | Access（値） | 使い道 |
  | --- | --- | --- |
  | Issues | Read and write | Issue の作成・変更、コメントの投稿と最小化（折りたたみ） |
  | Contents | Read and write | 専用ブランチへの保存 |
  | Metadata | Read-only（自動で付く。変えない） | 必須 |

**4. Permissions（組織の権限）**

- 「Permissions」の「Organization」タブを押す。
- 「Add permissions」を押す。
- 一覧から「Projects」を選んで、追加する（Project の操作に使う）。
- 追加した「Projects」の「Access」を、「Read and write」にする。

表にない項目は、追加しない。

#### 作成する

- 画面の下の「Generate token」を押す。
- 確認の画面が出たら、もう一度「Generate token」を押す。
- 表示されたトークンを、コピーする。この画面を閉じると、二度と表示されない。

#### 困ったとき

| 症状 | 対応 |
| --- | --- |
| 「Resource owner」に組織が出ない | 組織が、このタイプのトークンを許可していない。組織の管理者に、許可（組織の設定の「Personal access tokens」）を依頼する |
| 「承認待ち」と出る | 組織が、トークンの承認を求めている。管理者が承認するまで使えない。管理者に承認を依頼する |
| 組織の権限に `Projects` が出ない | 「Resource owner」が、個人のアカウントになっている場合は、組織を選び直す。組織の場合は、「Permissions」の「Organization」タブを押してから、「Add permissions」を押す（「Repository」タブのままだと、組織の項目は出ない） |

### 2-2　Secrets に登録する

1. リポジトリのルートで、PowerShell を開く。
2. 次を実行する。`<組織>/<リポジトリ名>` は、手順0 のリポジトリに置き換える。

   ```powershell
   gh secret set WBS_ISSUE_TOKEN --repo <組織>/<リポジトリ名>
   ```

3. 「Paste your secret:」と表示されたら、手順2-1 でコピーしたトークンを貼り付けて、Enter を押す。値は、コマンドに直接書かない。
4. 画面で行う場合は、`https://github.com/<組織>/<リポジトリ名>/settings/secrets/actions` を開き、「New repository secret」を押す。Name に `WBS_ISSUE_TOKEN`、Secret にトークンを入れて、「Add secret」を押す。
5. 確認：次を実行して、`WBS_ISSUE_TOKEN` の名前が出れば、できている（値は出ない）。

   ```powershell
   gh secret list --repo <組織>/<リポジトリ名>
   ```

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
- `.claude/skills/wbs-issue-planning/`
- 変更した既存のファイル（`@claude` のワークフローなど）

### 3-2　マージ

1. 手順1 と手順2 が、できていることを確かめる。
2. `https://github.com/<組織>/<リポジトリ名>/pulls` を開き、「New pull request」から、既定のブランチ宛ての PR を作る。
3. レビューを受けて、「Merge pull request」を押す。
4. 確認：`https://github.com/<組織>/<リポジトリ名>/actions` を開き、左の一覧に、同期のワークフロー（`WBS Issue Sync`）が出ていれば、できている。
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
内容は、次の 3 つ。

- `permissions`：`contents` と `issues` を、`write` にする。
- `astral-sh/setup-uv`：実行環境に、`uv` を入れる。
- claude-code-action の手順：`WBS_ISSUE_TOKEN` にトークンを渡し、`uv run` と `git` の許可を足す。

1. AI が、既存の設定を壊さずに、ワークフローに反映し、変更の差分を、報告に載せる（人の作業は、要らない）。
2. 手順3 のコミットに、変更したワークフローも、含める。
3. マージの後、動作を確認する。担当の Issue を開き、コメント欄に、半角の `@claude` で始まる、次のコメントを書く。

   `@claude wbs-issue-planning スキルを使って、この Issue の紐づけの情報を教えてください`

4. 数分後に、Claude の返信が付き、紐づけの情報（親、WBS の行など）が出れば、つながっている。
5. 投稿済みの通知のコメントの `＠claude`（全角の ＠）は、起動を避けるために、そうしてある。実際に頼むときは、半角の @ で書く。

前提となる、手順1（専用ブランチ）と、手順2（`WBS_ISSUE_TOKEN`）が、済んでいること。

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
| 2 | トークンが、登録されている | `gh secret list --repo <リポジトリ>` に `WBS_ISSUE_TOKEN` が出る |
| 3 | 生成したファイルが、既定のブランチに入っている | `git ls-tree -r --name-only origin/<既定のブランチ> -- <生成したファイルの場所>` に結果が出る |
| 3 | 同期のワークフローが、Actions に出ている | `gh workflow list --repo <リポジトリ>` に出る |
| 4 | 手元の権限が、足りている | `gh auth status` の Token scopes に、`repo`・`project`・`read:org` が出る |
| 5 | `@claude` の対話が、つながっている | 利用者の報告（Claude の返信が付いたか）。AI は、コメントの内容を、読み取りで確かめる |
| 6 | 外部の連携が、できている | 該当する手順書の確認の項目 |
| 7 | 「Auto-close issue」が、オフになっている（オフにした場合） | `gh api graphql` で Project の `workflows` を読み、「Auto-close issue」の `enabled` が `false` になっている |

この確認が終わるまで、手順10（後片付け）には、進まない。
