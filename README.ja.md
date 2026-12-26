# 生成AIで社内業務アプリを作るためのスキル集

[English](README.md)

生成AIを使って社内業務アプリを開発するための、AIエージェント向けスキルを公開しています。
Claude CodeやCodexから、新規Webアプリの開発環境づくり、画面・APIの設計、データフローの整理、変更内容の検証に利用できます。

新規Webアプリでは [bootstrap-ai-harness](skills/bootstrap-ai-harness/SKILL.md) から始められます。
既存のプロジェクトには、作業に合うスキルを個別に導入できます。
各スキルの利用条件と手順は、リンク先の `SKILL.md` を参照してください。

## 収録スキル

| スキル | 概要 |
| --- | --- |
| [a5er-editor](skills/a5er-editor/SKILL.md) | A5:SQL Mk-2のER図ファイル（`.a5er`）を解析・編集・新規生成する。テーブル・カラム、PK/FK、インデックス、論理名、リレーションなどを、仕様に沿って安全に更新する。 |
| [ai-development-assessment](skills/ai-development-assessment/SKILL.md) | プロジェクトのAI駆動開発の実践状況を「AI駆動開発 実践力カタログ」評価基準に基づいて確認・採点し、Excelへ出力する。 |
| [bootstrap-ai-harness](skills/bootstrap-ai-harness/SKILL.md) | Nuxt・Vue・Vuetify、Python API、AWS CDK、Playwrightを前提とする新規Webアプリ向けに、AI開発用の資料・指示・スキルの配置と運用を整える。 |
| [create-github-issue](skills/create-github-issue/SKILL.md) | GitHub Issue を、リポジトリの Issue テンプレートから作り、作業用のブランチを用意する。作成後の進捗コメントや引き継ぎも扱う。 |
| [define-development-concept](skills/define-development-concept/SKILL.md) | 要件定義に先立ち、開発構想の概要・スコープ・To-Be・検討事項を整理し、関係者の認識を合わせる。 |
| [dev-document-writing](skills/dev-document-writing/SKILL.md) | ドキュメントの種別（規約・仕様書・設計書・手順書・案内・タスク・課題管理・ソースコード・AI向け指示）ごとに、何を書き、何を書かないかを定める。README.md と AGENTS.md の書き方も扱う。 |
| [data-flow-volume](skills/data-flow-volume/SKILL.md) | 設計資料を基にデータの流れとテーブル別の想定件数、更新頻度、保持期間などを整理し、Excelにまとめる。 |
| [design-doc-revision](skills/design-doc-revision/SKILL.md) | 共有の場所の設計書を課題に合わせて直し、変更箇所一覧・確認資料を作り、レビューを経て正本へ反映するまでの手順を行う。 |
| [feature-er-diagram-drawio](skills/feature-er-diagram-drawio/SKILL.md) | 処理フロー図の1まとまりが使うテーブルだけを載せた、機能別のER図（draw.io）を作成・更新・検査する。 |
| [genai-knowledge-comic](skills/genai-knowledge-comic/SKILL.md) | 生成AIの活用・導入・不活用リスクなどを説明する、複数ページのナレッジコミックを作成する。コミックの生成には別途 `baoyu-comic` スキルを使用する。 |
| [generate-screen-design-rules](skills/generate-screen-design-rules/SKILL.md) | プロジェクト向けの画面設計ルールを作成・更新し、デザイン原則や参照資料を基に画面の共通ルールを整理する。 |
| [build-nuxt-ui-components](skills/build-nuxt-ui-components/SKILL.md) | Nuxt・Vue・Vuetifyの画面共通部品の設計・実装・テストを支援し、見本と設計書を部品単位で取り出す。 |
| [nablarch-basic-design-excel](skills/nablarch-basic-design-excel/SKILL.md) | Nablarch開発標準のバックエンド基本設計書と単体テスト仕様書のExcelを作成・更新する。 |
| [nablarch-frontend-design-excel](skills/nablarch-frontend-design-excel/SKILL.md) | Nablarch開発標準の画面設計書や単体テスト仕様書のExcelを、SPA向けに読み替えて作成・更新する。 |
| [pre-push-check](skills/pre-push-check/SKILL.md) | プッシュする前に、変更した領域ごとに規約に沿ったテスト・AIレビュー・規約チェックを行い、結果と未実施の範囲を報告する。 |
| [process-flow-diagram](skills/process-flow-diagram/SKILL.md) | 画面・バックエンド処理・テーブルやファイルの関係を示す処理フロー図を、draw.io形式で作成・更新・確認する。 |
| [prompt-8-plus-1](skills/prompt-8-plus-1/SKILL.md) | 8+1の公式を用いて、再利用可能なプロンプトを設計・改善・レビューする。 |

## skills CLI でのインストール

Node.js と npm が利用できる環境で、インストール先のプロジェクトから実行します。
エージェントやスキルは対話形式で選択できます。

```bash
npx skills add wss-m-nagata/public-skills

# スキルを指定する例
npx skills add wss-m-nagata/public-skills --skill prompt-8-plus-1

# Claude Code または Codex のプロジェクトにインストールする例
npx skills add wss-m-nagata/public-skills --skill prompt-8-plus-1 --agent claude-code
npx skills add wss-m-nagata/public-skills --skill prompt-8-plus-1 --agent codex
```

GitHub 上の公開済み内容がインストールされます。
各スキルの実行環境や外部依存は、インストール後に `SKILL.md` を確認してください。

## gh-skill でのインストール方法

`gh` の [`gh-skill`](https://github.com/github/gh-skill) 拡張を使って、`gh skill install` でインストールします。

```
# 対話式でスキルを選択してインストール
gh skill install wss-m-nagata/public-skills

# スキルを指定してインストール（例: ai-development-assessment）
gh skill install wss-m-nagata/public-skills ai-development-assessment

# バージョンを指定してインストール
gh skill install wss-m-nagata/public-skills ai-development-assessment --pin v1.0.0

# すべてのスキルをまとめてインストール
gh skill install wss-m-nagata/public-skills --all
```

`--agent` でインストール先のエージェント（例: `claude-code`）、`--scope` でインストール範囲（`project` または `user`）を指定できます。

```
gh skill install wss-m-nagata/public-skills ai-development-assessment --agent claude-code --scope project
```

## スキルの更新方法

`gh skill update` でインストール済みのスキルを更新できます。

```bash
# 更新可能なスキルを確認（更新はしない）
gh skill update --dry-run

# 対話式で更新するスキルを確認して更新
gh skill update

# スキルを指定して更新（例: ai-development-assessment）
gh skill update ai-development-assessment

# インストール済みのすべてのスキルを更新（確認なし）
gh skill update --all
```

※ `--pin` でバージョンを固定したスキルは通常の更新対象から除外されます。


## 構成

```
skills/<スキル名>/
├── SKILL.md      # スキル定義（name / description / 手順）
├── scripts/      # 補助スクリプト
├── references/   # 評価基準などの参照データ
└── assets/       # テンプレート等の静的ファイル
```

Claude Code のフック（整形・通知・利用状況の記録）は [hooks/](hooks/README.ja.md) にあります。
skills CLI ではインストールできないため、プロジェクトに手でコピーしてください。

## 公開方法

```
gh skill publish
```

## ライセンス

このリポジトリのスキルは、MIT ライセンスで公開しています（リポジトリ直下の `LICENSE`）。
スキルを1つだけインストールしても、ライセンスが付くように、各スキルのディレクトリにも `LICENSE` を置いています。

一部のスキルには、第三者の資料（IBM Carbon Design System、デジタル庁デザインシステム、Nablarch開発標準のテンプレートなど）が含まれています。
それらは、提供元のライセンスに従います。
該当するスキルの `THIRD_PARTY_NOTICES.md` を参照してください。
