# Titan

**Change-impact analysis for Python repositories that can prove every answer it
gives.** Fully offline. Zero runtime dependencies. No API keys, no model, no
network syscall anywhere in the codebase.

Ask it what breaks if you touch a file. It answers with a ranked list and, on
request, the derivation chain that produced each row.

```
$ titan impact app/session.py
risk    file               channels
0.5198  app/__init__.py    historical,static
0.5198  app/api.py         historical,static
0.4865  tests/test_api.py  historical,static
0.4406  app/telemetry.py   historical
0.3198  app/errors.py      historical
```

Look at `app/telemetry.py`. It does not import `session.py`. It does not call
anything in it. There is no static edge between them at all. It surfaces because
those two files have been committed together twice, and that is a real coupling
that no AST can see.

That row is the whole reason this project exists.

## Why not just use an LLM

Because you cannot check its work. Titan derives facts and answers questions by
rule evaluation over those facts, so every answer decomposes:

```
$ titan impact app/session.py --why
+ risk(app/api.py, 0.5198)
  via: risk(F,G,R) :- cand(F,G), static_r(F,G,S), hist_r(F,G,H) ...
  + cand(app/session.py, app/api.py)
    via: cand(F,G) :- dependents(F,G).
    + dependents(app/session.py, app/api.py)
      via: dependents(F,G) :- depends(G,F).
      + depends(app/api.py, app/session.py)
        via: depends(F,G) :- imports_symbol(F,D,_,_,_), module(G,D).
        * imports_symbol(app/api.py, app.session, Session, Session, 1)
        * module(app/session.py, app.session)
```

`*` is a base fact extracted from your source. `+` is derived. Follow it to the
bottom and you land on a line number in a file. If Titan is wrong, you can see
exactly which fact or which rule is wrong.

## Measured

On this repository (31 files, 4727 LOC), on a laptop, no GPU:

| | |
|---|---|
| Cold index | 0.134 s |
| Warm re-index (nothing changed) | 0.0035 s |
| Derive all 35 strata | 0.060 s |
| Base facts | 3227 |
| Derived facts | 6020 |
| Store on disk | 47.2 KB (15.0 bytes per fact) |
| Peak RSS | 24.6 MB |
| Import resolution | 1.0 |
| Test suite | 64 tests, 0.26 s |
| SIGKILL durability | 30 half-written frames, 0 unrecoverable stores |

These are numbers this machine printed, not targets. `bench/harness.py` prints
them again on your repo.

## Install

There is nothing to install. Python 3.11+ and git.

```
export PYTHONPATH=/path/to/titan/src
cd /your/repo
python3 -m titan.cli index
```

## Commands

```
titan index                  walk, extract, cache, publish
titan impact PATH [--why]    what breaks if you change this
titan hotspots               complex files that change often
titan dead                   defined, never reached, not an entrypoint
titan cycles                 import cycles
titan layers                 architectural layering violations
titan coverage               how much of your code Titan actually understood
titan graph PATH             dependency edges
titan why PRED ARGS          proof tree for any single fact
titan doctor                 store integrity, corruption repair
```

Every command takes `--json` and emits a versioned envelope. Exit codes:
`0` ok, `1` usage, `2` no index, `3` corruption found and repaired,
`4` unrecoverable, `5` no results.

**Start with `titan coverage`.** If import resolution is low, every other answer
is built on sand and you should know that before you trust a ranking.

## How it works

```
repo -> walker -> extractors -> facts -> ledger
                                          |
                              rules/core.dl (Datalog)
                                          |
                          impact  dead  cycles  hotspots  layers
```

Four ideas, in order of how much they matter:

**1. Extractors emit syntax, never semantics.** An extractor sees one file and
may not look at another. Everything cross-file -- what an import points at, who
calls what, what is dead -- is a rule in `rules/core.dl`. This is what makes the
fact cache sound and provenance free.

**2. The analysis is a rule file.** ~200 lines of Datalog with a written reason
above every rule. Change the analysis by editing rules, not by refactoring a
class graph. If a rule has no facts to stand on it returns nothing, instead of a
plausible default.

**3. Static and historical evidence are separate channels.** Import and call
graphs find what the code says. Git co-change finds what the code does not say
but your commits do. They are combined for ranking and reported separately,
because they are different kinds of evidence and conflating them hides which one
is carrying an answer.

**4. The store is append-only.** Nothing ever writes into the middle of a file,
so corruption is bounded to the tail of the newest segment and recovery is
"truncate to the last good frame". Verified by deliberately writing 30 torn
frames and demanding identical output afterwards.

## What it does not do

Saying this up front because tools that hide their limits waste your time:

- **Python only.** The extractor uses the stdlib `ast` module.
- **No GUI**, no editor plugin yet. CLI and JSON.
- **No LLM.** See `DECISIONS.md` D-025.
- **No semantic search.** See D-026.
- **No `--at REVISION`.** The ledger makes it reachable; it is not built. A flag
  that silently answered about HEAD would be worse than no flag.
- **The risk weights are unvalidated.** They are a starting point, labelled as
  one in `config.py`. Until the temporal hold-out in `eval/` prints a recall
  number, treat the ranking as a heuristic and the channels as the real signal.
- **Dynamic dispatch is invisible.** `getattr(obj, name)()` shows up in
  `unresolved` with reason `dynamic`, which is why `coverage` exists.
- **No concurrency story.** One writer, no lockfile. Two simultaneous indexes
  are undefined behaviour.

## Tests

```
python3 -m unittest discover -s tests -t .        # 64 tests
python3 bench/harness.py measure .                # your numbers
python3 bench/harness.py fault . 30               # torn-frame sweep
```

The suite is written around one question: would a bug here be **silent**? A
crash announces itself; a dropped fact does not. So it concentrates on torn
writes, interner id stability, aggregate multiplicity, stratification, and the
import-layering rule -- places where wrong output looks exactly like right
output. Two of them have already caught real bugs (`DECISIONS.md` D-014, D-016).

## Read next

- `DECISIONS.md` -- every choice a reader could disagree with, and the ones I
  got wrong first. Read this before the code.
- `rules/core.dl` -- the entire analysis layer.

## License

MIT.

---

## Install

```bash
python3 -m pip install -e .          # zero runtime dependencies
python3 -m unittest discover -s tests -t .   # 78 tests, ~0.3s
cd /path/to/repo && titan index && titan coverage
```

Python 3.11+ and git. Nothing else. Full runbook, including the 4 GB VRAM notes
and the troubleshooting table, is in `INSTALL.md`.

## Measured on held-out commits

112 queries, 601 commits, 80/20 temporal split. Leakage is prevented by cloning
and `git reset --hard` to the split commit, so the future does not exist on disk
rather than being filtered out.

| strategy | recall@5 | recall@10 | recall@20 | MRR |
|---|---|---|---|---|
| **titan (both channels)** | **0.6771** | **0.6860** | **0.6860** | **0.5841** |
| history only | 0.4896 | 0.4896 | 0.4896 | 0.5119 |
| static only | 0.3527 | 0.3616 | 0.3795 | 0.1915 |
| change frequency | 0.0655 | 0.1101 | 0.2500 | 0.0895 |
| recency | 0.0565 | 0.0908 | 0.1562 | 0.0562 |
| random | 0.0506 | 0.0848 | 0.2054 | 0.0695 |

The combination beats both of its own channels, which is the only result that
justifies having two. **59.3% of true hits had no import edge and no call edge to
the file that changed** -- invisible to static analysis at any budget. The
corpus plants 10 co-change groups among files with zero static edges; all 10 were
recovered at k=10.

Read this honestly: the corpus is synthetic, because this machine has no network
and cannot clone flask. That is a lower bound on harness correctness, not a claim
about your repository. `python3 eval/evaluate.py /path/to/repo` runs unchanged on
a real one. `DECISIONS.md` D-031 to D-034 documents this, including the three
wrong evaluation results I got before this one.

## Optional: plug in a local model

```bash
ollama pull qwen-lite:latest
titan doctor --model        # confirm it is visible BEFORE using it
titan explain src/foo.py
```

Everything else works with no model installed. The model never touches the
ranking: it receives the leaves of a proof tree **after** the answer exists, so it
cannot add a file, remove a file, or change a score.

Every sentence it writes is checked against the exact facts it was given. A
sentence containing a path, identifier or number that was not in those facts is
**deleted**, and if more than half are deleted the whole narration is thrown away
and you get the proven table (exit 3). `--show-dropped` prints what it tried to
invent.

The backend refuses any URL that is not loopback, and refuses rather than falling
back, because a silent fallback means you think your source facts stayed on your
machine when they did not. Exactly one file in this project can open a socket, and
a test asserts that list stays one entry long.
