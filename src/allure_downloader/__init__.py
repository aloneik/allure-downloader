"""Allure TestOps downloader package.

Async support requires the optional ``httpx`` dependency::

    pip install allure-downloader[async]

Then import directly::

    from allure_downloader.client.async_http import AsyncAllureClient
"""

from importlib.metadata import version, PackageNotFoundError

try:
    __version__: str = version("allure-downloader")
except PackageNotFoundError:
    __version__ = "0.0.0"

from allure_downloader.client import AllureClient
from allure_downloader.exceptions import AllureAPIError, AllureAuthError
from allure_downloader.models import ExecutionStep, Launch, TestResult
from allure_downloader.processors import DataProcessor
from allure_downloader.service import AllureService

__all__ = [
    "__version__",
    "AllureClient",
    "AllureService",
    "AllureAPIError",
    "AllureAuthError",
    "DataProcessor",
    "ExecutionStep",
    "Launch",
    "TestResult",
]
