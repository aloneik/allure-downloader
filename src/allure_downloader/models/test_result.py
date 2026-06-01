"""TestResult data model."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from allure_downloader.models._utils import coerce_str, ms_to_iso

#: Valid status values returned by the Allure TestOps API.
STATUSES = frozenset({"passed", "failed", "broken", "skipped", "unknown"})


@dataclass
class TestResult:
    """Represents a single test result within a launch.

    All timestamps are stored as ISO-8601 strings (UTC).
    ``status`` is one of: ``passed``, ``failed``, ``broken``, ``skipped``,
    ``unknown``.

    Attributes:
        id:              Unique result identifier.
        project_id:      Owning project identifier.
        launch_id:       Containing launch identifier.
        test_case_id:    Linked test-case identifier (if any).
        name:            Test display name.
        full_name:       Fully-qualified test name (e.g. class + method).
        status:          Result status string.
        message:         Short failure message (if any).
        trace:           Full stack trace (if any).
        start:           ISO-8601 start timestamp.
        stop:            ISO-8601 stop timestamp.
        duration_ms:     Execution duration in milliseconds.
        description:     Test description.
        expected_result: Expected result text.
        raw:             Original API response dict (excluded from repr/eq).
    """

    id: int
    project_id: int
    launch_id: int
    test_case_id: Optional[int]
    name: str
    full_name: Optional[str]
    status: str
    message: Optional[str]
    trace: Optional[str]
    start: Optional[str]
    stop: Optional[str]
    duration_ms: Optional[int]
    description: Optional[str]
    expected_result: Optional[str]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    # ------------------------------------------------------------------
    # Factory
    # ------------------------------------------------------------------

    @classmethod
    def from_api_response(cls, raw: Dict[str, Any]) -> "TestResult":
        """Construct a :class:`TestResult` from a raw API response dict."""
        return cls(
            id=raw["id"],
            project_id=raw.get("projectId", 0),
            launch_id=raw.get("launchId", 0),
            test_case_id=raw.get("testCaseId"),
            name=raw.get("name", ""),
            full_name=coerce_str(raw.get("fullName")),
            status=raw.get("status", "unknown"),
            message=coerce_str(raw.get("message")),
            trace=coerce_str(raw.get("trace")),
            start=ms_to_iso(raw.get("start")),
            stop=ms_to_iso(raw.get("stop")),
            duration_ms=raw.get("duration"),
            description=coerce_str(raw.get("description")),
            expected_result=coerce_str(raw.get("expectedResult")),
            raw=raw,
        )

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def as_dict(self) -> Dict[str, Any]:
        """Return a plain dict (without *raw*) suitable for export."""
        return {
            "id": self.id,
            "project_id": self.project_id,
            "launch_id": self.launch_id,
            "test_case_id": self.test_case_id,
            "name": self.name,
            "full_name": self.full_name,
            "status": self.status,
            "message": self.message,
            "trace": self.trace,
            "start": self.start,
            "stop": self.stop,
            "duration_ms": self.duration_ms,
            "description": self.description,
            "expected_result": self.expected_result,
        }
