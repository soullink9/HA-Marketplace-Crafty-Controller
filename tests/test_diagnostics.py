"""The diagnostics download: useful data, with the token, addresses and paths redacted."""

import json

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.diagnostics import get_diagnostics_for_config_entry
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.crafty_controller.diagnostics import TO_REDACT

from .conftest import CRAFTY_URL, SURVIVAL, TOKEN, FakeCrafty, fixture_json, fixture_text


async def test_diagnostics(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    config_entry: MockConfigEntry,
    crafty: FakeCrafty,
    setup_integration,
) -> None:
    """The download has the settings, the data and Crafty's replies, and no value of a redacted key survives."""
    recorded = fixture_json("servers.json")
    crafty.list_reply = (200, fixture_text("servers.json").encode(), {})
    crafty.stats_reply[SURVIVAL] = (200, fixture_text("stats.json").encode())
    await setup_integration()

    diagnostics = await get_diagnostics_for_config_entry(hass, hass_client, config_entry)
    assert diagnostics["entry"]["data"]["verify_ssl"] is True
    assert diagnostics["servers"][SURVIVAL]["name"] == "Survival"
    assert diagnostics["crafty_replies"]["servers"]["data"][0]["server_port"] == 25565
    assert diagnostics["crafty_replies"]["stats"][SURVIVAL]["data"]["version"] == "Paper 1.21.10"

    text = json.dumps(diagnostics)
    secrets = [TOKEN, CRAFTY_URL, "crafty.test"]
    secrets += [value for key, value in recorded["data"][0].items() if key in TO_REDACT and isinstance(value, str)]
    secrets += ["192.168.1.20", "/crafty/"]
    for secret in secrets:
        assert str(secret) not in text, f"{secret!r} is in the diagnostics"
