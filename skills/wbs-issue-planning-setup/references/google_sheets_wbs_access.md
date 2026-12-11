# WBS の取得（Google スプレッドシート）

事前の Google Cloud と GitHub の設定は、[セットアップ前の準備](setup_preparation.md)の手順1を行う。  
以下はセットアップ中の設定と動作確認である。  

## 設定に書く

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
| `auth` の手順で失敗する | 属性の条件のリポジトリ名、事前準備の Google 手順5-3 の権限、事前準備の Google 手順1 の API（`IAM Service Account Credentials API`、`Security Token Service API`）、`GCP_WIF_PROVIDER` の値（先頭に `//iam.googleapis.com/` を付けていないか、プロジェクト番号か） |
| 403（取得で） | 事前準備の Google 手順3 の共有、Google 手順1 の `Google Drive API` |
| 404（取得で） | スプレッドシートの ID、サービスアカウントへの共有 |
| `Unable to acquire impersonated credentials`（手元） | 事前準備の Google 手順4 の `Service Account Token Creator`、`IAM Service Account Credentials API` |
| `invalid_grant`（手元） | `gcloud auth application-default login --impersonate-service-account=…` をやり直す |
| `Project directory … does not exist`（Actions） | 取得スクリプトと `pyproject.toml` が、動かしたブランチに入っているか |

## 運用・後片付け

- スプレッドシート ID や、サービスアカウントのメールは、設定として管理する。  
  認証情報をリポジトリに置かない。  
- 共有先と、`Service Account Token Creator` の付与先を、定期的に棚卸しする。  
- 確認用のワークフローは、確認後に削除する。  
- WBS を更新するのは人であり、プログラムからのアクセスは、読み取り専用に固定する。  
