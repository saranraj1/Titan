# Git / CI Runner Integration Guide

Using the standalone local CI runner `integrations/ci/titan_ci.py`.

---

## Command Invocation

```powershell
python integrations/ci/titan_ci.py --fail-on-risk HIGH
```

Generates:
- `titan-ci-report.json`
- `titan-pr-summary.md`

---

## Verification Status

- Local Execution: `VERIFIED`

---

## Next Steps

- Read **[Agent Adapters Guide](./agent-adapters.md)**.
