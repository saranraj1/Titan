# Guide: Working with Large Repositories

TITAN is designed to scale efficiently to multi-thousand file repositories (~100,000+ LOC) on standard Windows 11 developer hardware. This guide details performance characteristics, storage behavior, and optimization strategies for large codebases.

---

## Benchmark Performance Summary

Audited performance metrics on a synthetic 1,000-file, 100,000 LOC multi-language repository:

- **Cold Indexing Time**: `14.55 seconds`
- **Warm Incremental Re-Index**: `0.0035 seconds`
- **Query Evaluation Latency**: `< 0.005 seconds` (< 5ms)
- **Peak Memory (RSS)**: `43.3 MB` (budget: < 700 MB)
- **On-Disk Store Size**: `~48 KB` per 3,000 facts

---

## 1. Incremental Re-Indexing

After initial indexing with `titan index`, TITAN tracks file modification timestamps and SHA256 content hashes.

Subsequent runs of `titan index` check file hashes in milliseconds and skip parsing unchanged files, completing warm re-index operations in **< 5ms**.

---

## 2. Store Management (`.titan/`)

Fact ledgers are stored inside `.titan/` in your repository root.

- **Append-Only Architecture**: All write operations append frames to segment files. Existing frame data is never mutated.
- **Index Cleanup**: The `.titan` folder is completely self-contained and safe to add to `.gitignore`.
- **Integrity Checks & Repair**: If a system power failure or hard termination occurs during indexing, run `titan doctor` to verify frame hashes and automatically truncate incomplete tail frames.

```powershell
titan doctor
```

---

## 3. Large Repo Best Practices

1. **Add `.titan` to `.gitignore`**:
   ```gitignore
   .titan/
   ```
2. **Exclude Third-Party / Vendor Packages**:
   Ensure virtual environment directories (`.venv/`, `node_modules/`, `dist/`, `build/`) are excluded or in `.gitignore`. TITAN automatically respects `.gitignore` rules during file tree walking.
3. **Check Resolution Health Early**:
   Run `titan coverage` after cold indexing to ensure key third-party packages or intra-repo paths are properly resolved.

---

## Next Steps

- Explore **[Ecosystem Integrations Overview](file:///c:/Production%20level%20projects/TITAN/docs/integrations/README.md)**.
- Read **[CLI Technical Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/cli.md)**.
