"""Async HTTP client for the Allure TestOps REST API.

Requires the ``async`` extra::

    pip install allure-downloader[async]

which installs ``httpx``.

Authentication modes
--------------------
Direct (default)
    Every request carries ``Authorization: Api-Token <token>``.

OAuth2
    Pass ``oauth2=True``.  The client lazily exchanges the personal API token
    for a short-lived Bearer token on the first request.

Usage::

    async with AsyncAllureClient(url, token) as client:
        launches = await client.get_launches(project_id=1)
        results  = await client.get_test_results(launch_id=launches[0].id)
"""

from __future__ import annotations

import asyncio
import base64
import logging
from typing import TYPE_CHECKING, Any, Dict, List, Optional

try:
    import httpx
except ImportError as _exc:  # pragma: no cover
    raise ImportError(
        "AsyncAllureClient requires httpx. "
        "Install it with: pip install allure-downloader[async]"
    ) from _exc

from allure_downloader.exceptions import AllureAPIError, AllureAuthError
from allure_downloader.models.execution import ExecutionStep
from allure_downloader.models.job_run import JobRun
from allure_downloader.models.launch import Launch
from allure_downloader.models.test_result import TestResult

if TYPE_CHECKING:
    from allure_downloader.config import Settings

logger = logging.getLogger(__name__)


class AsyncAllureClient:
    """Async HTTP client for the Allure TestOps REST API.

    Drop-in async counterpart of :class:`~allure_downloader.client.AllureClient`.
    Uses ``httpx.AsyncClient`` internally.

    Args:
        base_url:   Base URL of the instance (trailing slash stripped).
        api_token:  Personal API token from User Settings → API Tokens.
        oauth2:     When ``True``, lazily exchange *api_token* for a Bearer token.
        page_size:  Items per paginated page (default 100).
        timeout:    HTTP request timeout in seconds (default 30).
        verify_ssl: Verify TLS certificates (default ``True``).

    Example::

        async with AsyncAllureClient(url, token) as client:
            launches = await client.get_launches(project_id=1)
            failed   = await client.get_test_results(launch_id=launches[0].id)
    """

    _UAA_TOKEN_PATH = "/api/uaa/oauth/token"
    _UAA_BASIC = base64.b64encode(b"acme:acmesecret").decode()

    def __init__(
        self,
        base_url: str,
        api_token: str,
        *,
        oauth2: bool = False,
        page_size: int = 100,
        concurrency: int = 5,
        timeout: int = 30,
        verify_ssl: bool = True,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_token = api_token
        self._oauth2 = oauth2
        self._bearer_token: Optional[str] = None
        self.page_size = page_size
        self.concurrency = concurrency
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        self._client: httpx.AsyncClient = httpx.AsyncClient(verify=verify_ssl)

    @classmethod
    def from_settings(cls, settings: "Settings") -> "AsyncAllureClient":
        """Construct from a :class:`~allure_downloader.config.Settings` instance."""
        return cls(
            base_url=settings.url,
            api_token=settings.token,
            oauth2=settings.oauth2,
            page_size=settings.page_size,
            concurrency=settings.concurrency,
            timeout=settings.timeout,
            verify_ssl=settings.verify_ssl,
        )

    # ------------------------------------------------------------------
    # Resource management
    # ------------------------------------------------------------------

    async def close(self) -> None:
        """Close the underlying async HTTP session."""
        await self._client.aclose()

    async def __aenter__(self) -> "AsyncAllureClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    # ------------------------------------------------------------------
    # Auth
    # ------------------------------------------------------------------

    async def _ensure_token(self) -> None:
        """Lazily exchange API token for a Bearer token if oauth2 is enabled."""
        if self._oauth2 and self._bearer_token is None:
            await self._exchange_token()

    async def _exchange_token(self) -> None:
        """Exchange the personal API token for an OAuth2 Bearer token."""
        url = self._base_url + self._UAA_TOKEN_PATH
        headers = {
            "Authorization": f"Basic {self._UAA_BASIC}",
            "Content-Type": "application/x-www-form-urlencoded",
        }
        data = {
            "token": self._api_token,
            "scope": "openid",
            "grant_type": "apitoken",
        }
        logger.debug("Exchanging API token for Bearer token via %s", url)
        response = await self._client.post(
            url, headers=headers, data=data, timeout=self.timeout
        )
        self._raise_for_status(response)
        self._bearer_token = response.json()["access_token"]
        logger.debug("Bearer token acquired.")

    def _get_headers(self) -> Dict[str, str]:
        if self._oauth2 and self._bearer_token:
            auth_value = f"Bearer {self._bearer_token}"
        else:
            auth_value = f"Api-Token {self._api_token}"
        return {
            "Authorization": auth_value,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    # ------------------------------------------------------------------
    # HTTP primitives
    # ------------------------------------------------------------------

    @staticmethod
    def _raise_for_status(response: "httpx.Response") -> None:
        """Raise a typed exception for non-2xx responses."""
        if response.is_success:
            return
        try:
            detail: str = response.json().get("message", response.text[:200])
        except Exception:
            detail = response.text[:200]
        if response.status_code in (401, 403):
            raise AllureAuthError(response.status_code, str(response.url), detail)
        raise AllureAPIError(response.status_code, str(response.url), detail)

    async def _get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Perform a single authenticated GET and return the parsed JSON body."""
        await self._ensure_token()
        url = self._base_url + path
        logger.debug("GET %s  params=%s", url, params)
        response = await self._client.get(
            url, headers=self._get_headers(), params=params, timeout=self.timeout
        )
        self._raise_for_status(response)
        return response.json()

    async def _get_paginated(
        self, path: str, params: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Fetch all pages of a Spring-Data-paginated endpoint concurrently.

        Fetches page 0 first to discover ``totalPages``, then uses
        ``asyncio.gather`` to fetch the remaining pages in parallel, bounded
        by a :class:`asyncio.Semaphore` of size ``self.concurrency``.

        Args:
            path:   Paginated API path.
            params: Base query parameters — must **not** include ``page``.

        Returns:
            Flat list of all items across all pages, in page order.
        """
        base_params = dict(params or {})
        base_params["size"] = self.page_size

        # Fetch first page to learn the total number of pages.
        body = await self._get(path, {**base_params, "page": 0})
        all_items: List[Dict[str, Any]] = list(body.get("content", []))
        total_pages: int = body.get("totalPages", 1)
        logger.debug(
            "Page 0/%d — %d/%s items fetched",
            total_pages - 1,
            len(all_items),
            body.get("totalElements", "?"),
        )

        if total_pages <= 1:
            return all_items

        # Fetch remaining pages concurrently, honouring self.concurrency.
        semaphore = asyncio.Semaphore(self.concurrency)

        async def _fetch_page(p: int) -> List[Dict[str, Any]]:
            async with semaphore:
                page_body = await self._get(path, {**base_params, "page": p})
                logger.debug("Page %d/%d fetched", p, total_pages - 1)
                return page_body.get("content", [])

        page_contents = await asyncio.gather(
            *[_fetch_page(p) for p in range(1, total_pages)]
        )
        for page_content in page_contents:
            all_items.extend(page_content)

        return all_items

    # ------------------------------------------------------------------
    # Launches
    # ------------------------------------------------------------------

    async def get_launches(
        self,
        project_id: int,
        *,
        sort: str = "createdDate,desc",
        **extra_params: Any,
    ) -> List[Launch]:
        """Return all launches for a project.

        Args:
            project_id:     Allure TestOps project ID.
            sort:           Sort expression (default ``createdDate,desc``).
            **extra_params: Additional query parameters forwarded to the API.

        Returns:
            List of :class:`~allure_downloader.models.Launch`.
        """
        params: Dict[str, Any] = {"projectId": project_id, "sort": sort}
        params.update(extra_params)
        return [Launch.from_api_response(r) for r in await self._get_paginated("/api/rs/launch", params)]

    async def get_launch(self, launch_id: int) -> Launch:
        """Return a single launch by its ID.

        Args:
            launch_id: Allure TestOps launch ID.

        Returns:
            :class:`~allure_downloader.models.Launch`.
        """
        return Launch.from_api_response(await self._get(f"/api/rs/launch/{launch_id}"))

    async def search_launches(
        self,
        project_id: int,
        rql: str,
        *,
        sort: str = "createdDate,desc",
        **extra_params: Any,
    ) -> List[Launch]:
        """Search launches using the Allure RQL query language.

        Args:
            project_id:     Allure TestOps project ID.
            rql:            RQL expression, e.g. ``tag="smoke"``.
            sort:           Sort expression (default ``createdDate,desc``).
            **extra_params: Additional query parameters.

        Returns:
            List of :class:`~allure_downloader.models.Launch` matching the query.
        """
        params: Dict[str, Any] = {"projectId": project_id, "rql": rql, "sort": sort}
        params.update(extra_params)
        return [Launch.from_api_response(r) for r in await self._get_paginated("/api/rs/launch/__search", params)]

    # ------------------------------------------------------------------
    # Test results
    # ------------------------------------------------------------------

    async def get_test_results(
        self,
        launch_id: int,
        *,
        sort: str = "name,asc",
        **extra_params: Any,
    ) -> List[TestResult]:
        """Return all test results for a launch.

        Args:
            launch_id:      Allure TestOps launch ID.
            sort:           Sort expression (default ``name,asc``).
            **extra_params: Additional query parameters.

        Returns:
            List of :class:`~allure_downloader.models.TestResult`.
        """
        params: Dict[str, Any] = {"launchId": launch_id, "sort": sort}
        params.update(extra_params)
        return [TestResult.from_api_response(r) for r in await self._get_paginated("/api/rs/testresult", params)]

    async def get_test_result(self, result_id: int) -> TestResult:
        """Return a single test result by its ID.

        Args:
            result_id: Allure TestOps test-result ID.

        Returns:
            :class:`~allure_downloader.models.TestResult`.
        """
        return TestResult.from_api_response(await self._get(f"/api/rs/testresult/{result_id}"))

    async def search_test_results(
        self,
        project_id: int,
        rql: str,
        *,
        sort: str = "name,asc",
        **extra_params: Any,
    ) -> List[TestResult]:
        """Search test results using the Allure RQL query language.

        Args:
            project_id:     Allure TestOps project ID.
            rql:            RQL expression, e.g. ``status="failed"``.
            sort:           Sort expression (default ``name,asc``).
            **extra_params: Additional query parameters.

        Returns:
            List of :class:`~allure_downloader.models.TestResult` matching the query.
        """
        params: Dict[str, Any] = {"projectId": project_id, "rql": rql, "sort": sort}
        params.update(extra_params)
        return [TestResult.from_api_response(r) for r in await self._get_paginated("/api/rs/testresult/__search", params)]

    async def get_test_result_execution(self, result_id: int) -> List[ExecutionStep]:
        """Return top-level execution steps for a test result.

        Args:
            result_id: Allure TestOps test-result ID.

        Returns:
            List of :class:`~allure_downloader.models.ExecutionStep`.
        """
        raw = await self._get(f"/api/rs/testresult/{result_id}/execution")
        return [ExecutionStep.from_api_response(s) for s in raw.get("steps", [])]

    # ------------------------------------------------------------------
    # Job runs
    # ------------------------------------------------------------------

    async def get_job_runs(
        self,
        project_id: int,
        *,
        sort: str = "createdDate,desc",
        **extra_params: Any,
    ) -> List[JobRun]:
        """Return all job runs for a project.

        Args:
            project_id:     Allure TestOps project ID.
            sort:           Sort expression (default ``createdDate,desc``).
            **extra_params: Additional query parameters forwarded to the API.

        Returns:
            List of :class:`~allure_downloader.models.JobRun`.
        """
        params: Dict[str, Any] = {"projectId": project_id, "sort": sort}
        params.update(extra_params)
        return [JobRun.from_api_response(r) for r in await self._get_paginated("/api/rs/jobrun", params)]

    async def get_job_run(self, job_run_id: int) -> JobRun:
        """Return a single job run by its ID.

        Args:
            job_run_id: Allure TestOps job-run ID.

        Returns:
            :class:`~allure_downloader.models.JobRun`.
        """
        return JobRun.from_api_response(await self._get(f"/api/rs/jobrun/{job_run_id}"))
