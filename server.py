"""Веб-сервер Football Analyzer: JSON API + статика из папки web.

Запуск в PyCharm: правой кнопкой по server.py -> Run 'server'.
Браузер откроется сам на http://127.0.0.1:8000
"""

import json
import os
import sys
import threading
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from analysis import DATASET_URL, FootballData

ROOT = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(ROOT, "web")
DATA_PATH = os.path.join(ROOT, "Matches.csv")
PORT = 8000

data = None  # заполняется в start()


def ensure_dataset():
    """Скачивает датасет, если Matches.csv ещё нет рядом с проектом."""
    if os.path.exists(DATA_PATH):
        return
    print("Matches.csv не найден — скачиваю датасет (~50 МБ)...")
    urllib.request.urlretrieve(DATASET_URL, DATA_PATH)
    print("Скачивание завершено.")


class ApiHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # без спама в консоль

    # ---------- служебные ----------
    def _json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _static(self, filename):
        path = os.path.join(WEB_DIR, filename)
        if not os.path.isfile(path):
            self._json({"error": "not found"}, 404)
            return
        types = {".html": "text/html; charset=utf-8",
                 ".css": "text/css; charset=utf-8",
                 ".js": "text/javascript; charset=utf-8"}
        ext = os.path.splitext(filename)[1]
        with open(path, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", types.get(ext, "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    # ---------- маршруты ----------
    def do_GET(self):
        parsed = urlparse(self.path)
        route = parsed.path
        params = parse_qs(parsed.query)

        if route.startswith("/api/"):
            self._api(route, params)
        elif route in ("/", "/index.html"):
            self._static("index.html")
        elif route == "/style.css":
            self._static("style.css")
        elif route == "/app.js":
            self._static("app.js")
        else:
            self._json({"error": "not found"}, 404)

    def _param(self, params, name, default=None):
        return (params.get(name) or [default])[0]

    def _api(self, route, params):
        try:
            if route == "/api/summary":
                self._json(data.summary())

            elif route == "/api/team":
                name = (self._param(params, "name") or "").strip()
                stats = data.team_stats(name)
                if stats is None:
                    self._json({"error": f"Команда '{name}' не найдена"}, 404)
                else:
                    self._json(stats)

            elif route == "/api/period":
                date_from = self._param(params, "from")
                date_to = self._param(params, "to")
                self._json(data.period_stats(date_from, date_to))

            elif route == "/api/elo":
                target = int(self._param(params, "target", "55")) / 100
                step = float(self._param(params, "step", "0.5"))
                res = data.elo_search(target, step)
                curve = data.elo_curve()
                self._json({"result": res, "curve": curve,
                            "target": target, "step": step})

            elif route == "/api/bootstrap":
                league = (self._param(params, "league") or "").strip() or None
                n_boot = int(self._param(params, "n", "1000"))
                n_boot = max(50, min(5000, n_boot))
                res = data.bootstrap(league, n_boot=n_boot)
                if res is None:
                    self._json({"error": "Лига не найдена"}, 404)
                else:
                    self._json(res)

            elif route == "/api/leagues":
                self._json({"top": data.leagues_top(15),
                            "all": data.leagues_all()})

            elif route == "/api/match":
                self._json({"matches": data.find_match(
                    self._param(params, "date"),
                    self._param(params, "home"),
                    self._param(params, "away"))})

            elif route == "/api/teams":
                self._json({"teams": data.teams_autocomplete(
                    self._param(params, "q", ""), limit=12)})

            else:
                self._json({"error": "unknown api route"}, 404)
        except Exception as exc:  # ошибка не должна ронять сервер
            self._json({"error": str(exc)}, 400)


def start():
    global data
    ensure_dataset()
    print("Загружаю данные (первый запуск может занять до минуты)...")
    data = FootballData(DATA_PATH)
    print(f"Загружено {len(data.matches)} матчей.")

    url = f"http://127.0.0.1:{PORT}"
    server = ThreadingHTTPServer(("127.0.0.1", PORT), ApiHandler)
    print(f"Веб-интерфейс доступен на {url} (Ctrl+C — остановить)")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")


if __name__ == "__main__":
    start()
