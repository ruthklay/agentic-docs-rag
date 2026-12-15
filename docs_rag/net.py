"""Retry HTTP requests that fail at the network level.

Some networks (filters, proxies, antivirus) reset a new HTTPS connection now and then.
The API SDKs retry on HTTP errors (429/5xx) but not on a dropped connection, so we
patch httpx to retry a request a few times when no response was received at all.
"""

from __future__ import annotations

import asyncio
import time

import httpx

RETRYABLE = (httpx.ConnectError, httpx.RemoteProtocolError, httpx.ReadError, httpx.WriteError)
ATTEMPTS = 4
_installed = False


def install_http_retries() -> None:
    global _installed
    if _installed:
        return
    _installed = True

    sync_handle = httpx.HTTPTransport.handle_request
    async_handle = httpx.AsyncHTTPTransport.handle_async_request

    def handle_request(self, request):
        for attempt in range(1, ATTEMPTS + 1):
            try:
                return sync_handle(self, request)
            except RETRYABLE:
                if attempt == ATTEMPTS:
                    raise
                time.sleep(0.5 * attempt)

    async def handle_async_request(self, request):
        for attempt in range(1, ATTEMPTS + 1):
            try:
                return await async_handle(self, request)
            except RETRYABLE:
                if attempt == ATTEMPTS:
                    raise
                await asyncio.sleep(0.5 * attempt)

    httpx.HTTPTransport.handle_request = handle_request
    httpx.AsyncHTTPTransport.handle_async_request = handle_async_request
