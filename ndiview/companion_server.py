"""
Companion HTTP server.

Bitfocus Companion integration – exposes a simple HTTP API so StreamDeck
buttons (via Companion's Generic HTTP module) can switch views.

Endpoints
---------
GET  /views                     -> JSON list of available view names
POST /switch?view=<name>        -> switch to view
POST /switch?index=<int>        -> switch by 0-based index
GET  /status                    -> current view name + source list
GET  /sources                   -> available NDI sources
POST /reconnect?source=<name>   -> force reconnect a source
"""

import json
import logging
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

logger = logging.getLogger(__name__)


class _Handler(BaseHTTPRequestHandler):
    window = None  # set by CompanionServer before serving
    settings = None

    def log_message(self, format, *args):
        logger.debug(f"Companion: {format % args}")

    def _send_json(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        qs = parse_qs(parsed.query)

        if path == "/views":
            views = _Handler.window.get_view_names() if _Handler.window else []
            self._send_json(200, {"views": views})

        elif path == "/status":
            w = _Handler.window
            if w:
                self._send_json(
                    200,
                    {
                        "current_view": w.current_view_name(),
                        "current_index": w.current_view_index(),
                        "views": w.get_view_names(),
                        "sources": w.ndi_manager.get_active_sources(),
                    },
                )
            else:
                self._send_json(503, {"error": "window not ready"})

        elif path == "/sources":
            w = _Handler.window
            sources = w.ndi_manager.get_available_sources() if w else []
            self._send_json(200, {"sources": sources})

        elif path == "/switch":
            self._handle_switch(qs)

        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        qs = parse_qs(parsed.query)

        if path == "/switch":
            self._handle_switch(qs)
        elif path == "/reconnect":
            name = qs.get("source", [None])[0]
            if name and _Handler.window:
                _Handler.window.ndi_manager.disconnect_source(name)
                _Handler.window.ndi_manager.connect_source(name)
                self._send_json(200, {"reconnecting": name})
            else:
                self._send_json(400, {"error": "source param required"})
        else:
            self._send_json(404, {"error": "not found"})

    def _handle_switch(self, qs):
        w = _Handler.window
        if not w:
            self._send_json(503, {"error": "window not ready"})
            return

        if "view" in qs:
            name = qs["view"][0]
            ok = w.switch_to_view_by_name(name)
            self._send_json(200 if ok else 404, {"switched": ok, "view": name})

        elif "index" in qs:
            try:
                idx = int(qs["index"][0])
            except ValueError:
                self._send_json(400, {"error": "invalid index"})
                return
            ok = w.switch_to_view_by_index(idx)
            self._send_json(200 if ok else 404, {"switched": ok, "index": idx})

        else:
            self._send_json(400, {"error": "view or index param required"})


class CompanionServer:
    def __init__(self, window, settings):
        _Handler.window = window
        _Handler.settings = settings
        self.settings = settings
        self._server = None

    def run(self):
        port = self.settings.get("companion_port", 8080)
        self._server = HTTPServer(("0.0.0.0", port), _Handler)
        logger.info(f"Companion server listening on :{port}")
        self._server.serve_forever()

    def stop(self):
        if self._server:
            self._server.shutdown()
