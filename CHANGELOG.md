# Changelog

All notable changes to TITAN are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.0.0] - 2026-08-08

### Added
- **TITAN Core 1.0.0**: Universal syntactic fact schema, AST extractors (Python, JS, TS, TSX), and Git co-change extractor.
- **Datalog Fixed-Point Engine**: 35-strata Datalog reasoner (`rules/core.dl`) with step-by-step derivation proof trees (`--why`).
- **Append-Only Fact Ledger**: Binary frame store with Merkle root checksum validation and automatic corruption repair (`titan doctor`).
- **Ecosystem Adapters**:
  - Claude Code Skill (`skills/titan/SKILL.md`)
  - VS Code Extension (`dist/titan-1.0.0.vsix`)
  - GitHub Actions Workflow (`integrations/ci/action.yml`)
  - Standalone Local CI Runner (`integrations/ci/titan_ci.py`)
  - Generic Agent Protocol (`titan.adapters.protocol`)
- **Comprehensive Documentation Suite**: Product-quality documentation tree under `docs/` covering installation, quickstarts, user guides, reference specifications, architecture deep-dives, and security models.
- **282-Test Regression Suite**: 282 passing unit, integration, adversarial, and adapter tests.
