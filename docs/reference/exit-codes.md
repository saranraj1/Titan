# Exit Codes Reference

TITAN CLI commands emit standard deterministic exit codes to facilitate integration into automated build scripts and CI/CD pipelines.

---

## Standard Exit Codes Table

| Exit Code | Classification | Meaning | Remediation |
| :---: | :--- | :--- | :--- |
| **`0`** | `SUCCESS` | Operation completed cleanly; risk within threshold | No action required |
| **`1`** | `USAGE_ERROR` / `RISK_FAIL` | Invalid CLI arguments, or diff risk exceeded `--fail-on-risk` threshold | Check CLI arguments or review high-risk changes |
| **`2`** | `NO_INDEX` | Command requested index data, but `.titan` store is missing | Run `titan index` first |
| **`3`** | `CORRUPTION_REPAIRED` | Store corruption detected and repaired by `titan doctor` | Re-run query command |
| **`4`** | `UNRECOVERABLE` | Index store unrecoverably corrupted | Delete `.titan` folder and run `titan index` |
| **`5`** | `NO_RESULTS` | Query executed successfully but found 0 matching results | Verify path or target symbol |

---

## Scripting Usage Example (PowerShell)

```powershell
titan diff
switch ($LASTEXITCODE) {
    0 { Write-Host "Changes evaluated: Low/Medium Risk" }
    1 { Write-Error "High Risk Changes Detected or Usage Error!"; exit 1 }
    2 { Write-Host "Index missing, running titan index..."; titan index }
    Default { Write-Error "TITAN Error Code: $LASTEXITCODE"; exit $LASTEXITCODE }
}
```

---

## Next Steps

- Read **[Risk Model Specification](file:///c:/Production%20level%20projects/TITAN/docs/reference/risk-model.md)**.
- Explore **[Performance Benchmarks](file:///c:/Production%20level%20projects/TITAN/docs/reference/performance.md)**.
