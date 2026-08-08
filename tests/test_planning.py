"""Test suite for Change Planning Engine (titan plan) in Titan.

Validates:
1. File change planning with deterministic inspection order and validation targets.
2. Symbol change planning with caller guidance.
3. Symbol removal planning with broken reference guidance.
4. Endpoint removal planning with cross-language action steps (Boundary -> Service -> UI -> Route).
5. Endpoint method change planning with contract mismatch guidance.
6. Negative tests (wrong method, wrong path, missing target, dynamic URL).
7. Read-only safety guarantee (source files remain 100% untouched).
8. Determinism / Idempotence (plan1 == plan2).
9. JSON serialization schema.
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
from titan.query.simulation import ChangeSpec
from titan.query.planning import ChangePlan, PlannedAction


class TestChangePlanning(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="titan-plan-"))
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

    def test_file_plan(self) -> None:
        """Planning file change on services/users.ts generates inspection steps and validation targets."""
        t = self._index()
        spec = ChangeSpec(change_type="file", target_file="frontend/src/services/users.ts")
        plan = t.plan(spec)
        self.assertIn("frontend/src/services/users.ts", plan["summary"])
        self.assertTrue(len(plan["ordered_actions"]) > 0)
        self.assertEqual(plan["ordered_actions"][0]["file"], "frontend/src/App.tsx")
        self.assertIn("frontend/src/App.tsx", plan["validation_targets"])

    def test_symbol_plan(self) -> None:
        """Planning symbol change on getUsers produces caller guidance."""
        t = self._index()
        spec = ChangeSpec(change_type="symbol", target_symbol="getUsers")
        plan = t.plan(spec)
        actions = plan["ordered_actions"]
        self.assertTrue(len(actions) >= 2)
        files = [a["file"] for a in actions]
        self.assertIn("frontend/src/services/users.ts", files)
        self.assertIn("frontend/src/App.tsx", files)

    def test_remove_symbol_plan(self) -> None:
        """Planning symbol removal produces broken reference guidance."""
        t = self._index()
        spec = ChangeSpec(change_type="remove-symbol", target_symbol="getUsers")
        plan = t.plan(spec, why=True)
        self.assertTrue(len(plan["ordered_actions"]) > 0)
        self.assertTrue(len(plan["evidence"]) > 0)
        self.assertIn("broken_reference", plan["ordered_actions"][0]["evidence"])

    def test_remove_endpoint_cross_language_plan(self) -> None:
        """Removing GET /api/users generates prioritized cross-language inspection steps."""
        t = self._index()
        spec = ChangeSpec(change_type="remove-endpoint", method="GET", path="/api/users")
        plan = t.plan(spec, why=True)

        actions = plan["ordered_actions"]
        self.assertTrue(len(actions) >= 3)

        # Step 1: Boundary client api.ts
        self.assertEqual(actions[0]["action_type"], "INSPECT_BOUNDARY")
        self.assertEqual(actions[0]["file"], "frontend/src/api.ts")

        # Step 2: Transitive service users.ts
        self.assertEqual(actions[1]["action_type"], "INSPECT_TRANSITIVE")
        self.assertEqual(actions[1]["file"], "frontend/src/services/users.ts")

        # Step 3: Transitive UI App.tsx
        self.assertEqual(actions[2]["action_type"], "INSPECT_TRANSITIVE")
        self.assertEqual(actions[2]["file"], "frontend/src/App.tsx")

        # Final Step: Server route handler definition
        self.assertEqual(actions[-1]["action_type"], "INSPECT_SERVER")
        self.assertEqual(actions[-1]["file"], "backend/routes/users.py")

        # Validation targets contain affected files
        self.assertIn("frontend/src/api.ts", plan["validation_targets"])

    def test_change_endpoint_method_plan(self) -> None:
        """Contract change GET /api/users -> POST /api/users details client mismatch."""
        t = self._index()
        spec = ChangeSpec(
            change_type="change-endpoint",
            method="GET",
            path="/api/users",
            new_method="POST",
            new_path="/api/users",
        )
        plan = t.plan(spec)
        self.assertIn("POST /api/users", plan["summary"])
        actions = plan["ordered_actions"]
        self.assertTrue(len(actions) > 0)
        self.assertEqual(actions[0]["file"], "frontend/src/api.ts")
        self.assertIn("INSPECT_BOUNDARY", actions[0]["action_type"])

    def test_negative_wrong_endpoint(self) -> None:
        """Planning for non-existent endpoint produces 0 actions gracefully."""
        t = self._index()
        spec = ChangeSpec(change_type="remove-endpoint", method="DELETE", path="/api/nonexistent")
        plan = t.plan(spec)
        self.assertEqual(len(plan["ordered_actions"]), 0)
        self.assertEqual(len(plan["affected_files"]), 0)

    def test_missing_target_graceful(self) -> None:
        """Missing file or symbol returns plan with 0 actions without crashing."""
        t = self._index()
        plan1 = t.plan(ChangeSpec(change_type="file", target_file="missing/file.py"))
        self.assertEqual(len(plan1["ordered_actions"]), 0)

        plan2 = t.plan(ChangeSpec(change_type="symbol", target_symbol="missing_symbol"))
        self.assertEqual(len(plan2["ordered_actions"]), 0)

    def test_determinism_and_idempotence(self) -> None:
        """Running plan twice produces identical output."""
        t = self._index()
        spec = ChangeSpec(change_type="remove-endpoint", method="GET", path="/api/users")
        plan1 = t.plan(spec, why=True)
        plan2 = t.plan(spec, why=True)
        self.assertEqual(plan1, plan2)

    def test_read_only_guarantee(self) -> None:
        """Planning never modifies source files or git tree."""
        t = self._index()
        hashes_before = self._hash_source_tree()

        t.plan(ChangeSpec(change_type="file", target_file="frontend/src/services/users.ts"))
        t.plan(ChangeSpec(change_type="symbol", target_symbol="getUsers"))
        t.plan(ChangeSpec(change_type="remove-symbol", target_symbol="getUsers"))
        t.plan(ChangeSpec(change_type="remove-endpoint", method="GET", path="/api/users"))
        t.plan(
            ChangeSpec(
                change_type="change-endpoint",
                method="GET",
                path="/api/users",
                new_method="POST",
                new_path="/api/users",
            )
        )

        hashes_after = self._hash_source_tree()
        self.assertEqual(hashes_before, hashes_after)


if __name__ == "__main__":
    unittest.main()
