"""Мок-сервер LLM для стенда (Т-07.6).

Отвечает на POST /v1/chat/completions в формате OpenAI-совместимого API.
Сценарий - файл JSON с последовательностью ответов: каждый следующий запрос
получает следующий ответ, после исчерпания сценария повторяется последний.

Запуск:
    python сервер.py --порт 8099 --сценарий сценарии/успех.json

Формат сценария:
    {
      "ответы": [
        {"код": 200, "задержка": 0, "тело": {"choices": [...], "usage": {...}}},
        {"код": 500, "тело": {"error": "временный отказ"}}
      ]
    }
"""

import argparse
import io
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ПУТЬ_СЦЕНАРИЯ = None
ОТВЕТЫ = []
НОМЕР_ВЫЗОВА = 0
ЖУРНАЛ = ""


def прочитать_сценарий(путь):
    with io.open(путь, "r", encoding="utf-8-sig") as файл:
        данные = json.load(файл)
    ответы = данные.get("ответы") or []
    if not ответы:
        raise SystemExit("сценарий %s не содержит ответов" % путь)
    return ответы


def выбрать_ответ(тело, номер):
    """Возвращает ответ сценария для запроса.

    Запись с полем "еслиСодержит" выбирается, когда подстрока встречается в теле
    запроса: так один запуск сервера обслуживает несколько тестов. Без совпадения
    работают порядковые записи: каждая следующая, после исчерпания - последняя.
    """
    for ответ in ОТВЕТЫ:
        признак = ответ.get("еслиСодержит")
        if признак and признак in тело:
            return ответ
    порядковые = [ответ for ответ in ОТВЕТЫ if not ответ.get("еслиСодержит")]
    if not порядковые:
        return ОТВЕТЫ[min(номер, len(ОТВЕТЫ) - 1)]
    return порядковые[min(номер, len(порядковые) - 1)]


class Обработчик(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, формат, *аргументы):  # noqa: A002
        # Журнал сервера пишем в файл, чтобы не мешать выводу стенда.
        if ЖУРНАЛ:
            with io.open(ЖУРНАЛ, "a", encoding="utf-8") as файл:
                файл.write("%s %s\n" % (self.command, self.path))

    def do_GET(self):  # noqa: N802
        if self.path in ("/health", "/здоровье"):
            self.отправить(200, {"состояние": "работает", "вызовов": НОМЕР_ВЫЗОВА})
            return
        self.отправить(404, {"error": "маршрут не найден"})

    def do_POST(self):  # noqa: N802
        global НОМЕР_ВЫЗОВА
        длина = int(self.headers.get("Content-Length") or 0)
        тело = self.rfile.read(длина).decode("utf-8") if длина else ""

        if self.path not in ("/v1/chat/completions", "/chat/completions"):
            self.отправить(404, {"error": "маршрут не найден"})
            return

        ключ = self.headers.get("Authorization") or ""
        if not ключ.startswith("Bearer ") or not ключ[7:].strip():
            self.отправить(401, {"error": "нет ключа доступа"})
            return

        номер = НОМЕР_ВЫЗОВА
        НОМЕР_ВЫЗОВА += 1
        ответ = выбрать_ответ(тело, номер)

        задержка = ответ.get("задержка") or 0
        if задержка:
            time.sleep(задержка)

        self.отправить(ответ.get("код") or 200, ответ.get("тело") or {})

    def отправить(self, код, тело):
        данные = json.dumps(тело, ensure_ascii=False).encode("utf-8")
        self.send_response(код)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(данные)))
        self.end_headers()
        self.wfile.write(данные)


def main(argv=None):
    global ПУТЬ_СЦЕНАРИЯ, ОТВЕТЫ, ЖУРНАЛ
    разбор = argparse.ArgumentParser(description="мок-сервер LLM для стенда")
    разбор.add_argument("--порт", type=int, default=8099)
    разбор.add_argument("--сценарий", default=os.path.join("сценарии", "успех.json"))
    разбор.add_argument("--журнал", default="")
    аргументы = разбор.parse_args(argv)

    ПУТЬ_СЦЕНАРИЯ = аргументы.сценарий
    ОТВЕТЫ = прочитать_сценарий(ПУТЬ_СЦЕНАРИЯ)
    ЖУРНАЛ = аргументы.журнал

    адрес = ("127.0.0.1", аргументы.порт)
    сервер = ThreadingHTTPServer(адрес, Обработчик)
    сервер.daemon_threads = True
    print("мок-сервер LLM: http://127.0.0.1:%d, сценарий %s, ответов %d"
          % (аргументы.порт, ПУТЬ_СЦЕНАРИЯ, len(ОТВЕТЫ)), flush=True)

    поток = threading.Thread(target=сервер.serve_forever, daemon=True)
    поток.start()
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        сервер.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
