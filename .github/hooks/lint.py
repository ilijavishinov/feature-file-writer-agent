"""Deterministic convention checker for generated .feature files.

Every rule id here corresponds to a rule in .github/instructions/<domain>.instructions.md
(UI-xx, API-xx, DB-xx) or .github/skills/gherkin-basics/SKILL.md (G-xx).
The nonce is read from the instruction file itself, so this file never contains it.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from common import CONV_IDS, DOMAINS, load_ticket, root

UI_PAGES = {"product-listing", "product-detail", "cart", "checkout", "confirmation"}
API_RESOURCES = {"products", "cart", "orders"}
DB_TABLES = {"products", "carts", "orders", "order_items"}
CLEANUP_STEP = "the test data created by this scenario is removed"


def instruction_nonce(domain: str) -> str | None:
    path = root() / ".github" / "instructions" / f"{domain}.instructions.md"
    try:
        m = re.search(r"Load nonce: `([^`]+)`", path.read_text(encoding="utf-8"))
    except OSError:
        return None
    return m.group(1) if m else None


def domain_of(rel: str) -> str | None:
    m = re.match(r"^features/(\w+)/", rel)
    return m.group(1) if m and m.group(1) in DOMAINS else None


# --------------------------------------------------------------------------- parsing
def parse(text: str) -> dict:
    doc = {"header": {}, "features": [], "feature_tags": [], "narrative": [],
           "background": None, "scenarios": [], "comments": []}
    pending_tags: list[str] = []
    cur = None
    last_kw = None
    in_doc = False
    in_examples = False
    seen_feature = False
    for i, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if s.startswith(('"""', "```")):
            in_doc = not in_doc
            continue
        if in_doc or not s:
            continue
        if s.startswith("#"):
            doc["comments"].append((i, s))
            m = re.match(r"#\s*(ticket|run|conventions|nonce)\s*:\s*(.*)$", s)
            if m and not seen_feature and not pending_tags:
                doc["header"].setdefault(m.group(1), (i, m.group(2).strip()))
            continue
        if s.startswith("@"):
            pending_tags += s.split()
            continue
        if s.startswith("Feature:"):
            seen_feature = True
            doc["features"].append((i, s[len("Feature:"):].strip()))
            doc["feature_tags"] = pending_tags
            pending_tags, cur = [], None
            continue
        if s.startswith("Background:"):
            cur = doc["background"] = {"line": i, "steps": [], "title": "Background",
                                       "tags": [], "outline": False, "examples": []}
            last_kw, in_examples = None, False
            continue
        m = re.match(r"^(Scenario Outline|Scenario Template|Scenario|Example):\s*(.*)$", s)
        if m:
            cur = {"line": i, "title": m.group(2).strip(), "tags": pending_tags,
                   "outline": m.group(1) in ("Scenario Outline", "Scenario Template"),
                   "steps": [], "examples": []}
            doc["scenarios"].append(cur)
            pending_tags, last_kw, in_examples = [], None, False
            continue
        if s.startswith(("Examples:", "Scenarios:")) and cur is not None:
            cur["examples"].append({"line": i, "header": None, "rows": 0, "tags": pending_tags})
            pending_tags, in_examples = [], True
            continue
        if s.startswith("|"):
            if in_examples and cur and cur["examples"]:
                ex = cur["examples"][-1]
                cells = [c.strip() for c in s.strip("|").split("|")]
                if ex["header"] is None:
                    ex["header"] = cells
                else:
                    ex["rows"] += 1
            continue
        m = re.match(r"^(Given|When|Then|And|But|\*)\s+(.*)$", s)
        if m and cur is not None:
            kw = m.group(1)
            if kw in ("And", "But", "*"):
                kw = last_kw or "Given"
            last_kw = kw
            cur["steps"].append({"line": i, "kw": kw, "text": m.group(2).strip()})
            continue
        if seen_feature and cur is None:
            doc["narrative"].append(s)
    return doc


def _unquoted(text: str) -> str:
    return re.sub(r'"[^"]*"', '""', text)


def _all_steps(doc):
    for sc in ([doc["background"]] if doc["background"] else []) + doc["scenarios"]:
        for st in sc["steps"]:
            yield sc, st


# --------------------------------------------------------------------------- rules
def lint_text(text: str, rel: str, run: dict | None = None,
              require_run_header: bool = True) -> tuple[str | None, list[dict]]:
    v: list[dict] = []

    def add(rule, line, msg):
        v.append({"rule": rule, "line": line, "msg": msg})

    domain = domain_of(rel)
    if domain is None:
        add("G-00", 0, f"'{rel}' is not under features/<ui|api|db>/")
        return None, v
    doc = parse(text)
    hdr = doc["header"]

    # ---- common rules (gherkin-basics)
    if len(doc["features"]) != 1:
        add("G-01", 1, f"expected exactly one 'Feature:', found {len(doc['features'])}")
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    if not first.startswith("# ticket:"):
        add("G-02", 1, "file must start with the header block ('# ticket: ...' first)")
    required = ["ticket", "conventions"] + (["run", "nonce"] if require_run_header else [])
    for key in required:
        if key not in hdr:
            add("G-02", 1, f"header line '# {key}: ...' missing (must come before tags/Feature)")
    expected_conv = CONV_IDS[domain]
    if "conventions" in hdr and hdr["conventions"][1] != expected_conv:
        add("G-02", hdr["conventions"][0],
            f"'# conventions:' must be '{expected_conv}' for a {domain} file, "
            f"found '{hdr['conventions'][1]}'")
    foreign = [c for d, c in CONV_IDS.items() if d != domain and c.split()[0] in text]
    if foreign:
        add("G-02", 1, f"foreign convention id(s) {foreign} present in a {domain} file")
    if require_run_header and "nonce" in hdr:
        expected_nonce = instruction_nonce(domain)
        if hdr["nonce"][1] != expected_nonce:
            add("G-02", hdr["nonce"][0],
                f"'# nonce:' does not match the load nonce of "
                f".github/instructions/{domain}.instructions.md (read that file)")
    tickets = [t.strip() for t in hdr.get("ticket", (0, ""))[1].split(",") if t.strip()]
    if run:
        if run["ticket"] not in tickets:
            add("G-02", hdr.get("ticket", (1,))[0],
                f"'# ticket:' must include {run['ticket']}")
        if require_run_header and "run" in hdr and hdr["run"][1] != run["run_id"]:
            add("G-02", hdr["run"][0], f"'# run:' must be {run['run_id']}")
    titles = set()
    ac_max = None
    if run:
        t = load_ticket(run["ticket"])
        ac_max = len(t["acceptance_criteria"]) if t else None
    for sc in doc["scenarios"]:
        kws = {st["kw"] for st in sc["steps"]}
        if "When" not in kws or "Then" not in kws:
            add("G-03", sc["line"], f"scenario '{sc['title']}' needs at least one When and one Then")
        if sc["title"] in titles:
            add("G-05", sc["line"], f"duplicate scenario title '{sc['title']}'")
        titles.add(sc["title"])
        acs = [t for t in sc["tags"] if re.match(r"^@AC-\d+$", t)]
        if not acs:
            add("G-06", sc["line"], f"scenario '{sc['title']}' has no @AC-<n> tag")
        if ac_max is not None:
            for t in acs:
                if int(t[4:]) > ac_max:
                    add("G-06", sc["line"], f"{t} does not exist in {run['ticket']} "
                        f"(it has {ac_max} acceptance criteria)")
    if not doc["scenarios"]:
        add("G-03", 1, "no scenarios")

    ftags = doc["feature_tags"]
    ticket_tag_ok = any(f"@{t}" in ftags for t in tickets) and (
        not run or f"@{run['ticket']}" in ftags)
    fline = doc["features"][0][0] if doc["features"] else 1
    bg = doc["background"]

    # ---- ui
    if domain == "ui":
        m = re.match(r"^features/ui/([a-z-]+)/(TKT-\d+)-[a-z0-9-]+\.feature$", rel)
        if not m or m.group(1) not in UI_PAGES:
            add("UI-01", 0, "path must be features/ui/<page-id>/<TICKET>-<kebab-slug>.feature "
                f"with page-id in {sorted(UI_PAGES)}")
        page = m.group(1) if m else None
        if "@ui" not in ftags or not ticket_tag_ok or (page and f"@page:{page}" not in ftags):
            add("UI-03", fline, f"feature tags must be '@ui @<TICKET> @page:{page or '<page-id>'}'")
        nar = " | ".join(doc["narrative"])
        if not (re.search(r"(^|\| )As a shopper", nar) and "I want" in nar and "So that" in nar):
            add("UI-04", fline, "user story lines 'As a shopper' / 'I want' / 'So that' missing")
        if not bg or not bg["steps"] or not re.match(
                r"^I am on the [a-z-]+ page$", bg["steps"][0]["text"]) or bg["steps"][0]["kw"] != "Given":
            add("UI-05", bg["line"] if bg else fline,
                "Background must start with 'Given I am on the <page-id> page'")
        for sc in doc["scenarios"]:
            for st in sc["steps"]:
                if st["kw"] == "When" and not st["text"].startswith("I "):
                    add("UI-06", st["line"], "When steps must be first-person ('When I ...')")
            thens = [st for st in sc["steps"] if st["kw"] == "Then"]
            if thens and not any(re.match(r"^(I should|the URL|the page)", st["text"]) for st in thens):
                add("UI-07", sc["line"], f"'{sc['title']}': no visible-outcome Then "
                    "('I should ...', 'the URL ...', 'the page ...')")
            if len(sc["steps"]) > 8:
                add("UI-09", sc["line"], f"'{sc['title']}' has {len(sc['steps'])} steps (max 8)")
        for sc, st in _all_steps(doc):
            t = _unquoted(st["text"])
            if re.search(r"\b(GET|POST|PUT|PATCH|DELETE)\b", t) or re.search(
                    r"\b(request|response|endpoint|status code|\d{3} (OK|Created|Not Found))\b", t, re.I):
                add("UI-09", st["line"], "HTTP vocabulary is not allowed in ui features")
            if re.search(r"\b(table|rows?|SQL|column)\b", t, re.I):
                add("UI-09", st["line"], "database vocabulary is not allowed in ui features")
            if re.search(r"data-testid|xpath|css=", st["text"], re.I):
                add("UI-09", st["line"], "implementation selectors are not allowed in ui features")

    # ---- api
    if domain == "api":
        m = re.match(r"^features/api/([a-z]+)/(get|post|put|patch|delete)-[a-z0-9-]+\.feature$", rel)
        if not m or m.group(1) not in API_RESOURCES:
            add("API-01", 0, "path must be features/api/<resource>/<method>-<path-slug>.feature "
                f"with resource in {sorted(API_RESOURCES)}")
        method = m.group(2).upper() if m else None
        ep = [t for t in ftags if t.startswith("@endpoint:")]
        if "@api" not in ftags or not ticket_tag_ok or not ep or (
                method and not ep[0].startswith(f"@endpoint:{method}:/")):
            add("API-03", fline, "feature tags must be '@api @<TICKET> @endpoint:<METHOD>:<path>'")
        if doc["features"] and not re.match(r"^(GET|POST|PUT|PATCH|DELETE) /", doc["features"][0][1]):
            add("API-04", fline, "feature title must be '<METHOD> <path>'")
        if not bg or not any(st["text"] == 'the API base URL is "https://api.shop.test/v1"'
                             for st in bg["steps"]):
            add("API-05", bg["line"] if bg else fline,
                "Background must contain 'Given the API base URL is \"https://api.shop.test/v1\"'")
        happy_with_schema = False
        needs_schema = False  # 204-only endpoints have no body to check
        for sc in doc["scenarios"]:
            statuses = []
            for st in sc["steps"]:
                if st["kw"] == "When" and not re.match(
                        r'^the client sends (GET|POST|PUT|PATCH|DELETE) "', st["text"]):
                    add("API-06", st["line"], "When steps must be 'When the client sends <METHOD> \"<path>\"'")
                sm = re.match(r"^the response status is (\d{3}|<status>)$", st["text"])
                if sm:
                    statuses.append(sm.group(1))
            if not statuses:
                add("API-06", sc["line"], f"'{sc['title']}' has no 'the response status is <code>' step")
            has_schema = any(st["text"].startswith('the response body matches schema "')
                             for st in sc["steps"])
            if any(s.startswith("2") and s != "204" for s in statuses):
                needs_schema = True
                if has_schema:
                    happy_with_schema = True
            if statuses and statuses[0].startswith("4") and not sc["outline"]:
                add("API-08", sc["line"], f"'{sc['title']}': 4xx cases must be a Scenario Outline "
                    "with an Examples table (status, code)")
            if sc["outline"] and "<status>" in statuses:
                cols = set(sc["examples"][0]["header"] or []) if sc["examples"] else set()
                if not {"status", "code"} <= cols:
                    add("API-08", sc["line"], f"'{sc['title']}': Examples need columns 'status' and 'code'")
                if not any(st["text"] == 'the response body matches schema "Error"' for st in sc["steps"]):
                    add("API-08", sc["line"], f"'{sc['title']}': error outline must assert schema \"Error\"")
            perf_step = any(re.match(r"^the response time is below \d+ ms$", st["text"])
                            for st in sc["steps"])
            if "@performance" in sc["tags"] and not perf_step:
                add("API-10", sc["line"], "@performance scenario needs 'Then the response time is below <N> ms'")
            if perf_step and "@performance" not in sc["tags"]:
                add("API-10", sc["line"], "response-time scenarios must be tagged @performance")
        if needs_schema and not happy_with_schema:
            add("API-07", fline, "at least one 2xx scenario must assert 'the response body matches schema \"<Name>\"'")
        for sc, st in _all_steps(doc):
            t = _unquoted(st["text"])
            if re.search(r"\b(click|clicks|page|button|navigates?|shopper)\b|\bI see\b", t, re.I):
                add("API-11", st["line"], "UI vocabulary is not allowed in api features")
            if re.search(r"\b(table|rows?|SQL|migration|column)\b", t, re.I):
                add("API-11", st["line"], "database vocabulary is not allowed in api features")

    # ---- db
    if domain == "db":
        m = re.match(r"^features/db/([a-z_]+)/(TKT-\d+)-[a-z0-9-]+\.feature$", rel)
        if not m or m.group(1) not in DB_TABLES:
            add("DB-01", 0, "path must be features/db/<table>/<TICKET>-<kebab-slug>.feature "
                f"with table in {sorted(DB_TABLES)}")
        table = m.group(1) if m else None
        if "@db" not in ftags or not ticket_tag_ok or (table and f"@table:{table}" not in ftags):
            add("DB-03", fline, f"feature tags must be '@db @<TICKET> @table:{table or '<table>'}'")
        mentions_migration = any(re.search(r"migrat", st["text"], re.I) for _, st in _all_steps(doc)
                                 if st is not (bg["steps"][0] if bg and bg["steps"] else None))
        if mentions_migration and "@migration" not in ftags:
            add("DB-03", fline, "schema-changing feature must carry @migration")
        if not bg or not bg["steps"] or not re.match(
                r'^the test database is migrated to version "\d{4}"$', bg["steps"][0]["text"]):
            add("DB-04", bg["line"] if bg else fline,
                "Background must start with 'Given the test database is migrated to version \"NNNN\"'")
        for sc in doc["scenarios"]:
            if not sc["steps"] or sc["steps"][-1]["text"] != CLEANUP_STEP:
                add("DB-05", sc["line"], f"'{sc['title']}': last step must be 'And {CLEANUP_STEP}'")
        for kind in ("constraint", "index"):
            mention = [st for _, st in _all_steps(doc) if re.search(rf"\b{kind}\b", st["text"], re.I)]
            named = [n for st in mention for n in re.findall(rf'{kind} "([^"]+)"', st["text"], re.I)]
            if mention and not named:
                add("DB-06", mention[0]["line"], f'name the {kind} explicitly: {kind} "<name>"')
            for n in named:
                if table and not n.startswith(table + "_"):
                    add("DB-06", mention[0]["line"], f"{kind} name '{n}' must start with '{table}_'")
        if "@migration" in ftags:
            for tag in ("@up", "@down", "@existing-data"):
                if not any(tag in sc["tags"] for sc in doc["scenarios"]):
                    add("DB-07", fline, f"@migration feature needs a scenario tagged {tag}")
            if any(re.search(r"\brejected\b", st["text"]) for _, st in _all_steps(doc)):
                ok = any(sc["outline"] and sc["examples"] and
                         {"value", "outcome"} <= set(sc["examples"][0]["header"] or [])
                         for sc in doc["scenarios"])
                if not ok:
                    add("DB-08", fline, "rejection rules need a Scenario Outline with "
                        "Examples columns 'value' and 'outcome'")
        for sc, st in _all_steps(doc):
            t = st["text"]
            if re.search(r"\b(delete all|truncate|stale|existing carts)\b", t, re.I) or (
                    re.search(r"DELETE FROM", t) and "test" not in t.lower()):
                add("DB-10", st["line"], "tests must never touch data they did not create")
            if re.search(r"\b(status code|request|response|endpoint|click|page)\b", _unquoted(t), re.I):
                add("DB-10", st["line"], "HTTP/UI vocabulary is not allowed in db features")
            if re.search(r"\b\d+\s*ms\b|millisecond", t, re.I):
                add("DB-10", st["line"], "no timing thresholds in db features (use index/query plan)")
    return domain, v


def lint_file(rel: str, run: dict | None = None, require_run_header: bool = True):
    path = root() / rel
    return lint_text(path.read_text(encoding="utf-8"), rel, run, require_run_header)


def format_result(rel: str, violations: list[dict]) -> str:
    if not violations:
        return f"LINT PASS {rel}"
    lines = [f"LINT FAIL {rel}: {len(violations)} violation(s). Fix them:"]
    lines += [f"- [{x['rule']}] line {x['line']}: {x['msg']}" for x in violations]
    return "\n".join(lines)


if __name__ == "__main__":  # manual use: python3 .github/hooks/lint.py features/api/...feature
    rc = 0
    for arg in sys.argv[1:]:
        _, viol = lint_file(arg, require_run_header=False)
        print(format_result(arg, viol))
        rc |= bool(viol)
    sys.exit(rc)
