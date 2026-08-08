# Your First Analysis

Walkthrough of a real-world analysis scenario using TITAN on a sample repository.

---

## The Scenario

You are assigned to refactor a core module (`src/auth/session.py`).

Questions to answer:
1. What breaks if I change `src/auth/session.py`?
2. What files are historically co-changed with this module?
3. What tests do I need to run after editing?

---

## Step 1: Indexing & Coverage

```powershell
titan index
titan coverage
```

---

## Step 2: Pre-Change Impact Radius Analysis

```powershell
titan impact src/auth/session.py --why
```

---

## Step 3: Post-Change Risk & Validation Assessment

After editing `src/auth/session.py`:

```powershell
titan diff
titan validate
```

Execute the recommended target test files using your test runner (`pytest`).

---

## Next Steps

- Explore **[Core Concepts](./concepts.md)**.
- Read **[Analyzing Code Changes](../guides/analyzing-changes.md)**.
