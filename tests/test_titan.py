"""Titan test suite. stdlib unittest, no pytest, no hypothesis.

Not because unittest is better -- it is not -- but because the target machine
is an 8GB laptop that may be offline, and a test suite that needs a package
index to run is a test suite that does not get run. Property tests are seeded
random loops, which is 80% of what hypothesis gives me for 0% of the install.

What is tested here is chosen on one criterion: would a bug here be SILENT?
A crash announces itself. A dropped fact does not. So the tests concentrate on
the places where wrong output looks exactly like right output -- torn writes,
resolution loss, aggregate multiplicity, and stratification order.

Run:  python3 -m unittest discover -s tests -t . -v
"""

from __future__ import annotations

import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from titan import codec, compress, config, hashing  # noqa: E402
from titan.datalog import provenance as prov  # noqa: E402
from titan.datalog.engine import (  # noqa: E402
    Engine,
    StratificationError,
    load_program,
)
from titan.extract import base, filefacts, gitextract, jsextract, pyextract  # noqa: E402
from titan.ingest import merkle, walker  # noqa: E402
from titan.intern import ENTRY, Interner  # noqa: E402
from titan.ledger import frames, segments  # noqa: E402
from titan.query.api import Titan  # noqa: E402

SEED = 20260808


def _payload_of(item):
    """decode_stream items are (codec, payload); do not depend on the order."""
    for part in item:
        if isinstance(part, (bytes, bytearray)):
            return bytes(part)
    raise AssertionError(f"no payload in {item!r}")


class TmpMixin:
    def tmp(self) -> Path:
        d = Path(tempfile.mkdtemp(prefix="titan-t-"))
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        return d


# ==========================================================================
# Interner -- the file that must never lose an entry, because every fact ever
# written references ids by position.
# ==========================================================================
class TestInterner(TmpMixin, unittest.TestCase):
    def test_roundtrip_and_stability(self):
        root = self.tmp()
        i = Interner(root)
        a = i.intern("app/session.py")
        b = i.intern("app.session")
        self.assertEqual(i.intern("app/session.py"), a, "interning must be idempotent")
        self.assertNotEqual(a, b)
        self.assertEqual(i.resolve(a), "app/session.py")
        i.close()

    def test_ids_survive_reopen(self):
        """If ids shift across a reopen, every historical fact batch becomes
        garbage. This is the single worst possible bug in the system."""
        root = self.tmp()
        i = Interner(root)
        ids = {s: i.intern(s) for s in ("alpha", "beta", "gamma", "delta")}
        i.close()
        j = Interner(root)
        for s, k in ids.items():
            self.assertEqual(j.get(s), k, f"id for {s!r} moved across reopen")
            self.assertEqual(j.resolve(k), s)
        self.assertEqual(j.repaired_entries, 0)
        j.close()

    def test_unicode(self):
        root = self.tmp()
        i = Interner(root)
        for s in ("módulo/ação.py", "日本語", "emoji-\U0001f600"):
            self.assertEqual(i.resolve(i.intern(s)), s)
        i.close()
        self.assertEqual(Interner(root).repaired_entries, 0)

    def test_torn_payload_is_repaired_not_ignored(self):
        """Truncate strings.dat: the last index entry now points past the end.

        Offset-only index entries (what the handbook originally drafted) cannot
        detect this -- they would decode whatever bytes happened to be there.
        The explicit length turns it into a deterministic repair.
        """
        root = self.tmp()
        i = Interner(root)
        kept = [i.intern(f"symbol-{n}") for n in range(20)]
        i.close()
        dat = root / "strings.dat"
        with open(dat, "r+b") as f:
            f.truncate(dat.stat().st_size - 4)
        j = Interner(root)
        self.assertGreaterEqual(j.repaired_entries, 1)
        # Everything before the damage must still be intact and correctly keyed.
        for n in range(15):
            self.assertEqual(j.get(f"symbol-{n}"), kept[n])
        # And the interner must still be usable afterwards.
        fresh = j.intern("after-repair")
        self.assertEqual(j.resolve(fresh), "after-repair")
        j.close()
        self.assertEqual(Interner(root).resolve(fresh), "after-repair")

    def test_partial_index_entry_is_dropped(self):
        root = self.tmp()
        i = Interner(root)
        for n in range(10):
            i.intern(f"s{n}")
        i.close()
        idx = root / "strings.idx"
        with open(idx, "r+b") as f:
            f.truncate(idx.stat().st_size - (ENTRY.size // 2))
        j = Interner(root)
        self.assertEqual(len(j), 9)
        j.close()


# ==========================================================================
# Frames -- the crash-safety unit. Every torn tail must be detectable.
# ==========================================================================
class TestFrames(unittest.TestCase):
    def test_roundtrip(self):
        payload = b"a batch of facts" * 7
        buf = frames.encode_frame(payload, compress.CODEC_NONE)
        items, used = frames.decode_stream(buf)
        self.assertEqual(len(items), 1)
        self.assertEqual(_payload_of(items[0]), payload)
        self.assertEqual(used, len(buf))

    def test_truncation_at_every_offset(self):
        """The real crash case: SIGKILL mid-write.

        For EVERY possible cut point, decoding must return only whole frames
        and must never raise. `used` tells the caller where the good data ends,
        which is what makes recovery a truncate instead of a rebuild.
        """
        a = frames.encode_frame(b"first frame payload", compress.CODEC_NONE)
        b = frames.encode_frame(b"second frame payload, longer", compress.CODEC_NONE)
        buf = a + b
        for cut in range(len(buf) + 1):
            with self.subTest(cut=cut):
                items, used = frames.decode_stream(buf[:cut])
                if cut < len(a):
                    self.assertEqual(items, [])
                    self.assertEqual(used, 0)
                elif cut < len(buf):
                    self.assertEqual(len(items), 1)
                    self.assertEqual(_payload_of(items[0]), b"first frame payload")
                    self.assertEqual(used, len(a))
                else:
                    self.assertEqual(len(items), 2)
                    self.assertEqual(used, len(buf))

    def test_bitflip_in_payload_is_caught(self):
        """CRC is over the COMPRESSED bytes, so a flipped byte on disk is
        caught without decompressing anything."""
        payload = b"x" * 300
        codec_id, blob = compress.compress(payload)
        buf = bytearray(frames.encode_frame(blob, codec_id))
        buf[-1] ^= 0xFF
        items, used = frames.decode_stream(bytes(buf))
        self.assertEqual(items, [], "a corrupt frame must not be returned")
        self.assertEqual(used, 0)


class TestSegments(TmpMixin, unittest.TestCase):
    def test_append_then_read(self):
        root = self.tmp()
        path = segments.segment_path(root, 0)
        w = segments.SegmentWriter(path)
        for n in range(5):
            w.append(f"payload-{n}".encode(), compress.CODEC_NONE)
        w.close()
        payloads, good, _total = segments.read_segment(path)
        self.assertEqual(len(payloads), 5)
        self.assertEqual(payloads[2], b"payload-2")

    def test_recover_truncates_torn_tail(self):
        root = self.tmp()
        path = segments.segment_path(root, 0)
        w = segments.SegmentWriter(path)
        for n in range(4):
            w.append(f"batch-{n}".encode(), compress.CODEC_NONE)
        w.close()
        with open(path, "r+b") as f:
            f.truncate(path.stat().st_size - 3)  # SIGKILL mid-frame
        payloads, dropped = segments.recover(path)
        self.assertEqual(len(payloads), 3)
        self.assertGreater(dropped, 0)
        # After recovery the file must be appendable again, not just readable.
        w2 = segments.SegmentWriter(path)
        w2.append(b"batch-after-recovery", compress.CODEC_NONE)
        w2.close()
        payloads2, _good, _t = segments.read_segment(path)
        self.assertEqual(payloads2[-1], b"batch-after-recovery")

    def test_magic_mismatch_is_loud(self):
        root = self.tmp()
        path = segments.segment_path(root, 0)
        path.write_bytes(b"NOTTITAN" + b"\x00" * 8)
        with self.assertRaises(segments.SegmentCorrupt):
            segments.read_segment(path)


# ==========================================================================
# Codec and compression
# ==========================================================================
BLOB = bytes(range(16))
ROOT = bytes(range(16, 32))


def batch_of(facts, ext=1, ver=1):
    """A fact batch is self-describing: it carries the blob it was extracted
    from, the extractor id and version, and the merkle root it was current for.
    That is what lets a segment be replayed without the manifest."""
    return {"blob": BLOB, "extract": ext, "version": ver, "root": ROOT, "facts": facts}


class TestCodec(unittest.TestCase):
    def test_roundtrip_random_batches(self):
        rnd = random.Random(SEED)
        for trial in range(200):
            facts = {}
            for p in range(rnd.randint(1, 5)):
                arity = rnd.randint(1, 5)
                facts[f"pred{p}"] = [
                    tuple(rnd.randint(0, 100000) for _ in range(arity))
                    for _ in range(rnd.randint(1, 30))
                ]
            with self.subTest(trial=trial):
                got = codec.unpack_batch(codec.pack_batch(batch_of(facts)))
                self.assertEqual(
                    {k: sorted(v) for k, v in got["facts"].items()},
                    {k: sorted(v) for k, v in facts.items()},
                )

    def test_envelope_survives(self):
        got = codec.unpack_batch(codec.pack_batch(batch_of({"p": [(1, 2)]}, ext=2, ver=7)))
        self.assertEqual(got["blob"], BLOB)
        self.assertEqual(got["root"], ROOT)
        self.assertEqual((got["extract"], got["version"]), (2, 7))

    def test_negatives_roundtrip(self):
        """Zigzag, because a plain varint cannot hold -1 and line deltas from
        git numstat are the one place negatives show up."""
        facts = {"delta": [(-7, 12), (0, 0), (-1, -1)]}
        got = codec.unpack_batch(codec.pack_batch(batch_of(facts)))
        self.assertEqual(sorted(got["facts"]["delta"]), sorted(facts["delta"]))

    def test_float_is_rejected(self):
        """Floats must never reach the ledger -- derived scores live in the
        disposable view cache. int() would silently truncate 0.4375 to 0, so a
        loud failure here is the point, not a limitation."""
        with self.assertRaises((ValueError, TypeError)):
            codec.pack_batch(batch_of({"risk": [(1, 2, 0.4375)]}))

    def test_ragged_arity_is_rejected(self):
        with self.assertRaises(ValueError):
            codec.pack_batch(batch_of({"p": [(1, 2), (3,)]}))

    def test_empty_batch(self):
        got = codec.unpack_batch(codec.pack_batch(batch_of({})))
        self.assertEqual(got["facts"], {})
        self.assertEqual(got["blob"], BLOB)

    def test_denser_than_json(self):
        """The custom codec has to earn its existence. If it is not clearly
        denser than the stdlib option, delete it and use json."""
        import json

        facts = {"calls": [(i, i + 1, i + 2, i + 3) for i in range(2000)]}
        mine = len(codec.pack_batch(batch_of(facts)))
        theirs = len(
            json.dumps({k: [list(r) for r in v] for k, v in facts.items()}).encode()
        )
        self.assertLess(mine, theirs / 2, f"codec {mine}B vs json {theirs}B")


class TestCompress(unittest.TestCase):
    def test_roundtrip_all_codecs(self):
        data = b"fact fact fact " * 200
        for cid in (compress.CODEC_NONE, compress.CODEC_ZLIB):
            with self.subTest(codec=cid):
                got_id, blob = compress.compress(data, cid)
                self.assertEqual(compress.decompress(got_id, blob), data)

    def test_tiny_payload_stays_uncompressed(self):
        cid, blob = compress.compress(b"tiny")
        self.assertEqual(cid, compress.CODEC_NONE)
        self.assertEqual(blob, b"tiny")


# ==========================================================================
# Merkle
# ==========================================================================
class TestMerkle(unittest.TestCase):
    def files(self):
        return [
            ("app/api.py", hashing.hash_text("api")),
            ("app/session.py", hashing.hash_text("session")),
            ("tests/test_api.py", hashing.hash_text("test")),
        ]

    def test_order_independent(self):
        """Walk order depends on the filesystem. If the root depended on it,
        the warm-cache path would miss on machines that enumerate differently."""
        f = self.files()
        root_a, _ = merkle.build_root(f)
        rnd = random.Random(SEED)
        for _ in range(20):
            shuffled = f[:]
            rnd.shuffle(shuffled)
            self.assertEqual(merkle.build_root(shuffled)[0], root_a)

    def test_content_change_moves_root(self):
        f = self.files()
        root_a, _ = merkle.build_root(f)
        f[1] = ("app/session.py", hashing.hash_text("session v2"))
        self.assertNotEqual(merkle.build_root(f)[0], root_a)

    def test_rename_moves_root(self):
        f = self.files()
        root_a, _ = merkle.build_root(f)
        f[0] = ("app/routes.py", f[0][1])
        self.assertNotEqual(
            merkle.build_root(f)[0], root_a, "path must be part of the digest"
        )

    def test_empty(self):
        root, dirs = merkle.build_root([])
        self.assertEqual(len(root), hashing.DIGEST_SIZE)


# ==========================================================================
# Python extractor
# ==========================================================================
SAMPLE = '''
from .errors import AppError
import os.path

MAX = 10


class Base:
    def __init__(self):
        self.n = 0

    def run(self):
        return self.step()

    def step(self):
        return 1


class Child(Base):
    def step(self):
        if self.n > 0 and MAX:
            return 2
        return 3


def main():
    Child().run()
'''


class TestPyExtract(TmpMixin, unittest.TestCase):
    def setUp(self):
        self.i = Interner(self.tmp())
        self.addCleanup(self.i.close)
        self.f = pyextract.extract(SAMPLE, "app/core.py", self.i, SAMPLE.count("\n"))

    def rows(self, pred):
        return {
            tuple(self.i.resolve(v) if isinstance(v, int) else v for v in r)
            for r in self.f.get(pred, [])
        }

    def names(self, pred, col=1):
        return {self.i.resolve(r[col]) for r in self.f.get(pred, [])}

    def test_defines_are_qualified(self):
        got = self.names("defines")
        self.assertIn("Base.run", got)
        self.assertIn("Child.step", got)
        self.assertIn("Base.step", got)
        self.assertIn(
            "Base.step",
            got,
            "unqualified names would collide Base.step with Child.step",
        )

    def test_relative_import_resolved_to_absolute(self):
        targets = {self.i.resolve(r[1]) for r in self.f["imports_symbol"]}
        self.assertIn("app.errors", targets, "`from .errors` must become app.errors")

    def test_plain_import_and_root(self):
        self.assertIn("os.path", self.names("imports"))
        roots = {self.i.resolve(r[2]) for r in self.f["importroot"]}
        self.assertIn("os", roots)
        self.assertIn("app", roots)

    def test_selfcall_is_separate_from_callsite(self):
        pairs = {(self.i.resolve(r[1]), self.i.resolve(r[2])) for r in self.f["selfcall"]}
        self.assertIn(("Base.run", "step"), pairs)

    def test_dunder_is_an_entrypoint(self):
        """Regression: without this, every __init__ in the codebase is dead."""
        kinds = {
            (self.i.resolve(r[1]), self.i.resolve(r[2])) for r in self.f["entrypoint"]
        }
        self.assertIn(("Base.__init__", "dunder"), kinds)
        self.assertIn(("main", "main"), kinds)

    def test_inheritance(self):
        pairs = {(self.i.resolve(r[1]), self.i.resolve(r[2])) for r in self.f["inherits"]}
        self.assertIn(("Child", "Base"), pairs)

    def test_boolop_counts_toward_complexity(self):
        cx = {r[0]: r[1] for r in self.f["complexity"]}
        self.assertGreater(list(cx.values())[0], 1)

    def test_syntax_error_yields_a_fact_not_an_exception(self):
        """One unparseable file must not abort the index. It must show up as a
        row in `unresolved` so it is visible in the coverage report."""
        f = pyextract.extract("def broken(:\n", "bad.py", self.i, 1)
        reasons = {self.i.resolve(r[3]) for r in f["unresolved"]}
        self.assertEqual(reasons, {base.REASON_PARSE_ERROR})
        self.assertIn("complexity", f)

    def test_extract_key_separates_identical_content(self):
        """Two byte-identical files in different packages must not share cached
        facts, because `from . import x` means different things in each."""
        h = hashing.hash_text("from . import db")
        self.assertNotEqual(
            base.extract_key(h, "a.pkg.x"), base.extract_key(h, "b.pkg.x")
        )
        self.assertEqual(base.extract_key(h, "a.pkg.x"), base.extract_key(h, "a.pkg.x"))


class TestModuleMap(unittest.TestCase):
    """Regression: Titan scored 0.0 import resolution on its own source tree
    because src/titan/codec.py was named src.titan.codec."""

    def test_src_layout(self):
        paths = [
            "src/titan/__init__.py",
            "src/titan/codec.py",
            "src/titan/extract/__init__.py",
            "src/titan/extract/base.py",
            "tests/test_titan.py",
            "setup.py",
        ]
        m = base.module_map(paths)
        self.assertEqual(m["src/titan/codec.py"], ("titan.codec", False))
        self.assertEqual(m["src/titan/__init__.py"], ("titan", True))
        self.assertEqual(m["src/titan/extract/base.py"], ("titan.extract.base", False))
        self.assertEqual(m["setup.py"], ("setup", False))
        self.assertEqual(
            m["tests/test_titan.py"],
            ("test_titan", False),
            "a directory without __init__.py is not a package",
        )

    def test_flat_layout_unchanged(self):
        m = base.module_map(["app/__init__.py", "app/api.py", "app/sub/mod.py"])
        self.assertEqual(m["app/api.py"], ("app.api", False))
        self.assertEqual(
            m["app/sub/mod.py"],
            ("app.sub.mod", False),
            "PEP 420: sub/ needs no __init__.py to be app.sub",
        )

    def test_loose_script_beside_a_package(self):
        m = base.module_map(["app/__init__.py", "app/api.py", "manage.py"])
        self.assertEqual(m["manage.py"], ("manage", False))

    def test_nested_namespace_two_deep(self):
        m = base.module_map(
            ["lib/python/pkg/__init__.py", "lib/python/pkg/sub/__init__.py",
             "lib/python/pkg/sub/x.py"]
        )
        self.assertEqual(m["lib/python/pkg/sub/x.py"], ("pkg.sub.x", False))


class TestGitParse(unittest.TestCase):
    SEP = gitextract.SEP

    def log(self, *commits):
        return "".join(commits)

    def test_parse_numstat(self):
        raw = (
            f"{self.SEP}abc123\x00Saranraj U\x001700000000\n"
            "10\t2\tapp/session.py\x00"
            "1\t0\tapp/telemetry.py\x00"
        )
        got = gitextract.parse_log(raw)
        self.assertEqual(len(got), 1)
        sha, author, ts, files = got[0]
        self.assertEqual(sha, "abc123")
        self.assertEqual(author, "Saranraj U")
        self.assertEqual(ts, 1700000000)
        self.assertEqual(
            sorted(files), [("app/session.py", 10, 2), ("app/telemetry.py", 1, 0)]
        )

    def test_binary_files_report_zero_not_crash(self):
        raw = f"{self.SEP}sha\x00A\x001700000000\n" "-\t-\tlogo.png\x00"
        (_sha, _a, _ts, files) = gitextract.parse_log(raw)[0]
        self.assertEqual(files, [("logo.png", 0, 0)])

    def test_empty_log(self):
        self.assertEqual(gitextract.parse_log(""), [])


class TestLayers(TmpMixin, unittest.TestCase):
    def test_longest_prefix_wins(self):
        repo = self.tmp()
        (repo / "titan.layers").write_text(
            "app = 2\napp/errors.py = 1\ntests = 9\n", encoding="utf-8"
        )
        layers = filefacts.read_layers(repo)
        self.assertEqual(layers[0][0], "app/errors.py", "longest prefix must sort first")

    def test_missing_file_means_no_layering(self):
        self.assertEqual(filefacts.read_layers(self.tmp()), [])


# ==========================================================================
# Datalog engine -- where a silent bug is most likely and most expensive.
# ==========================================================================
class DL(TmpMixin, unittest.TestCase):
    def run_program(self, text, facts, provenance=False):
        i = Interner(self.tmp())
        self.addCleanup(i.close)
        eng = Engine(load_program(text, i), i, provenance=provenance)
        eng.load_facts(facts)
        eng.run()
        return eng, i


class TestDatalog(DL):
    def test_transitive_closure(self):
        eng, _ = self.run_program(
            ".decl edge(a, b)\n"
            "reach(X, Y) :- edge(X, Y).\n"
            "reach(X, Z) :- edge(X, Y), reach(Y, Z).\n",
            {"edge": [(1, 2), (2, 3), (3, 4)]},
        )
        self.assertEqual(
            sorted(eng.rels["reach"].rows),
            [(1, 2), (1, 3), (1, 4), (2, 3), (2, 4), (3, 4)],
        )

    def test_cycle_terminates(self):
        """Circular imports are normal in real Python. A naive fixpoint that
        does not deduplicate would spin here forever."""
        eng, _ = self.run_program(
            ".decl edge(a, b)\n"
            "reach(X, Y) :- edge(X, Y).\n"
            "reach(X, Z) :- edge(X, Y), reach(Y, Z).\n"
            "cyc(X) :- reach(X, X).\n",
            {"edge": [(1, 2), (2, 3), (3, 1)]},
        )
        self.assertEqual(len(eng.rels["reach"].rows), 9)
        self.assertEqual(sorted(eng.rels["cyc"].rows), [(1,), (2,), (3,)])

    def test_negation_is_stratified(self):
        eng, _ = self.run_program(
            ".decl p(a)\n.decl q(a)\nr(X) :- p(X), !q(X).\n",
            {"p": [(1,), (2,), (3,)], "q": [(2,)]},
        )
        self.assertEqual(sorted(eng.rels["r"].rows), [(1,), (3,)])

    def test_negation_inside_a_cycle_is_rejected_at_load(self):
        """This is the check that lets me trust `dead/2`. Recursion through
        negation has no well-defined least fixpoint; the engine must refuse it
        rather than produce whichever answer the iteration order lands on."""
        with self.assertRaises(StratificationError):
            self.run_program(".decl q(a)\np(X) :- q(X), !p(X).\n", {"q": [(1,)]})

    def test_arity_mismatch_is_rejected_at_load(self):
        from titan.datalog.engine import DatalogError

        with self.assertRaises((DatalogError, StratificationError)):
            self.run_program(".decl p(a, b)\np(X) :- q(X).\n", {"q": [(1,)]})

    def test_aggregate_counts_distinct_bindings(self):
        """THE bug this project is most likely to ship.

        One file, 40 commits, one author. Counting the joined body counts
        commits (40). Counting distinct author bindings counts authors (1).
        Every risk score depends on getting this right, and both answers look
        equally plausible in the output.
        """
        text = (
            ".decl commit(c, author, ts#)\n"
            ".decl changed(c, path, added#, deleted#)\n"
            ".decl file(f, path, lang, loc#)\n"
            "touched(C, F) :- changed(C, P, _, _), file(F, P, _, _).\n"
            "touched_by(F, A) :- touched(C, F), commit(C, A, _).\n"
            "authors(F, X) :- file(F, _, _, _), X = count { touched_by(F, A) }.\n"
            "naive(F, X) :- file(F, _, _, _), X = count { touched(C, F), commit(C, A, _) }.\n"
            "churn(F, X) :- file(F, _, _, _), X = count { touched(C, F) }.\n"
        )
        facts = {
            "file": [(1, 2, 3, 100)],
            "commit": [(1000 + n, 7, 1700000000 + n) for n in range(40)],
            "changed": [(1000 + n, 2, 3, 1) for n in range(40)],
        }
        eng, _ = self.run_program(text, facts)
        self.assertEqual(sorted(eng.rels["authors"].rows), [(1, 1)], "one author")
        self.assertEqual(sorted(eng.rels["churn"].rows), [(1, 40)], "forty commits")
        self.assertEqual(
            sorted(eng.rels["naive"].rows), [(1, 40)], "the wrong way, kept as a witness"
        )

    def test_min_and_sum(self):
        eng, _ = self.run_program(
            ".decl path(a, b, d#)\n"
            "dist(F, G, D) :- path(F, G, _), D = min L { path(F, G, L) }.\n"
            "tot(F, S) :- path(F, _, _), S = sum L { path(F, G, L) }.\n",
            {"path": [(1, 2, 3), (1, 2, 1), (1, 3, 5)]},
        )
        self.assertEqual(sorted(eng.rels["dist"].rows), [(1, 2, 1), (1, 3, 5)])
        # sum is over DISTINCT inner bindings: 3 + 1 + 5
        self.assertEqual(sorted(eng.rels["tot"].rows), [(1, 9)])

    def test_empty_aggregate_is_undefined_not_zero(self):
        """min of nothing is not 0. Returning 0 would make a file with no
        history look infinitely close to everything."""
        eng, _ = self.run_program(
            ".decl node(a)\n.decl edge(a, b, w#)\n"
            "best(N, D) :- node(N), D = min W { edge(N, _, W) }.\n",
            {"node": [(1,), (2,)], "edge": [(1, 9, 4)]},
        )
        self.assertEqual(sorted(eng.rels["best"].rows), [(1, 4)])

    def test_string_constants_are_interned_consistently(self):
        i = Interner(self.tmp())
        self.addCleanup(i.close)
        eng = Engine(
            load_program(
                '.decl defines(f, n, kind, line#, endline#)\n'
                'cls(F, N) :- defines(F, N, "class", _, _).\n',
                i,
            ),
            i,
        )
        eng.load_facts(
            {
                "defines": [
                    (1, 2, i.intern("class"), 1, 5),
                    (1, 3, i.intern("function"), 7, 9),
                ]
            }
        )
        eng.run()
        self.assertEqual(sorted(eng.rels["cls"].rows), [(1, 2)])

    def test_divide_by_zero_yields_zero_not_a_crash(self):
        eng, _ = self.run_program(
            ".decl v(a, n#)\nr(A, X) :- v(A, N), X = 1.0 / N.\n",
            {"v": [(1, 0), (2, 4)]},
        )
        got = dict((r[0], r[1]) for r in eng.rels["r"].rows)
        self.assertEqual(got[1], 0.0)
        self.assertAlmostEqual(got[2], 0.25)

    def test_provenance_reaches_base_facts(self):
        eng, _ = self.run_program(
            ".decl edge(a, b)\n"
            "reach(X, Y) :- edge(X, Y).\n"
            "reach(X, Z) :- edge(X, Y), reach(Y, Z).\n",
            {"edge": [(1, 2), (2, 3)]},
            provenance=True,
        )
        tree = prov.proof_tree(eng, "reach", (1, 3))
        self.assertEqual(tree["kind"], "derived")
        leaves = prov.leaf_facts(tree)
        self.assertEqual(len(leaves), 2, "a 2-hop path rests on exactly 2 edges")
        self.assertTrue(all(l.startswith("edge(") for l in leaves))

    def test_numeric_columns_are_not_resolved_as_symbols(self):
        """Regression: proofs printed depth 1 as the symbol interned at id 1."""
        i = Interner(self.tmp())
        self.addCleanup(i.close)
        i.intern("zero")
        i.intern("a-symbol-that-must-not-appear")
        eng = Engine(
            load_program(
                ".decl edge(a, b)\npath(X, Y, 1) :- edge(X, Y).\n", i
            ),
            i,
            provenance=True,
        )
        eng.load_facts({"edge": [(0, 0)]})
        eng.run()
        row = next(iter(eng.rels["path"].rows))
        rendered = prov.proof_tree(eng, "path", row)["fact"]
        self.assertIn("1)", rendered)
        self.assertNotIn("a-symbol-that-must-not-appear", rendered)


# ==========================================================================
# The real rule file must load and stratify. If core.dl is broken, nothing
# else matters, and it is not covered by any unit test above.
# ==========================================================================
class TestRealRules(TmpMixin, unittest.TestCase):
    def test_core_dl_loads_and_stratifies(self):
        i = Interner(self.tmp())
        self.addCleanup(i.close)
        text = config.rules_path(HERE.parent).read_text(encoding="utf-8")
        eng = Engine(load_program(text, i), i)
        self.assertGreater(len(eng.strata), 5)
        for pred in ("risk", "dead", "cycle", "hotspot", "coupled", "blast"):
            self.assertTrue(
                any(r.head.pred == pred for r in eng.program.rules),
                f"{pred} disappeared from core.dl",
            )

    def test_stat_tags_reference_real_predicates(self):
        i = Interner(self.tmp())
        self.addCleanup(i.close)
        prog = load_program(config.rules_path(HERE.parent).read_text(encoding="utf-8"), i)
        heads = {r.head.pred for r in prog.rules} | set(prog.decls)
        for tag, (pred, _col) in prog.stats.items():
            self.assertIn(pred, heads, f".stat {tag} points at unknown {pred}")


# ==========================================================================
# End to end, on a real git repository.
# ==========================================================================
FIXTURE = {
    "app/__init__.py": "from .session import Session\n\n__all__ = [\"Session\"]\n",
    "app/session.py": "TIMEOUT = 30\n\n\nclass Session:\n    def __init__(self, dsn):\n        self.dsn = dsn\n\n    def connect(self):\n        return self\n\n    def orphan(self):\n        return 1\n",
    "app/api.py": "from app import Session\nfrom app.telemetry import record\n\n\ndef handler(dsn):\n    s = Session(dsn)\n    s.connect()\n    record(\"ok\")\n    return True\n",
    "app/telemetry.py": "EVENTS = []\n\n\ndef record(name):\n    EVENTS.append(name)\n",
    "tests/test_api.py": "from app.api import handler\n\n\ndef test_handler():\n    assert handler(\"x\")\n",
}


class TestEndToEnd(TmpMixin, unittest.TestCase):
    def repo(self) -> Path:
        root = self.tmp()
        env = dict(os.environ)
        env.update(
            GIT_AUTHOR_NAME="A",
            GIT_AUTHOR_EMAIL="a@x",
            GIT_COMMITTER_NAME="A",
            GIT_COMMITTER_EMAIL="a@x",
        )

        def git(*a):
            subprocess.run(
                ["git", "-C", str(root), *a], check=True, capture_output=True, env=env
            )

        for rel, text in FIXTURE.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        git("init", "-q", "-b", "main")
        git("config", "user.name", "A")
        git("config", "user.email", "a@x")
        git("add", "-A")
        git("commit", "-q", "-m", "init")
        # session.py and telemetry.py change together, twice, with NO code
        # relationship between them. This is the entire hypothesis of the
        # product, expressed as a fixture.
        for n in (1, 2):
            (root / "app/session.py").write_text(
                FIXTURE["app/session.py"].replace("30", str(30 + n)), encoding="utf-8"
            )
            (root / "app/telemetry.py").write_text(
                FIXTURE["app/telemetry.py"] + f"\nVERSION = {n}\n", encoding="utf-8"
            )
            git("add", "-A")
            git("commit", "-q", "-m", f"pair change {n}")
        return root

    def test_index_derive_and_impact(self):
        root = self.repo()
        t = Titan(root)
        self.addCleanup(t.close)
        stats = t.index()
        self.assertEqual(stats["files"], len(FIXTURE))
        self.assertGreater(stats["facts"], 20)
        self.assertEqual(stats["recovered_bytes"], 0)

        cov = t.coverage()
        self.assertEqual(
            cov["resolution_rate"], 1.0, "every internal import in the fixture resolves"
        )

        # The headline claim.
        impact = t.impact("app/session.py", limit=10)
        by_file = {r["file"]: r for r in impact["results"]}
        self.assertIn(
            "app/telemetry.py",
            by_file,
            "a file with no import and no call edge, found by history alone",
        )
        self.assertEqual(
            by_file["app/telemetry.py"]["channels"],
            ["historical"],
            "if this ever gains a static channel, the graph is inventing edges",
        )
        self.assertIn("app/api.py", by_file)
        self.assertIn("static", by_file["app/api.py"]["channels"])

    def test_warm_reindex_reuses_everything(self):
        root = self.repo()
        t = Titan(root)
        self.addCleanup(t.close)
        t.index()
        again = t.index()
        self.assertEqual(
            again["extracted"], 0, "nothing changed, so nothing may be re-extracted"
        )
        self.assertEqual(again["reused"], len(FIXTURE) + 1)  # +1 for git

    def test_edit_reextracts_only_that_file(self):
        root = self.repo()
        t = Titan(root)
        self.addCleanup(t.close)
        t.index()
        (root / "app/telemetry.py").write_text(
            FIXTURE["app/telemetry.py"] + "\ndef flush():\n    EVENTS.clear()\n",
            encoding="utf-8",
        )
        after = t.index()
        self.assertEqual(after["extracted"], 1, "one edited file, one extraction")

    def test_dead_code_excludes_dunders_and_finds_the_orphan(self):
        root = self.repo()
        t = Titan(root)
        self.addCleanup(t.close)
        t.index()
        dead = {r["symbol"] for r in t.dead()["results"]}
        self.assertIn("Session.orphan", dead)
        self.assertNotIn("Session.__init__", dead, "dunders are interpreter entrypoints")
        self.assertNotIn("handler", dead, "reachable from the test")

    def test_proof_for_every_impact_row(self):
        """Success criterion S-7: no answer without a derivation."""
        root = self.repo()
        t = Titan(root)
        self.addCleanup(t.close)
        t.index()
        res = t.impact("app/session.py", limit=10, why=True)
        self.assertTrue(res["results"])
        for row in res["results"]:
            self.assertEqual(row["proof"]["kind"], "derived")
            self.assertTrue(prov.leaf_facts(row["proof"]), "proof must bottom out")

    def test_missing_index_is_exit_2_not_a_traceback(self):
        from titan.cli import main

        root = self.tmp()
        self.assertEqual(main(["--repo", str(root), "hotspots"]), 2)


# ==========================================================================
# Architecture test. The layering rule is only real if something checks it.
# ==========================================================================
class TestLayering(unittest.TestCase):
    FORBIDDEN = [
        ("extract", "query"),
        ("extract", "datalog"),
        ("datalog", "extract"),
        ("datalog", "ledger"),
        ("ingest", "datalog"),
        ("ledger", "datalog"),
    ]

    def test_no_upward_imports(self):
        src = HERE.parent / "src" / "titan"
        for lower, higher in self.FORBIDDEN:
            for path in (src / lower).glob("*.py"):
                text = path.read_text(encoding="utf-8")
                for m in re.finditer(r"^\s*(?:from|import)\s+([\w.]+)", text, re.M):
                    mod = m.group(1).lstrip(".")
                    self.assertFalse(
                        mod.startswith(higher) or f".{higher}" in m.group(1),
                        f"{path.name} imports {higher}: {lower} may not depend on it",
                    )

    def test_core_does_not_import_python_extractor(self):
        """Phase 6: Core reasoning, Datalog engine, parser, ledger, and hashing
        must not import or depend on language-specific extractors."""
        src = HERE.parent / "src" / "titan"
        core_dirs = ["datalog", "ledger", "narrate"]
        for cdir in core_dirs:
            for path in (src / cdir).glob("*.py"):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("pyextract", text)
                self.assertNotIn("PythonExtractor", text)

    def test_no_network_imports_anywhere(self):
        """NFR: zero network syscalls. The cheapest enforcement is to forbid the
        modules that could make one. A grep is not a sandbox, but it catches
        the realistic failure -- me adding `requests` for one convenience.
        """
        banned = {"socket", "http", "urllib", "requests", "httpx", "ftplib", "smtplib"}
        allowed = {"narrate/backend.py"}
        src = HERE.parent / "src" / "titan"
        for path in src.rglob("*.py"):
            if path.relative_to(src).as_posix() in allowed:
                continue
            text = path.read_text(encoding="utf-8")
            for m in re.finditer(r"^\s*(?:from|import)\s+([\w.]+)", text, re.M):
                self.assertNotIn(
                    m.group(1).split(".")[0],
                    banned,
                    f"{path.relative_to(src)} imports {m.group(1)}",
                )


class TestNarrator(unittest.TestCase):
    """The narrator is the only component allowed to be wrong, so it is the one
    component whose containment must be tested. Every test here runs with NO model
    installed, which is the point: if the guard needed a model to be verified, it
    could not be verified on CI or on a machine that never pulled one.
    """

    FACTS = [
        "- app/telemetry.py (risk 0.4406, channels: historical)",
        "commit 9f2 changed app/api.py",
        "commit 9f2 changed app/telemetry.py",
        "defines app/api.py handle_request function",
    ]

    def test_verified_sentence_survives(self):
        from titan.narrate import filter_text

        got = filter_text(
            "app/telemetry.py changed alongside app/api.py in commit 9f2.", self.FACTS
        )
        self.assertFalse(got["suppressed"])
        self.assertEqual(got["kept"], 1)
        self.assertEqual(got["dropped"], [])

    def test_invented_path_is_deleted_not_flagged(self):
        """A warning beside a wrong sentence still leaves it on screen, and people
        read the sentence rather than the warning. So it must be gone.
        """
        from titan.narrate import filter_text

        text = (
            "app/telemetry.py changed alongside app/api.py in commit 9f2. "
            "It also depends on app/auth.py for session handling."
        )
        got = filter_text(text, self.FACTS)
        self.assertNotIn("auth", got["text"])
        self.assertEqual(len(got["dropped"]), 1)
        self.assertIn("app/auth.py", got["dropped"][0]["unverifiable"])

    def test_fabricated_precision_is_caught(self):
        """0.44 is not 0.4406. Rounding a proven number is inventing a new one."""
        from titan.narrate import filter_text

        got = filter_text("The risk score is 0.44 for app/telemetry.py.", self.FACTS)
        self.assertTrue(got["suppressed"] or got["kept"] == 0)

    def test_majority_hallucination_suppresses_everything(self):
        """A model that invents six times out of ten is the wrong model, and the
        honest output is no output rather than a lucky sentence.
        """
        from titan.narrate import filter_text

        text = (
            "app/telemetry.py changed alongside app/api.py. "
            "The service_layer calls into billing/stripe.py. "
            "See also src/legacy/orm.py and the retry_policy module."
        )
        got = filter_text(text, self.FACTS)
        self.assertTrue(got["suppressed"])
        self.assertEqual(got["text"], "")
        self.assertEqual(got["kept"], 0)

    def test_ordinary_english_is_not_treated_as_an_identifier(self):
        """If plain words were checked, the guard would delete everything and be a
        mute button rather than a filter.
        """
        from titan.narrate import filter_text

        got = filter_text(
            "These files tend to be modified together during a release.", self.FACTS
        )
        self.assertFalse(got["suppressed"])
        self.assertEqual(got["kept"], 1)

    def test_remote_model_url_is_refused(self):
        """The privacy claim is false the moment a config file can point this at
        someone else's cloud. Refuse, and refuse loudly -- never fall back to a
        default, because then the user thinks they are local when they are not.
        """
        from titan.narrate import NonLoopbackModel, resolve_url

        for bad in (
            "http://api.openai.com/v1",
            "http://192.168.1.50:11434",
            "https://example.com",
            "ftp://127.0.0.1",
        ):
            with self.assertRaises(NonLoopbackModel, msg=bad):
                resolve_url(bad)

    def test_loopback_model_url_is_accepted(self):
        from titan.narrate import resolve_url

        self.assertEqual(resolve_url("http://127.0.0.1:11434/"), "http://127.0.0.1:11434")
        self.assertEqual(resolve_url("http://localhost:11434"), "http://localhost:11434")

    def test_prompt_contains_only_given_facts(self):
        from titan.narrate import build

        rows = [
            {
                "file": "app/telemetry.py",
                "risk": 0.4406,
                "channels": ["historical"],
                "facts": ["commit 9f2 changed app/telemetry.py"],
            }
        ]
        prompt, facts = build("app/api.py", rows)
        self.assertIn("app/api.py", prompt)
        self.assertIn("commit 9f2 changed app/telemetry.py", prompt)
        self.assertIn("TARGET FILE: app/api.py", facts)
        # The source code must never reach the prompt. If it did, the model would
        # be analysing rather than phrasing, and its output would be unverified.
        self.assertNotIn("def ", prompt)

    def test_analysis_path_never_imports_the_narrator(self):
        """Direction of dependency IS the safety argument. If the engine needed the
        narrator, a hallucinating component would be load-bearing.
        """
        src = HERE.parent / "src" / "titan"
        for sub in ("datalog", "extract", "ledger", "ingest", "query"):
            for path in (src / sub).rglob("*.py"):
                text = path.read_text(encoding="utf-8")
                for m in re.finditer(r"^\s*(?:from|import)\s+([\w.]+)", text, re.M):
                    self.assertNotIn(
                        "narrate",
                        m.group(1),
                        f"{path.relative_to(src)} imports the narrator",
                    )

    def test_narrator_is_the_only_network_capable_file(self):
        """The allowlist in test_no_network_imports_anywhere is only meaningful if
        it stays at one entry. This asserts the count, so adding a second
        network-capable file breaks the build and has to be argued for.
        """
        banned = ("socket", "http", "urllib", "requests", "httpx")
        src = HERE.parent / "src" / "titan"
        offenders = []
        for path in src.rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            for m in re.finditer(r"^\s*(?:from|import)\s+([\w.]+)", text, re.M):
                if m.group(1).split(".")[0] in banned:
                    offenders.append(path.relative_to(src).as_posix())
                    break
        self.assertEqual(offenders, ["narrate/backend.py"])


class TestEvalHarness(unittest.TestCase):
    """Both of my first evaluation results were wrong and both looked fine.

    These lock down the two mistakes. Neither bug crashed anything -- one
    reported 1.0000 and one reported 0.0000, and both are numbers a person reads
    straight past.
    """

    def _mod(self):
        import importlib.util
        from pathlib import Path as P

        path = P(__file__).resolve().parents[1] / "eval" / "evaluate.py"
        spec = importlib.util.spec_from_file_location("titan_eval_harness", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_metrics_counts_hits_not_positions(self):
        m = self._mod()
        got = m.metrics(["a", "x", "c", "y", "z"], {"a", "c"})
        self.assertEqual(got["r@5"], 1.0)
        self.assertAlmostEqual(got["p@5"], 2 / 5)
        self.assertEqual(got["mrr"], 1.0)

    def test_metrics_zero_when_nothing_found(self):
        m = self._mod()
        got = m.metrics(["x", "y"], {"a"})
        self.assertEqual(got["r@5"], 0.0)
        self.assertEqual(got["mrr"], 0.0)

    def test_metrics_mrr_uses_first_hit_rank(self):
        m = self._mod()
        got = m.metrics(["x", "y", "a"], {"a"})
        self.assertAlmostEqual(got["mrr"], 1 / 3)

    def test_static_baseline_reads_dist_in_the_right_direction(self):
        """dist(G, F, D): G reaches F, so G is what breaks when F changes.

        Querying dist(seed, ...) instead gave recall 0.0000 on every metric,
        which reads as a real finding rather than a bug. The only reason I caught
        it was that combined Titan reported a static channel on 40% of its hits
        at the same time, and both cannot be true.
        """
        import types

        m = self._mod()
        seed = 1
        rel = types.SimpleNamespace(rows=[
            (10, seed, 2),   # mod10 -> seed at distance 2, a real dependent
            (11, seed, 1),   # mod11 -> seed at distance 1, closer
            (seed, 12, 1),   # seed -> mod12, the WRONG direction
        ])
        fake = types.SimpleNamespace(
            engine=lambda provenance=False: types.SimpleNamespace(rels={"dist": rel}),
            ledger=types.SimpleNamespace(
                interner=types.SimpleNamespace(resolve=lambda v: f"f{v}")
            ),
        )
        got = m.dist_ranking(fake, seed)
        self.assertEqual(got, ["f11", "f10"], "closest dependent must rank first")
        self.assertNotIn("f12", got, "reverse-direction edge must not appear")



# ==========================================================================
# Repository root discovery and nested directory tests (Spec Section 10).
# ==========================================================================
class TestRepositoryRootDiscovery(unittest.TestCase):
    def tmp(self) -> Path:
        d = Path(tempfile.mkdtemp(prefix="titan-root-test-"))
        self.addCleanup(lambda: shutil.rmtree(d, ignore_errors=True))
        return d

    def create_git_repo(self) -> Path:
        root = self.tmp()
        (root / ".git").mkdir()
        (root / "src" / "pkg").mkdir(parents=True)
        (root / "scripts").mkdir(parents=True)
        (root / "src" / "pkg" / "__init__.py").write_text("from .mod import helper\n", encoding="utf-8")
        (root / "src" / "pkg" / "mod.py").write_text("def helper():\n    return 42\n", encoding="utf-8")
        (root / "scripts" / "run.py").write_text("from pkg.mod import helper\nhelper()\n", encoding="utf-8")
        return root

    def test_root_directory(self):
        """Test A: Running Titan from repo/ resolves repo/."""
        root = self.create_git_repo()
        resolved, disc_from, src = gitextract.resolve_repo(None, start=root)
        self.assertEqual(resolved, root)
        self.assertIsNone(disc_from)
        self.assertEqual(src, "git")

    def test_nested_directory(self):
        """Test B: Running from repo/scripts/ resolves repo/."""
        root = self.create_git_repo()
        nested = root / "scripts"
        resolved, disc_from, src = gitextract.resolve_repo(None, start=nested)
        self.assertEqual(resolved, root)
        self.assertEqual(disc_from, nested)
        self.assertEqual(src, "git")

    def test_deeply_nested_directory(self):
        """Test C: Running from repo/src/package/module/ resolves repo/."""
        root = self.create_git_repo()
        deep = root / "src" / "pkg"
        resolved, disc_from, src = gitextract.resolve_repo(None, start=deep)
        self.assertEqual(resolved, root)
        self.assertEqual(disc_from, deep)
        self.assertEqual(src, "git")

    def test_no_git_repository(self):
        """Test D: Standalone directory with no .git resolves to that directory as fallback."""
        plain = self.tmp() / "standalone"
        plain.mkdir()
        resolved, disc_from, src = gitextract.resolve_repo(None, start=plain)
        self.assertEqual(resolved, plain)
        self.assertIsNone(disc_from)
        self.assertEqual(src, "cwd")

    def test_explicit_repository_path(self):
        """Test E: An explicit --repo path overrides automatic discovery."""
        root = self.create_git_repo()
        other = self.tmp()
        (other / ".git").mkdir()
        resolved, disc_from, src = gitextract.resolve_repo(root / "scripts", start=other)
        self.assertEqual(resolved, (root / "scripts").resolve())
        self.assertIsNone(disc_from)
        self.assertEqual(src, "explicit")

    def test_nested_git_repositories(self):
        """Test F: The nearest .git root wins."""
        parent = self.tmp()
        (parent / ".git").mkdir()
        child = parent / "project"
        child.mkdir()
        (child / ".git").mkdir()
        deep = child / "src"
        deep.mkdir()

        resolved, disc_from, src = gitextract.resolve_repo(None, start=deep)
        self.assertEqual(resolved, child, "nearest git root must be chosen")
        self.assertEqual(disc_from, deep)
        self.assertEqual(src, "git")

    def test_store_location(self):
        """Test G: When invoked from nested directory, .titan is created under resolved root."""
        root = self.create_git_repo()
        nested = root / "scripts"
        t = Titan(None, discovered_from=nested, root_source="git")
        self.addCleanup(t.close)
        stats = t.index()
        self.assertEqual(stats["repository"], str(root))
        self.assertEqual(stats["discovered_from"], str(nested))
        self.assertEqual(stats["root_source"], "git")
        self.assertTrue((root / ".titan").exists())
        self.assertFalse((nested / ".titan").exists(), "no nested store should be created")

    def test_path_normalization_and_relative_fid(self):
        """Test path normalization and _fid lookup with cwd-relative and absolute paths."""
        root = self.create_git_repo()
        nested = root / "scripts"
        t = Titan(root, discovered_from=nested, root_source="git")
        self.addCleanup(t.close)
        t.index()

        # 1. repo-relative posix path
        fid1 = t._fid("src/pkg/mod.py")
        self.assertIsNotNone(fid1)

        # 2. cwd-relative path from nested dir
        fid2 = t._fid("../src/pkg/mod.py")
        self.assertEqual(fid1, fid2)

        # 3. local relative file inside nested dir
        fid_run1 = t._fid("scripts/run.py")
        fid_run2 = t._fid("run.py")
        self.assertEqual(fid_run1, fid_run2)

        # 4. absolute path
        abs_path = (root / "src" / "pkg" / "mod.py").resolve()
        fid3 = t._fid(str(abs_path))
        self.assertEqual(fid1, fid3)

    def test_cli_nested_execution(self):
        """CLI main() executed from a nested directory indexes full repository."""
        from titan.cli import main

        root = self.create_git_repo()
        nested = root / "scripts"
        old_cwd = os.getcwd()
        os.chdir(nested)
        try:
            # Index from nested directory without --repo
            code = main(["index"])
            self.assertEqual(code, 0)
            self.assertTrue((root / ".titan").exists())
            self.assertFalse((nested / ".titan").exists())

            # Impact query from nested directory
            code_impact = main(["impact", "src/pkg/mod.py"])
            self.assertEqual(code_impact, 0)
        finally:
            os.chdir(old_cwd)

    def test_existing_nested_store_warning(self):
        """If a nested .titan exists, warn to stderr but do not delete it."""
        import io
        from contextlib import redirect_stderr
        from titan.cli import main

        root = self.create_git_repo()
        nested = root / "scripts"
        (nested / ".titan").mkdir()
        (nested / ".titan" / "marker.txt").write_text("old", encoding="utf-8")

        old_cwd = os.getcwd()
        os.chdir(nested)
        buf = io.StringIO()
        try:
            with redirect_stderr(buf):
                code = main(["index"])
            self.assertEqual(code, 0)
            # Must warn
            self.assertIn("ignoring existing nested store", buf.getvalue())
            # Must NOT delete nested store
            self.assertTrue((nested / ".titan").exists())
            self.assertTrue((nested / ".titan" / "marker.txt").exists())
        finally:
            os.chdir(old_cwd)



# ==========================================================================
# Multi-Language Architecture & Extractor Contract Tests (Phases 2-6, 8).
# ==========================================================================
class TestMultiLanguageArchitecture(unittest.TestCase):
    def tmp(self) -> Path:
        d = Path(tempfile.mkdtemp(prefix="titan-multilang-test-"))
        self.addCleanup(lambda: shutil.rmtree(d, ignore_errors=True))
        return d

    def test_python_extractor_contract(self):
        """Phase 2 & 3: PythonExtractor conforms to LanguageExtractor contract."""
        pe = pyextract.PythonExtractor()
        self.assertIsInstance(pe, base.LanguageExtractor)
        self.assertEqual(pe.language, "python")
        self.assertEqual(pe.extractor_id, base.EXT_PYTHON)
        self.assertEqual(pe.version, base.VERSIONS[base.EXT_PYTHON])
        self.assertIn(".py", pe.extensions)
        self.assertIn(".pyi", pe.extensions)

        # Test extraction output schema
        intern = Interner(self.tmp())
        self.addCleanup(intern.close)
        facts = pe.extract("def hello():\n    return 'world'\n", "sample.py", intern, 2)
        self.assertIn("defines", facts)
        self.assertIn("complexity", facts)

    def test_language_registry_resolution(self):
        """Phase 5: LanguageRegistry resolves extensions, paths, IDs, and rejects unsupported."""
        reg = base.get_default_registry()

        # Supported by default (Python + JavaScript)
        self.assertIsNotNone(reg.for_extension(".py"))
        self.assertIsNotNone(reg.for_extension(".PY"), "case-insensitive extension lookup")
        self.assertIsNotNone(reg.for_extension(".pyi"))
        self.assertIsNotNone(reg.for_extension(".js"))
        self.assertIsNotNone(reg.for_extension(".JS"))
        self.assertIsNotNone(reg.for_extension(".mjs"))
        self.assertIsNotNone(reg.for_extension(".cjs"))
        self.assertIsNotNone(reg.for_path("src/app/main.py"))
        self.assertIsNotNone(reg.for_path("src/app/index.js"))
        self.assertIsNotNone(reg.for_language("python"))
        self.assertIsNotNone(reg.for_language("javascript"))
        self.assertIsNotNone(reg.for_language("typescript"))
        self.assertIsNotNone(reg.for_id(base.EXT_PYTHON))
        self.assertIsNotNone(reg.for_id(base.EXT_JAVASCRIPT))
        self.assertIsNotNone(reg.for_id(base.EXT_TYPESCRIPT))

        # Unsupported languages (e.g. Rust, Go)
        self.assertIsNone(reg.for_extension(".rs"))
        self.assertIsNone(reg.for_extension(".go"))
        self.assertIsNone(reg.for_path("src/app/component.rs"))
        self.assertIsNone(reg.for_language("rust"))
        self.assertIsNone(reg.for_id(999))

        self.assertEqual(
            reg.supported_extensions,
            {".py", ".pyi", ".js", ".mjs", ".cjs", ".ts", ".tsx"},
        )

    def test_mixed_language_repository_ignores_unsupported(self):
        """Phase 8: Ingestion skips unsupported languages without crashing or parsing as Python."""
        root = self.tmp()
        (root / "src").mkdir(parents=True)
        (root / "src" / "main.py").write_text("def run():\n    pass\n", encoding="utf-8")
        (root / "src" / "app.js").write_text("function run() { console.log('hello'); }", encoding="utf-8")
        (root / "src" / "widget.ts").write_text("export const x: number = 42;", encoding="utf-8")
        (root / "src" / "native.rs").write_text("fn run() {}", encoding="utf-8")
        (root / "README.md").write_text("# Project\nDocumentation only.", encoding="utf-8")

        # Test with Python-only registry
        py_reg = base.LanguageRegistry()
        py_reg.register(pyextract.PythonExtractor())
        entries_py, _ = walker.walk(root, registry=py_reg)
        paths_py = [e.relpath for e in entries_py]
        self.assertIn("src/main.py", paths_py)
        self.assertNotIn("src/app.js", paths_py)
        self.assertNotIn("src/widget.ts", paths_py)
        self.assertNotIn("src/native.rs", paths_py)
        self.assertNotIn("README.md", paths_py)

        # Test with default registry (Python + JS + TS)
        entries_all, _ = walker.walk(root)
        paths_all = [e.relpath for e in entries_all]
        self.assertIn("src/main.py", paths_all)
        self.assertIn("src/app.js", paths_all)
        self.assertIn("src/widget.ts", paths_all)
        self.assertNotIn("src/native.rs", paths_all)
        self.assertNotIn("README.md", paths_all)


# ==========================================================================
# JavaScript Extractor & Universal Fact Tests (Phase 7 Fixtures 1-8).
# ==========================================================================
class TestJavaScriptExtractor(unittest.TestCase):
    def tmp(self) -> Path:
        d = Path(tempfile.mkdtemp(prefix="titan-js-test-"))
        self.addCleanup(lambda: shutil.rmtree(d, ignore_errors=True))
        return d

    def test_js_extractor_contract(self):
        """JavaScriptExtractor conforms to LanguageExtractor contract."""
        je = jsextract.JavaScriptExtractor()
        self.assertIsInstance(je, base.LanguageExtractor)
        self.assertEqual(je.language, "javascript")
        self.assertEqual(je.extractor_id, base.EXT_JAVASCRIPT)
        self.assertEqual(je.version, base.VERSIONS[base.EXT_JAVASCRIPT])
        self.assertIn(".js", je.extensions)
        self.assertIn(".mjs", je.extensions)
        self.assertIn(".cjs", je.extensions)

    def test_fixture_1_simple_import(self):
        """Fixture 1: Simple default import a.js -> b.js."""
        root = self.tmp()
        (root / "b.js").write_text("export default function run() { return 1; }\n", encoding="utf-8")
        (root / "a.js").write_text("import b from './b.js';\nb();\n", encoding="utf-8")

        t = Titan(root)
        self.addCleanup(t.close)
        stats = t.index()
        self.assertEqual(stats["files"], 2)

        eng = t.engine()
        depends = eng.rels["depends"].rows
        i = t.ledger.interner
        self.assertIn((i.intern("a.js"), i.intern("b.js")), depends)

    def test_fixture_2_named_import_and_export(self):
        """Fixture 2: Named import and export resolution."""
        root = self.tmp()
        (root / "b.js").write_text("export function foo() { return 42; }\n", encoding="utf-8")
        (root / "a.js").write_text("import { foo } from './b.js';\nfoo();\n", encoding="utf-8")

        t = Titan(root)
        self.addCleanup(t.close)
        t.index()

        eng = t.engine()
        sym = eng.rels["sym"].rows
        i = t.ledger.interner
        a_fid = i.intern("a.js")
        b_fid = i.intern("b.js")
        foo_id = i.intern("foo")
        self.assertIn((a_fid, foo_id, b_fid, foo_id), sym)

        calls = eng.rels["calls"].rows
        self.assertIn((a_fid, i.intern("<module>"), b_fid, foo_id), calls)

    def test_fixture_3_alias_import(self):
        """Fixture 3: Aliased import `import { foo as bar } from './b.js'`."""
        root = self.tmp()
        (root / "b.js").write_text("export function foo() {}\n", encoding="utf-8")
        (root / "a.js").write_text("import { foo as bar } from './b.js';\nbar();\n", encoding="utf-8")

        t = Titan(root)
        self.addCleanup(t.close)
        t.index()

        eng = t.engine()
        sym = eng.rels["sym"].rows
        i = t.ledger.interner
        a_fid = i.intern("a.js")
        b_fid = i.intern("b.js")
        foo_id = i.intern("foo")
        bar_id = i.intern("bar")
        self.assertIn((a_fid, bar_id, b_fid, foo_id), sym)

        calls = eng.rels["calls"].rows
        self.assertIn((a_fid, i.intern("<module>"), b_fid, foo_id), calls)

    def test_fixture_4_class_inheritance(self):
        """Fixture 4: Class inheritance `class Child extends Parent` across files."""
        root = self.tmp()
        (root / "b.js").write_text("export class Parent {\n    init() {}\n}\n", encoding="utf-8")
        (root / "a.js").write_text(
            "import { Parent } from './b.js';\n"
            "export class Child extends Parent {\n"
            "    run() {\n"
            "        this.init();\n"
            "    }\n"
            "}\n",
            encoding="utf-8",
        )

        t = Titan(root)
        self.addCleanup(t.close)
        t.index()

        eng = t.engine()
        ancestor = eng.rels["ancestor"].rows
        i = t.ledger.interner
        a_fid = i.intern("a.js")
        b_fid = i.intern("b.js")
        child_id = i.intern("Child")
        parent_id = i.intern("Parent")
        self.assertIn((a_fid, child_id, b_fid, parent_id), ancestor)

        # Inherited self-call resolution: this.init() inside Child.run resolves to Parent.init
        calls = eng.rels["calls"].rows
        child_run_id = i.intern("Child.run")
        parent_init_id = i.intern("Parent.init")
        self.assertIn((a_fid, child_run_id, b_fid, parent_init_id), calls)

    def test_fixture_5_function_and_method_calls(self):
        """Fixture 5: Function calls, member calls, and arrow functions."""
        root = self.tmp()
        (root / "utils.js").write_text(
            "export function helper() {}\n"
            "export const math = {\n"
            "    compute() {}\n"
            "};\n",
            encoding="utf-8",
        )
        (root / "app.js").write_text(
            "import { helper, math } from './utils.js';\n"
            "function main() {\n"
            "    helper();\n"
            "    math.compute();\n"
            "}\n",
            encoding="utf-8",
        )

        t = Titan(root)
        self.addCleanup(t.close)
        t.index()

        eng = t.engine()
        calls = eng.rels["calls"].rows
        i = t.ledger.interner
        app_fid = i.intern("app.js")
        utils_fid = i.intern("utils.js")
        main_id = i.intern("main")
        helper_id = i.intern("helper")
        self.assertIn((app_fid, main_id, utils_fid, helper_id), calls)

    def test_fixture_6_nested_paths(self):
        """Fixture 6: Nested paths `src/app.js` and `src/utils/b.js`."""
        root = self.tmp()
        (root / "src" / "utils").mkdir(parents=True)
        (root / "src" / "utils" / "b.js").write_text("export function calculate() { return 100; }\n", encoding="utf-8")
        (root / "src" / "app.js").write_text(
            "import { calculate } from './utils/b.js';\n"
            "function start() {\n"
            "    calculate();\n"
            "}\n",
            encoding="utf-8",
        )

        t = Titan(root)
        self.addCleanup(t.close)
        stats = t.index()
        self.assertEqual(stats["files"], 2)

        eng = t.engine()
        depends = eng.rels["depends"].rows
        i = t.ledger.interner
        app_fid = i.intern("src/app.js")
        b_fid = i.intern("src/utils/b.js")
        self.assertIn((app_fid, b_fid), depends)

    def test_fixture_7_dynamic_and_unsupported_relationships(self):
        """Fixture 7: Dynamic JavaScript constructs emit unresolved facts and no fake static calls."""
        root = self.tmp()
        (root / "dynamic.js").write_text(
            "const name = 'foo';\n"
            "obj[name]();\n"
            "eval('console.log(1)');\n"
            "const mod = require(dynamicPath);\n"
            "import(dynamicModule);\n",
            encoding="utf-8",
        )

        t = Titan(root)
        self.addCleanup(t.close)
        t.index()

        eng = t.engine()
        unres = eng.rels["unresolved"].rows
        i = t.ledger.interner
        fid = i.intern("dynamic.js")
        reasons = [i.resolve(row[3]) for row in unres if row[0] == fid]
        self.assertTrue(all(r == base.REASON_DYNAMIC for r in reasons))
        self.assertGreaterEqual(len(reasons), 3)

        # No fake static calls
        calls = eng.rels["calls"].rows
        self.assertEqual(len([c for c in calls if c[0] == fid]), 0)

    def test_fixture_8_mixed_repository(self):
        """Fixture 8: Mixed repository containing Python, JavaScript, and ignored files."""
        root = self.tmp()
        (root / "src").mkdir(parents=True)
        (root / "src" / "api.py").write_text("from .utils import helper\ndef main():\n    helper()\n", encoding="utf-8")
        (root / "src" / "utils.py").write_text("def helper():\n    pass\n", encoding="utf-8")
        (root / "src" / "client.js").write_text(
            "import { fetcher } from './http.js';\nfunction run() {\n    fetcher();\n}\n",
            encoding="utf-8",
        )
        (root / "src" / "http.js").write_text("export function fetcher() {}\n", encoding="utf-8")
        (root / "README.md").write_text("# Project Docs\n", encoding="utf-8")
        (root / "package.json").write_text('{"name": "test"}\n', encoding="utf-8")

        t = Titan(root)
        self.addCleanup(t.close)
        stats = t.index()
        self.assertEqual(stats["files"], 4, "2 Python files + 2 JavaScript files indexed")

        eng = t.engine()
        depends = eng.rels["depends"].rows
        i = t.ledger.interner
        py_api = i.intern("src/api.py")
        py_utils = i.intern("src/utils.py")
        js_client = i.intern("src/client.js")
        js_http = i.intern("src/http.js")

        self.assertIn((py_api, py_utils), depends)
        self.assertIn((js_client, js_http), depends)

        calls = eng.rels["calls"].rows
        self.assertIn((py_api, i.intern("main"), py_utils, i.intern("helper")), calls)
        self.assertIn((js_client, i.intern("run"), js_http, i.intern("fetcher")), calls)

    def test_commonjs_require_and_exports(self):
        """CommonJS require and module.exports support."""
        root = self.tmp()
        (root / "utils.js").write_text(
            "function add(a, b) { return a + b; }\n"
            "module.exports = { add };\n",
            encoding="utf-8",
        )
        (root / "app.js").write_text(
            "const { add } = require('./utils.js');\n"
            "function main() {\n"
            "    add(1, 2);\n"
            "}\n",
            encoding="utf-8",
        )

        t = Titan(root)
        self.addCleanup(t.close)
        stats = t.index()
        self.assertEqual(stats["files"], 2)

        eng = t.engine()
        depends = eng.rels["depends"].rows
        i = t.ledger.interner
        app_fid = i.intern("app.js")
        utils_fid = i.intern("utils.js")
        self.assertIn((app_fid, utils_fid), depends)

    def test_js_complexity_and_loc(self):
        """McCabe complexity and LOC calculation on JavaScript."""
        je = jsextract.JavaScriptExtractor()
        intern = Interner(self.tmp())
        self.addCleanup(intern.close)

        code = (
            "function evaluate(x, y) {\n"
            "    if (x > 0 && y > 0) {\n"
            "        return 1;\n"
            "    } else if (x === 0 || y === 0) {\n"
            "        return 2;\n"
            "    }\n"
            "    return x ? 3 : 4;\n"
            "}\n"
        )
        facts = je.extract(code, "test.js", intern, 8)
        self.assertIn("complexity", facts)
        row = facts["complexity"][0]
        mccabe = row[1]
        loc = row[2]
        self.assertEqual(loc, 8)
        self.assertGreaterEqual(mccabe, 5)  # 1 + if + && + else if + || + ternary ?


if __name__ == "__main__":
    unittest.main(verbosity=2)



