"""
DevPulse Standalone HTTP Server
Serves static frontend files and exposes JSON REST endpoints.
Uses standard Python library (http.server) for zero external dependencies.
"""

import json
import os
import re
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Optional
from urllib.parse import urlparse, parse_qs, unquote

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.backend.handlers import (
    get_all_tasks,
    get_task_by_id,
    create_task,
    update_task_status,
    get_system_metrics,
    get_commit_history,
)

def _parse_port(raw_port: Optional[str], default: int = 8000) -> int:
    try:
        port = int(str(raw_port).strip()) if raw_port is not None else default
    except ValueError:
        return default
    return port if 1 <= port <= 65535 else default


PORT = _parse_port(os.environ.get("PORT"))
FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
MAX_BODY_BYTES = 1_048_576  # 1 MB safety cap for JSON requests


class DevPulseHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=FRONTEND_DIR, **kwargs)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    @staticmethod
    def _extract_task_id(path: str) -> Optional[str]:
        prefix = "/api/tasks/"
        if not path.startswith(prefix) or len(path) <= len(prefix):
            return None
        task_id = unquote(path[len(prefix):]).strip("/")
        if not task_id or "/" in task_id or "\\" in task_id:
            return ""
        return task_id

    def _route_read_request(self, send_body: bool = True):
        parsed = urlparse(self.path)
        if parsed.path == "/api/tasks":
            query_params = parse_qs(parsed.query)
            raw_status = query_params.get("status", [None])[0]
            raw_priority = query_params.get("priority", [None])[0]
            raw_query = query_params.get("q", [None])[0]
            status_filter = raw_status.strip().upper() if isinstance(raw_status, str) and raw_status.strip() else None
            priority_filter = (
                raw_priority.strip().upper() if isinstance(raw_priority, str) and raw_priority.strip() else None
            )
            search_query = raw_query.strip() if isinstance(raw_query, str) and raw_query.strip() else None
            status, data = get_all_tasks(
                status_filter=status_filter,
                priority_filter=priority_filter,
                search_query=search_query,
            )
            self._send_json(status, data, send_body=send_body)
        elif parsed.path.startswith("/api/tasks/"):
            task_id = self._extract_task_id(parsed.path)
            if not task_id:
                self._send_json(400, {"error": "Invalid task identifier"}, send_body=send_body)
                return
            status, data = get_task_by_id(task_id)
            self._send_json(status, data, send_body=send_body)
        elif parsed.path == "/api/metrics":
            status, data = get_system_metrics()
            self._send_json(status, data, send_body=send_body)
        elif parsed.path == "/api/history":
            query_params = parse_qs(parsed.query)
            raw_limit = query_params.get("limit", [None])[0]
            raw_category = query_params.get("category", [None])[0]
            raw_query = query_params.get("q", [None])[0]
            limit = None
            if isinstance(raw_limit, str) and raw_limit.strip():
                try:
                    parsed_limit = int(raw_limit.strip())
                    if parsed_limit > 0:
                        limit = parsed_limit
                except ValueError:
                    limit = None
            category_filter = (
                raw_category.strip().upper() if isinstance(raw_category, str) and raw_category.strip() else None
            )
            search_query = raw_query.strip() if isinstance(raw_query, str) and raw_query.strip() else None
            status, data = get_commit_history(
                limit=limit,
                category_filter=category_filter,
                search_query=search_query,
            )
            self._send_json(status, data, send_body=send_body)
        elif parsed.path == "/api/health":
            self._send_json(200, {"status": "healthy", "service": "DevPulse Backend"}, send_body=send_body)
        elif parsed.path.startswith("/api/"):
            self._send_json(404, {"error": "Endpoint not found"}, send_body=send_body)
        elif any(part.startswith(".") or part == ".." for part in re.split(r"[\\/]", unquote(parsed.path)) if part):
            self._send_json(404, {"error": "Resource not found"}, send_body=send_body)
        elif send_body:
            super().do_GET()
        else:
            super().do_HEAD()

    def do_GET(self):
        self._route_read_request(send_body=True)

    def do_HEAD(self):
        self._route_read_request(send_body=False)

    def _read_json_body(self):
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length header"})
            return None

        if content_length < 0 or content_length > MAX_BODY_BYTES:
            self._send_json(413, {"error": "Request body too large or invalid"})
            return None

        body = self.rfile.read(content_length) if content_length > 0 else b""
        if content_length > 0 and len(body) < content_length:
            self._send_json(400, {"error": "Incomplete request body"})
            return None
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Invalid JSON body"})
            return None

        if not isinstance(payload, dict):
            self._send_json(400, {"error": "JSON body must be an object"})
            return None
        return payload

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/tasks":
            payload = self._read_json_body()
            if payload is None:
                return
            status, data = create_task(payload)
            self._send_json(status, data)
        else:
            self._send_json(404, {"error": "Endpoint not found"})

    def do_PATCH(self):
        parsed = urlparse(self.path)
        task_id = self._extract_task_id(parsed.path)
        if task_id is not None:
            if not task_id:
                self._send_json(400, {"error": "Invalid task identifier"})
                return
            payload = self._read_json_body()
            if payload is None:
                return
            status, data = update_task_status(task_id, payload)
            self._send_json(status, data)
        else:
            self._send_json(404, {"error": "Endpoint not found"})

    def _send_method_not_allowed(self):
        self._send_json(
            405,
            {"error": "Method not allowed"},
            extra_headers={"Allow": "GET, HEAD, POST, PATCH, OPTIONS"},
        )

    def do_PUT(self):
        self._send_method_not_allowed()

    def do_DELETE(self):
        self._send_method_not_allowed()

    def _send_json(
        self,
        status: int,
        data: Any,
        send_body: bool = True,
        extra_headers: Optional[dict] = None,
    ):
        payload = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for header_name, header_val in extra_headers.items():
                self.send_header(header_name, header_val)
        self.end_headers()
        if not send_body:
            return
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Client disconnected before reading full response (e.g., request timeout abort)
            pass


def run(port=PORT):
    server = ThreadingHTTPServer(("0.0.0.0", port), DevPulseHandler)
    print(f"DevPulse running at http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
        server.server_close()


if __name__ == "__main__":
    run()
