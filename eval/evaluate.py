"""Temporal hold-out evaluation of the change-impact ranking. Spec S-2.

THE QUESTION: if I change file F, does Titan's ranked list contain the files
that were actually changed alongside F in a commit it has never seen?

HOW LEAKAGE IS PREVENTED: not by filtering. Filtering requires me to trust my
own filter, and a leak would inflate every number in the same direction, which
is undetectable by inspection. Instead the repo is CLONED and hard-reset to the
split commit, then indexed. The future does not exist on disk. There is nothing
to leak. A filter bug produces optimistic garbage; a hard reset produces either
correct numbers or a crash.

The assertion at the end checks it anyway -- no commit timestamp in the index
may exceed the split timestamp -- because the cost of the check is nothing and
the cost of a silent leak is every number in this file.

WHY THERE ARE FIVE BASELINES: "recall@10 = 0.6" on its own is unreadable. The
only interesting question is whether the model beats things that require no
model at all:

  random      seeded shuffle. The floor. If Titan cannot beat this, stop.
  frequency   rank by commit count. The embarrassing baseline -- in most repos
              "the files that change most" is a genuinely strong predictor, and
              plenty of published tools never check whether they beat it.
  recency     rank by most recently touched. The other embarrassing one.
  static      Titan's static channel alone: imports, calls, dependents.
  historical  Titan's co-change channel alone.

If `static` alone matched combined Titan, the git machinery is dead weight and
half this codebase should be deleted. If `frequency` matched combined Titan,
the whole project is a 20-line script. Those are the two results that would
kill the design, so they are the two I most want to see.

METRICS: precision@k, recall@k, MRR, for k in 5/10/20, averaged over queries.
Recall matters more than precision here -- missing a file that breaks is worse
than listing one that does not, because the cost of a false positive is ten
seconds of reading and the cost of a false negative is a production incident.

Usage:
    python3 eval/evaluate.py /path/to/repo [--json eval/baseline.json]
"""

from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from titan.extract import gitextract  # noqa: E402
from titan.query.api import Titan  # noqa: E402

SEED = 20260808
KS = (5, 10, 20)
SPLIT_FRACTION = 0.80
MIN_FILES = 2
MAX_FILES = 20
CANDIDATE_LIMIT = 50


def read_history(repo: Path) -> list[tuple[str, str, int, list[tuple[str, int, int]]]]:
    """Reuse the shipped git parser rather than writing a second one.

    If parse_log has a bug, I want it to break the evaluation too. Two parsers
    means the evaluation can pass while the product is broken.
    """
    raw = gitextract._run_log(repo, 100000)
    hist = gitextract.parse_log(raw)
    hist.sort(key=lambda c: c[2])
    return hist


def truncate_at(repo: Path, sha: str, dest: Path) -> None:
    subprocess.run(
        ["git", "clone", "--quiet", "--no-hardlinks", str(repo), str(dest)],
        check=True, capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(dest), "reset", "--hard", "--quiet", sha],
        check=True, capture_output=True,
    )
    shutil.rmtree(dest / ".titan", ignore_errors=True)


def metrics(ranked: list[str], truth: set[str]) -> dict:
    out = {}
    for k in KS:
        top = ranked[:k]
        hits = len([f for f in top if f in truth])
        out[f"p@{k}"] = hits / k
        out[f"r@{k}"] = hits / len(truth) if truth else 0.0
    rr = 0.0
    for rank, f in enumerate(ranked, start=1):
        if f in truth:
            rr = 1.0 / rank
            break
    out["mrr"] = rr
    return out


def mean_of(rows: list[dict]) -> dict:
    if not rows:
        return {}
    keys = rows[0].keys()
    return {k: round(sum(r[k] for r in rows) / len(rows), 4) for k in keys}


def rel_ranking(titan: Titan, relation: str, seed_fid: int) -> list[str]:
    eng = titan.engine()
    rel = eng.rels.get(relation)
    if rel is None:
        return []
    rows = [r for r in rel.rows if r[0] == seed_fid]
    rows.sort(key=lambda r: -float(r[2]))
    name = titan.ledger.interner.resolve
    return [name(r[1]) for r in rows]


def dist_ranking(titan: Titan, seed_fid: int) -> list[str]:
    """A HONEST static-only baseline: dependency distance, nothing else.

    My first version ranked by `static_r`, which was wrong and flattering. That
    relation is only scored over `cand`, and `cand` is populated from BOTH
    channels -- so the "static-only" baseline was silently inheriting the
    historical channel's candidate set. It scored recall 1.0000 on planted pairs
    that have no static edge at all, which is impossible and is what gave the
    bug away. If a baseline beats what it should be unable to solve, the
    baseline is cheating.

    `dist/3` is pure reachability over the import and call graph. A file with no
    static path to the seed does not appear here at all, which is exactly the
    behaviour a static-only tool should have.

    DIRECTION MATTERS AND I GOT IT WRONG TWICE. The rule reads
    `static_r(F, G, S) :- cand(F, G), dist(G, F, D)` -- distance from the
    DEPENDENT G to the seed F, because G is the thing that reaches into F and
    therefore the thing that breaks. Querying dist(seed, ...) gave recall 0.0000
    on every metric, which reads as a finding rather than a bug: "static analysis
    is useless on this corpus." I would have published that.

    The only thing that caught it was a CONTRADICTION, not a plausibility check:
    combined Titan reported a static channel on 40% of its hits while this
    baseline scored zero. Both cannot be true.
    """
    eng = titan.engine()
    rel = eng.rels.get("dist")
    if rel is None:
        return []
    name = titan.ledger.interner.resolve
    rows = [r for r in rel.rows if r[1] == seed_fid]
    rows.sort(key=lambda r: (int(r[2]), name(r[0])))
    return [name(r[0]) for r in rows]


def evaluate(repo: Path, out_path: Path | None) -> int:
    rnd = random.Random(SEED)
    hist = read_history(repo)
    if len(hist) < 20:
        print(f"only {len(hist)} commits; a hold-out on this is meaningless")
        return 1

    split_idx = int(len(hist) * SPLIT_FRACTION)
    split_sha, _a, split_ts, _f = hist[split_idx]
    train, test = hist[: split_idx + 1], hist[split_idx + 1 :]

    print(f"repo             {repo}")
    print(f"commits          {len(hist)} total, {len(train)} train, {len(test)} held out")
    print(f"split at         {split_sha[:10]} ts={split_ts}")

    work = Path(tempfile.mkdtemp(prefix="titan-eval-"))
    try:
        target = work / "at-split"
        truncate_at(repo, split_sha, target)

        t = Titan(target)
        t0 = time.perf_counter()
        stats = t.index()
        index_s = time.perf_counter() - t0
        cov = t.coverage()
        print(f"indexed          {stats['files']} files, {stats['facts']} facts, {index_s:.2f}s")
        print(f"resolution       {cov['resolution_rate']}")

        # Leakage check. Belt and braces: the future is not on disk, but assert
        # it anyway, because every number below depends on this being true.
        eng = t.engine()
        crel = eng.rels.get("commit")
        if crel and crel.rows:
            newest = max(int(r[2]) for r in crel.rows)
            if newest > split_ts:
                print(f"ABORT: leakage, commit ts {newest} > split ts {split_ts}")
                return 1
            print(f"leakage check    ok, newest indexed commit ts {newest} <= {split_ts}")

        indexed = {e[0] for e in t.ledger.current_entries() if e[0] != "@git"}
        name = t.ledger.interner.resolve

        # Baseline rankings that need no model, computed from TRAIN only.
        freq: dict[str, int] = {}
        last: dict[str, int] = {}
        for _sha, _author, ts, files in train:
            for path, _add, _dele in files:
                if path in indexed:
                    freq[path] = freq.get(path, 0) + 1
                    last[path] = max(last.get(path, 0), ts)
        by_freq = [f for f, _ in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))]
        by_recency = [f for f, _ in sorted(last.items(), key=lambda kv: (-kv[1], kv[0]))]
        all_files = sorted(indexed)

        strategies = ("titan", "static", "historical", "frequency", "recency", "random")
        scores: dict[str, list[dict]] = {s: [] for s in strategies}
        queries = 0
        skipped = 0
        hist_only_hits = 0
        total_titan_hits = 0

        for _sha, _author, _ts, files in test:
            pyfiles = [
                (p, a + d) for p, a, d in files
                if p.endswith(".py") and p in indexed
            ]
            if not (MIN_FILES <= len(pyfiles) <= MAX_FILES):
                skipped += 1
                continue
            pyfiles.sort(key=lambda t2: (-t2[1], t2[0]))
            seed = pyfiles[0][0]
            truth = {p for p, _ in pyfiles[1:]}
            if not truth:
                skipped += 1
                continue
            queries += 1

            res = t.impact(seed, limit=CANDIDATE_LIMIT)
            ranked = [r["file"] for r in res["results"]]
            scores["titan"].append(metrics(ranked, truth))

            # How much of Titan's success comes from evidence static analysis
            # cannot see? This is the number that justifies the git half of the
            # codebase, so it gets counted separately.
            for r in res["results"][:20]:
                if r["file"] in truth:
                    total_titan_hits += 1
                    if r["channels"] == ["historical"]:
                        hist_only_hits += 1

            seed_fid = t._fid(seed)
            scores["static"].append(metrics(dist_ranking(t, seed_fid), truth))
            scores["historical"].append(
                metrics(rel_ranking(t, "coupled", seed_fid), truth)
            )
            scores["frequency"].append(
                metrics([f for f in by_freq if f != seed], truth)
            )
            scores["recency"].append(
                metrics([f for f in by_recency if f != seed], truth)
            )
            shuffled = [f for f in all_files if f != seed]
            rnd.shuffle(shuffled)
            scores["random"].append(metrics(shuffled, truth))

        if not queries:
            print("no usable held-out commits")
            return 1

        print(f"queries          {queries} scored, {skipped} skipped")
        print("")
        header = "strategy      " + "".join(f"  r@{k:<5}" for k in KS) + \
                 "".join(f"  p@{k:<5}" for k in KS) + "  mrr"
        print(header)
        print("-" * len(header))
        results = {}
        for s in strategies:
            m = mean_of(scores[s])
            results[s] = m
            line = s.ljust(14)
            for k in KS:
                line += f"  {m[f'r@{k}']:<7.4f}"
            for k in KS:
                line += f"  {m[f'p@{k}']:<7.4f}"
            line += f"  {m['mrr']:.4f}"
            print(line)

        print("")
        share = hist_only_hits / total_titan_hits if total_titan_hits else 0.0
        print(f"true hits in top 20            {total_titan_hits}")
        print(f"found on history alone         {hist_only_hits} ({share:.1%})")
        print("  ^ files with no import edge, no call edge, invisible to static analysis")

        gt = repo / "ground_truth.json"
        if gt.exists():
            planted = json.loads(gt.read_text(encoding="utf-8"))["planted_pairs"]
            found = 0
            partners_total = 0
            partners_found = 0
            for group in planted:
                members = [m for m in group if m in indexed]
                if len(members) < 2:
                    continue
                seed_m, partners = members[0], set(members[1:])
                got = [r["file"] for r in t.impact(seed_m, limit=10)["results"]]
                hit = partners & set(got)
                partners_total += len(partners)
                partners_found += len(hit)
                if hit == partners:
                    found += 1
            print("")
            print(f"planted partners found @10     {partners_found}/{partners_total}")
            print(f"planted groups fully recovered  {found}/{len(planted)}")
            print("  ^ these have ZERO static edges; recovering them is the thesis")

        payload = {
            "schema_version": 1,
            "repo": repo.name,
            "commits_total": len(hist),
            "commits_train": len(train),
            "commits_held_out": len(test),
            "split_sha": split_sha,
            "split_ts": split_ts,
            "queries": queries,
            "indexed_files": len(indexed),
            "resolution_rate": cov["resolution_rate"],
            "index_seconds": round(index_s, 3),
            "ks": list(KS),
            "results": results,
            "historical_only_hit_share": round(share, 4),
        }
        if out_path:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            print("")
            print(f"wrote {out_path}")
        t.close()
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        raise SystemExit(1)
    repo = Path(args[0]).resolve()
    out = None
    if "--json" in args:
        out = Path(args[args.index("--json") + 1]).resolve()
    raise SystemExit(evaluate(repo, out))
