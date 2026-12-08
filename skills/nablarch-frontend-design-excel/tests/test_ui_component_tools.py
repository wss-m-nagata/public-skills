# 修正履歴
# 2026/12/08: WSS永田 道拓: 新規作成。設計内容JSONの保存、版数と履歴の更新、ファイル名、用語の検査、再生成の事前の確認を検証する（#71）。
"""設計内容JSONを扱う共通の処理と、再生成スクリプトの事前の確認を検証する。"""

import datetime
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import rebuild_ui_component_design as rebuild  # noqa: E402
import ui_component_json as tool  # noqa: E402


def _content():
    """検証用の、最小の設計内容。"""
    return {
        'meta': {
            'version': '第1.3版', 'date': '2026-12-01', 'author': 'WSS永田',
            'history': [{'version': '第1.3版', 'date': '2026-12-01', 'kind': '変更',
                         'sections': '1. 概要', 'description': '直した。', 'author': 'WSS永田'}],
        },
        'overview': {'id': 'AppSample', 'name': 'サンプル', 'purpose': '目的'},
    }


class DumpTest(unittest.TestCase):
    def test_全角スペースは_u3000_で保存する(self):
        text = tool.dump_content_json({'title': 'P-01\u3000onKeydown'})
        self.assertNotIn('\u3000', text)
        self.assertIn(chr(92) + 'u3000', text)
        self.assertEqual(json.loads(text)['title'], 'P-01\u3000onKeydown')

    def test_インデント2で末尾に改行がある(self):
        text = tool.dump_content_json({'a': {'b': 1}})
        self.assertIn('\n  "a": {\n    "b": 1', text)
        self.assertTrue(text.endswith('\n'))

    def test_保存はLFでBOMなし(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '設計内容.json'
            tool.save_content_json(path, {'a': 'あ'})
            data = path.read_bytes()
        self.assertNotIn(b'\r', data)
        self.assertFalse(data.startswith(b'\xef\xbb\xbf'))


class BumpTest(unittest.TestCase):
    def test_版数と日付と履歴が更新される(self):
        updated = tool.bump_history(
            _content(), '変更', '4. 入力属性', '入力属性を追加。', today=datetime.date(2026, 12, 8))
        meta = updated['meta']
        self.assertEqual(meta['version'], '第1.4版')
        self.assertEqual(meta['date'], '2026-12-08')
        self.assertEqual(len(meta['history']), 2)
        self.assertEqual(meta['history'][-1], {
            'version': '第1.4版', 'date': '2026-12-08', 'kind': '変更',
            'sections': '4. 入力属性', 'description': '入力属性を追加。', 'author': 'WSS永田'})

    def test_元の内容は変わらない(self):
        original = _content()
        tool.bump_history(original, '変更', '1. 概要', '直した。')
        self.assertEqual(original, _content())

    def test_担当者を指定できる(self):
        updated = tool.bump_history(_content(), '変更', '1. 概要', '直した。', author='WSS別人')
        self.assertEqual(updated['meta']['history'][-1]['author'], 'WSS別人')

    def test_担当者が決まらないときはエラー(self):
        content = _content()
        content['meta']['author'] = ''
        content['meta']['history'][-1]['author'] = ''
        with self.assertRaisesRegex(ValueError, '担当者'):
            tool.bump_history(content, '変更', '1. 概要', '直した。')

    def test_種別が違うとエラー(self):
        with self.assertRaisesRegex(ValueError, '種別'):
            tool.bump_history(_content(), '修正', '1. 概要', '直した。')

    def test_内容が空だとエラー(self):
        with self.assertRaisesRegex(ValueError, 'description'):
            tool.bump_history(_content(), '変更', '1. 概要', ' ')

    def test_版数の形が違うとエラー(self):
        with self.assertRaisesRegex(ValueError, '版数'):
            tool.next_version('1.3')


class WorkbookNameTest(unittest.TestCase):
    def test_部品IDと部品名からファイル名を求める(self):
        self.assertEqual(tool.workbook_name(_content()), '画面共通部品設計書_AppSample_サンプル.xlsx')

    def test_ファイル名に使えない文字は取り除く(self):
        content = _content()
        content['overview']['name'] = 'A/B:C'
        self.assertEqual(tool.workbook_name(content), '画面共通部品設計書_AppSample_ABC.xlsx')


class TermCheckTest(unittest.TestCase):
    def _words(self, text, **extra):
        content = {'overview': {'purpose': text}, **extra}
        return [finding[1] for finding in tool.check_terms(content)]

    def test_指す対象が分からない語を見つける(self):
        self.assertEqual(self._words('開くものを押す'), ['開くもの'])
        self.assertEqual(self._words('中身を出す'), ['中身'])
        self.assertEqual(self._words('枠を出す'), ['枠'])
        self.assertEqual(self._words('本文を出す'), ['本文'])

    def test_規約の用語や指す対象が分かる語は見つけない(self):
        for text in ('重ねて開くもの', '部品が開くもの', '枠線を引く', '外枠を引く', '画像枠に置く', '枠内に置く'):
            self.assertEqual(self._words(text), [], text)

    def test_コードの記述例と履歴は検査しない(self):
        self.assertEqual(self._words('', usage='<v-card>中身</v-card>', meta={'x': '本文'}), [])

    def test_例外に指定した語は検査しない(self):
        self.assertEqual(self._words('本文を出す', term_exceptions=['本文']), [])
        self.assertEqual(self._words('中身を出す', term_exceptions=['本文']), ['中身'])

    def test_usageは深さによらず検査しない(self):
        content = {'overview': {'usage': '<v-card>中身</v-card>', 'purpose': ''}}
        self.assertEqual(tool.check_terms(content), [])

    def test_場所が分かる(self):
        content = {'state': {'attributes': [['ST-01', '本文を出す']]}}
        self.assertEqual(tool.check_terms(content)[0][0], '/state/attributes[0][1]')


class RebuildPreflightTest(unittest.TestCase):
    def _prepare(self, directory, name_in_json='サンプル'):
        """部品のフォルダと、既存のxlsxを用意する。"""
        root = Path(directory)
        component = root / '生成元'
        component.mkdir()
        content = _content()
        content['overview']['name'] = name_in_json
        tool.save_content_json(component / '設計内容.json', content)
        (component / '画像配置.json').write_text('{}', encoding='utf-8')
        old = root / '画面共通部品設計書_AppSample_旧名.xlsx'
        old.write_bytes(b'old')
        return component, old

    def _run(self, component, old):
        with mock.patch.object(sys, 'argv', ['rebuild', str(component), str(old)]):
            rebuild.main()

    def test_Excelで開かれているときは止まる(self):
        with tempfile.TemporaryDirectory() as directory:
            component, old = self._prepare(directory)
            (old.parent / f'~${old.name}').write_bytes(b'')
            with self.assertRaisesRegex(SystemExit, 'Excelで開かれています'):
                self._run(component, old)
            self.assertTrue(old.exists())

    def test_新しい名前の側が開かれているときも止まる(self):
        with tempfile.TemporaryDirectory() as directory:
            component, old = self._prepare(directory)
            (old.parent / '~$画面共通部品設計書_AppSample_サンプル.xlsx').write_bytes(b'')
            with self.assertRaisesRegex(SystemExit, 'Excelで開かれています'):
                self._run(component, old)
            self.assertTrue(old.exists())

    def test_新しい名前のファイルが既にあるときは止まる(self):
        with tempfile.TemporaryDirectory() as directory:
            component, old = self._prepare(directory)
            existing = old.parent / '画面共通部品設計書_AppSample_サンプル.xlsx'
            existing.write_bytes(b'other')
            with self.assertRaisesRegex(SystemExit, 'すでにあります'):
                self._run(component, old)
            self.assertEqual(existing.read_bytes(), b'other')
            self.assertTrue(old.exists())


if __name__ == '__main__':
    unittest.main()
