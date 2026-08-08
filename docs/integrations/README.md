# Ecosystem Integrations Overview

TITAN provides adapters for AI coding agents, desktop IDEs, and CI pipelines.

---

## Available Adapters

- **[Claude Code Skill](./claude-code.md)**: Native skill for Claude Code AI CLI (`skills/titan/SKILL.md`).
- **[VS Code Extension](./vscode.md)**: VS Code VSIX extension (`dist/titan-1.0.0.vsix`).
- **[GitHub Actions](./github-actions.md)**: GitHub Actions PR analysis (`integrations/ci/action.yml`).
- **[Git / CI Runner](./git-ci.md)**: Standalone command-line runner (`integrations/ci/titan_ci.py`).
- **[Agent Adapters](./agent-adapters.md)**: Generic Agent Protocol integration (`titan.adapters.protocol`).

---

## Verification Status Matrix

| Adapter | Packaging Status | Runtime Verification Status |
| :--- | :---: | :---: |
| **Claude Code Skill** | `PACKAGE VERIFIED` | `ENVIRONMENT UNVERIFIED` |
| **VS Code Extension** | `PACKAGE VERIFIED` | `ENVIRONMENT UNVERIFIED` |
| **GitHub Actions** | `PACKAGE VERIFIED` | `ENVIRONMENT UNVERIFIED` |
| **Local CI Runner** | `VERIFIED` | `VERIFIED` |
| **Agent Protocol** | `VERIFIED` | `VERIFIED` |
