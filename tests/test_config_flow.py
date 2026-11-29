"""The config flow: adding Crafty, every error on the form, reconfigure and reauth."""

from unittest.mock import patch

from aiohttp import ClientConnectionError
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_TOKEN, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.crafty_controller.const import DOMAIN, EXAMPLE_URL

from .conftest import CRAFTY_URL, TOKEN, FakeCrafty, fixture_text


async def start(hass: HomeAssistant) -> dict:
    """Open the set-up form."""
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})


def defaults(result: dict) -> dict:
    """The form's fields and their defaults."""
    return {str(key): key.default() if callable(key.default) else None for key in result["data_schema"].schema}


async def test_form(hass: HomeAssistant) -> None:
    """The form asks for the URL, token and SSL check (on by default), with the example URL as a placeholder."""
    result = await start(hass)
    assert result["type"] is FlowResultType.FORM
    assert defaults(result) == {CONF_URL: None, CONF_TOKEN: None, CONF_VERIFY_SSL: True}
    assert result["description_placeholders"] == {"example_url": EXAMPLE_URL}


async def test_create_entry(hass: HomeAssistant, crafty: FakeCrafty) -> None:
    """Working details are tidied (spaces, a trailing slash) and saved, and the integration sets up."""
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: f"  {CRAFTY_URL}/ ", CONF_TOKEN: f" {TOKEN} ", CONF_VERIFY_SSL: True}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Crafty Controller"
    assert result["data"] == {CONF_URL: CRAFTY_URL, CONF_TOKEN: TOKEN, CONF_VERIFY_SSL: True}
    assert hass.states.get("switch.survival") is not None


async def test_https_assumed(hass: HomeAssistant, crafty: FakeCrafty) -> None:
    """An address typed without http:// or https:// gets https://."""
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: "crafty.test:8443", CONF_TOKEN: TOKEN, CONF_VERIFY_SSL: True}
    )
    assert result["data"][CONF_URL] == CRAFTY_URL


@pytest.mark.parametrize(
    ("fail", "error"),
    [
        ({"list_reply": (401, b'{"status": "error"}', {})}, "invalid_auth"),
        ({"list_reply": (403, b'{"status": "error"}', {})}, "invalid_auth"),
        ({"list_reply": (500, b'{"status": "error"}', {})}, "cannot_connect"),
        ({"list_reply": (200, fixture_text("login_page.html").encode(), {})}, "cannot_connect"),
        ({"list_reply": (200, b"[]", {})}, "cannot_connect"),
        ({"list_reply": (302, b"", {"Location": "https://elsewhere.test/"})}, "cannot_connect"),
        ({"list_reply": (200, b'{"status": "ok", "x": "' + b"x" * (1024 * 1024) + b'"}', {})}, "cannot_connect"),
        ({"list_error": ClientConnectionError("refused")}, "cannot_connect"),
        ({"list_error": TimeoutError()}, "cannot_connect"),
    ],
    ids=["401", "403", "500", "html", "wrong_shape", "redirect", "huge", "refused", "timeout"],
)
async def test_errors_then_success(hass: HomeAssistant, crafty: FakeCrafty, fail: dict, error: str) -> None:
    """Each problem shows its error on the form (never a false success), and fixing it lets set-up finish."""
    for name, value in fail.items():
        setattr(crafty, name, value)
    result = await start(hass)
    details = {CONF_URL: CRAFTY_URL, CONF_TOKEN: TOKEN, CONF_VERIFY_SSL: True}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], details)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    crafty.list_reply, crafty.list_error = None, None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], details)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_unexpected_error(hass: HomeAssistant, crafty: FakeCrafty) -> None:
    """A bug while checking shows "unknown" on the form instead of breaking the flow."""
    result = await start(hass)
    with patch("custom_components.crafty_controller.config_flow.request", side_effect=RuntimeError("bug")):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_URL: CRAFTY_URL, CONF_TOKEN: TOKEN, CONF_VERIFY_SSL: True}
        )
    assert result["errors"] == {"base": "unknown"}


async def test_already_configured(hass: HomeAssistant, config_entry: MockConfigEntry, crafty: FakeCrafty) -> None:
    """The same Crafty can't be added twice."""
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: f"{CRAFTY_URL}/", CONF_TOKEN: TOKEN, CONF_VERIFY_SSL: False}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reconfigure(hass: HomeAssistant, config_entry: MockConfigEntry, crafty: FakeCrafty) -> None:
    """Reconfigure shows the current URL and SSL check (no token), checks new ones with the stored token, saves them."""
    result = await config_entry.start_reconfigure_flow(hass)
    assert defaults(result) == {CONF_URL: CRAFTY_URL, CONF_VERIFY_SSL: True}
    assert "example_url" in result["description_placeholders"]

    crafty.list_error = ClientConnectionError("refused")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: CRAFTY_URL, CONF_VERIFY_SSL: False}
    )
    assert result["errors"] == {"base": "cannot_connect"}
    assert config_entry.data[CONF_VERIFY_SSL] is True  # nothing saved

    crafty.list_error = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: f" {CRAFTY_URL}/ ", CONF_VERIFY_SSL: False}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert dict(config_entry.data) == {CONF_URL: CRAFTY_URL, CONF_TOKEN: TOKEN, CONF_VERIFY_SSL: False}


async def test_reconfigure_to_another_entry(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """Reconfiguring to the address another entry already uses is refused."""
    other = MockConfigEntry(
        domain=DOMAIN, data={CONF_URL: "https://other.test:8443", CONF_TOKEN: TOKEN, CONF_VERIFY_SSL: True}
    )
    other.add_to_hass(hass)
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: "https://other.test:8443/", CONF_VERIFY_SSL: True}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth(hass: HomeAssistant, config_entry: MockConfigEntry, crafty: FakeCrafty) -> None:
    """Reauth asks for a token, refuses one Crafty rejects, and saves (trimmed) one that works."""
    result = await config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    assert result["description_placeholders"]["url"] == CRAFTY_URL

    crafty.list_reply = (403, b'{"status": "error"}', {})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_TOKEN: "WRONG"})
    assert result["errors"] == {"base": "invalid_auth"}
    assert config_entry.data[CONF_TOKEN] == TOKEN

    crafty.list_reply = None
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_TOKEN: " NEW-TOKEN "})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data[CONF_TOKEN] == "NEW-TOKEN"
