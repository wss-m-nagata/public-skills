# WBS の取得（Google スプレッドシート）

WBS が Google スプレッドシートにある場合に、プログラムから Excel として取得できるようにする手順。
読み取り専用で取得し、鍵のファイル（JSON）は作らない。
Google の画面や名称は変わることがあるため、ラベルが違うときは、目的に合う項目を選ぶ。
操作は、利用者（Google Cloud の管理権限を持つ人）が行う。
AI は、パスワード・トークン・認証コードを、聞いたり入力したりしない。

## 全体の流れ

| 手順 | 内容 | 手元 | Actions |
| --- | --- | --- | --- |
| 0 | 用意する値を決める | 必要 | 必要 |
| 1 | API を有効にする | 必要 | 必要 |
| 2 | 読み取り専用のサービスアカウントを作る | 必要 | 必要 |
| 3 | WBS をサービスアカウントに閲覧者として共有する | 必要 | 必要 |
| 4 | 手元から取得する（権限借用） | 必要 | 不要 |
| 5 | Actions から取得する（Workload Identity 連携） | 不要 | 必要 |
| 6 | 取得を確かめる | 必要 | 必要 |

手元と Actions は、同じサービスアカウントを使う。
違うのは、サービスアカウントを借りる方法だけである。
手元は、人がブラウザでログインして借りる。
Actions は、人がいないため、GitHub が発行する ID を Google に信頼させて借りる。

## 手順0：用意する値を決める

次の値を控える。
以降の手順で、何度も使う。

| 名前 | 例 | 分かる場所 |
| --- | --- | --- |
| プロジェクト ID | `my-project-123` | Google Cloud の画面の上部のプロジェクト選択 |
| プロジェクト番号 | `123456789012` | 同じ選択画面、または「ダッシュボード」 |
| リポジトリ | `<組織>/<リポジトリ名>` | GitHub のリポジトリ |
| サービスアカウントのメール | `wbs-reader@<プロジェクト ID>.iam.gserviceaccount.com` | 手順2 で作る |
| スプレッドシートの ID | URL の `/d/` と `/edit` の間 | スプレッドシートの URL |

## 手順1：API を有効にする

1. `https://console.cloud.google.com/apis/library` を開く。
2. 画面上部で、対象のプロジェクトが選ばれていることを確認する。
3. 次の API を、検索して開き、「有効にする」を押す。有効なら「管理」と表示される。
   - `Google Drive API`（このスキルの取得が使う）
   - `IAM Service Account Credentials API`（権限借用に必要）
   - `Security Token Service API`（Actions で使う。手順5 の開始時に、有効にするよう求められることがある）

## 手順2：サービスアカウントを作る

1. `https://console.cloud.google.com/iam-admin/serviceaccounts` を開く。
2. 「サービスアカウントを作成」を押す。
3. 名前に `wbs-reader` などを入れ、作成する。
4. このサービスアカウントには、プロジェクトの役割（ロール）を付けない。読み取りに必要なのは、手順3 の共有だけである。
5. 作成後に表示されるメールアドレスを控える。

## 手順3：WBS を閲覧者として共有する

1. 対象のスプレッドシートを開く。
2. 「共有」を押す。
3. サービスアカウントのメールアドレスを入れ、権限を「閲覧者」にして、共有する。
4. 組織外への共有が制限されている場合は、先に管理者に確認する。

## 手順4：手元から取得する（権限借用）

人がブラウザでログインして、サービスアカウントを借りる。
鍵のファイルは作らない。

1. 管理者が、手元で作業する Google ユーザーに、そのサービスアカウントの `Service Account Token Creator`（`roles/iam.serviceAccountTokenCreator`）を付ける。
   - 付与先は、プロジェクト全体ではなく、そのサービスアカウントだけにする。
   - 画面: `https://console.cloud.google.com/iam-admin/serviceaccounts` で、サービスアカウントを開き、「権限」タブで「アクセス権を付与」を押す。
2. 手元の PowerShell で、次を実行する。

   ```powershell
   gcloud auth login
   gcloud config set project <プロジェクト ID>
   gcloud auth application-default login --impersonate-service-account=<サービスアカウントのメール>
   ```

3. ブラウザでログインすると、手元の認証情報（ADC）ができる。
4. 認証情報は、リポジトリの外（ユーザープロファイルなど）に保存される。リポジトリに置かない。

## 手順5：Actions から取得する（Workload Identity 連携）

GitHub Actions に、サービスアカウントを借りさせる。
鍵のファイルは作らない。
手順5-1〜5-4 は、Google Cloud の画面で行う。

### 5-1　プールを作る

1. `https://console.cloud.google.com/iam-admin/workload-identity-pools` を開く。
2. 画面上部のプロジェクトを確認する。
3. 初回は、「開始」を押す。API の有効化を求められたら、「有効にする」を押す。
4. 「プールを作成」を押し、名前に `github-actions` を入れる。説明は任意（例：GitHub Actions から WBS 読み取り用のサービスアカウントを借りるためのプール）。
5. 「続行」を押す。

### 5-2　プロバイダーを作る（同じ画面の続き）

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

7. 属性の条件に、次を入れる。`<組織>/<リポジトリ名>` は、手順0 のリポジトリに置き換える。

   `assertion.repository == "<組織>/<リポジトリ名>"`

   この条件がないと、ほかの GitHub リポジトリからも、このプールを使えてしまう。必ず入れる。
8. 「保存」を押す。

### 5-3　サービスアカウントを借りる権限を付ける

1. 手順5-1 の URL を開き、作ったプール（`github-actions`）を開く。
2. 「アクセスを許可」を押す。
3. 方式の選択では、**「サービス アカウントの権限借用を使用してアクセス権を付与する」** を選ぶ。
   - 「フェデレーション ID を使用してアクセス権を付与する」は選ばない。この方式は、対応する一部のサービスにしか使えず、スプレッドシート（Drive）は対象外である。
4. 「サービスアカウントを選択」で、手順2 のサービスアカウントを選ぶ。
5. 「プリンシパルを選択」で、属性名に `repository`、値に `<組織>/<リポジトリ名>` を入れる。
6. 「保存」を押す。
7. 続いて「接続を構成する」の画面が出たら、プロバイダー（`github`）を選ぶ。構成ファイルのダウンロードは、Actions では使わない。画面は、閉じてよい。

### 5-4　GitHub に登録する値を決める

登録する値は、次の 2 つである。

| 名前 | 値 |
| --- | --- |
| `GCP_WIF_PROVIDER` | `projects/<プロジェクト番号>/locations/global/workloadIdentityPools/github-actions/providers/github` |
| `GCP_SERVICE_ACCOUNT` | サービスアカウントのメール |

- プロバイダーの値は、先頭の `//iam.googleapis.com/` を付けない。画面に表示される `//iam.googleapis.com/` 付きの値は、「オーディエンス」であり、ここには使わない。
- プロジェクト番号は、プロジェクト ID ではない。手順0 で控えた番号を使う。
- この 2 つは、秘密の値ではない。Variables（GitHub の「Actions variables」）に登録する。組織の方針で伏せたいときは、Secrets に登録し、ワークフローの `vars.` を `secrets.` に変える。

### 5-5　GitHub に登録する

リポジトリのルートで、次を実行する（`gh` でログイン済みで、リポジトリの管理権限があること）。

```powershell
gh variable set GCP_WIF_PROVIDER --repo <組織>/<リポジトリ名> --body "<上の値>"
gh variable set GCP_SERVICE_ACCOUNT --repo <組織>/<リポジトリ名> --body "<サービスアカウントのメール>"
gh variable list --repo <組織>/<リポジトリ名>
```

画面で行う場合は、`https://github.com/<組織>/<リポジトリ名>/settings/variables/actions` を開き、「New repository variable」を押す。

### 5-6　設定に書く

ワークフローには、`permissions: id-token: write` が要る（生成するワークフローには付いている）。
設定の `actions.wbs_auth` に、GitHub の Variables の名前を書く。
生成するワークフローに、認証の steps（`google-github-actions/auth`）が入る。

```json
"actions": {
    "wbs_auth": {
        "type": "google_wif",
        "provider_variable": "GCP_WIF_PROVIDER",
        "service_account_variable": "GCP_SERVICE_ACCOUNT"
    }
}
```

Secrets に登録した場合は、生成されたワークフローの `vars.` を `secrets.` に変える。

## 手順6：取得を確かめる

- 手元: 設定の `wbs.fetch_command` を実行し、Excel が保存されることを確かめる。
- Actions: 取得だけを行う確認用のワークフローを、フィーチャーブランチにプッシュして動かす。
  - `push` のトリガーなら、既定のブランチに入れなくても動く。
  - `workflow_dispatch` は、既定のブランチに入るまで使えない。
  - 取得に使うスクリプトと、その依存の定義（`pyproject.toml`、`uv.lock`）も、同じブランチに入れる。
  - 取得後に、ファイルの大きさとシート名を表示し、読めたことを確認する。

## エラー時の確認

| 症状 | 確認すること |
| --- | --- |
| `auth` の手順で失敗する | 属性の条件のリポジトリ名、手順5-3 の権限、手順1 の API（`IAM Service Account Credentials API`、`Security Token Service API`）、`GCP_WIF_PROVIDER` の値（先頭に `//iam.googleapis.com/` を付けていないか、プロジェクト番号か） |
| 403（取得で） | 手順3 の共有、手順1 の `Google Drive API` |
| 404（取得で） | スプレッドシートの ID、サービスアカウントへの共有 |
| `Unable to acquire impersonated credentials`（手元） | 手順4 の `Service Account Token Creator`、`IAM Service Account Credentials API` |
| `invalid_grant`（手元） | `gcloud auth application-default login --impersonate-service-account=…` をやり直す |
| `Project directory … does not exist`（Actions） | 取得スクリプトと `pyproject.toml` が、動かしたブランチに入っているか |

## 運用・後片付け

- スプレッドシート ID や、サービスアカウントのメールは、設定として管理する。認証情報をリポジトリに置かない。
- 共有先と、`Service Account Token Creator` の付与先を、定期的に棚卸しする。
- 確認用のワークフローは、確認後に削除する。
- WBS を更新するのは人であり、プログラムからのアクセスは、読み取り専用に固定する。
