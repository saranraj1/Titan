# TITAN Documentation System

Welcome to the documentation system for **TITAN 1.0.0**, the offline, evidence-backed code intelligence system for multi-language repositories.

---

## 🧭 Documentation by Role

Choose your path based on what you are doing today:

### 👤 New Users & Evaluators
- **[5-Minute Quickstart](./getting-started/quickstart.md)**: Install TITAN, index a codebase, and run impact analysis in under 5 minutes.
- **[Installation Guide](./getting-started/installation.md)**: Windows 11 prerequisites, virtual environment creation, and wheel installation.
- **[Your First Analysis](./getting-started/first-analysis.md)**: Step-by-step walkthrough of analyzing a repository.
- **[Troubleshooting](./getting-started/troubleshooting.md)**: Solutions for common exit codes, missing indexes, and ledger recovery.
- **[Core Concepts](./getting-started/concepts.md)**: Fact extraction, Datalog rules, static vs historical channels, risk scoring, and proof trees.

### 💻 Everyday Developers & Reviewers
- **[Analyzing Code Changes](./guides/analyzing-changes.md)**: Evaluating active pull requests and working-tree edits.
- **[Impact Analysis](./guides/impact-analysis.md)**: Predicting blast radiuses before modifying code (`titan impact`).
- **[Diff Risk Scoring](./guides/diff-risk.md)**: Interpreting `LOW`, `MEDIUM`, and `HIGH` change risk scores (`titan diff`).
- **[Validation Targets](./guides/validation-targets.md)**: Selecting prioritized test files for validation (`titan validate`).
- **[Architecture Exploration](./guides/architecture-exploration.md)**: Explaining symbol roles and proof trees (`titan explain`).
- **[Debugging Proof Trees](./guides/debugging.md)**: Debugging unexpected dead code or impact results via `titan why`.
- **[CLI Reference](./reference/cli.md)**: Complete syntax, options, and exit codes for all 15 CLI commands.
- **[Python API Reference](./reference/python-api.md)**: Public `Titan` facade and query API.

### 🛠 Contributors & Maintainers
- **[Contributor Development Guide](./contributing/development.md)**: Local environment setup, editable install, and workflow.
- **[Testing Guidelines & Manual](./contributing/testing.md)**: Running pytest, test directory layout, and *"Which test to run when changing X"*.
- **[Architecture Guidelines](./contributing/architecture-guidelines.md)**: Core freeze policy, import boundaries, and layering invariants.
- **[Adding Language Support](./contributing/adding-language-support.md)**: Complete implementation guide for new language AST extractors.
- **[Adding a CLI Command](./contributing/adding-cli-command.md)**: Adding subcommands, options, and output formatters.
- **[Evolving Agent Protocols](./contributing/changing-agent-protocol.md)**: Extending `AgentAnalysisRequest` with backward compatibility.
- **[Developing the VS Code Extension](./contributing/working-on-vscode.md)**: Compiling, bundling, and packaging the VSIX.
- **[Working on Integrations](./contributing/working-on-integrations.md)**: Local CI runner and GitHub Actions development.
- **[Release Checklist & Runbook](./contributing/release-checklist.md)**: Pre-release verification gates and packaging commands.

### 🤖 AI Agent Developers
- **[Agent Protocol Specification](./reference/agent-protocol.md)**: Strongly-typed JSON request/response specification.
- **[Agent Adapters Guide](./integrations/agent-adapters.md)**: Integrating custom agent frameworks (Claude Code, Cursor, Codex, CrewAI).
- **[Claude Code Integration](./integrations/claude-code.md)**: Native Claude Code Skill (`skills/titan/SKILL.md`).
- **[Output Schema Reference](./reference/output-schema.md)**: Machine-readable JSON envelope schema.

### 🔌 DevOps & CI Engineers
- **[CI Workflows Guide](./guides/ci-workflows.md)**: Enforcing change risk gates in continuous integration.
- **[GitHub Actions Integration](./integrations/github-actions.md)**: Using the TITAN composite action (`integrations/ci/action.yml`).
- **[Local CI Runner](./integrations/git-ci.md)**: Running risk evaluation in pre-push git hooks via `integrations/ci/titan_ci.py`.

### 🔒 Security Reviewers
- **[Security Model](./security/security-model.md)**: Read-only query execution, in-process isolation, zero network telemetry.
- **[Privacy Model](./security/privacy.md)**: Local-first data guarantees, zero source code uploads.
- **[Threat Model](./security/threat-model.md)**: Analysis of malformed inputs, hostile repositories, and loopback constraints.

---

## 📚 Architectural Deep-Dive

- **[System Architecture Overview](./architecture/overview.md)**: End-to-end dataflow from source text to proof trees.
- **[Indexing Pipeline](./architecture/indexing-pipeline.md)**: Ingestion, AST extraction, and Merkle root verification.
- **[Universal Fact Schema](./architecture/fact-schema.md)**: Formal specification of all 18 base syntactic predicates.
- **[Dependency Graph](./architecture/dependency-graph.md)**: Static call edges, import channels, and Git co-change coupling.
- **[Datalog Engine](./architecture/datalog-engine.md)**: 35-strata incremental Datalog reasoner.
- **[Provenance Proof Trees](./architecture/provenance.md)**: Step-by-step derivation trees for every query fact.
- **[Immutable Storage](./architecture/storage.md)**: Binary frame ledger, string interner, and crash-recovery store.

---

## 🌐 Supported Languages

- **[Supported Languages Overview](./supported-languages/README.md)**: Language capabilities and coverage matrix.
- **[Python Support](./supported-languages/python.md)**: Python AST extraction, relative imports, dunder methods.
- **[JavaScript Support](./supported-languages/javascript.md)**: CommonJS, ES modules, dynamic imports, prototype methods.
- **[TypeScript Support](./supported-languages/typescript.md)**: TypeScript AST, path aliases, type-only imports, interfaces.
- **[TSX Support](./supported-languages/tsx.md)**: React components, JSX elements, event handlers.
