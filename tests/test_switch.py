"""The switch: its state, starting and stopping a server, and what happens when Crafty refuses."""

import time

from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, SERVICE_TURN_OFF, SERVICE_TURN_ON, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import pytest

from custom_components.crafty_controller import const

from .conftest import CREATIVE, SURVIVAL, FakeCrafty


async def switch(hass: HomeAssistant, service: str, entity_id: str = "switch.creative") -> None:
    """Turn a switch on or off the way the UI does."""
    await hass.services.async_call(SWITCH_DOMAIN, service, {ATTR_ENTITY_ID: entity_id}, blocking=True)
    await hass.async_block_till_done()


async def test_state(hass: HomeAssistant, setup_integration) -> None:
    """On while the server runs; named after the server; the port as an attribute."""
    survival = hass.states.get("switch.survival")
    assert survival.state == STATE_ON
    assert survival.name == "Survival"
    assert survival.attributes["port"] == 25565
    assert hass.states.get("switch.creative").state == STATE_OFF
    assert hass.states.get("switch.a1b2c3").attributes["port"] is None


async def test_start_and_stop(hass: HomeAssistant, crafty: FakeCrafty, setup_integration) -> None:
    """Turning the switch on or off sends Crafty's action, then the next state comes from Crafty."""
    crafty.requests.clear()
    await switch(hass, SERVICE_TURN_ON)
    assert ("POST", f"/api/v2/servers/{CREATIVE}/action/start_server") in crafty.requests
    # The integration asks for a refresh straight away (debounced): run it now.
    await setup_integration()
    assert hass.states.get("switch.creative").state == STATE_ON
    assert hass.states.get("binary_sensor.creative_status").state == STATE_ON

    await switch(hass, SERVICE_TURN_OFF)
    assert ("POST", f"/api/v2/servers/{CREATIVE}/action/stop_server") in crafty.requests
    await setup_integration()
    assert hass.states.get("switch.creative").state == STATE_OFF


async def test_shows_requested_state_while_crafty_catches_up(
    hass: HomeAssistant, crafty: FakeCrafty, setup_integration, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Right after a start the switch shows ON even while Crafty still says stopped; after a minute, Crafty wins."""
    crafty.start_delay = True  # Crafty accepts the start, but the server doesn't start
    await switch(hass, SERVICE_TURN_ON)
    await setup_integration()
    assert hass.states.get("switch.creative").state == STATE_ON
    assert crafty.servers[CREATIVE]["running"] is False

    later = time.monotonic() + const.PENDING_STATE_SECONDS + 1
    monkeypatch.setattr("custom_components.crafty_controller.switch.time.monotonic", lambda: later)
    await setup_integration()
    assert hass.states.get("switch.creative").state == STATE_OFF


@pytest.mark.parametrize(
    ("reply", "service", "message"),
    [
        ((403, b'{"status": "error"}'), SERVICE_TURN_ON, "couldn't start the server"),
        ((200, b'{"status": "error", "error": "NOPE"}'), SERVICE_TURN_OFF, "couldn't stop the server"),
    ],
)
async def test_refused(
    hass: HomeAssistant, crafty: FakeCrafty, setup_integration, reply: tuple, service: str, message: str
) -> None:
    """Crafty refuses the action: a readable error, and the switch stays where it was."""
    crafty.action_reply = reply
    before = hass.states.get("switch.survival").state
    with pytest.raises(HomeAssistantError) as raised:
        await switch(hass, service, "switch.survival")
    assert raised.value.translation_key in ("start_failed", "stop_failed")
    assert message in str(raised.value)
    assert hass.states.get("switch.survival").state == before
    assert crafty.servers[SURVIVAL]["running"] is True
