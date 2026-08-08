# Language Extractors Architecture

Language extractors parse source code files locally and convert syntactic structures into universal base facts.

---

## Extractor Modules

Extractors reside in `src/titan/extract/`:

- **Python Extractor** (`pyextract.py`): Uses Python stdlib `ast` module to walk Python ASTs, extracting function/class definitions, import statements, calls, and type hints.
- **JavaScript Extractor** (`jsextract.py`): Parses ES6+ JavaScript modules, `require()`, `import`, export definitions, and function declarations.
- **TypeScript / TSX Extractor** (`tsextract.py`): Parses TypeScript and TSX interfaces, types, exports, and imports.
- **Git Co-Change Extractor** (`gitextract.py`): Queries Git commit logs to count co-change frequencies for all file pairs modified in common commits.

---

## Extractor Isolation Invariant

Extractors obey a strict isolation rule:
1. An extractor receives a single file buffer.
2. An extractor **cannot open or read any other file**.
3. An extractor emits syntactic facts using only the AST of that single file.

All cross-file linking is strictly deferred to Datalog rule evaluation. This architecture ensures extractors can run in parallel without thread contention or shared state locks.

---

## Next Steps

- Read **[Datalog Engine Documentation](file:///c:/Production%20level%20projects/TITAN/docs/architecture/datalog.md)**.
- Explore **[Dependency Graph Construction](file:///c:/Production%20level%20projects/TITAN/docs/architecture/dependency-graph.md)**.
