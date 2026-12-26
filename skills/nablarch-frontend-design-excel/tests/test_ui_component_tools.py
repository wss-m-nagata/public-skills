# 修正履歴
# 2026/12/21: 変更箇所の赤字（changed）、印の取り外し、変更履歴の番号の検査を検証するケースを追加した。
# 2026/12/08: 新規作成。設計内容JSONの保存、版数と履歴の更新、ファイル名、用語の検査、再生成の事前の確認を検証する。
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

import build_ui_component_design as builder  # noqa: E402
import clear_changed_flags  # noqa: E402
import openpyxl  # noqa: E402
import rebuild_ui_component_design as rebuild  # noqa: E402
import ui_component_json as tool  # noqa: E402

# 赤字の色（記入要領_共通シート.md の「版を上げたときの変更箇所の示し方（赤字）」）
RED = 'FFFF0000'


def _content():
    """検証用の、最小の設計内容。"""
    return {
        'meta': {
            'version': '第1.3版', 'date': '2026-12-01', 'author': '例示担当者A',
            'history': [{'version': '第1.3版', 'date': '2026-12-01', 'kind': '変更',
                         'sections': '1. 概要', 'description': '直した。', 'author': '例示担当者A'}],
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
    def test_初版は完成まで何度更新しても第1_0版の1行(self):
        content = {'meta': {'author': '担当者', 'version': '第1.0版'}}
        for day in (1, 2):
            content = tool.bump_history(content, '新規', '-', '新規作成', today=datetime.date(2026, 1, day))
        meta = content['meta']
        self.assertEqual(meta['version'], '第1.0版')
        self.assertEqual(len(meta['history']), 1)
        self.assertEqual(meta['history'][0]['kind'], '新規')
        self.assertEqual(meta['history'][0]['date'], '2026-01-02')

    def test_確定版から一度だけ改版して累積内容を更新する(self):
        content = _content()
        content['revision'] = {'task': '入力欄の変更', 'base_version': '第1.3版',
                               'comparisons': [{'picture': 1, 'change': '入力欄を追加'}]}
        content['overview']['changed'] = ['summary']
        first = tool.bump_history(content, '変更', '1. 概要', '入力欄を追加。')
        second = tool.bump_history(first, '変更', '1. 概要、4. 入力属性', '入力欄を追加し、初期値を設定。')
        self.assertEqual(second['meta']['version'], '第1.4版')
        self.assertEqual(len(second['meta']['history']), 2)
        self.assertEqual(second['meta']['history'][0], content['meta']['history'][0])
        self.assertEqual(second['meta']['history'][-1]['description'], '入力欄を追加し、初期値を設定。')
        self.assertEqual(second['revision'], content['revision'])
        self.assertEqual(second['overview'], content['overview'])
        second['revision'] = {'task': '別の対応', 'base_version': '第1.4版'}
        third = tool.bump_history(second, '変更', '1. 概要', '説明を変更。')
        self.assertEqual(third['meta']['version'], '第1.5版')
        self.assertEqual(len(third['meta']['history']), 3)

    def test_確定済みの履歴や不整合な前版を上書きしない(self):
        content = _content()
        with self.assertRaises(ValueError):
            tool.bump_history(content, '新規', '-', '新規作成')
        content['revision'] = {'task': '再確認', 'base_version': '第1.2版'}
        with self.assertRaises(ValueError):
            tool.bump_history(content, '変更', '1. 概要', '説明を変更。')

    def test_版数と日付と履歴が更新される(self):
        updated = tool.bump_history(
            _content(), '変更', '4. 入力属性', '入力属性を追加。', today=datetime.date(2026, 12, 8))
        meta = updated['meta']
        self.assertEqual(meta['version'], '第1.4版')
        self.assertEqual(meta['date'], '2026-12-08')
        self.assertEqual(len(meta['history']), 2)
        self.assertEqual(meta['history'][-1], {
            'version': '第1.4版', 'date': '2026-12-08', 'kind': '変更',
            'sections': '4. 入力属性', 'description': '入力属性を追加。', 'author': '例示担当者A'})

    def test_元の内容は変わらない(self):
        original = _content()
        tool.bump_history(original, '変更', '1. 概要', '直した。')
        self.assertEqual(original, _content())

    def test_担当者を指定できる(self):
        updated = tool.bump_history(_content(), '変更', '1. 概要', '直した。', author='例示担当者B')
        self.assertEqual(updated['meta']['history'][-1]['author'], '例示担当者B')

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

    def test_変更内容にIssueの番号があるとエラー(self):
        with self.assertRaisesRegex(ValueError, 'Issue'):
            tool.bump_history(_content(), '変更', '1. 概要', '直した（#87）。')

    def test_変更箇所にIssueの番号があるとエラー(self):
        with self.assertRaisesRegex(ValueError, 'Issue'):
            tool.bump_history(_content(), '変更', '1. 概要 #87', '直した。')

    def test_変更履歴のカラーコードは許容する(self):
        for description in (
            '背景色を#3460fbに変更。',
            '文字色を#000から#123456に変更。',
            'color: #11223344',
            'カラーコードを#123から#aabbccに変更。',
            '背景色（#123456）を変更。',
            '文字色を `#000` から `#123456` に変更。',
            '色を#3460fbから#123456に変更。',
            '#123456（カラーコード）を使用する。',
            '枠線を#1234に変更。',
        ):
            with self.subTest(description=description):
                updated = tool.bump_history(_content(), '変更', '1. 概要', description)
                self.assertEqual(updated['meta']['history'][-1]['description'], description)

    def test_明示的なIssue番号は色の文脈でも拒否する(self):
        for description in (
            '背景色を変更（Issue #123456）。', '背景色を変更（Issue #123）。', '色を変更（PR #123）。',
            '背景色についてのPR #123に対応。',
        ):
            with self.subTest(description=description), self.assertRaisesRegex(ValueError, 'Issue'):
                tool.bump_history(_content(), '変更', '1. 概要', description)

    def test_色の指定と隣接しない裸のIssue番号は拒否する(self):
        for description in (
            '変更した（#123）。',
            '背景色を変更（#123）。',
            '枠線の太さを調整（#1234）。',
            '背景色を#3460fbに変更（#123）。',
            '背景色を#000から#123456に変更（#1234）。',
            '背景色を調整し、#123に対応。',
        ):
            with self.subTest(description=description), self.assertRaisesRegex(ValueError, 'Issue'):
                tool.bump_history(_content(), '変更', '1. 概要', description)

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


def _cell_color(ws, text):
    """シートの中で、値が text のセルの文字色を返す。見つからないときは、エラーにする。"""
    for row in ws.iter_rows():
        for cell in row:
            if cell.value == text:
                return cell.font.color.rgb if cell.font.color is not None else None
    raise AssertionError(f'見つかりません: {text}')


class ChangedMarkTest(unittest.TestCase):
    """定義JSONの changed で、今回の版で変えたセルだけが赤字になることを確かめる。"""

    def _build(self, content):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'out.xlsx'
            builder.build(output, content)
            return openpyxl.load_workbook(output)

    def _marked(self):
        """印を付けた記入例を返す。"""
        content = builder._example()
        content['overview']['changed'] = ['summary']
        features = content['overview']['features']
        features[0] = {'cells': features[0], 'changed': ['内容']}
        content['interface']['props'][0] = {'cells': content['interface']['props'][0], 'changed': True}
        content['objects'] = [{'name': '追加した設定', 'prop': 'options', 'changed': True,
                               'fields': [['a', 'string', '任意', '―', '説明A'],
                                          {'cells': ['b', 'string', '任意', '―', '説明B'], 'changed': True}]}]
        content['details'] = [{'title': 'R-01\u3000f()', 'changed': ['処理仕様'],
                               'values': {'説明したい点': '点', '処理仕様': '仕様'}}]
        return content

    def test_印を付けたセルだけが赤字になる(self):
        content = self._marked()
        wb = self._build(content)
        overview = wb['1. 概要']
        self.assertEqual(_cell_color(overview, content['overview']['summary']), RED)
        self.assertNotEqual(_cell_color(overview, content['overview']['purpose']), RED)
        feature = content['overview']['features'][0]['cells']
        self.assertEqual(_cell_color(overview, feature[2]), RED)
        self.assertNotEqual(_cell_color(overview, feature[1]), RED)
        prop = content['interface']['props'][0]['cells']
        self.assertEqual(_cell_color(wb['4. 入力属性'], prop[0]), RED)
        objects = wb['5. オブジェクト定義']
        self.assertEqual(_cell_color(objects, '1. 追加した設定（参照元：options）'), RED)
        self.assertNotEqual(_cell_color(objects, '説明A'), RED)
        self.assertEqual(_cell_color(objects, '説明B'), RED)
        detail = wb['7. 関数詳細']
        self.assertEqual(_cell_color(detail, '仕様'), RED)
        self.assertNotEqual(_cell_color(detail, '点'), RED)
        self.assertNotEqual(_cell_color(detail, 'R-01\u3000f()'), RED)

    def test_印があれば表紙の版数が赤字になる(self):
        wb = self._build(self._marked())
        self.assertEqual(wb['表紙']['J19'].font.color.rgb, RED)

    def test_印がなければ赤字にならない(self):
        wb = self._build(builder._example())
        color = wb['表紙']['J19'].font.color
        self.assertFalse(color is not None and color.rgb == RED)

    def test_関数に印を付けると見出しと説明が赤字になる(self):
        content = builder._example()
        content['related_functions'] = [{'id': 'R-01', 'name': 'useX()', 'scope': '外部', 'description': '説明X',
                                         'args': [], 'returns': [], 'changed': True}]
        ws = self._build(content)['6. 関数定義']
        self.assertEqual(_cell_color(ws, 'R-01\u3000useX()'), RED)
        self.assertEqual(_cell_color(ws, '説明X'), RED)

    def test_表にない列の名前はエラー(self):
        content = builder._example()
        content['overview']['features'][0] = {'cells': content['overview']['features'][0], 'changed': ['ない列']}
        with self.assertRaisesRegex(ValueError, 'changed'):
            self._build(content)

    def test_印を外すと行は配列に戻る(self):
        content = self._marked()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '設計内容.json'
            tool.save_content_json(path, content)
            with mock.patch.object(sys, 'argv', ['clear', str(path)]):
                clear_changed_flags.main()
            text = path.read_text(encoding='utf-8')
        cleared = json.loads(text)
        self.assertNotIn('"changed"', text)
        self.assertNotIn('"cells"', text)
        self.assertEqual(cleared['overview']['features'][0], builder._example()['overview']['features'][0])
        self.assertIn('\n  "meta": {', text)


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
