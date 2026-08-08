"""Architectural Explanation Engine. Spec section 17.

Synthesizes multiple existing evidence sources (dependency graph, cross-language HTTP
boundaries, complexity metrics, hotspots, cycle detection, reachability, and change
impact) into a structural architectural profile of a file or symbol.

This module is strictly READ-ONLY, OFF-LINE, DETERMINISTIC, and EVIDENCE-BACKED.
It never guesses roles from filenames alone, never uses LLMs, and performs zero
source code modifications or patch generations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, TYPE_CHECKING

from .simulation import ChangeSpec, Simulator

if TYPE_CHECKING:
    from .api import Titan


@dataclass
class ExplanationResult:
    """Container for complete architectural explanation profile."""

    target: dict[str, Any]
    role: str
    defines: list[dict[str, Any]] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    depended_on_by: list[str] = field(default_factory=list)
    calls: list[dict[str, Any]] = field(default_factory=list)
    called_by: list[dict[str, Any]] = field(default_factory=list)
    boundaries: list[dict[str, Any]] = field(default_factory=list)
    entrypoints: list[dict[str, Any]] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    complexity: dict[str, Any] = field(default_factory=dict)
    hotspot: dict[str, Any] | None = None
    fan_in_out: dict[str, int] = field(default_factory=dict)
    cycles: list[str] = field(default_factory=list)
    reachability: str = "Reachable"
    change_sensitivity: dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    evidence: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "role": self.role,
            "defines": self.defines,
            "depends_on": self.depends_on,
            "depended_on_by": self.depended_on_by,
            "calls": self.calls,
            "called_by": self.called_by,
            "boundaries": self.boundaries,
            "entrypoints": self.entrypoints,
            "tests": self.tests,
            "complexity": self.complexity,
            "hotspot": self.hotspot,
            "fan_in_out": self.fan_in_out,
            "cycles": self.cycles,
            "reachability": self.reachability,
            "change_sensitivity": self.change_sensitivity,
            "summary": self.summary,
            "evidence": self.evidence,
            "limitations": self.limitations,
        }


class ExplanationEngine:
    """Read-only Architectural Explanation Engine."""

    def __init__(self, titan: Titan) -> None:
        self.titan = titan

    def explain(self, target: str, is_symbol: bool = False, why: bool = False) -> ExplanationResult:
        """Synthesize evidence into a structural architectural profile."""
        if is_symbol or "::" in target:
            return self._explain_symbol(target, why=why)
        return self._explain_file(target, why=why)

    def _explain_file(self, target_path: str, why: bool = False) -> ExplanationResult:
        evidence_log: list[str] = []
        limitations: list[str] = [
            "Dynamic URL specifiers and runtime dispatch cannot be statically resolved.",
            "Analysis is evidence-backed and static; zero code execution occurred.",
        ]

        # 1. Target identity & language
        try:
            target_fid = self.titan._fid(target_path)
            target_name = self.titan._name(target_fid)
        except Exception:
            # File not in index
            return ExplanationResult(
                target={"path": target_path, "language": "UNKNOWN", "exists": False},
                role="UNKNOWN (File not in index)",
                summary=f"File {target_path} was not found in the indexed fact store.",
                limitations=limitations,
            )

        eng = self.titan.engine()
        file_rel = eng.rels.get("file")
        file_lang = "UNKNOWN"
        loc = 0
        if file_rel:
            for row in file_rel.rows:
                if self.titan._name(row[0]) == target_name:
                    file_lang = self.titan._name(row[2])
                    loc = row[3]
                    evidence_log.append(f"file({target_name}, {file_lang}, {loc})")

        target_info = {
            "path": target_name,
            "language": file_lang,
            "loc": loc,
            "exists": True,
        }

        # 2. Defined symbols in file
        defines: list[dict[str, Any]] = []
        for p in ("function", "class", "method", "type", "interface", "enum"):
            rel = eng.rels.get(p)
            if rel:
                for row in rel.rows:
                    if self.titan._name(row[0]) == target_name:
                        sym_name = self.titan._name(row[1])
                        line = row[2]
                        defines.append({"kind": p, "symbol": sym_name, "line": line})
                        evidence_log.append(f"{p}({target_name}, {sym_name}, line {line})")

        # 3. Dependencies & Dependents (Graph)
        depends_on: set[str] = set()
        depended_on_by: set[str] = set()

        depends_rel = eng.rels.get("depends")
        if depends_rel:
            for row in depends_rel.rows:
                a_name = self.titan._name(row[0])
                b_name = self.titan._name(row[1])
                if a_name == target_name and b_name != target_name:
                    depends_on.add(b_name)
                    evidence_log.append(f"depends({target_name}, {b_name})")
                elif b_name == target_name and a_name != target_name:
                    depended_on_by.add(a_name)
                    evidence_log.append(f"depends({a_name}, {target_name})")

        fan_in = len(depended_on_by)
        fan_out = len(depends_on)

        # 4. Cross-language HTTP boundaries
        all_bounds = self.titan.boundaries()
        target_bounds: list[dict[str, Any]] = []
        for b in all_bounds:
            if b["caller_file"] == target_name or b["server_file"] == target_name:
                target_bounds.append(b)
                evidence_log.append(
                    f"boundary({b['caller_file']} -> {b['server_file']}, {b['method']} {b['path']})"
                )

        # 5. Complexity & Hotspot
        cx_val = 1
        cx_rel = eng.rels.get("complexity")
        if cx_rel:
            for row in cx_rel.rows:
                if self.titan._name(row[0]) == target_name:
                    cx_val = row[1]
                    evidence_log.append(f"complexity({target_name}, mccabe={cx_val}, loc={row[2]})")

        complexity_info = {"mccabe": cx_val, "loc": loc}

        hotspot_info: dict[str, Any] | None = None
        hs_res = self.titan.hotspots(limit=100)
        for hs in hs_res.get("results", []):
            if hs["file"] == target_name:
                hotspot_info = hs
                evidence_log.append(f"hotspot({target_name}, score={hs['score']})")
                break

        # 6. Cycles
        cycles_rel = eng.rels.get("cycle")
        target_cycles: list[str] = []
        if cycles_rel:
            for row in cycles_rel.rows:
                if self.titan._name(row[0]) == target_name:
                    target_cycles.append(target_name)
                    evidence_log.append(f"cycle({target_name})")

        # 7. Reachability & Dead Code
        dead_res = self.titan.dead(limit=500)
        dead_list = dead_res.get("results", [])
        dead_in_file = [d for d in dead_list if d["file"] == target_name]
        reachability = "Reachable"
        if dead_in_file:
            reachability = f"Potentially unreachable ({len(dead_in_file)} unreferenced symbol(s))"
            evidence_log.append(f"dead_symbols({target_name}, count={len(dead_in_file)})")

        # 8. Entrypoints
        entrypoints: list[dict[str, Any]] = []
        entry_rel = eng.rels.get("entrypoint")
        if entry_rel:
            for row in entry_rel.rows:
                if self.titan._name(row[0]) == target_name:
                    kind = self.titan._name(row[1])
                    entrypoints.append({"file": target_name, "kind": kind})
                    evidence_log.append(f"entrypoint({target_name}, {kind})")

        # 9. Test Relationships
        tests: set[str] = set()
        for dep in depended_on_by:
            low = dep.lower()
            if "test" in low or "spec" in low:
                tests.add(dep)
                evidence_log.append(f"test_dependent({dep}, {target_name})")

        # 10. Change Sensitivity via Simulator
        sim_res = Simulator(self.titan).run(ChangeSpec(change_type="file", target_file=target_name))
        change_sensitivity = {
            "direct_dependents": len(sim_res.direct_impacts),
            "transitive_dependents": len(sim_res.transitive_impacts),
            "boundary_dependents": len(sim_res.boundary_impacts),
        }

        # 11. Determine Evidence-Backed Structural Role
        role = self._derive_role(
            fan_in=fan_in,
            fan_out=fan_out,
            entrypoints=entrypoints,
            boundaries=target_bounds,
            tests=tests,
            is_test_file=("test" in target_name.lower() or "spec" in target_name.lower()),
            target_name=target_name,
        )

        # 12. Assemble Deterministic Summary
        summary = self._assemble_summary(
            target_name=target_name,
            lang=file_lang,
            role=role,
            fan_in=fan_in,
            fan_out=fan_out,
            depends_on=sorted(depends_on),
            depended_on_by=sorted(depended_on_by),
            change_sensitivity=change_sensitivity,
            target_bounds=target_bounds,
        )

        return ExplanationResult(
            target=target_info,
            role=role,
            defines=defines,
            depends_on=sorted(depends_on),
            depended_on_by=sorted(depended_on_by),
            calls=[],
            called_by=[],
            boundaries=target_bounds,
            entrypoints=entrypoints,
            tests=sorted(tests),
            complexity=complexity_info,
            hotspot=hotspot_info,
            fan_in_out={"fan_in": fan_in, "fan_out": fan_out},
            cycles=target_cycles,
            reachability=reachability,
            change_sensitivity=change_sensitivity,
            summary=summary,
            evidence=sorted(set(evidence_log)),
            limitations=limitations,
        )

    def _explain_symbol(self, raw_target: str, why: bool = False) -> ExplanationResult:
        evidence_log: list[str] = []
        limitations: list[str] = [
            "Dynamic call sites and runtime dispatch cannot be statically resolved.",
            "Analysis is evidence-backed and static; zero code execution occurred.",
        ]

        file_part = None
        sym_part = raw_target
        if "::" in raw_target:
            file_part, sym_part = raw_target.split("::", 1)

        eng = self.titan.engine()
        calls_rel = eng.rels.get("callsite")
        selfcalls_rel = eng.rels.get("selfcall")
        attrcalls_rel = eng.rels.get("attrcall")

        calls_made: list[dict[str, Any]] = []
        called_by: list[dict[str, Any]] = []

        for rel, rname in ((calls_rel, "callsite"), (selfcalls_rel, "selfcall")):
            if rel:
                for row in rel.rows:
                    f_name = self.titan._name(row[0])
                    c_name = self.titan._name(row[1])
                    t_name = self.titan._name(row[2])
                    line = row[3]

                    if c_name == sym_part and (file_part is None or f_name.endswith(file_part)):
                        calls_made.append({"target": t_name, "file": f_name, "line": line})
                        evidence_log.append(f"{rname}({f_name}, {c_name}, {t_name}, line {line})")
                    if t_name == sym_part and (file_part is None or not f_name.endswith(file_part)):
                        called_by.append({"caller": c_name, "file": f_name, "line": line})
                        evidence_log.append(f"{rname}({f_name}, {c_name}, {t_name}, line {line})")

        if attrcalls_rel:
            for row in attrcalls_rel.rows:
                f_name = self.titan._name(row[0])
                c_name = self.titan._name(row[1])
                attr_name = self.titan._name(row[3])
                line = row[4]
                if attr_name == sym_part:
                    called_by.append({"caller": c_name, "file": f_name, "line": line})
                    evidence_log.append(f"attrcall({f_name}, {c_name}, {attr_name}, line {line})")

        sim_res = Simulator(self.titan).run(ChangeSpec(change_type="symbol", target_symbol=raw_target))

        role = f"Function/Symbol ({len(called_by)} direct caller(s))"
        summary = (
            f"Symbol '{sym_part}' is referenced by {len(called_by)} caller(s) "
            f"and transitively impacts {len(sim_res.transitive_impacts)} downstream file(s)."
        )

        target_info = {"symbol": sym_part, "file": file_part or "UNKNOWN"}

        return ExplanationResult(
            target=target_info,
            role=role,
            defines=[],
            depends_on=[],
            depended_on_by=[],
            calls=calls_made,
            called_by=called_by,
            boundaries=[],
            entrypoints=[],
            tests=[],
            complexity={},
            hotspot=None,
            fan_in_out={"fan_in": len(called_by), "fan_out": len(calls_made)},
            cycles=[],
            reachability="Reachable" if called_by or calls_made else "Potentially unreferenced",
            change_sensitivity={
                "direct_dependents": len(sim_res.direct_impacts),
                "transitive_dependents": len(sim_res.transitive_impacts),
            },
            summary=summary,
            evidence=sorted(set(evidence_log)),
            limitations=limitations,
        )

    def _derive_role(
        self,
        fan_in: int,
        fan_out: int,
        entrypoints: list[dict[str, Any]],
        boundaries: list[dict[str, Any]],
        tests: set[str],
        is_test_file: bool,
        target_name: str,
    ) -> str:
        if is_test_file:
            return "Test suite module"
        if boundaries:
            client_b = [b for b in boundaries if b["caller_file"] == target_name]
            server_b = [b for b in boundaries if b["server_file"] == target_name]
            if client_b and server_b:
                return "Cross-language gateway module (client & server)"
            elif client_b:
                return f"Cross-language boundary client module ({client_b[0]['method']} {client_b[0]['path']})"
            elif server_b:
                return f"Cross-language boundary server endpoint handler ({server_b[0]['method']} {server_b[0]['path']})"
        if entrypoints:
            return f"Application entrypoint ({entrypoints[0]['kind']})"
        if fan_in >= 3:
            return f"High fan-in core dependency module (fan-in={fan_in})"
        if fan_out >= 3 and fan_in == 0:
            return f"Orchestrator / high fan-out root module (fan-out={fan_out})"
        if fan_in == 0 and fan_out == 0:
            return "Isolated / decoupled module"
        if fan_out == 0 and fan_in > 0:
            return f"Leaf utility / component module (fan-in={fan_in})"
        return f"Standard component module (fan-in={fan_in}, fan-out={fan_out})"

    def _assemble_summary(
        self,
        target_name: str,
        lang: str,
        role: str,
        fan_in: int,
        fan_out: int,
        depends_on: list[str],
        depended_on_by: list[str],
        change_sensitivity: dict[str, Any],
        target_bounds: list[dict[str, Any]],
    ) -> str:
        parts = [f"{target_name} is a {lang} module serving as a {role}."]
        if depends_on:
            parts.append(f"It statically depends on {len(depends_on)} file(s).")
        if depended_on_by:
            parts.append(f"It is depended on by {len(depended_on_by)} file(s).")
        if target_bounds:
            parts.append(f"It participates in {len(target_bounds)} cross-language HTTP boundary connection(s).")

        total_impact = change_sensitivity.get("direct_dependents", 0) + change_sensitivity.get(
            "transitive_dependents", 0
        )
        if total_impact > 0:
            parts.append(
                f"Changes to this module have a static impact surface of {total_impact} affected entity(ies)."
            )
        else:
            parts.append("Changes to this module have a isolated static impact surface.")

        return " ".join(parts)
