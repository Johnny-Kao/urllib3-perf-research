"""Differential evidence for C1 same-host parse deduplication."""

from __future__ import annotations

import itertools

import urllib3.connectionpool as connectionpool
from urllib3.connectionpool import (
    HTTPConnectionPool,
    _is_same_host,
    _normalize_host,
    _same_host_parts,
    port_by_scheme,
)
from urllib3.exceptions import HostChangedError
from urllib3.util.url import parse_url


def original(url, scheme, host, port):
    if url.startswith("/"):
        return True
    url_scheme, _, url_host, url_port, *_ = parse_url(url)
    url_scheme = url_scheme or "http"
    if url_host is not None:
        url_host = _normalize_host(url_host, scheme=url_scheme)
    if port is not None and url_port is None:
        url_port = port_by_scheme.get(url_scheme)
    elif port is None and url_port == port_by_scheme.get(url_scheme):
        url_port = None
    return (url_scheme, url_host, url_port) == (scheme, host, port)


urls = [
    "http://example.com/", "https://example.com/", "http://example.com:80/",
    "https://example.com:443/", "http://example.com:0/", "http://EXAMPLE.com/",
    "http://example.com:8080/path?q=1", "ftp://example.com/",
    "http://[fe80::1%25ethA]:8080/", "http://other.com/", "/relative/path",
    "/", "http://example.com", "https://example.com:8443/",
    "http://user:pass@example.com/",
]
configs = [
    ("http", "example.com", None), ("http", "example.com", 80),
    ("https", "example.com", 443), ("http", "example.com", 8080),
    ("https", "example.com", None), ("http", "EXAMPLE.com", None),
    ("http", "example.com", 0), ("http", "fe80::1%ethA", 8080),
]

for (scheme, host, port), url in itertools.product(configs, urls):
    expected = original(url, scheme, host, port)
    if url.startswith("/"):
        fast = True
    else:
        parsed = parse_url(url)
        fast = _same_host_parts(parsed.scheme, parsed.host, parsed.port, scheme, host, port)
    public = _is_same_host(url, scheme, host, port)
    assert (expected, fast, public).count(expected) == 3, (url, configs, expected, fast, public)

print(f"PASS differential cases: {len(urls) * len(configs)}")

for url in urls:
    expected = original(url, "http", "example.com", 80)
    actual = HTTPConnectionPool("example.com", port=80).is_same_host(url)
    assert actual == expected, (url, expected, actual)
print(f"PASS public is_same_host() cases: {len(urls)}")


calls = 0
real_parse_url = connectionpool.parse_url


def counted_parse_url(url):
    global calls
    calls += 1
    return real_parse_url(url)


connectionpool.parse_url = counted_parse_url
try:
    pool = HTTPConnectionPool("example.com", port=80)
    try:
        pool.urlopen("GET", "http://other.example/", assert_same_host=True, retries=0)
    except HostChangedError:
        pass
    else:
        raise AssertionError("expected HostChangedError")
finally:
    connectionpool.parse_url = real_parse_url

assert calls == 1, f"urlopen parsed the absolute URL {calls} times"
print("PASS urlopen absolute URL parsed once before host rejection")
print("ALL C1 CHECKS PASSED")
