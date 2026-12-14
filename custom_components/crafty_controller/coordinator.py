"""Talks to Crafty Controller: polls every server's state and holds the latest data.

`request` is the one place that sends anything to Crafty: the coordinator (polling and the switch's actions) and the
config flow (checking new details) both use it, so timeouts, auth and response checking live in a single place.
"""

import asyncio
import json
import logging
from typing import Any, override

from aiohttp import ClientConnectionError, ClientResponseError, ClientSession, ClientSSLError
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_TOKEN, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed, UpdateFailedUnreachable

from .const import (
    DOMAIN,
    ERRORS,
    MAX_PARALLEL_STATS,
    MAX_RESPONSE_BYTES,
    MAX_SERVERS,
    TIMEOUT,
    UPDATE_INTERVAL,
)
from .helpers import CraftyServer, JsonObject, parse_server, server_path, valid_server_id

_LOGGER = logging.getLogger(__name__)

# Typed alias: lets `entry.runtime_data` be recognised as a CraftyCoordinator.
type CraftyConfigEntry = ConfigEntry[CraftyCoordinator]


class RedirectError(ValueError):
    """Crafty (or a reverse proxy in front of it) answered with a redirect, which is never followed.

    A ValueError, so it is one of const.ERRORS; callers that can tell the user what to do about it catch it first.
    """


async def request(session: ClientSession, method: str, url: str, token: str) -> JsonObject:
    """Call a Crafty API v2 endpoint and return the decoded JSON body.

    Raises one of const.ERRORS on any failure. For HTTP errors the exception is an aiohttp ClientResponseError,
    whose `.status` lets callers tell a bad token (401/403) apart from other problems.

    Redirects are not followed: the token is only ever sent to the address that was set up, and a redirect (often a
    reverse proxy sending http:// to https://) is reported as an error, so the URL can be corrected instead.
    """
    async with session.request(
        method, url, headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT, allow_redirects=False
    ) as resp:
        if 300 <= resp.status < 400:
            raise RedirectError(f"Crafty answered with a redirect ({resp.status}); use the address it redirects to")
        resp.raise_for_status()
        # Read at most MAX_RESPONSE_BYTES; a bigger reply is not from a healthy Crafty.
        raw = bytearray()
        async for chunk in resp.content.iter_chunked(64 * 1024):
            raw += chunk
            if len(raw) > MAX_RESPONSE_BYTES:
                raise ValueError("Crafty's reply is too big")

    # Decode it whatever the Content-Type header says (a reverse proxy may send something odd): a body that isn't
    # JSON still fails with ValueError. Absurdly deep nesting fails the same way instead of with RecursionError.
    try:
        body = json.loads(raw)
    except RecursionError as err:
        raise ValueError("Crafty's reply is nested too deeply") from err

    # Crafty wraps every reply as {"status": "ok", "data": ...}. Anything else (including a JSON list or a login
    # page that happened to return 200) is an error.
    if not isinstance(body, dict) or body.get("status") != "ok":
        raise ValueError("Crafty returned an error or an unexpected response")
    return body


class CraftyCoordinator(DataUpdateCoordinator[dict[str, CraftyServer]]):
    """Fetches every server's state each UPDATE_INTERVAL.

    `data` is a dict keyed by Crafty server ID, values as built by helpers.parse_server. A server missing from
    `data` is shown as unavailable by its entities. `listed` is every server ID in Crafty's last server list, even
    one whose stats failed: a device whose server is no longer listed is removed (see __init__.py).
    """

    config_entry: CraftyConfigEntry

    def __init__(self, hass: HomeAssistant, entry: CraftyConfigEntry) -> None:
        """Set up the API address, session and token. The session follows the entry's SSL check setting."""
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry, update_interval=UPDATE_INTERVAL)
        self.url: str = entry.data[CONF_URL]
        self.base = self.url.rstrip("/") + "/api/v2"
        self.session = async_get_clientsession(hass, entry.data[CONF_VERIFY_SSL])
        self._token: str = entry.data[CONF_TOKEN]
        self._stats_slots = asyncio.Semaphore(MAX_PARALLEL_STATS)
        self.listed: set[str] = set()
        # Crafty's last replies as they came, for diagnostics (redacted there): they make a bug report useful.
        self.last_replies: dict[str, Any] = {}

    async def call(self, method: str, path: str) -> JsonObject:
        """Call a Crafty endpoint, e.g. call("GET", "/servers"). Raises const.ERRORS."""
        return await request(self.session, method, self.base + path, self._token)

    async def _stats(self, server_id: str) -> JsonObject:
        """One server's stats, waiting for a free slot so at most MAX_PARALLEL_STATS requests run at once."""
        async with self._stats_slots:
            return await self.call("GET", server_path(server_id, "stats"))

    @property
    def redirect_issue_id(self) -> str:
        """The ID of this entry's "Crafty redirects" repair issue (one per entry, so two Craftys don't share one)."""
        return f"redirect_{self.config_entry.entry_id}"

    async def _list_servers(self) -> dict[str, JsonObject]:
        """GET /servers: every valid server record this API token can see, keyed by server ID.

        If this fails, the whole update fails and every entity goes unavailable until Crafty answers again:
        - A token Crafty rejects raises ConfigEntryAuthFailed, which makes Home Assistant ask for a new one (reauth).
        - A Crafty that can't be reached at all (switched off, network down, no answer) raises
          UpdateFailedUnreachable, which Home Assistant logs once at info level, and once more when it is back.
        - A redirect also raises a repair issue, because only the user can fix it (by reconfiguring the address).
        - Anything else (an HTTP error, a certificate problem, a reply that isn't Crafty's) is logged once as an
          error, so it isn't mistaken for a Crafty that is merely switched off.
        """
        try:
            reply = await self.call("GET", "/servers")
        except ClientResponseError as err:
            if err.status in (401, 403):
                raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="invalid_auth") from err
            raise _cannot_connect(err) from err
        except RedirectError as err:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self.redirect_issue_id,
                config_entry_id=self.config_entry.entry_id,
                is_fixable=False,
                severity=ir.IssueSeverity.ERROR,
                translation_key="redirect",
                translation_placeholders={"url": self.url},
            )
            raise UpdateFailed(translation_domain=DOMAIN, translation_key="redirect") from err
        except ClientSSLError as err:
            # A certificate Home Assistant doesn't trust: Crafty is there, the setting or the certificate is wrong.
            raise _cannot_connect(err) from err
        except (ClientConnectionError, TimeoutError) as err:
            raise UpdateFailedUnreachable(
                translation_domain=DOMAIN,
                translation_key="unreachable",
                translation_placeholders={"error": str(err) or type(err).__name__},
            ) from err
        except ERRORS as err:
            raise _cannot_connect(err) from err
        # Crafty answers at the address that was set up, so any earlier redirect problem is solved.
        ir.async_delete_issue(self.hass, DOMAIN, self.redirect_issue_id)
        self.last_replies = {"servers": reply, "stats": {}}

        listed = reply.get("data")
        if listed is None:
            listed = []
        if not isinstance(listed, list):
            raise UpdateFailed(translation_domain=DOMAIN, translation_key="bad_server_list")

        # Keep only proper server records with a valid ID, each ID once.
        servers: dict[str, JsonObject] = {}
        for record in listed:
            server_id = valid_server_id(record.get("server_id")) if isinstance(record, dict) else None
            if server_id is None:
                _LOGGER.debug("Skipping a server record without a valid server_id")
                continue
            servers.setdefault(server_id, record)
        if len(servers) > MAX_SERVERS:
            _LOGGER.warning("Crafty listed %d servers; only the first %d are shown", len(servers), MAX_SERVERS)
            servers = dict(list(servers.items())[:MAX_SERVERS])
        _LOGGER.debug("Crafty returned %d server(s)", len(servers))
        return servers

    @override
    async def _async_update_data(self) -> dict[str, CraftyServer]:
        """List the servers, then fetch every server's stats, a few at a time.

        A server whose stats fail is left out of the data, so only its own entities go unavailable."""
        servers = await self._list_servers()

        # return_exceptions=True: one failing server (e.g. a 403) does not take the others down with it.
        stats = await asyncio.gather(*(self._stats(server_id) for server_id in servers), return_exceptions=True)

        data: dict[str, CraftyServer] = {}
        for (server_id, server), result in zip(servers.items(), stats):
            if isinstance(result, BaseException):
                # Leave it out of `data`; its entities will show as unavailable.
                _LOGGER.debug("Stats failed for server %s: %s", server_id, type(result).__name__)
                continue
            self.last_replies["stats"][server_id] = result
            data[server_id] = parse_server(server_id, server, result)
        self.listed = set(servers)
        return data


def _cannot_connect(err: Exception) -> UpdateFailed:
    """The UpdateFailed for a Crafty that couldn't be reached or answered badly, with the reason in its message."""
    return UpdateFailed(
        translation_domain=DOMAIN,
        translation_key="cannot_connect",
        translation_placeholders={"error": str(err) or type(err).__name__},
    )
