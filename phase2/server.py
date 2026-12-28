"""Read-only loopback viewer. Never bind to a public interface."""

import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .analysis import browse, choices, page, stats, thread
from .archive import connect, pack, private

HERE = Path(__file__).parent


def document(bundle=None):
    html = (HERE / "view.html").read_text(encoding="utf8")
    js = (HERE / "view.js").read_text(encoding="utf8")
    css = (HERE / "view.css").read_text(encoding="utf8")
    return (
        html.replace("/*CSS*/", css)
        .replace("/*JS*/", js)
        .replace(
            "/*BUNDLE*/null",
            pack(bundle).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"),
        )
    )


def mobile(db, path, opts=None):
    with private(path).open("x", encoding="utf8") as f:
        f.write(
            document(
                dict(
                    config={k: v for k, v in choices(db).items() if k != "options"},
                    summary=stats(db, opts or {}),
                )
            )
        )


def create(folder, port):
    token = secrets.token_urlsafe(24)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, body, mime="application/json", status=200):
            b = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
            self.end_headers()
            self.wfile.write(b)

        def allowed(self):
            return (
                self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"
                and self.path == "/" + token
            )

        def do_GET(self):
            if not self.allowed():
                return self.send("{}", status=404)
            self.send(document(), "text/html")

        def do_POST(self):
            if (
                not self.allowed()
                or self.headers.get("Origin") != "http://" + self.headers["Host"]
                or self.headers.get("Content-Type") != "application/json"
            ):
                return self.send("{}", status=403)
            try:
                n = int(self.headers["Content-Length"])
                if not 0 < n <= 32000:
                    raise ValueError()
                req = json.loads(self.rfile.read(n))
                fn = {
                    "config": lambda db, o: choices(db),
                    "summary": lambda db, o: stats(db, o, True),
                    "page": page,
                    "thread": thread,
                    "nodes": browse,
                }[req["op"]]
                db = connect(folder)
                try:
                    data = fn(db, req.get("opts", {}))
                finally:
                    db.close()
            except Exception:
                return self.send("{}", status=400)
            self.send(pack(data))

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    return server, f"http://127.0.0.1:{server.server_port}/{token}"


def results(path, groups):
    with private(path).open("x", encoding="utf8") as f:
        f.write(document(dict(results=groups)))
