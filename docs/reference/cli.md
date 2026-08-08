# CLI Technical Reference

Complete technical specification for all 13 supported commands in the TITAN CLI (`titan`).

---

## Global CLI Syntax

```powershell
titan [--repo <path>] [--json] <command> [args]
```

- `--repo <path>`: Target repository directory. Default: current working directory.
- `--json`: Formats output as JSON envelope.
- `--version`: Displays core version (`titan 1.0.0`).
- `--help`: Displays help documentation.

---

## Command Specifications

### 1. `titan index`
- **Category**: State-Changing
- **Purpose**: Scans source files, extracts syntactic AST facts & Git history, updates `.titan/`.
- **Exit Codes**: `0` (Success), `1` (Error)

### 2. `titan coverage`
- **Category**: Read-Only
- **Purpose**: Reports symbol extraction and import resolution coverage rates.
- **Exit Codes**: `0` (Success), `2` (No Index)

### 3. `titan graph`
- **Category**: Read-Only
- **Purpose**: Displays static call/import edges and historical co-change edges.
- **Exit Codes**: `0` (Success), `2` (No Index), `5` (No Results)

### 4. `titan cycles`
- **Category**: Read-Only
- **Purpose**: Detects circular module dependency loops.
- **Exit Codes**: `0` (Success), `2` (No Index)

### 5. `titan hotspots`
- **Category**: Read-Only
- **Purpose**: Ranks files by structural complexity and Git commit frequency.
- **Exit Codes**: `0` (Success), `2` (No Index)

### 6. `titan dead`
- **Category**: Read-Only
- **Purpose**: Identifies function/class definitions with zero incoming calls.
- **Exit Codes**: `0` (Success), `2` (No Index)

### 7. `titan doctor`
- **Category**: Conditional Repair
- **Purpose**: Verifies store frame checksums and repairs torn tail frames.
- **Exit Codes**: `0` (Healthy), `3` (Repaired), `4` (Unrecoverable)

### 8. `titan impact`
- **Category**: Read-Only
- **Purpose**: Ranks downstream files/symbols affected by modifying a target.
- **Syntax**: `titan impact <path> [--why] [--json]`
- **Exit Codes**: `0` (Success), `2` (No Index), `5` (No Results)

### 9. `titan explain`
- **Category**: Read-Only
- **Purpose**: Explains architectural role, exported symbols, callers, and dependencies.
- **Syntax**: `titan explain <path> [--model <name>] [--json]`
- **Exit Codes**: `0` (Success), `2` (No Index)

### 10. `titan simulate`
- **Category**: Read-Only
- **Purpose**: Previews impact radius of hypothetical code changes.
- **Exit Codes**: `0` (Success), `2` (No Index)

### 11. `titan plan`
- **Category**: Read-Only
- **Purpose**: Generates dependency-ordered refactoring execution phases.
- **Exit Codes**: `0` (Success), `2` (No Index)

### 12. `titan diff`
- **Category**: Read-Only
- **Purpose**: Evaluates risk level (`LOW`/`MEDIUM`/`HIGH`) for working-tree edits.
- **Exit Codes**: `0` (Success), `2` (No Index)

### 13. `titan validate`
- **Category**: Read-Only
- **Purpose**: Recommends prioritized target test files for validation.
- **Exit Codes**: `0` (Success), `2` (No Index)

---

## Next Steps

- Read **[Configuration Reference](./configuration.md)**.
- Read **[Output Schema Reference](./output-schema.md)**.
- Read **[Exit Codes Reference](./exit-codes.md)**.
