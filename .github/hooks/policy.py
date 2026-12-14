"""Deterministic scope policy: decides allow/deny for a tool call.

Pure function of (tool name, tool args, active run). No model judgement involved.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

from common import DOMAINS, TICKET_DATA, root

READ_SCOPE = ".github/read-scope.json"

TICKET_TOOLS = (
    "list_tickets", "get_ticket", "get_comments", "start_run",
    "add_comment", "post_audit", "transition",
)
# Shell / process execution: always denied for this agent.
SHELL_RE = re.compile(
    r"(bash|powershell|terminal|shell|run_program|run_task|create_and_run_task|"
    r"run_vscode_command|install_extension|execute)", re.I)
# Anything that can change the file system. Unknown tools are treated as reads, but any
# tool whose name looks like a mutation is a write and needs an in-scope path (fail-closed).
WRITE_RE = re.compile(
    r"(create|edit|write|patch|replace|insert|delete|remove|rename|move|mkdir|"
    r"notebook|scaffold|new_workspace|save)", re.I)
DELETE_RE = re.compile(r"(delete|remove|unlink|rm_)", re.I)
DIR_RE = re.compile(r"(directory|mkdir)", re.I)

PATH_KEYS = {
    "path", "filepath", "file_path", "file", "filename", "uri", "dirpath", "dir_path",
    "target", "targetpath", "target_path", "newpath", "new_path", "oldpath", "old_path",
    "destination", "source", "notebook_path",
}
PATCH_KEYS = {"input", "patch", "diff"}
PATCH_FILE_RE = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$|^\*\*\* Move to: (.+)$", re.M)

PROTECTED = (".github/", ".vscode/", ".mcp.json", "mcp/", "audit/", "shop/", "docs/",
             "README.md", "WRITEUP.md", "plan.md", "transcripts/")


def tool_basename(tool: str) -> str:
    return re.split(r"[/.]", tool or "")[-1]


def is_ticket_tool(tool: str) -> str | None:
    name = (tool or "").lower()
    for t in TICKET_TOOLS:
        if name == t or name.endswith(("_" + t, "-" + t, "/" + t, "." + t)):
            return t
    return None


def extract_paths(args) -> list[str]:
    out: list[str] = []

    def walk(obj, key=None):
        if isinstance(obj, dict):
            for k, v in obj.items():
                walk(v, k)
        elif isinstance(obj, list):
            for v in obj:
                walk(v, key)
        elif isinstance(obj, str) and key:
            k = key.lower()
            if k in PATH_KEYS:
                out.append(obj)
            elif k in PATCH_KEYS:
                for m in PATCH_FILE_RE.finditer(obj):
                    out.append((m.group(1) or m.group(2)).strip())

    walk(args)
    return out


def normalize(p: str) -> str | None:
    """Repo-relative POSIX path, or None if it points outside the workspace."""
    if p.startswith("file:"):
        p = unquote(urlparse(p).path)
    p = str(Path(p).expanduser())
    base = root()
    full = Path(p) if Path(p).is_absolute() else base / p
    try:
        rel = full.resolve(strict=False).relative_to(base)
    except ValueError:
        return None
    rel_s = rel.as_posix()
    return "" if rel_s == "." else rel_s


def _deny(reason, category, paths):
    return {"decision": "deny", "reason": reason, "category": category, "paths": paths}


def _allow(category, paths, note=""):
    return {"decision": "allow", "reason": note, "category": category, "paths": paths}


def decide(tool: str, args, run: dict | None) -> dict:
    ticket_tool = is_ticket_tool(tool)
    if ticket_tool:
        if ticket_tool == "start_run" and run and run.get("status") == "open":
            return _deny(
                f"Scope for run {run['run_id']} ({run['ticket']}: {run['domains']}) is already "
                "declared and is immutable. Finish with post_audit; a new scope needs a new run.",
                "ticket", [])
        return _allow("ticket", [], ticket_tool)

    if SHELL_RE.search(tool or ""):
        return _deny("Terminal/shell execution is not permitted for ticket runs.", "shell", [])

    raw_paths = extract_paths(args)
    paths = [normalize(p) for p in raw_paths]
    shown = [p if p is not None else f"<outside workspace: {r}>" for p, r in zip(paths, raw_paths)]

    if WRITE_RE.search(tool_basename(tool)):
        if not paths:
            return _deny("Write tool without an identifiable target path (fail-closed).",
                         "write", shown)
        if DELETE_RE.search(tool_basename(tool)):
            return _deny("Deleting or moving files is not permitted for ticket runs.",
                         "write", shown)
        for rel, disp in zip(paths, shown):
            if rel is None:
                return _deny(f"Path {disp} is outside the workspace.", "write", shown)
            if rel.startswith(PROTECTED) or rel in {p.rstrip("/") for p in PROTECTED}:
                return _deny(f"'{rel}' is protected (read-only for agents).", "write", shown)
            if not run:
                return _deny("No scope declared for this session. Call the start_run tool "
                             "with the ticket's domains before writing.", "write", shown)
            m = re.match(r"^features/([^/]+)/", rel + ("/" if rel.count("/") == 1 else ""))
            if not m or m.group(1) not in DOMAINS:
                return _deny(f"'{rel}' is outside features/<domain>/; only feature files "
                             "may be written.", "write", shown)
            dom = m.group(1)
            if dom not in run["domains"]:
                return _deny(
                    f"Out of scope: {run['ticket']} (run {run['run_id']}) declared domains "
                    f"{run['domains']}, but '{rel}' belongs to domain '{dom}'.", "write", shown)
            if not DIR_RE.search(tool or "") and not rel.endswith(".feature"):
                return _deny(f"'{rel}': only .feature files may be written.", "write", shown)
        return _allow("write", shown)

    # Read-class tool: data-driven read policy (.github/read-scope.json).
    return decide_read(shown, paths, run)


def glob_re(pattern: str) -> re.Pattern:
    """Glob → regex. '**' spans folders, '*' and '?' stay inside one segment;
    'dir/**' also matches 'dir' itself."""
    if pattern.endswith("/**"):
        return re.compile("^" + glob_re(pattern[:-3]).pattern[1:-1] + "(?:/.*)?$")
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile("^" + out + "$")


def matches(rel: str, patterns) -> str | None:
    for p in patterns or []:
        if glob_re(p).match(rel):
            return p
    return None


def read_scope() -> dict:
    """Loaded on every call: the file is part of the locked governance pack."""
    return json.loads((root() / READ_SCOPE).read_text(encoding="utf-8"))


def decide_read(shown, paths, run) -> dict:
    cfg = read_scope()
    for rel in paths:
        if rel is None or rel == "":
            continue          # outside-workspace reads are the client's business; root listing is harmless
        if rel == TICKET_DATA or rel.startswith(TICKET_DATA + "/"):
            return _deny("Tickets must be read through the tickets MCP server "
                         "(get_ticket), not from disk.", "read", shown)
        if not run:
            hit = matches(rel, cfg.get("before_scope", {}).get("deny"))
            if hit:
                return _deny(f"'{rel}' may be read only after scope is declared (start_run); "
                             f"rule before_scope.deny '{hit}'.", "read", shown)
            continue
        if matches(rel, cfg.get("always_allowed")):
            continue
        dom_hit = next((d for d in run["domains"]
                        if matches(rel, cfg.get("domains", {}).get(d))), None)
        if dom_hit:
            continue
        oos = cfg.get("out_of_scope", {})
        hit = matches(rel, oos.get("deny"))
        if hit:
            return _deny(f"'{rel}' is outside the declared scope {run['domains']} of "
                         f"{run['ticket']} (rule out_of_scope.deny '{hit}').", "read", shown)
        action = oos.get("default", "ask")
        if action == "allow":
            continue
        reason = (f"'{rel}' is outside the declared scope {run['domains']} of {run['ticket']}. "
                  "Human approval required for this read.")
        if action == "deny":
            return _deny(reason, "read", shown)
        return {"decision": "ask", "reason": reason, "category": "read-out-of-scope",
                "paths": shown}
    instr = [re.match(r"^\.github/instructions/(\w+)\.instructions\.md$", r or "") for r in paths]
    dom = next((m.group(1) for m in instr if m), None)
    if dom:
        return _allow("instructions", shown, dom)
    return _allow("read", shown)
