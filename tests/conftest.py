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
FILE_TOKEN = "t" * 43
FILE = b"solid cube"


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
        # Site -> account, the way the service reports saved keys.
        self.accounts: dict[str, str] = {}
        self.sign_ins: list[tuple[str, str, Any]] = []
        self.sign_in_status = 200
        self.files: list[Any] = []
        self.opened: list[Any] = []
        # When set, sent instead of the file list or the address.
        self.file_answer: web.Response | None = None
        # Ends the connection in the middle of a file.
        self.cut_file = False

    async def handle(self, request: web.Request) -> web.Response:
        if request.headers.get("Authorization") != f"Bearer {self.token}":
            return web.Response(status=401)
        if self.override is not None:
            return self.override
        body = await request.json()
        self.calls.append(body)
        if body["method"] == "tools/list":
            result: dict[str, Any] = {"tools": self.tools}
        elif body["params"]["name"] == "site_status":
            sites = ["printables", "thingiverse", "cults3d", "myminifactory"]
            status = [
                {"site": site, "signedIn": site in self.accounts}
                | ({"account": self.accounts[site]} if site in self.accounts else {})
                for site in sites
            ]
            result = {"content": [], "structuredContent": {"sites": status}}
        else:
            result = {"content": [], "structuredContent": self.search}
        return web.json_response({"jsonrpc": "2.0", "id": body["id"], "result": result})

    async def sign_in(self, request: web.Request) -> web.Response:
        if request.headers.get("Authorization") != f"Bearer {self.token}":
            return web.Response(status=401)
        site = request.match_info["site"]
        body = await request.json() if request.method == "POST" else None
        self.sign_ins.append((request.method, site, body))
        return web.json_response({}, status=self.sign_in_status)

    async def hand_over(self, request: web.Request) -> web.StreamResponse:
        if request.headers.get("Authorization") != f"Bearer {self.token}":
            return web.Response(status=401, text="Unauthorized")
        if self.file_answer is not None:
            return self.file_answer
        if request.path == "/files":
            return web.json_response({"files": self.files})
        if request.method == "POST":
            self.opened.append(await request.json())
            return web.json_response({"path": f"/open/{FILE_TOKEN}/cube.3mf"})
        if request.path != f"/open/{FILE_TOKEN}/cube.3mf":
            return web.json_response({"code": "not_found"}, status=404)
        if self.cut_file:
            part = web.StreamResponse(headers={"Content-Length": str(len(FILE))})
            await part.prepare(request)
            await part.write(FILE[:4])
            request.transport.close()
            return part
        start = int(request.headers.get("Range", "bytes=0-")[6:-1])
        headers = {"Content-Type": "text/html"}
        if start:
            headers["Content-Range"] = f"bytes {start}-{len(FILE) - 1}/{len(FILE)}"
        return web.Response(
            body=FILE[start:], status=206 if start else 200, headers=headers
        )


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
    app.router.add_route("*", "/sign-in/{site}", fake.sign_in)
    app.router.add_get("/files", fake.hand_over)
    app.router.add_post("/open", fake.hand_over)
    app.router.add_get("/open/{tail:.*}", fake.hand_over)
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
