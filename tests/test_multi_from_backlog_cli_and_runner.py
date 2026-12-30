"""Behavioral core tests for multi-ID From-Backlog in CLI authoring, setters, production checks, and runner close.

Covers IPD ``54may-zog54`` (Set ``multifrombk``, Order 02; graduating backlog ``20voc-xoc18``):
  1. ``aw ipd scaffold --from-backlog`` multi-ID inheritance (highest priority, agreeing work kind,
     agreeing release gate, compact ``id10`` normalization), ``forbidden_ids`` setid guard,
     pre-allocation refusal on empty strings, absent sentinels, conflicting work kinds, conflicting
     release gates, duplicates, malformed tokens, empty segments, or unknown IDs, and updated CLI
     ``--help`` text with zero em or en dashes.
  2. ``aw ipd set --from-backlog``, ``aw specs set --from-backlog``, and ``status_set.run_set_command``
     multi-ID validation, clearing with ``-``, compact ``id10`` normalization, newline injection
     refusal preserving ``--from-backlog`` / ``newline``, >300-character multi-ID list support,
     release-gate inheritance and atomic exit-2 conflict refusal across multi-target batches with
     zero partial writes, and ``aw backlog set graduated`` for every linked backlog item.
  3. ``production_checks`` (``_read_from_backlog``, ``existing_handoff_plans``, ``plan_conformance``,
     ``backlog_graduate_count``) and ``review_split.apply_split_graph_and_retire`` provenance transfer.
  4. ``runner_shared.process_backlog_close``, ``perform_coordinator_backlog_close`` (including
     ``RECONCILED_RACED`` retry recovery, post-integration non-re-landing of prior lane commits,
     ``RECONCILED_REFUSED`` rollback preserving already-closed items, and uniform ``wrote_in``),
     and ``classify_unclosed`` / ``unclosed_backlog_items`` across both single-ID backward
     compatibility and multi-ID partial/complete close via both ``oc`` and ``agy`` entrypoints.
"""

from __future__ import annotations

import argparse
import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from agent_workflows import (
    artifact_meta,
    cli,
    ipd_lifecycle,
    production_checks,
    review_split,
    runner_shared,
    split_coverage,
    status_set,
)
from agent_workflows.runners import agy as agy_runner
from agent_workflows.runners import oc as oc_runner
from tests.record_builder import RecordBuilder
from tests.support import clone_template_git_repo

# Core marks are applied per test: fast scaffold, parser, production-check, and split
# invariants stay in `core`, while heavy status-set batch and multi-host runner-close
# integration tests remain in the thorough tier.

ID_A = "47ruj-zec73"
ID_A_COMPACT = "47RUJZEC73"
ID_B = "10der-fur58"
ID_B_COMPACT = "10derfur58"
ID_C = "33fop-kub12"
REL_1 = "60rab-bap11"
REL_2 = "61rab-cop22"


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo(tmp_path: Path, name: str = "repo") -> Path:
    """Create a minimal git-initialized metadata-v2 repository layout with an initial commit."""
    repo = tmp_path / name
    for rel in (
        ".aw/records/releases",
        ".aw/records/backlog/open",
        ".aw/records/backlog/graduated",
        ".aw/records/backlog/done",
        ".aw/records/backlog/blocked",
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/plans/superseded",
        ".aw/records/specs/draft",
        ".aw/records/specs/to-review",
        ".aw/records/specs/approved",
        ".aw/records/specs/implemented",
        ".aw/records/meta",
        ".aw/config",
        ".aw/state",
    ):
        (repo / rel).mkdir(parents=True, exist_ok=True)
    clone_template_git_repo(repo, with_commit=False, branch="main")
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"metadata_schema": 2}), encoding="utf-8"
    )
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    _git(repo, "add", ".aw/config/project.json", "README.md")
    _git(repo, "commit", "-q", "-m", "initial")
    return repo


def _commit_all(repo: Path, msg: str = "fixture") -> str:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg)
    return _git(repo, "rev-parse", "HEAD")


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _conformant_plan_body(title: str, *, executed: bool = False) -> str:
    e_mark = "x" if executed else " "
    e_state = "performed" if executed else "pending"
    v_mark = "x" if executed else " "
    v_res = "pass" if executed else "pending"
    v_obs = (
        "  - Observed evidence: pytest passed."
        if executed
        else "  - Observed evidence:"
    )
    return (
        f"# IPD: {title}\n\n"
        "## Goal\n\n"
        "Verify multi-ID From-Backlog workflows.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: Core work\n\n"
        f"- [{e_mark}] E-01 Update implementation.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: Behavior works cleanly.\n"
        f"  - Execution state: {e_state}\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "- Behavioral tests only.\n\n"
        "## Findings\n\n"
        "| Id | Area | Verified current state | Required change |\n"
        "|---|---|---|---|\n"
        "| F-01 | Core | Baseline | Update |\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. Apply change.\n\n"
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
        f"- [{v_mark}] V-01 validates E-01\n"
        "  - Required evidence: paste pytest output.\n"
        f"{v_obs}\n"
        f"  - Result: {v_res}\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


def _add_release(
    repo: Path, rel_id: str, version: str, status: str = "planned"
) -> Path:
    return RecordBuilder(repo).release(
        id6=rel_id,
        version=version,
        status=status,
        when="2026-12-01",
    )


def _add_backlog(
    repo: Path,
    bid: str,
    *,
    status: str = "open",
    priority: str | None = "medium",
    work_kind: str | None = "feature",
    blocks_release: str | None = None,
    slug: str = "item",
) -> Path:
    extra: dict[str, Any] = {}
    if priority is not None:
        extra["priority"] = priority
    if work_kind is not None:
        extra["work_kind"] = work_kind
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    return RecordBuilder(repo).backlog(
        id6=bid,
        status=status,
        when="2026-12-01",
        slug=slug,
        summary=f"Backlog item {bid}",
        **extra,
    )


def _add_plan(
    repo: Path,
    pid: str,
    *,
    status: str = "to-review",
    disposition: str = "pending",
    set_id: str = "mset",
    order: int = 1,
    from_backlog: str | None = None,
    blocks_release: str | None = None,
    scope_paths: str = "README.md",
    item_dependencies: str = "none",
    plan_role: str = "child",
    slug: str = "plan",
) -> Path:
    extra: dict[str, Any] = {
        "work_kind": "feature",
        "priority": "medium",
        "item_dependencies": item_dependencies,
        "plan_role": plan_role,
        "author": "tester",
        "highest_e_allocated": "01",
    }
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    return RecordBuilder(repo).plan(
        title=f"Plan {pid}",
        id6=pid,
        status=status,
        disposition=disposition,
        when="2026-12-01",
        set=set_id,
        order=order,
        slug=slug,
        scope_paths=scope_paths,
        body=_conformant_plan_body(f"Plan {pid}", executed=(status == "executed")),
        **extra,
    )


# --------------------------------------------------------------------------------------
# 1. aw ipd scaffold --from-backlog (E-01)
# --------------------------------------------------------------------------------------


class TestMultiFromBacklogScaffold:
    def test_scaffold_inherits_priority_kind_release_and_normalizes_compact_id10(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        _add_release(repo, REL_1, "v1.0.0", status="planned")
        _add_backlog(
            repo,
            ID_A,
            priority="low",
            work_kind="bug",
            blocks_release=REL_1,
            slug="first",
        )
        _add_backlog(
            repo,
            ID_B,
            priority="high",
            work_kind="bug",
            blocks_release="next",
            slug="second",
        )
        _add_backlog(
            repo,
            ID_C,
            priority="medium",
            work_kind="bug",
            blocks_release=None,
            slug="third",
        )

        rc, out, err = _run_cli(
            [
                "ipd",
                "scaffold",
                "--dir",
                str(repo),
                "--plan-role",
                "child",
                "--title",
                "Multi scaffold test",
                "--set",
                "multiscaf",
                "--order",
                "1",
                "--author",
                "tester",
                "--from-backlog",
                f"{ID_A_COMPACT}, {ID_B_COMPACT}, {ID_C}",
                "--apply",
            ]
        )
        assert rc == 0, f"scaffold failed: out={out!r} err={err!r}"

        pending_plans = list((repo / ".aw/records/plans/pending").glob("*.ipd.md"))
        assert len(pending_plans) == 1
        ctx = artifact_meta.legacy_context(repo)
        plan_id = artifact_meta.read_text(
            pending_plans[0].read_text(encoding="utf-8"), record_type="ipd"
        ).id6
        assert plan_id is not None
        st = artifact_meta.read(plan_id, project_context=ctx)
        assert st is not None
        assert st.fields["from_backlog"] == f"{ID_A}, {ID_B}, {ID_C}"
        assert st.fields["priority"] == "high"
        assert st.fields["work_kind"] == "bug"
        assert st.fields["blocks_release"] == REL_1

    def test_scaffold_refuses_conflicts_and_invalid_tokens_before_allocation(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        _add_release(repo, REL_1, "v1.0.0", status="planned")
        _add_release(repo, REL_2, "v2.0.0", status="planned")
        _add_backlog(
            repo,
            ID_A,
            priority="medium",
            work_kind="bug",
            blocks_release=REL_1,
            slug="a",
        )
        _add_backlog(
            repo,
            ID_B,
            priority="high",
            work_kind="feature",
            blocks_release=REL_1,
            slug="b",
        )
        _add_backlog(
            repo,
            ID_C,
            priority="low",
            work_kind="bug",
            blocks_release=REL_2,
            slug="c",
        )

        meta_dir = repo / ".aw/records/meta"
        before_meta = set(p.name for p in meta_dir.glob("*.jsonl"))

        bad_inputs = [
            ("", "valid backlog"),
            ("-", "valid backlog"),
            ("none", "valid backlog"),
            (f"{ID_A},", "empty segment"),
            (f",{ID_A}", "empty segment"),
            (f"{ID_A}, not-valid", "malformed"),
            (f"{ID_A}, {ID_A_COMPACT}", "duplicate"),
            (f"{ID_A}, 99zaz-xex99", "no backlog item"),
            (f"{ID_A}, {ID_B}", "--work-kind"),
            (f"{ID_A}, {ID_C}", "conflicting release gates"),
        ]
        for fb_arg, expected_substr in bad_inputs:
            rc, out, err = _run_cli(
                [
                    "ipd",
                    "scaffold",
                    "--dir",
                    str(repo),
                    "--plan-role",
                    "child",
                    "--title",
                    "Should Refuse",
                    "--set",
                    "refset",
                    "--order",
                    "1",
                    "--author",
                    "tester",
                    "--from-backlog",
                    fb_arg,
                    "--apply",
                ]
            )
            combined = (out + err).lower()
            assert rc == 2, f"expected rc=2 for {fb_arg!r}, got {rc}: {out!r} {err!r}"
            assert (
                expected_substr in combined
            ), f"expected {expected_substr!r} for {fb_arg!r}, got {combined!r}"

        # Also verify --set matching one of the --from-backlog IDs is refused by forbidden_ids.
        rc_set, out_set, err_set = _run_cli(
            [
                "ipd",
                "scaffold",
                "--dir",
                str(repo),
                "--plan-role",
                "child",
                "--title",
                "Set Collision",
                "--set",
                ID_B,
                "--order",
                "1",
                "--author",
                "tester",
                "--work-kind",
                "feature",
                "--from-backlog",
                f"{ID_A}, {ID_B}",
                "--apply",
            ]
        )
        assert rc_set == 2, f"expected setid refusal, got {rc_set}: {out_set} {err_set}"

        # Confirm zero plan files and zero new meta logs were allocated across all refusals.
        assert list((repo / ".aw/records/plans/pending").glob("*.ipd.md")) == []
        assert set(p.name for p in meta_dir.glob("*.jsonl")) == before_meta

        # Explicit --work-kind resolves a work_kind disagreement and succeeds.
        rc_ok, out_ok, err_ok = _run_cli(
            [
                "ipd",
                "scaffold",
                "--dir",
                str(repo),
                "--plan-role",
                "child",
                "--title",
                "Explicit Kind Override",
                "--set",
                "okset",
                "--order",
                "1",
                "--author",
                "tester",
                "--work-kind",
                "feature",
                "--from-backlog",
                f"{ID_A}, {ID_B}",
                "--apply",
            ]
        )
        assert (
            rc_ok == 0
        ), f"expected success with --work-kind, got {rc_ok}: {out_ok} {err_ok}"
        assert len(list((repo / ".aw/records/plans/pending").glob("*.ipd.md"))) == 1

    @pytest.mark.core
    def test_cli_help_documents_comma_separated_from_backlog_without_em_or_en_dashes(
        self,
    ) -> None:
        for cmd in (
            ["ipd", "scaffold", "--help"],
            ["ipd", "set", "--help"],
            ["specs", "set", "--help"],
        ):
            out = io.StringIO()
            err = io.StringIO()
            with pytest.raises(SystemExit) as excinfo:
                with redirect_stdout(out), redirect_stderr(err):
                    cli.main(cmd)
            assert excinfo.value.code == 0
            text = out.getvalue()
            assert "--from-backlog" in text
            idx = text.rindex("--from-backlog")
            snippet = text[idx : idx + 320]
            assert "comma-separated" in snippet.lower()
            assert "\u2014" not in snippet
            assert "\u2013" not in snippet


# --------------------------------------------------------------------------------------
# 2. aw ipd set, aw specs set, status_set, and aw backlog set graduated (E-02)
# --------------------------------------------------------------------------------------


class TestMultiFromBacklogStatusSet:
    def test_ipd_and_specs_set_multi_id_compact_clear_and_graduated(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        _add_release(repo, REL_1, "v1.0.0", status="planned")
        _add_backlog(repo, ID_A, status="open", blocks_release=REL_1, slug="bk-a")
        _add_backlog(repo, ID_B, status="open", blocks_release="next", slug="bk-b")
        _add_plan(repo, "pl1001", status="to-review", set_id="mset", order=1)
        spec_path = RecordBuilder(repo).spec(
            id6="sp1001",
            status="draft",
            when="2026-12-01",
            slug="multi-spec",
            title="Multi Spec",
        )

        # aw ipd set with compact id10 tokens inherits matching release gate and stores canonical list.
        rc, out, err = _run_cli(
            [
                "ipd",
                "set",
                "to-review",
                "pl1001",
                "--from-backlog",
                f"{ID_A_COMPACT}, {ID_B_COMPACT}",
                "--message",
                "link both backlog items",
                "--dir",
                str(repo),
                "--yes",
            ]
        )
        assert rc == 0, f"ipd set failed: {out} {err}"
        ctx = artifact_meta.legacy_context(repo)
        st_plan = artifact_meta.read("pl1001", project_context=ctx)
        assert st_plan is not None
        assert st_plan.fields["from_backlog"] == f"{ID_A}, {ID_B}"
        assert st_plan.fields["blocks_release"] == REL_1

        # Both linked backlog items can now graduate via `aw backlog set graduated`.
        for bid in (ID_A, ID_B):
            rc_g, out_g, err_g = _run_cli(
                [
                    "backlog",
                    "set",
                    "graduated",
                    bid,
                    "--graduated-to",
                    "mset",
                    "--message",
                    "graduated to multi-ID plan pl1001",
                    "--dir",
                    str(repo),
                    "--yes",
                ]
            )
            assert rc_g == 0, f"backlog graduate failed for {bid}: {out_g} {err_g}"

        # aw specs set accepts comma-separated IDs and clears with '-'.
        rc_s, out_s, err_s = _run_cli(
            [
                "specs",
                "set",
                str(spec_path),
                "--status",
                "draft",
                "--from-backlog",
                f"{ID_A}, {ID_B}",
                "--message",
                "link spec to both",
                "--dir",
                str(repo),
                "--yes",
            ]
        )
        assert rc_s == 0, f"specs set failed: {out_s} {err_s}"
        st_spec = artifact_meta.read("sp1001", project_context=ctx)
        assert st_spec is not None
        assert st_spec.fields["from_backlog"] == f"{ID_A}, {ID_B}"
        assert st_spec.fields["blocks_release"] == REL_1

        rc_clr, out_clr, err_clr = _run_cli(
            [
                "specs",
                "set",
                str(spec_path),
                "--status",
                "draft",
                "--from-backlog",
                "-",
                "--message",
                "clear link",
                "--dir",
                str(repo),
                "--yes",
            ]
        )
        assert rc_clr == 0, f"specs clear failed: {out_clr} {err_clr}"
        st_spec_clr = artifact_meta.read("sp1001", project_context=ctx)
        assert st_spec_clr is not None
        assert st_spec_clr.fields.get("from_backlog") is None

    def test_status_set_atomic_conflict_refusal_newline_safety_and_long_list(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        _add_release(repo, REL_1, "v1.0.0", status="planned")
        _add_release(repo, REL_2, "v2.0.0", status="planned")
        _add_backlog(repo, ID_A, blocks_release=REL_1, slug="a")
        _add_backlog(repo, ID_B, blocks_release=REL_2, slug="b")
        _add_plan(
            repo,
            "pl2001",
            status="draft",
            set_id="bset",
            order=1,
            blocks_release=REL_1,
        )
        _add_plan(
            repo,
            "pl2002",
            status="draft",
            set_id="bset",
            order=2,
            blocks_release=None,
        )

        meta_1 = repo / ".aw/records/meta/pl2001.jsonl"
        meta_2 = repo / ".aw/records/meta/pl2002.jsonl"
        before_1 = meta_1.read_bytes()
        before_2 = meta_2.read_bytes()

        # Multi-target batch: pl2001 already has a gate, pl2002 has none and would inherit a conflict.
        # Pre-flight must refuse atomically with exit 2 and ZERO writes to either pl2001 or pl2002.
        rc_conf, out_conf, err_conf = _run_cli(
            [
                "ipd",
                "set",
                "draft",
                "pl2001",
                "pl2002",
                "--from-backlog",
                f"{ID_A}, {ID_B}",
                "--dir",
                str(repo),
                "--yes",
            ]
        )
        assert (
            rc_conf == 2
        ), f"expected exit 2 on gate conflict, got {rc_conf}: {out_conf} {err_conf}"
        assert "conflicting" in (out_conf + err_conf).lower()
        assert meta_1.read_bytes() == before_1
        assert meta_2.read_bytes() == before_2

        # Newline injection preserves --from-backlog / newline refusal at exit 2 with zero writes.
        rc_nl, out_nl, err_nl = _run_cli(
            [
                "ipd",
                "set",
                "draft",
                "pl2002",
                "--from-backlog",
                f"{ID_A}\n- Status: approved",
                "--dir",
                str(repo),
                "--yes",
            ]
        )
        assert rc_nl == 2
        assert "--from-backlog" in (out_nl + err_nl)
        assert "newline" in (out_nl + err_nl).lower()
        assert meta_2.read_bytes() == before_2

        # Invalid/duplicate/dangling tokens all refuse exit 2 with zero writes.
        for bad_fb in (
            "",
            f"{ID_A},",
            f"{ID_A}, bad-tok",
            f"{ID_A}, {ID_A_COMPACT}",
            f"{ID_A}, 99zaz-xex99",
        ):
            rc_bad, _, _ = _run_cli(
                [
                    "ipd",
                    "set",
                    "draft",
                    "pl2002",
                    "--from-backlog",
                    bad_fb,
                    "--dir",
                    str(repo),
                    "--yes",
                ]
            )
            assert rc_bad == 2, f"expected exit 2 for {bad_fb!r}, got {rc_bad}"
            assert meta_2.read_bytes() == before_2

        # Long multi-ID list (> 300 characters) is NOT rejected by the 300-char scalar bound.
        many_ids: list[str] = []
        for idx in range(28):
            bid = f"{10 + idx:02d}bap-def{10 + idx:02d}"
            _add_backlog(repo, bid, blocks_release=None, slug=f"many-{idx}")
            many_ids.append(bid)
        long_fb = ", ".join(many_ids)
        assert len(long_fb) > 300

        ns = argparse.Namespace(
            dir=str(repo),
            from_backlog=long_fb,
            yes=True,
            message="link 28 backlog items",
        )
        rc_long = status_set.run_set_command(
            ["draft", "pl2002"], repo_root=repo, args=ns
        )
        assert rc_long == 0
        ctx = artifact_meta.legacy_context(repo)
        st_long = artifact_meta.read("pl2002", project_context=ctx)
        assert st_long is not None
        assert st_long.fields["from_backlog"] == long_fb


# --------------------------------------------------------------------------------------
# 3. production_checks and review_split (E-03)
# --------------------------------------------------------------------------------------


class TestMultiFromBacklogProductionChecksAndSplit:
    def test_production_checks_membership_and_malformed_rejection(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        _add_backlog(repo, ID_A, status="open", slug="pc-a")
        _add_backlog(repo, ID_B, status="open", slug="pc-b")
        plan_path = _add_plan(
            repo,
            "pl3001",
            status="to-review",
            set_id="pcset",
            order=1,
            from_backlog=f"{ID_A}, {ID_B}",
        )
        bad_plan_path = _add_plan(
            repo,
            "pl3002",
            status="to-review",
            set_id="pcset",
            order=2,
            from_backlog=f"{ID_A}, not-valid",
        )

        # existing_handoff_plans finds pl3001 under BOTH ID_A and ID_B, and ignores malformed pl3002.
        handoff_a = production_checks.existing_handoff_plans(repo, "backlog", ID_A)
        handoff_b = production_checks.existing_handoff_plans(repo, "backlog", ID_B)
        assert [p.id6 for p in handoff_a] == ["pl3001"]
        assert [p.id6 for p in handoff_b] == ["pl3001"]

        # _check_ipd_conformance and backlog_graduate_ipd validate From-Backlog membership for both ID_A and ID_B, and reject malformed.
        _, diags_a = production_checks._check_ipd_conformance(
            repo, plan_path, "From-Backlog", ID_A
        )
        _, diags_b = production_checks._check_ipd_conformance(
            repo, plan_path, "From-Backlog", ID_B
        )
        _, diags_bad = production_checks._check_ipd_conformance(
            repo, bad_plan_path, "From-Backlog", ID_A
        )
        assert not [d for d in diags_a if d[0] == "check.from-backlog"]
        assert not [d for d in diags_b if d[0] == "check.from-backlog"]
        assert [d for d in diags_bad if d[0] == "check.from-backlog"]
        assert not [
            f
            for f in production_checks.backlog_graduate_ipd(repo, ID_A, [plan_path])
            if "From-Backlog" in f[2]
        ]
        assert not [
            f
            for f in production_checks.backlog_graduate_ipd(repo, ID_B, [plan_path])
            if "From-Backlog" in f[2]
        ]
        assert [
            f
            for f in production_checks.backlog_graduate_ipd(repo, ID_A, [bad_plan_path])
            if "From-Backlog" in f[2]
        ]

        # backlog_graduate_count treats pl3001 as linked for both ID_A and ID_B.
        assert (
            production_checks.backlog_graduate_count(
                repo, ID_A, baseline_plan_ids={"pl3002"}
            )
            == []
        )
        assert (
            production_checks.backlog_graduate_count(
                repo, ID_B, baseline_plan_ids={"pl3002"}
            )
            == []
        )

    def test_review_split_transfers_multi_id_from_backlog_verbatim(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        _add_backlog(repo, ID_A, status="graduated", slug="sp-a")
        _add_backlog(repo, ID_B, status="graduated", slug="sp-b")
        orig_path = _add_plan(
            repo,
            "pl4000",
            status="to-review",
            set_id="origset",
            order=1,
            from_backlog=f"{ID_A}, {ID_B}",
        )
        orch_path = _add_plan(
            repo,
            "pl4010",
            status="to-review",
            set_id="splitset",
            order=0,
            plan_role="orchestrator",
            slug="orch",
        )
        child_path = _add_plan(
            repo,
            "pl4011",
            status="to-review",
            set_id="splitset",
            order=1,
            plan_role="child",
            slug="child",
        )

        ev = split_coverage.SplitCoverageEvidence(
            answer="covered",
            original_id6="pl4000",
            original_digest=split_coverage.original_digest(
                orig_path.read_text(encoding="utf-8")
            ),
            host="oc",
            detail="SPLIT: PRESERVES ORIGINAL",
        )
        res = review_split.apply_split_graph_and_retire(
            repo,
            original_id6="pl4000",
            new_set_id="splitset",
            new_plan_paths=[orch_path, child_path],
            orchestrator_id6="pl4010",
            coverage_evidence=ev,
        )
        assert res.original_id6 == "pl4000"
        assert res.new_set_id == "splitset"
        ctx = artifact_meta.legacy_context(repo)
        for pid in ("pl4010", "pl4011"):
            st = artifact_meta.read(pid, project_context=ctx)
            assert st is not None
            assert st.fields["from_backlog"] == f"{ID_A}, {ID_B}"
        st_orig = artifact_meta.read("pl4000", project_context=ctx)
        assert st_orig is not None
        assert st_orig.fields.get("from_backlog") is None


# --------------------------------------------------------------------------------------
# 4. runner_shared multi-item backlog close, coordinator landing, and unclosed reporting (E-04)
# --------------------------------------------------------------------------------------


class TestMultiFromBacklogRunnerClose:
    @pytest.mark.parametrize("driver_mod", [oc_runner, agy_runner], ids=["oc", "agy"])
    def test_partial_then_complete_multi_id_close_without_double_close(
        self, tmp_path: Path, driver_mod: Any
    ) -> None:
        repo = _init_repo(tmp_path)
        _add_backlog(repo, ID_A, status="graduated", slug="run-a")
        _add_backlog(repo, ID_B, status="graduated", slug="run-b")

        # Plan 1 starts pending before start_head, then executes between start_head and end_head so
        # collect_earned_paths sees the executed plan path in git diff.
        # Plan 2 is a sibling carrier of ID_B only and stays pending.
        p2 = _add_plan(
            repo,
            "pl5002",
            status="approved",
            disposition="pending",
            set_id="runset",
            order=2,
            from_backlog=ID_B,
            slug="second",
        )
        start_head = _commit_all(repo, "initial graduated state")
        p1 = _add_plan(
            repo,
            "pl5001",
            status="executed",
            disposition="executed",
            set_id="runset",
            order=1,
            from_backlog=f"{ID_A}, {ID_B}",
            slug="first",
        )
        end_head = _commit_all(repo, "execute pl5001")

        run_dir = tmp_path / "run-1"
        run_dir.mkdir()
        item1: dict[str, Any] = {
            "id6": "pl5001",
            "from_backlog": f"{ID_A}, {ID_B}",
            "status": "executed",
            "attempts": [{"starting_head": start_head, "ending_head": end_head}],
            "last_plan_path": str(p1),
            "_wrote_in": "main",
        }
        state: dict[str, Any] = {
            "run_id": "run-test-multi",
            "repo": str(repo),
            "queue": [item1],
        }

        driver_mod.process_backlog_close(run_dir, state, item1)

        # ID_A closed done; ID_B left open with waiting-on-carriers; wrote_in uniform across both.
        assert "backlog_closes" in item1
        assert item1["backlog_closes"][ID_A]["closed"] is True
        assert item1["backlog_closes"][ID_A]["wrote_in"] == "main"
        assert item1["backlog_closes"][ID_B]["closed"] is False
        assert item1["backlog_closes"][ID_B]["wrote_in"] == "main"
        assert "pl5002" in item1["backlog_closes"][ID_B]["reason"]

        summary = item1["backlog_close"]
        assert summary["items"] == [ID_A, ID_B]
        assert summary["closed"] is False
        assert summary["any_closed"] is True
        assert summary["closed_items"] == [ID_A]
        assert summary["open_items"] == [ID_B]
        assert summary["wrote_in"] == "main"
        assert summary["commit"] == item1["backlog_closes"][ID_A]["commit"]

        # On disk: ID_A moved to done/, ID_B remains in graduated/.
        assert list((repo / ".aw/records/backlog/done").glob(f"*{ID_A}*"))
        assert list((repo / ".aw/records/backlog/graduated").glob(f"*{ID_B}*"))

        # classify_unclosed / unclosed_backlog_items omit ID_A and report ONLY ID_B as waiting-on-carriers.
        unclosed = runner_shared.classify_unclosed(state, run_dir=run_dir)
        assert len(unclosed) == 1
        assert unclosed[0].item_id6 == ID_B
        assert unclosed[0].cause == "waiting-on-carriers"
        assert runner_shared.unclosed_backlog_items(state, run_dir=run_dir) == [
            (ID_B, item1["backlog_closes"][ID_B]["reason"])
        ]

        # Now execute sibling plan pl5002 and re-run process_backlog_close on item1:
        # ID_B closes done while ID_A is skipped without re-closing or emitting a second closed event.
        p2_exec = repo / ".aw/records/plans/executed" / p2.name
        p2.rename(p2_exec)
        ctx = artifact_meta.legacy_context(repo)
        artifact_meta.append(
            "pl5002",
            [
                {
                    "op": "transition",
                    "from": "approved",
                    "to": "executed",
                    "path": f"plans/executed/{p2.name}",
                },
                {
                    "op": "finalize",
                    "changed_paths": [],
                    "scope_result": "within",
                    "out_of_scope_paths": [],
                    "widened_paths": [],
                    "items": [],
                    "turns": [],
                },
            ],
            actor={"tool": "test"},
            project_context=ctx,
        )
        p2_head = _commit_all(repo, "execute pl5002")
        item1["attempts"].append({"starting_head": end_head, "ending_head": p2_head})
        prev_a_commit = item1["backlog_closes"][ID_A]["commit"]

        driver_mod.process_backlog_close(run_dir, state, item1)

        assert item1["backlog_closes"][ID_A]["closed"] is True
        assert item1["backlog_closes"][ID_A]["commit"] == prev_a_commit
        assert item1["backlog_closes"][ID_B]["closed"] is True
        assert item1["backlog_close"]["closed"] is True
        assert item1["backlog_close"]["closed_items"] == [ID_A, ID_B]
        assert item1["backlog_close"]["open_items"] == []
        assert list((repo / ".aw/records/backlog/done").glob(f"*{ID_B}*"))

        events = [
            json.loads(line)
            for line in (run_dir / "events.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        closed_a_events = [
            e
            for e in events
            if e.get("event") == "backlog-item-closed" and e.get("backlog_item") == ID_A
        ]
        closed_b_events = [
            e
            for e in events
            if e.get("event") == "backlog-item-closed" and e.get("backlog_item") == ID_B
        ]
        assert len(closed_a_events) == 1
        assert len(closed_b_events) == 1
        assert runner_shared.classify_unclosed(state, run_dir=run_dir) == []

    @pytest.mark.parametrize("driver_mod", [oc_runner, agy_runner], ids=["oc", "agy"])
    def test_single_id_backward_compatibility(
        self, tmp_path: Path, driver_mod: Any
    ) -> None:
        repo = _init_repo(tmp_path)
        _add_backlog(repo, ID_A, status="graduated", slug="single-a")
        start_head = _commit_all(repo, "initial")
        p1 = _add_plan(
            repo,
            "pl5101",
            status="executed",
            disposition="executed",
            set_id="singleset",
            order=1,
            from_backlog=ID_A,
            slug="single",
        )
        end_head = _commit_all(repo, "executed")

        run_dir = tmp_path / "run-single"
        run_dir.mkdir()
        item: dict[str, Any] = {
            "id6": "pl5101",
            "from_backlog": ID_A,
            "status": "executed",
            "attempts": [{"starting_head": start_head, "ending_head": end_head}],
            "last_plan_path": str(p1),
        }
        state: dict[str, Any] = {
            "run_id": "run-single",
            "repo": str(repo),
            "queue": [item],
        }

        driver_mod.process_backlog_close(run_dir, state, item)

        # Exact legacy single-ID dict shape: no backlog_closes key, item/closed/reason/commit present.
        assert "backlog_closes" not in item
        bc = item["backlog_close"]
        assert bc["item"] == ID_A
        assert bc["closed"] is True
        assert bc["commit"]
        assert bc["wrote_in"] == "main"
        assert "reason" in bc

    def test_coordinator_close_skips_relanding_prior_lane_commit_when_sibling_open(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        _add_backlog(repo, ID_A, status="done", slug="already-done")
        _add_backlog(repo, ID_B, status="graduated", slug="still-waiting")
        p1 = _add_plan(
            repo,
            "pl6001",
            status="executed",
            disposition="executed",
            set_id="coordset",
            order=1,
            from_backlog=f"{ID_A}, {ID_B}",
            slug="first",
        )
        _add_plan(
            repo,
            "pl6002",
            status="approved",
            disposition="pending",
            set_id="coordset",
            order=2,
            from_backlog=ID_B,
            slug="second",
        )
        prior_commit = _commit_all(repo, "integrated lane with ID_A already closed")

        run_dir = tmp_path / "run-no-reland"
        run_dir.mkdir()
        item: dict[str, Any] = {
            "id6": "pl6001",
            "from_backlog": f"{ID_A}, {ID_B}",
            "status": "executed",
            "earned_paths": [str(p1.relative_to(repo))],
            "backlog_closes": {
                ID_A: {
                    "item": ID_A,
                    "closed": True,
                    "commit": prior_commit,
                    "wrote_in": "lane",
                    "reason": "all carriers executed",
                },
                ID_B: {
                    "item": ID_B,
                    "closed": False,
                    "wrote_in": "lane",
                    "reason": "IPD carrier(s) not executed: pl6002",
                },
            },
            "backlog_close": {
                "items": [ID_A, ID_B],
                "closed": False,
                "any_closed": True,
                "closed_items": [ID_A],
                "open_items": [ID_B],
                "commits": [prior_commit],
                "commit": prior_commit,
                "wrote_in": "lane",
                "reason": f"closed 1/2 backlog items ({ID_A}); open: {ID_B}",
            },
        }
        state: dict[str, Any] = {
            "run_id": "run-noreland",
            "repo": str(repo),
            "queue": [item],
        }

        land_calls: list[str] = []
        orig_land = ipd_lifecycle.land_worktree_commit

        def _spy_land(repo_root: Path, landed: str, **kw: Any) -> Any:
            land_calls.append(landed)
            return orig_land(repo_root, landed, **kw)

        with patch.object(ipd_lifecycle, "land_worktree_commit", side_effect=_spy_land):
            runner_shared.perform_coordinator_backlog_close(
                run_dir,
                state,
                item,
                process_backlog_close=oc_runner.process_backlog_close,
            )

        # Must NOT attempt to re-land prior_commit (which would return RECONCILED_RACED).
        assert land_calls == []
        assert item["backlog_closes"][ID_A]["closed"] is True
        assert item["backlog_closes"][ID_A]["commit"] == prior_commit
        assert item["backlog_closes"][ID_B]["closed"] is False
        assert item["backlog_close"]["closed"] is False
        assert item["backlog_close"]["closed_items"] == [ID_A]
        assert item["backlog_close"]["open_items"] == [ID_B]

    def test_coordinator_close_recovers_from_reconciled_raced_and_lands_both_items(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        _add_backlog(repo, ID_A, status="graduated", slug="race-a")
        _add_backlog(repo, ID_B, status="graduated", slug="race-b")
        start_head = _commit_all(repo, "initial race state")
        p1 = _add_plan(
            repo,
            "pl7001",
            status="executed",
            disposition="executed",
            set_id="raceset",
            order=1,
            from_backlog=f"{ID_A}, {ID_B}",
            slug="race",
        )
        end_head = _commit_all(repo, "executed pl7001")

        run_dir = tmp_path / "run-race"
        run_dir.mkdir()
        item: dict[str, Any] = {
            "id6": "pl7001",
            "from_backlog": f"{ID_A}, {ID_B}",
            "status": "executed",
            "attempts": [{"starting_head": start_head, "ending_head": end_head}],
            "last_plan_path": str(p1),
        }
        state: dict[str, Any] = {
            "run_id": "run-race",
            "repo": str(repo),
            "queue": [item],
        }

        attempts = {"n": 0}
        orig_land = ipd_lifecycle.land_worktree_commit

        def _raced_then_ok(repo_root: Path, landed: str, **kw: Any) -> Any:
            attempts["n"] += 1
            if attempts["n"] == 1:
                # Simulate a peer advancing main before landing so git merge --ff-only races.
                (repo_root / "peer.txt").write_text("peer commit\n", encoding="utf-8")
                _git(repo_root, "add", "peer.txt")
                _git(repo_root, "commit", "-q", "-m", "peer advance")
            return orig_land(repo_root, landed, **kw)

        from agent_workflows import contention_wait

        def _inproc_close(
            write_repo: Path,
            item_path: Path,
            item_id6: str,
            evidence: str,
            message: str,
            **kw: Any,
        ) -> tuple[int, str]:
            argv = [
                "backlog",
                "set",
                item_id6,
                "--status",
                "done",
            ]
            if evidence:
                argv.extend(["--evidence", str(evidence)])
            argv.extend(["--message", message, "--dir", str(write_repo)])
            if kw.get("gate_root") is not None:
                argv.extend(["--gate-dir", str(kw["gate_root"])])
            if kw.get("lane_carrier_ref") is not None:
                argv.extend(["--lane-carrier-ref", kw["lane_carrier_ref"]])
            if kw.get("lane_carrier_path") is not None:
                argv.extend(["--lane-carrier-path", kw["lane_carrier_path"]])
            argv.append("--no-commit")
            rc, out, err = _run_cli(argv)
            return rc, (out + err).strip()

        def _pbc(
            run_d: Path, st: dict[str, Any], it: dict[str, Any], **kw: Any
        ) -> None:
            runner_shared.process_backlog_close(
                run_d,
                st,
                it,
                close_backlog_item=_inproc_close,
                commit_backlog_close=agy_runner.commit_backlog_close,
                run_checked=agy_runner.run_checked,
                host_label="aw agy run",
                **kw,
            )

        with (
            patch.object(
                ipd_lifecycle, "land_worktree_commit", side_effect=_raced_then_ok
            ),
            patch.object(contention_wait, "POLL_SECONDS", 0.01),
        ):
            runner_shared.perform_coordinator_backlog_close(
                run_dir,
                state,
                item,
                process_backlog_close=_pbc,
            )

        # First attempt raced; second attempt restored snapshot, re-closed BOTH items, and landed OK.
        assert attempts["n"] == 2
        assert item["backlog_close"]["closed"] is True
        assert item["backlog_close"]["closed_items"] == [ID_A, ID_B]
        assert item["backlog_close"]["open_items"] == []
        assert item["backlog_close"]["wrote_in"] == "coordinator_worktree"
        assert item["backlog_close"]["landing"]["status"] == ipd_lifecycle.RECONCILED_OK
        for bid in (ID_A, ID_B):
            assert item["backlog_closes"][bid]["closed"] is True
            assert item["backlog_closes"][bid]["wrote_in"] == "coordinator_worktree"
            assert (
                item["backlog_closes"][bid]["landing"]["status"]
                == ipd_lifecycle.RECONCILED_OK
            )
            assert list((repo / ".aw/records/backlog/done").glob(f"*{bid}*"))

    def test_coordinator_refused_rolls_back_only_newly_attempted_items(
        self, tmp_path: Path
    ) -> None:
        repo = _init_repo(tmp_path)
        _add_backlog(repo, ID_A, status="done", slug="ref-a")
        _add_backlog(repo, ID_B, status="graduated", slug="ref-b")
        start_head = _commit_all(repo, "initial before pl8001")
        p1 = _add_plan(
            repo,
            "pl8001",
            status="executed",
            disposition="executed",
            set_id="refset",
            order=1,
            from_backlog=f"{ID_A}, {ID_B}",
            slug="ref",
        )
        prior_commit = _commit_all(repo, "initial with A done")

        run_dir = tmp_path / "run-refused"
        run_dir.mkdir()
        item: dict[str, Any] = {
            "id6": "pl8001",
            "from_backlog": f"{ID_A}, {ID_B}",
            "status": "executed",
            "attempts": [{"starting_head": start_head, "ending_head": prior_commit}],
            "last_plan_path": str(p1),
            "backlog_closes": {
                ID_A: {
                    "item": ID_A,
                    "closed": True,
                    "commit": prior_commit,
                    "wrote_in": "lane",
                    "reason": "all carriers executed",
                },
                ID_B: {
                    "item": ID_B,
                    "closed": False,
                    "wrote_in": "lane",
                    "reason": "deferred",
                },
            },
            "backlog_close": {
                "items": [ID_A, ID_B],
                "closed": False,
                "any_closed": True,
                "closed_items": [ID_A],
                "open_items": [ID_B],
                "commits": [prior_commit],
                "commit": prior_commit,
                "wrote_in": "lane",
                "reason": f"closed 1/2 backlog items ({ID_A}); open: {ID_B}",
            },
        }
        state: dict[str, Any] = {
            "run_id": "run-refused",
            "repo": str(repo),
            "queue": [item],
        }

        refused_landing = ipd_lifecycle.ReconcileLanding(
            ipd_lifecycle.RECONCILED_REFUSED,
            1,
            "local dirty file blocked fast-forward",
            (".aw/records/backlog/graduated/x",),
        )
        with patch.object(
            ipd_lifecycle, "land_worktree_commit", return_value=refused_landing
        ):
            runner_shared.perform_coordinator_backlog_close(
                run_dir,
                state,
                item,
                process_backlog_close=oc_runner.process_backlog_close,
            )

        # ID_A stays closed=True with prior_commit; ONLY ID_B rolls back to closed=False.
        assert item["backlog_closes"][ID_A]["closed"] is True
        assert item["backlog_closes"][ID_A]["commit"] == prior_commit
        assert item["backlog_closes"][ID_B]["closed"] is False
        assert "fast-forward landing refused" in item["backlog_closes"][ID_B]["reason"]
        assert (
            item["backlog_closes"][ID_B]["landing"]["status"]
            == ipd_lifecycle.RECONCILED_REFUSED
        )
        assert item["backlog_close"]["closed"] is False
        assert item["backlog_close"]["any_closed"] is True
        assert item["backlog_close"]["closed_items"] == [ID_A]
        assert item["backlog_close"]["open_items"] == [ID_B]
