# GitHub Actions Integration Guide

The TITAN GitHub Action enables pull request risk analysis, automated Markdown reporting, and policy enforcement directly within GitHub Actions pipelines.

---

## Action Definition

The action is defined in [`integrations/ci/action.yml`](file:///c:/Production%20level%20projects/TITAN/integrations/ci/action.yml).

### Supported Inputs

| Input | Description | Required | Default |
| :--- | :--- | :---: | :---: |
| `python-version` | Python version for TITAN execution | No | `"3.11"` |
| `fail-on-risk` | Risk threshold to trigger job failure (`LOW`, `MEDIUM`, `HIGH`, `NONE`) | No | `"HIGH"` |
| `generate-summary` | Generate GitHub PR step summary Markdown | No | `"true"` |

### Supported Outputs

| Output | Description |
| :--- | :--- |
| `risk` | Computed risk score level (`LOW`, `MEDIUM`, `HIGH`) |
| `report-path` | Path to generated JSON report (`titan-ci-report.json`) |
| `summary-path` | Path to generated Markdown summary (`titan-pr-summary.md`) |

---

## Example Workflow (`.github/workflows/titan.yml`)

```yaml
name: TITAN Code Intelligence

on:
  pull_request:
    branches: [ main, master ]

jobs:
  titan-analysis:
    runs-on: windows-latest

    steps:
      - name: Checkout Code
        uses: actions/checkout@v4
        with:
          fetch-depth: 0  # Required for Git co-change extraction

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Run TITAN CI Analysis
        uses: ./integrations/ci
        with:
          python-version: '3.11'
          fail-on-risk: 'HIGH'
          generate-summary: 'true'
```

---

## Behavior on Pull Requests

When a PR is pushed:
1. TITAN indexes repository code and commit history.
2. TITAN calculates diff impact against target base branch.
3. If `--fail-on-risk` is set to `HIGH` and PR risk is `HIGH`, the step exits with code `1`, blocking merge.
4. Generates a formatted PR Markdown summary (`titan-pr-summary.md`) suitable for posting as a PR comment or Step Summary.

---

## Next Steps

- Read **[CI Runner Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/ci.md)**.
- Explore **[Agent Protocol Specification](file:///c:/Production%20level%20projects/TITAN/docs/integrations/agent-protocol.md)**.
