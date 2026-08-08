# Testing Guidelines & Verification Manual

Running the 291-test regression suite using pytest.

---

## Execution

```powershell
pytest -q
```

Requires `291 / 291 PASS`.

---

## Overview

TITAN uses `pytest` to run its regression test suite. Every commit is validated against unit tests, synthetic multi-language AST extraction tests, Datalog stratifications, adversarial syntax matrices, packaging integrity checks, and local LLM integration tests.

---

## Test Execution

### 1. Running the Full Test Suite

```powershell
# Run the entire test suite quietly
pytest -q

# Run with verbose output and test names
pytest -v

# Run with test duration profiling (find slowest tests)
pytest --durations=10
```

**Success Criteria**: `291 passed, 283 subtests passed, 0 failed, 0 skipped, 0 warnings`.


---

## Which Test Should I Run When I Change X?

Use this lookup table to identify the minimal required test file before submitting changes:

| Component Changed | Primary Source Path | Minimum Verification Test Suite |
| :--- | :--- | :--- |
| **Python AST Extractor** | `src/titan/extract/pyextract.py` | `pytest tests/test_titan.py -k "PythonExtractor or extract"` |
| **JavaScript Extractor** | `src/titan/extract/jsextract.py` | `pytest tests/test_titan.py -k "JavaScriptExtractor" tests/test_js_adversarial.py` |
| **TypeScript / TSX Extractor** | `src/titan/extract/tsextract.py` | `pytest tests/test_ts_adversarial.py tests/test_cross_language.py` |
| **Git Co-Change Extractor** | `src/titan/extract/gitextract.py` | `pytest tests/test_titan.py -k "GitExtractor or cochange"` |
| **Datalog Engine & Parser** | `src/titan/datalog/` | `pytest tests/test_titan.py -k "TestDatalog or TestRealRules"` |
| **Fact Ledger & Storage** | `src/titan/ledger/` | `pytest tests/test_v05_hardening.py -k "store or locking"` |
| **Local LLM Narration & Guard** | `src/titan/narrate/` | `pytest tests/test_local_llm_integration.py tests/test_titan.py -k "Narrator"` |
| **Change Impact & Simulation** | `src/titan/query/simulation.py` | `pytest tests/test_simulation.py tests/test_planning.py` |
| **Working-Tree Diff & Risk** | `src/titan/query/diff.py` | `pytest tests/test_diff.py` |
| **Validation Intelligence** | `src/titan/query/validation.py` | `pytest tests/test_validation.py` |
| **CLI Dispatcher** | `src/titan/cli.py` | `pytest tests/test_titan.py -k "TestEndToEnd or cli"` |
| **Agent Adapter Protocol** | `src/titan/adapters/protocol.py` | `pytest tests/test_adapters.py` |
| **Packaging & Wheels** | `pyproject.toml`, `src/titan/rules/` | `pytest tests/test_packaging_integrity.py && python scratch/test_package_outside.py` |
| **CI Action & Runner** | `integrations/ci/` | `pytest tests/test_ci.py` |

---

## Test Directory Structure

```text
tests/
├── test_titan.py                # Core Datalog, Python/JS extractors, ledger, end-to-end flows
├── test_adapters.py             # TitanAdapter, GenericAgentAdapter, protocol serialization
├── test_ci.py                   # GitHub Action and CI runner integration
├── test_cross_language.py       # Polyglot Python/JS/TS endpoint and boundary analysis
├── test_diff.py                 # Working-tree Git diff risk scoring and reason attribution
├── test_explain.py              # Architectural explanation and provenance proof trees
├── test_js_adversarial.py       # JavaScript dynamic imports, prototype pollution, edge cases
├── test_local_llm_integration.py# Real loopback Ollama LLM integration & vocabulary guard
├── test_packaging_integrity.py  # Single-source-of-truth rules synchronization and wheel inspection
├── test_planning.py             # Deterministic change plan generation and inspection ordering
├── test_simulation.py           # Change fallout simulation across 5 change types
├── test_ts_adversarial.py       # 16-category TypeScript & TSX adversarial grammar matrix
├── test_v05_hardening.py        # Store concurrency locking and Windows encoding tests
└── test_validation.py           # Validation target selection and risk-aware test prioritization
```

---

## Adding a Regression Test

When fixing a bug or adding an adapter capability, follow this workflow:

1. Identify the appropriate test file in `tests/`.
2. Write a minimal failing test that reproduces the defect.
3. Apply the fix in the integration or adapter code.
4. Verify the test passes: `pytest tests/test_your_change.py -v`.
5. Run the full test suite to guarantee zero regressions: `pytest -q`.
