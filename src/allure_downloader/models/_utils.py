"""Private helpers shared across model modules."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional


def ms_to_iso(ms: Optional[int]) -> Optional[str]:
    """Convert a Unix timestamp in milliseconds to an ISO-8601 UTC string."""
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def coerce_str(value: Any) -> Optional[str]:
    """Return *value* coerced to ``str``, or ``None`` if blank / missing."""
    if value is None:
        return None
    s = str(value).strip()
    return s if s else None
