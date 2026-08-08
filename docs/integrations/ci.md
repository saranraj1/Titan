# CI Runner Integration Guide

The TITAN CI Runner [`integrations/ci/titan_ci.py`](file:///c:/Production%20level%20projects/TITAN/integrations/ci/titan_ci.py) is a standalone Python script designed for local CI workflows, custom Jenkins/GitLab runners, and pre-push Git hooks.

---

## Command Invocation

```powershell
python integrations/ci/titan_ci.py [--repo <path>] [--fail-on-risk LOW|MEDIUM|HIGH] [--json-out <path>] [--md-out <path>]
```

### Command Flags

- `--repo`: Target repository directory. (Default: current directory)
- `--fail-on-risk`: Exit with code `1` if calculated risk exceeds threshold (`LOW`, `MEDIUM`, `HIGH`).
- `--json-out`: Output path for JSON report. (Default: `titan-ci-report.json`)
- `--md-out`: Output path for PR Markdown summary. (Default: `titan-pr-summary.md`)

---

## Local Pipeline Example (PowerShell)

```powershell
cd C:\path\to\your\project
python "c:\Production level projects\TITAN\integrations\ci\titan_ci.py" --fail-on-risk HIGH
```

### Exit Codes

- `0`: Analysis completed successfully and risk level is within acceptable threshold.
- `1`: Risk level exceeded `--fail-on-risk` threshold, or execution failed due to invalid arguments.

---

## Generated Artifacts

### 1. `titan-ci-report.json`

```json
{
  "status": "success",
  "version": "1.0.0",
  "data": {
    "risk": "MEDIUM",
    "changed_files": ["src/app.py"],
    "impacted_files": ["src/api.py", "tests/test_api.py"],
    "recommended_targets": ["tests/test_api.py"]
  }
}
```

### 2. `titan-pr-summary.md`

```markdown
# TITAN Change Risk Assessment Report

- **Risk Level**: `MEDIUM`
- **Changed Files**: 1
- **Impacted Dependents**: 2
- **Recommended Validation Targets**: `tests/test_api.py`
```

---

## Next Steps

- Read **[Agent Protocol Specification](file:///c:/Production%20level%20projects/TITAN/docs/integrations/agent-protocol.md)**.
- Explore **[Technical Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/cli.md)**.
