"""Stable machine-readable adapter interface consuming TITAN 1.0.0 Core public APIs.

Strictly READ-ONLY and non-invasive. Does not modify Core contracts or execute target application code.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from .. import __version__ as CORE_VERSION
from ..query.api import NoIndex, Titan
from ..query.simulation import ChangeSpec


class AdapterError(Exception):
    """Base exception for adapter operations."""


class VersionMismatchError(AdapterError):
    """Raised when the underlying TITAN Core version is incompatible."""


class TitanAdapter:
    """Stable programmatic adapter wrapper around TITAN 1.0.0 Core."""

    def __init__(self, repo_path: str | Path) -> None:
        self.repo_path = Path(repo_path).resolve()
        if not self.repo_path.exists():
            raise AdapterError(f"Repository path does not exist: {self.repo_path}")
        self._titan: Titan | None = None

    def _get_titan(self) -> Titan:
        if self._titan is None:
            self._titan = Titan(self.repo_path)
        return self._titan

    def close(self) -> None:
        if self._titan is not None:
            self._titan.close()
            self._titan = None

    def __enter__(self) -> TitanAdapter:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    # -- Status & Availability ---------------------------------------

    @staticmethod
    def verify_version_compatibility(required_version: str, current_version: str = CORE_VERSION) -> bool:
        """Verify version compatibility deterministically. Raises VersionMismatchError on major mismatch."""
        req_major = required_version.split(".")[0]
        cur_major = current_version.split(".")[0]
        if req_major != cur_major:
            raise VersionMismatchError(
                f"Incompatible TITAN Core version: required >={req_major}.0.0, got {current_version}"
            )
        return True

    def get_status(self) -> dict[str, Any]:
        """Check TITAN index availability, version, and repository health."""
        t = self._get_titan()
        is_indexed = (self.repo_path / ".titan" / "manifest.json").exists()
        info: dict[str, Any] = {
            "version": CORE_VERSION,
            "repo_path": str(self.repo_path),
            "is_indexed": is_indexed,
            "read_only": True,
        }
        if is_indexed:
            try:
                cov = t.coverage()
                info["coverage"] = cov
            except Exception as e:
                info["index_error"] = str(e)
        return info

    def ensure_indexed(self) -> dict[str, Any]:
        """Index repository if not indexed, or refresh index."""
        t = self._get_titan()
        res = t.index()
        return res.to_dict() if hasattr(res, "to_dict") else res

    # -- High-Level Programmatic Operations --------------------------

    def analyze_diff(self, ref: str | None = None, staged: bool = False, why: bool = True) -> dict[str, Any]:
        """Analyze changes in working tree, staged index, or Git commit ref."""
        t = self._get_titan()
        res = t.diff(ref=ref, staged=staged, why=why)
        return res if isinstance(res, dict) else res.to_dict()

    def validate_changes(self, ref: str | None = None, staged: bool = False, why: bool = True) -> dict[str, Any]:
        """Produce evidence-backed validation target recommendations."""
        t = self._get_titan()
        res = t.validate(ref=ref, staged=staged, why=why)
        return res if isinstance(res, dict) else res.to_dict()

    def get_impact(self, target: str, why: bool = True) -> dict[str, Any]:
        """Calculate blast radius and dependent symbols/files for a file or symbol."""
        t = self._get_titan()
        res = t.impact(target, why=why)
        return res if isinstance(res, dict) else res.to_dict()

    def explain_symbol(self, target: str, why: bool = True) -> dict[str, Any]:
        """Generate architectural explanation and provenance tree for a file or symbol."""
        t = self._get_titan()
        res = t.explain(target, why=why)
        return res if isinstance(res, dict) else res.to_dict()

    def simulate_change(self, change_type: str, target_file: str | None = None, target_symbol: str | None = None) -> dict[str, Any]:
        """Simulate hypothetical change and compute predicted impacts."""
        t = self._get_titan()
        spec = ChangeSpec(change_type=change_type, target_file=target_file, target_symbol=target_symbol)
        res = t.simulate(spec)
        return res if isinstance(res, dict) else res.to_dict()

    def get_graph(self) -> dict[str, Any]:
        """Get structural dependency node and edge graph."""
        t = self._get_titan()
        return t.graph()

    def get_cycles(self) -> dict[str, Any]:
        """Get cyclic dependency analysis."""
        t = self._get_titan()
        return t.cycles()

    def get_hotspots(self, limit: int = 20) -> dict[str, Any]:
        """Get high fan-in architectural hotspots."""
        t = self._get_titan()
        return t.hotspots(limit=limit)

    def get_dead_code(self) -> dict[str, Any]:
        """Get unreferenced symbol and dead code candidates."""
        t = self._get_titan()
        return t.dead()

    # -- Isolated CLI Runner (Subprocess Fallback) ---------------------

    @staticmethod
    def run_cli_isolated(repo_path: str | Path, command: str, args: list[str] | None = None, timeout: float = 30.0) -> dict[str, Any]:
        """Execute TITAN CLI in an isolated subprocess with safe array arguments (shell=False)."""
        args = args or []
        repo_path = str(Path(repo_path).resolve())
        cmd = [sys.executable, "-m", "titan.cli", "--repo", repo_path, "--json", command] + args
        env = dict(os.environ)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parent.parent.parent)

        try:
            res = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
            if res.returncode in (0, 3, 5):  # 0=OK, 3=RECOVERED, 5=EMPTY
                if res.stdout.strip():
                    return json.loads(res.stdout)
                return {"command": command, "status": "ok", "result": {}}
            elif res.returncode == 2:
                raise AdapterError(f"TITAN index missing or invalid for repo: {repo_path}")
            else:
                stderr_msg = res.stderr.strip() or res.stdout.strip()
                raise AdapterError(f"TITAN CLI failed with exit code {res.returncode}: {stderr_msg}")
        except subprocess.TimeoutExpired:
            raise AdapterError(f"TITAN CLI execution timed out after {timeout} seconds")
        except json.JSONDecodeError as e:
            raise AdapterError(f"Failed to parse TITAN CLI JSON output: {e}")
