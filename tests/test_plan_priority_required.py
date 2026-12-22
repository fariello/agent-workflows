"""Tests for Priority and Work-Kind enforcement at the ready-to-execute gate (planprio 17mox-xoc89).

Covers:
1. Ready-to-execute gate refusal (missing Priority / Work-Kind at pre-execution or on approved status).
2. Reserved sentinel grandfather exemption (advisory-satisfied at ready-to-execute gate).
3. Terminal exemption (legacy short-circuit at 4 non-post-transition phases).
4. Scaffold emission (build_skeleton writes unresolved sentinels after Status).
5. Enum-rule admission (check_plan_priority and check_plan_work_kind accept grandfathered, flag TODO).
6. Setter position stability (ipd set preserves field position after Status).
7. Authoring placeholder resolution (authoring_placeholders_resolved returns False on unresolved).
"""

from __future__ import annotations

import contextlib
import tempfile
import unittest
from collections.abc import Iterator
from pathlib import Path

from agent_workflows import artifact_meta as _meta
from agent_workflows import check_engine as ce
from agent_workflows import cli
from agent_workflows import ipd_authoring as auth
from agent_workflows import ipd_lint as lint
from agent_workflows import ipd_schema as schema
from agent_workflows.migrations import chain as _chain
from tests.record_builder import RecordBuilder, assert_field


_VALID_PRIORITIES = frozenset({"high", "medium", "low", "grandfathered", "unresolved"})
_VALID_WORK_KINDS = frozenset(
    {"bug", "feature", "chore", "security", "followup", "grandfathered", "unresolved"}
)


def _build_test_plan_on_disk(
    repo: Path,
    *,
    status: str = "draft",
    priority: str | None = None,
    work_kind: str | None = None,
    scope_paths: str = "agent_workflows/foo.py",
    plan_id: str = "tst001",
    approval: str | None = None,
    order: int = 1,
    slug: str = "test",
    disposition: str | None = None,
) -> Path:
    raw_fields: dict[str, str | None] = {
        "Concern": "Test concern.",
        "Scope": "Test scope.",
    }
    if priority is None:
        eff_priority = "medium"
        raw_fields["Priority"] = None
    elif priority in _VALID_PRIORITIES:
        eff_priority = priority
    else:
        eff_priority = "medium"
        raw_fields["Priority"] = priority

    if work_kind is None:
        eff_work_kind = "chore"
        raw_fields["Work-Kind"] = None
    elif work_kind in _VALID_WORK_KINDS:
        eff_work_kind = work_kind
    else:
        eff_work_kind = "chore"
        raw_fields["Work-Kind"] = work_kind

    readiness = (
        "go-pending-approval"
        if status in ("reviewed", "approved", "auto-approved")
        else None
    )
    body = (
        "## Goal\n"
        "Test goal.\n\n"
        "## Detailed Implementation Checklist (TODO)\n"
        "- [ ] E-01 Test action.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n"
        "- Convention 1.\n\n"
        "## Findings\n"
        "| Id | Severity | Finding |\n"
        "|---|---|---|\n"
        "| F-1 | LOW | Test finding. |\n\n"
        "## Proposed changes (ordered, validatable)\n"
        "1. Test change.\n\n"
        "## Deferred / out of scope (with reason)\n"
        "- None.\n\n"
        "## Scope check\n"
        "- Over-scope: none.\n\n"
        "## Required tests / validation\n"
        "tests/test_foo.py\n\n"
        "## Spec / documentation sync\n"
        "None.\n\n"
        "## Open questions\n\n"
        "## Validation and cross-check (verify before reporting done)\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: done\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )
    open_questions = (
        "### OQ-01: None.\n"
        "- Blocking: no\n"
        "- Status: resolved\n"
        "- Owner: author\n"
        "- Resolution or deferral rationale: done."
    )
    path = RecordBuilder(repo).plan(
        id6=plan_id,
        kind="child",
        title=f"Test Plan {plan_id}",
        author="test-author",
        when="2026-09-24",
        set="testset",
        order=order,
        status=status,
        disposition=disposition or ("executed" if status == "executed" else "pending"),
        scope_paths=scope_paths,
        item_dependencies="none",
        priority=eff_priority,
        work_kind=eff_work_kind,
        approval=approval or None,
        readiness=readiness,
        history=[
            "- 2026-09-24 draft (test-author): created.",
            "- 2026-09-24 /plan-review (test-author): APPROVE",
        ],
        body=body,
        open_questions=open_questions,
        raw_fields=raw_fields,
        slug=slug,
    )
    assert isinstance(path, Path)
    return path


def _lint_plan(**kwargs) -> lint.LintResult:
    checkpoint = kwargs.pop("checkpoint")
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        p = _build_test_plan_on_disk(repo, **kwargs)
        return lint.lint_file(p, checkpoint=checkpoint)


class ReadyToExecuteGateTests(unittest.TestCase):
    def test_missing_priority_or_work_kind_refused_at_pre_execution(self) -> None:
        """A plan missing Priority or Work-Kind is refused at pre-execution."""
        res_prio = _lint_plan(work_kind="feature", checkpoint="pre-execution")
        self.assertEqual(res_prio.disposition, schema.DISPOSITION_ERROR)
        codes = [d.code for d in res_prio.diagnostics]
        self.assertIn(lint.C_PRIORITY, codes)
        self.assertNotIn(lint.C_WORK_KIND, codes)

        res_wk = _lint_plan(priority="medium", checkpoint="pre-execution")
        self.assertEqual(res_wk.disposition, schema.DISPOSITION_ERROR)
        codes = [d.code for d in res_wk.diagnostics]
        self.assertIn(lint.C_WORK_KIND, codes)
        self.assertNotIn(lint.C_PRIORITY, codes)

        res_both = _lint_plan(checkpoint="pre-execution")
        self.assertEqual(res_both.disposition, schema.DISPOSITION_ERROR)
        codes = [d.code for d in res_both.diagnostics]
        self.assertIn(lint.C_PRIORITY, codes)
        self.assertIn(lint.C_WORK_KIND, codes)

    def test_unresolved_sentinel_refused_at_pre_execution(self) -> None:
        """A plan with 'unresolved' sentinel is refused at pre-execution."""
        res = _lint_plan(
            priority="unresolved", work_kind="unresolved", checkpoint="pre-execution"
        )
        self.assertEqual(res.disposition, schema.DISPOSITION_ERROR)
        codes = [d.code for d in res.diagnostics]
        self.assertIn(lint.C_PRIORITY, codes)
        self.assertIn(lint.C_WORK_KIND, codes)

    def test_approved_plan_missing_fields_refused_at_author_phase(self) -> None:
        """The gate fires on status in READY_TO_EXECUTE even at the author checkpoint."""
        res = _lint_plan(
            status="approved",
            approval="2026-09-24, human approval",
            checkpoint="author",
        )
        self.assertEqual(res.disposition, schema.DISPOSITION_ERROR)
        codes = [d.code for d in res.diagnostics]
        self.assertIn(lint.C_PRIORITY, codes)
        self.assertIn(lint.C_WORK_KIND, codes)

    def test_draft_or_reviewed_plan_missing_fields_passes_at_author_phase(self) -> None:
        """Draft/to-review/reviewed plans missing the fields lint clean at author phase."""
        for st in ("draft", "to-review", "reviewed"):
            res = _lint_plan(status=st, checkpoint="author")
            codes = [d.code for d in res.diagnostics]
            self.assertNotIn(lint.C_PRIORITY, codes)
            self.assertNotIn(lint.C_WORK_KIND, codes)

    def test_grandfathered_sentinel_advisory_satisfied(self) -> None:
        """A plan carrying 'grandfathered' in both fields passes with advisories."""
        res = _lint_plan(
            priority="grandfathered",
            work_kind="grandfathered",
            status="approved",
            approval="2026-09-24, human approval",
            checkpoint="pre-execution",
        )
        self.assertEqual(res.disposition, schema.DISPOSITION_CONFORMING)
        adv_codes = [d.code for d in res.advisories]
        self.assertIn(lint.C_PRIORITY, adv_codes)
        self.assertIn(lint.C_WORK_KIND, adv_codes)

    def test_valid_vocab_values_pass_silently(self) -> None:
        """A plan with valid vocabulary values passes with 0 diagnostics."""
        res = _lint_plan(
            priority="high",
            work_kind="feature",
            status="approved",
            approval="2026-09-24, human approval",
            checkpoint="pre-execution",
        )
        self.assertEqual(res.disposition, schema.DISPOSITION_CONFORMING)
        codes = [d.code for d in res.diagnostics]
        self.assertNotIn(lint.C_PRIORITY, codes)
        self.assertNotIn(lint.C_WORK_KIND, codes)


class TerminalExemptionTests(unittest.TestCase):
    def test_terminal_plan_missing_fields_clean_at_four_phases(self) -> None:
        """An executed plan missing both fields produces NO diagnostics at 4 non-post-transition phases."""
        with tempfile.TemporaryDirectory() as tmp:
            p = _build_test_plan_on_disk(Path(tmp), status="executed")
            for phase in (
                "author",
                "review-finalize",
                "pre-execution",
                "pre-transition",
            ):
                res = lint.lint_file(p, checkpoint=phase)
                self.assertEqual(res.disposition, schema.DISPOSITION_LEGACY)
                self.assertEqual(
                    len(res.diagnostics), 0, f"Failed at {phase}: {res.diagnostics}"
                )


class ScaffoldEmissionTests(unittest.TestCase):
    # Note: Pre-cutover test_scaffold_emits_unresolved_sentinels_after_status
    # (24soc-jax42 F-29 rows 2-3) was retired under conversion rule 4 per spec 45xew-rij49
    # Sections 4.1-4.3: build_skeleton emits a body-only markdown skeleton without
    # inline `- Status:`, `- Work-Kind:`, or `- Priority:` metadata bullets.

    def test_placeholder_property(self) -> None:
        """authoring_placeholders_resolved returns False when unresolved sentinel is present."""
        skeleton = auth.build_skeleton(
            kind="child",
            title="Test Scaffold",
            author="test-author",
            when="2026-09-24",
            set_name="myset",
            order=1,
            plan_id="tmp123",
        )
        self.assertFalse(auth.authoring_placeholders_resolved(skeleton))

        # Replace all placeholders except Priority (checked via companion metadata State)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            p1 = _build_test_plan_on_disk(
                repo, plan_id="tst001", priority="unresolved", work_kind="bug"
            )
            st1 = _meta.read("tst001", project_context=_meta.legacy_context(repo))
            self.assertFalse(
                auth.authoring_placeholders_resolved(
                    p1.read_text(encoding="utf-8"), state=st1
                )
            )

            # Replace all placeholders except Work-Kind (checked via companion metadata State)
            p2 = _build_test_plan_on_disk(
                repo,
                plan_id="tst002",
                order=2,
                priority="low",
                work_kind="unresolved",
            )
            st2 = _meta.read("tst002", project_context=_meta.legacy_context(repo))
            self.assertFalse(
                auth.authoring_placeholders_resolved(
                    p2.read_text(encoding="utf-8"), state=st2
                )
            )


class EnumRuleAdmissionTests(unittest.TestCase):
    def test_check_plan_priority_and_work_kind_admit_sentinel(self) -> None:
        """check_plan_priority and check_plan_work_kind admit 'grandfathered', reject 'TODO'."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Scratch plan with grandfathered sentinel -> 0 findings from both
            _build_test_plan_on_disk(
                root,
                priority="grandfathered",
                work_kind="grandfathered",
                plan_id="tst001",
                order=1,
                slug="grandfathered",
            )

            # 2. Scratch plan with TODO -> 1 finding from each
            _build_test_plan_on_disk(
                root,
                priority="TODO",
                work_kind="TODO",
                plan_id="tst002",
                order=2,
                slug="todo",
            )

            # 3. Scratch plan with unresolved sentinel -> 0 findings from both
            _build_test_plan_on_disk(
                root,
                priority="unresolved",
                work_kind="unresolved",
                plan_id="tst003",
                order=3,
                slug="unresolved",
            )

            # 4. Scratch plan with valid vocab -> 0 findings from both
            _build_test_plan_on_disk(
                root,
                priority="medium",
                work_kind="feature",
                plan_id="tst004",
                order=4,
                slug="valid",
            )

            prio_drift = ce.check_plan_priority(root, include_untracked=True)
            wk_drift = ce.check_plan_work_kind(root, include_untracked=True)

            prio_bad = [d for d in prio_drift if d.rule == "check.priority-invalid"]
            wk_bad = [d for d in wk_drift if d.rule == "check.work-kind-invalid"]

            self.assertEqual(
                len(prio_bad), 1, [(d.location, d.detail) for d in prio_bad]
            )
            self.assertIn("tst002", prio_bad[0].location)

            self.assertEqual(len(wk_bad), 1, [(d.location, d.detail) for d in wk_bad])
            self.assertIn("tst002", wk_bad[0].location)


class SetterPositionStabilityTests(unittest.TestCase):
    def test_setter_leaves_fields_adjacent_after_status(self) -> None:
        """aw ipd set --priority high --work-kind bug updates log metadata while keeping the two-key mirror clean.

        Pre-cutover inline bullet-position pins (24soc-jax42 F-29 rows 4-5) were retired under
        conversion rule 4 per spec 45xew-rij49 Sections 4.1-4.3: priority and work_kind live in
        .aw/records/meta/<id6>.jsonl and never appear as inline bullets in the markdown file.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = _build_test_plan_on_disk(
                root,
                status="draft",
                priority="unresolved",
                work_kind="unresolved",
                plan_id="tst001",
            )
            rc = cli.main(
                [
                    "ipd",
                    "set",
                    "draft",
                    "tst001",
                    "--priority",
                    "high",
                    "--work-kind",
                    "bug",
                    "--yes",
                    "--dir",
                    str(root),
                    "-m",
                    "update triage",
                ]
            )
            self.assertEqual(rc, 0)
            assert_field(p, "status", "draft")
            assert_field(p, "work_kind", "bug")
            assert_field(p, "priority", "high")
            lines = p.read_text(encoding="utf-8").splitlines()
            self.assertEqual(lines[:4], ["---", "id: tst001", "status: draft", "---"])
            self.assertNotIn("- Work-Kind:", "\n".join(lines))
            self.assertNotIn("- Priority:", "\n".join(lines))


# ==================================================================================================
# DECIDED AT FIRST RECORDING (maintainer ruling 2026-09-24). Priority and Work-Kind are set at the
# backlog item when one exists, otherwise at the first drafting (`aw ipd scaffold`). The approval
# refusal is a BACKSTOP that should never fire on a healthy path.
# ==================================================================================================


def _run_cli(argv, cwd):
    """Run the in-process CLI from ``cwd`` and return (rc, stdout+stderr)."""
    import contextlib
    import io
    import os

    old = os.getcwd()
    buf = io.StringIO()
    os.chdir(cwd)
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:  # argparse refusals
                rc = exc.code if isinstance(exc.code, int) else 2
    finally:
        os.chdir(old)
    return rc, buf.getvalue()


@contextlib.contextmanager
def _repo() -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
        (root / ".aw" / "records" / "backlog" / "open").mkdir(parents=True)
        _chain.write_metadata_schema(root, 2)
        yield root


class BacklogNewRequiresBothTests(unittest.TestCase):
    """`aw backlog new` refuses without a chosen Priority and Work-Kind (no silent medium/chore)."""

    def _new(self, root, *extra):
        return _run_cli(
            [
                "backlog",
                "new",
                "--dir",
                str(root),
                "--summary",
                "probe item",
                "--apply",
                *extra,
            ],
            root,
        )

    def test_each_missing_flag_is_refused_and_nothing_is_written(self) -> None:
        with _repo() as root:
            for extra, missing in (
                ((), ("--priority", "--work-kind")),
                (("--priority", "high"), ("--work-kind",)),
                (("--work-kind", "bug"), ("--priority",)),
            ):
                rc, out = self._new(root, *extra)
                self.assertEqual(rc, 2, out)
                for flag in missing:
                    self.assertIn(flag, out)
                self.assertEqual(
                    list((root / ".aw" / "records" / "backlog").rglob("*.backlog.md")),
                    [],
                    out,
                )

    def test_both_given_is_written_with_the_chosen_values(self) -> None:
        with _repo() as root:
            rc, out = self._new(root, "--priority", "low", "--work-kind", "feature")
            self.assertEqual(rc, 0, out)
            (item,) = list((root / ".aw" / "records" / "backlog").rglob("*.md"))
            assert_field(item, "priority", "low")
            assert_field(item, "work_kind", "feature")

    def test_the_kind_alias_still_counts(self) -> None:
        with _repo() as root:
            rc, out = self._new(root, "--priority", "low", "--kind", "chore")
            self.assertEqual(rc, 0, out)


class ScaffoldRequiresDecidedValuesTests(unittest.TestCase):
    """`aw ipd scaffold` takes the values directly or inherits them via --from-backlog."""

    BASE = [
        "ipd",
        "scaffold",
        "--kind",
        "child",
        "--title",
        "Probe",
        "--set",
        "probe",
        "--order",
        "1",
        "--author",
        "tester",
        "--apply",
    ]

    def _pending(self, root):
        return list((root / ".aw" / "records" / "plans" / "pending").glob("*.ipd.md"))

    def test_scaffold_without_values_or_backlog_is_refused_and_writes_nothing(
        self,
    ) -> None:
        with _repo() as root:
            rc, out = _run_cli(self.BASE, root)
            self.assertEqual(rc, 2, out)
            self.assertIn("--priority", out)
            self.assertIn("--work-kind", out)
            self.assertIn("--from-backlog", out)
            self.assertEqual(self._pending(root), [])

    def test_scaffold_with_explicit_values_writes_them_not_the_sentinel(self) -> None:
        with _repo() as root:
            rc, out = _run_cli(
                self.BASE + ["--priority", "high", "--work-kind", "bug"], root
            )
            self.assertEqual(rc, 0, out)
            (plan,) = self._pending(root)
            text = plan.read_text(encoding="utf-8")
            assert_field(plan, "priority", "high")
            assert_field(plan, "work_kind", "bug")
            self.assertNotIn(": unresolved\n- Priority", text)

    def test_scaffold_refuses_an_out_of_vocabulary_value(self) -> None:
        with _repo() as root:
            rc, out = _run_cli(
                self.BASE + ["--priority", "urgent", "--work-kind", "bug"], root
            )
            self.assertEqual(rc, 2, out)
            self.assertEqual(self._pending(root), [])

    def _file_item(self, root, *flags) -> str:
        rc, out = _run_cli(
            [
                "backlog",
                "new",
                "--dir",
                str(root),
                "--summary",
                "source item",
                "--apply",
                *flags,
            ],
            root,
        )
        self.assertEqual(rc, 0, out)
        (item,) = list((root / ".aw" / "records" / "backlog").rglob("*.md"))
        item_id = _meta.file_id6(item)
        self.assertIsNotNone(item_id, item.name)
        assert item_id is not None
        return item_id

    def test_from_backlog_inherits_priority_work_kind_and_records_the_link(
        self,
    ) -> None:
        with _repo() as root:
            item_id = self._file_item(
                root, "--priority", "low", "--work-kind", "feature"
            )
            rc, out = _run_cli(self.BASE + ["--from-backlog", item_id], root)
            self.assertEqual(rc, 0, out)
            (plan,) = self._pending(root)
            assert_field(plan, "priority", "low")
            assert_field(plan, "work_kind", "feature")
            assert_field(plan, "from_backlog", item_id)

    def test_an_explicit_flag_overrides_the_inherited_value(self) -> None:
        with _repo() as root:
            item_id = self._file_item(
                root, "--priority", "low", "--work-kind", "feature"
            )
            rc, out = _run_cli(
                self.BASE + ["--from-backlog", item_id, "--priority", "high"], root
            )
            self.assertEqual(rc, 0, out)
            plan = self._pending(root)[0]
            assert_field(plan, "priority", "high")
            assert_field(plan, "work_kind", "feature")

    def test_an_unknown_backlog_id_is_refused(self) -> None:
        with _repo() as root:
            rc, out = _run_cli(self.BASE + ["--from-backlog", "zzzzzz"], root)
            self.assertEqual(rc, 2, out)
            self.assertIn("zzzzzz", out)
            self.assertEqual(self._pending(root), [])

    def test_from_backlog_inherits_the_release_gate(self) -> None:
        """The gate travels with the work: an item's Blocks-Release lands on the plan."""
        with _repo() as root:
            RecordBuilder(root).release(
                id6="rel001",
                status="planned",
                version="next",
                when="2026-09-24",
                summary="next release",
                slug="next",
            )
            item_id = self._file_item(
                root,
                "--priority",
                "high",
                "--work-kind",
                "bug",
                "--blocks-release",
                "next",
            )
            rc, out = _run_cli(self.BASE + ["--from-backlog", item_id], root)
            self.assertEqual(rc, 0, out)
            assert_field(self._pending(root)[0], "blocks_release", "next")


class ApprovalBackstopTests(unittest.TestCase):
    """`aw ipd set approved` refuses a plan whose Priority / Work-Kind are undecided."""

    def _plan(self, root, *, priority, work_kind) -> Path:
        return _build_test_plan_on_disk(
            root, status="reviewed", priority=priority, work_kind=work_kind
        )

    def _approve(self, root, *extra):
        return _run_cli(
            [
                "ipd",
                "set",
                "approved",
                "tst001",
                "--by-human",
                "-m",
                "go",
                "--yes",
                "--no-commit",
                "--dir",
                str(root),
                *extra,
            ],
            root,
        )

    def test_unresolved_or_missing_values_refuse_approval_and_leave_the_file(
        self,
    ) -> None:
        for priority, work_kind in (
            ("unresolved", "bug"),
            ("high", "unresolved"),
            (None, None),
        ):
            with _repo() as root:
                p = self._plan(root, priority=priority, work_kind=work_kind)
                before = p.read_text(encoding="utf-8")
                rc, out = self._approve(root)
                self.assertNotEqual(rc, 0, out)
                self.assertIn("refusing to set approved", out)
                self.assertEqual(p.read_text(encoding="utf-8"), before)

    def test_values_passed_in_the_same_call_satisfy_the_backstop(self) -> None:
        with _repo() as root:
            p = self._plan(root, priority="unresolved", work_kind="unresolved")
            rc, out = self._approve(root, "--priority", "high", "--work-kind", "bug")
            self.assertEqual(rc, 0, out)
            assert_field(p, "status", "approved")
            assert_field(p, "priority", "high")

    def test_decided_values_approve(self) -> None:
        with _repo() as root:
            p = self._plan(root, priority="medium", work_kind="chore")
            rc, out = self._approve(root)
            self.assertEqual(rc, 0, out)
            assert_field(p, "status", "approved")

    def test_grandfathered_passes_the_backstop_as_it_passes_the_gate(self) -> None:
        with _repo() as root:
            self._plan(root, priority="grandfathered", work_kind="grandfathered")
            rc, out = self._approve(root)
            self.assertEqual(rc, 0, out)


class ScopePathsPlaceholderTests(unittest.TestCase):
    """The scaffold's Scope-Paths placeholder is not a path and cannot pass the ready gate."""

    def test_the_placeholder_is_a_grammar_error(self) -> None:
        with _repo() as root:
            rc, out = _run_cli(
                [
                    "ipd",
                    "scaffold",
                    "--kind",
                    "child",
                    "--title",
                    "t",
                    "--set",
                    "s",
                    "--order",
                    "1",
                    "--author",
                    "a",
                    "--priority",
                    "medium",
                    "--work-kind",
                    "chore",
                    "--apply",
                ],
                root,
            )
            self.assertEqual(rc, 0, out)
            (plan,) = list(
                (root / ".aw" / "records" / "plans" / "pending").glob("*.ipd.md")
            )
            plan_id = _meta.file_id6(plan)
            assert plan_id is not None
            st = _meta.read(plan_id, project_context=_meta.legacy_context(root))
            value = str(st.fields.get("scope_paths") or "")
            _paths, grand, errors = schema.parse_scope_paths(value)
            self.assertFalse(grand)
            self.assertTrue(errors, value)

    def test_a_real_path_list_still_parses(self) -> None:
        _paths, _grand, errors = schema.parse_scope_paths(
            "agent_workflows/foo.py, tests/x.py"
        )
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
