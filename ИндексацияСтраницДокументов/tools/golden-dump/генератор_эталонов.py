"""Генератор золотых эталонов PDF-ядра (этап 00, ФТ-00.1) для этапа 02.

Читает корпус PDF независимым референсом (pypdf) и пишет в tests/golden/<id>/:
  objects.json            объектная модель: объекты по номерам, значения, ссылки,
                          дерево страниц с унаследованными свойствами, trailer;
  streams/<n>_<g>.bin     поток в том виде, как он лежит в файле (сырые байты);
  streams/<n>_<g>.zlib    поток после применения фильтров (распакованный);
  docstats.json           сводка по документу (страницы, шифрование, фильтры).

Плюс tests/golden/manifest.json со схемой, перечнем документов и допусками.

Детерминизм (ФТ-00.2): порядок ключей отсортирован, числа — в repr-форме Python
для вещественных, байтовые строки — hex, меток времени в дампах нет.

Запуск:
  python tools/golden-dump/генератор_эталонов.py --корпус <каталог PDF> [--только id]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

from pypdf import PdfReader
from pypdf.generic import (
    ArrayObject,
    BooleanObject,
    ByteStringObject,
    DictionaryObject,
    FloatObject,
    IndirectObject,
    NameObject,
    NullObject,
    NumberObject,
    StreamObject,
    TextStringObject,
)

SCHEMA_VERSION = 1
ПРЕДЕЛ_ОБЪЕКТОВ = 5_000_000

# Корпус эталона: id документа -> имя файла в каталоге корпуса.
КОРПУС: dict[str, str] = {
    "2023-annual-report": "2023-annual-report.pdf",
    "2023-annual-report-truncated": "2023-annual-report-truncated.pdf",
    "attention-residuals": "attention-residuals.pdf",
    "earthmover": "earthmover.pdf",
    "four-lectures": "four-lectures.pdf",
    "prml": "PRML.pdf",
    "q1-fy25-earnings": "q1-fy25-earnings.pdf",
    "regulation-best-interest-interpretive": "Regulation Best Interest_Interpretive release.pdf",
    "regulation-best-interest-proposed": "Regulation Best Interest_proposed rule.pdf",
}

# Огр-00.4: полные дампы корпуса весят ~255 МБ (PRML — 232 МБ), поэтому в git
# кладём подмножество: ограничение по числу потоков и по суммарному объёму
# распакованных байт на документ. Состав подмножества фиксируется в манифесте.
ЛИМИТЫ_ПОТОКОВ: dict[str, int] = {
    "prml": 20,
    "2023-annual-report": 120,
    "2023-annual-report-truncated": 120,
    "regulation-best-interest-proposed": 120,
}
ЛИМИТ_БАЙТ_ПО_УМОЛЧАНИЮ = 6 * 1024 * 1024
ЛИМИТЫ_БАЙТ: dict[str, int] = {
    "prml": 10 * 1024 * 1024,
}


def _строка_json(значение: bytes) -> str:
    """Байты -> hex-строка вида <deadbeef> для стабильного сравнения."""
    return "<" + значение.hex() + ">"


def _число_json(значение):
    if isinstance(значение, (FloatObject, float)):
        return {"float": repr(float(значение))}
    return int(значение)


def _значение_json(obj, ссылки: set[int], глубина: int = 0):
    """Переводит объект pypdf в JSON-совместимую форму (ссылки — {"ref": [n, g]})."""
    if глубина > 64:
        return {"error": "PDF_ГЛУБИНА_ВЛОЖЕННОСТИ"}

    if obj is None or isinstance(obj, NullObject):
        return None
    if isinstance(obj, IndirectObject):
        номер = int(obj.idnum)
        ссылки.add(номер)
        return {"ref": [номер, int(obj.generation)]}
    if isinstance(obj, StreamObject):
        словарь = {str(ключ): _значение_json(значение, ссылки, глубина + 1) for ключ, значение in obj.items()}
        return {"stream": словарь}
    if isinstance(obj, DictionaryObject):
        return {str(ключ): _значение_json(значение, ссылки, глубина + 1) for ключ, значение in obj.items()}
    if isinstance(obj, ArrayObject):
        return [_значение_json(элемент, ссылки, глубина + 1) for элемент in obj]
    if isinstance(obj, NameObject):
        имя = str(obj)
        return имя if имя.startswith("/") else "/" + имя
    if isinstance(obj, BooleanObject):
        # BooleanObject не определяет __bool__, поэтому bool(obj) всегда True:
        # значение берётся из obj.value.
        return bool(obj.value)
    if isinstance(obj, (NumberObject, FloatObject, int, float)):
        return _число_json(obj)
    if isinstance(obj, ByteStringObject):
        return _строка_json(bytes(obj))
    if isinstance(obj, TextStringObject):
        return str(obj)
    return {"unknown": type(obj).__name__}


def _обойти_объекты(reader: PdfReader) -> tuple[dict, dict, list[dict]]:
    """Обходит граф объектов от trailer: (trailer, объекты, потоки)."""
    ссылки: set[int] = set()
    trailer = {str(ключ): _значение_json(значение, ссылки) for ключ, значение in reader.trailer.items()}

    объекты: dict[str, object] = {}
    потоки: list[dict] = []
    очередь = sorted(ссылки)
    в_очереди = set(очередь)

    while очередь:
        номер = очередь.pop(0)
        в_очереди.discard(номер)
        if len(объекты) >= ПРЕДЕЛ_ОБЪЕКТОВ:
            break
        try:
            obj = reader.get_object(IndirectObject(номер, 0, reader))
        except Exception as ошибка:  # noqa: BLE001 - повреждение фиксируем как аномалию
            объекты[str(номер)] = {"error": str(ошибка)}
            continue

        новые: set[int] = set()
        if isinstance(obj, StreamObject):
            словарь = {str(ключ): _значение_json(значение, новые) for ключ, значение in obj.items()}
            объекты[str(номер)] = {"stream": словарь}
            потоки.append(_описать_поток(номер, obj, словарь))
        else:
            объекты[str(номер)] = {"value": _значение_json(obj, новые)}

        for следующий in sorted(новые):
            if str(следующий) not in объекты and следующий not in в_очереди:
                очередь.append(следующий)
                в_очереди.add(следующий)

    return trailer, объекты, потоки


def _описать_поток(номер: int, obj: StreamObject, словарь: dict) -> dict:
    """Собирает описание одного потока: фильтры, сырые и распакованные байты."""
    фильтры = словарь.get("/Filter")
    if isinstance(фильтры, str):
        фильтры = [фильтры]
    elif isinstance(фильтры, list):
        фильтры = [значение for значение in фильтры if isinstance(значение, str)]
    else:
        фильтры = []

    try:
        распакованный = obj.get_data()
        ошибка = None
    except Exception as исключение:  # noqa: BLE001
        распакованный = b""
        ошибка = str(исключение)

    сырые = bytes(getattr(obj, "_data", b""))
    return {
        "num": номер,
        "generation": int(getattr(obj, "generation", 0) or 0),
        "filters": фильтры,
        "decode_parms": словарь.get("/DecodeParms"),
        "type": словарь.get("/Type"),
        "subtype": словарь.get("/Subtype"),
        "raw": сырые,
        "decoded": распакованный,
        "error": ошибка,
    }


def _дерево_страниц(reader: PdfReader) -> list[dict]:
    """Дерево страниц с унаследованными свойствами (порядок /Kids)."""
    страницы = []
    for индекс, страница in enumerate(reader.pages):
        содержимое = страница.get("/Contents")
        номера_содержимого: list[list[int]] = []
        if isinstance(содержимое, IndirectObject):
            номера_содержимого = [[int(содержимое.idnum), int(содержимое.generation)]]
        elif isinstance(содержимое, ArrayObject):
            for элемент in содержимое:
                if isinstance(элемент, IndirectObject):
                    номера_содержимого.append([int(элемент.idnum), int(элемент.generation)])

        def _прямоугольник(ключ: str):
            значение = страница.get(ключ)
            if значение is None:
                return None
            try:
                return [_число_json(часть) for часть in значение]
            except Exception:  # noqa: BLE001
                return None

        страницы.append(
            {
                "index": индекс,
                "mediabox": _прямоугольник("/MediaBox"),
                "cropbox": _прямоугольник("/CropBox"),
                "rotate": int(страница.get("/Rotate", 0) or 0),
                "contents": номера_содержимого,
            }
        )
    return страницы


def _сводка_фильтров(потоки: list[dict]) -> dict:
    фильтры: dict[str, int] = {}
    предикторы: dict[str, int] = {}
    for поток in потоки:
        for фильтр in поток["filters"]:
            фильтры[фильтр] = фильтры.get(фильтр, 0) + 1
        параметры = поток["decode_parms"]
        if isinstance(параметры, dict):
            предиктор = параметры.get("/Predictor")
            if isinstance(предиктор, int):
                ключ = str(int(предиктор))
                предикторы[ключ] = предикторы.get(ключ, 0) + 1
    return {"filters": dict(sorted(фильтры.items())), "predictors": dict(sorted(предикторы.items()))}


def _шифрование(reader: PdfReader) -> dict:
    шифр = reader.trailer.get("/Encrypt")
    if шифр is None:
        return {"encrypted": False}
    try:
        словарь = шифр.get_object()
        return {
            "encrypted": True,
            "filter": str(словарь.get("/Filter", "")),
            "v": _значение_json(словарь.get("/V"), set()),
            "r": _значение_json(словарь.get("/R"), set()),
            "cf": _значение_json(словарь.get("/CF"), set()),
            "length": _значение_json(словарь.get("/Length"), set()),
        }
    except Exception as ошибка:  # noqa: BLE001
        return {"encrypted": True, "error": str(ошибка)}


def _заголовок(pdf_path: Path) -> str:
    with pdf_path.open("rb") as файл:
        return файл.read(16).decode("latin-1", "replace").strip()


def выгрузить_документ(pdf_path: Path, каталог: Path, лимит_потоков: int | None) -> dict:
    """Пишет эталон одного документа, возвращает сводку для манифеста."""
    reader = PdfReader(str(pdf_path), strict=False)
    trailer, объекты, потоки = _обойти_объекты(reader)

    каталог.mkdir(parents=True, exist_ok=True)
    каталог_потоков = каталог / "streams"
    if каталог_потоков.exists():
        shutil.rmtree(каталог_потоков)
    каталог_потоков.mkdir(parents=True)

    годные = [поток for поток in потоки if поток["error"] is None]
    предел_байт = ЛИМИТЫ_БАЙТ.get(каталог.name, ЛИМИТ_БАЙТ_ПО_УМОЛЧАНИЮ)
    для_дампа = []
    накоплено = 0
    for поток in годные:
        if лимит_потоков and len(для_дампа) >= лимит_потоков:
            break
        размер = len(поток["decoded"])
        if накоплено + размер > предел_байт:
            continue
        для_дампа.append(поток)
        накоплено += размер

    описание_потоков = []
    for поток in для_дампа:
        имя = f"{поток['num']}_{поток['generation']}"
        (каталог_потоков / f"{имя}.bin").write_bytes(поток["raw"])
        (каталог_потоков / f"{имя}.zlib").write_bytes(поток["decoded"])
        описание_потоков.append(
            {
                "num": поток["num"],
                "generation": поток["generation"],
                "filters": поток["filters"],
                "type": поток["type"],
                "subtype": поток["subtype"],
                "raw_len": len(поток["raw"]),
                "decoded_len": len(поток["decoded"]),
                "raw_sha256": hashlib.sha256(поток["raw"]).hexdigest(),
                "decoded_sha256": hashlib.sha256(поток["decoded"]).hexdigest(),
            }
        )

    страницы = _дерево_страниц(reader)
    модель = {
        "schema_version": SCHEMA_VERSION,
        "objects": объекты,
        "trailer": trailer,
        "pages": страницы,
        "page_count": len(страницы),
        "streams": описание_потоков,
        "encryption": _шифрование(reader),
        "limits": {"dump_streams": лимит_потоков, "byte_limit": предел_байт, "total_streams": len(потоки)},
    }
    (каталог / "objects.json").write_text(
        json.dumps(модель, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8"
    )

    сводка = _сводка_фильтров(потоки)
    статистика = {
        "schema_version": SCHEMA_VERSION,
        "file": pdf_path.name,
        "size": pdf_path.stat().st_size,
        "header": _заголовок(pdf_path),
        "pages": len(страницы),
        "objects": len(объекты),
        "streams_total": len(потоки),
        "streams_dumped": len(для_дампа),
        "stream_errors": sorted(поток["num"] for поток in потоки if поток["error"]),
        "filters": сводка["filters"],
        "predictors": сводка["predictors"],
        "encryption": _шифрование(reader),
        "decoded_bytes": sum(len(поток["decoded"]) for поток in годные),
    }
    (каталог / "docstats.json").write_text(
        json.dumps(статистика, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8"
    )
    return статистика


def main(argv: list[str]) -> int:
    разбор = argparse.ArgumentParser(description="Генератор золотых эталонов PDF-ядра")
    разбор.add_argument("--корпус", required=True, type=Path, help="каталог с PDF корпуса")
    разбор.add_argument("--куда", type=Path, default=None, help="каталог эталонов (tests/golden)")
    разбор.add_argument("--только", default=None, help="id одного документа")
    аргументы = разбор.parse_args(argv)

    куда = аргументы.куда or Path(__file__).resolve().parents[2] / "tests" / "golden"
    куда.mkdir(parents=True, exist_ok=True)

    документы = []
    for идентификатор, имя in sorted(КОРПУС.items()):
        if аргументы.только and аргументы.только != идентификатор:
            continue
        pdf_path = аргументы.корпус / имя
        if not pdf_path.exists():
            print(f"[пропуск] нет файла {pdf_path}", file=sys.stderr)
            continue
        сводка = выгрузить_документ(pdf_path, куда / идентификатор, ЛИМИТЫ_ПОТОКОВ.get(идентификатор))
        print(
            f"{идентификатор}: страниц={сводка['pages']} объектов={сводка['objects']} "
            f"потоков={сводка['streams_dumped']}/{сводка['streams_total']} "
            f"распаковано={сводка['decoded_bytes']}"
        )
        документы.append({"id": идентификатор, **сводка})

    манифест = {
        "schema_version": SCHEMA_VERSION,
        "generator": "tools/golden-dump/генератор_эталонов.py",
        "reference": "pypdf",
        "documents": документы,
        "phases": ["objects", "streams", "docstats"],
        "tolerances": {
            "floats": "repr(значение) из Python; сравнение как строк",
            "strings": "hex-форма <...> для байтовых строк",
            "order": "ключи отсортированы, объекты по возрастанию номера",
        },
    }
    (куда / "manifest.json").write_text(
        json.dumps(манифест, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8"
    )
    print(f"манифест: {куда / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
