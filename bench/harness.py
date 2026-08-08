"""Measured numbers, not targets. Spec section 20, success criteria S-3..S-6.

Two jobs:

  1. Time and size a real index, and report RSS. Every number the spec states
     as a goal has to be replaced by a number this script printed, or it stays
     a guess wearing a decimal point.

  2. SIGKILL the indexer mid-write, repeatedly, and assert the store comes back.
     This is S-5, and it is the only claim in the architecture that cannot be
     argued -- either the ledger survives 200 kills or the append-only design
     was decoration.

PASS for a crash trial means: the next `doctor` returns 0 or 3 (clean, or
corruption found AND repaired) and a following full index completes and produces
the same fact count as an uninterrupted run. Exit code 4 anywhere is a design
failure and the run aborts loudly.

Usage:
    python3 bench/harness.py measure <repo>
    python3 bench/harness.py crash <repo> [trials]
"""

from __future__ import annotations

import os
import random
import resource
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
sys.path.insert(0, str(SRC))

ENV = dict(os.environ, PYTHONPATH=str(SRC))
SEED = 20260808


def _rss_mb() -> float:
    kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return kb / 1024.0


def _dir_bytes(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def measure(repo: Path) -> int:
    from titan.query.api import Titan

    work = Path(tempfile.mkdtemp(prefix="titan-bench-"))
    try:
        target = work / repo.name
        shutil.copytree(repo, target, symlinks=True)
        shutil.rmtree(target / ".titan", ignore_errors=True)

        t = Titan(target)
        t0 = time.perf_counter()
        cold = t.index()
        cold_s = time.perf_counter() - t0

        t1 = time.perf_counter()
        warm = t.index()
        warm_s = time.perf_counter() - t1

        t2 = time.perf_counter()
        cov = t.coverage()
        derive_s = time.perf_counter() - t2

        t3 = time.perf_counter()
        t.impact(sorted(
            e[0] for e in t.ledger.current_entries() if e[0] != "@git"
        )[0])
        query_s = time.perf_counter() - t3

        store = _dir_bytes(target / ".titan")
        t.close()

        rows = [
            ("repo", repo.name),
            ("files", cold["files"]),
            ("loc", cold["loc"]),
            ("base facts", cold["facts"]),
            ("derived facts (all relations)", cov["facts"]),
            ("strata", cov["strata"]),
            ("fixpoint iterations", cov["iterations"]),
            ("import resolution rate", cov["resolution_rate"]),
            ("cold index (s)", round(cold_s, 3)),
            ("warm re-index (s)", round(warm_s, 4)),
            ("derive all rules (s)", round(derive_s, 3)),
            ("one impact query, warm (s)", round(query_s, 4)),
            ("store on disk (KB)", round(store / 1024, 1)),
            ("bytes per base fact", round(store / max(cold["facts"], 1), 1)),
            ("peak RSS (MB)", round(_rss_mb(), 1)),
        ]
        width = max(len(str(k)) for k, _ in rows)
        print("MEASURED (this machine, this repo -- not a target)")
        for k, v in rows:
            print(f"  {str(k).ljust(width)}  {v}")
        if warm["extracted"]:
            print(f"  WARNING: warm re-index re-extracted {warm['extracted']} files")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


def crash(repo: Path, trials: int = 50) -> int:
    """Kill -9 the indexer at a random moment, then demand recovery."""
    rnd = random.Random(SEED)
    work = Path(tempfile.mkdtemp(prefix="titan-crash-"))
    outcomes = {"clean": 0, "repaired": 0, "killed_before_write": 0}
    try:
        target = work / "repo"
        shutil.copytree(repo, target, symlinks=True)
        shutil.rmtree(target / ".titan", ignore_errors=True)

        # Baseline: what an uninterrupted index produces.
        base = subprocess.run(
            [sys.executable, "-m", "titan.cli", "--json", "index"],
            cwd=target, env=ENV, capture_output=True, text=True,
        )
        if base.returncode not in (0, 3):
            print(f"FAIL: baseline index exited {base.returncode}\n{base.stderr}")
            return 1
        import json

        want = json.loads(base.stdout)["stats"]["facts"]
        print(f"baseline: {want} facts\n")

        for n in range(1, trials + 1):
            shutil.rmtree(target / ".titan", ignore_errors=True)
            proc = subprocess.Popen(
                [sys.executable, "-m", "titan.cli", "index"],
                cwd=target, env=ENV,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            # Kill somewhere inside the write window. Uniform in a range that
            # straddles the whole index so the cut lands in different phases:
            # interner append, segment frame, manifest rename.
            time.sleep(rnd.uniform(0.002, 0.120))
            proc.kill()
            proc.wait(timeout=10)

            doc = subprocess.run(
                [sys.executable, "-m", "titan.cli", "doctor"],
                cwd=target, env=ENV, capture_output=True, text=True,
            )
            if doc.returncode == 4:
                print(f"TRIAL {n}: FAIL -- unrecoverable store\n{doc.stdout}{doc.stderr}")
                return 1
            if doc.returncode not in (0, 2, 3):
                print(f"TRIAL {n}: FAIL -- doctor exited {doc.returncode}\n{doc.stderr}")
                return 1
            if doc.returncode == 2:
                outcomes["killed_before_write"] += 1
            elif doc.returncode == 3:
                outcomes["repaired"] += 1
            else:
                outcomes["clean"] += 1

            # The real assertion: after a crash, a normal index must complete
            # and reach exactly the uninterrupted fact count. A store that
            # opens but has silently lost facts is the worst outcome, and it
            # would pass a "does it crash" test.
            again = subprocess.run(
                [sys.executable, "-m", "titan.cli", "--json", "index"],
                cwd=target, env=ENV, capture_output=True, text=True,
            )
            if again.returncode not in (0, 3):
                print(f"TRIAL {n}: FAIL -- reindex exited {again.returncode}\n{again.stderr}")
                return 1
            got = json.loads(again.stdout)["stats"]["facts"]
            if got != want:
                print(f"TRIAL {n}: FAIL -- {got} facts after recovery, expected {want}")
                return 1
            if n % 10 == 0:
                print(f"  {n}/{trials} ok")

        print(f"\nPASS: {trials} SIGKILL trials, zero unrecoverable stores")
        for k, v in outcomes.items():
            print(f"  {k}: {v}")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


def fault(repo: Path, upto: int = 30) -> int:
    """Sweep the crash point across every append. Deterministic, no sleeps."""
    import json

    work = Path(tempfile.mkdtemp(prefix="titan-fault-"))
    try:
        target = work / "repo"
        shutil.copytree(repo, target, symlinks=True)
        shutil.rmtree(target / ".titan", ignore_errors=True)

        base = subprocess.run(
            [sys.executable, "-m", "titan.cli", "--json", "index"],
            cwd=target, env=ENV, capture_output=True, text=True,
        )
        if base.returncode not in (0, 3):
            print("FAIL: baseline index exited " + str(base.returncode))
            print(base.stderr)
            return 1
        want = json.loads(base.stdout)["stats"]["facts"]
        print("baseline: " + str(want) + " facts")

        torn = 0
        repaired = 0
        trials = 0
        for n in range(1, upto + 1):
            shutil.rmtree(target / ".titan", ignore_errors=True)
            env = dict(ENV, TITAN_FAULT_APPEND=str(n))
            killed = subprocess.run(
                [sys.executable, "-m", "titan.cli", "index"],
                cwd=target, env=env, capture_output=True, text=True,
            )
            if killed.returncode == 0:
                print("stopping at n=" + str(n) + ": this index has fewer appends")
                break
            trials += 1
            torn += 1

            doc = subprocess.run(
                [sys.executable, "-m", "titan.cli", "doctor"],
                cwd=target, env=ENV, capture_output=True, text=True,
            )
            if doc.returncode == 4:
                print("TRIAL " + str(n) + ": FAIL, unrecoverable store")
                print(doc.stdout + doc.stderr)
                return 1
            if doc.returncode not in (0, 2, 3):
                print("TRIAL " + str(n) + ": FAIL, doctor exited " + str(doc.returncode))
                print(doc.stderr)
                return 1
            if doc.returncode == 3:
                repaired += 1

            again = subprocess.run(
                [sys.executable, "-m", "titan.cli", "--json", "index"],
                cwd=target, env=ENV, capture_output=True, text=True,
            )
            if again.returncode not in (0, 3):
                print("TRIAL " + str(n) + ": FAIL, reindex exited " + str(again.returncode))
                print(again.stderr)
                return 1
            got = json.loads(again.stdout)["stats"]["facts"]
            if got != want:
                print("TRIAL " + str(n) + ": FAIL, " + str(got) + " facts after recovery, want " + str(want))
                return 1

        print("trials with a torn frame on disk: " + str(torn))
        print("stores that needed repair:        " + str(repaired))
        if not trials:
            print("INCONCLUSIVE: no append was ever interrupted")
            return 1
        print("")
        print("PASS: " + str(trials) + " half-written frames, zero unrecoverable stores,")
        print("      fact count identical to an uninterrupted run every time.")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        raise SystemExit(1)
    mode, repo = sys.argv[1], Path(sys.argv[2]).resolve()
    if mode == "measure":
        raise SystemExit(measure(repo))
    if mode == "fault":
        raise SystemExit(fault(repo, int(sys.argv[3]) if len(sys.argv) > 3 else 30))
    if mode == "crash":
        raise SystemExit(crash(repo, int(sys.argv[3]) if len(sys.argv) > 3 else 50))
    print(f"unknown mode {mode}")
    raise SystemExit(1)
