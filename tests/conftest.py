"""Shared pytest fixtures for all test modules."""

from __future__ import annotations

from typing import Any, Dict
from unittest.mock import MagicMock

import pytest
import requests


# ---------------------------------------------------------------------------
# Raw API response fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def raw_launch() -> Dict[str, Any]:
    """Minimal raw launch dict as returned by the Allure TestOps API."""
    return {
        "id": 42,
        "projectId": 1,
        "name": "Regression CI #108",
        "closed": False,
        "createdDate": 1717200000000,
        "lastModifiedDate": 1717203600000,
        "createdBy": "ci-user",
        "lastModifiedBy": "ci-user",
        "buildOrder": 108,
        "testPackId": 7,
    }


@pytest.fixture()
def raw_test_result() -> Dict[str, Any]:
    """Minimal raw test-result dict as returned by the Allure TestOps API."""
    return {
        "id": 9001,
        "projectId": 1,
        "launchId": 42,
        "testCaseId": 305,
        "name": "Login with valid credentials",
        "fullName": "com.example.LoginTest#validLogin",
        "status": "failed",
        "message": "AssertionError: expected 200 but got 403",
        "trace": "at com.example.LoginTest.validLogin(LoginTest.java:42)",
        "start": 1717200100000,
        "stop": 1717200103500,
        "duration": 3500,
        "description": "Verifies login flow",
        "expectedResult": "HTTP 200 returned",
    }


@pytest.fixture()
def raw_execution_step() -> Dict[str, Any]:
    """Minimal raw execution step dict (with one nested child step)."""
    return {
        "name": "Open login page",
        "status": "passed",
        "start": 1717200100000,
        "stop": 1717200101000,
        "duration": 1000,
        "logLevel": None,
        "attachments": [],
        "steps": [
            {
                "name": "Click submit button",
                "status": "failed",
                "start": 1717200100500,
                "stop": 1717200101000,
                "duration": 500,
                "logLevel": "ERROR",
                "attachments": [{"name": "screenshot.png"}],
                "steps": [],
            }
        ],
    }


# ---------------------------------------------------------------------------
# HTTP session mock fixture
# ---------------------------------------------------------------------------


@pytest.fixture()
def mock_session(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Replace ``requests.Session`` with a MagicMock.

    Returns the mock *instance* (not the class) so individual tests can
    configure ``mock_session.get.return_value`` etc.
    """
    mock_instance = MagicMock(spec=requests.Session)
    mock_class = MagicMock(return_value=mock_instance)
    monkeypatch.setattr("allure_downloader.client.http.requests.Session", mock_class)
    return mock_instance


# ---------------------------------------------------------------------------
# Paginated response helper
# ---------------------------------------------------------------------------


def make_page(content: list, *, page: int = 0, total: int = 1, total_pages: int = 1, last: bool = True) -> Dict[str, Any]:
    """Build a Spring-Data pagination envelope for use in tests."""
    return {
        "content": content,
        "number": page,
        "size": len(content),
        "totalElements": total,
        "totalPages": total_pages,
        "last": last,
    }
