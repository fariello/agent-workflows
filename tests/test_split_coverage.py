"""Behavioral tests for `agent_workflows.split_coverage` (IPD 60tay-niz17).

Exercises `original_obligations`, `parse_split_coverage_table`, and `check_obligation_map`
against real plan Markdown texts and `v2` open-question dicts shaped as
`open_questions.unified_open_questions` returns them.
"""

from __future__ import annotations

import pytest

from agent_workflows import split_coverage

pytestmark = pytest.mark.core


def _plan_md(
    *,
    e_items: list[tuple[str, str]],
    deferred_block: str = "- None.",
    oq_block: str = "- None.",
) -> str:
    e_lines: list[str] = []
    v_lines: list[str] = []
    for idx, (eid, desc) in enumerate(e_items, start=1):
        e_lines.extend(
            [
                f"- [ ] {eid} {desc}",
                "  - Depends on: none",
                f"  - Expected outcome: {desc}",
                "  - Execution state: pending",
                "",
            ]
        )
        v_lines.extend(
            [
                f"- [ ] V-{idx:02d} validates {eid}",
                "  - Required evidence: paste pytest output.",
                "  - Observed evidence:",
                "  - Result: pending",
                "",
            ]
        )
    return "\n".join(
        [
            "---",
            "id: orig01",
            "status: to-review",
            "---",
            "# IPD: Original plan",
            "",
            "## Goal",
            "",
            "Implement the requested capabilities cleanly.",
            "",
            "## Detailed Implementation Checklist (TODO)",
            "",
            *e_lines,
            "## Deferred / out of scope (with reason)",
            "",
            deferred_block,
            "",
            "## Open questions",
            "",
            oq_block,
            "",
            "## Validation and cross-check (verify before reporting done)",
            "",
            *v_lines,
        ]
    )


def _orch_md(coverage_section: str | None) -> str:
    parts = [
        "---",
        "id: norc01",
        "status: to-review",
        "---",
        "# IPD: Replacement orchestrator",
        "",
        "## Cross-IPD validation",
        "",
        "- Each child validates its own slice.",
        "",
    ]
    if coverage_section is not None:
        parts.extend([coverage_section, ""])
    parts.extend(
        [
            "## Deferred / out of scope (with reason)",
            "",
            "- None.",
            "",
        ]
    )
    return "\n".join(parts)


def _table(rows: list[tuple[str, str, str, str]]) -> str:
    lines = [
        f"## {split_coverage.H_SPLIT_COVERAGE}",
        "",
        "| Original | Disposition | Carrier | Replacement item |",
        "|---|---|---|---|",
    ]
    for orig, disp, carrier, repl in rows:
        lines.append(f"| {orig} | {disp} | {carrier} | {repl} |")
    return "\n".join(lines)


def test_check_obligation_map_covered_passes() -> None:
    orig_text = _plan_md(
        e_items=[
            ("E-01", "Build import pipeline."),
            ("E-02", "Build export command."),
        ]
    )
    child1 = _plan_md(e_items=[("E-01", "Build import pipeline.")])
    child2 = _plan_md(
        e_items=[
            ("E-01", "Implement export formatter."),
            ("E-02", "Wire export CLI command."),
        ]
    )
    orch_text = _orch_md(
        _table(
            [
                ("`E-01`", "`covered`", "`chl001`", "`E-01`"),
                ("`E-02`", "covered", "chl002", "`E-01`, `E-02`"),
            ]
        )
    )
    obs = split_coverage.original_obligations(orig_text)
    assert [o.key for o in obs] == ["E-01", "E-02"]
    assert all(o.kind == "execution" for o in obs)

    res = split_coverage.check_obligation_map(
        "orig01", obs, orch_text, {"chl001": child1, "chl002": child2}
    )
    assert res.ok, res.errors
    assert res.errors == ()
    assert res.mapping == (
        ("E-01", "covered", "chl001", "E-01"),
        ("E-02", "covered", "chl002", "E-01, E-02"),
    )


def test_check_obligation_map_omitted_execution_item_fails() -> None:
    # Reproduces findings 78vew-rik42: original includes an export feature (E-02)
    # that the replacement Set silently drops from its coverage map.
    orig_text = _plan_md(
        e_items=[
            ("E-01", "Implement core query engine."),
            ("E-02", "Implement CSV and JSON export feature."),
        ]
    )
    child1 = _plan_md(e_items=[("E-01", "Implement core query engine.")])
    orch_text = _orch_md(_table([("E-01", "covered", "chl001", "E-01")]))

    obs = split_coverage.original_obligations(orig_text)
    res = split_coverage.check_obligation_map(
        "orig01", obs, orch_text, {"chl001": child1}
    )
    assert not res.ok
    assert any("E-02" in err and "missing" in err for err in res.errors), res.errors
    assert res.mapping == (("E-01", "covered", "chl001", "E-01"),)


def test_check_obligation_map_non_child_carrier_fails() -> None:
    orig_text = _plan_md(e_items=[("E-01", "Implement core helper.")])
    child1 = _plan_md(e_items=[("E-01", "Implement core helper.")])
    # Uses the orchestrator id6 (norc01) instead of a child id6.
    orch_text = _orch_md(_table([("E-01", "covered", "norc01", "E-01")]))

    obs = split_coverage.original_obligations(orig_text)
    res = split_coverage.check_obligation_map(
        "orig01", obs, orch_text, {"chl001": child1}
    )
    assert not res.ok
    assert any("E-01" in err and "norc01" in err for err in res.errors), res.errors


def test_check_obligation_map_absent_child_e_id_fails() -> None:
    orig_text = _plan_md(e_items=[("E-01", "Implement core helper.")])
    child1 = _plan_md(e_items=[("E-01", "Implement core helper.")])
    orch_text = _orch_md(_table([("E-01", "covered", "chl001", "E-01, E-09")]))

    obs = split_coverage.original_obligations(orig_text)
    res = split_coverage.check_obligation_map(
        "orig01", obs, orch_text, {"chl001": child1}
    )
    assert not res.ok
    assert any("E-09" in err and "chl001" in err for err in res.errors), res.errors


def test_check_obligation_map_deferred_execution_item_fails() -> None:
    orig_text = _plan_md(
        e_items=[
            ("E-01", "Implement core helper."),
            ("E-02", "Implement export feature."),
        ]
    )
    child1 = _plan_md(e_items=[("E-01", "Implement core helper.")])
    orch_text = _orch_md(
        _table(
            [
                ("E-01", "covered", "chl001", "E-01"),
                ("E-02", "deferred", "89xag-dey90", "-"),
            ]
        )
    )

    obs = split_coverage.original_obligations(orig_text)
    res = split_coverage.check_obligation_map(
        "orig01", obs, orch_text, {"chl001": child1}
    )
    assert not res.ok
    assert any(
        "E-02" in err
        and "automatic split may not move planned work out of the Set" in err
        for err in res.errors
    ), res.errors


def test_check_obligation_map_declined_and_dropped_dispositions_fail() -> None:
    orig_text = _plan_md(
        e_items=[
            ("E-01", "Implement core helper."),
            ("E-02", "Implement audit export."),
            ("E-03", "Implement CLI summary."),
        ]
    )
    child1 = _plan_md(e_items=[("E-01", "Implement core helper.")])
    orch_text = _orch_md(
        _table(
            [
                ("E-01", "covered", "chl001", "E-01"),
                ("E-02", "declined", "-", "-"),
                ("E-03", "dropped", "-", "-"),
            ]
        )
    )

    obs = split_coverage.original_obligations(orig_text)
    res = split_coverage.check_obligation_map(
        "orig01", obs, orch_text, {"chl001": child1}
    )
    assert not res.ok
    assert any(
        "E-02" in err and "scope reduction needs a human" in err for err in res.errors
    ), res.errors
    assert any(
        "E-03" in err and "scope reduction needs a human" in err for err in res.errors
    ), res.errors


def test_check_obligation_map_original_deferred_same_and_different_carrier() -> None:
    orig_text = _plan_md(
        e_items=[("E-01", "Implement core helper.")],
        deferred_block=(
            "- Manual recovery flow is handled separately.\n"
            "  - Carrier: 89xag-dey90, bkl002"
        ),
    )
    child1 = _plan_md(e_items=[("E-01", "Implement core helper.")])
    obs = split_coverage.original_obligations(orig_text)
    assert [o.key for o in obs] == ["E-01", "deferred row 1"]
    assert obs[1].kind == "deferred"
    assert obs[1].carrier == "89xag-dey90, bkl002"

    # Same carrier set (order-insensitive) passes.
    orch_same = _orch_md(
        _table(
            [
                ("E-01", "covered", "chl001", "E-01"),
                ("deferred row 1", "deferred", "bkl002, 89xag-dey90", "-"),
            ]
        )
    )
    res_same = split_coverage.check_obligation_map(
        "orig01", obs, orch_same, {"chl001": child1}
    )
    assert res_same.ok, res_same.errors

    # Re-homing to a different carrier id6 fails.
    orch_diff = _orch_md(
        _table(
            [
                ("E-01", "covered", "chl001", "E-01"),
                ("deferred row 1", "deferred", "bkl999", "-"),
            ]
        )
    )
    res_diff = split_coverage.check_obligation_map(
        "orig01", obs, orch_diff, {"chl001": child1}
    )
    assert not res_diff.ok
    assert any(
        "deferred row 1" in err and "bkl999" in err for err in res_diff.errors
    ), res_diff.errors


def test_check_obligation_map_declined_only_and_evidence_only_deferred_rows() -> None:
    orig_text = _plan_md(
        e_items=[("E-01", "Implement core helper.")],
        deferred_block="\n".join(
            [
                "- Out-of-repo example records are excluded.",
                "  - Carrier-Declined: belongs to another repository.",
                "- Legacy migration already shipped.",
                "  - Carrier-Evidence: .aw/records/plans/executed/20261201-old-01-old001-done.ipd.md",
            ]
        ),
    )
    child1 = _plan_md(e_items=[("E-01", "Implement core helper.")])
    obs = split_coverage.original_obligations(orig_text)
    assert [o.key for o in obs] == ["E-01", "deferred row 1", "deferred row 2"]
    assert obs[1].carrier == ""
    assert obs[1].carrier_declined == "belongs to another repository."
    assert obs[2].carrier == ""
    assert obs[2].carrier_evidence.endswith("old001-done.ipd.md")

    # Carrier '-' passes for declined-only and evidence-only rows.
    orch_ok = _orch_md(
        _table(
            [
                ("E-01", "covered", "chl001", "E-01"),
                ("deferred row 1", "deferred", "-", "-"),
                ("deferred row 2", "deferred", "-", "-"),
            ]
        )
    )
    res_ok = split_coverage.check_obligation_map(
        "orig01", obs, orch_ok, {"chl001": child1}
    )
    assert res_ok.ok, res_ok.errors

    # Supplying a different carrier instead of '-' fails.
    orch_bad = _orch_md(
        _table(
            [
                ("E-01", "covered", "chl001", "E-01"),
                ("deferred row 1", "deferred", "bkl001", "-"),
                ("deferred row 2", "deferred", "-", "-"),
            ]
        )
    )
    res_bad = split_coverage.check_obligation_map(
        "orig01", obs, orch_bad, {"chl001": child1}
    )
    assert not res_bad.ok
    assert any(
        "deferred row 1" in err and "'-'" in err for err in res_bad.errors
    ), res_bad.errors

    # Original deferred row with none of Carrier / Carrier-Declined / Carrier-Evidence fails.
    orig_uncarried = _plan_md(
        e_items=[("E-01", "Implement core helper.")],
        deferred_block="- Unplaced deferred work.",
    )
    obs_uncarried = split_coverage.original_obligations(orig_uncarried)
    orch_uncarried = _orch_md(
        _table(
            [
                ("E-01", "covered", "chl001", "E-01"),
                ("deferred row 1", "deferred", "-", "-"),
            ]
        )
    )
    res_uncarried = split_coverage.check_obligation_map(
        "orig01", obs_uncarried, orch_uncarried, {"chl001": child1}
    )
    assert not res_uncarried.ok
    assert any(
        "deferred row 1" in err and "human must place it" in err
        for err in res_uncarried.errors
    ), res_uncarried.errors


def test_original_obligations_legacy_open_vs_resolved_questions() -> None:
    orig_text = _plan_md(
        e_items=[("E-01", "Implement core helper.")],
        oq_block="\n".join(
            [
                "### OQ-01: Which cache format should ship?",
                "",
                "- Blocking: no",
                "- Status: open",
                "- Owner: plan author",
                "- Carrier: 89xag-dey90",
                "",
                "### OQ-02: Should old format be kept?",
                "",
                "- Blocking: no",
                "- Status: resolved",
                "- Owner: plan author",
                "- Resolution or deferral rationale: No.",
                "",
                "### OQ-03: Should retries be configurable?",
                "",
                "- Blocking: no",
                "- Status: deferred",
                "- Owner: plan author",
                "- Carrier-Declined: out of scope for v1",
            ]
        ),
    )
    obs = split_coverage.original_obligations(orig_text)
    assert [o.key for o in obs] == ["E-01", "OQ-01", "OQ-03"]
    assert obs[1].kind == "question"
    assert obs[1].carrier == "89xag-dey90"
    assert "OQ-01" in obs[1].text
    assert obs[2].kind == "question"
    assert obs[2].carrier == ""
    assert obs[2].carrier_declined == "out of scope for v1"

    child1 = _plan_md(e_items=[("E-01", "Implement core helper.")])
    orch_ok = _orch_md(
        _table(
            [
                ("E-01", "covered", "chl001", "E-01"),
                ("OQ-01", "deferred", "89xag-dey90", "-"),
                ("OQ-03", "deferred", "-", "-"),
            ]
        )
    )
    res = split_coverage.check_obligation_map(
        "orig01", obs, orch_ok, {"chl001": child1}
    )
    assert res.ok, res.errors


def test_original_obligations_v2_open_vs_resolved_questions() -> None:
    orig_text = _plan_md(e_items=[("E-01", "Implement core helper.")])
    # Dicts shaped exactly as open_questions.unified_open_questions returns for v2 questions.
    v2_oqs = [
        {
            "id": "OQ-10",
            "line": "0",
            "Blocking": "yes",
            "Status": "open",
            "Owner": "maintainer",
            "Resolution or deferral rationale": "",
            "Finding": "",
            "Carrier": "89xag-dey90",
            "Carrier-Evidence": "",
            "Carrier-Declined": "",
            "heading": "Decide retention window for audit logs",
            "format": "v2",
            "source_path": ".aw/records/meta/orig01.jsonl",
        },
        {
            "id": "OQ-11",
            "line": "0",
            "Blocking": "no",
            "Status": "resolved",
            "Owner": "maintainer",
            "Resolution or deferral rationale": "Use 30 days.",
            "Finding": "",
            "Carrier": "",
            "Carrier-Evidence": "",
            "Carrier-Declined": "",
            "heading": "Resolved log format question",
            "format": "v2",
            "source_path": ".aw/records/meta/orig01.jsonl",
        },
    ]
    obs = split_coverage.original_obligations(orig_text, open_questions=v2_oqs)
    assert [o.key for o in obs] == ["E-01", "OQ-10"]
    assert obs[1].kind == "question"
    assert obs[1].text == "Decide retention window for audit logs"
    assert obs[1].carrier == "89xag-dey90"

    child1 = _plan_md(e_items=[("E-01", "Implement core helper.")])
    orch_missing_v2 = _orch_md(_table([("E-01", "covered", "chl001", "E-01")]))
    res_fail = split_coverage.check_obligation_map(
        "orig01", obs, orch_missing_v2, {"chl001": child1}
    )
    assert not res_fail.ok
    assert any("OQ-10" in err for err in res_fail.errors), res_fail.errors

    orch_mapped_v2 = _orch_md(
        _table(
            [
                ("E-01", "covered", "chl001", "E-01"),
                ("OQ-10", "deferred", "89xag-dey90", "-"),
            ]
        )
    )
    res_ok = split_coverage.check_obligation_map(
        "orig01", obs, orch_mapped_v2, {"chl001": child1}
    )
    assert res_ok.ok, res_ok.errors


def test_check_obligation_map_missing_section_fails_for_every_obligation() -> None:
    orig_text = _plan_md(
        e_items=[
            ("E-01", "Implement parser."),
            ("E-02", "Implement verifier."),
        ],
        deferred_block="- Deferred UI polish.\n  - Carrier: 89xag-dey90",
    )
    child1 = _plan_md(
        e_items=[("E-01", "Implement parser."), ("E-02", "Implement verifier.")]
    )
    orch_no_section = _orch_md(None)

    assert split_coverage.parse_split_coverage_table(orch_no_section) == ()
    obs = split_coverage.original_obligations(orig_text)
    res = split_coverage.check_obligation_map(
        "orig01", obs, orch_no_section, {"chl001": child1}
    )
    assert not res.ok
    assert res.mapping == ()
    assert len(res.errors) == 3
    for expected_key in ("E-01", "E-02", "deferred row 1"):
        assert any(expected_key in err for err in res.errors), res.errors


def test_check_obligation_map_unknown_duplicate_and_malformed_inputs() -> None:
    orig_text = _plan_md(e_items=[("E-01", "Implement core helper.")])
    child1 = _plan_md(e_items=[("E-01", "Implement core helper.")])
    orch_text = _orch_md(
        _table(
            [
                ("E-01", "covered", "chl001", "E-01"),
                ("E-01", "covered", "chl001", "E-01"),
                ("E-99", "covered", "chl001", "E-01"),
            ]
        )
    )
    obs = split_coverage.original_obligations(orig_text)
    res = split_coverage.check_obligation_map(
        "orig01", obs, orch_text, {"chl001": child1}
    )
    assert not res.ok
    assert any("E-01" in err and "2 rows" in err for err in res.errors), res.errors
    assert any("E-99" in err and "unknown" in err for err in res.errors), res.errors

    # Malformed table rows never raise.
    malformed_orch = _orch_md(
        "## Split coverage\n\n"
        "| Original | Disposition | Carrier | Replacement item |\n"
        "|---|---|---|---|\n"
        "| E-01 |\n"
    )
    res_mal = split_coverage.check_obligation_map(
        "orig01", obs, malformed_orch, {"chl001": child1}
    )
    assert not res_mal.ok
    assert len(res_mal.mapping) == 1
