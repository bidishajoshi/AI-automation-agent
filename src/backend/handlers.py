"""
DevPulse Backend Route Handlers & Business Logic
"""

import json
import os
import re
import threading
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple, Optional
from src.backend.models import TaskModel, SystemMetrics

_STORE_LOCK = threading.RLock()
MAX_TASKS_STORE = 500
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_INVALID_PATH_CHARS_RE = re.compile(r'[<>:"|?*]')

# In-memory storage with initial bootstrap records
_TASKS_STORE: List[TaskModel] = [
    TaskModel(
        id="task-101",
        title="Enhance responsive typography and mobile breakpoint layout",
        category="RESPONSIVE_CSS",
        priority="HIGH",
        status="DONE",
        target_file="src/frontend/css/responsive.css"
    ),
    TaskModel(
        id="task-102",
        title="Audit and insert missing aria-labels on interactive icon buttons",
        category="ACCESSIBILITY",
        priority="HIGH",
        status="DONE",
        target_file="src/frontend/index.html"
    ),
    TaskModel(
        id="task-103",
        title="Add try-catch timeout guards for API calls with offline fallback",
        category="ERROR_HANDLING",
        priority="MEDIUM",
        status="IN_PROGRESS",
        target_file="src/frontend/js/api.js"
    ),
    TaskModel(
        id="task-104",
        title="Optimize DOM updates and event delegation in task board",
        category="OPTIMIZATION",
        priority="LOW",
        status="TODO",
        target_file="src/frontend/js/components/taskBoard.js"
    )
]

_METRICS_STORE = SystemMetrics()


VALID_CATEGORIES = {
    "RESPONSIVE_CSS",
    "ACCESSIBILITY",
    "ERROR_HANDLING",
    "UI_POLISH",
    "OPTIMIZATION",
    "BUG_FIX",
}
VALID_PRIORITIES = {"HIGH", "MEDIUM", "LOW"}
VALID_STATUSES = {"TODO", "IN_PROGRESS", "VALIDATING", "DONE"}


def _next_task_id() -> str:
    max_num = 100
    for task in _TASKS_STORE:
        if task.id.startswith("task-"):
            suffix = task.id[5:]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
    return f"task-{max_num + 1}"


def get_all_tasks(
    status_filter: Optional[str] = None,
    priority_filter: Optional[str] = None,
    search_query: Optional[str] = None,
) -> Tuple[int, List[Dict[str, Any]]]:
    norm_status = status_filter.strip().upper() if isinstance(status_filter, str) else ""
    norm_priority = priority_filter.strip().upper() if isinstance(priority_filter, str) else ""
    norm_query = search_query.strip().lower() if isinstance(search_query, str) else ""
    with _STORE_LOCK:
        tasks = _TASKS_STORE
        if norm_status:
            tasks = [t for t in tasks if t.status == norm_status]
        if norm_priority:
            tasks = [t for t in tasks if t.priority == norm_priority]
        if norm_query:
            tasks = [
                t for t in tasks
                if norm_query in t.title.lower()
                or norm_query in t.category.lower()
                or norm_query in t.priority.lower()
                or (t.target_file and norm_query in t.target_file.lower())
            ]
        return 200, [t.to_dict() for t in tasks]


def get_task_by_id(task_id: str) -> Tuple[int, Dict[str, Any]]:
    if not isinstance(task_id, str) or not task_id.strip():
        return 400, {"error": "Invalid task identifier"}
    clean_id = task_id.strip()
    with _STORE_LOCK:
        for task in _TASKS_STORE:
            if task.id == clean_id:
                return 200, task.to_dict()
    return 404, {"error": f"Task '{clean_id}' not found"}


def create_task(payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    if not isinstance(payload, dict):
        return 400, {"error": "Task payload must be a JSON object"}

    raw_title = payload.get("title")
    title = " ".join(_CONTROL_CHARS_RE.sub(" ", raw_title).split()) if isinstance(raw_title, str) else ""
    if not title or len(title) < 5:
        return 400, {"error": "Task title must be at least 5 characters long"}
    if len(title) > 200:
        return 400, {"error": "Task title must be at most 200 characters long"}

    raw_category = payload.get("category", "RESPONSIVE_CSS")
    category = raw_category.strip().upper() if isinstance(raw_category, str) else ""
    if category not in VALID_CATEGORIES:
        return 400, {"error": "Invalid task category selected"}

    raw_priority = payload.get("priority", "MEDIUM")
    priority = raw_priority.strip().upper() if isinstance(raw_priority, str) else ""
    if priority not in VALID_PRIORITIES:
        return 400, {"error": "Invalid task priority"}

    target_file = payload.get("targetFile")
    if target_file is not None:
        if not isinstance(target_file, str):
            return 400, {"error": "targetFile must be a string"}
        target_file = target_file.strip() or None
        if target_file and len(target_file) > 260:
            return 400, {"error": "Target file path must be at most 260 characters long"}
        has_dot_segment = bool(target_file) and any(
            set(seg) == {"."} for seg in re.split(r"[\\/]", target_file) if seg
        )
        if target_file and (
            has_dot_segment
            or ".." in target_file
            or target_file.startswith(("/", "\\"))
            or target_file.endswith(("/", "\\"))
            or bool(_CONTROL_CHARS_RE.search(target_file))
            or bool(_INVALID_PATH_CHARS_RE.search(target_file))
        ):
            return 400, {"error": "Target file path contains invalid characters or traversal sequence"}

    with _STORE_LOCK:
        if len(_TASKS_STORE) >= MAX_TASKS_STORE:
            return 429, {"error": "Task queue capacity limit reached"}
        new_task = TaskModel(
            id=_next_task_id(),
            title=title,
            category=category,
            priority=priority,
            status="TODO",
            target_file=target_file,
        )
        _TASKS_STORE.append(new_task)
        return 201, new_task.to_dict()


def update_task_status(task_id: str, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    if not isinstance(task_id, str) or not task_id.strip():
        return 400, {"error": "Invalid task identifier"}
    clean_id = task_id.strip()
    if not isinstance(payload, dict):
        return 400, {"error": "Task update payload must be a JSON object"}

    raw_status = payload.get("status")
    new_status = raw_status.strip().upper() if isinstance(raw_status, str) else ""
    if new_status not in VALID_STATUSES:
        return 400, {"error": "Invalid task status"}

    with _STORE_LOCK:
        for task in _TASKS_STORE:
            if task.id == clean_id:
                task.status = new_status
                task.updated_at = datetime.now(timezone.utc).isoformat()
                return 200, task.to_dict()

    return 404, {"error": f"Task '{clean_id}' not found"}


def get_system_metrics() -> Tuple[int, Dict[str, Any]]:
    with _STORE_LOCK:
        return 200, _METRICS_STORE.to_dict()


def get_commit_history(
    limit: Optional[int] = None,
    category_filter: Optional[str] = None,
    search_query: Optional[str] = None,
) -> Tuple[int, List[Dict[str, Any]]]:
    safe_limit = min(limit, 500) if isinstance(limit, int) and not isinstance(limit, bool) and limit > 0 else None
    norm_category = category_filter.strip().upper() if isinstance(category_filter, str) else ""
    norm_query = search_query.strip().lower() if isinstance(search_query, str) else ""
    entries: Optional[List[Dict[str, Any]]] = None
    memory_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".github", "agent_memory.json"))
    if os.path.exists(memory_path):
        try:
            with open(memory_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                tasks = data.get("completed_tasks", []) if isinstance(data, dict) else []
                if isinstance(tasks, list):
                    entries = [
                        {
                            "timestamp": t.get("timestamp", "N/A"),
                            "category": t.get("category", "GENERAL"),
                            "description": t.get("description", ""),
                            "filePath": t.get("file_path", ""),
                            "commitHash": t.get("commit_hash", "")
                        }
                        for t in reversed(tasks)
                        if isinstance(t, dict)
                    ]
        except Exception:
            entries = None
    if entries is None:
        entries = [
            {
                "timestamp": "2026-11-20 16:20 UTC",
                "category": "RESPONSIVE_CSS",
                "description": "Enforce minimum 44px touch targets for mobile buttons",
                "filePath": "src/frontend/css/responsive.css",
                "commitHash": "cb47af1"
            }
        ]
    if norm_category:
        entries = [e for e in entries if str(e.get("category", "")).strip().upper() == norm_category]
    if norm_query:
        entries = [
            e for e in entries
            if norm_query in str(e.get("description", "")).lower()
            or norm_query in str(e.get("category", "")).lower()
            or norm_query in str(e.get("filePath", "")).lower()
            or norm_query in str(e.get("commitHash", "")).lower()
        ]
    return 200, (entries[:safe_limit] if safe_limit else entries)
