"""DataProcessor — filtering and export utilities for Allure TestOps data."""

from __future__ import annotations

import csv
import json
import os
from typing import Any, Dict, List, Optional, Sequence, Union

from allure_downloader.models.defect import Defect
from allure_downloader.models.execution import ExecutionStep
from allure_downloader.models.job_run import JobRun
from allure_downloader.models.launch import Launch
from allure_downloader.models.test_result import TestResult

#: Union type alias covering all exportable model types.
AnyModel = Union[Launch, TestResult, ExecutionStep, Defect, JobRun]


class DataProcessor:
    """Utilities for filtering and exporting Allure TestOps model data.

    All methods are static — instantiation is optional (provided for
    ergonomic use as ``DataProcessor().to_csv(...)``).
    """

    # ------------------------------------------------------------------
    # Filtering
    # ------------------------------------------------------------------

    @staticmethod
    def filter_by_status(
        results: List[TestResult],
        statuses: Sequence[str],
    ) -> List[TestResult]:
        """Return only those results whose status is in *statuses*.

        The comparison is case-insensitive.
        Valid status values: ``passed``, ``failed``, ``broken``, ``skipped``,
        ``unknown``.

        Args:
            results:  List of :class:`~allure_downloader.models.TestResult`.
            statuses: Sequence of status strings to retain.

        Returns:
            Filtered list preserving original order.
        """
        allowed = {s.lower() for s in statuses}
        return [r for r in results if r.status.lower() in allowed]

    # ------------------------------------------------------------------
    # Console output
    # ------------------------------------------------------------------

    @staticmethod
    def print_table(
        data: List[Union[Launch, TestResult]],
        max_col_width: int = 50,
    ) -> None:
        """Print *data* as an aligned ASCII table to stdout.

        Column names and order are derived from each item's ``as_dict()``
        keys.  Long cell values are truncated with an ellipsis (``…``).

        Args:
            data:          List of :class:`Launch` or :class:`TestResult`.
            max_col_width: Maximum character width of a single column.
        """
        if not data:
            print("(no items)")
            return

        rows = [item.as_dict() for item in data]
        headers = list(rows[0].keys())

        col_widths: Dict[str, int] = {
            h: min(
                max(len(h), max(len(str(row.get(h) or "")) for row in rows)),
                max_col_width,
            )
            for h in headers
        }

        def _cell(value: Any, width: int) -> str:
            s = "" if value is None else str(value)
            return (s[: width - 1] + "…" if len(s) > width else s).ljust(width)

        sep = "+-" + "-+-".join("-" * col_widths[h] for h in headers) + "-+"
        print(sep)
        print("| " + " | ".join(_cell(h, col_widths[h]) for h in headers) + " |")
        print(sep)
        for row in rows:
            print("| " + " | ".join(_cell(row.get(h), col_widths[h]) for h in headers) + " |")
        print(sep)
        print(f"Total: {len(rows)} item(s)")

    # ------------------------------------------------------------------
    # CSV export
    # ------------------------------------------------------------------

    @staticmethod
    def to_csv(
        data: List[Union[Launch, TestResult]],
        filepath: str,
        fields: Optional[List[str]] = None,
    ) -> None:
        """Write *data* to a CSV file at *filepath*.

        Args:
            data:     List of :class:`Launch` or :class:`TestResult` items.
            filepath: Destination path (parent directories are created).
            fields:   Explicit list of column names to include (in order).
                      Defaults to all keys from ``as_dict()``.

        Raises:
            ValueError: When *data* is empty.
            OSError:    When the file cannot be written.
        """
        if not data:
            raise ValueError("data is empty — nothing to write.")
        rows = [item.as_dict() for item in data]
        fieldnames = fields if fields else list(rows[0].keys())
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        with open(filepath, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        print(f"CSV saved → {os.path.abspath(filepath)} ({len(rows)} rows)")

    # ------------------------------------------------------------------
    # JSON export
    # ------------------------------------------------------------------

    @staticmethod
    def to_json(
        data: Sequence[AnyModel],
        filepath: str,
        indent: int = 2,
    ) -> None:
        """Write *data* to a JSON file at *filepath*.

        :class:`ExecutionStep` items are serialised with their full nested
        step structure.

        Args:
            data:     List of any model instances.
            filepath: Destination path (parent directories are created).
            indent:   JSON indentation level (default 2).

        Raises:
            ValueError: When *data* is empty.
            OSError:    When the file cannot be written.
        """
        if not data:
            raise ValueError("data is empty — nothing to write.")
        rows = [item.as_dict() for item in data]
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, indent=indent, ensure_ascii=False)
        print(f"JSON saved → {os.path.abspath(filepath)} ({len(rows)} items)")
