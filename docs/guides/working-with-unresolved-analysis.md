# Guide: Working with Unresolved Analysis

Handling dynamic reflection, string-templated route URLs, and static analysis boundaries.

---

## Why `unresolved` Exists

Static analysis cannot resolve dynamic runtime code (e.g. `getattr(obj, name)` or dynamic `require(...)`).

TITAN outputs dynamic references as `unresolved` in `titan coverage` reports.

---

## Decision Rules for Unresolved Analysis

1. **Do not assume the dependency does not exist.**
2. **Do not invent a speculative dependency.**
3. **Inspect dynamic source code manually.**
4. **Use runtime test execution for verification.**

---

## Next Steps

- Read **[CI Workflows Guide](./ci-workflows.md)**.
- Read **[Supported Languages Overview](../supported-languages/README.md)**.
