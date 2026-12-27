"""Local-only workspaces. All writes are transactional and revision checked."""

import json, os, re, secrets, sqlite3, time, threading, webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from contextlib import closing
from .nomination import require, key


def parse(text):
    def pairs(values):
        d = dict(values)
        require(len(d) == len(values), "Duplicate JSON fields")
        return d

    value = json.loads(text, object_pairs_hook=pairs)
    encode(value)
    return value


def encode(data):
    return json.dumps(data, allow_nan=False, separators=(",", ":"))


class Store:
    def __init__(self, path):
        path = Path(path).expanduser()
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = path / "projects.sqlite"
        with closing(self.db()) as db:
            db.execute(
                "create table if not exists projects (id text primary key,title text,rev integer,updated integer,data text)"
            )
        self.path.chmod(0o600)

    def db(self):
        return sqlite3.connect(self.path, timeout=5, isolation_level=None)

    def listing(self):
        with closing(self.db()) as db:
            return [
                dict(id=i, title=t, rev=r, updated=u)
                for i, t, r, u in db.execute(
                    "select id,title,rev,updated from projects order by updated desc"
                )
            ]

    def get(self, i):
        with closing(self.db()) as db:
            row = db.execute(
                "select title,rev,data from projects where id=?", (i,)
            ).fetchone()
            require(row, "Unknown project")
            return dict(id=i, title=row[0], rev=row[1], data=parse(row[2]))

    def save(self, title, data, i=None, rev=None):
        key(title)
        now = int(time.time())
        with closing(self.db()) as db:
            if rev is None:
                i = i or secrets.token_hex(16)
                db.execute(
                    "insert into projects values(?,?,1,?,?)",
                    (i, title, now, encode(data)),
                )
                rev = 0
            else:
                self.write(db, i, title, data, rev, now)
        return dict(id=i, title=title, rev=rev + 1, data=data)

    def write(self, db, i, title, data, rev, now):
        require(
            db.execute(
                "update projects set data=?,rev=rev+1,title=?,updated=? where id=? and rev=?",
                (encode(data), title, now, i, rev),
            ).rowcount,
            "Another tab saved this project. Reopen or save as a copy.",
        )

    def delete(self, i, rev):
        with closing(self.db()) as db:
            require(
                db.execute(
                    "delete from projects where id=? and rev=?", (i, rev)
                ).rowcount,
                "Refresh before removing this version",
            )


def server(app, port=0):
    token = secrets.token_urlsafe(32)
    assets = Path(__file__).parent / "web"

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(30)

        def log_message(self, *args):
            pass

        def reply(self, status, data, mime="application/json"):
            b = data if isinstance(data, bytes) else encode(data).encode()
            self.send_response(status)
            for k, v in {
                "Content-Type": mime,
                "Content-Length": str(len(b)),
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'; connect-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
                "X-Frame-Options": "DENY",
            }.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(b)

        def host(self):
            return self.headers.get("Host") == self.server.address

        def do_GET(self):
            types = {
                "/": "text/html; charset=utf-8",
                "/app.js": "text/javascript",
                "/style.css": "text/css",
            }
            if not self.host() or self.path not in types:
                return self.reply(404, {})
            self.reply(
                200,
                (
                    assets / ("index.html" if self.path == "/" else self.path[1:])
                ).read_bytes(),
                types[self.path],
            )

        def do_POST(self):
            if not (
                self.host()
                and self.path == "/api"
                and self.headers.get("Origin") == "http://" + self.server.address
                and self.headers.get("Content-Type") == "application/json"
                and secrets.compare_digest(
                    self.headers.get("X-Session", "").encode(), token.encode()
                )
            ):
                return self.reply(403, {"error": "Reopen the launch link."})
            try:
                n = int(self.headers.get("Content-Length", "0"))
                require(0 < n <= 16000000, "Use an input under 16 MB")
                request = parse(self.rfile.read(n))
                result = app.action(request)
            except (sqlite3.Error, OSError):
                return self.reply(
                    409,
                    {
                        "error": "Storage or connection unavailable. Check permissions, free space and project version."
                    },
                )
            except (
                ValueError,
                TypeError,
                KeyError,
                IndexError,
                AttributeError,
                OverflowError,
                RecursionError,
                ArithmeticError,
            ) as e:
                return self.reply(
                    400,
                    {
                        "error": (
                            str(e)[:200]
                            if type(e) == ValueError
                            else "Invalid input. Check field names, types and evidence version."
                        )
                    },
                )
            self.reply(200, result)

    try:
        http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError as e:
        raise ValueError(
            "Local port unavailable. Choose another --port or omit it."
        ) from e
    http.address = "127.0.0.1:" + str(http.server_port)
    http.url = "http://" + http.address + "/#" + token
    return http


def launch(app, port, quiet):
    http = server(app, port)
    print("Private launch URL (do not share):", http.url, flush=True)
    if not quiet:
        threading.Timer(0.25, lambda: webbrowser.open(http.url)).start()
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        http.server_close()


class Source:
    """Operator-chosen endpoint, never a URL supplied by an imported document."""

    def __init__(self, url):
        from urllib.parse import urlsplit

        parsed = urlsplit(url)
        require(
            parsed.hostname
            and not (
                parsed.username or parsed.password or parsed.query or parsed.fragment
            )
            and (
                parsed.scheme == "https"
                or (parsed.scheme == "http" and parsed.hostname == "127.0.0.1")
            ),
            "Use HTTPS or local loopback HTTP without credentials or query parameters",
        )
        self.url = url.rstrip("/")

    def call(self, path, payload=None, timeout=15):
        from urllib.request import (
            build_opener,
            Request,
            HTTPRedirectHandler,
            ProxyHandler,
        )

        class Direct(HTTPRedirectHandler):
            def redirect_request(self, *args):
                return None

        headers = {"Content-Type": "application/json"}
        if os.getenv("ROUTING_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["ROUTING_TOKEN"]
        try:
            req = Request(
                self.url + "/" + path,
                data=None if payload is None else encode(payload).encode(),
                headers=headers,
            )
            with build_opener(ProxyHandler({}), Direct()).open(
                req, timeout=timeout
            ) as f:
                raw = f.read(16000001)
                if len(raw) > 16000000:
                    raise ValueError()
                return parse(raw)
        except Exception:
            raise ValueError(
                "Source unavailable or denied. Check credentials, scope and connectivity."
            ) from None
