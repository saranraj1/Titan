# Python Support Specification

Static AST extraction details for Python files (`src/titan/extract/pyextract.py`).

---

## Supported Constructs

- Function and class definitions (`defines_symbol`)
- Module import statements (`import x`, `from x import y`)
- Function/method callsites (`calls_function`)
- Type annotations and class inheritance

---

## Limitations

- Dynamic reflection (e.g. `getattr(obj, var)`) is output as `unresolved`.
