# 5-Minute Quickstart Guide

This guide walks you through installing TITAN, indexing a repository, and running impact analysis, diff risk calculations, and validation target selection in under 5 minutes.

---

## Step 1: Install TITAN

Requires **Python 3.11+** and **Git** on Windows 11.

```powershell
cd C:\path\to\TITAN
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

Verify installation:

```powershell
titan --version
# Expected output: titan 1.0.0
```

---

## Step 2: Open and Index a Repository

Navigate to any Git repository containing Python, JavaScript, TypeScript, or TSX files:

```powershell
cd C:\path\to\your\project
titan index
```

Output:

```text
[TITAN Indexing Complete]
  Repository: C:\path\to\your\project
  Files Scanned: 42
  Base Facts Extracted: 3,450
  Derived Facts Evaluated: 6,120
  Index Store: .titan (48 KB)
  Indexing Time: 0.18s
```

---

## Step 3: Check Coverage

Verify extraction completeness:

```powershell
titan coverage
```

---

## Step 4: Analyze Pre-Edit Impact

Before modifying a file, predict downstream impact radiuses:

```powershell
titan impact src/app.py --why
```

---

## Step 5: Analyze Working-Tree Diff Risk

After modifying files, evaluate change risk:

```powershell
titan diff
```

---

## Step 6: Get Recommended Test Validation Targets

Get the exact target test files to execute:

```powershell
titan validate
```

---

## Next Steps

- Read **[Installation Guide](./installation.md)**.
- Explore **[Core Concepts](./concepts.md)**.
- Read **[Your First Analysis](./first-analysis.md)**.
