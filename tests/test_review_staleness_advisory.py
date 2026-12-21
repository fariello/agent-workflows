"""Regression and integration tests for IPD review staleness advisory (IPD 45hes-hab67).

Tests the pure predicate, bulk git index resolver, and all four advisory surfaces:
1. Pure predicate: review_staleness_from_texts
2. Bulk git index: review_staleness_index
3. check.ipd-review-may-be-stale diagnostic in `aw check plans`
4. Passing advisory in `aw ipd lint`
5. Non-refusing warning in `aw ipd set approved` (human mode stderr and agent mode warnings)
6. `review_stale` field and `[stale-review]` board marker in `aw attention` (schema_version 5)
"""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from agent_workflows import agent_schema
from agent_workflows import artifact_core
from agent_workflows import artifact_meta
from agent_workflows import check_engine
from agent_workflows import cli as aw_cli
from agent_workflows import ipd_lint
from agent_workflows import review_basis
from agent_workflows.plan_readiness import (
    clear_review_staleness_cache,
    review_contract_diff,
    review_staleness_from_texts,
    review_staleness_index,
)
from tests.record_builder import RecordBuilder, assert_field

REPO_ROOT = Path(__file__).resolve().parent.parent

BASE_PLAN_BODY_TEMPLATE = """## Goal
Goal for {id6}.

## Detailed Implementation Checklist (TODO)
### Task group 1: work
- [ ] E-01 Work item for {id6}
{e01_extra}  - Depends on: none
  - Expected outcome: done
  - Execution state: pending

## Project conventions discovered (Step 0)
None.

## Findings
None.
{findings_extra}
## Proposed changes (ordered, validatable)
None.

## Deferred / out of scope (with reason)
None.

## Scope check
None.

## Required tests / validation
None.

## Spec / documentation sync
None.

## Open questions
None.

## Validation and cross-check (verify before reporting done)
- [ ] V-01 validates E-01
  - Required evidence: check.
  - Observed evidence:
  - Result: pending

## Approval and execution gate
- Size assessment: standard
- Cohesion rationale: not required
"""


def _write_plan_disk(
    root: Path,
    *,
    id6: str = "test01",
    order: int = 1,
    slug: str = "test",
    status: str = "reviewed",
    e01_extra: str = "",
    findings_extra: str = "",
    open_questions: str = "None.\n",
    readiness: str | None = None,
    extra_history: list[str] | None = None,
) -> Path:
    if readiness is None:
        eff_readiness: str | None = (
            "go-pending-approval" if status in ("reviewed", "approved") else None
        )
    elif readiness:
        eff_readiness = readiness
    else:
        eff_readiness = None

    if status in ("reviewed", "approved"):
        history_entries = ["- 2026-10-15 /plan-review (reviewer): APPROVE"]
    else:
        history_entries = [f"- 2026-10-15 {status} (author): created."]
    if extra_history:
        history_entries.extend(extra_history)

    body = BASE_PLAN_BODY_TEMPLATE.format(
        id6=id6,
        e01_extra=e01_extra,
        findings_extra=findings_extra,
    )
    return Path(
        RecordBuilder(root).plan(
            id6=id6,
            title=f"Test {id6}",
            when="2026-10-15",
            status=status,
            work_kind="chore",
            priority="medium",
            set="test",
            order=order,
            slug=slug,
            scope_paths="README.md",
            item_dependencies="none",
            author="test",
            highest_e_allocated="01",
            readiness=eff_readiness,
            history=history_entries,
            body=body,
            open_questions=open_questions,
            raw_fields={
                "Concern": f"Test concern for {id6}.",
                "Scope": f"Test scope for {id6}.",
            },
        )
    )


def _make_plan_text(
    id6: str = "test01",
    status: str = "reviewed",
    e01_extra: str = "",
    findings_extra: str = "",
    open_questions: str = "None.\n",
    readiness: str | None = None,
    extra_history: list[str] | None = None,
) -> str:
    if readiness is None:
        eff_readiness: str | None = (
            "go-pending-approval" if status in ("reviewed", "approved") else None
        )
    elif readiness:
        eff_readiness = readiness
    else:
        eff_readiness = None

    if status in ("reviewed", "approved"):
        history_entries = ["- 2026-10-15 /plan-review (reviewer): APPROVE"]
    else:
        history_entries = [f"- 2026-10-15 {status} (author): created."]
    if extra_history:
        history_entries.extend(extra_history)

    body = BASE_PLAN_BODY_TEMPLATE.format(
        id6=id6,
        e01_extra=e01_extra,
        findings_extra=findings_extra,
    )
    return str(
        RecordBuilder().plan(
            id6=id6,
            title=f"Test {id6}",
            when="2026-10-15",
            status=status,
            work_kind="chore",
            priority="medium",
            set="test",
            order=1,
            scope_paths="README.md",
            item_dependencies="none",
            author="test",
            highest_e_allocated="01",
            readiness=eff_readiness,
            history=history_entries,
            body=body,
            open_questions=open_questions,
            raw_fields={
                "Concern": f"Test concern for {id6}.",
                "Scope": f"Test scope for {id6}.",
            },
            text_only=True,
        )
    )


class TestPurePredicate(unittest.TestCase):
    """Test pure predicate review_staleness_from_texts."""

    def test_answered_blocking_question(self):
        oq_open = (
            "### OQ-01: Should we do X?\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: pending.\n"
        )
        oq_resolved = (
            "### OQ-01: Should we do X?\n"
            "- Blocking: yes\n"
            "- Status: resolved\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: resolved 2026-10-15.\n"
        )
        t_rev = _make_plan_text(open_questions=oq_open)
        t_cur = _make_plan_text(open_questions=oq_resolved)

        res = review_staleness_from_texts(t_rev, t_cur, "a" * 40)
        self.assertIsNotNone(res)
        assert res is not None
        self.assertEqual(res.reasons, ("answered-blocking-question",))
        self.assertEqual(res.reviewed_commit, "a" * 40)
        self.assertEqual(res.question_ids, ("OQ-01",))

    def test_substantive_edit_frozen_region(self):
        t_rev = _make_plan_text(e01_extra="")
        t_cur = _make_plan_text(e01_extra="  continuation line requirement details\n")

        res = review_staleness_from_texts(t_rev, t_cur, "b" * 40)
        self.assertIsNotNone(res)
        assert res is not None
        self.assertEqual(res.reasons, ("substantive-edit",))
        self.assertEqual(res.reviewed_commit, "b" * 40)
        self.assertEqual(res.question_ids, ())

    def test_both_reasons(self):
        oq_open = (
            "### OQ-01: Should we do X?\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: pending.\n"
        )
        oq_resolved = (
            "### OQ-01: Should we do X?\n"
            "- Blocking: yes\n"
            "- Status: resolved\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: resolved.\n"
        )
        t_rev = _make_plan_text(open_questions=oq_open, e01_extra="")
        t_cur = _make_plan_text(
            open_questions=oq_resolved, e01_extra="  continuation line extra\n"
        )

        res = review_staleness_from_texts(t_rev, t_cur, "c" * 40)
        self.assertIsNotNone(res)
        assert res is not None
        self.assertEqual(
            res.reasons, ("answered-blocking-question", "substantive-edit")
        )
        self.assertEqual(res.question_ids, ("OQ-01",))

    def test_non_blocking_oq_answered_is_not_stale(self):
        oq_open = (
            "### OQ-01: Non-blocking question\n"
            "- Blocking: no\n"
            "- Status: open\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: pending.\n"
        )
        oq_resolved = (
            "### OQ-01: Non-blocking question\n"
            "- Blocking: no\n"
            "- Status: resolved\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: resolved.\n"
        )
        t_rev = _make_plan_text(open_questions=oq_open)
        t_cur = _make_plan_text(open_questions=oq_resolved)

        res = review_staleness_from_texts(t_rev, t_cur, "d" * 40)
        self.assertIsNone(res)

    def test_non_substantive_edits_not_stale(self):
        # 1. Workflow history addition
        t_rev = _make_plan_text()
        t_cur_hist = _make_plan_text(extra_history=["- 2026-10-16 note (human): note."])
        self.assertIsNone(review_staleness_from_texts(t_rev, t_cur_hist, "e" * 40))

        # 2. Checkbox-only edit
        t_cur_cb = t_rev.replace("- [ ] E-01", "- [x] E-01")
        self.assertIsNone(review_staleness_from_texts(t_rev, t_cur_cb, "e" * 40))

        # 3. Execution state-only edit
        t_cur_st = t_rev.replace(
            "Execution state: pending", "Execution state: performed"
        )
        self.assertIsNone(review_staleness_from_texts(t_rev, t_cur_st, "e" * 40))

        # 4. Findings-only edit
        t_cur_find = _make_plan_text(findings_extra="| F-1 | Finding | Evidence |\n")
        self.assertIsNone(review_staleness_from_texts(t_rev, t_cur_find, "e" * 40))

        # 5. Exact same text
        self.assertIsNone(review_staleness_from_texts(t_rev, t_rev, "e" * 40))


class TestBulkIndexResolver(unittest.TestCase):
    """Test review_staleness_index against a git repo and non-git directory."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="aw_test_staleness_index_")
        self.root = Path(self.temp_dir)
        subprocess.run(
            ["git", "init", "-b", "main", str(self.root)],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Test Author"], cwd=self.root, check=True
        )
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"],
            cwd=self.root,
            check=True,
        )

        self.pending_dir = self.root / ".aw" / "records" / "plans" / "pending"
        self.pending_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_stale_plan_detected_and_options(self):
        # Plan 1: reviewed with open blocking OQ
        oq_open = (
            "### OQ-01: Blocking question\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: pending.\n"
        )
        plan1_path = self.pending_dir / "20261015-test-01-stale1-test-plan.ipd.md"
        plan1_path.write_text(
            _make_plan_text(id6="stale1", status="reviewed", open_questions=oq_open)
        )

        # Plan 2: to-review plan (should be omitted)
        plan2_path = self.pending_dir / "20261015-test-02-torev1-test-plan.ipd.md"
        plan2_path.write_text(
            _make_plan_text(id6="torev1", status="to-review", open_questions=oq_open)
        )

        # Commit initial versions of plan1 and plan2 with plan-review: subject prefix
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-m", "plan-review: harden stale1 and torev1"],
            cwd=self.root,
            check=True,
        )

        # Plan 3: reviewed but commit subject does NOT start with 'plan-review:'
        plan3_path = self.pending_dir / "20261015-test-03-norev1-test-plan.ipd.md"
        plan3_path.write_text(
            _make_plan_text(id6="norev1", status="reviewed", open_questions=oq_open)
        )
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-m", "feat: add unreviewed plan norev1"],
            cwd=self.root,
            check=True,
        )

        # Now answer OQ-01 in plan1 and plan3
        oq_resolved = (
            "### OQ-01: Blocking question\n"
            "- Blocking: yes\n"
            "- Status: resolved\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: resolved.\n"
        )
        plan1_path.write_text(
            _make_plan_text(id6="stale1", status="reviewed", open_questions=oq_resolved)
        )
        plan3_path.write_text(
            _make_plan_text(id6="norev1", status="reviewed", open_questions=oq_resolved)
        )
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-m", "resolve OQs"], cwd=self.root, check=True
        )

        # Query index
        idx = review_staleness_index(self.root, [plan1_path, plan2_path, plan3_path])

        # plan1 must be flagged
        key1 = ".aw/records/plans/pending/20261015-test-01-stale1-test-plan.ipd.md"
        self.assertIn(key1, idx)
        self.assertEqual(idx[key1].reasons, ("answered-blocking-question",))
        self.assertEqual(idx[key1].question_ids, ("OQ-01",))

        # plan2 (to-review) must be omitted
        key2 = ".aw/records/plans/pending/20261015-test-02-torev1-test-plan.ipd.md"
        self.assertNotIn(key2, idx)

        # plan3 (no plan-review commit) must be omitted
        key3 = ".aw/records/plans/pending/20261015-test-03-norev1-test-plan.ipd.md"
        self.assertNotIn(key3, idx)

    def test_renamed_plan_omitted(self):
        # A plan renamed since review has no plan-review: commit under its current path
        # without --follow, so it is omitted.
        oq_open = (
            "### OQ-01: Blocking question\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: pending.\n"
        )
        old_path = self.pending_dir / "20261015-test-01-renam1-old-name.ipd.md"
        old_path.write_text(
            _make_plan_text(id6="renam1", status="reviewed", open_questions=oq_open)
        )
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-m", "plan-review: harden renam1"],
            cwd=self.root,
            check=True,
        )

        new_path = self.pending_dir / "20261015-test-01-renam1-new-name.ipd.md"
        subprocess.run(
            ["git", "mv", str(old_path), str(new_path)], cwd=self.root, check=True
        )

        # Resolve OQ
        oq_resolved = (
            "### OQ-01: Blocking question\n"
            "- Blocking: yes\n"
            "- Status: resolved\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: resolved.\n"
        )
        new_path.write_text(
            _make_plan_text(id6="renam1", status="reviewed", open_questions=oq_resolved)
        )
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-m", "rename and resolve"], cwd=self.root, check=True
        )

        idx = review_staleness_index(self.root, [new_path])
        key = ".aw/records/plans/pending/20261015-test-01-renam1-new-name.ipd.md"
        self.assertNotIn(key, idx)

    def test_cache_invalidation_on_mtime_change_and_clear(self):
        clear_review_staleness_cache(repo_root=self.root)
        oq_open = (
            "### OQ-01: Blocking question\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: pending.\n"
        )
        plan_path = self.pending_dir / "20261015-test-01-cacht1-test-plan.ipd.md"
        plan_path.write_text(
            _make_plan_text(id6="cacht1", status="reviewed", open_questions=oq_open)
        )
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-m", "plan-review: harden cacht1"],
            cwd=self.root,
            check=True,
        )

        # 1. Unmodified plan: not stale, result cached
        key = ".aw/records/plans/pending/20261015-test-01-cacht1-test-plan.ipd.md"
        idx1 = review_staleness_index(self.root, [plan_path])
        self.assertNotIn(key, idx1)

        # 2. Repeated call returns same cached result
        idx2 = review_staleness_index(self.root, [plan_path])
        self.assertNotIn(key, idx2)

        # 3. Modify plan file (resolving OQ-01) -> mtime changes -> cache invalidated
        oq_resolved = (
            "### OQ-01: Blocking question\n"
            "- Blocking: yes\n"
            "- Status: resolved\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: resolved.\n"
        )
        plan_path.write_text(
            _make_plan_text(id6="cacht1", status="reviewed", open_questions=oq_resolved)
        )
        idx3 = review_staleness_index(self.root, [plan_path])
        self.assertIn(key, idx3)
        self.assertEqual(idx3[key].reasons, ("answered-blocking-question",))

        # 4. Repeated call with modified mtime serves cached stale result
        idx4 = review_staleness_index(self.root, [plan_path])
        self.assertIn(key, idx4)
        self.assertEqual(idx4[key].reasons, ("answered-blocking-question",))

        # 5. Clear cache explicitly and ensure fresh lookup works
        clear_review_staleness_cache(repo_root=self.root)
        idx5 = review_staleness_index(self.root, [plan_path])
        self.assertIn(key, idx5)
        self.assertEqual(idx5[key].reasons, ("answered-blocking-question",))

    def test_non_git_directory_returns_empty_dict(self):
        with tempfile.TemporaryDirectory() as td:
            non_git = Path(td)
            plan_path = (
                non_git
                / ".aw"
                / "records"
                / "plans"
                / "pending"
                / "20261015-test-01-nogit1-test.ipd.md"
            )
            plan_path.parent.mkdir(parents=True)
            plan_path.write_text(_make_plan_text(id6="nogit1", status="reviewed"))
            idx = review_staleness_index(non_git, [plan_path])
            self.assertEqual(idx, {})


class TestCliSurfaces(unittest.TestCase):
    """Subprocess CLI tests for aw check plans, aw ipd lint, aw ipd set approved, aw attention."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="aw_test_cli_surfaces_")
        self.root = Path(self.temp_dir)
        subprocess.run(
            ["git", "init", "-b", "main", str(self.root)],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Test Author"], cwd=self.root, check=True
        )
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"],
            cwd=self.root,
            check=True,
        )

        self.pending_dir = self.root / ".aw" / "records" / "plans" / "pending"
        self.pending_dir.mkdir(parents=True, exist_ok=True)

        self.env = dict(os.environ)
        self.env["PYTHONPATH"] = str(REPO_ROOT)
        self.env["AW_NO_REEXEC"] = "1"

        # Create two plans:
        # stale1: reviewed with open blocking OQ, then OQ resolved after review commit
        # twin01: non-stale twin, reviewed and untouched after review commit
        oq_open = (
            "### OQ-01: Blocking question\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: pending.\n"
        )
        self.stale_path = _write_plan_disk(
            self.root,
            id6="stale1",
            order=1,
            slug="test-stale",
            status="reviewed",
            open_questions=oq_open,
        )

        self.twin_path = _write_plan_disk(
            self.root,
            id6="twin01",
            order=2,
            slug="test-twin",
            status="reviewed",
            open_questions="None.\n",
        )

        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-m", "plan-review: harden stale1 and twin01"],
            cwd=self.root,
            check=True,
        )

        # Now answer OQ in stale1 and commit
        oq_resolved = (
            "### OQ-01: Blocking question\n"
            "- Blocking: yes\n"
            "- Status: resolved\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: resolved 2026-10-15.\n"
        )
        self.stale_path.write_text(
            self.stale_path.read_text(encoding="utf-8").replace(oq_open, oq_resolved),
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-m", "resolve OQ in stale1"], cwd=self.root, check=True
        )

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_check_plans_agent_diagnostic_and_contrastive_pair(self):
        # 1. Rule registration severity is info
        spec = check_engine.rule_spec("check.ipd-review-may-be-stale")
        self.assertEqual(spec.severity, "info")

        # 2. Run aw check plans --agent
        cmd = [sys.executable, "-m", "agent_workflows", "check", "plans", "--agent"]
        res = subprocess.run(
            cmd, cwd=self.root, env=self.env, capture_output=True, text=True
        )
        self.assertEqual(
            res.returncode, 0, f"check plans failed: {res.stderr}\nstdout: {res.stdout}"
        )

        # Parse json result
        res_data = json.loads(res.stdout)
        self.assertEqual(res_data.get("outcome"), "conforms")
        diags = res_data.get("diagnostics", [])

        stale_diags = [
            d for d in diags if d.get("rule") == "check.ipd-review-may-be-stale"
        ]
        self.assertTrue(len(stale_diags) >= 1)
        stale_diag = stale_diags[0]
        self.assertIn("stale1", stale_diag.get("location", ""))

        # Check recovery command via --json
        cmd_json = [sys.executable, "-m", "agent_workflows", "check", "plans", "--json"]
        res_json = subprocess.run(
            cmd_json, cwd=self.root, env=self.env, capture_output=True, text=True
        )
        self.assertEqual(res_json.returncode, 0)
        data_json = json.loads(res_json.stdout)
        json_stale = [
            d
            for d in data_json.get("diagnostics", [])
            if d.get("rule") == "check.ipd-review-may-be-stale"
        ]
        self.assertTrue(len(json_stale) >= 1)
        self.assertEqual(json_stale[0].get("fix"), "aw oc review stale1 --yes")

        # 3. Contrastive pair on artifact_core.drift_exit_code
        from agent_workflows.artifact_core import Drift

        real_drift = [
            Drift(
                rule=d.get("rule", ""),
                location=d.get("location", ""),
                detail=d.get("detail", ""),
                severity="info",
            )
            for d in diags
        ]
        drift_without_stale = [
            d for d in real_drift if d.rule != "check.ipd-review-may-be-stale"
        ]

        rc_with = artifact_core.drift_exit_code(real_drift)
        rc_without = artifact_core.drift_exit_code(drift_without_stale)
        self.assertEqual(rc_with, 0)
        self.assertEqual(rc_without, 0)
        self.assertEqual(rc_with, rc_without)

    def test_ipd_lint_author_phase_advisory(self):
        # 1. Programmatic lint_file API
        from agent_workflows import ipd_lint

        lint_res = ipd_lint.lint_file(self.stale_path, checkpoint="author")
        self.assertEqual(lint_res.disposition, "conforming")
        advs = [
            a for a in lint_res.advisories if a.code == "check.ipd-review-may-be-stale"
        ]
        self.assertTrue(len(advs) >= 1)
        self.assertIn("aw oc review stale1 --yes", advs[0].message)

        # 2. CLI subprocess in agent mode
        cmd = [
            sys.executable,
            "-m",
            "agent_workflows",
            "ipd",
            "lint",
            str(self.stale_path),
            "--phase",
            "author",
            "--agent",
            "--verbose",
        ]
        res = subprocess.run(
            cmd, cwd=self.root, env=self.env, capture_output=True, text=True
        )
        self.assertEqual(
            res.returncode, 0, f"ipd lint failed: {res.stderr}\nstdout: {res.stdout}"
        )

        data = json.loads(res.stdout)
        self.assertEqual(data.get("exit"), 0)
        self.assertIn(data.get("outcome"), ("clean", "conforms"))
        diags = data.get("diagnostics", [])
        stale_adv = [
            d for d in diags if d.get("rule") == "check.ipd-review-may-be-stale"
        ]
        self.assertTrue(len(stale_adv) >= 1)
        self.assertIn("aw oc review stale1 --yes", stale_adv[0].get("detail", ""))

    def test_ipd_set_approved_human_and_agent_modes(self):
        # Human mode on stale1: exits 0, stderr carries warning, status becomes approved
        cmd_stale = [
            sys.executable,
            "-m",
            "agent_workflows",
            "ipd",
            "set",
            "approved",
            "stale1",
            "--by-human",
        ]
        res_stale = subprocess.run(
            cmd_stale, cwd=self.root, env=self.env, capture_output=True, text=True
        )
        self.assertEqual(
            res_stale.returncode, 0, f"set approved failed: {res_stale.stderr}"
        )
        self.assertIn("review may be stale for stale1", res_stale.stderr)
        self.assertIn("aw oc review stale1 --yes", res_stale.stderr)
        assert_field(self.stale_path, "status", "approved")

        # Human mode on non-stale twin01: exits 0, stderr does NOT carry warning, status becomes approved
        cmd_twin = [
            sys.executable,
            "-m",
            "agent_workflows",
            "ipd",
            "set",
            "approved",
            "twin01",
            "--by-human",
        ]
        res_twin = subprocess.run(
            cmd_twin, cwd=self.root, env=self.env, capture_output=True, text=True
        )
        self.assertEqual(
            res_twin.returncode, 0, f"set approved twin failed: {res_twin.stderr}"
        )
        self.assertNotIn("review may be stale", res_twin.stderr)
        assert_field(self.twin_path, "status", "approved")

        # Agent mode on another stale plan (stale2):
        oq_open = (
            "### OQ-01: Blocking question\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: pending.\n"
        )
        stale2_path = _write_plan_disk(
            self.root,
            id6="stale2",
            order=3,
            slug="test-stale2",
            status="reviewed",
            open_questions=oq_open,
        )
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-m", "plan-review: harden stale2"],
            cwd=self.root,
            check=True,
        )

        oq_resolved = (
            "### OQ-01: Blocking question\n"
            "- Blocking: yes\n"
            "- Status: resolved\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: resolved.\n"
        )
        stale2_path.write_text(
            stale2_path.read_text(encoding="utf-8").replace(oq_open, oq_resolved),
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-m", "resolve OQ in stale2"], cwd=self.root, check=True
        )

        cmd_agent = [
            sys.executable,
            "-m",
            "agent_workflows",
            "ipd",
            "set",
            "approved",
            "stale2",
            "--by-human",
            "--agent",
            "--verbose",
            "--yes",
        ]
        res_agent = subprocess.run(
            cmd_agent, cwd=self.root, env=self.env, capture_output=True, text=True
        )
        self.assertEqual(
            res_agent.returncode,
            0,
            f"agent set approved failed: {res_agent.stderr}\nstdout: {res_agent.stdout}",
        )
        agent_data = json.loads(res_agent.stdout)
        diags = agent_data.get("diagnostics", [])
        stale_diags = [
            d for d in diags if "review may be stale for stale2" in d.get("detail", "")
        ]
        self.assertTrue(len(stale_diags) >= 1)
        assert_field(stale2_path, "status", "approved")

    def test_attention_format_json_and_board(self):
        # 1. aw attention --format json
        cmd_json = [
            sys.executable,
            "-m",
            "agent_workflows",
            "attention",
            "--format",
            "json",
        ]
        res_json = subprocess.run(
            cmd_json, cwd=self.root, env=self.env, capture_output=True, text=True
        )
        self.assertEqual(
            res_json.returncode, 0, f"attention json failed: {res_json.stderr}"
        )
        from agent_workflows import attention as _att

        data = json.loads(res_json.stdout)
        self.assertEqual(data.get("schema_version"), _att.SCHEMA_VERSION)

        items = data.get("items", [])
        stale_item = next((it for it in items if it.get("id") == "stale1"), None)
        twin_item = next((it for it in items if it.get("id") == "twin01"), None)

        self.assertIsNotNone(stale_item)
        assert stale_item is not None
        self.assertEqual(stale_item.get("review_stale"), ["answered-blocking-question"])

        self.assertIsNotNone(twin_item)
        assert twin_item is not None
        self.assertEqual(twin_item.get("review_stale"), [])

        # 2. aw attention board rendering
        cmd_board = [sys.executable, "-m", "agent_workflows", "attention"]
        res_board = subprocess.run(
            cmd_board, cwd=self.root, env=self.env, capture_output=True, text=True
        )
        self.assertEqual(
            res_board.returncode, 0, f"attention board failed: {res_board.stderr}"
        )
        self.assertIn("[stale-review]", res_board.stdout)


def _init_temp_git_repo(prefix: str) -> Path:
    root = Path(tempfile.mkdtemp(prefix=prefix))
    subprocess.run(
        ["git", "init", "-b", "main", str(root)],
        check=True,
        capture_output=True,
    )
    subprocess.run(["git", "config", "user.name", "Test Author"], cwd=root, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=root, check=True
    )
    (root / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (root / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    return root


def _git_commit_all(root: Path, message: str) -> str:
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(
        ["git", "commit", "-m", message], cwd=root, check=True, capture_output=True
    )
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _run_cli_inproc(argv: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = aw_cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _write_v2_plan(
    root: Path,
    *,
    id6: str,
    set_id: str = "rrux",
    order: int = 1,
    slug: str = "plan",
    status: str = "reviewed",
    scope_paths: str = "README.md",
    e01_extra: str = "",
    open_questions: str = "None.\n",
    item_dependencies: str = "none",
) -> Path:
    eff_readiness = (
        "go-pending-approval" if status in ("reviewed", "approved") else None
    )
    history_entries = (
        ["- 2026-10-15 /plan-review (reviewer): APPROVE"]
        if status in ("reviewed", "approved")
        else [f"- 2026-10-15 {status} (author): created."]
    )
    body = BASE_PLAN_BODY_TEMPLATE.format(
        id6=id6, e01_extra=e01_extra, findings_extra=""
    )
    return Path(
        RecordBuilder(root).plan(
            id6=id6,
            title=f"Test {id6}",
            when="2026-10-15",
            status=status,
            work_kind="chore",
            priority="medium",
            set=set_id,
            order=order,
            slug=slug,
            scope_paths=scope_paths,
            item_dependencies=item_dependencies,
            author="test",
            highest_e_allocated="01",
            readiness=eff_readiness,
            history=history_entries,
            body=body,
            open_questions=open_questions,
            raw_fields={
                "Concern": f"Test concern for {id6}.",
                "Scope": f"Test scope for {id6}.",
            },
        )
    )


class TestHumanApprovalBaselineAndCache(unittest.TestCase):
    """E-01 behavioral tests: human-attested approval baseline and SQLite cache invalidation."""

    def setUp(self):
        self.root = _init_temp_git_repo("aw_test_e01_baseline_")

    def tearDown(self):
        clear_review_staleness_cache(repo_root=self.root)
        shutil.rmtree(self.root, ignore_errors=True)

    def test_committed_human_approval_clears_staleness_after_warm_cache_and_retriggers_on_later_edit(
        self,
    ):
        plan_path = _write_v2_plan(self.root, id6="aprv01", status="reviewed")
        rel = plan_path.resolve().relative_to(self.root.resolve()).as_posix()
        _git_commit_all(self.root, "plan-review: harden aprv01")

        # Edit plan substantively -> stale.
        plan_path.write_text(
            plan_path.read_text(encoding="utf-8").replace(
                "- [ ] E-01 Work item for aprv01\n",
                "- [ ] E-01 Work item for aprv01\n  added requirement detail\n",
            ),
            encoding="utf-8",
        )
        _git_commit_all(self.root, "docs: edit E-01 after review")
        stale_before = review_staleness_index(self.root, [plan_path])
        self.assertIn(rel, stale_before)
        self.assertEqual(stale_before[rel].reasons, ("substantive-edit",))

        # Uncommitted --by-human approval does NOT clear staleness, and warms SQLite cache.
        rc, _out, _err = _run_cli_inproc(
            [
                "set",
                "approved",
                "aprv01",
                "--by-human",
                "--no-commit",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc, 0)
        stale_uncommitted = review_staleness_index(self.root, [plan_path])
        self.assertIn(rel, stale_uncommitted)

        # Clear ONLY in-memory dict (keeping persistent SQLite row warm), then commit under
        # a non-plan-review subject without touching file mtimes/sizes.
        from agent_workflows import plan_readiness as _pr

        _pr._STALENESS_CACHE.clear()
        approval_sha = _git_commit_all(self.root, "chore(plans): set status approved")
        stale_after_commit = review_staleness_index(self.root, [plan_path])
        self.assertNotIn(rel, stale_after_commit)

        # A later .ipd.md-only edit commit makes it stale again with reviewed_commit == approval_sha
        # (proving the .ipd.md-only commit does not hijack the unchanged approval log blob).
        plan_path.write_text(
            plan_path.read_text(encoding="utf-8").replace(
                "  added requirement detail\n",
                "  second substantive edit after approval\n",
            ),
            encoding="utf-8",
        )
        _git_commit_all(self.root, "docs: edit plan body only")
        stale_again = review_staleness_index(self.root, [plan_path])
        self.assertIn(rel, stale_again)
        self.assertEqual(stale_again[rel].reviewed_commit, approval_sha)
        self.assertEqual(stale_again[rel].reasons, ("substantive-edit",))

    def test_non_human_log_commit_does_not_advance_baseline(self):
        plan_path = _write_v2_plan(self.root, id6="nohum1", status="approved")
        rel = plan_path.resolve().relative_to(self.root.resolve()).as_posix()
        pr_sha = _git_commit_all(self.root, "plan-review: harden nohum1")

        # Edit plan substantively -> stale.
        plan_path.write_text(
            plan_path.read_text(encoding="utf-8").replace(
                "- [ ] E-01 Work item for nohum1\n",
                "- [ ] E-01 Work item for nohum1\n  substantive edit\n",
            ),
            encoding="utf-8",
        )
        # Append a log note WITHOUT by_human=True and commit both.
        ctx = artifact_meta.legacy_context(self.root)
        artifact_meta.append(
            "nohum1",
            [{"op": "note", "message": "automated note without human"}],
            project_context=ctx,
            actor={"tool": "aw test"},
            by_human=False,
        )
        _git_commit_all(self.root, "chore(plans): automated note")
        stale = review_staleness_index(self.root, [plan_path])
        self.assertIn(rel, stale)
        self.assertEqual(stale[rel].reviewed_commit, pr_sha)

    def test_plan_without_plan_review_commit_stays_silent_after_approval(self):
        plan_path = _write_v2_plan(self.root, id6="nopr01", status="reviewed")
        rel = plan_path.resolve().relative_to(self.root.resolve()).as_posix()
        _git_commit_all(self.root, "feat: add plan without plan-review prefix")
        rc, _out, _err = _run_cli_inproc(
            [
                "set",
                "approved",
                "nopr01",
                "--by-human",
                "--no-commit",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc, 0)
        _git_commit_all(self.root, "chore(plans): set status approved")
        plan_path.write_text(
            plan_path.read_text(encoding="utf-8").replace(
                "- [ ] E-01 Work item for nopr01\n",
                "- [ ] E-01 Work item for nopr01\n  edited without prior review commit\n",
            ),
            encoding="utf-8",
        )
        _git_commit_all(self.root, "docs: edit nopr01")
        self.assertNotIn(rel, review_staleness_index(self.root, [plan_path]))

    def test_legacy_bullet_format_approval_baseline_fallback(self):
        plan_path = (
            self.root
            / ".aw"
            / "records"
            / "plans"
            / "pending"
            / "20261015-leg-01-leg001-legacy.ipd.md"
        )
        base_text = (
            "# IPD: Legacy leg001\n\n"
            "- Id: leg001\n"
            "- Set: leg\n"
            "- Order: 1\n"
            "- Kind: child\n"
            "- Status: reviewed\n"
            "- Readiness: go-pending-approval\n"
            "- Scope-Paths: README.md\n\n"
            "## Detailed Implementation Checklist (TODO)\n"
            "- [ ] E-01 Original legacy item\n"
            "  - Depends on: none\n"
            "  - Expected outcome: ok\n"
            "  - Execution state: pending\n\n"
            "## Workflow history\n"
            "- 2026-10-15 /plan-review (reviewer): APPROVE\n"
        )
        plan_path.write_text(base_text, encoding="utf-8")
        rel = plan_path.resolve().relative_to(self.root.resolve()).as_posix()
        _git_commit_all(self.root, "plan-review: harden leg001")

        # Edit E-01 -> stale.
        edited = base_text.replace("Original legacy item", "Updated legacy item")
        plan_path.write_text(edited, encoding="utf-8")
        _git_commit_all(self.root, "docs: edit legacy E-01")
        self.assertIn(rel, review_staleness_index(self.root, [plan_path]))

        # Legacy --by-human approval commit -> clean.
        approved_text = edited.replace(
            "- Status: reviewed", "- Status: approved"
        ).replace(
            "## Workflow history\n",
            "## Workflow history\n- 2026-10-16 approved (aw set, --by-human): status set to approved\n",
        )
        plan_path.write_text(approved_text, encoding="utf-8")
        apprv_sha = _git_commit_all(self.root, "chore(plans): set status approved")
        self.assertNotIn(rel, review_staleness_index(self.root, [plan_path]))

        # Later edit -> stale again since apprv_sha.
        plan_path.write_text(
            approved_text.replace("Updated legacy item", "Second edit legacy item"),
            encoding="utf-8",
        )
        _git_commit_all(self.root, "docs: second edit")
        stale2 = review_staleness_index(self.root, [plan_path])
        self.assertIn(rel, stale2)
        self.assertEqual(stale2[rel].reviewed_commit, apprv_sha)


class TestReaffirmationAndBasisClearing(unittest.TestCase):
    """E-02 behavioral tests: clear_basis, same-status re-affirmation, dry-run, and clean no-op."""

    def setUp(self):
        self.root = _init_temp_git_repo("aw_test_e02_reaffirm_")

    def tearDown(self):
        clear_review_staleness_cache(repo_root=self.root)
        shutil.rmtree(self.root, ignore_errors=True)

    def test_clear_basis_helper(self):
        review_basis.record_basis(
            self.root,
            "clr001",
            [{"id6": "dep001", "digest": "abc", "status": "to-review"}],
            run_id="run-1",
            at="2026-11-22T00:00:00Z",
        )
        bfile = review_basis.basis_dir(self.root) / "clr001.json"
        self.assertTrue(bfile.is_file())
        self.assertTrue(review_basis.clear_basis(self.root, "clr001"))
        self.assertFalse(bfile.exists())
        self.assertFalse(review_basis.clear_basis(self.root, "clr001"))

    def test_reaffirm_stale_approved_plan_appends_note_clears_basis_and_deduplicates(
        self,
    ):
        dep_path = _write_v2_plan(self.root, id6="dep001", order=1, status="to-review")
        plan_path = _write_v2_plan(
            self.root,
            id6="raf001",
            order=2,
            status="approved",
            item_dependencies="executed:dep001",
        )
        pr_sha = _git_commit_all(self.root, "plan-review: harden raf001")

        # Make raf001 self-stale AND basis-stale.
        plan_path.write_text(
            plan_path.read_text(encoding="utf-8").replace(
                "- [ ] E-01 Work item for raf001\n",
                "- [ ] E-01 Work item for raf001\n  intentional edit\n",
            ),
            encoding="utf-8",
        )
        _git_commit_all(self.root, "docs: edit raf001")

        review_basis.record_basis(
            self.root,
            "raf001",
            [{"id6": "dep001", "digest": "outdated-digest", "status": "to-review"}],
            run_id="run-1",
            at="2026-11-22T00:00:00Z",
        )
        bfile = review_basis.basis_dir(self.root) / "raf001.json"
        self.assertTrue(bfile.is_file())

        # Dry-run writes nothing and keeps basis file.
        log_path = self.root / ".aw" / "records" / "meta" / "raf001.jsonl"
        log_before = log_path.read_bytes()
        rc_dry, _out_dry, _err_dry = _run_cli_inproc(
            [
                "set",
                "approved",
                "raf001",
                "--by-human",
                "--dry-run",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc_dry, 0)
        self.assertEqual(log_path.read_bytes(), log_before)
        self.assertTrue(bfile.is_file())

        # Real call appends note with by_human=True naming pr_sha[:8], emits stderr warning,
        # and deletes basis file.
        rc, _out, err = _run_cli_inproc(
            [
                "set",
                "approved",
                "raf001",
                "--by-human",
                "--no-commit",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertIn("review may be stale for raf001", err)
        self.assertFalse(bfile.exists())

        ctx = artifact_meta.legacy_context(self.root)
        hist = artifact_meta.history("raf001", project_context=ctx)
        last = hist[-1]
        self.assertEqual(last["op"], "note")
        self.assertTrue(last.get("by_human") is True)
        self.assertIn(
            f"re-affirmed by human; clears review staleness since {pr_sha[:8]}",
            last.get("message", ""),
        )

        # Verify aw show <id6> --history shows the note.
        rc_h, out_h, _err_h = _run_cli_inproc(
            ["show", "raf001", "--history", "--dir", str(self.root)]
        )
        self.assertEqual(rc_h, 0)
        self.assertIn(
            f"re-affirmed by human; clears review staleness since {pr_sha[:8]}", out_h
        )

        # Same-day repeat while uncommitted deduplicates (no extra note appended).
        len_after_first = len(hist)
        rc_rep, _out_rep, _err_rep = _run_cli_inproc(
            [
                "set",
                "approved",
                "raf001",
                "--by-human",
                "--no-commit",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc_rep, 0)
        self.assertEqual(
            len(artifact_meta.history("raf001", project_context=ctx)), len_after_first
        )

        # Commit re-affirmation -> clears staleness; second edit + re-affirm writes a new SHA note.
        reaff_sha = _git_commit_all(self.root, "chore(plans): re-affirm raf001")
        rel = plan_path.resolve().relative_to(self.root.resolve()).as_posix()
        self.assertNotIn(rel, review_staleness_index(self.root, [plan_path]))

        plan_path.write_text(
            plan_path.read_text(encoding="utf-8").replace(
                "  intentional edit\n",
                "  second intentional edit\n",
            ),
            encoding="utf-8",
        )
        _git_commit_all(self.root, "docs: second edit raf001")
        rc2, _out2, _err2 = _run_cli_inproc(
            [
                "set",
                "approved",
                "raf001",
                "--by-human",
                "--no-commit",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc2, 0)
        hist2 = artifact_meta.history("raf001", project_context=ctx)
        self.assertEqual(len(hist2), len_after_first + 1)
        self.assertIn(
            f"clears review staleness since {reaff_sha[:8]}", hist2[-1]["message"]
        )

        # Keep dep_path referenced.
        self.assertTrue(dep_path.is_file())

    def test_clean_approved_plan_with_unpruned_clean_basis_is_noop(self):
        dep_path = _write_v2_plan(self.root, id6="dep002", order=1, status="reviewed")
        plan_path = _write_v2_plan(
            self.root,
            id6="cln002",
            order=2,
            status="approved",
            item_dependencies="executed:dep002",
        )
        _git_commit_all(self.root, "plan-review: harden dep002 and cln002")

        ctx = artifact_meta.legacy_context(self.root)
        dep_state = artifact_meta.read("dep002", project_context=ctx)
        cur_digest = review_basis.contract_digest(
            dep_path.read_text(encoding="utf-8"), state=dep_state
        )
        review_basis.record_basis(
            self.root,
            "cln002",
            [{"id6": "dep002", "digest": cur_digest, "status": "to-review"}],
            run_id="run-1",
            at="2026-11-22T00:00:00Z",
        )
        bfile = review_basis.basis_dir(self.root) / "cln002.json"
        log_path = self.root / ".aw" / "records" / "meta" / "cln002.jsonl"
        log_before = log_path.read_bytes()

        rc, _out, _err = _run_cli_inproc(
            [
                "set",
                "approved",
                "cln002",
                "--by-human",
                "--no-commit",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc, 0)
        self.assertEqual(log_path.read_bytes(), log_before)
        self.assertTrue(bfile.is_file())
        self.assertTrue(plan_path.is_file())


class TestBulkApprovalStalenessGuard(unittest.TestCase):
    """E-06 behavioral tests: bulk-approval guard, --accept-stale override, and TTY prompt."""

    def setUp(self):
        self.root = _init_temp_git_repo("aw_test_e06_bulkguard_")

    def tearDown(self):
        clear_review_staleness_cache(repo_root=self.root)
        shutil.rmtree(self.root, ignore_errors=True)

    def test_bulk_guard_refuses_stale_batch_and_accept_stale_overrides(self):
        p1 = _write_v2_plan(
            self.root, id6="blk001", set_id="bset", order=1, status="reviewed"
        )
        p2 = _write_v2_plan(
            self.root, id6="blk002", set_id="bset", order=2, status="reviewed"
        )
        _git_commit_all(self.root, "plan-review: harden bset")

        p1.write_text(
            p1.read_text(encoding="utf-8").replace(
                "- [ ] E-01 Work item for blk001\n",
                "- [ ] E-01 Work item for blk001\n  stale bulk edit\n",
            ),
            encoding="utf-8",
        )
        _git_commit_all(self.root, "docs: edit blk001")

        # 1. Agent mode refuses exit 1 with status.bulk_stale_approval_unconfirmed and no writes.
        rc_ag, out_ag, _err_ag = _run_cli_inproc(
            [
                "set",
                "approved",
                "bset",
                "--by-human",
                "--yes",
                "--agent",
                "--verbose",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc_ag, 1, f"expected exit 1, got {rc_ag}: {out_ag}")
        rec = json.loads(out_ag)
        agent_schema.assert_valid_agent_record(rec)
        diags = rec.get("diagnostics", [])
        self.assertTrue(
            any(
                d.get("rule") == "status.bulk_stale_approval_unconfirmed" for d in diags
            )
        )
        self.assertIn("blk001", json.dumps(rec))
        self.assertIn("--accept-stale", str(rec.get("next", "")))
        porcelain = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        self.assertEqual(porcelain, "")

        # 2. Non-TTY human mode also refuses exit 1 with no writes.
        with mock.patch(
            "agent_workflows.status_set._is_interactive", return_value=False
        ):
            rc_hum, _out_hum, err_hum = _run_cli_inproc(
                [
                    "set",
                    "approved",
                    "bset",
                    "--by-human",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc_hum, 1)
        self.assertIn("status.bulk_stale_approval_unconfirmed", err_hum)
        self.assertIn("blk001", err_hum)
        self.assertIn("--accept-stale", err_hum)

        # 3. --dry-run does NOT trigger the guard.
        rc_dry, _out_dry, _err_dry = _run_cli_inproc(
            [
                "set",
                "approved",
                "bset",
                "--by-human",
                "--dry-run",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc_dry, 0)

        # 4. --accept-stale approves every plan and records "accept-stale" in overrides.
        rc_acc, _out_acc, _err_acc = _run_cli_inproc(
            [
                "set",
                "approved",
                "bset",
                "--by-human",
                "--accept-stale",
                "--yes",
                "--agent",
                "--no-commit",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc_acc, 0)
        assert_field(p1, "status", "approved")
        assert_field(p2, "status", "approved")
        ctx = artifact_meta.legacy_context(self.root)
        for pid in ("blk001", "blk002"):
            hist = artifact_meta.history(pid, project_context=ctx)
            self.assertIn("accept-stale", hist[-1].get("overrides", []))

    def test_bulk_guard_basis_stale_clean_batch_single_plan_and_tty(self):
        dep = _write_v2_plan(
            self.root, id6="bdep01", set_id="deps", order=1, status="reviewed"
        )
        c1 = _write_v2_plan(
            self.root,
            id6="bcln01",
            set_id="cset",
            order=1,
            status="reviewed",
            item_dependencies="executed:bdep01",
        )
        c2 = _write_v2_plan(
            self.root, id6="bcln02", set_id="cset", order=2, status="reviewed"
        )
        _git_commit_all(self.root, "plan-review: harden cset and bdep01")

        # Seed a CLEAN (matching digest) basis file for bcln01 -> clean batch proceeds unguarded.
        ctx = artifact_meta.legacy_context(self.root)
        dep_st = artifact_meta.read("bdep01", project_context=ctx)
        cur_dig = review_basis.contract_digest(
            dep.read_text(encoding="utf-8"), state=dep_st
        )
        review_basis.record_basis(
            self.root,
            "bcln01",
            [{"id6": "bdep01", "digest": cur_dig, "status": "to-review"}],
            run_id="run-1",
            at="2026-11-22T00:00:00Z",
        )
        rc_clean, _out_c, _err_c = _run_cli_inproc(
            [
                "set",
                "approved",
                "cset",
                "--by-human",
                "--yes",
                "--agent",
                "--no-commit",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc_clean, 0)

        # Now test a genuinely basis-stale batch + interactive TTY prompt + single-plan exemption.
        s1 = _write_v2_plan(
            self.root,
            id6="bstl01",
            set_id="sset",
            order=1,
            status="reviewed",
            item_dependencies="executed:bdep01",
        )
        _write_v2_plan(
            self.root, id6="bstl02", set_id="sset", order=2, status="reviewed"
        )
        _git_commit_all(self.root, "plan-review: harden sset")
        review_basis.record_basis(
            self.root,
            "bstl01",
            [{"id6": "bdep01", "digest": "stale-digest", "status": "to-review"}],
            run_id="run-1",
            at="2026-11-22T00:00:00Z",
        )

        # Interactive TTY decline -> exit 1, unchanged.
        with (
            mock.patch("agent_workflows.status_set._is_interactive", return_value=True),
            mock.patch("builtins.input", return_value="n"),
        ):
            rc_dec, out_dec, _err_dec = _run_cli_inproc(
                [
                    "set",
                    "approved",
                    "sset",
                    "--by-human",
                    "--no-commit",
                    "--dir",
                    str(self.root),
                ]
            )
        self.assertEqual(rc_dec, 1)
        self.assertIn("bstl01", out_dec)
        assert_field(s1, "status", "reviewed")

        # Single stale plan approved by id6 proceeds without guard.
        rc_one, _out_one, _err_one = _run_cli_inproc(
            [
                "set",
                "approved",
                "bstl01",
                "--by-human",
                "--yes",
                "--agent",
                "--no-commit",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc_one, 0)
        assert_field(s1, "status", "approved")
        self.assertTrue(c1.is_file() and c2.is_file())


class TestShowStaleReviews(unittest.TestCase):
    """E-03 behavioral tests: review_contract_diff and aw show stale-reviews [--diff]."""

    def setUp(self):
        self.root = _init_temp_git_repo("aw_test_e03_show_")

    def tearDown(self):
        clear_review_staleness_cache(repo_root=self.root)
        shutil.rmtree(self.root, ignore_errors=True)

    def test_review_contract_diff_pure(self):
        oq_open = (
            "### OQ-01: Pick format?\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: pending.\n"
        )
        oq_resolved = oq_open.replace("- Status: open", "- Status: resolved")
        t_rev = _make_plan_text(id6="dif001", open_questions=oq_open)
        t_cur = _make_plan_text(
            id6="dif001",
            e01_extra="  extra requirement line\n",
            open_questions=oq_resolved,
        )
        diff = review_contract_diff(
            t_rev,
            t_cur,
            reviewed_scope_paths=["README.md", "old.py"],
            current_scope_paths=["README.md", "new.py"],
        )
        self.assertEqual(diff["scope_paths_added"], ["new.py"])
        self.assertEqual(diff["scope_paths_removed"], ["old.py"])
        self.assertEqual([c["id"] for c in diff["items_changed"]], ["E-01"])
        self.assertIn("extra requirement line", diff["items_changed"][0]["new"])
        self.assertEqual(diff["resolved_blocking_oqs"], ["OQ-01"])

    def test_show_stale_reviews_all_modes_and_usage_guards(self):
        # Empty repo prints 'no stale reviews' and exits 0.
        rc_empty, out_empty, _err_empty = _run_cli_inproc(
            ["show", "stale-reviews", "--dir", str(self.root)]
        )
        self.assertEqual(rc_empty, 0)
        self.assertIn("no stale reviews", out_empty)

        oq_open = (
            "### OQ-01: Decision?\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: author\n"
            "- Resolution or deferral rationale: pending.\n"
        )
        oq_resolved = oq_open.replace("- Status: open", "- Status: resolved")
        _write_v2_plan(
            self.root, id6="pre001", set_id="sview", order=1, status="to-review"
        )
        p_self = _write_v2_plan(
            self.root,
            id6="slf001",
            set_id="sview",
            order=2,
            status="reviewed",
            scope_paths="README.md",
            open_questions=oq_open,
        )
        _write_v2_plan(
            self.root,
            id6="dep001",
            set_id="sview",
            order=3,
            status="reviewed",
            item_dependencies="executed:pre001",
        )
        p_both = _write_v2_plan(
            self.root,
            id6="bth001",
            set_id="sview",
            order=4,
            status="approved",
            item_dependencies="executed:pre001",
        )
        _write_v2_plan(
            self.root, id6="cln001", set_id="sview", order=5, status="reviewed"
        )
        _git_commit_all(self.root, "plan-review: harden sview")

        # Edit slf001: body E-01, resolve OQ-01, and change metadata-v2 scope_paths.
        p_self.write_text(
            p_self.read_text(encoding="utf-8")
            .replace(
                "- [ ] E-01 Work item for slf001\n",
                "- [ ] E-01 Work item for slf001\n  new E-01 detail\n",
            )
            .replace(oq_open, oq_resolved),
            encoding="utf-8",
        )
        ctx = artifact_meta.legacy_context(self.root)
        artifact_meta.append(
            "slf001",
            [{"op": "set", "fields": {"scope_paths": ["README.md", "extra.py"]}}],
            project_context=ctx,
            actor={"tool": "aw test"},
        )
        # Edit bth001 substantively too.
        p_both.write_text(
            p_both.read_text(encoding="utf-8").replace(
                "- [ ] E-01 Work item for bth001\n",
                "- [ ] E-01 Work item for bth001\n  changed bth001\n",
            ),
            encoding="utf-8",
        )
        _git_commit_all(self.root, "docs: edit slf001 and bth001")

        # Seed stale basis records for dep001 and bth001.
        for cid in ("dep001", "bth001"):
            review_basis.record_basis(
                self.root,
                cid,
                [{"id6": "pre001", "digest": "old-digest", "status": "to-review"}],
                run_id="run-1",
                at="2026-11-22T00:00:00Z",
            )

        # 1. Human mode.
        rc_txt, out_txt, _ = _run_cli_inproc(
            ["show", "stale-reviews", "--dir", str(self.root)]
        )
        self.assertEqual(rc_txt, 0)
        self.assertIn("slf001", out_txt)
        self.assertIn("self-edited", out_txt)
        self.assertIn("dep001", out_txt)
        self.assertIn("dep-changed", out_txt)
        self.assertIn("bth001", out_txt)
        self.assertIn("both", out_txt)
        self.assertNotIn("cln001", out_txt)

        # 2. --diff human mode.
        rc_diff, out_diff, _ = _run_cli_inproc(
            ["show", "stale-reviews", "--diff", "--dir", str(self.root)]
        )
        self.assertEqual(rc_diff, 0)
        self.assertIn("+ extra.py", out_diff)
        self.assertIn("E-01", out_diff)
        self.assertIn("OQ-01", out_diff)
        self.assertIn("only a digest was recorded", out_diff)

        # 3. --json and --format json (with and without --diff).
        rc_j, out_j, _ = _run_cli_inproc(
            ["show", "stale-reviews", "--json", "--dir", str(self.root)]
        )
        self.assertEqual(rc_j, 0)
        parsed_j = json.loads(out_j)
        rows_by_id = {r["id6"]: r for r in parsed_j["data"]["rows"]}
        self.assertEqual(set(rows_by_id.keys()), {"slf001", "dep001", "bth001"})
        self.assertEqual(rows_by_id["slf001"]["stale_kind"], "self-edited")
        self.assertEqual(rows_by_id["dep001"]["stale_kind"], "dep-changed")
        self.assertEqual(rows_by_id["bth001"]["stale_kind"], "both")
        self.assertNotIn("diff", rows_by_id["slf001"])

        rc_fj, out_fj, _ = _run_cli_inproc(
            [
                "show",
                "stale-reviews",
                "--format",
                "json",
                "--diff",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc_fj, 0)
        parsed_fj = json.loads(out_fj)
        fj_rows = {r["id6"]: r for r in parsed_fj["data"]["rows"]}
        self.assertEqual(fj_rows["slf001"]["diff"]["scope_paths_added"], ["extra.py"])
        self.assertEqual(fj_rows["slf001"]["diff"]["resolved_blocking_oqs"], ["OQ-01"])
        self.assertIn("note", fj_rows["dep001"]["diff"])

        # 4. --agent emits valid aw.agent/v1 record.
        rc_ag, out_ag, _ = _run_cli_inproc(
            ["show", "stale-reviews", "--agent", "--dir", str(self.root)]
        )
        self.assertEqual(rc_ag, 0)
        ag_rec = json.loads(out_ag)
        agent_schema.assert_valid_agent_record(ag_rec)

        # 5. Basis records MUST survive the read-only view (prune=False).
        self.assertTrue((review_basis.basis_dir(self.root) / "dep001.json").is_file())
        self.assertTrue((review_basis.basis_dir(self.root) / "bth001.json").is_file())

        # 6. Usage refusals and unchanged show <id6>.
        rc_d2, _od2, err_d2 = _run_cli_inproc(
            ["show", "slf001", "--diff", "--dir", str(self.root)]
        )
        self.assertEqual(rc_d2, 2)
        self.assertIn("aw show stale-reviews --diff", err_d2)

        rc_h2, _oh2, err_h2 = _run_cli_inproc(
            ["show", "stale-reviews", "--history", "--dir", str(self.root)]
        )
        self.assertEqual(rc_h2, 2)
        self.assertIn("aw show <id6> --history", err_h2)

        rc_ok, out_ok, _ = _run_cli_inproc(["show", "slf001", "--dir", str(self.root)])
        self.assertEqual(rc_ok, 0)
        self.assertIn("Test slf001", out_ok)


class TestAttentionStaleReviewFilter(unittest.TestCase):
    """E-04 behavioral tests: aw att --stale-review in DB-first board/list modes and legend."""

    def setUp(self):
        self.root = _init_temp_git_repo("aw_test_e04_att_")

    def tearDown(self):
        clear_review_staleness_cache(repo_root=self.root)
        shutil.rmtree(self.root, ignore_errors=True)

    def test_attention_stale_review_filter_board_list_and_legend(self):
        # Stamp metadata_schema: 2 so DB-first path runs.
        cfg_dir = self.root / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps({"metadata_schema": 2}, indent=2) + "\n", encoding="utf-8"
        )
        p_stale = _write_v2_plan(
            self.root, id6="stl001", set_id="afilt", order=1, status="reviewed"
        )
        _write_v2_plan(
            self.root, id6="cln001", set_id="afilt", order=2, status="reviewed"
        )
        _git_commit_all(self.root, "plan-review: harden afilt")

        p_stale.write_text(
            p_stale.read_text(encoding="utf-8").replace(
                "- [ ] E-01 Work item for stl001\n",
                "- [ ] E-01 Work item for stl001\n  edited for attention test\n",
            ),
            encoding="utf-8",
        )
        _git_commit_all(self.root, "docs: edit stl001")

        # Board mode with --stale-review shows only stl001.
        rc_b, out_b, _ = _run_cli_inproc(
            ["att", "-t", "plan", "--stale-review", "--dir", str(self.root)]
        )
        self.assertEqual(rc_b, 0)
        self.assertIn("stl001", out_b)
        self.assertNotIn("cln001", out_b)

        # List mode (--id6-only and --paths) with --stale-review shows only stl001.
        rc_l, out_l, _ = _run_cli_inproc(
            [
                "att",
                "-t",
                "plan",
                "--stale-review",
                "--id6-only",
                "--dir",
                str(self.root),
            ]
        )
        self.assertEqual(rc_l, 0)
        self.assertEqual(out_l.strip().splitlines(), ["stl001"])

        rc_p, out_p, _ = _run_cli_inproc(
            ["att", "-t", "plan", "--stale-review", "--paths", "--dir", str(self.root)]
        )
        self.assertEqual(rc_p, 0)
        self.assertEqual(len(out_p.strip().splitlines()), 1)
        self.assertIn("stl001", out_p)

        # Colored board legend documents [stale-review].
        rc_c, out_c, _ = _run_cli_inproc(["att", "--color", "--dir", str(self.root)])
        self.assertEqual(rc_c, 0)
        self.assertIn(
            "[stale-review] review may be stale (aw show stale-reviews)", out_c
        )

        # Without --stale-review, both plans appear.
        rc_all, out_all, _ = _run_cli_inproc(
            ["att", "-t", "plan", "--dir", str(self.root)]
        )
        self.assertEqual(rc_all, 0)
        self.assertIn("stl001", out_all)
        self.assertIn("cln001", out_all)


class TestHostAwareRereviewHints(unittest.TestCase):
    """E-07 behavioral tests: review_basis.rereview_host and all three hint sites."""

    def setUp(self):
        self.root = _init_temp_git_repo("aw_test_e07_hints_")
        self.cfg_dir = Path(tempfile.mkdtemp(prefix="aw_test_cfg_dir_"))
        self.plan_path = _write_v2_plan(self.root, id6="hnt001", status="reviewed")
        _git_commit_all(self.root, "plan-review: harden hnt001")
        self.plan_path.write_text(
            self.plan_path.read_text(encoding="utf-8").replace(
                "- [ ] E-01 Work item for hnt001\n",
                "- [ ] E-01 Work item for hnt001\n  hint edit\n",
            ),
            encoding="utf-8",
        )
        _git_commit_all(self.root, "docs: edit hnt001")

    def tearDown(self):
        clear_review_staleness_cache(repo_root=self.root)
        shutil.rmtree(self.root, ignore_errors=True)
        shutil.rmtree(self.cfg_dir, ignore_errors=True)

    def _assert_all_three_sites(self, expected_host: str) -> None:
        expected_hint = f"aw {expected_host} review hnt001 --yes"
        self.assertEqual(review_basis.rereview_host(), expected_host)

        # Site 1: check_engine.check_ipd_review_stale
        drifts = check_engine.check_ipd_review_stale(self.root)
        stale_drifts = [d for d in drifts if d.rule == "check.ipd-review-may-be-stale"]
        self.assertTrue(stale_drifts)
        self.assertEqual(stale_drifts[0].recovery, expected_hint)

        # Site 2: ipd_lint._review_stale_advisory
        lres = ipd_lint.lint_file(self.plan_path, checkpoint="author")
        advs = [a for a in lres.advisories if a.code == "check.ipd-review-may-be-stale"]
        self.assertTrue(advs)
        self.assertIn(expected_hint, advs[0].message)

        # Site 3: status_set._prepare_status_change (via aw ipd set approved --dry-run? No, via direct _prepare_status_change or CLI)
        from agent_workflows import status_set as _ss

        rec = _ss.read_artifact_record(self.plan_path, self.root)
        self.assertIsNotNone(rec)
        assert rec is not None
        import argparse

        ns = argparse.Namespace(
            by_human=True,
            message=None,
            actor=None,
            accept_stale=False,
            allow_open_questions=False,
            allow_terminal_reopen=False,
            allow_unreviewed=False,
            allow_unresolvable_release_sentinel=None,
            dry_run=True,
        )
        prep = _ss._prepare_status_change(rec, "approved", self.root, ns, quiet=True)
        self.assertIsNotNone(prep.demotion_warning)
        assert prep.demotion_warning is not None
        self.assertIn(expected_hint, prep.demotion_warning)

    def test_host_aware_hints_absent_agy_and_malformed_store(self):
        store = self.cfg_dir / "runner-profiles.json"

        # 1. No profile store -> oc
        with mock.patch.dict(os.environ, {"AW_CONFIG_DIR": str(self.cfg_dir)}):
            self._assert_all_three_sites("oc")

        # 2. default_runner: agy -> agy
        store.write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "default_runner": "agy",
                    "defaults": {},
                    "profiles": {},
                }
            ),
            encoding="utf-8",
        )
        with mock.patch.dict(os.environ, {"AW_CONFIG_DIR": str(self.cfg_dir)}):
            self._assert_all_three_sites("agy")

        # 3. Malformed store -> oc fallback, no exception
        store.write_text("{not valid json", encoding="utf-8")
        with mock.patch.dict(os.environ, {"AW_CONFIG_DIR": str(self.cfg_dir)}):
            self._assert_all_three_sites("oc")


if __name__ == "__main__":
    unittest.main()
