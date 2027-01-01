"""Handing the keys of the model sites over to the search service."""

import json
from pathlib import Path
import re

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

import custom_components.ha_3d_print_finder as integration
from custom_components.ha_3d_print_finder.const import DOMAIN, KEY_SITES
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

from .conftest import FakeService

KEY = "secret-site-key"


async def _open(hass: HomeAssistant, entry: MockConfigEntry, site: str):
    if hass.config_entries.async_get_entry(entry.entry_id) is None:
        entry.add_to_hass(hass)
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    assert menu["type"] is FlowResultType.MENU
    assert menu["menu_options"] == list(KEY_SITES)
    return await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": site}
    )


@pytest.mark.parametrize(
    ("site", "typed", "sent"),
    [
        ("thingiverse", {"api_key": f" {KEY}\n"}, {"key": KEY}),
        ("myminifactory", {"api_key": KEY}, {"key": KEY}),
        (
            "cults3d",
            {"username": "maker", "api_key": KEY},
            {"user": "maker", "key": KEY},
        ),
    ],
)
async def test_key_goes_to_the_service_only(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    service: FakeService,
    site: str,
    typed: dict,
    sent: dict,
) -> None:
    form = await _open(hass, entry, site)
    assert "remove" not in form["data_schema"].schema
    result = await hass.config_entries.options.async_configure(form["flow_id"], typed)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert service.sign_ins == [("POST", site, sent)]
    assert KEY not in str(entry.as_dict())


async def test_remove_key(
    hass: HomeAssistant, entry: MockConfigEntry, service: FakeService
) -> None:
    service.accounts = {"cults3d": "maker"}
    form = await _open(hass, entry, "cults3d")
    assert form["description_placeholders"]["saved"] == "maker"
    await hass.config_entries.options.async_configure(form["flow_id"], {"remove": True})
    assert service.sign_ins == [("DELETE", "cults3d", None)]


async def test_missing_fields_are_not_sent(
    hass: HomeAssistant, entry: MockConfigEntry, service: FakeService
) -> None:
    form = await _open(hass, entry, "cults3d")
    configure = hass.config_entries.options.async_configure
    result = await configure(form["flow_id"], {"api_key": KEY})
    assert result["errors"] == {"username": "required"}
    result = await configure(form["flow_id"], {"username": "maker", "api_key": " "})
    assert result["errors"] == {"api_key": "required"}
    assert service.sign_ins == []


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (422, "key_refused"),
        (502, "site_unavailable"),
        (404, "keys_not_supported"),
        (500, "save_failed"),
        (302, "save_failed"),
    ],
)
async def test_refused_key_can_be_corrected(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    service: FakeService,
    status: int,
    error: str,
) -> None:
    form = await _open(hass, entry, "myminifactory")
    configure = hass.config_entries.options.async_configure
    service.sign_in_status = status
    result = await configure(form["flow_id"], {"api_key": KEY})
    assert result["errors"] == {"base": error}
    service.sign_in_status = 200
    result = await configure(form["flow_id"], {"api_key": KEY})
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("typed", [{"api_key": KEY}, {"remove": True}])
async def test_form_stays_when_the_service_goes_away(
    hass: HomeAssistant, entry: MockConfigEntry, service: FakeService, typed: dict
) -> None:
    service.accounts = {"thingiverse": "maker"}
    form = await _open(hass, entry, "thingiverse")
    configure = hass.config_entries.options.async_configure
    good = dict(entry.data)
    for change, error in (
        ({"url": "http://127.0.0.1:1/mcp"}, "cannot_connect"),
        ({"token": "old"}, "invalid_auth"),
    ):
        hass.config_entries.async_update_entry(entry, data=good | change)
        result = await configure(form["flow_id"], typed)
        assert result["errors"] == {"base": error}
    hass.config_entries.async_update_entry(entry, data=good)
    result = await configure(form["flow_id"], typed)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert len(service.sign_ins) == 1


async def test_service_problems_end_the_flow(
    hass: HomeAssistant, entry: MockConfigEntry, service: FakeService
) -> None:
    await _open(hass, entry, "thingiverse")
    service.token = "changed"
    assert (await _open(hass, entry, "thingiverse"))["reason"] == "invalid_auth"
    hass.config_entries.async_update_entry(
        entry, data={"url": "http://127.0.0.1:1/mcp", "token": "x"}
    )
    assert (await _open(hass, entry, "thingiverse"))["reason"] == "cannot_connect"


def _shape(value, path=""):
    """List every text's path together with the placeholders it uses."""
    if isinstance(value, dict):
        return {p for k, v in value.items() for p in _shape(v, f"{path}/{k}")}
    return {(path, *sorted(re.findall(r"{\w+}", value)))}


@pytest.mark.parametrize("language", ["cs", "sk"])
def test_translations_are_complete(language: str) -> None:
    folder = Path(integration.__file__).parent / "translations"
    english = json.loads((folder / "en.json").read_text())
    other = json.loads((folder / f"{language}.json").read_text())
    assert _shape(other) == _shape(english)
    assert set(english["options"]["step"]["init"]["menu_options"]) == set(KEY_SITES)


async def test_ordinary_user_cannot_change_keys(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    service: FakeService,
    hass_client: ClientSessionGenerator,
    hass_read_only_access_token: str,
) -> None:
    form = await _open(hass, entry, "thingiverse")
    user = await hass_client(hass_read_only_access_token)
    base = "/api/config/config_entries/options/flow"
    started = await user.post(base, json={"handler": entry.entry_id})
    continued = await user.post(f"{base}/{form['flow_id']}", json={"api_key": KEY})
    assert started.status in (401, 403)
    assert continued.status in (401, 403)
    assert service.sign_ins == []
