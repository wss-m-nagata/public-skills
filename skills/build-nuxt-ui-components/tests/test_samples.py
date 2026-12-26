"""画面共通部品の見本と取り出し処理の回帰テスト。"""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "assets/samples"


class SampleTests(unittest.TestCase):
    def _export(self, target, *options):
        """利用者と同じコマンドで、新しい作業先へ取り出す。"""
        return subprocess.run(
            [sys.executable, "-X", "utf8", ROOT / "scripts/export_samples.py", *options, target],
            capture_output=True, text=True, encoding="utf-8",
        )

    def test_selection(self):
        """子部品とテスト専用の依存先を含め、無関係な画面を除外する。"""
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "selected"
            result = self._export(target, "--component", "AppScreenPanelLayout",
                                  "--component", "AppFormMonthField")
            self.assertEqual(result.returncode, 0, result.stderr)
            for part in ("AppFormTextField", "AppFormHelp", "AppFormButton", "AppFeedbackLoading"):
                self.assertTrue((target / "docs" / part).is_dir(), part)
            self.assertTrue((target / "tests/nuxt/use-layer.test.ts").is_file())
            self.assertTrue((target / "app/utils/app/isoDate.ts").is_file())
            self.assertFalse((target / "docs/AppDataTree").exists())
            self.assertFalse((target / "app/pages/index.vue").exists())

    def test_reject_invalid_target(self):
        """未知のIDと既存の出力先を拒否し、既存ファイルを保つ。"""
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "sample"
            self.assertNotEqual(self._export(target, "--component", "Unknown").returncode, 0)
            self.assertFalse(target.exists())
            target.mkdir()
            marker = target / "package.json"
            marker.write_text("{}", encoding="utf-8")
            self.assertNotEqual(self._export(target, "--all").returncode, 0)
            self.assertEqual(marker.read_text(encoding="utf-8"), "{}")
            self.assertEqual(list(target.iterdir()), [marker])

    def test_all(self):
        """全件の実装・設計書・生成元・テストと案内のリンクを確認する。"""
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "app"
            result = self._export(target, "--all")
            self.assertEqual(result.returncode, 0, result.stderr)
            for path in SAMPLES.rglob("*"):
                if path.is_file() and path.suffix in {".ts", ".vue", ".css", ".json", ".xlsx", ".md"}:
                    self.assertEqual(path.read_bytes(), (target / path.relative_to(SAMPLES)).read_bytes())
            for link in re.findall(r"\]\(([^)]+)\)", (target / "README.md").read_text(encoding="utf-8")):
                self.assertTrue((target / link).exists(), link)
            for part in (target / "docs").iterdir():
                books = list(part.glob("*.xlsx"))
                self.assertEqual(len(books), 2)
                for book in books:
                    with zipfile.ZipFile(book) as archive:
                        self.assertIsNone(archive.testzip())
                for name in ("設計内容", "画像配置", "単体テスト仕様書"):
                    data = json.loads((part / f"{name}.json").read_text(encoding="utf-8"))
                    self.assertTrue(data)
                for case in re.findall(r'"テストコード": "([^"]+)"', json.dumps(data, ensure_ascii=False)):
                    path, title = case.split(" > ", 1)
                    source = (target / path).read_text(encoding="utf-8")
                    # 通知の test.each は、仕様書では種別を展開したテスト名で記録する。
                    if path.endswith("/app-feedback-notification.test.ts") and title not in source:
                        kind, _, suffix = title.partition(" ")
                        self.assertIn(kind, ("success", "error", "info", "warning"))
                        pattern = "%s " + suffix
                        table, found, _ = source.partition("('" + pattern + "'")
                        self.assertTrue(found, title)
                        self.assertIn("'" + kind + "'", table.rsplit("test.each(", 1)[-1])
                    else:
                        self.assertIn(title, source)


if __name__ == "__main__":
    unittest.main()
