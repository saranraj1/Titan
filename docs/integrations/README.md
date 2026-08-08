# TITAN Ecosystem Integrations

TITAN 1.0.0 provides a suite of ecosystem integrations designed to bring change-aware code intelligence directly into AI coding tools, IDEs, and CI/CD pipelines.

---

## Available Adapters & Integrations

| Integration | Location / Package | Target Environment | Documentation |
| :--- | :--- | :--- | :--- |
| **Claude Code Skill** | [`skills/titan/SKILL.md`](file:///c:/Production%20level%20projects/TITAN/skills/titan/SKILL.md) | Claude Code AI CLI | **[Claude Code Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/claude-code.md)** |
| **VS Code Extension** | [`dist/titan-1.0.0.vsix`](file:///c:/Production%20level%20projects/TITAN/dist/titan-1.0.0.vsix) | VS Code Desktop IDE | **[VS Code Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/vscode.md)** |
| **GitHub Actions** | [`integrations/ci/action.yml`](file:///c:/Production%20level%20projects/TITAN/integrations/ci/action.yml) | GitHub Actions CI/CD | **[GitHub Actions Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/github-actions.md)** |
| **Local CI Runner** | [`integrations/ci/titan_ci.py`](file:///c:/Production%20level%20projects/TITAN/integrations/ci/titan_ci.py) | Local/Custom CI Pipelines | **[CI Runner Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/ci.md)** |
| **Generic Agent Protocol** | `titan.adapters.protocol` | Custom AI Agent Platforms | **[Agent Protocol Spec](file:///c:/Production%20level%20projects/TITAN/docs/integrations/agent-protocol.md)** |

---

## Architectural Principle

All ecosystem adapters consume TITAN Core exclusively through documented, public contracts:
1. **CLI Commands** (`titan --json <command>`)
2. **Generic Agent Protocol JSON Payloads** (`AgentAnalysisRequest`, `AgentAnalysisResponse`)
3. **Public Python API Facade** (`Titan` class in `titan.query.api`)

No adapter imports internal core modules or relies on unstable implementation details.
