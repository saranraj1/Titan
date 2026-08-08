# Guide: Analyzing Code Changes with `titan diff`

The primary workflow command in TITAN is `titan diff`. It analyzes modified code in your Git working tree or active pull request to calculate risk and predict downstream impact.

---

## What `titan diff` Does

When you run `titan diff`, TITAN executes the following steps:
1. Queries `git status` and `git diff` to identify modified, added, or deleted files in your workspace.
2. Cross-references changed files against the `.titan` fact index.
3. Evaluates Datalog impact rules to identify all direct and transitive dependents.
4. Combines static call-graph impact and historical co-change impact.
5. Computes an objective risk level (`LOW`, `MEDIUM`, or `HIGH`).

---

## Usage Syntax

```powershell
titan diff [--json]
```

---

## Human-Readable Output Example

```text
[TITAN Change Diff & Risk Analysis]
  Risk Level: MEDIUM
  Changed Files (2):
    - src/auth/session.py
    - src/auth/config.py

  Impacted Dependents (3):
    - src/auth/middleware.py (static, historical)
    - src/api/routes.py (static)
    - src/telemetry/events.py (historical)
```

---

## Machine-Readable JSON Output (`--json`)

```json
{
  "status": "success",
  "data": {
    "risk": "MEDIUM",
    "changed_files": [
      "src/auth/session.py",
      "src/auth/config.py"
    ],
    "impacted_files": [
      "src/auth/middleware.py",
      "src/api/routes.py",
      "src/telemetry/events.py"
    ],
    "channels": {
      "src/auth/middleware.py": ["static", "historical"],
      "src/api/routes.py": ["static"],
      "src/telemetry/events.py": ["historical"]
    }
  }
}
```

---

## How Risk Levels Are Interpreted

- **`LOW`**: Localized modifications (e.g. documentation edits, standalone utility bugfixes) with 0-2 impacted downstream files.
- **`MEDIUM`**: Standard feature edits or refactorings affecting 3-10 downstream modules.
- **`HIGH`**: Wide-reaching architectural modifications affecting >10 modules, core configuration entrypoints, or files involved in cyclic import loops.

---

## Typical Developer Workflows

### Workflow 1: Pre-Commit Check

Run `titan diff` before creating a git commit:

```powershell
titan diff
```

If risk is `HIGH`, run `titan validate` to verify affected test files before pushing.

### Workflow 2: Continuous Integration PR Gate

Run `titan_ci.py` in pull request builds:

```powershell
python integrations/ci/titan_ci.py --fail-on-risk HIGH
```

If the PR risk is `HIGH`, the command returns exit code `1`, preventing unsafe merges.

---

## Next Steps

- Learn about **[Understanding Impact Radiuses](file:///c:/Production%20level%20projects/TITAN/docs/guides/understanding-impact.md)**.
- Read about **[Validation Workflows](file:///c:/Production%20level%20projects/TITAN/docs/guides/validation-workflow.md)**.
