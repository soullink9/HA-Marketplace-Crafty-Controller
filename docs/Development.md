# Development

How the integration is built, for anyone changing it. [CONTRIBUTING.md](../CONTRIBUTING.md) has the rules every change follows, the checks to run and how releases are made.

## File structure

```text
custom_components/crafty_controller/
├── __init__.py        set-up and unload; keeps devices in step with Crafty's server list
├── const.py           limits, timeouts, the poll interval and other fixed values
├── helpers.py         small pure functions: tidy a URL, check and parse what Crafty sends
├── coordinator.py     request(), the one function that talks to Crafty; the coordinator that polls it
├── entity.py          base entity (device, unique ID, availability) + helper that adds entities per server
├── switch.py          on/off switch per server (start_server / stop_server)
├── binary_sensor.py   online/offline status per server
├── config_flow.py     set-up form (URL, API token, SSL check), reconfigure and reauth
├── diagnostics.py     the diagnostics download, redacted
├── manifest.json      metadata and the version (the project's only one)
├── quality_scale.yaml how the integration meets each rule of Home Assistant's quality scale
├── translations/en.json  every text the user sees: form fields, errors, entity names, exception messages
├── icons.json         entity icons by translation key
├── brand/             icon.png (256 px) and icon@2x.png (512 px); the source is docs/images/icon.svg
└── LICENSE            MIT, the same as the repository's (it ships in the release zip)
```

## How an update works

1. Every 30 seconds `CraftyCoordinator` calls `GET /api/v2/servers`. If that fails, every entity goes unavailable until Crafty answers:
   - A 401 or 403 raises `ConfigEntryAuthFailed`, which starts the reauth flow.
   - A Crafty that can't be reached (connection refused, no answer within 10 seconds) raises `UpdateFailedUnreachable`: Home Assistant logs that once at info level, and once more when Crafty is back.
   - A redirect raises `UpdateFailed` and a repair issue (`redirect_<entry ID>`) asking the user to reconfigure the address. The next good poll deletes the issue.
   - Anything else (an HTTP error, a certificate Home Assistant doesn't trust, a reply that isn't Crafty's) raises `UpdateFailed`, logged once as an error.
2. Records without a valid Crafty server ID (`SERVER_ID_PATTERN`) are skipped, each ID is taken once, and at most `MAX_SERVERS` (200) are kept. Their IDs become `coordinator.listed`.
3. For each server it calls `GET /api/v2/servers/{id}/stats`, at most four at a time (`MAX_PARALLEL_STATS`). IDs are percent-encoded in every path (`helpers.server_path`). A server whose stats fail is left out of the data, so only its entities go unavailable.
4. `helpers.parse_server()` boils each pair of replies down to the record the entities read, type-checking every field.
5. Listeners then run: `entity.async_add_servers` adds entities for new servers, and `__init__.sync_devices` removes the devices of servers no longer listed, renames devices whose server was renamed (a name the user set wins) and updates the software version when the server reports a new one.

Turning a switch on or off calls `POST /api/v2/servers/{id}/action/start_server` or `stop_server`, shows the requested state until Crafty reports it or `PENDING_STATE_SECONDS` (60) pass, and asks the coordinator to refresh straight away.

`coordinator.request()` is strict about what it accepts: a timeout of 10 seconds, no redirects (the token only goes to the configured address; a redirect raises `RedirectError`, a `ValueError`), at most 1 MiB, and Crafty's `{"status": "ok", ...}` shape. Anything else is one of `const.ERRORS`, the one tuple callers catch.

## Data shapes

`coordinator.data` is a dict keyed by Crafty server ID, each value a `helpers.CraftyServer` (a `TypedDict`):

```python
{
    "6f1c2a9e-4b7d-4e2a-9c1f-0a5b8e3d7c21": {
        "name": "Survival",  # the server ID if Crafty sends no name; at most 100 characters
        "type": "minecraft-java",  # None if Crafty sends none; the device's model
        "version": "Paper 1.21.10",  # None while the server can't be pinged; the device's software version
        "port": 25565,  # None unless 1-65535
        "running": True,  # the switch
        "online": True,  # the Status sensor
    },
}
```

`coordinator.listed` is the set of server IDs in the last good server list (including servers whose stats failed), and `coordinator.last_replies` keeps Crafty's last replies as they came, for diagnostics.

## Entity naming and IDs

- Every entity has `has_entity_name`. The switch has no name of its own (it takes the device's, the server's name); the status sensor's name, "Status", comes from `translations/en.json`. Icons come from `icons.json`.
- **Unique IDs are permanent:** `<server ID>_<translation key>`, so `<id>_power` for the switch and `<id>_status` for the sensor. Changing a translation key orphans users' entities and is a breaking change.
- Devices are identified by `(crafty_controller, <server ID>)`.
- The base entity defines `async_entity_id_changed`, opting in to Home Assistant 2026.11's in-place entity ID renames.
- Each device has Crafty Controller as its maker, the server type as its model, the Minecraft version the server reports as its software version, and a link to the server's page in Crafty. Crafty reports no serial number or hardware version for a server.

## Data sources

Crafty Controller's [API v2](https://docs.craftycontrol.com/pages/developer-guide/api-reference/v2/), on the user's own Crafty:

| Call | Used for |
|---|---|
| `GET /api/v2/servers` | List servers (ID, name, port, type); also proves the details in the config flow |
| `GET /api/v2/servers/{id}/stats` | `running`, `int_ping_results`, `version`, and the port if the list has none |
| `POST /api/v2/servers/{id}/action/{start_server\|stop_server}` | The switch |

Crafty's documentation is inconsistent about whether stats fields sit at the top of the reply or inside `data`, so both are read.

## Security trade-offs

Deliberate choices, written down so they aren't mistaken for oversights:

- **Private IP addresses are not blocked.** Crafty normally lives on the local network, and only Home Assistant administrators can enter the address, so blocking private addresses would block the normal case.
- **No unique ID for the config entry.** Crafty's API reports no ID of its own for an installation, and a host name can change, so an entry is matched to a Crafty by its URL (`_async_abort_entries_match`, and the same check in reconfigure).
- **Releases are not signed** and carry no provenance attestation; they are built from the tagged source, byte for byte the same on Gitea and GitHub.

## Quality scale

The integration meets every rule of Home Assistant's [integration quality scale](https://www.home-assistant.io/docs/quality_scale/) up to Platinum, as checked against the rule list of December 2026. [`quality_scale.yaml`](../custom_components/crafty_controller/quality_scale.yaml) lists every rule, in the same format Home Assistant core uses, with `done` or `exempt` and a reason for each exemption; `tests/test_quality_scale.py` checks that it names every rule and gives each exemption its reason. `manifest.json` says `"quality_scale": "platinum"`.

Two things work differently from an integration in Home Assistant core:

- **Nobody reviews the claim.** Home Assistant's own reviewers and its `hassfest` quality scale checks only cover integrations in core. Here the tests, `mypy` and reviews of each change keep the file true.
- **Strict typing** is checked by `mypy` in this repository (`scripts/check.sh tests`, settings in `pyproject.toml`) instead of by core's `.strict-typing` list. There is no library of our own to ship a `py.typed` file: the integration talks to Crafty with Home Assistant's shared aiohttp session.

Rules that don't apply, in short (the file has the reasons): actions and their docs, triggers and conditions (the integration adds none), dependency transparency and an async library (it has no dependencies), the options-flow docs (there is no options flow), discovery (Crafty doesn't announce itself on the network), entity categories and disabled-by-default entities (two primary entities per server).

## Testing

The tests use `pytest` with Home Assistant's own `pytest-homeassistant`, released with Home Assistant and pinned to the same version: a real Home Assistant runs in the test process, and a fake Crafty answers at the HTTP layer (`tests/conftest.py`), including the misbehaving replies a broken or hostile Crafty might send. [tests/README.md](../tests/README.md) lists what each file checks, and [CONTRIBUTING.md](../CONTRIBUTING.md#checking-a-change) how to run them.

## The test and release files

Gitea is the main copy of this repository; it push-mirrors to GitHub, the public copy people install from.

| File | What it does |
|---|---|
| `scripts/check.sh` | Every check, shared by all the workflows: `lint` (ruff), `tests` (pytest, mypy, then build the zip), or both |
| `.gitea/workflows/test.yml` | Runs `scripts/check.sh` on each push to Gitea, with no actions downloaded from GitHub |
| `.gitea/workflows/release.yml` | Publishes a release on Gitea (a pushed release tag, or the Run workflow button); its tag then reaches GitHub through the push mirror |
| `.github/workflows/ci.yml` | GitHub's checks on every push, pull request and weekly: lint, Home Assistant's `hassfest`, and the tests plus build |
| `.github/workflows/validate.yml` | The Marketplace's own checks (the HACS action), which its catalog requires |
| `.github/workflows/release.yml` | After any push from Gitea's mirror, publishes every release tag GitHub has no release for yet, with the same files, title and notes as Gitea's |
| `scripts/versions.py` | What a release tag looks like (`v2026.11.29`, `v2026.11.29.2`) and how versions sort |
| `scripts/release_notes.py` | Checks the tag against `manifest.json` and `CHANGELOG.md`, gives the release's title, writes the notes |
| `scripts/build_package.py` | Builds `dist/crafty_controller.zip`, the same bytes every time, and checks it with `check_package.py` |
| `scripts/check_package.py` | Checks the zip the way it gets installed: one `crafty_controller/` folder, a manifest at the repository's version, both brand icons at the right size, exactly the integration's files |
| `scripts/publish_gitea_release.py` | Creates or updates the Gitea release and uploads its files, through Gitea's API |
| `scripts/publish_github_release.sh` | Publishes one release on GitHub with `gh` |
| `scripts/plan_github_releases.py` | Lists the release tags GitHub has no published release for yet, oldest first, and which one becomes "Latest" |
| `tests/test_release.py` | Tests the scripts (publishing against a fake Gitea server), the workflows' telemetry and shell settings, and the facts several files must agree on |
