"""Adversarial read-only audit: hash .titan store before/after all read-only commands."""
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def hash_dir(root):
    h = hashlib.sha256()
    for dirpath, dirnames, filenames in sorted(os.walk(root)):
        dirnames[:] = [d for d in sorted(dirnames) if d != "__pycache__"]
        for fn in sorted(filenames):
            fp = os.path.join(dirpath, fn)
            try:
                data = open(fp, "rb").read()
                h.update(fp.encode() + data)
            except Exception:
                pass
    return h.hexdigest()


repo = Path(__file__).resolve().parent.parent

from titan.query.api import Titan  # noqa: E402

t = Titan(repo)
t.index()

# Hash .titan store AFTER index, BEFORE read-only commands
store_before = hash_dir(repo / ".titan")
print(f"Store hash before read-only: {store_before}")

results = {}
commands_ok = []
commands_fail = []

# 1. coverage
try:
    r = t.coverage()
    rate = r["resolution_rate"]
    commands_ok.append(f"coverage (rate={rate})")
except Exception as e:
    commands_fail.append(f"coverage: {e}")

# 2. graph
try:
    r = t.graph()
    n = len(r["nodes"])
    e = len(r["edges"])
    commands_ok.append(f"graph ({n} nodes, {e} edges)")
except Exception as e:
    commands_fail.append(f"graph: {e}")

# 3. cycles
try:
    r = t.cycles()
    commands_ok.append(f"cycles ({r['total']} files)")
except Exception as e:
    commands_fail.append(f"cycles: {e}")

# 4. hotspots
try:
    r = t.hotspots()
    commands_ok.append(f"hotspots ({len(r['results'])} items)")
except Exception as e:
    commands_fail.append(f"hotspots: {e}")

# 5. dead
try:
    r = t.dead()
    commands_ok.append(f"dead ({r['total']} items)")
except Exception as e:
    commands_fail.append(f"dead: {e}")

# 6. impact
try:
    r = t.impact("src/titan/cli.py")
    commands_ok.append(f"impact ({r['total']} items)")
except Exception as e:
    commands_fail.append(f"impact: {e}")

# 7. impact with why
try:
    r = t.impact("src/titan/cli.py", why=True)
    commands_ok.append(f"impact --why ({r['total']} items)")
except Exception as e:
    commands_fail.append(f"impact --why: {e}")

# 8. explain
try:
    r = t.explain("src/titan/cli.py")
    role = r.get("role", "?")
    commands_ok.append(f"explain (role={role})")
except Exception as e:
    commands_fail.append(f"explain: {e}")

# 9. diff
try:
    r = t.diff()
    risk = r.get("risk", "NONE")
    commands_ok.append(f"diff (risk={risk})")
except Exception as e:
    commands_fail.append(f"diff: {e}")

# 10. validate
try:
    r = t.validate()
    val = r.to_dict()
    risk = val.get("risk", "NONE")
    commands_ok.append(f"validate (risk={risk})")
except Exception as e:
    commands_fail.append(f"validate: {e}")

# 11. simulate
try:
    from titan.query.simulation import ChangeSpec

    spec = ChangeSpec(change_type="file", target_file="src/titan/cli.py")
    r = t.simulate(spec)
    commands_ok.append("simulate (file)")
except Exception as e:
    commands_fail.append(f"simulate: {e}")

# 12. plan
try:
    from titan.query.simulation import ChangeSpec

    spec = ChangeSpec(change_type="file", target_file="src/titan/cli.py")
    r = t.plan(spec)
    commands_ok.append("plan (file)")
except Exception as e:
    commands_fail.append(f"plan: {e}")

# 13. violations/layers
try:
    r = t.violations()
    commands_ok.append(f"violations ({r['total']} items)")
except Exception as e:
    commands_fail.append(f"violations: {e}")

t.close()

# Hash .titan store AFTER read-only commands
store_after = hash_dir(repo / ".titan")
print(f"Store hash after read-only:  {store_after}")

print()
print("=== READ-ONLY COMMAND RESULTS ===")
for c in commands_ok:
    print(f"  PASS: {c}")
for c in commands_fail:
    print(f"  FAIL: {c}")

print()
if store_before == store_after:
    print("READ-ONLY INVARIANT: PASS (store unchanged)")
else:
    print("READ-ONLY INVARIANT: FAIL (store was mutated!)")

print()
print(f"Total OK:   {len(commands_ok)}")
print(f"Total FAIL: {len(commands_fail)}")
