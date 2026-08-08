# Guide: Adding a CLI Command

Step-by-step engineering procedure for adding or extending a command in the TITAN CLI (`titan`).

---

## Purpose

The TITAN CLI dispatcher lives in [`src/titan/cli.py`](../../src/titan/cli.py). This guide details how to define CLI arguments, wire up Query API invocations, format human-readable tables, support `--json` envelopes, and register exit codes.


---

## When to Use This

Use this guide when introducing a new developer analysis command or adding flags to existing CLI commands.

---

## Architectural Workflow

```text
User Command: titan mycmd <args>
       │
       ▼
src/titan/cli.py (argparse parser)
       │
       ▼
src/titan/query/api.py (Titan.mycmd())
       │
       ▼
src/titan/query/format.py (Table or JSON output)
```

---

## Step-by-Step Implementation Procedure

### Step 1: Add Query Method in `src/titan/query/api.py`

Expose the underlying query computation on the `Titan` instance:

```python
# src/titan/query/api.py
def mycmd(self, target: str) -> dict[str, Any]:
    """Execute analysis and return structured result dictionary."""
    # Run Datalog engine queries or ledger inspections
    return {"target": target, "status": "ok", "items": []}
```

### Step 2: Register Subparser in `src/titan/cli.py`

In `src/titan/cli.py`, locate `build_parser()` and add your subcommand:

```python
# src/titan/cli.py
p_mycmd = subparsers.add_parser("mycmd", help="Describe what mycmd does")
p_mycmd.add_argument("target", help="Target path or identifier")
p_mycmd.add_argument("--limit", type=int, default=20, help="Maximum items to return")
```

### Step 3: Handle Execution & Exit Codes in `main()`

In `src/titan/cli.py`, handle the parsed subcommand:

```python
if args.cmd == "mycmd":
    res = t.mycmd(args.target)
    if args.json:
        print(json.dumps(res, indent=2))
        return EXIT_OK
    
    # Format human-readable table
    print(f"Results for {args.target}:")
    # ...
    return EXIT_OK
```

### Step 4: Add Unit & Integration Tests

Add CLI invocation tests in `tests/test_titan.py::TestEndToEnd`:

```python
def test_mycmd_cli_invocation(tmp_path):
    # Test CLI output and exit code
```

---

## Verification & Checklist

- [ ] Command added to `src/titan/cli.py` with `--help` description.
- [ ] Supported both human-readable text and `--json` envelope output.
- [ ] Returned appropriate exit code (`0` for success, `5` for empty, `1` for syntax error).
- [ ] Added CLI tests in `tests/test_titan.py`.
- [ ] Documented command syntax and examples in `docs/reference/cli.md` and `USAGE.md`.
- [ ] Verified full test suite passes: `pytest -q`.
