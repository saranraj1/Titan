"""Paths, defaults, and the risk weights.

The weights below are the ONLY hard-coded numbers in the scoring path, they are
labelled as a starting point rather than a result, and `titan eval --grid`
overwrites them into eval/baseline.json. Until that grid search has run against
held-out commits on a real repository, these four numbers are a guess. Calling
them a guess in the source is cheaper than discovering in week 12 that nobody
remembered they were never measured.
"""

from __future__ import annotations

import json
from pathlib import Path

TITAN_DIR = ".titan"
RULES_FILENAME = "core.dl"
BASELINE_PATH = "eval/baseline.json"

# Starting point, NOT a measured result. See DECISIONS.md D-011.
DEFAULT_PARAMS: dict[str, float] = {
    "w1": 0.40,  # static distance
    "w2": 0.35,  # historical co-change
    "w3": 0.15,  # hotspot score of the candidate
    "w4": 0.10,  # author spread of the candidate
}


def rules_path(repo: Path | None = None) -> Path:
    """Prefer the repo's own rules, fall back to the installed ones.

    Repo-local rules matter more than it looks: a team's layering and their
    idea of what counts as an entrypoint are project facts, not tool facts.
    """
    if repo is not None:
        local = Path(repo) / "rules" / RULES_FILENAME
        if local.exists():
            return local
    packaged = Path(__file__).resolve().parent / "rules" / RULES_FILENAME
    if packaged.exists():
        return packaged
    packaged_same = Path(__file__).resolve().parent / RULES_FILENAME
    if packaged_same.exists():
        return packaged_same
    dev_root = Path(__file__).resolve().parent.parent.parent / "rules" / RULES_FILENAME
    return dev_root


def load_params(repo: Path) -> dict[str, float]:
    path = Path(repo) / BASELINE_PATH
    if not path.exists():
        return dict(DEFAULT_PARAMS)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return dict(DEFAULT_PARAMS)
    got = data.get("weights", data)
    return {k: float(v) for k, v in got.items() if k in DEFAULT_PARAMS} or dict(
        DEFAULT_PARAMS
    )


# ---------------------------------------------------------------------------
# Narrator settings (optional feature, off unless `titan explain` is called).
#
# These live in config.py rather than in narrate/ so that the analysis path can
# be configured, inspected and tested without importing the one module in this
# project that is allowed to open a socket. config.py stays network-free; read
# narrate/backend.py for why that boundary is enforced by a test rather than by
# a promise.
#
# The defaults target a small local Ollama model because narration is optional
# and must not turn the analysis tool into a GPU budget. Larger models can be
# selected with TITAN_MODEL or --model when better prose is worth the extra RAM.
# ---------------------------------------------------------------------------

DEFAULT_MODEL = "qwen-lite:latest"
DEFAULT_MODEL_URL = "http://127.0.0.1:11434"

# Fixed seed and low temperature: two runs of `titan explain` on an unchanged
# repo that print different prose make a proof-backed tool feel like it is
# guessing. Determinism is a credibility feature, not a testing convenience.
MODEL_SEED = 20260808
MODEL_TEMPERATURE = 0.2
MODEL_NUM_CTX = 4096
MODEL_NUM_PREDICT = 300
MODEL_TIMEOUT = 120.0


def model_settings(model: str | None = None, url: str | None = None) -> dict:
    """Resolve narrator settings: explicit argument, then environment, then default.

    Environment variables exist because the model name is the one setting that
    changes per machine, and telling someone to edit a Python file to try a
    different quantisation is how a feature goes unused.
    """
    import os

    return {
        "model": model or os.environ.get("TITAN_MODEL") or DEFAULT_MODEL,
        "url": url or os.environ.get("TITAN_MODEL_URL") or DEFAULT_MODEL_URL,
        "seed": MODEL_SEED,
        "temperature": MODEL_TEMPERATURE,
        "num_ctx": MODEL_NUM_CTX,
        "num_predict": MODEL_NUM_PREDICT,
        "timeout": MODEL_TIMEOUT,
    }
