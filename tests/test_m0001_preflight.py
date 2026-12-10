"""Outcome tests for m0001 step-1 preflight gates and migration journal lifecycle.

IPD 15cos-dig12 (E-02, E-03, E-05 / V-02, V-03, V-05). Spec 45xew-rij49 Sections 5.1 and 5.2
step 0 and step 1, AC-22 case (1), AC-27 cases (1) to (4).
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest.mock
from pathlib import Path

import pytest

from agent_workflows import artifact_meta, ipd_lifecycle, platform_lock, runner_shared
from tools.migrations import layout_migration
from tools.migrations import m0001_discover, m0001_metadata_v2, m0001_preflight
from tests import migration_corpus, support

pytestmark = pytest.mark.core


_DEFAULT_GITIGNORE = (
    "/state/\n/config/local.json\nrecords/history.jsonl\nrecords/plans/INDEX.json\n"
)


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str = "repo",
    with_sidecar: bool = True,
) -> Path:
    aw_home = tmp_path / f"aw_home_{name}"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = support.clone_template_git_repo(tmp_path / name, with_commit=False)

    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (repo / ".aw" / "records" / "backlog" / "open").mkdir(parents=True)
    (repo / ".aw" / ".gitignore").write_text(_DEFAULT_GITIGNORE, encoding="utf-8")

    plan = (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261101-demo-01-pl0001-sample-plan.ipd.md"
    )
    plan.write_text(
        "# IPD: Sample plan\n\n- Id: pl0001\n- Status: approved\n- Set: demo\n- Order: 1\n- Short-Description: Sample plan\n",
        encoding="utf-8",
    )
    bk = (
        repo
        / ".aw"
        / "records"
        / "backlog"
        / "open"
        / "20261101-demo-01-bk0001-sample-item.backlog.md"
    )
    bk.write_text(
        "- Id: bk0001\n- Status: open\n- Summary: Sample backlog item\n- Short-Description: Sample backlog item\n",
        encoding="utf-8",
    )

    _git(repo, "add", ".aw/.gitignore", ".aw/records")
    _git(repo, "commit", "-m", "init")

    if with_sidecar:
        sidecar = repo / ".aw" / "records" / "history.jsonl"
        rec = {
            "id6": "bk0001",
            "date": "20261101",
            "tree": "backlog",
            "workflow": "backlog",
            "actor": "tester",
            "message": "created",
        }
        sidecar.write_text(json.dumps(rec) + "\n", encoding="utf-8")

    return repo


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    """Capture relative-path -> bytes map for everything outside .git/ (skipping held *.lock files)."""
    snap: dict[str, bytes] = {}
    for p in sorted(root.rglob("*")):
        if ".git" in p.relative_to(root).parts or p.suffix == ".lock":
            continue
        if p.is_file():
            snap[p.relative_to(root).as_posix()] = p.read_bytes()
    return snap


def _spawn_lock_holder(lock_path: Path) -> subprocess.Popen[str]:
    script = (
        "import sys; from pathlib import Path; "
        "from agent_workflows import platform_lock; "
        "h = platform_lock.acquire(Path(sys.argv[1])); "
        "print('LOCKED', flush=True); "
        "sys.stdin.readline(); "
        "h.release()"
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", script, str(lock_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.stdout is not None
    ready = proc.stdout.readline().strip()
    assert (
        ready == "LOCKED"
    ), f"child failed to lock: {proc.stderr.read() if proc.stderr else ''}"
    return proc


# --------------------------------------------------------------------------------------
# AC-27 case (1): uncommitted records, held lock / None probe, unmerged / unknown lanes
# --------------------------------------------------------------------------------------


def test_preflight_held_integration_lock_and_none_probe_refusal_and_force(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, monkeypatch)
    lock_path = runner_shared.integration_lock_path(repo)
    proc = _spawn_lock_holder(lock_path)
    try:
        before = _snapshot_tree(repo)
        with pytest.raises(layout_migration.PreflightGateError) as exc_info:
            m0001_metadata_v2.run(repo, apply=False)
        assert "LOCK" in str(exc_info.value)
        assert _snapshot_tree(repo) == before
        assert not (
            repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
        ).exists()

        report = m0001_metadata_v2.run(repo, apply=False, force=True)
        assert report["preflight"]["lock_overridden"] is True
        lock_ovr = next(
            o for o in report["preflight"]["overridden"] if o["condition"] == "LOCK"
        )
        assert "race a driver" in lock_ovr["consequence"]

        # acquire_apply_integration_lock skips touching integration.lock when lock_overridden=True
        with m0001_preflight.acquire_apply_integration_lock(
            repo, apply=True, lock_overridden=True, force=True
        ) as outcome:
            assert outcome is None

        # When not overridden, acquire_apply_integration_lock refuses if lock cannot be acquired
        with pytest.raises(layout_migration.PreflightGateError, match="LOCK"):
            with m0001_preflight.acquire_apply_integration_lock(
                repo, apply=True, lock_overridden=False, force=False, timeout=0.02
            ):
                pass
    finally:
        if proc.stdin:
            proc.stdin.close()
        proc.wait(timeout=5)

    # Once released, acquire_apply_integration_lock acquires cleanly
    with m0001_preflight.acquire_apply_integration_lock(
        repo, apply=True, lock_overridden=False, force=False, timeout=1.0
    ) as outcome:
        assert outcome is not None and outcome.acquired is True

    # Unanswerable lock probe (None) refuses on its own condition and overrides with --force
    monkeypatch.setattr(platform_lock, "probe_free", lambda _p: None)
    before_none = _snapshot_tree(repo)
    with pytest.raises(layout_migration.PreflightGateError) as exc_none:
        m0001_metadata_v2.run(repo, apply=False)
    assert "LOCK" in str(exc_none.value)
    assert "None" in str(exc_none.value) or "unanswerable" in str(exc_none.value)
    assert _snapshot_tree(repo) == before_none

    report_none = m0001_metadata_v2.run(repo, apply=False, force=True)
    assert report_none["preflight"]["lock_overridden"] is True


def test_preflight_linked_lane_unmerged_and_unknown_landing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, monkeypatch)
    wt_dir = tmp_path / "lane-wt"
    _git(repo, "worktree", "add", "-b", "aw/lane/pl0001", str(wt_dir), "HEAD")
    lane_plan = (
        wt_dir
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261101-demo-01-pl0001-sample-plan.ipd.md"
    )
    lane_plan.write_text(
        lane_plan.read_text(encoding="utf-8") + "\nLane edit\n", encoding="utf-8"
    )
    _git(wt_dir, "add", ".aw/records")
    _git(wt_dir, "commit", "-m", "lane plan change")

    before = _snapshot_tree(repo)
    with pytest.raises(layout_migration.PreflightGateError) as exc_info:
        m0001_metadata_v2.run(repo, apply=False)
    msg = str(exc_info.value)
    assert "LANES" in msg
    assert str(wt_dir) in msg
    assert _snapshot_tree(repo) == before

    report = m0001_metadata_v2.run(repo, apply=False, force=True)
    lane_ovr = next(
        o for o in report["preflight"]["overridden"] if o["condition"] == "LANES"
    )
    assert "conflict" in lane_ovr["consequence"]

    # Detached lane produces None from lane_work_has_landed and must render as "unknown"
    _git(wt_dir, "checkout", "--detach")
    with pytest.raises(layout_migration.PreflightGateError) as exc_det:
        m0001_metadata_v2.run(repo, apply=False)
    det_msg = str(exc_det.value)
    assert "LANES" in det_msg
    assert "unknown" in det_msg

    # Merged lane worktree no longer triggers LANES
    _git(repo, "merge", "--no-ff", "aw/lane/pl0001", "-m", "merge lane")
    _git(wt_dir, "checkout", "aw/lane/pl0001")
    clean_report = m0001_metadata_v2.run(repo, apply=False)
    assert clean_report["status"] == "dry_run"


# --------------------------------------------------------------------------------------
# AC-27 cases (2), (3), (4) and AC-22 case (1): worktree vs force vs missing sidecar
# --------------------------------------------------------------------------------------


def test_preflight_worktree_refusal_force_vs_force_worktree_and_missing_common_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, monkeypatch, with_sidecar=False)
    bk = (
        repo
        / ".aw"
        / "records"
        / "backlog"
        / "open"
        / "20261101-demo-01-bk0001-sample-item.backlog.md"
    )
    bk.write_text(
        bk.read_text(encoding="utf-8")
        + "\n## Workflow history\n\n- 2026-11-01 open (aw backlog): created\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", "record sidecar-writing setter history")
    wt_dir = tmp_path / "linked-wt"
    _git(repo, "worktree", "add", "-b", "lane-wt", str(wt_dir), "HEAD")

    before_wt = _snapshot_tree(wt_dir)
    # AC-27 case (2): linked worktree refuses even with --force, naming --force-worktree
    with pytest.raises(layout_migration.PreflightGateError) as exc_force:
        m0001_metadata_v2.run(wt_dir, apply=False, force=True, force_worktree=False)
    assert "WORKTREE" in str(exc_force.value)
    assert "--force-worktree" in str(exc_force.value)
    assert _snapshot_tree(wt_dir) == before_wt
    assert not (repo / ".aw" / "state" / "durable" / "migrations" / "m0001").exists()

    # AC-27 case (3) & AC-22 case (1): --force-worktree passes step 1, refuses at step 2 missing sidecar
    with pytest.raises(layout_migration.PreflightGateError) as exc_sidecar:
        m0001_metadata_v2.run(wt_dir, apply=False, force=False, force_worktree=True)
    sidecar_msg = str(exc_sidecar.value)
    assert "SIDECAR" in sidecar_msg or "sidecar" in sidecar_msg.lower()
    assert "history.jsonl" in sidecar_msg
    assert _snapshot_tree(wt_dir) == before_wt
    assert not (repo / ".aw" / "state" / "durable" / "migrations" / "m0001").exists()

    # None from checkout_git_common_dir refuses even with force=True, force_worktree=True
    monkeypatch.setattr(ipd_lifecycle, "checkout_git_common_dir", lambda _p: None)
    with pytest.raises(layout_migration.PreflightGateError) as exc_none_common:
        m0001_metadata_v2.run(repo, apply=False, force=True, force_worktree=True)
    assert "cannot establish the common directory" in str(exc_none_common.value)


# --------------------------------------------------------------------------------------
# Journal lifecycle (E-03): dry-run isolation, interrupt-mid-apply, resume, rollback
# --------------------------------------------------------------------------------------


def test_journal_interrupt_mid_apply_resume_and_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Uninterrupted reference repo
    ref_repo = _init_repo(tmp_path, monkeypatch, name="ref_repo")
    ref_res = m0001_metadata_v2.run(ref_repo, apply=True, commit=False)
    assert ref_res["status"] == "applied"
    ref_gitignore_bytes = (ref_repo / ".aw" / ".gitignore").read_bytes()
    assert not (ref_repo / ".aw" / "records" / "history.jsonl").exists()

    # Interrupted repo -> resume via run(apply=True)
    repo_a = _init_repo(tmp_path, monkeypatch, name="repo_a")
    orig_a_sidecar = (repo_a / ".aw" / "records" / "history.jsonl").read_bytes()
    orig_a_gitignore = (repo_a / ".aw" / ".gitignore").read_bytes()

    with pytest.raises(layout_migration.MigrationError, match="interrupt-mid-apply"):
        m0001_metadata_v2.run(
            repo_a, apply=True, fault_injection="interrupt-mid-apply", commit=False
        )

    jpath_a = (
        repo_a / ".aw" / "state" / "durable" / "migrations" / "m0001" / "journal.json"
    )
    jdata_a = json.loads(jpath_a.read_text(encoding="utf-8"))
    assert jdata_a["status"] == "applying"
    assert len(jdata_a["applied_files"]) == 1
    assert (repo_a / ".aw" / ".gitignore").read_bytes() == orig_a_gitignore

    resumed_a = m0001_metadata_v2.run(repo_a, apply=True, commit=False)
    assert resumed_a["status"] == "applied"
    assert resumed_a["resumed"] is True
    assert (repo_a / ".aw" / ".gitignore").read_bytes() == ref_gitignore_bytes
    assert not (repo_a / ".aw" / "records" / "history.jsonl").exists()

    # Rollback restores pre-apply bytes byte-for-byte
    rb_a = m0001_metadata_v2.rollback(repo_a)
    assert rb_a["status"] == "rolled_back"
    assert (repo_a / ".aw" / "records" / "history.jsonl").read_bytes() == orig_a_sidecar
    assert (repo_a / ".aw" / ".gitignore").read_bytes() == orig_a_gitignore
    assert not (
        repo_a
        / ".aw"
        / "state"
        / "durable"
        / "migrations"
        / "m0001"
        / "history.jsonl.imported"
    ).exists()

    # Explicit resume(repo) also completes an interrupted run identically
    repo_b = _init_repo(tmp_path, monkeypatch, name="repo_b")
    with pytest.raises(layout_migration.MigrationError, match="interrupt-mid-apply"):
        m0001_metadata_v2.run(
            repo_b, apply=True, fault_injection="interrupt-mid-apply", commit=False
        )
    resumed_b = m0001_metadata_v2.resume(repo_b, commit=False)
    assert resumed_b["status"] == "applied"
    assert (repo_b / ".aw" / ".gitignore").read_bytes() == ref_gitignore_bytes
    assert (
        hashlib.sha256((repo_b / ".aw" / ".gitignore").read_bytes()).hexdigest()
        == hashlib.sha256(ref_gitignore_bytes).hexdigest()
    )


# --------------------------------------------------------------------------------------
# Append-only ops-progress.jsonl streaming, crash recovery, and corruption refusal
# --------------------------------------------------------------------------------------


def _init_multi_record_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str,
    extra_plans: int = 5,
) -> Path:
    """Create a committed fixture with >=10 planned apply operations and zero host spawns."""
    repo = _init_repo(tmp_path, monkeypatch, name=name, with_sidecar=True)
    plans_dir = repo / ".aw" / "records" / "plans" / "pending"
    for idx in range(2, 2 + extra_plans):
        pid = f"pl000{idx}"
        (plans_dir / f"20261101-demo-{idx:02d}-{pid}-plan-{idx}.ipd.md").write_text(
            f"# IPD: Plan {idx}\n\n"
            f"- Id: {pid}\n"
            "- Status: approved\n"
            "- Set: demo\n"
            f"- Order: {idx}\n"
            f"- Short-Description: Synthetic plan {idx}\n",
            encoding="utf-8",
        )
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", "add synthetic plans")
    return repo


def _simulate_hard_crash_progress(
    repo: Path, journal_dir: Path
) -> tuple[dict, Path, bytes]:
    """Leave journal.json at status='applying' with empty lists and write a SIGKILL ops-progress.jsonl.

    Applies op 0 completely (backup + applied), half-applies op 1 (backup written, target mutated,
    applied absent), and appends a truncated trailing JSON line. Returns (journal_data, op1_bak_path, op1_orig_bytes).
    """
    jpath = journal_dir / "journal.json"
    jdata = json.loads(jpath.read_text(encoding="utf-8"))
    ops = jdata["operations"]
    assert len(ops) >= 3
    backups_dir = journal_dir / "backups"
    scratch_dir = journal_dir / "scratch"
    records_root = repo / ".aw" / "records"

    # Choose first op (move_to_journal or write_from_scratch) as fully applied,
    # and a subsequent write_from_scratch op on an existing file as half-completed.
    op0 = ops[0]
    op1 = next(
        op
        for op in ops[1:]
        if op["kind"] == "write_from_scratch" and Path(op["target"]).is_file()
    )

    events: list[dict] = []
    if op0["kind"] == "move_to_journal":
        src0 = Path(op0["src"])
        dst0 = Path(op0["dst"])
        ex0, bak0, rk0, rp0 = m0001_metadata_v2._save_backup_bytes_keyed(
            backups_dir,
            op0["op_id"],
            src0,
            repo_path=repo,
            records_root=records_root,
        )
        events.append(
            {
                "event": "backup",
                "entry": {
                    "op_id": op0["op_id"],
                    "kind": "restore_moved",
                    "root_kind": rk0,
                    "relpath": rp0,
                    "target": str(src0),
                    "moved_to": str(dst0),
                    "existed": ex0,
                    "backup_file": bak0,
                },
            }
        )
        dst0.parent.mkdir(parents=True, exist_ok=True)
        src0.rename(dst0)
        events.append(
            {
                "event": "applied",
                "entry": {
                    "op_id": op0["op_id"],
                    "kind": op0["kind"],
                    "root_kind": rk0,
                    "relpath": rp0,
                    "path": str(src0),
                    "dst": str(dst0),
                },
            }
        )
    else:
        tgt0 = Path(op0["target"])
        ex0, bak0, rk0, rp0 = m0001_metadata_v2._save_backup_bytes_keyed(
            backups_dir,
            op0["op_id"],
            tgt0,
            repo_path=repo,
            records_root=records_root,
        )
        events.append(
            {
                "event": "backup",
                "entry": {
                    "op_id": op0["op_id"],
                    "kind": "restore_bytes",
                    "root_kind": rk0,
                    "relpath": rp0,
                    "target": str(tgt0),
                    "existed": ex0,
                    "backup_file": bak0,
                },
            }
        )
        tgt0.write_bytes((scratch_dir / op0["scratch_rel"]).read_bytes())
        events.append(
            {
                "event": "applied",
                "entry": {
                    "op_id": op0["op_id"],
                    "kind": op0["kind"],
                    "root_kind": rk0,
                    "relpath": rp0,
                    "path": str(tgt0),
                },
            }
        )

    # Half-completed op1: backup saved and target mutated, but no `applied` event written.
    tgt1 = Path(op1["target"])
    op1_orig_bytes = tgt1.read_bytes()
    ex1, bak1, rk1, rp1 = m0001_metadata_v2._save_backup_bytes_keyed(
        backups_dir,
        op1["op_id"],
        tgt1,
        repo_path=repo,
        records_root=records_root,
    )
    assert ex1 is True and bak1 is not None
    op1_bak_path = backups_dir / bak1
    assert op1_bak_path.read_bytes() == op1_orig_bytes
    events.append(
        {
            "event": "backup",
            "entry": {
                "op_id": op1["op_id"],
                "kind": "restore_bytes",
                "root_kind": rk1,
                "relpath": rp1,
                "target": str(tgt1),
                "existed": ex1,
                "backup_file": bak1,
            },
        }
    )
    tgt1.write_bytes(b"simulated-partial-mutation-before-sigkill\n")

    jdata["status"] = "applying"
    jdata["applied_files"] = []
    jdata["backups"] = []
    jpath.write_text(json.dumps(jdata, indent=2, sort_keys=True), encoding="utf-8")

    progress_path = journal_dir / m0001_metadata_v2._OPS_PROGRESS_FILENAME
    lines = [json.dumps(ev, ensure_ascii=False) for ev in events]
    lines.append('{"event": "applied", "entry": {"op_id": "torn-trailing-write')
    progress_path.write_text("\n".join(lines), encoding="utf-8")
    return jdata, op1_bak_path, op1_orig_bytes


def test_hard_crash_ops_progress_replay_for_peek_resume_and_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Simulates SIGKILL mid-apply with torn final line and half-completed op; verifies peek, resume, and rollback."""
    # Uninterrupted reference run
    ref_repo = _init_repo(tmp_path, monkeypatch, name="crash_ref")
    ref_res = m0001_metadata_v2.run(ref_repo, apply=True, commit=False)
    assert ref_res["status"] == "applied"

    def _tracked_snapshot(root: Path) -> dict[str, bytes]:
        out: dict[str, bytes] = {}
        for rel, data in _snapshot_tree(root).items():
            if rel.startswith(".aw/state/") or rel.startswith(".aw/records/runs/"):
                continue
            out[rel] = data
        return out

    ref_snap = _tracked_snapshot(ref_repo)

    def _stage_applying_crash_fixture(target_repo: Path) -> Path:
        def _abort_before_ops(*_args, **_kwargs):
            raise layout_migration.MigrationError(
                "interrupt-mid-apply: simulated crash"
            )

        with unittest.mock.patch.object(
            m0001_metadata_v2, "_execute_planned_operations", _abort_before_ops
        ):
            with pytest.raises(
                layout_migration.MigrationError, match="interrupt-mid-apply"
            ):
                m0001_metadata_v2.run(
                    target_repo,
                    apply=True,
                    commit=False,
                    fault_injection="interrupt-mid-apply",
                )
        return target_repo / ".aw" / "state" / "durable" / "migrations" / "m0001"

    # Crash fixture 1: _peek_journal + resume()
    repo_res = _init_repo(tmp_path, monkeypatch, name="crash_resume")
    jdir_res = _stage_applying_crash_fixture(repo_res)
    jdata_pre, op1_bak_path, op1_orig_bytes = _simulate_hard_crash_progress(
        repo_res, jdir_res
    )

    peeked = m0001_metadata_v2._peek_journal(jdir_res)
    assert peeked is not None
    assert peeked["status"] == "applying"
    assert len(peeked["applied_files"]) == 1
    assert len(peeked["backups"]) == 2

    resumed = m0001_metadata_v2.resume(repo_res, commit=False)
    assert resumed["status"] == "applied"
    assert resumed["resumed"] is True
    assert not (jdir_res / m0001_metadata_v2._OPS_PROGRESS_FILENAME).exists()
    # Original backup bytes for the half-completed op were preserved, never overwritten.
    assert op1_bak_path.read_bytes() == op1_orig_bytes

    compacted = json.loads((jdir_res / "journal.json").read_text(encoding="utf-8"))
    assert compacted["status"] == "applied"
    backup_op_ids = [entry["op_id"] for entry in compacted["backups"]]
    assert len(backup_op_ids) == len(set(backup_op_ids))
    planned_ids = {op["op_id"] for op in jdata_pre["operations"]}
    assert planned_ids.issubset(
        {entry["op_id"] for entry in compacted["applied_files"]}
    )

    def _normalize_snap(snap: dict[str, bytes]) -> dict[str, object]:
        normalized: dict[str, object] = {}
        for rel, data in snap.items():
            if rel.startswith(".aw/records/meta/") and rel.endswith(".jsonl"):
                events = []
                for line in data.decode("utf-8").splitlines():
                    obj = json.loads(line)
                    obj.pop("at", None)
                    events.append(obj)
                normalized[rel] = events
            else:
                normalized[rel] = data
        return normalized

    assert _normalize_snap(_tracked_snapshot(repo_res)) == _normalize_snap(ref_snap)

    # Crash fixture 2: rollback() restores both completed and half-completed ops byte-for-byte
    repo_rb = _init_repo(tmp_path, monkeypatch, name="crash_rollback")
    orig_rb_snap = _tracked_snapshot(repo_rb)
    jdir_rb = _stage_applying_crash_fixture(repo_rb)
    _simulate_hard_crash_progress(repo_rb, jdir_rb)

    rb = m0001_metadata_v2.rollback(repo_rb)
    assert rb["status"] == "rolled_back"
    assert rb["restored_count"] == 2
    assert _tracked_snapshot(repo_rb) == orig_rb_snap
    rb_journal = json.loads((jdir_rb / "journal.json").read_text(encoding="utf-8"))
    assert rb_journal["status"] == "rolled_back"
    assert not (jdir_rb / m0001_metadata_v2._OPS_PROGRESS_FILENAME).exists()


def test_mid_file_corrupt_ops_progress_refuses_without_unlinking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Malformed JSON on a non-final line of ops-progress.jsonl raises MigrationError and keeps the corrupt log."""
    repo = _init_repo(tmp_path, monkeypatch, name="corrupt_progress")
    dry = m0001_metadata_v2.run(repo, apply=False)
    jdir = Path(dry["journal_dir"])
    jpath = jdir / "journal.json"
    jdata = json.loads(jpath.read_text(encoding="utf-8"))
    jdata["status"] = "applying"
    jpath.write_text(json.dumps(jdata, indent=2, sort_keys=True), encoding="utf-8")

    progress_path = jdir / m0001_metadata_v2._OPS_PROGRESS_FILENAME
    corrupt_payload = (
        '{"event": "backup", "entry": {"op_id": "op0"}}\n'
        "{not valid json mid-file\n"
        '{"event": "applied", "entry": {"op_id": "op0"}}\n'
    )
    progress_path.write_text(corrupt_payload, encoding="utf-8")

    with pytest.raises(layout_migration.MigrationError, match="Malformed JSON"):
        m0001_metadata_v2._peek_journal(jdir)
    assert progress_path.is_file()

    with pytest.raises(layout_migration.MigrationError, match="Malformed JSON"):
        m0001_metadata_v2.resume(repo, commit=False)
    assert progress_path.is_file()

    with pytest.raises(layout_migration.MigrationError, match="Malformed JSON"):
        m0001_metadata_v2.rollback(repo)
    assert progress_path.is_file()
    assert progress_path.read_text(encoding="utf-8") == corrupt_payload


# --------------------------------------------------------------------------------------
# AC-27 case (5): --include-paths exemption for named .aw/records/ entries
# --------------------------------------------------------------------------------------


def test_preflight_allowed_uncommitted_handles_staged_rename_untracked_subdir_and_companion_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, monkeypatch, name="rename_and_untracked")
    old_rel = ".aw/records/backlog/open/20261101-demo-01-bk0001-sample-item.backlog.md"
    new_rel = ".aw/records/backlog/open/20261101-demo-01-bk0001-renamed-item.backlog.md"
    _git(repo, "mv", old_rel, new_rel)

    # Naming only the destination path of a staged rename must still refuse.
    with pytest.raises(layout_migration.PreflightGateError) as exc_only_new:
        m0001_preflight.check_preflight(repo, allowed_uncommitted=[new_rel])
    assert "UNCOMMITTED" in str(exc_only_new.value)

    # Naming both destination and origin paths exempts the staged rename.
    both_ok = m0001_preflight.check_preflight(
        repo, allowed_uncommitted=[new_rel, old_rel]
    )
    assert both_ok["ok"] is True
    assert both_ok["overridden"] == []

    # Undo the staged rename and test an untracked file inside a new untracked subdir.
    _git(repo, "mv", new_rel, old_rel)
    untracked_rel = ".aw/records/new_subdir/nested_note.md"
    (repo / untracked_rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / untracked_rel).write_text("new untracked note\n", encoding="utf-8")

    with pytest.raises(layout_migration.PreflightGateError) as exc_untracked:
        m0001_preflight.check_preflight(repo)
    assert "UNCOMMITTED" in str(exc_untracked.value)
    assert untracked_rel in str(exc_untracked.value)

    untracked_ok = m0001_preflight.check_preflight(
        repo, allowed_uncommitted=[untracked_rel]
    )
    assert untracked_ok["ok"] is True
    assert untracked_ok["overridden"] == []

    # Companion records git root: matching relative string must never exempt companion files.
    ext_records = support.clone_template_git_repo(
        tmp_path / "ext_companion_records", with_commit=False
    )
    (ext_records / "src").mkdir(parents=True)
    (ext_records / "src" / "feature.py").write_text("v1\n", encoding="utf-8")
    _git(ext_records, "add", "src/feature.py")
    _git(ext_records, "commit", "-m", "seed companion")
    (ext_records / "src" / "feature.py").write_text("v2\n", encoding="utf-8")

    clean_repo = _init_repo(tmp_path, monkeypatch, name="clean_for_companion_check")
    with pytest.raises(layout_migration.PreflightGateError) as exc_comp:
        m0001_preflight.check_preflight(
            clean_repo,
            records_root=ext_records,
            allowed_uncommitted=["src/feature.py"],
        )
    assert "UNCOMMITTED" in str(exc_comp.value)
    assert "src/feature.py" in str(exc_comp.value)


# --------------------------------------------------------------------------------------
# Consolidated discovery & idless prose tests (from test_m0001_discover)
# --------------------------------------------------------------------------------------


def test_discover_across_five_corpus_shapes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """discover(repo) classifies trees, types, identities, status sources, and unclassifiables."""
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))

    roots: dict[str, Path] = {}
    for shape_name, builder in sorted(migration_corpus.SHAPES.items()):
        dest = tmp_path / shape_name
        dest.mkdir()
        roots[shape_name] = builder(dest)

    inv_a = m0001_discover.discover(roots["legacy_agents_layout"])
    assert inv_a.layout_stage_needed is True
    assert inv_a.sidecar_expected is False
    assert inv_a.sidecar_present is False
    assert len(inv_a.records) == 5
    assert all(r.source_tree == ".agents" for r in inv_a.records)
    assert len(inv_a.legacy_name_records) == 2
    assert len(inv_a.mint_records) == 3

    inv_b = m0001_discover.discover(roots["mixed_layout"])
    assert inv_b.layout_stage_needed is True
    assert {r.source_tree for r in inv_b.records} == {".aw/records", ".agents"}
    assert len(inv_b.mint_records) == 0

    inv_c = m0001_discover.discover(roots["idless_prose"])
    assert inv_c.layout_stage_needed is False
    assert len(inv_c.records) == 1
    prose_rec = inv_c.records[0]
    assert prose_rec.record_type == "ipd"
    assert prose_rec.identity is None
    assert prose_rec.needs_mint is True
    assert prose_rec.needs_rename is True
    assert prose_rec.status == "executed"
    assert prose_rec.status_source == "disposition"
    assert (
        prose_rec.title == "Implementation Plan Document (IPD) - Synthetic Prose Plan"
    )
    assert len(inv_c.unclassifiable) == 1
    assert inv_c.unclassifiable[0].rel_path == "notes/scratch.md"
    assert inv_c.unclassifiable[0].reason

    inv_d = m0001_discover.discover(roots["no_sidecar"])
    assert inv_d.layout_stage_needed is False
    assert inv_d.sidecar_expected is False
    assert len(inv_d.records) == 2
    assert {r.status_source for r in inv_d.records} == {"bullet"}

    inv_e = m0001_discover.discover(roots["companion_backend"])
    assert inv_e.layout_stage_needed is False
    assert len(inv_e.records) == 2
    assert all(r.source_tree == "companion" for r in inv_e.records)


def test_idless_dateless_prose_record_mints_and_converts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Dateless prose plan under plans/pending/ mints id6, uses pending disposition, and round-trips."""
    aw_home = tmp_path / "aw_home_dateless_prose"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.setenv("HOME", str(aw_home))

    repo = support.clone_template_git_repo(
        tmp_path / "dateless_prose", with_commit=False
    )
    rec = repo / ".aw" / "records"
    (rec / "plans" / "pending").mkdir(parents=True)
    (repo / ".aw" / ".gitignore").write_text(_DEFAULT_GITIGNORE, encoding="utf-8")
    plan_file = rec / "plans" / "pending" / "my-dateless-prose-plan.md"
    plan_file.write_text(
        "# Dateless Prose Plan Title\n\nBody with no metadata bullets.\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".aw/.gitignore", ".aw/records")
    _git(repo, "commit", "-m", "seed dateless prose plan")

    res = m0001_metadata_v2.run(
        repo,
        apply=True,
        commit=False,
        describer=lambda *a: "Dateless prose plan summary.",
    )
    assert res["status"] == "applied"
    assert res["round_trip"]["passed"] is True
    minted_id = res["minted_ids"]["plans/pending/my-dateless-prose-plan.md"]
    new_rel = res["rename_map"]["plans/pending/my-dateless-prose-plan.md"]
    assert new_rel.endswith(
        f"-{minted_id}-01-{minted_id}-my-dateless-prose-plan.ipd.md"
    )
    assert (rec / new_rel).is_file()
    assert not plan_file.exists()

    log_path = rec / "meta" / f"{minted_id}.jsonl"
    first_ev = artifact_meta.decode_line(
        log_path.read_text(encoding="utf-8").splitlines(keepends=True)[0]
    )
    assert first_ev["fields"]["status"] == "pending"
    assert first_ev["fields"]["title"] == "Dateless Prose Plan Title"


# --------------------------------------------------------------------------------------
# Consolidated step-2 sidecar expectedness & queueing tests (from test_m0001_sidecar)
# --------------------------------------------------------------------------------------


def test_sidecar_expected_missing_refusal_and_force_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fixture with an id6 spec or backlog item and no sidecar refuses unless force=True."""
    aw_home = tmp_path / "aw_home_missing_expected_sidecar"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = support.clone_template_git_repo(
        tmp_path / "missing_expected_sidecar", with_commit=False
    )
    rec_root = repo / ".aw" / "records"
    (rec_root / "specs" / "approved").mkdir(parents=True)
    (repo / ".aw" / ".gitignore").write_text(_DEFAULT_GITIGNORE, encoding="utf-8")

    spec = (
        rec_root
        / "specs"
        / "approved"
        / "20261101-demo-01-sp0001-expected-sidecar.spec.md"
    )
    spec.write_text(
        "# Spec: Expected sidecar\n\n"
        "- Id: sp0001\n"
        "- Status: approved\n\n"
        "## Workflow history\n\n"
        "- 2026-11-01 approved (aw specs): approved in review\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".aw/.gitignore", ".aw/records")
    _git(repo, "commit", "-m", "init id6 spec")

    with pytest.raises(layout_migration.PreflightGateError, match="history.jsonl"):
        m0001_metadata_v2.run(repo, apply=False, force=False, force_worktree=True)
    assert not (repo / ".aw" / "state" / "durable" / "migrations" / "m0001").exists()

    report = m0001_metadata_v2.run(repo, apply=False, force=True)
    assert report["status"] == "dry_run"
    assert report["sidecar"]["expected"] is True
    assert report["sidecar"]["present"] is False
    assert any(o["condition"] == "SIDECAR" for o in report["preflight"]["overridden"])


def test_sidecar_classification_queueing_and_orphan_export(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-30 case (1): status, repeated inline, rename/group, and orphan sidecar records."""
    aw_home = tmp_path / "aw_home_ac30_case1"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = support.clone_template_git_repo(tmp_path / "ac30_case1", with_commit=False)
    rec_root = repo / ".aw" / "records"
    (rec_root / "specs" / "approved").mkdir(parents=True)
    (rec_root / "backlog" / "open").mkdir(parents=True)
    (rec_root / "research").mkdir(parents=True)
    (rec_root / "prompts" / "pending").mkdir(parents=True)
    (rec_root / "comms" / "inbox").mkdir(parents=True)
    (repo / ".aw" / ".gitignore").write_text(_DEFAULT_GITIGNORE, encoding="utf-8")

    spec_path = (
        rec_root / "specs" / "approved" / "20261101-demo-01-sp1001-tracked-spec.spec.md"
    )
    spec_path.write_text(
        "# Spec: Tracked spec\n\n"
        "- Id: sp1001\n"
        "- Status: approved\n\n"
        "## Workflow history\n\n"
        "- 2026-11-02 approved (alice): human approved\n",
        encoding="utf-8",
    )
    bk_path = (
        rec_root
        / "backlog"
        / "open"
        / "20261101-demo-01-bk1001-tracked-item.backlog.md"
    )
    bk_path.write_text(
        "- Id: bk1001\n- Status: open\n- Summary: Tracked backlog item\n",
        encoding="utf-8",
    )
    (
        rec_root / "research" / "20261101-demo-01-rs1001-study.opus.findings.md"
    ).write_text(
        "---\nid: rs1001\nkind: findings\n---\n# Research study\n",
        encoding="utf-8",
    )
    (rec_root / "prompts" / "pending" / "20261101-1200-01-legacy-prompt.md").write_text(
        "<!-- aw-prompt: Id: pr1001 | Kind: review -->\n# Prompt\n",
        encoding="utf-8",
    )
    (rec_root / "comms" / "inbox" / "20261101-1200-01-msg.md").write_text(
        "- Id: cm1001\n\nMessage\n",
        encoding="utf-8",
    )

    _git(repo, "add", ".aw/.gitignore", ".aw/records")
    _git(repo, "commit", "-m", "init tracked records")

    rec_status = {
        "id6": "bk1001",
        "date": "20261101",
        "tree": "backlog",
        "workflow": "backlog",
        "actor": "tester",
        "message": "created",
    }
    rec_repeat_inline = {
        "id6": "sp1001",
        "date": "20261102",
        "tree": "specs",
        "workflow": "approved",
        "actor": "alice",
        "message": "human approved",
    }
    rec_rename = {
        "id6": "sp1001",
        "date": "20261103",
        "tree": "specs",
        "workflow": "rename",
        "actor": "tester",
        "message": "renamed",
        "verb": "rename",
        "from_name": "old.spec.md",
        "to_name": "20261101-demo-01-sp1001-tracked-spec.spec.md",
        "key_kind": "id6",
    }
    rec_research = {
        "id6": "rs1001",
        "date": "20261103",
        "tree": "research",
        "workflow": "research",
        "actor": "tester",
        "message": "adopted",
    }
    rec_prompt = {
        "id6": "pr1001",
        "date": "20261103",
        "tree": "prompts",
        "workflow": "prompts",
        "actor": "tester",
        "message": "staged",
    }
    rec_orphan = {
        "id6": "zz9999",
        "date": "20261015",
        "tree": "backlog",
        "workflow": "done",
        "actor": "tester",
        "message": "purged item history",
    }
    rec_synthetic = {
        "id6": "cm1001",
        "date": "20261016",
        "tree": "plans",
        "workflow": "rename",
        "actor": "tester",
        "message": "synthetic key",
        "key_kind": "synthetic",
    }

    sidecar_path = rec_root / "history.jsonl"
    sidecar_path.write_text(
        "".join(
            json.dumps(r) + "\n"
            for r in (
                rec_status,
                rec_repeat_inline,
                rec_rename,
                rec_research,
                rec_prompt,
                rec_orphan,
                rec_synthetic,
            )
        ),
        encoding="utf-8",
    )

    report = m0001_metadata_v2.run(repo, apply=False)
    assert report["sidecar"]["present"] is True
    assert report["sidecar"]["record_count"] == 7

    queued = report["sidecar_events"]
    assert set(queued.keys()) == {"bk1001", "sp1001", "rs1001", "pr1001"}
    assert "zz9999" not in queued
    assert "cm1001" not in queued

    bk_events = queued["bk1001"]
    assert len(bk_events) == 1
    assert bk_events[0] == {
        "op": "legacy",
        "source": "sidecar",
        "observed_day": "20261101",
        "position": 0,
        "ordering_confidence": "unknown",
        "line": rec_status,
    }

    sp_events = queued["sp1001"]
    assert len(sp_events) == 2
    assert sp_events[0]["line"] == rec_repeat_inline
    assert sp_events[1]["line"] == rec_rename

    allowed_keys = set(artifact_meta.OP_PAYLOAD_SCHEMAS["legacy"]) | {"op"}
    for ev_list in queued.values():
        for ev in ev_list:
            assert set(ev.keys()).issubset(allowed_keys)

    _, inline_hist = m0001_metadata_v2.load_legacy_artifact(spec_path, rec_root)
    assert len(inline_hist) == 1
    assert "human approved" in inline_hist[0]["line"]

    assert report["orphan_counts"] == {"zz9999": 1, "cm1001": 1}
    orphan_file = Path(report["orphan_export_path"])
    assert orphan_file.name == "sidecar-orphans.jsonl"
    orphan_lines = [
        json.loads(ln) for ln in orphan_file.read_text(encoding="utf-8").splitlines()
    ]
    assert orphan_lines == [rec_orphan, rec_synthetic]
    assert not (rec_root / "meta" / "zz9999.jsonl").exists()
    assert not (rec_root / "meta" / "cm1001.jsonl").exists()


# --------------------------------------------------------------------------------------
# IPD 57bad-cow21 E-04 / V-04: preflight finalized-lane & patch-ID-landed lane checks
# --------------------------------------------------------------------------------------


def test_preflight_linked_lane_clears_rebased_finalized_and_patch_id_and_refuses_unsafe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Preflight clears rebased finalized lanes (id6, id10, legacy in-file ID) and patch-ID lanes, while refusing unsafe lanes."""
    # --- (a) Clean rebased/re-committed lane whose touched plans are committed in plans/executed/ on main ---
    repo = _init_repo(tmp_path, monkeypatch, name="preflight_finalized_lanes")
    plans_pending = repo / ".aw" / "records" / "plans" / "pending"
    plans_executed = repo / ".aw" / "records" / "plans" / "executed"
    plans_executed.mkdir(parents=True, exist_ok=True)

    id10_plan = plans_pending / "20261102-demo-02-57bad-cow21-id10-plan.ipd.md"
    id10_plan.write_text(
        "---\nid: 57bad-cow21\nstatus: approved\n---\n# IPD: ID10 Plan\n",
        encoding="utf-8",
    )
    legacy_plan = plans_pending / "20261102-0900-01-sample-legacy.md"
    legacy_plan.write_text(
        "# IPD: Legacy named plan\n\n- Id: lg0001\n- Status: approved\n",
        encoding="utf-8",
    )
    pending_only_plan = plans_pending / "20261102-demo-03-pl0099-still-pending.ipd.md"
    pending_only_plan.write_text(
        "---\nid: pl0099\nstatus: approved\n---\n# IPD: Still Pending\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", "add id10, legacy, and pending plans")

    # Create a linked lane touching pl0001, 57bad-cow21, and lg0001 in pending/.
    wt_finalized = tmp_path / "wt-finalized"
    _git(
        repo,
        "worktree",
        "add",
        "-b",
        "aw/lane/rebased-finalized",
        str(wt_finalized),
        "HEAD",
    )
    for rel in (
        ".aw/records/plans/pending/20261101-demo-01-pl0001-sample-plan.ipd.md",
        ".aw/records/plans/pending/20261102-demo-02-57bad-cow21-id10-plan.ipd.md",
        ".aw/records/plans/pending/20261102-0900-01-sample-legacy.md",
    ):
        p = wt_finalized / rel
        p.write_text(
            p.read_text(encoding="utf-8") + "\nLane draft note\n", encoding="utf-8"
        )
    _git(wt_finalized, "add", ".aw/records")
    _git(wt_finalized, "commit", "-m", "lane work on three plans")

    # On main, move all three plans to plans/executed/ with DIFFERENT content (so neither ancestor nor patch-ID match).
    for fname in (
        "20261101-demo-01-pl0001-sample-plan.ipd.md",
        "20261102-demo-02-57bad-cow21-id10-plan.ipd.md",
        "20261102-0900-01-sample-legacy.md",
    ):
        src = plans_pending / fname
        dst = plans_executed / fname
        _git(repo, "mv", str(src.relative_to(repo)), str(dst.relative_to(repo)))
        dst.write_text(
            dst.read_text(encoding="utf-8") + "\nFinalized on main with new evidence\n",
            encoding="utf-8",
        )
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", "finalize three plans on main")

    # Confirm the lane is neither an ancestor nor patch-ID equivalent.
    assert (
        runner_shared.lane_work_has_landed(repo, "aw/lane/rebased-finalized") is False
    )
    assert (
        runner_shared.lane_work_landed_by_content(repo, "aw/lane/rebased-finalized")
        is False
    )

    res_finalized = m0001_preflight.check_preflight(repo)
    assert res_finalized["ok"] is True
    assert res_finalized["warnings"] == []
    assert len(res_finalized["finalized_lanes"]) == 1
    entry = res_finalized["finalized_lanes"][0]
    assert entry["branch"] == "aw/lane/rebased-finalized"
    assert entry["plan_ids"] == ["57bad-cow21", "lg0001", "pl0001"]

    # --- (d) Executed lane with dirty uncommitted plans/ edits must still refuse with LANES & uncommitted ---
    dirty_plan = (
        wt_finalized
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261101-demo-01-pl0001-sample-plan.ipd.md"
    )
    dirty_orig = dirty_plan.read_text(encoding="utf-8")
    dirty_plan.write_text(dirty_orig + "\nUncommitted edit\n", encoding="utf-8")
    with pytest.raises(layout_migration.PreflightGateError) as exc_dirty:
        m0001_preflight.check_preflight(repo)
    assert "LANES" in str(exc_dirty.value)
    assert "uncommitted" in str(exc_dirty.value)
    dirty_plan.write_text(dirty_orig, encoding="utf-8")

    # --- (f) Detached finalized lane must still refuse with LANES & landed=unknown ---
    _git(wt_finalized, "checkout", "--detach")
    with pytest.raises(layout_migration.PreflightGateError) as exc_det:
        m0001_preflight.check_preflight(repo)
    assert "LANES" in str(exc_det.value)
    assert "landed=unknown" in str(exc_det.value)
    _git(wt_finalized, "checkout", "aw/lane/rebased-finalized")

    # --- (b) Clean patch-ID-equivalent cherry-picked lane clears preflight ---
    wt_cherry = tmp_path / "wt-cherry"
    _git(repo, "worktree", "add", "-b", "aw/lane/cherry-pl0099", str(wt_cherry), "HEAD")
    cherry_plan = (
        wt_cherry
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261102-demo-03-pl0099-still-pending.ipd.md"
    )
    cherry_plan.write_text(
        cherry_plan.read_text(encoding="utf-8") + "\nCherry-picked edit\n",
        encoding="utf-8",
    )
    _git(wt_cherry, "add", ".aw/records")
    _git(wt_cherry, "commit", "-m", "edit pl0099 in lane")
    lane_sha = _git(wt_cherry, "rev-parse", "HEAD").stdout.strip()

    # Advance main with an unrelated commit, then cherry-pick lane_sha onto main.
    (repo / "unrelated.txt").write_text("advance main\n", encoding="utf-8")
    _git(repo, "add", "unrelated.txt")
    _git(repo, "commit", "-m", "advance main")
    _git(repo, "cherry-pick", lane_sha)

    assert runner_shared.lane_work_has_landed(repo, "aw/lane/cherry-pl0099") is False
    assert (
        runner_shared.lane_work_landed_by_content(repo, "aw/lane/cherry-pl0099") is True
    )
    res_cherry = m0001_preflight.check_preflight(repo)
    assert res_cherry["ok"] is True
    assert res_cherry["warnings"] == []
    # Only the rebased-finalized lane is recorded in finalized_lanes (cherry-picked cleared as landed).
    assert [fl["branch"] for fl in res_cherry["finalized_lanes"]] == [
        "aw/lane/rebased-finalized"
    ]

    # --- (c) Mixed executed-plus-pending lane refuses with LANES & landed=false ---
    wt_mixed = tmp_path / "wt-mixed"
    _git(
        repo,
        "worktree",
        "add",
        "-b",
        "aw/lane/mixed",
        str(wt_mixed),
        "aw/lane/rebased-finalized",
    )
    mixed_pending = (
        wt_mixed
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261102-demo-03-pl0099-still-pending.ipd.md"
    )
    mixed_pending.write_text(
        mixed_pending.read_text(encoding="utf-8") + "\nUnmerged pending edit\n",
        encoding="utf-8",
    )
    _git(wt_mixed, "add", ".aw/records")
    _git(wt_mixed, "commit", "-m", "touch pending plan alongside executed ones")

    with pytest.raises(layout_migration.PreflightGateError) as exc_mixed:
        m0001_preflight.check_preflight(repo)
    assert "LANES" in str(exc_mixed.value)
    assert "landed=false" in str(exc_mixed.value)
    assert "aw/lane/mixed" in str(exc_mixed.value)
    _git(repo, "worktree", "remove", "--force", str(wt_mixed))

    # --- (e) Genuinely unmerged non-finalized lane refuses with LANES & landed=false ---
    wt_unmerged = tmp_path / "wt-unmerged"
    _git(
        repo,
        "worktree",
        "add",
        "-b",
        "aw/lane/unmerged-pl0099",
        str(wt_unmerged),
        "HEAD",
    )
    unmerged_plan = (
        wt_unmerged
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261102-demo-03-pl0099-still-pending.ipd.md"
    )
    unmerged_plan.write_text(
        unmerged_plan.read_text(encoding="utf-8") + "\nGenuinely unmerged work\n",
        encoding="utf-8",
    )
    _git(wt_unmerged, "add", ".aw/records")
    _git(wt_unmerged, "commit", "-m", "unmerged work on pl0099")

    with pytest.raises(layout_migration.PreflightGateError) as exc_unm:
        m0001_preflight.check_preflight(repo)
    assert "LANES" in str(exc_unm.value)
    assert "landed=false" in str(exc_unm.value)
    assert "aw/lane/unmerged-pl0099" in str(exc_unm.value)
