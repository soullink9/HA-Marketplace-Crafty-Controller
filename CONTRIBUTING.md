# Contributing to Crafty Controller

Thanks for helping out. [Development](docs/Development.md) explains how the code is laid out and works; this page is the rules every change follows, and how releases are made.

## Checking a change

Every check runs on Python 3.14, the version Home Assistant 2026.12 runs on. In a virtual environment:

```sh
python3.14 -m venv .venv && . .venv/bin/activate
python -m pip install --require-hashes --only-binary=:all: -r requirements-ci.txt
python -m pip install -r requirements_test.txt
ruff check && ruff format --check
pytest
mypy
python3 scripts/build_package.py
```

With [uv](https://docs.astral.sh/uv/) instead: `uv venv -p 3.14 .venv`, `uv pip install --python .venv -r requirements_test.txt`, then `.venv/bin/pytest` and `.venv/bin/mypy`, and `uvx ruff@0.17.8 check` for ruff.

`scripts/check.sh` runs the same steps (installing first) and is what every workflow runs: Gitea's runner on every push, and GitHub's CI, which also runs Home Assistant's `hassfest` and the Marketplace's own checks. Those two come from GitHub and only run there.

`mypy` checks the types with the strict settings Home Assistant uses for its own Platinum integrations (in `pyproject.toml`). To see what the tests cover, install `pytest-cov` into your virtual environment (it isn't part of the checks) and run `pytest --cov=custom_components.crafty_controller --cov-report=term-missing`; every module stays above 95% (the quality scale's `test-coverage` rule), and `config_flow.py` at 100%.

## Standards for every change

- **Readable over clever.** Write code a newcomer can follow on the first read. Prefer a few plain lines with a named variable to a dense one-liner, a nested conditional expression, or a trick that needs a comment to decode.
- **Comment the why.** Every function and class has a docstring. Comments explain why the code does something non-obvious (a quirk of Crafty, a Home Assistant rule, a deliberate trade-off), not what each line does.
- **Keep names consistent.** The same words for the same things, Home Assistant's conventions for entities and config entries, `snake_case` for Python names and `camelCase` for JavaScript.
- **Keep the docs in step.** When you change a function, class or behaviour, update its docstring, its comments, the README, the pages under `docs/` and `CHANGELOG.md` in the same commit.
- **Keep the tests green.** Every change keeps existing behaviour and passes all of the tests. When you fix a bug, add the situation that caused it to the tests so it stays fixed.
- **No new dependencies without approval.** Don't add a third-party library (to `manifest.json`, the requirements files or CI) without asking in an issue first. The integration has none (`"requirements": []`).
- **Validate everything Crafty sends.** Wrong types and out-of-range values count as missing, one bad server never fails the others, replies are capped at 1 MiB, and raw replies are never logged.
- **Requests are explicit.** Every request has a timeout, never follows redirects, and verifies TLS unless the user turned that off. Server IDs are checked and percent-encoded before they go into a path, and requests per server run a few at a time.
- **Commands refresh.** After starting or stopping a server, refresh from Crafty straight away and show the requested state until Crafty confirms it or a minute passes.
- **No secrets anywhere.** The API token lives only in the config entry; logs never show it, and diagnostics redact it.
- **Security trade-offs are written down** in [Development](docs/Development.md#security-trade-offs) when a hardening step is deliberately skipped.
- **Unique IDs are permanent.** Changing an entity's translation key (part of its unique ID), its English name or a state value is a breaking change.
- **Fully typed.** Every function has type hints and `mypy` passes; a value from Crafty stays `Any` only until it is checked (`helpers.py`).
- **Keep the quality scale true.** [`quality_scale.yaml`](custom_components/crafty_controller/quality_scale.yaml) says how the integration meets each rule of Home Assistant's [integration quality scale](https://www.home-assistant.io/docs/quality_scale/). A change that affects a rule updates its entry in the same commit.
- **Keep it minimal.** The goal is a small integration: on/off, status, port, name. Think twice before adding more.

### Test layout

```text
tests/
  README.md              what each file checks
  conftest.py            the fake Crafty, a config entry, setting the integration up
  fixtures/              recorded and malformed Crafty replies
  test_init.py           set-up, unload, failures at start-up, devices following Crafty's list
  test_config_flow.py    set-up, reconfigure and reauth, every error
  test_<platform>.py     test_switch.py, test_binary_sensor.py: every entity's state and attributes
  test_diagnostics.py    the download, and that nothing in TO_REDACT survives
  test_<subject>.py      other checks (test_helpers.py, test_translations.py)
  test_release.py        the release scripts, the workflows, versions that must agree
```

Set the integration up the way Home Assistant does (`MockConfigEntry(...).add_to_hass(hass)`, then `hass.config_entries.async_setup`), read entities through `hass.states`, and fake Crafty at the HTTP layer; the tests must pass offline. `hass.async_block_till_done()` belongs in tests only, never in the integration.

### The Marketplace

`hacs.json` at the root is the Marketplace's file: the name it lists and the oldest Home Assistant the integration works with, now `2026.12.3`. The integration is a custom repository (the README's button adds it); it isn't in the Marketplace's default list. `hacs.json` doesn't set `zip_release`: the Marketplace installs `custom_components/crafty_controller/` straight from the tagged source, and the release zip is for installing by hand.

### Only the latest Home Assistant

Build against the newest Home Assistant release and its APIs, and keep no code, shims or fallbacks for older versions. When a change needs something newer, raise `homeassistant` in `hacs.json` and the "Needs" lines in the README and [Installation](docs/Installation.md) together (a test checks they agree): the Marketplace then doesn't offer the new version to anyone on an older Home Assistant, and they keep the last one that works for them. New Home Assistant behaviour that integrations opt in to is opted in to straight away.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/): a type, then a short summary in the imperative, lower case. A release commit ends its subject with `, release <version>`. The body is a sentence or two on what changed for the user and why, then a bullet list.

```text
feat: show each server's type as its device model, release 2026.12.3
fix: keep the last value when Crafty is briefly unreachable, release 2026.12.4
refactor: split the coordinator's update into steps
docs: explain the API token's permissions
test: cover a stats reply with a missing field
ci: run the tests on Python 3.14
chore: update the CI actions, release 2026.12.5
```

A breaking change adds `!` after the type (`feat!: ...`) and a `BREAKING CHANGE:` paragraph, and its changelog entry opens with a bold **Breaking:** bullet. The only trailer used is `Co-authored-by:`, for a contributor whose work is applied.

## Releasing

Gitea is the main copy of this repository. It push-mirrors to GitHub, the public copy: the Marketplace installs from GitHub's releases, so every link in the docs and release notes points there.

**Versions are dates**, `YYYY.M.D` with no leading zeros (`2026.11.29`, `2026.1.5`), the day of the release in US Eastern time. A second release on the same day adds a fourth number from 2: `2026.11.29.2`, `2026.11.29.3`. Never `-R2` or another suffix: Home Assistant and the Marketplace read a suffix as a pre-release and wouldn't offer it as an update. The version lives in `custom_components/crafty_controller/manifest.json` only. (Releases up to 1.4.3 used `X.Y.Z` versions; any date version is newer, so updates keep flowing.)

Every change to anything that ships or runs (the integration, tests, scripts, workflows, pins) is a release. To cut one:

1. Make the change, with its docs and tests.
2. Bump `version` in `manifest.json`.
3. Add `## <version>` at the top of [CHANGELOG.md](CHANGELOG.md), moving anything under `## Unreleased` into it. User-facing bullets first, then `### Repository` for changes users never see.
4. Run every check above.
5. Commit on `main`, then tag: `git tag -a v<version> -m "Crafty Controller <version>"`.
6. Push both to Gitea: `git push origin main v<version>` (never the tag alone).

Then:

- Gitea's **Release** workflow (`.gitea/workflows/release.yml`) checks the tag names the manifest's version and has a changelog section (`scripts/release_notes.py`), runs every check, builds `crafty_controller.zip` and publishes the release on Gitea, titled `V<version>`. If any check fails, nothing is published. **Actions → Release → Run workflow** with a version does the same and creates the tag.
- Gitea's push mirror sends the commits and the tag to GitHub (when commits are pushed, and on its interval). Every push from it starts GitHub's **Release** workflow (`.github/workflows/release.yml`), which publishes each release tag that has no GitHub release yet, with the same files (the builds are repeatable, byte for byte), title and notes. The Marketplace picks it up from there.

A change that touches only documentation (README, `docs/`, this file and the other root `.md` files) is not a release: commit it as `docs: ...` with no version bump and no tag, and add a bullet under `## Unreleased` → `### Repository` only if readers should notice it.

**Pinning.** GitHub actions are pinned to a commit SHA (the version in a comment beside it), the Gitea image to a digest, ruff to a version and the sha256 of every wheel (`requirements-ci.txt`), and the test package exactly (`requirements_test.txt`). Update them on purpose, as a maintenance release: look up the new SHA, digest or hashes, read what changed, replace every occurrence and run the checks.

**No telemetry.** Nothing in this repository may send telemetry, analytics, usage or crash reports: not the integration, not a dependency, not CI. Every workflow's `env:` starts with `GH_TELEMETRY: "false"` and `DO_NOT_TRACK: "1"` (a test checks it), and workflows that run on pull requests fetch with plain `git` instead of `actions/checkout`, which reports to GitHub there with no off switch. When adding or updating a tool or action, check whether it reports anything and switch it off; [Privacy](docs/Privacy.md#telemetry) lists what has been checked.

**Keep every tag on Gitea.** The push mirror makes GitHub's tags match Gitea's, so a tag deleted on Gitea is deleted on GitHub too and its release turns into a draft. Never delete or move a pushed tag: fix a bad release with a new one. Never make tags or releases on GitHub itself.

**When a release doesn't appear on GitHub:**

- Check the mirror ran: on Gitea, **Settings → Repository → Mirror settings → Synchronize now** pushes straight away.
- Check GitHub's **Actions → Release** run. When more than three tags arrive in one push GitHub starts no tag workflow, but the run for the push to `main` publishes every missing release; **Run workflow** there does the same.
- A release that failed its checks gets another go at the next push. Fix the cause with a new release rather than moving the tag.

## Reporting bugs

[Open an issue](https://github.com/soullink9/HA-Marketplace-Crafty-Controller/issues/new/choose) with your Home Assistant version, the integration's version, the steps to make it happen, and the log (see [Troubleshooting](docs/Troubleshooting.md#debug-logging)).

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).
