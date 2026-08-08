# Claude Code Integration Guide

The TITAN Claude Code Skill enables AI coding agents to perform change-aware software development with objective risk analysis, proof derivation, and targeted test selection.

---

## Installation & Setup

The TITAN skill is defined in [`skills/titan/SKILL.md`](file:///c:/Production%20level%20projects/TITAN/skills/titan/SKILL.md).

To make the skill available to Claude Code or Antigravity agents, copy or link the skill folder into your agent's skill directory:

```powershell
# Copy skill into agent customization root
Copy-Item -Recurse -Force "c:\Production level projects\TITAN\skills\titan" "$env:USERPROFILE\.gemini\config\skills\titan"
```

---

## Recommended Agent Workflow

When invoked for software refactoring or feature implementation, agents follow this structured workflow:

```text
1. Understand (titan explain / titan graph)
              ↓
2. Predict Impact (titan impact <path>)
              ↓
3. Execute Edits (Source modifications)
              ↓
4. Evaluate Risk (titan diff)
              ↓
5. Select Tests (titan validate)
              ↓
6. Run Target Tests
```

---

## Command Instructions for Agents

### Phase 1: Context & Impact Assessment

Before modifying a file, the agent runs:

```powershell
titan impact <path> --json
```

If the file impact surfaces `HIGH` risk or cyclic dependencies, the agent uses `titan explain <path>` to understand structural constraints.

### Phase 2: Post-Edit Risk Assessment

After modifying files, the agent verifies working-tree diff risk:

```powershell
titan diff --json
```

If `risk` is `HIGH`, the agent inspects `impacted_files` to verify no unintended side effects were introduced.

### Phase 3: Targeted Validation Selection

The agent calls `titan validate --json` to obtain the exact target test files to execute:

```powershell
titan validate --json
```

The agent runs only the prioritized test files, speeding up validation cycles while ensuring full coverage of affected code.

---

## Safety & Boundaries

- **Analysis-Only**: The skill provides read-only analysis and validation recommendations. It does not rewrite code without agent logic.
- **Offline & Private**: All CLI calls execute locally on disk with zero network requests.
- **Honest Limitations**: If dynamic reflection is present, TITAN reports `unresolved`, alerting the agent to verify dynamic runtime paths manually.

---

## Next Steps

- Explore **[VS Code Extension Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/vscode.md)**.
- Read **[GitHub Actions Integration Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/github-actions.md)**.
