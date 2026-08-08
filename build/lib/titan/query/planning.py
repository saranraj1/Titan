"""Change Planning Engine. Spec section 16.

Transforms an indexed hypothetical change simulation into a deterministic developer
change plan outlining:
- What should a developer inspect or update?
- In what specific order?
- Why (backed by static evidence)?

This module is strictly READ-ONLY and OFF-LINE. It consumes `SimulationResult` from
the simulation engine and performs zero source code modifications, patch generations,
or store writes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, TYPE_CHECKING

from .simulation import ChangeSpec, Simulator, SimulationResult

if TYPE_CHECKING:
    from .api import Titan


@dataclass
class PlannedAction:
    """A single deterministic action item in a change plan."""

    step: int
    file: str
    action_type: str  # "INSPECT_BOUNDARY", "INSPECT_DIRECT", "INSPECT_TRANSITIVE", "INSPECT_SERVER"
    description: str
    symbol: str | None = None
    line: int | None = None
    evidence: str | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "step": self.step,
            "file": self.file,
            "action_type": self.action_type,
            "description": self.description,
        }
        if self.symbol:
            out["symbol"] = self.symbol
        if self.line is not None:
            out["line"] = self.line
        if self.evidence:
            out["evidence"] = self.evidence
        return out


@dataclass
class ChangePlan:
    """Container for complete developer change plan."""

    change: ChangeSpec
    summary: str
    affected_files: list[str] = field(default_factory=list)
    ordered_actions: list[PlannedAction] = field(default_factory=list)
    validation_targets: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "change": self.change.to_dict(),
            "summary": self.summary,
            "affected_files": self.affected_files,
            "ordered_actions": [action.to_dict() for action in self.ordered_actions],
            "validation_targets": self.validation_targets,
            "evidence": self.evidence,
            "limitations": self.limitations,
        }


class Planner:
    """Read-only Developer Change Planning Engine."""

    def __init__(self, titan: Titan) -> None:
        self.titan = titan

    def plan(self, spec: ChangeSpec, why: bool = False) -> ChangePlan:
        """Derive a deterministic developer change plan from change simulation."""
        # 1. Delegate impact analysis to Simulation Engine
        sim = Simulator(self.titan)
        sim_res = sim.run(spec, why=True)

        # 2. Build summary
        summary = self._build_summary(spec)

        # 3. Derive ordered actions & affected files
        actions, affected_files, evidence_list = self._derive_actions(spec, sim_res)

        # 4. Identify validation targets
        validation_targets = self._derive_validation_targets(affected_files, sim_res)

        # 5. Document limitations
        limitations = [
            "Dynamic URL specifiers and runtime dispatch cannot be statically resolved.",
            "Plan is analysis-only and does not modify source files or generate code patches.",
        ]
        if sim_res.unresolved:
            limitations.append(
                f"{len(sim_res.unresolved)} dynamic relationship(s) detected that could not be statically verified."
            )

        return ChangePlan(
            change=spec,
            summary=summary,
            affected_files=sorted(affected_files),
            ordered_actions=actions,
            validation_targets=sorted(validation_targets),
            evidence=evidence_list,
            limitations=limitations,
        )

    def _build_summary(self, spec: ChangeSpec) -> str:
        ctype = spec.change_type
        if ctype == "file":
            return f"Plan for proposed modifications to file {spec.target_file}"
        elif ctype == "symbol":
            return f"Plan for proposed changes to symbol {spec.target_symbol}"
        elif ctype == "remove-symbol":
            return f"Plan for proposed removal of symbol {spec.target_symbol}"
        elif ctype == "remove-endpoint":
            return f"Plan for proposed removal of HTTP endpoint {spec.method} {spec.path}"
        elif ctype == "change-endpoint":
            return (
                f"Plan for proposed contract change of HTTP endpoint {spec.method} {spec.path} "
                f"to {spec.new_method} {spec.new_path or spec.path}"
            )
        return f"Plan for proposed change ({ctype})"

    def _derive_actions(
        self, spec: ChangeSpec, sim: SimulationResult
    ) -> tuple[list[PlannedAction], set[str], list[str]]:
        actions: list[PlannedAction] = []
        affected_files: set[str] = set()
        evidence_list: list[str] = []
        step_counter = 1

        # A. Boundary HTTP impacts (Highest Priority)
        for b in sim.boundary_impacts:
            caller_f = b["caller_file"]
            server_f = b["server_file"]
            affected_files.add(caller_f)
            affected_files.add(server_f)

            desc = f"Inspect HTTP client contract call in {caller_f} consuming {b['method']} {b['path']}"
            ev = f"httpcall({caller_f}, {b['method']}, {b['path']}, {b['caller_symbol']}, {b['caller_line']})"
            evidence_list.append(ev)

            actions.append(
                PlannedAction(
                    step=step_counter,
                    file=caller_f,
                    action_type="INSPECT_BOUNDARY",
                    description=desc,
                    symbol=b.get("caller_symbol"),
                    line=b.get("caller_line"),
                    evidence=ev,
                )
            )
            step_counter += 1

        # B. Direct static impacts
        for item in sim.direct_impacts:
            if item.classification == "BOUNDARY":
                continue  # already handled above
            affected_files.add(item.file)
            desc = f"Inspect direct caller/dependent symbol '{item.symbol or 'module'}' in {item.file}"
            ev = item.evidence or f"depends({item.file}, {spec.target_file or spec.target_symbol})"
            if ev not in evidence_list:
                evidence_list.append(ev)

            actions.append(
                PlannedAction(
                    step=step_counter,
                    file=item.file,
                    action_type="INSPECT_DIRECT",
                    description=desc,
                    symbol=item.symbol,
                    line=item.line,
                    evidence=ev,
                )
            )
            step_counter += 1

        # C. Transitive impacts ordered by distance
        sorted_trans = sorted(sim.transitive_impacts, key=lambda x: (x.distance, x.file))
        for item in sorted_trans:
            affected_files.add(item.file)
            desc = f"Inspect transitive consumer {item.file} (depends via {item.via})"
            ev = item.evidence or f"depends({item.file}, {item.via})"
            if ev not in evidence_list:
                evidence_list.append(ev)

            actions.append(
                PlannedAction(
                    step=step_counter,
                    file=item.file,
                    action_type="INSPECT_TRANSITIVE",
                    description=desc,
                    symbol=item.symbol,
                    line=item.line,
                    evidence=ev,
                )
            )
            step_counter += 1

        # D. Server endpoint route handler (Final Step if endpoint change)
        if spec.change_type in ("remove-endpoint", "change-endpoint"):
            for b in sim.boundary_impacts:
                server_f = b["server_file"]
                desc = f"Inspect/update server endpoint route handler definition in {server_f}"
                ev = f"endpoint({server_f}, {b['method']}, {b['path']}, {b.get('server_symbol')}, {b.get('server_line')})"
                if ev not in evidence_list:
                    evidence_list.append(ev)

                actions.append(
                    PlannedAction(
                        step=step_counter,
                        file=server_f,
                        action_type="INSPECT_SERVER",
                        description=desc,
                        symbol=b.get("server_symbol"),
                        line=b.get("server_line"),
                        evidence=ev,
                    )
                )
                step_counter += 1

        return actions, affected_files, evidence_list

    def _derive_validation_targets(
        self, affected_files: set[str], sim: SimulationResult
    ) -> list[str]:
        targets: set[str] = set()
        for f in affected_files:
            # Mark test files as primary validation targets
            low = f.lower()
            if "test" in low or "spec" in low:
                targets.add(f)

        if not targets:
            # If no test file is in affected files, select direct/boundary impact files
            for item in sim.direct_impacts:
                targets.add(item.file)
            for b in sim.boundary_impacts:
                targets.add(b["caller_file"])

        return sorted(targets)
