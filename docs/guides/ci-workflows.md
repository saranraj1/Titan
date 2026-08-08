# Guide: CI Workflows & Automation

Integrating TITAN into pre-commit scripts, local CI runners, and GitHub Actions pipelines.

---

## Local CI Integration (`integrations/ci/titan_ci.py`)

```powershell
python integrations/ci/titan_ci.py --fail-on-risk HIGH
```

Generates:
- `titan-ci-report.json`
- `titan-pr-summary.md`

---

## GitHub Actions Workflow (`integrations/ci/action.yml`)

```yaml
uses: ./integrations/ci
with:
  python-version: '3.11'
  fail-on-risk: 'HIGH'
```

---

## Verification Status

- **Local CI Runner (`titan_ci.py`)**: `VERIFIED`
- **GitHub Action Package (`action.yml`)**: `PACKAGE VERIFIED`
- **Remote GitHub Actions Cloud Execution**: `ENVIRONMENT UNVERIFIED`

---

## Next Steps

- Explore **[CLI Reference](../reference/cli.md)**.
- Read **[GitHub Actions Integration Guide](../integrations/github-actions.md)**.
