# TITAN Code Intelligence - VS Code Extension

Offline, deterministic, read-only code intelligence for Visual Studio Code.

Powered by **TITAN 1.0.0 Core**.

## Features

- **Sidebar Explorer**: Dedicated TITAN panel in VS Code activity bar.
- **Repository Risk & Impact**: Analyze working tree or Git commit risk ratings (`LOW`, `MEDIUM`, `HIGH`).
- **Validation Targets**: Recommendations for connected test files and affected modules before running tests or opening PRs.
- **Impact & Blast Radius Inspection**: Inspect direct and transitive dependents of any symbol or file.
- **Architectural Explanations**: Inspect dependency role and provenance trees.
- **Editor Context Menu & Command Palette**: Quick actions directly from editor context menu.
- **Source Navigation**: Click any validation target or impact result to navigate directly to that source file and line.

## Prerequisites

- Python 3.11+ with TITAN 1.0.0 installed (`pip install titan`).
- Workspace indexed with `titan index`.

## Extension Settings

- `titan.pythonPath`: Path to Python executable (default: `python`).
- `titan.autoAnalyzeOnSave`: Automatically run validation when files are saved (default: `false`).

## Extension Commands

- `TITAN: Analyze Changes` (`titan.analyzeChanges`)
- `TITAN: Validate Changes` (`titan.validateChanges`)
- `TITAN: Explain Symbol / File` (`titan.explainSymbol`)
- `TITAN: Show Impact & Blast Radius` (`titan.showImpact`)
- `TITAN: Refresh Index & View` (`titan.refresh`)

## Security & Privacy

- **100% Offline**: Zero cloud network calls, zero remote telemetry, zero source uploads.
- **Read-Only**: Query commands (`diff`, `validate`, `impact`, `explain`) NEVER modify source files or store index data.
- **Static Analysis Only**: Target application source code is never executed.
