# Release Process & Provenance Locking

Automated release pipeline, wheel building, VSIX creation, release manifest reconciliation, and Git tag provenance locking.

---

## Provenance Script

```powershell
python scratch/finalize_provenance.py
```

Generates `release-manifest.json` with artifact SHA256 digests.

---

## Next Steps

- Read **[Version Compatibility Policy](./compatibility.md)**.
- Read **[Known Limitations](./known-limitations.md)**.
