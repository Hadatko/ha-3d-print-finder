"""The address a slicer downloads a model file from."""

from __future__ import annotations

from http import HTTPStatus

from aiohttp import web

from homeassistant.components.http import KEY_HASS, HomeAssistantView

from .client import SearchServiceError
from .const import DOMAIN

OPEN_URL = f"/api/{DOMAIN}/open"


class OpenFileView(HomeAssistantView):
    """Pass one model file from the search service to a slicer."""

    url = f"{OPEN_URL}/{{token}}/{{name}}"
    name = f"api:{DOMAIN}:open"
    # OrcaSlicer downloads the address without any sign-in, and takes the file
    # name from its end, so a signed path (?authSig=…) would break the name.
    # Instead, a signed-in user asks for a random token over the WebSocket. It
    # opens one file and the service forgets it after five minutes.
    requires_auth = False

    async def get(
        self, request: web.Request, token: str, name: str
    ) -> web.StreamResponse:
        """Stream the file."""
        entries = request.app[KEY_HASS].config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        answer: web.StreamResponse | None = None
        try:
            async with entries[0].runtime_data.async_file(
                token, name, request.headers.get("Range")
            ) as source:
                answer = web.StreamResponse(
                    status=source.status,
                    headers={
                        # Never the type from outside: a browser must save the
                        # file and not show it as a page of Home Assistant.
                        "Content-Type": "application/octet-stream",
                        "Content-Disposition": "attachment",
                        "X-Content-Type-Options": "nosniff",
                        "Cache-Control": "no-store",
                    }
                    | {
                        key: source.headers[key]
                        for key in ("Content-Length", "Content-Range")
                        if key in source.headers
                    },
                )
                await answer.prepare(request)
                async for chunk in source.content.iter_chunked(64 * 1024):
                    await answer.write(chunk)
                await answer.write_eof()
        except SearchServiceError:
            if answer is None or not answer.prepared:
                return web.Response(status=HTTPStatus.NOT_FOUND)
            # Part of the file is already out. Cut the connection, so the
            # slicer sees a failed download and not a shorter model.
            if request.transport is not None:
                request.transport.close()
        return answer
