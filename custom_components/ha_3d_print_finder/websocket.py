"""WebSocket commands the panel uses.

The browser never talks to the search service itself, so the access token
stays in Home Assistant.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .client import CannotConnectError, InvalidAuthError, SearchServiceError
from .const import DOMAIN, MAX_CURSOR_LENGTH, MAX_QUERY_LENGTH, SITE_HOSTS


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_search)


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
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_error(msg["id"], "not_loaded", "3D Print Finder is not set up")
        return
    entry = entries[0]
    try:
        result = await entry.runtime_data.async_search(
            msg["query"],
            msg["sites"],
            free_only=msg["free_only"],
            cursor=msg.get("cursor"),
        )
    except InvalidAuthError as err:
        # The token was changed after setup; ask an administrator for the new one.
        entry.async_start_reauth(hass)
        connection.send_error(msg["id"], "invalid_auth", str(err))
    except CannotConnectError as err:
        connection.send_error(msg["id"], "cannot_connect", str(err))
    except SearchServiceError as err:
        connection.send_error(msg["id"], "search_failed", str(err))
    else:
        connection.send_result(msg["id"], result)
