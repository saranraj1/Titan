# Claude Code Integration Guide

The TITAN Claude Code Skill enables AI coding agents to perform change-aware software development.

---

## Skill Location

The skill definition resides in `skills/titan/SKILL.md`.

---

## Agent Workflow

```text
UNDERSTAND
    ↓
titan impact / explain
    ↓
MODIFY
    ↓
titan diff
    ↓
titan validate
    ↓
RUN TESTS
```

---

## Next Steps

- Read **[VS Code Extension Guide](./vscode.md)**.
- Read **[GitHub Actions Guide](./github-actions.md)**.
