"""Extractor contract and the fact schema. Spec section 6, frozen as schema-v1.

THE RULE THIS FILE EXISTS TO ENFORCE: an extractor emits syntax, never
semantics. It may not resolve anything that requires looking at another file.
Every cross-file question -- what does this import point at, who calls this,
is this dead -- is answered by rules in rules/core.dl.

That is not purity for its own sake. It is what makes the fact cache sound.
A batch of facts is cached under the identity of its input; if extraction
consulted a second file, the cache key would be a lie and a warm re-index
would serve stale answers. The one place this bites is relative imports, and
the fix is in extract_key() below.

SCHEMA CHANGE FROM THE DESIGN PAGES, made while writing this file:

The spec gave symbols a single global id -- defines(f, s, ...), calls(s, t, l).
Minting a global symbol id requires the module's dotted name, which requires
knowing where the package root is, which is not blob-local. So symbols are now
always a (file, name) PAIR. calls/4 replaces calls/3. The extractor no longer
resolves call targets at all; it emits callsite/selfcall/attrcall as raw text
and core.dl resolves them. This is strictly closer to ADR-003 than the spec
was, and it is what let the re-export chase become recursive.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..hashing import hash_blob

# Extractor ids are permanent. Never reuse a retired one; the cache is keyed
# on it and a reused id would resurrect facts from a different extractor.
EXT_PYTHON = 1
EXT_GIT = 2
EXT_JAVASCRIPT = 3
EXT_TYPESCRIPT = 4

VERSIONS = {EXT_PYTHON: 1, EXT_GIT: 1, EXT_JAVASCRIPT: 1, EXT_TYPESCRIPT: 1}

# arity map, checked at load time so a typo in a rule head fails loudly
BASE_SCHEMA: dict[str, int] = {
    # -- structure, derived from the manifest, not cached per blob
    "file": 4,  # f, path, lang, loc
    "module": 2,  # f, dotted
    # -- python extractor
    "defines": 5,  # f, name, kind, line, endline
    "member": 3,  # f, name, class_name
    "methname": 3,  # f, name, plain_name
    "imports": 4,
    # A `from pkg import name` edge where `name` MIGHT be a submodule. Syntax
    # cannot tell a submodule from a symbol, so this is a separate, explicitly
    # speculative predicate. It used to be folded into imports/4, which made
    # every from-import look like an unresolved module import and drove the
    # coverage metric to 0.0 on a fixture where resolution was working.
    "imports_maybe": 4,
    # Every import edge with its top-level package split out, so the rules can
    # tell "our code" from "somebody else's" without doing string surgery.
    "importroot": 4,  # f, dotted, alias, line
    "imports_symbol": 5,  # f, dotted, name, alias, line
    "reexports": 4,  # f, name, dotted, src_name
    "wildcard": 3,  # f, dotted, line
    "callsite": 4,  # f, caller, target_name, line
    "selfcall": 4,  # f, caller, method_name, line
    "attrcall": 5,  # f, caller, base_name, attr_name, line
    "inherits": 3,  # f, sub_name, super_text
    "entrypoint": 3,  # f, name, kind
    "complexity": 3,  # f, mccabe, loc
    "unresolved": 4,  # f, text, line, reason
    # -- cross-language evidence
    "endpoint": 5,  # f, method, path, handler, line
    "httpcall": 5,  # f, method, path, caller, line
    "boundary": 5,  # f, g, protocol, identifier, method
    # -- git extractor
    "commit": 3,  # c, author, ts
    "changed": 4,  # c, path, added, deleted
    # -- operator supplied config
    "layer": 2,  # f, rank
    "param": 2,  # name, value
}

KIND_FUNCTION = "function"
KIND_METHOD = "method"
KIND_CLASS = "class"
KIND_CONST = "const"
KIND_INTERFACE = "interface"
KIND_TYPE = "type"
KIND_ENUM = "enum"

HTTP_GET = "GET"
HTTP_POST = "POST"
HTTP_PUT = "PUT"
HTTP_DELETE = "DELETE"
HTTP_PATCH = "PATCH"
HTTP_HEAD = "HEAD"
HTTP_OPTIONS = "OPTIONS"
HTTP_ANY = "ANY"

HTTP_METHODS = frozenset(
    {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS", "ANY"}
)


def normalize_route(route: str) -> str:
    """Normalize an HTTP route path (strip scheme/host, query params, hash, trailing slash, ensure leading slash)."""
    p = route.strip()
    if "://" in p:
        p = p.split("://", 1)[1]
        if "/" in p:
            p = "/" + p.split("/", 1)[1]
        else:
            p = "/"
    if "?" in p:
        p = p.split("?", 1)[0]
    if "#" in p:
        p = p.split("#", 1)[0]
    if not p.startswith("/"):
        p = "/" + p
    if len(p) > 1 and p.endswith("/"):
        p = p[:-1]
    return p


REASON_EXTERNAL = "external"
REASON_DYNAMIC = "dynamic"
REASON_PARSE_ERROR = "parse_error"
REASON_RELATIVE_OUT_OF_TREE = "relative_out_of_tree"


class FactSink:
    """Collects facts and rejects unknown predicates and wrong arities.

    A silent arity mismatch shows up weeks later as an empty query result. The
    check costs one dict lookup per fact and it has already caught two of my
    own typos while writing the Python extractor.
    """

    __slots__ = ("facts", "_strict")

    def __init__(self, strict: bool = True) -> None:
        self.facts: dict[str, list[tuple[int, ...]]] = {}
        self._strict = strict

    def add(self, pred: str, *args: int) -> None:
        if self._strict:
            want = BASE_SCHEMA.get(pred)
            if want is None:
                raise KeyError(f"predicate {pred!r} is not in BASE_SCHEMA")
            if want != len(args):
                raise ValueError(f"{pred}/{want} called with {len(args)} args")
        self.facts.setdefault(pred, []).append(args)

    def count(self) -> int:
        return sum(len(v) for v in self.facts.values())


class LanguageExtractor:
    """Contract for language-specific syntax extractors.

    Language extractors emit syntax, never semantics. They inspect one file in
    isolation and record definitions, imports, calls, exports, entry points,
    and complexity into a FactSink. All cross-file resolution happens in
    Datalog rules (rules/core.dl).
    """

    language: str
    extractor_id: int
    version: int
    extensions: frozenset[str]

    def extract(
        self,
        text: str,
        relpath: str,
        intern: Any,
        loc: int,
        dotted: str | None = None,
        is_pkg: bool | None = None,
    ) -> dict[str, list[tuple[int, ...]]]:
        raise NotImplementedError


class LanguageRegistry:
    """Registry mapping file extensions and language names to LanguageExtractors."""

    def __init__(self) -> None:
        self._extractors: dict[str, LanguageExtractor] = {}
        self._by_id: dict[int, LanguageExtractor] = {}
        self._by_ext: dict[str, LanguageExtractor] = {}

    def register(self, extractor: LanguageExtractor) -> None:
        self._extractors[extractor.language.lower()] = extractor
        self._by_id[extractor.extractor_id] = extractor
        for ext in extractor.extensions:
            self._by_ext[ext.lower()] = extractor

    def for_extension(self, ext: str) -> LanguageExtractor | None:
        return self._by_ext.get(ext.lower())

    def for_path(self, path: str) -> LanguageExtractor | None:
        ext = path.rsplit(".", 1)[-1] if "." in path else ""
        if ext:
            return self.for_extension("." + ext)
        return None

    def for_language(self, language: str) -> LanguageExtractor | None:
        return self._extractors.get(language.lower())

    def for_id(self, extractor_id: int) -> LanguageExtractor | None:
        return self._by_id.get(extractor_id)

    @property
    def supported_extensions(self) -> set[str]:
        return set(self._by_ext.keys())

    @property
    def languages(self) -> list[str]:
        return list(self._extractors.keys())


DEFAULT_REGISTRY = LanguageRegistry()


def get_default_registry() -> LanguageRegistry:
    """Return the default language registry, ensuring built-in extractors are loaded."""
    from . import jsextract, pyextract, tsextract  # noqa: F401
    return DEFAULT_REGISTRY


def extract_key(content_hash: bytes, module_dotted: str) -> bytes:
    """Cache key input for a per-file extraction.

    The spec keyed the cache on content hash alone. That is wrong for Python,
    and the bug is relative imports: `from . import db` in a/pkg/x.py and in
    b/pkg/x.py are byte-identical inputs that must resolve to different
    modules. Content-only keying would serve the first file's facts for the
    second.

    So the extraction input is the content PLUS the module identity, and the
    key is the hash of both. Consequence, which I checked and accept: renaming
    a file re-extracts it, because its relative imports genuinely changed
    meaning. Moving a directory re-extracts that directory. Editing a file
    still costs exactly one extraction.
    """
    return hash_blob(content_hash + b"\x00" + module_dotted.encode("utf-8"))


def module_dotted(relpath: str) -> tuple[str, bool]:
    """Return (dotted_name, is_package_init) for a repo-relative posix path."""
    stem = relpath
    for suffix in (".pyi", ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx"):
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]
            break
    parts = [p for p in stem.split("/") if p]
    is_pkg = bool(parts) and parts[-1] in ("__init__", "index")
    if is_pkg:
        parts = parts[:-1]
    return ".".join(parts), is_pkg


PKG_INITS = frozenset(
    {
        "__init__.py",
        "index.js",
        "index.mjs",
        "index.cjs",
        "index.ts",
        "index.tsx",
        "package.json",
        "tsconfig.json",
    }
)


def module_map(paths) -> dict[str, tuple[str, bool]]:
    """Map each repo-relative path to (dotted_name, is_package_init).

    module_dotted() below works on one path and therefore cannot know where the
    source root is. It named this file "src.titan.extract.base" while every
    import of it says "titan.extract.base", which silently zeroed the import
    resolution metric. Module identity is a property of the package LAYOUT, so
    it needs the whole file set.

    The rule is CPython's: climb out of every ancestor directory that contains
    __init__.py; whatever is left above is the source root and is not part of
    the name. src/ layouts, flat layouts, and non-package test directories all
    fall out of this without configuration.
    """
    paths = list(paths)
    pkgdirs = set()
    for p in paths:
        for init_fn in PKG_INITS:
            if p == init_fn:
                pkgdirs.add("")
            elif p.endswith("/" + init_fn):
                pkgdirs.add(p[: -(len(init_fn) + 1)])

    source_roots = {pkg.rpartition("/")[0] for pkg in pkgdirs if pkg}
    out: dict[str, tuple[str, bool]] = {}
    for p in paths:
        stem = p
        for suffix in (".pyi", ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx"):
            if stem.endswith(suffix):
                stem = stem[: -len(suffix)]
                break
        parts = [x for x in stem.split("/") if x]
        if not parts:
            out[p] = ("", False)
            continue
        is_pkg = parts[-1] in ("__init__", "index")
        dirparts = parts[:-1]
        name_parts = dirparts if is_pkg else parts
        # Anchor on the HIGHEST ancestor that is a regular package. Below
        # that anchor, a directory without __init__.py is still part of the
        # name -- PEP 420 makes it a namespace subpackage, and the interpreter
        # will import app.sub.mod whether or not app/sub/__init__.py exists.
        strip = len(dirparts)
        if "" in pkgdirs:
            strip = 0
        else:
            for m in range(1, len(dirparts) + 1):
                pref = "/".join(dirparts[:m])
                if pref in pkgdirs:
                    strip = m - 1
                    break
                if pref in source_roots:
                    strip = m
                    break
            if not pkgdirs and dirparts:
                strip = 1
        out[p] = (".".join(name_parts[strip:]), is_pkg)
    return out


def resolve_relative(dotted: str, is_pkg: bool, level: int, tail: str) -> str | None:
    """CPython's relative-import arithmetic. None means it escapes the tree."""
    parts = dotted.split(".") if dotted else []
    base = parts if is_pkg else parts[:-1]
    up = level - 1
    if up > len(base):
        return None
    if up:
        base = base[: len(base) - up]
    out = base + ([tail] if tail else [])
    return ".".join(out)


def load_tsconfig(repo_dir: Path | str | None) -> tuple[dict[str, list[str]], str]:
    """Parse tsconfig.json or jsconfig.json paths at the repository root safely."""
    if repo_dir is None:
        return {}, "."
    import json
    import re
    root = Path(repo_dir)
    for fn in ("tsconfig.json", "jsconfig.json"):
        cfg_path = root / fn
        if cfg_path.is_file():
            try:
                raw = cfg_path.read_text(encoding="utf-8", errors="replace")
                # Strip comments (// and /* */)
                raw = re.sub(r"//.*", "", raw)
                raw = re.sub(r"/\*.*?\*/", "", raw, flags=re.DOTALL)
                # Strip trailing commas
                raw = re.sub(r",\s*([\]}])", r"\1", raw)
                data = json.loads(raw)
                compiler_opts = data.get("compilerOptions", {})
                base_url = compiler_opts.get("baseUrl", ".")
                paths = compiler_opts.get("paths", {})
                if isinstance(paths, dict):
                    return paths, base_url
            except Exception:
                pass
    return {}, "."


def resolve_module(
    specifier: str,
    dotted: str,
    is_pkg: bool,
    tsconfig_paths: dict[str, list[str]] | None = None,
    base_url: str = ".",
) -> tuple[str | None, str]:
    """Resolve a JS/TS import specifier to (dotted_target_module, root_package)."""
    spec = specifier.strip()
    if len(spec) >= 2 and spec[0] in ("'", '"', "`") and spec[-1] == spec[0]:
        inner = spec[1:-1]
        spec = inner.replace('\\"', '"').replace("\\'", "'")

    # Path aliases from tsconfig.json
    if tsconfig_paths and not spec.startswith("./") and not spec.startswith("../"):
        for pattern, targets in tsconfig_paths.items():
            if not targets:
                continue
            target_tmpl = targets[0]
            if pattern.endswith("/*") and spec.startswith(pattern[:-1]):
                prefix = pattern[:-1]
                remainder = spec[len(prefix) :]
                target_str = target_tmpl.replace("*", remainder)
                if target_str.startswith("./"):
                    target_str = target_str[2:]
                if target_str.startswith("src/"):
                    target_str = target_str[4:]
                for ext in (".ts", ".tsx", ".js", ".mjs", ".cjs", ".jsx"):
                    if target_str.endswith(ext):
                        target_str = target_str[: -len(ext)]
                        break
                if target_str.endswith("/index"):
                    target_str = target_str[: -len("/index")]
                dotted_target = target_str.replace("/", ".")
                return dotted_target, dotted_target
            elif pattern == spec:
                target_str = target_tmpl
                if target_str.startswith("./"):
                    target_str = target_str[2:]
                if target_str.startswith("src/"):
                    target_str = target_str[4:]
                for ext in (".ts", ".tsx", ".js", ".mjs", ".cjs", ".jsx"):
                    if target_str.endswith(ext):
                        target_str = target_str[: -len(ext)]
                        break
                if target_str.endswith("/index"):
                    target_str = target_str[: -len("/index")]
                dotted_target = target_str.replace("/", ".")
                return dotted_target, dotted_target

    if spec.startswith("./") or spec.startswith("../"):
        # Relative file import
        for ext in (".ts", ".tsx", ".js", ".mjs", ".cjs", ".jsx"):
            if spec.endswith(ext):
                spec = spec[: -len(ext)]
                break
        if spec.endswith("/index"):
            spec = spec[: -len("/index")]

        level = 0
        rem = spec
        if rem.startswith("./"):
            level = 1
            rem = rem[2:]
        elif rem.startswith("../"):
            level = 1
            while rem.startswith("../"):
                level += 1
                rem = rem[3:]

        tail = rem.replace("/", ".") if rem else ""
        target = resolve_relative(dotted, is_pkg, level, tail)
        if target is None:
            return None, ""
        root_part = target.split(".")[0] if target else ""
        return target, root_part
    else:
        # Package / third-party import
        parts = spec.split("/")
        if spec.startswith("@") and len(parts) >= 2:
            root_part = "/".join(parts[:2])
        else:
            root_part = parts[0]
        return spec, root_part
