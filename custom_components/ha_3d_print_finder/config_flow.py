"""Config flow for 3D Print Finder."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from yarl import URL

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_API_KEY, CONF_TOKEN, CONF_URL, CONF_USERNAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .client import (
    CannotConnectError,
    InvalidAuthError,
    KeyRefusedError,
    KeysNotSupportedError,
    SearchClient,
    SearchServiceError,
    SiteUnavailableError,
)
from .const import DOMAIN, KEY_SITES, KEY_SITES_WITH_USER

CONF_REMOVE = "remove"

URL_FIELD = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))
# The password type gives the field Home Assistant's own show/hide button.
SECRET_FIELD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))

CONNECTION_SCHEMA = vol.Schema(
    {vol.Required(CONF_URL): URL_FIELD, vol.Required(CONF_TOKEN): SECRET_FIELD}
)
# Given as a placeholder, because translated texts must not hold addresses.
EXAMPLE_URL = {"example": "http://<address>:8190/mcp"}


async def _async_validate(hass: HomeAssistant, url: str, token: str) -> dict[str, str]:
    """Return form errors, empty when the service accepted the token."""
    try:
        parsed = URL(url)
    except ValueError:
        return {CONF_URL: "invalid_url"}
    if parsed.scheme not in ("http", "https") or not parsed.host:
        return {CONF_URL: "invalid_url"}
    try:
        await SearchClient(async_get_clientsession(hass), url, token).async_check()
    except InvalidAuthError:
        return {CONF_TOKEN: "invalid_auth"}
    except CannotConnectError:
        return {"base": "cannot_connect"}
    except SearchServiceError:
        return {"base": "not_search_service"}
    return {}


class PrintFinderConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the search service and its access token."""

    VERSION = 1
    MINOR_VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the flow that manages the keys of the model sites."""
        return SiteKeysFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set up the connection."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _stripped(user_input)
            errors = await _async_validate(self.hass, data[CONF_URL], data[CONF_TOKEN])
            if not errors:
                return self.async_create_entry(title="3D Print Finder", data=data)
        return self._connection_form("user", (user_input or {}).get(CONF_URL), errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Move to another address of the service.

        The token is asked for again: the saved one must not go to a new address
        on its own.
        """
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _stripped(user_input)
            errors = await _async_validate(self.hass, data[CONF_URL], data[CONF_TOKEN])
            if not errors:
                return self.async_update_reload_and_abort(entry, data_updates=data)
        url = (user_input or entry.data)[CONF_URL]
        return self._connection_form("reconfigure", url, errors)

    def _connection_form(
        self, step_id: str, url: str | None, errors: dict[str, str]
    ) -> ConfigFlowResult:
        return self.async_show_form(
            step_id=step_id,
            # The address survives an error, the token is typed again.
            data_schema=self.add_suggested_values_to_schema(
                CONNECTION_SCHEMA, {CONF_URL: url or ""}
            ),
            description_placeholders=EXAMPLE_URL,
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
            errors = await _async_validate(self.hass, entry.data[CONF_URL], token)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_TOKEN: token}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_TOKEN): SECRET_FIELD}),
            errors=errors,
        )


class SiteKeysFlow(OptionsFlow):
    """Hand the keys of the model sites over to the search service.

    Nothing is saved in Home Assistant. Home Assistant lets only administrators
    open an options flow.
    """

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the site."""
        return self.async_show_menu(step_id="init", menu_options=list(KEY_SITES))

    async def async_step_thingiverse(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Key for Thingiverse."""
        return await self._async_step_site("thingiverse", user_input)

    async def async_step_cults3d(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """User name and key for Cults3D."""
        return await self._async_step_site("cults3d", user_input)

    async def async_step_myminifactory(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Key for MyMiniFactory."""
        return await self._async_step_site("myminifactory", user_input)

    async def _async_step_site(
        self, site: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        data = self.config_entry.data
        # Not runtime_data: the entry may be waiting for a retry and have none.
        client = SearchClient(
            async_get_clientsession(self.hass), data[CONF_URL], data[CONF_TOKEN]
        )
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await _async_apply(client, site, user_input)
            if not errors:
                return self.async_create_entry(data=dict(self.config_entry.options))

        try:
            account = (await client.async_key_accounts())[site]
        except SearchServiceError as err:
            # After a failed save the form stays, so the same flow can go on
            # once the service is back.
            if not errors:
                wrong_token = isinstance(err, InvalidAuthError)
                return self.async_abort(
                    reason="invalid_auth" if wrong_token else "cannot_connect"
                )
            account = None

        fields: dict[vol.Marker, Any] = {}
        if site in KEY_SITES_WITH_USER:
            fields[vol.Optional(CONF_USERNAME)] = TextSelector()
        # Optional, because a saved key can be removed without typing one.
        fields[vol.Optional(CONF_API_KEY)] = SECRET_FIELD
        if account is not None or (user_input or {}).get(CONF_REMOVE):
            fields[vol.Optional(CONF_REMOVE, default=False)] = BooleanSelector()
        return self.async_show_form(
            step_id=site,
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(fields),
                {CONF_USERNAME: (user_input or {}).get(CONF_USERNAME, "")},
            ),
            description_placeholders={
                "key_page": KEY_SITES[site],
                "saved": account or "–",
            },
            errors=errors,
        )


async def _async_apply(
    client: SearchClient, site: str, user_input: dict[str, Any]
) -> dict[str, str]:
    """Save or remove a key and return form errors."""
    key = user_input.get(CONF_API_KEY, "").strip()
    user = user_input.get(CONF_USERNAME, "").strip()
    try:
        if user_input.get(CONF_REMOVE):
            await client.async_remove_key(site)
            return {}
        if site in KEY_SITES_WITH_USER and not user:
            return {CONF_USERNAME: "required"}
        if not key:
            return {CONF_API_KEY: "required"}
        await client.async_save_key(site, key, user or None)
    except KeyRefusedError:
        return {"base": "key_refused"}
    except SiteUnavailableError:
        return {"base": "site_unavailable"}
    except KeysNotSupportedError:
        return {"base": "keys_not_supported"}
    except InvalidAuthError:
        return {"base": "invalid_auth"}
    except CannotConnectError:
        return {"base": "cannot_connect"}
    except SearchServiceError:
        return {"base": "save_failed"}
    return {}


def _stripped(user_input: dict[str, Any]) -> dict[str, str]:
    """Drop spaces, line ends and a last slash that come along when pasting."""
    # The service knows /mcp but not /mcp/.
    return {
        CONF_URL: user_input[CONF_URL].strip().rstrip("/"),
        CONF_TOKEN: user_input[CONF_TOKEN].strip(),
    }
