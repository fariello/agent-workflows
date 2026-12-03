"""Behavioral tests pinning the readiness absence invariant.

Asserts the four properties underlying the decision not to backfill the optional
`- Readiness:` front-matter field onto pending plans:
1. Corpus partition: no tracked plan under `.aw/records/plans/` at `draft` or `to-review`
   carries a `- Readiness:` field.
2. Linter refusal: inserting `- Readiness: go-pending-approval` onto the module's synthetic
   field-absent pending plan yields a blocking IPD-M107 diagnostic.
3. Auto-approve predicate: `is_plan_review_approved` returns False both before and after
   a backfill without history, and returns True on a field-absent plan only when an approving
   review record possessing review provenance (`is_review_history_entry`) is the newest
   history record (fallback arm).
4. Recheck verb: `recheck_conditions` reports `may_write=False` refusing an absent field.

Only property 1 reads the live corpus, which is why only it carries `livecorpus`.
"""

from __future__ import annotations

from pathlib import Path
import subprocess
from typing import List, Optional

import pytest

from agent_workflows import artifact_meta as _meta
from agent_workflows import ipd_lint, plan_readiness
from tests.record_builder import RecordBuilder

REPO_ROOT = Path(__file__).resolve().parent.parent


def get_tracked_or_all_plans(plans_dir: Path) -> List[Path]:
    """Return tracked .ipd.md files under plans_dir, falling back to rglob."""
    try:
        out = subprocess.check_output(
            ["git", "ls-files", "-z", str(plans_dir)],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        files = [Path(p) for p in out.split("\0") if p.endswith(".ipd.md")]
        if files:
            resolved = []
            for f in files:
                p = f if f.is_absolute() else (REPO_ROOT / f)
                if p.exists():
                    resolved.append(p)
            if resolved:
                return sorted(resolved)
    except Exception:
        pass
    return sorted(plans_dir.rglob("*.ipd.md"))


def check_corpus_partition(plans_dir: Path) -> List[str]:
    """Scan .ipd.md files under plans_dir and return paths of draft or to-review plans carrying - Readiness:."""
    violations: List[str] = []
    plans = get_tracked_or_all_plans(plans_dir)
    for p in plans:
        text = p.read_text(encoding="utf-8")
        doc = ipd_lint.parse(text)
        status = (doc.meta_fields.get("Status") or "").strip().lower()
        if status in (
            "draft",
            "to-review",
        ) and plan_readiness.readiness_field_present(text):
            violations.append(str(p))
    return violations


_SYNTHETIC_PENDING_PLAN = RecordBuilder().plan(
    title="sample (Set x, Order 1)",
    when="2026-08-03",
    plan_role="child",
    status="to-review",
    work_kind="chore",
    priority="medium",
    set="x",
    order=1,
    highest_e_allocated="01",
    author="tester",
    id6="abc123",
    history=["- 2026-08-03 to-review (tester): created."],
    open_questions=(
        "### OQ-01: a question\n\n"
        "- Blocking: no\n"
        "- Status: open\n"
        "- Owner: none\n"
        "- Resolution or deferral rationale: n/a"
    ),
    body="""## Goal

Sample goal.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark performed only after doing it.

### Task group 1: t

- [ ] E-01 do a thing.
  - Depends on: none
  - Expected outcome: the thing exists.
  - Execution state: pending

## Project conventions discovered (Step 0)

- x

## Findings

- x

## Proposed changes (ordered, validatable)

- x

## Deferred / out of scope (with reason)

- x

## Scope check

- x

## Required tests / validation

- x

## Spec / documentation sync

- x

## Open questions

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence separately.

- [ ] V-01 validates E-01
  - Required evidence: the thing is present at path X.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Gate prose.""",
    raw_fields={"Concern": "sample.", "Scope": "sample."},
    text_only=True,
)


def get_field_absent_pending_plan_fixture() -> tuple[str, str]:
    """Return (filename, content) of a field-absent pending plan fixture."""
    return "20260803-sample-01-abc123-sample.ipd.md", _SYNTHETIC_PENDING_PLAN


@pytest.mark.livecorpus
def test_corpus_partition_pre_review_plans_lack_readiness_field():
    """Property 1: no tracked plan under .aw/records/plans/ at draft or to-review carries - Readiness:."""
    plans_dir = REPO_ROOT / ".aw" / "records" / "plans"
    assert plans_dir.is_dir(), f"Plans directory not found at {plans_dir}"
    violations = check_corpus_partition(plans_dir)
    assert not violations, (
        f"Corpus partition violation: found {len(violations)} draft/to-review plan(s) "
        f"carrying - Readiness: field: {violations}"
    )


def _build_field_absent_plan_on_disk(
    repo: Path,
    *,
    id6: str = "abc123",
    status: str = "to-review",
    readiness: Optional[str] = None,
    history: Optional[List[str]] = None,
    raw_fields: Optional[dict] = None,
) -> Path:
    eff_raw = {"Concern": "sample.", "Scope": "sample."}
    if raw_fields:
        eff_raw.update(raw_fields)
    built = RecordBuilder(repo).plan(
        title="sample (Set x, Order 1)",
        when="2026-08-03",
        plan_role="child",
        status=status,
        readiness=readiness,
        work_kind="chore",
        priority="medium",
        set="x",
        order=1,
        slug="sample",
        highest_e_allocated="01",
        author="tester",
        id6=id6,
        history=history
        if history is not None
        else ["- 2026-08-03 to-review (tester): created."],
        open_questions=(
            "### OQ-01: a question\n\n"
            "- Blocking: no\n"
            "- Status: open\n"
            "- Owner: none\n"
            "- Resolution or deferral rationale: n/a"
        ),
        body="""## Goal

Sample goal.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark performed only after doing it.

### Task group 1: t

- [ ] E-01 do a thing.
  - Depends on: none
  - Expected outcome: the thing exists.
  - Execution state: pending

## Project conventions discovered (Step 0)

- x

## Findings

- x

## Proposed changes (ordered, validatable)

- x

## Deferred / out of scope (with reason)

- x

## Scope check

- x

## Required tests / validation

- x

## Spec / documentation sync

- x

## Open questions

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence separately.

- [ ] V-01 validates E-01
  - Required evidence: the thing is present at path X.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Gate prose.""",
        raw_fields=eff_raw,
    )
    assert isinstance(built, Path)
    return built


def test_linter_refuses_backfilled_readiness_field_with_m107(tmp_path: Path):
    """Property 2: lint_file yields a blocking IPD-M107 diagnostic upon simulated backfill."""
    p_orig = _build_field_absent_plan_on_disk(tmp_path / "orig", id6="abc123")
    res_orig = ipd_lint.lint_file(p_orig, checkpoint="author")
    assert res_orig.disposition == "conforming", (
        f"Expected unmodified subject {p_orig.name} to be conforming, got {res_orig.disposition}: "
        f"{[d.code for d in res_orig.diagnostics]}"
    )
    assert not any(
        d.code == ipd_lint.C_READINESS_UNATTESTED for d in res_orig.diagnostics
    )

    p_backfilled = _build_field_absent_plan_on_disk(
        tmp_path / "backfilled",
        id6="abc124",
        raw_fields={"Readiness": "go-pending-approval"},
    )
    res_backfilled = ipd_lint.lint_file(p_backfilled, checkpoint="author")
    assert (
        res_backfilled.disposition == "error"
    ), f"Expected backfilled text to produce error disposition, got {res_backfilled.disposition}"
    m107_diags = [
        d
        for d in res_backfilled.diagnostics
        if d.code == ipd_lint.C_READINESS_UNATTESTED
    ]
    assert (
        len(m107_diags) == 1
    ), f"Expected exactly 1 IPD-M107 diagnostic, got {len(m107_diags)}: {res_backfilled.diagnostics}"
    assert "REVIEW OUTPUT but no review verdict appears" in m107_diags[0].message


def test_auto_approve_predicate_refuses_backfill_and_exercises_fallback(tmp_path: Path):
    """Property 3: is_plan_review_approved returns False before/after backfill, and True with approving review history."""
    # 1. Unmodified field-absent plan -> False
    f_orig = _build_field_absent_plan_on_disk(tmp_path / "orig", id6="abc123")
    assert plan_readiness.is_plan_review_approved(f_orig) is False

    # 2. Simulated backfill without review record in history -> False
    f_backfill = _build_field_absent_plan_on_disk(
        tmp_path / "backfill",
        id6="abc124",
        raw_fields={"Readiness": "go-pending-approval"},
    )
    assert plan_readiness.is_plan_review_approved(f_backfill) is False

    # 3. Field-absent plan with approving review record in history -> True (fallback arm)
    repo_hist = tmp_path / "hist"
    f_history = _build_field_absent_plan_on_disk(repo_hist, id6="abc125")
    _meta.append(
        "abc125",
        [
            {
                "op": "review",
                "review_kind": "gate",
                "round": 1,
                "verdict": "APPROVE WITH REVISIONS APPLIED",
                "reviewer": "reviewer",
            }
        ],
        project_context=_meta.legacy_context(repo_hist),
        actor={"tool": "reviewer"},
    )
    assert plan_readiness.is_plan_review_approved(f_history) is True


@pytest.mark.parametrize(
    "shape_name,readiness_field,history_records,expected",
    [
        (
            "to-review record containing APPROVE",
            None,
            [
                "- 2026-09-01 to-review (agent): Authored. Will be APPROVE once the maintainer looks."
            ],
            False,
        ),
        (
            "draft record containing APPROVE",
            None,
            ["- 2026-09-01 draft (author): Initial draft, looks like APPROVE."],
            False,
        ),
        (
            "record narrating predecessor approval containing APPROVE",
            None,
            [
                "- 2026-09-01 to-review (agent): Inherits approval from predecessor abc123 APPROVE."
            ],
            False,
        ),
        (
            "genuine REJECT followed by newer non-review APPROVE",
            None,
            [
                "- 2026-09-02 to-review (agent): addressed feedback, now APPROVE",
                "- 2026-09-01 /plan-review (opencode/x): REJECT - NEEDS REPLAN",
            ],
            False,
        ),
        (
            "genuine review record fallback on field-absent plan",
            None,
            [
                "- 2026-09-01 /plan-review (opencode/x): APPROVE WITH REVISIONS APPLIED; PR-001 fixed."
            ],
            True,
        ),
        (
            "field-present approvable plan with review record",
            "go-pending-approval",
            [
                "- 2026-09-01 /plan-review (opencode/x): APPROVE WITH REVISIONS APPLIED; PR-001 fixed."
            ],
            True,
        ),
    ],
    ids=[
        "to_review_approve",
        "draft_approve",
        "predecessor_narrated_approve",
        "reject_then_newer_non_review_approve",
        "genuine_review_fallback",
        "field_present_with_review",
    ],
)
def test_fallback_arm_forgery_shapes_and_surviving_fallback(
    tmp_path: Path,
    shape_name: str,
    readiness_field: Optional[str],
    history_records: List[str],
    expected: bool,
):
    """Pin the four forgery shapes as False and genuine review shapes as True under is_plan_review_approved."""
    plan_file = RecordBuilder(tmp_path).plan(
        id6="tst001",
        title="Test Plan",
        status="reviewed",
        readiness=readiness_field,
        history=history_records,
        body="## Goal\n\nTest goal.",
    )
    assert isinstance(plan_file, Path)
    actual = plan_readiness.is_plan_review_approved(plan_file)
    assert actual is expected, f"Shape '{shape_name}' expected {expected}, got {actual}"


def test_recheck_verb_refuses_field_absent_plan(tmp_path: Path):
    """Property 4: recheck_conditions reports may_write=False with an absent-field refusal."""
    # tmp_path and a temporary git repo are required because recheck_conditions takes (repo_root, plan_path).
    subject_name, orig_text = get_field_absent_pending_plan_fixture()

    subprocess.check_call(["git", "init", "-q"], cwd=tmp_path)
    pending_dir = tmp_path / ".aw" / "records" / "plans" / "pending"
    pending_dir.mkdir(parents=True)
    plan_path = pending_dir / subject_name
    plan_path.write_text(orig_text, encoding="utf-8")

    result = plan_readiness.recheck_conditions(tmp_path, plan_path)
    assert result.may_write is False
    assert result.readiness_present is False
    assert result.readiness is None
    assert any("the plan has NO `- Readiness:` field" in r for r in result.refusals)
