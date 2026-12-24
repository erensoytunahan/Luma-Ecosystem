---
name: luma-data-quality
description: Validate CSV and Excel imports, source changes and duplicate records.
---

# Data Quality

Derive required fields and row granularity from the source contract. Repeat `--key` for composite keys. Confirm uniqueness before selecting keys. Stop imports on missing or duplicate headers, inconsistent row widths, empty required values or duplicate keys. Zero is valid. Formula caches may be missing. Verify dates, units and totals separately.

Adapt this example at the project root.

```sh
~/.luma-life/bin/luma-suite quality source.xlsx --sheet Sheet1 --key ID --required Amount
```

If the tool is unavailable, run an equivalent project check and describe its limits.
