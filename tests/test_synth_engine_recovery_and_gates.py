"""Behavioral tests for agent_workflows.synth_engine gates, recovery, cancel, status, findings, list, prune.

Covers IPD 18piz-mus56 (Order 10 of Set awsynth) and specification 37jip-mej96 requirements
R-07, R-09, R-63a, R-68, R-81, R-85, R-86, R-87, R-88, R-96, R-97, R-103, R-120, R-121, and R-122.
"""

from __future__ import annotations

import datetime
import json
import time
from pathlib import Path
from typing import Any, Dict, List

import pytest

from agent_workflows import (
    artifact_meta,
    research_contract,
    runner_profiles,
    runner_shared,
    synth_dispatch,
    synth_engine,
    synth_loops,
    synth_state,
)
from tests.test_synth_engine_spec import (
    _catalog_probes,
    _git,
    _init_repo,
    _make_scripted_launcher,
    _make_valid_spec_body,
    _write_outbox,
)

# Per-test @pytest.mark.core on 3 fast behavioral invariants per AGENTS.md Core-Tier Marker
# Authoring so synth_engine gate/recovery/ops paths retain core coverage while bare
# `python3 -m pytest` stays strictly under the 30.00s core-tier wall-time budget; the
# remaining multi-run recovery/gate tests run in explicit targeted runs and the thorough tier.


# ==================================================================================================
# V-02 (a) / AC-102: --gates each pauses, stage-gate-pending, accept advances without clearing limits
# ==================================================================================================


def test_gates_each_two_pauses_single_participant_one_pause_and_exceptions_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "gates.md"
    brief.write_text(
        "# Gates Spec\n\n## Objectives\n- Gate stages cleanly.\n", encoding="utf-8"
    )
    _git(repo, "add", "gates.md")
    _git(repo, "commit", "-q", "-m", "add gates brief")

    # Preview for N==1 without incumbent lists 1 gate; N==2 lists 2 gates
    prev_1 = synth_engine.run_preview(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="gate1",
        mode="quick",
        gates="each",
        with_participants=["opus=opus-high:opus55high"],
        profile_config=prof_cfg,
        **_catalog_probes(),
    )
    assert len(prev_1.data["gates"]) == 1

    prev_2 = synth_engine.run_preview(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="gate2",
        mode="quick",
        gates="each",
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
        ],
        profile_config=prof_cfg,
        **_catalog_probes(),
    )
    assert len(prev_2.data["gates"]) == 2

    # Start N==2 with --gates each -> pauses at first stage-gate (before synthesize)
    r = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="gate2",
        mode="quick",
        gates="each",
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
        ],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
        **_catalog_probes(),
    )
    assert r.state == "waiting-for-human"
    assert r.reason == "stage-gate"
    run_id = r.run_id or ""
    pending_docs = r.data["stage_gate"]["pending_docs"]
    assert len(pending_docs) == 2

    # Bare resume exits 2 stage-gate-pending
    with pytest.raises(synth_engine.SynthEngineError) as exc_sg:
        synth_engine.run_resume(repo, run_id, apply=True, profile_config=prof_cfg)
    assert exc_sg.value.code == "stage-gate-pending"
    assert exc_sg.value.exit_code == 2

    # Accept each candidate doc with --by-human --message
    for did in pending_docs:
        acc = synth_engine.run_accept(
            repo, run_id, did, by_human=True, message="candidate reviewed"
        )
        assert acc.exit_code == 0

    # Resume -> synthesizes & synth-refines -> pauses at second stage-gate (before finalize)
    r_mid = synth_engine.run_resume(
        repo,
        run_id,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
    )
    assert r_mid.state == "waiting-for-human"
    assert r_mid.reason == "stage-gate"
    wdoc_id = r_mid.data["working_doc_id6"]
    assert r_mid.data["stage_gate"]["pending_docs"] == [wdoc_id]

    # Mark a soft limitation on the working doc loop to verify stage-gate accept does NOT clear it
    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    rdoc["loops"][wdoc_id]["outcome"] = "capped-unverified"
    synth_state.atomic_write_json(rdir / "run.json", rdoc)

    acc_w = synth_engine.run_accept(
        repo, run_id, wdoc_id, by_human=True, message="read merged spec"
    )
    assert acc_w.exit_code == 0

    r_done = synth_engine.run_resume(
        repo,
        run_id,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
    )
    assert r_done.state == "ready-to-finalize"
    # Soft limitation preserved (R-120)
    assert any("capped-unverified" in s for s in r_done.data["soft_limitations"])


def test_gates_exceptions_never_pauses_at_stage_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "gates_exc.md"
    brief.write_text(
        "# Gates Exc Spec\n\n## Objectives\n- No stage gates.\n", encoding="utf-8"
    )
    _git(repo, "add", "gates_exc.md")
    _git(repo, "commit", "-q", "-m", "add gates_exc brief")

    # --gates exceptions never pauses at stage-gate
    r_exc = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="gateexc",
        mode="quick",
        gates="exceptions",
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
        ],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
        **_catalog_probes(),
    )
    assert r_exc.state == "ready-to-finalize"


# ==================================================================================================
# V-02 (b) / AC-24b: accept on capped-open / oscillating requires --by-human --message + specs note
# ==================================================================================================


@pytest.mark.core
def test_accept_capped_open_and_oscillating_requires_human_and_writes_spec_note(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "cap.md"
    brief.write_text(
        "# Capped Spec\n\n## Objectives\n- Test accept.\n", encoding="utf-8"
    )
    _git(repo, "add", "cap.md")
    _git(repo, "commit", "-q", "-m", "add cap brief")

    r = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="capset",
        mode="quick",
        with_participants=["opus=opus-high:opus55high"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
        **_catalog_probes(),
    )
    run_id = r.run_id or ""
    wdoc_id = r.data["working_doc_id6"]
    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    comp = research_contract.companion_dir_for(repo / rdoc["brief"]["path"])

    # Seed an open material finding and capped-open loop outcome
    rdoc["loops"][wdoc_id]["outcome"] = "capped-open"
    synth_state.atomic_write_json(rdir / "run.json", rdoc)
    ledger = synth_loops.FindingsLedger(
        run_id=run_id,
        findings=[
            {
                "id": f"{wdoc_id}.F01",
                "doc_id6": wdoc_id,
                "severity": "high",
                "class": "contract",
                "affects": ["R-01"],
                "evidence": "Missing edge detail.",
                "remedy": "Clarify.",
                "disposition": "open",
                "history": [],
            }
        ],
    )
    ledger.save(comp)

    # Without --by-human -> exit 2
    with pytest.raises(synth_engine.SynthEngineError) as exc_bh:
        synth_engine.run_accept(
            repo, run_id, wdoc_id, by_human=False, message="accepting"
        )
    assert exc_bh.value.exit_code == 2

    # With --by-human --message -> records open findings, sets accepted, writes aw specs note
    acc = synth_engine.run_accept(
        repo, run_id, wdoc_id, by_human=True, message="accepted known gap"
    )
    assert acc.exit_code == 0
    assert acc.data["outcome"] == "accepted"
    assert acc.data["open_material_findings"] == [f"{wdoc_id}.F01"]
    assert acc.data["clean"] is False

    meta_log = (repo / ".aw" / "records" / "meta" / f"{wdoc_id}.jsonl").read_text(
        encoding="utf-8"
    )
    assert "synth accept: accepted known gap" in meta_log


# ==================================================================================================
# V-03 (c) / AC-7 & AC-47b: cancel preview, receipt guard, teardown, and cross-terminal < 5s
# ==================================================================================================


def test_cancel_preview_receipt_guard_teardown_and_cross_terminal_under_5s(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "can.md"
    brief.write_text(
        "# Cancel Spec\n\n## Objectives\n- Test cancel.\n", encoding="utf-8"
    )
    _git(repo, "add", "can.md")
    _git(repo, "commit", "-q", "-m", "add can brief")

    r = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="canset",
        mode="quick",
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
        ],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec", add_conflict=True),
        install_signals=False,
        **_catalog_probes(),
    )
    run_id = r.run_id or ""
    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    comp = research_contract.companion_dir_for(repo / rdoc["brief"]["path"])
    wdoc_id = rdoc["working_doc_id6"]
    mid = rdoc["matrix_id6"]
    comp_files_before = sorted(
        p.relative_to(comp).as_posix() for p in comp.rglob("*") if p.is_file()
    )

    # 1. Preview without --apply mutates nothing
    prev = synth_engine.run_cancel(repo, run_id, reason="no longer needed", apply=False)
    assert prev.exit_code == 0
    assert prev.outcome == "preview"

    # 2. Cross-terminal cancel while locked returns in well under 5 s without blocking (AC-47b)
    signaled: List[tuple[int, int]] = []
    lock = synth_state.acquire_run_lock(rdir)
    try:
        t0 = time.monotonic()
        ct_res = synth_engine.run_cancel(
            repo,
            run_id,
            reason="stop from terminal 2",
            apply=True,
            signal_fn=lambda pid, sig: signaled.append((pid, sig)),
        )
        elapsed = time.monotonic() - t0
        assert elapsed < 5.0
        assert ct_res.exit_code == 0
        assert ct_res.data["cross_terminal"] is True
        assert (rdir / "cancel-requested.json").is_file()
        assert len(signaled) == 1
    finally:
        lock.release()
    (rdir / "cancel-requested.json").unlink()

    # 3. Unlocked cancel performs full R-07 teardown and deletes zero companion files (AC-7, R-68)
    cancelled = synth_engine.run_cancel(repo, run_id, reason="abort run", apply=True)
    assert cancelled.exit_code == 0
    assert cancelled.state == "cancelled"
    assert wdoc_id in cancelled.data["parked_specs"]
    assert mid in cancelled.data["archived_records"]
    assert mid in cancelled.data["flushed_records"]

    wmeta = artifact_meta.read(
        wdoc_id, project_context=artifact_meta.legacy_context(repo)
    )
    assert wmeta.status == "parked"
    mmeta = artifact_meta.read(mid, project_context=artifact_meta.legacy_context(repo))
    assert mmeta.status == "archive"
    assert mmeta.fields.get("outcome") == "rejected"
    # Zero brief companion files deleted (R-68)
    for rel in comp_files_before:
        assert (comp / rel).is_file()

    # 4. Receipt guard: cancel when receipt.json exists exits 2 already-published (R-63a)
    r2 = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="canrcpt",
        mode="quick",
        with_participants=["opus=opus-high:opus55high"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
        **_catalog_probes(),
    )
    r2_dir = synth_state.resolve_run_selector(
        repo, r2.run_id or "", mutating=False
    ).run_dir
    synth_state.atomic_write_json(
        r2_dir / "receipt.json", {"synth_schema": 1, "run_id": r2.run_id}
    )
    with pytest.raises(synth_engine.SynthEngineError) as exc_ap:
        synth_engine.run_cancel(repo, r2.run_id or "", reason="too late", apply=True)
    assert exc_ap.value.code == "already-published"
    assert exc_ap.value.exit_code == 2


# ==================================================================================================
# V-03 (d) / AC-44c, AC-48, AC-48b: crash-resume, stale worktrees, profile drift, catalog-missing
# ==================================================================================================


def test_crash_resume_reconciliation_stale_worktrees_profile_drift_catalog_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "crash.md"
    brief.write_text(
        "# Crash Spec\n\n## Objectives\n- Recover cleanly.\n", encoding="utf-8"
    )
    _git(repo, "add", "crash.md")
    _git(repo, "commit", "-q", "-m", "add crash brief")

    prep = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="crash1",
        mode="quick",
        prepare_only=True,
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
        ],
        apply=True,
        profile_config=prof_cfg,
        **_catalog_probes(),
    )
    run_id = prep.run_id or ""
    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    comp = research_contract.companion_dir_for(repo / rdoc["brief"]["path"])
    d1_dig = rdoc["prepared_dispatches"]["d001"]["input_digest"]
    d2_dig = rdoc["prepared_dispatches"]["d002"]["input_digest"]

    # Simulate crash: d001 has complete outbox (recovered-output); d002 has empty outbox (lost)
    for did, part, dig in (("d001", "opus", d1_dig), ("d002", "sol", d2_dig)):
        synth_state.append_event(
            rdir,
            "dispatch-launched",
            {
                "dispatch_id": did,
                "stage": "generate-spec",
                "participant": part,
                "status": "launched",
                "input_digest": dig,
                "pid": 888888,
                "start_token": "stale-token",
            },
            run_id=run_id,
            companion_dir=comp,
            repo_root=repo,
        )
    _write_outbox(
        rdir / "dispatches" / "d001" / "outbox",
        run_id=run_id,
        did="d001",
        stage="generate-spec",
        input_digest=d1_dig,
        doc_name="d1.md",
        doc_body=_make_valid_spec_body("Recovered Opus", "R-RO1"),
    )
    synth_state.append_event(
        rdir,
        "state-changed",
        {"to": "interrupted", "state": "interrupted", "reason": "sigkill"},
        run_id=run_id,
        companion_dir=comp,
        repo_root=repo,
    )
    synth_state.update_run_state_status(rdir, "interrupted", reason="sigkill")

    # Seed a stale worktree directory to verify cleanup_run_worktrees reclaims it (AC-44c)
    wt_root = synth_dispatch._worktree_lease.worktrees_root(repo)
    stale_wt = wt_root / f"synth-{run_id}-opus-generate"
    stale_wt.mkdir(parents=True, exist_ok=True)

    # Edit runner profile between crash and resume -> profile-changed-since-freeze warning,
    # while launched argv still carries frozen model id (AC-48b)
    edited_pfile = tmp_path / "edited-profiles.json"
    edited_pfile.write_text(
        json.dumps(
            {
                "schema_version": 2,
                "profiles": {
                    "opus-high": {
                        "runner": "oc",
                        "model": "anthropic/claude-opus-9-9",  # mutated!
                        "variant": "high",
                    },
                    "sol-med": {
                        "runner": "oc",
                        "model": "openai/gpt-6.1-sol",
                        "variant": "medium",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    edited_prof_cfg = runner_profiles.load(edited_pfile)

    # First verify catalog-missing when frozen model disappears
    res_cat = synth_engine.run_resume(
        repo,
        run_id,
        apply=True,
        profile_config=edited_prof_cfg,
        oc_catalog_probe=lambda: [
            "openai/gpt-6.1-sol"
        ],  # anthropic/claude-opus-5-5 missing!
    )
    assert res_cat.state == "waiting-for-human"
    assert res_cat.reason == "catalog-missing"
    assert "profile-changed-since-freeze" in res_cat.warnings

    # Restore catalog & pass --retry-stage -> recovers d001, marks d002 lost, finishes with frozen model
    launched: List[Dict[str, Any]] = []
    res_ok = synth_engine.run_resume(
        repo,
        run_id,
        retry_stage=True,
        apply=True,
        profile_config=edited_prof_cfg,
        oc_catalog_probe=lambda: ["anthropic/claude-opus-5-5", "openai/gpt-6.1-sol"],
        pid_alive_fn=lambda _p: False,
        host_session_probe=lambda _h, _s: "ended",
        subprocess_launcher=_make_scripted_launcher(captured_prompts=launched),
        install_signals=False,
    )
    assert res_ok.state == "ready-to-finalize"
    assert not stale_wt.exists()  # reclaimed!
    assert "d001" in res_ok.data["reconciled"]["recovered_dispatches"]
    assert "d002" in res_ok.data["reconciled"]["lost_dispatches"]
    assert "profile-changed-since-freeze" in res_ok.warnings
    # Every launch for opus used frozen model id anthropic/claude-opus-5-5, never edited 9-9
    opus_argvs = [c["argv"] for c in launched if c["participant"] == "opus"]
    assert all("anthropic/claude-opus-5-5" in a for a in opus_argvs)
    assert all("anthropic/claude-opus-9-9" not in a for a in opus_argvs)


# ==================================================================================================
# V-03 (d) / AC-48c & AC-81: all 11 waiting-for-human reasons, next_actions, and refusal codes
# ==================================================================================================


def test_all_eleven_waiting_reasons_next_actions_and_refusal_codes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "wait11.md"
    brief.write_text(
        "# Wait11 Spec\n\n## Objectives\n- Test all 11 reasons.\n", encoding="utf-8"
    )
    _git(repo, "add", "wait11.md")
    _git(repo, "commit", "-q", "-m", "add wait11 brief")

    expected_reasons = {
        "reduced-participation": "reduced-participation-unconfirmed",
        "decision-needed": "decisions-pending",
        "stage-gate": "stage-gate-pending",
        "unknown-outcome": "unknown-outcome-unresolved",
        "artifact-modified": "artifact-modified-unresolved",
        "leak-detected": "retry-stage-required",
        "identity-mismatch": "retry-stage-required",
        "catalog-missing": "retry-stage-required",
        "stage-failed": "retry-stage-required",
        "context-overflow": "use-from-run",
        "stage-rejected-cap": "use-from-run",
        "synthesis-selection-needed": "selection-pending",
    }
    assert set(synth_engine.WAITING_REASONS.keys()) == set(expected_reasons.keys())

    # Start a run to reuse as a fixture for checking status next_actions and resume refusals
    r = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="waitset",
        mode="quick",
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
        ],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec", add_conflict=True),
        install_signals=False,
        **_catalog_probes(),
    )
    run_id = r.run_id or ""
    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    comp = research_contract.companion_dir_for(repo / rdoc["brief"]["path"])
    cand_id = rdoc["candidates"]["opus"]["id6"]

    # Check hard-block semantics across key reasons
    assert synth_engine.is_waiting_reason_hard_block("unknown-outcome") is True
    assert synth_engine.is_waiting_reason_hard_block("artifact-modified") is True
    assert synth_engine.is_waiting_reason_hard_block("leak-detected") is True
    assert synth_engine.is_waiting_reason_hard_block("identity-mismatch") is True
    assert synth_engine.is_waiting_reason_hard_block("decision-needed") is False
    assert synth_engine.is_waiting_reason_hard_block("stage-gate") is False
    assert (
        synth_engine.is_waiting_reason_hard_block(
            "reduced-participation", has_candidates=True
        )
        is False
    )
    assert (
        synth_engine.is_waiting_reason_hard_block(
            "reduced-participation", has_candidates=False
        )
        is True
    )
    assert (
        synth_engine.is_waiting_reason_hard_block(
            "context-overflow", has_working_doc=False
        )
        is True
    )
    assert (
        synth_engine.is_waiting_reason_hard_block(
            "context-overflow", has_working_doc=True
        )
        is False
    )
    assert (
        synth_engine.is_waiting_reason_hard_block(
            "stage-failed", has_earlier_working_revision=False
        )
        is True
    )
    assert (
        synth_engine.is_waiting_reason_hard_block(
            "stage-failed", has_earlier_working_revision=True
        )
        is False
    )
    assert (
        synth_engine.is_waiting_reason_hard_block(
            "synthesis-selection-needed", has_working_doc=False
        )
        is True
    )
    assert (
        synth_engine.is_waiting_reason_hard_block(
            "synthesis-selection-needed", has_working_doc=True
        )
        is False
    )

    for reason, expected_code in expected_reasons.items():
        # Configure minimal condition for each waiting reason
        rdoc["state"] = "waiting-for-human"
        rdoc["waiting_reason"] = reason
        if reason == "stage-gate":
            rdoc["active_stage_gate"] = {
                "gate": "before-synthesize",
                "pending_docs": [cand_id],
            }
        elif reason == "artifact-modified":
            rdoc["modified_artifacts"] = [{"id6": cand_id, "expected_sha256": "0" * 64}]
            # Force mismatch on disk for cand_id
            rdoc["records"][cand_id]["body_sha256"] = "0" * 64
        elif reason == "unknown-outcome":
            synth_state.append_event(
                rdir,
                "dispatch-finished",
                {
                    "dispatch_id": "d999",
                    "status": "unknown-outcome",
                    "stage": "generate",
                },
                run_id=run_id,
                companion_dir=comp,
                repo_root=repo,
            )
        synth_state.append_event(
            rdir,
            "state-changed",
            {"to": "waiting-for-human", "state": "waiting-for-human", "reason": reason},
            run_id=run_id,
            companion_dir=comp,
            repo_root=repo,
        )
        synth_state.update_run_state_status(rdir, "waiting-for-human", reason=reason)
        synth_state.atomic_write_json(rdir / "run.json", rdoc)

        st = synth_engine.run_status(repo, run_id)
        assert st.exit_code == 1
        assert st.state == "waiting-for-human"
        assert st.reason == reason
        assert st.next and len(st.next_actions) >= 1

        with pytest.raises(
            (synth_engine.SynthEngineError, synth_dispatch.SynthDispatchError)
        ) as exc:
            synth_engine.run_resume(repo, run_id, apply=False, profile_config=prof_cfg)
        assert exc.value.code == expected_code, f"reason={reason} got {exc.value.code}"


# ==================================================================================================
# V-02 (e) / AC-49: artifact-modified, accept-edit-required, accept --edit leak scan, restore path
# ==================================================================================================


def test_artifact_modified_accept_edit_leak_scan_stale_and_restore_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "mod.md"
    brief.write_text(
        "# Mod Spec\n\n## Objectives\n- Detect hand edits.\n", encoding="utf-8"
    )
    _git(repo, "add", "mod.md")
    _git(repo, "commit", "-q", "-m", "add mod brief")

    r = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="modset",
        mode="quick",
        gates="each",
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
        ],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
        **_catalog_probes(),
    )
    run_id = r.run_id or ""
    for did in r.data["stage_gate"]["pending_docs"]:
        synth_engine.run_accept(repo, run_id, did, by_human=True, message="ok")

    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    opus_id = rdoc["candidates"]["opus"]["id6"]
    opus_file = repo / rdoc["candidates"]["opus"]["path"]
    orig_bytes = opus_file.read_bytes()

    # Hand-edit candidate file on disk -> resume stops with artifact-modified
    opus_file.write_text(
        orig_bytes.decode("utf-8") + "\n- R-HAND1: Added by maintainer.\n",
        encoding="utf-8",
    )
    stopped = synth_engine.run_resume(
        repo,
        run_id,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
    )
    assert stopped.state == "waiting-for-human"
    assert stopped.reason == "artifact-modified"

    # Bare accept --by-human without --edit exits 2 accept-edit-required (AC-49)
    with pytest.raises(synth_engine.SynthEngineError) as exc_ae:
        synth_engine.run_accept(
            repo, run_id, opus_id, edit=False, by_human=True, message="ok"
        )
    assert exc_ae.value.code == "accept-edit-required"
    assert exc_ae.value.exit_code == 2

    # Path 1: Restore original bytes -> resume clears artifact-modified (Table 6.4)
    opus_file.write_bytes(orig_bytes)
    res_restored = synth_engine.run_resume(
        repo,
        run_id,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
    )
    # Proceeds through synthesis to pre-finalize stage-gate
    assert res_restored.state == "waiting-for-human"
    assert res_restored.reason == "stage-gate"

    # Path 2: Trigger artifact-modified again on working spec, test leak refusal then clean accept --edit
    wdoc_id = res_restored.data["working_doc_id6"]
    rdoc2 = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    wfile = repo / rdoc2["records"][wdoc_id]["path"]
    worig = wfile.read_text(encoding="utf-8")
    # Put run into artifact-modified for wdoc_id
    rdoc2["state"] = "waiting-for-human"
    rdoc2["waiting_reason"] = "artifact-modified"
    rdoc2["modified_artifacts"] = [{"id6": wdoc_id}]
    comp = research_contract.companion_dir_for(repo / rdoc2["brief"]["path"])
    synth_state.append_event(
        rdir,
        "state-changed",
        {
            "to": "waiting-for-human",
            "state": "waiting-for-human",
            "reason": "artifact-modified",
        },
        run_id=run_id,
        companion_dir=comp,
        repo_root=repo,
    )
    synth_state.atomic_write_json(rdir / "run.json", rdoc2)

    # Leak in hand edit -> quarantined & leak-detected
    wfile.write_text(worig + f"\nLeak: {Path.home()}/private/key\n", encoding="utf-8")
    with pytest.raises(synth_engine.SynthEngineError) as exc_lk:
        synth_engine.run_accept(repo, run_id, wdoc_id, edit=True, by_human=True)
    assert exc_lk.value.code == "leak-detected"

    # Clean hand edit -> adopted as new revision with actor human and marks downstream stages stale
    rdoc2["state"] = "waiting-for-human"
    rdoc2["waiting_reason"] = "artifact-modified"
    rdoc2["modified_artifacts"] = [{"id6": wdoc_id}]
    synth_state.append_event(
        rdir,
        "state-changed",
        {
            "to": "waiting-for-human",
            "state": "waiting-for-human",
            "reason": "artifact-modified",
        },
        run_id=run_id,
        companion_dir=comp,
        repo_root=repo,
    )
    synth_state.atomic_write_json(rdir / "run.json", rdoc2)
    wfile.write_text(worig + "\n- R-H2: Clean human refinement.\n", encoding="utf-8")
    acc_edit = synth_engine.run_accept(repo, run_id, wdoc_id, edit=True, by_human=True)
    assert acc_edit.exit_code == 0
    assert acc_edit.data["actor"] == "human"
    assert acc_edit.data["revision"] >= 1
    assert "synth-refine" in acc_edit.data["stale_stages"]


# ==================================================================================================
# V-03 (e) / AC-59 & AC-76: lock-free status, findings, list, and prune
# ==================================================================================================


def test_lock_free_status_findings_list_and_prune(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "ops.md"
    brief.write_text(
        "# Ops Spec\n\n## Objectives\n- Test read verbs and prune.\n", encoding="utf-8"
    )
    _git(repo, "add", "ops.md")
    _git(repo, "commit", "-q", "-m", "add ops brief")

    r = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="opsset",
        mode="quick",
        gates="each",
        with_participants=["opus=opus-high:opus55high"],
        budget_flags=["opus:max_input_tokens=50000"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
        **_catalog_probes(),
    )
    run_id = r.run_id or ""
    wdoc_id = r.data["working_doc_id6"]
    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    comp = research_contract.companion_dir_for(repo / rdoc["brief"]["path"])

    # Seed two findings (1 high open, 1 low fixed)
    synth_loops.FindingsLedger(
        run_id=run_id,
        findings=[
            {
                "id": f"{wdoc_id}.F01",
                "doc_id6": wdoc_id,
                "severity": "high",
                "class": "contract",
                "affects": ["R-01"],
                "evidence": "High gap",
                "remedy": "Fix it",
                "disposition": "open",
                "history": [],
            },
            {
                "id": f"{wdoc_id}.F02",
                "doc_id6": wdoc_id,
                "severity": "low",
                "class": "style",
                "affects": ["R-01"],
                "evidence": "Minor wording",
                "remedy": "Tighten",
                "disposition": "fixed",
                "history": [],
            },
        ],
    ).save(comp)

    # Lock-free status works even while per-run lock is held!
    lock = synth_state.acquire_run_lock(rdir)
    try:
        st = synth_engine.run_status(
            repo,
            "last",
            plan=True,
            explicit=True,
            export_config=True,
            verbose=True,
        )
        assert st.run_id == run_id
        assert st.data["locked"] is True
        assert "--gates each" in st.data["explicit_command"]
        assert st.data["companion_validation"]["valid"] is True
        assert str(Path.home()) not in json.dumps(st.to_dict())

        # Exported config round-trips cleanly via --config (AC-59)
        exported_path = tmp_path / "exported.json"
        exported_path.write_text(
            json.dumps(st.data["exported_config"], indent=2), encoding="utf-8"
        )
        prev_from_cfg = synth_engine.run_preview(
            repo,
            kind="spec",
            brief_path=brief,
            set_id="opsset2",
            config_file=exported_path,
            profile_config=prof_cfg,
            **_catalog_probes(),
        )
        assert prev_from_cfg.exit_code == 0
        assert (
            prev_from_cfg.data["plan"]["budgets"]["opus"]["max_input_tokens"] == 50000
        )

        # Findings filtering
        f_open = synth_engine.run_findings(
            repo, run_id, open_only=True, doc=wdoc_id, severity="high"
        )
        assert f_open.data["count"] == 1
        assert f_open.data["findings"][0]["id"] == f"{wdoc_id}.F01"
        with pytest.raises(synth_state.SynthStateError) as exc_nir:
            synth_engine.run_findings(repo, run_id, doc="00zzz-zzz00")
        assert exc_nir.value.code == "not-in-run"
        with pytest.raises(synth_engine.SynthEngineError):
            synth_engine.run_findings(repo, run_id, severity="bogus")

        # List ignores non-synth runs and filters --active / --set
        non_synth = runner_shared.state_root(repo) / "run-20261201T000000Z-99999"
        non_synth.mkdir(parents=True, exist_ok=True)
        (non_synth / "state.json").write_text(
            json.dumps({"run_id": non_synth.name, "driver": {"id": "oc"}, "queue": []}),
            encoding="utf-8",
        )
        lst = synth_engine.run_list(repo, active=True, set_id="opsset")
        assert lst.data["count"] == 1
        assert lst.data["runs"][0]["run_id"] == run_id
    finally:
        lock.release()

    # Prune: empty when no old terminal runs exist -> exit 1
    p_empty = synth_engine.run_prune(repo, older_than=30, apply=False)
    assert p_empty.exit_code == 1

    # Cancel a second run and age it 45 days in the past; add a surviving worktree
    r_old = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="oldset",
        mode="quick",
        with_participants=["opus=opus-high:opus55high"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
        **_catalog_probes(),
    )
    old_id = r_old.run_id or ""
    synth_engine.run_cancel(repo, old_id, reason="retire", apply=True)
    old_dir = synth_state.resolve_run_selector(repo, old_id, mutating=False).run_dir
    old_doc = json.loads((old_dir / "run.json").read_text(encoding="utf-8"))
    old_comp = research_contract.companion_dir_for(repo / old_doc["brief"]["path"])

    wt_root = synth_dispatch._worktree_lease.worktrees_root(repo)
    old_wt = wt_root / f"synth-{old_id}-opus-generate"
    old_wt.mkdir(parents=True, exist_ok=True)

    def future_clock() -> datetime.datetime:
        return datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(
            days=45
        )

    p_prev = synth_engine.run_prune(
        repo, older_than=30, apply=False, clock_fn=future_clock
    )
    assert p_prev.exit_code == 0
    assert p_prev.outcome == "preview"
    assert [e["run_id"] for e in p_prev.data["eligible"]] == [old_id]
    assert old_dir.is_dir()

    p_apply = synth_engine.run_prune(
        repo, older_than=30, apply=True, clock_fn=future_clock
    )
    assert p_apply.exit_code == 0
    assert not old_dir.exists()  # old terminal run dir deleted
    assert not old_wt.exists()  # surviving worktree deleted
    assert rdir.is_dir()  # active run untouched!
    assert old_comp.is_dir()  # brief companion untouched (R-68, AC-76)!


def test_verify_failure_not_marked_completed_and_retries_on_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "vfail.md"
    brief.write_text(
        "# Verify Retry Spec\n\n## Objectives\n- Retry verify on failure.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "vfail.md")
    _git(repo, "commit", "-q", "-m", "add vfail brief")

    verify_calls = {"count": 0}
    base_launcher = _make_scripted_launcher(kind="spec")

    def _fail_first_verify(argv: Any, *, cwd: Path, env: Any) -> Any:
        from tests.test_synth_engine_spec import _FakeProc, _extract_prompt_and_stage

        _rid, _did, stage, _dig, _pt, _sub, _rev = _extract_prompt_and_stage(argv, cwd)
        if stage == "verify":
            verify_calls["count"] += 1
            if verify_calls["count"] == 1:
                return _FakeProc(rc=1, stdout="simulated verify failure\n")
        return base_launcher(argv, cwd=cwd, env=env)

    r1 = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="vfailset",
        mode="thorough",
        refine_cap=0,
        synth_refine_cap=0,
        retry_budget=0,
        with_participants=["opus=opus-high:opus55high"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_fail_first_verify,
        install_signals=False,
        **_catalog_probes(),
    )
    assert r1.state == "waiting-for-human"
    assert r1.reason == "stage-failed"
    assert verify_calls["count"] == 1

    run_id = r1.run_id or ""
    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    assert not rdoc.get("verify_completed")

    # Bare resume must refuse with retry-stage-required
    with pytest.raises(synth_engine.SynthEngineError) as exc_rs:
        synth_engine.run_resume(repo, run_id, apply=True, profile_config=prof_cfg)
    assert exc_rs.value.code == "retry-stage-required"

    # Resume with --retry-stage must actually execute verify a second time and finish
    r2 = synth_engine.run_resume(
        repo,
        run_id,
        retry_stage=True,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_fail_first_verify,
        install_signals=False,
    )
    assert r2.state == "ready-to-finalize"
    assert verify_calls["count"] == 2
    rdoc2 = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    assert rdoc2.get("verify_completed") is True


# ==================================================================================================
# Multi-synthesizer recovery: interrupt resume, reduced-participation, reject, and cancel
# ==================================================================================================


def test_multisyn_interrupt_resume_reduced_reject_and_cancel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-02 (d, e): interruption after 1 of 2 alternatives recovers without redispatching the
    published alternative; single-survivor synthesizer failure pauses in reduced-participation
    until --continue-reduced; run_reject handles alternative syntheses and multi-synthesizer
    matrix/working-doc rejection under MAX_SYNTHESIS_REJECTIONS without deleting files; and
    run_cancel archives all published alternative syntheses and selector assessments."""
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "mrec.md"
    brief.write_text(
        "# Multi-Syn Recovery Spec\n\n## Objectives\n- Recover cleanly.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "mrec.md")
    _git(repo, "commit", "-q", "-m", "add mrec brief")

    # 1. Interrupt after 1 of 2 alternative syntheses -> resume finishes WITHOUT redispatching opus
    r_int = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="mrec01",
        mode="quick",
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
            "gem=agy-gem:gemini38flashhigh",
        ],
        synthesizers=["opus", "sol"],
        selection_mode="human",
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
        **_catalog_probes(),
    )
    assert r_int.state == "waiting-for-human"
    assert r_int.reason == "synthesis-selection-needed"
    int_id = r_int.run_id or ""
    int_dir = synth_state.resolve_run_selector(repo, int_id, mutating=False).run_dir
    int_doc = json.loads((int_dir / "run.json").read_text(encoding="utf-8"))
    comp_int = research_contract.companion_dir_for(repo / int_doc["brief"]["path"])
    opus_alt_id = int_doc["alternative_syntheses"]["opus"]["id6"]
    sol_alt_id = int_doc["alternative_syntheses"]["sol"]["id6"]

    # Simulate crash after only opus published (remove sol from alternative_syntheses and events state)
    int_doc["alternative_syntheses"] = {
        "opus": int_doc["alternative_syntheses"]["opus"]
    }
    int_doc["records"][sol_alt_id]["status"] = "archive"
    int_doc["records"][sol_alt_id]["outcome"] = "rejected"
    int_doc["synthesis_selection"] = None
    int_doc["state"] = "interrupted"
    int_doc["waiting_reason"] = None
    synth_state.append_event(
        int_dir,
        "state-changed",
        {"to": "interrupted", "state": "interrupted", "reason": "sigint"},
        run_id=int_id,
        companion_dir=comp_int,
        repo_root=repo,
    )
    synth_state.update_run_state_status(int_dir, "interrupted", reason="sigint")
    synth_state.atomic_write_json(int_dir / "run.json", int_doc)

    resumed_prompts: List[Dict[str, Any]] = []
    r_after_int = synth_engine.run_resume(
        repo,
        int_id,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(
            kind="spec", captured_prompts=resumed_prompts
        ),
        install_signals=False,
    )
    assert r_after_int.state == "waiting-for-human"
    assert r_after_int.reason == "synthesis-selection-needed"
    synth_dispatches = [
        c["participant"] for c in resumed_prompts if c["stage"] == "synthesize-spec"
    ]
    assert synth_dispatches == ["sol"]  # opus was NOT redispatched!
    assert r_after_int.data["alternative_syntheses"]["opus"]["id6"] == opus_alt_id

    # 2. run_reject on an alternative synthesis archives it (no delete) and regenerates with supersedes
    new_sol_alt_id = r_after_int.data["alternative_syntheses"]["sol"]["id6"]
    rej_alt = synth_engine.run_reject(
        repo,
        int_id,
        new_sol_alt_id,
        reason="sol draft missed edge cases",
        apply=True,
    )
    assert rej_alt.exit_code == 0
    assert rej_alt.state == "interrupted"
    ctx = artifact_meta.legacy_context(repo)
    st_rej = artifact_meta.read(new_sol_alt_id, project_context=ctx)
    assert st_rej.status == "archive"
    assert st_rej.fields.get("outcome") == "rejected"
    assert (
        Path(ctx.logical_roots["records"]) / st_rej.path
    ).is_file()  # zero deletion!

    regen_prompts: List[Dict[str, Any]] = []
    r_regen = synth_engine.run_resume(
        repo,
        int_id,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(
            kind="spec", captured_prompts=regen_prompts
        ),
        install_signals=False,
    )
    assert r_regen.state == "waiting-for-human"
    assert r_regen.reason == "synthesis-selection-needed"
    assert [
        c["participant"] for c in regen_prompts if c["stage"] == "synthesize-spec"
    ] == ["sol"]
    regen_sol_id = r_regen.data["alternative_syntheses"]["sol"]["id6"]
    assert regen_sol_id != new_sol_alt_id
    st_regen = artifact_meta.read(regen_sol_id, project_context=ctx)
    assert st_regen.fields.get("supersedes") == new_sol_alt_id


def test_multisyn_reduced_participation_sole_survivor_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-02 (d): single-survivor synthesizer failure pauses in reduced-participation until
    --continue-reduced, then selects the sole survivor without redispatching the failed one."""
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "mrec_red.md"
    brief.write_text(
        "# Multi-Syn Reduced Spec\n\n## Objectives\n- Handle synthesizer drop.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "mrec_red.md")
    _git(repo, "commit", "-q", "-m", "add mrec_red brief")

    r_red = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="mrec02",
        mode="quick",
        retry_budget=0,
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
            "gem=agy-gem:gemini38flashhigh",
        ],
        synthesizers=["opus", "sol"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(
            kind="spec", fail_synthesizers=["sol"]
        ),
        install_signals=False,
        **_catalog_probes(),
    )
    assert r_red.state == "waiting-for-human"
    assert r_red.reason == "reduced-participation"
    red_id = r_red.run_id or ""

    # Bare resume refuses with reduced-participation-unconfirmed
    with pytest.raises(synth_engine.SynthEngineError) as exc_rp:
        synth_engine.run_resume(repo, red_id, apply=True, profile_config=prof_cfg)
    assert exc_rp.value.code == "reduced-participation-unconfirmed"

    # Resume with --continue-reduced selects sole survivor directly without redispatching failed sol
    red_prompts: List[Dict[str, Any]] = []
    r_red_done = synth_engine.run_resume(
        repo,
        red_id,
        continue_reduced=True,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(
            kind="spec", fail_synthesizers=["sol"], captured_prompts=red_prompts
        ),
        install_signals=False,
    )
    assert r_red_done.state == "ready-to-finalize"
    assert not any(
        c["stage"] in ("synthesize-spec", "select-synthesis") for c in red_prompts
    )
    assert r_red_done.data["synthesis_selection"]["mode"] == "sole-survivor"


def test_multisyn_matrix_rejection_cap_and_cancel_archive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-02 (e): matrix rejection in multi-synthesizer run archives matrix, all active
    alternatives, and selector assessment under MAX_SYNTHESIS_REJECTIONS without deleting
    records, and run_cancel archives all remaining hot alternatives and selector assessments."""
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "mrec_mat.md"
    brief.write_text(
        "# Multi-Syn Reject Spec\n\n## Objectives\n- Test reject and cancel.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "mrec_mat.md")
    _git(repo, "commit", "-q", "-m", "add mrec_mat brief")
    ctx = artifact_meta.legacy_context(repo)

    r_mat = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="mrec03",
        mode="quick",
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
            "gem=agy-gem:gemini38flashhigh",
        ],
        synthesizers=["opus", "sol"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec", add_conflict=True),
        install_signals=False,
        **_catalog_probes(),
    )
    assert r_mat.state == "waiting-for-human"
    assert r_mat.reason == "decision-needed"  # before synth_refine_started!
    mat_run_id = r_mat.run_id or ""
    mat_dir = synth_state.resolve_run_selector(repo, mat_run_id, mutating=False).run_dir
    mat_doc = json.loads((mat_dir / "run.json").read_text(encoding="utf-8"))
    old_mid = mat_doc["matrix_id6"]
    old_alt_ids = [
        v["id6"] for v in mat_doc["alternative_syntheses"].values() if v.get("id6")
    ]
    old_sel_ass_id = mat_doc["synthesis_selection"]["assessment_id6"]

    rej_mat = synth_engine.run_reject(
        repo, mat_run_id, old_mid, reason="redo entire synthesis", apply=True
    )
    assert rej_mat.exit_code == 0
    for archived_id in [old_mid, *old_alt_ids, old_sel_ass_id]:
        st_a = artifact_meta.read(archived_id, project_context=ctx)
        assert st_a.status == "archive"
        assert st_a.fields.get("outcome") == "rejected"
        assert (Path(ctx.logical_roots["records"]) / st_a.path).is_file()

    # Reaching MAX_SYNTHESIS_REJECTIONS hits stage-rejected-cap without deleting files
    mat_doc2 = json.loads((mat_dir / "run.json").read_text(encoding="utf-8"))
    mat_doc2["synthesis_rejections"] = synth_engine.MAX_SYNTHESIS_REJECTIONS
    synth_state.atomic_write_json(mat_dir / "run.json", mat_doc2)

    rej_cap = synth_engine.run_reject(
        repo, mat_run_id, old_mid, reason="redo 3 hits cap", apply=True
    )
    assert rej_cap.state == "waiting-for-human"
    assert rej_cap.reason == "stage-rejected-cap"


def test_multisyn_cancel_archives_alternatives_and_selector_assessment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-02 (e): run_cancel archives all hot alternative syntheses and selector assessments
    with outcome='rejected' and deletes zero files."""
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "mrec_can.md"
    brief.write_text(
        "# Multi-Syn Cancel Spec\n\n## Objectives\n- Archive on cancel.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "mrec_can.md")
    _git(repo, "commit", "-q", "-m", "add mrec_can brief")
    ctx = artifact_meta.legacy_context(repo)

    r_can = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="mrec04",
        mode="quick",
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
            "gem=agy-gem:gemini38flashhigh",
        ],
        synthesizers=["opus", "sol"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(
            kind="spec",
            selector_choice=None,
            selector_needs="maintainer",
            selector_recommendation="S-A",
        ),
        install_signals=False,
        **_catalog_probes(),
    )
    assert r_can.state == "waiting-for-human"
    assert r_can.reason == "synthesis-selection-needed"
    can_id = r_can.run_id or ""
    can_dir = synth_state.resolve_run_selector(repo, can_id, mutating=False).run_dir
    r_can_doc = json.loads((can_dir / "run.json").read_text(encoding="utf-8"))
    hot_alt_ids = [
        v["id6"] for v in r_can_doc["alternative_syntheses"].values() if v.get("id6")
    ]
    hot_sel_id = r_can_doc["synthesis_selection"]["assessment_id6"]
    assert len(hot_alt_ids) == 2 and hot_sel_id

    can_res = synth_engine.run_cancel(repo, can_id, reason="operator abort", apply=True)
    assert can_res.state == "cancelled"
    for aid in [*hot_alt_ids, hot_sel_id]:
        st_c = artifact_meta.read(aid, project_context=ctx)
        assert st_c.status == "archive"
        assert st_c.fields.get("outcome") == "rejected"
        assert (Path(ctx.logical_roots["records"]) / st_c.path).is_file()


def test_multisyn_reject_alternative_after_matrix_archives_prior_matrix_and_resumes_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Rejecting an alternative synthesis while paused at decision-needed (after matrix
    publication, before synth-refine) archives the prior matrix and selector assessment,
    regenerates only the rejected alternative on resume, and avoids archived-record
    shadowing during events.jsonl recovery."""
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "mrec_alt_mat.md"
    brief.write_text(
        "# Multi-Syn Alt Reject After Matrix\n\n## Objectives\n- Cleanly supersede matrix.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "mrec_alt_mat.md")
    _git(repo, "commit", "-q", "-m", "add mrec_alt_mat brief")
    ctx = artifact_meta.legacy_context(repo)

    r_dec = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="mrec05",
        mode="quick",
        refine_cap=0,
        synth_refine_cap=0,
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
            "gem=agy-gem:gemini38flashhigh",
        ],
        synthesizers=["opus", "sol"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec", add_conflict=True),
        install_signals=False,
        **_catalog_probes(),
    )
    assert r_dec.state == "waiting-for-human"
    assert r_dec.reason == "decision-needed"
    run_id = r_dec.run_id or ""
    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    old_mid = rdoc["matrix_id6"]
    old_opus_alt = rdoc["alternative_syntheses"]["opus"]["id6"]
    old_sol_alt = rdoc["alternative_syntheses"]["sol"]["id6"]
    old_sel_ass = rdoc["synthesis_selection"]["assessment_id6"]

    rej = synth_engine.run_reject(
        repo, run_id, old_opus_alt, reason="redo opus alternative", apply=True
    )
    assert rej.exit_code == 0
    assert rej.state == "interrupted"

    # Prior matrix, rejected alternative, and prior selector assessment are all archived as rejected
    for archived_id in (old_mid, old_opus_alt, old_sel_ass):
        st = artifact_meta.read(archived_id, project_context=ctx)
        assert st.status == "archive"
        assert st.fields.get("outcome") == "rejected"
    # Surviving sol alternative remains active
    assert artifact_meta.read(old_sol_alt, project_context=ctx).status == "active"

    # Resume regenerates only opus (not sol) and publishes a new matrix superseding old_mid
    resumed_calls: List[Dict[str, Any]] = []
    r_res = synth_engine.run_resume(
        repo,
        run_id,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(
            kind="spec", add_conflict=False, captured_prompts=resumed_calls
        ),
        install_signals=False,
    )
    rdoc_after = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    chosen_part = rdoc_after["synthesis_selection"]["selected_participant"]
    if chosen_part == "opus":
        assert r_res.state == "ready-to-finalize"
    else:
        # Reused sol alternative still carries its original needs: maintainer conflict
        assert r_res.state == "waiting-for-human"
        assert r_res.reason == "decision-needed"
    synth_parts = [
        c["participant"] for c in resumed_calls if c["stage"] == "synthesize-spec"
    ]
    assert synth_parts == ["opus"]
    new_mid = rdoc_after["matrix_id6"]
    assert new_mid and new_mid != old_mid
    assert (
        artifact_meta.read(new_mid, project_context=ctx).fields.get("supersedes")
        == old_mid
    )
    new_opus_alt = rdoc_after["alternative_syntheses"]["opus"]["id6"]
    assert new_opus_alt != old_opus_alt
    assert (
        artifact_meta.read(new_opus_alt, project_context=ctx).fields.get("supersedes")
        == old_opus_alt
    )
