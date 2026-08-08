# Changelog

All notable changes to TITAN are documented in this file.

---

## [1.0.0] - 2026-08-08

### Added
- **TITAN Core 1.0.0**: Universal fact schema, AST extractors (Python, JS, TS, TSX), and Git co-change extractor.
- **Datalog Logic Engine**: 35-strata Datalog reasoner (`rules/core.dl`) with derivation proof trees (`--why`).
- **Append-Only Fact Store**: Binary frame store with Merkle root checksum validation and automatic corruption repair (`titan doctor`).
- **Ecosystem Adapters**:
  - Claude Code Skill (`skills/titan/SKILL.md`)
  - VS Code Extension (`dist/titan-1.0.0.vsix`)
  - GitHub Actions Workflow (`integrations/ci/action.yml`)
  - Local CI Runner (`integrations/ci/titan_ci.py`)
  - Generic Agent Protocol (`titan.adapters.protocol`)
- **Documentation System**: Production productization docs system matching the exact `docs/` architecture tree.
- **291-Test Regression Suite**: 291 passing unit, integration, adversarial, packaging, and adapter tests.


