# Install and run

Two commands to a working tool, three more to add prose. Nothing here downloads
anything at analysis time and nothing phones home.

## 1. Requirements

| Need | Version | Why |
|---|---|---|
| Python | 3.11+ | `tomllib`, and I use `X \| None` typing throughout |
| git | any modern | history is read via `git log`, not a bundled implementation |
| RAM | ~100 MB for the tool | measured 24.6 MB peak on a 4.7k LOC repo |

That is the whole list. **There are no runtime dependencies to install** -- see
`DECISIONS.md` D-002. The `pip install` below installs the package, not a
dependency tree.

## 2. Install

```bash
cd titan
python3 -m pip install -e .
titan --version
```

Verify the install properly, because "it imported" is not the same as "it works":

```bash
python3 -m unittest discover -s tests -t .
# expect: Ran 78 tests ... OK
```

If you skip that and something is wrong later, you will not know whether it was
the install or the code.

### Optional accelerators

```bash
python3 -m pip install -e ".[fast]"    # blake3 + zstandard
python3 -m pip install -e ".[stats]"   # numpy
```

Both sit behind an internal seam. Their absence changes **speed, never output** --
the hash algorithm in use is recorded in the manifest so a store written with
one is still readable by the other.

## 3. Run it on a repository

```bash
cd /path/to/your/repo
titan index            # build the fact ledger (cold; warm re-index is ~3.5 ms)
titan coverage         # START HERE. tells you if extraction understood your code
titan impact src/foo.py --why
titan hotspots
titan dead
titan cycles
```

**Read `titan coverage` before you trust anything else.** `resolution_rate` is the
fraction of internal imports that were matched to a real file. If that number is
low, every downstream answer is built on a partial graph, and a confident answer
from a partial graph is the worst thing this tool could do. Below 0.70, treat the
output as unreliable and open an issue with the number.

### Exit codes are part of the contract

| Code | Meaning |
|---|---|
| 0 | ok |
| 1 | usage error (includes a refused non-loopback model URL) |
| 2 | no index here -- run `titan index` |
| 3 | corruption found **and repaired**, or narration suppressed. Data is intact |
| 4 | corruption found and NOT repairable. This is a bug in me, please report it |
| 5 | ran fine, found nothing |
| 6 | optional model unavailable. **The analysis is unaffected** |

3 and 6 exist so a CI job or an editor extension can tell "nothing to report"
from "something is broken" from "the optional extra is not installed".

## 4. Plug in your local model (optional)

Everything above works with no model at all. The model only ever rephrases
conclusions the engine already proved -- it cannot add a file, remove a file, or
change a risk score. Skip this section entirely and you lose adjectives, not
answers.

```bash
# 1. install ollama (https://ollama.com), then:
ollama pull qwen-lite:latest
ollama serve                  # leave running, or let the service handle it

# 2. tell titan which tag to use (optional; this is the default)
export TITAN_MODEL=qwen-lite:latest

# 3. confirm titan can see it BEFORE you try to use it
titan doctor --model
#   model_present   True

# 4. use it
titan explain src/foo.py
titan explain src/foo.py --show-dropped   # see what the guard deleted
```

### Why 3B and not 7B on a 4 GB card

A GTX 1650 has 4 GB of VRAM. Qwen 7B at Q4 needs roughly 4.5 GB before context,
so it does not fail cleanly -- it spills to system RAM and you wait 40 seconds
per paragraph while your 8 GB of RAM is also holding the indexer. 3B at Q4_K_M
fits with `num_ctx 4096`. If you have more VRAM, a bigger model will produce
nicer prose and **identical file lists and scores**, because the model is not
what produces those.

On 8 GB of system RAM:

```bash
ollama stop                   # before a large `titan index`
export OLLAMA_KEEP_ALIVE=30s  # do not hold weights resident between questions
```

### The model is not trusted, and that is enforced

Every sentence it writes is checked against the exact facts it was given. Any
sentence containing a path, identifier or number that was not in those facts is
**deleted**. If more than half the sentences are deleted, the entire narration is
thrown away and you get the proven table instead, with exit code 3.

The backend also **refuses any URL that is not loopback**:

```bash
titan explain src/foo.py --url http://api.example.com
# titan: refusing to send your source facts to 'api.example.com'.
# exit 1
```

It refuses rather than falling back to a default, because a silent fallback means
you believe you are local when you are not. Exactly one file in this project can
open a socket (`src/titan/narrate/backend.py`) and there is a test asserting the
list stays one entry long.

## 5. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `no index in this repository` (exit 2) | never indexed, or `.titan/` deleted | `titan index` |
| `resolution_rate` far below 1.0 | unusual package layout, or heavy `__init__.py` re-exports | open an issue with the number; do not trust `impact` yet |
| `no model server at ...` (exit 6) | ollama not running | `ollama serve`, then `titan doctor --model` |
| `model 'x' is not pulled` (exit 6) | tag mismatch | `ollama list`, then set `TITAN_MODEL` to a tag that exists |
| `narration suppressed` (exit 3) | the model hallucinated more than half its sentences | use a larger model or a better quantisation; the table is still correct |
| exit 3 after `titan index` | a torn write was found **and repaired** | nothing to do; this is the ledger working |
| exit 4 | unrepairable store corruption | `rm -rf .titan && titan index`, and please report it |
| errors after editing `rules/core.dl` | schema change | `rm -rf .titan && titan index` |

## 6. What you are not installing

No daemon, no telemetry, no account, no API key, no model download unless you
asked for one in section 4, and no network access in the analysis path at all.
The cache lives in `.titan/` inside the repository you indexed; delete that
directory and Titan has forgotten everything it knew.
