"""Synthetic repository with PLANTED coupling. Ground truth by construction.

WHY THIS EXISTS: flask is unreachable from this machine (no network), so I
cannot run the evaluation the spec asked for. I had two options.

Option A: skip evaluation until I have a network, and ship a risk score nobody
has ever checked. Rejected -- that is the exact thing DECISIONS.md opens by
admitting is missing, and "I'll validate it later" is how it never happens.

Option B: build the evaluator now against a repo where I KNOW the answer, then
point the same evaluator at flask the day a network exists. Chosen.

And option B is not a consolation prize. On flask I would only ever learn
"recall was 0.61" with no way to tell whether 0.61 is good, because I would not
know what was findable. Here I plant the coupling myself, so I can ask the
sharper question: does the evaluator recover signal I know is there, and does it
report chance-level scores on signal I know is absent? A metric I cannot
falsify is not a metric, and only a synthetic repo lets me falsify this one.

What gets planted:

  mod_00..mod_29   a normal import DAG. Files here change together BECAUSE they
                   are connected, so both the static and historical channels
                   should find them. Tests that the channels agree.

  mod_30..mod_39   ISOLATED. No imports in, no imports out, zero static edges of
                   any kind. They are wired into five planted co-change pairs
                   that always commit together. No AST, call graph, or dependency
                   analysis on earth can find these. If Titan recovers them it is
                   because git history carried the signal, which is the entire
                   thesis of the project.

  noise            single-file commits, so co-change is not trivially perfect
                   and precision has room to be wrong.

Seeded, so the repo is identical on every run and a metric change means the code
changed, not the fixture.

Usage: python3 eval/mkrepo.py /tmp/synth
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path

SEED = 20260808
# First run of this generator saturated the benchmark: 40 files and two-file
# commits meant every query had exactly ONE correct answer among 41 candidates,
# so recall@5 was 1.0000 for every strategy including the ones that should have
# failed. A benchmark that cannot produce a wrong answer measures nothing.
# Bigger repo, bigger commits, more noise, so precision has room to be wrong.
N_CONNECTED = 90
N_ISOLATED = 30
N_COMMITS = 600
GROUP_SIZE = 3
START_TS = 1735689600  # 2025-01-01, arbitrary but fixed
STEP_SECONDS = 6 * 3600

AUTHORS = [
    ("Saranraj U", "saran@example.com"),
    ("A Reviewer", "rev@example.com"),
    ("C Contributor", "con@example.com"),
]


def module_path(idx: int) -> str:
    return f"pkg/mod_{idx:02d}.py"


def import_targets(idx: int) -> list[int]:
    """A deterministic DAG: a module imports from strictly lower indices only.

    Lower-index-only keeps it acyclic, which matters because I do not want the
    evaluation confounded by import cycles -- those get their own command.
    Isolated modules import nothing and are imported by nobody.
    """
    if idx >= N_CONNECTED or idx < 2:
        return []
    return sorted({(idx - 1) % N_CONNECTED, (idx // 3) % N_CONNECTED} - {idx})


def render(idx: int, version: int) -> str:
    deps = import_targets(idx)
    out = []
    for j in deps:
        out.append(f"from pkg.mod_{j:02d} import helper_{j:02d}")
    if deps:
        out.append("")
    out.append(f"VERSION = {version}")
    out.append(f"NAME = 'mod_{idx:02d}'")
    out.append("")
    out.append("")
    out.append(f"def helper_{idx:02d}(value):")
    out.append("    if value is None:")
    out.append("        return NAME")
    out.append(f"    return value + VERSION")
    out.append("")
    out.append("")
    out.append(f"class Handler_{idx:02d}:")
    out.append("    def __init__(self, cfg):")
    out.append("        self.cfg = cfg")
    out.append("")
    out.append("    def run(self, value):")
    out.append(f"        return self.transform(helper_{idx:02d}(value))")
    out.append("")
    out.append("    def transform(self, value):")
    out.append("        if self.cfg:")
    out.append("            return value")
    out.append("        return None")
    for j in deps:
        out.append("")
        out.append(f"    def use_{j:02d}(self, value):")
        out.append(f"        return helper_{j:02d}(value)")
    out.append("")
    return "\n".join(out)


def build(dest: Path) -> dict:
    rnd = random.Random(SEED)
    total = N_CONNECTED + N_ISOLATED
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "pkg").mkdir(exist_ok=True)

    # Planted co-change GROUPS among the isolated modules. No static edge exists
    # between any of these, by construction. Groups of 3 rather than pairs so a
    # query has more than one correct answer and recall can be partial.
    planted = [
        [module_path(i + j) for j in range(GROUP_SIZE)]
        for i in range(N_CONNECTED, total - GROUP_SIZE + 1, GROUP_SIZE)
    ]

    version = {i: 1 for i in range(total)}
    (dest / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    for i in range(total):
        (dest / module_path(i)).write_text(render(i, version[i]), encoding="utf-8")

    def git(*args, ts: int | None = None, author=AUTHORS[0]):
        env = dict(os.environ)
        if ts is not None:
            stamp = f"{ts} +0000"
            env["GIT_AUTHOR_DATE"] = stamp
            env["GIT_COMMITTER_DATE"] = stamp
        env["GIT_AUTHOR_NAME"] = author[0]
        env["GIT_AUTHOR_EMAIL"] = author[1]
        env["GIT_COMMITTER_NAME"] = author[0]
        env["GIT_COMMITTER_EMAIL"] = author[1]
        subprocess.run(
            ["git", "-C", str(dest), *args], check=True, capture_output=True, env=env
        )

    git("init", "-q", "-b", "main")
    git("config", "user.name", AUTHORS[0][0])
    git("config", "user.email", AUTHORS[0][1])
    git("add", "-A")
    git("commit", "-q", "-m", "initial import", ts=START_TS)

    ts = START_TS
    kinds = {"planted": 0, "connected": 0, "noise": 0}
    for n in range(N_COMMITS):
        ts += STEP_SECONDS + rnd.randint(-3600, 3600)
        roll = rnd.random()
        if roll < 0.40:
            touched = list(rnd.choice(planted))
            # 30% of planted commits drag along an unrelated file. Without this
            # the planted signal is perfectly clean and P(B|A) saturates at 1.0,
            # which no real repository does.
            if rnd.random() < 0.30:
                touched.append(module_path(rnd.randrange(total)))
            kinds["planted"] += 1
            msg = "sync isolated group"
        elif roll < 0.70:
            idx = rnd.randrange(2, N_CONNECTED)
            deps = import_targets(idx)
            touched = [module_path(idx)]
            for j in deps[: rnd.randint(1, 2)]:
                touched.append(module_path(j))
            kinds["connected"] += 1
            msg = "change a module and something it imports"
        else:
            touched = [
                module_path(rnd.randrange(total))
                for _ in range(rnd.randint(1, 3))
            ]
            kinds["noise"] += 1
            msg = "unrelated change"
        touched = sorted(set(touched))

        for rel in touched:
            idx = int(rel.split("_")[1].split(".")[0])
            version[idx] += 1
            (dest / rel).write_text(render(idx, version[idx]), encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", msg, ts=ts, author=rnd.choice(AUTHORS))

    truth = {
        "seed": SEED,
        "files": total + 1,
        "commits": N_COMMITS + 1,
        "planted_pairs": planted,
        "commit_kinds": kinds,
        "note": (
            "planted_pairs have NO import or call edge between them. Any"
            " evaluator that finds them is using history, not static analysis."
        ),
    }
    (dest / "ground_truth.json").write_text(json.dumps(truth, indent=2), encoding="utf-8")
    # Layer config so `titan layers` has something to check.
    (dest / "titan.layers").write_text("pkg = 1\n", encoding="utf-8")
    return truth


if __name__ == "__main__":
    dest = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/synth").resolve()
    if dest.exists():
        print(f"refusing to overwrite {dest}")
        raise SystemExit(1)
    t = build(dest)
    print(f"built {dest}")
    print(f"  files            {t['files']}")
    print(f"  commits          {t['commits']}")
    print(f"  planted pairs    {len(t['planted_pairs'])}")
    print(f"  commit kinds     {t['commit_kinds']}")
