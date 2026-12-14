# Privacy

The integration talks to one place only: the Crafty Controller address you enter. It has no account, no cloud service and no tracking, and it doesn't use your location.

| Sent to | What is sent | Why | How often |
|---|---|---|---|
| Your Crafty (`GET /api/v2/servers`) | Your API token | To list the servers the token can see | Every 30 seconds, and once when you set up, reconfigure or enter a new token |
| Your Crafty (`GET /api/v2/servers/<id>/stats`) | Your API token and the server's Crafty ID | To read whether the server is running and answering | Every 30 seconds, for each server |
| Your Crafty (`POST /api/v2/servers/<id>/action/start_server` or `stop_server`) | Your API token and the server's Crafty ID | To start or stop the server | Only when you (or an automation) use the switch |

Nothing else is sent anywhere. Installing and updating through the Marketplace downloads the integration from GitHub, which is the Marketplace's doing, not the integration's.

## Telemetry

None. Nothing in this project sends telemetry, analytics, usage or crash reports: not the integration, not its tests and not its workflows. The integration has no Python packages of its own. These tools were checked:

| Tool | Where | Status |
|---|---|---|
| GitHub CLI (`gh`) | GitHub's release workflow | Sends usage telemetry by default; turned off with `GH_TELEMETRY=false` and `DO_NOT_TRACK=1` in every workflow |
| `actions/checkout` | GitHub workflows | On pull requests to a public repository it reports a "stale merge" to GitHub, with no switch to turn it off; workflows that run on pull requests fetch the code with plain `git` instead |
| hassfest, the HACS action, `actions/setup-python`, ruff | GitHub workflows | Checked: no telemetry |
| `pytest-homeassistant`, mypy | The tests and the type check, in every workflow | Checked: no telemetry. The tests also block all network access |
| pip | Every workflow, installing ruff and the test packages from PyPI | Its User-Agent (operating system, Python version) feeds PyPI's public download statistics. That is PyPI's server log, not code in this repository, and can't be switched off. Its "new version" check is turned off |

## Security

- **Credentials.** The API token is stored in Home Assistant's config entry for the integration, like every other integration's credentials, and is sent only to the Crafty address you entered. It never appears in logs, and the diagnostics download leaves out the token, the Crafty address and the paths, IP addresses and start commands in Crafty's replies.
- **TLS.** **Verify SSL certificate** is on by default, so the token only goes to a Crafty whose certificate Home Assistant trusts. [Settings](Settings.md#verify-ssl-certificate) explains what turning it off means.
- **Redirects** are never followed, so the token can't be sent somewhere else; enter the address Crafty ends up on.
- **Replies are checked** before they are used: at most 1 MiB, Crafty's own reply format, sensible values, and server IDs that look like Crafty's. A broken or hostile reply makes entities unavailable instead of reaching them.
- **Reporting a vulnerability:** privately, as [SECURITY.md](../SECURITY.md) explains, never in a public issue.
