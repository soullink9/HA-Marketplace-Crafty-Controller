"""translations/en.json and icons.json: every name, icon, form field and error message is there, and hassfest's rules
are kept (it runs only on GitHub, so this catches what it would reject before a release)."""

import json
from pathlib import Path
import re

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.crafty_controller.const import DOMAIN

PACKAGE = Path(__file__).parents[1] / "custom_components" / DOMAIN
TRANSLATIONS = json.loads((PACKAGE / "translations" / "en.json").read_text())
ICONS = json.loads((PACKAGE / "icons.json").read_text())


def strings(node, path=""):
    """Every (path, string) in the translations, however deep."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from strings(value, f"{path}.{key}" if path else key)
    else:
        yield path, node


def test_no_urls_in_translations() -> None:
    """hassfest refuses URLs in translation strings: example addresses go in through description_placeholders."""
    with_urls = [path for path, text in strings(TRANSLATIONS) if re.search(r"https?://|www\.", text)]
    assert with_urls == []


def test_english_names_never_change() -> None:
    """Entity names are part of every user's entity IDs and dashboards: changing one is a breaking change."""
    assert TRANSLATIONS["entity"] == {"binary_sensor": {"status": {"name": "Status"}}}


def test_every_field_is_explained() -> None:
    """Every field on every form has a label and a data_description."""
    for step_id, step in TRANSLATIONS["config"]["step"].items():
        assert set(step["data"]) == set(step["data_description"]), step_id


def test_every_message_the_code_uses_exists() -> None:
    """Every translation_key, form error and abort reason in the code has its text in en.json."""
    code = "\n".join(path.read_text() for path in PACKAGE.glob("*.py"))
    for key in re.findall(r'translation_key="(\w+)"', code):
        assert key in TRANSLATIONS["exceptions"], key
    for key in re.findall(r'"base": "(\w+)"', code):
        assert key in TRANSLATIONS["config"]["error"], key
    for key in set(re.findall(r'reason="(\w+)"', code)) | {"already_configured", "reauth_successful"}:
        assert key in TRANSLATIONS["config"]["abort"], key


async def test_every_entity_has_a_name_and_icon(
    hass: HomeAssistant, setup_integration, entity_registry: er.EntityRegistry
) -> None:
    """Every entity's translation key has an icon in icons.json, and a name in en.json unless it takes the device's."""
    entities = [entry for entry in entity_registry.entities.values() if entry.platform == DOMAIN]
    assert entities
    for entry in entities:
        assert entry.translation_key in ICONS["entity"][entry.domain], entry.entity_id
        assert "default" in ICONS["entity"][entry.domain][entry.translation_key]
        if entry.domain == "switch":
            assert entry.original_name is None  # named after the server itself
        else:
            expected = TRANSLATIONS["entity"][entry.domain][entry.translation_key]["name"]
            assert entry.original_name == expected
