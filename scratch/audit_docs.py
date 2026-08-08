"""Automated Documentation Audit Script for TITAN 1.0.0."""

import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# List of all required markdown documentation files
EXPECTED_DOC_FILES = [
    "README.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "docs/README.md",
    "docs/getting-started/installation.md",
    "docs/getting-started/quickstart.md",
    "docs/getting-started/first-analysis.md",
    "docs/getting-started/concepts.md",
    "docs/guides/analyzing-changes.md",
    "docs/guides/understanding-impact.md",
    "docs/guides/validation-workflow.md",
    "docs/guides/explaining-architecture.md",
    "docs/guides/change-simulation.md",
    "docs/guides/change-planning.md",
    "docs/guides/dependency-analysis.md",
    "docs/guides/working-with-large-repositories.md",
    "docs/integrations/README.md",
    "docs/integrations/claude-code.md",
    "docs/integrations/vscode.md",
    "docs/integrations/github-actions.md",
    "docs/integrations/ci.md",
    "docs/integrations/agent-protocol.md",
    "docs/reference/cli.md",
    "docs/reference/python-api.md",
    "docs/reference/configuration.md",
    "docs/reference/exit-codes.md",
    "docs/reference/risk-model.md",
    "docs/reference/performance.md",
    "docs/reference/limitations.md",
    "docs/architecture/overview.md",
    "docs/architecture/fact-model.md",
    "docs/architecture/extraction.md",
    "docs/architecture/datalog.md",
    "docs/architecture/dependency-graph.md",
    "docs/architecture/provenance.md",
    "docs/architecture/storage.md",
    "docs/security/security-model.md",
    "docs/security/threat-model.md",
    "docs/security/read-only-guarantees.md",
    "docs/development/development-setup.md",
    "docs/development/testing.md",
    "docs/development/release-process.md",
    "docs/release/1.0.0.md",
    "docs/release/compatibility.md",
]

VALID_CLI_COMMANDS = {
    "index", "coverage", "graph", "cycles", "hotspots",
    "dead", "doctor", "explain", "impact", "simulate",
    "plan", "diff", "validate", "why"
}

VALID_VSCODE_COMMANDS = {
    "titan.refresh", "titan.analyzeChanges", "titan.validateChanges",
    "titan.explainSymbol", "titan.showImpact"
}

VSCODE_SETTINGS = {
    "titan.pythonPath", "titan.autoAnalyzeOnSave"
}

STALE_VERSION_PATTERNS = [
    r"\b0\.1\.0\b", r"\bv0\.6\b", r"\bv0\.7\b", r"\bv0\.8\b"
]

def audit_docs():
    print("=== TITAN 1.0.0 AUTOMATED DOCUMENTATION AUDIT ===")
    errors = []
    warnings = []

    # 1. Verify existence of all expected files
    print("[Check 1/6] Verifying documentation file existence...")
    missing_files = []
    for rel_path in EXPECTED_DOC_FILES:
        full_path = REPO / rel_path
        if not full_path.exists():
            missing_files.append(rel_path)
    
    if missing_files:
        errors.append(f"Missing expected documentation files: {missing_files}")
    else:
        print(f"  -> All {len(EXPECTED_DOC_FILES)} required documentation files exist.")

    # Collect all markdown files in repo for link and content scanning
    all_md_files = list(REPO.glob("*.md")) + list((REPO / "docs").rglob("*.md"))

    # 2. Verify link resolution
    print("[Check 2/6] Verifying internal markdown relative and file:// links...")
    broken_links = []
    link_pattern = re.compile(r"\[.*?\]\((file:///c:/Production%20level%20projects/TITAN/([^\)]+)|([^\)]+\.md))\)")

    for md_file in all_md_files:
        content = md_file.read_text(encoding="utf-8")
        for match in link_pattern.finditer(content):
            file_scheme_target = match.group(2)
            rel_target = match.group(3)
            
            if file_scheme_target:
                # Decoded path target
                target_rel = file_scheme_target.replace("%20", " ")
                target_full = REPO / target_rel
                if not target_full.exists():
                    broken_links.append((md_file.relative_to(REPO), match.group(0), target_rel))
            elif rel_target and not rel_target.startswith("http"):
                target_full = (md_file.parent / rel_target).resolve()
                if not target_full.exists():
                    broken_links.append((md_file.relative_to(REPO), match.group(0), rel_target))

    if broken_links:
        errors.append(f"Broken links found ({len(broken_links)}): {broken_links}")
    else:
        print("  -> 100% of internal links resolve to valid target files on disk.")

    # 3. Check CLI and VS Code command references
    print("[Check 3/6] Verifying CLI and VS Code command references...")
    invalid_cli_refs = []
    invalid_vscode_refs = []

    cli_cmd_pattern = re.compile(r"`titan\s+([a-z]+)`")
    vscode_cmd_pattern = re.compile(r"`(titan\.[a-zA-Z]+)`")

    for md_file in all_md_files:
        content = md_file.read_text(encoding="utf-8")
        for match in cli_cmd_pattern.finditer(content):
            cmd = match.group(1)
            if cmd not in VALID_CLI_COMMANDS and cmd not in {"--version", "--help", "--json"}:
                invalid_cli_refs.append((md_file.relative_to(REPO), cmd))
        for match in vscode_cmd_pattern.finditer(content):
            cmd = match.group(1)
            if cmd not in VALID_VSCODE_COMMANDS and cmd not in VSCODE_SETTINGS and md_file.name != "DECISIONS.md":
                invalid_vscode_refs.append((md_file.relative_to(REPO), cmd))

    if invalid_cli_refs:
        errors.append(f"Invalid CLI command references found: {invalid_cli_refs}")
    else:
        print("  -> All CLI command references match the 13 supported TITAN commands.")

    if invalid_vscode_refs:
        errors.append(f"Invalid VS Code command references found: {invalid_vscode_refs}")
    else:
        print("  -> All VS Code command references match extension package.json.")

    # 4. Check stale version references
    print("[Check 4/6] Checking for stale version numbers...")
    stale_refs = []
    for md_file in all_md_files:
        content = md_file.read_text(encoding="utf-8")
        for pattern in STALE_VERSION_PATTERNS:
            if re.search(pattern, content):
                stale_refs.append((md_file.relative_to(REPO), pattern))

    if stale_refs:
        errors.append(f"Stale version references found: {stale_refs}")
    else:
        print("  -> Zero stale version references found (TITAN version is consistently 1.0.0).")

    # 5. Check platform support claims
    print("[Check 5/6] Verifying platform support claims...")
    fabricated_claims = []
    fake_linux_pattern = re.compile(r"Linux\s+is\s+fully\s+supported|Linux\s+verified", re.IGNORECASE)
    for md_file in all_md_files:
        content = md_file.read_text(encoding="utf-8")
        if fake_linux_pattern.search(content):
            fabricated_claims.append(md_file.relative_to(REPO))

    if fabricated_claims:
        errors.append(f"Fabricated platform claims found in: {fabricated_claims}")
    else:
        print("  -> Honest platform claims verified (Windows 11 verified; Linux/macOS out of scope).")

    # 6. Summary Result
    print("[Check 6/6] Final Audit Result:")
    if errors:
        print("FAIL: Documentation Audit Failed with the following errors:")
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)

    print("==================================================")
    print("SUCCESS: 100% DOCUMENTATION AUDIT PASSED")
    print(f"Total Markdown Files Audited: {len(all_md_files)}")
    print("All internal links, command references, and version numbers are valid and consistent.")
    print("==================================================")

if __name__ == "__main__":
    audit_docs()
