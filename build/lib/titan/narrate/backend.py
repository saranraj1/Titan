"""THE ONLY FILE IN THIS PROJECT PERMITTED TO OPEN A SOCKET.

Read that heading as a constraint, not a boast. `tests/test_titan.py` greps every
file under src/titan for socket, http, urllib, requests, httpx, ftplib and
smtplib, and that test now carries an allowlist containing exactly this path. If
a second file ever needs the network, the test fails and someone has to justify
it in DECISIONS.md. That is the entire point: the guarantee "Titan never phones
home" is worth nothing if it lives in a README, and it is worth something if it
is one line in a test that breaks.

Why loopback is enforced in code and not just documented
--------------------------------------------------------
A config file that accepts a URL is a config file that accepts
https://api.someone-elses-cloud.com/v1, and then the privacy claim on the front
of the README is false while every test still passes. So `resolve_url` REFUSES
any host that is not loopback, and it refuses it loudly rather than falling back
to a default, because a silent fallback means the user thinks they are pointed at
their own machine when they are not.

If you actually want a remote model, you will have to edit this file, and at that
point you have knowingly given up the property the project is built on. I would
rather make that an edit than a flag.

Why Ollama and not llama-cpp-python bindings
---------------------------------------------
Bindings mean the model runs inside my process. On 8 GB of RAM with the indexer
also resident, that is how you get an OOM kill in the middle of a write, and I
spent a whole cycle proving the ledger survives exactly that. HTTP to a separate
process means the model can be OOM-killed on its own and Titan just reports that
the model is unavailable. Process isolation is free durability.

It is also stdlib-only: urllib, not requests. Zero runtime dependencies survives
this feature (D-002).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]", "0.0.0.0"}


class ModelUnavailable(Exception):
    """The model is not running, or not installed, or timed out.

    Distinct from a usage error on purpose. "ollama is not running" is not the
    user typing something wrong, and the CLI gives it its own exit code so a
    script can tell the difference between "no answer" and "no model".
    """


class NonLoopbackModel(Exception):
    """Someone pointed the narrator at another machine. Refuse, do not fall back."""


def resolve_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise NonLoopbackModel(f"refusing scheme {parsed.scheme!r}: expected http")
    host = (parsed.hostname or "").lower()
    if host not in LOOPBACK_HOSTS:
        raise NonLoopbackModel(
            f"refusing to send your source facts to {host!r}. "
            "Titan only talks to a model on this machine. "
            "If you meant to use a remote model, edit narrate/backend.py "
            "and understand that you are giving up the offline guarantee."
        )
    return url.rstrip("/")


def generate(
    prompt: str,
    *,
    model: str,
    url: str,
    seed: int,
    temperature: float,
    num_ctx: int,
    num_predict: int,
    timeout: float,
) -> str:
    """One blocking, non-streaming, fixed-seed completion.

    Non-streaming because the guard cannot check half a sentence, and streaming
    a sentence to the terminal that I am about to delete is worse than waiting.
    Fixed seed and temperature 0.2 because two runs of `titan explain` on an
    unchanged repo that print different prose make the whole tool feel like it is
    guessing -- even when the underlying facts are identical and proven.
    """
    base = resolve_url(url)
    body = json.dumps(
        {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "seed": seed,
                "num_ctx": num_ctx,
                "num_predict": num_predict,
            },
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{base}/api/generate",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:200]
        if exc.code == 404:
            raise ModelUnavailable(
                f"model {model!r} is not pulled. Run: ollama pull {model}"
            ) from exc
        raise ModelUnavailable(f"model server returned {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise ModelUnavailable(
            f"no model server at {base} ({exc.reason}). Start it with: ollama serve"
        ) from exc
    except TimeoutError as exc:
        raise ModelUnavailable(
            f"model timed out after {timeout:.0f}s. On 4 GB of VRAM this usually "
            "means the model is swapping -- try a smaller quantisation."
        ) from exc
    text = payload.get("response")
    if not isinstance(text, str) or not text.strip():
        raise ModelUnavailable("model returned an empty response")
    return text


def probe(url: str, timeout: float = 3.0) -> dict:
    """Ask the server which models exist, so `titan doctor` can answer
    "is my model plugged in" without generating anything.

    Worth its own function because the first question every user of this feature
    has is "why did it say no model", and the answer is usually that they pulled
    a tag with a different name than they typed.
    """
    base = resolve_url(url)
    req = urllib.request.Request(f"{base}/api/tags", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ModelUnavailable(f"no model server at {base}: {exc}") from exc
    names = [m.get("name", "?") for m in payload.get("models", [])]
    return {"url": base, "models": names}
