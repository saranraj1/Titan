"""The manifest: the only mutable file in .titan. Spec section 7.1.

Everything else in the store is append-only or content-addressed. That means
exactly one file can ever be in a half-written state, and it is this one, so
it gets the full atomic-rename treatment:

    write tmp -> flush -> fsync(tmp) -> os.replace -> fsync(dir)

The final fsync on the *directory* is the step everyone forgets. Without it
the rename itself can be lost on power failure even though the file contents
were durable, and you come back to the previous manifest pointing at segments
that have since been extended. That is survivable (extra frames are ignored)
which is exactly why the ordering is: append facts first, publish manifest
last. A stale manifest costs re-extraction. A premature manifest costs
corruption.

JSON, not the binary codec, because this file is small, is read once, and is
the first thing a human will open when something is wrong.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1


def default_manifest(hash_algo: str) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "hash_algo": hash_algo,
        "segments": [],
        "cache": {},
        "current": {"root": None, "entries": [], "head": None},
        "stats": {},
    }


def read(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        with open(path, "rb") as fh:
            return json.loads(fh.read().decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        # A torn manifest is recoverable: the ledger is the truth, the
        # manifest is only an index into it. Callers rebuild.
        return None


def write_atomic(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    payload = json.dumps(data, indent=1, sort_keys=True).encode("utf-8")
    with open(tmp, "wb") as fh:
        fh.write(payload)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    try:
        dfd = os.open(path.parent, os.O_RDONLY)
    except PermissionError:
        # Windows does not allow opening directories this way from Python.
        # The replace is still atomic; only the parent-directory fsync is unavailable.
        return
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)
