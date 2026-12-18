# C1 — same-host check parse deduplication

## Research question

Does `HTTPConnectionPool.urlopen()` parse the same absolute URL twice during
the initial same-host check?

## Current research base

The patch is generated against urllib3 upstream `main` at
`2cb4be9effbdb919d95b20b7142d71826f5d103b` (2026-12-15, Release 2.8.1).
The research repository's older source mirror is not used as the test base.

## Scope and evidence

The candidate reuses the `parse_url()` result already created by `urlopen()`.
The public `_is_same_host()` behavior remains unchanged through a shared
comparison helper. Relative URLs remain a fast same-host case. The benefit is
conditional and mainly applies to direct pool usage; the common `PoolManager`
path generally disables `assert_same_host`.

The evidence script compares the helper and original behavior across 120 URL
and pool combinations, checks public same-host behavior, and instruments
`urlopen()` to confirm a single parse before host rejection. GitHub Actions
applies the patch to the pinned upstream commit, runs this evidence and the
upstream connection-pool tests on Linux/macOS/Windows and Python 3.12/3.14.
No M5/local-machine measurement is part of this research.
