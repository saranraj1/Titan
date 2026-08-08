# Dependency Graph Construction

TITAN constructs a unified multi-channel dependency graph combining static AST edges and historical Git co-change edges.

---

## Edge Weight Calculation

Each directed edge `(file1 -> file2)` in the TITAN graph is assigned a normalized weight `W` based on combined evidence:

```text
W = (w_static * S) + (w_hist * H)
```

Where:
- `S`: Static dependency weight (`1.0` for direct imports, `0.5` for transitive imports).
- `H`: Normalized co-change frequency score from Git log commits.
- `w_static = 0.6`, `w_hist = 0.4` (Configurable defaults in `config.py`).

---

## Dual Channel Merging

```text
Static AST Call Graph Edges      Git Commit Log Co-Change Edges
         (file1 -> file2)                 (file1 <-> file2)
                 │                                │
                 └────────────────┬───────────────┘
                                  │
                       Unified Weighted Graph
                                  │
                       Ranked Impact Radius
```

Surfacing both channels allows TITAN to detect structural code dependencies alongside implicit temporal couplings (such as documentation or configuration files that change in lockstep with source modules).

---

## Next Steps

- Read **[Provenance Architecture](file:///c:/Production%20level%20projects/TITAN/docs/architecture/provenance.md)**.
- Explore **[Storage & Crash Recovery](file:///c:/Production%20level%20projects/TITAN/docs/architecture/storage.md)**.
