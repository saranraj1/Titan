# Guide: Dependency & Structural Analysis

TITAN provides dedicated query commands for analyzing repository structure, identifying code complexity hotspots, detecting cyclic import loops, and discovering dead code.

---

## 1. Detecting Cyclic Dependencies (`titan cycles`)

Circular import loops cause subtle import-time crashes and tight architectural coupling.

### Usage

```powershell
titan cycles [--json]
```

### Output Example

```text
[Cyclic Import Dependencies]
  Cycle 1:
    - src/auth/session.py -> imports -> src/auth/middleware.py
    - src/auth/middleware.py -> imports -> src/auth/session.py
```

If no circular dependencies exist, `titan cycles` returns exit code `0` with `No cyclic dependencies found.`

---

## 2. Identifying Hotspots (`titan hotspots`)

Hotspots are files characterized by high static structural complexity paired with frequent Git commit activity. Modifying hotspots presents high regression risk.

### Usage

```powershell
titan hotspots [--json]
```

### Output Example

```text
[Codebase Hotspots (Ranked by Risk)]
  Rank  File                     Complexity Score  Commit Count  Risk
  1     src/titan/cli.py         0.8920            45            HIGH
  2     src/titan/query/api.py   0.7640            32            HIGH
  3     src/titan/datalog/engine.py 0.6810         28            MEDIUM
```

---

## 3. Finding Dead Code (`titan dead`)

The `titan dead` command queries defined symbols (functions, classes) that have zero incoming static calls or references across the entire repository.

### Usage

```powershell
titan dead [--json]
```

### Output Example

```text
[Unreferenced / Dead Code Candidates]
  - src/util/helpers.py: unused_formatter (Line 45)
  - src/legacy/old_parser.py: OldASTVisitor (Line 12)
```

> [!NOTE]
> Entry points (such as `main()`, CLI handlers, or web route handlers) are automatically excluded from dead code reports if annotated or referenced in module exports.

---

## Next Steps

- Read **[Working with Large Repositories Guide](file:///c:/Production%20level%20projects/TITAN/docs/guides/working-with-large-repositories.md)**.
- Explore the **[CLI Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/cli.md)**.
