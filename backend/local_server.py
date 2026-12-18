"""Run the same Lambda code on your machine for development.

    python local_server.py          -> http://localhost:8000

Set OPENAI_API_KEY in your shell first if you want photo/rule extraction.
Without PLANS_TABLE, saved plans and guest finders are kept in memory.
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from app import handler  # noqa: E402


class Handler(BaseHTTPRequestHandler):
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def _handle(self, method):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode() if length else "{}"
        path, _, query = self.path.partition("?")
        event = {"rawPath": path, "rawQueryString": query, "body": body,
                 "requestContext": {"http": {"method": method}}}
        result = handler(event, None)
        self.send_response(result["statusCode"])
        self._cors()
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(result["body"].encode())

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")


if __name__ == "__main__":
    print("API running on http://localhost:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
