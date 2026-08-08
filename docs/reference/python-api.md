# Python API Reference

TITAN provides a public Python API facade via the `Titan` class in `titan.query.api`.

---

## Import Syntax

```python
from titan.query.api import Titan
```

---

## `Titan` Class Facade

### Constructor

```python
titan = Titan(repo_path: str | Path = ".")
```

Initializes TITAN facade bound to target repository directory.

---

## Core Methods

### `Titan.index()`
Executes full repository scanning and fact extraction into `.titan/`.

```python
result = titan.index()
# Returns: dict containing scanned_files, indexed_facts, status
```

### `Titan.coverage()`
Queries symbol extraction and import resolution statistics.

```python
cov = titan.coverage()
# Returns: dict containing total_files, import_resolution_rate, unresolved
```

### `Titan.impact(target_path: str, include_proof: bool = False)`
Queries impact radius for target path.

```python
imp = titan.impact("src/app.py", include_proof=True)
# Returns: dict containing target, results, proof_tree
```

### `Titan.diff()`
Calculates risk level (`LOW`, `MEDIUM`, `HIGH`) and impact for active Git changes.

```python
diff_res = titan.diff()
# Returns: dict containing risk, changed_files, impacted_files, channels
```

### `Titan.validate()`
Calculates prioritized validation target test files.

```python
val_res = titan.validate()
# Returns: dict containing targets (list of dicts with priority, path, reason)
```

### `Titan.explain(target_path: str)`
Queries structural explanation for a file or symbol.

```python
exp = titan.explain("src/app.py")
# Returns: dict containing role, exports, callers, dependencies
```

---

## Example Usage Script

```python
from titan.query.api import Titan

# Initialize TITAN for current repo
titan = Titan(".")

# Index repo
titan.index()

# Evaluate diff risk
diff_info = titan.diff()
print(f"Risk Level: {diff_info['risk']}")

# Obtain validation test files
val_info = titan.validate()
for target in val_info['targets']:
    print(f"[{target['priority']}] {target['path']} - {target['reason']}")
```

---

## Next Steps

- Read **[Exit Codes Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/exit-codes.md)**.
- Explore **[Risk Model Specification](file:///c:/Production%20level%20projects/TITAN/docs/reference/risk-model.md)**.
