"""Behavioral pinning tests for review, orchestration, production, work, and adoption readers (IPDs 68xam-maf19, 42xob-nuz23, 37bac-vix63).

Pins the observable behavior of:
- ``agent_workflows.review_findings``: ``parse_review_text``, ``parse_review_file``,
  ``subject_review_records``, ``subject_gating_blocks``, ``review_attestation_missing``.
- ``agent_workflows.artifact_audit``: ``read_declared_status`` (including D-1 plan vs non-plan
  handling), ``audit_artifact``, ``audit_tracked_artifact``.
- ``agent_workflows.reviews``: ``_resolve_selector_paths``, ``collect_decisions``,
  ``run_decisions``.
- ``agent_workflows.review_sequence``: ``structural_diff``, ``check_S5``, ``verdict_outputs``,
  ``restore_pre_s7_plan``, ``check_S7``.
- ``agent_workflows.review_tier``: ``tier_facts``.
- ``agent_workflows.review_rereview``: ``rereview_triggers``, ``check_limit_s7``.
- ``agent_workflows.orchestrator_readiness``: ``resolve_all_set_memberships``,
  ``review_readiness``, ``run_coverage``.
- ``agent_workflows.production_checks``: ``existing_handoff_plans``, ``_extract_plan_id``,
  ``_read_from_backlog``, ``spec_plan_count``, ``spec_plan_conformance``,
  ``spec_plan_gate_carry``, ``spec_plan_trace``, ``backlog_graduate_count``,
  ``backlog_graduate_ipd``, ``backlog_gate_handoff``, ``backlog_graduate_legitimacy``.
- ``agent_workflows.work_cmd``: ``_plan_id6``, ``_plan_status``, ``_plan_scope_paths``,
  ``_warn_if_begin_skipped``, ``_default_commit_message``, ``run_commit``, ``run_test``.
- ``agent_workflows.artifact_adopt``: ``repository_id6s`` (D-3 cached ids for plans, specs,
  backlog, releases plus conservative research body scan), ``scan_declared_identities``,
  ``scan_body_identities``, ``plan_adoption``.

All fixtures live in isolated ``tmp_path`` repositories; no test reads production source or the
live repository's ``.aw/records/`` tree.
"""

from __future__ import annotations

import argparse
import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace

import pytest

from agent_workflows import (
    artifact_adopt,
    artifact_audit,
    artifact_meta,
    coverage_record,
    orchestrator_readiness,
    production_checks,
    review_rereview,
    review_sequence,
    review_tier,
    reviews,
    work_cmd,
)
from agent_workflows import review_findings as rf
from tests.record_builder import RecordBuilder
from tests.test_ipd_lint import _CONFORMING_CHILD_BODY


def _finding(
    fid: str = "F-01",
    severity: str = "high",
    decision: str = "open",
) -> rf.Finding:
    return rf.Finding(
        id=fid,
        severity=severity,
        scope="in-scope",
        area="rubric",
        evidence="mod.py:1",
        finding="sample finding",
        remediation_risk="low",
        decision=decision,
        resolution="pending",
    )


def _decision(
    did: str = "D-01",
    reversible: str = "yes",
    question: str = "which source should be read?",
) -> rf.Decision:
    return rf.Decision(
        id=did,
        question=question,
        chosen="cached metadata",
        alternatives="raw regex scan",
        basis="spec 45xew-rij49",
        reversible=reversible,
    )


class TestReviewFindingsReaders:
    """Pins front-matter parsing, subject lookup, gating blocks, and review attestation."""

    @pytest.mark.core
    def test_review_findings_parse_text_reads_front_matter_and_body_rounds(
        self,
    ) -> None:
        text = rf.render_review(
            subject_id="rf1001",
            subject_type="ipd",
            reviewed_at="2026-11-09",
            reviewer="opencode/test",
            verdict="APPROVE WITH REVISIONS APPLIED",
            rounds=[
                rf.Round(
                    1,
                    (_finding("PR-001", "high", "open"),),
                    (_decision("D-01", "yes"),),
                ),
                rf.Round(
                    2,
                    (_finding("PR-001", "high", "fixed"),),
                    (_decision("D-02", "no"),),
                ),
            ],
        )
        doc = rf.parse_review_text(text)
        assert doc.diagnostics == ()
        assert doc.subject_id == "rf1001"
        assert doc.subject_type == "ipd"
        assert doc.reviewed_at == "2026-11-09"
        assert doc.reviewer == "opencode/test"
        assert doc.verdict == "APPROVE WITH REVISIONS APPLIED"
        assert len(doc.rounds) == 2
        assert doc.current_round().number == 2
        assert doc.current_findings()[0].decision == "fixed"
        assert doc.current_decisions()[0].id == "D-02"
        assert doc.unresolved_findings() == ()

    @pytest.mark.core
    def test_review_findings_parse_text_reports_missing_and_invalid_front_matter(
        self,
    ) -> None:
        bad_type = rf.render_review(
            subject_id="rf1002",
            subject_type="backlog",
            reviewed_at="2026-11-09",
            reviewer="tester",
            verdict="APPROVE",
            rounds=[rf.Round(1, (_finding("F-1", "low", "fixed"),), ())],
        )
        doc_bad_type = rf.parse_review_text(bad_type)
        codes_bad = {d.code for d in doc_bad_type.diagnostics}
        assert rf.D_UNKNOWN_SUBJECT_TYPE in codes_bad
        assert doc_bad_type.subject_type == "backlog"

        retired_field = bad_type.replace(
            "Subject-Id: rf1002", "Plan-Id: rf1002"
        ).replace("- Subject-Type: backlog", "- Subject-Type: ipd")
        doc_retired = rf.parse_review_text(retired_field)
        codes_retired = {d.code for d in doc_retired.diagnostics}
        assert rf.D_MISSING_META in codes_retired
        assert doc_retired.subject_id == ""

        no_rounds = (
            str(
                RecordBuilder().review(
                    "rf1003",
                    reviewed_at="2026-11-09",
                    reviewer="tester",
                    verdict="APPROVE",
                    text_only=True,
                )
            ).split("\n## Round 1", 1)[0]
            + "\n"
        )
        doc_no_rounds = rf.parse_review_text(no_rounds)
        assert {d.code for d in doc_no_rounds.diagnostics} == {rf.D_NO_ROUNDS}
        assert doc_no_rounds.subject_id == "rf1003"

    @pytest.mark.core
    def test_review_findings_parse_text_handles_pipes_inside_backtick_code_spans(
        self,
    ) -> None:
        raw = "\n".join(
            [
                "---",
                "subject: rf1004",
                "subject_type: ipd",
                "---",
                "# Review findings: ipd rf1004",
                "",
                "## Round 1",
                "",
                "### Findings",
                "",
                "| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |",
                "|---|---|---|---|---|---|---|---|---|",
                (
                    "| PR-001 | MEDIUM | IN-SCOPE | correctness "
                    "| `aw_profile.py:162` | left flags unspecified "
                    "| C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED "
                    "| E-02 pins `re.I | re.ASCII` and keeps `.lower()` |"
                ),
                (
                    "| PR-002 | LOW | IN-SCOPE | quoting "
                    "| ``wrap `a | b` inside`` | multi-backtick code span "
                    "| C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED "
                    "| Keeps `x \\| y` and plain a \\| b intact |"
                ),
                (
                    "| PR-003 | LOW | IN-SCOPE | unmatched "
                    "| stray `backtick | normal finding "
                    "| C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED "
                    "| later cell with `code` stays separate |"
                ),
                (
                    "| PR-004 | LOW | IN-SCOPE | escaped-backtick "
                    "| `git show a | grep b`; `git log -S'in \\`dir\\`'` | piped command plus escaped backticks "
                    "| C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED "
                    "| parsed cleanly without swallowing columns |"
                ),
                "",
                "### Decisions",
                "",
                "| ID | Question | Chosen | Alternatives considered | Basis | Reversible |",
                "|---|---|---|---|---|---|",
                (
                    "| D-1 | Exact `set_id` shape "
                    "| `\\A[a-z0-9](?:[a-z0-9]|-(?=[a-z0-9])){1,31}\\Z`, `re.ASCII` "
                    "| letter-first regex | spec 76yeh-wib20 R2.6 | yes |"
                ),
                "",
            ]
        )
        doc = rf.parse_review_text(raw)
        assert doc.diagnostics == ()
        findings = doc.current_findings()
        assert [f.id for f in findings] == ["PR-001", "PR-002", "PR-003", "PR-004"]
        assert (
            findings[0].resolution == "E-02 pins `re.I | re.ASCII` and keeps `.lower()`"
        )
        assert findings[1].evidence == "``wrap `a | b` inside``"
        assert findings[1].resolution == "Keeps `x | y` and plain a | b intact"
        assert findings[2].evidence == "stray `backtick"
        assert findings[2].finding == "normal finding"
        assert findings[2].resolution == "later cell with `code` stays separate"
        assert (
            findings[3].evidence == "`git show a | grep b`; `git log -S'in \\`dir\\`'`"
        )
        assert findings[3].finding == "piped command plus escaped backticks"

        decisions = doc.current_decisions()
        assert len(decisions) == 1
        assert (
            decisions[0].chosen
            == r"`\A[a-z0-9](?:[a-z0-9]|-(?=[a-z0-9])){1,31}\Z`, `re.ASCII`"
        )

        # render_review -> parse_review_text round-trips pipes both inside and outside backticks.
        rendered = rf.render_review(
            subject_id="rf1005",
            subject_type="ipd",
            reviewed_at="2026-12-04",
            reviewer="tester",
            verdict="APPROVE WITH REVISIONS APPLIED",
            rounds=[
                rf.Round(
                    1,
                    (
                        rf.Finding(
                            id="PR-001",
                            severity="medium",
                            scope="IN-SCOPE",
                            area="correctness",
                            evidence="a | b",
                            finding="regex `(foo|bar)`",
                            remediation_risk="Overall:Low",
                            decision="fixed",
                            resolution="Use `re.I | re.ASCII`",
                        ),
                    ),
                    (
                        rf.Decision(
                            id="D-1",
                            question="pattern?",
                            chosen=r"`\A[a-z]|b\Z`",
                            alternatives="x | y",
                            basis="spec",
                            reversible="yes",
                        ),
                    ),
                )
            ],
        )
        rt = rf.parse_review_text(rendered)
        assert rt.diagnostics == ()
        assert rt.current_findings()[0].evidence == "a | b"
        assert rt.current_findings()[0].finding == "regex `(foo|bar)`"
        assert rt.current_findings()[0].resolution == "Use `re.I | re.ASCII`"
        assert rt.current_decisions()[0].chosen == r"`\A[a-z]|b\Z`"
        assert rt.current_decisions()[0].alternatives == "x | y"

        # An unescaped pipe OUTSIDE backticks still reports D_MALFORMED_ROW (REV-P001).
        broken = raw.replace("`re.I | re.ASCII`", "re.I | re.ASCII")
        broken_doc = rf.parse_review_text(broken)
        assert [d.code for d in broken_doc.diagnostics] == [rf.D_MALFORMED_ROW]

    @pytest.mark.core
    def test_review_findings_subject_records_and_gating_blocks(
        self, tmp_path: Path
    ) -> None:
        builder = RecordBuilder(tmp_path)
        builder.plan(
            id6="pl2001",
            title="Plan with gating finding",
            when="2026-11-09",
            status="approved",
            set="demo",
            order=1,
            slug="plan-gating",
        )
        rev_path = builder.review(
            "pl2001",
            when="2026-11-09",
            set="demo",
            order=1,
            slug="plan-gating",
            reviewer="tester",
            verdict="REVIEWED - OPEN QUESTIONS",
            rounds=[
                rf.Round(
                    1,
                    (
                        _finding("F-01", "high", "open"),
                        _finding("F-02", "low", "open"),
                    ),
                    (),
                )
            ],
        )

        # Listing records finds the review for pl2001 and nothing for an unrelated id6.
        assert rf.subject_review_records(tmp_path, "pl2001") == (rev_path,)
        assert rf.subject_review_records(tmp_path, "pl9999") == ()

        # High threshold blocks on F-01 only; off disables gating.
        blocks = rf.subject_gating_blocks(tmp_path, "pl2001", threshold="high")
        assert len(blocks) == 1
        assert blocks[0].kind == "finding"
        assert blocks[0].finding_id == "F-01"
        assert rf.subject_gating_blocks(tmp_path, "pl2001", threshold="off") == ()

        # Fixing F-01 in round 2 clears gating blocks.
        rf.write_review(
            rev_path,
            subject_id="pl2001",
            subject_type="ipd",
            reviewed_at="2026-11-09",
            reviewer="tester",
            verdict="APPROVE",
            rounds=[
                rf.Round(1, (_finding("F-01", "high", "open"),), ()),
                rf.Round(2, (_finding("F-01", "high", "fixed"),), ()),
            ],
        )
        assert rf.subject_gating_blocks(tmp_path, "pl2001", threshold="high") == ()

    @pytest.mark.core
    def test_review_findings_gating_blocks_malformed_record(
        self, tmp_path: Path
    ) -> None:
        rev_dir = tmp_path / ".aw" / "records" / "reviews"
        rev_dir.mkdir(parents=True)
        bad_rev = rev_dir / "20261109-demo-01-pl2002-bad.review.md"
        bad_rev.write_text(
            str(
                RecordBuilder().review(
                    "pl2002",
                    reviewed_at="2026-11-09",
                    reviewer="tester",
                    verdict="APPROVE",
                    text_only=True,
                )
            ).split("\n## Round 1", 1)[0]
            + "\n\nno rounds section here\n",
            encoding="utf-8",
        )
        assert rf.subject_review_records(tmp_path, "pl2002") == (bad_rev,)
        blocks = rf.subject_gating_blocks(tmp_path, "pl2002", threshold="high")
        assert len(blocks) == 1
        assert blocks[0].kind == "malformed"
        assert rf.D_NO_ROUNDS in blocks[0].detail

    def test_review_findings_attestation_missing_covers_gate_refinement_malformed_and_wrong_type(
        self, tmp_path: Path
    ) -> None:
        builder = RecordBuilder(tmp_path)
        builder.spec(
            id6="sp3001",
            status="to-review",
            title="Attested spec",
            when="2026-11-09",
            slug="attested-spec",
        )
        builder.spec(
            id6="sp3002",
            status="to-review",
            title="Refinement only spec",
            when="2026-11-09",
            slug="refinement-only",
        )
        builder.spec(
            id6="sp3003",
            status="to-review",
            title="Wrong type spec",
            when="2026-11-09",
            slug="wrong-type",
        )
        builder.spec(
            id6="sp3004",
            status="to-review",
            title="Malformed review spec",
            when="2026-11-09",
            slug="malformed-review",
        )

        # Unattested before any review exists
        missing_before = rf.review_attestation_missing(tmp_path, "sp3001", "spec")
        assert missing_before is not None
        assert "sp3001" in missing_before

        # Gate review attests sp3001
        builder.review(
            "sp3001",
            subject_type="spec",
            when="2026-11-09",
            set="demo",
            order=1,
            slug="attested-spec",
            reviewer="tester",
            verdict="APPROVE",
            rounds=[rf.Round(1, (_finding("SR-01", "low", "fixed"),), ())],
        )
        assert rf.review_attestation_missing(tmp_path, "sp3001", "spec") is None

        # Refinement review never attests sp3002
        builder.review(
            "sp3002",
            subject_type="spec",
            when="2026-11-09",
            set="demo",
            order=2,
            slug="spec-refinement-sp3002",
            reviewer="tester",
            verdict="REVIEWED - NO MATERIAL IMPROVEMENTS FOUND IN THIS ITERATION",
            review_kind="refinement",
            rounds=[rf.Round(1, (_finding("SR-01", "low", "fixed"),), ())],
        )
        refinement_reason = rf.review_attestation_missing(tmp_path, "sp3002", "spec")
        assert refinement_reason is not None
        assert "REFINEMENT" in refinement_reason

        # Wrong Subject-Type (ipd instead of spec) refuses sp3003
        builder.review(
            "sp3003",
            subject_type="ipd",
            when="2026-11-09",
            set="demo",
            order=3,
            slug="wrong-type",
            reviewer="tester",
            verdict="APPROVE",
            rounds=[rf.Round(1, (_finding("PR-01", "low", "fixed"),), ())],
        )
        wrong_type_reason = rf.review_attestation_missing(tmp_path, "sp3003", "spec")
        assert wrong_type_reason is not None
        assert "different subject type" in wrong_type_reason

        # Malformed review refuses sp3004
        bad_spec_rev = (
            tmp_path
            / ".aw"
            / "records"
            / "reviews"
            / "20261109-demo-04-sp3004-malformed.review.md"
        )
        bad_spec_rev.write_text(
            str(
                RecordBuilder().review(
                    "sp3004",
                    subject_type="spec",
                    reviewed_at="2026-11-09",
                    reviewer="tester",
                    verdict="APPROVE",
                    text_only=True,
                )
            ).split("\n## Round 1", 1)[0]
            + "\n",
            encoding="utf-8",
        )
        malformed_reason = rf.review_attestation_missing(tmp_path, "sp3004", "spec")
        assert malformed_reason is not None
        assert "does NOT parse" in malformed_reason

        # Empty id6 and missing repo fail closed
        assert rf.review_attestation_missing(tmp_path, "", "spec") is not None
        assert (
            rf.review_attestation_missing(tmp_path / "does-not-exist", "sp3001", "spec")
            is not None
        )


@pytest.mark.core
class TestArtifactAuditReaders:
    """Pins read_declared_status (multi-type + D-1), audit_artifact, and audit_tracked_artifact."""

    def test_read_declared_status_across_plan_spec_backlog_and_non_plan(
        self, tmp_path: Path
    ) -> None:
        builder = RecordBuilder(tmp_path)
        plan_p = builder.plan(
            id6="aa1001",
            status="approved",
            when="2026-11-09",
            set="aud",
            order=1,
            slug="plan-one",
        )
        spec_p = builder.spec(
            id6="aa1002",
            status="implemented",
            when="2026-11-09",
            slug="spec-one",
            disposition="implemented",
        )
        bk_p = builder.backlog(
            id6="aa1003",
            status="graduated",
            when="2026-11-09",
            set="aud",
            order=1,
            slug="bk-one",
            disposition="graduated",
        )

        assert artifact_audit.read_declared_status(plan_p) == "approved"
        assert artifact_audit.read_declared_status(spec_p) == "implemented"
        assert artifact_audit.read_declared_status(bk_p) == "graduated"

        # Non-plan standalone file with multi-word status stays None.
        standalone = tmp_path / "standalone.md"
        standalone.write_text(
            RecordBuilder().plan(
                id6="aa1004",
                body="",
                raw_fields={"Status": "EXECUTED (approved by maintainer)"},
                text_only=True,
            ),
            encoding="utf-8",
        )
        assert artifact_audit.read_declared_status(standalone) is None

        # Missing file returns None without raising.
        assert artifact_audit.read_declared_status(tmp_path / "missing.md") is None

    def test_audit_artifact_and_tracked_artifact_verdicts(self, tmp_path: Path) -> None:
        builder = RecordBuilder(tmp_path)
        ex_plan = builder.plan(
            id6="aa2001",
            status="executed",
            when="2026-11-09",
            set="aud",
            order=1,
            slug="clean-exec",
            disposition="executed",
        )
        clean = artifact_audit.audit_artifact(tmp_path, "aa2001", status="executed")
        assert not clean.has_discrepancy
        assert clean.file_status == "executed"
        assert clean.difference_class == artifact_audit.CLASS_UNCHANGED

        # Tracked-only sweep: terminal file declaring a different terminal status flags location_mismatch.
        mismatch_plan = builder.plan(
            id6="aa2002",
            status="superseded",
            when="2026-11-09",
            set="aud",
            order=2,
            slug="wrong-terminal",
            disposition="executed",
        )
        tracked_clean = artifact_audit.audit_tracked_artifact(tmp_path, ex_plan)
        assert tracked_clean is None
        tracked_drift = artifact_audit.audit_tracked_artifact(tmp_path, mismatch_plan)
        assert tracked_drift is not None
        assert tracked_drift.location_mismatch is True
        assert tracked_drift.actual_dir == "executed"
        assert tracked_drift.expected_dir == "superseded"


class TestReviewsModuleAuditReaders:
    """Pins reviews._resolve_selector_paths, collect_decisions, and run_decisions."""

    def test_resolve_selector_paths_and_collect_decisions(self, tmp_path: Path) -> None:
        builder = RecordBuilder(tmp_path)
        builder.plan(
            id6="rv1001",
            status="to-review",
            when="2026-11-09",
            set="revset",
            order=1,
            slug="first-plan",
        )
        rev1 = builder.review(
            "rv1001",
            when="2026-11-09",
            set="revset",
            order=1,
            slug="first-plan",
            reviewer="tester",
            verdict="APPROVE",
            rounds=[
                rf.Round(
                    1, (_finding("F-1", "low", "fixed"),), (_decision("D-1", "yes"),)
                ),
                rf.Round(
                    2, (_finding("F-1", "low", "fixed"),), (_decision("D-2", "no"),)
                ),
            ],
        )
        builder.plan(
            id6="rv1002",
            status="to-review",
            when="2026-11-09",
            set="revset",
            order=2,
            slug="second-plan",
        )
        builder.review(
            "rv1002",
            when="2026-11-09",
            set="revset",
            order=2,
            slug="second-plan",
            reviewer="tester",
            verdict="APPROVE",
            rounds=[
                rf.Round(
                    1, (_finding("F-2", "low", "fixed"),), (_decision("D-9", "yes"),)
                ),
            ],
        )

        # Direct path and subject id6 selector resolve to rev1.
        direct_paths, note = reviews._resolve_selector_paths(tmp_path, str(rev1))
        assert direct_paths == [rev1]
        assert note == ""

        sel_paths, sel_note = reviews._resolve_selector_paths(tmp_path, "rv1001")
        assert sel_paths == [rev1]
        assert sel_note == ""

        # Unknown selector returns empty with an explanatory note.
        miss_paths, miss_note = reviews._resolve_selector_paths(tmp_path, "zzzzzz")
        assert miss_paths == []
        assert "zzzzzz" in miss_note

        # collect_decisions gathers all rounds by default, or current round only.
        all_rows, diags = reviews.collect_decisions(tmp_path)
        assert diags == []
        assert [(r.subject_id, r.id, r.round_number) for r in all_rows] == [
            ("rv1001", "D-1", 1),
            ("rv1001", "D-2", 2),
            ("rv1002", "D-9", 1),
        ]

        cur_rows, _ = reviews.collect_decisions(tmp_path, current_round_only=True)
        assert [(r.subject_id, r.id) for r in cur_rows] == [
            ("rv1001", "D-2"),
            ("rv1002", "D-9"),
        ]

        # run_decisions JSON output filters by selector and --irreversible.
        buf = io.StringIO()
        args = SimpleNamespace(
            dir=str(tmp_path),
            selector="rv1001",
            irreversible=True,
            agent=False,
            json=True,
            no_color=True,
        )
        with redirect_stdout(buf):
            rc = reviews.run_decisions(args)
        assert rc == 0
        payload = json.loads(buf.getvalue())
        data = payload.get("data", payload)
        assert data["total"] == 1
        assert data["decisions"][0]["id"] == "D-2"
        assert data["decisions"][0]["subject_id"] == "rv1001"

    @pytest.mark.core
    def test_resolve_selector_paths_matches_cached_subject_id_with_distinct_filename_ref(
        self, tmp_path: Path
    ) -> None:
        builder = RecordBuilder(tmp_path)
        builder.plan(
            id6="rv2001",
            status="to-review",
            when="2026-11-09",
            set="revset",
            order=3,
            slug="plan-with-ref-review",
        )
        rev_dir = tmp_path / ".aw" / "records" / "reviews"
        rev_dir.mkdir(parents=True, exist_ok=True)
        # Filename carries ref id6 `ref999`, while the 4.1a mirror declares `subject_id: rv2001`.
        created_rev = Path(
            builder.review(
                "rv2001",
                subject_type="ipd",
                when="2026-11-09",
                set="revset",
                order=3,
                slug="distinct-filename",
                review_ref="ref999",
                reviewer="tester",
                verdict="APPROVE",
                rounds=[
                    rf.Round(
                        1,
                        (_finding("F-3", "low", "fixed"),),
                        (_decision("D-3", "yes"),),
                    )
                ],
            )
        )
        ref_rev = rev_dir / "20261109-revset-03-ref999-distinct-filename.review.md"
        if created_rev != ref_rev:
            created_rev.rename(ref_rev)

        matched, note = reviews._resolve_selector_paths(tmp_path, "rv2001")
        assert matched == [ref_rev]
        assert note == ""

    @pytest.mark.core
    def test_resolve_selector_paths_legacy_agents_dir_does_not_leak_other_subjects(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / ".git").mkdir()
        (tmp_path / ".aw" / "records").mkdir(parents=True)
        retention_manifest = (
            tmp_path
            / ".aw"
            / "state"
            / "durable"
            / "migrations"
            / "retention_manifest.json"
        )
        retention_manifest.parent.mkdir(parents=True)
        retention_manifest.write_text("{}\n", encoding="utf-8")
        legacy_dir = tmp_path / ".agents" / "reviews"
        legacy_dir.mkdir(parents=True)
        assert legacy_dir in rf.review_dirs(tmp_path)
        rev_a = legacy_dir / "20261109-leg-01-leg101-first.review.md"
        rev_b = legacy_dir / "20261109-leg-02-leg202-second.review.md"
        rf.write_review(
            rev_a,
            subject_id="leg101",
            subject_type="ipd",
            reviewed_at="2026-11-09",
            reviewer="tester",
            verdict="APPROVE",
            rounds=[
                rf.Round(
                    1, (_finding("F-1", "low", "fixed"),), (_decision("D-1", "yes"),)
                )
            ],
        )
        rf.write_review(
            rev_b,
            subject_id="leg202",
            subject_type="ipd",
            reviewed_at="2026-11-09",
            reviewer="tester",
            verdict="APPROVE",
            rounds=[
                rf.Round(
                    1, (_finding("F-2", "low", "fixed"),), (_decision("D-2", "yes"),)
                )
            ],
        )

        # Unrelated id6 must not match legacy reviews belonging to other subjects.
        miss_paths, miss_note = reviews._resolve_selector_paths(tmp_path, "zzzzzz")
        assert miss_paths == []
        assert "zzzzzz" in miss_note

        # Matching id6 returns only its own legacy review, not siblings in .agents/reviews.
        hit_paths, hit_note = reviews._resolve_selector_paths(tmp_path, "leg101")
        assert hit_paths == [rev_a]
        assert hit_note == ""

    def test_review_findings_attestation_matches_cached_query(
        self, tmp_path: Path
    ) -> None:
        from agent_workflows import artifact_meta as _am

        builder = RecordBuilder(tmp_path)
        builder.spec(
            id6="sp4001",
            status="to-review",
            title="Cached query spec",
            when="2026-11-09",
            slug="cached-query-spec",
        )
        builder.review(
            "sp4001",
            subject_type="spec",
            when="2026-11-09",
            set="demo",
            order=1,
            slug="cached-query-spec",
            reviewer="tester",
            verdict="APPROVE",
            rounds=[rf.Round(1, (_finding("SR-01", "low", "fixed"),), ())],
        )
        ctx = _am.legacy_context(tmp_path)
        q_rows = _am.query(latest_gate_review_of="sp4001", project_context=ctx)
        assert [s.id6 for s in q_rows] == ["sp4001"]
        assert rf.review_attestation_missing(tmp_path, "sp4001", "spec") is None
        assert rf.review_attestation_missing(tmp_path, "sp4001", "ipd") is not None

        # Refinement-only spec has no gate row in query(latest_gate_review_of=...) and is refused.
        builder.spec(
            id6="sp4002",
            status="to-review",
            title="Refinement query spec",
            when="2026-11-09",
            slug="refinement-query-spec",
        )
        builder.review(
            "sp4002",
            subject_type="spec",
            when="2026-11-09",
            set="demo",
            order=2,
            slug="spec-refinement-sp4002",
            reviewer="tester",
            verdict="REVIEWED - NO MATERIAL IMPROVEMENTS FOUND IN THIS ITERATION",
            review_kind="refinement",
            rounds=[rf.Round(1, (_finding("SR-01", "low", "fixed"),), ())],
        )
        assert _am.query(latest_gate_review_of="sp4002", project_context=ctx) == []
        ref_reason = rf.review_attestation_missing(tmp_path, "sp4002", "spec")
        assert ref_reason is not None
        assert "REFINEMENT" in ref_reason


_SNAPSHOT_DEFAULT_OQ = (
    "### OQ-01: Sample open question\n\n"
    "- Blocking: no\n"
    "- Status: resolved\n"
    "- Owner: tester\n"
    "- Resolution or deferral rationale: resolved."
)

_SNAPSHOT_DEFAULT_HISTORY = (
    "- 2026-11-09 to-review (tester): authored.",
    "- 2026-11-09 draft (tester): created.",
)

_SNAPSHOT_BODY = """## Goal

Pin observable behavior of the snapshot metadata readers.

## Detailed Implementation Checklist (TODO)

### Task group 1: main

- [ ] E-01 Perform sample step.
  - Depends on: none
  - Expected outcome: sample step works
  - Execution state: pending

## Project conventions discovered (Step 0)

- none

## Findings

- none

## Proposed changes (ordered, validatable)

1. Sample step (E-01).

## Deferred / out of scope (with reason)

- none
  - Carrier: none

## Scope check

- Over-scope: none.
- Under-scope: none.

## Required tests / validation

- sample test

## Spec / documentation sync

None needed.

## Open questions

### OQ-01: Sample open question

- Blocking: no
- Status: resolved
- Owner: tester
- Resolution or deferral rationale: resolved.

## Validation and cross-check (verify before reporting done)

- [ ] V-01 validates E-01
  - Required evidence: paste output
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: small
- Cohesion rationale: none"""


def _snapshot_plan(
    *,
    plan_role: str = "child",
    scope_paths: str = "agent_workflows/demo.py, docs/demo.spec.md",
    item_dependencies: str = "executed:33reh-nuq85",
    status: str = "to-review",
    priority: str = "medium",
    work_kind: str = "feature",
    set_val: str = "demo (demo set description)",
    order: int = 2,
    id6: str = "sq1001",
    readiness: str | None = None,
    review_depth: str | None = None,
    history: tuple[str, ...] | list[str] = _SNAPSHOT_DEFAULT_HISTORY,
    open_questions: str | list[str] = _SNAPSHOT_DEFAULT_OQ,
    extra_raw: dict[str, object] | None = None,
) -> str:
    raw: dict[str, object] = {
        "Concern": "Pin reader behavior before and after moving onto artifact_meta.",
        "Scope": "Snapshot reader tests only.",
    }
    if extra_raw:
        raw.update(extra_raw)
    extra: dict[str, object] = {}
    if review_depth is not None:
        extra["review_depth"] = review_depth
    return str(
        RecordBuilder().plan(
            title="Pinning snapshot plan",
            when="2026-11-09",
            plan_role=plan_role,
            scope_paths=scope_paths,
            item_dependencies=item_dependencies,
            status=status,
            priority=priority,
            work_kind=work_kind,
            set=set_val,
            order=order,
            highest_e_allocated="01",
            author="tester",
            id6=id6,
            readiness=readiness,
            history=list(history),
            body=_SNAPSHOT_BODY,
            open_questions=open_questions,
            raw_fields=raw,
            text_only=True,
            **extra,
        )
    )


def _snapshot_state(
    *,
    plan_role: str = "child",
    scope_paths: str = "agent_workflows/demo.py, docs/demo.spec.md",
    item_dependencies: str = "executed:33reh-nuq85",
    status: str = "to-review",
    priority: str = "medium",
    work_kind: str = "feature",
    set_val: str | None = "demo (demo set description)",
    order: int = 2,
    id6: str = "sq1001",
    readiness: str | None = None,
    review_depth: str | None = None,
    extra_fields: dict[str, object] | None = None,
) -> artifact_meta.State:
    set_id = set_val.split()[0] if set_val else None
    fields: dict[str, object] = {
        "title": "Pinning snapshot plan",
        "plan_role": plan_role,
        "scope_paths": scope_paths,
        "item_dependencies": item_dependencies,
        "status": status,
        "priority": priority,
        "work_kind": work_kind,
        "order": order,
        "highest_e_allocated": "01",
        "author": "tester",
        "created_day": "2026-11-09",
    }
    if set_id is not None:
        fields["set"] = set_id
    if readiness is not None:
        fields["readiness"] = readiness
    if review_depth is not None:
        fields["review_depth"] = review_depth
    if extra_fields:
        fields.update(extra_fields)
    return artifact_meta.State(
        id6=id6,
        type="ipd",
        status=status,
        set_id=set_id,
        order_nn=order,
        created_day="2026-11-09",
        fields=fields,
    )


_SNAPSHOT_PLAN = _snapshot_plan()
_SNAPSHOT_STATE = _snapshot_state()
_SNAPSHOT_BASE_HISTORY: list[dict[str, object]] = [
    {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-11-09T00:00:00Z",
        "actor": {"tool": "tester"},
        "op": "create",
        "path": "plans/pending/20261109-demo-02-sq1001-pin.ipd.md",
        "fields": {"status": "draft"},
    },
    {
        "v": 1,
        "seq": 2,
        "append": 2,
        "at": "2026-11-09T01:00:00Z",
        "actor": {"tool": "tester"},
        "op": "transition",
        "from": "draft",
        "to": "to-review",
        "message": "authored.",
    },
]


@pytest.mark.core
class TestReviewSequenceReaders:
    """Pins review_sequence metadata reads (structural_diff, check_S5, verdict_outputs, restore_pre_s7_plan, check_S7)."""

    def test_sequence_structural_diff_front_matter_and_body_invariants(self) -> None:
        assert review_sequence.structural_diff(
            _SNAPSHOT_PLAN,
            _SNAPSHOT_PLAN,
            state_before=_SNAPSHOT_STATE,
            state_after=_SNAPSHOT_STATE,
        ) == ([], [])
        assert review_sequence.structural_diff("", "") == ([], [])
        headerless = "# IPD: No metadata\n\n## Goal\nBody only.\n"
        assert review_sequence.structural_diff(headerless, headerless) == ([], [])

        # Canonical front-matter field edits report canonical bullet names.
        for overrides, expected_name in (
            ({"priority": "high"}, "Priority"),
            ({"plan_role": "orchestrator"}, "Kind"),
            ({"scope_paths": "agent_workflows/other.py"}, "Scope-Paths"),
            ({"item_dependencies": "none"}, "Item-Dependencies"),
            ({"status": "reviewed"}, "Status"),
            ({"set_val": "other (renamed)"}, "Set"),
            ({"order": 3}, "Order"),
            ({"id6": "sq9999"}, "Id"),
        ):
            changed = _snapshot_plan(**overrides)
            changed_state = _snapshot_state(**overrides)
            refused, confirm = review_sequence.structural_diff(
                _SNAPSHOT_PLAN,
                changed,
                state_before=_SNAPSHOT_STATE,
                state_after=changed_state,
            )
            assert len(refused) == 1
            assert f"Front-matter field {expected_name!r} changed" in refused[0]
            assert confirm == []

        # Adding Readiness, Review-Depth, or an extra field is refused with its field name.
        with_extra_state = _snapshot_state(
            readiness="go",
            review_depth="standard",
            extra_fields={"custom_note": "extra value"},
        )
        refused_extra, confirm_extra = review_sequence.structural_diff(
            _SNAPSHOT_PLAN,
            _SNAPSHOT_PLAN,
            state_before=_SNAPSHOT_STATE,
            state_after=with_extra_state,
        )
        assert confirm_extra == []
        assert any("'Readiness'" in msg for msg in refused_extra)
        assert any("'Review-Depth'" in msg for msg in refused_extra)
        assert any("'Custom-Note'" in msg for msg in refused_extra)

        # Body confirm-only edit produces confirm without refused.
        confirm_edit = _SNAPSHOT_PLAN.replace(
            "- Expected outcome: sample step works",
            "- Expected outcome: sample step works cleanly",
        )
        ref_c, conf_c = review_sequence.structural_diff(
            _SNAPSHOT_PLAN,
            confirm_edit,
            state_before=_SNAPSHOT_STATE,
            state_after=_SNAPSHOT_STATE,
        )
        assert ref_c == []
        assert len(conf_c) == 1
        assert "Expected outcome changed" in conf_c[0]

    def test_sequence_check_s5_declared_id_and_idless_fallback(self) -> None:
        review_with_high = (
            "## Round 1\n\n"
            "### Findings\n"
            "| Id | Severity | Scope | Area | Evidence | Finding | Remediation risk | Decision | Resolution |\n"
            "|---|---|---|---|---|---|---|---|---|\n"
            "| F-01 | high | in-scope | rubric | a.py:1 | unescalated | low | open | pending |\n"
        )
        # Declared id catches unescalated high finding.
        err = review_sequence.check_S5(
            _SNAPSHOT_PLAN, _SNAPSHOT_PLAN, review_with_high, ""
        )
        assert err is not None
        assert "check.review-finding-unescalated" in err

        # Escalating F-01 clears check_S5.
        escalated = _snapshot_plan(
            open_questions=[
                _SNAPSHOT_DEFAULT_OQ,
                "",
                "### OQ-02: Escalated F-01\n\n"
                "- Blocking: yes\n"
                "- Status: open\n"
                "- Finding: F-01\n"
                "- Resolution or deferral rationale: pending.",
            ]
        )
        assert (
            review_sequence.check_S5(_SNAPSHOT_PLAN, escalated, review_with_high, "")
            is None
        )

        # Id-less snippet (no mirror id, no plan_path) does not synthesize a derived id6.
        idless_plan = _snapshot_plan(extra_raw={"Id": None})
        assert (
            review_sequence.check_S5(idless_plan, idless_plan, review_with_high, "")
            is None
        )

        # Missing Status in open question still fails on an id-less snippet.
        bad_oq = _snapshot_plan(
            extra_raw={"Id": None},
            open_questions=(
                "### OQ-01: Sample open question\n\n"
                "- Blocking: no\n"
                "- Owner: tester\n"
                "- Resolution or deferral rationale: resolved."
            ),
        )
        err_bad_oq = review_sequence.check_S5(idless_plan, bad_oq, "", "")
        assert err_bad_oq is not None
        assert "Blocking:" in err_bad_oq and "Status:" in err_bad_oq

    def test_sequence_verdict_outputs_and_restore_pre_s7_plan(self) -> None:
        assert review_sequence.verdict_outputs("") == (None, None, "")
        assert review_sequence.verdict_outputs(
            _SNAPSHOT_PLAN, state=_SNAPSHOT_STATE, history=_SNAPSHOT_BASE_HISTORY
        ) == (
            None,
            "to-review",
            "",
        )

        reviewed_plan = _snapshot_plan(status="reviewed", readiness="GO")
        reviewed_state = _snapshot_state(status="reviewed", readiness="GO")
        reviewed_history = [
            *_SNAPSHOT_BASE_HISTORY,
            {
                "v": 1,
                "seq": 3,
                "append": 3,
                "at": "2026-11-09T02:00:00Z",
                "actor": {"tool": "plan-review"},
                "op": "review",
                "review_kind": "gate",
                "round": 1,
                "verdict": "APPROVE",
                "readiness": "go",
            },
        ]
        rd, st, newest = review_sequence.verdict_outputs(
            reviewed_plan, state=reviewed_state, history=reviewed_history
        )
        assert rd == "go"
        assert st == "reviewed"
        assert "APPROVE" in newest

        bad_readiness_state = _snapshot_state(
            status="reviewed", readiness="invalid-val"
        )
        rd_bad, st_bad, _ = review_sequence.verdict_outputs(
            reviewed_plan, state=bad_readiness_state, history=_SNAPSHOT_BASE_HISTORY
        )
        assert rd_bad is None
        assert st_bad == "reviewed"

        # restore_pre_s7_plan reverts the in-file mirror status while keeping body edits.
        mutated = reviewed_plan.replace(
            "Pin observable behavior of the snapshot metadata readers.",
            "Pin observable behavior (body edit kept).",
        )
        restored = review_sequence.restore_pre_s7_plan(_SNAPSHOT_PLAN, mutated)
        rd_res, st_res, newest_res = review_sequence.verdict_outputs(restored)
        assert rd_res is None
        assert st_res == "to-review"
        assert newest_res == ""
        assert "body edit kept" in restored

    def test_sequence_check_s7_readiness_status_and_exhausted_repair(self) -> None:
        # Condition (a): valid readiness + reviewed + 1 verdict history entry passes.
        good_a = _snapshot_plan(status="reviewed", readiness="go-pending-approval")
        good_a_state = _snapshot_state(
            status="reviewed", readiness="go-pending-approval"
        )
        good_a_history = [
            *_SNAPSHOT_BASE_HISTORY,
            {
                "v": 1,
                "seq": 3,
                "append": 3,
                "at": "2026-11-09T02:00:00Z",
                "actor": {"tool": "plan-review"},
                "op": "review",
                "review_kind": "gate",
                "round": 1,
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
            },
        ]
        assert (
            review_sequence.check_S7(
                _SNAPSHOT_PLAN,
                good_a,
                "## Round 1\n",
                "",
                state_before=_SNAPSHOT_STATE,
                state_after=good_a_state,
                history_before=_SNAPSHOT_BASE_HISTORY,
                history_after=good_a_history,
            )
            is None
        )

        # Condition (b): no readiness + to-review + exhausted repair in review + 1 verdict entry passes.
        good_b_history = [
            *_SNAPSHOT_BASE_HISTORY,
            {
                "v": 1,
                "seq": 3,
                "append": 3,
                "at": "2026-11-09T02:00:00Z",
                "actor": {"tool": "plan-review"},
                "op": "review",
                "review_kind": "gate",
                "round": 1,
                "verdict": "REJECT - NEEDS REPLAN",
            },
        ]
        assert (
            review_sequence.check_S7(
                _SNAPSHOT_PLAN,
                _SNAPSHOT_PLAN,
                "## Round 1\nExhausted orchestrator repair.\n",
                "",
                state_before=_SNAPSHOT_STATE,
                state_after=_SNAPSHOT_STATE,
                history_before=_SNAPSHOT_BASE_HISTORY,
                history_after=good_b_history,
            )
            is None
        )

        # Invalid readiness value fails closed.
        bad_rd_state = _snapshot_state(status="reviewed", readiness="maybe")
        err_bad_rd = review_sequence.check_S7(
            _SNAPSHOT_PLAN,
            good_a,
            "## Round 1\n",
            "",
            state_before=_SNAPSHOT_STATE,
            state_after=bad_rd_state,
            history_before=_SNAPSHOT_BASE_HISTORY,
            history_after=good_a_history,
        )
        assert err_bad_rd is not None
        assert "One of: (a)" in err_bad_rd


@pytest.mark.core
class TestReviewTierReaders:
    """Pins review_tier.tier_facts metadata reads and TODO exclusion."""

    def test_tier_facts_reads_kind_set_scope_paths_and_todo_exclusion(self) -> None:
        facts = review_tier.tier_facts(_SNAPSHOT_PLAN, state=_SNAPSHOT_STATE)
        assert facts["kind"] == "child"
        assert facts["in_set"] is True
        assert facts["scope_paths"] == ["agent_workflows/demo.py", "docs/demo.spec.md"]
        assert facts["names_spec"] is True
        assert facts["e_items"] == 1
        assert facts["task_groups"] == 1
        assert facts["exceeds_size"] is False

        # Orchestrator without Set and with TODO-prefixed Scope-Paths.
        for todo_val in ("TODO", "TODO fill in", "TODO(later)", "TODO: pending"):
            todo_state = _snapshot_state(
                plan_role="orchestrator",
                scope_paths=todo_val,
                set_val=None,
            )
            f_todo = review_tier.tier_facts(_SNAPSHOT_PLAN, state=todo_state)
            assert f_todo["kind"] == "orchestrator"
            assert f_todo["in_set"] is False
            assert f_todo["scope_paths"] is None
            assert f_todo["names_spec"] is False

        # Empty and headerless plans return safe defaults without raising.
        f_empty = review_tier.tier_facts("")
        assert f_empty == {
            "kind": None,
            "scope_paths": None,
            "names_spec": False,
            "e_items": 0,
            "task_groups": 0,
            "exceeds_size": False,
            "in_set": False,
        }
        f_headerless = review_tier.tier_facts("# IPD: Headerless\n\n## Goal\nText.\n")
        assert f_headerless["kind"] is None
        assert f_headerless["in_set"] is False
        assert f_headerless["scope_paths"] is None


@pytest.mark.core
class TestReviewRereviewReaders:
    """Pins review_rereview.rereview_triggers and check_limit_s7 metadata reads."""

    def test_rereview_triggers_scope_paths_item_deps_and_empty_inputs(self) -> None:
        assert (
            review_rereview.rereview_triggers(
                _SNAPSHOT_PLAN,
                _SNAPSHOT_PLAN,
                after_r_text=None,
                state_start=_SNAPSHOT_STATE,
                state_now=_SNAPSHOT_STATE,
            )
            == []
        )
        assert review_rereview.rereview_triggers("", "", after_r_text=None) == []

        sp_state = _snapshot_state(scope_paths="agent_workflows/demo.py")
        sp_reasons = review_rereview.rereview_triggers(
            _SNAPSHOT_PLAN,
            _SNAPSHOT_PLAN,
            after_r_text=None,
            state_start=_SNAPSHOT_STATE,
            state_now=sp_state,
        )
        assert len(sp_reasons) == 1
        assert "Scope-Paths changed" in sp_reasons[0]

        dep_state = _snapshot_state(
            item_dependencies="executed:33reh-nuq85, executed:96jav-hug94"
        )
        dep_reasons = review_rereview.rereview_triggers(
            _SNAPSHOT_PLAN,
            _SNAPSHOT_PLAN,
            after_r_text=None,
            state_start=_SNAPSHOT_STATE,
            state_now=dep_state,
        )
        assert len(dep_reasons) == 1
        assert "Item-Dependencies changed" in dep_reasons[0]

        both_state = _snapshot_state(
            scope_paths="none",
            item_dependencies="executed:33reh-nuq85, executed:96jav-hug94",
        )
        both_reasons = review_rereview.rereview_triggers(
            _SNAPSHOT_PLAN,
            _SNAPSHOT_PLAN,
            after_r_text=None,
            state_start=_SNAPSHOT_STATE,
            state_now=both_state,
        )
        assert len(both_reasons) == 2

    def test_rereview_check_limit_s7_readiness_case_and_blocking_oq(self) -> None:
        # Lowercase and uppercase NO-GO with a new Blocking: yes open question pass.
        after_with_oq = _snapshot_plan(
            open_questions=[
                _SNAPSHOT_DEFAULT_OQ,
                "",
                "### OQ-02: Limit reached\n\n"
                "- Blocking: yes\n"
                "- Status: open\n"
                "- Resolution or deferral rationale: active changes.",
            ],
        )
        for rd_val in ("no-go", "NO-GO"):
            after_state = _snapshot_state(readiness=rd_val)
            assert (
                review_rereview.check_limit_s7(
                    _SNAPSHOT_PLAN, after_with_oq, state_after=after_state
                )
                is None
            )

        # Wrong or absent Readiness fails.
        err_go = review_rereview.check_limit_s7(
            _SNAPSHOT_PLAN, after_with_oq, state_after=_snapshot_state(readiness="go")
        )
        assert err_go is not None
        assert "- Readiness: no-go" in err_go

        err_absent = review_rereview.check_limit_s7(
            _SNAPSHOT_PLAN, _SNAPSHOT_PLAN, state_after=_SNAPSHOT_STATE
        )
        assert err_absent is not None
        assert "- Readiness: no-go" in err_absent

        # Readiness no-go without a new blocking open question fails.
        err_no_oq = review_rereview.check_limit_s7(
            _SNAPSHOT_PLAN,
            _SNAPSHOT_PLAN,
            state_after=_snapshot_state(readiness="no-go"),
        )
        assert err_no_oq is not None
        assert "Blocking: yes" in err_no_oq


def _make_orch_body(setid: str, child_rows: list[tuple[str, str, str]]) -> str:
    table_rows = "\n".join(
        f"| {ord_tok} | {cid} | pending | {cpath} | none |"
        for ord_tok, cid, cpath in child_rows
    )
    first_cid = child_rows[0][1] if child_rows else "chd001"
    return (
        "## Goal\n\n"
        f"Orchestrate set {setid}.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        f"- [ ] E-01 CONFIRM {first_cid} REACHED executed\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Child IPDs, sequence, and dependencies\n\n"
        "| Order | Id | Status | Plan | Depends on |\n"
        "|---|---|---|---|---|\n"
        f"{table_rows}\n\n"
        "## Completion criteria (the whole Set is done only when)\n\n- None.\n\n"
        "## Cross-IPD validation\n\n- None.\n\n"
        "## Deferred / out of scope (with reason)\n\n- None.\n\n"
        "## Scope check\n\n- None.\n\n"
        "## Required tests / validation\n\n- None.\n\n"
        "## Open questions\n\n- None.\n\n"
        "## Validation and cross-check (verify before reporting the Set complete)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: check.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n- None.\n"
    )


class TestOrchestratorReadinessReaders:
    """Pins orchestrator_readiness.resolve_all_set_memberships, review_readiness, and run_coverage."""

    @pytest.mark.core
    def test_orchestrator_resolve_all_set_memberships_and_skips_idless(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / ".git").mkdir()
        builder = RecordBuilder(tmp_path)
        orch_a = Path(
            builder.plan(
                id6="or1001",
                plan_role="orchestrator",
                status="to-review",
                when="2026-11-09",
                set="alpha",
                order=0,
                slug="alpha-orch",
                body=_make_orch_body(
                    "alpha",
                    [
                        (
                            "01",
                            "ch1001",
                            ".aw/records/plans/pending/20261109-alpha-01-ch1001-first.ipd.md",
                        )
                    ],
                ),
            )
        )
        ch1 = Path(
            builder.plan(
                id6="ch1001",
                plan_role="child",
                status="to-review",
                when="2026-11-09",
                set="alpha",
                order=1,
                slug="first",
                body=_CONFORMING_CHILD_BODY,
            )
        )
        ch2 = Path(
            builder.plan(
                id6="ch1002",
                plan_role="child",
                status="executed",
                disposition="executed",
                when="2026-11-09",
                set="alpha",
                order=2,
                slug="second",
                body=_CONFORMING_CHILD_BODY,
            )
        )

        # Id-less file with no mirror/log must be skipped.
        cfg_dir = tmp_path / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
        )
        idless = (
            tmp_path
            / ".aw"
            / "records"
            / "plans"
            / "pending"
            / "20260101-1200-03-legacy-no-id.ipd.md"
        )
        idless.write_text(
            "# IPD: Legacy without id\n\n## Goal\n\nNo id.\n",
            encoding="utf-8",
        )

        memberships = orchestrator_readiness.resolve_all_set_memberships(tmp_path)
        assert "alpha" in memberships
        alpha = memberships["alpha"]
        assert alpha.orchestrator is not None
        assert alpha.orchestrator.id6 == "or1001"
        assert alpha.orchestrator.path.resolve() == orch_a.resolve()
        assert [c.id6 for c in alpha.children] == ["ch1001", "ch1002"]
        assert [c.status for c in alpha.children] == ["to-review", "executed"]
        assert [c.path.resolve() for c in alpha.children] == [
            ch1.resolve(),
            ch2.resolve(),
        ]

    def test_orchestrator_review_readiness_tracked_and_untracked_plans(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        (repo / ".git").mkdir(parents=True)
        builder = RecordBuilder(repo)
        child_rel = ".aw/records/plans/pending/20261109-gamma-01-ch3001-work.ipd.md"
        orch_p = Path(
            builder.plan(
                id6="or3001",
                plan_role="orchestrator",
                status="to-review",
                when="2026-11-09",
                set="gamma",
                order=0,
                slug="gamma-orch",
                priority="medium",
                work_kind="chore",
                author="tester",
                highest_e_allocated="01",
                scope_paths="none",
                item_dependencies="none",
                body=_make_orch_body("gamma", [("01", "ch3001", child_rel)]),
                raw_fields={"Concern": "gamma concern.", "Scope": "gamma scope."},
            )
        )
        child_p = Path(
            builder.plan(
                id6="ch3001",
                plan_role="child",
                status="to-review",
                when="2026-11-09",
                set="gamma",
                order=1,
                slug="work",
                priority="medium",
                work_kind="chore",
                author="tester",
                body=_CONFORMING_CHILD_BODY,
                raw_fields={
                    "Concern": "sample.",
                    "Scope": "sample.",
                    "Item-Dependencies": None,
                    "Scope-Paths": None,
                    "Highest E allocated": "01",
                },
            )
        )
        coverage_record.write(orch_p, "pass", model="fixture", tool="test")

        # Non-orchestrator child returns applies=False, ready=True with metadata populated.
        child_res = orchestrator_readiness.review_readiness(repo, child_p, ask=False)
        assert child_res.applies is False
        assert child_res.ready is True
        assert child_res.id6 == "ch3001"
        assert child_res.setid == "gamma"

        # Tracked ready orchestrator passes (both uncached and with warmed SQLite cache).
        orch_res = orchestrator_readiness.review_readiness(repo, orch_p, ask=False)
        assert orch_res.applies is True
        assert orch_res.ready is True, [f.detail for f in orch_res.findings]
        assert orch_res.id6 == "or3001"
        assert orch_res.setid == "gamma"

        from agent_workflows import artifact_meta as _am

        ctx = _am.legacy_context(repo)
        _am.query(type="ipd", project_context=ctx)
        assert (Path(ctx.logical_roots["state"]) / "index.db").exists()
        orch_cached = orchestrator_readiness.review_readiness(repo, orch_p, ask=False)
        assert orch_cached.applies is True
        assert orch_cached.ready is True
        assert orch_cached.id6 == "or3001"
        assert orch_cached.setid == "gamma"

    def test_orchestrator_run_coverage_filters_orchestrators_and_reports_json(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (tmp_path / ".git").mkdir()
        monkeypatch.chdir(tmp_path)
        builder = RecordBuilder(tmp_path)
        child_rel = ".aw/records/plans/pending/20261109-delta-01-ch4001-work.ipd.md"
        orch_p = Path(
            builder.plan(
                id6="or4001",
                plan_role="orchestrator",
                status="to-review",
                when="2026-11-09",
                set="delta",
                order=0,
                slug="delta-orch",
                priority="medium",
                work_kind="chore",
                author="tester",
                highest_e_allocated="01",
                scope_paths="none",
                item_dependencies="none",
                body=_make_orch_body("delta", [("01", "ch4001", child_rel)]),
                raw_fields={"Concern": "delta concern.", "Scope": "delta scope."},
            )
        )
        child_p = Path(
            builder.plan(
                id6="ch4001",
                plan_role="child",
                status="to-review",
                when="2026-11-09",
                set="delta",
                order=1,
                slug="work",
                priority="medium",
                work_kind="chore",
                author="tester",
                body=_CONFORMING_CHILD_BODY,
                raw_fields={
                    "Concern": "sample.",
                    "Scope": "sample.",
                    "Item-Dependencies": None,
                    "Scope-Paths": None,
                    "Highest E allocated": "01",
                },
            )
        )
        coverage_record.write(orch_p, "pass", model="fixture", tool="test")

        buf = io.StringIO()
        args = SimpleNamespace(
            targets=[str(orch_p), str(child_p)],
            host=None,
            model=None,
            no_commit=True,
            agent=False,
            json=True,
            fields=None,
            no_color=True,
        )
        with redirect_stdout(buf):
            rc = orchestrator_readiness.run_coverage(args)
        assert rc == 0
        payload = json.loads(buf.getvalue())
        assert payload["outcome"] == "clean"
        assert payload["data"]["id6"] == "or4001"
        assert payload["data"]["ready"] is True
        assert child_rel in payload["data"]["not_applicable"]

        # Selecting only a non-orchestrator returns exit 2 (cannot-run).
        buf_non = io.StringIO()
        args_non = SimpleNamespace(
            targets=[str(child_p)],
            host=None,
            model=None,
            no_commit=True,
            agent=False,
            json=True,
            fields=None,
            no_color=True,
        )
        with redirect_stdout(buf_non):
            rc_non = orchestrator_readiness.run_coverage(args_non)
        assert rc_non == 2
        payload_non = json.loads(buf_non.getvalue())
        assert payload_non["outcome"] == "cannot-run"


def _init_git_repo(repo: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)


def _conforming_production_plan(
    repo: Path,
    *,
    id6: str,
    setid: str = "pset",
    order: int = 1,
    status: str = "to-review",
    bucket: str = "pending",
    plan_role: str = "child",
    from_spec: str | None = None,
    from_backlog: str | None = None,
    blocks_release: str | None = None,
    scope_paths: str = "README.md",
    item_dependencies: str = "none",
    body: str | None = None,
) -> Path:
    extra: dict[str, object] = {}
    if from_spec is not None:
        extra["from_spec"] = from_spec
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    plan_body = body or (
        f"## Goal\n\nGoal for {id6}.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: work\n\n"
        "- [ ] E-01 Work item\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\nNone.\n\n"
        "## Findings\n\nNone.\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. Do work (E-01).\n\n"
        "## Deferred / out of scope (with reason)\n\nNone.\n\n"
        "## Scope check\n\n- None.\n\n"
        "## Required tests / validation\n\n- None.\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\n- None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: check.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )
    return Path(
        RecordBuilder(repo).plan(
            id6=id6,
            title=f"Plan {id6}",
            when="2026-11-09",
            plan_role=plan_role,
            status=status,
            set=setid,
            order=order,
            slug=f"plan-{id6}",
            disposition=bucket,
            scope_paths=scope_paths,
            item_dependencies=item_dependencies,
            priority="medium",
            work_kind="feature",
            highest_e_allocated="01",
            author="tester",
            history=[f"- 2026-11-09 {status} (tester): authored."],
            body=plan_body,
            raw_fields={"Concern": f"Concern {id6}.", "Scope": f"Scope {id6}."},
            **extra,
        )
    )


class TestProductionChecksReaders:
    """Pins production_checks metadata, backlog, spec, and history readers."""

    def test_production_checks_handoff_and_helper_readers(self, tmp_path: Path) -> None:
        # _read_from_backlog handles single ID, multi-ID lists, sentinels, malformed tokens, and absent field.
        assert (
            production_checks._read_from_backlog(
                "# IPD: A\n\n- Id: pl1001\n- From-Backlog: bk1001\n"
            )
            == "bk1001"
        )
        assert (
            production_checks._read_from_backlog(
                "# IPD: A\n\n- Id: pl1001\n- From-Backlog: -\n"
            )
            is None
        )
        assert (
            production_checks._read_from_backlog(
                "# IPD: A\n\n- Id: pl1001\n- From-Backlog: bk1001, bk1002\n"
            )
            == "bk1001, bk1002"
        )
        assert (
            production_checks._read_from_backlog(
                "# IPD: A\n\n- Id: pl1001\n- From-Backlog: bk1001, not-valid\n"
            )
            is None
        )
        assert (
            production_checks._read_from_backlog("# IPD: A\n\n- Id: pl1001\n") is None
        )

        # _extract_plan_id prefers - Id:, falls back to filename slot, then stem.
        assert (
            production_checks._extract_plan_id(
                Path("20261109-demo-01-fn1111-s.ipd.md"), "- Id: id2222\n"
            )
            == "id2222"
        )
        assert (
            production_checks._extract_plan_id(
                Path("20261109-demo-01-fn1111-s.ipd.md"), "# IPD: No id\n"
            )
            == "fn1111"
        )
        assert (
            production_checks._extract_plan_id(
                Path("custom-plan.ipd.md"), "# IPD: No id\n"
            )
            == "custom-plan.ipd"
        )

        # existing_handoff_plans filters by source type/id6, excludes terminal buckets and exclude_ids.
        p_bkl = _conforming_production_plan(
            tmp_path,
            id6="pl1001",
            setid="bset",
            order=1,
            from_backlog="bk1001",
        )
        _conforming_production_plan(
            tmp_path,
            id6="pl1002",
            setid="bset",
            order=2,
            status="executed",
            bucket="executed",
            from_backlog="bk1001",
        )
        p_spc = _conforming_production_plan(
            tmp_path,
            id6="pl1003",
            setid="sset",
            order=1,
            status="reviewed",
            from_spec="sp1001",
        )

        bkl_plans = production_checks.existing_handoff_plans(
            tmp_path, "backlog", "bk1001"
        )
        assert [(hp.id6, hp.status, hp.kind, hp.set) for hp in bkl_plans] == [
            ("pl1001", "to-review", "child", "bset")
        ]
        assert bkl_plans[0].path.resolve() == p_bkl.resolve()
        assert (
            production_checks.existing_handoff_plans(
                tmp_path, "backlog", "bk1001", exclude_ids={"pl1001"}
            )
            == []
        )

        spc_plans = production_checks.existing_handoff_plans(tmp_path, "spec", "sp1001")
        assert [(hp.id6, hp.status, hp.kind, hp.set) for hp in spc_plans] == [
            ("pl1003", "reviewed", "child", "sset")
        ]
        assert spc_plans[0].path.resolve() == p_spc.resolve()

    def test_production_checks_spec_count_conformance_gate_and_trace(
        self, tmp_path: Path
    ) -> None:
        builder = RecordBuilder(tmp_path)
        builder.release(version="1.0.0", id6="rel100", status="planned")
        builder.spec(
            id6="sp2001",
            status="approved",
            title="Production spec",
            when="2026-11-09",
            slug="prod-spec",
            disposition="approved",
            blocks_release="next",
            body=(
                "## Requirements\n"
                "- R-1 First requirement.\n"
                "- R-2 Second requirement.\n"
                "- R-3 [Deferred] Deferred requirement.\n\n"
                "## Acceptance Criteria\n"
                "- AC-1 First criterion.\n"
            ),
        )

        # Executed linked plan covers R-1; active pending plan covers R-2 and AC-1.
        _conforming_production_plan(
            tmp_path,
            id6="pl2000",
            setid="sp2set",
            order=1,
            status="executed",
            bucket="executed",
            from_spec="sp2001",
            blocks_release="next",
            body=(
                "## Goal\nDone.\n\n## Detailed Implementation Checklist (TODO)\n"
                "- [x] E-01 Implements `sp2001` R-1\n"
                "  - Depends on: none\n  - Expected outcome: ok\n  - Execution state: performed\n\n"
                "## Validation and cross-check (verify before reporting done)\n"
                "- [x] V-01 validates E-01\n  - Required evidence: ok\n  - Observed evidence: ok\n  - Result: pass\n"
            ),
        )
        active_plan = _conforming_production_plan(
            tmp_path,
            id6="pl2001",
            setid="sp2set",
            order=2,
            status="to-review",
            from_spec="sp2001",
            blocks_release="next",
            body=(
                "## Goal\nActive.\n\n## Detailed Implementation Checklist (TODO)\n\n"
                "### Task group 1: work\n\n"
                "- [ ] E-01 Implements `sp2001` R-2\n"
                "  - Depends on: none\n  - Expected outcome: ok\n  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n\nNone.\n\n"
                "## Findings\n\nNone.\n\n"
                "## Proposed changes (ordered, validatable)\n\n1. E-01.\n\n"
                "## Deferred / out of scope (with reason)\n\nNone.\n\n"
                "## Scope check\n\n- None.\n\n"
                "## Required tests / validation\n\n- None.\n\n"
                "## Spec / documentation sync\n\n- None.\n\n"
                "## Open questions\n\n- None.\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [ ] V-01 validates E-01 (`sp2001` AC-1)\n"
                "  - Required evidence: ok\n  - Observed evidence:\n  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n- Cohesion rationale: not required\n"
            ),
        )

        assert production_checks.spec_plan_count(tmp_path, "sp2001", {"pl2000"}) == []
        assert (
            production_checks.spec_plan_conformance(tmp_path, "sp2001", [active_plan])
            == []
        )
        assert (
            production_checks.spec_plan_gate_carry(tmp_path, "sp2001", [active_plan])
            == []
        )
        assert (
            production_checks.spec_plan_trace(tmp_path, "sp2001", [active_plan]) == []
        )
        assert production_checks.spec_plan_trace_vacuity(tmp_path, "sp2001") is None
        assert production_checks.spec_plan_trace_deferred(tmp_path, "sp2001") == ["R-3"]
        assert production_checks.spec_uncited_trace_ids(tmp_path, "sp2001") == []

        # Plan omitting Blocks-Release fails spec_plan_gate_carry; unresolved deps & TODO scope fail conformance.
        bad_plan = _conforming_production_plan(
            tmp_path,
            id6="pl2002",
            setid="sp2set",
            order=3,
            status="draft",
            from_spec="sp2001",
            blocks_release=None,
            scope_paths="TODO",
            item_dependencies="unresolved",
        )
        gate_findings = production_checks.spec_plan_gate_carry(
            tmp_path, "sp2001", [bad_plan]
        )
        assert len(gate_findings) == 1
        assert gate_findings[0][0] == "SPEC-PLAN-GATE-CARRY"

        conf_findings = production_checks.spec_plan_conformance(
            tmp_path, "sp2001", [bad_plan]
        )
        conf_msgs = " ".join(msg for _, _, msg in conf_findings)
        assert "check.plan-status" in conf_msgs
        assert "check.scope-paths" in conf_msgs
        assert "check.item-dependencies" in conf_msgs

    def test_production_checks_backlog_verifiers_and_history_legitimacy(
        self, tmp_path: Path
    ) -> None:
        _init_git_repo(tmp_path)
        builder = RecordBuilder(tmp_path)
        builder.release(version="1.0.0", id6="rel200", status="planned")
        builder.backlog(
            id6="bk3001",
            status="open",
            blocks_release="next",
            work_kind="feature",
            priority="high",
            summary="Production backlog item",
            slug="prod-item",
            when="2026-11-09",
            history=["- 2026-11-09 open (tester): created item"],
        )
        subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
        subprocess.run(
            ["git", "commit", "-qm", "seed backlog"], cwd=tmp_path, check=True
        )

        plan_p = _conforming_production_plan(
            tmp_path,
            id6="pl3001",
            setid="bk3set",
            order=1,
            from_backlog="bk3001",
            blocks_release="next",
        )
        subprocess.run(
            ["git", "add", str(plan_p), ".aw/records/meta/pl3001.jsonl"],
            cwd=tmp_path,
            check=True,
        )
        subprocess.run(["git", "commit", "-qm", "add plan"], cwd=tmp_path, check=True)
        handoff_sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=tmp_path, text=True
        ).strip()

        assert production_checks.backlog_graduate_count(tmp_path, "bk3001", set()) == []
        assert (
            production_checks.backlog_graduate_ipd(tmp_path, "bk3001", [plan_p]) == []
        )
        assert (
            production_checks.backlog_gate_handoff(tmp_path, "bk3001", [plan_p]) == []
        )

        # Transition backlog open -> graduated with history citing pl3001.
        ctx = artifact_meta.legacy_context(tmp_path)
        grad_rel = "backlog/graduated/20261109-bk3001-01-bk3001-prod-item.backlog.md"
        artifact_meta.append(
            "bk3001",
            [
                {
                    "op": "transition",
                    "from": "open",
                    "to": "graduated",
                    "path": grad_rel,
                    "message": "graduated by run run-01: pl3001",
                }
            ],
            project_context=ctx,
            actor={"tool": "aw backlog set"},
        )
        grad_p = tmp_path / ".aw" / "records" / grad_rel
        subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
        subprocess.run(
            ["git", "commit", "-qm", "graduate backlog"], cwd=tmp_path, check=True
        )
        assert grad_p.is_file()

        assert (
            production_checks.backlog_graduate_legitimacy(
                tmp_path, "bk3001", handoff_sha, status_before="open"
            )
            == []
        )
        assert (
            len(
                production_checks.backlog_graduate_legitimacy(
                    tmp_path, "bk3001", handoff_sha, status_before="done"
                )
            )
            == 1
        )


class TestWorkCmdReaders:
    """Pins work_cmd metadata readers (_plan_id6, _plan_status, _warn_if_begin_skipped, _plan_scope_paths, _default_commit_message)."""

    @pytest.mark.core
    def test_work_cmd_plan_helpers_and_default_commit_message(self) -> None:
        plan_text = _snapshot_plan(
            id6="wk1001",
            status="approved",
            scope_paths="agent_workflows/work_cmd.py, tests/test_scope_match.py",
        )
        plan_state = _snapshot_state(
            id6="wk1001",
            status="approved",
            scope_paths="agent_workflows/work_cmd.py, tests/test_scope_match.py",
        )
        assert work_cmd._plan_id6(plan_text) == "wk1001"
        assert work_cmd._plan_status(plan_text) == "approved"
        paths, is_gf = work_cmd._plan_scope_paths(plan_text, state=plan_state)
        assert paths == ["agent_workflows/work_cmd.py", "tests/test_scope_match.py"]
        assert is_gf is False
        assert (
            work_cmd._default_commit_message(
                plan_text,
                ".aw/records/plans/pending/20261109-demo-01-wk1001-pin.ipd.md",
            )
            == "work(wk1001): Pinning snapshot plan"
        )

        # Titleless plan still extracts id from mirror and falls back to filename slug.
        titleless = "\n".join(
            ln for ln in plan_text.splitlines() if not ln.startswith("# ")
        )
        assert work_cmd._plan_id6(titleless) == "wk1001"
        assert (
            work_cmd._default_commit_message(
                titleless,
                ".aw/records/plans/pending/20261109-demo-01-wk1001-pin-slug.ipd.md",
            )
            == "work(wk1001): pin-slug"
        )

        # Missing id6 and status return None and fall back to plan_rel.
        bare = "# Notes\n\nNo front matter.\n"
        assert work_cmd._plan_id6(bare) is None
        assert work_cmd._plan_status(bare) is None
        assert work_cmd._plan_scope_paths(bare) == ([], False)
        assert (
            work_cmd._default_commit_message(bare, "notes/raw.md")
            == "work: notes/raw.md"
        )

    def test_work_cmd_warn_if_begin_skipped_and_commit_flow(
        self, tmp_path: Path
    ) -> None:
        _init_git_repo(tmp_path)
        (tmp_path / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
        cfg_dir = tmp_path / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps(
                {
                    "metadata_schema": 2,
                    "cutovers": {"ipd_begin_receipt": "2026-09-01"},
                }
            )
            + "\n",
            encoding="utf-8",
        )
        (tmp_path / "src").mkdir()
        (tmp_path / "src" / "app.py").write_text("v = 1\n", encoding="utf-8")

        # Post-cutover approved plan with no date in filename -> uses log created_day fallback.
        plans_dir = tmp_path / ".aw" / "records" / "plans" / "pending"
        plans_dir.mkdir(parents=True, exist_ok=True)
        ctx = artifact_meta.legacy_context(tmp_path)
        nodate_plan = plans_dir / "custom-nodate.ipd.md"
        artifact_meta.create(
            "wk2001",
            "ipd",
            {
                "title": "No-date approved plan",
                "status": "approved",
                "plan_role": "child",
                "set": "wkset",
                "order": 1,
                "scope_paths": "src/app.py",
                "item_dependencies": "none",
                "priority": "medium",
                "work_kind": "feature",
                "highest_e_allocated": "01",
                "author": "tester",
                "created_day": "2026-11-09",
            },
            f"# IPD: No-date approved plan\n\n{_SNAPSHOT_BODY}\n",
            destination=nodate_plan,
            project_context=ctx,
            actor={"tool": "test"},
        )
        nodate_text = nodate_plan.read_text(encoding="utf-8")

        # Pre-cutover approved plan with no date in filename -> suppressed by log created_day fallback.
        old_plan = plans_dir / "legacy-nodate.ipd.md"
        artifact_meta.create(
            "wk2002",
            "ipd",
            {
                "title": "Pre-cutover approved plan",
                "status": "approved",
                "plan_role": "child",
                "set": "wkset",
                "order": 2,
                "scope_paths": "src/app.py",
                "item_dependencies": "none",
                "priority": "medium",
                "work_kind": "feature",
                "highest_e_allocated": "01",
                "author": "tester",
                "created_day": "2020-01-01",
            },
            f"# IPD: Pre-cutover approved plan\n\n{_SNAPSHOT_BODY}\n",
            destination=old_plan,
            project_context=ctx,
            actor={"tool": "test"},
        )
        old_text = old_plan.read_text(encoding="utf-8")

        # Non-approved plan -> never warns.
        review_plan = _conforming_production_plan(
            tmp_path,
            id6="wk2003",
            setid="wkset",
            order=3,
            status="to-review",
            scope_paths="src/app.py",
        )
        review_text = review_plan.read_text(encoding="utf-8")

        err_post = io.StringIO()
        with redirect_stderr(err_post):
            work_cmd._warn_if_begin_skipped(
                "aw commit", tmp_path, nodate_plan, nodate_text
            )
        assert "no begin receipt for wk2001" in err_post.getvalue()

        err_pre = io.StringIO()
        with redirect_stderr(err_pre):
            work_cmd._warn_if_begin_skipped("aw commit", tmp_path, old_plan, old_text)
        assert err_pre.getvalue() == ""

        err_non_approved = io.StringIO()
        with redirect_stderr(err_non_approved):
            work_cmd._warn_if_begin_skipped(
                "aw commit", tmp_path, review_plan, review_text
            )
        assert err_non_approved.getvalue() == ""

        # Full aw test + aw commit path with a tracked conforming approved plan.
        live_plan = _conforming_production_plan(
            tmp_path,
            id6="wk2004",
            setid="wkset",
            order=4,
            status="approved",
            scope_paths="src/app.py",
        )
        subprocess.run(
            [
                "git",
                "add",
                ".gitignore",
                "src/app.py",
                str(live_plan),
                ".aw/records/meta/wk2004.jsonl",
            ],
            cwd=tmp_path,
            check=True,
        )
        subprocess.run(
            ["git", "commit", "-qm", "seed work plan"], cwd=tmp_path, check=True
        )

        buf_test = io.StringIO()
        with redirect_stdout(buf_test), redirect_stderr(io.StringIO()):
            rc_t = work_cmd.run_test(
                argparse.Namespace(
                    plan="wk2004",
                    dir=str(tmp_path),
                    cmd_argv=["--", "python3", "-c", "print('ok')"],
                )
            )
        assert rc_t == 0
        assert "recorded evidence for wk2004" in buf_test.getvalue()

        (tmp_path / "src" / "app.py").write_text("v = 2\n", encoding="utf-8")
        buf_commit = io.StringIO()
        with redirect_stdout(buf_commit), redirect_stderr(io.StringIO()):
            rc_c = work_cmd.run_commit(
                argparse.Namespace(
                    path_argv=["wk2004", "--dir", str(tmp_path), "--", "src/app.py"],
                    trailers=[],
                )
            )
        assert rc_c == 0, buf_commit.getvalue()
        subj = subprocess.check_output(
            ["git", "log", "-1", "--format=%s"], cwd=tmp_path, text=True
        ).strip()
        assert subj == "work(wk2004): Plan wk2004"


class TestArtifactAdoptReaders:
    """Pins artifact_adopt identity inventory (D-3) and body declaration scanners."""

    def test_adopt_repository_id6s_reads_cached_types_and_preserves_quoted_superset(
        self, tmp_path: Path
    ) -> None:
        from agent_workflows import artifact_meta as _am

        _init_git_repo(tmp_path)
        builder = RecordBuilder(tmp_path)
        builder.plan(
            id6="adp001",
            status="approved",
            when="2026-11-09",
            set="adset",
            order=1,
            slug="adopt-plan",
        )
        builder.spec(
            id6="ads001",
            status="approved",
            when="2026-11-09",
            slug="adopt-spec",
            disposition="approved",
        )
        builder.backlog(
            id6="adb001",
            status="open",
            when="2026-11-09",
            set="adset",
            order=1,
            slug="adopt-backlog",
        )
        builder.release(version="1.0.0", id6="adr001", status="planned")
        builder.research(
            id6="ady001",
            when="2026-11-09",
            set="adset",
            order=1,
            slug="quoting",
            research_kind="research-report",
            body="\n# Report\n\n```markdown\n- Id: adq001\n```\n",
        )
        cfg_dir = tmp_path / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
        )
        # Id-less file without mirror/log must not contribute a derived id6 to repository_id6s.
        idless_spec = (
            tmp_path
            / ".aw"
            / "records"
            / "specs"
            / "approved"
            / "20260101-1200-01-legacy-idless.spec.md"
        )
        idless_spec.write_text("# Legacy Spec\n\nBody.\n", encoding="utf-8")

        ids_cold = artifact_adopt.repository_id6s(tmp_path)
        assert {"adp001", "ads001", "adb001", "adr001", "ady001", "adq001"} <= ids_cold

        # Warm the SQLite cache and verify derived ids stay excluded while declared ids match.
        ctx = _am.legacy_context(tmp_path)
        all_rows = _am.query(project_context=ctx).rows
        derived_ids = {st.id6 for st in all_rows if st.id_derived}
        assert derived_ids.isdisjoint(ids_cold)

        ids_warm = artifact_adopt.repository_id6s(tmp_path)
        assert ids_warm == ids_cold
        assert derived_ids.isdisjoint(ids_warm)

    def test_adopt_scan_identities_and_collision_guard(self, tmp_path: Path) -> None:
        _init_git_repo(tmp_path)
        builder = RecordBuilder(tmp_path)
        builder.plan(
            id6="adc001",
            status="approved",
            when="2026-11-09",
            set="adset",
            order=1,
            slug="live-owner",
        )

        raw = (
            "---\nid: yml001\n---\n\n# Drop\n\n"
            "- Id: bul001\n"
            "  - Id: ind001\n"
            "- Id: UPPER1\n"
            "- Id: bul002 extra\n"
            "-\tId:\tbul003  \n"
        )
        body_ids = artifact_adopt.scan_body_identities(raw)
        assert body_ids.bullet_declared == ("bul001", "bul003")
        assert body_ids.yaml_declared == ("yml001",)
        assert artifact_adopt.scan_declared_identities(raw) == frozenset(
            {"bul001", "bul003", "yml001"}
        )

        # Colliding bullet `- Id:` in an inbox drop is refused; unowned bullet `- Id:` is allowed.
        inbox = tmp_path / ".aw" / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        colliding_drop = inbox / "collide-research-report.md"
        colliding_drop.write_text("# Drop\n\n- Id: adc001\n", encoding="utf-8")
        plan_bad, err_bad = artifact_adopt.plan_adoption(
            repo_root=tmp_path, source=colliding_drop
        )
        assert plan_bad is None
        assert err_bad is not None
        assert "adc001" in err_bad

        safe_drop = inbox / "safe-research-report.md"
        safe_drop.write_text("# Drop\n\n- Id: zzz999\n", encoding="utf-8")
        plan_ok, err_ok = artifact_adopt.plan_adoption(
            repo_root=tmp_path, source=safe_drop
        )
        assert err_ok is None
        assert plan_ok is not None
        assert plan_ok.id6 != "zzz999"
        assert plan_ok.body_identities.bullet_declared == ("zzz999",)
