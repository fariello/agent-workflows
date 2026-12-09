"""Behavioral unit tests for `artifact_meta.has_loose_field` and `plan_readiness.readiness_field_present`.

Covers IPD 52mav-der63 (backlog 38hon-mig98):
- Public loose bullet-field presence queries in `agent_workflows.artifact_meta.has_loose_field`.
- Parity with `agent_workflows.plan_readiness.readiness_field_present` across strict, loose,
  empty, out-of-vocabulary, BOM-prefixed, CRLF, titleless, fenced, body-quoted, YAML-only,
  and control-character-smuggled inputs.
- End-to-end corrupt-readiness refusal behavior across `is_plan_review_approved`,
  `approval_refusals`, and `recheck_conditions` on an unlogged legacy plan carrying a loose
  malformed `-Readiness: bogus` bullet.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_workflows import artifact_meta, plan_readiness

pytestmark = pytest.mark.core


_READINESS_POSITIVE_CASES = [
    (
        "strict_valid_value",
        "# IPD: Example\n\n- Id: ab12cd\n- Readiness: go-pending-approval\n\n## Goal\nBody.\n",
    ),
    (
        "strict_out_of_vocab_value",
        "# IPD: Example\n\n- Id: ab12cd\n- Readiness: bogus\n\n## Goal\nBody.\n",
    ),
    (
        "strict_empty_value",
        "# IPD: Example\n\n- Id: ab12cd\n- Readiness:\n\n## Goal\nBody.\n",
    ),
    (
        "strict_multi_word_value",
        "# IPD: Example\n\n- Id: ab12cd\n- Readiness: go pending review\n\n## Goal\nBody.\n",
    ),
    (
        "loose_no_space",
        "# IPD: Example\n\n- Id: ab12cd\n-Readiness: bogus\n\n## Goal\nBody.\n",
    ),
    (
        "loose_double_space",
        "# IPD: Example\n\n- Id: ab12cd\n-  Readiness: bogus\n\n## Goal\nBody.\n",
    ),
    (
        "loose_tab",
        "# IPD: Example\n\n- Id: ab12cd\n-\tReadiness: bogus\n\n## Goal\nBody.\n",
    ),
    (
        "bom_direct_bullet",
        "\ufeff- Readiness: bogus\n\n## Goal\nBody.\n",
    ),
    (
        "bom_with_title_and_loose_bullet",
        "\ufeff# Plan\n\n-Readiness: bogus\n\n## Goal\nBody.\n",
    ),
    (
        "crlf_line_endings",
        "# Plan\r\n\r\n- Id: ab12cd\r\n-Readiness: bogus\r\n\r\n## Goal\r\nBody.\r\n",
    ),
    (
        "titleless_backlog_header",
        "- Id: bk1234\n- Status: open\n- Readiness: bogus\n\n## Context\nDetails.\n",
    ),
]

_READINESS_NEGATIVE_CASES = [
    ("empty_text", ""),
    (
        "absent_field",
        "# IPD: Example\n\n- Id: ab12cd\n- Status: reviewed\n\n## Goal\nBody.\n",
    ),
    (
        "wrong_case_lowercase",
        "# IPD: Example\n\n- Id: ab12cd\n- readiness: bogus\n\n## Goal\nBody.\n",
    ),
    (
        "wrong_case_uppercase",
        "# IPD: Example\n\n- Id: ab12cd\n- READINESS: bogus\n\n## Goal\nBody.\n",
    ),
    (
        "quoted_after_first_h2",
        "# IPD: Example\n\n- Id: ab12cd\n\n## Goal\n\n- Readiness: bogus\n-Readiness: bogus\n",
    ),
    (
        "inside_backtick_fence_before_h2",
        "# IPD: Example\n\n- Id: ab12cd\n\n```markdown\n- Readiness: bogus\n-Readiness: bogus\n```\n\n## Goal\nBody.\n",
    ),
    (
        "inside_tilde_fence_before_h2",
        "# IPD: Example\n\n- Id: ab12cd\n\n~~~markdown\n- Readiness: bogus\n-Readiness: bogus\n~~~\n\n## Goal\nBody.\n",
    ),
    (
        "yaml_front_matter_only",
        "---\nid: ab12cd\nstatus: reviewed\nreadiness: bogus\n---\n\n# IPD: Example\n",
    ),
    (
        "yaml_front_matter_with_bom",
        "\ufeff---\nid: ab12cd\nstatus: reviewed\nreadiness: bogus\n---\n\n# IPD: Example\n",
    ),
    (
        "yaml_front_matter_bullet_after_closing_fence",
        "---\nid: ab12cd\nstatus: reviewed\n---\n\n# IPD: Example\n\n- Readiness: bogus\n",
    ),
    (
        "yaml_front_matter_bom_bullet_after_closing_fence",
        "\ufeff---\nid: ab12cd\nstatus: reviewed\n---\n\n# IPD: Example\n\n- Readiness: bogus\n",
    ),
    (
        "smuggled_after_bare_cr",
        "# Plan\n\n- Id: abc123\r- Readiness: bogus\n\n## Goal\nBody.\n",
    ),
    (
        "smuggled_after_u2028",
        "# Plan\n\n- Id: abc123\u2028- Readiness: bogus\n\n## Goal\nBody.\n",
    ),
    (
        "smuggled_after_u2029",
        "# Plan\n\n- Id: abc123\u2029- Readiness: bogus\n\n## Goal\nBody.\n",
    ),
    (
        "smuggled_after_c1_nel",
        "# Plan\n\n- Id: abc123\x85- Readiness: bogus\n\n## Goal\nBody.\n",
    ),
]


@pytest.mark.parametrize(
    "case_name,text",
    _READINESS_POSITIVE_CASES,
    ids=[name for name, _ in _READINESS_POSITIVE_CASES],
)
def test_has_loose_field_and_readiness_present_positive(
    case_name: str, text: str
) -> None:
    """Both predicates return True on every valid strict or loose header bullet case."""
    assert artifact_meta.has_loose_field(text, "Readiness") is True, case_name
    assert plan_readiness.readiness_field_present(text) is True, case_name


@pytest.mark.parametrize(
    "case_name,text",
    _READINESS_NEGATIVE_CASES,
    ids=[name for name, _ in _READINESS_NEGATIVE_CASES],
)
def test_has_loose_field_and_readiness_present_negative(
    case_name: str, text: str
) -> None:
    """Both predicates return False on absent, wrong-case, body, fenced, YAML, and smuggled cases."""
    assert artifact_meta.has_loose_field(text, "Readiness") is False, case_name
    assert plan_readiness.readiness_field_present(text) is False, case_name


def test_has_loose_field_arbitrary_keys_and_field_edge_cases() -> None:
    """has_loose_field works for arbitrary keys, trims field whitespace, and rejects empty field names."""
    text = (
        "# Record\n\n"
        "- Id: ab12cd\n"
        "-Status: reviewed\n"
        "-  Blocks-Release: next\n"
        "-\tCustom-Field:\n\n"
        "## Body\n\n"
        "- Later-Key: value\n"
    )
    assert artifact_meta.has_loose_field(text, "Id") is True
    assert artifact_meta.has_loose_field(text, "Status") is True
    assert artifact_meta.has_loose_field(text, "Blocks-Release") is True
    assert artifact_meta.has_loose_field(text, "Custom-Field") is True
    assert artifact_meta.has_loose_field(text, "  Custom-Field \t") is True

    assert artifact_meta.has_loose_field(text, "Later-Key") is False
    assert artifact_meta.has_loose_field(text, "custom-field") is False
    assert artifact_meta.has_loose_field(text, "") is False
    assert artifact_meta.has_loose_field(text, "   ") is False
    assert artifact_meta.has_loose_field(text, "\t\n") is False
    assert artifact_meta.has_loose_field("", "Id") is False


def test_unlogged_legacy_plan_with_loose_corrupt_readiness_is_refused_end_to_end(
    tmp_path: Path,
) -> None:
    """An unlogged legacy plan with `-Readiness: bogus` is refused across all three readiness gates."""
    plans_dir = tmp_path / ".aw" / "records" / "plans" / "pending"
    plans_dir.mkdir(parents=True)

    common_body = (
        "## Workflow history\n\n"
        "- 2026-12-09 /plan-review (reviewer/model): APPROVE WITH REVISIONS APPLIED; ready.\n\n"
        "## Goal\n\n"
        "Verify corrupt loose readiness refusal.\n\n"
        "## Open questions\n\n"
        "None.\n"
    )

    corrupt_plan = plans_dir / "20261209-demo-01-ab12cd-corrupt-readiness.ipd.md"
    corrupt_plan.write_text(
        "# IPD: Corrupt readiness\n\n"
        "- Id: ab12cd\n"
        "- Status: reviewed\n"
        "-Readiness: bogus\n\n" + common_body,
        encoding="utf-8",
    )

    # Confirm no companion metadata log exists so the inline readiness_field_present path runs.
    assert not (tmp_path / ".aw" / "records" / "meta" / "ab12cd.jsonl").exists()

    assert plan_readiness.is_plan_review_approved(corrupt_plan) is False

    refusals = plan_readiness.approval_refusals(tmp_path, corrupt_plan)
    assert any("CORRUPT" in r and "Readiness" in r for r in refusals), refusals

    recheck = plan_readiness.recheck_conditions(tmp_path, corrupt_plan)
    assert recheck.may_write is False
    assert recheck.readiness is None
    assert recheck.readiness_present is True
    assert any(
        "Readiness" in r or "readiness" in r for r in recheck.refusals
    ), recheck.refusals

    # Control: removing the corrupt loose bullet allows the approving review fallback to clear.
    clean_plan = plans_dir / "20261209-demo-02-ef34gh-absent-readiness.ipd.md"
    clean_plan.write_text(
        "# IPD: Absent readiness\n\n"
        "- Id: ef34gh\n"
        "- Status: reviewed\n\n" + common_body,
        encoding="utf-8",
    )
    assert plan_readiness.is_plan_review_approved(clean_plan) is True
    assert plan_readiness.approval_refusals(tmp_path, clean_plan) == []
