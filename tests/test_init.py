"""Set-up, unload, failures at set-up, and keeping the devices in step with Crafty's server list."""

import logging
from unittest.mock import MagicMock

from aiohttp import ClientConnectionError, ClientSSLError
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.crafty_controller import const
from custom_components.crafty_controller.const import DOMAIN
from custom_components.crafty_controller.entity import CraftyEntity

from .conftest import CREATIVE, SPARSE, SURVIVAL, FakeCrafty, device_of, fixture_text


async def test_setup_and_unload(hass: HomeAssistant, config_entry: MockConfigEntry, setup_integration) -> None:
    """Set-up creates a switch and a status sensor per server; unload leaves them unavailable."""
    assert config_entry.state is ConfigEntryState.LOADED
    assert len(hass.states.async_entity_ids("switch")) == 3
    assert len(hass.states.async_entity_ids("binary_sensor")) == 3
    assert hass.states.get("switch.survival").state == STATE_ON

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.NOT_LOADED
    assert hass.states.get("switch.survival").state == STATE_UNAVAILABLE


async def test_devices(hass: HomeAssistant, setup_integration, device_registry: dr.DeviceRegistry) -> None:
    """One device per server: named after it, with Crafty as the maker, its type as the model and a link to it."""
    device = device_of(device_registry, SURVIVAL)
    assert device.name == "Survival"
    assert device.manufacturer == "Crafty Controller"
    assert device.model == "minecraft-java"
    assert device.sw_version == "Paper 1.21.10"
    assert device.configuration_url == f"https://crafty.test:8443/panel/server_detail?id={SURVIVAL}"
    sparse = device_of(device_registry, SPARSE)
    assert sparse.name == SPARSE  # no name in Crafty: the server ID
    assert sparse.model is None
    assert sparse.sw_version is None
    assert device_of(device_registry, CREATIVE).sw_version is None  # stopped: Crafty sends "False" for the version


async def test_device_version_follows_crafty(
    hass: HomeAssistant, crafty: FakeCrafty, setup_integration, device_registry: dr.DeviceRegistry
) -> None:
    """A server updated to another Minecraft version shows it; a server that stops keeps its last known version."""
    crafty.servers[SURVIVAL]["version"] = "Paper 1.21.11"
    await setup_integration()
    assert device_of(device_registry, SURVIVAL).sw_version == "Paper 1.21.11"
    crafty.servers[SURVIVAL].update(running=False, ping=False, version="False")
    await setup_integration()
    assert device_of(device_registry, SURVIVAL).sw_version == "Paper 1.21.11"


async def test_unique_ids_never_change(
    hass: HomeAssistant, setup_integration, entity_registry: er.EntityRegistry
) -> None:
    """Unique IDs are the server ID plus power/status, as in every release so far (changing them orphans entities)."""
    unique_ids = {entry.unique_id for entry in entity_registry.entities.values() if entry.platform == DOMAIN}
    expected = {f"{server_id}_{key}" for server_id in (SURVIVAL, CREATIVE, SPARSE) for key in ("power", "status")}
    assert unique_ids == expected


@pytest.mark.parametrize(
    "fail",
    [
        {"list_error": ClientConnectionError("refused")},
        {"list_error": TimeoutError()},
        {"list_reply": (500, b'{"status": "error"}', {})},
    ],
)
async def test_setup_retries_when_crafty_unreachable(
    hass: HomeAssistant, config_entry: MockConfigEntry, crafty: FakeCrafty, fail: dict
) -> None:
    """Crafty can't be reached at start-up: Home Assistant retries later (ConfigEntryNotReady)."""
    for name, value in fail.items():
        setattr(crafty, name, value)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


@pytest.mark.parametrize("status", [401, 403])
async def test_setup_asks_for_a_new_token(
    hass: HomeAssistant, config_entry: MockConfigEntry, crafty: FakeCrafty, status: int
) -> None:
    """Crafty rejects the token at start-up: set-up fails and Home Assistant asks for a new token."""
    crafty.list_reply = (status, b'{"status": "error", "error": "NOT_AUTHORIZED"}', {})
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]


async def test_token_rejected_later(
    hass: HomeAssistant, config_entry: MockConfigEntry, crafty: FakeCrafty, setup_integration
) -> None:
    """A token Crafty stops accepting: everything goes unavailable, and Home Assistant asks for a new token."""
    crafty.list_reply = (403, b'{"status": "error"}', {})
    await setup_integration()
    assert hass.states.get("switch.survival").state == STATE_UNAVAILABLE
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]


async def test_server_added_later(hass: HomeAssistant, crafty: FakeCrafty, setup_integration) -> None:
    """A server created in Crafty later gets its entities at the next poll, without a reload."""
    crafty.servers["new"] = {"name": "Modded", "port": 25570, "running": True, "ping": True, "type": None}
    await setup_integration()
    assert hass.states.get("switch.modded").state == STATE_ON
    assert hass.states.get("binary_sensor.modded_status").state == STATE_ON
    assert len(hass.states.async_entity_ids("switch")) == 4


async def test_server_removed_and_back(
    hass: HomeAssistant, crafty: FakeCrafty, setup_integration, device_registry: dr.DeviceRegistry
) -> None:
    """A server Crafty stops listing has its device removed; if it comes back, it is added again."""
    gone = crafty.servers.pop(CREATIVE)
    await setup_integration()
    assert device_of(device_registry, CREATIVE) is None
    assert hass.states.get("switch.creative") is None
    assert hass.states.get("switch.survival").state == STATE_ON

    crafty.servers[CREATIVE] = gone
    await setup_integration()
    assert device_of(device_registry, CREATIVE) is not None
    assert hass.states.get("switch.creative").state == STATE_OFF


async def test_server_renamed(
    hass: HomeAssistant, crafty: FakeCrafty, setup_integration, device_registry: dr.DeviceRegistry
) -> None:
    """A server renamed in Crafty renames its device; a name the user gave it in Home Assistant still wins."""
    crafty.servers[SURVIVAL]["name"] = "Hardcore"
    await setup_integration()
    device = device_of(device_registry, SURVIVAL)
    assert device.name == "Hardcore"

    device_registry.async_update_device(device.id, name_by_user="Kids' world")
    crafty.servers[SURVIVAL]["name"] = "Hardcore 2"
    await setup_integration()
    device = device_of(device_registry, SURVIVAL)
    assert (device.name, device.name_by_user) == ("Hardcore 2", "Kids' world")


async def test_failed_poll_keeps_devices(
    hass: HomeAssistant, crafty: FakeCrafty, setup_integration, device_registry: dr.DeviceRegistry
) -> None:
    """A poll that fails removes nothing: the entities go unavailable and come back when Crafty answers."""
    crafty.list_error = ClientConnectionError("refused")
    await setup_integration()
    assert device_of(device_registry, SURVIVAL) is not None
    assert hass.states.get("switch.survival").state == STATE_UNAVAILABLE
    crafty.list_error = None
    await setup_integration()
    assert hass.states.get("switch.survival").state == STATE_ON


async def test_unreachable_logged_once_at_info(
    hass: HomeAssistant, crafty: FakeCrafty, setup_integration, caplog: pytest.LogCaptureFixture
) -> None:
    """A Crafty that is switched off is logged once at info level, not as an error on every poll, and once back."""
    caplog.clear()
    crafty.list_error = ClientConnectionError("refused")
    await setup_integration()
    await setup_integration()
    unavailable = [record for record in caplog.records if "is unavailable" in record.getMessage()]
    assert [record.levelno for record in unavailable] == [logging.INFO]
    assert not [record for record in caplog.records if record.levelno >= logging.ERROR]
    crafty.list_error = None
    await setup_integration()
    assert [record.levelno for record in caplog.records if "recovered" in record.getMessage()] == [logging.INFO]


async def test_certificate_problem_logged_as_error(
    hass: HomeAssistant, crafty: FakeCrafty, setup_integration, caplog: pytest.LogCaptureFixture
) -> None:
    """A certificate Home Assistant doesn't trust is a problem to fix, not a switched-off Crafty: it is an error."""
    caplog.clear()
    crafty.list_error = ClientSSLError(MagicMock(), OSError("certificate verify failed"))
    await setup_integration()
    assert hass.states.get("switch.survival").state == STATE_UNAVAILABLE
    assert [record for record in caplog.records if record.levelno == logging.ERROR]


async def test_redirect_raises_repair_issue(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    crafty: FakeCrafty,
    setup_integration,
    issue_registry: ir.IssueRegistry,
) -> None:
    """A Crafty that redirects gets a repair issue telling the user to reconfigure; it goes once Crafty answers."""
    issue_id = f"redirect_{config_entry.entry_id}"
    crafty.list_reply = (301, b"", {"Location": "https://crafty.test:8443/api/v2/servers"})
    await setup_integration()
    issue = issue_registry.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert (issue.translation_key, issue.is_fixable, issue.config_entry_id) == (
        "redirect",
        False,
        config_entry.entry_id,
    )
    assert issue.translation_placeholders == {"url": "https://crafty.test:8443"}
    assert hass.states.get("switch.survival").state == STATE_UNAVAILABLE

    crafty.list_reply = None
    await setup_integration()
    assert issue_registry.async_get_issue(DOMAIN, issue_id) is None
    assert hass.states.get("switch.survival").state == STATE_ON


async def test_empty_server_list(hass: HomeAssistant, crafty: FakeCrafty, setup_integration) -> None:
    """A token that can see no servers (Crafty sends no data at all) just means no entities, not an error."""
    crafty.list_reply = (200, b'{"status": "ok"}', {})
    await setup_integration()
    assert hass.states.async_entity_ids("switch") == []


@pytest.mark.parametrize(
    "reply",
    [
        (200, fixture_text("login_page.html").encode(), {"Content-Type": "text/html"}),  # a login or proxy page
        (200, b'{"status": "error", "error": "X"}', {}),  # Crafty says no
        (200, b"[]", {}),  # JSON, but not Crafty's shape
        (200, b'{"status": "ok", "data": {"server_id": "x"}}', {}),  # the list isn't a list
        (200, b'{"a":' * 100_000 + b"1" + b"}" * 100_000, {}),  # nested absurdly deep
        (200, b'{"status": "ok", "data": [], "padding": "' + b"x" * (1024 * 1024) + b'"}', {}),  # over 1 MiB
        (302, b"", {"Location": "https://elsewhere.test/api/v2/servers"}),  # a redirect is never followed
        (500, b'{"status": "error"}', {}),
    ],
    ids=["html", "error_status", "wrong_shape", "data_not_list", "deep", "huge", "redirect", "500"],
)
async def test_bad_server_list(hass: HomeAssistant, crafty: FakeCrafty, setup_integration, reply: tuple) -> None:
    """A server list Crafty shouldn't send: every entity goes unavailable until a good one comes."""
    crafty.list_reply = reply
    await setup_integration()
    assert {hass.states.get(entity_id).state for entity_id in hass.states.async_entity_ids("switch")} == {
        STATE_UNAVAILABLE
    }
    crafty.list_reply = None
    await setup_integration()
    assert hass.states.get("switch.survival").state == STATE_ON


@pytest.mark.parametrize(
    "stats",
    [(403, b'{"status": "error"}'), (200, b"<html/>"), (200, b'{"status": "error"}')],
    ids=["403", "html", "error_status"],
)
async def test_one_server_fails(hass: HomeAssistant, crafty: FakeCrafty, setup_integration, stats: tuple) -> None:
    """One server's stats fail: only that server's entities are unavailable, and it comes back on its own."""
    crafty.stats_reply[CREATIVE] = stats
    await setup_integration()
    assert hass.states.get("switch.creative").state == STATE_UNAVAILABLE
    assert hass.states.get("binary_sensor.creative_status").state == STATE_UNAVAILABLE
    assert hass.states.get("switch.survival").state == STATE_ON
    del crafty.stats_reply[CREATIVE]
    await setup_integration()
    assert hass.states.get("switch.creative").state == STATE_OFF


async def test_invalid_server_ids_skipped(hass: HomeAssistant, crafty: FakeCrafty, setup_integration) -> None:
    """Server IDs that could change an API path get no entities and are never requested."""
    bad_ids = ("../../servers", "a b", "s1/action/stop_server", "x" * 65)
    for bad_id in bad_ids:
        crafty.servers[bad_id] = {"name": "Bad", "port": 1, "running": True, "ping": True, "type": None}
    crafty.requests.clear()
    await setup_integration()
    assert len(hass.states.async_entity_ids("switch")) == 3
    stats_requested = sorted(path for _, path in crafty.requests if path.endswith("/stats"))
    assert stats_requested == sorted(f"/api/v2/servers/{sid}/stats" for sid in (SURVIVAL, CREATIVE, SPARSE))


async def test_stats_a_few_at_a_time(
    hass: HomeAssistant, crafty: FakeCrafty, setup_integration, monkeypatch: pytest.MonkeyPatch
) -> None:
    """At most four stats requests run at once, and only the first MAX_SERVERS servers are taken."""
    for number in range(10):
        crafty.servers[f"extra{number}"] = {"name": None, "port": None, "running": False, "ping": False, "type": None}
    monkeypatch.setattr("custom_components.crafty_controller.coordinator.MAX_SERVERS", 8)
    crafty.stats_wait = 0.01
    await setup_integration()
    assert 0 < crafty.stats_most_at_once <= const.MAX_PARALLEL_STATS
    assert len(hass.states.async_entity_ids("switch")) == 8


async def test_remove_stale_device(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    crafty: FakeCrafty,
    setup_integration,
    device_registry: dr.DeviceRegistry,
) -> None:
    """The user can delete a device from the UI only when Crafty no longer lists its server."""
    assert await async_setup_component(hass, "config", {})
    client = await hass_ws_client(hass)
    device = device_of(device_registry, CREATIVE)

    async def remove(device_id: str) -> bool:
        await client.send_json_auto_id(
            {
                "type": "config/device_registry/remove_config_entry",
                "config_entry_id": config_entry.entry_id,
                "device_id": device_id,
            }
        )
        return (await client.receive_json())["success"]

    assert not await remove(device.id)  # Crafty still lists it: it would come straight back

    # A device left behind (say, from before the server was removed) can be deleted.
    stale = device_registry.async_get_or_create(config_entry_id=config_entry.entry_id, identifiers={(DOMAIN, "gone")})
    assert await remove(stale.id)
    assert device_registry.async_get(stale.id) is None


def test_entity_id_rename_hook_defined() -> None:
    """Every entity opts in to staying in place when its entity ID is renamed (Home Assistant 2026.11)."""
    assert "async_entity_id_changed" in vars(CraftyEntity)


async def test_entity_id_rename_keeps_entity(
    hass: HomeAssistant, setup_integration, entity_registry: er.EntityRegistry
) -> None:
    """Renaming an entity ID moves the entity in place, with its state."""
    entity_registry.async_update_entity("switch.survival", new_entity_id="switch.kids_world")
    await hass.async_block_till_done()
    assert hass.states.get("switch.kids_world").state == STATE_ON
