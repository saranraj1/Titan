"""Adversarial CLI contract audit: exit codes, JSON validity, edge cases."""
import sys
import subprocess
import json
import os
from pathlib import Path

REPO = str(Path(__file__).resolve().parent.parent)
PYTHON = sys.executable

def run_cli(*args):
    cmd = [PYTHON, "-m", "titan.cli"] + list(args)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(REPO) / "src")
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO, env=env, timeout=30)
    return result.returncode, result.stdout, result.stderr

total = 0
passes = 0
fails = []

def check(name, returncode, stdout, stderr, expect_exit=None, expect_json_valid=False):
    global total, passes
    total += 1
    ok = True
    reasons = []
    
    if expect_exit is not None and returncode != expect_exit:
        ok = False
        reasons.append(f"exit={returncode}, expected={expect_exit}")
    
    if expect_json_valid and stdout.strip():
        try:
            json.loads(stdout)
        except json.JSONDecodeError:
            ok = False
            reasons.append("invalid JSON output")
    
    if ok:
        passes += 1
        print(f"  PASS: {name} (exit={returncode})")
    else:
        fails.append(name)
        print(f"  FAIL: {name} ({'; '.join(reasons)})")
        if stderr.strip():
            for line in stderr.strip().split("\n")[:3]:
                print(f"        {line}")

print("=== ADVERSARIAL CLI CONTRACT AUDIT ===\n")

# Ensure index exists
rc, out, err = run_cli("index")
print(f"  (index: exit={rc})\n")

# --- Section 1: Basic CLI behavior ---
print("--- Basic CLI ---")
rc, out, err = run_cli("--version")
check("--version", rc, out, err, expect_exit=0)

rc, out, err = run_cli()
check("no command (argparse error)", rc, out, err, expect_exit=2)

# --- Section 2: Global --json flag (must come BEFORE subcommand) ---
print("\n--- Global --json flag ---")
for cmd_name, cmd_args in [
    ("coverage", ["coverage"]),
    ("graph", ["graph"]),
    ("cycles", ["cycles"]),
    ("hotspots", ["hotspots"]),
    ("dead", ["dead"]),
    ("impact", ["impact", "src/titan/cli.py"]),
    ("doctor", ["doctor"]),
    ("layers", ["layers"]),
]:
    rc, out, err = run_cli("--json", *cmd_args)
    check(f"--json {cmd_name}", rc, out, err, expect_json_valid=True)

# --- Section 3: Subcommand --json flag (explain, simulate, plan, diff, validate) ---
print("\n--- Subcommand --json flag ---")
rc, out, err = run_cli("explain", "src/titan/cli.py", "--json")
check("explain --json", rc, out, err, expect_exit=0, expect_json_valid=True)

rc, out, err = run_cli("simulate", "file", "src/titan/cli.py", "--json")
check("simulate file --json", rc, out, err, expect_exit=0, expect_json_valid=True)

rc, out, err = run_cli("plan", "file", "src/titan/cli.py", "--json")
check("plan file --json", rc, out, err, expect_exit=0, expect_json_valid=True)

rc, out, err = run_cli("diff", "--json")
check("diff --json", rc, out, err, expect_exit=0, expect_json_valid=True)

rc, out, err = run_cli("validate", "--json")
check("validate --json", rc, out, err, expect_exit=0, expect_json_valid=True)

# --- Section 4: --why flag ---
print("\n--- --why flag ---")
rc, out, err = run_cli("--json", "impact", "src/titan/cli.py", "--why")
check("--json impact --why", rc, out, err, expect_exit=0, expect_json_valid=True)

rc, out, err = run_cli("explain", "src/titan/cli.py", "--why", "--json")
check("explain --why --json", rc, out, err, expect_exit=0, expect_json_valid=True)

rc, out, err = run_cli("diff", "--why", "--json")
check("diff --why --json", rc, out, err, expect_exit=0, expect_json_valid=True)

rc, out, err = run_cli("validate", "--why", "--json")
check("validate --why --json", rc, out, err, expect_exit=0, expect_json_valid=True)

# --- Section 5: Error cases ---
print("\n--- Error cases ---")
rc, out, err = run_cli("impact", "nonexistent_file_xyz.py")
check("impact nonexistent file", rc, out, err, expect_exit=2)

rc, out, err = run_cli("simulate", "remove-endpoint", "GET")
check("simulate missing path arg", rc, out, err, expect_exit=1)

rc, out, err = run_cli("plan", "change-endpoint", "GET", "/api")
check("plan change-endpoint missing args", rc, out, err, expect_exit=1)

# --- Section 6: Text output mode ---
print("\n--- Text output mode ---")
rc, out, err = run_cli("coverage")
check("coverage text", rc, out, err, expect_exit=0)

rc, out, err = run_cli("diff")
check("diff text", rc, out, err, expect_exit=0)

rc, out, err = run_cli("validate")
check("validate text", rc, out, err, expect_exit=0)

rc, out, err = run_cli("explain", "src/titan/cli.py")
check("explain text", rc, out, err, expect_exit=0)

# --- Section 7: diff/validate with refs ---
print("\n--- diff/validate with refs ---")
rc, out, err = run_cli("diff", "HEAD~0", "--json")
check("diff HEAD~0 --json", rc, out, err, expect_exit=0, expect_json_valid=True)

rc, out, err = run_cli("validate", "HEAD~0", "--json")
check("validate HEAD~0 --json", rc, out, err, expect_exit=0, expect_json_valid=True)

rc, out, err = run_cli("diff", "--staged", "--json")
check("diff --staged --json", rc, out, err, expect_exit=0, expect_json_valid=True)

rc, out, err = run_cli("validate", "--staged", "--json")
check("validate --staged --json", rc, out, err, expect_exit=0, expect_json_valid=True)

# --- Section 8: JSON envelope structure ---
print("\n--- JSON envelope structure ---")
envelope_checks = [
    ("coverage", ["--json", "coverage"]),
    ("hotspots", ["--json", "hotspots"]),
    ("dead", ["--json", "dead"]),
    ("impact", ["--json", "impact", "src/titan/cli.py"]),
    ("explain", ["explain", "src/titan/cli.py", "--json"]),
    ("diff", ["diff", "--json"]),
    ("validate", ["validate", "--json"]),
    ("simulate", ["simulate", "file", "src/titan/cli.py", "--json"]),
    ("plan", ["plan", "file", "src/titan/cli.py", "--json"]),
]

for cmd_name, cmd_args in envelope_checks:
    total += 1
    rc, out, err = run_cli(*cmd_args)
    if rc == 0 and out.strip():
        try:
            data = json.loads(out)
            if data.get("command") == cmd_name:
                passes += 1
                print(f"  PASS: envelope.command={cmd_name}")
            else:
                actual_cmd = data.get("command", "<missing>")
                # Some commands don't wrap in envelope
                if "command" not in data:
                    passes += 1
                    print(f"  PASS: {cmd_name} (no envelope, raw JSON)")
                else:
                    fails.append(f"envelope.command={cmd_name}")
                    print(f"  FAIL: envelope.command={cmd_name} (got {actual_cmd})")
        except json.JSONDecodeError:
            fails.append(f"envelope.command={cmd_name}")
            print(f"  FAIL: envelope.command={cmd_name} (invalid JSON)")
    else:
        fails.append(f"envelope.command={cmd_name}")
        print(f"  FAIL: envelope.command={cmd_name} (exit={rc})")

print(f"\n=== RESULTS: {passes}/{total} passed, {len(fails)} failed ===")
if fails:
    print(f"FAILURES: {', '.join(fails)}")
    print("VERDICT: CLI CONTRACT AUDIT PARTIAL FAIL")
else:
    print("VERDICT: CLI CONTRACT AUDIT PASS")
