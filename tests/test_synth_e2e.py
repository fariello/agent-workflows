"""Whole-Set end-to-end (E2E) CLI tests for ``aw synth`` (Set ``awsynth``, spec ``37jip-mej96``).

Validates IPD ``43fuv-pec81`` (Order 13) across all twelve code children through the real
``aw`` CLI parser, command dispatchers, stage engine, refinement loops, research evidence
engine, crash-safe journaled finalizer, and metadata/attention/viewer checks using scripted
OpenCode (``oc``) and Antigravity (``agy``) Agent Coding Environment (ACE) doubles.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import pytest

from agent_workflows import (
    agent_schema,
    artifact_meta,
    check_engine,
    cli,
    project_context,
    research_contract,
    research_index,
    storage,
    synth_budget,
    synth_config,
    synth_dispatch,
    synth_finalize,
    synth_research,
    synth_state,
    synth_templates,
)
from tests import support

# Per-test @pytest.mark.core on 1 fast behavioral invariant (AC-107 help/epilogs, ~0.01s)
# per AGENTS.md Core-Tier Marker Authoring (matching sibling Order 11 test_synth_finalize.py)
# because every synth_*.py module already has dedicated core-tier coverage from Orders 01-12
# and bare `python3 -m pytest` enforces a 30.00s wall-time budget (see backlog 15gez-jaw54);
# explicit targeted runs (`pytest tests/test_synth_e2e.py`) and `make test-all` run all 10 E2E tests.


# ==================================================================================================
# Fast fixture repository, CLI runner, and scripted ACE doubles
# ==================================================================================================

_TEMPLATE_REPO: Optional[Path] = None


def _reset_template_repo() -> None:
    global _TEMPLATE_REPO
    _TEMPLATE_REPO = None


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"git {' '.join(args)} failed: {res.stderr}"
    return res.stdout.strip()


def _get_template_repo() -> Path:
    global _TEMPLATE_REPO
    if _TEMPLATE_REPO is not None and _TEMPLATE_REPO.is_dir():
        return _TEMPLATE_REPO
    base = Path(tempfile.mkdtemp(prefix="aw-synth-e2e-tpl-"))
    support.register_process_tempdir(base, reset=_reset_template_repo)
    repo = base / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "metadata_schema": 2,
                "records_backend": "repository",
                "findings_gate_threshold": "high",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    for subdir in (
        ".aw/records/meta",
        ".aw/records/specs/draft",
        ".aw/records/specs/to-review",
        ".aw/records/specs/parked",
        ".aw/records/specs/superseded",
        ".aw/records/research/active",
        ".aw/records/research/reference",
        ".aw/records/research/archive",
    ):
        (repo / subdir).mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("# Synth E2E Fixture\n", encoding="utf-8")
    (repo / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "synth-e2e@example.invalid")
    _git(repo, "config", "user.name", "Synth E2E")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "initial e2e fixture")
    _TEMPLATE_REPO = repo
    return repo


def _run_aw(argv: Sequence[str], *, cwd: Path) -> Tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    prev = Path.cwd()
    os.chdir(cwd)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = cli.main(list(argv))
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 2
    finally:
        os.chdir(prev)
    return rc, out.getvalue(), err.getvalue()


def _parse_agent_record(stdout: str) -> Dict[str, Any]:
    lines = [ln for ln in stdout.splitlines() if ln.strip()]
    assert (
        len(lines) == 1
    ), f"expected 1 JSONL line on stdout, got {len(lines)}: {stdout!r}"
    assert "\x1b[" not in stdout, f"ANSI escape found in --agent stdout: {stdout!r}"
    rec = json.loads(lines[0])
    errs = agent_schema.validate_agent_record(rec)
    assert errs == [], f"invalid aw.agent/v1 record: {errs}\nrec={rec}"
    return rec


def _write_user_config(tmp_path: Path) -> Path:
    cfg_dir = tmp_path / "xdg_config" / "agent-workflows"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    profiles_doc = {
        "schema_version": 3,
        "profiles": {
            "opus-high": {
                "runner": "oc",
                "model": "anthropic/claude-opus-5-5",
                "variant": "high",
            },
            "sol-med": {
                "runner": "oc",
                "model": "openai/gpt-6.1-sol",
                "variant": "medium",
            },
            "agy-gem": {
                "runner": "agy",
                "model": "gemini-3.8-flash-high",
                "variant": "high",
            },
        },
    }
    (cfg_dir / "runner-profiles.json").write_text(
        json.dumps(profiles_doc, indent=2) + "\n", encoding="utf-8"
    )
    prefs_doc = {
        "schema_version": 1,
        "defaults": {
            "roster": "trio",
            "mode": "thorough",
            "gates": "exceptions",
            "commit": False,
            "concurrency": 3,
            "allow_reduced": False,
        },
        "rosters": {
            "trio": {
                "participants": [
                    {
                        "label": "opus",
                        "profile": "opus-high",
                        "model": "opus55high",
                    },
                    {
                        "label": "gem",
                        "profile": "agy-gem",
                        "model": "gemini38flashhigh",
                        "budget": {
                            "task_size": "small",
                            "max_input_tokens": 60000,
                            "max_output_tokens": 16000,
                        },
                    },
                    {
                        "label": "sol",
                        "profile": "sol-med",
                        "model": "gpt61solmedium",
                    },
                ],
                "roles": {
                    "synthesize": "opus",
                    "verify": "sol",
                    "synth-refine": "sol",
                },
            },
            "pair": {
                "participants": [
                    {
                        "label": "opus",
                        "profile": "opus-high",
                        "model": "opus55high",
                    },
                    {
                        "label": "sol",
                        "profile": "sol-med",
                        "model": "gpt61solmedium",
                    },
                ],
                "roles": {
                    "synthesize": "opus",
                    "verify": "sol",
                    "synth-refine": "sol",
                },
            },
            "mixed": {
                "participants": [
                    {
                        "label": "opus",
                        "profile": "opus-high",
                        "model": "opus55high",
                    },
                    {
                        "label": "gem",
                        "profile": "agy-gem",
                        "model": "gemini38flashhigh",
                        "budget": {
                            "task_size": "small",
                            "max_input_tokens": 60000,
                            "max_output_tokens": 16000,
                        },
                    },
                ],
                "roles": {
                    "synthesize": "opus",
                    "verify": "gem",
                    "synth-refine": "gem",
                },
            },
        },
        "modes": {
            "thorough": {
                "refine_cap": 1,
                "synth_refine_cap": 2,
                "max_dispatches": 40,
            },
            "quick": {
                "synth_refine_cap": 1,
                "max_dispatches": 12,
            },
        },
    }
    (cfg_dir / "synth-preferences.json").write_text(
        json.dumps(prefs_doc, indent=2) + "\n", encoding="utf-8"
    )
    return cfg_dir


def _setup_e2e_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    repo_name: str = "repo",
    fast_worktrees: bool = True,
) -> Path:
    cfg_root = tmp_path / "xdg_config"
    cfg_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg_root))
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    _write_user_config(tmp_path)

    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()

    repo = tmp_path / repo_name
    shutil.copytree(
        _get_template_repo(),
        repo,
        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
    )

    def _fake_catalog(runner_name: str, **_kwargs: Any) -> Tuple[str, ...]:
        if runner_name == "oc":
            return ("anthropic/claude-opus-5-5", "openai/gpt-6.1-sol")
        if runner_name == "agy":
            return ("gemini-3.8-flash-high",)
        return ()

    monkeypatch.setattr(synth_config, "discover_runner_catalog", _fake_catalog)
    monkeypatch.setattr(
        synth_config,
        "default_host_read_only_checker",
        lambda _runner: SimpleNamespace(satisfied=True, status="ok", detail=""),
    )
    monkeypatch.setattr(
        synth_budget,
        "discover_participant_limits",
        lambda *_a, **_kw: synth_budget.DiscoveredLimits(
            input_tokens=128000, output_tokens=16000, source="discovered"
        ),
    )
    monkeypatch.setattr(
        synth_dispatch, "backoff_seconds_for_retry", lambda _n, _fc: 0.0
    )
    monkeypatch.setattr(
        synth_dispatch,
        "observe_dispatch_identity",
        lambda runner, **_kw: synth_dispatch.IdentityObservation(
            identity_class="confirmed" if runner == "oc" else "echoed",
            observed={"model": _kw.get("requested_model")},
            session_id=None,
        ),
    )

    if fast_worktrees:
        wt_base = tmp_path / f"wt-{repo_name}"
        wt_base.mkdir(parents=True, exist_ok=True)

        def _fast_ensure_wt(
            _repo_root: Path,
            *,
            run_id: str,
            label: str,
            stage: str,
            source_commit: str,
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

        monkeypatch.setattr(synth_dispatch, "ensure_dispatch_worktree", _fast_ensure_wt)
        monkeypatch.setattr(synth_dispatch, "remove_dispatch_worktree", _fast_remove_wt)
        monkeypatch.setattr(
            synth_dispatch,
            "check_worktree_modifications",
            lambda _wt, *, dispatch_id=None: (False, []),
        )

    return repo


def _all_q_objectives() -> Dict[str, Dict[str, str]]:
    return {
        f"Q-{i}": {"status": "applies", "reason": f"Addressed for objective Q-{i}."}
        for i in range(1, 10)
    }


def _write_outbox(
    outbox_dir: Path,
    *,
    run_id: str,
    did: str,
    stage: str,
    input_digest: str,
    doc_name: Optional[str] = None,
    doc_body: Optional[str] = None,
    coverage: Optional[Dict[str, List[str]]] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    outbox_dir.mkdir(parents=True, exist_ok=True)
    docs_entries: List[Dict[str, Any]] = []
    if doc_name is not None and doc_body is not None:
        full_text = doc_body.rstrip("\n") + "\n" + synth_templates.END_MARKER + "\n"
        raw = full_text.encode("utf-8")
        (outbox_dir / doc_name).write_bytes(raw)
        docs_entries.append(
            {
                "path": doc_name,
                "bytes": len(raw),
                "sha256": f"sha256:{hashlib.sha256(raw).hexdigest()}",
            }
        )
    payload: Dict[str, Any] = {
        "synth_outcome": 1,
        "run": run_id,
        "dispatch": did,
        "stage": stage,
        "input_digest": input_digest,
        "documents": docs_entries,
        "findings": [],
        "coverage": coverage,
        "notes": "scripted e2e double",
    }
    if stage in ("generate", "generate-spec", "generate-research"):
        payload["quality_objectives"] = _all_q_objectives()
    if extra:
        payload.update(extra)
    (outbox_dir / "outcome.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )


class _FakeProc:
    def __init__(self, rc: int = 0, stdout: str = "", stderr: str = "") -> None:
        self.pid = 424242
        self.returncode: Optional[int] = rc
        self.stdout = io.BytesIO(stdout.encode("utf-8"))
        self.stderr = io.BytesIO(stderr.encode("utf-8"))

    def poll(self) -> Optional[int]:
        return self.returncode

    def wait(self, timeout: Optional[float] = None) -> int:
        return int(self.returncode if self.returncode is not None else 0)

    def send_signal(self, sig: int) -> None:
        self.returncode = -int(sig)

    def terminate(self) -> None:
        self.returncode = -15

    def kill(self) -> None:
        self.returncode = -9


def _extract_prompt_fields(
    argv: Sequence[str], cwd: Path
) -> Tuple[str, str, str, str, str, Optional[str], int]:
    prompt_text = ""
    if "--file" in argv:
        fidx = argv.index("--file")
        prompt_text = (cwd / argv[fidx + 1]).read_text(encoding="utf-8")
    elif "-p" in argv:
        pidx = argv.index("-p")
        prompt_text = argv[pidx + 1]

    m_run = re.search(r'"run"\s*:\s*"([^"]+)"', prompt_text) or re.search(
        r"`run:\s*([^`]+)`", prompt_text
    )
    m_did = re.search(r'"dispatch"\s*:\s*"(d[0-9]+)"', prompt_text) or re.search(
        r"`dispatch:\s*(d[0-9]+)`", prompt_text
    )
    m_stg = re.search(r'"stage"\s*:\s*"([^"]+)"', prompt_text) or re.search(
        r"`stage:\s*([^`]+)`", prompt_text
    )
    m_dig = re.search(r'"input_digest"\s*:\s*"(sha256:[0-9a-f]{64})"', prompt_text)
    m_sub = re.search(r'"subject"\s*:\s*"([^"]+)"', prompt_text)
    m_rev = re.search(r'"subject_revision"\s*:\s*(\d+)', prompt_text)
    assert m_run and m_did and m_stg and m_dig, f"unparsed prompt: {prompt_text[:300]}"
    return (
        m_run.group(1),
        m_did.group(1),
        m_stg.group(1),
        m_dig.group(1),
        prompt_text,
        m_sub.group(1) if m_sub else None,
        int(m_rev.group(1)) if m_rev else 0,
    )


def _obligations_in_prompt(prompt_text: str) -> List[str]:
    # For split-unit prompts, honor only the unit's assigned_ids so unit coverages partition cleanly.
    m_assign = re.search(r"['\"]assigned_ids['\"]\s*:\s*\[([^\]]+)\]", prompt_text)
    if m_assign:
        assigned = sorted(
            set(re.findall(r"\b(B-\d+)\b", m_assign.group(1))),
            key=lambda tok: int(tok.split("-")[1]),
        )
        if assigned:
            return assigned
    found = sorted(
        set(re.findall(r"\b(B-\d+)\b", prompt_text)),
        key=lambda tok: int(tok.split("-")[1]),
    )
    return found or ["B-1"]


def _make_e2e_launcher(
    *,
    kind: str = "spec",
    add_conflict: bool = False,
    synth_refine_finding_rounds: int = 0,
    single_participant: bool = False,
    fail_participants: Sequence[str] = (),
    interrupt_on_call: Optional[int] = None,
    research_inconclusive: bool = False,
    research_post_cc_add_claim: bool = False,
    distinct_synth_markers: bool = False,
    selector_choose_blind: Optional[str] = "S-A",
    launched_log: Optional[List[Dict[str, Any]]] = None,
) -> Callable[..., Any]:
    """Build a deterministic in-process ACE double for complete CLI E2E runs."""
    fail_set = set(fail_participants)
    state: Dict[str, Any] = {
        "call_count": 0,
        "sr_reviews_with_findings": 0,
        "interrupted_once": False,
        "seen_synth": False,
    }

    def _launcher(
        argv: Sequence[str],
        *,
        cwd: Path,
        env: Mapping[str, str],
    ) -> _FakeProc:
        state["call_count"] += 1
        run_id, did, stage, input_digest, ptext, subject, subj_rev = (
            _extract_prompt_fields(argv, cwd)
        )
        prefix = f"synth-{run_id}-"
        after = cwd.name[len(prefix) :] if cwd.name.startswith(prefix) else cwd.name
        participant = after.split("-")[0]

        if launched_log is not None:
            launched_log.append(
                {
                    "run_id": run_id,
                    "did": did,
                    "stage": stage,
                    "participant": participant,
                    "argv": list(argv),
                }
            )

        if (
            interrupt_on_call is not None
            and not state["interrupted_once"]
            and state["call_count"] == interrupt_on_call
        ):
            state["interrupted_once"] = True
            os.kill(os.getpid(), signal.SIGINT)
            return _FakeProc(rc=-int(signal.SIGINT))

        outbox = cwd / ".aw" / "state" / "lane-submissions" / did
        is_gen = stage in ("generate", "generate-spec", "generate-research")
        is_synth = stage in ("synthesize", "synthesize-spec", "synthesize-research")

        if is_gen and participant in fail_set:
            return _FakeProc(rc=1, stdout="simulated participant failure\n")

        if is_gen:
            obs = _obligations_in_prompt(ptext)
            cov = {ob: ["overview"] for ob in obs}
            if kind == "spec":
                req_num = 10 + (sum(ord(ch) for ch in participant) % 60)
                ob_lines = "\n".join(
                    f"- R-{req_num + i:02d}: Satisfy obligation {ob} with strict validation."
                    for i, ob in enumerate(obs)
                )
                body = (
                    f"# Spec Proposal by {participant}\n\n"
                    "## Overview\n\n"
                    f"{ob_lines}\n\n"
                    "## Acceptance criteria\n\n"
                    "- AC-01: Observable CLI behavior matches documented exit codes.\n"
                )
                _write_outbox(
                    outbox,
                    run_id=run_id,
                    did=did,
                    stage=stage,
                    input_digest=input_digest,
                    doc_name="candidate.md",
                    doc_body=body,
                    coverage=cov,
                )
            else:
                claim_txt = "Measured latency remains under 40ms across workloads."
                # Both participants cite the exact same primary URL to exercise origin dedup (AC-94)
                body = (
                    f"# Research Report by {participant}\n\n"
                    "## Facts\n\n"
                    f"- {claim_txt} (S-1).\n\n"
                    "## Inferences\n\n"
                    "- Question B-2 cannot be decided from available evidence (S-1).\n\n"
                    "## Recommendations\n\n"
                    "- Keep retry ceilings bounded until further measurements arrive.\n\n"
                    "## Contradictions and open evidence\n\n"
                    "- None.\n"
                )
                extra_r: Dict[str, Any] = {
                    "claims": [
                        {
                            "id": "C-1",
                            "text": claim_txt,
                            "type": "fact",
                            "sources": ["S-1"],
                            "quotes": {
                                "S-1": "Latency stayed below 40ms in the benchmark."
                            },
                            "confidence": "high",
                            "basis": "Primary benchmark measurement.",
                            "impact": "high",
                            "question_id": obs[0],
                        }
                    ],
                    "sources": [
                        {
                            "id": "S-1",
                            "locator": "https://example.org/primary-bench",
                            "title": "Primary Latency Benchmark",
                            "publisher": "Example Org",
                            "published": "2026-10-01",
                            "accessed": "2026-12-01",
                        }
                    ],
                }
                _write_outbox(
                    outbox,
                    run_id=run_id,
                    did=did,
                    stage=stage,
                    input_digest=input_digest,
                    doc_name="candidate.md",
                    doc_body=body,
                    coverage=cov,
                    extra=extra_r,
                )
            return _FakeProc(rc=0)

        if stage in ("review", "integrate-review"):
            findings: List[Dict[str, Any]] = []
            # Emit material findings on working-doc synth-refine reviews when requested:
            # either after synthesis has run, or in single-participant runs (no candidate refine).
            if (
                stage == "review"
                and synth_refine_finding_rounds > 0
                and (state["seen_synth"] or single_participant)
            ):
                if state["sr_reviews_with_findings"] < synth_refine_finding_rounds:
                    state["sr_reviews_with_findings"] += 1
                    findings.append(
                        {
                            "id": f"F-{state['sr_reviews_with_findings']:02d}",
                            "severity": "high",
                            "class": "completeness",
                            "affects": ["R-01"] if kind == "spec" else ["B-1"],
                            "evidence": "Missing explicit boundary detail for retry limit.",
                            "remedy": "Add explicit boundary wording and verify against brief.",
                            "disposition": "open",
                        }
                    )
            extra_rev: Dict[str, Any] = {"findings": findings}
            if subject is not None:
                extra_rev["subject"] = subject
                extra_rev["subject_revision"] = subj_rev
            _write_outbox(
                outbox,
                run_id=run_id,
                did=did,
                stage=stage,
                input_digest=input_digest,
                extra=extra_rev,
            )
            return _FakeProc(rc=0)

        if stage == "revise":
            inputs_dir = cwd / ".aw" / "state" / "synth-inputs" / did
            doc_file = inputs_dir / "document.md"
            cur_body = (
                doc_file.read_text(encoding="utf-8")
                if doc_file.is_file()
                else "# Revised Document\n\n## Overview\n\n- R-01: Revised.\n"
            )
            open_f_file = inputs_dir / "open-findings.json"
            dispositions: List[Dict[str, Any]] = []
            if open_f_file.is_file():
                raw_of = json.loads(open_f_file.read_text(encoding="utf-8"))
                of_list = (
                    raw_of
                    if isinstance(raw_of, list)
                    else list(raw_of.get("findings") or [])
                    if isinstance(raw_of, dict)
                    else []
                )
                for fobj in of_list:
                    if isinstance(fobj, dict) and fobj.get("id"):
                        dispositions.append(
                            {
                                "id": str(fobj["id"]),
                                "disposition": "fixed",
                                "section": "overview",
                                "rationale": "Addressed review finding in revised document.",
                            }
                        )
            if kind == "spec":
                revised_body = (
                    cur_body.rstrip()
                    + "\n- R-99: Clarified explicit boundary wording after review.\n"
                )
                extra_rv: Dict[str, Any] = {
                    "subject": subject,
                    "subject_revision": subj_rev,
                    "dispositions": dispositions,
                }
            else:
                extra_rv = {
                    "subject": subject,
                    "subject_revision": subj_rev,
                    "dispositions": dispositions,
                }
                if research_post_cc_add_claim:
                    # Introduce an unchecked high-confidence claim after citation check (AC-80)
                    revised_body = cur_body.rstrip()
                    if "C-2" not in revised_body:
                        revised_body += (
                            "\n- C-2: Post-citation-check synthesis claim capped to low "
                            "(not-checked source S-2: https://example.org/unchecked-note).\n"
                        )
                    extra_rv["claims"] = [
                        {
                            "id": "C-1",
                            "text": "Measured latency remains under 40ms across workloads.",
                            "type": "fact",
                            "sources": ["S-1"],
                            "supporting_sources": [
                                {"source_id": "S-1", "verdict": "verified"}
                            ],
                            "candidates": ["opus", "sol"],
                            "quotes": {
                                "S-1": "Latency stayed below 40ms in the benchmark."
                            },
                            "confidence": "medium",
                            "basis": "Primary benchmark measurement.",
                            "impact": "high",
                            "question_id": "B-1",
                        },
                        {
                            "id": "C-2",
                            "text": "Synthesis-introduced claim claiming zero tail variance.",
                            "type": "inference",
                            "sources": ["S-2"],
                            "quotes": {"S-2": "Unchecked note."},
                            "confidence": "high",
                            "basis": "Added during synth-refine.",
                            "impact": "normal",
                            "question_id": "B-1",
                        },
                    ]
                    extra_rv["sources"] = [
                        {
                            "id": "S-1",
                            "locator": "https://example.org/primary-bench",
                            "title": "Primary Latency Benchmark",
                            "publisher": "Example Org",
                            "published": "2026-10-01",
                            "accessed": "2026-12-01",
                        },
                        {
                            "id": "S-2",
                            "locator": "https://example.org/unchecked-note",
                            "title": "Unchecked Note",
                            "publisher": "Example Org",
                            "published": "2026-11-01",
                            "accessed": "2026-12-01",
                        },
                    ]
                else:
                    revised_body = cur_body
            _write_outbox(
                outbox,
                run_id=run_id,
                did=did,
                stage="revise",
                input_digest=input_digest,
                doc_name="revised.md",
                doc_body=revised_body,
                extra=extra_rv,
            )
            return _FakeProc(rc=0)

        if is_synth:
            state["seen_synth"] = True
            inputs_dir = cwd / ".aw" / "state" / "synth-inputs" / did
            manifest = json.loads(
                (inputs_dir / "manifest.json").read_text(encoding="utf-8")
            )
            cand_entries = list(manifest.get("candidates") or [])
            obs = _obligations_in_prompt(ptext)
            rows: List[Dict[str, Any]] = []
            merged_lines: List[str] = ["# Merged Specification\n\n## Overview\n"]
            row_idx = 1
            for entry in cand_entries:
                lbl = str(entry["label"])
                src_text = (inputs_dir / str(entry["file"])).read_text(encoding="utf-8")
                for line in src_text.splitlines():
                    s = line.strip()
                    if s.startswith("## ") or "- R-" in s:
                        rows.append(
                            {
                                "id": f"M-{row_idx}",
                                "topic": f"Topic {row_idx}",
                                "sources": [
                                    {"ref": f"{lbl}@r0#overview", "quote": s[:120]}
                                ],
                                "relation": "same",
                                "disposition": "adopted",
                                "target": "overview",
                                "origin": "candidate",
                                "rationale": "Adopted from candidate proposal.",
                            }
                        )
                        row_idx += 1
                merged_lines.append(f"- R-01: Consolidated requirement from {lbl}.")

            conflicts: List[Dict[str, Any]] = []
            if add_conflict:
                rows.append(
                    {
                        "id": f"M-{row_idx}",
                        "topic": "Default concurrency policy",
                        "sources": [],
                        "relation": "conflict",
                        "disposition": "unresolved",
                        "target": None,
                        "origin": "new",
                        "rationale": "Maintainer must pick default concurrency.",
                        "conflict": "X-1",
                    }
                )
                conflicts.append(
                    {
                        "id": "X-1",
                        "topic": "Default concurrency policy",
                        "options": [
                            {
                                "label": "a",
                                "description": "Serial default",
                                "rows": [f"M-{row_idx}"],
                            },
                            {
                                "label": "b",
                                "description": "Parallel default",
                                "rows": [f"M-{row_idx}"],
                            },
                        ],
                        "recommendation": "b",
                        "basis": "Parallel execution cuts total latency.",
                        "needs": "maintainer",
                    }
                )

            extra_s: Dict[str, Any] = {"matrix": rows, "conflicts": conflicts}
            synth_marker_map = {
                "opus": "UNIQUE_SYNTH_CLAUSE_ALPHA",
                "sol": "UNIQUE_SYNTH_CLAUSE_BRAVO",
                "gem": "UNIQUE_SYNTH_CLAUSE_GAMMA",
            }
            marker_tok = synth_marker_map.get(participant, "UNIQUE_SYNTH_CLAUSE_OTHER")
            if kind == "spec":
                if distinct_synth_markers:
                    merged_lines.append(
                        f"- R-77: Policy clause {marker_tok} applies strictly to this synthesis."
                    )
                merged_body = (
                    "\n".join(merged_lines) + "\n\n## Acceptance criteria\n\n"
                    "- AC-01: End-to-end CLI validation confirms behavior.\n"
                )
            else:
                inconc_line = (
                    "- Question B-2 cannot be decided from available evidence (S-1)."
                    if research_inconclusive
                    else "- Evidence supports bounded cache sizing (S-1)."
                )
                extra_rec_line = (
                    f"- Policy note {marker_tok} applies strictly to this synthesis.\n"
                    if distinct_synth_markers
                    else ""
                )
                merged_body = (
                    "## Overview\n\n"
                    "Consolidated research findings.\n\n"
                    "## Facts\n\n"
                    "- Measured latency remains under 40ms across workloads (S-1).\n\n"
                    "## Inferences\n\n"
                    f"{inconc_line}\n\n"
                    "## Recommendations\n\n"
                    "- Keep retry ceilings bounded until further measurements arrive.\n"
                    f"{extra_rec_line}\n"
                    "## Contradictions and open evidence\n\n"
                    "- None.\n"
                )
                extra_s["claims"] = [
                    {
                        "id": "C-1",
                        "text": "Measured latency remains under 40ms across workloads.",
                        "type": "fact",
                        "sources": ["S-1"],
                        "quotes": {
                            "S-1": "Latency stayed below 40ms in the benchmark."
                        },
                        "confidence": "high",
                        "basis": "Primary benchmark measurement.",
                        "impact": "high",
                        "question_id": "B-1",
                    }
                ]
                extra_s["sources"] = [
                    {
                        "id": "S-1",
                        "locator": "https://example.org/primary-bench",
                        "title": "Primary Latency Benchmark",
                        "publisher": "Example Org",
                        "published": "2026-10-01",
                        "accessed": "2026-12-01",
                    }
                ]
            _write_outbox(
                outbox,
                run_id=run_id,
                did=did,
                stage=stage,
                input_digest=input_digest,
                doc_name="merged.md",
                doc_body=merged_body,
                coverage={ob: ["overview"] for ob in obs},
                extra=extra_s,
            )
            return _FakeProc(rc=0)

        if stage == "select-synthesis":
            inputs_dir = cwd / ".aw" / "state" / "synth-inputs" / did
            manifest = json.loads(
                (inputs_dir / "manifest.json").read_text(encoding="utf-8")
            )
            alt_entries = list(manifest.get("alternatives") or [])
            alt_labels = [str(e["label"]) for e in alt_entries]
            chosen_lbl = (
                selector_choose_blind
                if selector_choose_blind in alt_labels
                else (alt_labels[0] if alt_labels else "S-A")
            )
            unselected_notes: List[Dict[str, Any]] = []
            for entry in alt_entries:
                albl = str(entry["label"])
                if albl == chosen_lbl:
                    continue
                alt_text = (inputs_dir / str(entry["file"])).read_text(encoding="utf-8")
                quote_line = next(
                    (
                        ln.strip()
                        for ln in alt_text.splitlines()
                        if ln.strip() and not ln.strip().startswith("#")
                    ),
                    "Consolidated requirement",
                )
                unselected_notes.append(
                    {
                        "label": albl,
                        "topic": "Alternative synthesis comparison",
                        "quote": quote_line[:150],
                        "anchor": "#overview",
                        "rationale": f"Alternative {albl} was not selected in favor of {chosen_lbl}.",
                    }
                )
            _write_outbox(
                outbox,
                run_id=run_id,
                did=did,
                stage="select-synthesis",
                input_digest=input_digest,
                extra={
                    "selection": {
                        "selected": chosen_lbl,
                        "rationale": (
                            f"Alternative {chosen_lbl} satisfies all frozen brief obligations "
                            "with consistent acceptance criteria."
                        ),
                        "needs": "none",
                        "recommendation": None,
                        "unselected_notes": unselected_notes,
                    }
                },
            )
            return _FakeProc(rc=0)

        if stage == "verify":
            extra_v: Dict[str, Any] = {"findings": []}
            if subject is not None:
                extra_v["subject"] = subject
                extra_v["subject_revision"] = subj_rev
            inputs_dir = cwd / ".aw" / "state" / "synth-inputs" / did
            claims_file = inputs_dir / "claims.json"
            if claims_file.is_file():
                try:
                    cobj = json.loads(claims_file.read_text(encoding="utf-8"))
                    to_check = cobj.get("sources_to_check") or []
                    if to_check:
                        extra_v["citation_verdicts"] = {
                            sid: "verified" for sid in to_check
                        }
                except ValueError:
                    pass
            _write_outbox(
                outbox,
                run_id=run_id,
                did=did,
                stage="verify",
                input_digest=input_digest,
                extra=extra_v,
            )
            return _FakeProc(rc=0)

        return _FakeProc(rc=0)

    return _launcher


# ==================================================================================================
# Scenario 1: Multi-model thorough spec run with --gates each, split candidate, conflict, finalize
# ==================================================================================================


def test_e2e_scenario1_multimodel_thorough_spec_gates_split_conflict_and_finalize(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-02 Scenario 1: thorough spec run, --gates each, split candidate, conflict, AC-44c/51c/53/58/100/102/106/107."""
    repo = _setup_e2e_env(tmp_path, monkeypatch, repo_name="s1", fast_worktrees=False)

    # Brief with 14 objectives so gem (task_size=small, threshold 12) splits into units
    objectives = "\n".join(
        f"- Guarantee bounded invariant {i} with deterministic failure reporting."
        for i in range(1, 15)
    )
    brief = repo / "spec-brief.md"
    brief.write_text(
        f"# Cache Layer Spec\n\n## Objectives\n\n{objectives}\n",
        encoding="utf-8",
    )
    _git(repo, "add", "spec-brief.md")
    _git(repo, "commit", "-q", "-m", "add scenario 1 brief")

    launched: List[Dict[str, Any]] = []
    monkeypatch.setattr(
        synth_dispatch,
        "_default_subprocess_launcher",
        _make_e2e_launcher(
            kind="spec",
            add_conflict=True,
            synth_refine_finding_rounds=0,
            launched_log=launched,
        ),
    )

    # 1. Start thorough run with --gates each -> pauses at candidate stage-gate (AC-53, AC-102)
    rc, out, _ = _run_aw(
        [
            "synth",
            "spec",
            str(brief),
            "--set",
            "e2esc1",
            "--roster",
            "mixed",
            "--mode",
            "thorough",
            "--refine-cap",
            "0",
            "--gates",
            "each",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc == 1, f"expected waiting-for-human exit 1, got {rc}: {out}"
    rec1 = _parse_agent_record(out)
    run_id = rec1["run"]
    assert rec1["state"] == "waiting-for-human"
    assert (rec1.get("reason") or rec1["data"].get("reason")) == "stage-gate"
    pending_cands = rec1["data"]["stage_gate"]["pending_docs"]
    assert len(pending_cands) == 2

    # Confirm gem split into units and ran integrate-review
    assert any(
        c["participant"] == "gem" and c["stage"] == "integrate-review" for c in launched
    ), "expected gem (task_size=small, 14 obligations) to split and run integrate-review"

    # Bare resume before accepting stage-gate exits 2 stage-gate-pending (AC-102)
    rc_sg, out_sg, _ = _run_aw(
        ["synth", "resume", run_id, "--apply", "--agent"], cwd=repo
    )
    assert rc_sg == 2
    assert "stage-gate-pending" in out_sg

    # Accept every candidate at gate 1
    for cid in pending_cands:
        rc_a, out_a, _ = _run_aw(
            [
                "synth",
                "accept",
                run_id,
                cid,
                "--by-human",
                "--message",
                "Candidate reviewed",
                "--agent",
            ],
            cwd=repo,
        )
        assert rc_a == 0, out_a
        _parse_agent_record(out_a)

    # 2. Resume -> synthesizes and stops at decision-needed for conflict X-1
    rc2, out2, _ = _run_aw(["synth", "resume", run_id, "--apply", "--agent"], cwd=repo)
    assert rc2 == 1, out2
    rec2 = _parse_agent_record(out2)
    assert rec2["state"] == "waiting-for-human"
    assert (rec2.get("reason") or rec2["data"].get("reason")) == "decision-needed"
    brief_id6 = rec2["data"]["brief_id6"]

    # Verify aw attention classifies the brief 'active' while paused at decision-needed (AC-51c)
    rc_att1, out_att1, _ = _run_aw(["attention", "--format", "json"], cwd=repo)
    assert rc_att1 == 0, out_att1
    att1 = json.loads(out_att1)
    brief_items1 = [it for it in att1.get("items", []) if it.get("id") == brief_id6]
    assert brief_items1 and brief_items1[0]["attention_class"] == "active"

    # 3. Decide needs: maintainer conflict X-1 and resume -> synth-refine + verify -> gate 2
    rc_dec, out_dec, _ = _run_aw(
        [
            "synth",
            "decide",
            run_id,
            "X-1",
            "--choose",
            "b",
            "--message",
            "Use parallel default",
            "--by-human",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_dec == 0, out_dec
    _parse_agent_record(out_dec)

    rc3, out3, _ = _run_aw(["synth", "resume", run_id, "--apply", "--agent"], cwd=repo)
    assert rc3 == 1, out3
    rec3 = _parse_agent_record(out3)
    assert rec3["state"] == "waiting-for-human"
    assert (rec3.get("reason") or rec3["data"].get("reason")) == "stage-gate"
    working_doc_id6 = rec3["data"]["working_doc_id6"]
    assert rec3["data"]["stage_gate"]["pending_docs"] == [working_doc_id6]
    assert any(c["stage"] == "verify" for c in launched)

    # Accept final gate and resume -> ready-to-finalize
    rc_af, out_af, _ = _run_aw(
        [
            "synth",
            "accept",
            run_id,
            working_doc_id6,
            "--by-human",
            "--message",
            "Working spec verified",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_af == 0, out_af
    rc4, out4, _ = _run_aw(["synth", "resume", run_id, "--apply", "--agent"], cwd=repo)
    assert rc4 == 0, out4
    rec4 = _parse_agent_record(out4)
    assert rec4["state"] == "ready-to-finalize"

    # 4. Finalize -> multi-model auto-advance to to-review (exit 0)
    rc_fin, out_fin, _ = _run_aw(
        ["synth", "finalize", run_id, "--apply", "--agent"], cwd=repo
    )
    assert rc_fin == 0, out_fin
    rec_fin = _parse_agent_record(out_fin)
    assert rec_fin["state"] == "finalized-clean"
    assert rec_fin["data"]["auto_advance"] == "multi-model"

    # 5. aw attention advances brief to 'done' (AC-51c)
    rc_att2, out_att2, _ = _run_aw(["attention", "--all", "--format", "json"], cwd=repo)
    assert rc_att2 == 0, out_att2
    att2 = json.loads(out_att2)
    brief_items2 = [it for it in att2.get("items", []) if it.get("id") == brief_id6]
    assert brief_items2 and brief_items2[0]["attention_class"] == "done"

    # 6. aw runs lists the run with zero missing artifacts (AC-100)
    rc_runs, out_runs, _ = _run_aw(["runs", "--agent"], cwd=repo)
    assert rc_runs == 0, out_runs
    assert run_id in out_runs
    rc_run1, out_run1, _ = _run_aw(["runs", run_id, "--agent"], cwd=repo)
    assert rc_run1 == 0, out_run1
    assert "missing_entirely" not in out_run1

    # 7. git worktree list shows zero synth-<run>-* worktrees (AC-44c)
    wt_list = _git(repo, "worktree", "list")
    assert f"synth-{run_id}-" not in wt_list

    # 8. aw check meta (zero round-count defects for refinement events) + aw specs set reviewed refused (AC-106)
    spec_log = repo / ".aw" / "records" / "meta" / f"{working_doc_id6}.jsonl"
    events = [
        json.loads(ln)
        for ln in spec_log.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    ref_events = [
        ev
        for ev in events
        if ev.get("op") == "review" and ev.get("review_kind") == "refinement"
    ]
    assert ref_events, "expected MS review_kind=refinement events on working spec log"
    assert all("readiness" not in ev for ev in ref_events)

    rc_cm, out_cm, _ = _run_aw(["check", "meta", "--agent"], cwd=repo)
    assert rc_cm == 0, out_cm
    assert "review-rounds-drift" not in out_cm

    rc_sr, out_sr, _ = _run_aw(
        ["specs", "set", "reviewed", working_doc_id6, "--agent"], cwd=repo
    )
    assert (
        rc_sr != 0
    ), f"expected aw specs set reviewed refusal without gate review: {out_sr}"

    # 9. aw research index --check and aw specs check pass
    rc_ri, out_ri, _ = _run_aw(["research", "index", "--check"], cwd=repo)
    assert rc_ri == 0, out_ri
    rc_sc, out_sc, _ = _run_aw(["specs", "check"], cwd=repo)
    assert rc_sc == 0, out_sc

    # 10. Walk ## Synthesis provenance end to end with zero dangling links (AC-58)
    spec_path = synth_finalize.resolve_record_path(repo, working_doc_id6)
    assert spec_path is not None and "to-review" in spec_path.parts
    spec_text = spec_path.read_text(encoding="utf-8")
    prov_text = spec_text[spec_text.index("## Synthesis provenance") :]

    m_mat = re.search(r"- Matrix: `([a-z0-9-]+)`", prov_text)
    assert m_mat is not None
    matrix_path = synth_finalize.resolve_record_path(repo, m_mat.group(1))
    assert matrix_path is not None and matrix_path.is_file()

    m_comp = re.search(r"- Brief companion: `([^`]+)`", prov_text)
    assert m_comp is not None
    moved_comp = repo / m_comp.group(1)
    assert moved_comp.is_dir()

    rev_links = re.findall(r"- `([^`]+/revisions/[^`]+\.md)`", prov_text)
    assert rev_links
    for rel_link in rev_links:
        assert (repo / rel_link).is_file(), f"dangling revision link {rel_link}"

    disp_links = re.findall(r": `([^`]+/dispatches/d\d+\.json)`", prov_text)
    assert disp_links
    for dlink in disp_links:
        dpath = repo / dlink
        assert dpath.is_file(), f"dangling dispatch summary {dlink}"
        assert "session_id" not in json.loads(dpath.read_text(encoding="utf-8"))


@pytest.mark.core
def test_e2e_cli_help_and_cross_noun_epilogs_ac107(tmp_path: Path) -> None:
    """E-02 Scenario 1 (AC-107): aw synth --help lists all verbs and cross-noun epilogs point to aw synth."""
    rc_sh, out_sh, _ = _run_aw(["synth", "--help"], cwd=tmp_path)
    assert rc_sh == 0
    for verb in (
        "spec",
        "research",
        "import",
        "status",
        "list",
        "findings",
        "resume",
        "accept",
        "reject",
        "decide",
        "cancel",
        "finalize",
        "config",
        "prune",
    ):
        assert verb in out_sh
    for noun in ("specs", "research", "run"):
        rc_nh, out_nh, _ = _run_aw([noun, "--help"], cwd=tmp_path)
        assert rc_nh == 0
        assert "Multi-model drafting: aw synth spec|research --help" in out_nh


# ==================================================================================================
# Scenario 2: Single-participant quick spec run + status --explicit / --export-config -> --config
# ==================================================================================================


def test_e2e_scenario2_single_participant_quick_spec_and_reproducible_export(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-02 Scenario 2: quick single-participant capped-unverified, accept, AC-59 export, draft finalize."""
    repo = _setup_e2e_env(tmp_path, monkeypatch, repo_name="s2", fast_worktrees=True)
    brief = repo / "quick-brief.md"
    brief.write_text(
        "# Quick Retry Spec\n\n## Objectives\n\n- Bound retry counts cleanly.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "quick-brief.md")
    _git(repo, "commit", "-q", "-m", "add scenario 2 brief")

    monkeypatch.setattr(
        synth_dispatch,
        "_default_subprocess_launcher",
        _make_e2e_launcher(
            kind="spec", synth_refine_finding_rounds=1, single_participant=True
        ),
    )

    # 1. Quick single-participant run hits capped-unverified + fixes-unverified
    rc, out, _ = _run_aw(
        [
            "synth",
            "spec",
            str(brief),
            "--set",
            "e2esc2",
            "--only",
            "opus",
            "--mode",
            "quick",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc == 1, out
    rec = _parse_agent_record(out)
    run_id = rec["run"]
    wid = rec["data"]["working_doc_id6"]

    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    orig_digest = rdoc["request_digest"]
    loop_info = rdoc["loops"][wid]
    assert loop_info["outcome"] == "capped-unverified"
    assert loop_info.get("fixes_unverified") or "fixes-unverified" in json.dumps(rec)

    # 2. Accept capped-unverified working spec with --by-human --message
    rc_acc, out_acc, _ = _run_aw(
        [
            "synth",
            "accept",
            run_id,
            wid,
            "--by-human",
            "--message",
            "Verified single-round revision manually",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_acc == 0, out_acc
    _parse_agent_record(out_acc)

    # 3. Verify status --explicit and status --export-config -> --config reproduce frozen request digest (AC-59)
    rc_exp, out_exp, _ = _run_aw(["synth", "status", run_id, "--explicit"], cwd=repo)
    assert rc_exp == 0, out_exp
    explicit_line = next(
        ln.strip() for ln in out_exp.splitlines() if ln.strip().startswith("aw synth ")
    )
    explicit_tokens = shlex.split(explicit_line)[1:]  # strip leading 'aw'
    # Replace --set value to avoid set-busy against the active run while preserving request digest check,
    # OR finalize first and then replay on the same setid! Finalize first so exact setid replays identically!

    rc_cfg, out_cfg, _ = _run_aw(
        ["synth", "status", run_id, "--export-config"], cwd=repo
    )
    assert rc_cfg == 0, out_cfg
    exported_path = tmp_path / "exported-config.json"
    exported_path.write_text(out_cfg, encoding="utf-8")

    # 4. Finalize -> spec stays draft (auto_advance: not-multi-model, exit 0, Next aw specs set to-review)
    rc_fin, out_fin, _ = _run_aw(
        ["synth", "finalize", run_id, "--apply", "--agent"], cwd=repo
    )
    assert rc_fin == 0, out_fin
    rec_fin = _parse_agent_record(out_fin)
    assert rec_fin["state"] == "finalized-clean"
    assert rec_fin["data"]["auto_advance"] == "not-multi-model"
    assert f"aw specs set to-review {wid}" in rec_fin["next"]
    spec_path = synth_finalize.resolve_record_path(repo, wid)
    assert spec_path is not None and "draft" in spec_path.parts

    # Now replay BOTH --explicit and --export-config -> --config with --prepare-only --apply (AC-59)
    # Remove any trailing --apply from explicit tokens and pass --prepare-only --apply --agent
    replay_tokens = [t for t in explicit_tokens if t != "--apply"]
    if "--prepare-only" not in replay_tokens:
        replay_tokens.append("--prepare-only")
    replay_tokens.extend(["--apply", "--agent"])
    rc_re1, out_re1, _ = _run_aw(replay_tokens, cwd=repo)
    assert rc_re1 == 1, out_re1
    rec_re1 = _parse_agent_record(out_re1)
    re1_id = rec_re1["run"]
    re1_dir = synth_state.resolve_run_selector(repo, re1_id, mutating=False).run_dir
    re1_doc = json.loads((re1_dir / "run.json").read_text(encoding="utf-8"))
    assert re1_doc["request_digest"] == orig_digest
    # Cancel prepared run so setid is free for --config replay
    rc_c1, _, _ = _run_aw(
        ["synth", "cancel", re1_id, "--reason", "cleanup", "--apply", "--agent"],
        cwd=repo,
    )
    assert rc_c1 == 0

    rc_re2, out_re2, _ = _run_aw(
        [
            "synth",
            "spec",
            str(brief),
            "--set",
            "e2esc2",
            "--config",
            str(exported_path),
            "--prepare-only",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_re2 == 1, out_re2
    rec_re2 = _parse_agent_record(out_re2)
    re2_id = rec_re2["run"]
    re2_dir = synth_state.resolve_run_selector(repo, re2_id, mutating=False).run_dir
    re2_doc = json.loads((re2_dir / "run.json").read_text(encoding="utf-8"))
    assert re2_doc["request_digest"] == orig_digest


# ==================================================================================================
# Scenario 3: Multi-model thorough research run (origin dedup, citation checks, caps, AC-56/94)
# ==================================================================================================


def test_e2e_scenario3a_multimodel_thorough_research_clean_and_caps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-02 Scenario 3a: thorough research run, origin dedup, citation checks, post-cc cap, verified inconclusive."""
    repo_a = _setup_e2e_env(tmp_path, monkeypatch, repo_name="s3a", fast_worktrees=True)
    q_brief = repo_a / "questions.md"
    q_brief.write_text(
        "# Cache Latency Research\n\n## Questions\n\n"
        "- What is the measured median cache latency?\n"
        "- Can tail latency under cold restart be predicted without hardware traces?\n",
        encoding="utf-8",
    )
    _git(repo_a, "add", "questions.md")
    _git(repo_a, "commit", "-q", "-m", "add research questions")

    monkeypatch.setattr(
        synth_dispatch,
        "_default_subprocess_launcher",
        _make_e2e_launcher(
            kind="research",
            synth_refine_finding_rounds=1,
            research_inconclusive=True,
            research_post_cc_add_claim=True,
        ),
    )

    rc, out, _ = _run_aw(
        [
            "synth",
            "research",
            str(q_brief),
            "--set",
            "e2eres1",
            "--roster",
            "pair",
            "--mode",
            "thorough",
            "--partition",
            "same",
            "--apply",
            "--agent",
        ],
        cwd=repo_a,
    )
    assert rc == 0, out
    rec = _parse_agent_record(out)
    run_id = rec["run"]
    wdoc_id = rec["data"]["working_doc_id6"]

    # Record verified-inconclusive answer for B-2 on run_doc and verify origin dedup + post-cc cap
    rdir = synth_state.resolve_run_selector(repo_a, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    comp = research_contract.companion_dir_for(repo_a / rdoc["brief"]["path"])
    ledger = synth_research.load_claims_ledger(comp)
    assert ledger is not None
    by_id = {c["id"]: c for c in ledger.get("claims", [])}
    assert (
        by_id["C-1"]["corroboration_count"] == 1
    )  # two candidates, one URL -> 1 origin (AC-94)
    assert (
        by_id["C-2"]["confidence"] == "low"
    )  # post-citation-check synth-refine cap (AC-80)
    assert by_id["C-2"].get("introduced-by") == "synthesis"

    rdoc["research_answers"] = {
        "B-1": {"status": "answered", "source_ids": ["S-1"]},
        "B-2": {
            "status": "inconclusive",
            "text": "Cannot be decided without hardware traces.",
            "source_ids": ["S-1"],
        },
    }
    synth_state.atomic_write_json(rdir / "run.json", rdoc)

    rc_fin, out_fin, _ = _run_aw(
        ["synth", "finalize", run_id, "--apply", "--agent"], cwd=repo_a
    )
    assert rc_fin == 0, out_fin
    rec_fin = _parse_agent_record(out_fin)
    assert rec_fin["state"] == "finalized-clean"

    f_path = synth_finalize.resolve_record_path(repo_a, wdoc_id)
    assert f_path is not None and "reference" in f_path.parts
    ftext = f_path.read_text(encoding="utf-8")
    assert "## Facts" in ftext and "## Inferences" in ftext
    assert (
        "## Recommendations" in ftext and "## Contradictions and open evidence" in ftext
    )
    assert "C-2" in ftext
    assert "to-review" not in ftext and "- Readiness:" not in ftext

    ctx_a = artifact_meta.legacy_context(repo_a)
    matrix_id6 = rec["data"]["matrix_id6"]
    assert matrix_id6
    for rid in (wdoc_id, matrix_id6, rdoc["candidates"]["opus"]["id6"]):
        st = artifact_meta.read(rid, project_context=ctx_a)
        assert st.status == "reference"
        assert st.fields.get("outcome") == "informational"
        assert not st.fields.get("consumed_by")

    rc_ri, out_ri, _ = _run_aw(["research", "index", "--check"], cwd=repo_a)
    assert rc_ri == 0, out_ri


def test_e2e_scenario3b_research_uninvestigated_question_limitations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-02 Scenario 3b: uninvestigated question in split partition -> finalized-with-limitations exit 1 (AC-94)."""
    repo_b = _setup_e2e_env(tmp_path, monkeypatch, repo_name="s3b", fast_worktrees=True)
    q_brief_b = repo_b / "questions_b.md"
    q_brief_b.write_text(
        "# Split Research\n\n## Questions\n\n"
        "- Question one latency?\n"
        "- Question two durability?\n",
        encoding="utf-8",
    )
    _git(repo_b, "add", "questions_b.md")
    _git(repo_b, "commit", "-q", "-m", "add split research questions")

    monkeypatch.setattr(
        synth_dispatch,
        "_default_subprocess_launcher",
        _make_e2e_launcher(kind="research", fail_participants=("sol",)),
    )

    rc_b, out_b, _ = _run_aw(
        [
            "synth",
            "research",
            str(q_brief_b),
            "--set",
            "e2eres2",
            "--roster",
            "pair",
            "--mode",
            "quick",
            "--partition",
            "split",
            "--allow-reduced",
            "--apply",
            "--agent",
        ],
        cwd=repo_b,
    )
    assert rc_b in (0, 1), out_b
    run_id_b = _parse_agent_record(out_b)["run"]

    rc_fb, out_fb, _ = _run_aw(
        ["synth", "finalize", run_id_b, "--apply", "--agent"], cwd=repo_b
    )
    assert rc_fb == 1, out_fb
    rec_fb = _parse_agent_record(out_fb)
    assert rec_fb["state"] == "finalized-with-limitations"
    assert "question-incomplete" in rec_fb["data"]["blocking_conditions"]


# ==================================================================================================
# Scenario 4: SIGINT -> resume recovery (AC-8) and --prepare-only -> import --returns -> resume (AC-4/104)
# ==================================================================================================


@pytest.mark.skipif(
    os.name == "nt",
    reason="os.kill(pid, SIGINT) terminates the pytest-xdist worker process on Windows",
)
def test_e2e_scenario4a_sigint_interrupted_recovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-02 Scenario 4a: SIGINT during a live dispatch records interrupted (exit 1) and resume completes (AC-8)."""
    repo_a = _setup_e2e_env(tmp_path, monkeypatch, repo_name="s4a", fast_worktrees=True)
    brief_a = repo_a / "sigint-brief.md"
    brief_a.write_text(
        "# Interrupt Spec\n\n## Objectives\n\n- Recover cleanly after SIGINT.\n",
        encoding="utf-8",
    )
    _git(repo_a, "add", "sigint-brief.md")
    _git(repo_a, "commit", "-q", "-m", "add sigint brief")

    monkeypatch.setattr(
        synth_dispatch,
        "_default_subprocess_launcher",
        _make_e2e_launcher(kind="spec", interrupt_on_call=1),
    )

    rc_int, out_int, _ = _run_aw(
        [
            "synth",
            "spec",
            str(brief_a),
            "--set",
            "e2esig",
            "--roster",
            "pair",
            "--mode",
            "quick",
            "--concurrency",
            "1",
            "--apply",
            "--agent",
        ],
        cwd=repo_a,
    )
    assert rc_int == 1, out_int
    rec_int = _parse_agent_record(out_int)
    assert rec_int["state"] == "interrupted"
    run_id_a = rec_int["run"]

    rc_res, out_res, _ = _run_aw(
        ["synth", "resume", run_id_a, "--apply", "--agent"], cwd=repo_a
    )
    assert rc_res == 0, out_res
    rec_res = _parse_agent_record(out_res)
    assert rec_res["state"] == "ready-to-finalize"

    rc_fa, out_fa, _ = _run_aw(
        ["synth", "finalize", run_id_a, "--apply", "--agent"], cwd=repo_a
    )
    assert rc_fa == 0, out_fa
    assert _parse_agent_record(out_fa)["state"] == "finalized-clean"


def test_e2e_scenario4b_prepare_only_import_returns_and_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-02 Scenario 4b: --prepare-only -> import --returns -> resume completes without generation dispatches (AC-4, AC-104)."""
    repo_b = _setup_e2e_env(tmp_path, monkeypatch, repo_name="s4b", fast_worktrees=True)
    brief_b = repo_b / "prep-brief.md"
    brief_b.write_text(
        "# Prepared Spec\n\n## Objectives\n\n- Adopt external generation outputs cleanly.\n",
        encoding="utf-8",
    )
    _git(repo_b, "add", "prep-brief.md")
    _git(repo_b, "commit", "-q", "-m", "add prep brief")

    launched_b: List[Dict[str, Any]] = []
    monkeypatch.setattr(
        synth_dispatch,
        "_default_subprocess_launcher",
        _make_e2e_launcher(kind="spec", launched_log=launched_b),
    )

    rc_p, out_p, _ = _run_aw(
        [
            "synth",
            "spec",
            str(brief_b),
            "--set",
            "e2eprep",
            "--roster",
            "pair",
            "--mode",
            "quick",
            "--prepare-only",
            "--apply",
            "--agent",
        ],
        cwd=repo_b,
    )
    assert rc_p == 1, out_p
    rec_p = _parse_agent_record(out_p)
    assert rec_p["state"] == "prepared"
    assert launched_b == [], "prepare-only must launch zero dispatches"
    run_id_b = rec_p["run"]

    # Build external outboxes for each prepared generation dispatch and import via --returns
    rdir_b = synth_state.resolve_run_selector(repo_b, run_id_b, mutating=False).run_dir
    rdoc_b = json.loads((rdir_b / "run.json").read_text(encoding="utf-8"))
    prepared = rdoc_b["prepared_dispatches"]
    assert len(prepared) == 2

    manifest_entries: List[Dict[str, str]] = []
    ext_root = tmp_path / "external_returns"
    for idx, (did, info) in enumerate(sorted(prepared.items()), start=1):
        ob_dir = ext_root / did
        part = info["participant"]
        _write_outbox(
            ob_dir,
            run_id=run_id_b,
            did=did,
            stage=info["stage"],
            input_digest=info["input_digest"],
            doc_name="candidate.md",
            doc_body=(
                f"# External Spec by {part}\n\n"
                "## Overview\n\n"
                f"- R-{idx:02d}: External tool satisfied obligation B-1.\n\n"
                "## Acceptance criteria\n\n"
                "- AC-01: Verified externally.\n"
            ),
            coverage={"B-1": ["overview"]},
        )
        manifest_entries.append({"dispatch": did, "outbox": str(ob_dir)})

    manifest_path = ext_root / "returns.json"
    manifest_path.write_text(
        json.dumps(manifest_entries, indent=2) + "\n", encoding="utf-8"
    )

    rc_imp, out_imp, _ = _run_aw(
        [
            "synth",
            "import",
            run_id_b,
            "--returns",
            str(manifest_path),
            "--apply",
            "--agent",
        ],
        cwd=repo_b,
    )
    assert rc_imp == 0, out_imp
    _parse_agent_record(out_imp)

    rc_rb, out_rb, _ = _run_aw(
        ["synth", "resume", run_id_b, "--apply", "--agent"], cwd=repo_b
    )
    assert rc_rb == 0, out_rb
    assert _parse_agent_record(out_rb)["state"] == "ready-to-finalize"
    # Zero generation dispatches were launched by resume!
    assert not any(
        c["stage"] in ("generate", "generate-spec") for c in launched_b
    ), f"expected zero generation dispatches after import --returns, got: {launched_b}"
    assert any(c["stage"] in ("synthesize", "synthesize-spec") for c in launched_b)


# ==================================================================================================
# Scenario 5: Multi-backend check (repository, companion, home) + post-delete provenance (AC-71/105)
# ==================================================================================================


@pytest.mark.parametrize("backend", ["repository", "companion", "home"])
def test_e2e_scenario5_multi_backend_placements_and_post_delete_provenance(
    backend: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-02 Scenario 5: full CLI spec lifecycle across repository, companion, and home backends (AC-71, AC-105)."""
    aw_home = tmp_path / f"aw_home_{backend}"
    aw_home.mkdir(parents=True, exist_ok=True)
    cfg_root = tmp_path / f"xdg_{backend}"
    cfg_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg_root))

    # Write profiles & synth prefs into this backend's XDG dir
    cfg_dir = cfg_root / "agent-workflows"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    _write_user_config(tmp_path)
    shutil.copy2(
        tmp_path / "xdg_config" / "agent-workflows" / "runner-profiles.json",
        cfg_dir / "runner-profiles.json",
    )
    shutil.copy2(
        tmp_path / "xdg_config" / "agent-workflows" / "synth-preferences.json",
        cfg_dir / "synth-preferences.json",
    )

    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()

    repo = tmp_path / f"target_{backend}"
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    brief = repo / "backend-brief.md"
    brief.write_text(
        "# Multi-Backend Spec\n\n## Objectives\n\n- Keep provenance outside private caches.\n",
        encoding="utf-8",
    )
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "backend-e2e@example.invalid")
    _git(repo, "config", "user.name", "Backend E2E")

    expected_records_parent: Path
    if backend == "repository":
        (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
        (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "config" / "project.json").write_text(
            json.dumps(
                {"metadata_schema": 2, "records_backend": "repository"}, indent=2
            )
            + "\n",
            encoding="utf-8",
        )
        for sub in (
            ".aw/records/meta",
            ".aw/records/specs/draft",
            ".aw/records/specs/to-review",
            ".aw/records/research/active",
            ".aw/records/research/reference",
        ):
            (repo / sub).mkdir(parents=True, exist_ok=True)
        expected_records_parent = (repo / ".aw" / "records").resolve()
    elif backend == "companion":
        companion = tmp_path / f"companion_{backend}"
        companion.mkdir(parents=True, exist_ok=True)
        _git(companion, "init", "-q", "-b", "main")
        _git(companion, "config", "user.email", "backend-e2e@example.invalid")
        _git(companion, "config", "user.name", "Backend E2E")
        for sub in (
            "records/meta",
            "records/specs/draft",
            "records/specs/to-review",
            "records/research/active",
            "records/research/reference",
        ):
            (companion / sub).mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "config" / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "metadata_schema": 2,
                    "preset": "public-target-private-companion",
                    "delivery_mode": "tracked",
                    "records_backend": "companion",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        (repo / ".aw" / "config" / "local.json").write_text(
            json.dumps({"companion_dir": companion.resolve().as_posix()}, indent=2)
            + "\n",
            encoding="utf-8",
        )
        storage.write_local_attachment_record(
            repo, companion, f"proj-{backend}", ["config", "durable_state", "records"]
        )
        (repo / ".aw" / ".gitignore").write_text(
            "/config/local.json\n/state/\n/records/\n", encoding="utf-8"
        )
        expected_records_parent = (companion / "records").resolve()
    else:
        (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "config" / "project.json").write_text(
            json.dumps(
                {
                    "metadata_schema": 2,
                    "preset": "private-target",
                    "delivery_mode": "tracked",
                    "records_backend": "home",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
        expected_records_parent = aw_home.resolve()

    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "initial backend commit")

    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()

    # Stub external probes & fast worktrees
    monkeypatch.setattr(
        synth_config,
        "discover_runner_catalog",
        lambda r, **_kw: (
            ("anthropic/claude-opus-5-5", "openai/gpt-6.1-sol")
            if r == "oc"
            else ("gemini-3.8-flash-high",)
        ),
    )
    monkeypatch.setattr(
        synth_config,
        "default_host_read_only_checker",
        lambda _r: SimpleNamespace(satisfied=True, status="ok", detail=""),
    )
    monkeypatch.setattr(
        synth_budget,
        "discover_participant_limits",
        lambda *_a, **_kw: synth_budget.DiscoveredLimits(
            input_tokens=128000, output_tokens=16000, source="discovered"
        ),
    )
    monkeypatch.setattr(
        synth_dispatch, "backoff_seconds_for_retry", lambda _n, _fc: 0.0
    )
    monkeypatch.setattr(
        synth_dispatch,
        "observe_dispatch_identity",
        lambda runner, **_kw: synth_dispatch.IdentityObservation(
            identity_class="confirmed" if runner == "oc" else "echoed",
            observed={"model": _kw.get("requested_model")},
            session_id=None,
        ),
    )
    wt_base = tmp_path / f"wt-{backend}"
    wt_base.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(
        synth_dispatch,
        "ensure_dispatch_worktree",
        lambda _rr, *, run_id, label, stage, source_commit: (
            (wt_base / f"synth-{run_id}-{label}-{stage}").mkdir(
                parents=True, exist_ok=True
            )
            or (wt_base / f"synth-{run_id}-{label}-{stage}")
        ),
    )
    monkeypatch.setattr(
        synth_dispatch,
        "remove_dispatch_worktree",
        lambda _rr, wp, *, prune=True: (shutil.rmtree(wp, ignore_errors=True) or True),
    )
    monkeypatch.setattr(
        synth_dispatch,
        "check_worktree_modifications",
        lambda _wt, *, dispatch_id=None: (False, []),
    )
    monkeypatch.setattr(
        synth_dispatch,
        "_default_subprocess_launcher",
        _make_e2e_launcher(kind="spec"),
    )

    # Start & finalize clean multi-model spec run via CLI
    rc_s, out_s, _ = _run_aw(
        [
            "synth",
            "spec",
            str(brief),
            "--set",
            f"e2ebk{backend[:3]}",
            "--roster",
            "pair",
            "--mode",
            "quick",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_s == 0, out_s
    rec_s = _parse_agent_record(out_s)
    run_id = rec_s["run"]
    wid = rec_s["data"]["working_doc_id6"]
    brief_id6 = rec_s["data"]["brief_id6"]
    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir

    rc_f, out_f, _ = _run_aw(
        ["synth", "finalize", run_id, "--apply", "--agent"], cwd=repo
    )
    assert rc_f == 0, out_f
    rec_f = _parse_agent_record(out_f)
    assert rec_f["state"] == "finalized-clean"
    assert rec_f["data"]["auto_advance"] == "multi-model"

    spec_path = synth_finalize.resolve_record_path(repo, wid)
    brief_path = synth_finalize.resolve_record_path(repo, brief_id6)
    assert spec_path is not None and spec_path.resolve().is_relative_to(
        expected_records_parent
    )
    assert brief_path is not None and brief_path.resolve().is_relative_to(
        expected_records_parent
    )
    assert "to-review" in spec_path.parts
    assert "reference" in brief_path.parts

    if backend in ("companion", "home"):
        assert not (repo / ".aw" / "records").exists()

    moved_comp = research_contract.companion_dir_for(brief_path)
    assert moved_comp.is_dir() and moved_comp.resolve().is_relative_to(
        expected_records_parent
    )

    # Delete disposable run directory and verify provenance survives with zero session IDs (AC-71, AC-105)
    shutil.rmtree(rdir)
    for req_file in ("run.json", "events.jsonl", "journal.json", "receipt.json"):
        fpath = moved_comp / req_file
        assert fpath.is_file(), f"{backend}: missing {req_file} after run_dir deletion"
        assert "session_id" not in fpath.read_text(encoding="utf-8")

    disp_files = list((moved_comp / "dispatches").glob("d*.json"))
    assert disp_files
    for df in disp_files:
        assert "session_id" not in json.loads(df.read_text(encoding="utf-8"))

    rroot = research_contract.resolve_research_root(repo)
    assert research_index.check_drift(repo, rroot) == []


# ==================================================================================================
# Scenario 6: Multi-synthesizer selection E2E (Set synth-multisyn, IPD 20pox-cox59, backlog 12sej-sef30)
# ==================================================================================================


def test_e2e_multisyn_spec_auto_blind_selector_and_from_run_reuse_refine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03.2 (a), (d), (e): 3-participant spec run with --synthesizers opus,sol (blind selector gem), --from-run --reuse refine exclusion, and clean checks."""
    repo = _setup_e2e_env(
        tmp_path, monkeypatch, repo_name="ms_auto", fast_worktrees=True
    )
    brief = repo / "multisyn-brief.md"
    brief.write_text(
        "# Multi-Synthesizer Policy\n\n## Objectives\n\n"
        "- Guarantee deterministic alternative synthesis selection.\n"
        "- Keep unselected syntheses strictly at candidate-level matrix provenance.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "multisyn-brief.md")
    _git(repo, "commit", "-q", "-m", "add multisyn auto brief")

    launched: List[Dict[str, Any]] = []
    monkeypatch.setattr(
        synth_dispatch,
        "_default_subprocess_launcher",
        _make_e2e_launcher(
            kind="spec",
            distinct_synth_markers=True,
            selector_choose_blind="S-A",
            launched_log=launched,
        ),
    )

    # (a) 3-participant spec run (opus, gem, sol) with --synthesizers opus,sol -> auto blind selector (gem)
    rc, out, _ = _run_aw(
        [
            "synth",
            "spec",
            str(brief),
            "--set",
            "msauto1",
            "--roster",
            "trio",
            "--synthesizers",
            "opus,sol",
            "--mode",
            "quick",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc == 0, out
    rec = _parse_agent_record(out)
    assert rec["state"] == "ready-to-finalize"
    run_id = rec["run"]
    wdoc_id = rec["data"]["working_doc_id6"]
    matrix_id = rec["data"]["matrix_id6"]

    # Confirm blind selector ran on gem
    sel_calls = [c for c in launched if c["stage"] == "select-synthesis"]
    assert len(sel_calls) == 1
    assert sel_calls[0]["participant"] == "gem"

    # Finalize cleanly to to-review (auto_advance: multi-model)
    rc_fin, out_fin, _ = _run_aw(
        ["synth", "finalize", run_id, "--apply", "--agent"], cwd=repo
    )
    assert rc_fin == 0, out_fin
    rec_fin = _parse_agent_record(out_fin)
    assert rec_fin["state"] == "finalized-clean"
    assert rec_fin["data"]["auto_advance"] == "multi-model"

    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    alt_map = rdoc["alternative_syntheses"]
    assert set(alt_map.keys()) == {"opus", "sol"}
    sel_info = rdoc["synthesis_selection"]
    selected_id6 = sel_info["selected_id6"]
    selected_part = sel_info["selected_participant"]
    assert selected_part in ("opus", "sol")
    unselected_part = "sol" if selected_part == "opus" else "opus"
    unselected_id6 = alt_map[unselected_part]["id6"]

    # Unselected synthesis is a tracked reference/YYYYMM/ record with run_role=alternative-synthesis,
    # outcome=informational, consumed_by=[wdoc_id]
    ctx = artifact_meta.legacy_context(repo)
    unsel_path = synth_finalize.resolve_record_path(repo, unselected_id6)
    assert unsel_path is not None and "reference" in unsel_path.parts
    unsel_state = artifact_meta.read(unselected_id6, project_context=ctx)
    assert unsel_state.status == "reference"
    assert unsel_state.fields.get("run_role") == "alternative-synthesis"
    assert unsel_state.fields.get("outcome") == "informational"
    assert unsel_state.fields.get("consumed_by") == [wdoc_id]

    # Selected reconciliation matrix contains the unselected synthesis strictly as a
    # candidate-level source row (origin='alternative-synthesis', disposition='rejected', target=None)
    restored_matrix = rdoc.get("restored_matrix") or []
    alt_rows = [
        row for row in restored_matrix if row.get("origin") == "alternative-synthesis"
    ]
    assert len(alt_rows) == 1, f"expected 1 unselected alternative row, got {alt_rows}"
    assert alt_rows[0]["disposition"] == "rejected"
    assert alt_rows[0]["target"] is None
    assert any(
        unselected_id6 in str(src.get("ref", ""))
        for src in (alt_rows[0].get("sources") or [])
    )
    matrix_path = synth_finalize.resolve_record_path(repo, matrix_id)
    assert matrix_path is not None and unselected_id6 in matrix_path.read_text(
        encoding="utf-8"
    )

    # Working spec body contains selected marker, zero unselected marker text, and ## Synthesis provenance
    spec_path = synth_finalize.resolve_record_path(repo, wdoc_id)
    assert spec_path is not None and "to-review" in spec_path.parts
    spec_text = spec_path.read_text(encoding="utf-8")
    assert "## Synthesis provenance" in spec_text
    body_before_prov, prov_section = spec_text.split("## Synthesis provenance", 1)
    marker_for = {
        "opus": "UNIQUE_SYNTH_CLAUSE_ALPHA",
        "sol": "UNIQUE_SYNTH_CLAUSE_BRAVO",
    }
    assert marker_for[selected_part] in body_before_prov
    assert marker_for[unselected_part] not in body_before_prov
    assert unselected_id6 in prov_section
    assert selected_id6 in prov_section
    assert "selector dispatch" in prov_section

    # (d) --from-run <completed-multisyn-run> --reuse refine never copies selected or unselected
    # alternative-synthesis records as candidates (37jip-mej96 R-44)
    rc_reuse, out_reuse, _ = _run_aw(
        [
            "synth",
            "spec",
            str(brief),
            "--set",
            "msauto1",
            "--from-run",
            run_id,
            "--reuse",
            "refine",
            "--roster",
            "trio",
            "--mode",
            "quick",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_reuse in (0, 1), out_reuse
    rec_reuse = _parse_agent_record(out_reuse)
    assert rec_reuse["state"] == "ready-to-finalize"
    run2_id = rec_reuse["run"]
    rdir2 = synth_state.resolve_run_selector(repo, run2_id, mutating=False).run_dir
    rdoc2 = json.loads((rdir2 / "run.json").read_text(encoding="utf-8"))
    alt_ids = {alt_map["opus"]["id6"], alt_map["sol"]["id6"]}
    cand_map2 = rdoc2.get("candidates") or {}
    assert set(cand_map2.keys()) == {"opus", "gem", "sol"}
    for lbl, cinfo in cand_map2.items():
        cid6 = cinfo["id6"]
        assert cid6 not in alt_ids
        cst = artifact_meta.read(cid6, project_context=ctx)
        assert cst.fields.get("run_role") == "candidate"
        reused_from = str(cst.fields.get("reused_from") or "")
        for aid in alt_ids:
            assert (
                aid not in reused_from
            ), f"candidate {lbl} ({cid6}) reused alternative-synthesis {aid}: {reused_from}"

    rc_fin2, out_fin2, _ = _run_aw(
        ["synth", "finalize", run2_id, "--apply", "--agent"], cwd=repo
    )
    assert rc_fin2 == 0, out_fin2
    assert _parse_agent_record(out_fin2)["state"] == "finalized-clean"

    # (e) aw check meta, aw research index --check, and aw sanitize --agent return zero defects
    rc_cm, out_cm, _ = _run_aw(["check", "meta", "--agent"], cwd=repo)
    assert rc_cm == 0, out_cm
    rc_ri, out_ri, _ = _run_aw(["research", "index", "--check"], cwd=repo)
    assert rc_ri == 0, out_ri
    rc_san, out_san, _ = _run_aw(["sanitize", "--agent"], cwd=repo)
    assert rc_san == 0, out_san
    san_lines = [json.loads(ln) for ln in out_san.splitlines() if ln.strip()]
    san_res = next(r for r in san_lines if r.get("kind") == "result")
    assert san_res["outcome"] == "clean"
    assert int(san_res.get("findings", 0)) == 0


def test_e2e_multisyn_spec_two_participant_human_decide_and_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03.2 (b), (e): 2-participant spec run pauses in synthesis-selection-needed, resolved by aw synth decide selection, resumed, finalized cleanly."""
    repo = _setup_e2e_env(
        tmp_path, monkeypatch, repo_name="ms_human", fast_worktrees=True
    )
    brief = repo / "pair-brief.md"
    brief.write_text(
        "# Pair Multi-Synth Spec\n\n## Objectives\n\n"
        "- Pause for maintainer selection when all roster members synthesize.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "pair-brief.md")
    _git(repo, "commit", "-q", "-m", "add pair multisyn brief")

    launched: List[Dict[str, Any]] = []
    monkeypatch.setattr(
        synth_dispatch,
        "_default_subprocess_launcher",
        _make_e2e_launcher(
            kind="spec",
            distinct_synth_markers=True,
            launched_log=launched,
        ),
    )

    # 1. Start 2-participant run with --synthesizers opus,sol -> pauses automatically in waiting-for-human
    rc1, out1, _ = _run_aw(
        [
            "synth",
            "spec",
            str(brief),
            "--set",
            "mspair1",
            "--roster",
            "pair",
            "--synthesizers",
            "opus,sol",
            "--mode",
            "quick",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc1 == 1, out1
    rec1 = _parse_agent_record(out1)
    assert rec1["state"] == "waiting-for-human"
    assert (
        rec1.get("reason") or rec1["data"].get("reason")
    ) == "synthesis-selection-needed"
    run_id = rec1["run"]
    assert not any(c["stage"] == "select-synthesis" for c in launched)

    # Bare resume before decide exits 2 selection-pending
    rc_pend, out_pend, _ = _run_aw(
        ["synth", "resume", run_id, "--apply", "--agent"], cwd=repo
    )
    assert rc_pend == 2, out_pend
    assert _parse_single_agent_line_from_e2e(out_pend)["code"] == "selection-pending"

    # Human status shows synthesis-selection-needed and alternatives
    rc_sth, out_sth, _ = _run_aw(["synth", "status", run_id, "--no-color"], cwd=repo)
    assert rc_sth == 1, out_sth
    assert "synthesis-selection-needed" in out_sth
    assert "Alternative opus" in out_sth and "Alternative sol" in out_sth

    # 2. Decide selection choosing sol with --by-human
    rc_dec, out_dec, _ = _run_aw(
        [
            "synth",
            "decide",
            run_id,
            "selection",
            "--choose",
            "sol",
            "--message",
            "Sol synthesis has cleaner failure boundaries",
            "--by-human",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_dec == 0, out_dec
    rec_dec = _parse_agent_record(out_dec)
    assert rec_dec["data"]["selected_participant"] == "sol"

    # Repeat decide exits 2 selection-already-decided
    rc_dup, out_dup, _ = _run_aw(
        [
            "synth",
            "decide",
            run_id,
            "selection",
            "--choose",
            "opus",
            "--message",
            "duplicate",
            "--by-human",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_dup == 2, out_dup
    assert _parse_agent_record(out_dup)["code"] == "selection-already-decided"

    # 3. Resume and finalize cleanly
    rc_res, out_res, _ = _run_aw(
        ["synth", "resume", run_id, "--apply", "--agent"], cwd=repo
    )
    assert rc_res == 0, out_res
    rec_res = _parse_agent_record(out_res)
    assert rec_res["state"] == "ready-to-finalize"
    wdoc_id = rec_res["data"]["working_doc_id6"]

    rc_fin, out_fin, _ = _run_aw(
        ["synth", "finalize", run_id, "--apply", "--agent"], cwd=repo
    )
    assert rc_fin == 0, out_fin
    rec_fin = _parse_agent_record(out_fin)
    assert rec_fin["state"] == "finalized-clean"
    assert rec_fin["data"]["auto_advance"] == "multi-model"

    # Verify sol selected, opus unselected only in matrix and reference/YYYYMM/
    spec_path = synth_finalize.resolve_record_path(repo, wdoc_id)
    assert spec_path is not None and "to-review" in spec_path.parts
    spec_text = spec_path.read_text(encoding="utf-8")
    body_before_prov, prov_section = spec_text.split("## Synthesis provenance", 1)
    assert "UNIQUE_SYNTH_CLAUSE_BRAVO" in body_before_prov
    assert "UNIQUE_SYNTH_CLAUSE_ALPHA" not in body_before_prov
    assert "maintainer (aw synth decide)" in prov_section

    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    opus_alt_id6 = rdoc["alternative_syntheses"]["opus"]["id6"]
    ctx = artifact_meta.legacy_context(repo)
    opus_state = artifact_meta.read(opus_alt_id6, project_context=ctx)
    assert opus_state.status == "reference"
    assert opus_state.fields.get("run_role") == "alternative-synthesis"
    assert opus_state.fields.get("outcome") == "informational"
    assert opus_state.fields.get("consumed_by") == [wdoc_id]

    # Clean repository integrity and leak checks
    assert _run_aw(["check", "meta", "--agent"], cwd=repo)[0] == 0
    assert _run_aw(["research", "index", "--check"], cwd=repo)[0] == 0
    rc_san, out_san, _ = _run_aw(["sanitize", "--agent"], cwd=repo)
    assert rc_san == 0, out_san
    san_res = next(
        json.loads(ln)
        for ln in out_san.splitlines()
        if ln.strip() and json.loads(ln).get("kind") == "result"
    )
    assert san_res["outcome"] == "clean" and int(san_res.get("findings", 0)) == 0


def _parse_single_agent_line_from_e2e(stdout: str) -> Dict[str, Any]:
    return _parse_agent_record(stdout)


def test_e2e_multisyn_research_human_selection_and_citation_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03.2 (c), (e): research run with --synthesizers opus,sol --selection-mode human, maintainer decide, post-reconciliation citation checks, and clean finalization."""
    repo = _setup_e2e_env(
        tmp_path, monkeypatch, repo_name="ms_res", fast_worktrees=True
    )
    q_brief = repo / "multisyn-questions.md"
    q_brief.write_text(
        "# Multi-Synth Latency Research\n\n## Questions\n\n"
        "- What is the measured median cache latency under sustained load?\n",
        encoding="utf-8",
    )
    _git(repo, "add", "multisyn-questions.md")
    _git(repo, "commit", "-q", "-m", "add multisyn research brief")

    launched: List[Dict[str, Any]] = []
    monkeypatch.setattr(
        synth_dispatch,
        "_default_subprocess_launcher",
        _make_e2e_launcher(
            kind="research",
            distinct_synth_markers=True,
            launched_log=launched,
        ),
    )

    # 1. Start research run with --synthesizers opus,sol --selection-mode human
    rc1, out1, _ = _run_aw(
        [
            "synth",
            "research",
            str(q_brief),
            "--set",
            "msres1",
            "--roster",
            "pair",
            "--synthesizers",
            "opus,sol",
            "--selection-mode",
            "human",
            "--mode",
            "thorough",
            "--refine-cap",
            "0",
            "--synth-refine-cap",
            "1",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc1 == 1, out1
    rec1 = _parse_agent_record(out1)
    assert rec1["state"] == "waiting-for-human"
    assert (
        rec1.get("reason") or rec1["data"].get("reason")
    ) == "synthesis-selection-needed"
    run_id = rec1["run"]

    # 2. Maintainer selects opus
    rc_dec, out_dec, _ = _run_aw(
        [
            "synth",
            "decide",
            run_id,
            "selection",
            "--choose",
            "opus",
            "--message",
            "Opus report preserves primary citations clearly",
            "--by-human",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_dec == 0, out_dec
    _parse_agent_record(out_dec)

    # 3. Resume -> completes post-reconciliation citation checks and reaches ready-to-finalize
    rc_res, out_res, _ = _run_aw(
        ["synth", "resume", run_id, "--apply", "--agent"], cwd=repo
    )
    assert rc_res == 0, out_res
    rec_res = _parse_agent_record(out_res)
    assert rec_res["state"] == "ready-to-finalize"
    wdoc_id = rec_res["data"]["working_doc_id6"]

    # Verify both pre- and post-reconciliation citation checks (verify dispatches) ran
    verify_calls = [c for c in launched if c["stage"] == "verify"]
    assert (
        len(verify_calls) >= 2
    ), f"expected pre- and post-reconciliation verify calls, got {verify_calls}"

    # 4. Finalize cleanly -> outcome: informational, empty consumed_by
    rc_fin, out_fin, _ = _run_aw(
        ["synth", "finalize", run_id, "--apply", "--agent"], cwd=repo
    )
    assert rc_fin == 0, out_fin
    rec_fin = _parse_agent_record(out_fin)
    assert rec_fin["state"] == "finalized-clean"

    rdir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
    sol_alt_id6 = rdoc["alternative_syntheses"]["sol"]["id6"]
    ctx = artifact_meta.legacy_context(repo)

    for rid in (wdoc_id, sol_alt_id6):
        st = artifact_meta.read(rid, project_context=ctx)
        assert st.status == "reference"
        assert st.fields.get("outcome") == "informational"
        assert not st.fields.get("consumed_by")

    sol_st = artifact_meta.read(sol_alt_id6, project_context=ctx)
    assert sol_st.fields.get("run_role") == "alternative-synthesis"

    alt_rows = [
        row
        for row in (rdoc.get("restored_matrix") or [])
        if row.get("origin") == "alternative-synthesis"
    ]
    assert len(alt_rows) == 1
    assert alt_rows[0]["disposition"] == "rejected"
    assert alt_rows[0]["target"] is None

    # Clean repository integrity and leak checks
    assert _run_aw(["check", "meta", "--agent"], cwd=repo)[0] == 0
    assert _run_aw(["research", "index", "--check"], cwd=repo)[0] == 0
    rc_san, out_san, _ = _run_aw(["sanitize", "--agent"], cwd=repo)
    assert rc_san == 0, out_san
    san_res = next(
        json.loads(ln)
        for ln in out_san.splitlines()
        if ln.strip() and json.loads(ln).get("kind") == "result"
    )
    assert san_res["outcome"] == "clean" and int(san_res.get("findings", 0)) == 0


def test_iter_type_files_prunes_valid_companion_dirs_and_preserves_non_research_data_dirs(
    tmp_path: Path,
) -> None:
    """Behavioral regression: _iter_type_files excludes valid .data companion trees while keeping regular and non-research .data docs."""
    repo = tmp_path / "repo"
    research_root = repo / ".aw" / "records" / "research"
    active_dir = research_root / "active"
    active_dir.mkdir(parents=True, exist_ok=True)

    owner_stem = "20261229-demo-01-abc123-report.research-report"
    regular_doc = active_dir / f"{owner_stem}.md"
    regular_doc.write_text("---\nstatus: active\n---\n# Report\n", encoding="utf-8")

    comp_dir = active_dir / f"{owner_stem}.data"
    comp_nested_dir = comp_dir / "nested" / "sub"
    comp_nested_dir.mkdir(parents=True, exist_ok=True)
    comp_top_md = comp_dir / "notes.md"
    comp_top_md.write_text(
        "---\nstatus: active\n---\n# Companion Note\n", encoding="utf-8"
    )
    comp_nested_md = (
        comp_nested_dir / "20261229-demo-02-def456-inner.research-report.md"
    )
    comp_nested_md.write_text(
        "---\nstatus: active\n---\n# Nested Companion Doc\n", encoding="utf-8"
    )

    non_research_data = active_dir / "notes.data"
    non_research_data.mkdir(parents=True, exist_ok=True)
    non_research_doc = (
        non_research_data / "20261229-demo-03-ghi789-valid.research-report.md"
    )
    non_research_doc.write_text(
        "---\nstatus: active\n---\n# Non-Research Data Doc\n", encoding="utf-8"
    )

    sym_companion_md = active_dir / "linked-companion.md"
    os.symlink(comp_top_md, sym_companion_md)

    found = list(check_engine._iter_type_files(repo, "research"))
    found_resolved = {p.resolve() for p in found}

    assert regular_doc.resolve() in found_resolved
    assert non_research_doc.resolve() in found_resolved
    assert comp_top_md.resolve() not in found_resolved
    assert comp_nested_md.resolve() not in found_resolved
    assert sym_companion_md not in found
    assert (
        research_contract.companion_owner_stem(comp_nested_md, research_root)
        == owner_stem
    )
