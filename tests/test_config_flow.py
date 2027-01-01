"""Setting the connection up and replacing a refused token."""

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_3d_print_finder.const import DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import TOKEN, FakeService


async def _submit(hass: HomeAssistant, url: str, token: str):
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert flow["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"url": url, "token": token}
    )


async def test_setup(hass: HomeAssistant, service: FakeService) -> None:
    result = await _submit(hass, f" {service.url}/ ", f"{TOKEN}\n")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {"url": service.url, "token": TOKEN}


@pytest.mark.parametrize(
    "url", ["not an address", "ftp://host/mcp", "http://", "http://host:port/mcp"]
)
async def test_invalid_url(hass: HomeAssistant, service: FakeService, url: str) -> None:
    result = await _submit(hass, url, TOKEN)
    assert result["errors"] == {"url": "invalid_url"}


async def test_errors_then_recovery(hass: HomeAssistant, service: FakeService) -> None:
    result = await _submit(hass, service.url, "wrong")
    assert result["errors"] == {"token": "invalid_auth"}

    service.tools = []
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"url": service.url, "token": TOKEN}
    )
    assert result["errors"] == {"base": "not_search_service"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"url": "http://127.0.0.1:1/mcp", "token": TOKEN}
    )
    assert result["errors"] == {"base": "cannot_connect"}

    service.tools = [{"name": "search_models"}]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"url": service.url, "token": TOKEN}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_only_one_connection(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_reauth(
    hass: HomeAssistant, entry: MockConfigEntry, service: FakeService
) -> None:
    entry.add_to_hass(hass)
    service.token = "new-token"
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"token": "still-wrong"}
    )
    assert result["errors"] == {"token": "invalid_auth"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"token": "new-token"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.data == {"url": service.url, "token": "new-token"}


async def test_reconfigure(
    hass: HomeAssistant, entry: MockConfigEntry, service: FakeService
) -> None:
    old = MockConfigEntry(
        domain=DOMAIN, data={"url": "http://127.0.0.1:1/mcp", "token": "old"}
    )
    old.add_to_hass(hass)
    form = await old.start_reconfigure_flow(hass)
    configure = hass.config_entries.flow.async_configure
    result = await configure(form["flow_id"], {"url": service.url, "token": "wrong"})
    assert result["errors"] == {"token": "invalid_auth"}
    result = await configure(form["flow_id"], {"url": service.url, "token": TOKEN})
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert old.data == {"url": service.url, "token": TOKEN}
