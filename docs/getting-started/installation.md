# Installation Guide

This document provides instructions for installing **TITAN 1.0.0** on **Windows 11**.

---

## Verified System Requirements

- **Operating System**: Windows 11 (64-bit) *(Verified Release Platform)*
- **Python Version**: Python 3.11.5 or newer (64-bit)
- **Version Control**: Git 2.30+
- **Memory**: Minimum 2 GB RAM (Peak memory budget: < 700 MB)
- **Disk Space**: ~150 MB for Python environment and distribution wheel

> [!NOTE]
> Linux and macOS platforms are explicitly **OUT OF SCOPE / UNVERIFIED** for TITAN 1.0.0.

---

## Method 1: Install via Wheel Package (Recommended)

The distribution wheel is built during release and stored in `dist/titan-1.0.0-py3-none-any.whl`.

### Step 1: Create a Python Virtual Environment

Open PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Step 2: Install TITAN Wheel

```powershell
pip install dist/titan-1.0.0-py3-none-any.whl
```

### Step 3: Verify CLI Availability

```powershell
titan --version
# Expected output: titan 1.0.0
```

---

## Method 2: Editable Development Install

If you are developing TITAN adapters or running local tests:

```powershell
# Clone or navigate to the TITAN directory
cd "c:\Production level projects\TITAN"

# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install TITAN in editable mode
pip install -e .
```

Verify that all 282 regression tests pass:

```powershell
python -m pytest tests/
```

---

## Environment Variables

TITAN supports optional environment configuration:

- `TITAN_HOME`: Specifies custom base directory for global cache. (Default: `%USERPROFILE%\.titan`)
- `PYTHONPATH`: Required if running `python -m titan.cli` directly from source checkout without editable installation.

---

## Verifying Installation Health (`titan doctor`)

To confirm that TITAN is correctly installed and ready to analyze codebases, run `titan doctor`:

```powershell
titan doctor
```

Output:

```text
TITAN Doctor Integrity Assessment
  Engine Version: 1.0.0
  Python Version: 3.11.5
  Git Executable: Found
  Store Status: Healthy
```

---

## Next Steps

- Proceed to the **[5-Minute Quickstart](file:///c:/Production%20level%20projects/TITAN/docs/getting-started/quickstart.md)** to index and analyze your first codebase.
- Learn about **[Core Concepts](file:///c:/Production%20level%20projects/TITAN/docs/getting-started/concepts.md)**.
