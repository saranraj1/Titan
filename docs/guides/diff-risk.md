# Guide: Diff Risk Scoring (`titan diff`)

Interpreting `LOW`, `MEDIUM`, and `HIGH` change risk scores.

---

## Risk Score Classifications

- **`LOW`**: Localized edits with 0-2 impacted downstream files.
- **`MEDIUM`**: Standard refactorings affecting 3-10 downstream modules.
- **`HIGH`**: Wide-impact modifications affecting >10 downstream modules, core configuration entrypoints, or files involved in cyclic import loops.

---

## Next Steps

- Read **[Validation Targets Guide](./validation-targets.md)**.
- Read **[CI Workflows Guide](./ci-workflows.md)**.
