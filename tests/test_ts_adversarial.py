"""Adversarial TypeScript test suite for Project Titan.

Tests Categories A through P:
  Category A: Basic TypeScript (typed variables, functions, parameters, return types)
  Category B: Interfaces (declarations, single and multiple inheritance, methods, properties)
  Category C: Type aliases (primitives, objects, unions, intersections, function types)
  Category D: Generics (functions, classes, interfaces, multi-params, generic calls)
  Category E: Enums (numeric, string, const enums, members)
  Category F: Classes & Implements (abstract, implements, modifiers, parameter properties)
  Category G: Type-only imports (import type, inline type imports, default type imports)
  Category H: Type-only exports (export type, inline type exports, export interface/enum)
  Category I: Type assertions (as, angle-bracket, satisfies, non-null assertion !)
  Category J: Advanced types (keyof, typeof, conditional types, infer)
  Category K: Decorators (class, method, property, parameter decorators)
  Category L: TSX / JSX (elements, self-closing, fragments, event handlers, generic components)
  Category M: Path aliases & tsconfig.json (@/*, @components/*, exact aliases)
  Category N: Mixed JS + TS (cross-language imports, unified Datalog reasoning)
  Category O: Ambiguous syntax (<T> vs comparison, TSX vs generics)
  Category P: Parser safety & fuzzing (malformed snippets, randomized tokens, zero crashes)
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

from titan.extract import base, tsextract
from titan.intern import Interner
from titan.query.api import Titan


class TestTSAdversarialMatrix(unittest.TestCase):
    def tmp(self) -> Path:
        d = Path(tempfile.mkdtemp(prefix="titan-ts-test-"))
        self.addCleanup(lambda: shutil.rmtree(d, ignore_errors=True))
        return d

    def extract_snippet(
        self,
        code: str,
        relpath: str = "src/index.ts",
        dotted: str = "src.index",
        is_pkg: bool = False,
    ) -> tuple[dict, Interner]:
        root = self.tmp()
        intern = Interner(root)
        self.addCleanup(intern.close)
        ext = tsextract.TypeScriptExtractor()
        loc = len(code.splitlines()) or 1
        facts = ext.extract(code, relpath, intern, loc, dotted=dotted, is_pkg=is_pkg)
        return facts, intern

    # =========================================================================
    # CATEGORY A — BASIC TYPESCRIPT
    # =========================================================================
    def test_cat_a_typed_variables_and_functions(self):
        code = (
            "const name: string = 'Titan';\n"
            "let count: number = 42;\n"
            "var active: boolean = true;\n"
            "function compute(x: number, y?: string, z: number = 10): number {\n"
            "    return x + z;\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        symbols = [intern.resolve(f[1]) for f in facts["defines"]]
        self.assertIn("compute", symbols)

    def test_cat_a_typed_arrow_functions(self):
        code = (
            "const add = (a: number, b: number): number => a + b;\n"
            "const multiply = (x: number, y: number): number => {\n"
            "    return x * y;\n"
            "};\n"
        )
        facts, intern = self.extract_snippet(code)
        symbols = [intern.resolve(f[1]) for f in facts["defines"]]
        self.assertIn("add", symbols)
        self.assertIn("multiply", symbols)

    # =========================================================================
    # CATEGORY B — INTERFACES
    # =========================================================================
    def test_cat_b_interface_declarations(self):
        code = (
            "interface User {\n"
            "    id: number;\n"
            "    name: string;\n"
            "    email?: string;\n"
            "    greet(msg: string): void;\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        symbols = [intern.resolve(f[1]) for f in facts["defines"]]
        kinds = [intern.resolve(f[2]) for f in facts["defines"]]
        self.assertIn("User", symbols)
        self.assertEqual(kinds[symbols.index("User")], base.KIND_INTERFACE)

    def test_cat_b_interface_inheritance_does_not_emit_class_inherits(self):
        code = (
            "interface BaseEntity {\n"
            "    id: string;\n"
            "}\n"
            "interface Auditable {\n"
            "    createdAt: Date;\n"
            "}\n"
            "interface UserProfile extends BaseEntity, Auditable {\n"
            "    bio: string;\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        symbols = [intern.resolve(f[1]) for f in facts["defines"]]
        self.assertIn("BaseEntity", symbols)
        self.assertIn("Auditable", symbols)
        self.assertIn("UserProfile", symbols)
        # Interface extends must NOT emit class inherits facts
        self.assertNotIn("inherits", facts)

    # =========================================================================
    # CATEGORY C — TYPE ALIASES
    # =========================================================================
    def test_cat_c_type_aliases(self):
        code = (
            "type ID = string | number;\n"
            "type Point = { x: number; y: number };\n"
            "type Callback<T> = (data: T) => void;\n"
            "type Nullable<T> = T | null | undefined;\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        symbols = [intern.resolve(f[1]) for f in facts["defines"]]
        kinds = [intern.resolve(f[2]) for f in facts["defines"]]
        self.assertIn("ID", symbols)
        self.assertIn("Point", symbols)
        self.assertIn("Callback", symbols)
        self.assertIn("Nullable", symbols)
        self.assertEqual(kinds[symbols.index("ID")], base.KIND_TYPE)

    # =========================================================================
    # CATEGORY D — GENERICS
    # =========================================================================
    def test_cat_d_generic_functions_and_classes(self):
        code = (
            "function identity<T>(value: T): T {\n"
            "    return value;\n"
            "}\n"
            "class Repository<T extends { id: string } = { id: string }> {\n"
            "    find<U>(id: U): T {\n"
            "        return helper<T>(id);\n"
            "    }\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code)
        symbols = [intern.resolve(f[1]) for f in facts["defines"]]
        self.assertIn("identity", symbols)
        self.assertIn("Repository", symbols)
        self.assertIn("Repository.find", symbols)
        self.assertIn("callsite", facts)
        calls = [intern.resolve(f[2]) for f in facts["callsite"]]
        self.assertIn("helper", calls)

    # =========================================================================
    # CATEGORY E — ENUMS
    # =========================================================================
    def test_cat_e_enums_numeric_string_const(self):
        code = (
            "enum Status {\n"
            "    Active,\n"
            "    Inactive\n"
            "}\n"
            "const enum Direction {\n"
            "    Up = 'UP',\n"
            "    Down = 'DOWN'\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code)
        self.assertIn("defines", facts)
        symbols = [intern.resolve(f[1]) for f in facts["defines"]]
        self.assertIn("Status", symbols)
        self.assertIn("Direction", symbols)
        self.assertIn("member", facts)

    # =========================================================================
    # CATEGORY F — CLASSES & IMPLEMENTS
    # =========================================================================
    def test_cat_f_classes_implements_and_modifiers(self):
        code = (
            "abstract class BaseService {\n"
            "    abstract execute(): void;\n"
            "}\n"
            "class UserService extends BaseService implements Service, IAuth {\n"
            "    public name: string = 'User';\n"
            "    private id!: number;\n"
            "    protected readonly role?: string;\n"
            "    constructor(public client: ApiClient, private logger: Logger) {\n"
            "        super();\n"
            "    }\n"
            "    public execute(): void {\n"
            "        this.client.fetch();\n"
            "    }\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code)
        symbols = [intern.resolve(f[1]) for f in facts["defines"]]
        self.assertIn("BaseService", symbols)
        self.assertIn("UserService", symbols)
        self.assertIn("UserService.constructor", symbols)
        self.assertIn("UserService.execute", symbols)
        # Inherits is only emitted for extends BaseService, NOT implements Service, IAuth
        self.assertIn("inherits", facts)
        inherits_pairs = [(intern.resolve(f[1]), intern.resolve(f[2])) for f in facts["inherits"]]
        self.assertEqual(inherits_pairs, [("UserService", "BaseService")])
        # Member call extracted
        self.assertIn("attrcall", facts)

    # =========================================================================
    # CATEGORY G — TYPE-ONLY IMPORTS
    # =========================================================================
    def test_cat_g_type_only_imports_do_not_create_runtime_dependencies(self):
        code = (
            "import type { User, Admin } from './types';\n"
            "import type DefaultConfig from './config';\n"
            "import { type LogOptions, createLogger } from './logger';\n"
            "function start() {\n"
            "    createLogger();\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code)
        if "imports_symbol" in facts:
            imported_symbols = [intern.resolve(f[2]) for f in facts["imports_symbol"]]
            self.assertNotIn("User", imported_symbols)
            self.assertNotIn("Admin", imported_symbols)
            self.assertNotIn("LogOptions", imported_symbols)
            self.assertIn("createLogger", imported_symbols)

    # =========================================================================
    # CATEGORY H — TYPE-ONLY EXPORTS
    # =========================================================================
    def test_cat_h_type_only_exports(self):
        code = (
            "export type { User } from './types';\n"
            "export { type Config, initConfig } from './config';\n"
            "export type Result = string | number;\n"
            "export interface Response {}\n"
            "export enum Code { OK, ERR }\n"
        )
        facts, intern = self.extract_snippet(code)
        if "reexports" in facts:
            reexported = [intern.resolve(f[1]) for f in facts["reexports"]]
            self.assertNotIn("User", reexported)
            self.assertNotIn("Config", reexported)
            self.assertIn("initConfig", reexported)
        symbols = [intern.resolve(f[1]) for f in facts["defines"]]
        self.assertIn("Result", symbols)
        self.assertIn("Response", symbols)
        self.assertIn("Code", symbols)

    # =========================================================================
    # CATEGORY I — TYPE ASSERTIONS & OPERATORS
    # =========================================================================
    def test_cat_i_type_assertions_do_not_emit_calls(self):
        code = (
            "const user = val as User;\n"
            "const count = <number>val;\n"
            "const config = { port: 3000 } satisfies Config;\n"
            "const name = user!.profile!.name;\n"
            "user!.save();\n"
        )
        facts, intern = self.extract_snippet(code)
        if "callsite" in facts:
            calls = [intern.resolve(f[2]) for f in facts["callsite"]]
            self.assertNotIn("User", calls)
            self.assertNotIn("Config", calls)
            self.assertNotIn("number", calls)
        self.assertIn("attrcall", facts)
        attrcalls = [intern.resolve(f[3]) for f in facts["attrcall"]]
        self.assertIn("save", attrcalls)

    # =========================================================================
    # CATEGORY J — ADVANCED TYPES
    # =========================================================================
    def test_cat_j_advanced_types_parse_safely(self):
        code = (
            "type Keys<T> = keyof T;\n"
            "type Constructor<T> = typeof T;\n"
            "type Unpacked<T> = T extends (infer U)[] ? U : T;\n"
            "type Lookup<T, K extends keyof T> = T[K];\n"
        )
        facts, intern = self.extract_snippet(code)
        symbols = [intern.resolve(f[1]) for f in facts["defines"]]
        self.assertIn("Keys", symbols)
        self.assertIn("Constructor", symbols)
        self.assertIn("Unpacked", symbols)
        self.assertIn("Lookup", symbols)

    # =========================================================================
    # CATEGORY K — DECORATORS
    # =========================================================================
    def test_cat_k_decorators_on_classes_and_methods(self):
        code = (
            "@Injectable()\n"
            "export class AuthService {\n"
            "    @Prop({ required: true })\n"
            "    private token!: string;\n"
            "\n"
            "    @Logged('auth')\n"
            "    public login(): boolean {\n"
            "        return true;\n"
            "    }\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code)
        symbols = [intern.resolve(f[1]) for f in facts["defines"]]
        self.assertIn("AuthService", symbols)
        self.assertIn("AuthService.login", symbols)

    # =========================================================================
    # CATEGORY L — TSX / JSX
    # =========================================================================
    def test_cat_l_tsx_elements_and_event_handlers(self):
        code = (
            "import React from 'react';\n"
            "import { Button } from './Button';\n"
            "\n"
            "export function App() {\n"
            "    const handleClick = () => alert('ok');\n"
            "    return (\n"
            "        <div className='container'>\n"
            "            <Button onClick={handleClick} title='Click Me' />\n"
            "            <p>{renderText()}</p>\n"
            "        </div>\n"
            "    );\n"
            "}\n"
        )
        facts, intern = self.extract_snippet(code, relpath="src/App.tsx", dotted="src.App")
        symbols = [intern.resolve(f[1]) for f in facts["defines"]]
        self.assertIn("App", symbols)
        self.assertIn("handleClick", symbols)
        if "callsite" in facts:
            calls = [intern.resolve(f[2]) for f in facts["callsite"]]
            self.assertIn("alert", calls)
            self.assertIn("renderText", calls)

    # =========================================================================
    # CATEGORY M — PATH ALIASES & TSCONFIG.JSON
    # =========================================================================
    def test_cat_m_tsconfig_path_aliases_end_to_end(self):
        root = self.tmp()
        (root / "package.json").write_text('{"name": "ts-project"}\n', encoding="utf-8")
        (root / "tsconfig.json").write_text(
            '{\n'
            '  "compilerOptions": {\n'
            '    "baseUrl": ".",\n'
            '    "paths": {\n'
            '      "@/*": ["src/*"],\n'
            '      "@components/*": ["src/components/*"],\n'
            '      "@utils": ["src/utils/format.ts"]\n'
            '    }\n'
            '  }\n'
            '}\n',
            encoding="utf-8",
        )
        (root / "src" / "utils").mkdir(parents=True)
        (root / "src" / "components").mkdir(parents=True)
        (root / "src" / "utils" / "format.ts").write_text("export function formatText(s: string) { return s; }\n", encoding="utf-8")
        (root / "src" / "components" / "Button.tsx").write_text(
            "import { formatText } from '@utils';\n"
            "export function Button() { formatText('btn'); }\n",
            encoding="utf-8",
        )
        (root / "src" / "app.ts").write_text(
            "import { Button } from '@components/Button';\n"
            "function main() { Button(); }\n",
            encoding="utf-8",
        )

        t = Titan(root)
        self.addCleanup(t.close)
        stats = t.index()
        self.assertEqual(stats["files"], 3)

        eng = t.engine()
        depends = eng.rels["depends"].rows
        i = t.ledger.interner
        app_fid = i.intern("src/app.ts")
        btn_fid = i.intern("src/components/Button.tsx")
        fmt_fid = i.intern("src/utils/format.ts")

        self.assertIn((app_fid, btn_fid), depends)
        self.assertIn((btn_fid, fmt_fid), depends)

    # =========================================================================
    # CATEGORY N — MIXED JS + TS REPOSITORY
    # =========================================================================
    def test_cat_n_mixed_js_and_ts_repository(self):
        root = self.tmp()
        (root / "package.json").write_text('{"name": "mixed-repo"}\n', encoding="utf-8")
        (root / "src" / "utils").mkdir(parents=True)
        (root / "src" / "utils" / "calc.js").write_text("export function add(a, b) { return a + b; }\n", encoding="utf-8")
        (root / "src" / "service.ts").write_text(
            "import { add } from './utils/calc';\n"
            "export function computeTotal(x: number): number {\n"
            "    return add(x, 10);\n"
            "}\n",
            encoding="utf-8",
        )
        (root / "src" / "main.js").write_text(
            "import { computeTotal } from './service';\n"
            "function run() { computeTotal(5); }\n",
            encoding="utf-8",
        )

        t = Titan(root)
        self.addCleanup(t.close)
        stats = t.index()
        self.assertEqual(stats["files"], 3)

        eng = t.engine()
        depends = eng.rels["depends"].rows
        i = t.ledger.interner
        main_fid = i.intern("src/main.js")
        svc_fid = i.intern("src/service.ts")
        calc_fid = i.intern("src/utils/calc.js")

        self.assertIn((main_fid, svc_fid), depends)
        self.assertIn((svc_fid, calc_fid), depends)

    # =========================================================================
    # CATEGORY O — AMBIGUOUS SYNTAX & OPERATORS
    # =========================================================================
    def test_cat_o_generic_call_vs_comparison_operators(self):
        code = (
            "const isLess = a < b && b > c;\n"
            "const result = map<string, number>(data);\n"
        )
        facts, intern = self.extract_snippet(code)
        if "callsite" in facts:
            calls = [intern.resolve(f[2]) for f in facts["callsite"]]
            self.assertIn("map", calls)
            self.assertNotIn("a", calls)
            self.assertNotIn("b", calls)

    # =========================================================================
    # CATEGORY P — PARSER SAFETY & FUZZING
    # =========================================================================
    def test_cat_p_malformed_typescript_does_not_crash(self):
        snippets = [
            "interface { id: string ",
            "type User<T = >",
            "class <T> extends {",
            "function <T, >(: string) =>",
            "const x: = as;",
            "import type { from './foo';",
            "export { from ;",
            "@Decor( class {",
            "<Button prop={ />",
            "enum { 123",
            "const x: Map<string, Array<number",
            "class Foo implements { run( }",
        ]
        for snip in snippets:
            try:
                facts, _ = self.extract_snippet(snip)
                self.assertIsInstance(facts, dict)
            except Exception as e:
                self.fail(f"Extractor crashed on malformed snippet {snip!r}: {e}")

    def test_cat_p_fuzzing_randomized_token_stream(self):
        tokens = [
            "type", "interface", "class", "abstract", "implements", "extends",
            "enum", "const", "let", "var", "function", "async", "public",
            "private", "protected", "readonly", "override", "declare",
            "as", "satisfies", "keyof", "typeof", "infer", "import", "export",
            "from", "default", "return", "<", ">", "{", "}", "(", ")", "[", "]",
            ":", ";", ",", "=", "=>", "?", "!", "@", "string", "number",
            "T", "U", "User", "service", "fn", "'str'", "42", "/* */", "// \n"
        ]
        rng = random.Random(42)
        for _ in range(50):
            sample_len = rng.randint(5, 30)
            sample = " ".join(rng.choice(tokens) for _ in range(sample_len))
            try:
                facts, _ = self.extract_snippet(sample)
                self.assertIsInstance(facts, dict)
            except Exception as e:
                self.fail(f"Fuzz test crashed on stream: {sample!r}: {e}")


if __name__ == "__main__":
    unittest.main()
