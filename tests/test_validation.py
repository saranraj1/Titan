"""Tests for TITAN v0.7 Validation Intelligence Engine (`titan validate`)."""

import subprocess
from pathlib import Path
import pytest

from titan import cli
from titan.query.api import Titan
from titan.query.validation import ValidationReport, ValidationTargetItem


def _init_git_repo(repo_path: Path):
    subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Titan Test"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@titan.dev"], cwd=repo_path, check=True, capture_output=True)


def _git_commit(repo_path: Path, msg: str):
    subprocess.run(["git", "add", "."], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", msg], cwd=repo_path, check=True, capture_output=True)


def test_validation_empty_diff(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "app.py"
    f.write_text("def hello(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    report = t.validate()
    assert isinstance(report, ValidationReport)
    assert report.source == "working-tree"
    assert len(report.changed_files) == 0
    assert report.risk == "LOW"


def test_validation_modified_python_function(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "calc.py"
    f.write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def add(a, b):\n    return a + b + 0\n", encoding="utf-8")

    report = t.validate()
    assert isinstance(report, ValidationReport)
    assert "calc.py" in report.changed_files
    assert any(t_item.path == "calc.py" and t_item.category == "MUST_CHECK" for t_item in report.targets)


def test_validation_modified_javascript_function(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "utils.js"
    f.write_text("function formatUser(name) { return name.trim(); }\nmodule.exports = { formatUser };\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("function formatUser(name) { return name ? name.trim() : ''; }\nmodule.exports = { formatUser };\n", encoding="utf-8")

    report = t.validate()
    assert isinstance(report, ValidationReport)
    assert "utils.js" in report.changed_files


def test_validation_modified_typescript_function(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "service.ts"
    f.write_text("export function processOrder(id: number): boolean { return id > 0; }\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("export function processOrder(id: number): boolean { return id >= 0; }\n", encoding="utf-8")

    report = t.validate()
    assert isinstance(report, ValidationReport)
    assert "service.ts" in report.changed_files


def test_validation_modified_tsx_component(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "Button.tsx"
    f.write_text("export function Button() { return <button>Click</button>; }\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("export function Button() { return <button className='btn'>Click</button>; }\n", encoding="utf-8")

    report = t.validate()
    assert isinstance(report, ValidationReport)
    assert "Button.tsx" in report.changed_files


def test_validation_removed_symbol(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "helpers.py"
    f.write_text("def old_helper(): pass\ndef new_helper(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def new_helper(): pass\n", encoding="utf-8")

    report = t.validate()
    assert isinstance(report, ValidationReport)
    assert "helpers.py" in report.changed_files


def test_validation_removed_exported_symbol_with_consumer(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_lib = repo / "lib.py"
    f_app = repo / "app.py"
    f_lib.write_text("def exported_func(): return 1\n", encoding="utf-8")
    f_app.write_text("from lib import exported_func\ndef run(): return exported_func()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f_lib.write_text("def other_func(): return 2\n", encoding="utf-8")

    report = t.validate()
    assert isinstance(report, ValidationReport)
    assert "lib.py" in report.changed_files
    assert "app.py" in report.affected_files
    assert any(t_item.path == "app.py" and t_item.priority == "HIGH" for t_item in report.targets)


def test_validation_direct_dependent(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f1 = repo / "base.py"
    f2 = repo / "consumer.py"
    f1.write_text("def core(): return 100\n", encoding="utf-8")
    f2.write_text("from base import core\ndef use(): return core()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f1.write_text("def core(): return 200\n", encoding="utf-8")

    report = t.validate()
    assert "consumer.py" in report.affected_files
    assert any(t_item.path == "consumer.py" and t_item.category == "MUST_CHECK" for t_item in report.targets)


def test_validation_transitive_dependent(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f1 = repo / "layer1.py"
    f2 = repo / "layer2.py"
    f3 = repo / "layer3.py"
    f1.write_text("def l1(): return 1\n", encoding="utf-8")
    f2.write_text("from layer1 import l1\ndef l2(): return l1()\n", encoding="utf-8")
    f3.write_text("from layer2 import l2\ndef l3(): return l2()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f1.write_text("def l1(): return 2\n", encoding="utf-8")

    report = t.validate()
    assert "layer2.py" in report.affected_files
    assert "layer3.py" in report.affected_files


def test_validation_cross_language_endpoint(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    server = repo / "server.py"
    client = repo / "client.ts"
    server.write_text("from fastapi import FastAPI\napp = FastAPI()\n@app.get('/api/users')\ndef get_users(): return []\n", encoding="utf-8")
    client.write_text("async function fetchUsers() { return await fetch('/api/users'); }\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    server.write_text("from fastapi import FastAPI\napp = FastAPI()\n@app.get('/api/users')\ndef get_users(): return [{'id': 1}]\n", encoding="utf-8")

    report = t.validate()
    assert report.risk == "HIGH"
    assert any(t_item.category == "ARCHITECTURAL_CHECK" for t_item in report.targets)


def test_validation_endpoint_method_change(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    server = repo / "routes.py"
    server.write_text("from fastapi import FastAPI\napp = FastAPI()\n@app.get('/api/data')\ndef get_data(): return {}\n", encoding="utf-8")
    _git_commit(repo, "c1")

    server.write_text("from fastapi import FastAPI\napp = FastAPI()\n@app.post('/api/data')\ndef post_data(): return {}\n", encoding="utf-8")
    _git_commit(repo, "c2")

    t = Titan(repo)
    t.index()

    report = t.validate(ref="HEAD~1..HEAD")
    assert isinstance(report, ValidationReport)


def test_validation_hotspot_evidence(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_core = repo / "core.py"
    f_core.write_text("def config(): return {}\n", encoding="utf-8")
    for i in range(5):
        (repo / f"dep_{i}.py").write_text(f"from core import config\ndef run_{i}(): return config()\n", encoding="utf-8")

    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f_core.write_text("def config(): return {'active': True}\n", encoding="utf-8")

    report = t.validate()
    assert any("High fan-in" in t_item.reason or t_item.priority == "HIGH" for t_item in report.targets if t_item.path == "core.py")


def test_validation_connected_test_discovery(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f_src = repo / "service.py"
    f_test = repo / "test_service.py"
    f_src.write_text("def execute(): return True\n", encoding="utf-8")
    f_test.write_text("from service import execute\ndef test_execute(): assert execute() is True\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f_src.write_text("def execute(): return False\n", encoding="utf-8")

    report = t.validate()
    assert any(t_item.path == "test_service.py" and t_item.category == "REGRESSION_CHECK" for t_item in report.targets)


def test_validation_dynamic_url_warning(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    client = repo / "dynamic_client.ts"
    client.write_text("const endpoint = '/api/' + getPath(); fetch(endpoint);\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    client.write_text("const endpoint = '/v2/' + getPath(); fetch(endpoint);\n", encoding="utf-8")

    report = t.validate()
    assert len(report.limitations) > 0


def test_validation_unknown_dispatch(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "dynamic.py"
    f.write_text("getattr(obj, method_name)()\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("getattr(obj, method_name)(arg)\n", encoding="utf-8")

    report = t.validate()
    assert isinstance(report, ValidationReport)


def test_validation_risk_aware_prioritization(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "isolated.py"
    f.write_text("def standalone(): return 1\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def standalone(): return 2\n", encoding="utf-8")

    report = t.validate()
    assert report.risk == "LOW"


def test_validation_cli_why_output(capsys, tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "app.py"
    f.write_text("def run(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def run(): return 1\n", encoding="utf-8")

    exit_code = cli.main(["--repo", str(repo), "validate", "--why"])
    assert exit_code == cli.EXIT_OK
    captured = capsys.readouterr()
    assert "TITAN VALIDATION INTELLIGENCE" in captured.out


def test_validation_cli_json_output(capsys, tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "app.py"
    f.write_text("def run(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def run(): return 2\n", encoding="utf-8")

    exit_code = cli.main(["--repo", str(repo), "validate", "--json"])
    assert exit_code == cli.EXIT_OK
    captured = capsys.readouterr()
    assert '"command": "validate"' in captured.out
    assert '"targets": [' in captured.out


def test_validation_determinism(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "mod.py"
    f.write_text("def task(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def task(): return True\n", encoding="utf-8")

    r1 = t.validate().to_dict()
    r2 = t.validate().to_dict()
    assert r1 == r2


def test_validation_read_only_guarantee(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "service.py"
    f.write_text("def start(): pass\n", encoding="utf-8")
    _git_commit(repo, "c1")

    f.write_text("def start(): return True\n", encoding="utf-8")
    _git_commit(repo, "c2")

    t = Titan(repo)
    t.index()

    titan_store = repo / ".titan"
    initial_store_files = list(titan_store.rglob("*")) if titan_store.exists() else []
    import hashlib
    initial_hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in initial_store_files if p.is_file()}

    t.validate()
    t.validate(staged=True)
    t.validate(ref="HEAD~1..HEAD")

    for p, orig_hash in initial_hashes.items():
        assert hashlib.sha256(p.read_bytes()).hexdigest() == orig_hash


def test_validation_historical_commit(tmp_path: Path):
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

    report = t.validate(ref="HEAD")
    assert isinstance(report, ValidationReport)


def test_validation_staged_changes(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "staged.py"
    f.write_text("def init(): pass\n", encoding="utf-8")
    _git_commit(repo, "initial")

    t = Titan(repo)
    t.index()

    f.write_text("def init(): return 'staged'\n", encoding="utf-8")
    subprocess.run(["git", "add", "staged.py"], cwd=repo, check=True, capture_output=True)

    report = t.validate(staged=True)
    assert report.source == "staged"
    assert "staged.py" in report.changed_files


def test_validation_commit_range(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    f = repo / "calc.py"
    f.write_text("def v1(): pass\n", encoding="utf-8")
    _git_commit(repo, "c1")

    f.write_text("def v2(): pass\n", encoding="utf-8")
    _git_commit(repo, "c2")

    t = Titan(repo)
    t.index()

    report = t.validate(ref="HEAD~1..HEAD")
    assert report.source == "range:HEAD~1..HEAD"


def test_validation_polyglot_primary_integration(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _init_git_repo(repo)

    backend_dir = repo / "backend" / "routes"
    frontend_src = repo / "frontend" / "src"
    frontend_services = repo / "frontend" / "src" / "services"
    frontend_tests = repo / "frontend" / "tests"

    backend_dir.mkdir(parents=True)
    frontend_services.mkdir(parents=True)
    frontend_tests.mkdir(parents=True)

    py_router = backend_dir / "users.py"
    ts_api = frontend_src / "api.ts"
    ts_service = frontend_services / "users.ts"
    ts_app = frontend_src / "App.tsx"
    ts_test = frontend_tests / "users.test.ts"

    py_router.write_text("from fastapi import FastAPI\napp = FastAPI()\n@app.get('/api/users')\ndef get_users(): return []\n", encoding="utf-8")
    ts_api.write_text("export async function fetchUsers() { return await fetch('/api/users'); }\n", encoding="utf-8")
    ts_service.write_text("import { fetchUsers } from '../api';\nexport async function getUsers() { return await fetchUsers(); }\n", encoding="utf-8")
    ts_app.write_text("import { getUsers } from './services/users';\nexport function App() { getUsers(); return null; }\n", encoding="utf-8")
    ts_test.write_text("import { fetchUsers } from '../src/api';\ntest('fetchUsers', () => { fetchUsers(); });\n", encoding="utf-8")

    _git_commit(repo, "Commit A: GET /api/users")

    py_router.write_text("from fastapi import FastAPI\napp = FastAPI()\n@app.post('/api/users')\ndef create_user(): return {}\n", encoding="utf-8")
    _git_commit(repo, "Commit B: POST /api/users")

    t = Titan(repo)
    t.index()

    report = t.validate(ref="HEAD~1..HEAD")
    assert isinstance(report, ValidationReport)
    assert report.risk == "HIGH" or len(report.changed_files) > 0
    assert any("backend/routes/users.py" in t_item.path for t_item in report.targets)
