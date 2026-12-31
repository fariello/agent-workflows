"""Unit tests for aw set and typed status transition verbs (ipd/spec/prompt/backlog set)."""

from __future__ import annotations

import argparse
import io
import json
import shlex
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent_workflows import agent_schema, artifact_meta, check_engine, cli, plans
from tests import support

import pytest
from tests.record_builder import RecordBuilder, assert_field, assert_no_field


def _approval_value(path: Path) -> str | None:
    """The `approval` field the setter wrote, read through the active metadata format."""
    from tests.record_builder import _resolve_context_for_path

    text = path.read_text(encoding="utf-8")
    id6 = artifact_meta.read_mirror_id6(text)
    if id6:
        _, ctx = _resolve_context_for_path(path)
        try:
            state = artifact_meta.read(id6, project_context=ctx)
            return state.fields.get("approval")
        except ValueError:
            pass
    state = artifact_meta.read_text(text, record_type="ipd")
    return state.fields.get("approval")


def _history_text(repo_root: Path, id6: str) -> str:
    """Flattened text across all log events for `id6` (op, to, message, actor, by_human, overrides)."""
    ctx = artifact_meta.legacy_context(repo_root)
    events = artifact_meta.history(id6, project_context=ctx)
    return "\n".join(json.dumps(ev, sort_keys=True) for ev in events)


class StatusSetTestBase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="aw_test_status_set_")
        self.repo_root = Path(self.temp_dir)
        # Create standard layout
        (self.repo_root / ".aw" / "records" / "plans" / "pending").mkdir(
            parents=True, exist_ok=True
        )
        (self.repo_root / ".aw" / "records" / "plans" / "executed").mkdir(
            parents=True, exist_ok=True
        )
        (self.repo_root / ".aw" / "records" / "prompts" / "pending").mkdir(
            parents=True, exist_ok=True
        )
        (self.repo_root / ".aw" / "records" / "prompts" / "executed").mkdir(
            parents=True, exist_ok=True
        )
        (self.repo_root / ".aw" / "records" / "specs").mkdir(
            parents=True, exist_ok=True
        )
        (self.repo_root / ".aw" / "records" / "backlog" / "open").mkdir(
            parents=True, exist_ok=True
        )
        (self.repo_root / ".aw" / "records" / "backlog" / "done").mkdir(
            parents=True, exist_ok=True
        )

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def create_plan(
        self,
        filename: str,
        id6: str,
        set_id: str,
        status: str = "draft",
        disposition: str = "pending",
        *,
        approval: str | None = None,
        readiness: str | None = None,
        history: list[str | dict] | None = None,
        body: str | None = None,
    ) -> Path:
        from tests.record_builder import _history_entries_to_events

        rel_dest = f"plans/{disposition}/{filename}"
        valid_status = status in plans.RECOGNIZED
        raw = None if valid_status else {"status": status}
        fields: dict = {
            "status": status if valid_status else "draft",
            "plan_role": "child",
            "title": f"Test Plan {id6}",
            "author": "tester",
            "set": set_id,
            "order": 1,
            "scope_paths": "agent_workflows/demo.py, tests/test_demo.py",
            "item_dependencies": "none",
            "priority": "medium",
            "work_kind": "chore",
            "highest_e_allocated": "01",
        }
        if approval is not None:
            fields["approval"] = approval
        events: list[dict] = []
        if history is not None:
            events = _history_entries_to_events(
                history,
                default_day="2026-08-22",
                default_actor="author",
                default_readiness=readiness,
            )
            if readiness is not None and not any(
                ev.get("op") == "review" and ev.get("readiness") for ev in events
            ):
                fields["readiness"] = readiness
        elif readiness is not None:
            events = [
                {
                    "op": "review",
                    "round": 1,
                    "review_kind": "gate",
                    "verdict": "APPROVE",
                    "readiness": readiness,
                    "observed_day": "2026-08-22",
                    "reviewer": "tester",
                    "message": "APPROVE",
                }
            ]
        plan_body = (
            f"# IPD: Test Plan {id6}\n\n"
            + (body if body is not None else "## Goal\nTest goal.").strip("\n")
            + "\n"
        )
        return RecordBuilder(self.repo_root).materialize(
            "ipd",
            id6=id6,
            fields=fields,
            body=plan_body,
            destination=rel_dest,
            message="initial draft.",
            events=events or None,
            raw_fields=raw,
            overwrite=True,
        )

    def create_conforming_plan(
        self,
        filename: str,
        id6: str,
        set_id: str,
        *,
        status: str = "to-review",
        backlog_id6: str | None = None,
        spec_id6: str | None = None,
        scope_paths: str = "README.md",
        disposition: str = "pending",
        priority: str = "medium",
        work_kind: str = "chore",
    ) -> Path:
        rel_dest = f"plans/{disposition}/{filename}"
        raw: dict[str, str] = {}
        eff_priority = priority
        if priority == "unresolved":
            eff_priority = "medium"
            raw["priority"] = "unresolved"
        eff_work_kind = work_kind
        if work_kind == "unresolved":
            eff_work_kind = "chore"
            raw["work_kind"] = "unresolved"
        fields: dict = {
            "status": status,
            "plan_role": "child",
            "title": f"Test Plan {id6}",
            "author": "test",
            "set": set_id,
            "order": 1,
            "scope_paths": scope_paths,
            "item_dependencies": "none",
            "priority": eff_priority,
            "work_kind": eff_work_kind,
            "highest_e_allocated": "01",
        }
        if backlog_id6:
            fields["from_backlog"] = backlog_id6
        if spec_id6:
            fields["from_spec"] = spec_id6
        body = (
            f"# IPD: Test Plan {id6}\n\n"
            "## Concern\n\nTest concern.\n\n"
            "## Scope\n\nTest scope.\n\n"
            f"## Goal\nTest goal {id6}.\n\n"
            "## Detailed Implementation Checklist (TODO)\n"
            "### Task group 1: work\n"
            "- [ ] E-01 Work item\n"
            "  - Depends on: none\n"
            "  - Expected outcome: done\n"
            "  - Execution state: pending\n\n"
            "## Project conventions discovered (Step 0)\nNone.\n\n"
            "## Findings\nNone.\n\n"
            "## Proposed changes (ordered, validatable)\n1. E-01 do work.\n\n"
            "## Deferred / out of scope (with reason)\n- None.\n\n"
            "## Scope check\n- None.\n\n"
            "## Required tests / validation\n- None.\n\n"
            "## Spec / documentation sync\n- None.\n\n"
            "## Open questions\n- None.\n\n"
            "## Validation and cross-check (verify before reporting done)\n"
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: check.\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n\n"
            "## Approval and execution gate\n"
            "- Size assessment: standard\n"
            "- Cohesion rationale: not required\n"
        )
        return RecordBuilder(self.repo_root).materialize(
            "ipd",
            id6=id6,
            fields=fields,
            body=body,
            destination=rel_dest,
            message="created.",
            raw_fields=raw or None,
            overwrite=True,
        )

    def create_spec(
        self,
        filename: str,
        id6: str,
        set_id: str,
        status: str = "draft",
        *,
        gate_kind: str | None = None,
        gate_ref: str | None = None,
    ) -> Path:
        rel_dest = f"specs/{status}/{filename}"
        fields: dict = {
            "status": status,
            "author": "aw specs new",
            "title": f"Test Spec {id6}",
            "set": set_id,
            "order": 1,
        }
        if gate_kind is not None:
            fields["gate_kind"] = gate_kind
        if gate_ref is not None:
            fields["gate_ref"] = gate_ref
        return RecordBuilder(self.repo_root).materialize(
            "spec",
            id6=id6,
            fields=fields,
            body=f"# Spec: Test Spec {id6}\n\n## Goal\nTest spec goal.\n",
            destination=rel_dest,
            message="initial spec draft.",
            overwrite=True,
        )

    def create_prompt(
        self,
        filename: str,
        id6: str,
        set_id: str,
        status: str = "draft",
        disposition: str = "pending",
    ) -> Path:
        rel_dest = f"prompts/{disposition}/{filename}"
        valid_prompt_statuses = {
            "pending",
            "executed",
            "not-executed",
            "superseded",
            "parked",
            "reusable",
            "archived",
        }
        valid_status = status in valid_prompt_statuses
        raw = None if valid_status else {"status": status}
        fields: dict = {
            "prompt_kind": "run-once",
            "set": set_id,
            "order": 1,
            "status": status if valid_status else "pending",
            "created_day": "2026-08-22",
            "short_description": f"Test Prompt {id6}",
        }
        return RecordBuilder(self.repo_root).materialize(
            "prompt",
            id6=id6,
            fields=fields,
            body=f"# Prompt: Test Prompt {id6}\n\nInitial prompt.\n",
            destination=rel_dest,
            raw_fields=raw,
            overwrite=True,
        )

    def create_backlog(
        self, filename: str, id6: str, set_id: str, status: str = "open"
    ) -> Path:
        rel_dest = f"backlog/{status}/{filename}"
        fields: dict = {
            "status": status,
            "set": set_id,
            "priority": "medium",
            "work_kind": "chore",
            "summary": "Test backlog item",
        }
        return RecordBuilder(self.repo_root).materialize(
            "backlog",
            id6=id6,
            fields=fields,
            body="",
            destination=rel_dest,
            message="created.",
            overwrite=True,
        )

    def create_research(
        self,
        filename: str,
        id6: str,
        set_id: str,
        status: str | None = "active",
        kind: str = "research-report",
        disposition: str = "reference/202609",
    ) -> Path:
        """Build a log-format research doc matching the `agentadhere` topic shape."""
        rel_dest = (
            f"research/{disposition}/{filename}"
            if disposition
            else f"research/{filename}"
        )
        raw = (
            {"status": None} if (status is None and kind != "research-prompt") else None
        )
        eff_status = (
            "reference" if (status is None and kind != "research-prompt") else status
        )
        fields: dict = {
            "created": "20260824",
            "set": set_id,
            "order": 1,
            "topic": ["Demo research topic"],
            "model": None,
            "research_kind": kind,
            "outcome": "informational",
            "summary": "",
            "consumed_by": [],
        }
        if eff_status is not None:
            fields["status"] = eff_status
        return RecordBuilder(self.repo_root).materialize(
            "research",
            id6=id6,
            fields=fields,
            body=f"# Research: Test {kind} {id6}\n\n## Summary\nTest research report.\n",
            destination=rel_dest,
            raw_fields=raw,
            overwrite=True,
        )


class TestStatusSetCommands(StatusSetTestBase):
    def test_set_plan_status_by_id6(self):
        plan = self.create_plan(
            "20260822-testset-01-pl0001-test-plan.ipd.md",
            "pl0001",
            "testset",
            "reviewed",
            readiness="go-pending-approval",
        )
        rc = cli.main(
            ["set", "approved", "pl0001", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        assert_field(plan, "status", "approved")
        hist = artifact_meta.history(
            "pl0001", project_context=artifact_meta.legacy_context(self.repo_root)
        )
        self.assertTrue(
            any(
                ev.get("op") == "transition"
                and ev.get("to") == "approved"
                and (ev.get("actor") or {}).get("tool") == "aw set"
                for ev in hist
            ),
            f"Expected approved transition by aw set in log history, got {hist!r}",
        )

    @pytest.mark.core
    def test_set_plan_executed_delegates_and_refuses_ungated(self):
        # ipdgates Order 63mic-roq75: the raw ungated plan->executed move is REMOVED. `aw set executed
        # <plan>` now delegates into the gated `aw ipd finalize`; without an attributed --actor it
        # fails closed (exit 2) naming the exact command and does NOT move the plan (no bypass).
        plan = self.create_plan(
            "20260822-testset-01-pl0002-test-plan.ipd.md",
            "pl0002",
            "testset",
            "approved",
        )
        rc = cli.main(
            ["set", "executed", "pl0002", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 2)
        # The plan was NOT moved to executed/ via any ungated path.
        self.assertTrue(plan.exists())
        executed_path = (
            self.repo_root
            / ".aw"
            / "records"
            / "plans"
            / "executed"
            / "20260822-testset-01-pl0002-test-plan.ipd.md"
        )
        self.assertFalse(executed_path.exists())
        # And no generic `executed (aw set)` history entry was written.
        self.assertNotIn("executed (aw set)", plan.read_text(encoding="utf-8"))

    def test_set_plan_status_from_executed_to_pending_moves_file_back(self):
        """REOPENING AN EXECUTED PLAN NOW REQUIRES THE NAMED OVERRIDE (setterguard `59maw-rop82` E-02).

        THIS TEST ASSERTED THE DEFECT. As written it pinned `aw set to-review <an executed plan>`
        succeeding at exit 0 and the file moving back to `pending/`, which is precisely the ungated
        backwards transition that reverted seven real executed plans on 2026-09-10 and which
        `AGENTS.md` forbids ("Do NOT add commits to a plan already in executed/; close a
        post-execution gap with a new corrective IPD"). So the CONTRACT changed deliberately and the
        test was updated to the new one rather than the guard being weakened to keep it green.

        WHAT IS STILL PINNED, because it is the part that was always legitimate: the MECHANICS of a
        backwards move still work correctly (the file moves between disposition directories and the
        status bullet is rewritten) when the caller states the intent with `--allow-terminal-reopen`.
        The bare form is now refused, and both halves are asserted here so neither can regress.
        """
        plan = self.create_plan(
            "20260822-testset-01-pl0020-test-plan.ipd.md",
            "pl0020",
            "testset",
            "executed",
            disposition="executed",
        )
        before = plan.read_text(encoding="utf-8")

        # Without the override: refused, and nothing on disk changed or moved.
        rc_refused = cli.main(
            ["set", "to-review", "pl0020", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc_refused, 2)
        self.assertTrue(plan.exists())
        self.assertEqual(plan.read_text(encoding="utf-8"), before)

        # With the override: performed, exactly as this test originally asserted.
        rc = cli.main(
            [
                "set",
                "to-review",
                "pl0020",
                "--yes",
                "--allow-terminal-reopen",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertFalse(plan.exists())
        pending_path = (
            self.repo_root
            / ".aw"
            / "records"
            / "plans"
            / "pending"
            / "20260822-testset-01-pl0020-test-plan.ipd.md"
        )
        self.assertTrue(pending_path.exists())
        assert_field(pending_path, "status", "to-review")

    def test_ipd_set_command(self):
        plan = self.create_plan(
            "20260822-testset-01-pl0003-test-plan.ipd.md",
            "pl0003",
            "testset",
            "reviewed",
            readiness="go-pending-approval",
        )
        rc = cli.main(
            ["ipd", "set", "approved", "pl0003", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        assert_field(plan, "status", "approved")

    def test_set_with_explicit_type_noun_syntax(self):
        plan = self.create_plan(
            "20260822-testset-01-pl0021-test-plan.ipd.md",
            "pl0021",
            "testset",
            "reviewed",
            readiness="go-pending-approval",
        )
        rc = cli.main(
            [
                "set",
                "plans",
                "approved",
                "pl0021",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        assert_field(plan, "status", "approved")

        spec = self.create_spec(
            "20260822-0021-01-test-spec.spec.md", "sp0021", "specset", "draft"
        )
        rc2 = cli.main(
            [
                "set",
                "specs",
                "to-review",
                "sp0021",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc2, 0)
        dest_spec = (
            self.repo_root / ".aw" / "records" / "specs" / "to-review" / spec.name
        )
        assert_field(dest_spec, "status", "to-review")

    def test_spec_set_by_filename_and_id6(self):
        spec = self.create_spec(
            "20260822-0001-01-test-spec.spec.md", "sp0001", "specset", "draft"
        )
        rc = cli.main(
            [
                "spec",
                "set",
                "to-review",
                "20260822-0001-01-test-spec.spec.md",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        dest_spec = (
            self.repo_root / ".aw" / "records" / "specs" / "to-review" / spec.name
        )
        assert_field(dest_spec, "status", "to-review")

    def test_specs_set_dual_compatibility(self):
        spec = self.create_spec(
            "20260822-0002-01-test-spec.spec.md", "sp0002", "specset", "draft"
        )
        # Legacy syntax with --status and --message
        rc = cli.main(
            [
                "specs",
                "set",
                str(spec),
                "--status",
                "to-review",
                "--message",
                "legacy test message",
                "--yes",
            ]
        )
        self.assertEqual(rc, 0)
        dest_spec = (
            self.repo_root / ".aw" / "records" / "specs" / "to-review" / spec.name
        )
        assert_field(dest_spec, "status", "to-review")
        self.assertIn("legacy test message", _history_text(self.repo_root, "sp0002"))

    @pytest.mark.core
    def test_prompt_set(self):
        prompt = self.create_prompt(
            "20260822-testset-01-pr0001-test-prompt.prompt.md",
            "pr0001",
            "testset",
            "pending",
        )
        rc = cli.main(
            [
                "set",
                "prompts",
                "executed",
                "pr0001",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        dest_prompt = (
            self.repo_root / ".aw" / "records" / "prompts" / "executed" / prompt.name
        )
        self.assertTrue(dest_prompt.exists())
        self.assertFalse(prompt.exists())

    def test_backlog_set_and_directory_move(self):
        bk = self.create_backlog(
            "20260822-testset-01-bk0001-test-item.backlog.md",
            "bk0001",
            "testset",
            "open",
        )
        rc = cli.main(
            ["backlog", "set", "done", "bk0001", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        self.assertFalse(bk.exists())
        done_path = (
            self.repo_root
            / ".aw"
            / "records"
            / "backlog"
            / "done"
            / "20260822-testset-01-bk0001-test-item.backlog.md"
        )
        self.assertTrue(done_path.exists())
        assert_field(done_path, "status", "done")

    def test_set_multiple_mixed_types(self):
        plan = self.create_plan(
            "20260822-setmix-01-pl0005-test-plan.ipd.md",
            "pl0005",
            "setmix",
            "to-review",
        )
        spec = self.create_spec(
            "20260822-0003-01-test-spec.spec.md", "sp0003", "setmix", "to-review"
        )
        self.create_prompt(
            "20260822-setmix-01-pr0002-test-prompt.prompt.md",
            "pr0002",
            "setmix",
            "to-review",
        )
        # revsweep `27xuw-yag50`: the spec member's `->reviewed` transition is now ATTESTED, so the batch
        # needs the spec's review record to exist. The plan and prompt members are unaffected (a
        # missing review stays deliberately silent for a plan).
        RecordBuilder(self.repo_root).review(
            "sp0003",
            subject_type="spec",
            when="2026-08-22",
            reviewer="fixture",
            verdict="APPROVE",
            set="setmix",
            order=1,
            slug="test-spec",
            rounds=[
                {
                    "number": 1,
                    "findings": [
                        {
                            "id": "SR-001",
                            "severity": "low",
                            "scope": "in-scope",
                            "area": "B",
                            "evidence": "spec.md:1",
                            "finding": "a fixture finding",
                            "remediation_risk": "Overall:Low",
                            "decision": "fixed",
                            "resolution": "handled",
                        }
                    ],
                }
            ],
        )

        # Mixed batch carrying a prompt at reviewed is refused before making changes:
        # prompt vocabulary does not include 'reviewed'.
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc_refused = cli.main(
                [
                    "set",
                    "reviewed",
                    "pl0005",
                    "sp0003",
                    "pr0002",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertNotEqual(rc_refused, 0)
        out = buf.getvalue()
        self.assertIn("Status 'reviewed' is not valid for prompts", out)
        self.assertIn("Refusing before making changes", out)
        assert_field(plan, "status", "to-review")
        assert_field(spec, "status", "to-review")
        self.assertEqual(
            artifact_meta.read(
                "pr0002", project_context=artifact_meta.legacy_context(self.repo_root)
            ).status,
            "to-review",
        )

        # Valid batch with plan and spec succeeds
        rc = cli.main(
            [
                "set",
                "reviewed",
                "pl0005",
                "sp0003",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)

        assert_field(plan, "status", "reviewed")
        dest_spec = (
            self.repo_root / ".aw" / "records" / "specs" / "reviewed" / spec.name
        )
        assert_field(dest_spec, "status", "reviewed")

    @pytest.mark.core
    def test_mixed_batch_refuses_ALL_when_the_spec_member_is_unattested(self):
        """revsweep `27xuw-yag50`: the attestation composes with the ATOMIC pre-flight, so a batch
        containing one unattested spec sets NOTHING rather than partially applying.

        This is the companion of the test directly above and the reason it needed a record: the
        pre-flight loop validates every matched record before any write, so the spec's refusal must
        leave the plan and prompt untouched too.
        """
        plan = self.create_plan(
            "20260822-setmix-02-pl0008-test-plan.ipd.md",
            "pl0008",
            "setmix2",
            "to-review",
        )
        spec = self.create_spec(
            "20260822-0004-01-test-spec.spec.md", "sp0004", "setmix2", "to-review"
        )
        # NO review record for sp0004.
        rc = cli.main(
            [
                "set",
                "reviewed",
                "pl0008",
                "sp0004",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 1)
        assert_field(spec, "status", "to-review")
        assert_field(plan, "status", "to-review")

    def test_set_by_setid_all_members_updated(self):
        plan1 = self.create_plan(
            "20260822-setgrp-01-pl0006-plan1.ipd.md", "pl0006", "setgrp", "draft"
        )
        plan2 = self.create_plan(
            "20260822-setgrp-02-pl0007-plan2.ipd.md", "pl0007", "setgrp", "draft"
        )

        rc = cli.main(
            ["set", "to-review", "setgrp", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)

        assert_field(plan1, "status", "to-review")
        assert_field(plan2, "status", "to-review")

    @pytest.mark.core
    def test_type_mismatch_refuses_execution_before_changes(self):
        plan = self.create_plan(
            "20260822-testmismatch-01-pl0008-plan.ipd.md",
            "pl0008",
            "testmismatch",
            "draft",
        )
        spec = self.create_spec(
            "20260822-0004-01-test-spec.spec.md", "sp0004", "testmismatch", "draft"
        )

        # Targeting spec sp0004 with `aw ipd set` should fail with type mismatch
        rc = cli.main(
            ["ipd", "set", "approved", "sp0004", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertNotEqual(rc, 0)

        # Assert NO files changed
        assert_field(plan, "status", "draft")
        assert_field(spec, "status", "draft")

    def test_set_with_mixed_types_scoped_command_limits_to_scoped_type(self):
        plan = self.create_plan(
            "20260822-mixedset-01-pl0009-plan.ipd.md",
            "pl0009",
            "mixedset",
            "reviewed",
            readiness="go-pending-approval",
        )
        spec = self.create_spec(
            "20260822-0005-01-test-spec.spec.md", "sp0005", "mixedset", "draft"
        )

        # Scoped command targeting a mixed set must ONLY affect the scoped type (plans)
        rc = cli.main(
            [
                "ipd",
                "set",
                "approved",
                "mixedset",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)

        assert_field(plan, "status", "approved")
        assert_field(spec, "status", "draft")

    @pytest.mark.core
    def test_target_not_found_refuses_execution_before_changes(self):
        plan = self.create_plan(
            "20260822-notfound-01-pl0010-plan.ipd.md", "pl0010", "notfound", "draft"
        )

        # Second target does not exist; whole operation must refuse atomically
        rc = cli.main(
            [
                "set",
                "approved",
                "pl0010",
                "nonexistent999",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertNotEqual(rc, 0)

        # First plan MUST NOT be modified
        assert_field(plan, "status", "draft")

    @pytest.mark.core
    def test_invalid_status_for_artifact_type_refuses(self):
        bk = self.create_backlog(
            "20260822-invstat-01-bk0002-item.backlog.md", "bk0002", "invstat", "open"
        )

        # Backlog does not support "approved" status
        rc = cli.main(
            ["set", "approved", "bk0002", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertNotEqual(rc, 0)

        assert_field(bk, "status", "open")

    def test_custom_message_and_by_human_attestation(self):
        plan = self.create_plan(
            "20260822-custommsg-01-pl0022-plan.ipd.md",
            "pl0022",
            "custommsg",
            "reviewed",
            readiness="go-pending-approval",
        )
        rc = cli.main(
            [
                "set",
                "approved",
                "pl0022",
                "--message",
                "explicit maintainer signoff",
                "--by-human",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        assert_field(plan, "status", "approved")
        hist_events = artifact_meta.history(
            "pl0022", project_context=artifact_meta.legacy_context(self.repo_root)
        )
        self.assertTrue(
            any(
                ev.get("op") == "transition"
                and ev.get("to") == "approved"
                and ev.get("by_human") is True
                and "explicit maintainer signoff" in str(ev.get("message") or "")
                for ev in hist_events
            ),
            f"Expected by_human approval event with custom message, got {hist_events!r}",
        )

    def test_spec_approved_interactive_confirmation(self):
        spec = self.create_spec(
            "20260822-0033-01-interactive-spec.spec.md",
            "sp0033",
            "specinter",
            "reviewed",
        )
        with (
            patch("sys.stdin.isatty", return_value=True),
            patch("agent_workflows.term.stdin_is_interactive", return_value=True),
        ):
            rc = cli.main(
                [
                    "set",
                    "approved",
                    "sp0033",
                    "--message",
                    "interactive human signoff",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 0)
        dest_spec = (
            self.repo_root / ".aw" / "records" / "specs" / "approved" / spec.name
        )
        assert_field(dest_spec, "status", "approved")
        hist_events = artifact_meta.history(
            "sp0033", project_context=artifact_meta.legacy_context(self.repo_root)
        )
        self.assertTrue(
            any(
                ev.get("op") == "transition"
                and ev.get("to") == "approved"
                and ev.get("by_human") is True
                and "interactive human signoff" in str(ev.get("message") or "")
                for ev in hist_events
            ),
            f"Expected by_human spec approval event, got {hist_events!r}",
        )

    @pytest.mark.core
    def test_spec_approved_non_interactive_refused(self):
        spec = self.create_spec(
            "20260822-0035-01-interactive-spec.spec.md",
            "sp0035",
            "specinter",
            "reviewed",
        )
        with patch("sys.stdin.isatty", return_value=False):
            rc = cli.main(
                [
                    "set",
                    "approved",
                    "sp0035",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 1)
        assert_field(spec, "status", "reviewed")

    @pytest.mark.core
    def test_dry_run_mode(self):
        plan = self.create_plan(
            "20260822-dryrun-01-pl0011-plan.ipd.md",
            "pl0011",
            "dryrun",
            "reviewed",
            readiness="go-pending-approval",
        )
        rc = cli.main(
            ["set", "approved", "pl0011", "--dry-run", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        # File unchanged
        assert_field(plan, "status", "reviewed")

    def test_json_output_mode(self):
        self.create_plan(
            "20260822-json-01-pl0012-plan.ipd.md",
            "pl0012",
            "jsonset",
            "reviewed",
            readiness="go-pending-approval",
        )
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["set", "approved", "pl0012", "--json", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc, 2)  # confirmation required in non-interactive/json mode
        rec = json.loads(buf.getvalue())
        self.assertEqual(rec["status"], "cannot-run")

        buf2 = io.StringIO()
        with patch("sys.stdout", buf2):
            rc2 = cli.main(
                [
                    "set",
                    "approved",
                    "pl0012",
                    "--yes",
                    "--json",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc2, 0)
        rec2 = json.loads(buf2.getvalue())
        self.assertEqual(rec2["status"], "clean")

    def test_agent_output_mode(self):
        self.create_plan(
            "20260822-agent-01-pl0013-plan.ipd.md",
            "pl0013",
            "agentset",
            "reviewed",
            readiness="go-pending-approval",
        )
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["set", "approved", "pl0013", "--agent", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc, 2)  # confirmation required in non-interactive/agent mode

        buf2 = io.StringIO()
        with patch("sys.stdout", buf2):
            rc2 = cli.main(
                [
                    "set",
                    "approved",
                    "pl0013",
                    "--yes",
                    "--agent",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc2, 0)
        rec2 = json.loads(buf2.getvalue().strip())
        self.assertEqual(rec2["schema"], "aw.agent/v1")
        self.assertEqual(rec2["outcome"], "clean")


class TestApprovedWritesApprovalField(StatusSetTestBase):
    """87fim-sob29: 'aw ipd set approved' must write the schema-required Approval field
    so an approved plan does not fail 'aw ipd lint' (IPD-M104)."""

    def test_set_approved_inserts_approval_field(self):
        plan = self.create_plan(
            "20260822-apxset-01-ap0001-test-plan.ipd.md",
            "ap0001",
            "apxset",
            "reviewed",
            readiness="go-pending-approval",
        )
        rc = cli.main(
            [
                "set",
                "approved",
                "ap0001",
                "--by-human",
                "-m",
                "approved. go.",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        text = plan.read_text(encoding="utf-8")
        assert_field(plan, "status", "approved")
        # The required Approval field is present and non-empty (IPD-M104 satisfied), exactly once,
        # in the front matter (before the first H2): `assert_field` checks all three.
        self.assertIn("\n## ", text)
        approval = _approval_value(plan)
        self.assertTrue(approval, "Approval non-empty")
        assert_field(plan, "approval", approval)

    def test_approval_field_stripped_when_leaving_approved(self):
        plan = self.create_plan(
            "20260822-apxset-01-ap0002-test-plan.ipd.md",
            "ap0002",
            "apxset",
            "reviewed",
            readiness="go-pending-approval",
        )
        cli.main(
            [
                "set",
                "approved",
                "ap0002",
                "--by-human",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        assert_field(plan, "approval", _approval_value(plan))
        rc = cli.main(
            [
                "set",
                "reviewed",
                "ap0002",
                "--message",
                "demoting",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        assert_no_field(plan, "approval")

    def test_auto_approved_does_not_get_approval_field(self):
        plan = self.create_plan(
            "20260822-apxset-01-ap0003-test-plan.ipd.md",
            "ap0003",
            "apxset",
            "reviewed",
            readiness="go-pending-approval",
        )
        rc = cli.main(
            ["set", "auto-approved", "ap0003", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        assert_field(plan, "status", "auto-approved")
        assert_no_field(plan, "approval")

    def test_scaffolded_ipd_set_approved_lints_conforming(self):
        """End-to-end: a real scaffolded IPD set to approved must lint conforming
        (no IPD-M104), proving the setter no longer produces an unexecutable plan.

        `ipd scaffold`/`ipd lint` resolve the repo root from cwd, so run from the
        temp repo; `set` takes --dir explicitly.
        """
        import os

        plan = (
            self.repo_root
            / ".aw"
            / "records"
            / "plans"
            / "pending"
            / "20260822-apxlint-01-apxlnt-approval-lint-probe.ipd.md"
        )
        old_cwd = os.getcwd()
        os.chdir(self.repo_root)
        try:
            rc_scaffold = cli.main(
                [
                    "ipd",
                    "scaffold",
                    "--kind",
                    "child",
                    "--title",
                    "Approval lint probe",
                    "--set",
                    "apxlint",
                    "--order",
                    "1",
                    "--author",
                    "tester",
                    "--priority",
                    "medium",
                    "--work-kind",
                    "chore",
                    "--path",
                    str(plan),
                    "--apply",
                ]
            )
            self.assertEqual(rc_scaffold, 0)
            # planprio 17mox-xoc89: the author declares what the plan may change, as a real author must;
            # the scaffold's Scope-Paths placeholder is refused by the ready-to-execute gate. Priority
            # and Work-Kind need no edit: they were decided at scaffold time and must survive.
            # rdyreq (`75zux-dap64`, IPD-M113): stand in for the /plan-review that writes `- Readiness:`
            # and its attesting history verdict (IPD-M107) before the plan is set reviewed/approved.
            id6 = "apxlnt"
            ctx = artifact_meta.legacy_context(self.repo_root)
            artifact_meta.append(
                id6,
                [
                    {
                        "op": "set",
                        "fields": {
                            "scope_paths": "agent_workflows/probe.py",
                            # Commit 0cafb4263 enforced refusing `reviewed`/`approved` while
                            # Item-Dependencies remains the `unresolved` scaffold sentinel.
                            "item_dependencies": "none",
                        },
                    },
                    {
                        "op": "review",
                        "round": 1,
                        "review_kind": "gate",
                        "verdict": "APPROVE",
                        "readiness": "go-pending-approval",
                        "observed_day": "2026-08-22",
                        "reviewer": "test",
                        "message": "APPROVE",
                    },
                ],
                dry_run=False,
                project_context=ctx,
                actor={"tool": "test"},
            )
            cli.main(["set", "reviewed", id6, "--yes", "--dir", str(self.repo_root)])
            rc_appr = cli.main(
                [
                    "set",
                    "approved",
                    id6,
                    "--by-human",
                    "-m",
                    "approved. go.",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            )
            self.assertEqual(rc_appr, 0)
            assert_field(plan, "approval", _approval_value(plan))
            buf = io.StringIO()
            with patch("sys.stdout", buf):
                rc_lint = cli.main(["ipd", "lint", "--agent", str(plan)])
            out = buf.getvalue()
        finally:
            os.chdir(old_cwd)
        self.assertNotIn("IPD-M104", out)
        self.assertEqual(rc_lint, 0, out)
        assert_field(plan, "priority", "medium")
        assert_field(plan, "work_kind", "chore")


class BlocksReleaseSetterTests(StatusSetTestBase):
    """IPD 17rak-qud90: --blocks-release persists for plans AND backlog via the shared path (bug 21piq-naw33),
    and the specs surface is unchanged after the hoist out of the specs-only guard."""

    @pytest.mark.core
    def test_backlog_positional_status_persists_blocks_release_61qk4a(self):
        # 21piq-naw33: `aw backlog set open <id6> --blocks-release next` (positional status form,
        # unchanged status) routes through status_set.apply_status_change; before the E-01 hoist the
        # value was silently dropped for backlog. It must now persist.
        bk = self.create_backlog(
            "20260822-demo-01-bk0002-x.backlog.md", "bk0002", "demo", "open"
        )
        rc = cli.main(
            [
                "backlog",
                "set",
                "open",
                "bk0002",
                "--blocks-release",
                "next",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        assert_field(bk, "blocks_release", "next")

    def test_plans_set_writes_and_clears_blocks_release(self):
        plan = self.create_plan(
            "20260822-demo-01-pl0007-x.ipd.md", "pl0007", "demo", "draft"
        )
        rc = cli.main(
            [
                "ipd",
                "set",
                "draft",
                "pl0007",
                "--blocks-release",
                "next",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        assert_field(plan, "blocks_release", "next")
        # A history event is appended by the setter.
        hist = artifact_meta.history(
            "pl0007", project_context=artifact_meta.legacy_context(self.repo_root)
        )
        self.assertTrue(
            any(
                ev.get("op") == "set"
                and (ev.get("fields") or {}).get("blocks_release") == "next"
                for ev in hist
            ),
            f"Expected blocks_release set event in log history, got {hist!r}",
        )
        # Clear with '-'.
        rc2 = cli.main(
            [
                "ipd",
                "set",
                "draft",
                "pl0007",
                "--blocks-release",
                "-",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc2, 0)
        assert_no_field(plan, "blocks_release")

    def test_specs_blocks_release_unchanged_after_hoist(self):
        # Anti-regression: widening the write path to plans/backlog must not change the specs
        # surface it was originally scoped to.
        spec = self.create_spec(
            "20260822-demo-01-sp0007-x.spec.md", "sp0007", "specset", "draft"
        )
        rc = cli.main(
            [
                "spec",
                "set",
                "draft",
                "sp0007",
                "--blocks-release",
                "next",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        assert_field(spec, "blocks_release", "next")

    def test_ipd_set_with_shared_setid_across_types(self):
        # A setid shared across plans, backlog, and specs
        shared_set = "sharedset"
        plan1 = self.create_plan(
            "20260822-sharedset-01-pl0101-p1.ipd.md",
            "pl0101",
            shared_set,
            "reviewed",
            readiness="go-pending-approval",
        )
        plan2 = self.create_plan(
            "20260822-sharedset-02-pl0102-p2.ipd.md",
            "pl0102",
            shared_set,
            "reviewed",
            readiness="go-pending-approval",
        )
        spec = self.create_spec(
            "20260822-0101-01-test-spec.spec.md", "sp0101", shared_set, "draft"
        )
        backlog = self.create_backlog(
            "20260822-sharedset-01-bk0101-item.backlog.md", "bk0101", shared_set, "open"
        )

        # `aw ipd set approved sharedset` must transition ONLY the plans to approved
        rc = cli.main(
            [
                "ipd",
                "set",
                "approved",
                shared_set,
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)

        # Plans are approved
        assert_field(plan1, "status", "approved")
        assert_field(plan2, "status", "approved")

        # Spec and backlog are untouched
        assert_field(spec, "status", "draft")
        assert_field(backlog, "status", "open")

    def test_status_set_att_style_output_format(self):
        plan = self.create_plan(
            "20260822-fmtset-01-pl0201-p1.ipd.md",
            "pl0201",
            "fmtset",
            "reviewed",
            readiness="go-pending-approval",
        )
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "pl0201",
                    "--blocks-release",
                    "next",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        # Output should be formatted like `aw att`: `- >  plan        20260822-fmtset-01-pl0201  [blocking]  reviewed -> approved`
        self.assertIn("- >", out)
        self.assertIn("plan", out)
        self.assertIn("20260822-fmtset-01-pl0201", out)
        self.assertIn("[blocking]", out)
        self.assertIn("reviewed", out)
        self.assertIn("approved", out)
        assert_field(plan, "status", "approved")

    @pytest.mark.core
    def test_status_set_unchanged_idempotent_no_rewrite(self):
        plan = self.create_plan(
            "20260822-fmtset-02-pl0202-p2.ipd.md",
            "pl0202",
            "fmtset",
            "approved",
            approval="2026-08-27, recorded: ok",
        )
        orig_text = plan.read_text(encoding="utf-8")

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "pl0202",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        # Output should say `unchanged` instead of `approved -> approved`
        self.assertIn("unchanged", out)
        self.assertNotIn("approved -> approved", out)
        self.assertNotIn("approved → approved", out)

        # File content must not have any duplicate history lines appended
        after_text = plan.read_text(encoding="utf-8")
        self.assertEqual(orig_text, after_text)


class TestGateFieldClearingOnStatusChange(StatusSetTestBase):
    """Bug 41hek-xeh77: leaving the gate-carrying status MUST clear `Gate-Kind`/`Gate-Ref`.

    The gate-clearing branch used to be guarded by `rec.record_type == "specs"`, so
    `aw backlog set open <id6>` moved a blocked item out of `blocked` while leaving its gate fields
    behind. `aw backlog check` then reported `backlog.gate-unexpected`, and the only remedy was the
    untooled hand-edit the house rules forbid. `backlog.run_set` cleared correctly, but the
    positional `aw backlog set <status> <selector>` form routes through `status_set` instead, so
    that correct code was unreachable. This is the same class of bug as 21piq-naw33 (the Blocks-Release
    write trapped inside the same specs-only guard).
    """

    def create_blocked_backlog(
        self,
        filename: str,
        id6: str,
        set_id: str,
        gate_kind: str = "artifact",
        gate_ref: str = "path/to/x.md",
    ) -> Path:
        return RecordBuilder(self.repo_root).materialize(
            "backlog",
            id6=id6,
            fields={
                "status": "blocked",
                "set": set_id,
                "priority": "high",
                "work_kind": "bug",
                "summary": "Test blocked backlog item",
                "gate_kind": gate_kind,
                "gate_ref": gate_ref,
            },
            body="",
            destination=f"backlog/blocked/{filename}",
            message="created.",
            overwrite=True,
        )

    def _moved_path(self, id6: str, status: str) -> Path:
        matches = list(
            (self.repo_root / ".aw" / "records" / "backlog" / status).glob(
                f"*{id6}*.md"
            )
        )
        self.assertEqual(
            len(matches), 1, f"expected exactly one {id6} item in {status}/"
        )
        return matches[0]

    def test_backlog_leaving_blocked_clears_gate_fields(self):
        """The exact reported repro: blocked-with-gate -> open must strip both gate fields."""
        self.create_blocked_backlog(
            "20260828-gateclear-01-bk0001-probe.backlog.md", "bk0001", "gateclear"
        )
        rc = cli.main(
            [
                "backlog",
                "set",
                "open",
                "bk0001",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        moved = self._moved_path("bk0001", "open")
        assert_field(moved, "status", "open")
        assert_no_field(moved, "gate_kind")
        assert_no_field(moved, "gate_ref")

    def test_backlog_leaving_blocked_leaves_check_clean(self):
        """The HARM the bug caused: the setter left a record its own checker rejects."""
        self.create_blocked_backlog(
            "20260828-gateclear-01-bk0002-probe.backlog.md", "bk0002", "gateclear"
        )
        rc = cli.main(
            [
                "backlog",
                "set",
                "parked",
                "bk0002",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            check_rc = cli.main(["backlog", "check", "--dir", str(self.repo_root)])
        out = buf.getvalue()
        self.assertNotIn("gate-unexpected", out)
        self.assertEqual(check_rc, 0, f"backlog check was not clean: {out}")

    def test_backlog_staying_blocked_retains_gate_fields(self):
        """ADVERSARIAL: over-eager clearing would strip a gate that is still valid."""
        self.create_blocked_backlog(
            "20260828-gateclear-01-bk0003-probe.backlog.md",
            "bk0003",
            "gateclear",
            gate_kind="decision",
            gate_ref="D42",
        )
        rc = cli.main(
            [
                "backlog",
                "set",
                "blocked",
                "bk0003",
                "--gate-kind",
                "decision",
                "--gate-ref",
                "D42",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        moved = self._moved_path("bk0003", "blocked")
        assert_field(moved, "gate_kind", "decision")
        assert_field(moved, "gate_ref", "D42")

    def test_spec_leaving_deferred_still_clears_gate(self):
        """The pre-existing specs behaviour must survive being generalized."""
        spec = self.create_spec(
            "20260822-sp0001-01-sp0001-test-spec.spec.md",
            "sp0001",
            "specset",
            "deferred",
            gate_kind="decision",
            gate_ref="D7",
        )
        rc = cli.main(
            ["spec", "set", "draft", "sp0001", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        dest_spec = self.repo_root / ".aw" / "records" / "specs" / "draft" / spec.name
        assert_field(dest_spec, "status", "draft")
        assert_no_field(dest_spec, "gate_kind")
        assert_no_field(dest_spec, "gate_ref")

    def test_plan_transition_is_unaffected_by_gate_clearing(self):
        """Plans carry no gate fields; the generalized branch must not touch their metadata."""
        plan = self.create_plan(
            "20260822-gateclear-01-pl0301-test-plan.ipd.md",
            "pl0301",
            "gateclear",
            "draft",
        )
        ctx = artifact_meta.legacy_context(self.repo_root)
        before_fields = dict(artifact_meta.read("pl0301", project_context=ctx).fields)
        before_fields.pop("status", None)
        rc = cli.main(
            ["set", "to-review", "pl0301", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        assert_field(plan, "status", "to-review")
        after_fields = dict(artifact_meta.read("pl0301", project_context=ctx).fields)
        after_fields.pop("status", None)
        self.assertEqual(before_fields, after_fields)


class ApprovalGateTests(StatusSetTestBase):
    """apprvguard Order 01 (90cig-mux28) E-09 / V-05, V-06, V-09: the gate on the approval path itself.

    A bug here fails in one of two directions and BOTH are covered, because neither may be waived:
    too fail-closed blocks every legitimate approval (the non-regression cases below, plus the
    pre-existing `test_custom_message_and_by_human_attestation`), and too fail-open silently permits
    the exact 2026-08-30 accident this gate exists to prevent (the refusal cases).
    """

    REJECT_RECORD = {
        "op": "review",
        "round": 1,
        "review_kind": "gate",
        "verdict": "REJECT - NEEDS REPLAN",
        "observed_day": "2026-08-30",
        "reviewer": "opencode/test",
        "message": "REJECT - NEEDS REPLAN reaffirmed; the approach is unsound.",
    }
    APPROVE_RECORD = {
        "op": "review",
        "round": 1,
        "review_kind": "gate",
        "verdict": "APPROVE WITH REVISIONS APPLIED",
        "readiness": "go-pending-approval",
        "observed_day": "2026-08-30",
        "reviewer": "opencode/test",
        "message": "APPROVE WITH REVISIONS APPLIED; PR-001.",
    }
    BLOCKING_OQ = (
        "\n## Open questions\n\n"
        "### OQ-03: A genuinely undecided blocking question\n\n"
        "- Blocking: yes\n"
        "- Status: open\n"
        "- Owner: maintainer\n"
        "- Resolution or deferral rationale: pending\n"
    )

    def create_reviewed_plan(
        self, id6: str, set_id: str, record: dict | list[dict], extra: str = ""
    ) -> Path:
        """A plan in `reviewed` whose log history carries a real review event."""
        events = list(record) if isinstance(record, list) else [record]
        plan = self.create_plan(
            f"20260830-{set_id}-01-{id6}-gate-probe.ipd.md",
            id6,
            set_id,
            "reviewed",
            readiness=None if record == self.REJECT_RECORD else "go-pending-approval",
            history=events,
            body="## Goal\nTest goal." + extra,
        )
        return plan

    @pytest.mark.core
    def test_rejected_plan_refuses_and_leaves_the_file_unchanged(self):
        plan = self.create_reviewed_plan("rj0001", "gatea", self.REJECT_RECORD)
        before = plan.read_text(encoding="utf-8")
        rc = cli.main(
            ["set", "approved", "rj0001", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 1)
        # UNCHANGED on disk: not merely still `reviewed`, but byte-identical, so no history record
        # and no `- Approval:` line were written either.
        self.assertEqual(plan.read_text(encoding="utf-8"), before)
        assert_no_field(plan, "approval")

    @pytest.mark.core
    def test_refusal_is_not_defeated_by_by_human(self):
        """A human attesting approval cannot overrule the review's own verdict."""
        plan = self.create_reviewed_plan("rj0002", "gateb", self.REJECT_RECORD)
        before = plan.read_text(encoding="utf-8")
        rc = cli.main(
            [
                "set",
                "approved",
                "rj0002",
                "--by-human",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 1)
        self.assertEqual(plan.read_text(encoding="utf-8"), before)

    @pytest.mark.core
    def test_refusal_is_not_defeated_by_allow_open_questions(self):
        """THE override asymmetry: the flag clears QUESTIONS, never a verdict."""
        plan = self.create_reviewed_plan("rj0003", "gatec", self.REJECT_RECORD)
        before = plan.read_text(encoding="utf-8")
        rc = cli.main(
            [
                "set",
                "approved",
                "rj0003",
                "--allow-open-questions",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 1)
        self.assertEqual(plan.read_text(encoding="utf-8"), before)

    @pytest.mark.core
    def test_auto_approved_is_gated_too(self):
        """`ipd_schema.READY_TO_EXECUTE` holds BOTH tokens, so gating only `approved` leaves the
        automated tier ungated AT THE SETTER (90cig-mux28 D3)."""
        plan = self.create_reviewed_plan("rj0004", "gated", self.REJECT_RECORD)
        before = plan.read_text(encoding="utf-8")
        rc = cli.main(
            ["set", "auto-approved", "rj0004", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 1)
        self.assertEqual(plan.read_text(encoding="utf-8"), before)

    def test_batch_with_one_rejected_plan_approves_none(self):
        """The pre-flight loop makes a blanket multi-plan approval refuse WITHOUT partially applying.

        This is the shape of the actual 2026-08-30 incident: one instruction, many plans.
        """
        clean_a = self.create_reviewed_plan("bt0001", "batch", self.APPROVE_RECORD)
        clean_b = self.create_reviewed_plan("bt0002", "batch", self.APPROVE_RECORD)
        rejected = self.create_reviewed_plan("bt0003", "batch", self.REJECT_RECORD)
        befores = {
            p: p.read_text(encoding="utf-8") for p in (clean_a, clean_b, rejected)
        }
        rc = cli.main(
            [
                "set",
                "approved",
                "bt0001",
                "bt0002",
                "bt0003",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 1)
        for path, before in befores.items():
            self.assertEqual(path.read_text(encoding="utf-8"), before, path.name)

    def test_blocking_open_question_refuses_then_the_override_permits_and_is_recorded(
        self,
    ):
        plan = self.create_reviewed_plan(
            "oq0001", "gateoq", self.APPROVE_RECORD, extra=self.BLOCKING_OQ
        )
        before = plan.read_text(encoding="utf-8")

        rc_bare = cli.main(
            ["set", "approved", "oq0001", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc_bare, 1)
        self.assertEqual(plan.read_text(encoding="utf-8"), before)

        # --by-human MUST NOT imply the override (the backlog item is explicit about this).
        rc_human = cli.main(
            [
                "set",
                "approved",
                "oq0001",
                "--by-human",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc_human, 1)
        self.assertEqual(plan.read_text(encoding="utf-8"), before)

        rc_override = cli.main(
            [
                "set",
                "approved",
                "oq0001",
                "--allow-open-questions",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc_override, 0)
        assert_field(plan, "status", "approved")
        # The override is auditable in the ARTIFACT LOG, not only in a shell history.
        hist_events = artifact_meta.history(
            "oq0001", project_context=artifact_meta.legacy_context(self.repo_root)
        )
        self.assertTrue(
            any(
                "allow-open-questions" in (ev.get("overrides") or [])
                for ev in hist_events
            ),
            f"Expected allow-open-questions override in log history, got {hist_events!r}",
        )

    def test_the_override_is_not_recorded_when_it_had_no_effect(self):
        """A flag that changed nothing must not leave a false claim in history."""
        self.create_reviewed_plan("oq0002", "gatenoop", self.APPROVE_RECORD)
        rc = cli.main(
            [
                "set",
                "to-review",
                "oq0002",
                "--allow-open-questions",
                "--message",
                "recheck",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertNotIn(
            "allow-open-questions", _history_text(self.repo_root, "oq0002")
        )

    def test_reviewed_plan_with_an_approving_verdict_still_approves(self):
        """NON-REGRESSION: the gate must not have broken the legitimate approve path."""
        plan = self.create_reviewed_plan("ok0001", "gateok", self.APPROVE_RECORD)
        rc = cli.main(
            [
                "set",
                "approved",
                "ok0001",
                "--by-human",
                "--message",
                "maintainer signoff",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        assert_field(plan, "status", "approved")
        assert_field(plan, "approval", _approval_value(plan))

    def test_plan_with_no_review_at_all_still_approves(self):
        """Review-verdict gate (step a) stays silent on absent review; step (e2) requires --allow-unreviewed."""
        plan = self.create_plan(
            "20260830-gatenorev-01-nr0001-plan.ipd.md", "nr0001", "gatenorev", "draft"
        )
        rc_bare = cli.main(
            ["set", "approved", "nr0001", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc_bare, 2)
        assert_field(plan, "status", "draft")
        rc = cli.main(
            [
                "set",
                "approved",
                "nr0001",
                "--allow-unreviewed",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        assert_field(plan, "status", "approved")

    def test_successor_narrating_a_predecessors_reject_still_approves(self):
        """The measured false-refusal case (F-5): the newest record is `to-review` QUOTING a REJECT."""
        plan = self.create_reviewed_plan(
            "sc0001",
            "gatesucc",
            [
                self.APPROVE_RECORD,
                {
                    "op": "note",
                    "message": (
                        "2026-08-30 to-review (opencode/test): SUPERSEDES `36gaz-nig45`, "
                        "which was REJECT - NEEDS REPLAN twice."
                    ),
                },
            ],
        )
        rc = cli.main(
            ["set", "approved", "sc0001", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        assert_field(plan, "status", "approved")

    def test_spec_blocking_open_question_refuses_on_the_positional_spelling(self):
        """E-07: the POSITIONAL spec spelling routes HERE, so it must be gated here too or the
        spelling itself is the bypass. Caught as a real bypass during validation."""
        spec = self.create_spec(
            "20260830-0001-01-sq0001-gate-probe.spec.md",
            "sq0001",
            "gatespec",
            "reviewed",
        )
        spec.write_text(
            spec.read_text(encoding="utf-8") + self.BLOCKING_OQ, encoding="utf-8"
        )
        before = spec.read_text(encoding="utf-8")
        rc = cli.main(
            [
                "specs",
                "set",
                "approved",
                "sq0001",
                "--by-human",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 1)
        self.assertEqual(spec.read_text(encoding="utf-8"), before)

        rc_override = cli.main(
            [
                "specs",
                "set",
                "approved",
                "sq0001",
                "--by-human",
                "--allow-open-questions",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc_override, 0)
        dest_spec = (
            self.repo_root / ".aw" / "records" / "specs" / "approved" / spec.name
        )
        assert_field(dest_spec, "status", "approved")
        hist_events = artifact_meta.history(
            "sq0001", project_context=artifact_meta.legacy_context(self.repo_root)
        )
        self.assertTrue(
            any(
                "allow-open-questions" in (ev.get("overrides") or [])
                for ev in hist_events
            ),
            f"Expected allow-open-questions override in spec log history, got {hist_events!r}",
        )

    @pytest.mark.core
    def test_refusal_message_names_its_cause(self):
        """A refusal that does not say WHY sends the operator hunting; assert the cause is quoted."""
        self.create_reviewed_plan("rj0005", "gatemsg", self.REJECT_RECORD)
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["set", "approved", "rj0005", "--yes", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc, 1)
        out = buf.getvalue()
        self.assertIn("REJECT - NEEDS REPLAN", out)
        self.assertIn("NO override", out)

    @pytest.mark.core
    def test_agent_mode_emits_the_invalid_transition_rule(self):
        self.create_reviewed_plan("rj0006", "gatejson", self.REJECT_RECORD)
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "set",
                    "approved",
                    "rj0006",
                    "--yes",
                    "--agent",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 1)
        payload = "\n".join(
            line for line in buf.getvalue().splitlines() if line.strip()
        )
        self.assertIn("status.invalid_transition", payload)


class SharedLifecycleRenderingTests(StatusSetTestBase):
    """Spec `40guz-bip54` R10.3, Sections 9.1 / 9.4, criteria A10, A11 and A20 (plan `98doy-rax27` E-02/E-05).

    WHAT THIS PINS THAT NOTHING PINNED BEFORE: measured at authoring, this file contained ZERO
    `38;5;` assertions, so the setter's echo line could have been restyled arbitrarily without a
    single test noticing. The four properties below are the ones the conversion can plausibly break.

    THE `unchanged` CASE IS THE TRAP, and it is the same class of mistake as the index modules'. The
    setter's THIRD `status_256` call renders the literal word `unchanged`, which is a no-op OUTCOME
    and not a lifecycle status: it appears in no spec Section 6 or 7 table and is not a value any
    `- Status:` line can hold. Converting BY CALL SITE rather than BY VALUE would send it to criterion
    A20's unknown path and print `?` for a SUCCESSFUL no-op.
    """

    def _echo(self, argv, *, force_color=True, confirm=True):
        import os
        from unittest.mock import patch as _patch

        buf = io.StringIO()
        env = {"FORCE_COLOR": "1"} if force_color else {}
        tail = (["--yes"] if confirm else []) + ["--dir", str(self.repo_root)]
        with _patch.dict(os.environ, env, clear=False):
            if not force_color:
                os.environ.pop("FORCE_COLOR", None)
            with _patch("sys.stdout", buf):
                rc = cli.main(argv + tail)
        return rc, buf.getvalue()

    def test_status_transition_color_rendering_and_ansi_controls(self):
        self.create_plan("20260822-setalpha-01-aaa111-x.ipd.md", "aaa111", "setalpha")
        _rc, out = self._echo(["set", "to-review", "aaa111"])
        self.assertIn("\033[38;5;39m\u25d4\033[0m", out)
        self.assertIn("\033[38;5;39mto-review\033[0m", out)
        self.assertIn("plan", out)
        for escape in ("\033[1;38;5;33mplan", "\033[38;5;33mplan"):
            self.assertNotIn(escape, out)

        self.create_spec(
            "20260822-setbeta-01-bbb222-x.spec.md",
            "bbb222",
            "setbeta",
            status="implementing",
        )
        (self.repo_root / ".aw" / "records" / "plans" / "executed").mkdir(
            parents=True, exist_ok=True
        )
        ev_plan = self.create_plan(
            "20260822-setbeta-02-ev1234-evidence.ipd.md",
            "ev1234",
            "setbeta",
            status="executed",
            disposition="executed",
        )
        rel_ev = str(ev_plan.relative_to(self.repo_root))
        _rc, set_out = self._echo(
            ["set", "implemented", "bbb222", "--evidence", rel_ev]
        )
        _rc2, find_out = self._echo(["find", "specs", "bbb222"], confirm=False)
        needle = "\033[1;38;5;46mimplemented\033[0m"
        self.assertIn(needle, set_out)
        self.assertIn(needle, find_out)

        self.create_plan(
            "20260822-setgamma-01-ccc333-x.ipd.md",
            "ccc333",
            "setgamma",
            status="approved",
            approval="2026-08-22, recorded: ok",
        )
        _rc, out_unchanged = self._echo(["set", "approved", "ccc333"])
        self.assertIn("\033[1;38;5;245munchanged\033[0m", out_unchanged)
        self.assertNotIn("?", out_unchanged)

        # Color off test
        self.create_plan("20260822-seteps-01-eee555-x.ipd.md", "eee555", "seteps")
        _rc, out_no_color = self._echo(
            ["set", "to-review", "eee555"], force_color=False
        )
        self.assertNotIn("\033", out_no_color)
        self.assertIn("\u25d4", out_no_color)
        self.assertIn("to-review", out_no_color)


class SharedSetidCrossTypeResolutionTests(StatusSetTestBase):
    """setidfix `60kix-cag14` (spec `53kus-woy60` N1/N3/N4): a setid is a SHARED cross-type TOPIC label.

    THE CORPUS SHAPE IS THE MEASURED ONE, NOT A SIMPLIFIED ONE, because the simplified two-type
    version is what let a wrong diagnosis survive review: the fixture below carries one setid on
    plans AND a backlog item AND a research doc, mirroring the real `agentadhere` topic (7 plans +
    1 backlog + 5 research files).

    THE RESEARCH MEMBER IS PRESENT IN THE CORPUS AND DELIBERATELY ABSENT FROM THE RESOLUTION, and
    that is a MEASURED property of HEAD rather than a shortcut in this fixture. Research docs carry
    YAML front matter (`id:`/`status:`/`set:`), while `status_set.read_artifact_record` reads the
    BULLET dialect (`- Set:`), so a research doc's `set_id` parses as None and the setid rules never
    fire for it; a research file matches such a token only by the last-resort FILENAME substring
    rule, which the setid fast path takes precedence over. Measured at HEAD on the real tree:
    `match_selector('agentadhere')` returns 8 records across `['backlog', 'plans']`, while the five
    `agentadhere` research files resolve only as `kind='substring'`. That dialect gap is a separate
    defect owned by approved plan `67raw-bec34` (Set `selfmdialect`); this fixture keeps the research
    member so the shape is the real one and asserts the CURRENT resolution honestly, and it will
    surface (not silently absorb) the change when `67raw-bec34` lands.

    FOUR PROPERTIES ARE PINNED HERE, and nothing pinned any of them before:
      1. scoped SETID resolution narrows to the requested type;
      2. a scoped verb handed a FOREIGN-TYPE PATH refuses (the one case scoped resolution does NOT
         filter, and the only guard on a cross-type write);
      3. the UNTYPED verb reports candidates BY TYPE and writes nothing when one token spans types;
      4. a status VALID FOR SEVERAL matched types gets the same deliberate refusal rather than a
         silent multi-type write.
    """

    SETID = "shartop"

    def _build_shared_topic(self):
        """One setid across plans + backlog + research (the measured `agentadhere` shape)."""
        plan1 = self.create_plan(
            "20260921-shartop-01-sh0001-topic-plan-one.ipd.md",
            "sh0001",
            self.SETID,
            "reviewed",
            readiness="go-pending-approval",
        )
        plan2 = self.create_plan(
            "20260921-shartop-02-sh0002-topic-plan-two.ipd.md",
            "sh0002",
            self.SETID,
            "reviewed",
            readiness="go-pending-approval",
        )
        item = self.create_backlog(
            "20260921-shartop-01-sh0003-topic-item.backlog.md",
            "sh0003",
            self.SETID,
            "open",
        )
        report = self.create_research(
            "20260921-shartop-01-sh0004-topic-report.research-report.md",
            "sh0004",
            self.SETID,
            "active",
        )
        return plan1, plan2, item, report

    def _research_in_corpus(self):
        """The research members the inventory sees, regardless of whether a setid resolves to them."""
        from agent_workflows import status_set

        return [
            r
            for r in status_set.inventory_all_artifacts(
                self.repo_root, scoped_type="research"
            )
            if r.record_type == "research"
        ]

    # ---------------------------------------------------------------------------------- E-01

    def test_scoped_setid_resolution_returns_only_the_scoped_type(self):
        """E-01: scoped SETID resolution narrows to the requested type.

        SCOPE OF THIS PIN, STATED PRECISELY BECAUSE OVER-READING IT CAUSED REAL HARM: this asserts
        the SETID selector kind only. It does NOT prove scoped resolution is type-safe in general.
        The DIRECT-PATH kind is deliberately EXEMPT from the type narrowing (`selectors.resolve`'s
        first precedence rule matches an existing file regardless of the type requested, and the
        record's type is then read off the real path), and that exemption is pinned separately by
        `test_scoped_verb_refuses_a_foreign_type_path_and_writes_nothing`. Reading this test as
        "scoped resolution filters by type" is the over-generalization that produced an instruction
        to delete the `Type mismatch` refusal as dead code; it is not dead.

        Without this test, a change to `match_selector`'s `record_types` narrowing would silently
        reintroduce the original cross-type failure with nothing failing.
        """
        from agent_workflows import status_set

        self._build_shared_topic()
        root = self.repo_root

        unscoped = status_set.match_selector(
            self.SETID,
            status_set.inventory_all_artifacts(root, scoped_type=None),
            root,
            scoped_type=None,
        )
        self.assertEqual(
            sorted({r.record_type for r in unscoped}),
            ["backlog", "plans", "research"],
            "the fixture no longer spans the expected types under D-6 (research now resolves "
            f"via set_id from artifact_meta): {[(r.record_type, r.id6) for r in unscoped]}",
        )
        self.assertTrue(
            any(r.record_type == "research" for r in self._research_in_corpus()),
            "the research member vanished from the CORPUS, so the fixture no longer mirrors the "
            "measured three-type topic shape even though resolution reaches only two types",
        )

        # PASS THE FULL, UNNARROWED INVENTORY ON PURPOSE. Handing in
        # `inventory_all_artifacts(scoped_type="plans")` would pre-filter the candidates and the
        # assertion below would hold even with `match_selector`'s OWN narrowing removed, i.e. the pin
        # would pass vacuously (verified: with the narrowing mutated out, the pre-filtered form still
        # passed). `scoped_type` must be the ONLY thing doing the filtering here.
        scoped = status_set.match_selector(
            self.SETID,
            status_set.inventory_all_artifacts(root, scoped_type=None),
            root,
            scoped_type="plans",
        )
        self.assertEqual(
            sorted({r.record_type for r in scoped}),
            ["plans"],
            "scoped SETID resolution stopped filtering by type, which is the exact defect spec "
            f"`53kus-woy60` N3 requires to stay fixed: {[(r.record_type, r.id6) for r in scoped]}",
        )
        self.assertEqual(
            sorted(r.id6 or "" for r in scoped),
            ["sh0001", "sh0002"],
            "scoped resolution must return the whole within-type Set (IPD `88voj-juv93` E-07), so both "
            "plans and only the plans",
        )

    # ---------------------------------------------------------------------------------- E-02

    @pytest.mark.core
    def test_scoped_verb_refuses_a_foreign_type_path_and_writes_nothing(self):
        """E-02: the `Type mismatch` refusal is LIVE, and this is the test that pins it.

        WHY IT IS REACHABLE at all, given that `match_selector` pre-filters by `scoped_type`: the
        pre-filter narrows which types the RESOLVER is QUERIED for, while the direct-PATH selector
        kind matches an existing file regardless. So `aw specs set <status> <a plan path>` resolves a
        `plans` record under a `specs`-scoped verb, and this refusal is the ONLY thing between it and
        a cross-type write.

        WHAT DELETING THE BRANCH WAS MEASURED TO PERMIT: the same command SUCCEEDING, writing the
        PLAN to `approved` AND appending a forged `- ... approved (aw set, --by-human): ...` line to
        that plan's own history, i.e. a machine-authored human-approval attestation. The whole suite
        was green with the branch removed, which is why this pin exists.
        """
        plan = self.create_plan(
            "20260921-fpath-01-fp0001-foreign-path-plan.ipd.md",
            "fp0001",
            "fpath",
            "reviewed",
        )
        before = plan.read_text(encoding="utf-8")

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "specs",
                    "set",
                    "approved",
                    str(plan),
                    "--yes",
                    "--by-human",
                    "--message",
                    "cross-type write attempt",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(
            rc,
            2,
            "a type-scoped verb handed a FOREIGN-TYPE path must refuse at exit 2. If this now "
            "exits 0, the `Type mismatch` guard in `run_set_command` was removed and a cross-type "
            f"write is possible: {buf.getvalue()!r}",
        )
        self.assertIn("Type mismatch", buf.getvalue())
        self.assertEqual(
            plan.read_text(encoding="utf-8"),
            before,
            "the plan was MODIFIED by a `specs`-scoped verb. That is the cross-type write plus "
            "forged `--by-human` attestation this guard exists to prevent.",
        )
        self.assertNotIn("--by-human", plan.read_text(encoding="utf-8"))

    # ---------------------------------------------------------------------------------- E-03

    @pytest.mark.core
    def test_untyped_setter_reports_candidates_by_type_instead_of_a_foreign_vocabulary(
        self,
    ):
        """E-03: the untyped verb reports per-type candidates rather than dying on a foreign type.

        BEFORE (measured): `aw set approved <shared setid>` reached the per-record
        `validate_transition_allowed` loop and failed on whichever artifact's vocabulary rejected the
        status, printing `Status 'approved' is not valid for backlog (valid: [...])` when the
        operator plainly meant the plan Set. Spec `53kus-woy60` N4 requires reporting the candidates BY
        TYPE with a way to disambiguate, and forbids guessing.

        The recommended command must be the SHIPPED leading-type-token spelling, not a new flag.
        """
        plan1, plan2, item, report = self._build_shared_topic()
        snapshot = {
            p: p.read_text(encoding="utf-8") for p in (plan1, plan2, item, report)
        }

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "set",
                    "approved",
                    self.SETID,
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        out = buf.getvalue()
        self.assertEqual(rc, 2, f"the untyped multi-type case must refuse: {out!r}")
        self.assertNotIn(
            "is not valid for backlog",
            out,
            "the untyped setter still reports a FOREIGN type's status vocabulary, which is the "
            f"measured defect: {out!r}",
        )
        # Only the types the setid actually RESOLVES to are reported; research is in the corpus but
        # not in the resolution at HEAD (the `67raw-bec34` dialect gap documented on this class).
        for rtype in ("backlog", "plans"):
            self.assertIn(
                f"aw set {rtype} approved {self.SETID}",
                out,
                f"the report must print a runnable disambiguating command for {rtype}: {out!r}",
            )
        self.assertIn("2 artifact(s)", out, f"per-type counts are missing: {out!r}")
        for p, text in snapshot.items():
            self.assertEqual(
                p.read_text(encoding="utf-8"),
                text,
                f"a refusal wrote to {p.name}; the refusal must precede every change",
            )

    def test_the_printed_disambiguating_command_resolves_within_one_type(self):
        """E-03: the command the refusal prints must actually work (and needs no new flag)."""
        plan1, plan2, item, report = self._build_shared_topic()
        rc = cli.main(
            [
                "set",
                "plans",
                "approved",
                self.SETID,
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        assert_field(plan1, "status", "approved")
        assert_field(plan2, "status", "approved")
        assert_field(item, "status", "open")
        self.assertIn("status: active", report.read_text(encoding="utf-8"))

    # ---------------------------------------------------------------------------------- E-04

    @pytest.mark.core
    def test_a_status_valid_for_two_matched_types_refuses_instead_of_writing_both(self):
        """E-04: the multi-type-VALID case, which is the WIDER hole and was silent before.

        MEASURED BEFORE: 15 statuses in `TYPE_STATUSES` are valid for two or more types, and
        `aw set to-review <a setid shared by a plan and a spec> --yes` transitioned BOTH at exit 0,
        printing `plan ... draft -> to-review` and `spec ... draft -> to-review`. There is no
        vocabulary error to stop on in this case, so it was an unannounced cross-type write, which
        N4 forbids ("MUST NOT guess").

        The chosen outcome is REFUSE-AND-REQUIRE-A-TYPE, sharing E-03's one code path. Confirmation
        was the rejected alternative: plan `59maw-rop82` (Set `setterguard`, carrying backlog `11juh-pew18`)
        owns confirmation-before-write for every setter, and implementing it here too would be a
        second implementation of that fix.
        """
        plan = self.create_plan(
            "20260921-bothok-01-bo0001-both-plan.ipd.md", "bo0001", "bothok", "draft"
        )
        spec = self.create_spec(
            "20260921-bothok-01-bo0002-both-spec.spec.md", "bo0002", "bothok", "draft"
        )

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["set", "to-review", "bothok", "--yes", "--dir", str(self.repo_root)]
            )
        out = buf.getvalue()
        self.assertEqual(
            rc,
            2,
            "a status valid for BOTH matched types silently wrote both, which is the wider hole "
            f"E-04 exists to close: {out!r}",
        )
        self.assertIn("aw set plans to-review bothok", out)
        self.assertIn("aw set specs to-review bothok", out)
        assert_field(plan, "status", "draft")
        assert_field(spec, "status", "draft")

    def test_within_type_setid_fanout_still_acts_on_the_whole_set(self):
        """E-04 boundary: only CROSS-type fan-out is refused; within-type fan-out is deliberate.

        IPD `88voj-juv93` E-07 made a bare setid transition a whole Set with no `--force`. Conflating that
        with the cross-type case would break every bulk Set transition, so it is pinned here.
        """
        plan1 = self.create_plan(
            "20260921-onlyplans-01-op0001-a.ipd.md", "op0001", "onlyplans", "draft"
        )
        plan2 = self.create_plan(
            "20260921-onlyplans-02-op0002-b.ipd.md", "op0002", "onlyplans", "draft"
        )
        rc = cli.main(
            ["set", "to-review", "onlyplans", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        assert_field(plan1, "status", "to-review")
        assert_field(plan2, "status", "to-review")


class MatchSelectorNarrowingGuardsTests(StatusSetTestBase):
    """IPD `81kin-puf33`: Pin the two independent type-narrowing sites in `status_set.match_selector`.

    The fast-path filter guards `id6` and `setid` (which return early and never reach the resolver).
    The resolver narrowing guards `status`, `stem`, and `substring` (which the fast path cannot see).
    Neither site is redundant.
    """

    SETID = "shartop"
    SHARED_SUBSTRING = "sharedneedle"

    def _build_multi_type_corpus(self):
        """Build a corpus spanning plans, backlog, and research sharing tokens across selector kinds."""
        plan = self.create_plan(
            f"20260929-{self.SETID}-01-sh0001-{self.SHARED_SUBSTRING}-plan.ipd.md",
            "sh0001",
            self.SETID,
            status="open",
        )
        item = self.create_backlog(
            f"20260929-{self.SETID}-01-sh0002-{self.SHARED_SUBSTRING}-item.backlog.md",
            "sh0002",
            self.SETID,
            status="open",
        )
        report = self.create_research(
            f"20260929-{self.SETID}-01-sh0003-report.research-report.md",
            "sh0003",
            self.SETID,
            status="active",
        )
        return plan, item, report

    def _research_in_corpus(self):
        from agent_workflows import status_set

        return [
            r
            for r in status_set.inventory_all_artifacts(
                self.repo_root, scoped_type="research"
            )
            if r.record_type == "research"
        ]

    # ---------------------------------------------------------------------------------- E-02

    def test_scoped_status_resolution_narrows_to_scoped_type(self):
        """E-02: Scoped STATUS resolution narrows to the requested type.

        Pins the resolver-narrowing site for the `status` selector kind.
        Passes the full, unnarrowed inventory so `scoped_type` is the sole narrowing authority.
        Asserts on returned record types, and confirms foreign-type members exist in the corpus.
        """
        from agent_workflows import status_set

        self._build_multi_type_corpus()
        root = self.repo_root
        all_records = status_set.inventory_all_artifacts(root, scoped_type=None)

        self.assertTrue(
            any(r.record_type == "backlog" for r in all_records),
            "foreign-type backlog item missing from inventory fixture",
        )
        self.assertTrue(
            any(r.record_type == "research" for r in self._research_in_corpus()),
            "foreign-type research doc missing from inventory fixture",
        )

        unscoped = status_set.match_selector(
            "open",
            all_records,
            root,
            scoped_type=None,
        )
        self.assertEqual(
            sorted({r.record_type for r in unscoped}),
            ["backlog", "plans"],
            "unscoped status resolution must span both backlog and plans",
        )

        scoped = status_set.match_selector(
            "open",
            all_records,
            root,
            scoped_type="plans",
        )
        self.assertEqual(
            sorted({r.record_type for r in scoped}),
            ["plans"],
            f"scoped STATUS resolution failed to narrow to plans: {[(r.record_type, r.id6) for r in scoped]}",
        )

    # ---------------------------------------------------------------------------------- E-03

    def test_scoped_stem_resolution_refuses_foreign_type(self):
        """E-03: Scoped STEM resolution refuses foreign-type artifact stem.

        Pins the resolver-narrowing site for the exact filename `stem` selector kind.
        Passes the full, unnarrowed inventory and keys assertion on type.
        """
        from agent_workflows import status_set

        _, item, _ = self._build_multi_type_corpus()
        root = self.repo_root
        all_records = status_set.inventory_all_artifacts(root, scoped_type=None)

        # Exact filename stem of the foreign backlog item (without .md)
        foreign_stem = item.name[:-3] if item.name.endswith(".md") else item.name

        unscoped = status_set.match_selector(
            foreign_stem,
            all_records,
            root,
            scoped_type=None,
        )
        self.assertEqual(
            sorted({r.record_type for r in unscoped}),
            ["backlog"],
            f"unscoped stem resolution must find the backlog item: {[(r.record_type, r.id6) for r in unscoped]}",
        )

        scoped = status_set.match_selector(
            foreign_stem,
            all_records,
            root,
            scoped_type="plans",
        )
        self.assertEqual(
            sorted({r.record_type for r in scoped}),
            [],
            f"scoped STEM resolution must return no records for foreign stem: {[(r.record_type, r.id6) for r in scoped]}",
        )

    def test_scoped_substring_resolution_narrows_to_scoped_type(self):
        """E-03: Scoped SUBSTRING resolution narrows to the requested type.

        Pins the resolver-narrowing site for the filename `substring` selector kind.
        Passes the full, unnarrowed inventory and keys assertion on type.
        """
        from agent_workflows import status_set

        self._build_multi_type_corpus()
        root = self.repo_root
        all_records = status_set.inventory_all_artifacts(root, scoped_type=None)

        unscoped = status_set.match_selector(
            self.SHARED_SUBSTRING,
            all_records,
            root,
            scoped_type=None,
        )
        self.assertEqual(
            sorted({r.record_type for r in unscoped}),
            ["backlog", "plans"],
            f"unscoped substring resolution must span backlog and plans: {[(r.record_type, r.id6) for r in unscoped]}",
        )

        scoped = status_set.match_selector(
            self.SHARED_SUBSTRING,
            all_records,
            root,
            scoped_type="plans",
        )
        self.assertEqual(
            sorted({r.record_type for r in scoped}),
            ["plans"],
            f"scoped SUBSTRING resolution failed to narrow to plans: {[(r.record_type, r.id6) for r in scoped]}",
        )

    # ---------------------------------------------------------------------------------- E-04

    @pytest.mark.core
    def test_scoped_foreign_type_id6_returns_no_match(self):
        """E-04: Foreign-type ID6 returns empty under scoped resolution.

        An id6 test alone cannot isolate the fast-path site because a foreign-type id6 fails
        under BOTH killFAST and killRESOLVER (the fast path's early return stops the resolver
        being consulted; removing either allows the foreign record through).

        The companion setid test `test_scoped_setid_companion_isolates_fast_path` isolates
        killFAST (it fails killFAST while surviving killRESOLVER).
        """
        from agent_workflows import status_set

        self._build_multi_type_corpus()
        root = self.repo_root
        all_records = status_set.inventory_all_artifacts(root, scoped_type=None)

        # "sh0002" is a backlog item in the unnarrowed inventory
        scoped_id6 = status_set.match_selector(
            "sh0002",
            all_records,
            root,
            scoped_type="plans",
        )
        self.assertEqual(
            sorted({r.record_type for r in scoped_id6}),
            [],
            f"scoped ID6 resolution for foreign type must return empty: {[(r.record_type, r.id6) for r in scoped_id6]}",
        )

    @pytest.mark.core
    def test_scoped_setid_companion_isolates_fast_path(self):
        """E-04: Companion SETID assertion isolates the fast-path site.

        Over the same unnarrowed inventory, a shared setid ("shartop") fails killFAST
        and PASSES killRESOLVER, distinguishing the fast-path filter from the resolver branch.
        """
        from agent_workflows import status_set

        self._build_multi_type_corpus()
        root = self.repo_root
        all_records = status_set.inventory_all_artifacts(root, scoped_type=None)

        scoped_setid = status_set.match_selector(
            self.SETID,
            all_records,
            root,
            scoped_type="plans",
        )
        self.assertEqual(
            sorted({r.record_type for r in scoped_setid}),
            ["plans"],
            f"scoped SETID resolution must return only plans: {[(r.record_type, r.id6) for r in scoped_setid]}",
        )


class FlaglessConfirmationRefusalTests(StatusSetTestBase):
    """Interactive human callers apply status changes directly; confirmation refusal (--yes) is for machine/agent callers.

    A flagless call modifies the artifacts on disk directly and then offers to commit.
    Interactive callers without --yes/-y are prompted by offer_commit; passing --yes/-y
    serves as assume_yes for the commit prompt. Machine callers (--agent/--json) require
    --yes before executing file mutations.
    """

    def _two_plan_set(self, id_prefix: str = "gd") -> tuple[Path, Path]:
        a = self.create_plan(
            f"20260910-guardset-01-{id_prefix}0001-a.ipd.md",
            f"{id_prefix}0001",
            "guardset",
            "reviewed",
            readiness="go-pending-approval",
        )
        b = self.create_plan(
            f"20260910-guardset-02-{id_prefix}0002-b.ipd.md",
            f"{id_prefix}0002",
            "guardset",
            "reviewed",
            readiness="go-pending-approval",
        )
        return a, b

    def test_flagless_call_applies_status_directly(self):
        a, b = self._two_plan_set()
        rc = cli.main(
            ["ipd", "set", "approved", "guardset", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        assert_field(a, "status", "approved")
        assert_field(b, "status", "approved")

    def test_flagless_dry_run_previews_without_writing(self):
        a, b = self._two_plan_set()
        before_a, before_b = (
            a.read_text(encoding="utf-8"),
            b.read_text(encoding="utf-8"),
        )
        rc_dry = cli.main(
            [
                "ipd",
                "set",
                "approved",
                "guardset",
                "--dry-run",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc_dry, 0)
        self.assertEqual(a.read_text(encoding="utf-8"), before_a)
        self.assertEqual(b.read_text(encoding="utf-8"), before_b)

    def test_flagless_with_yes_applies_status_and_auto_commits(self):
        a, b = self._two_plan_set()
        rc_yes = cli.main(
            [
                "ipd",
                "set",
                "approved",
                "guardset",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc_yes, 0)
        assert_field(a, "status", "approved")
        assert_field(b, "status", "approved")

    def test_agent_and_json_modes_require_yes_confirmation(self):
        a, b = self._two_plan_set()
        before_a, before_b = (
            a.read_text(encoding="utf-8"),
            b.read_text(encoding="utf-8"),
        )
        # Agent mode without --yes refuses
        piped = io.StringIO()
        with patch("sys.stdout", piped):
            rc_agent = cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "guardset",
                    "--agent",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc_agent, 2)
        self.assertEqual(a.read_text(encoding="utf-8"), before_a)
        self.assertEqual(b.read_text(encoding="utf-8"), before_b)

        # JSON mode without --yes refuses
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc_json = cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "guardset",
                    "--json",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc_json, 2)
        self.assertEqual(a.read_text(encoding="utf-8"), before_a)
        self.assertEqual(b.read_text(encoding="utf-8"), before_b)

    def test_interactive_commit_prompt_behavior(self):
        a, b = self._two_plan_set()
        with (
            patch(
                "agent_workflows.git_commit_helper._is_interactive", return_value=True
            ),
            patch(
                "agent_workflows.git_commit_helper._prompt", return_value=False
            ) as mock_prompt,
        ):
            rc = cli.main(
                ["ipd", "set", "approved", "guardset", "--dir", str(self.repo_root)]
            )
            self.assertEqual(rc, 0)
            mock_prompt.assert_called_once()

        c, d = self._two_plan_set(id_prefix="ge")
        with (
            patch(
                "agent_workflows.git_commit_helper._is_interactive", return_value=True
            ),
            patch("agent_workflows.git_commit_helper._prompt") as mock_prompt,
        ):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "guardset",
                    "-y",
                    "--dir",
                    str(self.repo_root),
                ]
            )
            self.assertEqual(rc, 0)
            mock_prompt.assert_not_called()


class TerminalReopenRefusalTests(StatusSetTestBase):
    """setterguard `59maw-rop82` E-05: a plan may not be walked BACKWARDS out of a terminal disposition."""

    def test_terminal_plan_reopen_is_refused_across_spellings_and_states(self):
        plan = self.create_plan(
            "20260910-reopen-01-rp0001-done.ipd.md",
            "rp0001",
            "reopen",
            "executed",
            disposition="executed",
        )
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "rp0001",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 2)
        self.assertEqual(plan.parent.name, "executed")
        self.assertIn("rp0001", buf.getvalue())
        self.assertIn("--allow-terminal-reopen", buf.getvalue())

        for id6, status, disp in (
            ("rp0003", "EXECUTED", "executed"),
            ("rp0007", "DONE", "executed"),
        ):
            self.create_plan(
                f"20260910-reopen-03-{id6}.ipd.md",
                id6,
                "reopen",
                status,
                disposition=disp,
            )
            rc_case = cli.main(
                ["ipd", "set", "approved", id6, "--yes", "--dir", str(self.repo_root)]
            )
            self.assertEqual(rc_case, 2)

        (self.repo_root / ".aw" / "records" / "plans" / "superseded").mkdir(
            parents=True, exist_ok=True
        )
        self.create_plan(
            "20260910-reopen-04-rp0004-retired.ipd.md",
            "rp0004",
            "reopen4",
            "superseded",
            disposition="superseded",
        )
        rc_sup = cli.main(
            ["ipd", "set", "draft", "rp0004", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc_sup, 2)

    def test_the_override_performs_it_and_records_itself_in_the_history(self):
        """The escape hatch exists (OQ-01) and is AUDITABLE IN THE FILE, not only in a shell history."""
        plan = self.create_plan(
            "20260910-reopen-05-rp0005-mistake.ipd.md",
            "rp0005",
            "reopen5",
            "executed",
            disposition="executed",
            readiness="go-pending-approval",
        )
        rc = cli.main(
            [
                "ipd",
                "set",
                "approved",
                "rp0005",
                "--yes",
                "--allow-terminal-reopen",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0)
        moved = self.repo_root / ".aw" / "records" / "plans" / "pending" / plan.name
        assert_field(moved, "status", "approved")
        hist_events = artifact_meta.history(
            "rp0005", project_context=artifact_meta.legacy_context(self.repo_root)
        )
        self.assertTrue(
            any(
                "allow-terminal-reopen" in (ev.get("overrides") or [])
                for ev in hist_events
            ),
            f"Expected allow-terminal-reopen override in log history, got {hist_events!r}",
        )

    # ---------------------------------------------------------------------------------
    # THE MUST-STILL-WORK HALF. This guard is the one most likely to OVER-refuse, and an
    # over-broad version would have blocked the very cleanup that discovered the bug,
    # which performed three retirements.
    # ---------------------------------------------------------------------------------

    def test_a_nonterminal_plan_still_advances(self):
        plan = self.create_plan(
            "20260910-fwd-01-fw0001-a.ipd.md",
            "fw0001",
            "fwd",
            "to-review",
            readiness="go-pending-approval",
        )
        self.assertEqual(
            cli.main(
                [
                    "ipd",
                    "set",
                    "reviewed",
                    "fw0001",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            ),
            0,
        )
        assert_field(plan, "status", "reviewed")
        self.assertEqual(
            cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "fw0001",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            ),
            0,
        )
        assert_field(plan, "status", "approved")

    def test_retirement_into_a_terminal_state_still_works(self):
        """`reviewed -> superseded` is terminal but FORWARD, so it must remain allowed."""
        self.create_plan(
            "20260910-fwd-02-fw0002-retire.ipd.md", "fw0002", "fwd2", "reviewed"
        )
        rc = cli.main(
            [
                "ipd",
                "set",
                "superseded",
                "fw0002",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0, "retirement must NOT be refused by the reopen guard")
        retired = (
            self.repo_root
            / ".aw"
            / "records"
            / "plans"
            / "superseded"
            / "20260910-fwd-02-fw0002-retire.ipd.md"
        )
        self.assertTrue(retired.is_file())
        assert_field(retired, "status", "superseded")

    def test_a_spec_transition_the_spec_table_permits_is_untouched(self):
        """SPECS ARE OUT OF SCOPE BY CONSTRUCTION, and that is required rather than incidental.

        `attention_contract.SPEC_TRANSITIONS` legitimately permits `superseded -> draft`, which the
        PLAN vocabulary would call backwards. E-02 keys on `record_type == "plans"`; this pins that so
        a later widening to "all types" cannot quietly break the shipped spec lifecycle.
        """
        spec = self.create_spec(
            "20260910-specok-01-sp0009-a.spec.md", "sp0009", "specok", "superseded"
        )
        rc = cli.main(
            ["specs", "set", "draft", "sp0009", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0, "a permitted spec transition must not be refused")
        dest_spec = self.repo_root / ".aw" / "records" / "specs" / "draft" / spec.name
        assert_field(dest_spec, "status", "draft")

    def test_a_non_plan_artifact_transition_is_unaffected(self):
        """A PROMPT shares the `executed` token with plans and must NOT inherit the plan guard.

        This is why E-02 keys on the NORMALIZED target of a `plans` record rather than on the status
        token alone: `executed`/`done` are spellings prompts use too, and a token-keyed guard would
        have frozen every prompt in `executed/`. Exercises both the untyped `aw set prompts` and the
        typed `aw prompts set` spellings.
        """
        prompt = self.create_prompt(
            "20260910-pr-01-pm0001-a.prompt.md",
            "pm0001",
            "prset",
            "executed",
            disposition="executed",
        )
        # 1. Untyped spelling
        rc = cli.main(
            [
                "set",
                "prompts",
                "pending",
                "pm0001",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(rc, 0, "prompts are not governed by the plan terminal guard")
        moved = self.repo_root / ".aw" / "records" / "prompts" / "pending" / prompt.name
        self.assertTrue(moved.exists())

        # 2. Typed spelling on a second prompt
        prompt2 = self.create_prompt(
            "20260910-pr-02-pm0002-b.prompt.md",
            "pm0002",
            "prset",
            "executed",
            disposition="executed",
        )
        rc2 = cli.main(
            [
                "prompts",
                "set",
                "pending",
                "pm0002",
                "--yes",
                "--dir",
                str(self.repo_root),
            ]
        )
        self.assertEqual(
            rc2, 0, "prompts set is live and not governed by the plan terminal guard"
        )
        moved2 = (
            self.repo_root / ".aw" / "records" / "prompts" / "pending" / prompt2.name
        )
        self.assertTrue(moved2.exists())


class SameStatusMessageIsRecordedTests(StatusSetTestBase):
    """A DELIBERATE `--message` is recorded even when the status does not move (bug `35pum-duq59`, E-01).

    THE DEFECT, measured before the fix: `apply_status_change` returned early when neither the content
    nor the path changed, and that return sat BEFORE the history write, so
    `aw set <current-status> <artifact> -m "<reasoning>"` discarded the message and exited 0. Roughly
    2000 characters of recorded reasoning were lost that way on this repository, noticed only because
    `git status` showed no modification. Nothing else caught it: `status_set` writes nothing to the
    history sidecar, so the note had no second home.

    THE DEDUP HALF IS EQUALLY LOAD-BEARING and is why `test_the_same_message_repeated_records_once`
    exists. Keying the write on message PRESENCE alone makes an idempotent re-assertion append a
    duplicate every run, which is the trap `35pum-duq59` itself warned about: measured at review, three
    identical calls produced three identical records, and both runners call `set_plan_approved` with a
    hardcoded constant message from two sites each, so it is a live path rather than a hypothetical.
    """

    def _history_records(self, path: Path):
        id6 = artifact_meta.read_mirror_id6(path.read_text(encoding="utf-8"))
        assert id6 is not None
        ctx = artifact_meta.legacy_context(self.repo_root)
        # Return newest-first message strings for compatibility with the assertions below.
        events = artifact_meta.history(id6, project_context=ctx)
        return [str(ev.get("message") or "") for ev in reversed(events)]

    def test_same_status_message_recording_and_deduplication(self):
        plan = self.create_plan(
            "20260822-testset-01-ms0001-test-plan.ipd.md",
            "ms0001",
            "testset",
            "reviewed",
        )
        before_records = len(self._history_records(plan))
        before_text = plan.read_text(encoding="utf-8")

        # No message is a no-op
        rc_noop = cli.main(
            ["set", "reviewed", "ms0001", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc_noop, 0)
        self.assertEqual(plan.read_text(encoding="utf-8"), before_text)

        # Three identical calls record exactly one note
        for _ in range(3):
            cli.main(
                [
                    "set",
                    "reviewed",
                    "ms0001",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                    "-m",
                    "identical note",
                ]
            )
        records_after_repeat = self._history_records(plan)
        self.assertEqual(len(records_after_repeat), before_records + 1)
        self.assertIn("identical note", records_after_repeat[0])

        # New message is recorded
        cli.main(
            [
                "set",
                "reviewed",
                "ms0001",
                "--yes",
                "--dir",
                str(self.repo_root),
                "-m",
                "second note",
            ]
        )
        records_after_new = self._history_records(plan)
        self.assertEqual(len(records_after_new), before_records + 2)
        self.assertIn("second note", records_after_new[0])

        # Pure predicate test on legacy inline `## Workflow history` text
        from agent_workflows import status_set as ss

        text = (
            "# IPD: x\n\n"
            "- Id: ab12cd\n"
            "- Status: reviewed\n\n"
            "## Workflow history\n\n"
            "- 2026-09-22 same-status (aw set): identical note\n"
            "- 2026-09-01 draft (aw set): created.\n\n"
            "## Goal\n"
        )
        self.assertTrue(
            ss.same_status_message_is_duplicate(
                text, status="same-status", date="2026-09-22", message="identical note"
            )
        )
        self.assertTrue(
            ss.same_status_message_is_duplicate(
                text, status="reviewed", date="2026-09-22", message="identical note"
            )
        )
        self.assertFalse(
            ss.same_status_message_is_duplicate(
                text, status="reviewed", date="2026-09-22", message="a new note"
            )
        )
        self.assertFalse(
            ss.same_status_message_is_duplicate(
                text, status="reviewed", date="2026-09-23", message="identical note"
            )
        )
        self.assertFalse(
            ss.same_status_message_is_duplicate(
                text, status="draft", date="2026-09-01", message="created."
            )
        )
        self.assertFalse(
            ss.same_status_message_is_duplicate(
                "# IPD: x\n", status="reviewed", date="2026-09-22", message="m"
            )
        )


@pytest.mark.core
class ResearchStatusSetTests(StatusSetTestBase):
    def test_set_done_refuses_for_research(self):
        report = self.create_research(
            "20260924-rs0001-01-rs0001-test-report.research-report.md",
            "rs0001",
            "rsset",
            status="active",
        )
        before = report.read_text(encoding="utf-8")
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["set", "done", "rs0001", "--yes", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc, 1)
        self.assertEqual(report.read_text(encoding="utf-8"), before)
        self.assertIn("Status 'done' is not valid for research", buf.getvalue())

    def test_set_active_writes_status_for_report(self):
        report = self.create_research(
            "20260924-rs0002-01-rs0002-test-report.research-report.md",
            "rs0002",
            "rsset",
            status="todo",
            disposition="",
        )
        rc = cli.main(
            ["set", "active", "rs0002", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        self.assertIn("status: active", report.read_text(encoding="utf-8"))

    def test_set_reference_refuses_naming_research_promote(self):
        self.create_research(
            "20260924-rs0003-01-rs0003-test-report.research-report.md",
            "rs0003",
            "rsset",
            status="active",
        )
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["set", "reference", "rs0003", "--yes", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc, 1)
        self.assertIn(
            "Setting research status to 'reference' is not supported via aw set; use 'aw research promote rs0003 --to reference' instead.",
            buf.getvalue(),
        )

    def test_set_hot_status_on_prompt_refuses(self):
        self.create_research(
            "20260924-rs0004-00-rs0004-test-prompt.research-prompt.md",
            "rs0004",
            "rsset",
            status=None,
            kind="research-prompt",
            disposition="",
        )
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["set", "active", "rs0004", "--yes", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc, 1)
        self.assertIn(
            "a research-prompt carries no hot status; its pipeline position is derived",
            buf.getvalue(),
        )

    def test_set_intake_alias_writes_todo_for_report(self):
        report = self.create_research(
            "20260924-rs0005-01-rs0005-test-report.research-report.md",
            "rs0005",
            "rsset",
            status="active",
            disposition="",
        )
        rc = cli.main(
            ["set", "intake", "rs0005", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        content = report.read_text(encoding="utf-8")
        self.assertIn("status: todo", content)
        self.assertNotIn("status: intake", content)

    def test_set_hot_status_on_cold_sharded_report_refuses(self):
        # Cold-sharded in reference/
        report_ref = self.create_research(
            "20260924-rs0006-01-rs0006-test-report.research-report.md",
            "rs0006",
            "rsset",
            status="reference",
            disposition="reference/202609",
        )
        before_ref = report_ref.read_text(encoding="utf-8")
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["set", "active", "rs0006", "--yes", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc, 1)
        self.assertEqual(report_ref.read_text(encoding="utf-8"), before_ref)
        self.assertIn(
            "Setting research status to 'active' is not supported via aw set; use 'aw research promote rs0006 --to active' instead.",
            buf.getvalue(),
        )

        # Cold-sharded in archive/
        report_arc = self.create_research(
            "20260924-rs0008-01-rs0008-test-report.research-report.md",
            "rs0008",
            "rsset",
            status="archive",
            disposition="archive/202609",
        )
        before_arc = report_arc.read_text(encoding="utf-8")
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                ["set", "todo", "rs0008", "--yes", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc, 1)
        self.assertEqual(report_arc.read_text(encoding="utf-8"), before_arc)
        self.assertIn(
            "Setting research status to 'todo' is not supported via aw set; use 'aw research promote rs0008 --to todo' instead.",
            buf.getvalue(),
        )

    def test_set_hot_status_on_hot_root_report_accepted(self):
        report = self.create_research(
            "20260924-rs0007-01-rs0007-test-report.research-report.md",
            "rs0007",
            "rsset",
            status="todo",
            disposition="",
        )
        rc = cli.main(
            ["set", "active", "rs0007", "--yes", "--dir", str(self.repo_root)]
        )
        self.assertEqual(rc, 0)
        self.assertIn("status: active", report.read_text(encoding="utf-8"))


class UntooledStatusRemediationTests(unittest.TestCase):
    """Outcome tests for check.status-untooled remediation via aw set (IPD 35jot-wiq94 E-02)."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="aw_test_untooled_")
        self.repo_root = Path(self.temp_dir)
        support.init_repo(self.repo_root)
        (self.repo_root / ".aw" / "records" / "plans" / "pending").mkdir(
            parents=True, exist_ok=True
        )
        (self.repo_root / ".aw" / "records" / "plans" / "executed").mkdir(
            parents=True, exist_ok=True
        )
        (self.repo_root / ".aw" / "records" / "plans" / "not-executed").mkdir(
            parents=True, exist_ok=True
        )

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _create_committed_plan(
        self,
        id6: str = "ut0001",
        status: str = "to-review",
        filename: str | None = None,
    ) -> Path:
        if filename is None:
            filename = f"20260927-untooled-01-{id6}-test-plan.ipd.md"
        plan_path = RecordBuilder(self.repo_root).materialize(
            "ipd",
            id6=id6,
            fields={
                "status": status,
                "plan_role": "child",
                "title": f"Test Untooled Plan {id6}",
                "author": "tester",
                "set": "untooled",
                "order": 1,
                "scope_paths": "agent_workflows/demo.py",
                "item_dependencies": "none",
                "priority": "medium",
                "work_kind": "chore",
                "highest_e_allocated": "01",
            },
            body=f"# IPD: Test Untooled Plan {id6}\n\n## Goal\nTest goal.\n",
            destination=f"plans/pending/{filename}",
            message="initial.",
            overwrite=True,
        )
        log_path = self.repo_root / ".aw" / "records" / "meta" / f"{id6}.jsonl"
        support.git(self.repo_root, "add", str(plan_path), str(log_path))
        support.git(self.repo_root, "commit", "-m", f"add plan {id6}")
        return plan_path

    def _history_tokens(self, path: Path, repo_root: Path | None = None) -> list[str]:
        root = repo_root if repo_root is not None else self.repo_root
        id6 = artifact_meta.read_mirror_id6(path.read_text(encoding="utf-8"))
        assert id6 is not None
        ctx = artifact_meta.legacy_context(root)
        events = artifact_meta.history(id6, project_context=ctx)
        tokens: list[str] = []
        for ev in reversed(events):
            op = ev.get("op")
            if op == "transition":
                tokens.append(str(ev.get("to") or "").lower())
            elif op == "note":
                tokens.append("same-status")
            elif op == "create":
                tokens.append(str((ev.get("fields") or {}).get("status") or "").lower())
        return tokens

    def _newest_history_token(
        self, path: Path, repo_root: Path | None = None
    ) -> str | None:
        tokens = self._history_tokens(path, repo_root=repo_root)
        return tokens[0] if tokens else None

    def _hand_edit_mirror_status(self, plan_path: Path, new_status: str) -> None:
        raw = plan_path.read_text(encoding="utf-8")
        lines = raw.splitlines(keepends=True)
        replaced = False
        for idx, line in enumerate(lines):
            if line.startswith("status:"):
                lines[idx] = f"status: {new_status}\n"
                replaced = True
                break
        self.assertTrue(replaced, f"no status: mirror line in {plan_path}")
        plan_path.write_text("".join(lines), encoding="utf-8")

    def test_untooled_hand_edit_cleared_by_setter(self):
        """Case (a): hand-edit to-review -> reviewed, finding fires, aw set clears it and writes reviewed token."""
        plan_path = self._create_committed_plan("ut0001", status="to-review")
        self._hand_edit_mirror_status(plan_path, "reviewed")
        support.git(self.repo_root, "add", str(plan_path))

        drift = check_engine.check_status_untooled(self.repo_root)
        self.assertEqual([d.rule for d in drift], ["check.status-untooled"])

        res = support.run_cli_inproc(
            "set", "reviewed", "ut0001", "--yes", "--no-commit", cwd=self.repo_root
        )
        self.assertEqual(res.returncode, 0)
        support.git(self.repo_root, "add", "-A")

        drift_after = check_engine.check_status_untooled(self.repo_root)
        self.assertEqual(drift_after, [])
        self.assertEqual(self._newest_history_token(plan_path), "reviewed")

    def test_untooled_true_same_status_writes_same_status_token(self):
        """Case (b): True same-status (HEAD == staged): aw set --message note writes same-status token."""
        plan_path = self._create_committed_plan("ut0002", status="reviewed")
        res = support.run_cli_inproc(
            "set",
            "reviewed",
            "ut0002",
            "--yes",
            "--no-commit",
            "--message",
            "note",
            cwd=self.repo_root,
        )
        self.assertEqual(res.returncode, 0)
        self.assertEqual(self._newest_history_token(plan_path), "same-status")

    def test_untooled_outside_git_same_status_unchanged(self):
        """Case (c): Outside git repo: same-status behavior is unchanged."""
        plain_temp = tempfile.mkdtemp(prefix="aw_test_outside_git_")
        try:
            root = Path(plain_temp)
            plan_path = RecordBuilder(root).materialize(
                "ipd",
                id6="ut0003",
                fields={
                    "status": "reviewed",
                    "plan_role": "child",
                    "title": "Test Untooled Plan ut0003",
                    "author": "tester",
                    "set": "untooled",
                    "order": 1,
                    "scope_paths": "agent_workflows/demo.py",
                    "item_dependencies": "none",
                    "priority": "medium",
                    "work_kind": "chore",
                    "highest_e_allocated": "01",
                },
                body="# IPD: Test Untooled Plan ut0003\n\n## Goal\nTest goal.\n",
                destination="plans/pending/20260927-untooled-01-ut0003-outside.ipd.md",
                message="initial.",
                overwrite=True,
            )
            res = support.run_cli_inproc(
                "set",
                "reviewed",
                "ut0003",
                "--yes",
                "--no-commit",
                "--message",
                "note",
                cwd=root,
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(
                self._newest_history_token(plan_path, repo_root=root), "same-status"
            )
        finally:
            shutil.rmtree(plain_temp, ignore_errors=True)

    def test_untooled_idempotent_rerun_records_exactly_once(self):
        """Case (d): Idempotence guards against duplicate history accumulation (37pes-bow14 / 36hub-bih34)."""
        plan_path = self._create_committed_plan("ut0004", status="to-review")
        self._hand_edit_mirror_status(plan_path, "reviewed")
        support.git(self.repo_root, "add", str(plan_path))

        res1 = support.run_cli_inproc(
            "set", "reviewed", "ut0004", "--yes", "--no-commit", cwd=self.repo_root
        )
        self.assertEqual(res1.returncode, 0)

        # Second run without committing
        res2 = support.run_cli_inproc(
            "set", "reviewed", "ut0004", "--yes", "--no-commit", cwd=self.repo_root
        )
        self.assertEqual(res2.returncode, 0)

        reviewed_tokens = [
            t for t in self._history_tokens(plan_path) if t == "reviewed"
        ]
        self.assertEqual(len(reviewed_tokens), 1)

    def test_untooled_terminal_status_hand_edit_relocates_and_clears(self):
        """Case (e): Hand-edit to terminal status relocates to not-executed/ and clears finding."""
        plan_path = self._create_committed_plan("ut0005", status="to-review")
        self._hand_edit_mirror_status(plan_path, "not-executed")
        support.git(self.repo_root, "add", str(plan_path))

        drift = check_engine.check_status_untooled(self.repo_root)
        self.assertEqual([d.rule for d in drift], ["check.status-untooled"])

        res = support.run_cli_inproc(
            "set", "not-executed", "ut0005", "--yes", "--no-commit", cwd=self.repo_root
        )
        self.assertEqual(res.returncode, 0)

        dest_path = (
            self.repo_root
            / ".aw"
            / "records"
            / "plans"
            / "not-executed"
            / plan_path.name
        )
        self.assertTrue(dest_path.is_file())
        support.git(self.repo_root, "add", "-A")

        drift_after = check_engine.check_status_untooled(self.repo_root)
        self.assertEqual(drift_after, [])
        self.assertEqual(self._newest_history_token(dest_path), "not-executed")


class SetterRefusalRetryCommandTests(StatusSetTestBase):
    """Behavioral tests pinning that refusal hints echo a runnable command reproducing the caller's request (IPD 45vam-gum67)."""

    @pytest.mark.core
    def test_case_a_confirmation_refusal_echoes_typed_verb_and_flags(self):
        """Case (a): the confirmation refusal from aw ipd set names aw ipd set and carries --actor, --message, --no-commit, --priority."""
        self.create_plan(
            "20260930-retrycmd-01-rt0001-a.ipd.md", "rt0001", "retrycmd", "to-review"
        )
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "reviewed",
                    "rt0001",
                    "--actor",
                    "me model=x",
                    "-m",
                    "retire note",
                    "--no-commit",
                    "--priority",
                    "high",
                    "--json",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 2)
        data = json.loads(buf.getvalue())
        cmd = data["next_actions"][0]["command"]
        self.assertTrue(
            cmd.startswith("aw ipd set reviewed rt0001"),
            f"Expected 'aw ipd set', got: {cmd}",
        )
        self.assertIn("--message 'retire note'", cmd)
        self.assertIn("--actor 'me model=x'", cmd)
        self.assertIn("--no-commit", cmd)
        self.assertIn("--priority high", cmd)
        self.assertIn("--yes", cmd)

    def test_case_b_confirmation_refusal_emitted_command_reexecutes_and_preserves_attribution(
        self,
    ):
        """Case (b): the emitted command, re-executed with --dir re-supplied, produces a history line carrying actor/message and does not self-commit."""
        support.init_repo(self.repo_root)
        plan = self.create_plan(
            "20260930-retrycmd-02-rt0002-b.ipd.md", "rt0002", "retrycmd", "to-review"
        )
        support.git(self.repo_root, "add", "-A")
        support.git(self.repo_root, "commit", "-m", "init")

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "reviewed",
                    "rt0002",
                    "--actor",
                    "worker model=y",
                    "-m",
                    "reviewed for release",
                    "--no-commit",
                    "--json",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 2)
        data = json.loads(buf.getvalue())
        cmd = data["next_actions"][0]["command"]

        # Parse and re-execute command
        tokens = shlex.split(cmd)
        self.assertEqual(tokens[0], "aw")
        argv = tokens[1:] + ["--dir", str(self.repo_root)]
        rc_exec = cli.main(argv)
        self.assertEqual(rc_exec, 0)

        # Inspect resulting file and log history
        assert_field(plan, "status", "reviewed")
        hist_text = _history_text(self.repo_root, "rt0002")
        self.assertIn("worker", hist_text)
        self.assertIn("reviewed for release", hist_text)

        # Verify no commit was made (uncommitted changes present)
        st = support.git(self.repo_root, "status", "--porcelain")
        self.assertIn(plan.name, st.stdout)

    @pytest.mark.core
    def test_case_c_untyped_set_plans_reviewed_preserves_leading_type_token(self):
        """Case (c): untyped aw set plans reviewed <setid> hint is byte-identical to aw set plans reviewed <setid> --yes."""
        self.create_plan(
            "20260930-retrycmd-03-rt0003-c.ipd.md", "rt0003", "retryset3", "to-review"
        )
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "set",
                    "plans",
                    "reviewed",
                    "retryset3",
                    "--json",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 2)
        data = json.loads(buf.getvalue())
        cmd = data["next_actions"][0]["command"]
        self.assertEqual(cmd, "aw set plans reviewed retryset3 --yes")

    def test_case_d_terminal_reopen_hint_names_typed_verb_and_reexecutes_with_attribution(
        self,
    ):
        """Case (d): terminal-reopen hint names typed verb, carries actor/message, and re-executing writes attributed history."""
        plan = self.create_plan(
            "20260930-retrycmd-04-rt0004-d.ipd.md",
            "rt0004",
            "retryset4",
            "executed",
            disposition="executed",
            readiness="go-pending-approval",
        )
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "rt0004",
                    "--actor",
                    "maintainer model=z",
                    "-m",
                    "reopen for hotfix",
                    "--no-commit",
                    "--json",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 2)
        data = json.loads(buf.getvalue())
        self.assertEqual(len(data["next_actions"]), 2)
        self.assertEqual(
            data["next_actions"][0]["command"],
            "aw ipd scaffold --title <corrective plan title>",
        )

        override_cmd = data["next_actions"][1]["command"]
        self.assertTrue(
            override_cmd.startswith("aw ipd set approved rt0004"),
            f"Expected 'aw ipd set', got: {override_cmd}",
        )
        self.assertIn("--actor 'maintainer model=z'", override_cmd)
        self.assertIn("--message 'reopen for hotfix'", override_cmd)
        self.assertIn("--allow-terminal-reopen", override_cmd)
        self.assertIn("--yes", override_cmd)

        # Re-execute the override command
        tokens = shlex.split(override_cmd)
        self.assertEqual(tokens[0], "aw")
        argv = tokens[1:] + ["--dir", str(self.repo_root)]
        rc_exec = cli.main(argv)
        self.assertEqual(rc_exec, 0)

        # Inspect moved file and log history
        moved = self.repo_root / ".aw" / "records" / "plans" / "pending" / plan.name
        self.assertTrue(moved.is_file())
        assert_field(moved, "status", "approved")
        hist_text = _history_text(self.repo_root, "rt0004")
        self.assertIn("maintainer", hist_text)
        self.assertIn("reopen for hotfix", hist_text)

    @pytest.mark.core
    def test_case_e_missing_actor_hint_quoting_balanced_for_mixed_quotes(self):
        """Case (e): missing---actor hint with mixed quotes is parseable by shlex.split into one token (repr() raises)."""
        self.create_plan(
            "20260930-retrycmd-05-rt0005-e.ipd.md",
            "rt0005",
            "retryset5",
            "approved",
            disposition="pending",
        )
        mixed_msg = 'say "hi" and it\'s'
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "executed",
                    "rt0005",
                    "--message",
                    mixed_msg,
                    "--json",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 2)
        data = json.loads(buf.getvalue())
        cmd = data["next_actions"][0]["command"]
        self.assertTrue(
            cmd.startswith("aw ipd set executed rt0005"),
            f"Expected 'aw ipd set', got: {cmd}",
        )
        self.assertIn("--actor <agent/model>", cmd)
        self.assertIn(cmd, data["summary"])

        # Quoting must be balanced so shlex.split parses it into tokens
        tokens = shlex.split(cmd)
        msg_idx = tokens.index("--message")
        self.assertEqual(tokens[msg_idx + 1], mixed_msg)

    @pytest.mark.core
    def test_case_f_hand_built_namespace_without_command_falls_back_to_aw_set(self):
        """Case (f): hand-built namespace without command attribute falls back to aw set."""
        self.create_plan(
            "20260930-retrycmd-06-rt0006-f.ipd.md", "rt0006", "retryset6", "to-review"
        )
        from agent_workflows import status_set

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            ns = argparse.Namespace(dir=str(self.repo_root), json=True)
            rc = status_set.run_set_command(
                ["reviewed", "rt0006"],
                repo_root=self.repo_root,
                args=ns,
            )
        self.assertEqual(rc, 2)
        data = json.loads(buf.getvalue())
        cmd = data["next_actions"][0]["command"]
        self.assertEqual(cmd, "aw set reviewed rt0006 --yes")

    def test_case_g_no_path_valued_flags_echoed_and_agent_render_succeeds(self):
        """Case (g): no path-valued flags in hints; --agent render succeeds with home-prefixed path values."""
        self.create_plan(
            "20260930-retrycmd-07-rt0007-g.ipd.md", "rt0007", "retryset7", "to-review"
        )
        fake_ev = "/home" + "/operator/checkout/evidence.md"
        fake_gatedir = "/home" + "/operator/checkout/gates"
        fake_scope = "/home" + "/operator/checkout/file.txt=why"

        # 1. confirmation refusal site
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "reviewed",
                    "rt0007",
                    "--dir",
                    str(self.repo_root),
                    "--json",
                ]
            )
        self.assertEqual(rc, 2)
        cmd1 = json.loads(buf.getvalue())["next_actions"][0]["command"]
        self.assertNotIn("--dir", cmd1)

        buf_agent = io.StringIO()
        with patch("sys.stdout", buf_agent):
            rc_agent = cli.main(
                [
                    "ipd",
                    "set",
                    "reviewed",
                    "rt0007",
                    "--dir",
                    str(self.repo_root),
                    "--agent",
                ]
            )
        self.assertEqual(rc_agent, 2)
        self.assertIn("aw.agent/v1", buf_agent.getvalue())

        # 2. terminal-reopen site
        self.create_plan(
            "20260930-retrycmd-08-rt0008-g.ipd.md",
            "rt0008",
            "retryset8",
            "executed",
            disposition="executed",
        )
        buf_reopen = io.StringIO()
        with patch("sys.stdout", buf_reopen):
            rc_reopen = cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "rt0008",
                    "--dir",
                    str(self.repo_root),
                    "--agent",
                ]
            )
        self.assertEqual(rc_reopen, 2)
        self.assertIn("aw.agent/v1", buf_reopen.getvalue())

        # 3. missing-actor site
        self.create_plan(
            "20260930-retrycmd-09-rt0009-g.ipd.md",
            "rt0009",
            "retryset9",
            "approved",
            disposition="pending",
        )
        buf_actor = io.StringIO()
        with patch("sys.stdout", buf_actor):
            rc_actor = cli.main(
                [
                    "ipd",
                    "set",
                    "executed",
                    "rt0009",
                    "--message",
                    "done note",
                    "--dir",
                    str(self.repo_root),
                    "--agent",
                ]
            )
        self.assertEqual(rc_actor, 2)
        self.assertIn("aw.agent/v1", buf_actor.getvalue())

        # 4. backlog set caller with --evidence and --gate-dir
        RecordBuilder(self.repo_root).materialize(
            "backlog",
            id6="bk0001",
            fields={
                "status": "open",
                "set": "bk0001",
                "work_kind": "bug",
                "priority": "high",
                "summary": "Demo backlog item",
            },
            body="",
            destination="backlog/open/20260930-bk0001-test.md",
            overwrite=True,
        )
        buf_bk = io.StringIO()
        with patch("sys.stdout", buf_bk):
            rc_bk = cli.main(
                [
                    "backlog",
                    "set",
                    "done",
                    "bk0001",
                    "--evidence",
                    fake_ev,
                    "--gate-dir",
                    fake_gatedir,
                    "--dir",
                    str(self.repo_root),
                    "--json",
                ]
            )
        self.assertEqual(rc_bk, 2)
        cmd_bk = json.loads(buf_bk.getvalue())["next_actions"][0]["command"]
        self.assertNotIn("--evidence", cmd_bk)
        self.assertNotIn("--gate-dir", cmd_bk)
        self.assertNotIn("--dir", cmd_bk)

        # And --agent render succeeds for backlog set even with home-prefixed evidence and gate-dir
        buf_bk_agent = io.StringIO()
        with patch("sys.stdout", buf_bk_agent):
            rc_bk_agent = cli.main(
                [
                    "backlog",
                    "set",
                    "done",
                    "bk0001",
                    "--evidence",
                    fake_ev,
                    "--gate-dir",
                    fake_gatedir,
                    "--dir",
                    str(self.repo_root),
                    "--agent",
                ]
            )
        self.assertEqual(rc_bk_agent, 2)
        self.assertIn("aw.agent/v1", buf_bk_agent.getvalue())

        # And scope-reason excluded
        buf_scope = io.StringIO()
        with patch("sys.stdout", buf_scope):
            rc_scope = cli.main(
                [
                    "ipd",
                    "set",
                    "reviewed",
                    "rt0007",
                    "--scope-reason",
                    fake_scope,
                    "--dir",
                    str(self.repo_root),
                    "--json",
                ]
            )
        self.assertEqual(rc_scope, 2)
        cmd_scope = json.loads(buf_scope.getvalue())["next_actions"][0]["command"]
        self.assertNotIn("--scope-reason", cmd_scope)

    def test_case_h_specs_and_backlog_set_emit_long_message_and_reexecute(self):
        """Case (h): specs and backlog set emit --message (never -m) and re-executing exits 0."""
        # 1. specs set
        spec_path = RecordBuilder(self.repo_root).materialize(
            "spec",
            id6="sp0010",
            fields={
                "status": "draft",
                "author": "aw specs new",
                "title": "demo",
                "set": "sp0010",
                "order": 1,
            },
            body="# Spec: demo\n\n## Scope\n\nSpec scope.\n",
            destination="specs/20260930-sp0010-01-sp0010-test.spec.md",
            message="created",
            overwrite=True,
        )
        buf_spec = io.StringIO()
        with patch("sys.stdout", buf_spec):
            rc_spec = cli.main(
                [
                    "specs",
                    "set",
                    "to-review",
                    "sp0010",
                    "--message",
                    "spec ready for review",
                    "--dir",
                    str(self.repo_root),
                    "--json",
                ]
            )
        self.assertEqual(rc_spec, 2)
        data_spec = json.loads(buf_spec.getvalue())
        cmd_spec = data_spec["next_actions"][0]["command"]
        self.assertTrue(
            cmd_spec.startswith("aw specs set to-review sp0010"),
            f"Expected 'aw specs set', got: {cmd_spec}",
        )
        self.assertIn("--message 'spec ready for review'", cmd_spec)
        self.assertNotIn(" -m ", cmd_spec)

        # Re-execute specs command
        tokens_spec = shlex.split(cmd_spec)
        self.assertEqual(tokens_spec[0], "aw")
        argv_spec = tokens_spec[1:] + ["--dir", str(self.repo_root)]
        rc_exec_spec = cli.main(argv_spec)
        self.assertEqual(rc_exec_spec, 0)
        to_review_file = (
            self.repo_root / ".aw" / "records" / "specs" / "to-review" / spec_path.name
        )
        self.assertTrue(to_review_file.is_file())
        assert_field(to_review_file, "status", "to-review")

        # 2. backlog set
        RecordBuilder(self.repo_root).materialize(
            "backlog",
            id6="bk0010",
            fields={
                "status": "open",
                "set": "bk0010",
                "work_kind": "bug",
                "priority": "high",
                "summary": "Demo backlog item",
            },
            body="",
            destination="backlog/open/20260930-bk0010-test.md",
            overwrite=True,
        )
        buf_bk = io.StringIO()
        with patch("sys.stdout", buf_bk):
            rc_bk = cli.main(
                [
                    "backlog",
                    "set",
                    "done",
                    "bk0010",
                    "--message",
                    "backlog work done",
                    "--dir",
                    str(self.repo_root),
                    "--json",
                ]
            )
        self.assertEqual(rc_bk, 2)
        data_bk = json.loads(buf_bk.getvalue())
        cmd_bk = data_bk["next_actions"][0]["command"]
        self.assertTrue(
            cmd_bk.startswith("aw backlog set done bk0010"),
            f"Expected 'aw backlog set', got: {cmd_bk}",
        )
        self.assertIn("--message 'backlog work done'", cmd_bk)
        self.assertNotIn(" -m ", cmd_bk)

        # Re-execute backlog command
        tokens_bk = shlex.split(cmd_bk)
        self.assertEqual(tokens_bk[0], "aw")
        argv_bk = tokens_bk[1:] + ["--dir", str(self.repo_root)]
        rc_exec_bk = cli.main(argv_bk)
        self.assertEqual(rc_exec_bk, 0)
        done_file = (
            self.repo_root
            / ".aw"
            / "records"
            / "backlog"
            / "done"
            / "20260930-bk0010-test.md"
        )
        self.assertTrue(done_file.is_file())
        assert_field(done_file, "status", "done")

    def test_flag_spelling_specs_and_spec_set_json_retry_omits_status_and_reexecutes(
        self,
    ) -> None:
        """Flag-spelling `aw specs set` and `aw spec set` omit --status in --json retry and exit 0 on re-execution."""
        spec1 = self.create_spec(
            "20261209-sp0011-01-sp0011-flag-retry.spec.md",
            "sp0011",
            "sp0011",
            "draft",
        )
        buf1 = io.StringIO()
        with patch("sys.stdout", buf1):
            rc1 = cli.main(
                [
                    "specs",
                    "set",
                    "sp0011",
                    "--status",
                    "to-review",
                    "--message",
                    "spec flag note",
                    "--no-commit",
                    "--dir",
                    str(self.repo_root),
                    "--json",
                ]
            )
        self.assertEqual(rc1, 2)
        cmd1 = json.loads(buf1.getvalue())["next_actions"][0]["command"]
        self.assertTrue(
            cmd1.startswith("aw specs set to-review sp0011"),
            f"Expected positional specs retry, got: {cmd1}",
        )
        self.assertIn("--message 'spec flag note'", cmd1)
        self.assertIn("--yes", cmd1)
        self.assertNotIn("--status", cmd1)

        tokens1 = shlex.split(cmd1)
        self.assertEqual(tokens1[0], "aw")
        rc1_exec = cli.main(tokens1[1:] + ["--dir", str(self.repo_root)])
        self.assertEqual(rc1_exec, 0)
        dest1 = self.repo_root / ".aw" / "records" / "specs" / "to-review" / spec1.name
        self.assertTrue(dest1.is_file())
        assert_field(dest1, "status", "to-review")
        self.assertIn("spec flag note", _history_text(self.repo_root, "sp0011"))

        spec2 = self.create_spec(
            "20261209-sp0012-01-sp0012-alias-retry.spec.md",
            "sp0012",
            "sp0012",
            "draft",
        )
        buf2 = io.StringIO()
        with patch("sys.stdout", buf2):
            rc2 = cli.main(
                [
                    "spec",
                    "set",
                    "sp0012",
                    "--status",
                    "to-review",
                    "--message",
                    "alias note",
                    "--no-commit",
                    "--dir",
                    str(self.repo_root),
                    "--json",
                ]
            )
        self.assertEqual(rc2, 2)
        cmd2 = json.loads(buf2.getvalue())["next_actions"][0]["command"]
        self.assertTrue(
            cmd2.startswith("aw spec set to-review sp0012"),
            f"Expected positional spec alias retry, got: {cmd2}",
        )
        self.assertIn("--message 'alias note'", cmd2)
        self.assertIn("--yes", cmd2)
        self.assertNotIn("--status", cmd2)

        tokens2 = shlex.split(cmd2)
        self.assertEqual(tokens2[0], "aw")
        rc2_exec = cli.main(tokens2[1:] + ["--dir", str(self.repo_root)])
        self.assertEqual(rc2_exec, 0)
        dest2 = self.repo_root / ".aw" / "records" / "specs" / "to-review" / spec2.name
        self.assertTrue(dest2.is_file())
        assert_field(dest2, "status", "to-review")
        self.assertIn("alias note", _history_text(self.repo_root, "sp0012"))

    def test_flag_spelling_backlog_set_json_retry_omits_status_and_reexecutes(
        self,
    ) -> None:
        """Flag-spelling `aw backlog set` omits --status in --json retry and exits 0 on re-execution."""
        bk = self.create_backlog(
            "20261209-bk0011-01-bk0011-flag-retry.backlog.md",
            "bk0011",
            "bk0011",
            "open",
        )
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "backlog",
                    "set",
                    "bk0011",
                    "--status",
                    "done",
                    "--message",
                    "backlog flag note",
                    "--no-commit",
                    "--dir",
                    str(self.repo_root),
                    "--json",
                ]
            )
        self.assertEqual(rc, 2)
        cmd = json.loads(buf.getvalue())["next_actions"][0]["command"]
        self.assertTrue(
            cmd.startswith("aw backlog set done bk0011"),
            f"Expected positional backlog retry, got: {cmd}",
        )
        self.assertIn("--message 'backlog flag note'", cmd)
        self.assertIn("--yes", cmd)
        self.assertNotIn("--status", cmd)

        tokens = shlex.split(cmd)
        self.assertEqual(tokens[0], "aw")
        rc_exec = cli.main(tokens[1:] + ["--dir", str(self.repo_root)])
        self.assertEqual(rc_exec, 0)
        done_file = self.repo_root / ".aw" / "records" / "backlog" / "done" / bk.name
        self.assertTrue(done_file.is_file())
        assert_field(done_file, "status", "done")
        self.assertIn("backlog flag note", _history_text(self.repo_root, "bk0011"))

    def test_flag_spelling_specs_and_backlog_set_agent_retry_omits_status_and_reexecutes(
        self,
    ) -> None:
        """Flag-spelling `aw specs set` and `aw backlog set` in --agent mode emit valid records whose next omits --status."""
        spec = self.create_spec(
            "20261209-sp0013-01-sp0013-agent-retry.spec.md",
            "sp0013",
            "sp0013",
            "draft",
        )
        buf_spec = io.StringIO()
        with patch("sys.stdout", buf_spec):
            rc_spec = cli.main(
                [
                    "specs",
                    "set",
                    "sp0013",
                    "--status",
                    "to-review",
                    "--message",
                    "agent spec note",
                    "--no-commit",
                    "--dir",
                    str(self.repo_root),
                    "--agent",
                ]
            )
        self.assertEqual(rc_spec, 2)
        spec_record = json.loads(buf_spec.getvalue().strip())
        self.assertEqual(agent_schema.validate_agent_record(spec_record), [])
        spec_next = spec_record["next"]
        self.assertIsInstance(spec_next, str)
        self.assertTrue(
            spec_next.startswith("aw specs set to-review sp0013"),
            f"Expected positional specs agent next, got: {spec_next}",
        )
        self.assertIn("--yes", spec_next)
        self.assertNotIn("--status", spec_next)

        spec_tokens = shlex.split(spec_next)
        self.assertEqual(spec_tokens[0], "aw")
        self.assertEqual(cli.main(spec_tokens[1:] + ["--dir", str(self.repo_root)]), 0)
        dest_spec = (
            self.repo_root / ".aw" / "records" / "specs" / "to-review" / spec.name
        )
        self.assertTrue(dest_spec.is_file())
        assert_field(dest_spec, "status", "to-review")
        self.assertIn("agent spec note", _history_text(self.repo_root, "sp0013"))

        bk = self.create_backlog(
            "20261209-bk0013-01-bk0013-agent-retry.backlog.md",
            "bk0013",
            "bk0013",
            "open",
        )
        buf_bk = io.StringIO()
        with patch("sys.stdout", buf_bk):
            rc_bk = cli.main(
                [
                    "backlog",
                    "set",
                    "bk0013",
                    "--status",
                    "done",
                    "--message",
                    "agent backlog note",
                    "--no-commit",
                    "--dir",
                    str(self.repo_root),
                    "--agent",
                ]
            )
        self.assertEqual(rc_bk, 2)
        bk_record = json.loads(buf_bk.getvalue().strip())
        self.assertEqual(agent_schema.validate_agent_record(bk_record), [])
        bk_next = bk_record["next"]
        self.assertIsInstance(bk_next, str)
        self.assertTrue(
            bk_next.startswith("aw backlog set done bk0013"),
            f"Expected positional backlog agent next, got: {bk_next}",
        )
        self.assertIn("--yes", bk_next)
        self.assertNotIn("--status", bk_next)

        bk_tokens = shlex.split(bk_next)
        self.assertEqual(bk_tokens[0], "aw")
        self.assertEqual(cli.main(bk_tokens[1:] + ["--dir", str(self.repo_root)]), 0)
        dest_bk = self.repo_root / ".aw" / "records" / "backlog" / "done" / bk.name
        self.assertTrue(dest_bk.is_file())
        assert_field(dest_bk, "status", "done")
        self.assertIn("agent backlog note", _history_text(self.repo_root, "bk0013"))

    def test_flag_spelling_retry_does_not_mutate_unrelated_artifact_in_target_status(
        self,
    ) -> None:
        """Re-executing a flag-spelling retry command does not touch unrelated artifacts already in the target status."""
        ctx = artifact_meta.legacy_context(self.repo_root)

        self.create_spec(
            "20261209-sp0014-01-sp0014-already-review.spec.md",
            "sp0014",
            "sp0014",
            "to-review",
        )
        target_spec = self.create_spec(
            "20261209-sp0016-01-sp0016-draft-target.spec.md",
            "sp0016",
            "sp0016",
            "draft",
        )
        unrelated_spec_hist_before = len(
            artifact_meta.history("sp0014", project_context=ctx)
        )

        buf_spec = io.StringIO()
        with patch("sys.stdout", buf_spec):
            rc_spec = cli.main(
                [
                    "specs",
                    "set",
                    "sp0016",
                    "--status",
                    "to-review",
                    "--message",
                    "move draft spec",
                    "--no-commit",
                    "--dir",
                    str(self.repo_root),
                    "--json",
                ]
            )
        self.assertEqual(rc_spec, 2)
        cmd_spec = json.loads(buf_spec.getvalue())["next_actions"][0]["command"]
        self.assertNotIn("--status", cmd_spec)
        tokens_spec = shlex.split(cmd_spec)
        self.assertEqual(tokens_spec[0], "aw")
        self.assertEqual(cli.main(tokens_spec[1:] + ["--dir", str(self.repo_root)]), 0)

        dest_spec = (
            self.repo_root
            / ".aw"
            / "records"
            / "specs"
            / "to-review"
            / target_spec.name
        )
        self.assertTrue(dest_spec.is_file())
        assert_field(dest_spec, "status", "to-review")
        self.assertEqual(
            len(artifact_meta.history("sp0014", project_context=ctx)),
            unrelated_spec_hist_before,
        )

        self.create_backlog(
            "20261209-bk0014-01-bk0014-already-done.backlog.md",
            "bk0014",
            "bk0014",
            "done",
        )
        target_bk = self.create_backlog(
            "20261209-bk0016-01-bk0016-open-target.backlog.md",
            "bk0016",
            "bk0016",
            "open",
        )
        unrelated_bk_hist_before = len(
            artifact_meta.history("bk0014", project_context=ctx)
        )

        buf_bk = io.StringIO()
        with patch("sys.stdout", buf_bk):
            rc_bk = cli.main(
                [
                    "backlog",
                    "set",
                    "bk0016",
                    "--status",
                    "done",
                    "--message",
                    "close open backlog",
                    "--no-commit",
                    "--dir",
                    str(self.repo_root),
                    "--json",
                ]
            )
        self.assertEqual(rc_bk, 2)
        cmd_bk = json.loads(buf_bk.getvalue())["next_actions"][0]["command"]
        self.assertNotIn("--status", cmd_bk)
        tokens_bk = shlex.split(cmd_bk)
        self.assertEqual(tokens_bk[0], "aw")
        self.assertEqual(cli.main(tokens_bk[1:] + ["--dir", str(self.repo_root)]), 0)

        dest_bk = (
            self.repo_root / ".aw" / "records" / "backlog" / "done" / target_bk.name
        )
        self.assertTrue(dest_bk.is_file())
        assert_field(dest_bk, "status", "done")
        self.assertEqual(
            len(artifact_meta.history("bk0014", project_context=ctx)),
            unrelated_bk_hist_before,
        )

    def test_hand_built_namespace_specs_and_backlog_run_set_omits_status_and_reexecutes(
        self,
    ) -> None:
        """Hand-built Namespace calls to specs.run_set and backlog.run_set emit `aw set ...` without --status and exit 0 on re-execution."""
        from agent_workflows import backlog, specs

        spec = self.create_spec(
            "20261209-sp0015-01-sp0015-ns-retry.spec.md",
            "sp0015",
            "sp0015",
            "draft",
        )
        buf_spec = io.StringIO()
        with patch("sys.stdout", buf_spec):
            rc_spec = specs.run_set(
                argparse.Namespace(
                    path="sp0015",
                    status="to-review",
                    message="ns spec",
                    no_commit=True,
                    json=True,
                    dir=str(self.repo_root),
                )
            )
        self.assertEqual(rc_spec, 2)
        cmd_spec = json.loads(buf_spec.getvalue())["next_actions"][0]["command"]
        self.assertTrue(
            cmd_spec.startswith("aw set to-review sp0015"),
            f"Expected aw set fallback for specs.run_set, got: {cmd_spec}",
        )
        self.assertIn("--yes", cmd_spec)
        self.assertNotIn("--status", cmd_spec)

        tokens_spec = shlex.split(cmd_spec)
        self.assertEqual(tokens_spec[0], "aw")
        self.assertEqual(cli.main(tokens_spec[1:] + ["--dir", str(self.repo_root)]), 0)
        dest_spec = (
            self.repo_root / ".aw" / "records" / "specs" / "to-review" / spec.name
        )
        self.assertTrue(dest_spec.is_file())
        assert_field(dest_spec, "status", "to-review")
        self.assertIn("ns spec", _history_text(self.repo_root, "sp0015"))

        bk = self.create_backlog(
            "20261209-bk0015-01-bk0015-ns-retry.backlog.md",
            "bk0015",
            "bk0015",
            "open",
        )
        buf_bk = io.StringIO()
        with patch("sys.stdout", buf_bk):
            rc_bk = backlog.run_set(
                argparse.Namespace(
                    path="bk0015",
                    status="done",
                    message="ns backlog",
                    no_commit=True,
                    json=True,
                    dir=str(self.repo_root),
                )
            )
        self.assertEqual(rc_bk, 2)
        cmd_bk = json.loads(buf_bk.getvalue())["next_actions"][0]["command"]
        self.assertTrue(
            cmd_bk.startswith("aw set done bk0015"),
            f"Expected aw set fallback for backlog.run_set, got: {cmd_bk}",
        )
        self.assertIn("--yes", cmd_bk)
        self.assertNotIn("--status", cmd_bk)

        tokens_bk = shlex.split(cmd_bk)
        self.assertEqual(tokens_bk[0], "aw")
        self.assertEqual(cli.main(tokens_bk[1:] + ["--dir", str(self.repo_root)]), 0)
        dest_bk = self.repo_root / ".aw" / "records" / "backlog" / "done" / bk.name
        self.assertTrue(dest_bk.is_file())
        assert_field(dest_bk, "status", "done")
        self.assertIn("ns backlog", _history_text(self.repo_root, "bk0015"))


class TestDryRunMachineDisposition(StatusSetTestBase):
    """E-03: Machine dry-run disposition tests asserting on observable payloads."""

    @pytest.mark.core
    def test_dry_run_noop_plan_emits_noop_and_unchanged_detail(self):
        """A no-op dry run on a plan emits kind='noop', (unchanged) detail, and summary count 0."""
        self.create_plan(
            "20261001-noop01-01-np0001-plan.ipd.md",
            "np0001",
            "noop01",
            status="reviewed",
        )
        res = support.run_cli_inproc(
            "ipd",
            "set",
            "reviewed",
            "np0001",
            "--dry-run",
            "--json",
            cwd=self.repo_root,
        )
        self.assertEqual(res.returncode, 0)
        payload = json.loads(res.stdout)
        self.assertEqual(payload["summary"], "would update status on 0 artifact(s)")
        self.assertEqual(len(payload["changes"]), 1)
        change = payload["changes"][0]
        self.assertEqual(change["kind"], "noop")
        self.assertEqual(change["detail"], "status: reviewed (unchanged)")
        self.assertFalse(change["applied"])

        self.assertEqual(len(payload["data"]["items"]), 1)
        item = payload["data"]["items"][0]
        self.assertFalse(item["changed"])
        self.assertTrue(item["dry_run"])

    @pytest.mark.core
    def test_dry_run_transition_plan_emits_update(self):
        """A real transition dry run on a plan emits kind='update' and summary count 1."""
        self.create_plan(
            "20261001-upd01-01-up0001-plan.ipd.md",
            "up0001",
            "upd01",
            status="draft",
        )
        res = support.run_cli_inproc(
            "ipd",
            "set",
            "reviewed",
            "up0001",
            "--dry-run",
            "--json",
            cwd=self.repo_root,
        )
        self.assertEqual(res.returncode, 0)
        payload = json.loads(res.stdout)
        self.assertEqual(payload["summary"], "would update status on 1 artifact(s)")
        self.assertEqual(len(payload["changes"]), 1)
        change = payload["changes"][0]
        self.assertEqual(change["kind"], "update")
        self.assertEqual(change["detail"], "status: draft -> reviewed")
        self.assertFalse(change["applied"])

        self.assertEqual(len(payload["data"]["items"]), 1)
        item = payload["data"]["items"][0]
        self.assertTrue(item["changed"])
        self.assertTrue(item["dry_run"])

    @pytest.mark.core
    def test_dry_run_mixed_selection_counts_and_dispositions(self):
        """Mixed selection reports accurate would-update count and per-artifact kinds."""
        self.create_plan(
            "20261001-mix01-01-mx0001-plan.ipd.md",
            "mx0001",
            "mix01",
            status="reviewed",
        )
        self.create_plan(
            "20261001-mix01-02-mx0002-plan.ipd.md",
            "mx0002",
            "mix01",
            status="reviewed",
        )
        self.create_plan(
            "20261001-mix01-03-mx0003-plan.ipd.md",
            "mx0003",
            "mix01",
            status="draft",
        )
        res = support.run_cli_inproc(
            "ipd",
            "set",
            "reviewed",
            "mix01",
            "--dry-run",
            "--json",
            cwd=self.repo_root,
        )
        self.assertEqual(res.returncode, 0)
        payload = json.loads(res.stdout)
        self.assertEqual(payload["summary"], "would update status on 1 artifact(s)")
        self.assertEqual(len(payload["changes"]), 3)

        by_name = {Path(c["path"]).name: c for c in payload["changes"]}
        item_by_name = {Path(it["path"]).name: it for it in payload["data"]["items"]}

        for name, c in by_name.items():
            self.assertFalse(c["applied"])
            it = item_by_name[name]
            self.assertTrue(it["dry_run"])
            if "mx0003" in name:
                self.assertEqual(c["kind"], "update")
                self.assertEqual(c["detail"], "status: draft -> reviewed")
                self.assertTrue(it["changed"])
            else:
                self.assertEqual(c["kind"], "noop")
                self.assertEqual(c["detail"], "status: reviewed (unchanged)")
                self.assertFalse(it["changed"])

    def test_cross_path_agreement_property_mixed_selection(self):
        """For the same fixture and selector, dry-run dispositions match apply path."""
        self.create_plan(
            "20261001-crossp-01-cp0001-plan.ipd.md",
            "cp0001",
            "crossp",
            status="reviewed",
        )
        self.create_plan(
            "20261001-crossp-02-cp0002-plan.ipd.md",
            "cp0002",
            "crossp",
            status="draft",
        )
        res_dry = support.run_cli_inproc(
            "ipd",
            "set",
            "reviewed",
            "crossp",
            "--dry-run",
            "--json",
            cwd=self.repo_root,
        )
        self.assertEqual(res_dry.returncode, 0)
        dry_payload = json.loads(res_dry.stdout)

        res_app = support.run_cli_inproc(
            "ipd",
            "set",
            "reviewed",
            "crossp",
            "--json",
            "--yes",
            cwd=self.repo_root,
        )
        self.assertEqual(res_app.returncode, 0)
        app_payload = json.loads(res_app.stdout)

        # Summary counts must agree
        self.assertEqual(dry_payload["summary"], "would update status on 1 artifact(s)")
        self.assertEqual(app_payload["summary"], "updated status on 1 artifact(s)")

        dry_items = {it["path"]: it for it in dry_payload["data"]["items"]}
        app_items = {it["path"]: it for it in app_payload["data"]["items"]}
        self.assertEqual(set(dry_items.keys()), set(app_items.keys()))
        for path, dry_it in dry_items.items():
            app_it = app_items[path]
            self.assertEqual(dry_it["changed"], app_it["changed"])

        dry_changes = {c["path"]: c for c in dry_payload["changes"]}
        app_artifact_changes = {
            c["path"]: c
            for c in app_payload["changes"]
            if not c["path"].endswith(".json")
            and not c["path"].endswith(".md")
            or "crossp" in c["path"]
        }
        for path, dry_c in dry_changes.items():
            app_c = app_artifact_changes[path]
            self.assertEqual(dry_c["kind"], app_c["kind"])
            self.assertEqual(dry_c["detail"], app_c["detail"])

    def test_dry_run_backlog_item_typed_and_untyped_spellings(self):
        """Cover backlog item across typed and untyped set spellings for noop and transition."""
        self.create_backlog(
            "20261001-bk0001-item.bkl.md",
            "bk0001",
            "bklset",
            status="open",
        )

        # 1. Typed noop
        res_t_noop = support.run_cli_inproc(
            "backlog",
            "set",
            "open",
            "bk0001",
            "--dry-run",
            "--json",
            cwd=self.repo_root,
        )
        self.assertEqual(res_t_noop.returncode, 0)
        p_t_noop = json.loads(res_t_noop.stdout)
        self.assertEqual(p_t_noop["summary"], "would update status on 0 artifact(s)")
        self.assertEqual(p_t_noop["changes"][0]["kind"], "noop")
        self.assertEqual(p_t_noop["changes"][0]["detail"], "status: open (unchanged)")
        self.assertFalse(p_t_noop["changes"][0]["applied"])
        self.assertFalse(p_t_noop["data"]["items"][0]["changed"])

        # 2. Untyped noop
        res_u_noop = support.run_cli_inproc(
            "set",
            "open",
            "bk0001",
            "--dry-run",
            "--json",
            cwd=self.repo_root,
        )
        self.assertEqual(res_u_noop.returncode, 0)
        p_u_noop = json.loads(res_u_noop.stdout)
        self.assertEqual(p_u_noop["summary"], "would update status on 0 artifact(s)")
        self.assertEqual(p_u_noop["changes"][0]["kind"], "noop")
        self.assertEqual(p_u_noop["changes"][0]["detail"], "status: open (unchanged)")
        self.assertFalse(p_u_noop["changes"][0]["applied"])
        self.assertFalse(p_u_noop["data"]["items"][0]["changed"])

        # 3. Typed transition (open -> parked)
        res_t_upd = support.run_cli_inproc(
            "backlog",
            "set",
            "parked",
            "bk0001",
            "--dry-run",
            "--json",
            cwd=self.repo_root,
        )
        self.assertEqual(res_t_upd.returncode, 0)
        p_t_upd = json.loads(res_t_upd.stdout)
        self.assertEqual(p_t_upd["summary"], "would update status on 1 artifact(s)")
        self.assertEqual(p_t_upd["changes"][0]["kind"], "update")
        self.assertEqual(p_t_upd["changes"][0]["detail"], "status: open -> parked")
        self.assertFalse(p_t_upd["changes"][0]["applied"])
        self.assertTrue(p_t_upd["data"]["items"][0]["changed"])

        # 4. Untyped transition (open -> parked)
        res_u_upd = support.run_cli_inproc(
            "set",
            "parked",
            "bk0001",
            "--dry-run",
            "--json",
            cwd=self.repo_root,
        )
        self.assertEqual(res_u_upd.returncode, 0)
        p_u_upd = json.loads(res_u_upd.stdout)
        self.assertEqual(p_u_upd["summary"], "would update status on 1 artifact(s)")
        self.assertEqual(p_u_upd["changes"][0]["kind"], "update")
        self.assertEqual(p_u_upd["changes"][0]["detail"], "status: open -> parked")
        self.assertFalse(p_u_upd["changes"][0]["applied"])
        self.assertTrue(p_u_upd["data"]["items"][0]["changed"])

    @pytest.mark.core
    def test_dry_run_agent_schema_conformance(self):
        """Dry-run payload with --agent conforms to aw.agent/v1 schema."""
        self.create_plan(
            "20261001-ag0001-01-ag0001-plan.ipd.md",
            "ag0001",
            "agset",
            status="reviewed",
        )
        res = support.run_cli_inproc(
            "ipd",
            "set",
            "reviewed",
            "ag0001",
            "--dry-run",
            "--agent",
            cwd=self.repo_root,
        )
        self.assertEqual(res.returncode, 0)
        payload = json.loads(res.stdout.strip())
        agent_schema.assert_valid_agent_record(payload)


class TestScopePathCitationRewriteSetter(StatusSetTestBase):
    """Behavior tests for Scope-Paths citation rewrite across setter spellings (IPD 10wac-hap97 E-09)."""

    def test_f_default_invocation_rewrites_nothing(self):
        """(f) Default invocation without --rewrite-citations leaves citing pending plan byte-identical."""
        bk = self.create_backlog(
            "20261001-bk0001-01-bk0001-item.backlog.md",
            "bk0001",
            "bkset",
            status="open",
        )
        old_citation = f".aw/records/backlog/open/{bk.name}"
        plan_file = self.create_conforming_plan(
            "20261001-test-01-pl0001-plan.ipd.md",
            "pl0001",
            "bkset",
            backlog_id6="bk0001",
            scope_paths=f"{old_citation}, helper.py",
        )
        initial_plan_text = plan_file.read_text(encoding="utf-8")

        res = support.run_cli_inproc(
            "backlog", "set", "graduated", "bk0001", "--yes", cwd=self.repo_root
        )
        self.assertEqual(
            res.returncode, 0, f"command failed: {res.stderr}\n{res.stdout}"
        )

        # The backlog item moved to graduated/
        dest_item = (
            self.repo_root / ".aw" / "records" / "backlog" / "graduated" / bk.name
        )
        self.assertTrue(dest_item.exists())
        self.assertFalse(bk.exists())

        # The citing plan is byte-identical
        self.assertEqual(plan_file.read_text(encoding="utf-8"), initial_plan_text)

    def test_g_setter_spellings_rewrite_citing_pending_plan_and_skip_receipt_plan(self):
        """(g) With --rewrite-citations, the 3 setter spellings rewrite citing plan and skip plan with receipt."""
        from agent_workflows import ipd_lifecycle

        support.init_repo(self.repo_root)
        (self.repo_root / "dummy").write_text("dummy")
        support.git(self.repo_root, "add", "-A")
        support.git(self.repo_root, "commit", "-m", "init")

        # 1. Spelling: aw backlog set graduated <id6>
        bk1 = self.create_backlog(
            "20261001-bk0001-01-bk0001-item.backlog.md",
            "bk0001",
            "bkset",
            status="open",
        )
        p1_norm = self.create_conforming_plan(
            "20261001-test-01-pl0001-norm.ipd.md",
            "pl0001",
            "bkset",
            backlog_id6="bk0001",
            scope_paths=f".aw/records/backlog/open/{bk1.name}",
        )
        p1_rcpt = self.create_conforming_plan(
            "20261001-test-01-pl0002-rcpt.ipd.md",
            "pl0002",
            "bkset",
            scope_paths=f".aw/records/backlog/open/{bk1.name}",
        )
        p1_rcpt_orig = p1_rcpt.read_text(encoding="utf-8")
        p1_rcpt_log_orig = (
            self.repo_root / ".aw" / "records" / "meta" / "pl0002.jsonl"
        ).read_text(encoding="utf-8")
        rcpt1 = ipd_lifecycle.receipt_path_for(self.repo_root, "pl0002")
        rcpt1.parent.mkdir(parents=True, exist_ok=True)
        rcpt1.write_text('{"schema_version": 2, "plan_id": "pl0002"}')

        res1 = support.run_cli_inproc(
            "backlog",
            "set",
            "graduated",
            "bk0001",
            "--rewrite-citations",
            "-y",
            cwd=self.repo_root,
        )
        self.assertEqual(
            res1.returncode, 0, f"res1 failed: {res1.stderr}\n{res1.stdout}"
        )
        assert_field(
            p1_norm, "scope_paths", f".aw/records/backlog/graduated/{bk1.name}"
        )
        self.assertEqual(p1_rcpt.read_text(encoding="utf-8"), p1_rcpt_orig)
        self.assertEqual(
            (self.repo_root / ".aw" / "records" / "meta" / "pl0002.jsonl").read_text(
                encoding="utf-8"
            ),
            p1_rcpt_log_orig,
        )
        self.assertIn(
            "skipped citation rewrite in .aw/records/plans/pending/20261001-test-01-pl0002-rcpt.ipd.md: live begin receipt present",
            res1.stdout,
        )

        # 2. Spelling: aw backlog set --status graduated <path>
        bk2 = self.create_backlog(
            "20261001-bk0002-01-bk0002-item.backlog.md",
            "bk0002",
            "bkset",
            status="open",
        )
        p2_norm = self.create_conforming_plan(
            "20261001-test-01-pl0003-norm.ipd.md",
            "pl0003",
            "bkset",
            backlog_id6="bk0002",
            scope_paths=f".aw/records/backlog/open/{bk2.name}",
        )
        p2_rcpt = self.create_conforming_plan(
            "20261001-test-01-pl0004-rcpt.ipd.md",
            "pl0004",
            "bkset",
            scope_paths=f".aw/records/backlog/open/{bk2.name}",
        )
        p2_rcpt_orig = p2_rcpt.read_text(encoding="utf-8")
        p2_rcpt_log_orig = (
            self.repo_root / ".aw" / "records" / "meta" / "pl0004.jsonl"
        ).read_text(encoding="utf-8")
        rcpt2 = ipd_lifecycle.receipt_path_for(self.repo_root, "pl0004")
        rcpt2.write_text('{"schema_version": 2, "plan_id": "pl0004"}')

        res2 = support.run_cli_inproc(
            "backlog",
            "set",
            "--status",
            "graduated",
            str(bk2),
            "--rewrite-citations",
            "-y",
            cwd=self.repo_root,
        )
        self.assertEqual(
            res2.returncode, 0, f"res2 failed: {res2.stderr}\n{res2.stdout}"
        )
        assert_field(
            p2_norm, "scope_paths", f".aw/records/backlog/graduated/{bk2.name}"
        )
        self.assertEqual(p2_rcpt.read_text(encoding="utf-8"), p2_rcpt_orig)
        self.assertEqual(
            (self.repo_root / ".aw" / "records" / "meta" / "pl0004.jsonl").read_text(
                encoding="utf-8"
            ),
            p2_rcpt_log_orig,
        )
        self.assertIn(
            "skipped citation rewrite in .aw/records/plans/pending/20261001-test-01-pl0004-rcpt.ipd.md: live begin receipt present",
            res2.stdout,
        )

        # 3. Spelling: aw specs set --status implementing <path>
        sp3 = self.create_spec(
            "20261001-sp0003-01-sp0003-spec.spec.md",
            "sp0003",
            "spset",
            status="approved",
        )
        p3_norm = self.create_conforming_plan(
            "20261001-test-01-pl0005-norm.ipd.md",
            "pl0005",
            "spset",
            spec_id6="sp0003",
            scope_paths=f".aw/records/specs/approved/{sp3.name}",
        )
        p3_rcpt = self.create_conforming_plan(
            "20261001-test-01-pl0006-rcpt.ipd.md",
            "pl0006",
            "spset",
            scope_paths=f".aw/records/specs/approved/{sp3.name}",
        )
        p3_rcpt_orig = p3_rcpt.read_text(encoding="utf-8")
        p3_rcpt_log_orig = (
            self.repo_root / ".aw" / "records" / "meta" / "pl0006.jsonl"
        ).read_text(encoding="utf-8")
        rcpt3 = ipd_lifecycle.receipt_path_for(self.repo_root, "pl0006")
        rcpt3.write_text('{"schema_version": 2, "plan_id": "pl0006"}')

        res3 = support.run_cli_inproc(
            "specs",
            "set",
            "--status",
            "implementing",
            str(sp3),
            "--rewrite-citations",
            cwd=self.repo_root,
        )
        self.assertEqual(
            res3.returncode, 0, f"res3 failed: {res3.stderr}\n{res3.stdout}"
        )
        assert_field(
            p3_norm, "scope_paths", f".aw/records/specs/implementing/{sp3.name}"
        )
        self.assertEqual(p3_rcpt.read_text(encoding="utf-8"), p3_rcpt_orig)
        self.assertEqual(
            (self.repo_root / ".aw" / "records" / "meta" / "pl0006.jsonl").read_text(
                encoding="utf-8"
            ),
            p3_rcpt_log_orig,
        )
        self.assertIn(
            "skipped citation rewrite in .aw/records/plans/pending/20261001-test-01-pl0006-rcpt.ipd.md: live begin receipt present",
            res3.stdout,
        )

    def test_h_rewritten_plan_lints_conforming(self):
        """(h) A rewritten pending plan lints conforming under ipd_lint."""
        from agent_workflows import ipd_lint

        bk = self.create_backlog(
            "20261001-bk0003-01-bk0003-item.backlog.md",
            "bk0003",
            "bkset",
            status="open",
        )
        plan_file = RecordBuilder(self.repo_root).materialize(
            "ipd",
            id6="tst001",
            fields={
                "status": "approved",
                "plan_role": "child",
                "title": "Synthetic Plan",
                "author": "test",
                "set": "bkset",
                "order": 1,
                "scope_paths": f".aw/records/backlog/open/{bk.name}",
                "item_dependencies": "none",
                "work_kind": "chore",
                "priority": "low",
                "from_backlog": "bk0003",
                "approval": "2026-09-30, approved",
                "highest_e_allocated": "01",
            },
            body=(
                "# IPD: Synthetic Plan\n\n"
                "## Concern\n\ntest\n\n"
                "## Scope\n\ntest\n\n"
                "## Goal\ntest\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "- [x] E-01 work item\n"
                "  - Execution state: performed\n\n"
                "## Project conventions discovered (Step 0)\nnone\n\n"
                "## Findings\nnone\n\n"
                "## Proposed changes (ordered, validatable)\nnone\n\n"
                "## Deferred / out of scope (with reason)\nnone\n\n"
                "## Scope check\nnone\n\n"
                "## Required tests / validation\nnone\n\n"
                "## Spec / documentation sync\nnone\n\n"
                "## Open questions\nnone\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [x] V-01 validates E-01\n"
                "  - Observed evidence: verified evidence in test\n"
                "  - Result: pass\n\n"
                "## Approval and execution gate\nnone\n"
            ),
            destination="plans/pending/20261001-bkset-01-tst001-plan.ipd.md",
            events=[
                {
                    "op": "review",
                    "round": 1,
                    "review_kind": "gate",
                    "verdict": "APPROVE",
                    "readiness": "go-pending-approval",
                    "observed_day": "2026-09-30",
                    "reviewer": "test",
                    "message": "APPROVE",
                },
            ],
            overwrite=True,
        )

        res_before = ipd_lint.lint_file(plan_file, checkpoint="pre-transition")
        self.assertTrue(res_before.passing)
        self.assertEqual(res_before.disposition, "conforming")

        res = support.run_cli_inproc(
            "backlog",
            "set",
            "graduated",
            "bk0003",
            "--rewrite-citations",
            "-y",
            cwd=self.repo_root,
        )
        self.assertEqual(res.returncode, 0)
        assert_field(
            plan_file, "scope_paths", f".aw/records/backlog/graduated/{bk.name}"
        )

        res_after = ipd_lint.lint_file(plan_file, checkpoint="pre-transition")
        self.assertTrue(res_after.passing)
        self.assertEqual(res_after.disposition, "conforming")

    def test_i_agent_mode_validates_and_carries_changes(self):
        """(i) Under --agent the output validates as aw.agent/v1 and carries rewrite and skip Change entries."""
        from agent_workflows import ipd_lifecycle

        support.init_repo(self.repo_root)
        (self.repo_root / "dummy").write_text("dummy")
        support.git(self.repo_root, "add", "-A")
        support.git(self.repo_root, "commit", "-m", "init")

        bk = self.create_backlog(
            "20261001-bk0004-01-bk0004-item.backlog.md",
            "bk0004",
            "bkset",
            status="open",
        )
        self.create_conforming_plan(
            "20261001-test-01-pl0007-norm.ipd.md",
            "pl0007",
            "bkset",
            backlog_id6="bk0004",
            scope_paths=f".aw/records/backlog/open/{bk.name}",
        )
        self.create_conforming_plan(
            "20261001-test-01-pl0008-rcpt.ipd.md",
            "pl0008",
            "bkset",
            scope_paths=f".aw/records/backlog/open/{bk.name}",
        )
        rcpt = ipd_lifecycle.receipt_path_for(self.repo_root, "pl0008")
        rcpt.parent.mkdir(parents=True, exist_ok=True)
        rcpt.write_text('{"schema_version": 2, "plan_id": "pl0008"}')

        # Run under --agent
        res_agent = support.run_cli_inproc(
            "backlog",
            "set",
            "graduated",
            "bk0004",
            "--rewrite-citations",
            "--yes",
            "--agent",
            cwd=self.repo_root,
        )
        self.assertEqual(
            res_agent.returncode,
            0,
            f"agent call failed: {res_agent.stderr}\n{res_agent.stdout}",
        )
        payload = json.loads(res_agent.stdout.strip())
        agent_schema.assert_valid_agent_record(payload)

        changes = payload.get("changes", [])
        norm_change = [
            c
            for c in changes
            if c.get("path", "").endswith("pl0007-norm.ipd.md")
            and c.get("kind") == "modify"
        ]
        rcpt_change = [
            c
            for c in changes
            if c.get("path", "").endswith("pl0008-rcpt.ipd.md")
            and c.get("kind") == "modify"
        ]
        self.assertEqual(
            len(norm_change),
            1,
            f"expected modify change for pl0007-norm, got {changes}",
        )
        self.assertEqual(
            len(rcpt_change),
            1,
            f"expected modify change for pl0008-rcpt, got {changes}",
        )

        # Also verify under --json that applied state and detail are recorded
        bk_j = self.create_backlog(
            "20261001-bk0009-01-bk0009-item.backlog.md",
            "bk0009",
            "bkset",
            status="open",
        )
        self.create_conforming_plan(
            "20261001-test-01-pl0010-norm.ipd.md",
            "pl0010",
            "bkset",
            backlog_id6="bk0009",
            scope_paths=f".aw/records/backlog/open/{bk_j.name}",
        )
        self.create_conforming_plan(
            "20261001-test-01-pl0011-rcpt.ipd.md",
            "pl0011",
            "bkset",
            scope_paths=f".aw/records/backlog/open/{bk_j.name}",
        )
        rcpt_j = ipd_lifecycle.receipt_path_for(self.repo_root, "pl0011")
        rcpt_j.parent.mkdir(parents=True, exist_ok=True)
        rcpt_j.write_text('{"schema_version": 2, "plan_id": "pl0011"}')

        res_json = support.run_cli_inproc(
            "backlog",
            "set",
            "graduated",
            "bk0009",
            "--rewrite-citations",
            "--yes",
            "--json",
            cwd=self.repo_root,
        )
        self.assertEqual(res_json.returncode, 0)
        p_json = json.loads(res_json.stdout.strip())
        j_changes = p_json.get("changes", [])
        j_norm = [
            c for c in j_changes if c.get("path", "").endswith("pl0010-norm.ipd.md")
        ][0]
        j_rcpt = [
            c for c in j_changes if c.get("path", "").endswith("pl0011-rcpt.ipd.md")
        ][0]
        self.assertTrue(j_norm.get("applied"))
        self.assertFalse(j_rcpt.get("applied"))
        self.assertIn("live begin receipt present", j_rcpt.get("detail", ""))

    def test_j_commit_includes_rewritten_citing_file(self):
        """(j) With --commit, the rewritten citing pending plan's log is included in the commit."""
        support.init_repo(self.repo_root)

        bk = self.create_backlog(
            "20261001-bk0005-01-bk0005-item.backlog.md",
            "bk0005",
            "bkset",
            status="open",
        )
        self.create_conforming_plan(
            "20261001-test-01-pl0009-plan.ipd.md",
            "pl0009",
            "bkset",
            backlog_id6="bk0005",
            scope_paths=f".aw/records/backlog/open/{bk.name}",
        )

        support.git(self.repo_root, "add", "-A")
        support.git(self.repo_root, "commit", "-m", "init")

        res = support.run_cli_inproc(
            "backlog",
            "set",
            "graduated",
            "bk0005",
            "--rewrite-citations",
            "--commit",
            "-y",
            cwd=self.repo_root,
        )
        self.assertEqual(
            res.returncode, 0, f"commit run failed: {res.stderr}\n{res.stdout}"
        )

        # Verify the commit includes both the relocated item and the rewritten citing plan's log
        stat = support.git(self.repo_root, "log", "-1", "--name-only")
        committed_files = stat.stdout.strip().splitlines()
        self.assertTrue(
            any(f.endswith(".aw/records/meta/pl0009.jsonl") for f in committed_files),
            f"plan metadata log missing from commit: {committed_files}",
        )
        self.assertTrue(
            any(bk.name in f for f in committed_files),
            f"backlog item missing from commit: {committed_files}",
        )


class RefusalMessagePolishAndGateTests(StatusSetTestBase):
    """Pin items 5-8 of E-05 (plan 58hat-yer23)."""

    def test_aw_ipd_set_approved_unready_orchestrator(self):
        RecordBuilder(self.repo_root).materialize(
            "ipd",
            id6="chd001",
            fields={
                "status": "draft",
                "plan_role": "child",
                "title": "Child chd001",
                "author": "test",
                "set": "tstset",
                "order": 1,
                "priority": "medium",
                "work_kind": "chore",
                "highest_e_allocated": "01",
                "scope_paths": "none",
                "item_dependencies": "none",
            },
            body=(
                "# IPD: Child chd001\n\n"
                "## Goal\nGoal.\n\n"
                "## Detailed Implementation Checklist (TODO)\n"
                "- [ ] E-01 item\n"
                "  - Depends on: none\n"
                "  - Expected outcome: done\n"
                "  - Execution state: pending\n\n"
                "## Validation and cross-check (verify before reporting the Set complete)\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: c.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n- None.\n"
            ),
            destination="plans/pending/20261004-tstset-01-chd001-test.ipd.md",
            message="created.",
            overwrite=True,
        )

        RecordBuilder(self.repo_root).materialize(
            "ipd",
            id6="orc001",
            fields={
                "status": "reviewed",
                "plan_role": "orchestrator",
                "title": "Orch orc001",
                "author": "test",
                "set": "tstset",
                "order": 0,
                "priority": "medium",
                "work_kind": "chore",
                "highest_e_allocated": "01",
                "scope_paths": "none",
                "item_dependencies": "none",
                "readiness": "go-pending-approval",
            },
            body=(
                "# IPD: Orch orc001\n\n"
                "## Goal\nGoal.\n\n"
                "## Detailed Implementation Checklist (TODO)\n"
                "- [ ] E-01 CONFIRM chd001 REACHED executed\n"
                "  - Depends on: none\n"
                "  - Expected outcome: done\n"
                "  - Execution state: pending\n\n"
                "## Child IPDs, sequence, and dependencies\n"
                "| Order | Id | Status | Plan | Depends on |\n"
                "|---|---|---|---|---|\n"
                "| 01 | chd001 | pending | .aw/records/plans/pending/20261004-tstset-01-chd001-test.ipd.md | none |\n\n"
                "## Validation and cross-check (verify before reporting the Set complete)\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: c.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n- None.\n"
            ),
            destination="plans/pending/20261004-tstset-00-orc001-test.ipd.md",
            message="reviewed.",
            overwrite=True,
        )

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "orc001",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 1)
        human_out = buf.getvalue()
        self.assertIn(
            "Refusing to set approved for orchestrator orc001 (set tstset):", human_out
        )
        self.assertIn("chd001", human_out)

        buf_agent = io.StringIO()
        with patch("sys.stdout", buf_agent):
            rc_agent = cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "orc001",
                    "--yes",
                    "--agent",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc_agent, 1)
        agent_raw = buf_agent.getvalue()
        self.assertNotIn("\x1b", agent_raw)
        data = json.loads(agent_raw)
        self.assertEqual(data["data"]["target_status"], "approved")
        self.assertIn("finding_codes", data["data"])
        self.assertIn("findings", data["data"])
        self.assertIn("summary", data)

    @pytest.mark.core
    def test_backward_demotion_without_message_human_output(self):
        self.create_plan(
            "20261004-tstset-01-dem001-test.ipd.md",
            "dem001",
            "tstset",
            status="approved",
        )
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "to-review",
                    "dem001",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 2)
        out = buf.getvalue()
        self.assertIn("dem001: approved -> to-review", out)
        self.assertIn("aw ipd set to-review dem001 --message", out)

    @pytest.mark.core
    def test_single_plan_approval_refusal_blocking_question_formatting(self):
        plan = self.create_conforming_plan(
            "20261004-tstset-01-sp0001-test.ipd.md",
            "sp0001",
            "tstset",
            status="to-review",
        )
        text = plan.read_text(encoding="utf-8")
        text += (
            "\n## Open questions\n\n"
            "### OQ-01: What should the default timeout be?\n\n"
            "- Blocking: yes\n- Status: open\n- Owner: test\n"
            "- Resolution or deferral rationale: pending\n"
        )
        plan.write_text(text, encoding="utf-8")

        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "sp0001",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 1)
        out = buf.getvalue()
        self.assertNotIn("..", out)
        self.assertIn("refusing to set approved for plan sp0001:", out)
        self.assertIn("OQ-01: What should the default timeout be?", out)
        self.assertIn("  - an unresolved BLOCKING open question remains", out)

    @pytest.mark.core
    def test_terminal_reopen_and_priority_backstop_multiline_output(self):
        # 1. Terminal reopen
        self.create_plan(
            "20261004-tstset-01-ex0001-test.ipd.md",
            "ex0001",
            "tstset",
            status="executed",
            disposition="executed",
        )
        buf_reopen = io.StringIO()
        with patch("sys.stdout", buf_reopen):
            rc_reopen = cli.main(
                [
                    "ipd",
                    "set",
                    "to-review",
                    "ex0001",
                    "--yes",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc_reopen, 2)
        out_reopen = buf_reopen.getvalue()
        self.assertIn("ex0001: executed -> to-review", out_reopen)
        self.assertIn("aw ipd scaffold", out_reopen)
        self.assertIn("--allow-terminal-reopen", out_reopen)

        # 2. Priority / work-kind backstop
        self.create_conforming_plan(
            "20261004-tstset-02-pr0002-test.ipd.md",
            "pr0002",
            "tstset",
            status="to-review",
            priority="unresolved",
            work_kind="unresolved",
        )

        buf_prio = io.StringIO()
        with patch("sys.stdout", buf_prio):
            rc_prio = cli.main(
                [
                    "ipd",
                    "set",
                    "approved",
                    "pr0002",
                    "--yes",
                    "--allow-open-questions",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc_prio, 1)
        out_prio = buf_prio.getvalue()
        self.assertIn("refusing to set approved for plan pr0002:", out_prio)
        self.assertIn(
            "  - Priority is still the 'unresolved' scaffold sentinel", out_prio
        )
        self.assertIn(
            "  - Work-Kind is still the 'unresolved' scaffold sentinel", out_prio
        )


@pytest.mark.core
class StatusSetScanCoalescingTests(StatusSetTestBase):
    """Behavioral regression tests for inventory and pre-flight scan coalescing."""

    def _stamp_schema_v2(self) -> None:
        cfg_dir = self.repo_root / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
        )

    def test_inventory_unindexed_files_do_not_trigger_quadratic_cached_state_scans(
        self,
    ):
        from agent_workflows import meta_cli, selectors, status_set

        self._stamp_schema_v2()
        # Create tracked plans and build the SQLite cache.
        self.create_plan(
            "20261204-demo-01-trk001-one.ipd.md",
            "trk001",
            "demo",
            status="reviewed",
        )
        self.create_plan(
            "20261204-demo-02-trk002-two.ipd.md",
            "trk002",
            "demo",
            status="reviewed",
        )
        meta_cli.index_rebuild(self.repo_root)

        # Add unindexed markdown files (not in SQLite) to reproduce the miss path.
        untracked_dir = self.repo_root / ".aw" / "records" / "prompts" / "untracked"
        untracked_dir.mkdir(parents=True, exist_ok=True)
        for idx in range(5):
            (
                untracked_dir / f"20261204-note-{idx:02d}-u0000{idx}-note.prompt.md"
            ).write_text(
                f"---\nid: u0000{idx}\nstatus: draft\n---\n# Prompt {idx}\n",
                encoding="utf-8",
            )

        with (
            patch.object(
                status_set,
                "_cached_state_for_path",
                wraps=status_set._cached_state_for_path,
            ) as spy_cached,
            patch.object(
                artifact_meta, "query", wraps=artifact_meta.query
            ) as spy_query,
        ):
            records = status_set.inventory_all_artifacts(self.repo_root)

        found_ids = {r.id6 for r in records if r.id6}
        self.assertIn("trk001", found_ids)
        self.assertIn("trk002", found_ids)
        for idx in range(5):
            self.assertIn(f"u0000{idx}", found_ids)
        self.assertEqual(spy_cached.call_count, 0)
        self.assertLessEqual(spy_query.call_count, 1)
        self.assertIsNone(selectors.current_scan_cache())

    def test_run_set_command_coalesces_freshness_scans_and_closes_scope(self):
        from agent_workflows import meta_cli, selectors

        self._stamp_schema_v2()
        self.create_plan(
            "20261204-demo-01-scn001-one.ipd.md",
            "scn001",
            "demo",
            status="draft",
        )
        self.create_plan(
            "20261204-demo-02-scn002-two.ipd.md",
            "scn002",
            "demo",
            status="draft",
        )
        meta_cli.index_rebuild(self.repo_root)

        buf = io.StringIO()
        with (
            patch("sys.stdout", buf),
            patch.object(
                artifact_meta,
                "check_freshness",
                wraps=artifact_meta.check_freshness,
            ) as spy_fresh,
        ):
            rc = cli.main(
                [
                    "set",
                    "to-review",
                    "scn001",
                    "scn002",
                    "--dry-run",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 0)
        self.assertIn("scn001", buf.getvalue())
        self.assertIn("scn002", buf.getvalue())
        self.assertLessEqual(spy_fresh.call_count, 1)
        self.assertIsNone(selectors.current_scan_cache())


class TestSetNormalizedSelectors(StatusSetTestBase):
    """Covers 13nor-yaz62 E-09 / V-09: selector narrowing on aw set, dest_prefix write isolation,
    positional-selector requirement, and retry command preserving canonical selector flags."""

    def test_set_narrows_targets_and_does_not_write_selector_priority(self) -> None:
        rb = RecordBuilder(self.repo_root)
        p_tr = rb.plan(
            id6="st0001",
            set_name="selgrp",
            order=1,
            slug="plan-tr",
            status="to-review",
            priority="high",
            when="2026-11-20",
        )
        p_dr = rb.plan(
            id6="st0002",
            set_name="selgrp",
            order=2,
            slug="plan-dr",
            status="draft",
            priority="low",
            when="2026-11-21",
        )
        assert isinstance(p_tr, Path) and isinstance(p_dr, Path)

        # Narrowing selgrp by -s to-review transitions ONLY st0001; st0002 stays draft.
        # Passing -p high must filter only and NOT write priority into st0001.
        buf = io.StringIO()
        with patch("sys.stdout", buf), patch("sys.stderr", buf):
            rc = cli.main(
                [
                    "set",
                    "reviewed",
                    "selgrp",
                    "-s",
                    "to-review",
                    "-p",
                    "high",
                    "--yes",
                    "--no-commit",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 0, buf.getvalue())
        assert_field(p_tr, "status", "reviewed")
        assert_field(p_tr, "priority", "high")
        assert_field(p_dr, "status", "draft")
        assert_field(p_dr, "priority", "low")

        # Also prove -p low on a medium-priority plan filters it out rather than overwriting its priority!
        p_med = rb.plan(
            id6="st0003",
            set_name="selgrp2",
            order=1,
            slug="plan-med",
            status="draft",
            priority="medium",
            when="2026-11-22",
        )
        assert isinstance(p_med, Path)
        buf2 = io.StringIO()
        with patch("sys.stdout", buf2), patch("sys.stderr", buf2):
            rc2 = cli.main(
                [
                    "set",
                    "to-review",
                    "selgrp2",
                    "-p",
                    "medium",
                    "--yes",
                    "--no-commit",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc2, 0, buf2.getvalue())
        assert_field(p_med, "status", "to-review")
        # Priority stays medium and no priority-write event was appended from selector -p.
        ctx = artifact_meta.legacy_context(self.repo_root)
        evs = artifact_meta.history("st0003", project_context=ctx)
        self.assertFalse(
            any(
                ev.get("op") == "set" and "priority" in (ev.get("fields") or {})
                for ev in evs
            ),
            evs,
        )

    @pytest.mark.core
    def test_set_flags_without_positional_selector_still_fail(self) -> None:
        buf = io.StringIO()
        with patch("sys.stdout", buf), patch("sys.stderr", buf):
            rc = cli.main(
                ["set", "reviewed", "-s", "to-review", "--dir", str(self.repo_root)]
            )
        self.assertEqual(rc, 2)
        self.assertIn(
            "aw set: at least one target selector (id6, setid, or filename) is required.",
            buf.getvalue(),
        )

    @pytest.mark.core
    def test_set_refused_bulk_write_retry_command_keeps_selector_flags(self) -> None:
        rb = RecordBuilder(self.repo_root)
        rb.plan(
            id6="st0011",
            set_name="blkset",
            order=1,
            slug="blk-one",
            status="to-review",
            when="2026-11-20",
        )
        rb.plan(
            id6="st0012",
            set_name="blkset",
            order=2,
            slug="blk-two",
            status="to-review",
            when="2026-11-21",
        )
        out_buf = io.StringIO()
        with patch("sys.stdout", out_buf), patch("sys.stderr", io.StringIO()):
            rc = cli.main(
                [
                    "set",
                    "reviewed",
                    "blkset",
                    "-s",
                    "to-review",
                    "--json",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 2, out_buf.getvalue())
        payload = json.loads(out_buf.getvalue())
        next_cmds = [a.get("command", "") for a in payload.get("next_actions", [])]
        self.assertTrue(
            any("--status to-review" in cmd and "--yes" in cmd for cmd in next_cmds),
            next_cmds,
        )


class RetiredBannerTests(StatusSetTestBase):
    """Behavioral tests for automatic `> RETIRED YYYY-MM-DD: <reason>` banner on `aw ipd set superseded`."""

    @pytest.mark.core
    def test_superseded_with_message_inserts_retired_banner_and_preserves_mirror(
        self,
    ) -> None:
        import re as _re
        from agent_workflows import artifact_audit

        self.create_plan(
            "20261208-retset-01-ret001-split-source.ipd.md",
            id6="ret001",
            set_id="retset",
            status="reviewed",
            readiness="no-go",
        )
        out = io.StringIO()
        with patch("sys.stdout", out), patch("sys.stderr", out):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "superseded",
                    "ret001",
                    "-m",
                    "split into Set revnew",
                    "--yes",
                    "--no-commit",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 0, out.getvalue())
        sup_path = (
            self.repo_root
            / ".aw"
            / "records"
            / "plans"
            / "superseded"
            / "20261208-retset-01-ret001-split-source.ipd.md"
        )
        self.assertTrue(sup_path.is_file(), f"missing superseded plan at {sup_path}")
        body = sup_path.read_text(encoding="utf-8")
        self.assertTrue(
            body.startswith("---\nid: ret001\nstatus: superseded\n---\n"), body
        )
        self.assertIn("<!-- aw-managed:", body)
        self.assertRegex(
            body,
            r"# IPD: Test Plan ret001\n\n> RETIRED \d{4}-\d{2}-\d{2}: split into Set revnew\n",
        )
        self.assertTrue(artifact_audit._has_retired_banner(sup_path))
        self.assertEqual(
            len(_re.findall(r"(?m)^> RETIRED \d{4}-\d{2}-\d{2}:", body)), 1
        )

    @pytest.mark.core
    def test_superseded_without_message_falls_back_to_superseded_reason(self) -> None:
        from agent_workflows import artifact_audit

        self.create_plan(
            "20261208-retset-02-ret002-no-msg.ipd.md",
            id6="ret002",
            set_id="retset",
            status="to-review",
        )
        out = io.StringIO()
        with patch("sys.stdout", out), patch("sys.stderr", out):
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "superseded",
                    "ret002",
                    "--yes",
                    "--no-commit",
                    "--dir",
                    str(self.repo_root),
                ]
            )
        self.assertEqual(rc, 0, out.getvalue())
        sup_path = (
            self.repo_root
            / ".aw"
            / "records"
            / "plans"
            / "superseded"
            / "20261208-retset-02-ret002-no-msg.ipd.md"
        )
        self.assertTrue(sup_path.is_file())
        body = sup_path.read_text(encoding="utf-8")
        self.assertRegex(
            body,
            r"# IPD: Test Plan ret002\n\n> RETIRED \d{4}-\d{2}-\d{2}: superseded\n",
        )
        self.assertTrue(artifact_audit._has_retired_banner(sup_path))

    def test_superseded_banner_insertion_is_idempotent_on_repeat_call(self) -> None:
        """Not tabulated: tests an idempotence pair across sequential setter invocations."""
        import re as _re
        from agent_workflows import artifact_audit

        self.create_plan(
            "20261208-retset-03-ret003-repeat.ipd.md",
            id6="ret003",
            set_id="retset",
            status="to-review",
        )
        for msg in ("split into Set revnew", "another retirement note"):
            out = io.StringIO()
            with patch("sys.stdout", out), patch("sys.stderr", out):
                rc = cli.main(
                    [
                        "ipd",
                        "set",
                        "superseded",
                        "ret003",
                        "-m",
                        msg,
                        "--yes",
                        "--no-commit",
                        "--dir",
                        str(self.repo_root),
                    ]
                )
            self.assertEqual(rc, 0, out.getvalue())

        sup_path = (
            self.repo_root
            / ".aw"
            / "records"
            / "plans"
            / "superseded"
            / "20261208-retset-03-ret003-repeat.ipd.md"
        )
        body = sup_path.read_text(encoding="utf-8")
        self.assertEqual(
            len(_re.findall(r"(?m)^> RETIRED \d{4}-\d{2}-\d{2}:", body)), 1, body
        )
        self.assertRegex(body, r"> RETIRED \d{4}-\d{2}-\d{2}: split into Set revnew")
        self.assertTrue(artifact_audit._has_retired_banner(sup_path))


if __name__ == "__main__":
    unittest.main()
