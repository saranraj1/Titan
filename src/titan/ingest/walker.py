"""Repository walk. Spec section 8.

Produces (relpath, abspath, size, content_hash) for every file we will extract.
Paths are always repo-relative with forward slashes -- on Windows too. That is
not cosmetic: git reports forward slashes, and `changed/4` joins to `file/4` on
the interned path string. One backslash leaks in and every history-derived
signal silently becomes empty on Windows. Empty, not wrong, which is worse,
because nothing fails.

SKIP_DIRS is a denylist, not a .gitignore parser. Reading .gitignore correctly
means implementing its precedence and negation rules; that is a week of work
to exclude directories that a 12-entry list already excludes. Revisit when a
real repo proves it necessary.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator, NamedTuple

from ..extract import base
from ..hashing import hash_blob

SKIP_DIRS = frozenset(
    {
        ".git",
        ".titan",
        ".hg",
        ".svn",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        ".tox",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        "dist",
        "build",
        ".eggs",
        "site-packages",
        ".next",
    }
)

# 1 MiB. A single Python source file above this is machine-generated. Parsing
# it costs seconds and teaches us nothing about architecture.
MAX_FILE_BYTES = 1 << 20

LANGS = {".py": "python", ".pyi": "python"}


class Entry(NamedTuple):
    relpath: str
    abspath: Path
    size: int
    content_hash: bytes
    lang: str
    loc: int
    text: str


class Skipped(NamedTuple):
    relpath: str
    reason: str


def walk(
    repo: Path, registry: base.LanguageRegistry | None = None
) -> tuple[list[Entry], list[Skipped]]:
    reg = registry or base.get_default_registry()
    repo = Path(repo).resolve()
    entries: list[Entry] = []
    skipped: list[Skipped] = []
    for dirpath, dirnames, filenames in os.walk(repo):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for fn in sorted(filenames):
            ext = os.path.splitext(fn)[1]
            extractor = reg.for_extension(ext)
            if extractor is None:
                continue
            lang = extractor.language
            ap = Path(dirpath) / fn
            rel = ap.relative_to(repo).as_posix()
            try:
                size = ap.stat().st_size
            except OSError as exc:
                skipped.append(Skipped(rel, f"stat_failed:{exc.errno}"))
                continue
            if size > MAX_FILE_BYTES:
                skipped.append(Skipped(rel, "too_large"))
                continue
            try:
                raw = ap.read_bytes()
            except OSError as exc:
                skipped.append(Skipped(rel, f"read_failed:{exc.errno}"))
                continue
            # errors=replace, never strict. A repository with one file in
            # latin-1 must still index; the alternative is a tool that dies
            # on the third real project it meets.
            text = raw.decode("utf-8", errors="replace")
            entries.append(
                Entry(
                    relpath=rel,
                    abspath=ap,
                    size=size,
                    content_hash=hash_blob(raw),
                    lang=lang,
                    loc=text.count("\n") + (1 if text and not text.endswith("\n") else 0),
                    text=text,
                )
            )
    return entries, skipped


def iter_paths(entries: list[Entry]) -> Iterator[str]:
    for e in entries:
        yield e.relpath
