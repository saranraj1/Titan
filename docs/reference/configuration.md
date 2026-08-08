# Configuration Reference

Configuration options, environment variables, and `.gitignore` handling.

---

## Environment Variables

- `TITAN_HOME`: Base directory for global cache. Default: `%USERPROFILE%\.titan`.
- `PYTHONPATH`: Required if running `python -m titan.cli` directly from source checkout.

---

## `.gitignore` Integration

TITAN automatically respects repository `.gitignore` rules during file walking.

Recommended `.gitignore` entries:

```gitignore
.venv/
node_modules/
dist/
build/
.titan/
```

---

## Next Steps

- Read **[Python API Reference](./python-api.md)**.
- Read **[Output Schema Reference](./output-schema.md)**.
