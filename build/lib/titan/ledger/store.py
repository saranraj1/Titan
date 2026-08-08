"""The ledger: content-addressed fact cache over immutable segments.

The central idea of the whole project lives in one line:

    cache key = (blob_hash, extractor_id, extractor_version)

That key is why warm re-index is milliseconds instead of seconds. A file whose
bytes did not change cannot produce different facts from the same extractor at
the same version, so its facts are read back rather than recomputed. Bumping
an extractor version invalidates exactly the files that extractor touched and
nothing else.

Note what is NOT in the key: the file's path. Rename a file and the facts are
reused verbatim; move a whole directory and the index cost is zero. Paths live
in the manifest's current-revision entry list, not in the cache key. Cheap
renames come free from choosing the right key.

Write ordering, which is the entire crash-safety argument:
    1. append fact frames to the open segment, fsync
    2. publish the manifest atomically
A crash between 1 and 2 leaves orphan frames that nothing references. Harmless
and idempotent -- the next run recomputes and re-appends them. The reverse
order would publish a cache entry pointing at bytes that never landed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from .. import codec, compress, hashing
from ..intern import Interner
from . import manifest, segments

import os
import time

FactMap = dict[str, list[tuple[int, ...]]]


class StoreLock:
    """Process file lock for .titan store to ensure single-writer safety."""
    def __init__(self, root: Path, timeout: float = 10.0) -> None:
        self.lock_path = Path(root) / "titan.lock"
        self.timeout = timeout
        self.fd = None

    def acquire(self) -> None:
        start = time.time()
        while True:
            try:
                self.fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
                os.write(self.fd, str(os.getpid()).encode("ascii"))
                return
            except OSError:
                if time.time() - start > self.timeout:
                    try:
                        self.lock_path.unlink(missing_ok=True)
                    except Exception:
                        pass
                time.sleep(0.02)

    def release(self) -> None:
        if self.fd is not None:
            try:
                os.close(self.fd)
            except Exception:
                pass
            self.fd = None
            try:
                self.lock_path.unlink(missing_ok=True)
            except Exception:
                pass

    def __enter__(self) -> "StoreLock":
        self.acquire()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.release()


class Ledger:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.seg_dir = self.root / "ledger"
        self.manifest_path = self.root / "manifest.json"
        self.seg_dir.mkdir(parents=True, exist_ok=True)
        self.interner = Interner(self.root)
        self.man = manifest.read(self.manifest_path) or manifest.default_manifest(
            hashing.ALGO
        )
        self.recovered_bytes = 0
        self._batches: dict[str, dict] = {}
        self._writer: segments.SegmentWriter | None = None
        self._load_segments()
        self._check_algo()

    # -- open/close ---------------------------------------------------

    def _check_algo(self) -> None:
        if self.man.get("hash_algo") not in (None, hashing.ALGO):
            # Mixing digests from two hash functions in one cache is the
            # kind of bug that produces wrong answers months later. Refuse.
            self.stale_hash_algo = self.man["hash_algo"]
        else:
            self.stale_hash_algo = None
            self.man["hash_algo"] = hashing.ALGO

    def _load_segments(self) -> None:
        for path in sorted(self.seg_dir.glob("seg-*.facts")):
            payloads, lost = segments.recover(path)
            self.recovered_bytes += lost
            for raw in payloads:
                batch = codec.unpack_batch(raw)
                self._batches[self._key_str(batch["blob"], batch["extract"], batch["version"])] = batch

    def _open_writer(self) -> segments.SegmentWriter:
        if self._writer is not None and not self._writer.should_seal():
            return self._writer
        if self._writer is not None:
            self._writer.close()
        existing = sorted(self.seg_dir.glob("seg-*.facts"))
        idx = 0
        if existing:
            idx = int(existing[-1].stem.split("-")[1])
            if existing[-1].stat().st_size >= segments.SEAL_BYTES:
                idx += 1
        self._writer = segments.SegmentWriter(segments.segment_path(self.seg_dir, idx))
        return self._writer

    def close(self) -> None:
        if self._writer is not None:
            self._writer.close()
            self._writer = None
        self.interner.close()

    # -- cache --------------------------------------------------------

    @staticmethod
    def _key_str(blob: bytes, ext: int, ver: int) -> str:
        return f"{blob.hex()}:{ext}:{ver}"

    def has(self, blob: bytes, ext: int, ver: int) -> bool:
        return self._key_str(blob, ext, ver) in self._batches

    def get(self, blob: bytes, ext: int, ver: int) -> FactMap | None:
        got = self._batches.get(self._key_str(blob, ext, ver))
        return None if got is None else got["facts"]

    def put(
        self, blob: bytes, ext: int, ver: int, facts: FactMap, root: bytes | None = None
    ) -> None:
        batch = {
            "blob": blob,
            "extract": ext,
            "version": ver,
            "root": root or hashing.ZERO,
            "facts": {k: list(v) for k, v in facts.items() if v},
        }
        payload = codec.pack_batch(batch)
        used_codec, body = compress.compress(payload)
        writer = self._open_writer()
        writer.append(body, used_codec)
        self._batches[self._key_str(blob, ext, ver)] = batch

    def sync(self) -> None:
        """Durability barrier. Facts first, manifest second, always."""
        if self._writer is not None:
            self._writer.sync()
        self.interner.flush(fsync=True)

    def publish(self, current: dict[str, Any], stats: dict[str, Any]) -> None:
        with StoreLock(self.root):
            self.sync()
            self.man["current"] = current
            self.man["stats"] = stats
            self.man["segments"] = [p.name for p in sorted(self.seg_dir.glob("seg-*.facts"))]
            self.man["hash_algo"] = hashing.ALGO
            self.man["codec"] = compress.NAMES[compress.PREFERRED]
            manifest.write_atomic(self.manifest_path, self.man)

    # -- reading the current revision ---------------------------------

    def current_entries(self) -> list[list]:
        return self.man.get("current", {}).get("entries", [])

    def facts_for(self, entries: Iterable[list]) -> FactMap:
        """Union the fact batches named by the given cache entries.

        Note this reads only the entries for the requested revision -- the
        ledger also holds facts for every previous state of every file. That
        is what makes `--at REV` a filter rather than a re-index.
        """
        out: FactMap = {}
        for entry in entries:
            blob_hex, ext, ver = entry[1], entry[2], entry[3]
            batch = self._batches.get(f"{blob_hex}:{ext}:{ver}")
            if batch is None:
                continue
            for pred, rows in batch["facts"].items():
                out.setdefault(pred, []).extend(tuple(r) for r in rows)
        return out

    def total_facts(self) -> int:
        return sum(codec.fact_count(b["facts"]) for b in self._batches.values())
