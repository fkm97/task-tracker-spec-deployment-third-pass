import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import HTTPServer
from unittest import mock

os.environ.setdefault("PG_HOST", "localhost")
os.environ.setdefault("PG_USER", "unused")
os.environ.setdefault("PG_PASSWORD", "unused")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import local_server  # noqa: E402


class BuildEventTests(unittest.TestCase):
    def test_event_shape(self):
        event = local_server.build_event("PUT", "/tasks/7?x=1", '{"status": "done"}')
        self.assertEqual(event["rawPath"], "/tasks/7")
        self.assertEqual(event["requestContext"]["http"]["method"], "PUT")
        self.assertEqual(event["body"], '{"status": "done"}')

    def test_binds_to_loopback(self):
        self.assertEqual(local_server.HOST, "127.0.0.1")


class QuietHandler(local_server.Handler):
    def log_message(self, *args):
        pass


class AdapterRoundTripTests(unittest.TestCase):
    def setUp(self):
        self.handler = mock.Mock(
            return_value={
                "statusCode": 201,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"ok": True}),
            }
        )
        patcher = mock.patch.object(
            local_server.lambda_function, "lambda_handler", self.handler
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        self.server = HTTPServer((local_server.HOST, 0), QuietHandler)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://{local_server.HOST}:{self.server.server_port}"

    def request(self, method, path, body=None):
        data = body.encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as res:
                return res.status, res.headers, res.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def test_request_is_translated_to_event(self):
        self.request("POST", "/tasks", '{"title": "A"}')
        event, context = self.handler.call_args.args
        self.assertEqual(event["rawPath"], "/tasks")
        self.assertEqual(event["requestContext"]["http"]["method"], "POST")
        self.assertEqual(event["body"], '{"title": "A"}')
        self.assertIsNone(context)

    def test_all_methods_reach_the_handler(self):
        for method in ("GET", "POST", "PUT", "DELETE", "OPTIONS"):
            self.request(method, "/tasks/1")
            event = self.handler.call_args.args[0]
            self.assertEqual(event["requestContext"]["http"]["method"], method)
            self.assertEqual(event["rawPath"], "/tasks/1")

    def test_response_is_translated(self):
        status, headers, body = self.request("GET", "/tasks")
        self.assertEqual(status, 201)
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertEqual(json.loads(body), {"ok": True})

    def test_error_status_is_passed_through(self):
        self.handler.return_value = {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": "title is required"}),
        }
        status, _, body = self.request("POST", "/tasks", "{}")
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body), {"error": "title is required"})


if __name__ == "__main__":
    unittest.main()
