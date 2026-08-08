# Release & Provenance Process Guide

This document details the release process, artifact generation, release manifest reconciliation, and Git provenance locking for TITAN 1.0.0.

---

## Release Pipeline Overview

```text
1. Run Full Regression Suite (282/282 PASS)
                    ↓
2. Build Python Wheel (dist/titan-1.0.0-py3-none-any.whl)
                    ↓
3. Build VS Code Extension (dist/titan-1.0.0.vsix)
                    ↓
4. Calculate SHA256 Hashes for All Release Artifacts
                    ↓
5. Generate Two-Stage release-manifest.json
                    ↓
6. Commit Final Release State to Git
                    ↓
7. Tag Commit as v1.0.0
```

---

## Step 1: Rebuilding Release Artifacts

Run the build automation script:

```powershell
python scratch/finalize_provenance.py
```

This generates:
- `dist/titan-1.0.0-py3-none-any.whl`
- `dist/titan-1.0.0.vsix`
- `release-manifest.json`

---

## Step 2: Two-Stage Deterministic Provenance Model

Because storing a commit SHA inside a file tracked by that exact commit creates a self-reference paradox, TITAN uses a two-stage deterministic provenance model:

```json
{
  "provenance_model": "two-stage-deterministic",
  "release_commit_sha": "<final_git_commit_sha>",
  "manifest_source_commit_sha": "<source_commit_sha>",
  "release_tag": "v1.0.0"
}
```

- **`manifest_source_commit_sha`**: The source tree state from which release artifacts and test baselines were calculated.
- **`release_commit_sha`**: The final Git commit containing the updated release manifest.

---

## Step 3: Git Tagging Invariant

The release tag `v1.0.0` MUST match the final commit SHA:

```powershell
git rev-parse HEAD
# Output: 055bef384bff72b372733ae30833697fc695c5c0

git rev-parse "v1.0.0^{commit}"
# Output: 055bef384bff72b372733ae30833697fc695c5c0
```

---

## Next Steps

- Explore **[TITAN 1.0.0 Release Notes](file:///c:/Production%20level%20projects/TITAN/docs/release/1.0.0.md)**.
- Read **[Version Compatibility Policy](file:///c:/Production%20level%20projects/TITAN/docs/release/compatibility.md)**.
