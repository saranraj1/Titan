# Security Model & Guarantees

TITAN is built with a zero-trust, local-first security architecture suitable for high-security enterprise environments and private IP codebases.

---

## Core Security Invariants

### 1. 100% Offline & Zero Telemetry
- TITAN performs **zero remote network syscalls**.
- Zero usage telemetry, zero analytics tracking, zero source code uploads.
- The codebase contains no remote analytics libraries or telemetry endpoints.

### 2. Subprocess Execution Safety
- All subprocess execution calls (such as Git CLI invocations) use explicit argument arrays with `shell=False`.
- Command injection vectors are completely eliminated by avoiding shell command string interpolation.

### 3. Loopback-Only Local Narration
- If local LLM explanation is enabled (`titan explain --model <model>`), the backend strictly enforces loopback-only endpoints (`http://127.0.0.1:<port>`).
- Any attempt to configure an external HTTP/HTTPS URL target is rejected, preventing accidental source leaks to remote cloud APIs.

### 4. Read-Only Query Operations
- All query operations (`impact`, `diff`, `validate`, `explain`, `graph`, `coverage`, `cycles`, `hotspots`, `dead`) operate strictly read-only.
- Query commands make zero writes to source files, Git metadata, or `.titan` index files.

---

## Next Steps

- Read **[Threat Model Specification](file:///c:/Production%20level%20projects/TITAN/docs/security/threat-model.md)**.
- Explore **[Read-Only Guarantees](file:///c:/Production%20level%20projects/TITAN/docs/security/read-only-guarantees.md)**.
