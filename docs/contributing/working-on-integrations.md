# Guide: Working on CI & Ecosystem Integrations

Developer guide for modifying and verifying GitHub Actions, local CI runners, and adapter hooks in `integrations/`.

---

## 1. Local CI Runner (`integrations/ci/titan_ci.py`)

The local CI runner allows development teams to enforce diff risk thresholds and run targeted validation tests in local shell scripts or pre-push hooks without requiring remote cloud services.

### Testing the CI Runner Locally:

```powershell
# Run CI runner against the working tree with MEDIUM threshold
python integrations/ci/titan_ci.py --max-risk MEDIUM --json-out scratch/ci_report.json
```

### Exit Codes:
- `0`: Diff risk is within acceptable thresholds.
- `1`: Diff risk exceeds the configured `--max-risk` threshold (e.g. `HIGH` risk on `MEDIUM` threshold).

---

## 2. GitHub Actions Integration (`integrations/ci/action.yml`)

The GitHub Action packages TITAN into a reusable composite action.

### Action Syntax:

```yaml
name: "TITAN Code Intelligence Gate"
uses: saranraj1/Titan/integrations/ci@v1.0.0
with:
  max_risk: "MEDIUM"
  fail_on_high_risk: "true"
```

### Verification:

Run the automated CI integration test suite:

```powershell
pytest tests/test_ci.py -v
```
