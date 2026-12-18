import json
import os
import sys
import unittest
from datetime import datetime, timezone
from unittest import mock

os.environ.setdefault("PG_HOST", "localhost")
os.environ.setdefault("PG_USER", "unused")
os.environ.setdefault("PG_PASSWORD", "unused")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import lambda_function  # noqa: E402

CREATED = datetime(2026, 1, 1, tzinfo=timezone.utc)
ROW = [1, "Write tests", "", "medium", "todo", CREATED]


def make_event(method, path, body=None):
    if body is not None and not isinstance(body, str):
        body = json.dumps(body)
    return {
        "rawPath": path,
        "requestContext": {"http": {"method": method}},
        "body": body,
    }


class HandlerTestCase(unittest.TestCase):
    def setUp(self):
        self.conn = mock.MagicMock()
        patcher = mock.patch.object(
            lambda_function, "get_connection", return_value=self.conn
        )
        self.get_connection = patcher.start()
        self.addCleanup(patcher.stop)
        lambda_function._TABLE_READY = True

    def call(self, method, path, body=None):
        result = lambda_function.lambda_handler(make_event(method, path, body), None)
        return result["statusCode"], json.loads(result["body"] or "null")

    def last_sql(self):
        return self.conn.run.call_args


class CrudTests(HandlerTestCase):
    def test_list_tasks(self):
        self.conn.run.return_value = [ROW]
        status, body = self.call("GET", "/tasks")
        self.assertEqual(status, 200)
        self.assertEqual(
            body,
            {
                "tasks": [
                    {
                        "id": "1",
                        "title": "Write tests",
                        "description": "",
                        "priority": "medium",
                        "status": "todo",
                        "created_at": CREATED.isoformat(),
                    }
                ]
            },
        )
        self.assertIn("ORDER BY id", self.last_sql().args[0])

    def test_create_task(self):
        self.conn.run.return_value = [ROW]
        status, body = self.call(
            "POST", "/tasks", {"title": "  Write tests  ", "priority": "high"}
        )
        self.assertEqual(status, 201)
        self.assertEqual(body["task"]["id"], "1")
        self.assertEqual(body["task"]["status"], "todo")
        self.assertEqual(
            self.last_sql().kwargs,
            {"title": "Write tests", "description": "", "priority": "high"},
        )

    def test_create_defaults_priority(self):
        self.conn.run.return_value = [ROW]
        self.call("POST", "/tasks", {"title": "A"})
        self.assertEqual(self.last_sql().kwargs["priority"], "medium")

    def test_partial_update(self):
        self.conn.run.return_value = [[1]]
        status, body = self.call("PUT", "/tasks/1", {"status": "done", "id": 99})
        self.assertEqual(status, 200)
        self.assertEqual(body, {"updated": "1"})
        sql, params = self.last_sql().args[0], self.last_sql().kwargs
        self.assertIn("SET status = :status WHERE id = :id", sql)
        self.assertEqual(params, {"id": 1, "status": "done"})

    def test_update_unknown_id(self):
        self.conn.run.return_value = []
        status, _ = self.call("PUT", "/tasks/999", {"status": "done"})
        self.assertEqual(status, 404)

    def test_update_non_numeric_id(self):
        status, _ = self.call("PUT", "/tasks/abc", {"status": "done"})
        self.assertEqual(status, 404)
        self.conn.run.assert_not_called()

    def test_delete_task(self):
        self.conn.run.return_value = [[1]]
        status, body = self.call("DELETE", "/tasks/1")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"deleted": "1"})
        self.assertEqual(self.last_sql().kwargs, {"id": 1})

    def test_delete_unknown_id(self):
        self.conn.run.return_value = []
        status, _ = self.call("DELETE", "/tasks/999")
        self.assertEqual(status, 404)

    def test_delete_non_numeric_id(self):
        status, _ = self.call("DELETE", "/tasks/abc")
        self.assertEqual(status, 404)
        self.conn.run.assert_not_called()

    def test_unknown_route(self):
        status, _ = self.call("GET", "/unknown")
        self.assertEqual(status, 404)

    def test_options_preflight_needs_no_connection(self):
        result = lambda_function.lambda_handler(make_event("OPTIONS", "/tasks"), None)
        self.assertEqual(result["statusCode"], 200)
        self.get_connection.assert_not_called()


class ValidationTests(HandlerTestCase):
    def assert_rejected(self, method, path, body):
        status, payload = self.call(method, path, body)
        self.assertEqual(status, 400, payload)
        self.assertIn("error", payload)
        self.conn.run.assert_not_called()

    def test_create_requires_title(self):
        self.assert_rejected("POST", "/tasks", {})
        self.assert_rejected("POST", "/tasks", {"title": "   "})
        self.assert_rejected("POST", "/tasks", {"title": 123})
        self.assert_rejected("POST", "/tasks", {"title": None})

    def test_create_rejects_invalid_fields(self):
        self.assert_rejected("POST", "/tasks", {"title": "A", "description": 5})
        self.assert_rejected("POST", "/tasks", {"title": "A", "priority": "urgent"})
        self.assert_rejected("POST", "/tasks", {"title": "A", "priority": ["low"]})

    def test_update_rejects_invalid_fields(self):
        self.assert_rejected("PUT", "/tasks/1", {"status": "archived"})
        self.assert_rejected("PUT", "/tasks/1", {"priority": "urgent"})
        self.assert_rejected("PUT", "/tasks/1", {"title": ""})
        self.assert_rejected("PUT", "/tasks/1", {"description": None})
        self.assert_rejected("PUT", "/tasks/1", {"unknown": "x"})

    def test_rejects_malformed_or_non_object_json(self):
        for body in ("{not json", "[1, 2]", '"text"', "5"):
            self.assert_rejected("POST", "/tasks", body)
            self.assert_rejected("PUT", "/tasks/1", body)

    def test_injection_style_input_stays_a_bound_parameter(self):
        payload = "x'; DROP TABLE tasks; --"
        self.conn.run.return_value = [[1]]
        self.call("PUT", "/tasks/1", {"title": payload, "title = 'x' --": "y"})
        sql, params = self.last_sql().args[0], self.last_sql().kwargs
        self.assertNotIn("DROP", sql)
        self.assertNotIn("--", sql)
        self.assertEqual(params, {"id": 1, "title": payload})


class ErrorHandlingTests(HandlerTestCase):
    def test_unexpected_error_returns_generic_500(self):
        self.conn.run.side_effect = RuntimeError("secret-host password=hunter2")
        status, body = self.call("GET", "/tasks")
        self.assertEqual(status, 500)
        self.assertEqual(body, {"error": "Internal server error"})

    def test_connection_failure_returns_generic_500(self):
        self.get_connection.side_effect = RuntimeError("cannot reach secret-host")
        status, body = self.call("GET", "/tasks")
        self.assertEqual(status, 500)
        self.assertEqual(body, {"error": "Internal server error"})


class ConnectionCleanupTests(HandlerTestCase):
    def test_closed_after_success(self):
        self.conn.run.return_value = [ROW]
        self.call("GET", "/tasks")
        self.conn.close.assert_called_once_with()

    def test_closed_after_client_error(self):
        self.call("POST", "/tasks", {})
        self.conn.close.assert_called_once_with()

    def test_closed_after_not_found(self):
        self.call("GET", "/unknown")
        self.conn.close.assert_called_once_with()

    def test_closed_after_exception(self):
        self.conn.run.side_effect = RuntimeError("boom")
        self.call("GET", "/tasks")
        self.conn.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
