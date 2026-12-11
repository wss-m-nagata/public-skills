# 修正履歴
# 2026/12/11: WSS永田 道拓: 機能設計書の画像の取り出し、赤字の印の外し方、列ごとの赤字を確かめる（#77の振り返り）。
"""システム機能設計書(画面)の補助スクリプトと、赤字の列指定を確かめる。"""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
TEMPLATE = next((ROOT / 'assets' / 'templates' / 'フォーマット').glob('システム機能設計書(画面)*.xlsx'))


def _load(name):
    """対象スクリプトをテスト用に読み込む。"""
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = _load('build_screen_function_design')
extractor = _load('extract_function_design_images')
clearer = _load('clear_changed_flags')


def _definition(changed):
    """画像2枚と画面項目1つの、最小の定義を返す。"""
    return {
        'tx_id': 'T01', 'tx_name': 'テスト', 'overview': ['概要'], 'users': ['利用者'],
        'header': {'pj': 'P', 'system': 'S', 'subsystem': 'SS', 'author': '担当', 'date': '2026-12-11',
                   'company': '会社', 'dept': '部'},
        'screens': [{
            'id': 'W01', 'name': '画面',
            'layouts': [{'image': 'images/a.png'}, {'image': 'images/b.png'}],
            'list_areas': [],
            'regions': [{'name': '領域', 'items': [{'name': '項目', 'type': 'テキスト', 'phys_note': '備考',
                                                   'changed': changed}]}],
            'io': [],
            'events': [{'name': '初期表示', 'timing': '表示時', 'summary': '-', 'next': '-', 'server': 'なし'}],
        }],
    }


class FunctionDesignToolsTest(unittest.TestCase):
    def _build(self, directory, changed):
        """定義と画像を置き、設計書を組み立てて、そのパスを返す。"""
        (directory / 'images').mkdir()
        Image.new('RGB', (40, 20), 'red').save(directory / 'images' / 'a.png')
        Image.new('RGB', (60, 20), 'blue').save(directory / 'images' / 'b.png')
        definition = directory / 'def.json'
        definition.write_text(json.dumps(_definition(changed), ensure_ascii=False), encoding='utf-8')
        output = directory / 'out.xlsx'
        builder.build(str(TEMPLATE), str(definition), str(output))
        return definition, output

    def test_extract_images_in_layout_order(self):
        with tempfile.TemporaryDirectory() as raw:
            directory = Path(raw)
            definition, output = self._build(directory, False)
            restored = directory / 'restored'
            paths = extractor.extract(output, definition, restored)
            self.assertEqual([p.name for p in paths], ['a.png', 'b.png'])
            with Image.open(restored / 'images' / 'b.png') as image:
                self.assertEqual(image.size, (60, 20))
            # 同じパスのファイルがあれば、上書きせずに止まる
            with self.assertRaisesRegex(ValueError, 'すでにあります'):
                extractor.extract(output, definition, restored)

    def test_extract_rejects_count_mismatch(self):
        with tempfile.TemporaryDirectory() as raw:
            directory = Path(raw)
            definition, output = self._build(directory, False)
            data = json.loads(definition.read_text(encoding='utf-8'))
            data['screens'][0]['layouts'].append({'image': 'images/c.png'})
            definition.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '画像の数'):
                extractor.extract(output, definition, directory / 'restored')
            self.assertFalse((directory / 'restored').exists())

    def test_changed_columns_mark_only_those_cells(self):
        with tempfile.TemporaryDirectory() as raw:
            _, output = self._build(Path(raw), ['phys_note'])
            sheet = load_workbook(output)['2. W01(画面)']
            row = next(c.row for c in sheet['F'] if c.value == '項目')
            red = {col for col in builder.ITEM_COLS.values()
                   if (sheet[f'{col}{row}'].font.color and sheet[f'{col}{row}'].font.color.rgb or '').endswith('FF0000')}
            self.assertEqual(red, {builder.ITEM_COLS['phys_note']})

    def test_changed_rejects_unknown_column(self):
        errors = builder._validate(_definition(['unknown']), str(ROOT))
        self.assertTrue(any('.changed:' in error for error in errors))

    def test_clear_removes_every_changed(self):
        data = {'a': {'changed': True, 'b': [{'changed': ['name']}, {'x': 1}]}}
        self.assertEqual(clearer.clear(data), 2)
        self.assertEqual(data, {'a': {'b': [{}, {'x': 1}]}})


if __name__ == '__main__':
    unittest.main()
