"""Derivation trees. Spec section 4 (L4), success criterion S-7.

This is the feature I would keep if I had to delete every other one. Every
code-intelligence tool built on embeddings answers "probably these files" and
cannot tell you why. Titan answers "these files, and here is the chain of base
facts and rules that produced each one", where every leaf is a file and a line
you can open.

It is nearly free because the engine already knows: _apply records the rule id
and the exact body tuples for the FIRST derivation of each tuple. First, not
all -- a tuple derivable five ways needs one witness to be explained, and
storing all five turns provenance from a constant-factor cost into a
combinatorial one.

Cost: about 30% more memory during derivation, zero afterwards. So it is a flag
(--why), off by default, and the engine is built with provenance=True only when
the CLI asks for it.
"""

from __future__ import annotations

from typing import Any

MAX_PROOF_DEPTH = 12


def _render_row(engine, pred: str, row: tuple) -> str:
    """Render a tuple, resolving ONLY the columns that hold symbol ids.

    The numeric column set comes from the rule declarations, not from guessing
    at the value. Guessing is what printed a depth of 1 as the module name
    interned at id 1.
    """
    numeric = engine.numeric_cols.get(pred, ())
    interner = engine.i
    parts = []
    for k, v in enumerate(row):
        if isinstance(v, float):
            parts.append(f"{v:.4g}")
        elif k in numeric or not isinstance(v, int):
            parts.append(str(v))
        elif 0 <= v < len(interner):
            s = interner.resolve(v)
            parts.append(s if len(s) <= 60 else s[:57] + "...")
        else:
            parts.append(str(v))
    return f"{pred}({', '.join(parts)})"


def proof_tree(engine, pred: str, row: tuple, depth: int = 0) -> dict[str, Any]:
    key = (pred, tuple(row))
    node: dict[str, Any] = {
        "fact": _render_row(engine, pred, key[1]),
        "pred": pred,
        "row": list(key[1]),
    }
    got = engine.prov.get(key)
    if got is None:
        node["kind"] = "base"
        return node
    rid, used = got
    rule = next((r for r in engine.program.rules if r.rid == rid), None)
    node["kind"] = "derived"
    node["rule"] = rule.src if rule is not None else f"rule#{rid}"
    node["rule_line"] = rule.lineno if rule is not None else None
    if depth >= MAX_PROOF_DEPTH:
        node["because"] = [{"fact": "... proof truncated", "kind": "elided"}]
        return node
    node["because"] = [proof_tree(engine, p, r, depth + 1) for p, r in used]
    return node


def render_text(node: dict[str, Any], indent: int = 0) -> list[str]:
    pad = "  " * indent
    mark = "*" if node.get("kind") == "base" else "+"
    lines = [f"{pad}{mark} {node['fact']}"]
    if node.get("kind") == "derived":
        lines.append(f"{pad}  via: {node['rule']}")
    for child in node.get("because", ()):
        lines.extend(render_text(child, indent + 1))
    return lines


def leaf_facts(node: dict[str, Any], out: list[str] | None = None) -> list[str]:
    """Flatten to just the base facts a claim rests on.

    This is what the narrator is allowed to see (spec section 12). It is not
    given the tree, because a tree invites it to paraphrase rules, and a
    paraphrased rule is an unverifiable claim.
    """
    out = [] if out is None else out
    if node.get("kind") == "base":
        out.append(node["fact"])
    for child in node.get("because", ()):
        leaf_facts(child, out)
    return out
