"""Immutable ledger segments. Spec section 7.2, ADR-004.

A segment is an append-only file of frames with an 16-byte header:

    magic   "TTNLDG01"  (8 bytes)
    codec   u8          preferred codec of the writer
    resv    7 bytes     zero

Segments are sealed at SEAL_BYTES and never modified afterwards. Immutability
is not a philosophical stance, it buys three concrete things:
  1. time travel is free -- reading an older state is reading fewer frames,
     not reconstructing a diff
  2. concurrent readers need no lock, only a byte length
  3. corruption is bounded to the tail of the newest segment, because nothing
     ever writes into the middle of a file

recover() is the SIGKILL story from spec section 16: read what is intact,
truncate the torn tail, report how many bytes were lost. Exit code 3
("corrupt-recovered") is a PASS in the test suite. Exit code 4 is a design
failure.
"""

from __future__ import annotations

import os
from pathlib import Path

from .. import compress
from . import frames

MAGIC = b"TTNLDG01"
HEADER_SIZE = 16
SEAL_BYTES = 8 * 1024 * 1024

# Crash injection for bench/harness.py. When set to N, the Nth append writes
# only half its frame and then _exit(137) with no flush and no fsync, which is
# byte-for-byte what a SIGKILL mid-write leaves on disk.
#
# Test-only code in the write path is a real cost and I thought about it. Timing
# based kills could not be made to land inside the write window reliably, and a
# mock writer would have tested the mock rather than the file. This reads one
# env var at import and compares one int per append. Unset, it does nothing.
_FAULT_AT = int(os.environ.get("TITAN_FAULT_APPEND") or 0)


class SegmentCorrupt(Exception):
    """Unrecoverable: the header itself is wrong. Maps to exit code 4."""


def segment_path(root: Path, index: int) -> Path:
    return root / f"seg-{index:05d}.facts"


class SegmentWriter:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fresh = not self.path.exists() or self.path.stat().st_size == 0
        self._fh = open(self.path, "r+b" if not fresh else "w+b")
        if fresh:
            self._fh.write(MAGIC + bytes([compress.PREFERRED]) + b"\x00" * 7)
            self._fh.flush()
            os.fsync(self._fh.fileno())
        else:
            head = self._fh.read(HEADER_SIZE)
            if head[:8] != MAGIC:
                raise SegmentCorrupt(f"{self.path}: bad magic {head[:8]!r}")
        self._fh.seek(0, os.SEEK_END)
        self._appends = 0

    def append(self, payload: bytes, codec: int) -> int:
        """Append one frame. Returns the offset it was written at."""
        off = self._fh.tell()
        frame = frames.encode_frame(payload, codec)
        self._appends += 1
        if _FAULT_AT and self._appends == _FAULT_AT:
            # Half a frame, no flush, no fsync, no cleanup handlers.
            self._fh.write(frame[: max(1, len(frame) // 2)])
            os._exit(137)
        self._fh.write(frame)
        return off

    def sync(self) -> None:
        self._fh.flush()
        os.fsync(self._fh.fileno())

    @property
    def size(self) -> int:
        return self._fh.tell()

    def should_seal(self) -> bool:
        return self.size >= SEAL_BYTES

    def close(self) -> None:
        try:
            self.sync()
        finally:
            self._fh.close()


def read_segment(path: Path) -> tuple[list[bytes], int, int]:
    """Return (payloads_decompressed, good_offset, file_size)."""
    with open(path, "rb") as fh:
        raw = fh.read()
    if len(raw) < HEADER_SIZE or raw[:8] != MAGIC:
        raise SegmentCorrupt(f"{path}: bad or missing header")
    got, good = frames.decode_stream(raw, HEADER_SIZE)
    return [compress.decompress(c, p) for c, p in got], good, len(raw)


def recover(path: Path) -> tuple[list[bytes], int]:
    """Read a segment, truncating any torn tail. Returns (payloads, lost)."""
    payloads, good, size = read_segment(path)
    lost = size - good
    if lost > 0:
        with open(path, "r+b") as fh:
            fh.truncate(good)
            fh.flush()
            os.fsync(fh.fileno())
    return payloads, lost
