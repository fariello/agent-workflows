"""Behavioral tests for first-class human-gated (attended: required) plans and drain bug fixes.

Covers:
1. CLI mutation support: `aw ipd set --attended required|-` and `aw set --attended required|-`
   (including status-omitted single selector, persistence on no-op status, --dry-run,
   idempotency, invalid value refusal, non-plan refusal, --message note, and
   `aw ipd lint` / `aw check meta` cleanliness).
2. `aw attention` / `aw att` / `aw next` and `aw ipd board`:
   - human table, markdown, --format json (schema_version 7), --agent
   - [attended] badges and legend
   - Set orchestrator [waits-attended: ...] indicator when all remaining open children are attended
   - --attended and --no-attended filters
   - `aw attention --check` cleanliness
3. `aw exec --prepare-only` / runner `--prepare-only` reflecting attended holds in both
   unattended (`needs-input (attended)`) and interactive (`attended`) preview outputs and `--agent`.
4. Regression tests for the five related autonomous-drain bugs:
   - Bug 1: `awaiting-human` execute lane recognized as `attention.lane-awaiting-human` (`info`)
     instead of failing `aw attention --check` with `attention.lane-stranded`.
   - Bug 2: `aw exec <setid>` (`--action execute`) skips already-executed implicit Set siblings
     while failing closed on explicitly named executed plans or all-executed Sets.
   - Bug 3: `SPEC EDITS THIS RUN` (`spec_edit_record`) matches declared spec glob/pathspecs with
     `ipd_lifecycle._scope_match` instead of literal comparison.
   - Bug 4: `classify_unclosed` / `render_unclosed_report` omits backlog items closed later in the
     same run or already `done` on disk.
   - Bug 5: `aw lanes prune --include-unrecorded [--apply]` safely prunes clean, dead-PID,
     verified-merged unrecorded lanes while refusing dirty or unmerged ones.
"""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    artifact_meta,
    attention,
    cli,
    ipd_lint,
    lane_containment,
    lanes_cli,
    runner_shared,
    term,
    worktree_lease,
)
from agent_workflows.runners import oc as oc_runipd
from tests.record_builder import RecordBuilder


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )


def _init_log_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "commit.gpgsign", "false")
    _git(repo, "branch", "-M", "main")
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n__pycache__/\n",
        encoding="utf-8",
    )
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"schema_version": 2, "metadata_schema": 2}, indent=2) + "\n",
        encoding="utf-8",
    )
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "executed").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "specs" / "draft").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "backlog" / "open").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "backlog" / "done").mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    return repo


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _build_conformant_plan(
    repo: Path,
    *,
    id6: str,
    set_id: str = "demo",
    order: int = 1,
    kind: str = "child",
    status: str = "approved",
    attended: str | None = None,
    scope_paths: str = "README.md",
    disposition: str | None = None,
    readiness: str | None = None,
    item_dependencies: str = "none",
    extra_child_table: str = "",
) -> Path:
    rb = RecordBuilder(repo)
    kwargs: dict[str, Any] = {
        "id6": id6,
        "set": set_id,
        "order": order,
        "kind": kind,
        "title": f"Plan {id6}",
        "slug": f"plan-{id6}",
        "status": status,
        "priority": "high",
        "work_kind": "feature",
        "scope_paths": scope_paths,
        "item_dependencies": item_dependencies,
        "when": "2026-12-08",
    }
    if readiness is not None:
        kwargs["readiness"] = readiness
    if status == "approved":
        kwargs["approval"] = "2026-12-08, human: approved"
    if attended is not None:
        kwargs["attended"] = attended
    if disposition is not None:
        kwargs["disposition"] = disposition
    if extra_child_table:
        kwargs["body"] = (
            f"# IPD: Plan {id6}\n\n"
            "## Goal\n\nOrchestrate set.\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            "- [ ] E-01 Execute child plans in order.\n\n"
            "## Child IPDs, sequence, and dependencies\n\n"
            f"{extra_child_table}\n"
            "## Completion criteria (the whole Set is done only when)\n\nAll children done.\n\n"
            "## Cross-IPD validation\n\nRun pytest.\n\n"
            "## Deferred / out of scope (with reason)\n\nNone.\n\n"
            "## Scope check\n\nWithin scope.\n\n"
            "## Required tests / validation\n\npytest\n\n"
            "## Open questions\n\nNone.\n\n"
            "## Validation and cross-check (verify before reporting the Set complete)\n\n"
            "- [ ] V-01 Verify all child plans executed.\n\n"
            "## Approval and execution gate\n\nApproved.\n"
        )
    p = rb.plan(**kwargs)
    assert isinstance(p, Path)
    return p


# =============================================================================
# 1. CLI mutation support: `aw ipd set --attended` and `aw set --attended`
# =============================================================================


def test_ipd_set_attended_lifecycle_and_validation(tmp_path: Path) -> None:
    repo = _init_log_repo(tmp_path, "attended_set")
    plan = _build_conformant_plan(repo, id6="att101", status="approved")
    ctx = artifact_meta.legacy_context(repo)

    # Invalid value fails closed (exit 2) before writing anything.
    rc_bad, _out_bad, _err_bad = _run_cli(
        [
            "ipd",
            "set",
            "approved",
            "att101",
            "--attended",
            "sometimes",
            "--yes",
            "--dir",
            str(repo),
        ]
    )
    assert rc_bad == 2
    assert (
        artifact_meta.read("att101", project_context=ctx).fields.get("attended") is None
    )

    # --dry-run does not mutate the metadata log.
    rc_dry, _out_dry, _err_dry = _run_cli(
        [
            "ipd",
            "set",
            "--attended",
            "required",
            "att101",
            "--dry-run",
            "--dir",
            str(repo),
        ]
    )
    assert rc_dry == 0
    assert (
        artifact_meta.read("att101", project_context=ctx).fields.get("attended") is None
    )

    # Status-omitted single selector sets attended: required and persists on no-op status.
    rc_set, _out_set, _err_set = _run_cli(
        [
            "ipd",
            "set",
            "--attended",
            "required",
            "att101",
            "--message",
            "needs interactive sign-off",
            "--yes",
            "--no-commit",
            "--dir",
            str(repo),
        ]
    )
    assert rc_set == 0
    st = artifact_meta.read("att101", project_context=ctx)
    assert st.status == "approved"
    assert st.fields.get("attended") == "required"
    hist_after_set = artifact_meta.history("att101", project_context=ctx)
    assert any(
        "needs interactive sign-off" in str(ev.get("message") or "")
        for ev in hist_after_set
    )

    # Idempotency: re-setting attended: required without a new message adds no new events.
    event_count_before = len(hist_after_set)
    rc_idem, _out_idem, _err_idem = _run_cli(
        [
            "ipd",
            "set",
            "approved",
            "att101",
            "--attended",
            "required",
            "--yes",
            "--no-commit",
            "--dir",
            str(repo),
        ]
    )
    assert rc_idem == 0
    assert (
        len(artifact_meta.history("att101", project_context=ctx)) == event_count_before
    )

    # Lint and `aw check meta` remain clean.
    lint_res = ipd_lint.lint_file(plan)
    assert not [d for d in lint_res.diagnostics if d.code == "IPD-M104"]
    rc_meta, _out_meta, _err_meta = _run_cli(["check", "meta", "--dir", str(repo)])
    assert rc_meta == 0

    # Clear with `--attended -` (status-omitted spelling).
    rc_clr, _out_clr, _err_clr = _run_cli(
        [
            "ipd",
            "set",
            "--attended",
            "-",
            "att101",
            "--message",
            "now runnable headless",
            "--yes",
            "--no-commit",
            "--dir",
            str(repo),
        ]
    )
    assert rc_clr == 0
    st_cleared = artifact_meta.read("att101", project_context=ctx)
    assert st_cleared.status == "approved"
    assert st_cleared.fields.get("attended") is None

    # Idempotency on clear: clearing when already unset writes no extra event.
    count_after_clr = len(artifact_meta.history("att101", project_context=ctx))
    rc_clr2, _out_clr2, _err_clr2 = _run_cli(
        [
            "ipd",
            "set",
            "approved",
            "att101",
            "--attended",
            "-",
            "--yes",
            "--no-commit",
            "--dir",
            str(repo),
        ]
    )
    assert rc_clr2 == 0
    assert len(artifact_meta.history("att101", project_context=ctx)) == count_after_clr

    # `aw set` targeting a plan works; targeting a non-plan (spec) refuses at exit 2.
    rc_awset, _o, _e = _run_cli(
        [
            "set",
            "approved",
            "att101",
            "--attended",
            "required",
            "--yes",
            "--no-commit",
            "--dir",
            str(repo),
        ]
    )
    assert rc_awset == 0
    assert (
        artifact_meta.read("att101", project_context=ctx).fields.get("attended")
        == "required"
    )

    RecordBuilder(repo).spec(
        id6="spc101",
        set="demo",
        order=1,
        slug="sample",
        title="Sample Spec",
        status="draft",
        when="2026-12-08",
    )
    rc_nonplan, _o2, _e2 = _run_cli(
        [
            "set",
            "draft",
            "spc101",
            "--attended",
            "required",
            "--yes",
            "--no-commit",
            "--dir",
            str(repo),
        ]
    )
    assert rc_nonplan == 2


# =============================================================================
# 2. `aw att -t plan` (table, markdown, json, agent, filters) and `aw ipd board`
# =============================================================================


def test_attention_and_ipd_board_surface_attended_plans_and_orchestrators(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path, "attended_view")

    # Set `gated`: Order 00 orchestrator + Order 01 attended: required (no unattended children left).
    _build_conformant_plan(
        repo,
        id6="orc100",
        set_id="gated",
        order=0,
        kind="orchestrator",
        status="approved",
    )
    _build_conformant_plan(
        repo,
        id6="chl101",
        set_id="gated",
        order=1,
        kind="child",
        status="approved",
        attended="required",
    )

    # Set `mixed`: Order 00 orchestrator + Order 01 attended + Order 02 unattended.
    # Orchestrator still has an unattended-runnable child so it must NOT show waits-attended.
    _build_conformant_plan(
        repo,
        id6="orc200",
        set_id="mixed",
        order=0,
        kind="orchestrator",
        status="approved",
    )
    _build_conformant_plan(
        repo,
        id6="chl201",
        set_id="mixed",
        order=1,
        kind="child",
        status="approved",
        attended="required",
    )
    _build_conformant_plan(
        repo,
        id6="chl202",
        set_id="mixed",
        order=2,
        kind="child",
        status="approved",
    )

    # 2a. `aw att -t plan --format json`
    rc_json, out_json, _ = _run_cli(
        ["att", "-t", "plan", "--format", "json", "--dir", str(repo)]
    )
    assert rc_json == 0
    payload = json.loads(out_json)
    assert payload["schema_version"] == attention.SCHEMA_VERSION
    assert payload["valid"] is True
    by_id = {it["id"]: it for it in payload["items"]}
    assert by_id["chl101"]["attended"] == "required"
    assert by_id["chl101"]["attended_waiting_on"] == []
    assert by_id["orc100"]["attended"] is None
    assert by_id["orc100"]["attended_waiting_on"] == ["chl101"]
    assert by_id["chl201"]["attended"] == "required"
    assert by_id["chl202"]["attended"] is None
    assert by_id["orc200"]["attended_waiting_on"] == []

    # 2b. `aw att -t plan` human compact table (with legend) and list view
    rc_tbl, out_tbl, _ = _run_cli(["att", "-t", "plan", "--color", "--dir", str(repo)])
    assert rc_tbl == 0
    plain_tbl = term.strip_ansi(out_tbl)
    assert "[attended]" in plain_tbl
    assert "[waits-attended: chl101]" in plain_tbl
    assert "legend: [attended]" in plain_tbl
    assert "legend: [waits-attended:" in plain_tbl

    # 2c. `aw att -t plan --format markdown`
    rc_md, out_md, _ = _run_cli(
        ["att", "-t", "plan", "--format", "markdown", "--dir", str(repo)]
    )
    assert rc_md == 0
    assert "[attended]" in out_md
    assert "[waits-attended: chl101]" in out_md

    # 2d. `aw att -t plan --agent` (compact evidence + `--json` item payload)
    rc_ag, out_ag, _ = _run_cli(["att", "-t", "plan", "--agent", "--dir", str(repo)])
    assert rc_ag == 0
    ag_rec = json.loads(out_ag.strip().splitlines()[-1])
    assert "attended-plans:2" in ag_rec["evidence"]
    assert "attended-waiting-on:1" in ag_rec["evidence"]

    rc_jflag, out_jflag, _ = _run_cli(
        ["att", "-t", "plan", "--json", "--dir", str(repo)]
    )
    assert rc_jflag == 0
    jflag_items = {it["id"]: it for it in json.loads(out_jflag)["items"]}
    assert jflag_items["chl101"]["attended"] == "required"
    assert jflag_items["orc100"]["attended_waiting_on"] == ["chl101"]

    # 2e. `--attended` and `--no-attended` filters
    rc_only, out_only, _ = _run_cli(
        ["att", "-t", "plan", "--attended", "--format", "json", "--dir", str(repo)]
    )
    assert rc_only == 0
    only_ids = {it["id"] for it in json.loads(out_only)["items"]}
    assert only_ids == {"chl101", "orc100", "chl201"}

    rc_no, out_no, _ = _run_cli(
        ["att", "-t", "plan", "--no-attended", "--format", "json", "--dir", str(repo)]
    )
    assert rc_no == 0
    no_ids = {it["id"] for it in json.loads(out_no)["items"]}
    assert no_ids == {"chl202", "orc200"}

    # 2f. `aw attention --check` remains clean (exit 0)
    rc_chk, _o_chk, _e_chk = _run_cli(["attention", "--check", "--dir", str(repo)])
    assert rc_chk == 0

    # 2g. `aw ipd board` (human, --json, --attended, --no-attended)
    rc_brd, out_brd, _ = _run_cli(["ipd", "board", "--no-color", "--dir", str(repo)])
    assert rc_brd == 0
    assert "[attended]" in out_brd

    rc_brd_j, out_brd_j, _ = _run_cli(["ipd", "board", "--json", "--dir", str(repo)])
    assert rc_brd_j == 0
    brd_plans = json.loads(out_brd_j)["data"]["plans"]
    by_name = {Path(p["path"]).name: p for p in brd_plans}
    assert any(
        "chl101" in name and p["attended"] == "required" for name, p in by_name.items()
    )
    assert any(
        "chl202" in name and p["attended"] is None for name, p in by_name.items()
    )

    rc_brd_att, out_brd_att, _ = _run_cli(
        ["ipd", "board", "--attended", "--json", "--dir", str(repo)]
    )
    assert rc_brd_att == 0
    assert all(
        p["attended"] == "required" for p in json.loads(out_brd_att)["data"]["plans"]
    )
    assert len(json.loads(out_brd_att)["data"]["plans"]) == 2

    rc_brd_un, out_brd_un, _ = _run_cli(
        ["ipd", "board", "--no-attended", "--json", "--dir", str(repo)]
    )
    assert rc_brd_un == 0
    assert all(p["attended"] is None for p in json.loads(out_brd_un)["data"]["plans"])


# =============================================================================
# 3. `--prepare-only` reflects `attended: required` accurately
# =============================================================================


def test_prepare_only_displays_attended_hold_and_interactive_status(
    tmp_path: Path,
) -> None:
    from tests.test_attended_session import _attended_repo

    repo = _attended_repo(tmp_path)

    # 3a. Unattended / headless `--prepare-only` displays `needs-input (attended)` (not plain `queued`)
    out_unatt = io.StringIO()
    with mock.patch.object(term, "is_interactive", return_value=False), redirect_stdout(
        out_unatt
    ):
        rc_u = oc_runipd.main(
            [
                "start",
                "att004",
                "--action",
                "execute",
                "--unattended",
                "--prepare-only",
                "--repo",
                str(repo),
            ]
        )
    assert rc_u == 0
    rendered_u = out_unatt.getvalue()
    assert "needs-input (attended)" in rendered_u
    assert "Attended: required" in rendered_u
    assert "aw work begin att004" in rendered_u

    # 3b. Interactive terminal `--prepare-only` displays `attended` (not plain `queued`)
    out_inter = io.StringIO()
    with mock.patch.object(term, "is_interactive", return_value=True), redirect_stdout(
        out_inter
    ):
        rc_i = oc_runipd.main(
            [
                "start",
                "att004",
                "--action",
                "execute",
                "--prepare-only",
                "--repo",
                str(repo),
            ]
        )
    assert rc_i == 0
    rendered_i = out_inter.getvalue()
    assert "attended" in rendered_i
    assert "attended-session-required" in rendered_i

    # 3c. `--prepare-only --agent` reports attended_items in the JSONL record
    out_ag = io.StringIO()
    err_ag = io.StringIO()
    with mock.patch.object(term, "is_interactive", return_value=False), redirect_stdout(
        out_ag
    ), redirect_stderr(err_ag):
        rc_ag = oc_runipd.main(
            [
                "start",
                "att004",
                "--action",
                "execute",
                "--unattended",
                "--prepare-only",
                "--agent",
                "--repo",
                str(repo),
            ]
        )
    assert rc_ag == 0
    rec = json.loads(out_ag.getvalue().strip().splitlines()[-1])
    assert rec["attended_items"] == [
        {
            "id6": "att004",
            "status": "not-run",
            "attended": True,
            "needs_input": True,
            "refusal_code": runner_shared.ATTENDED_REQUIRED_CODE,
        }
    ]


# =============================================================================
# 4. Related Bug 1: `awaiting-human` execute lane NOT flagged as lane-stranded
# =============================================================================


def test_bug1_awaiting_human_execute_lane_does_not_fail_attention_check(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path, "bug1_awaiting")
    _build_conformant_plan(
        repo, id6="awh001", set_id="qpark", order=1, status="approved"
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add plan")

    # Allocate a lane on aw/lane/awh001 with an unmerged commit (simulating an execute turn
    # that parked awaiting human answer).
    handle = worktree_lease.allocate_worktree(repo, "awh001")
    worktree_lease.clear_lane_owner(repo, "awh001")
    (handle.path / "work.txt").write_text("in progress\n", encoding="utf-8")
    _git(handle.path, "add", "work.txt")
    _git(handle.path, "commit", "-qm", "wip before question")

    run_id = "run-20261208T120000Z-12345"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "answers.md").write_text(
        "# Answers\n\n- Q1: pending\n", encoding="utf-8"
    )
    state = {
        "run_id": run_id,
        "repo": str(repo),
        "queue": [
            {
                "id6": "awh001",
                "status": runner_shared.AWAITING_HUMAN_STATUS,
                "needs_input": True,
                "preserved_worktree": str(handle.path),
                "preserved_branch": handle.branch,
                "preserved_lane_id": handle.lane_id,
                "preserved_base": handle.base_commit,
                "preserved_retention_reasons": [
                    lane_containment.RETENTION_AWAITING_HUMAN
                ],
                "attempts": [
                    {
                        "number": 1,
                        "worktree": str(handle.path),
                        "worktree_branch": handle.branch,
                        "worktree_lane_id": handle.lane_id,
                        "worktree_base": handle.base_commit,
                    }
                ],
            }
        ],
    }
    (run_dir / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")

    # `aw attention --check` must exit 0 (info notice, NOT attention.lane-stranded error).
    rc_chk, out_chk, _ = _run_cli(["attention", "--check", "--dir", str(repo)])
    assert rc_chk == 0, out_chk
    assert attention.LANE_STRANDED_RULE not in out_chk
    assert attention.LANE_AWAITING_HUMAN_RULE in out_chk
    assert f"aw runs answer {run_id}" in out_chk
    assert "aw oc integrate" not in out_chk

    # JSON view reports valid: true with rule attention.lane-awaiting-human.
    rc_j, out_j, _ = _run_cli(["attention", "--format", "json", "--dir", str(repo)])
    assert rc_j == 0
    payload = json.loads(out_j)
    assert payload["valid"] is True
    assert any(
        entry["rule"] == attention.LANE_AWAITING_HUMAN_RULE
        for entry in payload["stranded_lanes"]
    )


# =============================================================================
# 5. Related Bug 2: `aw exec <setid>` skips already-executed Set siblings
# =============================================================================


def test_bug2_action_execute_skips_implicit_already_executed_set_siblings(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path, "bug2_set_exec")
    # Set `drainset`: Order 01 is already executed; Orders 02 and 03 are approved.
    _build_conformant_plan(
        repo,
        id6="drn001",
        set_id="drainset",
        order=1,
        status="executed",
        disposition="executed",
        readiness="go-pending-approval",
    )
    _build_conformant_plan(
        repo,
        id6="drn002",
        set_id="drainset",
        order=2,
        status="approved",
        readiness="go-pending-approval",
        item_dependencies="executed:drn001",
    )
    _build_conformant_plan(
        repo,
        id6="drn003",
        set_id="drainset",
        order=3,
        status="approved",
        readiness="go-pending-approval",
        item_dependencies="executed:drn002",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "drainset plans")

    # Selecting by Set ID under `--action execute` succeeds and skips already-executed drn001.
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = oc_runipd.main(
            [
                "start",
                "drainset",
                "--action",
                "execute",
                "--full-auto",
                "--prepare-only",
                "--repo",
                str(repo),
            ]
        )
    assert rc == 0, f"stdout={out.getvalue()}\nstderr={err.getvalue()}"
    assert "drn001" in err.getvalue()
    assert "already-executed" in err.getvalue()
    assert "drn002" in out.getvalue()
    assert "drn003" in out.getvalue()

    # Explicitly naming an already-executed plan ID still fails closed at exit 2 with `-s approved` hint.
    out_exp = io.StringIO()
    err_exp = io.StringIO()
    with redirect_stdout(out_exp), redirect_stderr(err_exp):
        rc_exp = oc_runipd.main(
            [
                "start",
                "drn001",
                "--action",
                "execute",
                "--full-auto",
                "--prepare-only",
                "--repo",
                str(repo),
            ]
        )
    assert rc_exp == 2
    assert "-s approved" in err_exp.getvalue()


# =============================================================================
# 6. Related Bug 3: `SPEC EDITS THIS RUN` uses glob/pathspec matching
# =============================================================================


def test_bug3_spec_edit_record_matches_declared_globs(tmp_path: Path) -> None:
    repo = _init_log_repo(tmp_path, "bug3_spec_glob")
    glob_pat = (
        ".aw/records/specs/**/*40buk-fiw66-veraclavis-better-auth-specification.spec.md"
    )
    actual_spec = (
        ".aw/records/specs/draft/"
        "20261115-veraclisauth-01-40buk-fiw66-veraclavis-better-auth-specification.spec.md"
    )
    unrelated_spec = ".aw/records/specs/draft/20261115-other-01-99zzz-other.spec.md"

    plan = _build_conformant_plan(
        repo,
        id6="spg001",
        set_id="specglob",
        order=1,
        status="approved",
        scope_paths=glob_pat,
    )

    # Matching concrete path in reasons + glob pattern in acks must NOT produce false positives.
    rec_clean = runner_shared.spec_edit_record(
        plan,
        reasons={actual_spec: "widened or reconciled"},
        acks={glob_pat: "auto-ack"},
        state=runner_shared.SPEC_RECONCILED,
        repo=repo,
    )
    assert rec_clean["declared"] == [glob_pat]
    assert rec_clean["modified_not_declared"] == []
    assert rec_clean["declared_not_modified"] == []

    # A genuinely undeclared spec edit is still reported as modified_not_declared.
    rec_undeclared = runner_shared.spec_edit_record(
        plan,
        reasons={unrelated_spec: "unexpected edit"},
        acks={glob_pat: "unmodified"},
        state=runner_shared.SPEC_RECONCILED,
        repo=repo,
    )
    assert rec_undeclared["modified_not_declared"] == [unrelated_spec]
    assert rec_undeclared["declared_not_modified"] == [glob_pat]


# =============================================================================
# 7. Related Bug 4: Stale `Backlog items still open` pruned after Set closeout
# =============================================================================


def test_bug4_classify_unclosed_prunes_items_closed_later_in_same_run_or_on_disk(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path, "bug4_backlog")

    # Case A: Child 1 got intermediate waiting-on-carriers, Orchestrator closed it later in the SAME run.
    state_same_run = {
        "run_id": "run-20261208T120000Z-99999",
        "repo": str(repo),
        "queue": [
            {
                "id6": "chl001",
                "from_backlog": "bkl001",
                "status": "executed",
                "backlog_close": {
                    "closed": False,
                    "reason": "IPD carrier(s) not executed: chl002, orc000",
                },
            },
            {
                "id6": "chl002",
                "from_backlog": "bkl001",
                "status": "executed",
                "backlog_close": {
                    "closed": False,
                    "reason": "IPD carrier(s) not executed: orc000",
                },
            },
            {
                "id6": "orc000",
                "from_backlog": "bkl001",
                "status": "executed",
                "backlog_close": {"closed": True, "reason": "all carriers executed"},
            },
        ],
    }
    assert runner_shared.classify_unclosed(state_same_run) == []
    assert runner_shared.render_unclosed_report(state_same_run) == ""

    # Case B: Backlog item is already `done` on disk even if only child 1 recorded a refusal.
    RecordBuilder(repo).backlog(
        id6="bkl002",
        set="donebkl",
        order=1,
        slug="closed-on-disk",
        summary="Already closed on disk",
        status="done",
        priority="medium",
        work_kind="feature",
        when="2026-12-08",
    )
    state_on_disk = {
        "run_id": "run-20261208T120001Z-99999",
        "repo": str(repo),
        "queue": [
            {
                "id6": "chl009",
                "from_backlog": "bkl002",
                "status": "executed",
                "backlog_close": {
                    "closed": False,
                    "reason": "IPD carrier(s) not executed: orc009",
                },
            }
        ],
    }
    assert runner_shared.classify_unclosed(state_on_disk) == []
    assert runner_shared.render_unclosed_report(state_on_disk) == ""


# =============================================================================
# 8. Related Bug 5: `aw lanes prune --include-unrecorded` for clean merged lanes
# =============================================================================


def test_bug5_lanes_prune_include_unrecorded_safe_and_selective(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_log_repo(tmp_path, "bug5_lanes")
    monkeypatch.chdir(repo)

    # 1. Clean, merged, dead-PID unrecorded lane (simulating audit-* worktree).
    h_clean = worktree_lease.allocate_worktree(repo, "audit-clean1")
    worktree_lease.clear_lane_owner(repo, "audit-clean1")
    assert h_clean.path.is_dir()

    # 2. Unrecorded lane with unmerged commit -> MUST NOT be pruned even with --include-unrecorded.
    h_unmerged = worktree_lease.allocate_worktree(repo, "audit-unm1")
    worktree_lease.clear_lane_owner(repo, "audit-unm1")
    (h_unmerged.path / "unmerged.txt").write_text("keep me\n", encoding="utf-8")
    _git(h_unmerged.path, "add", "unmerged.txt")
    _git(h_unmerged.path, "commit", "-qm", "unmerged work")

    # 3. Unrecorded lane with dirty tree -> MUST NOT be pruned even with --include-unrecorded.
    h_dirty = worktree_lease.allocate_worktree(repo, "audit-dirty1")
    worktree_lease.clear_lane_owner(repo, "audit-dirty1")
    (h_dirty.path / "README.md").write_text("dirty\n", encoding="utf-8")

    # Default `aw lanes prune` keeps all three as `keep: no run record` and hints --include-unrecorded.
    rc_def, out_def, _ = _run_cli(["lanes", "prune", "--no-color"])
    assert rc_def == 0
    assert "keep: no run record" in out_def
    assert "--include-unrecorded" in out_def

    # Dry-run with `--include-unrecorded` marks ONLY audit-clean1 removable.
    rows = lanes_cli.collect_lane_rows(repo, include_unrecorded=True)
    by_lane = {r.lane: r.verdict for r in rows}
    assert by_lane["audit-clean1"] == "removable"
    assert by_lane["audit-unm1"] == "keep: no run record"
    assert by_lane["audit-dirty1"] == "keep: no run record"

    # `--include-unrecorded --apply` removes ONLY audit-clean1, preserving unmerged and dirty lanes.
    rc_app, out_app, _ = _run_cli(
        [
            "lanes",
            "prune",
            "--include-unrecorded",
            "--apply",
            "--no-color",
        ]
    )
    assert rc_app == 0, out_app
    assert not h_clean.path.exists()
    assert _git(repo, "branch", "--list", h_clean.branch).stdout.strip() == ""
    assert h_unmerged.path.exists()
    assert h_dirty.path.exists()
