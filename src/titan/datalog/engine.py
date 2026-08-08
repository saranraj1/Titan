"""Stratified semi-naive Datalog evaluator. Spec section 10, ADR-003.

Why an engine at all instead of writing these analyses in Python: because I
want to add a question without adding a subsystem. Dead code, cycles, layering
violations, hotspots and blast radius are five products in the original plan
and about forty lines of rules here. More importantly the engine gives three
things hand-written analysis passes do not:

  * TERMINATION. Datalog over a finite domain always terminates. A hand-written
    transitive closure over a cyclic import graph does not, unless you
    remember the visited set every time.
  * ORDER INDEPENDENCE. The fixpoint is the same regardless of the sequence
    facts arrive in. That is what makes incremental re-derivation safe.
  * PROVENANCE FOR FREE. Every tuple knows which rule and which body tuples
    produced it, so "why did you tell me this" is a data-structure walk
    rather than a debugging session.

STRATIFIED, not well-founded or stable-model semantics. Stratification is the
restriction that a predicate may not depend on its own negation. It is checked
at load time by looking for a negative edge inside a strongly connected
component, and it is a hard error, not a warning. The reason is `dead/2`:
dead(F,N) needs `not reachable(F,N)`, and if reachability were still growing
while dead was being computed, the answer would depend on iteration order and
be silently wrong. Refusing to load such a program is the only honest option.

SEMI-NAIVE, not naive. In each iteration a recursive rule is evaluated once per
recursive body position, with that position drawing only from the tuples
derived in the previous round. Naive evaluation re-derives every tuple in every
round, which on a 20k-file import graph is the difference between a second and
a minute.
"""

from __future__ import annotations

from typing import Any, Iterable, Iterator

from . import parser as P
from .builtins import BuiltinContext

MAX_ITER = 1000


class DatalogError(Exception):
    pass


class StratificationError(DatalogError):
    pass


class DatalogDivergence(DatalogError):
    pass


class Relation:
    __slots__ = ("name", "arity", "rows", "_idx")

    def __init__(self, name: str, arity: int) -> None:
        self.name = name
        self.arity = arity
        self.rows: set[tuple] = set()
        self._idx: dict[tuple, tuple[int, dict]] = {}

    def add(self, row: tuple) -> bool:
        if row in self.rows:
            return False
        self.rows.add(row)
        return True

    def extend(self, rows: Iterable[tuple]) -> None:
        self.rows.update(rows)

    def index(self, mask: tuple[int, ...]) -> dict:
        cached = self._idx.get(mask)
        if cached is not None and cached[0] == len(self.rows):
            return cached[1]
        table: dict[tuple, list[tuple]] = {}
        for row in self.rows:
            table.setdefault(tuple(row[p] for p in mask), []).append(row)
        self._idx[mask] = (len(self.rows), table)
        return table

    def __len__(self) -> int:
        return len(self.rows)


# -- stratification --------------------------------------------------------


def _body_preds(items: list, negative: bool = False):
    for item in items:
        if isinstance(item, P.Atom):
            yield item.pred, negative
        elif isinstance(item, P.Neg):
            yield item.atom.pred, True
        elif isinstance(item, P.Agg):
            # An aggregate reads a whole relation, so it needs that relation
            # complete. Same requirement as negation, same treatment.
            yield from _body_preds(item.inner, True)


def _tarjan(nodes: list[str], edges: dict[str, set[str]]) -> list[list[str]]:
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    out: list[list[str]] = []
    counter = 0

    for root in nodes:
        if root in index:
            continue
        work: list[tuple[str, Iterator[str]]] = [(root, iter(sorted(edges.get(root, ()))))]
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on_stack.add(root)
        while work:
            node, it = work[-1]
            advanced = False
            for nxt in it:
                if nxt not in index:
                    index[nxt] = low[nxt] = counter
                    counter += 1
                    stack.append(nxt)
                    on_stack.add(nxt)
                    work.append((nxt, iter(sorted(edges.get(nxt, ())))))
                    advanced = True
                    break
                if nxt in on_stack:
                    low[node] = min(low[node], index[nxt])
            if advanced:
                continue
            work.pop()
            if low[node] == index[node]:
                comp = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    comp.append(w)
                    if w == node:
                        break
                out.append(comp)
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
    return out


def stratify(rules: list[P.Rule]) -> list[list[P.Rule]]:
    heads = {r.head.pred for r in rules}
    edges: dict[str, set[str]] = {h: set() for h in heads}
    neg_edges: set[tuple[str, str]] = set()
    for rule in rules:
        for pred, negative in _body_preds(rule.body):
            if pred in heads:
                edges[rule.head.pred].add(pred)
                if negative:
                    neg_edges.add((rule.head.pred, pred))
    comps = _tarjan(sorted(heads), edges)
    comp_of: dict[str, int] = {}
    for i, comp in enumerate(comps):
        for pred in comp:
            comp_of[pred] = i
    for u, v in sorted(neg_edges):
        if comp_of[u] == comp_of[v]:
            raise StratificationError(
                f"{u} depends on the negation or aggregation of {v}, but they are "
                f"mutually recursive. This program has no unique model; split the "
                f"recursion so the negated predicate is fully derived first."
            )
    strata: list[list[P.Rule]] = [[] for _ in comps]
    for rule in rules:
        strata[comp_of[rule.head.pred]].append(rule)
    return [s for s in strata if s]


# -- evaluation ------------------------------------------------------------


def numeric_columns(program) -> dict[str, set[int]]:
    """Which columns of which predicates hold plain numbers.

    Base predicates are declared (`loc#`). Derived predicates are inferred and
    iterated to a fixpoint, because a numeric column can propagate through
    several rules -- churn/2 feeds hotspot/2 feeds risk/3. Four passes is
    plenty for the current rule set; the loop exits early when nothing changes,
    so making it larger costs nothing and guessing too small would silently
    mis-render a column.
    """
    num: dict[str, set[int]] = {
        p: set(cols) for p, cols in getattr(program, "numeric", {}).items()
    }
    for _ in range(8):
        changed = False
        for rule in program.rules:
            numvars: set[str] = set()
            for item in rule.body:
                if isinstance(item, (P.Assign, P.Agg)):
                    numvars.add(item.var)
                elif isinstance(item, P.Atom):
                    cols = num.get(item.pred, ())
                    for k, a in enumerate(item.args):
                        if k in cols and isinstance(a, P.Var):
                            numvars.add(a.name)
            cur = num.setdefault(rule.head.pred, set())
            for k, a in enumerate(rule.head.args):
                if k in cur:
                    continue
                if isinstance(a, P.Expr):
                    hit = True
                elif isinstance(a, P.Const):
                    hit = not getattr(a, "symbol", False)
                elif isinstance(a, P.Var):
                    hit = a.name in numvars
                else:
                    hit = False
                if hit:
                    cur.add(k)
                    changed = True
        if not changed:
            break
    return num


class Engine:
    def __init__(self, program: P.Program, interner, provenance: bool = False) -> None:
        self.program = program
        self.i = interner
        self.rels: dict[str, Relation] = {}
        self.strata = stratify(program.rules)
        self.numeric_cols = numeric_columns(program)
        self.want_prov = provenance
        self.prov: dict[tuple[str, tuple], tuple[int, list]] = {}
        self.ctx = BuiltinContext(self.rels, interner)
        for tag, (pred, col) in program.stats.items():
            self.ctx.declare_stat(tag, pred, col)
        self.ns = self.ctx.as_namespace()
        self.iterations = 0

    # -- relation access ---------------------------------------------

    def rel(self, name: str, arity: int | None = None) -> Relation:
        got = self.rels.get(name)
        if got is None:
            got = Relation(name, arity if arity is not None else 0)
            self.rels[name] = got
        return got

    def load_facts(self, facts: dict[str, list[tuple]]) -> None:
        for pred, rows in facts.items():
            if not rows:
                continue
            rel = self.rel(pred, len(rows[0]))
            rel.extend(tuple(r) for r in rows)
        commit = self.rels.get("commit")
        if commit is not None and commit.rows:
            self.ctx.now_ts = max(r[2] for r in commit.rows)

    # -- expression eval ---------------------------------------------

    def _eval(self, expr: P.Expr, bindings: dict):
        env = dict(self.ns)
        env.update(bindings)
        try:
            return eval(expr.code, {"__builtins__": {}}, env)  # noqa: S307
        except ZeroDivisionError:
            return 0.0
        except NameError as exc:
            raise DatalogError(f"unbound variable in {expr.src!r}: {exc}") from exc

    # -- body iteration ----------------------------------------------

    def _atom_rows(self, atom: P.Atom, bindings: dict, source: set[tuple] | None):
        rel = self.rels.get(atom.pred)
        if rel is None:
            return ()
        mask: list[int] = []
        key: list[Any] = []
        for pos, arg in enumerate(atom.args):
            if isinstance(arg, P.Const):
                mask.append(pos)
                key.append(arg.value)
            elif isinstance(arg, P.Var) and arg.name in bindings:
                mask.append(pos)
                key.append(bindings[arg.name])
        if source is not None:
            # delta pass: the delta set is small, scan it
            tk = tuple(key)
            tm = tuple(mask)
            if not tm:
                return source
            return [r for r in source if tuple(r[p] for p in tm) == tk]
        if not mask:
            return rel.rows
        return rel.index(tuple(mask)).get(tuple(key), ())

    def _iter_body(
        self,
        items: list,
        k: int,
        bindings: dict,
        delta: tuple[str, set[tuple]] | None,
        used: list,
    ):
        if k == len(items):
            yield bindings, used
            return
        item = items[k]
        if isinstance(item, P.Atom):
            source = delta[1] if delta is not None and delta[0] == item.pred else None
            if delta is not None and delta[0] == item.pred and not source:
                return
            for row in list(self._atom_rows(item, bindings, source)):
                nb = bindings
                ok = True
                added: list[str] = []
                for pos, arg in enumerate(item.args):
                    if isinstance(arg, P.Var):
                        cur = nb.get(arg.name, _MISSING)
                        if cur is _MISSING:
                            if nb is bindings:
                                nb = dict(bindings)
                            nb[arg.name] = row[pos]
                            added.append(arg.name)
                        elif cur != row[pos]:
                            ok = False
                            break
                    elif isinstance(arg, P.Const):
                        if row[pos] != arg.value:
                            ok = False
                            break
                if ok:
                    yield from self._iter_body(
                        items, k + 1, nb, delta, used + [(item.pred, row)]
                    )
        elif isinstance(item, P.Neg):
            rows = self._atom_rows(item.atom, bindings, None)
            hit = False
            for row in rows:
                if self._unifies(item.atom, row, bindings):
                    hit = True
                    break
            if not hit:
                yield from self._iter_body(items, k + 1, bindings, delta, used)
        elif isinstance(item, P.Cmp):
            if self._eval(item.expr, bindings):
                yield from self._iter_body(items, k + 1, bindings, delta, used)
        elif isinstance(item, P.Assign):
            value = self._eval(item.expr, bindings)
            cur = bindings.get(item.var, _MISSING)
            if cur is _MISSING:
                nb = dict(bindings)
                nb[item.var] = value
                yield from self._iter_body(items, k + 1, nb, delta, used)
            elif cur == value:
                yield from self._iter_body(items, k + 1, bindings, delta, used)
        elif isinstance(item, P.Agg):
            value = self._aggregate(item, bindings)
            if value is None:
                return
            nb = dict(bindings)
            nb[item.var] = value
            yield from self._iter_body(items, k + 1, nb, delta, used)
        else:  # pragma: no cover
            raise DatalogError(f"unknown body item {item!r}")

    @staticmethod
    def _unifies(atom: P.Atom, row: tuple, bindings: dict) -> bool:
        for pos, arg in enumerate(atom.args):
            if isinstance(arg, P.Var):
                cur = bindings.get(arg.name, _MISSING)
                if cur is not _MISSING and cur != row[pos]:
                    return False
            elif isinstance(arg, P.Const) and row[pos] != arg.value:
                return False
        return True

    def _agg_vars(self, items: list, bound: set[str]) -> list[str]:
        seen: list[str] = []
        for item in items:
            atoms = (
                [item]
                if isinstance(item, P.Atom)
                else [item.atom]
                if isinstance(item, P.Neg)
                else []
            )
            for atom in atoms:
                for arg in atom.args:
                    if isinstance(arg, P.Var) and arg.name not in bound and arg.name not in seen:
                        seen.append(arg.name)
        return seen

    def _aggregate(self, agg: P.Agg, bindings: dict):
        """Aggregate over DISTINCT inner binding tuples.

        Distinctness is not an optimisation, it is the semantics. `count` over
        raw solutions counts join multiplicity: authors(F,N) written naively
        reports 40 authors for a file with 40 commits by one person. Collapsing
        to a set of the inner variable tuples is what makes it a count of
        distinct things.
        """
        inner_vars = self._agg_vars(agg.inner, set(bindings))
        if agg.over and agg.over not in inner_vars and agg.over not in bindings:
            inner_vars.append(agg.over)
        seen: set[tuple] = set()
        for nb, _used in self._iter_body(agg.inner, 0, dict(bindings), None, []):
            seen.add(tuple(nb.get(v) for v in inner_vars))
        if agg.kind == "count":
            return len(seen)
        if not seen:
            return None  # min/max/sum of nothing is not zero, it is undefined
        col = inner_vars.index(agg.over) if agg.over in inner_vars else None
        vals = [
            float(t[col]) if col is not None else float(bindings[agg.over]) for t in seen
        ]
        if agg.kind == "sum":
            return sum(vals)
        if agg.kind == "min":
            return min(vals)
        return max(vals)

    # -- head instantiation ------------------------------------------

    def _head_row(self, head: P.Atom, bindings: dict) -> tuple:
        out = []
        for arg in head.args:
            if isinstance(arg, P.Var):
                if arg.name not in bindings:
                    raise DatalogError(
                        f"variable {arg.name} appears in the head of a rule but is "
                        f"never bound in its body"
                    )
                out.append(bindings[arg.name])
            elif isinstance(arg, P.Const):
                out.append(arg.value)
            elif isinstance(arg, P.Expr):
                out.append(self._eval(arg, bindings))
            else:
                raise DatalogError("_ is not allowed in a rule head")
        return tuple(out)

    def _apply(self, rule: P.Rule, delta, out: dict[str, set[tuple]]) -> None:
        rel = self.rel(rule.head.pred, len(rule.head.args))
        for bindings, used in self._iter_body(rule.body, 0, {}, delta, []):
            row = self._head_row(rule.head, bindings)
            if row in rel.rows:
                continue
            out.setdefault(rule.head.pred, set()).add(row)
            if self.want_prov:
                self.prov.setdefault((rule.head.pred, row), (rule.rid, used))

    # -- driver ------------------------------------------------------

    def run(self) -> dict[str, Relation]:
        for rules in self.strata:
            self._run_stratum(rules)
            # Statistics tables are per-stratum: churn is only complete once
            # its stratum finishes, and pct() must see the finished version.
            self.ctx.invalidate()
        return self.rels

    def _run_stratum(self, rules: list[P.Rule]) -> None:
        stratum_preds = {r.head.pred for r in rules}
        for r in rules:
            self.rel(r.head.pred, len(r.head.args))
        pending: dict[str, set[tuple]] = {}
        for rule in rules:
            self._apply(rule, None, pending)
        delta = self._absorb(pending)
        recursive = [
            (rule, [
                k
                for k, item in enumerate(rule.body)
                if isinstance(item, P.Atom) and item.pred in stratum_preds
            ])
            for rule in rules
        ]
        recursive = [(r, pos) for r, pos in recursive if pos]
        rounds = 0
        while delta and recursive:
            rounds += 1
            self.iterations += 1
            if rounds > MAX_ITER:
                raise DatalogDivergence(
                    f"stratum {sorted(stratum_preds)} did not reach a fixpoint in "
                    f"{MAX_ITER} rounds; a rule is generating new values rather "
                    f"than new tuples (check arithmetic in a recursive head)"
                )
            pending = {}
            for rule, positions in recursive:
                for k in positions:
                    pred = rule.body[k].pred
                    d = delta.get(pred)
                    if not d:
                        continue
                    self._apply(rule, (pred, d), pending)
            delta = self._absorb(pending)

    def _absorb(self, pending: dict[str, set[tuple]]) -> dict[str, set[tuple]]:
        delta: dict[str, set[tuple]] = {}
        for pred, rows in pending.items():
            rel = self.rel(pred)
            fresh = {r for r in rows if r not in rel.rows}
            if fresh:
                rel.rows.update(fresh)
                delta[pred] = fresh
        return delta


class _Missing:
    __slots__ = ()


_MISSING = _Missing()


def load_program(text: str, interner) -> P.Program:
    prog = P.parse(text, interner.intern)
    # Arity agreement is checked here rather than at query time. A rule that
    # writes depends/2 while another writes depends/3 produces a relation
    # that silently never joins.
    seen: dict[str, int] = {}
    for rule in prog.rules:
        arity = len(rule.head.args)
        if rule.head.pred in seen and seen[rule.head.pred] != arity:
            raise DatalogError(
                f"{rule.head.pred} is written with arity {seen[rule.head.pred]} and "
                f"{arity} (line {rule.lineno})"
            )
        seen[rule.head.pred] = arity
        declared = prog.decls.get(rule.head.pred)
        if declared is not None and declared != arity:
            raise DatalogError(
                f".decl says {rule.head.pred}/{declared} but line {rule.lineno} "
                f"writes arity {arity}"
            )
    return prog
