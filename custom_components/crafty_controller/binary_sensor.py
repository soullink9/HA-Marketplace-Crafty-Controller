"""Binary sensor platform: an online/offline status sensor per Crafty server."""

from typing import override

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import CraftyConfigEntry
from .entity import CraftyEntity, async_add_servers

# The coordinator does all the polling, so Home Assistant needn't limit how many entities update at once.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: CraftyConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Create a status sensor for every server (and for servers that appear later)."""
    async_add_servers(entry, async_add_entities, CraftyStatus)


class CraftyStatus(CraftyEntity, BinarySensorEntity):
    """ON when the server answers Crafty's ping (players can connect).

    This differs from the switch: while a server is still starting, the switch is already ON (process running) but
    this sensor stays OFF until it is reachable.
    """

    _attr_translation_key = "status"  # part of the unique ID; never change. The name "Status" comes from en.json.
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    @property
    @override
    def is_on(self) -> bool:
        """Online once Crafty's ping gets an answer, i.e. players can join (still off while the server starts)."""
        server = self.server
        return server is not None and server["online"]
