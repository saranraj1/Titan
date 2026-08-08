---
name: titan
description: Offline static code-intelligence engine for dependency graph analysis, impact calculation, blast-radius estimation, Git diff intelligence, and validation target recommendations.
---

# TITAN Code Intelligence Skill

TITAN provides **offline, deterministic, read-only code intelligence** over Python, JavaScript, TypeScript, and TSX codebases without executing application source code.

Use this skill to reason about code architecture, measure impact before modifying high-fan-in files, assess Git diff risk, and discover precise test validation targets.

## Core Capabilities

1. **`titan status`**: Check repository indexing status, coverage, and total facts.
2. **`titan impact <file_or_symbol>`**: Calculate direct and transitive blast radius of modifying a target file or symbol.
3. **`titan explain <file_or_symbol>`**: Generate architectural explanation and provenance proof trees.
4. **`titan diff [ref]`**: Perform Git-aware change analysis (detect changed symbols, affected files, cross-language HTTP boundaries, and risk rating).
5. **`titan validate [ref]`**: Get evidence-backed validation target recommendations (connected tests, must-check targets, architectural checks).
6. **`titan graph`**: Query structural dependency nodes and edges.
7. **`titan plan <target>`**: Generate structured change plan.

## When to Consult TITAN

- **Before modifying a core/shared file**: Run `titan impact <file>` to identify all downstream consumers and HTTP API boundary dependents.
- **After making code changes**: Run `titan diff` to evaluate change risk (`LOW`, `MEDIUM`, `HIGH`) and symbol status (`ADDED`, `MODIFIED`, `REMOVED`).
- **Before running tests or opening PRs**: Run `titan validate` to obtain exact test files and affected modules that MUST be verified.
- **When exploring unfamiliar symbols**: Run `titan explain <symbol>` to see its architectural role and call relationships.

## How to Interpret TITAN Output

- **Risk Levels**:
  - `LOW`: Isolated changes with localized impact.
  - `MEDIUM`: Multi-file changes or direct dependent impacts.
  - `HIGH`: API boundary modifications, removed exports, or high-fan-in hotspot changes.
- **Impact Classifications**:
  - `DIRECT`: Modules or symbols that directly import/call the modified target.
  - `TRANSITIVE`: Modules affected via secondary or tertiary dependency chains.
  - `CROSS_LANGUAGE`: HTTP boundaries (e.g. React `fetch()` -> FastAPI `/api/v1/...`).
- **Validation Priorities**:
  - `MUST_CHECK`: Directly changed files or direct callers of removed exported symbols.
  - `SHOULD_CHECK`: Transitive consumers or secondary dependents.
  - `REGRESSION_CHECK`: Connected test targets discovered via dependency graph analysis.

## Key Principles & Safety Invariants

1. **Read-Only**: TITAN query operations (`impact`, `diff`, `validate`, `explain`) NEVER mutate source files or `.titan` index data.
2. **Offline & Non-Executing**: Static analysis only. Source code is never executed.
3. **Static Confidence vs Runtime Verification**: TITAN's static analysis provides static evidence. Dynamic URL construction or `getattr()` reflection are explicitly flagged as `unresolved`. Combine static analysis with test execution.

## Usage Examples

```bash
# Check if index is active
python -m titan.cli doctor

# Calculate blast radius before refactoring cli.py
python -m titan.cli impact src/titan/cli.py --why --json

# Analyze working-tree changes
python -m titan.cli diff --json

# Recommend validation targets for current diff
python -m titan.cli validate --json
```
