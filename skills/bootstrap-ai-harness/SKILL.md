---
name: bootstrap-ai-harness
description: Nuxt・Vue・VuetifyのWeb画面、サービス単位のPython API、AWS CDK、Playwrightを前提に、新規WebアプリのAI駆動開発ハーネスを構築し、既存プロジェクトのハーネスを更新する。利用者が記入した入力シート（Excel）を読み、規約・AI向け指示・設計資料の配置をテンプレートから整え、画面規約・設計書用のスキルを導入する。既存プロジェクトでは導入済みの版と最新版の差分を調べ、合意した変更を反映する。入力シートの項目の意味を聞かれたとき、資料から入力シートの下書きを作るとき、入力シートの記入漏れを確かめるときにも使用する。アプリやインフラの新規実装コードの生成には使用しない。Keywords：AI coding harness, project setup, harness update, AGENTS.md, CLAUDE.md, coding standards.
license: MIT
---
# WebアプリのAI開発ハーネス構築

ハーネスに詳しくない利用者でも、同じ技術スタックのWebアプリでAI駆動開発を始められるよう、規約・AI向け指示・設計資料の配置と作成手順を整える。
利用者は入力シート（Excel）に記入し、AIは入力シートを読んで構築する。
新規構築ではアプリコード、CDKコード、デプロイは作成しない。
既存プロジェクトの更新では、合意したハーネスの変更に伴う既存の実装・テスト・設定の修正も扱う。
既存プロジェクトの更新には、[更新・取り込み要領](references/update-existing-project.md)を使う。
新規構築では、運用に必要な自動化（PRのAIレビュー、Issueの自動ラベル付け）のひな形を配置し、対話型Claude Codeの導入時はExcel参照環境を設定する。
これは任意の機能であり、入力シートで「する」と記入されたときだけ行う。
新規Webアプリをリポジトリのルートとし、資料とAI指示がその中で完結するようにする。

## 適用方針

- 新規構築時の入力の正本は入力シートである。
  プロジェクト固有の事項は入力シートから読み、利用者に質問しない。
  入力シートに無い事項で、判断が要るものだけを確認する。
- 既存プロジェクトの更新時は、入力シート、現行の規約・設定、過去の合意内容を確認する。
  最新の既定値を取り込むことで既存の方針が変わる場合は、反映範囲の合意時に確認する。
- テンプレートの共通規約・章立て・具体例は引き継ぎ、入力シートの値と既定値に合わせて、プロジェクト固有の部分だけを調整する。
- 入力シートで「未定」「不明」とされた項目は、推測で埋めず、[記入要領](references/intake-guide.md)の扱いに従い、未決定事項として報告する。
- 外部スキルは同梱せず、導入先の`SKILL.md`に従って使う。
  このスキルでは用途・実行時期・渡す前提・成果物の配置を定め、外部スキルの内部手順は重複して定義しない。

## 使い方の判定

利用者の依頼から、次のどれかを判定し、該当する手順に従う。

| 使い方 | 依頼の例 | 手順 |
| --- | --- | --- |
| 項目の意味を聞く | 「この項目には何を書けばよいか」 | [項目の意味を答える](#項目の意味を答える) |
| 資料から下書きを作る | 「要件定義書から入力シートを埋めて」 | [下書きを作る](#下書きを作る) |
| 記入漏れを確かめる | 「入力シートの記入漏れを確かめて」 | [記入漏れを確かめる](#記入漏れを確かめる) |
| 環境を作る | 「入力シートの内容で環境を作って」 | [環境を作る](#環境を作る) |
| 既存の環境を更新する | 「公開スキルの最新版を取り込んで」「既存のハーネスを更新して」 | [既存の環境を更新する](#既存の環境を更新する) |

既存の環境を更新する場合は、更新・取り込み要領に従って既存の入力シートや合意済みの規約を確認する。
それ以外の使い方で入力シートのパスが分からないときは、利用者に尋ねる。
既存の環境の更新以外で入力シートがまだ無いときは、ひな形（`assets/project-intake/プロジェクト入力シート.xlsx`）を、利用者が指定する場所にコピーして渡す。

## 項目の意味を答える

1. [記入要領](references/intake-guide.md)で、聞かれた項目の説明、補足、選択肢、既定値、反映先を読む。
2. 項目の意味と、答えによって何が変わるかを答える。
   利用者のプロジェクトの事情が分かれば、どれを選ぶかの考え方を示す。
   値を決めるのは利用者であり、AIは入力シートに書き込まない。

## 下書きを作る

1. `read_intake.py` で入力シートを読み、インプット資料シートの行（`lists.inputs`）を取る。
2. インプット資料を読む。
   「見てほしいシート・ページ」が書かれていれば、そこを先に読む。
   ファイルサーバーの資料が読めないときは、読めなかった資料を報告する。
3. 資料に根拠がある値だけを、下書きの値のJSONにする（形は`write_intake.py`の説明に従う）。
   根拠の無い値を推測で書かない。
   既定値でよい任意の項目と、記入済みの項目は、書かない。
4. `write_intake.py`で、入力シートのコピーに下書きを書く。
   出力先は利用者に確かめる。
   指定が無ければ、元の入力シートと同じフォルダに、名前の末尾に「_下書き」を付けて作る。
   元の入力シートは変更しない。
5. 次を報告する。
   - 下書きの出力先。
   - 書いた項目と、その根拠（資料名とシート・ページ）。
   - 資料から決められなかった必須の項目と、誰に何を確かめればよいか。

## 記入漏れを確かめる

1. `read_intake.py --missing`で、空欄の必須の項目と、条件に当てはまる条件付き必須の項目を取る。
2. `read_intake.py`の出力で、項目どうしの食い違いを確かめる。
   例：業務の塊（サービス）とサービス略称の数が合わない、GitHub Actionsを入れないのに使う機能が書かれている、画面とメニューのメニューが業務の塊と対応しない。
3. 結果だけを報告する。
   入力シートは変更しない。

## 環境を作る

1. 対象場所、既存の指示とファイルを確認する。
   元プロジェクトや作業中のリポジトリを対象と誤認しない。
2. 入力シートを読む。
   1. `read_intake.py --missing`を実行する。
      空欄が1件でもあれば、環境は作らず、空欄の一覧（シート、項目、理由）を利用者に返して止める。
      利用者が入力シートに記入してから、やり直す。
   2. 空欄が無ければ、`read_intake.py`の出力（項目ごとの値と状態、一覧シートの行）を、以降の手順の入力にする。
      以降、入力シートにある項目を質問しない。
   3. [反映の記録](assets/project-intake.md)を、対象プロジェクトの`.agents/state/bootstrap-ai-harness/project-intake.md`にコピーし、入力シートのパスを書く。
3. [適用手順](references/design.md)、[必須スキルの導入](references/skills.md)、[固有情報の反映](references/customization.md)、[記入要領](references/intake-guide.md)を読み、`assets/project-template/`の内容を対象へ適合させる。
   項目ごとの反映先は、記入要領の「反映先」に従う。
   未決定事項や未実装のものを確定済みの事実にしない。
   対象に既存ファイルがある場合は上書きせず、内容を確認して統合する。
   入力シートの「AWSを使うか」（`infra.use_aws`）が「使う」（空欄を含む）なら、[インフラ設計の適用](references/infra-design.md)に従い、APIの公開方式に対応するAWSインフラ設計書を配置し、規約とデプロイ手順をそろえる。
   「使わない」なら、AWS関連の資料を配置せず、[AWSを使わない場合](references/design.md#awsを使わない場合)に従う。
   テンプレートの条件ブロックは、[条件ブロックと置換](references/design.md#条件ブロックと置換)に従って出し分ける。
   改版履歴の担当者は、入力シートの「レビュー・コミットする人」を使い、`fill_placeholders.py`と、各スクリプトの`--author`に渡す。日付は、スクリプトが今日の日付を入れる。
   反映した項目と反映先、未決定の項目を、反映の記録に書く。
4. [必須スキルの導入](references/skills.md)に従い、設計書・図、汎用版、外部のスキルを導入する。
   公開スキルのリポジトリは、入力シートの「公開スキルのリポジトリ」を使う。
   初期構築時に画面規約を生成し、設計書は仕様・対象が決まった時点で対応スキルを使って作成する。
   サービスの資料は`assets/service-template/`を`backend/<サービス名>/docs/`へ、`assets/service-root-template/`の`AGENTS.md`・`CLAUDE.md`を`backend/<サービス名>/`へ、入力シートの業務の塊（サービス）ごとに適用する。
   Pythonを採用するサービスには、`assets/service-root-template/tests/`直下の単体テストのレポート生成部品と、単体・APIテストのレポート索引生成部品を適用する。Node.jsを採用するサービスには、Node.js向けのAPI実装方針・テスト規約に従って資料を整える。
   APIを提供するサービスには、同じひな形の`playwright.config.ts`、`playwright.evidence.config.ts`、`tests/api/support/`を適用する。依存関係、認証、DB接続は[適用手順](references/design.md)に合わせて整える。
   [GitHub Actionsの設定](references/github-actions/setup.md)と[おすすめの設定](references/recommended-settings/setup.md)は、入力シートの「ハーネスの設定」シートの値に従う。
   対話型Claude Code（`@claude`）を選んだ場合は、[Excel参照環境](references/github-actions/setup.md#interactive-excel)もワークフローに反映する。
   値は`.agents/config/bootstrap-ai-harness/settings.md`に保存する。
5. 出力の未置換箇所、相対リンク、規約とAI指示の整合、元プロジェクト固有の値、実在しない実装への参照を確認する。
   未置換箇所と壊れたリンクは、`check_placeholders.py`と`check_links.py`で調べ、0件にする。
   画面規約生成スキルが要求する検証を実施し、未決定事項や不足する依存関係を明示する。
   構築結果、反映した値、未決定事項、利用者の確認待ち（画面規約のモックなど）、検証の実施範囲を報告する。

### 画面共通部品の見本（任意）

入力シートの「画面共通部品の見本」に応じて、[任意スキルの導入](references/skills.md#画面共通部品の作成支援任意)を確認する。
「参考のみ」では `build-nuxt-ui-components` を案内する。
「全部」「指定した部品のみ」では、同スキルに対象と作業先を渡す。
「不要」では案内・導入を省く。

### 試験証跡や一時出力の整理（任意）

導入を希望する場合は`assets/optional/cleanup/scripts/cleanup.py`をGitルートの`scripts/`に配置する。  
`TEST_PROJECTS`を実際の試験プロジェクトの相対パスに合わせ、出力先とGitの除外設定を照合する。  
対象を増やすためにGitの除外範囲を広げない。  
`assets/optional/cleanup/README.md`の説明をルートのREADMEに統合する。  
導入確認は一覧表示だけで行い、実プロジェクトのデータは削除しない。

## 既存の環境を更新する

1. [更新・取り込み要領](references/update-existing-project.md)を読み、導入済みスキルの版・既存設定・構築時のテンプレートを確認する。
2. 対象スキルの更新後、テンプレートの変更と既存プロジェクトの差分を照合し、反映案を整理する。
3. 利用者と合意した範囲を反映し、関連する参照先と設定の整合、テスト結果を確認する。
4. 対応結果と見送った変更を、対象プロジェクトのGitHub Issueに記録する。

## 入力シートのスクリプト

スクリプトはスキルのディレクトリの`scripts/project-intake/`にある。
`openpyxl`が要る。

| スクリプト | 使い方 |
| --- | --- |
| `read_intake.py <入力シート>` | 項目ごとの値・既定値を当てた値・状態と、一覧シートの行をJSONで出す。`--missing`で空欄の必須の項目だけを出す（あれば終了コード1）。`--sheet`、`--id`で絞る。入力シートは変更しない |
| `write_intake.py <元の入力シート> <出力先> --values <JSON>` | 入力シートのコピーを作り、記入欄に下書きの値を書く。記入済みの欄は上書きしない |
| `build_intake.py` | `assets/project-intake/items.toml`から、入力シートのひな形と記入要領を作り直す。項目を変えたときに使う |
| `make_service_figure.py` | アプリ構成シートの図を描き直す。Pillowと日本語のフォントが要る |

入力シートの項目を変えるときは、`items.toml`を直し、`build_intake.py`を実行する。
入力シートのひな形と記入要領を、手で直さない。

## 対象プロジェクトのスクリプト

スクリプトはスキルのディレクトリの`scripts/project-template/`にある。
標準ライブラリだけで動く。どれも、対象プロジェクトのルートを引数に取る。

| スクリプト | 使い方 |
| --- | --- |
| `fill_placeholders.py <対象> --author "<会社の略称><氏名>"` | `{{作成日}}`、`<YYYY/MM/DD>`、`<会社の略称><氏名>`と、`--set "表記=値"`を置き換える。既定は確認だけで、`--apply`で書き換える |
| `check_placeholders.py <対象>` | `{{...}}`、記入用の日付・担当者の表記、条件ブロックの目印の消し忘れを探す（あれば終了コード1） |
| `check_links.py <対象>` | Markdownの相対リンクが、実在するファイルを指すか確かめる（壊れていれば終了コード1） |

## 同梱する資料とテンプレート

| ファイル・ディレクトリ | 内容と使う場面 |
| --- | --- |
| [references/intake-guide.md](references/intake-guide.md) | 入力シートの記入要領。項目ごとの意味、選択肢、既定値、未定・不明のときの扱い、反映先。どの使い方でも読む。`items.toml`から作る |
| [references/design.md](references/design.md) | 対象アプリの構成、テンプレートの配置・適用手順、元資料から引き継ぐ範囲。テンプレートを適用するときに読む。 |
| [references/update-existing-project.md](references/update-existing-project.md) | 既存プロジェクトの公開スキル・ハーネスの更新、差分の調査、反映範囲の合意、検証・記録の手順。 |
| [references/customization.md](references/customization.md) | 入力シートの値の反映方法と、標準案と異なる値の場合の調整。入力シートの値を資料に反映するときに読む。 |
| [references/infra-design.md](references/infra-design.md) と `assets/infra-design/` | APIの公開方式に対応するAWSインフラ設計書と適用手順。 |
| [references/skills.md](references/skills.md) | 導入するスキル（設計書・図、汎用版、外部）の用途、導入コマンド、`.gitignore`の扱い、画面規約と設計書の作成手順。スキルの導入や成果物の作成時に読む。 |
| [references/github/setup.md](references/github/setup.md) | GitHubの組織を用意する手順（組織の作成、メンバーの権限、2要素認証）。利用者が、GitHubの設定方法を聞いたときに案内する。GitHubへの操作は、利用者が行う |
| [references/github-actions/setup.md](references/github-actions/setup.md) | GitHub Actions（PRのAIレビュー、Issueの自動ラベル付け、デプロイ前のテスト、対話型Claude CodeとExcel参照環境）を設定する任意の手順。新規構築と既存ハーネスの更新時に、採用した機能に従って読む。 |
| [references/recommended-settings/setup.md](references/recommended-settings/setup.md) | Claude Codeのおすすめの設定（承認なしの許可・確認・禁止、保存時の整形のフック）を反映する任意の手順と、設定の保存方法。環境を作るときに読む。 |
| `assets/project-intake/` | 入力シートのひな形（`プロジェクト入力シート.xlsx`）、項目の正本（`items.toml`）、アプリ構成シートの図。ひな形は、利用者に渡して記入してもらう |
| [assets/project-intake.md](assets/project-intake.md) | 入力シートの値をどこに反映したかと、未決定の項目を記録する作業用のひな形。対象プロジェクトにコピーして使用する。 |
| `assets/project-template/` | Webアプリ全体のAI向け指示、Issueテンプレート、共通規約・仕様・用語集、フロントエンド規約と手順書、AI駆動開発の運用（役割、処理フロー、図）のひな形。対象プロジェクトのルートへ適用する。 |
| `scripts/project-intake/` | 入力シートを読む・下書きを書く・ひな形を作るスクリプト。使い方は「入力シートのスクリプト」に書いた。 |
| `scripts/project-template/` | 日付・担当者の置き換えと、未置換・壊れたリンクの検査。使い方は「対象プロジェクトのスクリプト」に書いた。 |
| `scripts/recommended-settings/` | おすすめの設定を対象へ反映する`apply_recommended_settings.py`。既定は確認だけで、`--apply`で実行する。既存の`settings.json`は、上書きせず、足りないものだけを足す。 |
| `scripts/github-actions/` | GitHub Actionsのひな形を対象へ写す`install_github_actions.py`と、足りないラベルを作る`create_missing_labels.py`。どちらも、既定は確認だけで、`--apply`で実行する。 |
| `assets/optional/mcp/` | `.mcp.json`のひな形（Playwright、draw.io、Context7のMCP）。使うときだけ対象のルートへ写す。 |
| `assets/optional/recommended-settings/` | 設定の保存先のひな形、許可の規則、整形のフック（Prettier、Black）とその設定、規約に追記する整形の決まりのひな形。`project-template/`とは別に置き、設定を選んだときだけ対象へ写す。 |
| `assets/optional/github-actions/` | GitHub Actionsのワークフロー、ラベル付けのコマンドとスクリプトのひな形。`project-template/`とは別に置き、設定を選んだときだけ対象へ写す。 |
| `assets/service-root-template/` | サービスの直下に置く`AGENTS.md`、`CLAUDE.md`、Pythonの単体テストのレポート生成部品（`tests/unit_report.py`、`spec_report.py`、`report.css`、`conftest.py`）、APIテストの設定と共通部品（`playwright*.config.ts`、`tests/api/support/`）。`backend/<サービス名>/`へ適用する。 |
| `assets/service-template/` | サービス単位の資料案内、アーキテクチャ、リソース一覧と手順書のひな形。`backend/<サービス名>/docs/`へ適用する。 |
