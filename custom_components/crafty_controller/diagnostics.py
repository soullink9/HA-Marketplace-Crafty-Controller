"""Diagnostics: what Settings → Devices & services → Crafty Controller → ⋮ → Download diagnostics gives.

It holds the entry's settings, the data the entities show, and Crafty's last replies as they came, which is what makes
a bug report useful. The API token, the Crafty address and anything in Crafty's replies that points at the Crafty
machine (IP addresses, paths, the command line a server starts with) are redacted first.
"""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant

from .coordinator import CraftyConfigEntry

# Keys whose values never appear in a diagnostics download, wherever they sit. The first two are the entry's own;
# the rest are fields of Crafty's server records.
TO_REDACT = {
    CONF_TOKEN,
    CONF_URL,
    "server_ip",
    "path",
    "log_path",
    "executable",
    "execution_command",
    "executable_update_url",
    "backup_path",
    "created_by",
}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: CraftyConfigEntry) -> dict[str, Any]:
    """The entry's settings, the parsed data and Crafty's last replies, with secrets and addresses redacted."""
    coordinator = entry.runtime_data
    return async_redact_data(
        {
            "entry": {"data": dict(entry.data), "options": dict(entry.options)},
            "last_update_success": coordinator.last_update_success,
            "servers": coordinator.data,
            "crafty_replies": coordinator.last_replies,
        },
        TO_REDACT,
    )
