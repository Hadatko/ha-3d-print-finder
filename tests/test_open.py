"""Opening a model file in OrcaSlicer."""

from aiohttp import ClientPayloadError, web
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import (
    ClientSessionGenerator,
    WebSocketGenerator,
)

from custom_components.ha_3d_print_finder.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from .conftest import FILE, FILE_TOKEN, FakeService

MODEL = {"site": "makerworld", "model": "12"}
FILES = {"type": f"{DOMAIN}/files", **MODEL}
OPEN = {"type": f"{DOMAIN}/open", **MODEL, "file": "profile:1"}
PATH = f"/api/{DOMAIN}/open/{FILE_TOKEN}/cube.3mf"


@pytest.fixture(autouse=True)
async def _loaded(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()


async def test_ordinary_user_opens_a_file_without_a_login(
    hass: HomeAssistant,
    service: FakeService,
    hass_ws_client: WebSocketGenerator,
    hass_client_no_auth: ClientSessionGenerator,
    hass_read_only_access_token: str,
) -> None:
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    service.files = [
        {"id": "profile:1", "name": "Cube.3mf", "size": 5},
        {"id": "profile:2", "name": "", "size": True},
        {"name": "no id"},
        "junk",
    ]
    await ws.send_json_auto_id(FILES)
    assert (await ws.receive_json())["result"]["files"] == [
        {"id": "profile:1", "name": "Cube.3mf", "size": 5},
        {"id": "profile:2", "name": "profile:2", "size": None},
    ]
    await ws.send_json_auto_id(OPEN)
    assert (await ws.receive_json())["result"] == {"path": PATH}
    assert service.opened == [{"site": "makerworld", "id": "12", "file": "profile:1"}]

    # The slicer has no session, and always asks from the first byte.
    slicer = await hass_client_no_auth()
    response = await slicer.get(PATH, headers={"Range": "bytes=0-"})
    assert response.status == 200
    assert await response.read() == FILE
    # The service called it text/html. Home Assistant must not repeat that.
    assert response.headers["Content-Type"] == "application/octet-stream"
    assert response.headers["Content-Disposition"] == "attachment"
    response = await slicer.get(PATH, headers={"Range": "bytes=6-"})
    assert response.status == 206
    assert await response.read() == FILE[6:]
    assert response.headers["Content-Range"] == f"bytes 6-{len(FILE) - 1}/{len(FILE)}"


async def test_half_a_file_does_not_look_whole(
    service: FakeService, hass_client_no_auth: ClientSessionGenerator
) -> None:
    service.cut_file = True
    response = await (await hass_client_no_auth()).get(PATH)
    with pytest.raises(ClientPayloadError):
        await response.read()


@pytest.mark.parametrize(
    "path",
    [
        f"{'A' * 43}/cube.3mf",
        "short/cube.3mf",
        f"{FILE_TOKEN}/a%2Fb.3mf",
        f"{FILE_TOKEN}/..%2F..%2Fsign-in%2Fcults3d",
        f"{FILE_TOKEN[:-3]}%2E%2E%2F/mcp",
        f"{FILE_TOKEN}/a%3Fb.3mf",
    ],
)
async def test_a_made_up_address_gives_nothing(
    hass: HomeAssistant,
    service: FakeService,
    hass_client_no_auth: ClientSessionGenerator,
    path: str,
) -> None:
    calls = len(service.calls)
    response = await (await hass_client_no_auth()).get(f"/api/{DOMAIN}/open/{path}")
    assert response.status in (400, 404)
    assert len(service.calls) == calls
    assert not service.sign_ins


async def test_address_needs_a_loaded_and_reachable_service(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_client_no_auth: ClientSessionGenerator,
) -> None:
    slicer = await hass_client_no_auth()
    good = entry.runtime_data._url
    entry.runtime_data._url = "http://127.0.0.1:1/mcp"
    assert (await slicer.get(PATH)).status == 404
    entry.runtime_data._url = good
    await hass.config_entries.async_unload(entry.entry_id)
    assert (await slicer.get(PATH)).status == 404


@pytest.mark.parametrize(
    ("status", "body", "code"),
    [
        (401, '{"code": "needs_sign_in"}', "needs_sign_in"),
        (409, '{"code": "website_only"}', "website_only"),
        (401, "Unauthorized", "invalid_auth"),
        # What a service from before this feature answers.
        (404, "Not found", "search_failed"),
        (200, '{"path": "/open/../mcp"}', "search_failed"),
        (200, '{"path": 5, "files": 5}', "search_failed"),
        (200, "[]", "search_failed"),
    ],
)
@pytest.mark.parametrize("command", [FILES, OPEN])
async def test_refusals_reach_the_panel_as_codes(
    hass: HomeAssistant,
    service: FakeService,
    hass_ws_client: WebSocketGenerator,
    command: dict,
    status: int,
    body: str,
    code: str,
) -> None:
    service.file_answer = web.Response(status=status, text=body)
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(command)
    assert (await ws.receive_json())["error"]["code"] == code


@pytest.mark.parametrize(
    "change",
    # Printables and the rest give files only on their own website.
    [{"site": "printables"}, {"model": ""}, {"model": "1" * 101}, {"file": ""}],
)
async def test_bad_requests_are_refused(
    hass: HomeAssistant,
    service: FakeService,
    hass_ws_client: WebSocketGenerator,
    change: dict,
) -> None:
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(OPEN | change)
    assert (await ws.receive_json())["error"]["code"] == "invalid_format"
    assert not service.opened


async def test_unreachable_service(
    hass: HomeAssistant, entry: MockConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    entry.runtime_data._url = "http://127.0.0.1:1/mcp"
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id(OPEN)
    assert (await ws.receive_json())["error"]["code"] == "cannot_connect"
