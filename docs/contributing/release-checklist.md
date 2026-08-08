# Release Checklist & Verification Runbook

Mandatory pre-flight release checklist and validation runbook for TITAN maintainers.

---

## Pre-Release Gate Checklist

Before creating a release tag or building distribution artifacts, verify every item below:

### 1. Test Suite & Code Quality
- [ ] Working tree is clean (`git status`).
- [ ] Full test suite passes: `pytest -q` (**290 passed, 283 subtests passed, 0 failed, 0 skipped**).
- [ ] No warnings or deprecations reported during test execution.

### 2. Single-Source-of-Truth Rules Integrity
- [ ] SHA256 of `rules/core.dl` equals SHA256 of `src/titan/rules/core.dl`.
- [ ] Verified via `pytest tests/test_packaging_integrity.py -v`.

### 3. Distribution Artifacts Built & Audited
- [ ] Clean wheel built: `python -m build --wheel --outdir dist`.
- [ ] Wheel verified to contain `titan/rules/core.dl`.
- [ ] Clean consumer test passes outside repository: `python scratch/test_package_outside.py`.
- [ ] VS Code VSIX built: `integrations/vscode/` -> `dist/titan-1.0.0.vsix`.
- [ ] Claude Code skill verified: `skills/titan/SKILL.md`.

### 4. Release Manifest Synchronized
- [ ] `release-manifest.json` updated with exact artifact SHA256 hashes and byte sizes.
- [ ] `manifest_sha256` self-hash calculated and stored.

### 5. Documentation & Version Consistency
- [ ] Version in `pyproject.toml` matches `release-manifest.json` (`1.0.0`).
- [ ] Documentation links and badges reflect verified metrics.
- [ ] `CHANGELOG.md` updated with release notes.

---

## Release Build & Packaging Commands

```powershell
# 1. Build Wheel
python -m build --wheel --outdir dist

# 2. Build VS Code VSIX
cd integrations/vscode
npm run build
npx @vscode/vsce package --out ../../dist/titan-1.0.0.vsix
cd ../..

# 3. Verify Consumer Wheel Standalone
python scratch/test_package_outside.py

# 4. Run Full Regression
pytest -q
```
