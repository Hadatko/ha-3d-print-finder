"""Config flow for 3D Print Finder."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol
from yarl import URL

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .client import (
    CannotConnectError,
    InvalidAuthError,
    SearchClient,
    SearchServiceError,
)
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

URL_FIELD = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))
# The password type gives the field Home Assistant's own show/hide button.
TOKEN_FIELD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class PrintFinderConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the search service and its access token."""

    VERSION = 1

    async def _async_validate(self, url: str, token: str) -> dict[str, str]:
        """Return form errors, empty when the service accepted the token."""
        try:
            parsed = URL(url)
        except ValueError:
            return {CONF_URL: "invalid_url"}
        if parsed.scheme not in ("http", "https") or not parsed.host:
            return {CONF_URL: "invalid_url"}
        client = SearchClient(async_get_clientsession(self.hass), url, token)
        try:
            await client.async_check()
        except InvalidAuthError:
            return {CONF_TOKEN: "invalid_auth"}
        except CannotConnectError:
            return {"base": "cannot_connect"}
        except SearchServiceError:
            return {"base": "not_search_service"}
        except Exception:
            _LOGGER.exception("Unexpected error while checking the search service")
            return {"base": "unknown"}
        return {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set up the connection."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _stripped(user_input)
            errors = await self._async_validate(data[CONF_URL], data[CONF_TOKEN])
            if not errors:
                return self.async_create_entry(title="3D Print Finder", data=data)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Required(CONF_URL): URL_FIELD,
                        vol.Required(CONF_TOKEN): TOKEN_FIELD,
                    }
                ),
                # The address survives an error, the token is typed again.
                {CONF_URL: (user_input or {}).get(CONF_URL, "")},
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start over when the service refuses the saved token."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the new token."""
        errors: dict[str, str] = {}
        if user_input is not None:
            entry = self._get_reauth_entry()
            token = user_input[CONF_TOKEN].strip()
            errors = await self._async_validate(entry.data[CONF_URL], token)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_TOKEN: token}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_TOKEN): TOKEN_FIELD}),
            errors=errors,
        )


def _stripped(user_input: dict[str, Any]) -> dict[str, str]:
    """Drop spaces and line ends that come along when pasting."""
    return {key: user_input[key].strip() for key in (CONF_URL, CONF_TOKEN)}
