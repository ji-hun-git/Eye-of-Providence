"""The page, served to this computer only."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from anbu import places as finder
from anbu.check import Checker
from anbu.demo import PLACES as DEMO_PLACES
from anbu.demo import DemoChecker
from anbu.look import look
from anbu.store import Store
from anbu.view import payload
from anbu.world import World

WEB = Path(__file__).parent / "web"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/map.js": ("map.js", "text/javascript"), "/flood.js": ("flood.js", "text/javascript"), "/flood-worker.js": ("flood-worker.js", "text/javascript"), "/style.css": ("style.css", "text/css"), "/icon.svg": ("icon.svg", "image/svg+xml"),
         **{f"/vendor/{f}": (f"vendor/{f}", kind) for f, kind in (
             ("maplibre-gl.mjs", "text/javascript"), ("maplibre-gl-worker.mjs", "text/javascript"), ("maplibre-gl.css", "text/css"), ("PretendardVariable.woff2", "font/woff2"))}}
# The only other computers the page may talk to: they hold the ground, not your places.
TILES = "https://s3.amazonaws.com https://tiles.maps.eox.at https://gibs.earthdata.nasa.gov https://tiles.openfreemap.org"
CSP = f"default-src 'none'; script-src 'self'; worker-src 'self' blob:; style-src 'self'; font-src 'self'; img-src 'self' data: blob: {TILES}; connect-src 'self' {TILES}; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"


class Handler(BaseHTTPRequestHandler):
    store: Store
    checker: object
    world: World
    demo = False

    def log_message(self, *args):
        pass  # place names do not belong in a log

    def reply(self, status: int, body: bytes, kind: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind if kind.startswith("font/") else f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        try:
            self.end_headers()
            self.wfile.write(body)
        except ConnectionError:
            pass  # the page was closed or reloaded before the answer was ready

    def json(self, data, status: int = 200) -> None:
        self.reply(status, json.dumps(data, ensure_ascii=False).encode())

    def trusted(self, writing: bool = False) -> bool:
        """Other websites must not read or change the list through the browser."""
        port = self.server.server_address[1]
        if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        return not writing or self.headers.get("X-Anbu") == "1"  # forces a CORS preflight we never grant

    def do_GET(self):
        if not self.trusted():
            return self.json({"error": "forbidden"}, 403)
        url = urlsplit(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        lang = "en" if query.get("lang") == "en" else "ko"
        if url.path in FILES:
            name, kind = FILES[url.path]
            return self.reply(200, (WEB / name).read_bytes(), kind)
        if url.path == "/api/status":
            where = DEMO_PLACES if self.demo else self.store.places()
            return self.json(payload(self.checker.check(where), lang, datetime.now(timezone.utc), self.demo))
        if url.path.startswith("/api/world/") and (name := url.path.rsplit("/", 1)[1]) in World.LAYERS:
            return self.json(self.world.layer(name, lang))
        if url.path == "/api/look":
            try:
                lat, lon = round(float(query["lat"]), 3), round((float(query["lon"]) + 180) % 360 - 180, 3)
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):  # also false for nan
                    raise ValueError("latitude")
            except (KeyError, ValueError, OverflowError):
                return self.json({"error": "coordinates"}, 400)
            return self.json(look(self.world.checker, lat, lon, query.get("name", "")[:80], lang))
        if url.path == "/api/search":
            try:
                return self.json({"results": finder.search(query.get("q", "")[:80], lang)})
            except Exception as e:
                return self.json({"error": type(e).__name__}, 502)
        self.json({"error": "not found"}, 404)

    def do_POST(self):
        try:  # read it even to refuse it: closing on unread data can lose the answer
            size = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            size = 0
        body = self.rfile.read(min(max(size, 0), 65536))
        if not self.trusted(writing=True):
            return self.json({"error": "forbidden"}, 403)
        if self.demo:
            return self.json({"error": "demo"}, 409)
        if self.path != "/api/places":
            return self.json({"error": "not found"}, 404)
        try:
            if not 0 < size <= 4096:
                raise ValueError("size")
            data = json.loads(body)
            place = self.store.add(str(data.get("who") or ""), data["place"])
        except (ValueError, KeyError, TypeError) as e:
            return self.json({"error": str(e)}, 400)
        self.json({"id": place.id}, 201)

    def do_DELETE(self):
        if not self.trusted(writing=True):
            return self.json({"error": "forbidden"}, 403)
        if self.demo:
            return self.json({"error": "demo"}, 409)
        gone = self.path.startswith("/api/places/") and self.store.remove(self.path.rsplit("/", 1)[1])
        self.json({"removed": gone}, 200 if gone else 404)


def make(port: int = 8425, demo: bool = False, store: Store | None = None, checker=None) -> ThreadingHTTPServer:
    real = checker or Checker(patience=6)  # the demo makes up people, but its globe shows real data
    handler = type("Bound", (Handler,), {
        "store": store or Store(), "demo": demo, "checker": DemoChecker() if demo else real, "world": World(real)})
    return ThreadingHTTPServer(("127.0.0.1", port), handler)
