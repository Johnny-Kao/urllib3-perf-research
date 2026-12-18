"""Differential and benchmark evidence for P3 readinto()."""

from __future__ import annotations

import http.client
import io
import time

from urllib3.response import HTTPResponse


class FakeSocket:
    def __init__(self, wire: bytes) -> None:
        self._io = io.BytesIO(wire)

    def makefile(self, mode="r", *args, **kwargs):
        return self._io


def make_response(wire: bytes, method="GET", decode_content=False) -> HTTPResponse:
    original = http.client.HTTPResponse(FakeSocket(wire), method=method)
    original.begin()
    return HTTPResponse(
        body=original,
        headers=dict(original.getheaders()),
        status=original.status,
        preload_content=False,
        decode_content=decode_content,
        enforce_content_length=True,
        original_response=original,
        request_method=method,
    )


def old_readinto(response: HTTPResponse, buffer: bytearray) -> int:
    data = response.read(len(buffer))
    if not data:
        return 0
    buffer[: len(data)] = data
    return len(data)


def drain(response, size: int, old: bool):
    output = bytearray()
    buffer = bytearray(size)
    try:
        for _ in range(100000):
            count = old_readinto(response, buffer) if old else response.readinto(buffer)
            if count == 0:
                return bytes(output), None
            output += buffer[:count]
        raise AssertionError("did not reach EOF")
    except Exception as exc:  # compare the exception contract too
        return bytes(output), f"{type(exc).__name__}: {exc}"


def length_wire(body: bytes) -> bytes:
    return b"HTTP/1.1 200 OK\r\n" + f"Content-Length: {len(body)}\r\n\r\n".encode() + body


def chunked_wire(chunks: list[bytes]) -> bytes:
    encoded = b"".join(f"{len(c):x}\r\n".encode() + c + b"\r\n" for c in chunks)
    return b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n" + encoded + b"0\r\n\r\n"


def check(name, wire, size, method="GET", decode_content=False):
    before = drain(make_response(wire, method, decode_content), size, True)
    after = drain(make_response(wire, method, decode_content), size, False)
    assert before == after, (name, before, after)
    print(f"PASS {name}: {len(after[0])} bytes, exception={after[1]!r}")


def benchmark():
    body = b"x" * (2 * 1024 * 1024)
    wire = length_wire(body)
    runs, size = 5, 64 * 1024

    def measure(old):
        total = 0.0
        for _ in range(runs):
            start = time.perf_counter()
            result, error = drain(make_response(wire), size, old)
            total += time.perf_counter() - start
            assert result == body and error is None
        return total / runs

    before, after = measure(True), measure(False)
    print(f"BENCHMARK body=2MiB buffer=64KiB runs={runs}")
    print(f"allocate_copy_seconds={before:.6f}")
    print(f"candidate_readinto_seconds={after:.6f}")
    print(f"speedup={before / after:.2f}x")


def main():
    body = b"A" * 5000
    check("content-length exact", length_wire(body), 5000)
    check("content-length small reads", length_wire(body), 333)
    wire = chunked_wire([b"hello " * 100, b"world " * 50, b"!" * 37])
    check("chunked one-byte reads", wire, 1)
    check("chunked boundary reads", wire, 97)
    check("chunked large reads", wire, 4096)
    check("HEAD response", b"HTTP/1.1 200 OK\r\nContent-Length: 1234\r\n\r\n", 64, "HEAD")
    check("truncated content-length", b"HTTP/1.1 200 OK\r\nContent-Length: 50\r\n\r\nshort", 8)
    check("close-delimited body", b"HTTP/1.1 200 OK\r\n\r\n" + b"close-delimited" * 20, 17)

    import gzip

    decoded = b"decoded " * 500
    compressed = gzip.compress(decoded)
    check(
        "gzip stays on decoder path",
        b"HTTP/1.1 200 OK\r\n"
        + f"Content-Length: {len(compressed)}\r\nContent-Encoding: gzip\r\n\r\n".encode()
        + compressed,
        31,
        decode_content=True,
    )
    benchmark()
    print("ALL P3 CHECKS PASSED")


if __name__ == "__main__":
    main()
