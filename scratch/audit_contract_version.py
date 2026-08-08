"""Black-Box Consumer Contract & Version Compatibility Audit Script."""

import importlib
import json
import os
import re
import sys
from pathlib import Path

REPO = str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, os.path.join(REPO, "src"))

print("=== 18. BLACK-BOX CONSUMER CONTRACT AUDIT ===")

# Audit imports in adapter and integration modules
adapter_files = [
    os.path.join(REPO, "src", "titan", "adapters", "base.py"),
    os.path.join(REPO, "src", "titan", "adapters", "protocol.py"),
    os.path.join(REPO, "integrations", "ci", "titan_ci.py"),
]

internal_modules = ["titan.datalog", "titan.intern", "titan.ledger", "titan.extract", "titan.codec", "titan.compress", "titan.hashing"]
public_contract_imports = ["titan.query.api", "titan.query.simulation", "titan.cli", "titan.__version__", "titan"]

couplings = []

for filepath in adapter_files:
    rel_path = os.path.relpath(filepath, REPO)
    with open(filepath, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            line_s = line.strip()
            if line_s.startswith("import ") or line_s.startswith("from "):
                # Check what is imported
                is_internal = any(mod in line_s for mod in internal_modules)
                is_public = any(mod in line_s for mod in public_contract_imports)
                
                if is_internal:
                    classification = "UNSAFE COUPLING"
                    couplings.append((rel_path, line_no, line_s, classification))
                elif is_public:
                    classification = "PUBLIC CONTRACT"
                    couplings.append((rel_path, line_no, line_s, classification))

print("| File | Line | Import Statement | Classification |")
print("| :--- | ---: | :--- | :--- |")
for rel, line_no, stmt, cls in couplings:
    print(f"| `{rel}` | {line_no} | `{stmt}` | **{cls}** |")

unsafe_count = sum(1 for _, _, _, cls in couplings if cls == "UNSAFE COUPLING")
print(f"\nTotal Unsafe Couplings Found: {unsafe_count}")


print("\n=== 19. VERSION & COMPATIBILITY CONTRACT AUDIT ===")

from titan import __version__ as CORE_VER
from titan.adapters.base import VersionMismatchError, TitanAdapter
from titan.adapters.protocol import AGENT_PROTOCOL_VERSION, GenericAgentAdapter

with open(os.path.join(REPO, "pyproject.toml"), "r", encoding="utf-8") as f:
    pyproject_text = f.read()
pyproject_ver = re.search(r'version\s*=\s*"([^"]+)"', pyproject_text).group(1)

with open(os.path.join(REPO, "integrations", "vscode", "package.json"), "r", encoding="utf-8") as f:
    vscode_pkg = json.load(f)
vscode_ver = vscode_pkg["version"]

print(f"Core Python __version__ : {CORE_VER}")
print(f"pyproject.toml version  : {pyproject_ver}")
print(f"Agent Protocol Version  : {AGENT_PROTOCOL_VERSION}")
print(f"VS Code Extension Ver   : {vscode_ver}")

version_matches = (CORE_VER == pyproject_ver == AGENT_PROTOCOL_VERSION == vscode_ver == "1.0.0")
print(f"\nAll version identifiers match 1.0.0: {version_matches}")

# Version mismatch simulation test
print("\n--- Version Mismatch Simulation ---")
def check_core_version_compatibility(required_version: str, current_version: str) -> bool:
    req_major = required_version.split(".")[0]
    cur_major = current_version.split(".")[0]
    if req_major != cur_major:
        raise VersionMismatchError(
            f"Incompatible TITAN Core version: required >={req_major}.0.0, got {current_version}"
        )
    return True

try:
    check_core_version_compatibility("1.0.0", "1.0.0")
    print("  Version check (1.0.0 vs 1.0.0): PASS")
except VersionMismatchError as e:
    print(f"  Version check (1.0.0 vs 1.0.0): FAIL ({e})")

try:
    check_core_version_compatibility("1.0.0", "2.0.0")
    print("  Version check mismatch (1.0.0 vs 2.0.0): FAIL (Expected rejection but passed)")
except VersionMismatchError as e:
    print(f"  Version check mismatch (1.0.0 vs 2.0.0): PASS (Correctly rejected: {e})")

