"""Parser for the Titan rule language. Spec section 10.

This is a deliberately small language. It has no modules, no types beyond
"integer or float", no user functions, and no way to express a side effect. It
is smaller than Souffle and much smaller than Datomic's rules, and that is the
point: every construct here must be something I can reason about the fixpoint
of. If I cannot say when a rule terminates, it does not go in the language.

Syntax:
    % comment to end of line
    .const MAX_DEPTH = 6
    .decl depends(a, b)
    .stat cx = complexity[1]
    depends(A, B) :- imports(A, D, _, _), module(B, D).
    dead(F, N)    :- defines(F, N, K, _, _), K != "const", !reachable(F, N).
    churn(F, X)   :- file(F, _, _, _), X = count { changed(C, F, _, _) }.

Design decisions worth defending:

1. EVERY double-quoted string is an interned symbol id, everywhere, including
   inside builtin calls. One uniform rule. The alternative -- strings are ids
   in atoms but plain text in expressions -- is a footgun that produces an
   always-false comparison and no error.

2. Arithmetic is compiled by Python's own parser, then validated against a
   node allowlist and compiled to a code object. I did not hand-write an
   expression parser. Reasons: correct operator precedence for free, and the
   allowlist is auditable in ten lines. `rules/core.dl` is repository code,
   not user input -- but the allowlist means even a hostile rule file cannot
   reach an import, an attribute, a subscript, or a comprehension.

3. A clause ends at a period at end-of-line. Not a period anywhere, because
   `0.30` contains one. This is the one place the grammar is line-sensitive
   and it is documented in DECISIONS.md D-008 as a known limitation rather
   than fixed with a real tokenizer I do not yet need.
"""

from __future__ import annotations

import ast as pyast
import re
from dataclasses import dataclass, field
from typing import Any

from .builtins import FUNCTION_NAMES

AGG_KINDS = ("count", "sum", "min", "max")
CMP_OPS = ("!=", "<=", ">=", "==", "<", ">")
VAR_RE = re.compile(r"^[A-Z][A-Za-z0-9_]*$")
IDENT_RE = re.compile(r"^[a-z_][A-Za-z0-9_]*$")
NUM_RE = re.compile(r"^-?\d+(\.\d+)?$")


class RuleSyntaxError(Exception):
    pass


@dataclass(frozen=True)
class Var:
    name: str


@dataclass(frozen=True)
class Anon:
    slot: int = 0


@dataclass(frozen=True)
class Const:
    value: Any
    # True when this came from a "quoted string" and the value is a symbol id.
    # Without this flag nothing downstream can tell the id 1 from the number 1.
    symbol: bool = False


@dataclass
class Expr:
    src: str
    code: Any
    vars: tuple[str, ...]


@dataclass
class Atom:
    pred: str
    args: list


@dataclass
class Neg:
    atom: Atom


@dataclass
class Assign:
    var: str
    expr: Expr


@dataclass
class Cmp:
    expr: Expr


@dataclass
class Agg:
    var: str
    kind: str
    over: str | None
    inner: list


@dataclass
class Rule:
    head: Atom
    body: list
    lineno: int
    rid: int = 0
    src: str = ""


@dataclass
class Program:
    rules: list[Rule] = field(default_factory=list)
    decls: dict[str, int] = field(default_factory=dict)
    stats: dict[str, tuple[str, int]] = field(default_factory=dict)
    consts: dict[str, float] = field(default_factory=dict)


# -- expression compilation ------------------------------------------------

_ALLOWED_NODES = (
    pyast.Expression,
    pyast.BinOp,
    pyast.UnaryOp,
    pyast.Name,
    pyast.Load,
    pyast.Constant,
    pyast.Call,
    pyast.Compare,
    pyast.IfExp,
    pyast.BoolOp,
    pyast.Add,
    pyast.Sub,
    pyast.Mult,
    pyast.Div,
    pyast.FloorDiv,
    pyast.Mod,
    pyast.Pow,
    pyast.USub,
    pyast.UAdd,
    pyast.Not,
    pyast.And,
    pyast.Or,
    pyast.Eq,
    pyast.NotEq,
    pyast.Lt,
    pyast.LtE,
    pyast.Gt,
    pyast.GtE,
)


class _InternStrings(pyast.NodeTransformer):
    def __init__(self, intern) -> None:
        self.intern = intern

    def visit_Constant(self, node: pyast.Constant):
        if isinstance(node.value, str):
            return pyast.copy_location(pyast.Constant(value=self.intern(node.value)), node)
        return node


def compile_expr(src: str, intern, consts: dict[str, float]) -> Expr:
    text = src.strip()
    try:
        tree = pyast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise RuleSyntaxError(f"bad expression {text!r}: {exc.msg}") from exc
    tree = _InternStrings(intern).visit(tree)
    variables: set[str] = set()
    for node in pyast.walk(tree):
        if not isinstance(node, _ALLOWED_NODES):
            raise RuleSyntaxError(
                f"{type(node).__name__} is not allowed in a rule expression: {text!r}"
            )
        if isinstance(node, pyast.Call):
            if not isinstance(node.func, pyast.Name) or node.func.id not in FUNCTION_NAMES:
                raise RuleSyntaxError(f"unknown builtin in {text!r}")
            if node.keywords:
                raise RuleSyntaxError("keyword arguments are not supported in rules")
        elif isinstance(node, pyast.Name):
            variables.add(node.id)
    variables -= FUNCTION_NAMES
    # .const substitution happens here so a constant can be used anywhere a
    # number can, without the evaluator needing to know about it.
    resolved = {v for v in variables if v not in consts}
    env_consts = {k: v for k, v in consts.items() if k in variables}
    if env_consts:
        class _Sub(pyast.NodeTransformer):
            def visit_Name(self, node: pyast.Name):
                if node.id in env_consts:
                    return pyast.copy_location(
                        pyast.Constant(value=env_consts[node.id]), node
                    )
                return node

        tree = _Sub().visit(tree)
    pyast.fix_missing_locations(tree)
    code = compile(tree, filename="<rules>", mode="eval")
    return Expr(src=text, code=code, vars=tuple(sorted(resolved)))


# -- splitting -------------------------------------------------------------


def _strip_comment(line: str) -> str:
    out = []
    in_str = False
    for ch in line:
        if ch == '"':
            in_str = not in_str
        if ch == "%" and not in_str:
            break
        out.append(ch)
    return "".join(out)


def _split_top(text: str, seps: tuple[str, ...]) -> list[str]:
    parts: list[str] = []
    depth = 0
    in_str = False
    cur = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == '"':
            in_str = not in_str
        elif not in_str:
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
            elif depth == 0:
                for sep in seps:
                    if text.startswith(sep, i):
                        parts.append("".join(cur))
                        cur = []
                        i += len(sep)
                        break
                else:
                    cur.append(ch)
                    i += 1
                continue
        cur.append(ch)
        i += 1
    parts.append("".join(cur))
    return parts


def _find_top(text: str, needles: tuple[str, ...]) -> tuple[int, str] | None:
    depth = 0
    in_str = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == '"':
            in_str = not in_str
        elif not in_str:
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
            elif depth == 0:
                for n in needles:
                    if text.startswith(n, i):
                        return i, n
        i += 1
    return None


def _balanced(text: str) -> bool:
    depth = 0
    in_str = False
    for ch in text:
        if ch == '"':
            in_str = not in_str
        elif not in_str:
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
    return depth == 0 and not in_str


def clauses(text: str):
    """Yield (clause_text, lineno). A clause ends at '.' at end of line."""
    buf: list[str] = []
    start = 0
    for n, raw in enumerate(text.splitlines(), start=1):
        line = _strip_comment(raw).rstrip()
        if not line.strip():
            continue
        if not buf:
            start = n
            # Directives are LINE-oriented and take no terminating period.
            # Learned by writing rules/core.dl and watching `.const MAX_DEPTH = 6`
            # swallow the next 22 declarations, because the splitter kept
            # buffering until it found a "." at end of line. Two ways to fix it:
            # demand a period on directives, or make directives line-scoped.
            # I picked line-scoped -- a period on a directive is a footgun that
            # would produce this exact confusing error for every future reader.
            if line.strip().startswith("."):
                yield line.strip(), start
                continue
        buf.append(line.strip())
        joined = " ".join(buf)
        if joined.endswith(".") and _balanced(joined[:-1]):
            yield joined[:-1].strip(), start
            buf = []
    if buf:
        raise RuleSyntaxError(f"unterminated clause starting at line {start}")


# -- term and atom parsing -------------------------------------------------


def parse_term(text: str, intern, consts: dict[str, float], allow_expr: bool):
    t = text.strip()
    if not t:
        raise RuleSyntaxError("empty term")
    if t == "_":
        return Anon()
    if VAR_RE.match(t):
        return Var(t)
    if t.startswith('"') and t.endswith('"') and len(t) >= 2:
        return Const(intern(t[1:-1]), symbol=True)
    if NUM_RE.match(t):
        return Const(float(t) if "." in t else int(t))
    if t in consts:
        return Const(consts[t])
    if allow_expr:
        return compile_expr(t, intern, consts)
    raise RuleSyntaxError(
        f"{t!r} is not a valid term in a body atom; "
        "body atom arguments must be variables, _, numbers or quoted symbols"
    )


def parse_atom(text: str, intern, consts, allow_expr: bool = False) -> Atom:
    t = text.strip()
    if not t.endswith(")") or "(" not in t:
        raise RuleSyntaxError(f"expected an atom, got {t!r}")
    pred, _, rest = t.partition("(")
    pred = pred.strip()
    if not IDENT_RE.match(pred):
        raise RuleSyntaxError(f"bad predicate name {pred!r}")
    inner = rest[:-1]
    args = [] if not inner.strip() else [
        parse_term(a, intern, consts, allow_expr) for a in _split_top(inner, (",",))
    ]
    return Atom(pred, args)


def parse_body_item(text: str, intern, consts):
    t = text.strip()
    if t.startswith("!"):
        return Neg(parse_atom(t[1:], intern, consts))
    # aggregate: VAR = kind [OVER] { inner }
    m = re.match(r"^([A-Z][A-Za-z0-9_]*)\s*=\s*(count|sum|min|max)\b(.*)$", t, re.S)
    if m and "{" in m.group(3):
        var, kind, rest = m.group(1), m.group(2), m.group(3).strip()
        over = None
        if not rest.startswith("{"):
            over, _, rest = rest.partition("{")
            over = over.strip()
            rest = "{" + rest
        if not (rest.startswith("{") and rest.endswith("}")):
            raise RuleSyntaxError(f"malformed aggregate: {t!r}")
        if kind in ("sum", "min", "max") and not over:
            raise RuleSyntaxError(f"{kind} needs a variable to aggregate: {t!r}")
        inner = [
            parse_body_item(p, intern, consts)
            for p in _split_top(rest[1:-1], (",",))
            if p.strip()
        ]
        return Agg(var=var, kind=kind, over=over, inner=inner)
    found = _find_top(t, CMP_OPS)
    if found is not None:
        return Cmp(compile_expr(t, intern, consts))
    eq = _find_top(t, ("=",))
    if eq is not None:
        lhs = t[: eq[0]].strip()
        rhs = t[eq[0] + 1 :].strip()
        if VAR_RE.match(lhs):
            return Assign(lhs, compile_expr(rhs, intern, consts))
        raise RuleSyntaxError(f"left side of = must be a variable: {t!r}")
    return parse_atom(t, intern, consts)


def parse(text: str, intern) -> Program:
    prog = Program()
    # pred -> {column indices holding plain numbers rather than symbol ids}
    prog.numeric: dict[str, set[int]] = {}
    rid = 0
    for clause, lineno in clauses(text):
        if clause.startswith(".const"):
            name, _, val = clause[len(".const") :].partition("=")
            val = val.strip()
            if not val:
                raise RuleSyntaxError(f"line {lineno}: .const needs a value")
            prog.consts[name.strip()] = float(val) if "." in val else int(val)
            continue
        if clause.startswith(".decl"):
            atom_text = clause[len(".decl") :].strip()
            head, _, rest = atom_text.partition("(")
            inner = rest.rsplit(")", 1)[0]
            names = [] if not inner.strip() else [
                a.strip() for a in _split_top(inner, (",",))
            ]
            arity = len(names)
            pred = head.strip()
            prog.decls[pred] = arity
            # `loc#` means "this column is a number, not an interned symbol".
            marked = {k for k, nm in enumerate(names) if nm.endswith("#")}
            if marked:
                prog.numeric[pred] = marked
            continue
        if clause.startswith(".stat"):
            spec = clause[len(".stat") :].strip()
            tag, _, src = spec.partition("=")
            pred, _, col = src.strip().rstrip("]").partition("[")
            prog.stats[tag.strip()] = (pred.strip(), int(col))
            continue
        split = _find_top(clause, (":-",))
        if split is None:
            head = parse_atom(clause, intern, prog.consts, allow_expr=True)
            prog.rules.append(Rule(head=head, body=[], lineno=lineno, rid=rid, src=clause))
            rid += 1
            continue
        head = parse_atom(clause[: split[0]], intern, prog.consts, allow_expr=True)
        body = [
            parse_body_item(p, intern, prog.consts)
            for p in _split_top(clause[split[0] + 2 :], (",",))
            if p.strip()
        ]
        prog.rules.append(Rule(head=head, body=body, lineno=lineno, rid=rid, src=clause))
        rid += 1
    return prog
