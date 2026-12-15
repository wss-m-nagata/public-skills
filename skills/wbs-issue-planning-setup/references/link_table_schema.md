# 紐づけ表と WBS スナップショットの列

どちらも UTF-8（BOM なし）・LF の CSV で、専用のブランチ（設定の `paths.data_branch`）の `paths.data_dir` に置く。
開発のブランチには置かない。
同期のたびに自動でコミットされるため、開発の履歴と分ける。

## 紐づけ表（link_table.csv）

Issue の階層を軸にした表。
1行が1つの Issue（起票前の予定を含む）に対応する。
WBS の構造に依存しないので、どのプロジェクトでも同じ列にする。

| 列 | 内容 |
| --- | --- |
| `row_id` | 行の ID。`P:<Project>:design`（設計課題の親）、`P:<Project>:spec`（仕様課題の親）、`F:<Project>:<機能>`（機能の親）、`W:<WBS キー>`（WBS の行）、`C:<Issue 番号>`（対話で追加した子）、`E:<Issue 番号>`（既存 Issue）。 |
| `kind` | 種別。`design_parent`、`spec_parent`、`feature_parent`、`side_parent`（機能の中の区分の親。構成2のとき）、`task`（作業）、`issue`（課題）、`child`（対話で追加した子）、`external`（既存 Issue）。 |
| `project` | Project 名（接頭辞つき）。 |
| `feature` | 機能名（作業と機能の親の行）。 |
| `title` | Issue のタイトル。 |
| `parent_row_id` | 親の行の `row_id`。Issue の階層は、この列で表す。 |
| `wbs_key` | WBS キー。統合先が複数持つ場合は ` || ` で区切る。 |
| `owner` | WBS の担当の値。 |
| `assignee` | Issue の担当者の GitHub アカウント。 |
| `issue_number` | Issue 番号。空なら起票前。 |
| `project_item_id` | Project の項目 ID。 |
| `steps` | 済んだ手順（`;` 区切り）。`created`、`parented`、`projected`、`dated`、`notified`。途中で止まっても、次回の実行で続きから進む。 |
| `state` | 状態の印（`;` 区切り）。`unassigned`（未アサイン）、`status_blank`（ステータス空欄）、`reminded:<アカウント>`（担当変更を催促済み）、`confirm:missing`（行の消失を確認に回し済み）、`confirm:excluded`（対象外への変化を確認に回し済み）、`plan_confirmed`（作業計画を確定済み。同名のラベルと対応）。
WBS の行から起票した Issue、対話で足した子 Issue、WBS に紐づけたすでにある Issue、親 Issue には、`wbs-issue` ラベルを付ける（他のメンバーが作った Issue と区別するため。同期が管理する対象の判断は、ラベルではなく、この表で行う）。 |
| `related` | 合わせて対応する Issue の番号（`;` 区切り）。 |
| `moved_to` | 統合先または申し送り先の Issue 番号。 |
| `side` | 区分の名前（`side_parent` の行だけ）。`row_id` は `S:<Project>:<機能>:<区分>`。 |
| `moved_keys` | 統合元が移した WBS キーの履歴（` || ` 区切り）。 |
| `next_check_date` | 計画の確認の通知を、次に出す日（`YYYY-MM-DD` 形式。空なら、すぐ出せる）。担当者の日付の返事は、`wbs_issue.py set-next-check` で記録する。 |
| `last_notified_date` | 期限切れの通知を、最後に出した日（`YYYY-MM-DD` 形式。毎営業日に 1 回にするための記録）。 |

- 継続監視の通知の記録は、`state` の次の印で表す（日付が要るものは上の 2 列）。`warned_in_progress`（状態の警告を出した）、`start_notified:<開始日>`（その開始日で、開始が近いを出した）、`end_today_notified:<終了日>`（その終了日で、本日終了予定を出した）、`followup_pending`（閉じられたあと、次の作業の案内がまだ済んでいない）。
- 課題の格上げ（設計課題から仕様課題へ）は、`parent_row_id` の書き換えだけで表す。
- Project の付け替え（`wbs_issue.py set-project`）は、`project`・`project_item_id` と、親の `row_id` の `<Project>` の部分、子の `parent_row_id` の書き換えで表す。
- WBS の行と Issue の対応は、`wbs_key` で表す。WBS のキーが変わったときは、この列を新しいキーに直す。
- `state` の `dropped`、`merged`、`handed_off`、`unlinked`、`closed` は同期時の更新を抑止する。
- 取得できない Issue は `unavailable` を付け、削除と権限不足を区別できないため確認する。操作途中の `drop_pending`・`merge_pending`・`handoff_pending` も自動更新しない。
- 統合先には元の WBS キーを移し、元の Issue の行には統合先を残す。申し送りは元のキーと申し送り先を残す。
- WBS と無関係な既存 Issue を関連先・移動先に指定したときは、`E:<Issue番号>` の行で記録する。統合時には、その Issue を統合元の Project に追加して日付を設定する。

## 決定の記録（decisions.csv）

確認用 Issue への人の回答を、紐づけのルールとして残す表。
同期は、設定（`config.json`）の条件より、この決定を優先する。
紐づけ表と同じ置き場（専用のブランチ）に置く。

| 列 | 内容 |
| --- | --- |
| `wbs_key` | 決定の対象の WBS キー。 |
| `action` | `exclude`（対象外にする）、`include`（設定の対象外の条件に当たっても対象にする）、`project`（Project を指定する）。 |
| `value` | Project の名前（`project` のとき。`include` でも指定できる）。接頭辞は付けない。 |
| `reason` | 決めた理由。 |
| `decided_at` | 決めた日（YYYY-MM-DD 形式）。 |

すでにある Issue を、WBS の行に紐づける回答は、決定の記録ではなく、紐づけ表に直接記録する（`wbs_issue.py link`）。

## 確認の記録（confirm_log.csv）

確認用 Issue に投稿した確認を残す表。
同じ確認を、同期のたびに投稿しないために使う（キーの重複、Project 未確定、名称変更の可能性など）。
確認待ちの行が解決した（決定が入った、WBS が直った）ときは、その記録を消す。

| 列 | 内容 |
| --- | --- |
| `token` | 確認の識別子（例：`held:<WBS キー>:duplicate`、`rename:<WBS キー>`）。 |
| `text` | 投稿した文面。 |
| `reported_at` | 投稿した日（YYYY-MM-DD 形式）。 |

## WBS スナップショット（wbs_snapshot.csv）

前回の同期で読んだ WBS の値。
差分の検出に使う。
WBS の構造が変わったら、作り直してよい。

| 列 | 内容 |
| --- | --- |
| `wbs_key` | WBS キー。 |
| `row_no` | シート上の行番号（参考）。 |
| `levels` | 項目より上の階層の値（`｜` 区切り）。 |
| `item` | 項目。 |
| `remark` | 備考。 |
| `owner` | 担当の値。 |
| `status` | ステータス（WBS のまま）。 |
| `status_effective` | ステータスの扱い（空欄は設定の `status_blank_as`）。 |
| `start`・`review`・`end` | 日付（YYYY-MM-DD 形式）。 |
| `priority` | 備考から取り出した区分。 |
| `project` | 割り当てた Project 名。 |
| `feature` | 割り当てた機能名。 |
| `kind` | `task` または `issue`。 |
| `account` | 担当者の GitHub アカウント（未アサインなら空）。 |
| `target` | 対象なら `1`、対象外なら `0`。 |
| `exclude_reasons` | 対象外の理由。 |
