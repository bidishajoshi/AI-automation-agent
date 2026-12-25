"""
Backend API Unit Tests
"""

import json
import socket
import threading
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from src.backend.models import TaskModel, SystemMetrics
from src.backend.server import DevPulseHandler, _parse_port
from src.backend.handlers import (
    _TASKS_STORE,
    get_all_tasks,
    get_task_by_id,
    create_task,
    update_task_status,
    get_system_metrics,
    get_commit_history,
)


class TestBackendApi(unittest.TestCase):
    def test_get_all_tasks(self):
        status, tasks = get_all_tasks()
        self.assertEqual(status, 200)
        self.assertIsInstance(tasks, list)
        self.assertGreaterEqual(len(tasks), 1)
        self.assertIn("title", tasks[0])

    def test_get_all_tasks_with_status_filter(self):
        status, done_tasks = get_all_tasks(status_filter="done")
        self.assertEqual(status, 200)
        self.assertIsInstance(done_tasks, list)
        self.assertGreaterEqual(len(done_tasks), 1)
        for task in done_tasks:
            self.assertEqual(task["status"], "DONE")

    def test_get_all_tasks_with_priority_filter(self):
        status, high_tasks = get_all_tasks(status_filter="done", priority_filter="high")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(high_tasks), 1)
        for task in high_tasks:
            self.assertEqual(task["status"], "DONE")
            self.assertEqual(task["priority"], "HIGH")

    def test_create_task_success(self):
        payload = {
            "title": "Add test coverage for responsive navigation",
            "category": "RESPONSIVE_CSS",
            "priority": "HIGH"
        }
        status, data = create_task(payload)
        self.assertEqual(status, 201)
        self.assertEqual(data["title"], payload["title"])
        self.assertEqual(data["status"], "TODO")

    def test_create_task_validation_failure(self):
        # Title too short
        payload = {"title": "abc"}
        status, data = create_task(payload)
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    def test_create_task_null_and_invalid_fields(self):
        status, data = create_task({"title": None})
        self.assertEqual(status, 400)
        self.assertIn("error", data)

        status_cat, data_cat = create_task({"title": "Valid task title", "category": "INVALID_CAT"})
        self.assertEqual(status_cat, 400)
        self.assertIn("error", data_cat)

        status_path, data_path = create_task({"title": "Valid task title", "targetFile": "../secret.env"})
        self.assertEqual(status_path, 400)
        self.assertIn("error", data_path)

    def test_create_task_length_limits(self):
        status_long_title, data_title = create_task({"title": "a" * 201})
        self.assertEqual(status_long_title, 400)
        self.assertIn("200", data_title["error"])

        status_long_path, data_path = create_task({"title": "Valid task title", "targetFile": "src/" + ("x" * 260)})
        self.assertEqual(status_long_path, 400)
        self.assertIn("260", data_path["error"])

        with patch("src.backend.handlers.MAX_TASKS_STORE", len(_TASKS_STORE)):
            status_cap, data_cap = create_task({"title": "Task when store full"})
            self.assertEqual(status_cap, 429)
            self.assertIn("capacity", data_cap["error"].lower())

    def test_create_task_sanitizes_control_chars_and_blocks_invalid_target_chars(self):
        initial_count = len(_TASKS_STORE)
        try:
            status_ok, created = create_task({"title": "Clean\x00\x07 task title"})
            self.assertEqual(status_ok, 201)
            self.assertEqual(created["title"], "Clean task title")

            for bad_path in ["src/<bad>.js", "src/file?.py", "src/a\x00b.js", "src/frontend/", "src\\frontend\\", ".", "src/./app.js"]:
                status_bad, data_bad = create_task({"title": "Valid task title", "targetFile": bad_path})
                self.assertEqual(status_bad, 400)
                self.assertIn("invalid", data_bad["error"].lower())
        finally:
            del _TASKS_STORE[initial_count:]

    def test_concurrent_create_task_generates_unique_ids(self):
        initial_count = len(_TASKS_STORE)
        try:
            def _worker(idx: int):
                return create_task({"title": f"Concurrent task #{idx}"})

            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(_worker, range(16)))

            self.assertTrue(all(status == 201 for status, _ in results))
            created_ids = [data["id"] for _, data in results]
            self.assertEqual(len(set(created_ids)), 16)
        finally:
            del _TASKS_STORE[initial_count:]

    def test_get_system_metrics(self):
        status, metrics = get_system_metrics()
        self.assertEqual(status, 200)
        self.assertIn("health", metrics)
        self.assertEqual(metrics["health"], 100)

    def test_get_commit_history(self):
        status, history = get_commit_history()
        self.assertEqual(status, 200)
        self.assertIsInstance(history, list)
        self.assertGreaterEqual(len(history), 1)
        self.assertIn("commitHash", history[0])

    def test_update_task_status_lifecycle(self):
        status_ok, updated = update_task_status("task-104", {"status": "in_progress"})
        self.assertEqual(status_ok, 200)
        self.assertEqual(updated["status"], "IN_PROGRESS")

        status_bad, _ = update_task_status("task-104", {"status": "INVALID_STAGE"})
        self.assertEqual(status_bad, 400)

        status_missing, _ = update_task_status("task-999999", {"status": "DONE"})
        self.assertEqual(status_missing, 404)

        # Restore original status for test isolation
        update_task_status("task-104", {"status": "TODO"})

    def test_http_server_routes_roundtrip(self):
        initial_count = len(_TASKS_STORE)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), DevPulseHandler)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
                self.assertEqual(json.loads(resp.read().decode())["status"], "healthy")

            for blocked_path in ["/.env", "/css%5c.env", "/css/%2e%2e/.env"]:
                with self.assertRaises(urllib.error.HTTPError) as dot_ctx:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}{blocked_path}", timeout=5)
                self.assertEqual(dot_ctx.exception.code, 404)
                dot_ctx.exception.close()

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/metrics", timeout=5) as metrics_resp:
                self.assertEqual(metrics_resp.status, 200)
                self.assertEqual(json.loads(metrics_resp.read().decode())["health"], 100)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/history", timeout=5) as hist_resp:
                self.assertEqual(hist_resp.status, 200)
                self.assertGreaterEqual(len(json.loads(hist_resp.read().decode())), 1)

            req_opt = urllib.request.Request(f"http://127.0.0.1:{port}/api/tasks", method="OPTIONS")
            with urllib.request.urlopen(req_opt, timeout=5) as opt_resp:
                self.assertEqual(opt_resp.status, 204)

            req_bad = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/tasks",
                data=json.dumps({"title": "Valid task title", "targetFile": "/etc/passwd"}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req_bad, timeout=5)
            self.assertEqual(ctx.exception.code, 400)

            req_ok = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/tasks",
                data=json.dumps({"title": "Roundtrip HTTP task", "priority": "low"}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_ok, timeout=5) as created:
                self.assertEqual(created.status, 201)
                body = json.loads(created.read().decode())
                self.assertEqual(body["priority"], "LOW")

            req_patch = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/tasks/{body['id'].replace('-', '%2D')}",
                data=json.dumps({"status": "DONE"}).encode(),
                headers={"Content-Type": "application/json"},
                method="PATCH",
            )
            with urllib.request.urlopen(req_patch, timeout=5) as patched:
                self.assertEqual(patched.status, 200)
                self.assertEqual(json.loads(patched.read().decode())["status"], "DONE")

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/tasks/{body['id']}", timeout=5) as single_resp:
                self.assertEqual(single_resp.status, 200)
                self.assertEqual(json.loads(single_resp.read().decode())["id"], body["id"])

            with self.assertRaises(urllib.error.HTTPError) as missing_ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/tasks/task-missing-999", timeout=5)
            self.assertEqual(missing_ctx.exception.code, 404)

            with self.assertRaises(urllib.error.HTTPError) as unknown_ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/unknown", timeout=5)
            self.assertEqual(unknown_ctx.exception.code, 404)
            self.assertEqual(json.loads(unknown_ctx.exception.read().decode())["error"], "Endpoint not found")

            req_head = urllib.request.Request(f"http://127.0.0.1:{port}/api/health", method="HEAD")
            with urllib.request.urlopen(req_head, timeout=5) as head_resp:
                self.assertEqual(head_resp.status, 200)
                self.assertEqual(head_resp.headers.get("X-Content-Type-Options"), "nosniff")
                self.assertEqual(head_resp.read(), b"")

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/history?limit=2", timeout=5) as hist_limited:
                self.assertEqual(hist_limited.status, 200)
                self.assertEqual(len(json.loads(hist_limited.read().decode())), 2)

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/history?category=accessibility&limit=2", timeout=5
            ) as hist_cat:
                self.assertEqual(hist_cat.status, 200)
                cat_items = json.loads(hist_cat.read().decode())
                self.assertGreaterEqual(len(cat_items), 1)
                self.assertLessEqual(len(cat_items), 2)
                self.assertTrue(all(item["category"] == "ACCESSIBILITY" for item in cat_items))

            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/history?q=wcag&limit=3", timeout=5
            ) as hist_query:
                self.assertEqual(hist_query.status, 200)
                q_items = json.loads(hist_query.read().decode())
                self.assertGreaterEqual(len(q_items), 1)
                self.assertLessEqual(len(q_items), 3)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/index.html", timeout=5) as static_resp:
                self.assertEqual(static_resp.status, 200)
                self.assertEqual(static_resp.headers.get("X-Content-Type-Options"), "nosniff")

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/tasks?status=DONE&priority=HIGH", timeout=5) as filtered_resp:
                self.assertEqual(filtered_resp.status, 200)
                filtered_items = json.loads(filtered_resp.read().decode())
                self.assertGreaterEqual(len(filtered_items), 1)
                self.assertTrue(all(t["status"] == "DONE" and t["priority"] == "HIGH" for t in filtered_items))

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/tasks?q=responsive", timeout=5) as query_resp:
                self.assertEqual(query_resp.status, 200)
                queried_items = json.loads(query_resp.read().decode())
                self.assertGreaterEqual(len(queried_items), 1)
                self.assertTrue(any("responsive" in t["title"].lower() for t in queried_items))

            with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
                sock.sendall(
                    b"POST /api/tasks HTTP/1.1\r\nHost: localhost\r\nContent-Length: 100\r\nConnection: close\r\n\r\n{\"title\":1}"
                )
                sock.shutdown(socket.SHUT_WR)
                chunks = []
                while True:
                    chunk = sock.recv(4096)
                    if not chunk:
                        break
                    chunks.append(chunk)
                raw_resp = b"".join(chunks).decode("utf-8", errors="replace")
            self.assertIn("400", raw_resp)
            self.assertIn("Incomplete request body", raw_resp)

            req_malformed = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/tasks",
                data=b"{not-valid-json",
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as json_ctx:
                urllib.request.urlopen(req_malformed, timeout=5)
            self.assertEqual(json_ctx.exception.code, 400)

            req_del = urllib.request.Request(f"http://127.0.0.1:{port}/api/tasks/task-101", method="DELETE")
            with self.assertRaises(urllib.error.HTTPError) as method_ctx:
                urllib.request.urlopen(req_del, timeout=5)
            self.assertEqual(method_ctx.exception.code, 405)
            self.assertIn("PATCH", method_ctx.exception.headers.get("Allow", ""))
            self.assertEqual(json.loads(method_ctx.exception.read().decode())["error"], "Method not allowed")
        finally:
            srv.shutdown()
            srv.server_close()
            del _TASKS_STORE[initial_count:]

    def test_parse_port_handles_invalid_values(self):
        self.assertEqual(_parse_port("9000"), 9000)
        self.assertEqual(_parse_port("not-a-port"), 8000)
        self.assertEqual(_parse_port("0"), 8000)
        self.assertEqual(_parse_port("70000"), 8000)
        self.assertEqual(_parse_port(None), 8000)

    def test_whitespace_status_filter_and_empty_task_id(self):
        status_all, all_tasks = get_all_tasks()
        status_ws, ws_tasks = get_all_tasks("   ")
        self.assertEqual(status_all, 200)
        self.assertEqual(status_ws, 200)
        self.assertEqual(len(ws_tasks), len(all_tasks))

        bad_status, bad_data = update_task_status("   ", {"status": "DONE"})
        self.assertEqual(bad_status, 400)
        self.assertIn("Invalid task identifier", bad_data["error"])

        ok_get, task_obj = get_task_by_id("task-101")
        self.assertEqual(ok_get, 200)
        self.assertEqual(task_obj["id"], "task-101")
        self.assertEqual(get_task_by_id("   ")[0], 400)
        self.assertEqual(get_task_by_id("task-nope")[0], 404)

    def test_task_model_and_metrics_normalization_and_concurrent_patch(self):
        model = TaskModel(
            id=" task-900 ",
            title="  Normalize fields  ",
            category=" accessibility ",
            priority=" high ",
            status=" done ",
            target_file="   ",
        )
        self.assertEqual(model.id, "task-900")
        self.assertEqual(model.title, "Normalize fields")
        self.assertEqual(model.category, "ACCESSIBILITY")
        self.assertEqual(model.priority, "HIGH")
        self.assertEqual(model.status, "DONE")
        self.assertIsNone(model.target_file)

        metrics = SystemMetrics(health=150, commits=-2, target=0, a11y_score=-5, latency_ms=-10).to_dict()
        self.assertEqual(metrics["health"], 100)
        self.assertEqual(metrics["commits"], 0)
        self.assertEqual(metrics["target"], 1)
        self.assertEqual(metrics["a11yScore"], 0)
        self.assertEqual(metrics["latencyMs"], 0)

        try:
            stages = ["TODO", "IN_PROGRESS", "VALIDATING", "DONE"] * 4
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda s: update_task_status("task-104", {"status": s}), stages))
            self.assertTrue(all(code == 200 for code, _ in results))
        finally:
            update_task_status("task-104", {"status": "TODO"})

    def test_history_limit_and_padded_update_id(self):
        status_lim, limited = get_commit_history(limit=3)
        self.assertEqual(status_lim, 200)
        self.assertEqual(len(limited), 3)

        status_cat, filtered_hist = get_commit_history(limit=2, category_filter=" bug_fix ")
        self.assertEqual(status_cat, 200)
        self.assertGreaterEqual(len(filtered_hist), 1)
        self.assertTrue(all(item["category"] == "BUG_FIX" for item in filtered_hist))

        status_pad, updated = update_task_status(" task-104 ", {"status": "IN_PROGRESS"})
        self.assertEqual(status_pad, 200)
        self.assertEqual(updated["status"], "IN_PROGRESS")
        update_task_status("task-104", {"status": "TODO"})

    def test_task_search_query_and_invalid_model_coercion(self):
        coerced_task = TaskModel(
            id=None,
            title=None,
            category="   ",
            priority=" ",
            status=" ",
            target_file=123,
            created_at=None,
            updated_at="   ",
        )
        self.assertEqual(coerced_task.id, "")
        self.assertEqual(coerced_task.title, "")
        self.assertEqual(coerced_task.category, "GENERAL")
        self.assertEqual(coerced_task.priority, "MEDIUM")
        self.assertEqual(coerced_task.status, "TODO")
        self.assertIsNone(coerced_task.target_file)
        self.assertTrue(len(coerced_task.created_at) >= 10)
        self.assertTrue(len(coerced_task.updated_at) >= 10)

        safe_metrics = SystemMetrics(
            health=None,
            commits="bad",
            target=True,
            a11y_score=float("nan"),
            latency_ms="42.9",
        ).to_dict()
        self.assertEqual(safe_metrics["health"], 100)
        self.assertEqual(safe_metrics["commits"], 4)
        self.assertEqual(safe_metrics["target"], 4)
        self.assertEqual(safe_metrics["a11yScore"], 98)
        self.assertEqual(safe_metrics["latencyMs"], 42)

        status_q, matched = get_all_tasks(search_query="taskBoard.js")
        self.assertEqual(status_q, 200)
        self.assertTrue(any(t["id"] == "task-104" for t in matched))
        _, ws_query = get_all_tasks(search_query="   ")
        self.assertEqual(len(ws_query), len(get_all_tasks()[1]))

        status_hq, hist_matched = get_commit_history(limit=2, search_query="responsive")
        self.assertEqual(status_hq, 200)
        self.assertGreaterEqual(len(hist_matched), 1)
        self.assertTrue(
            all(
                "responsive" in (e["description"] + e["category"] + e["filePath"] + e["commitHash"]).lower()
                for e in hist_matched
            )
        )

    def test_task_model_iso_coercion_and_title_whitespace_normalization(self):
        from src.backend.handlers import _TASKS_STORE, create_task

        invalid_ts = TaskModel(
            id="task-ts",
            title="  Collapse   multiline\n\twhitespace  ",
            category="bug_fix",
            priority="low",
            created_at="not-a-timestamp",
            updated_at="31/12/2026",
        )
        self.assertEqual(invalid_ts.title, "Collapse multiline whitespace")
        self.assertNotEqual(invalid_ts.created_at, "not-a-timestamp")
        self.assertNotEqual(invalid_ts.updated_at, "31/12/2026")

        valid_z = TaskModel(
            id="task-z",
            title="Valid Z timestamp",
            category="BUG_FIX",
            priority="LOW",
            created_at="2026-12-25T10:00:00Z",
        )
        self.assertEqual(valid_z.created_at, "2026-12-25T10:00:00Z")

        # Padded whitespace inside short title should not bypass the 5-char minimum
        code_short, err_short = create_task({"title": "a   b", "category": "BUG_FIX", "priority": "LOW"})
        self.assertEqual(code_short, 400)
        self.assertIn("at least 5", err_short["error"])

        initial_len = len(_TASKS_STORE)
        try:
            code_ok, created = create_task({"title": "Fix\nmultiline\tspacing", "category": "BUG_FIX", "priority": "LOW"})
            self.assertEqual(code_ok, 201)
            self.assertEqual(created["title"], "Fix multiline spacing")
        finally:
            del _TASKS_STORE[initial_len:]


if __name__ == "__main__":
    unittest.main()
