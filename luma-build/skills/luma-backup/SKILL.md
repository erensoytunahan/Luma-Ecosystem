---
name: luma-backup
description: Back up affected source files before risky edits and restore on explicit request.
---

# Backup

Preview only affected existing sources. Exclude secrets, data, dependencies and generated files. Add `--apply` before authorized changes and report the backup ID. Preview recovery with `restore ID`. Add `--apply` only for an explicit restore request. Current files are copied first. New files remain.

Adapt this example at the project root.

```sh
~/.luma-life/bin/luma-suite backup src/app.py src/view.js
```

If the tool is unavailable, run an equivalent project check and describe its limits.
