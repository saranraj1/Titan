# TITAN Documentation Index

Welcome to the official documentation for **TITAN 1.0.0**, the offline, change-aware code intelligence system.

---

## 🚀 Getting Started

If you are new to TITAN, start here to set up your environment and run your first analysis.

- **[Installation Guide](file:///c:/Production%20level%20projects/TITAN/docs/getting-started/installation.md)**: System requirements, Windows 11 setup, virtual environment, and wheel installation.
- **[5-Minute Quickstart](file:///c:/Production%20level%20projects/TITAN/docs/getting-started/quickstart.md)**: Indexing your first repository, querying coverage, graph, impact, diff, and validation.
- **[Your First Analysis](file:///c:/Production%20level%20projects/TITAN/docs/getting-started/first-analysis.md)**: Detailed walkthrough of analyzing a real codebase.
- **[Core Concepts](file:///c:/Production%20level%20projects/TITAN/docs/getting-started/concepts.md)**: Fact extraction, Datalog rules, static vs historical channels, risk, and proof trees.

---

## 📖 User Guides

Step-by-step guides for everyday developer tasks and workflows.

- **[Analyzing Code Changes](file:///c:/Production%20level%20projects/TITAN/docs/guides/analyzing-changes.md)**: Using `titan diff` to analyze active pull requests and working-tree edits.
- **[Understanding Impact Radiuses](file:///c:/Production%20level%20projects/TITAN/docs/guides/understanding-impact.md)**: Deep dive into `titan impact` and proof tree inspection (`--why`).
- **[Targeted Validation Workflows](file:///c:/Production%20level%20projects/TITAN/docs/guides/validation-workflow.md)**: Using `titan validate` to select the exact tests required for validation.
- **[Explaining Code Architecture](file:///c:/Production%20level%20projects/TITAN/docs/guides/explaining-architecture.md)**: Using `titan explain` and `titan why` to understand symbol roles.
- **[Change Simulation](file:///c:/Production%20level%20projects/TITAN/docs/guides/change-simulation.md)**: Previewing hypothetical edits with `titan simulate` without modifying disk.
- **[Change Planning](file:///c:/Production%20level%20projects/TITAN/docs/guides/change-planning.md)**: Generating phased execution plans for complex refactoring with `titan plan`.
- **[Dependency & Structural Analysis](file:///c:/Production%20level%20projects/TITAN/docs/guides/dependency-analysis.md)**: Identifying cyclic imports (`titan cycles`), hotspots (`titan hotspots`), and dead code (`titan dead`).
- **[Working with Large Repositories](file:///c:/Production%20level%20projects/TITAN/docs/guides/working-with-large-repositories.md)**: Scaling TITAN to 100k+ LOC repositories on Windows 11.

---

## 🔌 Ecosystem Integrations

Integrate TITAN directly into your AI workflows, IDEs, and CI/CD pipelines.

- **[Ecosystem Overview](file:///c:/Production%20level%20projects/TITAN/docs/integrations/README.md)**: Overview of all available ecosystem adapters.
- **[Claude Code Integration](file:///c:/Production%20level%20projects/TITAN/docs/integrations/claude-code.md)**: Using the native TITAN Skill for AI coding agents (`skills/titan/SKILL.md`).
- **[VS Code Extension](file:///c:/Production%20level%20projects/TITAN/docs/integrations/vscode.md)**: Installing and using the TITAN VS Code Extension (`dist/titan-1.0.0.vsix`).
- **[GitHub Actions Integration](file:///c:/Production%20level%20projects/TITAN/docs/integrations/github-actions.md)**: Automated PR risk evaluation and Markdown reporting in GitHub Actions (`integrations/ci/action.yml`).
- **[CI Runner Reference](file:///c:/Production%20level%20projects/TITAN/docs/integrations/ci.md)**: Command-line CI integration via `integrations/ci/titan_ci.py`.
- **[Generic Agent Protocol](file:///c:/Production%20level%20projects/TITAN/docs/integrations/agent-protocol.md)**: Strongly-typed JSON protocol specification for custom agent platforms.

---

## 🛠 Technical Reference

Complete technical specifications and API contracts.

- **[CLI Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/cli.md)**: Syntax, arguments, options, JSON outputs, and exit codes for all 13 CLI commands.
- **[Python API Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/python-api.md)**: Public `Titan` class facade and query API (`titan.query.api`).
- **[Agent Protocol Specification](file:///c:/Production%20level%20projects/TITAN/docs/reference/agent-protocol.md)**: JSON request/response schema specifications.
- **[Configuration Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/configuration.md)**: Environment variables, default thresholds, and index storage locations.
- **[Exit Codes](file:///c:/Production%20level%20projects/TITAN/docs/reference/exit-codes.md)**: Standard exit codes (0, 1, 2, 3, 4, 5) and error handling semantics.
- **[Risk Model Specification](file:///c:/Production%20level%20projects/TITAN/docs/reference/risk-model.md)**: How static and historical evidence weights calculate LOW, MEDIUM, and HIGH risk.
- **[Performance Benchmarks](file:///c:/Production%20level%20projects/TITAN/docs/reference/performance.md)**: Measured indexing latency, query benchmarks, and memory usage budgets.
- **[Honest Limitations](file:///c:/Production%20level%20projects/TITAN/docs/reference/limitations.md)**: Explicit scope boundaries, dynamic reflection limits, and platform support guarantees.

---

## 🏗 Architecture Deep-Dive

Technical documents explaining how TITAN is constructed.

- **[System Architecture Overview](file:///c:/Production%20level%20projects/TITAN/docs/architecture/overview.md)**: High-level architectural layers and data flow.
- **[Universal Fact Schema](file:///c:/Production%20level%20projects/TITAN/docs/architecture/fact-model.md)**: Syntactic fact tuples and relational schema design.
- **[Language Extractors](file:///c:/Production%20level%20projects/TITAN/docs/architecture/extraction.md)**: Python AST, JavaScript, TypeScript, TSX, and Git co-change extractors.
- **[Datalog Engine](file:///c:/Production%20level%20projects/TITAN/docs/architecture/datalog.md)**: Datalog engine design, stratification, fixed-point evaluation (`rules/core.dl`).
- **[Dependency Graph Construction](file:///c:/Production%20level%20projects/TITAN/docs/architecture/dependency-graph.md)**: Static call graphs and historical co-change matrix merging.
- **[Provenance & Derivation Trees](file:///c:/Production%20level%20projects/TITAN/docs/architecture/provenance.md)**: Step-by-step rule derivation tracing and proof tree generation.
- **[Storage & Crash Recovery](file:///c:/Production%20level%20projects/TITAN/docs/architecture/storage.md)**: Append-only frame ledger, Merkle root checks, SIGKILL tolerance, and doctor repair.

---

## 🔒 Security & Privacy

Documentation on TITAN's security model, read-only guarantees, and privacy invariants.

- **[Security Model](file:///c:/Production%20level%20projects/TITAN/docs/security/security-model.md)**: Local execution, subprocess isolation, zero remote syscalls.
- **[Threat Model](file:///c:/Production%20level%20projects/TITAN/docs/security/threat-model.md)**: Malformed source code handling and static parser safety.
- **[Read-Only Invariants](file:///c:/Production%20level%20projects/TITAN/docs/security/read-only-guarantees.md)**: Empirical verification of zero source, Git, or store state mutations during query operations.

---

## 🛠 Development & Release

Information for contributors and maintainers.

- **[Development Setup](file:///c:/Production%20level%20projects/TITAN/docs/development/development-setup.md)**: Setting up a local development workspace on Windows 11.
- **[Testing Guidelines](file:///c:/Production%20level%20projects/TITAN/docs/development/testing.md)**: Running the test suite (`pytest tests/`), regression benchmarks, and test coverage requirements.
- **[Release Process](file:///c:/Production%20level%20projects/TITAN/docs/development/release-process.md)**: Wheel building, VSIX creation, manifest reconciliation, and Git provenance locking.
- **[Contributing Guide](file:///c:/Production%20level%20projects/TITAN/CONTRIBUTING.md)**: Core freeze policy, adapter development standards, and documentation guidelines.
- **[TITAN 1.0.0 Release Notes](file:///c:/Production%20level%20projects/TITAN/docs/release/1.0.0.md)**: Official release notes for TITAN 1.0.0 Core & Ecosystem.
- **[Version Compatibility Policy](file:///c:/Production%20level%20projects/TITAN/docs/release/compatibility.md)**: Versioning scheme, contract stability, and agent protocol compatibility guarantees.
