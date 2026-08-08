# Local Development Setup Guide

This document provides setup instructions for developing and testing TITAN on **Windows 11**.

---

## Workspace Setup

### Prerequisites

- **Windows 11** (64-bit)
- **Python 3.11.5+** (64-bit)
- **Git 2.30+**

### Step 1: Clone Repository

```powershell
cd "c:\Production level projects\TITAN"
```

### Step 2: Create Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Step 3: Install Workspace in Editable Mode

```powershell
pip install -e .
pip install pytest pytest-cov
```

---

## Directory Layout

```text
TITAN/
├── src/titan/             # Core engine implementation (FROZEN)
│   ├── extract/           # Language extractors (Python, JS, TS, TSX, Git)
│   ├── datalog/           # Datalog engine & proof tree generator
│   ├── ledger/            # Append-only frame store & Merkle integrity
│   ├── query/             # Query API functions (impact, diff, validate)
│   └── adapters/          # Ecosystem adapters (protocol, CLI)
├── rules/
│   └── core.dl            # Datalog analysis rules (FROZEN)
├── skills/
│   └── titan/SKILL.md     # Claude Code Skill definition
├── integrations/
│   ├── vscode/            # VS Code extension source
│   └── ci/                # GitHub Action definition & titan_ci.py
├── docs/                  # Documentation suite
├── tests/                 # 282 regression tests
└── release-manifest.json  # Release manifest & artifact SHA256 values
```

---

## Next Steps

- Read **[Testing Guidelines](file:///c:/Production%20level%20projects/TITAN/docs/development/testing.md)**.
- Explore **[Release Process](file:///c:/Production%20level%20projects/TITAN/docs/development/release-process.md)**.
