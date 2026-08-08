# Risk Model Specification

TITAN calculates objective risk levels (`LOW`, `MEDIUM`, `HIGH`) for pull requests and working-tree modifications using evidence-based static and historical scoring.

---

## Evidence Channels

TITAN evaluates risk across two independent channels:

### 1. Static Channel
- **Source**: AST call graphs, module import trees, class inheritance, function calls.
- **Evidence Weight**: Static dependencies represent hard syntactic couplings in code.
- **Signal**: Edits to files with high incoming static imports carry higher static risk scores.

### 2. Historical Channel
- **Source**: Git commit history co-change pairs.
- **Evidence Weight**: Co-change pairs represent implicit temporal couplings (e.g. files frequently edited in the same commit).
- **Signal**: Edits to files with high co-change frequencies carry higher historical risk scores.

---

## Risk Level Thresholds

```text
Score Range         Risk Classification
0.000 - 0.350       LOW
0.351 - 0.700       MEDIUM
0.701 - 1.000       HIGH
```

- **`LOW`**: Localized changes with 0-2 impacted downstream files.
- **`MEDIUM`**: Standard modifications affecting 3-10 downstream modules.
- **`HIGH`**: Wide-impact modifications affecting >10 downstream modules, core configuration entrypoints, or files involved in cyclic import loops.

---

## First-Class Uncertainty (`unresolved`)

Static analysis cannot resolve dynamic runtime behavior (e.g. `getattr(obj, name)` or dynamic route registrations).

TITAN explicitly outputs dynamic patterns as `unresolved` in `titan coverage` reports.

Rather than making speculative guesses, TITAN flags `unresolved` items so developers and AI coding agents can inspect dynamic runtime code manually.

---

## Next Steps

- Explore **[Performance Benchmarks](file:///c:/Production%20level%20projects/TITAN/docs/reference/performance.md)**.
- Read **[Honest Limitations](file:///c:/Production%20level%20projects/TITAN/docs/reference/limitations.md)**.
