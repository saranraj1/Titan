"""Optional narration layer. Off by default, outside the trust boundary.

Nothing in the analysis path imports this package, and there is a test that
asserts it. If `titan index`, `titan impact` or the Datalog engine ever needed
the narrator, the narrator would be load-bearing, and a hallucinating
load-bearing component is not a feature, it is a liability.

The direction of dependency is the whole safety argument:

    engine  ->  proof tree  ->  leaf facts  ->  [narrate]  ->  guard  ->  prose

Everything left of `narrate` works with the model uninstalled. Delete this
directory and Titan loses adjectives, not answers.
"""

from .backend import ModelUnavailable, NonLoopbackModel, generate, probe, resolve_url
from .guard import filter_text, vocabulary
from .prompt import build

__all__ = [
    "ModelUnavailable",
    "NonLoopbackModel",
    "build",
    "filter_text",
    "generate",
    "probe",
    "resolve_url",
    "vocabulary",
]
