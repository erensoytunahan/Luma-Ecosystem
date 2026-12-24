# Upgrade to Luma 3.7

Use this procedure for an older checkout, a ZIP installation or a rewritten Git history. Setup reads the new folder locally. It never pulls, merges or resets the old checkout.

1. Close Luma, MCP clients and scheduled writers. Keep the old folder. Copy your existing data directory to a separate private disk if possible.
2. Extract the trusted release into a new permanent folder. Use the same OS account and the same absolute `LUMA_LIFE_HOME` if configured. The default is `~/.luma-life`. Check that the printed location contains your existing database. A blank workspace can indicate a different data path.
3. From the new folder run `python3 luma_update.py --check` for a package and runtime check. On Windows use `py -3` instead of `python3`. Check the reported tools and data location.
4. Run `python3 luma_update.py` or use the [setup launcher](../README.md). This activates the extracted version. To select specific tools run `python3 luma_setup.py codex claude` instead.
5. Run `python3 doctor.py` for connected tools or `python3 doctor.py --package-only` for standalone use. Open the new app and check your profile, tasks, notes, spending and vault. Review any manually configured MCP paths and schedules before resuming them.

## Recovery

Setup stores a private, unencrypted copy under `~/.luma-recovery/setup-*/data`, compares SHA-256 hashes and rehearses SQLite migration on a disposable copy. Links are saved as links. External link targets and files outside the data directory need separate backups. Keep enough free space for a full copy plus a database rehearsal. Copies remain until you remove them.

- **Wrong version or broken links** — `python3 luma_setup.py --repair` reinstalls the most recent tool selection from this folder.
- **Undo the last setup** — `python3 luma_update.py --rollback` switches shortcuts back and keeps your current data, including new notes. Keep the previous application folder. Rollback covers one operation, so use it before running another install or repair. A first-time install has no previous app to open.
- **Data recovery** — Close writers. Preserve your current folder separately. Copy the entire selected recovery data folder, including hidden and SQLite sidecar files, into an empty private directory. Set `LUMA_LIFE_HOME` to its absolute path and inspect it before switching. Never merge database files by hand.
- **Conflict or interrupted setup** — Preserve both application folders and the recovery folder. Check `changes.json` and the numbered originals. Resolve conflicting files separately. Only clear a stale `setup.lock` after confirming setup is no longer running and reviewing partial changes.
- **Remove integrations** — `python3 luma_setup.py --uninstall` removes matching shortcuts and keeps your data.
