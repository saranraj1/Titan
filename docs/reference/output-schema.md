# Output Schema Reference

Standard machine-readable JSON envelope formats emitted when calling TITAN CLI commands with `--json`.

---

## Universal Envelope

All `--json` outputs follow a unified structure:

```json
{
  "status": "success",
  "version": "1.0.0",
  "data": { ... }
}
```

---

## Operation Schemas

### 1. `titan coverage --json`

```json
{
  "status": "success",
  "data": {
    "total_files": 42,
    "import_resolution_rate": 1.0,
    "unresolved": []
  }
}
```

### 2. `titan diff --json`

```json
{
  "status": "success",
  "data": {
    "risk": "MEDIUM",
    "changed_files": ["src/app.py"],
    "impacted_files": ["src/api.py", "tests/test_api.py"],
    "channels": {
      "src/api.py": ["static", "historical"]
    }
  }
}
```

### 3. `titan validate --json`

```json
{
  "status": "success",
  "data": {
    "targets": [
      {
        "priority": "HIGH",
        "path": "tests/test_api.py",
        "reason": "Direct dependent of modified src/app.py"
      }
    ]
  }
}
```

---

## Next Steps

- Read **[Exit Codes Reference](./exit-codes.md)**.
