# Claude Code Hooks

[日本語版](README.ja.md)

Reusable [Claude Code hooks](https://docs.claude.com/en/docs/claude-code/hooks) for formatting, notifications, and usage metrics. Unlike skills, hooks are not installed by the skills CLI. Copy them into your project by hand.

The `.claude/` folder here mirrors the layout of a project's `.claude/` folder, so you can copy the hooks you need as they are. Script comments are written in Japanese.

## Contents

| Hook | Event | What it does | Requirements |
| --- | --- | --- | --- |
| [formatter/black.py](.claude/hooks/formatter/black.py) | PostToolUse | Formats a `.py` file that Claude edited, using Black. | Python 3.10+, and `uv` or `black` |
| [formatter/prettier.py](.claude/hooks/formatter/prettier.py) | PostToolUse | Formats `.ts`, `.vue`, `.mjs`, `.js`, and `.json` files with Prettier. Runs ESLint `--fix` first when ESLint and its config exist next to Prettier. | Python 3.10+, Node.js, and Prettier in `node_modules` |
| [notify/](.claude/hooks/notify) | Stop, PermissionRequest, PreToolUse, UserPromptSubmit, PostToolUse | Shows a tray balloon when a long task finishes or when Claude waits for your answer. | Windows PowerShell 5.1 or later (Windows only), Python 3.10+ |
| [record_turn_metrics.py](.claude/hooks/record_turn_metrics.py) | UserPromptSubmit, Stop | Records the duration and token count of each prompt to a local JSONL file (a proof of concept). | Python 3.10+ |

## Install

1. Copy the hooks you need from `.claude/hooks/` into your project's `.claude/hooks/`. Keep the folder structure, because the scripts import or call each other.
2. Open [.claude/settings.hooks.template.json](.claude/settings.hooks.template.json) and copy the entries you need into your project's `.claude/settings.json` (shared) or `.claude/settings.local.json` (personal). If your settings already have a `hooks` section, merge the entries by event instead of replacing it.
3. Delete the entries for hooks you did not copy. A missing script makes the hook fail on every call.

The template groups the entries like this.

| Hook | Entries in the template |
| --- | --- |
| Formatter | `PostToolUse` with matcher `Edit\|Write` (one entry per extension and tool) |
| Notifications | `Stop`, `PermissionRequest`, `PreToolUse` (`AskUserQuestion`), `UserPromptSubmit`, and `PostToolUse` (`AskUserQuestion`) |
| Turn metrics | `UserPromptSubmit` and `Stop` |

The notification hooks depend on each other. `notify-complete.ps1` and `notify-waiting.ps1` read the time that `record_prompt_start.py` writes, so install all three together.

## Hook details

### Formatter

- The formatter runs only for files inside the project. It skips `node_modules`, `.venv`, `dist`, and other generated folders. Edit `_EXCLUDED_DIRS` in `formatter/_common.py` to change the list.
- Which extensions run which script is decided by the `if` field in the settings (for example `Edit(*.py)`). Add or remove entries there.
- Black reads `[tool.black]` from the nearest `pyproject.toml`. Prettier runs from the nearest folder that has `node_modules/prettier`, and uses the nearest `.prettierignore`.
- When a tool is missing, the hook prints a warning and does not block your work. When formatting fails or ESLint reports errors that cannot be fixed, the hook exits with code 2 so that Claude sees the message and fixes the file.
- Set the environment variable `HOOK_DRY_RUN=1` to print the commands without changing any file.

### Notifications (Windows only)

- Both scripts take `-MinDurationSeconds` (default 60). A balloon appears only when that many seconds have passed since your last action.
- The `.ps1` files are saved as UTF-8 with BOM so that Windows PowerShell 5.1 reads the Japanese text correctly. Keep that encoding when you edit them.
- State files are written to the system temporary folder as `claude-prompt-start-<prompt_id>.txt`, and files older than three hours are removed automatically.

### Turn metrics

- Each finished prompt adds one line to `.agents/state/hooks/record_turn_metrics/turn_metrics_YYYYMM.jsonl` under the project. Files older than three months are deleted. Add `.agents/state/hooks/` to your `.gitignore`.
- The record holds the session ID, timestamps, duration, and token counts for the main agent and subagents. It does not contain prompt text.
- The hook reads Claude Code's transcript files, whose format is not a public contract. It may stop working after an update.
- Set the environment variable `CLAUDE_TURN_METRICS=off` to turn recording off.
- Keep the `Stop` entry `"async": true`. Claude Code writes the final response only after Stop hooks finish, so the hook waits for it in the background.
