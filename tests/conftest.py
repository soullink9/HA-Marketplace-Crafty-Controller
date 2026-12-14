"""Fixtures shared by the tests: a fake Crafty, and a config entry for it (custom integrations load by default).

The fake Crafty answers at the HTTP layer through Home Assistant's `aioclient_mock`, so the integration runs exactly
as it does in Home Assistant, with no network. Tests change its state (servers, failure modes) and read the result
through `hass.states` and the registries.
"""

import asyncio
from collections.abc import Callable
import json
from pathlib import Path
import re
from typing import Any

from homeassistant.const import CONF_TOKEN, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker, AiohttpClientMockResponse
from yarl import URL

from custom_components.crafty_controller.const import DOMAIN

FIXTURES = Path(__file__).parent / "fixtures"
CRAFTY_URL = "https://crafty.test:8443"
TOKEN = "GOOD-TOKEN"

# The servers every test starts with: one running and online, one stopped, one with no name or port.
SURVIVAL, CREATIVE, SPARSE = "6f1c2a9e-4b7d-4e2a-9c1f-0a5b8e3d7c21", "7", "a1b2c3"


def fixture_text(name: str) -> str:
    """A file from tests/fixtures/ as text."""
    return (FIXTURES / name).read_text()


def fixture_json(name: str) -> Any:
    """A JSON file from tests/fixtures/."""
    return json.loads(fixture_text(name))


def device_of(device_registry: dr.DeviceRegistry, server_id: str) -> dr.DeviceEntry | None:
    """The device for a Crafty server, or None if there isn't one."""
    devices = device_registry.async_get_devices(identifiers={(DOMAIN, server_id)})
    return devices[0] if devices else None


class FakeCrafty:
    """Just enough of Crafty's API v2: GET /servers, GET /servers/<id>/stats, POST /servers/<id>/action/<action>.

    `servers` holds each server's state. A failure mode makes a reply misbehave the way a broken or hostile Crafty
    (or a reverse proxy in front of it) might:
        list_reply    - None for a normal list, else a (status, body bytes, headers) to send for GET /servers
        list_error    - an exception GET /servers raises instead (a timeout, a refused connection)
        stats_reply   - {server_id: (status, body bytes)} for that server's stats instead of the normal reply
        action_reply  - None for a normal action reply, else (status, body bytes)
        start_delay   - True: an action is accepted but the server never changes state (it's still "starting")
    """

    def __init__(self) -> None:
        """Start with three servers and nothing misbehaving."""
        self.servers: dict[str, dict] = {
            SURVIVAL: {
                "name": "Survival",
                "port": 25565,
                "running": True,
                "ping": True,
                "type": "minecraft-java",
                "version": "Paper 1.21.10",
            },
            CREATIVE: {
                "name": "Creative",
                "port": 25566,
                "running": False,
                "ping": False,
                "type": "minecraft-java",
                "version": "False",  # what Crafty sends while a server can't be pinged
            },
            SPARSE: {"name": None, "port": None, "running": False, "ping": False, "type": None, "version": None},
        }
        self.list_reply: tuple[int, bytes, dict] | None = None
        self.list_error: BaseException | None = None
        self.stats_reply: dict[str, tuple[int, bytes]] = {}
        self.action_reply: tuple[int, bytes] | None = None
        self.start_delay = False
        self.stats_wait = 0.0  # seconds each stats reply takes, to see how many run at once
        self.stats_in_flight = 0
        self.stats_most_at_once = 0
        self.requests: list[tuple[str, str]] = []

    def record(self, server_id: str, server: dict) -> dict:
        """Crafty's record for one server in GET /servers (name, port and type left out when None)."""
        record: dict[str, Any] = {"server_id": server_id}
        for key, field in (("name", "server_name"), ("port", "server_port"), ("type", "type")):
            if server[key] is not None:
                record[field] = server[key]
        return record

    async def answer(self, method: str, url: URL, data: Any) -> AiohttpClientMockResponse:
        """Route one request the way Crafty would."""
        self.requests.append((method.upper(), url.raw_path))
        path = url.raw_path.removeprefix("/api/v2")
        if path == "/servers":
            return self._list(method, url)
        match = re.fullmatch(r"/servers/([^/]+)/(stats|action/(start_server|stop_server))", path)
        server_id = match[1] if match else None
        if server_id not in self.servers:
            return self.reply(method, url, 404, {"status": "error", "error": "SERVER_NOT_FOUND"})
        if match[2] == "stats":
            return await self._stats(method, url, server_id)
        if self.action_reply:
            status, body = self.action_reply
            return AiohttpClientMockResponse(method, url, status=status, response=body)
        if not self.start_delay:
            started = match[3] == "start_server"
            self.servers[server_id].update(running=started, ping=started)
        return self.reply(method, url, 200, {"status": "ok"})

    def _list(self, method: str, url: URL) -> AiohttpClientMockResponse:
        """GET /servers, or the failure set in list_reply / list_error."""
        if self.list_error is not None:
            return AiohttpClientMockResponse(method, url, exc=self.list_error)
        if self.list_reply is not None:
            status, body, headers = self.list_reply
            return AiohttpClientMockResponse(method, url, status=status, response=body, headers=headers)
        records = [self.record(server_id, server) for server_id, server in self.servers.items()]
        return self.reply(method, url, 200, {"status": "ok", "data": records})

    async def _stats(self, method: str, url: URL, server_id: str) -> AiohttpClientMockResponse:
        """GET /servers/<id>/stats, or the failure set in stats_reply."""
        self.stats_in_flight += 1
        self.stats_most_at_once = max(self.stats_most_at_once, self.stats_in_flight)
        try:
            await asyncio.sleep(self.stats_wait)
        finally:
            self.stats_in_flight -= 1
        if server_id in self.stats_reply:
            status, body = self.stats_reply[server_id]
            return AiohttpClientMockResponse(method, url, status=status, response=body)
        server = self.servers[server_id]
        stats: dict[str, Any] = {
            "server_id": self.record(server_id, server),
            "running": server["running"],
            "int_ping_results": "True" if server["ping"] else "False",
            "server_port": server["port"],
        }
        if server.get("version") is not None:
            stats["version"] = server["version"]
        return self.reply(method, url, 200, {"status": "ok", "data": stats})

    @staticmethod
    def reply(method: str, url: URL, status: int, body: Any) -> AiohttpClientMockResponse:
        """A JSON reply."""
        return AiohttpClientMockResponse(method, url, status=status, json=body)


@pytest.fixture
def crafty(aioclient_mock: AiohttpClientMocker) -> FakeCrafty:
    """A fake Crafty answering every request to CRAFTY_URL."""
    fake = FakeCrafty()
    pattern = re.compile(rf"^{re.escape(CRAFTY_URL)}/")
    aioclient_mock.get(pattern, side_effect=fake.answer)
    aioclient_mock.post(pattern, side_effect=fake.answer)
    return fake


@pytest.fixture
def config_entry(hass: HomeAssistant) -> MockConfigEntry:
    """A config entry for the fake Crafty, added to Home Assistant but not set up yet."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Crafty Controller",
        data={CONF_URL: CRAFTY_URL, CONF_TOKEN: TOKEN, CONF_VERIFY_SSL: True},
        version=1,
        minor_version=1,
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def setup_integration(
    hass: HomeAssistant, config_entry: MockConfigEntry, crafty: FakeCrafty
) -> Callable[[], Any]:
    """Set the integration up the way Home Assistant does, and give back a function that polls Crafty again."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    async def poll() -> None:
        """Poll Crafty now and let every listener run."""
        await config_entry.runtime_data.async_refresh()
        await hass.async_block_till_done()

    return poll
