# Guide: Targeted Validation Workflows (`titan validate`)

The `titan validate` command analyzes modified code and recommends the exact test files required to validate the changes.

---

## Why Use Targeted Validation?

In large codebases, running the complete test suite for every minor edit is slow and inefficient. Running arbitrary test files risks missing affected downstream code.

`titan validate` solves this by computing a prioritized list of target test files based on:
1. **Direct Unit Tests**: Test files that directly test modified source files.
2. **Dependent Unit Tests**: Test files that test downstream modules affected by modified source files.
3. **Historical Co-Test Files**: Test files that historically fail or change alongside modified source files.

---

## Syntax

```powershell
titan validate [--json]
```

---

## Human-Readable Output Example

```text
[Recommended Validation Targets]
  Priority 1 [HIGH]:
    - tests/test_store.py
      Reason: Direct unit test for modified src/titan/ledger/store.py

  Priority 2 [MEDIUM]:
    - tests/test_titan.py
      Reason: Integration test importing dependent src/titan/cli.py

  Priority 3 [LOW]:
    - tests/test_v05_hardening.py
      Reason: Historical co-change target
```

---

## Machine-Readable JSON Output (`--json`)

```json
{
  "status": "success",
  "data": {
    "targets": [
      {
        "priority": "HIGH",
        "path": "tests/test_store.py",
        "reason": "Direct unit test for modified src/titan/ledger/store.py"
      },
      {
        "priority": "MEDIUM",
        "path": "tests/test_titan.py",
        "reason": "Integration test importing dependent src/titan/cli.py"
      },
      {
        "priority": "LOW",
        "path": "tests/test_v05_hardening.py",
        "reason": "Historical co-change target"
      }
    ]
  }
}
```

---

## Integration with Automated Test Runners

You can pipe target test paths directly into `pytest` or `jest`:

### PowerShell Example

```powershell
# Extract target paths from JSON and run pytest
$targets = (titan validate --json | ConvertFrom-Json).data.targets.path
pytest $targets
```

---

## Next Steps

- Learn about **[Explaining Code Architecture](file:///c:/Production%20level%20projects/TITAN/docs/guides/explaining-architecture.md)**.
- Explore **[Ecosystem Integrations](file:///c:/Production%20level%20projects/TITAN/docs/integrations/README.md)**.
