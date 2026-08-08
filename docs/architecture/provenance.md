# Provenance Architecture & Proof Trees

TITAN provides complete, verifiable proof trees for every derived query result (`src/titan/datalog/provenance.py`).

---

## Proof Derivation Mechanism

When Datalog rules are evaluated, the engine maintains an internal proof index (`ProofEngine`). Each derived fact retains pointers to:
1. The exact Datalog rule clause in `rules/core.dl` that inferred it.
2. The exact premises (ground facts or lower-stratum derived facts) that satisfied the rule head.

---

## Proof Tree Representation

When requested via `--why`, TITAN constructs a formatted proof tree:

```text
+ risk(src/api.py, 0.8250)
  via: risk(F, G, R) :- cand(F, G), static_r(F, G, S)...
  + cand(src/app.py, src/api.py)
    via: cand(F, G) :- dependents(F, G).
    + dependents(src/app.py, src/api.py)
      via: dependents(F, G) :- depends(G, F).
      + depends(src/api.py, src/app.py)
        via: depends(F, G) :- imports_symbol(F, D, S, _, _), module(G, D).
        * imports_symbol(src/api.py, app, main, main, 12)
        * module(src/app.py, app)
```

### Key Proof Elements

- **Root Fact**: High-level query answer (`risk(src/api.py, 0.8250)`).
- **Rule Clauses (`via:`)**: Exact Datalog clause used to derive the node.
- **Premises (`+`)**: Intermediate inferences.
- **Ground Base Facts (`*`)**: Raw extracted syntax facts with exact file line numbers.

---

## Next Steps

- Read **[Storage & Crash Recovery](file:///c:/Production%20level%20projects/TITAN/docs/architecture/storage.md)**.
- Explore **[Security Model](file:///c:/Production%20level%20projects/TITAN/docs/security/security-model.md)**.
