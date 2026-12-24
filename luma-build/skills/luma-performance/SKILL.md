---
name: luma-performance
description: Investigate slow SQLite queries, API latency and page load time.
---

# Performance

Use `EXPLAIN QUERY PLAN` to identify scans and index usage. Start with `loadMs` for pages. Warm up a safe local endpoint and repeat at least five times with identical inputs. Compare median and worst times before and after. Confirm equivalent results. Never load test production.

Inspect a private local HAR offline with `~/.luma-life/bin/luma-suite timings sample.har /api/items --method GET`. The path and method must match exactly. Hosts and query strings are grouped, so use a single server and comparable requests. Never share the HAR.

Adapt this example at the project root.

```sh
~/.luma-life/bin/luma-suite performance sample.sqlite3 "SELECT * FROM items WHERE id=1"
```

If the tool is unavailable, run an equivalent project check and describe its limits.
