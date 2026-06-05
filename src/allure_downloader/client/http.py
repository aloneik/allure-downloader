"""HTTP client for the Allure TestOps REST API.

This module provides :class:`AllureClient`, the single point of contact for
all Allure TestOps HTTP communication.

Authentication modes
--------------------
Direct (default)
    Every request carries ``Authorization: Api-Token <token>``.

OAuth2
    Pass ``oauth2=True``.  The client exchanges the personal API token for a
    short-lived Bearer token via ``POST /api/uaa/oauth/token`` and then uses
    ``Authorization: Bearer <bearer>`` for all subsequent requests.

Construction from :class:`~allure_downloader.config.Settings`
--------------------------------------------------------------
::

    from allure_downloader.config import Settings
    from allure_downloader.client import AllureClient

    settings = Settings()          # reads from env / .env
    client = AllureClient.from_settings(settings)
"""

from __future__ import annotations

import base64
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import TYPE_CHECKING, Any, Dict, List, Optional

import requests
from requests import Response, Session

from allure_downloader.exceptions import AllureAPIError, AllureAuthError
from allure_downloader.models.defect import Defect
from allure_downloader.models.execution import ExecutionStep
from allure_downloader.models.job_run import JobRun
from allure_downloader.models.launch import Launch
from allure_downloader.models.test_result import TestResult

if TYPE_CHECKING:
    from allure_downloader.config import Settings

logger = logging.getLogger(__name__)


class AllureClient:
    """HTTP client for the Allure TestOps REST API.

    Args:
        base_url:   Base URL of the instance (trailing slash stripped).
        api_token:  Personal API token from User Settings → API Tokens.
        oauth2:     When ``True``, exchange *api_token* for a Bearer token.
        page_size:  Items per paginated page (default 100).
        timeout:    HTTP request timeout in seconds (default 30).
        verify_ssl: Verify TLS certificates (default ``True``).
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
        self._session: Session = requests.Session()

        if oauth2:
            self._exchange_token()

    # ------------------------------------------------------------------
    # Resource management
    # ------------------------------------------------------------------

    def close(self) -> None:
        """Close the underlying HTTP session."""
        self._session.close()

    def __enter__(self) -> "AllureClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Alternative constructor
    # ------------------------------------------------------------------

    @classmethod
    def from_settings(cls, settings: "Settings") -> "AllureClient":
        """Construct an :class:`AllureClient` from a :class:`~allure_downloader.config.Settings` instance.

        Args:
            settings: Populated settings object.

        Returns:
            Ready-to-use :class:`AllureClient`.
        """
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
    # Auth
    # ------------------------------------------------------------------

    def _exchange_token(self) -> None:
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
        response = self._session.post(
            url, headers=headers, data=data, timeout=self.timeout, verify=self.verify_ssl
        )
        self._raise_for_status(response)
        self._bearer_token = response.json()["access_token"]
        logger.debug("Bearer token acquired.")

    def _get_headers(self) -> Dict[str, str]:
        """Return request headers with the appropriate Authorization value."""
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
    def _raise_for_status(response: Response) -> None:
        """Raise a typed exception for non-2xx responses."""
        if response.ok:
            return
        try:
            detail: str = response.json().get("message", response.text[:200])
        except Exception:
            detail = response.text[:200]
        if response.status_code in (401, 403):
            raise AllureAuthError(response.status_code, str(response.url), detail)
        raise AllureAPIError(response.status_code, str(response.url), detail)

    def _get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Perform a single authenticated GET and return the parsed JSON body.

        Args:
            path:   API path relative to *base_url*, e.g. ``/api/rs/launch/42``.
            params: Optional query-string parameters.

        Returns:
            Parsed JSON (``dict`` or ``list``).

        Raises:
            AllureAuthError: On 401 or 403.
            AllureAPIError:  On any other non-2xx status.
        """
        url = self._base_url + path
        logger.debug("GET %s  params=%s", url, params)
        response = self._session.get(
            url,
            headers=self._get_headers(),
            params=params,
            timeout=self.timeout,
            verify=self.verify_ssl,
        )
        self._raise_for_status(response)
        return response.json()

    def _get_paginated(
        self, path: str, params: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Fetch all pages of a Spring-Data-paginated endpoint concurrently.

        Fetches page 0 first to discover ``totalPages``, then spawns up to
        ``self.concurrency`` threads to fetch the remaining pages in parallel.

        Args:
            path:   Paginated API path (e.g. ``/api/rs/launch``).
            params: Base query parameters — must **not** include ``page``.

        Returns:
            Flat list of all items across all pages, in page order.
        """
        base_params = dict(params or {})
        base_params["size"] = self.page_size

        # Fetch first page to learn the total number of pages.
        body = self._get(path, {**base_params, "page": 0})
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

        # Fetch remaining pages in parallel.
        def _fetch_page(p: int) -> List[Dict[str, Any]]:
            page_body = self._get(path, {**base_params, "page": p})
            logger.debug("Page %d/%d fetched", p, total_pages - 1)
            return page_body.get("content", [])

        workers = min(self.concurrency, total_pages - 1)
        page_results: Dict[int, List[Dict[str, Any]]] = {}
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_to_page = {
                executor.submit(_fetch_page, p): p for p in range(1, total_pages)
            }
            for future in as_completed(future_to_page):
                page_results[future_to_page[future]] = future.result()

        for p in range(1, total_pages):
            all_items.extend(page_results[p])

        return all_items

    # ------------------------------------------------------------------
    # Launches
    # ------------------------------------------------------------------

    def get_launches(
        self,
        project_id: int,
        *,
        sort: str = "createdDate,desc",
        **extra_params: Any,
    ) -> List[Launch]:
        """Return all launches for a project.

        Args:
            project_id:    Allure TestOps project ID.
            sort:          Sort expression (default ``createdDate,desc``).
            **extra_params: Additional query parameters forwarded to the API.

        Returns:
            List of :class:`~allure_downloader.models.Launch`.
        """
        params: Dict[str, Any] = {"projectId": project_id, "sort": sort}
        params.update(extra_params)
        return [Launch.from_api_response(r) for r in self._get_paginated("/api/rs/launch", params)]

    def get_launch(self, launch_id: int) -> Launch:
        """Return a single launch by its ID.

        Args:
            launch_id: Allure TestOps launch ID.

        Returns:
            :class:`~allure_downloader.models.Launch`.
        """
        return Launch.from_api_response(self._get(f"/api/rs/launch/{launch_id}"))

    def search_launches(
        self,
        project_id: int,
        rql: str,
        *,
        sort: str = "createdDate,desc",
        **extra_params: Any,
    ) -> List[Launch]:
        """Search launches using the Allure RQL query language.

        Args:
            project_id:    Allure TestOps project ID.
            rql:           RQL expression, e.g. ``tag="smoke"``.
            sort:          Sort expression (default ``createdDate,desc``).
            **extra_params: Additional query parameters.

        Returns:
            List of :class:`~allure_downloader.models.Launch` matching the query.
        """
        params: Dict[str, Any] = {"projectId": project_id, "rql": rql, "sort": sort}
        params.update(extra_params)
        return [Launch.from_api_response(r) for r in self._get_paginated("/api/rs/launch/__search", params)]

    # ------------------------------------------------------------------
    # Test results
    # ------------------------------------------------------------------

    def get_test_results(
        self,
        launch_id: int,
        *,
        sort: str = "name,asc",
        **extra_params: Any,
    ) -> List[TestResult]:
        """Return all test results for a launch.

        Args:
            launch_id:     Allure TestOps launch ID.
            sort:          Sort expression (default ``name,asc``).
            **extra_params: Additional query parameters.

        Returns:
            List of :class:`~allure_downloader.models.TestResult`.
        """
        params: Dict[str, Any] = {"launchId": launch_id, "sort": sort}
        params.update(extra_params)
        return [TestResult.from_api_response(r) for r in self._get_paginated("/api/rs/testresult", params)]

    def get_test_result(self, result_id: int) -> TestResult:
        """Return a single test result by its ID.

        Args:
            result_id: Allure TestOps test-result ID.

        Returns:
            :class:`~allure_downloader.models.TestResult`.
        """
        return TestResult.from_api_response(self._get(f"/api/rs/testresult/{result_id}"))

    def search_test_results(
        self,
        project_id: int,
        rql: str,
        *,
        sort: str = "name,asc",
        **extra_params: Any,
    ) -> List[TestResult]:
        """Search test results using the Allure RQL query language.

        Args:
            project_id:    Allure TestOps project ID.
            rql:           RQL expression, e.g. ``status="failed"``.
            sort:          Sort expression (default ``name,asc``).
            **extra_params: Additional query parameters.

        Returns:
            List of :class:`~allure_downloader.models.TestResult` matching the query.
        """
        params: Dict[str, Any] = {"projectId": project_id, "rql": rql, "sort": sort}
        params.update(extra_params)
        return [TestResult.from_api_response(r) for r in self._get_paginated("/api/rs/testresult/__search", params)]

    def get_test_result_execution(self, result_id: int) -> List[ExecutionStep]:
        """Return top-level execution steps for a test result.

        Args:
            result_id: Allure TestOps test-result ID.

        Returns:
            List of :class:`~allure_downloader.models.ExecutionStep`.
        """
        raw = self._get(f"/api/rs/testresult/{result_id}/execution")
        return [ExecutionStep.from_api_response(s) for s in raw.get("steps", [])]

    def get_test_result_defects(self, result_id: int) -> List[Defect]:
        """Return all defects linked to a test result.

        Args:
            result_id: Allure TestOps test-result ID.

        Returns:
            List of :class:`~allure_downloader.models.Defect` (empty if none).
        """
        try:
            items = self._get_paginated(f"/api/rs/testresult/{result_id}/defect")
        except AllureAPIError as exc:
            if exc.status_code == 404:
                return []
            raise
        return [Defect.from_api_response(item) for item in items]

    # ------------------------------------------------------------------
    # Job runs
    # ------------------------------------------------------------------

    def get_job_runs(
        self,
        project_id: int,
        *,
        sort: str = "createdDate,desc",
        **extra_params: Any,
    ) -> List[JobRun]:
        """Return all job runs for a project.

        Args:
            project_id:    Allure TestOps project ID.
            sort:          Sort expression (default ``createdDate,desc``).
            **extra_params: Additional query parameters forwarded to the API.

        Returns:
            List of :class:`~allure_downloader.models.JobRun`.
        """
        params: Dict[str, Any] = {"projectId": project_id, "sort": sort}
        params.update(extra_params)
        return [JobRun.from_api_response(r) for r in self._get_paginated("/api/rs/jobrun", params)]

    def get_job_run(self, job_run_id: int) -> JobRun:
        """Return a single job run by its ID.

        Args:
            job_run_id: Allure TestOps job-run ID.

        Returns:
            :class:`~allure_downloader.models.JobRun`.
        """
        return JobRun.from_api_response(self._get(f"/api/rs/jobrun/{job_run_id}"))
