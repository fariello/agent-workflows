"""Behavioral tests for agent_workflows.synth_engine (spec, research, import, reject, decide, reduced).

Covers IPD 18piz-mus56 (Order 10 of Set awsynth) and specification 37jip-mej96 requirements
R-02, R-03, R-04, R-04a, R-05, R-06, R-06a, R-28a, R-40, R-44, R-46, R-49, R-60, R-61, R-68,
R-76, R-85, R-86a, R-88, R-95, R-97, R-98, R-121, and R-122.
"""

from __future__ import annotations

import atexit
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
    attention,
    research_archive,
    research_contract,
    runner_profiles,
    runner_shared,
    synth_dispatch,
    synth_engine,
    synth_state,
    synth_templates,
)

# Per-test @pytest.mark.core on 3 fast behavioral invariants per AGENTS.md Core-Tier Marker
# Authoring so synth_engine retains strong core coverage while bare `python3 -m pytest` stays
# strictly under the 30.00s core-tier wall-time budget; all remaining multi-run integration
# tests run in explicit targeted pytest invocations and in the thorough tier (`make test-all`).


# ==================================================================================================
# Fast migrated git repo fixture & scripted ACE subprocess double
# ==================================================================================================

_TEMPLATE_REPO_CACHE: Dict[str, Tuple[Path, str]] = {}


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"git {' '.join(args)} failed: {res.stderr}"
    return res.stdout.strip()


def _get_template_repo() -> Tuple[Path, str]:
    cached = _TEMPLATE_REPO_CACHE.get("default")
    if cached is not None and cached[0].is_dir():
        return cached
    base = Path(tempfile.mkdtemp(prefix="aw-synth-engine-tpl-"))
    atexit.register(lambda d=base: shutil.rmtree(d, ignore_errors=True))
    repo = base / "repo"
    repo.mkdir(parents=True, exist_ok=True)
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
    (repo / "README.md").write_text("# Synth Engine Demo Repo\n", encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "synth-test@example.invalid")
    _git(repo, "config", "user.name", "Synth Test")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "initial commit")
    commit = _git(repo, "rev-parse", "HEAD")
    _TEMPLATE_REPO_CACHE["default"] = (repo, commit)
    return repo, commit


def _init_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Tuple[Path, str, runner_profiles.ProfileConfig]:
    """Create a fast migrated git repo with fast worktree shims and a 3-profile runner config."""
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    tpl_repo, commit = _get_template_repo()
    repo = tmp_path / "repo"
    shutil.copytree(tpl_repo, repo)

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
    monkeypatch.setattr(
        synth_dispatch,
        "backoff_seconds_for_retry",
        lambda _n, _fc: 0.0,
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

    pfile = tmp_path / "runner-profiles.json"
    pfile.write_text(
        json.dumps(
            {
                "schema_version": 2,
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
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    prof_cfg = runner_profiles.load(pfile)
    return repo, commit, prof_cfg


def _catalog_probes() -> Dict[str, Any]:
    from types import SimpleNamespace

    return {
        "oc_catalog_probe": lambda: [
            "anthropic/claude-opus-5-5",
            "openai/gpt-6.1-sol",
        ],
        "agy_catalog_probe": lambda: ["gemini-3.8-flash-high"],
        "host_capability_checker": lambda _r: SimpleNamespace(
            satisfied=True, status="ok", detail=""
        ),
        "opencode_limits_probe": lambda _m: synth_budget.DiscoveredLimits(
            input_tokens=120000, output_tokens=16000, source="opencode-verbose"
        ),
    }


from agent_workflows import synth_budget  # noqa: E402


def _make_valid_spec_body(title: str, req_prefix: str = "R-01") -> str:
    return (
        f"# {title}\n\n"
        "## Overview\n\n"
        f"- {req_prefix}: The system must enforce strict boundaries for every request.\n\n"
        "## Acceptance criteria\n\n"
        "- AC-01: Observable output matches expected exit codes.\n"
    )


def _make_valid_research_body(title: str, claim_text: str) -> str:
    return (
        f"# {title}\n\n"
        "## Facts\n\n"
        f"- {claim_text} (S-1).\n\n"
        "## Inferences\n\n"
        "- The measured behavior supports bounded retries.\n\n"
        "## Recommendations\n\n"
        "- Keep default caps conservative.\n\n"
        "## Contradictions and open evidence\n\n"
        "- None.\n"
    )


def _all_q_objectives() -> Dict[str, Dict[str, str]]:
    return {
        f"Q-{i}": {"status": "applies", "reason": f"Addressed for objective Q-{i}."}
        for i in range(1, 10)
    }


class _FakeProc:
    def __init__(self, rc: int = 0, stdout: str = "", stderr: str = "") -> None:
        self.pid = 424242
        self.returncode: Optional[int] = rc
        self.stdout = io.BytesIO(stdout.encode("utf-8"))
        self.stderr = io.BytesIO(stderr.encode("utf-8"))
        self._stdout = stdout
        self._stderr = stderr

    def poll(self) -> Optional[int]:
        return self.returncode

    def wait(self, timeout: Optional[float] = None) -> int:
        assert self.returncode is not None
        return self.returncode

    def communicate(self, timeout: Optional[float] = None) -> Tuple[str, str]:
        return self._stdout, self._stderr

    def send_signal(self, sig: int) -> None:
        self.returncode = -int(sig)

    def terminate(self) -> None:
        self.returncode = -15

    def kill(self) -> None:
        self.returncode = -9


def _write_outbox(
    outbox_dir: Path,
    *,
    run_id: str,
    did: str,
    stage: str,
    input_digest: str,
    doc_name: Optional[str] = None,
    doc_body: Optional[str] = None,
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
        "coverage": (
            {"B-1": ["overview"]}
            if stage
            in (
                "generate",
                "generate-spec",
                "generate-research",
                "synthesize",
                "synthesize-spec",
                "synthesize-research",
            )
            else None
        ),
        "notes": "scripted double",
    }
    if stage in ("generate", "generate-spec", "generate-research"):
        payload["quality_objectives"] = _all_q_objectives()
    if extra:
        payload.update(extra)
    (outbox_dir / "outcome.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )


def _extract_prompt_and_stage(
    argv: Sequence[str], cwd: Path
) -> Tuple[str, str, str, str, str, Optional[str], int]:
    """Read staged prompt from argv (--file for oc or -p for agy) and extract metadata."""
    import re

    prompt_text = ""
    if "--file" in argv:
        fidx = argv.index("--file")
        p_rel = argv[fidx + 1]
        prompt_text = (cwd / p_rel).read_text(encoding="utf-8")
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
    assert (
        m_run and m_did and m_stg and m_dig
    ), f"could not parse prompt fields: {prompt_text[:300]}"
    return (
        m_run.group(1),
        m_did.group(1),
        m_stg.group(1),
        m_dig.group(1),
        prompt_text,
        m_sub.group(1) if m_sub else None,
        int(m_rev.group(1)) if m_rev else 0,
    )


def _make_scripted_launcher(
    *,
    kind: str = "spec",
    fail_participants: Sequence[str] = (),
    add_conflict: bool = False,
    captured_prompts: Optional[List[Dict[str, Any]]] = None,
    citation_verdict_value: str = "verified",
) -> Callable[..., Any]:
    """Build a deterministic in-process subprocess_launcher for spec and research stage graphs."""
    fail_set = set(fail_participants)

    def _launcher(
        argv: Sequence[str],
        *,
        cwd: Path,
        env: Mapping[str, str],
    ) -> _FakeProc:
        run_id, did, stage, input_digest, ptext, subject, subj_rev = (
            _extract_prompt_and_stage(argv, cwd)
        )
        # Identify participant from cwd name synth-<run>-<label>-<stage>
        after_run = cwd.name[len(f"synth-{run_id}-") :]
        participant = after_run.split("-")[0]

        if captured_prompts is not None:
            captured_prompts.append(
                {
                    "run_id": run_id,
                    "did": did,
                    "stage": stage,
                    "participant": participant,
                    "argv": list(argv),
                    "prompt_text": ptext,
                    "cwd": cwd,
                }
            )

        outbox = cwd / ".aw" / "state" / "lane-submissions" / did
        is_gen = stage in ("generate", "generate-spec", "generate-research")
        is_synth = stage in ("synthesize", "synthesize-spec", "synthesize-research")
        if is_gen and participant in fail_set:
            return _FakeProc(rc=1, stdout="simulated failure\n")

        if is_gen:
            if kind == "spec":
                req_num = 10 + (sum(ord(ch) for ch in participant) % 70)
                body = _make_valid_spec_body(
                    f"Spec Proposal by {participant}",
                    req_prefix=f"R-{req_num:02d}",
                )
                _write_outbox(
                    outbox,
                    run_id=run_id,
                    did=did,
                    stage=stage,
                    input_digest=input_digest,
                    doc_name="candidate.md",
                    doc_body=body,
                )
            else:
                claim_txt = f"Service latency stays under 50ms per {participant}."
                body = _make_valid_research_body(
                    f"Research Report by {participant}", claim_txt
                )
                extra = {
                    "claims": [
                        {
                            "id": "C-1",
                            "text": claim_txt,
                            "type": "fact",
                            "sources": ["S-1"],
                            "quotes": {"S-1": "Latency stayed below 50ms in testing."},
                            "confidence": "high",
                            "basis": "Primary benchmark.",
                            "impact": "high",
                        }
                    ],
                    "sources": [
                        {
                            "id": "S-1",
                            "locator": "https://example.org/bench",
                            "title": "Latency Benchmark",
                            "publisher": "Example Org",
                            "published": "2026-10-01",
                            "accessed": "2026-12-01",
                        },
                        {
                            "id": "S-2",
                            "locator": "https://example.org/future-note",
                            "title": "Future Note",
                            "publisher": "Example Org",
                            "published": "2099-01-01",
                            "accessed": "2026-12-01",
                        },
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
                    extra=extra,
                )
        elif stage == "review":
            extra_rev: Dict[str, Any] = {"findings": []}
            if subject is not None:
                extra_rev["subject"] = subject
                extra_rev["subject_revision"] = subj_rev
            _write_outbox(
                outbox,
                run_id=run_id,
                did=did,
                stage="review",
                input_digest=input_digest,
                extra=extra_rev,
            )
        elif is_synth:
            inputs_dir = cwd / ".aw" / "state" / "synth-inputs" / did
            manifest = json.loads(
                (inputs_dir / "manifest.json").read_text(encoding="utf-8")
            )
            cand_entries = list(manifest.get("candidates") or [])
            rows: List[Dict[str, Any]] = []
            merged_sections: List[str] = ["# Merged Specification\n\n## Overview\n"]
            row_idx = 1
            for entry in cand_entries:
                lbl = str(entry["label"])
                src_fname = str(entry["file"])
                src_text = (inputs_dir / src_fname).read_text(encoding="utf-8")
                # Quote every L2 heading and every R-* line so provenance passes R-43
                for line in src_text.splitlines():
                    s = line.strip()
                    if s.startswith("## ") or "- R-" in s:
                        quote = s[:120]
                        src_ref = (
                            "incumbent#overview"
                            if lbl == "incumbent"
                            else f"{lbl}@r0#overview"
                        )
                        rows.append(
                            {
                                "id": f"M-{row_idx}",
                                "topic": f"Topic {row_idx}",
                                "sources": [{"ref": src_ref, "quote": quote}],
                                "relation": "same",
                                "disposition": "adopted",
                                "target": "overview",
                                "origin": "incumbent"
                                if lbl == "incumbent"
                                else "candidate",
                                "rationale": "Supported by brief obligation B-1.",
                            }
                        )
                        row_idx += 1
                merged_sections.append(f"- R-01: Adopted requirement from {lbl}.")

            if kind == "spec":
                merged_body = (
                    "\n".join(merged_sections)
                    + "\n\n## Acceptance criteria\n\n- AC-01: Verified.\n"
                )
            else:
                merged_body = _make_valid_research_body(
                    "Merged Research Findings",
                    "Service latency stays under 50ms across verified measurements",
                )
                # Ensure overview anchor also exists for matrix target validation
                merged_body = "## Overview\n\nSummary.\n\n" + merged_body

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
                        "rationale": "Brief reserves concurrency default for maintainer.",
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
                        "basis": "Parallel execution cuts latency.",
                        "needs": "maintainer",
                    }
                )
            extra_s: Dict[str, Any] = {"matrix": rows, "conflicts": conflicts}
            if kind == "research":
                extra_s["claims"] = [
                    {
                        "id": "C-1",
                        "text": "Service latency stays under 50ms across verified measurements.",
                        "type": "fact",
                        "sources": ["S-1"],
                        "quotes": {"S-1": "Latency stayed below 50ms in testing."},
                        "confidence": "high",
                        "basis": "Primary benchmark.",
                        "impact": "high",
                    }
                ]
                extra_s["sources"] = [
                    {
                        "id": "S-1",
                        "locator": "https://example.org/bench",
                        "title": "Latency Benchmark",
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
                extra=extra_s,
            )
        elif stage == "verify":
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
                            sid: citation_verdict_value for sid in to_check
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

    return _launcher


def _snapshot_tree(root: Path) -> Dict[str, str]:
    """Capture relative-path -> sha256 map for byte-identity assertions."""
    snap: Dict[str, str] = {}
    if not root.exists():
        return snap
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            snap[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return snap


# ==================================================================================================
# V-01 (a) / AC-2: run_preview validates all checks and leaves disk byte-identical
# ==================================================================================================


@pytest.mark.core
def test_preview_thorough_three_participants_zero_side_effects(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "brief.md"
    brief.write_text(
        "# Cache Layer\n\n## Objectives\n- Provide bounded LRU eviction.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "brief.md")
    _git(repo, "commit", "-q", "-m", "add brief")

    repo_before = _snapshot_tree(repo)
    runs_before = _snapshot_tree(runner_shared.state_root(repo))

    res = synth_engine.run_preview(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="cachelyr",
        mode="thorough",
        gates="each",
        with_participants=[
            "opus=opus-high:opus55high",
            "gem=agy-gem:gemini38flashhigh",
            "sol=sol-med:gpt61solmedium",
        ],
        profile_config=prof_cfg,
        **_catalog_probes(),
    )

    assert res.exit_code == 0
    assert res.outcome == "preview"
    assert res.state == "previewed"
    assert res.applied is False
    disp = res.data["dispatches"]
    assert disp["Q"] == 29
    assert disp["W"] == 87
    assert disp["effective_ceiling"] == 40
    assert disp["M"] == 6
    assert set(res.data["providers"]) == {"anthropic", "google", "openai"}
    assert res.data["isolation"] == {
        "opus": "enforced",
        "gem": "instruction-only",
        "sol": "enforced",
    }
    assert res.data["nn_plan"]["end_nn"] <= 99
    assert len(res.data["gates"]) == 2
    assert _snapshot_tree(repo) == repo_before
    assert _snapshot_tree(runner_shared.state_root(repo)) == runs_before


# ==================================================================================================
# V-01 (b) / AC-26: N == 1 without incumbent creates working spec directly with no matrix
# ==================================================================================================


@pytest.mark.core
def test_single_participant_creates_working_spec_directly_no_matrix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "solo.md"
    brief.write_text(
        "# Retry Policy\n\n## Objectives\n- Bound retries cleanly.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "solo.md")
    _git(repo, "commit", "-q", "-m", "add solo brief")

    res = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="retrypol",
        mode="quick",
        with_participants=["opus=opus-high:opus55high"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
        **_catalog_probes(),
    )

    assert res.exit_code == 0
    assert res.state == "ready-to-finalize"
    assert res.data["working_doc_id6"] is not None
    assert res.data["matrix_id6"] is None
    # Verify working spec exists in specs/draft/ via publish_working_spec
    wdoc = artifact_meta.read(
        res.data["working_doc_id6"],
        project_context=artifact_meta.legacy_context(repo),
    )
    assert wdoc.type == "spec"
    assert wdoc.status == "draft"
    # Zero reconciliation-report records created
    rroot = research_contract.resolve_research_root(repo)
    assert not list(rroot.rglob("*.reconciliation-report.md"))


# ==================================================================================================
# V-01 (b): Research stage graph runs end to end through synth_engine.py
# ==================================================================================================


def test_research_stage_graph_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "q.md"
    brief.write_text(
        "# Latency Study\n\n## Questions\n- What is p99 latency under load?\n",
        encoding="utf-8",
    )
    _git(repo, "add", "q.md")
    _git(repo, "commit", "-q", "-m", "add research brief")

    res = synth_engine.run_start(
        repo,
        kind="research",
        brief_path=brief,
        set_id="latstudy",
        mode="quick",
        as_of="2026-12-01",
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
        ],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="research"),
        install_signals=False,
        **_catalog_probes(),
    )

    assert res.state == "ready-to-finalize"
    assert res.data["working_doc_id6"] is not None
    assert res.data["matrix_id6"] is not None
    run_dir = synth_state.resolve_run_selector(
        repo, res.run_id or "", mutating=False
    ).run_dir
    run_doc = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    comp = research_contract.companion_dir_for(repo / run_doc["brief"]["path"])
    assert (comp / "working.md").is_file()
    assert (comp / "claims.json").is_file()
    claims_doc = json.loads((comp / "claims.json").read_text(encoding="utf-8"))
    # S-2 has published 2099-01-01 > as_of 2026-12-01 -> tagged after_as_of
    s2 = next(
        s
        for s in claims_doc["sources"]
        if s.get("locator") == "https://example.org/future-note"
    )
    assert s2.get("after_as_of") is True


# ==================================================================================================
# V-01 (c) / AC-5: --from-spec (hidden/visible) and --research-from
# ==================================================================================================


def test_from_spec_hidden_and_visible_incumbent_and_research_from(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)

    # Create an incumbent spec via owner verb (synth_state.publish_working_spec helper or specs.run_new)
    inc_run_id, inc_run_dir = synth_state.create_run_dir(
        repo, set_id="incset", kind="spec", state="finalized-clean"
    )
    inc_comp = tmp_path / "inc_comp"
    inc_comp.mkdir()
    inc_body = _make_valid_spec_body("Incumbent Widget Spec", req_prefix="R-99")
    inc_pub = synth_state.publish_working_spec(
        repo,
        inc_run_dir,
        set_id="incset",
        slug="widget-incumbent",
        title="Incumbent Widget Spec",
        body=inc_body,
        summary="Incumbent spec",
        companion_dir=inc_comp,
        run_id=inc_run_id,
    )
    inc_bytes_before = inc_pub.path.read_bytes()

    # Refused on research runs (exit 2)
    res_brief = repo / "rq.md"
    res_brief.write_text("# Q\n\n## Questions\n- Is X safe?\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "add incumbent and briefs")

    with pytest.raises(synth_engine.SynthEngineError) as exc_fs:
        synth_engine.run_preview(
            repo,
            kind="research",
            brief_path=res_brief,
            from_spec=inc_pub.id6,
            with_participants=["opus=opus-high:opus55high"],
            profile_config=prof_cfg,
            **_catalog_probes(),
        )
    assert exc_fs.value.exit_code == 2

    # Create a finalized research findings record for --research-from
    fin_rec = synth_state.publish_research_record(
        repo,
        inc_run_dir,
        set_id="incset",
        kind="findings",
        slug="prior-study",
        summary="Finalized research study",
        body="# Prior Study\n\nRESEARCH_FROM_SECRET_TOKEN_7711\n",
        run_role="final",
        run_kind="research",
        ace="opencode",
        model="opus55high",
        companion_dir=inc_comp,
        target_status="active",
        run_id=inc_run_id,
    )
    synth_state.flush_deferred_body(repo, fin_rec.id6, inc_comp)
    synth_state.transition_research_record(
        repo, fin_rec.id6, "reference", outcome="informational"
    )

    with pytest.raises(synth_engine.SynthEngineError) as exc_rf:
        synth_engine.run_preview(
            repo,
            kind="research",
            brief_path=res_brief,
            research_from=fin_rec.id6,
            with_participants=["opus=opus-high:opus55high"],
            profile_config=prof_cfg,
            **_catalog_probes(),
        )
    assert exc_rf.value.exit_code == 2

    # Spec run with --from-spec X --incumbent hidden and --research-from
    spec_brief = repo / "revamp.md"
    spec_brief.write_text(
        "# Widget Revamp\n\n## Objectives\n- Modernize widget lifecycle.\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "add finalized research and spec brief")

    captured: List[Dict[str, Any]] = []
    res_hidden = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=spec_brief,
        set_id="revamp1",
        mode="quick",
        from_spec=inc_pub.id6,
        incumbent="hidden",
        research_from=fin_rec.id6,
        with_participants=["opus=opus-high:opus55high"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(
            kind="spec", captured_prompts=captured
        ),
        install_signals=False,
        **_catalog_probes(),
    )

    assert res_hidden.state == "ready-to-finalize"
    # N == 1 with hidden incumbent -> 2 sources -> synthesis ran and created a matrix!
    assert res_hidden.data["matrix_id6"] is not None
    gen_prompts = [c for c in captured if c["stage"].startswith("generate")]
    synth_prompts = [c for c in captured if c["stage"].startswith("synthesize")]
    assert gen_prompts and synth_prompts
    # Hidden incumbent withheld from generation, present in synthesis; research_from present in generation
    assert "R-99" not in gen_prompts[0]["prompt_text"]
    assert "RESEARCH_FROM_SECRET_TOKEN_7711" in gen_prompts[0]["prompt_text"]
    assert "R-99" in synth_prompts[0]["prompt_text"]
    # Incumbent spec untouched byte-for-byte
    assert inc_pub.path.read_bytes() == inc_bytes_before
    # Working spec carries from_spec lineage
    wmeta = artifact_meta.read(
        res_hidden.data["working_doc_id6"],
        project_context=artifact_meta.legacy_context(repo),
    )
    assert wmeta.fields.get("from_spec") == inc_pub.id6

    # Now test --incumbent visible: included in generator packet & records independence: incumbent-visible
    captured_vis: List[Dict[str, Any]] = []
    res_vis = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=spec_brief,
        set_id="revamp2",
        mode="quick",
        from_spec=inc_pub.id6,
        incumbent="visible",
        with_participants=["opus=opus-high:opus55high"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(
            kind="spec", captured_prompts=captured_vis
        ),
        install_signals=False,
        **_catalog_probes(),
    )
    assert res_vis.state == "ready-to-finalize"
    gen_vis = [c for c in captured_vis if c["stage"].startswith("generate")]
    assert "R-99" in gen_vis[0]["prompt_text"]
    vis_run_dir = synth_state.resolve_run_selector(
        repo, res_vis.run_id or "", mutating=False
    ).run_dir
    vis_doc = json.loads((vis_run_dir / "run.json").read_text(encoding="utf-8"))
    assert vis_doc.get("independence") == "incumbent-visible"


# ==================================================================================================
# V-03 (a) / AC-6 & AC-6b: candidate import preview, leak scan, unattributed facets, roster mismatch
# ==================================================================================================


def test_candidate_import_preview_leaks_facets_and_roster_match(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "imp.md"
    brief.write_text(
        "# Import Spec\n\n## Objectives\n- Merge imported drafts.\n", encoding="utf-8"
    )
    _git(repo, "add", "imp.md")
    _git(repo, "commit", "-q", "-m", "add imp brief")

    cand_clean = tmp_path / "cand_a.md"
    cand_clean.write_text(
        _make_valid_spec_body("Imported A", "R-IA1"), encoding="utf-8"
    )
    cand_b = tmp_path / "cand_b.md"
    cand_b.write_text(_make_valid_spec_body("Imported B", "R-IB1"), encoding="utf-8")
    cand_leak = tmp_path / "cand_leak.md"
    cand_leak.write_text(
        f"# Leaked\n\nSee {Path.home()}/secret/file.txt\n", encoding="utf-8"
    )

    # Leak refused without --allow-leaks --by-human
    with pytest.raises(synth_engine.SynthEngineError) as exc_lk:
        synth_engine.run_import_candidates(
            repo,
            kind="spec",
            brief_path=brief,
            set_id="imptest",
            candidates=[f"a={cand_leak}"],
            with_participants=["opus=opus-high:opus55high"],
            profile_config=prof_cfg,
            **_catalog_probes(),
        )
    assert exc_lk.value.code == "leak-detected"
    assert exc_lk.value.exit_code == 2

    # --allow-leaks without --by-human refused
    with pytest.raises(synth_engine.SynthEngineError) as exc_bh:
        synth_engine.run_import_candidates(
            repo,
            kind="spec",
            brief_path=brief,
            set_id="imptest",
            candidates=[f"a={cand_leak}"],
            allow_leaks=True,
            by_human=False,
            with_participants=["opus=opus-high:opus55high"],
            profile_config=prof_cfg,
            **_catalog_probes(),
        )
    assert exc_bh.value.exit_code == 2

    # --from-stage refine with label absent from roster -> import-roster-mismatch (AC-6b)
    with pytest.raises(synth_engine.SynthEngineError) as exc_rm:
        synth_engine.run_import_candidates(
            repo,
            kind="spec",
            brief_path=brief,
            set_id="imptest",
            from_stage="refine",
            candidates=[f"outsider={cand_clean}"],
            with_participants=["opus=opus-high:opus55high"],
            profile_config=prof_cfg,
            **_catalog_probes(),
        )
    assert exc_rm.value.code == "import-roster-mismatch"
    assert exc_rm.value.exit_code == 2

    # Preview without --apply writes nothing
    before = _snapshot_tree(repo)
    prev = synth_engine.run_import_candidates(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="imptest",
        from_stage="synthesize",
        candidates=[f"alpha={cand_clean}", f"beta={cand_b}@opencode/opus55high"],
        with_participants=["opus=opus-high:opus55high"],
        apply=False,
        profile_config=prof_cfg,
        **_catalog_probes(),
    )
    assert prev.exit_code == 0
    assert prev.outcome == "preview"
    assert _snapshot_tree(repo) == before

    # Apply under --from-stage synthesize accepts arbitrary labels and unattributed naming
    applied = synth_engine.run_import_candidates(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="imptest",
        mode="quick",
        from_stage="synthesize",
        candidates=[f"alpha={cand_clean}", f"beta={cand_b}@opencode/opus55high"],
        with_participants=["opus=opus-high:opus55high"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
        **_catalog_probes(),
    )
    assert applied.state == "ready-to-finalize"
    run_dir = synth_state.resolve_run_selector(
        repo, applied.run_id or "", mutating=False
    ).run_dir
    rdoc = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    alpha_path = Path(rdoc["candidates"]["alpha"]["path"]).name
    beta_path = Path(rdoc["candidates"]["beta"]["path"]).name
    # Unattributed candidate carries no ACE or model facet
    assert ".opencode." not in alpha_path and ".opus55high." not in alpha_path
    assert alpha_path.endswith(".source-draft.md")
    assert ".opencode.opus55high.source-draft.md" in beta_path


# ==================================================================================================
# V-03 (b) / AC-4, AC-93, AC-104: --prepare-only, resume, --request-id, and import --returns
# ==================================================================================================


def test_prepare_only_resume_and_import_returns_full_and_partial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "prep.md"
    brief.write_text(
        "# Prep Spec\n\n## Objectives\n- Prepare prompts.\n", encoding="utf-8"
    )
    _git(repo, "add", "prep.md")
    _git(repo, "commit", "-q", "-m", "add prep brief")

    # 1. --prepare-only --apply + --request-id idempotency (AC-4, R-04a)
    launched: List[Dict[str, Any]] = []
    prep = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="prep1",
        mode="quick",
        request_id="req-prep-01",
        prepare_only=True,
        with_participants=["opus=opus-high:opus55high"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(captured_prompts=launched),
        install_signals=False,
        **_catalog_probes(),
    )
    assert prep.state == "prepared"
    assert prep.exit_code == 1
    assert launched == []  # zero processes launched

    # Same request-id returns existing run immediately with request_id_reused=True
    prep_dup = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="prep1",
        mode="quick",
        request_id="req-prep-01",
        prepare_only=True,
        with_participants=["opus=opus-high:opus55high"],
        apply=True,
        profile_config=prof_cfg,
        **_catalog_probes(),
    )
    assert prep_dup.run_id == prep.run_id
    assert prep_dup.data["request_id_reused"] is True

    # Resume prepared run launches dispatches with unchanged prompt SHA-256 (AC-4)
    p_info = prep.data["prepared_dispatches"]["d001"]
    orig_sha = p_info["prompt_sha256"]
    resumed = synth_engine.run_resume(
        repo,
        prep.run_id or "",
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(captured_prompts=launched),
        install_signals=False,
    )
    assert resumed.state == "ready-to-finalize"
    gen_launches = [c for c in launched if c["stage"].startswith("generate")]
    assert len(gen_launches) == 1
    assert synth_state.sha256_text(gen_launches[0]["prompt_text"]) == orig_sha

    # 2. Prepare 2-participant run, import external outputs via import --returns (AC-104 & AC-93)
    prep2 = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="prep2",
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
    d1 = prep2.data["prepared_dispatches"]["d001"]
    d2 = prep2.data["prepared_dispatches"]["d002"]

    out1 = tmp_path / "ext_out1"
    _write_outbox(
        out1,
        run_id=prep2.run_id or "",
        did="d001",
        stage="generate-spec",
        input_digest=d1["input_digest"],
        doc_name="cand1.md",
        doc_body=_make_valid_spec_body("External 1", "R-E1"),
    )
    out2_stale = tmp_path / "ext_out2_stale"
    _write_outbox(
        out2_stale,
        run_id=prep2.run_id or "",
        did="d002",
        stage="generate-spec",
        input_digest="sha256:" + ("0" * 64),  # stale digest!
        doc_name="cand2.md",
        doc_body=_make_valid_spec_body("External 2", "R-E2"),
    )
    manifest_partial = tmp_path / "partial.json"
    manifest_partial.write_text(
        json.dumps(
            [
                {
                    "dispatch": "d001",
                    "outbox": str(out1),
                    "identity": "@opencode/opus55high",
                },
                {"dispatch": "d002", "outbox": str(out2_stale)},
            ]
        ),
        encoding="utf-8",
    )
    imp_partial = synth_engine.run_import_returns(
        repo, prep2.run_id or "", manifest_partial, apply=True
    )
    assert imp_partial.exit_code == 1  # AC-93 partial adoption
    assert len(imp_partial.data["adopted"]) == 1
    assert len(imp_partial.data["refused"]) == 1
    assert imp_partial.data["refused"][0]["dispatch"] == "d002"

    # Now import valid d002 -> exit 0, then resume jumps straight to synthesis with 0 generate launches (AC-104)
    out2_ok = tmp_path / "ext_out2_ok"
    _write_outbox(
        out2_ok,
        run_id=prep2.run_id or "",
        did="d002",
        stage="generate-spec",
        input_digest=d2["input_digest"],
        doc_name="cand2.md",
        doc_body=_make_valid_spec_body("External 2", "R-E2"),
    )
    manifest_d2 = tmp_path / "d2.json"
    manifest_d2.write_text(
        json.dumps(
            [
                {
                    "dispatch": "d002",
                    "outbox": str(out2_ok),
                    "identity": "@opencode/gpt61solmedium",
                }
            ]
        ),
        encoding="utf-8",
    )
    imp_d2 = synth_engine.run_import_returns(
        repo, prep2.run_id or "", manifest_d2, apply=True
    )
    assert imp_d2.exit_code == 0

    launched2: List[Dict[str, Any]] = []
    res2 = synth_engine.run_resume(
        repo,
        prep2.run_id or "",
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(captured_prompts=launched2),
        install_signals=False,
    )
    assert res2.state == "ready-to-finalize"
    assert [c for c in launched2 if c["stage"].startswith("generate")] == []
    assert any(c["stage"].startswith("synthesize") for c in launched2)


# ==================================================================================================
# V-02 (c) / AC-29, AC-29b, AC-29c, AC-43: reject candidate & synthesis caps + --from-run --reuse
# ==================================================================================================


def test_reject_candidate_caps_and_supersedes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "rej.md"
    brief.write_text(
        "# Reject Spec\n\n## Objectives\n- Test rejections.\n", encoding="utf-8"
    )
    _git(repo, "add", "rej.md")
    _git(repo, "commit", "-q", "-m", "add rej brief")

    # Run with --gates each so we stop right before synthesize to test candidate reject
    r1 = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="rejset",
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
    assert r1.state == "waiting-for-human"
    assert r1.reason == "stage-gate"
    run_id = r1.run_id or ""
    run_dir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    opus_id1 = rdoc["candidates"]["opus"]["id6"]

    # Preview without --apply mutates nothing
    prev_rej = synth_engine.run_reject(
        repo, run_id, opus_id1, reason="needs better detail", apply=False
    )
    assert prev_rej.outcome == "preview"
    assert prev_rej.exit_code == 0

    # Apply first rejection -> old candidate archived as rejected, resume regenerates with supersedes (AC-43)
    rej1 = synth_engine.run_reject(
        repo, run_id, opus_id1, reason="needs better detail", apply=True
    )
    assert rej1.exit_code == 0
    old_meta = artifact_meta.read(
        opus_id1, project_context=artifact_meta.legacy_context(repo)
    )
    assert old_meta.status == "archive"
    assert old_meta.fields.get("outcome") == "rejected"

    after_regen = synth_engine.run_resume(
        repo,
        run_id,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
    )
    assert after_regen.state == "waiting-for-human"
    assert after_regen.reason == "stage-gate"
    rdoc2 = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    opus_id2 = rdoc2["candidates"]["opus"]["id6"]
    assert opus_id2 != opus_id1
    new_meta = artifact_meta.read(
        opus_id2, project_context=artifact_meta.legacy_context(repo)
    )
    assert new_meta.fields.get("supersedes") == opus_id1

    # Second rejection of opus -> stage-rejected-cap (exit 1)
    rej2 = synth_engine.run_reject(
        repo, run_id, opus_id2, reason="still weak", apply=True
    )
    assert rej2.exit_code == 1
    assert rej2.state == "waiting-for-human"
    assert rej2.reason == "stage-rejected-cap"


def test_reject_synthesis_caps_and_from_run_reuse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "rej2.md"
    brief.write_text(
        "# Reject Synth Spec\n\n## Objectives\n- Test synth rejections.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "rej2.md")
    _git(repo, "commit", "-q", "-m", "add rej2 brief")

    # Synthesis rejection (before synth-refine -> revise in place up to twice, 3rd -> cap;
    # candidate reject after synthesize -> candidate-already-synthesized; working reject after synth-refine -> use-from-run)
    r2 = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="rejset2",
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
    # Stopped at decision-needed (BEFORE synth-refine!)
    assert r2.state == "waiting-for-human"
    assert r2.reason == "decision-needed"
    run2_id = r2.run_id or ""
    run2_dir = synth_state.resolve_run_selector(repo, run2_id, mutating=False).run_dir
    r2doc = json.loads((run2_dir / "run.json").read_text(encoding="utf-8"))
    cand_id = r2doc["candidates"]["opus"]["id6"]
    wdoc_id = r2doc["working_doc_id6"]
    matrix_id1 = r2doc["matrix_id6"]

    # Rejecting candidate after synthesize -> candidate-already-synthesized (AC-29c)
    with pytest.raises(synth_engine.SynthEngineError) as exc_cas:
        synth_engine.run_reject(repo, run2_id, cand_id, reason="too late", apply=True)
    assert exc_cas.value.code == "candidate-already-synthesized"
    assert "--reuse generate" in exc_cas.value.message
    assert "--reuse none" in exc_cas.value.message

    # Reject working spec #1 before synth-refine -> redoes synthesis revising SAME id6 (AC-29b)
    sr1 = synth_engine.run_reject(repo, run2_id, wdoc_id, reason="redo 1", apply=True)
    assert sr1.exit_code == 0
    res_sr1 = synth_engine.run_resume(
        repo,
        run2_id,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec", add_conflict=True),
        install_signals=False,
    )
    assert res_sr1.data["working_doc_id6"] == wdoc_id
    r2doc_after1 = json.loads((run2_dir / "run.json").read_text(encoding="utf-8"))
    assert r2doc_after1["matrix_id6"] != matrix_id1
    assert r2doc_after1["records"][wdoc_id]["revision"] == 1

    # Reject #2 -> allowed
    sr2 = synth_engine.run_reject(repo, run2_id, wdoc_id, reason="redo 2", apply=True)
    assert sr2.exit_code == 0
    synth_engine.run_resume(
        repo,
        run2_id,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec", add_conflict=True),
        install_signals=False,
    )
    # Reject #3 -> stage-rejected-cap (AC-29)
    sr3 = synth_engine.run_reject(repo, run2_id, wdoc_id, reason="redo 3", apply=True)
    assert sr3.exit_code == 1
    assert sr3.reason == "stage-rejected-cap"


def test_reject_after_synth_refine_use_from_run_and_reuse_refine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "rej3.md"
    brief.write_text(
        "# Reject Post SR\n\n## Objectives\n- Test post-SR reject.\n", encoding="utf-8"
    )
    _git(repo, "add", "rej3.md")
    _git(repo, "commit", "-q", "-m", "add rej3 brief")

    # Run a clean run into synth-refine, then reject working spec -> exit 2 use-from-run (AC-29b)
    r3 = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="rejset3",
        mode="quick",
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
    assert r3.state == "ready-to-finalize"
    with pytest.raises(synth_engine.SynthEngineError) as exc_ufr:
        synth_engine.run_reject(
            repo,
            r3.run_id or "",
            r3.data["working_doc_id6"],
            reason="post synth-refine",
            apply=True,
        )
    assert exc_ufr.value.code == "use-from-run"
    assert "--reuse refine" in exc_ufr.value.message

    # --from-run --reuse refine never feeds earlier working spec into synthesis (AC-29)
    captured_reuse: List[Dict[str, Any]] = []
    r4 = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="rejset3",
        mode="quick",
        synth_refine_cap=0,
        from_run=r3.run_id,
        reuse="refine",
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
        ],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(
            kind="spec", captured_prompts=captured_reuse
        ),
        install_signals=False,
        **_catalog_probes(),
    )
    assert r4.state == "ready-to-finalize"
    synth_prompts = [c for c in captured_reuse if c["stage"].startswith("synthesize")]
    assert synth_prompts
    assert r3.data["working_doc_id6"] not in synth_prompts[0]["prompt_text"]


# ==================================================================================================
# V-02 (d) / AC-30 & AC-91: decide --choose and decide --recover-result / --abandon-attempt
# ==================================================================================================


def test_decide_choose_conflict_and_unknown_outcome_recovery_abandon(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "dec.md"
    brief.write_text(
        "# Decide Spec\n\n## Objectives\n- Resolve conflicts.\n", encoding="utf-8"
    )
    _git(repo, "add", "dec.md")
    _git(repo, "commit", "-q", "-m", "add dec brief")

    r = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="decset",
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
    assert r.state == "waiting-for-human"
    assert r.reason == "decision-needed"
    run_id = r.run_id or ""
    wdoc_id = r.data["working_doc_id6"]

    dec = synth_engine.run_decide(
        repo,
        run_id,
        "X-1",
        choose="recommendation",
        message="parallel default fits our throughput goal",
        by_human=True,
    )
    assert dec.exit_code == 0
    assert dec.data["chosen"] == "b"

    run_dir = synth_state.resolve_run_selector(repo, run_id, mutating=False).run_dir
    rdoc = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    comp = research_contract.companion_dir_for(repo / rdoc["brief"]["path"])
    assert "Decision (X-1)" in (comp / "matrix.md").read_text(encoding="utf-8")
    # Working spec note recorded in metadata log
    meta_log = (repo / ".aw" / "records" / "meta" / f"{wdoc_id}.jsonl").read_text(
        encoding="utf-8"
    )
    assert "synth decide X-1" in meta_log

    # Test unknown-outcome recovery and abandonment (AC-91)
    prep = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="unkset",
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
    u_run_id = prep.run_id or ""
    u_run_dir = synth_state.resolve_run_selector(repo, u_run_id, mutating=False).run_dir
    u_doc = json.loads((u_run_dir / "run.json").read_text(encoding="utf-8"))
    u_comp = research_contract.companion_dir_for(repo / u_doc["brief"]["path"])
    d1_digest = u_doc["prepared_dispatches"]["d001"]["input_digest"]
    d2_digest = u_doc["prepared_dispatches"]["d002"]["input_digest"]

    # Simulate two crashed dispatches (d001 & d002) with dead PIDs and empty outboxes
    for did, part, dig in (("d001", "opus", d1_digest), ("d002", "sol", d2_digest)):
        synth_state.append_event(
            u_run_dir,
            "dispatch-launched",
            {
                "dispatch_id": did,
                "stage": "generate-spec",
                "participant": part,
                "status": "launched",
                "input_digest": dig,
                "pid": 999999,
                "start_token": "dead-token",
            },
            run_id=u_run_id,
            companion_dir=u_comp,
            repo_root=repo,
        )
    synth_state.append_event(
        u_run_dir,
        "state-changed",
        {"to": "interrupted", "state": "interrupted", "reason": "crash"},
        run_id=u_run_id,
        companion_dir=u_comp,
        repo_root=repo,
    )
    synth_state.update_run_state_status(u_run_dir, "interrupted", reason="crash")

    # Resume detects dead PID + empty outbox + default cannot-say -> enters unknown-outcome
    rec = synth_engine.run_resume(
        repo,
        u_run_id,
        apply=True,
        pid_alive_fn=lambda _p: False,
        host_session_probe=lambda _h, _s: "cannot-say",
        profile_config=prof_cfg,
    )
    assert rec.state == "waiting-for-human"
    assert rec.reason == "unknown-outcome"

    # Bare resume now exits 2 unknown-outcome-unresolved
    with pytest.raises(synth_dispatch.SynthDispatchError) as exc_u:
        synth_engine.run_resume(repo, u_run_id, apply=True, profile_config=prof_cfg)
    assert exc_u.value.code == "unknown-outcome-unresolved"

    # Recover d001 with valid result file (preview first, then --apply)
    rec_dir = tmp_path / "rec_d001"
    _write_outbox(
        rec_dir,
        run_id=u_run_id,
        did="d001",
        stage="generate-spec",
        input_digest=d1_digest,
        doc_name="recovered.md",
        doc_body=_make_valid_spec_body("Recovered D1", "R-RD1"),
    )
    p_rec = synth_engine.run_decide(
        repo, u_run_id, "d001", recover_result=rec_dir / "outcome.json", apply=False
    )
    assert p_rec.outcome == "preview"
    a_rec = synth_engine.run_decide(
        repo, u_run_id, "d001", recover_result=rec_dir / "outcome.json", apply=True
    )
    assert a_rec.exit_code == 0
    assert a_rec.data["status"] == "recovered-output"

    # Abandon d002 requires --by-human
    with pytest.raises(synth_engine.SynthEngineError) as exc_ab:
        synth_engine.run_decide(
            repo,
            u_run_id,
            "d002",
            abandon_attempt=True,
            reason="confirmed ended in web UI",
            by_human=False,
            apply=True,
        )
    assert exc_ab.value.exit_code == 2

    a_ab = synth_engine.run_decide(
        repo,
        u_run_id,
        "d002",
        abandon_attempt=True,
        reason="confirmed ended in web UI",
        by_human=True,
        apply=True,
    )
    assert a_ab.exit_code == 0

    # Resume after recovering d001 (opus) and abandoning d002 (sol):
    # opus must NOT be re-dispatched for generate; sol IS dispatched; synthesis receives R-RD1
    launched_after: List[Dict[str, Any]] = []
    res_after_rec = synth_engine.run_resume(
        repo,
        u_run_id,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(
            kind="spec", captured_prompts=launched_after
        ),
        install_signals=False,
    )
    assert res_after_rec.state == "ready-to-finalize"
    gen_parts = [
        c["participant"] for c in launched_after if c["stage"].startswith("generate")
    ]
    assert gen_parts == ["sol"]
    synth_prompts = [c for c in launched_after if c["stage"].startswith("synthesize")]
    assert synth_prompts and "R-RD1" in synth_prompts[0]["prompt_text"]


def test_resume_imported_synthesize_run_preserves_start_stage_and_mapping_finalize(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "imp_res.md"
    brief.write_text(
        "# Imported Resume Spec\n\n## Objectives\n- Resume imported synthesis.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "imp_res.md")
    _git(repo, "commit", "-q", "-m", "add imp_res brief")

    cand_a = tmp_path / "alpha.md"
    cand_a.write_text(_make_valid_spec_body("Alpha", "R-ALP1"), encoding="utf-8")
    cand_b = tmp_path / "beta.md"
    cand_b.write_text(_make_valid_spec_body("Beta", "R-BET1"), encoding="utf-8")

    paused = synth_engine.run_import_candidates(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="impres",
        mode="quick",
        from_stage="synthesize",
        refine_cap=2,
        candidates=[f"alpha={cand_a}", f"beta={cand_b}"],
        with_participants=["opus=opus-high:opus55high"],
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec", add_conflict=True),
        install_signals=False,
        **_catalog_probes(),
    )
    assert paused.state == "waiting-for-human"
    assert paused.reason == "decision-needed"
    run_id = paused.run_id or ""

    synth_engine.run_decide(
        repo, run_id, "X-1", choose="recommendation", message="ok", by_human=True
    )

    launched_resume: List[Dict[str, Any]] = []
    seen_commit_flag: List[bool] = []

    def _dict_finalize(
        _repo: Path, _rid: str, *, apply: bool = True, commit: bool = False
    ) -> Dict[str, Any]:
        seen_commit_flag.append(commit)
        return {
            "state": "finalized-clean",
            "exit": 0,
            "outcome": "ok",
            "auto_advance": "not-multi-model",
            "message": "Finalized via dict seam.",
        }

    resumed = synth_engine.run_resume(
        repo,
        run_id,
        finalize=True,
        finalize_fn=_dict_finalize,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(
            kind="spec", captured_prompts=launched_resume
        ),
        install_signals=False,
    )
    assert resumed.state == "finalized-clean"
    assert resumed.exit_code == 0
    assert seen_commit_flag == [False]
    # Must NOT have generated roster participant 'opus' or re-run candidate refine
    assert [c for c in launched_resume if c["stage"].startswith("generate")] == []
    assert [c for c in launched_resume if c["stage"].startswith("synthesize")] == []


# ==================================================================================================
# V-01 (d) / AC-32, AC-32b, AC-68: reduced participation (2 of 3, 1 of 3, 0 of 3)
# ==================================================================================================


def test_reduced_participation_2_of_3_1_of_3_and_0_of_3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "red.md"
    brief.write_text(
        "# Reduced Spec\n\n## Objectives\n- Survive failures.\n", encoding="utf-8"
    )
    _git(repo, "add", "red.md")
    _git(repo, "commit", "-q", "-m", "add red brief")

    trio = [
        "opus=opus-high:opus55high",
        "gem=agy-gem:gemini38flashhigh",
        "sol=sol-med:gpt61solmedium",
    ]

    # Case 1: 1 of 3 fails -> reduced-participation -> --continue-reduced records 2 of 3 (AC-32)
    r1 = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="red2of3",
        mode="quick",
        retry_budget=0,
        with_participants=trio,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(fail_participants=["gem"]),
        install_signals=False,
        **_catalog_probes(),
    )
    assert r1.state == "waiting-for-human"
    assert r1.reason == "reduced-participation"
    res1 = synth_engine.run_resume(
        repo,
        r1.run_id or "",
        continue_reduced=True,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(fail_participants=["gem"]),
        install_signals=False,
    )
    assert res1.state == "ready-to-finalize"
    assert res1.data["participation"] == "2 of 3"
    assert any("reduced-participation" in s for s in res1.data["soft_limitations"])


def test_reduced_participation_1_of_3_single_survivor_and_0_of_3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "red2.md"
    brief.write_text(
        "# Reduced Spec 2\n\n## Objectives\n- Survive failures.\n", encoding="utf-8"
    )
    _git(repo, "add", "red2.md")
    _git(repo, "commit", "-q", "-m", "add red2 brief")

    trio = [
        "opus=opus-high:opus55high",
        "gem=agy-gem:gemini38flashhigh",
        "sol=sol-med:gpt61solmedium",
    ]

    # Case 2: 2 of 3 fail -> single-survivor spec created before synth-refine, no matrix (AC-68)
    r2 = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="red1of3",
        mode="quick",
        retry_budget=0,
        with_participants=trio,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(fail_participants=["gem", "sol"]),
        install_signals=False,
        **_catalog_probes(),
    )
    assert r2.state == "waiting-for-human"
    assert r2.reason == "reduced-participation"
    res2 = synth_engine.run_resume(
        repo,
        r2.run_id or "",
        continue_reduced=True,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(fail_participants=["gem", "sol"]),
        install_signals=False,
    )
    assert res2.state == "ready-to-finalize"
    assert res2.data["participation"] == "1 of 3"
    assert res2.data["matrix_id6"] is None
    assert res2.data["working_doc_id6"] is not None
    w2 = artifact_meta.read(
        res2.data["working_doc_id6"],
        project_context=artifact_meta.legacy_context(repo),
    )
    assert w2.status == "draft"

    # Case 3: 3 of 3 fail -> stops even under --allow-reduced; --continue-reduced exits 2 no-candidates-available (AC-32b)
    r3 = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="red0of3",
        mode="quick",
        retry_budget=0,
        allow_reduced=True,
        with_participants=trio,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(
            fail_participants=["opus", "gem", "sol"]
        ),
        install_signals=False,
        **_catalog_probes(),
    )
    assert r3.state == "waiting-for-human"
    assert r3.reason == "reduced-participation"
    with pytest.raises(synth_engine.SynthEngineError) as exc_nc:
        synth_engine.run_resume(
            repo,
            r3.run_id or "",
            continue_reduced=True,
            apply=True,
            profile_config=prof_cfg,
        )
    assert exc_nc.value.code == "no-candidates-available"
    assert exc_nc.value.exit_code == 2


# ==================================================================================================
# V-01 (e) / AC-51c: aw attention classifies brief active at decision-needed and done after finalize_fn
# ==================================================================================================


def test_attention_active_at_decision_needed_and_done_after_finalize_seam(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _commit, prof_cfg = _init_repo(tmp_path, monkeypatch)
    brief = repo / "attn.md"
    brief.write_text(
        "# Attention Spec\n\n## Objectives\n- Verify attention.\n", encoding="utf-8"
    )
    _git(repo, "add", "attn.md")
    _git(repo, "commit", "-q", "-m", "add attn brief")

    r = synth_engine.run_start(
        repo,
        kind="spec",
        brief_path=brief,
        set_id="attnset",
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
    assert r.state == "waiting-for-human"
    assert r.reason == "decision-needed"
    brief_id6 = r.data["brief_id6"]

    # While stopped at decision-needed, aw attention classifies the brief as 'active'
    items_mid, _drifts_mid = attention.scan(repo)
    brief_mid = next(i for i in items_mid if i.id == brief_id6)
    assert brief_mid.attention_class == "active"

    # Decide conflict, then resume with --finalize using injectable finalize_fn seam
    synth_engine.run_decide(
        repo,
        r.run_id or "",
        "X-1",
        choose="recommendation",
        message="ok",
        by_human=True,
    )

    def _stub_finalize(
        repo_arg: Path, run_id_arg: str, *, apply: bool = True, commit: bool = False
    ) -> synth_engine.EngineResult:
        rdir = synth_state.resolve_run_selector(
            repo_arg, run_id_arg, mutating=False
        ).run_dir
        rdoc = json.loads((rdir / "run.json").read_text(encoding="utf-8"))
        comp = research_contract.companion_dir_for(repo_arg / rdoc["brief"]["path"])
        wdoc_id = rdoc["working_doc_id6"]
        mid = rdoc["matrix_id6"]
        synth_state.flush_deferred_body(repo_arg, mid, comp)
        for rid, rec in sorted((rdoc.get("records") or {}).items()):
            if rec.get("record_type") == "research" and rec.get("run_role") != "brief":
                synth_state.transition_research_record(
                    repo_arg, rid, "reference", outcome="adopted", consumed_by=[wdoc_id]
                )
        # Promote brief to reference as finalize does
        rroot = research_contract.resolve_research_root(repo_arg)
        mv, err = research_archive.plan_transition(
            rroot, rdoc["brief"]["id6"], "reference"
        )
        assert err is None and mv is not None
        research_archive.apply_moves(repo_arg, rroot, [mv])
        return synth_engine.EngineResult(
            cmd="synth finalize",
            exit_code=0,
            outcome="ok",
            state="finalized-clean",
            applied=True,
            verified=True,
            complete=True,
            run_id=run_id_arg,
            set_id=rdoc["set_id"],
            next=f"/aw-spec-review {wdoc_id}",
            next_actions=(f"/aw-spec-review {wdoc_id}",),
        )

    fin = synth_engine.run_resume(
        repo,
        r.run_id or "",
        finalize=True,
        finalize_fn=_stub_finalize,
        apply=True,
        profile_config=prof_cfg,
        subprocess_launcher=_make_scripted_launcher(kind="spec"),
        install_signals=False,
    )
    assert fin.state == "finalized-clean"
    assert fin.exit_code == 0

    # After finalize seam flushes matrix and promotes intermediates, aw attention classifies brief as 'done'
    items_done, _drifts_done = attention.scan(repo)
    brief_done = next(i for i in items_done if i.id == brief_id6)
    assert brief_done.attention_class == "done"


def test_finalized_spec_next_actions_status_and_findings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-67 / D178: finalized-clean spec Next hints use /aw-spec-review across build_next_actions, run_status, and run_findings."""
    wdoc_id = "m8kd4s"
    run_id_sample = "run-20261222T070000Z-10002"

    for auto_adv in ("multi-model", "limitations"):
        nxt, nxt_acts = synth_engine.build_next_actions(
            run_id_sample,
            state="finalized-clean",
            kind="spec",
            working_doc_id6=wdoc_id,
            has_working_doc=True,
            auto_advance=auto_adv,
        )
        assert nxt == f"/aw-spec-review {wdoc_id}"
        assert nxt_acts == (f"/aw-spec-review {wdoc_id}",)

    for auto_adv in ("not-multi-model", "kept-draft"):
        nxt, nxt_acts = synth_engine.build_next_actions(
            run_id_sample,
            state="finalized-clean",
            kind="spec",
            working_doc_id6=wdoc_id,
            has_working_doc=True,
            auto_advance=auto_adv,
        )
        assert nxt == f"aw specs set to-review {wdoc_id}"
        assert nxt_acts == (f"aw specs set to-review {wdoc_id}",)

    repo, _commit, _prof_cfg = _init_repo(tmp_path, monkeypatch)
    run_id, run_dir = synth_state.create_run_dir(
        repo,
        set_id="finhint",
        kind="spec",
        state="finalized-clean",
    )
    synth_state.append_event(
        run_dir,
        "run-started",
        {
            "set_id": "finhint",
            "kind": "spec",
            "brief_id6": "brf123",
            "brief_path": "brief.md",
        },
        run_id=run_id,
    )
    synth_state.append_event(
        run_dir,
        "run-finalized",
        {"state": "finalized-clean", "auto_advance": "multi-model"},
        run_id=run_id,
    )
    run_doc = {
        "run_id": run_id,
        "set_id": "finhint",
        "slug": "finalized-hint",
        "kind": "spec",
        "state": "finalized-clean",
        "auto_advance": "multi-model",
        "working_doc_id6": wdoc_id,
        "brief": {"id6": "brf123", "path": "brief.md"},
        "resolved_config": {
            "mode": "thorough",
            "max_dispatches": 40,
            "participants": [
                {"label": "opus", "isolation": "enforced"},
                {"label": "gem", "isolation": "instruction-only"},
            ],
        },
        "candidates": {
            "opus": {"id6": "cand01", "failed": False, "rejected": False},
            "gem": {"id6": "cand02", "failed": False, "rejected": False},
        },
        "loops": {
            wdoc_id: {
                "outcome": "converged",
            }
        },
    }
    synth_state.atomic_write_json(run_dir / synth_state.RUN_FILENAME, run_doc)

    st = synth_engine.run_status(repo, run_id)
    assert st.exit_code == 0
    assert st.state == "finalized-clean"
    assert st.next == f"/aw-spec-review {wdoc_id}"
    assert st.next_actions == (f"/aw-spec-review {wdoc_id}",)

    fnd = synth_engine.run_findings(repo, run_id)
    assert fnd.exit_code == 0
    assert fnd.state == "finalized-clean"
    assert fnd.next == f"/aw-spec-review {wdoc_id}"
    assert fnd.next_actions == (f"/aw-spec-review {wdoc_id}",)
