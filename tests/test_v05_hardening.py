"""TITAN v0.5 Adversarial Test Suite & Production Readiness Audit.

Validates:
1. P1 Adversarial Python relative import cases (A, B, C, D, E, F) and zero fake dependencies
2. Concurrency & .titan store safety via StoreLock
3. P2 Custom JS/TS HTTP client instances, aliases, and false-positive prevention
4. P3 Windows CLI encoding resilience across all major commands (doctor, index, coverage, graph, cycles, hotspots, dead, impact, simulate, plan, explain)
5. Indexing determinism (Run 1 == Run 2)
"""

import io
import sys
import threading
from pathlib import Path

import pytest

from titan.extract import base
from titan.ledger.store import Ledger, StoreLock
from titan.query.api import Titan
from titan.query.simulation import ChangeSpec


def test_adversarial_p1_relative_imports_cases(tmp_path: Path):
    """Test Python relative import Cases A, B, C, D, E, F and verify no fake dependencies."""
    repo = tmp_path / "repo"
    repo.mkdir()

    # Case F: package/__init__.py and package/utils.py
    pkg_dir = repo / "package"
    pkg_dir.mkdir()
    (pkg_dir / "__init__.py").write_text("#", encoding="utf-8")
    (pkg_dir / "utils.py").write_text("def helper(): pass", encoding="utf-8")

    # Case A, B, C, D, E:
    # pkg/
    #   top_util.py
    #   a/
    #     __init__.py
    #     b/
    #       __init__.py
    #       c/
    #         __init__.py
    #         consumer.py
    #         peer.py

    c_dir = repo / "pkg" / "a" / "b" / "c"
    c_dir.mkdir(parents=True)

    (repo / "pkg" / "top_util.py").write_text("def top_func(): pass", encoding="utf-8")
    (repo / "pkg" / "a" / "__init__.py").write_text("#", encoding="utf-8")
    (repo / "pkg" / "a" / "a_util.py").write_text("def a_func(): pass", encoding="utf-8")
    (repo / "pkg" / "a" / "b" / "__init__.py").write_text("#", encoding="utf-8")
    (repo / "pkg" / "a" / "b" / "b_util.py").write_text("def b_func(): pass", encoding="utf-8")
    (repo / "pkg" / "a" / "b" / "c" / "__init__.py").write_text("#", encoding="utf-8")
    (repo / "pkg" / "a" / "b" / "c" / "peer.py").write_text("def peer_func(): pass", encoding="utf-8")

    code = """
# Case E: 1-dot from . import peer
from . import peer

# Case B: 2-dot from ..b_util
from ..b_util import b_func

# Case B: 3-dot from ...a_util
from ...a_util import a_func

# Case C: 4-dot package root traversal
from ....top_util import top_func

# Case D: 5-dot out-of-tree traversal (MUST NOT create fake dependency)
from .....outside import invalid_func

# Case F: from package import utils
from package import utils
"""
    (c_dir / "consumer.py").write_text(code, encoding="utf-8")

    t = Titan(repo)
    t.index()

    g = t.graph()
    edges = g["edges"]

    consumer = "pkg/a/b/c/consumer.py"
    peer = "pkg/a/b/c/peer.py"
    b_util = "pkg/a/b/b_util.py"
    a_util = "pkg/a/a_util.py"
    top_util = "pkg/top_util.py"
    pkg_utils = "package/utils.py"

    dep_edges = {(e["from"], e["to"]) for e in edges}

    # Verified dependencies
    assert (consumer, peer) in dep_edges
    assert (consumer, b_util) in dep_edges
    assert (consumer, a_util) in dep_edges
    assert (consumer, top_util) in dep_edges
    assert (consumer, pkg_utils) in dep_edges

    # Assert ZERO fake dependencies exist for invalid 5-dot import
    for f_from, f_to in dep_edges:
        assert "outside" not in f_to
        assert "invalid" not in f_to


def test_adversarial_store_concurrency_locking(tmp_path: Path):
    """Verify concurrent process/thread indexing safety with StoreLock."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "a.py").write_text("def foo(): pass", encoding="utf-8")
    (repo / "b.py").write_text("from a import foo\ndef bar(): foo()", encoding="utf-8")

    res_a = {}
    res_b = {}

    def run_index(res_dict):
        try:
            t = Titan(repo)
            stats = t.index()
            res_dict["stats"] = stats
            res_dict["cov"] = t.coverage()
        except Exception as e:
            res_dict["error"] = str(e)

    th1 = threading.Thread(target=run_index, args=(res_a,))
    th2 = threading.Thread(target=run_index, args=(res_b,))

    th1.start()
    th2.start()

    th1.join()
    th2.join()

    assert "error" not in res_a
    assert "error" not in res_b
    assert res_a["cov"]["resolution_rate"] == 1.0
    assert res_b["cov"]["resolution_rate"] == 1.0

    # Final store integrity check
    t_final = Titan(repo)
    final_stats = t_final.index()
    assert final_stats["facts"] > 0
    assert t_final.ledger.interner.repaired_entries == 0


def test_adversarial_p2_http_clients_aliases_false_positives(tmp_path: Path):
    """Test custom HTTP client instances, aliases, and false-positive prevention."""
    repo = tmp_path / "repo"
    repo.mkdir()

    js_code = """
import axios from 'axios';

// Instance
const client = axios.create({ baseURL: '/api' });
client.get('/users');
client.post('/users');
client.request({ url: '/users', method: 'GET' });

// Aliases & Custom Naming
const requestClient = createApiClient();
requestClient.get('/api/items');

const http = new HttpClient();
http.request({ url: '/api/data', method: 'POST' });

// Deliberately misleading cases - MUST NOT become HTTP boundaries
const cache = createCache();
cache.get('/users');

const database = createDatabase();
database.get('/users');

const user = getUser();
user.get('/profile');

const config = { get: () => '/users' };
config.get();
"""
    (repo / "app.js").write_text(js_code, encoding="utf-8")

    (repo / "server.py").write_text("""
from fastapi import FastAPI
app = FastAPI()

@app.get('/users')
def get_users(): pass

@app.post('/users')
def post_users(): pass

@app.get('/api/items')
def get_items(): pass

@app.post('/api/data')
def post_data(): pass
""", encoding="utf-8")

    t = Titan(repo)
    t.index()
    bounds = t.boundaries()

    b_paths = {b["path"] for b in bounds}
    assert "/users" in b_paths
    assert "/api/items" in b_paths
    assert "/api/data" in b_paths

    # Assert zero false positive HTTP boundaries exist
    assert "/profile" not in b_paths
    assert len(bounds) == 5


def test_adversarial_determinism_indexing(tmp_path: Path):
    """Run indexing twice on the same repository and verify Run 1 == Run 2."""
    repo = tmp_path / "repo"
    repo.mkdir()

    (repo / "main.py").write_text("import utils\ndef main(): utils.run()", encoding="utf-8")
    (repo / "utils.py").write_text("def run(): pass", encoding="utf-8")

    t1 = Titan(repo)
    s1 = t1.index()
    c1 = t1.coverage()
    g1 = t1.graph()
    sim1 = t1.simulate(ChangeSpec("file", target_file="main.py"))
    plan1 = t1.plan(ChangeSpec("file", target_file="main.py"))
    exp1 = t1.explain("main.py")

    t2 = Titan(repo)
    s2 = t2.index()
    c2 = t2.coverage()
    g2 = t2.graph()
    sim2 = t2.simulate(ChangeSpec("file", target_file="main.py"))
    plan2 = t2.plan(ChangeSpec("file", target_file="main.py"))
    exp2 = t2.explain("main.py")

    assert s1["facts"] == s2["facts"]
    assert c1 == c2
    assert g1 == g2
    assert len(sim1["direct_impacts"]) == len(sim2["direct_impacts"])
    assert len(plan1["ordered_actions"]) == len(plan2["ordered_actions"])
    assert exp1["role"] == exp2["role"]


def test_windows_cli_encoding_all_commands(tmp_path: Path, monkeypatch):
    """Test all major CLI commands under simulated cp1252 stdout encoding."""
    from titan import cli

    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "app.py").write_text("def foo(): pass", encoding="utf-8")

    # Mock stdout to simulate non-UTF8 / Windows cp1252 stream
    fake_stdout = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    monkeypatch.setattr(sys, "stdout", fake_stdout)

    # Index repository first
    cli.main(["--repo", str(repo), "index"])

    commands = [
        ["--repo", str(repo), "doctor"],
        ["--repo", str(repo), "coverage"],
        ["--repo", str(repo), "graph"],
        ["--repo", str(repo), "cycles"],
        ["--repo", str(repo), "hotspots"],
        ["--repo", str(repo), "dead"],
        ["--repo", str(repo), "impact", "app.py"],
        ["--repo", str(repo), "simulate", "file", "app.py"],
        ["--repo", str(repo), "plan", "file", "app.py"],
        ["--repo", str(repo), "explain", "app.py"],
    ]

    for cmd in commands:
        code = cli.main(cmd)
        assert code in (0, cli.EXIT_EMPTY, cli.EXIT_RECOVERED)
