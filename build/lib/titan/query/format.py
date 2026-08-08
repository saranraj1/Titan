"""Output formatting. Spec section 14.

Two formats, one source. The JSON envelope is the contract (the VS Code
extension and CI both parse it); the text table is a rendering of the same
dict. There is no code path that can produce a table containing something the
JSON does not, which is the only way to keep a human-facing and a
machine-facing output honest with each other.

schema_version is in every envelope from day one. Adding it later means every
consumer has to handle its absence forever.
"""

from __future__ import annotations

import json
from typing import Any

SCHEMA_VERSION = 1


def envelope(command: str, payload: dict[str, Any], **extra: Any) -> dict[str, Any]:
    out = {
        "schema_version": SCHEMA_VERSION,
        "command": command,
        "target": payload.get("target"),
        "results": payload.get("results", []),
        "stats": {k: v for k, v in payload.items() if k not in ("results", "target")},
    }
    out.update(extra)
    return out


def as_json(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=False, default=str)


def table(rows: list[dict[str, Any]], columns: list[str] | None = None) -> str:
    if not rows:
        return "(no results)"
    cols = columns or list(rows[0].keys())
    cells = [[_cell(r.get(c)) for c in cols] for r in rows]
    widths = [
        max(len(str(cols[k])), *(len(row[k]) for row in cells)) for k in range(len(cols))
    ]
    lines = ["  ".join(str(c).ljust(widths[k]) for k, c in enumerate(cols))]
    lines.append("  ".join("-" * w for w in widths))
    for row in cells:
        lines.append("  ".join(v.ljust(widths[k]) for k, v in enumerate(row)))
    return "\n".join(lines)


def _cell(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.4f}"
    if isinstance(v, (list, tuple)):
        return ",".join(str(x) for x in v)
    return str(v)


def kv(d: dict[str, Any]) -> str:
    width = max((len(k) for k in d), default=0)
    return "\n".join(f"{k.ljust(width)}  {_cell(v)}" for k, v in d.items())
