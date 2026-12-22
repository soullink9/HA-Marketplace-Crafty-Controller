# Tests

The tests use `pytest` with Home Assistant's own `pytest-homeassistant`, so a real Home Assistant runs in the test process. Crafty is faked at the HTTP layer (`conftest.py`), so they need no network and no Crafty. Run them from the repository root, as [CONTRIBUTING.md](../CONTRIBUTING.md#checking-a-change) shows; `scripts/check.sh tests` is what the workflows run.

| File | What it checks |
|---|---|
| `conftest.py` | Not a test: the fake Crafty (servers, and every way a reply can go wrong), a config entry for it, and setting the integration up |
| `fixtures/` | Replies recorded from a real Crafty (`servers.json`, `stats.json`), other reply shapes Crafty sends, and malformed ones |
| `test_init.py` | Set-up and unload, a Crafty that can't be reached or rejects the token at start-up, devices (maker, model, software version, link), unique IDs, servers added, removed, renamed, hostile server lists, one server failing, invalid server IDs, the stats request limit, deleting a stale device, entity ID renames, logging an unreachable Crafty once, the redirect repair issue |
| `test_config_flow.py` | The set-up form, every error it can show (and recovering from it), duplicates, reconfigure and reauth |
| `test_switch.py` | The switch's state, starting and stopping, the requested state shown while Crafty catches up, and refused actions |
| `test_binary_sensor.py` | The status sensor, a server that's still starting, Crafty's different reply shapes, odd values |
| `test_diagnostics.py` | The diagnostics download, and that no token, address or path survives redaction |
| `test_helpers.py` | The pure functions: tidying a URL, server IDs, flags, ports and parsing a recorded reply |
| `test_translations.py` | Every entity's name and icon, the English names, every form field's description, every message the code uses, and no URLs in translations (hassfest refuses them) |
| `test_quality_scale.py` | `quality_scale.yaml` names every rule of the quality scale once, each `done` or `exempt` with a reason, and agrees with `manifest.json` |
| `test_release.py` | The release scripts (versions, notes, the zip, publishing to a fake Gitea, planning GitHub's releases), every workflow's telemetry and shell settings, and that the minimum Home Assistant version and docs links agree everywhere |

`requirements_test.txt` pins `pytest-homeassistant` (with its `bluetooth` extra, which pins the Bluetooth packages its plugin needs) to the Home Assistant release the integration targets (2026.12.3), and `mypy` for the type check that `scripts/check.sh tests` runs after the tests.
