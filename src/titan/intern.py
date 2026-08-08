"""Append-only string interner. Spec ADR-017.

Every string in Titan becomes a dense integer. Nothing downstream of the
extractor ever sees a str until the output boundary. This is the single
choice that makes NFR-5 (700 MB at 1M facts) reachable at all.

On-disk: two append-only files.
    strings.dat   raw utf-8 payload, concatenated
    strings.idx   fixed 12-byte entries: (offset u64, length u32)

Why (offset, length) and not offset-only, which is what the handbook drafted:
offset-only cannot detect a torn payload write. With an explicit length we
check `off + len <= len(dat)` on load and truncate the index at the first
entry that fails. That turns an undetectable corruption into a deterministic
repair. It costs 4 bytes per string.

IDs are array indices, so they are dense and stable forever. Dense matters:
downstream code indexes numpy arrays by ID directly instead of hashing.
"""

from __future__ import annotations

import os
import struct
from pathlib import Path

ENTRY = struct.Struct("<QI")  # offset u64, length u32


class Interner:
    def __init__(self, root: Path) -> None:
        root = Path(root)
        root.mkdir(parents=True, exist_ok=True)
        self._dat_path = root / "strings.dat"
        self._idx_path = root / "strings.idx"
        self._dat_path.touch()
        self._idx_path.touch()
        self._dat = open(self._dat_path, "r+b")
        self._idx = open(self._idx_path, "r+b")
        self._fwd: dict[str, int] = {}
        self._rev: list[str] = []
        self._repaired = 0
        self._load()

    # -- lifecycle ----------------------------------------------------

    def _load(self) -> None:
        self._idx.seek(0)
        raw = self._idx.read()
        self._dat.seek(0)
        payload = self._dat.read()
        n = len(raw) // ENTRY.size
        good = 0
        for i in range(n):
            off, ln = ENTRY.unpack_from(raw, i * ENTRY.size)
            if off + ln > len(payload):
                break  # torn payload write
            try:
                s = payload[off : off + ln].decode("utf-8")
            except UnicodeDecodeError:
                break  # torn mid-codepoint
            self._rev.append(s)
            self._fwd[s] = i
            good = i + 1
        if good != n:
            # Deterministic repair: drop the trailing damaged entries.
            self._repaired = n - good
            self._idx.truncate(good * ENTRY.size)
            self._idx.flush()
        self._dat.seek(0, os.SEEK_END)
        self._idx.seek(0, os.SEEK_END)

    @property
    def repaired_entries(self) -> int:
        """How many trailing entries the last open had to discard."""
        return self._repaired

    # -- api ----------------------------------------------------------

    def intern(self, s: str) -> int:
        got = self._fwd.get(s)
        if got is not None:
            return got
        b = s.encode("utf-8")
        self._dat.seek(0, os.SEEK_END)
        off = self._dat.tell()
        # Payload first, then the index entry. A crash between the two
        # orphans unreferenced bytes in .dat, which is harmless. The
        # reverse order would produce an index entry pointing past the
        # end of the payload, which is corruption.
        self._dat.write(b)
        self._idx.write(ENTRY.pack(off, len(b)))
        new_id = len(self._rev)
        self._rev.append(s)
        self._fwd[s] = new_id
        return new_id

    def resolve(self, i: int) -> str:
        return self._rev[i]

    def get(self, s: str) -> int | None:
        return self._fwd.get(s)

    def __len__(self) -> int:
        return len(self._rev)

    def flush(self, fsync: bool = False) -> None:
        self._dat.flush()
        self._idx.flush()
        if fsync:
            os.fsync(self._dat.fileno())
            os.fsync(self._idx.fileno())

    def close(self) -> None:
        try:
            self.flush(fsync=True)
        finally:
            self._dat.close()
            self._idx.close()

    def __enter__(self) -> "Interner":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class ReadOnlyInterner:
    """In-memory read-only interner wrapper for queries that must not mutate disk storage."""

    def __init__(self, parent: Interner) -> None:
        self._fwd: dict[str, int] = dict(parent._fwd)
        self._rev: list[str] = list(parent._rev)

    def intern(self, s: str) -> int:
        got = self._fwd.get(s)
        if got is not None:
            return got
        new_id = len(self._rev)
        self._rev.append(s)
        self._fwd[s] = new_id
        return new_id

    def resolve(self, i: int) -> str:
        return self._rev[i]

    def get(self, s: str) -> int | None:
        return self._fwd.get(s)

    def __len__(self) -> int:
        return len(self._rev)

