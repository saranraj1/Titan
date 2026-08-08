# Guide: Debugging Architectural Queries & Proof Trees

How to use Datalog proof trees (`titan why`), derivation traces, and deterministic logs to debug unexpected analysis results.

---

## Purpose

When TITAN reports a file as dead code, identifies an architectural cycle, or scores a pull request as high risk, you can inspect the exact logical derivation steps that produced that conclusion.

---

## When to Use This

- You want to know **why** a function or class was flagged as dead code.
- You want to understand **which chain of imports** formed a circular dependency loop.
- You want to verify **why** a specific downstream file is in the blast radius of a change.

---

## Inspecting Derivation Proof Trees (`titan why`)

TITAN's Datalog engine records the exact rule firings for every derived fact.

### 1. Debugging Dead Code Candidates

To inspect why a symbol is marked dead:

```powershell
titan why dead
```

Output:
```text
Fact: dead("src/math_utils.py", "unused_helper")
Derivation Tree:
  Rule: dead(F, N) :- defines(F, N, K, _, _), K != "const", K != "class", !reachable(F, N).
    ├─ defines("src/math_utils.py", "unused_helper", "function", 12, 18) [BASE FACT]
    └─ !reachable("src/math_utils.py", "unused_helper")
         ├─ NO entrypoint("src/math_utils.py", "unused_helper", _)
         └─ NO calls(_, _, "src/math_utils.py", "unused_helper")
```

### 2. Debugging Blast Radius Attribution (`titan impact --why`)

To inspect why a file is marked as affected by a change:

```powershell
titan impact src/titan/config.py --why
```

Output:
```text
Affected Dependents (2 found):

1. src/titan/cli.py (Risk: 0.4300)
   Evidence Channel: static
   Derivation:
     depends("src/titan/cli.py", "src/titan/config.py") via imports_symbol
     dist("src/titan/cli.py", "src/titan/config.py", 1) -> static_r = 1.0 / (1.0 + 1) = 0.5000

2. tests/test_titan.py (Risk: 0.4174)
   Evidence Channel: static
   Derivation:
     depends("tests/test_titan.py", "src/titan/config.py") via imports
```

---

## Troubleshooting Common Analysis Discrepancies

| Discrepancy | Probable Cause | Diagnostic Command | Solution |
| :--- | :--- | :--- | :--- |
| **Dead code false positive** | Symbol is dynamically invoked via `getattr()` or reflection. | `titan why dead` | Mark the symbol in `__all__` or as a test/entrypoint. |
| **Missing import edge** | Relative import with ambiguous path alias. | `titan coverage` | Check `unresolved_reasons` table in coverage report. |
| **Cycle not detected** | Dynamic runtime import inside a function body. | `titan cycles` | Check if import occurs at module top-level vs runtime scope. |
