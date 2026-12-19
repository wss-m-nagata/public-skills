"""project-template のスクリプトが共通で使う、対象ファイルの探索。"""

import sys
from pathlib import Path

# 検査・置換の対象にしない場所（導入したスキル、依存関係、作業用の場所、Gitの管理情報）
EXCLUDE_DIRS = {".git", "node_modules", ".venv", "__pycache__", "tmp", ".agents", ".serena", ".playwright-mcp"}
EXCLUDE_PREFIXES = (".claude/skills/",)
TEXT_SUFFIXES = {".md", ".yml", ".yaml", ".json", ".toml", ".py", ".ts", ".sh", ".txt"}


def setup_stdout() -> None:
    """Windowsのコンソールでも日本語が化けないよう、出力をUTF-8にする。"""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def iter_files(root: Path, suffixes: set[str] = TEXT_SUFFIXES):
    """対象プロジェクトの、検査対象のファイルを順に返す。"""
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in suffixes:
            continue
        rel = path.relative_to(root).as_posix()
        if any(part in EXCLUDE_DIRS for part in path.relative_to(root).parts) or rel.startswith(EXCLUDE_PREFIXES):
            continue
        yield path, rel
