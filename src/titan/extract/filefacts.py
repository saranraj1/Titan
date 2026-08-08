"""Structural facts that are NOT cached per blob: file/4, module/2, layer/2.

These three are functions of the manifest, not of file contents, so caching
them in the ledger would be storing a derived value next to the thing it is
derived from -- the classic way to get two sources of truth. They are
regenerated on every open from the manifest's entry list in microseconds.

layer/2 answers a question the spec left dangling: section 10.6 uses layer(A,L)
in the architectural-violation rule but never says where it comes from. It
cannot be extracted -- a layer is an intention, not a property of source text.
So it is operator-supplied config, read from `titan.layers` at the repo root:

    src/titan/ingest    = 1
    src/titan/extract   = 2
    src/titan/datalog   = 3
    src/titan/query     = 4

Longest matching prefix wins. No file, no layers, no violations reported --
which is the correct default, because inventing a layering and then reporting
violations of it would be the tool lying with confidence.
"""

from __future__ import annotations

from pathlib import Path

from . import base
from .base import FactSink

LAYER_FILE = "titan.layers"


def read_layers(repo: Path) -> list[tuple[str, int]]:
    path = Path(repo) / LAYER_FILE
    if not path.exists():
        return []
    out: list[tuple[str, int]] = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or "=" not in line:
            continue
        prefix, _, rank = line.partition("=")
        try:
            out.append((prefix.strip().rstrip("/"), int(rank.strip())))
        except ValueError:
            continue
    # Longest prefix first so the first match is the most specific one.
    out.sort(key=lambda t: len(t[0]), reverse=True)
    return out


def derive(
    intern,
    entries: list[list],
    layers: list[tuple[str, int]],
    registry: base.LanguageRegistry | None = None,
) -> dict:
    reg = registry or base.get_default_registry()
    sink = FactSink()
    # Source files layout-aware map
    source_paths = [
        e[0] for e in entries if e[2] in (base.EXT_PYTHON, base.EXT_JAVASCRIPT, base.EXT_TYPESCRIPT)
    ]
    mods = base.module_map(source_paths)
    for entry in entries:
        path, _key, ext_id, _ver, loc = entry[0], entry[1], entry[2], entry[3], entry[4]
        if ext_id == base.EXT_GIT:
            continue
        fid = intern.intern(path)
        extractor = reg.for_id(ext_id)
        lang_name = (
            extractor.language
            if extractor is not None
            else (
                "python"
                if ext_id == base.EXT_PYTHON
                else (
                    "javascript"
                    if ext_id == base.EXT_JAVASCRIPT
                    else ("typescript" if ext_id == base.EXT_TYPESCRIPT else "unknown")
                )
            )
        )
        sink.add("file", fid, fid, intern.intern(lang_name), int(loc))
        if ext_id in (base.EXT_PYTHON, base.EXT_JAVASCRIPT, base.EXT_TYPESCRIPT):
            dotted, _is_pkg = mods.get(path, (path.rsplit(".", 1)[0].replace("/", "."), False))
            sink.add("module", fid, intern.intern(dotted))
        else:
            dotted = path.rsplit(".", 1)[0].replace("/", ".")
            sink.add("module", fid, intern.intern(dotted))
        for prefix, rank in layers:
            if path == prefix or path.startswith(prefix + "/"):
                sink.add("layer", fid, rank)
                break
    return sink.facts
