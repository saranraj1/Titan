"""Validation Intelligence Engine (`titan validate`). Spec Section 18.

Answers:
"Given the actual code changes and Titan's dependency/evidence graph, what should I validate before merging?"

This module is strictly READ-ONLY and OFF-LINE.
It composes Titan's DiffAnalyzer, Simulator, Planner, ExplanationEngine, and graph APIs
to produce evidence-backed validation target recommendations.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from .api import Titan
    from .diff import ChangeReport


@dataclass(frozen=True)
class ValidationTargetItem:
    path: str
    priority: str  # "HIGH", "MEDIUM", "LOW"
    category: str  # "MUST_CHECK", "SHOULD_CHECK", "ARCHITECTURAL_CHECK", "REGRESSION_CHECK", "WARNING"
    reason: str
    evidence: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "priority": self.priority,
            "category": self.category,
            "reason": self.reason,
            "evidence": self.evidence,
        }


@dataclass
class ValidationReport:
    source: str
    risk: str
    changed_files: list[str] = field(default_factory=list)
    affected_files: list[str] = field(default_factory=list)
    targets: list[ValidationTargetItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "risk": self.risk,
            "changed_files": self.changed_files,
            "affected_files": self.affected_files,
            "targets": [t.to_dict() for t in self.targets],
            "warnings": self.warnings,
            "evidence": self.evidence,
            "limitations": self.limitations,
        }


class ValidationAnalyzer:
    def __init__(self, titan: "Titan") -> None:
        self.titan = titan

    def analyze(self, ref: str | None = None, staged: bool = False, why: bool = False) -> ValidationReport:
        from .diff import DiffAnalyzer

        diff_analyzer = DiffAnalyzer(self.titan)
        change_report = diff_analyzer.analyze(ref=ref, staged=staged, why=True)

        targets: list[ValidationTargetItem] = []
        warnings: list[str] = []
        evidence_items: list[str] = list(change_report.evidence)
        affected_files: set[str] = set()

        changed_paths = [f.path for f in change_report.changed_files]

        # Rule 1: Direct Changed Files (MUST_CHECK)
        for cf in change_report.changed_files:
            if cf.status == "DELETED":
                targets.append(
                    ValidationTargetItem(
                        path=cf.path,
                        priority="HIGH",
                        category="MUST_CHECK",
                        reason="Source file was deleted",
                        evidence=[f"file_deleted({cf.path})"],
                    )
                )
            else:
                targets.append(
                    ValidationTargetItem(
                        path=cf.path,
                        priority="HIGH",
                        category="MUST_CHECK",
                        reason="Direct changed source file",
                        evidence=[f"changed_file({cf.path})"],
                    )
                )

        # Rule 4: Cross-Language Boundary Changes (ARCHITECTURAL_CHECK)
        for boundary_impact in change_report.cross_language_impacts:
            caller = boundary_impact.get("caller_file")
            server = boundary_impact.get("server_file")
            method = boundary_impact.get("method", "HTTP")
            path = boundary_impact.get("path", "")

            boundary_ev = f"boundary({caller} -> {server}:{method} {path})"
            if boundary_ev not in evidence_items:
                evidence_items.append(boundary_ev)

            targets.append(
                ValidationTargetItem(
                    path=f"{method} {path} ({server} -> {caller})" if server and caller else f"{method} {path}",
                    priority="HIGH",
                    category="ARCHITECTURAL_CHECK",
                    reason="Cross-language HTTP boundary contract affected",
                    evidence=[boundary_ev],
                )
            )
            if caller and caller not in changed_paths:
                affected_files.add(caller)
                targets.append(
                    ValidationTargetItem(
                        path=caller,
                        priority="HIGH",
                        category="MUST_CHECK",
                        reason="Direct HTTP boundary consumer",
                        evidence=[boundary_ev],
                    )
                )

        # Rule 2 & 5: Direct Dependents & Removed Exported Symbols
        for imp in change_report.impacted_files:
            f_path = imp.get("file")
            cls = imp.get("classification", "DIRECT")
            via = imp.get("via", "")
            if not f_path or f_path in changed_paths:
                continue

            affected_files.add(f_path)
            dep_ev = f"depends({f_path}, {via})" if via else f"depends({f_path})"
            if dep_ev not in evidence_items:
                evidence_items.append(dep_ev)

            is_removed_export = False
            for cs in change_report.changed_symbols:
                if cs.status == "REMOVED" and (cs.kind in ("export", "function", "class") or (via and cs.name in via)):
                    is_removed_export = True
                    break

            if is_removed_export or cls == "DIRECT":
                targets.append(
                    ValidationTargetItem(
                        path=f_path,
                        priority="HIGH",
                        category="MUST_CHECK",
                        reason=f"Direct dependent of changed symbol ({via})" if via else "Direct dependent",
                        evidence=[dep_ev],
                    )
                )
            else:
                targets.append(
                    ValidationTargetItem(
                        path=f_path,
                        priority="MEDIUM",
                        category="SHOULD_CHECK",
                        reason=f"Transitive consumer ({via})" if via else "Transitive consumer",
                        evidence=[dep_ev],
                    )
                )

        # Rule 6: Hotspot / Fan-In Intelligence
        try:
            hotspots_res = self.titan.hotspots(limit=20)
            hotspot_files = {h.get("file"): h.get("fan_in", 0) for h in hotspots_res.get("results", []) if isinstance(h, dict)}
            for cf_path in changed_paths:
                fan_in = hotspot_files.get(cf_path, 0)
                if fan_in >= 3:
                    hs_ev = f"hotspot({cf_path}, fan_in={fan_in})"
                    if hs_ev not in evidence_items:
                        evidence_items.append(hs_ev)
                    for i, t_item in enumerate(targets):
                        if t_item.path == cf_path:
                            targets[i] = ValidationTargetItem(
                                path=t_item.path,
                                priority="HIGH",
                                category="MUST_CHECK",
                                reason=f"{t_item.reason} (High fan-in file: {fan_in})",
                                evidence=t_item.evidence + [hs_ev],
                            )
        except Exception:
            pass

        # Rule 7: Connected Test Discovery
        all_affected = set(changed_paths) | affected_files
        connected_tests = self._find_connected_tests(all_affected)
        for t_path, via_f in connected_tests:
            test_ev = f"connected_test({t_path} -> {via_f})"
            if test_ev not in evidence_items:
                evidence_items.append(test_ev)
            targets.append(
                ValidationTargetItem(
                    path=t_path,
                    priority="HIGH" if change_report.risk == "HIGH" else "MEDIUM",
                    category="REGRESSION_CHECK",
                    reason=f"Connected test target for {via_f}",
                    evidence=[test_ev],
                )
            )

        # Rule 8: Dynamic / Unknown Warnings
        for lim in change_report.limitations:
            if "Dynamic" in lim or "dynamic" in lim:
                warnings.append("Dynamic runtime dispatch or URL construction prevents complete static resolution.")

        # Deduplicate targets deterministically by (category, path)
        seen_targets: set[tuple[str, str]] = set()
        dedup_targets: list[ValidationTargetItem] = []
        for t_item in targets:
            key = (t_item.category, t_item.path)
            if key not in seen_targets:
                seen_targets.add(key)
                dedup_targets.append(t_item)

        limitations = [
            "Validation intelligence is static analysis-driven; runtime dynamic dispatch requires manual review.",
            "Titan does not execute application code or test runners directly.",
        ]

        return ValidationReport(
            source=change_report.source,
            risk=change_report.risk,
            changed_files=sorted(changed_paths),
            affected_files=sorted(list(affected_files)),
            targets=dedup_targets,
            warnings=sorted(list(set(warnings))),
            evidence=sorted(list(set(evidence_items))),
            limitations=limitations,
        )

    def _find_connected_tests(self, files: set[str]) -> list[tuple[str, str]]:
        connected: list[tuple[str, str]] = []
        test_patterns = ("test_", "_test.", ".test.", ".spec.")

        try:
            eng = self.titan.engine()
            dep_rel = eng.rels.get("depends")
            if dep_rel:
                for r in dep_rel.rows:
                    src_f = self.titan._name(r[0])
                    dst_f = self.titan._name(r[1])
                    if dst_f in files and any(pat in os.path.basename(src_f).lower() for pat in test_patterns):
                        if (src_f, dst_f) not in connected:
                            connected.append((src_f, dst_f))
        except Exception:
            pass

        repo_path = self.titan.repo
        for f in files:
            stem = Path(f).stem
            if not stem:
                continue
            for root, dirs, filenames in os.walk(repo_path):
                for d in (".git", "node_modules", "venv", ".venv", ".titan", "__pycache__", ".next", "dist", "build"):
                    if d in dirs:
                        dirs.remove(d)
                for fn in filenames:
                    fn_lower = fn.lower()
                    if any(pat in fn_lower for pat in test_patterns) and stem.lower() in fn_lower:
                        rel = Path(root, fn).relative_to(repo_path).as_posix()
                        if (rel, f) not in connected:
                            connected.append((rel, f))

        return connected
