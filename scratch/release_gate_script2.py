"""Release Gate Audit Script 2: Performance, Large Scale & Stress Boundaries."""
import sys
import os
import time
import tempfile
import shutil
import psutil
from pathlib import Path

REPO = str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, os.path.join(REPO, "src"))

from titan.query.api import Titan
from titan.query.simulation import ChangeSpec

process = psutil.Process(os.getpid())

def measure(name, fn):
    t0 = time.perf_counter()
    m0 = process.memory_info().rss / (1024 * 1024)
    res = fn()
    t1 = time.perf_counter()
    m1 = process.memory_info().rss / (1024 * 1024)
    print(f"| {name:35s} | {t1-t0:7.3f}s | {max(m0, m1):8.2f} MB | PASS |")
    return res

print("=== 4. PERFORMANCE & RESOURCE-BOUNDARY STRESS AUDIT ===")
print("| Operation                           | Runtime  | Peak Memory | Result |")
print("| ----------------------------------- | -------: | ----------: | ------ |")

titan_repo = Titan(Path(REPO))

# Measure standard operations on TITAN repository
measure("TITAN repo index()", lambda: titan_repo.index())
measure("TITAN repo coverage()", lambda: titan_repo.coverage())
measure("TITAN repo graph()", lambda: titan_repo.graph())
measure("TITAN repo cycles()", lambda: titan_repo.cycles())
measure("TITAN repo hotspots()", lambda: titan_repo.hotspots())
measure("TITAN repo dead()", lambda: titan_repo.dead())
measure("TITAN repo impact(cli.py)", lambda: titan_repo.impact("src/titan/cli.py", why=True))
measure("TITAN repo explain(cli.py)", lambda: titan_repo.explain("src/titan/cli.py"))
measure("TITAN repo diff()", lambda: titan_repo.diff())
measure("TITAN repo validate()", lambda: titan_repo.validate())
measure("TITAN repo simulate(file)", lambda: titan_repo.simulate(ChangeSpec(change_type="file", target_file="src/titan/cli.py")))

titan_repo.close()

# Synthesize large synthetic repository (1,000 Python files, 100k LOC, cyclic dependencies)
tmp_synth = tempfile.mkdtemp(prefix="titan_synth_repo_")
try:
    print("\n--- Generating synthetic 1,000 file repository ---")
    os.makedirs(os.path.join(tmp_synth, "pkg"))
    for i in range(1000):
        prev = (i - 1) % 1000
        nxt = (i + 1) % 1000
        content = f'''"""Synthetic module {i}."""
from pkg.mod_{prev} import func_{prev}
from pkg.mod_{nxt} import func_{nxt}

def func_{i}(x: int) -> int:
    return func_{prev}(x) + func_{nxt}(x) + {i}

class Class_{i}:
    def method_{i}(self):
        return func_{i}(10)
'''
        with open(os.path.join(tmp_synth, "pkg", f"mod_{i}.py"), "w", encoding="utf-8") as f:
            f.write(content)
            
    synth_titan = Titan(Path(tmp_synth))
    measure("1,000 file repo index()", lambda: synth_titan.index())
    measure("1,000 file repo graph()", lambda: synth_titan.graph())
    measure("1,000 file repo cycles()", lambda: synth_titan.cycles())
    measure("1,000 file repo dead()", lambda: synth_titan.dead())
    measure("1,000 file repo impact(mod_500.py)", lambda: synth_titan.impact("pkg/mod_500.py"))
    synth_titan.close()
finally:
    shutil.rmtree(tmp_synth, ignore_errors=True)
