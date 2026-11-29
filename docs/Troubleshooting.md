# Troubleshooting

## Debug logging

Go to **Settings → Devices & services → Crafty Controller → ⋮ → Enable debug logging**, reproduce the problem, then **Disable debug logging**: Home Assistant downloads the log. Look for `crafty_controller`. The log never contains your API token.

**⋮ → Download diagnostics** on the same page gives the integration's settings and Crafty's last replies, with the token, the Crafty address and server paths removed. Attach both (after checking them) when you [open an issue](https://github.com/soullink9/HA-Marketplace-Crafty-Controller/issues/new/choose).

## "Config flow could not be loaded: Invalid handler specified"

Home Assistant can't load the integration's files. Check that the folder is exactly `config/custom_components/crafty_controller/`, that it directly contains `__init__.py` (two underscores each side), `manifest.json`, `config_flow.py` and the other files, and that there are no extra nested folders or `.txt` extensions. Then do a **full restart** of Home Assistant and refresh the browser. The log (**Settings → System → Logs**, search `crafty_controller`) shows the exact error.

## The integration was added but there are no devices

Crafty returned an empty server list for your token. Check from any computer:

```sh
curl -k -H "Authorization: Bearer YOUR_TOKEN" https://CRAFTY_HOST:8443/api/v2/servers
```

If the reply is `{"status":"ok","data":[]}`, the token can't see any servers: create a key with more permissions (see [Settings](Settings.md#api-token)). If you get a 403, the token is wrong or lacks API access. Once it lists servers, devices appear within 30 seconds.

## "Cannot reach Crafty at that address"

- Check the URL and port, and that Home Assistant can reach that machine (firewall, Docker networking).
- Use the address Crafty's web interface uses, including `https://` and the port.
- If Crafty uses its default self-signed certificate, turn **Verify SSL certificate** off (see [Settings](Settings.md#verify-ssl-certificate) for what that means). With it on, the certificate must be one Home Assistant trusts and must match the host name in the URL.
- Redirects aren't followed: use the address Crafty ends up on (for example `https://` instead of `http://`).
- The reply must come from Crafty's API; a login page or a reverse-proxy error page is rejected.

## "Crafty rejected the API token"

The token is wrong, revoked, or doesn't have API access. Create a new one in Crafty and enter it. If the integration is already set up, Home Assistant asks for the new token itself (see [Settings](Settings.md#a-new-api-token)).

## Everything is `unavailable`

Crafty is unreachable or the token no longer works. Check Crafty is running. If the token no longer works, Home Assistant shows a **Reauthenticate** notice under **Settings → Devices & services**: enter a new token there. The entities recover on their own once Crafty answers.

## One server is `unavailable`

Crafty returned an error for that server's status, often a permission problem for that server. Check the token's access to that server.

## A server's device disappeared

Crafty no longer lists that server for your token: it was deleted in Crafty, or the token lost access to it. Give the token access again and the server comes back within 30 seconds, with the same entity IDs.

## The switch is on but Status is off

Normal while a server is starting. If Status never turns on, the server crashed or isn't answering on its port; check its console in Crafty.

## A server I just created doesn't show up

Wait up to 30 seconds. If it still doesn't appear, the token doesn't have access to the new server.

## Known issues

- The smallest set of Crafty API key permissions that works hasn't been pinned down (see [Settings](Settings.md#api-token)).
