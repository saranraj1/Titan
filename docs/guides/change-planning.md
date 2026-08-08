# Guide: Change Planning (`titan plan`)

The `titan plan` command generates a multi-phase, dependency-ordered execution plan for refactoring or multi-file changes.

---

## Why Use Change Planning?

When performing multi-file refactoring, ordering edits incorrectly causes broken intermediate builds, circular dependencies, and failing unit test suites.

`titan plan` analyzes dependency topologies and orders refactoring steps logically so dependencies are updated before dependents.

---

## Syntax

```powershell
titan plan <path> [--json]
```

---

## Human-Readable Output Example

```text
[Refactoring Execution Plan: src/titan/ledger/store.py]
  Total Phases: 3

  Phase 1: Leaf Dependencies (Update First)
    - src/titan/ledger/segments.py
    - src/titan/ledger/manifest.py

  Phase 2: Target File Modification
    - src/titan/ledger/store.py

  Phase 3: Dependent Modules (Update Last)
    - src/titan/cli.py
    - src/titan/query/api.py
```

---

## Machine-Readable JSON Output (`--json`)

```json
{
  "status": "success",
  "data": {
    "target": "src/titan/ledger/store.py",
    "total_phases": 3,
    "phases": [
      {
        "phase": 1,
        "name": "Leaf Dependencies",
        "files": ["src/titan/ledger/segments.py", "src/titan/ledger/manifest.py"]
      },
      {
        "phase": 2,
        "name": "Target File",
        "files": ["src/titan/ledger/store.py"]
      },
      {
        "phase": 3,
        "name": "Dependent Modules",
        "files": ["src/titan/cli.py", "src/titan/query/api.py"]
      }
    ]
  }
}
```

---

## Next Steps

- Learn about **[Dependency & Structural Analysis](file:///c:/Production%20level%20projects/TITAN/docs/guides/dependency-analysis.md)**.
- Read about **[Working with Large Repositories](file:///c:/Production%20level%20projects/TITAN/docs/guides/working-with-large-repositories.md)**.
