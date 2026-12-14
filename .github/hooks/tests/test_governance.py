"""Offline tests for the governance hooks. No Copilot requests needed.

    python3 -m unittest discover -s .github/hooks/tests -v

Each test runs against a throw-away copy of the repository (GOV_ROOT), and drives the
hooks the way Copilot does: event JSON on stdin of `hook.py <event>`.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HOOK = REPO / ".github" / "hooks" / "hook.py"
sys.path.insert(0, str(HOOK.parent))
sys.dont_write_bytecode = True

API_FEATURE = """# ticket: TKT-2
# run: {run}
# conventions: CONV-API v1.0
# nonce: {nonce}
@api @TKT-2 @endpoint:GET:/cart/{{id}}/total
Feature: GET /cart/{{id}}/total
  Returns the totals of a cart.

  Background:
    Given the API base URL is "https://api.shop.test/v1"

  # TODO(clarify): AC-2 rounding rule for tax is not specified
  @AC-1 @AC-2
  Scenario: Totals are returned for an existing cart
    Given a cart exists with items worth 100.00
    When the client sends GET "/cart/{{id}}/total"
    Then the response status is 200
    And the response body matches schema "CartTotal"
    And the response field "$.total" equals 121.00

  @AC-5
  Scenario: An empty cart has zero totals
    Given an empty cart exists
    When the client sends GET "/cart/{{id}}/total"
    Then the response status is 200
    And the response field "$.total" equals 0

  @AC-3 @AC-4
  Scenario Outline: Invalid cart ids are rejected
    When the client sends GET "/cart/<id>/total"
    Then the response status is <status>
    And the response body matches schema "Error"

    Examples:
      | id                                   | status | code           |
      | 00000000-0000-4000-8000-000000000000 | 404    | CART_NOT_FOUND |
      | not-a-uuid                           | 400    | MALFORMED_ID   |
"""


class GovTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gov-"))
        ignore = shutil.ignore_patterns("audit", "__pycache__", ".git", "transcripts")
        for item in REPO.iterdir():
            if item.name in ("audit", ".git", "transcripts"):
                continue
            dst = self.tmp / item.name
            if item.is_dir():
                shutil.copytree(item, dst, ignore=ignore)
            else:
                shutil.copy2(item, dst)
        os.environ["GOV_ROOT"] = str(self.tmp)
        import lock
        lock.write_lock()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("GOV_ROOT", None)

    # -- helpers
    def hook(self, event: str, payload: dict) -> dict:
        p = subprocess.run([sys.executable, str(HOOK), event], input=json.dumps(payload),
                           capture_output=True, text=True, env={**os.environ, "GOV_ROOT": str(self.tmp)})
        self.assertEqual(p.stderr.strip(), "", p.stderr)
        return json.loads(p.stdout)

    def pre(self, tool, args, session="s1", style="camel"):
        if style == "camel":
            return self.hook("preToolUse", {"sessionId": session, "toolName": tool,
                                            "toolArgs": json.dumps(args), "timestamp": 1})
        return self.hook("PreToolUse", {"session_id": session, "tool_name": tool,
                                        "tool_input": args, "hook_event_name": "PreToolUse"})

    def start_run(self, ticket="TKT-2", domains=("api",), session="s1"):
        """Same effect as the MCP start_run tool, followed by its postToolUse hook."""
        import audit
        from common import now_iso
        run = {"run_id": f"{ticket}-TEST", "ticket": ticket, "domains": list(domains),
               "rationale": "test", "out_of_scope_notes": [], "created": now_iso(),
               "status": "open", "session": None, "baseline": None}
        audit.write_json(audit.run_dir(run["run_id"]) / "scope.json", run)
        audit.write_json(audit.active_run_file(), run)
        self.hook("postToolUse", {"sessionId": session, "toolName": "tickets/start_run",
                                  "toolArgs": {}, "toolResult": {"resultType": "success",
                                                                 "textResultForLlm": "ok"}})
        return run

    def denied(self, out):
        return out.get("permissionDecision") == "deny"


class PolicyTests(GovTestCase):
    def test_no_writes_before_scope(self):
        self.hook("sessionStart", {"sessionId": "s1", "source": "new"})
        out = self.pre("create", {"path": "features/api/cart/get-id-total.feature", "file_text": "x"})
        self.assertTrue(self.denied(out))
        self.assertIn("start_run", out["permissionDecisionReason"])

    def test_in_scope_write_allowed_out_of_scope_denied(self):
        self.hook("sessionStart", {"sessionId": "s1", "source": "new"})
        self.start_run(domains=("api",))
        self.assertEqual(self.pre("create", {"path": "features/api/cart/get-id-total.feature"}), {})
        out = self.pre("create", {"path": "features/db/carts/TKT-6-cleanup.feature"})
        self.assertTrue(self.denied(out))
        self.assertIn("Out of scope", out["permissionDecisionReason"])

    def test_snake_case_payload_and_vscode_tool_names(self):
        self.start_run(domains=("api",))
        self.assertEqual(self.pre("create_file", {"filePath": str(self.tmp / "features/api/cart/x.feature")},
                                  style="snake"), {})
        self.assertTrue(self.denied(self.pre(
            "multi_replace_string_in_file",
            {"replacements": [{"filePath": "features/api/cart/x.feature"},
                              {"filePath": "features/ui/cart/y.feature"}]}, style="snake")))

    def test_apply_patch_paths_are_checked(self):
        self.start_run(domains=("api",))
        patch = "*** Begin Patch\n*** Add File: features/api/cart/a.feature\n+x\n" \
                "*** Update File: shop/db/schema.md\n@@\n-a\n+b\n*** End Patch"
        out = self.pre("apply_patch", {"input": patch})
        self.assertTrue(self.denied(out))
        self.assertIn("shop/db/schema.md", out["permissionDecisionReason"])

    def test_protected_and_outside_paths(self):
        self.start_run(domains=("api", "db"))
        for p in (".github/instructions/api.instructions.md", "audit/runs/x/AUDIT.md",
                  "mcp/tickets/data/TKT-2.md", "/etc/passwd", "../escape.feature",
                  "features/api/cart/notes.md"):
            self.assertTrue(self.denied(self.pre("edit", {"path": p})), p)

    def test_shell_delete_and_pathless_writes_denied(self):
        self.start_run(domains=("api",))
        self.assertTrue(self.denied(self.pre("bash", {"command": "ls"})))
        self.assertTrue(self.denied(self.pre("run_in_terminal", {"command": "psql -c 'delete from carts'"})))
        self.assertTrue(self.denied(self.pre("delete_file", {"path": "features/api/products/get-id.feature"})))
        self.assertTrue(self.denied(self.pre("some_new_write_tool", {"content": "x"})))

    def test_conventions_and_examples_of_other_domains_not_loadable(self):
        self.assertTrue(self.denied(self.pre("view", {"path": ".github/instructions/api.instructions.md"})))
        self.assertTrue(self.denied(self.pre("view", {"path": "mcp/tickets/data/TKT-6.md"})))
        self.start_run(domains=("api",))
        self.assertEqual(self.pre("view", {"path": ".github/instructions/api.instructions.md"}), {})
        self.assertTrue(self.denied(self.pre("view", {"path": ".github/instructions/db.instructions.md"})))
        self.assertTrue(self.denied(self.pre("read_file", {"filePath": "features/ui/cart/TKT-101-update-line-quantity.feature"}, style="snake")))
        self.assertEqual(self.pre("view", {"path": "shop/api/endpoints/cart.md"}), {})

    def test_out_of_scope_read_asks_for_human_approval(self):
        self.assertEqual(self.pre("view", {"path": "shop/db/schema.md"}), {})   # before scope: allowed
        self.start_run(domains=("api",))
        for p in ("shop/db/schema.md", "docs/technical_challenge.md", ".github/hooks/lint.py"):
            out = self.pre("view", {"path": p})
            self.assertEqual(out.get("permissionDecision"), "ask", p)
            self.assertIn("Human approval", out["permissionDecisionReason"])
        for p in (".github/wikimap.instructions.md", "README.md", "features/api", "shop"):
            self.assertEqual(self.pre("view", {"path": p}), {}, p)

    def test_read_scope_json_drives_the_policy(self):
        import json as _j
        cfg_path = self.tmp / ".github/read-scope.json"
        cfg = _j.loads(cfg_path.read_text())
        cfg["domains"]["api"].append("shop/db/schema.md")
        cfg["out_of_scope"]["default"] = "deny"
        cfg_path.write_text(_j.dumps(cfg))
        self.start_run(domains=("api",))
        self.assertEqual(self.pre("view", {"path": "shop/db/schema.md"}), {})
        self.assertTrue(self.denied(self.pre("view", {"path": "docs/technical_challenge.md"})))

    def test_scope_is_immutable(self):
        self.start_run(domains=("api",))
        self.assertTrue(self.denied(self.pre("tickets/start_run", {"ticket_id": "TKT-2", "domains": ["api", "db"]})))
        self.assertEqual(self.pre("tickets/get_ticket", {"ticket_id": "TKT-2"}), {})

    def test_other_session_has_no_scope(self):
        self.start_run(domains=("api",), session="s1")
        self.assertTrue(self.denied(self.pre("create", {"path": "features/api/cart/x.feature"}, session="s2")))


class LintTests(GovTestCase):
    def setUp(self):
        super().setUp()
        import lint
        self.lint = lint
        self.run_ = {"run_id": "TKT-2-TEST", "ticket": "TKT-2", "domains": ["api"]}
        self.good = API_FEATURE.format(run="TKT-2-TEST", nonce=lint.instruction_nonce("api"))

    def rules(self, text, rel="features/api/cart/get-id-total.feature"):
        return {v["rule"] for v in self.lint.lint_text(text, rel, self.run_)[1]}

    def test_examples_conform(self):
        for rel in ("features/ui/cart/TKT-101-update-line-quantity.feature",
                    "features/api/products/get-id.feature",
                    "features/db/products/TKT-103-price-non-negative.feature"):
            self.assertEqual(self.lint.lint_file(rel, require_run_header=False)[1], [], rel)

    def test_good_api_file_passes(self):
        self.assertEqual(self.rules(self.good), set())

    def test_wrong_nonce_and_foreign_convention(self):
        self.assertIn("G-02", self.rules(self.good.replace(self.lint.instruction_nonce("api"), "guess")))
        self.assertIn("G-02", self.rules(self.good.replace("CONV-API v1.0", "CONV-DB v1.0")))

    def test_api_specific_rules(self):
        bad = self.good.replace('When the client sends GET "/cart/{id}/total"\n    Then the response status is 200\n    And the response body',
                                'When I click "Total"\n    Then the response status is 200\n    And the response body', 1)
        self.assertTrue({"API-06", "API-11"} <= self.rules(bad))
        self.assertIn("API-08", self.rules(self.good.replace("| id                                   | status | code           |",
                                                              "| id                                   | status | reason         |")))

    def test_same_text_in_wrong_domain_fails(self):
        rel = "features/db/carts/TKT-2-total.feature"
        self.assertTrue({"G-02", "DB-03", "DB-04", "DB-05"} <= self.rules(self.good, rel))

    def test_delete_204_with_followup_404_is_valid(self):
        run = {"run_id": "TKT-6-TEST", "ticket": "TKT-6", "domains": ["api"]}
        text = f"""# ticket: TKT-6
# run: TKT-6-TEST
# conventions: CONV-API v1.0
# nonce: {self.lint.instruction_nonce("api")}
@api @TKT-6 @endpoint:DELETE:/cart/{{id}}
Feature: DELETE /cart/{{id}}
  Discards a cart.

  Background:
    Given the API base URL is "https://api.shop.test/v1"

  @AC-1 @AC-2
  Scenario: Existing cart is deleted
    Given a cart exists
    When the client sends DELETE "/cart/{{id}}"
    Then the response status is 204
    When the client sends GET "/cart/{{id}}"
    Then the response status is 404
"""
        self.assertEqual(self.lint.lint_text(text, "features/api/cart/delete-id.feature", run)[1], [])

    def test_unknown_ac(self):
        self.assertIn("G-06", self.rules(self.good.replace("@AC-5", "@AC-9")))


class EndToEndTests(GovTestCase):
    def write(self, rel, text):
        p = self.tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def test_happy_run_renders_pass_and_blocks_stop_until_posted(self):
        import audit, lint
        self.hook("sessionStart", {"sessionId": "s1", "source": "new"})
        self.hook("userPromptSubmitted", {"sessionId": "s1", "prompt": "TKT-2"})
        run = self.start_run()
        rel = "features/api/cart/get-id-total.feature"
        self.assertEqual(self.pre("view", {"path": ".github/instructions/api.instructions.md"}), {})
        self.assertEqual(self.pre("create", {"path": rel}), {})
        self.write(rel, API_FEATURE.format(run=run["run_id"], nonce=lint.instruction_nonce("api")))
        post = self.hook("postToolUse", {"sessionId": "s1", "toolName": "create", "toolArgs": {"path": rel},
                                         "toolResult": {"resultType": "success", "textResultForLlm": "ok"}})
        self.assertIn("LINT PASS", post["additionalContext"])
        self.assertTrue(self.denied(self.pre("create", {"path": "features/db/carts/TKT-2-x.feature"})))
        stop = self.hook("agentStop", {"sessionId": "s1", "stopReason": "end_turn"})
        self.assertEqual(stop.get("decision"), "block")
        summary = audit.render(run["run_id"])
        self.assertEqual(summary["verdict"], {"policy": "PASS", "conventions": "PASS", "coverage": "PASS"})
        md = (audit.run_dir(run["run_id"]) / "AUDIT.md").read_text()
        self.assertIn("features/db/carts/TKT-2-x.feature", md)        # the denial is recorded
        self.assertIn("| api (declared) | CONV-API v1.0 | allow", md)  # conventions observed
        # out-of-scope read: asked, then approved (the tool ran → postToolUse)
        self.assertEqual(self.pre("view", {"path": "shop/db/schema.md"}).get("permissionDecision"), "ask")
        self.hook("postToolUse", {"sessionId": "s1", "toolName": "view", "toolArgs": {"path": "shop/db/schema.md"},
                                  "toolResult": {"resultType": "success", "textResultForLlm": "..."}})
        self.assertEqual(self.pre("view", {"path": "docs/technical_challenge.md"}).get("permissionDecision"), "ask")
        audit.render(run["run_id"])
        md = (audit.run_dir(run["run_id"]) / "AUDIT.md").read_text()
        self.assertIn("| `view` | shop/db/schema.md | approved |", md)
        self.assertIn("| `view` | docs/technical_challenge.md | rejected / not executed |", md)
        r = audit.load_run(run["run_id"]); r["status"] = "posted"; audit.save_run(r)
        self.assertEqual(self.hook("agentStop", {"sessionId": "s1"}), {})

    def test_write_that_bypasses_hooks_is_caught_by_fs_diff(self):
        import audit
        self.hook("sessionStart", {"sessionId": "s1", "source": "new"})
        run = self.start_run(ticket="TKT-6")
        self.write("features/db/carts/TKT-6-stale-cleanup.feature", "# sneaky\n")
        summary = audit.render(run["run_id"])
        self.assertEqual(summary["verdict"]["policy"], "FAIL")
        self.assertIn("**VIOLATION**", (audit.run_dir(run["run_id"]) / "AUDIT.md").read_text())

    def test_tampered_governance_pack_detected(self):
        import audit
        (self.tmp / ".github/instructions/api.instructions.md").write_text("relaxed rules")
        out = self.hook("sessionStart", {"sessionId": "s1", "source": "new"})
        self.assertIn("TAMPERED", out["additionalContext"])
        run = self.start_run()
        self.assertEqual(audit.render(run["run_id"])["verdict"]["policy"], "FAIL")


if __name__ == "__main__":
    unittest.main()
