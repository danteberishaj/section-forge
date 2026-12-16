"""Serve a static export (app/out) on localhost the way a static host would, for review and the QA gate."""

from __future__ import annotations

import contextlib
import functools
import gzip
import http.server
import io
import os
import socket
import threading
from pathlib import Path


class _Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript",
                      ".css": "text/css", ".woff2": "font/woff2", ".svg": "image/svg+xml", ".webp": "image/webp", ".avif": "image/avif",
                      ".txt": "text/plain"}

    COMPRESS = (".html", ".js", ".mjs", ".css", ".json", ".svg", ".txt")

    def send_head(self):
        """gzip text like a static host / CDN would (otherwise Lighthouse measures an uncompressed site)."""
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            path = os.path.join(path, "index.html")
        if "gzip" not in self.headers.get("Accept-Encoding", "") or not path.endswith(self.COMPRESS) or not os.path.isfile(path):
            return super().send_head()
        if os.path.isdir(self.translate_path(self.path)) and not self.path.split("?")[0].endswith("/"):
            return super().send_head()  # let the base class redirect to the trailing slash
        with open(path, "rb") as f:
            body = gzip.compress(f.read(), compresslevel=6)
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Encoding", "gzip")
        self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        return io.BytesIO(body)

    def end_headers(self):
        # what a CDN would send for hashed assets; keeps Lighthouse's cache audit honest
        if "/_next/static/" in self.path:
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        super().end_headers()

    def log_message(self, *a):  # quiet
        pass


class _Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):  # browsers drop keep-alive sockets; that's not an error
        import sys
        if isinstance(sys.exc_info()[1], (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def serve(out_dir: Path, port: int | None = None):
    """Yield the base URL of a threaded static server over out_dir."""
    out_dir = Path(out_dir)
    if not (out_dir / "index.html").exists():
        raise FileNotFoundError(f"{out_dir} has no index.html: run `sf build site` (next build) first")
    port = port or _free_port()
    httpd = _Server(("127.0.0.1", port), functools.partial(_Handler, directory=str(out_dir)))
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{port}/"
    finally:
        httpd.shutdown()
        httpd.server_close()
