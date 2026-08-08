# Security Policy

TITAN is designed with a local-first, offline security model.

---

## Security Guarantees

- **Local Execution**: TITAN performs zero external network syscalls. All AST extraction, Datalog derivation, and query processing occur locally on your machine.
- **No Telemetry**: TITAN does not collect analytics or transmit source code to any remote server.
- **Subprocess Safety**: All adapter calls execute via explicit argument arrays with `shell=False`, preventing command injection vulnerabilities.

---

## Reporting Vulnerabilities

If you discover a security vulnerability in TITAN (such as a parser crash or security issue in adapter scripts), please report it responsibly:

1. Open a confidential security advisory on GitHub or contact the maintainers.
2. Provide steps to reproduce the issue along with sample code inputs.
3. Allow reasonable time for the maintainers to verify and issue a patch before public disclosure.
