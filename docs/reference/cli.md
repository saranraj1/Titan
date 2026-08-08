# CLI Technical Reference

This document provides complete technical reference specifications for all 13 commands supported by the TITAN CLI (`titan`).

---

## Global CLI Options

```powershell
titan [--repo <path>] [--json] <command> [args]
```

- `--repo <path>`: Specifies repository working directory. Default: current working directory.
- `--json`: Formats command output as machine-readable JSON envelope.
- `--version`: Displays TITAN core version (`titan 1.0.0`).
- `--help`: Displays root or subcommand help documentation.

---

## 1. `titan index`

Scans source files, extracts syntactic AST facts, processes Git co-change commit logs, and writes facts to `.titan/`.

- **Syntax**: `titan index`
- **Read/Write**: Mutates `.titan/` index store.
- **Exit Codes**: `0` (Success), `1` (Error)
- **JSON Envelope**:
  ```json
  { "status": "success", "data": { "scanned_files": 42, "indexed_facts": 3450 } }
  ```

---

## 2. `titan coverage`

Reports extraction completeness and symbol/import resolution rates.

- **Syntax**: `titan coverage [--json]`
- **Read/Write**: Read-Only.
- **Exit Codes**: `0` (Success), `2` (No Index)
- **JSON Envelope**:
  ```json
  { "status": "success", "data": { "total_files": 42, "import_resolution_rate": 1.0, "unresolved": [] } }
  ```

---

## 3. `titan graph`

Displays dependency edges (static call/import edges and historical co-change edges) for a target file.

- **Syntax**: `titan graph <path> [--json]`
- **Read/Write**: Read-Only.
- **Exit Codes**: `0` (Success), `2` (No Index), `5` (No Results)

---

## 4. `titan cycles`

Identifies circular import loops across repository modules.

- **Syntax**: `titan cycles [--json]`
- **Read/Write**: Read-Only.
- **Exit Codes**: `0` (Success), `2` (No Index)

---

## 5. `titan hotspots`

Ranks files by combined structural complexity and historical Git commit frequency.

- **Syntax**: `titan hotspots [--json]`
- **Read/Write**: Read-Only.
- **Exit Codes**: `0` (Success), `2` (No Index)

---

## 6. `titan dead`

Finds functions or classes defined in source code with zero incoming callers across the repository.

- **Syntax**: `titan dead [--json]`
- **Read/Write**: Read-Only.
- **Exit Codes**: `0` (Success), `2` (No Index)

---

## 7. `titan doctor`

Verifies index store Merkle root frame integrity and repairs corrupted or torn frames.

- **Syntax**: `titan doctor`
- **Read/Write**: Mutates store only if repair is required.
- **Exit Codes**: `0` (Healthy), `3` (Repaired), `4` (Unrecoverable)

---

## 8. `titan impact`

Calculates ranked downstream impact radius for a target file.

- **Syntax**: `titan impact <path> [--why] [--json]`
- **Options**: `--why` displays step-by-step Datalog rule derivation proof tree.
- **Read/Write**: Read-Only.
- **Exit Codes**: `0` (Success), `2` (No Index), `5` (No Results)

---

## 9. `titan explain`

Explains architectural role, exported symbols, callers, and dependencies of a file.

- **Syntax**: `titan explain <path> [--model <model_name>] [--json]`
- **Options**: `--model` enables optional local LLM narration (e.g. `qwen-lite`).
- **Read/Write**: Read-Only.
- **Exit Codes**: `0` (Success), `2` (No Index)

---

## 10. `titan simulate`

Previews hypothetical downstream impact radius of a file modification without touching disk.

- **Syntax**: `titan simulate <path> [--json]`
- **Read/Write**: Read-Only.
- **Exit Codes**: `0` (Success), `2` (No Index)

---

## 11. `titan plan`

Generates dependency-ordered refactoring execution phases.

- **Syntax**: `titan plan <path> [--json]`
- **Read/Write**: Read-Only.
- **Exit Codes**: `0` (Success), `2` (No Index)

---

## 12. `titan diff`

Calculates risk score (`LOW`, `MEDIUM`, `HIGH`) and impact radius for active Git working-tree changes.

- **Syntax**: `titan diff [--json]`
- **Read/Write**: Read-Only.
- **Exit Codes**: `0` (Success), `2` (No Index)

---

## 13. `titan validate`

Generates prioritized list of target test files recommended to validate active working-tree modifications.

- **Syntax**: `titan validate [--json]`
- **Read/Write**: Read-Only.
- **Exit Codes**: `0` (Success), `2` (No Index)

---

## Next Steps

- Read **[Python API Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/python-api.md)**.
- Explore **[Exit Codes Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/exit-codes.md)**.
