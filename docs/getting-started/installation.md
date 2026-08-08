# Installation Guide

Instructions for installing **TITAN 1.0.0** on **Windows 11**.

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

## Installation Methods

### Method 1: Install via Wheel Package (Recommended)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install dist/titan-1.0.0-py3-none-any.whl
```

### Method 2: Editable Development Install

```powershell
cd C:\path\to\TITAN
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

Verify installation:

```powershell
titan --version
```

---

## Health Check (`titan doctor`)

Verify store integrity:

```powershell
titan doctor
```

---

## Next Steps

- Proceed to **[5-Minute Quickstart](./quickstart.md)**.
- Read **[Core Concepts](./concepts.md)**.
