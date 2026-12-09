"""Behavioral regression tests for implicit Set-member orchestrator skipping and pre-prompt action legality.

Covers IPD 99guv-xow75 (graduating backlog 27wep-pej15):
1. `runner_shared.implicit_set_member_ids` and `expand_selectors` host wrappers (oc, agy, kiro).
2. Single-Set and multi-Set `--action review --prepare-only` across `oc`, `agy`, and `kiro`:
   - excluding implicit Set-member orchestrators with legality action `orchestrate` or `skip`,
   - keeping `to-review` orchestrators for review without emitting skip notices/events,
   - failing closed when excluding implicit orchestrators leaves zero reviewable items,
   - failing closed on unknown/corrupt orchestrator status,
   - keeping hard legality refusal for explicitly named orchestrators (by ID, path, or Set + ID).
3. Pre-prompt legality ordering across `oc` and `agy` in interactive mode:
   - refusing illegal non-admissible items before the `re-review` confirmation prompt,
   - refusing illegal non-draft items before the `run drafts` confirmation prompt,
   - preserving both interactive prompts on legal selections.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import subprocess
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import runner_shared
from agent_workflows.runners import (
    agy as agy_runipd,
    codex as codex_runipd,
    kiro as kiro_runipd,
    oc as oc_runipd,
)
from tests.record_builder import RecordBuilder
from tests.repo_template import copy_template_repo

_CLI_HOSTS = (("oc", oc_runipd), ("agy", agy_runipd), ("codex", codex_runipd))
_CLI_HOST_MAP = {"oc": oc_runipd, "agy": agy_runipd, "codex": codex_runipd}


def _make_repo(tmp_dir: Path) -> Path:
    repo = tmp_dir / "repo"
    copy_template_repo(repo)
    return repo


def _commit_records(repo: Path, message: str = "add records") -> None:
    subprocess.run(
        ["git", "add", ".aw/records"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-qm", message],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def _plan_body(
    kind: str, setid: str, child_rows: list[tuple[int, str]] | None = None
) -> str:
    rows = child_rows or [(1, "chld01")]
    if kind == "orchestrator":
        e_lines: list[str] = []
        v_lines: list[str] = []
        for idx, (_ord_num, cid) in enumerate(rows, start=1):
            e_lines.extend(
                [
                    f"- [ ] E-{idx:02d} CONFIRM {cid} REACHED executed",
                    "  - Depends on: none",
                    f"  - Expected outcome: child {cid} reached executed.",
                    "  - Execution state: pending",
                ]
            )
            v_lines.extend(
                [
                    f"- [ ] V-{idx:02d} validates E-{idx:02d}",
                    f"  - Required evidence: child {cid} terminal status",
                    "  - Observed evidence:",
                    "  - Result: pending",
                ]
            )
        body_lines = [
            "## Goal",
            "",
            "Exercise runner selection and legality checks.",
            "",
            "## Detailed Implementation Checklist (TODO)",
            "",
            *e_lines,
            "",
            "## Child IPDs, sequence, and dependencies",
            "",
            "| Order | Id | Status | Plan | Depends on |",
            "|---|---|---|---|---|",
        ]
        for ord_num, cid in rows:
            body_lines.append(
                f"| {ord_num:02d} | {cid} | pending | "
                f".aw/records/plans/pending/20261207-{setid}-{ord_num:02d}-{cid}-test-plan.ipd.md | none |"
            )
        body_lines.extend(
            [
                "",
                "## Completion criteria (the whole Set is done only when)",
                "",
                "- All children execute.",
                "",
                "## Cross-IPD validation",
                "",
                "- None.",
                "",
                "## Deferred / out of scope (with reason)",
                "",
                "- None.",
                "",
                "## Scope check",
                "",
                "- None.",
                "",
                "## Required tests / validation",
                "",
                "- None.",
                "",
                "## Open questions",
                "",
                "- None.",
                "",
                "## Validation and cross-check (verify before reporting the Set complete)",
                "",
                *v_lines,
                "",
                "## Approval and execution gate",
                "",
                "- Size assessment: standard",
                "- Cohesion rationale: not required",
            ]
        )
    else:
        body_lines = [
            "## Goal",
            "",
            "Exercise runner selection and legality checks.",
            "",
            "## Detailed Implementation Checklist (TODO)",
            "",
            "- [ ] E-01 Test action item",
            "  - Depends on: none",
            "  - Expected outcome: done",
            "  - Execution state: pending",
            "",
            "## Project conventions discovered (Step 0)",
            "",
            "- None.",
            "",
            "## Findings",
            "",
            "- None.",
            "",
            "## Proposed changes (ordered, validatable)",
            "",
            "- None.",
            "",
            "## Deferred / out of scope (with reason)",
            "",
            "- None.",
            "",
            "## Scope check",
            "",
            "- None.",
            "",
            "## Required tests / validation",
            "",
            "- None.",
            "",
            "## Spec / documentation sync",
            "",
            "- None.",
            "",
            "## Open questions",
            "",
            "- None.",
            "",
            "## Validation and cross-check (verify before reporting done)",
            "",
            "- [ ] V-01 validates E-01",
            "  - Required evidence: test output",
            "  - Observed evidence:",
            "  - Result: pending",
            "",
            "## Approval and execution gate",
            "",
            "- Size assessment: standard",
            "- Cohesion rationale: not required",
        ]
    return "\n".join(body_lines)


def _add_plan(
    repo: Path,
    *,
    id6: str,
    setid: str,
    order: int,
    status: str,
    kind: str = "child",
    disposition: str | None = None,
    slug: str = "test-plan",
    child_rows: list[tuple[int, str]] | None = None,
) -> Path:
    if kind == "orchestrator":
        order = 0
    readiness = "go-pending-approval" if status in ("reviewed", "approved") else None
    approval = "2026-12-07, approved by human" if status == "approved" else None
    history: list[str] = []
    if status == "approved":
        history.append("- 2026-12-07 approved (test): approved")
    if status in ("reviewed", "approved"):
        history.append("- 2026-12-07 /plan-review (test): APPROVE")
    history.append("- 2026-12-07 to-review (test): authored")
    history.append("- 2026-12-07 draft (test): created")

    return Path(
        RecordBuilder(repo).plan(
            id6=id6,
            set=setid,
            order=order,
            when="2026-12-07",
            title=f"Test Plan {id6}",
            slug=slug,
            status=status,
            kind=kind,
            disposition=disposition,
            readiness=readiness,
            approval=approval,
            scope_paths="none",
            item_dependencies="none",
            priority="medium",
            work_kind="feature",
            author="test",
            history=history,
            body=_plan_body(kind, setid, child_rows=child_rows),
            raw_fields={
                "Highest E allocated": f"{len(child_rows):02d}"
                if kind == "orchestrator" and child_rows
                else "01"
            },
        )
    )


def _read_events(run_dir: Path) -> list[dict[str, Any]]:
    ev_path = run_dir / "events.jsonl"
    if not ev_path.is_file():
        return []
    return [
        json.loads(line)
        for line in ev_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _run_dirs(repo: Path) -> list[Path]:
    runs_root = repo / ".aw" / "records" / "runs"
    if not runs_root.is_dir():
        return []
    return sorted(runs_root.glob("run-*"))


def _init_kiro_run(
    repo: Path,
    selectors: list[str],
    *,
    action: str | None = "review",
    yes: bool = False,
    unattended: bool = True,
) -> Path:
    args = argparse.Namespace(
        repo=str(repo),
        selectors=selectors,
        action=action,
        yes=yes,
        unattended=unattended,
        prepare_only=True,
        full_auto=False,
        allow_mixed=False,
        allow_drafts=False,
        with_dependencies=False,
        types=None,
        manifest=None,
        runbook=None,
        run_id=None,
        session=None,
        profile=None,
        model=None,
        effort=None,
        agent=None,
        validate=None,
        output_mode="clean",
        verbosity=0,
        self_finalize=True,
        max_items_per_session=4,
        label=None,
        review_variant=None,
        review_mode="single",
        add_dirs=None,
        allow_red_ci=None,
        allow_failed_checks=None,
        no_color=True,
        color=False,
    )
    return runner_shared.initialize_run_core(
        args,
        host="kiro",
        driver_path=None,
        host_options={},
        labels=runner_shared.KIRO_HOST_LABELS,
        expand_selectors_fn=kiro_runipd.expand_selectors,
        enforce_dependency_preflight_fn=kiro_runipd.enforce_dependency_preflight,
        edge_satisfied_fn=kiro_runipd.edge_satisfied,
        set_plan_approved_fn=kiro_runipd.set_plan_approved,
        announce_run_order_fn=kiro_runipd.announce_run_order,
        is_plan_review_approved_fn=kiro_runipd.is_plan_review_approved,
        run_order_rationale_fn=kiro_runipd.run_order_rationale,
        write_report_fn=kiro_runipd.write_report,
        git_common_dir_fn=kiro_runipd.git_common_dir,
        parse_dependency_token_fn=kiro_runipd.parse_dependency_token,
    )


# --------------------------------------------------------------------------------------
# Group 1: Pure helper tests for implicit_set_member_ids and expand_selectors wrappers
# --------------------------------------------------------------------------------------


@pytest.mark.core
class TestImplicitSetMemberIdsAndExpandSelectors:
    """Validate E-01: shared selector token resolution and implicit Set provenance."""

    def test_set_prefix_multi_set_explicit_and_order_independence(
        self, tmp_path: Path
    ) -> None:
        repo = _make_repo(tmp_path)
        orch_fc = _add_plan(
            repo,
            id6="5n6jm1",
            setid="findcore",
            order=0,
            status="reviewed",
            kind="orchestrator",
            slug="findcore-orch",
            child_rows=[(1, "ixowuu")],
        )
        _add_plan(
            repo,
            id6="ixowuu",
            setid="findcore",
            order=1,
            status="to-review",
            kind="child",
            slug="findcore-child",
        )
        _add_plan(
            repo,
            id6="43bim-tox82",
            setid="repolayout",
            order=0,
            status="reviewed",
            kind="orchestrator",
            slug="repolayout-orch",
            child_rows=[(1, "glwrr8")],
        )
        _add_plan(
            repo,
            id6="glwrr8",
            setid="repolayout",
            order=1,
            status="to-review",
            kind="child",
            slug="repolayout-child",
        )
        _commit_records(repo)

        manifest = runner_shared.build_dynamic_manifest(
            repo, runner_shared.discover_plans(repo)
        )

        # Exact Set selector
        assert runner_shared.implicit_set_member_ids(
            manifest, ["findcore"], repo=repo
        ) == frozenset({"5n6jm1", "ixowuu"})

        # Unique Set prefix selector
        assert runner_shared.implicit_set_member_ids(
            manifest, ["findc"], repo=repo
        ) == frozenset({"5n6jm1", "ixowuu"})

        # Multi-Set selection
        assert runner_shared.implicit_set_member_ids(
            manifest, ["findcore", "repolayout"], repo=repo
        ) == frozenset({"5n6jm1", "ixowuu", "43bim-tox82", "glwrr8"})

        # Explicit id6, canonical id10 (hyphenated and compact), file path, and filename substring
        assert (
            runner_shared.implicit_set_member_ids(manifest, ["5n6jm1"], repo=repo)
            == frozenset()
        )
        assert (
            runner_shared.implicit_set_member_ids(manifest, ["43bim-tox82"], repo=repo)
            == frozenset()
        )
        assert (
            runner_shared.implicit_set_member_ids(manifest, ["43BIMTOX82"], repo=repo)
            == frozenset()
        )
        assert (
            runner_shared.implicit_set_member_ids(
                manifest, [str(orch_fc.relative_to(repo))], repo=repo
            )
            == frozenset()
        )
        assert (
            runner_shared.implicit_set_member_ids(
                manifest, ["findcore-orch"], repo=repo
            )
            == frozenset()
        )

        # Set combined with explicit orchestrator in either order: explicit overrides implicit
        assert runner_shared.implicit_set_member_ids(
            manifest, ["findcore", "5n6jm1"], repo=repo
        ) == frozenset({"ixowuu"})
        assert runner_shared.implicit_set_member_ids(
            manifest, ["5n6jm1", "findcore"], repo=repo
        ) == frozenset({"ixowuu"})
        assert runner_shared.implicit_set_member_ids(
            manifest, ["repolayout", "43BIMTOX82"], repo=repo
        ) == frozenset({"glwrr8"})
        assert runner_shared.implicit_set_member_ids(
            manifest, ["43bim-tox82", "repolayout"], repo=repo
        ) == frozenset({"glwrr8"})

        # Status selectors return empty frozenset
        for status_tok in ("reviews", "review", "to-review", "all"):
            assert (
                runner_shared.implicit_set_member_ids(manifest, [status_tok], repo=repo)
                == frozenset()
            )

        # Synthetic selector token that fails resolution does not raise and adds nothing
        assert runner_shared.implicit_set_member_ids(
            manifest, ["synthetic-unknown-token", "findcore"], repo=repo
        ) == frozenset({"5n6jm1", "ixowuu"})

    def test_expand_selectors_wrappers_preserve_list_return_and_behavior(
        self, tmp_path: Path
    ) -> None:
        repo = _make_repo(tmp_path)
        _add_plan(
            repo,
            id6="5n6jm1",
            setid="findcore",
            order=0,
            status="reviewed",
            kind="orchestrator",
            child_rows=[(1, "ixowuu")],
        )
        _add_plan(
            repo,
            id6="ixowuu",
            setid="findcore",
            order=1,
            status="to-review",
            kind="child",
        )
        _commit_records(repo)
        manifest = runner_shared.build_dynamic_manifest(
            repo, runner_shared.discover_plans(repo)
        )

        shared_res = runner_shared.expand_selectors(
            manifest, ["findcore"], repo=repo, labels=runner_shared.OC_HOST_LABELS
        )
        oc_res = oc_runipd.expand_selectors(manifest, ["findcore"], repo=repo)
        agy_res = agy_runipd.expand_selectors(manifest, ["findcore"], repo=repo)
        kiro_res = kiro_runipd.expand_selectors(manifest, ["findcore"], repo=repo)
        codex_res = codex_runipd.expand_selectors(manifest, ["findcore"], repo=repo)

        for res in (shared_res, oc_res, agy_res, kiro_res, codex_res):
            assert isinstance(res, list)
            assert res == ["5n6jm1", "ixowuu"]


# --------------------------------------------------------------------------------------
# Group 2: Implicit Set orchestrator exclusion under --action review across oc, agy, kiro
# --------------------------------------------------------------------------------------


class TestImplicitSetOrchestratorReview:
    """Validate E-02 across oc, agy, and kiro."""

    @pytest.mark.parametrize("orch_status", ["reviewed", "approved", "executed"])
    @pytest.mark.parametrize("host_name", ["oc", "agy", "kiro", "codex"])
    def test_single_set_skips_implicit_non_reviewable_orchestrator(
        self, tmp_path: Path, host_name: str, orch_status: str
    ) -> None:
        repo = _make_repo(tmp_path)
        _add_plan(
            repo,
            id6="5n6jm1",
            setid="findcore",
            order=0,
            status=orch_status,
            kind="orchestrator",
            disposition="executed" if orch_status == "executed" else None,
            child_rows=[(1, "ixowuu")],
        )
        _add_plan(
            repo,
            id6="ixowuu",
            setid="findcore",
            order=1,
            status="to-review",
            kind="child",
        )
        _commit_records(repo)

        expected_derived = "skip" if orch_status == "executed" else "orchestrate"
        err_buf = io.StringIO()
        with contextlib.redirect_stderr(err_buf):
            if host_name == "kiro":
                run_dir = _init_kiro_run(
                    repo, ["findcore"], action="review", yes=False, unattended=True
                )
            else:
                mod = _CLI_HOST_MAP[host_name]
                rc = mod.main(
                    [
                        "start",
                        "findcore",
                        "--action",
                        "review",
                        "--prepare-only",
                        "--unattended",
                        "--repo",
                        str(repo),
                    ]
                )
                assert rc == 0, err_buf.getvalue()
                dirs = _run_dirs(repo)
                assert len(dirs) == 1
                run_dir = dirs[0]

        state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
        queue = state["queue"]
        assert [item["id6"] for item in queue] == ["ixowuu"]
        assert queue[0]["action"] == "review"
        assert not queue[0].get("rereview")

        stderr_text = err_buf.getvalue()
        assert "5n6jm1" in stderr_text
        assert orch_status in stderr_text
        assert expected_derived in stderr_text
        assert "implicit Set-member orchestrator" in stderr_text

        events = _read_events(run_dir)
        skip_events = [
            ev for ev in events if ev.get("event") == "implicit-orchestrator-skipped"
        ]
        assert len(skip_events) == 1
        assert skip_events[0]["action"] == "review"
        assert skip_events[0]["skipped"] == [
            {
                "id6": "5n6jm1",
                "status": orch_status,
                "action": expected_derived,
                "reason": "implicit-set-orchestrator-not-reviewable",
            }
        ]

    @pytest.mark.parametrize("host_name", ["oc", "agy", "kiro", "codex"])
    def test_multi_set_reproduces_27wep_pej15_and_leaves_plans_byte_identical(
        self, tmp_path: Path, host_name: str
    ) -> None:
        repo = _make_repo(tmp_path)
        p_o1 = _add_plan(
            repo,
            id6="5n6jm1",
            setid="findcore",
            order=0,
            status="reviewed",
            kind="orchestrator",
            child_rows=[(1, "ixowuu"), (2, "i0yy2s")],
        )
        p_c1 = _add_plan(
            repo,
            id6="ixowuu",
            setid="findcore",
            order=1,
            status="reviewed",
            kind="child",
        )
        p_c2 = _add_plan(
            repo,
            id6="i0yy2s",
            setid="findcore",
            order=2,
            status="to-review",
            kind="child",
        )
        p_o2 = _add_plan(
            repo,
            id6="ngnohz",
            setid="repolayout",
            order=0,
            status="reviewed",
            kind="orchestrator",
            child_rows=[(1, "glwrr8"), (2, "ixxin4")],
        )
        p_c3 = _add_plan(
            repo,
            id6="glwrr8",
            setid="repolayout",
            order=1,
            status="reviewed",
            kind="child",
        )
        p_c4 = _add_plan(
            repo,
            id6="ixxin4",
            setid="repolayout",
            order=2,
            status="to-review",
            kind="child",
        )
        _commit_records(repo)

        before_bytes = {p: p.read_bytes() for p in (p_o1, p_c1, p_c2, p_o2, p_c3, p_c4)}

        err_buf = io.StringIO()
        with contextlib.redirect_stderr(err_buf):
            if host_name == "kiro":
                run_dir = _init_kiro_run(
                    repo,
                    ["findcore", "repolayout"],
                    action="review",
                    yes=True,
                    unattended=True,
                )
            else:
                mod = _CLI_HOST_MAP[host_name]
                rc = mod.main(
                    [
                        "start",
                        "findcore",
                        "repolayout",
                        "--action",
                        "review",
                        "--yes",
                        "--prepare-only",
                        "--unattended",
                        "--repo",
                        str(repo),
                    ]
                )
                assert rc == 0, err_buf.getvalue()
                dirs = _run_dirs(repo)
                assert len(dirs) == 1
                run_dir = dirs[0]

        state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
        queue = state["queue"]
        by_id = {item["id6"]: item for item in queue}
        assert set(by_id) == {"ixowuu", "i0yy2s", "glwrr8", "ixxin4"}
        assert "5n6jm1" not in by_id
        assert "ngnohz" not in by_id
        for cid in ("ixowuu", "i0yy2s", "glwrr8", "ixxin4"):
            assert by_id[cid]["action"] == "review"
        assert by_id["ixowuu"].get("rereview") is True
        assert by_id["glwrr8"].get("rereview") is True
        assert not by_id["i0yy2s"].get("rereview")
        assert not by_id["ixxin4"].get("rereview")

        stderr_text = err_buf.getvalue()
        assert "5n6jm1" in stderr_text
        assert "ngnohz" in stderr_text

        skip_events = [
            ev
            for ev in _read_events(run_dir)
            if ev.get("event") == "implicit-orchestrator-skipped"
        ]
        assert len(skip_events) == 1
        assert [s["id6"] for s in skip_events[0]["skipped"]] == ["5n6jm1", "ngnohz"]

        for p, expected in before_bytes.items():
            assert p.read_bytes() == expected

    @pytest.mark.parametrize("host_name", ["oc", "agy", "kiro", "codex"])
    def test_to_review_orchestrator_is_kept_and_emits_no_skip_event(
        self, tmp_path: Path, host_name: str
    ) -> None:
        repo = _make_repo(tmp_path)
        _add_plan(
            repo,
            id6="5n6jm1",
            setid="findcore",
            order=0,
            status="to-review",
            kind="orchestrator",
            child_rows=[(1, "ixowuu")],
        )
        _add_plan(
            repo,
            id6="ixowuu",
            setid="findcore",
            order=1,
            status="to-review",
            kind="child",
        )
        _commit_records(repo)

        err_buf = io.StringIO()
        with contextlib.redirect_stderr(err_buf):
            if host_name == "kiro":
                run_dir = _init_kiro_run(
                    repo, ["findcore"], action="review", yes=False, unattended=True
                )
            else:
                mod = _CLI_HOST_MAP[host_name]
                rc = mod.main(
                    [
                        "start",
                        "findcore",
                        "--action",
                        "review",
                        "--prepare-only",
                        "--unattended",
                        "--repo",
                        str(repo),
                    ]
                )
                assert rc == 0, err_buf.getvalue()
                run_dir = _run_dirs(repo)[0]

        state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
        by_id = {item["id6"]: item for item in state["queue"]}
        assert set(by_id) == {"5n6jm1", "ixowuu"}
        assert by_id["5n6jm1"]["action"] == "review"
        assert by_id["ixowuu"]["action"] == "review"
        assert "implicit Set-member orchestrator" not in err_buf.getvalue()
        assert not [
            ev
            for ev in _read_events(run_dir)
            if ev.get("event") == "implicit-orchestrator-skipped"
        ]

    @pytest.mark.parametrize("case", ["orchestrator_only", "retired_children"])
    @pytest.mark.parametrize("host_name", ["oc", "agy", "kiro", "codex"])
    def test_set_with_no_reviewable_items_after_skip_fails_closed(
        self, tmp_path: Path, host_name: str, case: str
    ) -> None:
        repo = _make_repo(tmp_path)
        _add_plan(
            repo,
            id6="5n6jm1",
            setid="findcore",
            order=0,
            status="approved",
            kind="orchestrator",
            child_rows=[(1, "ixowuu")],
        )
        if case == "retired_children":
            _add_plan(
                repo,
                id6="ixowuu",
                setid="findcore",
                order=1,
                status="superseded",
                kind="child",
                disposition="superseded",
            )
        _commit_records(repo)

        if host_name == "kiro":
            with pytest.raises(runner_shared.DriverError) as exc_info:
                _init_kiro_run(
                    repo, ["findcore"], action="review", yes=True, unattended=True
                )
            msg = str(exc_info.value)
        else:
            mod = _CLI_HOST_MAP[host_name]
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc = mod.main(
                    [
                        "start",
                        "findcore",
                        "--action",
                        "review",
                        "--yes",
                        "--prepare-only",
                        "--unattended",
                        "--repo",
                        str(repo),
                    ]
                )
            assert rc != 0
            msg = err_buf.getvalue()

        assert "5n6jm1" in msg
        assert "approved" in msg
        assert "orchestrate" in msg
        assert "no reviewable items" in msg.lower()
        assert _run_dirs(repo) == []

    @pytest.mark.parametrize("host_name", ["oc", "agy", "kiro", "codex"])
    def test_unknown_status_implicit_orchestrator_fails_closed(
        self, tmp_path: Path, host_name: str
    ) -> None:
        repo = _make_repo(tmp_path)
        orch_path = _add_plan(
            repo,
            id6="5n6jm1",
            setid="findcore",
            order=0,
            status="reviewed",
            kind="orchestrator",
            child_rows=[(1, "ixowuu")],
        )
        _add_plan(
            repo,
            id6="ixowuu",
            setid="findcore",
            order=1,
            status="to-review",
            kind="child",
        )
        # Corrupt the orchestrator's metadata log and front-matter mirror to an unknown status.
        meta_path = repo / ".aw" / "records" / "meta" / "5n6jm1.jsonl"
        meta_text = meta_path.read_text(encoding="utf-8").replace(
            '"reviewed"', '"bogus-status"'
        )
        meta_path.write_text(meta_text, encoding="utf-8")
        orch_text = orch_path.read_text(encoding="utf-8").replace(
            "status: reviewed", "status: bogus-status", 1
        )
        orch_path.write_text(orch_text, encoding="utf-8")
        _commit_records(repo)

        if host_name == "kiro":
            with pytest.raises(runner_shared.DriverError) as exc_info:
                _init_kiro_run(
                    repo, ["findcore"], action="review", yes=True, unattended=True
                )
            msg = str(exc_info.value)
        else:
            mod = _CLI_HOST_MAP[host_name]
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc = mod.main(
                    [
                        "start",
                        "findcore",
                        "--action",
                        "review",
                        "--yes",
                        "--prepare-only",
                        "--unattended",
                        "--repo",
                        str(repo),
                    ]
                )
            assert rc != 0
            msg = err_buf.getvalue()

        assert "5n6jm1" in msg
        assert "undetermined" in msg
        assert "--action review is illegal" in msg
        assert _run_dirs(repo) == []

    @pytest.mark.parametrize(
        "selector_mode", ["id6", "path", "set_plus_id6", "id6_plus_set"]
    )
    @pytest.mark.parametrize("host_name", ["oc", "agy", "kiro", "codex"])
    def test_explicit_orchestrator_still_refused_under_action_review(
        self, tmp_path: Path, host_name: str, selector_mode: str
    ) -> None:
        repo = _make_repo(tmp_path)
        orch_path = _add_plan(
            repo,
            id6="5n6jm1",
            setid="findcore",
            order=0,
            status="reviewed",
            kind="orchestrator",
            child_rows=[(1, "ixowuu")],
        )
        _add_plan(
            repo,
            id6="ixowuu",
            setid="findcore",
            order=1,
            status="to-review",
            kind="child",
        )
        _commit_records(repo)

        rel_orch = str(orch_path.relative_to(repo))
        if selector_mode == "id6":
            selectors = ["5n6jm1"]
        elif selector_mode == "path":
            selectors = [rel_orch]
        elif selector_mode == "set_plus_id6":
            selectors = ["findcore", "5n6jm1"]
        else:
            selectors = ["5n6jm1", "findcore"]

        if host_name == "kiro":
            with pytest.raises(runner_shared.DriverError) as exc_info:
                _init_kiro_run(
                    repo, selectors, action="review", yes=True, unattended=True
                )
            msg = str(exc_info.value)
        else:
            mod = _CLI_HOST_MAP[host_name]
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc = mod.main(
                    [
                        "start",
                        *selectors,
                        "--action",
                        "review",
                        "--yes",
                        "--prepare-only",
                        "--unattended",
                        "--repo",
                        str(repo),
                    ]
                )
            assert rc != 0
            msg = err_buf.getvalue()

        assert "--action review is illegal for 1 selected item(s)" in msg
        assert "5n6jm1" in msg
        assert _run_dirs(repo) == []


# --------------------------------------------------------------------------------------
# Group 3: Pre-prompt legality ordering in interactive mode across oc and agy
# --------------------------------------------------------------------------------------


class TestPrePromptActionLegalityOrdering:
    """Validate E-03: action legality runs before re-review and run drafts prompts."""

    @pytest.mark.parametrize(
        "illegal_kind", ["explicit_orch", "approved_spec", "open_backlog"]
    )
    @pytest.mark.parametrize("host_name,mod", _CLI_HOSTS)
    def test_rereview_prompt_not_called_when_selection_has_illegal_item(
        self, tmp_path: Path, host_name: str, mod: Any, illegal_kind: str
    ) -> None:
        repo = _make_repo(tmp_path)
        _add_plan(
            repo,
            id6="ixowuu",
            setid="findcore",
            order=1,
            status="reviewed",
            kind="child",
        )
        if illegal_kind == "explicit_orch":
            _add_plan(
                repo,
                id6="5n6jm1",
                setid="findcore",
                order=0,
                status="reviewed",
                kind="orchestrator",
                child_rows=[(1, "ixowuu")],
            )
            illegal_id = "5n6jm1"
        elif illegal_kind == "approved_spec":
            RecordBuilder(repo).spec(
                id6="sp1001",
                set="findcore",
                status="approved",
                title="Approved Spec",
            )
            illegal_id = "sp1001"
        else:
            RecordBuilder(repo).backlog(
                id6="bl1001",
                set="findcore",
                status="open",
                summary="Open backlog item",
                priority="medium",
                work_kind="chore",
            )
            illegal_id = "bl1001"
        _commit_records(repo)

        err_buf = io.StringIO()
        with (
            mock.patch.object(runner_shared, "is_interactive_run", return_value=True),
            mock.patch.object(
                runner_shared, "prompt_for_gate_phrase", return_value="re-review"
            ) as mock_prompt,
            contextlib.redirect_stderr(err_buf),
        ):
            rc = mod.main(
                [
                    "start",
                    "ixowuu",
                    illegal_id,
                    "--action",
                    "review",
                    "--prepare-only",
                    "--repo",
                    str(repo),
                ]
            )

        assert rc != 0
        mock_prompt.assert_not_called()
        assert "--action review is illegal for 1 selected item(s)" in err_buf.getvalue()
        assert illegal_id in err_buf.getvalue()
        assert _run_dirs(repo) == []

    @pytest.mark.parametrize("host_name,mod", _CLI_HOSTS)
    def test_interactive_set_review_skips_orchestrator_then_prompts_once_for_rereview(
        self, tmp_path: Path, host_name: str, mod: Any
    ) -> None:
        repo = _make_repo(tmp_path)
        _add_plan(
            repo,
            id6="5n6jm1",
            setid="findcore",
            order=0,
            status="reviewed",
            kind="orchestrator",
            child_rows=[(1, "ixowuu")],
        )
        _add_plan(
            repo,
            id6="ixowuu",
            setid="findcore",
            order=1,
            status="reviewed",
            kind="child",
        )
        _commit_records(repo)

        err_buf = io.StringIO()
        with (
            mock.patch.object(runner_shared, "is_interactive_run", return_value=True),
            mock.patch.object(
                runner_shared, "prompt_for_gate_phrase", return_value="re-review"
            ) as mock_prompt,
            contextlib.redirect_stderr(err_buf),
        ):
            rc = mod.main(
                [
                    "start",
                    "findcore",
                    "--action",
                    "review",
                    "--prepare-only",
                    "--repo",
                    str(repo),
                ]
            )

        assert rc == 0, err_buf.getvalue()
        mock_prompt.assert_called_once()
        prompt_text = mock_prompt.call_args[0][0]
        assert "ixowuu" in prompt_text
        assert "5n6jm1" not in prompt_text
        assert "5n6jm1" in err_buf.getvalue()
        assert "implicit Set-member orchestrator" in err_buf.getvalue()

        dirs = _run_dirs(repo)
        assert len(dirs) == 1
        state = json.loads((dirs[0] / "state.json").read_text(encoding="utf-8"))
        assert [item["id6"] for item in state["queue"]] == ["ixowuu"]
        assert state["queue"][0]["action"] == "review"
        assert state["queue"][0].get("rereview") is True
        skip_events = [
            ev
            for ev in _read_events(dirs[0])
            if ev.get("event") == "implicit-orchestrator-skipped"
        ]
        assert len(skip_events) == 1
        assert [s["id6"] for s in skip_events[0]["skipped"]] == ["5n6jm1"]

    @pytest.mark.parametrize("host_name,mod", _CLI_HOSTS)
    def test_all_action_review_refuses_before_run_drafts_prompt(
        self, tmp_path: Path, host_name: str, mod: Any
    ) -> None:
        repo = _make_repo(tmp_path)
        _add_plan(
            repo,
            id6="drf001",
            setid="draftset",
            order=1,
            status="draft",
            kind="child",
        )
        _add_plan(
            repo,
            id6="app001",
            setid="draftset",
            order=2,
            status="approved",
            kind="child",
        )
        _commit_records(repo)

        err_buf = io.StringIO()
        with (
            mock.patch.object(runner_shared, "is_interactive_run", return_value=True),
            mock.patch.object(
                runner_shared, "prompt_for_gate_phrase", return_value="run drafts"
            ) as mock_prompt,
            contextlib.redirect_stderr(err_buf),
        ):
            rc = mod.main(
                [
                    "start",
                    "all",
                    "--action",
                    "review",
                    "--prepare-only",
                    "--repo",
                    str(repo),
                ]
            )

        assert rc != 0
        mock_prompt.assert_not_called()
        assert "--action review is illegal for 1 selected item(s)" in err_buf.getvalue()
        assert "app001" in err_buf.getvalue()
        assert _run_dirs(repo) == []

    @pytest.mark.parametrize("host_name,mod", _CLI_HOSTS)
    def test_all_action_execute_still_prompts_run_drafts_and_prepares_approved_on_decline(
        self, tmp_path: Path, host_name: str, mod: Any
    ) -> None:
        repo = _make_repo(tmp_path)
        _add_plan(
            repo,
            id6="drf001",
            setid="draftset",
            order=1,
            status="draft",
            kind="child",
        )
        _add_plan(
            repo,
            id6="app001",
            setid="draftset",
            order=2,
            status="approved",
            kind="child",
        )
        _commit_records(repo)

        err_buf = io.StringIO()
        with (
            mock.patch.object(runner_shared, "is_interactive_run", return_value=True),
            mock.patch.object(
                runner_shared, "prompt_for_gate_phrase", return_value="no"
            ) as mock_prompt,
            contextlib.redirect_stderr(err_buf),
        ):
            rc = mod.main(
                [
                    "start",
                    "all",
                    "--action",
                    "execute",
                    "--prepare-only",
                    "--repo",
                    str(repo),
                ]
            )

        assert rc == 0, err_buf.getvalue()
        mock_prompt.assert_called_once()
        assert "run drafts" in mock_prompt.call_args[0][0]
        dirs = _run_dirs(repo)
        assert len(dirs) == 1
        state = json.loads((dirs[0] / "state.json").read_text(encoding="utf-8"))
        assert [item["id6"] for item in state["queue"]] == ["app001"]
        assert state["queue"][0]["action"] == "execute"
