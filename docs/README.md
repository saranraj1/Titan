# TITAN Documentation System

Welcome to the official documentation for **TITAN 1.0.0**, the offline, change-aware code intelligence system.

---

## 🚀 Getting Started

New to TITAN? Start here to set up your environment and run your first codebase analysis.

- **[5-Minute Quickstart](./getting-started/quickstart.md)**: Indexing a repository, querying coverage, impact, diff, and validation targets.
- **[Installation Guide](./getting-started/installation.md)**: System requirements, Windows 11 setup, virtual environment, and wheel installation.
- **[Your First Analysis](./getting-started/first-analysis.md)**: Step-by-step walkthrough of analyzing a real codebase.
- **[Core Concepts](./getting-started/concepts.md)**: Fact extraction, Datalog rules, static vs historical channels, risk scoring, and proof trees.

---

## 📖 User Guides

Step-by-step guides for everyday developer tasks, refactoring, and PR reviews.

- **[Analyzing Code Changes](./guides/analyzing-changes.md)**: Evaluating active pull requests and working-tree edits.
- **[Impact Analysis](./guides/impact-analysis.md)**: Predicting blast radiuses before modifying code (`titan impact`).
- **[Diff Risk Scoring](./guides/diff-risk.md)**: Interpreting `LOW`, `MEDIUM`, and `HIGH` change risk scores (`titan diff`).
- **[Validation Targets](./guides/validation-targets.md)**: Selecting prioritized test files for validation (`titan validate`).
- **[Architecture Exploration](./guides/architecture-exploration.md)**: Explaining symbol roles and proof trees (`titan explain` / `titan why`).
- **[Working with Unresolved Analysis](./guides/working-with-unresolved-analysis.md)**: Handling dynamic reflection (`getattr`, dynamic `require`) and static analysis boundaries.
- **[CI Workflows](./guides/ci-workflows.md)**: Integrating TITAN into local scripts and continuous integration pipelines.

---

## 🛠 Technical Reference

Complete technical specifications, command surfaces, and API contracts.

- **[CLI Reference](./reference/cli.md)**: Complete syntax, options, exit codes, and examples for all 13 CLI commands.
- **[Configuration Reference](./reference/configuration.md)**: Environment variables, cache locations, and `.gitignore` integration.
- **[Python API Reference](./reference/python-api.md)**: Public `Titan` class facade and query API (`titan.query.api`).
- **[Agent Protocol Spec](./reference/agent-protocol.md)**: JSON request/response schema specifications (`AgentAnalysisRequest`, `AgentAnalysisResponse`).
- **[Output Schema Reference](./reference/output-schema.md)**: Machine-readable JSON output envelope formats.
- **[Exit Codes Reference](./reference/exit-codes.md)**: Exit codes (0, 1, 2, 3, 4, 5) and error handling semantics.

---

## 🔌 Ecosystem Integrations

Integrate TITAN directly into AI agent workflows, IDEs, and CI/CD automation.

- **[Ecosystem Overview](./integrations/README.md)**: Overview of all available ecosystem adapters.
- **[Claude Code Integration](./integrations/claude-code.md)**: Native Claude Code Skill (`skills/titan/SKILL.md`).
- **[VS Code Extension](./integrations/vscode.md)**: Installing and using the TITAN VS Code Extension (`dist/titan-1.0.0.vsix`).
- **[GitHub Actions Integration](./integrations/github-actions.md)**: Automated PR risk evaluation and Markdown reporting in GitHub Actions (`integrations/ci/action.yml`).
- **[Git / CI Runner](./integrations/git-ci.md)**: Local CI runner integration via `integrations/ci/titan_ci.py`.
- **[Agent Adapters](./integrations/agent-adapters.md)**: Generic Agent Protocol integration for custom AI platforms.

---

## 🏗 Architecture Deep-Dive

Technical architecture documents explaining how TITAN is constructed.

- **[System Architecture Overview](./architecture/overview.md)**: High-level architectural layers and data flow.
- **[Indexing Pipeline](./architecture/indexing-pipeline.md)**: AST parsing, Git log co-change extraction, and Merkle frame ingestion.
- **[Universal Fact Schema](./architecture/fact-schema.md)**: Syntactic base facts and derived Datalog relations.
- **[Dependency Graph Construction](./architecture/dependency-graph.md)**: Static call graphs and historical co-change matrix merging.
- **[Datalog Engine](./architecture/datalog-engine.md)**: Stratified fixed-point evaluation (`rules/core.dl`).
- **[Provenance & Derivation Trees](./architecture/provenance.md)**: Step-by-step rule derivation tracing and proof tree generation.
- **[Append-Only Storage](./architecture/storage.md)**: Frame store, checksum validation, SIGKILL crash resilience, and doctor repair.

---

## 🔒 Security & Privacy

Documentation on TITAN's security model, read-only guarantees, and privacy invariants.

- **[Security Model](./security/security-model.md)**: Local execution, subprocess isolation (`shell=False`), zero telemetry.
- **[Privacy Invariants](./security/privacy.md)**: 100% offline parsing, local LLM loopback enforcement, zero source code uploads.
- **[Threat Model](./security/threat-model.md)**: Malformed source code handling and static parser safety.

---

## 🌐 Supported Languages

Language extraction matrices, supported constructs, and limitations.

- **[Supported Languages Overview](./supported-languages/README.md)**: Language extraction summary.
- **[Python Support](./supported-languages/python.md)**: AST extraction, modules, functions, classes, type hints.
- **[JavaScript Support](./supported-languages/javascript.md)**: ES6+ modules, CommonJS `require()`, exports, callsites.
- **[TypeScript Support](./supported-languages/typescript.md)**: TypeScript interfaces, types, exports, and imports.
- **[TSX Support](./supported-languages/tsx.md)**: React TSX component boundaries and JSX elements.

---

## 📦 Release & Scope

- **[Release Process](./release/release-process.md)**: Wheel building, VSIX packaging, manifest reconciliation, and provenance locking.
- **[Version Compatibility Policy](./release/compatibility.md)**: SemVer guarantees and API stability contracts.
- **[Known Limitations](./release/known-limitations.md)**: Honest scope boundaries, dynamic reflection limits, and platform support status.

---

## 🤝 Contributing

- **[Development Setup](./contributing/development.md)**: Setting up a local development workspace on Windows 11.
- **[Testing Guidelines](./contributing/testing.md)**: Running the test suite (`pytest tests/`), regression benchmarks, and coverage requirements.
- **[Architecture Guidelines](./contributing/architecture-guidelines.md)**: Core freeze policy and adapter development rules.
- **[Adding Language Support](./contributing/adding-language-support.md)**: Guide for implementing new AST extractors.
