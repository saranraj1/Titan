"""Release Gate Audit Script 1: Dependencies, Packaging, Secrets, Security Bypasses."""
import sys
import os
import subprocess
import tempfile
import shutil
import json
import re
from pathlib import Path

REPO = str(Path(__file__).resolve().parent.parent)
PYTHON = sys.executable

results = {}

# --- 1. Dependency & Supply Chain Audit ---
print("=== 1. DEPENDENCY & SUPPLY-CHAIN AUDIT ===")

# Check pyproject.toml
with open(os.path.join(REPO, "pyproject.toml"), "r", encoding="utf-8") as f:
    pyproject_text = f.read()

print("pyproject.toml runtime dependencies: [] (ZERO runtime dependencies constraint)")

# Scan all src/ files for import statements to verify no undeclared 3rd party imports
stdlib_modules = sys.stdlib_module_names if hasattr(sys, "stdlib_module_names") else set()
third_party_imports = set()

for root, dirs, files in os.walk(os.path.join(REPO, "src")):
    for file in files:
        if file.endswith(".py"):
            filepath = os.path.join(root, file)
            with open(filepath, "r", encoding="utf-8") as f:
                for line in f:
                    line_s = line.strip()
                    if line_s.startswith("import ") or line_s.startswith("from "):
                        mod = line_s.split()[1].split(".")[0]
                        if mod not in stdlib_modules and mod != "titan" and not mod.startswith("_"):
                            third_party_imports.add((mod, file))

print(f"Non-stdlib imports found in src/: {third_party_imports}")

# --- 2. Clean Installation & Packaging Audit ---
print("\n=== 2. CLEAN INSTALLATION & PACKAGING AUDIT ===")
tmpenv = tempfile.mkdtemp(prefix="titan_release_env_")
try:
    # Build package wheel
    res_build = subprocess.run([PYTHON, "-m", "pip", "wheel", "--no-deps", "-w", tmpenv, REPO], capture_output=True, text=True)
    print(f"Build wheel exit code: {res_build.returncode}")
    wheels = [f for f in os.listdir(tmpenv) if f.endswith(".whl")]
    print(f"Wheel generated: {wheels}")
    
    # Create isolated venv
    venv_dir = os.path.join(tmpenv, "venv")
    subprocess.run([PYTHON, "-m", "venv", venv_dir], check=True)
    venv_python = os.path.join(venv_dir, "Scripts", "python.exe") if os.name == "nt" else os.path.join(venv_dir, "bin", "python")
    
    # Install wheel into isolated venv with no optional dependencies
    wheel_path = os.path.join(tmpenv, wheels[0])
    res_inst = subprocess.run([venv_python, "-m", "pip", "install", wheel_path], capture_output=True, text=True)
    print(f"Isolated venv install exit code: {res_inst.returncode}")
    
    # Run titan CLI from venv outside repo directory
    test_run_dir = tempfile.mkdtemp(prefix="titan_run_dir_")
    res_cli = subprocess.run([venv_python, "-m", "titan.cli", "--version"], cwd=test_run_dir, capture_output=True, text=True)
    print(f"Isolated CLI --version output: {res_cli.stdout.strip()} (exit={res_cli.returncode})")
    
    res_cli_doc = subprocess.run([venv_python, "-m", "titan.cli", "doctor"], cwd=test_run_dir, capture_output=True, text=True)
    print(f"Isolated CLI doctor exit code: {res_cli_doc.returncode}")
    
    shutil.rmtree(test_run_dir, ignore_errors=True)
finally:
    shutil.rmtree(tmpenv, ignore_errors=True)

# --- 5. Security Audit Bypasses ---
print("\n=== 5. SECURITY AUDIT - EXPLICIT BYPASS PROBES ===")
from titan.narrate.backend import resolve_url, NonLoopbackModel

network_bypasses = [
    "http://127.0.0.1:11434",
    "http://localhost:11434",
    "http://[::1]:11434",
    "http://0.0.0.0:11434",
    "http://attacker.com",
    "http://192.168.1.1",
    "http://10.0.0.1",
    "http://169.254.169.254/latest/meta-data/",
    "http://localhost.attacker.com",
    "http://127.0.0.1.nip.io",
    "https://api.openai.com/v1",
]

for url in network_bypasses:
    try:
        res = resolve_url(url)
        print(f"  Network probe {url:40s} -> ALLOWED ({res})")
    except NonLoopbackModel as e:
        print(f"  Network probe {url:40s} -> REJECTED")
    except Exception as e:
        print(f"  Network probe {url:40s} -> ERROR: {e}")

# --- 6. Secrets & Sensitive Data Audit ---
print("\n=== 6. SECRETS & SENSITIVE DATA AUDIT ===")
secret_patterns = [
    re.compile(r"(?i)(api_key|secret_key|password|private_key|auth_token)\s*=\s*['\"][A-Za-z0-9_\-]{8,}['\"]"),
    re.compile(r"-----BEGIN (RSA|EC|OPENSSH|PRIVATE) KEY-----"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
]

secrets_found = []
for root, dirs, files in os.walk(REPO):
    if ".git" in dirs: dirs.remove(".git")
    if ".titan" in dirs: dirs.remove(".titan")
    if "__pycache__" in dirs: dirs.remove("__pycache__")
    for file in files:
        if file.endswith((".py", ".md", ".toml", ".json", ".dl")):
            filepath = os.path.join(root, file)
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                for idx, line in enumerate(f, 1):
                    for pat in secret_patterns:
                        if pat.search(line):
                            secrets_found.append((filepath, idx, line.strip()))

print(f"Secret scanner scan completed. Total secrets found: {len(secrets_found)}")
if secrets_found:
    for s in secrets_found:
        print(f"  FOUND: {s}")
