"""Tests for artifact_meta legacy loader (phase B source, E-11 & E-12).

Validates E-11 (-k "artifact or naming") and E-12 (-k "history or review").
"""

from __future__ import annotations

from pathlib import Path
import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import artifact_naming as naming
from tools.migrations import m0001_metadata_v2


pytestmark = pytest.mark.core


# --------------------------------------------------------------------------------------
# E-11 & V-11: Legacy loader for artifacts and naming (-k "artifact or naming")
# --------------------------------------------------------------------------------------


def test_legacy_naming_precedence_artifact(tmp_path: Path):
    """Legacy timestamp format tested first; slug starting with 6 letters is not parsed as id6."""
    records_root = tmp_path / "records"
    records_root.mkdir()
    specs_dir = records_root / "specs" / "draft"
    specs_dir.mkdir(parents=True)

    # Filename where slug starts with 6 letters 'assess'
    p = specs_dir / "20260818-1525-02-assess-workflow.spec.md"
    p.write_text(
        "# Assess Workflow\n\n- Id: spc001\n- Status: draft\n", encoding="utf-8"
    )

    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records_root)
    assert art_row["filename_date"] == "20260818"
    assert art_row["order_nn"] == 2
    assert art_row["id6"] == "spc001"
    assert art_row["type"] == "spec"


def test_legacy_attributed_naming_d177_artifact():
    """D177 prompt filename parses ace, model, and type."""
    fn = "20261024-specflow-01-65sec-cuc50-spec-generation.agy.gemini38flashhigh.prompt.md"
    attr = naming.parse_attributed(fn)
    assert attr is not None
    assert attr.date == "20261024"
    assert attr.set == "specflow"
    assert attr.nn == "01"
    assert attr.id6 == "65sec-cuc50"
    assert attr.slug == "spec-generation"
    assert attr.ace == "agy"
    assert attr.model == "gemini38flashhigh"
    assert attr.type == "prompt"


def test_legacy_load_plan_artifact(tmp_path: Path):
    """Plan bullet block parses and maps Kind to plan_role."""
    records_root = tmp_path / "records"
    plans_dir = records_root / "plans" / "pending"
    plans_dir.mkdir(parents=True)
    p = plans_dir / "20261102-test-01-pln001-slug.ipd.md"
    content = """# My Plan Title

- Id: pln001
- Status: draft
- Kind: child
- Set: test
- Order: 1
- Item-Dependencies: none
- Work-Kind: feature

## Summary
Plan body text.
"""
    p.write_text(content, encoding="utf-8")
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records_root)
    assert art_row["id6"] == "pln001"
    assert art_row["type"] == "ipd"
    assert art_row["status"] == "draft"
    assert art_row["title"] == "My Plan Title"
    assert art_row["set_id"] == "test"
    assert art_row["order_nn"] == 1


def test_legacy_load_spec_artifact(tmp_path: Path):
    """Spec bullet block parses fields."""
    records_root = tmp_path / "records"
    specs_dir = records_root / "specs" / "approved"
    specs_dir.mkdir(parents=True)
    p = specs_dir / "20261102-spc002-01-spc002-slug.spec.md"
    content = """# Spec Title

- Id: spc002
- Status: to-review
- Blocks-Release: next

## Details
"""
    p.write_text(content, encoding="utf-8")
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records_root)
    assert art_row["id6"] == "spc002"
    assert art_row["type"] == "spec"
    assert art_row["status"] == "to-review"


def test_legacy_load_backlog_artifact(tmp_path: Path):
    """Backlog bullet block maps Work-Kind to work_kind."""
    records_root = tmp_path / "records"
    b_dir = records_root / "backlog" / "open"
    b_dir.mkdir(parents=True)
    p = b_dir / "20261102-bck003-01-bck003-item.backlog.md"
    content = """# Backlog Item

- Id: bck003
- Status: open
- Work-Kind: bug
- Priority: high

## Content
"""
    p.write_text(content, encoding="utf-8")
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records_root)
    assert art_row["id6"] == "bck003"
    assert art_row["type"] == "backlog"
    assert art_row["status"] == "open"


def test_legacy_load_research_artifact(tmp_path: Path):
    """Research YAML front matter maps kind to research_kind."""
    records_root = tmp_path / "records"
    r_dir = records_root / "research" / "active"
    r_dir.mkdir(parents=True)
    p = r_dir / "20261102-res004-01-res004-topic.research.md"
    content = """---
id: res004
kind: investigation
status: active
set: metastore
order: 1
---

# Research Heading

Prose content.
"""
    p.write_text(content, encoding="utf-8")
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records_root)
    assert art_row["id6"] == "res004"
    assert art_row["type"] == "research"
    assert art_row["status"] == "active"
    assert art_row["title"] == "Research Heading"


def test_legacy_load_staged_prompt_with_comment_artifact(tmp_path: Path):
    """Staged prompt comment maps Kind to prompt_kind."""
    records_root = tmp_path / "records"
    p_dir = records_root / "prompts" / "staged"
    p_dir.mkdir(parents=True)
    p = p_dir / "20261102-prm005-01-prm005-slug.prompt.md"
    content = """<!-- aw-managed-prompt: id: prm005 | status: pending | Kind: pipeline -->
# Prompt Task

Execute prompt here.
"""
    p.write_text(content, encoding="utf-8")
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records_root)
    assert art_row["id6"] == "prm005"
    assert art_row["type"] == "prompt"
    assert art_row["status"] == "pending"
    assert art_row["title"] == "Prompt Task"
    assert art_row["fields"]["prompt_kind"] == "pipeline"


def test_legacy_load_aw_prompt_maps_kind_and_created_day(tmp_path: Path):
    """Legacy aw-prompt comment maps Kind/kind to prompt_kind and Created/created to created_day."""
    records_root = tmp_path / "records"
    p_dir = records_root / "prompts" / "pending"
    p_dir.mkdir(parents=True)

    p_title_case = p_dir / "20261119-prset-01-prm011-research.prompt.md"
    p_title_case.write_text(
        "<!-- aw-prompt: Kind: research | Id: prm011 | Set: prset | Status: pending | Created: 2026-11-19 -->\n"
        "# Research Prompt\n\nInvestigate legacy prompt metadata.\n",
        encoding="utf-8",
    )
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p_title_case, records_root)
    assert art_row["id6"] == "prm011"
    assert art_row["type"] == "prompt"
    assert art_row["fields"]["prompt_kind"] == "research"
    assert art_row["fields"]["created_day"] == "2026-11-19"
    assert art_row["created_day"] == "2026-11-19"

    p_lower_case = p_dir / "20261119-prset-02-prm012-handoff.prompt.md"
    p_lower_case.write_text(
        "<!-- aw-prompt: kind: session-handoff | id: prm012 | set: prset | status: pending | created: 2026-11-18 -->\n"
        "# Handoff Prompt\n\nContinue task.\n",
        encoding="utf-8",
    )
    art_row_lower, _ = m0001_metadata_v2.load_legacy_artifact(
        p_lower_case, records_root
    )
    assert art_row_lower["id6"] == "prm012"
    assert art_row_lower["type"] == "prompt"
    assert art_row_lower["fields"]["prompt_kind"] == "session-handoff"
    assert art_row_lower["fields"]["created_day"] == "2026-11-18"
    assert art_row_lower["created_day"] == "2026-11-18"


def test_legacy_load_non_prompt_kind_mappings_preserved(tmp_path: Path):
    """Non-prompt records retain ipd Kind->plan_role, backlog Kind->work_kind, and research kind->research_kind."""
    records_root = tmp_path / "records"

    plans_dir = records_root / "plans" / "pending"
    plans_dir.mkdir(parents=True)
    ipd_path = plans_dir / "20261119-pset-01-pln021-sample.ipd.md"
    ipd_path.write_text(
        "# IPD: Sample\n\n- Id: pln021\n- Status: draft\n- Kind: child\n- Created: 2026-11-19\n\n## Goal\nG\n",
        encoding="utf-8",
    )
    ipd_row, _ = m0001_metadata_v2.load_legacy_artifact(ipd_path, records_root)
    assert ipd_row["fields"]["plan_role"] == "child"
    assert "prompt_kind" not in ipd_row["fields"]
    assert ipd_row["created_day"] is None

    backlog_dir = records_root / "backlog" / "open"
    backlog_dir.mkdir(parents=True)
    bkl_fallback = backlog_dir / "20261119-bkl021-01-bkl021-legacy-kind.backlog.md"
    bkl_fallback.write_text(
        "- Id: bkl021\n- Status: open\n- Kind: bug\n- Priority: medium\n",
        encoding="utf-8",
    )
    bkl_fallback_row, _ = m0001_metadata_v2.load_legacy_artifact(
        bkl_fallback, records_root
    )
    assert bkl_fallback_row["fields"]["work_kind"] == "bug"
    assert bkl_fallback_row["created_day"] is None

    bkl_explicit = backlog_dir / "20261119-bkl022-01-bkl022-work-kind.backlog.md"
    bkl_explicit.write_text(
        "- Id: bkl022\n- Status: open\n- Work-Kind: feature\n- Kind: bug\n- Priority: high\n",
        encoding="utf-8",
    )
    bkl_explicit_row, _ = m0001_metadata_v2.load_legacy_artifact(
        bkl_explicit, records_root
    )
    assert bkl_explicit_row["fields"]["work_kind"] == "feature"
    assert bkl_explicit_row["created_day"] is None

    research_dir = records_root / "research" / "active"
    research_dir.mkdir(parents=True)
    res_path = research_dir / "20261119-rset-01-res021-topic.research.md"
    res_path.write_text(
        "---\nid: res021\ncreated: 20261119\nkind: investigation\nstatus: active\nset: rset\n---\n\n# Research\n",
        encoding="utf-8",
    )
    res_row, _ = m0001_metadata_v2.load_legacy_artifact(res_path, records_root)
    assert res_row["fields"]["research_kind"] == "investigation"
    assert res_row["fields"]["created"] == "20261119"
    assert res_row["created_day"] is None


def test_legacy_load_staged_prompt_without_comment_artifact(tmp_path: Path):
    """Staged prompt without comment loads correctly."""
    records_root = tmp_path / "records"
    p_dir = records_root / "prompts" / "pending"
    p_dir.mkdir(parents=True)
    p = p_dir / "20261102-test-01-prm006-slug.prompt.md"
    content = """# Bare Prompt

Do something.
"""
    p.write_text(content, encoding="utf-8")
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records_root)
    assert art_row["id6"] == "prm006"
    assert art_row["type"] == "prompt"
    assert art_row["title"] == "Bare Prompt"


def test_legacy_load_release_artifact(tmp_path: Path):
    """Release record loads correctly."""
    records_root = tmp_path / "records"
    rel_dir = records_root / "releases" / "planned"
    rel_dir.mkdir(parents=True)
    p = rel_dir / "20261102-rel007-01-rel007-v2.release.md"
    content = """# Release 2.0.0

- Id: rel007
- Status: planned

## Scope
"""
    p.write_text(content, encoding="utf-8")
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records_root)
    assert art_row["id6"] == "rel007"
    assert art_row["type"] == "release"
    assert art_row["status"] == "planned"


def test_legacy_load_walkthrough_artifact(tmp_path: Path):
    """Walkthrough loads with status None."""
    records_root = tmp_path / "records"
    w_dir = records_root / "walkthroughs"
    w_dir.mkdir(parents=True)
    p = w_dir / "20261102-wlk008-01-wlk008-feature.walkthrough.md"
    content = """# Feature Walkthrough

Narrative walkthrough.
"""
    p.write_text(content, encoding="utf-8")
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records_root)
    assert art_row["id6"] == "wlk008"
    assert art_row["type"] == "walkthrough"
    assert art_row["status"] is None


def test_legacy_unregistered_bullet_artifact(tmp_path: Path):
    """Unregistered legacy bullet does not invalidate record (OQ-02)."""
    records_root = tmp_path / "records"
    p_dir = records_root / "plans" / "pending"
    p_dir.mkdir(parents=True)
    p = p_dir / "20261102-test-01-pln009-slug.ipd.md"
    content = """# Plan With Unregistered Bullets

- Id: pln009
- Status: draft
- Note: custom maintainer note
- Origin: external review
- Custom-Header: abc

## Work
"""
    p.write_text(content, encoding="utf-8")
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records_root)
    assert art_row["valid"] == 1
    assert art_row["id6"] == "pln009"


def test_legacy_multiword_status_artifact(tmp_path: Path):
    """Multi-word status sets artifacts.status to None (OQ-03)."""
    records_root = tmp_path / "records"
    p_dir = records_root / "plans" / "pending"
    p_dir.mkdir(parents=True)
    p = p_dir / "20261102-test-01-pln010-slug.ipd.md"
    content = """# Multi Word Status

- Id: pln010
- Status: draft (waiting on spec)

## Work
"""
    p.write_text(content, encoding="utf-8")
    art_row, _ = m0001_metadata_v2.load_legacy_artifact(p, records_root)
    # Single token check: 'draft (waiting on spec)' has multiple tokens
    assert art_row["status"] is None
    assert art_row["valid"] == 1


# --------------------------------------------------------------------------------------
# E-12 & V-12: Legacy loader for history and review records (-k "history or review")
# --------------------------------------------------------------------------------------


def test_legacy_three_round_review(tmp_path: Path):
    """Three-round review file yields three reviews rows with verdict only on round 3 (K5a)."""
    records_root = tmp_path / "records"
    rev_dir = records_root / "reviews"
    rev_dir.mkdir(parents=True)
    p = rev_dir / "20261102-rev011-01-sub011-review.review.md"
    content = """# Plan Review

- Subject-Id: sub011
- Verdict: APPROVE
- Reviewer: user1
- Reviewed-At: 2026-10-24
- Readiness: go

## Round 1
Initial feedback.

## Round 2
Revisions requested.

## Round 3
Approved.
"""
    p.write_text(content, encoding="utf-8")
    rf_row, reviews = meta.load_legacy_review(p, records_root)
    assert rf_row["round_count"] == 3
    assert rf_row["subject_id6"] == "sub011"
    assert len(reviews) == 3

    # Rounds 1 and 2 have no verdict, reviewer, or observed_day
    assert reviews[0]["round"] == 1
    assert reviews[0]["verdict"] is None
    assert reviews[0]["reviewer"] is None
    assert reviews[0]["observed_day"] is None

    assert reviews[1]["round"] == 2
    assert reviews[1]["verdict"] is None
    assert reviews[1]["reviewer"] is None
    assert reviews[1]["observed_day"] is None

    # Round 3 has verdict, reviewer, and observed_day
    assert reviews[2]["round"] == 3
    assert reviews[2]["verdict"] == "APPROVE"
    assert reviews[2]["reviewer"] == "user1"
    assert reviews[2]["observed_day"] == "2026-10-24"


def test_legacy_sparse_rounds_review(tmp_path: Path):
    """Sparse review rounds [1, 3, 4] emit 3 rows with contiguous seq and K5a fields on round 4 only."""
    records_root = tmp_path / "records"
    rev_dir = records_root / "reviews"
    rev_dir.mkdir(parents=True)
    p = rev_dir / "20261119-rev012-01-sub012-sparse.review.md"
    content = """# Plan Review

- Subject-Id: sub012
- Verdict: APPROVE
- Reviewer: reviewer1
- Reviewed-At: 2026-11-19
- Readiness: go

## Round 1
Initial pass.

## Round 3
Follow-up pass.

## Round 4
Final pass.
"""
    p.write_text(content, encoding="utf-8")
    rf_row, reviews = meta.load_legacy_review(p, records_root)

    assert rf_row["round_count"] == 3
    assert [r["round"] for r in reviews] == [1, 3, 4]
    assert [r["seq"] for r in reviews] == [1, 2, 3]
    for row in reviews[:-1]:
        assert row["verdict"] is None
        assert row["reviewer"] is None
        assert row["observed_day"] is None
    assert reviews[-1]["round"] == 4
    assert reviews[-1]["verdict"] == "APPROVE"
    assert reviews[-1]["reviewer"] == "reviewer1"
    assert reviews[-1]["observed_day"] == "2026-11-19"


def test_legacy_single_high_round_review(tmp_path: Path):
    """Single high round (Round 11 only) emits 1 row without synthesizing rounds 1..10."""
    records_root = tmp_path / "records"
    rev_dir = records_root / "reviews"
    rev_dir.mkdir(parents=True)
    p = rev_dir / "20261119-rev013-01-sub013-high.review.md"
    content = """# Plan Review

- Subject-Id: sub013
- Verdict: APPROVE
- Reviewer: reviewer2
- Reviewed-At: 2026-11-19

## Round 11
Only round present.
"""
    p.write_text(content, encoding="utf-8")
    rf_row, reviews = meta.load_legacy_review(p, records_root)

    assert rf_row["round_count"] == 1
    assert [r["round"] for r in reviews] == [11]
    assert [r["seq"] for r in reviews] == [1]
    assert reviews[0]["verdict"] == "APPROVE"
    assert reviews[0]["observed_day"] == "2026-11-19"


def test_legacy_anchored_headings_and_fenced_block_exclusion_review(tmp_path: Path):
    """Unanchored round headings and headings inside fenced code blocks are ignored."""
    records_root = tmp_path / "records"
    rev_dir = records_root / "reviews"
    rev_dir.mkdir(parents=True)
    p = rev_dir / "20261119-rev014-01-sub014-anchored.review.md"
    content = (
        "# Plan Review\n\n"
        "- Subject-Id: sub014\n"
        "- Verdict: APPROVE\n"
        "- Reviewer: reviewer3\n"
        "- Reviewed-At: 2026-11-19\n\n"
        "## Round 1\n"
        "Real round 1.\n\n"
        "## Round 2 escalation\n"
        "Escalation prose, not a round heading.\n\n"
        "```markdown\n"
        "## Round 5\n"
        "Inside a fenced code block.\n"
        "```\n\n"
        "## round  3  \n"
        "Case and whitespace variant for round 3.\n\n"
        "## Round 99 notes\n"
        "Trailing notes heading, not a round heading.\n"
    )
    p.write_text(content, encoding="utf-8")
    rf_row, reviews = meta.load_legacy_review(p, records_root)

    assert rf_row["round_count"] == 2
    assert [r["round"] for r in reviews] == [1, 3]
    assert [r["seq"] for r in reviews] == [1, 2]
    assert reviews[0]["verdict"] is None
    assert reviews[1]["verdict"] == "APPROVE"


def test_legacy_reverse_and_duplicate_rounds_review(tmp_path: Path):
    """Reverse-chronological and duplicate round headings deduplicate, sort ascending, and anchor on max round."""
    records_root = tmp_path / "records"
    rev_dir = records_root / "reviews"
    rev_dir.mkdir(parents=True)
    p = rev_dir / "20261119-rev015-01-sub015-reverse.review.md"
    content = """# Plan Review

- Subject-Id: sub015
- Verdict: APPROVE
- Reviewer: reviewer4
- Reviewed-At: 2026-11-19

## Round 2
Newer round listed first.

## Round 1
Older round listed second.

## Round 2
Duplicate round 2 heading.
"""
    p.write_text(content, encoding="utf-8")
    rf_row, reviews = meta.load_legacy_review(p, records_root)

    assert rf_row["round_count"] == 2
    assert [r["round"] for r in reviews] == [1, 2]
    assert [r["seq"] for r in reviews] == [1, 2]
    assert reviews[0]["verdict"] is None
    assert reviews[0]["reviewer"] is None
    assert reviews[1]["round"] == 2
    assert reviews[1]["verdict"] == "APPROVE"
    assert reviews[1]["reviewer"] == "reviewer4"


def test_legacy_missing_round_headings_fallback_review(tmp_path: Path):
    """A review file with no Round headings falls back to a single Round 1 row."""
    records_root = tmp_path / "records"
    rev_dir = records_root / "reviews"
    rev_dir.mkdir(parents=True)
    p = rev_dir / "20261119-rev016-01-sub016-norounds.review.md"
    content = """# Plan Review

- Subject-Id: sub016
- Verdict: APPROVE
- Reviewer: reviewer5
- Reviewed-At: 2026-11-19

General notes with no round heading.
"""
    p.write_text(content, encoding="utf-8")
    rf_row, reviews = meta.load_legacy_review(p, records_root)

    assert rf_row["round_count"] == 1
    assert [r["round"] for r in reviews] == [1]
    assert [r["seq"] for r in reviews] == [1]
    assert reviews[0]["verdict"] == "APPROVE"


def test_legacy_two_review_files_distinct_bindings(tmp_path: Path):
    """Two review files for one subject keep distinct bindings."""
    records_root = tmp_path / "records"
    rev_dir = records_root / "reviews"
    rev_dir.mkdir(parents=True)

    p1 = rev_dir / "20261102-test-01-rf1001-review1.review.md"
    p1.write_text(
        "# Review 1\n\n- Subject-Id: sub012\n\n## Round 1\n", encoding="utf-8"
    )

    p2 = rev_dir / "20261102-test-01-rf2002-review2.review.md"
    p2.write_text(
        "# Review 2\n\n- Subject-Id: sub012\n\n## Round 1\n", encoding="utf-8"
    )

    rf1, _ = meta.load_legacy_review(p1, records_root)
    rf2, _ = meta.load_legacy_review(p2, records_root)

    assert rf1["subject_id6"] == "sub012"
    assert rf2["subject_id6"] == "sub012"
    assert rf1["review_ref"] == "rf1001"
    assert rf2["review_ref"] == "rf2002"
    assert rf1["review_ref"] != rf2["review_ref"]


def test_legacy_history_lines_order_and_last_history_day(tmp_path: Path):
    """History rows returned in file order, and last_history_day equals artifact_meta._last_history_at."""
    records_root = tmp_path / "records"
    p_dir = records_root / "plans" / "pending"
    p_dir.mkdir(parents=True)
    p = p_dir / "20261102-test-01-hst013-slug.ipd.md"

    # In disk files, new records are prepended (newest-first in file order)
    history_lines = [
        "- 2026-10-24 approved (aw set): maintainer approved",
        "- 2026-10-22 note: tool-prepended progress",
        "- 2026-10-20 created (aw ipd new): initial creation",
    ]
    content = f"""# Plan With History

- Id: hst013
- Status: approved

## Workflow history
{chr(10).join(history_lines)}

## Other section
"""
    p.write_text(content, encoding="utf-8")
    art_row, hist_rows = m0001_metadata_v2.load_legacy_artifact(p, records_root)

    # Order maintained
    assert len(hist_rows) == 3
    assert [hr["seq"] for hr in hist_rows] == [1, 2, 3]
    assert [hr["line"] for hr in hist_rows] == history_lines

    # V-12 quotation: legacy last_history_day equals the newest-record date rule
    expected_day = meta._last_history_at(history_lines)
    assert art_row["last_history_day"] == expected_day
    assert art_row["last_history_day"] == "2026-10-24"


def test_read_text_strict_two_space_and_tab_whitespace():
    """artifact_meta.read_text separates strict `^- <Key>:` from loose `^-[ \\t]*<Key>:` fields."""
    strict = (
        "# Strict\n\n"
        "- Id: abc123\n"
        "- Status: approved\n"
        "- Set: `myset` (desc)\n"
        "- Blocks-Release: next\n"
        "## Body\n\n- Id: xyz999\n"
    )
    st_strict = meta.read_text(strict, record_type="ipd")
    assert st_strict.id6 == "abc123"
    assert st_strict.status == "approved"
    assert st_strict.legacy_raw_status == "approved"
    assert st_strict.legacy_raw_set == "`myset`"
    assert st_strict.loose_id == "abc123"
    assert st_strict.loose_status == "approved"
    assert st_strict.loose_blocks_release == "next"

    two_spaces = (
        "# Two Spaces\n\n-  Id: def456\n-  Status: draft\n-Blocks-Release: rel001\n"
    )
    st_two = meta.read_text(two_spaces, record_type="ipd")
    assert st_two.id6 == ""
    assert st_two.status is None
    assert st_two.legacy_raw_status is None
    assert st_two.loose_id == "def456"
    assert st_two.loose_status == "draft"
    assert st_two.loose_blocks_release == "rel001"

    tab = "# Tab\n\n-\tId: ghi789\n-\tStatus: reviewed\n-\tBlocks-Release: next\n"
    st_tab = meta.read_text(tab)
    assert st_tab.id6 == ""
    assert st_tab.status is None
    assert st_tab.legacy_raw_status is None
    assert st_tab.loose_id == "ghi789"
    assert st_tab.loose_status == "reviewed"
    assert st_tab.loose_blocks_release == "next"


def test_read_text_yaml_only_and_multiword_status():
    """artifact_meta.read_text supports YAML-only research front matter and preserves multi-word status."""
    yaml_only = (
        "---\n"
        "id: rsh001\n"
        "status: 'reference'\n"
        "set: `rset` (research set)\n"
        "kind: findings\n"
        "---\n\n"
        "# Research Title\n\n"
        "- Id: quoted9\n"
        "- Status: parked\n"
    )
    st_yaml = meta.read_text(yaml_only, record_type="research")
    assert st_yaml.id6 == "rsh001"
    assert st_yaml.status == "reference"
    assert st_yaml.legacy_raw_status == "reference"
    assert st_yaml.legacy_raw_set == "rset"
    assert st_yaml.loose_id is None
    assert st_yaml.loose_status is None
    assert st_yaml.loose_blocks_release is None

    multiword = "# Plan\n\n- Id: pln999\n- Status: EXECUTED (approved by maintainer)\n"
    st_multi = meta.read_text(multiword, record_type="ipd")
    assert st_multi.id6 == "pln999"
    assert st_multi.status is None
    assert st_multi.legacy_raw_status == "EXECUTED (approved by maintainer)"
    assert st_multi.loose_id == "pln999"
    assert st_multi.loose_status is None


_HISTORY_FIXTURE_TEXTS = [
    "# No history\n\n- Id: nhs001\n- Status: draft\n",
    (
        "# Plan\n\n- Id: hst101\n\n## Workflow history\n"
        "- 2026-10-24 approved (aw set): maintainer approved\n"
        "- 2026-10-20 created (aw ipd new): initial creation\n"
        "\n## Goal\n\nBody.\n"
    ),
    (
        "# Wrapped\n\n## Workflow history\n"
        "- 2026-11-02 reviewed (agent): a record whose text\n"
        "  wraps onto a continuation line\n"
        "- not a dated record\n"
        "  continuation of a non-record bullet\n"
        "- 2026-11-01 to-review (agent): second record\n"
        "\n"
        "    an indented quotation after a blank line ends the block\n"
        "- 2026-01-01 not a record because the block already ended\n"
    ),
    (
        "# Column zero prose ends it\n\n## Workflow history   \n"
        "- 2026-09-09 note: only record\n"
        "Prose at column zero.\n"
        "- 2026-09-08 after the block\n"
    ),
    "# CRLF\r\n\r\n## Workflow history\r\n- 2026-08-01 created (x): crlf record\r\n\r\n## Next\r\n",
    "# Empty block\n\n## Workflow history\n\n## Next\n",
]


# The answers the retired ``attention_contract`` history-block reader, newest-record rule and
# ``last_history_at`` derivation gave for each fixture above (captured from them before IPD ``49muh-rif51`` deleted
# them), so the ``artifact_meta`` grammar is still held to the original behavior.
_HISTORY_FIXTURE_EXPECTED = [
    (([], [], ""), None, None),
    (
        (
            [
                "- 2026-10-24 approved (aw set): maintainer approved",
                "- 2026-10-20 created (aw ipd new): initial creation",
            ],
            [
                "- 2026-10-24 approved (aw set): maintainer approved",
                "- 2026-10-20 created (aw ipd new): initial creation",
            ],
            "## Goal\n\nBody.",
        ),
        "- 2026-10-24 approved (aw set): maintainer approved",
        "2026-10-24",
    ),
    (
        (
            [
                "- 2026-11-02 reviewed (agent): a record whose text",
                "- 2026-11-01 to-review (agent): second record",
            ],
            [
                "- 2026-11-02 reviewed (agent): a record whose text",
                "  wraps onto a continuation line",
                "- 2026-11-01 to-review (agent): second record",
            ],
            "    an indented quotation after a blank line ends the block\n"
            "- 2026-01-01 not a record because the block already ended",
        ),
        "- 2026-11-02 reviewed (agent): a record whose text",
        "2026-11-02",
    ),
    (
        (
            ["- 2026-09-09 note: only record"],
            ["- 2026-09-09 note: only record"],
            "Prose at column zero.\n- 2026-09-08 after the block",
        ),
        "- 2026-09-09 note: only record",
        "2026-09-09",
    ),
    (
        (
            ["- 2026-08-01 created (x): crlf record"],
            ["- 2026-08-01 created (x): crlf record"],
            "## Next",
        ),
        "- 2026-08-01 created (x): crlf record",
        "2026-08-01",
    ),
    (([], [], "## Next"), None, None),
]


@pytest.mark.parametrize(
    "text,expected",
    list(zip(_HISTORY_FIXTURE_TEXTS, _HISTORY_FIXTURE_EXPECTED)),
    ids=[
        "no-history",
        "two-records",
        "wrapped-and-quoted",
        "column-zero-prose",
        "crlf",
        "empty-block",
    ],
)
def test_history_records_matches_attention_contract_history_block(text: str, expected):
    """`artifact_meta.history_records` is the one history grammar and answers exactly as the
    retired `attention_contract` original did, including the newest record and its day."""
    want_block, want_newest, want_day = expected
    got = meta.history_records(text)
    assert got.records == want_block[0]
    assert got.record_lines == want_block[1]
    assert got.body == want_block[2]
    assert tuple(got) == want_block
    assert meta._newest_history_record(got.records) == want_newest
    assert meta._last_history_at(got.records) == want_day


def test_last_history_at_copy_matches_original_for_event_dicts():
    # Expected values are what the retired `attention_contract` derivation returned.
    events = [
        (
            [
                {"line": "- 2026-10-24 approved (aw set): x"},
                {"line": "- 2026-10-20 y z"},
            ],
            "2026-10-24",
        ),
        (
            [{"observed_day": "2026-07-01"}, {"at": "2026-07-03T10:00:00Z"}],
            "2026-07-03",
        ),
        (
            [{"at": "2026-07-03T10:00:00Z"}, {"observed_day": "2026-07-04"}],
            "2026-07-04",
        ),
        ([{"at": "bad"}], None),
        ([], None),
    ]
    for ev, want in events:
        assert meta._last_history_at(ev) == want


# --------------------------------------------------------------------------------------
# IPD 53vid-hag75 (backlog 34nav-hab38): reviews keyed by (subject_id6, source_path, seq)
# --------------------------------------------------------------------------------------


def _make_legacy_ctx(tmp_path: Path):
    import json
    import types

    repo_root = tmp_path / "repo"
    records_root = repo_root / ".aw" / "records"
    state_root = repo_root / ".aw" / "state"
    cfg_dir = repo_root / ".aw" / "config"
    records_root.mkdir(parents=True, exist_ok=True)
    state_root.mkdir(parents=True, exist_ok=True)
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps({"schema_version": 2, "metadata_schema": 2}),
        encoding="utf-8",
    )
    ctx = types.SimpleNamespace(
        repo_root=repo_root,
        logical_roots={"records": records_root, "state": state_root},
    )
    return records_root, state_root, ctx


def _bump_mtime(path: Path, delta_ns: int = 2_000_000_000) -> None:
    import os

    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + delta_ns))


def _refresh_reviews(records_root: Path, state_root: Path, ctx):
    conn = meta.open_cache(records_root, state_root)
    try:
        meta.check_freshness(conn, records_root, project_context=ctx)
        return conn.execute(
            """SELECT subject_id6, source_path, seq, review_ref, round, review_kind, verdict
               FROM reviews
               ORDER BY subject_id6, source_path, seq"""
        ).fetchall()
    finally:
        conn.close()


def _legacy_review_text(
    subject_id: str,
    rounds: list[int],
    *,
    verdict: str = "APPROVE",
    reviewer: str = "tester",
    reviewed_at: str = "2026-11-02",
    ref: str | None = None,
) -> str:
    lines = [
        "# Plan Review",
        "",
        f"- Subject-Id: {subject_id}",
        f"- Verdict: {verdict}",
        f"- Reviewer: {reviewer}",
        f"- Reviewed-At: {reviewed_at}",
    ]
    if ref is not None:
        lines.append(f"- Ref: {ref}")
    lines.append("")
    for r in rounds:
        lines.append(f"## Round {r}")
        lines.append(f"Notes for round {r}.")
        lines.append("")
    return "\n".join(lines)


def test_legacy_reviews_two_null_ref_files_coexist_edit_and_delete(tmp_path: Path):
    """Two subject-named legacy review files (review_ref IS NULL) coexist, edit independently, and delete independently."""
    records_root, state_root, ctx = _make_legacy_ctx(tmp_path)
    rev_dir = records_root / "reviews"
    rev_dir.mkdir(parents=True)

    f1 = rev_dir / "20261102-set1-01-sub101-first-review.review.md"
    f2 = rev_dir / "20261103-set1-01-sub101-second-review.review.md"
    f1.write_text(
        _legacy_review_text("sub101", [1, 2], verdict="APPROVE", reviewer="alice"),
        encoding="utf-8",
    )
    f2.write_text(
        _legacy_review_text(
            "sub101", [1, 2], verdict="APPROVE WITH REVISIONS APPLIED", reviewer="bob"
        ),
        encoding="utf-8",
    )

    rows = _refresh_reviews(records_root, state_root, ctx)
    rel1 = "reviews/20261102-set1-01-sub101-first-review.review.md"
    rel2 = "reviews/20261103-set1-01-sub101-second-review.review.md"
    assert [(r[0], r[1], r[2], r[3], r[4], r[6]) for r in rows] == [
        ("sub101", rel1, 1, None, 1, None),
        ("sub101", rel1, 2, None, 2, "APPROVE"),
        ("sub101", rel2, 1, None, 1, None),
        ("sub101", rel2, 2, None, 2, "APPROVE WITH REVISIONS APPLIED"),
    ]

    # history() returns all rounds grouped deterministically by (source_path, seq).
    hist = meta.history("sub101", project_context=ctx)
    assert [(h["round"], h.get("verdict"), h.get("reviewer")) for h in hist] == [
        (1, None, None),
        (2, "APPROVE", "alice"),
        (1, None, None),
        (2, "APPROVE WITH REVISIONS APPLIED", "bob"),
    ]

    # Scenario 2: Editing f1 to drop round 2 updates only f1 and preserves f2.
    f1.write_text(
        _legacy_review_text("sub101", [1], verdict="APPROVE", reviewer="alice"),
        encoding="utf-8",
    )
    _bump_mtime(f1)
    rows_after_edit = _refresh_reviews(records_root, state_root, ctx)
    assert [(r[0], r[1], r[2], r[3], r[4], r[6]) for r in rows_after_edit] == [
        ("sub101", rel1, 1, None, 1, "APPROVE"),
        ("sub101", rel2, 1, None, 1, None),
        ("sub101", rel2, 2, None, 2, "APPROVE WITH REVISIONS APPLIED"),
    ]

    # Scenario 3: Deleting f1 removes only f1's rows and preserves f2.
    f1.unlink()
    rows_after_del = _refresh_reviews(records_root, state_root, ctx)
    assert [(r[0], r[1], r[2], r[3], r[4], r[6]) for r in rows_after_del] == [
        ("sub101", rel2, 1, None, 1, None),
        ("sub101", rel2, 2, None, 2, "APPROVE WITH REVISIONS APPLIED"),
    ]


def test_legacy_reviews_distinct_non_null_refs_no_seq_collision(tmp_path: Path):
    """Two legacy review files with distinct non-null review_ref values starting at seq=1 both survive."""
    records_root, state_root, ctx = _make_legacy_ctx(tmp_path)
    rev_dir = records_root / "reviews"
    rev_dir.mkdir(parents=True)

    f1 = rev_dir / "20261102-set1-01-ref001-review-a.review.md"
    f2 = rev_dir / "20261103-set1-01-ref002-review-b.review.md"
    f1.write_text(
        _legacy_review_text("sub102", [1, 2], verdict="APPROVE"),
        encoding="utf-8",
    )
    f2.write_text(
        _legacy_review_text("sub102", [1], verdict="APPROVE WITH REVISIONS APPLIED"),
        encoding="utf-8",
    )

    rows = _refresh_reviews(records_root, state_root, ctx)
    rel1 = "reviews/20261102-set1-01-ref001-review-a.review.md"
    rel2 = "reviews/20261103-set1-01-ref002-review-b.review.md"
    assert [(r[0], r[1], r[2], r[3], r[4], r[6]) for r in rows] == [
        ("sub102", rel1, 1, "ref001", 1, None),
        ("sub102", rel1, 2, "ref001", 2, "APPROVE"),
        ("sub102", rel2, 1, "ref002", 1, "APPROVE WITH REVISIONS APPLIED"),
    ]


def test_legacy_reviews_mixed_gate_and_refinement_preserves_gate_query(tmp_path: Path):
    """Mixed gate and refinement review_ref IS NULL legacy files coexist and keep latest_gate_review_of intact."""
    records_root, state_root, ctx = _make_legacy_ctx(tmp_path)
    plans_dir = records_root / "plans" / "pending"
    rev_dir = records_root / "reviews"
    plans_dir.mkdir(parents=True)
    rev_dir.mkdir(parents=True)

    # Orphan plan .md with no metadata log (indexed as valid=0 so legacy reviews rows populate).
    plan_p = plans_dir / "20261102-set1-01-sub103-orphan.ipd.md"
    plan_p.write_text(
        "---\nid: sub103\nstatus: reviewed\n---\n\n# IPD: Orphan\n",
        encoding="utf-8",
    )

    gate_f = rev_dir / "20261102-set1-01-sub103-plan-review.review.md"
    gate_f.write_text(
        _legacy_review_text("sub103", [1], verdict="APPROVE"),
        encoding="utf-8",
    )
    first_rows = _refresh_reviews(records_root, state_root, ctx)
    assert len(first_rows) == 1
    assert first_rows[0][5] == "gate"

    # Now add a refinement review file named by the same subject id6 and load it second.
    refine_f = rev_dir / "20261103-set1-01-sub103-spec-refinement.review.md"
    refine_f.write_text(
        _legacy_review_text("sub103", [1], verdict="APPROVE"),
        encoding="utf-8",
    )
    rows = _refresh_reviews(records_root, state_root, ctx)
    assert [(r[0], r[1], r[2], r[3], r[5]) for r in rows] == [
        (
            "sub103",
            "reviews/20261102-set1-01-sub103-plan-review.review.md",
            1,
            None,
            "gate",
        ),
        (
            "sub103",
            "reviews/20261103-set1-01-sub103-spec-refinement.review.md",
            1,
            None,
            "refinement",
        ),
    ]

    found = meta.query(
        latest_gate_review_of="sub103",
        include_invalid=True,
        project_context=ctx,
    )
    assert [s.id6 for s in found] == ["sub103"]


def test_legacy_review_subject_reassignment_clears_old_subject_rows(tmp_path: Path):
    """Changing Subject-Id in a legacy review file removes stale rows for the old subject via source_path."""
    records_root, state_root, ctx = _make_legacy_ctx(tmp_path)
    rev_dir = records_root / "reviews"
    rev_dir.mkdir(parents=True)

    rev_f = rev_dir / "20261102-set1-01-ref104-reassign.review.md"
    rev_f.write_text(
        _legacy_review_text("old104", [1, 2], verdict="APPROVE"),
        encoding="utf-8",
    )
    rows_before = _refresh_reviews(records_root, state_root, ctx)
    rel = "reviews/20261102-set1-01-ref104-reassign.review.md"
    assert [(r[0], r[1], r[4]) for r in rows_before] == [
        ("old104", rel, 1),
        ("old104", rel, 2),
    ]

    # Reassign Subject-Id to new104 (same byte length, so bump mtime).
    rev_f.write_text(
        _legacy_review_text("new104", [1, 2], verdict="APPROVE"),
        encoding="utf-8",
    )
    _bump_mtime(rev_f)
    rows_after = _refresh_reviews(records_root, state_root, ctx)
    assert [(r[0], r[1], r[4]) for r in rows_after] == [
        ("new104", rel, 1),
        ("new104", rel, 2),
    ]


def test_legacy_review_convert_to_yaml_mirror_clears_own_rows_only(tmp_path: Path):
    """Converting a legacy review file in place to a YAML mirror clears its legacy rows without touching siblings or log rows."""
    records_root, state_root, ctx = _make_legacy_ctx(tmp_path)
    rev_dir = records_root / "reviews"
    meta_dir = records_root / "meta"
    rev_dir.mkdir(parents=True)
    meta_dir.mkdir(parents=True)

    # Seed a logged subject with a log-sourced review event (source_path == "").
    logged_events = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-11-01T10:00:00Z",
            "actor": {"tool": "test"},
            "op": "create",
            "path": "plans/pending/20261101-set1-01-log105-plan.ipd.md",
            "fields": {"id": "log105", "type": "ipd", "status": "to-review"},
        },
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-11-01T11:00:00Z",
            "actor": {"tool": "test"},
            "op": "review",
            "review_kind": "gate",
            "round": 1,
            "verdict": "APPROVE",
            "readiness": "go",
        },
    ]
    (meta_dir / "log105.jsonl").write_text(
        "".join(meta.encode_event(e) for e in logged_events),
        encoding="utf-8",
    )

    f1 = rev_dir / "20261102-set1-01-sub105-convert-me.review.md"
    f2 = rev_dir / "20261103-set1-01-sub105-keep-me.review.md"
    f1.write_text(
        _legacy_review_text("sub105", [1], verdict="APPROVE"),
        encoding="utf-8",
    )
    f2.write_text(
        _legacy_review_text("sub105", [1, 2], verdict="REVISE"),
        encoding="utf-8",
    )
    rows_before = _refresh_reviews(records_root, state_root, ctx)
    rel1 = "reviews/20261102-set1-01-sub105-convert-me.review.md"
    rel2 = "reviews/20261103-set1-01-sub105-keep-me.review.md"
    assert [(r[0], r[1], r[4]) for r in rows_before] == [
        ("log105", "", 1),
        ("sub105", rel1, 1),
        ("sub105", rel2, 1),
        ("sub105", rel2, 2),
    ]

    # Convert f1 in place to a spec 4.1a YAML mirror.
    f1.write_text(
        "---\nsubject: sub105\nsubject_type: ipd\n---\n\n# Plan Review\n\n## Round 1\nConverted.\n",
        encoding="utf-8",
    )
    _bump_mtime(f1)
    rows_after = _refresh_reviews(records_root, state_root, ctx)
    assert [(r[0], r[1], r[4]) for r in rows_after] == [
        ("log105", "", 1),
        ("sub105", rel2, 1),
        ("sub105", rel2, 2),
    ]


def test_log_sourced_reviews_have_empty_source_path_and_survive_review_file_ops(
    tmp_path: Path,
):
    """Log-sourced reviews store source_path == '' and survive review file add, edit, and remove."""
    records_root, state_root, ctx = _make_legacy_ctx(tmp_path)
    rev_dir = records_root / "reviews"
    meta_dir = records_root / "meta"
    rev_dir.mkdir(parents=True)
    meta_dir.mkdir(parents=True)

    events = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-11-01T10:00:00Z",
            "actor": {"tool": "test"},
            "op": "create",
            "path": "plans/pending/20261101-set1-01-log106-plan.ipd.md",
            "fields": {"id": "log106", "type": "ipd", "status": "to-review"},
        },
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-11-01T11:00:00Z",
            "actor": {"tool": "test"},
            "op": "review",
            "review_kind": "gate",
            "round": 1,
            "verdict": "APPROVE",
            "readiness": "go",
        },
    ]
    (meta_dir / "log106.jsonl").write_text(
        "".join(meta.encode_event(e) for e in events),
        encoding="utf-8",
    )

    expected = [("log106", "", 2, None, 1, "gate", "APPROVE")]
    assert _refresh_reviews(records_root, state_root, ctx) == expected

    # Add a .review.md file for the logged subject.
    rev_f = rev_dir / "20261102-set1-01-log106-review.review.md"
    rev_f.write_text(
        _legacy_review_text("log106", [1], verdict="APPROVE"),
        encoding="utf-8",
    )
    assert _refresh_reviews(records_root, state_root, ctx) == expected

    # Edit the .review.md file (YAML mirror form).
    rev_f.write_text(
        "---\nsubject: log106\nsubject_type: ipd\n---\n\n# Plan Review\n\n## Round 1\nMirror.\n",
        encoding="utf-8",
    )
    _bump_mtime(rev_f)
    assert _refresh_reviews(records_root, state_root, ctx) == expected

    # Remove the .review.md file: log-sourced row (source_path == '') must survive.
    rev_f.unlink()
    assert _refresh_reviews(records_root, state_root, ctx) == expected


# --------------------------------------------------------------------------------------
# IPD 23weq-zum77 (backlog 24mij-xez28): read_text history_events and _history_block parity
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,expected",
    list(zip(_HISTORY_FIXTURE_TEXTS, _HISTORY_FIXTURE_EXPECTED)),
    ids=[
        "no-history",
        "two-records",
        "wrapped-and-quoted",
        "column-zero-prose",
        "crlf",
        "empty-block",
    ],
)
def test_read_text_populates_history_events_for_bullet_fixtures(text: str, expected):
    """artifact_meta.read_text populates history_events, last_history_day, and last_seq identically to history_records."""
    (want_records, _, _), _, want_day = expected
    state = meta.read_text(text)

    want_events = [
        {
            "op": "legacy",
            "seq": idx,
            "line": line,
            "observed_day": meta.history_record_date(line),
        }
        for idx, line in enumerate(want_records, start=1)
    ]

    assert state.last_history_day == want_day
    assert state.last_seq == len(want_records)
    assert state.history_events == want_events
    assert meta._last_history_at(state.history_events) == want_day


def test_read_text_empty_text_returns_default_empty_history_events():
    """Empty text yields default empty history_events, None last_history_day, and zero last_seq."""
    state = meta.read_text("", record_type="backlog")
    assert state.id6 == ""
    assert state.type == "backlog"
    assert state.history_events == []
    assert state.last_history_day is None
    assert state.last_seq == 0


def test_read_text_yaml_front_matter_populates_history_events_with_bounding_parity():
    """YAML front-matter records (research and backlog mirrors) populate history_events with canonical bounding."""
    research_yaml = (
        "---\n"
        "id: rsh201\n"
        "status: active\n"
        "set: alignhistory\n"
        "kind: investigation\n"
        "---\n\n"
        "# Research With History\n\n"
        "## Workflow history\n\n"
        "- 2026-11-18 active (aw set): started analysis\n"
        "  wrapped continuation detail\n"
        "- 2026-11-15 draft (aw research new): created\n"
        "\n"
        "    - 2026-12-01 active (aw set): indented quoted record after blank line\n"
        "Prose at column zero.\n"
        "- 2026-12-02 active (aw set): trailing record after prose\n"
    )
    st_res = meta.read_text(research_yaml, record_type="research")
    want_res_records = meta.history_records(research_yaml).records
    assert want_res_records == [
        "- 2026-11-18 active (aw set): started analysis",
        "- 2026-11-15 draft (aw research new): created",
    ]
    assert st_res.id6 == "rsh201"
    assert st_res.last_history_day == "2026-11-18"
    assert st_res.last_seq == 2
    assert st_res.history_events == [
        {
            "op": "legacy",
            "seq": 1,
            "line": "- 2026-11-18 active (aw set): started analysis",
            "observed_day": "2026-11-18",
        },
        {
            "op": "legacy",
            "seq": 2,
            "line": "- 2026-11-15 draft (aw research new): created",
            "observed_day": "2026-11-15",
        },
    ]
    assert meta._last_history_at(st_res.history_events) == "2026-11-18"

    backlog_mirror = (
        "---\n"
        "id: bkl201\n"
        "status: done\n"
        "---\n"
        "<!-- aw-managed: metadata lives in .aw/records/meta/bkl201.jsonl -->\n\n"
        "## Summary\n\n"
        "Close parity gap.\n\n"
        "## Workflow history\n\n"
        "- 2026-11-20 done (aw set): completed\n"
        "- 2026-11-18 graduated (aw set): moved to plan\n"
        "Unindented prose ends block.\n"
        "- 2026-11-17 open (aw backlog new): should be excluded\n"
    )
    st_bkl = meta.read_text(backlog_mirror, record_type="backlog")
    want_bkl_records = meta.history_records(backlog_mirror).records
    assert want_bkl_records == [
        "- 2026-11-20 done (aw set): completed",
        "- 2026-11-18 graduated (aw set): moved to plan",
    ]
    assert st_bkl.id6 == "bkl201"
    assert st_bkl.status == "done"
    assert st_bkl.last_history_day == "2026-11-20"
    assert st_bkl.last_seq == 2
    assert st_bkl.history_events == [
        {
            "op": "legacy",
            "seq": 1,
            "line": "- 2026-11-20 done (aw set): completed",
            "observed_day": "2026-11-20",
        },
        {
            "op": "legacy",
            "seq": 2,
            "line": "- 2026-11-18 graduated (aw set): moved to plan",
            "observed_day": "2026-11-18",
        },
    ]

    backlog_indented_only = (
        "---\n"
        "id: bkl202\n"
        "status: open\n"
        "---\n\n"
        "## Workflow history\n\n"
        "    - 2026-11-20 done (aw set): indented only\n"
    )
    st_indented = meta.read_text(backlog_indented_only, record_type="backlog")
    assert st_indented.history_events == []
    assert st_indented.last_history_day is None
    assert st_indented.last_seq == 0


@pytest.mark.parametrize(
    "text",
    [
        # Prose-bounded
        (
            "# Prose Bounded\n\n- Id: bnd001\n- Status: open\n\n"
            "## Workflow history\n"
            "- 2026-11-10 open (aw backlog new): opened\n"
            "Column-zero prose stops scanning.\n"
            "- 2026-11-09 open (aw backlog new): excluded\n"
        ),
        # Indented-only
        (
            "# Indented Only\n\n- Id: bnd002\n- Status: open\n\n"
            "## Workflow history\n"
            "    - 2026-11-10 done (aw set): quoted line\n"
        ),
        # Blank-separated quoted
        (
            "# Blank Quoted\n\n- Id: bnd003\n- Status: open\n\n"
            "## Workflow history\n"
            "- 2026-11-10 open (aw backlog new): real record\n\n"
            "    - 2026-11-11 done (aw set): quoted after blank line\n"
            "- 2026-11-12 done (aw set): trailing after quoted block\n"
        ),
        # Wrapped continuation
        (
            "# Wrapped\n\n- Id: bnd004\n- Status: reviewed\n\n"
            "## Workflow history\n"
            "- 2026-11-12 reviewed (agent): line one\n"
            "  wrapped line two\n"
            "- non-record bullet\n"
            "  wrapped non-record\n"
            "- 2026-11-10 draft (agent): initial\n"
        ),
    ],
    ids=[
        "prose-bounded",
        "indented-only",
        "blank-separated-quoted",
        "wrapped-continuation",
    ],
)
def test_parse_bullet_metadata_with_loose_history_matches_history_records(text: str):
    """_parse_bullet_metadata_with_loose returns history_lines identical to history_records(text).records."""
    _, _, _, history_lines = meta._parse_bullet_metadata_with_loose(text)
    assert history_lines == meta.history_records(text).records


@pytest.mark.parametrize(
    "sep",
    [
        "\n",
        "\r\n",
        "\r",
        "\x0b",
        "\x0c",
        "\x1c",
        "\x1d",
        "\x1e",
        "\x85",
        "\u2028",
        "\u2029",
    ],
    ids=["lf", "crlf", "cr", "vt", "ff", "fs", "gs", "rs", "nel", "ls", "ps"],
)
def test_history_block_need_body_false_matches_need_body_true_for_all_splitlines_separators(
    sep: str,
):
    """_history_block splits only on LF/CRLF and keeps need_body=False/True in parity for all separators."""
    text = (
        "# Plan\n\n"
        "## Workflow history\n"
        f"- 2026-11-20 approved (aw set): newest{sep}"
        f"  indented continuation{sep}"
        f"- 2026-11-18 draft (aw ipd new): created{sep}"
        f"Prose terminator{sep}"
        f"- 2026-11-15 draft (aw ipd new): excluded after prose{sep}"
    )
    with_body = meta._history_block(text, need_body=True)
    without_body = meta._history_block(text, need_body=False)

    assert without_body.records == with_body.records
    assert without_body.record_lines == with_body.record_lines
    assert without_body.body == ""
    if sep in ("\n", "\r\n"):
        assert with_body.records == [
            "- 2026-11-20 approved (aw set): newest",
            "- 2026-11-18 draft (aw ipd new): created",
        ]
        assert with_body.record_lines == [
            "- 2026-11-20 approved (aw set): newest",
            "  indented continuation",
            "- 2026-11-18 draft (aw ipd new): created",
        ]
        assert with_body.body == (
            "Prose terminator\n- 2026-11-15 draft (aw ipd new): excluded after prose"
        )
    else:
        single_line = (
            f"- 2026-11-20 approved (aw set): newest{sep}"
            f"  indented continuation{sep}"
            f"- 2026-11-18 draft (aw ipd new): created{sep}"
            f"Prose terminator{sep}"
            f"- 2026-11-15 draft (aw ipd new): excluded after prose{sep}"
        )
        assert with_body.records == [single_line]
        assert with_body.record_lines == [single_line]
        assert with_body.body == ""


def test_state_cache_deserialization_and_json_roundtrip_with_history_events():
    """State(**s_dict) accepts legacy cached dicts missing history_events and round-trips populated history_events through JSON."""
    import dataclasses
    import json

    sample = (
        "# Cached Plan\n\n"
        "- Id: cch001\n"
        "- Status: approved\n\n"
        "## Workflow history\n"
        "- 2026-11-20 approved (aw set): approved\n"
        "- 2026-11-18 draft (aw ipd new): created\n"
    )
    populated = meta.read_text(sample, record_type="ipd")
    assert len(populated.history_events) == 2

    # Round-trip populated State through dataclasses.asdict -> json.dumps -> json.loads -> State(**d)
    serialized = json.dumps(dataclasses.asdict(populated))
    reloaded = meta.State(**json.loads(serialized))
    assert reloaded == populated
    assert reloaded.history_events == populated.history_events

    # Pre-existing cached rev_log_states row without the history_events key deserializes with [].
    legacy_dict = json.loads(serialized)
    del legacy_dict["history_events"]
    from_legacy_cache = meta.State(**legacy_dict)
    assert from_legacy_cache.history_events == []
    assert from_legacy_cache.id6 == "cch001"
    assert from_legacy_cache.last_history_day == "2026-11-20"
    assert from_legacy_cache.last_seq == 2


# --------------------------------------------------------------------------------------
# IPD 68tis-saw62 (backlog 92vuy-qar20): multi-bullet lineage parity in read_text, replay, read
# --------------------------------------------------------------------------------------


def test_read_text_multi_bullet_lineage_and_scalar_fields_preserved():
    """read_text collects all strict lineage bullets into State.lineage while keeping scalar State.fields first-wins."""
    text = (
        "# IPD: Multi-bullet Lineage\n\n"
        "- Id: 68tis-saw62\n"
        "- Status: to-review\n"
        "- From-Backlog: 47ruj-zec73\n"
        "- From-Backlog: 10der-fur58\n"
        "- From-Spec: 45xew-rij49\n"
        "- From-Spec: 10pev-diw99\n"
        "- From-Plan: `46bim-yof35`\n"
        "- Supersedes: [77sin-div76](.aw/records/specs/superseded/old.spec.md)\n\n"
        "## Goal\n\n"
        "Body text.\n"
    )
    st = meta.read_text(text, record_type="ipd")

    assert st.fields["from_backlog"] == "47ruj-zec73"
    assert st.fields["from_spec"] == "45xew-rij49"
    assert st.fields["from_plan"] == "`46bim-yof35`"
    assert st.lineage == [
        {
            "child_id6": "68tis-saw62",
            "relation": "from_backlog",
            "parent_raw": "10der-fur58",
            "parent_id6": "10der-fur58",
        },
        {
            "child_id6": "68tis-saw62",
            "relation": "from_backlog",
            "parent_raw": "47ruj-zec73",
            "parent_id6": "47ruj-zec73",
        },
        {
            "child_id6": "68tis-saw62",
            "relation": "from_plan",
            "parent_raw": "`46bim-yof35`",
            "parent_id6": "46bim-yof35",
        },
        {
            "child_id6": "68tis-saw62",
            "relation": "from_spec",
            "parent_raw": "10pev-diw99",
            "parent_id6": "10pev-diw99",
        },
        {
            "child_id6": "68tis-saw62",
            "relation": "from_spec",
            "parent_raw": "45xew-rij49",
            "parent_id6": "45xew-rij49",
        },
        {
            "child_id6": "68tis-saw62",
            "relation": "supersedes",
            "parent_raw": "[77sin-div76](.aw/records/specs/superseded/old.spec.md)",
            "parent_id6": "77sin-div76",
        },
    ]


def test_read_text_loose_lineage_dedup_fences_h2_bounding_and_yaml_flow_list():
    """read_text captures loose From-Backlog/From-Spec, deduplicates repeats, ignores fences/post-H2, and parses YAML flow lists."""
    bullet_text = (
        "# IPD: Loose and Bounded Lineage\n\n"
        "- Id: lin002\n"
        "- Status: draft\n"
        "-From-Backlog: 47ruj-zec73\n"
        "-\tFrom-Backlog: 10der-fur58\n"
        "- From-Backlog: 47ruj-zec73\n"
        "-From-Spec: 10pev-diw99\n"
        "-  From-Spec: 45xew-rij49\n"
        "```markdown\n"
        "- From-Backlog: 99fok-bad11\n"
        "- From-Spec: 99fok-bad12\n"
        "```\n"
        "~~~\n"
        "- From-Plan: 99fok-bad13\n"
        "~~~\n\n"
        "## Goal\n\n"
        "- From-Backlog: 99fok-bad14\n"
        "- Supersedes: 99fok-bad15\n"
    )
    st_bullet = meta.read_text(bullet_text, record_type="ipd")
    assert st_bullet.lineage == [
        {
            "child_id6": "lin002",
            "relation": "from_backlog",
            "parent_raw": "10der-fur58",
            "parent_id6": "10der-fur58",
        },
        {
            "child_id6": "lin002",
            "relation": "from_backlog",
            "parent_raw": "47ruj-zec73",
            "parent_id6": "47ruj-zec73",
        },
        {
            "child_id6": "lin002",
            "relation": "from_spec",
            "parent_raw": "10pev-diw99",
            "parent_id6": "10pev-diw99",
        },
        {
            "child_id6": "lin002",
            "relation": "from_spec",
            "parent_raw": "45xew-rij49",
            "parent_id6": "45xew-rij49",
        },
    ]
    assert st_bullet.fields["from_backlog"] == "47ruj-zec73"
    assert st_bullet.fields["from_spec"] == "10pev-diw99"

    yaml_text = (
        "---\n"
        "id: lin003\n"
        "status: active\n"
        "from_backlog: [47ruj-zec73, '10der-fur58', 47ruj-zec73]\n"
        'from_spec: ["10pev-diw99", 45xew-rij49]\n'
        "supersedes: [77sin-div76](.aw/records/specs/superseded/old.spec.md)\n"
        "---\n\n"
        "# YAML Flow List Lineage\n\n"
        "Body.\n"
    )
    st_yaml = meta.read_text(yaml_text, record_type="research")
    assert st_yaml.id6 == "lin003"
    assert st_yaml.lineage == [
        {
            "child_id6": "lin003",
            "relation": "from_backlog",
            "parent_raw": "10der-fur58",
            "parent_id6": "10der-fur58",
        },
        {
            "child_id6": "lin003",
            "relation": "from_backlog",
            "parent_raw": "47ruj-zec73",
            "parent_id6": "47ruj-zec73",
        },
        {
            "child_id6": "lin003",
            "relation": "from_spec",
            "parent_raw": "10pev-diw99",
            "parent_id6": "10pev-diw99",
        },
        {
            "child_id6": "lin003",
            "relation": "from_spec",
            "parent_raw": "45xew-rij49",
            "parent_id6": "45xew-rij49",
        },
        {
            "child_id6": "lin003",
            "relation": "supersedes",
            "parent_raw": "[77sin-div76](.aw/records/specs/superseded/old.spec.md)",
            "parent_id6": "77sin-div76",
        },
    ]

    # Prompt HTML-comment metadata fallback when no lineage bullet is present
    prompt_text = (
        "<!-- aw-prompt: id: lin004 | status: pending | From-Spec: 45xew-rij49 -->\n"
        "# Prompt With Lineage Comment\n\n"
        "Body.\n"
    )
    st_prompt = meta.read_text(prompt_text, record_type="prompt")
    assert st_prompt.lineage == [
        {
            "child_id6": "lin004",
            "relation": "from_spec",
            "parent_raw": "45xew-rij49",
            "parent_id6": "45xew-rij49",
        },
    ]


def test_parse_bullet_metadata_with_loose_retains_four_tuple_contract():
    """_parse_bullet_metadata_with_loose continues returning a 4-tuple for existing callers."""
    text = (
        "# Plan\n\n"
        "- Id: tup001\n"
        "- Status: to-review\n"
        "- From-Backlog: 47ruj-zec73\n"
        "- From-Backlog: 10der-fur58\n"
        "-Blocks-Release: next\n\n"
        "## Workflow history\n"
        "- 2026-12-08 to-review (aw ipd set): ready\n"
    )
    parsed = meta._parse_bullet_metadata_with_loose(text)
    assert isinstance(parsed, tuple)
    assert len(parsed) == 4
    bullets, loose_bullets, title, history_lines = parsed
    assert bullets["Id"] == "tup001"
    assert bullets["From-Backlog"] == "47ruj-zec73"
    assert loose_bullets["Blocks-Release"] == "next"
    assert title == "Plan"
    assert history_lines == ["- 2026-12-08 to-review (aw ipd set): ready"]


def test_replay_read_and_read_text_lineage_parity_markdown_prose_scalar_and_cache(
    tmp_path: Path,
):
    """replay, read, and read_text emit identical canonical State.lineage rows and stay cache-compatible."""
    import dataclasses
    import json
    import sqlite3
    import subprocess

    repo = tmp_path / "repo"
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True)
    (repo / ".aw" / "state").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True
    )
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.name", "Test User"], check=True
    )

    ctx = meta.legacy_context(repo)
    plan_id = "par001"
    rel_plan = f"plans/pending/20261208-parset-01-{plan_id}-parity.ipd.md"
    plan_file = repo / ".aw" / "records" / rel_plan
    plan_file.write_text(
        meta.render_in_file_mirror(plan_id, "ipd", "draft") + "# Parity\n",
        encoding="utf-8",
    )

    md_spec_link = "[45xew-rij49](.aw/records/specs/approved/spec.spec.md)"
    md_sup_link = "[77sin-div76](.aw/records/specs/superseded/old.spec.md)"
    events = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-12-08T10:00:00Z",
            "actor": {"tool": "test"},
            "op": "create",
            "path": rel_plan,
            "fields": {
                "id": plan_id,
                "type": "ipd",
                "status": "draft",
                "title": "Parity",
                "from_backlog": ["47ruj-zec73", "10der-fur58"],
                "from_spec": ["10pev-diw99", md_spec_link],
                "supersedes": md_sup_link,
            },
        }
    ]
    log_file = repo / ".aw" / "records" / "meta" / f"{plan_id}.jsonl"
    log_file.write_text(
        "".join(meta.encode_event(e) for e in events),
        encoding="utf-8",
    )

    replayed_state, _, _, proj = meta.replay(plan_id, "ipd", events)
    read_state = meta.read(plan_id, project_context=ctx)
    legacy_equiv = (
        "# Parity\n\n"
        f"- Id: {plan_id}\n"
        "- Status: draft\n"
        "- From-Backlog: 47ruj-zec73\n"
        "- From-Backlog: 10der-fur58\n"
        "- From-Spec: 10pev-diw99\n"
        f"- From-Spec: {md_spec_link}\n"
        f"- Supersedes: {md_sup_link}\n\n"
        "## Goal\n"
    )
    text_state = meta.read_text(legacy_equiv, record_type="ipd")

    expected_lineage = [
        {
            "child_id6": plan_id,
            "relation": "from_backlog",
            "parent_raw": "10der-fur58",
            "parent_id6": "10der-fur58",
        },
        {
            "child_id6": plan_id,
            "relation": "from_backlog",
            "parent_raw": "47ruj-zec73",
            "parent_id6": "47ruj-zec73",
        },
        {
            "child_id6": plan_id,
            "relation": "from_spec",
            "parent_raw": "10pev-diw99",
            "parent_id6": "10pev-diw99",
        },
        {
            "child_id6": plan_id,
            "relation": "from_spec",
            "parent_raw": md_spec_link,
            "parent_id6": "45xew-rij49",
        },
        {
            "child_id6": plan_id,
            "relation": "supersedes",
            "parent_raw": md_sup_link,
            "parent_id6": "77sin-div76",
        },
    ]
    assert replayed_state.lineage == expected_lineage
    assert proj["lineage"] == expected_lineage
    assert read_state.lineage == expected_lineage
    assert text_state.lineage == expected_lineage

    # Prose containing a 6-letter lowercase word ("across") must never resolve as an id6;
    # comma-separated valid from_backlog values project one resolved row per ID while from_spec
    # remains single-valued (unsplit, parent_id6 = None) and malformed from_backlog fails closed.
    edge_events = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-12-08T10:00:00Z",
            "actor": {"tool": "test"},
            "op": "create",
            "path": "plans/pending/20261208-parset-02-par002-edges.ipd.md",
            "fields": {
                "id": "par002",
                "type": "ipd",
                "status": "draft",
                "from_backlog": "47ruj-zec73, 10der-fur58",
                "from_spec": "10pev-diw99,45xew-rij49",
                "supersedes": "carried forward rather than cited across a reversal",
            },
        }
    ]
    edge_state, _, _, edge_proj = meta.replay("par002", "ipd", edge_events)
    expected_edges = [
        {
            "child_id6": "par002",
            "relation": "from_backlog",
            "parent_raw": "10der-fur58",
            "parent_id6": "10der-fur58",
        },
        {
            "child_id6": "par002",
            "relation": "from_backlog",
            "parent_raw": "47ruj-zec73",
            "parent_id6": "47ruj-zec73",
        },
        {
            "child_id6": "par002",
            "relation": "from_spec",
            "parent_raw": "10pev-diw99,45xew-rij49",
            "parent_id6": None,
        },
        {
            "child_id6": "par002",
            "relation": "supersedes",
            "parent_raw": "carried forward rather than cited across a reversal",
            "parent_id6": None,
        },
    ]
    assert edge_state.lineage == expected_edges
    assert edge_proj["lineage"] == expected_edges

    # Malformed multi-token from_backlog fails closed to one unsplit row with parent_id6 = None.
    malformed_events = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-12-08T10:00:00Z",
            "actor": {"tool": "test"},
            "op": "create",
            "path": "plans/pending/20261208-parset-03-par003-malformed.ipd.md",
            "fields": {
                "id": "par003",
                "type": "ipd",
                "status": "draft",
                "from_backlog": "47ruj-zec73, not-an-id",
            },
        }
    ]
    malformed_state, _, _, malformed_proj = meta.replay(
        "par003", "ipd", malformed_events
    )
    expected_malformed = [
        {
            "child_id6": "par003",
            "relation": "from_backlog",
            "parent_raw": "47ruj-zec73, not-an-id",
            "parent_id6": None,
        }
    ]
    assert malformed_state.lineage == expected_malformed
    assert malformed_proj["lineage"] == expected_malformed

    # rev_log_states cache compatibility: pre-existing cached row omitting "lineage" deserializes cleanly
    subprocess.run(["git", "-C", str(repo), "add", ".aw/records"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "seed"], check=True)
    res_first = meta._read_log_state_at(plan_id, "HEAD", project_context=ctx)
    assert res_first.kind == "ok" and res_first.state is not None
    assert res_first.state.lineage == expected_lineage

    db_path = Path(ctx.logical_roots["state"]) / "index.db"
    conn = sqlite3.connect(str(db_path))
    try:
        row = conn.execute(
            "SELECT log_blob_sha, state_json FROM rev_log_states WHERE id6 = ?",
            (plan_id,),
        ).fetchone()
        assert row is not None
        blob_sha, state_json_str = row
        cached_dict = json.loads(state_json_str)
        assert cached_dict["lineage"] == expected_lineage
        cached_dict.pop("lineage")
        conn.execute(
            "UPDATE rev_log_states SET state_json = ? WHERE log_blob_sha = ?",
            (json.dumps(cached_dict), blob_sha),
        )
        conn.commit()
    finally:
        conn.close()

    res_cached = meta._read_log_state_at(plan_id, "HEAD", project_context=ctx)
    assert res_cached.kind == "ok" and res_cached.state is not None
    assert res_cached.state.lineage == []

    # Direct dataclass round-trip with and without "lineage"
    serialized = json.dumps(dataclasses.asdict(replayed_state))
    assert meta.State(**json.loads(serialized)) == replayed_state
    legacy_dict = json.loads(serialized)
    del legacy_dict["lineage"]
    assert meta.State(**legacy_dict).lineage == []


def test_read_text_prompt_plural_and_singular_comment_parity():
    """read_text parses legacy aw-prompt (plain and BOM) and aw-managed-prompt identically for 'prompts' and 'prompt'."""
    legacy_prompt = (
        "<!-- aw-prompt: Kind: research | Id: prm701 | Set: promptset | Order: 01 | "
        "Status: pending | Created: 2026-12-08 | From-Spec: 45xew-rij49 "
        f". {meta.PROMPT_METADATA_TRAILER} -->\n"
        "# Research Prompt\n\n"
        "Investigate prompt metadata parsing.\n"
    )
    for sample in (legacy_prompt, "\ufeff" + legacy_prompt):
        st_plural = meta.read_text(sample, record_type="prompts")
        st_singular = meta.read_text(sample, record_type="prompt")
        assert st_plural == st_singular
        assert st_plural.id6 == "prm701"
        assert st_plural.type == "prompt"
        assert st_plural.status == "pending"
        assert st_plural.legacy_raw_status == "pending"
        assert st_plural.set_id == "promptset"
        assert st_plural.legacy_raw_set == "promptset"
        assert st_plural.fields["created"] == "2026-12-08"
        assert st_plural.fields["order"] == "01"
        assert st_plural.lineage == [
            {
                "child_id6": "prm701",
                "relation": "from_spec",
                "parent_raw": "45xew-rij49",
                "parent_id6": "45xew-rij49",
            }
        ]

    v2_prompt = (
        "<!-- aw-managed-prompt: id: prm702 | status: executed "
        ". Pipeline metadata only; do not edit. -->\n"
        "# Managed Prompt\n\n"
        "Body.\n"
    )
    st_v2_plural = meta.read_text(v2_prompt, record_type="prompts")
    st_v2_singular = meta.read_text(v2_prompt, record_type="prompt")
    assert st_v2_plural == st_v2_singular
    assert st_v2_plural.id6 == "prm702"
    assert st_v2_plural.type == "prompt"
    assert st_v2_plural.status == "executed"


def test_read_text_plural_to_singular_parity_all_supported_trees():
    """Every plural tree name in _LEGACY_PLURAL_TO_TYPE matches its canonical singular type across all branches."""
    expected_plurals = {
        "plans",
        "specs",
        "backlog",
        "research",
        "releases",
        "prompts",
        "walkthroughs",
        "roadmaps",
    }
    assert set(meta._LEGACY_PLURAL_TO_TYPE.keys()) == expected_plurals

    fixtures = {
        "plans": "# Plan\n\n- Id: pln801\n- Status: draft\n- kind: child\n",
        "specs": "# Spec\n\n- Id: spc801\n- Status: to-review\n",
        "backlog": "# Backlog\n\n- Id: bkl801\n- Status: open\n- Kind: bug\n",
        "research": "# Research\n\n- Id: rsh801\n- Status: active\n",
        "releases": "# Release\n\n- Id: rel801\n- Status: planned\n",
        "prompts": (
            "<!-- aw-prompt: Id: prm801 | Status: pending | Set: pset -->\n"
            "# Prompt\n\nBody.\n"
        ),
        "walkthroughs": "# Walkthrough\n\n- Id: wlk801\n",
        "roadmaps": "# Roadmap\n\n- Id: rdm801\n",
    }
    yaml_fixture = (
        "---\n"
        "id: yml801\n"
        "status: active\n"
        "set: yset\n"
        "---\n\n"
        "# YAML Record\n"
    )

    for plural, singular in meta._LEGACY_PLURAL_TO_TYPE.items():
        st_plural = meta.read_text(fixtures[plural], record_type=plural)
        st_singular = meta.read_text(fixtures[plural], record_type=singular)
        assert st_plural == st_singular
        assert st_plural.type == singular
        assert st_plural.id6 != ""
        if plural == "plans":
            assert st_plural.fields["plan_role"] == "child"

        st_yaml_plural = meta.read_text(yaml_fixture, record_type=plural)
        st_yaml_singular = meta.read_text(yaml_fixture, record_type=singular)
        assert st_yaml_plural == st_yaml_singular
        assert st_yaml_plural.type == singular
        assert st_yaml_plural.id6 == "yml801"
        assert st_yaml_plural.status == "active"

        st_empty_plural = meta.read_text("", record_type=plural)
        st_empty_singular = meta.read_text("", record_type=singular)
        assert st_empty_plural == st_empty_singular
        assert st_empty_plural.id6 == ""
        assert st_empty_plural.type == singular


def test_read_text_record_type_case_whitespace_and_none_default():
    """read_text normalizes case and surrounding whitespace and preserves None -> 'ipd' default."""
    prompt_text = (
        "<!-- aw-prompt: Id: prm901 | Status: pending | Set: cset -->\n"
        "# Case And Whitespace Prompt\n"
    )
    expected_prompt = meta.read_text(prompt_text, record_type="prompt")
    for variant in ("Prompts", " prompts ", "PROMPT", "  Prompt  ", "\tPROMPTS\n"):
        assert meta.read_text(prompt_text, record_type=variant) == expected_prompt

    plan_text = "# Plan\n\n- Id: pln901\n- Status: approved\n- kind: child\n"
    expected_plan = meta.read_text(plan_text, record_type="ipd")
    for variant in ("PLANS", " plans ", "  IPD  "):
        st = meta.read_text(plan_text, record_type=variant)
        assert st == expected_plan
        assert st.type == "ipd"
        assert st.fields["plan_role"] == "child"

    st_omitted = meta.read_text(prompt_text)
    st_none = meta.read_text(prompt_text, record_type=None)
    assert st_omitted == st_none
    assert st_omitted.type == "ipd"
    assert st_omitted.id6 == ""
    assert st_omitted.status is None

    assert meta.read_text("") == meta.State(id6="", type="ipd")
    assert meta.read_text("", record_type=None) == meta.State(id6="", type="ipd")


@pytest.mark.parametrize(
    "bad_record_type",
    ["", "   ", "promptz", "unknown", "other", "plan", "ipds", 123],
)
def test_read_text_rejects_invalid_record_type_with_value_error(bad_record_type):
    """Unrecognized, empty, whitespace-only, or non-string record_type raises ValueError."""
    prompt_text = "<!-- aw-prompt: Id: prm902 | Status: pending -->\n# Prompt\n"
    for sample in (prompt_text, ""):
        with pytest.raises(ValueError) as exc_info:
            meta.read_text(sample, record_type=bad_record_type)
        assert repr(bad_record_type) in str(exc_info.value)


@pytest.mark.parametrize(
    "line,expected",
    [
        (
            "- 2026-11-24 approved (aw ipd set): status set to approved",
            "approved",
        ),
        ("- 2026-11-17 draft: real-record", "draft"),
        ("- 2026-11-24 EXECUTED (agent): done", "executed"),
        ("- 2026-11-24 executed", "executed"),
        ("  -   2026-11-24   to-review:   padded  ", "to-review"),
        ("-\t2026-11-24\treviewed (reviewer): tab after bullet\t", "reviewed"),
        ("- 2026-11-24 reviewed::: multiple colons", "reviewed"),
    ],
)
def test_history_record_status_token_valid(line: str, expected: str):
    """Valid legacy history bullets parse into normalized lowercase status tokens."""
    assert meta.history_record_status_token(line) == expected


@pytest.mark.parametrize(
    "line",
    [
        "",
        "   ",
        "2026-11-24 approved (aw set): missing bullet",
        "* 2026-11-24 approved (aw set): wrong bullet marker",
        "-2026-11-24 approved: missing space after bullet",
        "- approved (aw set): missing date",
        "- 2026/11/24 approved: slash date",
        "- 2026-1-24 approved: short month",
        "- 2026-1a-24 approved: non-digit date",
        "- ２０２６-１１-２４ approved: bad",
        "- 2026-11-24",
        "-    2026-11-24   ",
        "- 2026-11-24 :",
        "- 2026-11-24 :::",
    ],
)
def test_history_record_status_token_rejects_invalid(line: str):
    """Malformed, non-bullet, non-ASCII-date, missing-token, and colon-only lines return None."""
    assert meta.history_record_status_token(line) is None
