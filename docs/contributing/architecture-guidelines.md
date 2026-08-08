# Architecture Guidelines & Engineering Rules

Architectural boundaries, dependency constraints, security invariants, and the Core Freeze policy for TITAN contributors.

---

## 1. Core Freeze Policy (TITAN 1.0.0)

TITAN 1.0.0 Core is **frozen**. 

The following directories and canonical files must not be modified unless addressing an audited, release-blocking defect:

```text
src/titan/codec.py
src/titan/compress.py
src/titan/hashing.py
src/titan/intern.py
src/titan/datalog/**
src/titan/ledger/**
rules/core.dl
```

### Allowed Areas for Contribution:
- **Ecosystem Adapters**: `src/titan/adapters/**`, `integrations/**`
- **Agent Protocols**: `src/titan/adapters/protocol.py`
- **Documentation**: `docs/**`, `README.md`, `USAGE.md`
- **Tooling & Test Suites**: `tests/**`, `scratch/**`

---

## 2. Layering & Import Boundaries

TITAN enforces strict architectural layering. Upward dependencies across layers are prohibited and actively verified by automated tests (`tests/test_titan.py::TestLayering`):

```text
┌────────────────────────────────────────────────────────┐
│                   CLI / User Interface                 │  (src/titan/cli.py)
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┐
│                    Query / Narration                   │  (src/titan/query/, src/titan/narrate/)
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┐
│                    Datalog Engine                      │  (src/titan/datalog/, rules/core.dl)
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┐
│                  Ledger / Storage Layer                │  (src/titan/ledger/)
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┐
│                  Syntactic Extractors                  │  (src/titan/extract/)
└────────────────────────────────────────────────────────┘
```

### Invariant Rules:
1. **Core Does Not Import Extractors**: `src/titan/ledger/` and `src/titan/datalog/` must never import from `src/titan/extract/`.
2. **Analysis Path Never Imports the Narrator**: Core static analysis (`impact`, `diff`, `validate`, `graph`, `hotspots`) must never import or invoke `src/titan/narrate/`.
3. **Strict Network Isolation**: Only `src/titan/narrate/backend.py` is permitted to perform network I/O, and it is strictly constrained to loopback hosts (`127.0.0.1`, `localhost`).
4. **Zero Runtime Dependencies**: The core package relies exclusively on Python standard library modules (`ast`, `hashlib`, `json`, `pathlib`, `urllib.request`). Optional accelerators (`blake3`, `zstandard`) are loaded conditionally behind internal seams.

---

## 3. Read-Only & Deterministic Query Guarantees

All query commands (`impact`, `explain`, `plan`, `simulate`, `diff`, `validate`, `hotspots`, `dead`, `cycles`, `graph`) must be strictly read-only:
- They must not mutate the filesystem, touch `.titan/` ledger segments, or alter source code.
- Given the same fact store and query arguments, results must be 100% deterministic and reproducible.

---

## 4. Single Source-of-Truth Rules Synchronization

The canonical Datalog rules file lives at `rules/core.dl`. A synchronized package copy lives at `src/titan/rules/core.dl` for wheel distributions.

Any update to `rules/core.dl` must be copied identically to `src/titan/rules/core.dl` and verified by:

```powershell
pytest tests/test_packaging_integrity.py -v
```
