# TITAN 1.0.0 — Comprehensive CLI Usage Guide

TITAN is an **offline, deterministic, evidence-backed code intelligence system** for Python, JavaScript, TypeScript, and TSX repositories. It uses an immutable fact ledger, incremental Datalog reasoning, and step-by-step proof trees to understand repository structure, estimate change blast radiuses, evaluate pull request risk, and recommend prioritized test validation targets.

---

## Table of Contents

1. [Global Syntax & Options](#global-syntax--options)
2. [Exit Code Reference](#exit-code-reference)
3. [Complete Command Catalog](#complete-command-catalog)
   - [Repository Indexing & Health](#1-repository-indexing--health) (`index`, `doctor`, `coverage`)
   - [Architecture & Structural Quality](#2-architecture--structural-quality) (`hotspots`, `dead`, `cycles`, `layers`, `graph`, `why`)
   - [Impact & Change Intelligence](#3-impact--change-intelligence) (`impact`, `explain`, `plan`, `simulate`)
   - [Git & Validation Intelligence](#4-git--validation-intelligence) (`diff`, `validate`)
4. [Self-Test Examples (Run Directly in the TITAN Repo)](#self-test-examples-run-directly-in-the-titan-repo)
   - [Basic Health & Diagnostics](#1-basic-health--diagnostics)
   - [Codebase & Architecture Inspection](#2-codebase--architecture-inspection)
   - [Impact & Change Simulation](#3-impact--change-simulation)
   - [Working-Tree Diff & Test Validation](#4-working-tree-diff--test-validation)
   - [Local LLM Narration](#5-local-llm-narration)
   - [Machine-Readable JSON Integration](#6-machine-readable-json-integration)

---

## Global Syntax & Options

```powershell
titan [--repo <path>] [--json] [--version] <command> [args]
```

### Global Flags

| Flag | Description | Default |
| :--- | :--- | :--- |
| `--repo <path>` | Path to the repository root directory | Nearest Git root or current working directory |
| `--json` | Outputs structured JSON envelope matching Schema v1 | Plain human-readable formatted tables/text |
| `--version` | Displays the installed TITAN version (`titan 1.0.0`) | — |
| `-h`, `--help` | Displays help information and available subcommands | — |

---

## Exit Code Reference

TITAN uses deterministic exit codes to distinguish success, clean empty queries, and distinct error states:

| Exit Code | Constant | Meaning |
| :---: | :--- | :--- |
| `0` | `EXIT_OK` | Command succeeded and returned results. |
| `1` | `EXIT_USAGE` | CLI argument syntax error or invalid revision reference. |
| `2` | `EXIT_NO_INDEX` | Repository has not been indexed yet (run `titan index` first). |
| `3` | `EXIT_RECOVERED` | Corrupted tail frame detected and automatically repaired by `titan doctor`. |
| `4` | `EXIT_CORRUPT` | Unrecoverable database corruption in `.titan/`. |
| `5` | `EXIT_EMPTY` | Query executed successfully, but found 0 matching results/cycles/layers. |
| `6` | `EXIT_NO_MODEL` | Local LLM server (Ollama) is unavailable or requested model is not pulled. |

---

## Complete Command Catalog

### 1. Repository Indexing & Health

#### `titan index`
Builds or incrementally refreshes the immutable fact ledger in `.titan/`.
```powershell
titan index [--max-commits <n>]
```
- `--max-commits <n>`: Maximum number of Git commits to analyze for historical co-change (default: `5000`).

#### `titan doctor`
Inspects `.titan/` segment integrity, codec, interned strings, and reports repairs.
```powershell
titan doctor [--rebuild-views] [--model]
```
- `--rebuild-views`: Forces recalculation of indexed fact views without modifying ledger segments.
- `--model`: Probes whether the local Ollama LLM endpoint and model are reachable on loopback.

#### `titan coverage`
Reports symbol extraction and import resolution rates across all files.
```powershell
titan coverage
```

---

### 2. Architecture & Structural Quality

#### `titan hotspots`
Ranks files by complexity, lines of code, commit frequency, and author spread.
```powershell
titan hotspots [--limit <n>]
```
- `--limit <n>`: Number of hotspot files to display (default: `20`).

#### `titan dead`
Identifies unreferenced functions, classes, and methods not reachable from any entrypoint.
```powershell
titan dead [--limit <n>]
```
- `--limit <n>`: Maximum dead definitions to return (default: `100`).

#### `titan cycles`
Detects circular import cycles across repository modules.
```powershell
titan cycles
```

#### `titan layers`
Reports architectural layering violations based on defined rules.
```powershell
titan layers
```

#### `titan graph`
Exports static call/import edges as human-readable tables or JSON edge lists.
```powershell
titan graph [--limit <n>]
```
- `--limit <n>`: Maximum edges to display (default: `500`).

#### `titan why`
Prints the step-by-step Datalog derivation proof tree for a specific relation.
```powershell
titan why <relation> [args...]
```
- `<relation>`: Relation name to explain (e.g. `dead`, `risk`, `depends`, `cycle`).

---

### 3. Impact & Change Intelligence

#### `titan impact`
Calculates the blast radius and affected downstream files before modifying a target file.
```powershell
titan impact <path> [--limit <n>] [--why]
```
- `<path>`: Target file path (e.g. `src/titan/config.py`).
- `--limit <n>`: Maximum affected dependents to display (default: `20`).
- `--why`: Attaches exact static and historical derivation reasons for each dependent.

#### `titan explain`
Generates a comprehensive architectural profile including role, fan-in/fan-out, complexity, and grounded explanation.
```powershell
titan explain <target> [--why] [--json]
```
- `<target>`: Target file path (or `symbol <name>`).
- `--why`: Attaches detailed static evidence citations.
- `--json`: Formats output as Schema v1 JSON.

#### `titan plan`
Generates a deterministic, step-by-step change plan and prioritized inspection order.
```powershell
titan plan <change_type> <args...> [--why] [--json]
```
- `<change_type>`: `file`, `symbol`, `remove-symbol`, `remove-endpoint`, `change-endpoint`.
- `<args...>`: Target path or symbol name.

#### `titan simulate`
Predicts the direct and transitive fallout of proposed modifications.
```powershell
titan simulate <change_type> <args...> [--why] [--json]
```
- `<change_type>`: `file`, `symbol`, `remove-symbol`, `remove-endpoint`, `change-endpoint`.
- `<args...>`: Target path or symbol name.

---

### 4. Git & Validation Intelligence

#### `titan diff`
Analyzes uncommitted working-tree changes, staged edits, or commit revision ranges to assess change risk.
```powershell
titan diff [<ref>] [--staged] [--why] [--json]
```
- `<ref>`: Optional commit or range (e.g. `HEAD~1` or `origin/main..HEAD`). Default: uncommitted working tree.
- `--staged`: Restricts analysis to staged Git index changes.
- `--why`: Attaches risk reasons and evidence citations.

#### `titan validate`
Recommends a prioritized list of specific test files to execute for the current changes.
```powershell
titan validate [<ref>]
```
- `<ref>`: Optional commit or range (e.g. `HEAD~1` or `origin/main..HEAD`). Default: uncommitted working tree.

---

## Self-Test Examples (Run Directly in the TITAN Repo)

You can run each of the following commands in PowerShell from the root of the TITAN repository (`c:\Production level projects\TITAN`):

### 1. Basic Health & Diagnostics

```powershell
# 1. Check version
titan --version

# 2. Check store health, codec, segments, and interned strings
titan doctor

# 3. Check store health and test local Ollama LLM connectivity
titan doctor --model

# 4. Refresh / update the repository fact index
titan index

# 5. Check import and call resolution rates across all repo files
titan coverage
```

---

### 2. Codebase & Architecture Inspection

```powershell
# 6. View top 10 complexity and churn hotspots in TITAN
titan hotspots --limit 10

# 7. Check for unreferenced / dead definitions across TITAN
titan dead --limit 10

# 8. Check for circular import cycles
titan cycles

# 9. View dependency edges between modules
titan graph --limit 15

# 10. Explain why a specific fact exists using Datalog proof trees
titan why dead
```

---

### 3. Impact & Change Simulation

```powershell
# 11. Calculate blast radius if src/titan/config.py is modified
titan impact src/titan/config.py

# 12. Calculate blast radius with full derivation evidence
titan impact src/titan/config.py --why

# 13. Generate architectural explanation profile for config.py
titan explain src/titan/config.py

# 14. Generate a deterministic change plan for config.py
titan plan file src/titan/config.py

# 15. Simulate the downstream impact of modifying config.py
titan simulate file src/titan/config.py
```

---

### 4. Working-Tree Diff & Test Validation

```powershell
# 16. Analyze current uncommitted working-tree modifications and risk rating
titan diff

# 17. View detailed risk reasons and evidence for current changes
titan diff --why

# 18. Get recommended test files to run for the current working tree
titan validate

# 19. Analyze changes against previous commit (HEAD~1)
titan diff HEAD~1
```

---

### 5. Local LLM Narration

```powershell
# 20. Run grounded local LLM architectural explanation (requires Ollama running)
titan explain src/titan/cli.py

# 21. Run explanation with proof citations
titan explain src/titan/config.py --why
```

---

### 6. Machine-Readable JSON Integration

```powershell
# 22. Get structured JSON output for explain
titan --json explain src/titan/config.py

# 23. Get structured JSON output for change diff
titan --json diff

# 24. Get structured JSON output for dependency graph
titan --json graph --limit 10
```

---

## Recommended AI / Developer Workflow

For safe and efficient development:

```text
1. UNDERSTAND
   titan impact <file>
   titan explain <file>
        ↓
2. MODIFY
   (make your code changes)
        ↓
3. ANALYZE
   titan diff
        ↓
4. VALIDATE
   titan validate
        ↓
5. RUN TARGETED TESTS
   pytest <recommended targets>
```
