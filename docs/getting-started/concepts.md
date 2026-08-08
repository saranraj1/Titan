# Core Concepts

Conceptual mental model behind TITAN.

---

## 1. Extractors Emit Syntax, Never Semantics

Extractors parse single files locally into base syntactic facts. All cross-file symbol resolution and transitive reasoning are handled downstream by Datalog rules.

---

## 2. Universal Fact Ledger

Facts are appended to an immutable frame store in `.titan/`:
- **Base Facts**: `file`, `defines_symbol`, `imports_symbol`, `calls_function`, `co_changed`.
- **Derived Facts**: `depends`, `transitive_depends`, `impact_candidate`, `cyclic_import`, `dead_code`.

---

## 3. Datalog Logic Reasoning

Rules in `rules/core.dl` evaluate facts using stratified fixed-point evaluation. Every query result can produce an exact step-by-step derivation proof tree (`titan impact <path> --why`).

---

## 4. Static vs Historical Evidence Channels

- **Static Channel**: AST call graphs, symbol imports, type references.
- **Historical Channel**: Co-change pairs extracted from Git commit logs.

---

## 5. Objective Risk Scoring (`LOW`, `MEDIUM`, `HIGH`)

Calculated during `titan diff` based on impacted file count, static/historical evidence weights, and cyclic import presences.

---

## 6. First-Class Uncertainty (`unresolved`)

Dynamic reflection (e.g. `getattr(obj, name)`) is explicitly output as `unresolved` rather than guessing false edges.

---

## Next Steps

- Explore **[User Guides](../guides/analyzing-changes.md)**.
- Read **[CLI Technical Reference](../reference/cli.md)**.
