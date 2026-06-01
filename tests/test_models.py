"""Tests for allure_downloader.models.*"""

from __future__ import annotations

from allure_downloader.models import ExecutionStep, Launch, TestResult
from allure_downloader.models._utils import coerce_str, ms_to_iso


# ---------------------------------------------------------------------------
# _utils
# ---------------------------------------------------------------------------


class TestMsToIso:
    def test_known_timestamp(self) -> None:
        assert ms_to_iso(0) == "1970-01-01T00:00:00Z"

    def test_non_zero_timestamp(self) -> None:
        result = ms_to_iso(1717200000000)
        assert result == "2024-06-01T00:00:00Z"

    def test_none_returns_none(self) -> None:
        assert ms_to_iso(None) is None


class TestCoerceStr:
    def test_plain_string(self) -> None:
        assert coerce_str("hello") == "hello"

    def test_strips_whitespace(self) -> None:
        assert coerce_str("  hi  ") == "hi"

    def test_empty_string_returns_none(self) -> None:
        assert coerce_str("") is None

    def test_whitespace_only_returns_none(self) -> None:
        assert coerce_str("   ") is None

    def test_none_returns_none(self) -> None:
        assert coerce_str(None) is None

    def test_non_string_coerced(self) -> None:
        assert coerce_str(42) == "42"


# ---------------------------------------------------------------------------
# Launch
# ---------------------------------------------------------------------------


class TestLaunch:
    def test_from_api_response(self, raw_launch: dict) -> None:
        launch = Launch.from_api_response(raw_launch)
        assert launch.id == 42
        assert launch.project_id == 1
        assert launch.name == "Regression CI #108"
        assert launch.closed is False
        assert launch.build_order == 108
        assert launch.test_pack_id == 7
        assert launch.created_by == "ci-user"
        assert launch.created_date == "2024-06-01T00:00:00Z"

    def test_as_dict_excludes_raw(self, raw_launch: dict) -> None:
        d = Launch.from_api_response(raw_launch).as_dict()
        assert "raw" not in d
        assert d["id"] == 42

    def test_missing_optional_fields(self) -> None:
        launch = Launch.from_api_response({"id": 1})
        assert launch.project_id == 0
        assert launch.name == ""
        assert launch.closed is False
        assert launch.created_date is None
        assert launch.build_order is None


# ---------------------------------------------------------------------------
# TestResult
# ---------------------------------------------------------------------------


class TestTestResult:
    def test_from_api_response(self, raw_test_result: dict) -> None:
        result = TestResult.from_api_response(raw_test_result)
        assert result.id == 9001
        assert result.launch_id == 42
        assert result.status == "failed"
        assert result.duration_ms == 3500
        assert "AssertionError" in (result.message or "")

    def test_as_dict_excludes_raw(self, raw_test_result: dict) -> None:
        d = TestResult.from_api_response(raw_test_result).as_dict()
        assert "raw" not in d
        assert d["status"] == "failed"

    def test_missing_optional_fields(self) -> None:
        result = TestResult.from_api_response({"id": 1, "launchId": 0})
        assert result.status == "unknown"
        assert result.message is None
        assert result.start is None


# ---------------------------------------------------------------------------
# ExecutionStep
# ---------------------------------------------------------------------------


class TestExecutionStep:
    def test_from_api_response(self, raw_execution_step: dict) -> None:
        step = ExecutionStep.from_api_response(raw_execution_step)
        assert step.name == "Open login page"
        assert step.status == "passed"
        assert step.duration_ms == 1000
        assert len(step.steps) == 1
        child = step.steps[0]
        assert child.name == "Click submit button"
        assert child.status == "failed"
        assert child.log_level == "ERROR"
        assert child.attachments == [{"name": "screenshot.png"}]

    def test_as_dict_recursive(self, raw_execution_step: dict) -> None:
        d = ExecutionStep.from_api_response(raw_execution_step).as_dict()
        assert d["name"] == "Open login page"
        assert isinstance(d["steps"], list)
        assert d["steps"][0]["name"] == "Click submit button"

    def test_duration_derived_from_start_stop(self) -> None:
        raw = {
            "name": "step",
            "status": "passed",
            "start": 1000,
            "stop": 2500,
            "steps": [],
            "attachments": [],
        }
        step = ExecutionStep.from_api_response(raw)
        assert step.duration_ms == 1500
