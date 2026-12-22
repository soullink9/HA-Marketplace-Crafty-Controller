# Disclosure

This project was primarily created for personal use and for my family. While I may provide updates, they are not guaranteed. However, if you've stumbled upon this and find it interesting, feel free to download and use it. I had a great time building this and hope you enjoy it.

Note: Built with the assistance of Claude.ai. I'm putting it here now so you don't have to hunt for it below.

<p align="center">
  <img src="docs/images/logo.png" alt="soullink9 logo" width="200">
</p>

# Crafty Controller

Start and stop the Minecraft servers you run with [Crafty Controller](https://craftycontrol.com/) from Home Assistant, and see at a glance which ones are running and ready to join. For anyone who already runs Crafty and wants their servers on a dashboard or in an automation.

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=soullink9&repository=HA-Marketplace-Crafty-Controller&category=integration)

[![Open your Home Assistant instance and start setting up Crafty Controller.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=crafty_controller)

- **An on/off switch per server.** Turn it on to start the server, off to stop it.
- **A status sensor per server** that turns on once players can actually connect, so you know when a server has finished starting.
- **New servers appear on their own.** Create a server in Crafty and it shows up in Home Assistant within 30 seconds; delete it and its device goes away.
- **Local only.** Home Assistant talks straight to your Crafty, nothing else.
- **Setup and settings are done entirely in the UI**, with no YAML or extra packages: all it needs is your Crafty address and an API token from Crafty.

Every Minecraft server in Crafty becomes a device in **Settings → Devices & services → Crafty Controller**, named after the server, with its switch and status sensor. This is a small hobby project, deliberately minimal: it turns servers on and off and tells you what's running, and leaves everything else to Crafty.

## Install

**Needs:** Home Assistant 2026.12.3 or newer.

1. **Download.** Install **Crafty Controller** from the Marketplace (**Settings → Marketplace**), or copy [`custom_components/crafty_controller`](custom_components/crafty_controller) into `/config/custom_components/` and restart.
2. **Add the integration.** **Settings → Devices & services → Add integration → Crafty Controller**.
3. **Configure.** Enter your Crafty address (including the port), an API token from Crafty, and whether to verify Crafty's certificate. [Settings](docs/Settings.md) explains each one.

## Documentation

The other pages here cover everything else:

| Page | What's in it |
|---|---|
| [Installation](docs/Installation.md) | What it needs, installing from the Marketplace or by hand, adding, updating and removing it |
| [Settings](docs/Settings.md) | The URL, the API token and its permissions, the certificate check, and changing them later |
| [Entities](docs/Entities.md) | The switch and the status sensor, their states, attributes and entity IDs |
| [Dashboards and Automations](docs/Dashboards-and-Automations.md) | A ready-made card and automations to copy |
| [How the Numbers Work](docs/How-the-Numbers-Work.md) | Where each state and attribute comes from, and how often |
| [Troubleshooting](docs/Troubleshooting.md) | Debug logging, common problems and known issues |
| [Privacy](docs/Privacy.md) | Every request it makes, no telemetry, and how credentials are kept safe |
| [Development](docs/Development.md) | How the code is laid out and works, testing, and the release files |

## Privacy and Security

There are no accounts, no cloud service and no tracking. The integration only talks to the Crafty address you enter: it lists your servers and reads their status every 30 seconds, and sends a start or stop when you use a switch. Your Crafty API token is stored in Home Assistant's config entry for the integration, sent only to that address, and never appears in logs or diagnostics. There is no telemetry anywhere in this project, and the GitHub CLI's telemetry is turned off in its workflows; see [Privacy](docs/Privacy.md) and [SECURITY.md](SECURITY.md).

## Contributing

Bug reports and pull requests are welcome: [open an issue](https://github.com/soullink9/HA-Marketplace-Crafty-Controller/issues/new/choose). [Development](docs/Development.md) explains how the code works.

## Credits

- **[Crafty Controller](https://craftycontrol.com/)** by Arcadia Technology, the service this integration talks to through its [API v2](https://docs.craftycontrol.com/pages/developer-guide/api-reference/v2/). Crafty is licensed under the GPL-3.0; this integration contains none of its code.

This project is not affiliated with or endorsed by Arcadia Technology (Crafty Controller), Mojang or Microsoft. Minecraft is a trademark of its respective owners.

The icon is original artwork made for this project.

Everything else was written for this project, with help from Claude, Anthropic's AI model.

## License

[MIT License](custom_components/crafty_controller/LICENSE). You may use, copy, change and share this integration freely, as long as you keep the copyright notice.
