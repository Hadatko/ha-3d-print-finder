"""WebSocket commands the panel uses.

The browser never talks to the search service itself, so the access token
stays in Home Assistant.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .client import (
    CannotConnectError,
    FileRefusedError,
    InvalidAuthError,
    SearchClient,
    SearchServiceError,
)
from .const import (
    DOMAIN,
    FILE_SITES,
    MAX_CURSOR_LENGTH,
    MAX_ID_LENGTH,
    MAX_QUERY_LENGTH,
    SITE_HOSTS,
    SORT_ORDERS,
)
from .http import OPEN_URL

MODEL = {
    vol.Required("site"): vol.In(FILE_SITES),
    vol.Required("model"): vol.All(str, vol.Length(min=1, max=MAX_ID_LENGTH)),
}


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_search)
    websocket_api.async_register_command(hass, ws_files)
    websocket_api.async_register_command(hass, ws_open)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/search",
        vol.Required("query"): vol.All(
            str, vol.Strip, vol.Length(min=1, max=MAX_QUERY_LENGTH)
        ),
        # At least one: the service reads an empty list as "all sites", which is
        # the opposite of what a person with every box unticked asked for.
        vol.Required("sites"): vol.All(
            [vol.In(list(SITE_HOSTS))], vol.Length(min=1), vol.Unique()
        ),
        vol.Optional("free_only", default=False): bool,
        vol.Optional("sort", default=SORT_ORDERS[0]): vol.In(SORT_ORDERS),
        vol.Optional("cursor"): vol.All(str, vol.Length(max=MAX_CURSOR_LENGTH)),
    }
)
@websocket_api.async_response
async def ws_search(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Search the chosen sites."""

    async def search(client: SearchClient) -> dict[str, Any]:
        return await client.async_search(
            msg["query"],
            msg["sites"],
            free_only=msg["free_only"],
            sort=msg["sort"],
            cursor=msg.get("cursor"),
        )

    await _answer(hass, connection, msg, search)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/files"} | MODEL)
@websocket_api.async_response
async def ws_files(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List the files of a model that OrcaSlicer can open."""

    async def files(client: SearchClient) -> dict[str, Any]:
        return {"files": await client.async_files(msg["site"], msg["model"])}

    await _answer(hass, connection, msg, files)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/open"}
    | MODEL
    | {vol.Required("file"): vol.All(str, vol.Length(min=1, max=MAX_ID_LENGTH))}
)
@websocket_api.async_response
async def ws_open(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return a short-lived address of one file, for OrcaSlicer to download."""

    async def open_file(client: SearchClient) -> dict[str, Any]:
        token, name = await client.async_open(msg["site"], msg["model"], msg["file"])
        return {"path": f"{OPEN_URL}/{token}/{name}"}

    await _answer(hass, connection, msg, open_file)


async def _answer(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    ask: Callable[[SearchClient], Awaitable[dict[str, Any]]],
) -> None:
    """Send what the service says, or an error code the panel can translate."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_error(msg["id"], "not_loaded", "3D Print Finder is not set up")
        return
    entry = entries[0]
    try:
        result = await ask(entry.runtime_data)
    except InvalidAuthError as err:
        # The token was changed after setup; ask an administrator for the new one.
        entry.async_start_reauth(hass)
        connection.send_error(msg["id"], "invalid_auth", str(err))
    except CannotConnectError as err:
        connection.send_error(msg["id"], "cannot_connect", str(err))
    except FileRefusedError as err:
        connection.send_error(msg["id"], err.code, str(err))
    except SearchServiceError as err:
        connection.send_error(msg["id"], "search_failed", str(err))
    else:
        connection.send_result(msg["id"], result)
