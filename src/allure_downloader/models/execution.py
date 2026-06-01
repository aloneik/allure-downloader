"""ExecutionStep data model (nested test steps)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from allure_downloader.models._utils import coerce_str, ms_to_iso


@dataclass
class ExecutionStep:
    """Represents a single step within a test-result execution.

    Steps are recursive: a step may contain child steps in *steps*.

    Attributes:
        name:         Step display name.
        status:       Step status string.
        start:        ISO-8601 start timestamp.
        stop:         ISO-8601 stop timestamp.
        duration_ms:  Duration in milliseconds (derived from start/stop if absent).
        log_level:    Log level annotation (if any).
        steps:        Ordered list of child :class:`ExecutionStep` instances.
        attachments:  List of attachment metadata dicts.
    """

    name: str
    status: str
    start: Optional[str]
    stop: Optional[str]
    duration_ms: Optional[int]
    log_level: Optional[str]
    steps: List["ExecutionStep"] = field(default_factory=list)
    attachments: List[Dict[str, Any]] = field(default_factory=list)

    # ------------------------------------------------------------------
    # Factory
    # ------------------------------------------------------------------

    @classmethod
    def from_api_response(cls, raw: Dict[str, Any]) -> "ExecutionStep":
        """Construct an :class:`ExecutionStep` from a raw API step dict.

        Recursively constructs nested child steps.
        """
        start_ms: Optional[int] = raw.get("start") or raw.get("time")
        stop_ms: Optional[int] = raw.get("stop")
        duration_ms: Optional[int] = raw.get("duration")
        if duration_ms is None and start_ms is not None and stop_ms is not None:
            duration_ms = stop_ms - start_ms

        return cls(
            name=raw.get("name", ""),
            status=raw.get("status", "unknown"),
            start=ms_to_iso(start_ms),
            stop=ms_to_iso(stop_ms),
            duration_ms=duration_ms,
            log_level=coerce_str(raw.get("logLevel")),
            steps=[cls.from_api_response(child) for child in raw.get("steps", [])],
            attachments=raw.get("attachments", []),
        )

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def as_dict(self) -> Dict[str, Any]:
        """Return a plain dict suitable for JSON export (recursive)."""
        return {
            "name": self.name,
            "status": self.status,
            "start": self.start,
            "stop": self.stop,
            "duration_ms": self.duration_ms,
            "log_level": self.log_level,
            "steps": [s.as_dict() for s in self.steps],
            "attachments": self.attachments,
        }
