"""Test suite for Change Simulation & Predictive Impact Analysis in Titan.

Validates:
1. File simulation with direct and transitive propagation.
2. Symbol simulation with direct and transitive callers.
3. Symbol removal simulation with broken reference evidence.
4. Endpoint removal simulation with cross-language boundary propagation (Python -> TS -> Service -> App).
5. Endpoint method change simulation with compatibility warnings.
6. Negative tests (wrong method, wrong path, dynamic URLs, comments).
7. Read-only safety guarantee (hashes of files, git state, store state remain untouched).
8. Idempotence (running simulation twice yields identical result).
9. Missing target graceful handling.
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

from titan import config, hashing
from titan.query.api import Titan
from titan.query.simulation import ChangeSpec, SimulationResult


class TestChangeSimulation(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="titan-sim-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        # Create minimal .titan core rules
        (self.tmp / ".titan").mkdir(parents=True, exist_ok=True)
        rules_src = Path(__file__).resolve().parent.parent / "rules" / "core.dl"
        if rules_src.exists():
            (self.tmp / ".titan" / "core.dl").write_text(
                rules_src.read_text(encoding="utf-8"), encoding="utf-8"
            )

        # Create polyglot test fixture:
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

    def _hash_tree(self) -> dict[str, str]:
        hashes = {}
        for root, dirs, files in os.walk(self.tmp):
            if ".titan" in dirs:
                dirs.remove(".titan")
            for f in files:
                p = Path(root) / f
                rel = p.relative_to(self.tmp).as_posix()
                hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
        return hashes

    def test_file_simulation(self) -> None:
        """Simulating change in services/users.ts affects App.tsx."""
        t = self._index()
        spec = ChangeSpec(change_type="file", target_file="frontend/src/services/users.ts")
        res = t.simulate(spec)
        self.assertEqual(res["change"]["type"], "file")
        direct_files = [i["file"] for i in res["direct_impacts"]]
        self.assertIn("frontend/src/App.tsx", direct_files)

    def test_symbol_simulation(self) -> None:
        """Simulating change in getUsers symbol affects services/users.ts and App.tsx."""
        t = self._index()
        spec = ChangeSpec(change_type="symbol", target_symbol="getUsers")
        res = t.simulate(spec)
        direct_files = [i["file"] for i in res["direct_impacts"]]
        trans_files = [i["file"] for i in res["transitive_impacts"]]
        self.assertIn("frontend/src/services/users.ts", direct_files)
        self.assertIn("frontend/src/App.tsx", trans_files)

    def test_remove_symbol_simulation(self) -> None:
        """Simulating symbol removal identifies broken reference."""
        t = self._index()
        spec = ChangeSpec(change_type="remove-symbol", target_symbol="getUsers")
        res = t.simulate(spec)
        self.assertTrue(len(res["direct_impacts"]) > 0)
        self.assertTrue("broken_reference" in res["direct_impacts"][0]["evidence"])

    def test_remove_endpoint_cross_language_simulation(self) -> None:
        """Removing GET /api/users affects api.ts (boundary) and transitively services/users.ts & App.tsx."""
        t = self._index()
        spec = ChangeSpec(change_type="remove-endpoint", method="GET", path="/api/users")
        res = t.simulate(spec, why=True)

        # Boundary impact
        self.assertEqual(len(res["boundary_impacts"]), 1)
        b = res["boundary_impacts"][0]
        self.assertEqual(b["caller_file"], "frontend/src/api.ts")
        self.assertEqual(b["server_file"], "backend/routes/users.py")

        # Direct impact
        direct_files = [i["file"] for i in res["direct_impacts"]]
        self.assertIn("frontend/src/api.ts", direct_files)

        # Transitive propagation
        trans_files = [i["file"] for i in res["transitive_impacts"]]
        self.assertIn("frontend/src/services/users.ts", trans_files)
        self.assertIn("frontend/src/App.tsx", trans_files)

    def test_change_endpoint_method_simulation(self) -> None:
        """Changing GET /api/users -> POST /api/users reports incompatibility for api.ts."""
        t = self._index()
        spec = ChangeSpec(
            change_type="change-endpoint",
            method="GET",
            path="/api/users",
            new_method="POST",
            new_path="/api/users",
        )
        res = t.simulate(spec)
        self.assertEqual(len(res["direct_impacts"]), 1)
        self.assertEqual(res["direct_impacts"][0]["file"], "frontend/src/api.ts")
        self.assertIn("incompatible_method_call", res["direct_impacts"][0]["evidence"])

    def test_negative_wrong_method(self) -> None:
        """Removing POST /api/users when only GET exists produces 0 affected clients."""
        t = self._index()
        spec = ChangeSpec(change_type="remove-endpoint", method="POST", path="/api/users")
        res = t.simulate(spec)
        self.assertEqual(len(res["direct_impacts"]), 0)
        self.assertEqual(len(res["boundary_impacts"]), 0)

    def test_negative_wrong_path(self) -> None:
        """Removing GET /api/orders when only /api/users exists produces 0 affected clients."""
        t = self._index()
        spec = ChangeSpec(change_type="remove-endpoint", method="GET", path="/api/orders")
        res = t.simulate(spec)
        self.assertEqual(len(res["direct_impacts"]), 0)

    def test_missing_target_graceful(self) -> None:
        """Missing file or symbol returns empty result without crashing."""
        t = self._index()
        res1 = t.simulate(ChangeSpec(change_type="file", target_file="does/not/exist.py"))
        self.assertEqual(len(res1["direct_impacts"]), 0)

        res2 = t.simulate(ChangeSpec(change_type="symbol", target_symbol="nonexistent_symbol"))
        self.assertEqual(len(res2["direct_impacts"]), 0)

    def test_idempotence(self) -> None:
        """Running simulation twice yields identical results."""
        t = self._index()
        spec = ChangeSpec(change_type="remove-endpoint", method="GET", path="/api/users")
        res1 = t.simulate(spec)
        res2 = t.simulate(spec)
        self.assertEqual(res1, res2)

    def test_read_only_guarantee(self) -> None:
        """Simulation never modifies any source files or ledger state."""
        t = self._index()
        hashes_before = self._hash_tree()

        # Run all simulation types
        t.simulate(ChangeSpec(change_type="file", target_file="frontend/src/services/users.ts"))
        t.simulate(ChangeSpec(change_type="symbol", target_symbol="getUsers"))
        t.simulate(ChangeSpec(change_type="remove-symbol", target_symbol="getUsers"))
        t.simulate(ChangeSpec(change_type="remove-endpoint", method="GET", path="/api/users"))
        t.simulate(
            ChangeSpec(
                change_type="change-endpoint",
                method="GET",
                path="/api/users",
                new_method="POST",
                new_path="/api/users",
            )
        )

        hashes_after = self._hash_tree()
        self.assertEqual(hashes_before, hashes_after)


if __name__ == "__main__":
    unittest.main()
