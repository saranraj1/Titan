# Guide: Impact Analysis (`titan impact`)

Predicting blast radiuses before modifying source code files.

---

## Syntax

```powershell
titan impact <path> [--why] [--json]
```

---

## Derivation Proof Trees (`--why`)

To inspect step-by-step rule derivations:

```powershell
titan impact src/app.py --why
```

Output:

```text
+ risk(src/api.py, 0.8250)
  via: risk(F, G, R) :- cand(F, G), static_r(F, G, S)...
  + cand(src/app.py, src/api.py)
    via: cand(F, G) :- dependents(F, G).
    * imports_symbol(src/api.py, app, main, main, 12)
```

---

## Next Steps

- Read **[Diff Risk Guide](./diff-risk.md)**.
- Read **[Validation Targets Guide](./validation-targets.md)**.
