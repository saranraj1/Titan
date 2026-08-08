# Contributing to TITAN

Guidelines for contributing to TITAN.

---

## Core Freeze Policy

TITAN Core (`src/titan/**` and `rules/core.dl`) is frozen for TITAN 1.0.0.

Contributions are welcomed in:
- Ecosystem adapters (`integrations/`)
- Documentation (`docs/`)
- Tooling and tests

---

## Setup & Testing

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
$env:PYTHONPATH="src"
python -m pytest tests/
```

See [Development Setup](./docs/contributing/development.md) and [Testing Guidelines](./docs/contributing/testing.md).
