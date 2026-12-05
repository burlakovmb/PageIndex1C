# -*- coding: utf-8 -*-
"""Сборщик синтетических PDF для тестов текстового слоя (этап 03).

Собирает семь файлов-фикстур в каталоге ``tests/corpus/текст``:

    синтетика-текст.pdf            - координаты глифов, TJ-зазор, невидимый
                                     текст (3 Tr), масштаб через cm;
    синтетика-поворот.pdf          - страница с /Rotate 90;
    синтетика-type0.pdf            - составной шрифт Type0 /Identity-H с /ToUnicode;
    синтетика-различия.pdf         - /Differences с именами глифов (AGL);
    синтетика-type3.pdf            - шрифт Type3 с /FontMatrix;
    синтетика-кодировки.pdf        - один байт под WinAnsi/MacRoman/Standard/PdfDoc;
    синтетика-масштаб-текста.pdf   - Tz, Ts, TL/T*, Tw и Tc.

Скрипт пишет только двоичные файлы (режим "wb"): переводы строк в сжатых
данных недопустимы. Смещения объектов и /Length потоков вычисляются при сборке
и затем повторно проверяются независимым разбором: если собранные байты хоть
чем-то не соответствуют записи в xref или длине потока, скрипт падает и файл
не записывается.

Запуск:

  python tools/synthetic/сборка_синтетики_текста.py [<каталог корпуса>]
"""

import os
import sys
import zlib

КАТАЛОГ = r"E:\git\PageIndex1C\ИндексацияСтраницДокументов\tests\corpus\текст"

# Уровень сжатия 9 - тот же, что в tools/golden-dump/генератор_корпуса.py
# (поток_сжатый): одинаковый вид DEFLATE-блоков во всех фикстурах корпуса.
УРОВЕНЬ_СЖАТИЯ = 9

# Коды 32..126, ширина 500/1000 em.
ШИРИНЫ_HELVETICA = " ".join(["500"] * 95)


def сжать(данные):
    """Сжимает данные в zlib-формате (RFC 1950) на уровне 9."""
    return zlib.compress(данные, УРОВЕНЬ_СЖАТИЯ)


def поток(данные, доп_словарь=b""):
    """Собирает объект потока с /Filter /FlateDecode.

    /Length - это длина сжатых данных: перевод строки перед endstream в
    длину не входит (ISO 32000-1, 7.3.8.1), поэтому он дописывается отдельно
    и не может испортить распаковку.
    """
    сжатые = сжать(данные)
    запись = (b"<< /Length " + str(len(сжатые)).encode() + b" /Filter /FlateDecode"
              + доп_словарь + b" >>\nstream\n" + сжатые + b"\nendstream")
    return запись, сжатые


def собрать_pdf(объекты, корень=1, версия=b"1.7"):
    """Собирает PDF с классической таблицей xref.

    Аргументы:
        объекты - список пар (номер, тело объекта); номера обязаны идти
                  подряд с 1, иначе запись в xref не совпадет с номером;
        корень  - номер объекта /Catalog;
        версия  - версия PDF.
    """
    номера = [номер for номер, _ in объекты]
    ожидаемые = list(range(1, len(номера) + 1))
    if номера != ожидаемые:
        raise SystemExit("Объекты должны идти подряд с 1: %r" % (номера,))

    вывод = bytearray()
    вывод += b"%PDF-" + версия + b"\n"
    # Двоичный маркер: четыре байта >= 128 в комментарии первой строки.
    вывод += b"%\xe2\xe3\xcf\xd3\n"

    смещения = {}
    for номер, тело in объекты:
        смещения[номер] = len(вывод)
        вывод += str(номер).encode() + b" 0 obj\n" + тело + b"\nendobj\n"

    всего = len(объекты)
    начало_xref = len(вывод)
    вывод += b"xref\n0 " + str(всего + 1).encode() + b"\n"
    вывод += b"0000000000 65535 f \n"
    for номер in range(1, всего + 1):
        запись = b"%010d 00000 n \n" % смещения[номер]
        if len(запись) != 20:
            raise SystemExit("Запись xref должна занимать 20 байт: %r" % (запись,))
        вывод += запись

    идентификатор = b"<0123456789ABCDEF0123456789ABCDEF>"
    вывод += (b"trailer\n<< /Size " + str(всего + 1).encode()
              + b" /Root " + str(корень).encode() + b" 0 R"
              + b" /ID [" + идентификатор + b" " + идентификатор + b"] >>\n")
    вывод += b"startxref\n" + str(начало_xref).encode() + b"\n%%EOF\n"

    return bytes(вывод)


def проверить_pdf(данные, имя):
    """Разбирает собранный PDF собственным кодом и возвращает потоки.

    Проверяется: заголовок, startxref, смещения xref, заголовки объектов по
    смещениям, /Length потоков и распаковка FlateDecode.
    """
    ошибки = []

    if not данные.startswith(b"%PDF-1."):
        ошибки.append("нет заголовка %PDF-1.x")
    # Текстовый режим записи превращает \n в \r\n и ломает и сжатые данные,
    # и смещения таблицы xref; служебные строки обязаны заканчиваться одним \n.
    for маркер in (b"%PDF-1.", b" 0 obj\n", b"\nendobj\n", b"\nxref\n", b"startxref\n"):
        if маркер not in данные:
            ошибки.append("нет ожидаемого маркера %r" % (маркер,))
    if not данные.endswith(b"\n%%EOF\n"):
        ошибки.append("нет завершающего маркера %%EOF")

    позиция = данные.rfind(b"startxref\n")
    if позиция < 0:
        raise SystemExit("%s: не найден startxref" % имя)
    начало_xref = int(данные[позиция + 10:].split(b"\n")[0])
    if данные[начало_xref:начало_xref + 4] != b"xref":
        ошибки.append("startxref не указывает на таблицу xref")

    разбор = данные[начало_xref:].split(b"\n")
    if разбор[0] != b"xref":
        raise SystemExit("%s: таблица xref не разобрана" % имя)
    первая, количество = разбор[1].split(b" ")
    if первая != b"0":
        ошибки.append("первый подраздел xref должен начинаться с 0")
    количество = int(количество)
    записи = разбор[2:2 + количество]
    if len(записи) != количество:
        raise SystemExit("%s: в xref не хватает записей" % имя)

    for индекс, запись in enumerate(записи):
        if len(запись) != 19:
            ошибки.append("запись xref %d не 20 байт: %r" % (индекс, запись))
            continue
        if индекс == 0:
            continue
        смещение = int(запись[:10])
        заголовок = b"%d 0 obj\n" % индекс
        if not данные.startswith(заголовок, смещение):
            ошибки.append("объект %d не по смещению xref" % индекс)

    # Потоки: /Length обязан совпасть с фактическими байтами до endstream.
    потоки = {}
    поиск = 0
    while True:
        начало = данные.find(b"stream\n", поиск)
        if начало < 0:
            break
        конец = данные.find(b"\nendstream", начало)
        if конец < 0:
            ошибки.append("у потока нет endstream")
            break
        шапка = данные.rfind(b" 0 obj\n", 0, начало)
        номер = int(данные[данные.rfind(b"\n", 0, шапка) + 1:шапка].split(b" ")[0])
        длина = int(данные[шапка:начало].split(b"/Length ")[1].split(b" ")[0])
        сжатые = данные[начало + 7:конец]
        if len(сжатые) != длина:
            ошибки.append("объект %d: /Length %d, фактически %d"
                          % (номер, длина, len(сжатые)))
        try:
            потоки[номер] = zlib.decompress(сжатые)
        except zlib.error as ошибка:
            ошибки.append("объект %d: поток не распакован (%s)" % (номер, ошибка))
        поиск = конец + 9

    if ошибки:
        raise SystemExit("%s:\n  " % имя + "\n  ".join(ошибки))

    return потоки


def шрифт_helvetica():
    """Возвращает тело простого шрифта Helvetica с /Widths."""
    return (b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica"
            b" /FirstChar 32 /LastChar 126 /Widths [" + ШИРИНЫ_HELVETICA.encode() + b"] >>")


def простой_шрифт(базовая_кодировка, первая, ширины, различия=None):
    """Возвращает тело простого шрифта с заданной кодировкой.

    Аргументы:
        базовая_кодировка - bytes - имя кодировки, например b"/WinAnsiEncoding";
        первая - int - код первого символа в /Widths;
        ширины - list[int] - ширины по кодам;
        различия - list[bytes] - имена глифов для /Differences либо None.
    """
    ширины_строка = " ".join(str(ширина) for ширина in ширины)
    последняя = первая + len(ширины) - 1
    кодировка = базовая_кодировка
    if различия:
        кодировка = (b"<< /Type /Encoding /BaseEncoding " + базовая_кодировка
                     + b" /Differences [" + str(первая).encode() + b" "
                     + b" ".join(различия) + b"] >>")
    return (b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica"
            b" /FirstChar " + str(первая).encode()
            + b" /LastChar " + str(последняя).encode()
            + b" /Widths [" + ширины_строка.encode() + b"]"
            + b" /Encoding " + кодировка + b" >>")


def документ_текст():
    """A4, Helvetica: координаты, TJ-зазор, невидимый текст, масштаб cm.

    Ожидания тестов:
        (AB)        - глиф A в (100, 700), кегль 10, ширина 5;
        (Hello) TJ  - спан с базлайном 600: зазор TJ дает текст "HelloW orld"
                      (сдвиг -300 делает разрыв больше порога, поэтому в тексте
                      появляется пробел);
        (Hidden)    - спан (100, 500) с признаком "Невидимый" (3 Tr);
        (Scaled)    - буква S в (100, 100) с кеглем 20 (cm 2 0 0 2);
        (Hello Stage 3) - отдельная строка на базлайне 640.

    Порядок строк важен: тест СинтетикаТекстаМасштабCM берет ПЕРВЫЙ глиф "S"
    в порядке потока содержимого, поэтому строка "Hello Stage 3" (в ней тоже
    есть "S") идет последней, после масштабированной. Режим 3 Tr снимается
    оператором 0 Tr сразу после невидимой строки, чтобы остальной текст
    оставался видимым.
    """
    содержимое = (
        b"BT /F1 10 Tf 1 0 0 1 100 700 Tm (AB) Tj ET\n"
        b"BT /F1 12 Tf 72 600 Td (Hello) Tj [(W) -300 (orld)] TJ ET\n"
        b"BT /F1 10 Tf 3 Tr 100 500 Td (Hidden) Tj 0 Tr ET\n"
        b"q 2 0 0 2 0 0 cm BT /F1 10 Tf 50 50 Td (Scaled) Tj ET Q\n"
        b"BT /F1 12 Tf 1 0 0 1 72 640 Tm (Hello Stage 3) Tj ET\n"
    )
    тело_потока, _ = поток(содержимое)
    return собрать_pdf([
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 595 842] >>"),
        (3, b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R"
            b" /Resources << /Font << /F1 5 0 R >> >> >>"),
        (4, тело_потока),
        (5, шрифт_helvetica()),
    ])


def документ_поворот():
    """Страница 200x100 с /Rotate 90: после поворота 100x200.

    Ожидания теста: Поворот 90, ширина 100, высота 200; глиф из (10, 20)
    переходит в (20, 190) и получает угол 90.
    """
    содержимое = b"BT /F1 10 Tf 1 0 0 1 10 20 Tm (AB) Tj ET\n"
    тело_потока, _ = поток(содержимое)
    return собрать_pdf([
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 200 100] >>"),
        (3, b"<< /Type /Page /Parent 2 0 R /Rotate 90 /Contents 4 0 R"
            b" /Resources << /Font << /F1 5 0 R >> >> >>"),
        (4, тело_потока),
        (5, шрифт_helvetica()),
    ])


def документ_type0():
    """A4, составной шрифт Type0 /Identity-H с /ToUnicode и /W.

    Ожидания теста: 4 глифа "ABCD"; ширины CID 1..3 = 500/600/700,
    X четвертого глифа = 100 + 5 + 6 + 7 = 118.
    """
    карта = (
        b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
        b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
        b"/CMapName /Adobe-Identity-UCS def\n/CMapType 2 def\n"
        b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
        b"2 beginbfchar\n<0001> <0041>\n<0002> <0042>\nendbfchar\n"
        b"1 beginbfrange\n<0003> <0004> <0043>\nendbfrange\n"
        b"endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n"
    )
    содержимое = b"BT /F1 10 Tf 1 0 0 1 100 700 Tm <0001000200030004> Tj ET\n"
    тело_содержимого, _ = поток(содержимое)
    тело_карты, _ = поток(карта)

    type0 = (b"<< /Type /Font /Subtype /Type0 /BaseFont /TestCID"
             b" /Encoding /Identity-H /DescendantFonts [7 0 R] /ToUnicode 6 0 R >>")
    потомок = (b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /TestCID"
               b" /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >>"
               b" /FontDescriptor 8 0 R /DW 1000 /W [1 [500 600] 3 4 700] >>")
    дескриптор = (b"<< /Type /FontDescriptor /FontName /TestCID /Flags 4"
                  b" /FontBBox [-200 -300 1200 900] /ItalicAngle 0"
                  b" /Ascent 750 /Descent -250 /CapHeight 700 /StemV 80 >>")

    return собрать_pdf([
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 595 842] >>"),
        (3, b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R"
            b" /Resources << /Font << /F1 5 0 R >> >> >>"),
        (4, тело_содержимого),
        (5, type0),
        (6, тело_карты),
        (7, потомок),
        (8, дескриптор),
    ])


def документ_различия():
    """A4, /Differences: коды 65..67 дают имена alpha/beta/gamma.

    Ожидания теста: три глифа с символами U+03B1, U+03B2, U+03B3 (AGL),
    первый в (200, 700), кегль 10.
    """
    содержимое = b"BT /F1 10 Tf 1 0 0 1 200 700 Tm (ABC) Tj ET\n"
    тело_потока, _ = поток(содержимое)
    шрифт = простой_шрифт(b"/WinAnsiEncoding", 65, [500, 500, 500],
                          [b"/alpha", b"/beta", b"/gamma"])
    return собрать_pdf([
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 595 842] >>"),
        (3, b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R"
            b" /Resources << /Font << /F1 5 0 R >> >> >>"),
        (4, тело_потока),
        (5, шрифт),
    ])


def документ_type3():
    """A4, шрифт Type3 с /FontMatrix 0.001 и /Differences [65 /alpha].

    Ожидания теста: один глиф с символом U+03B1 в (300, 700), кегль 10
    (FontMatrix 0.001 не меняет масштаб), ширина 10.
    """
    содержимое = b"BT /F1 10 Tf 1 0 0 1 300 700 Tm (A) Tj ET\n"
    тело_потока, _ = поток(содержимое)
    процедуры = b"/alpha { 0 0 1000 1000 re f }\n"
    тело_процедур, _ = поток(процедуры)
    шрифт = (b"<< /Type /Font /Subtype /Type3 /FontBBox [0 0 1000 1000]"
             b" /FontMatrix [0.001 0 0 0.001 0 0] /CharProcs 6 0 R"
             b" /Encoding << /Type /Encoding /Differences [65 /alpha] >>"
             b" /FirstChar 65 /LastChar 65 /Widths [1000]"
             b" /Resources << >> >>")
    return собрать_pdf([
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 595 842] >>"),
        (3, b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R"
            b" /Resources << /Font << /F1 5 0 R >> >> >>"),
        (4, тело_потока),
        (5, шрифт),
        (6, тело_процедур),
    ])


def документ_кодировки():
    """A4, один байт 0xB7 под четырьмя кодировками.

    Ожидания теста (макет «СтандартныеКодировки»):
        WinAnsiEncoding  - U+00B7 (periodcentered);
        MacRomanEncoding - U+2211 (summation);
        StandardEncoding - U+2022 (bullet);
        PdfDocEncoding   - U+00B7 (periodcentered).
    """
    содержимое = (
        b"BT /F1 10 Tf 1 0 0 1 100 700 Tm <B7> Tj ET\n"
        b"BT /F2 10 Tf 1 0 0 1 100 600 Tm <B7> Tj ET\n"
        b"BT /F3 10 Tf 1 0 0 1 100 500 Tm <B7> Tj ET\n"
        b"BT /F4 10 Tf 1 0 0 1 100 400 Tm <B7> Tj ET\n"
    )
    тело_потока, _ = поток(содержимое)
    return собрать_pdf([
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 595 842] >>"),
        (3, b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R"
            b" /Resources << /Font << /F1 5 0 R /F2 6 0 R /F3 7 0 R /F4 8 0 R >> >> >>"),
        (4, тело_потока),
        (5, простой_шрифт(b"/WinAnsiEncoding", 183, [500])),
        (6, простой_шрифт(b"/MacRomanEncoding", 183, [500])),
        (7, простой_шрифт(b"/StandardEncoding", 183, [500])),
        (8, простой_шрифт(b"/PdfDocEncoding", 183, [500])),
    ])


def документ_масштаб_текста():
    """A4, композиция Tz, Ts, TL/T* и Tw/Tc.

    Ожидания теста:
        Tz 200  - ширина A удваивается (10 вместо 5), глиф B в (110, 700);
        Ts 5    - базлайн A поднят до 605;
        TL 10 T* - вторая строка на 490 при первой на 500;
        Tw 20 Tc 5 - между двумя A появляется пробел.
    """
    # Tz, Ts, Tw и Tc - параметры состояния текста и переживают BT/ET,
    # поэтому после каждого блока они возвращаются к значениям по умолчанию:
    # иначе подъем Ts=5 сдвинул бы и последующие строки.
    содержимое = (
        b"BT /F1 10 Tf 200 Tz 1 0 0 1 100 700 Tm (AB) Tj 100 Tz ET\n"
        b"BT /F1 10 Tf 5 Ts 1 0 0 1 100 600 Tm (AB) Tj 0 Ts ET\n"
        b"BT /F1 10 Tf 10 TL 1 0 0 1 100 500 Tm (A) Tj T* (A) Tj ET\n"
        b"BT /F1 10 Tf 20 Tw 5 Tc 1 0 0 1 100 400 Tm (A A) Tj 0 Tw 0 Tc ET\n"
    )
    тело_потока, _ = поток(содержимое)
    return собрать_pdf([
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 595 842] >>"),
        (3, b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R"
            b" /Resources << /Font << /F1 5 0 R >> >> >>"),
        (4, тело_потока),
        (5, шрифт_helvetica()),
    ])


ДОКУМЕНТЫ = [
    ("синтетика-текст.pdf", документ_текст,
     {4: b"BT /F1 10 Tf 1 0 0 1 100 700 Tm (AB) Tj ET"}),
    ("синтетика-поворот.pdf", документ_поворот,
     {4: b"BT /F1 10 Tf 1 0 0 1 10 20 Tm (AB) Tj ET"}),
    ("синтетика-type0.pdf", документ_type0,
     {4: b"BT /F1 10 Tf 1 0 0 1 100 700 Tm <0001000200030004> Tj ET",
      6: b"begincmap"}),
    ("синтетика-различия.pdf", документ_различия,
     {4: b"(ABC) Tj", 5: b"/Differences [65 /alpha /beta /gamma]"}),
    ("синтетика-type3.pdf", документ_type3,
     {4: b"(A) Tj", 5: b"/Subtype /Type3", 6: b"/alpha"}),
    ("синтетика-кодировки.pdf", документ_кодировки,
     {4: b"<B7> Tj", 5: b"/WinAnsiEncoding", 6: b"/MacRomanEncoding",
      7: b"/StandardEncoding", 8: b"/PdfDocEncoding"}),
    ("синтетика-масштаб-текста.pdf", документ_масштаб_текста,
     {4: b"200 Tz", 5: b"/Helvetica"}),
]


def main():
    """Собирает все фикстуры и проверяет записанные байты."""
    sys.stdout.reconfigure(encoding="utf-8")
    каталог = sys.argv[1] if len(sys.argv) > 1 else КАТАЛОГ

    for имя, сборщик, ожидания in ДОКУМЕНТЫ:
        данные = сборщик()
        потоки = проверить_pdf(данные, имя)

        for номер, фрагмент in ожидания.items():
            # Словарные объекты лежат в файле без сжатия, потоки - в распаковке.
            в_потоке = потоки.get(номер) is not None and фрагмент in потоки[номер]
            if not в_потоке and фрагмент not in данные:
                raise SystemExit("%s: в объекте %d нет %r"
                                 % (имя, номер, фрагмент))

        путь = os.path.join(каталог, имя)
        # Только двоичный режим: иначе Windows превратит \n в \r\n и
        # испортит сжатые данные и смещения xref.
        with open(путь, "wb") as файл:
            файл.write(данные)

        # Контрольное чтение: байты на диске обязаны совпасть с собранными.
        with open(путь, "rb") as файл:
            с_диска = файл.read()
        if с_диска != данные:
            raise SystemExit("%s: файл на диске отличается от собранных байтов"
                             % имя)
        проверить_pdf(с_диска, имя + " (с диска)")

        print("%-32s %5d байт, объектов %d, потоков %d"
              % (имя, len(данные), len(данные.split(b" 0 obj")) - 1, len(потоки)))


if __name__ == "__main__":
    main()
