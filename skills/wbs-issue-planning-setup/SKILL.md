---
name: wbs-issue-planning-setup
description: WBS（Excel や Google スプレッドシートのガントチャート）から GitHub Issues・Projects へ作業を展開し、担当者との対話で作業計画を具体化する仕組みを、対象リポジトリに合わせてセットアップする。WBS の構成を読み取り、対象・担当者・Issue の階層・Project の分け方を AI が提案し、承認後に設定・紐づけ表・同期プログラム・GitHub Actions・運用スキルを生成する。「WBS から Issue を起票する仕組みを作りたい」「WBS と Issue を紐づけたい」「WBS の予定を GitHub Projects に反映したい」「WBS 同期のセットアップ」「この WBS で Issue 展開を試したい」「WBS の担当者を Issue に割り当てたい」等のときは、明示的に頼まれなくても必ずこのスキルを使うこと。WBS そのものを作る・作り替える依頼や、1件の Issue を手で作るだけの依頼には使わない。
license: MIT
---

# wbs-issue-planning-setup

WBS を計画の正、GitHub Issues を作業管理の正として、WBS の作業を Issue に展開する仕組みを整える。
このスキルは、セットアップ（調査・提案・生成）を行う。
展開した後の定期の同期（WBS の変更の反映）と、担当者との対話（作業計画の具体化）は、このスキルが生成するプログラム・Actions・運用スキルが行う。

## 基本原則

- **提案ベースで進める。** 利用者に質問を重ねず、WBS とリポジトリを調べて全体の提案を作り、利用者は承認か修正をする。
  利用者の時間は、質問に答えることより、提案を確かめることに使ってもらうほうが短く済む。
- **質問は、推論できず確度が低いものだけ。** 聞くときは1回にまとめ、選択肢と推奨案を付ける。
- **推論には根拠と確度を付ける。** 例：担当の値「開発 山田」→ `yamada-gh`（表示名の一致、確度：高）。
- **判断を任された場合は推論して進める。** 優先区分などが空欄でも一律に対象外にせず、根拠を示して設定に反映する。特定の案件の振り分けをスキル本体に固定しない。
- **対象範囲はルールで決めて示す。** ルールに沿わない行は AI が対象外にし、理由と件数を示す。利用者は戻したいものだけ指示する。
- **WBS の不備は質問にしない。** 推奨様式（`references/wbs_recommended_format.md`）との差分を、指摘一覧として示す。WBS を直すかは利用者が決める。
- **件数はプログラムで数える。** 提案書の件数は `wbs_analyze.py` の概要から取る。手で数えた件数は間違いやすい。
- **WBS は書き換えない。** WBS は計画の正で、変更は人が行う。

## 外向きの操作の決まり

次の操作は、内容を示して利用者の承認を得てから行う。

- Project・Issue・コメント・ラベルの作成、Issue の編集
- 対象リポジトリへのファイルの配置（`generate.py`）
- コミット・プッシュ（利用者がはっきり指示したときだけ）

同期は、最初は必ず `--dry-run` で、書き込まずに予定を見せる。
ログインやトークンの登録は、利用者が自分で行う。
パスワード・トークン・認証コードを、聞いたり入力したりしない。

## 置き場（既定。設定の `paths` で変えられる）

使う人と環境で、置き場を分ける。
設定と紐づけ表は、手元とGitHub の両方で、主にプログラムが使うので、プログラムと同じ `scripts/` に置く。

| もの | 既定の置き場 | Git |
| --- | --- | --- |
| 実行プログラム・設定（`config.json`） | `scripts/wbs-issue-planning/` | 既定のブランチへ PR で入れる |
| 紐づけ表・スナップショット | 専用のブランチ `wbs-issue-planning-state` の `scripts/wbs-issue-planning/data/` | 同期と対話が更新してコミットする |
| 同期の Actions | `.github/workflows/wbs-issue-sync.yml` | 既定のブランチへ PR で入れる |
| 運用スキル | `.claude/skills/wbs-issue-planning/` | 既定のブランチへ PR で入れる |
| 提案書・指摘一覧・概要・調査結果 | `.agents/state/wbs-issue-planning/` | コミットしない（`.gitignore` に足す） |

- 紐づけ表を専用のブランチに分けるのは、同期のたびの自動のコミットを、開発の履歴に混ぜないためである。
- 定期実行は、既定のブランチにあるワークフローだけが動く。ワークフロー・プログラム・設定は、既定のブランチに入れる。

以下、`<skill>` はこのスキルのフォルダ、`<config>` は設定ファイル、`<work>` は作業途中のものの置き場、`<data>` は紐づけ表の置き場（手元では、専用のブランチを取り出したフォルダ）を表す。
`<skill>/assets/runtime/` のプログラムは openpyxl を使う。
入っていなければ `uv run --project <skill>/assets/runtime python ...` で実行する。
セットアップの間は、設定を `<work>/config.json` に下書きし、手順7で `scripts/wbs-issue-planning/config.json` に置く。

## 手順

### 1. 前提の確認

利用者に聞くのは、次の前提だけ。既に分かっている項目は聞かない。

1. 対象リポジトリ（owner/name）と、Project の所有者
2. WBS の所在（ファイルまたは URL、シート名）
3. WBS の Excel の用意の仕方（既存の取得コマンド、または手でダウンロード）
4. Backlog を使っているか。利用している場合は対象のプロジェクトと Backlog MCP の接続方法

Backlog などの外部課題管理を使わない場合、`issue_tracker` は設定しない。
MCP 設定の生成、認証情報の登録、対話ワークフローの接続変更、外部課題の参照は行わず、WBS と GitHub だけで以降の手順を進める。

続けて、前提を調べて、結果を示す（書き込みはしない）。

```bash
python <skill>/scripts/survey_repo.py --repo <owner/name> --project-owner <owner> --repo-root . --out <work>/survey.json
```

`gh` が無い、ログインしていない、スコープ（`repo`・`project`・`read:org`）が足りない場合は、`references/prerequisites.md` に沿って、利用者に操作を案内する。

### 2. WBS の取得と構成把握

WBS の Excel を用意し、先頭の行と結合セルを見て、見出しの文字を決める。

```bash
python <skill>/assets/runtime/wbs_analyze.py --xlsx <wbs.xlsx> --sheet <シート名> --dump-head 15
```

見出しの文字（階層、ID、備考、担当、ステータス、開始・終了など）を、設定の `wbs.labels` に書く（`references/config_schema.md`）。
階層の見出しが複数列の結合セルなら、その全列が階層になる。
「■ 設計」のように、項目の列に区切りの行がある WBS は、目印（例：`■`）を `wbs.labels.section_prefix` に書くと、区切りを最上位の階層として読む。
設定の下書きを `<work>/config.json` に作り、構成を確かめる（`paths` も、このときに書く）。

```bash
python <skill>/assets/runtime/wbs_analyze.py --config <work>/config.json --out <work>
```

概要（`<work>/summary.txt`）の見出し行・列・データ範囲を、1枚の表にまとめて示す。
必須の見出しが見つからないときは、推測で進めない。
見つからない見出しと、先頭の行の内容を示して、どの列がそれに当たるかを聞く。

### 3. リポジトリの調査

手順1の `survey.json` から、次を読み取る。

- 共同作業者（担当者の候補）と、書き込み権限
- 既存の Project と項目、ラベル、Issue テンプレート
- 既存の親子関係（どんな単位で Issue を切っているか）
- Issue の作成・コメントで起動するワークフロー（起票のたびに動くものがあれば、提案書で知らせる）
- Backlog を使っている場合は、手元の Backlog MCP と対象プロジェクトを調べる。利用できない場合は理由と必要な設定を示し、未接続のまま成功扱いにしない。

### 4. 提案書の作成

分布を見て、設定の残りを AI が決める。

```bash
python <skill>/assets/runtime/wbs_analyze.py --config <work>/config.json --profile --profile-depth 2
```

| 決めること | 決め方 |
| --- | --- |
| 対象外 | 完了・対応なし、既存の Issue 番号がある行はルールで外す。設計・実装を伴わない作業（資料作成、レビュー、試験、運用など）は階層名から判断して外す。 |
| 担当者 | 担当の値の姓・表示名と、共同作業者のユーザー名・表示名を照らし合わせる。会社名・チーム名だけの値は、未アサインとして提案する。 |
| Issue の階層 | Project ごとに設計課題・仕様課題の親。作業は機能の親の子。WBS の1行が子 Issue 1件。 |
| Project の分け方 | 備考や専用の列の区分（優先、フェーズなど）から。区分の無い行は、同名・同機能の他の行との対応から推論し、確度を付ける。 |
| 機能のまとまり | 既存の親子関係と、区分・階層から。 |

設定を更新したら、手順2のコマンドで解析し直し、`references/proposal_template.md` の様式で `<work>/proposal.md` を書く。
既存の Issue と WBS 行の対応は、タイトルの一致などで候補を出し、確度を付ける。
Backlog 利用時は、WBS の項目・備考にある対象プロジェクトの課題キーを、起票時にリンクとして載せることを提案する。課題の本文は起票時に取得しない。
確度が低いものは確定せず、提案書の「確認してほしいこと」に入れる。

### 5. 提案書の確認

提案書を示し、確度が低いものだけを、選択肢と推奨案を付けて、1回にまとめて聞く。
修正があれば、設定を直して解析し直し、提案書を更新して、もう一度示す。
承認されるまで、次に進まない。

### 6. WBS の指摘一覧

`<work>/findings.csv` と概要のシート全体の指摘を、推奨様式との差分として、件数つきで示す。
例：項目 ID が無い、キーの重複、日付の欠け、担当が会社名のみ、区分の無い行、ステータスの空欄。
WBS を直すか、そのまま進めるかは、利用者が決める。
直した場合は、WBS を取り直して、手順2から解析し直す。

### 7. 生成

配置の予定を示してから、実行プログラム・Actions・運用スキルを配置し、設定を `scripts/wbs-issue-planning/config.json` に置く。

WBS の行から生成した Issue を一覧で識別できるよう、対象リポジトリに `wbs-issue` ラベルを用意する。
既存の同名ラベルは変更せずに使う。
まず dry-run で確認し、セットアップの承認後に作成する。
親 Issue や確認用 Issue、対話で追加した子 Issue には、このラベルを付けない。
同期の対象判定にはラベルではなく紐づけ表を使う。

```bash
python <skill>/scripts/setup_label.py --repo <owner/name> --dry-run
python <skill>/scripts/setup_label.py --repo <owner/name>
```

```bash
python <skill>/scripts/generate.py --config <work>/config.json --dry-run
python <skill>/scripts/generate.py --config <work>/config.json
```

既存のファイルと内容が違うものは、上書きされない。
上書きしてよいか利用者に確かめてから、`--force` を付ける。

作業途中の置き場（`<work>`）を `.gitignore` に足すことを、利用者に提案する。

Backlog を使う場合、`references/external_issue_tracker.md` に従って、手元と GitHub Actions の対話ワークフローの両方から MCP で参照できるよう設定する。
承認された `issue_tracker` 設定から生成した MCP 設定ファイルを対話ワークフローに渡す。
Backlog の API キーは利用者に GitHub Secrets へ登録してもらい、値を聞いたり、設定ファイルやログに出したりしない。

初期の紐づけ表（起票の予定。Issue 番号は空）は、専用のブランチを取り出したフォルダに作る。
専用のブランチがまだ無ければ、空のブランチとして作る（作成とプッシュは、利用者の承認を得てから）。

```bash
git worktree add --detach .wbs-issue-data
git -C .wbs-issue-data checkout --orphan wbs-issue-planning-state
git -C .wbs-issue-data rm -rf --quiet .
python <skill>/assets/runtime/link_table.py plan --config <config> --data-dir .wbs-issue-data/<data_dir>
```

### 8. 保存

生成したファイルの一覧を示し、コミットするかを利用者に任せる。
プログラム・設定・Actions・運用スキルは、通常の作業ブランチから PR で既定のブランチへ入れる。
紐づけ表は、専用のブランチにコミットする。
コミット・プッシュは、利用者がはっきり指示したときだけ行う。

### 9. 接続・動作確認

1. 手元で、反映の予定を確かめる。

   ```bash
   uv run --project <runtime_dir> python <runtime_dir>/sync.py --config <config> --data-dir .wbs-issue-data/<data_dir> --dry-run
   ```

2. 利用者の承認を得てから、手元で実際に反映する（`--dry-run` を外す）。
   1回の上限（既定20件）で止まるので、残りは、もう一度実行する。
   起票した Issue の親子・Project の日付・担当者を、利用者と確かめる。
   反映した後の紐づけ表は、専用のブランチにコミットしてプッシュする（利用者の指示を得てから）。
   Actions で運用を始めたら、手元で同期しない。手元と Actions の両方で同期すると、紐づけ表がずれて二重に起票するおそれがある。
3. Actions で動かす前に、`references/prerequisites.md` の「GitHub Actions」を利用者と確かめる（トークンのシークレット、WBS 取得の認証）。
4. Actions は、手動実行（dry-run）で接続を確かめてから、定期実行に任せる。
5. Backlog を使う場合、手元と Actions の MCP 接続・認証をそれぞれ確認する。WBS に課題キーのある起票本文にはリンクだけを載せ、起票後の `@claude` との対話で対象課題の内容を参照できることを確認する。未登録の Secret、接続・権限エラーは未接続として報告する。

試験で作った Project・Issue を消すときは、一覧を示して承認を得てから消す。
Issue の削除は取り消せない。

## 参照ファイル

| ファイル | 読むとき |
| --- | --- |
| `references/config_schema.md` | 設定を書く・直すとき（手順2・4） |
| `references/proposal_template.md` | 提案書を書くとき（手順4） |
| `references/wbs_recommended_format.md` | 指摘一覧を示すとき（手順6） |
| `references/link_table_schema.md` | 紐づけ表・スナップショットを読む・直すとき |
| `references/prerequisites.md` | 前提が足りないとき、Actions の準備のとき（手順1・9） |
| `references/external_issue_tracker.md` | 外部の課題管理システムを利用する場合の調査・セットアップ・接続確認 |

## 生成するものの役割（参考）

| もの | 役割 |
| --- | --- |
| `sync.py` | WBS の変更を反映する。新規は起票（親付け・Project 追加・日付・担当・通知）、予定変更は日付の更新、担当変更は自動設定または催促、消えた行や対象外になった行は確認用 Issue に知らせる（自動クローズはしない）。 |
| `wbs_issue.py` | 対話で合意した子 Issue の作成、本文更新、親の付け替え、統合、関連付け、申し送り、対象外、WBS との紐づけ変更を記録する。 |
| 運用スキル | `@claude` で呼ばれたときに、担当者と対話して作業計画を具体化する手順。 |
| 同期の Actions | 定期実行（既定は平日の日本時間 8:00・12:30・17:00）と手動実行。専用のブランチを取り出して同期し、紐づけ表とスナップショットを、そのブランチにコミットする。 |
