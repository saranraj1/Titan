"""TITAN Ecosystem Adapters Package.

Consumes TITAN 1.0.0 Core public APIs and CLI contracts to expose stable,
machine-readable interfaces for IDEs, AI Agents, CI pipelines, and external tools.
"""

from .base import TitanAdapter, AdapterError, VersionMismatchError
from .protocol import GenericAgentAdapter, AgentAnalysisRequest, AgentAnalysisResponse

__all__ = [
    "TitanAdapter",
    "AdapterError",
    "VersionMismatchError",
    "GenericAgentAdapter",
    "AgentAnalysisRequest",
    "AgentAnalysisResponse",
]
