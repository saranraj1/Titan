# Contributor Development Guide

Comprehensive guide for setting up a local TITAN development environment on Windows 11, building artifacts, running audits, and contributing changes.

---

## Purpose

This guide provides the exact commands, workflow steps, and verification procedures required to develop, build, test, and package TITAN without guessing.

---

## Prerequisites

- **Operating System**: Windows 11 (64-bit).
- **Python**: Python 3.11.0 to 3.11.9.
- **Git**: Git for Windows 2.40+.
- **PowerShell**: PowerShell 5.1 or PowerShell 7+.
- **Node.js** (Optional, for VS Code extension): Node.js 18+ and `npm`.

---

## Step 1: Clone Repository & Create Virtual Environment

Open PowerShell:

```powershell
# 1. Clone the repository
git clone https://github.com/saranraj1/Titan.git
cd Titan

# 2. Create isolated Python 3.11 virtual environment
python -m venv .venv

# 3. Activate the virtual environment
.\.venv\Scripts\Activate.ps1

# 4. Verify active Python interpreter
which python
# Expected: ...\Titan\.venv\Scripts\python.exe
```

---

## Step 2: Install Development Dependencies & Editable Package

Install TITAN in editable mode with development dependencies:

```powershell
# Install editable package with test requirements
pip install -e .[dev]

# Verify CLI entrypoint resolves to development checkout
titan --version
# Expected: titan 1.0.0
```

---

## Step 3: Running the Full Test Suite

Run the full automated pytest suite:

```powershell
pytest -q
# Expected output:
# 290 passed, 283 subtests passed in ~90-120s
```

To run a specific test file:

```powershell
# Run local LLM integration tests
pytest tests/test_local_llm_integration.py -v

# Run TypeScript adversarial matrix
pytest tests/test_ts_adversarial.py -v

# Run packaging integrity tests
pytest tests/test_packaging_integrity.py -v
```

---

## Step 4: Packaging & Building Release Artifacts

TITAN produces three primary distributable artifacts:

### 1. Python Wheel (`.whl`)

```powershell
# Build wheel package using setuptools and build
python -m build --wheel --outdir dist

# Verify wheel archive contains packaged rules
python -c "
import zipfile
with zipfile.ZipFile('dist/titan-1.0.0-py3-none-any.whl') as z:
    assert 'titan/rules/core.dl' in z.namelist()
    print('Wheel package data verified: titan/rules/core.dl present!')
"
```

### 2. VS Code Extension (`.vsix`)

The VS Code extension lives in `integrations/vscode/`:

```powershell
cd integrations/vscode
npm install
npm run build
npx @vscode/vsce package --out ../../dist/titan-1.0.0.vsix
cd ../..
```

### 3. Claude Code Skill (`SKILL.md`)

The Claude Code agent skill lives in `skills/titan/SKILL.md`. It provides the prompt instructions for AI coding agents.

---

## Step 5: Clean Consumer Testing (Outside the Repository)

Before submitting any PR or creating a release, verify that the wheel works standalone in a separate clean environment without `PYTHONPATH`:

```powershell
# Run the automated consumer validation script
python scratch/test_package_outside.py
# Expected output: ALL CLEAN WHEEL CONSUMER CLI COMMANDS PASSED!
```

---

## Repository File Organization

| Path | Purpose | Modification Policy |
| :--- | :--- | :--- |
| `src/titan/` | Core analysis engine and CLI entrypoint | **Frozen for 1.0.0** (Bug fixes only) |
| `rules/core.dl` | Canonical Datalog logic rules (35 strata) | **Frozen for 1.0.0** (Must match `src/titan/rules/core.dl`) |
| `tests/` | Automated unit, integration, and adversarial tests | Open for additions |
| `integrations/` | VS Code extension, GitHub Actions, CI runner | Open for enhancement |
| `skills/` | Claude Code agent instruction skills | Open for enhancement |
| `docs/` | Complete product documentation tree | Open for documentation updates |
| `scratch/` | Diagnostic scripts and audit test runners | Ignored in `.gitignore` |

---

## Git Workflow & Pull Request Submissions

1. Ensure the working tree is clean: `git status`.
2. Run the complete test suite: `pytest -q`.
3. Verify documentation links and accuracy.
4. Stage changes: `git add <files>`.
5. Commit with semantic message: `git commit -m "feat(integrations): add new agent protocol endpoint"`.
6. Push to your branch and open a Pull Request.
