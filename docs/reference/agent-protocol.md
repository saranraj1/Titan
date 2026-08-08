# Generic Agent Protocol Reference

Protocol specification for `titan.adapters.protocol`.

---

## Models

- **`AgentAnalysisRequest`**: Protocol version (`"1.0.0"`), request ID, operation, repository path, parameters.
- **`AgentAnalysisResponse`**: Protocol version (`"1.0.0"`), request ID, status (`"success"` / `"error"`), operation, data payload, error payload.

---

## Next Steps

- Read **[Output Schema Reference](./output-schema.md)**.
- Read **[Exit Codes Reference](./exit-codes.md)**.
