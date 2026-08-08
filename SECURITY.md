# Security Policy

Local-first, offline security architecture.

---

## Security Invariants

- **100% Offline**: Zero remote telemetry or source code uploads.
- **Subprocess Safety**: All CLI execution calls use explicit argument arrays with `shell=False`.
- **Read-Only Invariant**: All query operations operate read-only with zero file or store mutations.

See [Security Model](./docs/security/security-model.md) and [Privacy Invariants](./docs/security/privacy.md).
