"""Change Simulation & Predictive Impact Analysis Engine. Spec section 15.

Answers: "If this specific change happens, what parts of the repository could be affected, and why?"

This module is strictly READ-ONLY and OFF-LINE. It performs in-memory analysis over
Titan's indexed fact ledger, Datalog engine, and cross-language HTTP evidence graph.
It NEVER modifies source code, applies patches, or mutates store state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from .api import Titan


@dataclass(frozen=True)
class ChangeSpec:
    """Immutable specification of a hypothetical code change."""

    change_type: str  # "file", "symbol", "remove-symbol", "remove-endpoint", "change-endpoint"
    target_file: str | None = None
    target_symbol: str | None = None
    method: str | None = None
    path: str | None = None
    new_method: str | None = None
    new_path: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"type": self.change_type}
        if self.target_file:
            d["file"] = self.target_file
        if self.target_symbol:
            d["symbol"] = self.target_symbol
        if self.method:
            d["method"] = self.method
        if self.path:
            d["path"] = self.path
        if self.new_method:
            d["new_method"] = self.new_method
        if self.new_path:
            d["new_path"] = self.new_path
        return d


@dataclass
class ImpactItem:
    """A single predicted impact with retained evidence and provenance."""

    file: str
    symbol: str | None = None
    line: int | None = None
    classification: str = "DIRECT"  # "DIRECT", "TRANSITIVE", "BOUNDARY"
    channel: str = "static"  # "static", "http", "import", "call"
    via: str | None = None
    distance: int = 1
    evidence: str | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "file": self.file,
            "classification": self.classification,
            "channel": self.channel,
            "distance": self.distance,
        }
        if self.symbol:
            out["symbol"] = self.symbol
        if self.line is not None:
            out["line"] = self.line
        if self.via:
            out["via"] = self.via
        if self.evidence:
            out["evidence"] = self.evidence
        return out


@dataclass
class SimulationResult:
    """Container for complete simulation analysis."""

    change: ChangeSpec
    direct_impacts: list[ImpactItem] = field(default_factory=list)
    transitive_impacts: list[ImpactItem] = field(default_factory=list)
    boundary_impacts: list[dict[str, Any]] = field(default_factory=list)
    unresolved: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "change": self.change.to_dict(),
            "direct_impacts": [item.to_dict() for item in self.direct_impacts],
            "transitive_impacts": [item.to_dict() for item in self.transitive_impacts],
            "boundary_impacts": self.boundary_impacts,
            "unresolved": self.unresolved,
            "total_affected": len(self.direct_impacts) + len(self.transitive_impacts),
        }


class Simulator:
    """Read-only Change Simulation Engine."""

    def __init__(self, titan: Titan) -> None:
        self.titan = titan

    def run(self, spec: ChangeSpec, why: bool = False) -> SimulationResult:
        """Run change simulation deterministically from indexed facts."""
        if spec.change_type == "file":
            return self._simulate_file(spec)
        elif spec.change_type == "symbol":
            return self._simulate_symbol(spec)
        elif spec.change_type == "remove-symbol":
            return self._simulate_remove_symbol(spec)
        elif spec.change_type == "remove-endpoint":
            return self._simulate_remove_endpoint(spec)
        elif spec.change_type == "change-endpoint":
            return self._simulate_change_endpoint(spec)
        else:
            return SimulationResult(change=spec)

    def _simulate_file(self, spec: ChangeSpec) -> SimulationResult:
        res = SimulationResult(change=spec)
        target = spec.target_file
        if not target:
            return res

        try:
            target_fid = self.titan._fid(target)
            target_name = self.titan._name(target_fid)
        except Exception:
            # File not in index
            return res

        eng = self.titan.engine()
        depends_rel = eng.rels.get("depends")
        depends_edges = (
            {(self.titan._name(a), self.titan._name(b)) for a, b in depends_rel.rows}
            if depends_rel
            else set()
        )

        # Direct static dependents (files A that depend on target_name)
        direct_files = {a for a, b in depends_edges if b == target_name and a != target_name}

        # Cross-language HTTP boundaries
        all_bounds = self.titan.boundaries()
        http_direct = set()
        for b in all_bounds:
            if b["server_file"] == target_name:
                http_direct.add(b["caller_file"])
                res.boundary_impacts.append(b)
                res.direct_impacts.append(
                    ImpactItem(
                        file=b["caller_file"],
                        symbol=b["caller_symbol"],
                        line=b["caller_line"],
                        classification="BOUNDARY",
                        channel="http",
                        distance=1,
                        evidence=f"httpcall({b['caller_file']}, {b['method']}, {b['path']}, {b['caller_symbol']}, {b['caller_line']})",
                    )
                )

        for df in sorted(direct_files):
            if df not in http_direct:
                res.direct_impacts.append(
                    ImpactItem(
                        file=df,
                        classification="DIRECT",
                        channel="static",
                        distance=1,
                        evidence=f"depends({df}, {target_name})",
                    )
                )

        # Transitive propagation using BFS
        visited = {target_name} | direct_files | http_direct
        queue = [(f, 2, f) for f in sorted(direct_files | http_direct)]
        
        # Build adjacency graph (child depends on parent)
        adj: dict[str, list[str]] = {}
        for a, b in depends_edges:
            adj.setdefault(b, []).append(a)

        while queue:
            curr, dist, parent = queue.pop(0)
            for child in adj.get(curr, []):
                if child not in visited:
                    visited.add(child)
                    res.transitive_impacts.append(
                        ImpactItem(
                            file=child,
                            classification="TRANSITIVE",
                            channel="static",
                            via=curr,
                            distance=dist,
                            evidence=f"depends({child}, {curr})",
                        )
                    )
                    queue.append((child, dist + 1, child))

        return res

    def _simulate_symbol(self, spec: ChangeSpec) -> SimulationResult:
        res = SimulationResult(change=spec)
        raw_target = spec.target_symbol or spec.target_file
        if not raw_target:
            return res

        # Format may be "path/file.py::symbol_name" or "symbol_name"
        file_part = spec.target_file
        sym_part = raw_target
        if "::" in raw_target:
            file_part, sym_part = raw_target.split("::", 1)

        eng = self.titan.engine()
        calls_rel = eng.rels.get("callsite")
        selfcalls_rel = eng.rels.get("selfcall")
        attrcalls_rel = eng.rels.get("attrcall")

        # Find direct callers / references to symbol
        direct_callers: list[tuple[str, str, int]] = []  # (file, caller_symbol, line)

        for rel in (calls_rel, selfcalls_rel):
            if rel:
                for row in rel.rows:
                    # f, caller, target, line
                    f_name = self.titan._name(row[0])
                    c_name = self.titan._name(row[1])
                    t_name = self.titan._name(row[2])
                    line = row[3]
                    if t_name == sym_part or (file_part and f_name.endswith(file_part) and t_name == sym_part):
                        if (file_part is None) or not f_name.endswith(file_part):
                            direct_callers.append((f_name, c_name, line))

        if attrcalls_rel:
            for row in attrcalls_rel.rows:
                # f, caller, base, attr, line
                f_name = self.titan._name(row[0])
                c_name = self.titan._name(row[1])
                attr_name = self.titan._name(row[3])
                line = row[4]
                if attr_name == sym_part:
                    direct_callers.append((f_name, c_name, line))

        seen_direct = set()
        for f_name, c_name, line in direct_callers:
            key = (f_name, c_name, line)
            if key not in seen_direct:
                seen_direct.add(key)
                res.direct_impacts.append(
                    ImpactItem(
                        file=f_name,
                        symbol=c_name,
                        line=line,
                        classification="DIRECT",
                        channel="call",
                        distance=1,
                        evidence=f"callsite({f_name}, {c_name}, {sym_part}, {line})",
                    )
                )

        # Transitive propagation from caller files
        depends_rel = eng.rels.get("depends")
        depends_edges = (
            {(self.titan._name(a), self.titan._name(b)) for a, b in depends_rel.rows}
            if depends_rel
            else set()
        )
        adj: dict[str, list[str]] = {}
        for a, b in depends_edges:
            adj.setdefault(b, []).append(a)

        direct_files = {f for f, _, _ in direct_callers}
        visited = set(direct_files)
        if file_part:
            visited.add(file_part)

        queue = [(f, 2, f) for f in sorted(direct_files)]
        while queue:
            curr, dist, parent = queue.pop(0)
            for child in adj.get(curr, []):
                if child not in visited:
                    visited.add(child)
                    res.transitive_impacts.append(
                        ImpactItem(
                            file=child,
                            classification="TRANSITIVE",
                            channel="static",
                            via=curr,
                            distance=dist,
                            evidence=f"depends({child}, {curr})",
                        )
                    )
                    queue.append((child, dist + 1, child))

        return res

    def _simulate_remove_symbol(self, spec: ChangeSpec) -> SimulationResult:
        # Same structure as symbol change, but with broken-reference evidence
        res = self._simulate_symbol(spec)
        res.change = spec
        for item in res.direct_impacts:
            item.evidence = f"broken_reference({item.file}, {item.symbol}, line {item.line})"
        return res

    def _simulate_remove_endpoint(self, spec: ChangeSpec) -> SimulationResult:
        res = SimulationResult(change=spec)
        method = (spec.method or "").upper()
        path = spec.path or ""
        if not method or not path:
            return res

        all_bounds = self.titan.boundaries()
        matching_bounds = [
            b for b in all_bounds if b["method"] == method and b["path"] == path
        ]

        if not matching_bounds:
            # Check for dynamic calls/endpoints affected
            entries = self.titan.ledger.current_entries()
            if entries:
                facts = self.titan.ledger.facts_for(entries)
                unres = facts.get("unresolved", [])
                for f, text_id, line, reason_id in unres:
                    text = self.titan._name(text_id)
                    if "http" in text:
                        res.unresolved.append(
                            {
                                "file": self.titan._name(f),
                                "line": line,
                                "reason": self.titan._name(reason_id),
                                "text": text,
                            }
                        )
            return res

        res.boundary_impacts = matching_bounds
        direct_files = set()

        for b in matching_bounds:
            direct_files.add(b["caller_file"])
            res.direct_impacts.append(
                ImpactItem(
                    file=b["caller_file"],
                    symbol=b["caller_symbol"],
                    line=b["caller_line"],
                    classification="BOUNDARY",
                    channel="http",
                    distance=1,
                    evidence=f"httpcall({b['caller_file']}, {b['method']}, {b['path']}, {b['caller_symbol']}, {b['caller_line']})",
                )
            )

        # Transitive propagation from client files
        eng = self.titan.engine()
        depends_rel = eng.rels.get("depends")
        depends_edges = (
            {(self.titan._name(a), self.titan._name(b)) for a, b in depends_rel.rows}
            if depends_rel
            else set()
        )
        adj: dict[str, list[str]] = {}
        for a, b in depends_edges:
            adj.setdefault(b, []).append(a)

        visited = set(direct_files)
        queue = [(f, 2, f) for f in sorted(direct_files)]
        while queue:
            curr, dist, parent = queue.pop(0)
            for child in adj.get(curr, []):
                if child not in visited:
                    visited.add(child)
                    res.transitive_impacts.append(
                        ImpactItem(
                            file=child,
                            classification="TRANSITIVE",
                            channel="static",
                            via=curr,
                            distance=dist,
                            evidence=f"depends({child}, {curr})",
                        )
                    )
                    queue.append((child, dist + 1, child))

        return res

    def _simulate_change_endpoint(self, spec: ChangeSpec) -> SimulationResult:
        res = SimulationResult(change=spec)
        old_m = (spec.method or "").upper()
        old_p = spec.path or ""
        new_m = (spec.new_method or "").upper()
        new_p = spec.new_path or old_p

        if not old_m or not old_p:
            return res

        all_bounds = self.titan.boundaries()
        matching_bounds = [
            b for b in all_bounds if b["method"] == old_m and b["path"] == old_p
        ]

        if not matching_bounds:
            return res

        res.boundary_impacts = matching_bounds
        direct_files = set()

        for b in matching_bounds:
            direct_files.add(b["caller_file"])
            res.direct_impacts.append(
                ImpactItem(
                    file=b["caller_file"],
                    symbol=b["caller_symbol"],
                    line=b["caller_line"],
                    classification="BOUNDARY",
                    channel="http",
                    distance=1,
                    evidence=f"incompatible_method_call({b['caller_file']}, current={old_m} {old_p}, proposed={new_m} {new_p})",
                )
            )

        # Transitive propagation
        eng = self.titan.engine()
        depends_rel = eng.rels.get("depends")
        depends_edges = (
            {(self.titan._name(a), self.titan._name(b)) for a, b in depends_rel.rows}
            if depends_rel
            else set()
        )
        adj: dict[str, list[str]] = {}
        for a, b in depends_edges:
            adj.setdefault(b, []).append(a)

        visited = set(direct_files)
        queue = [(f, 2, f) for f in sorted(direct_files)]
        while queue:
            curr, dist, parent = queue.pop(0)
            for child in adj.get(curr, []):
                if child not in visited:
                    visited.add(child)
                    res.transitive_impacts.append(
                        ImpactItem(
                            file=child,
                            classification="TRANSITIVE",
                            channel="static",
                            via=curr,
                            distance=dist,
                            evidence=f"depends({child}, {curr})",
                        )
                    )
                    queue.append((child, dist + 1, child))

        return res
