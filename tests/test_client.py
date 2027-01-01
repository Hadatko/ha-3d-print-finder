"""The client: what is sent, what is refused, what reaches the browser."""

from aiohttp import web
import pytest

from custom_components.ha_3d_print_finder import client as client_module
from custom_components.ha_3d_print_finder.client import (
    CannotConnectError,
    InvalidAuthError,
    SearchClient,
    SearchServiceError,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .conftest import TOKEN, FakeService

MODEL = {
    "site": "printables",
    "id": "3161",
    "url": "https://www.printables.com/model/3161-3d-benchy",
    "title": "3D BENCHY",
    "author": {"name": "Prusa Research"},
    "thumbnail": "https://media.printables.com/benchy.jpg",
    "license": "CC0",
    "stats": {"likes": 23311, "downloads": 626288},
    "paid": False,
    "nsfw": False,
}


@pytest.fixture
async def client(hass: HomeAssistant, service: FakeService) -> SearchClient:
    # async, because the shared session can only be created inside the event loop.
    return SearchClient(async_get_clientsession(hass), service.url, TOKEN)


async def test_search_sends_choice_and_returns_models(
    client: SearchClient, service: FakeService
) -> None:
    service.search = {
        "results": [MODEL],
        "sites": [{"site": "printables", "ok": True, "total": 1, "count": 1}],
        "next": "abc",
    }
    result = await client.async_search(
        "benchy", ["printables"], free_only=True, sort="newest", cursor="prev"
    )
    sent = service.calls[0]["params"]["arguments"]
    assert sent["query"] == "benchy"
    assert sent["sites"] == ["printables"]
    assert sent["free_only"] is True
    assert sent["sort"] == "newest"
    assert sent["cursor"] == "prev"
    assert result["results"][0] == {
        "site": "printables",
        "id": "3161",
        "url": MODEL["url"],
        "title": "3D BENCHY",
        "author": "Prusa Research",
        "thumbnail": MODEL["thumbnail"],
        "license": "CC0",
        "likes": 23311,
        "downloads": 626288,
        "paid": False,
        "nsfw": False,
    }
    assert result["next"] == "abc"


@pytest.mark.parametrize(
    ("site", "url"),
    [
        ("makerworld", "https://makerworld.com/en/models/40146-benchy"),
        ("thingiverse", "https://www.thingiverse.com/thing:763622"),
        ("crealitycloud", "https://www.crealitycloud.com/model-detail/benchy"),
        ("sketchfab", "https://sketchfab.com/models/a4d9ebd192ea4fea9c19a8ac45e7818c"),
    ],
)
async def test_links_of_every_site_are_kept(
    client: SearchClient, service: FakeService, site: str, url: str
) -> None:
    service.search = {"results": [MODEL | {"site": site, "url": url}], "sites": []}
    result = await client.async_search("x", [site])
    assert result["results"][0]["url"] == url


@pytest.mark.parametrize(
    "change",
    [
        {"url": "javascript:alert(1)"},
        {"url": "http://www.printables.com/model/1"},
        {"url": "https://printables.com.evil.example/model/1"},
        {"url": "https://www.printables.com@evil.example/model/1"},
        {"url": "https://makerworld.com/en/models/1"},
        {"url": "https://[broken"},
        {"url": None},
        {"site": "elsewhere"},
        {"site": ["printables"]},
        {"title": ""},
    ],
)
async def test_models_without_a_safe_link_are_dropped(
    client: SearchClient, service: FakeService, change: dict
) -> None:
    service.search = {"results": [MODEL | change, "junk", MODEL], "sites": []}
    result = await client.async_search("x", ["printables"])
    assert [m["id"] for m in result["results"]] == ["3161"]


async def test_missing_details_become_none(
    client: SearchClient, service: FakeService
) -> None:
    bare = {k: MODEL[k] for k in ("site", "id", "url", "title")}
    service.search = {
        "results": [bare | {"thumbnail": "http://x/y.jpg", "stats": {"likes": True}}],
        "sites": [],
    }
    model = (await client.async_search("x", ["printables"]))["results"][0]
    for key in ("author", "thumbnail", "license", "likes", "downloads"):
        assert model[key] is None


async def test_site_error_passes_only_the_code(
    client: SearchClient, service: FakeService
) -> None:
    service.search = {
        "results": [],
        "sites": [
            {
                "site": "thingiverse",
                "ok": False,
                "error": "internal wording",
                "errorCode": "needs_sign_in",
            }
        ],
    }
    result = await client.async_search("x", ["thingiverse"])
    assert result["sites"] == [
        {"site": "thingiverse", "ok": False, "total": None, "error": "needs_sign_in"}
    ]


async def test_wrong_token(client: SearchClient, service: FakeService) -> None:
    service.token = "changed"
    with pytest.raises(InvalidAuthError):
        await client.async_check()


async def test_not_the_search_service(
    client: SearchClient, service: FakeService
) -> None:
    service.tools = [{"name": "something_else"}]
    with pytest.raises(SearchServiceError):
        await client.async_check()


async def test_unreachable(hass: HomeAssistant, service: FakeService) -> None:
    # Port 1 on the loopback has no listener.
    client = SearchClient(
        async_get_clientsession(hass), "http://127.0.0.1:1/mcp", TOKEN
    )
    with pytest.raises(CannotConnectError):
        await client.async_check()


@pytest.mark.parametrize(
    "answer",
    [
        {"status": 500},
        {"text": "<html>"},
        {"text": "[]"},
        {"text": '{"error": {"code": -1}}'},
        {"status": 302, "headers": {"Location": "http://127.0.0.1:1/"}},
    ],
)
async def test_unusable_answers(
    client: SearchClient, service: FakeService, answer: dict
) -> None:
    service.override = web.Response(**answer)
    with pytest.raises(SearchServiceError):
        await client.async_search("x", ["printables"])


async def test_tool_error(client: SearchClient, service: FakeService) -> None:
    service.override = web.json_response({"result": {"isError": True, "content": []}})
    with pytest.raises(SearchServiceError):
        await client.async_search("x", ["printables"])


async def test_oversized_answer(
    client: SearchClient, service: FakeService, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client_module, "MAX_RESPONSE_BYTES", 100)
    service.override = web.Response(text="x" * 101)
    with pytest.raises(SearchServiceError, match="too much"):
        await client.async_check()
