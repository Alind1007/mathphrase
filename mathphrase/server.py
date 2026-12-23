"""A small local web server: the playground, plus a JSON API for other languages."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import Any
from urllib.parse import parse_qs, urlsplit

from . import MathError, overview, read_text, speak, speak_ssml, to_braille, to_mathml

MAX_BODY = 1_000_000


def answer(path: str, data: dict[str, Any]) -> dict[str, Any]:
    """Compute an API reply; raises ``MathError`` or ``ValueError`` for bad input."""
    for key, value in data.items():
        if not isinstance(value, str):
            raise ValueError(f"{key} must be a string")
    lang = data.get("lang", "en")
    if path == "/api/read":
        if "text" not in data:
            raise ValueError("send the document in 'text'")
        style = data.get("style", "natural")
        return {"speech": read_text(data["text"], lang=lang, style=style)}
    if "latex" not in data:
        raise ValueError("send the equation in 'latex'")
    latex, source = data["latex"], data.get("source", "auto")
    result: dict[str, Any] = {
        "speech": speak(latex, lang=lang, style=data.get("style", "natural"), source=source),
        "overview": overview(latex, lang=lang, source=source),
        "ssml": speak_ssml(latex, lang=lang, source=source),
        "mathml": to_mathml(latex, lang=lang, source=source),
    }
    try:
        result["braille"] = to_braille(latex, source=source)
    except MathError:
        result["braille"] = None
    return result


class Handler(BaseHTTPRequestHandler):
    server_version = "mathphrase"
    sys_version = ""

    def reply(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def api(self, path: str, data: Any) -> None:
        try:
            if not isinstance(data, dict):
                raise ValueError("send a JSON object")
            status, result = 200, {"ok": True, **answer(path, data)}
        except MathError as error:
            status, result = 422, {"ok": False, "error": error.as_dict()}
        except ValueError as error:
            status, result = 400, {"ok": False, "error": {"message": str(error)}}
        self.reply(status, json.dumps(result, ensure_ascii=False).encode(), "application/json")

    def allowed(self) -> bool:
        """Only answer to local names, so a website cannot reach in by DNS rebinding."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        if getattr(self.server, "public", False) or host in ("localhost", "127.0.0.1", "::1"):
            return True
        self.reply(403, b"unknown host", "text/plain")
        return False

    def do_GET(self) -> None:
        if not self.allowed():
            return
        url = urlsplit(self.path)
        if url.path == "/":
            page = files("mathphrase") / "data" / "playground.html"
            self.reply(200, page.read_bytes(), "text/html")
        elif url.path in ("/api/speak", "/api/read"):
            query = parse_qs(url.query, keep_blank_values=True)
            self.api(url.path, {key: values[-1] for key, values in query.items()})
        else:
            self.reply(404, b"not found", "text/plain")

    do_HEAD = do_GET

    def do_POST(self) -> None:
        if not self.allowed():
            return
        path = urlsplit(self.path).path
        if path not in ("/api/speak", "/api/read"):
            self.reply(404, b"not found", "text/plain")
            return
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError:
            size = -1
        if not 0 <= size <= MAX_BODY:
            self.close_connection = True
            self.reply(413, b"body missing or too large", "text/plain")
            return
        try:
            data = json.loads(self.rfile.read(size))
        except (ValueError, RecursionError):
            data = None
        self.api(path, data)

    def log_message(self, *args: Any) -> None:
        """Stay quiet: requests may contain private text."""


def make_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), Handler)
    server.public = host not in ("127.0.0.1", "localhost", "::1")  # type: ignore[attr-defined]
    return server
