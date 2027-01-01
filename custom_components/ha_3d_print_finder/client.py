"""Client for the model search service.

This is the only module that knows the service is model-search-mcp and speaks
MCP. Replacing the search backend means replacing this file.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from http import HTTPStatus
import json
import re
from typing import Any
from urllib.parse import urlsplit

import aiohttp
from yarl import URL

from .const import KEY_SITES, RESULTS_PER_SITE, SITE_HOSTS, SORT_ORDERS

# The service allows each site 20 s and retries once after at most 15 s, so a
# slow but healthy search can take close to a minute.
SEARCH_TIMEOUT = aiohttp.ClientTimeout(total=60)
# Listing tools never leaves the service.
CHECK_TIMEOUT = aiohttp.ClientTimeout(total=10)
# Saving a key makes the service try it on the site, with at most two requests
# of up to 20 s each.
KEY_TIMEOUT = aiohttp.ClientTimeout(total=45)

# Fetching a model from its site takes the service up to two minutes, and only
# then the first byte arrives.
FILE_TIMEOUT = aiohttp.ClientTimeout(total=300, sock_read=130)

# /open/<random token>/<file name>, the way the service builds it.
OPEN_PATH = re.compile(r"/open/([\w-]{43})/([A-Za-z0-9_.-]{1,110})", re.ASCII)

# A page of results is tens of kB. The cap keeps a wrong URL that streams
# endless data from filling Home Assistant's memory.
MAX_RESPONSE_BYTES = 4 * 1024 * 1024

SEARCH_TOOL = "search_models"
STATUS_TOOL = "site_status"


class SearchServiceError(Exception):
    """The service answered with something we cannot use."""


class WrongServiceError(SearchServiceError):
    """A working service answered, but it is a different one."""


class CannotConnectError(SearchServiceError):
    """The service could not be reached in time."""


class InvalidAuthError(SearchServiceError):
    """The service refused the access token."""


class KeyRefusedError(SearchServiceError):
    """The site did not accept the key."""


class SiteUnavailableError(SearchServiceError):
    """The site did not answer, so the key could not be checked."""


class KeysNotSupportedError(SearchServiceError):
    """The service is too old to take keys for this site."""


class FileRefusedError(SearchServiceError):
    """The file cannot be had. The code says why."""

    def __init__(self, code: str) -> None:
        """Keep the service's reason."""
        super().__init__(f"The file is not available: {code}")
        self.code = code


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
            raise WrongServiceError("The service does not offer model search")

    async def async_search(
        self,
        query: str,
        sites: list[str],
        *,
        free_only: bool = False,
        sort: str = SORT_ORDERS[0],
        cursor: str | None = None,
    ) -> dict[str, Any]:
        """Search the chosen sites and return cleaned results."""
        arguments: dict[str, Any] = {
            "query": query,
            "sites": sites,
            "limit": RESULTS_PER_SITE,
            "free_only": free_only,
            "sort": sort,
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

    async def async_key_accounts(self) -> dict[str, str | None]:
        """Return the account saved for each site that needs a key, None without one."""
        result = await self._rpc(
            "tools/call", {"name": STATUS_TOOL, "arguments": {}}, CHECK_TIMEOUT
        )
        data = result.get("structuredContent")
        sites = data.get("sites") if isinstance(data, dict) else None
        if not isinstance(sites, list):
            raise SearchServiceError("The service sent an unexpected status")
        accounts: dict[str, str | None] = dict.fromkeys(KEY_SITES)
        for site in sites:
            if (
                isinstance(site, dict)
                and site.get("site") in KEY_SITES
                and site.get("signedIn") is True
            ):
                accounts[site["site"]] = _text(site.get("account")) or site["site"]
        return accounts

    async def async_save_key(
        self, site: str, key: str, user: str | None = None
    ) -> None:
        """Give the service a key. It checks the key with the site first."""
        body = {"key": key}
        if user is not None:
            body["user"] = user
        await self._sign_in("POST", site, body)

    async def async_remove_key(self, site: str) -> None:
        """Make the service forget the key of a site."""
        await self._sign_in("DELETE", site)

    async def async_files(self, site: str, model_id: str) -> list[dict[str, Any]]:
        """Return the files of a model that a slicer can open."""
        data = await self._json(
            "GET", URL("files").with_query(site=site, id=model_id), SEARCH_TIMEOUT
        )
        files = data.get("files")
        if not isinstance(files, list):
            raise SearchServiceError("The service sent an unexpected file list")
        return [
            {
                "id": item["id"],
                "name": _text(item.get("name")) or item["id"],
                "size": _count(item.get("size")),
            }
            for item in files
            if isinstance(item, dict) and _text(item.get("id"))
        ]

    async def async_open(
        self, site: str, model_id: str, file_id: str
    ) -> tuple[str, str]:
        """Ask for a short-lived address of one file. Returns its token and name."""
        data = await self._json(
            "POST",
            URL("open"),
            SEARCH_TIMEOUT,
            {"site": site, "id": model_id, "file": file_id},
        )
        match = OPEN_PATH.fullmatch(_text(data.get("path")) or "")
        if match is None:
            raise SearchServiceError("The service sent an unexpected address")
        return match[1], match[2]

    @asynccontextmanager
    async def async_file(
        self, token: str, name: str, byte_range: str | None
    ) -> AsyncIterator[aiohttp.ClientResponse]:
        """Open the file behind a token from async_open for reading."""
        path = f"/open/{token}/{name}"
        # Both come from an address anybody can type.
        if OPEN_PATH.fullmatch(path) is None:
            raise FileRefusedError("not_found")
        headers = {"Authorization": f"Bearer {self._token}"}
        if byte_range:
            headers["Range"] = byte_range
        try:
            async with self._session.get(
                URL(self._url).join(URL(path[1:])),
                headers=headers,
                timeout=FILE_TIMEOUT,
                allow_redirects=False,
            ) as response:
                if response.status not in (HTTPStatus.OK, HTTPStatus.PARTIAL_CONTENT):
                    raise FileRefusedError("not_found")
                yield response
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnectError("The service could not be reached") from err

    async def _json(
        self,
        method: str,
        path: URL,
        limit: aiohttp.ClientTimeout,
        body: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Call one of the service's own addresses next to /mcp."""
        try:
            async with self._session.request(
                method,
                URL(self._url).join(path),
                json=body,
                headers={"Authorization": f"Bearer {self._token}"},
                timeout=limit,
                allow_redirects=False,
            ) as response:
                status = response.status
                text = await _read_limited(response)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnectError("The service could not be reached") from err
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        code = _text(data.get("code")) if isinstance(data, dict) else None
        # A site that wants a sign-in also answers 401, but with a reason. Only
        # a 401 without one is about our own token.
        if status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN) and code is None:
            raise InvalidAuthError("The access token was refused")
        if code is not None:
            raise FileRefusedError(code)
        if status != HTTPStatus.OK or not isinstance(data, dict):
            # Also an older service, which answers 404 without a reason.
            raise SearchServiceError(f"The service answered {status}")
        return data

    async def _sign_in(
        self, method: str, site: str, body: dict[str, str] | None = None
    ) -> None:
        # /mcp -> /sign-in/<site>
        url = URL(self._url).join(URL(f"sign-in/{site}"))
        try:
            async with self._session.request(
                method,
                url,
                json=body,
                headers={"Authorization": f"Bearer {self._token}"},
                timeout=KEY_TIMEOUT,
                # A redirect could carry the key to a different server.
                allow_redirects=False,
            ) as response:
                status = response.status
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnectError("The service could not be reached") from err
        if status == HTTPStatus.OK:
            return
        if status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
            raise InvalidAuthError("The access token was refused")
        if status == HTTPStatus.UNPROCESSABLE_ENTITY:
            raise KeyRefusedError("The site refused the key")
        if status == HTTPStatus.BAD_GATEWAY:
            raise SiteUnavailableError("The site did not answer")
        if status == HTTPStatus.NOT_FOUND:
            raise KeysNotSupportedError("The service does not take this key")
        raise SearchServiceError(f"The service answered {status}")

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
