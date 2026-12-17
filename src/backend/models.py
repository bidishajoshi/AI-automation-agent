"""
DevPulse Backend Data Models
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Dict, Any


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
        self.id = str(self.id).strip()
        self.title = str(self.title).strip()
        self.category = str(self.category or "GENERAL").strip().upper()
        self.priority = str(self.priority or "MEDIUM").strip().upper()
        self.status = str(self.status or "TODO").strip().upper()
        if isinstance(self.target_file, str):
            self.target_file = self.target_file.strip() or None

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
        self.health = max(0, min(100, int(self.health)))
        self.a11y_score = max(0, min(100, int(self.a11y_score)))
        self.commits = max(0, int(self.commits))
        self.target = max(1, int(self.target))
        self.latency_ms = max(0, int(self.latency_ms))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "health": self.health,
            "commits": self.commits,
            "target": self.target,
            "a11yScore": self.a11y_score,
            "latencyMs": self.latency_ms
        }
