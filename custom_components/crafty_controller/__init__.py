"""Crafty Controller: start/stop Minecraft servers from Home Assistant and see their status.

File layout:
    __init__.py      set-up and unload; keeps the devices in step with Crafty's server list
    const.py         limits, timeouts, the poll interval and other fixed values
    helpers.py       small pure functions: tidy a URL, check and parse what Crafty sends
    coordinator.py   talks to Crafty: polls every 30 s and holds the data
    entity.py        base entity (device, unique ID, availability) + helper that adds entities per server
    switch.py        on/off switch per server
    binary_sensor.py online/offline status per server
    config_flow.py   set-up form (URL, API token, SSL check), reconfigure and reauth
    diagnostics.py   the diagnostics download, with the token and addresses redacted
"""

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN, PLATFORMS
from .coordinator import CraftyConfigEntry, CraftyCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: CraftyConfigEntry) -> bool:
    """Create the coordinator, do the first poll, then set up the platforms."""
    coordinator = CraftyCoordinator(hass, entry)
    # Raises ConfigEntryNotReady (HA retries automatically) if Crafty is unreachable, or ConfigEntryAuthFailed
    # (HA asks for a new token) if Crafty rejects the token.
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    @callback
    def _sync_devices() -> None:
        """Rename and remove devices to match Crafty's latest server list (only after a successful poll)."""
        if coordinator.last_update_success:
            sync_devices(hass, entry)

    # Runs after every poll; removed automatically on unload.
    entry.async_on_unload(coordinator.async_add_listener(_sync_devices))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    sync_devices(hass, entry)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CraftyConfigEntry) -> bool:
    """Unload the platforms; the coordinator is discarded with the entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: CraftyConfigEntry, device: dr.DeviceEntry
) -> bool:
    """Let the user delete a device from the UI, but only one whose server Crafty no longer lists.

    A server Crafty still lists would get its device straight back at the next poll, so deleting it is refused.
    """
    listed = entry.runtime_data.listed
    return not any(domain == DOMAIN and server_id in listed for domain, server_id in device.identifiers)


@callback
def sync_devices(hass: HomeAssistant, entry: CraftyConfigEntry) -> None:
    """Keep each server's device in step with Crafty.

    - A server Crafty no longer lists (deleted in Crafty, or the token lost access) has its device removed, with its
      entities. If it comes back, it is added again like a new server.
    - A server renamed in Crafty gets the new device name. A name the user gave the device in Home Assistant is kept:
      Home Assistant stores that separately (name_by_user) and shows it instead.
    - A server updated to another Minecraft version gets the new software version. While a server can't be pinged
      (stopped or starting) Crafty reports no version, and the last one is kept.
    """
    coordinator = entry.runtime_data
    registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        server_id = next((ident for domain, ident in device.identifiers if domain == DOMAIN), None)
        if server_id not in coordinator.listed:
            registry.async_update_device(device.id, remove_config_entry_id=entry.entry_id)
            continue
        server = coordinator.data.get(server_id)
        if server is None:
            continue
        if device.name != server["name"]:
            registry.async_update_device(device.id, name=server["name"])
        if server["version"] is not None and device.sw_version != server["version"]:
            registry.async_update_device(device.id, sw_version=server["version"])
