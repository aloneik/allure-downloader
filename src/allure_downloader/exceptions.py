"""Custom exceptions for the Allure TestOps downloader."""

from __future__ import annotations


class AllureAPIError(Exception):
    """Raised when the Allure TestOps API returns a non-2xx response."""

    def __init__(self, status_code: int, url: str, message: str = "") -> None:
        self.status_code = status_code
        self.url = url
        super().__init__(f"HTTP {status_code} for {url}: {message}")


class AllureAuthError(AllureAPIError):
    """Raised for authentication or authorization failures (HTTP 401 / 403)."""
