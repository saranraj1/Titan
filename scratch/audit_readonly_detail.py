"""Deeper investigation: what files change during read-only commands."""
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def file_hashes(root):
    hashes = {}
    for dirpath, dirnames, filenames in sorted(os.walk(root)):
        dirnames[:] = [d for d in sorted(dirnames) if d != "__pycache__"]
        for fn in sorted(filenames):
            fp = os.path.join(dirpath, fn)
            try:
                data = open(fp, "rb").read()
                relp = os.path.relpath(fp, root)
                hashes[relp] = (hashlib.sha256(data).hexdigest(), len(data))
            except Exception:
                pass
    return hashes


repo = Path(__file__).resolve().parent.parent
titan_dir = repo / ".titan"

from titan.query.api import Titan

# Step 1: Index first
t = Titan(repo)
t.index()
t.close()

# Step 2: Snapshot store after index
before = file_hashes(titan_dir)
print("Files BEFORE read-only commands:")
for fp, (h, sz) in sorted(before.items()):
    print(f"  {fp:50s} {sz:>10d}  {h[:16]}...")

# Step 3: Run ONLY read-only commands
t2 = Titan(repo)
_ = t2.coverage()
_ = t2.graph()
_ = t2.cycles()
_ = t2.hotspots()
_ = t2.dead()
_ = t2.impact("src/titan/cli.py")
_ = t2.explain("src/titan/cli.py")
_ = t2.diff()
_ = t2.validate()
t2.close()

# Step 4: Snapshot store after read-only commands
after = file_hashes(titan_dir)
print("\nFiles AFTER read-only commands:")
for fp, (h, sz) in sorted(after.items()):
    print(f"  {fp:50s} {sz:>10d}  {h[:16]}...")

# Compare
print("\n=== CHANGES ===")
changed = False
for fp in sorted(set(list(before.keys()) + list(after.keys()))):
    bh = before.get(fp)
    ah = after.get(fp)
    if bh is None:
        print(f"  ADDED:   {fp}")
        changed = True
    elif ah is None:
        print(f"  DELETED: {fp}")
        changed = True
    elif bh[0] != ah[0]:
        print(f"  CHANGED: {fp}  (before={bh[1]}b, after={ah[1]}b)")
        changed = True

if not changed:
    print("  (no changes detected)")
    print("\nREAD-ONLY INVARIANT: PASS")
else:
    print("\nREAD-ONLY INVARIANT: FAIL")
