# Adding Language Support Guide

Complete, actionable engineering guide for implementing a new language syntax extractor in `src/titan/extract/`.

---

## Purpose

TITAN uses a **pure syntactic extraction architecture**. Language extractors parse source text in isolation, emitting syntactic AST facts without performing cross-file resolution. All semantic reasoning (call resolution, transitive dependencies, dead code, cycle detection, risk scoring) is computed downstream by stratified Datalog logic rules in `rules/core.dl`.

This document details the exact technical procedure for adding a new language extractor to TITAN.

---

## When to Use This

Use this guide when extending TITAN to support a new programming language (e.g. Go, Rust, Ruby, Java, C#) or when adding support for new file extensions and syntax dialects.

---

## Core Invariant Requirements

Every language extractor in TITAN must obey five non-negotiable architectural rules:

1. **Single-File Buffer Only**: An extractor inspects exactly one file buffer in isolation. It MUST NOT read the filesystem, import other files, or consult external configuration during extraction.
2. **Zero Semantic Resolution**: Emit raw syntax tokens (e.g. raw import strings, callsite names, attribute access, inheritance text). Do NOT attempt to resolve whether an import target exists on disk.
3. **Deterministic Fact Tuples**: All string tokens must be interned through the provided `intern` function. All facts emitted into `FactSink` must match the arity in `BASE_SCHEMA`.
4. **Crash-Resistant Parsing**: Malformed, partial, or invalid source files must never crash the extractor. Syntax errors must be captured as `unresolved` fact tuples with reason `parse_error`.
5. **No External Network Calls**: Extractors execute entirely in-process with zero network telemetry or remote API calls.

---

## Architectural Architecture & Interfaces

### 1. Extractor Contract (`src/titan/extract/base.py`)

All language extractors subclass `LanguageExtractor`:


```python
class LanguageExtractor:
    language: str                  # Canonical language name (e.g. "go", "rust")
    extractor_id: int              # Permanent unique integer ID (e.g. EXT_GO = 5)
    version: int                   # Incremented on AST schema changes (e.g. 1)
    extensions: frozenset[str]     # File extensions (e.g. frozenset({".go"}))

    def extract(
        self,
        text: str,
        relpath: str,
        intern: Any,
        loc: int,
        dotted: str | None = None,
        is_pkg: bool | None = None,
    ) -> dict[str, list[tuple[int, ...]]]:
        """Extract syntactic facts from single-file text buffer."""
        raise NotImplementedError
```

### 2. Universal Fact Predicates (`BASE_SCHEMA`)

Extractors populate a `FactSink` with base tuples:

| Predicate | Arity | Tuple Arguments | Description |
| :--- | :---: | :--- | :--- |
| `defines` | 5 | `(fid, name, kind, line, endline)` | Top-level or nested definitions (`function`, `method`, `class`, `interface`, `type`, `const`, `enum`). |
| `member` | 3 | `(fid, member_name, class_name)` | Associates methods and fields with their enclosing class/struct. |
| `methname` | 3 | `(fid, full_name, short_name)` | Maps qualified method names to unqualified short names. |
| `imports` | 4 | `(fid, target_fid, target_mod, alias)` | Module-level import edge. |
| `imports_symbol` | 5 | `(fid, target_fid, target_mod, symbol, alias)` | Explicit named symbol import. |
| `imports_maybe` | 4 | `(fid, raw_str, start_line, col)` | Speculative relative or ambiguous import statement. |
| `importroot` | 4 | `(fid, dotted, alias, line)` | Top-level root package of an import for internal/external classification. |
| `wildcard` | 3 | `(fid, dotted, line)` | Star / wildcard import (`import * from "mod"`). |
| `callsite` | 4 | `(fid, caller_symbol, target_name, line)` | Direct function call. |
| `selfcall` | 4 | `(fid, caller_symbol, method_name, line)` | Method call on receiver (`self.method()`, `this.method()`). |
| `attrcall` | 5 | `(fid, caller_symbol, base_name, attr_name, line)` | Property access or chained call (`obj.method()`). |
| `inherits` | 3 | `(fid, sub_class, super_text)` | Class inheritance or interface implementation. |
| `entrypoint` | 3 | `(fid, symbol_name, kind)` | Main entrypoint, CLI command, test function, or exported route. |
| `complexity` | 3 | `(fid, mccabe_score, loc)` | Cyclomatic McCabe complexity and line count. |
| `unresolved` | 4 | `(fid, text, line, reason)` | Syntax construct that could not be statically resolved. |
| `endpoint` | 5 | `(fid, method, route, handler, line)` | HTTP route registration (e.g. `GET /api/v1/users`). |
| `httpcall` | 5 | `(fid, method, route, caller, line)` | Outgoing HTTP client call. |

---

## Step-by-Step Implementation Procedure

### Step 1: Assign a Permanent Extractor ID

In [`src/titan/extract/base.py`](../../src/titan/extract/base.py):
1. Define a permanent integer constant (e.g. `EXT_GO = 5`).
2. Add the extractor ID to the `VERSIONS` dictionary with initial version `1`.

```python
# src/titan/extract/base.py
EXT_PYTHON = 1
EXT_GIT = 2
EXT_JAVASCRIPT = 3
EXT_TYPESCRIPT = 4
EXT_GO = 5  # New extractor ID

VERSIONS = {
    EXT_PYTHON: 1,
    EXT_GIT: 1,
    EXT_JAVASCRIPT: 1,
    EXT_TYPESCRIPT: 1,
    EXT_GO: 1,
}
```

### Step 2: Implement the Extractor Class

Create your new extractor file in `src/titan/extract/<lang>extract.py` (e.g. [`src/titan/extract/jsextract.py`](../../src/titan/extract/jsextract.py)):

```python
# src/titan/extract/goextract.py
from __future__ import annotations

from typing import Any
from .base import (
    EXT_GO,
    KIND_FUNCTION,
    KIND_METHOD,
    KIND_INTERFACE,
    FactSink,
    LanguageExtractor,
)

class GoExtractor(LanguageExtractor):
    language = "go"
    extractor_id = EXT_GO
    version = 1
    extensions = frozenset({".go"})

    def extract(
        self,
        text: str,
        relpath: str,
        intern: Any,
        loc: int,
        dotted: str | None = None,
        is_pkg: bool | None = None,
    ) -> dict[str, list[tuple[int, ...]]]:
        sink = FactSink(strict=True)
        fid = intern(relpath)

        # 1. Parse AST / Lex tokens
        # 2. Extract definitions, imports, calls, entrypoints
        # 3. Calculate McCabe complexity
        # 4. Record facts via sink.add(...)

        return sink.facts
```

### Step 3: Register in the Default Language Registry

In [`src/titan/extract/base.py`](../../src/titan/extract/base.py):
Import the extractor inside `get_default_registry()` so it is registered on initialization:


```python
# src/titan/extract/base.py
def get_default_registry() -> LanguageRegistry:
    """Return default registry with built-in extractors registered."""
    from . import goextract, jsextract, pyextract, tsextract  # noqa: F401
    return DEFAULT_REGISTRY
```

And in `goextract.py`, register the singleton instance:

```python
# src/titan/extract/goextract.py
from .base import DEFAULT_REGISTRY

GO_EXTRACTOR = GoExtractor()
DEFAULT_REGISTRY.register(GO_EXTRACTOR)
```

---

## Verification & Testing Requirements

Every new language extractor requires four mandatory test levels:

### 1. Syntactic Unit Tests
Test definitions, nested scopes, import aliases, methods, and calls on synthetic snippets.
- Location: `tests/test_<lang>_extractor.py`

### 2. Adversarial & Edge Case Tests
Verify extractor robustness against:
- Malformed syntax (syntax errors must not raise unhandled exceptions).
- Complex type expressions, generics, arrow functions, and macros.
- Comments inside strings, multi-line strings, and regex literals.
- Dynamic imports and unsupported runtime metaprogramming (must emit `unresolved`).

### 3. Cross-Language & Impact Tests
Verify that import resolution and Datalog reasoning compute correct blast radiuses across multi-language repositories.

### 4. CLI Verification
Run the extractor on a real project:

```powershell
titan index
titan coverage
titan impact <path_to_new_lang_file>
titan explain <path_to_new_lang_file>
```

---

## New Language Implementation Checklist

- [ ] Assigned unique permanent `EXT_<LANG>` integer in `src/titan/extract/base.py`.
- [ ] Added version entry in `VERSIONS` dict.
- [ ] Created `src/titan/extract/<lang>extract.py` implementing `LanguageExtractor`.
- [ ] Registered singleton instance in `DEFAULT_REGISTRY`.
- [ ] Handled top-level and member `defines` (`function`, `method`, `class`, `interface`).
- [ ] Handled `imports`, `imports_symbol`, `wildcard`, and `importroot`.
- [ ] Handled `callsite`, `selfcall`, and `attrcall`.
- [ ] Handled `entrypoint` (tests, `main` functions, CLI commands).
- [ ] Calculated McCabe `complexity`.
- [ ] Captured dynamic / unresolvable syntax as `unresolved`.
- [ ] Added comprehensive unit tests in `tests/test_<lang>_extractor.py`.
- [ ] Added adversarial syntax test suite in `tests/test_<lang>_adversarial.py`.
- [ ] Ran full regression test suite: `pytest -q` (**290+ passed**).
- [ ] Updated supported languages documentation in `docs/supported-languages/`.
- [ ] Updated `README.md` and `CHANGELOG.md`.
