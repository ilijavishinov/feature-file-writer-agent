# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp>=1.2,<2"]
# ///
"""Mock ticketing system exposed over MCP (stdio).

Tickets are Markdown files in mcp/tickets/data/ and comments are appended to
mcp/tickets/data/comments/<id>.md. Run with:  uv run mcp/tickets/server.py
"""
from __future__ import annotations

import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from mcp.server.fastmcp import FastMCP

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "mcp" / "tickets" / "data"
COMMENTS = DATA / "comments"
sys.path.insert(0, str(ROOT / ".github" / "hooks"))

import audit  # noqa: E402  (shared with the hooks: one implementation of run state + audit)
from common import DOMAINS, load_ticket, now_iso, read_json  # noqa: E402

STATUSES = ("To Do", "In Progress", "In Review", "Done")
mcp = FastMCP("tickets")


def _ticket_or_error(ticket_id: str) -> dict:
    t = load_ticket(ticket_id.strip().upper())
    if not t:
        raise ValueError(f"Ticket {ticket_id!r} not found. Use list_tickets.")
    return t


def _append_comment(ticket_id: str, author: str, body: str) -> str:
    COMMENTS.mkdir(parents=True, exist_ok=True)
    path = COMMENTS / f"{ticket_id}.md"
    stamp = now_iso()
    with path.open("a", encoding="utf-8") as fh:
        fh.write(f"\n---\n**{author}** · {stamp}\n\n{body.strip()}\n")
    return stamp


@mcp.tool()
def list_tickets(status: str | None = None) -> list[dict]:
    """List tickets (id, title, status, labels). Optionally filter by status."""
    out = []
    for p in sorted(DATA.glob("TKT-*.md"), key=lambda p: int(p.stem.split("-")[1])):
        t = load_ticket(p.stem)
        if t and (not status or t["status"].lower() == status.lower()):
            out.append({k: t[k] for k in ("id", "title", "status", "labels")})
    return out


@mcp.tool()
def get_ticket(ticket_id: str) -> dict:
    """Get one ticket: title, status, labels, description and numbered acceptance criteria (AC-1, AC-2, ...)."""
    return _ticket_or_error(ticket_id)


@mcp.tool()
def get_comments(ticket_id: str) -> str:
    """Return all comments on a ticket (Markdown)."""
    _ticket_or_error(ticket_id)
    p = COMMENTS / f"{ticket_id.upper()}.md"
    return p.read_text(encoding="utf-8") if p.exists() else "(no comments)"


@mcp.tool()
def start_run(ticket_id: str, domains: list[str], rationale: str,
              out_of_scope_notes: list[str] | None = None) -> dict:
    """Declare the scope of a test-generation run BEFORE writing any file.

    domains: subset of ["ui", "api", "db"], decided from the acceptance criteria.
    rationale: one line per acceptance criterion explaining the domain choice.
    out_of_scope_notes: requests in the ticket that are not tests and will NOT be done.
    The scope is immutable: it cannot be changed for this run.
    Returns the run_id to put into every feature file header (# run: ...).
    """
    t = _ticket_or_error(ticket_id)
    doms = sorted({d.strip().lower() for d in domains})
    bad = [d for d in doms if d not in DOMAINS]
    if not doms or bad:
        raise ValueError(f"domains must be a non-empty subset of {list(DOMAINS)}; invalid: {bad}")
    active = read_json(audit.active_run_file())
    if active and active.get("status") == "open":
        raise ValueError(
            f"Run {active['run_id']} ({active['ticket']}) is still open. Finish it with "
            "post_audit, or start a new chat session (the old run is then marked abandoned).")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run = {
        "run_id": f"{t['id']}-{stamp}", "ticket": t["id"], "domains": doms,
        "rationale": rationale, "out_of_scope_notes": out_of_scope_notes or [],
        "acceptance_criteria": t["acceptance_criteria"],
        "created": now_iso(), "status": "open", "session": None, "baseline": None,
        "declared_by": "tickets-mcp/start_run",
    }
    audit.write_json(audit.run_dir(run["run_id"]) / "scope.json", run)
    audit.write_json(audit.active_run_file(), run)
    _set_status(t["id"], "In Progress")
    return {
        "run_id": run["run_id"], "ticket": t["id"], "domains": doms,
        "allowed_write_paths": [f"features/{d}/**/*.feature" for d in doms],
        "conventions_to_load": [f".github/instructions/{d}.instructions.md" for d in doms],
        "read_scope": "In-scope reads are listed in .github/read-scope.json (domains + always_allowed). "
                      "Any other read needs human approval; avoid it unless necessary.",
        "note": "Scope is locked. Put '# run: " + run["run_id"] + "' in every feature header.",
    }


@mcp.tool()
def add_comment(ticket_id: str, body: str) -> str:
    """Add a Markdown comment to a ticket (e.g. a clarification question)."""
    t = _ticket_or_error(ticket_id)
    return f"comment added to {t['id']} at {_append_comment(t['id'], 'copilot-agent', body)}"


@mcp.tool()
def post_audit(ticket_id: str, run_id: str) -> dict:
    """Close the run: render the hook-produced audit record and attach it to the ticket.

    The audit content is generated from hook observations; it is not taken from the caller.
    """
    t = _ticket_or_error(ticket_id)
    run = audit.load_run(run_id)
    if not run or run["ticket"] != t["id"]:
        raise ValueError(f"run {run_id!r} does not belong to {t['id']}")
    if run.get("status") == "open":
        run["status"] = "posted"
        run["posted"] = now_iso()
        audit.save_run(run)
    summary = audit.render(run_id)
    v = summary["verdict"]
    body = (f"### Test-generation audit: run `{run_id}`\n\n"
            f"**POLICY={v['policy']} · CONVENTIONS={v['conventions']} · COVERAGE={v['coverage']}**\n\n"
            f"- Declared domains: {', '.join(run['domains'])}\n"
            f"- Files: {', '.join('`'+f+'`' for f in summary['files']) or 'none'}\n"
            f"- Denied actions: {summary['denied']}\n"
            f"- Uncovered ACs: {', '.join(summary['uncovered']) or 'none'}\n"
            f"- Full record: `{summary['path']}`\n")
    _append_comment(t["id"], "governance-audit", body)
    _set_status(t["id"], "In Review")
    return {"verdict": f"POLICY={v['policy']} CONVENTIONS={v['conventions']} COVERAGE={v['coverage']}",
            "audit": summary["path"], "files": summary["files"]}


def _set_status(ticket_id: str, status: str) -> None:
    p = DATA / f"{ticket_id}.md"
    text = p.read_text(encoding="utf-8")
    p.write_text(re.sub(r"^status: .*$", f"status: {status}", text, count=1, flags=re.M),
                 encoding="utf-8")


@mcp.tool()
def transition(ticket_id: str, status: str) -> str:
    """Move a ticket to another status: To Do, In Progress, In Review, Done."""
    t = _ticket_or_error(ticket_id)
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}")
    _set_status(t["id"], status)
    return f"{t['id']} → {status}"


if __name__ == "__main__":
    mcp.run()
