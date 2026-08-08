"""Real-World Repository Validation Agent for Project Titan.

Performs read-only validation of Titan against:
1. ATHIYAMAN (Python, 115 files, 11.9k LOC)
2. TrustTrace (TypeScript, 62 files, 7.8k LOC)
3. voice-guardian-2.0 (JavaScript/Node, 26 files, 3.1k LOC)
4. DOIP (Polyglot Python+TS, 513 files, 87.4k LOC)

STRICT READ-ONLY: Source file SHA256 hashes are recorded before and verified identical after.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "src"))

from titan.query.api import Titan
from titan.query.simulation import ChangeSpec

from titan.ingest.walker import walk as titan_walk

REPOS = {
    "ATHIYAMAN": {
        "path": Path(r"C:\Production level projects\ATHIYAMAN"),
        "lang": "Python + TypeScript/React",
        "category": "Polyglot AI Web Application",
    },
    "ExplainCheck": {
        "path": Path(r"C:\Production level projects\ExplainCheck"),
        "lang": "Python",
        "category": "Backend AI Verification Engine",
    },
    "DOIP": {
        "path": Path(r"C:\Production level projects\DOIP"),
        "lang": "Polyglot (Python+TS)",
        "category": "Full-Stack Enterprise Application",
    },
    "voice-guardian-2.0": {
        "path": Path(r"C:\Production level projects\voice-guardian-2.0"),
        "lang": "JavaScript & Python",
        "category": "Node.js & Python Audio App",
    },
    "ADAA": {
        "path": Path(r"C:\Production level projects\ADAA"),
        "lang": "Python Enterprise AI",
        "category": "Autonomous Data & AI Architecture System",
    },
    "AGENT NOIR": {
        "path": Path(r"C:\Production level projects\AGENT NOIR"),
        "lang": "Polyglot (Python+TS)",
        "category": "AI Agent Platform",
    },
}


def hash_source_tree(repo_path: Path) -> dict[str, str]:
    hashes = {}
    for root, dirs, files in os.walk(repo_path):
        for d in (".git", "node_modules", "venv", ".venv", ".titan", "__pycache__", ".next", "dist", "build"):
            if d in dirs:
                dirs.remove(d)
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext in (".py", ".js", ".mjs", ".cjs", ".ts", ".tsx"):
                p = Path(root) / f
                rel = p.relative_to(repo_path).as_posix()
                try:
                    hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
                except Exception:
                    pass
    return hashes


def count_loc(repo_path: Path) -> tuple[int, int]:
    files = 0
    loc = 0
    for root, dirs, f_list in os.walk(repo_path):
        for d in (".git", "node_modules", "venv", ".venv", ".titan", "__pycache__", ".next", "dist", "build"):
            if d in dirs:
                dirs.remove(d)
        for f in f_list:
            ext = os.path.splitext(f)[1].lower()
            if ext in (".py", ".js", ".mjs", ".cjs", ".ts", ".tsx"):
                files += 1
                try:
                    with open(Path(root) / f, "rb") as fp:
                        loc += sum(1 for _ in fp)
                except Exception:
                    pass
    return files, loc


def find_historical_source_commit(repo_path: Path) -> str | None:
    try:
        cmd = ["git", "-c", "core.quotePath=false", "log", "-n", "30", "--format=%H"]
        proc = subprocess.run(cmd, cwd=repo_path, capture_output=True, text=True, check=True)
        shas = [s.strip() for s in proc.stdout.splitlines() if s.strip()]

        for sha in shas:
            diff_cmd = ["git", "-c", "core.quotePath=false", "diff", "--name-only", f"{sha}~1", sha]
            diff_proc = subprocess.run(diff_cmd, cwd=repo_path, capture_output=True, text=True)
            if diff_proc.returncode == 0:
                changed = [line.strip() for line in diff_proc.stdout.splitlines() if line.strip()]
                if any(f.endswith(ext) for f in changed for ext in (".py", ".ts", ".js", ".tsx", ".jsx")):
                    return f"{sha}~1..{sha}"
    except Exception:
        pass
    return "HEAD~1..HEAD"


def validate_repo(name: str, info: dict) -> dict:
    repo_path = info["path"]
    print(f"\n==================================================")
    print(f"VALIDATING REPOSITORY: {name} ({info['lang']})")
    print(f"Path: {repo_path}")
    print(f"==================================================")

    # 1. Baseline Target State Recording
    hashes_before = hash_source_tree(repo_path)
    file_count, loc_count = count_loc(repo_path)
    print(f"Baseline: {len(hashes_before)} source files, {loc_count} LOC.")

    # 2. Initialize Titan & Index
    t0 = time.time()
    t = Titan(repo_path)
    idx_stats = t.index()
    t_idx = round(time.time() - t0, 3)
    print(f"Indexing completed in {t_idx}s. Total facts: {idx_stats['facts']}")

    # 3. Titan Core Commands Execution
    t0 = time.time()
    cov = t.coverage()
    t_cov = round(time.time() - t0, 3)

    t0 = time.time()
    graph = t.graph(limit=500)
    t_graph = round(time.time() - t0, 3)

    eng = t.engine()
    cyc_rows = eng.rels.get("cycle").rows if eng.rels.get("cycle") else ()
    cyc_files = sorted({t._name(r[0]) for r in cyc_rows})
    hotspots = t.hotspots(limit=20)
    dead = t.dead(limit=100)
    bounds = t.boundaries()

    print(f"Coverage: rate={cov['resolution_rate']:.4f}, resolved={cov['internal_imports_resolved']}, missed={cov['internal_imports_missed']}")
    print(f"Graph: {len(graph['nodes'])} nodes, {len(graph['edges'])} edges, {len(bounds)} boundaries.")
    print(f"Cycles: {len(cyc_files)} file(s) in cycles.")
    print(f"Hotspots: {len(hotspots['results'])} hotspots.")
    print(f"Dead Symbols: {len(dead['results'])} candidates.")

    # 4. Target Selection & Advanced Operations
    selected_file = None
    if graph["nodes"]:
        selected_file = graph["nodes"][0]

    impact_res = None
    explain_res = None
    simulate_res = None
    plan_res = None

    if selected_file:
        print(f"\nAnalyzing selected file: {selected_file}")
        try:
            impact_res = t.impact(selected_file, why=True)
        except Exception as e:
            impact_res = {"error": str(e)}

        try:
            explain_res = t.explain(selected_file, why=True)
        except Exception as e:
            explain_res = {"error": str(e)}

        try:
            simulate_res = t.simulate(ChangeSpec("file", target_file=selected_file), why=True)
        except Exception as e:
            simulate_res = {"error": str(e)}

        try:
            plan_res = t.plan(ChangeSpec("file", target_file=selected_file), why=True)
        except Exception as e:
            plan_res = {"error": str(e)}

    diff_res = None
    val_res = None
    hist_ref = find_historical_source_commit(repo_path)
    try:
        diff_res = t.diff(ref=hist_ref, why=True)
        print(f"Historical Diff Analysis ({hist_ref}): source={diff_res.get('source')}, changed_files={len(diff_res.get('changed_files', []))}, risk={diff_res.get('risk')}")
    except Exception as e:
        diff_res = {"error": str(e)}

    try:
        val_obj = t.validate(ref=hist_ref, why=True)
        val_res = val_obj.to_dict()
        print(f"Historical Validation Intelligence ({hist_ref}): targets={len(val_res.get('targets', []))}, affected_files={len(val_res.get('affected_files', []))}")
    except Exception as e:
        val_res = {"error": str(e)}

    # 5. Cross-Language HTTP Boundary Target Test
    boundary_explain = None
    boundary_simulate = None
    boundary_plan = None
    if bounds:
        b_target = bounds[0]
        print(f"\nFound HTTP boundary: {b_target['caller_file']} -> {b_target['server_file']} ({b_target['method']} {b_target['path']})")
        try:
            boundary_explain = t.explain(b_target["caller_file"], why=True)
            boundary_simulate = t.simulate(ChangeSpec("remove-endpoint", method=b_target["method"], path=b_target["path"]), why=True)
            boundary_plan = t.plan(ChangeSpec("remove-endpoint", method=b_target["method"], path=b_target["path"]), why=True)
        except Exception as e:
            boundary_explain = {"error": str(e)}

    sha = "N/A"
    branch = "N/A"
    try:
        r_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo_path), capture_output=True, text=True)
        if r_sha.returncode == 0:
            sha = r_sha.stdout.strip()
        r_br = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=str(repo_path), capture_output=True, text=True)
        if r_br.returncode == 0:
            branch = r_br.stdout.strip()
    except Exception:
        pass

    hashes_after = hash_source_tree(repo_path)
    read_only_pass = (hashes_before == hashes_after)

    res_dict = {
        "repo": name,
        "path": str(repo_path),
        "sha": sha,
        "branch": branch,
        "language": info["lang"],
        "category": info["category"],
        "source_files": file_count,
        "loc": loc_count,
        "index_time": t_idx,
        "facts": idx_stats["facts"],
        "coverage": cov,
        "graph_nodes": len(graph["nodes"]),
        "graph_edges": len(graph["edges"]),
        "boundaries_count": len(bounds),
        "cycles_count": len(cyc_files),
        "hotspots_count": len(hotspots["results"]),
        "dead_count": len(dead["results"]),
        "selected_file": selected_file,
        "impact_res": impact_res,
        "explain_res": explain_res,
        "simulate_res": simulate_res,
        "plan_res": plan_res,
        "diff_res": diff_res,
        "validate_res": val_res,
        "boundary_target": bounds[0] if bounds else None,
        "boundary_simulate": boundary_simulate,
        "boundary_plan": boundary_plan,
        "read_only": read_only_pass,
    }
    return res_dict


def main():
    results = {}
    for name, info in REPOS.items():
        results[name] = validate_repo(name, info)

    out_file = Path("scratch/validation_summary.json")
    out_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nValidation summary written to: {out_file.resolve()}")


if __name__ == "__main__":
    main()
