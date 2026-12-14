# Entities

Each Minecraft server in Crafty becomes one Home Assistant **device**, named after the server, with Crafty Controller as its maker, the server type Crafty reports (such as `minecraft-java`) as its model, and the Minecraft version the server runs (such as `Paper 1.21.10`) as its software version. Crafty can only read the version while the server is running, so a server that has never run since it was added shows none until it has. **Visit** on the device page opens the server's page in Crafty. Every device has two entities.

| Entity | Type | Entity ID (server "Survival") | On means | Off means |
|---|---|---|---|---|
| Switch, named after the server | `switch` | `switch.survival` | The server process is running | The server is stopped |
| Status | `binary_sensor` (connectivity) | `binary_sensor.survival_status` | The server answers Crafty's ping, so players can connect | Not reachable: stopped, still starting, or not responding |

**Attributes:** both entities carry `port`, the server's Minecraft port as reported by Crafty (empty if Crafty didn't report one).

The entity IDs are made from the server's name when the server first appears. Renaming the server in Crafty renames the device in Home Assistant (unless you've given the device your own name there) but keeps the entity IDs, so dashboards and automations keep working. You can rename entity IDs yourself; the entity keeps its history.

## Controlling a server

- Turn the switch **on** to start the server, **off** to stop it.
- The switch changes right away and Home Assistant asks Crafty for the real state straight after. While Crafty catches up (a minute at most) the switch shows the state you asked for, so it doesn't flick back. After that, whatever Crafty reports wins: a server that crashed on start goes back to off.
- If Crafty refuses the action, Home Assistant shows an error and the switch stays where it was.

## Switch vs. Status

They are different on purpose. While a server is starting, the switch is already on (the process is running) but Status stays off until the server answers. So **Status is the one to use to know a server is ready to join.**

## Unavailable

- If Crafty can't be reached (or the token stops working), all entities show `unavailable` until it answers again.
- If a single server's status can't be read, only that server's entities are `unavailable`.

## New and removed servers

- A server created in Crafty appears automatically within about 30 seconds, with its device and entities. No reload needed.
- A server deleted in Crafty (or one the API token can no longer see) has its device and entities removed at the next poll. If it comes back, it is added again with the same entity IDs.
- A device left behind can be deleted from its device page (**⋮ → Delete**). A device whose server Crafty still lists can't be deleted, because it would come straight back.
