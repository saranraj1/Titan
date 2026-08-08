# TITAN
### Offline, Change-Aware Code Intelligence for Multi-Language Codebases

[![Release](https://img.shields.io/badge/version-1.0.0-blue.svg)](./docs/release/compatibility.md)
[![Python](https://img.shields.io/badge/python-3.11-brightgreen.svg)](pyproject.toml)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2011%20Verified-blue.svg)](./docs/release/known-limitations.md)
[![Tests](https://img.shields.io/badge/tests-291%20passed-success.svg)](./docs/contributing/testing.md)


**TITAN** is a static code-intelligence engine for multi-language repositories (Python, JavaScript, TypeScript, TSX). It combines **AST-based syntactic extraction**, **Git co-change history analysis**, and **stratified Datalog logic reasoning** to analyze codebase structure, predict impact radiuses, recommend target test suites, and assess change risk **before and after code modifications**.

100% offline. Zero remote telemetry. Zero source code uploads. Deterministic Datalog derivation with complete proof trees for query results.

---

## Why TITAN Exists

Software changes frequently break downstream consumers because traditional AST parsers cannot see temporal implicit couplings, while LLM-only tools cannot prove their answers.

TITAN solves this by merging two independent evidence channels:
1. **Static AST Channel**: Direct symbol call graphs, module imports, type references.
2. **Git History Channel**: Co-change pairs extracted from past commit logs.

It computes answers using Datalog logic rules (`rules/core.dl`). Every query result can produce an exact step-by-step derivation proof tree (`titan impact <path> --why`).

---

## Core Capabilities

- **Impact Radius Analysis**: Predicts every file, symbol, and module affected by a change before touching code.
- **Diff Intelligence & Risk Scoring**: Computes objective change risk (`LOW`, `MEDIUM`, `HIGH`) for pull requests and working-tree modifications.
- **Targeted Validation Recommendations**: Recommends the exact test files to run to validate a set of code edits.
- **Architectural Explanation**: Explains structural roles, symbol exports, callers, and dependencies with verifiable proof evidence.
- **Append-Only Frame Store**: Stores facts in an append-only frame ledger with Merkle checksum validation and automatic crash repair (`titan doctor`).
- **Multi-Language Support**: Extractors for Python, JavaScript, TypeScript, and TSX.
- **Ecosystem Adapters**: Native integrations for **Claude Code**, **VS Code**, **GitHub Actions**, **CI Runners**, and a **Generic Agent Protocol**.

---

## Operating Principle

```text
UNDERSTAND
    ↓
titan impact / explain
    ↓
MODIFY
    ↓
titan diff
    ↓
titan validate
    ↓
RUN TESTS
    ↓
FINAL REVIEW
```

TITAN provides static architectural evidence. Tests provide runtime verification. Neither replaces the other.

---

## Quick Start (Windows 11)

### 1. Installation

Requires **Python 3.11+** and **Git**.

```powershell
# Clone or navigate to the repository
cd C:\path\to\TITAN

# Create virtual environment and install in editable mode
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

Verify installation:

```powershell
titan --version
# Output: titan 1.0.0
```

### 2. Index a Repository

Navigate to any Git repository and run indexing:

```powershell
cd C:\path\to\your\project
titan index
```

### 3. Run Commands

```powershell
# Check coverage
titan coverage

# Analyze impact before editing
titan impact src/app.py --why

# Evaluate risk of active Git working-tree changes
titan diff

# Get recommended test validation targets
titan validate
```

---

## Command Surface

TITAN supports 13 CLI commands:

| Command | Category | Purpose |
| :--- | :--- | :--- |
| `titan index` | State-Changing | Scans repository, extracts facts & Git history, updates `.titan` store |
| `titan coverage` | Read-Only | Reports extraction completeness & import resolution rates |
| `titan graph` | Read-Only | Displays static & historical dependency graph edges |
| `titan cycles` | Read-Only | Identifies circular module dependency loops |
| `titan hotspots` | Read-Only | Identifies high-complexity, frequently changed files |
| `titan dead` | Read-Only | Finds unreferenced, unused symbol definitions |
| `titan doctor` | Conditional Repair | Verifies index store integrity and repairs corrupted frames |
| `titan impact` | Read-Only | Ranks downstream files/symbols impacted by modifying a target |
| `titan explain` | Read-Only | Explains symbol/module architectural role & relationships |
| `titan simulate` | Read-Only | Previews impact radius of hypothetical modifications |
| `titan plan` | Read-Only | Generates dependency-ordered change execution plans |
| `titan diff` | Read-Only | Evaluates risk level (`LOW`/`MEDIUM`/`HIGH`) for active Git edits |
| `titan validate` | Read-Only | Recommends targeted test files to validate current changes |

All commands support `--json` output for automated tool integration.

---

## Ecosystem Adapters

- **Claude Code Skill**: Native skill definition in `skills/titan/SKILL.md`. See [Claude Code Integration Guide](./docs/integrations/claude-code.md).
- **VS Code Extension**: Production VSIX in `dist/titan-1.0.0.vsix`. See [VS Code Extension Guide](./docs/integrations/vscode.md).
- **GitHub Actions**: Native workflow action in `integrations/ci/action.yml`. See [GitHub Actions Guide](./docs/integrations/github-actions.md).
- **Local CI Runner**: Command-line CI integration script in `integrations/ci/titan_ci.py`. See [CI Runner Guide](./docs/integrations/git-ci.md).
- **Generic Agent Protocol**: Strongly-typed JSON protocol (`AgentAnalysisRequest`, `AgentAnalysisResponse`). See [Agent Protocol Spec](./docs/integrations/agent-adapters.md).

---

## Honest Release Verification Matrix

| Component / Layer | Package Verification | Runtime Verification | Status |
| :--- | :---: | :---: | :---: |
| **TITAN Core Engine** | **PASS** | **PASS** (267/267 Core tests) | `VERIFIED` |
| **Python Wheel Package** | **PASS** | **PASS** (Isolated `venv` execution outside repo) | `VERIFIED` |
| **Generic Agent Protocol** | **PASS** | **PASS** (Protocol 1.0.0 negotiation) | `VERIFIED` |
| **Local CI Runner (`titan_ci.py`)** | **PASS** | **PASS** (Local runner execution & report) | `VERIFIED` |
| **Claude Code Skill (`SKILL.md`)** | **PASS** | **UNVERIFIED — environment unavailable** | `PACKAGE VERIFIED` |
| **VS Code Extension (`.vsix`)** | **PASS** | **UNVERIFIED — environment unavailable** | `PACKAGE VERIFIED` |
| **GitHub Actions (`action.yml`)** | **PASS** | **UNVERIFIED — environment unavailable** | `PACKAGE VERIFIED` |

---

## Documentation Navigation

Explore the complete TITAN documentation suite in [`docs/`](./docs/README.md):

- **[Getting Started](./docs/getting-started/quickstart.md)**: Quickstart, Installation, First Analysis, Concepts
- **[User Guides](./docs/guides/analyzing-changes.md)**: Analyzing Changes, Impact Analysis, Diff Risk, Validation Targets, Architecture Exploration, Working with Unresolved Analysis, CI Workflows
- **[Technical Reference](./docs/reference/cli.md)**: CLI Reference, Configuration, Python API, Agent Protocol, Output Schema, Exit Codes
- **[Ecosystem Integrations](./docs/integrations/README.md)**: Claude Code, VS Code, GitHub Actions, Git/CI, Agent Adapters
- **[Architecture Deep-Dive](./docs/architecture/overview.md)**: Overview, Indexing Pipeline, Fact Schema, Dependency Graph, Datalog Engine, Provenance, Storage
- **[Security & Privacy](./docs/security/security-model.md)**: Security Model, Privacy, Threat Model
- **[Supported Languages](./docs/supported-languages/README.md)**: Overview, Python, JavaScript, TypeScript, TSX
- **[Release & Scope](./docs/release/known-limitations.md)**: Release Process, Compatibility, Known Limitations
- **[Contributing](./docs/contributing/development.md)**: Development, Testing, Architecture Guidelines, Adding Language Support

---

## License

TITAN is licensed under the [MIT License](LICENSE).
