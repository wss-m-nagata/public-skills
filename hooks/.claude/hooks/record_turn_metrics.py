"""1回のユーザー指示（ターン）ごとの実行時間とトークン数を、ローカルの JSONL に記録する。

UserPromptSubmit と Stop の両方の Hook から呼ばれ、標準入力の hook_event_name で処理を分ける。
- UserPromptSubmit: 開始時刻を、セッションごとの状態ファイルに書く。
- Stop: 開始時刻から今までの、トランスクリプトの assistant 行を集計して1行追記する。

トークンは、1回の API 呼び出しが内容のブロックごとに複数行に分かれて記録されるため、
message.id で重複を除いて合計する（同じ id の行は usage が同じ値になっている）。
サブエージェントの呼び出しは、<セッションID>/subagents/*.jsonl から同じ時間帯の行を別に集計する。
"""

import glob
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone

# 開始時刻を置く状態ファイルのディレクトリ
_STATE_DIR = tempfile.gettempdir()

# 計測をやめるための環境変数の名前（値が off のとき、何もせず終了する）
_DISABLE_ENV_NAME = "CLAUDE_TURN_METRICS"

# 記録先のディレクトリ（.gitignore に .agents/state/hooks/ を追加すること）。月ごとに turn_metrics_YYYYMM.jsonl へ追記する
_LOG_DIR = os.path.join(
    os.environ.get("CLAUDE_PROJECT_DIR", "."),
    ".agents",
    "state",
    "hooks",
    "record_turn_metrics",
)
_LOG_FILE_PREFIX = "turn_metrics_"

# 当月に加えて、この月数だけ前の月までのファイルを残す（それより古い月のファイルは削除する）
_LOG_RETENTION_MONTHS = 3

# 最後の応答の書き込みを待つ回数と間隔（秒）。
# Claude Code は Stop Hook が終わるまで最後の応答を書き込まないため、Hook は async で動かす
_FLUSH_RETRY_COUNT = 60
_FLUSH_RETRY_INTERVAL_SECONDS = 0.5

# 集計する usage の項目
_USAGE_KEYS = (
    "input_tokens",
    "output_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
)


def _state_path(session_id: str) -> str:
    """セッションごとの開始時刻の状態ファイルのパスを返す。

    Args:
        session_id: Claude Code のセッションID。

    Returns:
        状態ファイルのパス。
    """
    return os.path.join(_STATE_DIR, f"claude-turn-metrics-{session_id}.json")


def _parse_timestamp(value: str) -> datetime:
    """トランスクリプトの timestamp（UTC の ISO 形式、末尾 Z）を datetime にする。

    Args:
        value: timestamp の文字列。

    Returns:
        タイムゾーン付きの datetime。
    """
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _read_assistant_rows(
    path: str, started_at: datetime, ended_at: datetime
) -> list[dict]:
    """トランスクリプトから、期間内の assistant 行を読み出す。

    Args:
        path: トランスクリプト（JSONL）のパス。
        started_at: 期間の開始。
        ended_at: 期間の終了。

    Returns:
        期間内の assistant 行のリスト（ファイルの順）。
    """
    rows = []
    with open(path, encoding="utf-8") as transcript:
        for line in transcript:
            # 書き込み途中の行は読み飛ばす
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("type") != "assistant" or "timestamp" not in row:
                continue
            if started_at <= _parse_timestamp(row["timestamp"]) <= ended_at:
                rows.append(row)
    return rows


def _aggregate(rows: list[dict]) -> dict:
    """assistant 行を message.id で重複を除いて、トークン数を合計する。

    Args:
        rows: assistant 行のリスト。

    Returns:
        API 呼び出し回数・重複で除いた行数・トークン合計・モデル別合計。
    """
    # 同じ message.id は後の行で上書き（usage は同じ値だが、最後の行を正とする）
    by_message_id = {}
    for row in rows:
        message = row.get("message", {})
        by_message_id[message.get("id") or row.get("uuid")] = message

    # 合計
    tokens = {key: 0 for key in _USAGE_KEYS}
    by_model = {}
    for message in by_message_id.values():
        usage = message.get("usage", {})
        model_tokens = by_model.setdefault(
            message.get("model", "unknown"), {key: 0 for key in _USAGE_KEYS}
        )
        for key in _USAGE_KEYS:
            tokens[key] += usage.get(key, 0) or 0
            model_tokens[key] += usage.get(key, 0) or 0

    return {
        "api_calls": len(by_message_id),
        "transcript_rows": len(rows),
        "duplicate_rows_skipped": len(rows) - len(by_message_id),
        "tokens": tokens,
        "by_model": by_model,
    }


def _on_prompt_submit(data: dict) -> None:
    """UserPromptSubmit: 開始時刻を状態ファイルに書く。

    Args:
        data: Hook の入力 JSON。
    """
    # 同じ指示の途中で、キューのメッセージ（サブエージェントの報告など）の取り込みでも
    # 再び呼ばれる（prompt_id は同じ）ため、開始時刻を上書きしない
    state_path = _state_path(data["session_id"])
    if data.get("prompt_id") and os.path.exists(state_path):
        with open(state_path, encoding="utf-8") as state_file:
            if json.load(state_file).get("prompt_id") == data["prompt_id"]:
                return

    state = {
        "prompt_id": data.get("prompt_id"),
        "started_at": datetime.now(timezone.utc).isoformat(),
    }
    with open(_state_path(data["session_id"]), "w", encoding="utf-8") as state_file:
        json.dump(state, state_file)


def _remove_old_logs(current_month_key: str) -> None:
    """保持期間より古い月の記録ファイルを削除する。

    Args:
        current_month_key: 当月（YYYYMM）。
    """
    # 月を「年×12＋月」の通し番号にして比べる
    oldest_index = (
        int(current_month_key[:4]) * 12
        + int(current_month_key[4:])
        - _LOG_RETENTION_MONTHS
    )
    for path in glob.glob(os.path.join(_LOG_DIR, f"{_LOG_FILE_PREFIX}??????.jsonl")):
        file_key = os.path.basename(path)[
            len(_LOG_FILE_PREFIX) : len(_LOG_FILE_PREFIX) + 6
        ]
        if (
            file_key.isdigit()
            and int(file_key[:4]) * 12 + int(file_key[4:]) < oldest_index
        ):
            os.remove(path)


def _on_stop(data: dict) -> None:
    """Stop: 開始時刻から今までのトークン数を集計し、記録先に1行追記する。

    Args:
        data: Hook の入力 JSON。
    """
    session_id = data["session_id"]
    transcript_path = data["transcript_path"]

    # 開始時刻（UserPromptSubmit を経ていない Stop は記録しない）
    state_path = _state_path(session_id)
    if not os.path.exists(state_path):
        return
    with open(state_path, encoding="utf-8") as state_file:
        state = json.load(state_file)
    started_at = datetime.fromisoformat(state["started_at"])
    ended_at = datetime.now(timezone.utc)

    # 最後の応答（stop_reason が tool_use 以外）が書き込まれるのを待つ
    main_rows = []
    transcript_complete = False
    for _ in range(_FLUSH_RETRY_COUNT):
        main_rows = _read_assistant_rows(transcript_path, started_at, ended_at)
        if main_rows and main_rows[-1].get("message", {}).get("stop_reason") not in (
            None,
            "tool_use",
        ):
            transcript_complete = True
            break
        time.sleep(_FLUSH_RETRY_INTERVAL_SECONDS)

    # サブエージェント
    subagent_rows = []
    subagent_dir = os.path.join(os.path.splitext(transcript_path)[0], "subagents")
    for subagent_path in glob.glob(os.path.join(subagent_dir, "*.jsonl")):
        subagent_rows.extend(_read_assistant_rows(subagent_path, started_at, ended_at))

    # 記録
    record = {
        "session_id": session_id,
        "prompt_id": state.get("prompt_id"),
        "started_at": started_at.isoformat(),
        "ended_at": ended_at.isoformat(),
        "duration_seconds": round((ended_at - started_at).total_seconds(), 3),
        "stop_hook_active": data.get("stop_hook_active"),
        "transcript_complete": transcript_complete,
        "main": _aggregate(main_rows),
        "subagents": _aggregate(subagent_rows),
    }
    month_key = ended_at.astimezone().strftime("%Y%m")
    os.makedirs(_LOG_DIR, exist_ok=True)
    log_path = os.path.join(_LOG_DIR, f"{_LOG_FILE_PREFIX}{month_key}.jsonl")
    with open(log_path, "a", encoding="utf-8", newline="\n") as log_file:
        log_file.write(json.dumps(record, ensure_ascii=False) + "\n")

    # 保持期間より古い月のファイルを削除
    _remove_old_logs(month_key)


def main() -> int:
    """Hook の入力を読み、イベントごとの処理を呼ぶ。

    Returns:
        終了コード（常に 0。計測の失敗で Claude Code の動作を止めない）。
    """
    # 計測をやめる設定（settings.local.json の env などで指定する）
    if os.environ.get(_DISABLE_ENV_NAME, "").lower() == "off":
        return 0

    raw_input = sys.stdin.buffer.read().decode("utf-8-sig")
    if not raw_input.strip():
        return 0
    data = json.loads(raw_input)

    # イベント振り分け
    event = data.get("hook_event_name")
    if event == "UserPromptSubmit":
        _on_prompt_submit(data)
    elif event == "Stop":
        _on_stop(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
