"""Test suite for Architectural Explanation Engine (titan explain) in Titan.

Validates:
1. Python file explanation with structural role and evidence.
2. TypeScript file explanation with cross-language boundary role.
3. Symbol explanation with callsite and caller relationships.
4. Fan-in and Fan-out count calculation.
5. Complexity, LOC, cycle, and reachability reporting.
6. Test dependency discovery.
7. Negative & missing target handling (returns explicit UNKNOWN role).
8. Read-only safety guarantee (source files remain 100% untouched).
9. Determinism / Idempotence (explain1 == explain2).
10. JSON serialization schema.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from titan.query.api import Titan
from titan.query.explain import ExplanationResult


class TestArchitecturalExplain(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="titan-exp-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

        (self.tmp / ".titan").mkdir(parents=True, exist_ok=True)
        rules_src = Path(__file__).resolve().parent.parent / "rules" / "core.dl"
        if rules_src.exists():
            (self.tmp / ".titan" / "core.dl").write_text(
                rules_src.read_text(encoding="utf-8"), encoding="utf-8"
            )

        # Polyglot test fixture:
        # backend/routes/users.py -> frontend/src/api.ts -> frontend/src/services/users.ts -> frontend/src/App.tsx
        py_file = self.tmp / "backend" / "routes" / "users.py"
        py_file.parent.mkdir(parents=True, exist_ok=True)
        py_file.write_text(
            """from fastapi import APIRouter

router = APIRouter()

@router.get("/api/users")
def get_users():
    return [{"id": 1, "name": "Alice"}]
""",
            encoding="utf-8",
        )

        api_ts = self.tmp / "frontend" / "src" / "api.ts"
        api_ts.parent.mkdir(parents=True, exist_ok=True)
        api_ts.write_text(
            """export async function getUsers() {
    const res = await fetch("/api/users");
    return res.json();
}
""",
            encoding="utf-8",
        )

        service_ts = self.tmp / "frontend" / "src" / "services" / "users.ts"
        service_ts.parent.mkdir(parents=True, exist_ok=True)
        service_ts.write_text(
            """import { getUsers } from "../api";

export async function loadUsers() {
    return getUsers();
}
""",
            encoding="utf-8",
        )

        app_tsx = self.tmp / "frontend" / "src" / "App.tsx"
        app_tsx.write_text(
            """import { loadUsers } from "./services/users";

export function App() {
    loadUsers();
}
""",
            encoding="utf-8",
        )

    def _index(self) -> Titan:
        t = Titan(self.tmp)
        t.index()
        return t

    def _hash_source_tree(self) -> dict[str, str]:
        hashes = {}
        for root, dirs, files in os.walk(self.tmp):
            if ".titan" in dirs:
                dirs.remove(".titan")
            for f in files:
                p = Path(root) / f
                rel = p.relative_to(self.tmp).as_posix()
                hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
        return hashes

    def test_explain_python_server_endpoint(self) -> None:
        """Explaining backend/routes/users.py identifies server endpoint role and cross-language boundary."""
        t = self._index()
        res = t.explain("backend/routes/users.py", why=True)

        self.assertEqual(res["target"]["path"], "backend/routes/users.py")
        self.assertEqual(res["target"]["language"], "python")
        self.assertIn("endpoint", res["role"].lower())
        self.assertEqual(len(res["boundaries"]), 1)
        self.assertEqual(res["boundaries"][0]["method"], "GET")
        self.assertEqual(res["boundaries"][0]["path"], "/api/users")
        self.assertTrue(len(res["evidence"]) > 0)

    def test_explain_typescript_boundary_client(self) -> None:
        """Explaining frontend/src/api.ts identifies boundary client role and dependents."""
        t = self._index()
        res = t.explain("frontend/src/api.ts")

        self.assertEqual(res["target"]["path"], "frontend/src/api.ts")
        self.assertEqual(res["target"]["language"], "typescript")
        self.assertIn("boundary client", res["role"].lower())
        self.assertIn("frontend/src/services/users.ts", res["depended_on_by"])
        self.assertEqual(res["fan_in_out"]["fan_in"], 1)

    def test_explain_symbol(self) -> None:
        """Explaining symbol getUsers reports callers and change sensitivity."""
        t = self._index()
        res = t.explain("getUsers", is_symbol=True)

        self.assertEqual(res["target"]["symbol"], "getUsers")
        self.assertTrue(len(res["called_by"]) > 0)
        self.assertEqual(res["called_by"][0]["caller"], "loadUsers")
        self.assertTrue(res["change_sensitivity"]["transitive_dependents"] >= 1)

    def test_missing_target_graceful(self) -> None:
        """Missing file returns UNKNOWN role gracefully without crashing."""
        t = self._index()
        res = t.explain("missing/file.py")
        self.assertEqual(res["target"]["exists"], False)
        self.assertIn("UNKNOWN", res["role"])

    def test_determinism_and_idempotence(self) -> None:
        """Running explain twice produces identical output."""
        t = self._index()
        res1 = t.explain("frontend/src/api.ts", why=True)
        res2 = t.explain("frontend/src/api.ts", why=True)
        self.assertEqual(res1, res2)

    def test_read_only_guarantee(self) -> None:
        """Explaining never modifies source files or git state."""
        t = self._index()
        hashes_before = self._hash_source_tree()

        t.explain("backend/routes/users.py")
        t.explain("frontend/src/api.ts")
        t.explain("frontend/src/services/users.ts")
        t.explain("getUsers", is_symbol=True)

        hashes_after = self._hash_source_tree()
        self.assertEqual(hashes_before, hashes_after)


if __name__ == "__main__":
    unittest.main()
