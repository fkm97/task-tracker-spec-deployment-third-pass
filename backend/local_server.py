"""
local_server.py — Local HTTP adapter for the Lambda handler.

Converts each HTTP request into an API Gateway HTTP API (v2) event, calls
lambda_function.lambda_handler and returns its response. Local use only.

Usage:
    python backend/local_server.py
"""

import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

try:
    import lambda_function
except KeyError as e:
    sys.exit(f"Missing required environment variable: {e.args[0]}")

HOST = "127.0.0.1"
PORT = 8000


def build_event(method, path, body):
    return {
        "version": "2.0",
        "rawPath": path.split("?", 1)[0],
        "requestContext": {"http": {"method": method}},
        "body": body,
    }


class Handler(BaseHTTPRequestHandler):
    def handle_request(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode("utf-8", "replace") if length else None

        result = lambda_function.lambda_handler(
            build_event(self.command, self.path, body), None
        )

        payload = (result.get("body") or "").encode("utf-8")
        self.send_response(result.get("statusCode", 200))
        for name, value in result.get("headers", {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PUT = do_DELETE = do_OPTIONS = handle_request


if __name__ == "__main__":
    print(f"Task Tracker API listening on http://{HOST}:{PORT}")
    try:
        HTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
