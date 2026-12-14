# Dashboards and Automations

Examples to copy, using only Home Assistant's built-in cards and automations. They use a server called "Survival"; change `survival` in the entity IDs to your server's (see [Entities](Entities.md)).

## What you can do with it

- **See at a glance** which servers are running and which are ready to join, on any dashboard.
- **Start a server from your phone** when the kids want to play, without opening Crafty.
- **Get told when it's ready**: the Status sensor turns on only once players can connect.
- **Save power and memory** by stopping servers at night or when nobody is playing, and starting them for the weekend.
- **Use it in voice and scenes**: the switch works with any Home Assistant voice assistant or scene, like any other switch.

The sections below have ready-made examples for each.

## A card for your servers

An **Entities** card with each server's switch and status. Add a card, choose **Manual**, and paste:

```yaml
type: entities
title: Minecraft
entities:
  - entity: switch.survival
    secondary_info: last-changed
  - entity: binary_sensor.survival_status
    name: Ready to join
```

The switch starts and stops the server; **Ready to join** turns on once players can connect.

## Tell me when a server is ready

Starting a server takes a while. This sends a notification to your phone once it answers:

```yaml
alias: Minecraft server ready
triggers:
  - trigger: state
    entity_id: binary_sensor.survival_status
    from: "off"
    to: "on"
actions:
  - action: notify.notify
    data:
      message: Survival is up. Time to play!
```

## Stop the server at night

Stops the server at 23:00 if it's running, so it doesn't run (and use power) overnight:

```yaml
alias: Stop Minecraft at night
triggers:
  - trigger: time
    at: "23:00:00"
conditions:
  - condition: state
    entity_id: switch.survival
    state: "on"
actions:
  - action: switch.turn_off
    target:
      entity_id: switch.survival
```

## Start it for the weekend

Starts the server on Saturday morning:

```yaml
alias: Start Minecraft for the weekend
triggers:
  - trigger: time
    at: "09:00:00"
    weekday: sat
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.survival
```
