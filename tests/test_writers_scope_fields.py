"""Tests for OQ-03 and D-6 repository-root path validation on scope fields.

Covers spec 45xew-rij49 AC-15, AC-24, and AC-34 (IPD 89nej-rud58 / E-03, V-03):
1. End-to-end append/read storage of repository-relative code paths in
   out_of_scope_paths and widened_paths, plus scope_exceptions projection.
2. Symlink root separation between records_root and repo_root.
3. Input-safety, shape, string-safety, and leak-sanitizer refusals.
4. Non-git tmp_path .aw/records and .agents/records repo_root fallback.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess
from typing import Any, Dict, List

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import ipd_lifecycle as LC
from tools.migrations import m0001_metadata_v2 as m0001
from tests import support
from tests.record_builder import RecordBuilder


def _base_event(
    op: str,
    *,
    seq: int = 1,
    append: int = 1,
    **extra: Any,
) -> Dict[str, Any]:
    ev: Dict[str, Any] = {
        "v": 1,
        "seq": seq,
        "append": append,
        "at": "2026-11-09T12:00:00Z",
        "actor": {"tool": "test_writers_scope_fields"},
        "op": op,
    }
    ev.update(extra)
    return ev


def _setup_repo_layout(
    tmp_path: Path, *, records_parent: str = ".aw"
) -> tuple[Path, Path, Path]:
    repo_root = tmp_path / "repo"
    records_root = repo_root / records_parent / "records"
    state_root = repo_root / records_parent / "state"
    (repo_root / "agent_workflows").mkdir(parents=True, exist_ok=True)
    (repo_root / "tests").mkdir(parents=True, exist_ok=True)
    (records_root / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (records_root / "plans" / "executed").mkdir(parents=True, exist_ok=True)
    state_root.mkdir(parents=True, exist_ok=True)
    return repo_root, records_root, state_root


def _finalize_payload(
    *,
    scope_result: str = "within",
    out_of_scope_paths: Any = None,
    widened_paths: Any = None,
    changed_paths: Any = None,
    items: Any = None,
    turns: Any = None,
) -> Dict[str, Any]:
    return {
        "op": "finalize",
        "changed_paths": [] if changed_paths is None else changed_paths,
        "scope_result": scope_result,
        "out_of_scope_paths": [] if out_of_scope_paths is None else out_of_scope_paths,
        "widened_paths": [] if widened_paths is None else widened_paths,
        "items": [] if items is None else items,
        "turns": [] if turns is None else turns,
    }


def _finalize_event_pair(
    *,
    scope_result: str = "within",
    out_of_scope_paths: Any = None,
    widened_paths: Any = None,
    changed_paths: Any = None,
    seq: int = 1,
    append: int = 1,
) -> List[Dict[str, Any]]:
    return [
        _base_event(
            "transition",
            seq=seq,
            append=append,
            **{
                "from": "approved",
                "to": "executed",
                "path": "plans/executed/scp001.ipd.md",
            },
        ),
        _base_event(
            "finalize",
            seq=seq + 1,
            append=append,
            changed_paths=[] if changed_paths is None else changed_paths,
            scope_result=scope_result,
            out_of_scope_paths=(
                [] if out_of_scope_paths is None else out_of_scope_paths
            ),
            widened_paths=[] if widened_paths is None else widened_paths,
            items=[],
            turns=[],
        ),
    ]


@pytest.mark.core
def test_append_read_and_scope_exceptions_store_repo_relative_paths(
    tmp_path: Path,
) -> None:
    """(1) append(create) + append(transition->executed + op: finalize) projects scope_exceptions."""
    repo_root, records_root, state_root = _setup_repo_layout(tmp_path)
    ctx = meta.legacy_context(repo_root)

    res_create = meta.create(
        "scp001",
        "ipd",
        {
            "status": "approved",
            "set": "metastore",
            "order": 1,
        },
        "# Plan\n",
        destination="plans/pending/scp001.ipd.md",
        project_context=ctx,
    )
    assert res_create["committed"] is True

    res_fin = meta.append(
        "scp001",
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": "plans/executed/scp001.ipd.md",
            },
            _finalize_payload(
                scope_result="exceeded",
                out_of_scope_paths=[
                    {
                        "path": "agent_workflows/x.py",
                        "reason": "updated helper\nwith multi-line note",
                    }
                ],
                widened_paths=[
                    {
                        "path": "tests/test_x.py",
                        "reason": "added regression test",
                    }
                ],
            ),
        ],
        expect_seq=1,
        project_context=ctx,
    )
    assert res_fin["committed"] is True
    assert res_fin["status"] == "executed"

    state = meta.read("scp001", project_context=ctx)
    assert state.status == "executed"
    assert state.fields["scope_result"] == "exceeded"
    assert state.fields["out_of_scope_paths"] == [
        {
            "path": "agent_workflows/x.py",
            "reason": "updated helper\nwith multi-line note",
        }
    ]
    assert state.fields["widened_paths"] == [
        {
            "path": "tests/test_x.py",
            "reason": "added regression test",
        }
    ]

    conn = meta.open_cache(records_root, state_root)
    try:
        rows = conn.execute(
            "SELECT ordinal, path, reason, exception_kind, source "
            "FROM scope_exceptions WHERE id6 = ? ORDER BY ordinal",
            ("scp001",),
        ).fetchall()
    finally:
        conn.close()

    assert rows == [
        (
            1,
            "agent_workflows/x.py",
            "updated helper\nwith multi-line note",
            "out-of-scope",
            "finalize",
        ),
        (2, "tests/test_x.py", "added regression test", "widened", "finalize"),
    ]


@pytest.mark.core
def test_symlink_root_separation_between_records_root_and_repo_root(
    tmp_path: Path,
) -> None:
    """(2) Symlink proof separating records_root containment from repo_root containment."""
    repo_root, records_root, _ = _setup_repo_layout(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()

    (records_root / "code_link").symlink_to(repo_root / "agent_workflows")
    (repo_root / "escape_link").symlink_to(outside)

    # code_link points inside repo_root but outside records_root:
    # refused in ev["path"] and fields["path"], accepted in scope path fields.
    ev_bad_rec = _base_event("create", path="code_link/x.py")
    with pytest.raises(ValueError, match="must resolve inside records root"):
        meta.validate_new_events(
            "ipd", [ev_bad_rec], records_root=records_root, repo_root=repo_root
        )

    ev_bad_field_path = _base_event("set", fields={"path": "code_link/x.py"})
    with pytest.raises(ValueError, match="must resolve inside records root"):
        meta.validate_new_events(
            "ipd", [ev_bad_field_path], records_root=records_root, repo_root=repo_root
        )

    for field_name, sr in (
        ("out_of_scope_paths", "exceeded"),
        ("widened_paths", "widened"),
    ):
        evs_ok = _finalize_event_pair(
            scope_result=sr,
            **{field_name: [{"path": "code_link/x.py", "reason": "inside repo root"}]},
        )
        meta.validate_new_events(
            "ipd", evs_ok, records_root=records_root, repo_root=repo_root
        )

        # escape_link points outside repo_root: refused in both scope path fields.
        evs_escape = _finalize_event_pair(
            scope_result=sr,
            **{field_name: [{"path": "escape_link/secret.py", "reason": "escape"}]},
        )
        with pytest.raises(ValueError, match="must resolve inside repository root"):
            meta.validate_new_events(
                "ipd", evs_escape, records_root=records_root, repo_root=repo_root
            )


@pytest.mark.core
@pytest.mark.parametrize("field_name", ["out_of_scope_paths", "widened_paths"])
@pytest.mark.parametrize(
    ("bad_value", "expected_pattern"),
    [
        pytest.param(
            [{"path": "../x", "reason": "ok"}],
            r"must not contain '\.\.' segments",
            id="dotdot",
        ),
        pytest.param(
            [{"path": "/abs/x.py", "reason": "ok"}],
            r"must be repository-relative",
            id="abs-path",
        ),
        pytest.param(
            [{"path": "", "reason": "ok"}],
            r"non-empty relative path",
            id="empty-str",
        ),
        pytest.param(
            [{"path": ".", "reason": "ok"}],
            r"non-empty relative path",
            id="dot-str",
        ),
        pytest.param(
            [{"path": "agent_workflows/x.py\n- Status: approved", "reason": "ok"}],
            r"newline|control",
            id="embedded-newline",
        ),
        pytest.param(
            [{"path": "agent_workflows/" + "ses_" + "0" * 20 + ".py", "reason": "ok"}],
            r"leak|ses_|sanitizer",
            id="session-token-path",
        ),
        pytest.param(
            [{"path": "agent_workflows/x.py", "reason": "see " + "ses_" + "0" * 20}],
            r"leak|ses_|sanitizer",
            id="session-token-reason",
        ),
        pytest.param(
            {"path": "../x", "reason": "ok"},
            r"must be list",
            id="non-list",
        ),
        pytest.param(
            [123],
            r"must be a dict",
            id="non-str-dict-item",
        ),
        pytest.param(
            [{"reason": "missing path"}],
            r"exact keys \('path', 'reason'\)",
            id="dict-missing-path",
        ),
    ],
)
def test_scope_field_input_safety_refusals(
    tmp_path: Path, field_name: str, bad_value: Any, expected_pattern: str
) -> None:
    """(3) Input-safety, shape, newline, and leak-sanitizer refusals on op: finalize scope fields."""
    repo_root, records_root, _ = _setup_repo_layout(tmp_path)
    sr = "exceeded" if field_name == "out_of_scope_paths" else "widened"
    evs = _finalize_event_pair(scope_result=sr, **{field_name: bad_value})
    with pytest.raises(ValueError, match=expected_pattern) as exc_info:
        meta.validate_new_events(
            "ipd", evs, records_root=records_root, repo_root=repo_root
        )
    assert "R-10" not in str(exc_info.value)


@pytest.mark.core
def test_ev_path_and_fields_path_input_safety_refusals(tmp_path: Path) -> None:
    """(3b) ev['path'] and fields['path'] enforce non-empty, non-'.', newline, and leak refusals."""
    repo_root, records_root, _ = _setup_repo_layout(tmp_path)
    session_path = "plans/pending/" + "ses_" + "0" * 20 + ".ipd.md"

    for bad_path in (
        "",
        ".",
        "plans/pending/a.ipd.md\n- Status: approved",
        session_path,
    ):
        ev_env = _base_event("create", path=bad_path)
        with pytest.raises(ValueError):
            meta.validate_new_events(
                "ipd", [ev_env], records_root=records_root, repo_root=repo_root
            )
        ev_fld = _base_event("set", fields={"path": bad_path})
        with pytest.raises(ValueError):
            meta.validate_new_events(
                "ipd", [ev_fld], records_root=records_root, repo_root=repo_root
            )


@pytest.mark.core
def test_reason_newlines_allowed_and_log_writer_threads_repo_root(
    tmp_path: Path,
) -> None:
    """(3c) Raw newlines in reason pass validation and log append enforces repo_root containment."""
    repo_root, records_root, _ = _setup_repo_layout(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (repo_root / "escape_link").symlink_to(outside)

    plan_path = RecordBuilder(repo_root).materialize(
        "ipd",
        id6="leg001",
        fields={
            "status": "approved",
            "plan_role": "child",
            "title": "Containment Plan",
            "author": "tester",
            "set": "demo",
            "order": 1,
            "scope_paths": "agent_workflows/x.py",
            "item_dependencies": "none",
            "priority": "medium",
            "work_kind": "chore",
            "highest_e_allocated": "01",
            "approval": "2026-11-09, recorded: ok",
        },
        body="# IPD: Containment Plan\n\n## Goal\nG\n",
        destination="plans/pending/leg001.ipd.md",
        overwrite=True,
    )
    log_path = records_root / "meta" / "leg001.jsonl"
    plan_before = hashlib.sha256(plan_path.read_bytes()).hexdigest()
    log_before = hashlib.sha256(log_path.read_bytes()).hexdigest()

    # Raw newlines in reason pass validate_new_events when path resolves inside repo_root.
    evs_newline_reason = _finalize_event_pair(
        scope_result="exceeded",
        out_of_scope_paths=[{"path": "agent_workflows/x.py", "reason": "line1\nline2"}],
        widened_paths=[{"path": "tests/test_x.py", "reason": "lineA\nlineB"}],
    )
    meta.validate_new_events(
        "ipd", evs_newline_reason, records_root=records_root, repo_root=repo_root
    )

    # Refused when escape_link points outside repo_root via artifact_meta.append (dry-run and live).
    ctx = meta.legacy_context(repo_root)
    bad_events = [
        {
            "op": "transition",
            "from": "approved",
            "to": "executed",
            "path": "plans/executed/leg001.ipd.md",
        },
        {"op": "unset", "fields": ["approval"]},
        _finalize_payload(
            scope_result="exceeded",
            out_of_scope_paths=[{"path": "escape_link/secret.py", "reason": "bad"}],
        ),
    ]
    for dry_run in (True, False):
        with pytest.raises(ValueError, match="must resolve inside repository root"):
            meta.append(
                "leg001",
                bad_events,
                expect_seq=1,
                project_context=ctx,
                dry_run=dry_run,
            )
    assert hashlib.sha256(plan_path.read_bytes()).hexdigest() == plan_before
    assert hashlib.sha256(log_path.read_bytes()).hexdigest() == log_before


@pytest.mark.core
@pytest.mark.parametrize("records_parent", [".aw", ".agents"])
def test_nongit_layout_resolves_repo_root_without_collapse_or_climb(
    tmp_path: Path, records_parent: str
) -> None:
    """(4) Non-git .aw/records and .agents/records with repo_root=None resolve to repo, not records_root or outer."""
    outer = tmp_path / "outer_checkout"
    (outer / ".git").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()

    repo = outer / "repo"
    records_root = repo / records_parent / "records"
    records_root.mkdir(parents=True)
    (repo / "agent_workflows").mkdir()
    (repo / "outer_link").symlink_to(outer)
    (repo / "outside_link").symlink_to(outside)

    # Succeeds for repo-relative path outside records_root (did not collapse onto records_root).
    evs_ok = _finalize_event_pair(
        scope_result="exceeded",
        out_of_scope_paths=[{"path": "agent_workflows/x.py", "reason": "ok"}],
        widened_paths=[{"path": "agent_workflows/y.py", "reason": "widened ok"}],
    )
    meta.validate_new_events("ipd", evs_ok, records_root=records_root, repo_root=None)

    # Refuses symlink into outer_checkout (did not climb into outer .git checkout).
    evs_outer = _finalize_event_pair(
        scope_result="exceeded",
        out_of_scope_paths=[{"path": "outer_link/sibling.py", "reason": "climb"}],
    )
    with pytest.raises(ValueError, match="must resolve inside repository root"):
        meta.validate_new_events(
            "ipd", evs_outer, records_root=records_root, repo_root=None
        )

    # Refuses symlink outside outer_checkout as well.
    evs_outside = _finalize_event_pair(
        scope_result="widened",
        widened_paths=[{"path": "outside_link/secret.py", "reason": "outside"}],
    )
    with pytest.raises(ValueError, match="must resolve inside repository root"):
        meta.validate_new_events(
            "ipd", evs_outside, records_root=records_root, repo_root=None
        )


# --------------------------------------------------------------------------------------
# IPD 66das-ser29 (E-03 / V-03): Finalize scope fields in phase B and log replay
# --------------------------------------------------------------------------------------


def _init_git_repo(repo_root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=repo_root, check=True)
    subprocess.run(
        ["git", "config", "user.email", "t@example.invalid"],
        cwd=repo_root,
        check=True,
    )
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo_root, check=True)
    (repo_root / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")


def _commit_all(repo_root: Path, message: str) -> None:
    subprocess.run(["git", "add", "-A"], cwd=repo_root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", message], cwd=repo_root, check=True)


def _completed_child_plan_body(title: str = "Demo plan") -> str:
    return (
        f"# IPD: {title}\n\n"
        "## Concern\n\nImplement the change.\n\n"
        "## Scope\n\nScoped edit.\n\n"
        "## Goal\n\nDeliver change.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [x] E-01 Work item\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: performed\n\n"
        "## Project conventions discovered (Step 0)\n\nNone.\n\n"
        "## Findings\n\nNone.\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. E-01.\n\n"
        "## Deferred / out of scope (with reason)\n\n- None.\n\n"
        "## Scope check\n\n- None.\n\n"
        "## Required tests / validation\n\n- None.\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\n- None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [x] V-01 validates E-01\n"
        "  - Required evidence: paste output\n"
        "  - Observed evidence: done, verified.\n"
        "  - Result: pass\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


def _create_completed_child_plan(
    repo: Path,
    *,
    plan_id: str,
    plan_name: str,
    set_name: str = "demo",
    order: int = 1,
    status: str = "approved",
    bucket: str = "pending",
    scope_paths: str = "agent_workflows/demo.py",
) -> Path:
    fields: Dict[str, Any] = {
        "status": status,
        "plan_role": "child",
        "title": f"Plan {plan_id}",
        "author": "tester",
        "set": set_name,
        "order": order,
        "scope_paths": scope_paths,
        "item_dependencies": "none",
        "priority": "medium",
        "work_kind": "chore",
        "highest_e_allocated": "01",
    }
    if status == "approved":
        fields["approval"] = "2026-11-09, human: approved"
    return RecordBuilder(repo).materialize(
        "ipd",
        id6=plan_id,
        fields=fields,
        body=_completed_child_plan_body(f"Plan {plan_id}"),
        destination=f"plans/{bucket}/{plan_name}",
        events=[
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "observed_day": "2026-11-09",
                "reviewer": "tester",
                "message": "APPROVE",
            }
        ],
        overwrite=True,
    )


def _read_scope_exceptions(
    records_root: Path, state_root: Path, id6: str
) -> List[tuple[Any, ...]]:
    conn = meta.open_cache(records_root, state_root)
    try:
        return conn.execute(
            "SELECT ordinal, path, reason, exception_kind, source "
            "FROM scope_exceptions WHERE id6 = ? ORDER BY ordinal",
            (id6,),
        ).fetchall()
    finally:
        conn.close()


def _replay_scope_payload_on_log(
    tmp_path: Path,
    *,
    id6: str,
    scope_fields: Dict[str, Any] | None,
) -> tuple[meta.State, List[tuple[Any, ...]]]:
    """Write a historical 45xew-rij49 JSONL log directly on disk and verify replay()/read()."""
    repo_root, records_root, state_root = _setup_repo_layout(tmp_path / f"wrap_{id6}")
    ctx = meta.legacy_context(repo_root)
    (records_root / "meta").mkdir(parents=True, exist_ok=True)
    exec_md = records_root / "plans" / "executed" / f"{id6}.ipd.md"
    exec_md.write_text(
        meta.render_in_file_mirror(id6, "ipd", "executed") + "# Plan\n",
        encoding="utf-8",
    )

    create_fields: Dict[str, Any] = {
        "id": id6,
        "type": "ipd",
        "status": "approved",
        "approval": "2026-11-09, human: approved",
        "set": "demo",
        "order": 0 if scope_fields is None else 1,
        "plan_role": "orchestrator" if scope_fields is None else "child",
    }
    raw_events: List[Dict[str, Any]] = [
        _base_event(
            "create",
            seq=1,
            append=1,
            path=f"plans/pending/{id6}.ipd.md",
            fields=create_fields,
        ),
        _base_event(
            "transition",
            seq=2,
            append=2,
            **{
                "from": "approved",
                "to": "executed",
                "path": f"plans/executed/{id6}.ipd.md",
            },
        ),
        _base_event("unset", seq=3, append=2, fields=["approval"]),
    ]
    if scope_fields is not None:
        raw_events.append(_base_event("set", seq=4, append=2, fields=scope_fields))

    log_path = records_root / "meta" / f"{id6}.jsonl"
    log_path.write_bytes(
        "".join(meta.encode_event(ev) for ev in raw_events).encode("utf-8")
    )

    replayed_state, _, _, _ = meta.replay(
        id6, "ipd", raw_events, records_root=records_root
    )
    assert replayed_state.status == "executed"

    state = meta.read(id6, project_context=ctx)
    assert state.status == "executed"
    rows = _read_scope_exceptions(records_root, state_root, id6)
    return state, rows


def test_phase_b_finalize_and_log_replay_exceeded(tmp_path: Path) -> None:
    """Finalize exceeded writes untrimmed reasons to log and projects scope_exceptions without inline bullet."""
    repo, records_root, state_root = _setup_repo_layout(tmp_path)
    _init_git_repo(repo)
    LC.clear_checkout_control_root_cache()
    plan_id = "scpf01"
    plan_name = f"20261109-demo-01-{plan_id}-exceeded.ipd.md"
    plan_path = _create_completed_child_plan(
        repo,
        plan_id=plan_id,
        plan_name=plan_name,
        scope_paths="agent_workflows/demo.py",
    )
    (repo / "agent_workflows" / "demo.py").write_text("v1\n", encoding="utf-8")
    _commit_all(repo, "init")

    raw_reason = "reason ; (with parens)\nand newline " + ("x" * 210)
    with support.coordinator_role():
        b_res = LC.begin(
            repo, plan_path, "test-actor", timestamp="2026-11-09T00:00:00Z"
        )
        assert b_res.exit_code == LC.EXIT_OK, b_res.message

        (repo / "agent_workflows" / "demo.py").write_text("v2\n", encoding="utf-8")
        (repo / "agent_workflows" / "extra.py").write_text("extra\n", encoding="utf-8")
        _commit_all(repo, "in-scope and out-of-scope edits")

        f_res = LC.finalize(
            repo,
            plan_path,
            "test-actor",
            "finalize exceeded",
            apply=True,
            scope_reasons={"agent_workflows/extra.py": raw_reason},
            env={},
        )
    assert f_res.exit_code == LC.EXIT_OK, f_res.message

    payload = f_res.evidence["finalize_scope_fields"]
    assert payload == {
        "scope_result": "exceeded",
        "out_of_scope_paths": [
            {"path": "agent_workflows/extra.py", "reason": raw_reason}
        ],
        "widened_paths": [],
    }

    executed_path = records_root / "plans" / "executed" / plan_name
    executed_text = executed_path.read_text(encoding="utf-8")
    assert "- Scope-Exceeded:" not in executed_text

    ctx = meta.legacy_context(repo)
    st_fin = meta.read(plan_id, project_context=ctx)
    assert st_fin.fields["scope_result"] == "exceeded"
    assert st_fin.fields["out_of_scope_paths"] == [
        {"path": "agent_workflows/extra.py", "reason": raw_reason}
    ]
    assert st_fin.fields["widened_paths"] == []
    assert _read_scope_exceptions(records_root, state_root, plan_id) == [
        (1, "agent_workflows/extra.py", raw_reason, "out-of-scope", "finalize")
    ]

    # Log-backed replay preserves full untrimmed reason with ';()' and '\n' intact.
    st_log, log_rows = _replay_scope_payload_on_log(
        tmp_path, id6="logex1", scope_fields=payload
    )
    assert st_log.fields["scope_result"] == "exceeded"
    assert st_log.fields["out_of_scope_paths"] == [
        {"path": "agent_workflows/extra.py", "reason": raw_reason}
    ]
    assert st_log.fields["widened_paths"] == []
    assert log_rows == [
        (1, "agent_workflows/extra.py", raw_reason, "out-of-scope", "finalize")
    ]


@pytest.mark.parametrize("committed", [True, False], ids=["committed", "uncommitted"])
def test_phase_b_finalize_and_log_replay_widened(
    tmp_path: Path, committed: bool
) -> None:
    """Finalize widened (committed and uncommitted) omits - Scope-Exceeded: and persists widened_paths."""
    repo, records_root, state_root = _setup_repo_layout(tmp_path)
    _init_git_repo(repo)
    LC.clear_checkout_control_root_cache()
    plan_id = "scpf02" if committed else "scpf03"
    plan_name = f"20261109-demo-01-{plan_id}-widened.ipd.md"
    plan_path = _create_completed_child_plan(
        repo,
        plan_id=plan_id,
        plan_name=plan_name,
        scope_paths="agent_workflows/demo.py",
    )
    (repo / "agent_workflows" / "demo.py").write_text("v1\n", encoding="utf-8")
    _commit_all(repo, "init")

    ctx = meta.legacy_context(repo)
    raw_reason = "widened ; (with parens) reason"
    with support.coordinator_role():
        b_res = LC.begin(
            repo, plan_path, "test-actor", timestamp="2026-11-09T00:00:00Z"
        )
        assert b_res.exit_code == LC.EXIT_OK, b_res.message

        (repo / "agent_workflows" / "demo.py").write_text("v2\n", encoding="utf-8")
        widen_res = meta.append(
            plan_id,
            [
                {
                    "op": "set",
                    "fields": {
                        "scope_paths": "agent_workflows/demo.py, tests/test_extra.py"
                    },
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )
        assert widen_res["committed"] is True
        (repo / "tests" / "test_extra.py").write_text("extra test\n", encoding="utf-8")
        if committed:
            _commit_all(repo, "widen and commit test_extra.py")
        else:
            subprocess.run(
                [
                    "git",
                    "add",
                    "--",
                    "agent_workflows/demo.py",
                    f".aw/records/meta/{plan_id}.jsonl",
                ],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                [
                    "git",
                    "commit",
                    "-q",
                    "-m",
                    "widen plan leaving test_extra uncommitted",
                ],
                cwd=repo,
                check=True,
            )

        f_res = LC.finalize(
            repo,
            plan_path,
            "test-actor",
            "finalize widened",
            apply=True,
            scope_reasons={"tests/test_extra.py": raw_reason},
            env={},
        )
    assert f_res.exit_code == LC.EXIT_OK, f_res.message

    payload = f_res.evidence["finalize_scope_fields"]
    assert payload == {
        "scope_result": "widened",
        "out_of_scope_paths": [],
        "widened_paths": [{"path": "tests/test_extra.py", "reason": raw_reason}],
    }

    executed_path = records_root / "plans" / "executed" / plan_name
    assert "- Scope-Exceeded:" not in executed_path.read_text(encoding="utf-8")

    st_fin = meta.read(plan_id, project_context=ctx)
    assert st_fin.fields["scope_result"] == "widened"
    assert st_fin.fields["out_of_scope_paths"] == []
    assert st_fin.fields["widened_paths"] == [
        {"path": "tests/test_extra.py", "reason": raw_reason}
    ]
    assert _read_scope_exceptions(records_root, state_root, plan_id) == [
        (1, "tests/test_extra.py", raw_reason, "widened", "finalize")
    ]

    log_id = "logwd1" if committed else "logwd2"
    st_log, log_rows = _replay_scope_payload_on_log(
        tmp_path, id6=log_id, scope_fields=payload
    )
    assert st_log.fields["scope_result"] == "widened"
    assert st_log.fields["out_of_scope_paths"] == []
    assert st_log.fields["widened_paths"] == [
        {"path": "tests/test_extra.py", "reason": raw_reason}
    ]
    assert log_rows == [(1, "tests/test_extra.py", raw_reason, "widened", "finalize")]


def test_phase_b_finalize_and_log_replay_within(tmp_path: Path) -> None:
    """Finalize within omits - Scope-Exceeded: and records scope_result='within' in log."""
    repo, records_root, state_root = _setup_repo_layout(tmp_path)
    _init_git_repo(repo)
    LC.clear_checkout_control_root_cache()
    plan_id = "scpf04"
    plan_name = f"20261109-demo-01-{plan_id}-within.ipd.md"
    plan_path = _create_completed_child_plan(
        repo,
        plan_id=plan_id,
        plan_name=plan_name,
        scope_paths="agent_workflows/demo.py",
    )
    (repo / "agent_workflows" / "demo.py").write_text("v1\n", encoding="utf-8")
    _commit_all(repo, "init")

    with support.coordinator_role():
        b_res = LC.begin(
            repo, plan_path, "test-actor", timestamp="2026-11-09T00:00:00Z"
        )
        assert b_res.exit_code == LC.EXIT_OK, b_res.message

        (repo / "agent_workflows" / "demo.py").write_text("v2\n", encoding="utf-8")
        _commit_all(repo, "in-scope edit")

        f_res = LC.finalize(
            repo,
            plan_path,
            "test-actor",
            "finalize within",
            apply=True,
            env={},
        )
    assert f_res.exit_code == LC.EXIT_OK, f_res.message

    payload = f_res.evidence["finalize_scope_fields"]
    assert payload == {
        "scope_result": "within",
        "out_of_scope_paths": [],
        "widened_paths": [],
    }

    executed_path = records_root / "plans" / "executed" / plan_name
    assert "- Scope-Exceeded:" not in executed_path.read_text(encoding="utf-8")

    ctx = meta.legacy_context(repo)
    st_fin = meta.read(plan_id, project_context=ctx)
    assert st_fin.fields["scope_result"] == "within"
    assert st_fin.fields["out_of_scope_paths"] == []
    assert st_fin.fields["widened_paths"] == []
    assert _read_scope_exceptions(records_root, state_root, plan_id) == []

    st_log, log_rows = _replay_scope_payload_on_log(
        tmp_path, id6="logwn1", scope_fields=payload
    )
    assert st_log.fields["scope_result"] == "within"
    assert st_log.fields["out_of_scope_paths"] == []
    assert st_log.fields["widened_paths"] == []
    assert log_rows == []


def test_phase_b_retire_orchestrator_rollup_and_log_replay(tmp_path: Path) -> None:
    """Orchestrator rollup omits scope fields in both live retire_orchestrator and log replay."""
    repo, records_root, state_root = _setup_repo_layout(tmp_path)
    _init_git_repo(repo)
    LC.clear_checkout_control_root_cache()

    child_id = "cld001"
    child_name = f"20261109-demo-01-{child_id}-child.ipd.md"
    _create_completed_child_plan(
        repo,
        plan_id=child_id,
        plan_name=child_name,
        set_name="demo",
        order=1,
        status="executed",
        bucket="executed",
        scope_paths="agent_workflows/demo.py",
    )

    orch_id = "orc001"
    orch_name = f"20261109-demo-00-{orch_id}-orch.ipd.md"
    orch_path = RecordBuilder(repo).materialize(
        "ipd",
        id6=orch_id,
        fields={
            "status": "approved",
            "plan_role": "orchestrator",
            "title": f"Orch {orch_id}",
            "author": "tester",
            "set": "demo",
            "order": 0,
            "scope_paths": "grandfathered",
            "item_dependencies": "none",
            "priority": "medium",
            "work_kind": "chore",
            "highest_e_allocated": "01",
            "approval": "2026-11-09, human: approved",
        },
        body=(
            f"# IPD: Orch {orch_id}\n\n"
            "## Concern\n\nCoordinate set.\n\n"
            "## Scope\n\nCoordinate children.\n\n"
            "## Goal\n\nCoordinate.\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            "### Task group 1: Child confirmation\n\n"
            f"- [ ] E-01 CONFIRM {child_id} REACHED executed\n"
            "  - Depends on: none\n"
            f"  - Expected outcome: {child_id} reached executed\n"
            "  - Execution state: pending\n\n"
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Id | Child | Depends on |\n"
            "|---|---|---|---|\n"
            f"| 01 | {child_id} | child 01 | none |\n\n"
            "## Completion criteria (the whole Set is done only when)\n\n"
            f"- `{child_id}` is executed.\n\n"
            "## Cross-IPD validation\n\nNone.\n\n"
            "## Deferred / out of scope (with reason)\n\n- None.\n\n"
            "## Scope check\n\n- None.\n\n"
            "## Required tests / validation\n\n- None.\n\n"
            "## Open questions\n\n- None.\n\n"
            "## Validation and cross-check (verify before reporting the Set complete)\n\n"
            "- [ ] V-01 validates E-01\n"
            f"  - Required evidence: {child_id} reached executed\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n\n"
            "## Approval and execution gate\n\nApproved.\n"
        ),
        destination=f"plans/pending/{orch_name}",
        events=[
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "observed_day": "2026-11-09",
                "reviewer": "tester",
                "message": "APPROVE",
            }
        ],
        overwrite=True,
    )
    _commit_all(repo, "init orchestrator set")

    with support.coordinator_role():
        r_res = LC.retire_orchestrator(
            repo,
            orch_path,
            setid="demo",
            actor="aw oc run model=test",
            run_id="run-20261117T000000Z-1",
            apply=True,
            env={},
        )
    assert r_res.exit_code == LC.EXIT_OK, r_res.message
    assert r_res.evidence["finalize_scope_fields"] is None

    executed_orch = records_root / "plans" / "executed" / orch_name
    assert executed_orch.is_file()
    assert "- Scope-Exceeded:" not in executed_orch.read_text(encoding="utf-8")

    ctx = meta.legacy_context(repo)
    st_orch = meta.read(orch_id, project_context=ctx)
    assert st_orch.fields.get("scope_result") is None
    assert st_orch.fields.get("out_of_scope_paths") is None
    assert st_orch.fields.get("widened_paths") is None
    assert _read_scope_exceptions(records_root, state_root, orch_id) == []

    st_log, log_rows = _replay_scope_payload_on_log(
        tmp_path, id6="logro1", scope_fields=None
    )
    assert st_log.fields.get("scope_result") is None
    assert st_log.fields.get("out_of_scope_paths") is None
    assert st_log.fields.get("widened_paths") is None
    assert log_rows == []


@pytest.mark.core
def test_legacy_loader_scope_exceeded_raw_and_metadata_region_boundary(
    tmp_path: Path,
) -> None:
    """Malformed - Scope-Exceeded: sets scope_exceeded_raw; body-prose bullet is ignored (m0001 loader)."""
    _repo, records_root, _ = _setup_repo_layout(tmp_path)

    mal_path = (
        records_root / "plans" / "executed" / "20261109-demo-01-mal001-malformed.ipd.md"
    )
    mal_path.write_text(
        "# IPD: Malformed\n\n"
        "- Id: mal001\n"
        "- Status: executed\n"
        "- Scope-Exceeded: agent_workflows/a.py (ok); bad_segment_without_parens\n\n"
        "## Goal\nG\n",
        encoding="utf-8",
    )
    row_mal, _ = m0001.load_legacy_artifact(mal_path, records_root)
    assert row_mal["fields"]["scope_result"] == "exceeded"
    assert row_mal["fields"]["out_of_scope_paths"] == [
        {"path": "agent_workflows/a.py", "reason": "ok"}
    ]
    assert (
        row_mal["fields"]["scope_exceeded_raw"]
        == "agent_workflows/a.py (ok); bad_segment_without_parens"
    )

    body_path = (
        records_root / "plans" / "executed" / "20261109-demo-01-bdy001-body.ipd.md"
    )
    body_path.write_text(
        "# IPD: Body Quote\n\n"
        "- Id: bdy001\n"
        "- Status: executed\n\n"
        "## Notes\n"
        "- Scope-Exceeded: agent_workflows/fake.py (quoted in body prose)\n",
        encoding="utf-8",
    )
    row_body, _ = m0001.load_legacy_artifact(body_path, records_root)
    assert row_body["fields"].get("scope_result") is None
    assert row_body["fields"].get("out_of_scope_paths") is None


@pytest.mark.core
def test_owned_scope_field_and_enum_refusals_on_log(
    tmp_path: Path,
) -> None:
    """New op: set/unset of scope fields raise ValueError naming op: finalize (R-10) with no disk change; invalid enum stays refused."""
    repo, records_root, _ = _setup_repo_layout(tmp_path)
    _init_git_repo(repo)
    ctx = meta.legacy_context(repo)

    # Log-backed executed plan on disk finalized via op: finalize
    log_id = "logref"
    meta.create(
        log_id,
        "ipd",
        {"status": "approved"},
        "# Plan\n",
        destination=f"plans/pending/{log_id}.ipd.md",
        project_context=ctx,
    )
    meta.append(
        log_id,
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": f"plans/executed/{log_id}.ipd.md",
            },
            _finalize_payload(scope_result="within"),
        ],
        expect_seq=1,
        project_context=ctx,
    )
    log_path = records_root / "meta" / f"{log_id}.jsonl"
    log_sha_before = hashlib.sha256(log_path.read_bytes()).hexdigest()

    # Pending approved plan to prove R-10 refuses even when paired with transition -> executed
    pair_id = "logpr1"
    meta.create(
        pair_id,
        "ipd",
        {"status": "approved"},
        "# Plan\n",
        destination=f"plans/pending/{pair_id}.ipd.md",
        project_context=ctx,
    )
    pair_path = records_root / "meta" / f"{pair_id}.jsonl"
    pair_sha_before = hashlib.sha256(pair_path.read_bytes()).hexdigest()

    sample_values: Dict[str, Any] = {
        "scope_result": "within",
        "out_of_scope_paths": [{"path": "agent_workflows/x.py", "reason": "late"}],
        "widened_paths": [{"path": "tests/test_x.py", "reason": "late"}],
    }
    for fname, fval in sample_values.items():
        # Standalone set/unset via append and validate_new_events
        with pytest.raises(ValueError, match="op: finalize"):
            meta.append(
                log_id,
                [{"op": "set", "fields": {fname: fval}}],
                expect_seq=3,
                project_context=ctx,
            )
        with pytest.raises(ValueError, match="op: finalize"):
            meta.append(
                log_id,
                [{"op": "unset", "fields": [fname]}],
                expect_seq=3,
                project_context=ctx,
            )
        with pytest.raises(ValueError, match="op: finalize"):
            meta.validate_new_events(
                "ipd",
                [_base_event("set", fields={fname: fval})],
                records_root=records_root,
                repo_root=repo,
                migration_import=False,
            )
        with pytest.raises(ValueError, match="op: finalize"):
            meta.validate_new_events(
                "ipd",
                [_base_event("unset", fields=[fname])],
                records_root=records_root,
                repo_root=repo,
                migration_import=False,
            )

        # Paired with transition -> executed via append, validate_new_events, and _check_owned_fields
        trans_payload = {
            "op": "transition",
            "from": "approved",
            "to": "executed",
            "path": f"plans/executed/{pair_id}.ipd.md",
        }
        with pytest.raises(ValueError, match="op: finalize"):
            meta.append(
                pair_id,
                [trans_payload, {"op": "set", "fields": {fname: fval}}],
                expect_seq=1,
                project_context=ctx,
            )
        with pytest.raises(ValueError, match="op: finalize"):
            meta.append(
                pair_id,
                [trans_payload, {"op": "unset", "fields": [fname]}],
                expect_seq=1,
                project_context=ctx,
            )
        trans_ev = _base_event(
            "transition",
            seq=1,
            append=1,
            **{k: v for k, v in trans_payload.items() if k != "op"},
        )
        with pytest.raises(ValueError, match="op: finalize"):
            meta.validate_new_events(
                "ipd",
                [trans_ev, _base_event("set", seq=2, append=1, fields={fname: fval})],
                records_root=records_root,
                repo_root=repo,
                migration_import=False,
            )
        with pytest.raises(ValueError, match="op: finalize"):
            meta.validate_new_events(
                "ipd",
                [trans_ev, _base_event("unset", seq=2, append=1, fields=[fname])],
                records_root=records_root,
                repo_root=repo,
                migration_import=False,
            )
        with pytest.raises(ValueError, match="op: finalize"):
            meta._check_owned_fields(
                "ipd",
                [trans_payload, {"op": "set", "fields": {fname: fval}}],
                "approved",
            )
        with pytest.raises(ValueError, match="op: finalize"):
            meta._check_owned_fields(
                "ipd",
                [trans_payload, {"op": "unset", "fields": [fname]}],
                "approved",
            )

        # migration_import=True continues accepting historical op: set imports
        meta.validate_new_events(
            "ipd",
            [trans_ev, _base_event("set", seq=2, append=1, fields={fname: fval})],
            records_root=records_root,
            repo_root=repo,
            migration_import=True,
        )

    # Invalid scope_result enum refuses in validate_event, validate_new_events, and log append
    bad_enum_ev = _base_event("set", fields={"scope_result": "invalid_enum"})
    with pytest.raises(ValueError, match="invalid scope_result"):
        meta.validate_event(bad_enum_ev, "ipd")
    with pytest.raises(ValueError, match="invalid scope_result"):
        meta.validate_new_events(
            "ipd", [bad_enum_ev], records_root=records_root, repo_root=repo
        )

    log_bad_id = "logbad"
    meta.create(
        log_bad_id,
        "ipd",
        {"status": "approved"},
        "# Plan\n",
        destination=f"plans/pending/{log_bad_id}.ipd.md",
        project_context=ctx,
    )
    log_bad_path = records_root / "meta" / f"{log_bad_id}.jsonl"
    log_bad_before = hashlib.sha256(log_bad_path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="invalid scope_result"):
        meta.append(
            log_bad_id,
            [
                {
                    "op": "transition",
                    "from": "approved",
                    "to": "executed",
                    "path": f"plans/executed/{log_bad_id}.ipd.md",
                },
                {"op": "set", "fields": {"scope_result": "invalid_enum"}},
            ],
            expect_seq=1,
            project_context=ctx,
        )
    with pytest.raises(ValueError, match="invalid scope_result"):
        meta.append(
            log_bad_id,
            [
                {
                    "op": "transition",
                    "from": "approved",
                    "to": "executed",
                    "path": f"plans/executed/{log_bad_id}.ipd.md",
                },
                _finalize_payload(scope_result="invalid_enum"),
            ],
            expect_seq=1,
            project_context=ctx,
        )

    assert hashlib.sha256(log_path.read_bytes()).hexdigest() == log_sha_before
    assert hashlib.sha256(pair_path.read_bytes()).hexdigest() == pair_sha_before
    assert hashlib.sha256(log_bad_path.read_bytes()).hexdigest() == log_bad_before


# --------------------------------------------------------------------------------------
# IPD 87mof-biw64 (E-02 / V-02): Strict 34yef-mak44 R-01 writer refusal of bare
# transition -> executed appends
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_writer_refuses_bare_executed_transitions_and_accepts_finalize_or_rollup(
    tmp_path: Path,
) -> None:
    """meta.append refuses bare non-orchestrator and pathless orchestrator executed transitions
    without mutating disk, while accepting op: finalize and orchestrator rollup retirements."""
    repo, records_root, _ = _setup_repo_layout(tmp_path)
    _init_git_repo(repo)
    ctx = meta.legacy_context(repo)

    # (1a) Child plan (plan_role='child', order=1): bare transition -> executed refused
    # both without path and with path; on-disk log bytes stay untouched.
    child_id = "r01ch1"
    meta.create(
        child_id,
        "ipd",
        {"status": "approved", "plan_role": "child", "set": "demo", "order": 1},
        "# Child Plan\n",
        destination=f"plans/pending/{child_id}.ipd.md",
        project_context=ctx,
    )
    child_log = records_root / "meta" / f"{child_id}.jsonl"
    child_sha_before = hashlib.sha256(child_log.read_bytes()).hexdigest()

    for bare_ev in (
        {"op": "transition", "from": "approved", "to": "executed"},
        {
            "op": "transition",
            "from": "approved",
            "to": "executed",
            "path": f"plans/executed/{child_id}.ipd.md",
        },
        {
            "op": "transition",
            "from": "approved",
            "to": " executed ",
            "path": f"plans/executed/{child_id}.ipd.md",
        },
    ):
        with pytest.raises(ValueError, match="op: finalize"):
            meta.append(child_id, [bare_ev], expect_seq=1, project_context=ctx)
        assert hashlib.sha256(child_log.read_bytes()).hexdigest() == child_sha_before

    # (1b) Absent plan_role with order=1 (non-orchestrator per OQ-29): refused even with path.
    no_role_id = "r01ch2"
    meta.create(
        no_role_id,
        "ipd",
        {"status": "approved", "set": "demo", "order": 1},
        "# No-Role Child Plan\n",
        destination=f"plans/pending/{no_role_id}.ipd.md",
        project_context=ctx,
    )
    no_role_log = records_root / "meta" / f"{no_role_id}.jsonl"
    no_role_sha_before = hashlib.sha256(no_role_log.read_bytes()).hexdigest()

    with pytest.raises(ValueError, match="op: finalize"):
        meta.append(
            no_role_id,
            [
                {
                    "op": "transition",
                    "from": "approved",
                    "to": "executed",
                    "path": f"plans/executed/{no_role_id}.ipd.md",
                }
            ],
            expect_seq=1,
            project_context=ctx,
        )
    assert hashlib.sha256(no_role_log.read_bytes()).hexdigest() == no_role_sha_before

    # (1c) Multi-transition append group on child (reviewed -> approved then approved -> executed):
    # cannot bypass R-01 by placing another transition first in the append group.
    multi_id = "r01ch3"
    meta.create(
        multi_id,
        "ipd",
        {"status": "reviewed", "plan_role": "child", "set": "demo", "order": 2},
        "# Multi-Transition Child Plan\n",
        destination=f"plans/pending/{multi_id}.ipd.md",
        project_context=ctx,
    )
    multi_log = records_root / "meta" / f"{multi_id}.jsonl"
    multi_sha_before = hashlib.sha256(multi_log.read_bytes()).hexdigest()

    with pytest.raises(ValueError, match="op: finalize"):
        meta.append(
            multi_id,
            [
                {"op": "transition", "from": "reviewed", "to": "approved"},
                {
                    "op": "transition",
                    "from": "approved",
                    "to": "executed",
                    "path": f"plans/executed/{multi_id}.ipd.md",
                },
            ],
            expect_seq=1,
            project_context=ctx,
        )
    assert hashlib.sha256(multi_log.read_bytes()).hexdigest() == multi_sha_before

    # (2) Orchestrator plan: bare transition -> executed refused when path is missing,
    # empty, whitespace-only, or untrimmed; on-disk log bytes stay untouched.
    for orch_id, orch_fields in (
        (
            "r01or1",
            {
                "status": "approved",
                "plan_role": "orchestrator",
                "set": "demo",
                "order": 0,
            },
        ),
        (
            "r01or2",
            {"status": "approved", "set": "demo", "order": 0},
        ),
    ):
        meta.create(
            orch_id,
            "ipd",
            orch_fields,
            f"# Orch {orch_id}\n",
            destination=f"plans/pending/{orch_id}.ipd.md",
            project_context=ctx,
        )
        orch_log = records_root / "meta" / f"{orch_id}.jsonl"
        orch_sha_before = hashlib.sha256(orch_log.read_bytes()).hexdigest()

        # Missing path: refused by replay's R-01 / OQ-29 check naming op: finalize and path.
        with pytest.raises(ValueError, match=r"op: finalize.*path"):
            meta.append(
                orch_id,
                [{"op": "transition", "from": "approved", "to": "executed"}],
                expect_seq=1,
                project_context=ctx,
            )
        assert hashlib.sha256(orch_log.read_bytes()).hexdigest() == orch_sha_before

        # Empty, whitespace-only, and untrimmed paths: refused with disk unchanged.
        for bad_path in ("", "   ", f" plans/executed/{orch_id}.ipd.md "):
            with pytest.raises(ValueError):
                meta.append(
                    orch_id,
                    [
                        {
                            "op": "transition",
                            "from": "approved",
                            "to": "executed",
                            "path": bad_path,
                        }
                    ],
                    expect_seq=1,
                    project_context=ctx,
                )
            assert hashlib.sha256(orch_log.read_bytes()).hexdigest() == orch_sha_before

    # (3) Accepted: child AND orchestrator transition -> executed paired with op: finalize.
    res_child_fin = meta.append(
        child_id,
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": f"plans/executed/{child_id}.ipd.md",
            },
            _finalize_payload(scope_result="within"),
        ],
        expect_seq=1,
        project_context=ctx,
    )
    assert res_child_fin["committed"] is True
    assert res_child_fin["status"] == "executed"

    orch_fin_id = "r01of1"
    meta.create(
        orch_fin_id,
        "ipd",
        {"status": "approved", "plan_role": "orchestrator", "set": "demo", "order": 0},
        "# Hand-Finalized Orch\n",
        destination=f"plans/pending/{orch_fin_id}.ipd.md",
        project_context=ctx,
    )
    res_orch_fin = meta.append(
        orch_fin_id,
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": f"plans/executed/{orch_fin_id}.ipd.md",
            },
            _finalize_payload(scope_result="within"),
        ],
        expect_seq=1,
        project_context=ctx,
    )
    assert res_orch_fin["committed"] is True
    assert res_orch_fin["status"] == "executed"

    # (4) Accepted: orchestrator rollup retirement (plan_role='orchestrator' AND absent
    # plan_role with order=0) carrying a non-empty trimmed path and no op: finalize.
    for orch_id in ("r01or1", "r01or2"):
        res_rollup = meta.append(
            orch_id,
            [
                {
                    "op": "transition",
                    "from": "approved",
                    "to": "executed",
                    "path": f"plans/executed/{orch_id}.ipd.md",
                }
            ],
            expect_seq=1,
            project_context=ctx,
        )
        assert res_rollup["committed"] is True
        assert res_rollup["status"] == "executed"
