# Honest Limitations

TITAN is designed around explicit, verifiable static analysis principles. To build developer trust, this document explicitly lists what TITAN does **not** do.

---

## 1. Scope & Verified Release Environment

- **Windows 11 Only**: TITAN 1.0.0 is verified on **Windows 11 + Python 3.11.5**.
- **Linux & macOS**: Linux and macOS environments are explicitly **OUT OF SCOPE / UNVERIFIED** for the 1.0.0 release.

---

## 2. Static Analysis Boundaries

- **Dynamic Reflection**: Code relying on dynamic string reflection (e.g. `getattr(obj, variable_name)()`) is classified as `unresolved` rather than guessing false call-graph edges.
- **Dynamic String URLs**: Web route frameworks generating paths via runtime string concatenation cannot be resolved statically and appear in `unresolved` statistics.
- **Eval & Exec**: Dynamic code execution (`eval()`, `exec()`) is completely invisible to static extraction.

---

## 3. Analysis-Only Scope

- **No Test Execution**: TITAN calculates impact radiuses and recommends target test files (`titan validate`), but does not automatically execute test suites or modify test configurations.
- **No Automatic Code Rewriting**: TITAN does not automatically modify source code. Code changes must be made by developers or AI coding agents.

---

## 4. Single-Writer Storage Invariant

- **Single Writer**: The `.titan` append-only store supports multiple simultaneous read queries, but requires single-writer access during `titan index`. Simultaneous indexing runs in the same workspace are unsupported.

---

## Next Steps

- Read **[System Architecture Overview](file:///c:/Production%20level%20projects/TITAN/docs/architecture/overview.md)**.
- Explore **[Security Model](file:///c:/Production%20level%20projects/TITAN/docs/security/security-model.md)**.
