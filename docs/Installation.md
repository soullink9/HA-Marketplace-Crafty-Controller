# Installation

**Needs:** Home Assistant 2026.12.3 or newer, and a Crafty Controller 4 (API v2) that Home Assistant can reach over your network. Nothing else: the integration has no Python packages of its own and contacts no other host.

Only the latest Home Assistant release is supported. The Marketplace doesn't offer a version of this integration to a Home Assistant that is too old for it; that installation keeps the last version that works for it.

## What it works with

- **Supported:** Crafty Controller 4 and its API v2, and every kind of server Crafty manages (Java editions such as Vanilla, Paper or Forge, and Bedrock), each shown as its own device.
- **Not supported:** Crafty Controller 3 and older (they have a different API), and Minecraft servers that Crafty doesn't manage.

## From the Marketplace

1. Open **Settings → Marketplace**, search for **Crafty Controller** and install it. (The **Open in the Marketplace** button in the [README](../README.md) does the searching for you.)
2. A first install is ready straight away, with no restart, because the integration is set up from the UI.

If it isn't listed, add it as a custom repository from its link: `https://github.com/soullink9/HA-Marketplace-Crafty-Controller`, category **Integration**.

## By hand

1. Download `crafty_controller.zip` from the [latest release](https://github.com/soullink9/HA-Marketplace-Crafty-Controller/releases/latest), or copy the [`custom_components/crafty_controller`](../custom_components/crafty_controller) folder from this repository.
2. Put it in `/config/custom_components/`, so that you have:

   ```text
   config/custom_components/crafty_controller/__init__.py
   config/custom_components/crafty_controller/manifest.json
   ...
   ```

3. **Restart Home Assistant.** A full restart is needed the first time; reloading isn't enough for a brand-new integration.

## Adding the integration

1. Go to **Settings → Devices & services → Add integration** and search for **Crafty Controller**.
2. Fill in the form (each field is explained in [Settings](Settings.md)):
   - **URL** of your Crafty, for example `https://192.168.1.10:8443`
   - **API token**
   - **Verify SSL certificate** (on by default; turn it off only for Crafty's own self-signed certificate)
3. When it connects, every Minecraft server in Crafty appears as a device, each with a switch and a status sensor ([Entities](Entities.md)).

Nothing showing up, or an error on the form? See [Troubleshooting](Troubleshooting.md).

## Updating

The Marketplace shows new versions under **Settings → Updates**. After installing an update, Home Assistant asks for a restart (offered as a repair under **Settings → System → Repairs**); the new version runs once it has restarted. When installed by hand, replace the folder with the new one and restart.

What changed in each version is in the [changelog](../CHANGELOG.md).

## Removing

1. **Settings → Devices & services → Crafty Controller → ⋮ → Delete** removes the integration, its devices and entities, and the stored API token.
2. To remove the files too, uninstall it from the Marketplace (or delete `/config/custom_components/crafty_controller/`) and restart Home Assistant.
3. You can then delete the API key you made for Home Assistant in Crafty.
