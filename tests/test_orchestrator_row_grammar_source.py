"""Tests for orchestrator row grammar derivation, sensitivity, and AC-2 conformance.

Covers specification 94van-duw76 Open Question 1 (OQ-01, IPD 24tuf-yin75) and
Acceptance Criterion 2 (AC-2, IPD 86pij-qen91) through observable behavior:
1. Conformance across all recognized statuses and checkbox states, asserting all
   three parsed fields (child_id6, status, depends_on) for legacy and canonical IDs.
2. The sensitivity proof (binding limb 2a and perturbation limb 2b).
3. Anchor enforcement: hand-mangled variants (trailing prose, over-indented rows)
   refused with ORCH_ROW_NOT_TYPED.
4. Refusal message contains the canonical row form.
5. AC-2 refusal reasons (ORCH_ROW_CHILD_UNKNOWN, ORCH_ROW_STATUS_UNKNOWN,
   ORCH_ROW_NO_DEPENDS) with parsed fields, diagnostic detail, and R7 refusal text.
6. IPD-S407 lint_text integration across all blocking checkpoints and zero
   IPD-S407 diagnostics for a conforming row.
"""

from __future__ import annotations

import re
import tempfile
from collections.abc import Sequence
from pathlib import Path

import pytest

from agent_workflows import artifact_meta
from agent_workflows import ipd_lint as lint
from agent_workflows import ipd_schema as S
from tests.record_builder import RecordBuilder


def _build_orchestrator_body(
    action_row: str,
    *,
    depends_on: str | None = "none",
    child_ids: Sequence[str] = ("c0ch01",),
    extra_rows: Sequence[str] = (),
) -> str:
    """Render an orchestrator body with configurable child table and checklist rows."""
    table_rows = "\n".join(
        f"| {idx:02d} | `{cid}` | 20261001-testset-{idx:02d}-{cid}-child.ipd.md | child task {idx} | none |"
        for idx, cid in enumerate(child_ids, start=1)
    )
    if depends_on is None:
        first_item = action_row
    elif depends_on == "":
        first_item = f"{action_row}\n  - Depends on:"
    else:
        first_item = f"{action_row}\n  - Depends on: {depends_on}"

    checklist = "\n\n".join([first_item, *extra_rows])
    return (
        "## Child IPDs, sequence, and dependencies\n\n"
        "| Order | Id | File | What it does | Depends on |\n"
        "|---|---|---|---|---|\n"
        f"{table_rows}\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        f"{checklist}"
    )


def _check_orchestrator_row_conformance(
    action_row: str,
    *,
    depends_on: str | None = "none",
    child_ids: Sequence[str] = ("c0ch01",),
    extra_rows: Sequence[str] = (),
) -> lint.OrchestratorRowResult:
    """Build a minimal valid log-format orchestrator IPD containing the given action row and run conformance."""
    body = _build_orchestrator_body(
        action_row,
        depends_on=depends_on,
        child_ids=child_ids,
        extra_rows=extra_rows,
    )
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        path = RecordBuilder(repo).plan(
            id6="orc001",
            title="Test orchestrator doc",
            plan_role="orchestrator",
            order=0,
            set="testset",
            body=body,
        )
        assert isinstance(path, Path)
        text = path.read_text(encoding="utf-8")
        st = artifact_meta.read(
            "orc001", project_context=artifact_meta.legacy_context(repo)
        )
        return lint.orchestrator_row_conformance(
            text, doc=lint.parse(text, state=st, path=path)
        )


def _lint_orchestrator_row(
    action_row: str,
    *,
    checkpoint: str = "review-finalize",
    depends_on: str | None = "none",
    child_ids: Sequence[str] = ("c0ch01",),
    extra_rows: Sequence[str] = (),
) -> lint.LintResult:
    """Build the same minimal log-format orchestrator IPD and run lint_text at checkpoint."""
    body = _build_orchestrator_body(
        action_row,
        depends_on=depends_on,
        child_ids=child_ids,
        extra_rows=extra_rows,
    )
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        path = RecordBuilder(repo).plan(
            id6="orc001",
            title="Test orchestrator doc",
            plan_role="orchestrator",
            order=0,
            set="testset",
            body=body,
        )
        assert isinstance(path, Path)
        text = path.read_text(encoding="utf-8")
        st = artifact_meta.read(
            "orc001", project_context=artifact_meta.legacy_context(repo)
        )
        return lint.lint_text(
            text,
            checkpoint=checkpoint,
            directory="pending",
            state=st,
            path=path,
        )


def test_01_all_statuses_and_checkbox_states_conform():
    """Behavior 1: derived pattern and canonical describe rows conforming under orchestrator_row_conformance."""
    for status in S.RECOGNIZED_STATUS:
        for ticked in (False, True):
            row = lint.render_orchestrator_row(
                ident="E-01",
                child_id6="c0ch01",
                status=status,
                ticked=ticked,
            )
            res = _check_orchestrator_row_conformance(row)
            assert res.conforming, f"Expected conforming for status={status}, ticked={ticked}: {res.findings}"
            assert len(res.rows) == 1
            r = res.rows[0]
            assert r.conforming
            assert r.ident == "E-01"
            assert r.child_id6 == "c0ch01"
            assert r.status == status
            assert r.depends_on == "none"


def test_02a_sensitivity_binding_limb():
    """Limb 2a: _ORCH_ROW_RE.pattern and ORCH_ROW_CANONICAL equal the module derivations from the shipped datum."""
    expected_pattern = lint.orch_row_pattern(lint.ORCH_ROW_GRAMMAR)
    expected_canonical = lint.orch_row_canonical(lint.ORCH_ROW_GRAMMAR)

    assert lint._ORCH_ROW_RE.pattern == expected_pattern
    assert lint.ORCH_ROW_CANONICAL == expected_canonical


def test_02b_sensitivity_perturbation_limb():
    """Limb 2b: derivation functions consume the tokens and move together under perturbation."""
    shipped_pattern = lint.orch_row_pattern(lint.ORCH_ROW_GRAMMAR)
    shipped_canonical = lint.orch_row_canonical(lint.ORCH_ROW_GRAMMAR)

    # Perturb one token: ' CONFIRM ' -> ' VERIFY '
    perturbed_tokens = list(lint.ORCH_ROW_GRAMMAR)
    perturbed_tokens[2] = lint.OrchestratorRowToken(" VERIFY ", " VERIFY ")
    perturbed_tuple = tuple(perturbed_tokens)

    perturbed_pattern = lint.orch_row_pattern(perturbed_tuple)
    perturbed_canonical = lint.orch_row_canonical(perturbed_tuple)

    # Both outputs changed under perturbation
    assert perturbed_pattern != shipped_pattern
    assert perturbed_canonical != shipped_canonical
    assert " VERIFY " in perturbed_pattern
    assert " VERIFY " in perturbed_canonical
    assert " CONFIRM " not in perturbed_pattern
    assert " CONFIRM " not in perturbed_canonical

    # The perturbed pattern accepts the perturbed rendered row
    perturbed_row = lint.render_orchestrator_row(
        ident="E-01",
        child_id6="c0ch01",
        status="executed",
        tokens=perturbed_tuple,
    )
    assert " VERIFY " in perturbed_row
    assert re.compile(perturbed_pattern).match(perturbed_row) is not None

    # The shipped pattern rejects the perturbed row
    assert lint._ORCH_ROW_RE.match(perturbed_row) is None


def test_03_anchor_enforcement_and_refusal_reason():
    """Behavior 3: conforming row accepted while mangled variants are refused with ORCH_ROW_NOT_TYPED."""
    conforming_row = lint.render_orchestrator_row(
        ident="E-01",
        child_id6="c0ch01",
        status="executed",
    )
    res_ok = _check_orchestrator_row_conformance(conforming_row)
    assert res_ok.conforming

    # Trailing prose after status is refused with ORCH_ROW_NOT_TYPED (pins '$' anchor)
    mangled_trailing = conforming_row + " and then run tests"
    res_trailing = _check_orchestrator_row_conformance(mangled_trailing)
    assert not res_trailing.conforming
    assert len(res_trailing.findings) == 1
    assert res_trailing.findings[0].reason == lint.ORCH_ROW_NOT_TYPED

    # Over-indented row or leading prose is refused by pattern (pins '^' anchor)
    over_indented = "  " + conforming_row
    assert lint._ORCH_ROW_RE.match(over_indented) is None
    assert lint._ORCH_ROW_RE.match(mangled_trailing) is None


def test_04_refusal_message_contains_canonical():
    """Behavior 4: refusal message for a non-conforming row contains the canonical row format."""
    mangled_row = "- [ ] E-01 invalid non-typed row"
    res = _check_orchestrator_row_conformance(mangled_row)
    assert not res.conforming
    assert len(res.findings) == 1
    finding = res.findings[0]
    assert finding.reason == lint.ORCH_ROW_NOT_TYPED
    assert lint.ORCH_ROW_CANONICAL in finding.message


def test_05_conforming_rows_yield_three_parsed_fields():
    """AC-2 conforming rows: legacy 6-char and canonical 10-char IDs yield (child_id6, status, depends_on)."""
    row1 = lint.render_orchestrator_row(
        ident="E-01",
        child_id6="c0ch01",
        status="executed",
    )
    row2 = lint.render_orchestrator_row(
        ident="E-02",
        child_id6="12bab-def34",
        status="executed",
    )
    res = _check_orchestrator_row_conformance(
        row1,
        depends_on="none",
        child_ids=("c0ch01", "12bab-def34"),
        extra_rows=(f"{row2}\n  - Depends on: E-01",),
    )
    assert res.applies is True
    assert res.conforming is True
    assert res.findings == ()
    assert [(r.child_id6, r.status, r.depends_on) for r in res.rows] == [
        ("c0ch01", "executed", "none"),
        ("12bab-def34", "executed", "E-01"),
    ]


@pytest.mark.parametrize("unknown_id", ["zzz999", "99zaz-zaz99"])
def test_06_unknown_child_refused_with_reason_and_message(unknown_id: str):
    """AC-2 unknown child: absent legacy or canonical ID refused with ORCH_ROW_CHILD_UNKNOWN and R7 text."""
    row = lint.render_orchestrator_row(
        ident="E-01",
        child_id6=unknown_id,
        status="executed",
    )
    res = _check_orchestrator_row_conformance(row, child_ids=("c0ch01",))
    assert res.applies is True
    assert res.conforming is False
    assert len(res.findings) == 1
    finding = res.findings[0]
    assert finding.reason == lint.ORCH_ROW_CHILD_UNKNOWN
    assert (finding.child_id6, finding.status, finding.depends_on) == (
        unknown_id,
        "executed",
        "none",
    )
    assert lint.ORCH_ROW_CHILD_UNKNOWN in finding.message
    assert unknown_id in finding.message
    assert "c0ch01" in finding.message
    assert lint.ORCH_ROW_CANONICAL in finding.message
    assert lint.ORCH_ROW_INVARIANT in finding.message
    assert lint.ORCH_ROW_NO_DELETION in finding.message
    assert lint.ORCH_ROW_REMEDIES in finding.message


@pytest.mark.parametrize("bogus_status", ["finished", "done", "Executed"])
def test_07_unknown_status_refused_with_reason_and_vocabulary(bogus_status: str):
    """AC-2 unknown status: unrecognized status token refused with ORCH_ROW_STATUS_UNKNOWN and vocabulary."""
    row = lint.render_orchestrator_row(
        ident="E-01",
        child_id6="c0ch01",
        status=bogus_status,
    )
    res = _check_orchestrator_row_conformance(row)
    assert res.applies is True
    assert res.conforming is False
    assert len(res.findings) == 1
    finding = res.findings[0]
    assert finding.reason == lint.ORCH_ROW_STATUS_UNKNOWN
    assert (finding.child_id6, finding.status, finding.depends_on) == (
        "c0ch01",
        bogus_status,
        "none",
    )
    assert lint.ORCH_ROW_STATUS_UNKNOWN in finding.message
    assert bogus_status in finding.message
    for recognized in sorted(S.RECOGNIZED_STATUS):
        assert recognized in finding.message
    assert lint.ORCH_ROW_CANONICAL in finding.message
    assert lint.ORCH_ROW_INVARIANT in finding.message
    assert lint.ORCH_ROW_NO_DELETION in finding.message
    assert lint.ORCH_ROW_REMEDIES in finding.message


@pytest.mark.parametrize("depends_on", [None, ""])
def test_08_missing_depends_on_refused_with_reason_and_message(
    depends_on: str | None,
):
    """AC-2 missing Depends on edge: omitted or blank Depends on refused with ORCH_ROW_NO_DEPENDS."""
    row = lint.render_orchestrator_row(
        ident="E-01",
        child_id6="c0ch01",
        status="executed",
    )
    res = _check_orchestrator_row_conformance(row, depends_on=depends_on)
    assert res.applies is True
    assert res.conforming is False
    assert len(res.findings) == 1
    finding = res.findings[0]
    assert finding.reason == lint.ORCH_ROW_NO_DEPENDS
    assert (finding.child_id6, finding.status, finding.depends_on) == (
        "c0ch01",
        "executed",
        "",
    )
    assert lint.ORCH_ROW_NO_DEPENDS in finding.message
    assert "- Depends on:" in finding.message
    assert "- Depends on: none" in finding.message
    assert lint.ORCH_ROW_CANONICAL in finding.message
    assert lint.ORCH_ROW_INVARIANT in finding.message
    assert lint.ORCH_ROW_NO_DELETION in finding.message
    assert lint.ORCH_ROW_REMEDIES in finding.message


@pytest.mark.parametrize(
    ("case_name", "child_id6", "status", "depends_on", "expected_reason"),
    [
        ("unknown-child", "zzz999", "executed", "none", lint.ORCH_ROW_CHILD_UNKNOWN),
        ("unknown-status", "c0ch01", "finished", "none", lint.ORCH_ROW_STATUS_UNKNOWN),
        ("missing-depends", "c0ch01", "executed", None, lint.ORCH_ROW_NO_DEPENDS),
    ],
    ids=["unknown-child", "unknown-status", "missing-depends"],
)
@pytest.mark.parametrize(
    "checkpoint",
    ["review-finalize", "pre-execution", "pre-transition"],
)
def test_09_lint_text_reports_ipd_s407_for_each_ac2_refusal_reason(
    case_name: str,
    child_id6: str,
    status: str,
    depends_on: str | None,
    expected_reason: str,
    checkpoint: str,
):
    """AC-2 lint wiring: lint_text surfaces IPD-S407 with DISPOSITION_ERROR at every blocking checkpoint."""
    row = lint.render_orchestrator_row(
        ident="E-01",
        child_id6=child_id6,
        status=status,
    )
    lres = _lint_orchestrator_row(
        row,
        checkpoint=checkpoint,
        depends_on=depends_on,
        child_ids=("c0ch01",),
    )
    assert (
        lres.disposition == S.DISPOSITION_ERROR
    ), f"Expected DISPOSITION_ERROR for {case_name} at {checkpoint}"
    s407 = [d for d in lres.diagnostics if d.code == lint.C_ORCH_ROW]
    assert (
        len(s407) >= 1
    ), f"Expected {lint.C_ORCH_ROW} diagnostic for {case_name} at {checkpoint}"
    assert any(
        expected_reason in d.message and lint.ORCH_ROW_CANONICAL in d.message
        for d in s407
    ), f"Expected {expected_reason!r} and canonical form in {s407!r}"


def test_10_lint_text_conforming_row_emits_no_ipd_s407():
    """Falsifiability check: a conforming row at review-finalize emits zero IPD-S407 diagnostics."""
    row = lint.render_orchestrator_row(
        ident="E-01",
        child_id6="c0ch01",
        status="executed",
    )
    lres = _lint_orchestrator_row(
        row,
        checkpoint="review-finalize",
        depends_on="none",
        child_ids=("c0ch01",),
    )
    s407 = [d for d in lres.diagnostics if d.code == lint.C_ORCH_ROW]
    assert s407 == []
