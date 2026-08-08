# Guide: Validation Targets (`titan validate`)

Selecting target test files recommended to validate active working-tree modifications.

---

## Syntax

```powershell
titan validate [--json]
```

---

## Validation Target Priorities

- **`MUST_CHECK` / Priority 1 (HIGH)**: Direct unit tests for modified files.
- **`SHOULD_CHECK` / Priority 2 (MEDIUM)**: Tests importing downstream dependent modules.
- **`REGRESSION_CHECK` / Priority 3 (LOW)**: Historical co-change test targets.

---

## Running Recommended Tests

```powershell
$targets = (titan validate --json | ConvertFrom-Json).data.targets.path
pytest $targets
```

---

## Next Steps

- Read **[Architecture Exploration Guide](./architecture-exploration.md)**.
- Read **[Working with Unresolved Analysis](./working-with-unresolved-analysis.md)**.
