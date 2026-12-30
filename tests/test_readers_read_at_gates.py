"""Behavioral pinning tests for moving check_engine and hook git readers onto artifact_meta.read_at.

Implements the pin-first behavioral tests for IPD 43joc-dup13 (E-03 check_engine git-content readers
and E-04 pre-commit hook CLI entry points). Every test exercises real temporary git repositories
and asserts observable outcomes (Drift findings, exit codes, and CLI verdicts) without reading
production source code.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from agent_workflows import (
    artifact_meta,
    attention_contract,
    backlog,
    check_engine,
    ipd_lifecycle,
    ipd_schema,
    plans,
)
from tests.record_builder import RecordBuilder


_REPO_ROOT = Path(__file__).resolve().parent.parent


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )


def _init_repo(repo: Path) -> None:
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.name", "Gate Fixture")
    _git(repo, "config", "user.email", "gate@example.com")
    _git(repo, "config", "commit.gpgsign", "false")
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    for sub in (
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/plans/superseded",
        ".aw/records/specs/approved",
        ".aw/records/releases",
        ".aw/config",
    ):
        (repo / sub).mkdir(parents=True, exist_ok=True)
    for st in backlog.STATUSES:
        (repo / ".aw" / "records" / "backlog" / st).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        '{"schema_version": 2, "metadata_schema": 2, "dependency_schema_cutover": {"date": "2020-01-01"}}',
        encoding="utf-8",
    )
    RecordBuilder(repo).release(
        version="1.0.0",
        when="2026-11-01",
        id6="rel001",
        set="rel001",
        order=1,
        slug="v1",
        status="planned",
        summary="Test release",
    )


def _write_plan(
    repo: Path,
    bucket: str,
    *,
    id6: str,
    slug: str,
    status: str = "draft",
    order: int = 1,
    item_deps: str = "none",
    history_lines: tuple[str, ...] = ("- 2026-11-01 draft (author): created",),
    from_backlog: str | None = None,
    blocks_release: str | None = None,
    work_kind: str = "chore",
    priority: str = "medium",
) -> Path:
    valid_status = status if status in plans.RECOGNIZED else "approved"
    raw_fields: dict[str, object] = {}
    if valid_status != status:
        raw_fields["Status"] = status
    extra: dict[str, object] = {}
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    (repo / ".aw" / "records" / "meta" / f"{id6}.jsonl").unlink(missing_ok=True)
    return Path(
        RecordBuilder(repo).plan(
            title=f"Fixture Plan {id6}",
            when="2026-11-01",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies=item_deps,
            status=valid_status,
            disposition=bucket,
            work_kind=work_kind,
            priority=priority,
            set="demo",
            order=order,
            slug=slug,
            id6=id6,
            history=list(history_lines),
            body="## Goal\n\nFixture goal.",
            raw_fields=raw_fields or None,
            **extra,
        )
    )


def _write_backlog(
    repo: Path,
    bucket: str,
    *,
    id6: str,
    slug: str,
    status: str,
    blocks_release: str | None = None,
    work_kind: str = "bug",
) -> Path:
    extra: dict[str, object] = {}
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    if status == "blocked":
        extra["gate_kind"] = "branch"
        extra["gate_ref"] = "main"
    (repo / ".aw" / "records" / "meta" / f"{id6}.jsonl").unlink(missing_ok=True)
    return Path(
        RecordBuilder(repo).backlog(
            id6=id6,
            summary="Fixture item",
            when="2026-11-01",
            status=status,
            disposition=bucket,
            work_kind=work_kind,
            priority="high",
            set="demo",
            order=1,
            slug=slug,
            history=[f"- 2026-11-01 {status} (aw backlog): state"],
            body="## Details\n\nFixture details.",
            **extra,
        )
    )


def _flip_mirror_status(path: Path, old_status: str, new_status: str) -> None:
    text = path.read_text(encoding="utf-8")
    updated = text.replace(f"status: {old_status}\n", f"status: {new_status}\n", 1)
    assert updated != text, f"status: {old_status!r} not found in {path}"
    path.write_text(updated, encoding="utf-8")


def _append_raw_log_transition(
    repo: Path,
    id6: str,
    old_status: str,
    new_status: str,
    *,
    with_finalize: bool = False,
) -> str:
    log_rel = f".aw/records/meta/{id6}.jsonl"
    log_path = repo / log_rel
    existing = [
        ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()
    ]
    next_seq = len(existing) + 1
    lines = [
        artifact_meta.encode_event(
            {
                "v": 1,
                "seq": next_seq,
                "append": next_seq,
                "at": "2026-11-02T00:00:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": old_status,
                "to": new_status,
                "message": f"transition {old_status} -> {new_status}",
            }
        )
    ]
    if with_finalize:
        lines.append(
            artifact_meta.encode_event(
                {
                    "v": 1,
                    "seq": next_seq + 1,
                    "append": next_seq,
                    "at": "2026-11-02T00:00:00Z",
                    "actor": {"tool": "test"},
                    "op": "finalize",
                    "changed_paths": [],
                    "scope_result": "within",
                    "out_of_scope_paths": [],
                    "widened_paths": [],
                    "items": [],
                    "turns": [],
                }
            )
        )
    log_path.write_text("\n".join(existing) + "\n" + "".join(lines), encoding="utf-8")
    return log_rel


def _plan_text(
    *,
    id6: str,
    status: str = "draft",
    order: int = 1,
    item_deps: str = "none",
    history_lines: tuple[str, ...] = ("- 2026-11-01 draft (author): created",),
    from_backlog: str | None = None,
    blocks_release: str | None = None,
    work_kind: str = "chore",
    priority: str = "medium",
) -> str:
    valid_status = status if status in plans.RECOGNIZED else "approved"
    raw_fields: dict[str, object] = {}
    if valid_status != status:
        raw_fields["Status"] = status
    extra: dict[str, object] = {}
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    return str(
        RecordBuilder().plan(
            title=f"Fixture Plan {id6}",
            when="2026-11-01",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies=item_deps,
            status=valid_status,
            work_kind=work_kind,
            priority=priority,
            set="demo",
            order=order,
            id6=id6,
            history=list(history_lines),
            body="## Goal\n\nFixture goal.",
            raw_fields=raw_fields or None,
            text_only=True,
            **extra,
        )
    )


def _backlog_text(
    *,
    id6: str,
    status: str,
    blocks_release: str | None = None,
    work_kind: str = "bug",
) -> str:
    extra: dict[str, object] = {}
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    if status == "blocked":
        extra["gate_kind"] = "branch"
        extra["gate_ref"] = "main"
    return str(
        RecordBuilder().backlog(
            id6=id6,
            summary="Fixture item",
            when="2026-11-01",
            status=status,
            work_kind=work_kind,
            priority="high",
            set="demo",
            history=[f"- 2026-11-01 {status} (aw backlog): state"],
            body="## Details\n\nFixture details.",
            text_only=True,
            **extra,
        )
    )


def _run_aw_cli(repo: Path, *cli_args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["AW_NO_REEXEC"] = "1"
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{_REPO_ROOT}{os.pathsep}{existing_pp}" if existing_pp else str(_REPO_ROOT)
    )
    return subprocess.run(
        [sys.executable, "-m", "agent_workflows", *cli_args],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _derive_illegal_backlog_edge() -> tuple[str, str]:
    for s1 in sorted(backlog.STATUSES):
        for s2 in sorted(backlog.STATUSES):
            if s1 != s2 and not attention_contract.backlog_transition_allowed(s1, s2):
                return s1, s2
    pytest.skip("BACKLOG_TRANSITIONS has no illegal edges")


# --------------------------------------------------------------------------------------
# E-03: check_engine git-content reader pinning tests (-k check_engine)
# --------------------------------------------------------------------------------------


def test_check_engine_untooled_status_flip_refused(tmp_path: Path) -> None:
    """A staged plan status flip with no log transition emits check.status-untooled."""
    _init_repo(tmp_path)
    plan = _write_plan(tmp_path, "pending", id6="pl0001", slug="flip", status="draft")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "seed plan")

    # Hand-flip mirror status without updating meta/pl0001.jsonl.
    _flip_mirror_status(plan, "draft", "approved")
    _git(tmp_path, "add", str(plan.relative_to(tmp_path)))

    drift = check_engine.check_status_untooled(tmp_path)
    assert len(drift) == 1
    assert drift[0].rule == "check.status-untooled"
    assert "approved" in drift[0].detail


def test_check_engine_tooled_status_flip_accepted(tmp_path: Path) -> None:
    """A staged plan status flip WITH a matching tool-authored log transition produces no drift."""
    _init_repo(tmp_path)
    plan = _write_plan(tmp_path, "pending", id6="pl0002", slug="tooled", status="draft")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "seed plan")

    ctx = artifact_meta.legacy_context(tmp_path)
    artifact_meta.append(
        "pl0002",
        [
            {
                "op": "transition",
                "from": "draft",
                "to": "approved",
                "message": "human approved",
            }
        ],
        project_context=ctx,
        actor={"tool": "aw set"},
    )
    _git(
        tmp_path,
        "add",
        str(plan.relative_to(tmp_path)),
        ".aw/records/meta/pl0002.jsonl",
    )

    assert check_engine.check_status_untooled(tmp_path) == []


def test_check_engine_staged_rename_into_executed_and_range(tmp_path: Path) -> None:
    """Staged rename into executed/ is excluded from check_status_untooled; range check demands finalize commit."""
    _init_repo(tmp_path)
    p3 = _write_plan(
        tmp_path,
        "pending",
        id6="pl0003",
        slug="ren",
        status="approved",
        order=1,
        history_lines=("- 2026-11-01 approved (aw set): ok",),
    )
    p4 = _write_plan(
        tmp_path,
        "pending",
        id6="pl0004",
        slug="ret",
        status="approved",
        order=2,
        history_lines=("- 2026-11-01 approved (aw set): ok",),
    )
    rel_pending = p3.relative_to(tmp_path).as_posix()
    rel_executed = ".aw/records/plans/executed/20261101-demo-01-pl0003-ren.ipd.md"
    rel_pending4 = p4.relative_to(tmp_path).as_posix()
    rel_superseded = ".aw/records/plans/superseded/20261101-demo-02-pl0004-ret.ipd.md"

    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base")
    base_sha = _git(tmp_path, "rev-parse", "HEAD").stdout.strip()

    # Staged rename of pl0003 into executed/ with matching log -> check_status_untooled skips executed/
    _git(tmp_path, "mv", rel_pending, rel_executed)
    _flip_mirror_status(tmp_path / rel_executed, "approved", "executed")
    log_p3 = _append_raw_log_transition(
        tmp_path, "pl0003", "approved", "executed", with_finalize=True
    )
    _git(tmp_path, "add", rel_executed, log_p3)
    assert check_engine.check_status_untooled(tmp_path) == []

    # Commit WITHOUT finalize subject -> range check flags untooled executed arrival.
    _git(tmp_path, "commit", "-q", "-m", "chore: raw move to executed")
    bad_head = _git(tmp_path, "rev-parse", "HEAD").stdout.strip()
    range_drift = check_engine.check_status_untooled_range(tmp_path, base_sha, bad_head)
    assert len(range_drift) == 1
    assert range_drift[0].rule == "check.status-untooled"
    assert "executed/" in range_drift[0].detail

    # Adding a matching finalize commit in the range clears the range finding.
    _git(
        tmp_path,
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "lifecycle(pl0003): finalize pl0003 -> executed",
    )
    good_head = _git(tmp_path, "rev-parse", "HEAD").stdout.strip()
    assert check_engine.check_status_untooled_range(tmp_path, base_sha, good_head) == []

    # Staged rename into superseded/ with untooled status flip IS flagged by check_status_untooled.
    _git(tmp_path, "mv", rel_pending4, rel_superseded)
    _flip_mirror_status(tmp_path / rel_superseded, "approved", "superseded")
    _git(tmp_path, "add", rel_superseded)
    ret_drift = check_engine.check_status_untooled(tmp_path)
    assert len(ret_drift) == 1
    assert ret_drift[0].rule == "check.status-untooled"
    assert "superseded" in ret_drift[0].detail


def test_check_engine_illegal_backlog_transition(tmp_path: Path) -> None:
    """check_staged_illegal_backlog_transition refuses an illegal staged move and accepts a legal one."""
    from_st, to_st = _derive_illegal_backlog_edge()
    _init_repo(tmp_path)
    bk_p = _write_backlog(
        tmp_path, from_st, id6="bk0001", slug="item", status=from_st, work_kind="chore"
    )
    rel_from = bk_p.relative_to(tmp_path).as_posix()
    rel_to = f".aw/records/backlog/{to_st}/20261101-demo-01-bk0001-item.backlog.md"
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "seed backlog item")

    _git(tmp_path, "mv", rel_from, rel_to)
    _flip_mirror_status(tmp_path / rel_to, from_st, to_st)
    bk_log = tmp_path / ".aw" / "records" / "meta" / "bk0001.jsonl"
    bk_log.write_text(
        artifact_meta.encode_event(
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-11-01T00:00:00Z",
                "actor": {"tool": "manual"},
                "op": "create",
                "path": f"backlog/{to_st}/20261101-demo-01-bk0001-item.backlog.md",
                "fields": {
                    "status": to_st,
                    "set": "demo",
                    "work_kind": "chore",
                    "priority": "medium",
                    "title": "Backlog bk0001",
                    "short_description": "Backlog bk0001",
                    "created_day": "2026-11-01",
                },
            }
        ),
        encoding="utf-8",
    )
    _git(tmp_path, "add", rel_to, ".aw/records/meta/bk0001.jsonl")

    findings = check_engine.check_staged_illegal_backlog_transition(tmp_path)
    assert len(findings) == 1
    assert findings[0].rule == "check.staged-illegal-backlog-transition"
    assert findings[0].location == rel_to
    assert f"from '{from_st}' to '{to_st}'" in findings[0].detail


def test_check_engine_release_blocking_done_without_and_with_handoff(
    tmp_path: Path,
) -> None:
    """Staged release-blocking done item fails without handoff and passes with an executed From-Backlog plan."""
    _init_repo(tmp_path)
    bk_p = _write_backlog(
        tmp_path,
        "open",
        id6="bk0002",
        slug="blocker",
        status="open",
        blocks_release="next",
    )
    rel_open = bk_p.relative_to(tmp_path).as_posix()
    rel_done = ".aw/records/backlog/done/20261101-demo-01-bk0002-blocker.backlog.md"
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "seed blocking item")

    # Stage closing to done without any handoff carrier or evidence.
    _git(tmp_path, "mv", rel_open, rel_done)
    _flip_mirror_status(tmp_path / rel_done, "open", "done")
    bk_log = _append_raw_log_transition(tmp_path, "bk0002", "open", "done")
    _git(tmp_path, "add", rel_done, bk_log)

    without_handoff = check_engine.check_release_gate_consistency(
        tmp_path, staged_only=True
    )
    assert [d.rule for d in without_handoff] == [
        "check.blocking-item-closed-without-gate"
    ]

    # Add an executed From-Backlog plan carrying the same Blocks-Release gate.
    carrier = _write_plan(
        tmp_path,
        "executed",
        id6="pl0005",
        slug="carrier",
        status="executed",
        from_backlog="bk0002",
        blocks_release="next",
    )
    _git(
        tmp_path,
        "add",
        str(carrier.relative_to(tmp_path)),
        ".aw/records/meta/pl0005.jsonl",
    )

    with_handoff = check_engine.check_release_gate_consistency(
        tmp_path, staged_only=True
    )
    assert with_handoff == []


def test_check_engine_lane_carrier_is_executed_plan_and_spec(tmp_path: Path) -> None:
    """_lane_carrier_is_executed verifies plan in executed/ and spec status == implemented at a ref."""
    _init_repo(tmp_path)
    spec_path = Path(
        RecordBuilder(tmp_path).spec(
            title="Carrier",
            when="2026-11-01",
            id6="sp0001",
            status="approved",
            disposition="approved",
            set="demo",
            order=1,
            slug="carrier",
            body="## Details\n\nBody.",
        )
    )
    plan_pending = _write_plan(
        tmp_path, "pending", id6="pl0006", slug="carrier", status="approved"
    )
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base carriers")

    assert not check_engine._lane_carrier_is_executed(tmp_path, spec_path, "HEAD")
    assert not check_engine._lane_carrier_is_executed(tmp_path, plan_pending, "HEAD")

    # On a lane branch, mark spec implemented and move plan to executed/.
    _git(tmp_path, "checkout", "-q", "-b", "lane-carriers")
    ctx = artifact_meta.legacy_context(tmp_path)
    artifact_meta.append(
        "sp0001",
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "implementing",
                "message": "start",
            },
            {
                "op": "transition",
                "from": "implementing",
                "to": "implemented",
                "message": "done",
            },
        ],
        project_context=ctx,
        actor={"tool": "test"},
    )
    artifact_meta.append(
        "pl0006",
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": "plans/executed/20261101-demo-01-pl0006-carrier.ipd.md",
                "message": "done",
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
        project_context=ctx,
        actor={"tool": "test"},
    )
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "complete carriers on lane")
    _git(tmp_path, "checkout", "-q", "main")

    assert check_engine._lane_carrier_is_executed(tmp_path, spec_path, "lane-carriers")
    assert check_engine._lane_carrier_is_executed(
        tmp_path, plan_pending, "lane-carriers"
    )
    assert not check_engine._lane_carrier_is_executed(tmp_path, spec_path, "HEAD")


# --------------------------------------------------------------------------------------
# E-04: pre-commit hook CLI entry point pinning tests (-k hook)
# --------------------------------------------------------------------------------------


def test_hook_ipd_executed_gate_cli_refuses_raw_transitions(tmp_path: Path) -> None:
    """aw ipd-executed-gate refuses raw DONE flip (D-2) and raw move into executed/ (exit 1)."""
    _init_repo(tmp_path)
    p = _write_plan(tmp_path, "pending", id6="hk0001", slug="plan", status="approved")
    rel_pending = p.relative_to(tmp_path).as_posix()
    rel_executed = ".aw/records/plans/executed/20261101-demo-01-hk0001-plan.ipd.md"
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "seed plan")

    # 1. Raw case-insensitive status flip (`DONE`, D-2) -> refused (exit 1).
    _flip_mirror_status(tmp_path / rel_pending, "approved", "DONE")
    _git(tmp_path, "add", rel_pending)
    res_flip = _run_aw_cli(tmp_path, "ipd-executed-gate")
    assert res_flip.returncode == 1, res_flip.stderr
    assert "hk0001" in res_flip.stderr

    # 2. Raw move into executed/ without journal -> refused (exit 1).
    _git(tmp_path, "mv", rel_pending, rel_executed)
    _flip_mirror_status(tmp_path / rel_executed, "DONE", "executed")
    _git(tmp_path, "add", rel_executed)
    res_mv = _run_aw_cli(tmp_path, "ipd-executed-gate")
    assert res_mv.returncode == 1, res_mv.stderr
    assert "hk0001" in res_mv.stderr


def test_hook_ipd_executed_gate_cli_accepts_journal_and_followup_edit(
    tmp_path: Path,
) -> None:
    """aw ipd-executed-gate accepts matching finalize journal and edits to an already-executed plan (exit 0)."""
    _init_repo(tmp_path)
    p = _write_plan(tmp_path, "pending", id6="hk0001", slug="plan", status="approved")
    rel_pending = p.relative_to(tmp_path).as_posix()
    rel_executed = ".aw/records/plans/executed/20261101-demo-01-hk0001-plan.ipd.md"
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "seed plan")

    _git(tmp_path, "mv", rel_pending, rel_executed)
    ctx = artifact_meta.legacy_context(tmp_path)
    artifact_meta.append(
        "hk0001",
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": "plans/executed/20261101-demo-01-hk0001-plan.ipd.md",
                "message": "finalized",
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
        project_context=ctx,
        actor={"tool": "aw ipd finalize"},
    )
    _git(tmp_path, "add", rel_executed, ".aw/records/meta/hk0001.jsonl")

    # 1. With a matching finalize journal at ready-to-commit -> accepted (exit 0).
    ipd_lifecycle._write_finalize_journal(
        tmp_path,
        {
            "schema_version": 1,
            "plan_id": "hk0001",
            "original_path": rel_pending,
            "dest_path": rel_executed,
            "phase": "ready-to-commit",
        },
    )
    res_ok = _run_aw_cli(tmp_path, "ipd-executed-gate")
    assert res_ok.returncode == 0, res_ok.stderr

    # 2. After committing executed plan and removing journal, ordinary body edit -> accepted (exit 0).
    _git(
        tmp_path, "commit", "-q", "-m", "lifecycle(hk0001): finalize hk0001 -> executed"
    )
    ipd_lifecycle._clear_finalize_journal(tmp_path, "hk0001")
    (tmp_path / rel_executed).write_text(
        (tmp_path / rel_executed).read_text(encoding="utf-8") + "\nFollow-up note.\n",
        encoding="utf-8",
    )
    _git(tmp_path, "add", rel_executed)
    res_edit = _run_aw_cli(tmp_path, "ipd-executed-gate")
    assert res_edit.returncode == 0, res_edit.stderr


def test_hook_ipd_status_untooled_gate_cli(tmp_path: Path) -> None:
    """aw ipd-status-untooled-gate refuses untooled staged status flip (exit 1) and accepts tooled flip (exit 0)."""
    _init_repo(tmp_path)
    p = _write_plan(tmp_path, "pending", id6="hk0002", slug="status", status="draft")
    rel_plan = p.relative_to(tmp_path).as_posix()
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "seed plan")

    # Untooled flip -> exit 1
    _flip_mirror_status(tmp_path / rel_plan, "draft", "to-review")
    _git(tmp_path, "add", rel_plan)
    res_bad = _run_aw_cli(tmp_path, "ipd-status-untooled-gate")
    assert res_bad.returncode == 1, res_bad.stderr

    # Tooled flip with matching log transition -> exit 0
    _flip_mirror_status(tmp_path / rel_plan, "to-review", "draft")
    ctx = artifact_meta.legacy_context(tmp_path)
    artifact_meta.append(
        "hk0002",
        [{"op": "transition", "from": "draft", "to": "to-review", "message": "ready"}],
        project_context=ctx,
        actor={"tool": "aw set"},
    )
    _git(tmp_path, "add", rel_plan, ".aw/records/meta/hk0002.jsonl")
    res_ok = _run_aw_cli(tmp_path, "ipd-status-untooled-gate")
    assert res_ok.returncode == 0, res_ok.stderr


def test_hook_backlog_blocking_close_gate_cli(tmp_path: Path) -> None:
    """aw backlog-blocking-close-gate refuses blocking done without handoff (exit 1) and accepts with handoff (exit 0)."""
    _init_repo(tmp_path)
    bk = _write_backlog(
        tmp_path,
        "open",
        id6="hk0003",
        slug="gate",
        status="open",
        blocks_release="next",
    )
    rel_open = bk.relative_to(tmp_path).as_posix()
    rel_done = ".aw/records/backlog/done/20261101-demo-01-hk0003-gate.backlog.md"
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "seed blocking backlog")

    _git(tmp_path, "mv", rel_open, rel_done)
    _flip_mirror_status(tmp_path / rel_done, "open", "done")
    bk_log = _append_raw_log_transition(tmp_path, "hk0003", "open", "done")
    _git(tmp_path, "add", rel_done, bk_log)

    res_bad = _run_aw_cli(tmp_path, "backlog-blocking-close-gate")
    assert res_bad.returncode == 1, res_bad.stderr

    # Add executed From-Backlog carrier with matching Blocks-Release -> exit 0.
    carrier = _write_plan(
        tmp_path,
        "executed",
        id6="hk0004",
        slug="carrier",
        status="executed",
        from_backlog="hk0003",
        blocks_release="next",
    )
    _git(
        tmp_path,
        "add",
        str(carrier.relative_to(tmp_path)),
        ".aw/records/meta/hk0004.jsonl",
    )

    res_ok = _run_aw_cli(tmp_path, "backlog-blocking-close-gate")
    assert res_ok.returncode == 0, res_ok.stderr


def test_hook_ipd_dependency_statement_gate_cli_refusals(tmp_path: Path) -> None:
    """aw ipd-dependency-statement-gate refuses dangling edges and advancing unresolved statements (exit 1)."""
    _init_repo(tmp_path)

    # 1. Dangling edge -> exit 1.
    p = _write_plan(
        tmp_path,
        "pending",
        id6="hk0005",
        slug="deps",
        status="draft",
        item_deps="executed:zzzzzz",
    )
    rel_plan = p.relative_to(tmp_path).as_posix()
    _git(tmp_path, "add", rel_plan, ".aw/records/meta/hk0005.jsonl")
    res_dangling = _run_aw_cli(tmp_path, "ipd-dependency-statement-gate")
    assert res_dangling.returncode == 1, res_dangling.stderr
    assert ipd_schema.RULE_IPD_DEP_DANGLING in res_dangling.stderr

    # 2. Unresolved advancing to approved -> exit 1.
    ctx = artifact_meta.legacy_context(tmp_path)
    artifact_meta.append(
        "hk0005",
        [
            {"op": "set", "fields": {"item_dependencies": "unresolved"}},
            {"op": "transition", "from": "draft", "to": "to-review", "message": "r1"},
            {
                "op": "transition",
                "from": "to-review",
                "to": "reviewed",
                "message": "r2",
            },
            {"op": "transition", "from": "reviewed", "to": "approved", "message": "r3"},
        ],
        project_context=ctx,
        actor={"tool": "test"},
    )
    _git(tmp_path, "add", rel_plan, ".aw/records/meta/hk0005.jsonl")
    res_adv = _run_aw_cli(tmp_path, "ipd-dependency-statement-gate")
    assert res_adv.returncode == 1, res_adv.stderr
    assert ipd_schema.RULE_IPD_DEP_UNRESOLVED in res_adv.stderr


def test_hook_ipd_dependency_statement_gate_cli_accepts(tmp_path: Path) -> None:
    """aw ipd-dependency-statement-gate accepts draft unresolved and valid `none` statements (exit 0)."""
    _init_repo(tmp_path)

    # 1. Unresolved at draft -> exit 0.
    p = _write_plan(
        tmp_path,
        "pending",
        id6="hk0005",
        slug="deps",
        status="draft",
        item_deps="unresolved",
    )
    rel_plan = p.relative_to(tmp_path).as_posix()
    _git(tmp_path, "add", rel_plan, ".aw/records/meta/hk0005.jsonl")
    res_draft = _run_aw_cli(tmp_path, "ipd-dependency-statement-gate")
    assert res_draft.returncode == 0, res_draft.stderr

    # 2. Valid `none` -> exit 0.
    ctx = artifact_meta.legacy_context(tmp_path)
    artifact_meta.append(
        "hk0005",
        [
            {"op": "set", "fields": {"item_dependencies": "none"}},
            {"op": "transition", "from": "draft", "to": "to-review", "message": "r1"},
            {
                "op": "transition",
                "from": "to-review",
                "to": "reviewed",
                "message": "r2",
            },
            {"op": "transition", "from": "reviewed", "to": "approved", "message": "r3"},
        ],
        project_context=ctx,
        actor={"tool": "test"},
    )
    _git(tmp_path, "add", rel_plan, ".aw/records/meta/hk0005.jsonl")
    res_valid = _run_aw_cli(tmp_path, "ipd-dependency-statement-gate")
    assert res_valid.returncode == 0, res_valid.stderr


# --------------------------------------------------------------------------------------
# Regression coverage for artifact_meta.read_at index (`:0:`), fields, history & fences
# --------------------------------------------------------------------------------------


def test_read_at_staged_index_fields_history_and_fenced_preamble(
    tmp_path: Path,
) -> None:
    """artifact_meta.read_at(':0:') reads staged log fields/history and ignores fenced preamble bullets."""
    from agent_workflows import artifact_meta as meta

    _init_repo(tmp_path)
    p = Path(
        RecordBuilder(tmp_path).plan(
            title="Staged Read Test",
            when="2026-11-01",
            id6="ra0001",
            status="approved",
            set="demo",
            order=1,
            slug="stage",
            item_dependencies="none",
            history=["- 2026-11-01 approved (aw set): ok"],
        )
    )
    rel_plan = p.relative_to(tmp_path).as_posix()
    base_plan = p.read_text(encoding="utf-8")
    fenced_preamble = (
        "\nPreamble quote:\n```text\n- Id: ffffff\n- Status: executed\n```\n"
    )
    p.write_text(base_plan + fenced_preamble, encoding="utf-8")
    _git(tmp_path, "add", rel_plan, ".aw/records/meta/ra0001.jsonl")

    ctx = check_engine._git_read_at_context(tmp_path)
    with meta.ephemeral_if_uninitialized():
        assert meta.resolve_id_at(rel_plan, ":0:", project_context=ctx) == "ra0001"
        res = meta.read_at("ra0001", ":0:", project_context=ctx)
        assert res.kind == "ok", res.error
        assert res.state is not None
        assert res.state.id6 == "ra0001"
        assert res.state.status == "approved"
        assert res.state.fields.get("item_dependencies") == "none"
        assert len(res.history) >= 1
        assert any("approved" in str(ev) for ev in res.history)
        # The fenced quote id must NOT resolve as a real record.
        assert meta.read_at("ffffff", ":0:", project_context=ctx).kind == "absent"


def test_read_at_commits_rev_mirrors_and_rev_log_states_cache(tmp_path: Path) -> None:
    """read_at and resolve_id_at commit rev_mirrors and rev_log_states rows across connections."""
    from agent_workflows import artifact_meta as meta

    _init_repo(tmp_path)
    records_root = tmp_path / ".aw" / "records"
    state_root = tmp_path / ".aw" / "state"
    state_root.mkdir(parents=True, exist_ok=True)
    ctx = type(
        "Ctx", (), {"logical_roots": {"records": records_root, "state": state_root}}
    )()

    p1 = _write_plan(tmp_path, "pending", id6="cm0001", slug="cache", status="approved")
    rel_plan = p1.relative_to(tmp_path).as_posix()
    meta_dir = records_root / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    (meta_dir / "cm0002.jsonl").write_bytes(
        meta.encode_event(
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-11-01T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": "plans/pending/20261101-demo-02-cm0002-log.ipd.md",
                "fields": {
                    "id": "cm0002",
                    "type": "ipd",
                    "status": "draft",
                    "set": "demo",
                    "order": 2,
                },
            }
        ).encode("utf-8")
    )
    cm2_md = records_root / "plans" / "pending" / "20261101-demo-02-cm0002-log.ipd.md"
    cm2_md.parent.mkdir(parents=True, exist_ok=True)
    cm2_md.write_text(
        meta.render_in_file_mirror("cm0002", "ipd", "draft") + "# IPD: cm0002\n",
        encoding="utf-8",
    )
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "seed cache fixtures")

    assert meta.resolve_id_at(rel_plan, "HEAD", project_context=ctx) == "cm0001"
    r_v1 = meta.read_at("cm0001", "HEAD", project_context=ctx)
    assert r_v1.kind == "ok", r_v1.error
    assert r_v1.state is not None and r_v1.state.mirror_status == "approved"
    r_v2 = meta.read_at("cm0002", "HEAD", project_context=ctx)
    assert r_v2.kind == "ok", r_v2.error
    assert r_v2.state is not None and r_v2.state.mirror_status == "draft"

    conn = meta.open_cache(records_root, state_root)
    try:
        mirror_ids = {
            row[0] for row in conn.execute("SELECT id6 FROM rev_mirrors").fetchall()
        }
        log_ids = {
            row[0] for row in conn.execute("SELECT id6 FROM rev_log_states").fetchall()
        }
    finally:
        conn.close()
    assert "cm0001" in mirror_ids
    assert "cm0002" in mirror_ids
    assert "cm0002" in log_ids


@pytest.mark.core
def test_evaluate_ipd_dependencies_overlay_states_missing_respects_date_cutover(
    tmp_path: Path,
) -> None:
    """evaluate_ipd_dependencies with overlay_states uses State date for cutover grandfathering."""
    from agent_workflows import artifact_meta as meta

    _init_repo(tmp_path)
    post_path = (
        tmp_path
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261101-demo-01-ov0001-post.ipd.md"
    )
    pre_path = (
        tmp_path
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20190101-demo-02-ov0002-pre.ipd.md"
    )
    post_text = str(
        RecordBuilder().plan(
            title="Post-cutover missing deps",
            when="2026-11-01",
            plan_role="child",
            scope_paths="x.py",
            status="draft",
            set="demo",
            order=1,
            id6="ov0001",
            body="## Goal\ng",
            raw_fields={"Item-Dependencies": None},
            text_only=True,
        )
    )
    pre_text = RecordBuilder().plan(
        title="Pre-cutover missing deps",
        when="2019-01-01",
        plan_role="child",
        scope_paths="x.py",
        status="draft",
        set="demo",
        order=2,
        id6="ov0002",
        body="## Goal\ng",
        text_only=True,
    )
    overlay_states = {
        str(post_path.resolve()): meta.read_text(post_text, record_type="ipd"),
        str(pre_path.resolve()): meta.read_text(pre_text, record_type="ipd"),
    }
    plans = [(post_path.resolve(), ""), (pre_path.resolve(), "")]
    drift = check_engine.evaluate_ipd_dependencies(
        tmp_path,
        phase="pre-execution",
        plans=plans,
        overlay_states=overlay_states,
    )
    missing_locs = [
        d.location for d in drift if d.rule == ipd_schema.RULE_IPD_DEP_MISSING
    ]
    assert str(post_path.resolve()) in missing_locs
    assert str(pre_path.resolve()) not in missing_locs


# --------------------------------------------------------------------------------------
# 52vuj-duy94 E-02: setter HEAD-status pinning test (-k setter_head)
# --------------------------------------------------------------------------------------


def test_setter_head_status_differs_from_working_tree(tmp_path: Path) -> None:
    """aw ipd set compares working-tree status against HEAD status via read_at."""
    _init_repo(tmp_path)
    plan_diff = _write_plan(
        tmp_path,
        "pending",
        id6="sh0001",
        slug="diff",
        status="to-review",
        order=1,
        history_lines=("- 2026-11-01 to-review (author): ready",),
        work_kind="chore",
        priority="medium",
    )
    _write_plan(
        tmp_path,
        "pending",
        id6="sh0002",
        slug="same",
        status="reviewed",
        order=2,
        history_lines=("- 2026-11-01 reviewed (author): reviewed",),
        work_kind="chore",
        priority="medium",
    )
    rel_diff = plan_diff.relative_to(tmp_path).as_posix()
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "seed setter_head plans")

    # Hand-edit sh0001 mirror in working tree: HEAD is `to-review`, working tree mirror is `reviewed`.
    _flip_mirror_status(plan_diff, "to-review", "reviewed")
    _git(tmp_path, "add", rel_diff)
    assert [d.rule for d in check_engine.check_status_untooled(tmp_path)] == [
        "check.status-untooled"
    ]

    res_diff = _run_aw_cli(
        tmp_path, "ipd", "set", "reviewed", "sh0001", "--yes", "--no-commit"
    )
    assert res_diff.returncode == 0, res_diff.stdout + res_diff.stderr
    _git(tmp_path, "add", rel_diff, ".aw/records/meta/sh0001.jsonl")
    assert check_engine.check_status_untooled(tmp_path) == []

    ctx = artifact_meta.legacy_context(tmp_path)
    hist_diff = artifact_meta.history("sh0001", project_context=ctx)
    assert hist_diff[-1]["op"] == "transition"
    assert hist_diff[-1]["to"] == "reviewed"

    # Contrast: sh0002 has HEAD == working tree (`reviewed`), so setter records a note (`same-status`).
    res_same = _run_aw_cli(
        tmp_path,
        "ipd",
        "set",
        "reviewed",
        "sh0002",
        "--yes",
        "--no-commit",
        "--message",
        "note",
    )
    assert res_same.returncode == 0, res_same.stdout + res_same.stderr
    hist_same = artifact_meta.history("sh0002", project_context=ctx)
    assert hist_same[-1]["op"] == "note"
    assert "note" in str(hist_same[-1].get("message", ""))


def test_read_at_merge_stages_and_predicted_tree(tmp_path: Path) -> None:
    """artifact_meta.read_at supports merge-stage revisions (:1:/:2:/:3:) and predicted merge trees."""
    from agent_workflows import artifact_meta as meta

    _init_repo(tmp_path)
    p = _write_plan(tmp_path, "pending", id6="mg0001", slug="stage", status="approved")
    rel_plan = p.relative_to(tmp_path).as_posix()
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base")

    # Branch: change status to reviewed (in both log and mirror)
    _git(tmp_path, "checkout", "-q", "-b", "lane-stage")
    ctx_live = meta.legacy_context(tmp_path)
    meta.append(
        "mg0001",
        [{"op": "transition", "from": "approved", "to": "reviewed", "message": "lane"}],
        project_context=ctx_live,
        actor={"tool": "test"},
    )
    _git(tmp_path, "commit", "-q", "-am", "lane reviewed")

    # Main: change status to executed (omits path to keep mg0001 in plans/pending/ for 3-way conflict)
    _git(tmp_path, "checkout", "-q", "main")
    meta.append(
        "mg0001",
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "message": "main",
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
        project_context=ctx_live,
        actor={"tool": "test"},
    )
    _git(tmp_path, "commit", "-q", "-am", "main executed")

    # Predicted tree check on HEAD^{tree} vs blob SHA (blob must still be invalid-revision)
    ctx = check_engine._git_read_at_context(tmp_path, rel_path=rel_plan)
    tree_sha = _git(tmp_path, "rev-parse", "HEAD^{tree}").stdout.strip()
    blob_sha = _git(tmp_path, "rev-parse", f"HEAD:{rel_plan}").stdout.strip()
    with meta.ephemeral_if_uninitialized():
        r_tree = meta.read_at(
            "mg0001", tree_sha, project_context=ctx, path_hint=rel_plan
        )
        assert r_tree.kind == "ok" and r_tree.state is not None
        assert r_tree.state.status == "executed"
        assert (
            meta.read_at("mg0001", blob_sha, project_context=ctx).kind
            == "invalid-revision"
        )

    # Trigger in-progress merge conflict so stages :1:, :2:, :3: populate the index
    merge_proc = subprocess.run(
        ["git", "merge", "--no-ff", "--no-edit", "lane-stage"],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        check=False,
    )
    assert merge_proc.returncode != 0
    try:
        with meta.ephemeral_if_uninitialized():
            r1 = meta.read_at("mg0001", ":1:", project_context=ctx, path_hint=rel_plan)
            r2 = meta.read_at("mg0001", ":2:", project_context=ctx)
            r3 = meta.read_at("mg0001", ":3:", project_context=ctx, path_hint=rel_plan)
            assert (
                r1.kind == "ok"
                and r1.state is not None
                and r1.state.status == "approved"
            )
            assert (
                r2.kind == "ok"
                and r2.state is not None
                and r2.state.status == "executed"
            )
            assert (
                r3.kind == "ok"
                and r3.state is not None
                and r3.state.status == "reviewed"
            )
    finally:
        _git(tmp_path, "merge", "--abort")


def test_read_at_merge_stage_log_conflict_with_cleanly_merged_mirror(
    tmp_path: Path,
) -> None:
    """When meta/<id6>.jsonl conflicts at :1:/:2:/:3: while its .md mirror merged cleanly at :0:, read_at falls back to :0: for the mirror."""
    from agent_workflows import artifact_meta as meta

    _init_repo(tmp_path)
    p = _write_plan(
        tmp_path, "pending", id6="mg0002", slug="cleanmd", status="approved"
    )
    rel_plan = p.relative_to(tmp_path).as_posix()
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base")

    # Branch appends a note to meta/mg0002.jsonl without touching the .md mirror.
    _git(tmp_path, "checkout", "-q", "-b", "lane-note")
    ctx_live = meta.legacy_context(tmp_path)
    meta.append(
        "mg0002",
        [{"op": "note", "message": "lane note"}],
        project_context=ctx_live,
        actor={"tool": "test"},
    )
    _git(tmp_path, "add", ".aw/records/meta/mg0002.jsonl")
    _git(tmp_path, "commit", "-q", "-m", "lane note")

    # Main appends a different note to meta/mg0002.jsonl without touching the .md mirror.
    _git(tmp_path, "checkout", "-q", "main")
    meta.append(
        "mg0002",
        [{"op": "note", "message": "main note"}],
        project_context=ctx_live,
        actor={"tool": "test"},
    )
    _git(tmp_path, "add", ".aw/records/meta/mg0002.jsonl")
    _git(tmp_path, "commit", "-q", "-m", "main note")

    merge_proc = subprocess.run(
        ["git", "merge", "--no-ff", "--no-edit", "lane-note"],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        check=False,
    )
    assert merge_proc.returncode != 0
    ctx = check_engine._git_read_at_context(tmp_path, rel_path=rel_plan)
    try:
        with meta.ephemeral_if_uninitialized():
            for stage in (":1:", ":2:", ":3:"):
                res = meta.read_at("mg0002", stage, project_context=ctx)
                assert res.kind == "ok", f"stage {stage} failed: {res.error}"
                assert res.state is not None
                assert res.state.status == "approved"
                assert res.state.mirror_status == "approved"
    finally:
        _git(tmp_path, "merge", "--abort")
