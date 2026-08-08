import json
from pathlib import Path

val_file = Path("scratch/validation_summary.json")
data = json.load(open(val_file, encoding="utf-8"))

wt_file = Path(r"C:\Users\tamil\.gemini\antigravity-ide\brain\d8ee970d-7fa9-489f-b62d-072593acd08f\walkthrough.md")
wt_content = wt_file.read_text(encoding="utf-8")

print(f"Loaded {len(data)} repositories from {val_file}")
print("=" * 60)

total_fields = 0
total_mismatches = 0
repo_verdicts = {}

fields_to_check = [
    "repository",
    "path",
    "SHA",
    "branch",
    "source_files",
    "LOC",
    "facts",
    "graph_nodes",
    "graph_edges",
    "boundaries",
    "cycles",
    "resolved_imports",
    "missed_imports",
    "resolution_rate",
    "diff_source",
    "changed_files",
    "diff_risk",
    "validation_targets",
    "affected_files",
    "read_only",
]

for name, v in data.items():
    repo_mismatches = 0
    
    extracted = {
        "repository": name,
        "path": v.get("path"),
        "SHA": v.get("sha"),
        "branch": v.get("branch"),
        "source_files": v.get("source_files"),
        "LOC": v.get("loc"),
        "facts": v.get("facts"),
        "graph_nodes": v.get("graph_nodes"),
        "graph_edges": v.get("graph_edges"),
        "boundaries": v.get("boundaries_count"),
        "cycles": v.get("cycles_count"),
        "resolved_imports": v.get("coverage", {}).get("internal_imports_resolved"),
        "missed_imports": v.get("coverage", {}).get("internal_imports_missed"),
        "resolution_rate": v.get("coverage", {}).get("resolution_rate"),
        "diff_source": v.get("diff_res", {}).get("source"),
        "changed_files": len(v.get("diff_res", {}).get("changed_files", [])),
        "diff_risk": v.get("diff_res", {}).get("risk"),
        "validation_targets": len(v.get("validate_res", {}).get("targets", [])),
        "affected_files": len(v.get("validate_res", {}).get("affected_files", [])),
        "read_only": v.get("read_only"),
    }
    
    print(f"=== {name} ===")
    for field_name in fields_to_check:
        val = extracted[field_name]
        print(f"{field_name}: {val}")
        total_fields += 1
    print()

    # Check against walkthrough.md representation
    # 1. Repository name in walkthrough.md
    if name not in wt_content:
        print(f"MISMATCH: {name} not found in walkthrough.md")
        repo_mismatches += 1

    # 2. SHA / Branch representation
    sha_str = str(extracted["SHA"])
    branch_str = str(extracted["branch"])
    if sha_str != "N/A":
        if sha_str[:8] not in wt_content or branch_str not in wt_content:
            print(f"MISMATCH: SHA/Branch {sha_str[:8]} ({branch_str}) not in walkthrough.md for {name}")
            repo_mismatches += 1
    else:
        if "Directory Archive" not in wt_content:
            print(f"MISMATCH: 'Directory Archive' not found for {name}")
            repo_mismatches += 1

    # 3. Source files
    files_str = f"{extracted['source_files']:,}"
    if files_str not in wt_content:
        print(f"MISMATCH: source_files {files_str} not in walkthrough.md for {name}")
        repo_mismatches += 1

    # 4. LOC
    loc_str = f"{extracted['LOC']:,}"
    if loc_str not in wt_content:
        print(f"MISMATCH: LOC {loc_str} not in walkthrough.md for {name}")
        repo_mismatches += 1

    # 5. Facts
    facts_str = f"{extracted['facts']:,}"
    if facts_str not in wt_content:
        print(f"MISMATCH: facts {facts_str} not in walkthrough.md for {name}")
        repo_mismatches += 1

    # 6. Graph nodes / edges
    ge_str = f"{extracted['graph_nodes']} / {extracted['graph_edges']}"
    if ge_str not in wt_content:
        print(f"MISMATCH: graph nodes/edges {ge_str} not in walkthrough.md for {name}")
        repo_mismatches += 1

    # 7. Boundaries
    bounds_str = str(extracted["boundaries"])
    # in table column
    if f"| {bounds_str} |" not in wt_content and f" {bounds_str} |" not in wt_content:
        print(f"MISMATCH: boundaries {bounds_str} not in walkthrough.md for {name}")
        repo_mismatches += 1

    # 8. Resolved / Missed imports
    imp_str = f"{extracted['resolved_imports']} / {extracted['missed_imports']}"
    if imp_str not in wt_content:
        print(f"MISMATCH: imports {imp_str} not in walkthrough.md for {name}")
        repo_mismatches += 1

    # 9. Resolution rate
    rate_str = f"{extracted['resolution_rate']:.4f}"
    if rate_str not in wt_content:
        print(f"MISMATCH: rate {rate_str} not in walkthrough.md for {name}")
        repo_mismatches += 1

    # 10. Cycles
    cyc_str = str(extracted["cycles"])
    if f"| {cyc_str} |" not in wt_content and f" {cyc_str} |" not in wt_content:
        print(f"MISMATCH: cycles {cyc_str} not in walkthrough.md for {name}")
        repo_mismatches += 1

    # 11. Diff risk
    risk_str = f"`{extracted['diff_risk']}`"
    if risk_str not in wt_content:
        print(f"MISMATCH: diff risk {risk_str} not in walkthrough.md for {name}")
        repo_mismatches += 1

    # 12. Validation targets
    tar_str = f"{extracted['validation_targets']} targets"
    if tar_str not in wt_content:
        print(f"MISMATCH: validation targets {tar_str} not in walkthrough.md for {name}")
        repo_mismatches += 1

    # 13. Read only
    if not extracted["read_only"]:
        print(f"MISMATCH: read_only was False for {name}")
        repo_mismatches += 1

    total_mismatches += repo_mismatches
    repo_verdicts[name] = "MATCH" if repo_mismatches == 0 else "MISMATCH"

print("=" * 60)
print("DOCUMENTATION <-> JSON VERIFICATION\n")
for name, verdict in repo_verdicts.items():
    print(f"{name}: {verdict}")

print(f"\nTotal fields compared: {total_fields}")
print(f"Mismatches: {total_mismatches}")
