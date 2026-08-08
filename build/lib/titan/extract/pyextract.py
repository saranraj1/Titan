"""Python extractor. Spec section 9, ADR-005 (stdlib ast, not tree-sitter).

Why stdlib ast and not tree-sitter: tree-sitter gives a concrete syntax tree
that is error-tolerant and language-agnostic. Neither property helps here.
We are not building an editor, we do not need to parse broken files (a file
that does not compile has no meaningful architecture to report), and we only
support one language in v1. What we DO need is scope and binding structure,
which `ast` gives directly and tree-sitter makes you rebuild. Zero dependency,
and the parser is maintained by the people who define the language.

What this file deliberately does NOT do: resolve anything. Not imports, not
call targets, not base classes. It records the text it saw and where. Every
join happens in core.dl. When a resolution is wrong I fix a rule and re-derive
in milliseconds instead of re-extracting the repository.
"""

from __future__ import annotations

import ast

from . import base
from .base import FactSink

ENTRY_DECORATORS = (
    "route",
    "command",
    "group",
    "task",
    "get",
    "post",
    "put",
    "delete",
    "patch",
    "websocket",
    "cli",
    "main",
)

_DECISION_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.ExceptHandler,
    ast.Assert,
    ast.With,
    ast.AsyncWith,
    ast.IfExp,
    ast.match_case,
)


def _dotted(node: ast.AST) -> str | None:
    """Flatten a.b.c into 'a.b.c'. Returns None for anything computed."""
    parts: list[str] = []
    cur = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
        return ".".join(reversed(parts))
    return None


class _Visitor(ast.NodeVisitor):
    def __init__(self, sink: FactSink, intern, fid: int, dotted: str, is_pkg: bool) -> None:
        self.s = sink
        self.i = intern
        self.fid = fid
        self.dotted = dotted
        self.is_pkg = is_pkg
        self.scope: list[str] = []  # qualname components
        self.class_stack: list[str] = []  # enclosing class qualnames
        self.func_stack: list[str] = []  # enclosing function qualnames
        self.exports: set[str] = set()
        self.has_main_guard = False
        self.mccabe = 1

    # -- helpers ------------------------------------------------------

    def _qual(self, name: str) -> str:
        return ".".join(self.scope + [name])

    def _caller(self) -> str:
        # A call at module level is attributed to the pseudo-symbol
        # "<module>". Without it, module-level calls vanish from the call
        # graph and every module-level bootstrap looks dead.
        return self.func_stack[-1] if self.func_stack else "<module>"

    def _count_decisions(self, node: ast.AST) -> None:
        for child in ast.walk(node):
            if isinstance(child, _DECISION_NODES):
                self.mccabe += 1
            elif isinstance(child, ast.BoolOp):
                self.mccabe += len(child.values) - 1
            elif isinstance(child, (ast.comprehension,)):
                self.mccabe += 1 + len(child.ifs)

    # -- definitions --------------------------------------------------

    def _visit_func(self, node) -> None:
        qual = self._qual(node.name)
        kind = base.KIND_METHOD if self.class_stack else base.KIND_FUNCTION
        qid = self.i.intern(qual)
        self.s.add(
            "defines",
            self.fid,
            qid,
            self.i.intern(kind),
            node.lineno,
            getattr(node, "end_lineno", node.lineno) or node.lineno,
        )
        self.s.add("methname", self.fid, qid, self.i.intern(node.name))
        if self.class_stack:
            self.s.add("member", self.fid, qid, self.i.intern(self.class_stack[-1]))
        for dec in node.decorator_list:
            target = dec.func if isinstance(dec, ast.Call) else dec
            text = _dotted(target)
            if text and text.rsplit(".", 1)[-1] in ENTRY_DECORATORS:
                self.s.add("entrypoint", self.fid, qid, self.i.intern("route"))

            # Server HTTP route endpoint recognition (FastAPI, Flask, Quart, router decorators)
            if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
                attr_name = dec.func.attr.lower()
                if attr_name in ("get", "post", "put", "delete", "patch", "head", "options"):
                    if dec.args:
                        first_arg = dec.args[0]
                        if isinstance(first_arg, ast.Constant) and isinstance(first_arg.value, str):
                            norm_path = base.normalize_route(first_arg.value)
                            self.s.add(
                                "endpoint",
                                self.fid,
                                self.i.intern(attr_name.upper()),
                                self.i.intern(norm_path),
                                qid,
                                node.lineno,
                            )
                        else:
                            self.s.add(
                                "unresolved",
                                self.fid,
                                self.i.intern("dynamic_http_endpoint"),
                                node.lineno,
                                self.i.intern(base.REASON_DYNAMIC),
                            )
                elif attr_name in ("route", "api_route"):
                    if dec.args:
                        first_arg = dec.args[0]
                        if isinstance(first_arg, ast.Constant) and isinstance(first_arg.value, str):
                            norm_path = base.normalize_route(first_arg.value)
                            methods = ["GET"]
                            for kw in dec.keywords:
                                if kw.arg == "methods" and isinstance(
                                    kw.value, (ast.List, ast.Tuple, ast.Set)
                                ):
                                    methods = [
                                        el.value.upper()
                                        for el in kw.value.elts
                                        if isinstance(el, ast.Constant)
                                        and isinstance(el.value, str)
                                    ]
                            for m in methods:
                                self.s.add(
                                    "endpoint",
                                    self.fid,
                                    self.i.intern(m),
                                    self.i.intern(norm_path),
                                    qid,
                                    node.lineno,
                                )
                        else:
                            self.s.add(
                                "unresolved",
                                self.fid,
                                self.i.intern("dynamic_http_endpoint"),
                                node.lineno,
                                self.i.intern(base.REASON_DYNAMIC),
                            )

        if node.name.startswith("test_") or node.name == "main":
            self.s.add(
                "entrypoint",
                self.fid,
                qid,
                self.i.intern("test" if node.name.startswith("test_") else "main"),
            )
        # Dunders are called by the interpreter, not by name. Nothing in the
        # call graph will ever reach __init__ or __enter__, so without this they
        # all show up as dead and the report is noise.
        if (
            len(node.name) > 4
            and node.name.startswith("__")
            and node.name.endswith("__")
        ):
            self.s.add("entrypoint", self.fid, qid, self.i.intern("dunder"))
        self.scope.append(node.name)
        self.func_stack.append(qual)
        self.generic_visit(node)
        self.func_stack.pop()
        self.scope.pop()

    visit_FunctionDef = _visit_func
    visit_AsyncFunctionDef = _visit_func

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        qual = self._qual(node.name)
        qid = self.i.intern(qual)
        self.s.add(
            "defines",
            self.fid,
            qid,
            self.i.intern(base.KIND_CLASS),
            node.lineno,
            getattr(node, "end_lineno", node.lineno) or node.lineno,
        )
        self.s.add("methname", self.fid, qid, self.i.intern(node.name))
        if self.class_stack:
            self.s.add("member", self.fid, qid, self.i.intern(self.class_stack[-1]))
        for b in node.bases:
            text = _dotted(b)
            if text:
                self.s.add("inherits", self.fid, qid, self.i.intern(text))
            else:
                self.s.add(
                    "unresolved",
                    self.fid,
                    self.i.intern("base-expr"),
                    node.lineno,
                    self.i.intern(base.REASON_DYNAMIC),
                )
        self.scope.append(node.name)
        self.class_stack.append(qual)
        self.generic_visit(node)
        self.class_stack.pop()
        self.scope.pop()

    def visit_Assign(self, node: ast.Assign) -> None:
        if not self.scope:
            for t in node.targets:
                if isinstance(t, ast.Name):
                    if t.id == "__all__":
                        self._read_all(node.value)
                    elif t.id.isupper():
                        self.s.add(
                            "defines",
                            self.fid,
                            self.i.intern(t.id),
                            self.i.intern(base.KIND_CONST),
                            node.lineno,
                            node.lineno,
                        )
        self.generic_visit(node)

    def _read_all(self, value: ast.AST) -> None:
        if isinstance(value, (ast.List, ast.Tuple, ast.Set)):
            for el in value.elts:
                if isinstance(el, ast.Constant) and isinstance(el.value, str):
                    self.exports.add(el.value)

    # -- imports ------------------------------------------------------

    def _importroot(self, dotted: str, lineno: int) -> None:
        """Record the import target plus its top-level package.

        Split here rather than in the rules because Datalog has no string
        operations, and I would rather add one fact than one builtin.
        """
        if not dotted:
            return
        self.s.add(
            "importroot",
            self.fid,
            self.i.intern(dotted),
            self.i.intern(dotted.split(".")[0]),
            lineno,
        )

    def visit_Import(self, node: ast.Import) -> None:
        for a in node.names:
            alias = a.asname or a.name.split(".")[0]
            self.s.add(
                "imports",
                self.fid,
                self.i.intern(a.name),
                self.i.intern(alias),
                node.lineno,
            )
            self._importroot(a.name, node.lineno)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.level:
            target = base.resolve_relative(
                self.dotted, self.is_pkg, node.level, node.module or ""
            )
            if target is None:
                self.s.add(
                    "unresolved",
                    self.fid,
                    self.i.intern("." * node.level + (node.module or "")),
                    node.lineno,
                    self.i.intern(base.REASON_RELATIVE_OUT_OF_TREE),
                )
                return
        else:
            target = node.module or ""
        tid = self.i.intern(target)
        self._importroot(target, node.lineno)
        for a in node.names:
            if a.name == "*":
                self.s.add("wildcard", self.fid, tid, node.lineno)
                continue
            alias = a.asname or a.name
            self.s.add(
                "imports_symbol",
                self.fid,
                tid,
                self.i.intern(a.name),
                self.i.intern(alias),
                node.lineno,
            )
            # `from . import sub` may be importing a submodule rather than a
            # symbol. We cannot tell from syntax alone, so emit BOTH and let
            # the rules keep whichever one resolves. Emitting one and guessing
            # wrong loses edges silently.
            #
            # This is imports_maybe, NOT imports. It is a guess, and a guess
            # must not be stored in the same predicate as a fact -- otherwise
            # any rule counting imports is counting guesses too.
            self.s.add(
                "imports_maybe",
                self.fid,
                self.i.intern(f"{target}.{a.name}" if target else a.name),
                self.i.intern(alias),
                node.lineno,
            )
            if self.is_pkg:
                self.s.add(
                    "reexports",
                    self.fid,
                    self.i.intern(alias),
                    tid,
                    self.i.intern(a.name),
                )

    # -- calls --------------------------------------------------------

    def visit_Call(self, node: ast.Call) -> None:
        caller = self.i.intern(self._caller())
        fn = node.func
        if isinstance(fn, ast.Name):
            self.s.add("callsite", self.fid, caller, self.i.intern(fn.id), node.lineno)
        elif isinstance(fn, ast.Attribute):
            text = _dotted(fn)
            # HTTP client request recognition (requests.get, httpx.post, client.get, etc.)
            attr_l = fn.attr.lower()
            if attr_l in ("get", "post", "put", "delete", "patch", "head", "options", "request", "urlopen"):
                head_text = _dotted(fn.value) if isinstance(fn.value, (ast.Attribute, ast.Name)) else None
                if head_text:
                    root_name = head_text.split(".")[0].lower()
                    if root_name in ("requests", "httpx", "client", "api", "api_client", "session", "http", "urllib"):
                        if attr_l == "request":
                            if len(node.args) >= 2:
                                m_arg, u_arg = node.args[0], node.args[1]
                                if (
                                    isinstance(m_arg, ast.Constant)
                                    and isinstance(m_arg.value, str)
                                    and isinstance(u_arg, ast.Constant)
                                    and isinstance(u_arg.value, str)
                                ):
                                    norm_p = base.normalize_route(u_arg.value)
                                    self.s.add(
                                        "httpcall",
                                        self.fid,
                                        self.i.intern(m_arg.value.upper()),
                                        self.i.intern(norm_p),
                                        caller,
                                        node.lineno,
                                    )
                                else:
                                    self.s.add(
                                        "unresolved",
                                        self.fid,
                                        self.i.intern("dynamic_http_call"),
                                        node.lineno,
                                        self.i.intern(base.REASON_DYNAMIC),
                                    )
                        elif attr_l == "urlopen":
                            if node.args:
                                u_arg = node.args[0]
                                if isinstance(u_arg, ast.Constant) and isinstance(u_arg.value, str):
                                    norm_p = base.normalize_route(u_arg.value)
                                    self.s.add(
                                        "httpcall",
                                        self.fid,
                                        self.i.intern("GET"),
                                        self.i.intern(norm_p),
                                        caller,
                                        node.lineno,
                                    )
                                else:
                                    self.s.add(
                                        "unresolved",
                                        self.fid,
                                        self.i.intern("dynamic_http_call"),
                                        node.lineno,
                                        self.i.intern(base.REASON_DYNAMIC),
                                    )
                        else:
                            method = attr_l.upper()
                            if node.args:
                                u_arg = node.args[0]
                                if isinstance(u_arg, ast.Constant) and isinstance(u_arg.value, str):
                                    norm_p = base.normalize_route(u_arg.value)
                                    self.s.add(
                                        "httpcall",
                                        self.fid,
                                        self.i.intern(method),
                                        self.i.intern(norm_p),
                                        caller,
                                        node.lineno,
                                    )
                                else:
                                    self.s.add(
                                        "unresolved",
                                        self.fid,
                                        self.i.intern("dynamic_http_call"),
                                        node.lineno,
                                        self.i.intern(base.REASON_DYNAMIC),
                                    )

            if isinstance(fn.value, ast.Name) and fn.value.id in ("self", "cls"):
                self.s.add("selfcall", self.fid, caller, self.i.intern(fn.attr), node.lineno)
            elif text is not None and text.count(".") == 1:
                head, attr = text.split(".")
                self.s.add(
                    "attrcall",
                    self.fid,
                    caller,
                    self.i.intern(head),
                    self.i.intern(attr),
                    node.lineno,
                )
            else:
                self.s.add(
                    "unresolved",
                    self.fid,
                    self.i.intern(text or "<computed>"),
                    node.lineno,
                    self.i.intern(base.REASON_DYNAMIC),
                )
        else:
            self.s.add(
                "unresolved",
                self.fid,
                self.i.intern("<computed>"),
                node.lineno,
                self.i.intern(base.REASON_DYNAMIC),
            )
        self.generic_visit(node)

    def visit_If(self, node: ast.If) -> None:
        test = node.test
        if (
            isinstance(test, ast.Compare)
            and isinstance(test.left, ast.Name)
            and test.left.id == "__name__"
        ):
            self.has_main_guard = True
        self.generic_visit(node)


class PythonExtractor(base.LanguageExtractor):
    """Concrete syntax extractor for Python using the stdlib ast module."""

    language = "python"
    extractor_id = base.EXT_PYTHON
    version = base.VERSIONS[base.EXT_PYTHON]
    extensions = frozenset({".py", ".pyi"})

    def extract(
        self,
        text: str,
        relpath: str,
        intern,
        loc: int,
        dotted: str | None = None,
        is_pkg: bool | None = None,
    ) -> dict[str, list[tuple[int, ...]]]:
        if dotted is None or is_pkg is None:
            dotted, is_pkg = base.module_dotted(relpath)
        sink = FactSink()
        fid = intern.intern(relpath)
        try:
            tree = ast.parse(text, filename=relpath)
        except (SyntaxError, ValueError, RecursionError) as exc:
            # Not an error to report loudly: a repo may legitimately contain a
            # py2 file or a test fixture of intentionally bad syntax. It IS an
            # error to hide, because it silently lowers import coverage. So it
            # becomes a fact, and `titan coverage` reports it.
            sink.add(
                "unresolved",
                fid,
                intern.intern(str(getattr(exc, "msg", exc))[:120]),
                getattr(exc, "lineno", 0) or 0,
                intern.intern(base.REASON_PARSE_ERROR),
            )
            sink.add("complexity", fid, 1, loc)
            return sink.facts
        v = _Visitor(sink, intern, fid, dotted, is_pkg)
        v.visit(tree)
        v._count_decisions(tree)
        for name in sorted(v.exports):
            sink.add("entrypoint", fid, intern.intern(name), intern.intern("export"))
        if v.has_main_guard:
            sink.add("entrypoint", fid, intern.intern("<module>"), intern.intern("main"))
        sink.add("complexity", fid, v.mccabe, loc)
        return sink.facts


_DEFAULT_PYTHON_EXTRACTOR = PythonExtractor()
base.DEFAULT_REGISTRY.register(_DEFAULT_PYTHON_EXTRACTOR)


def extract(
    text: str,
    relpath: str,
    intern,
    loc: int,
    dotted: str | None = None,
    is_pkg: bool | None = None,
) -> dict[str, list[tuple[int, ...]]]:
    """Module-level entry point delegating to PythonExtractor."""
    return _DEFAULT_PYTHON_EXTRACTOR.extract(
        text, relpath, intern, loc, dotted=dotted, is_pkg=is_pkg
    )
