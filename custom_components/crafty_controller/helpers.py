"""Small pure functions: tidying what the user types, and checking what Crafty sends back.

Nothing here talks to the network or to Home Assistant, so every function can be tested on its own. Each check turns
an odd value into a safe default (None, False, the server ID) instead of letting it reach an entity.
"""

from typing import Any, TypedDict
from urllib.parse import quote

from .const import MAX_MODEL_LENGTH, MAX_NAME_LENGTH, MAX_VERSION_LENGTH, SERVER_ID_PATTERN

# A decoded JSON object from Crafty, before any of its fields are checked.
type JsonObject = dict[str, Any]


class CraftyServer(TypedDict):
    """One server's record as the entities read it, built by parse_server from what Crafty sends.

    name    - display name from Crafty (the server ID if it has none), at most MAX_NAME_LENGTH characters
    type    - Crafty's server type, e.g. "minecraft-java" (None if it sent none), shown as the device's model
    version - the Minecraft version the server reports, e.g. "Paper 1.21.10" (None while it can't be pinged), shown
              as the device's software version
    port    - Minecraft port (None if Crafty did not report a valid one)
    running - the server process is running (what the switch shows)
    online  - the server answers Crafty's ping, i.e. players can join (what the Status sensor shows; stays False
              while it is starting)
    """

    name: str
    type: str | None
    version: str | None
    port: int | None
    running: bool
    online: bool


def tidy_url(url: str) -> str:
    """Tidy a typed URL: trim spaces, drop a trailing "/", assume https."""
    url = url.strip().rstrip("/")
    if "://" not in url:
        url = "https://" + url
    return url


def valid_server_id(value: Any) -> str | None:
    """The server ID as a string if it looks like a Crafty server ID (a UUID or a number), else None."""
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if isinstance(value, str) and SERVER_ID_PATTERN.fullmatch(value):
        return value
    return None


def server_path(server_id: str, *parts: str) -> str:
    """The API path for one server, e.g. server_path(sid, "stats") -> "/servers/<sid>/stats".

    Raises ValueError (one of const.ERRORS) for an ID that isn't valid; a valid one is percent-encoded anyway.
    """
    if valid_server_id(server_id) != server_id:
        raise ValueError(f"Not a valid Crafty server ID: {server_id!r}")
    return "/".join(["/servers", quote(server_id, safe=""), *parts])


def flag(value: Any) -> bool:
    """True only for a real True or the string "True" (Crafty sends either); anything else counts as False."""
    return value is True or value == "True"


def port(value: Any) -> int | None:
    """A port number (1-65535) from an int or a string of digits, else None."""
    if isinstance(value, str) and value.isdigit():
        value = int(value)
    if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 65535:
        return value
    return None


def text(value: Any, limit: int) -> str | None:
    """A trimmed string of at most `limit` characters, or None when it isn't a string or is empty."""
    if not isinstance(value, str):
        return None
    return value.strip()[:limit] or None


def version(value: Any) -> str | None:
    """The Minecraft version a server reports, or None.

    Crafty fills the ping fields with the string "False" while a server can't be pinged (stopped or starting), so
    that counts as no version, like a missing or empty one.
    """
    reported = text(value, MAX_VERSION_LENGTH)
    return None if reported in ("False", "None") else reported


def parse_server(server_id: str, server: JsonObject, stats: JsonObject) -> CraftyServer:
    """Combine one entry of GET /servers with its GET /servers/{id}/stats reply into a CraftyServer.

    Every field is type-checked, so odd values become a safe default instead of reaching an entity.
    """
    # The API spec is inconsistent about whether stats fields sit at the top level or inside "data", so look in both.
    data = stats.get("data")
    nested: JsonObject = data if isinstance(data, dict) else {}

    def field(key: str) -> Any:
        """A stats field from the top level, or from inside "data" when it isn't there."""
        return stats.get(key, nested.get(key))

    return {
        "name": text(server.get("server_name"), MAX_NAME_LENGTH) or server_id,
        "type": text(server.get("type"), MAX_MODEL_LENGTH),
        "version": version(field("version")),
        "port": port(server.get("server_port")) or port(field("server_port")),
        "running": flag(field("running")),
        # Crafty reports the ping result as the string "True" or a real boolean; a missing value counts as offline.
        "online": flag(field("int_ping_results")),
    }
