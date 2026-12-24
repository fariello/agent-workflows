"""Behavioral tests for agent_workflows.synth_loops and agent_workflows.synth_synthesis.

Covers IPD 32fir-xak20 (Order 08 of Set awsynth) and specification 37jip-mej96 requirements
R-15, R-29, R-29a, R-30, R-31, R-34, R-35, R-36, R-37, R-37a, R-40, R-41, R-42, R-43, R-46,
R-47, R-48, R-52, R-53, R-54, R-56, R-93 (cross-check), and R-131.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import pytest

from agent_workflows import (
    artifact_meta,
    meta_cli,
    runner_shared,
    specs,
    synth_budget,
    synth_dispatch,
    synth_freeze,
    synth_loops,
    synth_outcome,
    synth_state,
    synth_synthesis,
)
from tests import support

_SOL_VOCAB = "gpt61solmedium"


# ==================================================================================================
# Helpers: migrated git repo, companion scaffold, and scripted ACE subprocess double
# ==================================================================================================


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
        env=support.clean_git_env(),
    )
    assert res.returncode == 0, f"git {' '.join(args)} failed: {res.stderr}"
    return res.stdout.strip()


_TEMPLATE_REPO_CACHE: Dict[str, Tuple[Path, str]] = {}


def _get_template_repo() -> Tuple[Path, str]:
    cached = _TEMPLATE_REPO_CACHE.get("default")
    if cached is not None and (cached[0] / ".git").is_dir():
        return cached
    base = Path(tempfile.mkdtemp(prefix="aw-synth-loops-tpl-"))
    support.register_process_tempdir(base, reset=_TEMPLATE_REPO_CACHE.clear)
    repo = support.clone_template_git_repo(
        base / "repo", with_commit=False, branch="main"
    )
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"metadata_schema": 2, "findings_gate_threshold": "high"}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "specs" / "draft").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "research" / "active").mkdir(
        parents=True, exist_ok=True
    )
    (repo / "README.md").write_text("# Demo synth repo\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "initial commit")
    commit = _git(repo, "rev-parse", "HEAD")
    _TEMPLATE_REPO_CACHE["default"] = (repo, commit)
    return repo, commit


def _init_migrated_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    use_real_git_worktree: bool = False,
) -> Tuple[Path, str]:
    """Create a real git repository with metadata_schema: 2 and synth companion support."""
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    tpl_repo, commit = _get_template_repo()
    repo = tmp_path / "repo"
    shutil.copytree(
        tpl_repo,
        repo,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
    )
    if not use_real_git_worktree:
        wt_base = tmp_path / "fast-wt"
        wt_base.mkdir(parents=True, exist_ok=True)

        def _fast_ensure_wt(
            _repo_root: Path, *, run_id: str, label: str, stage: str, source_commit: str
        ) -> Path:
            wt = wt_base / f"synth-{run_id}-{label}-{stage}"
            wt.mkdir(parents=True, exist_ok=True)
            return wt

        def _fast_remove_wt(
            _repo_root: Path, worktree_path: Path, *, prune: bool = True
        ) -> bool:
            if Path(worktree_path).exists():
                shutil.rmtree(worktree_path, ignore_errors=True)
                return True
            return False

        def _fast_check_wt_mods(
            _worktree_path: Path, *, dispatch_id: Optional[str] = None
        ) -> Tuple[bool, List[str]]:
            return False, []

        monkeypatch.setattr(synth_dispatch, "ensure_dispatch_worktree", _fast_ensure_wt)
        monkeypatch.setattr(synth_dispatch, "remove_dispatch_worktree", _fast_remove_wt)
        monkeypatch.setattr(
            synth_dispatch, "check_worktree_modifications", _fast_check_wt_mods
        )
        # Avoid spawning external `opencode export` binary on scripted doubles
        monkeypatch.setattr(
            synth_dispatch,
            "observe_dispatch_identity",
            lambda runner, **_kw: synth_dispatch.IdentityObservation(
                identity_class="confirmed" if runner == "oc" else "echoed",
                observed={"model": _kw.get("requested_model")},
                session_id=None,
            ),
        )
    return repo, commit


def _bootstrap_companion(
    companion_dir: Path,
    *,
    run_id: str,
    set_id: str,
    kind: str,
    commit: str,
    obligations: Sequence[synth_freeze.BriefObligation],
) -> None:
    """Write minimal valid run.json, packet.json, and obligations.json so validate_companion_files runs."""
    companion_dir.mkdir(parents=True, exist_ok=True)
    synth_state.atomic_write_json(
        companion_dir / "run.json",
        {
            "synth_schema": 1,
            "run_id": run_id,
            "state": "running",
            "kind": kind,
            "set_id": set_id,
            "slug": set_id,
            "date": "20261222",
            "as_of": "2026-12-22",
            "created_at": "2026-12-22T00:00:00Z",
            "source_commit": commit,
            "request_digest": "sha256:" + "0" * 64,
            "config_digest": "sha256:" + "1" * 64,
            "engine_version": "1",
            "brief": {
                "id6": "br0001",
                "path": "research/active/brief.md",
                "sha256": "2" * 64,
                "bytes": 64,
            },
            "resolved_config": {"mode": "thorough"},
        },
    )
    synth_state.atomic_write_json(
        companion_dir / "packet.json",
        {
            "synth_schema": 1,
            "source_commit": commit,
            "source_scope": [],
            "repo_files": [],
            "external_sources": [],
        },
    )
    synth_state.atomic_write_json(
        companion_dir / "obligations.json",
        {
            "synth_schema": 1,
            "kind": kind,
            "warnings": [],
            "obligations": [o.to_dict() for o in obligations],
        },
    )


def _make_participant(
    label: str,
    *,
    runner: str = "oc",
    model_id: str = "anthropic/claude-opus-4-6",
    model_token: str = "opus55high",
    variant: Optional[str] = "high",
    budget: Optional[synth_budget.ParticipantBudget] = None,
) -> synth_loops.ParticipantHandle:
    return synth_loops.ParticipantHandle(
        label=label,
        runner=runner,
        model_id=model_id,
        model_token=model_token,
        profile=f"prof-{label}",
        variant=variant,
        budget=budget,
    )


def _extract_prompt_metadata(prompt_text: str) -> Dict[str, Any]:
    """Parse run, dispatch, stage, input_digest, outbox_path, subject, subject_revision from rendered prompt."""
    import re

    out: Dict[str, Any] = {}
    for key in ("run", "dispatch", "stage", "input_digest", "subject"):
        m = re.search(rf'"{key}"\s*:\s*"([^"]*)"', prompt_text)
        if m:
            out[key] = m.group(1)
    m_rev = re.search(r'"subject_revision"\s*:\s*(\d+)', prompt_text)
    out["subject_revision"] = int(m_rev.group(1)) if m_rev else 0
    m_outbox = re.search(r"(\.aw/state/lane-submissions/[A-Za-z0-9_-]+/)", prompt_text)
    out["outbox_rel"] = m_outbox.group(1) if m_outbox else ""
    return out


class _ScriptedPopen:
    """Lightweight Popen double simulating an ACE process writing real files into the worktree outbox."""

    def __init__(
        self,
        *,
        stdout_bytes: bytes = b"",
        stderr_bytes: bytes = b"",
        returncode: int = 0,
        pid: int = 424242,
    ) -> None:
        self.stdout = io.BytesIO(stdout_bytes)
        self.stderr = io.BytesIO(stderr_bytes)
        self.returncode: Optional[int] = returncode
        self.pid = pid
        self._terminated = False

    def poll(self) -> Optional[int]:
        return self.returncode

    def wait(self, timeout: Optional[float] = None) -> int:
        assert self.returncode is not None
        return self.returncode

    def send_signal(self, sig: int) -> None:
        self._terminated = True
        self.returncode = -int(sig)

    def terminate(self) -> None:
        self._terminated = True
        self.returncode = -15

    def kill(self) -> None:
        self._terminated = True
        self.returncode = -9


def _write_outbox_response(
    outbox_dir: Path,
    *,
    meta: Mapping[str, Any],
    stage: str,
    doc_filename: Optional[str] = None,
    doc_body: Optional[str] = None,
    findings: Optional[List[Dict[str, Any]]] = None,
    dispositions: Optional[List[Dict[str, Any]]] = None,
    coverage: Optional[Dict[str, Any]] = None,
    matrix: Optional[List[Dict[str, Any]]] = None,
    conflicts: Optional[List[Dict[str, Any]]] = None,
    citation_verdicts: Optional[Dict[str, str]] = None,
    append_end_marker: bool = True,
) -> None:
    outbox_dir.mkdir(parents=True, exist_ok=True)
    docs_list: List[Dict[str, Any]] = []
    if doc_filename is not None and doc_body is not None:
        raw_text = doc_body.rstrip("\n") + "\n"
        if append_end_marker and "<!-- synth:end -->" not in raw_text:
            raw_text += "\n<!-- synth:end -->\n"
        raw_bytes = raw_text.encode("utf-8")
        (outbox_dir / doc_filename).write_bytes(raw_bytes)
        docs_list.append(
            {
                "path": doc_filename,
                "bytes": len(raw_bytes),
                "sha256": hashlib.sha256(raw_bytes).hexdigest(),
            }
        )

    outcome: Dict[str, Any] = {
        "synth_outcome": 1,
        "run": meta["run"],
        "dispatch": meta["dispatch"],
        "stage": stage,
        "input_digest": meta["input_digest"],
        "subject": meta.get("subject"),
        "subject_revision": meta.get("subject_revision", 0),
        "documents": docs_list,
        "findings": findings if findings is not None else [],
        "dispositions": dispositions if dispositions is not None else [],
        "coverage": coverage,
        "matrix": matrix,
        "conflicts": conflicts,
        "claims": None,
        "sources": None,
        "quality_objectives": None,
        "citation_verdicts": citation_verdicts,
        "notes": "scripted double",
    }
    (outbox_dir / "outcome.json").write_text(
        json.dumps(outcome, indent=2) + "\n", encoding="utf-8"
    )


def _make_scripted_launcher(
    handler: Callable[[Dict[str, Any], Path, Sequence[str], int], Tuple[int, str]],
) -> Tuple[synth_dispatch.ProcessLauncher, List[Dict[str, Any]]]:
    """Build a ProcessLauncher double that records every invocation and delegates outbox creation."""
    calls: List[Dict[str, Any]] = []

    def _launcher(
        argv: Sequence[str],
        *,
        cwd: Path,
        env: Mapping[str, str],
    ) -> Any:
        call_idx = len(calls) + 1
        # Locate prompt text from --file (oc) or -p (agy)
        prompt_text = ""
        argv_list = list(argv)
        if "--file" in argv_list:
            f_idx = argv_list.index("--file") + 1
            prompt_text = (Path(cwd) / argv_list[f_idx]).read_text(encoding="utf-8")
        elif "-p" in argv_list:
            p_idx = argv_list.index("-p") + 1
            prompt_text = argv_list[p_idx]

        meta = _extract_prompt_metadata(prompt_text)
        outbox_dir = Path(cwd) / meta["outbox_rel"]
        session_id = f"scripted-sess-{call_idx:04d}"
        meta["session_id"] = session_id
        meta["prompt_text"] = prompt_text
        meta["worktree"] = Path(cwd)
        calls.append(dict(meta))

        rc, extra_log = handler(meta, outbox_dir, argv_list, call_idx)
        stdout_line = (
            json.dumps({"sessionID": session_id, "type": "step_finish"})
            + "\n"
            + extra_log
        )
        return _ScriptedPopen(
            stdout_bytes=stdout_line.encode("utf-8"),
            stderr_bytes=b"",
            returncode=rc,
            pid=50000 + call_idx,
        )

    return _launcher, calls


def _make_oc_export_echo() -> Callable[..., Any]:
    """Fake `opencode export` matching requested model so identity_class is confirmed."""

    def _export(argv: Sequence[str], **_kwargs: Any) -> Any:
        payload = {"messages": [{"modelID": "anthropic/claude-opus-4-6"}]}
        return subprocess.CompletedProcess(
            args=list(argv), returncode=0, stdout=json.dumps(payload), stderr=""
        )

    return _export


# ==================================================================================================
# V-01: Bounded refinement loops, rotation, oscillation, caps, wall-clock, MS review events
# ==================================================================================================


def test_v01_cap2_perpetual_findings_capped_unverified_capped_open_and_cap0_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-19, AC-24: cap-2 perpetual findings -> capped-unverified (2 rev + 2 revise),
    blocked 2nd revise -> capped-open with Section 6.4.3 block, cap-0 -> skipped."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [
        synth_freeze.BriefObligation("B-1", "Objectives", "Support bounded loops", 1),
        synth_freeze.BriefObligation("B-2", "Acceptance", "Emit valid outcomes", 2),
    ]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="loopcap", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "brief.data"
    _bootstrap_companion(
        comp,
        run_id=run_id,
        set_id="loopcap",
        kind="spec",
        commit=commit,
        obligations=obs,
    )

    spec_body = "# Working Spec\n\n## Core\n\n- R-1: System must work.\n"
    spec_rec = synth_state.publish_working_spec(
        repo,
        run_dir,
        set_id="loopcap",
        slug="loop-spec",
        title="Loop Spec",
        body=spec_body,
        companion_dir=comp,
    )
    author = _make_participant("alice")
    reviewer = _make_participant(
        "bob", model_id="openai/gpt-6.1-sol", model_token=_SOL_VOCAB
    )

    review_n = 0

    def _handler(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        nonlocal review_n
        stage = meta["stage"]
        if stage == "review":
            review_n += 1
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="review",
                findings=[
                    {
                        "id": f"new-{review_n}",
                        "severity": "high",
                        "class": "contract",
                        "affects": [f"R-{review_n}"],
                        "evidence": f"Perpetual contract defect number {review_n} observed.",
                        "remedy": f"Fix defect number {review_n}.",
                        "disposition": "open",
                    }
                ],
            )
        else:
            # Parse open finding IDs from prompt and mark fixed
            import re

            fids = sorted(
                set(
                    re.findall(rf"{re.escape(spec_rec.id6)}\.F\d+", meta["prompt_text"])
                )
            )
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="revise",
                doc_filename="revised.md",
                doc_body=f"# Working Spec\n\n## Core\n\n- R-1: Fixed revision {review_n}.\n",
                dispositions=[
                    {"id": fid, "disposition": "fixed", "section": "#core"}
                    for fid in fids
                ],
                coverage={"B-1": ["#core"], "B-2": ["#core"]},
            )
        return 0, ""

    launcher, _calls = _make_scripted_launcher(_handler)
    counter = synth_dispatch.DispatchCounter(10)
    res_unv = synth_loops.run_refinement_loop(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="loopcap",
        base_slug="loop-spec",
        doc_id6=spec_rec.id6,
        doc_kind="spec",
        is_working_document=True,
        initial_body=spec_body,
        initial_coverage={"B-1": ["#core"], "B-2": ["#core"]},
        brief_text="# Brief\n- B-1: Support bounded loops\n- B-2: Emit valid outcomes\n",
        obligations=obs,
        source_commit=commit,
        author=author,
        reviewer=reviewer,
        cap=2,
        dispatch_counter=counter,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )

    assert res_unv.outcome == "capped-unverified"
    assert res_unv.iterations == 2
    assert len(res_unv.review_dispatch_ids) == 2
    assert len(res_unv.revise_dispatch_ids) == 2
    assert "fixes-unverified" in res_unv.warnings
    assert res_unv.unverified_finding_ids == (f"{spec_rec.id6}.F02",)
    assert res_unv.blocks_clean_finalize is True

    # Validate <C>/findings.json against shipped companion schema
    comp_val = synth_outcome.validate_companion_files(comp)
    assert comp_val.valid, [d.to_dict() for d in comp_val.diagnostics]
    assert "findings.json" in comp_val.checked_files

    # Part 2: --max-dispatches=3 blocks the second revise -> capped-open + Section 6.4.3 block
    run_id2, run_dir2 = synth_state.create_run_dir(
        repo, set_id="loopopen", kind="spec", state="running"
    )
    comp2 = repo / ".aw" / "records" / "research" / "active" / "brief2.data"
    _bootstrap_companion(
        comp2,
        run_id=run_id2,
        set_id="loopopen",
        kind="spec",
        commit=commit,
        obligations=obs,
    )
    spec_rec2 = synth_state.publish_working_spec(
        repo,
        run_dir2,
        set_id="loopopen",
        slug="open-spec",
        title="Open Spec",
        body=spec_body,
        companion_dir=comp2,
    )
    review_n = 0

    def _handler2(
        meta: Dict[str, Any], outbox: Path, argv: Sequence[str], idx: int
    ) -> Tuple[int, str]:
        nonlocal review_n
        if meta["stage"] == "review":
            review_n += 1
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="review",
                findings=[
                    {
                        "id": f"new-{review_n}",
                        "severity": "high",
                        "class": "completeness",
                        "affects": ["B-2"],
                        "evidence": f"Open defect {review_n} left unfixed.",
                        "remedy": "Add missing clause.",
                        "disposition": "open",
                    }
                ],
            )
        else:
            import re

            fids = sorted(
                set(
                    re.findall(
                        rf"{re.escape(spec_rec2.id6)}\.F\d+", meta["prompt_text"]
                    )
                )
            )
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="revise",
                doc_filename="revised.md",
                doc_body=f"# Working Spec\n\n## Core\n\n- R-1: Revised {review_n}.\n",
                dispositions=[
                    {"id": fid, "disposition": "fixed", "section": "#core"}
                    for fid in fids
                ],
                coverage={"B-1": ["#core"], "B-2": ["#core"]},
            )
        return 0, ""

    launcher2, _ = _make_scripted_launcher(_handler2)
    res_open = synth_loops.run_refinement_loop(
        repo,
        run_dir2,
        companion_dir=comp2,
        set_id="loopopen",
        base_slug="open-spec",
        doc_id6=spec_rec2.id6,
        doc_kind="spec",
        is_working_document=True,
        initial_body=spec_body,
        initial_coverage={"B-1": ["#core"], "B-2": ["#core"]},
        brief_text="# Brief\n- B-1: Support bounded loops\n- B-2: Emit valid outcomes\n",
        obligations=obs,
        source_commit=commit,
        author=author,
        reviewer=reviewer,
        cap=2,
        dispatch_counter=synth_dispatch.DispatchCounter(
            3
        ),  # R1 + Rev1 + R2 -> blocks Rev2
        subprocess_launcher=launcher2,
        sleep_fn=lambda _s: None,
    )

    assert res_open.outcome == "capped-open"
    assert res_open.open_material == 1
    assert len(res_open.findings) == 1
    assert res_open.run_state == "capped"
    assert res_open.stop_reason == "max-dispatches"
    assert res_open.warning_block is not None
    assert "! CAPPED" in res_open.warning_block
    assert (
        "These findings were NOT fixed. The document is not clean."
        in res_open.warning_block
    )
    assert len(res_open.next) == 3
    assert f"aw synth findings {run_id2} --open" in res_open.next[0]
    assert f"aw synth finalize {run_id2} --apply" in res_open.next[1]
    assert "--from-run" in res_open.next[2]

    # Part 3: cap == 0 -> skipped (never converged)
    res_skip = synth_loops.run_refinement_loop(
        repo,
        run_dir2,
        companion_dir=comp2,
        set_id="loopopen",
        base_slug="open-spec",
        doc_id6=spec_rec2.id6,
        doc_kind="spec",
        is_working_document=True,
        initial_body=spec_body,
        brief_text="# Brief\n",
        obligations=obs,
        source_commit=commit,
        author=author,
        reviewer=reviewer,
        cap=0,
    )
    assert res_skip.outcome == "skipped"
    assert res_skip.iterations == 0
    assert res_skip.review_dispatch_ids == ()


@pytest.mark.core
def test_v01_failed_review_consumes_retry_not_iteration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-30: a failed/invalid review dispatch consumes a retry, never an iteration."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [synth_freeze.BriefObligation("B-1", "Objectives", "Retry hygiene", 1)]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="rtry", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "rtry.data"
    _bootstrap_companion(
        comp, run_id=run_id, set_id="rtry", kind="spec", commit=commit, obligations=obs
    )

    body = "# Spec\n\n## Core\n\n- R-1: Clean requirement.\n"
    cand = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="rtry",
        kind="source-draft",
        slug="rtry-cand",
        summary="Candidate",
        body=body,
        run_role="candidate",
        participant="alpha",
        ace="opencode",
        model="opus55high",
        companion_dir=comp,
        target_status="active",
    )

    attempt = 0

    def _flaky_review(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        nonlocal attempt
        attempt += 1
        if attempt == 1:
            # Write malformed outcome (missing required keys) -> fails malformed, consumes retry
            outbox.mkdir(parents=True, exist_ok=True)
            (outbox / "outcome.json").write_text(
                '{"synth_outcome": 1}\n', encoding="utf-8"
            )
        else:
            _write_outbox_response(outbox, meta=meta, stage="review", findings=[])
        return 0, ""

    launcher, calls = _make_scripted_launcher(_flaky_review)
    counter = synth_dispatch.DispatchCounter(10)
    res = synth_loops.run_refinement_loop(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="rtry",
        base_slug="rtry-cand",
        doc_id6=cand.id6,
        doc_kind="spec",
        is_working_document=False,
        initial_body=body,
        initial_coverage={"B-1": ["#core"]},
        brief_text="# Brief\n- B-1: Retry hygiene\n",
        obligations=obs,
        source_commit=commit,
        author=_make_participant("alpha"),
        reviewer=_make_participant("beta"),
        cap=1,  # cap 1 proves the failed attempt did NOT consume the sole iteration!
        dispatch_counter=counter,
        retry_budget=2,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )
    assert res.outcome == "converged"
    assert res.iterations == 1
    assert len(calls) == 2  # 1 failed attempt + 1 retry
    assert counter.used == 2  # global dispatch counter decremented on retry too (R-37)


def test_v01_rotation_reduced_fallback_synth_refine_reviewer_and_ms_events(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-20, AC-20b, AC-65, R-131: rotation (a,b,c), reduced fallback, synth-refine selection,
    fresh sessions, and MS review_kind: refinement events on spec working docs ONLY."""
    # 1. Rotation and fallback (R-31)
    roster = ["alpha", "beta", "gamma"]
    assert synth_loops.select_candidate_reviewer("alpha", roster, mode="thorough") == (
        "beta",
        "cross-reviewed",
    )
    assert synth_loops.select_candidate_reviewer("beta", roster, mode="thorough") == (
        "gamma",
        "cross-reviewed",
    )
    assert synth_loops.select_candidate_reviewer("gamma", roster, mode="thorough") == (
        "alpha",
        "cross-reviewed",
    )

    # Reduced roster when beta failed (AC-20b): gamma reviews alpha
    assert synth_loops.select_candidate_reviewer(
        "alpha", roster, available_labels=["alpha", "gamma"], mode="thorough"
    ) == ("gamma", "cross-reviewed")
    # All peers unavailable -> fallback to self-reviewed
    assert synth_loops.select_candidate_reviewer(
        "alpha", roster, available_labels=["alpha"], mode="thorough"
    ) == ("alpha", "self-reviewed")
    # --review self and quick mode and N=1 -> self-reviewed
    assert synth_loops.select_candidate_reviewer(
        "alpha", roster, review_mode="self"
    ) == ("alpha", "self-reviewed")
    assert synth_loops.select_candidate_reviewer("alpha", roster, mode="quick") == (
        "alpha",
        "self-reviewed",
    )
    assert synth_loops.select_candidate_reviewer(
        "alpha", ["alpha"], mode="thorough"
    ) == ("alpha", "self-reviewed")
    # Explicit --role refine=<label> overrides rotation
    assert synth_loops.select_candidate_reviewer(
        "alpha", roster, mode="thorough", refine_role_override="gamma"
    ) == ("gamma", "cross-reviewed")

    # 2. synth-refine reviewer selection (R-47, AC-65)
    assert (
        synth_loops.select_synth_refine_reviewer("alpha", ["alpha", "beta"]) == "beta"
    )
    assert synth_loops.select_synth_refine_reviewer("alpha", ["alpha"]) == "alpha"
    assert (
        synth_loops.select_synth_refine_reviewer(
            "alpha", ["alpha", "beta", "gamma"], synth_refine_role="gamma"
        )
        == "gamma"
    )

    # 3. Fresh sessions + MS review_kind: refinement strictly on spec working docs (R-131)
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [
        synth_freeze.BriefObligation("B-1", "Objectives", "Verify MS review events", 1)
    ]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="msev", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "msev.data"
    _bootstrap_companion(
        comp, run_id=run_id, set_id="msev", kind="spec", commit=commit, obligations=obs
    )

    body = "# Spec\n\n## Design\n\n- R-1: Clean requirement.\n"
    spec_rec = synth_state.publish_working_spec(
        repo,
        run_dir,
        set_id="msev",
        slug="ms-spec",
        title="MS Spec",
        body=body,
        companion_dir=comp,
    )
    cand_rec = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="msev",
        kind="source-draft",
        slug="ms-cand",
        summary="Spec candidate",
        body=body,
        run_role="candidate",
        participant="alpha",
        ace="opencode",
        model="opus55high",
        companion_dir=comp,
        target_status="active",
    )
    res_working = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="msev",
        kind="findings",
        slug="ms-findings",
        summary="Research working doc",
        body="# Research Findings\n\n## Summary\n\nClean answer.\n",
        run_role="final",
        ace=None,
        model="reconciliation",
        multi_contributor=True,
        companion_dir=comp,
        target_status="active",
    )

    def _clean_review(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        _write_outbox_response(outbox, meta=meta, stage="review", findings=[])
        return 0, ""

    launcher, calls = _make_scripted_launcher(_clean_review)
    author = _make_participant("alpha")
    reviewer = _make_participant(
        "beta", model_id="openai/gpt-6.1-sol", model_token=_SOL_VOCAB
    )

    # (a) Spec working document -> writes MS review_kind: refinement event
    r_spec = synth_loops.run_refinement_loop(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="msev",
        base_slug="ms-spec",
        doc_id6=spec_rec.id6,
        doc_kind="spec",
        is_working_document=True,
        initial_body=body,
        initial_coverage={"B-1": ["#design"]},
        brief_text="# Brief\n- B-1: Verify MS review events\n",
        obligations=obs,
        source_commit=commit,
        author=author,
        reviewer=reviewer,
        cap=2,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )
    assert r_spec.outcome == "converged"
    assert r_spec.review_events_recorded == 1
    assert r_spec.assessment_id6 is not None

    meta_ctx = artifact_meta.legacy_context(repo)
    spec_log = (
        Path(meta_ctx.logical_roots["records"]) / "meta" / f"{spec_rec.id6}.jsonl"
    )
    spec_reviews = [
        json.loads(ln)
        for ln in spec_log.read_text(encoding="utf-8").splitlines()
        if json.loads(ln).get("op") == "review"
    ]
    assert len(spec_reviews) == 1
    assert spec_reviews[0]["review_kind"] == "refinement"
    assert spec_reviews[0]["verdict"] == "converged"
    assert spec_reviews[0]["review_ref"] == r_spec.assessment_id6
    assert "readiness" not in spec_reviews[0]
    assert spec_reviews[0]["actor"] == {"tool": "aw synth", "run_id": run_id}

    # Verify aw check meta has zero round-count drift for this assessment-backed refinement event
    chk = meta_cli.check_meta(repo)
    assert not [d for d in chk.diagnostics if d.rule == "meta.review-rounds-drift"]

    # (b) Candidate -> writes ZERO MS review events
    r_cand = synth_loops.run_refinement_loop(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="msev",
        base_slug="ms-cand",
        doc_id6=cand_rec.id6,
        doc_kind="spec",
        is_working_document=False,
        initial_body=body,
        initial_coverage={"B-1": ["#design"]},
        brief_text="# Brief\n- B-1: Verify MS review events\n",
        obligations=obs,
        source_commit=commit,
        author=author,
        reviewer=reviewer,
        cap=2,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )
    assert r_cand.outcome == "converged"
    assert r_cand.review_events_recorded == 0
    cand_log = (
        Path(meta_ctx.logical_roots["records"]) / "meta" / f"{cand_rec.id6}.jsonl"
    )
    assert not [
        json.loads(ln)
        for ln in cand_log.read_text(encoding="utf-8").splitlines()
        if json.loads(ln).get("op") == "review"
    ]

    # (c) Research working document -> writes ZERO MS review events
    r_res = synth_loops.run_refinement_loop(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="msev",
        base_slug="ms-findings",
        doc_id6=res_working.id6,
        doc_kind="research",
        is_working_document=True,
        initial_body="# Research Findings\n\n## Summary\n\nClean answer.\n",
        initial_coverage={"B-1": ["#summary"]},
        brief_text="# Brief\n- B-1: Verify MS review events\n",
        obligations=obs,
        source_commit=commit,
        author=author,
        reviewer=reviewer,
        cap=2,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )
    assert r_res.outcome == "converged"
    assert r_res.review_events_recorded == 0
    res_log = (
        Path(meta_ctx.logical_roots["records"]) / "meta" / f"{res_working.id6}.jsonl"
    )
    assert not [
        json.loads(ln)
        for ln in res_log.read_text(encoding="utf-8").splitlines()
        if json.loads(ln).get("op") == "review"
    ]

    # Every review ran in a fresh session (distinct session IDs across all 3 dispatches)
    session_ids = [c["session_id"] for c in calls]
    assert len(session_ids) == 3
    assert len(set(session_ids)) == 3


def test_v01_style_only_convergence_candidate_deterministic_checks_and_no_specs_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-22, AC-22b: style-only converges in 1 iteration; candidate never invokes aw specs check;
    missing coverage map blocks convergence despite zero reviewer findings."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [
        synth_freeze.BriefObligation("B-1", "Objectives", "First objective", 1),
        synth_freeze.BriefObligation("B-2", "Objectives", "Second objective", 2),
    ]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="conv", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "conv.data"
    _bootstrap_companion(
        comp, run_id=run_id, set_id="conv", kind="spec", commit=commit, obligations=obs
    )

    body = "# Candidate Spec\n\n## Scope\n\n- R-1: Meets objectives.\n"
    cand = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="conv",
        kind="source-draft",
        slug="conv-cand",
        summary="Candidate",
        body=body,
        run_role="candidate",
        participant="alpha",
        ace="opencode",
        model="opus55high",
        companion_dir=comp,
        target_status="active",
    )

    # Guard that aw specs check is NEVER called on candidates (AC-22b)
    def _forbid_specs_check(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("aw specs check must never be invoked on a candidate")

    monkeypatch.setattr(specs, "run_check", _forbid_specs_check)

    def _style_only_handler(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        _write_outbox_response(
            outbox,
            meta=meta,
            stage="review",
            findings=[
                {
                    "id": "new-1",
                    "severity": "high",
                    "class": "style",
                    "affects": ["#scope"],
                    "evidence": "Sentence could be slightly tighter.",
                    "remedy": "Tighten wording.",
                    "disposition": "open",
                }
            ],
        )
        return 0, ""

    launcher, _ = _make_scripted_launcher(_style_only_handler)
    author = _make_participant("alpha")
    reviewer = _make_participant("beta")

    res_style = synth_loops.run_refinement_loop(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="conv",
        base_slug="conv-cand",
        doc_id6=cand.id6,
        doc_kind="spec",
        is_working_document=False,
        initial_body=body,
        initial_coverage={"B-1": ["#scope"], "B-2": ["#scope"]},
        brief_text="# Brief\n- B-1: First\n- B-2: Second\n",
        obligations=obs,
        source_commit=commit,
        author=author,
        reviewer=reviewer,
        cap=3,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )
    assert res_style.outcome == "converged"
    assert res_style.iterations == 1
    assert res_style.revise_dispatch_ids == ()

    # Missing coverage map -> deterministic check blocks convergence even when reviewer reports []
    cand2 = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="conv",
        kind="source-draft",
        slug="conv-nocov",
        summary="Candidate without coverage",
        body=body,
        run_role="candidate",
        participant="alpha",
        ace="opencode",
        model="opus55high",
        companion_dir=comp,
        target_status="active",
    )

    def _zero_findings_handler(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        if meta["stage"] == "review":
            _write_outbox_response(outbox, meta=meta, stage="review", findings=[])
        else:
            import re

            fids = sorted(
                set(re.findall(rf"{re.escape(cand2.id6)}\.F\d+", meta["prompt_text"]))
            )
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="revise",
                doc_filename="rev.md",
                doc_body=body,
                dispositions=[
                    {"id": fid, "disposition": "fixed", "section": "#scope"}
                    for fid in fids
                ],
                coverage=None,  # still missing coverage
            )
        return 0, ""

    launcher2, _ = _make_scripted_launcher(_zero_findings_handler)
    res_nocov = synth_loops.run_refinement_loop(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="conv",
        base_slug="conv-nocov",
        doc_id6=cand2.id6,
        doc_kind="spec",
        is_working_document=False,
        initial_body=body,
        initial_coverage=None,
        brief_text="# Brief\n- B-1: First\n- B-2: Second\n",
        obligations=obs,
        source_commit=commit,
        author=author,
        reviewer=reviewer,
        cap=1,
        dispatch_counter=synth_dispatch.DispatchCounter(
            1
        ),  # review only, no revise budget -> open finding visible
        subprocess_launcher=launcher2,
        sleep_fn=lambda _s: None,
    )
    assert res_nocov.outcome == "capped-open"
    assert res_nocov.open_material >= 1
    assert any("coverage" in f["evidence"].lower() for f in res_nocov.findings)


def test_v01_oscillation_section_sha256_at_rev3_and_double_reopen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-23, R-35: alternating section edits trigger oscillating at rev 3; double reopen triggers oscillating."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [synth_freeze.BriefObligation("B-1", "Objectives", "Stable sections", 1)]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="osc", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "osc.data"
    _bootstrap_companion(
        comp, run_id=run_id, set_id="osc", kind="spec", commit=commit, obligations=obs
    )

    rev0_body = "# Spec\n\n## Protocol\n\nInitial draft text.\n\n- R-1: Initial.\n"
    spec_rec = synth_state.publish_working_spec(
        repo,
        run_dir,
        set_id="osc",
        slug="osc-spec",
        title="Osc Spec",
        body=rev0_body,
        companion_dir=comp,
    )
    # Alternate section text: rev 1 -> Text A, rev 2 -> Text B, rev 3 -> Text A (restores rev 1 at rev 3!)
    revise_bodies = [
        "# Spec\n\n## Protocol\n\nText A for protocol.\n\n- R-1: Variant A.\n",
        "# Spec\n\n## Protocol\n\nText B for protocol.\n\n- R-1: Variant B.\n",
        "# Spec\n\n## Protocol\n\nText A for protocol.\n\n- R-1: Variant A.\n",
    ]
    rev_idx = 0
    f_idx = 0

    def _alt_handler(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _call: int
    ) -> Tuple[int, str]:
        nonlocal rev_idx, f_idx
        if meta["stage"] == "review":
            f_idx += 1
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="review",
                findings=[
                    {
                        "id": f"new-{f_idx}",
                        "severity": "high",
                        "class": "contract",
                        "affects": ["#protocol"],
                        "evidence": f"Distinct oscillation trigger {f_idx} on protocol section.",
                        "remedy": "Switch protocol text.",
                        "disposition": "open",
                    }
                ],
            )
        else:
            import re

            fids = sorted(
                set(
                    re.findall(rf"{re.escape(spec_rec.id6)}\.F\d+", meta["prompt_text"])
                )
            )
            next_body = revise_bodies[rev_idx]
            rev_idx += 1
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="revise",
                doc_filename="rev.md",
                doc_body=next_body,
                dispositions=[
                    {"id": fid, "disposition": "fixed", "section": "#protocol"}
                    for fid in fids
                ],
                coverage={"B-1": ["#protocol"]},
            )
        return 0, ""

    launcher, _ = _make_scripted_launcher(_alt_handler)
    res_osc = synth_loops.run_refinement_loop(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="osc",
        base_slug="osc-spec",
        doc_id6=spec_rec.id6,
        doc_kind="spec",
        is_working_document=True,
        initial_body=rev0_body,
        initial_coverage={"B-1": ["#protocol"]},
        brief_text="# Brief\n- B-1: Stable sections\n",
        obligations=obs,
        source_commit=commit,
        author=_make_participant("alpha"),
        reviewer=_make_participant("beta"),
        cap=5,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )
    assert res_osc.outcome == "oscillating"
    assert res_osc.final_revision == 3
    assert res_osc.oscillation_detail is not None
    assert res_osc.oscillation_detail["reason"] == "section-oscillation"
    assert res_osc.oscillation_detail["revision"] == 3
    assert res_osc.oscillation_detail["restored_from"] == 1
    assert res_osc.blocks_clean_finalize is True

    # Part 2: Double-reopen of the same finding (normalized affects + first 120 chars) triggers oscillating
    cand_rec = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="osc",
        kind="source-draft",
        slug="osc-reopen",
        summary="Reopen test",
        body=rev0_body,
        run_role="candidate",
        participant="alpha",
        ace="opencode",
        model="opus55high",
        companion_dir=comp,
        target_status="active",
    )
    reopen_rev = 0

    def _reopen_handler(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _call: int
    ) -> Tuple[int, str]:
        nonlocal reopen_rev
        if meta["stage"] == "review":
            # Same normalized affects + first 120 chars every round (with different whitespace/case)
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="review",
                findings=[
                    {
                        "id": "new-1",
                        "severity": "high",
                        "class": "contract",
                        "affects": ["R-1", "B-1"],
                        "evidence": "  Missing   timeout   bound on retry loop  ",
                        "remedy": "Specify timeout bound.",
                        "disposition": "open",
                    }
                ],
            )
        else:
            import re

            reopen_rev += 1
            fids = sorted(
                set(
                    re.findall(rf"{re.escape(cand_rec.id6)}\.F\d+", meta["prompt_text"])
                )
            )
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="revise",
                doc_filename="rev.md",
                doc_body=f"# Spec\n\n## Protocol\n\nUnique revision content {reopen_rev}.\n\n- R-1: Rev {reopen_rev}.\n",
                dispositions=[
                    {"id": fid, "disposition": "fixed", "section": "#protocol"}
                    for fid in fids
                ],
                coverage={"B-1": ["#protocol"]},
            )
        return 0, ""

    launcher_ro, _ = _make_scripted_launcher(_reopen_handler)
    res_reopen = synth_loops.run_refinement_loop(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="osc",
        base_slug="osc-reopen",
        doc_id6=cand_rec.id6,
        doc_kind="spec",
        is_working_document=False,
        initial_body=rev0_body,
        initial_coverage={"B-1": ["#protocol"]},
        brief_text="# Brief\n- B-1: Stable sections\n",
        obligations=obs,
        source_commit=commit,
        author=_make_participant("alpha"),
        reviewer=_make_participant("beta"),
        cap=5,
        subprocess_launcher=launcher_ro,
        sleep_fn=lambda _s: None,
    )
    assert res_reopen.outcome == "oscillating"
    assert res_reopen.oscillation_detail is not None
    assert res_reopen.oscillation_detail["reason"] == "double-reopen"
    assert res_reopen.oscillation_detail["reopen_count"] == 2
    assert "oscillating" in res_reopen.warnings
    assert (
        res_reopen.blocks_clean_finalize is False
    )  # candidate enters synthesis with warning


def test_v01_max_seconds_60_excludes_waiting_for_human_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-97, R-37a: --max-seconds 60 stops at 61s active time into capped(max-seconds),
    excluding waiting-for-human duration, and terminates active processes via runner_shared."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [
        synth_freeze.BriefObligation("B-1", "Objectives", "Respect wall-clock cap", 1)
    ]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="wclock", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "wclock.data"
    _bootstrap_companion(
        comp,
        run_id=run_id,
        set_id="wclock",
        kind="spec",
        commit=commit,
        obligations=obs,
    )

    body = "# Spec\n\n## Design\n\n- R-1: Wall clock.\n"
    spec_rec = synth_state.publish_working_spec(
        repo,
        run_dir,
        set_id="wclock",
        slug="wc-spec",
        title="WC Spec",
        body=body,
        companion_dir=comp,
    )

    now = [0.0]

    def _clock() -> float:
        return now[0]

    wall = synth_loops.ActiveWallClock(max_seconds=60.0, clock_fn=_clock)

    # Spend 30s active, then 600s paused in waiting-for-human (excluded!)
    now[0] = 30.0
    wall.pause("waiting-for-human")
    now[0] = 630.0
    wall.resume()
    assert wall.elapsed_active_seconds() == pytest.approx(30.0)
    assert wall.excluded_seconds() == pytest.approx(600.0)
    assert not wall.is_exceeded()

    # Review dispatch advances clock by 31s active -> total active 61s >= 60s -> blocks revise!
    def _slow_review_handler(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        now[0] += 31.0
        _write_outbox_response(
            outbox,
            meta=meta,
            stage="review",
            findings=[
                {
                    "id": "new-1",
                    "severity": "high",
                    "class": "contract",
                    "affects": ["R-1"],
                    "evidence": "Finding before wall-clock cap hit.",
                    "remedy": "Fix it.",
                    "disposition": "open",
                }
            ],
        )
        return 0, ""

    launcher, calls = _make_scripted_launcher(_slow_review_handler)
    res = synth_loops.run_refinement_loop(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="wclock",
        base_slug="wc-spec",
        doc_id6=spec_rec.id6,
        doc_kind="spec",
        is_working_document=True,
        initial_body=body,
        initial_coverage={"B-1": ["#design"]},
        brief_text="# Brief\n- B-1: Respect wall-clock cap\n",
        obligations=obs,
        source_commit=commit,
        author=_make_participant("alpha"),
        reviewer=_make_participant("beta"),
        cap=3,
        wall_clock=wall,
        subprocess_launcher=launcher,
        clock_fn=_clock,
        sleep_fn=lambda _s: None,
    )

    assert wall.elapsed_active_seconds() >= 61.0
    assert res.outcome == "capped-open"
    assert res.run_state == "capped"
    assert res.stop_reason == "max-seconds"
    assert len(calls) == 1  # no revise dispatch started after 61s active time
    state_doc = synth_state.load_run_state(run_dir)
    assert state_doc["state"] == "capped"
    assert state_doc["reason"] == "max-seconds"

    # Also verify ActiveWallClock.terminate_active_dispatches delegates to runner_shared.terminate_process
    terminated_calls: List[Tuple[Any, float, float]] = []

    def _fake_terminate(
        proc: Any, *, sigint_grace: float, sigterm_grace: float
    ) -> None:
        terminated_calls.append((proc, sigint_grace, sigterm_grace))

    monkeypatch.setattr(runner_shared, "terminate_process", _fake_terminate)
    dummy_proc = _ScriptedPopen()
    done = wall.terminate_active_dispatches({"d009": (dummy_proc, "oc")})  # type: ignore[dict-item]
    assert done == ["d009"]
    assert len(terminated_calls) == 1
    assert terminated_calls[0][1] > 0 and terminated_calls[0][2] > 0


# ==================================================================================================
# V-02: Unit splitting, deterministic assembly, integration review, R-93 bound, context-overflow
# ==================================================================================================


def test_v02_small_task_20_obligations_split_assembly_unit_missing_and_duplicate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-33, R-52, R-53: task_size=small with 20 obligations -> schema-valid unit index,
    missing unit fails unit-missing, duplicate obligation fails assembly-failed."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [
        synth_freeze.BriefObligation(
            f"B-{i}",
            "Objectives" if i <= 10 else "Acceptance",
            f"Requirement obligation number {i}.",
            i,
        )
        for i in range(1, 21)
    ]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="split20", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "split20.data"
    _bootstrap_companion(
        comp,
        run_id=run_id,
        set_id="split20",
        kind="spec",
        commit=commit,
        obligations=obs,
    )

    small_budget = synth_budget.ParticipantBudget(
        label="gem",
        max_input_tokens=60000,
        max_output_tokens=8000,
        reserve_fraction=0.5,
        task_size="small",
        sources={"task_size": "flag"},
    )
    # Declare dependency B-15 depends on B-2
    plan = synth_loops.partition_obligations_into_units(
        obs,
        small_budget,
        shared_brief_bytes=500,
        dependencies={"B-15": ["B-2"]},
        doc_id6="ab12cd",
    )
    assert plan.is_split is True
    assert len(plan.units) == 2
    assert all(len(u.obligations) <= 12 for u in plan.units)
    # Partition covers B-1..B-20 exactly once
    all_assigned = [oid for u in plan.units for oid in u.obligation_ids]
    assert sorted(all_assigned) == sorted(o.id for o in obs)
    assert len(all_assigned) == 20
    # Dependency order: unit containing B-2 precedes unit containing B-15
    u_of = {oid: idx for idx, u in enumerate(plan.units) for oid in u.obligation_ids}
    assert u_of["B-2"] <= u_of["B-15"]
    # Heading grouping preserved cleanly (Objectives 1..10 in u01, Acceptance 11..20 in u02)
    assert len(plan.units[0].obligations) == 10
    assert len(plan.units[1].obligations) == 10

    # Write unit outputs and index, validate companion schema
    unit_records: Dict[str, Dict[str, Any]] = {}
    unit_coverages: Dict[str, Dict[str, List[str]]] = {}
    for idx, unit in enumerate(plan.units, start=1):
        body = f"## Unit {unit.unit_id}\n\n" + "\n".join(
            f"- R-{oid.split('-')[1]}: Covers {oid}." for oid in unit.obligation_ids
        )
        _p, rel, digest = synth_loops.write_unit_output(
            comp, doc_id6="ab12cd", unit_id=unit.unit_id, body=body
        )
        unit_records[unit.unit_id] = {
            "path": rel,
            "sha256": digest,
            "dispatch_id": f"d{idx:03d}",
            "status": "finished",
        }
        unit_coverages[unit.unit_id] = {
            oid: [f"#unit-{unit.unit_id}"] for oid in unit.obligation_ids
        }

    synth_loops.write_unit_index(
        comp, run_id=run_id, plan=plan, unit_records=unit_records
    )
    val = synth_outcome.validate_companion_files(comp)
    assert val.valid, [d.to_dict() for d in val.diagnostics]
    assert "units/ab12cd-index.json" in val.checked_files

    # Clean deterministic assembly succeeds
    assembled = synth_loops.assemble_split_units(
        comp,
        doc_id6="ab12cd",
        expected_obligation_ids=[o.id for o in obs],
        unit_coverages=unit_coverages,
    )
    assert "## Unit u01" in assembled.body
    assert "## Unit u02" in assembled.body
    assert len(assembled.coverage) == 20

    # Duplicating an obligation across units fails assembly-failed
    dup_cov = {
        "u01": dict(unit_coverages["u01"]),
        "u02": {**unit_coverages["u02"], "B-1": ["#unit-u02"]},
    }
    with pytest.raises(synth_loops.SynthLoopError) as dup_exc:
        synth_loops.assemble_split_units(
            comp,
            doc_id6="ab12cd",
            expected_obligation_ids=[o.id for o in obs],
            unit_coverages=dup_cov,
        )
    assert dup_exc.value.code == "assembly-failed"
    assert dup_exc.value.detail.get("participant_failed") is True

    # Deleting one unit output fails unit-missing (AC-33)
    (comp / "units" / "ab12cd-u02.md").unlink()
    with pytest.raises(synth_loops.SynthLoopError) as miss_exc:
        synth_loops.assemble_split_units(
            comp,
            doc_id6="ab12cd",
            expected_obligation_ids=[o.id for o in obs],
            unit_coverages=unit_coverages,
        )
    assert miss_exc.value.code == "unit-missing"
    assert miss_exc.value.detail.get("participant_failed") is True

    # Dependency cycle raises dependency-cycle
    with pytest.raises(synth_loops.SynthLoopError) as cyc_exc:
        synth_loops.partition_obligations_into_units(
            obs[:3],
            small_budget,
            shared_brief_bytes=100,
            dependencies={"B-1": ["B-2"], "B-2": ["B-1"]},
        )
    assert cyc_exc.value.code == "dependency-cycle"


def test_v02_integration_review_author_assessment_separate_from_cross_review_and_r93_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-82, R-53, R-93: integration review writes author-faceted assessment separate from
    cross-review assessment; refine_cap=0 triggers 1 author revise; R-93 bound for N=3 is 25."""
    # Cross-check R-93 bound for N=3 (AC-82)
    assert synth_budget.max_records_for_run(3) == 25

    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [synth_freeze.BriefObligation("B-1", "Objectives", "Split integration", 1)]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="intrev", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "intrev.data"
    _bootstrap_companion(
        comp,
        run_id=run_id,
        set_id="intrev",
        kind="spec",
        commit=commit,
        obligations=obs,
    )

    assembled_body = "# Candidate\n\n## Part One\n\n- R-1: Works.\n"
    cand = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="intrev",
        kind="source-draft",
        slug="int-cand",
        summary="Split candidate",
        body=assembled_body,
        run_role="candidate",
        participant="gem",
        ace="agy",
        model="gemini38flashhigh",
        companion_dir=comp,
        target_status="active",
    )
    unit_idx = comp / "units" / f"{cand.id6}-index.json"
    synth_state.atomic_write_json(
        unit_idx,
        {
            "synth_schema": 1,
            "run_id": run_id,
            "doc_id6": cand.id6,
            "participant": "gem",
            "assembled_sha256": synth_state.sha256_text(assembled_body),
            "units": [{"unit_id": "u01", "obligations": ["B-1"], "status": "finished"}],
        },
    )

    author = _make_participant(
        "gem",
        runner="agy",
        model_id="gemini-3.8-flash-high",
        model_token="gemini38flashhigh",
    )
    cross_reviewer = _make_participant(
        "opus",
        runner="oc",
        model_id="anthropic/claude-opus-4-6",
        model_token="opus55high",
    )

    def _int_and_cross_handler(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        stage = meta["stage"]
        if stage == "integrate-review":
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="integrate-review",
                findings=[
                    {
                        "id": "new-1",
                        "severity": "high",
                        "class": "consistency",
                        "affects": ["B-1"],
                        "evidence": "Cross-unit field mismatch between u01 and u02.",
                        "remedy": "Align field name.",
                        "disposition": "open",
                    }
                ],
            )
        elif stage == "revise":
            staged_open = (
                Path(meta["worktree"])
                / ".aw"
                / "state"
                / "synth-inputs"
                / meta["dispatch"]
                / "open-findings.json"
            )
            open_list = json.loads(staged_open.read_text(encoding="utf-8"))
            fids = [f["id"] for f in open_list]
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="revise",
                doc_filename="rev.md",
                doc_body="# Candidate\n\n## Part One\n\n- R-1: Aligned across units.\n",
                dispositions=[
                    {"id": fid, "disposition": "fixed", "section": "#part-one"}
                    for fid in fids
                ],
                coverage={"B-1": ["#part-one"]},
            )
        else:
            _write_outbox_response(outbox, meta=meta, stage="review", findings=[])
        return 0, ""

    launcher, _ = _make_scripted_launcher(_int_and_cross_handler)
    counter = synth_dispatch.DispatchCounter(10)
    ledger = synth_loops.FindingsLedger(run_id=run_id)
    seq = synth_loops.DispatchIdSequence(1)

    # 1. Integration review with refine_cap=0 triggers 1 author revise and decrements dispatch counter
    int_res = synth_loops.run_integration_review(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="intrev",
        base_slug="int-cand",
        doc_id6=cand.id6,
        assembled_body=assembled_body,
        unit_index_path=unit_idx,
        brief_text="# Brief\n- B-1: Split integration\n",
        obligations=obs,
        source_commit=commit,
        author=author,
        refine_cap=0,
        participant_count=3,
        initial_coverage={"B-1": ["#part-one"]},
        ledger=ledger,
        dispatch_counter=counter,
        dispatch_id_seq=seq,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )
    assert int_res.revise_performed is True
    assert int_res.final_revision == 1
    assert counter.used == 2  # integrate-review + author revise
    assert int_res.assessment_record.ace == "agy"
    assert int_res.assessment_record.model == "gemini38flashhigh"
    assert ".agy.gemini38flashhigh.assessment.md" in int_res.assessment_record.path.name

    # 2. Subsequent cross-review writes a SECOND separate assessment with cross_reviewer's D177 facets
    loop_res = synth_loops.run_refinement_loop(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="intrev",
        base_slug="int-cand",
        doc_id6=cand.id6,
        doc_kind="spec",
        is_working_document=False,
        initial_body=int_res.final_body,
        initial_revision=int_res.final_revision,
        initial_coverage=int_res.final_coverage,
        brief_text="# Brief\n- B-1: Split integration\n",
        obligations=obs,
        source_commit=commit,
        author=author,
        reviewer=cross_reviewer,
        cap=2,
        ledger=ledger,
        dispatch_counter=counter,
        dispatch_id_seq=seq,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )
    assert loop_res.outcome == "converged"
    assert loop_res.assessment_id6 is not None
    assert loop_res.assessment_id6 != int_res.assessment_id6
    meta_ctx = artifact_meta.legacy_context(repo)
    cross_meta = artifact_meta.read(loop_res.assessment_id6, project_context=meta_ctx)
    assert cross_meta.fields.get("ace") == "opencode"
    assert cross_meta.fields.get("model") == "opus55high"
    assert cross_meta.fields.get("assessment_subject") == cand.id6


@pytest.mark.core
def test_v02_oversized_synthesis_input_stops_with_context_overflow_without_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-34, R-54, R-56: oversized synthesis input stops in waiting-for-human (context-overflow)
    naming estimate and largest budget, never splitting and never writing a summary."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [synth_freeze.BriefObligation("B-1", "Objectives", "Big brief", 1)]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="ovf", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "ovf.data"
    _bootstrap_companion(
        comp, run_id=run_id, set_id="ovf", kind="spec", commit=commit, obligations=obs
    )

    huge_body = "# Big Candidate\n\n## Core\n\n- R-1: " + ("word " * 8000) + "\n"
    src_a = synth_synthesis.SynthesisSource(
        doc_id6="ca0001",
        source_kind="candidate",
        revision=0,
        body=huge_body,
        rev0_sha256=synth_state.sha256_text(huge_body),
        participant_label="alpha",
        ace="opencode",
        model_token="opus55high",
        model_id="anthropic/claude-opus-4-6",
    )
    src_b = synth_synthesis.SynthesisSource(
        doc_id6="cb0002",
        source_kind="candidate",
        revision=0,
        body=huge_body,
        rev0_sha256=synth_state.sha256_text(huge_body),
        participant_label="beta",
        ace="antigravity",
        model_token="gemini38flashhigh",
        model_id="gemini-3.8-flash-high",
        isolation="instruction-only",
    )
    tiny_budget = synth_budget.ParticipantBudget(
        label="alpha",
        max_input_tokens=4000,
        max_output_tokens=1000,
        reserve_fraction=0.5,
        task_size="normal",
        sources={"max_input_tokens": "flag"},
    )
    synthesizer = _make_participant("alpha", budget=tiny_budget)

    with pytest.raises(synth_loops.SynthLoopError) as exc_info:
        synth_synthesis.run_synthesis(
            repo,
            run_dir,
            companion_dir=comp,
            set_id="ovf",
            base_slug="ovf-spec",
            kind="spec",
            sources=[src_a, src_b],
            synthesizer=synthesizer,
            permitted_budgets={"alpha": tiny_budget},
            brief_text="# Brief\n- B-1: Big brief\n",
            obligations=obs,
            source_commit=commit,
        )

    assert exc_info.value.code == "context-overflow"
    assert exc_info.value.detail["largest_budget_tokens"] == 2000
    assert exc_info.value.detail["estimated_tokens"] > 2000
    assert "2000" in exc_info.value.message
    state_doc = synth_state.load_run_state(run_dir)
    assert state_doc["state"] == "waiting-for-human"
    assert state_doc["reason"] == "context-overflow"
    # Verify no summary document or matrix was created
    assert not (comp / "matrix.md").exists()


# ==================================================================================================
# V-03: Blind synthesis, same-model corroboration, provenance checks, conflicts, thorough verify
# ==================================================================================================


@pytest.mark.core
def test_v03_n1_without_incumbent_skips_synthesis_and_flags_consensus_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-26 (R-40 limb): N=1 without incumbent skips synthesis, emits no matrix, flags consensus text."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [synth_freeze.BriefObligation("B-1", "Objectives", "Solo draft", 1)]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="solo", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "solo.data"
    _bootstrap_companion(
        comp, run_id=run_id, set_id="solo", kind="spec", commit=commit, obligations=obs
    )

    solo_body = (
        "# Solo Spec\n\n## Core\n\n"
        "- R-1: Reached multi-model consensus across participants.\n"
    )
    src = synth_synthesis.SynthesisSource(
        doc_id6="so0001",
        source_kind="candidate",
        revision=0,
        body=solo_body,
        rev0_sha256=synth_state.sha256_text(solo_body),
        participant_label="alpha",
        ace="opencode",
        model_token="opus55high",
        model_id="anthropic/claude-opus-4-6",
    )
    assert synth_synthesis.should_run_synthesis([src]) is False

    # With a hidden incumbent, synthesis DOES trigger
    inc = synth_synthesis.SynthesisSource(
        doc_id6="in0001",
        source_kind="incumbent",
        revision=0,
        body="# Incumbent\n",
        rev0_sha256=synth_state.sha256_text("# Incumbent\n"),
    )
    assert synth_synthesis.should_run_synthesis([src, inc]) is True

    res = synth_synthesis.run_synthesis(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="solo",
        base_slug="solo-spec",
        kind="spec",
        sources=[src],
        synthesizer=_make_participant("alpha"),
        brief_text="# Brief\n- B-1: Solo draft\n",
        obligations=obs,
        source_commit=commit,
    )
    assert res.skipped is True
    assert res.matrix_record is None
    assert not (comp / "matrix.md").exists()
    assert res.consensus_warnings
    assert any("multi-model consensus" in w.lower() for w in res.consensus_warnings)


def test_v03_same_model_participants_diversity_and_corroboration_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-12, R-15: two participants sharing one profile record model-diversity: 1 of 2
    and flag same-model-corroboration when matrix/merged claims independent corroboration."""
    body_a = "# Spec A\n\n## Storage\n\n- R-1: Store snapshots atomically.\n"
    body_b = "# Spec B\n\n## Storage\n\n- R-1: Store snapshots atomically with fsync.\n"
    src_a = synth_synthesis.SynthesisSource(
        doc_id6="sm0001",
        source_kind="candidate",
        revision=0,
        body=body_a,
        rev0_sha256=synth_state.sha256_text(body_a),
        participant_label="p1",
        ace="opencode",
        model_token="opus55high",
        model_id="anthropic/claude-opus-4-6",
        identity_class="confirmed",
    )
    src_b = synth_synthesis.SynthesisSource(
        doc_id6="sm0002",
        source_kind="candidate",
        revision=0,
        body=body_b,
        rev0_sha256=synth_state.sha256_text(body_b),
        participant_label="p2",
        ace="opencode",
        model_token="opus55high",
        model_id="anthropic/claude-opus-4-6",
        identity_class="confirmed",
    )
    distinct, total, div_str = synth_synthesis.compute_model_diversity([src_a, src_b])
    assert (distinct, total, div_str) == (1, 2, "1 of 2")

    label_map = synth_synthesis.assign_blind_labels(
        [src_a, src_b], run_id="run-samemodel"
    )
    la = label_map.doc_id_to_label["sm0001"]
    lb = label_map.doc_id_to_label["sm0002"]

    matrix = [
        {
            "id": "M-1",
            "topic": "Storage durability",
            "sources": [
                {
                    "ref": f"{la}@r0#storage",
                    "quote": "R-1: Store snapshots atomically.",
                },
                {
                    "ref": f"{lb}@r0#storage",
                    "quote": "R-1: Store snapshots atomically with fsync.",
                },
            ],
            "relation": "same",
            "disposition": "adopted",
            "target": "#storage",
            "origin": "candidate",
            "rationale": "Both candidates provide independent corroboration for atomic writes.",
            "conflict": None,
        }
    ]
    merged = "# Merged\n\n## Storage\n\n- R-1: Store snapshots atomically with fsync.\n"
    prov = synth_synthesis.validate_synthesis_provenance(
        matrix=matrix,
        merged_text=merged,
        coverage={"B-1": ["#storage"]},
        label_map=label_map,
        obligation_ids=["B-1"],
        kind="spec",
    )
    assert prov.valid is True
    assert len(prov.same_model_warnings) == 1
    assert prov.same_model_warnings[0]["code"] == "same-model-corroboration"


def test_v03_blind_synthesis_and_verify_strip_identities_and_restore_matrix_r29a(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-27, AC-78, R-29, R-29a, R-41: blind input dirs for BOTH synthesis and verify
    strip filenames, front matter, ACEs, models, and labels; published matrix restores
    candidate id6s and R-29a isolation labels in <C>/matrix.md."""
    repo, commit = _init_migrated_repo(
        tmp_path, monkeypatch, use_real_git_worktree=True
    )
    obs = [
        synth_freeze.BriefObligation("B-1", "Objectives", "Blind synthesis contract", 1)
    ]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="blind", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "blind.data"
    _bootstrap_companion(
        comp, run_id=run_id, set_id="blind", kind="spec", commit=commit, obligations=obs
    )

    body_a = (
        "---\nid: aa11bb\nstatus: active\n---\n"
        "<!-- aw-managed: test -->\n"
        "# Candidate Alpha\n"
        "Participant: alpha\nACE: opencode\nModel: opus55high\nIdentity-Class: confirmed\n\n"
        "## Design\n\n- R-1: Use atomic writes.\n"
        "See 20261222-blind-02-aa11bb-draft.opencode.opus55high.source-draft.md.\n"
    )
    body_b = (
        "---\nid: cc22dd\nstatus: active\n---\n"
        "# Candidate Beta\n"
        "Participant: beta\nACE: agy\nModel: gemini38flashhigh\n\n"
        "## Design\n\n- R-2: Use strict validation.\n"
    )
    body_c = (
        "---\nid: ee33ff\nstatus: active\n---\n"
        "# Candidate Gamma\n"
        "Participant: gamma\nACE: opencode\nModel: gpt61solmedium\n\n"
        "## Design\n\n- R-3: Emit structured logs.\n"
    )

    ass_a = synth_synthesis.SourceAssessment(
        body=(
            "---\nid: as99aa\nstatus: active\n---\n"
            "# Assessment of aa11bb by beta\n"
            "Reviewer: beta\nACE: agy\nModel: gemini38flashhigh\n\n"
            "Looks solid.\n"
        ),
        reviewer_label="beta",
        reviewer_ace="agy",
        reviewer_model_token="gemini38flashhigh",
        reviewer_model_id="gemini-3.8-flash-high",
        filename="20261222-blind-05-as99aa-review.agy.gemini38flashhigh.assessment.md",
    )

    src_a = synth_synthesis.SynthesisSource(
        doc_id6="aa11bb",
        source_kind="candidate",
        revision=0,
        body=body_a,
        rev0_sha256=synth_state.sha256_text(body_a),
        participant_label="alpha",
        ace="opencode",
        model_token="opus55high",
        model_id="anthropic/claude-opus-4-6",
        identity_class="confirmed",
        isolation="enforced",
        independence="cross-reviewed",
        filename="20261222-blind-02-aa11bb-draft.opencode.opus55high.source-draft.md",
        assessments=(ass_a,),
    )
    src_b = synth_synthesis.SynthesisSource(
        doc_id6="cc22dd",
        source_kind="candidate",
        revision=0,
        body=body_b,
        rev0_sha256=synth_state.sha256_text(body_b),
        participant_label="beta",
        ace="agy",
        model_token="gemini38flashhigh",
        model_id="gemini-3.8-flash-high",
        identity_class="echoed",
        isolation="instruction-only",
        independence="independent",
        filename="20261222-blind-03-cc22dd-draft.agy.gemini38flashhigh.source-draft.md",
    )
    src_c = synth_synthesis.SynthesisSource(
        doc_id6="ee33ff",
        source_kind="candidate",
        revision=0,
        body=body_c,
        rev0_sha256=synth_state.sha256_text(body_c),
        participant_label="gamma",
        ace="opencode",
        model_token=_SOL_VOCAB,
        model_id="openai/gpt-6.1-sol",
        identity_class="confirmed",
        isolation="enforced",
        independence="independent",
        filename="20261222-blind-04-ee33ff-draft.opencode.gpt61solmedium.source-draft.md",
    )
    participants = [
        _make_participant(
            "alpha",
            runner="oc",
            model_id="anthropic/claude-opus-4-6",
            model_token="opus55high",
        ),
        _make_participant(
            "beta",
            runner="agy",
            model_id="gemini-3.8-flash-high",
            model_token="gemini38flashhigh",
        ),
        _make_participant(
            "gamma", runner="oc", model_id="openai/gpt-6.1-sol", model_token=_SOL_VOCAB
        ),
    ]

    # Map real id -> blind label for the scripted synthesizer to reference dynamically
    expected_map = synth_synthesis.assign_blind_labels(
        [src_a, src_b, src_c], run_id=run_id
    )
    la = expected_map.doc_id_to_label["aa11bb"]
    lb = expected_map.doc_id_to_label["cc22dd"]
    lc = expected_map.doc_id_to_label["ee33ff"]

    merged_spec = (
        "# Merged Specification\n\n## Design\n\n"
        "- R-1: Use atomic writes.\n"
        "- R-2: Use strict validation.\n"
        "- R-3: Emit structured logs.\n"
    )

    def _synth_and_verify_handler(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        if meta["stage"] == "synthesize-spec":
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="synthesize-spec",
                doc_filename="working-spec.md",
                doc_body=merged_spec,
                coverage={"B-1": ["#design"]},
                matrix=[
                    {
                        "id": "M-1",
                        "topic": "Design atomic writes",
                        "sources": [
                            {
                                "ref": f"{la}@r0#design",
                                "quote": "R-1: Use atomic writes.",
                            }
                        ],
                        "relation": "unique",
                        "disposition": "adopted",
                        "target": "#design",
                        "origin": "candidate",
                        "rationale": "Satisfies B-1 durability.",
                        "conflict": None,
                    },
                    {
                        "id": "M-2",
                        "topic": "Design strict validation",
                        "sources": [
                            {
                                "ref": f"{lb}@r0#design",
                                "quote": "R-2: Use strict validation.",
                            }
                        ],
                        "relation": "unique",
                        "disposition": "adopted",
                        "target": "#design",
                        "origin": "candidate",
                        "rationale": "Satisfies B-1 correctness.",
                        "conflict": None,
                    },
                    {
                        "id": "M-3",
                        "topic": "Design structured logs",
                        "sources": [
                            {
                                "ref": f"{lc}@r0#design",
                                "quote": "R-3: Emit structured logs.",
                            }
                        ],
                        "relation": "unique",
                        "disposition": "adopted",
                        "target": "#design",
                        "origin": "candidate",
                        "rationale": "Satisfies B-1 observability.",
                        "conflict": None,
                    },
                ],
                conflicts=[],
            )
        else:
            _write_outbox_response(outbox, meta=meta, stage="verify", findings=[])
        return 0, ""

    launcher, _ = _make_scripted_launcher(_synth_and_verify_handler)
    seq = synth_loops.DispatchIdSequence(1)
    syn_res = synth_synthesis.run_synthesis(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="blind",
        base_slug="blind-spec",
        kind="spec",
        sources=[src_a, src_b, src_c],
        synthesizer=participants[0],
        all_participants=participants,
        brief_text="# Brief\n- B-1: Blind synthesis contract\n",
        obligations=obs,
        source_commit=commit,
        dispatch_id_seq=seq,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )

    assert syn_res.skipped is False
    assert syn_res.blind_packet_dir is not None
    assert syn_res.matrix_record is not None
    assert syn_res.label_map is not None

    # Verify ZERO leaked filenames, front matter, ACEs, model tokens, model IDs, or labels in synth blind dir
    forbidden = [
        "opencode",
        "agy",
        "opus55high",
        "gemini38flashhigh",
        "gpt61solmedium",
        "claude-opus-4-6",
        "gemini-3.8-flash-high",
        "gpt-6.1-sol",
        "alpha",
        "beta",
        "gamma",
        "aa11bb",
        "cc22dd",
        "ee33ff",
        "source-draft.md",
    ]
    synth_files = sorted(p for p in syn_res.blind_packet_dir.rglob("*") if p.is_file())
    assert {p.name for p in synth_files} >= {
        "candidate-A.md",
        "candidate-B.md",
        "candidate-C.md",
        f"candidate-{la}-assessment-1.md",
        "manifest.json",
    }
    for fpath in synth_files:
        text = fpath.read_text(encoding="utf-8")
        assert not text.startswith("---\n"), f"{fpath.name} leaked YAML front matter"
        for tok in forbidden:
            assert tok.lower() not in text.lower(), f"{fpath.name} leaked {tok!r}"
            assert (
                tok.lower() not in fpath.name.lower()
            ), f"filename {fpath.name} leaked {tok!r}"
    ass_text = (syn_res.blind_packet_dir / f"candidate-{la}-assessment-1.md").read_text(
        encoding="utf-8"
    )
    assert f"reviewer of {la}" in ass_text

    # Private label map stays in <run_dir> ONLY (never in <C>)
    assert (run_dir / synth_synthesis.BLIND_LABEL_MAP_FILENAME).is_file()
    assert not (comp / synth_synthesis.BLIND_LABEL_MAP_FILENAME).exists()

    # Published matrix: .reconciliation. with no ACE facet, live body staged in <C>/matrix.md,
    # restores candidate id6s, model-diversity: 3 of 3, rev0 SHA-256, and R-29a isolation label
    assert ".reconciliation.reconciliation-report.md" in syn_res.matrix_record.path.name
    assert ".opencode." not in syn_res.matrix_record.path.name
    assert ".antigravity." not in syn_res.matrix_record.path.name
    assert syn_res.matrix_record.deferred_body is True
    matrix_md = (comp / "matrix.md").read_text(encoding="utf-8")
    assert "model-diversity: 3 of 3" in matrix_md
    assert "aa11bb@r0#design" in matrix_md
    assert "cc22dd@r0#design" in matrix_md
    assert "ee33ff@r0#design" in matrix_md
    assert "independent (instruction-only)" in matrix_md
    assert src_a.rev0_sha256 in matrix_md

    # Also verify the VERIFY blind input directory strips all identities (AC-78)
    working_spec = synth_state.publish_working_spec(
        repo,
        run_dir,
        set_id="blind",
        slug="blind-spec",
        title="Blind Spec",
        body=merged_spec,
        companion_dir=comp,
    )
    ver_res = synth_synthesis.run_verify_dispatch(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="blind",
        base_slug="blind-spec",
        working_doc_id6=working_spec.id6,
        working_doc_kind="spec",
        working_doc_body=merged_spec,
        working_doc_revision=0,
        working_doc_coverage={"B-1": ["#design"]},
        matrix_body=matrix_md,
        label_map=syn_res.label_map,
        verify_participant=participants[2],
        synth_refine_reviewer_label="beta",
        synth_refine_assessment_id6=None,
        synth_refine_loop_outcome="converged",
        synth_refine_iterations=1,
        synth_refine_cap=3,
        brief_text="# Brief\n- B-1: Blind synthesis contract\n",
        obligations=obs,
        source_commit=commit,
        all_participants=participants,
        dispatch_id_seq=seq,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )
    assert ver_res.ran is True
    assert ver_res.blind_packet_dir is not None
    for fpath in sorted(p for p in ver_res.blind_packet_dir.rglob("*") if p.is_file()):
        text = fpath.read_text(encoding="utf-8")
        assert not text.startswith(
            "---\n"
        ), f"verify {fpath.name} leaked YAML front matter"
        for tok in forbidden:
            assert (
                tok.lower() not in text.lower()
            ), f"verify {fpath.name} leaked {tok!r}"


def test_v03_provenance_invalid_aggregates_three_defects_retry_and_target_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-28, R-42, R-43: missing requirement, fake quote, and misattributed new row fail together
    as provenance-invalid consuming a retry; removing adopted target in synth-refine emits target-missing."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [synth_freeze.BriefObligation("B-1", "Objectives", "Provenance checks", 1)]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="prov", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "prov.data"
    _bootstrap_companion(
        comp, run_id=run_id, set_id="prov", kind="spec", commit=commit, obligations=obs
    )

    body_a = "# Spec A\n\n## Core\n\n- R-1: Atomic writes.\n- R-2: Strict checksums.\n"
    body_b = "# Spec B\n\n## Core\n\n- R-1: Atomic writes with fsync.\n"
    src_a = synth_synthesis.SynthesisSource(
        doc_id6="pa0001",
        source_kind="candidate",
        revision=0,
        body=body_a,
        rev0_sha256=synth_state.sha256_text(body_a),
        participant_label="alpha",
        ace="opencode",
        model_token="opus55high",
        model_id="anthropic/claude-opus-4-6",
    )
    src_b = synth_synthesis.SynthesisSource(
        doc_id6="pb0002",
        source_kind="candidate",
        revision=0,
        body=body_b,
        rev0_sha256=synth_state.sha256_text(body_b),
        participant_label="beta",
        ace="opencode",
        model_token=_SOL_VOCAB,
        model_id="openai/gpt-6.1-sol",
    )
    lmap = synth_synthesis.assign_blind_labels([src_a, src_b], run_id=run_id)
    la = lmap.doc_id_to_label["pa0001"]
    lb = lmap.doc_id_to_label["pb0002"]

    merged_good = (
        "# Merged\n\n## Core\n\n- R-1: Atomic writes with fsync.\n- R-2: Strict checksums.\n\n"
        "## Extras\n\nSynthesizer addition.\n"
    )

    # First verify direct aggregation of all 3 defects in validate_synthesis_provenance
    bad_matrix = [
        {
            "id": "M-1",
            "topic": "Core atomic writes",
            "sources": [
                {"ref": f"{la}@r0#core", "quote": "R-1: Atomic writes."},
                {
                    "ref": f"{lb}@r0#core",
                    "quote": "This fabricated sentence never existed in B.",
                },
            ],
            "relation": "same",
            "disposition": "adopted",
            "target": "#core",
            "origin": "candidate",
            "rationale": "Merged from candidates.",
            "conflict": None,
        },
        # R-2 from candidate A is OMITTED!
        {
            "id": "M-2",
            "topic": "Synthesizer extra",
            "sources": [{"ref": f"{la}@r0#core", "quote": "R-1: Atomic writes."}],
            "relation": "unique",
            "disposition": "adopted",
            "target": "#extras",
            "origin": "new",  # misattributed: origin=='new' MUST have empty sources
            "rationale": "Added by synthesizer.",
            "conflict": None,
        },
    ]
    with pytest.raises(synth_synthesis.SynthSynthesisError) as direct_exc:
        synth_synthesis.validate_synthesis_provenance(
            matrix=bad_matrix,
            merged_text=merged_good,
            coverage={"B-1": ["#core"]},
            label_map=lmap,
            obligation_ids=["B-1"],
            kind="spec",
        )
    assert direct_exc.value.code == "provenance-invalid"
    defect_codes = {d["code"] for d in direct_exc.value.detail["defects"]}
    assert "quote-not-found" in defect_codes
    assert "candidate-requirement-uncovered" in defect_codes
    assert "origin-new-has-sources" in defect_codes

    # Now drive run_synthesis with attempt 1 failing provenance-invalid and attempt 2 succeeding via retry!
    good_matrix = [
        {
            "id": "M-1",
            "topic": "Core atomic writes",
            "sources": [
                {"ref": f"{la}@r0#core", "quote": "R-1: Atomic writes."},
                {"ref": f"{lb}@r0#core", "quote": "R-1: Atomic writes with fsync."},
            ],
            "relation": "same",
            "disposition": "adopted",
            "target": "#core",
            "origin": "candidate",
            "rationale": "Best evidence from B-1.",
            "conflict": None,
        },
        {
            "id": "M-2",
            "topic": "Duplicate write rule",
            "sources": [
                {"ref": f"{lb}@r0#core", "quote": "R-1: Atomic writes with fsync."}
            ],
            "relation": "same",
            "disposition": "deduplicated",
            "target": "M-1",
            "origin": "candidate",
            "rationale": "Merged into M-1.",
            "conflict": None,
        },
        {
            "id": "M-3",
            "topic": "Strict checksums",
            "sources": [{"ref": f"{la}@r0#core", "quote": "R-2: Strict checksums."}],
            "relation": "unique",
            "disposition": "adopted",
            "target": "#core",
            "origin": "candidate",
            "rationale": "Required for integrity.",
            "conflict": None,
        },
        {
            "id": "M-4",
            "topic": "Extras",
            "sources": [],
            "relation": "unique",
            "disposition": "adopted",
            "target": "#extras",
            "origin": "new",
            "rationale": "Synthesizer clarification.",
            "conflict": None,
        },
    ]

    attempt_n = 0

    def _retry_synth_handler(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        nonlocal attempt_n
        attempt_n += 1
        _write_outbox_response(
            outbox,
            meta=meta,
            stage="synthesize-spec",
            doc_filename="working-spec.md",
            doc_body=merged_good,
            coverage={"B-1": ["#core"]},
            matrix=bad_matrix if attempt_n == 1 else good_matrix,
            conflicts=[],
        )
        return 0, ""

    launcher, _ = _make_scripted_launcher(_retry_synth_handler)
    counter = synth_dispatch.DispatchCounter(10)
    syn_res = synth_synthesis.run_synthesis(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="prov",
        base_slug="prov-spec",
        kind="spec",
        sources=[src_a, src_b],
        synthesizer=_make_participant("alpha"),
        brief_text="# Brief\n- B-1: Provenance checks\n",
        obligations=obs,
        source_commit=commit,
        dispatch_counter=counter,
        retry_budget=2,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )
    assert syn_res.dispatch_attempts == 2
    assert counter.used == 2  # initial attempt + 1 retry

    # Removing an adopted target (#extras) during synth-refine emits material target-missing
    working_spec = synth_state.publish_working_spec(
        repo,
        run_dir,
        set_id="prov",
        slug="prov-spec",
        title="Prov Spec",
        body=merged_good,
        companion_dir=comp,
    )
    revised_without_extras = (
        "# Merged\n\n## Core\n\n- R-1: Atomic writes.\n- R-2: Checksums.\n"
    )

    def _drop_target_handler(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        if meta["stage"] == "review":
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="review",
                findings=[
                    {
                        "id": "new-1",
                        "severity": "high",
                        "class": "clarity",
                        "affects": ["#extras"],
                        "evidence": "Refine extras section.",
                        "remedy": "Update extras.",
                        "disposition": "open",
                    }
                ],
            )
        else:
            import re

            fids = sorted(
                set(
                    re.findall(
                        rf"{re.escape(working_spec.id6)}\.F\d+", meta["prompt_text"]
                    )
                )
            )
            _write_outbox_response(
                outbox,
                meta=meta,
                stage="revise",
                doc_filename="rev.md",
                doc_body=revised_without_extras,
                dispositions=[
                    {"id": fid, "disposition": "fixed", "section": "#core"}
                    for fid in fids
                ],
                coverage={"B-1": ["#core"]},
            )
        return 0, ""

    launcher_sr, _ = _make_scripted_launcher(_drop_target_handler)
    sr_res = synth_loops.run_refinement_loop(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="prov",
        base_slug="prov-spec",
        doc_id6=working_spec.id6,
        doc_kind="spec",
        is_working_document=True,
        initial_body=merged_good,
        initial_coverage={"B-1": ["#core"]},
        brief_text="# Brief\n- B-1: Provenance checks\n",
        obligations=obs,
        source_commit=commit,
        author=_make_participant("alpha"),
        reviewer=_make_participant("beta"),
        cap=1,
        post_revise_hook=lambda text,
        _rev,
        _out: synth_synthesis.check_matrix_targets_after_revise(
            matrix=syn_res.restored_matrix, revised_text=text
        ),
        subprocess_launcher=launcher_sr,
        sleep_fn=lambda _s: None,
    )
    assert sr_res.outcome == "capped-open"
    assert sr_res.open_material == 1
    assert any("target-missing" in f["evidence"] for f in sr_res.findings)


def test_v03_maintainer_conflict_pauses_at_decision_needed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-30 (extraction limb), R-46: needs: maintainer conflict X-1 pauses at decision-needed."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [
        synth_freeze.BriefObligation("B-1", "Objectives", "Choose storage format", 1)
    ]
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="conf", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "conf.data"
    _bootstrap_companion(
        comp, run_id=run_id, set_id="conf", kind="spec", commit=commit, obligations=obs
    )

    body_a = "# Spec A\n\n## Format\n\n- R-1: Store records as JSON.\n"
    body_b = "# Spec B\n\n## Format\n\n- R-1: Store records as SQLite.\n"
    src_a = synth_synthesis.SynthesisSource(
        doc_id6="cf0001",
        source_kind="candidate",
        revision=0,
        body=body_a,
        rev0_sha256=synth_state.sha256_text(body_a),
        participant_label="alpha",
        ace="opencode",
        model_token="opus55high",
        model_id="anthropic/claude-opus-4-6",
    )
    src_b = synth_synthesis.SynthesisSource(
        doc_id6="cf0002",
        source_kind="candidate",
        revision=0,
        body=body_b,
        rev0_sha256=synth_state.sha256_text(body_b),
        participant_label="beta",
        ace="opencode",
        model_token=_SOL_VOCAB,
        model_id="openai/gpt-6.1-sol",
    )
    lmap = synth_synthesis.assign_blind_labels([src_a, src_b], run_id=run_id)
    la, lb = lmap.doc_id_to_label["cf0001"], lmap.doc_id_to_label["cf0002"]

    def _conflict_handler(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        _write_outbox_response(
            outbox,
            meta=meta,
            stage="synthesize-spec",
            doc_filename="working-spec.md",
            doc_body="# Merged\n\n## Format\n\n- R-1: Pending maintainer choice X-1.\n",
            coverage={"B-1": ["#format"]},
            matrix=[
                {
                    "id": "M-1",
                    "topic": "JSON format",
                    "sources": [
                        {
                            "ref": f"{la}@r0#format",
                            "quote": "R-1: Store records as JSON.",
                        }
                    ],
                    "relation": "conflict",
                    "disposition": "unresolved",
                    "target": "#format",
                    "origin": "candidate",
                    "rationale": "JSON is human-readable.",
                    "conflict": "X-1",
                },
                {
                    "id": "M-2",
                    "topic": "SQLite format",
                    "sources": [
                        {
                            "ref": f"{lb}@r0#format",
                            "quote": "R-1: Store records as SQLite.",
                        }
                    ],
                    "relation": "conflict",
                    "disposition": "unresolved",
                    "target": "#format",
                    "origin": "candidate",
                    "rationale": "SQLite supports queries.",
                    "conflict": "X-1",
                },
            ],
            conflicts=[
                {
                    "id": "X-1",
                    "topic": "Storage format",
                    "options": [
                        {"label": "json", "rows": ["M-1"], "summary": "Store as JSON."},
                        {
                            "label": "sqlite",
                            "rows": ["M-2"],
                            "summary": "Store as SQLite.",
                        },
                    ],
                    "recommendation": "json",
                    "basis": "Brief reserves storage backend choice to maintainer.",
                    "needs": "maintainer",
                }
            ],
        )
        return 0, ""

    launcher, _ = _make_scripted_launcher(_conflict_handler)
    res = synth_synthesis.run_synthesis(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="conf",
        base_slug="conf-spec",
        kind="spec",
        sources=[src_a, src_b],
        synthesizer=_make_participant("alpha"),
        brief_text="# Brief\n- B-1: Choose storage format\n",
        obligations=obs,
        source_commit=commit,
        subprocess_launcher=launcher,
        sleep_fn=lambda _s: None,
    )
    assert len(res.maintainer_conflicts) == 1
    assert res.maintainer_conflicts[0]["id"] == "X-1"
    assert res.run_state == "waiting-for-human"
    assert res.waiting_reason == "decision-needed"
    state_doc = synth_state.load_run_state(run_dir)
    assert state_doc["state"] == "waiting-for-human"
    assert state_doc["reason"] == "decision-needed"


def test_v03_thorough_verify_at_most_once_reopens_caps_and_upgrades_capped_unverified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-31, R-48: thorough verify runs at most once, upgrades capped-unverified to converged
    when clean, appends vs publishes separate assessment, and reopens synth-refine when cap
    allows (else marks capped-open)."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    obs = [synth_freeze.BriefObligation("B-1", "Objectives", "Verify behavior", 1)]
    merged_body = "# Spec\n\n## Core\n\n- R-1: Verified requirement.\n"

    src_a = synth_synthesis.SynthesisSource(
        doc_id6="va0001",
        source_kind="candidate",
        revision=0,
        body=merged_body,
        rev0_sha256=synth_state.sha256_text(merged_body),
        participant_label="alpha",
        ace="opencode",
        model_token="opus55high",
        model_id="anthropic/claude-opus-4-6",
    )
    src_b = synth_synthesis.SynthesisSource(
        doc_id6="vb0002",
        source_kind="candidate",
        revision=0,
        body=merged_body,
        rev0_sha256=synth_state.sha256_text(merged_body),
        participant_label="beta",
        ace="opencode",
        model_token=_SOL_VOCAB,
        model_id="openai/gpt-6.1-sol",
    )
    beta = _make_participant(
        "beta", model_id="openai/gpt-6.1-sol", model_token=_SOL_VOCAB
    )
    gamma = _make_participant(
        "gamma",
        runner="agy",
        model_id="gemini-3.8-flash-high",
        model_token="gemini38flashhigh",
    )

    # Case 1: Clean verify upgrades capped-unverified -> converged AND enforces at-most-once
    run1, dir1 = synth_state.create_run_dir(
        repo, set_id="verclean", kind="spec", state="running"
    )
    comp1 = repo / ".aw" / "records" / "research" / "active" / "verclean.data"
    _bootstrap_companion(
        comp1,
        run_id=run1,
        set_id="verclean",
        kind="spec",
        commit=commit,
        obligations=obs,
    )
    spec1 = synth_state.publish_working_spec(
        repo,
        dir1,
        set_id="verclean",
        slug="vc-spec",
        title="VC Spec",
        body=merged_body,
        companion_dir=comp1,
    )
    lmap1 = synth_synthesis.assign_blind_labels([src_a, src_b], run_id=run1)

    def _clean_verify(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        _write_outbox_response(outbox, meta=meta, stage="verify", findings=[])
        return 0, ""

    launcher_clean, calls_clean = _make_scripted_launcher(_clean_verify)
    v1 = synth_synthesis.run_verify_dispatch(
        repo,
        dir1,
        companion_dir=comp1,
        set_id="verclean",
        base_slug="vc-spec",
        working_doc_id6=spec1.id6,
        working_doc_kind="spec",
        working_doc_body=merged_body,
        working_doc_revision=2,
        working_doc_coverage={"B-1": ["#core"]},
        matrix_body="# Matrix\n",
        label_map=lmap1,
        verify_participant=gamma,
        synth_refine_reviewer_label="beta",
        synth_refine_assessment_id6=None,
        synth_refine_loop_outcome="capped-unverified",
        synth_refine_iterations=2,
        synth_refine_cap=2,
        brief_text="# Brief\n- B-1: Verify behavior\n",
        obligations=obs,
        source_commit=commit,
        subprocess_launcher=launcher_clean,
        sleep_fn=lambda _s: None,
    )
    assert v1.ran is True
    assert v1.already_ran is False
    assert v1.appended_to_synth_assessment is False
    assert v1.final_loop_outcome == "converged"
    assert v1.promoted_from_capped_unverified is True

    # Calling verify a second time on the same run MUST NOT run again (at most once per run)
    v1_second = synth_synthesis.run_verify_dispatch(
        repo,
        dir1,
        companion_dir=comp1,
        set_id="verclean",
        base_slug="vc-spec",
        working_doc_id6=spec1.id6,
        working_doc_kind="spec",
        working_doc_body=merged_body,
        working_doc_revision=2,
        working_doc_coverage={"B-1": ["#core"]},
        matrix_body="# Matrix\n",
        label_map=lmap1,
        verify_participant=gamma,
        synth_refine_reviewer_label="beta",
        synth_refine_assessment_id6=None,
        synth_refine_loop_outcome="converged",
        synth_refine_iterations=2,
        synth_refine_cap=2,
        brief_text="# Brief\n- B-1: Verify behavior\n",
        obligations=obs,
        source_commit=commit,
        subprocess_launcher=launcher_clean,
        sleep_fn=lambda _s: None,
    )
    assert v1_second.ran is False
    assert v1_second.already_ran is True
    assert len(calls_clean) == 1

    # Case 2: Material verify finding when cap allows -> reopens synth-refine & appends to shared assessment
    run2, dir2 = synth_state.create_run_dir(
        repo, set_id="verreopen", kind="spec", state="running"
    )
    comp2 = repo / ".aw" / "records" / "research" / "active" / "verreopen.data"
    _bootstrap_companion(
        comp2,
        run_id=run2,
        set_id="verreopen",
        kind="spec",
        commit=commit,
        obligations=obs,
    )
    spec2 = synth_state.publish_working_spec(
        repo,
        dir2,
        set_id="verreopen",
        slug="vr-spec",
        title="VR Spec",
        body=merged_body,
        companion_dir=comp2,
    )
    shared_ass = synth_state.publish_research_record(
        repo,
        dir2,
        set_id="verreopen",
        kind="assessment",
        slug="vr-synth-review",
        summary="Synth-refine assessment",
        body="# Assessment\n",
        run_role="assessment",
        participant="beta",
        ace="opencode",
        model="gpt61solmedium",
        assessment_subject=spec2.id6,
        companion_dir=comp2,
        target_status="active",
    )
    lmap2 = synth_synthesis.assign_blind_labels([src_a, src_b], run_id=run2)

    def _finding_verify(
        meta: Dict[str, Any], outbox: Path, _argv: Sequence[str], _idx: int
    ) -> Tuple[int, str]:
        _write_outbox_response(
            outbox,
            meta=meta,
            stage="verify",
            findings=[
                {
                    "id": "new-1",
                    "severity": "high",
                    "class": "completeness",
                    "affects": ["B-1", "M-1"],
                    "evidence": "Adopted item from M-1 was dropped in working spec.",
                    "remedy": "Restore adopted item.",
                    "disposition": "open",
                }
            ],
        )
        return 0, ""

    launcher_find, _ = _make_scripted_launcher(_finding_verify)
    v2 = synth_synthesis.run_verify_dispatch(
        repo,
        dir2,
        companion_dir=comp2,
        set_id="verreopen",
        base_slug="vr-spec",
        working_doc_id6=spec2.id6,
        working_doc_kind="spec",
        working_doc_body=merged_body,
        working_doc_revision=1,
        working_doc_coverage={"B-1": ["#core"]},
        matrix_body="# Matrix\n",
        label_map=lmap2,
        verify_participant=beta,
        synth_refine_reviewer_label="beta",
        synth_refine_assessment_id6=shared_ass.id6,
        synth_refine_loop_outcome="converged",
        synth_refine_iterations=1,
        synth_refine_cap=3,  # cap allows reopening
        brief_text="# Brief\n- B-1: Verify behavior\n",
        obligations=obs,
        source_commit=commit,
        subprocess_launcher=launcher_find,
        sleep_fn=lambda _s: None,
    )
    assert v2.ran is True
    assert v2.appended_to_synth_assessment is True
    assert v2.assessment_id6 == shared_ass.id6
    assert v2.reopen_synth_refine is True
    assert len(v2.open_material_findings) == 1

    # Case 3: Material verify finding when cap is exhausted -> capped-open with Section 6.4.3 block
    run3, dir3 = synth_state.create_run_dir(
        repo, set_id="vercap", kind="spec", state="running"
    )
    comp3 = repo / ".aw" / "records" / "research" / "active" / "vercap.data"
    _bootstrap_companion(
        comp3, run_id=run3, set_id="vercap", kind="spec", commit=commit, obligations=obs
    )
    spec3 = synth_state.publish_working_spec(
        repo,
        dir3,
        set_id="vercap",
        slug="vk-spec",
        title="VK Spec",
        body=merged_body,
        companion_dir=comp3,
    )
    lmap3 = synth_synthesis.assign_blind_labels([src_a, src_b], run_id=run3)
    v3 = synth_synthesis.run_verify_dispatch(
        repo,
        dir3,
        companion_dir=comp3,
        set_id="vercap",
        base_slug="vk-spec",
        working_doc_id6=spec3.id6,
        working_doc_kind="spec",
        working_doc_body=merged_body,
        working_doc_revision=3,
        working_doc_coverage={"B-1": ["#core"]},
        matrix_body="# Matrix\n",
        label_map=lmap3,
        verify_participant=gamma,
        synth_refine_reviewer_label="beta",
        synth_refine_assessment_id6=None,
        synth_refine_loop_outcome="converged",
        synth_refine_iterations=3,
        synth_refine_cap=3,  # cap exhausted!
        brief_text="# Brief\n- B-1: Verify behavior\n",
        obligations=obs,
        source_commit=commit,
        subprocess_launcher=launcher_find,
        sleep_fn=lambda _s: None,
    )
    assert v3.ran is True
    assert v3.reopen_synth_refine is False
    assert v3.final_loop_outcome == "capped-open"
    assert v3.warning_block is not None
    assert "! CAPPED" in v3.warning_block
    assert (
        "These findings were NOT fixed. The document is not clean." in v3.warning_block
    )


def test_verification_edge_cases_dp_split_blank_status_blind_id_leak_and_verify_wall_clock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Edge cases: smallest-k DP partitioning across 3 headings, blank unit status refusal,
    open deterministic finding deduplication, base_revision oscillation reporting,
    candidate doc_id6/antigravity leak detection, and verify pre-launch wall-clock cap."""
    # 1. 3 headings (7 + 7 + 6 = 20 obs, small task -> max 12/unit) MUST produce smallest k=2
    obs_3h = [
        synth_freeze.BriefObligation(
            f"B-{i}",
            "SecA" if i <= 7 else ("SecB" if i <= 14 else "SecC"),
            f"Obligation {i}",
            i,
        )
        for i in range(1, 21)
    ]
    small_budget = synth_budget.ParticipantBudget(
        label="gem",
        max_input_tokens=60000,
        max_output_tokens=8000,
        reserve_fraction=0.5,
        task_size="small",
        sources={"task_size": "flag"},
    )
    plan_3h = synth_loops.partition_obligations_into_units(
        obs_3h, small_budget, shared_brief_bytes=400, doc_id6="dp12ab"
    )
    assert len(plan_3h.units) == 2
    assert all(len(u.obligations) <= 12 for u in plan_3h.units)

    # 2. Blank status in unit-index.json fails unit-missing
    comp = tmp_path / "comp"
    synth_loops.write_unit_output(comp, doc_id6="st12ab", unit_id="u01", body="## A\n")
    synth_state.atomic_write_json(
        comp / "units" / "st12ab-index.json",
        {
            "synth_schema": 1,
            "run_id": "run-st",
            "doc_id6": "st12ab",
            "participant": "gem",
            "units": [
                {
                    "unit_id": "u01",
                    "obligations": ["B-1"],
                    "path": "units/st12ab-u01.md",
                    "status": "",
                }
            ],
        },
    )
    with pytest.raises(synth_loops.SynthLoopError) as blank_exc:
        synth_loops.assemble_split_units(
            comp,
            doc_id6="st12ab",
            expected_obligation_ids=["B-1"],
            unit_coverages={"u01": {"B-1": ["#a"]}},
        )
    assert blank_exc.value.code == "unit-missing"

    # 3. Open deterministic finding deduplication & base_revision oscillation reporting
    repo, _commit = _init_migrated_repo(tmp_path, monkeypatch)
    ledger = synth_loops.FindingsLedger(run_id="run-dedup")
    det_f = {
        "id": "det-coverage",
        "severity": "high",
        "class": "completeness",
        "affects": ["B-1"],
        "evidence": "Missing coverage for B-1.",
        "remedy": "Add coverage.",
        "disposition": "open",
    }
    n1, r1, _ = synth_loops.merge_review_findings_into_ledger(
        ledger,
        doc_id6="dd12ab",
        proposed_findings=[det_f],
        iteration=1,
        actor="deterministic-check",
        repo_root=repo,
        deduplicate_open=True,
    )
    n2, r2, _ = synth_loops.merge_review_findings_into_ledger(
        ledger,
        doc_id6="dd12ab",
        proposed_findings=[det_f],
        iteration=2,
        actor="deterministic-check",
        repo_root=repo,
        deduplicate_open=True,
    )
    assert len(n1) == 1 and len(r1) == 0
    assert len(n2) == 0 and len(r2) == 0
    assert len(ledger.for_doc("dd12ab")) == 1

    osc = synth_loops.detect_section_oscillation(
        ["## Sec\nA\n", "## Sec\nB\n", "## Sec\nA\n"],
        base_revision=1,
    )
    assert osc is not None
    assert osc["revision"] == 3
    assert osc["restored_from"] == 1

    # 4. verify_blind_input_directory catches leaked candidate doc_id6 and "antigravity"
    leak_dir = tmp_path / "blind-leak"
    leak_dir.mkdir(parents=True, exist_ok=True)
    src = synth_synthesis.SynthesisSource(
        doc_id6="zz99yy",
        source_kind="candidate",
        revision=0,
        body="# Spec\n",
        rev0_sha256="0" * 64,
        participant_label="alpha",
        ace="agy",
        model_token="gemini38flashhigh",
        model_id="gemini-3.8-flash-high",
    )
    (leak_dir / "candidate-A.md").write_text(
        "Leaked zz99yy from antigravity.\n", encoding="utf-8"
    )
    with pytest.raises(synth_synthesis.SynthSynthesisError) as leak_exc:
        synth_synthesis.verify_blind_input_directory(leak_dir, sources=[src])
    assert leak_exc.value.code == "blind-packet-leak"
    leak_msgs = " ".join(leak_exc.value.detail["leaks"])
    assert "zz99yy" in leak_msgs
    assert "antigravity" in leak_msgs

    # 5. run_verify_dispatch respects already-exceeded wall_clock before launching
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="verwc", kind="spec", state="running"
    )
    now = [0.0]
    wc = synth_loops.ActiveWallClock(max_seconds=10.0, clock_fn=lambda: now[0])
    now[0] = 15.0
    lmap = synth_synthesis.assign_blind_labels([src], run_id=run_id)
    vres = synth_synthesis.run_verify_dispatch(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="verwc",
        base_slug="vwc",
        working_doc_id6="wk12ab",
        working_doc_kind="spec",
        working_doc_body="# Spec\n",
        working_doc_revision=0,
        working_doc_coverage=None,
        matrix_body="# Matrix\n",
        label_map=lmap,
        verify_participant=_make_participant("beta"),
        synth_refine_reviewer_label="beta",
        synth_refine_assessment_id6=None,
        synth_refine_loop_outcome="capped-unverified",
        synth_refine_iterations=1,
        synth_refine_cap=2,
        brief_text="# Brief\n",
        obligations=[],
        source_commit="0" * 40,
        wall_clock=wc,
    )
    assert vres.ran is False
    assert vres.run_state == "capped"
    assert vres.stop_reason == "max-seconds"
    assert synth_state.load_run_state(run_dir)["state"] == "capped"


# ==================================================================================================
# Multi-synthesizer alternative syntheses, blind selector, and candidate-level matrix attachment
# ==================================================================================================


def test_run_alternative_syntheses_blind_isolation_resume_and_archive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-01: run_alternative_syntheses publishes isolated alternative-synthesis records,
    archives draft matrices in <C>/alternatives/, skips existing alternatives on resume,
    and reconstructs full state via load_alternative_synthesis_from_disk."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="msyn01", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "msyn01.data"
    obs = [synth_freeze.BriefObligation("B-1", "Core", "Enforce isolation", 1)]
    _bootstrap_companion(
        comp,
        run_id=run_id,
        set_id="msyn01",
        kind="spec",
        commit=commit,
        obligations=obs,
    )

    body_a = "# Candidate A\n\n## Core\n\n- R-10: Isolate each dispatch cleanly.\n"
    body_b = "# Candidate B\n\n## Core\n\n- R-20: Bound retry counts strictly.\n"
    src_a = synth_synthesis.SynthesisSource(
        doc_id6="11aaa-aaa11",
        source_kind="candidate",
        revision=0,
        body=body_a,
        rev0_sha256=synth_state.sha256_text(body_a),
        participant_label="alpha",
        ace="opencode",
        model_token="opus55high",
        model_id="anthropic/claude-opus-4-6",
        identity_class="confirmed",
        filename="cand-alpha.md",
    )
    src_b = synth_synthesis.SynthesisSource(
        doc_id6="22bbb-bbb22",
        source_kind="candidate",
        revision=0,
        body=body_b,
        rev0_sha256=synth_state.sha256_text(body_b),
        participant_label="beta",
        ace="opencode",
        model_token=_SOL_VOCAB,
        model_id="openai/gpt-6.1-sol",
        identity_class="confirmed",
        filename="cand-beta.md",
    )

    alpha = _make_participant(
        "alpha", model_id="anthropic/claude-opus-4-6", model_token="opus55high"
    )
    beta = _make_participant(
        "beta", model_id="openai/gpt-6.1-sol", model_token=_SOL_VOCAB
    )

    launched_dids: List[Tuple[str, str]] = []
    published_callbacks: List[str] = []

    def _launcher(
        argv: Sequence[str], *, cwd: Path, env: Mapping[str, str]
    ) -> _ScriptedPopen:
        prompt_text = ""
        if "--file" in argv:
            prompt_text = (cwd / argv[argv.index("--file") + 1]).read_text(
                encoding="utf-8"
            )
        meta = _extract_prompt_metadata(prompt_text)
        did = meta["dispatch"]
        part = cwd.name[len(f"synth-{run_id}-") :].split("-")[0]
        launched_dids.append((part, did))

        inputs_dir = cwd / ".aw" / "state" / "synth-inputs" / did
        manifest = json.loads(
            (inputs_dir / "manifest.json").read_text(encoding="utf-8")
        )
        # Neither synthesizer sees another synthesizer's output (only candidates A, B)
        assert sorted(c["label"] for c in manifest["candidates"]) == ["A", "B"]

        rows: List[Dict[str, Any]] = []
        idx = 1
        for entry in manifest["candidates"]:
            lbl = entry["label"]
            txt = (inputs_dir / entry["file"]).read_text(encoding="utf-8")
            for line in txt.splitlines():
                s = line.strip()
                if s.startswith("## ") or "- R-" in s:
                    rows.append(
                        {
                            "id": f"M-{idx}",
                            "topic": f"Row {idx}",
                            "sources": [{"ref": f"{lbl}@r0#core", "quote": s}],
                            "relation": "same",
                            "disposition": "adopted",
                            "target": "#core",
                            "origin": "candidate",
                            "rationale": f"Synthesized by {part} variant.",
                        }
                    )
                    idx += 1
        merged = (
            f"# Synthesis Proposal ({part})\n\n"
            "## Core\n\n"
            f"- R-10: Isolate each dispatch cleanly ({part} framing).\n"
            "- R-20: Bound retry counts strictly.\n"
        )
        outbox = cwd / meta["outbox_rel"]
        _write_outbox_response(
            outbox,
            meta=meta,
            stage="synthesize-spec",
            doc_filename="merged.md",
            doc_body=merged,
            coverage={"B-1": ["#core"]},
            matrix=rows,
            conflicts=[],
        )
        return _ScriptedPopen()

    res = synth_synthesis.run_alternative_syntheses(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="msyn01",
        base_slug="iso-spec",
        kind="spec",
        sources=[src_a, src_b],
        synthesizers=[alpha, beta],
        all_participants=[alpha, beta],
        brief_text="# Brief\n- B-1: Enforce isolation\n",
        obligations=obs,
        source_commit=commit,
        concurrency=2,
        on_alternative_published=lambda alt: published_callbacks.append(alt.id6),
        subprocess_launcher=_launcher,
        sleep_fn=lambda _s: None,
        run_id=run_id,
    )

    assert len(res.alternatives) == 2
    assert [a.participant for a in res.alternatives] == ["alpha", "beta"]
    assert sorted(d for _, d in launched_dids) == ["d001", "d002"]
    assert len(published_callbacks) == 2
    assert (run_dir / synth_synthesis.BLIND_LABEL_MAP_FILENAME).is_file()
    assert not (comp / synth_synthesis.BLIND_LABEL_MAP_FILENAME).exists()

    ctx = artifact_meta.legacy_context(repo)
    for alt in res.alternatives:
        st = artifact_meta.read(alt.id6, project_context=ctx)
        assert st.fields.get("run_role") == "alternative-synthesis"
        assert st.fields.get("participant") == alt.participant
        assert (comp / "revisions" / f"{alt.id6}-r00.md").is_file()
        mat_json = comp / "alternatives" / f"{alt.id6}-matrix.json"
        mat_md = comp / "alternatives" / f"{alt.id6}-matrix.md"
        assert mat_json.is_file()
        assert mat_md.is_file()
        saved = json.loads(mat_json.read_text(encoding="utf-8"))
        for key in (
            "id6",
            "participant",
            "dispatch_id",
            "ace",
            "model_token",
            "identity_class",
            "isolation",
            "restored_matrix",
            "coverage",
            "conflicts",
            "maintainer_conflicts",
            "same_model_warnings",
            "model_diversity",
        ):
            assert key in saved

        reloaded = synth_synthesis.load_alternative_synthesis_from_disk(comp, alt.id6)
        assert reloaded is not None
        assert reloaded.id6 == alt.id6
        assert reloaded.participant == alt.participant
        assert reloaded.restored_matrix == alt.restored_matrix
        assert reloaded.merged_body.strip() == alt.merged_body.strip()

    # No competing reconciliation-report record was published
    replayed = synth_state.replay_run_state(run_dir)
    assert not any(
        r.get("kind") == "reconciliation-report" for r in replayed.records.values()
    )

    # Resume with existing_alternatives=[alpha] skips alpha and dispatches ONLY beta
    launched_dids.clear()
    res_resume = synth_synthesis.run_alternative_syntheses(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="msyn01",
        base_slug="iso-spec",
        kind="spec",
        sources=[src_a, src_b],
        synthesizers=[alpha, beta],
        all_participants=[alpha, beta],
        brief_text="# Brief\n- B-1: Enforce isolation\n",
        obligations=obs,
        source_commit=commit,
        existing_alternatives=[res.alternatives[0]],
        dispatch_id_seq=synth_loops.DispatchIdSequence(3),
        subprocess_launcher=_launcher,
        sleep_fn=lambda _s: None,
        run_id=run_id,
    )
    assert [p for p, _ in launched_dids] == ["beta"]
    assert res_resume.alternatives[0].id6 == res.alternatives[0].id6
    assert res_resume.alternatives[1].id6 != res.alternatives[1].id6


def test_run_synthesis_selector_blind_scrubbing_agy_and_provenance_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-01: run_synthesis_selector scrubs all synthesizer identities, filenames, and alt id6s
    (for oc and agy), retries provenance-invalid unselected_notes/quotes/anchors, and publishes
    the selector's rationale as a tracked assessment record."""
    repo, commit = _init_migrated_repo(tmp_path, monkeypatch)
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="msel01", kind="spec", state="running"
    )
    comp = repo / ".aw" / "records" / "research" / "active" / "msel01.data"
    obs = [synth_freeze.BriefObligation("B-1", "Core", "Pick best synthesis", 1)]
    _bootstrap_companion(
        comp,
        run_id=run_id,
        set_id="msel01",
        kind="spec",
        commit=commit,
        obligations=obs,
    )

    alt1 = synth_synthesis.AlternativeSynthesis(
        id6="ab12cd",
        participant="alpha",
        dispatch_id="d001",
        merged_body=(
            "# Alpha Draft\n\n"
            "## Architecture\n\n"
            "Use bounded worker pools with explicit lease ownership.\n"
        ),
        coverage={"B-1": ["#architecture"]},
        matrix=(),
        restored_matrix=(),
        conflicts=(),
        maintainer_conflicts=(),
        same_model_warnings=(),
        model_diversity="2 of 2",
        distinct_models=2,
        total_candidates=2,
        ace="opencode",
        model_token="opus55high",
        model_id="anthropic/claude-opus-4-6",
        identity_class="confirmed",
        isolation="enforced",
        filename="20261224-msel01-01-ab12cd-spec.opencode.opus55high.source-draft.md",
    )
    alt2 = synth_synthesis.AlternativeSynthesis(
        id6="ef34gh",
        participant="beta",
        dispatch_id="d002",
        merged_body=(
            "# Beta Draft\n\n"
            "## Architecture\n\n"
            "Use single-threaded serial dispatch without leasing.\n"
        ),
        coverage={"B-1": ["#architecture"]},
        matrix=(),
        restored_matrix=(),
        conflicts=(),
        maintainer_conflicts=(),
        same_model_warnings=(),
        model_diversity="2 of 2",
        distinct_models=2,
        total_candidates=2,
        ace="opencode",
        model_token=_SOL_VOCAB,
        model_id="openai/gpt-6.1-sol",
        identity_class="confirmed",
        isolation="enforced",
        filename="20261224-msel01-02-ef34gh-spec.opencode.gpt61solmedium.source-draft.md",
    )

    alpha = _make_participant(
        "alpha", model_id="anthropic/claude-opus-4-6", model_token="opus55high"
    )
    beta = _make_participant(
        "beta", model_id="openai/gpt-6.1-sol", model_token=_SOL_VOCAB
    )
    selector_agy = _make_participant(
        "gamma",
        runner="agy",
        model_id="gemini-3.8-flash-high",
        model_token="gemini38flashhigh",
    )

    attempt_counter = {"n": 0}
    captured_prompt: List[str] = []

    def _selector_launcher(
        argv: Sequence[str], *, cwd: Path, env: Mapping[str, str]
    ) -> _ScriptedPopen:
        attempt_counter["n"] += 1
        prompt_text = argv[argv.index("-p") + 1] if "-p" in argv else ""
        captured_prompt.append(prompt_text)
        meta = _extract_prompt_metadata(prompt_text)
        did = meta["dispatch"]

        # Verify agy staged input paths are worktree-relative under .aw/state/synth-inputs/<did>/
        assert f".aw/state/synth-inputs/{did}/brief.md" in prompt_text
        assert f".aw/state/synth-inputs/{did}/obligations.md" in prompt_text
        assert f".aw/state/synth-inputs/{did}/alternatives.md" in prompt_text

        # Verify zero sensitive tokens leaked into staged selector inputs
        inputs_dir = cwd / ".aw" / "state" / "synth-inputs" / did
        combined_inputs = "\n".join(
            p.read_text(encoding="utf-8")
            for p in sorted(inputs_dir.rglob("*"))
            if p.is_file()
        )
        for forbidden in (
            "alpha",
            "beta",
            "opencode",
            "opus55high",
            _SOL_VOCAB,
            "ab12cd",
            "ef34gh",
            "claude-opus-4-6",
            "gpt-6.1-sol",
        ):
            assert forbidden not in combined_inputs

        outbox = cwd / meta["outbox_rel"]
        outbox.mkdir(parents=True, exist_ok=True)
        # Attempt 1: bad unselected_notes (names selected label + bad anchor + non-verbatim quote) -> provenance-invalid retry!
        if attempt_counter["n"] == 1:
            sel_payload = {
                "selected": "S-A",
                "rationale": "S-A has stronger leasing semantics.",
                "needs": "none",
                "recommendation": None,
                "unselected_notes": [
                    {
                        "label": "S-B",
                        "topic": "Leasing",
                        "quote": "This fabricated quote does not exist anywhere.",
                        "anchor": "#nonexistent-heading",
                        "rationale": "Omitted lease semantics.",
                    }
                ],
            }
        else:
            # Read actual S-B body to emit a valid verbatim quote and valid anchor
            sb_body = (inputs_dir / "alternative-S-B.md").read_text(encoding="utf-8")
            sb_quote = (
                "Use single-threaded serial dispatch without leasing."
                if "single-threaded" in sb_body
                else "Use bounded worker pools with explicit lease ownership."
            )
            sel_payload = {
                "selected": "S-A",
                "rationale": "S-A satisfies the concurrency and leasing requirements.",
                "needs": "none",
                "recommendation": None,
                "unselected_notes": [
                    {
                        "label": "S-B",
                        "topic": "Concurrency design",
                        "quote": sb_quote,
                        "anchor": "#architecture",
                        "rationale": "Less suitable architecture for parallel workers.",
                    }
                ],
            }
        envelope = {
            "synth_outcome": 1,
            "run": meta["run"],
            "dispatch": did,
            "stage": "select-synthesis",
            "input_digest": meta["input_digest"],
            "documents": [],
            "findings": [],
            "selection": sel_payload,
        }
        (outbox / "outcome.json").write_text(
            json.dumps(envelope, indent=2), encoding="utf-8"
        )
        return _ScriptedPopen()

    sel_dec = synth_synthesis.run_synthesis_selector(
        repo,
        run_dir,
        companion_dir=comp,
        set_id="msel01",
        base_slug="iso-spec",
        kind="spec",
        alternatives=[alt1, alt2],
        selector=selector_agy,
        all_participants=[alpha, beta, selector_agy],
        brief_text="# Brief\n- B-1: Pick best synthesis\n",
        obligations=obs,
        source_commit=commit,
        retry_budget=2,
        subprocess_launcher=_selector_launcher,
        sleep_fn=lambda _s: None,
        run_id=run_id,
    )

    assert attempt_counter["n"] == 2  # Retried once on provenance-invalid!
    assert sel_dec.selected_blind_label == "S-A"
    assert sel_dec.selected_id6 in ("ab12cd", "ef34gh")
    assert sel_dec.assessment_record is not None
    assert (run_dir / synth_synthesis.SELECTOR_LABEL_MAP_FILENAME).is_file()
    assert not (comp / synth_synthesis.SELECTOR_LABEL_MAP_FILENAME).exists()

    ctx = artifact_meta.legacy_context(repo)
    ass_st = artifact_meta.read(sel_dec.assessment_record.id6, project_context=ctx)
    assert ass_st.fields.get("research_kind") == "assessment"
    assert ass_st.fields.get("ace") == "agy"
    assert ass_st.fields.get("model") == "gemini38flashhigh"


def test_attach_unselected_syntheses_to_matrix_and_verify_scrubbing(
    tmp_path: Path,
) -> None:
    """V-01: POST_SELECTION_MATRIX_ORIGINS vs raw MATRIX_ORIGINS, non-colliding M-<n>
    candidate-level rows with deterministic quote/anchor fallbacks, extended matrix rendering,
    and leak-free thorough verify blind scrubbing."""
    assert "alternative-synthesis" in synth_synthesis.POST_SELECTION_MATRIX_ORIGINS
    assert "alternative-synthesis" not in synth_synthesis.MATRIX_ORIGINS

    # Raw synthesizer provenance MUST still reject origin='alternative-synthesis'
    src_a = synth_synthesis.SynthesisSource(
        doc_id6="11aaa-aaa11",
        source_kind="candidate",
        revision=0,
        body="# A\n\n## Core\n\n- R-01: Alpha rule.\n",
        rev0_sha256="a" * 64,
        participant_label="alpha",
        ace="opencode",
        model_token="opus55high",
        model_id="anthropic/claude-opus-4-6",
        identity_class="confirmed",
    )
    src_b = synth_synthesis.SynthesisSource(
        doc_id6="22bbb-bbb22",
        source_kind="candidate",
        revision=0,
        body="# B\n\n## Core\n\n- R-02: Beta rule.\n",
        rev0_sha256="b" * 64,
        participant_label="beta",
        ace="opencode",
        model_token=_SOL_VOCAB,
        model_id="openai/gpt-6.1-sol",
        identity_class="confirmed",
    )
    lmap = synth_synthesis.assign_blind_labels([src_a, src_b], run_id="run-mat01")
    with pytest.raises(synth_synthesis.SynthSynthesisError) as raw_exc:
        synth_synthesis.validate_synthesis_provenance(
            matrix=[
                {
                    "id": "M-1",
                    "topic": "Disallowed raw origin",
                    "sources": [{"ref": "A@r0#core", "quote": "- R-01: Alpha rule."}],
                    "relation": "conflict",
                    "disposition": "rejected",
                    "target": None,
                    "origin": "alternative-synthesis",
                    "rationale": "Should not be allowed in raw synthesizer output.",
                }
            ],
            merged_text="# Merged\n\n## Core\n\n- R-01: Alpha rule.\n",
            coverage={"B-1": ["#core"]},
            label_map=lmap,
            obligation_ids=["B-1"],
        )
    assert raw_exc.value.code == "provenance-invalid"

    # Attach unselected synthesis with NO unselected_notes (maintainer decide fallback)
    sel_body = "# Selected Spec\n\n## Core\n\n- R-01: Selected rule only.\n"
    unsel_body = (
        "# Unselected Spec\n\n"
        "## Fallback Section\n\n"
        "Unselected synthesis proposed an alternate storage engine.\n"
    )
    sel_alt = synth_synthesis.AlternativeSynthesis(
        id6="41sel-aaa11",
        participant="alpha",
        dispatch_id="d001",
        merged_body=sel_body,
        coverage={"B-1": ["#core"]},
        matrix=(),
        restored_matrix=(
            {
                "id": "M-3",
                "topic": "Core rule",
                "sources": [
                    {"ref": "11aaa-aaa11@r0#core", "quote": "- R-01: Alpha rule."}
                ],
                "relation": "same",
                "disposition": "adopted",
                "target": "#core",
                "origin": "candidate",
                "rationale": "Adopted from candidate A.",
            },
        ),
        conflicts=(),
        maintainer_conflicts=(),
        same_model_warnings=(),
        model_diversity="2 of 2",
        distinct_models=2,
        total_candidates=2,
        ace="opencode",
        model_token="opus55high",
        identity_class="confirmed",
        isolation="enforced",
    )
    unsel_alt = synth_synthesis.AlternativeSynthesis(
        id6="42uns-bbb22",
        participant="beta",
        dispatch_id="d002",
        merged_body=unsel_body,
        coverage={"B-1": ["#fallback-section"]},
        matrix=(),
        restored_matrix=(),
        conflicts=(),
        maintainer_conflicts=(),
        same_model_warnings=(),
        model_diversity="2 of 2",
        distinct_models=2,
        total_candidates=2,
        ace="opencode",
        model_token=_SOL_VOCAB,
        identity_class="confirmed",
        isolation="enforced",
    )

    attached = synth_synthesis.attach_unselected_syntheses_to_matrix(
        sel_alt.restored_matrix,
        selected=sel_alt,
        unselected=[unsel_alt],
        selection_decision=None,
        fallback_rationale="Maintainer preferred alpha's leasing model.",
    )
    assert len(attached) == 2
    alt_row = attached[1]
    assert alt_row["id"] == "M-4"  # Strictly above existing M-3
    assert alt_row["origin"] == "alternative-synthesis"
    assert alt_row["relation"] == "conflict"
    assert alt_row["disposition"] == "rejected"
    assert alt_row["target"] is None
    assert alt_row["rationale"] == "Maintainer preferred alpha's leasing model."
    assert len(alt_row["sources"]) == 1
    assert alt_row["sources"][0]["ref"] == "42uns-bbb22@r0#fallback-section"
    q_text = alt_row["sources"][0]["quote"]
    assert len(q_text) <= synth_synthesis.MAX_QUOTE_CHARS
    assert q_text in synth_synthesis.normalize_quote(unsel_body)
    # Selected body untouched by unselected text
    assert "alternate storage engine" not in sel_alt.merged_body

    # Extended matrix rendering includes Alternative syntheses table; single-synthesizer omits it
    single_md = synth_synthesis.render_matrix_markdown(
        restored_matrix=sel_alt.restored_matrix,
        conflicts=(),
        label_map=lmap,
        coverage=sel_alt.coverage,
        obligation_ids=["B-1"],
        run_id="run-mat01",
        model_diversity="2 of 2",
    )
    assert "## Alternative syntheses (candidate-level sources)" not in single_md

    multi_md = synth_synthesis.render_matrix_markdown(
        restored_matrix=attached,
        conflicts=(),
        label_map=lmap,
        coverage=sel_alt.coverage,
        obligation_ids=["B-1"],
        run_id="run-mat01",
        model_diversity="2 of 2",
        alternative_syntheses=[
            sel_alt.to_metadata_dict(),
            unsel_alt.to_metadata_dict(),
        ],
        selected_alternative_id6=sel_alt.id6,
    )
    assert "## Alternative syntheses (candidate-level sources)" in multi_md
    assert "selected" in multi_md
    assert "unselected (candidate-level source)" in multi_md

    # Thorough-mode verify blind scrubbing on extended matrix succeeds with ZERO blind-packet-leak!
    alpha_h = _make_participant(
        "alpha", model_id="anthropic/claude-opus-4-6", model_token="opus55high"
    )
    beta_h = _make_participant(
        "beta", model_id="openai/gpt-6.1-sol", model_token=_SOL_VOCAB
    )
    pkt = synth_synthesis.build_blind_input_packet(
        tmp_path / "verify-blind",
        label_map=lmap,
        brief_text="# Brief\n- B-1: Core.\n",
        obligations_text="- B-1: Core.\n",
        participants=[alpha_h, beta_h],
        matrix_text=multi_md,
        working_doc_text=sel_body,
    )
    assert "matrix.md" in pkt.files
    assert "opus55high" not in pkt.files["matrix.md"]
    assert _SOL_VOCAB not in pkt.files["matrix.md"]
