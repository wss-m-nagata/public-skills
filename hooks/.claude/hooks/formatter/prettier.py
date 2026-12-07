"""AIが編集した `.ts`・`.vue`・`.mjs`・`.js`・`.json` を、Prettierで整形する（PostToolUse フック）。

- Prettierは、ファイルから上に辿って最初に見つかる `node_modules/prettier` を、Node.jsで直接動かす。
  pnpm を経由しないため、速く、Windowsでも動く。
- 同じ場所に、ESLint と、その設定ファイルがあるときは、先に、ESLintの自動修正を行う。
  ESLintの自動修正と、Prettierは、同じファイルを書き換えるため、順に実行する（別のフックにすると、並列に動くおそれがある）。
- 整形の除外は、ファイルから上に辿って最初に見つかる `.prettierignore` に従う。
- 起動する拡張子は、`.claude/settings.json` の `if` で決める。
"""

import shutil

import _common

_PRETTIER = "node_modules/prettier/bin/prettier.cjs"
_ESLINT = "node_modules/eslint/bin/eslint.js"
_ESLINT_CONFIGS = (
    "eslint.config.js",
    "eslint.config.mjs",
    "eslint.config.cjs",
    "eslint.config.ts",
    ".eslintrc",
    ".eslintrc.js",
    ".eslintrc.cjs",
    ".eslintrc.json",
    ".eslintrc.yml",
    ".eslintrc.yaml",
)


def main() -> None:
    """編集されたファイルを、ESLintの自動修正（設定があるときのみ）、続けて、Prettierで整形する。"""
    _common.setup_output()
    path = _common.read_target_path()
    if path is None:
        return

    node = shutil.which("node")
    prettier = _common.find_upward(path, _PRETTIER)
    if node is None or prettier is None:
        _common.warn_and_exit("node または prettier が見つからないため、整形しませんでした（依存パッケージをインストールしてください）")
    # node_modules を持つディレクトリ（パッケージのルート）
    package_root = prettier.parents[3]

    # ESLintの自動修正。直せない指摘は、整形のあとで、AIに伝える
    eslint_output = None
    eslint = package_root / _ESLINT
    if eslint.is_file() and any((package_root / name).is_file() for name in _ESLINT_CONFIGS):
        code, output = _common.run([node, str(eslint), "--fix", str(path)], package_root)
        if code != 0:
            eslint_output = output

    # 整形する。除外は .prettierignore に従う
    command = [node, str(prettier), "--write"]
    ignore_file = _common.find_upward(path, ".prettierignore")
    if ignore_file is not None:
        command += ["--ignore-path", str(ignore_file)]
    code, output = _common.run(command + [str(path)], package_root)
    if code != 0:
        _common.fail(f"Prettierで整形できませんでした（構文エラーの可能性があります）:\n{output}")

    # 整形のあとで、ESLintの直せない指摘を伝える
    if eslint_output is not None:
        _common.fail(f"ESLintの指摘が残っています（自動では直せません）:\n{eslint_output}")


if __name__ == "__main__":
    main()
