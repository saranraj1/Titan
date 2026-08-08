# Guide: Change Simulation (`titan simulate`)

The `titan simulate` command previews the downstream impact radius of hypothetical code changes before writing edits to disk.

---

## Why Use Change Simulation?

When planning refactoring or architectural modifications, developers often want to know:
- *"What happens if I rename or modify `src/auth/session.py`?"*
- *"How many files will be impacted if I update signature `UserStore.get_user()`?"*

`titan simulate` allows you to model hypothetical additions, deletions, or edits virtually.

---

## Syntax

```powershell
titan simulate <path> [--json]
```

---

## Human-Readable Output Example

```text
[Change Simulation: src/titan/ledger/store.py]
  Hypothetical Action: MODIFY
  Simulated Direct Impact: 3 files
  Simulated Transitive Impact: 7 files
  Simulated Risk Score: 0.6850 (MEDIUM)

  Downstream Affected Components:
    - src/titan/cli.py (Direct dependent)
    - src/titan/query/api.py (Direct dependent)
    - src/titan/adapters/protocol.py (Transitive dependent)
```

---

## Machine-Readable JSON Output (`--json`)

```json
{
  "status": "success",
  "data": {
    "target": "src/titan/ledger/store.py",
    "simulated_risk": "MEDIUM",
    "direct_impact_count": 3,
    "transitive_impact_count": 7,
    "affected_files": [
      "src/titan/cli.py",
      "src/titan/query/api.py",
      "src/titan/adapters/protocol.py"
    ]
  }
}
```

---

## Next Steps

- Read about **[Change Planning](file:///c:/Production%20level%20projects/TITAN/docs/guides/change-planning.md)**.
- Learn about **[Dependency & Structural Analysis](file:///c:/Production%20level%20projects/TITAN/docs/guides/dependency-analysis.md)**.
