# Guide: Evolving the Agent Adapter Protocol

Engineering guide for extending or modifying the Generic Agent Protocol in `src/titan/adapters/protocol.py` without breaking existing agent contracts.

---

## Purpose

The **Generic Agent Protocol** enables AI agents (Claude Code, Codex, Cursor, custom multi-agent frameworks) to consume TITAN code intelligence via a strongly-typed JSON request/response schema.

---

## Backward Compatibility Invariants

1. **Protocol Versioning**: Any breaking change requires incrementing `AGENT_PROTOCOL_VERSION` (currently `"1.0.0"`).
2. **Backward-Compatible Request Fields**: New parameters added to `AgentAnalysisRequest` MUST have sensible defaults (e.g. `change_type: str = "file"`).
3. **Envelope Invariants**: `AgentAnalysisResponse` must always include `protocol_version`, `core_version`, `operation`, `status`, `result`, `risk`, `evidence`, and `limitations`.

---

## Step-by-Step Implementation Procedure

### Step 1: Update Request Model

In [`src/titan/adapters/protocol.py`](../../src/titan/adapters/protocol.py):

```python
@dataclass
class AgentAnalysisRequest:
    operation: Literal[...]
    target: str | None = None
    ref: str | None = None
    staged: bool = False
    why: bool = True
    # New optional field with backward-compatible default:
    new_field: str = "default_value"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AgentAnalysisRequest:
        return cls(
            operation=data.get("operation", "status"),
            target=data.get("target"),
            new_field=data.get("new_field", "default_value"),
        )
```

### Step 2: Handle Dispatch in `GenericAgentAdapter.execute()`

```python
elif op == "new_operation":
    raw = self.adapter.new_adapter_method(...)
    return self._build_response(op, "success", raw, risk="LOW")
```

### Step 3: Add Protocol Regression Tests

In [`tests/test_adapters.py`](../../tests/test_adapters.py):


```python
def test_new_operation_protocol(sample_repo):
    agent = GenericAgentAdapter(str(sample_repo))
    resp = agent.execute({"operation": "new_operation", "new_field": "val"})
    assert resp.status == "success"
    assert resp.protocol_version == AGENT_PROTOCOL_VERSION
    agent.adapter.close()
```

---

## Verification

```powershell
pytest tests/test_adapters.py -v
```
