"""JobRun data model."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from allure_downloader.models._utils import coerce_str, ms_to_iso


@dataclass
class JobRun:
    """Represents a single job run in Allure TestOps.

    A job run is the execution of a CI/CD job that produced a launch.

    All timestamps are stored as ISO-8601 strings (UTC).

    Attributes:
        id:                 Unique job-run identifier.
        project_id:         Owning project identifier.
        job_id:             Identifier of the parent job.
        launch_id:          Associated launch identifier (if any).
        status:             Run status string (e.g. DONE, STARTED, ERROR).
        external_id:        External build identifier from CI (if any).
        build_url:          URL to the CI build (if any).
        created_date:       ISO-8601 creation timestamp.
        last_modified_date: ISO-8601 last-modification timestamp.
        created_by:         Username of the creator.
        last_modified_by:   Username of the last modifier.
        raw:                Original API response dict (excluded from repr/eq).
    """

    id: int
    project_id: int
    job_id: int
    launch_id: Optional[int]
    status: str
    external_id: Optional[str]
    build_url: Optional[str]
    created_date: Optional[str]
    last_modified_date: Optional[str]
    created_by: Optional[str]
    last_modified_by: Optional[str]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    # ------------------------------------------------------------------
    # Factory
    # ------------------------------------------------------------------

    @classmethod
    def from_api_response(cls, raw: Dict[str, Any]) -> "JobRun":
        """Construct a :class:`JobRun` from a raw API response dict."""
        return cls(
            id=raw["id"],
            project_id=raw.get("projectId", 0),
            job_id=raw.get("jobId", 0),
            launch_id=raw.get("launchId"),
            status=raw.get("status", "unknown"),
            external_id=coerce_str(raw.get("externalId")),
            build_url=coerce_str(raw.get("buildUrl")),
            created_date=ms_to_iso(raw.get("createdDate")),
            last_modified_date=ms_to_iso(raw.get("lastModifiedDate")),
            created_by=coerce_str(raw.get("createdBy")),
            last_modified_by=coerce_str(raw.get("lastModifiedBy")),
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
            "job_id": self.job_id,
            "launch_id": self.launch_id,
            "status": self.status,
            "external_id": self.external_id,
            "build_url": self.build_url,
            "created_date": self.created_date,
            "last_modified_date": self.last_modified_date,
            "created_by": self.created_by,
            "last_modified_by": self.last_modified_by,
        }
