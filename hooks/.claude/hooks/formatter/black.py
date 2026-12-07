"""AIが編集した `.py` を、Blackで整形する（PostToolUse フック）。

- Blackは、`uvx black`（uvがあるとき）、なければ、PATH上の `black` で実行する。
- 設定（line-length など）は、ファイルに最も近い `pyproject.toml` の `[tool.black]` を、Black自身が探して読む。
  そのため、実行は、その `pyproject.toml` のあるディレクトリで行う。
- 起動する拡張子は、`.claude/settings.json` の `if` で決める。
"""

import shutil

import _common


def main() -> None:
    """編集されたファイルを、Blackで整形する。"""
    _common.setup_output()
    path = _common.read_target_path()
    if path is None:
        return

    pyproject = _common.find_upward(path, "pyproject.toml")
    cwd = pyproject.parent if pyproject else path.parent

    uv = shutil.which("uv")
    black = shutil.which("black")
    if uv is not None:
        command = [uv, "tool", "run", "black", "-q", str(path)]
    elif black is not None:
        command = [black, "-q", str(path)]
    else:
        _common.warn_and_exit("uv も black も見つからないため、Blackで整形しませんでした")

    code, output = _common.run(command, cwd)
    if code != 0:
        _common.fail(f"Blackで整形できませんでした（構文エラーの可能性があります）:\n{output}")


if __name__ == "__main__":
    main()
