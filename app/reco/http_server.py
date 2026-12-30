"""TCP HTTP transport built on the standard library server.

Routing is a small explicit table. Business behavior arrives through
injected callbacks supplied by the service module, which imports the
discovery pipeline lazily on each call, so the transport always runs
the current core implementation. Responses are canonical JSON.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .errors import NotFoundError, error_payload
from .health import health_http_status
from .presenter import present_health
from .serialization import dumps_canonical, loads_object


def flatten_params(query_string):
    parsed = parse_qs(query_string, keep_blank_values=True)
    return {key: values[0] if values else "" for key, values in parsed.items()}


def route_table():
    return [
        ("GET", "/health"),
        ("GET", "/search"),
        ("GET", "/recommend"),
        ("GET", "/discover"),
        ("GET", "/items/<id>"),
        ("POST", "/events"),
    ]


def make_handler(callbacks):
    """Build a request handler class bound to service callbacks."""

    class RecoHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "RecoService/3.0"

        def log_message(self, format, *args):
            pass

        def _send_json(self, status, payload):
            body = dumps_canonical(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _dispatch(self, method):
            parsed = urlparse(self.path)
            params = flatten_params(parsed.query)
            path = parsed.path.rstrip("/") or "/"
            try:
                callbacks["rate_check"](self.client_address[0])
                if method == "GET" and path == "/health":
                    health = callbacks["health"]()
                    self._send_json(health_http_status(health),
                                    present_health(health))
                elif method == "GET" and path == "/search":
                    self._send_json(200, callbacks["search"](params))
                elif method == "GET" and path == "/recommend":
                    self._send_json(200, callbacks["recommend"](params))
                elif method == "GET" and path == "/discover":
                    self._send_json(200, callbacks["discover"](params))
                elif method == "GET" and path.startswith("/items/"):
                    item_id = path[len("/items/"):]
                    self._send_json(200, callbacks["item"](item_id))
                elif method == "POST" and path == "/events":
                    length = int(self.headers.get("Content-Length") or 0)
                    raw = self.rfile.read(length) if length > 0 else b"{}"
                    self._send_json(200, callbacks["event"](loads_object(raw)))
                else:
                    raise NotFoundError("unknown route: %s %s" % (method, path))
            except Exception as exc:
                status, payload = error_payload(exc)
                self._send_json(status, payload)

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

    return RecoHandler


def build_server(host, port, callbacks):
    """Create a ThreadingHTTPServer ready to serve on a TCP port."""
    handler = make_handler(callbacks)
    server = ThreadingHTTPServer((host, int(port)), handler)
    server.daemon_threads = True
    return server


def serve_forever(host, port, callbacks):
    server = build_server(host, port, callbacks)
    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        server.server_close()
    return 0


def contract_document():
    return {"routes": [{"method": m, "path": p} for m, p in route_table()],
            "content_type": "application/json",
            "encoding": json.dumps({"ok": True})}
