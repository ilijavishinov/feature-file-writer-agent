"""Shared helpers for the governance hooks (stdlib only)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

DOMAINS = ("ui", "api", "db")
CONV_IDS = {"ui": "CONV-UI v1.0", "api": "CONV-API v1.0", "db": "CONV-DB v1.0"}
TICKET_DATA = "mcp/tickets/data"

# Paths that are not part of the "did the agent change the repo" diff:
# the audit trail itself (written by hooks/MCP) and the ticket store (written by MCP).
DIFF_EXCLUDE = ("audit/", f"{TICKET_DATA}/", ".git/", ".venv/", "node_modules/")


def root() -> Path:
    env = os.environ.get("GOV_ROOT")
    return Path(env).resolve() if env else Path(__file__).resolve().parents[2]


def audit_dir() -> Path:
    return root() / "audit"


def active_run_file() -> Path:
    return audit_dir() / "active-run.json"


def run_dir(run_id: str) -> Path:
    return audit_dir() / "runs" / run_id


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def safe_id(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", value or "unknown")[:120]


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot() -> dict[str, str]:
    """sha256 of every file in the repo except the excluded trees."""
    base = root()
    out: dict[str, str] = {}
    for dirpath, dirnames, filenames in os.walk(base):
        rel_dir = Path(dirpath).relative_to(base).as_posix()
        rel_dir = "" if rel_dir == "." else rel_dir + "/"
        dirnames[:] = [
            d for d in dirnames
            if d != "__pycache__" and not (rel_dir + d + "/").startswith(DIFF_EXCLUDE)
        ]
        for name in filenames:
            rel = rel_dir + name
            if rel.startswith(DIFF_EXCLUDE) or name.endswith(".pyc"):
                continue
            try:
                out[rel] = sha256_file(Path(dirpath) / name)
            except OSError:
                pass
    return out


def load_ticket(ticket_id: str) -> dict | None:
    """Parse a ticket from the mock ticket store (hooks are trusted to read it directly)."""
    path = root() / TICKET_DATA / f"{safe_id(ticket_id)}.md"
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    meta: dict[str, str] = {}
    body = text
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        body = m.group(2)
    sections: dict[str, str] = {}
    for sm in re.finditer(r"^## (.+?)\n(.*?)(?=^## |\Z)", body, re.S | re.M):
        sections[sm.group(1).strip().lower()] = sm.group(2).strip()
    acs = []
    for line in sections.get("acceptance criteria", "").splitlines():
        am = re.match(r"^\s*(\d+)\.\s+(.*)$", line)
        if am:
            acs.append({"id": f"AC-{am.group(1)}", "text": am.group(2).strip()})
    return {
        "id": meta.get("id", ticket_id),
        "title": meta.get("title", ""),
        "status": meta.get("status", ""),
        "labels": [x.strip() for x in meta.get("labels", "").strip("[]").split(",") if x.strip()],
        "description": sections.get("description", ""),
        "acceptance_criteria": acs,
    }
