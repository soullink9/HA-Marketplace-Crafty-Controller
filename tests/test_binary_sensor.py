"""The status sensor: online only once the server answers Crafty's ping."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.const import ATTR_DEVICE_CLASS, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant

from .conftest import CREATIVE, SPARSE, FakeCrafty, fixture_text


async def test_state(hass: HomeAssistant, setup_integration) -> None:
    """Named "<server> Status", a connectivity sensor, with the port as an attribute."""
    status = hass.states.get("binary_sensor.survival_status")
    assert status.state == STATE_ON
    assert status.name == "Survival Status"
    assert status.attributes[ATTR_DEVICE_CLASS] == BinarySensorDeviceClass.CONNECTIVITY
    assert status.attributes["port"] == 25565
    assert hass.states.get("binary_sensor.creative_status").state == STATE_OFF


async def test_starting_server(hass: HomeAssistant, crafty: FakeCrafty, setup_integration) -> None:
    """While a server starts, the switch is already ON but Status stays OFF until it answers the ping."""
    crafty.servers[CREATIVE].update(running=True, ping=False)
    await setup_integration()
    assert hass.states.get("switch.creative").state == STATE_ON
    assert hass.states.get("binary_sensor.creative_status").state == STATE_OFF


async def test_reply_shapes(hass: HomeAssistant, crafty: FakeCrafty, setup_integration) -> None:
    """Crafty's stats with fields at the top level (some versions), or recorded from a real Crafty, both work."""
    crafty.stats_reply[CREATIVE] = (200, fixture_text("stats_flat.json").encode())
    crafty.stats_reply[SPARSE] = (200, fixture_text("stats.json").encode())
    await setup_integration()
    assert hass.states.get("binary_sensor.creative_status").state == STATE_ON
    assert hass.states.get("binary_sensor.creative_status").attributes["port"] == 25566  # from the list
    assert hass.states.get("binary_sensor.a1b2c3_status").state == STATE_ON
    assert hass.states.get("binary_sensor.a1b2c3_status").attributes["port"] == 25565  # from the stats


async def test_odd_values_are_safe(hass: HomeAssistant, crafty: FakeCrafty, setup_integration) -> None:
    """Odd types and nulls in Crafty's stats count as off, with no port, instead of failing."""
    crafty.stats_reply[CREATIVE] = (200, fixture_text("stats_odd_types.json").encode())
    crafty.stats_reply[SPARSE] = (200, fixture_text("stats_nulls.json").encode())
    crafty.servers[SPARSE]["name"] = 12345
    await setup_integration()
    for server in ("creative", "a1b2c3"):
        assert hass.states.get(f"switch.{server}").state == STATE_OFF
        assert hass.states.get(f"binary_sensor.{server}_status").state == STATE_OFF
    assert hass.states.get("binary_sensor.a1b2c3_status").attributes["port"] is None
