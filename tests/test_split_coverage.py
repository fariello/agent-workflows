"""Behavioral tests for `agent_workflows.split_coverage` (IPD 60tay-niz17).

Exercises `original_obligations`, `parse_split_coverage_table`, and `check_obligation_map`
against real plan Markdown texts and `v2` open-question dicts shaped as
`open_questions.unified_open_questions` returns them.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from agent_workflows import runner_shared, split_coverage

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


# --------------------------------------------------------------------------------------
# IPD 80wip-kot49: judge excerpt, prompt, reply classification, evidence, and runner turn
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    (
        "case_name",
        "reply",
        "transport_ok",
        "expected_answer",
        "expected_quotes",
        "expected_discarded",
    ),
    [
        (
            "preserves_alone",
            "SPLIT: PRESERVES ORIGINAL",
            True,
            "covered",
            (),
            0,
        ),
        (
            "preserves_with_extra_line",
            "SPLIT: PRESERVES ORIGINAL\nEverything looks fine.",
            True,
            "unknown",
            (),
            0,
        ),
        (
            "drops_with_original_quote",
            "SPLIT: DROPS OBLIGATIONS\nQUOTE: Implement CSV and JSON export with deterministic column order.",
            True,
            "uncovered",
            ("Implement CSV and JSON export with deterministic column order.",),
            0,
        ),
        (
            "drops_with_mixed_valid_and_discarded_quotes",
            (
                "SPLIT: DROPS OBLIGATIONS\n"
                "QUOTE: Implement CSV and JSON export with deterministic column order.\n"
                "QUOTE: This quote appears only in the replacement child plan."
            ),
            True,
            "uncovered",
            ("Implement CSV and JSON export with deterministic column order.",),
            1,
        ),
        (
            "drops_with_replacement_only_quote",
            "SPLIT: DROPS OBLIGATIONS\nQUOTE: This quote appears only in the replacement child plan.",
            True,
            "unknown",
            (),
            1,
        ),
        (
            "drops_with_only_absent_quotes",
            "SPLIT: DROPS OBLIGATIONS\nQUOTE: fabricated line absent from original\nQUOTE: another invented line",
            True,
            "unknown",
            (),
            2,
        ),
        (
            "drops_with_non_quote_line",
            "SPLIT: DROPS OBLIGATIONS\nQUOTE: Implement CSV and JSON export with deterministic column order.\nExtra commentary",
            True,
            "unknown",
            (),
            0,
        ),
        (
            "drops_with_no_quotes",
            "SPLIT: DROPS OBLIGATIONS",
            True,
            "unknown",
            (),
            0,
        ),
        (
            "both_sentinels_anywhere",
            "SPLIT: PRESERVES ORIGINAL\nSPLIT: DROPS OBLIGATIONS\nQUOTE: Implement CSV and JSON export with deterministic column order.",
            True,
            "unknown",
            (),
            0,
        ),
        (
            "empty_reply",
            "   \n\t  ",
            True,
            "could-not-ask",
            (),
            0,
        ),
        (
            "transport_failed",
            "SPLIT: PRESERVES ORIGINAL",
            False,
            "could-not-ask",
            (),
            0,
        ),
    ],
)
def test_classify_split_judge_reply_table(
    case_name: str,
    reply: str,
    transport_ok: bool,
    expected_answer: str,
    expected_quotes: tuple[str, ...],
    expected_discarded: int,
) -> None:
    orig_text = _plan_md(
        e_items=[
            ("E-01", "Implement CSV and JSON export with deterministic column order."),
        ]
    )
    child_text = _plan_md(
        e_items=[
            ("E-01", "This quote appears only in the replacement child plan."),
        ]
    )
    orch_text = _orch_md(_table([("E-01", "covered", "chl001", "E-01")]))
    excerpt = split_coverage.split_judge_excerpt(
        "orig01", orig_text, orch_text, {"chl001": child_text}
    )
    assert excerpt is not None
    # Verify the replacement-only text is in excerpt.text but NOT in excerpt.original_part.
    assert "This quote appears only in the replacement child plan." in excerpt.text
    assert (
        "This quote appears only in the replacement child plan."
        not in excerpt.original_part
    )

    ans = split_coverage.classify_split_judge_reply(
        reply, original_part=excerpt.original_part, transport_ok=transport_ok
    )
    assert ans.answer == expected_answer, case_name
    assert ans.quotes == expected_quotes, case_name
    assert ans.discarded == expected_discarded, case_name


def test_split_judge_excerpt_contents_substeps_v2_oqs_and_size_bounds() -> None:
    orig_text = "\n".join(
        [
            "---",
            "id: orig01",
            "status: to-review",
            "---",
            "# IPD: Original plan",
            "",
            "## Goal",
            "",
            "Preserve every mandatory export constraint.",
            "",
            "## Detailed Implementation Checklist (TODO)",
            "",
            "- [ ] E-01 Build export pipeline with two steps.",
            "  1. Emit deterministic CSV rows sorted by id.",
            "  2. Emit JSON lines with strict UTF-8 encoding.",
            "  - Depends on: none",
            "  - Expected outcome: both formats match schema.",
            "  - Execution state: pending",
            "",
            "## Deferred / out of scope (with reason)",
            "",
            "- Defer XML export to backlog.",
            "  - Carrier: 89xag-dey90",
            "",
            "## Open questions",
            "",
            "- None.",
            "",
            "## Validation and cross-check (verify before reporting done)",
            "",
            "- [ ] V-01 validates E-01",
            "  - Required evidence: paste pytest output.",
            "  - Observed evidence:",
            "  - Result: pending",
        ]
    )
    v2_oqs = [
        {
            "id": "OQ-42",
            "line": "0",
            "Blocking": "yes",
            "Status": "open",
            "Owner": "maintainer",
            "Resolution or deferral rationale": "",
            "Finding": "",
            "Carrier": "89xag-dey90",
            "Carrier-Evidence": "",
            "Carrier-Declined": "",
            "heading": "Decide retention window for metadata-log v2 question",
            "format": "v2",
            "source_path": ".aw/records/meta/orig01.jsonl",
        },
        {
            "id": "OQ-43",
            "line": "0",
            "Blocking": "no",
            "Status": "resolved",
            "Owner": "maintainer",
            "Resolution or deferral rationale": "Resolved already.",
            "Finding": "",
            "Carrier": "",
            "Carrier-Evidence": "",
            "Carrier-Declined": "",
            "heading": "Already resolved v2 question",
            "format": "v2",
            "source_path": ".aw/records/meta/orig01.jsonl",
        },
    ]
    child1 = _plan_md(e_items=[("E-01", "Emit deterministic CSV rows sorted by id.")])
    child2 = _plan_md(e_items=[("E-01", "Emit JSON lines with strict UTF-8 encoding.")])
    orch_text = _orch_md(
        _table(
            [
                ("E-01", "covered", "chl001", "E-01"),
                ("deferred row 1", "deferred", "89xag-dey90", "-"),
                ("OQ-42", "deferred", "89xag-dey90", "-"),
            ]
        )
    )

    excerpt = split_coverage.split_judge_excerpt(
        "orig01",
        orig_text,
        orch_text,
        {"chl001": child1, "chl002": child2},
        open_questions=v2_oqs,
    )
    assert excerpt is not None
    assert "ORIGINAL PLAN orig01" in excerpt.original_part
    assert "Preserve every mandatory export constraint." in excerpt.original_part
    assert "Emit deterministic CSV rows sorted by id." in excerpt.original_part
    assert "Emit JSON lines with strict UTF-8 encoding." in excerpt.original_part
    assert "Defer XML export to backlog." in excerpt.original_part
    assert "OQ-42" in excerpt.original_part
    assert (
        "Decide retention window for metadata-log v2 question" in excerpt.original_part
    )
    assert "OQ-43" not in excerpt.original_part
    assert "SPLIT COVERAGE MAP" in excerpt.text
    assert excerpt.text.index("REPLACEMENT PLAN chl001") < excerpt.text.index(
        "REPLACEMENT PLAN chl002"
    )

    # render_split_judge_prompt accepts both SplitJudgeExcerpt and str.
    prompt_from_obj = split_coverage.render_split_judge_prompt(excerpt)
    prompt_from_str = split_coverage.render_split_judge_prompt(excerpt.text)
    assert prompt_from_obj == prompt_from_str
    assert split_coverage.SPLIT_JUDGE_SENTINEL_PRESERVES in prompt_from_obj
    assert split_coverage.SPLIT_JUDGE_SENTINEL_DROPS in prompt_from_obj

    # Exceeding character limit (> 100,000 ASCII chars) returns None.
    oversized_chars = _plan_md(e_items=[("E-01", "a" * 100_050)])
    assert (
        split_coverage.split_judge_excerpt(
            "orig01", oversized_chars, orch_text, {"chl001": child1}
        )
        is None
    )

    # Below 100,000 characters but exceeding 100,000 UTF-8 bytes returns None.
    # 40,000 3-byte UTF-8 characters = 120,000 bytes while len(text) < 50,000 chars.
    multibyte_body = _plan_md(e_items=[("E-01", "\u6f22" * 40_000)])
    assert len(multibyte_body) < split_coverage.SPLIT_JUDGE_EXCERPT_MAX_CHARS
    assert (
        len(multibyte_body.encode("utf-8"))
        > split_coverage.SPLIT_JUDGE_EXCERPT_MAX_BYTES
    )
    assert (
        split_coverage.split_judge_excerpt(
            "orig01", multibyte_body, orch_text, {"chl001": child1}
        )
        is None
    )


def test_split_coverage_evidence_permits_retirement_and_to_dict() -> None:
    orig_text = _plan_md(e_items=[("E-01", "Implement core helper.")])
    digest = split_coverage.original_digest(orig_text)

    covered = split_coverage.SplitCoverageEvidence(
        answer="covered",
        original_id6="orig01",
        original_digest=digest,
        host="oc",
        detail="SPLIT: PRESERVES ORIGINAL",
        quotes=(),
        mapping=(("E-01", "covered", "chl001", "E-01"),),
    )
    assert covered.permits_retirement(orig_text) == (True, "ok")
    assert covered.permits_retirement(orig_text, expected_original_id6="ORIG01") == (
        True,
        "ok",
    )

    serialized = covered.to_dict()
    assert serialized["quotes"] == []
    assert serialized["mapping"] == [["E-01", "covered", "chl001", "E-01"]]

    # Stale after an edit to original text.
    ok_stale, reason_stale = covered.permits_retirement(
        orig_text + "\nAdded constraint.\n", expected_original_id6="orig01"
    )
    assert not ok_stale
    assert "stale" in reason_stale

    # Mismatched expected_original_id6.
    ok_id, reason_id = covered.permits_retirement(
        orig_text, expected_original_id6="other1"
    )
    assert not ok_id
    assert "other1" in reason_id

    # Non-covered answers all refuse even with matching digest and id6.
    for bad_answer in ("uncovered", "unknown", "could-not-ask"):
        ev = split_coverage.SplitCoverageEvidence(
            answer=bad_answer,
            original_id6="orig01",
            original_digest=digest,
            host="oc",
            detail=f"detail for {bad_answer}",
        )
        ok_bad, reason_bad = ev.permits_retirement(
            orig_text, expected_original_id6="orig01"
        )
        assert not ok_bad, bad_answer
        assert bad_answer in reason_bad, bad_answer


def test_judge_split_coverage_injected_runner_covered_timeout_unknown_and_kiro(
    tmp_path: Path,
) -> None:
    orig_text = _plan_md(e_items=[("E-01", "Implement core helper.")])
    child_text = _plan_md(e_items=[("E-01", "Implement core helper.")])
    orch_text = _orch_md(_table([("E-01", "covered", "chl001", "E-01")]))
    mapping = (("E-01", "covered", "chl001", "E-01"),)

    # 1. Covered reply on oc (JSON stream format) and agy (stream-json format).
    for host_name, canned_stdout in (
        (
            "oc",
            json.dumps({"type": "text", "part": {"text": "SPLIT: PRESERVES ORIGINAL"}})
            + "\n",
        ),
        (
            "agy",
            json.dumps({"step_update": {"text": "SPLIT: PRESERVES ORIGINAL"}}) + "\n",
        ),
    ):
        calls: list[list[str]] = []

        def _covered_runner(
            argv: list[str], cwd: str, timeout: float, _out: str = canned_stdout
        ) -> tuple[int, str, str]:
            calls.append(argv)
            return 0, _out, ""

        ev = runner_shared.judge_split_coverage(
            {"options": {"retry_budget": 2}},
            original_id6="orig01",
            original_text=orig_text,
            orchestrator_text=orch_text,
            child_texts_by_id6={"chl001": child_text},
            mapping=mapping,
            host=host_name,
            repo=tmp_path,
            original_open_questions=[],
            runner=_covered_runner,
        )
        assert ev.answer == "covered", host_name
        assert ev.host == host_name
        assert ev.original_digest == split_coverage.original_digest(orig_text)
        assert len(calls) == 1, host_name

    # 2. Timeout on every attempt retries exactly 1 + retry_budget times.
    timeout_calls = {"n": 0}

    def _timeout_runner(
        argv: list[str], cwd: str, timeout: float
    ) -> tuple[int, str, str]:
        timeout_calls["n"] += 1
        raise subprocess.TimeoutExpired(argv, timeout)

    ev_timeout = runner_shared.judge_split_coverage(
        {"options": {"retry_budget": 2}},
        original_id6="orig01",
        original_text=orig_text,
        orchestrator_text=orch_text,
        child_texts_by_id6={"chl001": child_text},
        mapping=mapping,
        host="oc",
        repo=tmp_path,
        original_open_questions=[],
        runner=_timeout_runner,
    )
    assert ev_timeout.answer == "could-not-ask"
    assert timeout_calls["n"] == 3  # 1 + retry_budget(2)

    # 3. Unknown reply is asked exactly once (not retried even when retry_budget > 0).
    unknown_calls = {"n": 0}

    def _unknown_runner(
        argv: list[str], cwd: str, timeout: float
    ) -> tuple[int, str, str]:
        unknown_calls["n"] += 1
        return (
            0,
            json.dumps({"type": "text", "part": {"text": "Maybe covered, not sure."}})
            + "\n",
            "",
        )

    ev_unknown = runner_shared.judge_split_coverage(
        {"options": {"retry_budget": 2}},
        original_id6="orig01",
        original_text=orig_text,
        orchestrator_text=orch_text,
        child_texts_by_id6={"chl001": child_text},
        mapping=mapping,
        host="oc",
        repo=tmp_path,
        original_open_questions=[],
        runner=_unknown_runner,
    )
    assert ev_unknown.answer == "unknown"
    assert unknown_calls["n"] == 1

    # 4. Unsupported host `kiro` returns could-not-ask and NEVER calls runner.
    kiro_calls = {"n": 0}

    def _kiro_runner(argv: list[str], cwd: str, timeout: float) -> tuple[int, str, str]:
        kiro_calls["n"] += 1
        return 0, "SPLIT: PRESERVES ORIGINAL", ""

    ev_kiro = runner_shared.judge_split_coverage(
        {"options": {"retry_budget": 2}},
        original_id6="orig01",
        original_text=orig_text,
        orchestrator_text=orch_text,
        child_texts_by_id6={"chl001": child_text},
        mapping=mapping,
        host="kiro",
        repo=tmp_path,
        original_open_questions=[],
        runner=_kiro_runner,
    )
    assert ev_kiro.answer == "could-not-ask"
    assert "no session-free judge turn is defined for host kiro" in ev_kiro.detail
    assert kiro_calls["n"] == 0
