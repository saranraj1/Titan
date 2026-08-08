# Agent Protocol Technical Reference

Technical reference specification for the Generic Agent Protocol (`titan.adapters.protocol`).

---

## Protocol Models

```python
from titan.adapters.protocol import AgentAnalysisRequest, AgentAnalysisResponse
```

### Request Structure (`AgentAnalysisRequest`)

- `protocol_version`: `"1.0.0"`
- `request_id`: String identifier
- `operation`: String (`index`, `coverage`, `impact`, `explain`, `diff`, `validate`)
- `repository_path`: Absolute path string
- `parameters`: Key-value parameters dictionary

### Response Structure (`AgentAnalysisResponse`)

- `protocol_version`: `"1.0.0"`
- `request_id`: Matching request identifier
- `status`: `"success"` or `"error"`
- `operation`: Target operation
- `data`: Operational data dictionary
- `error`: Error payload dictionary or `null`

---

## Version Compatibility

The protocol enforces major-version compatibility:
- Protocol `1.0.0` handles requests with `protocol_version: "1.x"`.
- Requests specifying major version mismatch (e.g. `2.0.0`) return `status: "error"` with `VersionMismatchError`.

---

## Next Steps

- Explore **[Agent Protocol Integration Guide](file:///c:/Production%20level%20projects/TITAN/docs/integrations/agent-protocol.md)**.
- Read **[CLI Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/cli.md)**.
