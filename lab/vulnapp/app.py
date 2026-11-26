#!/usr/bin/env python3
"""Deliberately vulnerable web application for the OwnRange lab.

Every weakness below is intentional and documented in ``lab/README.md``. The
application is small on purpose: it should be obvious in the oral exam how each
vulnerability is introduced, and how the scanner detects it.

Run:  python3 app.py --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import sqlite3
import subprocess
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "vulnapp.sqlite3")
FILES_DIR = os.path.join(HERE, "files")
JWT_SECRET = b"supersecret"

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY, name TEXT, description TEXT, price REAL
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY, username TEXT, password TEXT, email TEXT, role TEXT
);
"""

SEED = [
    ("INSERT INTO products (id, name, description, price) VALUES (1, 'Range sensor', 'Ultrasonic module', 12.5)"),
    ("INSERT INTO products (id, name, description, price) VALUES (2, 'Logic analyser', '8 channel, 24 MHz', 34.0)"),
    ("INSERT INTO products (id, name, description, price) VALUES (3, 'SDR dongle', 'RX 24 MHz - 1.7 GHz', 41.9)"),
    ("INSERT INTO users (id, username, password, email, role) VALUES (1, 'admin', 'admin', 'admin@range.local', 'admin')"),
    ("INSERT INTO users (id, username, password, email, role) VALUES (2, 'intern', 'intern', 'intern@range.local', 'user')"),
    ("INSERT INTO users (id, username, password, email, role) VALUES (3, 'ops', 'Summer2026!', 'ops@range.local', 'operator')"),
]

INDEX = """<!doctype html><html><head><title>Range Console</title>
<link rel="stylesheet" href="/static/style.css"></head><body>
<h1>Range Console</h1><p>Asset inventory for the test range.</p>
<ul>
<li><a href="/search?q=sensor">Search products</a></li>
<li><a href="/product?id=1">Product 1</a></li>
<li><a href="/download?file=report.txt">Download report</a></li>
<li><a href="/login">Login</a></li>
<li><a href="/admin">Admin</a></li>
<li><a href="/api/users/1">API: user 1</a></li>
<li><a href="/redirect?next=/">Continue</a></li>
<li><a href="/tools">Diagnostics</a></li>
</ul></body></html>"""

TOOLS = """<!doctype html><html><head><title>Diagnostics</title></head><body>
<h2>Reachability check</h2>
<form action="/api/ping" method="post">
  <label>Host <input type="text" name="host" value="127.0.0.1"></label>
  <button type="submit">Ping</button>
</form></body></html>"""


def init_db(path: str = DB_PATH) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.executescript(SCHEMA)
        if connection.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            for statement in SEED:
                connection.execute(statement)
            connection.commit()
    finally:
        connection.close()


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def make_token() -> str:
    header = b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = b64url(
        json.dumps(
            {"sub": "1", "user": "admin", "role": "admin", "exp": int(time.time()) + 3600},
            separators=(",", ":"),
        ).encode()
    )
    signing_input = ("%s.%s" % (header, payload)).encode()
    signature = b64url(hmac.new(JWT_SECRET, signing_input, hashlib.sha256).digest())
    return "%s.%s.%s" % (header, payload, signature)


def decode_token(token: str) -> Optional[dict]:
    """Intentionally accepts alg=none: the lab hall-mark of a weak verifier."""
    parts = token.split(".")
    if len(parts) != 3:
        return None
    try:
        header = json.loads(base64.urlsafe_b64decode(parts[0] + "=" * (-len(parts[0]) % 4)))
        payload = json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
    except (ValueError, TypeError):
        return None
    algorithm = header.get("alg", "")
    if algorithm == "none":
        return payload
    if algorithm == "HS256" and parts[2]:
        expected = b64url(hmac.new(JWT_SECRET, ("%s.%s" % (parts[0], parts[1])).encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(expected, parts[2]):
            return None
        return payload
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = "OwnRangeVulnApp/1.0"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    # -- plumbing ---------------------------------------------------------
    def log_message(self, fmt: str, *args) -> None:  # noqa: A003 - stdlib signature
        print("%s - %s" % (self.address_string(), fmt % args))

    def _send(self, status: int, body: str = "", content_type: str = "text/html; charset=utf-8", headers: Optional[Dict[str, str]] = None) -> None:
        payload = body.encode("utf-8", "replace")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def _json(self, status: int, payload: dict) -> None:
        self._send(status, json.dumps(payload), "application/json")

    def _body(self) -> Dict[str, str]:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        content_type = (self.headers.get("Content-Type") or "").lower()
        if "application/json" in content_type:
            try:
                parsed = json.loads(raw or b"{}")
                return {str(k): str(v) for k, v in parsed.items()}
            except (ValueError, AttributeError):
                return {}
        return {key: values[-1] for key, values in urllib.parse.parse_qs(raw.decode("utf-8", "replace")).items()}

    def _query(self) -> Dict[str, str]:
        parsed = urllib.parse.urlsplit(self.path)
        return {key: values[-1] for key, values in urllib.parse.parse_qs(parsed.query).items()}

    def _path(self) -> str:
        return urllib.parse.urlsplit(self.path).path

    def _db(self) -> sqlite3.Connection:
        connection = sqlite3.connect(DB_FILE)
        connection.row_factory = sqlite3.Row
        return connection

    # -- routes -----------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802 - stdlib signature
        path = self._path()
        query = self._query()
        if path == "/":
            self._send(200, INDEX, headers={"Set-Cookie": "session=%s; Path=/" % b64url(os.urandom(8))})
        elif path == "/search":
            term = query.get("q", "")
            # Vulnerable: the term is interpolated into HTML without escaping.
            self._send(200, "<html><body><h2>Results for %s</h2><p>3 products matched.</p></body></html>" % term)
        elif path == "/product":
            self._product(query.get("id", "1"))
        elif path == "/download":
            self._download(query.get("file", "report.txt"))
        elif path == "/login":
            self._send(200, """<html><body><h2>Sign in</h2>
<form action="/login" method="post">
<input type="text" name="username" placeholder="username">
<input type="password" name="password" placeholder="password">
<button type="submit">Sign in</button></form></body></html>""")
        elif path == "/dashboard":
            if "session=" not in (self.headers.get("Cookie") or ""):
                self._send(302, "", headers={"Location": "/login"})
            else:
                self._send(200, "<html><body><h2>Welcome, admin</h2><a href='/logout'>logout</a></body></html>")
        elif path == "/admin":
            self._admin()
        elif path == "/tools":
            self._send(200, TOOLS)
        elif path == "/health":
            self._json(200, {"status": "ok", "version": "1.0"})
        elif path == "/api/token":
            self._json(200, {"token": make_token(), "expires_in": 3600})
        elif path == "/api/profile":
            self._profile()
        elif path.startswith("/api/users/"):
            self._user(path.rsplit("/", 1)[-1])
        elif path.startswith("/static/"):
            self._static(path)
        elif path == "/redirect":
            target = query.get("next", "/")
            self._send(302, "", headers={"Location": target})
        else:
            self._send(404, "<html><body><h1>404</h1><p>Not found</p></body></html>")

    def do_POST(self) -> None:  # noqa: N802 - stdlib signature
        path = self._path()
        data = self._body()
        if path == "/login":
            self._login(data.get("username", ""), data.get("password", ""))
        elif path == "/api/ping":
            self._ping(data)
        else:
            self._send(404, "<html><body><h1>404</h1></body></html>")

    # -- handlers ---------------------------------------------------------
    def _product(self, identifier: str) -> None:
        # Vulnerable: string concatenation into SQL.
        sql = "SELECT id, name, description, price FROM products WHERE id = %s" % identifier
        try:
            with self._db() as connection:
                rows = connection.execute(sql).fetchall()
        except sqlite3.Error as exc:
            self._send(500, "<html><body><h1>Query failed</h1><pre>%s: %s</pre></body></html>" % (type(exc).__name__, exc))
            return
        if not rows:
            self._send(200, "<html><body><h2>Product search</h2><p>No rows.</p></body></html>")
            return
        body = "<html><body><h2>Product</h2><table>"
        for row in rows:
            body += "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % tuple(row)
        self._send(200, body + "</table></body></html>")

    def _download(self, filename: str) -> None:
        # Vulnerable: no canonicalisation and absolute paths are accepted.
        target = os.path.join(FILES_DIR, filename)
        try:
            with open(target, "r", encoding="utf-8", errors="replace") as handle:
                content = handle.read()
        except OSError as exc:
            self._send(404, "<html><body><h1>File not found</h1><pre>%s</pre></body></html>" % exc)
            return
        self._send(200, content, "text/plain; charset=utf-8")

    def _login(self, username: str, password: str) -> None:
        # Vulnerable: SQL injection in the login query, plaintext passwords.
        sql = "SELECT * FROM users WHERE username = '%s' AND password = '%s'" % (username, password)
        try:
            with self._db() as connection:
                row = connection.execute(sql).fetchone()
        except sqlite3.Error as exc:
            self._send(200, "<html><body><p>Invalid credentials</p><pre>%s</pre></body></html>" % exc)
            return
        if row:
            self._send(
                302,
                "<html><body>Redirecting</body></html>",
                headers={"Location": "/dashboard", "Set-Cookie": "session=%s; Path=/" % b64url(os.urandom(8))},
            )
        else:
            self._send(200, "<html><body><p>Invalid credentials</p></body></html>")

    def _admin(self) -> None:
        header = self.headers.get("Authorization") or ""
        if header.lower().startswith("basic "):
            try:
                decoded = base64.b64decode(header.split(None, 1)[1]).decode("utf-8")
                username, _, password = decoded.partition(":")
            except (ValueError, UnicodeDecodeError):
                username = password = ""
            if (username, password) == ("admin", "admin"):
                self._send(200, "<html><body><h2>Admin console</h2><p>Range configuration</p></body></html>")
                return
        self._send(
            401,
            "<html><body><h1>401</h1><p>Authentication required</p></body></html>",
            headers={"WWW-Authenticate": 'Basic realm="range-admin"'},
        )

    def _profile(self) -> None:
        header = self.headers.get("Authorization") or ""
        token = header.split(None, 1)[1] if header.lower().startswith("bearer ") else ""
        payload = decode_token(token)
        if not payload:
            self._json(401, {"error": "invalid token"})
            return
        self._json(200, {"user": payload})

    def _user(self, identifier: str) -> None:
        # Vulnerable: broken object level authorization, plus password hashes in the response.
        try:
            with self._db() as connection:
                row = connection.execute(
                    "SELECT id, username, email, role, password FROM users WHERE id = ?", (identifier,)
                ).fetchone()
        except sqlite3.Error:
            self._json(500, {"error": "database error"})
            return
        if not row:
            self._json(404, {"error": "not found"})
            return
        self._json(200, dict(row))

    def _ping(self, data: Dict[str, str]) -> None:
        if "host" not in data:
            self._json(400, {"error": "missing field: host"})
            return
        host = data["host"]
        # Vulnerable: shell=True with user input (command injection).
        try:
            completed = subprocess.run(
                "ping -c 1 -W 1 %s" % host,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=5,
            )
            output = completed.stdout.decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            output = "timeout"
        self._json(200, {"host": host, "output": output})

    def _static(self, path: str) -> None:
        name = path.rsplit("/", 1)[-1]
        target = os.path.join(HERE, "static", name)
        try:
            with open(target, "rb") as handle:
                payload = handle.read()
        except OSError:
            self._send(404, "not found")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/css; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


DB_FILE = DB_PATH


def create_server(host: str = "0.0.0.0", port: int = 8000, db_path: Optional[str] = None) -> ThreadingHTTPServer:
    global DB_FILE
    if db_path:
        DB_FILE = db_path
        init_db(db_path)
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="OwnRange deliberately vulnerable app")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default=DB_PATH)
    args = parser.parse_args()
    init_db(args.db)
    server = create_server(args.host, args.port, args.db)
    print("vulnapp listening on http://%s:%d (do not expose this outside the lab)" % (args.host, args.port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
