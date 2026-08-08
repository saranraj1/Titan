"""Content addressing. Spec ADR-009.

The spec picks BLAKE3 because hashing every blob sits on the critical path
of NFR-1 (5k LOC/s). BLAKE3 is unavailable in this environment, so this
module ships a seam instead of a hard dependency:

    blake3 present   -> blake3, 16-byte digest, algo id "blake3-128"
    blake3 absent    -> hashlib.blake2b(digest_size=16), "blake2b-128"

Both are cryptographic, both give 128 bits of collision resistance, which is
what keying a correctness-critical cache actually requires. blake2b is in the
standard library and is roughly 2-3x slower than blake3 on a consumer CPU;
that is a throughput cost, never a correctness cost.

The algorithm id is written into the manifest. On mismatch Titan does a full
re-index rather than silently mixing digests from two functions -- that is
the whole reason ADR-009 said to record it.
"""

from __future__ import annotations

import hashlib
from typing import Callable

try:  # pragma: no cover - environment dependent
    import blake3 as _blake3

    ALGO = "blake3-128"

    def _new():
        return _blake3.blake3()

except ImportError:  # pragma: no cover - environment dependent
    ALGO = "blake2b-128"

    def _new():
        return hashlib.blake2b(digest_size=16)


DIGEST_SIZE = 16
ZERO = b"\x00" * DIGEST_SIZE


def hash_blob(data: bytes) -> bytes:
    h = _new()
    h.update(data)
    return h.digest()[:DIGEST_SIZE]


def hash_text(s: str) -> bytes:
    return hash_blob(s.encode("utf-8"))


def hash_dir(entries: list[tuple[str, str, bytes]]) -> bytes:
    """Hash a directory node from (name, kind, child_hash) triples.

    Entries MUST be sorted by name. Filesystem listing order varies by
    filesystem and by platform; sorting is what makes the merkle root
    reproducible, and a reproducible root is the only reason the fact cache
    is portable between a developer machine and CI. Getting this wrong makes
    the cache silently useless rather than visibly broken, so it is asserted
    here rather than assumed.
    """
    h = _new()
    prev = ""
    for name, kind, child in entries:
        assert name >= prev, f"hash_dir requires sorted entries: {prev!r} then {name!r}"
        prev = name
        h.update(len(name).to_bytes(4, "little"))
        h.update(name.encode("utf-8"))
        h.update(kind.encode("ascii"))
        h.update(child)
    return h.digest()[:DIGEST_SIZE]


def hex16(digest: bytes) -> str:
    return digest.hex()


def unhex16(s: str) -> bytes:
    return bytes.fromhex(s)
