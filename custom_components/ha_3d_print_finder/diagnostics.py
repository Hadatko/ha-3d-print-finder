"""Diagnostics a person can attach to an issue."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from . import PrintFinderConfigEntry
from .client import SearchServiceError


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: PrintFinderConfigEntry
) -> dict[str, Any]:
    """Say what works, without the address, the token or any account name."""
    try:
        accounts = await entry.runtime_data.async_key_accounts()
    except SearchServiceError as err:
        return {"service": type(err).__name__}
    return {
        "service": "ok",
        "key_saved": {site: account is not None for site, account in accounts.items()},
    }
