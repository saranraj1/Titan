"""End-to-end benchmark for Project Titan on TypeScript and TSX repositories.

Demonstrates:
- Indexing of .ts, .tsx, package.json, and tsconfig.json path aliases
- Coverage metrics (internal imports, calls, resolution rate, facts)
- Dependency graph calculation
- Cycle detection
- Dead code analysis
- Hotspots calculation
- Change impact analysis and provenance trees
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

# Insert src into sys.path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from titan.cli import main


def run_benchmark():
    bench_dir = Path(__file__).parent / ".benchmark_ts_repo"
    if bench_dir.exists():
        shutil.rmtree(bench_dir)
    bench_dir.mkdir(parents=True, exist_ok=True)

    # 1. package.json
    (bench_dir / "package.json").write_text(
        '{\n'
        '  "name": "titan-ts-benchmark",\n'
        '  "version": "1.0.0",\n'
        '  "main": "src/app.ts"\n'
        '}\n',
        encoding="utf-8",
    )

    # 2. tsconfig.json with path aliases
    (bench_dir / "tsconfig.json").write_text(
        '{\n'
        '  "compilerOptions": {\n'
        '    "target": "ES2022",\n'
        '    "module": "NodeNext",\n'
        '    "baseUrl": ".",\n'
        '    "paths": {\n'
        '      "@services/*": ["src/services/*"],\n'
        '      "@components/*": ["src/components/*"],\n'
        '      "@models/*": ["src/types/*"],\n'
        '      "@utils": ["src/utils/format.ts"]\n'
        '    }\n'
        '  }\n'
        '}\n',
        encoding="utf-8",
    )

    # Directories
    (bench_dir / "src" / "services").mkdir(parents=True, exist_ok=True)
    (bench_dir / "src" / "components").mkdir(parents=True, exist_ok=True)
    (bench_dir / "src" / "types").mkdir(parents=True, exist_ok=True)
    (bench_dir / "src" / "utils").mkdir(parents=True, exist_ok=True)

    # 3. src/types/user.ts
    (bench_dir / "src" / "types" / "user.ts").write_text(
        'export interface UserProfile {\n'
        '  id: string;\n'
        '  name: string;\n'
        '  email: string;\n'
        '}\n'
        '\n'
        'export type UserId = string | number;\n'
        '\n'
        'export enum UserRole {\n'
        '  Admin = "ADMIN",\n'
        '  Member = "MEMBER"\n'
        '}\n',
        encoding="utf-8",
    )

    # 4. src/utils/format.ts
    (bench_dir / "src" / "utils" / "format.ts").write_text(
        'export function formatName(name: string): string {\n'
        '  return name.trim().toUpperCase();\n'
        '}\n',
        encoding="utf-8",
    )

    # 5. src/services/user.ts
    (bench_dir / "src" / "services" / "user.ts").write_text(
        'import type { UserProfile, UserId } from "@models/user";\n'
        'import { formatName } from "@utils";\n'
        '\n'
        'export class UserService {\n'
        '  private baseUrl: string = "/api/users";\n'
        '\n'
        '  public getUser(id: UserId): UserProfile {\n'
        '    const formatted = formatName("user-" + id);\n'
        '    return { id: String(id), name: formatted, email: formatted + "@example.com" };\n'
        '  }\n'
        '}\n',
        encoding="utf-8",
    )

    # 6. src/components/UserCard.tsx
    (bench_dir / "src" / "components" / "UserCard.tsx").write_text(
        'import type { UserProfile } from "@models/user";\n'
        'import { UserService } from "@services/user";\n'
        '\n'
        'export function UserCard(props: { user: UserProfile }) {\n'
        '  const service = new UserService();\n'
        '  const data = service.getUser(props.user.id);\n'
        '  return <div className="card"><h3>{data.name}</h3></div>;\n'
        '}\n',
        encoding="utf-8",
    )

    # 7. src/app.ts
    (bench_dir / "src" / "app.ts").write_text(
        'import { UserCard } from "@components/UserCard";\n'
        'import { UserService } from "@services/user";\n'
        '\n'
        'export function bootstrap() {\n'
        '  const service = new UserService();\n'
        '  const u = service.getUser(1);\n'
        '  UserCard({ user: u });\n'
        '}\n',
        encoding="utf-8",
    )

    # 8. src/dead_code.ts
    (bench_dir / "src" / "dead_code.ts").write_text(
        'function abandonedHelper() {\n'
        '  return 42;\n'
        '}\n',
        encoding="utf-8",
    )

    # 9. src/dynamic.ts
    (bench_dir / "src" / "dynamic.ts").write_text(
        'const modName = "./services/user";\n'
        'const dyn = import(modName);\n'
        'eval("console.log(dyn)");\n',
        encoding="utf-8",
    )

    print("=== TITAN INDEX ===")
    main(["--repo", str(bench_dir), "index"])

    print("\n=== TITAN COVERAGE ===")
    main(["--repo", str(bench_dir), "coverage"])

    print("\n=== TITAN GRAPH ===")
    main(["--repo", str(bench_dir), "graph"])

    print("\n=== TITAN CYCLES ===")
    main(["--repo", str(bench_dir), "cycles"])

    print("\n=== TITAN DEAD ===")
    main(["--repo", str(bench_dir), "dead"])

    print("\n=== TITAN HOTSPOTS ===")
    main(["--repo", str(bench_dir), "hotspots"])

    print("\n=== TITAN IMPACT ===")
    main(["--repo", str(bench_dir), "impact", "src/utils/format.ts"])

    print("\n=== TITAN IMPACT --WHY ===")
    main(["--repo", str(bench_dir), "impact", "--why", "src/utils/format.ts"])


if __name__ == "__main__":
    run_benchmark()
