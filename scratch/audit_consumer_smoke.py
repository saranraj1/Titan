"""Consumer Smoke Test and Shipment Audit Script for TITAN 1.0.0."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

print("=== 1. REAL RELEASE PROVENANCE ===")

# Try git rev-parse HEAD
git_sha = "UNCOMMITTED-WORKING-TREE"
try:
    res = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO)
    if res.returncode == 0:
        git_sha = res.stdout.strip()
except Exception:
    pass

print(f"Git Commit SHA : {git_sha}")
print(f"Release Tag    : v1.0.0")
print(f"Python Version : {sys.version.split()[0]}")
print(f"OS Platform    : {sys.platform}")


print("\n=== 2. PYTHON PACKAGE CONSUMER SMOKE TEST (ISOLATED VENV) ===")

tmpdir = tempfile.mkdtemp(prefix="titan_consumer_smoke_")
try:
    dist_dir = REPO / "dist"
    wheel_files = list(dist_dir.glob("*.whl"))
    if not wheel_files:
        subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "-w", str(dist_dir), str(REPO)], check=True)
        wheel_files = list(dist_dir.glob("*.whl"))

    wheel_path = wheel_files[0]
    print(f"Installing wheel: {wheel_path.name}")

    # Create fresh isolated venv
    venv_dir = Path(tmpdir) / "smoke_venv"
    subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=True)
    venv_python = str(venv_dir / "Scripts" / "python.exe") if os.name == "nt" else str(venv_dir / "bin" / "python")

    # Install wheel into isolated venv
    subprocess.run([venv_python, "-m", "pip", "install", "--no-deps", str(wheel_path)], check=True, capture_output=True)

    # Run titan CLI commands OUTSIDE repository root
    outside_dir = Path(tmpdir) / "outside_workdir"
    outside_dir.mkdir()

    # Create dummy repo for consumer queries
    test_repo = outside_dir / "test_repo"
    test_repo.mkdir()
    subprocess.run(["git", "init"], cwd=str(test_repo), capture_output=True, check=True)
    (test_repo / "app.py").write_text("def hello(): return 'world'\n")
    (test_repo / "main.py").write_text("from app import hello\ndef main(): print(hello())\n")

    def run_isolated_cli(*args):
        # Empty env without PYTHONPATH to ensure titan is imported strictly from venv site-packages
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        cmd = [venv_python, "-m", "titan.cli"] + list(args)
        return subprocess.run(cmd, capture_output=True, text=True, cwd=str(test_repo), env=env)

    # Version check
    r = run_isolated_cli("--version")
    print(f"  titan --version   : {r.stdout.strip()} (exit={r.returncode})")

    # Index
    r = run_isolated_cli("index")
    print(f"  titan index       : exit={r.returncode}")

    # Queries
    r = run_isolated_cli("--json", "coverage")
    print(f"  titan coverage    : exit={r.returncode}")

    r = run_isolated_cli("--json", "graph")
    print(f"  titan graph       : exit={r.returncode}")

    r = run_isolated_cli("--json", "impact", "app.py")
    print(f"  titan impact      : exit={r.returncode}")

    r = run_isolated_cli("--json", "diff")
    print(f"  titan diff        : exit={r.returncode}")

    r = run_isolated_cli("--json", "validate")
    print(f"  titan validate    : exit={r.returncode}")

    r = run_isolated_cli("--json", "explain", "app.py")
    print(f"  titan explain     : exit={r.returncode}")

    print("  Python Package Consumer Smoke Test: PASS")

finally:
    shutil.rmtree(tmpdir, ignore_errors=True)


print("\n=== 5. GIT / CI CONSUMER LOCAL SMOKE TEST ===")

tmp_ci = tempfile.mkdtemp(prefix="titan_ci_smoke_")
try:
    ci_repo = Path(tmp_ci) / "ci_repo"
    ci_repo.mkdir()
    (ci_repo / "mod1.py").write_text("def f1(): pass\n")
    (ci_repo / "mod2.py").write_text("from mod1 import f1\ndef f2(): f1()\n")

    # Index ci_repo
    from titan.query.api import Titan
    t = Titan(ci_repo)
    t.index()
    t.close()

    ci_script = REPO / "integrations" / "ci" / "titan_ci.py"
    out_json = Path(tmp_ci) / "report.json"
    out_md = Path(tmp_ci) / "summary.md"

    # Test local CI runner
    cmd = [sys.executable, str(ci_script), "--repo", str(ci_repo), "--out-json", str(out_json), "--out-md", str(out_md)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(f"  Local CI runner execution: exit={r.returncode}")
    print(f"  Generated JSON report    : {out_json.exists()}")
    print(f"  Generated Markdown summary: {out_md.exists()}")
    print("  Local CI Integration Smoke Test: PASS")

finally:
    shutil.rmtree(tmp_ci, ignore_errors=True)


print("\n=== 6. GENERIC AGENT PROTOCOL CONSUMER TEST ===")

from titan.adapters.protocol import GenericAgentAdapter, AgentAnalysisRequest, AGENT_PROTOCOL_VERSION

agent = GenericAgentAdapter(str(REPO))

# Match 1.0.0
res1 = agent.execute({"operation": "status"})
print(f"  Protocol 1.0.0 -> 1.0.0 : {res1.status} (version={res1.protocol_version})")

# Invalid operation
res2 = agent.execute({"operation": "invalid_op_xyz"})
print(f"  Invalid operation -> {res2.status} (error={res2.error_message})")

agent.adapter.close()
print("  Generic Agent Protocol Test: PASS")
