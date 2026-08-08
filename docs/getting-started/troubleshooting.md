# Getting Started: Troubleshooting Common Issues

Step-by-step diagnostic procedures and solutions for common setup, indexing, and CLI issues in TITAN.

---

## 1. Exit Code 2: "No Index Found"

### Symptom:
Running any query command (`titan impact`, `titan diff`, `titan hotspots`) returns:
```text
Error: No index found. Run 'titan index' first.
Exit code: 2
```

### Cause:
The `.titan/` fact store has not been created in the target repository directory.

### Solution:
1. Navigate to the repository root directory:
   ```powershell
   cd C:\path\to\your\project
   ```
2. Run the indexer:
   ```powershell
   titan index
   ```
3. Verify store generation:
   ```powershell
   titan doctor
   # Output: store: OK, segments: 1
   ```

---

## 2. Exit Code 3 or 4: Ledger Corruption Detected

### Symptom:
Running `titan doctor` reports torn tail frames or CRC32 checksum mismatch:
```text
Exit code: 3 (Recovered) or 4 (Corrupt)
```

### Cause:
A system crash, power loss, or abrupt termination during indexing interrupted write operations to `.titan/ledger/`.

### Solution:
1. Run `titan doctor` to trigger automatic recovery of torn tail frames:
   ```powershell
   titan doctor
   ```
2. If unrecoverable (Exit 4), force a fresh re-index:
   ```powershell
   titan index --rebuild
   ```

---

## 3. Exit Code 6: Local Model Unavailable / Ollama Unreachable

### Symptom:
Running `titan explain` or `titan doctor --model` fails with:
```text
Error: Could not connect to local model backend on 127.0.0.1:11434
Exit code: 6
```

### Cause:
Ollama service is not running or the required model (`qwen-lite:latest`) has not been pulled.

### Solution:
1. Start Ollama in a separate terminal:
   ```powershell
   ollama serve
   ```
2. Pull the model weights:
   ```powershell
   ollama pull qwen-lite:latest
   ```
3. Test connection:
   ```powershell
   titan doctor --model
   ```

---

## 4. Subprocess / Path Resolution on Windows

### Symptom:
Module imports or file references fail to resolve when relative paths have backslashes (`\`).

### Cause:
TITAN internally standardizes all file identifiers and Git paths using forward slashes (`/`) for cross-platform deterministic hashing.

### Solution:
Always pass paths using forward slashes or standard relative paths:
```powershell
titan impact src/titan/config.py
```
