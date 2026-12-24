"""プロジェクト内の古い生成物を確認し、--apply 指定時に削除する。"""

import argparse
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parent.parent
# アプリのルートから見た試験プロジェクトの相対パスだけを登録する。
TEST_PROJECTS = ("e2e",)
REPORT_NAMES = ("test-results", "playwright-report", "blob-report", "monocart-report")
REPORT_DATE = re.compile(r"^\d{8}(?:[-_].+)?$")
DAY = 24 * 60 * 60


def _git(*args: str, input_data: bytes | None = None, allow_no_match: bool = False) -> bytes:
    """Gitの管理情報と除外設定を取得する。失敗時は処理を中止する。"""
    result = subprocess.run(
        ["git", "-C", str(ROOT), *args],
        input=input_data,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0 and not (allow_no_match and result.returncode == 1):
        raise RuntimeError(result.stderr.decode("utf-8", errors="replace").strip())
    return result.stdout


def _is_reparse(path: Path) -> bool:
    """シンボリックリンクとWindowsのジャンクションなどを検出する。"""
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _children(path: Path) -> list[Path]:
    """リンクをたどらず、存在するディレクトリの直下を取得する。"""
    if not path.exists() or _is_reparse(path) or not path.is_dir():
        return []
    if not path.resolve().is_relative_to(ROOT) or any(
        _is_reparse(parent) for parent in path.parents if parent != ROOT and parent.is_relative_to(ROOT)
    ):
        return []
    return sorted(path.iterdir())


def _inspect(path: Path) -> tuple[int, float]:
    """削除対象の実体、総サイズ、最後の更新日時を調べる。"""
    # 親ディレクトリを含め、プロジェクト外へのリンクをたどらない。
    if path == ROOT or not path.resolve(strict=True).is_relative_to(ROOT):
        raise ValueError("プロジェクト外のパス")
    for parent in (path, *path.parents):
        if parent == ROOT:
            break
        if _is_reparse(parent):
            raise ValueError("リンクまたはジャンクションを含む")

    size = 0
    newest = 0.0
    pending = [path]
    while pending:
        entry = pending.pop()
        if entry.name.lower() == ".git":
            raise ValueError("Gitリポジトリまたは作業ツリーを含む")
        if _is_reparse(entry):
            raise ValueError("リンクまたはジャンクションを含む")
        info = entry.lstat()
        newest = max(newest, info.st_mtime)
        if stat.S_ISDIR(info.st_mode):
            pending.extend(entry.iterdir())
        elif stat.S_ISREG(info.st_mode):
            size += info.st_size
        else:
            raise ValueError("通常のファイル以外を含む")
    return size, newest


def _dated_reports(folder: Path, keep_runs: int) -> list[Path]:
    """試験ごとに実行日の新しいレポートを指定件数残す。"""
    runs = [
        p for p in _children(folder)
        if REPORT_DATE.fullmatch(p.name) and p.is_dir() and not _is_reparse(p)
    ]
    runs.sort(key=lambda p: (p.name[:8], p.stat().st_mtime, p.name), reverse=True)
    return runs[max(1, keep_runs):]


def _report_index_targets() -> list[Path]:
    """既存のレポート索引から参照される証跡を保護する。"""
    targets = []
    for project in TEST_PROJECTS:
        index = ROOT / project / "evidence/index.html"
        if index not in _children(index.parent) or not index.is_file() or _is_reparse(index):
            continue
        for href in re.findall(r'href="([^"]+)"', index.read_text(encoding="utf-8")):
            url = urlsplit(href)
            if not url.scheme and not url.netloc and url.path:
                target = (index.parent / unquote(url.path)).resolve()
                if target.is_relative_to(ROOT):
                    targets.append(target)
    return targets


def _candidates(args: argparse.Namespace) -> list[tuple[str, Path, int]]:
    """既知の生成先から、分類、対象パス、保持日数を収集する。"""
    candidates = []
    for project in TEST_PROJECTS:
        base = ROOT / project
        for suite in _children(base / "evidence"):
            for run in _dated_reports(suite, args.keep_report_runs):
                candidates.append(("試験レポート", run, args.report_days))
        for suite in _children(base / "tests/output/report"):
            for run in _dated_reports(suite, args.keep_report_runs):
                candidates.append(("試験レポート", run, args.report_days))
        for name in REPORT_NAMES:
            path = base / name
            if path.exists():
                candidates.append(("試験実行出力", path, args.report_days))

    # AI作業用ディレクトリは直下のファイル・作業フォルダ単位で扱う。
    candidates.extend(("一時ファイル", p, args.tmp_days) for p in _children(ROOT / "tmp" / "ai"))
    candidates.extend(
        ("AI確認出力", p, args.tmp_days) for p in _children(ROOT / ".playwright-mcp")
        if p.suffix.lower() in {".log", ".png", ".jpg", ".jpeg", ".yml", ".yaml", ".json", ".txt"}
    )
    if args.agent_state_days is not None:
        for skill in _children(ROOT / ".agents/state"):
            if skill.name != "hooks":
                candidates.extend(
                    ("AI作業状態", p, args.agent_state_days) for p in _children(skill)
                    if p.name != "rules"
                )
    return candidates


def _nonnegative(value: str) -> int:
    """保持期間・保持件数に負数を指定できないようにする。"""
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("0以上の整数を指定してください。")
    return number


def _mib(size: int) -> str:
    """容量をMiBで表示する。"""
    return f"{size / 1024**2:,.1f} MiB"


def main() -> int:
    """削除対象を一覧表示し、明示的な実行指定があれば削除する。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="表示した削除対象を削除する。")
    parser.add_argument("--report-days", type=_nonnegative, default=1, help="試験出力の最低保持日数（既定: 1）")
    parser.add_argument("--keep-report-runs", type=_nonnegative, default=1, help="試験ごとに残す最新レポート件数（既定: 1）")
    parser.add_argument("--tmp-days", type=_nonnegative, default=7, help="一時ファイルの最低保持日数（既定: 7）")
    parser.add_argument("--agent-state-days", type=_nonnegative, help="指定日数より古いAI作業状態も対象とする。")
    parser.add_argument("--exclude", action="append", default=[], metavar="PATH", help="保護するプロジェクト相対パス（複数指定可）")
    args = parser.parse_args()

    # 誤った配置や設定では削除候補を収集しない。
    if not (ROOT / ".git").exists():
        parser.error("Gitリポジトリ直下の scripts/ に配置してください。")
    if args.keep_report_runs < 1:
        parser.error("最新の試験レポートを1件以上残してください。")
    for project in TEST_PROJECTS:
        folder = Path(project)
        if folder.anchor or ".." in folder.parts or not folder.parts:
            parser.error("試験プロジェクトにはルート配下の相対パスを指定してください。")

    # Gitの追跡ファイル・作業ツリー・レポート索引・明示された保護対象を取得する。
    tracked = [ROOT / p.decode("utf-8") for p in _git("ls-files", "-z").split(b"\0") if p]
    worktrees = [
        Path(p[len(b"worktree "):].decode("utf-8")).resolve()
        for p in _git("worktree", "list", "--porcelain", "-z").split(b"\0")
        if p.startswith(b"worktree ")
    ]
    protected = [p for p in worktrees if p != ROOT] + _report_index_targets()
    for name in args.exclude:
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT):
            parser.error("--exclude はプロジェクト内のパスを指定してください。")
        protected.append(path)

    candidates = _candidates(args)
    relative_names = [p.relative_to(ROOT).as_posix() for _, p, _ in candidates]
    ignore_input = b"".join(p.encode("utf-8") + b"\0" for p in relative_names)
    ignored = set(_git("check-ignore", "--no-index", "-z", "--stdin", input_data=ignore_input, allow_no_match=True).split(b"\0"))

    print(f"対象ルート: {ROOT}")
    print("実行モード: " + ("削除" if args.apply else "確認のみ（--apply で削除）"))
    now = time.time()
    selected = []
    for category, path, days in candidates:
        relative = path.relative_to(ROOT).as_posix()
        if relative.encode("utf-8") not in ignored:
            continue
        if any(p.is_relative_to(path) for p in tracked) or any(
            p.is_relative_to(path) or path.is_relative_to(p) for p in protected
        ):
            print(f"保護: {relative}")
            continue
        try:
            size, newest = _inspect(path)
        except (OSError, ValueError) as exc:
            print(f"除外: {relative} ({exc})")
            continue
        if now - newest < days * DAY:
            continue
        selected.append((category, path, size, newest, days))

    # 確認モードと削除モードで同じ選定結果を表示する。
    print("\n削除対象:")
    for category, path, size, _, _ in sorted(selected, key=lambda item: (item[0], -item[2])):
        print(f"{category:8s} {_mib(size):>12s}  {path.relative_to(ROOT).as_posix()}")
    print(f"予定: {len(selected)} 件 / {_mib(sum(item[2] for item in selected))}")
    if not args.apply:
        return 0

    removed = 0
    failures = 0
    for _, path, size, newest, days in selected:
        # 選定後に更新されたパスや、リンクが作成されたパスは削除しない。
        try:
            relative = path.relative_to(ROOT).as_posix()
            if _git("--literal-pathspecs", "ls-files", "-z", "--", relative):
                raise ValueError("確認後にGit管理対象になった")
            if not _git("check-ignore", "--no-index", "--", relative, allow_no_match=True):
                raise ValueError("確認後にGitの除外対象から外れた")
            current_size, current_newest = _inspect(path)
            if current_size != size or current_newest != newest or time.time() - current_newest < days * DAY:
                raise ValueError("確認後に内容が更新された")
            if any(p.is_relative_to(path) or path.is_relative_to(p) for p in _report_index_targets()):
                raise ValueError("レポート索引から参照されている")
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
            removed += size
            print(f"削除済み: {path.relative_to(ROOT).as_posix()}")
        except (OSError, RuntimeError, ValueError) as exc:
            failures += 1
            print(f"削除失敗・保留: {path.relative_to(ROOT).as_posix()} ({exc})", file=sys.stderr)
    print(f"削除済み容量: {_mib(removed)} / 失敗・保留: {failures} 件")
    return 1 if failures else 0


if __name__ == "__main__":
    if sys.stdout.encoding != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"クリーンアップ中止: {exc}", file=sys.stderr)
        sys.exit(1)
