# Working with Luma

Start with the [command guide](guide.md). Run commands from the release folder. For Windows use `py -3` in place of `python3`.

## Personalization

Use the local profile to choose your domain, skill level and preferred assistant language. Use the [preferences template](../templates/preferences.md) outside the package. Keep custom skills, rules and templates in the private data directory. Review pending suggestions before applying them. [Sample prompts](prompts.md) cover daily work and project handoffs.

## Project tools

Follow the [routing guide](../templates/codex-routing.md) selectively. Keep existing agent instructions. The optional suite supports file backups, data checks, visual tests and reports. Run `luma-suite --help` to inspect installed capabilities. Visual checks require a browser and optional libraries. Use disposable data for screenshots.

## Optional macOS Core

Preview with `bash install.sh --core --dry-run`. Run `bash install.sh --core` only to enable the local scheduled service. It refreshes every 30 minutes and checks quota every six hours. Use `luma-core health --refresh`, `luma-core models` or `luma-core memory`. Keep personal scripts in `~/.luma-life/extensions/`.

Daily unencrypted archives retain up to 14 days on the same disk. They cover selected local data, the database, profile, extensions and custom files. Keep a separate off-device backup. Preview with `luma-core backup --dry-run`. Verify recovery with `luma-core restore YYYY-MM-DD NEW_FOLDER --dry-run` and extract only to an empty location.

To stop the service run `launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/local.luma.core.plist`. Move the plist outside LaunchAgents to keep it disabled at login.
