---
name: luma-visual-qa
description: Check mobile and desktop layouts for clipping, overflow and visual regressions.
---

# Visual Qa

Capture the same screen in `before` without `--baseline` before editing. Compare the same fixture and viewport afterwards. Inspect the 390 and 1440 pixel PNGs. The changedBox field bounds changed pixels. Distinguish dynamic content and intended differences. Report inaccessible screens. Use a fresh temporary output directory and trusted, side-effect-free local pages only. Even GET requests can write data. Never retain screenshots containing real user data.

Adapt this example at the project root.

```sh
~/.luma-life/bin/luma-suite visual after http://127.0.0.1:8080/ --ready main --baseline before
```

If the tool is unavailable, run an equivalent project check and describe its limits.
