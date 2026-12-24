---
name: luma-ui-ux
description: Review screen design, interaction, accessibility and consistency.
---

# Ui Ux

Inspect existing components and design tokens. Check typography, colors, labels and clipping. Reuse visual QA results. Verify focus order, keyboard input, contrast, loading, empty and error states at narrow and wide sizes. Use native previews where appropriate. Use a fresh temporary output directory and trusted, side-effect-free local pages only. Even GET requests can write data. Never retain screenshots containing real user data.

Adapt this example at the project root.

```sh
~/.luma-life/bin/luma-suite visual review http://127.0.0.1:8080/ --ready main
```

If the tool is unavailable, run an equivalent project check and describe its limits.
