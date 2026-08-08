"""Integration test suite for TITAN Ecosystem Adapters & Protocols.

Tests TitanAdapter, GenericAgentAdapter, and CI integrations on top of frozen Core 1.0.0.
"""

import json
import os
import shutil
import tempfile
from pathlib import Path

import pytest

from titan.adapters.base import AdapterError, TitanAdapter
from titan.adapters.protocol import (
    AGENT_PROTOCOL_VERSION,
    AgentAnalysisRequest,
    AgentAnalysisResponse,
    GenericAgentAdapter,
)
from titan.query.api import Titan


@pytest.fixture
def sample_repo(tmp_path):
    """Create a sample repository with Python and JS files for testing adapters."""
    repo = tmp_path / "sample_repo"
    repo.mkdir()

    py_file1 = repo / "module_a.py"
    py_file1.write_text("def func_a():\n    return 42\n")

    py_file2 = repo / "module_b.py"
    py_file2.write_text("from module_a import func_a\n\ndef func_b():\n    return func_a() + 1\n")

    js_file = repo / "index.js"
    js_file.write_text("const a = 10;\nfunction test() { return a; }\nmodule.exports = { test };\n")

    # Index repository
    t = Titan(repo)
    t.index()
    t.close()

    return repo


# --- TitanAdapter Tests ---


def test_adapter_status(sample_repo):
    adapter = TitanAdapter(sample_repo)
    status = adapter.get_status()
    assert status["is_indexed"] is True
    assert status["read_only"] is True
    assert "version" in status
    adapter.close()


def test_adapter_impact(sample_repo):
    adapter = TitanAdapter(sample_repo)
    impact = adapter.get_impact("module_a.py", why=True)
    assert isinstance(impact, dict)
    assert impact["total"] >= 1
    adapter.close()


def test_adapter_explain(sample_repo):
    adapter = TitanAdapter(sample_repo)
    explain = adapter.explain_symbol("module_a.py")
    assert isinstance(explain, dict)
    assert "role" in explain
    adapter.close()


def test_adapter_diff_and_validate(sample_repo):
    adapter = TitanAdapter(sample_repo)
    diff = adapter.analyze_diff()
    assert "risk" in diff
    val = adapter.validate_changes()
    assert "risk" in val
    assert "targets" in val
    adapter.close()


def test_adapter_graph_and_hotspots(sample_repo):
    adapter = TitanAdapter(sample_repo)
    graph = adapter.get_graph()
    assert "nodes" in graph
    hotspots = adapter.get_hotspots()
    assert "results" in hotspots
    cycles = adapter.get_cycles()
    assert "total" in cycles
    dead = adapter.get_dead_code()
    assert "total" in dead
    adapter.close()


def test_adapter_invalid_repo():
    with pytest.raises(AdapterError):
        TitanAdapter(Path("/nonexistent_path_xyz_12345"))


# --- GenericAgentAdapter Protocol Tests ---


def test_generic_agent_protocol_status(sample_repo):
    agent = GenericAgentAdapter(str(sample_repo))
    req = AgentAnalysisRequest(operation="status")
    resp = agent.execute(req)

    assert isinstance(resp, AgentAnalysisResponse)
    assert resp.status == "success"
    assert resp.protocol_version == AGENT_PROTOCOL_VERSION
    assert resp.result["is_indexed"] is True
    agent.adapter.close()


def test_generic_agent_protocol_get_impact(sample_repo):
    agent = GenericAgentAdapter(str(sample_repo))
    req = AgentAnalysisRequest(operation="get_impact", target="module_a.py")
    resp = agent.execute(req)

    assert resp.status == "success"
    assert resp.result["total"] >= 1
    agent.adapter.close()


def test_generic_agent_protocol_missing_target(sample_repo):
    agent = GenericAgentAdapter(str(sample_repo))
    req = AgentAnalysisRequest(operation="get_impact", target=None)
    resp = agent.execute(req)

    assert resp.status == "error"
    assert "required" in resp.error_message.lower()
    agent.adapter.close()


def test_generic_agent_protocol_to_json(sample_repo):
    agent = GenericAgentAdapter(str(sample_repo))
    resp = agent.execute({"operation": "get_graph"})
    assert resp.status == "success"

    json_str = resp.to_json()
    parsed = json.loads(json_str)
    assert parsed["protocol_version"] == AGENT_PROTOCOL_VERSION
    assert parsed["operation"] == "get_graph"
    agent.adapter.close()


def test_generic_agent_protocol_simulate_change(sample_repo):
    agent = GenericAgentAdapter(str(sample_repo))
    # File simulation
    req1 = AgentAnalysisRequest(operation="simulate_change", target="module_a.py", change_type="file")
    resp1 = agent.execute(req1)
    assert resp1.status == "success"
    assert "direct_fallout" in resp1.result

    # Symbol removal simulation
    req2 = AgentAnalysisRequest(operation="simulate_change", target="func_a", change_type="remove-symbol")
    resp2 = agent.execute(req2)
    assert resp2.status == "success"
    assert "transitive_fallout" in resp2.result

    # Endpoint simulation via dict
    resp3 = agent.execute({
        "operation": "simulate_change",
        "change_type": "change-endpoint",
        "target": "module_a.py",
    })
    assert resp3.status == "success"
    agent.adapter.close()


def test_version_compatibility_matching():
    assert TitanAdapter.verify_version_compatibility("1.0.0", "1.0.0") is True


def test_version_compatibility_mismatch():
    from titan.adapters.base import VersionMismatchError
    with pytest.raises(VersionMismatchError):
        TitanAdapter.verify_version_compatibility("1.0.0", "2.0.0")


