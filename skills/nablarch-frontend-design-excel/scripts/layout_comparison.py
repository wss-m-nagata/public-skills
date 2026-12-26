"""前版の注釈なし画像と変更内容を、印刷範囲の右側に配置する。"""
import os
import tempfile
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
from restore_shapes import _find_drawing_for_sheet, _sheet_name_to_target


def _picture(book, sheets, name, number):
    """前版の通常画像を、シート名と1始まりの画像番号で取り出す。"""
    from extract_function_design_images import _pictures

    drawing = _find_drawing_for_sheet(book, sheets[name])
    pictures = _pictures(book, drawing) if drawing else []
    if type(number) is not int or not 1 <= number <= len(pictures):
        raise ValueError(f"{name} の前版に画像 {number} がありません。")
    return pictures[number - 1]


def _place(sheet, number, image, text):
    """本文の画像位置に合わせて、変更前画像と編集できる吹き出しを置く。"""
    # システム機能設計書の赤枠付き画像はグループ、共通部品は単独の画像。
    pictures = []
    for item in sheet.Shapes:
        if item.TopLeftCell.Column >= 39:
            continue
        if item.Type == 13 or (item.Type == 6 and any(
            part.Type == 13 for part in item.GroupItems
        )):
            pictures.append(item)
    if type(number) is not int or not 1 <= number <= len(pictures):
        raise ValueError(f"{sheet.Name} の変更後に画像 {number} がありません。")
    current = pictures[number - 1]
    left = sheet.Range("AM1").Left
    top = current.Top
    with Image.open(image) as original:
        width, height = original.size
    scale = min(current.Width / width, current.Height / height, 0.75)
    old = sheet.Shapes.AddPicture(str(image), False, True, left, top, width * scale, height * scale)
    old.Name = f"PreviousLayout_{number}"
    old.DrawingObject.PrintObject = False
    # 吹き出しは画像の右に置き、ラベルと説明をまとめる。
    note = sheet.Shapes.AddShape(105, left + old.Width + 16, top, 220, 42)
    note.Name = f"LayoutChange_{number}"
    note.DrawingObject.PrintObject = False
    note.Fill.ForeColor.RGB = 0xCCF5FF
    note.Line.ForeColor.RGB = 0x408080
    note.TextFrame.Characters().Text = "変更前\n" + text
    note.TextFrame.Characters().Font.Color = 0
    note.TextFrame.Characters().Font.Size = 10
    note.TextFrame2.WordWrap = -1
    note.Height = max(42, note.TextFrame2.TextRange.BoundHeight + 16)
    if any(p.Top > top and p.Top < top + note.Height for p in pictures):
        raise ValueError("吹き出しが次の画像に重なります。変更内容を短くしてください。")


def add_comparisons(source, output, baseline, comparisons):
    """作業用コピーに全比較を反映し、成功時だけ出力を置換する。"""
    import shutil
    import pythoncom
    import win32com.client

    if not baseline or Path(baseline).resolve() == Path(output).resolve():
        raise ValueError("出力先と異なる前版Excelを指定してください。")
    with tempfile.TemporaryDirectory(dir=Path(output).resolve().parent) as directory:
        work = Path(directory)
        target = work / "review.xlsx"
        shutil.copyfile(source, target)
        jobs = []
        seen = set()
        with ZipFile(baseline) as previous:
            sheets = _sheet_name_to_target(previous)
            for i, entry in enumerate(comparisons):
                sheet, number = entry["sheet"], entry["picture"]
                text = entry["change"].strip()
                if not text or (sheet, number) in seen:
                    raise ValueError("変更内容が空か、比較する画像が重複しています。")
                seen.add((sheet, number))
                data = _picture(previous, sheets, entry.get("previous_sheet", sheet),
                                entry.get("previous_picture", number))
                image = work / f"previous{i}.png"
                image.write_bytes(data)
                jobs.append((sheet, number, image, text))

        pythoncom.CoInitialize()
        excel = book = None
        try:
            excel = win32com.client.DispatchEx("Excel.Application")
            excel.Visible = False
            excel.DisplayAlerts = False
            excel.AutomationSecurity = 3
            book = excel.Workbooks.Open(str(target), UpdateLinks=0, ReadOnly=False)
            for sheet, number, image, text in jobs:
                _place(book.Worksheets(sheet), number, image, text)
            book.Save()
        finally:
            if book is not None:
                book.Close(False)
            if excel is not None:
                excel.Quit()
            pythoncom.CoUninitialize()
        os.replace(target, output)

