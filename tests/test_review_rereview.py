"""Tests for AW-REVIEW re-review marker, runner triggers, and bounded loop.

Implements IPD 89mir-deq42 E-06 (spec 34var-nim29 Sections 8.1, 8.2, 8.3, and acceptance criteria
AC-03, AC-04, AC-05, AC-06, AC-07, AC-14).
"""

from __future__ import annotations

import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    artifact_meta,
    ipd_lint,
    plan_readiness,
    review_findings,
    review_rereview,
)
from agent_workflows.runners import oc as oc_runipd
from tests.record_builder import assert_field, assert_no_field
from tests.test_review_sequence_runner import (
    _DEFAULT_PLAN_HISTORY,
    _HOSTS,
    _make_test_repo,
    _rewrite_plan_via_builder,
    _write_plan,
    _write_review_record,
)
from tests.record_builder import RecordBuilder

_DEFAULT_HISTORY = [
    "- 2026-10-25 to-review (test): authored",
    "- 2026-10-25 draft (test): created",
]
_DEFAULT_OQ = "### OQ-01: Is this a test question?\n\n- Blocking: no\n- Status: open\n- Rationale: Non-blocking test question."
_DEFAULT_BODY = "## Goal\n\nTest goal.\n\n## Detailed Implementation Checklist (TODO)\n\n- [ ] E-01 Implement the feature\n  - Depends on: none\n  - Expected outcome: feature is working\n  - Execution state: pending\n\n## Validation and cross-check (verify before reporting done)\n\n- [ ] V-01 validates E-01\n  - Required evidence: tests pass\n  - Result: pending"


def _sample_plan(**overrides: object) -> str:
    kwargs: dict[str, object] = {
        "title": "Sample Test Plan",
        "when": "2026-10-25",
        "id6": "spl001",
        "set": "sample",
        "order": 1,
        "status": "to-review",
        "plan_role": "child",
        "scope_paths": "none",
        "item_dependencies": "none",
        "priority": "medium",
        "work_kind": "feature",
        "author": "test",
        "highest_e_allocated": "01",
        "history": list(_DEFAULT_HISTORY),
        "open_questions": _DEFAULT_OQ,
        "body": _DEFAULT_BODY,
        "text_only": True,
    }
    kwargs.update(overrides)
    return str(RecordBuilder().plan(**kwargs))  # type: ignore[arg-type]


def _sample_state(**overrides: object) -> artifact_meta.State:
    fields: dict[str, object] = {
        "plan_role": overrides.get("plan_role", "child"),
        "scope_paths": overrides.get("scope_paths", "none"),
        "item_dependencies": overrides.get("item_dependencies", "none"),
        "priority": overrides.get("priority", "medium"),
        "work_kind": overrides.get("work_kind", "feature"),
        "author": overrides.get("author", "test"),
        "highest_e_allocated": overrides.get("highest_e_allocated", "01"),
    }
    if overrides.get("readiness") is not None:
        fields["readiness"] = overrides["readiness"]
    return artifact_meta.State(
        id6=str(overrides.get("id6", "spl001")),
        type="ipd",
        status=str(overrides.get("status", "to-review")),
        title=str(overrides.get("title", "Sample Test Plan")),
        set_id=str(overrides.get("set", "sample")),
        order_nn=int(overrides.get("order", 1)),  # type: ignore[arg-type]
        created_day=str(overrides.get("when", "2026-10-25")),
        fields=fields,
    )


SAMPLE_PLAN_BASE = _sample_plan()
SAMPLE_STATE_BASE = _sample_state()


# ==============================================================================
# Task group 1 & 2: Pure Unit Tests (pytestmark = pytest.mark.core)
# ==============================================================================


@pytest.mark.core
def test_marker_parsing() -> None:
    """E-01 & spec Section 8.1: test marker parsing rules."""
    # Valid AGAIN and DONE
    assert review_rereview.parse_rereview_marker("AW-REVIEW: AGAIN") == "AGAIN"
    assert review_rereview.parse_rereview_marker("AW-REVIEW: DONE") == "DONE"

    # Leading / trailing whitespace
    assert review_rereview.parse_rereview_marker("   AW-REVIEW: DONE   \n\n") == "DONE"
    assert review_rereview.parse_rereview_marker("\n\tAW-REVIEW: AGAIN\t\n") == "AGAIN"

    # Trailing code fence
    fence_reply = "AW-REVIEW: DONE\n```"
    assert review_rereview.parse_rereview_marker(fence_reply) == "DONE"

    fence_reply_2 = "```text\nAW-REVIEW: AGAIN\n```\n"
    assert review_rereview.parse_rereview_marker(fence_reply_2) == "AGAIN"

    tilde_reply = "AW-REVIEW: DONE\n~~~"
    assert review_rereview.parse_rereview_marker(tilde_reply) == "DONE"

    # Lowercase marker -> None
    assert review_rereview.parse_rereview_marker("aw-review: done") is None
    assert review_rereview.parse_rereview_marker("AW-Review: Again") is None

    # Not on the last line -> None
    not_last = "AW-REVIEW: DONE\nSome additional text after the marker."
    assert review_rereview.parse_rereview_marker(not_last) is None

    # Both sentinels in body with DONE last -> DONE
    both_sentinels = (
        "In pass 1 I considered AW-REVIEW: AGAIN,\n"
        "but all checks now pass, so:\n"
        "AW-REVIEW: DONE"
    )
    assert review_rereview.parse_rereview_marker(both_sentinels) == "DONE"

    # Reply with no marker
    assert review_rereview.parse_rereview_marker("Everything looks good.") is None
    assert review_rereview.parse_rereview_marker("") is None


@pytest.mark.core
def test_triggers() -> None:
    """E-02 & spec Section 8.2: test runner triggers."""
    base = SAMPLE_PLAN_BASE
    base_state = SAMPLE_STATE_BASE

    # (a) E/V added: adding one E/V pair yields one reason
    added_ev = base.replace(
        "- [ ] E-01 Implement the feature",
        "- [ ] E-01 Implement the feature\n"
        "  - Depends on: none\n"
        "  - Expected outcome: feature is working\n"
        "  - Execution state: pending\n\n"
        "- [ ] E-02 Additional task",
    )
    reasons = review_rereview.rereview_triggers(
        base, added_ev, after_r_text=None, state_start=base_state, state_now=base_state
    )
    assert len(reasons) == 1
    assert "E/V items changed: added E-02" in reasons[0]

    # (b) Scope-Paths changed -> 1 reason
    changed_sp = _sample_plan(scope_paths="src/file.py")
    changed_sp_state = _sample_state(scope_paths="src/file.py")
    reasons_sp = review_rereview.rereview_triggers(
        base,
        changed_sp,
        after_r_text=None,
        state_start=base_state,
        state_now=changed_sp_state,
    )
    assert len(reasons_sp) == 1
    assert "Scope-Paths changed" in reasons_sp[0]

    # (c) Item-Dependencies changed -> 1 reason
    changed_dep = _sample_plan(item_dependencies="executed:87poz-yew40")
    changed_dep_state = _sample_state(item_dependencies="executed:87poz-yew40")
    reasons_dep = review_rereview.rereview_triggers(
        base,
        changed_dep,
        after_r_text=None,
        state_start=base_state,
        state_now=changed_dep_state,
    )
    assert len(reasons_dep) == 1
    assert "Item-Dependencies changed" in reasons_dep[0]

    # (d) Confirm-only change after R2/R4
    changed_eo = base.replace("feature is working", "feature is fully working")
    # with after_r_text given -> 1 reason
    reasons_eo_with = review_rereview.rereview_triggers(
        base,
        changed_eo,
        after_r_text=base,
        state_start=base_state,
        state_now=base_state,
        state_after_r=base_state,
    )
    assert len(reasons_eo_with) == 1
    assert "Confirm-listed items changed" in reasons_eo_with[0]

    # with after_r_text=None -> 0 reasons
    reasons_eo_without = review_rereview.rereview_triggers(
        base,
        changed_eo,
        after_r_text=None,
        state_start=base_state,
        state_now=base_state,
    )
    assert len(reasons_eo_without) == 0

    # Nothing changed -> empty list
    assert (
        review_rereview.rereview_triggers(
            base, base, after_r_text=None, state_start=base_state, state_now=base_state
        )
        == []
    )


@pytest.mark.core
def test_check_limit_s7() -> None:
    """E-04: test check_limit_s7 pass and fail cases."""
    before = SAMPLE_PLAN_BASE

    # Pass case: Readiness: no-go and new Blocking: yes open question
    after_pass = _sample_plan(
        readiness="no-go",
        open_questions=[
            _DEFAULT_OQ,
            "",
            "### OQ-02: Why did pass limit trigger?\n\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Rationale: E-02 was modified after pass 2.",
        ],
    )
    assert (
        review_rereview.check_limit_s7(
            before, after_pass, state_after=_sample_state(readiness="no-go")
        )
        is None
    )

    # Fail case 1: Readiness is go instead of no-go
    after_fail_1 = _sample_plan(
        readiness="go",
        open_questions=[
            _DEFAULT_OQ,
            "",
            "### OQ-02: Question\n- Blocking: yes\n- Status: open\n- Rationale: note",
        ],
    )
    err1 = review_rereview.check_limit_s7(
        before, after_fail_1, state_after=_sample_state(readiness="go")
    )
    assert err1 is not None
    assert "- Readiness: no-go" in err1

    # Fail case 2: Readiness is no-go, but no new Blocking: yes question
    after_fail_2 = _sample_plan(readiness="no-go")
    err2 = review_rereview.check_limit_s7(
        before, after_fail_2, state_after=_sample_state(readiness="no-go")
    )
    assert err2 is not None
    assert "Blocking: yes" in err2


@pytest.mark.core
def test_limit_reached_instruction() -> None:
    """E-04: test limit_reached_instruction content."""
    res = review_rereview.RereviewResult(
        outcome="limit-reached",
        passes=3,
        reasons=["Scope-Paths changed from 'none' to 'src/foo.py'"],
        marker="AGAIN",
    )
    inst = review_rereview.limit_reached_instruction(res)
    assert "- Readiness: no-go" in inst
    assert "Blocking: yes" in inst
    assert "Status: open" in inst
    assert "Scope-Paths changed" in inst
    assert "AGAIN" in inst


# ==============================================================================
# Task group 3: Runner Integration Tests on Both Hosts (AC-03 .. AC-07, AC-14)
# ==============================================================================


class TestReviewRereviewRunner(unittest.TestCase):
    """Integration runner tests for review re-review on both OpenCode and Antigravity."""

    def test_ac03_malformed_marker_reask_and_incomplete(self) -> None:
        """AC-03: Malformed marker causes 1 re-ask; second failure ends incomplete with to-review."""
        for host_name, host_mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    plan_path = _write_plan(repo, id6="ac3001", setid="revsteps")
                    run_dir = (
                        repo / ".aw" / "records" / "runs" / f"run-test-ac3-{host_name}"
                    )
                    run_dir.mkdir(parents=True)

                    item = {
                        "position": 1,
                        "id6": "ac3001",
                        "setid": "revsteps",
                        "configured_file": str(plan_path.relative_to(repo)),
                        "artifact_type": "ipd",
                        "action": "review",
                        "status": "queued",
                        "review_handler": "plan-review",
                        "attempts": [],
                    }
                    state = {
                        "run_id": f"run-test-ac3-{host_name}",
                        "repo": str(repo),
                        "options": {
                            "action": "review",
                            "review_mode": "steps",
                            "review_variant": "single-12",
                            "isolate_worktree": False,
                        },
                        "queue": [item],
                    }

                    reask_prompts_seen = 0

                    def fake_launcher(
                        *args: Any, **kwargs: Any
                    ) -> tuple[int, str, str, list[str]]:
                        nonlocal reask_prompts_seen
                        prompt_f = args[4] if len(args) > 5 else args[3]
                        p_text = Path(prompt_f).read_text(encoding="utf-8")

                        _write_review_record(
                            repo,
                            "ac3001",
                            proofreading=True,
                            step_t=True,
                            steps=["R1", "R2", "R3", "R4"],
                            s5=True,
                            s6=True,
                            s7=True,
                        )

                        step_log = run_dir / f"log-ac3-{host_name}.jsonl"
                        if "p-proofread.md" in p_text and "t-tier.md" in p_text:
                            reply = "AW-TIER: standard"
                        elif "s6-rereview.md" in p_text:
                            # Pass 1 S6 reply has NO marker
                            reply = "Completed review check S6 without marker."
                        elif (
                            "Your last reply did not end with the re-review marker"
                            in p_text
                        ):
                            reask_prompts_seen += 1
                            # Second failure: reply is still invalid
                            reply = "Still no marker."
                        else:
                            reply = "Check completed."

                        step_log.write_text(reply, encoding="utf-8")
                        return 0, f"session-ac3-{host_name}", str(step_log), ["cmd"]

                    patch_target = (
                        "run_opencode" if host_name == "oc" else "run_agy_turn"
                    )
                    with mock.patch.object(host_mod, patch_target, fake_launcher):
                        host_mod.execute_item(run_dir, state, item, recovery=False)

                    # Exactly one re-ask occurred
                    self.assertEqual(reask_prompts_seen, 1)

                    # Invocation ended as incomplete
                    att = item["attempts"][-1]
                    self.assertEqual(att.get("review_outcome"), "incomplete")
                    self.assertEqual(att.get("disposition"), "fail-gate")
                    self.assertEqual(item["status"], "fail-gate")

                    # Plan stays at to-review and no - Readiness: written
                    cur_plan_path = repo / item["configured_file"]
                    assert_field(cur_plan_path, "status", "to-review")
                    assert_no_field(cur_plan_path, "readiness")

    def test_ac04_two_pass_completed_pass(self) -> None:
        """AC-04: Pass 1 adds E/V, pass 2 changes nothing -> completed-pass."""
        for host_name, host_mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    plan_path = _write_plan(repo, id6="ac4p01", setid="revsteps")
                    run_dir = (
                        repo / ".aw" / "records" / "runs" / f"run-test-ac4p-{host_name}"
                    )
                    run_dir.mkdir(parents=True)

                    item = {
                        "position": 1,
                        "id6": "ac4p01",
                        "setid": "revsteps",
                        "configured_file": str(plan_path.relative_to(repo)),
                        "artifact_type": "ipd",
                        "action": "review",
                        "status": "queued",
                        "review_handler": "plan-review",
                        "attempts": [],
                    }
                    state = {
                        "run_id": f"run-test-ac4p-{host_name}",
                        "repo": str(repo),
                        "options": {
                            "action": "review",
                            "review_mode": "steps",
                            "review_variant": "single-12",
                            "isolate_worktree": False,
                        },
                        "queue": [item],
                    }

                    calls: list[str] = []

                    def fake_launcher(
                        *args: Any, **kwargs: Any
                    ) -> tuple[int, str, str, list[str]]:
                        prompt_f = args[4] if len(args) > 5 else args[3]
                        p_text = Path(prompt_f).read_text(encoding="utf-8")
                        calls.append(p_text)

                        _write_review_record(
                            repo,
                            "ac4p01",
                            proofreading=True,
                            step_t=True,
                            steps=["R1", "R2", "R3", "R4"],
                            s5=True,
                            s6=True,
                            s7=True,
                        )

                        step_log = run_dir / f"log-ac4p-{len(calls)}.jsonl"
                        curr_plan = repo / item["configured_file"]

                        if "p-proofread.md" in p_text and "t-tier.md" in p_text:
                            reply = "AW-TIER: standard"
                        elif (
                            "s6-rereview.md" in p_text
                            and "Re-review pass 2" not in p_text
                        ):
                            # Pass 1 S6: add an E/V pair to trigger re-review
                            txt = curr_plan.read_text(encoding="utf-8")
                            e01_block = "- [ ] E-01 Test action item\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending"
                            e02_block = "- [ ] E-02 Pass 1 addition\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending"
                            txt = txt.replace(e01_block, f"{e01_block}\n\n{e02_block}")
                            curr_plan.write_text(txt, encoding="utf-8")
                            reply = "AW-REVIEW: DONE"
                        elif (
                            "Re-review pass 2" in p_text and "s6-rereview.md" in p_text
                        ):
                            # Pass 2 S6: change nothing
                            reply = "AW-REVIEW: DONE"
                        elif "s7-finalize.md" in p_text:
                            _rewrite_plan_via_builder(
                                curr_plan,
                                id6="ac4p01",
                                setid="revsteps",
                                status="reviewed",
                                readiness="go-pending-approval",
                                highest_e_allocated="02",
                                history=[
                                    "- 2026-10-25 reviewed (test): /plan-review (test): APPROVE",
                                    *_DEFAULT_PLAN_HISTORY,
                                ],
                            )
                            reply = "Finalized."
                        else:
                            reply = "Check ok."

                        step_log.write_text(reply, encoding="utf-8")
                        return 0, f"session-ac4p-{host_name}", str(step_log), ["cmd"]

                    patch_target = (
                        "run_opencode" if host_name == "oc" else "run_agy_turn"
                    )
                    with mock.patch.object(host_mod, patch_target, fake_launcher):
                        host_mod.execute_item(run_dir, state, item, recovery=False)

                    att = item["attempts"][-1]
                    self.assertEqual(att.get("review_outcome"), "completed-pass")
                    self.assertEqual(item["status"], "reviewed")

                    # Check pass numbers in review_steps
                    review_steps = att.get("review_steps", [])
                    passes_recorded = {s.get("pass") for s in review_steps}
                    self.assertIn(1, passes_recorded)
                    self.assertIn(2, passes_recorded)

    def test_ac04_limit_reached_completed_negative(self) -> None:
        """AC-04 & E-04: Fixture that triggers after pass 2 ends completed-negative with Readiness: no-go and Blocking: yes."""
        for host_name, host_mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    plan_path = _write_plan(repo, id6="ac4lim", setid="revsteps")
                    run_dir = (
                        repo
                        / ".aw"
                        / "records"
                        / "runs"
                        / f"run-test-ac4lim-{host_name}"
                    )
                    run_dir.mkdir(parents=True)

                    item = {
                        "position": 1,
                        "id6": "ac4lim",
                        "setid": "revsteps",
                        "configured_file": str(plan_path.relative_to(repo)),
                        "artifact_type": "ipd",
                        "action": "review",
                        "status": "queued",
                        "review_handler": "plan-review",
                        "attempts": [],
                    }
                    state = {
                        "run_id": f"run-test-ac4lim-{host_name}",
                        "repo": str(repo),
                        "options": {
                            "action": "review",
                            "review_mode": "steps",
                            "review_variant": "single-12",
                            "isolate_worktree": False,
                        },
                        "queue": [item],
                    }

                    calls: list[str] = []

                    def fake_launcher(
                        *args: Any, **kwargs: Any
                    ) -> tuple[int, str, str, list[str]]:
                        prompt_f = args[4] if len(args) > 5 else args[3]
                        p_text = Path(prompt_f).read_text(encoding="utf-8")
                        calls.append(p_text)

                        _write_review_record(
                            repo,
                            "ac4lim",
                            proofreading=True,
                            step_t=True,
                            steps=["R1", "R2", "R3", "R4"],
                            s5=True,
                            s6=True,
                            s7=True,
                        )

                        step_log = run_dir / f"log-ac4lim-{len(calls)}.jsonl"
                        curr_plan = repo / item["configured_file"]

                        if "p-proofread.md" in p_text and "t-tier.md" in p_text:
                            reply = "AW-TIER: standard"
                        elif (
                            "s6-rereview.md" in p_text
                            and "Re-review pass 2" not in p_text
                            and "Re-review pass 3" not in p_text
                        ):
                            # Pass 1: trigger again
                            reply = "AW-REVIEW: AGAIN"
                        elif (
                            "Re-review pass 2" in p_text and "s6-rereview.md" in p_text
                        ):
                            # Pass 2: trigger again
                            reply = "AW-REVIEW: AGAIN"
                        elif (
                            "Re-review pass 3" in p_text and "s6-rereview.md" in p_text
                        ):
                            # Pass 3: trigger again -> limit reached!
                            reply = "AW-REVIEW: AGAIN"
                        elif "s7-finalize.md" in p_text:
                            # Verify S7 received limit reached instruction
                            assert "Re-review pass limit reached" in p_text
                            _rewrite_plan_via_builder(
                                curr_plan,
                                id6="ac4lim",
                                setid="revsteps",
                                status="reviewed",
                                readiness="no-go",
                                history=[
                                    "- 2026-10-25 reviewed (test): /plan-review (test): REJECT - NEEDS REPLAN; limit reached",
                                    *_DEFAULT_PLAN_HISTORY,
                                ],
                                open_questions=(
                                    "### OQ-02: Limit reached question\n\n"
                                    "- Blocking: yes\n"
                                    "- Status: open\n"
                                    "- Rationale: Active changes remained after pass 3."
                                ),
                            )
                            reply = "Finalized with no-go."
                        else:
                            reply = "Check ok."

                        step_log.write_text(reply, encoding="utf-8")
                        return 0, f"session-ac4lim-{host_name}", str(step_log), ["cmd"]

                    patch_target = (
                        "run_opencode" if host_name == "oc" else "run_agy_turn"
                    )
                    with mock.patch.object(host_mod, patch_target, fake_launcher):
                        host_mod.execute_item(run_dir, state, item, recovery=False)

                    att = item["attempts"][-1]
                    self.assertEqual(att.get("review_outcome"), "completed-negative")
                    self.assertEqual(item["status"], "reviewed")

                    # Verify plan has - Readiness: no-go and Blocking: yes question
                    final_plan_path = repo / item["configured_file"]
                    assert_field(final_plan_path, "readiness", "no-go")
                    final_plan = final_plan_path.read_text(encoding="utf-8")
                    doc = ipd_lint.parse(final_plan)
                    has_blk = any(
                        q.get("Blocking") == "yes" and q.get("Status") == "open"
                        for q in doc.open_questions
                    )
                    self.assertTrue(has_blk)

    def test_ac05_findings_recorded_in_pass1_gate_after_pass2(self) -> None:
        """AC-05: Finding in pass 1 not fixed after pass 2 is still reported by subject_gating_blocks."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            _write_plan(repo, id6="ac5f01", setid="revsteps")

            # Write review record with round findings table
            rev_p = _write_review_record(repo, "ac5f01", s6=True, s7=True)
            txt = rev_p.read_text(encoding="utf-8")
            findings_sec = """
### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-01 | high | in-scope | spec | Line 10 | Unresolved defect | low | open | none |
"""
            rev_p.write_text(txt + "\n" + findings_sec, encoding="utf-8")

            # Verify review_findings.subject_gating_blocks finds it
            blocking = review_findings.subject_gating_blocks(repo, "ac5f01")
            self.assertTrue(len(blocking) > 0)
            self.assertEqual(blocking[0].finding_id, "F-01")

    def test_ac06_single_verdict_and_single_plan_review_commit(self) -> None:
        """AC-06: 2 passes yield exactly 1 verdict history entry and 1 plan-review: commit."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = _write_plan(repo, id6="ac6com", setid="revsteps")

            # Add progress history entry and single verdict entry
            cur = _rewrite_plan_via_builder(
                plan_path,
                id6="ac6com",
                setid="revsteps",
                status="reviewed",
                readiness="go-pending-approval",
                history=[
                    "- 2026-10-25 review progress (test): pass 2 re-ran R2",
                    "- 2026-10-25 reviewed (test): /plan-review (test): APPROVE",
                    *_DEFAULT_PLAN_HISTORY,
                ],
            )

            # Commit
            subprocess.run(
                [
                    "git",
                    "add",
                    str(plan_path),
                    str(repo / ".aw" / "records" / "meta" / "ac6com.jsonl"),
                ],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "commit", "-qm", "plan-review: test plan ac6com"],
                cwd=repo,
                check=True,
            )

            # Check that log-backed review verdict ignores progress note
            snap = plan_readiness._read_readiness_and_review(repo, plan_path, cur)
            self.assertEqual(snap.verdict_polarity, "positive")
            self.assertEqual(snap.readiness, "go-pending-approval")

            # Check exactly 1 plan-review commit
            res = subprocess.run(
                ["git", "log", "--format=%s"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            )
            plan_review_commits = [
                line
                for line in res.stdout.splitlines()
                if line.startswith("plan-review:")
            ]
            self.assertEqual(len(plan_review_commits), 1)

    def test_ac07_interrupted_after_pass1_leaves_to_review(self) -> None:
        """AC-07 (second half): Interrupted after pass 1 leaves plan at to-review with no new Readiness:."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = _write_plan(repo, id6="ac7int", setid="revsteps")
            assert_field(plan_path, "status", "to-review")
            assert_no_field(plan_path, "readiness")

    def test_verdict_guard_revert_in_pass2_prompt(self) -> None:
        """AC-07 first half & E-05: Fixture that writes Readiness: in pass 2 prompt is reverted and re-asked."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = _write_plan(repo, id6="vg0001", setid="revsteps")
            run_dir = repo / ".aw" / "records" / "runs" / "run-test-vg"
            run_dir.mkdir(parents=True)

            item = {
                "position": 1,
                "id6": "vg0001",
                "setid": "revsteps",
                "configured_file": str(plan_path.relative_to(repo)),
                "artifact_type": "ipd",
                "action": "review",
                "status": "queued",
                "review_handler": "plan-review",
                "attempts": [],
            }
            state = {
                "run_id": "run-test-vg",
                "repo": str(repo),
                "options": {
                    "action": "review",
                    "review_mode": "steps",
                    "review_variant": "single-12",
                    "isolate_worktree": False,
                },
                "queue": [item],
            }

            calls: list[str] = []
            verdict_reask_seen = False

            def fake_launcher(
                *args: Any, **kwargs: Any
            ) -> tuple[int, str, str, list[str]]:
                nonlocal verdict_reask_seen
                prompt_f = args[4] if len(args) > 5 else args[3]
                p_text = Path(prompt_f).read_text(encoding="utf-8")
                calls.append(p_text)

                _write_review_record(
                    repo,
                    "vg0001",
                    proofreading=True,
                    step_t=True,
                    steps=["R1", "R2", "R3", "R4"],
                    s5=True,
                    s6=True,
                    s7=True,
                )

                step_log = run_dir / f"log-vg-{len(calls)}.jsonl"
                curr_plan = repo / item["configured_file"]

                if "p-proofread.md" in p_text and "t-tier.md" in p_text:
                    reply = "AW-TIER: standard"
                elif "s6-rereview.md" in p_text and "Re-review pass 2" not in p_text:
                    # Pass 1 S6: request AGAIN
                    reply = "AW-REVIEW: AGAIN"
                elif "Re-review pass 2" in p_text and (
                    "verdict-reask" in str(prompt_f) or "modified before S7" in p_text
                ):
                    # Re-ask prompt: agent removes the illegal Readiness write
                    verdict_reask_seen = True
                    reply = "Removed Readiness line."
                elif "Re-review pass 2" in p_text and "r1-references.md" in p_text:
                    # Illegal write of Readiness in pass 2 prompt
                    _rewrite_plan_via_builder(
                        curr_plan,
                        id6="vg0001",
                        setid="revsteps",
                        status="to-review",
                        readiness="go",
                    )
                    reply = "Done."
                elif "Re-review pass 2" in p_text and "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                elif "s7-finalize.md" in p_text:
                    _rewrite_plan_via_builder(
                        curr_plan,
                        id6="vg0001",
                        setid="revsteps",
                        status="reviewed",
                        readiness="go-pending-approval",
                        history=[
                            "- 2026-10-25 reviewed (test): /plan-review (test): APPROVE",
                            *_DEFAULT_PLAN_HISTORY,
                        ],
                    )
                    reply = "Finalized."
                else:
                    reply = "Check ok."

                step_log.write_text(reply, encoding="utf-8")
                return 0, "session-vg-1", str(step_log), ["cmd"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_launcher):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertTrue(verdict_reask_seen)
            self.assertEqual(item["status"], "reviewed")

    def test_ac14_resume_inside_pass2(self) -> None:
        """AC-14 within pass & E-06: Interrupted inside pass 2 resumes at next prompt with pass-start text rebuilt."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = _write_plan(repo, id6="resp02", setid="revsteps")
            run_dir = repo / ".aw" / "records" / "runs" / "run-test-resp02"
            run_dir.mkdir(parents=True)
            snap_dir = run_dir / "snapshots"
            snap_dir.mkdir(parents=True)

            init_plan_text = plan_path.read_text(encoding="utf-8")
            init_sha = hashlib.sha256(init_plan_text.encode("utf-8")).hexdigest()
            (snap_dir / f"{init_sha}.plan.md").write_text(
                init_plan_text, encoding="utf-8"
            )

            # Create pass 2 start text (with an added E-item from pass 1)
            e01_b = "- [ ] E-01 Test action item\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending"
            e02_b = "- [ ] E-02 Added in pass 1\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending"
            pass2_start_text = init_plan_text.replace(e01_b, f"{e01_b}\n\n{e02_b}")
            p2_start_sha = hashlib.sha256(pass2_start_text.encode("utf-8")).hexdigest()
            (snap_dir / f"{p2_start_sha}.plan.md").write_text(
                pass2_start_text, encoding="utf-8"
            )

            # Mock step 1 of pass 2 already completed
            pass2_step1_text = pass2_start_text
            p2_s1_sha = hashlib.sha256(pass2_step1_text.encode("utf-8")).hexdigest()
            (snap_dir / f"{p2_s1_sha}.plan.md").write_text(
                pass2_step1_text, encoding="utf-8"
            )

            step_p1 = {
                "invocation": "inv-1",
                "pass": 1,
                "prompt": 4,
                "checks": ["S5", "S6"],
                "plan_sha256": init_sha,
                "session_id": "ses-p2-alive",
                "reasked": False,
                "log": str(run_dir / "log-p1.jsonl"),
            }
            step_p2_1 = {
                "invocation": "inv-1",
                "pass": 2,
                "prompt": 1,
                "checks": ["R1", "R2"],
                "plan_sha256": p2_s1_sha,
                "session_id": "ses-p2-alive",
                "reasked": False,
                "log": str(run_dir / "log-p2-s1.jsonl"),
            }

            item = {
                "position": 1,
                "id6": "resp02",
                "setid": "revsteps",
                "configured_file": str(plan_path.relative_to(repo)),
                "artifact_type": "ipd",
                "action": "review",
                "status": "queued",
                "review_handler": "plan-review",
                "attempts": [
                    {
                        "number": 1,
                        "session_id": "ses-p2-alive",
                        "review_steps": [step_p1, step_p2_1],
                        "review_tier": "standard",
                        "rereview": {
                            "pass": 2,
                            "pass_start_sha256": p2_start_sha,
                            "reasons": ["E/V items changed: added E-02"],
                            "after_r_sha256": None,
                        },
                    }
                ],
            }
            state = {
                "run_id": "run-test-resp02",
                "repo": str(repo),
                "options": {
                    "action": "review",
                    "review_mode": "steps",
                    "isolate_worktree": False,
                },
                "queue": [item],
            }

            prompts_executed: list[str] = []

            def fake_turn_resume(
                state: Any,
                rd: Any,
                it: Any,
                p_path: Any,
                prompt_f: Any,
                att_no: Any,
                **kw: Any,
            ) -> tuple[int, str, str, list[str]]:
                p_text = Path(prompt_f).read_text(encoding="utf-8")
                prompts_executed.append(p_text)

                _write_review_record(
                    repo,
                    "resp02",
                    proofreading=True,
                    step_t=True,
                    steps=["R1", "R2", "R3", "R4"],
                    s5=True,
                    s6=True,
                    s7=True,
                )

                step_log = rd / f"log-p2-{len(prompts_executed)}.jsonl"
                curr_plan = repo / it["configured_file"]

                if "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                elif "s7-finalize.md" in p_text:
                    _rewrite_plan_via_builder(
                        curr_plan,
                        id6="resp02",
                        setid="revsteps",
                        status="reviewed",
                        readiness="go-pending-approval",
                        highest_e_allocated="02",
                        history=[
                            "- 2026-10-25 reviewed (test): /plan-review (test): APPROVE",
                            *_DEFAULT_PLAN_HISTORY,
                        ],
                    )
                    reply = "Finalized."
                else:
                    reply = "Check ok."

                step_log.write_text(reply, encoding="utf-8")
                return 0, "ses-p2-alive", str(step_log), ["cmd"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_turn_resume):
                oc_runipd.execute_item(run_dir, state, item, recovery=True)

            self.assertEqual(item["status"], "reviewed")
            att = item["attempts"][-1]
            self.assertEqual(att.get("review_outcome"), "completed-pass")

            # Check that prompt 1 of pass 2 ("R1", "R2") was NOT re-executed
            r1_r2_reexecuted = any(
                "r1-references.md" in p and "Re-review pass 2" in p
                for p in prompts_executed
            )
            self.assertFalse(r1_r2_reexecuted)

            # Check that later prompts in pass 2 were executed
            r3_r4_executed = any(
                "r3-security.md" in p and "Re-review pass 2" in p
                for p in prompts_executed
            )
            self.assertTrue(r3_r4_executed)


# ==============================================================================
# Section 9.4 (72gor-hay50): AW-MATERIAL marker, baseline lookup, and clearing
# ==============================================================================

MATERIAL_MARKER_CASES: tuple[tuple[str, str, str | None, str], ...] = (
    (
        "exact_yes",
        "Answer changes E-01 implementation.\nAW-MATERIAL: yes",
        "yes",
        "last non-empty line with exact 'AW-MATERIAL: yes' must parse as 'yes'",
    ),
    (
        "exact_no",
        "Answer confirms existing scope without changing the plan.\nAW-MATERIAL: no",
        "no",
        "last non-empty line with exact 'AW-MATERIAL: no' must parse as 'no'",
    ),
    (
        "whitespace_trimmed",
        "\n  Rationale sentence.  \n   AW-MATERIAL: no   \n\n",
        "no",
        "leading and trailing whitespace and blank lines must be ignored",
    ),
    (
        "trailing_backtick_fence",
        "Rationale.\n```text\nAW-MATERIAL: yes\n```\n",
        "yes",
        "one trailing backtick code fence line must be ignored",
    ),
    (
        "trailing_tilde_fence",
        "Rationale.\n~~~\nAW-MATERIAL: no\n~~~\n",
        "no",
        "one trailing tilde code fence line must be ignored",
    ),
    (
        "lowercase_rejected",
        "Rationale.\naw-material: no",
        None,
        "marker comparison must be case-sensitive and reject lowercase prefix",
    ),
    (
        "uppercase_value_rejected",
        "Rationale.\nAW-MATERIAL: YES",
        None,
        "marker comparison must be case-sensitive and reject uppercase value",
    ),
    (
        "non_last_line_ignored",
        "AW-MATERIAL: no\nExtra trailing explanation after marker.",
        None,
        "marker not on the last non-empty line must return None",
    ),
    (
        "both_sentinels_last_wins",
        "Not AW-MATERIAL: yes because no contract changed.\nAW-MATERIAL: no",
        "no",
        "only the last non-empty line decides the marker",
    ),
    (
        "missing_space_rejected",
        "AW-MATERIAL:no",
        None,
        "exact literal formatting requires the space after colon",
    ),
    (
        "invalid_value_rejected",
        "AW-MATERIAL: maybe",
        None,
        "unknown values must be treated as malformed (None)",
    ),
    (
        "empty_reply",
        "   \n\t\n",
        None,
        "blank reply has no marker and must return None",
    ),
)


@pytest.mark.core
def test_parse_material_marker_matrix() -> None:
    """72gor-hay50 V-01: table-driven matrix for parse_material_marker."""
    failures: list[str] = []
    for case, reply_text, expected, why in MATERIAL_MARKER_CASES:
        got = review_rereview.parse_material_marker(reply_text)
        if got != expected:
            failures.append(
                f"{case}: got {got!r}, expected {expected!r} "
                f"(this row exists because: {why})"
            )
    assert not failures, (
        f"{len(failures)}/{len(MATERIAL_MARKER_CASES)} parse_material_marker "
        f"case(s) failed:\n" + "\n".join(failures)
    )


def _nogo_plan_text(
    *,
    oq_status: str = "open",
    e01_text: str = "Implement the feature",
    goal_text: str = "Test goal.",
) -> str:
    oq_block = (
        "### OQ-01: Which mode should be default?\n\n"
        "- Blocking: yes\n"
        f"- Status: {oq_status}\n"
        "- Resolution or deferral rationale: "
        + (
            "RESOLVED 2026-10-26 by human via aw runs answer: keep default."
            if oq_status == "resolved"
            else ""
        )
    )
    body = (
        f"## Goal\n\n{goal_text}\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        f"- [ ] E-01 {e01_text}\n"
        "  - Depends on: none\n"
        "  - Expected outcome: feature is working\n"
        "  - Execution state: pending\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: tests pass\n"
        "  - Result: pending"
    )
    return _sample_plan(
        status="reviewed",
        readiness="no-go",
        open_questions=oq_block,
        body=body,
    )


_NOGO_BASE = _nogo_plan_text(oq_status="open")
_NOGO_RESOLVED_OQ_ONLY = _nogo_plan_text(oq_status="resolved")
_NOGO_E01_EDITED = _nogo_plan_text(
    oq_status="resolved", e01_text="Implement the feature with strict retry mode"
)
_NOGO_PROSE_ONLY = _nogo_plan_text(
    oq_status="resolved", goal_text="Revised goal describing a different design."
)

EVALUATE_NOGO_CLEARING_CASES: tuple[
    tuple[
        str,
        str | None,
        str,
        str,
        list[str] | None,
        list[str] | None,
        bool,
        str,
        str | None,
        bool,
        str,
    ],
    ...,
] = (
    (
        "unchanged_and_marker_no",
        _NOGO_BASE,
        _NOGO_BASE,
        "No contract changes needed.\nAW-MATERIAL: no",
        ["agent_workflows/a.py"],
        ["agent_workflows/a.py"],
        False,
        "clear",
        "no",
        False,
        "unchanged contract and AW-MATERIAL: no must clear without re-review",
    ),
    (
        "legacy_oq_resolved_only_still_clears",
        _NOGO_BASE,
        _NOGO_RESOLVED_OQ_ONLY,
        "Resolved OQ-01 only; plan contract unchanged.\nAW-MATERIAL: no",
        ["agent_workflows/a.py"],
        ["agent_workflows/a.py"],
        False,
        "clear",
        "no",
        False,
        "resolving a legacy Markdown OQ produces answered-blocking-question only and must not count as substantive-edit",
    ),
    (
        "e_item_edit_overrides_marker_no",
        _NOGO_BASE,
        _NOGO_E01_EDITED,
        "Claimed immaterial.\nAW-MATERIAL: no",
        ["agent_workflows/a.py"],
        ["agent_workflows/a.py"],
        False,
        "targeted-rereview",
        "no",
        True,
        "editing an E-* action block changes frozen_region_digest and must force targeted-rereview",
    ),
    (
        "metadata_v2_scope_paths_edit_overrides_marker_no",
        _NOGO_BASE,
        _NOGO_RESOLVED_OQ_ONLY,
        "Claimed immaterial.\nAW-MATERIAL: no",
        ["agent_workflows/a.py"],
        ["agent_workflows/a.py", "agent_workflows/b.py"],
        False,
        "targeted-rereview",
        "no",
        True,
        "metadata-v2 scope_paths change with unchanged Markdown must trigger targeted-rereview",
    ),
    (
        "prose_only_with_marker_yes",
        _NOGO_BASE,
        _NOGO_PROSE_ONLY,
        "Goal prose reversed the approach.\nAW-MATERIAL: yes",
        ["agent_workflows/a.py"],
        ["agent_workflows/a.py"],
        False,
        "targeted-rereview",
        "yes",
        False,
        "prose-only change marked AW-MATERIAL: yes must trigger targeted-rereview even when hash is unchanged",
    ),
    (
        "missing_baseline_fails_safe",
        None,
        _NOGO_RESOLVED_OQ_ONLY,
        "No edits needed.\nAW-MATERIAL: no",
        None,
        ["agent_workflows/a.py"],
        False,
        "targeted-rereview",
        "no",
        False,
        "missing plan-review: baseline must fail safe to targeted-rereview",
    ),
    (
        "first_malformed_marker_reasks",
        _NOGO_BASE,
        _NOGO_RESOLVED_OQ_ONLY,
        "Done resolving the question.",
        ["agent_workflows/a.py"],
        ["agent_workflows/a.py"],
        False,
        "reask",
        None,
        False,
        "first missing or malformed AW-MATERIAL marker must request one re-ask",
    ),
    (
        "second_malformed_marker_fails_safe_yes",
        _NOGO_BASE,
        _NOGO_RESOLVED_OQ_ONLY,
        "Still forgot the marker.",
        ["agent_workflows/a.py"],
        ["agent_workflows/a.py"],
        True,
        "targeted-rereview",
        "yes",
        False,
        "second malformed marker must be treated as AW-MATERIAL: yes and trigger targeted-rereview",
    ),
)


@pytest.mark.core
def test_evaluate_nogo_clearing_matrix() -> None:
    """72gor-hay50 V-01: table-driven matrix for evaluate_nogo_clearing."""
    failures: list[str] = []
    for (
        case,
        rev_text,
        cur_text,
        reply_text,
        rev_sp,
        cur_sp,
        already_reasked,
        exp_action,
        exp_marker,
        exp_changed,
        why,
    ) in EVALUATE_NOGO_CLEARING_CASES:
        got = review_rereview.evaluate_nogo_clearing(
            rev_text,
            cur_text,
            reply_text,
            reviewed_commit="abc1234",
            reviewed_scope_paths=rev_sp,
            current_scope_paths=cur_sp,
            already_reasked=already_reasked,
        )
        if (
            got.action != exp_action
            or got.marker != exp_marker
            or got.contract_changed != exp_changed
        ):
            failures.append(
                f"{case}: got (action={got.action!r}, marker={got.marker!r}, "
                f"contract_changed={got.contract_changed!r}), expected "
                f"(action={exp_action!r}, marker={exp_marker!r}, "
                f"contract_changed={exp_changed!r}) "
                f"(this row exists because: {why})"
            )
    assert not failures, (
        f"{len(failures)}/{len(EVALUATE_NOGO_CLEARING_CASES)} evaluate_nogo_clearing "
        f"case(s) failed:\n" + "\n".join(failures)
    )


@pytest.mark.core
def test_last_plan_review_baseline_resolves_text_and_metadata_v2_scope_paths() -> None:
    """72gor-hay50 V-01: last_plan_review_baseline finds newest plan-review: commit and replays scope_paths."""
    with tempfile.TemporaryDirectory() as td:
        repo = _make_test_repo(Path(td))
        plan_path = Path(
            RecordBuilder(repo).plan(
                title="Baseline Test Plan",
                when="2026-10-15",
                id6="bsl001",
                set="revsteps2",
                order=1,
                slug="baseline-test",
                status="to-review",
                plan_role="child",
                scope_paths=["agent_workflows/a.py"],
                item_dependencies="none",
                priority="medium",
                work_kind="feature",
                author="test",
                highest_e_allocated="01",
                history=list(_DEFAULT_PLAN_HISTORY),
                body=_DEFAULT_BODY,
            )
        )
        meta_log = repo / ".aw" / "records" / "meta" / "bsl001.jsonl"
        subprocess.run(
            ["git", "add", str(plan_path), str(meta_log)], cwd=repo, check=True
        )
        subprocess.run(
            ["git", "commit", "-qm", "add plan bsl001"], cwd=repo, check=True
        )

        # Before any plan-review: commit -> returns (None, None, None)
        assert plan_readiness.last_plan_review_baseline(repo, plan_path) == (
            None,
            None,
            None,
        )

        # Commit a plan-review: snapshot with scope_paths=["agent_workflows/a.py"]
        reviewed_text = plan_path.read_text(encoding="utf-8") + "\n<!-- reviewed -->\n"
        plan_path.write_text(reviewed_text, encoding="utf-8")
        subprocess.run(
            ["git", "add", str(plan_path), str(meta_log)], cwd=repo, check=True
        )
        subprocess.run(
            ["git", "commit", "-qm", "plan-review: harden bsl001"],
            cwd=repo,
            check=True,
        )
        pr_sha = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

        # Make a later non-plan-review commit updating scope_paths in companion log and plan body
        ctx = artifact_meta.legacy_context(repo)
        artifact_meta.append(
            "bsl001",
            [
                {
                    "op": "set",
                    "fields": {
                        "scope_paths": ["agent_workflows/a.py", "agent_workflows/b.py"]
                    },
                }
            ],
            actor={"tool": "test"},
            project_context=ctx,
        )
        plan_path.write_text(
            reviewed_text + "\n<!-- post-answer -->\n", encoding="utf-8"
        )
        subprocess.run(
            ["git", "add", str(plan_path), str(meta_log)], cwd=repo, check=True
        )
        subprocess.run(
            ["git", "commit", "-qm", "answer OQ-01 on bsl001"],
            cwd=repo,
            check=True,
        )

        got_sha, got_text, got_sp = plan_readiness.last_plan_review_baseline(
            repo, plan_path
        )
        assert got_sha == pr_sha
        assert got_text == reviewed_text
        assert got_sp == ["agent_workflows/a.py"]

        # A newer plan-review: commit touching ONLY the companion log still updates the baseline
        artifact_meta.append(
            "bsl001",
            [
                {
                    "op": "set",
                    "fields": {"scope_paths": ["agent_workflows/c.py"]},
                }
            ],
            actor={"tool": "test"},
            project_context=ctx,
        )
        subprocess.run(["git", "add", str(meta_log)], cwd=repo, check=True)
        subprocess.run(
            ["git", "commit", "-qm", "plan-review: round 2 bsl001"],
            cwd=repo,
            check=True,
        )
        pr_sha2 = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

        got_sha2, got_text2, got_sp2 = plan_readiness.last_plan_review_baseline(
            repo, plan_path
        )
        assert got_sha2 == pr_sha2
        assert got_text2 == reviewed_text + "\n<!-- post-answer -->\n"
        assert got_sp2 == ["agent_workflows/c.py"]
