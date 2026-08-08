# Core Concepts

TITAN is built on a small set of powerful computer science abstractions. This document explains the core mental model behind TITAN.

---

## The TITAN Architecture Pipeline

```text
Repository Files & Git History
             ↓
    Extractors (AST + Git)
             ↓
    Universal Base Facts
             ↓
  Datalog Rules (rules/core.dl)
             ↓
   Derived Facts & Graph
             ↓
    High-Level Queries
```

---

## 1. Extractors Emit Syntax, Never Semantics

Extractors inspect source files in isolation.
- The Python extractor parses single `.py` files into syntactic base facts (`file_defines_symbol`, `file_imports_module`, `file_calls_function`).
- An extractor **never looks at another file** to resolve symbols.
- This design keeps extraction extremely fast, embarrassingly parallel, and incremental.

All cross-file resolution (e.g. mapping an import statement in `a.py` to a symbol definition in `b.py`) is handled downstream by Datalog rules.

---

## 2. Universal Fact Ledger

Facts are written into an append-only store in `.titan/`.

There are two primary categories of facts:

### Base Facts (Extracted)
- `file(path)`
- `defines_symbol(file, symbol, kind)`
- `imports_symbol(file, module, symbol, alias, line)`
- `calls_function(file, function_name, line)`
- `co_changed(file1, file2, commit_count)`

### Derived Facts (Inferred via Datalog)
- `depends(file1, file2)`: `file1` statically depends on `file2`.
- `transitive_depends(file1, file2)`: Multi-hop dependency path.
- `impact_candidate(file1, file2)`: `file2` is in the impact radius of `file1`.
- `cyclic_import(module1, module2)`: Circular dependency loop.
- `dead_code(symbol, file)`: Defined symbol with zero callers across repository.

---

## 3. Datalog Engine (`rules/core.dl`)

All analysis logic is written declaratively in Datalog (~200 lines in `rules/core.dl`).

Datalog features:
- **Declarative**: Rules specify *what* relationships exist, not *how* to traverse graphs.
- **Stratified Fixed-Point Evaluation**: Evaluates rules in topological strata until no new facts can be derived.
- **Guaranteed Termination**: Monotonic evaluation over finite domain guarantees calculation completes without infinite loops.
- **Complete Provenance**: Every derived fact preserves the exact derivation tree (`--why`) showing which base facts and rules produced it.

---

## 4. Static vs Historical Evidence Channels

TITAN separates evidence into two distinct channels:

1. **Static Channel**: AST-derived call graphs, symbol imports, type references. Answers: *"What does the code explicitly declare?"*
2. **Historical Channel**: Co-change pairs extracted from Git commit logs. Answers: *"What files are historically committed together?"*

TITAN combines both channels to compute risk rankings. It surfaces implicit temporal dependencies (e.g. schema changes paired with documentation updates) that AST parsers cannot detect.

---

## 5. Objective Risk Scoring (`LOW`, `MEDIUM`, `HIGH`)

When evaluating working-tree modifications (`titan diff`), TITAN calculates an objective risk score based on:
- Number of modified files.
- Number of impacted dependent files across static and historical channels.
- Presence of cyclic dependencies or dead code in touched modules.
- Import resolution completeness.

Risk Levels:
- **`LOW`**: Localized changes with minimal impact radius and high test coverage.
- **`MEDIUM`**: Moderately wide impact radius affecting multi-module dependencies.
- **`HIGH`**: Wide impact affecting core architectural entrypoints or cyclic import loops.

---

## 6. First-Class Uncertainty (`unresolved`)

Static analysis cannot resolve dynamic runtime behavior (e.g. `getattr(obj, name)` or string-templated URL routes).

Rather than guessing false edges or pretending complete knowledge, TITAN explicitly flags dynamic patterns as `unresolved`. This allows developers and AI agents to calibrate their trust accurately.

---

## 7. Read-Only Query Invariant

All TITAN query operations (`impact`, `diff`, `validate`, `explain`, `graph`, `cycles`, `hotspots`, `dead`, `coverage`) are **strictly read-only**.

Query commands perform **zero modifications** to source code files, Git metadata, or `.titan` index files.

The only command that updates index state is `titan index`.

---

## Next Steps

- Explore the **[CLI Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/cli.md)**.
- Read **[Analyzing Code Changes](file:///c:/Production%20level%20projects/TITAN/docs/guides/analyzing-changes.md)**.
