# Your First Analysis

This document walks you through a real-world analysis scenario using TITAN on a sample repository.

---

## The Scenario

Imagine you are assigned to refactor a core module in a Python/TypeScript application (e.g., `src/auth/session.py`).

Before touching any code, you want to answer three critical questions:
1. **What breaks if I change `src/auth/session.py`?**
2. **What non-obvious files are historically co-changed with this module?**
3. **What tests do I need to run after editing?**

---

## Step 1: Initial Indexing

Run `titan index` from the repository root:

```powershell
titan index
```

TITAN parses the Python AST, extracts symbol imports and definitions, and scans your Git commit history for co-change frequencies.

---

## Step 2: Check Coverage

Verify extraction completeness:

```powershell
titan coverage --json
```

JSON Output:

```json
{
  "status": "success",
  "data": {
    "total_files": 38,
    "import_resolution_rate": 1.0,
    "unresolved": []
  }
}
```

An import resolution rate of 1.0 means TITAN resolved 100% of symbols and imports across your modules.

---

## Step 3: Run Pre-Change Impact Analysis

Query the impact radius for `src/auth/session.py`:

```powershell
titan impact src/auth/session.py
```

Output:

```text
[Impact Analysis: src/auth/session.py]
  Rank  Impacted File             Risk Score  Evidence Channels
  1     src/auth/middleware.py    0.8540      static, historical
  2     src/api/routes.py         0.6210      static
  3     src/telemetry/events.py   0.4500      historical
```

### Understanding the Evidence Channels

- **`src/auth/middleware.py`**: Surfaces via **`static`** (it imports `SessionManager` from `session.py`) and **`historical`** (they were committed together in 8 past pull requests).
- **`src/api/routes.py`**: Surfaces via **`static`** call graph edge.
- **`src/telemetry/events.py`**: Surfaces via **`historical`** co-change evidence **even though it has no static import edge to `session.py`**.

> [!IMPORTANT]
> The historical channel catches implicit temporal couplings (such as event logging or documentation updates) that AST parsers cannot see.

---

## Step 4: Request Derivation Proof (`--why`)

To inspect why `src/telemetry/events.py` was flagged:

```powershell
titan impact src/auth/session.py --why
```

Proof Tree Output:

```text
+ risk(src/telemetry/events.py, 0.4500)
  via: risk(F, G, R) :- cand(F, G), hist_r(F, G, H)...
  + cand(src/auth/session.py, src/telemetry/events.py)
    via: cand(F, G) :- co_changed(F, G, C), C >= 3.
    * co_changed(src/auth/session.py, src/telemetry/events.py, 8)
```

Every line with `*` is a raw fact extracted from disk or Git logs. Every line with `+` is a Datalog rule inference.

---

## Step 5: Make Your Code Changes

You edit `src/auth/session.py` to update session expiration handling.

---

## Step 6: Post-Change Risk & Validation Assessment

Run `titan diff` to analyze your uncommitted edits:

```powershell
titan diff
```

Output:

```text
[TITAN Change Diff & Risk Analysis]
  Risk Level: MEDIUM
  Changed Files:
    - src/auth/session.py
  Impacted Files (3):
    - src/auth/middleware.py
    - src/api/routes.py
    - src/telemetry/events.py
```

Run `titan validate` to get the list of test files to execute:

```powershell
titan validate
```

Output:

```text
[Recommended Validation Targets]
  1. tests/test_session.py (Unit test for modified file)
  2. tests/test_middleware.py (Direct dependent of modified file)
  3. tests/test_routes.py (Transitive dependent)
```

Execute your pytest or jest test suite focusing on these target files.

---

## Next Steps

- Explore **[Core Concepts](file:///c:/Production%20level%20projects/TITAN/docs/getting-started/concepts.md)** for detailed theory.
- Read **[Analyzing Code Changes](file:///c:/Production%20level%20projects/TITAN/docs/guides/analyzing-changes.md)** for advanced `titan diff` usage.
