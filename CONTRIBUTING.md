# Contributing to TITAN

Thank you for your interest in contributing to TITAN!

---

## Core Freeze Policy

> [!IMPORTANT]
> **TITAN Core 1.0.0 is FROZEN.**
> 
> The core engine (`src/titan/**`) and Datalog rules (`rules/core.dl`) are frozen. Do NOT submit pull requests that modify TITAN Core APIs, Datalog rules, or universal fact schemas unless addressing an audited release-blocking defect.

Contributions are welcome in the following ecosystem areas:
- New ecosystem adapters and IDE extensions.
- Documentation improvements in `docs/`.
- CI/CD workflow integration templates.
- Performance testing and benchmark harnesses.

---

## Development Setup & Workflow

1. **Fork and clone the repository** on Windows 11.
2. **Create a virtual environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -e .
   ```
3. **Run the test suite** to ensure 282/282 tests pass:
   ```powershell
   $env:PYTHONPATH="src"
   python -m pytest tests/
   ```
4. **Submit a pull request** describing your ecosystem addition or documentation update.

---

## Documentation Guidelines

- Every new feature or adapter must include documentation in `docs/`.
- Ensure all relative markdown links are valid.
- Run `python scratch/audit_docs.py` before submitting your PR.
