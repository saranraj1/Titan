# VS Code Extension Guide

The TITAN VS Code Extension integrates change intelligence into VS Code, offering sidebar tree views and editor commands for impact analysis and validation.

---

## Installation

The compiled extension package is located in [`dist/titan-1.0.0.vsix`](file:///c:/Production%20level%20projects/TITAN/dist/titan-1.0.0.vsix).

### Install via VS Code GUI
1. Open VS Code.
2. Open the Extensions sidebar (`Ctrl+Shift+X`).
3. Click the `...` (Views and More Actions) menu in the top right of the Extensions panel.
4. Select **Install from VSIX...**
5. Select `dist/titan-1.0.0.vsix`.

### Install via Terminal
```powershell
code --install-extension dist/titan-1.0.0.vsix
```

---

## Features & Commands

### Command Palette Entries (`Ctrl+Shift+P`)

| Command Title | ID | Description |
| :--- | :--- | :--- |
| **TITAN: Analyze Changes** | `titan.analyzeChanges` | Evaluates working-tree diff risk (`LOW`/`MEDIUM`/`HIGH`) and updates status view |
| **TITAN: Validate Changes** | `titan.validateChanges` | Calculates recommended target test files and populates targets view |
| **TITAN: Explain Symbol** | `titan.explainSymbol` | Explains architectural role of the active file or selected symbol |
| **TITAN: Show Impact** | `titan.showImpact` | Ranks downstream files affected by modifying the active file |
| **TITAN: Refresh** | `titan.refresh` | Re-indexes repository and refreshes all tree views |

---

## Sidebar Tree Views

When activated, TITAN adds three tree views to the Activity Bar:

1. **TITAN Status View** (`titan-status-view`): Displays overall repository risk level, changed file count, and total impacted dependents.
2. **TITAN Targets View** (`titan-targets-view`): Lists prioritized target test files (`HIGH`, `MEDIUM`, `LOW`) recommended for validation.
3. **TITAN Impact View** (`titan-impact-view`): Displays affected downstream files for the currently selected active text editor file.

---

## Settings & Configuration

In VS Code Settings (`Ctrl+,`), search for `TITAN`:

- `titan.pythonPath`: Path to Python executable containing TITAN installation. (Default: `python`)
- `titan.autoAnalyzeOnSave`: Automatically run `titan diff` on file save. (Default: `false`)

---

## Next Steps

- Explore **[GitHub Actions Integration Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/github-actions.md)**.
- Read **[CI Runner Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/ci.md)**.
