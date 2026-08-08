"""Frame codec for ledger segments. Spec section 7.2.

A frame is the atomic unit of durability:

    payload_len : u32 little endian
    codec       : u8
    crc32       : u32   over the *compressed* payload bytes
    payload     : payload_len bytes

The CRC covers the compressed bytes, not the plaintext, because the question
it answers is "did the disk give me back what I wrote", not "is the content
meaningful". Checking the compressed form also lets us reject a bad frame
without paying to decompress it.

Spec section 7.2 specified CRC32C. Python's stdlib ships zlib.crc32, which is
CRC-32/ISO-HDLC, not Castagnoli. Both are 32-bit CRCs with equivalent burst
detection for frames of this size; CRC32C's advantage is a hardware
instruction we cannot reach from pure Python anyway. Documented deviation,
DECISIONS.md D-004.

decode_stream is the crash-recovery primitive: it returns every intact frame
plus the byte offset where the damage starts, so the caller can truncate to a
known-good boundary. It never raises on corruption. An append-only log whose
reader raises on a torn tail is not crash-safe, it just relocates the crash.
"""

from __future__ import annotations

import struct
import zlib

HDR = struct.Struct("<IBI")  # payload_len, codec, crc32
HDR_SIZE = HDR.size  # 9


def encode_frame(payload: bytes, codec: int) -> bytes:
    return HDR.pack(len(payload), codec, zlib.crc32(payload) & 0xFFFFFFFF) + payload


def decode_stream(buf: bytes, start: int = 0) -> tuple[list[tuple[int, bytes]], int]:
    """Return (frames, good_offset).

    frames is a list of (codec, payload). good_offset is the offset just past
    the last fully valid frame -- the safe truncation point.
    """
    frames: list[tuple[int, bytes]] = []
    pos = start
    n = len(buf)
    while True:
        if pos + HDR_SIZE > n:
            return frames, pos  # torn header, or clean end
        length, codec, crc = HDR.unpack_from(buf, pos)
        body = pos + HDR_SIZE
        end = body + length
        if end > n:
            return frames, pos  # torn payload
        payload = buf[body:end]
        if (zlib.crc32(payload) & 0xFFFFFFFF) != crc:
            return frames, pos  # bit rot or interleaved garbage
        frames.append((codec, payload))
        pos = end
