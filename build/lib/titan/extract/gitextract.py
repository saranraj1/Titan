"""Git history extractor. Spec ADR-008 (subprocess, not pygit2/dulwich).

Why subprocess: pygit2 is a C extension that must match the libgit2 ABI, and
dulwich reimplements the object store in Python and is slow on packfiles. We
need exactly one query -- a numstat log -- and `git` is already installed on
any machine that has a repository to analyse. The cost is process startup once
per index. The benefit is zero dependency and no packfile edge cases.

HISTORY HYGIENE, and this is the part that decides whether co-change is a
signal or noise:

  --no-merges          a merge commit touches everything both sides touched;
                       including them makes every file co-change with every
                       other file
  MAX_FILES_PER_COMMIT bulk reformats, dependency bumps and vendor drops are
                       commits with 200 changed files and zero semantic
                       coupling. They are the single largest source of false
                       coupling. Excluded here, not later, so they never enter
                       the ledger
  GENERATED patterns   lockfiles and generated code churn constantly and mean
                       nothing

The -z + %x00 format is not stylistic. Author names and commit subjects
contain newlines and tabs in real repositories; any line-oriented parse of
`git log` is a bug waiting for a Unicode-happy contributor. NUL is the only
byte git guarantees absent from a path.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from . import base
from .base import FactSink

SEP = "\x1e"  # ASCII record separator; not legal in a path or an author name
MAX_FILES_PER_COMMIT = 20
GENERATED_SUFFIXES = (
    "lock",
    ".lock",
    "_pb2.py",
    "_pb2_grpc.py",
    ".min.js",
    ".snap",
    ".po",
    ".mo",
)
GENERATED_NAMES = frozenset(
    {
        "poetry.lock",
        "package-lock.json",
        "yarn.lock",
        "Pipfile.lock",
        "pnpm-lock.yaml",
        "uv.lock",
    }
)


class GitUnavailable(Exception):
    pass


def is_repo(repo: Path) -> bool:
    return (Path(repo) / ".git").exists()


def find_git_root(start: Path | str) -> Path | None:
    cur = Path(start).resolve()
    while True:
        if (cur / ".git").exists():
            return cur
        parent = cur.parent
        if parent == cur:
            return None
        cur = parent


def resolve_repo(
    repo_arg: Path | str | None = None,
    start: Path | str | None = None,
) -> tuple[Path, Path | None, str]:
    if repo_arg is not None:
        explicit = Path(repo_arg).resolve()
        return explicit, None, "explicit"
    cwd = Path(start).resolve() if start is not None else Path.cwd().resolve()
    git_root = find_git_root(cwd)
    if git_root is not None:
        discovered_from = cwd if cwd != git_root else None
        return git_root, discovered_from, "git"
    return cwd, None, "cwd"


def head(repo: Path) -> str | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() or None if out.returncode == 0 else None


def _generated(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    if name in GENERATED_NAMES:
        return True
    return any(path.endswith(sfx) for sfx in GENERATED_SUFFIXES)


def _run_log(repo: Path, max_commits: int) -> str:
    cmd = [
        "git",
        "-C",
        str(repo),
        "log",
        "--no-merges",
        "--numstat",
        "-z",
        f"--max-count={max_commits}",
        f"--pretty=format:{SEP}%H%x00%an%x00%at",
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=600)
    if proc.returncode != 0:
        raise GitUnavailable(proc.stderr.decode("utf-8", errors="replace")[:300])
    return proc.stdout.decode("utf-8", errors="replace")


def parse_log(raw: str) -> list[tuple[str, str, int, list[tuple[str, int, int]]]]:
    """Parse the -z numstat stream. Pure function, so it is unit-testable
    against captured fixture output without needing a repository."""
    commits = []
    for chunk in raw.split(SEP):
        if not chunk.strip():
            continue
        fields = chunk.split("\x00")
        if len(fields) < 3:
            continue
        sha, author, rest = fields[0].strip(), fields[1], fields[2]
        try:
            ts = int(rest.strip().split("\n")[0])
        except (ValueError, IndexError):
            continue
        files: list[tuple[str, int, int]] = []
        # numstat rows arrive as NUL-separated fields after the header.
        # Row shape: "added\tdeleted\tpath" or, for a rename,
        # "added\tdeleted\t" then old path, then new path as separate fields.
        tail = fields[2].split("\n", 1)
        rows = [tail[1]] if len(tail) > 1 else []
        rows.extend(fields[3:])
        pending: tuple[int, int] | None = None
        for row in rows:
            for line in row.split("\n"):
                line = line.strip("\n")
                if not line:
                    continue
                if pending is not None:
                    # second half of a rename: this field is the new path
                    files.append((line, pending[0], pending[1]))
                    pending = None
                    continue
                parts = line.split("\t")
                if len(parts) < 3:
                    continue
                a = 0 if parts[0] == "-" else int(parts[0] or 0)
                d = 0 if parts[1] == "-" else int(parts[1] or 0)
                path = parts[2]
                if path == "":
                    pending = (a, d)  # rename, paths follow as NUL fields
                else:
                    files.append((path, a, d))
        commits.append((sha, author, ts, files))
    return commits


def extract(repo: Path, intern, max_commits: int = 5000) -> dict[str, list[tuple[int, ...]]]:
    sink = FactSink()
    raw = _run_log(Path(repo), max_commits)
    for sha, author, ts, files in parse_log(raw):
        files = [(p, a, d) for p, a, d in files if not _generated(p)]
        if not files or len(files) > MAX_FILES_PER_COMMIT:
            continue
        cid = intern.intern(sha)
        sink.add("commit", cid, intern.intern(author), ts)
        for path, added, deleted in files:
            sink.add("changed", cid, intern.intern(path), added, deleted)
    return sink.facts
