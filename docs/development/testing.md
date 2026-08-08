# Testing Guidelines & Regression Suite

TITAN maintains a comprehensive regression test suite comprising 282 automated unit, integration, adversarial, and adapter test cases.

---

## Running the Test Suite

Execute pytest from PowerShell:

```powershell
$env:PYTHONPATH="src"
python -m pytest tests/
```

### Expected Output

```text
============================= test session starts =============================
platform win32 -- Python 3.11.5, pytest-9.0.3, pluggy-1.6.0
collected 282 items

tests\test_adapters.py ............                                      [  4%]
tests\test_ci.py ...                                                     [  5%]
tests\test_cross_language.py ........                                    [  8%]
tests\test_diff.py .................................                     [ 19%]
tests\test_explain.py ......                                             [ 21%]
tests\test_js_adversarial.py ........................................... [ 37%]
.......                                                                  [ 39%]
tests\test_planning.py .........                                         [ 42%]
tests\test_simulation.py ..........                                      [ 46%]
tests\test_titan.py .................................................... [ 64%]
...................................................                      [ 82%]
tests\test_ts_adversarial.py ...................                         [ 89%]
tests\test_v05_hardening.py .....                                        [ 91%]
tests\test_validation.py ........................                        [100%]

============================ 282 passed in 40.21s =============================
```

---

## Test Suite Modules

| Test Module | Coverage Scope |
| :--- | :--- |
| `test_titan.py` | Core engine indexing, Datalog fixed-point evaluation, ledger persistence |
| `test_adapters.py` | Generic Agent Protocol version negotiation, error handling, payload serialization |
| `test_ci.py` | Local CI runner execution, JSON reports, PR Markdown summaries, `--fail-on-risk` policy |
| `test_cross_language.py` | Python, JavaScript, TypeScript, TSX cross-language resolution |
| `test_diff.py` | Working-tree diff impact and risk level calculation |
| `test_explain.py` | Symbol architectural explanation and proof tree generation |
| `test_js_adversarial.py` | Pathological JavaScript parsing edge cases |
| `test_ts_adversarial.py` | Pathological TypeScript/TSX parsing edge cases |
| `test_planning.py` | Change planning phase ordering (`titan plan`) |
| `test_simulation.py` | Hypothetical change simulation (`titan simulate`) |
| `test_validation.py` | Targeted test validation target selection (`titan validate`) |
| `test_v05_hardening.py` | Store corruption recovery and SIGKILL crash resilience |

---

## Testing Principles

1. **Zero Flakiness**: All tests execute deterministically against local mock repositories without external network dependencies.
2. **Zero Failures Allowed**: 282/282 test cases must pass before any release tagging or package distribution.

---

## Next Steps

- Read **[Release Process Guide](file:///c:/Production%20level%20projects/TITAN/docs/development/release-process.md)**.
- Explore **[Contributing Guidelines](file:///c:/Production%20level%20projects/TITAN/CONTRIBUTING.md)**.
