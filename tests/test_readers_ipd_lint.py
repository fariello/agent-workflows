"""Behavioral pinning tests for ipd_lint metadata and history readers (IPD 29yeh-naf93 E-01).

Pins observable verdicts of `agent_workflows.ipd_lint` on a `tmp_path` fixture repository
before moving `ipd_lint` metadata and history reads onto `artifact_meta`: one conforming
and one refused fixture each for `IPD-S405`, `IPD-M107`, `IPD-M112`, `IPD-M113`, and
`IPD-M105`. Calls real `ipd_lint.lint_file` and `ipd_lint.lint_text` functions and never
reads production source.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
import json
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import artifact_meta as _meta
from agent_workflows import ipd_lint as L
from agent_workflows import ipd_schema as S
from agent_workflows import plans as P
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _plan_body(
    *,
    e_checked: bool = False,
    e_state: str = "pending",
    v_checked: bool = False,
    v_evidence: str = "",
    v_result: str = "pending",
) -> str:
    e_mark = "x" if e_checked else " "
    v_mark = "x" if v_checked else " "
    v_obs = f" {v_evidence}" if v_evidence else ""
    return (
        "## Goal\n\nPin linter verdicts.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "Execution-state rule: mark performed only after doing it.\n\n"
        "### Task group 1: pin\n\n"
        f"- [{e_mark}] E-01 perform sample step.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: sample outcome exists.\n"
        f"  - Execution state: {e_state}\n\n"
        "## Project conventions discovered (Step 0)\n\n- x\n\n"
        "## Findings\n\n- x\n\n"
        "## Proposed changes (ordered, validatable)\n\n- x\n\n"
        "## Deferred / out of scope (with reason)\n\n- x\n\n"
        "## Scope check\n\n- x\n\n"
        "## Required tests / validation\n\n- x\n\n"
        "## Spec / documentation sync\n\n- x\n\n"
        "## Open questions\n\n"
        "### OQ-01: sample question\n\n"
        "- Blocking: no\n"
        "- Status: open\n"
        "- Owner: none\n"
        "- Resolution or deferral rationale: n/a\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "Validation-state rule: inspect evidence separately.\n\n"
        f"- [{v_mark}] V-01 validates E-01\n"
        "  - Required evidence: sample outcome verified.\n"
        f"  - Observed evidence:{v_obs}\n"
        f"  - Result: {v_result}\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n\n"
        "Gate prose."
    )


def _write_tracked_plan(
    tmp_path: Path,
    *,
    subdir: str,
    id6: str,
    slug: str,
    date: str = "2026-10-01",
    status: str = "to-review",
    readiness: str | None = None,
    approval: str | None = None,
    raw_fields: dict[str, Any] | None = None,
    history_events: Sequence[dict[str, Any]] = (),
    e_checked: bool = False,
    e_state: str = "pending",
    v_checked: bool = False,
    v_evidence: str = "",
    v_result: str = "pending",
    stamp_v2: bool = False,
) -> tuple[Path, str, _meta.State, Callable[[], list[dict[str, Any]]]]:
    repo = tmp_path / "repo"
    (repo / ".aw" / "state").mkdir(parents=True, exist_ok=True)
    if stamp_v2:
        cfg = repo / ".aw" / "config"
        cfg.mkdir(parents=True, exist_ok=True)
        (cfg / "project.json").write_text(
            json.dumps({"metadata_schema": 2}), encoding="utf-8"
        )
    eff_raw: dict[str, Any] = {
        "Concern": "pin ipd_lint metadata and history readers.",
        "Scope": "pin fixture verdicts for 29yeh-naf93.",
        "Scope-Paths": None,
        "Item-Dependencies": None,
    }
    if raw_fields:
        eff_raw.update(raw_fields)
    valid_status = status if status in P.RECOGNIZED else "executed"
    if valid_status != status:
        eff_raw["Status"] = status
    plan_path = Path(
        RecordBuilder(repo).plan(
            title=f"sample plan {id6}",
            when=date,
            plan_role="child",
            status=valid_status,
            work_kind="chore",
            priority="medium",
            set="pinset",
            order=1,
            highest_e_allocated="01",
            author="tester",
            id6=id6,
            slug=slug,
            disposition=subdir,
            readiness=readiness,
            approval=approval,
            history=list(history_events),
            body=_plan_body(
                e_checked=e_checked,
                e_state=e_state,
                v_checked=v_checked,
                v_evidence=v_evidence,
                v_result=v_result,
            ),
            raw_fields=eff_raw,
        )
    )
    text = plan_path.read_text(encoding="utf-8")
    ctx = _meta.legacy_context(repo)
    state = _meta.read(id6, project_context=ctx)

    def history_loader():
        return _meta.history(id6, project_context=ctx)

    return plan_path, text, state, history_loader


def _codes(res: L.LintResult) -> list[str]:
    return [d.code for d in res.diagnostics]


def test_ipd_s405_conforming(tmp_path: Path) -> None:
    """IPD-S405 conforming: executed plan with matching executed history passes post-transition."""
    plan_path, text, state, history_loader = _write_tracked_plan(
        tmp_path,
        subdir="executed",
        id6="s405ok",
        slug="s405-ok",
        status="approved",
        history_events=(
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "actor": {"tool": "tester", "model": "model"},
                "message": "completed sample step.",
            },
            {
                "op": "finalize",
                "changed_paths": [],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": [],
                "turns": [],
            },
        ),
        e_checked=True,
        e_state="performed",
        v_checked=True,
        v_evidence="verified sample output.",
        v_result="pass",
    )

    res_file = L.lint_file(plan_path, checkpoint="post-transition")
    res_text = L.lint_text(
        text,
        checkpoint="post-transition",
        directory="executed",
        state=state,
        _history_loader=history_loader,
    )

    assert res_file.disposition == S.DISPOSITION_CONFORMING
    assert L.C_EXEC_HISTORY not in _codes(res_file)
    assert res_text.disposition == S.DISPOSITION_CONFORMING
    assert L.C_EXEC_HISTORY not in _codes(res_text)


def test_ipd_s405_refused(tmp_path: Path) -> None:
    """IPD-S405 refused: executed plan lacking an executed history entry fails post-transition."""
    plan_path, text, state, history_loader = _write_tracked_plan(
        tmp_path,
        subdir="executed",
        id6="s405no",
        slug="s405-no",
        status="executed",
        history_events=(),
        e_checked=True,
        e_state="performed",
        v_checked=True,
        v_evidence="verified sample output.",
        v_result="pass",
    )

    res_file = L.lint_file(plan_path, checkpoint="post-transition")
    res_text = L.lint_text(
        text,
        checkpoint="post-transition",
        directory="executed",
        state=state,
        _history_loader=history_loader,
    )

    assert res_file.disposition == S.DISPOSITION_ERROR
    assert L.C_EXEC_HISTORY in _codes(res_file)
    assert res_text.disposition == S.DISPOSITION_ERROR
    assert L.C_EXEC_HISTORY in _codes(res_text)


def test_ipd_m107_conforming(tmp_path: Path) -> None:
    """IPD-M107 conforming: Readiness present with a review verdict in workflow history."""
    plan_path, text, state, history_loader = _write_tracked_plan(
        tmp_path,
        subdir="pending",
        id6="m107ok",
        slug="m107-ok",
        status="reviewed",
        readiness="go-pending-approval",
        history_events=(
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE WITH REVISIONS APPLIED",
                "readiness": "go-pending-approval",
                "observed_day": "2026-10-02",
                "reviewer": "reviewer",
                "message": "APPROVE WITH REVISIONS APPLIED.",
            },
        ),
    )

    res_file = L.lint_file(plan_path, checkpoint="author")
    res_text = L.lint_text(
        text,
        checkpoint="author",
        directory="pending",
        state=state,
        _history_loader=history_loader,
    )

    assert res_file.disposition == S.DISPOSITION_CONFORMING
    assert L.C_READINESS_UNATTESTED not in _codes(res_file)
    assert res_text.disposition == S.DISPOSITION_CONFORMING
    assert L.C_READINESS_UNATTESTED not in _codes(res_text)


def test_ipd_m107_refused(tmp_path: Path) -> None:
    """IPD-M107 refused: hand-written Readiness without any review entry in workflow history."""
    plan_path, text, state, history_loader = _write_tracked_plan(
        tmp_path,
        subdir="pending",
        id6="m107no",
        slug="m107-no",
        status="to-review",
        readiness="go-pending-approval",
        history_events=(),
    )

    res_file = L.lint_file(plan_path, checkpoint="author")
    res_text = L.lint_text(
        text,
        checkpoint="author",
        directory="pending",
        state=state,
        _history_loader=history_loader,
    )

    assert res_file.disposition == S.DISPOSITION_ERROR
    assert L.C_READINESS_UNATTESTED in _codes(res_file)
    assert res_text.disposition == S.DISPOSITION_ERROR
    assert L.C_READINESS_UNATTESTED in _codes(res_text)


def test_ipd_m112_conforming(tmp_path: Path) -> None:
    """IPD-M112 conforming: complete coverage trio attested by matching coverage history line."""
    fp = "deadbeef1234567890abcdef1234567890abcdef"
    plan_path, text, state, history_loader = _write_tracked_plan(
        tmp_path,
        subdir="pending",
        id6="m112ok",
        slug="m112-ok",
        status="to-review",
        history_events=(
            {
                "op": "coverage",
                "coverage": "pass",
                "coverage_fingerprint": fp,
                "message": f"fingerprint {fp[:12]}, model tester/model",
            },
        ),
    )

    res_file = L.lint_file(plan_path, checkpoint="author")
    res_text = L.lint_text(
        text,
        checkpoint="author",
        directory="pending",
        state=state,
        _history_loader=history_loader,
    )

    assert res_file.disposition == S.DISPOSITION_CONFORMING
    assert L.C_COVERAGE_RECORD not in _codes(res_file)
    assert res_text.disposition == S.DISPOSITION_CONFORMING
    assert L.C_COVERAGE_RECORD not in _codes(res_text)


def test_ipd_m112_refused(tmp_path: Path) -> None:
    """IPD-M112 refused: coverage trio without matching coverage line in workflow history."""
    fp = "deadbeef1234567890abcdef1234567890abcdef"
    plan_path, text, state, history_loader = _write_tracked_plan(
        tmp_path,
        subdir="pending",
        id6="m112no",
        slug="m112-no",
        status="to-review",
        raw_fields={
            "Coverage": "pass",
            "Coverage-Fingerprint": fp,
            "Coverage-Checked": "2026-10-02 by tester/model",
        },
        history_events=(),
    )

    res_file = L.lint_file(plan_path, checkpoint="author")
    res_text = L.lint_text(
        text,
        checkpoint="author",
        directory="pending",
        state=state,
        _history_loader=history_loader,
    )

    assert res_file.disposition == S.DISPOSITION_ERROR
    assert L.C_COVERAGE_RECORD in _codes(res_file)
    assert res_text.disposition == S.DISPOSITION_ERROR
    assert L.C_COVERAGE_RECORD in _codes(res_text)


def test_ipd_m113_conforming(tmp_path: Path) -> None:
    """IPD-M113 conforming: reviewed plan carrying structured Readiness passes."""
    plan_path, text, state, history_loader = _write_tracked_plan(
        tmp_path,
        subdir="pending",
        id6="m113ok",
        slug="m113-ok",
        status="reviewed",
        readiness="go-pending-approval",
        history_events=(
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "observed_day": "2026-10-02",
                "reviewer": "reviewer",
                "message": "APPROVE.",
            },
        ),
    )

    res_file = L.lint_file(plan_path, checkpoint="author")
    res_text = L.lint_text(
        text,
        checkpoint="author",
        directory="pending",
        state=state,
        _history_loader=history_loader,
    )

    assert res_file.disposition == S.DISPOSITION_CONFORMING
    assert L.C_READINESS_REQUIRED not in _codes(res_file)
    assert res_text.disposition == S.DISPOSITION_CONFORMING
    assert L.C_READINESS_REQUIRED not in _codes(res_text)


def test_ipd_m113_refused(tmp_path: Path) -> None:
    """IPD-M113 refused: reviewed plan lacking structured Readiness is refused."""
    plan_path, text, state, history_loader = _write_tracked_plan(
        tmp_path,
        subdir="pending",
        id6="m113no",
        slug="m113-no",
        status="reviewed",
        history_events=(
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "observed_day": "2026-10-02",
                "reviewer": "reviewer",
                "message": "APPROVE.",
            },
        ),
    )

    res_file = L.lint_file(plan_path, checkpoint="author")
    res_text = L.lint_text(
        text,
        checkpoint="author",
        directory="pending",
        state=state,
        _history_loader=history_loader,
    )

    assert res_file.disposition == S.DISPOSITION_ERROR
    assert L.C_READINESS_REQUIRED in _codes(res_file)
    assert res_text.disposition == S.DISPOSITION_ERROR
    assert L.C_READINESS_REQUIRED in _codes(res_text)


def test_ipd_m105_conforming(tmp_path: Path) -> None:
    """IPD-M105 conforming: post-cutover executed plan in executed/ (including multi-word EXECUTED)."""
    plan_path, text, state, history_loader = _write_tracked_plan(
        tmp_path,
        subdir="executed",
        id6="m105ok",
        slug="m105-ok",
        date="2026-10-01",
        status="approved",
        history_events=(
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "actor": {"tool": "tester", "model": "model"},
                "message": "done.",
            },
            {
                "op": "finalize",
                "changed_paths": [],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": [],
                "turns": [],
            },
        ),
    )
    res_file = L.lint_file(plan_path, checkpoint="author")
    res_text = L.lint_text(
        text,
        checkpoint="author",
        directory="executed",
        state=state,
        _history_loader=history_loader,
    )

    assert res_file.disposition == S.DISPOSITION_LEGACY
    assert L.C_META_PATH not in _codes(res_file)
    assert res_text.disposition == S.DISPOSITION_LEGACY
    assert L.C_META_PATH not in _codes(res_text)

    # Also verify D-1 normalized multi-word EXECUTED through artifact_meta log state
    multi_path, multi_text, multi_state, multi_history_loader = _write_tracked_plan(
        tmp_path,
        subdir="executed",
        id6="m105mw",
        slug="m105-mw",
        date="2026-10-01",
        status="EXECUTED (approved 2026-10-02)",
        stamp_v2=True,
    )
    res_multi_file = L.lint_file(multi_path, checkpoint="author")
    res_multi_text = L.lint_text(
        multi_text,
        checkpoint="author",
        directory="executed",
        state=multi_state,
        _history_loader=multi_history_loader,
    )
    assert res_multi_file.disposition == S.DISPOSITION_LEGACY
    assert L.C_META_PATH not in _codes(res_multi_file)
    assert res_multi_text.disposition == S.DISPOSITION_LEGACY
    assert L.C_META_PATH not in _codes(res_multi_text)


def test_ipd_m105_refused(tmp_path: Path) -> None:
    """IPD-M105 refused: post-cutover plan with pre-terminal status sitting in executed/."""
    plan_path, text, state, history_loader = _write_tracked_plan(
        tmp_path,
        subdir="executed",
        id6="m105no",
        slug="m105-no",
        date="2026-10-01",
        status="approved",
        readiness="go-pending-approval",
        approval="2026-10-01, recorded via aw ipd set: approved",
        history_events=(
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "observed_day": "2026-10-01",
                "reviewer": "reviewer",
                "message": "APPROVE.",
            },
        ),
    )

    res_file = L.lint_file(plan_path, checkpoint="author")
    res_text = L.lint_text(
        text,
        checkpoint="author",
        directory="executed",
        state=state,
        _history_loader=history_loader,
    )

    assert res_file.disposition == S.DISPOSITION_ERROR
    assert L.C_META_PATH in _codes(res_file)
    assert res_text.disposition == S.DISPOSITION_ERROR
    assert L.C_META_PATH in _codes(res_text)


def test_run_lint_reuses_single_metadata_scan_across_multiple_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """run_lint over explicit/default paths must share one artifact_meta scan, not N per file."""
    import argparse

    paths = []
    for idx in range(5):
        id6 = f"scn00{idx}"
        plan_path, _text, _state, _loader = _write_tracked_plan(
            tmp_path,
            subdir="pending",
            id6=id6,
            slug=f"scan-{idx}",
            date="2026-10-01",
            status="to-review",
        )
        paths.append(str(plan_path))

    orig_query = _meta.query
    query_calls = 0

    def _counting_query(*args, **kwargs):
        nonlocal query_calls
        query_calls += 1
        return orig_query(*args, **kwargs)

    monkeypatch.setattr(_meta, "query", _counting_query)

    args = argparse.Namespace(
        path=paths,
        phase="author",
        legacy=False,
        detail=False,
        long=False,
        citation_anchors=False,
        no_color=True,
        all=False,
        json=False,
        agent=False,
        human=True,
    )
    rc = L.run_lint(args)
    assert rc == 0
    # Must scan at most once for ipd metadata (plus at most once for set memberships),
    # never O(N) queries across 5 plans.
    assert (
        query_calls <= 2
    ), f"expected <=2 artifact_meta.query calls, got {query_calls}"
