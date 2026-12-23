"""Behavioral tests for agent_workflows/synth_state.py (IPD 38cay-zon70 E-01 / V-01).

Covers specification 37jip-mej96:
- R-81a / AC-100: mint_run_dir run-* storage, state.json loading via runner_shared.load_state
  and run_viewer.load_run_summary with action='dispatch' queue items and zero missing-artifact
  findings;
- Hash-chained events.jsonl replay (run_ledger_store.compute_record_hash / GENESIS_HASH) and
  fail-closed state='failed' on tampering, sequence gaps, or corrupt JSON;
- R-85 / AC-47: non-blocking per-run lock refusing concurrent mutator with exit 2 'run-locked',
  readable lock.json with PID and start token, lock-free reads, and non-blocking
  request_cancel_locked_run;
- Section 3.3 <run> selector resolution and <doc-id6> 'not-in-run' refusal;
- R-68 / R-70 / R-72 / R-74 / R-75 / R-88 / R-97 / AC-40 / AC-42 / AC-70: globally unique id6s,
  cross-tree NN allocation across research and specs, D177 .reconciliation. matrix naming without
  ACE facet, R-97 front-matter-only live matrix/working records with companion bodies, preserved
  revision bodies in <C>/revisions/, leak quarantine ('leak-detected'), Section 6.10 MS metadata
  passing research_index.check_drift (aw research index --check);
- R-77 / AC-71: companion provenance surviving deletion of run directory with zero session IDs
  and project_context.redact_public_context redaction;
- AC-99: existing Set date preservation (20261024) on working spec for both research-existing and
  spec-only existing Sets.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

from agent_workflows import (
    artifact_audit,
    artifact_meta,
    research_contract,
    research_index,
    run_ledger_store,
    run_viewer,
    runner_shared,
    synth_state,
)
from tests import support


def _git(repo: Path, *args: str) -> None:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
        env=support.clean_git_env(),
    )
    assert proc.returncode == 0, f"git {' '.join(args)} failed: {proc.stderr}"


_TEMPLATE_REPO_CACHE: Dict[str, Path] = {}


def _get_template_repo() -> Path:
    cached = _TEMPLATE_REPO_CACHE.get("default")
    if cached is not None and (cached / ".git").is_dir():
        return cached
    base = Path(tempfile.mkdtemp(prefix="aw-synth-state-tpl-"))
    support.register_process_tempdir(base, reset=_TEMPLATE_REPO_CACHE.clear)
    repo = support.clone_template_git_repo(
        base / "repo", with_commit=False, branch="main"
    )
    (repo / ".aw" / "records" / "meta").mkdir(parents=True)
    (repo / ".aw" / "records" / "research").mkdir(parents=True)
    (repo / ".aw" / "records" / "specs" / "draft").mkdir(parents=True)
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
    )
    (repo / "README.md").write_text("fixture repo\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    _TEMPLATE_REPO_CACHE["default"] = repo
    return repo


def _init_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    repo = tmp_path / "repo"
    shutil.copytree(
        _get_template_repo(),
        repo,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
    )
    return repo


@pytest.mark.core
def test_mint_run_dir_state_json_loads_via_runner_shared_and_run_viewer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-100: run-* directory and state.json load via load_state and load_run_summary cleanly."""
    repo = _init_repo(tmp_path, monkeypatch)

    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="cachelyr", kind="spec", state="running"
    )
    assert run_id.startswith("run-")
    assert run_dir.parent == runner_shared.state_root(repo)
    assert run_dir.name == run_id

    e1 = synth_state.make_dispatch_queue_entry(
        position=1,
        dispatch_id="d001",
        stage="generate",
        participant="opus",
        status="completed",
        id6=None,
    )
    e2 = synth_state.make_dispatch_queue_entry(
        position=2,
        dispatch_id="d002",
        stage="generate",
        participant="gem",
        status="running",
        id6=None,
    )
    synth_state.upsert_dispatch_queue_item(run_dir, e1)
    synth_state.upsert_dispatch_queue_item(run_dir, e2)

    loaded = runner_shared.load_state(run_dir)
    assert loaded["driver"] == {"id": "synth"}
    assert len(loaded["queue"]) == 2
    assert all(item["action"] == "dispatch" for item in loaded["queue"])
    assert loaded["queue"][0]["id6"] is None

    summary = run_viewer.load_run_summary(run_dir, repo_root=repo)
    assert summary is not None
    assert summary.run_id == run_id
    assert summary.driver == "Synth"
    assert len(summary.steps) == 2
    for step in summary.steps:
        assert step.action == "dispatch"
        audit = artifact_audit.audit_artifact(
            repo,
            step.id6,
            step.stem,
            status=step.status,
            action=step.action,
        )
        assert not audit.has_discrepancy
        assert not audit.missing_entirely


@pytest.mark.core
def test_hash_chained_event_log_replay_and_fail_closed_tampering(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Hash-chained events.jsonl replays deterministically and fails closed on tampering."""
    repo = _init_repo(tmp_path, monkeypatch)
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="logtest", kind="spec", state="prepared"
    )
    comp_dir = (
        repo
        / ".aw"
        / "records"
        / "research"
        / "20261222-logtest-00-aaaaaa-brief.research-prompt.data"
    )
    comp_dir.mkdir(parents=True)

    ev1 = synth_state.append_event(
        run_dir,
        "run-created",
        {"set_id": "logtest", "kind": "spec", "state": "prepared"},
        run_id=run_id,
        companion_dir=comp_dir,
        repo_root=repo,
    )
    ev2 = synth_state.append_event(
        run_dir,
        "state-changed",
        {"to": "running"},
        run_id=run_id,
        companion_dir=comp_dir,
        repo_root=repo,
    )
    ev3 = synth_state.append_event(
        run_dir,
        "dispatch-planned",
        {"dispatch_id": "d001", "stage": "generate", "participant": "opus"},
        run_id=run_id,
        companion_dir=comp_dir,
        repo_root=repo,
    )

    assert ev1["seq"] == 1
    assert ev1["prev_hash"] == run_ledger_store.GENESIS_HASH
    assert ev2["seq"] == 2
    assert ev2["prev_hash"] == run_ledger_store.compute_record_hash(ev1)
    assert ev3["seq"] == 3
    assert ev3["prev_hash"] == run_ledger_store.compute_record_hash(ev2)

    # Companion mirror matches byte-for-byte
    assert (comp_dir / "events.jsonl").read_bytes() == (
        run_dir / "events.jsonl"
    ).read_bytes()

    replayed = synth_state.replay_run_state(run_dir)
    assert replayed.valid is True
    assert replayed.state == "running"
    assert replayed.set_id == "logtest"
    assert replayed.event_count == 3
    assert "d001" in replayed.dispatches

    # Tamper with event 1 payload -> breaks event 2 prev_hash
    events_path = run_dir / "events.jsonl"
    lines = events_path.read_text(encoding="utf-8").splitlines()
    tampered_ev1 = json.loads(lines[0])
    tampered_ev1["data"]["set_id"] = "tampered"
    lines[0] = json.dumps(tampered_ev1, sort_keys=True, separators=(",", ":"))
    events_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    broken = synth_state.replay_run_state(run_dir)
    assert broken.valid is False
    assert broken.state == "failed"
    assert broken.error and "hash chain" in broken.error
    assert runner_shared.load_state(run_dir)["state"] == "failed"

    # Sequence gap fails closed
    ev_gap = dict(ev2)
    ev_gap["seq"] = 5
    gap_path = run_dir / "gap-events.jsonl"
    gap_path.write_text(
        json.dumps(ev1, sort_keys=True, separators=(",", ":"))
        + "\n"
        + json.dumps(ev_gap, sort_keys=True, separators=(",", ":"))
        + "\n",
        encoding="utf-8",
    )
    gapped = synth_state.replay_run_state(
        run_dir, events_path=gap_path, fail_closed_state=False
    )
    assert gapped.valid is False
    assert gapped.state == "failed"
    assert gapped.error and "sequence gap" in gapped.error

    # Corrupt JSON line fails closed
    corrupt_path = run_dir / "corrupt-events.jsonl"
    corrupt_path.write_text("{not-json\n", encoding="utf-8")
    corrupt = synth_state.replay_run_state(
        run_dir, events_path=corrupt_path, fail_closed_state=False
    )
    assert corrupt.valid is False
    assert corrupt.state == "failed"


def test_per_run_lock_refuses_second_mutator_and_nonblocking_cancel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-47: concurrent mutator exits 2 run-locked; cancel writes sidecar without blocking."""
    repo = _init_repo(tmp_path, monkeypatch)
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="lockset", kind="spec", state="running"
    )

    with synth_state.acquire_run_lock(run_dir) as lock_handle:
        assert synth_state.is_run_locked(run_dir) is True

        # Readable lock.json sidecar carries pid, host, start_token
        info = synth_state.read_run_lock_info(run_dir)
        assert info is not None
        assert info["pid"] == os.getpid()
        assert info["host"]
        assert info["start_token"] is not None

        # Second mutator in same process is refused non-blocking with exit 2 'run-locked'
        with pytest.raises(synth_state.SynthStateError) as exc_info:
            synth_state.acquire_run_lock(run_dir)
        assert exc_info.value.code == "run-locked"
        assert exc_info.value.exit_code == 2

        # Cross-process mutator is also refused non-blocking with exit 2 'run-locked'
        probe_script = (
            "import sys; from pathlib import Path; "
            "from agent_workflows import synth_state; "
            f"run_dir = Path({str(run_dir)!r});\n"
            "try:\n"
            "    synth_state.acquire_run_lock(run_dir)\n"
            "except synth_state.SynthStateError as e:\n"
            "    print(e.code)\n"
            "    sys.exit(e.exit_code)\n"
            "sys.exit(0)\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", probe_script],
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        assert proc.returncode == 2
        assert proc.stdout.strip() == "run-locked"

        # Read verbs run lock-free while held
        resolved = synth_state.resolve_run_selector(repo, run_id, mutating=False)
        assert resolved.run_id == run_id

        # Non-blocking cancel writes cancel-requested.json and signals when start token matches
        sent_signals: List[Tuple[int, int]] = []
        cancel_res = synth_state.request_cancel_locked_run(
            run_dir,
            reason="operator requested stop",
            signal_fn=lambda pid, sig: sent_signals.append((pid, sig)),
        )
        assert cancel_res.signaled is True
        assert cancel_res.target_pid == os.getpid()
        assert sent_signals == [(os.getpid(), signal.SIGTERM)]
        cancel_doc = synth_state.read_cancel_request(run_dir)
        assert cancel_doc is not None
        assert cancel_doc["reason"] == "operator requested stop"

        # Stale PID / mismatched start token must NOT signal
        sent_signals.clear()
        mismatch_res = synth_state.request_cancel_locked_run(
            run_dir,
            reason="stale token test",
            signal_fn=lambda pid, sig: sent_signals.append((pid, sig)),
            start_token_fn=lambda _pid: "different-boot-token",
        )
        assert mismatch_res.signaled is False
        assert mismatch_res.stale_or_mismatch is True
        assert sent_signals == []
        assert lock_handle.run_dir == run_dir

    # After release, lock is free and lock.json sidecar is removed
    assert synth_state.is_run_locked(run_dir) is False
    assert synth_state.read_run_lock_info(run_dir) is None


@pytest.mark.core
def test_run_selector_resolution_and_doc_in_run_scoping(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Section 3.3 <run> selector resolution ignores non-synth dirs and scopes <doc-id6>."""
    repo = _init_repo(tmp_path, monkeypatch)

    # Create a non-synth run directory that must be ignored
    other_id, other_dir = runner_shared.mint_run_dir(
        repo, run_id="run-20261222T010000Z-99999"
    )
    synth_state.atomic_write_json(
        other_dir / "state.json",
        {
            "run_id": other_id,
            "driver": {"id": "oc"},
            "queue": [],
            "created_at": "2026-12-22T09:00:00Z",
        },
    )

    r1_id, r1_dir = synth_state.create_run_dir(
        repo,
        set_id="alpha",
        kind="spec",
        run_id="run-20261220T100000Z-10001",
        state="finalized-clean",
    )
    r2_id, r2_dir = synth_state.create_run_dir(
        repo,
        set_id="alpha",
        kind="spec",
        run_id="run-20261221T100000Z-20002",
        state="capped",
    )
    r3_id, r3_dir = synth_state.create_run_dir(
        repo,
        set_id="beta",
        kind="research",
        run_id="run-20261221T100000Z-20003",
        state="finalized-clean",
    )
    # Deterministic created_at ordering
    for rdir, ts in (
        (r1_dir, "2026-12-20T10:00:00Z"),
        (r2_dir, "2026-12-21T10:00:00Z"),
        (r3_dir, "2026-12-22T10:00:00Z"),
    ):
        st = runner_shared.load_state(rdir)
        st["created_at"] = ts
        synth_state.write_run_state(rdir, st)

    # Non-synth run is excluded
    all_runs = synth_state.list_synth_runs(repo)
    assert {r.run_id for r in all_runs} == {r1_id, r2_id, r3_id}

    # Exact match
    assert synth_state.resolve_run_selector(repo, r1_id).run_id == r1_id
    # Unique >= 12-char prefix
    assert synth_state.resolve_run_selector(repo, "run-20261220T10").run_id == r1_id
    # Ambiguous >= 12-char prefix exits 2
    with pytest.raises(synth_state.SynthStateError) as amb_exc:
        synth_state.resolve_run_selector(repo, "run-20261221T1000")
    assert amb_exc.value.code == "run-ambiguous"
    assert amb_exc.value.exit_code == 2

    # Literal 'last' picks most recently started synth run
    assert synth_state.resolve_run_selector(repo, "last").run_id == r3_id

    # Setid disambiguation: alpha has 1 terminal (r1) + 1 non-terminal (r2)
    assert (
        synth_state.resolve_run_selector(repo, "alpha", mutating=True).run_id == r2_id
    )
    assert (
        synth_state.resolve_run_selector(repo, "alpha", mutating=False).run_id == r2_id
    )

    # Mutating on beta (only terminal) exits 2
    with pytest.raises(synth_state.SynthStateError) as nonact_exc:
        synth_state.resolve_run_selector(repo, "beta", mutating=True)
    assert nonact_exc.value.exit_code == 2
    # Read on beta resolves sole terminal match
    assert (
        synth_state.resolve_run_selector(repo, "beta", mutating=False).run_id == r3_id
    )

    # <doc-id6> scoping to records published by run
    brief = synth_state.publish_research_record(
        repo,
        r2_dir,
        set_id="alpha",
        kind="research-prompt",
        slug="alpha-brief",
        summary="Alpha brief",
        body="# Alpha\n\n## Objectives\n- B-1: Build alpha\n",
        run_role="brief",
        run_kind="spec",
    )
    found = synth_state.resolve_doc_in_run(r2_dir, brief.id6)
    assert found["id6"] == brief.id6

    with pytest.raises(synth_state.SynthStateError) as not_in_run:
        synth_state.resolve_doc_in_run(r3_dir, brief.id6)
    assert not_in_run.value.code == "not-in-run"
    assert not_in_run.value.exit_code == 2


def test_owner_verb_publishing_d177_r97_revisions_leaks_and_research_index_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-40, AC-42, AC-70: unique id6, cross-tree NN, D177, R-97, revisions, leaks, index check."""
    repo = _init_repo(tmp_path, monkeypatch)
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="cachelyr", kind="spec", state="running"
    )

    # 00: brief (research-prompt)
    brief = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="cachelyr",
        kind="research-prompt",
        slug="cache-layer-brief",
        summary="Cache layer brief",
        body="# Cache Layer\n\n## Objectives\n- B-1: Add cache layer\n",
        run_role="brief",
        run_kind="spec",
    )
    assert brief.order == 0
    assert brief.companion_dir is not None
    comp = brief.companion_dir
    assert (comp / "revisions" / f"{brief.id6}-r00.md").is_file()

    # 01: candidate (source-draft, D177 two-facet opencode.opus55high)
    cand = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="cachelyr",
        kind="source-draft",
        slug="cache-layer",
        summary="Candidate draft by opus",
        body="# Candidate Spec\n\n## R-1\nInitial body.\n",
        run_role="candidate",
        run_kind="spec",
        participant="opus",
        ace="opencode",
        model="opus55high",
        identity_class="confirmed",
        isolation="enforced",
        assurance="thorough",
        companion_dir=comp,
    )
    assert cand.order == 1
    assert ".opencode.opus55high.source-draft.md" in cand.path.name

    # 02: assessment with assessment_subject relation
    assess = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="cachelyr",
        kind="assessment",
        slug="cache-layer-review",
        summary="Review of candidate",
        body="# Assessment\n\nNo defects found.\n",
        run_role="assessment",
        run_kind="spec",
        participant="gem",
        ace="agy",
        model="gemini38flashhigh",
        identity_class="echoed",
        isolation="instruction-only",
        assurance="thorough",
        assessment_subject=cand.id6,
        companion_dir=comp,
    )
    assert assess.order == 2
    assert ".agy.gemini38flashhigh.assessment.md" in assess.path.name

    # D177 refusal: ACE facet forbidden on reconciliation-report
    with pytest.raises(synth_state.SynthStateError) as facet_exc:
        synth_state.publish_research_record(
            repo,
            run_dir,
            set_id="cachelyr",
            kind="reconciliation-report",
            slug="cache-layer-matrix",
            summary="Bad matrix",
            body="# Matrix\n",
            run_role="reconciliation",
            ace="opencode",
            model="reconciliation",
            companion_dir=comp,
        )
    assert facet_exc.value.code == "invalid-facet"

    # 03: matrix (reconciliation-report): .reconciliation. with no ACE facet, R-97 front-matter-only
    matrix = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="cachelyr",
        kind="reconciliation-report",
        slug="cache-layer-matrix",
        summary="Synthesis matrix",
        body="# Synthesis Matrix\n\nRow 1 adopted.\n",
        run_role="reconciliation",
        run_kind="spec",
        assurance="thorough",
        companion_dir=comp,
    )
    assert matrix.order == 3
    assert ".reconciliation.reconciliation-report.md" in matrix.path.name
    for ace_name in research_contract.ACES:
        assert f".{ace_name}." not in matrix.path.name
    assert matrix.deferred_body is True
    # Tracked matrix record is front-matter-only while live body is in <C>/matrix.md (R-97)
    matrix_disk = matrix.path.read_text(encoding="utf-8")
    assert "Row 1 adopted." not in matrix_disk
    assert (
        (comp / "matrix.md")
        .read_text(encoding="utf-8")
        .strip()
        .endswith("Row 1 adopted.")
    )

    # 04: working spec (cross-tree NN increments from research 03 -> spec 04)
    spec = synth_state.publish_working_spec(
        repo,
        run_dir,
        set_id="cachelyr",
        slug="cache-layer",
        title="Cache Layer Specification",
        body="# Spec: Cache Layer\n\n## Requirements\n- R-1: Cache reads.\n",
        summary="Cache layer spec",
        companion_dir=comp,
        assurance="thorough",
    )
    assert spec.order == 4
    assert f"-cachelyr-04-{spec.id6}-cache-layer.spec.md" in spec.path.name

    # 05: next research record increments past spec 04 -> research 05
    findings_rec = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="cachelyr",
        kind="findings",
        slug="cache-layer-findings",
        summary="Live working findings",
        body="# Working Findings\n\nFact 1.\n",
        run_role="final",
        run_kind="research",
        multi_contributor=True,
        assurance="thorough",
        companion_dir=comp,
    )
    assert findings_rec.order == 5
    assert ".reconciliation.findings.md" in findings_rec.path.name
    assert findings_rec.deferred_body is True
    assert "Fact 1." not in findings_rec.path.read_text(encoding="utf-8")
    assert "Fact 1." in (comp / "working.md").read_text(encoding="utf-8")

    # All id6s are globally unique
    all_ids = [brief.id6, cand.id6, assess.id6, matrix.id6, spec.id6, findings_rec.id6]
    assert len(set(all_ids)) == len(all_ids)

    # Revision update preserves id6 and filename, archives r01, updates MS revision=1
    cand_name_before = cand.path.name
    rev1 = synth_state.update_revision(
        repo,
        run_dir,
        id6=cand.id6,
        new_body="# Candidate Spec\n\n## R-1\nRevised body r01.\n",
        companion_dir=comp,
    )
    assert rev1.revision == 1
    assert rev1.path.name == cand_name_before
    assert (comp / "revisions" / f"{cand.id6}-r00.md").read_text(
        encoding="utf-8"
    ) == "# Candidate Spec\n\n## R-1\nInitial body.\n"
    assert (comp / "revisions" / f"{cand.id6}-r01.md").read_text(
        encoding="utf-8"
    ) == "# Candidate Spec\n\n## R-1\nRevised body r01.\n"
    assert "Revised body r01." in cand.path.read_text(encoding="utf-8")

    # Revising deferred-body matrix updates <C>/matrix.md while keeping tracked file front-matter-only
    mat_rev1 = synth_state.update_revision(
        repo,
        run_dir,
        id6=matrix.id6,
        new_body="# Synthesis Matrix\n\nRow 1 and Row 2 adopted.\n",
        companion_dir=comp,
    )
    assert mat_rev1.revision == 1
    assert mat_rev1.deferred_body is True
    assert "Row 2 adopted." not in matrix.path.read_text(encoding="utf-8")
    assert "Row 2 adopted." in (comp / "matrix.md").read_text(encoding="utf-8")
    assert (comp / "revisions" / f"{matrix.id6}-r01.md").is_file()

    # Check MS Section 6.10 fields on candidate and assessment
    meta_ctx = artifact_meta.legacy_context(repo)
    st_cand = artifact_meta.read(cand.id6, project_context=meta_ctx)
    assert st_cand.fields["run_role"] == "candidate"
    assert st_cand.fields["participant"] == "opus"
    assert st_cand.fields["revision"] == 1
    assert st_cand.fields["identity_class"] == "confirmed"
    assert st_cand.fields["isolation"] == "enforced"
    assert st_cand.fields["assurance"] == "thorough"

    st_assess = artifact_meta.read(assess.id6, project_context=meta_ctx)
    assert st_assess.fields["assessment_subject"] == cand.id6

    # aw research index --check (research_index.check_drift) reports ZERO drift (AC-70)
    research_root = research_contract.resolve_research_root(repo)
    drifts = research_index.check_drift(repo, research_root)
    assert drifts == [], f"Unexpected research index drift: {drifts}"

    # Verify working spec owner-verb note + R-62 forbidden status refusal
    assert synth_state.note_working_spec(repo, spec.id6, "synth accept: reviewed") == 0
    for forbidden in ("reviewed", "approved", "implementing", "implemented"):
        with pytest.raises(synth_state.SynthStateError) as forb_exc:
            synth_state.transition_working_spec(repo, spec.id6, forbidden)
        assert forb_exc.value.code == "forbidden-spec-status"
        assert forb_exc.value.exit_code == 2

    # Leak quarantine: fail-level leak quarantines without writing any tracked file (R-88)
    tracked_before = sorted(research_root.rglob("*.md"))
    leaked_home = os.path.expanduser("~")
    with pytest.raises(synth_state.SynthStateError) as leak_exc:
        synth_state.publish_research_record(
            repo,
            run_dir,
            set_id="cachelyr",
            kind="source-draft",
            slug="cache-layer",
            summary="Leaked candidate",
            body=f"# Candidate\nLocal path {leaked_home}/private/keys.txt\n",
            run_role="candidate",
            participant="sol",
            ace="opencode",
            model="gpt61solmedium",
            companion_dir=comp,
        )
    assert leak_exc.value.code == "leak-detected"
    assert leak_exc.value.exit_code == 2
    assert sorted(research_root.rglob("*.md")) == tracked_before
    assert runner_shared.load_state(run_dir)["state"] == "waiting-for-human"
    quarantine_files = list((run_dir / "quarantine").glob("*.md"))
    assert len(quarantine_files) == 1
    replayed_after_leak = synth_state.replay_run_state(run_dir)
    assert replayed_after_leak.state == "waiting-for-human"
    assert replayed_after_leak.waiting_reason == "leak-detected"
    assert len(replayed_after_leak.leaks) == 1


def test_companion_provenance_survives_run_dir_deletion_with_zero_session_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-71: deleting run_dir leaves companion provenance readable with zero session IDs."""
    repo = _init_repo(tmp_path, monkeypatch)
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="provset", kind="spec", state="finalized-clean"
    )
    brief = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="provset",
        kind="research-prompt",
        slug="prov-brief",
        summary="Provenance test brief",
        body="# Provenance\n\n## Objectives\n- B-1: Verify durability\n",
        run_role="brief",
        run_kind="spec",
    )
    assert brief.companion_dir is not None
    comp = brief.companion_dir

    synth_state.append_event(
        run_dir,
        "human-decision",
        {"kind": "accept", "actor": "human", "message": "looks good"},
        run_id=run_id,
        companion_dir=comp,
        repo_root=repo,
    )

    fake_home_prefix = "/" + "home/" + "testfixture"
    abs_outside = f"{fake_home_prefix}/secret-workspace/raw.log"
    run_doc: dict[str, Any] = {
        "run_id": run_id,
        "state": "finalized-clean",
        "target_repo": str(repo),
        "session_id": "ses-secret-999",
        "brief": {"id6": brief.id6, "path": str(brief.path)},
    }
    dispatches = {
        "d001": {
            "dispatch_id": "d001",
            "stage": "generate",
            "participant": "opus",
            "session_id": "ses-opencode-12345",
            "host": "dev-workstation",
            "raw_log": abs_outside,
            "wall_seconds": 12.4,
        }
    }
    decisions = {
        "decisions": [
            {"kind": "decide", "conflict": "X-1", "choice": "a", "actor": "human"}
        ]
    }
    journal = {"steps": [{"op": "promote", "status": "done"}]}
    receipt = {"run_id": run_id, "final_state": "finalized-clean"}

    mirrored = synth_state.mirror_companion_provenance(
        run_dir,
        comp,
        repo_root=repo,
        run_doc=run_doc,
        dispatch_summaries=dispatches,
        decisions=decisions,
        journal=journal,
        receipt=receipt,
        matrix_body="# Matrix\nFinal rows.\n",
    )
    assert "run.json" in mirrored
    assert "dispatches/d001.json" in mirrored
    assert "events.jsonl" in mirrored
    assert "decisions.json" in mirrored
    assert "journal.json" in mirrored

    # Delete disposable run directory completely
    shutil.rmtree(run_dir)
    assert not run_dir.exists()

    # Companion provenance remains intact and readable
    comp_run = json.loads((comp / "run.json").read_text(encoding="utf-8"))
    assert comp_run["run_id"] == run_id
    assert comp_run["target_repo"] == "<REDACTED_LOCAL_PATH>"
    assert "session_id" not in comp_run
    assert comp_run["brief"]["path"] == brief.rel_path

    comp_d1 = json.loads(
        (comp / "dispatches" / "d001.json").read_text(encoding="utf-8")
    )
    assert "session_id" not in comp_d1
    assert "host" not in comp_d1
    assert "raw_log" not in comp_d1
    assert comp_d1["wall_seconds"] == 12.4

    # No session ID anywhere in companion tree
    for p in comp.rglob("*"):
        if p.is_file():
            txt = p.read_text(encoding="utf-8")
            assert "ses-secret-999" not in txt
            assert "ses-opencode-12345" not in txt
            assert fake_home_prefix not in txt

    # Mirrored event log still verifies cleanly and replays
    valid, events, err = synth_state.verify_event_log(comp / "events.jsonl")
    assert valid is True, err
    assert len(events) >= 2
    assert (
        json.loads((comp / "decisions.json").read_text(encoding="utf-8"))["decisions"][
            0
        ]["conflict"]
        == "X-1"
    )
    assert (
        json.loads((comp / "journal.json").read_text(encoding="utf-8"))["steps"][0][
            "status"
        ]
        == "done"
    )


def test_set_date_preservation_for_research_and_spec_only_existing_sets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-99: existing Set dated 20261024 preserves 20261024 on working spec (both trees)."""
    repo = _init_repo(tmp_path, monkeypatch)

    # Case 1: research-existing Set dated 20261024
    _r1_id, r1_dir = synth_state.create_run_dir(
        repo, set_id="oldres", kind="spec", state="running"
    )
    brief1 = synth_state.publish_research_record(
        repo,
        r1_dir,
        set_id="oldres",
        kind="research-prompt",
        slug="old-topic-brief",
        summary="Old topic brief",
        body="# Old Topic\n\n## Objectives\n- B-1: Keep date\n",
        run_role="brief",
        run_kind="spec",
        date_str="20261024",
    )
    assert brief1.path.name.startswith("20261024-oldres-00-")

    # Later day publish_working_spec (no explicit date_str) preserves 20261024
    spec1 = synth_state.publish_working_spec(
        repo,
        r1_dir,
        set_id="oldres",
        slug="old-topic",
        title="Old Topic Spec",
        body="# Spec: Old Topic\n\n## Requirements\n- R-1: Preserve date.\n",
        companion_dir=brief1.companion_dir,
        date_str="20261222",
    )
    assert spec1.path.name.startswith("20261024-oldres-01-")
    assert spec1.date_str == "20261024"

    # Case 2: spec-only existing Set dated 20261024 (no research files in Set yet)
    _r2_id, r2_dir = synth_state.create_run_dir(
        repo, set_id="oldspec", kind="spec", state="running"
    )
    existing_spec = synth_state.publish_working_spec(
        repo,
        r2_dir,
        set_id="oldspec",
        slug="incumbent",
        title="Existing Spec Only Set",
        body="# Spec: Existing\n\n## Requirements\n- R-1: Existing.\n",
        date_str="20261024",
    )
    assert existing_spec.path.name.startswith("20261024-oldspec-01-")

    # New brief + working spec in that spec-only Set both inherit 20261024 and allocate NN=02, 03
    brief2 = synth_state.publish_research_record(
        repo,
        r2_dir,
        set_id="oldspec",
        kind="research-prompt",
        slug="follow-brief",
        summary="Follow up brief",
        body="# Follow Up\n\n## Objectives\n- B-1: Follow up\n",
        run_role="brief",
        run_kind="spec",
        date_str="20261222",
    )
    assert brief2.path.name.startswith("20261024-oldspec-02-")

    spec2 = synth_state.publish_working_spec(
        repo,
        r2_dir,
        set_id="oldspec",
        slug="follow",
        title="Follow Up Spec",
        body="# Spec: Follow Up\n\n## Requirements\n- R-1: Inherit date.\n",
        companion_dir=brief2.companion_dir,
        date_str="20261222",
    )
    assert spec2.path.name.startswith("20261024-oldspec-03-")
    assert spec2.date_str == "20261024"

    # Verify group_working_spec (use_group_rename=True) and from_spec lineage through owner verbs
    spec3 = synth_state.publish_working_spec(
        repo,
        r2_dir,
        set_id="oldspec",
        slug="grouped-follow",
        title="Grouped Follow Up Spec",
        body="# Spec: Grouped Follow Up\n\n## Requirements\n- R-1: Grouped via owner verb.\n",
        companion_dir=brief2.companion_dir,
        from_spec=existing_spec.id6,
        use_group_rename=True,
        date_str="20261222",
    )
    assert spec3.path.is_file()
    assert spec3.path.name.startswith(f"20261024-oldspec-04-{spec3.id6}-")
    st_spec3 = artifact_meta.read(
        spec3.id6, project_context=artifact_meta.legacy_context(repo)
    )
    assert st_spec3.fields["set"] == "oldspec"
    assert st_spec3.fields["order"] == 4
    assert st_spec3.fields["from_spec"] == existing_spec.id6
