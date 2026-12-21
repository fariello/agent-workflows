"""Behavioral tests for V-item Required evidence rules in rendered runner prompts (IPD 41cas-tex81 E-05).

Renders the execute, in-run verifier, and audit prompts across all four host label sets
(`OC_HOST_LABELS`, `AGY_HOST_LABELS`, `KIRO_HOST_LABELS`, `CODEX_HOST_LABELS`) and verifies
that the required-evidence rule and verifier correction rule are embedded as specified
while preserving the existing `aw suite` guidance and spec `88xer-zeq68` R-14 verbatim
requirement 2-to-4 parity between in-run and audit verifier renderings.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_workflows import runner_shared

pytestmark = pytest.mark.core

_ALL_HOST_LABELS = (
    ("oc", runner_shared.OC_HOST_LABELS),
    ("agy", runner_shared.AGY_HOST_LABELS),
    ("kiro", runner_shared.KIRO_HOST_LABELS),
    ("codex", runner_shared.CODEX_HOST_LABELS),
)

_REQUIRED_EVIDENCE_ANCHORS = (
    "Required evidence",
    "Result: failed",
    "Result: blocked",
    "AW_CORE_BUDGET_ENFORCE",
)


def _render_prompts_for_host(
    tmp_path: Path, labels: runner_shared.HostLabels
) -> tuple[str, str, str]:
    run_dir = tmp_path / f"run-{labels.id}"
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    (run_dir / "prompts").mkdir(parents=True, exist_ok=True)
    plan_path = tmp_path / "plan.ipd.md"
    if not plan_path.exists():
        plan_path.write_text("# Plan\n", encoding="utf-8")

    item = {
        "position": 1,
        "id6": "41cas-tex81",
        "setid": "quickproof",
        "status": "in-progress",
        "configured_file": "plan.ipd.md",
        "attempts": [],
    }
    state = {
        "run_id": "run-prompttest",
        "repo": str(tmp_path),
        "options": {"self_finalize": True},
    }

    exec_prompt = runner_shared.build_prompt(
        item,
        state,
        run_dir,
        plan_path,
        recovery=False,
        lane_root=tmp_path,
        labels=labels,
    )
    verify_prompt = runner_shared.build_verifier_prompt(
        item,
        state,
        run_dir,
        plan_path,
        labels=labels,
        audit=False,
    )
    audit_prompt = runner_shared.build_verifier_prompt(
        item,
        state,
        run_dir,
        plan_path,
        labels=labels,
        audit=True,
        diff_basis="HEAD~1..HEAD",
    )
    return exec_prompt, verify_prompt, audit_prompt


@pytest.mark.parametrize("host_name,labels", _ALL_HOST_LABELS)
def test_rendered_prompts_embed_required_evidence_rules(
    tmp_path: Path,
    host_name: str,
    labels: runner_shared.HostLabels,
) -> None:
    """All four hosts embed points (a)-(c) in execute/verify/audit prompts and point (d) in verify/audit only."""
    rule = runner_shared.V_ITEM_REQUIRED_EVIDENCE_RULE
    verifier_rule = runner_shared.VERIFIER_REQUIRED_EVIDENCE_RULE
    assert rule.strip(), "V_ITEM_REQUIRED_EVIDENCE_RULE must not be empty"
    assert verifier_rule.strip(), "VERIFIER_REQUIRED_EVIDENCE_RULE must not be empty"
    assert all(
        ord(c) <= 127 for c in rule
    ), "V_ITEM_REQUIRED_EVIDENCE_RULE must be ASCII"
    assert all(
        ord(c) <= 127 for c in verifier_rule
    ), "VERIFIER_REQUIRED_EVIDENCE_RULE must be ASCII"

    exec_prompt, verify_prompt, audit_prompt = _render_prompts_for_host(
        tmp_path, labels
    )

    for surface, prompt in (
        ("execute", exec_prompt),
        ("verify", verify_prompt),
        ("audit", audit_prompt),
    ):
        assert (
            rule in prompt
        ), f"{host_name} {surface} prompt missing required-evidence rule"
        for anchor in _REQUIRED_EVIDENCE_ANCHORS:
            assert (
                anchor in prompt
            ), f"{host_name} {surface} prompt missing required anchor {anchor!r}"
        assert "aw suite" in prompt, f"{host_name} {surface} prompt missing 'aw suite'"
        assert (
            "python3 -m pytest <test_file>" in prompt
        ), f"{host_name} {surface} prompt missing narrowed pytest guidance"

    assert (
        verifier_rule not in exec_prompt
    ), f"{host_name} execute prompt must not embed verifier-only correction rule"

    for surface, prompt in (("verify", verify_prompt), ("audit", audit_prompt)):
        assert (
            verifier_rule in prompt
        ), f"{host_name} {surface} prompt missing verifier correction rule"
        assert (
            "CORRECTION_REQUIRED" in prompt
        ), f"{host_name} {surface} prompt missing 'CORRECTION_REQUIRED' anchor"

    start_marker = "2. **Evidence Table (E-* and V-*)**:"
    end_marker = "\n\n5. **Write "
    verify_block = verify_prompt[
        verify_prompt.index(start_marker) : verify_prompt.index(
            end_marker, verify_prompt.index(start_marker)
        )
    ]
    audit_block = audit_prompt[
        audit_prompt.index(start_marker) : audit_prompt.index(
            end_marker, audit_prompt.index(start_marker)
        )
    ]
    assert (
        verify_block == audit_block
    ), f"{host_name} requirement 2-to-4 block diverged between in-run verify and audit prompts"
    assert rule in verify_block
    assert verifier_rule in verify_block
