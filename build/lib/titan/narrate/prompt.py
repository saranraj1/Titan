"""Turn proven facts into a prompt, and nothing else into a prompt.

The input to this file is `provenance.leaf_facts()` -- the base facts at the
leaves of a derivation tree. Not the tree. Not the source code. Not the rules.

That restriction is the whole design and it cost me something real: the model
cannot say "api.py calls errors.py because both handle request failures", which
is the kind of sentence people actually want. It cannot say it because that claim
is not in the facts, so the guard would delete it. What is left is duller and
true. I will take duller and true.

Why the source code is not in the prompt
----------------------------------------
Every cloud assistant stuffs file contents into context, and on 4 GB of VRAM I
cannot -- num_ctx 4096 is roughly 3000 words and one medium Python file eats it.
But the better reason is that source code in the prompt makes the model an
analyser, and then its output is a claim about code that nothing verified. Facts
in the prompt make it a writer, and its output is a rephrasing of something the
engine already proved. The VRAM limit forced the honest architecture, which is
the single luckiest constraint in this project.

Why the prompt is assembled here instead of inline in the CLI
------------------------------------------------------------
So it can be tested without a model, and so the token budget lives in one place.
I truncate to MAX_FACTS per file and MAX_TOTAL_FACTS overall. Sending 400 facts
to a 3B model does not get a better paragraph, it gets a paragraph about the
facts that happened to land near the end.
"""

from __future__ import annotations

MAX_FACTS_PER_FILE = 12
MAX_TOTAL_FACTS = 60

SYSTEM = """You are a technical writer with NO access to the codebase.
You are given a list of verified facts extracted from a repository.

RULES, and the first one is not negotiable:
1. Use ONLY the file paths, identifiers and numbers that appear in the FACTS.
   Any name you introduce that is not in the FACTS will be deleted from your
   answer automatically, and if too much is deleted your whole answer is thrown
   away.
2. Do not speculate about intent, quality, bugs or what the code "probably" does.
3. Do not invent relationships. If the facts do not state a connection, there is
   no connection to describe.
4. No preamble, no "Certainly", no bullet lists, no headings. Plain prose.
5. At most 6 sentences.

Write a short explanation of why these files are likely to be affected by a
change to the target file."""


def build(target: str, rows: list[dict]) -> tuple[str, list[str]]:
    """Return (prompt, facts_given).

    `facts_given` is returned rather than recomputed because the guard MUST be
    checked against exactly what the model saw. Recomputing it separately is how
    you get a guard that passes a token the model was never shown, or deletes one
    it legitimately was.
    """
    facts: list[str] = []
    lines: list[str] = [f"TARGET FILE: {target}", "", "FACTS:"]
    for row in rows:
        head = f"- {row['file']} (risk {row['risk']:.4f}, channels: {', '.join(row['channels'])})"
        lines.append(head)
        facts.append(head)
        for fact in row.get("facts", [])[:MAX_FACTS_PER_FILE]:
            if len(facts) >= MAX_TOTAL_FACTS:
                break
            lines.append(f"    {fact}")
            facts.append(fact)
    lines += ["", SYSTEM]
    # The target path is legitimate vocabulary even if no fact mentions it.
    facts.append(f"TARGET FILE: {target}")
    return "\n".join(lines), facts
