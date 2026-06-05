"""High-level service facade for the Allure TestOps API.

:class:`AllureService` wraps :class:`~allure_downloader.client.AllureClient`
and provides a batteries-included interface suitable for use as a library
in other projects:

- Convenience constructors: :meth:`AllureService.from_env`,
  :meth:`AllureService.from_settings`
- Built-in ``limit`` and ``status`` filtering on every method
- Context-manager support for automatic session cleanup

Usage::

    # From environment / .env file
    with AllureService.from_env() as svc:
        launches = svc.get_launches(project_id=1, limit=5)
        failed   = svc.get_results(launch_id=launches[0].id, status="failed")
        steps    = svc.get_execution(result_id=failed[0].id)

    # Explicit credentials
    svc = AllureService(url="https://allure.example.com", token="my-token")
    launches = svc.get_launches(project_id=1)
    svc.close()
"""

from __future__ import annotations

from typing import TYPE_CHECKING, List, Optional

from allure_downloader.client import AllureClient
from allure_downloader.models.defect import Defect
from allure_downloader.models.execution import ExecutionStep
from allure_downloader.models.job_run import JobRun
from allure_downloader.models.launch import Launch
from allure_downloader.models.test_result import TestResult
from allure_downloader.processors import DataProcessor

if TYPE_CHECKING:
    from allure_downloader.config import Settings


class AllureService:
    """High-level service for fetching typed data from Allure TestOps.

    Args:
        url:        Base URL of the Allure TestOps instance.
        token:      Personal API token.
        oauth2:     Exchange token for OAuth2 Bearer (default ``False``).
        page_size:  Items per page (default 100).
        timeout:    HTTP timeout in seconds (default 30).
        verify_ssl: Verify TLS certificates (default ``True``).

    Example::

        with AllureService.from_env() as svc:
            launches = svc.get_launches(project_id=1, limit=5)
            failed   = svc.get_results(launch_id=launches[0].id, status="failed")
    """

    def __init__(
        self,
        url: str,
        token: str,
        *,
        oauth2: bool = False,
        page_size: int = 100,
        concurrency: int = 5,
        timeout: int = 30,
        verify_ssl: bool = True,
    ) -> None:
        self._client = AllureClient(
            base_url=url,
            api_token=token,
            oauth2=oauth2,
            page_size=page_size,
            concurrency=concurrency,
            timeout=timeout,
            verify_ssl=verify_ssl,
        )

    @classmethod
    def from_settings(cls, settings: "Settings") -> "AllureService":
        """Construct from a :class:`~allure_downloader.config.Settings` instance.

        Args:
            settings: Populated settings object.

        Returns:
            Ready-to-use :class:`AllureService`.
        """
        return cls(
            url=settings.url,
            token=settings.token,
            oauth2=settings.oauth2,
            page_size=settings.page_size,
            concurrency=settings.concurrency,
            timeout=settings.timeout,
            verify_ssl=settings.verify_ssl,
        )

    @classmethod
    def from_env(cls) -> "AllureService":
        """Construct from environment variables or a ``.env`` file.

        Reads ``ALLURE_URL``, ``ALLURE_TOKEN``, and any optional
        ``ALLURE_*`` settings.

        Returns:
            Ready-to-use :class:`AllureService`.

        Raises:
            pydantic_settings.ValidationError: If required env vars are missing.
        """
        from allure_downloader.config import Settings

        return cls.from_settings(Settings())

    # ------------------------------------------------------------------
    # Resource management
    # ------------------------------------------------------------------

    def close(self) -> None:
        """Close the underlying HTTP session."""
        self._client.close()

    def __enter__(self) -> "AllureService":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Launches
    # ------------------------------------------------------------------

    def get_launches(
        self,
        project_id: int,
        *,
        limit: Optional[int] = None,
        sort: str = "createdDate,desc",
    ) -> List[Launch]:
        """Return launches for a project.

        Args:
            project_id: Allure TestOps project ID.
            limit:      Maximum number of launches to return (default: all).
            sort:       Sort expression.

        Returns:
            List of :class:`~allure_downloader.models.Launch`.
        """
        launches = self._client.get_launches(project_id, sort=sort)
        if limit is not None:
            launches = launches[:limit]
        return launches

    def get_launch(self, launch_id: int) -> Launch:
        """Return a single launch by its ID.

        Args:
            launch_id: Allure TestOps launch ID.

        Returns:
            :class:`~allure_downloader.models.Launch`.
        """
        return self._client.get_launch(launch_id)

    def search_launches(
        self,
        project_id: int,
        rql: str,
        *,
        limit: Optional[int] = None,
        sort: str = "createdDate,desc",
    ) -> List[Launch]:
        """Search launches by RQL expression.

        Args:
            project_id: Allure TestOps project ID.
            rql:        RQL expression, e.g. ``tag="smoke"``.
            limit:      Maximum number of launches to return (default: all).
            sort:       Sort expression.

        Returns:
            List of :class:`~allure_downloader.models.Launch` matching the query.
        """
        launches = self._client.search_launches(project_id, rql, sort=sort)
        if limit is not None:
            launches = launches[:limit]
        return launches

    # ------------------------------------------------------------------
    # Test results
    # ------------------------------------------------------------------

    def get_results(
        self,
        launch_id: int,
        *,
        status: Optional[str] = None,
        limit: Optional[int] = None,
        sort: str = "name,asc",
    ) -> List[TestResult]:
        """Return test results for a launch, with optional filtering.

        Args:
            launch_id: Allure TestOps launch ID.
            status:    Comma-separated status filter, e.g. ``"failed,broken"``.
                       Applied before *limit*.
            limit:     Maximum number of results to return (default: all).
            sort:      Sort expression.

        Returns:
            List of :class:`~allure_downloader.models.TestResult`.
        """
        results = self._client.get_test_results(launch_id, sort=sort)
        if status:
            statuses = [s.strip() for s in status.split(",")]
            results = DataProcessor.filter_by_status(results, statuses)
        if limit is not None:
            results = results[:limit]
        return results

    def get_result(self, result_id: int) -> TestResult:
        """Return a single test result by its ID.

        Args:
            result_id: Allure TestOps test-result ID.

        Returns:
            :class:`~allure_downloader.models.TestResult`.
        """
        return self._client.get_test_result(result_id)

    def search_results(
        self,
        project_id: int,
        rql: str,
        *,
        status: Optional[str] = None,
        limit: Optional[int] = None,
        sort: str = "name,asc",
    ) -> List[TestResult]:
        """Search test results by RQL expression, with optional filtering.

        Args:
            project_id: Allure TestOps project ID.
            rql:        RQL expression, e.g. ``status="failed"``.
            status:     Additional in-memory status filter (comma-separated).
            limit:      Maximum number of results to return (default: all).
            sort:       Sort expression.

        Returns:
            List of :class:`~allure_downloader.models.TestResult` matching the query.
        """
        results = self._client.search_test_results(project_id, rql, sort=sort)
        if status:
            statuses = [s.strip() for s in status.split(",")]
            results = DataProcessor.filter_by_status(results, statuses)
        if limit is not None:
            results = results[:limit]
        return results

    # ------------------------------------------------------------------
    # Execution steps
    # ------------------------------------------------------------------

    def get_execution(
        self,
        result_id: int,
        *,
        limit: Optional[int] = None,
    ) -> List[ExecutionStep]:
        """Return top-level execution steps for a test result.

        Args:
            result_id: Allure TestOps test-result ID.
            limit:     Maximum number of top-level steps (default: all).

        Returns:
            List of :class:`~allure_downloader.models.ExecutionStep`.
        """
        steps = self._client.get_test_result_execution(result_id)
        if limit is not None:
            steps = steps[:limit]
        return steps

    def get_defects(
        self,
        result_id: int,
    ) -> List[Defect]:
        """Return all defects linked to a test result.

        Args:
            result_id: Allure TestOps test-result ID.

        Returns:
            List of :class:`~allure_downloader.models.Defect` (empty if none).
        """
        return self._client.get_test_result_defects(result_id)

    # ------------------------------------------------------------------
    # Job runs
    # ------------------------------------------------------------------

    def get_job_runs(
        self,
        project_id: int,
        *,
        limit: Optional[int] = None,
        sort: str = "createdDate,desc",
    ) -> List[JobRun]:
        """Return job runs for a project.

        Args:
            project_id: Allure TestOps project ID.
            limit:      Maximum number of job runs to return (default: all).
            sort:       Sort expression.

        Returns:
            List of :class:`~allure_downloader.models.JobRun`.
        """
        job_runs = self._client.get_job_runs(project_id, sort=sort)
        if limit is not None:
            job_runs = job_runs[:limit]
        return job_runs

    def get_job_run(self, job_run_id: int) -> JobRun:
        """Return a single job run by its ID.

        Args:
            job_run_id: Allure TestOps job-run ID.

        Returns:
            :class:`~allure_downloader.models.JobRun`.
        """
        return self._client.get_job_run(job_run_id)
