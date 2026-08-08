"""Adversarial extractor probe: crash testing with pathological inputs."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from titan.extract.base import FactSink, get_default_registry
from titan.intern import Interner

registry = get_default_registry()
py_ext = registry.for_language("python")
js_ext = registry.for_language("javascript")
ts_ext = registry.for_language("typescript")

# Create a temporary interner
import tempfile, os

tmpdir = tempfile.mkdtemp()
interner = Interner(Path(tmpdir))

adversarial_python = [
    ("empty.py", ""),
    ("null_bytes.py", "def foo():\n    pass\x00\nbar = 1"),
    ("huge_nesting.py", "class " + ".".join(["A"] * 100) + ":\n    pass"),
    ("unicode_hell.py", "def 函数名():\n    pass\ndef привет():\n    pass"),
    ("syntax_error.py", "def foo(\n    this is not valid python\n    )()()("),
    ("giant_import.py", "from " + ".".join(["a"] * 50) + " import " + ", ".join(f"sym{i}" for i in range(200))),
    ("circular_class.py", "class A(B):\n    pass\nclass B(A):\n    pass"),
    ("deeply_nested_calls.py", "f(" * 50 + "x" + ")" * 50),
    ("multi_encoding.py", "# -*- coding: utf-8 -*-\n# 日本語コメント\ndef 测试():\n    return '🎉'"),
    ("star_import_flood.py", "\n".join(f"from module{i} import *" for i in range(100))),
    ("decorator_hell.py", "\n".join(f"@dec{i}" for i in range(50)) + "\ndef f(): pass"),
    ("mixed_indent.py", "def f():\n    if True:\n\t    pass\n    else:\n        pass"),
    ("triple_quote_unclosed.py", '"""This string never closes'),
    ("backslash_continuation.py", "x = 1 + \\\n2 + \\\n3"),
    ("walrus_operator.py", "if (n := 10) > 5:\n    print(n)"),
]

adversarial_js = [
    ("empty.js", ""),
    ("null_bytes.js", "function foo() {}\x00var bar = 1;"),
    ("unicode_vars.js", "const 変数 = 1; function 関数() { return 変数; }"),
    ("syntax_error.js", "function {{{ invalid syntax }}}}"),
    ("huge_object.js", "const obj = {" + ",".join(f'"k{i}": {i}' for i in range(500)) + "};"),
    ("dynamic_import.js", "const m = await import(`./module_${name}`);"),
    ("template_literal_hell.js", "const x = `${'`' + '${' + '\"nested\"' + '}' + '`'}`;"),
    ("regex_edge.js", "const r = /[/]/; const s = /\\//;"),
    ("arrow_chain.js", "const f = " + " => ".join(f"x{i}" for i in range(30)) + " => null;"),
    ("optional_chain.js", "a?.b?.c?.d?.e?.f?.g?.h?.i?.j()"),
    ("fetch_patterns.js", """
        fetch('/api/users', { method: 'POST' });
        fetch("http://example.com/api/data");
        axios.get('/api/items');
        $.ajax({ url: '/api/old', method: 'DELETE' });
    """),
    ("express_routes.js", """
        app.get('/users/:id', handler);
        router.post('/api/v1/items', createItem);
        app.use('/auth', authRouter);
        app.all('/health', healthCheck);
    """),
]

adversarial_ts = [
    ("empty.ts", ""),
    ("null_bytes.ts", "function foo(): void {}\x00const bar: number = 1;"),
    ("generic_hell.ts", "type T = Map<string, Map<number, Set<Array<Promise<void>>>>>;"),
    ("conditional_types.ts", "type IsString<T> = T extends string ? 'yes' : 'no';"),
    ("syntax_error.ts", "interface {{{ broken }}}"),
    ("huge_interface.ts", "interface Big {\n" + "\n".join(f"  prop{i}: string;" for i in range(500)) + "\n}"),
    ("tsx_mixed.tsx", """
        import React from 'react';
        const App: React.FC<{name: string}> = ({name}) => (
            <div className="app">
                <h1>{name}</h1>
                {items.map(i => <span key={i}>{i < 10 ? 'small' : 'big'}</span>)}
            </div>
        );
        export default App;
    """),
    ("enum_const.ts", "const enum Direction { Up, Down, Left, Right }"),
    ("decorator_ts.ts", "@Component({selector: 'app-root'})\nclass AppComponent {}"),
    ("namespace.ts", "namespace NS { export function f() {} }\nnamespace NS { export function g() {} }"),
    ("triple_slash.ts", '/// <reference path="other.d.ts" />\ndeclare const x: number;'),
]

print("=== ADVERSARIAL EXTRACTOR PROBE ===\n")

total = 0
crashes = 0

for name, code in adversarial_python:
    total += 1
    try:
        facts = py_ext.extract(code, name, interner, len(code.split("\n")), dotted=name.replace(".py", ""), is_pkg=False)
        fact_count = sum(len(v) for v in facts.values()) if facts else 0
        print(f"  PY  PASS: {name:40s} ({fact_count} facts)")
    except Exception as e:
        crashes += 1
        print(f"  PY  CRASH: {name:40s} ({type(e).__name__}: {e})")

for name, code in adversarial_js:
    total += 1
    ext = name.rsplit(".", 1)[-1]
    try:
        facts = js_ext.extract(code, name, interner, len(code.split("\n")), dotted=name.rsplit(".", 1)[0], is_pkg=False)
        fact_count = sum(len(v) for v in facts.values()) if facts else 0
        print(f"  JS  PASS: {name:40s} ({fact_count} facts)")
    except Exception as e:
        crashes += 1
        print(f"  JS  CRASH: {name:40s} ({type(e).__name__}: {e})")

for name, code in adversarial_ts:
    total += 1
    try:
        facts = ts_ext.extract(code, name, interner, len(code.split("\n")), dotted=name.rsplit(".", 1)[0], is_pkg=False)
        fact_count = sum(len(v) for v in facts.values()) if facts else 0
        print(f"  TS  PASS: {name:40s} ({fact_count} facts)")
    except Exception as e:
        crashes += 1
        print(f"  TS  CRASH: {name:40s} ({type(e).__name__}: {e})")

# Cleanup
interner.close()
import shutil
shutil.rmtree(tmpdir, ignore_errors=True)

print(f"\n=== RESULTS: {total - crashes}/{total} passed, {crashes} crashes ===")
if crashes:
    print("VERDICT: EXTRACTOR CRASH RESISTANCE FAIL")
else:
    print("VERDICT: EXTRACTOR CRASH RESISTANCE PASS")
