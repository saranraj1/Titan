"""The one place that orchestrates index and derive. Spec section 14.

Everything above this line is a pure component with no knowledge of the others.
This file is where they are wired, and it is deliberately the only file that
knows about all of them, so the dependency direction stays one-way:

    ingest -> extract -> ledger -> datalog -> query

No module may import from a layer to its right. That is enforced by a test, not
by discipline, because discipline is what fails at 11pm in week nine.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .. import config
from ..datalog import provenance as prov
from ..datalog.engine import Engine, load_program
from ..extract import base, filefacts, gitextract
from ..hashing import hash_text, hex16
from ..ingest import merkle, walker
from ..ledger.store import Ledger


class NoIndex(Exception):
    """Maps to exit code 2."""


class Titan:
    def __init__(
        self,
        repo: Path | str | None = None,
        discovered_from: Path | str | None = None,
        root_source: str = "explicit",
        registry: base.LanguageRegistry | None = None,
    ) -> None:
        if repo is None:
            start_dir = discovered_from if discovered_from is not None else Path.cwd()
            resolved_repo, disc_from, src = gitextract.resolve_repo(None, start=start_dir)
            self.repo = resolved_repo
            self.discovered_from = disc_from
            self.root_source = src
        else:
            self.repo = Path(repo).resolve()
            self.discovered_from = (
                Path(discovered_from).resolve() if discovered_from is not None else None
            )
            self.root_source = root_source
        self.registry = registry or base.get_default_registry()
        self.root = self.repo / config.TITAN_DIR
        self.ledger = Ledger(self.root)
        self._engine: Engine | None = None

    def close(self) -> None:
        self.ledger.close()

    # -- indexing ----------------------------------------------------

    def index(self, max_commits: int = 5000) -> dict[str, Any]:
        t0 = time.perf_counter()
        entries_walked, skipped = walker.walk(self.repo, registry=self.registry)
        i = self.ledger.interner
        manifest_entries: list[list] = []
        extracted = 0
        reused = 0
        # One pass over the file set to learn the package layout, before any
        # extraction, because module identity is part of the cache key.
        source_entries = [
            e for e in entries_walked if e.lang in ("python", "javascript", "typescript")
        ]
        mods = base.module_map(e.relpath for e in source_entries)
        tsconfig_paths, _ = base.load_tsconfig(self.repo)
        for e in entries_walked:
            extractor = self.registry.for_language(e.lang)
            if extractor is None:
                continue
            dotted, is_pkg = mods.get(
                e.relpath, (e.relpath.rsplit(".", 1)[0].replace("/", "."), False)
            )
            key = base.extract_key(e.content_hash, dotted)
            if self.ledger.has(key, extractor.extractor_id, extractor.version):
                reused += 1
            else:
                try:
                    facts = extractor.extract(
                        e.text,
                        e.relpath,
                        i,
                        e.loc,
                        dotted=dotted,
                        is_pkg=is_pkg,
                        tsconfig_paths=tsconfig_paths,
                    )
                except TypeError:
                    facts = extractor.extract(
                        e.text, e.relpath, i, e.loc, dotted=dotted, is_pkg=is_pkg
                    )
                self.ledger.put(key, extractor.extractor_id, extractor.version, facts)
                extracted += 1
            manifest_entries.append(
                [
                    e.relpath,
                    hex16(key),
                    extractor.extractor_id,
                    extractor.version,
                    e.loc,
                    hex16(e.content_hash),
                ]
            )

        git_entry = None
        head = gitextract.head(self.repo) if gitextract.is_repo(self.repo) else None
        if head:
            gver = base.VERSIONS[base.EXT_GIT]
            # The git cache key is the HEAD sha plus the hygiene settings. Change
            # MAX_FILES_PER_COMMIT and the history facts must be recomputed --
            # folding the setting into the key means that happens automatically
            # instead of requiring me to remember.
            gkey = hash_text(f"{head}|{max_commits}|{gitextract.MAX_FILES_PER_COMMIT}")
            if not self.ledger.has(gkey, base.EXT_GIT, gver):
                try:
                    gfacts = gitextract.extract(self.repo, i, max_commits)
                except gitextract.GitUnavailable:
                    gfacts = {}
                if gfacts:
                    self.ledger.put(gkey, base.EXT_GIT, gver, gfacts)
                    extracted += 1
            else:
                reused += 1
            git_entry = ["@git", hex16(gkey), base.EXT_GIT, gver, 0, head]
            manifest_entries.append(git_entry)

        root, _dirs = merkle.build_root([(e.relpath, e.content_hash) for e in entries_walked])
        elapsed = time.perf_counter() - t0
        stats: dict[str, Any] = {}
        if self.discovered_from is not None:
            stats["repository"] = str(self.repo)
            stats["discovered_from"] = str(self.discovered_from)
            stats["root_source"] = self.root_source
        stats.update(
            {
                "files": len(entries_walked),
                "loc": sum(e.loc for e in entries_walked),
                "skipped": len(skipped),
                "extracted": extracted,
                "reused": reused,
                "facts": self.ledger.total_facts(),
                "seconds": round(elapsed, 3),
                "recovered_bytes": self.ledger.recovered_bytes,
                "interner_repaired": self.ledger.interner.repaired_entries,
            }
        )
        params = config.load_params(self.repo)
        for k in sorted(params.keys()):
            self.ledger.interner.intern(k)

        self.ledger.publish(
            {"root": hex16(root), "entries": manifest_entries, "head": head}, stats
        )
        self._engine = None
        self.engine()
        return stats

    # -- derivation --------------------------------------------------

    def engine(self, provenance: bool = False) -> Engine:
        if self._engine is not None and self._engine.want_prov == provenance:
            return self._engine
        entries = self.ledger.current_entries()
        if not entries:
            raise NoIndex("no index in this repository; run `titan index` first")
        i = self.ledger.interner
        facts = self.ledger.facts_for(entries)
        layers = filefacts.read_layers(self.repo)
        for pred, rows in filefacts.derive(
            i, entries, layers, registry=self.registry
        ).items():
            facts.setdefault(pred, []).extend(rows)
        params = config.load_params(self.repo)
        facts["param"] = [(i.intern(k), float(v)) for k, v in sorted(params.items())]
        text = config.rules_path(self.repo).read_text(encoding="utf-8")
        eng = Engine(load_program(text, i), i, provenance=provenance)
        eng.load_facts(facts)
        eng.run()
        self._engine = eng
        return eng

    # -- helpers -----------------------------------------------------

    def _fid(self, path: str) -> int:
        p = path.replace("\\", "/")
        fid = self.ledger.interner.get(p)
        if fid is None:
            try:
                cand_path = Path(path)
                if not cand_path.is_absolute() and self.discovered_from is not None:
                    cand_path = (self.discovered_from / path).resolve()
                else:
                    cand_path = cand_path.resolve()
                if cand_path.is_relative_to(self.repo):
                    rel = cand_path.relative_to(self.repo).as_posix()
                    fid = self.ledger.interner.get(rel)
            except (ValueError, OSError):
                pass
        if fid is None:
            # Accept a suffix so `titan impact store.py` works without the
            # full path. Ambiguity is reported, never resolved by guessing.
            hits = [
                e[0]
                for e in self.ledger.current_entries()
                if e[0] != "@git" and (e[0] == p or e[0].endswith("/" + p))
            ]
            if len(hits) == 1:
                fid = self.ledger.interner.get(hits[0])
            elif len(hits) > 1:
                raise NoIndex(
                    f"{path!r} matches {len(hits)} files: {', '.join(sorted(hits)[:5])}"
                )
        if fid is None:
            raise NoIndex(f"{path!r} is not in the index")
        return fid

    def _name(self, v: int) -> str:
        return self.ledger.interner.resolve(v)

    # -- queries -----------------------------------------------------

    def impact(self, path: str, limit: int = 20, why: bool = False) -> dict[str, Any]:
        eng = self.engine(provenance=why)
        fid = self._fid(path)
        risk = eng.rels.get("risk")
        rows = [r for r in (risk.rows if risk else ()) if r[0] == fid]
        rows.sort(key=lambda r: (-r[2], self._name(r[1])))
        blast = eng.rels.get("blast")
        channels: dict[int, list[str]] = {}
        for b in blast.rows if blast else ():
            if b[0] == fid:
                channels.setdefault(b[1], []).append(self._name(b[2]))
        out = []
        for f, g, score in rows[:limit]:
            item = {
                "file": self._name(g),
                "risk": round(float(score), 4),
                "channels": sorted(set(channels.get(g, []))),
            }
            if why:
                item["proof"] = prov.proof_tree(eng, "risk", (f, g, score))
            out.append(item)
        return {"target": self._name(fid), "results": out, "total": len(rows)}

    def hotspots(self, limit: int = 20) -> dict[str, Any]:
        eng = self.engine()
        rel = eng.rels.get("hotspot")
        rows = sorted(rel.rows if rel else (), key=lambda r: -float(r[1]))
        cx = {r[0]: (r[1], r[2]) for r in (eng.rels.get("complexity").rows if eng.rels.get("complexity") else ())}
        ch = {r[0]: r[1] for r in (eng.rels.get("churn").rows if eng.rels.get("churn") else ())}
        au = {r[0]: r[1] for r in (eng.rels.get("authors").rows if eng.rels.get("authors") else ())}
        return {
            "results": [
                {
                    "file": self._name(f),
                    "score": round(float(s), 4),
                    "mccabe": cx.get(f, (0, 0))[0],
                    "loc": cx.get(f, (0, 0))[1],
                    "commits": ch.get(f, 0),
                    "authors": au.get(f, 0),
                }
                for f, s in rows[:limit]
            ],
            "total": len(rows),
        }

    def dead(self, limit: int = 100) -> dict[str, Any]:
        eng = self.engine()
        rel = eng.rels.get("dead")
        defs = {}
        for r in (eng.rels.get("defines").rows if eng.rels.get("defines") else ()):
            defs[(r[0], r[1])] = (self._name(r[2]), r[3])
        rows = sorted(rel.rows if rel else (), key=lambda r: (self._name(r[0]), self._name(r[1])))
        return {
            "results": [
                {
                    "file": self._name(f),
                    "symbol": self._name(n),
                    "kind": defs.get((f, n), ("?", 0))[0],
                    "line": defs.get((f, n), ("?", 0))[1],
                }
                for f, n in rows[:limit]
            ],
            "total": len(rows),
        }

    def cycles(self, limit: int = 100) -> dict[str, Any]:
        eng = self.engine()
        rel = eng.rels.get("cycle")
        rows = sorted({self._name(r[0]) for r in (rel.rows if rel else ())})
        return {"results": [{"file": f} for f in rows[:limit]], "total": len(rows)}

    def violations(self, limit: int = 100) -> dict[str, Any]:
        eng = self.engine()
        rel = eng.rels.get("violation")
        rows = sorted(
            {(self._name(r[0]), self._name(r[1])) for r in (rel.rows if rel else ())}
        )
        return {
            "results": [{"from": a, "to": b} for a, b in rows[:limit]],
            "total": len(rows),
        }

    def coverage(self) -> dict[str, Any]:
        """Success criterion S-1 and the week-5 gate, computed from the facts."""
        eng = self.engine()
        resolved = eng.rels.get("resolved_internal")
        missed = eng.rels.get("missed_internal")
        extern = eng.rels.get("extern")
        nres = len(resolved.rows) if resolved else 0
        nmiss = len(missed.rows) if missed else 0
        next_ = len(extern.rows) if extern else 0
        unres = eng.rels.get("unresolved")
        reasons: dict[str, int] = {}
        for r in unres.rows if unres else ():
            reasons[self._name(r[3])] = reasons.get(self._name(r[3]), 0) + 1
        # S-1 is about INTERNAL imports. Third-party imports are correctly
        # unresolvable, and leaving them in the denominator makes the gate
        # metric a function of how many libraries the project happens to use.
        # It read 0.0000 on a fixture where every internal edge resolved.
        total = nres + nmiss
        return {
            "internal_imports_resolved": nres,
            "internal_imports_missed": nmiss,
            "third_party_imports": next_,
            "resolution_rate": round(nres / total, 4) if total else 0.0,
            "unresolved_reasons": dict(sorted(reasons.items())),
            "files": len(eng.rels.get("file").rows) if eng.rels.get("file") else 0,
            "calls_resolved": len(eng.rels.get("calls").rows) if eng.rels.get("calls") else 0,
            "facts": sum(len(r.rows) for r in eng.rels.values()),
            "strata": len(eng.strata),
            "iterations": eng.iterations,
        }

    def graph(self, limit: int = 500) -> dict[str, Any]:
        eng = self.engine()
        rel = eng.rels.get("depends")
        edges = sorted(
            {(self._name(a), self._name(b)) for a, b in (rel.rows if rel else ())}
        )
        cyc = {self._name(r[0]) for r in (eng.rels.get("cycle").rows if eng.rels.get("cycle") else ())}
        bounds = self.boundaries()
        boundary_edges = [
            {
                "from": b["caller_file"],
                "to": b["server_file"],
                "type": "http",
                "method": b["method"],
                "path": b["path"],
            }
            for b in bounds
        ]
        return {
            "nodes": sorted(
                {n for e in edges[:limit] for n in e}
                | {b["caller_file"] for b in bounds}
                | {b["server_file"] for b in bounds}
            ),
            "edges": [{"from": a, "to": b} for a, b in edges[:limit]],
            "boundaries": boundary_edges,
            "in_cycle": sorted(cyc),
            "total_edges": len(edges) + len(boundary_edges),
        }

    def boundaries(self) -> list[dict[str, Any]]:
        """Compute proven cross-language HTTP boundaries connecting client calls to server endpoints."""
        entries = self.ledger.current_entries()
        if not entries:
            return []
        facts = self.ledger.facts_for(entries)
        httpcalls = facts.get("httpcall", [])
        endpoints = facts.get("endpoint", [])

        matches = []
        for f, m_id, p_id, caller_id, c_line in httpcalls:
            for g, em_id, ep_id, handler_id, e_line in endpoints:
                if f != g and m_id == em_id and p_id == ep_id:
                    matches.append(
                        {
                            "caller_file": self._name(f),
                            "caller_symbol": self._name(caller_id),
                            "caller_line": c_line,
                            "server_file": self._name(g),
                            "server_symbol": self._name(handler_id),
                            "server_line": e_line,
                            "protocol": "http",
                            "method": self._name(m_id),
                            "path": self._name(p_id),
                        }
                    )
        return matches

    def explain_boundary(self, caller_file: str, server_file: str) -> list[dict[str, Any]]:
        """Explain why caller_file depends on server_file via cross-language boundaries with exact provenance."""
        cfid = self._fid(caller_file)
        sfid = self._fid(server_file)
        c_name = self._name(cfid)
        s_name = self._name(sfid)
        return [
            b
            for b in self.boundaries()
            if b["caller_file"] == c_name and b["server_file"] == s_name
        ]

    def why(self, pred: str, args: list[str]) -> dict[str, Any]:
        eng = self.engine(provenance=True)
        rel = eng.rels.get(pred)
        if rel is None:
            raise NoIndex(f"no relation named {pred!r}")
        wanted = [self._fid(a) if "/" in a or a.endswith(".py") else a for a in args]
        for row in sorted(rel.rows, key=lambda r: -float(r[-1]) if isinstance(r[-1], float) else 0):
            if all(row[k] == wanted[k] for k in range(min(len(wanted), len(row)))):
                return prov.proof_tree(eng, pred, row)
        raise NoIndex(f"no {pred} tuple matches {args}")

    def simulate(self, spec: Any, why: bool = False) -> dict[str, Any]:
        """Predictive Change Simulation & Impact Analysis."""
        from .simulation import ChangeSpec, Simulator
        if not isinstance(spec, ChangeSpec):
            raise TypeError("spec must be a ChangeSpec instance")
        sim = Simulator(self)
        res = sim.run(spec, why=why)
        return res.to_dict()

    def plan(self, spec: Any, why: bool = False) -> dict[str, Any]:
        """Deterministic Change Planning Engine."""
        from .simulation import ChangeSpec
        from .planning import Planner
        if not isinstance(spec, ChangeSpec):
            raise TypeError("spec must be a ChangeSpec instance")
        planner = Planner(self)
        plan_obj = planner.plan(spec, why=why)
        return plan_obj.to_dict()

    def explain(self, target: str, is_symbol: bool = False, why: bool = False) -> dict[str, Any]:
        """Architectural Explanation Engine."""
        from .explain import ExplanationEngine
        engine = ExplanationEngine(self)
        res = engine.explain(target, is_symbol=is_symbol, why=why)
        return res.to_dict()

    def diff(self, ref: str | None = None, staged: bool = False, why: bool = False) -> dict[str, Any]:
        """Git-Aware Change Intelligence Engine."""
        from .diff import DiffAnalyzer
        analyzer = DiffAnalyzer(self)
        report = analyzer.analyze(ref=ref, staged=staged, why=why)
        return report.to_dict()

    def validate(self, ref: str | None = None, staged: bool = False, why: bool = False) -> Any:
        """Validation Intelligence Engine."""
        from .validation import ValidationAnalyzer
        analyzer = ValidationAnalyzer(self)
        return analyzer.analyze(ref=ref, staged=staged, why=why)
