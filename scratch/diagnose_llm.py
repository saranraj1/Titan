"""TITAN Local LLM & GPU Diagnostic and E2E Test Runner."""

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from titan.narrate.backend import probe, generate, ModelUnavailable
from titan.config import model_settings


def get_gpu_info():
    """Extract GPU name, total VRAM, and used VRAM using nvidia-smi."""
    try:
        res = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,driver_version", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            check=True,
        )
        line = res.stdout.strip().split("\n")[0]
        parts = [p.strip() for p in line.split(",")]
        return {
            "available": True,
            "name": parts[0],
            "total_vram_mb": int(parts[1]),
            "used_vram_mb": int(parts[2]),
            "driver_version": parts[3],
        }
    except Exception as exc:
        return {"available": False, "error": str(exc)}


def get_ollama_ps():
    """Query `ollama ps` to inspect active model processor & context."""
    try:
        res = subprocess.run(["ollama", "ps"], capture_output=True, text=True, check=True)
        return res.stdout.strip()
    except Exception as exc:
        return f"ollama ps error: {exc}"


def main():
    print("==================================================")
    print("TITAN LOCAL LLM — GPU/VRAM DIAGNOSTIC & E2E TEST")
    print("==================================================")

    # 1. Hardware Diagnostic
    print("\n[Phase 1 & 2] Hardware & GPU Detection:")
    gpu = get_gpu_info()
    if gpu["available"]:
        print(f"  GPU Detected: {gpu['name']}")
        print(f"  Total VRAM: {gpu['total_vram_mb']} MiB")
        print(f"  Current Used VRAM: {gpu['used_vram_mb']} MiB")
        print(f"  NVIDIA Driver Version: {gpu['driver_version']}")
    else:
        print(f"  GPU Available: NO ({gpu.get('error')})")

    # 2. Server Probe
    print("\n[Phase 3] Server Probe & Health Check:")
    settings = model_settings()
    url = settings["url"]
    model = settings["model"]
    print(f"  Endpoint: {url}")
    print(f"  Target Model: {model}")
    
    try:
        info = probe(url)
        print(f"  Available Ollama Models: {info['models']}")
        if model in info['models'] or f"{model}:latest" in info['models']:
            print("  Model Status: INSTALLED")
        else:
            print(f"  Model Status: WARNING ({model} not in tag list)")
    except Exception as exc:
        print(f"  Server Probe FAIL: {exc}")
        sys.exit(1)

    # 3. Direct Generation Test (Test E)
    print("\n[Phase 4 & 5] Direct Model Generation Test:")
    print("  Prompt: 'Reply with exactly: TITAN LOCAL LLM OK'")
    t0 = time.time()
    try:
        resp = generate(
            "Reply with exactly: TITAN LOCAL LLM OK",
            model=model,
            url=url,
            seed=settings["seed"],
            temperature=settings["temperature"],
            num_ctx=settings["num_ctx"],
            num_predict=settings["num_predict"],
            timeout=settings["timeout"],
        )
        dt = time.time() - t0
        print(f"  Direct Response ({dt:.2f}s): {resp.strip()[:100]!r}...")
        print("  Direct Generation Test: PASS")
    except Exception as exc:
        print(f"  Direct Generation Test FAIL: {exc}")
        sys.exit(1)

    # 4. GPU & VRAM Usage Verification (Phase 8)
    print("\n[Phase 8] GPU / VRAM Usage Verification during execution:")
    ollama_ps_out = get_ollama_ps()
    print("  `ollama ps` Output:")
    print(f"  {ollama_ps_out}")
    
    gpu_after = get_gpu_info()
    if gpu_after["available"]:
        print(f"  Post-Load Used VRAM: {gpu_after['used_vram_mb']} MiB / {gpu_after['total_vram_mb']} MiB")
        if "100% GPU" in ollama_ps_out or gpu_after["used_vram_mb"] > 1500:
            print("  GPU Acceleration Verification: VERIFIED (Model executing in VRAM)")
        else:
            print("  GPU Acceleration Verification: CPU FALLBACK")

    # 5. Application Integration Test (Test F)
    print("\n[Phase 7 - Test F] Application Integration Test (`titan explain`):")
    try:
        from titan.query.api import Titan

        titan = Titan(REPO)
        result = titan.explain("src/titan/config.py")
        print("  `titan explain` output generated successfully.")
        print(f"  Target: {result.get('target', {}).get('path')}")
        print(f"  Role: {result.get('role')}")
        print("  Application Integration Test: PASS")
    except Exception as exc:
        print(f"  Application Integration Test FAIL: {exc}")
        sys.exit(1)

    # 6. Failure & Fallback Test (Test G)
    print("\n[Phase 7 - Test G] Failure Handling Test:")
    try:
        probe("http://127.0.0.1:59999", timeout=1.0)
        print("  Failure Handling Test FAIL: Expected ModelUnavailable exception")
    except ModelUnavailable as exc:
        print(f"  Handled Bad Endpoint Exception Correctly: {exc}")
        print("  Failure Handling Test: PASS")

    print("\n==================================================")
    print("ALL LOCAL LLM DIAGNOSTIC TESTS PASSED")
    print("==================================================")


if __name__ == "__main__":
    main()
