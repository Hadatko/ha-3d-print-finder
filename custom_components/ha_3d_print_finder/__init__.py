"""3D Print Finder: search several 3D model sites from Home Assistant."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryError,
    ConfigEntryNotReady,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .client import (
    CannotConnectError,
    InvalidAuthError,
    SearchClient,
    SearchServiceError,
    WrongServiceError,
)
from .const import DOMAIN
from .http import OpenFileView
from .websocket import async_register_commands

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PANEL_URL_PATH = "3d-print-finder"
PANEL_ELEMENT = "ha-3d-print-finder-panel"
STATIC_URL = f"/{DOMAIN}_static"

type PrintFinderConfigEntry = ConfigEntry[SearchClient]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register what Home Assistant cannot unregister again.

    Static paths, views and WebSocket commands stay for the whole run, so they belong
    here. In async_setup_entry a reload would register them twice.
    """
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                STATIC_URL, str(Path(__file__).parent / "frontend"), cache_headers=False
            )
        ]
    )
    async_register_commands(hass)
    hass.http.register_view(OpenFileView)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PrintFinderConfigEntry) -> bool:
    """Check the search service and add the sidebar panel."""
    client = SearchClient(
        async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_TOKEN]
    )
    try:
        await client.async_check()
    except InvalidAuthError as err:
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN, translation_key="invalid_auth"
        ) from err
    except CannotConnectError as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="cannot_connect"
        ) from err
    except WrongServiceError as err:
        # Asking again will not turn it into the right one.
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key="not_search_service"
        ) from err
    except SearchServiceError as err:
        # An error page, such as a proxy's 502 while the service starts.
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="not_search_service"
        ) from err
    entry.runtime_data = client

    integration = await async_get_integration(hass, DOMAIN)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_ELEMENT,
        # The version in the address makes browsers load the new file after an
        # update instead of a copy they kept.
        module_url=f"{STATIC_URL}/panel.js?v={integration.version}",
        sidebar_title="3D Print Finder",
        sidebar_icon="mdi:printer-3d",
        # Searching is open to every signed-in user. Anything that reaches a
        # printer has to check permissions in its own WebSocket command.
        require_admin=False,
    )
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: PrintFinderConfigEntry
) -> bool:
    """Remove the sidebar panel."""
    frontend.async_remove_panel(hass, PANEL_URL_PATH)
    return True
