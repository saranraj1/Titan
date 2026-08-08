"""Automated Packaging Integrity and Single-Source-of-Truth Drift Detection Tests."""

import hashlib
import unittest
import zipfile
from pathlib import Path

from titan import config
from titan.datalog import parser


class TestPackagingIntegrity(unittest.TestCase):
    """Packaging and Rules Single-Source-of-Truth Integrity."""

    def setUp(self):
        self.repo_root = Path(__file__).resolve().parent.parent
        self.root_rules = self.repo_root / "rules" / "core.dl"
        self.packaged_rules = self.repo_root / "src" / "titan" / "rules" / "core.dl"

    def test_canonical_rules_synchronization(self):
        """Verify that rules/core.dl and src/titan/rules/core.dl are byte-for-byte identical."""
        self.assertTrue(self.root_rules.exists(), "rules/core.dl must exist at repo root")
        self.assertTrue(self.packaged_rules.exists(), "src/titan/rules/core.dl must exist for packaging")

        root_bytes = self.root_rules.read_bytes()
        pkg_bytes = self.packaged_rules.read_bytes()

        root_sha = hashlib.sha256(root_bytes).hexdigest()
        pkg_sha = hashlib.sha256(pkg_bytes).hexdigest()

        self.assertEqual(
            root_sha,
            pkg_sha,
            f"Rules drift detected! rules/core.dl ({root_sha}) != src/titan/rules/core.dl ({pkg_sha})",
        )
        self.assertEqual(len(root_bytes), len(pkg_bytes), "Rules byte size mismatch")

    def test_rules_path_fallback_order(self):
        """Verify that rules_path prefers repo-local rules and falls back to packaged copy."""
        # 1. When pointing to repo root with rules/core.dl
        resolved = config.rules_path(self.repo_root)
        self.assertTrue(resolved.exists())
        self.assertEqual(resolved.resolve(), self.root_rules.resolve())

        # 2. When repo is None or has no rules/core.dl, should find packaged rules
        fallback = config.rules_path(None)
        self.assertTrue(fallback.exists())
        self.assertIn("core.dl", fallback.name)

    def test_packaged_rules_parse_cleanly(self):
        """Verify that the packaged rules file parses and compiles all strata."""
        import tempfile
        import shutil
        from titan.intern import Interner
        from titan.datalog.engine import load_program, Engine

        tmp = tempfile.mkdtemp(prefix="titan_rules_test_")
        try:
            intern = Interner(Path(tmp))
            rules_text = self.packaged_rules.read_text(encoding="utf-8")
            prog = load_program(rules_text, intern)
            eng = Engine(prog, intern)
            self.assertGreater(len(eng.strata), 5, "Engine must stratify core rules into multiple strata")
            intern.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_wheel_archive_contains_rules(self):
        """Verify that built wheel in dist/ contains titan/rules/core.dl."""
        dist_dir = self.repo_root / "dist"
        wheels = list(dist_dir.glob("titan-*.whl"))
        if not wheels:
            self.skipTest("No wheel found in dist/ to inspect")

        wheel_path = wheels[0]
        with zipfile.ZipFile(wheel_path, "r") as zf:
            names = zf.namelist()
            self.assertIn(
                "titan/rules/core.dl",
                names,
                f"titan/rules/core.dl missing from wheel archive: {names}",
            )


if __name__ == "__main__":
    unittest.main()
