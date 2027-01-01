"""Loopback-only ANDXGAME server. Runtime data never lives in the web root."""
import contextlib
import fcntl
import hashlib
import hmac
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import signal
import shutil
import sqlite3
import threading
import time
import webbrowser

import renderer

WEB = Path(__file__).resolve().parent / "docs"
STATIC = {"index.html", "studio.css", "studio.js", "mark.svg", "eclipse.webp", "orbit.webp",
          "sunset.webp", "eclipse.mp4", "fonts/montserrat-latin-wght-normal.woff2",
          "fonts/montserrat-cyrillic-wght-normal.woff2", "neurofunk.html", "neurofunk.css",
          "neurofunk.js", "neurofunk-clip.json"}
HOME = Path.home() / ".andxgame"
PORT = 4387
LIMIT = 12 * 1024**2
MEDIA_BUDGET = 512 * 1024**2
BUSY = ("queued", "waiting", "running", "stopping")
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY, credential TEXT NOT NULL, approved INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL, updated REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS scenes (
    id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES projects ON DELETE CASCADE,
    position INTEGER NOT NULL, prompt TEXT DEFAULT '', style TEXT DEFAULT 'cinema',
    status TEXT DEFAULT 'draft', queued REAL, started REAL, error TEXT DEFAULT '',
    video TEXT DEFAULT '', rendered_prompt TEXT, rendered_style TEXT
);
"""


class RequestError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def uid():
    return secrets.token_hex(16)


def derive(password, record):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(record["salt"]),
                          n=record["n"], r=record["r"], p=record["p"],
                          dklen=len(bytes.fromhex(record["hash"])) if "hash" in record else 64,
                          maxmem=256 * 1024**2).hex()


def credential(username, password):
    record = dict(username=username, algorithm="scrypt", salt=secrets.token_hex(16),
                  n=32768, r=8, p=1)
    record["hash"] = derive(password, record)
    return record


def read_admin(home):
    path = home / "admin.json"
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise SystemExit("Нужен приватный ~/.andxgame/admin.json с правами 0600.")
    try:
        record = json.loads(path.read_text())
        if (record["algorithm"] != "scrypt" or not record["username"]
                or len(bytes.fromhex(record["hash"])) < 32 or not bytes.fromhex(record["salt"])
                or not all(isinstance(record[k], int) for k in ("n", "r", "p"))):
            raise ValueError
        return record
    except (ValueError, KeyError, TypeError):
        raise SystemExit("Проверьте формат локальной конфигурации администратора.") from None


def field(data, key, limit, required=True):
    value = data.get(key)
    if not isinstance(value, str) or len(value) > limit or "\x00" in value or (required and not value.strip()):
        raise RequestError("Проверьте заполнение полей.")
    return value


class Studio:
    def __init__(self, home):
        self.home = home.resolve()
        if self.home.is_relative_to(WEB.parent) or self.home.stat().st_mode & 0o077:
            raise SystemExit("Каталог данных должен быть приватным (0700) и вне репозитория.")
        self.admin = read_admin(home)
        self.name = self.admin["username"].lower()
        self.lockfile = (home / "worker.lock").open("a")
        try:
            fcntl.flock(self.lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Студия или предыдущий рендер уже запущены.") from None
        self.media = home / "media"
        self.media.mkdir(mode=0o700, exist_ok=True)
        # Only partial files owned by an interrupted studio job are safe to remove.
        for partial in self.media.glob("*.part.mp4"):
            if re.fullmatch(r"[a-f0-9]{32}\.part\.mp4", partial.name):
                partial.unlink(missing_ok=True)
        self.db = sqlite3.connect(home / "studio.sqlite", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
        self.lock = threading.RLock()
        self.sessions = {}
        self.attempts = []
        self.pending = threading.Event()
        self.stop = threading.Event()
        self.wake = threading.Event()
        with self.db:
            self.db.execute("""UPDATE scenes SET status='failed', error='Сервер остановлен. Повторите запуск.'
                               WHERE status IN ('queued','waiting','running','stopping')""")
        self.worker = threading.Thread(target=self.process, daemon=True)
        self.worker.start()

    def close(self):
        self.stop.set()
        self.wake.set()
        self.pending.set()
        self.worker.join()
        self.db.close()
        self.lockfile.close()

    def row(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def auth(self, action, data):
        now = time.monotonic()
        self.attempts = [at for at in self.attempts if at > now - 60]
        if len(self.attempts) >= 12:
            raise RequestError("Слишком много попыток. Подождите минуту.", 429)
        self.attempts.append(now)
        name = field(data, "username", 40).strip().lower()
        password = field(data, "password", 256)
        account = self.row("SELECT * FROM users WHERE username=?", name)
        if action == "register":
            if not re.fullmatch(r"[a-z0-9_][a-z0-9_.-]{2,39}", name) or len(password) < 10:
                raise RequestError("Логин — от 3 латинских букв или цифр. Пароль — от 10 символов.")
            if account or name == self.name:
                raise RequestError("Этот логин занят.", 409)
            renderer.check_space(self.home)
            self.db.execute("INSERT INTO users(username,credential) VALUES (?,?)",
                            (name, json.dumps(credential(name, password))))
            return None
        record = self.admin if name == self.name or not account else json.loads(account["credential"])
        if not hmac.compare_digest(derive(password, record), record["hash"]) or (name != self.name and not account):
            raise RequestError("Неверный логин или пароль.", 401)
        if name != self.name and not account["approved"]:
            raise RequestError("Заявка на рассмотрении. Дождитесь одобрения администратора.", 403)
        self.attempts.pop()
        token = secrets.token_urlsafe(32)
        self.sessions[token] = (name, now + 12 * 3600)
        return token

    def current(self, token):
        if token in self.sessions:
            name, expires = self.sessions[token]
            if expires > time.monotonic():
                return name
            self.sessions.pop(token)
        return None

    def project(self, name, project):
        if not self.row("SELECT id FROM projects WHERE owner=? AND id=?", name, project):
            raise RequestError("Проект не найден.", 404)

    def scene(self, name, scene):
        row = self.row("""SELECT scenes.* FROM scenes JOIN projects ON project=projects.id
                          WHERE owner=? AND scenes.id=?""", name, scene)
        if not row:
            raise RequestError("Сцена не найдена.", 404)
        return row

    def state(self, name):
        if not name:
            return {"user": None}
        projects = []
        for project in self.db.execute("SELECT id,title FROM projects WHERE owner=? ORDER BY updated DESC", (name,)):
            scenes = []
            for row in self.db.execute("SELECT * FROM scenes WHERE project=? ORDER BY position", (project["id"],)):
                scene = dict(row)
                if scene["status"] == "queued":
                    scene["place"] = self.row("SELECT count(*) FROM scenes WHERE status='queued' AND queued<=?",
                                              scene["queued"])[0]
                scenes.append(scene)
            projects.append(dict(project, scenes=scenes))
        requests = []
        if name == self.name:
            requests = [r[0] for r in self.db.execute("SELECT username FROM users WHERE approved=0")]
        return dict(user=name, admin=name == self.name, requests=requests, projects=projects,
                    ready=renderer.ready(), now=time.time(),
                    free=round(shutil.disk_usage(self.home).free / renderer.GIB, 2),
                    minimum=renderer.MIN_RENDER_FREE, mediaMB=round(self.usage()/1024**2, 1),
                    maxMB=MEDIA_BUDGET//1024**2)

    def usage(self):
        return sum(f.stat().st_size for f in self.media.iterdir()
                   if f.is_file() and not f.name.endswith(".part.mp4"))

    def reserve(self, size):
        if self.usage() + size > MEDIA_BUDGET:
            raise RequestError("Хранилище студии заполнено. Скачайте результаты и удалите лишние сцены.", 409)

    def upload(self, name, project, raw):
        self.project(name, project)
        count, pos = self.row("SELECT count(*),coalesce(max(position),0) FROM scenes WHERE project=?", project)
        if count >= 10:
            raise RequestError("В проекте уже 10 фото. Удалите сцену или создайте проект.", 409)
        renderer.check_space(self.home)
        self.reserve(1024**2 + renderer.MAX_VIDEO)
        scene = uid()
        path = self.media / (scene + ".png")
        try:
            renderer.prepare(raw, path)
            self.db.execute("INSERT INTO scenes(id,project,position) VALUES(?,?,?)", (scene, project, pos+1))
            self.touch(project)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return scene

    def touch(self, project):
        self.db.execute("UPDATE projects SET updated=? WHERE id=?", (time.time(), project))

    def change(self, name, action, data):
        if action in ("approve", "reject"):
            if name != self.name:
                raise RequestError("Только для администратора.", 403)
            query = "UPDATE users SET approved=1" if action == "approve" else "DELETE FROM users"
            self.db.execute(query + " WHERE username=? AND approved=0", (field(data, "username", 40),))
            return
        if action == "create":
            renderer.check_space(self.home)
            project = uid()
            self.db.execute("INSERT INTO projects VALUES(?,?,?,?)",
                            (project, name, field(data, "title", 60).strip(), time.time()))
            return project
        key = field(data, "id", 32)
        if action in ("rename", "deleteProject"):
            self.project(name, key)
            if action == "rename":
                self.db.execute("UPDATE projects SET title=? WHERE id=?", (field(data, "title", 60).strip(), key))
                self.touch(key)
            else:
                rows = self.db.execute("SELECT * FROM scenes WHERE project=?", (key,)).fetchall()
                if any(r["status"] in BUSY for r in rows):
                    raise RequestError("Сначала остановите генерацию в проекте.", 409)
                self.db.execute("DELETE FROM projects WHERE id=?", (key,))
                self.discard(rows)
            return
        row = self.scene(name, key)
        project = row["project"]
        self.touch(project)
        if action == "cancel":
            if row["status"] in BUSY:
                status = "cancelled" if row["status"] == "queued" else "stopping"
                self.db.execute("UPDATE scenes SET status=? WHERE id=?", (status, key))
                self.wake.set()
            return
        if row["status"] in BUSY:
            raise RequestError("Сцена уже в работе.", 409)
        if action == "delete":
            self.db.execute("DELETE FROM scenes WHERE id=?", (key,))
            self.discard([row])
        elif action == "move":
            direction = data.get("direction")
            if direction not in (-1, 1):
                raise RequestError("Укажите направление.")
            order = [r[0] for r in self.db.execute("SELECT id FROM scenes WHERE project=? ORDER BY position", (project,))]
            a = order.index(key)
            b = a + int(direction)
            if 0 <= b < len(order):
                order[a], order[b] = order[b], order[a]
                self.db.executemany("UPDATE scenes SET position=? WHERE id=?", enumerate(order, 1))
        elif action in ("save", "generate"):
            prompt = field(data, "prompt", 1800, required=action == "generate")
            style = field(data, "style", 20)
            if style not in renderer.STYLES:
                raise RequestError("Выберите стиль из списка.")
            if action == "generate":
                if not renderer.ready():
                    raise RequestError("Проверьте локальную установку LTX и Gemma.", 503)
                self.reserve(renderer.MAX_VIDEO)
                renderer.check_space(self.home)
                self.db.execute("""UPDATE scenes SET status='queued', queued=?, started=NULL, error=''
                                   WHERE id=?""", (time.time(), key))
                self.pending.set()
            self.db.execute("UPDATE scenes SET prompt=?,style=? WHERE id=?", (prompt, style, key))
        else:
            raise RequestError("Неизвестная команда.", 404)

    def discard(self, rows):
        self.db.commit()
        for row in rows:
            for ext in (".png", ".mp4"):
                (self.media / (row["id"] + ext)).unlink(missing_ok=True)

    def cancelled(self, key):
        with self.lock:
            return self.stop.is_set() or self.row("SELECT status FROM scenes WHERE id=?", key)[0] == "stopping"

    def await_space(self, key):
        # macOS can keep swap allocated for minutes after a completed generation.
        deadline = time.monotonic() + 1800
        while not self.cancelled(key):
            try:
                renderer.check_space(self.home, renderer.MIN_RENDER_FREE - 12)
            except renderer.RenderError:
                if time.monotonic() >= deadline:
                    raise
                self.wake.wait(5)
                self.wake.clear()
                continue
            with self.lock, self.db:
                if self.cancelled(key):
                    break
                self.reserve(renderer.MAX_VIDEO)
                self.db.execute("UPDATE scenes SET status='running', started=? WHERE id=?", (time.time(), key))
                return
        raise renderer.RenderError("Генерация остановлена.")

    def process(self):
        while not self.stop.is_set():
            self.pending.wait()
            if self.stop.is_set():
                break
            with self.lock, self.db:
                row = self.row("SELECT * FROM scenes WHERE status='queued' ORDER BY queued LIMIT 1")
                if not row:
                    self.pending.clear()
                    continue
                key = row["id"]
                self.db.execute("UPDATE scenes SET status='waiting' WHERE id=?", (key,))
            temp = self.media / (key + ".part.mp4")
            try:
                self.await_space(key)
                renderer.render(self.media / (key + ".png"), temp, row["prompt"], row["style"],
                                lambda: self.cancelled(key), self.lockfile.fileno())
                with self.lock, self.db:
                    if self.cancelled(key):
                        raise renderer.RenderError("Генерация остановлена.")
                    temp.replace(self.media / (key + ".mp4"))
                    self.db.execute("""UPDATE scenes SET status='done',video=?,rendered_prompt=prompt,
                                      rendered_style=style WHERE id=?""", (uid(), key))
            except Exception as error:
                message = str(error) if isinstance(error, (renderer.RenderError, RequestError)) else "Ошибка запуска LTX. Проверьте установку."
                with self.lock, self.db:
                    status = "cancelled" if self.cancelled(key) else "failed"
                    self.db.execute("UPDATE scenes SET status=?,error=? WHERE id=?", (status, message, key))
            finally:
                temp.unlink(missing_ok=True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def send(self, body, mime="application/json", status=200, cookie=None):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        extra = {}
        if mime == "video/mp4":
            extra["Accept-Ranges"] = "bytes"
            match = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
            if match:
                size = len(data)
                start = int(match[1])
                end = min(int(match[2] or size-1), size-1)
                if start > end:
                    raise RequestError("Неверный диапазон.", 416)
                data = data[start:end+1]
                extra["Content-Range"] = f"bytes {start}-{end}/{size}"
                status = 206
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        if cookie is not None:
            extra["Set-Cookie"] = f"andx_session={cookie}; HttpOnly; SameSite=Strict; Path=/; Max-Age={43200 if cookie else 0}"
        for key, value in extra.items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def dispatch(self):
        host = f"127.0.0.1:{self.server.server_port}"
        cross_site = self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site")
        landing = self.path == "/" and self.command == "GET"
        if self.headers.get("Host") != host or (cross_site and not landing):
            raise RequestError("Откройте студию по локальному адресу.", 403)
        path = self.path.partition("?")[0]
        post = self.command == "POST"
        if not post:
            filename = "index.html" if path == "/" else path[1:]
            if filename in STATIC:
                content = (WEB / filename).read_bytes()
                if filename == "index.html":
                    content = content.replace(b'data-mode="demo"', b'data-mode="local"')
                return self.send(content, mimetypes.guess_type(filename)[0] or "application/octet-stream")
        data = {}
        if post:
            if self.headers.get("Origin") != "http://" + host or self.headers.get("X-Studio") != "1":
                raise RequestError("Неверный источник запроса.", 403)
            length = int(self.headers.get("Content-Length", 0))
            upload = path.startswith("/api/upload/")
            if not 0 < length <= (LIMIT if upload else 16384):
                raise RequestError("Размер фото не должен превышать 12 МБ." if upload else "Неверный размер.", 413)
            raw = self.rfile.read(length)
            if not upload:
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise RequestError("Ожидается объект JSON.")
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        token = cookies["andx_session"].value if "andx_session" in cookies else ""
        app = self.server.studio
        cookie = None
        mime = "application/json"
        with app.lock, app.db:
            name = app.current(token)
            if path == "/api/state" and not post:
                result = app.state(name)
            elif post and path in ("/api/login", "/api/register"):
                cookie = app.auth(path[5:], data)
                if cookie:
                    app.sessions.pop(token, None)
                result = {"ok": True}
            elif post and path == "/api/logout":
                app.sessions.pop(token, None)
                result, cookie = {"ok": True}, ""
            elif not name:
                raise RequestError("Войдите в студию.", 401)
            elif post and path.startswith("/api/"):
                key = app.upload(name, path[12:], raw) if upload else app.change(name, path[5:], data)
                result = {"id": key}
            elif not post and (match := re.fullmatch(r"/media/([a-f0-9]{32})\.(mp4|png)", path)):
                scene = app.scene(name, match[1])
                if match[2] == "mp4" and not scene["video"]:
                    raise RequestError("Видео ещё не готово.", 404)
                result = (app.media / path[7:]).read_bytes()
                mime = "video/mp4" if match[2] == "mp4" else "image/png"
            else:
                raise RequestError("Не найдено.", 404)
        self.send(result, mime, cookie=cookie)

    def handle_request(self):
        try:
            self.dispatch()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return
        except (RequestError, renderer.RenderError) as error:
            self.send({"error": str(error)}, status=getattr(error, "status", 400))
        except (ValueError, UnicodeError, RecursionError):
            self.send({"error": "Проверьте формат запроса."}, status=400)
        except FileNotFoundError:
            self.send({"error": "Файл не найден."}, status=404)
        except Exception:
            self.send({"error": "Ошибка сервера. Проверьте конфигурацию и место на диске."}, status=500)

    do_GET = do_HEAD = do_POST = handle_request


class LocalServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        # Never log requests, cookies or authentication material.
        pass


def serve(home=HOME, port=PORT, launch=False):
    os.umask(0o077)
    with LocalServer(("127.0.0.1", port), Handler) as http, contextlib.closing(Studio(home)) as app:
        http.studio = app
        url = f"http://127.0.0.1:{http.server_port}/"
        print(f"ANDXGAME  {url}   •   Ctrl+C для остановки", flush=True)
        if launch:
            webbrowser.open(url)
        signal.signal(signal.SIGTERM, signal.default_int_handler)
        with contextlib.suppress(KeyboardInterrupt):
            http.serve_forever()


if __name__ == "__main__":
    import sys
    serve(launch="--open" in sys.argv)
