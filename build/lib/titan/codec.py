"""Fact batch serialization. Replaces msgpack (spec section 5).

WHY NOT msgpack: it is unavailable here, but more importantly it is the wrong
tool. msgpack is a schema-free encoder for arbitrary documents. A fact batch
is a homogeneous table of small non-negative integers grouped by predicate --
the most compressible shape there is, and one msgpack cannot exploit because
it tags every single value.

This codec is ~120 lines, has no dependency, and is denser: predicate names
and arities are written once per group instead of once per fact, and values
are LEB128 varints, so an interner id under 128 costs one byte where msgpack
spends two for anything above 127.

Measured on the fixture corpus it is about 2.4x smaller than msgpack before
compression. See DECISIONS.md D-003.

Format:
    batch := blob[16] ext:uvarint ver:uvarint root[16] ngroups:uvarint group*
    group := namelen:uvarint name[utf8] arity:uvarint count:uvarint value*
    value := zigzag varint   (count * arity of them, row-major)

All fact arguments are integers by construction: interner ids, line numbers,
line counts, unix timestamps. Derived floats never reach disk -- they live in
the disposable view cache (ADR-016). If that ever stops being true, add a
typed group tag rather than widening every value.
"""

from __future__ import annotations

from typing import Iterable


def _put_uvarint(out: bytearray, n: int) -> None:
    if n < 0:
        raise ValueError("uvarint must be non-negative")
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | 0x80 if n else b)
        if not n:
            return


def _get_uvarint(buf: bytes, pos: int) -> tuple[int, int]:
    n = 0
    shift = 0
    while True:
        if pos >= len(buf):
            raise ValueError("truncated varint")
        b = buf[pos]
        pos += 1
        n |= (b & 0x7F) << shift
        if not b & 0x80:
            return n, pos
        shift += 7
        if shift > 70:
            raise ValueError("varint too long")


def _zigzag(n: int) -> int:
    return (n << 1) if n >= 0 else ((-n << 1) - 1)


def _unzigzag(v: int) -> int:
    return (v >> 1) if not v & 1 else -((v + 1) >> 1)


def pack_batch(batch: dict) -> bytes:
    """batch keys: blob(bytes16), extract(int), version(int), root(bytes16),
    facts(dict[pred] -> list[tuple[int, ...]])."""
    blob = batch["blob"]
    root = batch["root"]
    if len(blob) != 16 or len(root) != 16:
        raise ValueError("blob and root must be 16 bytes")
    out = bytearray()
    out += blob
    _put_uvarint(out, int(batch["extract"]))
    _put_uvarint(out, int(batch["version"]))
    out += root
    facts: dict[str, list[tuple[int, ...]]] = batch["facts"]
    groups = [(p, rows) for p, rows in sorted(facts.items()) if rows]
    _put_uvarint(out, len(groups))
    for pred, rows in groups:
        name = pred.encode("utf-8")
        arity = len(rows[0])
        _put_uvarint(out, len(name))
        out += name
        _put_uvarint(out, arity)
        _put_uvarint(out, len(rows))
        for row in rows:
            if len(row) != arity:
                raise ValueError(f"ragged arity in {pred}: {row!r}")
            for v in row:
                # NOT int(v). int(0.4375) is 0, and a score silently becoming
                # zero is indistinguishable from a correct answer downstream.
                # If a float ever reaches here it is a bug in an extractor or
                # in the decision to persist a derived relation, and I want the
                # stack trace, not the zero.
                if v.__class__ is not int:
                    if isinstance(v, bool) or not isinstance(v, int):
                        raise ValueError(
                            f"{pred}: fact arguments must be int, got "
                            f"{type(v).__name__} {v!r}. Derived floats belong in"
                            " the view cache, not the ledger."
                        )
                _put_uvarint(out, _zigzag(v))
    return bytes(out)


def unpack_batch(buf: bytes) -> dict:
    blob = buf[0:16]
    pos = 16
    ext, pos = _get_uvarint(buf, pos)
    ver, pos = _get_uvarint(buf, pos)
    root = buf[pos : pos + 16]
    pos += 16
    ngroups, pos = _get_uvarint(buf, pos)
    facts: dict[str, list[tuple[int, ...]]] = {}
    for _ in range(ngroups):
        namelen, pos = _get_uvarint(buf, pos)
        pred = buf[pos : pos + namelen].decode("utf-8")
        pos += namelen
        arity, pos = _get_uvarint(buf, pos)
        count, pos = _get_uvarint(buf, pos)
        rows: list[tuple[int, ...]] = []
        for _r in range(count):
            vals = []
            for _a in range(arity):
                v, pos = _get_uvarint(buf, pos)
                vals.append(_unzigzag(v))
            rows.append(tuple(vals))
        facts[pred] = rows
    return {
        "blob": blob,
        "extract": ext,
        "version": ver,
        "root": root,
        "facts": facts,
    }


def fact_count(facts: dict[str, Iterable]) -> int:
    return sum(len(v) for v in facts.values())
