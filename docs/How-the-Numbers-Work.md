# How the Numbers Work

There aren't many numbers here: each server has an on/off switch, an online/offline status and a port. This page says where each comes from, and how often.

## How often

Every 30 seconds Home Assistant asks Crafty for its list of servers, then for each server's status (at most four at a time, so a long list doesn't flood Crafty). After you use a switch it asks again straight away instead of waiting for the next 30 seconds.

## Where each value comes from

| What you see | Comes from | Details |
|---|---|---|
| Device name | The server's name in Crafty's server list | Cut to 100 characters. A server with no name is shown by its Crafty ID |
| Device model | The server's type in Crafty's server list | For example `minecraft-java`; empty if Crafty doesn't say |
| Device software version | `version` in the server's status | For example `Paper 1.21.10`. Crafty only knows it while the server answers its ping, so the last known version stays while a server is stopped |
| Switch: on / off | `running` in the server's status | On only when Crafty reports the server process running. Right after you start or stop a server, the switch shows what you asked for until Crafty agrees or a minute passes |
| Status: on / off | `int_ping_results` in the server's status | Crafty pings the Minecraft port; on when the server answers, so players can join. Off while the server is still starting |
| `port` attribute | The server's port in the list, or else in its status | A number from 1 to 65535; empty if Crafty reports none |

## When Crafty sends something odd

Every value is checked before it reaches an entity:

- A value of the wrong type (a status of `"yes"` or `1`, a port of `"abc"`) counts as off, or as no port, rather than breaking the update.
- A server whose status can't be read is shown as `unavailable`, and only that server.
- A server list that isn't a proper reply (an error page, a login page, more than 1 MiB, a redirect) makes every entity `unavailable` until Crafty answers properly again. A redirect also shows a repair under **Settings → System → Repairs**, because only you can fix it (see [Troubleshooting](Troubleshooting.md#crafty-controller-redirects-to-another-address)).
- Server IDs that don't look like Crafty's are skipped, and at most 200 servers are shown.
