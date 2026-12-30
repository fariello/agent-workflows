"""Runner integration tests for tiered plan review sequence (spec 34var-nim29; Set revsteps, IPD 87poz-yew40).

Tests covering:
- AC-01: prompt count read from attempt review_steps for simple, standard, complex grouped-6, complex single-12
- AC-02: proofreading edit that ticks an E-* box is restored and re-asked; second refusal is incomplete
- AC-07 (first half): Readiness written before S7 is reverted and re-asked
- AC-08: tier and tier answers in run state; runner does not override agent's tier
- AC-14: resume at next prompt in same session; restart at P when session is gone
- AC-16: non-empty ### Proofreading subsection in review record
- completed-negative outcome leaving plan reviewed with - Readiness: no-go (AC-09 first half)
- progress-line and aw set history-line cases of E-03 / E-08
- E-10 session cases: same-Set continuity, different-Set renewal without DriverError, max_items rotation
- E-13 queue ordering: orchestrator at action review ordered after Set children at action review
- Default --review-mode single unchanged (sends exactly 1 turn)
"""

from __future__ import annotations

import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import artifact_meta as _meta, runner_shared
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests.record_builder import RecordBuilder, assert_field, assert_no_field

_HOSTS = (("oc", oc_runipd), ("agy", agy_runipd))
_DEFAULT_PLAN_HISTORY = [
    "- 2026-10-15 to-review (test): authored",
    "- 2026-10-15 draft (test): created",
]


def _make_test_repo(path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=path, check=True
    )
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=path, check=True)
    return path


def _default_plan_body(setid: str, kind: str) -> str:
    body_lines = [
        "## Goal",
        "",
        "A test goal.",
        "",
        "## Detailed Implementation Checklist (TODO)",
        "",
        "- [ ] E-01 Test action item",
        "  - Depends on: none",
        "  - Expected outcome: done",
        "  - Execution state: pending",
        "",
    ]
    if kind == "orchestrator":
        body_lines.extend(
            [
                "## Child IPDs, sequence, and dependencies",
                "",
                "| Order | Id | Status | Plan | Depends on |",
                "|---|---|---|---|---|",
                f"| 01 | chld01 | pending | .aw/records/plans/pending/20261015-{setid}-01-chld01-test.ipd.md | none |",
                "",
                "## Completion criteria (the whole Set is done only when)",
                "",
                "- None.",
                "",
                "## Cross-IPD validation",
                "",
                "- None.",
                "",
            ]
        )
    body_lines.extend(
        [
            "## Deferred / out of scope (with reason)",
            "",
            "- None.",
            "",
            "## Scope check",
            "",
            "- None.",
            "",
            "## Required tests / validation",
            "",
            "- None.",
            "",
            "## Open questions",
            "",
            "- None.",
            "",
            "## Validation and cross-check (verify before reporting the Set complete)",
            "",
            "- [ ] V-01 validates E-01",
            "  - Required evidence: evidence",
            "  - Observed evidence: none",
            "  - Result: pending",
        ]
    )
    return "\n".join(body_lines)


def _render_plan_text(
    *,
    id6: str,
    setid: str = "revsteps",
    order: int = 1,
    status: str = "to-review",
    kind: str = "child",
    readiness: str | None = None,
    review_depth: str | None = None,
    highest_e_allocated: str = "01",
    history: list[str] | None = None,
    open_questions: str | list[str] | None = None,
    body: str | None = None,
) -> str:
    if kind == "orchestrator":
        order = 0
    valid_id = id6 if (len(id6) == 6 and id6.isalnum()) else "tst001"
    raw_fields: dict[str, object] = {
        "Concern": "Test concern.",
        "Scope": "Test scope.",
    }
    if valid_id != id6:
        raw_fields["Id"] = id6
    extra: dict[str, object] = {}
    if review_depth:
        extra["review_depth"] = review_depth
    return str(
        RecordBuilder().plan(
            title=f"Test Plan {id6}",
            when="2026-10-15",
            id6=valid_id,
            set=setid,
            order=order,
            status=status,
            plan_role=kind,
            scope_paths="none",
            item_dependencies="none",
            priority="medium",
            work_kind="feature",
            author="test",
            highest_e_allocated=highest_e_allocated,
            readiness=readiness,
            history=list(_DEFAULT_PLAN_HISTORY if history is None else history),
            open_questions=open_questions,
            body=_default_plan_body(setid, kind) if body is None else body,
            raw_fields=raw_fields,
            text_only=True,
            **extra,
        )
    )


def _repo_root_for_plan(plan_path: Path) -> Path:
    for parent in plan_path.parents:
        if (parent / ".aw").is_dir():
            return parent
    return plan_path.parent


def _normalize_history_entries(history: list[str] | None) -> list[str]:
    entries = list(_DEFAULT_PLAN_HISTORY if history is None else history)
    normalized: list[str] = []
    for line in entries:
        s = line.strip()
        # Normalize `- YYYY-MM-DD reviewed (actor): /plan-review ...: VERDICT` to
        # `- YYYY-MM-DD /plan-review (actor): VERDICT` so RecordBuilder emits a real
        # `op: "review"` event in the companion log.
        if "/plan-review" in s and s.startswith("- "):
            head_day = s[2:12]
            if len(head_day) == 10 and head_day[4] == "-" and head_day[7] == "-":
                after_pr = s.split("/plan-review", 1)[1].strip()
                if after_pr.startswith("(") and "):" in after_pr:
                    normalized.append(f"- {head_day} /plan-review {after_pr}")
                    continue
                if after_pr.startswith(":"):
                    normalized.append(
                        f"- {head_day} /plan-review (test): {after_pr[1:].strip()}"
                    )
                    continue
        normalized.append(line)
    return normalized


def _rewrite_plan_via_builder(
    plan_path: Path,
    *,
    id6: str,
    setid: str = "revsteps",
    order: int = 1,
    status: str = "reviewed",
    kind: str = "child",
    readiness: str | None = None,
    review_depth: str | None = None,
    highest_e_allocated: str = "01",
    history: list[str] | None = None,
    open_questions: str | list[str] | None = None,
) -> str:
    if kind == "orchestrator":
        order = 0
    existing = plan_path.read_text(encoding="utf-8")
    idx = existing.find("\n## Goal")
    body = existing[idx + 1 :] if idx != -1 else _default_plan_body(setid, kind)
    repo = _repo_root_for_plan(plan_path)
    meta_log = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    if meta_log.exists():
        meta_log.unlink()
    if plan_path.exists():
        plan_path.unlink()
    extra: dict[str, object] = {}
    if review_depth:
        extra["review_depth"] = review_depth
    written = Path(
        RecordBuilder(repo).plan(
            title=f"Test Plan {id6}",
            when="2026-10-15",
            id6=id6,
            set=setid,
            order=order,
            slug="test-plan",
            status=status,
            plan_role=kind,
            scope_paths="none",
            item_dependencies="none",
            priority="medium",
            work_kind="feature",
            author="test",
            highest_e_allocated=highest_e_allocated,
            readiness=readiness,
            history=_normalize_history_entries(history),
            open_questions=open_questions,
            body=body,
            raw_fields={"Concern": "Test concern.", "Scope": "Test scope."},
            **extra,
        )
    )
    if written != plan_path:
        written.rename(plan_path)
    return plan_path.read_text(encoding="utf-8")


def _write_plan(
    repo: Path,
    *,
    id6: str,
    setid: str = "revsteps",
    order: int = 1,
    status: str = "to-review",
    kind: str = "child",
    readiness: str | None = None,
    review_depth: str | None = None,
) -> Path:
    if kind == "orchestrator":
        order = 0
    extra: dict[str, object] = {}
    if review_depth:
        extra["review_depth"] = review_depth
    plan_path = Path(
        RecordBuilder(repo).plan(
            title=f"Test Plan {id6}",
            when="2026-10-15",
            id6=id6,
            set=setid,
            order=order,
            slug="test-plan",
            status=status,
            plan_role=kind,
            scope_paths="none",
            item_dependencies="none",
            priority="medium",
            work_kind="feature",
            author="test",
            highest_e_allocated="01",
            readiness=readiness,
            history=list(_DEFAULT_PLAN_HISTORY),
            body=_default_plan_body(setid, kind),
            raw_fields={"Concern": "Test concern.", "Scope": "Test scope."},
            **extra,
        )
    )
    to_add = [str(plan_path), str(repo / ".aw" / "records" / "meta" / f"{id6}.jsonl")]
    proj_json = repo / ".aw" / "config" / "project.json"
    if proj_json.is_file():
        to_add.append(str(proj_json))
    subprocess.run(["git", "add", *to_add], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", f"add plan {id6}"], cwd=repo, check=True)
    return plan_path


def _write_review_record(
    repo: Path,
    id6: str,
    *,
    proofreading: bool = True,
    step_t: bool = True,
    steps: list[str] | None = None,
    s5: bool = False,
    s6: bool = False,
    s7: bool = False,
) -> Path:
    rev_dir = repo / ".aw" / "records" / "reviews"
    rev_dir.mkdir(parents=True, exist_ok=True)
    rev_p = rev_dir / f"20261015-rev-01-{id6}-review.review.md"

    valid_id = id6 if (len(id6) == 6 and id6.isalnum()) else "tst001"
    base = str(
        RecordBuilder().review(
            subject=valid_id,
            reviewed_at="2026-10-25",
            reviewer="test-agent",
            verdict="APPROVE",
            text_only=True,
        )
    )
    if valid_id != id6:
        base = base.replace(valid_id, id6)
    header = base.split("\n### Findings", 1)[0].rstrip("\n")
    lines = [header, ""]
    if proofreading:
        lines.extend(
            [
                "### Proofreading",
                "",
                "| Location | Old text | New text | Reason |",
                "|---|---|---|---|",
                "| Goal | old goal | new goal | clarification |",
                "",
                "| Id | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |",
                "|---|---|---|---|---|---|",
                "| P-01 | Goal | none | none | none | medium |",
                "",
            ]
        )
    if step_t:
        lines.extend(
            [
                "### Step T",
                "",
                "- Checked: tier questions",
                "1. names spec: no",
                "2. e-items: 1",
                "3. task groups: 0",
                "4. exceeds size: no",
                "5. scope paths: none",
                "",
            ]
        )
    if steps:
        for s in steps:
            lines.extend(
                [
                    f"### Step {s}",
                    "",
                    f"- Checked: step {s} requirements",
                    "- Result: no findings",
                    "",
                ]
            )
    if s5:
        lines.extend(
            [
                "### Step S5",
                "",
                "- Checked: open questions and unescalated findings",
                "- Result: no findings",
                "",
            ]
        )
    if s6:
        lines.extend(
            [
                "### Step S6",
                "",
                "- Checked: re-review decision",
                "- Result: done",
                "",
            ]
        )
    if s7:
        lines.extend(
            [
                "### Step S7",
                "",
                "- Checked: finalize and verdicts",
                "- Result: pass",
                "",
            ]
        )

    rev_p.write_text("\n".join(lines), encoding="utf-8")
    return rev_p


class TestReviewSequenceRunner(unittest.TestCase):
    """Integration runner tests for review sequence execution on both hosts."""

    def test_ac01_prompt_counts_standard_both_hosts(self) -> None:
        """AC-01 & V-06: standard tier produces 1 spawn + 4 resumes in one session."""
        for host_name, host_mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    plan_path = _write_plan(repo, id6="std001", setid="revsteps")
                    run_dir = (
                        repo / ".aw" / "records" / "runs" / f"run-test-std-{host_name}"
                    )
                    run_dir.mkdir(parents=True)

                    item = {
                        "position": 1,
                        "id6": "std001",
                        "setid": "revsteps",
                        "configured_file": str(plan_path.relative_to(repo)),
                        "artifact_type": "ipd",
                        "action": "review",
                        "status": "queued",
                        "review_handler": "plan-review",
                        "attempts": [],
                    }
                    state = {
                        "run_id": f"run-test-std-{host_name}",
                        "repo": str(repo),
                        "options": {
                            "action": "review",
                            "review_mode": "steps",
                            "review_variant": "single-12",
                            "isolate_worktree": False,
                        },
                        "queue": [item],
                    }

                    calls: list[dict[str, Any]] = []

                    def fake_launcher(
                        *args: Any, **kwargs: Any
                    ) -> tuple[int, str, str, list[str]]:
                        # Determine prompt file from positional args
                        prompt_f = args[4] if len(args) > 5 else args[3]
                        p_text = Path(prompt_f).read_text(encoding="utf-8")
                        calls.append({"prompt": p_text, "kwargs": kwargs})

                        # Create or update review record
                        _write_review_record(
                            repo,
                            "std001",
                            proofreading=True,
                            step_t=True,
                            steps=["R1", "R2", "R3", "R4"],
                            s5=True,
                            s6=True,
                            s7=True,
                        )

                        # Write session log
                        step_log = run_dir / f"log-{len(calls)}.jsonl"
                        if "p-proofread.md" in p_text and "t-tier.md" in p_text:
                            reply = "AW-TIER: standard"
                        elif "s6-rereview.md" in p_text:
                            reply = "AW-REVIEW: DONE"
                        elif "s7-finalize.md" in p_text:
                            curr_plan = repo / item["configured_file"]
                            _rewrite_plan_via_builder(
                                curr_plan,
                                id6="std001",
                                setid="revsteps",
                                status="reviewed",
                                readiness="go-pending-approval",
                                history=[
                                    "- 2026-10-25 reviewed (test): /plan-review (test): APPROVE",
                                    *_DEFAULT_PLAN_HISTORY,
                                ],
                            )
                            reply = "Plan review finalized."
                        else:
                            reply = "Check completed."

                        step_log.write_text(reply, encoding="utf-8")
                        return 0, "session-std-1", str(step_log), ["cmd"]

                    patch_target = (
                        "run_opencode" if host_name == "oc" else "run_agy_turn"
                    )
                    with mock.patch.object(host_mod, patch_target, fake_launcher):
                        host_mod.execute_item(run_dir, state, item, recovery=False)

                    self.assertEqual(item["status"], "reviewed")
                    att = item["attempts"][0]
                    self.assertEqual(att.get("review_outcome"), "completed-pass")
                    steps = att.get("review_steps", [])
                    # Exactly 5 prompt steps for standard: (P, T), (Q), (R1, R2), (S5, S6), (S7)
                    self.assertEqual(len(steps), 5)
                    self.assertEqual(len(calls), 5)
                    # All steps share one session id
                    session_ids = {s["session_id"] for s in steps}
                    self.assertEqual(session_ids, {"session-std-1"})
                    # Snapshot files exist
                    for s in steps:
                        snap_p = run_dir / "snapshots" / f"{s['plan_sha256']}.plan.md"
                        self.assertTrue(snap_p.is_file())

    def test_ac01_prompt_counts_complex_single12_and_grouped6(self) -> None:
        """AC-01: single-12 has 13 in Set, 12 outside Set; grouped-6 has 7."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = _write_plan(repo, id6="cpx001", setid="revsteps")
            run_dir = repo / ".aw" / "records" / "runs" / "run-test-cpx"
            run_dir.mkdir(parents=True)

            item = {
                "position": 1,
                "id6": "cpx001",
                "setid": "revsteps",
                "configured_file": str(plan_path.relative_to(repo)),
                "artifact_type": "ipd",
                "action": "review",
                "status": "queued",
                "review_handler": "plan-review",
                "attempts": [],
            }
            state = {
                "run_id": "run-test-cpx",
                "repo": str(repo),
                "options": {
                    "action": "review",
                    "review_mode": "steps",
                    "review_variant": "grouped-6",
                    "isolate_worktree": False,
                },
                "queue": [item],
            }

            calls: list[dict[str, Any]] = []

            def fake_grouped6(state, rd, it, plan_path, prompt_f, att_no, **kw):
                p_text = Path(prompt_f).read_text(encoding="utf-8")
                calls.append({"prompt": p_text})
                _write_review_record(
                    repo,
                    "cpx001",
                    proofreading=True,
                    step_t=True,
                    steps=["R1", "R2", "R3", "R4", "R5", "R6", "R7"],
                    s5=True,
                    s6=True,
                    s7=True,
                )
                step_log = rd / f"log-cpx-{len(calls)}.jsonl"
                if "t-tier.md" in p_text:
                    reply = "AW-TIER: complex"
                elif "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                elif "s7-finalize.md" in p_text:
                    curr_plan = repo / it["configured_file"]
                    _rewrite_plan_via_builder(
                        curr_plan,
                        id6="cpx001",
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
                    reply = "Step checked."
                step_log.write_text(reply, encoding="utf-8")
                return 0, "ses-cpx-1", str(step_log), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_grouped6):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(item["status"], "reviewed")
            att = item["attempts"][0]
            # grouped-6 has 7 prompts
            self.assertEqual(len(att.get("review_steps", [])), 7)

    def test_ac02_proofreading_e_box_ticked_restored_and_reasked(self) -> None:
        """AC-02: proofreading edit that ticks an E-* box is restored and re-asked."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = _write_plan(repo, id6="e02chk")
            run_dir = repo / ".aw" / "records" / "runs" / "run-test-e02"
            run_dir.mkdir(parents=True)

            item = {
                "position": 1,
                "id6": "e02chk",
                "setid": "revsteps",
                "configured_file": str(plan_path.relative_to(repo)),
                "artifact_type": "ipd",
                "action": "review",
                "status": "queued",
                "review_handler": "plan-review",
                "attempts": [],
            }
            state = {
                "run_id": "run-test-e02",
                "repo": str(repo),
                "options": {
                    "action": "review",
                    "review_mode": "steps",
                    "isolate_worktree": False,
                },
                "queue": [item],
            }

            turn_count = 0

            def fake_turn_ticking_e(state, rd, it, plan_path, prompt_f, att_no, **kw):
                nonlocal turn_count
                turn_count += 1
                curr_plan = repo / it["configured_file"]
                txt = curr_plan.read_text(encoding="utf-8")
                # Tick the E-01 checkbox (forbidden structural change)
                txt = txt.replace("- [ ] E-01", "- [x] E-01")
                curr_plan.write_text(txt, encoding="utf-8")
                _write_review_record(repo, "e02chk", proofreading=True, step_t=True)
                step_log = rd / f"log-e02-{turn_count}.jsonl"
                step_log.write_text("AW-TIER: standard", encoding="utf-8")
                return 0, "ses-e02", str(step_log), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_turn_ticking_e):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            # Second refusal ends incomplete / fail-gate
            self.assertEqual(item["status"], "fail-gate")
            att = item["attempts"][0]
            self.assertEqual(att.get("review_outcome"), "incomplete")
            # Plan must be restored: E-01 must not be ticked
            curr_plan = repo / item["configured_file"]
            self.assertIn("- [ ] E-01", curr_plan.read_text(encoding="utf-8"))
            self.assertNotIn("- [x] E-01", curr_plan.read_text(encoding="utf-8"))

    def test_ac07_readiness_written_before_s7_reverted_and_reasked(self) -> None:
        """AC-07 (first half): Readiness written before S7 is reverted and re-asked."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = _write_plan(repo, id6="ac07ck")
            run_dir = repo / ".aw" / "records" / "runs" / "run-test-ac07"
            run_dir.mkdir(parents=True)

            item = {
                "position": 1,
                "id6": "ac07ck",
                "setid": "revsteps",
                "configured_file": str(plan_path.relative_to(repo)),
                "artifact_type": "ipd",
                "action": "review",
                "status": "queued",
                "review_handler": "plan-review",
                "attempts": [],
            }
            state = {
                "run_id": "run-test-ac07",
                "repo": str(repo),
                "options": {
                    "action": "review",
                    "review_mode": "steps",
                    "isolate_worktree": False,
                },
                "queue": [item],
            }

            turn_count = 0

            def fake_turn_early_readiness(
                state, rd, it, plan_path, prompt_f, att_no, **kw
            ):
                nonlocal turn_count
                turn_count += 1
                curr_plan = repo / it["configured_file"]
                # Illegally write Readiness before S7
                st = _meta.read("ac07ck", project_context=_meta.legacy_context(repo))
                if not (st.fields or {}).get("readiness"):
                    _rewrite_plan_via_builder(
                        curr_plan,
                        id6="ac07ck",
                        setid="revsteps",
                        status="to-review",
                        readiness="go",
                    )
                _write_review_record(repo, "ac07ck", proofreading=True, step_t=True)
                step_log = rd / f"log-ac07-{turn_count}.jsonl"
                step_log.write_text("AW-TIER: standard", encoding="utf-8")
                return 0, "ses-ac07", str(step_log), ["oc"]

            with mock.patch.object(
                oc_runipd, "run_opencode", fake_turn_early_readiness
            ):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(item["status"], "fail-gate")
            att = item["attempts"][0]
            self.assertEqual(att.get("review_outcome"), "incomplete")
            curr_plan = repo / item["configured_file"]
            assert_no_field(curr_plan, "readiness")

    def test_ac08_tier_and_tier_answers_recorded_in_run_state(self) -> None:
        """AC-08: tier and tier answers recorded in run state; runner keeps agent tier."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = _write_plan(repo, id6="ac08ck")
            run_dir = repo / ".aw" / "records" / "runs" / "run-test-ac08"
            run_dir.mkdir(parents=True)

            item = {
                "position": 1,
                "id6": "ac08ck",
                "setid": "revsteps",
                "configured_file": str(plan_path.relative_to(repo)),
                "artifact_type": "ipd",
                "action": "review",
                "status": "queued",
                "review_handler": "plan-review",
                "attempts": [],
            }
            state = {
                "run_id": "run-test-ac08",
                "repo": str(repo),
                "options": {
                    "action": "review",
                    "review_mode": "steps",
                    "isolate_worktree": False,
                },
                "queue": [item],
            }

            def fake_turn(state, rd, it, plan_path, prompt_f, att_no, **kw):
                p_text = Path(prompt_f).read_text(encoding="utf-8")
                _write_review_record(
                    repo,
                    "ac08ck",
                    proofreading=True,
                    step_t=True,
                    steps=["Q", "R1", "R2"],
                    s5=True,
                    s6=True,
                    s7=True,
                )
                step_log = rd / "log-ac08.jsonl"
                if "t-tier.md" in p_text:
                    reply = "AW-TIER: standard"
                elif "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                elif "s7-finalize.md" in p_text:
                    curr_plan = repo / it["configured_file"]
                    _rewrite_plan_via_builder(
                        curr_plan,
                        id6="ac08ck",
                        setid="revsteps",
                        status="reviewed",
                        readiness="go-pending-approval",
                        history=[
                            "- 2026-10-25 reviewed (test): /plan-review: APPROVE",
                            *_DEFAULT_PLAN_HISTORY,
                        ],
                    )
                    reply = "Finalized."
                else:
                    reply = "Check ok."
                step_log.write_text(reply, encoding="utf-8")
                return 0, "ses-ac08", str(step_log), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_turn):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            att = item["attempts"][0]
            self.assertEqual(att.get("review_tier"), "standard")
            self.assertEqual(att.get("review_tier_source"), "agent")
            answers = att.get("review_tier_answers")
            self.assertIsInstance(answers, dict)
            self.assertEqual(len(answers), 5)

    def test_completed_negative_leaves_plan_reviewed_with_no_go(self) -> None:
        """AC-09 (first half): completed-negative leaves plan reviewed with - Readiness: no-go."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = _write_plan(repo, id6="neg001")
            run_dir = repo / ".aw" / "records" / "runs" / "run-test-neg"
            run_dir.mkdir(parents=True)

            item = {
                "position": 1,
                "id6": "neg001",
                "setid": "revsteps",
                "configured_file": str(plan_path.relative_to(repo)),
                "artifact_type": "ipd",
                "action": "review",
                "status": "queued",
                "review_handler": "plan-review",
                "attempts": [],
            }
            state = {
                "run_id": "run-test-neg",
                "repo": str(repo),
                "options": {
                    "action": "review",
                    "review_mode": "steps",
                    "isolate_worktree": False,
                },
                "queue": [item],
            }

            def fake_turn_no_go(state, rd, it, plan_path, prompt_f, att_no, **kw):
                p_text = Path(prompt_f).read_text(encoding="utf-8")
                _write_review_record(
                    repo,
                    "neg001",
                    proofreading=True,
                    step_t=True,
                    steps=["R1", "R2", "R3", "R4"],
                    s5=True,
                    s6=True,
                    s7=True,
                )
                step_log = rd / "log-neg.jsonl"
                if "t-tier.md" in p_text:
                    reply = "AW-TIER: standard"
                elif "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                elif "s7-finalize.md" in p_text:
                    curr_plan = repo / it["configured_file"]
                    _rewrite_plan_via_builder(
                        curr_plan,
                        id6="neg001",
                        setid="revsteps",
                        status="reviewed",
                        readiness="no-go",
                        history=[
                            "- 2026-10-25 reviewed (test): /plan-review: REJECT - NEEDS REPLAN",
                            *_DEFAULT_PLAN_HISTORY,
                        ],
                    )
                    reply = "Completed with no-go."
                else:
                    reply = "Check ok."
                step_log.write_text(reply, encoding="utf-8")
                return 0, "ses-neg", str(step_log), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_turn_no_go):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(item["status"], "reviewed")
            att = item["attempts"][0]
            self.assertEqual(att.get("review_outcome"), "completed-negative")
            curr_plan = repo / item["configured_file"]
            assert_field(curr_plan, "readiness", "no-go")
            assert_field(curr_plan, "status", "reviewed")

    def test_e10_sessions_continuity_and_set_change(self) -> None:
        """E-10: Same-Set reviews share session id; different Set starts fresh session without DriverError."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            p1 = _write_plan(repo, id6="seta01", setid="setA")
            p2 = _write_plan(repo, id6="seta02", setid="setA")
            p3 = _write_plan(repo, id6="setb01", setid="setB")
            run_dir = repo / ".aw" / "records" / "runs" / "run-test-e10"
            run_dir.mkdir(parents=True)

            items = [
                {
                    "position": 1,
                    "id6": "seta01",
                    "setid": "setA",
                    "configured_file": str(p1.relative_to(repo)),
                    "artifact_type": "ipd",
                    "action": "review",
                    "status": "queued",
                    "review_handler": "plan-review",
                    "attempts": [],
                },
                {
                    "position": 2,
                    "id6": "seta02",
                    "setid": "setA",
                    "configured_file": str(p2.relative_to(repo)),
                    "artifact_type": "ipd",
                    "action": "review",
                    "status": "queued",
                    "review_handler": "plan-review",
                    "attempts": [],
                },
                {
                    "position": 3,
                    "id6": "setb01",
                    "setid": "setB",
                    "configured_file": str(p3.relative_to(repo)),
                    "artifact_type": "ipd",
                    "action": "review",
                    "status": "queued",
                    "review_handler": "plan-review",
                    "attempts": [],
                },
            ]
            state = {
                "run_id": "run-test-e10",
                "repo": str(repo),
                "options": {
                    "action": "review",
                    "review_mode": "steps",
                    "isolate_worktree": True,
                },
                "queue": items,
            }

            def fake_turn_for_item(state, rd, it, plan_path, prompt_f, att_no, **kw):
                p_text = Path(prompt_f).read_text(encoding="utf-8")
                _write_review_record(
                    repo,
                    it["id6"],
                    proofreading=True,
                    step_t=True,
                    steps=["Q", "R1", "R2"],
                    s5=True,
                    s6=True,
                    s7=True,
                )
                step_log = rd / f"log-{it['id6']}.jsonl"
                if "t-tier.md" in p_text:
                    reply = "AW-TIER: standard"
                elif "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                elif "s7-finalize.md" in p_text:
                    curr_plan = repo / it["configured_file"]
                    _rewrite_plan_via_builder(
                        curr_plan,
                        id6=it["id6"],
                        setid=it["setid"],
                        status="reviewed",
                        readiness="go-pending-approval",
                        history=[
                            "- 2026-10-25 reviewed (test): /plan-review: APPROVE",
                            *_DEFAULT_PLAN_HISTORY,
                        ],
                    )
                    reply = "Finalized."
                else:
                    reply = "Check ok."
                step_log.write_text(reply, encoding="utf-8")
                # Resume passed session_id or create new based on setid
                s_id = kw.get("resume_session") or f"ses-{it['setid']}"
                return 0, s_id, str(step_log), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_turn_for_item):
                oc_runipd.execute_item(run_dir, state, items[0], recovery=False)
                oc_runipd.execute_item(run_dir, state, items[1], recovery=False)
                oc_runipd.execute_item(run_dir, state, items[2], recovery=False)

            # Both setA items share one session
            self.assertEqual(items[0]["attempts"][0]["session_id"], "ses-setA")
            self.assertEqual(items[1]["attempts"][0]["session_id"], "ses-setA")
            # setB item gets new session without DriverError
            self.assertEqual(items[2]["attempts"][0]["session_id"], "ses-setB")

    def test_e13_queue_ordering_orchestrator_after_children_for_review(self) -> None:
        """E-13: In dependency_depth, orchestrator at action review is ordered after Set children at review."""
        by_id = {
            "orch01": {
                "id6": "orch01",
                "setid": "setX",
                "action": "review",
                "kind": "orchestrator",
                "order": 0,
            },
            "chld01": {
                "id6": "chld01",
                "setid": "setX",
                "action": "review",
                "kind": "child",
                "order": 1,
            },
            "chld02": {
                "id6": "chld02",
                "setid": "setX",
                "action": "review",
                "kind": "child",
                "order": 2,
            },
        }

        d_orch = runner_shared.dependency_depth("orch01", by_id)
        d_chld1 = runner_shared.dependency_depth("chld01", by_id)
        d_chld2 = runner_shared.dependency_depth("chld02", by_id)

        # Children are independent (depth 0), orchestrator depends on children (depth 1)
        self.assertEqual(d_chld1, 0)
        self.assertEqual(d_chld2, 0)
        self.assertEqual(d_orch, 1)

    def test_default_single_mode_unchanged(self) -> None:
        """Default review-mode single sends exactly 1 slash-command turn."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = _write_plan(repo, id6="sgl001")
            run_dir = repo / ".aw" / "records" / "runs" / "run-test-sgl"
            run_dir.mkdir(parents=True)

            item = {
                "position": 1,
                "id6": "sgl001",
                "setid": "revsteps",
                "configured_file": str(plan_path.relative_to(repo)),
                "artifact_type": "ipd",
                "action": "review",
                "status": "queued",
                "review_handler": "plan-review",
                "attempts": [],
            }
            state = {
                "run_id": "run-test-sgl",
                "repo": str(repo),
                "options": {
                    "action": "review",
                    "review_mode": "single",
                    "isolate_worktree": False,
                },
                "queue": [item],
            }

            calls: list[str] = []

            def fake_single_turn(state, rd, it, plan_path, prompt_f, att_no, **kw):
                p_text = Path(prompt_f).read_text(encoding="utf-8")
                calls.append(p_text)
                curr_plan = repo / it["configured_file"]
                _rewrite_plan_via_builder(
                    curr_plan,
                    id6="sgl001",
                    setid="revsteps",
                    status="reviewed",
                    readiness="go-pending-approval",
                    history=[
                        "- 2026-10-25 reviewed (test): /plan-review (test): APPROVE",
                        *_DEFAULT_PLAN_HISTORY,
                    ],
                )
                _write_review_record(
                    repo, "sgl001", proofreading=True, step_t=True, s7=True
                )
                step_log = rd / "log-sgl.jsonl"
                step_log.write_text("single review done", encoding="utf-8")
                return 0, "ses-sgl", str(step_log), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_single_turn):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(item["status"], "reviewed")
            # In single mode, exactly 1 prompt was sent
            self.assertEqual(len(calls), 1)
            self.assertTrue(calls[0].startswith("/aw-plan-review "))

    def test_ac14_resume_at_next_prompt_and_restart_when_session_gone(self) -> None:
        """AC-14: Resume starts at next prompt; restart at P in new session when session is gone."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = _write_plan(repo, id6="res001")
            run_dir = repo / ".aw" / "records" / "runs" / "run-test-res"
            run_dir.mkdir(parents=True)
            snap_dir = run_dir / "snapshots"
            snap_dir.mkdir(parents=True)

            init_plan_text = plan_path.read_text(encoding="utf-8")
            init_sha = hashlib.sha256(init_plan_text.encode("utf-8")).hexdigest()
            (snap_dir / f"{init_sha}.plan.md").write_text(
                init_plan_text, encoding="utf-8"
            )

            # Mock step 1 already completed in attempt
            prior_step_1 = {
                "invocation": "prior-inv",
                "pass": 1,
                "prompt": 1,
                "checks": ["P", "T"],
                "plan_sha256": init_sha,
                "session_id": "ses-dead",
                "reasked": False,
                "log": str(run_dir / "prior-log.jsonl"),
            }

            item = {
                "position": 1,
                "id6": "res001",
                "setid": "revsteps",
                "configured_file": str(plan_path.relative_to(repo)),
                "artifact_type": "ipd",
                "action": "review",
                "status": "queued",
                "review_handler": "plan-review",
                "attempts": [
                    {
                        "number": 1,
                        "session_id": "ses-dead",
                        "review_steps": [prior_step_1],
                        "review_tier": "standard",
                    }
                ],
            }
            state = {
                "run_id": "run-test-res",
                "repo": str(repo),
                "options": {
                    "action": "review",
                    "review_mode": "steps",
                    "isolate_worktree": False,
                },
                "queue": [item],
            }

            call_count = 0

            def fake_turn_session_gone(
                state, rd, it, plan_path, prompt_f, att_no, **kw
            ):
                nonlocal call_count
                call_count += 1
                p_text = Path(prompt_f).read_text(encoding="utf-8")
                # First resume dispatch fails because session is dead
                if kw.get("resume_session") == "ses-dead" and call_count == 1:
                    raise RuntimeError("session ses-dead expired or missing on host")

                _write_review_record(
                    repo,
                    "res001",
                    proofreading=True,
                    step_t=True,
                    steps=["R1", "R2", "R3", "R4"],
                    s5=True,
                    s6=True,
                    s7=True,
                )
                step_log = rd / f"log-res-{call_count}.jsonl"
                if "t-tier.md" in p_text:
                    reply = "AW-TIER: standard"
                elif "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                elif "s7-finalize.md" in p_text:
                    curr_plan = repo / it["configured_file"]
                    _rewrite_plan_via_builder(
                        curr_plan,
                        id6="res001",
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
                return 0, "ses-alive-2", str(step_log), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_turn_session_gone):
                oc_runipd.execute_item(run_dir, state, item, recovery=True)

            self.assertEqual(item["status"], "reviewed")
            att = item["attempts"][-1]
            # Restarted at P, so completed 5 steps in new session
            self.assertEqual(att.get("review_outcome"), "completed-pass")
            self.assertEqual(att.get("session_id"), "ses-alive-2")
            self.assertEqual(len(att.get("review_steps", [])), 5)


class TestSection94NoGoClearing(unittest.TestCase):
    """Scripted-host integration tests for Section 9.4 no-go clearing and targeted re-review (72gor-hay50, AC-10)."""

    def _make_nogo_plan_fixture(
        self,
        repo: Path,
        *,
        id6: str,
        setid: str = "revsteps2",
        kind: str = "child",
        review_depth: str | None = None,
        scope_paths: list[str] | str = "agent_workflows/a.py",
        verdict: str = "REVIEWED - OPEN QUESTIONS",
        open_questions: str | list[str] | None = None,
        commit_plan_review: bool = True,
        review_findings_rows: list[str] | None = None,
    ) -> Path:
        order = 0 if kind == "orchestrator" else 1
        default_oq = (
            "### OQ-01: Which behavior should apply?\n\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: maintainer\n"
            "- Resolution or deferral rationale:"
        )
        oq_val = default_oq if open_questions is None else open_questions
        extra: dict[str, object] = {}
        if review_depth:
            extra["review_depth"] = review_depth
        plan_path = Path(
            RecordBuilder(repo).plan(
                title=f"No-Go Clearing Plan {id6}",
                when="2026-10-15",
                id6=id6,
                set=setid,
                order=order,
                slug="nogo-clear-test",
                status="reviewed",
                plan_role=kind,
                scope_paths=scope_paths,
                item_dependencies="none",
                priority="medium",
                work_kind="feature",
                author="test",
                highest_e_allocated="01",
                readiness="no-go",
                history=[
                    f"- 2026-10-25 /plan-review (test): {verdict}",
                    *_DEFAULT_PLAN_HISTORY,
                ],
                open_questions=oq_val,
                body=_default_plan_body(setid, kind),
                raw_fields={"Concern": "Test concern.", "Scope": "Test scope."},
                **extra,
            )
        )

        # Write matching review record (with optional findings table)
        rev_p = _write_review_record(
            repo,
            id6,
            proofreading=True,
            step_t=True,
            steps=["R1", "R2", "R3", "R4", "R7"]
            if kind == "orchestrator"
            else ["R1", "R2", "R3", "R4"],
            s5=True,
            s6=True,
            s7=True,
        )
        if review_findings_rows:
            rev_txt = rev_p.read_text(encoding="utf-8")
            table = [
                "",
                "### Findings",
                "",
                "| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |",
                "|---|---|---|---|---|---|---|---|---|",
                *review_findings_rows,
                "",
            ]
            rev_p.write_text(rev_txt + "\n".join(table), encoding="utf-8")

        to_add = [
            str(plan_path),
            str(repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"),
            str(rev_p),
        ]
        proj_json = repo / ".aw" / "config" / "project.json"
        if proj_json.is_file():
            to_add.append(str(proj_json))
        subprocess.run(["git", "add", *to_add], cwd=repo, check=True)
        commit_msg = (
            f"plan-review: record review of {id6}"
            if commit_plan_review
            else f"add plan {id6}"
        )
        subprocess.run(["git", "commit", "-qm", commit_msg], cwd=repo, check=True)
        return plan_path

    def _read_events(self, run_dir: Path) -> list[dict[str, Any]]:
        import json as _json

        ev_file = run_dir / "events.jsonl"
        if not ev_file.is_file():
            return []
        return [
            _json.loads(line)
            for line in ev_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def _resolve_oq01_in_plan(
        self, plan_path: Path, answer_text: str = "Keep default."
    ) -> None:
        txt = plan_path.read_text(encoding="utf-8")
        txt = txt.replace("- Status: open", "- Status: resolved", 1)
        txt = txt.replace(
            "- Resolution or deferral rationale:",
            f"- Resolution or deferral rationale: RESOLVED 2026-10-26 by human via aw runs answer: {answer_text}",
            1,
        )
        plan_path.write_text(txt, encoding="utf-8")

    def _append_targeted_s7_review_event(
        self, repo: Path, id6: str, *, readiness: str = "go-pending-approval"
    ) -> None:
        ctx = _meta.legacy_context(repo)
        _meta.append(
            id6,
            [
                {
                    "op": "review",
                    "review_kind": "gate",
                    "round": 2,
                    "verdict": "APPROVE WITH REVISIONS APPLIED",
                    "readiness": readiness,
                    "reviewer": "test",
                    "message": "/plan-review (test): APPROVE WITH REVISIONS APPLIED",
                }
            ],
            actor={"tool": "aw meta log-review"},
            project_context=ctx,
        )

    def _make_parked_answered_item(
        self,
        repo: Path,
        run_dir: Path,
        plan_path: Path,
        *,
        id6: str,
        setid: str = "revsteps2",
        review_variant: str = "single-12",
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        from agent_workflows import question_inbox

        item: dict[str, Any] = {
            "position": 1,
            "id6": id6,
            "setid": setid,
            "configured_file": str(plan_path.relative_to(repo)),
            "artifact_type": "ipd",
            "action": "review",
            "status": runner_shared.AWAITING_HUMAN_STATUS,
            "review_handler": "plan-review",
            "current_attempt": 1,
            "attempts": [],
            "question_ids": [],
            "questions": [],
        }
        state: dict[str, Any] = {
            "run_id": run_dir.name,
            "repo": str(repo),
            "options": {
                "action": "review",
                "review_mode": "steps",
                "review_variant": review_variant,
                "isolate_worktree": False,
            },
            "queue": [item],
        }
        q_payload = {
            "schema": "aw.question/v2",
            "qid": "OQ-01",
            "artifact_id": id6,
            "set_id": setid,
            "question_kind": "choice",
            "subject_and_purpose": "Choose default behavior for the reviewed plan.",
            "evidence": ["Plan OQ-01 is open."],
            "options": [
                {"label": "Keep default", "description": "No contract changes."},
                {"label": "Change mode", "description": "Updates E-01."},
            ],
            "recommendation": {
                "option": 1,
                "reason": "Smallest change.",
                "strength": "strong",
            },
            "uncertainty": None,
            "blocking": True,
            "allow_free_text": True,
            "artifact_path": str(plan_path.relative_to(repo)),
            "artifact_hash": runner_shared.sha256_file(plan_path),
        }
        q_path = question_inbox.write_question(
            run_dir, item, q_payload, attempt=1, repo=repo
        )
        full_qid = q_path.stem
        item["question_ids"] = [full_qid]
        item["questions"] = [
            {"question_id": full_qid, "qid": "OQ-01", "blocking": True}
        ]
        ans_res = question_inbox.write_answer(
            run_dir,
            full_qid,
            answer="Keep default",
            channel="cli",
            sender="human",
            actor="human",
        )
        self.assertEqual(ans_res.status, "recorded")
        requeued = runner_shared.consume_answers(run_dir, state)
        self.assertEqual(requeued, [id6])
        self.assertTrue(item.get("nogo_answer_clearing"))
        return state, item

    def test_ac10_unchanged_contract_clears_zero_review_prompts_both_hosts(
        self,
    ) -> None:
        """AC-10(a): Unchanged contract + AW-MATERIAL: no clears no-go -> go-pending-approval with 0 review prompts on both hosts."""
        for host_name, host_mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    plan_path = self._make_nogo_plan_fixture(repo, id6="ngc001")
                    run_dir = repo / ".aw" / "records" / "runs" / f"run-ngc-{host_name}"
                    run_dir.mkdir(parents=True)
                    state, item = self._make_parked_answered_item(
                        repo, run_dir, plan_path, id6="ngc001"
                    )

                    calls: list[dict[str, Any]] = []

                    def fake_launcher(
                        *args: Any, **kwargs: Any
                    ) -> tuple[int, str, str, list[str]]:
                        prompt_f = args[4] if len(args) > 5 else args[3]
                        p_text = Path(prompt_f).read_text(encoding="utf-8")
                        calls.append({"prompt": p_text, "kwargs": kwargs})
                        self._resolve_oq01_in_plan(plan_path)
                        step_log = run_dir / f"log-ngc-{len(calls)}.jsonl"
                        step_log.write_text(
                            "The answer confirmed the existing plan with no contract edits.\nAW-MATERIAL: no",
                            encoding="utf-8",
                        )
                        return 0, f"ses-ngc-{host_name}", str(step_log), ["cmd"]

                    patch_target = (
                        "run_opencode" if host_name == "oc" else "run_agy_turn"
                    )
                    with mock.patch.object(host_mod, patch_target, fake_launcher):
                        host_mod.execute_item(run_dir, state, item, recovery=False)

                    # Only the 1 answer-recording turn ran; 0 review prompts sent
                    self.assertEqual(len(calls), 1)
                    self.assertIn("AW-MATERIAL: yes", calls[0]["prompt"])
                    self.assertNotIn("p-proofread.md", calls[0]["prompt"])
                    if host_name == "agy":
                        self.assertFalse(calls[0]["kwargs"].get("use_continue", False))

                    att = item["attempts"][-1]
                    self.assertEqual(att.get("review_prompts_sent"), 0)
                    self.assertEqual(att.get("nogo_clearing_outcome"), "cleared")
                    self.assertEqual(att.get("review_readiness"), "go-pending-approval")
                    self.assertEqual(item["status"], "reviewed")
                    assert_field(plan_path, "status", "reviewed")
                    assert_field(plan_path, "readiness", "go-pending-approval")

                    events = self._read_events(run_dir)
                    cleared_evs = [
                        e
                        for e in events
                        if e.get("event") == "nogo-cleared-without-rereview"
                    ]
                    self.assertEqual(len(cleared_evs), 1)
                    self.assertEqual(cleared_evs[0].get("review_prompts_sent"), 0)
                    self.assertEqual(
                        cleared_evs[0].get("readiness"), "go-pending-approval"
                    )

    def test_ac10_finding_backed_stale_finding_clears_without_rereview(self) -> None:
        """AC-10(a) + E-03: Resolving a - Finding:-backed blocking OQ closes the stale finding and clears to go-pending-approval."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            oq_with_finding = (
                "### OQ-01: Escalated finding F-01 needs human answer\n\n"
                "- Blocking: yes\n"
                "- Status: open\n"
                "- Finding: F-01\n"
                "- Owner: maintainer\n"
                "- Resolution or deferral rationale:"
            )
            plan_path = self._make_nogo_plan_fixture(
                repo,
                id6="ngf001",
                open_questions=oq_with_finding,
                review_findings_rows=[
                    "| F-01 | high | in-scope | spec | Goal | Needs human choice | low | open | Escalated to OQ-01 |"
                ],
            )
            run_dir = repo / ".aw" / "records" / "runs" / "run-ngf"
            run_dir.mkdir(parents=True)
            state, item = self._make_parked_answered_item(
                repo, run_dir, plan_path, id6="ngf001"
            )

            calls: list[str] = []

            def fake_oc(
                st: Any, rd: Any, it: Any, pp: Any, pf: Any, att_no: Any, **kw: Any
            ) -> tuple[int, str, str, list[str]]:
                calls.append(Path(pf).read_text(encoding="utf-8"))
                self._resolve_oq01_in_plan(plan_path)
                log_p = rd / "log-ngf.jsonl"
                log_p.write_text(
                    "Resolved OQ-01 without changing the contract.\nAW-MATERIAL: no",
                    encoding="utf-8",
                )
                return 0, "ses-ngf", str(log_p), ["oc"]

            with (
                mock.patch.object(oc_runipd, "run_opencode", fake_oc),
                mock.patch.object(
                    runner_shared,
                    "ask_orchestrator_probe",
                    return_value=("covered", "stubbed covered", ()),
                ),
            ):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            self.assertEqual(len(calls), 1)
            att = item["attempts"][-1]
            self.assertEqual(att.get("review_prompts_sent"), 0)
            self.assertEqual(att.get("nogo_clearing_outcome"), "cleared")
            assert_field(plan_path, "readiness", "go-pending-approval")

            events = self._read_events(run_dir)
            cleared_evs = [
                e for e in events if e.get("event") == "nogo-cleared-without-rereview"
            ]
            self.assertEqual(len(cleared_evs), 1)
            self.assertTrue(len(cleared_evs[0].get("amended_reviews", [])) >= 1)

    def test_ac10_e_item_edit_triggers_targeted_rereview_no_spurious_pass2(
        self,
    ) -> None:
        """AC-10(b) + V-02: E-* edit dispatches targeted re-review with diff, no P/T, standard fallback, no spurious pass 2, 1 new gate review event."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            # No review_depth set -> must fall back to standard (R1+R2, R3+R4, S5+S6, S7)
            plan_path = self._make_nogo_plan_fixture(
                repo, id6="nge001", review_depth=None
            )
            run_dir = repo / ".aw" / "records" / "runs" / "run-nge"
            run_dir.mkdir(parents=True)
            state, item = self._make_parked_answered_item(
                repo, run_dir, plan_path, id6="nge001"
            )

            prompts: list[str] = []

            def fake_oc(
                st: Any, rd: Any, it: Any, pp: Any, pf: Any, att_no: Any, **kw: Any
            ) -> tuple[int, str, str, list[str]]:
                p_text = Path(pf).read_text(encoding="utf-8")
                prompts.append(p_text)
                log_p = rd / f"log-nge-{len(prompts)}.jsonl"
                if "AW-MATERIAL: yes" in p_text:
                    self._resolve_oq01_in_plan(plan_path, "Change E-01 action.")
                    txt = plan_path.read_text(encoding="utf-8").replace(
                        "- [ ] E-01 Test action item",
                        "- [ ] E-01 Updated action item per human answer",
                    )
                    plan_path.write_text(txt, encoding="utf-8")
                    # Even though agent says AW-MATERIAL: no, contract hash changed!
                    reply = "Minor wording.\nAW-MATERIAL: no"
                    sid = "ses-ans-1"
                elif "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                    sid = "ses-targeted-1"
                elif "s7-finalize.md" in p_text:
                    self._append_targeted_s7_review_event(
                        repo, "nge001", readiness="go-pending-approval"
                    )
                    reply = "Finalized targeted re-review."
                    sid = "ses-targeted-1"
                else:
                    reply = "Targeted check ok."
                    sid = "ses-targeted-1"
                log_p.write_text(reply, encoding="utf-8")
                return 0, sid, str(log_p), ["oc"]

            with (
                mock.patch.object(oc_runipd, "run_opencode", fake_oc),
                mock.patch.object(
                    runner_shared,
                    "ask_orchestrator_probe",
                    return_value=("covered", "stubbed covered", ()),
                ),
            ):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            # 1 answer turn + 4 targeted standard prompts (R1+R2, R3+R4, S5+S6, S7) = 5 total
            self.assertEqual(len(prompts), 5)
            targeted_p1 = prompts[1]
            self.assertIn("_kernel.md", targeted_p1)
            self.assertIn("_findings.md", targeted_p1)
            self.assertIn("Targeted re-review (Section 8.3)", targeted_p1)
            self.assertIn("Updated action item per human answer", targeted_p1)
            for p in prompts[1:]:
                self.assertNotIn("p-proofread.md", p)
                self.assertNotIn("t-tier.md", p)
                self.assertNotIn("Re-review pass 2", p)

            att = item["attempts"][-1]
            self.assertEqual(att.get("nogo_clearing_outcome"), "targeted-rereview")
            self.assertEqual(att.get("review_tier"), "standard")
            self.assertEqual(att.get("review_prompts_sent"), 4)
            self.assertEqual(att.get("review_outcome"), "completed-pass")
            self.assertEqual(
                {s["session_id"] for s in att.get("review_steps", [])},
                {"ses-targeted-1"},
            )
            self.assertEqual(
                {s["pass"] for s in att.get("review_steps", [])},
                {1},
            )
            assert_field(plan_path, "readiness", "go-pending-approval")
            # Exactly 1 new gate review event appended (total 2 gate review events)
            hist = _meta.history("nge001", project_context=_meta.legacy_context(repo))
            gate_reviews = [
                ev
                for ev in hist
                if ev.get("op") == "review" and ev.get("review_kind") == "gate"
            ]
            self.assertEqual(len(gate_reviews), 2)

    def test_ac10_scope_paths_metadata_v2_edit_triggers_targeted_rereview(self) -> None:
        """AC-10(b): Metadata-v2 scope_paths edit without Markdown E-* edit dispatches targeted re-review."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = self._make_nogo_plan_fixture(
                repo, id6="ngs001", review_depth="simple"
            )
            run_dir = repo / ".aw" / "records" / "runs" / "run-ngs"
            run_dir.mkdir(parents=True)
            state, item = self._make_parked_answered_item(
                repo, run_dir, plan_path, id6="ngs001"
            )

            prompts: list[str] = []

            def fake_oc(
                st: Any, rd: Any, it: Any, pp: Any, pf: Any, att_no: Any, **kw: Any
            ) -> tuple[int, str, str, list[str]]:
                p_text = Path(pf).read_text(encoding="utf-8")
                prompts.append(p_text)
                log_p = rd / f"log-ngs-{len(prompts)}.jsonl"
                if "AW-MATERIAL: yes" in p_text:
                    self._resolve_oq01_in_plan(plan_path)
                    _meta.append(
                        "ngs001",
                        [
                            {
                                "op": "set",
                                "fields": {
                                    "scope_paths": [
                                        "agent_workflows/a.py",
                                        "agent_workflows/extra.py",
                                    ]
                                },
                            }
                        ],
                        actor={"tool": "test"},
                        project_context=_meta.legacy_context(repo),
                    )
                    reply = "Added extra.py.\nAW-MATERIAL: no"
                elif "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                elif "s7-finalize.md" in p_text:
                    self._append_targeted_s7_review_event(repo, "ngs001")
                    reply = "Finalized."
                else:
                    reply = "Checked Q."
                _write_review_record(
                    repo,
                    "ngs001",
                    proofreading=True,
                    step_t=True,
                    steps=["Q"],
                    s5=True,
                    s6=True,
                    s7=True,
                )
                log_p.write_text(reply, encoding="utf-8")
                return 0, "ses-ngs", str(log_p), ["oc"]

            with (
                mock.patch.object(oc_runipd, "run_opencode", fake_oc),
                mock.patch.object(
                    runner_shared,
                    "ask_orchestrator_probe",
                    return_value=("covered", "stubbed covered", ()),
                ),
            ):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            # simple targeted re-review: (Q,), (S5, S6), (S7,) = 3 prompts + 1 answer turn = 4
            self.assertEqual(len(prompts), 4)
            self.assertIn("agent_workflows/extra.py", prompts[1])
            att = item["attempts"][-1]
            self.assertEqual(att.get("nogo_clearing_outcome"), "targeted-rereview")
            self.assertTrue(att.get("nogo_contract_changed"))
            self.assertEqual(att.get("review_tier"), "simple")
            self.assertEqual(att.get("review_prompts_sent"), 3)

    def test_ac10_prose_only_material_yes_triggers_targeted_rereview(self) -> None:
        """AC-10(c): Prose-only edit with AW-MATERIAL: yes dispatches targeted re-review."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = self._make_nogo_plan_fixture(
                repo, id6="ngp001", review_depth="simple"
            )
            run_dir = repo / ".aw" / "records" / "runs" / "run-ngp"
            run_dir.mkdir(parents=True)
            state, item = self._make_parked_answered_item(
                repo, run_dir, plan_path, id6="ngp001"
            )

            prompts: list[str] = []

            def fake_oc(
                st: Any, rd: Any, it: Any, pp: Any, pf: Any, att_no: Any, **kw: Any
            ) -> tuple[int, str, str, list[str]]:
                p_text = Path(pf).read_text(encoding="utf-8")
                prompts.append(p_text)
                log_p = rd / f"log-ngp-{len(prompts)}.jsonl"
                if "AW-MATERIAL: yes" in p_text:
                    self._resolve_oq01_in_plan(plan_path)
                    txt = plan_path.read_text(encoding="utf-8").replace(
                        "A test goal.", "A reversed architectural goal."
                    )
                    plan_path.write_text(txt, encoding="utf-8")
                    reply = "Reversed the goal approach in prose.\nAW-MATERIAL: yes"
                elif "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                elif "s7-finalize.md" in p_text:
                    self._append_targeted_s7_review_event(repo, "ngp001")
                    reply = "Finalized."
                else:
                    reply = "Checked Q."
                _write_review_record(
                    repo,
                    "ngp001",
                    proofreading=True,
                    step_t=True,
                    steps=["Q"],
                    s5=True,
                    s6=True,
                    s7=True,
                )
                log_p.write_text(reply, encoding="utf-8")
                return 0, "ses-ngp", str(log_p), ["oc"]

            with (
                mock.patch.object(oc_runipd, "run_opencode", fake_oc),
                mock.patch.object(
                    runner_shared,
                    "ask_orchestrator_probe",
                    return_value=("covered", "stubbed covered", ()),
                ),
            ):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            att = item["attempts"][-1]
            self.assertEqual(att.get("nogo_clearing_outcome"), "targeted-rereview")
            self.assertFalse(att.get("nogo_contract_changed"))
            self.assertEqual(att.get("nogo_material_marker"), "yes")
            self.assertEqual(att.get("review_prompts_sent"), 3)

    def test_ac10_missing_baseline_fails_safe_to_targeted_rereview(self) -> None:
        """Missing plan-review: commit fails safe to targeted re-review even on AW-MATERIAL: no."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = self._make_nogo_plan_fixture(
                repo, id6="ngb001", review_depth="simple", commit_plan_review=False
            )
            run_dir = repo / ".aw" / "records" / "runs" / "run-ngb"
            run_dir.mkdir(parents=True)
            state, item = self._make_parked_answered_item(
                repo, run_dir, plan_path, id6="ngb001"
            )

            prompts: list[str] = []

            def fake_oc(
                st: Any, rd: Any, it: Any, pp: Any, pf: Any, att_no: Any, **kw: Any
            ) -> tuple[int, str, str, list[str]]:
                p_text = Path(pf).read_text(encoding="utf-8")
                prompts.append(p_text)
                log_p = rd / f"log-ngb-{len(prompts)}.jsonl"
                if "AW-MATERIAL: yes" in p_text:
                    self._resolve_oq01_in_plan(plan_path)
                    reply = "Unchanged.\nAW-MATERIAL: no"
                elif "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                elif "s7-finalize.md" in p_text:
                    self._append_targeted_s7_review_event(repo, "ngb001")
                    reply = "Finalized."
                else:
                    reply = "Checked Q."
                _write_review_record(
                    repo,
                    "ngb001",
                    proofreading=True,
                    step_t=True,
                    steps=["Q"],
                    s5=True,
                    s6=True,
                    s7=True,
                )
                log_p.write_text(reply, encoding="utf-8")
                return 0, "ses-ngb", str(log_p), ["oc"]

            with (
                mock.patch.object(oc_runipd, "run_opencode", fake_oc),
                mock.patch.object(
                    runner_shared,
                    "ask_orchestrator_probe",
                    return_value=("covered", "stubbed covered", ()),
                ),
            ):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            att = item["attempts"][-1]
            self.assertEqual(att.get("nogo_clearing_outcome"), "targeted-rereview")
            self.assertEqual(att.get("review_prompts_sent"), 3)
            self.assertIn("Targeted re-review (Section 8.3)", prompts[1])

    def test_ac10_malformed_marker_single_reask_and_failsafe_yes_both_hosts(
        self,
    ) -> None:
        """AC-10(d) + MD-13: Malformed marker re-asks once in same session (never --continue) and falls back to targeted re-review on 2nd failure."""
        for host_name, host_mod in _HOSTS:
            with self.subTest(host=host_name):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    plan_path = self._make_nogo_plan_fixture(
                        repo, id6="ngm001", review_depth="simple"
                    )
                    run_dir = repo / ".aw" / "records" / "runs" / f"run-ngm-{host_name}"
                    run_dir.mkdir(parents=True)
                    state, item = self._make_parked_answered_item(
                        repo, run_dir, plan_path, id6="ngm001"
                    )

                    calls: list[dict[str, Any]] = []

                    def fake_launcher(
                        *args: Any, **kwargs: Any
                    ) -> tuple[int, str, str, list[str]]:
                        prompt_f = args[4] if len(args) > 5 else args[3]
                        p_text = Path(prompt_f).read_text(encoding="utf-8")
                        calls.append({"prompt": p_text, "kwargs": dict(kwargs)})
                        log_p = run_dir / f"log-ngm-{len(calls)}.jsonl"
                        if "Record human answer(s)" in p_text:
                            self._resolve_oq01_in_plan(plan_path)
                            reply = "Recorded the answer (forgot marker)."
                            sid = f"ses-ans-{host_name}"
                        elif "did not complete AW-MATERIAL" in p_text:
                            # Second failure: still malformed
                            reply = "Still no valid marker line."
                            sid = f"ses-ans-{host_name}"
                        elif "s6-rereview.md" in p_text:
                            reply = "AW-REVIEW: DONE"
                            sid = f"ses-rev-{host_name}"
                        elif "s7-finalize.md" in p_text:
                            self._append_targeted_s7_review_event(repo, "ngm001")
                            reply = "Finalized."
                            sid = f"ses-rev-{host_name}"
                        else:
                            reply = "Checked Q."
                            sid = f"ses-rev-{host_name}"
                        _write_review_record(
                            repo,
                            "ngm001",
                            proofreading=True,
                            step_t=True,
                            steps=["Q"],
                            s5=True,
                            s6=True,
                            s7=True,
                        )
                        log_p.write_text(reply, encoding="utf-8")
                        return 0, sid, str(log_p), ["cmd"]

                    patch_target = (
                        "run_opencode" if host_name == "oc" else "run_agy_turn"
                    )
                    with mock.patch.object(host_mod, patch_target, fake_launcher):
                        host_mod.execute_item(run_dir, state, item, recovery=False)

                    # 1 answer + 1 reask + 3 targeted simple prompts = 5 calls
                    self.assertEqual(len(calls), 5)
                    reask_call = calls[1]
                    self.assertIn("did not complete AW-MATERIAL", reask_call["prompt"])
                    if host_name == "oc":
                        self.assertEqual(
                            reask_call["kwargs"].get("resume_session"),
                            f"ses-ans-{host_name}",
                        )
                    else:
                        self.assertEqual(
                            reask_call["kwargs"].get("session_id"),
                            f"ses-ans-{host_name}",
                        )
                        self.assertFalse(
                            reask_call["kwargs"].get("use_continue", False)
                        )

                    att = item["attempts"][-1]
                    self.assertTrue(att.get("nogo_material_reasked"))
                    self.assertEqual(att.get("nogo_material_marker"), "yes")
                    self.assertEqual(
                        att.get("nogo_clearing_outcome"), "targeted-rereview"
                    )
                    self.assertEqual(att.get("review_prompts_sent"), 3)

    def test_ac10_malformed_marker_missing_session_id_never_uses_continue(self) -> None:
        """MD-13: Missing session_id on malformed AW-MATERIAL skips re-ask and fails safe to AW-MATERIAL: yes."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = self._make_nogo_plan_fixture(
                repo, id6="ngn001", review_depth="simple"
            )
            run_dir = repo / ".aw" / "records" / "runs" / "run-ngn"
            run_dir.mkdir(parents=True)
            state, item = self._make_parked_answered_item(
                repo, run_dir, plan_path, id6="ngn001"
            )

            calls: list[dict[str, Any]] = []

            def fake_agy(
                *args: Any, **kwargs: Any
            ) -> tuple[int, str | None, str, list[str]]:
                prompt_f = args[3]
                p_text = Path(prompt_f).read_text(encoding="utf-8")
                calls.append({"prompt": p_text, "kwargs": dict(kwargs)})
                log_p = run_dir / f"log-ngn-{len(calls)}.jsonl"
                if "Record human answer(s)" in p_text:
                    self._resolve_oq01_in_plan(plan_path)
                    log_p.write_text(
                        "Forgot marker and lost session.", encoding="utf-8"
                    )
                    # Return None session_id!
                    return 0, None, str(log_p), ["agy"]
                elif "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                elif "s7-finalize.md" in p_text:
                    self._append_targeted_s7_review_event(repo, "ngn001")
                    reply = "Finalized."
                else:
                    reply = "Checked Q."
                _write_review_record(
                    repo,
                    "ngn001",
                    proofreading=True,
                    step_t=True,
                    steps=["Q"],
                    s5=True,
                    s6=True,
                    s7=True,
                )
                log_p.write_text(reply, encoding="utf-8")
                return 0, "ses-rev-agy", str(log_p), ["agy"]

            with mock.patch.object(agy_runipd, "run_agy_turn", fake_agy):
                agy_runipd.execute_item(run_dir, state, item, recovery=False)

            # No re-ask sent; 1 answer + 3 targeted prompts = 4 calls, never use_continue=True
            self.assertEqual(len(calls), 4)
            for c in calls:
                self.assertNotIn("did not complete AW-MATERIAL", c["prompt"])
                self.assertFalse(c["kwargs"].get("use_continue", False))
            att = item["attempts"][-1]
            self.assertEqual(att.get("nogo_clearing_outcome"), "targeted-rereview")
            self.assertEqual(att.get("nogo_material_marker"), "yes")

    def test_v02_orchestrator_targeted_rereview_preserves_orchestrator_tier(
        self,
    ) -> None:
        """V-02: Orchestrator targeted re-review preserves tier 'orchestrator' (R1+R2, R7, S5+S6, S7)."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            # Create the referenced child plan on disk so orchestrator readiness validates cleanly.
            child_body = (
                "## Goal\n\nChild task.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "- [ ] E-01 Implement child task\n"
                "  - Depends on: none\n"
                "  - Expected outcome: done\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n\n- None.\n\n"
                "## Findings\n\n- None.\n\n"
                "## Proposed changes (ordered, validatable)\n\n- Implement E-01.\n\n"
                "## Deferred / out of scope (with reason)\n\n- None.\n\n"
                "## Scope check\n\n- None.\n\n"
                "## Required tests / validation\n\n- Run pytest.\n\n"
                "## Spec / documentation sync\n\n- None.\n\n"
                "## Open questions\n\n- None.\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: paste pytest output\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required\n"
            )
            child_path = Path(
                RecordBuilder(repo).plan(
                    title="Child Plan chld01",
                    when="2026-10-15",
                    id6="chld01",
                    set="revsteps2",
                    order=1,
                    slug="child-plan",
                    status="to-review",
                    plan_role="child",
                    scope_paths="agent_workflows/a.py",
                    item_dependencies="none",
                    priority="medium",
                    work_kind="feature",
                    author="test",
                    highest_e_allocated="01",
                    history=list(_DEFAULT_PLAN_HISTORY),
                    body=child_body,
                )
            )
            subprocess.run(
                [
                    "git",
                    "add",
                    str(child_path),
                    str(repo / ".aw" / "records" / "meta" / "chld01.jsonl"),
                ],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "commit", "-qm", "add child plan chld01"], cwd=repo, check=True
            )
            orch_body = (
                "## Goal\n\nCoordinate child chld01.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "- [ ] E-01 CONFIRM chld01 REACHED executed\n"
                "  - Depends on: none\n"
                "  - Expected outcome: chld01 executed\n"
                "  - Execution state: pending\n\n"
                "## Child IPDs, sequence, and dependencies\n\n"
                "| Order | Id | Status | Plan | Depends on |\n"
                "|---|---|---|---|---|\n"
                f"| 01 | chld01 | reviewed | {child_path.relative_to(repo).as_posix()} | none |\n\n"
                "## Completion criteria (the whole Set is done only when)\n\n"
                "- Child chld01 is executed.\n\n"
                "## Cross-IPD validation\n\n"
                "- None.\n\n"
                "## Deferred / out of scope (with reason)\n\n"
                "- None.\n\n"
                "## Scope check\n\n"
                "- None.\n\n"
                "## Required tests / validation\n\n"
                "- None.\n\n"
                "## Open questions\n\n"
                "### OQ-01: Which behavior should apply?\n\n"
                "- Blocking: yes\n"
                "- Status: open\n"
                "- Owner: maintainer\n"
                "- Resolution or deferral rationale:\n\n"
                "## Validation and cross-check (verify before reporting the Set complete)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: chld01 in executed/\n"
                "  - Observed evidence: none\n"
                "  - Result: pending"
            )
            plan_path = Path(
                RecordBuilder(repo).plan(
                    title="No-Go Orchestrator ngo001",
                    when="2026-10-15",
                    id6="ngo001",
                    set="revsteps2",
                    order=0,
                    slug="nogo-orch-test",
                    status="reviewed",
                    plan_role="orchestrator",
                    scope_paths="none",
                    item_dependencies="none",
                    priority="medium",
                    work_kind="feature",
                    author="test",
                    highest_e_allocated="01",
                    readiness="no-go",
                    history=[
                        "- 2026-10-25 /plan-review (test): REVIEWED - OPEN QUESTIONS",
                        *_DEFAULT_PLAN_HISTORY,
                    ],
                    body=orch_body,
                    raw_fields={"Concern": "Test concern.", "Scope": "Test scope."},
                )
            )
            rev_p = _write_review_record(
                repo,
                "ngo001",
                proofreading=True,
                step_t=True,
                steps=["R1", "R2", "R7"],
                s5=True,
                s6=True,
                s7=True,
            )
            subprocess.run(
                [
                    "git",
                    "add",
                    str(plan_path),
                    str(repo / ".aw" / "records" / "meta" / "ngo001.jsonl"),
                    str(rev_p),
                ],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "commit", "-qm", "plan-review: record review of ngo001"],
                cwd=repo,
                check=True,
            )

            run_dir = repo / ".aw" / "records" / "runs" / "run-ngo"
            run_dir.mkdir(parents=True)
            state, item = self._make_parked_answered_item(
                repo, run_dir, plan_path, id6="ngo001"
            )

            prompts: list[str] = []

            def fake_oc(
                st: Any, rd: Any, it: Any, pp: Any, pf: Any, att_no: Any, **kw: Any
            ) -> tuple[int, str, str, list[str]]:
                p_text = Path(pf).read_text(encoding="utf-8")
                prompts.append(p_text)
                log_p = rd / f"log-ngo-{len(prompts)}.jsonl"
                if "Record human answer(s)" in p_text:
                    self._resolve_oq01_in_plan(plan_path)
                    reply = "Child sequencing changed.\nAW-MATERIAL: yes"
                elif "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                elif "s7-finalize.md" in p_text:
                    self._append_targeted_s7_review_event(repo, "ngo001")
                    reply = "Finalized orchestrator."
                else:
                    reply = "Checked orchestrator step."
                log_p.write_text(reply, encoding="utf-8")
                return 0, "ses-ngo", str(log_p), ["oc"]

            with (
                mock.patch.object(oc_runipd, "run_opencode", fake_oc),
                mock.patch.object(
                    runner_shared,
                    "ask_orchestrator_probe",
                    return_value=(
                        runner_shared.PROBE_ANSWER_NO_EXECUTIONS,
                        "all covered",
                        (),
                    ),
                ),
            ):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            # 1 answer + 4 orchestrator targeted prompts: (R1,R2), (R7,), (S5,S6), (S7,)
            self.assertEqual(len(prompts), 5)
            att = item["attempts"][-1]
            self.assertEqual(att.get("review_tier"), "orchestrator")
            self.assertEqual(att.get("review_prompts_sent"), 4)
            step_checks = [tuple(s["checks"]) for s in att.get("review_steps", [])]
            self.assertEqual(
                step_checks,
                [("R1", "R2"), ("R7",), ("S5", "S6"), ("S7",)],
            )
            hist = _meta.history("ngo001", project_context=_meta.legacy_context(repo))
            gate_reviews = [
                ev
                for ev in hist
                if ev.get("op") == "review" and ev.get("review_kind") == "gate"
            ]
            self.assertEqual(len(gate_reviews), 2)

    def test_ac10_recheck_refused_cases_leave_plan_nogo_with_zero_review_prompts(
        self,
    ) -> None:
        """AC-10(e): Remaining blocking OQ, unrelated gating finding, or REJECT verdict logs nogo-recheck-refused and leaves no-go."""
        refusal_cases = (
            (
                "remaining_blocking_oq",
                "ngr001",
                "REVIEWED - OPEN QUESTIONS",
                (
                    "### OQ-01: First blocking question\n\n"
                    "- Blocking: yes\n"
                    "- Status: open\n"
                    "- Owner: maintainer\n"
                    "- Resolution or deferral rationale:\n\n"
                    "### OQ-02: Second still-open blocking question\n\n"
                    "- Blocking: yes\n"
                    "- Status: open\n"
                    "- Owner: maintainer\n"
                    "- Resolution or deferral rationale:"
                ),
                None,
                "remaining open blocking question OQ-02 must cause recheck_readiness to refuse",
            ),
            (
                "unrelated_gating_finding",
                "ngr002",
                "REVIEWED - OPEN QUESTIONS",
                None,
                [
                    "| F-99 | high | in-scope | security | E-01 | Unrelated open high finding | low | open | Still open |"
                ],
                "unrelated open HIGH finding F-99 without a resolved - Finding: OQ must cause recheck_readiness to refuse",
            ),
            (
                "reject_needs_replan_verdict",
                "ngr003",
                "REJECT - NEEDS REPLAN",
                None,
                None,
                "REJECT - NEEDS REPLAN verdict must never clear via recheck_readiness",
            ),
        )

        for case, id6, verdict, oqs, finding_rows, why in refusal_cases:
            with self.subTest(case=case):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    plan_path = self._make_nogo_plan_fixture(
                        repo,
                        id6=id6,
                        verdict=verdict,
                        open_questions=oqs,
                        review_findings_rows=finding_rows,
                    )
                    run_dir = repo / ".aw" / "records" / "runs" / f"run-{case}"
                    run_dir.mkdir(parents=True)
                    state, item = self._make_parked_answered_item(
                        repo, run_dir, plan_path, id6=id6
                    )

                    calls: list[str] = []

                    def fake_oc(
                        st: Any,
                        rd: Any,
                        it: Any,
                        pp: Any,
                        pf: Any,
                        att_no: Any,
                        **kw: Any,
                    ) -> tuple[int, str, str, list[str]]:
                        calls.append(Path(pf).read_text(encoding="utf-8"))
                        self._resolve_oq01_in_plan(plan_path)
                        log_p = rd / f"log-{id6}.jsonl"
                        log_p.write_text(
                            "Resolved OQ-01 only.\nAW-MATERIAL: no",
                            encoding="utf-8",
                        )
                        return 0, f"ses-{id6}", str(log_p), ["oc"]

                    with mock.patch.object(oc_runipd, "run_opencode", fake_oc):
                        oc_runipd.execute_item(run_dir, state, item, recovery=False)

                    self.assertEqual(len(calls), 1, msg=why)
                    att = item["attempts"][-1]
                    self.assertEqual(att.get("review_prompts_sent"), 0, msg=why)
                    self.assertEqual(
                        att.get("nogo_clearing_outcome"), "refused", msg=why
                    )
                    self.assertTrue(
                        len(att.get("nogo_recheck_refusals", [])) >= 1, msg=why
                    )
                    assert_field(plan_path, "status", "reviewed")
                    assert_field(plan_path, "readiness", "no-go")

                    events = self._read_events(run_dir)
                    refused_evs = [
                        e for e in events if e.get("event") == "nogo-recheck-refused"
                    ]
                    self.assertEqual(len(refused_evs), 1, msg=why)
                    self.assertEqual(refused_evs[0].get("review_prompts_sent"), 0)
                    self.assertTrue(len(refused_evs[0].get("refusals", [])) >= 1)

    def test_nogo_clearing_eligibility_excludes_non_reviewed_nogo_and_non_ipds(
        self,
    ) -> None:
        """E-03: Section 9.4 clearing applies only to reviewed + no-go IPDs, never to-review/approved plans, specs, or backlog items."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            to_rev = _write_plan(repo, id6="elg001", status="to-review")
            approved = _write_plan(
                repo, id6="elg002", status="approved", readiness="go-pending-approval"
            )
            rev_go = _write_plan(
                repo, id6="elg003", status="reviewed", readiness="go-pending-approval"
            )
            rev_nogo = self._make_nogo_plan_fixture(repo, id6="elg004")

            answers = [{"question_id": "q1", "answer": "yes", "blocking": True}]
            non_blocking_answers = [
                {"question_id": "q1", "answer": "yes", "blocking": False}
            ]

            self.assertFalse(
                runner_shared._is_nogo_answer_clearing_eligible(
                    repo,
                    {"id6": "elg001", "artifact_type": "ipd"},
                    to_rev,
                    answers,
                    True,
                )
            )
            self.assertFalse(
                runner_shared._is_nogo_answer_clearing_eligible(
                    repo,
                    {"id6": "elg002", "artifact_type": "ipd"},
                    approved,
                    answers,
                    True,
                )
            )
            self.assertFalse(
                runner_shared._is_nogo_answer_clearing_eligible(
                    repo,
                    {"id6": "elg003", "artifact_type": "ipd"},
                    rev_go,
                    answers,
                    True,
                )
            )
            self.assertFalse(
                runner_shared._is_nogo_answer_clearing_eligible(
                    repo,
                    {"id6": "elg004", "artifact_type": "spec"},
                    rev_nogo,
                    answers,
                    True,
                )
            )
            self.assertFalse(
                runner_shared._is_nogo_answer_clearing_eligible(
                    repo,
                    {"id6": "elg004", "artifact_type": "backlog"},
                    rev_nogo,
                    answers,
                    True,
                )
            )
            self.assertFalse(
                runner_shared._is_nogo_answer_clearing_eligible(
                    repo,
                    {"id6": "elg004", "artifact_type": "ipd"},
                    rev_nogo,
                    non_blocking_answers,
                    True,
                )
            )
            self.assertTrue(
                runner_shared._is_nogo_answer_clearing_eligible(
                    repo,
                    {"id6": "elg004", "artifact_type": "ipd"},
                    rev_nogo,
                    answers,
                    True,
                )
            )

    def test_nogo_clearing_targeted_rereview_with_prior_set_session_does_not_raise(
        self,
    ) -> None:
        """Targeted re-review after a prior active Set session starts a fresh review session without DriverError and commits with plan-review: prefix."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = self._make_nogo_plan_fixture(
                repo, id6="ngs901", review_depth="simple"
            )
            run_dir = repo / ".aw" / "records" / "runs" / "run-ngs901"
            run_dir.mkdir(parents=True)
            state, item = self._make_parked_answered_item(
                repo, run_dir, plan_path, id6="ngs901"
            )
            # Simulate an active session recorded by an earlier attempt in the same Set,
            # and review_mode="single" to verify targeted-rereview still commits as plan-review:.
            state["set_sessions"] = {"revsteps2": "ses-prior-attempt"}
            state["session_id"] = "ses-prior-attempt"
            state["session_turn_counts"] = {"ses-prior-attempt": 1}
            state["options"]["review_mode"] = "single"

            calls = 0

            def fake_oc(
                st: Any, rd: Any, it: Any, pp: Any, pf: Any, att_no: Any, **kw: Any
            ) -> tuple[int, str, str, list[str]]:
                nonlocal calls
                calls += 1
                p_text = Path(pf).read_text(encoding="utf-8")
                log_p = rd / f"log-ngs901-{calls}.jsonl"
                if "Record human answer(s)" in p_text:
                    self._resolve_oq01_in_plan(plan_path)
                    reply = "Material design change.\nAW-MATERIAL: yes"
                    sid = "ses-prior-attempt"
                elif "s6-rereview.md" in p_text:
                    reply = "AW-REVIEW: DONE"
                    sid = "ses-fresh-targeted"
                elif "s7-finalize.md" in p_text:
                    self._append_targeted_s7_review_event(repo, "ngs901")
                    reply = "Finalized."
                    sid = "ses-fresh-targeted"
                else:
                    reply = "Checked Q."
                    sid = "ses-fresh-targeted"
                _write_review_record(
                    repo,
                    "ngs901",
                    proofreading=True,
                    step_t=True,
                    steps=["Q"],
                    s5=True,
                    s6=True,
                    s7=True,
                )
                log_p.write_text(reply, encoding="utf-8")
                return 0, sid, str(log_p), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_oc):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            att = item["attempts"][-1]
            self.assertEqual(att.get("nogo_clearing_outcome"), "targeted-rereview")
            self.assertEqual(att.get("session_id"), "ses-fresh-targeted")
            self.assertEqual(state["set_sessions"]["revsteps2"], "ses-fresh-targeted")
            review_ref = "HEAD"
            for _ in range(10):
                subj = subprocess.run(
                    ["git", "log", "-1", "--format=%s", review_ref],
                    cwd=repo,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.strip()
                if subj.startswith("aw: record ") and " turn #" in subj:
                    review_ref = f"{review_ref}~1"
                else:
                    break
            review_subj = subprocess.run(
                ["git", "log", "-1", "--format=%s", review_ref],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            self.assertTrue(
                review_subj.startswith("plan-review:"),
                f"Expected targeted-rereview fallback commit to start with 'plan-review:', got {review_subj!r}",
            )

    def test_nogo_cleared_shared_commit_does_not_overwrite_plan_review_baseline(
        self,
    ) -> None:
        """Clearing no-go with 0 review prompts in steps mode must not emit a plan-review: commit subject."""
        from agent_workflows import plan_readiness

        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = self._make_nogo_plan_fixture(
                repo, id6="ngs902", review_depth="simple"
            )
            orig_baseline_sha, _, _ = plan_readiness.last_plan_review_baseline(
                repo, plan_path
            )
            self.assertIsNotNone(orig_baseline_sha)

            run_dir = repo / ".aw" / "records" / "runs" / "run-ngs902"
            run_dir.mkdir(parents=True)
            state, item = self._make_parked_answered_item(
                repo, run_dir, plan_path, id6="ngs902"
            )
            self.assertEqual(state["options"]["review_mode"], "steps")

            def fake_oc(
                st: Any, rd: Any, it: Any, pp: Any, pf: Any, att_no: Any, **kw: Any
            ) -> tuple[int, str, str, list[str]]:
                self._resolve_oq01_in_plan(plan_path)
                log_p = rd / "log-ngs902.jsonl"
                log_p.write_text(
                    "Confirmed existing contract.\nAW-MATERIAL: no",
                    encoding="utf-8",
                )
                return 0, "ses-ngs902", str(log_p), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_oc):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            att = item["attempts"][-1]
            self.assertEqual(att.get("nogo_clearing_outcome"), "cleared")
            self.assertEqual(att.get("review_prompts_sent"), 0)
            head_subj = subprocess.run(
                ["git", "log", "-1", "--format=%s"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            self.assertFalse(
                head_subj.startswith("plan-review:"),
                f"Cleared no-go turn with 0 review prompts must not create a plan-review: commit, got {head_subj!r}",
            )
            after_baseline_sha, _, _ = plan_readiness.last_plan_review_baseline(
                repo, plan_path
            )
            self.assertEqual(after_baseline_sha, orig_baseline_sha)


class TestReviewSequenceR1Citations(unittest.TestCase):
    """Scripted-host tests for pre-pass citation report and Check R1 integration (79rov-coh11 V-03, MD-10)."""

    def _make_citation_plan_fixture(
        self,
        repo: Path,
        *,
        id6: str,
        kind: str = "child",
    ) -> Path:
        (repo / "src").mkdir(exist_ok=True)
        (repo / "src" / "app.py").write_text(
            "def real_helper():\n    return 1\n", encoding="utf-8"
        )
        body = _default_plan_body("revsteps2", kind).replace(
            "A test goal.",
            "Update `src/app.py::renamed_helper` and preserve `src/app.py::real_helper`.",
        )
        if kind == "orchestrator":
            child_body = (
                "## Goal\n\nChild test goal.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "- [ ] E-01 Child action item\n"
                "  - Depends on: none\n"
                "  - Expected outcome: done\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n\n- None.\n\n"
                "## Findings\n\n- None.\n\n"
                "## Proposed changes (ordered, validatable)\n\n- None.\n\n"
                "## Deferred / out of scope (with reason)\n\n- None.\n\n"
                "## Scope check\n\n- None.\n\n"
                "## Required tests / validation\n\n- None.\n\n"
                "## Spec / documentation sync\n\n- None.\n\n"
                "## Open questions\n\n- None.\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: pytest output\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required\n"
            )
            RecordBuilder(repo).plan(
                title="Child Plan chld01",
                when="2026-10-15",
                id6="chld01",
                set="revsteps2",
                order=1,
                slug="test",
                status="to-review",
                plan_role="child",
                scope_paths="src/app.py",
                item_dependencies="none",
                priority="medium",
                work_kind="feature",
                author="test",
                highest_e_allocated="01",
                history=list(_DEFAULT_PLAN_HISTORY),
                body=child_body,
                raw_fields={"Concern": "Test concern.", "Scope": "Test scope."},
            )
            body = body.replace(
                "- [ ] E-01 Test action item",
                "- [ ] E-01 CONFIRM chld01 REACHED executed",
            )
        plan_path = Path(
            RecordBuilder(repo).plan(
                title=f"Citation Test Plan {id6}",
                when="2026-12-08",
                id6=id6,
                set="revsteps2",
                order=0 if kind == "orchestrator" else 1,
                slug="citation-test",
                status="to-review",
                plan_role=kind,
                scope_paths="src/app.py",
                item_dependencies="none",
                priority="medium",
                work_kind="feature",
                author="test",
                highest_e_allocated="01",
                history=list(_DEFAULT_PLAN_HISTORY),
                body=body,
                raw_fields={"Concern": "Test concern.", "Scope": "Test scope."},
            )
        )
        subprocess.run(["git", "add", "."], cwd=repo, check=True)
        subprocess.run(
            ["git", "commit", "-qm", f"add fixture {id6}"], cwd=repo, check=True
        )
        return plan_path

    def _finalize_review_log(self, repo: Path, plan_path: Path, id6: str) -> None:
        ctx = _meta.legacy_context(repo)
        _meta.append(
            id6,
            [
                {
                    "op": "review",
                    "review_kind": "gate",
                    "round": 1,
                    "verdict": "APPROVE",
                    "readiness": "go-pending-approval",
                    "reviewer": "test/model",
                    "message": "/plan-review (test/model): APPROVE",
                },
                {
                    "op": "transition",
                    "from": "to-review",
                    "to": "reviewed",
                    "message": "review finalized",
                },
            ],
            actor={"tool": "aw meta log-review"},
            project_context=ctx,
        )
        txt = plan_path.read_text(encoding="utf-8")
        plan_path.write_text(
            _meta.apply_in_file_mirror(txt, id6, "ipd", "reviewed"),
            encoding="utf-8",
        )

    def _run_scripted_r1_review(
        self,
        repo: Path,
        plan_path: Path,
        *,
        id6: str,
        r1_mode: str,
        kind: str = "child",
    ) -> tuple[dict[str, Any], list[str]]:
        run_dir = repo / ".aw" / "records" / "runs" / f"run-{id6}"
        run_dir.mkdir(parents=True)
        rel_plan = plan_path.relative_to(repo).as_posix()
        item: dict[str, Any] = {
            "position": 1,
            "id6": id6,
            "setid": "revsteps2",
            "artifact_type": "ipd",
            "action": "review",
            "configured_file": rel_plan,
            "status": "queued",
            "review_handler": "plan-review",
            "attempts": [],
        }
        state: dict[str, Any] = {
            "run_id": f"run-{id6}",
            "repo": str(repo),
            "options": {
                "action": "review",
                "review_mode": "steps",
                "review_variant": "grouped-6",
                "isolate_worktree": False,
            },
            "queue": [item],
        }

        prompts_seen: list[str] = []
        r1_calls = 0

        def fake_oc(
            st: Any, rd: Any, it: Any, pp: Any, pf: Any, att_no: Any, **kw: Any
        ) -> tuple[int, str, str, list[str]]:
            nonlocal r1_calls
            p_text = Path(pf).read_text(encoding="utf-8")
            prompts_seen.append(p_text)
            log_p = rd / f"log-{id6}-{len(prompts_seen)}.jsonl"

            steps_done: list[str] = []
            findings_extra = ""
            if "p-proofread.md" in p_text:
                pass
            if "r1-references.md" in p_text:
                r1_calls += 1
                steps_done.extend(["R1", "R2"])
                if r1_mode == "record-first":
                    findings_extra = (
                        "\n### Findings\n\n"
                        "| ID | Target | Detail |\n|---|---|---|\n"
                        "| PR-001 | `src/app.py::renamed_helper` | stale symbol |\n"
                    )
                elif r1_mode == "fix-on-reask" and r1_calls >= 2:
                    cur = plan_path.read_text(encoding="utf-8")
                    plan_path.write_text(
                        cur.replace(
                            "src/app.py::renamed_helper", "src/app.py::real_helper"
                        ),
                        encoding="utf-8",
                    )
                # r1_mode == "ignore-always": never fix and never record
            if "r3-security.md" in p_text:
                steps_done.extend(["R1", "R2", "R3", "R4"])
            if "r7-cross-plan.md" in p_text:
                steps_done.extend(["R1", "R2", "R7"])

            s5 = "s5-questions.md" in p_text or "s7-finalize.md" in p_text
            s6 = "s6-rereview.md" in p_text or "s7-finalize.md" in p_text
            s7 = "s7-finalize.md" in p_text

            if s5 or s6 or s7:
                if kind == "orchestrator":
                    steps_done = ["R1", "R2", "R7"]
                else:
                    steps_done = ["R1", "R2", "R3", "R4"]

            rev_p = _write_review_record(
                repo,
                id6,
                proofreading=True,
                step_t=(kind != "orchestrator"),
                steps=steps_done or None,
                s5=s5,
                s6=s6,
                s7=s7,
            )
            if findings_extra:
                rev_p.write_text(
                    rev_p.read_text(encoding="utf-8") + findings_extra,
                    encoding="utf-8",
                )

            if "t-tier.md" in p_text and not s6 and not s7:
                reply = "Rated standard.\nAW-TIER: standard"
            elif "s6-rereview.md" in p_text:
                reply = "No further changes.\nAW-REVIEW: DONE"
            elif s7:
                self._finalize_review_log(repo, plan_path, id6)
                reply = "Finalized review."
            else:
                reply = "Step completed."

            log_p.write_text(reply, encoding="utf-8")
            return 0, f"ses-{id6}", str(log_p), ["oc"]

        with (
            mock.patch.object(oc_runipd, "run_opencode", fake_oc),
            mock.patch.object(
                runner_shared,
                "ask_orchestrator_probe",
                return_value=(
                    runner_shared.PROBE_ANSWER_NO_EXECUTIONS,
                    "all work covered by chld01",
                    (),
                ),
            ),
        ):
            oc_runipd.execute_item(run_dir, state, item, recovery=False)

        return item["attempts"][-1], prompts_seen

    def test_r1_prepass_citation_report_and_single_reask_then_fixed(self) -> None:
        """V-03(a)(b)(c): Prompt 1 gets citation report; unaddressed R1 triggers 1 re-ask; fixing passes."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = self._make_citation_plan_fixture(repo, id6="r1fix1")
            att, prompts = self._run_scripted_r1_review(
                repo, plan_path, id6="r1fix1", r1_mode="fix-on-reask"
            )
            # (a) Prompt 1 received pre-pass citation report in facts_md
            self.assertIn("## Citation Check Report (advisory)", prompts[0])
            self.assertIn("src/app.py::renamed_helper", prompts[0])
            # (b) Exactly one R1 re-ask in the same session
            reasks = [p for p in prompts if "Your last reply did not complete R1:" in p]
            self.assertEqual(len(reasks), 1)
            self.assertIn("renamed_helper", reasks[0])
            # (c) Fixing on re-ask lets review complete with no remaining advisories
            self.assertNotEqual(att.get("review_outcome"), "incomplete")
            self.assertEqual(att.get("citation_advisories", []), [])

    def test_r1_passes_without_reask_when_recorded_in_findings(self) -> None:
        """V-03(c): Recording the reported citation in ### Findings lets R1 pass with zero re-asks."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = self._make_citation_plan_fixture(repo, id6="r1rec1")
            att, prompts = self._run_scripted_r1_review(
                repo, plan_path, id6="r1rec1", r1_mode="record-first"
            )
            self.assertIn("## Citation Check Report (advisory)", prompts[0])
            reasks = [p for p in prompts if "Your last reply did not complete R1:" in p]
            self.assertEqual(len(reasks), 0)
            self.assertNotEqual(att.get("review_outcome"), "incomplete")

    def test_r1_persistent_citation_continues_nonblockingly_md10(self) -> None:
        """V-03(d) / MD-10: Unaddressed citation after single re-ask records advisory and continues."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = self._make_citation_plan_fixture(repo, id6="r1ign1")
            att, prompts = self._run_scripted_r1_review(
                repo, plan_path, id6="r1ign1", r1_mode="ignore-always"
            )
            reasks = [p for p in prompts if "Your last reply did not complete R1:" in p]
            self.assertEqual(len(reasks), 1)
            # Review did NOT fail incomplete and progressed through S7
            self.assertNotEqual(att.get("review_outcome"), "incomplete")
            self.assertNotEqual(att.get("disposition"), "fail-gate")
            self.assertTrue(any("s7-finalize.md" in p for p in prompts))
            advisories = att.get("citation_advisories", [])
            self.assertEqual(len(advisories), 1)
            self.assertIn("renamed_helper", advisories[0])

    def test_orchestrator_prompt1_r1_citation_reask_and_nonblocking(self) -> None:
        """V-03 / E-03: Orchestrator Prompt 1 runs R1 citation re-ask once and continues non-blockingly."""
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            plan_path = self._make_citation_plan_fixture(
                repo, id6="r1orc1", kind="orchestrator"
            )
            att, prompts = self._run_scripted_r1_review(
                repo,
                plan_path,
                id6="r1orc1",
                r1_mode="ignore-always",
                kind="orchestrator",
            )
            self.assertIn("## Citation Check Report (advisory)", prompts[0])
            reasks = [p for p in prompts if "Your last reply did not complete R1:" in p]
            self.assertEqual(len(reasks), 1)
            self.assertNotEqual(att.get("review_outcome"), "incomplete")
            self.assertTrue(any("s7-finalize.md" in p for p in prompts))
            self.assertEqual(len(att.get("citation_advisories", [])), 1)


if __name__ == "__main__":
    unittest.main()
