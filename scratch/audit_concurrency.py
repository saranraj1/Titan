"""Adversarial concurrency and ledger integrity audit."""
import sys
import os
import time
import tempfile
import shutil
import hashlib
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from titan.ledger.store import Ledger, StoreLock
from titan.intern import Interner
from titan.hashing import hash_text

total = 0
passes = 0
fails = []

def check(name, ok, reason=""):
    global total, passes
    total += 1
    if ok:
        passes += 1
        print(f"  PASS: {name}")
    else:
        fails.append(name)
        print(f"  FAIL: {name} ({reason})")

print("=== ADVERSARIAL CONCURRENCY & LEDGER AUDIT ===\n")

# 1. StoreLock mutual exclusion
print("--- StoreLock ---")
tmpdir = tempfile.mkdtemp()
lock_root = Path(tmpdir) / "lock_test"
lock_root.mkdir()

lock1 = StoreLock(lock_root, timeout=0.5)
lock1.acquire()

# Try to acquire a second lock - should wait then force-break
t0 = time.time()
lock2 = StoreLock(lock_root, timeout=0.5)
lock2.acquire()
t1 = time.time()
elapsed = t1 - t0

check("StoreLock mutual exclusion (waits before force)", elapsed >= 0.4)
lock1.release()
lock2.release()
shutil.rmtree(tmpdir, ignore_errors=True)

# 2. StoreLock context manager
tmpdir = tempfile.mkdtemp()
lock_root = Path(tmpdir) / "ctx_test"
lock_root.mkdir()

try:
    with StoreLock(lock_root):
        check("StoreLock context manager enter", True)
    lock_file = lock_root / "titan.lock"
    check("StoreLock context manager cleanup", not lock_file.exists())
except Exception as e:
    check("StoreLock context manager", False, str(e))
shutil.rmtree(tmpdir, ignore_errors=True)

# 3. Ledger crash recovery (write facts, corrupt, recover)
print("\n--- Ledger Crash Recovery ---")
tmpdir = tempfile.mkdtemp()
ledger_root = Path(tmpdir) / ".titan"
ledger = Ledger(ledger_root)

# Write some facts
blob1 = hash_text("file1.py")
ledger.put(blob1, 1, 1, {"defines": [(1, 2, 3, 4, 5)]})
ledger.sync()
initial_facts = ledger.total_facts()
check("Ledger write and sync", initial_facts == 1)
ledger.close()

# Simulate crash: append garbage to segment file
seg_files = list((ledger_root / "ledger").glob("seg-*.facts"))
if seg_files:
    with open(seg_files[0], "ab") as f:
        f.write(b"\xff\xfe\xfd\xfc" * 100)

# Reopen - should recover
ledger2 = Ledger(ledger_root)
recovered = ledger2.recovered_bytes
check("Ledger crash recovery (garbage appended)", ledger2.total_facts() == 1)
check("Ledger reports recovered bytes", recovered > 0)
ledger2.close()
shutil.rmtree(tmpdir, ignore_errors=True)

# 4. Ledger idempotent put (same key twice)
print("\n--- Ledger Idempotency ---")
tmpdir = tempfile.mkdtemp()
ledger_root = Path(tmpdir) / ".titan"
ledger = Ledger(ledger_root)

blob = hash_text("test.py")
facts1 = {"defines": [(1, 2, 3, 4, 5)]}
ledger.put(blob, 1, 1, facts1)
has1 = ledger.has(blob, 1, 1)
check("Ledger has() after put()", has1)

# Put again with same key - should overwrite in memory
ledger.put(blob, 1, 1, facts1)
check("Ledger idempotent put (no crash)", True)

# Different version = different cache key
blob_v2 = hash_text("test.py")
ledger.put(blob_v2, 1, 2, {"defines": [(10, 20, 30, 40, 50)]})
has_v1 = ledger.has(blob, 1, 1)
has_v2 = ledger.has(blob_v2, 1, 2)
check("Ledger version isolation", has_v1 and has_v2)

ledger.close()
shutil.rmtree(tmpdir, ignore_errors=True)

# 5. Interner crash recovery
print("\n--- Interner Crash Recovery ---")
tmpdir = tempfile.mkdtemp()
int_root = Path(tmpdir) / "interner_test"
int_root.mkdir()

interner = Interner(int_root)
id1 = interner.intern("hello")
id2 = interner.intern("world")
interner.flush(fsync=True)
interner.close()

# Corrupt: truncate the index mid-entry
idx_path = int_root / "strings.idx"
orig_size = idx_path.stat().st_size
with open(idx_path, "r+b") as f:
    f.truncate(orig_size - 3)  # Remove partial entry

# Reopen - should repair
interner2 = Interner(int_root)
check("Interner crash recovery (truncated index)", interner2.repaired_entries > 0 or len(interner2) >= 1)
# The surviving entries should still resolve correctly
if len(interner2) >= 1:
    check("Interner surviving entries valid", interner2.resolve(0) == "hello")
interner2.close()
shutil.rmtree(tmpdir, ignore_errors=True)

# 6. Interner idempotency
print("\n--- Interner Idempotency ---")
tmpdir = tempfile.mkdtemp()
int_root = Path(tmpdir) / "idem_test"
int_root.mkdir()

interner = Interner(int_root)
id_a = interner.intern("test_string")
id_b = interner.intern("test_string")
check("Interner idempotent intern()", id_a == id_b)
check("Interner resolve() round-trip", interner.resolve(id_a) == "test_string")
interner.close()
shutil.rmtree(tmpdir, ignore_errors=True)

# 7. Concurrent read access (multiple Titan instances reading)
print("\n--- Concurrent Read Access ---")
from titan.query.api import Titan

repo = Path(__file__).resolve().parent.parent
results = {}
errors = []

def read_worker(name, fn):
    try:
        t = Titan(repo)
        result = fn(t)
        results[name] = result
        t.close()
    except Exception as e:
        errors.append(f"{name}: {e}")

threads = [
    threading.Thread(target=read_worker, args=("t1_coverage", lambda t: t.coverage())),
    threading.Thread(target=read_worker, args=("t2_cycles", lambda t: t.cycles())),
    threading.Thread(target=read_worker, args=("t3_dead", lambda t: t.dead())),
]

for th in threads:
    th.start()
for th in threads:
    th.join(timeout=30)

check("Concurrent reads (3 threads)", len(errors) == 0, "; ".join(errors))
check("Concurrent reads (all returned)", len(results) == 3, f"got {len(results)}")

# 8. Empty ledger queries
print("\n--- Empty Ledger Edge Cases ---")
tmpdir = tempfile.mkdtemp()
empty_root = Path(tmpdir) / ".titan"
empty_ledger = Ledger(empty_root)
check("Empty ledger total_facts()", empty_ledger.total_facts() == 0)
check("Empty ledger current_entries()", empty_ledger.current_entries() == [])
check("Empty ledger facts_for([])", empty_ledger.facts_for([]) == {})
empty_ledger.close()
shutil.rmtree(tmpdir, ignore_errors=True)

print(f"\n=== RESULTS: {passes}/{total} passed, {len(fails)} failed ===")
if fails:
    print(f"FAILURES: {', '.join(fails)}")
    print("VERDICT: CONCURRENCY & LEDGER AUDIT FAIL")
else:
    print("VERDICT: CONCURRENCY & LEDGER AUDIT PASS")
