"""Behavioral core tests for discharged artifact gate visibility in aw attention and runner reports.

Covers IPD ``87qas-dah17`` (Set ``multifrombk``, Order 03; graduating backlog ``20voc-xoc18``):
  1. Read-only discharged artifact gate detection (``Item.gate_discharged``, ``SCHEMA_VERSION = 8``,
     ``MAPPING_VERSION = 1``) across ``scan()``, ``_scan_db_first()``, CLI ``use_db_first``,
     ``--format json``, ``--json``, ``--check --json``, ``--agent`` / ``--agent --verbose``
     (``discharged-gates`` evidence, valid ``aw.agent/v1``), ``aw attention --check`` (exit 0),
     legacy metadata-absent fallback via ``check_engine.resolve_gate_ref``, and active/parked/
     superseded non-discharged negatives.
  2. Distinct rendering of ``[gate-discharged: <target_id> (<target_status>)]`` across
     ``_render_item_row`` (colored and uncolored), uncolored ``render_board`` (with default
     ``legend=False`` and explicit ``legend=True``), ``render_table`` (colored and uncolored,
     including shared-gate groups of 2+ discharged items where ``gate_in_header=True``).
  3. Report-only runner discharged-gate follow-up in ``runner_shared`` (``find_discharged_gate_backlog_items``,
     ``report_discharged_gate_backlog_items``, ``render_discharged_gate_notes``, ``execute_item_core``,
     ``dispatch_orchestrator_item``, ``write_report``) across both ``oc`` and ``agy`` drivers:
     emits ``discharged-gate-backlog-items`` in ``events.jsonl``, prints explicit unblock/close
     remediation commands with sanitized repo-relative or logical ``.aw/records/...`` evidence
     paths (zero absolute host paths), renders ``## Discharged Artifact Gates`` in
     ``execution-report.md``, leaves blocked backlog items unmodified on disk, and emits nothing
     on failed/unmerged executions or unaffected runs.
"""

from __future__ import annotations

import io
import json
import re
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from agent_workflows import (
    agent_schema,
    attention as att,
    cli,
    runner_shared,
    term as T,
)
from agent_workflows.runners import agy as agy_runner
from agent_workflows.runners import oc as oc_runner
from tests.record_builder import RecordBuilder


ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

PLAN_DONE = "41bap-kuz11"
PLAN_DONE_COMPACT = "41BAPKUZ11"
PLAN_PENDING = "42cop-mux22"
PLAN_SUPERSEDED = "43dup-nay33"
ORCH_DONE = "44fap-pez44"
SPEC_DONE = "51gip-qaz55"
SPEC_DEFERRED_ON_SPEC = "52hop-reb66"
SPEC_DEFERRED_ON_BKL = "53jup-soc77"
SPEC_DEFERRED_ON_PARKED = "54kap-ted88"
BKL_DONE = "61mep-vug99"
BKL_OPEN = "62mop-wax10"
BKL_PARKED = "63nup-yez12"
BKL_BLOCKED_ON_PLAN = "64pop-zib13"
BKL_BLOCKED_ON_PLAN_2 = "65qup-cab14"
BKL_BLOCKED_ON_PENDING = "66rap-dec15"
BKL_BLOCKED_ON_SUPERSEDED = "67sep-fod16"
BKL_BLOCKED_ON_PATH = "68tip-gug17"
BKL_BLOCKED_TODO = "69vop-hih18"


def _strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    for rel in (
        ".aw/records/releases",
        ".aw/records/backlog/open",
        ".aw/records/backlog/graduated",
        ".aw/records/backlog/done",
        ".aw/records/backlog/blocked",
        ".aw/records/backlog/parked",
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/plans/superseded",
        ".aw/records/specs/draft",
        ".aw/records/specs/to-review",
        ".aw/records/specs/approved",
        ".aw/records/specs/implemented",
        ".aw/records/specs/deferred",
        ".aw/records/meta",
        ".aw/config",
        ".aw/state",
    ):
        (repo / rel).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"metadata_schema": 2}), encoding="utf-8"
    )
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    (repo / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "add", ".gitignore", ".aw/config/project.json", "README.md")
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


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    snap: dict[str, bytes] = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if rel.startswith(".git/") or rel.startswith(".aw/state/"):
            continue
        snap[rel] = p.read_bytes()
    return snap


def _add_plan(
    repo: Path,
    pid: str,
    *,
    status: str = "executed",
    disposition: str = "executed",
    set_id: str = "gset",
    order: int = 1,
    slug: str = "plan",
    plan_role: str = "child",
) -> Path:
    return RecordBuilder(repo).plan(
        title=f"Plan {pid}",
        id6=pid,
        status=status,
        disposition=disposition,
        when="2026-12-01",
        set=set_id,
        order=order,
        slug=slug,
        plan_role=plan_role,
        scope_paths="README.md",
        item_dependencies="none",
        work_kind="feature",
        priority="medium",
        author="tester",
        history=[f"- 2026-12-01 {status} (test): {status}"],
        body=f"# IPD: Plan {pid}\n",
    )


def _add_backlog(
    repo: Path,
    bid: str,
    *,
    status: str = "blocked",
    gate_kind: str | None = None,
    gate_ref: str | None = None,
    set_id: str = "gset",
    order: int = 1,
    slug: str = "item",
) -> Path:
    extra: dict[str, Any] = {
        "priority": "medium",
        "work_kind": "feature",
    }
    if gate_kind is not None:
        extra["gate_kind"] = gate_kind
    if gate_ref is not None:
        extra["gate_ref"] = gate_ref
    return RecordBuilder(repo).backlog(
        id6=bid,
        status=status,
        set=set_id,
        order=order,
        when="2026-12-01",
        slug=slug,
        summary=f"Backlog item {bid}",
        history=[f"- 2026-12-01 {status} (test): {status}"],
        **extra,
    )


def _add_spec(
    repo: Path,
    sid: str,
    *,
    status: str = "implemented",
    gate_kind: str | None = None,
    gate_ref: str | None = None,
    set_id: str = "gset",
    order: int = 1,
    slug: str = "spec",
) -> Path:
    extra: dict[str, Any] = {}
    if gate_kind is not None:
        extra["gate_kind"] = gate_kind
    if gate_ref is not None:
        extra["gate_ref"] = gate_ref
    return RecordBuilder(repo).spec(
        id6=sid,
        title=f"Spec {sid}",
        status=status,
        set=set_id,
        order=order,
        when="2026-12-01",
        slug=slug,
        history=[f"- 2026-12-01 {status} (test): {status}"],
        body=f"# Spec {sid}\n",
        **extra,
    )


# --------------------------------------------------------------------------------------
# 1. aw attention discharged artifact gate detection, parity, JSON/agent, read-only (E-01)
# --------------------------------------------------------------------------------------


def test_discharged_gates_scan_db_first_json_agent_and_readonly(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    done_plan_path = _add_plan(
        repo, PLAN_DONE, status="executed", disposition="executed", order=1, slug="done"
    )
    _add_plan(
        repo,
        PLAN_PENDING,
        status="approved",
        disposition="pending",
        order=2,
        slug="pending",
    )
    _add_plan(
        repo,
        PLAN_SUPERSEDED,
        status="superseded",
        disposition="superseded",
        order=3,
        slug="superseded",
    )
    _add_spec(repo, SPEC_DONE, status="implemented", order=1, slug="done-spec")
    _add_backlog(repo, BKL_DONE, status="done", order=1, slug="done-bkl")
    _add_backlog(repo, BKL_OPEN, status="open", order=2, slug="open-bkl")
    _add_backlog(repo, BKL_PARKED, status="parked", order=3, slug="parked-bkl")

    # Discharged carriers
    _add_backlog(
        repo,
        BKL_BLOCKED_ON_PLAN,
        status="blocked",
        gate_kind="artifact",
        gate_ref=PLAN_DONE,
        order=4,
        slug="blk-on-plan",
    )
    _add_backlog(
        repo,
        BKL_BLOCKED_ON_PATH,
        status="blocked",
        gate_kind="artifact",
        gate_ref=f".aw/records/plans/pending/{done_plan_path.name}",
        order=5,
        slug="blk-on-path",
    )
    _add_spec(
        repo,
        SPEC_DEFERRED_ON_SPEC,
        status="deferred",
        gate_kind="artifact",
        gate_ref=SPEC_DONE,
        order=2,
        slug="def-on-spec",
    )
    _add_spec(
        repo,
        SPEC_DEFERRED_ON_BKL,
        status="deferred",
        gate_kind="artifact",
        gate_ref=BKL_DONE,
        order=3,
        slug="def-on-bkl",
    )

    # Non-discharged carriers (active blocker, superseded target, parked target, todo gate)
    _add_backlog(
        repo,
        BKL_BLOCKED_ON_PENDING,
        status="blocked",
        gate_kind="artifact",
        gate_ref=PLAN_PENDING,
        order=6,
        slug="blk-on-pending",
    )
    _add_backlog(
        repo,
        BKL_BLOCKED_ON_SUPERSEDED,
        status="blocked",
        gate_kind="artifact",
        gate_ref=PLAN_SUPERSEDED,
        order=7,
        slug="blk-on-sup",
    )
    _add_spec(
        repo,
        SPEC_DEFERRED_ON_PARKED,
        status="deferred",
        gate_kind="artifact",
        gate_ref=BKL_PARKED,
        order=4,
        slug="def-on-parked",
    )
    _add_backlog(
        repo,
        BKL_BLOCKED_TODO,
        status="blocked",
        gate_kind="todo",
        gate_ref="T-42",
        order=8,
        slug="blk-todo",
    )

    _commit_all(repo, "seed discharged gate fixtures")
    before_snap = _snapshot_tree(repo)
    assert _git(repo, "status", "--porcelain") == ""

    # 1a. Parity between scan() and _scan_db_first()
    items_scan, drift_scan = att.scan(repo)
    items_db, drift_db, _ = att._scan_db_first(repo)
    assert drift_scan == []
    assert drift_db == []

    scan_gd = {it.id: it.gate_discharged for it in items_scan}
    db_gd = {it.id: it.gate_discharged for it in items_db}
    assert scan_gd == db_gd

    expected_discharged = {
        BKL_BLOCKED_ON_PLAN: {
            "target_id": PLAN_DONE,
            "target_type": "plans",
            "target_status": "executed",
        },
        BKL_BLOCKED_ON_PATH: {
            "target_id": PLAN_DONE,
            "target_type": "plans",
            "target_status": "executed",
        },
        SPEC_DEFERRED_ON_SPEC: {
            "target_id": SPEC_DONE,
            "target_type": "specs",
            "target_status": "implemented",
        },
        SPEC_DEFERRED_ON_BKL: {
            "target_id": BKL_DONE,
            "target_type": "backlog",
            "target_status": "done",
        },
    }
    for cid, exp in expected_discharged.items():
        assert scan_gd[cid] == exp
        assert db_gd[cid] == exp

    for non_discharged in (
        BKL_BLOCKED_ON_PENDING,
        BKL_BLOCKED_ON_SUPERSEDED,
        SPEC_DEFERRED_ON_PARKED,
        BKL_BLOCKED_TODO,
        BKL_OPEN,
    ):
        assert scan_gd[non_discharged] is None
        assert db_gd[non_discharged] is None

    # 1b. Narrowed type filter (-t backlog) via CLI use_db_first still resolves target plan
    rc_narrow, out_narrow, err_narrow = _run_cli(
        ["attention", "--dir", str(repo), "-t", "backlog", "--format", "json"]
    )
    assert rc_narrow == 0, err_narrow
    narrow_payload = json.loads(out_narrow)
    assert narrow_payload["schema_version"] == att.SCHEMA_VERSION
    assert narrow_payload["mapping_version"] == 1
    narrow_by_id = {it["id"]: it["gate_discharged"] for it in narrow_payload["items"]}
    assert narrow_by_id[BKL_BLOCKED_ON_PLAN] == expected_discharged[BKL_BLOCKED_ON_PLAN]
    assert narrow_by_id[BKL_BLOCKED_ON_PENDING] is None

    # 1c. --format json and --json emit current schema_version and gate_discharged
    for extra_args in (["--format", "json"], ["--json"]):
        rc, out, err = _run_cli(["attention", "--dir", str(repo), *extra_args])
        assert rc == 0, err
        payload = json.loads(out)
        assert payload["schema_version"] == att.SCHEMA_VERSION
        assert payload["mapping_version"] == 1
        assert payload["valid"] is True
        by_id = {it["id"]: it for it in payload["items"]}
        for cid, exp in expected_discharged.items():
            assert by_id[cid]["gate_discharged"] == exp
        assert by_id[BKL_BLOCKED_ON_PENDING]["gate_discharged"] is None

    # 1d. --check and --check --json exit 0 and emit gate_discharged in data["items"]
    rc_chk, out_chk, err_chk = _run_cli(["attention", "--dir", str(repo), "--check"])
    assert rc_chk == 0, f"{out_chk}\n{err_chk}"

    rc_chk_json, out_chk_json, err_chk_json = _run_cli(
        ["attention", "--dir", str(repo), "--check", "--json"]
    )
    assert rc_chk_json == 0, err_chk_json
    chk_payload = json.loads(out_chk_json)
    chk_items = {it["id"]: it["gate_discharged"] for it in chk_payload["data"]["items"]}
    assert chk_items[BKL_BLOCKED_ON_PLAN] == expected_discharged[BKL_BLOCKED_ON_PLAN]
    assert chk_items[BKL_BLOCKED_ON_PENDING] is None

    # 1e. --agent and --agent --verbose emit valid aw.agent/v1 with discharged-gates evidence
    for agent_flags in (["--agent"], ["--agent", "--verbose"]):
        rc_ag, out_ag, err_ag = _run_cli(
            ["attention", "--dir", str(repo), *agent_flags]
        )
        assert rc_ag == 0, err_ag
        ag_rec = json.loads(out_ag)
        assert ag_rec["schema"] == "aw.agent/v1"
        assert ag_rec["outcome"] == "clean"
        assert agent_schema.validate_agent_record(ag_rec) == []
        ev_entries = ag_rec.get("evidence", [])
        assert any(
            (e == "discharged-gates:4")
            or (
                isinstance(e, dict)
                and e.get("key") == "discharged-gates"
                and e.get("value") == 4
            )
            for e in ev_entries
        ), f"missing discharged-gates evidence in {ev_entries!r}"

    # 1f. Read-only invariant: tracked files untouched and working tree clean
    assert _snapshot_tree(repo) == before_snap
    assert _git(repo, "status", "--porcelain") == ""


def test_discharged_gates_legacy_fallback_without_meta_logs(tmp_path: Path) -> None:
    """When artifact_meta.read cannot resolve a target, _annotate_discharged_gates falls back to resolve_gate_ref."""
    repo = _init_repo(tmp_path, name="fallback_repo")
    _add_plan(repo, PLAN_DONE, status="executed", disposition="executed", order=1)
    blk_path = _add_backlog(
        repo,
        BKL_BLOCKED_ON_PLAN,
        status="blocked",
        gate_kind="artifact",
        gate_ref=PLAN_DONE,
        order=1,
        slug="waiting",
    )
    _commit_all(repo, "seed fallback fixture")

    raw_item = att.Item(
        id=BKL_BLOCKED_ON_PLAN,
        path=blk_path.relative_to(repo).as_posix(),
        tree="backlog",
        native_status="blocked",
        attention_class="blocked",
        gate={"kind": "artifact", "ref": PLAN_DONE},
        last_history_at="2026-12-01",
    )
    # Force artifact_meta.read to fail so _annotate_discharged_gates must fall back to check_engine.resolve_gate_ref
    with patch(
        "agent_workflows.artifact_meta.read",
        side_effect=RuntimeError("no metadata log"),
    ):
        annotated = att._annotate_discharged_gates([raw_item], repo_root=repo)

    assert len(annotated) == 1
    assert annotated[0].gate_discharged == {
        "target_id": PLAN_DONE,
        "target_type": "plans",
        "target_status": "executed",
    }


# --------------------------------------------------------------------------------------
# 2. Rendering across compact row, uncolored board, table, and shared-gate groups (E-02)
# --------------------------------------------------------------------------------------


def test_discharged_gate_rendering_rows_board_table_and_shared_gate(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    _add_plan(repo, PLAN_DONE, status="executed", disposition="executed", order=1)
    _add_plan(repo, PLAN_PENDING, status="approved", disposition="pending", order=2)
    # Two blocked items sharing the SAME discharged Gate-Ref (triggers _shared_gate_ref hoisting)
    _add_backlog(
        repo,
        BKL_BLOCKED_ON_PLAN,
        status="blocked",
        gate_kind="artifact",
        gate_ref=PLAN_DONE,
        order=1,
        slug="shared-one",
    )
    _add_backlog(
        repo,
        BKL_BLOCKED_ON_PLAN_2,
        status="blocked",
        gate_kind="artifact",
        gate_ref=PLAN_DONE,
        order=2,
        slug="shared-two",
    )
    _add_backlog(
        repo,
        BKL_BLOCKED_ON_PENDING,
        status="blocked",
        gate_kind="artifact",
        gate_ref=PLAN_PENDING,
        order=3,
        slug="active-blocker",
    )
    _commit_all(repo, "seed rendering fixtures")

    items, drift = att.scan(repo)
    by_id = {it.id: it for it in items}
    it_dis1 = by_id[BKL_BLOCKED_ON_PLAN]
    it_dis2 = by_id[BKL_BLOCKED_ON_PLAN_2]
    it_act = by_id[BKL_BLOCKED_ON_PENDING]

    expected_badge = f"[gate-discharged: {PLAN_DONE} (executed)]"
    expected_legend = "legend: [gate-discharged: ...] artifact gate target is done (aw backlog set <id> --status open | --status done --evidence <path>)"

    # 2a. _render_item_row colored (including gate_in_header=True) and uncolored
    colored_term = T.Term(color=True)
    plain_term = T.Term(color=False)

    row_col_hoisted = att._render_item_row(
        it_dis1, "blocked", colored_term, True, False, gate_in_header=True
    )
    assert "\x1b[" in row_col_hoisted
    assert expected_badge in _strip_ansi(row_col_hoisted)

    row_plain = att._render_item_row(
        it_dis1, "blocked", plain_term, False, False, gate_in_header=False
    )
    assert f"[gate artifact: {PLAN_DONE}]" in row_plain
    assert expected_badge in row_plain

    row_active_plain = att._render_item_row(
        it_act, "blocked", plain_term, False, False, gate_in_header=False
    )
    assert "[gate-discharged:" not in row_active_plain

    # 2b. Uncolored render_board: default legend=False omits legend; explicit legend=True includes it
    board_default = att.render_board(
        [it_dis1, it_dis2], drift, term=plain_term, repo_root=repo
    )
    assert board_default.count(expected_badge) == 2
    assert f"[gate artifact: {PLAN_DONE}]" in board_default
    assert expected_legend not in board_default

    board_with_legend = att.render_board(
        [it_dis1, it_dis2], drift, term=plain_term, legend=True, repo_root=repo
    )
    assert board_with_legend.count(expected_badge) == 2
    assert expected_legend in board_with_legend

    # Explicit order_by on uncolored render_board with legend=True also renders legend
    board_ordered_legend = att.render_board(
        [it_dis1],
        drift,
        term=plain_term,
        legend=True,
        order_by="path",
        repo_root=repo,
    )
    assert expected_badge in board_ordered_legend
    assert expected_legend in board_ordered_legend

    # CLI --no-color preserves default legend=False
    rc_nc, out_nc, err_nc = _run_cli(
        ["attention", "--dir", str(repo), "-t", "backlog", "--no-color"]
    )
    assert rc_nc == 0, err_nc
    assert out_nc.count(expected_badge) == 2
    assert expected_legend not in out_nc

    # 2c. render_table: shared-gate hoisting (2+ discharged items) STILL shows badge on every row + legend
    table_shared_colored = att.render_table(
        [it_dis1, it_dis2],
        drift,
        term=colored_term,
        legend=True,
        repo_root=repo,
    )
    plain_shared = _strip_ansi(table_shared_colored)
    assert "all 2 gated by" in plain_shared
    assert plain_shared.count(expected_badge) == 2
    assert expected_legend in plain_shared

    table_shared_plain = att.render_table(
        [it_dis1, it_dis2],
        drift,
        term=plain_term,
        legend=True,
        repo_root=repo,
    )
    assert "all 2 gated by" in table_shared_plain
    assert table_shared_plain.count(expected_badge) == 2
    assert expected_legend in table_shared_plain

    # Active-only table emits no discharged badge and no discharged legend
    table_active = att.render_table(
        [it_act],
        drift,
        term=plain_term,
        legend=True,
        repo_root=repo,
    )
    assert "[gate-discharged:" not in table_active
    assert expected_legend not in table_active


# --------------------------------------------------------------------------------------
# 3. Runner discharged-gate detection and report-only follow-up across oc and agy (E-03)
# --------------------------------------------------------------------------------------


def test_runner_find_report_and_render_discharged_gates_sanitizes_paths(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    exec_plan = _add_plan(
        repo, PLAN_DONE, status="executed", disposition="executed", order=1, slug="done"
    )
    blk_bare = _add_backlog(
        repo,
        BKL_BLOCKED_ON_PLAN,
        status="blocked",
        gate_kind="artifact",
        gate_ref=PLAN_DONE_COMPACT,
        order=1,
        slug="blk-compact",
    )
    blk_path = _add_backlog(
        repo,
        BKL_BLOCKED_ON_PATH,
        status="blocked",
        gate_kind="artifact",
        gate_ref=f".aw/records/plans/pending/{exec_plan.name}",
        order=2,
        slug="blk-path",
    )
    _add_backlog(
        repo,
        BKL_BLOCKED_ON_PENDING,
        status="blocked",
        gate_kind="artifact",
        gate_ref=PLAN_PENDING,
        order=3,
        slug="blk-other",
    )
    _add_backlog(
        repo,
        BKL_BLOCKED_TODO,
        status="blocked",
        gate_kind="todo",
        gate_ref=PLAN_DONE,
        order=4,
        slug="blk-todo",
    )
    _add_backlog(
        repo,
        BKL_OPEN,
        status="open",
        gate_kind="artifact",
        gate_ref=PLAN_DONE,
        order=5,
        slug="open-ignored",
    )
    _commit_all(repo, "seed runner discharged fixtures")

    blk_bare_before = blk_bare.read_bytes()
    blk_path_before = blk_path.read_bytes()
    meta_bare_before = (
        repo / ".aw" / "records" / "meta" / f"{BKL_BLOCKED_ON_PLAN}.jsonl"
    ).read_bytes()

    matches = runner_shared.find_discharged_gate_backlog_items(repo, PLAN_DONE)
    assert [m["id6"] for m in matches] == sorted(
        [BKL_BLOCKED_ON_PLAN, BKL_BLOCKED_ON_PATH]
    )
    for m in matches:
        assert not Path(m["path"]).is_absolute()
        assert m["path"].startswith(".aw/records/backlog/blocked/")

    # Fail-safe on invalid ID or nonexistent repo
    assert runner_shared.find_discharged_gate_backlog_items(repo, "not-an-id") == []
    assert (
        runner_shared.find_discharged_gate_backlog_items(
            tmp_path / "missing-repo", PLAN_DONE
        )
        == []
    )

    run_dir = tmp_path / "run-01"
    run_dir.mkdir()
    item: dict[str, Any] = {
        "position": 1,
        "id6": PLAN_DONE,
        "setid": "gset",
        "action": "execute",
        "status": "executed",
        "configured_file": exec_plan.relative_to(repo).as_posix(),
        "attempts": [],
    }
    state: dict[str, Any] = {
        "run_id": "run-test-discharged",
        "repo": str(repo),
        "created_at": "2026-12-10T00:00:00Z",
        "updated_at": "2026-12-10T00:01:00Z",
        "selectors": [PLAN_DONE],
        "set_sessions": {},
        "queue": [item],
    }

    # Pass an ABSOLUTE host path to verify sanitization never leaks host path
    stderr_buf = io.StringIO()
    with redirect_stderr(stderr_buf):
        first = runner_shared.report_discharged_gate_backlog_items(
            run_dir, state, item, repo, executed_plan_path=str(exec_plan)
        )
        # Second call is idempotent (no duplicate event or stderr)
        second = runner_shared.report_discharged_gate_backlog_items(
            run_dir, state, item, repo, executed_plan_path=str(exec_plan)
        )
    assert first == second
    assert len(first) == 2

    expected_rel_plan = exec_plan.relative_to(repo).as_posix()
    console_out = _strip_ansi(stderr_buf.getvalue())
    assert str(tmp_path) not in console_out
    assert f"aw backlog set {BKL_BLOCKED_ON_PLAN} --status open" in console_out
    assert (
        f"aw backlog set {BKL_BLOCKED_ON_PLAN} --status done --evidence {expected_rel_plan}"
        in console_out
    )
    assert (
        console_out.count(BKL_BLOCKED_ON_PLAN) == 3
    )  # id + open cmd + done cmd (once)

    events = [
        json.loads(ln)
        for ln in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    discharged_events = [
        e for e in events if e.get("event") == "discharged-gate-backlog-items"
    ]
    assert len(discharged_events) == 1
    ev = discharged_events[0]
    assert ev["id6"] == PLAN_DONE
    assert ev["evidence_path"] == expected_rel_plan
    assert str(tmp_path) not in json.dumps(ev)
    assert [b["id6"] for b in ev["backlog_items"]] == sorted(
        [BKL_BLOCKED_ON_PLAN, BKL_BLOCKED_ON_PATH]
    )

    # write_report renders ## Discharged Artifact Gates with zero absolute paths
    runner_shared.write_report(run_dir, state, labels=runner_shared.OC_HOST_LABELS)
    report_text = (run_dir / "execution-report.md").read_text(encoding="utf-8")
    assert "## Discharged Artifact Gates" in report_text
    assert f"aw backlog set {BKL_BLOCKED_ON_PLAN} --status open" in report_text
    assert (
        f"aw backlog set {BKL_BLOCKED_ON_PLAN} --status done --evidence {expected_rel_plan}"
        in report_text
    )
    # Only the header "- Repository:" may contain tmp_path; the discharged section must not
    section_text = report_text.split("## Discharged Artifact Gates", 1)[1]
    assert str(tmp_path) not in section_text

    # Blocked backlog items were NOT mutated on disk
    assert blk_bare.exists() and blk_bare.read_bytes() == blk_bare_before
    assert blk_path.exists() and blk_path.read_bytes() == blk_path_before
    assert (
        repo / ".aw" / "records" / "meta" / f"{BKL_BLOCKED_ON_PLAN}.jsonl"
    ).read_bytes() == meta_bare_before

    # Outside-repo absolute path falls back safely to placeholder
    item_ext: dict[str, Any] = {
        "position": 1,
        "id6": PLAN_DONE,
        "setid": "gset",
        "action": "execute",
        "status": "executed",
        "attempts": [],
    }
    ext_run = tmp_path / "run-ext"
    ext_run.mkdir()
    with redirect_stderr(io.StringIO()):
        ext_rec = runner_shared.report_discharged_gate_backlog_items(
            ext_run,
            {"queue": [item_ext]},
            item_ext,
            repo,
            executed_plan_path="/outside/host/secret/plan.ipd.md",
        )
    assert ext_rec[0]["evidence_path"] == "<executed-plan-path>"
    assert "/outside/host" not in (ext_run / "events.jsonl").read_text(encoding="utf-8")


@pytest.mark.core
@pytest.mark.parametrize(
    "host_labels",
    [runner_shared.OC_HOST_LABELS, runner_shared.AGY_HOST_LABELS],
    ids=["oc", "agy"],
)
def test_write_report_omits_discharged_section_when_unaffected(
    tmp_path: Path, host_labels: runner_shared.HostLabels
) -> None:
    run_dir = tmp_path / f"run-{host_labels.id}"
    run_dir.mkdir()
    state: dict[str, Any] = {
        "run_id": "run-unaffected",
        "repo": str(tmp_path),
        "created_at": "2026-12-10T00:00:00Z",
        "updated_at": "2026-12-10T00:01:00Z",
        "selectors": [PLAN_DONE],
        "set_sessions": {},
        "queue": [
            {
                "position": 1,
                "id6": PLAN_DONE,
                "setid": "gset",
                "action": "execute",
                "status": "executed",
                "attempts": [],
            }
        ],
    }
    assert runner_shared.render_discharged_gate_notes(state) == []
    runner_shared.write_report(run_dir, state, labels=host_labels)
    report_text = (run_dir / "execution-report.md").read_text(encoding="utf-8")
    assert "## Discharged Artifact Gates" not in report_text


@pytest.mark.parametrize(
    ("driver_name", "driver_mod", "host_labels"),
    [
        ("oc", oc_runner, runner_shared.OC_HOST_LABELS),
        ("agy", agy_runner, runner_shared.AGY_HOST_LABELS),
    ],
)
def test_orchestrator_retirement_reports_discharged_gates_across_oc_and_agy(
    tmp_path: Path,
    driver_name: str,
    driver_mod: Any,
    host_labels: runner_shared.HostLabels,
) -> None:
    repo = _init_repo(tmp_path, name=f"repo-{driver_name}")
    child_path = _add_plan(
        repo,
        PLAN_DONE,
        status="executed",
        disposition="executed",
        set_id="oset",
        order=1,
        slug="child",
        plan_role="child",
    )
    orch_path = RecordBuilder(repo).plan(
        title=f"Orchestrator {ORCH_DONE}",
        id6=ORCH_DONE,
        status="approved",
        disposition="pending",
        when="2026-12-01",
        set="oset",
        order=0,
        slug="orch",
        plan_role="orchestrator",
        scope_paths="README.md",
        item_dependencies="none",
        work_kind="feature",
        priority="medium",
        author="tester",
        history=["- 2026-12-01 approved (test): approved"],
        body=(
            f"# IPD: Orchestrator {ORCH_DONE}\n\n"
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Id | File | What it does | Depends on |\n"
            "|---|---|---|---|---|\n"
            f"| 01 | `{PLAN_DONE}` | `{child_path.name}` | Child work | none |\n"
        ),
    )
    blk_path = _add_backlog(
        repo,
        BKL_BLOCKED_ON_PLAN,
        status="blocked",
        gate_kind="artifact",
        gate_ref=ORCH_DONE,
        set_id="oset",
        order=1,
        slug="blk-on-orch",
    )
    _commit_all(repo, "seed orch discharged gate")
    blk_before = blk_path.read_bytes()

    run_dir = tmp_path / f"run-orch-{driver_name}"
    run_dir.mkdir()
    item: dict[str, Any] = {
        "position": 1,
        "id6": ORCH_DONE,
        "setid": "oset",
        "action": "orchestrate",
        "status": "queued",
        "configured_file": orch_path.relative_to(repo).as_posix(),
        "attempts": [],
    }
    state: dict[str, Any] = {
        "run_id": f"run-orch-{driver_name}",
        "repo": str(repo),
        "created_at": "2026-12-10T00:00:00Z",
        "updated_at": "2026-12-10T00:01:00Z",
        "selectors": [ORCH_DONE],
        "set_sessions": {},
        "queue": [item],
    }

    exec_orch_path = repo / ".aw" / "records" / "plans" / "executed" / orch_path.name

    class _FakeReadiness:
        findings: list[Any] = []

    class _FakeRetireResult:
        exit_code = 0

    def _fake_retire(*_args: Any, **_kwargs: Any) -> _FakeRetireResult:
        orch_path.rename(exec_orch_path)
        return _FakeRetireResult()

    stderr_buf = io.StringIO()
    with (
        patch(
            "agent_workflows.orchestrator_readiness.review_readiness",
            return_value=_FakeReadiness(),
        ),
        patch(
            "agent_workflows.ipd_lifecycle.retire_orchestrator",
            side_effect=_fake_retire,
        ),
        redirect_stderr(stderr_buf),
    ):
        decision = driver_mod.dispatch_orchestrator_item(
            repo,
            run_dir,
            state,
            item,
            actor=f"{driver_name}/test",
            terminal_states=runner_shared.TERMINAL_STATES,
            success_states=runner_shared.EXECUTION_SUCCESS_STATES,
            host=driver_name,
        )

    assert decision.outcome == runner_shared.ORCH_DISPATCH_RETIRE
    assert item["status"] == "executed"
    assert len(item.get("discharged_gate_backlog_items") or []) == 1
    assert item["discharged_gate_backlog_items"][0]["id6"] == BKL_BLOCKED_ON_PLAN

    expected_rel_orch = exec_orch_path.relative_to(repo).as_posix()
    console_out = _strip_ansi(stderr_buf.getvalue())
    assert str(tmp_path) not in console_out
    assert f"aw backlog set {BKL_BLOCKED_ON_PLAN} --status open" in console_out
    assert (
        f"aw backlog set {BKL_BLOCKED_ON_PLAN} --status done --evidence {expected_rel_orch}"
        in console_out
    )

    events = [
        json.loads(ln)
        for ln in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    dis_events = [
        e for e in events if e.get("event") == "discharged-gate-backlog-items"
    ]
    assert len(dis_events) == 1
    assert dis_events[0]["id6"] == ORCH_DONE
    assert dis_events[0]["evidence_path"] == expected_rel_orch

    runner_shared.write_report(run_dir, state, labels=host_labels)
    report_text = (run_dir / "execution-report.md").read_text(encoding="utf-8")
    assert "## Discharged Artifact Gates" in report_text
    assert (
        f"aw backlog set {BKL_BLOCKED_ON_PLAN} --status done --evidence {expected_rel_orch}"
        in report_text
    )
    assert str(tmp_path) not in report_text.split("## Discharged Artifact Gates", 1)[1]

    # Blocked backlog item untouched on disk
    assert blk_path.exists() and blk_path.read_bytes() == blk_before


@pytest.mark.parametrize(
    ("driver_name", "driver_mod", "host_labels"),
    [
        ("oc", oc_runner, runner_shared.OC_HOST_LABELS),
        ("agy", agy_runner, runner_shared.AGY_HOST_LABELS),
    ],
)
@pytest.mark.parametrize(
    "scenario",
    ["executed", "failed-unmerged", "unaffected"],
)
def test_execute_item_core_discharged_gate_post_land_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    driver_name: str,
    driver_mod: Any,
    host_labels: runner_shared.HostLabels,
    scenario: str,
) -> None:
    from tests.test_agy_runipd_cli import _init_repo_with_conforming_plan

    monkeypatch.setenv("AW_LIFECYCLE_ROLE", "driver")
    repo = tmp_path / f"repo-exec-{driver_name}-{scenario}"
    plan_id = "wir001" if driver_name == "oc" else "agy001"
    plan_path = _init_repo_with_conforming_plan(repo, plan_id)
    (repo / ".aw" / "records" / "backlog" / "blocked").mkdir(
        parents=True, exist_ok=True
    )
    blk_path: Path | None = None
    blk_before: bytes | None = None
    if scenario != "unaffected":
        blk_path = _add_backlog(
            repo,
            BKL_BLOCKED_ON_PLAN,
            status="blocked",
            gate_kind="artifact",
            gate_ref=plan_id,
            set_id="demo",
            order=1,
            slug="blocked-sibling",
        )
        _commit_all(repo, "add blocked backlog item referencing target plan")
        blk_before = blk_path.read_bytes()

    run_dir = repo / ".aw" / "records" / "runs" / f"run-{driver_name}-{scenario}"
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    (run_dir / "prompts").mkdir(parents=True, exist_ok=True)
    item: dict[str, Any] = {
        "position": 1,
        "id6": plan_id,
        "setid": "demo",
        "status": "queued",
        "configured_file": plan_path.relative_to(repo).as_posix(),
        "action": "execute",
    }
    state: dict[str, Any] = {
        "run_id": f"run-{driver_name}-{scenario}",
        "created_at": "2026-12-10T00:00:00+00:00",
        "updated_at": "2026-12-10T00:00:00+00:00",
        "selectors": ["demo"],
        "repo": str(repo),
        "queue": [item],
        "set_sessions": {},
        "session_id": None,
        "options": {
            ("opencode" if driver_name == "oc" else "agy"): "/bin/true",
            "model": "opus",
            "self_finalize": True,
            "isolate_worktree": True,
            "no_audit": False,
            "retry_budget": 0,
        },
    }

    def _fake_oc_run(
        st: Any, rd: Any, it: Any, _pp: Any, _pr: Any, _an: Any, **kw: Any
    ):
        if kw.get("fresh_session"):
            (run_dir / "outcomes" / f"01-{plan_id}-verification.json").write_text(
                json.dumps(
                    {
                        "verdict": "VERIFIED",
                        "tests_run": ["python3 -m pytest tests/test_attention.py"],
                    }
                ),
                encoding="utf-8",
            )
            return 0, "vses", str(run_dir / "vlog"), ["oc"]
        wt = Path(kw["work_dir"])
        (wt / "src").mkdir(parents=True, exist_ok=True)
        (wt / "src" / "demo.txt").write_text("demo\n", encoding="utf-8")
        _git(wt, "add", "src/demo.txt")
        _git(wt, "commit", "-qm", "demo: create src/demo.txt")
        (run_dir / "outcomes" / f"01-{plan_id}.json").write_text(
            json.dumps(
                {
                    "disposition": "executed",
                    "pushed": False,
                    "defect_report": {"state": "none-found", "findings": []},
                }
            ),
            encoding="utf-8",
        )
        return 0, "ses1", str(run_dir / "log"), ["oc"]

    def _fake_agy_run(st: Any, rd: Any, it: Any, _pr: Any, _an: Any, **kw: Any):
        if kw.get("log_suffix") == "verify":
            (run_dir / "outcomes" / f"01-{plan_id}-verification.json").write_text(
                json.dumps(
                    {
                        "verdict": "VERIFIED",
                        "tests_run": ["python3 -m pytest tests/test_attention.py"],
                    }
                ),
                encoding="utf-8",
            )
            return 0, "vses", str(run_dir / "vlog"), ["agy"]
        wt = Path(kw["work_dir"])
        (wt / "src").mkdir(parents=True, exist_ok=True)
        (wt / "src" / "demo.txt").write_text("demo\n", encoding="utf-8")
        _git(wt, "add", "src/demo.txt")
        _git(wt, "commit", "-qm", "demo: create src/demo.txt")
        (run_dir / "outcomes" / f"01-{plan_id}.json").write_text(
            json.dumps(
                {
                    "disposition": "executed",
                    "pushed": False,
                    "defect_report": {"state": "none-found", "findings": []},
                }
            ),
            encoding="utf-8",
        )
        return 0, "ses1", str(run_dir / "log"), ["agy"]

    stderr_buf = io.StringIO()
    patch_attr = "run_opencode" if driver_name == "oc" else "run_agy_turn"
    fake_fn = _fake_oc_run if driver_name == "oc" else _fake_agy_run

    def _fast_begin(_r: Path, _id6: str, _actor: str, **_kw: Any) -> tuple[int, str]:
        return 0, f"begun {_id6}"

    def _fast_finalize(
        r: Path, pp: Path, _id6: str, _actor: str, _msg: str, **_kw: Any
    ) -> tuple[int, str]:
        dest = r / ".aw" / "records" / "plans" / "executed" / pp.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if pp.exists():
            pp.rename(dest)
        _git(r, "add", "-A")
        _git(r, "commit", "-qm", f"lifecycle({_id6}): finalize {_id6} -> executed")
        return 0, f"finalized {dest.name}"

    with (
        patch.object(driver_mod, patch_attr, fake_fn),
        patch.object(driver_mod, "driver_begin", _fast_begin),
        patch.object(driver_mod, "driver_finalize", _fast_finalize),
        patch.object(
            driver_mod,
            "make_integration_validation_runner",
            (
                (lambda *_a, **_kw: (lambda _d, _f: False))
                if scenario == "failed-unmerged"
                else (lambda *_a, **_kw: (lambda _d, _f: True))
            ),
        ),
        redirect_stderr(stderr_buf),
    ):
        driver_mod.execute_item(run_dir, state, item, recovery=False)

    runner_shared.write_report(run_dir, state, labels=host_labels)

    events_file = run_dir / "events.jsonl"
    events = (
        [
            json.loads(ln)
            for ln in events_file.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        if events_file.exists()
        else []
    )
    dis_events = [
        e for e in events if e.get("event") == "discharged-gate-backlog-items"
    ]
    report_text = (run_dir / "execution-report.md").read_text(encoding="utf-8")
    console_out = _strip_ansi(stderr_buf.getvalue())

    if blk_path is not None and blk_before is not None:
        assert blk_path.exists() and blk_path.read_bytes() == blk_before

    if scenario == "executed":
        expected_rel = f".aw/records/plans/executed/{plan_path.name}"
        assert item["status"] == "executed"
        assert len(dis_events) == 1
        assert dis_events[0]["id6"] == plan_id
        assert dis_events[0]["evidence_path"] == expected_rel
        assert str(tmp_path) not in json.dumps(dis_events[0])
        discharged_lines = [
            ln for ln in console_out.splitlines() if "Discharged artifact gate" in ln
        ]
        assert len(discharged_lines) == 1
        assert str(tmp_path) not in discharged_lines[0]
        assert (
            f"aw backlog set {BKL_BLOCKED_ON_PLAN} --status open" in discharged_lines[0]
        )
        assert (
            f"aw backlog set {BKL_BLOCKED_ON_PLAN} --status done --evidence {expected_rel}"
            in discharged_lines[0]
        )
        assert "## Discharged Artifact Gates" in report_text
        assert (
            f"aw backlog set {BKL_BLOCKED_ON_PLAN} --status done --evidence {expected_rel}"
            in report_text
        )
        assert (
            str(tmp_path) not in report_text.split("## Discharged Artifact Gates", 1)[1]
        )
    elif scenario == "failed-unmerged":
        assert item["status"] == "fail-merge"
        assert dis_events == []
        assert "discharged_gate_backlog_items" not in item
        assert "## Discharged Artifact Gates" not in report_text
    else:
        assert item["status"] == "executed"
        assert dis_events == []
        assert "discharged_gate_backlog_items" not in item
        assert "## Discharged Artifact Gates" not in report_text
