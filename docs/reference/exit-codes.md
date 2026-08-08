# Exit Codes Reference

Standard deterministic exit codes emitted by the TITAN CLI.

---

## Exit Codes Table

| Code | Status | Meaning |
| :---: | :--- | :--- |
| **`0`** | `SUCCESS` | Operation completed cleanly; risk within threshold |
| **`1`** | `USAGE_ERROR` / `RISK_FAIL` | Invalid arguments or risk exceeded `--fail-on-risk` threshold |
| **`2`** | `NO_INDEX` | Missing `.titan` index store (Run `titan index` first) |
| **`3`** | `CORRUPTION_REPAIRED` | Store corruption detected and repaired by `titan doctor` |
| **`4`** | `UNRECOVERABLE` | Index store unrecoverably corrupted |
| **`5`** | `NO_RESULTS` | Query executed successfully but found 0 matching items |

---

## Next Steps

- Explore **[Ecosystem Integrations Overview](../integrations/README.md)**.
