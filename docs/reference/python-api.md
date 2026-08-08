# Python API Reference

Public Python facade provided by `Titan` in `titan.query.api`.

---

## Import Syntax

```python
from titan.query.api import Titan
```

---

## `Titan` Class Methods

- `Titan.index()`: Runs codebase scanning and fact extraction.
- `Titan.coverage()`: Returns coverage stats.
- `Titan.impact(target_path, include_proof=False)`: Queries impact radius and optional proof tree.
- `Titan.diff()`: Returns risk level and impacted files for active working-tree modifications.
- `Titan.validate()`: Returns recommended target test files.
- `Titan.explain(target_path)`: Returns architectural role, exported symbols, callers, and dependencies.

---

## Next Steps

- Read **[Agent Protocol Spec](./agent-protocol.md)**.
- Read **[Output Schema Reference](./output-schema.md)**.
