"""quality_scale.yaml: every rule of Home Assistant's integration quality scale, each done or exempt with a reason.

Home Assistant's hassfest only checks this file for integrations in core, so this test does the same checks here.
"""

import json
from pathlib import Path

from homeassistant.util.yaml import load_yaml_dict

from custom_components.crafty_controller.const import DOMAIN

PACKAGE = Path(__file__).parents[1] / "custom_components" / DOMAIN

# The rules of each tier, as Home Assistant 2026.12's hassfest lists them (script/hassfest/quality_scale.py). When
# Home Assistant adds a rule, add it here and to quality_scale.yaml.
RULES = {
    "bronze": [
        "action-setup",
        "appropriate-polling",
        "brands",
        "common-modules",
        "config-flow",
        "config-flow-test-coverage",
        "dependency-transparency",
        "docs-actions",
        "docs-conditions",
        "docs-high-level-description",
        "docs-installation-instructions",
        "docs-removal-instructions",
        "docs-triggers",
        "entity-event-setup",
        "entity-unique-id",
        "has-entity-name",
        "runtime-data",
        "test-before-configure",
        "test-before-setup",
        "unique-config-entry",
    ],
    "silver": [
        "action-exceptions",
        "config-entry-unloading",
        "docs-configuration-parameters",
        "docs-installation-parameters",
        "entity-unavailable",
        "integration-owner",
        "log-when-unavailable",
        "parallel-updates",
        "reauthentication-flow",
        "test-coverage",
    ],
    "gold": [
        "devices",
        "diagnostics",
        "discovery",
        "discovery-update-info",
        "docs-data-update",
        "docs-examples",
        "docs-known-limitations",
        "docs-supported-devices",
        "docs-supported-functions",
        "docs-troubleshooting",
        "docs-use-cases",
        "dynamic-devices",
        "entity-category",
        "entity-device-class",
        "entity-disabled-by-default",
        "entity-translations",
        "exception-translations",
        "icon-translations",
        "reconfiguration-flow",
        "repair-issues",
        "stale-devices",
    ],
    "platinum": ["async-dependency", "inject-websession", "strict-typing"],
}


def load_rules() -> dict:
    """The rules section of quality_scale.yaml."""
    return load_yaml_dict(str(PACKAGE / "quality_scale.yaml"))["rules"]


def status(entry) -> str:
    """A rule's status, whether it's written plainly (`done`) or as a mapping with a comment."""
    return entry if isinstance(entry, str) else entry["status"]


def test_every_rule_listed_once() -> None:
    """Every rule of every tier is in the file, and nothing else (hassfest rejects missing and unknown rules)."""
    expected = [rule for tier in RULES.values() for rule in tier]
    assert len(expected) == len(set(expected)) == 54
    assert sorted(load_rules()) == sorted(expected)


def test_manifest_tier_is_met() -> None:
    """Every rule up to the manifest's tier is done or exempt, with a reason for each exemption."""
    tier = json.loads((PACKAGE / "manifest.json").read_text())["quality_scale"]
    assert tier == "platinum"
    rules = load_rules()
    for rule in (rule for tier_rules in RULES.values() for rule in tier_rules):
        entry = rules[rule]
        assert status(entry) in ("done", "exempt"), rule
        if status(entry) == "exempt":
            assert isinstance(entry, dict) and entry.get("comment", "").strip(), f"{rule}: an exemption needs a reason"


def test_claims_match_the_code() -> None:
    """The rules hassfest checks in the code of a core integration hold here too."""
    manifest = json.loads((PACKAGE / "manifest.json").read_text())
    flow = (PACKAGE / "config_flow.py").read_text()
    setup = (PACKAGE / "__init__.py").read_text()
    assert manifest["config_flow"] and "class CraftyFlow(ConfigFlow" in flow  # config-flow
    assert "async def async_step_reconfigure" in flow  # reconfiguration-flow
    assert "async def async_step_reauth" in flow  # reauthentication-flow
    assert "_async_abort_entries_match" in flow  # unique-config-entry
    assert "entry.runtime_data = coordinator" in setup  # runtime-data
    assert "async_config_entry_first_refresh" in setup  # test-before-setup
    assert manifest["codeowners"]  # integration-owner
    assert manifest["requirements"] == []  # dependency-transparency, async-dependency
    assert (PACKAGE / "diagnostics.py").is_file()  # diagnostics
    assert (PACKAGE / "brand" / "icon.png").is_file()  # brands
