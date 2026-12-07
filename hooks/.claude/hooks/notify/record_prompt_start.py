"""プロンプトの送信時刻を、prompt_id ごとに一時ファイルへ記録する（通知フックの前提）。

通知フック（notify-complete.ps1、notify-waiting.ps1）が、経過時間を求めるために読む。
次の2か所から呼ぶ。どちらも、現在時刻を書き込む同じ処理である。
- UserPromptSubmit: そのターンの経過時間を測る起点にする。
- PostToolUse（matcher: AskUserQuestion）: 質問に答えた直後に、経過時間をリセットする。

更新から3時間より古い状態ファイルだけを削除する（複数のセッションが動いていても、
ほかのセッションの進行中のファイルを消さないため）。
"""

import glob
import json
import os
import sys
import tempfile
import time

_STATE_DIR = tempfile.gettempdir()

# これより古い状態ファイルのみ削除対象とする(秒)
_STALE_THRESHOLD_SECONDS = 3 * 60 * 60


def main() -> int:
    raw_input = sys.stdin.buffer.read().decode("utf-8-sig")

    if not raw_input.strip():
        return 0

    data = json.loads(raw_input)
    prompt_id = data.get("prompt_id", "")

    if not prompt_id:
        return 0

    # 十分に古い(=他セッションの進行中ターンではあり得ない)状態ファイルのみ削除する
    now = time.time()
    for old_path in glob.glob(os.path.join(_STATE_DIR, "claude-prompt-start-*.txt")):
        try:
            if now - os.path.getmtime(old_path) > _STALE_THRESHOLD_SECONDS:
                os.remove(old_path)
        except OSError:
            pass

    # UserPromptSubmitから呼ばれた場合は新規の起点時刻として、
    # PostToolUse(AskUserQuestion)から呼ばれた場合は経過時間のリセットとして、
    # どちらも同じくprompt_idの現在時刻を書き込む
    state_path = os.path.join(_STATE_DIR, f"claude-prompt-start-{prompt_id}.txt")
    with open(state_path, "w", encoding="utf-8") as state_file:
        state_file.write(str(time.time()))

    return 0


if __name__ == "__main__":
    sys.exit(main())
