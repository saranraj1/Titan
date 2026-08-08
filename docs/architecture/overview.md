# System Architecture Overview

TITAN is constructed as a layered, offline code intelligence system.

---

## Architectural Layers

```text
Ecosystem Adapters (Claude Skill, VS Code, CI Runner, Agent Protocol)
                                │
                        CLI / JSON API
                                │
                    Query API (titan.query.api)
                                │
                   Datalog Engine (rules/core.dl)
                                │
                    Append-Only Fact Ledger (.titan/)
                                │
              Language Extractors (Py, JS, TS, TSX, Git)
```

---

## Next Steps

- Read **[Indexing Pipeline](./indexing-pipeline.md)**.
- Read **[Universal Fact Schema](./fact-schema.md)**.
