"""Launch (test-run) data model."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from allure_downloader.models._utils import coerce_str, ms_to_iso


@dataclass
class Launch:
    """Represents a single launch (test run) from Allure TestOps.

    All timestamps are stored as ISO-8601 strings (UTC).

    Attributes:
        id:                 Unique launch identifier.
        project_id:         Owning project identifier.
        name:               Human-readable launch name.
        closed:             Whether the launch is closed.
        created_date:       ISO-8601 creation timestamp.
        last_modified_date: ISO-8601 last-modification timestamp.
        created_by:         Username of the creator.
        last_modified_by:   Username of the last modifier.
        build_order:        Monotonic build counter (if set by CI).
        test_pack_id:       Associated test-pack identifier.
        raw:                Original API response dict (excluded from repr/eq).
    """

    id: int
    project_id: int
    name: str
    closed: bool
    created_date: Optional[str]
    last_modified_date: Optional[str]
    created_by: Optional[str]
    last_modified_by: Optional[str]
    build_order: Optional[int]
    test_pack_id: Optional[int]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    # ------------------------------------------------------------------
    # Factory
    # ------------------------------------------------------------------

    @classmethod
    def from_api_response(cls, raw: Dict[str, Any]) -> "Launch":
        """Construct a :class:`Launch` from a raw API response dict."""
        return cls(
            id=raw["id"],
            project_id=raw.get("projectId", 0),
            name=raw.get("name", ""),
            closed=raw.get("closed", False),
            created_date=ms_to_iso(raw.get("createdDate")),
            last_modified_date=ms_to_iso(raw.get("lastModifiedDate")),
            created_by=coerce_str(raw.get("createdBy")),
            last_modified_by=coerce_str(raw.get("lastModifiedBy")),
            build_order=raw.get("buildOrder"),
            test_pack_id=raw.get("testPackId"),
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
            "name": self.name,
            "closed": self.closed,
            "created_date": self.created_date,
            "last_modified_date": self.last_modified_date,
            "created_by": self.created_by,
            "last_modified_by": self.last_modified_by,
            "build_order": self.build_order,
            "test_pack_id": self.test_pack_id,
        }
