"""Adversarial Datalog engine probe: edge cases that could break the evaluator."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from titan.datalog.engine import Engine, load_program, DatalogError, StratificationError, DatalogDivergence
from titan.intern import Interner
import tempfile

tmpdir = tempfile.mkdtemp()
interner = Interner(Path(tmpdir))

tests = []
total = 0
passes = 0

def test(name, prog_text, facts, expected_error=None, expected_rels=None):
    global total, passes
    total += 1
    try:
        prog = load_program(prog_text, interner)
        eng = Engine(prog, interner)
        eng.load_facts(facts)
        eng.run()
        if expected_error:
            print(f"  FAIL: {name} (expected {expected_error.__name__} but got none)")
            return
        if expected_rels:
            for rel_name, check_fn in expected_rels.items():
                rel = eng.rels.get(rel_name)
                if not check_fn(rel):
                    print(f"  FAIL: {name} (assertion failed on {rel_name})")
                    return
        passes += 1
        print(f"  PASS: {name}")
    except StratificationError as e:
        if expected_error == StratificationError:
            passes += 1
            print(f"  PASS: {name} (correctly rejected: StratificationError)")
        else:
            print(f"  FAIL: {name} (unexpected StratificationError: {e})")
    except DatalogDivergence as e:
        if expected_error == DatalogDivergence:
            passes += 1
            print(f"  PASS: {name} (correctly rejected: DatalogDivergence)")
        else:
            print(f"  FAIL: {name} (unexpected DatalogDivergence: {e})")
    except DatalogError as e:
        if expected_error == DatalogError:
            passes += 1
            print(f"  PASS: {name} (correctly rejected: DatalogError)")
        else:
            print(f"  FAIL: {name} (unexpected DatalogError: {e})")
    except Exception as e:
        print(f"  CRASH: {name} ({type(e).__name__}: {e})")


print("=== ADVERSARIAL DATALOG ENGINE PROBE ===\n")

# 1. Empty program
test("empty_program", "", {})

# 2. Self-referential recursion
test("simple_recursion",
     ".decl a(x#)\na(X) :- a(X).",
     {"a": [(1,), (2,), (3,)]},
     expected_rels={"a": lambda r: len(r.rows) == 3 if r else False})

# 3. Transitive closure
f1, f2, f3 = interner.intern("f1"), interner.intern("f2"), interner.intern("f3")
test("transitive_closure",
     ".decl edge(a, b)\n.decl path(a, b)\npath(A, B) :- edge(A, B).\npath(A, C) :- path(A, B), edge(B, C).",
     {"edge": [(f1, f2), (f2, f3)]},
     expected_rels={"path": lambda r: (f1, f3) in r.rows if r else False})

# 4. Negation in same SCC - must reject
test("negation_same_scc",
     ".decl p(x)\n.decl q(x)\np(X) :- q(X), !p(X).\nq(X) :- p(X).",
     {},
     expected_error=StratificationError)

# 5. Count aggregate
test("count_aggregate",
     ".decl item(x)\n.decl total(n#)\ntotal(N) :- item(_), N = count { item(X) }.",
     {"item": [(interner.intern("a"),), (interner.intern("b"),), (interner.intern("c"),)]},
     expected_rels={"total": lambda r: len(r.rows) == 1 and list(r.rows)[0][0] == 3 if r else False})

# 6. Min aggregate
test("min_aggregate",
     ".decl val(v#)\n.decl smallest(v#)\nsmallest(M) :- val(_), M = min V { val(V) }.",
     {"val": [(10,), (5,), (20,)]},
     expected_rels={"smallest": lambda r: list(r.rows)[0][0] == 5.0 if r else False})

# 7. Cyclic graph detection
c1, c2, c3 = interner.intern("c1"), interner.intern("c2"), interner.intern("c3")
test("cycle_detection",
     ".decl dep(a, b)\n.decl reaches(a, b)\n.decl cyc(a)\nreaches(A, B) :- dep(A, B).\nreaches(A, C) :- dep(A, B), reaches(B, C).\ncyc(A) :- reaches(A, A).",
     {"dep": [(c1, c2), (c2, c3), (c3, c1)]},
     expected_rels={"cyc": lambda r: len(r.rows) == 3 if r else False})

# 8. Empty relations in negation (should produce results)
test("empty_negation",
     ".decl base(x)\n.decl blocked(x)\n.decl alive(x)\nalive(X) :- base(X), !blocked(X).",
     {"base": [(interner.intern("x1"),), (interner.intern("x2"),)]},
     expected_rels={"alive": lambda r: len(r.rows) == 2 if r else False})

# 9. Comparison operators
test("comparison_ops",
     ".decl num(v#)\n.decl big(v#)\nbig(V) :- num(V), V > 5.",
     {"num": [(1,), (3,), (5,), (7,), (10,)]},
     expected_rels={"big": lambda r: len(r.rows) == 2 if r else False})

# 10. Zero division handling
test("zero_division",
     ".decl num(a#, b#)\n.decl result(a#, r#)\nresult(A, R) :- num(A, B), R = A / B.",
     {"num": [(10, 0), (10, 2)]},
     expected_rels={"result": lambda r: len(r.rows) == 2 if r else False})

# 11. String constants
s1 = interner.intern("hello")
test("string_constants",
     '.decl item(x, kind)\n.decl func(x)\nfunc(X) :- item(X, "function").',
     {"item": [(s1, interner.intern("function")), (interner.intern("world"), interner.intern("class"))]},
     expected_rels={"func": lambda r: len(r.rows) == 1 if r else False})

# 12. Multiple strata (proper ordering)
test("multi_strata",
     ".decl a(x)\n.decl b(x)\n.decl c(x)\nb(X) :- a(X).\nc(X) :- b(X), !a(X).",
     {"a": [(interner.intern("v1"),)]},
     expected_rels={
         "b": lambda r: len(r.rows) == 1 if r else False,
         "c": lambda r: len(r.rows) == 0 if r else True,  # c should be empty since all b items are also in a
     })

# 13. Large fact base (performance)
import time
big_facts = {"edge": [(i, i+1) for i in range(1000)]}
t0 = time.perf_counter()
test("large_fact_base_1000",
     ".decl edge(a#, b#)\n.decl path(a#, b#)\npath(A, B) :- edge(A, B).\npath(A, C) :- path(A, B), edge(B, C).",
     big_facts)
t1 = time.perf_counter()
print(f"    (elapsed: {t1-t0:.3f}s)")

# Cleanup
interner.close()
import shutil
shutil.rmtree(tmpdir, ignore_errors=True)

print(f"\n=== RESULTS: {passes}/{total} passed ===")
if passes == total:
    print("VERDICT: DATALOG ENGINE ADVERSARIAL PASS")
else:
    print("VERDICT: DATALOG ENGINE ADVERSARIAL FAIL")
