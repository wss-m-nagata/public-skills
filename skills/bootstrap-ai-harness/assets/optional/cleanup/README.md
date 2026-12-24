## 開発環境のクリーンアップ

試験やAI作業を終了してから、リポジトリ直下で実行する。  
Gitの除外対象から、削除候補のパス・容量を表示する。

```shell
python scripts/cleanup.py
```

対象は登録した試験プロジェクトのレポートと実行出力、`tmp/ai/`直下の一時出力、`.playwright-mcp/`直下の画像やログなどである。  
試験出力は1日、作業用出力は7日以上経過したものを候補にする。  
日付付きの試験レポートは試験ごとに最新1件以上と、証跡索引が参照するものを残す。  
Git管理ファイル、他の作業ツリー、リンクやジャンクションを含むものは削除しない。

保持期間は`--report-days`、`--tmp-days`、残す件数は`--keep-report-runs`で変更する。  
AI作業状態も対象にする場合だけ`--agent-state-days`に保持日数を指定する。  
保護したいパスは`--exclude`で指定する。

```shell
python scripts/cleanup.py --report-days 14 --keep-report-runs 3 --exclude tmp/ai/review
```

一覧を確認し、削除する場合に限り同じコマンドの末尾に`--apply`を付ける。  
実行時に対象を再計算するため、確認後に試験を再開した場合は再度一覧を確認する。
