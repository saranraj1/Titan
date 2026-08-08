# Threat Model Specification

This document details TITAN's threat model, attack surface analysis, and security controls.

---

## Attack Surface Analysis

### 1. Target Source Code Files
- **Threat**: Malformed or hostile source files designed to cause parser crashes, infinite loops, or resource exhaustion.
- **Control**: TITAN uses static AST parsing (`ast` stdlib in Python) without executing target code. Parsers operate with bounded recursion depth and deterministic resource limits.

### 2. Git Repository Logs
- **Threat**: Crafted Git log commit messages containing shell escape sequences or injection payloads.
- **Control**: Git extraction uses argument arrays (`["git", "log", ...]`) with `shell=False`. Commit outputs are parsed strictly as string tokens.

### 3. Storage Corruption
- **Threat**: System crash or process interruption corrupting index files.
- **Control**: Append-only frame ledger with SHA256 frame checksum verification (`titan doctor`).

---

## Out-of-Scope Threat Assumptions

- **Untrusted Local User Environment**: TITAN assumes the local machine user executing TITAN has read access to the target repository files.
- **Dynamic Code Injection**: TITAN analyzes static code syntax; it does not protect against vulnerabilities present inside the user's application code itself.

---

## Next Steps

- Read **[Read-Only Guarantees](file:///c:/Production%20level%20projects/TITAN/docs/security/read-only-guarantees.md)**.
- Explore **[System Architecture Overview](file:///c:/Production%20level%20projects/TITAN/docs/architecture/overview.md)**.
