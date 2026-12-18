# P3 — raw-body `HTTPResponse.readinto()`

## Research question

Can urllib3 use the stdlib response's `readinto()` for raw, undecoded bodies
instead of allocating a temporary `bytes` object and copying it into the
caller's buffer?

## Current research base

The patch is generated against urllib3 upstream `main` at
`2cb4be9effbdb919d95b20b7142d71826f5d103b` (2026-12-15, Release 2.8.1).
The research repository's older source mirror is not used as the test base.

## Scope and evidence

The candidate is limited to `decode_content=False`; decoded responses retain
the existing decoder/buffering path. The pyOpenSSL `2**31 - 1` safety guard
from `_fp_read()` is retained. The evidence script compares old and patched
behavior using real `http.client.HTTPResponse` objects for content-length,
chunked, HEAD, truncated, close-delimited, and gzip responses.

GitHub Actions applies the patch to the pinned upstream commit, runs the
differential evidence on Linux/macOS/Windows and Python 3.12/3.14, and runs
the upstream response tests. Benchmark output is Python-level synthetic
BytesIO-backed evidence, not an end-to-end network/TLS claim. No M5/local
machine measurement is part of this research.
