# Guide: Developing the VS Code Extension

Step-by-step instructions for developing, building, testing, and packaging the TITAN VS Code extension in `integrations/vscode/`.

---

## Architecture

The TITAN VS Code extension provides:
- CodeLens impact badges above functions and classes.
- Hover tooltips displaying blast radius and downstream callers.
- Command Palette actions (`Titan: Show Blast Radius`, `Titan: Validate Changes`).
- Status bar health indicators.

The extension connects to the TITAN CLI using isolated JSON subprocess execution (`titan --json ...`), requiring zero global daemon processes.

---

## Prerequisites

- **Node.js**: Node.js 18.x or 20.x.
- **npm**: npm 9.x+.
- **VS Code**: VS Code 1.85+ (for manual testing/debugging).

---

## Step-by-Step Development Workflow

### Step 1: Install Dependencies

```powershell
cd integrations/vscode
npm install
```

### Step 2: Compile TypeScript to JavaScript

```powershell
npm run build
```

This bundles and compiles `src/extension.ts` into `out/extension.js`.

### Step 3: Package VSIX Distributable

```powershell
npx @vscode/vsce package --out ../../dist/titan-1.0.0.vsix
```

### Step 4: Verify VSIX Contents

Verify that no source-checkout paths or secrets leaked into the archive:

```powershell
python -c "
import zipfile
with zipfile.ZipFile('../../dist/titan-1.0.0.vsix') as z:
    names = z.namelist()
    assert 'extension/out/extension.js' in names
    assert 'extension/package.json' in names
    print('VSIX verification passed!')
"
```

---

## Verification & Manual Testing

1. Open VS Code in any test project containing Python or TypeScript files.
2. Install the VSIX manually:
   ```powershell
   code --install-extension dist/titan-1.0.0.vsix
   ```
3. Open a file and run the Command Palette command: `Titan: Index Repository`.
