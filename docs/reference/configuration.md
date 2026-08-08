# Configuration & Environment Reference

TITAN requires zero mandatory configuration files to run out of the box. Default behavior is controlled via environment variables and project-level `.gitignore` files.

---

## Environment Variables

| Variable Name | Purpose | Default Value | Example |
| :--- | :--- | :--- | :--- |
| `TITAN_HOME` | Custom directory for global cache & temporary storage | `%USERPROFILE%\.titan` | `C:\cache\titan` |
| `PYTHONPATH` | Path to `src/` directory if running TITAN from source checkout | None | `c:\Production level projects\TITAN\src` |

---

## Index Storage Location

By default, TITAN stores facts in a local `.titan` directory inside your target repository root:

```text
C:\path\to\your\project\.titan\
├── manifest.json
└── segments\
    ├── frame_0001.bin
    └── frame_0002.bin
```

---

## Ignoring Directories

TITAN automatically respects repository `.gitignore` files.

To prevent TITAN from parsing temporary build folders or vendor scripts, ensure they are listed in `.gitignore`:

```gitignore
.venv/
node_modules/
dist/
build/
.titan/
```

---

## Next Steps

- Explore **[Exit Codes Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/exit-codes.md)**.
- Read **[Risk Model Specification](file:///c:/Production%20level%20projects/TITAN/docs/reference/risk-model.md)**.
