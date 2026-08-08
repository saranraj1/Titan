"""TITAN v0.6 Git-Aware Change Intelligence Test Suite (`titan diff`).

Verifies:
- All 28 diff requirements including working-tree, staged, commit, and range diffs
- Symbol difference engine (ADDED, REMOVED, MODIFIED) with old/new snapshot comparison
- Cross-language HTTP boundary propagation
- Deterministic risk classification
- Read-only safety guarantee
- Stale index detection
"""

import hashlib
import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

from titan import cli
from titan.query.api import Titan


def _init_git_repo(repo: Path):
    """Helper to initialize a Git repository for testing."""
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Titan Test"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@titan.local"], cwd=repo, check=True, capture_output=True)


def _git_commit(repo: Path, msg: str = "commit"):
    """Helper to git add all and commit."""
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", msg], cwd=repo, check=True, capture_output=True)


def test_diff_modified_python_function(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_a = repo / "utils.py"
    f_b = repo / "main.py"
    f_a.write_text("def calculate_total(items):\n    return sum(items)\n", encoding="utf-8")
    f_b.write_text("from utils import calculate_total\ndef run():\n    return calculate_total([1, 2])\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    # Modify function in utils.py
    f_a.write_text("def calculate_total(items):\n    return sum(items) * 1.05\n", encoding="utf-8")

    res = t.diff()
    assert res["source"] == "working-tree"
    assert len(res["changed_files"]) == 1
    assert res["changed_files"][0]["path"] == "utils.py"
    assert any(s["name"] == "calculate_total" and s["status"] == "MODIFIED" for s in res["changed_symbols"])
    assert any(imp["file"] == "main.py" for imp in res["impacted_files"])


def test_diff_added_python_symbol(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_a = repo / "utils.py"
    f_a.write_text("def existing(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f_a.write_text("def existing(): pass\ndef new_helper(): pass\n", encoding="utf-8")
    t.index()  # Update index for new symbol

    res = t.diff()
    assert any(s["name"] == "new_helper" and s["status"] == "ADDED" for s in res["changed_symbols"])


def test_diff_removed_python_symbol(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_a = repo / "utils.py"
    f_b = repo / "main.py"
    f_a.write_text("def old_helper(): pass\ndef keep_me(): pass\n", encoding="utf-8")
    f_b.write_text("from utils import old_helper\ndef run(): old_helper()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    # Remove old_helper from utils.py
    f_a.write_text("def keep_me(): pass\n", encoding="utf-8")

    res = t.diff()
    assert any(s["name"] == "old_helper" and s["status"] == "REMOVED" for s in res["changed_symbols"])
    assert res["risk"] in ("HIGH", "MEDIUM")


def test_diff_critical_old_new_snapshot_comparison(tmp_path: Path):
    """Mandatory Test 27: Verify old symbol removal impact is discovered even if current index doesn't have it."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_a = repo / "lib.py"
    f_b = repo / "consumer.py"
    f_a.write_text("def old_function(): return 1\n", encoding="utf-8")
    f_b.write_text("from lib import old_function\ndef main(): return old_function()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    # Replace old_function with new_function in lib.py
    f_a.write_text("def new_function(): return 2\n", encoding="utf-8")

    res = t.diff()
    sym_statuses = {(s["name"], s["status"]) for s in res["changed_symbols"]}
    assert ("old_function", "REMOVED") in sym_statuses
    assert ("new_function", "ADDED") in sym_statuses
    assert any(imp["file"] == "consumer.py" for imp in res["impacted_files"])


def test_diff_modified_js_function(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "app.js"
    f.write_text("function compute(x) { return x * 2; }\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("function compute(x) { return x * 3; }\n", encoding="utf-8")
    res = t.diff()
    assert any(s["name"] == "compute" and s["status"] == "MODIFIED" for s in res["changed_symbols"])


def test_diff_modified_ts_function(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "service.ts"
    f.write_text("export function processData(d: number): number { return d + 1; }\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("export function processData(d: number): number { return d + 2; }\n", encoding="utf-8")
    res = t.diff()
    assert any(s["name"] == "processData" and s["status"] == "MODIFIED" for s in res["changed_symbols"])


def test_diff_modified_tsx_component(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "Button.tsx"
    f.write_text("export const Button = () => <button>Click</button>;\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("export const Button = () => <button>Submit</button>;\n", encoding="utf-8")
    res = t.diff()
    assert res["changed_files"][0]["path"] == "Button.tsx"


def test_diff_deleted_file(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_a = repo / "old_module.py"
    f_b = repo / "main.py"
    f_a.write_text("def legacy(): pass\n", encoding="utf-8")
    f_b.write_text("import old_module\ndef main(): old_module.legacy()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f_a.unlink()

    res = t.diff()
    assert any(f["path"] == "old_module.py" and f["status"] == "DELETED" for f in res["changed_files"])
    assert any(imp["file"] == "main.py" for imp in res["impacted_files"])


def test_diff_renamed_file(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_a = repo / "old_name.py"
    f_a.write_text("def helper(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    subprocess.run(["git", "mv", "old_name.py", "new_name.py"], cwd=repo, check=True, capture_output=True)

    res = t.diff(staged=True)
    assert any(f["status"] == "RENAMED" for f in res["changed_files"])


def test_diff_pure_file_rename(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "alpha.py"
    f.write_text("def func(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    subprocess.run(["git", "mv", "alpha.py", "beta.py"], cwd=repo, check=True, capture_output=True)

    res = t.diff(staged=True)
    assert len(res["changed_files"]) == 1
    assert res["changed_files"][0]["status"] == "RENAMED"


def test_diff_added_file(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_a = repo / "existing.py"
    f_a.write_text("x = 1\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f_b = repo / "new_file.py"
    f_b.write_text("def brand_new(): pass\n", encoding="utf-8")
    subprocess.run(["git", "add", "new_file.py"], cwd=repo, check=True, capture_output=True)

    res = t.diff(staged=True)
    assert any(f["path"] == "new_file.py" and f["status"] == "ADDED" for f in res["changed_files"])


def test_diff_empty_diff(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "app.py"
    f.write_text("x = 10\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    res = t.diff()
    assert len(res["changed_files"]) == 0
    assert len(res["untracked_files"]) == 0


def test_diff_untracked_file(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "tracked.py"
    f.write_text("x = 1\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    untracked = repo / "scratch_notes.py"
    untracked.write_text("def scratch(): pass\n", encoding="utf-8")

    res = t.diff()
    assert "scratch_notes.py" in res["untracked_files"]


def test_diff_cross_language_endpoint_modification(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    py_server = repo / "server.py"
    ts_client = repo / "client.ts"

    py_server.write_text("""
from fastapi import FastAPI
app = FastAPI()

@app.get('/api/users')
def get_users(): pass
""", encoding="utf-8")

    ts_client.write_text("""
import axios from 'axios';
axios.get('/api/users');
""", encoding="utf-8")

    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    # Modify endpoint route in server.py
    py_server.write_text("""
from fastapi import FastAPI
app = FastAPI()

@app.get('/api/v2/users')
def get_users(): pass
""", encoding="utf-8")

    res = t.diff()
    assert len(res["cross_language_impacts"]) > 0
    assert res["risk"] == "HIGH"


def test_diff_endpoint_method_change(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    py_server = repo / "server.py"
    ts_client = repo / "client.ts"

    py_server.write_text("""
from fastapi import FastAPI
app = FastAPI()

@app.get('/api/items')
def items(): pass
""", encoding="utf-8")

    ts_client.write_text("""
import axios from 'axios';
axios.get('/api/items');
""", encoding="utf-8")

    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    py_server.write_text("""
from fastapi import FastAPI
app = FastAPI()

@app.post('/api/items')
def items(): pass
""", encoding="utf-8")

    res = t.diff()
    assert res["risk"] == "HIGH"


def test_diff_removed_exported_symbol(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_a = repo / "auth.py"
    f_b = repo / "router.py"
    f_a.write_text("def authenticate(): pass\n", encoding="utf-8")
    f_b.write_text("from auth import authenticate\ndef login(): authenticate()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f_a.write_text("# removed authenticate\n", encoding="utf-8")

    res = t.diff()
    assert any(s["name"] == "authenticate" and s["status"] == "REMOVED" for s in res["changed_symbols"])
    assert any(imp["file"] == "router.py" for imp in res["impacted_files"])
    assert res["risk"] == "HIGH"


def test_diff_dynamic_unresolved(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "dynamic.py"
    f.write_text("getattr(module, 'dynamic_call')()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("getattr(module, 'dynamic_call_v2')()\n", encoding="utf-8")
    res = t.diff()
    assert any("Dynamic dispatch" in lim for lim in res["limitations"])


def test_diff_why_flag(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_a = repo / "a.py"
    f_b = repo / "b.py"
    f_a.write_text("def foo(): pass\n", encoding="utf-8")
    f_b.write_text("from a import foo\ndef bar(): foo()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f_a.write_text("def foo(): return 42\n", encoding="utf-8")

    res = t.diff(why=True)
    assert isinstance(res["evidence"], list)


def test_diff_json_output(tmp_path: Path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "main.py"
    f.write_text("def main(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def main(): return 1\n", encoding="utf-8")

    fake_stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    monkeypatch.setattr(sys, "stdout", fake_stdout)

    code = cli.main(["--repo", str(repo), "diff", "--json"])
    assert code == 0


def test_diff_determinism(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_a = repo / "a.py"
    f_b = repo / "b.py"
    f_a.write_text("def foo(): pass\n", encoding="utf-8")
    f_b.write_text("from a import foo\ndef bar(): foo()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f_a.write_text("def foo(): return 100\n", encoding="utf-8")

    res1 = t.diff()
    res2 = t.diff()

    assert res1 == res2


def test_diff_read_only_guarantee(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "app.py"
    f.write_text("def run(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def run(): return True\n", encoding="utf-8")

    # Capture initial SHA256 of file & git status
    hash_before = hashlib.sha256(f.read_bytes()).hexdigest()
    status_before = subprocess.run(["git", "status"], cwd=repo, capture_output=True, text=True).stdout

    t.diff()

    hash_after = hashlib.sha256(f.read_bytes()).hexdigest()
    status_after = subprocess.run(["git", "status"], cwd=repo, capture_output=True, text=True).stdout

    assert hash_before == hash_after
    assert status_before == status_after


def test_diff_stale_index_warning(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "app.py"
    f.write_text("x = 1\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    # Artificially update file mtime into future
    future_time = (t.root / "manifest.json").stat().st_mtime + 10.0
    os.utime(f, (future_time, future_time))

    res = t.diff()
    assert res["stale_index_warning"] is not None


def test_diff_paths_with_spaces(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "my file.py"
    f.write_text("def func(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def func(): return 1\n", encoding="utf-8")
    res = t.diff()
    assert len(res["changed_files"]) == 1


def test_diff_unicode_paths(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "módulo.py"
    f.write_text("def helper(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def helper(): return 2\n", encoding="utf-8")
    res = t.diff()
    assert len(res["changed_files"]) == 1


def test_diff_binary_file(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "image.png"
    f.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR_MODIFIED")
    res = t.diff()
    assert any(f["status"] == "BINARY" for f in res["changed_files"])


def test_diff_multiple_symbols_changed(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "multi.py"
    f.write_text("def func1(): pass\ndef func2(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def func1(): return 1\ndef func2(): return 2\n", encoding="utf-8")
    res = t.diff()
    changed_names = {s["name"] for s in res["changed_symbols"]}
    assert "func1" in changed_names
    assert "func2" in changed_names


def test_diff_commit_comparison(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "app.py"
    f.write_text("def v1(): pass\n", encoding="utf-8")
    _git_commit(repo, "c1")

    f.write_text("def v2(): pass\n", encoding="utf-8")
    _git_commit(repo, "c2")

    t = Titan(repo)
    t.index()

    # Compare HEAD vs HEAD~1
    res = t.diff(ref="HEAD")
    assert res["source"] == "commit:HEAD"
    assert len(res["changed_files"]) == 1


def test_diff_staged_comparison(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "staged_file.py"
    f.write_text("def orig(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def orig(): return 'staged'\n", encoding="utf-8")
    subprocess.run(["git", "add", "staged_file.py"], cwd=repo, check=True, capture_output=True)

    res = t.diff(staged=True)
    assert res["source"] == "staged"
    assert len(res["changed_files"]) == 1
    assert res["changed_files"][0]["path"] == "staged_file.py"


def test_diff_historical_commit_range(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "calc.py"
    f.write_text("def calculate(value):\n    return value * 2\n", encoding="utf-8")
    _git_commit(repo, "commit_a")

    f.write_text("def calculate(value):\n    return value * 3\n\ndef calculate_v2(value):\n    return value * 4\n", encoding="utf-8")
    _git_commit(repo, "commit_b")

    f.write_text("def calculate(value):\n    return value * 3\n", encoding="utf-8")
    _git_commit(repo, "commit_c")

    t = Titan(repo)
    t.index()

    # Commit B vs Commit A (HEAD~2..HEAD~1)
    res_b = t.diff(ref="HEAD~2..HEAD~1")
    assert res_b["source"] == "range:HEAD~2..HEAD~1"
    sym_statuses_b = {s["name"]: s["status"] for s in res_b["changed_symbols"]}
    assert sym_statuses_b.get("calculate") == "MODIFIED"
    assert sym_statuses_b.get("calculate_v2") == "ADDED"

    # Commit C vs Commit B (HEAD~1..HEAD)
    res_c = t.diff(ref="HEAD~1..HEAD")
    assert res_c["source"] == "range:HEAD~1..HEAD"
    sym_statuses_c = {s["name"]: s["status"] for s in res_c["changed_symbols"]}
    assert sym_statuses_c.get("calculate_v2") == "REMOVED"


def test_diff_working_tree_endpoint_cross_language(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    py_file = repo / "server.py"
    ts_file = repo / "client.ts"

    py_file.write_text("from fastapi import FastAPI\napp = FastAPI()\n@app.get('/api/users')\ndef get_users(): return []\n", encoding="utf-8")
    ts_file.write_text("async function fetchUsers() {\n  return await fetch('/api/users');\n}\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    # Modify endpoint line in server.py
    py_file.write_text("from fastapi import FastAPI\napp = FastAPI()\n@app.get('/api/users')\ndef get_users(): return [{'id': 1}]\n", encoding="utf-8")

    res = t.diff()
    assert res["source"] == "working-tree"
    assert len(res["changed_files"]) >= 1
    assert res["risk"] == "HIGH" or len(res["cross_language_impacts"]) > 0


def test_diff_staged_isolation(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "file.py"
    f.write_text("def base(): return 1\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    # Stage Change A
    f.write_text("def base(): return 'staged_change_a'\n", encoding="utf-8")
    subprocess.run(["git", "add", "file.py"], cwd=repo, check=True, capture_output=True)

    # Make Change B without staging
    f.write_text("def base(): return 'unstaged_change_b'\n", encoding="utf-8")

    # Staged diff should only see Change A
    res_staged = t.diff(staged=True)
    assert res_staged["source"] == "staged"
    assert len(res_staged["changed_files"]) == 1

    # Unstaged diff should see Change B
    res_work = t.diff()
    assert res_work["source"] == "working-tree"
    assert len(res_work["changed_files"]) == 1


def test_diff_rename_detection(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "old_module.py"
    f.write_text("def helper(): return 42\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    subprocess.run(["git", "mv", "old_module.py", "new_module.py"], cwd=repo, check=True, capture_output=True)

    res = t.diff(staged=True)
    assert res["source"] == "staged"
    renamed = [f for f in res["changed_files"] if f["status"] == "RENAMED"]
    assert len(renamed) == 1
    assert renamed[0]["old_path"] == "old_module.py"
    assert renamed[0]["path"] == "new_module.py"


def test_diff_deleted_file(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_leg = repo / "legacy.py"
    f_main = repo / "main.py"
    f_leg.write_text("def legacy_func(): return 'old'\n", encoding="utf-8")
    f_main.write_text("from legacy import legacy_func\ndef run(): return legacy_func()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f_leg.unlink()

    res = t.diff()
    assert res["source"] == "working-tree"
    deleted = [f for f in res["changed_files"] if f["status"] == "DELETED"]
    assert len(deleted) == 1
    assert deleted[0]["path"] == "legacy.py"
    removed_syms = [s for s in res["changed_symbols"] if s["status"] == "REMOVED"]
    assert len(removed_syms) >= 1
    assert any(s["name"] == "legacy_func" for s in removed_syms)


def test_diff_json_evidence_contract(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f1 = repo / "lib.py"
    f2 = repo / "main.py"
    f1.write_text("def compute(): return 10\n", encoding="utf-8")
    f2.write_text("from lib import compute\ndef main(): return compute()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f1.write_text("def compute(): return 20\n", encoding="utf-8")
    res = t.diff(why=False)
    assert isinstance(res["evidence"], list)
    assert len(res["evidence"]) > 0


def test_diff_read_only_guarantee(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "app.py"
    f.write_text("def init(): pass\n", encoding="utf-8")
    _git_commit(repo, "c1")

    f.write_text("def init(): return True\n", encoding="utf-8")
    _git_commit(repo, "c2")

    t = Titan(repo)
    t.index()

    titan_store = repo / ".titan"
    initial_store_files = list(titan_store.rglob("*")) if titan_store.exists() else []
    initial_hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in initial_store_files if p.is_file()}

    # Run all 4 diff modes
    t.diff()
    t.diff(staged=True)
    t.diff(ref="HEAD")
    t.diff(ref="HEAD~1..HEAD")

    # Verify .titan store contents were not modified
    for p, orig_hash in initial_hashes.items():
        assert hashlib.sha256(p.read_bytes()).hexdigest() == orig_hash

