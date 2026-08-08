# Universal Fact Schema

Relational fact tuples used by TITAN.

---

## Syntactic Base Facts

- `file(path)`
- `module(path, module_name)`
- `defines_symbol(file, symbol, kind)`
- `imports_symbol(file, module, symbol, alias, line)`
- `imports_module(file, target_module, line)`
- `calls_function(file, function_name, line)`
- `co_changed(file1, file2, count)`

---

## Derived Facts

- `depends(file1, file2)`
- `transitive_depends(file1, file2)`
- `cyclic_import(module1, module2)`
- `dead_code(symbol, file)`
- `impact_candidate(file1, file2)`

---

## Next Steps

- Read **[Datalog Engine Architecture](./datalog-engine.md)**.
