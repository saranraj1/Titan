# Guide: Local LLM Integration & GPU Acceleration

Comprehensive guide for configuring, running, and troubleshooting the local Large Language Model (LLM) backend in TITAN.

---

## Architectural Overview

TITAN uses a **local-first, process-isolated LLM architecture**.

```text
TITAN CLI / Query API (`titan explain`)
                   │
         urllib HTTP Loopback
                   │
    Local Ollama Server (`http://127.0.0.1:11434`)
                   │
     GPU Runtime (`llama-server.exe`)
                   │
     NVIDIA GPU VRAM (100% Offload)
```

### Safety & Privacy Invariants

1. **Loopback Only**: TITAN strictly enforces loopback hosts (`127.0.0.1`, `localhost`). External or remote URLs are rejected by `resolve_url()`.
2. **Zero Code Uploads**: 100% offline analysis. No source code or facts are sent to external cloud APIs.
3. **Evidence-Constrained Narration**: `narrate.guard` validates vocabulary against verified facts; unverifiable claims are removed sentence-by-sentence. Note that the guard validates vocabulary, not semantic relationship direction.

---

## Hardware & System Requirements (Windows 11)

- **GPU**: NVIDIA GeForce GTX/RTX GPU with CUDA support.
- **VRAM**: Minimum 4 GB VRAM (Recommended for 2B-7B quantized models).
- **Driver**: NVIDIA Display Driver 530+ / CUDA 12.0+.
- **RAM**: Minimum 8 GB System RAM.

---

## Environment & Configuration

Environment variables control device and model selection:

| Environment Variable | Default Value | Description |
| :--- | :--- | :--- |
| `TITAN_MODEL` | `qwen-lite:latest` | Target Ollama model tag |
| `TITAN_MODEL_URL` | `http://127.0.0.1:11434` | Local Ollama HTTP loopback endpoint |

---

## Setup & Execution Workflow

### 1. Install & Start Ollama

Download and install Ollama for Windows from [ollama.com](https://ollama.com).

Start the Ollama service:

```powershell
ollama serve
```

### 2. Pull Recommended Model

```powershell
ollama pull qwen-lite:latest
```

### 3. Verify GPU Offload (`ollama ps`)

Run a test query:

```powershell
titan explain src/titan/config.py
```

Verify GPU acceleration in another terminal:

```powershell
ollama ps
# Expected Processor: 100% GPU
```

Check VRAM allocation:

```powershell
nvidia-smi
# Expected VRAM Usage: ~2.5 GB - 3.8 GB
```

---

## Fallback & Diagnostics

### CPU Fallback

If an NVIDIA GPU is unavailable or VRAM is exhausted, Ollama automatically falls back to CPU execution (`PROCESSOR: 100% CPU`). TITAN will continue functioning with higher inference latency.

### Troubleshooting Non-Responsive Local Models

1. **Cold Start Latency**: On initial invocation, loading 2GB+ weights from disk into VRAM takes 30-45 seconds. Subsequent queries execute in 2-5 seconds.
2. **Verify Server Endpoint**: Test `http://127.0.0.1:11434/api/tags` in PowerShell or browser.
3. **Model Tag Mismatch**: Verify the model name in `ollama list` matches `TITAN_MODEL`.

---

## Next Steps

- Read **[Architecture Exploration Guide](./architecture-exploration.md)**.
- Read **[Security Model](../security/security-model.md)**.
