"""Behavioral tests for AW-ITEM self-reported attribution instructions in runner prompts (41ziz-tup75 E-01 / V-01).

Covers specification ``11dih-koc76`` (G2, R-03, R-07, AC-07):
- ``build_prompt`` renders ``AW_ITEM_MARKER_INSTRUCTION`` once on first attempts and once
  (without duplication) on recovery/correction turns across all four hosts.
- ``build_verifier_prompt(audit=False)`` renders ``AW_ITEM_MARKER_INSTRUCTION`` once on both
  one-off and reusable IPD verification prompts while keeping ``_build_audit_prompt`` and
  requirement 2-to-4 parity intact.
- ``build_correction_notice`` includes ``AW_ITEM_MARKER_INSTRUCTION`` standalone (including
  ``"rendered_notice"`` packets without duplicating when already present) while skipping
  non-checklist spec/backlog production items (``action`` in ``("plan", "graduate")`` or
  ``include_aw_item=False`` via ``apply_production_correction_notice``).
- ``AW-ITEM: <id>`` lines parsed through ``turn_telemetry.AwItemTracker`` do not collide with
  final-line ``AW-REVIEW: AGAIN|DONE`` or ``AW-TIER:`` markers.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from agent_workflows import review_rereview, runner_shared, turn_telemetry

pytestmark = pytest.mark.core

_ALL_HOSTS = (
    ("oc", runner_shared.OC_HOST_LABELS),
    ("agy", runner_shared.AGY_HOST_LABELS),
    ("kiro", runner_shared.KIRO_HOST_LABELS),
    ("codex", runner_shared.CODEX_HOST_LABELS),
)


def _make_prompt_fixtures(
    tmp_path: Path, tag: str
) -> tuple[Path, Path, dict[str, Any]]:
    run_dir = tmp_path / f"run-{tag}"
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    (run_dir / "prompts").mkdir(parents=True, exist_ok=True)
    plan_path = tmp_path / f"plan-{tag}.ipd.md"
    plan_path.write_text("# IPD: Sample\n", encoding="utf-8")
    state: dict[str, Any] = {
        "run_id": f"run-{tag}",
        "repo": str(tmp_path),
        "options": {"self_finalize": True, "retry_budget": 2},
    }
    return run_dir, plan_path, state


def test_aw_item_marker_instruction_is_pure_ascii_and_complete() -> None:
    instr = runner_shared.AW_ITEM_MARKER_INSTRUCTION
    assert instr.strip()
    assert all(ord(c) <= 127 for c in instr)
    assert "AW-ITEM: <id>" in instr
    assert "fenced code blocks" in instr
    assert "E-*" in instr and "V-*" in instr
    assert "AW-REVIEW: AGAIN|DONE" in instr
    assert "AW-TIER:" in instr


@pytest.mark.parametrize("host_name,labels", _ALL_HOSTS)
def test_build_prompt_includes_aw_item_once_on_first_and_recovery_turns(
    tmp_path: Path,
    host_name: str,
    labels: runner_shared.HostLabels,
) -> None:
    run_dir, plan_path, state = _make_prompt_fixtures(tmp_path, host_name)
    instr = runner_shared.AW_ITEM_MARKER_INSTRUCTION

    item_first: dict[str, Any] = {
        "position": 1,
        "id6": "41ziz-tup75",
        "setid": "turnrecord",
        "action": "execute",
        "attempts": [],
    }
    first_prompt = runner_shared.build_prompt(
        item_first,
        state,
        run_dir,
        plan_path,
        recovery=False,
        lane_root=tmp_path,
        labels=labels,
    )
    assert first_prompt.count(instr) == 1
    assert all(ord(c) <= 127 for c in first_prompt)

    # Recovery with standard turn_correction packet -> exactly once (not duplicated).
    item_corr: dict[str, Any] = {
        "position": 1,
        "id6": "41ziz-tup75",
        "setid": "turnrecord",
        "action": "execute",
        "attempts": [
            {
                "number": 1,
                "turn_correction": {
                    "attempt": 1,
                    "of": 2,
                    "failed_predicates": ["v01_passed"],
                },
            }
        ],
    }
    corr_prompt = runner_shared.build_prompt(
        item_corr,
        state,
        run_dir,
        plan_path,
        recovery=True,
        lane_root=tmp_path,
        labels=labels,
    )
    assert "Bounded correction" in corr_prompt
    assert corr_prompt.count(instr) == 1
    assert all(ord(c) <= 127 for c in corr_prompt)

    # Recovery with rendered_notice packet -> still exactly once.
    item_rendered: dict[str, Any] = {
        "position": 1,
        "id6": "41ziz-tup75",
        "setid": "turnrecord",
        "action": "execute",
        "attempts": [
            {
                "number": 1,
                "turn_correction": {
                    "rendered_notice": "## Custom correction notice\nFix failing test."
                },
            }
        ],
    }
    rendered_prompt = runner_shared.build_prompt(
        item_rendered,
        state,
        run_dir,
        plan_path,
        recovery=True,
        lane_root=tmp_path,
        labels=labels,
    )
    assert "Custom correction notice" in rendered_prompt
    assert rendered_prompt.count(instr) == 1

    # Recovery with a non-turn_correction notice (stale receipt) -> still once in body.
    item_stale: dict[str, Any] = {
        "position": 1,
        "id6": "41ziz-tup75",
        "setid": "turnrecord",
        "action": "execute",
        "attempts": [
            {
                "number": 1,
                "finalize_refused": runner_shared.RETRYABLE_STALE_RECEIPT_SUMMARY,
            }
        ],
    }
    stale_prompt = runner_shared.build_prompt(
        item_stale,
        state,
        run_dir,
        plan_path,
        recovery=True,
        lane_root=tmp_path,
        labels=labels,
    )
    assert stale_prompt.count(instr) == 1


def test_build_correction_notice_and_production_skip() -> None:
    instr = runner_shared.AW_ITEM_MARKER_INSTRUCTION

    # Standard correction packet on execute item includes AW_ITEM_MARKER_INSTRUCTION.
    exec_item: dict[str, Any] = {
        "action": "execute",
        "attempts": [
            {
                "turn_correction": {
                    "attempt": 1,
                    "of": 2,
                    "failed_predicates": ["tests_pass"],
                }
            }
        ],
    }
    notice = runner_shared.build_correction_notice(exec_item, recovery=True)
    assert notice.count(instr) == 1
    assert runner_shared.build_correction_notice(exec_item, recovery=False) == ""

    # rendered_notice packet appends AW_ITEM_MARKER_INSTRUCTION once (and never duplicates).
    rendered_item: dict[str, Any] = {
        "action": "execute",
        "attempts": [
            {"turn_correction": {"rendered_notice": "## Correction\nRetry step."}}
        ],
    }
    rendered_notice = runner_shared.build_correction_notice(
        rendered_item, recovery=True
    )
    assert rendered_notice.startswith("## Correction\nRetry step.")
    assert rendered_notice.count(instr) == 1

    already_has_item: dict[str, Any] = {
        "action": "execute",
        "attempts": [
            {"turn_correction": {"rendered_notice": f"## Correction\n\n{instr}"}}
        ],
    }
    already_notice = runner_shared.build_correction_notice(
        already_has_item, recovery=True
    )
    assert already_notice.count(instr) == 1

    # Non-checklist spec/backlog production items skip AW_ITEM_MARKER_INSTRUCTION.
    for prod_action in ("plan", "graduate"):
        prod_item: dict[str, Any] = {
            "action": prod_action,
            "attempts": [
                {
                    "turn_correction": {
                        "attempt": 1,
                        "of": 2,
                        "failed_predicates": ["set_coverage_ok"],
                    }
                }
            ],
        }
        prod_notice = runner_shared.build_correction_notice(prod_item, recovery=True)
        assert "Bounded correction" in prod_notice
        assert instr not in prod_notice

    # apply_production_correction_notice passes include_aw_item=False even if action is absent.
    generic_item: dict[str, Any] = {
        "attempts": [
            {
                "turn_correction": {
                    "rendered_notice": "## Production retry\nFix Set coverage."
                }
            }
        ]
    }
    wrapped = runner_shared.apply_production_correction_notice(
        "Produce child plans for spec.", generic_item, recovery=True
    )
    assert "Production retry" in wrapped
    assert "Produce child plans for spec." in wrapped
    assert instr not in wrapped


@pytest.mark.parametrize("host_name,labels", _ALL_HOSTS)
def test_build_verifier_prompt_includes_aw_item_and_preserves_audit_prompt(
    tmp_path: Path,
    host_name: str,
    labels: runner_shared.HostLabels,
) -> None:
    run_dir, plan_path, state = _make_prompt_fixtures(tmp_path, f"ver-{host_name}")
    instr = runner_shared.AW_ITEM_MARKER_INSTRUCTION

    item: dict[str, Any] = {
        "position": 1,
        "id6": "41ziz-tup75",
        "setid": "turnrecord",
        "attempts": [],
    }
    verify_prompt = runner_shared.build_verifier_prompt(
        item, state, run_dir, plan_path, labels=labels, audit=False
    )
    assert verify_prompt.count(instr) == 1
    assert '"verdict":' in verify_prompt
    assert all(ord(c) <= 127 for c in verify_prompt)

    reusable_item = {**item, "initial_status": "reusable"}
    reusable_verify_prompt = runner_shared.build_verifier_prompt(
        reusable_item, state, run_dir, plan_path, labels=labels, audit=False
    )
    assert reusable_verify_prompt.count(instr) == 1
    assert '"verdict":' in reusable_verify_prompt
    assert all(ord(c) <= 127 for c in reusable_verify_prompt)

    audit_prompt = runner_shared.build_verifier_prompt(
        item,
        state,
        run_dir,
        plan_path,
        labels=labels,
        audit=True,
        diff_basis="HEAD~1..HEAD",
    )
    assert "# Independent Audit of an Already-Executed IPD" in audit_prompt
    assert '"diff_basis": "receipt|operator|none"' in audit_prompt
    assert instr not in audit_prompt


def test_aw_item_markers_do_not_collide_with_final_line_review_markers() -> None:
    part1 = "\n".join(
        [
            "Starting implementation.",
            "AW-ITEM: E-01",
            "Updated prompt templates.",
            "```markdown",
            "AW-ITEM: E-99",
            "```",
        ]
    )
    part2 = "\n".join(
        [
            "AW-ITEM: V-01",
            "Verified prompt output.",
            "AW-TIER: standard",
            "AW-REVIEW: DONE",
        ]
    )
    tracker = turn_telemetry.AwItemTracker(known_item_ids={"E-01", "V-01"})
    tracker.feed_text(part1)
    assert tracker.active_item_id == "E-01"
    tracker.feed_text(part2)
    assert tracker.active_item_id == "V-01"
    assert tracker.attribution_errors == 0
    # Final-line review marker remains cleanly parseable when AW-ITEM lines appear earlier.
    assert review_rereview.parse_rereview_marker(f"{part1}\n{part2}") == "DONE"
