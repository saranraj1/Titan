import sys
from pathlib import Path
import tempfile

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "src"))

from titan.query.api import Titan

tmp = Path(tempfile.mkdtemp())
(tmp / ".titan").mkdir(parents=True, exist_ok=True)
rules_src = HERE / "rules" / "core.dl"
(tmp / ".titan" / "core.dl").write_text(rules_src.read_text(encoding="utf-8"), encoding="utf-8")

(tmp / "frontend" / "src").mkdir(parents=True, exist_ok=True)
(tmp / "frontend" / "src" / "api.ts").write_text(
    'export async function getUsers() { return fetch("/api/users"); }',
    encoding="utf-8"
)

(tmp / "frontend" / "src" / "services").mkdir(parents=True, exist_ok=True)
(tmp / "frontend" / "src" / "services" / "users.ts").write_text(
    'import { getUsers } from "../api";\nexport async function loadUsers() { return getUsers(); }',
    encoding="utf-8"
)

t = Titan(tmp)
t.index()
print("GRAPH EDGES:", t.graph()["edges"])
print("BOUNDARIES:", t.boundaries())

eng = t.engine()
imports_sym = eng.rels.get("imports_symbol")
if imports_sym:
    for row in imports_sym.rows:
        print("IMPORTS_SYMBOL:", [t._name(v) if isinstance(v, int) else v for v in row])

modules = eng.rels.get("module")
if modules:
    for row in modules.rows:
        print("MODULE:", [t._name(v) if isinstance(v, int) else v for v in row])
