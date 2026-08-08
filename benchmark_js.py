"""Benchmark and demonstration runner for JavaScript analysis in Titan."""

import shutil
import sys
import tempfile
from pathlib import Path

# Add src to python path for local imports
repo_root = Path(__file__).parent.resolve()
sys.path.insert(0, str(repo_root / "src"))

from titan.cli import main


def run_benchmark():
    tmp = Path(tempfile.mkdtemp(prefix="titan-js-bench-"))
    try:
        (tmp / ".git").mkdir()
        (tmp / "src" / "utils").mkdir(parents=True)
        (tmp / "package.json").write_text('{"name": "test-js"}\n', encoding="utf-8")
        (tmp / "src" / "utils" / "math.js").write_text(
            "export function add(a, b) { return a + b; }\n"
            "export function sub(a, b) { return a - b; }\n",
            encoding="utf-8",
        )
        (tmp / "src" / "client.js").write_text(
            "import { add } from './utils/math.js';\n"
            "export class Client {\n"
            "  compute(x) {\n"
            "    return add(x, 10);\n"
            "  }\n"
            "}\n",
            encoding="utf-8",
        )
        (tmp / "src" / "app.js").write_text(
            "import { Client } from './client.js';\n"
            "function main() {\n"
            "  const c = new Client();\n"
            "  c.compute(5);\n"
            "}\n"
            "main();\n",
            encoding="utf-8",
        )
        (tmp / "src" / "unused.js").write_text(
            "export function orphan() { return 123; }\n",
            encoding="utf-8",
        )
        (tmp / "src" / "dynamic.js").write_text(
            "const f = 'run';\n"
            "obj[f]();\n"
            "eval('1+1');\n",
            encoding="utf-8",
        )

        print("=== TITAN INDEX ===")
        sys.argv = ["titan", "--repo", str(tmp), "index"]
        main()

        print("\n=== TITAN COVERAGE ===")
        sys.argv = ["titan", "--repo", str(tmp), "coverage"]
        main()

        print("\n=== TITAN GRAPH ===")
        sys.argv = ["titan", "--repo", str(tmp), "graph"]
        main()

        print("\n=== TITAN CYCLES ===")
        sys.argv = ["titan", "--repo", str(tmp), "cycles"]
        main()

        print("\n=== TITAN DEAD ===")
        sys.argv = ["titan", "--repo", str(tmp), "dead"]
        main()

        print("\n=== TITAN HOTSPOTS ===")
        sys.argv = ["titan", "--repo", str(tmp), "hotspots"]
        main()

        print("\n=== TITAN IMPACT ===")
        sys.argv = ["titan", "--repo", str(tmp), "impact", "src/utils/math.js", "--why"]
        main()

    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    run_benchmark()
