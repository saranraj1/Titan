# Storage & Crash Recovery Architecture

TITAN implements an append-only frame storage ledger in `src/titan/ledger/` for fact persistence.

---

## Append-Only Storage Model

The store located in `.titan/` persists facts across index segments:

```text
.titan/
├── manifest.json
└── segments/
    ├── frame_0001.bin
    └── frame_0002.bin
```

- **Frame Architecture**: Facts are packaged into binary frames. Each frame contains a magic header, payload size, SHA256 checksum, and binary-encoded fact tuples.
- **Append-Only Write Pattern**: New indexing runs append fresh frames to segment files. Existing bytes are never overwritten in place.

---

## SIGKILL & Power Failure Crash Resilience

Because writes are strictly append-only:
1. Interrupted indexing runs or `SIGKILL` signals can only corrupt the unwritten tail bytes of the final frame.
2. Previously committed frames remain fully intact and readable.

### Automatic Repair (`titan doctor`)

Running `titan doctor` scans segment files, verifies checksums for every frame, and automatically truncates incomplete or torn tail frames, restoring the store to a clean, consistent state.

---

## Next Steps

- Explore **[Security Model](file:///c:/Production%20level%20projects/TITAN/docs/security/security-model.md)**.
- Read **[Read-Only Guarantees](file:///c:/Production%20level%20projects/TITAN/docs/security/read-only-guarantees.md)**.
