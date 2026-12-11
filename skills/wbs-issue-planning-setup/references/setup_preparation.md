# セットアップ前の準備

WBS と GitHub Issues を連携する前に、利用者が行う準備を順に説明する。  
Google スプレッドシートを使わない場合は手順2から進める。  
AI にパスワード・トークン・認証コード・秘密鍵を見せない。  

## 目次

- [手順1：Google スプレッドシートの接続を準備する](#手順1google-スプレッドシートの接続を準備する)
  - [Google 手順0：用意する値を決める](#google-手順0用意する値を決める)
  - [Google 手順1：API を有効にする](#google-手順1api-を有効にする)
  - [Google 手順2：サービスアカウントを作る](#google-手順2サービスアカウントを作る)
  - [Google 手順3：WBS を閲覧者として共有する](#google-手順3wbs-を閲覧者として共有する)
  - [AIのコメントを許可する場合](#aiのコメントを許可する場合)
  - [Google 手順4：手元から取得する](#google-手順4手元から取得する権限借用)
  - [Google 手順5：Actions から取得する](#google-手順5actions-から取得するworkload-identity-連携)
- [手順2：Actions 用の GitHub アプリを登録する](#手順2actions-用の-github-アプリを登録する)
- [手順3：手元の GitHub CLI を確認する](#手順3手元の-gh-にログインして権限を付ける)
- [準備ができたら](#準備ができたら)

## 手順1：Google スプレッドシートの接続を準備する

### Google 手順0：用意する値を決める

次の値を控える。  
以降の手順で、何度も使う。  

| 名前 | 例 | 分かる場所 |
| --- | --- | --- |
| プロジェクト ID | `my-project-123` | Google Cloud の画面の上部のプロジェクト選択 |
| プロジェクト番号 | `123456789012` | Google Cloud の「ダッシュボード」→「プロジェクト情報」 |
| リポジトリ | `<組織>/<リポジトリ名>` | GitHub のリポジトリ |
| サービスアカウントのメール | `wbs-reader@<プロジェクト ID>.iam.gserviceaccount.com` | 手順2 で作る |
| スプレッドシートの ID | URL の `/d/` と `/edit` の間 | スプレッドシートの URL |

### Google 手順1：API を有効にする

1. `https://console.cloud.google.com/apis/library` を開く。  
2. 画面上部で、対象のプロジェクトが選ばれていることを確認する。  
3. 次の API を、検索して開き、「有効にする」を押す。  
   有効なら「管理」と表示される。  
   - `Google Drive API`（このスキルの取得が使う）
   - `IAM Service Account Credentials API`（権限借用に必要）
   - `Security Token Service API`（Actions で使う。  
     手順5 の開始時に、有効にするよう求められることがある）

### Google 手順2：サービスアカウントを作る

1. `https://console.cloud.google.com/iam-admin/serviceaccounts` を開く。  
2. 「サービスアカウントを作成」を押す。  
3. 名前に `wbs-reader` などを入れ、作成する。  
4. このサービスアカウントには、プロジェクトの役割（ロール）を付けない。  
   読み取りに必要なのは、手順3 の共有だけである。  
5. 作成後に表示されるメールアドレスを控える。  

### Google 手順3：WBS を閲覧者として共有する

1. 対象のスプレッドシートを開く。  
2. 「共有」を押す。  
3. サービスアカウントのメールアドレスを入れ、権限を「閲覧者」にして、共有する。  
4. 組織外への共有が制限されている場合は、先に管理者に確認する。  

### AIのコメントを許可する場合

セットアップ時に、AIからWBSへのコメントを利用するかを確認する。  
利用する場合だけ、次の追加設定を行う。  

1. スプレッドシートの「共有」で、WBS用サービスアカウントの権限を「コメント可」にする。  
2. `https://console.cloud.google.com/apis/library/sheets.googleapis.com` を開く。  
   対象プロジェクトを選び、「有効にする」を押す。  
3. AIが、Sheets API用の認証スコープと接続を確認する。  
   既存の手元の認証情報を変更する必要がある場合は、変更前に影響を確認する。  

「コメント可」にしただけでは、機能は自動で有効にならない。  
利用する場合は、AIがセットアップの設定に記録する。  

### Google 手順4：手元から取得する（権限借用）

人がブラウザでログインして、サービスアカウントを借りる。  
鍵のファイルは作らない。  

1. 管理者が、手元で作業する人の Google アカウントに、WBS 取得用のサービスアカウントを借りる権限を付ける。  
   権限を付ける相手は、手元の認証でログインする人のメールアドレスである。  
   自分で作業する場合は、自分の Google アカウントを指定する。  

   1. `https://console.cloud.google.com/iam-admin/serviceaccounts` を開く。  
   2. 画面上部で、手順2 のサービスアカウントを作成したプロジェクトを選ぶ。  
   3. 一覧から、手順2 で作った WBS 取得用サービスアカウントのメールアドレスをクリックする。  
   4. 「アクセス権を持つプリンシパル」タブを開き、「アクセスを許可」を押す。  
   5. 「新しいプリンシパル」に、手元で作業する人の Google アカウントのメールアドレスを入力する。  
      サービスアカウントのメールアドレスではない。  
   6. ロールの選択欄で `Service Account Token Creator` を検索し、「サービス アカウント トークン作成者」（`roles/iam.serviceAccountTokenCreator`）を選ぶ。  
   7. 「保存」を押す。  
      権限の一覧に、指定したアカウントとロールが表示されることを確認する。  

   - 権限は、プロジェクト全体ではなく、WBS 取得用のサービスアカウントに付ける。  
   - 複数人が手元で取得する場合は、各自の Google アカウント、または対象者が所属する Google グループに権限を付ける。  
     手元の認証設定は各自が行う。  
   - 手順3 のスプレッドシート共有とは別の設定である。  
2. 既存の ADC 認証情報がある場合、次の認証で上書きされる。  
   `gcloud config set project` は既定のプロジェクトも変更する。  
   既存の設定を使っている場合は、実行前に AI と確認する。  
   手元の PowerShell で、次を実行する。  

   ```powershell
   gcloud auth login
   gcloud config set project <プロジェクト ID>
   gcloud auth application-default login --impersonate-service-account=<サービスアカウントのメール>
   ```

3. ブラウザでログインすると、手元の認証情報（ADC）ができる。  
4. 認証情報は、リポジトリの外（ユーザープロファイルなど）に保存される。  
   リポジトリに置かない。  

### Google 手順5：Actions から取得する（Workload Identity 連携）

GitHub Actions に、サービスアカウントを借りさせる。  
鍵のファイルは作らない。  
手順5-1〜5-4 は、Google Cloud の画面で行う。  

#### 5-1　プールを作る

1. `https://console.cloud.google.com/iam-admin/workload-identity-pools` を開く。  
2. 画面上部のプロジェクトを確認する。  
3. 初回は、「開始」を押す。  
   API の有効化を求められたら、「有効にする」を押す。  
4. 「プールを作成」を押し、名前に `github-actions` を入れる。  
   説明は任意（例：GitHub Actions から WBS 読み取り用のサービスアカウントを借りるためのプール）。  
5. 「続行」を押す。  

#### 5-2　プロバイダーを作る（同じ画面の続き）

1. プロバイダの種類で、`OpenID Connect（OIDC）` を選ぶ。  
2. プロバイダ名に `github` を入れる。  
3. 発行元（URL）に `https://token.actions.githubusercontent.com` を入れる。  
4. オーディエンスは、既定のままにする。  
5. 「続行」を押す。  
6. 属性のマッピングに、次の 2 行を入れる。  

   | Google の属性 | OIDC の属性 |
   | --- | --- |
   | `google.subject` | `assertion.sub` |
   | `attribute.repository` | `assertion.repository` |

7. 属性の条件に、次を入れる。  
   `<組織>/<リポジトリ名>` は、手順0 のリポジトリに置き換える。  

   `assertion.repository == "<組織>/<リポジトリ名>"`

   この条件がないと、ほかの GitHub リポジトリからも、このプールを使えてしまう。  
   必ず入れる。  
8. 「保存」を押す。  

#### 5-3　サービスアカウントを借りる権限を付ける

1. 手順5-1 の URL を開き、作ったプール（`github-actions`）を開く。  
2. 「アクセスを許可」を押す。  
3. 方式の選択では、**「サービス アカウントの権限借用を使用してアクセス権を付与する」** を選ぶ。  
   - 「フェデレーション ID を使用してアクセス権を付与する」は選ばない。  
     この方式は、対応する一部のサービスにしか使えず、スプレッドシート（Drive）は対象外である。  
4. 「サービスアカウントを選択」で、手順2 のサービスアカウントを選ぶ。  
5. 「プリンシパルを選択」で、属性名に `repository`、値に `<組織>/<リポジトリ名>` を入れる。  
6. 「保存」を押す。  
7. 続いて「接続を構成する」の画面が出たら、プロバイダー（`github`）を選ぶ。  
   構成ファイルのダウンロードは、Actions では使わない。  
   画面は、閉じてよい。  

#### 5-4　GitHub に登録する値を決める

プロジェクト番号は、IAM プリンシパルに表示される `principalSet://iam.googleapis.com/projects/<プロジェクト番号>/locations/...` の `<プロジェクト番号>` の部分を使う。  
登録する値は、次の 2 つである。  

| 名前 | 値 |
| --- | --- |
| `GCP_WIF_PROVIDER` | `projects/<プロジェクト番号>/locations/global/workloadIdentityPools/github-actions/providers/github` |
| `GCP_SERVICE_ACCOUNT` | サービスアカウントのメール |

#### 5-5　GitHub に登録する

リポジトリのルートで、次を実行する（`gh` でログイン済みで、リポジトリの管理権限があること）。  

```powershell
gh variable set GCP_WIF_PROVIDER --repo <組織>/<リポジトリ名> --body "<上の値>"
gh variable set GCP_SERVICE_ACCOUNT --repo <組織>/<リポジトリ名> --body "<サービスアカウントのメール>"
gh variable list --repo <組織>/<リポジトリ名>
```

画面で行う場合は、`https://github.com/<組織>/<リポジトリ名>/settings/variables/actions` を開き、「New repository variable」を押す。  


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
   | GitHub App name | 通知の投稿者として表示される名前（34 文字まで）。<br>GitHub 全体で重複できないため、組織やプロジェクトの略称を入れる（例：`<略称>-wbs-notice`）。<br>名前を控える |
   | Description | 例：WBS 同期の通知を投稿する |
   | Homepage URL | リポジトリの URL |
   | Callback URL・Setup URL | 空のまま |
   | Webhook の「Active」 | チェックを外す（イベントを受け取らないため） |
   | Where can this GitHub App be installed? | Only on this account |

3. 「Permissions」で、次の表の権限を付ける。  
表にない項目は、「No access」のままにする。  

   | 種類 | 項目 | 値 | 使い道 |
   | --- | --- | --- | --- |
   | Repository permissions | Issues | Read and write | Issue の作成・変更、コメントの投稿と最小化（折りたたみ） |
   | Repository permissions | Contents | Read and write | 専用ブランチへの保存 |
   | Repository permissions | Metadata | Read-only（自動で付く。<br>変えない） | 必須 |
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

1. `https://github.com/<組織>/<リポジトリ名>/settings/variables/actions` を開く。  
   「New repository variable」を押す。  
   - Name：`WBS_APP_CLIENT_ID` を入力する。  
   - Value：2-2 で控えた Client ID を入力する。  

   「Add variable」を押す。  
2. `https://github.com/<組織>/<リポジトリ名>/settings/secrets/actions` を開く。  
   「New repository secret」を押す。  
   - Name：`WBS_APP_PRIVATE_KEY` を入力する。  
   - Secret：2-3 で作った `.pem` ファイルの中身をすべて入力する。  
     `-----BEGIN` の行から `-----END` の行までを含める。  

   「Add secret」を押す。  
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
| 組織の Settings に「Developer settings」が出ない | 組織の Owner か、GitHub App manager の権限が無い。<br>組織の管理者に、作業か権限を依頼する |
| 「Key pairs」が無い | 画面が変わっている。<br>設定ページの中で「private key」「New key」を探す |
| Actions の「Create GitHub App token」が失敗する | Client ID（App ID と取り違えていないか）、秘密鍵の中身（全行を入れたか）、アプリのインストール先（対象のリポジトリが選ばれているか）を確かめる |
| 同期で、組織の Project が読めない | アプリの「Organization permissions」の「Projects」が「Read and write」になっているか、権限を足した後にインストール先で承認したかを確かめる |


## 手順3：手元の `gh` にログインして、権限を付ける

手元で、同期や操作を行う場合に要る。  
Actions だけで運用するなら、不要。  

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


## 準備ができたら

### AIによるIssue分類を利用する場合

セットアップ時に、AIによるラベル分類を利用するかを確認する。  
利用する場合は、分類したいラベル名と、その判定基準を伝える。  
ラベルがすでにある場合は、そのまま使う。  
ラベルがない場合は、セットアップ時に作成する。  

WBS用 GitHub アプリのBot名を、AIに伝える。  
Bot名には `[bot]` を含める。  
このBotが作成したIssueだけを許可するため、`*` は指定しない。  
Claude Codeの認証には、既存の `CLAUDE_CODE_OAUTH_TOKEN` を使う。  

新しいWBSの課題は、Issueが作られたときに分類する。  
既存Issueは、親Issueへ紐づけた後に「WBS Issue Classification」を手動実行し、Issue番号を指定する。  
AIが迷った場合や、分類ラベルがすでに付いている場合は変更しない。  

### セットアップを始める

AI に準備ができたことを伝え、WBS と既存の Issue の調査からセットアップを進める。  
専用ブランチのプッシュは、設定と紐づけ表を用意した後に行う。  
