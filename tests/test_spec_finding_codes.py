"""Behavioral tests for the six SPEC-* finding checks (IPD 49qed-zoz47, spec 76hik-sih74 4.8).

Covers:
- SPEC-REVIEW-COMPLETE: ``specs.check_spec_completeness`` and its ``validate_spec`` hook.
- SPEC-IMPLEMENTING-TRANSITION: ``production_checks.spec_implementing_transition``.
- SPEC-LINKED-PLANS, SPEC-CHILD-OUTCOMES, SPEC-IMPLEMENTED-EVIDENCE, and
  SPEC-IMPLEMENTED-TRANSITION: ``autoclose.SpecCloseDecision.finding_code``,
  ``production_checks.spec_*`` verifiers, and ``autoclose.close_spec_autoclose``.
- Static reachability via ``run_evidence.prove_predicate_reachability`` for all six predicates.
"""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

from agent_workflows import (
    autoclose,
    cli,
    production_checks,
    run_evidence,
    run_selection_policy,
    specs,
)
from tests import support
from tests.record_builder import RecordBuilder


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _init_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/records/runs/\n.aw/worktrees/\n.aw/records/history.jsonl\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text("# Test repo\n", encoding="utf-8")
    (repo / "src.txt").write_text("seed\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "initial commit")
    return repo


def _commit_all(repo: Path, msg: str = "seed fixtures") -> str:
    _git(repo, "add", ".aw")
    _git(repo, "commit", "-qm", msg)
    return _git(repo, "rev-parse", "HEAD")


def _make_spec(
    repo: Path,
    *,
    id6: str,
    status: str = "approved",
    when: str = "2026-12-15",
    slug: str = "sample-spec",
    body: str | None = None,
) -> Path:
    extra: dict[str, Any] = {}
    if body is not None:
        extra["body"] = body
    out = RecordBuilder(repo).spec(
        title=f"Spec: {id6}",
        id6=id6,
        set=id6,
        order=1,
        slug=slug,
        status=status,
        when=when,
        **extra,
    )
    assert isinstance(out, Path)
    return out


def _make_plan(
    repo: Path,
    *,
    id6: str,
    set_id: str,
    order: int = 1,
    slug: str = "plan",
    bucket: str = "executed",
    status: str | None = None,
    from_spec: str | None = None,
    body: str | None = None,
) -> Path:
    eff_status = status or (
        bucket if bucket in ("executed", "superseded", "not-executed") else "approved"
    )
    extra: dict[str, Any] = {}
    if from_spec is not None:
        extra["from_spec"] = from_spec
    if body is not None:
        extra["body"] = body
    out = RecordBuilder(repo).plan(
        title=f"Plan {id6}",
        when="2026-12-15",
        id6=id6,
        set=set_id,
        order=order,
        slug=slug,
        status=eff_status,
        disposition=bucket,
        scope_paths="src.txt",
        **extra,
    )
    assert isinstance(out, Path)
    return out


class TestSpecReviewComplete(unittest.TestCase):
    """Behavioral tests for SPEC-REVIEW-COMPLETE (specs.check_spec_completeness)."""

    def test_post_cutover_rejects_placeholders_outside_code(self) -> None:
        path = Path(
            ".aw/records/specs/to-review/20261229-demo-01-abc123-sample.spec.md"
        )
        for token in ("TODO", "TBD", "FIXME", "XXX", "<placeholder>", "<PLACEHOLDER>"):
            with self.subTest(token=token):
                text = (
                    "# Spec: Sample\n\n"
                    "- Status: to-review\n\n"
                    "## Goal\n\n"
                    f"Implement feature {token} before release.\n\n"
                    "## Workflow history\n\n"
                    "- 2026-12-29 created (test): initial draft\n"
                )
                drift = specs.check_spec_completeness(path, text)
                rules = [d.rule for d in drift]
                self.assertIn("spec.incomplete-placeholder", rules)

    def test_ignores_placeholders_in_fences_inline_code_and_todo_md(self) -> None:
        path = Path(
            ".aw/records/specs/to-review/20261229-demo-01-abc124-sample.spec.md"
        )
        text = (
            "# Spec: Sample\n\n"
            "- Status: to-review\n\n"
            "## Goal\n\n"
            "See TODO.md for historical backlog notes (never tracked).\n"
            "Inline examples like `TODO`, `TBD`, `FIXME`, `XXX`, and ``<placeholder>`` are allowed.\n\n"
            "```text\n"
            "TODO: inside fenced block\n"
            "TBD FIXME XXX <placeholder>\n"
            "```\n\n"
            "~~~markdown\n"
            "TODO inside tilde fence\n"
            "~~~\n\n"
            "## Workflow history\n\n"
            "- 2026-12-29 created (test): initial draft\n"
        )
        drift = specs.check_spec_completeness(path, text)
        self.assertEqual(drift, [])

    def test_missing_title_or_body_section_detected_when_required(self) -> None:
        path = Path(
            ".aw/records/specs/to-review/20261229-demo-01-abc125-sample.spec.md"
        )
        minimal = (
            "# Spec: Minimal\n\n"
            "- Status: to-review\n\n"
            "## Workflow history\n\n"
            "- 2026-12-29 created (test): stub\n"
        )
        drift_req = specs.check_spec_completeness(
            path, minimal, require_body_section=True
        )
        self.assertIn("spec.incomplete-body", [d.rule for d in drift_req])

        drift_noreq = specs.check_spec_completeness(
            path, minimal, require_body_section=False
        )
        self.assertEqual(drift_noreq, [])

        no_title = (
            "- Status: to-review\n\n"
            "## Goal\n\n"
            "Body text.\n\n"
            "## Workflow history\n\n"
            "- 2026-12-29 created (test): stub\n"
        )
        drift_notitle = specs.check_spec_completeness(
            path, no_title, require_body_section=True
        )
        self.assertIn("spec.incomplete-title", [d.rule for d in drift_notitle])

    def test_pre_cutover_and_undated_specs_grandfathered(self) -> None:
        text = (
            "# Spec: Legacy\n\n"
            "- Status: to-review\n\n"
            "## Goal\n\n"
            "TODO fill in later TBD <placeholder>.\n\n"
            "## Workflow history\n\n"
            "- 2026-08-01 created (test): legacy\n"
        )
        pre_cutover = Path(
            ".aw/records/specs/to-review/20260801-old-01-abc126-legacy.spec.md"
        )
        undated = Path(".aw/records/specs/to-review/legacy-spec.spec.md")
        self.assertEqual(specs.check_spec_completeness(pre_cutover, text), [])
        self.assertEqual(specs.check_spec_completeness(undated, text), [])

    def test_validate_spec_checks_to_review_and_reviewed_but_not_draft_without_recursion(
        self,
    ) -> None:
        path = Path(".aw/records/specs/draft/20261229-demo-01-abc127-draft.spec.md")
        draft_text = (
            "# Spec: Draft\n\n"
            "- Status: draft\n\n"
            "## Goal\n\n"
            "TODO complete this draft later.\n\n"
            "## Workflow history\n\n"
            "- 2026-12-29 created (test): draft\n"
        )
        self.assertEqual(specs.validate_spec(path, draft_text), [])

        for status in ("to-review", "reviewed"):
            with self.subTest(status=status):
                p = Path(
                    f".aw/records/specs/{status}/20261229-demo-01-abc128-check.spec.md"
                )
                text = (
                    "# Spec: Ready\n\n"
                    f"- Status: {status}\n\n"
                    "## Goal\n\n"
                    "FIXME remaining sentinel.\n\n"
                    "## Workflow history\n\n"
                    "- 2026-12-29 created (test): ready\n"
                )
                drift = specs.validate_spec(p, text)
                self.assertIn("spec.incomplete-placeholder", [d.rule for d in drift])
                # Also ensure check_spec_completeness(..., validate_structure=True) does not recurse
                direct = specs.check_spec_completeness(p, text, validate_structure=True)
                self.assertIn("spec.incomplete-placeholder", [d.rule for d in direct])

    def test_validate_spec_log_backed_checks_placeholders_on_to_review_only(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            p_draft = _make_spec(
                repo,
                id6="spc101",
                status="draft",
                body="# Spec: Draft\n\n## Goal\n\nTODO draft stub.\n",
            )
            p_review = _make_spec(
                repo,
                id6="spc102",
                status="to-review",
                body="# Spec: To Review\n\n## Goal\n\nTBD unresolved detail.\n",
            )
            p_clean = _make_spec(
                repo,
                id6="spc103",
                status="reviewed",
                body="# Spec: Clean\n\n## Goal\n\nConcrete requirement referencing TODO.md.\n",
            )
            self.assertEqual(
                specs.validate_spec(
                    p_draft, p_draft.read_text(encoding="utf-8"), repo_root=repo
                ),
                [],
            )
            drift_rev = specs.validate_spec(
                p_review, p_review.read_text(encoding="utf-8"), repo_root=repo
            )
            self.assertIn("spec.incomplete-placeholder", [d.rule for d in drift_rev])
            self.assertEqual(
                specs.validate_spec(
                    p_clean, p_clean.read_text(encoding="utf-8"), repo_root=repo
                ),
                [],
            )


class TestSpecImplementingTransition(unittest.TestCase):
    """Behavioral tests for SPEC-IMPLEMENTING-TRANSITION."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _init_repo(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_passes_after_real_setter_transition_and_commit_ancestry(self) -> None:
        _make_spec(self.repo, id6="spc201", status="approved")
        _make_plan(
            self.repo,
            id6="pln201",
            set_id="s201",
            bucket="pending",
            status="to-review",
            from_spec="spc201",
        )
        handoff_sha = _commit_all(self.repo, "commit produced plan pln201")

        rc = cli.main(
            [
                "specs",
                "set",
                "implementing",
                "spc201",
                "--dir",
                str(self.repo),
                "--message",
                "produced by run run-123: pln201",
                "--no-commit",
                "--yes",
            ]
        )
        self.assertEqual(rc, 0)
        _commit_all(self.repo, "transition spc201 -> implementing")

        findings = production_checks.spec_implementing_transition(
            self.repo,
            "spc201",
            ["pln201"],
            handoff_commit=handoff_sha,
            status_before="approved",
            host="oc",
            run_id="run-123",
        )
        self.assertEqual(findings, [])

    def test_fails_when_spec_remains_approved_or_lacks_setter_transition(self) -> None:
        _make_spec(self.repo, id6="spc202", status="approved")
        _make_plan(
            self.repo,
            id6="pln202",
            set_id="s202",
            bucket="pending",
            status="to-review",
            from_spec="spc202",
        )
        _commit_all(self.repo, "seed spc202")

        findings = production_checks.spec_implementing_transition(
            self.repo,
            "spc202",
            ["pln202"],
            status_before="approved",
            host="oc",
            run_id="run-456",
        )
        self.assertEqual(len(findings), 1)
        code, subj, msg = findings[0]
        self.assertEqual(code, "SPEC-IMPLEMENTING-TRANSITION")
        self.assertEqual(subj, "spc202")
        self.assertTrue(msg.startswith("[SPEC-IMPLEMENTING-TRANSITION]"))
        self.assertIn("aw spec set implementing spc202 --evidence", msg)
        self.assertIn("aw oc run resume run-456", msg)

        # Spec born directly in implementing with no approved->implementing setter transition
        _make_spec(self.repo, id6="spc203", status="implementing")
        _commit_all(self.repo, "seed spc203 without transition event")
        findings_no_trans = production_checks.spec_implementing_transition(
            self.repo,
            "spc203",
            ["pln202"],
            status_before="approved",
            host="agy",
            run_id="run-789",
        )
        self.assertEqual(len(findings_no_trans), 1)
        self.assertEqual(findings_no_trans[0][0], "SPEC-IMPLEMENTING-TRANSITION")

        # Prior status not approved fails closed
        findings_bad_prior = production_checks.spec_implementing_transition(
            self.repo,
            "spc203",
            ["pln202"],
            status_before="draft",
            host="agy",
            run_id="run-789",
        )
        self.assertEqual(len(findings_bad_prior), 1)
        self.assertEqual(findings_bad_prior[0][0], "SPEC-IMPLEMENTING-TRANSITION")

    def test_fails_when_citation_missing_or_handoff_commit_is_not_ancestor(
        self,
    ) -> None:
        _make_spec(self.repo, id6="spc204", status="approved")
        _make_plan(
            self.repo,
            id6="pln204",
            set_id="s204",
            bucket="pending",
            status="to-review",
            from_spec="spc204",
        )
        _commit_all(self.repo, "seed spc204")

        # Transition without citing pln204
        rc = cli.main(
            [
                "specs",
                "set",
                "implementing",
                "spc204",
                "--dir",
                str(self.repo),
                "--message",
                "moved without citing any plan",
                "--no-commit",
                "--yes",
            ]
        )
        self.assertEqual(rc, 0)
        _commit_all(self.repo, "transition spc204 without citation")
        findings_uncited = production_checks.spec_implementing_transition(
            self.repo,
            "spc204",
            ["pln204"],
            status_before="approved",
        )
        self.assertEqual(len(findings_uncited), 1)
        self.assertEqual(findings_uncited[0][0], "SPEC-IMPLEMENTING-TRANSITION")

        # Transition committed BEFORE a later handoff_commit fails ancestry check
        _make_spec(self.repo, id6="spc205", status="approved")
        _make_plan(
            self.repo,
            id6="pln205",
            set_id="s205",
            bucket="pending",
            status="to-review",
            from_spec="spc205",
        )
        _commit_all(self.repo, "seed spc205")
        rc2 = cli.main(
            [
                "specs",
                "set",
                "implementing",
                "spc205",
                "--dir",
                str(self.repo),
                "--message",
                "produced: pln205",
                "--no-commit",
                "--yes",
            ]
        )
        self.assertEqual(rc2, 0)
        _commit_all(self.repo, "transition spc205 before handoff")
        (self.repo / "src.txt").write_text("later commit\n", encoding="utf-8")
        _git(self.repo, "add", "src.txt")
        _git(self.repo, "commit", "-qm", "later handoff commit")
        later_sha = _git(self.repo, "rev-parse", "HEAD")

        findings_order = production_checks.spec_implementing_transition(
            self.repo,
            "spc205",
            ["pln205"],
            handoff_commit=later_sha,
            status_before="approved",
        )
        self.assertEqual(len(findings_order), 1)
        self.assertEqual(findings_order[0][0], "SPEC-IMPLEMENTING-TRANSITION")


class TestImplementingToImplementedSpecChecks(unittest.TestCase):
    """Behavioral tests for SPEC-LINKED-PLANS, SPEC-CHILD-OUTCOMES,
    SPEC-IMPLEMENTED-EVIDENCE, SPEC-IMPLEMENTED-TRANSITION, and SpecCloseDecision.finding_code.
    """

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _init_repo(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_spec_linked_plans_missing_and_present(self) -> None:
        _make_spec(self.repo, id6="spc301", status="implementing")
        _commit_all(self.repo, "seed spc301 without plans")

        dec = autoclose.evaluate_spec_autoclose(self.repo, "spc301")
        self.assertFalse(dec.close)
        self.assertEqual(dec.finding_code, "SPEC-LINKED-PLANS")

        findings = production_checks.spec_linked_plans(self.repo, "spc301", host="oc")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0][0], "SPEC-LINKED-PLANS")
        self.assertIn("[SPEC-LINKED-PLANS]", findings[0][2])
        self.assertIn("aw oc run spc301", findings[0][2])

        # Link an executed plan -> passes
        _make_plan(
            self.repo,
            id6="pln301",
            set_id="s301",
            bucket="executed",
            from_spec="spc301",
        )
        _commit_all(self.repo, "add executed plan pln301")
        self.assertEqual(production_checks.spec_linked_plans(self.repo, "spc301"), [])

    def test_spec_child_outcomes_pending_and_all_executed(self) -> None:
        _make_spec(self.repo, id6="spc302", status="implementing")
        _make_plan(
            self.repo,
            id6="pln302",
            set_id="s302",
            order=1,
            bucket="executed",
            from_spec="spc302",
        )
        _make_plan(
            self.repo,
            id6="pln303",
            set_id="s302",
            order=2,
            bucket="pending",
            status="approved",
            from_spec="spc302",
        )
        _commit_all(self.repo, "seed spc302 with pending child")

        dec = autoclose.evaluate_spec_autoclose(self.repo, "spc302")
        self.assertFalse(dec.close)
        self.assertEqual(dec.finding_code, "SPEC-CHILD-OUTCOMES")

        findings = production_checks.spec_child_outcomes(self.repo, "spc302", host="oc")
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0][0], "SPEC-CHILD-OUTCOMES")
        self.assertIn("[SPEC-CHILD-OUTCOMES]", findings[0][2])
        self.assertIn("pln303", findings[0][2])
        self.assertIn("aw oc run pln303", findings[0][2])

        # Close via autoclose -> pre-close refusal attaches finding diagnostic
        close_res = autoclose.close_spec_autoclose(
            self.repo, "spc302", commit_mode="defer"
        )
        self.assertFalse(close_res.closed)
        self.assertTrue(
            any("[SPEC-CHILD-OUTCOMES]" in d for d in close_res.diagnostics)
        )

    def test_spec_implemented_evidence_uncited_trace_and_deferred_ids(self) -> None:
        # 1. Uncited mandatory requirement ID
        _make_spec(
            self.repo,
            id6="spc303",
            status="implementing",
            when="2026-12-15",
            body=(
                "# Spec: Traceable\n\n"
                "## Requirements\n\n"
                "- **R-01**: Must do alpha.\n\n"
                "## Acceptance Criteria\n\n"
                "- **AC-01**: Alpha passes.\n"
            ),
        )
        _make_plan(
            self.repo,
            id6="pln304",
            set_id="s303",
            bucket="executed",
            from_spec="spc303",
            body="## Goal\n\nNo trace citations here.\n",
        )
        _commit_all(self.repo, "seed spc303 uncited trace")

        dec = autoclose.evaluate_spec_autoclose(self.repo, "spc303")
        self.assertFalse(dec.close)
        self.assertEqual(dec.finding_code, "SPEC-IMPLEMENTED-EVIDENCE")

        findings = production_checks.spec_implemented_evidence(
            self.repo, "spc303", host="oc", run_id="run-ev1"
        )
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0][0], "SPEC-IMPLEMENTED-EVIDENCE")
        self.assertIn("[SPEC-IMPLEMENTED-EVIDENCE]", findings[0][2])
        self.assertIn("aw oc run resume run-ev1", findings[0][2])

        # 2. Unresolved [Deferred] requirement ID
        _make_spec(
            self.repo,
            id6="spc304",
            status="implementing",
            when="2026-12-15",
            body=(
                "# Spec: Deferred\n\n"
                "## Requirements\n\n"
                "- **R-01** [Deferred]: Deferred item.\n"
            ),
        )
        _make_plan(
            self.repo,
            id6="pln305",
            set_id="s304",
            bucket="executed",
            from_spec="spc304",
        )
        _commit_all(self.repo, "seed spc304 deferred")

        dec_def = autoclose.evaluate_spec_autoclose(self.repo, "spc304")
        self.assertFalse(dec_def.close)
        self.assertEqual(dec_def.finding_code, "SPEC-IMPLEMENTED-EVIDENCE")
        self.assertEqual(
            len(production_checks.spec_implemented_evidence(self.repo, "spc304")), 1
        )

    def test_spec_implemented_transition_valid_autoclose_and_unauthorized_status(
        self,
    ) -> None:
        # 1. Legitimate implementing -> implemented via autoclose passes all four verifiers
        _make_spec(
            self.repo,
            id6="spc305",
            status="implementing",
            when="2026-12-15",
            body=(
                "# Spec: Complete\n\n"
                "## Requirements\n\n"
                "- **R-01**: Feature works.\n\n"
                "## Acceptance Criteria\n\n"
                "- **AC-01**: Test passes.\n"
            ),
        )
        _make_plan(
            self.repo,
            id6="pln306",
            set_id="s305",
            bucket="executed",
            from_spec="spc305",
            body=(
                "## Goal\n\nImplement `spc305` `R-01` and `AC-01`.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "- [x] E-01 Ship feature for `spc305` `R-01`\n"
                "  - Depends on: none\n"
                "  - Expected outcome: implemented.\n"
                "  - Execution state: performed\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [x] V-01 validates E-01 (`spc305` `AC-01`)\n"
                "  - Required evidence: paste passing output.\n"
                "  - Observed evidence: passed.\n"
                "  - Result: pass\n"
            ),
        )
        _commit_all(self.repo, "seed spc305 ready to close")

        # Pre-transition: all four return empty
        self.assertEqual(production_checks.spec_linked_plans(self.repo, "spc305"), [])
        self.assertEqual(production_checks.spec_child_outcomes(self.repo, "spc305"), [])
        self.assertEqual(
            production_checks.spec_implemented_evidence(self.repo, "spc305"), []
        )
        self.assertEqual(
            production_checks.spec_implemented_transition(self.repo, "spc305"), []
        )

        res = autoclose.close_spec_autoclose(
            self.repo, "spc305", triggering_plan_id6="pln306", commit_mode="defer"
        )
        self.assertTrue(res.closed, res.reason)
        self.assertEqual(res.new_status, "implemented")

        # Post-transition: spec_implemented_transition passes cleanly
        self.assertEqual(
            production_checks.spec_implemented_transition(self.repo, "spc305"), []
        )

        # 2. Unauthorized hand-created implemented spec (no setter transition event) fails
        _make_spec(self.repo, id6="spc306", status="implemented")
        _commit_all(self.repo, "seed unauthorized implemented spc306")

        bad_findings = production_checks.spec_implemented_transition(
            self.repo, "spc306", host="oc"
        )
        self.assertEqual(len(bad_findings), 1)
        code, subj, msg = bad_findings[0]
        self.assertEqual(code, "SPEC-IMPLEMENTED-TRANSITION")
        self.assertEqual(subj, "spc306")
        self.assertTrue(msg.startswith("[SPEC-IMPLEMENTED-TRANSITION]"))
        self.assertIn(
            'aw spec set implementing spc306 --message "implementation evidence incomplete"',
            msg,
        )
        self.assertIn("aw oc run spc306", msg)

        # 3. Non-eligible draft spec emits SPEC-IMPLEMENTED-TRANSITION
        _make_spec(self.repo, id6="spc307", status="draft")
        _commit_all(self.repo, "seed draft spc307")
        dec_draft = autoclose.evaluate_spec_autoclose(self.repo, "spc307")
        self.assertFalse(dec_draft.close)
        self.assertEqual(dec_draft.finding_code, "SPEC-IMPLEMENTED-TRANSITION")
        self.assertEqual(
            production_checks.spec_implemented_transition(self.repo, "spc307")[0][0],
            "SPEC-IMPLEMENTED-TRANSITION",
        )

    def test_implementing_spec_dispatch_contract_unchanged(self) -> None:
        self.assertEqual(
            run_selection_policy.runner_action(
                "spec", "implementing", uncited_trace_ids=False
            ),
            "undetermined",
        )


class TestSpecFindingReachability(unittest.TestCase):
    """Prove all six newly wired SPEC-* predicates are statically reachable."""

    def test_all_six_predicates_reachable(self) -> None:
        predicates = (
            "specs.check_spec_completeness",
            "production_checks.spec_implementing_transition",
            "production_checks.spec_linked_plans",
            "production_checks.spec_child_outcomes",
            "production_checks.spec_implemented_evidence",
            "production_checks.spec_implemented_transition",
        )
        for pred in predicates:
            with self.subTest(predicate=pred):
                self.assertEqual(
                    run_evidence.prove_predicate_reachability(pred),
                    "reachable",
                )


if __name__ == "__main__":
    unittest.main()
