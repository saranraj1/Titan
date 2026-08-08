# System Architecture Overview

TITAN is built as a layered, change-aware code intelligence pipeline.

---

## Architectural Layers

```text
┌─────────────────────────────────────────────────────────┐
│                 Ecosystem Integrations                  │
│   (Claude Skill, VS Code Extension, CI Runner, Protocol)│
└────────────────────────────┬────────────────────────────┘
                             │ Public CLI / JSON API
┌────────────────────────────▼────────────────────────────┐
│                    Query API Layer                      │
│   (impact, diff, validate, explain, graph, coverage)    │
└────────────────────────────┬────────────────────────────┘
                             │ Predicate Queries
┌────────────────────────────▼────────────────────────────┐
│                 Datalog Engine & Rules                  │
│       (rules/core.dl - Stratified Fixed-Point)          │
└────────────────────────────┬────────────────────────────┘
                             │ Relational Fact Tuples
┌────────────────────────────▼────────────────────────────┐
│                 Append-Only Fact Ledger                 │
│         (.titan/ - Merkle Frame Storage)                │
└────────────────────────────┬────────────────────────────┘
                             │ Local Parse & Git Logs
┌────────────────────────────▼────────────────────────────┐
│                  Language Extractors                    │
│        (Python AST, JS, TS, TSX, Git Co-Change)         │
└─────────────────────────────────────────────────────────┘
```

---

## Data Flow Pipeline

1. **Extraction**: Source files are parsed into local ASTs by language extractors (`src/titan/extract/`). Extractors output raw syntactic base facts without inspecting other files.
2. **Ledger Ingestion**: Base facts are written to `.titan/` as immutable frame segments (`src/titan/ledger/`).
3. **Datalog Reasoning**: The fixed-point engine (`src/titan/datalog/engine.py`) loads facts and rules from `rules/core.dl`, deriving high-level structural relations (dependencies, cycles, impact radiuses, dead code).
4. **Query Facade**: Public API functions in `src/titan/query/api.py` evaluate domain queries and format JSON/console envelopes.
5. **Ecosystem Adapters**: External tools (Claude Code, VS Code, CI runners) invoke CLI commands or Generic Agent Protocol requests (`src/titan/adapters/`).

---

## Key Design Principles

1. **Separation of Parsing and Reasoning**: Extractors see only single files. Cross-file resolution is exclusively computed in Datalog rules.
2. **Deterministic Evaluation**: Given identical repository source files and Git history, TITAN produces 100% byte-for-byte identical output.
3. **Zero External Network Dependencies**: All extraction, indexing, Datalog derivation, and query processing occur locally on disk.

---

## Next Steps

- Read **[Universal Fact Schema](file:///c:/Production%20level%20projects/TITAN/docs/architecture/fact-model.md)**.
- Explore **[Language Extractors](file:///c:/Production%20level%20projects/TITAN/docs/architecture/extraction.md)**.
