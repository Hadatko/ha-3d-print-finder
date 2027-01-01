"""The sidebar panel, and the command it searches with."""

from aiohttp import web
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import (
    ClientSessionGenerator,
    WebSocketGenerator,
)

from custom_components.ha_3d_print_finder import PANEL_URL_PATH, STATIC_URL
from custom_components.ha_3d_print_finder.const import DOMAIN
from custom_components.ha_3d_print_finder.diagnostics import (
    async_get_config_entry_diagnostics,
)
from homeassistant.components.frontend import DATA_PANELS
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from .conftest import TOKEN, FakeService

SEARCH = {
    "type": f"{DOMAIN}/search",
    "query": " benchy ",
    "sites": ["printables", "makerworld"],
}


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()


async def test_panel_lifecycle(
    hass: HomeAssistant, entry: MockConfigEntry, hass_client: ClientSessionGenerator
) -> None:
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    panel = hass.data[DATA_PANELS][PANEL_URL_PATH]
    assert panel.require_admin is False

    response = await (await hass_client()).get(f"{STATIC_URL}/panel.js")
    assert response.status == 200
    assert "ha-3d-print-finder-panel" in await response.text()

    # A reload must not trip over the static path and command that stay.
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert PANEL_URL_PATH in hass.data[DATA_PANELS]
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert PANEL_URL_PATH not in hass.data[DATA_PANELS]


async def test_setup_retries_when_service_is_down(
    hass: HomeAssistant, service: FakeService
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, data={"url": "http://127.0.0.1:1/mcp", "token": "x"}
    )
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_gives_up_only_on_a_different_service(
    hass: HomeAssistant, entry: MockConfigEntry, service: FakeService
) -> None:
    service.override = web.Response(status=502, text="Bad gateway")
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    service.override = None
    service.tools = [{"name": "something_else"}]
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR


async def test_setup_asks_for_a_new_token(
    hass: HomeAssistant, entry: MockConfigEntry, service: FakeService
) -> None:
    service.token = "changed"
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert [
        f["context"]["source"] for f in hass.config_entries.flow.async_progress()
    ] == ["reauth"]


async def test_search_as_ordinary_user(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    service: FakeService,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
) -> None:
    await _setup(hass, entry)
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    await ws.send_json_auto_id(SEARCH)
    answer = await ws.receive_json()
    assert answer["success"]
    assert answer["result"] == {"results": [], "sites": [], "next": None}
    assert service.calls[-1]["params"]["arguments"]["query"] == "benchy"
    assert service.calls[-1]["params"]["arguments"]["sort"] == "relevance"


@pytest.mark.parametrize(
    "change",
    [
        {"query": "   "},
        {"query": "x" * 201},
        {"sites": []},
        {"sites": ["elsewhere"]},
        {"sort": "cheapest"},
        {"cursor": "x" * 2001},
    ],
)
async def test_bad_requests_never_reach_the_service(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    service: FakeService,
    hass_ws_client: WebSocketGenerator,
    change: dict,
) -> None:
    await _setup(hass, entry)
    before = len(service.calls)
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(SEARCH | change)
    answer = await ws.receive_json()
    assert answer["error"]["code"] == "invalid_format"
    assert len(service.calls) == before


async def test_search_failures(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    service: FakeService,
    hass_ws_client: WebSocketGenerator,
) -> None:
    await _setup(hass, entry)
    ws = await hass_ws_client(hass)

    service.search = {"unexpected": True}
    await ws.send_json_auto_id(SEARCH)
    assert (await ws.receive_json())["error"]["code"] == "search_failed"

    service.token = "changed"
    await ws.send_json_auto_id(SEARCH)
    assert (await ws.receive_json())["error"]["code"] == "invalid_auth"
    await hass.async_block_till_done()
    assert hass.config_entries.flow.async_progress()

    await hass.config_entries.async_unload(entry.entry_id)
    await ws.send_json_auto_id(SEARCH)
    assert (await ws.receive_json())["error"]["code"] == "not_loaded"


async def test_diagnostics_hold_nothing_private(
    hass: HomeAssistant, entry: MockConfigEntry, service: FakeService
) -> None:
    service.accounts = {"cults3d": "maker"}
    await _setup(hass, entry)
    data = await async_get_config_entry_diagnostics(hass, entry)
    assert data["key_saved"] == {
        "thingiverse": False,
        "cults3d": True,
        "myminifactory": False,
    }
    assert all(word not in str(data) for word in ("maker", TOKEN, service.url))
    service.token = "changed"
    data = await async_get_config_entry_diagnostics(hass, entry)
    assert data == {"service": "InvalidAuthError"}
