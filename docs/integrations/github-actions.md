# GitHub Actions Integration Guide

Automating PR risk evaluation and summary generation in GitHub Actions.

---

## Action Definition

Action manifest: `integrations/ci/action.yml`.

---

## Inputs & Outputs

- Inputs: `python-version` (default: `"3.11"`), `fail-on-risk` (default: `"HIGH"`), `generate-summary` (default: `"true"`).
- Outputs: `risk`, `report-path`, `summary-path`.

---

## Verification Status

- Action Manifest: `PACKAGE VERIFIED`
- Remote GitHub Actions Cloud Runner: `ENVIRONMENT UNVERIFIED`

---

## Next Steps

- Read **[Git / CI Runner Guide](./git-ci.md)**.
- Read **[Agent Adapters Guide](./agent-adapters.md)**.
