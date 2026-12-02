"""Сборка синтетического корпуса специфических PDF для этапа 02.

Корпус закрывает ветки, которых нет в реальном корпусе SDK: xref-поток,
объектный поток (ObjStm), гибридный файл, косвенный /Length, многодиапазонный
/Index, наследование свойств страниц, а также отрицательные ветки —
LZWDecode, шифрование, битый startxref.

Пишет:
  tests/corpus/синтетика/<id>.pdf   — сами документы (мелкие, детерминированные);
  <выход>.bsl                       — фрагмент модуля тестов: hex-вложения и ожидания.

Запуск: python генератор_корпуса.py <каталог корпуса> <файл BSL>
"""

from __future__ import annotations

import pathlib
import re
import sys
import zlib

# ---------------------------------------------------------------------------
# Минимальный сборщик PDF


class Документ:
    """Сборщик простого PDF с классической xref-таблицей."""

    def __init__(self, версия: str = "1.7"):
        self.версия = версия
        self.объекты: dict[int, bytes] = {}
        self.следующий = 1

    def добавить(self, тело: bytes) -> int:
        номер = self.следующий
        self.следующий += 1
        self.объекты[номер] = тело
        return номер

    def добавить_поток(self, словарь: bytes, данные: bytes) -> int:
        тело = (
            b"<< "
            + словарь
            + b" /Length "
            + str(len(данные)).encode()
            + b" >>\nstream\n"
            + данные
            + b"\nendstream"
        )
        return self.добавить(тело)

    def собрать(self, корень: int, трейлер_доп: bytes = b"") -> bytes:
        вывод = bytearray()
        вывод += f"%PDF-{self.версия}\n%\xe2\xe3\xcf\xd3\n".encode("latin-1")
        смещения: dict[int, int] = {}
        for номер in sorted(self.объекты):
            смещения[номер] = len(вывод)
            вывод += f"{номер} 0 obj\n".encode()
            вывод += self.объекты[номер]
            вывод += b"\nendobj\n"
        начало_xref = len(вывод)
        всего = max(self.объекты) + 1
        вывод += f"xref\n0 {всего}\n".encode()
        вывод += b"0000000000 65535 f \n"
        for номер in range(1, всего):
            if номер in смещения:
                вывод += f"{смещения[номер]:010d} 00000 n \n".encode()
            else:
                вывод += b"0000000000 65535 f \n"
        вывод += b"trailer\n<< /Size "
        вывод += str(всего).encode()
        вывод += b" /Root " + f"{корень} 0 R".encode()
        вывод += трейлер_доп
        вывод += b" >>\nstartxref\n"
        вывод += str(начало_xref).encode()
        вывод += b"\n%%EOF\n"
        return bytes(вывод)


def собрать_с_таблицей(объекты: dict[int, bytes], корень: int, версия: str = "1.7", трейлер_доп: bytes = b"") -> bytes:
    """Собирает PDF с классической xref-таблицей из готовых тел объектов."""
    вывод = bytearray(f"%PDF-{версия}\n".encode("latin-1") + b"%\xe2\xe3\xcf\xd3\n")
    смещения: dict[int, int] = {}
    for номер in sorted(объекты):
        смещения[номер] = len(вывод)
        вывод += f"{номер} 0 obj\n".encode() + объекты[номер] + b"\nendobj\n"
    начало_xref = len(вывод)
    всего = max(объекты) + 1
    вывод += f"xref\n0 {всего}\n".encode() + b"0000000000 65535 f \n"
    for номер in range(1, всего):
        if номер in смещения:
            вывод += f"{смещения[номер]:010d} 00000 n \n".encode()
        else:
            вывод += b"0000000000 65535 f \n"
    вывод += b"trailer\n<< /Size " + str(всего).encode() + b" /Root " + f"{корень} 0 R".encode()
    вывод += трейлер_доп + b" >>\nstartxref\n" + str(начало_xref).encode() + b"\n%%EOF\n"
    return bytes(вывод)

def obj(**поля) -> bytes:
    """Собирает тело объекта из пар имя=значение (значения — уже байты)."""
    части = []
    for имя, значение in поля.items():
        части.append(b"/" + имя.encode() + b" " + значение)
    return b"<< " + b" ".join(части) + b" >>"


def поток_сжатый(данные: bytes) -> bytes:
    return zlib.compress(данные, 9)


# ---------------------------------------------------------------------------
# Документы корпуса


def документ_классический() -> bytes:
    """Три страницы, классическая xref-таблица, наследование /MediaBox, /Rotate."""
    содержимое = поток_сжатый(b"BT /F1 12 Tf 72 720 Td (Page 1) Tj ET")
    объекты = {
        1: obj(Type=b"/Catalog", Pages=b"2 0 R"),
        2: obj(
            Type=b"/Pages",
            Kids=b"[3 0 R 4 0 R 5 0 R]",
            Count=b"3",
            MediaBox=b"[0 0 612 792]",
        ),
        3: obj(
            Type=b"/Page",
            Parent=b"2 0 R",
            Rotate=b"90",
            Contents=b"6 0 R",
            Resources=obj(Font=obj(F1=b"7 0 R")),
        ),
        4: obj(Type=b"/Page", Parent=b"2 0 R"),
        5: obj(Type=b"/Page", Parent=b"2 0 R"),
        6: b"<< /Length " + str(len(содержимое)).encode() + b" /Filter /FlateDecode >>\nstream\n"
        + содержимое
        + b"\nendstream",
        7: obj(Type=b"/Font", Subtype=b"/Type1", BaseFont=b"/Helvetica"),
    }
    return собрать_с_таблицей(объекты, корень=1)


def документ_xref_поток() -> bytes:
    """Одна страница, xref оформлен потоком /Type /XRef с /W [1 2 2]."""
    содержимое = поток_сжатый(b"BT (xref stream) Tj ET")
    объекты = {
        1: obj(Type=b"/Catalog", Pages=b"2 0 R"),
        2: obj(Type=b"/Pages", Kids=b"[3 0 R]", Count=b"1", MediaBox=b"[0 0 595 842]"),
        3: obj(Type=b"/Page", Parent=b"2 0 R", Contents=b"4 0 R"),
        4: b"<< /Length " + str(len(содержимое)).encode() + b" /Filter /FlateDecode >>\nstream\n" + содержимое + b"\nendstream",
    }
    вывод = bytearray(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")
    смещения: dict[int, int] = {}
    for номер in sorted(объекты):
        смещения[номер] = len(вывод)
        вывод += f"{номер} 0 obj\n".encode() + объекты[номер] + b"\nendobj\n"
    # xref-поток: объект 5
    смещение_xref = len(вывод)
    всего = 6
    записи = bytearray()
    записи += bytes([0]) + (0).to_bytes(2, "big") + (65535).to_bytes(2, "big")
    for номер in range(1, 5):
        записи += bytes([1]) + смещения[номер].to_bytes(2, "big") + (0).to_bytes(2, "big")
    записи += bytes([1]) + смещение_xref.to_bytes(2, "big") + (0).to_bytes(2, "big")
    сжатые = zlib.compress(bytes(записи), 9)
    вывод += b"5 0 obj\n<< /Type /XRef /Size " + str(всего).encode()
    вывод += b" /W [1 2 2] /Root 1 0 R /Filter /FlateDecode /Length "
    вывод += str(len(сжатые)).encode() + b" >>\nstream\n" + сжатые + b"\nendstream\nendobj\n"
    вывод += b"startxref\n" + str(смещение_xref).encode() + b"\n%%EOF\n"
    return bytes(вывод)


def документ_objstm() -> bytes:
    """Объектный поток: каталог, дерево и страница лежат внутри /Type /ObjStm."""
    содержимое = поток_сжатый(b"BT (objstm) Tj ET")
    # содержимое объекта потока-носителя
    части = [
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 200 300] >>"),
        (3, b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R >>"),
    ]
    шапка = bytearray()
    тела = bytearray()
    for номер, тело in части:
        шапка += f"{номер} {len(тела)} ".encode()
        тела += тело + b" "
    первое = len(шапка)
    данные_потока = bytes(шапка) + bytes(тела)
    сжатые = zlib.compress(данные_потока, 9)

    вывод = bytearray(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")
    смещения: dict[int, int] = {}
    # объект 4 — поток содержимого страницы
    смещения[4] = len(вывод)
    вывод += b"4 0 obj\n<< /Length " + str(len(содержимое)).encode() + b" /Filter /FlateDecode >>\nstream\n"
    вывод += содержимое + b"\nendstream\nendobj\n"
    # объект 5 — объектный поток
    смещения[5] = len(вывод)
    вывод += b"5 0 obj\n<< /Type /ObjStm /N 3 /First " + str(первое).encode()
    вывод += b" /Filter /FlateDecode /Length " + str(len(сжатые)).encode()
    вывод += b" >>\nstream\n" + сжатые + b"\nendstream\nendobj\n"
    смещение_xref = len(вывод)
    записи = bytearray()
    записи += bytes([0]) + (0).to_bytes(4, "big") + (65535).to_bytes(2, "big")
    записи += bytes([2]) + (5).to_bytes(4, "big") + (0).to_bytes(2, "big")  # 1 -> в потоке 5, индекс 0
    записи += bytes([2]) + (5).to_bytes(4, "big") + (1).to_bytes(2, "big")
    записи += bytes([2]) + (5).to_bytes(4, "big") + (2).to_bytes(2, "big")
    записи += bytes([1]) + смещения[4].to_bytes(4, "big") + (0).to_bytes(2, "big")
    записи += bytes([1]) + смещения[5].to_bytes(4, "big") + (0).to_bytes(2, "big")
    записи += bytes([1]) + смещение_xref.to_bytes(4, "big") + (0).to_bytes(2, "big")
    сжатые_xref = zlib.compress(bytes(записи), 9)
    вывод += b"6 0 obj\n<< /Type /XRef /Size 7 /W [1 4 2] /Root 1 0 R"
    вывод += b" /Filter /FlateDecode /Length " + str(len(сжатые_xref)).encode()
    вывод += b" >>\nstream\n" + сжатые_xref + b"\nendstream\nendobj\n"
    вывод += b"startxref\n" + str(смещение_xref).encode() + b"\n%%EOF\n"
    return bytes(вывод)


def документ_косвенный_length() -> bytes:
    """Поток страницы, у которого /Length задан косвенной ссылкой."""
    данные = zlib.compress(b"BT (indirect length) Tj ET", 9)
    объекты = {
        1: obj(Type=b"/Catalog", Pages=b"2 0 R"),
        2: obj(Type=b"/Pages", Kids=b"[3 0 R]", Count=b"1", MediaBox=b"[0 0 300 400]"),
        3: obj(Type=b"/Page", Parent=b"2 0 R", Contents=b"4 0 R"),
        4: b"<< /Length 5 0 R /Filter /FlateDecode >>\nstream\n" + данные + b"\nendstream",
        5: str(len(данные)).encode(),
    }
    return собрать_с_таблицей(объекты, корень=1, версия="1.6")

def документ_наследование() -> bytes:
    """Дерево из двух уровней: /MediaBox, /Resources, /CropBox наследуются."""
    данные = zlib.compress(b"BT (inherit) Tj ET", 9)
    объекты = {
        1: obj(Type=b"/Catalog", Pages=b"2 0 R"),
        2: obj(
            Type=b"/Pages",
            Kids=b"[3 0 R 4 0 R]",
            Count=b"2",
            MediaBox=b"[0 0 600 840]",
            Resources=obj(Font=obj(F1=b"7 0 R")),
        ),
        3: obj(
            Type=b"/Pages",
            Parent=b"2 0 R",
            Kids=b"[5 0 R]",
            Count=b"1",
            CropBox=b"[10 10 590 830]",
        ),
        4: obj(Type=b"/Pages", Parent=b"2 0 R", Kids=b"[6 0 R]", Count=b"1"),
        5: obj(Type=b"/Page", Parent=b"3 0 R", Contents=b"8 0 R", Rotate=b"180"),
        6: obj(Type=b"/Page", Parent=b"4 0 R"),
        7: obj(Type=b"/Font", Subtype=b"/Type1", BaseFont=b"/Courier"),
        8: b"<< /Length " + str(len(данные)).encode() + b" /Filter /FlateDecode >>\nstream\n"
        + данные
        + b"\nendstream",
    }
    return собрать_с_таблицей(объекты, корень=1)

def документ_lzw() -> bytes:
    """Поток с фильтром LZWDecode - ветка PDF_ФИЛЬТР_НЕПОДДЕРЖАН."""
    данные = b"\x80\x0b\x60\x50\x22\x0c\x0c\x85\x01"
    объекты = {
        1: obj(Type=b"/Catalog", Pages=b"2 0 R"),
        2: obj(Type=b"/Pages", Kids=b"[3 0 R]", Count=b"1", MediaBox=b"[0 0 200 200]"),
        3: obj(Type=b"/Page", Parent=b"2 0 R", Contents=b"4 0 R"),
        4: b"<< /Length " + str(len(данные)).encode() + b" /Filter /LZWDecode >>\nstream\n"
        + данные
        + b"\nendstream",
    }
    return собрать_с_таблицей(объекты, корень=1)

def документ_шифрованный() -> bytes:
    """Каталог с /Encrypt (RC4, V2 R3) - ветка PDF_ШИФРОВАНИЕ_НЕПОДДЕРЖАНО."""
    объекты = {
        1: obj(Type=b"/Catalog", Pages=b"2 0 R"),
        2: obj(Type=b"/Pages", Kids=b"[3 0 R]", Count=b"1", MediaBox=b"[0 0 100 100]"),
        3: obj(Type=b"/Page", Parent=b"2 0 R"),
        4: obj(
            Filter=b"/Standard",
            V=b"2",
            R=b"3",
            Length=b"128",
            P=b"-1",
            O=b"<00112233445566778899AABBCCDDEEFF>",
            U=b"<FFEEDDCCBBAA99887766554433221100>",
        ),
    }
    return собрать_с_таблицей(объекты, корень=1, версия="1.4", трейлер_доп=b" /Encrypt 4 0 R /ID [<00><11>]")

def документ_битый_xref() -> bytes:
    """startxref указывает в пустоту — ветка PDF_XREF_НЕ_НАЙДЕН."""
    сырые = bytearray(документ_классический())
    позиция = сырые.rfind(b"startxref")
    конец = сырые.find(b"%%EOF", позиция)
    сырые[позиция:конец] = b"startxref\n999999\n"
    return bytes(сырые)


def документ_многодиапазонный_index() -> bytes:
    """xref-поток с /Index из двух диапазонов: [0 2 3 2]."""
    содержимое = b"BT (index) Tj ET"
    вывод = bytearray(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")
    смещения: dict[int, int] = {}
    тела = {
        1: obj(Type=b"/Catalog", Pages=b"3 0 R"),
        3: obj(Type=b"/Pages", Kids=b"[4 0 R]", Count=b"1", MediaBox=b"[0 0 100 100]"),
        4: obj(Type=b"/Page", Parent=b"3 0 R", Contents=b"5 0 R"),
        5: b"<< /Length " + str(len(содержимое)).encode() + b" >>\nstream\n" + содержимое + b"\nendstream",
    }
    for номер in sorted(тела):
        смещения[номер] = len(вывод)
        вывод += f"{номер} 0 obj\n".encode() + тела[номер] + b"\nendobj\n"
    смещение_xref = len(вывод)
    всего = 6
    # диапазоны: 0..1 и 3..4 (объект 2 отсутствует намеренно)
    записи = bytearray()
    записи += bytes([0]) + (0).to_bytes(4, "big") + (65535).to_bytes(2, "big")
    записи += bytes([1]) + смещения[1].to_bytes(4, "big") + (0).to_bytes(2, "big")
    for номер in (3, 4):
        записи += bytes([1]) + смещения[номер].to_bytes(4, "big") + (0).to_bytes(2, "big")
    записи += bytes([1]) + смещения[5].to_bytes(4, "big") + (0).to_bytes(2, "big")
    сжатые = zlib.compress(bytes(записи), 9)
    вывод += b"6 0 obj\n<< /Type /XRef /Size " + str(всего).encode()
    вывод += b" /Index [0 2 3 3] /W [1 4 2] /Root 1 0 R /Filter /FlateDecode /Length "
    вывод += str(len(сжатые)).encode() + b" >>\nstream\n" + сжатые + b"\nendstream\nendobj\n"
    вывод += b"startxref\n" + str(смещение_xref).encode() + b"\n%%EOF\n"
    return bytes(вывод)


def документ_битый_заголовок() -> bytes:
    """Файл без «%PDF-» в первых 1024 байтах - ветка PDF_ЗАГОЛОВОК_НЕВЕРЕН."""
    данные = bytearray(документ_классический())
    данные[0:5] = b"PDF-1"
    return bytes(данные)


def документ_поврежденный_xref() -> bytes:
    """Запись xref-таблицы с нечисловым смещением - ветка PDF_XREF_ПОВРЕЖДЕН."""
    данные = документ_классический()
    return re.sub(rb"(\d{10})( 00000 n )", rb"0x0y0z0000\2", данные, count=1)


def документ_обрезанный_поток() -> bytes:
    """Поток без маркера endstream - ветка PDF_ПОТОК_ОБРЕЗАН."""
    объекты = {
        1: obj(Type=b"/Catalog", Pages=b"2 0 R"),
        2: obj(Type=b"/Pages", Kids=b"[3 0 R]", Count=b"1", MediaBox=b"[0 0 100 100]"),
        3: obj(Type=b"/Page", Parent=b"2 0 R", Contents=b"4 0 R"),
        4: b"<< /Length 4096 >>\nstream\nBT (truncated) Tj ET",
    }
    return собрать_с_таблицей(объекты, корень=1, версия="1.4")


def документ_глубина() -> bytes:
    """Вложенность массивов больше лимита 64 - ветка PDF_ПРЕВЫШЕН_ЛИМИТ."""
    вложенность = b"[" * 70 + b"1" + b"]" * 70
    содержимое = b"BT (deep) Tj ET"
    объекты = {
        1: obj(Type=b"/Catalog", Pages=b"2 0 R", Extra=вложенность),
        2: obj(Type=b"/Pages", Kids=b"[3 0 R]", Count=b"1", MediaBox=b"[0 0 100 100]"),
        3: obj(Type=b"/Page", Parent=b"2 0 R", Contents=b"4 0 R"),
        4: b"<< /Length " + str(len(содержимое)).encode() + b" >>\nstream\n" + содержимое + b"\nendstream",
    }
    return собрать_с_таблицей(объекты, корень=1, версия="1.4")


def документ_dct() -> bytes:
    """Поток изображения с фильтром DCTDecode - ветка PDF_ФИЛЬТР_НЕПОДДЕРЖАН."""
    картинка = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
    объекты = {
        1: obj(Type=b"/Catalog", Pages=b"2 0 R"),
        2: obj(Type=b"/Pages", Kids=b"[3 0 R]", Count=b"1", MediaBox=b"[0 0 100 100]"),
        3: obj(
            Type=b"/Page",
            Parent=b"2 0 R",
            Contents=b"5 0 R",
            Resources=b"<< /XObject << /Im1 4 0 R >> >>",
        ),
        4: (
            b"<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray"
            b" /BitsPerComponent 8 /Filter /DCTDecode /Length "
            + str(len(картинка)).encode()
            + b" >>\nstream\n"
            + картинка
            + b"\nendstream"
        ),
        5: b"<< /Length 29 >>\nstream\nq 100 0 0 100 0 0 cm /Im1 Do Q\nendstream",
    }
    return собрать_с_таблицей(объекты, корень=1, версия="1.4")


def документ_циклы_xref() -> bytes:
    """XRef-поток, у которого /Prev указывает на него же - ветка PDF_ПРЕВЫШЕН_ЛИМИТ."""
    вывод = bytearray(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")
    смещения: dict[int, int] = {}
    for номер, тело in (
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 100 100] >>"),
        (3, b"<< /Type /Page /Parent 2 0 R >>"),
    ):
        смещения[номер] = len(вывод)
        вывод += f"{номер} 0 obj\n".encode() + тело + b"\nendobj\n"

    собственное = len(вывод)
    записи = bytearray()
    записи += bytes([0]) + (0).to_bytes(4, "big") + (65535).to_bytes(2, "big")
    for номер in (1, 2, 3):
        записи += bytes([1]) + смещения[номер].to_bytes(4, "big") + (0).to_bytes(2, "big")
    записи += bytes([1]) + собственное.to_bytes(4, "big") + (0).to_bytes(2, "big")
    сжатые = zlib.compress(bytes(записи), 9)
    вывод += b"4 0 obj\n<< /Type /XRef /Size 5 /W [1 4 2] /Root 1 0 R /Prev "
    вывод += str(собственное).encode() + b" /Filter /FlateDecode /Length "
    вывод += str(len(сжатые)).encode() + b" >>\nstream\n" + сжатые + b"\nendstream\nendobj\n"
    вывод += b"startxref\n" + str(собственное).encode() + b"\n%%EOF\n"
    return bytes(вывод)


def документ_битый_objstm() -> bytes:
    """Объектный поток с /First за пределами данных - ветка PDF_OBJSTM_ПОВРЕЖДЕН."""
    содержимое = поток_сжатый(b"BT (objstm) Tj ET")
    части = [
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 200 300] >>"),
        (3, b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R >>"),
    ]
    шапка = bytearray()
    тела = bytearray()
    for номер, тело in части:
        шапка += f"{номер} {len(тела)} ".encode()
        тела += тело + b" "
    данные_потока = bytes(шапка) + bytes(тела)
    сжатые = zlib.compress(данные_потока, 9)

    вывод = bytearray(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")
    смещения: dict[int, int] = {}
    смещения[4] = len(вывод)
    вывод += b"4 0 obj\n<< /Length " + str(len(содержимое)).encode() + b" /Filter /FlateDecode >>\nstream\n"
    вывод += содержимое + b"\nendstream\nendobj\n"
    смещения[5] = len(вывод)
    # /First намеренно указывает за пределы данных потока
    вывод += b"5 0 obj\n<< /Type /ObjStm /N 3 /First 10000"
    вывод += b" /Filter /FlateDecode /Length " + str(len(сжатые)).encode()
    вывод += b" >>\nstream\n" + сжатые + b"\nendstream\nendobj\n"
    смещение_xref = len(вывод)
    записи = bytearray()
    записи += bytes([0]) + (0).to_bytes(4, "big") + (65535).to_bytes(2, "big")
    for индекс in range(3):
        записи += bytes([2]) + (5).to_bytes(4, "big") + индекс.to_bytes(2, "big")
    записи += bytes([1]) + смещения[4].to_bytes(4, "big") + (0).to_bytes(2, "big")
    записи += bytes([1]) + смещения[5].to_bytes(4, "big") + (0).to_bytes(2, "big")
    записи += bytes([1]) + смещение_xref.to_bytes(4, "big") + (0).to_bytes(2, "big")
    сжатые_xref = zlib.compress(bytes(записи), 9)
    вывод += b"6 0 obj\n<< /Type /XRef /Size 7 /W [1 4 2] /Root 1 0 R"
    вывод += b" /Filter /FlateDecode /Length " + str(len(сжатые_xref)).encode()
    вывод += b" >>\nstream\n" + сжатые_xref + b"\nendstream\nendobj\n"
    вывод += b"startxref\n" + str(смещение_xref).encode() + b"\n%%EOF\n"
    return bytes(вывод)


КОРПУС = {
    "классический": документ_классический,
    "xref-поток": документ_xref_поток,
    "objstm": документ_objstm,
    "косвенный-length": документ_косвенный_length,
    "наследование": документ_наследование,
    "lzw": документ_lzw,
    "шифрование": документ_шифрованный,
    "битый-xref": документ_битый_xref,
    "index-диапазоны": документ_многодиапазонный_index,
    "битый-заголовок": документ_битый_заголовок,
    "поврежденный-xref": документ_поврежденный_xref,
    "обрезанный-поток": документ_обрезанный_поток,
    "глубина": документ_глубина,
    "циклы-xref": документ_циклы_xref,
    "dct": документ_dct,
    "битый-objstm": документ_битый_objstm,
}


ИМЕНА_BSL = {
    "битый-заголовок": "ДокументБитыйЗаголовок",
    "поврежденный-xref": "ДокументПоврежденныйXref",
    "обрезанный-поток": "ДокументОбрезанныйПоток",
    "глубина": "ДокументГлубина",
    "циклы-xref": "ДокументЦиклыXref",
    "dct": "ДокументDCT",
    "битый-objstm": "ДокументБитыйObjstm",
}


def литерал(данные: bytes) -> str:
    код = данные.hex().upper()
    куски = [код[i : i + 60] for i in range(0, len(код), 60)]
    return " + ".join(f'"{кусок}"' for кусок in куски)


def main(каталог: str, файл_bsl: str) -> None:
    путь = pathlib.Path(каталог)
    путь.mkdir(parents=True, exist_ok=True)
    собрано: dict[str, bytes] = {}
    for идентификатор, функция in КОРПУС.items():
        данные = функция()
        (путь / f"{идентификатор}.pdf").write_bytes(данные)
        собрано[идентификатор] = данные
        print(f"{идентификатор}: {len(данные)} байт")

    строки = []
    строки.append("#Область ТестыОбъектнойМодели")
    строки.append("")
    строки.append("// Синтетический корпус: вложения документов (этап 02).")
    строки.append("//")
    for идентификатор, данные in собрано.items():
        имя = ИМЕНА_BSL.get(идентификатор) or ("Документ" + идентификатор.replace("-", "").title().replace("-", ""))
        строки.append(f"// {идентификатор}.pdf, {len(данные)} байт.")
        строки.append(f"Функция {имя}() Экспорт")
        строки.append("\t")
        строки.append(f"\tВозврат ДанныеИзHex({литерал(данные)});")
        строки.append("\t")
        строки.append("КонецФункции")
        строки.append("")
    строки.append("#КонецОбласти")
    pathlib.Path(файл_bsl).write_text("\n".join(строки), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
