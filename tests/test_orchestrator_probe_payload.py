"""probeprose-01 (`26maf-vet84`): Behavioral tests for widened probe cache payload and invariants.

Pins the eleven properties of probe_cache_payload, probe_cache_digest, and orchestrator_probe_excerpt:
  Group A: The five 91dud-zak19 no-op invariants (a1..a5) plus composite (a6).
  Group B: The new sensitivity on allowlisted prose (b1) and insensitivity on non-allowlisted (b2).
  Group C: Identity / completeness (c1), structural disjointness (c2), and c3, the named
           residual-gap limit that replaces the deleted TheExcerptHasAKnownLIMIT.
"""

from __future__ import annotations

import re
import unittest
import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import ipd_lint as lint
from agent_workflows import runner_shared as rs
from tests.record_builder import RecordBuilder
from tests.support import REPO_ROOT

EXPECTED_PAYLOAD_KEYS = frozenset({"child_table_rows", "e_items", "prose_sections"})

KEY_HEADINGS = {
    "child_table_rows": "### Child IPDs table (row cells, in document order)",
    "e_items": "### Checklist item action text",
    "prose_sections": "### Unattached prose sections",
}


def _append_workflow_history(text: str) -> str:
    entry = "- 2026-09-28 note (test): appended history line"
    m = re.search(r"(?m)^## Workflow history\s*$", text)
    if m:
        insert_at = m.end()
        return text[:insert_at] + "\n" + entry + text[insert_at:]
    return text.rstrip("\n") + "\n\n## Workflow history\n\n" + entry + "\n"


SYNTHETIC_ORCHESTRATOR = str(
    RecordBuilder().plan(
        title="Synthetic Test Orchestrator",
        when="2026-09-28",
        plan_role="orchestrator",
        scope_paths="tests/test_orchestrator_probe_payload.py",
        item_dependencies="none",
        status="approved",
        readiness="go-pending-approval",
        work_kind="followup",
        priority="medium",
        from_backlog="28yos-qaq60",
        set="probeprose",
        order=1,
        highest_e_allocated="01",
        author="test",
        id6="syn001",
        history=["- 2026-09-28 approved: test"],
        raw_fields={
            "Concern": "testing probe payload invariants",
            "Scope": "tests",
        },
        body=(
            "## Goal\n"
            "A test orchestrator for synthetic invariant verification.\n\n"
            "## Cross-IPD validation\n"
            "- Verify cross-IPD obligations.\n\n"
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Set | Id | Kind | Description | Status | Gate-Kind | Gate-Ref |\n"
            "|---|---|---|---|---|---|---|---|\n"
            "| 01 | syn | syn002 | standard | child 1 | executed | none | none |\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            "- [ ] E-01 Execute first task\n"
            "  - Depends on: none\n"
            "  - Expected outcome: done\n"
            "  - Observed evidence:\n"
            "  - Execution state: pending\n"
            "  - Result: pending\n\n"
            "## Open questions\n"
            "- None.\n\n"
            "## Deferred / out of scope (with reason)\n"
            "- None."
        ),
        text_only=True,
    )
)

SYNTHETIC_ORCHESTRATOR_RESIDUAL_GAP = str(
    RecordBuilder().plan(
        title="Synthetic Test Orchestrator Residual Gap",
        when="2026-09-28",
        plan_role="orchestrator",
        scope_paths="tests/test_orchestrator_probe_payload.py",
        item_dependencies="none",
        status="approved",
        readiness="go-pending-approval",
        work_kind="followup",
        priority="medium",
        from_backlog="28yos-qaq60",
        set="probeprose",
        order=1,
        highest_e_allocated="01",
        author="test",
        id6="syn002",
        history=["- 2026-09-28 approved: test"],
        raw_fields={
            "Concern": "testing residual indented line gap",
            "Scope": "tests",
        },
        body=(
            "## Goal\n"
            "Test orchestrator for indented line gap pin.\n\n"
            "## Cross-IPD validation\n"
            "- Line outside item:\n"
            "  - Subfield: value\n"
            "    INDENTED LINE SITTING AFTER SUBFIELD: MUST BE FLAGGED (parent-only work no child covers)\n\n"
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Set | Id | Kind | Description | Status | Gate-Kind | Gate-Ref |\n"
            "|---|---|---|---|---|---|---|---|\n"
            "| 01 | syn | syn003 | standard | child 1 | executed | none | none |\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            "- [ ] E-01 Simple task\n"
            "  - Depends on: none\n"
            "  - Execution state: pending"
        ),
        text_only=True,
    )
)


def _get_corpus_orchestrators() -> list[tuple[str, str]]:
    """Return (filename, text) for every orchestrator plan under .aw/records/plans/ via artifact_meta."""
    from pathlib import Path

    ctx = meta.legacy_context(REPO_ROOT)
    records_root = Path(ctx.logical_roots["records"])
    with meta.ephemeral_if_uninitialized():
        res = meta.query(type="ipd", project_context=ctx, include_fields=True)
    orchs: list[tuple[str, str]] = []
    for st in sorted(res.rows, key=lambda r: r.path or ""):
        role = str((st.fields or {}).get("plan_role") or "").strip().lower()
        if role != "orchestrator" or not st.path:
            continue
        p = meta.source_path(st.path, records_root, REPO_ROOT)
        if p.is_file():
            orchs.append((p.name, p.read_text(encoding="utf-8")))
    return orchs


def assert_key_completeness(payload: dict, excerpt: str) -> None:
    """Assert every key in payload is represented with a rendered section in excerpt."""
    for key in payload:
        heading = KEY_HEADINGS.get(key)
        if not heading or heading not in excerpt:
            raise AssertionError(
                f"Key {key!r} has no expected rendered section heading in excerpt"
            )


class TestProbePayloadDefaultSuite(unittest.TestCase):
    """Default-suite tests (synthetic fixtures, fast, no corpus scan)."""

    def test_synthetic_a6_composite_digest_invariant(self):
        """Composite of all 5 91dud-zak19 edits on a synthetic fixture leaves digest unchanged."""
        doc = SYNTHETIC_ORCHESTRATOR
        d0 = rs.probe_cache_digest(doc)

        mutated = doc
        mutated = re.sub(r"- \[ \] ([EV]-\d+)", r"- [x] \1", mutated)
        mutated = re.sub(
            r"(\s+- Observed evidence:)\s*$",
            r"\1 filled evidence",
            mutated,
            flags=re.MULTILINE,
        )
        mutated = _append_workflow_history(mutated)
        mutated = re.sub(
            r"- Execution state:\s*pending", "- Execution state: performed", mutated
        )
        mutated = re.sub(r"- Result:\s*pending", "- Result: pass", mutated)

        self.assertNotEqual(doc, mutated)
        self.assertEqual(rs.probe_cache_digest(mutated), d0)

    def test_synthetic_b1_allowlisted_prose_sensitivity(self):
        """Inserting a hazard sentence into an allowlisted section moves the digest."""
        doc = SYNTHETIC_ORCHESTRATOR
        d0 = rs.probe_cache_digest(doc)
        hazard = (
            "\nThis orchestrator must migrate the database before any child runs.\n"
        )

        doc_cross = doc.replace(
            "## Cross-IPD validation", "## Cross-IPD validation" + hazard
        )
        self.assertNotEqual(rs.probe_cache_digest(doc_cross), d0)

        doc_goal = doc.replace("## Goal", "## Goal" + hazard)
        self.assertNotEqual(rs.probe_cache_digest(doc_goal), d0)

    def test_synthetic_b2_non_allowlisted_prose_insensitivity(self):
        """Inserting prose into a non-allowlisted section does NOT move the digest."""
        doc = SYNTHETIC_ORCHESTRATOR
        d0 = rs.probe_cache_digest(doc)

        doc_oq = doc.replace(
            "## Open questions", "## Open questions\nShould we test something else?\n"
        )
        self.assertEqual(rs.probe_cache_digest(doc_oq), d0)

        doc_def = doc.replace(
            "## Deferred / out of scope (with reason)",
            "## Deferred / out of scope (with reason)\n- Out of scope obligation\n",
        )
        self.assertEqual(rs.probe_cache_digest(doc_def), d0)

    def test_synthetic_c1_payload_keys_and_excerpt_completeness(self):
        """Payload has exactly the 3 expected keys and all are represented in excerpt."""
        doc = SYNTHETIC_ORCHESTRATOR
        payload = rs.probe_cache_payload(doc)
        self.assertEqual(set(payload.keys()), EXPECTED_PAYLOAD_KEYS)

        excerpt = rs.orchestrator_probe_excerpt(doc)
        assert_key_completeness(payload, excerpt)

    def test_synthetic_c1_synthetic_fourth_key_fails_completeness(self):
        """Injecting an unregistered synthetic fourth key fails key completeness."""
        doc = SYNTHETIC_ORCHESTRATOR
        payload = dict(rs.probe_cache_payload(doc))
        payload["synthetic_fourth_key"] = "unregistered"
        excerpt = rs.orchestrator_probe_excerpt(doc)

        with self.assertRaises(AssertionError):
            assert_key_completeness(payload, excerpt)

    def test_synthetic_c3_indented_line_residual_gap(self):
        """c3: An indented line sitting after a subfield in an allowlisted section reaches neither extractor.

        This test documents the residual gap (F-16, PR-401). If this test now fails because the line IS
        found in prose_sections or e_items, the indented-line gap was closed and F-16 plus the Deferred row
        must be updated.
        """
        doc = SYNTHETIC_ORCHESTRATOR_RESIDUAL_GAP
        payload = rs.probe_cache_payload(doc)
        target = "INDENTED LINE SITTING AFTER SUBFIELD: MUST BE FLAGGED (parent-only work no child covers)"

        in_e_items = any(target in item for item in payload.get("e_items", []))
        self.assertFalse(in_e_items, "Indented line unexpectedly reached e_items")

        in_prose = any(
            target in text for text in payload.get("prose_sections", {}).values()
        )
        self.assertFalse(
            in_prose,
            "if this now passes the indented-line gap was closed and F-16 plus the Deferred row must be updated.",
        )

    def test_wrapped_completion_criteria_bullet_keeps_owner_continuation(self):
        """Wrapped 2-line and 3-line bullets in allowlisted sections join and keep OWNER continuation."""
        doc_wrapped = str(
            RecordBuilder().plan(
                title="Synthetic Test Orchestrator",
                when="2026-10-14",
                plan_role="orchestrator",
                scope_paths="tests/test_orchestrator_probe_payload.py",
                item_dependencies="none",
                status="approved",
                readiness="go-pending-approval",
                work_kind="followup",
                priority="medium",
                from_backlog="40xaf-sux70",
                set="probeprose",
                order=1,
                highest_e_allocated="01",
                author="test",
                id6="syn001",
                history=["- 2026-10-14 approved: test"],
                raw_fields={
                    "Concern": "testing wrapped prose bullet continuations",
                    "Scope": "tests",
                },
                body=(
                    "## Goal\n"
                    "A test orchestrator for wrapped completion criteria bullets.\n\n"
                    "## Completion criteria (the whole Set is done only when)\n"
                    "- First criterion wrapping onto second line\n"
                    "  OWNER: syn002 (executed).\n"
                    "- Second criterion wrapping onto three lines\n"
                    "  with intermediate continuation\n"
                    "  OWNER: syn002 (executed).\n\n"
                    "## Child IPDs, sequence, and dependencies\n\n"
                    "| Order | Set | Id | Kind | Description | Status | Gate-Kind | Gate-Ref |\n"
                    "|---|---|---|---|---|---|---|---|\n"
                    "| 01 | syn | syn002 | standard | child 1 | executed | none | none |\n\n"
                    "## Detailed Implementation Checklist (TODO)\n\n"
                    "- [ ] E-01 Simple task\n"
                    "  - Depends on: none\n"
                    "  - Execution state: pending"
                ),
                text_only=True,
            )
        )
        doc_unwrapped = doc_wrapped.replace(
            "- First criterion wrapping onto second line\n  OWNER: syn002 (executed).",
            "- First criterion wrapping onto second line OWNER: syn002 (executed).",
        ).replace(
            "- Second criterion wrapping onto three lines\n  with intermediate continuation\n  OWNER: syn002 (executed).",
            "- Second criterion wrapping onto three lines with intermediate continuation OWNER: syn002 (executed).",
        )

        # 1. unattached_section_prose joins the lines into single lines
        unattached = lint.unattached_section_prose(doc_wrapped)
        sec_name = "Completion criteria (the whole Set is done only when)"
        self.assertIn(sec_name, unattached)
        lines = unattached[sec_name].splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(
            lines[0],
            "- First criterion wrapping onto second line OWNER: syn002 (executed).",
        )
        self.assertEqual(
            lines[1],
            "- Second criterion wrapping onto three lines with intermediate continuation OWNER: syn002 (executed).",
        )

        # 2. probe_cache_payload contains the joined bullet on one line with OWNER present
        payload = rs.probe_cache_payload(doc_wrapped)
        prose = payload["prose_sections"][sec_name]
        self.assertIn(
            "- First criterion wrapping onto second line OWNER: syn002 (executed).",
            prose,
        )
        self.assertIn(
            "- Second criterion wrapping onto three lines with intermediate continuation OWNER: syn002 (executed).",
            prose,
        )

        # 3. orchestrator_probe_excerpt renders the joined bullet on one line with OWNER present
        excerpt = rs.orchestrator_probe_excerpt(doc_wrapped)
        self.assertIn(
            "- First criterion wrapping onto second line OWNER: syn002 (executed).",
            excerpt,
        )
        self.assertIn(
            "- Second criterion wrapping onto three lines with intermediate continuation OWNER: syn002 (executed).",
            excerpt,
        )

        # 4. probe_cache_digest equals the digest of the unwrapped document
        d_wrapped = rs.probe_cache_digest(doc_wrapped)
        d_unwrapped = rs.probe_cache_digest(doc_unwrapped)
        self.assertEqual(d_wrapped, d_unwrapped)

        # 5. Editing the wrapped continuation line moves probe_cache_digest
        doc_edited = doc_wrapped.replace("OWNER: syn002", "OWNER: syn003")
        self.assertNotEqual(rs.probe_cache_digest(doc_edited), d_wrapped)

    def test_e_leaf_indented_continuation_still_excluded_from_unattached_prose(self):
        """E-* leaf continuations, subfield continuations, and indented lines after blank lines are excluded from prose."""
        doc = str(
            RecordBuilder().plan(
                title="Synthetic Test Orchestrator",
                when="2026-10-14",
                plan_role="orchestrator",
                scope_paths="tests/test_orchestrator_probe_payload.py",
                item_dependencies="none",
                status="approved",
                readiness="go-pending-approval",
                work_kind="followup",
                priority="medium",
                from_backlog="40xaf-sux70",
                set="probeprose",
                order=1,
                highest_e_allocated="01",
                author="test",
                id6="syn001",
                history=["- 2026-10-14 approved: test"],
                raw_fields={
                    "Concern": "testing leaf continuation exclusion",
                    "Scope": "tests",
                },
                body=(
                    "## Goal\n"
                    "A test orchestrator for exclusion checks.\n\n"
                    "## Child IPDs, sequence, and dependencies\n\n"
                    "| Order | Set | Id | Kind | Description | Status | Gate-Kind | Gate-Ref |\n"
                    "|---|---|---|---|---|---|---|---|\n"
                    "| 01 | syn | syn002 | standard | child 1 | executed | none | none |\n\n"
                    "## Detailed Implementation Checklist (TODO)\n\n"
                    "An unattached prose section opening paragraph\n"
                    "  with an indented continuation line that should be kept.\n\n"
                    "- [ ] E-01 Execute first task with\n"
                    "  a two-space continuation line for leaf action.\n"
                    "  - Depends on: none\n"
                    "  - Expected outcome: done with\n"
                    "    subfield continuation line that must be excluded\n\n"
                    "  Indented line after blank line that must not attach"
                ),
                text_only=True,
            )
        )
        leaf_cont = "a two-space continuation line for leaf action."
        subfield_cont = "subfield continuation line that must be excluded"
        blank_cont = "Indented line after blank line that must not attach"
        kept_prose_cont = "with an indented continuation line that should be kept."

        unattached = lint.unattached_section_prose(doc)
        payload = rs.probe_cache_payload(doc)

        # Leaf continuation is captured in e_items
        self.assertTrue(
            any(leaf_cont in item for item in payload["e_items"]),
            "Leaf continuation line must be in e_items",
        )

        # Unattached prose continuation is kept and joined
        sec_prose = unattached.get("Detailed Implementation Checklist (TODO)", "")
        self.assertIn(kept_prose_cont, sec_prose)
        self.assertIn(
            kept_prose_cont,
            payload["prose_sections"].get(
                "Detailed Implementation Checklist (TODO)", ""
            ),
        )

        # Leaf continuation, subfield continuation, and indented line after blank are excluded from unattached prose
        for text_source in (sec_prose, "\n".join(payload["prose_sections"].values())):
            self.assertNotIn(leaf_cont, text_source)
            self.assertNotIn(subfield_cont, text_source)
            self.assertNotIn(blank_cont, text_source)


@pytest.mark.livecorpus
class TestProbePayloadLiveCorpus(unittest.TestCase):
    """Livecorpus tests sweeping all orchestrators in .aw/records/plans/."""

    def test_corpus_group_a_no_op_invariants(self):
        """Group A: The five 91dud-zak19 no-op invariants (a1..a5) and composite (a6)."""
        orchs = _get_corpus_orchestrators()
        self.assertGreater(len(orchs), 0)

        # a1: ticking checkboxes
        a1_app, a1_moved = 0, 0
        for _name, t in orchs:
            d0 = rs.probe_cache_digest(t)
            t1 = re.sub(r"- \[ \] ([EV]-\d+)", r"- [x] \1", t)
            if t1 != t:
                a1_app += 1
                if rs.probe_cache_digest(t1) != d0:
                    a1_moved += 1

        # a2: observed evidence
        a2_app, a2_moved = 0, 0
        for _name, t in orchs:
            d0 = rs.probe_cache_digest(t)
            t2 = re.sub(
                r"(\s+- Observed evidence:)\s*$",
                r"\1 filled evidence for testing",
                t,
                flags=re.MULTILINE,
            )
            if t2 != t:
                a2_app += 1
                if rs.probe_cache_digest(t2) != d0:
                    a2_moved += 1

        # a3: workflow history
        a3_app, a3_moved = 0, 0
        for _name, t in orchs:
            d0 = rs.probe_cache_digest(t)
            if re.search(r"(?m)^## Workflow history\s*$", t):
                a3_app += 1
                t3 = _append_workflow_history(t)
                if rs.probe_cache_digest(t3) != d0:
                    a3_moved += 1

        # a4: execution state
        a4_app, a4_moved = 0, 0
        for _name, t in orchs:
            d0 = rs.probe_cache_digest(t)
            t4 = re.sub(
                r"- Execution state:\s*pending", "- Execution state: performed", t
            )
            if t4 != t:
                a4_app += 1
                if rs.probe_cache_digest(t4) != d0:
                    a4_moved += 1

        # a5: result
        a5_app, a5_moved = 0, 0
        for _name, t in orchs:
            d0 = rs.probe_cache_digest(t)
            t5 = re.sub(r"- Result:\s*pending", "- Result: pass", t)
            if t5 != t:
                a5_app += 1
                if rs.probe_cache_digest(t5) != d0:
                    a5_moved += 1

        # a6: composite (all 5)
        a6_app, a6_moved = 0, 0
        for _name, t in orchs:
            d0 = rs.probe_cache_digest(t)
            t6 = t
            t6 = re.sub(r"- \[ \] ([EV]-\d+)", r"- [x] \1", t6)
            t6 = re.sub(
                r"(\s+- Observed evidence:)\s*$",
                r"\1 filled evidence",
                t6,
                flags=re.MULTILINE,
            )
            t6 = _append_workflow_history(t6)
            t6 = re.sub(
                r"- Execution state:\s*pending", "- Execution state: performed", t6
            )
            t6 = re.sub(r"- Result:\s*pending", "- Result: pass", t6)
            if t6 != t:
                a6_app += 1
                if rs.probe_cache_digest(t6) != d0:
                    a6_moved += 1

        print(f"\n[Group A Invariants on {len(orchs)} orchestrators]")
        print(f"  a1 (ticked checkboxes):       applicable={a1_app}, moved={a1_moved}")
        print(f"  a2 (observed evidence):       applicable={a2_app}, moved={a2_moved}")
        print(f"  a3 (workflow history):        applicable={a3_app}, moved={a3_moved}")
        print(f"  a4 (execution state):         applicable={a4_app}, moved={a4_moved}")
        print(f"  a5 (result):                  applicable={a5_app}, moved={a5_moved}")
        print(f"  a6 (composite all 5):         applicable={a6_app}, moved={a6_moved}")

        self.assertEqual(a1_moved, 0)
        self.assertEqual(a2_moved, 0)
        self.assertEqual(a3_moved, 0)
        self.assertEqual(a4_moved, 0)
        self.assertEqual(a5_moved, 0)
        self.assertEqual(a6_moved, 0)

    def test_corpus_group_b_sensitivity_and_insensitivity(self):
        """Group B: Sensitivity on allowlisted prose (b1) and insensitivity on non-allowlisted (b2)."""
        orchs = _get_corpus_orchestrators()
        self.assertGreater(len(orchs), 0)
        hazard = (
            "\nThis orchestrator must migrate the database before any child runs.\n"
        )

        def _insert_after_heading(text: str, heading: str, addition: str) -> str | None:
            pattern = re.compile(rf"(?m)^({re.escape(heading)}[^\n]*)$")
            updated, count = pattern.subn(
                lambda m: m.group(1) + addition, text, count=1
            )
            return updated if count else None

        # b1: hazard in Cross-IPD validation and Goal
        b1_cross_app, b1_cross_moved = 0, 0
        b1_goal_app, b1_goal_moved = 0, 0
        for _name, t in orchs:
            d0 = rs.probe_cache_digest(t)
            t_cross = _insert_after_heading(t, "## Cross-IPD validation", hazard)
            if t_cross is not None:
                b1_cross_app += 1
                if rs.probe_cache_digest(t_cross) != d0:
                    b1_cross_moved += 1
            t_goal = _insert_after_heading(t, "## Goal", hazard)
            if t_goal is not None:
                b1_goal_app += 1
                if rs.probe_cache_digest(t_goal) != d0:
                    b1_goal_moved += 1

        # b2: prose edit in Open questions and Deferred
        b2_oq_app, b2_oq_moved = 0, 0
        b2_def_app, b2_def_moved = 0, 0
        for _name, t in orchs:
            d0 = rs.probe_cache_digest(t)
            t_oq = _insert_after_heading(
                t, "## Open questions", "\nShould we ask something?\n"
            )
            if t_oq is not None:
                b2_oq_app += 1
                if rs.probe_cache_digest(t_oq) != d0:
                    b2_oq_moved += 1
            t_def = _insert_after_heading(
                t, "## Deferred / out of scope", "\n- Some deferred obligation\n"
            )
            if t_def is not None:
                b2_def_app += 1
                if rs.probe_cache_digest(t_def) != d0:
                    b2_def_moved += 1

        print(f"\n[Group B Sensitivity on {len(orchs)} orchestrators]")
        print(
            f"  b1 (Cross-IPD validation hazard): applicable={b1_cross_app}, moved={b1_cross_moved}"
        )
        print(
            f"  b1 (Goal hazard):                 applicable={b1_goal_app}, moved={b1_goal_moved}"
        )
        print(
            f"  b2 (Open questions prose edit):   applicable={b2_oq_app}, moved={b2_oq_moved}"
        )
        print(
            f"  b2 (Deferred prose edit):         applicable={b2_def_app}, moved={b2_def_moved}"
        )

        self.assertEqual(b1_cross_app, b1_cross_moved)
        self.assertEqual(b1_goal_app, b1_goal_moved)
        self.assertEqual(b2_oq_moved, 0)
        self.assertEqual(b2_def_moved, 0)

    def test_corpus_group_c_identity_and_disjointness(self):
        """Group C: Identity/completeness (c1) and disjointness (c2) over all orchestrators."""
        orchs = _get_corpus_orchestrators()
        self.assertGreater(len(orchs), 0)

        # c1: payload keys and excerpt completeness
        c1_count = 0
        for _name, t in orchs:
            payload = rs.probe_cache_payload(t)
            self.assertEqual(set(payload.keys()), EXPECTED_PAYLOAD_KEYS)
            excerpt = rs.orchestrator_probe_excerpt(t)
            assert_key_completeness(payload, excerpt)
            c1_count += 1

        # c2: disjointness
        shared_lines_over_40 = 0
        shared_cells_over_25 = 0
        for _name, t in orchs:
            e_blocks = rs.e_item_action_blocks(t)
            prose_dict = lint.unattached_section_prose(t)
            for title, prose in prose_dict.items():
                for line in prose.splitlines():
                    line_str = line.strip()
                    if len(line_str) > 40 and any(
                        line_str in block for block in e_blocks
                    ):
                        shared_lines_over_40 += 1

            rows = rs.child_table_rows(t)
            allowlisted_prose = "\n".join(
                prose
                for sec, prose in prose_dict.items()
                if sec in rs.PROBE_PROSE_SECTIONS
            )
            for row in rows:
                for cell in row:
                    c = str(cell).strip()
                    if len(c) > 25 and c in allowlisted_prose:
                        shared_cells_over_25 += 1

        print(f"\n[Group C Identity and Disjointness on {len(orchs)} orchestrators]")
        print(f"  c1 (key identity and completeness): checked={c1_count}")
        print(f"  c2 (shared prose lines > 40 chars): {shared_lines_over_40}")
        print(f"  c2 (shared table cells > 25 chars): {shared_cells_over_25}")

        self.assertEqual(c1_count, len(orchs))
        self.assertEqual(shared_lines_over_40, 0)
        self.assertEqual(shared_cells_over_25, 0)
