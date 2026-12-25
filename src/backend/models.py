"""
DevPulse Backend Data Models
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import math
from typing import Optional, Dict, Any


def _coerce_int(value: Any, default: int) -> int:
    """Safely convert numeric values to int, falling back for bool/None/non-finite inputs."""
    if isinstance(value, bool) or value is None:
        return default
    try:
        num = float(value) if isinstance(value, str) else value
        if isinstance(num, float) and not math.isfinite(num):
            return default
        return int(num)
    except (TypeError, ValueError, OverflowError):
        return default


def _coerce_iso(value: Any, default: str) -> str:
    """Validate ISO-8601 timestamp strings, returning default for malformed inputs."""
    if not isinstance(value, str):
        return default
    raw = value.strip()
    if not raw:
        return default
    candidate = f"{raw[:-1]}+00:00" if raw.endswith(("Z", "z")) else raw
    try:
        datetime.fromisoformat(candidate)
        return raw
    except ValueError:
        return default


@dataclass
class TaskModel:
    id: str
    title: str
    category: str
    priority: str
    status: str = "TODO"
    target_file: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def __post_init__(self) -> None:
        self.id = str(self.id).strip() if self.id is not None else ""
        self.title = " ".join(str(self.title).split()) if self.title is not None else ""
        self.category = str(self.category or "GENERAL").strip().upper() or "GENERAL"
        self.priority = str(self.priority or "MEDIUM").strip().upper() or "MEDIUM"
        self.status = str(self.status or "TODO").strip().upper() or "TODO"
        if isinstance(self.target_file, str):
            self.target_file = self.target_file.strip() or None
        else:
            self.target_file = None
        now_iso = datetime.now(timezone.utc).isoformat()
        self.created_at = _coerce_iso(self.created_at, now_iso)
        self.updated_at = _coerce_iso(self.updated_at, now_iso)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "priority": self.priority,
            "status": self.status,
            "targetFile": self.target_file,
            "createdAt": self.created_at,
            "updatedAt": self.updated_at
        }


@dataclass
class SystemMetrics:
    health: int = 100
    commits: int = 4
    target: int = 4
    a11y_score: int = 98
    latency_ms: int = 18

    def __post_init__(self) -> None:
        self.health = max(0, min(100, _coerce_int(self.health, 100)))
        self.a11y_score = max(0, min(100, _coerce_int(self.a11y_score, 98)))
        self.commits = max(0, _coerce_int(self.commits, 4))
        self.target = max(1, _coerce_int(self.target, 4))
        self.latency_ms = max(0, _coerce_int(self.latency_ms, 18))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "health": self.health,
            "commits": self.commits,
            "target": self.target,
            "a11yScore": self.a11y_score,
            "latencyMs": self.latency_ms
        }
