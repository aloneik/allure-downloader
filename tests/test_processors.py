"""Tests for allure_downloader.processors.DataProcessor."""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path

import pytest

from allure_downloader.models import Launch, TestResult
from allure_downloader.processors import DataProcessor
from tests.conftest import make_page


# ---------------------------------------------------------------------------
# filter_by_status
# ---------------------------------------------------------------------------


class TestFilterByStatus:
    def _make_results(self, statuses: list) -> list:
        return [
            TestResult.from_api_response(
                {"id": i, "launchId": 0, "status": s}
            )
            for i, s in enumerate(statuses, 1)
        ]

    def test_single_status(self) -> None:
        results = self._make_results(["passed", "failed", "broken", "passed"])
        filtered = DataProcessor.filter_by_status(results, ["passed"])
        assert all(r.status == "passed" for r in filtered)
        assert len(filtered) == 2

    def test_multiple_statuses(self) -> None:
        results = self._make_results(["passed", "failed", "broken", "skipped"])
        filtered = DataProcessor.filter_by_status(results, ["failed", "broken"])
        assert {r.status for r in filtered} == {"failed", "broken"}

    def test_case_insensitive(self) -> None:
        results = self._make_results(["PASSED", "failed"])
        filtered = DataProcessor.filter_by_status(results, ["passed"])
        assert len(filtered) == 1

    def test_empty_input(self) -> None:
        assert DataProcessor.filter_by_status([], ["failed"]) == []

    def test_no_match(self) -> None:
        results = self._make_results(["passed"])
        assert DataProcessor.filter_by_status(results, ["failed"]) == []


# ---------------------------------------------------------------------------
# to_csv
# ---------------------------------------------------------------------------


class TestToCsv:
    def test_writes_csv(self, raw_launch: dict, tmp_path: Path) -> None:
        launches = [Launch.from_api_response(raw_launch)]
        dest = str(tmp_path / "out.csv")
        DataProcessor.to_csv(launches, dest)
        assert os.path.exists(dest)
        with open(dest, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            rows = list(reader)
        assert len(rows) == 1
        assert rows[0]["id"] == "42"
        assert rows[0]["name"] == "Regression CI #108"

    def test_custom_fields(self, raw_launch: dict, tmp_path: Path) -> None:
        launches = [Launch.from_api_response(raw_launch)]
        dest = str(tmp_path / "out.csv")
        DataProcessor.to_csv(launches, dest, fields=["id", "name"])
        with open(dest, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            assert reader.fieldnames == ["id", "name"]

    def test_empty_raises(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="empty"):
            DataProcessor.to_csv([], str(tmp_path / "out.csv"))


# ---------------------------------------------------------------------------
# to_json
# ---------------------------------------------------------------------------


class TestToJson:
    def test_writes_json(self, raw_test_result: dict, tmp_path: Path) -> None:
        results = [TestResult.from_api_response(raw_test_result)]
        dest = str(tmp_path / "out.json")
        DataProcessor.to_json(results, dest)
        with open(dest, encoding="utf-8") as fh:
            data = json.load(fh)
        assert isinstance(data, list)
        assert data[0]["id"] == 9001
        assert data[0]["status"] == "failed"

    def test_empty_raises(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="empty"):
            DataProcessor.to_json([], str(tmp_path / "out.json"))


# ---------------------------------------------------------------------------
# print_table
# ---------------------------------------------------------------------------


class TestPrintTable:
    def test_no_items(self, capsys: pytest.CaptureFixture) -> None:
        DataProcessor.print_table([])
        assert "(no items)" in capsys.readouterr().out

    def test_outputs_header_and_row(self, raw_launch: dict, capsys: pytest.CaptureFixture) -> None:
        DataProcessor.print_table([Launch.from_api_response(raw_launch)])
        out = capsys.readouterr().out
        assert "name" in out
        assert "Regression CI #108" in out
        assert "Total: 1 item(s)" in out
