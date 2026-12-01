# 外部の課題管理システムとの連携

現時点では Backlog を対象とする。
セットアップ時に利用の有無を確認し、利用しない場合は設定しない。
利用しない場合は MCP や GitHub Secrets を用意する必要はなく、外部接続がないことを理由に WBS と GitHub のセットアップを止めない。
WBS の階層（小項目など）・項目名・備考の全文（複数行のセルの2行目以降を含む）から、対象 Project の Backlog 課題キー（例：`PROJ-123`）を探す（列を限定する設定はない）。ある場合、起票する GitHub Issue にはリンクだけを載せる。
現時点で課題キーのある行がなくても、将来の行に備えて、セットアップ時に連携を入れておける。その場合、リンクの動作は、見本の行での確認になる。
対象 Project が一つの場合は、`Backlog #28` のように Backlog と明記された番号もリンクにできる。単独の `#28` は GitHub Issue の可能性もあるため、自動では Backlog と判断しない。
Backlog の本文は起票時には取得せず、担当者が `@claude` で作業計画を相談するときに参照する。
Backlog の課題の作成・更新・削除は行わない。

## 調査と設定

1. Backlog の利用有無、参照するプロジェクト、手元で利用できる Backlog MCP を確認する。
   既存の設定ファイル・利用可能なツール・コマンドを調べ、利用者が既に指定した情報は再質問しない。
2. 接続・認証の確認は状態だけを表示し、課題の本文は起票前には取得しない。
   手元の Backlog MCP で、スペース（`get_space`）、対象プロジェクト（`get_project`）、課題の件数（`count_issues`。件数のみ）を読み取りで確かめる。
   接続先のドメイン（`.backlog.com` か `.backlog.jp` か）は、手元の MCP の設定（サーバー名・コマンド・環境変数名と、ドメインの値）から確かめる。API キーの値は読まない。
   起票後の対話で内容を参照したときは、共有可能な情報だけを GitHub に記載する。
3. `issue_tracker` に対象プロジェクトと MCP のサーバー設定を記録する。
   `generate.py` が `paths.tracker_mcp_config` に MCP 設定ファイルを生成する。
4. 利用者が使う対話の起動経路を調査し、手元と GitHub Actions の両方に接続を用意する。
   MCP を手元で使えることと、GitHub Actions の実行環境に存在することは別の確認である。
   GitHub Actions を使わないと明示された環境では、対象となる実行環境を提案書に記録する。
5. API キーなどの秘密値は、利用者が対象リポジトリの GitHub Secrets に登録する。
   ローカルは利用者が環境変数を設定する。AI は値を受け取らず、表示・ファイル保存・コミット・ログ出力をしない。
6. 接続できない場合は、システム名、接続先、手元／Actions のどちらで失敗したか、必要な準備を報告する。
   課題情報を取得できなかったことを隠して、調査済みとはしない。

## Backlog の例

利用可能な Backlog MCP を選び、そのサーバーが要求する設定名を確認する。
例えば `backlog-mcp-server` を使う場合、設定にはドメインと環境変数参照のみを持たせる。
対象プロジェクトには、利用者が参照対象としたプロジェクトのキーを記載する。

```json
{
  "issue_tracker": {
    "type": "mcp",
    "system": "Backlog",
    "projects": ["EXAMPLE"],
    "server_name": "backlog",
    "server": {
      "command": "npx",
      "args": ["-y", "backlog-mcp-server"],
      "env": {
        "BACKLOG_DOMAIN": "example.backlog.com",
        "BACKLOG_API_KEY": "${BACKLOG_API_KEY}"
      }
    },
    "secret_env": {"BACKLOG_API_KEY": "BACKLOG_API_KEY"}
  }
}
```

原則として、利用者自身が対話可能な端末で次を実行し、表示される入力欄にキーを貼り付ける。値はコマンドに直接書かない。

```bash
gh secret set BACKLOG_API_KEY --repo <owner>/<repo>
```

GUI で登録する場合は、対象リポジトリの **Settings → Secrets and variables → Actions → Secrets → New repository secret** を開く。
Name に `BACKLOG_API_KEY`、Secret に API キーを入力し、**Add secret** を押す。
Settings が見えない場合など、権限が不足しているときは、リポジトリの管理者に登録を依頼する。

登録名は、次のコマンドで確認できる。キーの値や Backlog への接続は、この確認では分からない。

```bash
gh secret list --repo <owner>/<repo>
```

`BACKLOG_DOMAIN` は接続先として設定に必須だが、上記の例では `issue_tracker.server.env.BACKLOG_DOMAIN` にドメインを記載するため、GitHub Secret や変数への登録は不要。
ドメインを設定ファイルに記載できない運用の場合は、別途、環境変数として供給できる構成に変更する。
登録済みかどうかの確認はシークレット名・実行結果で行い、値を表示しない。
バックログのドメイン、対象プロジェクト、サーバーの起動に必要なツールは実環境に合わせる。

## Claude Code Action の対話ワークフロー

接続を追加するのは WBS の定期同期ではなく、`@claude` の Issue コメントを処理するワークフローである。
既存のワークフロー、Action のバージョン、既存の `claude_args`、MCP の設定と権限を調べ、衝突させずに変更する。
`generate.py` が作るのは MCP 設定ファイルだけで、既存の `@claude` ワークフローへの追記は、AI が、変更の内容を利用者に示して行う（手順7）。
次は Claude Code Action v1 の形であり、実際のファイルには対象リポジトリの設定を適用する。

```yaml
- uses: anthropics/claude-code-action@v1
  env:
    BACKLOG_API_KEY: ${{ secrets.BACKLOG_API_KEY }}
  with:
    claude_args: '--mcp-config .github/wbs-issue-planning-mcp.json'
```

既存の `with`・`claude_args`・認証設定を置き換えない。
サーバー起動に必要な Node.js などとネットワークが Actions 上で利用でき、必要な読み取りツールが許可されていることを確認する。
Secrets は GitHub Actions のイベント・実行権限によって利用できない場合があるので、実際の対象イベントで確認する。
MCP に書き込みツールがあっても外部課題の変更には使わない。

参照: [Claude Code Action の MCP 設定](https://github.com/anthropics/claude-code-action/blob/main/docs/configuration.md)、[Claude Code の MCP 環境変数展開](https://code.claude.com/docs/en/mcp)。
