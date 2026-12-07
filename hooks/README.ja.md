# Claude Code フック集

[English](README.md)

整形、通知、利用状況の記録のための、再利用できる [Claude Code のフック](https://docs.claude.com/ja/docs/claude-code/hooks)です。
スキルと違い、フックは skills CLI ではインストールできません。
プロジェクトに手でコピーしてください。

ここにある `.claude/` フォルダは、プロジェクトの `.claude/` と同じ構成にしてあります。
必要なフックを、そのままコピーできます。

## 内容

| フック | イベント | 内容 | 必要なもの |
| --- | --- | --- | --- |
| [formatter/black.py](.claude/hooks/formatter/black.py) | PostToolUse | Claude が編集した `.py` を Black で整形する。 | Python 3.10以上、`uv` または `black` |
| [formatter/prettier.py](.claude/hooks/formatter/prettier.py) | PostToolUse | `.ts`・`.vue`・`.mjs`・`.js`・`.json` を Prettier で整形する。Prettier と同じ場所に ESLint と設定があるときは、先に ESLint の自動修正を行う。 | Python 3.10以上、Node.js、`node_modules` の Prettier |
| [notify/](.claude/hooks/notify) | Stop、PermissionRequest、PreToolUse、UserPromptSubmit、PostToolUse | 長い作業の完了や、Claude が回答を待っているときに、トレイのバルーンで知らせる。 | Windows PowerShell 5.1以上（Windows専用）、Python 3.10以上 |
| [record_turn_metrics.py](.claude/hooks/record_turn_metrics.py) | UserPromptSubmit、Stop | 1回の指示ごとの所要時間とトークン数を、ローカルの JSONL に記録する（PoC）。 | Python 3.10以上 |

## 導入手順

1. 必要なフックを、`.claude/hooks/` から、プロジェクトの `.claude/hooks/` にコピーする。
   スクリプト同士が呼び合うため、フォルダの構成は変えない。
2. [.claude/settings.hooks.template.json](.claude/settings.hooks.template.json) から、必要な設定を、プロジェクトの `.claude/settings.json`（チームで共有）か `.claude/settings.local.json`（個人用）にコピーする。
   すでに `hooks` がある場合は、置き換えずに、イベントごとに足す。
3. コピーしなかったフックの設定は、削除する。
   スクリプトがないと、呼ばれるたびに失敗する。

テンプレートの設定は、次のように分かれている。

| フック | テンプレートの設定 |
| --- | --- |
| 整形 | `PostToolUse`（matcher は `Edit\|Write`。拡張子とツールごとに1件） |
| 通知 | `Stop`、`PermissionRequest`、`PreToolUse`（`AskUserQuestion`）、`UserPromptSubmit`、`PostToolUse`（`AskUserQuestion`） |
| ターンの記録 | `UserPromptSubmit`、`Stop` |

通知のフックは、互いに依存している。
`notify-complete.ps1` と `notify-waiting.ps1` は、`record_prompt_start.py` が書いた時刻を読む。
3つをまとめて導入すること。

## フックの詳細

### 整形

- 対象は、プロジェクトの中のファイルだけである。
  `node_modules`、`.venv`、`dist` などの生成物は除く。
  除く一覧は、`formatter/_common.py` の `_EXCLUDED_DIRS` で変える。
- どの拡張子で、どのスクリプトを動かすかは、設定の `if`（例: `Edit(*.py)`）で決める。
  足したり減らしたりは、ここで行う。
- Black は、最も近い `pyproject.toml` の `[tool.black]` を読む。
  Prettier は、`node_modules/prettier` がある最も近いフォルダで動き、最も近い `.prettierignore` に従う。
- ツールが入っていないときは、警告だけを出し、作業は止めない。
  整形に失敗したときや、ESLint の直せない指摘が残ったときは、終了コード2で終わり、メッセージが Claude に伝わる。
- 環境変数 `HOOK_DRY_RUN=1` を設定すると、ファイルを変更せず、実行するコマンドだけを表示する。

### 通知（Windows専用）

- 2つのスクリプトは、`-MinDurationSeconds`（既定は60）を受け取る。
  最後の操作から、その秒数以上たったときだけ、バルーンを出す。
- `.ps1` は、Windows PowerShell 5.1 で日本語を正しく読むため、UTF-8（BOM付き）で保存している。
  編集するときも、この文字コードを保つこと。
- 状態ファイルは、システムの一時フォルダに、`claude-prompt-start-<prompt_id>.txt` として書く。
  3時間より古いものは、自動で削除する。

### ターンの記録

- 指示が終わるたびに、プロジェクトの `.agents/state/hooks/record_turn_metrics/turn_metrics_YYYYMM.jsonl` に1行を足す。
  3か月より前のファイルは削除する。
  `.gitignore` に `.agents/state/hooks/` を追加すること。
- 記録するのは、セッションID、時刻、所要時間、メインとサブエージェントのトークン数である。
  指示の本文は記録しない。
- Claude Code のトランスクリプトを読む。
  この形式は公開された仕様ではないため、更新で動かなくなる可能性がある。
- 環境変数 `CLAUDE_TURN_METRICS=off` を設定すると、記録をやめる。
- `Stop` の設定の `"async": true` は、変えないこと。
  最後の応答は、Stop のフックが終わってから書き込まれるため、フックが裏で待つ必要がある。
