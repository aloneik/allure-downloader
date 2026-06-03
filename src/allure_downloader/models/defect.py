"""Defect data model."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass
class Defect:
    """Represents a defect linked to a test result in Allure TestOps.

    Attributes:
        id:     Unique defect identifier.
        name:   Defect display name.
        closed: Whether the defect is closed.
        raw:    Original API response dict (excluded from repr/eq).
    """

    id: int
    name: str
    closed: bool
    raw: Dict[str, Any] = field(default_factory=dict, repr=False, compare=False)

    # ------------------------------------------------------------------
    # Factory
    # ------------------------------------------------------------------

    @classmethod
    def from_api_response(cls, raw: Dict[str, Any]) -> "Defect":
        """Construct a :class:`Defect` from a raw API response dict."""
        return cls(
            id=raw["id"],
            name=raw.get("name", ""),
            closed=bool(raw.get("closed", False)),
            raw=raw,
        )

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def as_dict(self) -> Dict[str, Any]:
        """Return a plain dict (without *raw*) suitable for export."""
        return {
            "id": self.id,
            "name": self.name,
            "closed": self.closed,
        }
