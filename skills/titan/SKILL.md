---
name: titan
description: Offline, deterministic, evidence-backed static code intelligence system for Python, JavaScript, TypeScript, and TSX repositories. Use for change impact analysis, diff risk scoring, architecture explanation, and target test recommendations.
---

# TITAN Code Intelligence Skill

TITAN is an **offline, deterministic, evidence-backed static code intelligence system** for Python, JavaScript, TypeScript, and TSX repositories.

Use TITAN to understand repository structure, estimate change impact, analyze Git changes, identify validation targets, explain architectural relationships, and assess change risk **before and after code modifications**.

TITAN does not execute application source code and does not replace the project's test runner.

---

## Core Operating Principle

When making non-trivial code changes, prefer this workflow:

```text
UNDERSTAND
    ↓
TITAN impact / explain
    ↓
MODIFY
    ↓
TITAN diff
    ↓
TITAN validate
    ↓
RUN TESTS
    ↓
FINAL REVIEW
```

TITAN provides static evidence.

Tests provide runtime verification.

Do not treat either as a substitute for the other.

---

# When to Use TITAN

Use TITAN when a change could affect repository behavior beyond the immediate file.

### Strong reasons to use TITAN

* modifying shared or high-fan-in code
* changing exported/public symbols
* changing APIs or HTTP endpoints
* modifying dependency-heavy modules
* refactoring across multiple files
* changing code with unknown downstream consumers
* reviewing a Git diff
* preparing a pull request
* investigating architectural relationships
* determining which tests should be checked after a change

### Usually unnecessary

Do not invoke TITAN for every trivial edit.

Examples:

* documentation-only edits
* comment changes
* obvious formatting-only changes
* isolated typo corrections
* changes where no meaningful dependency or behavioral impact exists

Use judgment.

---

# Available TITAN Operations

The supported CLI surface is:

```text
index
coverage
graph
cycles
hotspots
dead
doctor
explain
impact
simulate
plan
diff
validate
```

## `doctor`

Check repository/TITAN index health.

```bash
python -m titan.cli doctor
```

Use this when determining whether TITAN is ready to analyze the repository.

---

## `coverage`

Inspect indexing and analysis coverage.

```bash
python -m titan.cli coverage --json
```

---

## `impact`

Calculate the evidence-backed blast radius of a file or symbol.

```bash
python -m titan.cli impact src/titan/cli.py --why --json
```

Use **before modifying shared or high-impact code**.

Pay particular attention to:

* direct dependents
* transitive consumers
* cross-language boundaries
* high-fan-in relationships
* exported/public symbols

Do not assume an impact is complete when TITAN reports unresolved static analysis limitations.

---

## `explain`

Explain architectural relationships and provenance.

```bash
python -m titan.cli explain src/titan/cli.py --json
```

Use this when unfamiliar with a symbol, file, dependency, or architectural relationship.

---

## `graph`

Inspect repository dependency structure.

```bash
python -m titan.cli graph --json
```

Useful when exploring architectural topology or dependency relationships.

---

## `cycles`

Find dependency cycles.

```bash
python -m titan.cli cycles --json
```

---

## `hotspots`

Identify highly connected/hotspot areas.

```bash
python -m titan.cli hotspots --json
```

Use hotspot information when deciding whether a seemingly local change could have broader consequences.

---

## `dead`

Inspect potentially unreachable/dead code identified by TITAN's static analysis.

```bash
python -m titan.cli dead --json
```

Treat static dead-code results as evidence, not proof of runtime unreachability.

---

## `simulate`

Simulate a proposed change without modifying application source.

```bash
python -m titan.cli simulate ...
```

Use this when supported by the current task and CLI contract to reason about potential change effects before implementation.

---

## `plan`

Generate a structured change plan.

```bash
python -m titan.cli plan ...
```

Use this when a change spans multiple affected components.

---

## `diff`

Analyze Git changes.

```bash
python -m titan.cli diff --json
```

Use after modifying code.

TITAN may identify:

* changed files
* changed symbols
* affected files
* direct/transitive impact
* removed exported symbols
* cross-language HTTP boundaries
* hotspots
* risk
* analysis limitations

---

## `validate`

Generate evidence-backed validation targets.

```bash
python -m titan.cli validate --json
```

Use after code changes and before considering the change complete.

TITAN may identify:

* `MUST_CHECK`
* `SHOULD_CHECK`
* `REGRESSION_CHECK`
* architectural checks
* connected tests
* affected files

TITAN recommends what should be verified.

**It does not execute the recommended tests.**

The agent must run the relevant test commands separately.

---

# Recommended Agent Workflow

## 1. Before a Significant Change

First understand the target.

If the target is unfamiliar:

```bash
python -m titan.cli explain <target> --json
```

If the target is shared or potentially high impact:

```bash
python -m titan.cli impact <target> --why --json
```

Inspect the result before editing.

If TITAN identifies:

```text
HIGH
```

risk or substantial downstream impact, do not treat the change as isolated.

---

## 2. Make the Change

Modify only what is necessary.

Do not modify unrelated files simply because TITAN reports them as impacted.

An impacted file is a **consumer to consider**, not an instruction to edit.

---

## 3. Analyze the Resulting Diff

After the change:

```bash
python -m titan.cli diff --json
```

Review:

* changed symbols
* removed exports
* affected files
* cross-language boundaries
* risk classification
* limitations

If the result differs significantly from the intended scope, investigate before proceeding.

---

## 4. Determine Validation Targets

Run:

```bash
python -m titan.cli validate --json
```

Prioritize:

```text
MUST_CHECK
    ↓
SHOULD_CHECK
    ↓
REGRESSION_CHECK
```

Then run the appropriate project tests.

---

## 5. Final Verification

A successful TITAN analysis does **not** mean the change is automatically correct.

Before completion:

```text
TITAN evidence
+
project tests
+
manual reasoning
```

should agree with the intended change.

---

# Risk Interpretation

TITAN reports evidence-backed risk classifications.

### LOW

Generally localized or isolated impact.

Still review the diff and run relevant tests.

### MEDIUM

The change has meaningful downstream dependencies or multi-file consequences.

Inspect affected consumers and validation targets carefully.

### HIGH

Potentially significant architectural consequences.

Examples include:

* API boundary changes
* removed exported symbols
* high-fan-in hotspot changes
* substantial downstream impact
* cross-language contract changes

For HIGH-risk changes, inspect TITAN's evidence before proceeding and verify all relevant validation targets.

**Risk is not a probability of failure.**

It is TITAN's classification of the structural impact supported by its available evidence.

---

# Impact Classifications

TITAN may classify affected relationships as:

### `DIRECT`

A directly connected consumer/dependent.

### `TRANSITIVE`

A downstream consumer reached through additional dependency relationships.

### `CROSS_LANGUAGE`

A detected cross-language HTTP relationship, such as:

```text
React/TypeScript client
        ↓
HTTP request
        ↓
FastAPI endpoint
```

Treat cross-language changes as architectural contract changes.

---

# Validation Priorities

### `MUST_CHECK`

High-confidence validation targets that should be verified.

Examples include:

* directly changed files
* direct consumers
* consumers of removed exported symbols

### `SHOULD_CHECK`

Secondary/transitive consumers that should be reviewed when relevant.

### `REGRESSION_CHECK`

Connected tests or regression targets discovered from repository relationships.

TITAN recommends these targets; the agent remains responsible for actually running tests.

---

# Read-Only and Mutation Rules

TITAN has two fundamentally different operation classes.

## Query / Analysis Operations

The following operations are intended to be read-only:

```text
coverage
graph
cycles
hotspots
dead
doctor
explain
impact
simulate
plan
diff
validate
```

These operations must not modify source code, Git history, or the persistent TITAN index.

## Indexing

`titan index` is different.

Indexing intentionally creates or updates TITAN's persistent repository index.

Therefore:

```text
titan index = state-changing operation
analysis queries = read-only operations
```

Do not describe all TITAN commands as universally read-only.

---

# Offline and Execution Safety

TITAN is designed for static analysis.

It does not execute target application source code.

Do not assume that TITAN has observed runtime behavior.

TITAN operates using repository source structure, extracted facts, dependency relationships, Git metadata, and static reasoning.

The agent should still run the project's normal tests and validation commands.

---

# Unresolved Analysis

TITAN deliberately reports uncertainty rather than inventing relationships.

Examples include:

```text
dynamic getattr()
dynamic require(...)
runtime-generated URLs
dynamic dispatch
runtime reflection
```

These may appear as:

```text
unresolved
```

When unresolved analysis is reported:

1. Do not assume the dependency does not exist.
2. Do not invent a dependency either.
3. Inspect the relevant source manually.
4. Consider runtime/test evidence.
5. Mention the limitation when it materially affects the change.

This behavior is intentional.

---

# JSON Output

Prefer:

```bash
--json
```

when consuming TITAN programmatically or reasoning over structured results.

Use human-readable output when a concise interactive explanation is more useful.

Do not parse human-readable output when a stable JSON representation is available.

---

# Error Handling

If TITAN cannot answer a query:

1. Read the error.
2. Determine whether the repository is indexed.
3. Run `doctor` or `coverage` when appropriate.
4. Do not fabricate a result.
5. If the analysis remains unavailable, continue using normal repository inspection and tests.

If a target cannot be resolved, do not assume it has no impact.

---

# Agent Decision Rules

Follow these rules:

```text
IF change is significant
    → inspect impact first

IF target is unfamiliar
    → use explain

IF code was modified
    → run diff

IF diff affects meaningful code
    → run validate

IF validate recommends tests
    → run those tests

IF TITAN reports HIGH risk
    → inspect evidence before proceeding

IF TITAN reports unresolved analysis
    → investigate manually

IF TITAN and runtime tests disagree
    → investigate the disagreement

NEVER
    → treat static analysis as runtime proof
    → invent unresolved dependencies
    → assume an impacted file must be modified
    → claim tests passed without running them
```

---

# Example: Safe Refactoring Workflow

Suppose a shared Python module is about to be refactored.

### Before

```bash
python -m titan.cli explain src/example/service.py --json
python -m titan.cli impact src/example/service.py --why --json
```

Review the consumers.

### Modify

Make the intended change.

### After

```bash
python -m titan.cli diff --json
python -m titan.cli validate --json
```

Review the risk and validation targets.

### Runtime verification

Run the project's actual test suite.

### Final decision

Only consider the change complete when:

```text
intended code change
+
TITAN structural evidence
+
appropriate tests
```

are consistent.

---

# Example: Pull Request Workflow

For a pull request or significant Git change:

```bash
python -m titan.cli diff --json
python -m titan.cli validate --json
```

Review:

```text
changed symbols
affected files
risk
cross-language boundaries
validation targets
limitations
```

Then run the recommended tests.

TITAN should be treated as an architectural review signal, not an automatic approval mechanism.

---

# What TITAN Does Not Do

TITAN does not:

* execute application source code
* guarantee runtime correctness
* replace tests
* automatically fix code
* automatically modify impacted files
* prove that unresolved dynamic behavior is safe
* provide complete runtime dependency information
* infer unknown dynamic relationships with fabricated certainty

---

# Supported Languages

TITAN 1.0.0 provides static extraction support for:

```text
Python
JavaScript
TypeScript
TSX
```

Static-analysis coverage is language- and construct-dependent.

Consult TITAN documentation for supported features and known limitations.

---

# Documentation

For detailed information, consult:

- [Getting Started](file:///c:/Production%20level%20projects/TITAN/docs/getting-started/quickstart.md)
- [User Guides](file:///c:/Production%20level%20projects/TITAN/docs/guides/analyzing-changes.md)
- [Ecosystem Integrations](file:///c:/Production%20level%20projects/TITAN/docs/integrations/README.md)
- [CLI Reference](file:///c:/Production%20level%20projects/TITAN/docs/reference/cli.md)
- [Architecture Deep-Dive](file:///c:/Production%20level%20projects/TITAN/docs/architecture/overview.md)
- [Security & Privacy](file:///c:/Production%20level%20projects/TITAN/docs/security/security-model.md)

Use the official TITAN documentation as the authoritative source for detailed CLI, API, integration, and architecture behavior.

---

# Final Principle

TITAN's most important rule is:

> **Use evidence when evidence exists. Preserve uncertainty when it does not.**

TITAN helps an agent understand the architectural consequences of a change.

It does not replace engineering judgment.

The agent should use TITAN to make decisions **more informed, more targeted, and more explainable**.
