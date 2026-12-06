"""Tests for V-item evidence durability and verbatim-copy parity rules (IPD 53cex-hoh78, set 54zaq-mov82; IPD 36rig-sif22, set 23yir-nuw94; IPD 37jet-wir99, set 49yos-yep87).

The long-form review-rubric.md carries a byte-identical verbatim copy of the
re-derivation convention bullet from plan-review.md.

Exemption from source-text-pin prohibition:
This module reads WORKFLOW BODIES and a SPEC, the artifacts under change, and no
agent_workflows/* source, so it sits inside GUIDING_PRINCIPLES P16's stated narrow
exception ("Content verification is permissible only where the text or file itself is
the artifact under test") and outside its "No production source inspection" prohibition
(whose enumerated targets are all agent_workflows/*.py). Follows the precedent of
tests/test_plan_review_feasibility_rule.py.

This module owns the Section 5.4 surface in the spec ipd-structure-and-linting (established
by 53cex-hoh78 alongside the durability amendment). Sibling module
tests/test_v_item_demonstration_reachability.py owns the rule's presence across the two
workflow review bodies. Pinning by surface keeps one test module per file-under-contract.
"""

from __future__ import annotations

from pathlib import Path
import unittest

from tests import support

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".aw" / "system" / "workflows"
R2_EXECUTABILITY_FILE = WORKFLOWS_DIR / "plan-review" / "steps" / "r2-executability.md"
REVIEW_RUBRIC_FILE = WORKFLOWS_DIR / "plan-review-long" / "review-rubric.md"
SPEC_FILE = (
    REPO_ROOT
    / ".aw"
    / "records"
    / "specs"
    / "implemented"
    / "20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md"
)

R2_EXECUTABILITY_REL = ".aw/system/workflows/plan-review/steps/r2-executability.md"
REVIEW_RUBRIC_REL = ".aw/system/workflows/plan-review-long/review-rubric.md"
SPEC_REL = ".aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md"

# Semantic anchors for spec Section 5.4 reachability rule:
SPEC_SECTION_5_4_REACHABILITY_ANCHORS = [
    "runtime-demonstration reachability",
    "name the code path",
    "UNDER-SCOPE",
    "convention enforced during review, not by tooling",
]
LINTER_BOUNDARY_SENTENCE = (
    "The linter checks presence and state consistency. It MUST NOT claim that"
    " evidence is authentic, relevant, or sufficient."
)

# Semantic anchors for the single-file presence-and-narrowing rule:
SINGLE_FILE_ANCHORS = [
    "Live-artifact success criteria vs. stable code facts (re-derivation convention):",
    "ARTIFACTS OF TEST ORGANIZATION",
    "neither may serve as a V-item's bar",
    "behaviour pinned plus the mechanism that pins it",
    "re-derivation at execution time",
    "schema keys, enum members",
    "orchestrator counting its own declared children",
    "Review is the only enforcement surface",
]


class TestVItemEvidenceDurability(unittest.TestCase):
    def test_single_file_plan_review_evidence_durability(self) -> None:
        """Assert r2-executability.md narrows the exemption and requires behaviour plus mechanism."""
        content = R2_EXECUTABILITY_FILE.read_text(encoding="utf-8")
        section_g = support.section(content, "### G. Plan executability", "## ")

        # Locate the re-derivation convention bullet
        bullet_prefix = "- **Live-artifact success criteria vs. stable code facts (re-derivation convention):**"
        bullet_text = support.section(
            section_g, bullet_prefix, "\n- **", anchored=False
        )

        # 1. Assert semantic anchors are present
        for anchor in SINGLE_FILE_ANCHORS:
            self.assertIn(
                anchor,
                bullet_text,
                f"Anchor '{anchor}' not found in re-derivation bullet of {R2_EXECUTABILITY_REL}",
            )

        # 2. Assert narrowing: test assertions is no longer exempt
        self.assertNotIn(
            "test assertions",
            bullet_text,
            f"'test assertions' must not appear in re-derivation bullet of {R2_EXECUTABILITY_REL}",
        )

        # 3. Assert narrowing: a collected test count is not exempt
        self.assertNotIn(
            "collected test count is exempt",
            bullet_text.lower(),
            f"Exemption re-widened in {R2_EXECUTABILITY_REL}: a collected test count must not be exempt",
        )
        self.assertNotIn(
            "collected test count are exempt",
            bullet_text.lower(),
            f"Exemption re-widened in {R2_EXECUTABILITY_REL}: collected test counts must not be exempt",
        )

    def test_long_form_plan_review_evidence_durability_parity(self) -> None:
        """Assert review-rubric.md carries a byte-identical verbatim copy of the r2-executability.md bullet."""
        content_long = REVIEW_RUBRIC_FILE.read_text(encoding="utf-8")
        section_a = support.section(content_long, "## A. Plan completeness", "## ")

        content_single = R2_EXECUTABILITY_FILE.read_text(encoding="utf-8")
        section_g = support.section(content_single, "### G. Plan executability", "## ")

        bullet_prefix = "- **Live-artifact success criteria vs. stable code facts (re-derivation convention):**"
        bullet_long = support.section(
            section_a, bullet_prefix, "\n- **", anchored=False
        )
        bullet_single = support.section(
            section_g, bullet_prefix, "\n- **", anchored=False
        )

        # 1. Assert byte-identical verbatim copy between long-form and step-file
        self.assertEqual(
            bullet_long,
            bullet_single,
            f"{REVIEW_RUBRIC_REL} bullet must be a byte-identical verbatim copy of {R2_EXECUTABILITY_REL}",
        )

        # 2. Assert semantic anchors are present in the long-form copy
        for anchor in SINGLE_FILE_ANCHORS:
            self.assertIn(
                anchor,
                bullet_long,
                f"Anchor '{anchor}' not found in long-form bullet of {REVIEW_RUBRIC_REL}",
            )

    def test_spec_section_5_4_evidence_reachability(self) -> None:
        """Assert spec Section 5.4 carries reachability rule and preserves linter boundary.

        This test lives in this module rather than tests/test_v_item_demonstration_reachability.py
        because that module owns the rule's presence across the two workflow review bodies,
        while this module owns the Section 5.4 spec surface (established by 53cex-hoh78).
        Pinning by surface keeps one test module per file-under-contract.
        """
        content = SPEC_FILE.read_text(encoding="utf-8")

        start_heading = "### 5.4 Evidence requirements"
        start_idx = content.find(start_heading)
        self.assertNotEqual(
            start_idx,
            -1,
            f"Missing heading '{start_heading}' in {SPEC_REL}",
        )

        end_heading = "### 5.5 "
        end_idx = content.find(end_heading, start_idx + len(start_heading))
        self.assertNotEqual(
            end_idx,
            -1,
            f"Missing heading '{end_heading}' in {SPEC_REL}",
        )

        section_5_4 = content[start_idx:end_idx]

        for anchor in SPEC_SECTION_5_4_REACHABILITY_ANCHORS:
            self.assertIn(
                anchor,
                section_5_4,
                f"Anchor '{anchor}' not found in Section 5.4 of {SPEC_REL}",
            )

        self.assertIn(
            LINTER_BOUNDARY_SENTENCE,
            section_5_4,
            f"Linter boundary sentence not found in Section 5.4 of {SPEC_REL}",
        )
