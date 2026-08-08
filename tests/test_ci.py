"""Integration tests for TITAN CI Runner & Markdown PR Formatter."""

import json
import os
import sys
from pathlib import Path

import pytest

from integrations.ci.titan_ci import format_markdown_pr_summary, main as ci_main
from titan.query.api import Titan


@pytest.fixture
def ci_repo(tmp_path):
    repo = tmp_path / "ci_repo"
    repo.mkdir()

    f = repo / "main.py"
    f.write_text("print('hello')\n")

    t = Titan(repo)
    t.index()
    t.close()
    return repo


def test_format_markdown_pr_summary():
    report = {
        "risk": "HIGH",
        "changed_files": ["src/cli.py"],
        "affected_files": ["src/main.py", "tests/test_cli.py"],
        "targets": [
            {
                "priority": "HIGH",
                "category": "MUST_CHECK",
                "path": "tests/test_cli.py",
                "reason": "Connected test target",
            }
        ],
        "warnings": ["Dynamic URL construction in app.py"],
        "evidence": ["changed_file(src/cli.py)"],
    }

    md = format_markdown_pr_summary(report)
    assert "TITAN Code Intelligence Analysis" in md
    assert "HIGH" in md
    assert "tests/test_cli.py" in md
    assert "Dynamic URL construction" in md


def test_ci_runner_execution(ci_repo, tmp_path, monkeypatch):
    out_json = tmp_path / "report.json"
    out_md = tmp_path / "summary.md"

    test_args = [
        "titan_ci.py",
        "--repo",
        str(ci_repo),
        "--out-json",
        str(out_json),
        "--out-md",
        str(out_md),
    ]

    monkeypatch.setattr(sys, "argv", test_args)
    rc = ci_main()
    assert rc == 0
    assert out_json.exists()
    assert out_md.exists()

    with open(out_json, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert "risk" in data
    assert "targets" in data


def test_ci_runner_fail_on_risk(ci_repo, tmp_path, monkeypatch):
    out_json = tmp_path / "report_fail.json"
    out_md = tmp_path / "summary_fail.md"

    test_args = [
        "titan_ci.py",
        "--repo",
        str(ci_repo),
        "--fail-on-risk",
        "LOW",  # Should trigger exit 1 because risk is LOW or higher
        "--out-json",
        str(out_json),
        "--out-md",
        str(out_md),
    ]

    monkeypatch.setattr(sys, "argv", test_args)
    rc = ci_main()
    assert rc == 1
