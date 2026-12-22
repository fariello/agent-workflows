"""Pure tests for review sequence model, prompt rendering, postconditions, and structural diff.

Covers IPD 87poz-yew40 Task group 1 (spec 34var-nim29 Sections 5.3, 6, 6.1).
"""

from __future__ import annotations

import pytest

from agent_workflows import artifact_meta, review_rereview, review_sequence, review_tier
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core

_DEFAULT_HISTORY = [
    "- 2026-10-25 to-review (test): authored",
    "- 2026-10-25 draft (test): created",
]
_DEFAULT_HISTORY_EVENTS: list[dict[str, object]] = [
    {"seq": 1, "op": "create", "actor": {"tool": "test"}, "message": "created"},
    {
        "seq": 2,
        "op": "transition",
        "from": "draft",
        "to": "to-review",
        "actor": {"tool": "test"},
        "message": "authored",
    },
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


SAMPLE_PLAN = _sample_plan()
SAMPLE_STATE = _sample_state()


def test_prompt_plan_counts() -> None:
    """AC-01 & V-01: verify prompt group counts per tier and variant."""
    # simple (quick_ok True and False): expected 2, 3
    assert len(review_sequence.prompt_plan("simple", quick_ok=True)) == 2
    assert len(review_sequence.prompt_plan("simple", quick_ok=False)) == 3

    # standard: expected 5
    assert len(review_sequence.prompt_plan("standard")) == 5
    standard_groups = review_sequence.prompt_plan("standard")
    assert standard_groups == [
        ("P", "T"),
        ("R1", "R2"),
        ("R3", "R4"),
        ("S5", "S6"),
        ("S7",),
    ]

    # complex grouped-6: expected 7
    assert len(review_sequence.prompt_plan("complex", "grouped-6")) == 7

    # complex single-12 in and outside Set: expected 13, 12
    assert len(review_sequence.prompt_plan("complex", "single-12", in_set=True)) == 13
    assert len(review_sequence.prompt_plan("complex", "single-12", in_set=False)) == 12

    # orchestrator: expected 4
    assert len(review_sequence.prompt_plan("orchestrator")) == 4


def test_raise_tier_plan() -> None:
    """Verify extra groups when raising tier before S5."""
    done = {"P", "T", "Q"}
    # Raising simple -> standard
    extra_std = review_sequence.raise_tier_plan(done, "standard")
    assert extra_std == [("R1", "R2"), ("R3", "R4")]

    # Raising simple -> complex:single-12 (in set)
    extra_single = review_sequence.raise_tier_plan(
        done, "complex", "single-12", in_set=True
    )
    expected_single = [
        ("R1",),
        ("R2",),
        ("R3",),
        ("R4",),
        ("R5",),
        ("R6",),
        ("R7",),
    ]
    assert extra_single == expected_single

    # Outside set drops R7
    extra_single_out = review_sequence.raise_tier_plan(
        done, "complex", "single-12", in_set=False
    )
    assert ("R7",) not in extra_single_out
    assert len(extra_single_out) == 6


def test_render_prompt_and_reask() -> None:
    """V-02: verify prompt rendering and byte-for-byte re-ask wording."""
    p1 = review_sequence.prompt_plan("standard")[0]
    rendered = review_sequence.render_prompt(
        p1,
        first=True,
        plan_rel=".aw/records/plans/pending/test.ipd.md",
        facts_md=review_tier.render_tier_facts(
            review_tier.tier_facts(SAMPLE_PLAN, state=SAMPLE_STATE)
        ),
        lane_notice="[ISOLATION NOTICE]",
    )
    assert "Review plan: .aw/records/plans/pending/test.ipd.md" in rendered
    assert ".aw/system/workflows/plan-review/steps/_kernel.md" in rendered
    assert ".aw/system/workflows/plan-review/steps/p-proofread.md" in rendered
    assert ".aw/system/workflows/plan-review/steps/t-tier.md" in rendered
    assert "- Kind: child" in rendered
    assert "[ISOLATION NOTICE]" in rendered

    # Re-ask wording
    reask = review_sequence.render_reask(
        "P", "The structural preservation check passes."
    )
    expected = (
        "Your last reply did not complete P: The structural preservation check passes. "
        "Complete it now and end your reply as the step file requires."
    )
    assert reask == expected


def test_postcondition_P() -> None:
    """V-03: check_P verifies ### Proofreading in current round."""
    good_review = """## Round 1

### Proofreading
No issues found.
"""
    bad_review = """## Round 1

### Step T
AW-TIER: standard
"""
    assert review_sequence.check_P(SAMPLE_PLAN, SAMPLE_PLAN, good_review, "") is None
    res = review_sequence.check_P(SAMPLE_PLAN, SAMPLE_PLAN, bad_review, "")
    assert res is not None
    assert "### Proofreading" in res


def test_postcondition_T() -> None:
    """V-03: check_T verifies AW-TIER marker and 5 answers."""
    good_reply = "I completed the assessment.\n\nAW-TIER: standard"
    good_review = """## Round 1

### Step T
1. No
2. No
3. No
4. Yes, listed
5. No
"""
    assert (
        review_sequence.check_T(SAMPLE_PLAN, SAMPLE_PLAN, good_review, good_reply)
        is None
    )

    # Missing marker
    bad_reply = "I think it is standard."
    res = review_sequence.check_T(SAMPLE_PLAN, SAMPLE_PLAN, good_review, bad_reply)
    assert res is not None
    assert "AW-TIER:" in res

    # Missing answer 5
    incomplete_review = """## Round 1

### Step T
1. No
2. No
3. No
4. Yes, listed
"""
    res2 = review_sequence.check_T(
        SAMPLE_PLAN, SAMPLE_PLAN, incomplete_review, good_reply
    )
    assert res2 is not None
    assert "answers all five tier questions" in res2


def test_postcondition_steps() -> None:
    """V-03: check_steps verifies ### Step <check> with - Checked: line."""
    good_review = """## Round 1

### Step R1
- Checked: citations in ## Scope and ## Proposed changes.
All citations valid.

### Step R2
- Checked: E/V bijection and evidence demands.
No issues.
"""
    assert (
        review_sequence.check_steps(
            SAMPLE_PLAN, SAMPLE_PLAN, good_review, "", checks=("R1", "R2")
        )
        is None
    )

    # Missing R2 subsection
    bad_review_missing = """## Round 1

### Step R1
- Checked: citations.
"""
    res = review_sequence.check_steps(
        SAMPLE_PLAN, SAMPLE_PLAN, bad_review_missing, "", checks=("R1", "R2")
    )
    assert res is not None
    assert "### Step R2" in res

    # Missing - Checked: line in R2
    bad_review_unchecked = """## Round 1

### Step R1
- Checked: citations.

### Step R2
Looked at the plan, looks fine.
"""
    res2 = review_sequence.check_steps(
        SAMPLE_PLAN, SAMPLE_PLAN, bad_review_unchecked, "", checks=("R1", "R2")
    )
    assert res2 is not None
    assert "- Checked:" in res2


def test_postcondition_S5() -> None:
    """V-03: check_S5 verifies open questions Blocking/Status and unescalated findings."""
    review_with_finding = """## Round 1

### Findings
| Id | Severity | Scope | Area | Evidence | Finding | Remediation risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-01 | high | Scope | Area | Evidence | Finding detail | Low | open | Will fix |
"""
    # Plan where F-01 is not escalated
    res = review_sequence.check_S5(SAMPLE_PLAN, SAMPLE_PLAN, review_with_finding, "")
    assert res is not None
    assert "check.review-finding-unescalated" in res

    # Plan where F-01 is escalated
    escalated_plan = _sample_plan(
        open_questions=[
            _DEFAULT_OQ,
            "",
            "### OQ-02: Escalated finding F-01\n\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Finding: F-01\n"
            "- Rationale: High severity finding.",
        ]
    )
    assert (
        review_sequence.check_S5(SAMPLE_PLAN, escalated_plan, review_with_finding, "")
        is None
    )

    # Plan with missing Status in open question
    malformed_oq_plan = _sample_plan(
        open_questions=(
            "### OQ-01: Is this a test question?\n\n"
            "- Blocking: no\n"
            "- Rationale: Non-blocking test question."
        )
    )
    res2 = review_sequence.check_S5(SAMPLE_PLAN, malformed_oq_plan, "", "")
    assert res2 is not None
    assert "Blocking:" in res2 and "Status:" in res2


def test_postcondition_S7() -> None:
    """V-03: check_S7 verifies (a)/(b), exactly one verdict history entry, and lint."""
    verdict_event: dict[str, object] = {
        "seq": 3,
        "op": "review",
        "review_kind": "gate",
        "round": 1,
        "verdict": "APPROVE",
        "readiness": "go",
        "actor": {"tool": "test"},
        "message": "/plan-review (test): APPROVE; looks good",
    }
    progress_event: dict[str, object] = {
        "seq": 4,
        "op": "note",
        "actor": {"tool": "test"},
        "message": "review progress (test): pass 2 re-ran R2",
    }
    second_verdict_event: dict[str, object] = {
        "seq": 5,
        "op": "review",
        "review_kind": "gate",
        "round": 2,
        "verdict": "APPROVE WITH REVISIONS APPLIED",
        "readiness": "go",
        "actor": {"tool": "test"},
        "message": "/plan-review (test): APPROVE WITH REVISIONS APPLIED",
    }

    # Conforming review finalization
    finalized_plan = _sample_plan(
        status="reviewed",
        readiness="go",
        history=[
            "- 2026-10-25 reviewed (test): /plan-review (test): APPROVE; looks good",
            *_DEFAULT_HISTORY,
        ],
    )
    finalized_state = _sample_state(status="reviewed", readiness="go")
    assert (
        review_sequence.check_S7(
            SAMPLE_PLAN,
            finalized_plan,
            "## Round 1\n",
            "",
            state_before=SAMPLE_STATE,
            state_after=finalized_state,
            history_before=_DEFAULT_HISTORY_EVENTS,
            history_after=[*_DEFAULT_HISTORY_EVENTS, verdict_event],
        )
        is None
    )

    # Non-verdict progress lines are allowed and do not count toward verdict entries
    plan_with_progress = _sample_plan(
        status="reviewed",
        readiness="go",
        history=[
            "- 2026-10-25 review progress (test): pass 2 re-ran R2",
            "- 2026-10-25 reviewed (test): /plan-review (test): APPROVE; looks good",
            *_DEFAULT_HISTORY,
        ],
    )
    assert (
        review_sequence.check_S7(
            SAMPLE_PLAN,
            plan_with_progress,
            "## Round 1\n",
            "",
            state_before=SAMPLE_STATE,
            state_after=finalized_state,
            history_before=_DEFAULT_HISTORY_EVENTS,
            history_after=[*_DEFAULT_HISTORY_EVENTS, verdict_event, progress_event],
        )
        is None
    )

    # Two verdict entries added -> fails
    two_verdicts_plan = _sample_plan(
        status="reviewed",
        readiness="go",
        history=[
            "- 2026-10-25 reviewed (test): /plan-review (test): APPROVE WITH REVISIONS APPLIED",
            "- 2026-10-25 review progress (test): pass 2 re-ran R2",
            "- 2026-10-25 reviewed (test): /plan-review (test): APPROVE; looks good",
            *_DEFAULT_HISTORY,
        ],
    )
    res_two = review_sequence.check_S7(
        SAMPLE_PLAN,
        two_verdicts_plan,
        "## Round 1\n",
        "",
        state_before=SAMPLE_STATE,
        state_after=finalized_state,
        history_before=_DEFAULT_HISTORY_EVENTS,
        history_after=[
            *_DEFAULT_HISTORY_EVENTS,
            verdict_event,
            progress_event,
            second_verdict_event,
        ],
    )
    assert res_two is not None
    assert "Exactly one verdict-bearing history entry" in res_two

    # Missing status move -> fails
    unmoved_plan = _sample_plan(
        status="to-review",
        history=[
            "- 2026-10-25 reviewed (test): /plan-review (test): APPROVE",
            *_DEFAULT_HISTORY,
        ],
    )
    unmoved_state = _sample_state(status="to-review")
    res_unmoved = review_sequence.check_S7(
        SAMPLE_PLAN,
        unmoved_plan,
        "## Round 1\n",
        "",
        state_before=SAMPLE_STATE,
        state_after=unmoved_state,
        history_before=_DEFAULT_HISTORY_EVENTS,
        history_after=[*_DEFAULT_HISTORY_EVENTS, verdict_event],
    )
    assert res_unmoved is not None
    assert "One of: (a)" in res_unmoved


def test_structural_diff() -> None:
    """V-04: structural_diff distinguishes refused vs confirm-only changes."""
    # 1. Unchanged plan
    refused, confirm = review_sequence.structural_diff(
        SAMPLE_PLAN, SAMPLE_PLAN, state_before=SAMPLE_STATE, state_after=SAMPLE_STATE
    )
    assert refused == []
    assert confirm == []

    # 2. Ticking an E-* checkbox -> yields 1 refused entry, 0 confirm
    ticked_e_plan = SAMPLE_PLAN.replace("- [ ] E-01", "- [x] E-01")
    refused, confirm = review_sequence.structural_diff(
        SAMPLE_PLAN, ticked_e_plan, state_before=SAMPLE_STATE, state_after=SAMPLE_STATE
    )
    assert len(refused) == 1
    assert "checkbox state changed" in refused[0]
    assert confirm == []

    # 3. Rewording Expected outcome -> yields 1 confirm-only entry, 0 refused
    reworded_eo_plan = SAMPLE_PLAN.replace(
        "- Expected outcome: feature is working",
        "- Expected outcome: feature is working and validated",
    )
    refused, confirm = review_sequence.structural_diff(
        SAMPLE_PLAN,
        reworded_eo_plan,
        state_before=SAMPLE_STATE,
        state_after=SAMPLE_STATE,
    )
    assert refused == []
    assert len(confirm) == 1
    assert "Expected outcome changed" in confirm[0]

    # 4. Modifying front-matter -> refused
    fm_plan = _sample_plan(priority="high")
    fm_state = _sample_state(priority="high")
    refused, _ = review_sequence.structural_diff(
        SAMPLE_PLAN, fm_plan, state_before=SAMPLE_STATE, state_after=fm_state
    )
    assert len(refused) == 1
    assert "Priority" in refused[0]

    # 5. Modifying H2 headings -> refused
    h2_plan = SAMPLE_PLAN.replace("## Goal", "## Objectives")
    refused, _ = review_sequence.structural_diff(
        SAMPLE_PLAN, h2_plan, state_before=SAMPLE_STATE, state_after=SAMPLE_STATE
    )
    assert any("H2 headings" in r for r in refused)

    # 6. Modifying open question Status/Blocking -> refused
    oq_plan = SAMPLE_PLAN.replace("- Blocking: no", "- Blocking: yes")
    refused, _ = review_sequence.structural_diff(
        SAMPLE_PLAN, oq_plan, state_before=SAMPLE_STATE, state_after=SAMPLE_STATE
    )
    assert any("Blocking" in r for r in refused)


def test_targeted_rereview_groups_strips_p_and_t() -> None:
    """72gor-hay50 V-02: targeted_rereview_groups strips P and T while preserving review checks, S5, S6, S7."""
    cases = (
        (
            "simple",
            "simple",
            "single-12",
            True,
            [("Q",), ("S5", "S6"), ("S7",)],
            "simple targeted re-review must keep Q, S5+S6, S7 without P or T",
        ),
        (
            "standard",
            "standard",
            "single-12",
            True,
            [("R1", "R2"), ("R3", "R4"), ("S5", "S6"), ("S7",)],
            "standard targeted re-review must keep R1..R4, S5+S6, S7 without P or T",
        ),
        (
            "complex_grouped6_in_set",
            "complex",
            "grouped-6",
            True,
            [("R1", "R2"), ("R3",), ("R4", "R5"), ("R6", "R7"), ("S5", "S6"), ("S7",)],
            "complex grouped-6 in Set must keep R1..R7, S5+S6, S7 without P or T",
        ),
        (
            "complex_grouped6_outside_set",
            "complex",
            "grouped-6",
            False,
            [("R1", "R2"), ("R3",), ("R4", "R5"), ("R6",), ("S5", "S6"), ("S7",)],
            "complex grouped-6 outside Set must drop R7 as well as P and T",
        ),
        (
            "complex_single12_in_set",
            "complex",
            "single-12",
            True,
            [
                ("Q",),
                ("R1",),
                ("R2",),
                ("R3",),
                ("R4",),
                ("R5",),
                ("R6",),
                ("R7",),
                ("S5",),
                ("S6",),
                ("S7",),
            ],
            "complex single-12 must strip P and T while preserving all single-step checks through S7",
        ),
        (
            "orchestrator",
            "orchestrator",
            "single-12",
            True,
            [("R1", "R2"), ("R7",), ("S5", "S6"), ("S7",)],
            "orchestrator targeted re-review must keep R1, R2, R7, S5+S6, S7 without P",
        ),
    )
    failures: list[str] = []
    for case, tier, variant, in_set, expected, why in cases:
        got = review_rereview.targeted_rereview_groups(tier, variant, in_set=in_set)
        if got != expected:
            failures.append(
                f"{case}: got {got!r}, expected {expected!r} "
                f"(this row exists because: {why})"
            )
    assert not failures, (
        f"{len(failures)}/{len(cases)} targeted_rereview_groups case(s) failed:\n"
        + "\n".join(failures)
    )


def test_render_prompt_targeted_diff() -> None:
    """72gor-hay50 V-02: render_prompt embeds Section 8.3 scoping instruction and diff on targeted first prompt."""
    diff_snippet = "--- a/plan.ipd.md\n+++ b/plan.ipd.md\n@@ -1 +1 @@\n-old\n+new"
    first_prompt = review_sequence.render_prompt(
        ("R1", "R2"),
        first=True,
        plan_rel=".aw/records/plans/pending/test.ipd.md",
        targeted_diff=diff_snippet,
    )
    assert ".aw/system/workflows/plan-review/steps/_kernel.md" in first_prompt
    assert ".aw/system/workflows/plan-review/steps/_findings.md" in first_prompt
    assert ".aw/system/workflows/plan-review/steps/r1-references.md" in first_prompt
    assert ".aw/system/workflows/plan-review/steps/r2-executability.md" in first_prompt
    assert "p-proofread.md" not in first_prompt
    assert "t-tier.md" not in first_prompt
    assert "Targeted re-review (Section 8.3)" in first_prompt
    assert "Limit your check to the changed sections" in first_prompt
    assert "```diff" in first_prompt
    assert "+new" in first_prompt

    followup_prompt = review_sequence.render_prompt(
        ("R3", "R4"),
        first=False,
        plan_rel=".aw/records/plans/pending/test.ipd.md",
        targeted_diff="",
    )
    assert ".aw/system/workflows/plan-review/steps/_kernel.md" not in followup_prompt
    assert ".aw/system/workflows/plan-review/steps/_findings.md" in followup_prompt
    assert "Limit your check to the changed sections" in followup_prompt
    assert "```diff" not in followup_prompt


def test_check_R1_citations_unaddressed_fixed_and_recorded(tmp_path) -> None:
    """79rov-coh11 V-03: check_R1_citations detects unaddressed problems and clears when fixed or recorded."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "mod.py").write_text(
        "def present_fn():\n    return 1\n", encoding="utf-8"
    )
    plan_path = tmp_path / "plan.ipd.md"
    plan_path.write_text(
        "---\nid: 12rev-cit34\nstatus: to-review\n---\n"
        "# IPD: Test\n\n## Goal\n\nUses `src/mod.py::missing_a` and `src/mod.py::missing_b`.\n",
        encoding="utf-8",
    )

    # Unaddressed when review mentions neither citation
    empty_review = (
        "## Round 1\n\n### Step R1\n\n- Checked: citations\n- Result: no findings\n"
    )
    err, unaddr = review_sequence.check_R1_citations(tmp_path, plan_path, empty_review)
    assert err is not None
    assert len(unaddr) == 2
    assert "missing_a" in err and "missing_b" in err

    # Partial recording (only missing_a in Findings) still leaves missing_b unaddressed
    partial_review = (
        "## Round 1\n\n### Findings\n\n"
        "| ID | Target | Detail |\n|---|---|---|\n"
        "| PR-001 | `src/mod.py::missing_a` | renamed |\n\n"
        "### Step R1\n\n- Checked: citations\n"
    )
    err_p, unaddr_p = review_sequence.check_R1_citations(
        tmp_path, plan_path, partial_review
    )
    assert err_p is not None
    assert len(unaddr_p) == 1
    assert unaddr_p[0].entry.anchor == "missing_b"

    # Both recorded across ### Findings and ### Step R1 -> passes
    recorded_review = (
        "## Round 1\n\n### Findings\n\n"
        "| ID | Target | Detail |\n|---|---|---|\n"
        "| PR-001 | `src/mod.py::missing_a` | renamed |\n\n"
        "### Step R1\n\n- Checked: recorded `src/mod.py::missing_b` as stale\n"
    )
    err_rec, unaddr_rec = review_sequence.check_R1_citations(
        tmp_path, plan_path, recorded_review
    )
    assert err_rec is None
    assert unaddr_rec == []

    # Fixed in plan -> passes even with empty review notes
    plan_path.write_text(
        "---\nid: 12rev-cit34\nstatus: to-review\n---\n"
        "# IPD: Test\n\n## Goal\n\nUses `src/mod.py::present_fn`.\n",
        encoding="utf-8",
    )
    err_fix, unaddr_fix = review_sequence.check_R1_citations(
        tmp_path, plan_path, empty_review
    )
    assert err_fix is None
    assert unaddr_fix == []


def test_render_prompt_includes_citation_report() -> None:
    """79rov-coh11 V-03: render_prompt attaches citation_report to R1 prompts without duplicating in Prompt 1."""
    report = (
        "## Citation Check Report (advisory)\n\nChecked 1 citation(s): 1 unresolved."
    )
    r1_prompt = review_sequence.render_prompt(
        ("R1", "R2"),
        first=False,
        plan_rel=".aw/records/plans/pending/test.ipd.md",
        citation_report=report,
    )
    assert "## Citation Check Report (advisory)" in r1_prompt

    p1_facts = "## Pre-pass facts\n- Kind: child\n\n" + report
    p1_prompt = review_sequence.render_prompt(
        ("P", "T"),
        first=True,
        plan_rel=".aw/records/plans/pending/test.ipd.md",
        facts_md=p1_facts,
        citation_report=report,
    )
    assert p1_prompt.count("## Citation Check Report (advisory)") == 1
