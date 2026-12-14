"""Base entity shared by the switch and the status sensor, plus a set-up helper."""

from collections.abc import Callable
from typing import override
from urllib.parse import quote

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, SERVER_PAGE
from .coordinator import CraftyConfigEntry, CraftyCoordinator
from .helpers import CraftyServer


class CraftyEntity(CoordinatorEntity[CraftyCoordinator]):
    """One entity belonging to one Crafty server.

    Every Crafty server becomes a Home Assistant *device*; the switch and the status sensor are entities on that
    device. Subclasses set `_attr_translation_key`, which names the entity (translations/en.json), picks its icon
    (icons.json) and is part of its unique ID, so never change it once released: existing entities would be orphaned.
    """

    _attr_has_entity_name = True
    _attr_translation_key: str

    def __init__(self, coordinator: CraftyCoordinator, server_id: str) -> None:
        """Attach the entity to its server's device. The unique ID is the server ID plus the translation key."""
        super().__init__(coordinator)
        self.server_id = server_id
        self._attr_unique_id = f"{server_id}_{self._attr_translation_key}"
        server = coordinator.data[server_id]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, server_id)},
            name=server["name"],
            manufacturer=MANUFACTURER,
            model=server["type"],
            sw_version=server["version"],
            configuration_url=coordinator.url + SERVER_PAGE.format(server_id=quote(server_id, safe="")),
        )

    @callback
    @override
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """Keep the entity in place when its entity ID is renamed, instead of removing and re-adding it.

        Nothing here is keyed on the entity ID, so there is nothing to update; defining this hook opts in to the
        in-place behaviour Home Assistant 2026.11 introduced (the default for every entity from 2027.11)."""
        super().async_entity_id_changed(old_entity_id)

    @property
    def server(self) -> CraftyServer | None:
        """This server's latest record, or None if Crafty no longer reports it."""
        return self.coordinator.data.get(self.server_id)

    @property
    @override
    def available(self) -> bool:
        """Unavailable if the last poll failed, or this server dropped out of the data (its stats request failed)."""
        return super().available and self.server_id in self.coordinator.data

    @property
    @override
    def extra_state_attributes(self) -> dict[str, int | None]:
        """The server's port, shown as an attribute on every entity of the server."""
        server = self.server
        return {"port": server["port"] if server else None}


def async_add_servers(
    entry: CraftyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    entity_class: Callable[[CraftyCoordinator, str], CraftyEntity],
) -> None:
    """Create `entity_class(coordinator, server_id)` for every server.

    Runs once at set-up, and again after every poll so that servers added in Crafty later get their entities without
    reloading the integration.
    """
    coordinator = entry.runtime_data
    known: set[str] = set()  # server IDs that already have an entity

    @callback
    def _add_new() -> None:
        """Add entities for servers that don't have them yet (called at set-up and after every poll)."""
        if not coordinator.last_update_success:
            return
        # A server Crafty stopped listing has its device (and this entity) removed by __init__.sync_devices; forget
        # it here, so it gets a new entity if it comes back.
        known.intersection_update(coordinator.listed)
        new = set(coordinator.data) - known
        known.update(new)
        async_add_entities([entity_class(coordinator, server_id) for server_id in sorted(new)])

    # Re-check after each poll; the listener is removed automatically on unload.
    entry.async_on_unload(coordinator.async_add_listener(_add_new))
    _add_new()
