# Guide: Analyzing Code Changes

Evaluating active pull requests and working-tree edits using TITAN.

---

## Workflow Overview

```text
1. Make Code Modification
            ↓
2. Evaluate Risk (`titan diff`)
            ↓
3. Identify Validation Test Targets (`titan validate`)
            ↓
4. Run Test Suite (`pytest` / `jest`)
```

---

## Running Diff Analysis

```powershell
titan diff [--json]
```

Output:

```text
[TITAN Change Diff & Risk Analysis]
  Risk Level: MEDIUM
  Changed Files (1):
    - src/auth/session.py
  Impacted Dependents (2):
    - src/auth/middleware.py
    - src/api/routes.py
```

---

## Next Steps

- Read **[Impact Analysis Guide](./impact-analysis.md)**.
- Read **[Diff Risk Guide](./diff-risk.md)**.
- Read **[Validation Targets Guide](./validation-targets.md)**.
