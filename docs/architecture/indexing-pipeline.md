# Indexing Pipeline Architecture

How source files and Git commit logs are parsed into fact frames.

---

## Steps

1. **File Walking**: Walks repository source files respecting `.gitignore`.
2. **Syntactic AST Extraction**: Extractors parse Python, JS, TS, and TSX files in isolation into base syntactic facts.
3. **Git Log Analysis**: Scans commit history to build co-change frequency tables.
4. **Frame Ledger Ingestion**: Appends binary frames into `.titan/segments/`.

---

## Next Steps

- Read **[Universal Fact Schema](./fact-schema.md)**.
- Read **[Dependency Graph Construction](./dependency-graph.md)**.
