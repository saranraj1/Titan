"""Adversarial JavaScript test suite for Project Titan.

Tests Categories A through T:
  Category A: Functions (declarations, expressions, arrows, generators, async)
  Category B: Modern expressions (optional chaining, nullish coalescing, ternaries)
  Category C: Destructuring (objects, arrays, aliases, defaults, rest)
  Category D: Spread / Rest (objects, calls, params)
  Category E: Classes (inheritance, methods, super, static, getters/setters)
  Category F: Private class fields and methods (#field, #method)
  Category G: Computed properties (dynamic keys, method calls)
  Category H: Optional / Dynamic calls (safe chaining, computed dispatch)
  Category I: Imports (named, default, wildcard, side-effects, re-exports)
  Category J: CommonJS (require, module.exports, exports, dynamic require)
  Category K: Dynamic module loading (import(), require())
  Category L: Eval (eval, window.eval, globalThis.eval)
  Category M: Template literals (interpolation, dynamic paths)
  Category N: Object literals (methods, async, getters, setters, computed)
  Category O: Prototype chains (Foo.prototype, defineProperty)
  Category P: Module edge cases (extensions, nested paths, index.js)
  Category Q: Comments / Strings (comments and string content do not emit facts)
  Category R: Regex literals (flags, escapes, char classes, division distinction)
  Category S: Semicolonless JavaScript (newlines as statement boundaries)
  Category T: ASI edge cases (return statement, IIFE on newline)
  Category U: Parser safety and robustness testing (fuzzing, malformed snippets)
"""

from __future__ import annotations

import random
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from titan.extract import base, jsextract
from titan.intern import Interner
from titan.query.api import Titan


class TestJSAdversarialMatrix(unittest.TestCase):
    def tmp(self) -> Path:
        d = Path(tempfile.mkdtemp(prefix="titan-js-adv-"))
        self.addCleanup(lambda: shutil.rmtree(d, ignore_errors=True))
        return d

    def extract_snippet(self, code: str, relpath: str = "snippet.js") -> tuple[dict, Interner]:
        root = self.tmp()
        intern = Interner(root)
        self.addCleanup(intern.close)
        je = jsextract.JavaScriptExtractor()
        loc = len(code.splitlines()) or 1
        facts = je.extract(code, relpath, intern, loc)
        return facts, intern

    # =========================================================================
    # CATEGORY A — FUNCTIONS
    # =========================================================================
    def test_cat_a_function_declaration(self):
        code = "function foo() {}\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        kinds = [intern.resolve(row[2]) for row in facts["defines"]]
        self.assertIn("foo", names)
        self.assertEqual(kinds[names.index("foo")], base.KIND_FUNCTION)

    def test_cat_a_async_function_declaration(self):
        code = "async function foo() {}\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("foo", names)

    def test_cat_a_generator_function(self):
        code = "function* generator() {}\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("generator", names)

    def test_cat_a_async_generator_function(self):
        code = "async function* generator() {}\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("generator", names)

    def test_cat_a_anonymous_function_expression(self):
        code = "const foo = function () {};\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("foo", names)

    def test_cat_a_named_function_expression(self):
        code = "const foo = function named() { return 1; };\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("foo", names)

    def test_cat_a_arrow_function(self):
        code = "const foo = () => {};\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("foo", names)

    def test_cat_a_async_arrow_function(self):
        code = "const foo = async () => {};\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("foo", names)

    def test_cat_a_async_arrow_concise_single_param(self):
        code = "const foo = async (x) => x;\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("foo", names)

    def test_cat_a_arrow_concise_returning_object(self):
        code = "const foo = (x) => ({ value: x });\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("foo", names)

    def test_cat_a_arrow_with_inner_call(self):
        code = "const foo = (x) => helper(x);\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("callsite", facts)
        targets = [intern.resolve(row[2]) for row in facts["callsite"]]
        self.assertIn("helper", targets)

    # =========================================================================
    # CATEGORY B — MODERN EXPRESSIONS
    # =========================================================================
    def test_cat_b_optional_chaining_properties(self):
        code = "const x = obj?.foo?.bar;\n"
        facts, intern = self.extract_snippet(code)
        # Should not emit fake callsite
        calls = facts.get("callsite", [])
        self.assertEqual(len(calls), 0)

    def test_cat_b_optional_chaining_call(self):
        code = "const x = foo?.();\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("callsite", facts)
        targets = [intern.resolve(row[2]) for row in facts["callsite"]]
        self.assertIn("foo", targets)

    def test_cat_b_nullish_coalescing(self):
        code = "const value = a ?? b;\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("complexity", facts)
        self.assertGreaterEqual(facts["complexity"][0][1], 2)

    def test_cat_b_optional_chaining_with_nullish(self):
        code = "const value = a?.b ?? fallback;\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("complexity", facts)

    def test_cat_b_template_interpolation(self):
        code = "const result = `${foo}-${bar}`;\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)

    def test_cat_b_ternary_operator(self):
        code = "const value = condition ? a : b;\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("complexity", facts)
        self.assertGreaterEqual(facts["complexity"][0][1], 2)

    # =========================================================================
    # CATEGORY C — DESTRUCTURING
    # =========================================================================
    def test_cat_c_object_destructuring(self):
        code = "const { foo } = obj;\n"
        facts, intern = self.extract_snippet(code)
        calls = facts.get("callsite", [])
        self.assertEqual(len(calls), 0)

    def test_cat_c_object_destructuring_with_alias(self):
        code = "const { foo: bar } = obj;\n"
        facts, intern = self.extract_snippet(code)
        calls = facts.get("callsite", [])
        self.assertEqual(len(calls), 0)

    def test_cat_c_object_destructuring_with_default(self):
        code = "const { foo = fallback } = obj;\n"
        facts, intern = self.extract_snippet(code)
        calls = facts.get("callsite", [])
        self.assertEqual(len(calls), 0)

    def test_cat_c_array_destructuring(self):
        code = "const [a, b] = values;\n"
        facts, intern = self.extract_snippet(code)
        calls = facts.get("callsite", [])
        self.assertEqual(len(calls), 0)

    def test_cat_c_array_destructuring_with_rest(self):
        code = "const [first, ...rest] = values;\n"
        facts, intern = self.extract_snippet(code)
        calls = facts.get("callsite", [])
        self.assertEqual(len(calls), 0)

    def test_cat_c_function_destructured_params(self):
        code = "function foo({ a, b }) {}\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("foo", names)

    def test_cat_c_function_rest_param(self):
        code = "function foo(...args) {}\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("foo", names)

    # =========================================================================
    # CATEGORY D — SPREAD / REST
    # =========================================================================
    def test_cat_d_object_spread(self):
        code = "const x = {...obj};\n"
        facts, intern = self.extract_snippet(code)
        calls = facts.get("callsite", [])
        self.assertEqual(len(calls), 0)

    def test_cat_d_multiple_object_spread(self):
        code = "const x = {...a, ...b};\n"
        facts, intern = self.extract_snippet(code)
        calls = facts.get("callsite", [])
        self.assertEqual(len(calls), 0)

    def test_cat_d_call_spread(self):
        code = "foo(...args);\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("callsite", facts)
        targets = [intern.resolve(row[2]) for row in facts["callsite"]]
        self.assertIn("foo", targets)

    def test_cat_d_arrow_rest_param(self):
        code = "const fn = (...args) => {};\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("fn", names)

    # =========================================================================
    # CATEGORY E — CLASSES
    # =========================================================================
    def test_cat_e_simple_class(self):
        code = "class Foo {}\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("Foo", names)

    def test_cat_e_class_inheritance(self):
        code = "class Child extends Parent {}\n"
        facts, intern = self.extract_snippet(code)
        self.assertIn("inherits", facts)
        sub = intern.resolve(facts["inherits"][0][1])
        sup = intern.resolve(facts["inherits"][0][2])
        self.assertEqual(sub, "Child")
        self.assertEqual(sup, "Parent")

    def test_cat_e_class_methods_and_modifiers(self):
        code = (
            "class Foo {\n"
            "    method() {}\n"
            "    async method2() {}\n"
            "    static create() {}\n"
            "    get value() {}\n"
            "    set value(v) {}\n"
            "    *iterator() {}\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("Foo", names)
        self.assertIn("Foo.method", names)
        self.assertIn("Foo.method2", names)
        self.assertIn("Foo.create", names)
        self.assertIn("Foo.value", names)
        self.assertIn("Foo.iterator", names)

    def test_cat_e_super_calls(self):
        code = (
            "class Child extends Parent {\n"
            "    constructor() {\n"
            "        super();\n"
            "    }\n"
            "    run() {\n"
            "        super.run();\n"
            "    }\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        # super.run() is an attrcall with base "super" and attr "run"
        self.assertIn("attrcall", facts)
        attrs = [(intern.resolve(r[2]), intern.resolve(r[3])) for r in facts["attrcall"]]
        self.assertIn(("super", "run"), attrs)

    def test_cat_e_methods_named_get_set_static_async(self):
        code = (
            "class Task {\n"
            "    get() {}\n"
            "    set() {}\n"
            "    static() {}\n"
            "    async() {}\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("Task.get", names)
        self.assertIn("Task.set", names)
        self.assertIn("Task.static", names)
        self.assertIn("Task.async", names)

    # =========================================================================
    # CATEGORY F — PRIVATE CLASS FIELDS
    # =========================================================================
    def test_cat_f_private_fields_and_methods(self):
        code = (
            "class Foo {\n"
            "    #value;\n"
            "    #method() {}\n"
            "    run() {\n"
            "        this.#method();\n"
            "    }\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("Foo.#method", names)
        # Verify selfcall to #method
        self.assertIn("selfcall", facts)
        methods = [intern.resolve(row[2]) for row in facts["selfcall"]]
        self.assertIn("#method", methods)

    # =========================================================================
    # CATEGORY G — COMPUTED PROPERTIES
    # =========================================================================
    def test_cat_g_computed_property_and_calls(self):
        code = (
            "const key = 'foo';\n"
            "obj[key]();\n"
            "obj['foo']();\n"
            "const obj = {\n"
            "    [key]() {}\n"
            "};\n"
        )
        facts, intern = self.extract_snippet(code)
        # Computed dynamic calls must emit unresolved facts
        self.assertIn("unresolved", facts)
        reasons = [intern.resolve(row[3]) for row in facts["unresolved"]]
        self.assertIn(base.REASON_DYNAMIC, reasons)

    # =========================================================================
    # CATEGORY H — OPTIONAL / DYNAMIC CALLS
    # =========================================================================
    def test_cat_h_optional_and_dynamic_calls(self):
        code = (
            "obj?.foo();\n"
            "obj?.foo?.();\n"
            "obj[method]();\n"
            "obj?.[method]();\n"
        )
        facts, intern = self.extract_snippet(code)
        # obj?.foo() and obj?.foo?.() should emit attrcall
        self.assertIn("attrcall", facts)
        attrs = [(intern.resolve(r[2]), intern.resolve(r[3])) for r in facts["attrcall"]]
        self.assertIn(("obj", "foo"), attrs)
        # Dynamic computed dispatch should be unresolved
        self.assertIn("unresolved", facts)
        reasons = [intern.resolve(row[3]) for row in facts["unresolved"]]
        self.assertIn(base.REASON_DYNAMIC, reasons)

    # =========================================================================
    # CATEGORY I — IMPORTS & EXPORTS
    # =========================================================================
    def test_cat_i_all_import_variations(self):
        code = (
            "import foo from './foo.js';\n"
            "import { foo as f1 } from './foo.js';\n"
            "import { foo as bar } from './foo.js';\n"
            "import * as utils from './utils.js';\n"
            "import './side-effects.js';\n"
            "export { foo };\n"
            "export { foo as bar2 };\n"
            "export { foo as f3 } from './foo.js';\n"
            "export { foo as default } from './foo.js';\n"
            "export * from './foo.js';\n"
            "export * as utils2 from './utils.js';\n"
        )
        facts, intern = self.extract_snippet(code, relpath="src/index.js")
        self.assertIn("imports", facts)
        self.assertIn("imports_symbol", facts)
        self.assertIn("wildcard", facts)
        self.assertIn("reexports", facts)
        self.assertIn("entrypoint", facts)

    # =========================================================================
    # CATEGORY J — COMMONJS
    # =========================================================================
    def test_cat_j_commonjs_require_and_exports(self):
        code = (
            "const foo = require('./foo');\n"
            "const { foo: f1 } = require('./foo');\n"
            "const { foo: bar } = require('./foo');\n"
            "module.exports = foo;\n"
            "exports.foo = foo;\n"
            "require(dynamicPath);\n"
        )
        facts, intern = self.extract_snippet(code, relpath="src/app.js")
        self.assertIn("imports", facts)
        self.assertIn("imports_symbol", facts)
        self.assertIn("entrypoint", facts)
        # require(dynamicPath) must be unresolved dynamic
        self.assertIn("unresolved", facts)
        reasons = [intern.resolve(row[3]) for row in facts["unresolved"]]
        self.assertIn(base.REASON_DYNAMIC, reasons)

    # =========================================================================
    # CATEGORY K — DYNAMIC MODULE LOADING
    # =========================================================================
    def test_cat_k_dynamic_imports_and_requires(self):
        code = (
            "import('./foo.js');\n"
            "import(dynamicPath);\n"
            "require('./foo.js');\n"
            "require(dynamicPath);\n"
        )
        facts, intern = self.extract_snippet(code, relpath="src/index.js")
        self.assertIn("imports", facts)
        self.assertIn("unresolved", facts)
        unres_texts = [intern.resolve(row[1]) for row in facts["unresolved"]]
        self.assertIn("dynamic_import", unres_texts)
        self.assertIn("dynamic_require", unres_texts)

    # =========================================================================
    # CATEGORY L — EVAL
    # =========================================================================
    def test_cat_l_eval_variants(self):
        code = (
            "eval(code);\n"
            "window.eval(code);\n"
            "globalThis.eval(code);\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("unresolved", facts)
        reasons = [intern.resolve(row[3]) for row in facts["unresolved"]]
        self.assertTrue(all(r == base.REASON_DYNAMIC for r in reasons))
        self.assertEqual(len(reasons), 3)

    # =========================================================================
    # CATEGORY M — TEMPLATE LITERALS
    # =========================================================================
    def test_cat_m_template_literals(self):
        code = (
            "const x = `hello ${name}`;\n"
            "const path = `./modules/${name}.js`;\n"
            "import(path);\n"
        )
        facts, intern = self.extract_snippet(code)
        # import(path) must remain unresolved dynamic
        self.assertIn("unresolved", facts)
        texts = [intern.resolve(row[1]) for row in facts["unresolved"]]
        self.assertIn("dynamic_import", texts)

    # =========================================================================
    # CATEGORY N — OBJECT LITERALS
    # =========================================================================
    def test_cat_n_object_literal_methods(self):
        code = (
            "const obj = {\n"
            "    foo() {},\n"
            "    async bar() {},\n"
            "    get value() {},\n"
            "    set value(v) {},\n"
            "    ['computed']() {},\n"
            "    count: 42\n"
            "};\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(row[1]) for row in facts["defines"]]
        self.assertIn("obj", names)
        self.assertIn("obj.foo", names)
        self.assertIn("obj.bar", names)
        self.assertIn("obj.value", names)
        self.assertIn("obj.computed", names)
        # count: 42 is a property, NOT a method
        self.assertNotIn("obj.count", names)

    # =========================================================================
    # CATEGORY O — PROTOTYPE CHAINS
    # =========================================================================
    def test_cat_o_prototype_assignments(self):
        code = (
            "Foo.prototype.bar = function () {};\n"
            "obj.foo = function () {};\n"
            "Object.defineProperty(Foo.prototype, 'bar', {\n"
            "    value() {}\n"
            "});\n"
        )
        facts, intern = self.extract_snippet(code)
        # Must parse safely without crashing or corrupting fact model
        self.assertIn("complexity", facts)

    # =========================================================================
    # CATEGORY P — MODULE RESOLUTION EDGE CASES
    # =========================================================================
    def test_cat_p_nested_module_resolution(self):
        root = self.tmp()
        (root / "package.json").write_text('{"name": "test-app"}\n', encoding="utf-8")
        (root / "src" / "utils").mkdir(parents=True)
        (root / "src" / "components").mkdir(parents=True)
        (root / "src" / "utils" / "math.js").write_text("export function add() {}\n", encoding="utf-8")
        (root / "src" / "utils" / "index.js").write_text("export * from './math.js';\n", encoding="utf-8")
        (root / "src" / "components" / "Button.js").write_text(
            "import { add } from '../utils/index.js';\n"
            "export function render() { add(); }\n",
            encoding="utf-8",
        )
        (root / "src" / "app.js").write_text(
            "import { render } from './components/Button.js';\n"
            "function main() { render(); }\n",
            encoding="utf-8",
        )

        t = Titan(root)
        self.addCleanup(t.close)
        stats = t.index()
        self.assertEqual(stats["files"], 4)

        eng = t.engine()
        depends = eng.rels["depends"].rows
        i = t.ledger.interner
        app_fid = i.intern("src/app.js")
        btn_fid = i.intern("src/components/Button.js")
        self.assertIn((app_fid, btn_fid), depends)

    # =========================================================================
    # CATEGORY Q — COMMENTS & STRINGS
    # =========================================================================
    def test_cat_q_comments_and_strings_no_false_facts(self):
        code = (
            "// import foo from './fake.js'\n"
            "/*\n"
            "    function fake() {}\n"
            "    foo();\n"
            "*/\n"
            "const text = `\n"
            "    import fake from './fake.js';\n"
            "    function fake() {}\n"
            "`;\n"
        )
        facts, intern = self.extract_snippet(code)
        # Fake import in comments/strings must NOT be emitted
        imports = facts.get("imports", [])
        self.assertEqual(len(imports), 0)
        # Fake function must NOT be emitted
        defines = facts.get("defines", [])
        names = [intern.resolve(r[1]) for r in defines]
        self.assertNotIn("fake", names)
        # Fake call must NOT be emitted
        calls = facts.get("callsite", [])
        self.assertEqual(len(calls), 0)

    # =========================================================================
    # CATEGORY R — REGEX LITERALS
    # =========================================================================
    def test_cat_r_regex_literals_and_division(self):
        code = (
            "const regex1 = /foo\\/bar/g;\n"
            "const regex2 = /https?:\\/\\/example\\.com/;\n"
            "if (/foo/.test(value)) {}\n"
            "const quotient = 10 / 2 / 1;\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("complexity", facts)
        # test(value) on /foo/ is a method on regex literal, not a standalone free call
        calls = facts.get("callsite", [])
        targets = [intern.resolve(r[2]) for r in calls]
        self.assertNotIn("test", targets)

    # =========================================================================
    # CATEGORY S — SEMICOLONLESS JAVASCRIPT
    # =========================================================================
    def test_cat_s_semicolonless_javascript(self):
        code = (
            "const a = 1\n"
            "const b = 2\n"
            "\n"
            "foo()\n"
            "bar()\n"
            "\n"
            "const fn = () =>\n"
            "    value\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(r[1]) for r in facts["defines"]]
        self.assertIn("a", names)
        self.assertIn("b", names)
        self.assertIn("fn", names)

        self.assertIn("callsite", facts)
        targets = [intern.resolve(r[2]) for r in facts["callsite"]]
        self.assertIn("foo", targets)
        self.assertIn("bar", targets)

    # =========================================================================
    # CATEGORY T — ASI EDGE CASES
    # =========================================================================
    def test_cat_t_asi_return_and_iife(self):
        code = (
            "function test() {\n"
            "    return\n"
            "    {\n"
            "        value: 1\n"
            "    }\n"
            "}\n"
            "const a = foo\n"
            "(function () {})()\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        names = [intern.resolve(r[1]) for r in facts["defines"]]
        self.assertIn("test", names)
        self.assertIn("a", names)

    # =========================================================================
    # CATEGORY U — PARSER SAFETY & ROBUSTNESS (FUZZING)
    # =========================================================================
    def test_cat_u_malformed_syntax_safety(self):
        malformed_snippets = [
            "function ( { [ {",
            "import { from '",
            "class { extends {",
            "const x = `unclosed template",
            "const regex = /unclosed regex\n",
            "/* unclosed multiline comment",
            "obj?.[?.[].",
            "<<<<====>>>>>",
            "\x00\x01\x02\xff\xfe",
            "export { a as , b as }",
            "const = = = ;;;",
            "((((((((((",
            "))))))))))",
            "function foo(a, b, c",
            "let [a, [b, [c = fallback",
        ]
        for snippet in malformed_snippets:
            with self.subTest(snippet=snippet[:20]):
                facts, intern = self.extract_snippet(snippet)
                self.assertIsInstance(facts, dict)
                self.assertIn("complexity", facts)

    def test_cat_u_fuzz_random_tokens(self):
        rng = random.Random(20260808)
        vocabulary = [
            "function", "class", "const", "let", "var", "import", "export", "return",
            "async", "await", "extends", "from", "default", "static", "get", "set",
            "(", ")", "{", "}", "[", "]", ";", ",", ".", "?.", "=>", "=", ":", "?",
            "foo", "bar", "baz", "#priv", "123", "'str'", "`tpl`", "/reg/g", "// comment\n",
            "/* comment */", "\n"
        ]
        for trial in range(50):
            tokens = [rng.choice(vocabulary) for _ in range(rng.randint(5, 40))]
            snippet = " ".join(tokens)
            facts, intern = self.extract_snippet(snippet)
            self.assertIsInstance(facts, dict)
            self.assertIn("complexity", facts)


if __name__ == "__main__":
    unittest.main(verbosity=2)
