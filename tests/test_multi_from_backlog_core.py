"""Behavioral core tests for multi-ID From-Backlog schema, lineage, checkers, and carrier indexing.

Covers IPD ``34yew-cit60`` (Set ``multifrombk``, Order 01; graduating backlog ``20voc-xoc18``):
  1. ``ipd_schema.classify_from_backlog`` and ``parse_from_backlog_ids`` (multi-ID strings and
     lists, sentinels, fail-closed rejection on empty segments, invalid tokens, and duplicates,
     while ``classify_source_link`` stays single-valued for ``From-Spec``).
  2. ``artifact_meta._project_lineage_rows``, ``artifact_meta.query(from_backlog_ids=...)``,
     and ``_PROSE_FIELDS`` exemption from the 300-character scalar bound.
  3. End-to-end ``aw ipd lint``, ``aw check``, and ``aw attention --check`` on plans carrying
     two and three backlog IDs.
  4. ``releases.check_from_backlog`` malformed (corpus-independent) and partial/full dangling checks.
  5. ``check_engine`` carrier indexing, graduation reverse index, handoff readiness, blocking close,
     release-gate consistency (same gate, mixed gated/ungated siblings, conflicting gates),
     live-bug gate, orphaned live blocker warnings, and graduated closable warnings.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    artifact_meta,
    check_engine,
    cli,
    ipd_lint,
    ipd_schema,
    releases,
)
from tests.record_builder import RecordBuilder


ID_A = "47ruj-zec73"
ID_B = "10der-fur58"
ID_C = "33fop-kub12"
ID_LEGACY = "bk1001"
ID_SPEC_1 = "10pev-diw99"
ID_SPEC_2 = "45xew-rij49"


def _init_repo(tmp_path: Path) -> Path:
    """Create a minimal git-initialized metadata-v2 repository layout."""
    repo = tmp_path / "repo"
    for rel in (
        ".aw/records/releases",
        ".aw/records/backlog/open",
        ".aw/records/backlog/graduated",
        ".aw/records/backlog/done",
        ".aw/records/backlog/blocked",
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/specs/approved",
        ".aw/records/specs/implemented",
        ".aw/records/meta",
        ".aw/config",
        ".aw/state",
    ):
        (repo / rel).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"metadata_schema": 2}), encoding="utf-8"
    )
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "test@example.com"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.name", "Test User"],
        check=True,
    )
    return repo


def _conformant_plan_body(title: str) -> str:
    """Return a lint-conforming child IPD body."""
    return (
        f"# IPD: {title}\n\n"
        "## Goal\n\n"
        "Verify multi-ID From-Backlog end-to-end handling.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: Core work\n\n"
        "- [ ] E-01 Update core module.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: Core module behaves cleanly.\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "- Behavioral tests only.\n\n"
        "## Findings\n\n"
        "| Id | Area | Verified current state | Required change |\n"
        "|---|---|---|---|\n"
        "| F-01 | Core | Baseline | Update |\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. Apply core change.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "- None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "- `python3 -m pytest`\n\n"
        "## Spec / documentation sync\n\n"
        "None.\n\n"
        "## Open questions\n\n"
        "None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: paste pytest output.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


# --------------------------------------------------------------------------------------
# 1. Schema classification (E-01)
# --------------------------------------------------------------------------------------


@pytest.mark.core
class TestClassifyFromBacklogSchema:
    @pytest.mark.parametrize(
        "raw",
        (
            None,
            "",
            "   ",
            "-",
            "none",
            "NONE",
            "unresolved",
            '"-"',
            "'none'",
            [],
            (),
            [""],
            ["-"],
            ["NONE"],
            [None],
        ),
    )
    def test_absent_inputs(self, raw: Any) -> None:
        cls = ipd_schema.classify_from_backlog(raw)
        assert cls.verdict == ipd_schema.SOURCE_LINK_ABSENT
        assert cls.is_absent is True
        assert cls.is_usable is False
        assert cls.is_malformed is False
        assert cls.ids == ()
        assert cls.malformed_tokens == ()
        assert cls.duplicate_tokens == ()
        assert ipd_schema.parse_from_backlog_ids(raw) == ()

    @pytest.mark.parametrize(
        ("raw", "expected"),
        (
            (ID_A, (ID_A,)),
            (f"{ID_A}, {ID_B}", (ID_A, ID_B)),
            (f"{ID_A},{ID_B}", (ID_A, ID_B)),
            (f"{ID_C}, {ID_A}, {ID_LEGACY}", (ID_C, ID_A, ID_LEGACY)),
            (f"\"{ID_A}\", '{ID_B}'", (ID_A, ID_B)),
            ([ID_A, ID_B], (ID_A, ID_B)),
            ((ID_B, ID_A), (ID_B, ID_A)),
            ([f"{ID_A}, {ID_B}", ID_C], (ID_A, ID_B, ID_C)),
        ),
    )
    def test_usable_inputs_preserve_declaration_order(
        self, raw: Any, expected: tuple[str, ...]
    ) -> None:
        cls = ipd_schema.classify_from_backlog(raw)
        assert cls.verdict == ipd_schema.SOURCE_LINK_USABLE
        assert cls.is_usable is True
        assert cls.is_absent is False
        assert cls.is_malformed is False
        assert cls.ids == expected
        assert cls.malformed_tokens == ()
        assert cls.duplicate_tokens == ()
        assert ipd_schema.parse_from_backlog_ids(raw) == expected

    @pytest.mark.parametrize(
        ("raw", "expect_bad", "expect_dup"),
        (
            (f", {ID_A}", ("",), ()),
            (f"{ID_A},", ("",), ()),
            (f"{ID_A},,{ID_B}", ("",), ()),
            (",", ("", ""), ()),
            ("not-an-id", ("not-an-id",), ()),
            (f"{ID_A}, bad", ("bad",), ()),
            ("43BIM-TOX82", ("43BIM-TOX82",), ()),
            (f"{ID_A}, -", ("-",), ()),
            ([ID_A, "bad"], ("bad",), ()),
            ([ID_A, ""], ("",), ()),
            ([ID_A, None], ("None",), ()),
            (12345, ("12345",), ()),
            (f"{ID_A}, {ID_A}", (), (ID_A,)),
            ([ID_A, ID_B, ID_A], (), (ID_A,)),
            (f"{ID_A}, bad, {ID_A}", ("bad",), (ID_A,)),
        ),
    )
    def test_malformed_and_duplicate_inputs_fail_closed(
        self,
        raw: Any,
        expect_bad: tuple[str, ...],
        expect_dup: tuple[str, ...],
    ) -> None:
        cls = ipd_schema.classify_from_backlog(raw)
        assert cls.verdict == ipd_schema.SOURCE_LINK_MALFORMED
        assert cls.is_malformed is True
        assert cls.is_usable is False
        assert cls.is_absent is False
        assert cls.ids == ()
        assert cls.malformed_tokens == expect_bad
        assert cls.duplicate_tokens == expect_dup
        assert ipd_schema.parse_from_backlog_ids(raw) == ()

    def test_classify_source_link_remains_single_valued_for_from_spec(self) -> None:
        single = ipd_schema.classify_source_link(ID_SPEC_1)
        assert single.is_usable and single.id6 == ID_SPEC_1

        multi = ipd_schema.classify_source_link(f"{ID_SPEC_1}, {ID_SPEC_2}")
        assert multi.is_malformed and multi.id6 is None


# --------------------------------------------------------------------------------------
# 2. Metadata lineage projection and 300-char scalar bound exemption (E-02)
# --------------------------------------------------------------------------------------


@pytest.mark.core
class TestArtifactMetaMultiFromBacklogLineage:
    def test_string_and_list_project_identical_rows_and_query_every_id(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        ctx = artifact_meta.legacy_context(repo)

        RecordBuilder(repo).plan(
            title="String Multi",
            id6="plnstr",
            status="to-review",
            disposition="pending",
            when="2026-12-10",
            set="mltlin",
            order=1,
            slug="string-multi",
            scope_paths="foo.py",
            from_backlog=f"{ID_A}, {ID_B}",
            body="## Goal",
        )
        RecordBuilder(repo).plan(
            title="List Multi",
            id6="plnlst",
            status="to-review",
            disposition="pending",
            when="2026-12-10",
            set="mltlin",
            order=2,
            slug="list-multi",
            scope_paths="foo.py",
            body="## Goal",
        )
        artifact_meta.append(
            "plnlst",
            [{"op": "set", "fields": {"from_backlog": [ID_A, ID_B]}}],
            actor={"tool": "test"},
            project_context=ctx,
        )

        st_str = artifact_meta.read("plnstr", project_context=ctx)
        st_lst = artifact_meta.read("plnlst", project_context=ctx)
        assert [
            (r["relation"], r["parent_raw"], r["parent_id6"]) for r in st_str.lineage
        ] == [
            ("from_backlog", ID_B, ID_B),
            ("from_backlog", ID_A, ID_A),
        ]
        assert [
            (r["relation"], r["parent_raw"], r["parent_id6"]) for r in st_lst.lineage
        ] == [
            ("from_backlog", ID_B, ID_B),
            ("from_backlog", ID_A, ID_A),
        ]

        for bid in (ID_A, ID_B):
            res = artifact_meta.query(from_backlog_ids=[bid], project_context=ctx)
            assert sorted(r.id6 for r in res) == ["plnlst", "plnstr"]

    @pytest.mark.parametrize(
        "bad_val",
        (
            f"{ID_A}, bad",
            f"{ID_A},",
            f"{ID_A}, {ID_A}",
            [ID_A, "bad"],
        ),
    )
    def test_malformed_from_backlog_fails_closed_in_lineage_and_query(
        self, tmp_path: Path, bad_val: Any
    ) -> None:
        repo = _init_repo(tmp_path)
        ctx = artifact_meta.legacy_context(repo)

        RecordBuilder(repo).plan(
            title="Malformed Plan",
            id6="plnbad",
            status="to-review",
            disposition="pending",
            when="2026-12-10",
            set="mltbad",
            order=1,
            slug="malformed",
            scope_paths="foo.py",
            body="## Goal",
        )
        artifact_meta.append(
            "plnbad",
            [{"op": "set", "fields": {"from_backlog": bad_val}}],
            actor={"tool": "test"},
            project_context=ctx,
        )

        st = artifact_meta.read("plnbad", project_context=ctx)
        assert st.lineage
        assert all(r["parent_id6"] is None for r in st.lineage)
        res = artifact_meta.query(from_backlog_ids=[ID_A], project_context=ctx)
        assert list(res) == []

    def test_long_multi_id_from_backlog_exceeding_300_chars_succeeds(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        ctx = artifact_meta.legacy_context(repo)
        # 30 valid canonical id10 values -> 30 * 11 + 29 * 2 = 388 characters (> 300).
        long_ids = [f"{10 + i}bim-tox{10 + i}" for i in range(30)]
        long_value = ", ".join(long_ids)
        assert len(long_value) > 300

        artifact_meta.create(
            "plnlng",
            "ipd",
            {
                "status": "draft",
                "set": "longfb",
                "order": 1,
                "plan_role": "child",
                "from_backlog": long_value,
            },
            "# IPD: Long Multi-ID\n",
            destination="plans/pending/20261210-longfb-01-plnlng-long.ipd.md",
            project_context=ctx,
        )
        st = artifact_meta.read("plnlng", project_context=ctx)
        assert len(st.lineage) == 30
        assert {r["parent_id6"] for r in st.lineage} == set(long_ids)
        for sample_id in (long_ids[0], long_ids[14], long_ids[-1]):
            res = artifact_meta.query(from_backlog_ids=[sample_id], project_context=ctx)
            assert [r.id6 for r in res] == ["plnlng"]


# --------------------------------------------------------------------------------------
# 3. End-to-end aw ipd lint, aw check, and aw attention --check (E-04)
# --------------------------------------------------------------------------------------


class TestEndToEndLintCheckAttention:
    def test_two_and_three_id_plans_pass_lint_check_and_attention_check(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        repo = _init_repo(tmp_path)
        for idx, bid in enumerate((ID_A, ID_B, ID_C), start=1):
            RecordBuilder(repo).backlog(
                id6=bid,
                status="graduated",
                disposition="graduated",
                when="2026-12-10",
                set="mfbset",
                order=idx,
                slug=f"item-{idx}",
                priority="medium",
                work_kind="feature",
                summary=f"Backlog item {idx}",
            )

        plan_two = RecordBuilder(repo).plan(
            title="Two Backlog IDs",
            id6="22fob-kic11",
            status="to-review",
            disposition="pending",
            when="2026-12-10",
            set="mfbset",
            order=1,
            slug="two-ids",
            priority="medium",
            work_kind="feature",
            item_dependencies="none",
            scope_paths="agent_workflows/ipd_schema.py",
            from_backlog=f"{ID_A}, {ID_B}",
            body=_conformant_plan_body("Two Backlog IDs"),
        )
        plan_three = RecordBuilder(repo).plan(
            title="Three Backlog IDs",
            id6="23fob-kic12",
            status="to-review",
            disposition="pending",
            when="2026-12-10",
            set="mfbset",
            order=2,
            slug="three-ids",
            priority="medium",
            work_kind="feature",
            item_dependencies="none",
            scope_paths="agent_workflows/check_engine.py",
            from_backlog=f"{ID_A}, {ID_B}, {ID_C}",
            body=_conformant_plan_body("Three Backlog IDs"),
        )

        # 1. aw ipd lint on both multi-ID plans
        monkeypatch.chdir(repo)
        for plan_path in (plan_two, plan_three):
            res = ipd_lint.lint_file(plan_path)
            assert (
                res.disposition == "conforming"
            ), f"Expected conforming lint for {plan_path.name}, got {res.disposition}: {res.errors}"
            assert cli.main(["ipd", "lint", str(plan_path)]) == 0
            capsys.readouterr()

        # 2. aw check (releases.check_from_backlog and full CLI check)
        assert releases.check_from_backlog(repo) == []
        assert cli.main(["check", "all"]) == 0
        capsys.readouterr()

        # 3. aw attention --check
        assert cli.main(["attention", "--check"]) == 0
        capsys.readouterr()


# --------------------------------------------------------------------------------------
# 4. releases.check_from_backlog edge cases (E-03)
# --------------------------------------------------------------------------------------


class TestCheckFromBacklogChecker:
    def test_malformed_corpus_independent_and_partial_or_full_dangling(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)

        # Corpus-independent malformed checks on an empty backlog tree
        malformed_cases = [
            ("mlf101", "not-an-id"),
            ("mlf102", f"{ID_A}, bad"),
            ("mlf103", f"{ID_A},"),
            ("mlf104", f", {ID_A}"),
            ("mlf105", f"{ID_A},,{ID_B}"),
            ("mlf106", f"{ID_A}, {ID_A}"),
        ]
        for idx, (pid, raw_fb) in enumerate(malformed_cases, start=1):
            RecordBuilder(repo).plan(
                title=f"Malformed {idx}",
                id6=pid,
                status="to-review",
                disposition="pending",
                when="2026-12-10",
                set="chkset",
                order=idx,
                slug=f"malformed-{idx}",
                raw_fields={"From-Backlog": raw_fb},
            )

        empty_corpus_findings = releases.check_from_backlog(repo)
        assert len(empty_corpus_findings) == len(malformed_cases)
        assert all(
            f.rule == releases.FROM_BACKLOG_MALFORMED_RULE
            for f in empty_corpus_findings
        )
        dup_finding = [f for f in empty_corpus_findings if "mlf106" in f.location][0]
        assert ID_A in dup_finding.detail
        assert "duplicate" in dup_finding.detail.lower()

        # Seed ID_A only; add partial-dangling (ID_A exists, ID_B missing) and all-dangling plans
        RecordBuilder(repo).backlog(
            id6=ID_A,
            status="open",
            disposition="open",
            when="2026-12-10",
            set="bklset",
            order=1,
            slug="exists",
            priority="medium",
            work_kind="feature",
        )
        RecordBuilder(repo).plan(
            title="Partial Dangling",
            id6="dng101",
            status="to-review",
            disposition="pending",
            when="2026-12-10",
            set="dngset",
            order=1,
            slug="partial-dangling",
            from_backlog=f"{ID_A}, {ID_B}",
        )
        RecordBuilder(repo).plan(
            title="Both Dangling",
            id6="dng102",
            status="to-review",
            disposition="pending",
            when="2026-12-10",
            set="dngset",
            order=2,
            slug="both-dangling",
            from_backlog=f"{ID_B}, {ID_C}",
        )

        findings = releases.check_from_backlog(repo)
        partial_dangling = [
            f
            for f in findings
            if f.rule == releases.FROM_BACKLOG_DANGLING_RULE and "dng101" in f.location
        ]
        assert len(partial_dangling) == 1
        assert ID_B in partial_dangling[0].detail
        assert ID_A not in partial_dangling[0].detail

        both_dangling = [
            f
            for f in findings
            if f.rule == releases.FROM_BACKLOG_DANGLING_RULE and "dng102" in f.location
        ]
        assert len(both_dangling) == 2
        assert {ID_B, ID_C} == {
            ID_B if ID_B in f.detail else ID_C for f in both_dangling
        }


# --------------------------------------------------------------------------------------
# 5. check_engine carrier indexing, handoff, close, gates, and warnings (E-03)
# --------------------------------------------------------------------------------------


class TestCheckEngineMultiFromBacklogCarriers:
    def test_carriers_handoff_blocking_close_and_warnings(self, tmp_path: Path) -> None:
        repo = _init_repo(tmp_path)

        # Create a next release record so release gates resolve cleanly
        RecordBuilder(repo).release(
            id6="rel001",
            version="1.0.0",
            status="planned",
            when="2026-12-10",
            slug="v1",
        )

        bk_a = RecordBuilder(repo).backlog(
            id6=ID_A,
            status="graduated",
            disposition="graduated",
            when="2026-12-10",
            set="carset",
            order=1,
            slug="item-a",
            priority="high",
            work_kind="bug",
            blocks_release="next",
        )
        bk_b = RecordBuilder(repo).backlog(
            id6=ID_B,
            status="graduated",
            disposition="graduated",
            when="2026-12-10",
            set="carset",
            order=2,
            slug="item-b",
            priority="medium",
            work_kind="feature",
        )
        # Item C is an ungated live bug satisfied via multi-ID handoff carrier below
        RecordBuilder(repo).backlog(
            id6=ID_C,
            status="open",
            disposition="open",
            when="2026-12-10",
            set="carset",
            order=3,
            slug="item-c",
            priority="high",
            work_kind="bug",
        )

        plan_path = RecordBuilder(repo).plan(
            title="Shared Carrier Plan",
            id6="31fob-kic21",
            status="approved",
            disposition="pending",
            when="2026-12-10",
            set="carset",
            order=1,
            slug="shared-plan",
            priority="high",
            work_kind="bug",
            item_dependencies="none",
            blocks_release="next",
            scope_paths="agent_workflows/check_engine.py",
            from_backlog=f"{ID_A}, {ID_B}, {ID_C}",
            approval="2026-12-10, human: approved",
            readiness="go-pending-approval",
            body=_conformant_plan_body("Shared Carrier Plan"),
        )
        spec_path = RecordBuilder(repo).spec(
            title="Shared Carrier Spec",
            id6=ID_SPEC_1,
            status="approved",
            disposition="approved",
            when="2026-12-10",
            set="carset",
            order=1,
            slug="shared-spec",
            blocks_release="next",
            from_backlog=f"{ID_A}, {ID_B}",
        )
        # Malformed carrier must never index or satisfy any check
        RecordBuilder(repo).plan(
            title="Malformed Carrier",
            id6="32fob-kic22",
            status="approved",
            disposition="pending",
            when="2026-12-10",
            set="carset",
            order=2,
            slug="bad-carrier",
            blocks_release="next",
            scope_paths="foo.py",
            approval="2026-12-10, human: approved",
            readiness="go-pending-approval",
            raw_fields={"From-Backlog": f"{ID_C}, not-an-id"},
            body=_conformant_plan_body("Malformed Carrier"),
        )

        # find_from_backlog_artifacts finds both plan and spec for ID_A and ID_B, and plan for ID_C
        for bid in (ID_A, ID_B):
            found_paths = {
                p.resolve()
                for p, _br in check_engine.find_from_backlog_artifacts(repo, bid)
            }
            assert found_paths == {plan_path.resolve(), spec_path.resolve()}
        found_c = {
            p.resolve()
            for p, _br in check_engine.find_from_backlog_artifacts(repo, ID_C)
        }
        assert found_c == {plan_path.resolve()}

        # _from_backlog_carrier_index maps all three IDs cleanly without the malformed plan
        c_idx = check_engine._from_backlog_carrier_index(repo)
        assert {p.resolve() for p, _ in c_idx[ID_A]} == {
            plan_path.resolve(),
            spec_path.resolve(),
        }
        assert {p.resolve() for p, _ in c_idx[ID_B]} == {
            plan_path.resolve(),
            spec_path.resolve(),
        }
        assert {p.resolve() for p, _ in c_idx[ID_C]} == {plan_path.resolve()}

        # build_graduation_reverse_index indexes both plan and spec under every listed backlog ID
        r_idx = check_engine.build_graduation_reverse_index(repo)
        assert {a.id6 for a in r_idx[("backlog", ID_A)]} == {"31fob-kic21", ID_SPEC_1}
        assert {a.id6 for a in r_idx[("backlog", ID_B)]} == {"31fob-kic21", ID_SPEC_1}
        assert {a.id6 for a in r_idx[("backlog", ID_C)]} == {"31fob-kic21"}

        # evaluate_handoff_ready succeeds for every linked item
        for bid in (ID_A, ID_B, ID_C):
            hr = check_engine.evaluate_handoff_ready(repo, "backlog", bid)
            assert hr.ready is True, f"Expected handoff ready for {bid}: {hr.findings}"

        # Closing to done while carriers are still pending/approved is refused
        verdict_done_early = check_engine.evaluate_blocking_close(repo, bk_a, "done")
        assert verdict_done_early.legitimate is False

        # check_release_gate_consistency: mixed gated (ID_A=next) + ungated (ID_B=none) is clean
        gate_drifts = check_engine.check_release_gate_consistency(repo)
        assert [
            d for d in gate_drifts if d.rule == "check.from-backlog-gate-mismatch"
        ] == []

        # check_live_bug_gate: ungated live bug ID_C is exempted by shared multi-ID carrier carrying next
        live_bug_drifts = check_engine.check_live_bug_gate(repo)
        assert live_bug_drifts == []

        # Verify bk_b path is unused only when not closed yet; no closable warnings while carriers pending
        assert bk_b.exists()
        assert check_engine.graduated_closable_warnings(repo) == []

    def test_release_gate_conflict_detected_across_multi_id_siblings(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        RecordBuilder(repo).release(
            id6="rel001",
            version="1.0.0",
            status="planned",
            when="2026-12-10",
            slug="v1",
        )
        RecordBuilder(repo).release(
            id6="rel002",
            version="2.0.0",
            status="planned",
            when="2026-12-10",
            slug="v2",
        )
        RecordBuilder(repo).backlog(
            id6=ID_A,
            status="graduated",
            disposition="graduated",
            when="2026-12-10",
            set="cnfset",
            order=1,
            slug="item-a",
            priority="high",
            work_kind="bug",
            blocks_release="rel001",
        )
        RecordBuilder(repo).backlog(
            id6=ID_B,
            status="graduated",
            disposition="graduated",
            when="2026-12-10",
            set="cnfset",
            order=2,
            slug="item-b",
            priority="high",
            work_kind="bug",
            blocks_release="rel002",
        )
        RecordBuilder(repo).plan(
            title="Conflicting Gate Carrier",
            id6="41fob-kic31",
            status="to-review",
            disposition="pending",
            when="2026-12-10",
            set="cnfset",
            order=1,
            slug="conflict-plan",
            blocks_release="rel001",
            scope_paths="foo.py",
            from_backlog=f"{ID_A}, {ID_B}",
            body="## Goal",
        )

        mismatches = [
            d
            for d in check_engine.check_release_gate_consistency(repo)
            if d.rule == "check.from-backlog-gate-mismatch"
        ]
        assert len(mismatches) == 1
        assert ID_B in mismatches[0].detail
        assert "rel002" in mismatches[0].detail

    def test_graduated_closable_and_malformed_live_bug_rejection(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        RecordBuilder(repo).release(
            id6="rel001",
            version="1.0.0",
            status="planned",
            when="2026-12-10",
            slug="v1",
        )
        bk_paths: dict[str, Path] = {}
        for idx, bid in enumerate((ID_A, ID_B), start=1):
            bk_paths[bid] = RecordBuilder(repo).backlog(
                id6=bid,
                status="graduated",
                disposition="graduated",
                when="2026-12-10",
                set="clsset",
                order=idx,
                slug=f"item-{idx}",
                priority="medium",
                work_kind="feature",
                blocks_release="next",
            )
        # Executed shared multi-ID carrier makes BOTH graduated siblings closable and satisfies evaluate_blocking_close
        RecordBuilder(repo).plan(
            title="Executed Multi Carrier",
            id6="51fob-kic41",
            status="executed",
            disposition="executed",
            when="2026-12-10",
            set="clsset",
            order=1,
            slug="exec-multi",
            blocks_release="next",
            scope_paths="foo.py",
            from_backlog=f"{ID_A}, {ID_B}",
            body="## Goal",
        )

        # Ungated live bug ID_C linked ONLY by a malformed multi-ID carrier must still be flagged
        RecordBuilder(repo).backlog(
            id6=ID_C,
            status="open",
            disposition="open",
            when="2026-12-10",
            set="clsset",
            order=3,
            slug="ungated-bug",
            priority="high",
            work_kind="bug",
        )
        RecordBuilder(repo).plan(
            title="Malformed Only Carrier",
            id6="52fob-kic42",
            status="to-review",
            disposition="pending",
            when="2026-12-10",
            set="clsset",
            order=2,
            slug="malformed-carrier",
            blocks_release="next",
            scope_paths="foo.py",
            raw_fields={"From-Backlog": f"{ID_C}, {ID_C}"},
            body="## Goal",
        )

        # evaluate_blocking_close succeeds for BOTH gated siblings via the executed shared carrier
        for bid in (ID_A, ID_B):
            verdict = check_engine.evaluate_blocking_close(repo, bk_paths[bid], "done")
            assert verdict.legitimate is True

        closable = check_engine.graduated_closable_warnings(repo)
        closable_locs = [Path(d.location).name for d in closable]
        assert any(ID_A in name for name in closable_locs)
        assert any(ID_B in name for name in closable_locs)
        assert len(closable) == 2

        live_bug_drifts = check_engine.check_live_bug_gate(repo)
        assert len(live_bug_drifts) == 1
        assert ID_C in live_bug_drifts[0].location

        # Open release-blocking item with a pending shared multi-ID carrier triggers check.orphaned-live-blocker
        RecordBuilder(repo).backlog(
            id6=ID_LEGACY,
            status="open",
            disposition="open",
            when="2026-12-10",
            set="clsset",
            order=4,
            slug="open-orphan",
            priority="high",
            work_kind="bug",
            blocks_release="next",
        )
        RecordBuilder(repo).plan(
            title="Pending Shared Carrier for Orphan",
            id6="53fob-kic43",
            status="to-review",
            disposition="pending",
            when="2026-12-10",
            set="clsset",
            order=3,
            slug="orphan-carrier",
            blocks_release="next",
            scope_paths="foo.py",
            from_backlog=f"{ID_LEGACY}, {ID_A}",
            body="## Goal",
        )
        orphans = check_engine.release_gate_warnings(repo)
        assert any(
            d.rule == "check.orphaned-live-blocker"
            and ID_LEGACY in Path(d.location).name
            for d in orphans
        )

    def test_reverse_index_legacy_unsplit_and_malformed_list_fail_closed(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        ctx = artifact_meta.legacy_context(repo)

        # Seed a valid plan and a malformed-list plan
        RecordBuilder(repo).plan(
            title="Legacy Unsplit Row",
            id6="61fob-kic51",
            status="to-review",
            disposition="pending",
            when="2026-12-10",
            set="legset",
            order=1,
            slug="legacy-unsplit",
            scope_paths="foo.py",
            from_backlog=f"{ID_A}, {ID_B}",
            body="## Goal",
        )
        RecordBuilder(repo).plan(
            title="Malformed List Plan",
            id6="62fob-kic52",
            status="to-review",
            disposition="pending",
            when="2026-12-10",
            set="legset",
            order=2,
            slug="malformed-list",
            scope_paths="foo.py",
            body="## Goal",
        )
        artifact_meta.append(
            "62fob-kic52",
            [{"op": "set", "fields": {"from_backlog": [ID_C, "bad"]}}],
            actor={"tool": "test"},
            project_context=ctx,
        )

        # Populate SQLite index, then simulate a pre-upgrade unsplit lineage row for 61fob-kic51
        artifact_meta.query_lineage(project_context=ctx)
        db_path = Path(ctx.logical_roots["state"]) / "index.db"
        conn = sqlite3.connect(str(db_path))
        try:
            conn.execute("DELETE FROM lineage WHERE child_id6 = ?", ("61fob-kic51",))
            conn.execute(
                "INSERT INTO lineage (child_id6, relation, parent_raw, parent_id6) VALUES (?, ?, ?, ?)",
                ("61fob-kic51", "from_backlog", f"{ID_A}, {ID_B}", None),
            )
            conn.commit()
        finally:
            conn.close()

        r_idx = check_engine.build_graduation_reverse_index(repo)
        assert [a.id6 for a in r_idx.get(("backlog", ID_A), [])] == ["61fob-kic51"]
        assert [a.id6 for a in r_idx.get(("backlog", ID_B), [])] == ["61fob-kic51"]
        # Malformed list [ID_C, "bad"] must remain fail-closed with zero entries for ID_C
        assert ("backlog", ID_C) not in r_idx
