# Contributing to TITAN

Welcome to the TITAN contributor community! This document provides guidelines for contributing to TITAN.

---

## Contributor Handbook

Please consult the relevant guides in [`docs/contributing/`](./docs/contributing/):

- **[Development Setup](./docs/contributing/development.md)**: Virtual environment setup, editable install, build workflows.
- **[Testing Guidelines](./docs/contributing/testing.md)**: Running pytest, test organization, and the *"Which test to run when changing X"* lookup matrix.
- **[Architecture Guidelines](./docs/contributing/architecture-guidelines.md)**: Core freeze policy, import boundaries, layering invariants.
- **[Adding Language Support](./docs/contributing/adding-language-support.md)**: Step-by-step implementation guide for new language AST extractors.

---

## Core Freeze Policy (1.0.0)

TITAN Core (`src/titan/**` and `rules/core.dl`) is frozen for 1.0.0. Contributions are focused on:
- Ecosystem adapters (`integrations/vscode/`, `integrations/ci/`)
- Agent protocol extensions (`src/titan/adapters/protocol.py`)
- Documentation (`docs/`, `USAGE.md`)
- Test suites and benchmarks (`tests/`, `bench/`)

---

## Quick Contribution Workflow

1. Fork and clone the repository.
2. Setup environment: `python -m venv .venv && .\.venv\Scripts\Activate.ps1 && pip install -e .[dev]`
3. Make your changes in an adapter, test, or documentation file.
4. Run full test suite: `pytest -q` (**290 passed**).
5. Submit a descriptive Pull Request.
