# Guide: Understanding Impact Radiuses (`titan impact`)

The `titan impact` command predicts what modules and symbols will break if a specific file is modified.

---

## Syntax

```powershell
titan impact <path> [--why] [--json]
```

---

## Basic Impact Query

Query impact for `src/titan/ledger/store.py`:

```powershell
titan impact src/titan/ledger/store.py
```

Output:

```text
[Impact Analysis: src/titan/ledger/store.py]
  Rank  Impacted File                  Risk Score  Evidence Channels
  1     src/titan/ledger/segments.py   0.7890      static, historical
  2     src/titan/ledger/manifest.py   0.6540      static
  3     src/titan/cli.py               0.5120      static, historical
```

Every row displays:
- **Rank**: Ordered by combined evidence risk score.
- **Impacted File**: Downstream file dependent on target file.
- **Risk Score**: Normalized score between 0.0000 and 1.0000.
- **Evidence Channels**: `static`, `historical`, or `static, historical`.

---

## Proof Derivation (`--why`)

To inspect the exact Datalog rule derivation that proved a specific impact row, append `--why`:

```powershell
titan impact src/titan/ledger/store.py --why
```

Output:

```text
+ risk(src/titan/cli.py, 0.5120)
  via: risk(F, G, R) :- cand(F, G), static_r(F, G, S), hist_r(F, G, H)...
  + cand(src/titan/ledger/store.py, src/titan/cli.py)
    via: cand(F, G) :- dependents(F, G).
    + dependents(src/titan/ledger/store.py, src/titan/cli.py)
      via: dependents(F, G) :- depends(G, F).
      + depends(src/titan/cli.py, src/titan/ledger/store.py)
        via: depends(F, G) :- imports_symbol(F, D, S, _, _), module(G, D).
        * imports_symbol(src/titan/cli.py, titan.ledger.store, StoreLock, StoreLock, 42)
        * module(src/titan/ledger/store.py, titan.ledger.store)
```

### How to Read the Proof Tree

- **`*` (Asterisk)**: Ground fact extracted directly from source code AST or Git logs.
- **`+` (Plus)**: Derived fact computed by evaluating Datalog rules in `rules/core.dl`.
- **`via:`**: The specific Datalog clause used to infer the derived fact.

---

## Machine-Readable JSON Output (`--json`)

```json
{
  "status": "success",
  "data": {
    "target": "src/titan/ledger/store.py",
    "total": 3,
    "results": [
      {
        "file": "src/titan/ledger/segments.py",
        "score": 0.789,
        "channels": ["static", "historical"]
      },
      {
        "file": "src/titan/ledger/manifest.py",
        "score": 0.654,
        "channels": ["static"]
      },
      {
        "file": "src/titan/cli.py",
        "score": 0.512,
        "channels": ["static", "historical"]
      }
    ]
  }
}
```

---

## Next Steps

- Learn about **[Targeted Validation Workflows](file:///c:/Production%20level%20projects/TITAN/docs/guides/validation-workflow.md)**.
- Read about **[Architectural Explanation](file:///c:/Production%20level%20projects/TITAN/docs/guides/explaining-architecture.md)**.
