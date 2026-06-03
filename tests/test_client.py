"""Tests for allure_downloader.client.AllureClient."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest
import requests

from allure_downloader.client import AllureClient
from allure_downloader.exceptions import AllureAPIError, AllureAuthError
from tests.conftest import make_page


def _ok_response(json_body: Any, status_code: int = 200) -> MagicMock:
    """Return a mock requests.Response with *json_body* and *status_code*."""
    resp = MagicMock(spec=requests.Response)
    resp.ok = status_code < 400
    resp.status_code = status_code
    resp.url = "https://allure.example.com/api/rs/launch"
    resp.json.return_value = json_body
    resp.text = ""
    return resp


def _error_response(status_code: int, message: str = "error") -> MagicMock:
    resp = MagicMock(spec=requests.Response)
    resp.ok = False
    resp.status_code = status_code
    resp.url = "https://allure.example.com/api/rs/launch"
    resp.json.return_value = {"message": message}
    resp.text = message
    return resp


# ---------------------------------------------------------------------------
# Auth header selection
# ---------------------------------------------------------------------------


class TestAuthHeaders:
    def test_direct_api_token_header(self, mock_session: MagicMock) -> None:
        client = AllureClient("https://allure.example.com", "my-token")
        headers = client._get_headers()
        assert headers["Authorization"] == "Api-Token my-token"

    def test_bearer_header_after_exchange(self, mock_session: MagicMock) -> None:
        mock_session.post.return_value = _ok_response({"access_token": "bearer-xyz"})
        client = AllureClient("https://allure.example.com", "my-token", oauth2=True)
        headers = client._get_headers()
        assert headers["Authorization"] == "Bearer bearer-xyz"


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


class TestErrorHandling:
    def test_raises_auth_error_on_401(self, mock_session: MagicMock) -> None:
        mock_session.get.return_value = _error_response(401, "Unauthorized")
        client = AllureClient("https://allure.example.com", "bad-token")
        with pytest.raises(AllureAuthError) as exc_info:
            client.get_launch(1)
        assert exc_info.value.status_code == 401

    def test_raises_auth_error_on_403(self, mock_session: MagicMock) -> None:
        mock_session.get.return_value = _error_response(403, "Forbidden")
        client = AllureClient("https://allure.example.com", "bad-token")
        with pytest.raises(AllureAuthError):
            client.get_launch(1)

    def test_raises_api_error_on_500(self, mock_session: MagicMock) -> None:
        mock_session.get.return_value = _error_response(500, "Internal Server Error")
        client = AllureClient("https://allure.example.com", "tok")
        with pytest.raises(AllureAPIError) as exc_info:
            client.get_launch(1)
        assert exc_info.value.status_code == 500


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------


class TestPagination:
    def test_single_page(self, mock_session: MagicMock, raw_launch: dict) -> None:
        page = make_page([raw_launch], last=True)
        mock_session.get.return_value = _ok_response(page)
        client = AllureClient("https://allure.example.com", "tok")
        items = client.get_launches(project_id=1)
        assert len(items) == 1
        assert mock_session.get.call_count == 1

    def test_multiple_pages(self, mock_session: MagicMock, raw_launch: dict) -> None:
        page0 = make_page([raw_launch], page=0, total=2, total_pages=2, last=False)
        page1 = make_page([{**raw_launch, "id": 43}], page=1, total=2, total_pages=2, last=True)

        def _side_effect(url, **kwargs):
            page = (kwargs.get("params") or {}).get("page", 0)
            return _ok_response(page0 if page == 0 else page1)

        mock_session.get.side_effect = _side_effect
        client = AllureClient("https://allure.example.com", "tok")
        items = client.get_launches(project_id=1)
        assert len(items) == 2
        assert mock_session.get.call_count == 2

    def test_empty_result(self, mock_session: MagicMock) -> None:
        mock_session.get.return_value = _ok_response(make_page([]))
        client = AllureClient("https://allure.example.com", "tok")
        assert client.get_launches(project_id=99) == []


# ---------------------------------------------------------------------------
# from_settings
# ---------------------------------------------------------------------------


class TestFromSettings:
    def test_from_settings(self, mock_session: MagicMock, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("ALLURE_URL", "https://allure.example.com")
        monkeypatch.setenv("ALLURE_TOKEN", "tok")
        from allure_downloader.config import Settings
        settings = Settings()
        client = AllureClient.from_settings(settings)
        assert client._base_url == "https://allure.example.com"
        assert client._api_token == "tok"
