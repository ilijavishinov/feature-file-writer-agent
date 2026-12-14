"""Tamper detection for the governance pack: sha256 lock of every governed file."""
from __future__ import annotations

from common import root, sha256_file

PACK_VERSION = "1.0.0"
LOCK = ".github/governance.lock"
GOVERNED_DIRS = (".github",)
GOVERNED_FILES = (".mcp.json", ".vscode/mcp.json", "mcp/tickets/server.py")


def governed_files() -> list[str]:
    base = root()
    out = []
    for d in GOVERNED_DIRS:
        for p in (base / d).rglob("*"):
            rel = p.relative_to(base).as_posix()
            if p.is_file() and rel != LOCK and "__pycache__" not in rel and not rel.endswith(".pyc"):
                out.append(rel)
    out += [f for f in GOVERNED_FILES if (base / f).is_file()]
    return sorted(out)


def write_lock() -> int:
    files = governed_files()
    lines = [f"# governance-pack {PACK_VERSION}", "# sha256  path"]
    lines += [f"{sha256_file(root() / f)}  {f}" for f in files]
    (root() / LOCK).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(files)


def verify() -> dict:
    path = root() / LOCK
    if not path.exists():
        return {"integrity": "no-lock", "changed": [], "missing": [], "unexpected": []}
    expected = {}
    version = None
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.startswith("# governance-pack"):
            version = ln.split()[-1]
        elif ln and not ln.startswith("#"):
            digest, rel = ln.split("  ", 1)
            expected[rel] = digest
    actual = set(governed_files())
    changed = sorted(f for f in expected if f in actual and sha256_file(root() / f) != expected[f])
    missing = sorted(f for f in expected if f not in actual)
    unexpected = sorted(actual - set(expected))
    ok = not (changed or missing or unexpected)
    return {"integrity": "ok" if ok else "TAMPERED", "version": version,
            "changed": changed, "missing": missing, "unexpected": unexpected}
