# TITAN 1.0.0
### Offline, Change-Aware Code Intelligence System

[![Release](https://img.shields.io/badge/version-1.0.0-blue.svg)](file:///c:/Production%20level%20projects/TITAN/release-manifest.json)
[![Python](https://img.shields.io/badge/python-3.11-brightgreen.svg)](file:///c:/Production%20level%20projects/TITAN/pyproject.toml)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](file:///c:/Production%20level%20projects/TITAN/LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2011%20Verified-blue.svg)](file:///c:/Production%20level%20projects/TITAN/docs/reference/limitations.md)
[![Tests](https://img.shields.io/badge/tests-282%20passed-success.svg)](file:///c:/Production%20level%20projects/TITAN/docs/development/testing.md)

**TITAN** is a change-impact and code-intelligence engine for multi-language codebases (Python, JavaScript, TypeScript, TSX). It combines **AST-based static extraction**, **Git co-change history analysis**, and **Datalog logic reasoning** to analyze codebase changes, predict impact radiuses, recommend target test suites, and explain architectural dependencies.

100% offline. Zero remote telemetry. Zero source code uploads. Deterministic Datalog derivation with complete proof trees for every query result.

---

## Key Features

- **Impact Radius Analysis**: Predicts every file, symbol, and module affected by a change, combining static call graphs and historical co-change patterns.
- **Diff Intelligence & Risk Scoring**: Computes objective change risk (`LOW`, `MEDIUM`, `HIGH`) for pull requests and uncommitted working-tree modifications.
- **Validation Target Recommendation**: Recommends the exact test files to run to validate a set of code modifications.
- **Architectural Explanation**: Generates structural explanation of symbols, modules, and their architectural role with verifiable evidence.
- **Proven Datalog Reasoning**: Computes all relationships using a fixed-point Datalog engine (`rules/core.dl`). Every query result can generate a step-by-step derivation proof tree (`titan impact <file> --why`).
- **Append-Only Store**: Stores facts in an append-only frame ledger with Merkle root integrity and automatic crash recovery (`titan doctor`).
- **Multi-Language Support**: Extractors for Python, JavaScript, TypeScript, and TSX.
- **Rich Ecosystem**: First-class integrations for **Claude Code**, **VS Code**, **GitHub Actions**, and a strongly-typed **Generic Agent Protocol**.

---

## How TITAN Works

```text
Repository Files (Py/JS/TS/TSX) & Git History
                    │
            Language Extractors
                    │
            Universal Fact Ledger (.titan)
                    │
            Datalog Engine (rules/core.dl)
                    │
        ┌───────────┼───────────┬───────────┐
     Coverage     Impact       Diff      Validate
      Graph       Explain    Simulate      Plan
```

1. **Extract**: Parses source code locally using AST extractors into universal syntactic facts (symbols, imports, calls, definitions) and extracts historical co-change pairs from Git log commits.
2. **Ledger**: Writes facts into an immutable append-only frame store inside `.titan/`.
3. **Reason**: Evaluates Datalog rules in `rules/core.dl` using stratified fixed-point evaluation.
4. **Query**: Answers high-level structural and change queries in under 5ms with deterministic evidence.

---

## Quick Start (Windows 11)

### 1. Installation

Requires **Python 3.11+** and **Git**.

```powershell
# Clone and install locally
cd "c:\Production level projects\TITAN"
python -m pip install -e .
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

### 3. Run Your First Queries

Check extraction health and coverage:

```powershell
titan coverage
```

Analyze change impact before editing a file:

```powershell
titan impact src/app.py
```

Inspect derivation proof tree for an impact result:

```powershell
titan impact src/app.py --why
```

Analyze risk of uncommitted Git working-tree changes:

```powershell
titan diff
```

Get recommended test validation targets for active changes:

```powershell
titan validate
```

---

## Supported CLI Commands

| Command | Purpose |
| :--- | :--- |
| `titan index` | Scans repository, extracts language facts & Git history, updates `.titan` store |
| `titan coverage` | Reports symbol and import resolution metrics |
| `titan graph` | Displays static and historical dependency graph edges |
| `titan cycles` | Identifies cyclic module dependency loops |
| `titan hotspots` | Identifies high-complexity, frequently changed files |
| `titan dead` | Finds unreachable, unused function/class definitions |
| `titan doctor` | Verifies index store integrity and repairs corrupted frames |
| `titan impact <path>` | Ranks all files and symbols impacted by modifying `<path>` |
| `titan explain <path>` | Explains symbol/module architectural role and relationships |
| `titan simulate <path>` | Previews impact radius of hypothetical code modifications |
| `titan plan <path>` | Generates multi-phase change execution plan |
| `titan diff` | Evaluates impact and calculates risk score for active Git changes |
| `titan validate` | Recommends targeted test files to validate current changes |

All commands support `--json` output for automated tooling integration.

---

## Ecosystem Integrations

### 1. Claude Code Integration

TITAN provides a native Claude Code Skill in [`skills/titan/SKILL.md`](file:///c:/Production%20level%20projects/TITAN/skills/titan/SKILL.md).

It enables AI coding agents to perform change-aware development:
1. **Understand**: Call `titan explain` and `titan graph` to analyze symbols before editing.
2. **Impact**: Call `titan impact` to predict affected modules.
3. **Diff & Validate**: Call `titan diff` and `titan validate` post-edit to verify change risk and identify required test runs.

See the [Claude Code Integration Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/claude-code.md).

### 2. VS Code Extension

TITAN includes a VS Code extension packaged as [`dist/titan-1.0.0.vsix`](file:///c:/Production%20level%20projects/TITAN/dist/titan-1.0.0.vsix).

Features:
- **Sidebar Tree Views**: TITAN Status, Recommended Validation Targets, and File Impact.
- **Command Palette Actions**: `TITAN: Analyze Changes`, `TITAN: Validate Changes`, `TITAN: Explain Symbol`, `TITAN: Show Impact`, `TITAN: Refresh`.

See the [VS Code Extension Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/vscode.md).

### 3. GitHub Actions & CI Integration

TITAN includes a native GitHub Action in [`integrations/ci/action.yml`](file:///c:/Production%20level%20projects/TITAN/integrations/ci/action.yml) and a local runner script [`integrations/ci/titan_ci.py`](file:///c:/Production%20level%20projects/TITAN/integrations/ci/titan_ci.py).

Features:
- Automated pull request change analysis.
- Risk threshold enforcement (`--fail-on-risk LOW|MEDIUM|HIGH`).
- Automated PR Markdown summary generation (`titan-pr-summary.md`) and JSON reporting (`titan-ci-report.json`).

See the [GitHub Actions Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/github-actions.md) and [CI Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/ci.md).

### 4. Generic Agent Protocol

TITAN implements a strongly-typed JSON agent protocol in `titan.adapters.protocol`. It supports request/response serialization, capability negotiation (`protocol_version: 1.0.0`), and error handling for external autonomous agent runners.

See the [Agent Protocol Specification](file:///c:/Production%20level%20projects/TITAN/docs/integrations/agent-protocol.md).

---

## Security & Privacy Guarantees

- **100% Local & Offline**: All extraction, indexing, Datalog reasoning, and query evaluation happen strictly on local disk. Zero external network calls.
- **Subprocess Safety**: All adapter calls execute via explicit argument arrays with `shell=False`.
- **Loopback-Only LLM Explanation**: If local narration is enabled, the backend strictly rejects non-loopback HTTP endpoints.
- **Read-Only Invariant**: Query commands (`impact`, `diff`, `validate`, `explain`, `graph`, etc.) execute with zero mutations to source files, Git metadata, or query state.

See the [Security Model](file:///c:/Production%20level%20projects/TITAN/docs/security/security-model.md) and [Read-Only Guarantees](file:///c:/Production%20level%20projects/TITAN/docs/security/read-only-guarantees.md).

---

## Verified Benchmarks & Performance

Audited performance metrics on a 1,000-file, ~100,000 LOC repository (Windows 11, Intel i7 / Ryzen 7 class CPU):

| Metric | Measured Value | Target Budget |
| :--- | :--- | :--- |
| **Cold Indexing Time** | `14.55 s` | `< 30 s` |
| **Warm Re-Indexing Time** | `0.0035 s` | `< 0.1 s` |
| **Query Latency (Impact / Diff / Validate)** | `< 0.005 s` | `< 0.05 s` |
| **Peak Memory Consumption (RSS)** | `43.3 MB` | `< 700 MB` |
| **Import Resolution Rate** | `1.000` (100%) | `> 0.95` |
| **Regression Test Suite** | `282 / 282 PASS` | `100% PASS` |

See [Performance Documentation](file:///c:/Production%20level%20projects/TITAN/docs/reference/performance.md).

---

## Scope & Honest Limitations

- **Release Environment**: Verified on **Windows 11 + Python 3.11.5**. Linux and macOS are explicitly **OUT OF SCOPE / UNVERIFIED** for the 1.0.0 release.
- **Static Analysis Boundaries**: Dynamic reflection (e.g. `getattr(obj, var)`) and dynamic string URL routes are classified as `unresolved` rather than guessing speculative dependencies.
- **Analysis-Only Scope**: TITAN recommends validation targets and calculates risk, but does not execute test suites or rewrite code automatically.

See the [Honest Limitations Document](file:///c:/Production%20level%20projects/TITAN/docs/reference/limitations.md).

---

## Documentation Navigation

Explore the complete TITAN documentation suite:

- **[Getting Started](file:///c:/Production%20level%20projects/TITAN/docs/getting-started/quickstart.md)**: Installation, Quickstart, Concepts, First Analysis
- **[User Guides](file:///c:/Production%20level%20projects/TITAN/docs/guides/analyzing-changes.md)**: Analyzing Changes, Impact, Validation, Explanation, Simulation, Planning
- **[Ecosystem Integrations](file:///c:/Production%20level%20projects/TITAN/docs/integrations/README.md)**: Claude Code, VS Code, GitHub Actions, CI Runner, Agent Protocol
- **[Technical Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/cli.md)**: CLI Commands, Python API, Risk Model, Exit Codes, Performance, Limitations
- **[Architecture Deep-Dive](file:///c:/Production%20level%20projects/TITAN/docs/architecture/overview.md)**: Overview, Fact Schema, Extractors, Datalog, Graphs, Storage
- **[Security & Privacy](file:///c:/Production%20level%20projects/TITAN/docs/security/security-model.md)**: Security Model, Threat Model, Read-Only Guarantees
- **[Development & Release](file:///c:/Production%20level%20projects/TITAN/docs/development/development-setup.md)**: Setup, Testing, Release Process, Contributing, Release Notes

---

## License

TITAN is licensed under the [MIT License](file:///c:/Production%20level%20projects/TITAN/LICENSE).
