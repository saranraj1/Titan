"""Generic Agent Adapter Protocol. Spec & Protocol for AI Agent Systems.

Enables TITAN to be consumed by any AI agent (Claude Code, Cursor, Codex, Agent Squads)
via a strongly-typed, machine-readable JSON protocol.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from .. import __version__ as CORE_VERSION
from .base import TitanAdapter

AGENT_PROTOCOL_VERSION = "1.0.0"


@dataclass
class AgentAnalysisRequest:
    """Strongly-typed request model for agent TITAN analysis queries."""

    operation: Literal[
        "status",
        "analyze_change",
        "validate_change",
        "get_impact",
        "explain_symbol",
        "simulate_change",
        "get_graph",
        "get_hotspots",
        "get_dead_code",
    ]
    target: str | None = None
    ref: str | None = None
    staged: bool = False
    why: bool = True
    change_type: str = "file"
    target_symbol: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AgentAnalysisRequest:
        return cls(
            operation=data.get("operation", "status"),
            target=data.get("target"),
            ref=data.get("ref"),
            staged=data.get("staged", False),
            why=data.get("why", True),
            change_type=data.get("change_type", "file"),
            target_symbol=data.get("target_symbol"),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AgentAnalysisResponse:
    """Strongly-typed response model for agent TITAN analysis queries."""

    protocol_version: str
    core_version: str
    operation: str
    status: Literal["success", "error", "warning"]
    result: dict[str, Any]
    risk: str = "LOW"
    evidence: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)


class GenericAgentAdapter:
    """Generic Agent Protocol Dispatcher for AI Agents."""

    def __init__(self, repo_path: str) -> None:
        self.adapter = TitanAdapter(repo_path)

    def execute(self, request: AgentAnalysisRequest | dict[str, Any]) -> AgentAnalysisResponse:
        if isinstance(request, dict):
            request = AgentAnalysisRequest.from_dict(request)

        op = request.operation
        try:
            if op == "status":
                raw = self.adapter.get_status()
                return self._build_response(op, "success", raw, risk="LOW")

            elif op == "analyze_change":
                raw = self.adapter.analyze_diff(ref=request.ref, staged=request.staged, why=request.why)
                return self._build_response(
                    op,
                    "success",
                    raw,
                    risk=raw.get("risk", "LOW"),
                    evidence=raw.get("evidence", []),
                    limitations=raw.get("limitations", []),
                )

            elif op == "validate_change":
                raw = self.adapter.validate_changes(ref=request.ref, staged=request.staged, why=request.why)
                return self._build_response(
                    op,
                    "success",
                    raw,
                    risk=raw.get("risk", "LOW"),
                    evidence=raw.get("evidence", []),
                    limitations=raw.get("limitations", []),
                )

            elif op == "get_impact":
                if not request.target:
                    return self._build_error(op, "Target file or symbol is required for get_impact")
                raw = self.adapter.get_impact(request.target, why=request.why)
                return self._build_response(op, "success", raw, risk="LOW")

            elif op == "explain_symbol":
                if not request.target:
                    return self._build_error(op, "Target file or symbol is required for explain_symbol")
                raw = self.adapter.explain_symbol(request.target, why=request.why)
                return self._build_response(op, "success", raw, risk="LOW")

            elif op == "simulate_change":
                target_file = request.target if request.change_type in ("file", "remove-endpoint", "change-endpoint") else None
                target_symbol = request.target_symbol or (request.target if request.change_type in ("symbol", "remove-symbol") else None)
                raw = self.adapter.simulate_change(
                    change_type=request.change_type,
                    target_file=target_file,
                    target_symbol=target_symbol,
                )
                return self._build_response(op, "success", raw, risk="LOW")

            elif op == "get_graph":
                raw = self.adapter.get_graph()
                return self._build_response(op, "success", raw, risk="LOW")

            elif op == "get_hotspots":
                raw = self.adapter.get_hotspots()
                return self._build_response(op, "success", raw, risk="LOW")

            elif op == "get_dead_code":
                raw = self.adapter.get_dead_code()
                return self._build_response(op, "success", raw, risk="LOW")

            else:
                return self._build_error(op, f"Unsupported operation: {op}")

        except Exception as e:
            return self._build_error(op, str(e))

    def _build_response(
        self,
        op: str,
        status: Literal["success", "error", "warning"],
        result: dict[str, Any],
        risk: str = "LOW",
        evidence: list[str] | None = None,
        limitations: list[str] | None = None,
    ) -> AgentAnalysisResponse:
        default_limitations = [
            "TITAN static analysis is strictly read-only and off-line.",
            "Dynamic runtime dispatch requires manual review.",
        ]
        return AgentAnalysisResponse(
            protocol_version=AGENT_PROTOCOL_VERSION,
            core_version=CORE_VERSION,
            operation=op,
            status=status,
            result=result,
            risk=risk,
            evidence=evidence or [],
            limitations=limitations or default_limitations,
        )

    def _build_error(self, op: str, message: str) -> AgentAnalysisResponse:
        return AgentAnalysisResponse(
            protocol_version=AGENT_PROTOCOL_VERSION,
            core_version=CORE_VERSION,
            operation=op,
            status="error",
            result={},
            risk="UNKNOWN",
            error_message=message,
        )
