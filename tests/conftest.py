"""Shared fixtures."""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from aiohttp import web
from aiohttp.test_utils import TestServer
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_3d_print_finder.const import DOMAIN

TOKEN = "test-token"


class FakeService:
    """A local stand-in for model-search-mcp, with the same HTTP behaviour."""

    def __init__(self) -> None:
        self.token = TOKEN
        self.calls: list[dict[str, Any]] = []
        self.tools: list[dict[str, Any]] = [{"name": "search_models"}]
        self.search: dict[str, Any] = {"results": [], "sites": []}
        # When set, this answer is sent instead of the JSON-RPC one.
        self.override: web.Response | None = None
        self.url = ""

    async def handle(self, request: web.Request) -> web.Response:
        if request.headers.get("Authorization") != f"Bearer {self.token}":
            return web.Response(status=401)
        if self.override is not None:
            return self.override
        body = await request.json()
        self.calls.append(body)
        if body["method"] == "tools/list":
            result: dict[str, Any] = {"tools": self.tools}
        else:
            result = {"content": [], "structuredContent": self.search}
        return web.json_response({"jsonrpc": "2.0", "id": body["id"], "result": result})


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations: None) -> None:
    """Let Home Assistant load the integration from this repository."""


@pytest.fixture(autouse=True)
def _no_frontend_build(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip the compiled frontend, which the test environment does not carry."""
    monkeypatch.setattr(
        "homeassistant.components.frontend._frontend_root",
        lambda dev_repo_path: Path(__file__).parent,
    )


@pytest.fixture
async def service(socket_enabled: None) -> AsyncIterator[FakeService]:
    """Run the fake service on a real local port."""
    fake = FakeService()
    app = web.Application()
    app.router.add_post("/mcp", fake.handle)
    async with TestServer(app) as server:
        fake.url = str(server.make_url("/mcp"))
        yield fake


@pytest.fixture
def entry(service: FakeService) -> MockConfigEntry:
    """A saved connection to the fake service."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="3D Print Finder",
        data={"url": service.url, "token": TOKEN},
    )
