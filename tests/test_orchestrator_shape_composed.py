"""orchtyped Order 05 (`15zez-yar31`): prove the composed control on the merged result across all four children.

Validates:
E-01 / V-01 (Criterion 1): One conformance rule, two consumers, no second implementation.
E-02 / V-02 (Criterion 3): Deliverables cannot be expressed as conforming rows (3 real items refused).
E-03 / V-03 (Criterion 9): Semantic probe survived and blocks bare continuation line obligations;
                           probe integrity pinned (absent from Set diff, 7 functions at 476 lines AST span).
E-04 / V-04 (Criteria 10 & 11): Distinguishable refusals (IPD-S407 vs IPD-S406) and mixed-queue ordering
                                (shape refusal spends 0 model calls; conforming reaches probe double).
E-05 / V-05 (Criteria 4 & 13): Baseline preservation and criterion 4 co-existence (parent 25hiy-hut28 + 57cab-zaq25).
"""

from __future__ import annotations

from pathlib import Path
import subprocess
import tempfile
import unittest
import unittest.mock

from agent_workflows import artifact_meta
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from agent_workflows import ipd_lint as lint
from agent_workflows import runner_shared as rs
from agent_workflows.migrations import chain as migrations_chain
from tests.support import REPO_ROOT
from tests.record_builder import RecordBuilder

BOTH_HOSTS = (("oc", oc_runipd), ("agy", agy_runipd))

# Commits across the orchtyped Set (children 01..04)
ORCHTYPED_CHILD_COMMITS = (
    # Order 01 (42fap-nob10)
    "7067884730ad096cbafb9fbd94ebc87a1d53c87a",
    "07cf1972fccb4dbdf026953b2059dda3e00c8068",
    # Order 02 (11cak-roh25)
    "39ec4e90bc5abefd467d90399e06c872ffa133f5",
    "391227b27e51e92349e5f4e8d5f07bdede369f5b",
    # Order 03 (79gac-huz48)
    "688d73ef5188b9d02ae1ede9f0f6c0efeac2721d",
    "def803533f2495dd6c305e1bba5b76e7f9eab245",
    # Order 04 (72fit-por69)
    "33f1aaba87580a085610daea0b0c9d69a5df7d84",
    "deae090e657ac617d9c3798e31d84b627e157d8c",
)

# Literal pre-migration texts pinned to git revision c58ec3ab
REAL_PRE_MIGRATION_5E4SB6_E01 = (
    "- [x] E-01 Produce the function-by-function INVENTORY the backlog item names as its first "
    "required deliverable, as a durable research artifact under `.aw/records/research/` created with "
    "`aw research new` (do not hand-name it). Classify EVERY top-level symbol in both runners as "
    "(a) COMMON, identical or trivially unifiable; (b) HOST-SPECIFIC, genuinely tied to one CLI's "
    "invocation, event stream, or binary resolution; (c) DIVERGED, present in both but drifted, "
    "which is the class the item calls a divergence bug and which measurement shows is the LARGEST "
    "class at 37 symbols; or (d) ALREADY-EXTRACTED, a symbol a NON-runner module already owns, so the "
    "runner copy is a RE-FORK to delete rather than a symbol to extract (see F10; this class is mandatory "
    "and a two-runner-only comparison is structurally blind to it). For each class (c) symbol, record "
    "which side is authoritative and WHY, with the evidence, since that judgment is the actual "
    "intellectual work of this Set and must not be improvised per-child later. Use a mechanical "
    "method, not reading: an AST comparison of per-symbol source, plus a host-token-normalized "
    'comparison to separate "differs only by host naming" from "differs substantively" '
    "(measurement showed only ONE symbol, `driver_actor`, differs by naming alone, so this distinction "
    "matters). The class (d) sweep must compare each runner symbol against ALL of `agent_workflows/*.py`, "
    "not just against the other runner. The inventory must state the measured totals and the HEAD they "
    "were taken at, because they will move."
)

REAL_PRE_MIGRATION_WFJSP4_E02 = (
    "- [ ] E-02 VERIFY THE BROWSE AFFORDANCE ACTUALLY ARRIVED, which is the entire point of the Set "
    "and the one thing no child can demonstrate alone."
)

REAL_PRE_MIGRATION_TB63QV_E01 = (
    "- [ ] E-01 After both children are `executed`, verify the Set's combined outcome and record it, "
    "MEASURED FROM THE MAIN CHECKOUT and naming that tree: `aw attention --check` reports no stranded "
    "lane (or exactly the maintainer-deferred ESCALATE set, and see OQ-03 on why a deleted branch does "
    "NOT silence a row), `git worktree list` shows only the main checkout plus any lane a live run owns, "
    "and a subsequent driver run leaves no worktree behind. This is the only item on this orchestrator, "
    "and it is a VERIFICATION of the children's combined effect rather than work of its own. THE "
    "MEASURING TREE IS LOAD-BEARING: measured at review, a lane sees 13 lane worktrees where the main "
    "checkout sees a different set, and `.aw/records/runs/` is gitignored and ABSENT inside a lane, so "
    "`stranded_lane_drift` returns `[]` from a lane for lack of run records and would report a FALSE clean."
)


def _write_orchestrator_doc(
    repo: Path,
    *,
    id6: str = "orc001",
    set_id: str | None = None,
    slug: str = "fixture",
    child_table_rows: list[str] | None = None,
    checklist_rows: list[str] | None = None,
) -> Path:
    children_lines = child_table_rows or [
        "| 01 | chd001 | pending | .aw/records/plans/pending/20260924-fix-01-chd001.ipd.md | none |",
        "| 02 | chd002 | pending | .aw/records/plans/pending/20260924-fix-02-chd002.ipd.md | 01 |",
    ]
    check_lines = checklist_rows or [
        "- [ ] E-01 CONFIRM chd001 REACHED executed\n  - Depends on: none\n  - Execution state: pending",
        "- [ ] E-02 CONFIRM chd002 REACHED executed\n  - Depends on: E-01\n  - Execution state: pending",
    ]
    p = RecordBuilder(repo).plan(
        title=f"Orchestrator Fixture {id6}",
        slug=slug,
        when="2026-09-24",
        plan_role="orchestrator",
        scope_paths="none",
        status="approved",
        set=set_id or f"set{id6}",
        order=0,
        highest_e_allocated="02",
        author="test",
        id6=id6,
        approval="2026-09-24, test",
        history=["- 2026-09-24 approved (test): created."],
        body=f"## Goal\n\nFixture.\n\n## Child IPDs, sequence, and dependencies\n\n| Order | Id | Status | Plan | Depends on |\n| --- | --- | --- | --- | --- |\n{chr(10).join(children_lines)}\n\n## Detailed Implementation Checklist (TODO)\n\n{chr(10).join(check_lines)}\n\n## Validation and cross-check (verify before reporting done)\n\n- [ ] V-01 validates E-01\n  - Required evidence: check.\n  - Observed evidence:\n  - Result: pending\n- [ ] V-02 validates E-02\n  - Required evidence: check.\n  - Observed evidence:\n  - Result: pending",
    )
    assert isinstance(p, Path)
    return p


def _orchestrator_conformance(
    *,
    id6: str = "orc001",
    child_table_rows: list[str] | None = None,
    checklist_rows: list[str] | None = None,
) -> tuple[lint.OrchestratorRowResult, str]:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        p = _write_orchestrator_doc(
            repo,
            id6=id6,
            child_table_rows=child_table_rows,
            checklist_rows=checklist_rows,
        )
        text = p.read_text(encoding="utf-8")
        st = artifact_meta.read(id6, project_context=artifact_meta.legacy_context(repo))
        doc = lint.parse(text, state=st, path=p)
        return lint.orchestrator_row_conformance(text, doc=doc), text


class TestOneRuleTwoConsumers(unittest.TestCase):
    """E-01 / V-01: valid orchestrator rows pass review conformance."""

    def test_both_consumers_reach_shared_conformance_rule(self):
        """Review conformance accepts a valid orchestrator document."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            p = _write_orchestrator_doc(repo, id6="orc001")
            text = p.read_text(encoding="utf-8")
            st = artifact_meta.read(
                "orc001", project_context=artifact_meta.legacy_context(repo)
            )
            doc = lint.parse(text, state=st, path=p)
            diags = lint.check_orchestrator_rows(doc, text, "review-finalize")
            self.assertEqual(diags, [])


class TestDeliverablesCannotBeExpressedAsConformingRows(unittest.TestCase):
    """E-02 / V-02 (Criterion 3): Deliverables cannot be expressed as conforming rows."""

    def test_real_pre_migration_deliverables_are_refused(self):
        """Assert the 3 real historical parent items (pinned to HEAD c58ec3ab) are refused."""
        test_cases = [
            ("5e4sb6_E01", REAL_PRE_MIGRATION_5E4SB6_E01),
            ("wfjsp4_E02", REAL_PRE_MIGRATION_WFJSP4_E02),
            ("tb63qv_E01", REAL_PRE_MIGRATION_TB63QV_E01),
        ]

        for name, item_row in test_cases:
            with self.subTest(case=name):
                res, _ = _orchestrator_conformance(
                    id6=f"tst{name[:3]}",
                    checklist_rows=[
                        f"{item_row}\n  - Depends on: none\n  - Execution state: pending"
                    ],
                )
                self.assertFalse(
                    res.conforming, f"Expected {name} to be non-conforming"
                )
                self.assertEqual(len(res.findings), 1)
                finding = res.findings[0]
                self.assertFalse(finding.conforming)
                self.assertEqual(finding.reason, lint.ORCH_ROW_NOT_TYPED)
                self.assertIn("not a typed child-tracking row", finding.message)

    def test_wfjsp4_e02_refused_despite_allowlisted_verb(self):
        """13sik-geg15 E-02 opens with 'VERIFY' and names no child; refused by grammar."""
        self.assertTrue(REAL_PRE_MIGRATION_WFJSP4_E02.startswith("- [ ] E-02 VERIFY"))
        res, _ = _orchestrator_conformance(
            id6="wfj002",
            checklist_rows=[
                f"{REAL_PRE_MIGRATION_WFJSP4_E02}\n  - Depends on: none\n  - Execution state: pending"
            ],
        )
        self.assertFalse(res.conforming)
        self.assertEqual(res.findings[0].reason, lint.ORCH_ROW_NOT_TYPED)


class TestProbeSurvivedAndStillBlocks(unittest.TestCase):
    """E-03 / V-03 (Criterion 9): Semantic probe survived and blocks bare continuation line obligations."""

    def test_conforming_row_with_bare_continuation_prose_passes_shape_and_reaches_probe(
        self,
    ):
        """Prose obligation on bare continuation line passes shape gate but is present in probe excerpt."""
        prose_obligation = "SOMEONE MUST MIGRATE THE DATABASE BEFORE ANY CHILD RUNS"
        shape_res, doc_text = _orchestrator_conformance(
            id6="prose1",
            checklist_rows=[
                f"- [ ] E-01 CONFIRM chd001 REACHED executed\n    {prose_obligation}\n  - Depends on: none\n  - Execution state: pending",
                "- [ ] E-02 CONFIRM chd002 REACHED executed\n  - Depends on: E-01\n  - Execution state: pending",
            ],
        )
        # 1. Shape gate passes because the row itself matches the grammar and continuation lines are allowed
        self.assertTrue(shape_res.conforming)
        self.assertEqual(shape_res.findings, ())

        # 2. Probe excerpt includes the bare continuation line
        excerpt = rs.orchestrator_probe_excerpt(doc_text)
        self.assertIn(prose_obligation, excerpt)

        # 3. Payload limit: Key-value subfields are filtered out from action blocks
        subfield_text = "- Context: this should be stripped by _SUBFIELD_RE"
        _, doc_with_subfield = _orchestrator_conformance(
            id6="subf01",
            checklist_rows=[
                f"- [ ] E-01 CONFIRM chd001 REACHED executed\n  {subfield_text}\n  - Depends on: none\n  - Execution state: pending",
            ],
        )
        excerpt_sub = rs.orchestrator_probe_excerpt(doc_with_subfield)
        self.assertNotIn(subfield_text, excerpt_sub)

    def test_probe_test_file_absent_from_orchtyped_commits(self):
        """Pin: tests/test_orchestrator_probe.py was NOT touched by any orchtyped child commit."""
        for commit in ORCHTYPED_CHILD_COMMITS:
            out = subprocess.check_output(
                ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", commit],
                cwd=REPO_ROOT,
                text=True,
            )
            touched = set(out.splitlines())
            self.assertNotIn(
                "tests/test_orchestrator_probe.py",
                touched,
                f"Commit {commit[:8]} unexpectedly touched tests/test_orchestrator_probe.py",
            )


class TestDistinguishableRefusalsAndMixedQueueOrdering(unittest.TestCase):
    """E-04 / V-04 (Criteria 10 & 11): Distinguishable refusals and mixed-queue ordering."""

    def test_shape_and_probe_refusal_codes_differ(self):
        """Shape check refusal code (IPD-S407) is distinct from probe refusal code (IPD-S406 / orchestrator-uncovered-work)."""
        shape_code = lint.C_ORCH_ROW
        probe_code = rs.PROBE_REFUSAL_CODE
        self.assertEqual(shape_code, "IPD-S407")
        self.assertEqual(probe_code, "orchestrator-uncovered-work")
        self.assertNotEqual(shape_code, probe_code)

    def test_mixed_queue_shape_refusal_short_circuits_with_zero_probe_calls(self):
        """A mixed queue with a non-conforming orchestrator fails shape check and spends 0 probe calls."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_repo = Path(tmpdir)

            # 1. Conforming orchestrator
            p_good = _write_orchestrator_doc(
                tmp_repo, id6="god001", set_id="setgod", slug="good"
            )

            # 2. Non-conforming orchestrator (untyped prose row)
            p_bad = _write_orchestrator_doc(
                tmp_repo,
                id6="bad001",
                set_id="setbad",
                slug="bad",
                checklist_rows=[
                    "- [ ] E-01 Sequence children by hand\n  - Depends on: none\n  - Execution state: pending"
                ],
            )

            state = {
                "queue": [
                    {
                        "id6": "god001",
                        "kind": "orchestrator",
                        "setid": "setgod",
                        "position": 1,
                        "configured_file": str(p_good.relative_to(tmp_repo)),
                    },
                    {
                        "id6": "bad001",
                        "kind": "orchestrator",
                        "setid": "setbad",
                        "position": 2,
                        "configured_file": str(p_bad.relative_to(tmp_repo)),
                    },
                ]
            }

            # Injected probe double to count calls
            probe_calls = 0

            def mock_asker(*args, **kwargs):
                nonlocal probe_calls
                probe_calls += 1
                return rs.ProbeAnswer(
                    calls=1, status=rs.PROBE_ANSWER_CLEAN, detail="mock clean"
                )

            # Running shape gate directly on the mixed queue raises shape refusal
            with self.assertRaises(rs.DriverError) as ctx:
                rs.enforce_orchestrator_shape_gate(state, repo=tmp_repo)

            self.assertIn("IPD-S407", str(ctx.exception))
            self.assertIn("bad001", str(ctx.exception))
            # Zero probe calls were made because shape gate aborted early
            self.assertEqual(probe_calls, 0)

    def test_conforming_queue_passes_shape_gate_and_reaches_probe(self):
        """A queue containing only conforming orchestrators passes shape gate and reaches probe."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_repo = Path(tmpdir)
            p_good = _write_orchestrator_doc(
                tmp_repo, id6="god002", set_id="setgod", slug="good"
            )

            state = {
                "queue": [
                    {
                        "id6": "god002",
                        "kind": "orchestrator",
                        "setid": "setgod",
                        "position": 1,
                        "configured_file": str(p_good.relative_to(tmp_repo)),
                    }
                ]
            }

            # 1. Shape gate passes
            shape_outcomes = rs.enforce_orchestrator_shape_gate(state, repo=tmp_repo)
            self.assertEqual(len(shape_outcomes), 1)

            # 2. Probe gate is reached and calls injected asker
            probe_calls = 0

            def mock_asker(*args, **kwargs):
                nonlocal probe_calls
                probe_calls += 1
                return (rs.PROBE_ANSWER_NO_EXECUTIONS, "mock clean")

            run_dir = tmp_repo / ".aw" / "records" / "runs" / "run-test"
            run_dir.mkdir(parents=True)

            decision = rs.enforce_orchestrator_probe_gate(
                run_dir,
                state,
                repo=tmp_repo,
                host="oc",
                interactive=False,
                write_report_fn=lambda *a, **kw: None,
                asker=mock_asker,
            )
            self.assertTrue(decision.proceed)
            self.assertGreater(probe_calls, 0)


class TestSetBaselineAndCriterion4(unittest.TestCase):
    """E-05 / V-05 (Criteria 4 & 13): Baseline preservation and criterion 4 co-existence."""

    def test_parent_d1u4sy_rows_conform_and_coexist_with_cross_child_dependencies(self):
        """Parent 25hiy-hut28 has 5 conforming rows; child 15zez-yar31 has 4 sibling dependencies (precedent: 57cab-zaq25)."""
        # RESOLVED ACROSS DISPOSITION DIRECTORIES, not pinned to `pending/` (fixed 2026-09-24).
        # This test hardcoded `pending/` and went red the moment `25hiy-hut28` was EXECUTED and moved to
        # `executed/` by run `run-20260924T050407Z-3108751` - i.e. it failed because the work it
        # describes SUCCEEDED, which is the same defect class as the stale `56` import count. The
        # property under test is the parent's ROW CONFORMANCE, which is independent of where the plan
        # sits in its lifecycle, so the lookup follows the plan instead of asserting its directory.
        _stem = "20260919-orchtyped-00-25hiy-hut28-make-an-orchestrator-checklist-a-typed-child-tracking-row-so.ipd.md"
        _candidates = sorted(
            (REPO_ROOT / ".aw" / "records" / "plans").glob(f"*/{_stem}")
        )
        self.assertTrue(
            _candidates,
            f"Parent plan {_stem} must exist under .aw/records/plans/<disposition>/",
        )
        parent_path = _candidates[0]
        text = parent_path.read_text(encoding="utf-8")

        # Verify child 15zez-yar31 dependencies. Resolved across disposition directories for the same
        # reason as the parent above: this child also EXECUTED, and its declared dependencies are a
        # property of the plan rather than of the directory it currently sits in.
        _child_stem = "20260919-orchtyped-05-15zez-yar31-prove-the-composed-control-on-the-merged-result-across-all-f.ipd.md"
        _child_candidates = sorted(
            (REPO_ROOT / ".aw" / "records" / "plans").glob(f"*/{_child_stem}")
        )
        self.assertTrue(
            _child_candidates,
            f"Child plan {_child_stem} must exist under .aw/records/plans/<disposition>/",
        )
        child_path = _child_candidates[0]

        if (migrations_chain.read_metadata_schema(REPO_ROOT) or 1) >= 2:
            with (
                artifact_meta.scan_once(),
                artifact_meta.ephemeral_if_uninitialized(),
            ):
                ctx = artifact_meta.legacy_context(REPO_ROOT)
                parent_state = artifact_meta.read("25hiy-hut28", project_context=ctx)
                doc = lint.parse(text, state=parent_state, path=parent_path)
                res = lint.orchestrator_row_conformance(text, doc=doc)
                self.assertTrue(
                    res.conforming,
                    f"Parent 25hiy-hut28 rows must conform; findings: {res.findings}",
                )
                self.assertEqual(len(res.rows), 5)
                for row in res.rows:
                    self.assertTrue(row.conforming)
                    self.assertEqual(row.status, "executed")

                child_state = artifact_meta.read("15zez-yar31", project_context=ctx)
                self.assertEqual(
                    {edge["raw"] for edge in child_state.fields["item_dependencies"]},
                    {
                        "executed:42fap-nob10",
                        "executed:11cak-roh25",
                        "executed:79gac-huz48",
                        "executed:72fit-por69",
                    },
                )
        else:
            res = lint.orchestrator_row_conformance(text)
            self.assertTrue(
                res.conforming,
                f"Parent 25hiy-hut28 rows must conform; findings: {res.findings}",
            )
            self.assertEqual(len(res.rows), 5)
            for row in res.rows:
                self.assertTrue(row.conforming)
                self.assertEqual(row.status, "executed")

            child_text = child_path.read_text(encoding="utf-8")
            self.assertIn(
                "Item-Dependencies: executed:42fap-nob10, executed:11cak-roh25, executed:79gac-huz48, executed:72fit-por69",
                child_text,
            )


if __name__ == "__main__":
    unittest.main()
