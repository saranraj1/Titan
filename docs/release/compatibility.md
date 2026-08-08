# Version Compatibility & Stability Policy

This document defines versioning, contract stability, and breaking change policies for TITAN 1.0.0.

---

## Semantic Versioning Guarantees

TITAN follows [Semantic Versioning (SemVer 2.0.0)](https://semver.org/).

Given a version number `MAJOR.MINOR.PATCH`:

1. **MAJOR (`1.x.x`)**: Incremented when incompatible API, CLI, or protocol contract changes are introduced.
2. **MINOR (`x.1.x`)**: Incremented when new query capabilities or ecosystem adapters are added in a backwards-compatible manner.
3. **PATCH (`x.x.1`)**: Incremented for backwards-compatible bug fixes, performance optimizations, or documentation updates.

---

## Public Contract Surface

The following surfaces constitute TITAN's frozen public contracts:

- **CLI Commands & Flags**: Command syntax and `--json` envelope schemas documented in [`docs/reference/cli.md`](file:///c:/Production%20level%20projects/TITAN/docs/reference/cli.md).
- **Public Python Facade**: The `Titan` class in `titan.query.api`.
- **Generic Agent Protocol**: `AgentAnalysisRequest` and `AgentAnalysisResponse` models in `titan.adapters.protocol`.
- **Exit Codes**: Exit codes `0`, `1`, `2`, `3`, `4`, `5`.

Internal implementations (`src/titan/datalog/engine.py`, `src/titan/ledger/store.py`, `rules/core.dl`) are internal components and subject to core freeze rules.

---

## Next Steps

- Read **[TITAN 1.0.0 Release Notes](file:///c:/Production%20level%20projects/TITAN/docs/release/1.0.0.md)**.
- Explore **[Documentation Index](file:///c:/Production%20level%20projects/TITAN/docs/README.md)**.
