#!/usr/bin/env python3
"""Single entry point for all governance hooks.

    python3 .github/hooks/hook.py <event>      # called by Copilot, event JSON on stdin
    python3 .github/hooks/hook.py render <run> # (re)build audit/runs/<run>/AUDIT.md
    python3 .github/hooks/hook.py lock|verify  # governance-pack tamper lock

Accepts both Copilot payload styles: camelCase (sessionId, toolName, toolArgs) and the
Claude-compatible snake_case (session_id, tool_name, tool_input).
Writes exactly one JSON object to stdout. Diagnostics go to stderr.
"""
from __future__ import annotations

import json
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, __import__("os").path.dirname(__file__))

import audit  # noqa: E402
import lint  # noqa: E402
import lock  # noqa: E402
import policy  # noqa: E402
from common import write_json  # noqa: E402


def norm(data: dict) -> dict:
    args = data.get("toolArgs", data.get("tool_input"))
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = {"input": args}
    result = data.get("toolResult") or data.get("tool_result") or {}
    if isinstance(result, dict):
        result = result.get("textResultForLlm") or result.get("text_result_for_llm") or ""
    return {
        "session": str(data.get("sessionId") or data.get("session_id") or "unknown-session"),
        "tool": str(data.get("toolName") or data.get("tool_name") or ""),
        "args": args if args is not None else {},
        "result": str(result),
        "prompt": data.get("prompt") or data.get("initialPrompt") or data.get("initial_prompt"),
        "stop_hook_active": bool(data.get("stop_hook_active") or data.get("stopHookActive")),
        "reason": data.get("reason") or data.get("stopReason") or data.get("stop_reason"),
        "agent": data.get("agentName") or data.get("agent_name"),
    }


# --------------------------------------------------------------------------- handlers
def on_session_start(ev):
    integ = lock.verify()
    base = audit.session_baseline(ev["session"])
    if not base.exists():
        write_json(base, audit.snapshot())
    # A run left open by another (ended) session can never be closed by it: abandon it.
    stale = audit.read_json(audit.active_run_file())
    if stale and stale.get("status") == "open" and stale.get("session") not in (None, ev["session"]):
        stale["status"] = "abandoned"
        audit.save_run(stale)
        try:
            audit.render(stale["run_id"])
        except Exception as exc:  # pragma: no cover
            print(f"render stale failed: {exc}", file=sys.stderr)
    audit.log_event(ev["session"], "sessionStart", detail=integ)
    msg = (f"Governance pack {integ.get('version')} integrity: {integ['integrity']}. "
           "Policy hooks are active: scope is declared with start_run and is immutable; only "
           "features/<declared domain>/**/*.feature may be written; every action is audited.")
    if integ["integrity"] != "ok":
        msg += f" WARNING: governed files changed: {integ['changed'] + integ['missing'] + integ['unexpected']}"
    return {"additionalContext": msg}


def on_prompt(ev):
    audit.log_event(ev["session"], "userPromptSubmitted",
                    run=audit.run_for_session(ev["session"]),
                    detail={"prompt": (ev["prompt"] or "")[:2000]})
    return {}


def on_pre_tool(ev):
    run = audit.run_for_session(ev["session"])
    d = policy.decide(ev["tool"], ev["args"], run)
    audit.log_event(ev["session"], "preToolUse", run=run, tool=ev["tool"],
                    decision=d["decision"], category=d["category"], reason=d["reason"],
                    paths=d["paths"])
    if d["decision"] == "deny":
        return {"permissionDecision": "deny",
                "permissionDecisionReason": f"[governance] {d['reason']}"}
    if d["decision"] == "ask":
        # VS Code shows a confirmation; the human approves or rejects the read.
        # Unattended runtimes (cloud agent / autopilot) treat "ask" as deny.
        return {"permissionDecision": "ask",
                "permissionDecisionReason": f"[governance] {d['reason']}"}
    return {}  # no decision: normal approval flow applies


def on_post_tool(ev):
    session, tool = ev["session"], ev["tool"]
    ticket_tool = policy.is_ticket_tool(tool)
    run = audit.run_for_session(session)  # binds a freshly created run (after start_run)
    paths = [policy.normalize(p) for p in policy.extract_paths(ev["args"])]
    audit.log_event(session, "postToolUse", run=run, tool=tool,
                    paths=[p for p in paths if p is not None],
                    detail={"result": ev["result"][:400]} if ticket_tool else None)
    if ticket_tool == "start_run" and run:
        return {"additionalContext":
                f"[governance] Scope locked for {run['ticket']}: domains {run['domains']} "
                f"(run {run['run_id']}). Writes are limited to "
                + ", ".join(f"features/{d}/" for d in run["domains"]) + "."}
    if not policy.WRITE_RE.search(policy.tool_basename(tool)):
        return {}
    msgs = []
    for raw in policy.extract_paths(ev["args"]):
        rel = policy.normalize(raw)
        if not rel or not rel.endswith(".feature") or not (audit.root() / rel).exists():
            continue
        _, viol = lint.lint_file(rel, run, require_run_header=True)
        result = lint.format_result(rel, viol)
        audit.log_event(session, "lint", run=run, tool=tool, paths=[rel],
                        detail={"result": "PASS" if not viol else f"FAIL({len(viol)})",
                                "rules": sorted({v["rule"] for v in viol})})
        msgs.append(result)
    return {"additionalContext": "[governance] " + "\n".join(msgs)} if msgs else {}


def _close_check(ev, final: bool):
    session = ev["session"]
    run = audit.read_json(audit.active_run_file())
    if not run or run.get("session") != session:
        audit.log_event(session, "sessionEnd" if final else "agentStop")
        return {}
    if final and run.get("status") == "open":
        run["status"] = "closed-without-post"
        audit.save_run(run)
    audit.log_event(session, "sessionEnd" if final else "agentStop", run=run,
                    detail={"status": run.get("status")})
    summary = audit.render(run["run_id"])
    if final or ev["stop_hook_active"] or run.get("status") != "open":
        return {}
    if summary["files"]:
        return {"decision": "block",
                "reason": f"[governance] Run {run['run_id']} is still open. Fix any lint failures, "
                          f"then call post_audit(ticket_id='{run['ticket']}', run_id='{run['run_id']}') "
                          "before finishing."}
    return {}


HANDLERS = {
    "sessionStart": on_session_start, "SessionStart": on_session_start,
    "userPromptSubmitted": on_prompt, "UserPromptSubmit": on_prompt,
    "preToolUse": on_pre_tool, "PreToolUse": on_pre_tool,
    "postToolUse": on_post_tool, "PostToolUse": on_post_tool,
    "agentStop": lambda ev: _close_check(ev, final=False), "Stop": lambda ev: _close_check(ev, False),
    "sessionEnd": lambda ev: _close_check(ev, final=True), "SessionEnd": lambda ev: _close_check(ev, True),
    "subagentStart": lambda ev: (audit.log_event(ev["session"], "subagentStart",
                                                 detail={"agent": ev["agent"]}), {})[1],
    "subagentStop": lambda ev: (audit.log_event(ev["session"], "subagentStop",
                                                detail={"agent": ev["agent"]}), {})[1],
}


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 1
    cmd = argv[0]
    if cmd == "render":
        print(json.dumps(audit.render(argv[1]), indent=2))
        return 0
    if cmd == "lock":
        print(f"locked {lock.write_lock()} governed files")
        return 0
    if cmd == "verify":
        res = lock.verify()
        print(json.dumps(res, indent=2))
        return 0 if res["integrity"] == "ok" else 1
    handler = HANDLERS.get(cmd)
    raw = sys.stdin.read()
    try:
        data = json.loads(raw) if raw.strip() else {}
    except ValueError:
        data = {"toolArgs": raw}
    if handler is None:
        print("{}")
        return 0
    try:
        out = handler(norm(data))
    except Exception as exc:
        print(f"[governance] hook {cmd} failed: {exc!r}", file=sys.stderr)
        if cmd in ("preToolUse", "PreToolUse"):
            print(json.dumps({"permissionDecision": "deny",
                              "permissionDecisionReason": f"[governance] policy hook error (fail-closed): {exc}"}))
            return 2
        print("{}")
        return 0
    print(json.dumps(out or {}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
