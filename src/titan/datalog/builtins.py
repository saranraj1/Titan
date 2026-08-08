"""Engine-provided builtins. Spec section 10.6.

The rule language deliberately cannot express these. Datalog is good at
"which tuples are related"; it is terrible at "fit a number". Trying to write
Bayesian smoothing in Horn clauses produces something unreadable that nobody
can tune. So the split is: rules decide WHICH pairs are candidates, builtins
decide HOW MUCH each one scores.

Every builtin here is a pure function of its arguments plus the completed
lower strata. That is what keeps the fixpoint monotone -- a builtin that
consulted the relation it is currently deriving would make the result depend
on evaluation order, and Datalog's whole guarantee is that it does not.

smooth() is the one that matters. Raw co-change count over commit count is a
terrible probability estimate: a file touched twice, both times alongside
another file, scores 1.0. Add a pseudo-count of ALPHA observations drawn from
the global base rate and that same pair scores about 0.3 -- still notable, no
longer certain. ALPHA=5 means "I need five commits of evidence before I trust
your ratio more than the population average". It is the difference between a
tool that ranks new files at the top of every impact query and one that does
not.
"""

from __future__ import annotations

import bisect
import math

ALPHA = 5.0
HALF_LIFE_DAYS = 180.0
SECONDS_PER_DAY = 86400.0


class BuiltinContext:
    """Lazily computed statistics over already-completed relations.

    Lazy matters: pct("ch", N) is used in the hotspot stratum and reads the
    churn relation, which is only complete once that earlier stratum has
    finished. Building the table eagerly at load time would read an empty
    relation and quietly return 0 for everything.
    """

    def __init__(self, rels, interner, now_ts: int | None = None) -> None:
        self.rels = rels
        self.i = interner
        self.now_ts = now_ts or 0
        self._stats: dict[str, tuple[str, int]] = {}
        self._tables: dict[str, list[float]] = {}
        self._prior: float | None = None

    def declare_stat(self, tag: str, pred: str, col: int) -> None:
        self._stats[tag] = (pred, col)

    def invalidate(self) -> None:
        self._tables.clear()
        self._prior = None

    def _table(self, tag: str) -> list[float]:
        got = self._tables.get(tag)
        if got is not None:
            return got
        spec = self._stats.get(tag)
        if spec is None:
            raise KeyError(f"pct() referenced undeclared stat {tag!r}; add a .stat line")
        pred, col = spec
        rel = self.rels.get(pred)
        vals = sorted(float(r[col]) for r in rel.rows) if rel is not None else []
        self._tables[tag] = vals
        return vals

    def pct(self, tag_id: int, value) -> float:
        """Percentile rank in [0,1] of value within the declared distribution.

        Percentile, not the raw number, because complexity and churn have wildly
        different scales and no fixed upper bound. Any formula that adds a raw
        McCabe score to a raw commit count is dominated by whichever happens to
        be larger in this particular repository. Rank makes the weights mean
        something across repositories.
        """
        table = self._table(self.i.resolve(tag_id) if isinstance(tag_id, int) else tag_id)
        if not table:
            return 0.0
        return bisect.bisect_right(table, float(value)) / len(table)

    def prior(self) -> float:
        """Global co-change base rate: P(two random files change together)."""
        if self._prior is not None:
            return self._prior
        cochange = self.rels.get("cochange")
        files = self.rels.get("file")
        n = len(files.rows) if files is not None else 0
        if n < 2 or cochange is None or not cochange.rows:
            self._prior = 0.01
            return self._prior
        observed = sum(1 for _ in cochange.rows)
        self._prior = max(1e-6, min(0.5, observed / (n * (n - 1))))
        return self._prior

    def smooth(self, n, m, alpha: float = ALPHA) -> float:
        p0 = self.prior()
        return (float(n) + alpha * p0) / (float(m) + alpha)

    def decay(self, ts, half_life: float = HALF_LIFE_DAYS) -> float:
        """Recency weight. A co-change from 2019 is not evidence about today."""
        if not self.now_ts:
            return 1.0
        age_days = max(0.0, (self.now_ts - float(ts)) / SECONDS_PER_DAY)
        return 0.5 ** (age_days / half_life)

    def as_namespace(self) -> dict:
        return {
            "pct": self.pct,
            "prior": self.prior,
            "smooth": self.smooth,
            "decay": self.decay,
            "log2": lambda x: math.log2(max(1.0, float(x))),
            "sqrt": lambda x: math.sqrt(max(0.0, float(x))),
            "minf": lambda a, b: min(float(a), float(b)),
            "maxf": lambda a, b: max(float(a), float(b)),
            "absf": lambda a: abs(float(a)),
        }


FUNCTION_NAMES = frozenset(
    {"pct", "prior", "smooth", "decay", "log2", "sqrt", "minf", "maxf", "absf"}
)
