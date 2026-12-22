# Changelog

## 2026.12.22

Dependency update. Nothing changes in how Crafty Controller works.

- **Needs Home Assistant 2026.12.3 or newer** (it was 2026.12.0). Versions before 2026.12.2 have
  [critical security flaws](https://www.home-assistant.io/blog/2026/12/11/critical-security-update-in-home-assistant-2026-12-2/)
  in `orjson`, a library Home Assistant uses, so update Home Assistant even if you don't need this release. The
  Marketplace keeps offering 2026.12.13 to older installs.

### Repository

- The tests run again on a fresh install. `habluetooth` 10.0.0 (2026-12-20) removed a function that
  `pytest-homeassistant` patches, and nothing pinned it, so every test failed. `requirements_test.txt` now installs
  `pytest-homeassistant` with its `bluetooth` extra, which pins `habluetooth` to the version it works with.
- `pytest-homeassistant` 2026.12.2 → 2026.12.3 (the tests run on Home Assistant 2026.12.3), `mypy` 2.4.1 → 2.5.0 and
  `ruff` 0.17.7 → 0.17.8.
- The test that the minimum Home Assistant version agrees everywhere now also accepts a patch release (2026.12.3).
- The Gitea jobs' `python:3.14-trixie` image moves to the 2026-12-19 build (still Python 3.14.11).
- `actions/checkout` 7.0.1, `actions/setup-python` 7.1.0, the hassfest action, the HACS action and mypy's own
  dependencies were already the latest and are unchanged.

## 2026.12.13

Crafty Controller now meets every rule of Home Assistant's integration quality scale, up to Platinum.
[`quality_scale.yaml`](custom_components/crafty_controller/quality_scale.yaml) says how it meets each one.

- **Needs Home Assistant 2026.12 or newer** (it was 2026.11). The Marketplace keeps offering 2026.12.12 to
  older installs; update Home Assistant first to get this release.
- **Each server's device shows its Minecraft version** (such as `Paper 1.21.10`) as its software version, and
  follows it when the server is updated. Crafty only knows it while a server is running, so the last known version
  stays while a server is stopped.
- **A Crafty that is switched off no longer fills the log with errors.** Home Assistant notes once, at info level,
  that Crafty can't be reached, and once more when it's back. Problems you need to fix, such as a certificate Home
  Assistant doesn't trust, are still logged as errors.
- **A Crafty that starts redirecting raises a repair** under **Settings → System → Repairs**, telling you to
  reconfigure the address, instead of only leaving its entities `unavailable`. It goes away by itself once Crafty
  answers at the new address.
- **The set-up and reconfigure forms say when Crafty redirects** ("Crafty answered with a redirect to another
  address") instead of a general "Cannot reach Crafty".
- The docs gain what Crafty Controller works with, its known limitations, and ideas for what to do with it.

### Repository

- `quality_scale.yaml` lists all 54 rules of the quality scale as done or exempt, with the reason for each
  exemption, and `manifest.json` sets `"quality_scale": "platinum"`. `tests/test_quality_scale.py` keeps the file
  complete and checks the claims hassfest would check for an integration in core.
- The tests move from the retired `pytest-homeassistant-custom-component` to Home Assistant's own
  `pytest-homeassistant` 2026.12.2, so they run on Home Assistant 2026.12.2 instead of 2026.10.4. The entity ID
  rename test is no longer skipped.
- The code is fully typed and `scripts/check.sh tests` now runs `mypy` 2.4.1 with Home Assistant core's strict
  settings (in `pyproject.toml`). The server record is a `TypedDict` (`helpers.CraftyServer`).
- New tests: the device's software version, logging an unreachable Crafty once, a certificate error logged as an
  error, the redirect repair issue and form error, and a server list with no data. Every module is at 100% line
  coverage.

## 2026.12.12

Dependency update. Nothing changes in how Crafty Controller works.

The integration has no Python requirements of its own, so a vulnerability fix in a library Home Assistant uses
reaches you through Home Assistant itself: keep Home Assistant up to date (2026.12.2 is the latest).

### Repository

- CI moves to the latest pinned versions: `ruff` 0.17.6 → 0.17.7 (it now escapes file paths and messages in its
  GitHub Actions output), and the Gitea jobs' `python:3.14-trixie` image moves to the 2026-12-08 build (Python
  3.14.11).
- `actions/checkout` 7.0.1, `actions/setup-python` 7.1.0, the hassfest action and the HACS action were already the
  latest and are unchanged.
- `pytest-homeassistant-custom-component` stays at 0.13.375 (Home Assistant 2026.10.4): no newer release exists yet.
  The Home Assistant it pins has known advisories in Pillow and orjson. The integration calls neither, and that
  environment is only installed to run the tests; Home Assistant 2026.12.2 ships the fixed Pillow.

## 2026.11.29

Versions are now dates: this is the release after 1.4.3, and the Marketplace offers it as an update as usual.

- **Servers removed in Crafty now remove their device.** A server Crafty no longer lists (deleted, or the API token
  lost access to it) has its device and entities removed at the next poll, instead of staying `unavailable` for good.
  If it comes back, it gets the same entity IDs again. A device left behind can now be deleted from its device page.
- **Servers renamed in Crafty rename their device** in Home Assistant, unless you've given the device your own name.
- **Device pages say more:** Crafty Controller as the maker, the server type (such as `minecraft-java`) as the model,
  and **Visit** opens the server's page in Crafty.
- **Download diagnostics** (**⋮** on the integration) gives the settings and Crafty's last replies for bug reports,
  with the API token, the Crafty address and server paths removed.
- Errors (Crafty unreachable, a start or stop Crafty refused) are worded the same as the rest of Home Assistant, and
  the set-up form shows "Something unexpected went wrong" instead of failing silently on an unexpected error.
- Icons for the switch (a Minecraft block) and the status sensor; the API token field on the set-up forms is
  explained.
- The licence is now the MIT License (it was the GPL-3.0).

### Repository

- Versions are dates (`YYYY.M.D`, a fourth number for a second release on the same day); tags are checked strictly,
  and releases are compared by number. No more pre-releases.
- Tests now run on a real Home Assistant with `pytest-homeassistant-custom-component` (pinned in
  `requirements_test.txt`) against a fake Crafty at the HTTP layer, replacing the stand-in simulation. New tests
  cover devices, diagnostics, translations and icons, the workflows' settings, and the minimum Home Assistant
  version agreeing everywhere.
- Every check lives in `scripts/check.sh`, which all the workflows run; GitHub's release publishing moved to
  `scripts/publish_github_release.sh`. Every workflow runs bash and starts by turning telemetry off.
- ruff is installed from `requirements-ci.txt`, pinned by version and wheel hashes.
- The integration's files follow the standard layout: `helpers.py` holds the pure functions, and the Crafty client
  moved into `coordinator.py`.
- New pages: Privacy, Dashboards and Automations, How the Numbers Work; Configuration is now Settings. New
  SECURITY.md, the Contributor Covenant as the Code of Conduct, and the icon's source art (`docs/images/icon.svg`).

## 1.4.3 (2026-11-26)

No telemetry anywhere. The integration itself is unchanged: it never sent any, and only talks to the Crafty address
you enter.

### Repository

- GitHub's release workflow turns off the GitHub CLI's usage telemetry (`GH_TELEMETRY=false`), which `gh` sends by
  default, and every tool-running GitHub workflow sets `DO_NOT_TRACK=1`.
- GitHub's CI fetches the code with plain git instead of `actions/checkout`, which on pull requests can send a
  diagnostic report to GitHub that can't be turned off.
- CONTRIBUTING.md now states the rule: no telemetry, analytics or phone-home code, from the code, dependencies or CI.

## 1.4.2 (2026-11-25)

Dependencies brought up to date. The integration itself is unchanged: it has no Python requirements of its own, and
still needs Home Assistant 2026.11 or newer.

### Repository

- GitHub workflows: `actions/checkout` 5.1.0 → 7.0.1, `actions/setup-python` 6.3.0 → 7.1.0, and Home Assistant's
  hassfest action moved to its latest commit (2026-11-23). Still pinned by commit.
- Gitea jobs now run in `python:3.14-trixie` (Debian 13, the current stable) instead of `python:3.14-bookworm`,
  pinned to the 2026-11-24 image (Python 3.14.10).
- `ruff` 0.17.6 and the HACS action were already the latest and are unchanged.

## 1.4.1 (2026-11-23)

- Fixes Home Assistant's integration check (hassfest), which failed on 1.4.0 because the set-up forms had an example
  URL in their translations. The example is now passed in as a placeholder and shown under the URL field. No other
  changes.

## 1.4.0 (2026-11-22)

Hardening after a security review.

### Set-up

- **Verify SSL certificate is now on by default** for new set-ups, so the API token only goes to a Crafty whose
  certificate Home Assistant trusts. Turn it off for Crafty's own self-signed certificate; the form now explains what
  that means. Existing set-ups keep their setting.
- **Reconfigure:** change the URL or the SSL setting from **⋮ → Reconfigure**, without removing the integration.
- **Reauthenticate:** when Crafty rejects the token, Home Assistant asks for a new one instead of leaving everything
  unavailable.

### Talking to Crafty

- Redirects are no longer followed, so the token only ever goes to the address that was set up. A redirect shows as
  "Cannot reach Crafty"; enter the address it points to.
- Every reply is checked before use: at most 1 MiB, the server list must be a list (at most 200 servers), and each
  field's type is checked (an odd name, port or state falls back to a safe value instead of reaching an entity).
- Server IDs that aren't valid Crafty IDs are skipped, and IDs are percent-encoded in every request.
- At most four stats requests run at once, instead of one per server all together.
- After a start or stop the integration refreshes from Crafty straight away. The switch shows the requested state
  until Crafty reports it (at most a minute), without changing the polled data.

### Repository

- Every GitHub action is pinned to a commit, the Gitea jobs' image to a digest, and `ruff` to a version.
- Workflows are read-only by default; only the job that publishes a release may write. The Gitea checkout no longer
  puts the token on git's command line, and GitHub's checkouts don't keep theirs.

## 1.3.0 (2026-11-15)

### Home Assistant 2026.11 or newer only

- Needs Home Assistant 2026.11 or newer (it was 2026.9). Only the latest Home Assistant is supported from now on, so
  the Marketplace doesn't offer this version to older installations; they keep 1.2.0.
- The entities stay in place when their entity ID is renamed, instead of being removed and added again (the new
  behaviour in Home Assistant 2026.11).
- The set-up form uses Probatio, Home Assistant's validation library, directly instead of the old `voluptuous` name.
- Dropped `from __future__ import annotations`, which Python 3.14 no longer needs.
- The README's Marketplace button opens the Marketplace link (`marketplace_repository`) instead of the HACS one, and
  the docs say a new install from the Marketplace needs no restart.

### Repository

- Gitea is the main copy: its runner checks every push and publishes releases (`.gitea/workflows/`), with nothing
  downloaded from GitHub, so it keeps working when GitHub can't be reached. Gitea push-mirrors to GitHub, and every
  push from it publishes on GitHub the releases GitHub doesn't have yet, with the same files and notes, where the
  Marketplace installs from.
- The release helpers live in `scripts/` and are used by both: the version check and notes, building the zip, and
  publishing on Gitea. Every release's notes now start with how to install it.
- The release's zip is now always `crafty_controller.zip` (it had the version in its name), so
  `.../releases/latest/download/crafty_controller.zip` always gets the newest. Each zip is checked before it's published.

## 1.2.0 (2026-11-04)

- Moved to its own repository, [HA-Marketplace-Crafty-Controller](https://github.com/soullink9/HA-Marketplace-Crafty-Controller), so it can be installed and updated
  from the Home Assistant Marketplace (Home Assistant 2026.11 and newer). Installing by hand works as before.
- Lists its categories, so it shows up in the right place when browsing the Marketplace. No other changes to how
  the integration works.

## 1.1.1 (2026-11-02)

- No changes to the integration.

## 1.1.0 (2026-11-01)

- No changes to the integration.

## 1.0.2 (2026-11-01)

- No changes to the integration.

## 1.0.0 (2026-11-01)

Initial release.

- One Home Assistant device per Crafty server.
- Switch to start and stop a server.
- Status sensor showing whether the server is online (answering) or offline.
- Server name (device name) and port (`port` attribute) on each entity.
- Config flow asking for the Crafty URL, API token and SSL verification.
- Servers added in Crafty later appear without reloading the integration.
- Per-server error isolation: one unreadable server does not affect the others.
- Request timeouts and clear errors when Crafty is unreachable or replies unexpectedly.
- Brand icons and a simulation test.
