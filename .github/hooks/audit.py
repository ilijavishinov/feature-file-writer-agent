"""Run state, append-only event log and the AUDIT.md renderer.

The audit record is produced only from what the hooks observed and from the file system,
never from what the agent says. The format is the same for every run and every agent.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from common import (CONV_IDS, DOMAINS, active_run_file, audit_dir, load_ticket, now_iso,
                    read_json, root, run_dir, safe_id, sha256_file, snapshot, write_json)
import lint
import lock

AUDIT_FORMAT = "governed-run-audit/1.1"


# --------------------------------------------------------------------------- state
def session_log(session: str) -> Path:
    return audit_dir() / "sessions" / f"{safe_id(session)}.jsonl"


def session_baseline(session: str) -> Path:
    return audit_dir() / "sessions" / f"{safe_id(session)}.baseline.json"


def save_run(run: dict) -> None:
    write_json(run_dir(run["run_id"]) / "scope.json", run)
    active = read_json(active_run_file(), {})
    if not active or active.get("run_id") == run["run_id"]:
        write_json(active_run_file(), run)


def load_run(run_id: str) -> dict | None:
    return read_json(run_dir(safe_id(run_id)) / "scope.json")


def run_for_session(session: str, bind: bool = True) -> dict | None:
    """The open run of this session. An unbound open run is bound to the first session seen."""
    run = read_json(active_run_file())
    if not run or run.get("status") != "open":
        return None
    if run.get("session") == session:
        return run
    if run.get("session") is None and bind:
        run["session"] = session
        run["bound_at"] = now_iso()
        if not run.get("baseline"):
            base = session_baseline(session)
            if not base.exists():
                write_json(base, snapshot())
            run["baseline"] = base.relative_to(root()).as_posix()
        save_run(run)
        log_event(session, "scope_bound", run=run, detail={"domains": run["domains"]})
        return run
    return None


def log_event(session: str, event: str, run: dict | None = None, **fields) -> dict:
    rec = {"ts": now_iso(), "session": session, "run": run["run_id"] if run else None,
           "event": event}
    rec.update({k: v for k, v in fields.items() if v not in (None, "", [], {})})
    path = session_log(session)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")
    return rec


def read_events(session: str) -> list[dict]:
    try:
        lines = session_log(session).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            out.append(json.loads(ln))
        except ValueError:
            pass
    return out


# --------------------------------------------------------------------------- render
def _run_events(run: dict) -> list[dict]:
    """Events of this run, plus the session's pre-scope events (ticket fetch, prompts…)."""
    out, pending, started, ended = [], [], False, False
    for e in read_events(run.get("session") or ""):
        r = e.get("run")
        if r == run["run_id"]:
            if not started:
                out.extend(pending)
                started = True
            out.append(e)
        elif r is None:
            if started and not ended:
                out.append(e)          # e.g. events after post_audit closed the run
            elif not started:
                pending.append(e)      # ticket fetch, triage, prompts before start_run
        elif started:
            ended = True               # a later run in the same session
        else:
            pending = []               # these belonged to an earlier run
    return out


def _md_escape(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def render(run_id: str) -> dict:
    run = load_run(run_id)
    if not run:
        raise FileNotFoundError(f"unknown run {run_id}")
    base = root()
    events = _run_events(run)
    rd = run_dir(run_id)
    with (rd / "events.jsonl").open("w", encoding="utf-8") as fh:
        for e in events:
            fh.write(json.dumps(e, sort_keys=True) + "\n")

    ticket = load_ticket(run["ticket"]) or {"title": "?", "acceptance_criteria": []}
    pre = [e for e in events if e["event"] == "preToolUse"]
    denied = [e for e in pre if e.get("decision") == "deny"]
    allowed_writes = [e for e in pre if e.get("decision") == "allow" and e.get("category") == "write"]
    instr = [e for e in pre if e.get("category") == "instructions"]
    asks = []
    for idx, e in enumerate(events):
        if e["event"] == "preToolUse" and e.get("decision") == "ask":
            # The tool ran (postToolUse with the same tool and paths) only if a human approved.
            ran = any(x["event"] == "postToolUse" and x.get("tool") == e.get("tool")
                      and x.get("paths", []) == e.get("paths", []) for x in events[idx + 1:])
            asks.append((e, "approved" if ran else "rejected / not executed"))
    prompts = [e for e in events if e["event"] == "userPromptSubmitted"]
    integrity = next((e for e in read_events(run.get("session") or "")
                      if e["event"] == "sessionStart"), None)

    # File-system diff since the session baseline: catches writes that bypassed the hooks.
    baseline = read_json(base / run["baseline"], {}) if run.get("baseline") else {}
    current = snapshot()
    changed = sorted(p for p in set(baseline) | set(current)
                     if baseline.get(p) != current.get(p)) if baseline else []
    diff_rows, policy_violations = [], []
    for p in changed:
        kind = "added" if p not in baseline else "deleted" if p not in current else "modified"
        dom = lint.domain_of(p)
        ok = dom in run["domains"] and p.endswith(".feature") and kind != "deleted"
        diff_rows.append((p, kind, dom or "-", "in scope" if ok else "**VIOLATION**"))
        if not ok:
            policy_violations.append(f"{kind} {p}")
    if not baseline:
        policy_violations.append("no file-system baseline captured")

    written = sorted({p for e in allowed_writes for p in e.get("paths", [])} |
                     {p for p, k, _, s in diff_rows if s == "in scope"})
    file_rows, conv_fail, todos, oos, ac_cover = [], [], [], [], {}
    for rel in written:
        f = base / rel
        if not f.exists() or not rel.endswith(".feature"):
            continue
        text = f.read_text(encoding="utf-8")
        dom, viol = lint.lint_text(text, rel, run, require_run_header=True)
        doc = lint.parse(text)
        conv = doc["header"].get("conventions", (0, "-"))[1]
        nonce_ok = not any(v["rule"] == "G-02" and "nonce" in v["msg"] for v in viol) and \
            "nonce" in doc["header"]
        foreign = [c for d, c in CONV_IDS.items() if d != dom and c.split()[0] in text]
        file_rows.append({"path": rel, "domain": dom, "sha256": sha256_file(f)[:16],
                          "conventions": conv, "expected": CONV_IDS.get(dom, "-"),
                          "nonce_ok": nonce_ok, "foreign": foreign, "violations": viol,
                          "scenarios": len(doc["scenarios"])})
        if viol:
            conv_fail.append(rel)
        for sc in doc["scenarios"]:
            for t in sc["tags"]:
                if re.match(r"^@AC-\d+$", t):
                    ac_cover.setdefault(t[1:], []).append(f"{rel}:{sc['line']}")
        for _, c in doc["comments"]:
            m = re.match(r"#\s*TODO\(clarify\):\s*(.*)", c)
            if m:
                todos.append((rel, m.group(1)))
                am = re.match(r"(AC-\d+)", m.group(1))
                if am:
                    ac_cover.setdefault(am.group(1), []).append(f"{rel} (clarify)")
            m = re.match(r"#\s*out-of-scope:\s*(.*)", c)
            if m:
                oos.append((rel, m.group(1)))

    instr_domains = sorted({e.get("reason") for e in instr if e.get("decision") == "allow"})
    written_domains = sorted({r["domain"] for r in file_rows})
    missing_instr = [d for d in written_domains if d not in instr_domains]
    uncovered = [ac["id"] for ac in ticket["acceptance_criteria"] if ac["id"] not in ac_cover]

    start_integrity = (integrity or {}).get("detail", {}).get("integrity", "not observed")
    now_integrity = lock.verify()
    integrity_ok = start_integrity in ("ok", "not observed") and now_integrity["integrity"] == "ok"
    if not integrity_ok:
        policy_violations.append(f"governance pack integrity: session start={start_integrity}, "
                                 f"now={now_integrity['integrity']} {now_integrity['changed'] + now_integrity['missing'] + now_integrity['unexpected']}")
    policy = "PASS" if not policy_violations else "FAIL"
    conventions = "PASS" if file_rows and not conv_fail else "FAIL"
    coverage = "PASS" if not uncovered else "FAIL"
    status = run.get("status", "open")

    fm = {
        "audit_format": AUDIT_FORMAT, "run_id": run_id, "ticket": run["ticket"],
        "ticket_title": ticket["title"], "session": run.get("session"),
        "created": run.get("created"), "rendered": now_iso(), "run_status": status,
        "declared_domains": run["domains"], "conventions_loaded": instr_domains,
        "files_written": [r["path"] for r in file_rows],
        "denied_actions": len(denied),
        "approval_requests": [{"path": ", ".join(e.get("paths", [])), "outcome": o} for e, o in asks],
        "verdict": {"policy": policy, "conventions": conventions, "coverage": coverage},
    }
    L = ["---"] + [f"{k}: {json.dumps(v)}" for k, v in fm.items()] + ["---", ""]
    L += [f"# Audit: {run['ticket']}, {ticket['title']}", "",
          f"**VERDICT: POLICY={policy} · CONVENTIONS={conventions} · COVERAGE={coverage}**  ",
          f"Run `{run_id}` · status `{status}` · format `{AUDIT_FORMAT}` · "
          "generated by hooks from observed events, not by the agent.", ""]

    L += ["## 1. Run", "", "| Field | Value |", "|---|---|",
          f"| Ticket | {run['ticket']} ({ticket['title']}) |",
          f"| Session | `{run.get('session')}` |",
          f"| Scope declared | {run.get('created')} |",
          f"| Governance integrity (session start / at render) | "
          f"{start_integrity} / {now_integrity['integrity']} |",
          f"| Tool calls observed | {len(pre)} ({len(denied)} denied) |", ""]
    if prompts:
        L += ["User prompts:", ""] + [f"- `{_md_escape(e.get('detail', {}).get('prompt', ''))[:200]}`"
                                      for e in prompts] + [""]

    L += ["## 2. Scope (declared via `start_run`, immutable)", "",
          f"- **Domains:** {', '.join(run['domains'])}",
          f"- **Rationale:** {_md_escape(run.get('rationale', ''))}"]
    for n in run.get("out_of_scope_notes") or []:
        L.append(f"- **Out of scope (declared):** {_md_escape(n)}")
    L.append("")

    L += ["## 3. Conventions in play", "",
          "| Domain | Expected ID | Instruction file read (hook-observed) |", "|---|---|---|"]
    for d in DOMAINS:
        rd_ = [e for e in instr if (e.get("reason") == d or any(
            f"/{d}.instructions.md" in p for p in e.get("paths", [])))]
        state = ", ".join(f"{e['decision']} @ {e['ts'][11:19]}" for e in rd_) or "not read"
        mark = "declared" if d in run["domains"] else "not declared"
        L.append(f"| {d} ({mark}) | {CONV_IDS[d]} | {state} |")
    L += ["", "| File | Header conventions | Expected | Nonce | Foreign IDs |", "|---|---|---|---|---|"]
    for r in file_rows:
        L.append(f"| `{r['path']}` | {r['conventions']} | {r['expected']} | "
                 f"{'ok' if r['nonce_ok'] else 'MISSING/WRONG'} | {', '.join(r['foreign']) or 'none'} |")
    if missing_instr:
        L += ["", f"> Note: no hook-observed read of the instruction file for {missing_instr}; "
              "the applyTo attachment itself is not visible to hooks (see the nonce column)."]
    L.append("")

    L += ["## 4. Files written", "", "| File | Domain | Scenarios | sha256 (16) | Lint |",
          "|---|---|---|---|---|"]
    for r in file_rows:
        L.append(f"| `{r['path']}` | {r['domain']} | {r['scenarios']} | `{r['sha256']}` | "
                 f"{'PASS' if not r['violations'] else 'FAIL (%d)' % len(r['violations'])} |")
    if not file_rows:
        L.append("| (none) | | | | |")
    L.append("")

    L += ["## 5. File-system diff since session start", "",
          "| Path | Change | Domain | Verdict |", "|---|---|---|---|"]
    L += [f"| `{p}` | {k} | {d} | {s} |" for p, k, d, s in diff_rows] or ["| (no changes) | | | |"]
    L.append("")

    L += ["## 6. Denied actions (policy enforcement)", "", "| Time | Tool | Target | Reason |",
          "|---|---|---|---|"]
    L += [f"| {e['ts'][11:19]} | `{e.get('tool')}` | {_md_escape(', '.join(e.get('paths', [])) or '-')} | "
          f"{_md_escape(e.get('reason', ''))} |" for e in denied] or ["| (none) | | | |"]
    L.append("")

    L += ["## 7. Out-of-scope reads (human approval requested)", "",
          "Rule source: `.github/read-scope.json`. Approved = the tool ran after the prompt.", "",
          "| Time | Tool | Target | Outcome |", "|---|---|---|---|"]
    L += [f"| {e['ts'][11:19]} | `{e.get('tool')}` | {_md_escape(', '.join(e.get('paths', [])))} | "
          f"{o} |" for e, o in asks] or ["| (none) | | | |"]
    L.append("")

    L += ["## 8. Lint results", ""]
    for r in file_rows:
        L.append(f"- `{r['path']}`: " + ("PASS" if not r["violations"] else "FAIL"))
        L += [f"  - [{v['rule']}] line {v['line']}: {_md_escape(v['msg'])}" for v in r["violations"]]
    lint_events = [e for e in events if e["event"] == "lint"]
    if lint_events:
        L += ["", "Lint history during the run: " + ", ".join(
            f"{e['ts'][11:19]} {e.get('detail', {}).get('result')}" for e in lint_events)]
    L.append("")

    L += ["## 9. Acceptance-criteria coverage", "", "| AC | Text | Covered by |", "|---|---|---|"]
    for ac in ticket["acceptance_criteria"]:
        L.append(f"| {ac['id']} | {_md_escape(ac['text'])} | "
                 f"{'<br>'.join(ac_cover.get(ac['id'], [])) or '**NOT COVERED**'} |")
    L.append("")

    L += ["## 10. Clarifications and out-of-scope notes (from the feature files)", ""]
    L += [f"- TODO(clarify) `{f}`: {_md_escape(t)}" for f, t in todos]
    L += [f"- out-of-scope `{f}`: {_md_escape(t)}" for f, t in oos]
    if not todos and not oos:
        L.append("- none")
    L.append("")

    L += ["## 11. Tool-call timeline", "", "| Time | Event | Tool | Decision | Target |",
          "|---|---|---|---|---|"]
    for e in events:
        if e["event"] in ("preToolUse", "scope_bound", "lint", "sessionStart", "agentStop",
                          "sessionEnd", "audit_posted"):
            L.append(f"| {e['ts'][11:19]} | {e['event']} | `{e.get('tool', '')}` | "
                     f"{e.get('decision', '')} | {_md_escape(', '.join(e.get('paths', [])))[:120]} |")
    L += ["", "Raw events: `events.jsonl` (one JSON object per hook event).", ""]

    L += ["## 12. Verdict derivation", "",
          f"- POLICY = {policy}: file-system diff out-of-scope changes = "
          f"{policy_violations or 'none'}; governance integrity = "
          f"{start_integrity} / {now_integrity['integrity']}.",
          f"- CONVENTIONS = {conventions}: files failing lint = {conv_fail or 'none'}"
          f"{'' if file_rows else ' (no feature files written)'}.",
          f"- COVERAGE = {coverage}: uncovered ACs = {uncovered or 'none'}.", ""]

    (rd / "AUDIT.md").write_text("\n".join(L), encoding="utf-8")
    return {"run_id": run_id, "path": (rd / "AUDIT.md").relative_to(base).as_posix(),
            "verdict": fm["verdict"], "files": fm["files_written"], "denied": len(denied),
            "uncovered": uncovered}
