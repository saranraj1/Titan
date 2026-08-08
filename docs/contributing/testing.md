# Testing Guidelines & Test Runner

Running the 282-test regression suite using pytest.

---

## Execution

```powershell
$env:PYTHONPATH="src"
python -m pytest tests/
```

Requires `282 / 282 PASS`.

---

## Next Steps

- Read **[Architecture Guidelines](./architecture-guidelines.md)**.
- Read **[Adding Language Support](./adding-language-support.md)**.
