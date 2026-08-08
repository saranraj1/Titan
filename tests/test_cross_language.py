"""Test suite for Cross-Language Evidence Graph in Titan.

Validates that:
1. Server HTTP route definitions are extracted from Python, JavaScript, and TypeScript.
2. Client HTTP calls (fetch, axios, requests, urllib, etc.) are extracted.
3. Cross-language boundaries connect client calls to server endpoints only with compatible method + normalized route.
4. Negative cases (method mismatch, path mismatch, dynamic URLs, comments, docstrings) are strictly rejected.
5. Graph, boundaries, and provenance explanation reflect cross-language evidence.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from titan import config, hashing
from titan.extract import base, jsextract, pyextract, tsextract
from titan.intern import Interner
from titan.query.api import Titan


class TestCrossLanguageEvidence(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="titan-cross-lang-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        # Create minimal .titan rules and manifest structure
        (self.tmp / ".titan").mkdir(parents=True, exist_ok=True)
        rules_src = Path(__file__).resolve().parent.parent / "rules" / "core.dl"
        if rules_src.exists():
            (self.tmp / ".titan" / "core.dl").write_text(
                rules_src.read_text(encoding="utf-8"), encoding="utf-8"
            )

    def _index_and_query(self) -> Titan:
        t = Titan(self.tmp)
        t.index()
        return t

    def test_python_fastapi_to_typescript_fetch(self) -> None:
        """Python FastAPI backend endpoint matched by TypeScript fetch client."""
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

        ts_file = self.tmp / "frontend" / "src" / "api.ts"
        ts_file.parent.mkdir(parents=True, exist_ok=True)
        ts_file.write_text(
            """export async function getUsers() {
    const res = await fetch("/api/users");
    return res.json();
}
""",
            encoding="utf-8",
        )

        t = self._index_and_query()
        bounds = t.boundaries()
        self.assertEqual(len(bounds), 1)
        b = bounds[0]
        self.assertEqual(b["caller_file"], "frontend/src/api.ts")
        self.assertEqual(b["caller_symbol"], "getUsers")
        self.assertEqual(b["server_file"], "backend/routes/users.py")
        self.assertEqual(b["server_symbol"], "get_users")
        self.assertEqual(b["method"], "GET")
        self.assertEqual(b["path"], "/api/users")
        self.assertEqual(b["protocol"], "http")

        # Provenance / explain_boundary
        explanation = t.explain_boundary("frontend/src/api.ts", "backend/routes/users.py")
        self.assertEqual(len(explanation), 1)
        self.assertEqual(explanation[0]["method"], "GET")
        self.assertEqual(explanation[0]["path"], "/api/users")

        # Graph contains boundary edge
        g = t.graph()
        self.assertIn("frontend/src/api.ts", g["nodes"])
        self.assertIn("backend/routes/users.py", g["nodes"])
        self.assertTrue(
            any(
                edge["from"] == "frontend/src/api.ts"
                and edge["to"] == "backend/routes/users.py"
                and edge["type"] == "http"
                for edge in g["boundaries"]
            )
        )

    def test_express_js_to_python_requests(self) -> None:
        """Express.js server endpoint matched by Python requests client."""
        js_file = self.tmp / "server" / "app.js"
        js_file.parent.mkdir(parents=True, exist_ok=True)
        js_file.write_text(
            """const express = require('express');
const app = express();

app.post("/api/items", createItem);

function createItem(req, res) {
    res.json({ ok: true });
}
""",
            encoding="utf-8",
        )

        py_file = self.tmp / "client" / "sync.py"
        py_file.parent.mkdir(parents=True, exist_ok=True)
        py_file.write_text(
            """import requests

def send_item(payload):
    return requests.post("http://localhost:3000/api/items", json=payload)
""",
            encoding="utf-8",
        )

        t = self._index_and_query()
        bounds = t.boundaries()
        self.assertEqual(len(bounds), 1)
        b = bounds[0]
        self.assertEqual(b["caller_file"], "client/sync.py")
        self.assertEqual(b["server_file"], "server/app.js")
        self.assertEqual(b["method"], "POST")
        self.assertEqual(b["path"], "/api/items")

    def test_nestjs_typescript_to_js_axios(self) -> None:
        """NestJS TypeScript controller matched by JS axios client."""
        ts_file = self.tmp / "server" / "user.controller.ts"
        ts_file.parent.mkdir(parents=True, exist_ok=True)
        ts_file.write_text(
            """export class UserController {
    @Get("/api/profile")
    getProfile() {
        return { user: "admin" };
    }
}
""",
            encoding="utf-8",
        )

        js_file = self.tmp / "client" / "profile.js"
        js_file.parent.mkdir(parents=True, exist_ok=True)
        js_file.write_text(
            """const axios = require('axios');

function loadProfile() {
    return axios.get("/api/profile");
}
""",
            encoding="utf-8",
        )

        t = self._index_and_query()
        bounds = t.boundaries()
        self.assertEqual(len(bounds), 1)
        b = bounds[0]
        self.assertEqual(b["caller_file"], "client/profile.js")
        self.assertEqual(b["server_file"], "server/user.controller.ts")
        self.assertEqual(b["method"], "GET")
        self.assertEqual(b["path"], "/api/profile")

    def test_python_multi_method_route(self) -> None:
        """Flask @app.route with multiple methods matches corresponding client calls."""
        py_file = self.tmp / "backend" / "api.py"
        py_file.parent.mkdir(parents=True, exist_ok=True)
        py_file.write_text(
            """@app.route("/api/resource", methods=["GET", "POST", "DELETE"])
def handle_resource():
    pass
""",
            encoding="utf-8",
        )

        ts_file = self.tmp / "frontend" / "client.ts"
        ts_file.parent.mkdir(parents=True, exist_ok=True)
        ts_file.write_text(
            """export async function getRes() {
    return fetch("/api/resource");
}

export async function deleteRes() {
    return fetch("/api/resource", { method: 'DELETE' });
}
""",
            encoding="utf-8",
        )

        t = self._index_and_query()
        bounds = t.boundaries()
        self.assertEqual(len(bounds), 2)
        methods = {b["method"] for b in bounds}
        self.assertEqual(methods, {"GET", "DELETE"})

    def test_negative_method_mismatch(self) -> None:
        """GET client does not match POST endpoint."""
        py_file = self.tmp / "backend" / "orders.py"
        py_file.parent.mkdir(parents=True, exist_ok=True)
        py_file.write_text(
            """@app.post("/api/orders")
def create_order():
    pass
""",
            encoding="utf-8",
        )

        ts_file = self.tmp / "frontend" / "orders.ts"
        ts_file.parent.mkdir(parents=True, exist_ok=True)
        ts_file.write_text(
            """export function getOrders() {
    return fetch("/api/orders");
}
""",
            encoding="utf-8",
        )

        t = self._index_and_query()
        bounds = t.boundaries()
        self.assertEqual(len(bounds), 0)

    def test_negative_path_prefix_mismatch(self) -> None:
        """Path /users does not match /api/users."""
        py_file = self.tmp / "backend" / "users.py"
        py_file.parent.mkdir(parents=True, exist_ok=True)
        py_file.write_text(
            """@app.get("/api/users")
def get_users():
    pass
""",
            encoding="utf-8",
        )

        ts_file = self.tmp / "frontend" / "users.ts"
        ts_file.parent.mkdir(parents=True, exist_ok=True)
        ts_file.write_text(
            """export function fetchUsers() {
    return fetch("/users");
}
""",
            encoding="utf-8",
        )

        t = self._index_and_query()
        bounds = t.boundaries()
        self.assertEqual(len(bounds), 0)

    def test_dynamic_url_creates_unresolved_not_false_boundary(self) -> None:
        """Dynamic URL variable emits unresolved fact without false boundary."""
        py_file = self.tmp / "backend" / "users.py"
        py_file.parent.mkdir(parents=True, exist_ok=True)
        py_file.write_text(
            """@app.get("/api/users")
def get_users():
    pass
""",
            encoding="utf-8",
        )

        ts_file = self.tmp / "frontend" / "client.ts"
        ts_file.parent.mkdir(parents=True, exist_ok=True)
        ts_file.write_text(
            """function callDynamic(endpointUrl: string) {
    return fetch(endpointUrl);
}
""",
            encoding="utf-8",
        )

        t = self._index_and_query()
        bounds = t.boundaries()
        self.assertEqual(len(bounds), 0)

        # Check coverage unresolved reasons
        cov = t.coverage()
        self.assertIn("dynamic", cov["unresolved_reasons"])

    def test_comments_and_docstrings_ignored(self) -> None:
        """String literals in comments and docstrings never create endpoints or calls."""
        py_file = self.tmp / "backend" / "docs.py"
        py_file.parent.mkdir(parents=True, exist_ok=True)
        py_file.write_text(
            '''"""
Documentation file.
Example call: fetch("/api/docs")
Example route: @app.get("/api/docs")
"""
# fetch("/api/docs")
# app.get("/api/docs")
def helper():
    pass
''',
            encoding="utf-8",
        )

        ts_file = self.tmp / "frontend" / "docs.ts"
        ts_file.parent.mkdir(parents=True, exist_ok=True)
        ts_file.write_text(
            """// fetch("/api/docs")
// app.get("/api/docs")
/*
  Another comment mentioning GET /api/docs
*/
export function noop() {}
""",
            encoding="utf-8",
        )

        t = self._index_and_query()
        bounds = t.boundaries()
        self.assertEqual(len(bounds), 0)


if __name__ == "__main__":
    unittest.main()
