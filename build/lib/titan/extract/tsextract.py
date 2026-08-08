"""TypeScript syntax extractor for Project Titan.

Extracts definitions, imports, re-exports, calls, inheritance, entry points,
and complexity from TypeScript (TS / TSX / ES6+ / CommonJS) into the universal
FactSink schema without semantics or cross-file resolution.
"""

from __future__ import annotations

import posixpath
import re
from pathlib import Path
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
        # TypeScript specific keywords
        "type",
        "interface",
        "enum",
        "implements",
        "declare",
        "abstract",
        "readonly",
        "public",
        "private",
        "protected",
        "override",
        "satisfies",
        "keyof",
        "infer",
        "is",
        "asserts",
        "namespace",
        "module",
        "global",
        "any",
        "unknown",
        "never",
        "symbol",
        "string",
        "number",
        "boolean",
        "bigint",
        "undefined",
        "object",
        "null",
    }
)

BRANCH_KEYWORDS = frozenset({"if", "case", "for", "while", "do", "catch"})
BRANCH_OPS = frozenset({"&&", "||", "??", "&&=", "||=", "??="})


class Token(NamedTuple):
    kind: str  # "ident", "keyword", "string", "number", "punct", "regex", "eof", "decorator"
    val: str
    line: int
    col: int


def tokenize(text: str, is_tsx: bool = False) -> list[Token]:
    """Tokenize TypeScript source code into tokens, tracking line and column."""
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
                    "^=",
                    "&=",
                    "|=",
                ):
                    is_regex = True
                elif prev.kind == "keyword" and prev.val in (
                    "return",
                    "case",
                    "throw",
                    "yield",
                    "await",
                    "typeof",
                    "void",
                    "delete",
                    "default",
                    "do",
                    "else",
                    "in",
                    "of",
                    "instanceof",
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
                    else:
                        col += 1
                    i += 1
                    if escaped:
                        escaped = False
                    elif ch == "\\":
                        escaped = True
                    elif ch == "[" and not escaped:
                        in_char_class = True
                    elif ch == "]" and in_char_class and not escaped:
                        in_char_class = False
                    elif ch == "/" and not in_char_class and not escaped:
                        # Consume trailing regex flags (g, i, m, s, u, y, d, v)
                        while i < n and (
                            text[i].isalnum() or text[i] in ("g", "i", "m", "s", "u", "y", "d", "v")
                        ):
                            val_chars.append(text[i])
                            i += 1
                            col += 1
                        break
                tokens.append(Token("regex", "".join(val_chars), start_line, start_col))
                continue

        # Numbers
        if c.isdigit() or (c == "." and i + 1 < n and text[i + 1].isdigit()):
            start_line = line
            start_col = col
            val_chars = []
            if c == "0" and i + 1 < n and text[i + 1] in ("x", "X", "b", "B", "o", "O"):
                val_chars.append(text[i])
                val_chars.append(text[i + 1])
                i += 2
                col += 2
                while i < n and (text[i].isalnum() or text[i] == "_"):
                    val_chars.append(text[i])
                    i += 1
                    col += 1
            else:
                has_dot = False
                has_exp = False
                while i < n:
                    ch = text[i]
                    if ch.isdigit() or ch == "_":
                        val_chars.append(ch)
                        i += 1
                        col += 1
                    elif ch == "." and not has_dot and not has_exp:
                        has_dot = True
                        val_chars.append(ch)
                        i += 1
                        col += 1
                    elif ch in ("e", "E") and not has_exp:
                        has_exp = True
                        val_chars.append(ch)
                        i += 1
                        col += 1
                        if i < n and text[i] in ("+", "-"):
                            val_chars.append(text[i])
                            i += 1
                            col += 1
                    elif ch in ("n", "N"):  # BigInt
                        val_chars.append(ch)
                        i += 1
                        col += 1
                        break
                    else:
                        break
            tokens.append(Token("number", "".join(val_chars), start_line, start_col))
            continue

        # Decorators (@ident or @obj.method)
        if c == "@":
            start_line = line
            start_col = col
            val_chars = ["@"]
            i += 1
            col += 1
            while i < n and (text[i].isalnum() or text[i] in ("_", "$", ".")):
                val_chars.append(text[i])
                i += 1
                col += 1
            tokens.append(Token("decorator", "".join(val_chars), start_line, start_col))
            continue

        # Identifiers and keywords (including private identifiers starting with #)
        if c.isalpha() or c in ("_", "$", "#"):
            start_line = line
            start_col = col
            val_chars = [c]
            i += 1
            col += 1
            while i < n and (text[i].isalnum() or text[i] in ("_", "$")):
                val_chars.append(text[i])
                i += 1
                col += 1
            ident = "".join(val_chars)
            kind = "keyword" if ident in KEYWORDS else "ident"
            tokens.append(Token(kind, ident, start_line, start_col))
            continue

        # Multi-character punctuation operators
        start_line = line
        start_col = col
        two = text[i : i + 2]
        three = text[i : i + 3]
        four = text[i : i + 4]

        if four in (">>>=",):
            tokens.append(Token("punct", four, start_line, start_col))
            i += 4
            col += 4
            continue
        if three in ("===", "!==", "...", "**=", "<<=", ">>=", "&&=", "||=", "??="):
            tokens.append(Token("punct", three, start_line, start_col))
            i += 3
            col += 3
            continue
        if two in (
            "=>",
            "==",
            "!=",
            "<=",
            ">=",
            "&&",
            "||",
            "??",
            "?.",
            "+=",
            "-=",
            "*=",
            "/=",
            "%=",
            "&=",
            "|=",
            "^=",
            "**",
            "++",
            "--",
            "<<",
            ">>",
            "</",
            "/>",
        ):
            tokens.append(Token("punct", two, start_line, start_col))
            i += 2
            col += 2
            continue

        # Single character punctuation
        tokens.append(Token("punct", c, start_line, start_col))
        i += 1
        col += 1

    tokens.append(Token("eof", "", line, col))
    return tokens


class TSVisitor:
    """Recursive-descent syntax visitor for TypeScript and TSX."""

    def __init__(
        self,
        sink: FactSink,
        intern: Any,
        fid: int,
        relpath: str,
        dotted: str,
        is_pkg: bool,
        tokens: list[Token],
        tsconfig_paths: dict[str, list[str]] | None = None,
    ) -> None:
        self.sink = sink
        self.intern = intern
        self.fid = fid
        self.relpath = relpath
        self.dotted = dotted
        self.is_pkg = is_pkg
        self.tokens = tokens
        self.n = len(tokens)
        self.pos = 0
        self.current_caller = "<top>"
        self.current_class: str | None = None
        self.mccabe = 1
        self.tsconfig_paths = tsconfig_paths or {}
        self.http_clients: set[str] = set()

    def peek(self, offset: int = 0) -> Token:
        idx = self.pos + offset
        if idx < self.n:
            return self.tokens[idx]
        return Token("eof", "", 0, 0)

    def match(self, kind: str, val: str | None = None) -> bool:
        tok = self.peek()
        if tok.kind == kind and (val is None or tok.val == val):
            self.pos += 1
            return True
        return False

    def expect(self, kind: str, val: str | None = None) -> Token | None:
        tok = self.peek()
        if tok.kind == kind and (val is None or tok.val == val):
            self.pos += 1
            return tok
        return None

    def _skip_type(self) -> None:
        """Skip a type annotation or type expression safely without inventing runtime calls."""
        angle_depth = 0
        paren_depth = 0
        brace_depth = 0
        bracket_depth = 0

        while self.pos < self.n:
            tok = self.peek()
            if tok.kind == "eof":
                break

            if tok.val == "<":
                angle_depth += 1
            elif tok.val == ">":
                if angle_depth > 0:
                    angle_depth -= 1
            elif tok.val == "(":
                paren_depth += 1
            elif tok.val == ")":
                if paren_depth > 0:
                    paren_depth -= 1
                elif angle_depth <= 0 and brace_depth <= 0 and bracket_depth <= 0:
                    break
            elif tok.val == "{":
                if angle_depth <= 0 and paren_depth <= 0 and brace_depth <= 0 and bracket_depth <= 0:
                    # Method / function body starting! Stop immediately
                    break
                brace_depth += 1
            elif tok.val == "}":
                if brace_depth > 0:
                    brace_depth -= 1
                elif angle_depth <= 0 and paren_depth <= 0 and bracket_depth <= 0:
                    break
            elif tok.val == "[":
                bracket_depth += 1
            elif tok.val == "]":
                if bracket_depth > 0:
                    bracket_depth -= 1
            elif (
                tok.val in (";", ",", "=", "=>")
                and angle_depth <= 0
                and paren_depth <= 0
                and brace_depth <= 0
                and bracket_depth <= 0
            ):
                break

            self.pos += 1

    def _skip_type_parameters(self) -> None:
        """Skip <T, U extends Base<V> = Default> generic parameters."""
        if not self.match("punct", "<"):
            return
        depth = 1
        brace_depth = 0
        while self.pos < self.n and depth > 0:
            tok = self.peek()
            if tok.val == "{":
                brace_depth += 1
            elif tok.val == "}":
                if brace_depth > 0:
                    brace_depth -= 1
            elif tok.val == "<":
                depth += 1
            elif tok.val == ">" and brace_depth <= 0:
                depth -= 1
            elif tok.kind == "eof" or tok.val == ";":
                break
            self.pos += 1

    def _skip_decorator(self) -> None:
        """Consume leading @decorator or @decorator(...) expressions."""
        while self.peek().kind == "decorator":
            self.pos += 1  # consume decorator token (e.g. '@Get')
            if self.match("punct", "("):
                depth = 1
                while self.pos < self.n and depth > 0:
                    tok = self.peek()
                    if tok.val == "(":
                        depth += 1
                    elif tok.val == ")":
                        depth -= 1
                    self.pos += 1

    def parse(self) -> None:
        """Parse all top-level statements."""
        while self.pos < self.n:
            tok = self.peek()
            if tok.kind == "eof":
                break

            # Skip decorators
            if tok.kind == "decorator":
                self._skip_decorator()
                continue

            # McCabe cyclomatic complexity calculation on branching keywords/operators
            if tok.kind == "keyword" and tok.val in BRANCH_KEYWORDS:
                self.mccabe += 1
            elif tok.kind == "punct" and tok.val in BRANCH_OPS:
                self.mccabe += 1
            elif tok.kind == "punct" and tok.val == "?":
                # Only ternary operator '?' counts toward complexity, not optional chaining '?.' or optional property '?:'
                prev = self.tokens[self.pos - 1] if self.pos > 0 else None
                nxt = self.peek(1)
                if nxt.val != "." and nxt.val != ":" and nxt.val != "(" and nxt.val != "[":
                    if prev is None or prev.kind not in ("ident", "keyword", "punct"):
                        self.mccabe += 1
                    elif prev.val not in (":", "?"):
                        self.mccabe += 1

            # Top-level declarations
            if tok.kind == "keyword":
                if tok.val == "export":
                    self._parse_export()
                    continue
                elif tok.val == "import":
                    self._parse_import()
                    continue
                elif tok.val in ("function", "async"):
                    if self._parse_function_declaration():
                        continue
                elif tok.val in ("class", "abstract"):
                    if self._parse_class_declaration():
                        continue
                elif tok.val == "interface":
                    self._parse_interface_declaration()
                    continue
                elif tok.val == "type":
                    if self._parse_type_alias():
                        continue
                elif tok.val == "enum":
                    if self._parse_enum_declaration():
                        continue
                elif tok.val == "const":
                    if self._parse_enum_declaration():
                        continue
                    if self._parse_variable_declaration():
                        continue
                elif tok.val in ("let", "var"):
                    if self._parse_variable_declaration():
                        continue

            # Expression statement (free calls, method calls, etc.)
            self._check_expression_statement()
            self.pos += 1

        self.sink.add("complexity", self.fid, self.mccabe, len(self.tokens))

    def _parse_interface_declaration(self) -> None:
        """Parse `interface Name<T> [extends Base1, Base2] { ... }`."""
        if not self.match("keyword", "interface"):
            return
        name_tok = self.expect("ident")
        if not name_tok:
            return
        name = name_tok.val
        start_line = name_tok.line

        self._skip_type_parameters()

        # Consumes `extends Base1, Base2` without emitting class `inherits`
        if self.match("keyword", "extends"):
            while self.pos < self.n:
                tok = self.peek()
                if tok.val == "{" or tok.val == ";":
                    break
                self.pos += 1

        end_line = start_line
        if self.match("punct", "{"):
            depth = 1
            while self.pos < self.n and depth > 0:
                tok = self.peek()
                if tok.val == "{":
                    depth += 1
                elif tok.val == "}":
                    depth -= 1
                    end_line = tok.line
                self.pos += 1

        self.sink.add(
            "defines",
            self.fid,
            self.intern.intern(name),
            self.intern.intern(base.KIND_INTERFACE),
            start_line,
            end_line,
        )

    def _parse_type_alias(self) -> bool:
        """Parse `type Name<T> = TypeExpression;`."""
        if not (self.peek().val == "type" and self.peek(1).kind == "ident" and (self.peek(2).val in ("=", "<"))):
            return False
        self.match("keyword", "type")
        name_tok = self.expect("ident")
        if not name_tok:
            return False
        name = name_tok.val
        start_line = name_tok.line

        self._skip_type_parameters()
        self.match("punct", "=")
        self._skip_type()
        self.match("punct", ";")

        self.sink.add(
            "defines",
            self.fid,
            self.intern.intern(name),
            self.intern.intern(base.KIND_TYPE),
            start_line,
            start_line,
        )
        return True

    def _parse_enum_declaration(self) -> bool:
        """Parse `[const] enum Name { Member1, Member2 = 1 }`."""
        start_pos = self.pos
        if self.peek().val == "const" and self.peek(1).val == "enum":
            self.match("keyword", "const")
        elif self.peek().val != "enum":
            self.pos = start_pos
            return False

        self.match("keyword", "enum")
        name_tok = self.expect("ident")
        if not name_tok:
            self.pos = start_pos
            return False

        name = name_tok.val
        start_line = name_tok.line
        end_line = start_line

        self.sink.add(
            "defines",
            self.fid,
            self.intern.intern(name),
            self.intern.intern(base.KIND_ENUM),
            start_line,
            end_line,
        )

        if self.match("punct", "{"):
            while self.pos < self.n:
                tok = self.peek()
                if tok.val == "}":
                    end_line = tok.line
                    self.pos += 1
                    break
                if tok.kind in ("ident", "string"):
                    member_name = f"{name}.{tok.val}"
                    self.sink.add(
                        "member",
                        self.fid,
                        self.intern.intern(member_name),
                        self.intern.intern(name),
                    )
                    self.sink.add(
                        "defines",
                        self.fid,
                        self.intern.intern(member_name),
                        self.intern.intern(base.KIND_CONST),
                        tok.line,
                        tok.line,
                    )
                    self.pos += 1
                    if self.match("punct", "="):
                        while self.pos < self.n and self.peek().val not in (",", "}"):
                            self.pos += 1
                if not self.match("punct", ","):
                    if self.peek().val == "}":
                        end_line = self.peek().line
                        self.pos += 1
                        break
                    self.pos += 1

        return True

    def _parse_import(self) -> None:
        """Parse ESM and CommonJS imports with type-only safety."""
        import_tok = self.expect("keyword", "import")
        if not import_tok:
            return

        is_type_only = False
        if self.match("keyword", "type"):
            is_type_only = True

        default_name = None
        named_imports: list[tuple[str, str, bool]] = []
        wildcard_name = None

        # Side-effect import: import "mod"
        if self.peek().kind == "string":
            mod_str = self.peek().val
            self.pos += 1
            self.match("punct", ";")
            target_dotted, root_pkg = base.resolve_module(
                mod_str, self.dotted, self.is_pkg, self.tsconfig_paths
            )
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
                self.sink.add("imports", self.fid, d_id, self.intern.intern(""), import_tok.line)
                self.sink.add("importroot", self.fid, d_id, r_id, import_tok.line)
            return

        # Default import: import foo ... or import type foo ...
        if self.peek().kind == "ident":
            default_name = self.peek().val
            self.pos += 1
            if self.match("punct", ","):
                pass

        # Wildcard import: import * as utils from "mod"
        if self.match("punct", "*"):
            if self.match("keyword", "as"):
                alias_tok = self.expect("ident")
                if alias_tok:
                    wildcard_name = alias_tok.val

        # Named imports: import { a, type b, c as d } from "mod"
        if self.match("punct", "{"):
            while self.pos < self.n and self.peek().val != "}":
                inline_type = False
                if self.peek().val == "type" and self.peek(1).kind in ("ident", "keyword"):
                    inline_type = True
                    self.pos += 1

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
                    named_imports.append((orig_name, alias, inline_type))
                if not self.match("punct", ","):
                    break
            self.match("punct", "}")

        # 'from' clause
        if self.match("keyword", "from"):
            if self.peek().kind == "string":
                mod_str = self.peek().val
                self.pos += 1
                target_dotted, root_pkg = base.resolve_module(
                    mod_str, self.dotted, self.is_pkg, self.tsconfig_paths
                )
                if target_dotted is None:
                    if not is_type_only:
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

                    # Distinguish type-only imports from runtime imports
                    if not is_type_only:
                        if default_name:
                            self.sink.add(
                                "imports", self.fid, d_id, self.intern.intern(default_name), import_tok.line
                            )
                            self.sink.add("importroot", self.fid, d_id, r_id, import_tok.line)

                        if wildcard_name:
                            self.sink.add(
                                "wildcard", self.fid, d_id, import_tok.line
                            )
                            self.sink.add(
                                "imports", self.fid, d_id, self.intern.intern(wildcard_name), import_tok.line
                            )
                            self.sink.add("importroot", self.fid, d_id, r_id, import_tok.line)

                        has_runtime_named = False
                        for orig, alias, inline_t in named_imports:
                            if not inline_t:
                                has_runtime_named = True
                                self.sink.add(
                                    "imports_symbol",
                                    self.fid,
                                    d_id,
                                    self.intern.intern(orig),
                                    self.intern.intern(alias),
                                    import_tok.line,
                                )
                        if has_runtime_named:
                            self.sink.add("importroot", self.fid, d_id, r_id, import_tok.line)

        self.match("punct", ";")

    def _parse_export(self) -> None:
        """Parse export declarations (functions, classes, interfaces, types, enums, re-exports)."""
        export_tok = self.expect("keyword", "export")
        if not export_tok:
            return

        # export default ...
        if self.match("keyword", "default"):
            tok = self.peek()
            if tok.val == "function":
                self._parse_function_declaration(is_default_export=True)
            elif tok.val == "class":
                self._parse_class_declaration(is_default_export=True)
            elif tok.kind == "ident":
                self.sink.add(
                    "entrypoint",
                    self.fid,
                    self.intern.intern(tok.val),
                    self.intern.intern("export"),
                )
                self.pos += 1
                self.match("punct", ";")
            return

        # export type { ... } from "mod" or export type Name = ...
        if self.peek().val == "type":
            if self.peek(1).val == "{":
                self.pos += 1  # consume 'type'
                self.match("punct", "{")
                while self.pos < self.n and self.peek().val != "}":
                    self.pos += 1
                self.match("punct", "}")
                if self.match("keyword", "from"):
                    if self.peek().kind == "string":
                        self.pos += 1
                self.match("punct", ";")
                return
            elif self.peek(1).kind == "ident":
                self._parse_type_alias()
                return

        # export interface ...
        if self.peek().val == "interface":
            self._parse_interface_declaration()
            return

        # export enum ...
        if self.peek().val in ("enum", "const") and (self.peek().val == "enum" or self.peek(1).val == "enum"):
            self._parse_enum_declaration()
            return

        # export { a, type b, c as d } [from "mod"]
        if self.match("punct", "{"):
            reexport_items: list[tuple[str, str, bool]] = []
            while self.pos < self.n and self.peek().val != "}":
                inline_type = False
                if self.peek().val == "type" and self.peek(1).kind in ("ident", "keyword"):
                    inline_type = True
                    self.pos += 1
                orig_tok = self.peek()
                if orig_tok.kind in ("ident", "keyword"):
                    self.pos += 1
                    orig_name = orig_tok.val
                    alias = orig_name
                    if self.match("keyword", "as"):
                        alias_tok = self.peek()
                        if alias_tok.kind in ("ident", "keyword"):
                            self.pos += 1
                            alias = alias_tok.val
                    reexport_items.append((orig_name, alias, inline_type))
                if not self.match("punct", ","):
                    break
            self.match("punct", "}")

            if self.match("keyword", "from"):
                if self.peek().kind == "string":
                    mod_str = self.peek().val
                    self.pos += 1
                    target_dotted, root_pkg = base.resolve_module(
                        mod_str, self.dotted, self.is_pkg, self.tsconfig_paths
                    )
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
                        for orig, alias, inline_t in reexport_items:
                            if not inline_t:
                                self.sink.add(
                                    "reexports",
                                    self.fid,
                                    self.intern.intern(alias),
                                    d_id,
                                    self.intern.intern(orig),
                                )
            else:
                # Named local exports
                for orig, alias, inline_t in reexport_items:
                    self.sink.add(
                        "entrypoint",
                        self.fid,
                        self.intern.intern(orig),
                        self.intern.intern("export"),
                    )
            self.match("punct", ";")
            return

        # export * from "mod" or export * as utils from "mod"
        if self.match("punct", "*"):
            export_alias = ""
            if self.match("keyword", "as"):
                alias_tok = self.expect("ident")
                if alias_tok:
                    export_alias = alias_tok.val
            if self.match("keyword", "from"):
                if self.peek().kind == "string":
                    mod_str = self.peek().val
                    self.pos += 1
                    target_dotted, root_pkg = base.resolve_module(
                        mod_str, self.dotted, self.is_pkg, self.tsconfig_paths
                    )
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
                        if export_alias:
                            self.sink.add(
                                "reexports",
                                self.fid,
                                self.intern.intern(export_alias),
                                d_id,
                                self.intern.intern("*"),
                            )
                        else:
                            self.sink.add("wildcard", self.fid, d_id, export_tok.line)
            self.match("punct", ";")
            return

        # export function / class / const / let / var
        if self.peek().val in ("function", "async"):
            self._parse_function_declaration(is_export=True)
        elif self.peek().val in ("class", "abstract"):
            self._parse_class_declaration(is_export=True)
        elif self.peek().val in ("const", "let", "var"):
            self._parse_variable_declaration(is_export=True)

    def _parse_function_declaration(
        self, is_export: bool = False, is_default_export: bool = False
    ) -> bool:
        """Parse `[async] function [*] name<T>(params): ReturnType { body }`."""
        start_pos = self.pos
        if self.peek().val == "async" and self.peek(1).val == "function":
            self.match("keyword", "async")
        elif self.peek().val != "function":
            self.pos = start_pos
            return False

        self.match("keyword", "function")
        self.match("punct", "*")  # generator function*

        name_tok = self.expect("ident")
        if not name_tok:
            if is_default_export:
                name = "default"
                start_line = self.peek().line
            else:
                self.pos = start_pos
                return False
        else:
            name = name_tok.val
            start_line = name_tok.line

        self._skip_type_parameters()

        # Parameters
        if self.match("punct", "("):
            depth = 1
            while self.pos < self.n and depth > 0:
                tok = self.peek()
                if tok.val == "(":
                    depth += 1
                elif tok.val == ")":
                    depth -= 1
                self.pos += 1

        # Return type annotation `: ReturnType`
        if self.match("punct", ":"):
            self._skip_type()

        # Body
        end_line = start_line
        old_caller = self.current_caller
        self.current_caller = name
        try:
            if self.match("punct", "{"):
                depth = 1
                while self.pos < self.n and depth > 0:
                    tok = self.peek()
                    if tok.val == "{":
                        depth += 1
                    elif tok.val == "}":
                        depth -= 1
                        end_line = tok.line
                    elif tok.kind == "keyword" and tok.val in BRANCH_KEYWORDS:
                        self.mccabe += 1
                    elif tok.kind == "punct" and tok.val in BRANCH_OPS:
                        self.mccabe += 1
                    elif tok.kind == "punct" and tok.val == "?":
                        self.mccabe += 1
                    elif tok.kind == "keyword" and tok.val in ("const", "let", "var"):
                        if self._parse_variable_declaration():
                            continue
                    elif tok.kind == "keyword" and tok.val in ("function", "async"):
                        if self._parse_function_declaration():
                            continue
                    elif tok.kind == "ident" or (tok.kind == "keyword" and tok.val in ("this", "super")):
                        self._check_expression_statement()

                    self.pos += 1
            elif self.match("punct", ";"):
                pass
        finally:
            self.current_caller = old_caller

        self.sink.add(
            "defines",
            self.fid,
            self.intern.intern(name),
            self.intern.intern(base.KIND_FUNCTION),
            start_line,
            end_line,
        )
        if is_export or is_default_export:
            self.sink.add(
                "entrypoint",
                self.fid,
                self.intern.intern(name),
                self.intern.intern("export"),
            )
        return True

    def _parse_class_declaration(
        self, is_export: bool = False, is_default_export: bool = False
    ) -> bool:
        """Parse `[abstract] class Name<T> [extends Super<T>] [implements I1, I2] { members }`."""
        start_pos = self.pos
        if self.peek().val == "abstract" and self.peek(1).val == "class":
            self.match("keyword", "abstract")
        elif self.peek().val != "class":
            self.pos = start_pos
            return False

        self.match("keyword", "class")
        name_tok = self.expect("ident")
        if not name_tok:
            if is_default_export:
                name = "default"
                start_line = self.peek().line
            else:
                self.pos = start_pos
                return False
        else:
            name = name_tok.val
            start_line = name_tok.line

        self._skip_type_parameters()

        # Extends
        if self.match("keyword", "extends"):
            super_tok = self.expect("ident")
            if super_tok:
                self.sink.add(
                    "inherits",
                    self.fid,
                    self.intern.intern(name),
                    self.intern.intern(super_tok.val),
                )
                self._skip_type_parameters()

        # Implements
        if self.match("keyword", "implements"):
            while self.pos < self.n:
                tok = self.peek()
                if tok.val == "{":
                    break
                self.pos += 1

        end_line = start_line
        old_class = self.current_class
        self.current_class = name
        try:
            if self.match("punct", "{"):
                while self.pos < self.n:
                    tok = self.peek()
                    if tok.val == "}":
                        end_line = tok.line
                        self.pos += 1
                        break
                    self._parse_class_member(name)
        finally:
            self.current_class = old_class

        self.sink.add(
            "defines",
            self.fid,
            self.intern.intern(name),
            self.intern.intern(base.KIND_CLASS),
            start_line,
            end_line,
        )
        if is_export or is_default_export:
            self.sink.add(
                "entrypoint",
                self.fid,
                self.intern.intern(name),
                self.intern.intern("export"),
            )
        return True

    def _parse_class_member(self, class_name: str) -> None:
        """Parse a class member (method, constructor, property, abstract method, static block)."""
        decorators = []
        while self.peek().kind == "decorator":
            dec_tok = self.peek()
            dec_name = dec_tok.val[1:] if dec_tok.val.startswith("@") else dec_tok.val
            self.pos += 1
            dec_arg = None
            if self.match("punct", "("):
                if self.peek().kind == "string":
                    dec_arg = self.peek().val[1:-1]
                depth = 1
                while self.pos < self.n and depth > 0:
                    tok = self.peek()
                    if tok.val == "(":
                        depth += 1
                    elif tok.val == ")":
                        depth -= 1
                    self.pos += 1
            decorators.append((dec_name, dec_arg, dec_tok.line))

        # Static block: static { ... }
        if self.peek().val == "static" and self.peek(1).val == "{":
            self.pos += 2
            depth = 1
            while self.pos < self.n and depth > 0:
                tok = self.peek()
                if tok.val == "{":
                    depth += 1
                elif tok.val == "}":
                    depth -= 1
                self.pos += 1
            return

        # Access modifiers and keywords
        while self.peek().val in (
            "public",
            "private",
            "protected",
            "readonly",
            "override",
            "abstract",
            "static",
            "declare",
            "async",
            "get",
            "set",
        ):
            nxt = self.peek(1)
            if nxt.val in ("(", "=", ";", ":", "<", "!"):
                break
            self.pos += 1

        name_tok = self.peek()
        if name_tok.kind not in ("ident", "keyword", "string"):
            self.pos += 1
            return

        member_name = name_tok.val
        start_line = name_tok.line
        self.pos += 1

        self._skip_type_parameters()

        # Property declaration: prop: Type = init; or prop!: Type; or prop?: Type;
        if self.match("punct", "!") or self.match("punct", "?"):
            pass
        if self.match("punct", ":"):
            self._skip_type()
        if self.match("punct", "="):
            while self.pos < self.n and self.peek().val not in (";", "}"):
                if self.peek().kind == "ident":
                    self._check_expression_statement()
                self.pos += 1
            self.match("punct", ";")
            return
        elif self.match("punct", ";"):
            return

        # Method: name(params): ReturnType { body }
        if self.match("punct", "("):
            depth = 1
            while self.pos < self.n and depth > 0:
                tok = self.peek()
                if tok.val == "(":
                    depth += 1
                elif tok.val == ")":
                    depth -= 1
                self.pos += 1

            if self.match("punct", ":"):
                self._skip_type()

            full_symbol = f"{class_name}.{member_name}"
            self.sink.add(
                "member",
                self.fid,
                self.intern.intern(full_symbol),
                self.intern.intern(class_name),
            )
            self.sink.add(
                "methname",
                self.fid,
                self.intern.intern(full_symbol),
                self.intern.intern(member_name),
            )

            for dec_name, dec_arg, dec_line in decorators:
                dec_l = dec_name.lower()
                if dec_l in ("get", "post", "put", "delete", "patch", "head", "options"):
                    if dec_arg is not None:
                        norm_p = base.normalize_route(dec_arg)
                        self.sink.add(
                            "endpoint",
                            self.fid,
                            self.intern.intern(dec_l.upper()),
                            self.intern.intern(norm_p),
                            self.intern.intern(full_symbol),
                            dec_line,
                        )
                    else:
                        self.sink.add(
                            "unresolved",
                            self.fid,
                            self.intern.intern("dynamic_http_endpoint"),
                            dec_line,
                            self.intern.intern(base.REASON_DYNAMIC),
                        )

            end_line = start_line
            old_caller = self.current_caller
            self.current_caller = full_symbol
            try:
                if self.match("punct", "{"):
                    depth = 1
                    while self.pos < self.n and depth > 0:
                        tok = self.peek()
                        if tok.val == "{":
                            depth += 1
                        elif tok.val == "}":
                            depth -= 1
                            end_line = tok.line
                        elif tok.kind == "keyword" and tok.val in BRANCH_KEYWORDS:
                            self.mccabe += 1
                        elif tok.kind == "punct" and tok.val in BRANCH_OPS:
                            self.mccabe += 1
                        elif tok.kind == "punct" and tok.val == "?":
                            self.mccabe += 1
                        elif tok.kind == "keyword" and tok.val in ("const", "let", "var"):
                            if self._parse_variable_declaration():
                                continue
                        elif tok.kind == "ident" or (
                            tok.kind == "keyword" and tok.val in ("this", "super")
                        ):
                            self._check_expression_statement()

                        self.pos += 1
                elif self.match("punct", ";"):
                    pass
            finally:
                self.current_caller = old_caller

            self.sink.add(
                "defines",
                self.fid,
                self.intern.intern(full_symbol),
                self.intern.intern(base.KIND_METHOD),
                start_line,
                end_line,
            )

    def _parse_variable_declaration(self, is_export: bool = False) -> bool:
        """Parse `const/let/var x: Type = expr, y = () => {}`."""
        if not self.match("keyword", "const") and not self.match("keyword", "let") and not self.match("keyword", "var"):
            return False

        while self.pos < self.n:
            name_tok = self.expect("ident")
            if not name_tok:
                # Handle destructuring: const { a, b } = expr
                if self.match("punct", "{") or self.match("punct", "["):
                    depth = 1
                    while self.pos < self.n and depth > 0:
                        tok = self.peek()
                        if tok.val in ("{", "["):
                            depth += 1
                        elif tok.val in ("}", "]"):
                            depth -= 1
                        self.pos += 1
                else:
                    break

            name = name_tok.val if name_tok else None
            start_line = name_tok.line if name_tok else self.peek().line

            # Optional type annotation: `: Type`
            if self.match("punct", ":"):
                self._skip_type()

            if self.match("punct", "="):
                # Check for arrow function: `const add = <T>(x: T): T => x;`
                arrow_pos = self.pos
                is_arrow = False
                if self.peek().val == "<":
                    self._skip_type_parameters()
                if self.peek().val == "(":
                    depth = 1
                    self.pos += 1
                    while self.pos < self.n and depth > 0:
                        tok = self.peek()
                        if tok.val == "(":
                            depth += 1
                        elif tok.val == ")":
                            depth -= 1
                        self.pos += 1
                    if self.match("punct", ":"):
                        self._skip_type()
                    if self.match("punct", "=>"):
                        is_arrow = True

                if is_arrow and name:
                    end_line = start_line
                    old_caller = self.current_caller
                    self.current_caller = name
                    try:
                        if self.match("punct", "{"):
                            depth = 1
                            while self.pos < self.n and depth > 0:
                                tok = self.peek()
                                if tok.val == "{":
                                    depth += 1
                                elif tok.val == "}":
                                    depth -= 1
                                    end_line = tok.line
                                elif tok.kind == "keyword" and tok.val in BRANCH_KEYWORDS:
                                    self.mccabe += 1
                                elif tok.kind == "punct" and tok.val in BRANCH_OPS:
                                    self.mccabe += 1
                                elif tok.kind == "ident" or (
                                    tok.kind == "keyword" and tok.val in ("this", "super")
                                ):
                                    self._check_expression_statement()
                                self.pos += 1
                        else:
                            # Concise arrow body
                            while self.pos < self.n and self.peek().val not in (";", ","):
                                if self.peek().kind == "ident":
                                    self._check_expression_statement()
                                self.pos += 1
                    finally:
                        self.current_caller = old_caller

                    self.sink.add(
                        "defines",
                        self.fid,
                        self.intern.intern(name),
                        self.intern.intern(base.KIND_FUNCTION),
                        start_line,
                        end_line,
                    )
                    if is_export:
                        self.sink.add(
                            "entrypoint",
                            self.fid,
                            self.intern.intern(name),
                            self.intern.intern("export"),
                        )
                else:
                    self.pos = arrow_pos
                    # Normal variable initializer expression
                    while self.pos < self.n:
                        tok = self.peek()
                        if tok.val in (";", ","):
                            break
                        if tok.kind == "ident":
                            self._check_expression_statement()
                        self.pos += 1

            if not self.match("punct", ","):
                break

        self.match("punct", ";")
        return True

    def _check_expression_statement(self) -> None:
        """Inspect calls, member calls, dynamic requires, TSX elements, and eval."""
        tok = self.peek()
        if tok.kind != "ident" and not (tok.kind == "keyword" and tok.val in ("this", "super")):
            return

        caller_id = self.intern.intern(self.current_caller)

        # Standalone require("mod")
        if tok.val == "require" and self.peek(1).val == "(":
            arg_tok = self.peek(2)
            if arg_tok.kind == "string":
                target_dotted, root_pkg = base.resolve_module(
                    arg_tok.val, self.dotted, self.is_pkg, self.tsconfig_paths
                )
                if target_dotted:
                    d_id = self.intern.intern(target_dotted)
                    r_id = self.intern.intern(root_pkg)
                    self.sink.add("imports", self.fid, d_id, self.intern.intern(""), tok.line)
                    self.sink.add("importroot", self.fid, d_id, r_id, tok.line)
            else:
                self.sink.add(
                    "unresolved",
                    self.fid,
                    self.intern.intern("dynamic_require"),
                    tok.line,
                    self.intern.intern(base.REASON_DYNAMIC),
                )
            return

        if tok.val == "import" and self.peek(1).val == "(":
            arg_tok = self.peek(2)
            if arg_tok.kind == "string":
                target_dotted, root_pkg = base.resolve_module(
                    arg_tok.val, self.dotted, self.is_pkg, self.tsconfig_paths
                )
                if target_dotted:
                    d_id = self.intern.intern(target_dotted)
                    r_id = self.intern.intern(root_pkg)
                    self.sink.add("imports", self.fid, d_id, self.intern.intern(""), tok.line)
                    self.sink.add("importroot", self.fid, d_id, r_id, tok.line)
            else:
                self.sink.add(
                    "unresolved",
                    self.fid,
                    self.intern.intern("dynamic_import"),
                    tok.line,
                    self.intern.intern(base.REASON_DYNAMIC),
                )
            return

        # Eval
        if tok.val == "eval" and self.peek(1).val == "(":
            self.sink.add(
                "unresolved",
                self.fid,
                self.intern.intern("eval"),
                tok.line,
                self.intern.intern(base.REASON_DYNAMIC),
            )
            return

        # Check for member call chain: obj.method( or obj?.method( or obj!.method( or obj!.foo.bar(
        base_name = tok.val
        offset = 1
        if self.peek(offset).val == "!":
            offset += 1
        if self.peek(offset).val in (".", "?."):
            offset += 1
            method_tok = self.peek(offset)
            if method_tok.kind in ("ident", "keyword"):
                call_pos = offset + 1
                if self.peek(call_pos).val == "!":
                    call_pos += 1
                if self.peek(call_pos).val == "<":
                    angle_depth = 1
                    call_pos += 1
                    while self.pos + call_pos < self.n and angle_depth > 0:
                        cur_tok = self.peek(call_pos)
                        if cur_tok.val == "<":
                            angle_depth += 1
                        elif cur_tok.val == ">":
                            angle_depth -= 1
                        elif cur_tok.val in (";", "(", "{", "}"):
                            break
                        call_pos += 1
                if self.peek(call_pos).val == "(":
                    method_name = method_tok.val
                    if base_name == "this":
                        self.sink.add(
                            "selfcall",
                            self.fid,
                            caller_id,
                            self.intern.intern(method_name),
                            tok.line,
                        )
                    else:
                        self.sink.add(
                            "attrcall",
                            self.fid,
                            caller_id,
                            self.intern.intern(base_name),
                            self.intern.intern(method_name),
                            tok.line,
                        )

                    base_l = base_name.lower()
                    attr_l = method_name.lower()

                    # Server HTTP routes: app.get("/api/users", handler), router.post(...)
                    if (base_l in ("app", "router", "server", "api", "apirouter", "bp", "route") or attr_l in ("get", "post", "put", "delete", "patch", "head", "options")) and attr_l in ("get", "post", "put", "delete", "patch", "head", "options"):
                        if base_l in ("app", "router", "server", "api", "apirouter", "bp", "route"):
                            first_arg = self.peek(call_pos + 1)
                            if first_arg.kind == "string":
                                norm_path = base.normalize_route(first_arg.val[1:-1])
                                handler_name = "<anonymous>"
                                scan_p = call_pos + 2
                                while self.pos + scan_p < self.n and self.peek(scan_p).val != ")":
                                    if self.peek(scan_p).val == ",":
                                        nxt = self.peek(scan_p + 1)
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
                                    tok.line,
                                )
                            elif first_arg.val != ")":
                                self.sink.add(
                                    "unresolved",
                                    self.fid,
                                    self.intern.intern("dynamic_http_endpoint"),
                                    tok.line,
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
                        scan_p = call_pos + 1
                        if self.peek(scan_p).val == "{":
                            scan_p += 1
                            url_str = None
                            method = "GET"
                            while self.pos + scan_p < self.n and self.peek(scan_p).val != "}":
                                if self.peek(scan_p).val == "url" and self.peek(scan_p + 1).val == ":":
                                    u_tok = self.peek(scan_p + 2)
                                    if u_tok.kind == "string":
                                        url_str = u_tok.val[1:-1]
                                elif self.peek(scan_p).val == "method" and self.peek(scan_p + 1).val == ":":
                                    m_tok = self.peek(scan_p + 2)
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
                                    tok.line,
                                )
                    elif is_http_client and attr_l in ("get", "post", "put", "delete", "patch", "head", "options"):
                        first_arg = self.peek(call_pos + 1)
                        if first_arg.kind == "string" and (first_arg.val[1:-1].startswith("/") or base_l in ("axios", "http", "apiclient", "httpclient")):
                            norm_path = base.normalize_route(first_arg.val[1:-1])
                            self.sink.add(
                                "httpcall",
                                self.fid,
                                self.intern.intern(attr_l.upper()),
                                self.intern.intern(norm_path),
                                caller_id,
                                tok.line,
                            )
                        elif first_arg.val != ")" and (base_l in self.http_clients or base_l in ("axios", "http", "apiclient", "httpclient")):
                            self.sink.add(
                                "unresolved",
                                self.fid,
                                self.intern.intern("dynamic_http_call"),
                                tok.line,
                                self.intern.intern(base.REASON_DYNAMIC),
                            )
            return

        # Direct function call: `foo(...)` or `foo<T>(...)`
        call_pos = 1
        if self.peek(call_pos).val == "<":
            angle_depth = 1
            call_pos += 1
            while self.pos + call_pos < self.n and angle_depth > 0:
                cur_tok = self.peek(call_pos)
                if cur_tok.val == "<":
                    angle_depth += 1
                elif cur_tok.val == ">":
                    angle_depth -= 1
                elif cur_tok.val in (";", "(", "{", "}"):
                    break
                call_pos += 1

        if self.peek(call_pos).val == "(":
            target_name = tok.val
            if target_name not in KEYWORDS and target_name not in (
                "if",
                "for",
                "while",
                "switch",
                "catch",
                "type",
                "interface",
                "class",
                "enum",
                "function",
            ):
                prev = self.tokens[self.pos - 1] if self.pos > 0 else None
                if prev is None or prev.val not in (
                    ".",
                    "?.",
                    "function",
                    "class",
                    "interface",
                    "type",
                    "enum",
                ):
                    self.sink.add(
                        "callsite",
                        self.fid,
                        caller_id,
                        self.intern.intern(target_name),
                        tok.line,
                    )

                # HTTP client requests: fetch("/api/users") or fetch<T>("/api/users") or axios("/api/users")
                if target_name in ("fetch", "axios"):
                    first_arg = self.peek(call_pos + 1)
                    if first_arg.kind == "string":
                        norm_path = base.normalize_route(first_arg.val[1:-1])
                        method = "GET"
                        # Check second argument options { method: "POST" }
                        scan_p = call_pos + 2
                        while self.pos + scan_p < self.n and self.peek(scan_p).val != ")":
                            if self.peek(scan_p).val == "method" and self.peek(scan_p + 1).val == ":":
                                m_tok = self.peek(scan_p + 2)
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
                            tok.line,
                        )
                    elif first_arg.val == "{" and target_name == "axios":
                        # axios({ url: "/api/users", method: "post" })
                        scan_p = call_pos + 2
                        url_str = None
                        method = "GET"
                        while self.pos + scan_p < self.n and self.peek(scan_p).val != "}":
                            if self.peek(scan_p).val == "url" and self.peek(scan_p + 1).val == ":":
                                u_tok = self.peek(scan_p + 2)
                                if u_tok.kind == "string":
                                    url_str = u_tok.val[1:-1]
                            elif self.peek(scan_p).val == "method" and self.peek(scan_p + 1).val == ":":
                                m_tok = self.peek(scan_p + 2)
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
                                tok.line,
                            )
                        else:
                            self.sink.add(
                                "unresolved",
                                self.fid,
                                self.intern.intern("dynamic_http_call"),
                                tok.line,
                                self.intern.intern(base.REASON_DYNAMIC),
                            )
                    elif first_arg.val != ")":
                        # Dynamic URL expression
                        self.sink.add(
                            "unresolved",
                            self.fid,
                            self.intern.intern("dynamic_http_call"),
                            tok.line,
                            self.intern.intern(base.REASON_DYNAMIC),
                        )


class TypeScriptExtractor(base.LanguageExtractor):
    """Concrete syntax extractor for TypeScript and TSX."""

    language = "typescript"
    extractor_id = base.EXT_TYPESCRIPT
    version = base.VERSIONS[base.EXT_TYPESCRIPT]
    extensions = frozenset({".ts", ".tsx"})

    def extract(
        self,
        text: str,
        relpath: str,
        intern: Any,
        loc: int,
        dotted: str | None = None,
        is_pkg: bool | None = None,
        tsconfig_paths: dict[str, list[str]] | None = None,
    ) -> dict[str, list[tuple[int, ...]]]:
        if dotted is None or is_pkg is None:
            dotted, is_pkg = base.module_dotted(relpath)
        sink = FactSink()
        fid = intern.intern(relpath)

        try:
            tokens = tokenize(text, is_tsx=relpath.endswith(".tsx"))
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

        v = TSVisitor(
            sink, intern, fid, relpath, dotted, is_pkg, tokens, tsconfig_paths=tsconfig_paths
        )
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
            if "complexity" not in sink.facts:
                sink.add("complexity", fid, 1, loc)

        return sink.facts


# Auto-register TypeScriptExtractor
base.DEFAULT_REGISTRY.register(TypeScriptExtractor())
