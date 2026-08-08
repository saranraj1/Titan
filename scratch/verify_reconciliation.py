import json
from pathlib import Path

val_path = Path("scratch/validation_summary.json")
assert val_path.exists(), "validation_summary.json missing"
data = json.load(open(val_path, encoding="utf-8"))
assert len(data) == 6, f"Expected 6 repos, found {len(data)}"

wt_path = Path(r"C:\Users\tamil\.gemini\antigravity-ide\brain\d8ee970d-7fa9-489f-b62d-072593acd08f\walkthrough.md")
assert wt_path.exists(), "walkthrough.md missing"
wt_content = wt_path.read_text(encoding="utf-8")

for name, v in data.items():
    assert name in wt_content, f"{name} missing from walkthrough.md"
    assert f"{v['source_files']:,}" in wt_content, f"{name} file count mismatch"
    assert f"{v['loc']:,}" in wt_content, f"{name} loc mismatch"
    assert f"{v['facts']:,}" in wt_content, f"{name} facts mismatch"
    assert f"{v['graph_nodes']} / {v['graph_edges']}" in wt_content, f"{name} graph mismatch"
    assert f"{v['coverage']['internal_imports_resolved']} / {v['coverage']['internal_imports_missed']}" in wt_content, f"{name} imports mismatch"
    assert f"{v['coverage']['resolution_rate']:.4f}" in wt_content, f"{name} rate mismatch"
    assert f"{len(v.get('validate_res', {}).get('targets', []))} targets" in wt_content, f"{name} targets mismatch"

print("=" * 60)
print("100% PROGRAMMATIC VERIFICATION SUCCESSFUL")
print("All 6 repository metrics in walkthrough.md match validation_summary.json exactly.")
print("=" * 60)
