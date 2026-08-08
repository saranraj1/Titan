# Read-Only Invariant & Guarantees

TITAN enforces a strict read-only invariant for all query operations.

---

## Read-Only Verification Methodology

During forensic release auditing, read-only safety was verified by taking full SHA256 tree hashes of:
1. **Source Code Files**: `src/titan/`
2. **Git Metadata**: `.git/`
3. **Index Store Files**: `.titan/`

Executing the complete suite of query operations (`impact`, `diff`, `validate`, `explain`, `graph`, `cycles`, `hotspots`, `dead`, `coverage`):
- **Source Code Mutations**: `0` (Zero bytes modified)
- **Git Metadata Mutations**: `0` (Zero bytes modified)
- **Index Store Mutations**: `0` (Zero bytes modified)

---

## Mutating vs Read-Only Commands

| Command | Category | State Mutation |
| :--- | :--- | :---: |
| `titan index` | State Mutating | Writes updated facts to `.titan/` |
| `titan doctor` | Conditional Repair | Mutates `.titan/` only if torn frames are repaired |
| `titan coverage` | Read-Only | **Zero** |
| `titan graph` | Read-Only | **Zero** |
| `titan cycles` | Read-Only | **Zero** |
| `titan hotspots` | Read-Only | **Zero** |
| `titan dead` | Read-Only | **Zero** |
| `titan impact` | Read-Only | **Zero** |
| `titan explain` | Read-Only | **Zero** |
| `titan simulate` | Read-Only | **Zero** |
| `titan plan` | Read-Only | **Zero** |
| `titan diff` | Read-Only | **Zero** |
| `titan validate` | Read-Only | **Zero** |

---

## Next Steps

- Explore **[Development Setup](file:///c:/Production%20level%20projects/TITAN/docs/development/development-setup.md)**.
- Read **[Release Notes](file:///c:/Production%20level%20projects/TITAN/docs/release/1.0.0.md)**.
