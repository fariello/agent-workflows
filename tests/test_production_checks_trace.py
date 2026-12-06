"""Unit tests for the requirement-ID parser and SPEC-PLAN-TRACE verifier.

Covers:
- IPD 49cod-cab33 E-03, E-04, E-05, E-06, E-08
- Spec 72wad-nit19 AC-1, AC-2, AC-3, AC-5, AC-6, AC-7, AC-9
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agent_workflows import config
from agent_workflows import production_checks as pc
from agent_workflows.migrations import chain as _chain
from tests.record_builder import RecordBuilder, assert_field


class TestSpecRequirementIdParser(unittest.TestCase):
    """Unit tests for the pure spec-side requirement-ID parser (E-03 / E-04 / AC-1 / AC-2)."""

    def test_shape_7ckptx(self):
        """Cover 50wuq-buw14 shape: R<n>.<n> requirements with bare unpadded A<n>. acceptance IDs."""
        text = """# Spec: 50wuq-buw14 fixture
## 1. Requirements
R1.1 For an isolated turn, cwd is workspace.
R1.2 The prompt MUST NOT contain absolute paths.
R2.1 Collection MUST be a copy.
- R3.3a AMENDED maintainer decision.

## 2. Acceptance Criteria
- A1. Build an isolated prompt from BOTH drivers.
- A2. Build a NON-isolated prompt.
- A5b. COLLECTION IS RECORDED.
- A7b-1. Test with no target.
- A10. Unanswered permission request.
"""
        req_ids, ac_ids = pc.parse_spec_requirement_ids(text)
        self.assertEqual(
            req_ids,
            {"R1.1", "R1.2", "R2.1", "R3.3a"},
        )
        self.assertEqual(
            ac_ids,
            {"A1", "A2", "A5b", "A7b-1", "A10"},
        )
        # Disjoint sets (AC-1)
        self.assertTrue(req_ids.isdisjoint(ac_ids))

    def test_shape_6m4kow(self):
        """Cover 52put-kuc22 shape: hyphenated, zero-padded acceptance IDs (- **A-01**)."""
        text = """# Spec: 52put-kuc22 fixture
- R-01 Review findings subject types.
- R-02 Conforming review.

## Acceptance Criteria
- **A-01** (R-06) A spec at to-review can be reviewed.
- **A-02** (R-03) aw check all reports no dangling.
- **A-11** (R-10) Workflow shape decision is recorded.
"""
        req_ids, ac_ids = pc.parse_spec_requirement_ids(text)
        self.assertEqual(req_ids, {"R-01", "R-02"})
        self.assertEqual(ac_ids, {"A-01", "A-02", "A-11"})
        self.assertTrue(req_ids.isdisjoint(ac_ids))

    def test_shape_w15vzb(self):
        """Cover 43hub-hab25 shape: hyphenated, unpadded acceptance IDs (- **A-1**)."""
        text = """# Spec: 43hub-hab25 fixture
- R-1 Role name outside vocabulary is refused.
- R-2 Inline model string.

## Acceptance Criteria
- **A-1** (R-1, R-2) A role name outside vocabulary is refused.
- **A-2** (R-3) A role value is invalid.
- **A-12** (Section 6) Populated role map.
"""
        req_ids, ac_ids = pc.parse_spec_requirement_ids(text)
        self.assertEqual(req_ids, {"R-1", "R-2"})
        self.assertEqual(ac_ids, {"A-1", "A-2", "A-12"})
        self.assertTrue(req_ids.isdisjoint(ac_ids))

    def test_shape_z7nbn1(self):
        """Cover 52zoy-zeg35 shape: bare dotted paragraph numbers (FORM B) -> empty req set (OQ-04)."""
        text = """# Spec: 52zoy-zeg35 fixture
## 1. The architecture
1.1 There is ONE universal artifact selector.
1.2 There is ONE action table.
1.3 A runner MUST check every selected artifact.
1.4 A runner MUST verify declared dependencies.
"""
        req_ids, ac_ids = pc.parse_spec_requirement_ids(text)
        self.assertEqual(req_ids, set())
        self.assertEqual(ac_ids, set())

    def test_shape_25kzda(self):
        """Cover 76hik-sih74 shape: section-addressed handles (FORM C) -> empty req set (OQ-04)."""
        text = """# Spec: 76hik-sih74 fixture
## 1. Introduction
### 1.1 Scope
### 1.2 Verification
## 2. Deterministic execution
"""
        req_ids, ac_ids = pc.parse_spec_requirement_ids(text)
        self.assertEqual(req_ids, set())
        self.assertEqual(ac_ids, set())

    def test_shape_77tr3o(self):
        """Cover 95mon-hep29 shape: requirements declared, but NO acceptance section."""
        text = """# Spec: 95mon-hep29 fixture
- R-1 Set completeness is evaluated on disk.
- R-2 Retirement is gated on children executed.
- R-13 Orchestrator readiness check.
"""
        req_ids, ac_ids = pc.parse_spec_requirement_ids(text)
        self.assertEqual(req_ids, {"R-1", "R-2", "R-13"})
        self.assertEqual(ac_ids, set())

    def test_shape_89xjll_and_all_admitted_families(self):
        """Cover all admitted FORM A families (R, F, G, I, C, P, T, B, H) and AC prefixes (AC, A)."""
        text = """# Spec: All admitted families
| ID | Requirement | Detail |
| R-1 | Requirement one | detail |
| F-01 | Functional requirement | detail |
| G1 | Goal requirement | detail |
| I-1 | Invariant requirement | detail |
| C-1 | Constraint requirement | detail |
| P-1 | Policy requirement | detail |
| T1 | Technical requirement | detail |
| B1 | Behavioral requirement | detail |
| H1 | Hygiene requirement | detail |
| N1 | Normative item should be excluded from TRACE | detail |

| ID | Covers | Criterion | Evidence |
| AC-1 | R-1 | Acceptance criterion 1 | ev |
| AC-2 | F-01 | Acceptance criterion 2 | ev |
| A-01 | G1 | Acceptance criterion 3 | ev |
"""
        req_ids, ac_ids = pc.parse_spec_requirement_ids(text)
        # N1 must be EXCLUDED per OQ-04
        self.assertNotIn("N1", req_ids)
        self.assertEqual(
            req_ids,
            {"R-1", "F-01", "G1", "I-1", "C-1", "P-1", "T1", "B1", "H1"},
        )
        self.assertEqual(ac_ids, {"AC-1", "AC-2", "A-01"})
        self.assertTrue(req_ids.isdisjoint(ac_ids))

    def test_declaration_site_negatives(self):
        """Negative tests for mentions vs declarations (spec 72wad-nit19 Section 4.1 / AC-2)."""
        text = """# Spec: Mentions test
- R-1 Declared requirement.

This paragraph mentions R-2 mid-sentence, which must not be extracted.
Also mentions (see R-3 in parens) and (AC-1 in parens).
Referencing `95mon-hep29` R-5 is an external citation.
Another external citation: spec 76hik-sih74 A1 resolution.

Paragraph line 1 is introductory.
R-4 is at the start of paragraph line 2, so it is a continuation mention!

```markdown
- R-5 inside a fenced code block
- AC-2 inside code block
```

And table cell references:
| ID | Requirement |
| R-6 | Citations like R-7 and AC-3 in the text cell are mentions |
"""
        req_ids, ac_ids = pc.parse_spec_requirement_ids(text)
        self.assertEqual(req_ids, {"R-1", "R-6"})
        self.assertEqual(ac_ids, set())
        for mention in ["R-2", "R-3", "R-4", "R-5", "R-7", "AC-1", "AC-2", "AC-3"]:
            self.assertNotIn(mention, req_ids)
            self.assertNotIn(mention, ac_ids)

    def test_marker_parsing(self):
        """Test parsing of [Should], [Optional], and [Deferred] markers (spec 72wad-nit19 Section 3.3 / AC-9)."""
        text = """# Spec: Markers test
- R-1 `[Optional]` Optional requirement.
- R-2 [Should] Should requirement.
- R-3 [Deferred] Staged requirement.
- **R-4** `[Deferred]` Another staged requirement.
- R-5 Mandatory requirement.
| R-6 | [Deferred] Table staged requirement |
| R-7 | A requirement mentioning [Deferred] in description is NOT deferred |

## Acceptance Criteria
- AC-1 [Deferred] Deferred acceptance.
- AC-2 [Should] Should has no effect on acceptance criterion.
- AC-3 Mandatory acceptance.
"""
        req_ids, ac_ids = pc.parse_spec_requirement_ids(text)
        markers = pc.parse_spec_id_markers(text)

        self.assertEqual(markers.get("R-1"), "Optional")
        self.assertEqual(markers.get("R-2"), "Should")
        self.assertEqual(markers.get("R-3"), "Deferred")
        self.assertEqual(markers.get("R-4"), "Deferred")
        self.assertIsNone(markers.get("R-5"))
        self.assertEqual(markers.get("R-6"), "Deferred")
        # R-7 description mentioned [Deferred], but marker was not immediately after ID:
        self.assertIsNone(markers.get("R-7"))

        # For acceptance, only Deferred is valid; Should has no effect
        self.assertEqual(markers.get("AC-1"), "Deferred")
        self.assertIsNone(markers.get("AC-2"))
        self.assertIsNone(markers.get("AC-3"))


class TestCutoverAndGrandfathering(unittest.TestCase):
    """Unit tests for the cutover mechanism and grandfathering (E-06 / AC-3)."""

    def test_cutover_date_comparison(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            # Before cutover -> grandfathered
            self.assertFalse(
                pc.spec_requires_requirement_ids(
                    "20260930-old-01-old-spec.spec.md", repo_root=repo
                )
            )
            # On cutover -> bound
            self.assertTrue(
                pc.spec_requires_requirement_ids(
                    "20261001-new-01-new-spec.spec.md", repo_root=repo
                )
            )
            # After cutover -> bound
            self.assertTrue(
                pc.spec_requires_requirement_ids(
                    "20261015-new-01-new-spec.spec.md", repo_root=repo
                )
            )
            # No date in filename -> grandfathered
            self.assertFalse(
                pc.spec_requires_requirement_ids(
                    "legacy-spec-without-date.spec.md", repo_root=repo
                )
            )

    def test_module_fallback_when_config_and_installs_absent(self):
        """Demonstrate module fallback constant is reached in a fresh clone (PR-003 / AC-3)."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            # repo has no .aw/config/project.json and no installs.jsonl
            cutover_resolved = config.resolve_cutover_date(repo, "spec_requirement_ids")
            self.assertIsNone(cutover_resolved)

            # spec_requires_requirement_ids uses module fallback constant
            self.assertEqual(pc.SPEC_REQUIREMENT_IDS_CUTOVER_DATE, "20261001")
            self.assertTrue(
                pc.spec_requires_requirement_ids(
                    "20261001-spec-01-spec.spec.md", repo_root=repo
                )
            )
            self.assertFalse(
                pc.spec_requires_requirement_ids(
                    "20260920-spec-01-spec.spec.md", repo_root=repo
                )
            )


class TestSpecPlanTraceVerifier(unittest.TestCase):
    """Direct unit tests for spec_plan_trace verifier (E-05 / E-08 / AC-4..AC-9)."""

    def _create_spec(
        self, repo: Path, id6: str, content: str, filename_date: str = "20261001"
    ) -> Path:
        _chain.write_metadata_schema(repo, 2)
        body = content
        h1_idx = body.find("\n# ")
        if h1_idx != -1:
            body = body[h1_idx + 1 :]
        elif body.startswith("---"):
            parts = body.split("---", 2)
            if len(parts) == 3:
                body = parts[2].lstrip("\n")
        when = f"{filename_date[:4]}-{filename_date[4:6]}-{filename_date[6:8]}"
        return RecordBuilder(repo).materialize(
            "spec",
            id6=id6,
            fields={
                "status": "approved",
                "title": "Spec",
                "created_day": when,
            },
            body=body,
            destination=f"specs/approved/{filename_date}-{id6}-01-{id6}-test.spec.md",
        )

    def _create_plan(
        self,
        repo: Path,
        plan_id6: str,
        spec_id6: str,
        e_items: list[str],
        v_items: list[str],
        bucket: str = "pending",
        kind: str = "child",
    ) -> Path:
        _chain.write_metadata_schema(repo, 2)
        e_lines = []
        for i, text in enumerate(e_items, 1):
            e_lines.append(
                f"- [ ] E-{i:02d} {text}\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending"
            )

        v_lines = []
        for i, text in enumerate(v_items, 1):
            v_lines.append(
                f"- [ ] V-{i:02d} {text}\n  - Required evidence: check\n  - Observed evidence:\n  - Result: pending"
            )

        e_section = "\n\n".join(e_lines) if e_lines else "- [ ] E-01 placeholder"
        v_section = "\n\n".join(v_lines) if v_lines else "- [ ] V-01 placeholder"
        plan_status = "to-review" if bucket == "pending" else bucket

        return RecordBuilder(repo).materialize(
            "ipd",
            id6=plan_id6,
            fields={
                "status": plan_status,
                "plan_role": kind,
                "title": f"Test Plan {plan_id6}",
                "author": "tester",
                "set": "set01",
                "order": 1,
                "priority": "medium",
                "work_kind": "chore",
                "scope_paths": "README.md",
                "from_spec": spec_id6,
                "created_day": "2026-10-01",
            },
            body=f"# IPD: Test Plan {plan_id6}\n\n## Goal\nGoal for {plan_id6}\n\n## Detailed Implementation Checklist (TODO)\n### Task group 1\n{e_section}\n\n## Validation and cross-check (verify before reporting done)\n{v_section}\n",
            destination=f"plans/{bucket}/20261001-set-01-{plan_id6}-test.ipd.md",
        )

    def test_full_coverage_passes(self):
        """Case (i): Produced plan cites every mandatory requirement and acceptance criterion -> PASS."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="spc001",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body=(
                    "- R-1 First requirement.\n"
                    "- R-2 Second requirement.\n\n"
                    "## Acceptance Criteria\n"
                    "- AC-1 First acceptance criterion."
                ),
                text_only=True,
            )
            self._create_spec(repo, "spc001", spec_content)
            plan = self._create_plan(
                repo,
                "pln001",
                "spc001",
                e_items=[
                    "Implements `spc001` R-1",
                    "Implements spc001 R-2",
                ],
                v_items=[
                    "Validates `spc001` AC-1",
                ],
            )
            findings = pc.spec_plan_trace(
                repo, "spc001", [plan], host="oc", run_id="run123"
            )
            self.assertEqual(findings, [])
            self.assertIsNone(pc.spec_plan_trace_vacuity(repo, "spc001"))

    def test_missing_requirement_fails(self):
        """Case (ii): Produced plan omits one mandatory requirement -> FAILS with SPEC-PLAN-TRACE."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="spc001",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body=(
                    "- R-1 First requirement.\n"
                    "- R-2 Second requirement.\n\n"
                    "## Acceptance Criteria\n"
                    "- AC-1 First acceptance criterion."
                ),
                text_only=True,
            )
            self._create_spec(repo, "spc001", spec_content)
            plan = self._create_plan(
                repo,
                "pln001",
                "spc001",
                e_items=[
                    "Implements `spc001` R-1 only",
                ],
                v_items=[
                    "Validates `spc001` AC-1",
                ],
            )
            findings = pc.spec_plan_trace(
                repo, "spc001", [plan], host="oc", run_id="run123"
            )
            self.assertEqual(len(findings), 1)
            code, target, msg = findings[0]
            self.assertEqual(code, "SPEC-PLAN-TRACE")
            self.assertEqual(target, "pln001")
            self.assertIn("R-2", msg)
            self.assertIn(
                "[SPEC-PLAN-TRACE] Generated IPD pln001 does not cover spec items: R-2",
                msg,
            )
            self.assertIn("aw oc run resume run123", msg)

    def test_missing_acceptance_criterion_fails(self):
        """Produced plan omits one acceptance criterion -> FAILS with SPEC-PLAN-TRACE."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="spc001",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body=(
                    "- R-1 First requirement.\n\n"
                    "## Acceptance Criteria\n"
                    "- AC-1 First acceptance criterion.\n"
                    "- AC-2 Second acceptance criterion."
                ),
                text_only=True,
            )
            self._create_spec(repo, "spc001", spec_content)
            plan = self._create_plan(
                repo,
                "pln001",
                "spc001",
                e_items=[
                    "Implements `spc001` R-1",
                ],
                v_items=[
                    "Validates `spc001` AC-1 only",
                ],
            )
            findings = pc.spec_plan_trace(
                repo, "spc001", [plan], host="oc", run_id="run123"
            )
            self.assertEqual(len(findings), 1)
            self.assertIn("AC-2", findings[0][2])

    def test_grandfathered_spec_passes_vacuously(self):
        """Case (iii): Grandfathered spec predating cutover PASSES even with uncovered ids."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="spcold",
                title="Spec",
                when="2026-09-15",
                status="approved",
                body="- R-1 Requirement.\n- AC-1 Criterion.",
                text_only=True,
            )
            # Dated 20260915 < 20261001 cutover
            self._create_spec(repo, "spcold", spec_content, filename_date="20260915")
            plan = self._create_plan(
                repo,
                "pln001",
                "spcold",
                e_items=["Does unrelated work"],
                v_items=["Validates unrelated work"],
            )
            findings = pc.spec_plan_trace(
                repo, "spcold", [plan], host="oc", run_id="run123"
            )
            self.assertEqual(findings, [])
            self.assertEqual(
                pc.spec_plan_trace_vacuity(repo, "spcold"), "grandfathered"
            )

    def test_no_declared_ids_passes_vacuously(self):
        """Post-cutover spec declaring no traceable IDs PASSES vacuously."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="sp0001",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body="Prose description with no requirement IDs.",
                raw_fields={"Id": "spnoid"},
                text_only=True,
            )
            self._create_spec(repo, "spnoid", spec_content)
            plan = self._create_plan(
                repo,
                "pln001",
                "spnoid",
                e_items=["Does work"],
                v_items=["Validates work"],
            )
            findings = pc.spec_plan_trace(
                repo, "spnoid", [plan], host="oc", run_id="run123"
            )
            self.assertEqual(findings, [])
            self.assertEqual(pc.spec_plan_trace_vacuity(repo, "spnoid"), "no-ids")

    def test_no_acceptance_section_passes_with_requirements_only(self):
        """Spec declaring requirements but no acceptance section cannot fail acceptance half."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="sp0001",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body="- R-1 Requirement one.",
                raw_fields={"Id": "spnoac"},
                text_only=True,
            )
            self._create_spec(repo, "spnoac", spec_content)
            plan = self._create_plan(
                repo,
                "pln001",
                "spnoac",
                e_items=["Implements `spnoac` R-1"],
                v_items=["General validation"],
            )
            findings = pc.spec_plan_trace(
                repo, "spnoac", [plan], host="oc", run_id="run123"
            )
            self.assertEqual(findings, [])

    def test_optional_and_deferred_requirements(self):
        """[Optional] and [Deferred] requirements are excluded from coverage (AC-9)."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="spcopt",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body=(
                    "- R-1 Mandatory requirement.\n"
                    "- R-2 `[Optional]` Optional requirement.\n"
                    "- R-3 [Deferred] Staged requirement.\n\n"
                    "## Acceptance Criteria\n"
                    "- AC-1 Mandatory acceptance.\n"
                    "- AC-2 [Deferred] Staged acceptance."
                ),
                text_only=True,
            )
            self._create_spec(repo, "spcopt", spec_content)
            plan = self._create_plan(
                repo,
                "pln001",
                "spcopt",
                e_items=["Implements `spcopt` R-1 and cites `spcopt` R-3"],
                v_items=["Validates `spcopt` AC-1"],
            )
            findings = pc.spec_plan_trace(
                repo, "spcopt", [plan], host="oc", run_id="run123"
            )
            self.assertEqual(findings, [])
            # Citing deferred R-3 is not an unknown reference
            # Vacuity is None (it is a real pass, marked partial)
            self.assertIsNone(pc.spec_plan_trace_vacuity(repo, "spcopt"))
            # spec_plan_trace_deferred lists both deferred IDs
            self.assertEqual(
                pc.spec_plan_trace_deferred(repo, "spcopt"), ["AC-2", "R-3"]
            )

    def test_unknown_reference_fails(self):
        """Case (vii): Plan cites an id not declared by the producing spec -> fails (3rd conjunct)."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="spc001",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body=(
                    "- R-1 First requirement.\n\n"
                    "## Acceptance Criteria\n"
                    "- AC-1 First acceptance criterion."
                ),
                text_only=True,
            )
            self._create_spec(repo, "spc001", spec_content)
            plan = self._create_plan(
                repo,
                "pln001",
                "spc001",
                e_items=[
                    "Implements `spc001` R-1 and `spc001` R-99",
                ],
                v_items=[
                    "Validates `spc001` AC-1",
                ],
            )
            findings = pc.spec_plan_trace(
                repo, "spc001", [plan], host="oc", run_id="run123"
            )
            self.assertEqual(len(findings), 1)
            self.assertIn("R-99", findings[0][2])

    def test_other_spec_mention_and_unqualified_token_ignored(self):
        """Plan citing another spec or unqualified tokens does NOT trigger unknown reference."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="spc001",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body=(
                    "- R-1 First requirement.\n\n"
                    "## Acceptance Criteria\n"
                    "- AC-1 First acceptance criterion."
                ),
                text_only=True,
            )
            self._create_spec(repo, "spc001", spec_content)
            plan = self._create_plan(
                repo,
                "pln001",
                "spc001",
                e_items=[
                    "Implements `spc001` R-1. Mentions `95mon-hep29` R-5 and plan finding F-03 and P16.",
                ],
                v_items=[
                    "Validates `spc001` AC-1. Mentions AC-99 unqualified.",
                ],
            )
            findings = pc.spec_plan_trace(
                repo, "spc001", [plan], host="oc", run_id="run123"
            )
            self.assertEqual(findings, [])

    def test_unqualified_citation_of_real_requirement_does_not_cover(self):
        """Unqualified token naming a real requirement does not cover it (Section 6.2b)."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="spc001",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body="- R-1 First requirement.",
                text_only=True,
            )
            self._create_spec(repo, "spc001", spec_content)
            plan = self._create_plan(
                repo,
                "pln001",
                "spc001",
                e_items=[
                    "Implements R-1 without qualifying with spec id6",
                ],
                v_items=["Validation"],
            )
            findings = pc.spec_plan_trace(
                repo, "spc001", [plan], host="oc", run_id="run123"
            )
            self.assertEqual(len(findings), 1)
            self.assertIn("R-1", findings[0][2])

    def test_orchestrator_child_tracking_rows_contribute_no_failure(self):
        """Orchestrator plan in the set with child-tracking rows does not cause failure."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="sp0001",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body=(
                    "- R-1 Requirement one.\n\n"
                    "## Acceptance Criteria\n"
                    "- AC-1 Acceptance one."
                ),
                raw_fields={"Id": "sporch"},
                text_only=True,
            )
            self._create_spec(repo, "sporch", spec_content)
            # Orchestrator plan
            orch_plan = self._create_plan(
                repo,
                "orch01",
                "sporch",
                e_items=["CONFIRM child1 REACHED executed"],
                v_items=["Check child1 status"],
                kind="orchestrator",
            )
            # Child plan covering R-1 and AC-1
            child_plan = self._create_plan(
                repo,
                "chld01",
                "sporch",
                e_items=["Implements `sporch` R-1"],
                v_items=["Validates `sporch` AC-1"],
            )
            findings = pc.spec_plan_trace(
                repo, "sporch", [orch_plan, child_plan], host="oc", run_id="run123"
            )
            self.assertEqual(findings, [])

    def test_pooled_coverage_across_plans(self):
        """Coverage pooled across multiple plans: plan 1 covers R-1, plan 2 covers R-2 (AC-4)."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="sp0001",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body=(
                    "- R-1 Requirement one.\n"
                    "- R-2 Requirement two.\n\n"
                    "## Acceptance Criteria\n"
                    "- AC-1 Acceptance one."
                ),
                raw_fields={"Id": "sppool"},
                text_only=True,
            )
            self._create_spec(repo, "sppool", spec_content)
            plan1 = self._create_plan(
                repo,
                "pln001",
                "sppool",
                e_items=["Implements `sppool` R-1"],
                v_items=["No AC"],
            )
            plan2 = self._create_plan(
                repo,
                "pln002",
                "sppool",
                e_items=["Implements `sppool` R-2"],
                v_items=["Validates `sppool` AC-1"],
            )
            findings = pc.spec_plan_trace(
                repo, "sppool", [plan1, plan2], host="oc", run_id="run123"
            )
            self.assertEqual(findings, [])

    def test_executed_linked_plan_contributes_coverage(self):
        """A previously executed linked plan in executed/ contributes coverage (AC-4)."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="sp0001",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body="- R-1 Requirement one.\n- R-2 Requirement two.",
                raw_fields={"Id": "spexec"},
                text_only=True,
            )
            self._create_spec(repo, "spexec", spec_content)
            # Create an executed linked plan covering R-1
            self._create_plan(
                repo,
                "px0001",
                "spexec",
                e_items=["Implements `spexec` R-1"],
                v_items=["Validation"],
                bucket="executed",
            )
            # New plan covers only R-2
            new_plan = self._create_plan(
                repo,
                "pn0001",
                "spexec",
                e_items=["Implements `spexec` R-2"],
                v_items=["Validation"],
                bucket="pending",
            )
            findings = pc.spec_plan_trace(
                repo, "spexec", [new_plan], host="oc", run_id="run123"
            )
            self.assertEqual(findings, [])

    def test_superseded_linked_plan_does_not_contribute_coverage(self):
        """A superseded linked plan does NOT contribute coverage (AC-4)."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="spcsup",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body="- R-1 Requirement one.\n- R-2 Requirement two.",
                text_only=True,
            )
            self._create_spec(repo, "spcsup", spec_content)
            # Superseded plan covering R-1
            self._create_plan(
                repo,
                "ps0001",
                "spcsup",
                e_items=["Implements `spcsup` R-1"],
                v_items=["Validation"],
                bucket="superseded",
            )
            # New plan covers only R-2
            new_plan = self._create_plan(
                repo,
                "pn0001",
                "spcsup",
                e_items=["Implements `spcsup` R-2"],
                v_items=["Validation"],
                bucket="pending",
            )
            findings = pc.spec_plan_trace(
                repo, "spcsup", [new_plan], host="oc", run_id="run123"
            )
            self.assertEqual(len(findings), 1)
            self.assertIn("R-1", findings[0][2])

    def test_subfield_citation_is_recognized(self):
        """A citation in Expected outcome sub-field counts as covering the requirement (PR-002)."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            spec_content = RecordBuilder().spec(
                id6="spcsub",
                title="Spec",
                when="2026-10-01",
                status="approved",
                body="- R-1 Requirement one.",
                text_only=True,
            )
            self._create_spec(repo, "spcsub", spec_content)
            plan_path = RecordBuilder(repo).materialize(
                "ipd",
                id6="psub01",
                fields={
                    "status": "to-review",
                    "plan_role": "child",
                    "title": "Test Plan psub01",
                    "author": "tester",
                    "set": "set01",
                    "order": 1,
                    "priority": "medium",
                    "work_kind": "chore",
                    "scope_paths": "README.md",
                    "from_spec": "spcsub",
                    "created_day": "2026-10-01",
                },
                body="# IPD: Test Plan psub01\n\n## Goal\nGoal\n\n## Detailed Implementation Checklist (TODO)\n### Task group 1\n- [ ] E-01 Perform implementation\n  - Depends on: none\n  - Expected outcome: Satisfies `spcsub` R-1 completely\n  - Execution state: pending\n\n## Validation and cross-check (verify before reporting done)\n- [ ] V-01 Validate\n  - Required evidence: check\n  - Observed evidence:\n  - Result: pending\n",
                destination="plans/pending/20261001-set-01-psub01-test.ipd.md",
            )
            findings = pc.spec_plan_trace(
                repo, "spcsub", [plan_path], host="oc", run_id="run123"
            )
            self.assertEqual(findings, [])


class TestSpecDeferredImplementedGate(unittest.TestCase):
    """Behavioral tests for the Deferred-ID implemented transition gate (72wad-nit19 R-9 / AC-10)."""

    def setUp(self):
        import subprocess

        self.td = tempfile.TemporaryDirectory()
        self.repo = Path(self.td.name)
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=self.repo, check=True)
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"],
            cwd=self.repo,
            check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Tester"], cwd=self.repo, check=True
        )

        _chain.write_metadata_schema(self.repo, 2)
        (self.repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")

        # Create an executed IPD to cite as evidence
        self.evidence_path = RecordBuilder(self.repo).plan(
            id6="49cod-cab33",
            set="reqids",
            order=2,
            when="2026-10-01",
            status="executed",
            disposition="executed",
            slug="test",
        )
        assert isinstance(self.evidence_path, Path)

        # Create an implementing spec declaring R-1, R-3 [Deferred], AC-1, and AC-2 [Deferred]
        self.spec_path = RecordBuilder(self.repo).spec(
            id6="tst001",
            title="Deferred Gate Test",
            when="2026-10-01",
            status="implementing",
            disposition="implementing",
            slug="deferred-gate",
            history=["- 2026-10-01 implementing (tester): stage planned"],
            body=(
                "## 1. Requirements\n"
                "- R-1 Mandatory requirement one.\n"
                "- R-3 [Deferred] Deferred requirement three.\n\n"
                "## 2. Acceptance Criteria\n"
                "- AC-1 Mandatory acceptance one.\n"
                "- AC-2 [Deferred] Deferred acceptance two."
            ),
            graduated_to="reqids",
        )
        assert isinstance(self.spec_path, Path)
        self.spec_content = self.spec_path.read_text(encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=self.repo, check=True)
        subprocess.run(
            ["git", "commit", "-qm", "initial state"], cwd=self.repo, check=True
        )

    def tearDown(self):
        self.td.cleanup()

    def test_specs_run_set_refuses_when_deferred_ids_declared(self):
        import argparse
        import contextlib
        import io
        import subprocess
        from agent_workflows import specs

        orig_bytes = self.spec_path.read_bytes()
        args = argparse.Namespace(
            status="implemented",
            path=str(self.spec_path),
            args=None,
            dir=str(self.repo),
            evidence=str(self.evidence_path.relative_to(self.repo)),
            yes=True,
            no_commit=True,
            message="Test transition",
            by_human=True,
            actor="aw specs",
            _verb_label="aw specs set",
            agent=False,
            as_agent=False,
            json=False,
        )
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = specs.run_set(args)
        out = buf.getvalue()
        self.assertEqual(rc, 1)
        self.assertIn("AC-2", out)
        self.assertIn("R-3", out)
        self.assertEqual(self.spec_path.read_bytes(), orig_bytes)
        st = subprocess.run(
            ["git", "status", "--short"],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        self.assertEqual(st.strip(), "")

    def test_spec_set_refuses_when_deferred_ids_declared(self):
        import contextlib
        import io
        import subprocess
        from agent_workflows import cli, status_set

        orig_bytes = self.spec_path.read_bytes()
        parser = cli._build_parser()
        args = parser.parse_args(
            [
                "specs",
                "set",
                "implemented",
                "tst001",
                "--evidence",
                str(self.evidence_path.relative_to(self.repo)),
                "--yes",
                "--no-commit",
                "--message",
                "Test transition",
                "--by-human",
                "--dir",
                str(self.repo),
            ]
        )
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = status_set.run_set_command(
                ["implemented", "tst001"],
                scoped_type="specs",
                repo_root=self.repo,
                args=args,
            )
        out = buf.getvalue()
        self.assertEqual(rc, 1)
        self.assertIn("AC-2", out)
        self.assertIn("R-3", out)
        self.assertEqual(self.spec_path.read_bytes(), orig_bytes)
        st = subprocess.run(
            ["git", "status", "--short"],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        self.assertEqual(st.strip(), "")

    def test_transition_succeeds_after_deferred_markers_removed(self):
        import contextlib
        import io
        import subprocess
        from agent_workflows import cli, status_set

        clean_content = self.spec_content.replace(" [Deferred]", "")
        self.spec_path.write_text(clean_content, encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=self.repo, check=True)
        subprocess.run(
            ["git", "commit", "-qm", "remove deferred markers"],
            cwd=self.repo,
            check=True,
        )

        parser = cli._build_parser()
        args = parser.parse_args(
            [
                "specs",
                "set",
                "implemented",
                "tst001",
                "--evidence",
                str(self.evidence_path.relative_to(self.repo)),
                "--yes",
                "--no-commit",
                "--message",
                "Implemented",
                "--by-human",
                "--dir",
                str(self.repo),
            ]
        )
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = status_set.run_set_command(
                ["implemented", "tst001"],
                scoped_type="specs",
                repo_root=self.repo,
                args=args,
            )
        self.assertEqual(rc, 0)
        self.assertFalse(self.spec_path.exists())
        implemented_path = (
            self.repo
            / ".aw"
            / "records"
            / "specs"
            / "implemented"
            / self.spec_path.name
        )
        self.assertTrue(implemented_path.exists())
        assert_field(implemented_path, "status", "implemented")


if __name__ == "__main__":
    unittest.main()
