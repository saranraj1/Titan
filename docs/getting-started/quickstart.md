# 5-Minute Quickstart Guide

This guide walks you through indexing a Git repository and executing key analysis commands in under 5 minutes.

---

## Step 1: Open Your Repository in PowerShell

Navigate to any Git repository containing Python, JavaScript, TypeScript, or TSX files:

```powershell
cd C:\path\to\your\project
```

Ensure the directory is a Git repository (`git status` works).

---

## Step 2: Index the Repository

Run `titan index` to scan source files, extract language AST facts, and extract Git co-change history:

```powershell
titan index
```

Example Output:

```text
[TITAN Indexing Complete]
  Repository: C:\path\to\your\project
  Files Scanned: 42
  Base Facts Extracted: 3,450
  Derived Facts Evaluated: 6,120
  Index Store: .titan (48 KB)
  Indexing Time: 0.18s
```

The index is stored locally inside `.titan/`.

---

## Step 3: Check Extraction Coverage

Verify how much of your codebase TITAN understood:

```powershell
titan coverage
```

Example Output:

```text
[TITAN Coverage Report]
  Total Files: 42
  Total Symbols: 312
  Import Resolution Rate: 1.0000 (100.0%)
  Unresolved References: 0
  Coverage Health: EXCELLENT
```

> [!TIP]
> Always check `titan coverage` first. High coverage ensures reliable impact analysis and diff risk calculations.

---

## Step 4: Inspect Dependency Graph

View dependency edges for a specific file:

```powershell
titan graph src/app.py
```

Example Output:

```text
[Dependency Edges for src/app.py]
  <- Imported By: src/api.py (static_import)
  <- Imported By: tests/test_api.py (static_import)
  <-> Historical Co-Change: src/config.py (co_change_count: 5)
```

---

## Step 5: Analyze Impact Before Editing

Before modifying a file, predict what modules will be affected:

```powershell
titan impact src/app.py
```

Example Output:

```text
[Impact Analysis: src/app.py]
  Rank  Impacted File        Risk Score  Evidence Channels
  1     src/api.py           0.8250      static, historical
  2     tests/test_api.py    0.7420      static, historical
  3     src/config.py        0.4100      historical
```

To see the exact Datalog proof tree explaining why `src/api.py` is impacted, append `--why`:

```powershell
titan impact src/app.py --why
```

---

## Step 6: Evaluate Active Changes with `titan diff`

Make an edit to a file or stage changes in Git, then run `titan diff` to evaluate change risk:

```powershell
titan diff
```

Example Output:

```text
[TITAN Change Diff & Risk Analysis]
  Risk Level: MEDIUM
  Changed Files (1):
    - src/app.py
  Impacted Dependents (2):
    - src/api.py
    - tests/test_api.py
```

---

## Step 7: Get Recommended Test Validation Targets

Find out which test files you need to run to validate your modifications:

```powershell
titan validate
```

Example Output:

```text
[Recommended Validation Targets]
  Priority 1 [HIGH]: tests/test_api.py (Direct dependent of modified src/app.py)
  Priority 2 [MEDIUM]: tests/test_app.py (Direct unit test for src/app.py)
```

---

## What's Next?

- Read **[Your First Analysis Guide](file:///c:/Production%20level%20projects/TITAN/docs/getting-started/first-analysis.md)** for a deep-dive walkthrough.
- Learn about **[Core Concepts](file:///c:/Production%20level%20projects/TITAN/docs/getting-started/concepts.md)**.
- Explore **[Ecosystem Integrations](file:///c:/Production%20level%20projects/TITAN/docs/integrations/README.md)** (Claude Code, VS Code, GitHub Actions).
