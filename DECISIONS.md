# DECISIONS.md

Every choice in this repo that a reader could reasonably disagree with, and why I
made it anyway. Also the things I deliberately did not build, which is the more
useful half of this file.

Rule I am holding myself to: if I cannot write down the reason, the code comes
out. A decision I cannot defend in two sentences is a decision I copied from
somewhere.

Format: what I chose, why, what I gave up, and what would change my mind. That
last line matters. A decision with no falsifier is a preference.

---

## The uncomfortable one first

**Nothing in here is validated against a real repository yet.** Everything below
was measured on this repo (31 files, 4727 LOC) and a 6-file synthetic fixture.
The risk model has never been scored against real commits. Until `eval/` runs a
temporal hold-out on flask and prints a recall number, the weights in
`config.py` are decoration and I am going to keep saying so.

What is actually proven right now:

| Claim | Evidence |
|---|---|
| It runs end to end | 64 tests green in 0.26s |
| Import resolution works | 1.0 on the fixture, 1.0 on Titan itself |
| History finds what static analysis cannot | `app/telemetry.py` surfaces in impact on `historical` alone |
| The ledger survives a kill mid-write | 30 half-written frames, 0 unrecoverable, fact count identical every time |
| Corruption is detected, not ignored | torn published segment -> `recovered_bytes 5`, exit 3, clean re-index |
| Every answer has a proof | `impact --why` prints a derivation to base facts for every row |
| It fits my machine | peak RSS 24.6 MB indexing itself |

What is not proven: precision and recall of the risk score, behaviour above
50k LOC, and whether anyone other than me wants this.

---

## D-001 -- Facts and rules, not a pipeline

The original architecture was Parser -> AST -> Graph -> Index -> Features. I
threw it out. In a pipeline, every stage owns a private data structure and the
answer to "why did you say that" is "read 4000 lines of Python".

So: extractors emit **facts** (syntax only, one file at a time, no cross-file
knowledge), and every cross-file question is a **rule** in `rules/core.dl`.
Dead code, cycles, layering violations, blast radius -- all of it is 200 lines
of declarative rules over a fixpoint engine.

What this buys, concretely:
- Provenance is free. The engine already knows which rule fired on which facts,
  so `--why` is a data structure, not a feature I have to write and maintain.
- Changing the analysis means editing a rule file, not refactoring a class graph.
- I cannot cheat. If a rule has no facts to stand on, it produces nothing --
  where a pipeline would happily return a plausible default.

What I gave up: a Datalog engine is now MY problem, including stratification and
termination. That is roughly 900 lines I would not otherwise have written.

Would change my mind: if rule evaluation dominated runtime on a large repo. It
does not -- deriving all 35 strata over this repo takes 60ms.

## D-002 -- Zero runtime dependencies

Not a purity flex. I started writing this and found no network:

```
ERROR: Could not find a version that satisfies the requirement blake3
```

blake3, zstandard, msgpack, pytest, hypothesis -- none installable. I could have
waited for a machine with a network. Instead I took it as a spec: an offline
tool should install offline. Every one of those five had a stdlib answer and
four of the five answers are BETTER, not merely adequate (D-003, D-004, D-005).

What I gave up: hypothesis in particular. Seeded `random` loops cover maybe 80%
of what it does for me and none of the shrinking.

Would change my mind: nothing. This is the one decision I would defend hardest.
A privacy tool whose install phones out is telling on itself.

## D-003 -- Hand-written varint codec instead of msgpack

msgpack was unavailable, but I would pick this now regardless. A fact batch is
a homogeneous table of small non-negative integers grouped by predicate -- the
most compressible shape there is, and the one msgpack cannot exploit because it
tags every value individually.

So the format writes the predicate name and arity **once per group**, then
zigzag LEB128 values row-major. An interner id under 128 costs one byte.
Measured: **15.0 bytes per base fact on disk, entire store for this repo 47.2 KB**,
and the codec is under half the size of `json.dumps` on the same batch --
there is a test that fails if that ever stops being true.

What I gave up: about 120 lines I have to own, and a format no other tool reads.
Both acceptable for an internal cache format that never leaves the machine.

## D-004 -- zlib.crc32, not CRC32C

CRC32C has SSE4.2 hardware support and is genuinely faster. It is also not in
the stdlib. The checksum is over compressed frame payloads that average a few
hundred bytes and it has never shown up in a profile. Taking a dependency for a
speedup I cannot measure is how dependency lists get to 40 entries.

## D-005 -- blake2b-128 instead of BLAKE3

BLAKE3 is faster. It is not installable here. What matters more than the choice
is that **the algorithm name is written into the manifest**, so if I ever swap
it the mismatch forces a full re-index instead of silently comparing blake2b
hashes against blake3 hashes and concluding every file changed. `doctor` prints
`stale_hash_algo` for exactly this.

128 bits truncated, not 256: these are cache keys, not signatures. Collision
probability at a million blobs is around 10^-27, and halving the digest halves
the manifest.

## D-006 -- zlib instead of zstd-3

zstd at level 3 is roughly 3x faster than zlib at similar ratios and I would
prefer it. It is not installable. The **codec id is a byte in every frame
header**, so a segment written with zlib stays readable after zstd shows up --
no migration, no version wall. That header byte is the entire reason this is a
footnote instead of a rewrite.

## D-007 -- Append-only ledger instead of SQLite

SQLite is the obvious answer and the boring answer, and boring is usually right.
I still went append-only, for one reason that survives scrutiny: **corruption is
bounded to the tail of the newest file**, because nothing ever writes into the
middle of anything. Recovery is therefore `truncate to the last good frame`,
which is 12 lines and testable by construction.

This is the only place where I paid real complexity for a durability property,
and it is the only claim in the architecture I can demonstrate rather than
argue: 30 deliberately half-written frames, zero unrecoverable stores, and the
fact count identical to an uninterrupted run every single time.

What I gave up: no ad-hoc SQL over my own data, and I own the crash semantics.

Would change my mind: if the fault sweep had ever produced a store I could not
open. Then append-only was decoration and SQLite's WAL was the adult choice.

## D-008 -- Line-scoped directives

`.const MAX_DEPTH = 6` has no trailing period, so my clause splitter buffered 22
declarations into a single clause and produced this:

```
ValueError: could not convert string to float: ' 6 .decl file(f, path, lang, loc) ...'
```

Two fixes: require a period on directives, or make directives line-scoped. I
chose line-scoped, because requiring a period would reproduce that exact
baffling error for every future reader who forgets one. The limitation is that a
rule body cannot span a line break in a way that swallows a directive, which has
never come up.

## D-009 -- Symbols are (file, name) pairs, not global ids

The spec gave every symbol one global id. Minting one requires the module's
dotted name, which requires knowing where the package root is -- which is NOT
knowable from a single file. And extractors are only allowed to see one file
(D-001), because that is what makes the fact cache sound.

So symbols are pairs everywhere: `calls/4` not `calls/3`, `defines(f, name, ...)`.
The extractor stopped resolving call targets at all and emits
`callsite`/`selfcall`/`attrcall` as raw text for the rules to resolve. Strictly
more faithful to D-001 than the spec was, and it is what let the re-export chase
become a recursive rule instead of a special case.

## D-010 -- Module identity is in the cache key

`from . import db` in `a/pkg/x.py` and `b/pkg/x.py` are byte-identical inputs
that must resolve to different modules. Keying the cache on content hash alone
would serve the first file's facts for the second -- a silent wrong answer, the
worst category.

So the key is `hash(content_hash + module_dotted)`. Cost I checked and accept:
renaming a file re-extracts it, moving a directory re-extracts that directory.
Editing a file still costs exactly one extraction (there is a test).

## D-011 -- The risk weights are a guess and are labelled as one

`w1=0.40, w2=0.35, w3=0.15, w4=0.10` in `config.py`, with a comment saying
"Starting point, NOT a measured result." I have not grid-searched them because I
have no labelled data yet. Publishing tuned-looking numbers I invented would be
the single most dishonest thing in this repo.

Would change my mind: `eval/` producing a recall curve. Then they become
measured and the comment comes out.

## D-012 -- Import resolution counts internal imports only

First version of `coverage` put third-party imports in the denominator, which
made my headline metric a function of how many libraries the project happens to
use. `import numpy` is not a resolution failure, it is a resolution
non-question. Now: `internal_imports_resolved`, `internal_imports_missed`,
`third_party_imports` reported separately, and `resolution_rate` over internal
only.

In-tree packages are recognised by `inroot(R) :- importroot(_,_,R,_), module(_,R).`
-- no hardcoded package list, no parsing pyproject.toml.

Known limitation I am not hiding: `imports_maybe` edges are excluded from the
denominator, so a speculative edge can never lower the score. That makes the
metric slightly generous by construction.

## D-013 -- A guess never shares a predicate with a fact

The bug that taught me this: `pyextract` emitted `imports/4` for every
`from X import y` with `dotted = X.y` -- correct for `from app import telemetry`,
garbage for `from app import Session`. Syntax genuinely cannot tell a submodule
from a symbol. Result: `module(_, D)` never matched and coverage reported
**0.0000** while call resolution was working fine.

0.0 is the number that fails the week-5 gate. I would have read "import
resolution is broken, stop and diagnose" when import resolution was fine.

So speculation lives in its own predicate, `imports_maybe/4`, and it is spelled
that way so nobody can use it by accident. This rule has now paid for itself
twice -- see D-014.

## D-014 -- Module names come from the package layout, not the path

Second false zero, same root cause. `module_dotted("src/titan/codec.py")`
returned `src.titan.codec` while every import says `titan.codec`. Nothing
matched, `inroot` was empty, and Titan scored **0.0 import resolution on its own
source tree** while scoring 1.0 on the flat fixture. My own repo was the
counterexample and I nearly shipped past it.

Fix: find the highest ancestor directory containing `__init__.py`; everything
above it is the source root and is stripped. That is CPython's own rule, so
src/ layouts, flat layouts, PEP 420 namespace subpackages and loose scripts all
come out right with no configuration. **0.0 -> 1.0 on this repo.**

Rejected alternatives:
- Special-case a directory named `src`. It is a convention, not a rule. Repos
  use `lib/`, `python/`, or nest two deep. I would be back here.
- Parse pyproject.toml for the package dir. Adds a config parser to the ingest
  path, does nothing for repos without one, and lies when the build config
  disagrees with the tree. The tree is the truth.
- Ask the user to declare the source root. A tool that needs configuration
  before it is correct gets judged on its unconfigured answer.

Cost: module identity is now a function of the whole file set, so it is computed
once per index and threaded through. Fine -- it was always a property of the
layout, I had just pretended otherwise.

## D-015 -- Numeric columns are declared, not inferred

Symbol ids and plain numbers are both `int`, so the proof renderer printed
`path(app/__init__.py, app/session.py, app.session)` -- resolving the integer
depth `1` through the interner and finding whatever string got slot 1. A proof
that misreports its own numbers is worse than no proof, because it is
confidently wrong.

Three options:
1. Offset symbol ids into a high range (`2**40 + slot`). **Rejected**: ids are
   varint-encoded, so a 2^40 base turns every 1-2 byte symbol into 6-7 bytes and
   discards the entire reason D-003 exists.
2. Wrap ids in a `SymbolId` class. **Rejected**: one Python object per id per
   column at a million facts is the whole memory budget.
3. **Chosen**: a trailing `#` on a `.decl` argument marks a numeric column, and
   derived predicates infer theirs by propagation to a fixpoint.

Keeps the truth in the rule file and keeps `datalog/` from importing `extract/`.

## D-016 -- Floats are rejected at the codec, loudly

`pack_batch` called `int(v)`. `int(0.4375)` is `0`. A risk score silently
becoming zero is indistinguishable from a correct answer downstream -- exactly
the class of bug this tool is supposed to find in other people's code.

My own test caught it. Now a non-int fact argument raises. Derived floats live
in the disposable view cache and never touch the ledger; if one tries to, I want
the traceback, not the zero.

## D-017 -- Aggregates count DISTINCT inner bindings

`authors(F, X)` must count authors, not commits. Written the obvious way, one
file with 40 commits by one author reports 40 authors. Both answers look
entirely plausible in the output, and every risk score depends on it.

So aggregates deduplicate inner binding tuples, `authors` routes through
`touched_by/2`, and there is a test that asserts the right answer is 1 **and**
that the naive formulation gives 40 -- the wrong version is kept in the suite as
a witness, so if the semantics ever regress the test tells me which direction it
went.

Related: `min`/`max`/`sum` of nothing returns undefined, not 0. A file with no
history must not look infinitely close to everything.

## D-018 -- Negation inside a cycle is a load-time error

Recursion through negation has no well-defined least fixpoint. The engine could
pick whichever answer iteration order lands on; instead it refuses the program.
This is what lets me trust `dead/2` at all, since dead code is defined by
negation over a reachability relation.

## D-019 -- Dunders are entrypoints

`Session.__init__` was showing up as dead code. Correctly, by the call graph --
nothing calls it by name. The interpreter calls it. A dead-code report full of
`__init__` is a report nobody reads twice, and the credibility cost of one
obvious false positive is higher than of ten subtle misses.

## D-020 -- .gitignore is not parsed

A denylist of 16 directory names instead. Correct gitignore semantics are
negation patterns, precedence, nested files, and `**` globs -- days of work to
avoid walking `node_modules`. If a repo has a genuinely unusual layout it costs
some wasted parse time, not a wrong answer.

## D-021 -- The interner is never compacted

Cached fact batches store integer ids. Compacting the string table would
invalidate every batch ever written. So it is append-only forever, and a string
is never deleted even if the file that mentioned it is gone.

This is a real leak -- on a repo churning identifiers for years it grows without
bound. Measured on this repo it is a few KB and I am choosing not to care yet.
The fix, when it matters, is a rebuild-and-remap over the whole ledger, which is
a day of work and needs the ledger to be worth rebuilding first.

## D-022 -- Ancestor set, not C3 linearisation

`ancestor/4` computes the transitive set of base classes, not Python's actual
MRO. Real MRO requires C3 with `__mro_entries__` and metaclasses, and it changes
at runtime. For "could a call to `self.foo()` reach this method", the set is the
right answer and the ordering is irrelevant. If Titan ever claims WHICH override
wins, this becomes wrong and I will need real C3.

## D-023 -- Test-only code in the write path

I put a fault-injection hook in `SegmentWriter.append`. I do not like it.

Two timing-based crash runs both came back with 60 trials and **zero interrupted
writes** -- every kill landed after the index had finished, because the repo
indexes in 60ms behind a 145ms interpreter boot. The suite reported PASS while
testing nothing. That is the failure mode I fear most in my own tests: green
because the assertion never ran.

There is no sleep value that reliably lands inside that window, and any value
that sometimes does is flaky by construction. So an env var now makes a chosen
append write half a frame and `_exit(137)` with no flush and no fsync -- what a
SIGKILL leaves behind, minus the nondeterminism. Sweeping the append index walks
the cut across every batch boundary.

The alternative was a mock writer, which tests the mock instead of the file that
actually lands on my disk. Cost: one env-var read at import, one integer compare
per append, invisible when unset. Worth it to turn the durability claim from an
argument into a measurement.

## D-024 -- CLI first, no GUI

The original plan was Tauri plus React Flow. I have 4 GB of VRAM and 8 GB of RAM
and I am one person. A GUI is a second product with its own build chain, and it
would consume the weeks that the evaluation harness needs. CLI plus JSON output
now; the JSON envelope is versioned so an editor extension can consume it later
without the analysis layer knowing an editor exists.

## D-025 -- No LLM in v0.1

The original pitch was local AI. Qwen Coder 7B at Q4 is about 4.4 GB and my GPU
has 4 GB. More importantly: the valuable part is the derivation, and the model
would only be rephrasing it in English. Adding a component that can hallucinate
to a system whose entire pitch is "it can prove every answer" is a bad trade
made in the wrong order.

When it arrives it sits **outside** the trust boundary: temperature 0.2, fixed
seed, its only input is `provenance.leaf_facts()`, and any sentence containing a
path, identifier or numeral not present in that input gets dropped. A narrator,
not an analyst.

## D-026 -- No embeddings, no vector index

FAISS was in the original stack. Semantic search answers "what is this code
about", which is a question I can already answer by reading the file. It cannot
answer "what breaks if I change this", which is the only question worth
shipping. Embeddings would also put a model in the indexing hot path, which is
the path that has to finish in seconds.

## D-027 -- No `--at REVISION` in v0.1

Time travel needs per-revision manifests, and the append-only ledger makes it
reachable -- reading an older state is reading fewer frames. But "reachable" is
not "implemented", and a flag that silently answers about HEAD while claiming to
answer about an old commit is worse than no flag. Deliberately absent rather
than faked.

## D-028 -- Exit codes 3 and 5 exist for CI

3 is corrupt-but-recovered, 5 is no-results. A CI job needs to distinguish "the
store had a torn tail and I fixed it" (fine, log it) from "the store is gone"
(fail the build) from "the query found nothing" (probably fine). One nonzero code
for everything forces every caller to parse stderr. Exit 4 -- unrecoverable --
is a design failure and the crash suite treats it as one.

## D-029 -- Provenance records the FIRST derivation only

A fact derivable five ways stores one proof. Storing all of them is
exponential in the worst case for a feature whose job is to answer "why" once,
legibly. The first derivation found is a real, complete, checkable proof. It is
not necessarily the shortest, and if that turns out to matter I will keep the
minimum-depth one instead.

## D-030 -- MIT, not Apache-2.0

The design pages said Apache-2.0 for the explicit patent grant. I have no
patents and neither does anyone likely to contribute. MIT is short enough that
people actually read it. If a company ever wants to depend on this, relicensing
to Apache-2.0 with a small contributor set is easy; going the other way is not.

---

## Things I have not decided yet

- **Deletion.** Nothing removes facts for a deleted file; they are just no
  longer referenced by the manifest. Query results are correct because they
  filter through the manifest, but the ledger grows forever. DRed is the real
  answer and it is not v0.1.
- **Whether the risk score should be one number.** One number is a ranking and
  rankings are usable. It also hides that `static` and `historical` are
  different KINDS of evidence. Right now I print the channels alongside it and I
  am not sure that is enough.
- **Concurrency.** One writer, no locking, no story for two `titan index` runs
  at once. Probably a lockfile. Currently: undefined behaviour.
- **Who this is for.** Still the biggest open question and it is not technical.

---

# Evaluation decisions (added after the harness ran)

The file opened by admitting the risk score had never been checked. It has now
been checked. These are the decisions that made that possible, including the two
places the evaluator lied to me before I fixed it.

## D-031 -- Synthetic repo with planted coupling, because flask is unreachable

No network on this machine, so the flask evaluation could not run. Two options:

A. Wait for a network and ship an unvalidated risk score. **Rejected.** "I will
   validate it later" is how a thing never gets validated, and it is exactly the
   gap this file opens by confessing.
B. Build the evaluator now against a repo where I know the answer, and point the
   same evaluator at flask the day a network exists. **Chosen.**

B is not a consolation prize. On flask I would only ever learn "recall was 0.61"
with no way to know whether 0.61 is good, because I would not know what was
findable. In `eval/mkrepo.py` I plant the coupling myself, so I can ask the
sharper question: does it recover signal I know is there, and does it score at
chance on signal I know is absent? **A metric I cannot falsify is not a metric.**

The critical design choice: modules `mod_30`+ are **fully isolated** -- no
imports in, none out, zero static edges -- and wired into planted co-change
groups. No AST, call graph or dependency tool on earth can find those. Titan
found **20/20 planted partners at k=10, all 10 groups fully recovered.** That is
the thesis of the project passing a test it could not have faked.

What this does NOT prove: that real repositories behave like this one. Real
coupling is noisier, real files are bigger, real history has merges and renames.
These numbers are a lower bound on harness correctness, not an upper bound on
real-world recall. The flask run is still owed.

## D-032 -- Prevent leakage by hard-reset, not by filtering

The obvious implementation is to load all history and filter out commits after
the split. I refused, because that requires trusting my own filter, and a leak
would inflate every number in the same direction -- which is undetectable by
reading the output. Optimistic garbage looks exactly like success.

Instead the repo is cloned and `git reset --hard` to the split commit, then
indexed. **The future does not exist on disk.** There is nothing to leak. A bug
in this approach produces a crash, not a flattering number.

The timestamp assertion is still there (`newest indexed commit ts <= split ts`)
because it costs nothing and every number in the file depends on it.

## D-033 -- Five baselines, two of which could have killed the project

"recall@10 = 0.69" alone is unreadable. The only question that matters is whether
the model beats things needing no model:

| strategy | r@5 | r@10 | r@20 | MRR |
|---|---|---|---|---|
| **titan (combined)** | **0.6771** | **0.6860** | **0.6860** | **0.5841** |
| historical only | 0.4896 | 0.4896 | 0.4896 | 0.5119 |
| static only | 0.3527 | 0.3616 | 0.3795 | 0.1915 |
| frequency | 0.0655 | 0.1101 | 0.2500 | 0.0895 |
| recency | 0.0565 | 0.0908 | 0.1562 | 0.0562 |
| random | 0.0506 | 0.0848 | 0.2054 | 0.0695 |

112 queries, 601 commits, 80/20 temporal split, 121 files.

I included `frequency` and `recency` specifically because they are the results
that would have killed the design, and plenty of published tools never check
them. If "the files that change most" had matched combined Titan, this entire
repo should have been a 20-line script. It scored 0.1101 against 0.6860.

And the combination beats **both** of its own channels, which is the result that
justifies the architecture: 0.6860 combined against 0.4896 historical and 0.3616
static. Neither channel alone is sufficient. If static alone had matched
combined, the git half of this codebase was dead weight.

**59.3% of true hits were found on history alone** -- files with no import edge
and no call edge to the seed. Static analysis cannot reach them at any budget.

Recall is weighted over precision on purpose: the cost of a false positive is ten
seconds of reading, the cost of a false negative is a production incident.

## D-034 -- Both of my first evaluation results were wrong, in opposite directions

The two failures are worth more than the numbers, because both produced output
that looked completely reasonable.

**Wrong high: the benchmark saturated.** First fixture had 41 files and two-file
commits, so every query had exactly one correct answer and `recall@5 = 1.0000`
for **every** strategy, including ones that should have failed. `p@5` was 0.2000
exactly -- 1/5 -- every single time, which is the tell. A benchmark that cannot
produce a wrong answer measures nothing. Fixed by 121 files, 601 commits,
three-file planted groups, and deliberate noise commits so precision has room to
be wrong.

**Wrong low: my static baseline was reversed.** The rule is
`static_r(F, G, S) :- cand(F, G), dist(G, F, D)` -- distance from the dependent
to the seed, because the dependent is the thing that breaks. I queried
`dist(seed, ...)` and got **0.0000 across every metric**, which reads as a
legitimate finding: "static analysis is useless on this corpus." I would have
published that.

The only thing that caught it was an internal contradiction: combined Titan was
reporting a static channel on 40% of its hits while the static baseline scored
zero. Both cannot be true. **That is now the habit I trust most -- not "does this
number look plausible" but "does this number contradict another number I have."**
Plausibility is what both of these bugs had.

And before that, the same baseline had scored `1.0000` on planted groups with no
static edge at all -- impossible, because I had ranked by `static_r`, which is
scored over `cand`, and `cand` is fed by both channels. **A static-only baseline
that inherits the historical candidate set is not a baseline, it is the model
wearing a disguise.** If a baseline solves something it should be unable to
solve, the baseline is cheating.

Three wrong evaluation results before one correct one. That ratio is the honest
argument for why the flask number, when it exists, gets a baseline table next to
it and not a headline on its own.

# Narrator decisions (D-035 to D-040)

D-025 said no LLM in v0.1. **I am amending it, not quietly ignoring it.** The
original reason was that a fluent paragraph about my codebase is
indistinguishable from a correct one, and that reason has not weakened. What
changed is that the core is now evaluated: 112 held-out queries, six baselines,
and a proof tree behind every row. A narrator on top of an unevaluated engine is
a liability. A narrator on top of an evaluated one is a presentation layer.

The amendment holds only while this stays true: **the model cannot change which
files are listed, cannot change a risk score, and cannot add a file.** It receives
the leaves of a proof tree after the answer already exists. If a future version
lets the model into the ranking path, D-025 is back in force.

## D-035 -- Loopback is enforced in code, not documented in a README

**Chosen:** `resolve_url` rejects any host that is not 127.0.0.1, localhost or
::1, and raises rather than falling back to a default.

**Gave up:** pointing Titan at a workstation on the LAN or a team GPU box, which
is a genuinely reasonable thing to want.

A config file that accepts a URL accepts `https://api.someone-elses-cloud.com`,
and at that moment the privacy claim on the front of the README is false while
every test still passes. "100% offline" cannot be a paragraph; it has to be a
branch that throws. And it refuses instead of silently falling back, because a
silent fallback means the user believes their proprietary source facts stayed on
their machine when they did not. **A privacy guarantee with a soft failure mode
is a privacy claim, not a guarantee.**

Wanting a remote model requires editing `narrate/backend.py`. That is deliberate
friction: an edit is a decision, a flag is an accident.

**What would change my mind:** a real user with a genuine need for a LAN GPU.
Then it becomes an explicit flag that prints exactly what it is about to send,
not a URL field in a config file.

## D-036 -- Unverifiable sentences are DELETED, not flagged

**Chosen:** any sentence containing a path, identifier or number absent from the
input facts is removed from the output entirely.

**Rejected:** highlighting it, appending "(unverified)", or lowering a confidence
score. All three leave the wrong sentence on the screen, and **people read the
sentence, not the warning.** I have watched myself skim a warning label on my own
tool output. A softer mitigation is a mitigation designed for a user who does not
exist.

Above 50% deletion the whole narration is suppressed, because a model that
invented six sentences out of ten is not having a bad day -- it is the wrong model
or the wrong quantisation, and the correct output in that case is no output. This
is what makes the feature safe to hand to a stranger whose 4 GB card forces them
onto a 1.5B model I have never tested.

**What this does not catch, stated plainly:** a sentence built entirely from real
tokens arranged into a false claim. "app/api.py imports app/errors.py" survives
the guard even if the dependency runs the other way. Vocabulary is checked;
direction and relation are not. I got the direction of `dist` wrong myself twice
in the evaluation harness, so I am not going to pretend a regex catches it in
prose. The mitigation is that `--why` prints the real tree underneath, generated
by the engine.

**What would change my mind:** measuring the false-deletion rate. If the guard
deletes correct sentences often, the threshold is wrong. I have not measured it,
because measuring it needs a model and there is no model on this machine. Written
down as unmeasured rather than assumed fine.

## D-037 -- HTTP to a separate process, not in-process bindings

**Chosen:** stdlib `urllib` to Ollama on loopback.

**Rejected:** `llama-cpp-python`, which would be faster and would remove the
"start ollama first" step.

Bindings put the model inside my process. On 8 GB of RAM with the indexer also
resident, that is precisely how you get an OOM kill in the middle of a segment
write -- and I spent a whole cycle proving the ledger survives exactly that (30
deterministic torn frames, zero unrecoverable). Having proved it, I would rather
not invite it. A separate process means the model can be OOM-killed alone and
Titan reports "model unavailable". **Process isolation is free durability.**

Second reason: `urllib` is stdlib, so **D-002 (zero runtime dependencies)
survives this feature.** `llama-cpp-python` would have made the first dependency
in the project an optional AI feature -- a bad trade for a tool whose pitch is
that it installs anywhere.

## D-038 -- Exit code 6 for a missing model, not exit 1

"ollama is not running" is not the user typing something wrong. An editor
extension or a CI job has to distinguish "fix your command" from "the optional
extra is not installed and everything else is fine". Collapsing both into 1 is how
you get bug reports titled "titan is broken" when nothing is broken.

Suppressed narration reuses exit 3 rather than adding a seventh code: 3 already
means "something degraded, the data is intact", which is exactly the situation.

## D-039 -- The prompt gets facts, never source code

**Chosen:** `provenance.leaf_facts()` is the only input. No file contents, no
rules, not even the proof tree itself.

**Gave up:** the sentence people actually want -- "these change together because
both handle request failures". That requires reading the code, and a claim about
code that nothing verified is the thing this whole project exists to avoid.

The tree is withheld too, and that is the subtler half: a tree invites the model
to paraphrase rules, and a paraphrased rule reads like an explanation while being
an unverifiable claim.

The honest origin story: `num_ctx 4096` on a 4 GB card is about 3000 words, and
one medium Python file consumes it. **The VRAM limit forced the architecture I
would have wanted anyway** -- facts in the prompt make the model a writer whose
output rephrases something already proved, whereas source in the prompt makes it
an analyser whose output nothing checked. Easily the luckiest constraint in this
project.

## D-040 -- Exactly one file may open a socket, asserted by test

Two tests now: the original grep-for-network-imports carries a one-entry
allowlist, and a second test asserts the offender list **equals**
`["narrate/backend.py"]`. Adding a second network-capable file breaks the build,
which forces the next person -- probably me in four months -- to justify it here.

The alternative was moving the narrator out of `src/titan` into a sibling package
so the core stayed literally network-free. Rejected: it makes the guarantee
narrower while sounding broader, since "the core has no network code" is easy to
say when the network code is one directory over. One allowlisted file with a test
pinning the count is a smaller lie surface than a directory boundary.

A grep is not a sandbox. `seccomp` or a namespace would be, and both are
platform-specific work I have not done. Written down as a known ceiling on the
claim: the enforcement catches the realistic failure (me importing `requests` for
one convenience), not a determined one.
