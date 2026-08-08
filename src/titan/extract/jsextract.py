"""JavaScript syntax extractor for Project Titan.

Extracts definitions, imports, re-exports, calls, inheritance, entry points,
and complexity from JavaScript (ES6+ / ESM / CommonJS) into the universal
FactSink schema without semantics or cross-file resolution.
"""

from __future__ import annotations

import posixpath
import re
from typing import Any, Iterator, NamedTuple

from . import base
from .base import FactSink

# Keywords and tokens
KEYWORDS = frozenset(
    {
        "as",
        "async",
        "await",
        "break",
        "case",
        "catch",
        "class",
        "const",
        "continue",
        "debugger",
        "default",
        "delete",
        "do",
        "else",
        "export",
        "extends",
        "finally",
        "for",
        "from",
        "function",
        "get",
        "if",
        "import",
        "in",
        "instanceof",
        "let",
        "new",
        "of",
        "return",
        "set",
        "static",
        "super",
        "switch",
        "this",
        "throw",
        "try",
        "typeof",
        "var",
        "void",
        "while",
        "with",
        "yield",
    }
)

BRANCH_KEYWORDS = frozenset({"if", "case", "for", "while", "do", "catch"})
BRANCH_OPS = frozenset({"&&", "||", "??", "&&=", "||=", "??="})


class Token(NamedTuple):
    kind: str  # "ident", "keyword", "string", "number", "punct", "regex", "eof"
    val: str
    line: int
    col: int


def tokenize(text: str) -> list[Token]:
    """Tokenize JavaScript source code into tokens, tracking line and column."""
    tokens: list[Token] = []
    n = len(text)
    i = 0
    line = 1
    col = 1

    while i < n:
        c = text[i]

        # Whitespace
        if c in " \t\r\v\f":
            i += 1
            col += 1
            continue
        if c == "\n":
            i += 1
            line += 1
            col = 1
            continue

        # Single-line comments
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            col += 2
            while i < n and text[i] != "\n":
                i += 1
                col += 1
            continue

        # Multi-line comments
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            col += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    line += 1
                    col = 1
                else:
                    col += 1
                i += 1
            if i + 1 < n:
                i += 2
                col += 2
            else:
                i = n
            continue

        # Strings ('...', "...", `...`)
        if c in ("'", '"', "`"):
            quote = c
            start_line = line
            start_col = col
            val_chars = [c]
            i += 1
            col += 1
            escaped = False
            while i < n:
                ch = text[i]
                val_chars.append(ch)
                if ch == "\n":
                    line += 1
                    col = 1
                else:
                    col += 1
                i += 1
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == quote:
                    break
            tokens.append(Token("string", "".join(val_chars), start_line, start_col))
            continue

        # Regular Expression Literal or Division
        if c == "/":
            is_regex = False
            if not tokens:
                is_regex = True
            else:
                prev = tokens[-1]
                if prev.kind == "punct" and prev.val in (
                    "(",
                    "[",
                    "{",
                    ",",
                    ";",
                    ":",
                    "=",
                    "!",
                    "?",
                    "&",
                    "|",
                    "^",
                    "~",
                    "+",
                    "-",
                    "*",
                    "/",
                    "%",
                    "=>",
                    "==",
                    "===",
                    "!=",
                    "!==",
                    "<",
                    "<=",
                    ">",
                    ">=",
                    "+=",
                    "-=",
                    "*=",
                    "/=",
                    "%=",
                    "**=",
                    "<<=",
                    ">>=",
                    ">>><=",
                    "&&",
                    "||",
                    "??",
                    "??=",
                    "&&=",
                    "||=",
                ):
                    is_regex = True
                elif prev.kind == "keyword" and prev.val in (
                    "return",
                    "case",
                    "throw",
                    "yield",
                    "typeof",
                    "void",
                    "delete",
                    "instanceof",
                    "in",
                    "of",
                    "else",
                    "default",
                    "do",
                    "await",
                    "async",
                ):
                    is_regex = True

            if is_regex:
                start_line = line
                start_col = col
                val_chars = ["/"]
                i += 1
                col += 1
                escaped = False
                in_char_class = False
                while i < n:
                    ch = text[i]
                    val_chars.append(ch)
                    if ch == "\n":
                        line += 1
                        col = 1
                        break  # Regex literals cannot span newlines unescaped
                    col += 1
                    i += 1
                    if escaped:
                        escaped = False
                    elif ch == "\\":
                        escaped = True
                    elif ch == "[" and not in_char_class:
                        in_char_class = True
                    elif ch == "]" and in_char_class:
                        in_char_class = False
                    elif ch == "/" and not in_char_class:
                        # Consume regex flags (e.g. g, i, m, s, u, y, d, v)
                        while i < n and text[i].isalnum():
                            val_chars.append(text[i])
                            i += 1
                            col += 1
                        break
                tokens.append(Token("regex", "".join(val_chars), start_line, start_col))
                continue

        # Identifiers and keywords
        if c.isalpha() or c in ("_", "$"):
            start_line = line
            start_col = col
            start_i = i
            while i < n and (text[i].isalnum() or text[i] in ("_", "$")):
                i += 1
                col += 1
            val = text[start_i:i]
            kind = "keyword" if val in KEYWORDS else "ident"
            tokens.append(Token(kind, val, start_line, start_col))
            continue

        # Numbers
        if c.isdigit() or (c == "." and i + 1 < n and text[i + 1].isdigit()):
            start_line = line
            start_col = col
            start_i = i
            # Hex, binary, octal
            if c == "0" and i + 1 < n and text[i + 1].lower() in ("x", "b", "o"):
                i += 2
                col += 2
                while i < n and (text[i].isalnum() or text[i] == "_"):
                    i += 1
                    col += 1
            else:
                while i < n and (text[i].isalnum() or text[i] in (".", "_")):
                    i += 1
                    col += 1
            val = text[start_i:i]
            tokens.append(Token("number", val, start_line, start_col))
            continue

        # Multi-character punctuation
        four = text[i : i + 4]
        if four in (">>>=",):
            tokens.append(Token("punct", four, line, col))
            i += 4
            col += 4
            continue
        three = text[i : i + 3]
        if three in ("===", "!==", "...", ">>>", "<<=", ">>=", "??=", "&&=", "||=", "**="):
            tokens.append(Token("punct", three, line, col))
            i += 3
            col += 3
            continue
        two = text[i : i + 2]
        if two in (
            "=>",
            "==",
            "!=",
            "<=",
            ">=",
            "&&",
            "||",
            "??",
            "++",
            "--",
            "+=",
            "-=",
            "*=",
            "/=",
            "%=",
            "**",
            "<<",
            ">>",
            "&=",
            "|=",
            "^=",
            "?.",
        ):
            tokens.append(Token("punct", two, line, col))
            i += 2
            col += 2
            continue

        # Single character punctuation
        tokens.append(Token("punct", c, line, col))
        i += 1
        col += 1

    tokens.append(Token("eof", "", line, col))
    return tokens


def clean_string_literal(s: str) -> str:
    """Strip quotes and decode common escape sequences from a string literal."""
    if len(s) >= 2 and s[0] in ("'", '"', "`") and s[-1] == s[0]:
        inner = s[1:-1]
        return inner.replace('\\"', '"').replace("\\'", "'")
    return s


def resolve_js_module(specifier: str, dotted: str, is_pkg: bool) -> tuple[str | None, str]:
    """Resolve a JavaScript import specifier to (dotted_target_module, root_package)."""
    spec = clean_string_literal(specifier).strip()
    if spec.startswith("./") or spec.startswith("../"):
        # Relative file import
        # Strip file extensions
        for ext in (".js", ".mjs", ".cjs", ".jsx"):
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
        while rem.startswith("../"):
            level += 1
            rem = rem[3:]

        tail = rem.replace("/", ".") if rem else ""
        target = base.resolve_relative(dotted, is_pkg, level, tail)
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
        dotted_target = spec.replace("/", ".")
        return dotted_target, root_part


class JSVisitor:
    """Extracts facts from tokenized JavaScript code."""

    def __init__(
        self,
        sink: FactSink,
        intern: Any,
        fid: int,
        relpath: str,
        dotted: str,
        is_pkg: bool,
        tokens: list[Token],
    ) -> None:
        self.sink = sink
        self.intern = intern
        self.fid = fid
        self.relpath = relpath
        self.dotted = dotted
        self.is_pkg = is_pkg
        self.tokens = tokens
        self.pos = 0
        self.n = len(tokens)
        self.mccabe = 1
        self.exports: set[str] = set()
        self.has_main_guard = False
        self.current_scope = "<module>"
        self.http_clients: set[str] = set()

    def peek(self, offset: int = 0) -> Token:
        idx = self.pos + offset
        if idx < self.n:
            return self.tokens[idx]
        return self.tokens[-1]

    def match(self, kind: str, val: str | None = None) -> bool:
        tok = self.peek()
        if tok.kind == kind:
            if val is None or tok.val == val:
                self.pos += 1
                return True
        return False

    def expect(self, kind: str, val: str | None = None) -> Token | None:
        tok = self.peek()
        if tok.kind == kind and (val is None or tok.val == val):
            self.pos += 1
            return tok
        return None

    def parse(self) -> None:
        """Main parsing loop over top-level and nested statements."""
        while self.pos < self.n and self.peek().kind != "eof":
            start_pos = self.pos
            tok = self.peek()

            # McCabe cyclomatic complexity branching count
            if tok.kind == "keyword" and tok.val in BRANCH_KEYWORDS:
                self.mccabe += 1
            elif tok.kind == "punct" and tok.val in BRANCH_OPS:
                self.mccabe += 1
            elif tok.kind == "punct" and tok.val == "?":
                # Ternary operator (not optional chaining ?.)
                self.mccabe += 1

            # Statements
            if tok.kind == "keyword":
                if tok.val == "import":
                    # Distinguish import.meta from import declarations
                    if self.peek(1).val == ".":
                        self._check_expression_statement()
                    else:
                        self._parse_import()
                        continue
                elif tok.val == "export":
                    self._parse_export()
                    continue
                elif tok.val in ("function", "async"):
                    if self._check_function_decl():
                        self._parse_function_decl()
                        continue
                elif tok.val == "class":
                    self._parse_class_decl()
                    continue
                elif tok.val in ("const", "let", "var"):
                    self._parse_var_decl()
                    continue

            # Calls or property access or CommonJS require
            if tok.kind == "ident" or (tok.kind == "keyword" and tok.val in ("this", "super")):
                self._check_expression_statement()

            if self.pos == start_pos:
                self.pos += 1

    def _check_function_decl(self) -> bool:
        tok = self.peek()
        if tok.val == "async":
            if self.peek(1).val == "function":
                return True
            return False
        return tok.val == "function"

    def _parse_import(self) -> None:
        """Parse ES module import statements."""
        import_tok = self.peek()
        self.pos += 1  # consume 'import'

        # Dynamic import: import(...)
        if self.match("punct", "("):
            arg_tok = self.peek()
            if arg_tok.kind == "string":
                self.pos += 1
                target_dotted, root_pkg = resolve_js_module(arg_tok.val, self.dotted, self.is_pkg)
                if target_dotted is not None:
                    d_id = self.intern.intern(target_dotted)
                    self.sink.add("imports", self.fid, d_id, self.intern.intern(""), import_tok.line)
                    self.sink.add("importroot", self.fid, d_id, self.intern.intern(root_pkg), import_tok.line)
                else:
                    self.sink.add(
                        "unresolved",
                        self.fid,
                        self.intern.intern(arg_tok.val),
                        import_tok.line,
                        self.intern.intern(base.REASON_RELATIVE_OUT_OF_TREE),
                    )
            else:
                self.sink.add(
                    "unresolved",
                    self.fid,
                    self.intern.intern("dynamic_import"),
                    import_tok.line,
                    self.intern.intern(base.REASON_DYNAMIC),
                )
            while self.pos < self.n and self.peek().val != ")":
                self.pos += 1
            self.match("punct", ")")
            return

        # Direct side-effect import: import "module";
        if self.peek().kind == "string":
            mod_str = self.peek().val
            self.pos += 1
            target_dotted, root_pkg = resolve_js_module(mod_str, self.dotted, self.is_pkg)
            if target_dotted is None:
                self.sink.add(
                    "unresolved",
                    self.fid,
                    self.intern.intern(mod_str),
                    import_tok.line,
                    self.intern.intern(base.REASON_RELATIVE_OUT_OF_TREE),
                )
            else:
                d_id = self.intern.intern(target_dotted)
                self.sink.add("imports", self.fid, d_id, self.intern.intern(""), import_tok.line)
                self.sink.add("importroot", self.fid, d_id, self.intern.intern(root_pkg), import_tok.line)
            self.match("punct", ";")
            return

        default_name: str | None = None
        wildcard_name: str | None = None
        named_imports: list[tuple[str, str]] = []  # (symbol_name, alias)

        # Default import: import foo ...
        if self.peek().kind == "ident":
            default_name = self.peek().val
            self.pos += 1
            if self.match("punct", ","):
                pass  # import foo, { bar } from "mod" or import foo, * as utils from "mod"

        # Namespace / wildcard import: import * as utils from "mod"
        if self.match("punct", "*"):
            if self.match("keyword", "as"):
                alias_tok = self.expect("ident")
                if alias_tok:
                    wildcard_name = alias_tok.val

        # Named imports: import { a, b as c } from "mod"
        if self.match("punct", "{"):
            while self.pos < self.n and self.peek().val != "}":
                name_tok = self.peek()
                if name_tok.kind in ("ident", "keyword"):
                    self.pos += 1
                    orig_name = name_tok.val
                    alias = orig_name
                    if self.match("keyword", "as"):
                        alias_tok = self.peek()
                        if alias_tok.kind in ("ident", "keyword"):
                            self.pos += 1
                            alias = alias_tok.val
                    named_imports.append((orig_name, alias))
                if not self.match("punct", ","):
                    break
            self.match("punct", "}")

        # 'from' clause
        if self.match("keyword", "from"):
            if self.peek().kind == "string":
                mod_str = self.peek().val
                self.pos += 1
                target_dotted, root_pkg = resolve_js_module(mod_str, self.dotted, self.is_pkg)
                if target_dotted is None:
                    self.sink.add(
                        "unresolved",
                        self.fid,
                        self.intern.intern(mod_str),
                        import_tok.line,
                        self.intern.intern(base.REASON_RELATIVE_OUT_OF_TREE),
                    )
                else:
                    d_id = self.intern.intern(target_dotted)
                    r_id = self.intern.intern(root_pkg)

                    if default_name:
                        def_alias_id = self.intern.intern(default_name)
                        self.sink.add("imports", self.fid, d_id, def_alias_id, import_tok.line)
                        self.sink.add("imports_symbol", self.fid, d_id, self.intern.intern("default"), def_alias_id, import_tok.line)
                        self.sink.add("importroot", self.fid, d_id, r_id, import_tok.line)

                    if wildcard_name:
                        wc_alias_id = self.intern.intern(wildcard_name)
                        self.sink.add("imports", self.fid, d_id, wc_alias_id, import_tok.line)
                        self.sink.add("wildcard", self.fid, d_id, import_tok.line)
                        self.sink.add("importroot", self.fid, d_id, r_id, import_tok.line)

                    for orig_name, alias in named_imports:
                        orig_id = self.intern.intern(orig_name)
                        alias_id = self.intern.intern(alias)
                        self.sink.add("imports_symbol", self.fid, d_id, orig_id, alias_id, import_tok.line)
                        self.sink.add("importroot", self.fid, d_id, r_id, import_tok.line)

        self.match("punct", ";")

    def _parse_export(self) -> None:
        """Parse ES module export statements."""
        export_tok = self.peek()
        self.pos += 1  # consume 'export'

        # export default ...
        if self.match("keyword", "default"):
            if self.peek().val in ("function", "async"):
                fn_name = self._parse_function_decl(is_export=True)
                target_name = fn_name or "default"
                self.exports.add("default")
                self.sink.add("entrypoint", self.fid, self.intern.intern(target_name), self.intern.intern("export"))
                self.sink.add(
                    "reexports",
                    self.fid,
                    self.intern.intern("default"),
                    self.intern.intern(self.dotted),
                    self.intern.intern(target_name),
                )
                return
            elif self.peek().val == "class":
                cls_name = self._parse_class_decl(is_export=True)
                target_name = cls_name or "default"
                self.exports.add("default")
                self.sink.add("entrypoint", self.fid, self.intern.intern(target_name), self.intern.intern("export"))
                self.sink.add(
                    "reexports",
                    self.fid,
                    self.intern.intern("default"),
                    self.intern.intern(self.dotted),
                    self.intern.intern(target_name),
                )
                return
            else:
                # export default identifier; or export default expr;
                ident_tok = self.peek()
                if ident_tok.kind == "ident":
                    self.pos += 1
                    self.exports.add("default")
                    self.exports.add(ident_tok.val)
                    self.sink.add("entrypoint", self.fid, self.intern.intern(ident_tok.val), self.intern.intern("export"))
                    self.sink.add(
                        "reexports",
                        self.fid,
                        self.intern.intern("default"),
                        self.intern.intern(self.dotted),
                        self.intern.intern(ident_tok.val),
                    )
                else:
                    self.exports.add("default")
                    self.sink.add("entrypoint", self.fid, self.intern.intern("default"), self.intern.intern("export"))
                    self._skip_initializer_expression()
                return

        # export function / async function
        if self.peek().val in ("function", "async"):
            self._parse_function_decl(is_export=True)
            return

        # export class
        if self.peek().val == "class":
            self._parse_class_decl(is_export=True)
            return

        # export const / let / var
        if self.peek().val in ("const", "let", "var"):
            self._parse_var_decl(is_export=True)
            return

        # export * from "./mod" or export * as utils from "./mod"
        if self.match("punct", "*"):
            alias_name: str | None = None
            if self.match("keyword", "as"):
                alias_tok = self.expect("ident")
                if alias_tok:
                    alias_name = alias_tok.val
            if self.match("keyword", "from"):
                if self.peek().kind == "string":
                    mod_str = self.peek().val
                    self.pos += 1
                    target_dotted, root_pkg = resolve_js_module(mod_str, self.dotted, self.is_pkg)
                    if target_dotted is None:
                        self.sink.add(
                            "unresolved",
                            self.fid,
                            self.intern.intern(mod_str),
                            export_tok.line,
                            self.intern.intern(base.REASON_RELATIVE_OUT_OF_TREE),
                        )
                    else:
                        d_id = self.intern.intern(target_dotted)
                        r_id = self.intern.intern(root_pkg)
                        if alias_name:
                            a_id = self.intern.intern(alias_name)
                            self.exports.add(alias_name)
                            self.sink.add("imports", self.fid, d_id, a_id, export_tok.line)
                            self.sink.add("entrypoint", self.fid, a_id, self.intern.intern("export"))
                            self.sink.add("importroot", self.fid, d_id, r_id, export_tok.line)
                        else:
                            self.sink.add("wildcard", self.fid, d_id, export_tok.line)
                            self.sink.add("importroot", self.fid, d_id, r_id, export_tok.line)
            return

        # export { a, b as c } [from "./mod"]
        if self.match("punct", "{"):
            clauses: list[tuple[str, str]] = []
            while self.pos < self.n and self.peek().val != "}":
                name_tok = self.peek()
                if name_tok.kind in ("ident", "keyword"):
                    self.pos += 1
                    orig_name = name_tok.val
                    alias = orig_name
                    if self.match("keyword", "as"):
                        alias_tok = self.peek()
                        if alias_tok.kind in ("ident", "keyword"):
                            self.pos += 1
                            alias = alias_tok.val
                    clauses.append((orig_name, alias))
                if not self.match("punct", ","):
                    break
            self.match("punct", "}")

            # Optional 'from "mod"' re-export
            if self.match("keyword", "from"):
                if self.peek().kind == "string":
                    mod_str = self.peek().val
                    self.pos += 1
                    target_dotted, root_pkg = resolve_js_module(mod_str, self.dotted, self.is_pkg)
                    if target_dotted is None:
                        self.sink.add(
                            "unresolved",
                            self.fid,
                            self.intern.intern(mod_str),
                            export_tok.line,
                            self.intern.intern(base.REASON_RELATIVE_OUT_OF_TREE),
                        )
                    else:
                        d_id = self.intern.intern(target_dotted)
                        for orig_name, alias in clauses:
                            alias_id = self.intern.intern(alias)
                            orig_id = self.intern.intern(orig_name)
                            self.exports.add(alias)
                            self.sink.add("entrypoint", self.fid, alias_id, self.intern.intern("export"))
                            self.sink.add("reexports", self.fid, alias_id, d_id, orig_id)
                            self.sink.add("importroot", self.fid, d_id, self.intern.intern(root_pkg), export_tok.line)
            else:
                # Local exports
                for orig_name, alias in clauses:
                    alias_id = self.intern.intern(alias)
                    self.exports.add(alias)
                    self.sink.add("entrypoint", self.fid, alias_id, self.intern.intern("export"))
                    if alias != orig_name:
                        self.sink.add(
                            "reexports",
                            self.fid,
                            alias_id,
                            self.intern.intern(self.dotted),
                            self.intern.intern(orig_name),
                        )

    def _parse_function_decl(self, is_export: bool = False) -> str | None:
        """Parse named function declaration: function foo(...) {}"""
        line = self.peek().line
        if self.match("keyword", "async"):
            pass
        self.match("keyword", "function")
        self.match("punct", "*")  # generator

        name_tok = self.peek()
        fn_name: str | None = None
        if name_tok.kind == "ident":
            fn_name = name_tok.val
            self.pos += 1
        elif is_export:
            fn_name = "default"

        if fn_name:
            fn_id = self.intern.intern(fn_name)
            self.sink.add("defines", self.fid, fn_id, self.intern.intern(base.KIND_FUNCTION), line, line)
            self.sink.add("methname", self.fid, fn_id, fn_id)
            if is_export:
                self.exports.add(fn_name)
                self.sink.add("entrypoint", self.fid, fn_id, self.intern.intern("export"))

        # Walk function body
        prev_scope = self.current_scope
        self.current_scope = fn_name or "<anon_function>"
        self._skip_params_and_body()
        self.current_scope = prev_scope
        return fn_name

    def _parse_class_decl(self, is_export: bool = False) -> str | None:
        """Parse class declaration: class Foo extends Bar { ... }"""
        line = self.peek().line
        self.match("keyword", "class")

        name_tok = self.peek()
        cls_name: str | None = None
        if name_tok.kind == "ident":
            cls_name = name_tok.val
            self.pos += 1
        elif is_export:
            cls_name = "default"

        if cls_name:
            cls_id = self.intern.intern(cls_name)
            self.sink.add("defines", self.fid, cls_id, self.intern.intern(base.KIND_CLASS), line, line)
            self.sink.add("methname", self.fid, cls_id, cls_id)
            if is_export:
                self.exports.add(cls_name)
                self.sink.add("entrypoint", self.fid, cls_id, self.intern.intern("export"))

        # Inheritance: extends SuperClass
        if self.match("keyword", "extends"):
            super_name = self._parse_qualified_name()
            if cls_name and super_name:
                self.sink.add("inherits", self.fid, self.intern.intern(cls_name), self.intern.intern(super_name))

        # Parse Class Body members
        if self.match("punct", "{"):
            while self.pos < self.n and self.peek().val != "}":
                self._parse_class_member(cls_name or "AnonymousClass")
            self.match("punct", "}")

        return cls_name

    def _parse_class_member(self, class_name: str) -> None:
        """Parse a method, getter, setter, property, or static block inside a class body."""
        tok = self.peek()
        if tok.val in (";", ","):
            self.pos += 1
            return

        line = tok.line

        # Static block: static { ... }
        if tok.val == "static" and self.peek(1).val == "{":
            self.pos += 2
            depth = 1
            while self.pos < self.n and depth > 0:
                t = self.peek()
                if t.val == "{":
                    depth += 1
                elif t.val == "}":
                    depth -= 1
                else:
                    if t.kind == "ident" or (t.kind == "keyword" and t.val in ("this", "super")):
                        self._check_expression_statement()
                self.pos += 1
            return

        # Modifiers: static, async, get, set, *
        # Only consume modifier if not followed by '(' or ';' or '=' (which means the keyword is the method/property name itself)
        if tok.val == "static" and self.peek(1).val not in ("(", ";", "="):
            self.pos += 1
            tok = self.peek()
        if tok.val == "async" and self.peek(1).val not in ("(", ";", "="):
            self.pos += 1
            tok = self.peek()
        if tok.val in ("get", "set") and self.peek(1).val not in ("(", ";", "="):
            self.pos += 1
            tok = self.peek()
        if tok.val == "*":
            self.pos += 1
            tok = self.peek()

        member_name: str | None = None
        if tok.val == "#":
            # Private field or method: #field or #method()
            self.pos += 1
            next_tok = self.peek()
            if next_tok.kind in ("ident", "keyword"):
                member_name = f"#{next_tok.val}"
                self.pos += 1
        elif tok.kind in ("ident", "keyword"):
            member_name = tok.val
            self.pos += 1
        elif tok.kind == "string":
            member_name = clean_string_literal(tok.val)
            self.pos += 1
        elif tok.val == "[":
            # Computed member name
            depth = 1
            self.pos += 1
            c_str = None
            if self.peek().kind == "string":
                c_str = clean_string_literal(self.peek().val)
            while self.pos < self.n and depth > 0:
                if self.tokens[self.pos].val == "[":
                    depth += 1
                elif self.tokens[self.pos].val == "]":
                    depth -= 1
                self.pos += 1
            member_name = c_str or "<computed>"

        if member_name and self.peek().val == "(":
            # Method definition
            full_member = f"{class_name}.{member_name}"
            m_id = self.intern.intern(full_member)
            cls_id = self.intern.intern(class_name)
            plain_id = self.intern.intern(member_name)

            self.sink.add("defines", self.fid, m_id, self.intern.intern(base.KIND_METHOD), line, line)
            self.sink.add("member", self.fid, m_id, cls_id)
            self.sink.add("methname", self.fid, m_id, plain_id)

            prev_scope = self.current_scope
            self.current_scope = full_member
            self._skip_params_and_body()
            self.current_scope = prev_scope
        else:
            # Field declaration or expression: field = ...;
            if self.match("punct", "="):
                self._skip_initializer_expression()
            elif self.match("punct", ";"):
                pass
            else:
                self.pos += 1

    def _parse_var_decl(self, is_export: bool = False) -> None:
        """Parse const/let/var declarations."""
        self.pos += 1  # consume const/let/var
        while self.pos < self.n:
            tok = self.peek()
            if tok.kind == "ident":
                var_name = tok.val
                line = tok.line
                self.pos += 1

                # Check for initialization: = ...
                if self.match("punct", "="):
                    p0 = self.peek().val.lower()
                    p1 = self.peek(1).val
                    p2 = self.peek(2).val.lower() if self.pos + 2 < self.n else ""
                    if (p0 == "axios" and p1 == "." and p2 == "create") or (p0 == "new" and p1.lower() in ("httpclient", "apiclient", "axios")) or ("apiclient" in p0 or "httpclient" in p0 or p0 in ("createapiclient", "getapiclient", "createhttpclient")):
                        self.http_clients.add(var_name.lower())
                    # Check CommonJS require: const x = require("./mod")
                    if self.peek().val == "require" and self.peek(1).val == "(":
                        self._parse_require(var_name, line)
                    # Check arrow function: const foo = () => ... or function expr
                    elif self._is_arrow_function_or_fn_expr():
                        fn_id = self.intern.intern(var_name)
                        self.sink.add("defines", self.fid, fn_id, self.intern.intern(base.KIND_FUNCTION), line, line)
                        self.sink.add("methname", self.fid, fn_id, fn_id)
                        if is_export:
                            self.exports.add(var_name)
                            self.sink.add("entrypoint", self.fid, fn_id, self.intern.intern("export"))
                        prev_scope = self.current_scope
                        self.current_scope = var_name
                        self._skip_params_and_body()
                        self.current_scope = prev_scope
                    # Check object literal with methods: const obj = { method() {} }
                    elif self.peek().val == "{":
                        self._parse_object_literal(var_name, is_export=is_export)
                    else:
                        # Simple constant or variable
                        var_id = self.intern.intern(var_name)
                        self.sink.add("defines", self.fid, var_id, self.intern.intern(base.KIND_CONST), line, line)
                        if is_export:
                            self.exports.add(var_name)
                            self.sink.add("entrypoint", self.fid, var_id, self.intern.intern("export"))
                        self._skip_initializer_expression()
                else:
                    # Uninitialized variable (let x;)
                    var_id = self.intern.intern(var_name)
                    self.sink.add("defines", self.fid, var_id, self.intern.intern(base.KIND_CONST), line, line)
                    if is_export:
                        self.exports.add(var_name)
                        self.sink.add("entrypoint", self.fid, var_id, self.intern.intern("export"))
            elif self.match("punct", "{"):
                # Destructured declaration: const { a, b: c, d = fallback } = require("./mod")
                destructured: list[tuple[str, str]] = []
                while self.pos < self.n and self.peek().val != "}":
                    name_tok = self.peek()
                    if name_tok.kind in ("ident", "keyword"):
                        self.pos += 1
                        orig = name_tok.val
                        alias = orig
                        if self.match("punct", ":"):
                            alias_tok = self.peek()
                            if alias_tok.kind in ("ident", "keyword"):
                                self.pos += 1
                                alias = alias_tok.val
                        if self.match("punct", "="):
                            # Default value in destructuring: skip default expr
                            d_paren = 0
                            d_brace = 0
                            d_bracket = 0
                            while self.pos < self.n:
                                d_tok = self.peek()
                                if d_tok.val == "(":
                                    d_paren += 1
                                elif d_tok.val == ")":
                                    d_paren -= 1
                                elif d_tok.val == "{":
                                    d_brace += 1
                                elif d_tok.val == "}":
                                    d_brace -= 1
                                elif d_tok.val == "[":
                                    d_bracket += 1
                                elif d_tok.val == "]":
                                    d_bracket -= 1
                                if d_paren <= 0 and d_brace <= 0 and d_bracket <= 0 and d_tok.val in (",", "}"):
                                    break
                                if d_paren < 0 or d_brace < 0 or d_bracket < 0:
                                    break
                                self.pos += 1
                        destructured.append((orig, alias))
                    elif name_tok.val == "...":
                        self.pos += 1
                        if self.peek().kind == "ident":
                            self.pos += 1
                    else:
                        self.pos += 1
                    if not self.match("punct", ","):
                        break
                self.match("punct", "}")
                if self.match("punct", "="):
                    if self.peek().val == "require" and self.peek(1).val == "(":
                        self._parse_require_destructured(destructured, tok.line)
                    else:
                        self._skip_initializer_expression()
            elif self.match("punct", "["):
                # Array destructuring: const [a, b, ...rest] = values;
                depth = 1
                while self.pos < self.n and depth > 0:
                    if self.tokens[self.pos].val == "[":
                        depth += 1
                    elif self.tokens[self.pos].val == "]":
                        depth -= 1
                    self.pos += 1
                if self.match("punct", "="):
                    self._skip_initializer_expression()
            else:
                break

            if not self.match("punct", ","):
                break
        self.match("punct", ";")

    def _skip_initializer_expression(self) -> None:
        """Skip over an expression in a variable initializer, tracking calls and depth."""
        paren_depth = 0
        brace_depth = 0
        bracket_depth = 0
        start_line = self.peek().line
        while self.pos < self.n:
            tok = self.peek()
            if tok.val == "(":
                paren_depth += 1
            elif tok.val == ")":
                paren_depth -= 1
            elif tok.val == "{":
                brace_depth += 1
            elif tok.val == "}":
                brace_depth -= 1
            elif tok.val == "[":
                bracket_depth += 1
            elif tok.val == "]":
                bracket_depth -= 1

            if paren_depth <= 0 and brace_depth <= 0 and bracket_depth <= 0:
                if tok.val in (";", ","):
                    break
                if tok.line > start_line and tok.kind == "keyword" and tok.val in (
                    "const",
                    "let",
                    "var",
                    "function",
                    "class",
                    "export",
                    "import",
                    "return",
                    "if",
                    "for",
                    "while",
                    "switch",
                    "try",
                    "throw",
                    "default",
                    "case",
                ):
                    break
            if paren_depth < 0 or brace_depth < 0 or bracket_depth < 0:
                break

            # McCabe cyclomatic complexity
            if tok.kind == "keyword" and tok.val in BRANCH_KEYWORDS:
                self.mccabe += 1
            elif tok.kind == "punct" and tok.val in BRANCH_OPS:
                self.mccabe += 1
            elif tok.kind == "punct" and tok.val == "?":
                self.mccabe += 1

            if tok.kind == "ident" or (tok.kind == "keyword" and tok.val in ("this", "super")):
                self._check_expression_statement()

            self.pos += 1

    def _parse_require(self, var_name: str, line: int) -> None:
        """Parse `const x = require("./mod");`"""
        self.pos += 2  # consume require, (
        arg_tok = self.peek()
        if arg_tok.kind == "string":
            self.pos += 1
            target_dotted, root_pkg = resolve_js_module(arg_tok.val, self.dotted, self.is_pkg)
            if target_dotted is None:
                self.sink.add(
                    "unresolved",
                    self.fid,
                    self.intern.intern(arg_tok.val),
                    line,
                    self.intern.intern(base.REASON_RELATIVE_OUT_OF_TREE),
                )
            else:
                d_id = self.intern.intern(target_dotted)
                v_id = self.intern.intern(var_name)
                self.sink.add("imports", self.fid, d_id, v_id, line)
                self.sink.add("importroot", self.fid, d_id, self.intern.intern(root_pkg), line)
        else:
            # Dynamic require: require(dynamicExpr)
            self.sink.add(
                "unresolved",
                self.fid,
                self.intern.intern("dynamic_require"),
                line,
                self.intern.intern(base.REASON_DYNAMIC),
            )
        # Skip to closing paren
        while self.pos < self.n and self.peek().val != ")":
            self.pos += 1
        self.match("punct", ")")

    def _parse_require_destructured(self, destructured: list[tuple[str, str]], line: int) -> None:
        """Parse `const { a, b: c } = require("./mod");`"""
        self.pos += 2  # consume require, (
        arg_tok = self.peek()
        if arg_tok.kind == "string":
            self.pos += 1
            target_dotted, root_pkg = resolve_js_module(arg_tok.val, self.dotted, self.is_pkg)
            if target_dotted is None:
                self.sink.add(
                    "unresolved",
                    self.fid,
                    self.intern.intern(arg_tok.val),
                    line,
                    self.intern.intern(base.REASON_RELATIVE_OUT_OF_TREE),
                )
            else:
                d_id = self.intern.intern(target_dotted)
                r_id = self.intern.intern(root_pkg)
                for orig, alias in destructured:
                    self.sink.add("imports_symbol", self.fid, d_id, self.intern.intern(orig), self.intern.intern(alias), line)
                    self.sink.add("importroot", self.fid, d_id, r_id, line)
        else:
            self.sink.add(
                "unresolved",
                self.fid,
                self.intern.intern("dynamic_require"),
                line,
                self.intern.intern(base.REASON_DYNAMIC),
            )
        while self.pos < self.n and self.peek().val != ")":
            self.pos += 1
        self.match("punct", ")")

    def _parse_object_literal(self, obj_name: str, is_export: bool = False) -> None:
        """Parse `const obj = { method() {}, fn: () => {} };`"""
        line = self.peek().line
        obj_id = self.intern.intern(obj_name)
        self.sink.add("defines", self.fid, obj_id, self.intern.intern(base.KIND_CONST), line, line)
        if is_export:
            self.exports.add(obj_name)
            self.sink.add("entrypoint", self.fid, obj_id, self.intern.intern("export"))

        self.pos += 1  # consume '{'
        depth = 1
        while self.pos < self.n and depth > 0:
            tok = self.peek()
            if tok.val == "{":
                depth += 1
                self.pos += 1
            elif tok.val == "}":
                depth -= 1
                self.pos += 1
            elif depth == 1:
                if tok.val in (";", ","):
                    self.pos += 1
                    continue
                # Object spread: ...obj
                if tok.val == "...":
                    self.pos += 1
                    continue

                # Modifiers inside object literal
                if tok.val == "async" and self.peek(1).val not in ("(", ":", ","):
                    self.pos += 1
                    tok = self.peek()
                if tok.val in ("get", "set") and self.peek(1).val not in ("(", ":", ","):
                    self.pos += 1
                    tok = self.peek()
                if tok.val == "*":
                    self.pos += 1
                    tok = self.peek()

                if tok.val == "[":
                    # Computed key: ['foo']() {} or [key]() {}
                    c_depth = 1
                    self.pos += 1
                    c_str = None
                    if self.peek().kind == "string":
                        c_str = clean_string_literal(self.peek().val)
                    while self.pos < self.n and c_depth > 0:
                        if self.tokens[self.pos].val == "[":
                            c_depth += 1
                        elif self.tokens[self.pos].val == "]":
                            c_depth -= 1
                        self.pos += 1
                    prop_name = c_str or "<computed>"
                    prop_line = tok.line

                    if self.peek().val == "(":
                        full_name = f"{obj_name}.{prop_name}"
                        m_id = self.intern.intern(full_name)
                        self.sink.add("defines", self.fid, m_id, self.intern.intern(base.KIND_METHOD), prop_line, prop_line)
                        self.sink.add("member", self.fid, m_id, obj_id)
                        self.sink.add("methname", self.fid, m_id, self.intern.intern(prop_name))
                        prev_scope = self.current_scope
                        self.current_scope = full_name
                        self._skip_params_and_body()
                        self.current_scope = prev_scope
                    elif self.match("punct", ":"):
                        if self._is_arrow_function_or_fn_expr():
                            full_name = f"{obj_name}.{prop_name}"
                            m_id = self.intern.intern(full_name)
                            self.sink.add("defines", self.fid, m_id, self.intern.intern(base.KIND_METHOD), prop_line, prop_line)
                            self.sink.add("member", self.fid, m_id, obj_id)
                            self.sink.add("methname", self.fid, m_id, self.intern.intern(prop_name))
                            prev_scope = self.current_scope
                            self.current_scope = full_name
                            self._skip_params_and_body()
                            self.current_scope = prev_scope
                        else:
                            self._skip_initializer_expression()
                elif tok.kind in ("ident", "string", "keyword"):
                    prop_name = clean_string_literal(tok.val) if tok.kind == "string" else tok.val
                    prop_line = tok.line
                    self.pos += 1

                    # method() {}
                    if self.peek().val == "(":
                        full_name = f"{obj_name}.{prop_name}"
                        m_id = self.intern.intern(full_name)
                        self.sink.add("defines", self.fid, m_id, self.intern.intern(base.KIND_METHOD), prop_line, prop_line)
                        self.sink.add("member", self.fid, m_id, obj_id)
                        self.sink.add("methname", self.fid, m_id, self.intern.intern(prop_name))
                        prev_scope = self.current_scope
                        self.current_scope = full_name
                        self._skip_params_and_body()
                        self.current_scope = prev_scope
                    # prop: function() {} or prop: () => {}
                    elif self.match("punct", ":"):
                        if self._is_arrow_function_or_fn_expr():
                            full_name = f"{obj_name}.{prop_name}"
                            m_id = self.intern.intern(full_name)
                            self.sink.add("defines", self.fid, m_id, self.intern.intern(base.KIND_METHOD), prop_line, prop_line)
                            self.sink.add("member", self.fid, m_id, obj_id)
                            self.sink.add("methname", self.fid, m_id, self.intern.intern(prop_name))
                            prev_scope = self.current_scope
                            self.current_scope = full_name
                            self._skip_params_and_body()
                            self.current_scope = prev_scope
                        else:
                            self._skip_initializer_expression()
                else:
                    self.pos += 1
            else:
                self.pos += 1

    def _is_arrow_function_or_fn_expr(self) -> bool:
        tok = self.peek()
        if tok.val in ("function", "async"):
            if tok.val == "async":
                if self.peek(1).val == "function" or self.peek(1).val == "(":
                    return True
                if self.peek(1).kind == "ident" and self.peek(2).val == "=>":
                    return True
                return False
            return True
        if tok.val == "(":
            p = self.pos + 1
            depth = 1
            while p < self.n and depth > 0:
                if self.tokens[p].val == "(":
                    depth += 1
                elif self.tokens[p].val == ")":
                    depth -= 1
                p += 1
            if p < self.n and self.tokens[p].val == "=>":
                return True
        if tok.kind == "ident" and self.peek(1).val == "=>":
            return True
        return False

    def _check_expression_statement(self) -> None:
        """Check for calls, member access, module.exports, or dynamic evaluations."""
        tok = self.peek()
        line = tok.line

        # module.exports = ... or module.exports.foo = ...
        if tok.val == "module" and self.peek(1).val == "." and self.peek(2).val == "exports":
            self.pos += 3
            if self.match("punct", "="):
                # module.exports = Foo;
                target_tok = self.peek()
                if target_tok.kind == "ident":
                    self.exports.add("default")
                    self.exports.add(target_tok.val)
                    self.sink.add("entrypoint", self.fid, self.intern.intern(target_tok.val), self.intern.intern("export"))
                    self.sink.add(
                        "reexports",
                        self.fid,
                        self.intern.intern("default"),
                        self.intern.intern(self.dotted),
                        self.intern.intern(target_tok.val),
                    )
            elif self.match("punct", "."):
                # module.exports.foo = foo;
                exp_prop = self.peek()
                if exp_prop.kind == "ident":
                    self.exports.add(exp_prop.val)
                    self.sink.add("entrypoint", self.fid, self.intern.intern(exp_prop.val), self.intern.intern("export"))
            return

        # exports.foo = ...
        if tok.val == "exports" and self.peek(1).val == "." and self.peek(2).kind == "ident":
            self.exports.add(self.peek(2).val)
            self.sink.add("entrypoint", self.fid, self.intern.intern(self.peek(2).val), self.intern.intern("export"))
            return

        # Main entrypoint detection (e.g. if (require.main === module))
        if tok.val == "require" and self.peek(1).val == "." and self.peek(2).val == "main":
            self.has_main_guard = True

        # Standalone require: require("./foo.js") or require(dynamicPath)
        if tok.val == "require" and self.peek(1).val == "(":
            self.pos += 2  # consume require, (
            arg_tok = self.peek()
            if arg_tok.kind == "string":
                target_dotted, root_pkg = resolve_js_module(arg_tok.val, self.dotted, self.is_pkg)
                if target_dotted is not None:
                    d_id = self.intern.intern(target_dotted)
                    self.sink.add("imports", self.fid, d_id, self.intern.intern(""), line)
                    self.sink.add("importroot", self.fid, d_id, self.intern.intern(root_pkg), line)
                else:
                    self.sink.add(
                        "unresolved",
                        self.fid,
                        self.intern.intern(arg_tok.val),
                        line,
                        self.intern.intern(base.REASON_RELATIVE_OUT_OF_TREE),
                    )
            else:
                self.sink.add(
                    "unresolved",
                    self.fid,
                    self.intern.intern("dynamic_require"),
                    line,
                    self.intern.intern(base.REASON_DYNAMIC),
                )
            while self.pos < self.n and self.peek().val != ")":
                self.pos += 1
            self.match("punct", ")")
            return

        # Dynamic eval check: eval(...) or window.eval(...) or globalThis.eval(...)
        if tok.val == "eval" and self.peek(1).val == "(":
            self.sink.add(
                "unresolved",
                self.fid,
                self.intern.intern("eval"),
                line,
                self.intern.intern(base.REASON_DYNAMIC),
            )
            self.pos += 2
            depth = 1
            while self.pos < self.n and depth > 0:
                if self.tokens[self.pos].val == "(":
                    depth += 1
                elif self.tokens[self.pos].val == ")":
                    depth -= 1
                self.pos += 1
            return
        if tok.val in ("window", "globalThis") and self.peek(1).val == "." and self.peek(2).val == "eval" and self.peek(3).val == "(":
            self.sink.add(
                "unresolved",
                self.fid,
                self.intern.intern("eval"),
                line,
                self.intern.intern(base.REASON_DYNAMIC),
            )
            self.pos += 4
            depth = 1
            while self.pos < self.n and depth > 0:
                if self.tokens[self.pos].val == "(":
                    depth += 1
                elif self.tokens[self.pos].val == ")":
                    depth -= 1
                self.pos += 1
            return

        # Dynamic call: obj[computed]() or obj?.[computed]() or this[computed]()
        if (tok.kind == "ident" or (tok.kind == "keyword" and tok.val in ("this", "super"))) and (
            self.peek(1).val == "[" or (self.peek(1).val == "?." and self.peek(2).val == "[")
        ):
            p = self.pos + (3 if self.peek(1).val == "?." else 2)
            depth = 1
            while p < self.n and depth > 0:
                if self.tokens[p].val == "[":
                    depth += 1
                elif self.tokens[p].val == "]":
                    depth -= 1
                p += 1
            if p < self.n and self.tokens[p].val == "(":
                self.sink.add(
                    "unresolved",
                    self.fid,
                    self.intern.intern("computed_call"),
                    line,
                    self.intern.intern(base.REASON_DYNAMIC),
                )
                return

        # Call expressions: foo(), utils.foo(), this.bar(), this.#method(), obj?.method(), super.run()
        chain = self._peek_call_chain()
        if chain:
            caller_id = self.intern.intern(self.current_scope)
            p = self.pos
            while p < self.n and self.tokens[p].val != "(":
                p += 1

            if len(chain) == 1:
                # Direct call: foo()
                target_name = chain[0]
                if target_name not in ("require", "import", "eval"):
                    self.sink.add("callsite", self.fid, caller_id, self.intern.intern(target_name), line)

                # HTTP client request: fetch("/api/users") or axios("/api/users")
                if target_name in ("fetch", "axios"):
                    if p + 1 < self.n:
                        first_arg = self.tokens[p + 1]
                        if first_arg.kind == "string":
                            norm_path = base.normalize_route(first_arg.val[1:-1])
                            method = "GET"
                            # Inspect second argument options { method: "POST" }
                            scan_p = p + 2
                            while scan_p < self.n and self.tokens[scan_p].val != ")":
                                if self.tokens[scan_p].val == "method" and scan_p + 2 < self.n and self.tokens[scan_p + 1].val == ":":
                                    m_tok = self.tokens[scan_p + 2]
                                    if m_tok.kind == "string":
                                        method = m_tok.val[1:-1].upper()
                                        break
                                scan_p += 1
                            self.sink.add(
                                "httpcall",
                                self.fid,
                                self.intern.intern(method),
                                self.intern.intern(norm_path),
                                caller_id,
                                line,
                            )
                        elif first_arg.val == "{" and target_name == "axios":
                            # axios({ url: "/api/users", method: "post" })
                            scan_p = p + 2
                            url_str = None
                            method = "GET"
                            while scan_p < self.n and self.tokens[scan_p].val != "}":
                                if self.tokens[scan_p].val == "url" and scan_p + 2 < self.n and self.tokens[scan_p + 1].val == ":":
                                    u_tok = self.tokens[scan_p + 2]
                                    if u_tok.kind == "string":
                                        url_str = u_tok.val[1:-1]
                                elif self.tokens[scan_p].val == "method" and scan_p + 2 < self.n and self.tokens[scan_p + 1].val == ":":
                                    m_tok = self.tokens[scan_p + 2]
                                    if m_tok.kind == "string":
                                        method = m_tok.val[1:-1].upper()
                                scan_p += 1
                            if url_str:
                                norm_path = base.normalize_route(url_str)
                                self.sink.add(
                                    "httpcall",
                                    self.fid,
                                    self.intern.intern(method),
                                    self.intern.intern(norm_path),
                                    caller_id,
                                    line,
                                )
                            else:
                                self.sink.add(
                                    "unresolved",
                                    self.fid,
                                    self.intern.intern("dynamic_http_call"),
                                    line,
                                    self.intern.intern(base.REASON_DYNAMIC),
                                )
                        elif first_arg.val != ")":
                            # Dynamic URL expression
                            self.sink.add(
                                "unresolved",
                                self.fid,
                                self.intern.intern("dynamic_http_call"),
                                line,
                                self.intern.intern(base.REASON_DYNAMIC),
                            )

            elif len(chain) == 2:
                base_name, attr_name = chain[0], chain[1]
                if base_name == "this":
                    # Self call: this.bar() or this.#method()
                    self.sink.add("selfcall", self.fid, caller_id, self.intern.intern(attr_name), line)
                else:
                    # Attribute / member call: utils.foo() or obj.method() or super.run()
                    self.sink.add(
                        "attrcall",
                        self.fid,
                        caller_id,
                        self.intern.intern(base_name),
                        self.intern.intern(attr_name),
                        line,
                    )

                base_l = base_name.lower()
                attr_l = attr_name.lower()

                # Server HTTP routes: app.get("/api/users", handler), router.post(...)
                if (base_l in ("app", "router", "server", "api", "apirouter", "bp", "route") or attr_l in ("get", "post", "put", "delete", "patch", "head", "options")) and attr_l in ("get", "post", "put", "delete", "patch", "head", "options"):
                    if base_l in ("app", "router", "server", "api", "apirouter", "bp", "route"):
                        if p + 1 < self.n:
                            first_arg = self.tokens[p + 1]
                            if first_arg.kind == "string":
                                norm_path = base.normalize_route(first_arg.val[1:-1])
                                handler_name = "<anonymous>"
                                scan_p = p + 2
                                while scan_p < self.n and self.tokens[scan_p].val != ")":
                                    if self.tokens[scan_p].val == ",":
                                        nxt = self.tokens[scan_p + 1] if scan_p + 1 < self.n else None
                                        if nxt and nxt.kind in ("ident", "keyword"):
                                            handler_name = nxt.val
                                            break
                                    scan_p += 1
                                self.sink.add(
                                    "endpoint",
                                    self.fid,
                                    self.intern.intern(attr_l.upper()),
                                    self.intern.intern(norm_path),
                                    self.intern.intern(handler_name),
                                    line,
                                )
                            elif first_arg.val != ")":
                                self.sink.add(
                                    "unresolved",
                                    self.fid,
                                    self.intern.intern("dynamic_http_endpoint"),
                                    line,
                                    self.intern.intern(base.REASON_DYNAMIC),
                                )

                # Client HTTP requests: axios.get("/api/users"), http.post(...), client.request(...)
                is_http_client = (
                    base_l in self.http_clients
                    or base_l in ("axios", "http", "client", "apiclient", "api", "httpclient", "clientinstance", "customclient")
                    or base_l.endswith("client")
                    or base_l.endswith("api")
                    or base_l.startswith("http")
                )
                if is_http_client and attr_l == "request":
                    if p + 1 < self.n and self.tokens[p + 1].val == "{":
                        scan_p = p + 2
                        url_str = None
                        method = "GET"
                        while scan_p < self.n and self.tokens[scan_p].val != "}":
                            if self.tokens[scan_p].val == "url" and scan_p + 2 < self.n and self.tokens[scan_p + 1].val == ":":
                                u_tok = self.tokens[scan_p + 2]
                                if u_tok.kind == "string":
                                    url_str = u_tok.val[1:-1]
                            elif self.tokens[scan_p].val == "method" and scan_p + 2 < self.n and self.tokens[scan_p + 1].val == ":":
                                m_tok = self.tokens[scan_p + 2]
                                if m_tok.kind == "string":
                                    method = m_tok.val[1:-1].upper()
                            scan_p += 1
                        if url_str and url_str.startswith("/"):
                            norm_path = base.normalize_route(url_str)
                            self.sink.add(
                                "httpcall",
                                self.fid,
                                self.intern.intern(method),
                                self.intern.intern(norm_path),
                                caller_id,
                                line,
                            )
                elif is_http_client and attr_l in ("get", "post", "put", "delete", "patch", "head", "options"):
                    if p + 1 < self.n:
                        first_arg = self.tokens[p + 1]
                        if first_arg.kind == "string" and (first_arg.val[1:-1].startswith("/") or base_l in ("axios", "http", "apiclient", "httpclient")):
                            norm_path = base.normalize_route(first_arg.val[1:-1])
                            self.sink.add(
                                "httpcall",
                                self.fid,
                                self.intern.intern(attr_l.upper()),
                                self.intern.intern(norm_path),
                                caller_id,
                                line,
                            )
                        elif first_arg.val != ")" and (base_l in self.http_clients or base_l in ("axios", "http", "apiclient", "httpclient")):
                            self.sink.add(
                                "unresolved",
                                self.fid,
                                self.intern.intern("dynamic_http_call"),
                                line,
                                self.intern.intern(base.REASON_DYNAMIC),
                            )
            elif len(chain) > 2:
                base_name = ".".join(chain[:-1])
                attr_name = chain[-1]
                self.sink.add(
                    "attrcall",
                    self.fid,
                    caller_id,
                    self.intern.intern(base_name),
                    self.intern.intern(attr_name),
                    line,
                )

    def _peek_call_chain(self) -> list[str] | None:
        """Inspect if current position is `a.b.c(...)` or `a?.b(...)` and return `['a', 'b', 'c']`."""
        # If the token is preceded by '.' or '?.', we are in the middle of an expression,
        # not at the beginning of a call chain.
        if self.pos > 0 and self.tokens[self.pos - 1].val in (".", "?."):
            return None

        p = self.pos
        parts: list[str] = []
        while p < self.n:
            tok = self.tokens[p]
            is_valid = (
                (tok.kind == "ident" or (tok.kind == "keyword" and tok.val in ("this", "super")))
                if not parts
                else tok.kind in ("ident", "keyword")
            )
            if is_valid:
                parts.append(tok.val)
                p += 1
                if p < self.n and self.tokens[p].val in (".", "?."):
                    if p + 1 < self.n and self.tokens[p + 1].val == "(":
                        # foo?.()
                        p += 1
                        return parts
                    p += 1
                    # Support this.#method() or obj.#method()
                    if p < self.n and self.tokens[p].val == "#":
                        p += 1
                        if p < self.n and self.tokens[p].kind in ("ident", "keyword"):
                            parts.append(f"#{self.tokens[p].val}")
                            p += 1
                            if p < self.n and self.tokens[p].val in (".", "?."):
                                p += 1
                                continue
                            elif p < self.n and self.tokens[p].val == "(":
                                return parts
                            else:
                                break
                        else:
                            break
                    continue
                elif p < self.n and self.tokens[p].val == "(":
                    return parts
                else:
                    break
            else:
                break
        return None

    def _parse_qualified_name(self) -> str | None:
        """Parse `A` or `pkg.B`."""
        parts: list[str] = []
        while self.pos < self.n:
            tok = self.peek()
            if tok.kind in ("ident", "keyword"):
                parts.append(tok.val)
                self.pos += 1
                if self.match("punct", "."):
                    continue
                break
            break
        return ".".join(parts) if parts else None

    def _skip_params_and_body(self) -> None:
        """Skip over parameter list and execute statement body parsing."""
        if self.match("keyword", "async"):
            pass
        if self.match("keyword", "function"):
            pass
        if self.match("punct", "*"):
            pass
        # Optional named function expression identifier: function named(...) {}
        if self.peek().kind == "ident" and self.peek(1).val != "=>":
            self.pos += 1

        # Parameters: (a, b) or single ident x => ...
        if self.match("punct", "("):
            depth = 1
            while self.pos < self.n and depth > 0:
                tok = self.peek()
                if tok.val == "(":
                    depth += 1
                elif tok.val == ")":
                    depth -= 1
                self.pos += 1
        elif self.peek().kind == "ident" and self.peek(1).val == "=>":
            self.pos += 1

        self.match("punct", "=>")

        # Block body: { ... }
        if self.match("punct", "{"):
            depth = 1
            while self.pos < self.n and depth > 0:
                tok = self.peek()
                if tok.val == "{":
                    depth += 1
                    self.pos += 1
                elif tok.val == "}":
                    depth -= 1
                    self.pos += 1
                else:
                    # Track nested branching and calls inside functions/methods
                    if tok.kind == "keyword" and tok.val in BRANCH_KEYWORDS:
                        self.mccabe += 1
                    elif tok.kind == "punct" and tok.val in BRANCH_OPS:
                        self.mccabe += 1
                    elif tok.kind == "punct" and tok.val == "?":
                        self.mccabe += 1

                    if tok.kind == "keyword":
                        if tok.val in ("function", "async") and self._check_function_decl():
                            self._parse_function_decl()
                            continue
                        elif tok.val == "class":
                            self._parse_class_decl()
                            continue
                        elif tok.val in ("const", "let", "var"):
                            self._parse_var_decl()
                            continue

                    if tok.kind == "ident" or (tok.kind == "keyword" and tok.val in ("this", "super")):
                        self._check_expression_statement()

                    self.pos += 1
        else:
            # Concise arrow body: e.g. (x) => x + 1, (x) => ({ value: x }), (x) => helper(x)
            paren_depth = 0
            brace_depth = 0
            bracket_depth = 0
            start_line = self.peek().line
            while self.pos < self.n:
                tok = self.peek()
                if tok.val == "(":
                    paren_depth += 1
                elif tok.val == ")":
                    paren_depth -= 1
                elif tok.val == "{":
                    brace_depth += 1
                elif tok.val == "}":
                    brace_depth -= 1
                elif tok.val == "[":
                    bracket_depth += 1
                elif tok.val == "]":
                    bracket_depth -= 1

                if paren_depth <= 0 and brace_depth <= 0 and bracket_depth <= 0:
                    if tok.val in (";", ","):
                        break
                    # If on a new line and encountering a statement keyword, concise arrow body ended (ASI)
                    if tok.line > start_line and tok.kind == "keyword" and tok.val in (
                        "const",
                        "let",
                        "var",
                        "function",
                        "class",
                        "export",
                        "import",
                        "return",
                        "if",
                        "for",
                        "while",
                        "switch",
                        "try",
                        "throw",
                    ):
                        break
                if paren_depth < 0 or brace_depth < 0 or bracket_depth < 0:
                    break

                if tok.kind == "keyword" and tok.val in BRANCH_KEYWORDS:
                    self.mccabe += 1
                elif tok.kind == "punct" and tok.val in BRANCH_OPS:
                    self.mccabe += 1
                elif tok.kind == "punct" and tok.val == "?":
                    self.mccabe += 1

                if tok.kind == "ident" or (tok.kind == "keyword" and tok.val in ("this", "super")):
                    self._check_expression_statement()

                self.pos += 1


class JavaScriptExtractor(base.LanguageExtractor):
    """Concrete syntax extractor for JavaScript (ES6+ / ESM / CommonJS)."""

    language = "javascript"
    extractor_id = base.EXT_JAVASCRIPT
    version = base.VERSIONS[base.EXT_JAVASCRIPT]
    extensions = frozenset({".js", ".mjs", ".cjs"})

    def extract(
        self,
        text: str,
        relpath: str,
        intern: Any,
        loc: int,
        dotted: str | None = None,
        is_pkg: bool | None = None,
    ) -> dict[str, list[tuple[int, ...]]]:
        if dotted is None or is_pkg is None:
            dotted, is_pkg = base.module_dotted(relpath)
        sink = FactSink()
        fid = intern.intern(relpath)

        try:
            tokens = tokenize(text)
        except Exception as exc:
            sink.add(
                "unresolved",
                fid,
                intern.intern(str(exc)[:120]),
                1,
                intern.intern(base.REASON_PARSE_ERROR),
            )
            sink.add("complexity", fid, 1, loc)
            return sink.facts

        v = JSVisitor(sink, intern, fid, relpath, dotted, is_pkg, tokens)
        try:
            v.parse()
        except Exception as exc:
            sink.add(
                "unresolved",
                fid,
                intern.intern(str(exc)[:120]),
                1,
                intern.intern(base.REASON_PARSE_ERROR),
            )
            sink.add("complexity", fid, 1, loc)
            return sink.facts

        for name in sorted(v.exports):
            sink.add("entrypoint", fid, intern.intern(name), intern.intern("export"))
        if v.has_main_guard:
            sink.add("entrypoint", fid, intern.intern("<module>"), intern.intern("main"))

        sink.add("complexity", fid, v.mccabe, loc)
        return sink.facts


_DEFAULT_JAVASCRIPT_EXTRACTOR = JavaScriptExtractor()
base.DEFAULT_REGISTRY.register(_DEFAULT_JAVASCRIPT_EXTRACTOR)


def extract(
    text: str,
    relpath: str,
    intern: Any,
    loc: int,
    dotted: str | None = None,
    is_pkg: bool | None = None,
) -> dict[str, list[tuple[int, ...]]]:
    """Module-level entry point delegating to JavaScriptExtractor."""
    return _DEFAULT_JAVASCRIPT_EXTRACTOR.extract(
        text, relpath, intern, loc, dotted=dotted, is_pkg=is_pkg
    )
