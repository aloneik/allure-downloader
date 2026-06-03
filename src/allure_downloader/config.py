"""Application configuration via pydantic-settings.

Values are read from environment variables or a ``.env`` file in the
current working directory.  All variable names are prefixed with ``ALLURE_``.

Example ``.env`` file::

    ALLURE_URL=https://allure.example.com
    ALLURE_TOKEN=my-api-token
"""

from __future__ import annotations

from pydantic import AnyHttpUrl, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the Allure TestOps downloader.

    Attributes:
        url:        Base URL of the Allure TestOps instance.
        token:      Personal API token (User Settings → API Tokens).
        oauth2:     When *True*, exchange *token* for an OAuth2 Bearer token.
        page_size:  Number of items per API page (1–1000).
        timeout:    HTTP request timeout in seconds.
        verify_ssl: Whether to verify TLS certificates.
    """

    model_config = SettingsConfigDict(
        env_prefix="ALLURE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    url: str = Field(..., description="Allure TestOps base URL.")
    token: str = Field(..., description="Allure TestOps API token.")
    oauth2: bool = Field(False, description="Use OAuth2 Bearer token exchange.")
    page_size: int = Field(100, ge=1, le=1000, description="Items per page.")
    concurrency: int = Field(5, ge=1, description="Max concurrent page-fetch requests.")
    timeout: int = Field(30, ge=1, description="HTTP timeout in seconds.")
    verify_ssl: bool = Field(True, description="Verify TLS certificates.")

    @field_validator("url")
    @classmethod
    def _strip_trailing_slash(cls, v: str) -> str:
        return v.rstrip("/")
