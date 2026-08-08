# Universal Fact Schema

TITAN represents codebase semantics using a universal, language-agnostic relational fact model.

---

## Syntactic Base Facts (Extracted)

| Predicate | Arity | Description |
| :--- | :---: | :--- |
| `file(path)` | 1 | Declares a source file in the repository tree |
| `module(path, module_name)` | 2 | Maps a file path to its canonical module name |
| `defines_symbol(file, symbol, kind)` | 3 | Symbol definition (function, class, variable) |
| `imports_symbol(file, module, symbol, alias, line)` | 5 | Explicit symbol import statement |
| `imports_module(file, target_module, line)` | 3 | Full module import statement |
| `calls_function(file, function_name, line)` | 3 | Function/method invocation callsite |
| `co_changed(file1, file2, count)` | 3 | Historical Git commit co-change frequency |

---

## Derived Facts (Computed via Datalog)

| Predicate | Arity | Description |
| :--- | :---: | :--- |
| `depends(file1, file2)` | 2 | Direct static dependency (`file1` depends on `file2`) |
| `transitive_depends(file1, file2)` | 2 | Multi-hop static dependency path |
| `cyclic_import(module1, module2)` | 2 | Circular dependency loop |
| `dead_code(symbol, file)` | 2 | Unreferenced symbol with zero callsites |
| `impact_candidate(file1, file2)` | 2 | Combined static and historical impact relation |

---

## Memory Representation

In memory, fact terms are interned as 32-bit integers using string interning (`src/titan/intern.py`), reducing memory footprint to ~15 bytes per fact.

---

## Next Steps

- Read **[Language Extractors](file:///c:/Production%20level%20projects/TITAN/docs/architecture/extraction.md)**.
- Explore **[Datalog Engine Documentation](file:///c:/Production%20level%20projects/TITAN/docs/architecture/datalog.md)**.
