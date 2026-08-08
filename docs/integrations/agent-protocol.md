# Generic Agent Protocol Specification

TITAN implements a strongly-typed JSON protocol in `titan.adapters.protocol` to enable autonomous AI agents and external platforms to query code intelligence programmatically.

---

## Protocol Overview

- **Protocol Version**: `1.0.0`
- **Serialization Format**: JSON
- **Encoding**: UTF-8
- **Transport**: Standard I/O (stdio) or JSON IPC

---

## Request Model (`AgentAnalysisRequest`)

Every request payload sent to TITAN must conform to the following JSON structure:

```json
{
  "protocol_version": "1.0.0",
  "request_id": "req-12345",
  "operation": "impact",
  "repository_path": "C:\\path\\to\\repo",
  "parameters": {
    "target_path": "src/app.py",
    "include_proof": true
  }
}
```

### Supported Operations

- `index`: Trigger repository indexing.
- `coverage`: Query extraction coverage statistics.
- `impact`: Query impact radius for target path.
- `explain`: Query architectural explanation.
- `diff`: Query active working-tree change risk.
- `validate`: Query recommended validation targets.

---

## Response Model (`AgentAnalysisResponse`)

TITAN returns responses using a unified envelope structure:

### Successful Response Example

```json
{
  "protocol_version": "1.0.0",
  "request_id": "req-12345",
  "status": "success",
  "operation": "impact",
  "data": {
    "target": "src/app.py",
    "total": 2,
    "results": [
      { "file": "src/api.py", "score": 0.85 },
      { "file": "tests/test_api.py", "score": 0.74 }
    ]
  },
  "error": null
}
```

### Error Response Example

```json
{
  "protocol_version": "1.0.0",
  "request_id": "req-12345",
  "status": "error",
  "operation": "impact",
  "data": null,
  "error": {
    "code": "UNSUPPORTED_OPERATION",
    "message": "Operation 'invalid_op' is not supported in protocol 1.0.0"
  }
}
```

---

## Version Compatibility Negotiation

- **Matching Version (`1.0.0` -> `1.0.0`)**: Requests process cleanly.
- **Compatible Minor (`1.x` -> `1.0`)**: Backwards-compatible processing.
- **Major Version Mismatch (`2.0` -> `1.0`)**: Deterministically rejected with `VersionMismatchError`.

---

## Next Steps

- Explore **[CLI Technical Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/cli.md)**.
- Read **[Python API Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/python-api.md)**.
