"""Compression seam. Spec ADR-010 chose zstd level 3.

zstandard is not installable here, so the codec is selected by a byte in the
segment header (which the spec already reserved for exactly this) and zlib is
the fallback. This is why that reserved byte was worth spending: swapping the
compressor is a one-line change and old segments stay readable, because every
segment carries the id of the codec that wrote it.

CODEC_NONE exists because it is the right choice for tiny batches. zlib on a
40-byte payload usually makes it bigger; below MIN_COMPRESS bytes we store raw
and say so in the frame.
"""

from __future__ import annotations

import zlib

CODEC_NONE = 0
CODEC_ZLIB = 1
CODEC_ZSTD = 2

MIN_COMPRESS = 96

try:  # pragma: no cover - environment dependent
    import zstandard as _zstd

    _ZC = _zstd.ZstdCompressor(level=3)
    _ZD = _zstd.ZstdDecompressor()
    PREFERRED = CODEC_ZSTD
except ImportError:  # pragma: no cover - environment dependent
    _ZC = None
    _ZD = None
    PREFERRED = CODEC_ZLIB

NAMES = {CODEC_NONE: "none", CODEC_ZLIB: "zlib", CODEC_ZSTD: "zstd-3"}


def compress(data: bytes, codec: int = PREFERRED) -> tuple[int, bytes]:
    if len(data) < MIN_COMPRESS:
        return CODEC_NONE, data
    if codec == CODEC_ZSTD and _ZC is not None:
        return CODEC_ZSTD, _ZC.compress(data)
    if codec == CODEC_ZSTD:
        codec = CODEC_ZLIB
    if codec == CODEC_ZLIB:
        return CODEC_ZLIB, zlib.compress(data, 6)
    return CODEC_NONE, data


def decompress(codec: int, data: bytes) -> bytes:
    if codec == CODEC_NONE:
        return data
    if codec == CODEC_ZLIB:
        return zlib.decompress(data)
    if codec == CODEC_ZSTD:
        if _ZD is None:
            raise RuntimeError(
                "segment was written with zstd but zstandard is not installed; "
                "install titan[fast] or re-index"
            )
        return _ZD.decompress(data)
    raise ValueError(f"unknown codec id {codec}")
