# Authoritative Known Limitations

Explicit, verifiable scope boundaries and limitations for TITAN 1.0.0.

---

## Scope & Platform Limitations

- **Windows 11 Only**: Verified on Windows 11 + Python 3.11.5.
- **Linux & macOS**: Explicitly `OUT OF SCOPE / UNVERIFIED` for 1.0.0.

---

## Dynamic Code Boundaries

- **Dynamic Reflection**: Dynamic `getattr()` or dynamic `require()` calls are output as `unresolved`.

---

## Adapter Verification Status

- **Core & Python Wheel**: `VERIFIED`
- **Local CI Runner**: `VERIFIED`
- **Agent Protocol**: `VERIFIED`
- **Claude Code Skill**: `PACKAGE VERIFIED` (Runtime: `ENVIRONMENT UNVERIFIED`)
- **VS Code Extension**: `PACKAGE VERIFIED` (Runtime: `ENVIRONMENT UNVERIFIED`)
- **GitHub Actions**: `PACKAGE VERIFIED` (Runtime: `ENVIRONMENT UNVERIFIED`)
