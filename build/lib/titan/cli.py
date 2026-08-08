"""Command line surface. Spec section 14.

EXIT CODES ARE PART OF THE CONTRACT, not an afterthought:

    0  ok
    1  usage error
    2  no index in this repository
    3  corruption found AND repaired  -- this is a PASS in the crash suite
    4  corruption found and NOT repairable -- this is a design failure
    5  ran fine, found nothing

3 and 5 exist because of CI. A tool that returns 0 whether or not it found
anything cannot be used in a pipeline, and a tool that returns 1 for both
"you typed it wrong" and "your data is damaged" cannot be debugged from a log.
Separating repaired-corruption from unrepairable-corruption is what makes the
SIGKILL test suite a real test: it asserts exit 3, and any occurrence of 4 is
a bug in the ledger, not in the test.

Every command takes --json. The text output is for me; the JSON is for the
extension, for CI, and for the eval harness.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, config
from .datalog.engine import DatalogError
from .datalog import provenance as prov
from .extract import gitextract
from .ledger.segments import SegmentCorrupt
from .query import format as fmt
from .query.api import NoIndex, Titan

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_NO_INDEX = 2
EXIT_RECOVERED = 3
EXIT_CORRUPT = 4
EXIT_EMPTY = 5
EXIT_NO_MODEL = 6

# 6 was added when the narrator was, and it is deliberately not 1. "ollama is not
# running" is not the user typing something wrong, and a CI job or an editor
# extension needs to tell those apart: a usage error means fix your command, a
# missing model means the optional feature is not installed and the rest of the
# tool is fine. Collapsing them into 1 is how you get bug reports that say
# "titan is broken" when nothing is broken.


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="titan", description="offline code intelligence")
    p.add_argument(
        "--repo",
        default=None,
        help="repository root (default: nearest git root or cwd)",
    )
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.add_argument("--version", action="version", version=f"titan {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    ix = sub.add_parser("index", help="build or refresh the fact ledger")
    ix.add_argument("--max-commits", type=int, default=5000)

    im = sub.add_parser("impact", help="what else should I look at if I change this file")
    im.add_argument("path")
    im.add_argument("--limit", type=int, default=20)
    im.add_argument("--why", action="store_true", help="attach a derivation tree")

    hs = sub.add_parser("hotspots", help="complex and frequently changed files")
    hs.add_argument("--limit", type=int, default=20)

    dd = sub.add_parser("dead", help="definitions not reachable from any entrypoint")
    dd.add_argument("--limit", type=int, default=100)

    sub.add_parser("cycles", help="files that participate in an import cycle")
    sub.add_parser("layers", help="architectural layering violations")
    sub.add_parser("coverage", help="resolution rates -- the week-5 gate metric")

    gr = sub.add_parser("graph", help="dependency edges as JSON")
    gr.add_argument("--limit", type=int, default=500)

    wy = sub.add_parser("why", help="print the derivation tree for one tuple")
    wy.add_argument("relation")
    wy.add_argument("args", nargs="*")

    dr = sub.add_parser("doctor", help="check the store and report what was repaired")
    dr.add_argument("--rebuild-views", action="store_true")
    dr.add_argument(
        "--model",
        action="store_true",
        help="also check whether a local model is reachable on loopback",
    )

    ex = sub.add_parser(
        "explain",
        help="architectural explanation profile for a file or symbol",
    )
    ex.add_argument("target", nargs="+", help="file path or 'symbol <name>'")
    ex.add_argument("--why", action="store_true", help="attach detailed evidence provenance")
    ex.add_argument("--json", action="store_true", help="machine-readable output")

    sm = sub.add_parser("simulate", help="predictive change simulation and impact analysis")
    sm.add_argument(
        "change_type",
        choices=["file", "symbol", "remove-symbol", "remove-endpoint", "change-endpoint"],
    )
    sm.add_argument("args", nargs="+", help="change targets or method/path parameters")
    sm.add_argument("--why", action="store_true", help="attach detailed evidence provenance")
    sm.add_argument("--json", action="store_true", help="machine-readable output")

    pl = sub.add_parser("plan", help="deterministic developer change plan")
    pl.add_argument(
        "change_type",
        choices=["file", "symbol", "remove-symbol", "remove-endpoint", "change-endpoint"],
    )
    pl.add_argument("args", nargs="+", help="change targets or method/path parameters")
    pl.add_argument("--why", action="store_true", help="attach detailed evidence provenance")
    pl.add_argument("--json", action="store_true", help="machine-readable output")

    df = sub.add_parser("diff", help="Git-aware change intelligence analysis")
    df.add_argument("ref", nargs="?", default=None, help="Git commit or revision range (e.g. HEAD~1 or commit_a..commit_b)")
    df.add_argument("--staged", action="store_true", help="analyze staged changes")
    df.add_argument("--why", action="store_true", help="attach detailed evidence provenance")
    df.add_argument("--json", action="store_true", help="machine-readable output")

    vt = sub.add_parser("validate", help="Git-aware validation intelligence analysis")
    vt.add_argument("ref", nargs="?", default=None, help="Git commit or revision range (e.g. HEAD~1 or commit_a..commit_b)")
    vt.add_argument("--staged", action="store_true", help="analyze staged changes")
    vt.add_argument("--why", action="store_true", help="attach detailed evidence provenance")
    vt.add_argument("--json", action="store_true", help="machine-readable output")
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    args = _parser().parse_args(argv)
    repo, discovered_from, root_source = gitextract.resolve_repo(args.repo)
    if discovered_from is not None:
        nested_store = discovered_from / config.TITAN_DIR
        if (
            nested_store.exists()
            and nested_store.resolve() != (repo / config.TITAN_DIR).resolve()
        ):
            print(
                f"titan: warning: ignoring existing nested store at {nested_store}; using repository store at {repo / config.TITAN_DIR}",
                file=sys.stderr,
            )
    try:
        t = Titan(repo, discovered_from=discovered_from, root_source=root_source)
    except SegmentCorrupt as exc:
        print(f"titan: unrecoverable store corruption: {exc}", file=sys.stderr)
        return EXIT_CORRUPT
    try:
        return _dispatch(t, args)
    except NoIndex as exc:
        print(f"titan: {exc}", file=sys.stderr)
        return EXIT_NO_INDEX
    except DatalogError as exc:
        # A rule-file error is a usage error, not a crash. It means I wrote a
        # bad rule, and the message has to say which line.
        print(f"titan: rule error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except SegmentCorrupt as exc:
        print(f"titan: unrecoverable store corruption: {exc}", file=sys.stderr)
        return EXIT_CORRUPT
    finally:
        t.close()


def _emit(args, command: str, payload: dict, columns=None) -> int:
    if args.json:
        print(fmt.as_json(fmt.envelope(command, payload)))
    else:
        results = payload.get("results")
        if results is None:
            print(fmt.kv(payload))
        else:
            print(fmt.table(results, columns))
            total = payload.get("total")
            if total is not None and total > len(results):
                print(f"\n({len(results)} of {total} shown)")
    if payload.get("results") == []:
        return EXIT_EMPTY
    return EXIT_OK


def _dispatch(t: Titan, args) -> int:
    cmd = args.cmd
    if cmd == "index":
        stats = t.index(max_commits=args.max_commits)
        if args.json:
            print(fmt.as_json(fmt.envelope("index", stats)))
        else:
            print(fmt.kv(stats))
        if stats["recovered_bytes"] or stats["interner_repaired"]:
            return EXIT_RECOVERED
        return EXIT_OK
    if cmd == "impact":
        payload = t.impact(args.path, limit=args.limit, why=args.why)
        if args.why and not args.json:
            print(f"impact of {payload['target']}\n")
            for item in payload["results"]:
                print(f"{item['risk']:.4f}  {item['file']}  [{','.join(item['channels'])}]")
                for line in prov.render_text(item["proof"], indent=1):
                    print(line)
                print()
            return EXIT_OK if payload["results"] else EXIT_EMPTY
        return _emit(args, "impact", payload, ["risk", "file", "channels"])
    if cmd == "hotspots":
        return _emit(
            args,
            "hotspots",
            t.hotspots(limit=args.limit),
            ["score", "file", "mccabe", "loc", "commits", "authors"],
        )
    if cmd == "dead":
        return _emit(args, "dead", t.dead(limit=args.limit), ["file", "line", "kind", "symbol"])
    if cmd == "cycles":
        return _emit(args, "cycles", t.cycles(), ["file"])
    if cmd == "layers":
        return _emit(args, "layers", t.violations(), ["from", "to"])
    if cmd == "coverage":
        payload = t.coverage()
        if args.json:
            print(fmt.as_json(fmt.envelope("coverage", payload)))
        else:
            print(fmt.kv(payload))
        return EXIT_OK
    if cmd == "graph":
        payload = t.graph(limit=args.limit)
        print(fmt.as_json(payload) if args.json else fmt.table(payload["edges"]))
        return EXIT_OK if payload["edges"] else EXIT_EMPTY
    if cmd == "why":
        tree = t.why(args.relation, args.args)
        print(fmt.as_json(tree) if args.json else "\n".join(prov.render_text(tree)))
        return EXIT_OK
    if cmd == "explain":
        targs = args.target
        is_symbol = False
        target_name = targs[0]
        if targs[0] == "symbol":
            is_symbol = True
            target_name = targs[1] if len(targs) > 1 else ""

        payload = t.explain(target_name, is_symbol=is_symbol, why=args.why)
        if args.json:
            print(fmt.as_json(fmt.envelope("explain", payload)))
        else:
            print(_format_explain_text(payload, why=args.why))
        return EXIT_OK
    if cmd == "doctor":
        report = {
            "store": str(t.root),
            "hash_algo": t.ledger.man.get("hash_algo"),
            "codec": t.ledger.man.get("codec"),
            "segments": len(t.ledger.man.get("segments", [])),
            "cached_batches": len(t.ledger._batches),
            "total_facts": t.ledger.total_facts(),
            "interned_strings": len(t.ledger.interner),
            "recovered_bytes": t.ledger.recovered_bytes,
            "interner_repaired": t.ledger.interner.repaired_entries,
            "stale_hash_algo": t.ledger.stale_hash_algo,
        }
        if getattr(args, "model", False):
            # Imported here, not at module scope, so that every other command in
            # this file runs in a process that never loaded a networking module.
            from . import config
            from .narrate import ModelUnavailable, NonLoopbackModel, probe

            cfg = config.model_settings()
            try:
                report["model_server"] = probe(cfg["url"])
                report["model_wanted"] = cfg["model"]
                names = report["model_server"]["models"]
                report["model_present"] = any(
                    n == cfg["model"] or n.split(":")[0] == cfg["model"].split(":")[0]
                    for n in names
                )
            except (ModelUnavailable, NonLoopbackModel) as exc:
                report["model_server"] = f"unavailable: {exc}"
                report["model_present"] = False
        print(fmt.as_json(report) if args.json else fmt.kv(report))
        if report["recovered_bytes"] or report["interner_repaired"]:
            return EXIT_RECOVERED
        return EXIT_OK
    if cmd in ("simulate", "plan"):
        from .query.simulation import ChangeSpec
        ctype = args.change_type
        cargs = args.args
        spec = None
        if ctype == "file":
            spec = ChangeSpec(change_type="file", target_file=cargs[0])
        elif ctype == "symbol":
            spec = ChangeSpec(change_type="symbol", target_symbol=cargs[0])
        elif ctype == "remove-symbol":
            spec = ChangeSpec(change_type="remove-symbol", target_symbol=cargs[0])
        elif ctype == "remove-endpoint":
            if len(cargs) < 2:
                print(f"titan: {ctype} requires METHOD and PATH", file=sys.stderr)
                return EXIT_USAGE
            spec = ChangeSpec(change_type="remove-endpoint", method=cargs[0], path=cargs[1])
        elif ctype == "change-endpoint":
            if len(cargs) < 4:
                print(f"titan: {ctype} requires OLD_METHOD PATH NEW_METHOD NEW_PATH", file=sys.stderr)
                return EXIT_USAGE
            spec = ChangeSpec(
                change_type="change-endpoint",
                method=cargs[0],
                path=cargs[1],
                new_method=cargs[2],
                new_path=cargs[3],
            )

        if cmd == "simulate":
            payload = t.simulate(spec, why=args.why)
            if args.json:
                print(fmt.as_json(fmt.envelope("simulate", payload)))
            else:
                print(_format_simulation_text(payload, why=args.why))
            return EXIT_OK
        else:
            payload = t.plan(spec, why=args.why)
            if args.json:
                print(fmt.as_json(fmt.envelope("plan", payload)))
            else:
                print(_format_plan_text(payload, why=args.why))
            return EXIT_OK
    if cmd == "diff":
        payload = t.diff(ref=args.ref, staged=args.staged, why=args.why)
        if args.json:
            print(fmt.as_json(fmt.envelope("diff", payload)))
        else:
            print(_format_diff_text(payload, why=args.why))
        return EXIT_OK
    if cmd == "validate":
        report = t.validate(ref=args.ref, staged=args.staged, why=args.why)
        payload = report.to_dict()
        if args.json:
            print(fmt.as_json(fmt.envelope("validate", payload)))
        else:
            print(_format_validation_text(payload, why=args.why))
        return EXIT_OK
    print(f"titan: unknown command {cmd}", file=sys.stderr)
    return EXIT_USAGE


def _format_validation_text(payload: dict, why: bool = False) -> str:
    lines = ["TITAN VALIDATION INTELLIGENCE", "----------------------------------------", ""]

    lines.append(f"SOURCE\n  {payload.get('source', 'working-tree')}\n")
    lines.append(f"RISK\n  {payload.get('risk', 'LOW')}\n")

    changed_files = payload.get("changed_files", [])
    affected_files = payload.get("affected_files", [])
    lines.append(f"CHANGED SURFACE\n  {len(changed_files)} file(s) changed, {len(affected_files)} file(s) affected\n")

    targets = payload.get("targets", [])
    if targets:
        by_category: dict[str, list[dict]] = {}
        for t_item in targets:
            cat = t_item.get("category", "MUST_CHECK")
            by_category.setdefault(cat, []).append(t_item)

        for cat, items in by_category.items():
            lines.append(f"{cat.replace('_', ' ')}")
            for item in items:
                lines.append(f"  [{item.get('priority', 'MEDIUM')}] {item.get('path')}")
                lines.append(f"    reason: {item.get('reason')}")
                if why and item.get("evidence"):
                    lines.append(f"    evidence: {', '.join(item['evidence'])}")
            lines.append("")

    warnings = payload.get("warnings", [])
    if warnings:
        lines.append("WARNINGS")
        for w in warnings:
            lines.append(f"  - {w}")
        lines.append("")

    if why and payload.get("evidence"):
        lines.append("WHY (EVIDENCE)")
        for ev in payload["evidence"]:
            lines.append(f"  {ev}")
        lines.append("")

    limitations = payload.get("limitations", [])
    if limitations:
        lines.append("LIMITATIONS")
        for lim in limitations:
            lines.append(f"  - {lim}")
        lines.append("")

    return "\n".join(lines).rstrip()


def _format_diff_text(payload: dict, why: bool = False) -> str:
    lines = ["TITAN CHANGE ANALYSIS", "----------------------------------------", ""]

    if payload.get("stale_index_warning"):
        lines.append(f"WARNING: {payload['stale_index_warning']}\n")

    lines.append(f"SOURCE\n  {payload.get('source', 'working-tree')}\n")

    changed_files = payload.get("changed_files", [])
    untracked_files = payload.get("untracked_files", [])

    if not changed_files and not untracked_files:
        lines.append("No changes detected.")
        return "\n".join(lines)

    if changed_files:
        lines.append("CHANGED FILES")
        for f in changed_files:
            st = f.get("status", "MODIFIED")
            prefix = "M" if st == "MODIFIED" else ("A" if st == "ADDED" else ("D" if st == "DELETED" else ("R" if st == "RENAMED" else "B")))
            old_p = f" (from {f['old_path']})" if f.get("old_path") else ""
            lines.append(f"  {prefix} {f['path']}{old_p}")
        lines.append("")

    if untracked_files:
        lines.append("UNTRACKED FILES")
        for u in untracked_files:
            lines.append(f"  ? {u}")
        lines.append("")

    changed_symbols = payload.get("changed_symbols", [])
    if changed_symbols:
        lines.append("CHANGED SYMBOLS")
        for sym in changed_symbols:
            lines.append(f"  {sym['status']} {sym['file']}::{sym['name']} ({sym['kind']})")
        lines.append("")

    impacted_files = payload.get("impacted_files", [])
    if impacted_files:
        lines.append("IMPACT")
        for imp in impacted_files:
            via_info = f" (via {imp['via']})" if imp.get("via") else ""
            lines.append(f"  {imp['classification']}  {imp['file']}{via_info}")
        lines.append("")

    cross_lang = payload.get("cross_language_impacts", [])
    if cross_lang:
        lines.append("CROSS-LANGUAGE IMPACT")
        for cl in cross_lang:
            lines.append(f"  {cl.get('caller_file', '')} -> {cl.get('server_file', '')} ({cl.get('method', '')} {cl.get('path', '')})")
        lines.append("")

    lines.append(f"RISK\n  {payload.get('risk', 'LOW')}\n")

    reasons = payload.get("risk_reasons", [])
    if reasons:
        lines.append("REASONS")
        for r in reasons:
            lines.append(f"  - {r}")
        lines.append("")

    targets = payload.get("validation_targets", [])
    if targets:
        lines.append("VALIDATION TARGETS")
        for idx, target in enumerate(targets, 1):
            lines.append(f"  {idx}. {target}")
        lines.append("")

    if why and payload.get("evidence"):
        lines.append("WHY (EVIDENCE)")
        for ev in payload["evidence"]:
            lines.append(f"  {ev}")
        lines.append("")

    limitations = payload.get("limitations", [])
    if limitations:
        lines.append("LIMITATIONS")
        for lim in limitations:
            lines.append(f"  - {lim}")

    return "\n".join(lines)


def _format_simulation_text(payload: dict, why: bool = False) -> str:
    change = payload.get("change", {})
    lines = ["CHANGE SIMULATION"]
    ctype = change.get("type", "")
    lines.append(f"Change: {ctype}")
    if "file" in change:
        lines.append(f"Target file: {change['file']}")
    if "symbol" in change:
        lines.append(f"Target symbol: {change['symbol']}")
    if "method" in change and "path" in change:
        if ctype == "change-endpoint":
            lines.append(f"Proposed: {change['method']} {change['path']} -> {change.get('new_method')} {change.get('new_path')}")
        else:
            lines.append(f"Endpoint: {change['method']} {change['path']}")

    bounds = payload.get("boundary_impacts", [])
    if bounds:
        lines.append("\nBROKEN BOUNDARIES")
        for b in bounds:
            lines.append(
                f"  {b['method']} {b['path']}: {b['server_file']} -> {b['caller_file']}:{b['caller_line']} ({b['caller_symbol']})"
            )

    direct = payload.get("direct_impacts", [])
    if direct:
        lines.append("\nDIRECT IMPACT")
        for item in direct:
            line_info = f":{item['line']}" if item.get("line") else ""
            sym_info = f" ({item['symbol']})" if item.get("symbol") else ""
            lines.append(f"  {item['file']}{line_info}{sym_info} [{item.get('classification', 'DIRECT')}]")
            if why and item.get("evidence"):
                lines.append(f"    evidence: {item['evidence']}")

    trans = payload.get("transitive_impacts", [])
    if trans:
        lines.append("\nTRANSITIVE IMPACT")
        for item in trans:
            via_info = f" via {item['via']}" if item.get("via") else ""
            lines.append(f"  {item['file']}{via_info}")
            if why and item.get("evidence"):
                lines.append(f"    evidence: {item['evidence']}")

    unres = payload.get("unresolved", [])
    if unres:
        lines.append("\nUNRESOLVED RELATIONSHIPS")
        for item in unres:
            lines.append(
                f"  {item['file']}:{item.get('line', 1)} [{item.get('reason', 'dynamic')}] {item.get('text', '')}"
            )

    if not direct and not trans and not bounds:
        lines.append("\n(no affected entities found)")

    return "\n".join(lines)


def _format_plan_text(payload: dict, why: bool = False) -> str:
    lines = ["TITAN CHANGE PLAN"]
    lines.append("-" * 40)
    lines.append(f"SUMMARY: {payload.get('summary', '')}")

    actions = payload.get("ordered_actions", [])
    if actions:
        lines.append("\nRECOMMENDED INSPECTION ORDER")
        for a in actions:
            sym_str = f" ({a['symbol']})" if a.get("symbol") else ""
            line_str = f":{a['line']}" if a.get("line") else ""
            lines.append(f"  {a['step']}. [{a['action_type']}] {a['file']}{line_str}{sym_str}")
            lines.append(f"     -> {a['description']}")
            if why and a.get("evidence"):
                lines.append(f"     evidence: {a['evidence']}")

    targets = payload.get("validation_targets", [])
    if targets:
        lines.append("\nVALIDATION TARGETS")
        for t in targets:
            lines.append(f"  - {t}")

    evs = payload.get("evidence", [])
    if why and evs:
        lines.append("\nEVIDENCE LOG")
        for e in evs:
            lines.append(f"  * {e}")

    limits = payload.get("limitations", [])
    if limits:
        lines.append("\nLIMITATIONS & BOUNDARIES")
        for l in limits:
            lines.append(f"  ! {l}")

    if not actions:
        lines.append("\n(no recommended actions or affected entities found)")

    return "\n".join(lines)


def _format_explain_text(payload: dict, why: bool = False) -> str:
    target = payload.get("target", {})
    lines = ["TITAN ARCHITECTURAL EXPLANATION"]
    lines.append("-" * 40)
    lines.append("TARGET")
    if "path" in target:
        lines.append(f"  File: {target['path']}")
    if "symbol" in target:
        lines.append(f"  Symbol: {target['symbol']}")
    if "language" in target:
        lines.append(f"  Language: {target['language']}")

    lines.append(f"\nROLE\n  {payload.get('role', 'UNKNOWN')}")

    deps = payload.get("depends_on", [])
    if deps:
        lines.append("\nDEPENDS ON")
        for d in deps:
            lines.append(f"  - {d}")

    dep_by = payload.get("depended_on_by", [])
    if dep_by:
        lines.append("\nDEPENDED ON BY")
        for d in dep_by:
            lines.append(f"  - {d}")

    calls = payload.get("calls", [])
    if calls:
        lines.append("\nCALLS ORIGINATED")
        for c in calls:
            lines.append(f"  - {c.get('target')} (line {c.get('line')})")

    called_by = payload.get("called_by", [])
    if called_by:
        lines.append("\nCALLED BY")
        for c in called_by:
            lines.append(f"  - {c.get('caller')} in {c.get('file')}:{c.get('line')}")

    bounds = payload.get("boundaries", [])
    if bounds:
        lines.append("\nCROSS-LANGUAGE BOUNDARIES")
        for b in bounds:
            lines.append(f"  - {b['method']} {b['path']}: {b['caller_file']} -> {b['server_file']}")

    fio = payload.get("fan_in_out", {})
    lines.append(f"\nARCHITECTURAL POSITION\n  Fan-in: {fio.get('fan_in', 0)}\n  Fan-out: {fio.get('fan_out', 0)}")

    cx = payload.get("complexity", {})
    if cx:
        lines.append(f"\nCOMPLEXITY\n  McCabe: {cx.get('mccabe', 1)}\n  LOC: {cx.get('loc', 0)}")

    cyc = payload.get("cycles", [])
    lines.append(f"\nCYCLES\n  {'Cycle detected: ' + ', '.join(cyc) if cyc else 'None detected'}")

    lines.append(f"\nREACHABILITY\n  {payload.get('reachability', 'Reachable')}")

    cs = payload.get("change_sensitivity", {})
    if cs:
        lines.append(
            f"\nCHANGE SENSITIVITY\n  Direct dependents: {cs.get('direct_dependents', 0)}\n  Transitive dependents: {cs.get('transitive_dependents', 0)}"
        )

    summary = payload.get("summary", "")
    if summary:
        lines.append(f"\nSUMMARY\n  {summary}")

    evs = payload.get("evidence", [])
    if why and evs:
        lines.append("\nEVIDENCE LOG")
        for e in evs:
            lines.append(f"  * {e}")

    limits = payload.get("limitations", [])
    if limits:
        lines.append("\nLIMITATIONS & BOUNDARIES")
        for l in limits:
            lines.append(f"  ! {l}")

    return "\n".join(lines)


def _explain(t: Titan, args) -> int:
    """`impact` with the numbers turned into sentences, and every sentence checked.

    The order of operations here is the safety property, so it is worth stating:
    the engine derives the answer FIRST, with proofs, and the model is handed the
    leaves afterwards. The model cannot change which files are listed, cannot
    change a risk score, and cannot add a file. It can only fail to produce
    acceptable prose, in which case you get the table you would have got anyway.

    A feature that can only degrade to the previous behaviour is a feature I am
    willing to ship on top of an evaluated core.
    """
    from . import config
    from .narrate import ModelUnavailable, NonLoopbackModel, build, filter_text, generate

    payload = t.impact(args.path, limit=args.limit, why=True)
    rows = payload["results"]
    if not rows:
        print(f"titan: nothing depends on {payload['target']}", file=sys.stderr)
        return EXIT_EMPTY

    for row in rows:
        row["facts"] = prov.leaf_facts(row["proof"])

    text, facts_given = build(payload["target"], rows)
    cfg = config.model_settings(args.model, args.url)
    try:
        raw = generate(text, **cfg)
    except NonLoopbackModel as exc:
        print(f"titan: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except ModelUnavailable as exc:
        print(f"titan: {exc}", file=sys.stderr)
        print(
            "titan: the analysis itself does not need a model -- "
            "run `titan impact` for the same answer without prose.",
            file=sys.stderr,
        )
        return EXIT_NO_MODEL

    checked = filter_text(raw, facts_given)
    out = {
        "target": payload["target"],
        "model": cfg["model"],
        "narration": checked["text"],
        "suppressed": checked["suppressed"],
        "sentences_kept": checked["kept"],
        "sentences_dropped": len(checked["dropped"]),
        "results": [
            {"file": r["file"], "risk": r["risk"], "channels": r["channels"]}
            for r in rows
        ],
    }
    if args.show_dropped or args.json:
        out["dropped"] = checked["dropped"]

    if args.json:
        print(fmt.as_json(fmt.envelope("explain", out)))
    else:
        print(f"impact of {out['target']}  [model: {out['model']}]\n")
        if checked["suppressed"]:
            print(
                "narration suppressed: the model invented more than half of its "
                f"sentences ({len(checked['dropped'])} unverifiable). "
                "Falling back to the proven table.\n"
            )
        elif checked["text"]:
            print(checked["text"] + "\n")
        print(fmt.table(out["results"], ["risk", "file", "channels"]))
        if checked["dropped"] and args.show_dropped:
            print("\ndeleted by the guard:")
            for d in checked["dropped"]:
                print(f"  - {d['sentence']}")
                print(f"    invented: {', '.join(d['unverifiable'])}")
    if checked["suppressed"]:
        # Not an error: the numbers are still correct and still printed. But a
        # script should be able to notice that the prose was thrown away.
        return EXIT_RECOVERED
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
