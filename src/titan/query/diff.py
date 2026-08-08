"""Git-Aware Change Intelligence Engine (`titan diff`). Spec Section 17.

Answers:
"Given the code that actually changed, what parts of the repository are potentially affected, why, and what should be validated?"

This module is strictly READ-ONLY and OFF-LINE.
It parses Git working-tree, staged, commit, or range diffs using machine-readable Git output,
maps changed line ranges to extracted symbols (via current index & in-memory old snapshot extraction),
and composes Titan's existing Impact, Simulation, Planning, and Explanation engines.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TYPE_CHECKING

from ..intern import ReadOnlyInterner
from ..datalog import provenance as prov
from ..extract import base
from .planning import Planner
from .simulation import ChangeSpec, Simulator

if TYPE_CHECKING:
    from .api import Titan


@dataclass(frozen=True)
class ChangedSymbol:
    name: str
    kind: str  # "function", "method", "class", "constant", "type", "export", "endpoint"
    status: str  # "ADDED", "REMOVED", "MODIFIED"
    file: str
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "name": self.name,
            "kind": self.kind,
            "status": self.status,
            "file": self.file,
        }
        if self.line is not None:
            out["line"] = self.line
        return out


@dataclass(frozen=True)
class ChangedFile:
    path: str
    status: str  # "ADDED", "MODIFIED", "DELETED", "RENAMED", "COPIED", "BINARY", "UNTRACKED"
    old_path: str | None = None
    added_lines: int = 0
    deleted_lines: int = 0
    hunks: list[tuple[int, int, int, int]] = field(default_factory=list)  # (old_start, old_len, new_start, new_len)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "path": self.path,
            "status": self.status,
            "added_lines": self.added_lines,
            "deleted_lines": self.deleted_lines,
        }
        if self.old_path:
            out["old_path"] = self.old_path
        return out


@dataclass
class ChangeReport:
    source: str  # "working-tree", "staged", "commit:<sha>", "range:<a..b>"
    base_ref: str | None = None
    target_ref: str | None = None
    changed_files: list[ChangedFile] = field(default_factory=list)
    changed_symbols: list[ChangedSymbol] = field(default_factory=list)
    impacted_files: list[dict[str, Any]] = field(default_factory=list)
    cross_language_impacts: list[dict[str, Any]] = field(default_factory=list)
    risk: str = "LOW"  # "LOW", "MEDIUM", "HIGH", "UNKNOWN"
    risk_reasons: list[str] = field(default_factory=list)
    validation_targets: list[str] = field(default_factory=list)
    untracked_files: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    stale_index_warning: str | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "source": self.source,
            "changed_files": [f.to_dict() for f in self.changed_files],
            "changed_symbols": [s.to_dict() for s in self.changed_symbols],
            "impacted_files": self.impacted_files,
            "cross_language_impacts": self.cross_language_impacts,
            "risk": self.risk,
            "risk_reasons": self.risk_reasons,
            "validation_targets": self.validation_targets,
            "untracked_files": self.untracked_files,
            "evidence": self.evidence,
            "limitations": self.limitations,
        }
        if self.base_ref:
            out["base_ref"] = self.base_ref
        if self.target_ref:
            out["target_ref"] = self.target_ref
        if self.stale_index_warning:
            out["stale_index_warning"] = self.stale_index_warning
        return out


class DiffAnalyzer:
    """Read-only Git-Aware Change Analyzer."""

    def __init__(self, titan: Titan) -> None:
        self.titan = titan
        self.repo = titan.repo

    def analyze(self, ref: str | None = None, staged: bool = False, why: bool = False) -> ChangeReport:
        # 1. Determine diff source and Git refs
        source_mode, base_ref, target_ref = self._resolve_diff_source(ref, staged)

        # 2. Check stale index metadata
        stale_warning = self._check_stale_index(source_mode)

        # 3. Extract changed files and diff hunks from Git
        changed_files, untracked_files = self._git_extract_changes(source_mode, base_ref, target_ref)

        if not changed_files and not untracked_files:
            return ChangeReport(
                source=source_mode,
                base_ref=base_ref,
                target_ref=target_ref,
                stale_index_warning=stale_warning,
            )

        # 4. Extract changed symbols (old vs new snapshot comparison)
        changed_symbols, endpoint_changes = self._extract_changed_symbols(changed_files, base_ref)

        # 5. Calculate downstream static impacts and cross-language boundaries
        impacted_files, cross_language, evidence_items, risk_factors = self._compute_impacts(
            changed_files, changed_symbols, endpoint_changes, why=True
        )

        # 6. Determine recommended validation targets via Planner
        validation_targets = self._compute_validation_targets(changed_files, impacted_files)

        # 7. Evaluate risk level deterministically
        risk_level, risk_reasons = self._classify_risk(changed_symbols, impacted_files, cross_language, risk_factors)

        # 8. Collect limitations
        limitations = [
            "Dynamic dispatch and runtime argument construction cannot be statically resolved.",
            "Untracked files are reported but not indexed until committed or indexed.",
        ]

        return ChangeReport(
            source=source_mode,
            base_ref=base_ref,
            target_ref=target_ref,
            changed_files=sorted(changed_files, key=lambda f: f.path),
            changed_symbols=sorted(changed_symbols, key=lambda s: (s.file, s.name)),
            impacted_files=impacted_files,
            cross_language_impacts=cross_language,
            risk=risk_level,
            risk_reasons=sorted(list(set(risk_reasons))),
            validation_targets=sorted(list(set(validation_targets))),
            untracked_files=sorted(untracked_files),
            evidence=sorted(list(set(evidence_items))),
            limitations=limitations,
            stale_index_warning=stale_warning,
        )

    def _resolve_diff_source(self, ref: str | None, staged: bool) -> tuple[str, str | None, str | None]:
        if staged:
            return "staged", "HEAD", None
        if not ref:
            return "working-tree", "HEAD", None
        if ".." in ref:
            parts = ref.split("..", 1)
            return f"range:{ref}", parts[0], parts[1]
        return f"commit:{ref}", f"{ref}~1", ref

    def _check_stale_index(self, source_mode: str) -> str | None:
        if not self.titan.ledger.man.get("current"):
            return "TITAN INDEX MISSING. Run 'titan index' to create index."
        # If working tree mode, check if any file mtime is newer than manifest timestamp
        if source_mode in ("working-tree", "staged"):
            try:
                manifest_mtime = (self.titan.root / "manifest.json").stat().st_mtime
                for root, _, files in os.walk(self.repo):
                    if ".git" in root or ".titan" in root:
                        continue
                    for f in files:
                        p = Path(root) / f
                        if p.stat().st_mtime > manifest_mtime + 2.0:
                            return "TITAN INDEX MAY BE STALE relative to working tree. Run 'titan index' to refresh."
            except Exception:
                pass
        return None

    def _run_git(self, args: list[str]) -> str:
        cmd = ["git", "-c", "core.quotePath=false", "-C", str(self.repo)] + args
        res = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=30)
        return res.stdout if res.returncode == 0 else ""

    def _git_extract_changes(
        self, source_mode: str, base_ref: str | None, target_ref: str | None
    ) -> tuple[list[ChangedFile], list[str]]:
        self.target_ref = target_ref
        changed_files: list[ChangedFile] = []
        untracked_files: list[str] = []

        # 1. Untracked files via git status --porcelain=v2
        status_raw = self._run_git(["status", "--porcelain=v2"])
        for line in status_raw.splitlines():
            if line.startswith("? "):
                path = line[2:].strip()
                if not path.startswith(".titan") and not path.startswith(".git"):
                    untracked_files.append(path)

        # 2. Diff invocation depending on mode
        diff_cmd = ["diff", "-U0", "--no-color"]
        if source_mode == "staged":
            diff_cmd.append("--cached")
        elif source_mode == "working-tree":
            diff_cmd.append("HEAD")
        elif source_mode.startswith("range:") or source_mode.startswith("commit:"):
            if base_ref and target_ref:
                diff_cmd.extend([base_ref, target_ref])
            elif base_ref:
                diff_cmd.append(base_ref)

        diff_raw = self._run_git(diff_cmd)
        changed_files = self._parse_unified_diff(diff_raw)
        return changed_files, untracked_files

    def _parse_unified_diff(self, diff_raw: str) -> list[ChangedFile]:
        files: list[ChangedFile] = []
        if not diff_raw.strip():
            return files

        file_blocks = re.split(r"^diff --git ", diff_raw, flags=re.MULTILINE)
        for block in file_blocks:
            if not block.strip():
                continue
            lines = block.splitlines()
            header = lines[0]
            m_paths = re.search(r"a/(.*?)\s+b/(.*)", header)
            old_p = m_paths.group(1) if m_paths else None
            new_p = m_paths.group(2) if m_paths else None

            status = "MODIFIED"
            is_binary = False
            added_lines = 0
            deleted_lines = 0
            hunks: list[tuple[int, int, int, int]] = []

            for line in lines[1:]:
                if line.startswith("new file mode"):
                    status = "ADDED"
                elif line.startswith("deleted file mode"):
                    status = "DELETED"
                elif line.startswith("similarity index"):
                    status = "RENAMED"
                elif line.startswith("Binary files"):
                    status = "BINARY"
                    is_binary = True
                elif line.startswith("@@"):
                    # @@ -old_start,old_len +new_start,new_len @@
                    m_hunk = re.search(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
                    if m_hunk:
                        o_start = int(m_hunk.group(1))
                        o_len = int(m_hunk.group(2)) if m_hunk.group(2) is not None else 1
                        n_start = int(m_hunk.group(3))
                        n_len = int(m_hunk.group(4)) if m_hunk.group(4) is not None else 1
                        hunks.append((o_start, o_len, n_start, n_len))
                        deleted_lines += o_len
                        added_lines += n_len

            path = new_p or old_p or "unknown"
            if path != "unknown" and not is_binary:
                files.append(
                    ChangedFile(
                        path=path,
                        status=status,
                        old_path=old_p if status == "RENAMED" else None,
                        added_lines=added_lines,
                        deleted_lines=deleted_lines,
                        hunks=hunks,
                    )
                )
            elif is_binary and path != "unknown":
                files.append(
                    ChangedFile(path=path, status="BINARY", added_lines=0, deleted_lines=0)
                )

        return files

    def _extract_changed_symbols(
        self, changed_files: list[ChangedFile], base_ref: str | None
    ) -> tuple[list[ChangedSymbol], list[dict[str, Any]]]:
        changed_symbols: list[ChangedSymbol] = []
        endpoint_changes: list[dict[str, Any]] = []

        for cf in changed_files:
            if cf.status == "BINARY":
                continue

            # Fetch old symbols by reading old content via git show
            old_syms = []
            if cf.status in ("MODIFIED", "DELETED", "RENAMED"):
                old_ref_target = base_ref or "HEAD"
                old_path_target = cf.old_path or cf.path
                old_raw = self._run_git(["show", f"{old_ref_target}:{old_path_target}"])
                if old_raw:
                    old_syms = self._in_memory_extract(old_raw, old_path_target)

            # Fetch new symbols from disk or git show
            new_syms = []
            if cf.status in ("MODIFIED", "ADDED", "RENAMED"):
                if getattr(self, "target_ref", None):
                    new_raw = self._run_git(["show", f"{self.target_ref}:{cf.path}"])
                    if new_raw:
                        new_syms = self._in_memory_extract(new_raw, cf.path)
                else:
                    file_p = self.repo / cf.path
                    if file_p.exists() and file_p.is_file():
                        try:
                            new_raw = file_p.read_text(encoding="utf-8", errors="replace")
                            new_syms = self._in_memory_extract(new_raw, cf.path)
                        except Exception:
                            new_syms = self._get_indexed_symbols(cf.path)
                    else:
                        new_syms = self._get_indexed_symbols(cf.path)

            old_map = {(s["name"], s["kind"]): s for s in old_syms}
            new_map = {(s["name"], s["kind"]): s for s in new_syms}

            # 1. REMOVED symbols (in old but not new)
            for (name, kind), s_old in old_map.items():
                if (name, kind) not in new_map:
                    changed_symbols.append(
                        ChangedSymbol(
                            name=name,
                            kind=kind,
                            status="REMOVED",
                            file=cf.path,
                            line=s_old.get("line"),
                        )
                    )
                    if kind == "endpoint":
                        endpoint_changes.append(
                            {"type": "remove", "name": name, "file": cf.path}
                        )

            # 2. ADDED symbols (in new but not old)
            for (name, kind), s_new in new_map.items():
                if (name, kind) not in old_map:
                    changed_symbols.append(
                        ChangedSymbol(
                            name=name,
                            kind=kind,
                            status="ADDED",
                            file=cf.path,
                            line=s_new.get("line"),
                        )
                    )

            # MODIFIED symbols (in both, hunk overlaps symbol line span)
            for (name, kind), s_new in new_map.items():
                if (name, kind) in old_map:
                    s_line = s_new.get("line", 0)
                    s_end = s_new.get("endline", s_line)
                    is_modified = any(
                        not (s_end < n_start or s_line > (n_start + max(0, n_len - 1)))
                        for _, _, n_start, n_len in cf.hunks
                    ) if cf.hunks else True
                    if is_modified:
                        changed_symbols.append(
                            ChangedSymbol(
                                name=name,
                                kind=kind,
                                status="MODIFIED",
                                file=cf.path,
                                line=s_line,
                            )
                        )

        return changed_symbols, endpoint_changes

    def _get_indexed_symbols(self, path: str) -> list[dict[str, Any]]:
        symbols: list[dict[str, Any]] = []
        try:
            facts = self.titan.ledger.facts_for(self.titan.ledger.current_entries())
            defines = facts.get("defines", [])
            interner = self.titan.ledger.interner
            fid = interner.get(path)
            if fid is None:
                return []

            for item in defines:
                if len(item) >= 4 and item[0] == fid:
                    sym_name = interner.resolve(item[1])
                    kind_name = interner.resolve(item[2])
                    line = item[3]
                    endline = item[4] if len(item) >= 5 else line
                    symbols.append({"name": sym_name, "kind": kind_name, "line": line, "endline": endline})
        except Exception:
            pass
        return symbols

    def _in_memory_extract(self, content: str, path: str) -> list[dict[str, Any]]:
        extractor = self.titan.registry.for_path(path)
        if not extractor:
            return []

        try:
            sink = base.FactSink()
            i = ReadOnlyInterner(self.titan.ledger.interner)
            loc = len(content.splitlines())
            facts = extractor.extract(content, path, i, loc)
            defines = facts.get("defines", [])
            symbols = []
            for item in defines:
                if len(item) >= 4:
                    sym_name = i.resolve(item[1])
                    kind_name = i.resolve(item[2])
                    line = item[3]
                    endline = item[4] if len(item) >= 5 else line
                    symbols.append({"name": sym_name, "kind": kind_name, "line": line, "endline": endline})
            return symbols
        except Exception:
            return []

    def _compute_impacts(
        self,
        changed_files: list[ChangedFile],
        changed_symbols: list[ChangedSymbol],
        endpoint_changes: list[dict[str, Any]],
        why: bool = False,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], list[str]]:
        impacted_files_map: dict[str, dict[str, Any]] = {}
        cross_language: list[dict[str, Any]] = []
        evidence_items: list[str] = []
        risk_factors: list[str] = []

        simulator = Simulator(self.titan)

        # 1. Process symbol changes via Simulator
        for sym in changed_symbols:
            if sym.status == "REMOVED":
                sim_res = simulator.run(ChangeSpec("remove-symbol", target_symbol=sym.name), why=why)
                risk_factors.append(f"Removed symbol: {sym.file}::{sym.name}")
            else:
                sim_res = simulator.run(
                    ChangeSpec("symbol", target_symbol=sym.name, target_file=sym.file), why=why
                )

            for imp in sim_res.direct_impacts + sim_res.transitive_impacts:
                if imp.file not in impacted_files_map:
                    impacted_files_map[imp.file] = {
                        "file": imp.file,
                        "classification": imp.classification,
                        "via": f"{sym.file}::{sym.name}",
                    }
                if imp.evidence:
                    evidence_items.append(imp.evidence)

            for b in sim_res.boundary_impacts:
                cross_language.append(b)
                risk_factors.append("Cross-language HTTP boundary impacted")

        # 2. Process file changes via Simulator
        for cf in changed_files:
            sim_res = simulator.run(ChangeSpec("file", target_file=cf.path), why=why)
            for imp in sim_res.direct_impacts + sim_res.transitive_impacts:
                if imp.file not in impacted_files_map:
                    impacted_files_map[imp.file] = {
                        "file": imp.file,
                        "classification": imp.classification,
                        "via": cf.path,
                    }

        # 3. Query boundaries explicitly
        try:
            boundaries = self.titan.boundaries()
            changed_paths = {cf.path for cf in changed_files}
            for b in boundaries:
                if b.get("server_file") in changed_paths or b.get("caller_file") in changed_paths:
                    cross_language.append(b)
                    evidence_items.append(
                        f"boundary({b.get('caller_file')} -> {b.get('server_file')}:{b.get('method')} {b.get('path')})"
                    )
        except Exception:
            pass

        impacted_files = list(impacted_files_map.values())
        return impacted_files, cross_language, evidence_items, risk_factors

    def _compute_validation_targets(
        self, changed_files: list[ChangedFile], impacted_files: list[dict[str, Any]]
    ) -> list[str]:
        targets = set()
        for cf in changed_files:
            targets.add(cf.path)
            try:
                plan_res = Planner(self.titan).plan(ChangeSpec("file", target_file=cf.path))
                for v in plan_res.validation_targets:
                    targets.add(v)
            except Exception:
                pass
        for imp in impacted_files:
            if "test" in imp["file"].lower() or imp["file"].endswith((".spec.ts", ".test.ts", ".test.js")):
                targets.add(imp["file"])
        return list(targets)

    def _classify_risk(
        self,
        changed_symbols: list[ChangedSymbol],
        impacted_files: list[dict[str, Any]],
        cross_language: list[dict[str, Any]],
        risk_factors: list[str],
    ) -> tuple[str, list[str]]:
        reasons = list(risk_factors)
        has_removed = any(s.status == "REMOVED" for s in changed_symbols)
        has_boundary = len(cross_language) > 0

        if has_boundary:
            reasons.append("Cross-language HTTP endpoint boundary affected")
            return "HIGH", reasons

        if has_removed and len(impacted_files) > 0:
            reasons.append(f"Removed symbol with {len(impacted_files)} downstream dependents")
            return "HIGH", reasons

        if len(impacted_files) >= 3:
            reasons.append(f"Multiple downstream impacted files ({len(impacted_files)})")
            return "MEDIUM", reasons

        if len(impacted_files) > 0:
            reasons.append(f"Direct downstream dependents ({len(impacted_files)})")
            return "MEDIUM", reasons

        if not changed_symbols and not impacted_files:
            reasons.append("No downstream dependents or static symbol impacts detected")
            return "LOW", reasons

        reasons.append("Isolated change with zero downstream dependents")
        return "LOW", reasons
