"""Client for the model search service.

This is the only module that knows the service is model-search-mcp and speaks
MCP. Replacing the search backend means replacing this file.
"""

from __future__ import annotations

import asyncio
from http import HTTPStatus
import json
from typing import Any
from urllib.parse import urlsplit

import aiohttp

from .const import RESULTS_PER_SITE, SITE_HOSTS

# The service allows each site 20 s and retries once after at most 15 s, so a
# slow but healthy search can take close to a minute.
SEARCH_TIMEOUT = aiohttp.ClientTimeout(total=60)
# Listing tools never leaves the service.
CHECK_TIMEOUT = aiohttp.ClientTimeout(total=10)

# A page of results is tens of kB. The cap keeps a wrong URL that streams
# endless data from filling Home Assistant's memory.
MAX_RESPONSE_BYTES = 4 * 1024 * 1024

SEARCH_TOOL = "search_models"


class SearchServiceError(Exception):
    """The service answered with something we cannot use."""


class CannotConnectError(SearchServiceError):
    """The service could not be reached in time."""


class InvalidAuthError(SearchServiceError):
    """The service refused the access token."""


class SearchClient:
    """Talks to one model-search-mcp instance."""

    def __init__(self, session: aiohttp.ClientSession, url: str, token: str) -> None:
        """Keep the endpoint and the bearer token."""
        self._session = session
        self._url = url
        self._token = token

    async def async_check(self) -> None:
        """Verify the address, the token, and that it really is the search service."""
        result = await self._rpc("tools/list", {}, CHECK_TIMEOUT)
        tools = result.get("tools")
        if not isinstance(tools, list) or not any(
            isinstance(tool, dict) and tool.get("name") == SEARCH_TOOL for tool in tools
        ):
            raise SearchServiceError("The service does not offer model search")

    async def async_search(
        self,
        query: str,
        sites: list[str],
        *,
        free_only: bool = False,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        """Search the chosen sites and return cleaned results."""
        arguments: dict[str, Any] = {
            "query": query,
            "sites": sites,
            "limit": RESULTS_PER_SITE,
            "free_only": free_only,
            # Matching duplicates loads every model's details, which adds up to
            # 8 s per search and many more requests to the sites.
            "combine_duplicates": False,
        }
        if cursor:
            arguments["cursor"] = cursor
        result = await self._rpc(
            "tools/call", {"name": SEARCH_TOOL, "arguments": arguments}, SEARCH_TIMEOUT
        )
        data = result.get("structuredContent")
        if result.get("isError") or not isinstance(data, dict):
            raise SearchServiceError("The search failed in the service")
        return _clean_search(data)

    async def _rpc(
        self, method: str, params: dict[str, Any], limit: aiohttp.ClientTimeout
    ) -> dict[str, Any]:
        """Send one JSON-RPC call. The service is stateless, so no handshake."""
        try:
            async with self._session.post(
                self._url,
                json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
                headers={
                    "Authorization": f"Bearer {self._token}",
                    "Accept": "application/json, text/event-stream",
                },
                timeout=limit,
                # A redirect could carry the token to a different server.
                allow_redirects=False,
            ) as response:
                if response.status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
                    raise InvalidAuthError("The access token was refused")
                if response.status != HTTPStatus.OK:
                    raise SearchServiceError(f"The service answered {response.status}")
                body = await _read_limited(response)
        except (aiohttp.ClientError, TimeoutError, asyncio.IncompleteReadError) as err:
            raise CannotConnectError("The service could not be reached") from err

        try:
            message = json.loads(body)
        except ValueError as err:
            raise SearchServiceError("The service did not answer with JSON") from err
        result = message.get("result") if isinstance(message, dict) else None
        if not isinstance(result, dict):
            raise SearchServiceError("The service answered with an error")
        return result


async def _read_limited(response: aiohttp.ClientResponse) -> bytes:
    body = bytearray()
    async for chunk in response.content.iter_chunked(64 * 1024):
        body += chunk
        if len(body) > MAX_RESPONSE_BYTES:
            raise SearchServiceError("The service sent too much data")
    return bytes(body)


def _https_url(value: Any, hosts: frozenset[str] | None = None) -> str | None:
    """Return the URL only if it is https and, when given, on one of the hosts."""
    if not isinstance(value, str):
        return None
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if parts.scheme != "https" or not parts.hostname:
        return None
    if hosts is not None and parts.hostname not in hosts:
        return None
    return value


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _count(value: Any) -> int | None:
    # bool is an int in Python, and a true/false is not a number of likes.
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _clean_model(item: Any) -> dict[str, Any] | None:
    """Keep the fields the panel shows. A model without a safe link is dropped."""
    if not isinstance(item, dict):
        return None
    site = item.get("site")
    if not isinstance(site, str) or site not in SITE_HOSTS:
        return None
    url = _https_url(item.get("url"), SITE_HOSTS[site])
    title = _text(item.get("title"))
    if url is None or title is None:
        return None
    author = item.get("author")
    stats = item.get("stats")
    stats = stats if isinstance(stats, dict) else {}
    return {
        "site": site,
        "id": str(item.get("id", "")),
        "url": url,
        "title": title,
        "author": _text(author.get("name")) if isinstance(author, dict) else None,
        # Pictures come from each site's CDN, whose host names change, so only
        # https is required here.
        "thumbnail": _https_url(item.get("thumbnail")),
        "license": _text(item.get("license")),
        "likes": _count(stats.get("likes")),
        "downloads": _count(stats.get("downloads")),
        "paid": item.get("paid") is True,
        "nsfw": item.get("nsfw") is True,
    }


def _clean_search(data: dict[str, Any]) -> dict[str, Any]:
    results = data.get("results")
    sites = data.get("sites")
    if not isinstance(results, list) or not isinstance(sites, list):
        raise SearchServiceError("The service sent an unexpected result")
    return {
        "results": [model for item in results if (model := _clean_model(item))],
        # Only the error code goes to the browser. The service's own wording
        # refers to its private sign-in page, which panel users cannot open.
        "sites": [
            {
                "site": site["site"],
                "ok": site.get("ok") is True,
                "total": _count(site.get("total")),
                "error": _text(site.get("errorCode")),
            }
            for site in sites
            if isinstance(site, dict) and site.get("site") in SITE_HOSTS
        ],
        "next": _text(data.get("next")),
    }
