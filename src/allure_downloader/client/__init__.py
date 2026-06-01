"""Public re-exports for the client subpackage.

The async client is available as a direct import when httpx is installed::

    from allure_downloader.client.async_http import AsyncAllureClient
"""

from allure_downloader.client.http import AllureClient

__all__ = ["AllureClient"]
