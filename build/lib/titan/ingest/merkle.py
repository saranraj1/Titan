"""Merkle root over the walked file set. Spec section 8, ADR-004.

One 16-byte number that identifies an entire repository state. It is what
makes `titan index` able to answer "nothing changed, stop" in the time it
takes to hash the tree, and it is what a fact batch records so a stale batch
can be told apart from a current one.

Why a tree and not a flat hash of the sorted (path, hash) list: a flat hash
answers only "did anything change". A tree answers "which subtree changed",
which is the query the incremental path actually needs, and it costs the same
to build. We do not exploit subtree pruning yet -- v0.1 diffs the entry list
directly -- but building the flat version now would mean rewriting it later,
and the tree is 30 lines.
"""

from __future__ import annotations

from ..hashing import hash_dir


def build_root(files: list[tuple[str, bytes]]) -> tuple[bytes, dict[str, bytes]]:
    """files: (relpath, content_hash). Returns (root, per-directory hashes)."""
    tree: dict[str, dict[str, object]] = {"": {}}

    def node(path: str) -> dict[str, object]:
        got = tree.get(path)
        if got is None:
            got = {}
            tree[path] = got
            parent, _, name = path.rpartition("/")
            node(parent)[name] = path
        return got

    for relpath, h in files:
        parent, _, name = relpath.rpartition("/")
        node(parent)[name] = h

    dir_hashes: dict[str, bytes] = {}

    def resolve(path: str) -> bytes:
        children = tree[path]
        entries = []
        for name in sorted(children):
            child = children[name]
            if isinstance(child, bytes):
                entries.append((name, "f", child))
            else:
                entries.append((name, "d", resolve(str(child))))
        h = hash_dir(entries)
        dir_hashes[path] = h
        return h

    return resolve(""), dir_hashes
