"""Behavioral tests for agent_workflows.synth_finalize (37jip-mej96, IPD 95wan-xax29).

Proves preview-by-default, per-run locking, Section 6.4 hard blocks, R-62 review-tree
invariants, deterministic R-63 checks, R-63a crash-safe journal fault injection across
brief-companion moves, R-64 multi-model auto-advance and all five not-multi-model cases,
soft limitations and --accept-limitations --by-human, --keep-draft, R-65/R-29a/R-36
provenance, AC-58 traceability walking, R-66/R-97 research promotion and attention shift,
R-114d..f/R-115/R-116/R-117/R-117a/R-118 research finalization, --commit scoping, and
AC-105 repository/companion/home storage-backend parity.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import pytest

from agent_workflows import (
    artifact_meta,
    attention,
    leak_sanitizer,
    project_context,
    research_archive,
    research_cmd,
    research_contract,
    research_index,
    storage,
    synth_engine,
    synth_finalize,
    synth_loops,
    synth_outcome,
    synth_research,
    synth_state,
)
from tests import support

# Per-test @pytest.mark.core on 1 fast comprehensive behavioral invariant per AGENTS.md
# Core-Tier Marker Authoring so synth_finalize retains strong core coverage while bare
# `python3 -m pytest` stays strictly under the 30.00s core-tier wall-time budget; all
# remaining multi-repo git-subprocess integration tests run in explicit targeted pytest
# invocations and in the thorough tier.


# ==================================================================================================
# Fast cached git-repo template and fixture builders
# ==================================================================================================

_TEMPLATE_CACHE: Dict[str, Tuple[Path, str]] = {}
_SEEDED_SPEC_RUN_CACHE: Dict[bool, Tuple[Path, str, Dict[str, Any]]] = {}
_SEEDED_SPEC_VARIANT_CACHE: Dict[str, Tuple[Path, str, Dict[str, Any]]] = {}
_SEEDED_RESEARCH_RUN_CACHE: Dict[Tuple[int, ...], Tuple[Path, str, Dict[str, Any]]] = {}
_GIT_COPY_IGNORE = shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid")


def _git(repo: Path, *args: str, env: Optional[Mapping[str, str]] = None) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
        env=dict(env) if env is not None else None,
    )
    assert res.returncode == 0, f"git {' '.join(args)} failed: {res.stderr}"
    return res.stdout.strip()


def _get_template_repo() -> Tuple[Path, str]:
    cached = _TEMPLATE_CACHE.get("repo")
    if cached is not None and cached[0].is_dir():
        return cached
    base = Path(tempfile.mkdtemp(prefix="aw-synth-fin-tpl-")).resolve()
    support.register_process_tempdir(base, reset=_TEMPLATE_CACHE.clear)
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
    (repo / "README.md").write_text("# Synth Finalize Fixture\n", encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "synth-finalize-test@example.invalid")
    _git(repo, "config", "user.name", "Synth Finalize Test")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "initial commit")
    commit = _git(repo, "rev-parse", "HEAD")
    _TEMPLATE_CACHE["repo"] = (repo, commit)
    return repo, commit


def _init_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str = "repo"
) -> Tuple[Path, str]:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()
    tpl, commit = _get_template_repo()
    repo = tmp_path / name
    shutil.copytree(tpl, repo, ignore=_GIT_COPY_IGNORE, copy_function=shutil.copy)
    return repo, commit


def _get_seeded_spec_run_template(
    include_rejected_candidate: bool = False,
) -> Tuple[Path, str, Dict[str, Any]]:
    cached = _SEEDED_SPEC_RUN_CACHE.get(include_rejected_candidate)
    if cached is not None and cached[0].is_dir():
        return cached
    base = Path(tempfile.mkdtemp(prefix="aw-synth-fin-seed-")).resolve()
    support.register_process_tempdir(
        base,
        reset=lambda k=include_rejected_candidate: _SEEDED_SPEC_RUN_CACHE.pop(k, None),
    )
    tpl, commit = _get_template_repo()
    repo = base / "repo"
    shutil.copytree(tpl, repo, ignore=_GIT_COPY_IGNORE, copy_function=shutil.copy)

    prior_had = "AW_HOME" in os.environ
    prior_val = os.environ.get("AW_HOME")
    os.environ["AW_HOME"] = str(base / "aw_home")
    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()
    try:
        fx = _seed_spec_run(
            repo,
            commit,
            include_rejected_candidate=include_rejected_candidate,
        )
    finally:
        if prior_had:
            os.environ["AW_HOME"] = prior_val or ""
        else:
            os.environ.pop("AW_HOME", None)
        project_context._RESOLVE_CTX_CACHE.clear()
        project_context._resolve_stored_physical_classes_cached.cache_clear()

    entry = (repo, commit, fx)
    _SEEDED_SPEC_RUN_CACHE[include_rejected_candidate] = entry
    return entry


def _clone_seeded_spec_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    name: str = "repo",
    include_rejected_candidate: bool = False,
    *,
    state: Optional[str] = None,
    waiting_reason: Optional[str] = None,
    working_loop_outcome: Optional[str] = None,
    open_material_findings: Optional[List[Dict[str, Any]]] = None,
    unverified_finding_ids: Optional[List[str]] = None,
    conflicts: Optional[List[Dict[str, Any]]] = None,
    working_spec_body: Optional[str] = None,
    coverage: Optional[Dict[str, Any]] = None,
) -> Tuple[Path, Dict[str, Any]]:
    tpl_repo, _commit, tpl_fx = _get_seeded_spec_run_template(
        include_rejected_candidate=include_rejected_candidate
    )
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()

    repo = tmp_path / name
    shutil.copytree(tpl_repo, repo, ignore=_GIT_COPY_IGNORE, copy_function=shutil.copy)

    tpl_repo_resolved = tpl_repo.resolve()
    run_dir = repo / tpl_fx["run_dir"].resolve().relative_to(tpl_repo_resolved)
    comp = repo / tpl_fx["comp"].resolve().relative_to(tpl_repo_resolved)
    brief_path = repo / tpl_fx["brief_path"].resolve().relative_to(tpl_repo_resolved)
    fx: Dict[str, Any] = {
        **copy.deepcopy(
            {
                k: v
                for k, v in tpl_fx.items()
                if k not in ("run_dir", "comp", "brief_path")
            }
        ),
        "run_dir": run_dir,
        "comp": comp,
        "brief_path": brief_path,
    }

    run_id = str(fx["run_id"])
    working_doc_id6 = fx["working_doc_id6"]
    has_run_doc_override = any(
        val is not None
        for val in (
            state,
            waiting_reason,
            working_loop_outcome,
            unverified_finding_ids,
            conflicts,
            working_spec_body,
            coverage,
        )
    )

    if open_material_findings is not None:
        ledger = synth_loops.FindingsLedger(run_id=run_id)
        if working_doc_id6:
            for f in open_material_findings:
                entry = dict(f)
                entry.setdefault("doc_id6", working_doc_id6)
                entry.setdefault("affects", ["R-01"])
                entry.setdefault("evidence", "Material finding evidence.")
                entry.setdefault("remedy", "Resolve material finding.")
                entry.setdefault("disposition", "open")
                entry.setdefault(
                    "history",
                    [{"iteration": 1, "actor": "sol", "disposition": "open"}],
                )
                ledger.findings.append(entry)
        ledger.save(comp)

    if has_run_doc_override:
        run_doc = json.loads(
            (run_dir / synth_state.RUN_FILENAME).read_text(encoding="utf-8")
        )
        if state is not None:
            run_doc["state"] = state
        if waiting_reason is not None:
            run_doc["waiting_reason"] = waiting_reason
        if working_doc_id6 and (
            working_loop_outcome is not None or unverified_finding_ids is not None
        ):
            loop_entry = dict((run_doc.get("loops") or {}).get(working_doc_id6) or {})
            if working_loop_outcome is not None:
                loop_entry["outcome"] = working_loop_outcome
            if unverified_finding_ids is not None:
                loop_entry["unverified_finding_ids"] = list(unverified_finding_ids)
            run_doc.setdefault("loops", {})[working_doc_id6] = loop_entry
        if conflicts is not None:
            run_doc["conflicts"] = list(conflicts)
        if coverage is not None:
            run_doc["working_doc_coverage"] = dict(coverage)
        if working_spec_body is not None and working_doc_id6:
            spec_path = synth_finalize.resolve_record_path(repo, working_doc_id6)
            assert spec_path is not None
            mirrored = artifact_meta.apply_in_file_mirror(
                working_spec_body, working_doc_id6, "spec", status="draft"
            )
            synth_state.atomic_write_text(spec_path, mirrored)
            synth_state.atomic_write_text(
                comp / "revisions" / f"{working_doc_id6}-r00.md",
                working_spec_body,
            )
            if working_doc_id6 in (run_doc.get("records") or {}):
                run_doc["records"][working_doc_id6]["body_sha256"] = (
                    synth_state.sha256_text(working_spec_body)
                )

        synth_state.atomic_write_json(run_dir / synth_state.RUN_FILENAME, run_doc)
        if state is not None or waiting_reason is not None:
            eff_state = str(run_doc["state"])
            eff_reason = run_doc.get("waiting_reason")
            synth_state.append_event(
                run_dir,
                "state-changed",
                {"to": eff_state, "state": eff_state, "reason": eff_reason},
                run_id=run_id,
                companion_dir=comp,
                repo_root=repo,
            )
            synth_state.update_run_state_status(
                run_dir,
                eff_state,
                reason=eff_reason,
            )
        synth_state.mirror_companion_provenance(
            run_dir, comp, repo_root=repo, run_doc=run_doc
        )

    return repo, fx


_SPEC_VARIANT_BUILDERS: Dict[str, Dict[str, Any]] = {
    "one_participant_no_matrix": {
        "set_id": "onepart",
        "include_matrix": False,
        "participants": [
            {
                "label": "opus",
                "ace": "opencode",
                "model_name": "opus55high",
                "model_id": "anthropic/claude-opus-5-5",
                "variant": "high",
                "identity_class": "confirmed",
                "isolation": "enforced",
                "independence": "independent",
            }
        ],
    },
    "two_variants_one_model": {
        "set_id": "twovar",
        "include_matrix": True,
        "participants": [
            {
                "label": "opus_hi",
                "ace": "opencode",
                "model_name": "opus55high",
                "model_id": "anthropic/claude-opus-5-5",
                "variant": "high",
                "identity_class": "confirmed",
                "isolation": "enforced",
                "independence": "independent",
            },
            {
                "label": "opus_lo",
                "ace": "opencode",
                "model_name": "opus55high",
                "model_id": "anthropic/claude-opus-5-5",
                "variant": "low",
                "identity_class": "confirmed",
                "isolation": "enforced",
                "independence": "independent",
            },
        ],
    },
    "one_survivor_of_three": {
        "set_id": "nmm01",
        "surviving_indices": [0],
        "include_matrix": False,
    },
    "one_participant_hidden_incumbent": {
        "set_id": "nmm03",
        "participants": [
            {
                "label": "opus",
                "ace": "opencode",
                "model_name": "opus55high",
                "model_id": "anthropic/claude-opus-5-5",
                "variant": "high",
                "identity_class": "confirmed",
                "isolation": "enforced",
                "independence": "independent",
            }
        ],
        "has_hidden_incumbent": True,
        "include_matrix": True,
    },
    "two_imported_matrix": {
        "set_id": "twoimp",
        "imported_candidates": True,
        "include_matrix": True,
        "participants": [
            {
                "label": "imp_a",
                "ace": None,
                "model_name": None,
                "model_id": None,
                "variant": None,
                "identity_class": "unknown",
                "identity_supplied": False,
                "isolation": "instruction-only",
                "independence": "independent",
            },
            {
                "label": "imp_b",
                "ace": None,
                "model_name": None,
                "model_id": None,
                "variant": None,
                "identity_class": "unknown",
                "identity_supplied": False,
                "isolation": "instruction-only",
                "independence": "independent",
            },
        ],
    },
}


def _get_seeded_spec_variant_template(
    variant_key: str,
) -> Tuple[Path, str, Dict[str, Any]]:
    cached = _SEEDED_SPEC_VARIANT_CACHE.get(variant_key)
    if cached is not None and cached[0].is_dir():
        return cached
    base = Path(tempfile.mkdtemp(prefix=f"aw-synth-fin-var-{variant_key}-")).resolve()
    support.register_process_tempdir(
        base,
        reset=lambda k=variant_key: _SEEDED_SPEC_VARIANT_CACHE.pop(k, None),
    )
    tpl, commit = _get_template_repo()
    repo = base / "repo"
    shutil.copytree(tpl, repo, ignore=_GIT_COPY_IGNORE, copy_function=shutil.copy)

    prior_had = "AW_HOME" in os.environ
    prior_val = os.environ.get("AW_HOME")
    os.environ["AW_HOME"] = str(base / "aw_home")
    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()
    try:
        kwargs = copy.deepcopy(_SPEC_VARIANT_BUILDERS[variant_key])
        fx = _seed_spec_run(repo, commit, **kwargs)
    finally:
        if prior_had:
            os.environ["AW_HOME"] = prior_val or ""
        else:
            os.environ.pop("AW_HOME", None)
        project_context._RESOLVE_CTX_CACHE.clear()
        project_context._resolve_stored_physical_classes_cached.cache_clear()

    entry = (repo, commit, fx)
    _SEEDED_SPEC_VARIANT_CACHE[variant_key] = entry
    return entry


def _clone_seeded_spec_variant(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    variant_key: str,
    name: str = "repo",
    *,
    working_loop_outcome: Optional[str] = None,
    candidate_overrides: Optional[Mapping[str, Mapping[str, Any]]] = None,
    participant_overrides: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> Tuple[Path, Dict[str, Any]]:
    tpl_repo, _commit, tpl_fx = _get_seeded_spec_variant_template(variant_key)
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()

    repo = tmp_path / name
    shutil.copytree(tpl_repo, repo, ignore=_GIT_COPY_IGNORE, copy_function=shutil.copy)

    tpl_repo_resolved = tpl_repo.resolve()
    run_dir = repo / tpl_fx["run_dir"].resolve().relative_to(tpl_repo_resolved)
    comp = repo / tpl_fx["comp"].resolve().relative_to(tpl_repo_resolved)
    brief_path = repo / tpl_fx["brief_path"].resolve().relative_to(tpl_repo_resolved)
    fx: Dict[str, Any] = {
        **copy.deepcopy(
            {
                k: v
                for k, v in tpl_fx.items()
                if k not in ("run_dir", "comp", "brief_path")
            }
        ),
        "run_dir": run_dir,
        "comp": comp,
        "brief_path": brief_path,
    }

    if any(
        val is not None
        for val in (working_loop_outcome, candidate_overrides, participant_overrides)
    ):
        run_doc = json.loads(
            (run_dir / synth_state.RUN_FILENAME).read_text(encoding="utf-8")
        )
        working_doc_id6 = fx["working_doc_id6"]
        if working_loop_outcome is not None and working_doc_id6:
            loop_entry = dict((run_doc.get("loops") or {}).get(working_doc_id6) or {})
            loop_entry["outcome"] = working_loop_outcome
            run_doc.setdefault("loops", {})[working_doc_id6] = loop_entry
        if candidate_overrides:
            for lbl, patch in candidate_overrides.items():
                if lbl in (run_doc.get("candidates") or {}):
                    run_doc["candidates"][lbl].update(copy.deepcopy(dict(patch)))
                    if lbl in fx["candidates"]:
                        fx["candidates"][lbl].update(copy.deepcopy(dict(patch)))
        if participant_overrides:
            for p_entry in (run_doc.get("resolved_config") or {}).get(
                "participants"
            ) or ():
                lbl = str(p_entry.get("label") or "")
                if lbl in participant_overrides:
                    patch = copy.deepcopy(dict(participant_overrides[lbl]))
                    if "launch" in patch and isinstance(p_entry.get("launch"), dict):
                        p_entry["launch"].update(patch.pop("launch"))
                    p_entry.update(patch)
        synth_state.atomic_write_json(run_dir / synth_state.RUN_FILENAME, run_doc)
        synth_state.mirror_companion_provenance(
            run_dir, comp, repo_root=repo, run_doc=run_doc
        )

    return repo, fx


def _get_seeded_research_run_template(
    surviving_indices: Tuple[int, ...] = (0, 1),
) -> Tuple[Path, str, Dict[str, Any]]:
    key = tuple(surviving_indices)
    cached = _SEEDED_RESEARCH_RUN_CACHE.get(key)
    if cached is not None and cached[0].is_dir():
        return cached
    base = Path(tempfile.mkdtemp(prefix="aw-synth-fin-res-seed-")).resolve()
    support.register_process_tempdir(
        base,
        reset=lambda k=key: _SEEDED_RESEARCH_RUN_CACHE.pop(k, None),
    )
    tpl, commit = _get_template_repo()
    repo = base / "repo"
    shutil.copytree(tpl, repo, ignore=_GIT_COPY_IGNORE, copy_function=shutil.copy)

    prior_had = "AW_HOME" in os.environ
    prior_val = os.environ.get("AW_HOME")
    os.environ["AW_HOME"] = str(base / "aw_home")
    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()
    try:
        fx = _seed_research_run(repo, commit, surviving_indices=list(key))
    finally:
        if prior_had:
            os.environ["AW_HOME"] = prior_val or ""
        else:
            os.environ.pop("AW_HOME", None)
        project_context._RESOLVE_CTX_CACHE.clear()
        project_context._resolve_stored_physical_classes_cached.cache_clear()

    entry = (repo, commit, fx)
    _SEEDED_RESEARCH_RUN_CACHE[key] = entry
    return entry


def _clone_seeded_research_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    name: str = "repo",
    *,
    surviving_indices: Tuple[int, ...] = (0, 1),
    working_loop_outcome: Optional[str] = None,
    question_partition: Optional[Dict[str, Any]] = None,
    answers: Optional[Dict[str, Any]] = None,
    claims_ledger: Optional[Dict[str, Any]] = None,
    citation_verdicts: Optional[Dict[str, str]] = None,
    candidate_max_confidence: Optional[Dict[str, str]] = None,
    last_checked_snapshot: Optional[Dict[str, Any]] = None,
) -> Tuple[Path, Dict[str, Any]]:
    tpl_repo, _commit, tpl_fx = _get_seeded_research_run_template(
        surviving_indices=surviving_indices
    )
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()

    repo = tmp_path / name
    shutil.copytree(tpl_repo, repo, ignore=_GIT_COPY_IGNORE, copy_function=shutil.copy)

    tpl_repo_resolved = tpl_repo.resolve()
    run_dir = repo / tpl_fx["run_dir"].resolve().relative_to(tpl_repo_resolved)
    comp = repo / tpl_fx["comp"].resolve().relative_to(tpl_repo_resolved)
    fx: Dict[str, Any] = {
        **copy.deepcopy(
            {k: v for k, v in tpl_fx.items() if k not in ("run_dir", "comp")}
        ),
        "run_dir": run_dir,
        "comp": comp,
    }

    if claims_ledger is not None:
        synth_research.write_claims_ledger(comp, copy.deepcopy(claims_ledger))

    if any(
        val is not None
        for val in (
            working_loop_outcome,
            question_partition,
            answers,
            citation_verdicts,
            candidate_max_confidence,
            last_checked_snapshot,
        )
    ):
        run_doc = json.loads(
            (run_dir / synth_state.RUN_FILENAME).read_text(encoding="utf-8")
        )
        working_doc_id6 = fx["working_doc_id6"]
        if working_loop_outcome is not None and working_doc_id6:
            loop_entry = dict((run_doc.get("loops") or {}).get(working_doc_id6) or {})
            loop_entry["outcome"] = working_loop_outcome
            run_doc.setdefault("loops", {})[working_doc_id6] = loop_entry
        if question_partition is not None:
            run_doc["question_partition"] = copy.deepcopy(question_partition)
        if answers is not None:
            run_doc["research_answers"] = copy.deepcopy(answers)
        if citation_verdicts is not None:
            run_doc["citation_verdicts"] = copy.deepcopy(citation_verdicts)
        if candidate_max_confidence is not None:
            run_doc["candidate_max_confidence"] = copy.deepcopy(
                candidate_max_confidence
            )
        if last_checked_snapshot is not None:
            run_doc["last_checked_snapshot"] = copy.deepcopy(last_checked_snapshot)
        synth_state.atomic_write_json(run_dir / synth_state.RUN_FILENAME, run_doc)
        synth_state.mirror_companion_provenance(
            run_dir, comp, repo_root=repo, run_doc=run_doc
        )

    return repo, fx


def _tree_digest(root: Path, *, exclude_top: Sequence[str] = ()) -> Dict[str, str]:
    digests: Dict[str, str] = {}
    if not root.exists():
        return digests
    excl = set(exclude_top)
    for p in sorted(root.rglob("*")):
        if ".git" in p.parts:
            continue
        if p.is_file():
            rel_parts = p.relative_to(root).parts
            if rel_parts and rel_parts[0] in excl:
                continue
            digests["/".join(rel_parts)] = hashlib.sha256(p.read_bytes()).hexdigest()
    return digests


def _valid_spec_body(title: str = "Cache Layer Specification", extra: str = "") -> str:
    body = (
        f"# {title}\n\n"
        "## Overview\n\n"
        "- R-01: The cache must bound memory usage below the configured limit.\n"
        "- R-02: Evictions must preserve write-through durability invariants.\n\n"
        "## Acceptance criteria\n\n"
        "- AC-01: Eviction test verifies bounded heap under sustained load.\n"
    )
    if extra:
        body += "\n" + extra.strip() + "\n"
    return body


def _valid_research_body(
    title: str = "Cache Layer Research",
    *,
    facts_extra: str = "",
    contra_body: str = "none",
) -> str:
    return (
        f"# {title}\n\n"
        "## Facts\n\n"
        f"- Benchmark measurements confirm bounded latency under load (S-1).{facts_extra}\n\n"
        "## Inferences\n\n"
        "- Evidence supports bounded cache sizing; question B-2 cannot be decided from available evidence (S-1).\n\n"
        "## Recommendations\n\n"
        "- Keep default caps conservative until live profiling completes.\n\n"
        "## Contradictions and open evidence\n\n"
        f"{contra_body}\n"
    )


def _seed_spec_run(
    repo: Path,
    commit: str,
    *,
    set_id: str = "cachelyr",
    slug: str = "cache-layer",
    state: str = "ready-to-finalize",
    waiting_reason: Optional[str] = None,
    participants: Optional[List[Dict[str, Any]]] = None,
    surviving_indices: Optional[Sequence[int]] = None,
    include_matrix: bool = True,
    include_working_spec: bool = True,
    working_spec_body: Optional[str] = None,
    working_loop_outcome: str = "converged",
    open_material_findings: Optional[List[Dict[str, Any]]] = None,
    unverified_finding_ids: Optional[List[str]] = None,
    conflicts: Optional[List[Dict[str, Any]]] = None,
    non_contributing_candidate_idx: Optional[int] = None,
    include_rejected_candidate: bool = False,
    has_hidden_incumbent: bool = False,
    imported_candidates: bool = False,
    coverage: Optional[Dict[str, Any]] = None,
    assurance: str = "thorough",
    date_str: str = "20261222",
) -> Dict[str, Any]:
    """Seed a complete, schema-valid spec run ready for ``synth_finalize.run_finalize``."""
    if participants is None:
        participants = [
            {
                "label": "opus",
                "ace": "opencode",
                "model_name": "opus55high",
                "model_id": "anthropic/claude-opus-5-5",
                "variant": "high",
                "identity_class": "confirmed",
                "isolation": "enforced",
                "independence": "independent",
            },
            {
                "label": "sol",
                "ace": "opencode",
                "model_name": "gpt61solmedium",
                "model_id": "openai/gpt-6.1-sol",
                "variant": "medium",
                "identity_class": "confirmed",
                "isolation": "enforced",
                "independence": "independent",
            },
            {
                "label": "gem",
                "ace": "agy",
                "model_name": "gemini38flashhigh",
                "model_id": "gemini-3.8-flash-high",
                "variant": "high",
                "identity_class": "echoed",
                "isolation": "instruction-only",
                "independence": "independent",
            },
        ]

    surv_set = (
        set(surviving_indices)
        if surviving_indices is not None
        else set(range(len(participants)))
    )

    run_id, run_dir = synth_state.create_run_dir(
        repo,
        set_id=set_id,
        kind="spec",
        state="running",
        extra={"date": date_str},
    )

    brief_pub = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id=set_id,
        kind="research-prompt",
        slug=f"{slug}-brief",
        summary="Frozen spec brief",
        body="# Brief\n\n## Objectives\n\n- B-1: Bound memory usage.\n",
        run_role="brief",
        run_kind="spec",
        assurance=assurance,
        date_str=date_str,
        run_id=run_id,
    )
    comp = brief_pub.companion_dir
    assert comp is not None

    obligations = [
        {"id": "B-1", "text": "Bound memory usage.", "section": "Objectives"}
    ]
    synth_state.atomic_write_json(
        comp / "obligations.json",
        {"synth_schema": 1, "kind": "spec", "obligations": obligations},
    )
    synth_state.atomic_write_json(
        comp / "packet.json",
        {
            "synth_schema": 1,
            "source_commit": commit,
            "source_scope": [],
            "repo_files": [],
            "external_sources": [],
        },
    )

    records_map: Dict[str, Dict[str, Any]] = {brief_pub.id6: brief_pub.to_dict()}
    candidates_map: Dict[str, Dict[str, Any]] = {}
    dispatch_num = 1
    working_doc_id6: Optional[str] = None
    working_doc_type: Optional[str] = None
    matrix_id6: Optional[str] = None
    restored_matrix: List[Dict[str, Any]] = []

    single_direct_spec = (
        len(participants) == 1
        and not has_hidden_incumbent
        and not include_matrix
        and include_working_spec
        and 0 in surv_set
        and not imported_candidates
    )

    for idx, p in enumerate(participants):
        lbl = p["label"]
        if not imported_candidates:
            did = f"d{dispatch_num:03d}"
            dispatch_num += 1
            id_cls_disp = p.get("identity_class", "confirmed")
            if id_cls_disp not in ("confirmed", "echoed", "unobservable", "mismatch"):
                id_cls_disp = None
            synth_state.mirror_companion_provenance(
                run_dir,
                comp,
                repo_root=repo,
                dispatch_summaries={
                    did: {
                        "synth_schema": 1,
                        "dispatch_id": did,
                        "run_id": run_id,
                        "stage": "generate-spec",
                        "participant": lbl,
                        "status": "valid" if idx in surv_set else "failed",
                        "identity_class": id_cls_disp,
                        "isolation": p.get("isolation", "enforced"),
                    }
                },
            )
        if idx not in surv_set:
            candidates_map[lbl] = {
                "id6": None,
                "participant": lbl,
                "failed": True,
                "rejected": False,
                "ace": p.get("ace"),
                "model": p.get("model_name"),
                "model_id": p.get("model_id"),
                "identity_class": p.get("identity_class", "unknown"),
                "isolation": p.get("isolation", "enforced"),
            }
            continue

        if single_direct_spec:
            wpub = synth_state.publish_working_spec(
                repo,
                run_dir,
                set_id=set_id,
                slug=slug,
                title="Cache Layer Specification",
                body=working_spec_body or _valid_spec_body(),
                summary="Single-participant working spec",
                companion_dir=comp,
                date_str=date_str,
                assurance=assurance,
                run_id=run_id,
            )
            working_doc_id6 = wpub.id6
            working_doc_type = "spec"
            records_map[wpub.id6] = wpub.to_dict()
            candidates_map[lbl] = {
                "id6": wpub.id6,
                "participant": lbl,
                "record_type": "spec",
                "path": wpub.rel_path,
                "revision": 0,
                "rev0_sha256": wpub.body_sha256,
                "body_sha256": wpub.body_sha256,
                "ace": p.get("ace"),
                "model": p.get("model_name"),
                "model_id": p.get("model_id"),
                "identity_class": p.get("identity_class", "confirmed"),
                "identity_supplied": p.get("identity_supplied", True),
                "isolation": p.get("isolation", "enforced"),
                "independence": p.get("independence", "independent"),
                "imported": imported_candidates,
                "failed": False,
                "rejected": False,
            }
        else:
            cpub = synth_state.publish_research_record(
                repo,
                run_dir,
                set_id=set_id,
                kind="source-draft",
                slug=slug,
                summary=f"Candidate draft by {lbl}",
                body=f"# Candidate {lbl}\n\n## Overview\n\n- R-01: Bound memory for {lbl}.\n",
                run_role="imported-candidate" if imported_candidates else "candidate",
                run_kind="spec",
                participant=lbl,
                ace=p.get("ace"),
                model=p.get("model_name"),
                identity_class=p.get("identity_class", "confirmed"),
                isolation=p.get("isolation", "enforced"),
                assurance=assurance,
                date_str=date_str,
                companion_dir=comp,
                target_status="active",
                run_id=run_id,
            )
            records_map[cpub.id6] = cpub.to_dict()
            candidates_map[lbl] = {
                "id6": cpub.id6,
                "participant": lbl,
                "record_type": "research",
                "path": cpub.rel_path,
                "revision": 0,
                "rev0_sha256": cpub.body_sha256,
                "body_sha256": cpub.body_sha256,
                "ace": p.get("ace"),
                "model": p.get("model_name"),
                "model_id": p.get("model_id"),
                "identity_class": p.get("identity_class", "confirmed"),
                "identity_supplied": p.get("identity_supplied", True),
                "isolation": p.get("isolation", "enforced"),
                "independence": p.get("independence", "independent"),
                "imported": imported_candidates,
                "failed": False,
                "rejected": False,
            }

    rejected_id6: Optional[str] = None
    if include_rejected_candidate:
        rpub = synth_state.publish_research_record(
            repo,
            run_dir,
            set_id=set_id,
            kind="source-draft",
            slug=slug,
            summary="Rejected candidate draft",
            body="# Rejected\n\n## Overview\n\n- R-99: Abandoned.\n",
            run_role="candidate",
            run_kind="spec",
            participant="rejected-old",
            ace="opencode",
            model="opus55high",
            identity_class="confirmed",
            isolation="enforced",
            assurance=assurance,
            date_str=date_str,
            companion_dir=comp,
            target_status="active",
            run_id=run_id,
        )
        rejected_id6 = rpub.id6
        records_map[rpub.id6] = rpub.to_dict()

    # Publish one assessment for surviving candidate 0 (if any research candidates exist)
    assessment_id6: Optional[str] = None
    surv_labels = [
        lbl for lbl, c in candidates_map.items() if c.get("id6") and not c.get("failed")
    ]
    if surv_labels and not single_direct_spec:
        first_cid6 = str(candidates_map[surv_labels[0]]["id6"])
        rev_p = participants[min(1, len(participants) - 1)]
        apub = synth_state.publish_research_record(
            repo,
            run_dir,
            set_id=set_id,
            kind="assessment",
            slug=f"{slug}-review",
            summary=f"Review assessment of {first_cid6}",
            body=f"# Review of {first_cid6}\n\nNo material defects.\n",
            run_role="assessment",
            run_kind="spec",
            participant=rev_p["label"],
            ace=rev_p.get("ace"),
            model=rev_p.get("model_name"),
            identity_class=rev_p.get("identity_class", "confirmed"),
            isolation=rev_p.get("isolation", "enforced"),
            assurance=assurance,
            assessment_subject=first_cid6,
            date_str=date_str,
            companion_dir=comp,
            target_status="active",
            run_id=run_id,
        )
        assessment_id6 = apub.id6
        records_map[apub.id6] = apub.to_dict()

    # Publish deferred-body matrix if requested
    if include_matrix and (
        len(surv_labels) >= 2 or (len(surv_labels) == 1 and has_hidden_incumbent)
    ):
        row_sources: List[Dict[str, str]] = []
        matrix_lines = [
            f"# Synthesis Reconciliation Matrix ({run_id})",
            "",
            "## Reconciliation Matrix",
            "",
            "| ID | Sources | Disposition |",
            "| --- | --- | --- |",
        ]
        for idx, p in enumerate(participants):
            if idx not in surv_set:
                continue
            cid6 = str(candidates_map[p["label"]]["id6"])
            if (
                non_contributing_candidate_idx is not None
                and idx == non_contributing_candidate_idx
            ):
                restored_matrix.append(
                    {
                        "id": f"M-{idx + 1}",
                        "topic": f"Item from {p['label']}",
                        "sources": [
                            {"ref": f"{cid6}@r0#overview", "quote": "Bound memory"}
                        ],
                        "disposition": "dropped",
                    }
                )
            else:
                row_sources.append(
                    {"ref": f"{cid6}@r0#overview", "quote": "Bound memory"}
                )
        if row_sources:
            restored_matrix.insert(
                0,
                {
                    "id": "M-0",
                    "topic": "Memory bound",
                    "sources": row_sources,
                    "disposition": "adopted",
                    "target": "#overview",
                },
            )
            refs_joined = "; ".join(f"`{s['ref']}`" for s in row_sources)
            matrix_lines.append(f"| M-0 | {refs_joined} | adopted |")

        mpub = synth_state.publish_research_record(
            repo,
            run_dir,
            set_id=set_id,
            kind="reconciliation-report",
            slug=f"{slug}-matrix",
            summary="Synthesis reconciliation matrix",
            body="\n".join(matrix_lines) + "\n",
            run_role="reconciliation",
            run_kind="spec",
            multi_contributor=True,
            assurance=assurance,
            date_str=date_str,
            companion_dir=comp,
            target_status="active",
            run_id=run_id,
        )
        matrix_id6 = mpub.id6
        records_map[mpub.id6] = mpub.to_dict()

    # Publish working spec when requested (and not already created directly in N=1)
    if include_working_spec and working_doc_id6 is None:
        wpub = synth_state.publish_working_spec(
            repo,
            run_dir,
            set_id=set_id,
            slug=slug,
            title="Cache Layer Specification",
            body=working_spec_body or _valid_spec_body(),
            summary="Synthesized working spec",
            companion_dir=comp,
            date_str=date_str,
            assurance=assurance,
            run_id=run_id,
        )
        working_doc_id6 = wpub.id6
        working_doc_type = "spec"
        records_map[wpub.id6] = wpub.to_dict()

    # Findings ledger
    ledger = synth_loops.FindingsLedger(run_id=run_id)
    if open_material_findings and working_doc_id6:
        for f in open_material_findings:
            entry = dict(f)
            entry.setdefault("doc_id6", working_doc_id6)
            entry.setdefault("affects", ["R-01"])
            entry.setdefault("evidence", "Material finding evidence.")
            entry.setdefault("remedy", "Resolve material finding.")
            entry.setdefault("disposition", "open")
            entry.setdefault(
                "history", [{"iteration": 1, "actor": "sol", "disposition": "open"}]
            )
            ledger.findings.append(entry)
    ledger.save(comp)

    loops: Dict[str, Any] = {}
    if working_doc_id6:
        loops[working_doc_id6] = {
            "outcome": working_loop_outcome,
            "iterations": 1,
            "cap": 2,
            "unverified_finding_ids": list(unverified_finding_ids or ()),
            "done": True,
            "stale": False,
        }

    resolved_participants = [
        {
            "label": p["label"],
            "profile": f"{p['label']}-prof",
            "launch": {
                "runner": "agy" if p.get("ace") == "agy" else "oc",
                "model_id": p.get("model_id"),
                "variant": p.get("variant"),
            },
            "model_token": p.get("model_name"),
            "ace": p.get("ace"),
            "isolation": p.get("isolation", "enforced"),
        }
        for p in participants
    ]

    run_doc: Dict[str, Any] = {
        "synth_schema": 1,
        "run_id": run_id,
        "state": state,
        "waiting_reason": waiting_reason,
        "kind": "spec",
        "set_id": set_id,
        "slug": slug,
        "date": date_str,
        "as_of": f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}",
        "created_at": synth_state.utc_now_iso(),
        "source_commit": commit,
        "request_digest": "a" * 64,
        "config_digest": "b" * 64,
        "engine_version": "0.1.0",
        "brief": {
            "id6": brief_pub.id6,
            "path": brief_pub.rel_path,
            "sha256": brief_pub.body_sha256,
            "bytes": 64,
            "source_kind": "file",
            "title": "Cache Layer Specification",
            "obligation_count": len(obligations),
        },
        "original_brief_path": "brief.md",
        "resolved_config": {
            "mode": assurance,
            "participants": resolved_participants,
            "has_hidden_incumbent": has_hidden_incumbent,
        },
        "records": records_map,
        "candidates": candidates_map,
        "rejected_records": [rejected_id6] if rejected_id6 else [],
        "matrix_id6": matrix_id6,
        "restored_matrix": restored_matrix,
        "synthesis_completed": bool(matrix_id6),
        "working_doc_id6": working_doc_id6,
        "working_doc_type": working_doc_type,
        "working_doc_coverage": (
            coverage if coverage is not None else {"B-1": ["#overview"]}
        ),
        "loops": loops,
        "conflicts": list(conflicts or ()),
        "participation": f"{len(surv_labels)} of {len(participants)}",
        "generation_completed": True,
        "warnings": [],
    }

    synth_state.atomic_write_json(run_dir / synth_state.RUN_FILENAME, run_doc)
    synth_state.mirror_companion_provenance(
        run_dir, comp, repo_root=repo, run_doc=run_doc
    )
    synth_state.append_event(
        run_dir,
        "state-changed",
        {"to": state, "state": state, "reason": waiting_reason},
        run_id=run_id,
        companion_dir=comp,
        repo_root=repo,
    )
    synth_state.update_run_state_status(
        run_dir,
        state,
        reason=waiting_reason,
        extra={"brief_id6": brief_pub.id6, "brief_path": brief_pub.rel_path},
    )

    return {
        "run_dir": run_dir,
        "run_id": run_id,
        "set_id": set_id,
        "brief_id6": brief_pub.id6,
        "brief_path": brief_pub.path,
        "comp": comp,
        "working_doc_id6": working_doc_id6,
        "matrix_id6": matrix_id6,
        "assessment_id6": assessment_id6,
        "rejected_id6": rejected_id6,
        "candidates": candidates_map,
    }


def _seed_research_run(
    repo: Path,
    commit: str,
    *,
    set_id: str = "rescache",
    slug: str = "cache-study",
    working_body: Optional[str] = None,
    working_loop_outcome: str = "converged",
    obligations: Optional[List[Dict[str, Any]]] = None,
    question_partition: Optional[Dict[str, Any]] = None,
    answers: Optional[Dict[str, Any]] = None,
    claims_ledger: Optional[Dict[str, Any]] = None,
    citation_verdicts: Optional[Dict[str, str]] = None,
    candidate_max_confidence: Optional[Dict[str, str]] = None,
    last_checked_snapshot: Optional[Dict[str, Any]] = None,
    surviving_indices: Optional[Sequence[int]] = None,
    date_str: str = "20261222",
) -> Dict[str, Any]:
    """Seed a schema-valid research run ready for ``synth_finalize.run_finalize``."""
    participants = [
        {
            "label": "opus",
            "ace": "opencode",
            "model_name": "opus55high",
            "model_id": "anthropic/claude-opus-5-5",
            "variant": "high",
            "identity_class": "confirmed",
            "isolation": "enforced",
            "independence": "independent",
        },
        {
            "label": "sol",
            "ace": "opencode",
            "model_name": "gpt61solmedium",
            "model_id": "openai/gpt-6.1-sol",
            "variant": "medium",
            "identity_class": "confirmed",
            "isolation": "enforced",
            "independence": "independent",
        },
    ]
    surv_set = set(surviving_indices) if surviving_indices is not None else {0, 1}

    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id=set_id, kind="research", state="running", extra={"date": date_str}
    )
    brief_pub = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id=set_id,
        kind="research-prompt",
        slug=f"{slug}-brief",
        summary="Research brief",
        body="# Research Brief\n\n## Questions\n\n- B-1: Is latency bounded?\n- B-2: Which eviction policy wins?\n",
        run_role="brief",
        run_kind="research",
        assurance="thorough",
        date_str=date_str,
        run_id=run_id,
    )
    comp = brief_pub.companion_dir
    assert comp is not None

    eff_obligations = obligations or [
        {"id": "B-1", "text": "Is latency bounded?", "section": "Questions"},
        {"id": "B-2", "text": "Which eviction policy wins?", "section": "Questions"},
    ]
    synth_state.atomic_write_json(
        comp / "obligations.json",
        {"synth_schema": 1, "kind": "research", "obligations": eff_obligations},
    )
    synth_state.atomic_write_json(
        comp / "packet.json",
        {
            "synth_schema": 1,
            "source_commit": commit,
            "source_scope": [],
            "repo_files": [],
            "external_sources": [],
        },
    )

    records_map: Dict[str, Dict[str, Any]] = {brief_pub.id6: brief_pub.to_dict()}
    candidates_map: Dict[str, Dict[str, Any]] = {}
    for idx, p in enumerate(participants):
        lbl = p["label"]
        if idx not in surv_set:
            candidates_map[lbl] = {
                "id6": None,
                "participant": lbl,
                "failed": True,
                "rejected": False,
            }
            continue
        cpub = synth_state.publish_research_record(
            repo,
            run_dir,
            set_id=set_id,
            kind="source-draft",
            slug=slug,
            summary=f"Research candidate {lbl}",
            body=f"# Candidate {lbl}\n\n## Facts\n\n- Measured latency (S-1).\n",
            run_role="candidate",
            run_kind="research",
            participant=lbl,
            ace=p["ace"],
            model=p["model_name"],
            identity_class=p["identity_class"],
            isolation=p["isolation"],
            assurance="thorough",
            date_str=date_str,
            companion_dir=comp,
            target_status="active",
            run_id=run_id,
        )
        records_map[cpub.id6] = cpub.to_dict()
        candidates_map[lbl] = {
            "id6": cpub.id6,
            "participant": lbl,
            "record_type": "research",
            "path": cpub.rel_path,
            "revision": 0,
            "rev0_sha256": cpub.body_sha256,
            "body_sha256": cpub.body_sha256,
            "ace": p["ace"],
            "model": p["model_name"],
            "model_id": p["model_id"],
            "identity_class": p["identity_class"],
            "isolation": p["isolation"],
            "independence": p["independence"],
            "failed": False,
            "rejected": False,
        }

    mpub = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id=set_id,
        kind="reconciliation-report",
        slug=f"{slug}-matrix",
        summary="Research reconciliation matrix",
        body="# Research Matrix\n\n## Reconciliation Matrix\n\n| ID | Disposition |\n| --- | --- |\n| M-1 | adopted |\n",
        run_role="reconciliation",
        run_kind="research",
        multi_contributor=True,
        assurance="thorough",
        date_str=date_str,
        companion_dir=comp,
        target_status="active",
        run_id=run_id,
    )
    records_map[mpub.id6] = mpub.to_dict()

    if len(surv_set) >= 2:
        wpub = synth_research.stage_research_findings(
            repo,
            run_dir,
            set_id=set_id,
            slug=slug,
            summary="Research findings working record",
            body=working_body or _valid_research_body(),
            companion_dir=comp,
            stage="synthesize",
            participant_count=len(surv_set),
            has_incumbent=False,
            ace=None,
            model="reconciliation",
            isolation="enforced",
            assurance="thorough",
            date_str=date_str,
            run_id=run_id,
        )
    else:
        sole_idx = next(iter(surv_set))
        sole_p = participants[sole_idx]
        wpub = synth_research.stage_research_findings(
            repo,
            run_dir,
            set_id=set_id,
            slug=slug,
            summary="Research findings working record (single survivor)",
            body=working_body or _valid_research_body(),
            companion_dir=comp,
            stage="single-survivor",
            participant_count=1,
            has_incumbent=False,
            participant=sole_p["label"],
            ace=sole_p["ace"],
            model=sole_p["model_name"],
            identity_class=sole_p["identity_class"],
            isolation=sole_p["isolation"],
            assurance="thorough",
            date_str=date_str,
            run_id=run_id,
        )
    records_map[wpub.id6] = wpub.to_dict()

    default_ledger: Dict[str, Any] = claims_ledger or {
        "synth_schema": 1,
        "run_id": run_id,
        "as_of": "2026-12-22",
        "sources": [
            {
                "id": "S-1",
                "locator": "https://example.org/cache-bench",
                "canonical_locator": "https://example.org/cache-bench",
                "title": "Cache Benchmark",
                "publisher": "Example Labs",
                "published": "2026-10-01",
                "accessed": "2026-12-22",
                "origin": "https://example.org/cache-bench",
                "verdict": "verified",
            }
        ],
        "claims": [
            {
                "id": "C-1",
                "text": "Latency stays bounded under load.",
                "type": "fact",
                "sources": ["S-1"],
                "supporting_sources": [
                    {"source_id": "S-1", "verdict": "verified", "candidate": "opus"}
                ],
                "contradicting_sources": [],
                "confidence": "high",
                "impact": "high",
                "question_id": "B-1",
            }
        ],
    }
    synth_research.write_claims_ledger(comp, default_ledger)

    ledger = synth_loops.FindingsLedger(run_id=run_id)
    ledger.save(comp)

    run_doc: Dict[str, Any] = {
        "synth_schema": 1,
        "run_id": run_id,
        "state": "ready-to-finalize",
        "waiting_reason": None,
        "kind": "research",
        "set_id": set_id,
        "slug": slug,
        "date": date_str,
        "as_of": "2026-12-22",
        "created_at": synth_state.utc_now_iso(),
        "source_commit": commit,
        "request_digest": "c" * 64,
        "config_digest": "d" * 64,
        "engine_version": "0.1.0",
        "brief": {
            "id6": brief_pub.id6,
            "path": brief_pub.rel_path,
            "sha256": brief_pub.body_sha256,
            "bytes": 80,
            "source_kind": "file",
            "title": "Cache Layer Research",
            "obligation_count": len(eff_obligations),
        },
        "resolved_config": {
            "mode": "thorough",
            "participants": [
                {
                    "label": p["label"],
                    "launch": {
                        "runner": "oc",
                        "model_id": p["model_id"],
                        "variant": p["variant"],
                    },
                    "model_token": p["model_name"],
                    "ace": p["ace"],
                    "isolation": p["isolation"],
                }
                for p in participants
            ],
        },
        "records": records_map,
        "candidates": candidates_map,
        "matrix_id6": mpub.id6,
        "synthesis_completed": True,
        "working_doc_id6": wpub.id6,
        "working_doc_type": "research",
        "working_doc_coverage": {o["id"]: ["#facts"] for o in eff_obligations},
        "question_partition": question_partition,
        "research_answers": answers,
        "citation_verdicts": citation_verdicts or {"S-1": "verified"},
        "candidate_max_confidence": candidate_max_confidence or {"C-1": "high"},
        "last_checked_snapshot": last_checked_snapshot,
        "loops": {
            wpub.id6: {
                "outcome": working_loop_outcome,
                "iterations": 1,
                "cap": 2,
                "done": True,
                "stale": False,
            }
        },
        "conflicts": [],
        "participation": f"{len(surv_set)} of {len(participants)}",
        "generation_completed": True,
        "warnings": [],
    }
    synth_state.atomic_write_json(run_dir / synth_state.RUN_FILENAME, run_doc)
    synth_state.mirror_companion_provenance(
        run_dir, comp, repo_root=repo, run_doc=run_doc
    )
    synth_state.append_event(
        run_dir,
        "state-changed",
        {"to": "ready-to-finalize", "state": "ready-to-finalize"},
        run_id=run_id,
        companion_dir=comp,
        repo_root=repo,
    )
    synth_state.update_run_state_status(
        run_dir,
        "ready-to-finalize",
        extra={"brief_id6": brief_pub.id6, "brief_path": brief_pub.rel_path},
    )

    return {
        "run_dir": run_dir,
        "run_id": run_id,
        "set_id": set_id,
        "brief_id6": brief_pub.id6,
        "comp": comp,
        "working_doc_id6": wpub.id6,
        "matrix_id6": mpub.id6,
        "candidates": candidates_map,
    }


# ==================================================================================================
# V-01: Preview-by-default, locking, hard blocks, R-62, and fault-injection journal recovery (AC-36, AC-92)
# ==================================================================================================


def test_preview_writes_nothing_and_refuses_wrong_state_lock_and_hard_blocks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, fx = _clone_seeded_spec_run(tmp_path, monkeypatch)

    # 1. Preview (apply=False) writes zero records, metadata logs, or run-dir files
    before_records = _tree_digest(repo / ".aw" / "records")
    before_run = _tree_digest(fx["run_dir"])
    prev = synth_finalize.run_finalize(repo, fx["run_id"], apply=False)
    after_records = _tree_digest(repo / ".aw" / "records")
    after_run = _tree_digest(fx["run_dir"])
    assert prev.exit_code == 0
    assert prev.outcome == "preview"
    assert prev.applied is False
    assert prev.data["planned_state"] == "finalized-clean"
    assert prev.data["auto_advance"] == "multi-model"
    assert len(prev.data["planned_steps"]) >= 6
    assert (
        before_records == after_records
    ), "preview must not mutate any record or metadata log"
    assert before_run == after_run, "preview must not mutate run directory"

    # 2. Live run lock exits 2 run-locked without writing
    lock = synth_state.acquire_run_lock(fx["run_dir"])
    try:
        with pytest.raises(synth_finalize.SynthFinalizeError) as exc_prev:
            synth_finalize.run_finalize(repo, fx["run_id"], apply=False)
        assert exc_prev.value.exit_code == 2
        assert exc_prev.value.code == "run-locked"
        with pytest.raises(synth_finalize.SynthFinalizeError) as exc_app:
            synth_finalize.run_finalize(repo, fx["run_id"], apply=True)
        assert exc_app.value.exit_code == 2
        assert exc_app.value.code == "run-locked"
    finally:
        lock.release()

    # 3. Wrong states exit 2 without mutating records
    for bad_state in (
        "prepared",
        "running",
        "interrupted",
        "failed",
        "cancelled",
        "superseded",
    ):
        repo_s, fx_s = _clone_seeded_spec_run(
            tmp_path, monkeypatch, name=f"repo-{bad_state}", state=bad_state
        )
        snap_before = _tree_digest(repo_s / ".aw" / "records", exclude_top=("runs",))
        with pytest.raises(synth_finalize.SynthFinalizeError) as exc_ws:
            synth_finalize.run_finalize(repo_s, fx_s["run_id"], apply=True)
        assert exc_ws.value.exit_code == 2
        assert exc_ws.value.code == "wrong-state"
        assert (
            _tree_digest(repo_s / ".aw" / "records", exclude_top=("runs",))
            == snap_before
        )

    # 4. Section 6.4 hard blocks exit 2 without mutating records
    for reason in (
        "unknown-outcome",
        "artifact-modified",
        "leak-detected",
        "identity-mismatch",
    ):
        repo_h, fx_h = _clone_seeded_spec_run(
            tmp_path,
            monkeypatch,
            name=f"repo-hb-{reason}",
            state="waiting-for-human",
            waiting_reason=reason,
        )
        snap = _tree_digest(repo_h / ".aw" / "records", exclude_top=("runs",))
        with pytest.raises(synth_finalize.SynthFinalizeError) as exc_hb:
            synth_finalize.run_finalize(repo_h, fx_h["run_id"], apply=True)
        assert exc_hb.value.exit_code == 2
        assert exc_hb.value.code == reason
        assert _tree_digest(repo_h / ".aw" / "records", exclude_top=("runs",)) == snap

    # 5. Capped run with 1 survivor and no working spec exits 2 naming resume --continue-reduced & --from-run --reuse refine
    repo_cap, c_cap = _init_repo(tmp_path, monkeypatch, name="repo-cap-nowork")
    fx_cap = _seed_spec_run(
        repo_cap,
        c_cap,
        state="capped",
        surviving_indices=[0],
        include_matrix=False,
        include_working_spec=False,
        set_id="capnowork",
    )
    snap_cap = _tree_digest(repo_cap / ".aw" / "records", exclude_top=("runs",))
    with pytest.raises(synth_finalize.SynthFinalizeError) as exc_cap:
        synth_finalize.run_finalize(repo_cap, fx_cap["run_id"], apply=True)
    assert exc_cap.value.exit_code == 2
    assert exc_cap.value.code == "no-working-document"
    assert (
        "resume" in exc_cap.value.message
        and "--continue-reduced" in exc_cap.value.message
    )
    assert (
        "--from-run" in exc_cap.value.message
        and "--reuse refine" in exc_cap.value.message
    )
    assert _tree_digest(repo_cap / ".aw" / "records", exclude_top=("runs",)) == snap_cap

    # 6. Zero surviving candidates hard block
    repo_zero, c_zero = _init_repo(tmp_path, monkeypatch, name="repo-zero")
    fx_zero = _seed_spec_run(
        repo_zero,
        c_zero,
        state="waiting-for-human",
        waiting_reason="reduced-participation",
        surviving_indices=[],
        include_matrix=False,
        include_working_spec=False,
        set_id="zerocand",
    )
    with pytest.raises(synth_finalize.SynthFinalizeError) as exc_zero:
        synth_finalize.run_finalize(repo_zero, fx_zero["run_id"], apply=True)
    assert exc_zero.value.exit_code == 2


@pytest.mark.core
def test_r63_citation_keys_and_r64_decision_matrix_fast(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fast core behavioral invariant covering R-62, R-63, R-64, R-65, R-67, R-69, R-117, and preview."""
    clean_md = (
        "# Title\n\n## Overview\n\nSee [Overview](#overview) and note[^n1] and [ref][k1].\n\n"
        "[^n1]: Footnote body.\n"
        "[k1]: https://example.org/spec\n"
    )
    assert synth_finalize.check_internal_citation_keys(clean_md) == []
    bad_md = "# Title\n\n## Overview\n\nSee [Missing](#does-not-exist), note[^badfn], [x][badref], and (S-99).\n"
    bad_keys = synth_finalize.check_internal_citation_keys(
        bad_md, known_source_ids={"S-1"}
    )
    assert "anchor:#does-not-exist" in bad_keys
    assert "footnote:[^badfn]" in bad_keys
    assert "ref-link:[badref]" in bad_keys
    assert "source:S-99" in bad_keys

    lim = synth_finalize.render_known_limitations(
        blocking_conditions=["working-loop:capped-open"],
        open_material_findings=[
            {
                "id": "abc123.F01",
                "severity": "high",
                "class": "contract",
                "evidence": "Gap",
            }
        ],
        accept_limitations_text="Accepted by human.",
    )
    assert (
        "## Known limitations" in lim
        and "abc123.F01" in lim
        and "Accepted by human." in lim
    )

    # Exercise R-64 decision matrix across multi-model, not-multi-model, kept-draft, limitations, and R-63 failure
    r64_clean = synth_finalize.R64Evaluation(
        cond_a_synthesized_multi_candidate=True,
        cond_b_distinct_models=True,
        cond_c_r63_passed=True,
        cond_d_working_loop_clean=True,
        cond_e_no_open_maintainer_conflicts=True,
        cond_f_complete_participation=True,
        distinct_model_ids=("m1", "m2"),
        surviving_candidate_count=2,
        total_participants=2,
        working_loop_outcome="converged",
    )
    dec_mm = synth_finalize._decide_spec_outcome(
        r64_clean,
        run_id="run-1",
        working_doc_id6="abc123",
        keep_draft=False,
        accept_limitations=None,
    )
    assert (
        dec_mm["auto_advance"] == "multi-model"
        and dec_mm["exit_code"] == 0
        and dec_mm["next"] == "/aw-spec-review abc123"
        and dec_mm["next_display"] == "Next  /aw-spec-review abc123"
    )
    dec_kd = synth_finalize._decide_spec_outcome(
        r64_clean,
        run_id="run-1",
        working_doc_id6="abc123",
        keep_draft=True,
        accept_limitations=None,
    )
    assert dec_kd["auto_advance"] == "kept-draft" and dec_kd["exit_code"] == 0

    r64_cap = synth_finalize.R64Evaluation(
        cond_a_synthesized_multi_candidate=True,
        cond_b_distinct_models=True,
        cond_c_r63_passed=True,
        cond_d_working_loop_clean=False,
        cond_e_no_open_maintainer_conflicts=True,
        cond_f_complete_participation=True,
        working_loop_outcome="capped-open",
        blocking_conditions=("working-loop:capped-open",),
    )
    dec_lim = synth_finalize._decide_spec_outcome(
        r64_cap,
        run_id="run-1",
        working_doc_id6="abc123",
        keep_draft=False,
        accept_limitations="accepted",
    )
    assert (
        dec_lim["auto_advance"] == "limitations"
        and dec_lim["exit_code"] == 0
        and dec_lim["next"] == "/aw-spec-review abc123"
        and dec_lim["next_display"] == "Next  /aw-spec-review abc123"
    )

    # Fast 1-participant end-to-end preview + finalize (minimal git subprocesses)
    repo, fx = _clone_seeded_spec_variant(
        tmp_path, monkeypatch, "one_participant_no_matrix", name="core-fast"
    )
    prev = synth_finalize.run_finalize(repo, fx["run_id"], apply=False)
    assert (
        prev.exit_code == 0
        and prev.outcome == "preview"
        and prev.data["auto_advance"] == "not-multi-model"
    )
    fin = synth_finalize.run_finalize(repo, fx["run_id"], apply=True)
    assert (
        fin.exit_code == 0
        and fin.state == "finalized-clean"
        and fin.data["auto_advance"] == "not-multi-model"
    )
    assert (fx["run_dir"] / "receipt.json").is_file()


def test_r63_deterministic_checks_citations_leaks_requirements_coverage_and_companion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-01.4 / R-63: unresolved citation keys, missing R-* IDs, missing coverage, leaks, companion-invalid."""
    # Integrated R-63 check on a spec missing R-* IDs, missing coverage, bad anchor, leak, and corrupt companion
    fake_home_path = "/" + "Users" + "/alice/private/secret.txt"
    repo, fx = _clone_seeded_spec_run(
        tmp_path,
        monkeypatch,
        name="r63-checks",
        working_spec_body=(
            "# Spec Without Reqs\n\n## Overview\n\n"
            "No requirement ids here. Broken link [x](#no-such-anchor).\n"
        ),
        coverage={},
    )
    # Inject a post-publish leak directly into the working spec file to verify finalize's R-63 leak scan
    wpath = synth_finalize.resolve_record_path(repo, fx["working_doc_id6"])
    assert wpath is not None
    wpath.write_text(
        wpath.read_text(encoding="utf-8") + f"\nLeaked path: {fake_home_path}\n",
        encoding="utf-8",
    )
    # Corrupt packet.json to trigger companion-invalid
    (fx["comp"] / "packet.json").write_text("{invalid json\n", encoding="utf-8")
    prev = synth_finalize.run_finalize(repo, fx["run_id"], apply=False)
    assert prev.exit_code == 0
    assert prev.outcome == "preview"
    codes = set(prev.data["r63"]["blocking_codes"])
    assert "missing-requirement-ids" in codes
    assert "brief-coverage-missing" in codes
    assert "unresolved-citation-key" in codes
    assert "leak-detected" in codes
    assert "companion-invalid" in codes
    assert prev.data["planned_state"] == "finalized-with-limitations"
    assert prev.data["planned_exit_code"] == 1


def test_r62_never_touches_reviews_or_advances_past_to_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-36: reviews/ is untouched, no spec reaches reviewed, and no gate review event exists."""
    repo, fx = _clone_seeded_spec_run(tmp_path, monkeypatch)
    reviews_dir = repo / ".aw" / "records" / "reviews"
    reviews_dir.mkdir(parents=True, exist_ok=True)
    sentinel = reviews_dir / "README.md"
    sentinel.write_text("# Sentinel\n", encoding="utf-8")
    before_reviews = _tree_digest(reviews_dir)

    res = synth_finalize.run_finalize(repo, fx["run_id"], apply=True)
    assert res.exit_code == 0
    assert res.state == "finalized-clean"
    assert _tree_digest(reviews_dir) == before_reviews

    spec_id6 = fx["working_doc_id6"]
    ctx = artifact_meta.legacy_context(repo)
    st = artifact_meta.read(spec_id6, project_context=ctx)
    assert st.status == "to-review"
    assert st.status not in synth_finalize.FORBIDDEN_SPEC_STATUSES

    # Verify spec file has no forbidden gate fields and meta log has no gate review event
    spec_path = synth_finalize.resolve_record_path(repo, spec_id6)
    assert spec_path is not None
    spec_text = spec_path.read_text(encoding="utf-8")
    for forbidden_tok in ("- Readiness:", "- Approval:", "- Subject-Id:"):
        assert forbidden_tok not in spec_text

    meta_log = repo / ".aw" / "records" / "meta" / f"{spec_id6}.jsonl"
    events = [
        json.loads(line)
        for line in meta_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert not any(
        ev.get("op") == "review" and ev.get("review_kind") != "refinement"
        for ev in events
    )


@pytest.mark.parametrize("bucket", [0, 1, 2, 3])
def test_fault_injection_after_every_journal_step_and_cancel_after_receipt(
    bucket: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-92: crash after EVERY journal step (including promote_brief moving <C>) resumes cleanly."""
    # Reuse the worker-cached seeded repo with rejected candidate across buckets, cloning per crash index.
    seed_repo, seed_fx = _clone_seeded_spec_run(
        tmp_path,
        monkeypatch,
        name="seed-fault",
        include_rejected_candidate=True,
    )
    preview = synth_finalize.run_finalize(seed_repo, seed_fx["run_id"], apply=False)
    planned_keys = [s["step_key"] for s in preview.data["planned_steps"]]
    assert any(k.startswith("promote_brief:") for k in planned_keys)
    all_crash_indices = list(range(len(planned_keys) - 1))
    crash_indices = [i for i in all_crash_indices if i % 4 == bucket]

    class _SimulatedCrash(RuntimeError):
        pass

    orig_set_outcome = research_cmd.run_set_outcome
    orig_apply_moves = research_archive.apply_moves
    orig_note_spec = synth_state.note_working_spec
    orig_trans_spec = synth_state.transition_working_spec

    for fail_idx in crash_indices:
        repo, fx = _clone_seeded_spec_run(
            tmp_path,
            monkeypatch,
            name=f"fault-{fail_idx}",
            include_rejected_candidate=True,
        )
        pre_move_comp = fx["comp"]
        pre_move_brief = fx["brief_path"]

        # Track owner-verb calls by (op, id6) to prove ZERO recorded calls repeat on resume
        call_counts: Dict[Tuple[str, str], int] = {}

        def _spy_set_outcome(ns: Any) -> int:
            key = ("set_outcome", str(ns.id))
            call_counts[key] = call_counts.get(key, 0) + 1
            return orig_set_outcome(ns)

        def _spy_apply_moves(repo_r: Path, rroot: Path, moves: Any) -> List[str]:
            for m in moves:
                key = ("promote", f"{m.id6}:{m.new_status}")
                call_counts[key] = call_counts.get(key, 0) + 1
            return orig_apply_moves(repo_r, rroot, moves)

        def _spy_note_spec(repo_r: Path, id6: str, msg: str) -> int:
            key = ("spec_note", id6)
            call_counts[key] = call_counts.get(key, 0) + 1
            return orig_note_spec(repo_r, id6, msg)

        def _spy_trans_spec(repo_r: Path, id6: str, new_status: str, **kw: Any) -> int:
            key = ("spec_set", f"{id6}:{new_status}")
            call_counts[key] = call_counts.get(key, 0) + 1
            return orig_trans_spec(repo_r, id6, new_status, **kw)

        monkeypatch.setattr(research_cmd, "run_set_outcome", _spy_set_outcome)
        monkeypatch.setattr(research_archive, "apply_moves", _spy_apply_moves)
        monkeypatch.setattr(synth_state, "note_working_spec", _spy_note_spec)
        monkeypatch.setattr(synth_state, "transition_working_spec", _spy_trans_spec)

        seen_steps: List[str] = []

        def _crash_at(step_key: str, _step: Dict[str, Any]) -> None:
            seen_steps.append(step_key)
            if len(seen_steps) - 1 == fail_idx:
                raise _SimulatedCrash(
                    f"injected crash after step {fail_idx}: {step_key}"
                )

        with pytest.raises(_SimulatedCrash):
            synth_finalize.run_finalize(
                repo, fx["run_id"], apply=True, on_step_complete=_crash_at
            )

        assert not (fx["run_dir"] / "receipt.json").exists()
        assert (fx["run_dir"] / "journal.json").is_file()

        # Resume finalize after crash
        res2 = synth_finalize.run_finalize(repo, fx["run_id"], apply=True)
        assert (
            res2.exit_code == 0
        ), f"resume after step {fail_idx} failed: {res2.message}"
        assert res2.state == "finalized-clean"
        assert res2.data["auto_advance"] == "multi-model"

        # Every owner-verb call executed AT MOST ONCE across crash + resume!
        dups = {k: v for k, v in call_counts.items() if v > 1}
        assert (
            not dups
        ), f"repeated owner-verb calls after crash at step {fail_idx}: {dups}"

        # Pre-move companion directory MUST NOT exist or be recreated
        assert (
            not pre_move_comp.exists()
        ), f"stale pre-move <C> recreated after step {fail_idx}"
        assert not pre_move_brief.exists()

        # Post-move <C> must hold journal.json, receipt.json, and valid companion files
        moved_brief = synth_finalize.resolve_record_path(repo, fx["brief_id6"])
        assert moved_brief is not None and "reference" in moved_brief.parts
        moved_comp = research_contract.companion_dir_for(moved_brief)
        assert (moved_comp / "journal.json").is_file()
        assert (moved_comp / "receipt.json").is_file()
        assert (fx["run_dir"] / "receipt.json").is_file()
        comp_val = synth_outcome.validate_companion_files(moved_comp)
        assert (
            comp_val.valid
        ), f"companion invalid after step {fail_idx}: {comp_val.diagnostics}"

        # Third finalize returns identical receipt idempotently with zero owner-verb calls
        counts_before_third = dict(call_counts)
        res3 = synth_finalize.run_finalize(repo, fx["run_id"], apply=True)
        assert res3.exit_code == 0
        assert res3.state == "finalized-clean"
        assert res3.data["idempotent_replay"] is True
        assert call_counts == counts_before_third

        # cancel after receipt exits 2 already-published
        with pytest.raises(synth_engine.SynthEngineError) as exc_cancel:
            synth_engine.run_cancel(
                repo, fx["run_id"], reason="post-receipt", apply=True
            )
        assert exc_cancel.value.exit_code == 2
        assert exc_cancel.value.code == "already-published"

        # Zero duplicate id6s and zero research index drift
        rroot = research_contract.resolve_research_root(repo)
        drift = research_index.check_drift(repo, rroot)
        assert not drift, f"research drift after step {fail_idx}: {drift}"


def test_post_move_companion_writes_after_research_promote_brief(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-63a: once research-promote-brief moves <C>, all post-move journal/state/receipt writes target post-move <C>."""
    repo, fx = _clone_seeded_spec_run(tmp_path, monkeypatch, name="post-move-comp")
    pre_move_comp = fx["comp"]
    assert pre_move_comp.is_dir()

    seen_pre_move: List[str] = []
    seen_post_move: List[str] = []
    post_move_comp_holder: List[Path] = []
    brief_promoted = False

    def _observe(step_key: str, _step: Dict[str, Any]) -> None:
        nonlocal brief_promoted
        if step_key.startswith("promote_brief:"):
            brief_promoted = True
        if not brief_promoted:
            seen_pre_move.append(step_key)
            assert pre_move_comp.is_dir()
            pre_j = json.loads(
                (pre_move_comp / "journal.json").read_text(encoding="utf-8")
            )
            matched = [s for s in pre_j["steps"] if s["step_key"] == step_key]
            assert len(matched) == 1 and matched[0]["completed"] is True
            return

        seen_post_move.append(step_key)
        assert (
            not pre_move_comp.exists()
        ), f"stale pre-move companion recreated on step {step_key}"
        moved_brief = synth_finalize.resolve_record_path(repo, fx["brief_id6"])
        assert moved_brief is not None and "reference" in moved_brief.parts
        post_comp = research_contract.companion_dir_for(moved_brief)
        assert post_comp != pre_move_comp and post_comp.is_dir()
        if not post_move_comp_holder:
            post_move_comp_holder.append(post_comp)
        else:
            assert post_comp == post_move_comp_holder[0]

        post_j = json.loads((post_comp / "journal.json").read_text(encoding="utf-8"))
        matched = [s for s in post_j["steps"] if s["step_key"] == step_key]
        assert (
            len(matched) == 1 and matched[0]["completed"] is True
        ), f"post-move journal missing completed step {step_key}"

        if step_key.startswith("record_terminal_state:"):
            post_run = json.loads((post_comp / "run.json").read_text(encoding="utf-8"))
            assert post_run["state"] == "finalized-clean"
            events_text = (post_comp / "events.jsonl").read_text(encoding="utf-8")
            assert "run-finalized" in events_text
        elif step_key.startswith("write_receipt:"):
            post_receipt = json.loads(
                (post_comp / "receipt.json").read_text(encoding="utf-8")
            )
            assert post_receipt["run_id"] == fx["run_id"]
            assert post_receipt["state"] == "finalized-clean"
            assert post_receipt["brief_companion"] and (
                "reference/" in post_receipt["brief_companion"]
            )

    res = synth_finalize.run_finalize(
        repo, fx["run_id"], apply=True, on_step_complete=_observe
    )
    assert res.exit_code == 0
    assert res.state == "finalized-clean"
    assert seen_pre_move, "expected pre-move steps before promote_brief"
    assert any(k.startswith("promote_brief:") for k in seen_post_move)
    assert any(k.startswith("record_terminal_state:") for k in seen_post_move)
    assert any(k.startswith("write_receipt:") for k in seen_post_move)
    assert not pre_move_comp.exists()
    assert post_move_comp_holder
    post_comp = post_move_comp_holder[0]
    assert (post_comp / "journal.json").is_file()
    assert (post_comp / "receipt.json").is_file()
    comp_val = synth_outcome.validate_companion_files(post_comp)
    assert comp_val.valid, f"post-move companion invalid: {comp_val.diagnostics}"


# ==================================================================================================
# V-02: R-64 auto-advance, AC-37/37b/38/38b, soft limitations, provenance, and AC-58 walker
# ==================================================================================================


def test_todo_placeholder_blocks_even_with_accept_limitations_and_clean_3model_advances(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-37, AC-69, AC-96: TODO stays draft even under --accept-limitations; clean 3-model reaches to-review."""
    # 1. TODO placeholder keeps spec draft (exit 1, placeholder-text) even with --accept-limitations --by-human
    repo_todo, fx_todo = _clone_seeded_spec_run(
        tmp_path,
        monkeypatch,
        name="repo-todo",
        working_spec_body=_valid_spec_body(extra="TODO: fill in eviction timeout."),
    )
    res_todo = synth_finalize.run_finalize(repo_todo, fx_todo["run_id"], apply=True)
    assert res_todo.exit_code == 1
    assert res_todo.state == "finalized-with-limitations"
    assert res_todo.data["auto_advance"] == "none"
    assert "placeholder-text" in res_todo.data["blocking_conditions"]
    assert (
        artifact_meta.read(
            fx_todo["working_doc_id6"],
            project_context=artifact_meta.legacy_context(repo_todo),
        ).status
        == "draft"
    )

    # Even with --accept-limitations --by-human on a fresh TODO run, R-63 failure keeps spec draft!
    repo_todo2, fx_todo2 = _clone_seeded_spec_run(
        tmp_path,
        monkeypatch,
        name="repo-todo-acc",
        working_spec_body=_valid_spec_body(extra="TBD: define retry jitter."),
    )
    res_todo2 = synth_finalize.run_finalize(
        repo_todo2,
        fx_todo2["run_id"],
        accept_limitations="try to override placeholder",
        by_human=True,
        apply=True,
    )
    assert res_todo2.exit_code == 1
    assert res_todo2.data["auto_advance"] == "none"
    assert (
        artifact_meta.read(
            fx_todo2["working_doc_id6"],
            project_context=artifact_meta.legacy_context(repo_todo2),
        ).status
        == "draft"
    )

    # 2. Clean 3-model synthesis reaches to-review with honest isolation labels (AC-37, AC-69, AC-96)
    repo_clean, fx_clean = _clone_seeded_spec_run(
        tmp_path, monkeypatch, name="repo-clean"
    )
    res_clean = synth_finalize.run_finalize(repo_clean, fx_clean["run_id"], apply=True)
    assert res_clean.exit_code == 0
    assert res_clean.state == "finalized-clean"
    assert res_clean.data["auto_advance"] == "multi-model"
    spec_id6 = fx_clean["working_doc_id6"]
    assert res_clean.next == f"/aw-spec-review {spec_id6}"
    assert res_clean.data["next_display"] == f"Next  /aw-spec-review {spec_id6}"

    spec_path = synth_finalize.resolve_record_path(repo_clean, spec_id6)
    assert spec_path is not None and "to-review" in spec_path.parts
    spec_text = spec_path.read_text(encoding="utf-8")
    assert "## Synthesis provenance" in spec_text
    assert fx_clean["run_id"] in spec_text
    assert fx_clean["matrix_id6"] in spec_text
    assert "## Reconciliation Matrix" not in spec_text  # matrix linked, never copied
    assert "isolation: enforced" in spec_text
    assert "isolation: instruction-only" in spec_text
    assert "independent (instruction-only)" in spec_text
    # Never unqualified `independent` on the instruction-only candidate row (AC-96)
    gem_row = [
        ln for ln in spec_text.splitlines() if ln.startswith("|") and "`gem`" in ln
    ]
    assert len(gem_row) == 1
    assert "independent (instruction-only)" in gem_row[0]


def test_all_five_not_multi_model_cases_stay_draft_exit_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-37b: all 5 not-multi-model cases leave spec draft, exit 0, Next aw specs set to-review <id6>."""
    cases: List[Tuple[str, str]] = [
        ("case1-one-participant", "one_participant_no_matrix"),
        ("case2-one-survivor-of-three", "one_survivor_of_three"),
        ("case3-two-variants-one-model", "two_variants_one_model"),
        (
            "case4-one-participant-hidden-incumbent",
            "one_participant_hidden_incumbent",
        ),
        ("case5-two-imported-unknown-identity", "two_imported_matrix"),
    ]

    for cname, variant_key in cases:
        repo, fx = _clone_seeded_spec_variant(
            tmp_path, monkeypatch, variant_key, name=cname
        )
        res = synth_finalize.run_finalize(repo, fx["run_id"], apply=True)
        spec_id6 = fx["working_doc_id6"]
        assert (
            res.exit_code == 0
        ), f"{cname}: expected exit 0, got {res.exit_code} ({res.message})"
        assert res.state == "finalized-clean", f"{cname}: got {res.state}"
        assert (
            res.data["auto_advance"] == "not-multi-model"
        ), f"{cname}: got {res.data['auto_advance']}"
        assert (
            res.next == f"aw specs set to-review {spec_id6}"
        ), f"{cname}: got {res.next}"
        assert res.data["next_display"] == f"Next  aw specs set to-review {spec_id6}"
        st = artifact_meta.read(
            spec_id6, project_context=artifact_meta.legacy_context(repo)
        )
        assert st.status == "draft", f"{cname}: spec must remain draft"
        if cname == "case2-one-survivor-of-three":
            spec_p = synth_finalize.resolve_record_path(repo, spec_id6)
            assert spec_p is not None
            assert "participation: 1 of 3" in spec_p.read_text(encoding="utf-8")

    # Contrast: 2 imported candidates WITH supplied @<ace>/<token> distinct identities DO auto-advance (R-06a)
    repo_imp, fx_imp = _clone_seeded_spec_variant(
        tmp_path,
        monkeypatch,
        "two_imported_matrix",
        name="imported-identified",
        candidate_overrides={
            "imp_a": {
                "ace": "opencode",
                "model": "opus55high",
                "model_id": "opencode/opus55high",
                "identity_class": "unobservable",
                "identity_supplied": True,
                "isolation": "instruction-only",
                "independence": "independent",
            },
            "imp_b": {
                "ace": "agy",
                "model": "gemini38flashhigh",
                "model_id": "agy/gemini38flashhigh",
                "identity_class": "unobservable",
                "identity_supplied": True,
                "isolation": "instruction-only",
                "independence": "independent",
            },
        },
        participant_overrides={
            "imp_a": {
                "ace": "opencode",
                "model_token": "opus55high",
                "launch": {"runner": "oc", "model_id": "opencode/opus55high"},
            },
            "imp_b": {
                "ace": "agy",
                "model_token": "gemini38flashhigh",
                "launch": {"runner": "agy", "model_id": "agy/gemini38flashhigh"},
            },
        },
    )
    res_imp = synth_finalize.run_finalize(repo_imp, fx_imp["run_id"], apply=True)
    assert res_imp.exit_code == 0
    assert res_imp.data["auto_advance"] == "multi-model"


def test_soft_limitations_and_accept_limitations_rules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-24b, AC-30, AC-32, AC-38, R-36, R-69a: soft limitations & --accept-limitations --by-human."""
    # 1. capped-open -> exit 1 with ## Known limitations, then follow-up --accept-limitations --by-human advances!
    repo_co, fx_co = _clone_seeded_spec_run(
        tmp_path,
        monkeypatch,
        name="soft-capped-open",
        working_loop_outcome="capped-open",
        open_material_findings=[
            {
                "id": "spec01.F07",
                "severity": "high",
                "class": "contract",
                "evidence": "Eviction latency upper bound unspecified.",
            }
        ],
    )
    # Missing --by-human exits 2 before mutating anything
    with pytest.raises(synth_finalize.SynthFinalizeError) as exc_noh:
        synth_finalize.run_finalize(
            repo_co,
            fx_co["run_id"],
            accept_limitations="ok",
            by_human=False,
            apply=True,
        )
    assert exc_noh.value.exit_code == 2

    # Empty justification exits 2
    with pytest.raises(synth_finalize.SynthFinalizeError) as exc_empty:
        synth_finalize.run_finalize(
            repo_co,
            fx_co["run_id"],
            accept_limitations="   ",
            by_human=True,
            apply=True,
        )
    assert exc_empty.value.exit_code == 2

    # Fail-level leak inside --accept-limitations exits 2 leak-detected without mutating records
    leaked_note = "see " + "/" + "Users" + "/alice/private/secret.txt"
    with pytest.raises(synth_finalize.SynthFinalizeError) as exc_leak_note:
        synth_finalize.run_finalize(
            repo_co,
            fx_co["run_id"],
            accept_limitations=leaked_note,
            by_human=True,
            apply=True,
        )
    assert exc_leak_note.value.exit_code == 2
    assert exc_leak_note.value.code == "leak-detected"

    res_co = synth_finalize.run_finalize(repo_co, fx_co["run_id"], apply=True)
    assert res_co.exit_code == 1
    assert res_co.state == "finalized-with-limitations"
    assert res_co.data["auto_advance"] == "none"
    assert "--accept-limitations" in res_co.next
    spec_co = synth_finalize.resolve_record_path(repo_co, fx_co["working_doc_id6"])
    assert spec_co is not None
    text_co = spec_co.read_text(encoding="utf-8")
    assert "## Known limitations" in text_co
    assert "spec01.F07" in text_co

    # Follow-up --accept-limitations --by-human advances to to-review, logs note via MS, no raw Workflow history
    res_co_acc = synth_finalize.run_finalize(
        repo_co,
        fx_co["run_id"],
        accept_limitations="cap reached on F07",
        by_human=True,
        apply=True,
    )
    assert res_co_acc.exit_code == 0
    assert res_co_acc.state == "finalized-clean"
    assert res_co_acc.data["auto_advance"] == "limitations"
    assert res_co_acc.next == f"/aw-spec-review {fx_co['working_doc_id6']}"
    assert (
        res_co_acc.data["next_display"]
        == f"Next  /aw-spec-review {fx_co['working_doc_id6']}"
    )
    spec_co_moved = synth_finalize.resolve_record_path(
        repo_co, fx_co["working_doc_id6"]
    )
    assert spec_co_moved is not None and "to-review" in spec_co_moved.parts
    moved_text = spec_co_moved.read_text(encoding="utf-8")
    assert "cap reached on F07" in moved_text
    assert "## Workflow history" not in moved_text

    meta_log = (
        repo_co / ".aw" / "records" / "meta" / f"{fx_co['working_doc_id6']}.jsonl"
    )
    meta_events = [
        json.loads(ln)
        for ln in meta_log.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    assert any(
        ev.get("op") == "note" and "cap reached on F07" in str(ev.get("message", ""))
        for ev in meta_events
    )
    assert any(
        ev.get("op") == "transition" and ev.get("to") == "to-review"
        for ev in meta_events
    )

    # 2. capped-unverified emits fixes-unverified in ## Synthesis provenance and exits 1 (R-36)
    repo_cu, fx_cu = _clone_seeded_spec_run(
        tmp_path,
        monkeypatch,
        name="soft-capped-unverified",
        working_loop_outcome="capped-unverified",
        unverified_finding_ids=["spec01.F02", "spec01.F03"],
    )
    res_cu = synth_finalize.run_finalize(repo_cu, fx_cu["run_id"], apply=True)
    assert res_cu.exit_code == 1
    assert res_cu.state == "finalized-with-limitations"
    assert "fixes-unverified" in res_cu.warnings
    spec_cu = synth_finalize.resolve_record_path(repo_cu, fx_cu["working_doc_id6"])
    assert spec_cu is not None
    txt_cu = spec_cu.read_text(encoding="utf-8")
    assert "fixes-unverified" in txt_cu
    assert "spec01.F02" in txt_cu and "spec01.F03" in txt_cu
    assert "## Known limitations" in txt_cu

    # 3. accepted with open material findings exits 1 (AC-24b)
    repo_acc, fx_acc = _clone_seeded_spec_run(
        tmp_path,
        monkeypatch,
        name="soft-accepted-open",
        working_loop_outcome="accepted",
        open_material_findings=[
            {
                "id": "spec01.F11",
                "severity": "blocker",
                "class": "security",
                "evidence": "Missing bounds check.",
            }
        ],
    )
    res_acc = synth_finalize.run_finalize(repo_acc, fx_acc["run_id"], apply=True)
    assert res_acc.exit_code == 1
    assert res_acc.state == "finalized-with-limitations"
    spec_acc = synth_finalize.resolve_record_path(repo_acc, fx_acc["working_doc_id6"])
    assert spec_acc is not None
    assert "spec01.F11" in spec_acc.read_text(encoding="utf-8")

    # 4. open needs: maintainer conflict exits 1 (AC-30)
    repo_cf, fx_cf = _clone_seeded_spec_run(
        tmp_path,
        monkeypatch,
        name="soft-conflict",
        conflicts=[
            {
                "id": "X-1",
                "topic": "TTL vs LRU default",
                "needs": "maintainer",
                "decided": False,
            }
        ],
    )
    res_cf = synth_finalize.run_finalize(repo_cf, fx_cf["run_id"], apply=True)
    assert res_cf.exit_code == 1
    assert res_cf.state == "finalized-with-limitations"
    assert any("X-1" in b for b in res_cf.data["blocking_conditions"])

    # 5. reduced participation 2 of 3 exits 1 (AC-32)
    repo_red, c_red = _init_repo(tmp_path, monkeypatch, name="soft-reduced-2of3")
    fx_red = _seed_spec_run(repo_red, c_red, set_id="red2of3", surviving_indices=[0, 1])
    res_red = synth_finalize.run_finalize(repo_red, fx_red["run_id"], apply=True)
    assert res_red.exit_code == 1
    assert res_red.state == "finalized-with-limitations"
    assert any(
        "reduced-participation:2-of-3" in b for b in res_red.data["blocking_conditions"]
    )

    # 6. --accept-limitations --by-human on a ONE-MODEL capped-open spec keeps spec draft (AC-38)
    repo_1m, fx_1m = _clone_seeded_spec_variant(
        tmp_path,
        monkeypatch,
        "one_participant_no_matrix",
        name="soft-1model-accept",
        working_loop_outcome="capped-open",
    )
    res_1m = synth_finalize.run_finalize(
        repo_1m,
        fx_1m["run_id"],
        accept_limitations="single model accepted",
        by_human=True,
        apply=True,
    )
    assert res_1m.exit_code == 1
    assert res_1m.data["auto_advance"] == "none"
    assert (
        artifact_meta.read(
            fx_1m["working_doc_id6"],
            project_context=artifact_meta.legacy_context(repo_1m),
        ).status
        == "draft"
    )


def test_keep_draft_preserves_draft_while_promoting_intermediates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-38b: --keep-draft keeps spec draft (auto_advance: kept-draft) while promoting intermediates."""
    repo, fx = _clone_seeded_spec_run(tmp_path, monkeypatch)
    res = synth_finalize.run_finalize(repo, fx["run_id"], keep_draft=True, apply=True)
    assert res.exit_code == 0
    assert res.state == "finalized-clean"
    assert res.data["auto_advance"] == "kept-draft"
    assert res.next == f"aw specs set to-review {fx['working_doc_id6']}"

    ctx = artifact_meta.legacy_context(repo)
    assert (
        artifact_meta.read(fx["working_doc_id6"], project_context=ctx).status == "draft"
    )
    assert (
        artifact_meta.read(fx["matrix_id6"], project_context=ctx).status == "reference"
    )
    assert (
        artifact_meta.read(fx["brief_id6"], project_context=ctx).status == "reference"
    )


def test_end_to_end_traceability_link_walker_ac58(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-58: walk ## Synthesis provenance -> matrix -> revisions -> moved <C> files & dispatch summaries."""
    repo, fx = _clone_seeded_spec_run(tmp_path, monkeypatch)
    res = synth_finalize.run_finalize(repo, fx["run_id"], apply=True)
    assert res.exit_code == 0

    spec_path = synth_finalize.resolve_record_path(repo, fx["working_doc_id6"])
    assert spec_path is not None
    spec_text = spec_path.read_text(encoding="utf-8")

    # Extract provenance section
    prov_start = spec_text.index("## Synthesis provenance")
    prov_text = spec_text[prov_start:]

    # 1. Resolve Matrix id6 -> verify promoted matrix record exists and parses source revisions
    m_mat = re.search(r"- Matrix: `([a-z0-9-]+)`", prov_text)
    assert m_mat is not None
    matrix_id6 = m_mat.group(1)
    assert matrix_id6 == fx["matrix_id6"]
    matrix_path = synth_finalize.resolve_record_path(repo, matrix_id6)
    assert matrix_path is not None and matrix_path.is_file()
    matrix_text = matrix_path.read_text(encoding="utf-8")

    # 2. Extract brief companion path -> verify moved <C> exists
    m_comp = re.search(r"- Brief companion: `([^`]+)`", prov_text)
    assert m_comp is not None
    moved_comp = repo / m_comp.group(1)
    assert moved_comp.is_dir()

    # 3. Walk every candidate id6 and revision ref in matrix -> verify each intermediate record exists
    cand_refs = re.findall(r"`([a-z0-9-]+)@r(\d+)", matrix_text)
    assert len(cand_refs) == 3
    reached_records = {fx["brief_id6"], matrix_id6}
    for cid6, rev_str in cand_refs:
        cpath = synth_finalize.resolve_record_path(repo, cid6)
        assert cpath is not None and cpath.is_file(), f"dangling candidate {cid6}"
        reached_records.add(cid6)
        rev_file = moved_comp / "revisions" / f"{cid6}-r{int(rev_str):02d}.md"
        assert rev_file.is_file(), f"dangling revision file {rev_file}"

    # 4. Walk every assessment, companion revision link, and dispatch summary link in provenance
    if fx["assessment_id6"]:
        assert fx["assessment_id6"] in prov_text
        apath = synth_finalize.resolve_record_path(repo, fx["assessment_id6"])
        assert apath is not None and apath.is_file()
        reached_records.add(fx["assessment_id6"])

    rev_links = re.findall(r"- `([^`]+/revisions/[^`]+\.md)`", prov_text)
    assert rev_links
    for rel_link in rev_links:
        assert (repo / rel_link).is_file(), f"dangling revision link: {rel_link}"
    disk_revs = {p.name for p in (moved_comp / "revisions").iterdir() if p.is_file()}
    linked_revs = {Path(r).name for r in rev_links}
    assert linked_revs == disk_revs

    disp_links = re.findall(r": `([^`]+/dispatches/d\d+\.json)`", prov_text)
    assert len(disp_links) == 3
    for dlink in disp_links:
        dpath = repo / dlink
        assert dpath.is_file(), f"dangling dispatch summary link: {dlink}"
        djson = json.loads(dpath.read_text(encoding="utf-8"))
        assert "session_id" not in djson
    disk_disps = {p.name for p in (moved_comp / "dispatches").glob("d*.json")}
    assert {Path(d).name for d in disp_links} == disk_disps

    # Every retained intermediate record was reached
    expected_intermediates = {
        fx["brief_id6"],
        fx["matrix_id6"],
        fx["assessment_id6"],
        *(c["id6"] for c in fx["candidates"].values()),
    }
    assert expected_intermediates.issubset(reached_records)


# ==================================================================================================
# V-03: Spec promotion/attention/worktrees/--commit, Research finalize, and Multi-backend (AC-105)
# ==================================================================================================


def test_spec_finalize_flushes_matrix_promotes_attention_worktrees_and_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-39, AC-44c, AC-51c: matrix flush, consumed-by, attention active->done, worktree cleanup, --commit."""
    repo, commit = _init_repo(tmp_path, monkeypatch)
    fx = _seed_spec_run(
        repo,
        commit,
        set_id="attflow",
        non_contributing_candidate_idx=2,  # gem contributed 0 adopted/adapted rows -> informational
    )

    # Before finalize: matrix record has empty body (deferred in <C>/matrix.md) and attention classifies brief as active
    mat_before = synth_finalize.resolve_record_path(repo, fx["matrix_id6"])
    assert mat_before is not None
    assert "## Reconciliation Matrix" not in mat_before.read_text(encoding="utf-8")

    att_before, _drift_before = attention.scan(repo)
    brief_item_before = next(
        (it for it in att_before if it.id == fx["brief_id6"]), None
    )
    assert brief_item_before is not None
    assert (
        brief_item_before.attention_class == "active"
    ), f"expected active before finalize, got {brief_item_before}"

    # Commit all pre-finalize tracked records (simulating aw synth spec --commit --apply)
    # so finalize --commit must cleanly commit all pre-move deletions, moved <C>, journal.json, and receipt.json.
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/records/runs/\n", encoding="utf-8"
    )
    _git(repo, "add", ".gitignore", ".aw/records")
    _git(repo, "commit", "-q", "-m", "pre-finalize tracked records")

    # Create a lingering synth dispatch worktree directory + an unrelated dirty file
    wt_root = repo / ".aw" / "worktrees"
    wt_root.mkdir(parents=True, exist_ok=True)
    stale_wt = wt_root / f"synth-{fx['run_id']}-opus-generate"
    stale_wt.mkdir(parents=True, exist_ok=True)
    (stale_wt / "scratch.txt").write_text("temp\n", encoding="utf-8")

    unrelated = repo / "UNRELATED.txt"
    unrelated.write_text("do not commit me\n", encoding="utf-8")

    res = synth_finalize.run_finalize(repo, fx["run_id"], apply=True, commit=True)
    assert res.exit_code == 0
    assert res.state == "finalized-clean"

    # 1. Matrix body flushed and moved to reference/YYYYMM/
    mat_after = synth_finalize.resolve_record_path(repo, fx["matrix_id6"])
    assert mat_after is not None and "reference" in mat_after.parts
    assert "## Reconciliation Matrix" in mat_after.read_text(encoding="utf-8")

    # 2. Outcomes & consumed-by: adopted for contributors/assessment/matrix; informational for non-contributor
    ctx = artifact_meta.legacy_context(repo)
    spec_id6 = fx["working_doc_id6"]
    st_opus = artifact_meta.read(fx["candidates"]["opus"]["id6"], project_context=ctx)
    st_gem = artifact_meta.read(fx["candidates"]["gem"]["id6"], project_context=ctx)
    st_mat = artifact_meta.read(fx["matrix_id6"], project_context=ctx)
    assert st_opus.status == "reference" and st_opus.fields.get("outcome") == "adopted"
    assert st_opus.fields.get("consumed_by") == [spec_id6]
    assert (
        st_gem.status == "reference" and st_gem.fields.get("outcome") == "informational"
    )
    assert st_gem.fields.get("consumed_by") == [spec_id6]
    assert st_mat.status == "reference" and st_mat.fields.get("outcome") == "adopted"
    assert st_mat.fields.get("consumed_by") == [spec_id6]

    # 3. Zero aw research index --check drift
    rroot = research_contract.resolve_research_root(repo)
    assert research_index.check_drift(repo, rroot) == []

    # 4. aw attention moves brief from active -> done (AC-51c)
    att_after, _drift_after = attention.scan(repo)
    brief_item_after = next((it for it in att_after if it.id == fx["brief_id6"]), None)
    assert brief_item_after is not None
    assert (
        brief_item_after.attention_class == "done"
    ), f"expected done after finalize, got {brief_item_after}"

    # 5. Dispatch worktree removed (AC-44c)
    assert not stale_wt.exists()

    # 6. --commit committed ONLY finalize-touched tracked paths (including pre-move deletions,
    #    <C>/journal.json, and <C>/receipt.json, never UNRELATED.txt, .aw/state/, or <run_dir>)
    assert res.data["commit"]["committed"] is True
    committed_files = _git(
        repo, "show", "--name-only", "--pretty=format:", "HEAD"
    ).splitlines()
    assert "UNRELATED.txt" not in committed_files
    assert not any(p.startswith(".aw/state/") for p in committed_files)
    assert not any(p.startswith(".aw/records/runs/") for p in committed_files)
    assert any(fx["working_doc_id6"] in p for p in committed_files)
    assert any(p.endswith("/journal.json") for p in committed_files)
    assert any(p.endswith("/receipt.json") for p in committed_files)
    assert _git(repo, "status", "--porcelain").splitlines() == ["?? UNRELATED.txt"]


def test_journal_resume_before_write_final_preserves_accept_limitations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Crash after flush_matrix (before write_final_spec) preserves journaled --accept-limitations on resume."""
    repo, fx = _clone_seeded_spec_run(
        tmp_path,
        monkeypatch,
        name="resume-lim",
        working_loop_outcome="capped-open",
        open_material_findings=[
            {
                "id": "spec01.F09",
                "severity": "high",
                "class": "contract",
                "evidence": "Retry cap unspecified.",
            }
        ],
    )

    class _CrashAfterFlush(RuntimeError):
        pass

    def _crash(step_key: str, _step: Dict[str, Any]) -> None:
        if step_key.startswith("flush_matrix:"):
            raise _CrashAfterFlush(step_key)

    with pytest.raises(_CrashAfterFlush):
        synth_finalize.run_finalize(
            repo,
            fx["run_id"],
            accept_limitations="operator accepts F09 cap",
            by_human=True,
            apply=True,
            on_step_complete=_crash,
        )

    # Resume without re-passing --accept-limitations: journal must restore both decision and note text
    res = synth_finalize.run_finalize(repo, fx["run_id"], apply=True)
    assert res.exit_code == 0
    assert res.state == "finalized-clean"
    assert res.data["auto_advance"] == "limitations"
    spec_path = synth_finalize.resolve_record_path(repo, fx["working_doc_id6"])
    assert spec_path is not None and "to-review" in spec_path.parts
    text = spec_path.read_text(encoding="utf-8")
    assert "## Known limitations" in text
    assert "operator accepts F09 cap" in text


def test_research_finalize_flush_caps_structure_completeness_and_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-39, AC-56, AC-56b, AC-56d, AC-80, AC-94: research finalize full contract."""
    # 1. Clean research run with R-114e post-check claim cap + verified inconclusive B-2 answer (AC-80, AC-94)
    claims_with_post_check = {
        "synth_schema": 1,
        "run_id": "placeholder",
        "as_of": "2026-12-22",
        "sources": [
            {
                "id": "S-1",
                "locator": "https://example.org/cache-bench",
                "canonical_locator": "https://example.org/cache-bench",
                "title": "Cache Benchmark",
                "publisher": "Example Labs",
                "published": "2026-10-01",
                "accessed": "2026-12-22",
                "origin": "https://example.org/cache-bench",
                "verdict": "verified",
            },
            {
                "id": "S-2",
                "locator": "https://example.org/new-post-revise",
                "canonical_locator": "https://example.org/new-post-revise",
                "title": "Unchecked Post-Revise Source",
                "publisher": "Blog",
                "published": "2026-11-01",
                "accessed": "2026-12-22",
                "origin": "https://example.org/new-post-revise",
                "verdict": "not-checked",
            },
        ],
        "claims": [
            {
                "id": "C-1",
                "text": "Latency stays bounded under load.",
                "type": "fact",
                "sources": ["S-1"],
                "supporting_sources": [
                    {"source_id": "S-1", "verdict": "verified", "candidate": "opus"}
                ],
                "contradicting_sources": [],
                "confidence": "high",
                "impact": "high",
                "question_id": "B-1",
            },
            {
                "id": "C-2",
                "text": "Synthesis-added claim without candidate origin.",
                "type": "inference",
                "sources": ["S-2"],
                "supporting_sources": [{"source_id": "S-2", "verdict": "not-checked"}],
                "contradicting_sources": [],
                "confidence": "high",
                "impact": "normal",
                "question_id": "B-1",
            },
        ],
    }
    baseline_for_snapshot = {
        "sources": [claims_with_post_check["sources"][0]],
        "claims": [claims_with_post_check["claims"][0]],
    }
    snap_r114 = synth_research.capture_last_checked_snapshot(
        baseline_for_snapshot, {"S-1": "verified"}
    )
    repo, fx = _clone_seeded_research_run(
        tmp_path,
        monkeypatch,
        name="res-clean",
        surviving_indices=(0, 1),
        claims_ledger=claims_with_post_check,
        answers={
            "B-1": {"status": "answered", "source_ids": ["S-1"]},
            "B-2": {
                "status": "inconclusive",
                "text": "Cannot be decided from available evidence.",
                "source_ids": ["S-1"],
            },
        },
        citation_verdicts={"S-1": "verified"},
        candidate_max_confidence={"C-1": "high"},
        last_checked_snapshot=snap_r114,
    )

    # Refuse --accept-limitations on research run with exit 2 not-applicable BEFORE mutating anything (AC-56b)
    snap_before = _tree_digest(repo / ".aw" / "records")
    with pytest.raises(synth_finalize.SynthFinalizeError) as exc_na:
        synth_finalize.run_finalize(
            repo,
            fx["run_id"],
            accept_limitations="not allowed",
            by_human=True,
            apply=True,
        )
    assert exc_na.value.exit_code == 2
    assert exc_na.value.code == "not-applicable"
    assert _tree_digest(repo / ".aw" / "records") == snap_before

    # Before finalize, findings file body is deferred in <C>/working.md (AC-56d)
    f_before = synth_finalize.resolve_record_path(repo, fx["working_doc_id6"])
    assert f_before is not None
    assert "## Facts" not in f_before.read_text(encoding="utf-8")

    res = synth_finalize.run_finalize(repo, fx["run_id"], apply=True)
    assert res.exit_code == 0, f"expected clean research finalize, got: {res.message}"
    assert res.state == "finalized-clean"
    assert res.data["auto_advance"] is None

    # Final findings record flushed, promoted to reference/YYYYMM/, informational, empty consumed-by, no spec fields
    f_after = synth_finalize.resolve_record_path(repo, fx["working_doc_id6"])
    assert f_after is not None and "reference" in f_after.parts
    assert res.next.endswith(f_after.name)
    assert res.data["next_display"].startswith("Next  ")
    ftext = f_after.read_text(encoding="utf-8")
    assert "## Facts" in ftext
    assert "## Inferences" in ftext
    assert "## Recommendations" in ftext
    assert "## Contradictions and open evidence" in ftext
    assert "C-2" in ftext  # R-114e/f capped synthesis claim listed
    assert "## Synthesis provenance" in ftext
    assert "model-diversity:" in ftext
    assert "to-review" not in ftext
    assert "- Readiness:" not in ftext

    ctx = artifact_meta.legacy_context(repo)
    for rid in (
        fx["working_doc_id6"],
        fx["matrix_id6"],
        fx["candidates"]["opus"]["id6"],
    ):
        st = artifact_meta.read(rid, project_context=ctx)
        assert st.status == "reference"
        assert st.fields.get("outcome") == "informational"
        assert not st.fields.get("consumed_by")
    assert (
        research_index.check_drift(repo, research_contract.resolve_research_root(repo))
        == []
    )

    # 2. Uninvestigated question (split partition with dropped participant) -> finalized-with-limitations exit 1 (AC-94)
    repo_uninv, fx_uninv = _clone_seeded_research_run(
        tmp_path,
        monkeypatch,
        name="res-uninvestigated",
        surviving_indices=(0,),  # sol dropped
        question_partition={
            "mode": "split",
            "question_to_participants": {"B-1": ["opus"], "B-2": ["sol"]},
        },
    )
    res_uninv = synth_finalize.run_finalize(repo_uninv, fx_uninv["run_id"], apply=True)
    assert res_uninv.exit_code == 1
    assert res_uninv.state == "finalized-with-limitations"
    assert "question-incomplete" in res_uninv.data["blocking_conditions"]
    f_uninv = synth_finalize.resolve_record_path(
        repo_uninv, fx_uninv["working_doc_id6"]
    )
    assert f_uninv is not None and "## Known limitations" in f_uninv.read_text(
        encoding="utf-8"
    )

    # 3. capped-open and skipped working loops -> finalized-with-limitations exit 1 (AC-56b)
    for bad_loop in ("capped-open", "skipped"):
        repo_bl, fx_bl = _clone_seeded_research_run(
            tmp_path,
            monkeypatch,
            name=f"res-{bad_loop}",
            surviving_indices=(0, 1),
            working_loop_outcome=bad_loop,
        )
        res_bl = synth_finalize.run_finalize(repo_bl, fx_bl["run_id"], apply=True)
        assert res_bl.exit_code == 1
        assert res_bl.state == "finalized-with-limitations"
        f_bl = synth_finalize.resolve_record_path(repo_bl, fx_bl["working_doc_id6"])
        assert f_bl is not None and "## Known limitations" in f_bl.read_text(
            encoding="utf-8"
        )


@pytest.mark.parametrize("backend", ["repository", "companion", "home"])
def test_multi_backend_repository_companion_and_home_ac105(
    backend: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-105: full finalize lifecycle across repository, companion, and home record placements."""
    aw_home = tmp_path / f"aw_home_{backend}"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))
    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()

    repo = tmp_path / f"target_{backend}"
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "backend-test@example.invalid")
    _git(repo, "config", "user.name", "Backend Test")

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
        (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "records" / "specs" / "draft").mkdir(
            parents=True, exist_ok=True
        )
        (repo / ".aw" / "records" / "research" / "active").mkdir(
            parents=True, exist_ok=True
        )
        expected_records_parent = (repo / ".aw" / "records").resolve()
    elif backend == "companion":
        companion = tmp_path / f"companion_{backend}"
        companion.mkdir(parents=True, exist_ok=True)
        _git(companion, "init", "-q")
        _git(companion, "config", "user.email", "backend-test@example.invalid")
        _git(companion, "config", "user.name", "Backend Test")
        (companion / "records" / "meta").mkdir(parents=True, exist_ok=True)
        (companion / "records" / "specs" / "draft").mkdir(parents=True, exist_ok=True)
        (companion / "records" / "research" / "active").mkdir(
            parents=True, exist_ok=True
        )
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

    _git(repo, "add", "app.py")
    _git(repo, "commit", "-q", "-m", "initial backend commit")
    commit = _git(repo, "rev-parse", "HEAD")

    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()

    fx = _seed_spec_run(repo, commit, set_id=f"bk{backend[:4]}")
    res = synth_finalize.run_finalize(repo, fx["run_id"], apply=True)
    assert res.exit_code == 0, f"{backend} finalize failed: {res.message}"
    assert res.state == "finalized-clean"
    assert res.data["auto_advance"] == "multi-model"

    # Verify spec, brief, and moved companion all live under the backend's resolved owner root
    spec_path = synth_finalize.resolve_record_path(repo, fx["working_doc_id6"])
    brief_path = synth_finalize.resolve_record_path(repo, fx["brief_id6"])
    assert spec_path is not None and spec_path.resolve().is_relative_to(
        expected_records_parent
    )
    assert brief_path is not None and brief_path.resolve().is_relative_to(
        expected_records_parent
    )
    assert "to-review" in spec_path.parts
    assert "reference" in brief_path.parts

    moved_comp = research_contract.companion_dir_for(brief_path)
    assert moved_comp.is_dir() and moved_comp.resolve().is_relative_to(
        expected_records_parent
    )

    # For companion and home backends, target repo holds no .aw/records tree
    if backend in ("companion", "home"):
        assert not (repo / ".aw" / "records").exists()

    # Delete private run_dir and confirm durable provenance survives in moved <C> (AC-71, AC-105)
    shutil.rmtree(fx["run_dir"])
    for req_file in ("run.json", "events.jsonl", "journal.json", "receipt.json"):
        assert (
            moved_comp / req_file
        ).is_file(), f"{backend}: missing {req_file} in moved <C>"

    # Zero research index drift and zero leak-sanitizer fails on the final spec
    rroot = research_contract.resolve_research_root(repo)
    assert research_index.check_drift(repo, rroot) == []
    ruleset = leak_sanitizer.build_ruleset(repo, include_warn=False)
    leaks = leak_sanitizer.scan_text(
        spec_path.read_text(encoding="utf-8"), "final-spec", ruleset, include_warn=False
    )
    assert not [
        f for f in leaks if f.severity == "fail"
    ], f"{backend}: leaks found: {leaks}"


# ==================================================================================================
# Multi-synthesizer finalization: classification, <C>/alternatives/ leak scan, provenance, and R-64
# ==================================================================================================


def test_finalize_multisyn_spec_research_leak_scan_provenance_and_r64(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-03: finalize promotes selected (adopted in spec) and unselected (informational +
    consumed-by in spec, empty consumed-by in research) alternative syntheses plus selector
    assessments to reference/YYYYMM/, deletes zero records, scans <C>/alternatives/ for leaks
    during R-63, renders multi-synthesizer and selector/maintainer lineage in ## Synthesis
    provenance, and does not inflate R-64 distinct-model counts with alternative syntheses."""
    # 1. Spec run with 2 alternative syntheses (1 selected, 1 unselected) + selector assessment
    repo, fx = _clone_seeded_spec_run(tmp_path, monkeypatch, name="msyn-spec-fin")
    run_id = fx["run_id"]
    run_dir = fx["run_dir"]
    comp = fx["comp"]
    msyn_set_id = fx["set_id"]
    rdoc = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))

    alt_sel = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id=msyn_set_id,
        kind="source-draft",
        slug="cache-layer",
        summary="Selected alternative synthesis by opus",
        body=_valid_spec_body("Opus Alternative"),
        run_role="alternative-synthesis",
        run_kind="spec",
        participant="opus",
        ace="opencode",
        model="opus55high",
        identity_class="confirmed",
        isolation="enforced",
        assurance="thorough",
        date_str="20261222",
        companion_dir=comp,
        target_status="active",
        run_id=run_id,
    )
    alt_unsel = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id=msyn_set_id,
        kind="source-draft",
        slug="cache-layer",
        summary="Unselected alternative synthesis by sol",
        body=_valid_spec_body("Sol Alternative"),
        run_role="alternative-synthesis",
        run_kind="spec",
        participant="sol",
        ace="opencode",
        model="gpt61solmedium",
        identity_class="confirmed",
        isolation="enforced",
        assurance="thorough",
        date_str="20261222",
        companion_dir=comp,
        target_status="active",
        run_id=run_id,
    )
    sel_ass = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id=msyn_set_id,
        kind="assessment",
        slug="cache-layer-select",
        summary="Blind selector assessment by gem",
        body="# Selection Assessment\n\nSelected opus over sol.\n",
        run_role="assessment",
        run_kind="spec",
        participant="gem",
        ace="agy",
        model="gemini38flashhigh",
        identity_class="echoed",
        isolation="instruction-only",
        assurance="thorough",
        assessment_subject=alt_sel.id6,
        date_str="20261222",
        companion_dir=comp,
        target_status="active",
        run_id=run_id,
    )

    rdoc["records"][alt_sel.id6] = alt_sel.to_dict()
    rdoc["records"][alt_unsel.id6] = alt_unsel.to_dict()
    rdoc["records"][sel_ass.id6] = sel_ass.to_dict()
    rdoc["alternative_syntheses"] = {
        "opus": {
            "id6": alt_sel.id6,
            "participant": "opus",
            "ace": "opencode",
            "model_token": "opus55high",
            "identity_class": "confirmed",
            "isolation": "enforced",
            "rejected": False,
            "failed": False,
        },
        "sol": {
            "id6": alt_unsel.id6,
            "participant": "sol",
            "ace": "opencode",
            "model_token": alt_unsel.model,
            "identity_class": "confirmed",
            "isolation": "enforced",
            "rejected": False,
            "failed": False,
        },
    }
    rdoc["synthesis_selection"] = {
        "selected_id6": alt_sel.id6,
        "selected_participant": "opus",
        "mode": "selector",
        "selector_label": "gem",
        "selector_ace": "agy",
        "selector_model_token": "gemini38flashhigh",
        "selector_identity_class": "echoed",
        "selector_isolation": "instruction-only",
        "assessment_id6": sel_ass.id6,
        "rationale": "Opus satisfied all obligations cleanly.",
    }
    rdoc["restored_matrix"].append(
        {
            "id": "M-99",
            "topic": "Unselected alternative",
            "sources": [
                {"ref": f"{alt_unsel.id6}@r0#overview", "quote": "Sol Alternative"}
            ],
            "relation": "conflict",
            "disposition": "rejected",
            "target": None,
            "origin": "alternative-synthesis",
            "rationale": "Candidate-level source only.",
            "conflict": None,
        }
    )
    synth_state.atomic_write_json(run_dir / "run.json", rdoc)
    synth_state.atomic_write_json(comp / "run.json", rdoc)

    # Leak scan covers <C>/alternatives/ during R-63!
    alt_dir = comp / "alternatives"
    alt_dir.mkdir(parents=True, exist_ok=True)
    leaked_file = alt_dir / f"{alt_unsel.id6}-matrix.md"
    leaked_file.write_text(
        f"# Draft Matrix\n\nLeaked home path: {Path.home()}/secret/token\n",
        encoding="utf-8",
    )
    r63_leak = synth_finalize.run_r63_checks(
        repo,
        rdoc,
        companion_dir=comp,
        prepared_body=_valid_spec_body(),
    )
    assert "leak-detected" in r63_leak.blocking_codes

    # Scrub <C>/alternatives/ and finalize cleanly
    leaked_file.write_text("# Draft Matrix\n\nClean draft matrix.\n", encoding="utf-8")
    synth_state.atomic_write_json(
        alt_dir / f"{alt_unsel.id6}-matrix.json",
        {"id6": alt_unsel.id6, "participant": "sol", "restored_matrix": []},
    )
    fin_spec = synth_finalize.run_finalize(repo, run_id, apply=True)
    assert fin_spec.exit_code == 0, fin_spec.message
    assert fin_spec.state == "finalized-clean"
    assert fin_spec.data["auto_advance"] == "multi-model"

    ctx = artifact_meta.legacy_context(repo)
    st_sel = artifact_meta.read(alt_sel.id6, project_context=ctx)
    st_unsel = artifact_meta.read(alt_unsel.id6, project_context=ctx)
    st_ass = artifact_meta.read(sel_ass.id6, project_context=ctx)
    assert st_sel.status == "reference"
    assert st_sel.fields.get("outcome") == "adopted"
    assert st_sel.fields.get("consumed_by") == [fx["working_doc_id6"]]
    assert st_unsel.status == "reference"
    assert st_unsel.fields.get("outcome") == "informational"
    assert st_unsel.fields.get("consumed_by") == [fx["working_doc_id6"]]
    assert st_ass.status == "reference"
    assert st_ass.fields.get("outcome") == "adopted"
    assert st_ass.fields.get("consumed_by") == [fx["working_doc_id6"]]
    for rid in (alt_sel.id6, alt_unsel.id6, sel_ass.id6):
        rpath = synth_finalize.resolve_record_path(repo, rid)
        assert rpath is not None and rpath.is_file()

    spec_path = synth_finalize.resolve_record_path(repo, fx["working_doc_id6"])
    assert spec_path is not None
    spec_text = spec_path.read_text(encoding="utf-8")
    assert "### Alternative syntheses and selection" in spec_text
    assert (
        "selector dispatch (gem, agy/gemini38flashhigh, echoed, instruction-only)"
        in spec_text
    )
    assert sel_ass.id6 in spec_text
    assert alt_sel.id6 in spec_text
    assert alt_unsel.id6 in spec_text
    assert "unselected (candidate-level source for matrix only)" in spec_text


def test_finalize_multisyn_research_classification_and_maintainer_provenance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-03: research finalize promotes alternative syntheses with informational outcome and
    empty consumed_by, and renders maintainer selection mode in ## Synthesis provenance."""
    repo_r, fx_r = _clone_seeded_research_run(
        tmp_path, monkeypatch, name="msyn-res-fin", surviving_indices=(0, 1)
    )
    rrun_id = fx_r["run_id"]
    rrun_dir = fx_r["run_dir"]
    rcomp = fx_r["comp"]
    msyn_res_set_id = fx_r["set_id"]
    rrdoc = json.loads((rrun_dir / "run.json").read_text(encoding="utf-8"))

    ralt1 = synth_state.publish_research_record(
        repo_r,
        rrun_dir,
        set_id=msyn_res_set_id,
        kind="source-draft",
        slug="cache-research",
        summary="Selected research alternative",
        body=_valid_research_body("Opus Research Alt"),
        run_role="alternative-synthesis",
        run_kind="research",
        participant="opus",
        ace="opencode",
        model="opus55high",
        identity_class="confirmed",
        isolation="enforced",
        assurance="thorough",
        date_str="20261222",
        companion_dir=rcomp,
        target_status="active",
        run_id=rrun_id,
    )
    ralt2 = synth_state.publish_research_record(
        repo_r,
        rrun_dir,
        set_id=msyn_res_set_id,
        kind="source-draft",
        slug="cache-research",
        summary="Unselected research alternative",
        body=_valid_research_body("Sol Research Alt"),
        run_role="alternative-synthesis",
        run_kind="research",
        participant="sol",
        ace="opencode",
        model="gpt61solmedium",
        identity_class="confirmed",
        isolation="enforced",
        assurance="thorough",
        date_str="20261222",
        companion_dir=rcomp,
        target_status="active",
        run_id=rrun_id,
    )
    rrdoc["records"][ralt1.id6] = ralt1.to_dict()
    rrdoc["records"][ralt2.id6] = ralt2.to_dict()
    rrdoc["alternative_syntheses"] = {
        "opus": {
            "id6": ralt1.id6,
            "participant": "opus",
            "ace": "opencode",
            "model_token": "opus55high",
            "identity_class": "confirmed",
            "isolation": "enforced",
            "rejected": False,
            "failed": False,
        },
        "sol": {
            "id6": ralt2.id6,
            "participant": "sol",
            "ace": "opencode",
            "model_token": ralt2.model,
            "identity_class": "confirmed",
            "isolation": "enforced",
            "rejected": False,
            "failed": False,
        },
    }
    rrdoc["synthesis_selection"] = {
        "selected_id6": ralt1.id6,
        "selected_participant": "opus",
        "mode": "maintainer",
        "rationale": "Maintainer chose opus.",
    }
    synth_state.atomic_write_json(rrun_dir / "run.json", rrdoc)
    synth_state.atomic_write_json(rcomp / "run.json", rrdoc)

    fin_res = synth_finalize.run_finalize(repo_r, rrun_id, apply=True)
    assert fin_res.exit_code == 0, fin_res.message
    assert fin_res.state == "finalized-clean"
    rctx = artifact_meta.legacy_context(repo_r)
    for rid in (ralt1.id6, ralt2.id6):
        rst = artifact_meta.read(rid, project_context=rctx)
        assert rst.status == "reference"
        assert rst.fields.get("outcome") == "informational"
        assert not rst.fields.get("consumed_by")
    r_final_path = synth_finalize.resolve_record_path(repo_r, fx_r["working_doc_id6"])
    assert r_final_path is not None
    r_final_text = r_final_path.read_text(encoding="utf-8")
    assert "### Alternative syntheses and selection" in r_final_text
    assert "maintainer (aw synth decide)" in r_final_text


def test_finalize_multisyn_r64_distinct_models_not_inflated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-03: R-64 distinct-model count counts original candidates only and is never inflated
    by alternative syntheses carrying different models."""
    repo_m, fx_m = _clone_seeded_spec_variant(
        tmp_path, monkeypatch, "two_variants_one_model", name="msyn-r64-same"
    )
    mrdoc = json.loads((fx_m["run_dir"] / "run.json").read_text(encoding="utf-8"))
    # Even if alternative_syntheses carries two different model_ids, R-64 (b) counts candidates ONLY
    mrdoc["alternative_syntheses"] = {
        "opus1": {
            "id6": "81alt-aaa11",
            "participant": "opus1",
            "ace": "opencode",
            "model_token": "opus55high",
            "model_id": "anthropic/claude-opus-5-5",
            "identity_class": "confirmed",
            "isolation": "enforced",
            "rejected": False,
            "failed": False,
        },
        "sol_extra": {
            "id6": "82alt-bbb22",
            "participant": "sol_extra",
            "ace": "opencode",
            "model": "gpt61solmedium",
            "model_id": "openai/gpt-6.1-sol",
            "identity_class": "confirmed",
            "isolation": "enforced",
            "rejected": False,
            "failed": False,
        },
    }
    mrdoc["synthesis_selection"] = {
        "selected_id6": "81alt-aaa11",
        "selected_participant": "opus1",
        "mode": "maintainer",
        "rationale": "Maintainer choice.",
    }
    synth_state.atomic_write_json(fx_m["run_dir"] / "run.json", mrdoc)
    synth_state.atomic_write_json(fx_m["comp"] / "run.json", mrdoc)

    fin_same = synth_finalize.run_finalize(repo_m, fx_m["run_id"], apply=True)
    assert fin_same.exit_code == 0
    assert fin_same.state == "finalized-clean"
    assert fin_same.data["auto_advance"] == "not-multi-model"
    assert fin_same.data["r64"]["b_distinct_models"] is False
    assert len(fin_same.data["r64"]["distinct_model_ids"]) == 1


def test_redact_run_view_single_pass_parity_and_non_mutation(tmp_path: Path) -> None:
    """Behavioral regression test for single-pass redact_run_view parity and non-mutation."""
    repo = tmp_path / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    direct_child = repo / "README.md"
    direct_child.write_text("# Direct child\n", encoding="utf-8")
    nested_doc = repo / "docs" / "guide.md"
    nested_doc.parent.mkdir(parents=True, exist_ok=True)
    nested_doc.write_text("# Guide\n", encoding="utf-8")

    fake_home = "/" + "home" + "/alice/private/token.txt"
    ctx_sample: Dict[str, Any] = {
        "target_repo": str(repo),
        "effective_aw_home": str(tmp_path / "aw_home"),
        "logical_roots": {
            "records": str(repo / ".aw" / "records"),
            "state": str(repo / ".aw" / "state"),
        },
        "physical_classes": {
            "config_local": str(repo / ".aw" / "config" / "local.json"),
        },
        "permitted_commit_destinations": {
            "primary": str(repo),
            "empty_str": "",
            "unset": None,
            "private_only_map": {"user": "alice"},
        },
        "provenance": {
            "preset": {"level": "explicit", "detail": str(direct_child)},
            "role": {"level": "default", "detail": "builtin default"},
            "aw_home": {"level": "global", "detail": "from user config"},
        },
    }
    ctx_before = copy.deepcopy(ctx_sample)
    expected_ctx = project_context.redact_public_context(ctx_sample)
    actual_ctx = synth_state.redact_run_view(ctx_sample, repo_root=repo)
    assert actual_ctx == expected_ctx
    assert ctx_sample == ctx_before
    assert actual_ctx["provenance"]["preset"]["detail"] == "<REDACTED_LOCAL_PATH>"
    assert actual_ctx["provenance"]["role"]["detail"] == "builtin default"
    assert actual_ctx["provenance"]["aw_home"]["detail"] == "<REDACTED_LOCAL_PATH>"
    assert (
        actual_ctx["permitted_commit_destinations"]["private_only_map"]
        == "<REDACTED_LOCAL_PATH>"
    )
    assert actual_ctx["permitted_commit_destinations"]["empty_str"] == ""
    assert actual_ctx["permitted_commit_destinations"]["unset"] is None

    payload: Dict[str, Any] = {
        "run_id": "run-parity-01",
        "session_id": "secret-session-123",
        "hostname": "dev-workstation",
        "nested": {
            **copy.deepcopy(ctx_sample),
            "user": "alice",
            "raw_log_path": str(tmp_path / "raw.log"),
        },
        "paths": [
            str(nested_doc),
            nested_doc,
            str(tmp_path / "outside.txt"),
            f"embedded {fake_home} path",
        ],
    }
    payload_before = copy.deepcopy(payload)
    redacted = synth_state.redact_run_view(payload, repo_root=repo)
    assert payload == payload_before
    assert "session_id" not in redacted
    assert "hostname" not in redacted
    assert "user" not in redacted["nested"]
    assert "raw_log_path" not in redacted["nested"]
    assert redacted["nested"] == expected_ctx
    assert redacted["paths"] == [
        "docs/guide.md",
        "docs/guide.md",
        "<REDACTED_LOCAL_PATH>",
        "embedded <REDACTED_LOCAL_PATH> path",
    ]


def test_plan_transition_fast_path_and_unlogged_fallback_parity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Behavioral regression test for plan_transition O(1) log fast path and unlogged fallback."""
    repo, _commit = _init_repo(tmp_path, monkeypatch, name="plan-transition-parity")
    rroot = research_contract.resolve_research_root(repo)
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="ptfast", kind="research", state="running"
    )
    pub = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="ptfast",
        kind="source-draft",
        slug="parity-doc",
        summary="Log-backed research doc",
        body="# Log-backed doc\n\nBody.\n",
        run_role="candidate",
        run_kind="research",
        participant="opus",
        ace="opencode",
        model="opus55high",
        identity_class="confirmed",
        isolation="enforced",
        assurance="thorough",
        date_str="20261222",
        target_status="active",
        run_id=run_id,
    )
    # Seed a companion .data directory containing a Markdown file to confirm _all_docs pruning.
    comp_dir = research_contract.companion_dir_for(pub.path)
    comp_dir.mkdir(parents=True, exist_ok=True)
    (comp_dir / "20261222-ptfast-99-99zaz-bop99-companion.findings.md").write_text(
        "# Companion markdown\n", encoding="utf-8"
    )

    # Seed an unlogged legacy research document directly under research_root.
    legacy_id6 = "88bab-fok22"
    legacy_name = f"20261222-ptfast-02-{legacy_id6}-legacy-doc.findings.md"
    legacy_path = rroot / legacy_name
    legacy_path.write_text(
        "---\n"
        f"id: {legacy_id6}\n"
        "created: 20261222\n"
        "set: ptfast\n"
        "order: 02\n"
        "topic: [parity]\n"
        "model: ''\n"
        "kind: findings\n"
        "status: active\n"
        "outcome: none-yet\n"
        "summary: Legacy unlogged doc\n"
        "consumed-by: []\n"
        "---\n\n# Legacy\n",
        encoding="utf-8",
    )

    # Verify with a relative research_root so Move.old_path preserves the relative prefix.
    monkeypatch.chdir(repo)
    rel_rroot = Path(".aw/records/research")

    mv_fast, err_fast = research_archive.plan_transition(
        rel_rroot, pub.id6, "reference"
    )
    assert err_fast is None and mv_fast is not None
    assert mv_fast.id6 == pub.id6
    assert mv_fast.new_status == "reference"
    assert (
        mv_fast.old_path.relative_to(rel_rroot).as_posix()
        == pub.path.relative_to(rroot).as_posix()
    )
    assert mv_fast.new_path == rel_rroot / "reference" / "202612" / pub.path.name

    # Removing the metadata log forces fallback via _all_docs; with valid legacy frontmatter
    # it must produce an identical Move target.
    log_path = repo / ".aw" / "records" / "meta" / f"{pub.id6}.jsonl"
    assert log_path.is_file()
    pub.path.write_text(
        "---\n"
        f"id: {pub.id6}\n"
        "created: 20261222\n"
        "set: ptfast\n"
        "order: 01\n"
        "topic: [parity]\n"
        "model: opus55high\n"
        "kind: source-draft\n"
        "status: active\n"
        "outcome: none-yet\n"
        "summary: Log-backed research doc\n"
        "consumed-by: []\n"
        "---\n\n# Log-backed doc\n",
        encoding="utf-8",
    )
    log_path.unlink()
    mv_fallback, err_fallback = research_archive.plan_transition(
        rel_rroot, pub.id6, "reference"
    )
    assert err_fallback is None and mv_fallback == mv_fast

    mv_legacy, err_legacy = research_archive.plan_transition(
        rel_rroot, legacy_id6, "reference"
    )
    assert err_legacy is None and mv_legacy is not None
    assert mv_legacy.id6 == legacy_id6
    assert mv_legacy.old_path.relative_to(rel_rroot).as_posix() == legacy_name
    assert mv_legacy.new_path == rel_rroot / "reference" / "202612" / legacy_name

    # Companion .data/*.md must never be returned by _all_docs.
    found_ids = {
        parsed.id6 for _p, parsed, _fm in research_archive._all_docs(rel_rroot)
    }
    assert found_ids == {pub.id6, legacy_id6}


def test_apply_moves_log_backed_and_unlogged_legacy_parity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Behavioral regression test for apply_moves O(1) log replay and unlogged frontmatter fallback."""
    repo, _commit = _init_repo(tmp_path, monkeypatch, name="apply-moves-parity")
    rroot = research_contract.resolve_research_root(repo)
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="ampar", kind="research", state="running"
    )
    pub = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="ampar",
        kind="source-draft",
        slug="logged-doc",
        summary="Log-backed research doc for apply_moves",
        body="# Logged doc\n\nBody.\n",
        run_role="candidate",
        run_kind="research",
        participant="opus",
        ace="opencode",
        model="opus55high",
        identity_class="confirmed",
        isolation="enforced",
        assurance="thorough",
        date_str="20261222",
        target_status="active",
        run_id=run_id,
    )

    logged_dst = rroot / "reference" / "202612" / pub.path.name
    touched = research_archive.apply_moves(
        repo,
        rroot,
        [
            research_archive.Move(
                id6=pub.id6,
                old_path=pub.path,
                new_path=logged_dst,
                new_status="reference",
                new_outcome="adopted",
                new_consumed_by=("79xen-quc97",),
            )
        ],
    )
    assert not pub.path.exists() and logged_dst.is_file()
    assert any(t.endswith(pub.path.name) for t in touched)

    meta_ctx = artifact_meta.legacy_context(repo)
    meta_records = Path(meta_ctx.logical_roots["records"])
    scan_repo = artifact_meta._scan_repo_root(meta_ctx, meta_records)

    st_logged = artifact_meta.read(pub.id6, project_context=meta_ctx)
    assert st_logged.status == "reference"
    assert st_logged.fields.get("outcome") == "adopted"
    assert st_logged.fields.get("consumed_by") == ["79xen-quc97"]
    assert st_logged.path is not None
    assert (
        artifact_meta.source_path(st_logged.path, meta_records, scan_repo).resolve()
        == logged_dst.resolve()
    )

    log_lines = (
        (meta_records / "meta" / f"{pub.id6}.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    transitions = [
        json.loads(line)
        for line in log_lines
        if line.strip() and json.loads(line).get("op") == "transition"
    ]
    assert any(
        ev.get("from") == "active" and ev.get("to") == "reference" for ev in transitions
    )

    # Unlogged legacy research doc: apply_moves falls back to artifact_meta.read_text to read
    # front-matter status ('todo'), passes from='todo' + outcome + consumed_by to artifact_meta.append,
    # and fails closed with no-metadata-log leaving the source file untouched on disk.
    legacy_id6 = "87cac-fok33"
    legacy_name = f"20261222-ampar-02-{legacy_id6}-legacy-doc.findings.md"
    legacy_path = rroot / legacy_name
    legacy_path.write_text(
        "---\n"
        f"id: {legacy_id6}\n"
        "created: 20261222\n"
        "set: ampar\n"
        "order: 02\n"
        "topic: [parity]\n"
        "model: ''\n"
        "kind: findings\n"
        "status: todo\n"
        "outcome: none-yet\n"
        "summary: Legacy unlogged doc for apply_moves\n"
        "consumed-by: []\n"
        "---\n\n# Legacy doc\n",
        encoding="utf-8",
    )
    assert not (meta_records / "meta" / f"{legacy_id6}.jsonl").exists()
    legacy_dst = rroot / "archive" / "202612" / legacy_name

    captured_calls: List[Tuple[str, List[Dict[str, Any]]]] = []
    orig_append = artifact_meta.append

    def _spy_append(id6_arg: str, events_arg: List[Dict[str, Any]], **kwargs: Any):
        captured_calls.append((id6_arg, copy.deepcopy(events_arg)))
        return orig_append(id6_arg, events_arg, **kwargs)

    monkeypatch.setattr(artifact_meta, "append", _spy_append)
    with pytest.raises(ValueError, match="has no metadata log"):
        research_archive.apply_moves(
            repo,
            rroot,
            [
                research_archive.Move(
                    id6=legacy_id6,
                    old_path=legacy_path,
                    new_path=legacy_dst,
                    new_status="archive",
                    new_outcome="informational",
                    new_consumed_by=("42tus-fij77",),
                )
            ],
        )
    assert legacy_path.is_file() and not legacy_dst.exists()
    assert len(captured_calls) == 1
    assert captured_calls[0][0] == legacy_id6
    assert captured_calls[0][1][0]["op"] == "transition"
    assert captured_calls[0][1][0]["from"] == "todo"
    assert captured_calls[0][1][0]["to"] == "archive"
    assert captured_calls[0][1][1] == {
        "op": "set",
        "fields": {"outcome": "informational", "consumed_by": ["42tus-fij77"]},
    }


def test_resolve_one_research_and_set_outcome_priority_preview_apply_parity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Behavioral regression test for _resolve_one_research fast path/fallback and run_set_outcome/run_set_priority."""
    repo, _commit = _init_repo(tmp_path, monkeypatch, name="resolve-and-set-parity")
    rroot = research_contract.resolve_research_root(repo)
    run_id, run_dir = synth_state.create_run_dir(
        repo, set_id="respar", kind="research", state="running"
    )
    pub = synth_state.publish_research_record(
        repo,
        run_dir,
        set_id="respar",
        kind="source-draft",
        slug="logged-target",
        summary="Log-backed target doc",
        body="# Logged target\n\nBody.\n",
        run_role="candidate",
        run_kind="research",
        participant="opus",
        ace="opencode",
        model="opus55high",
        identity_class="confirmed",
        isolation="enforced",
        assurance="thorough",
        date_str="20261222",
        target_status="active",
        run_id=run_id,
    )

    legacy_id6 = "86dad-fok44"
    legacy_name = f"20261222-respar-02-{legacy_id6}-legacy-target.findings.md"
    legacy_path = rroot / legacy_name
    legacy_path.write_text(
        "---\n"
        f"id: {legacy_id6}\n"
        "created: 20261222\n"
        "set: respar\n"
        "order: 02\n"
        "topic: [parity]\n"
        "model: ''\n"
        "kind: findings\n"
        "status: active\n"
        "outcome: none-yet\n"
        "summary: Legacy unlogged target doc\n"
        "consumed-by: []\n"
        "---\n\n# Legacy target\n",
        encoding="utf-8",
    )

    # 1. _resolve_one_research resolves log-backed (including relative research_root) and unlogged legacy id6s.
    monkeypatch.chdir(repo)
    rel_rroot = Path(".aw/records/research")

    resolved_rel, err_rel = research_archive._resolve_one_research(
        repo, rel_rroot, pub.id6, verb="set-outcome"
    )
    assert err_rel is None and resolved_rel is not None
    assert not resolved_rel.is_absolute()
    assert (
        resolved_rel.relative_to(rel_rroot).as_posix()
        == pub.path.relative_to(rroot).as_posix()
    )
    assert resolved_rel.resolve() == pub.path.resolve()

    resolved_abs, err_abs = research_archive._resolve_one_research(
        repo, rroot, pub.id6, verb="set-outcome"
    )
    assert err_abs is None and resolved_abs is not None
    assert resolved_abs.resolve() == pub.path.resolve()

    resolved_legacy, err_legacy = research_archive._resolve_one_research(
        repo, rel_rroot, legacy_id6, verb="set-outcome"
    )
    assert err_legacy is None and resolved_legacy is not None
    assert resolved_legacy.resolve() == legacy_path.resolve()

    missing_res, err_missing = research_archive._resolve_one_research(
        repo, rel_rroot, "99zzz-zzz99", verb="set-outcome"
    )
    assert missing_res is None and err_missing is not None

    # 2. Invalid inputs return identical exit code 2 and error diagnostics across preview and apply.
    before_invalid = _tree_digest(repo / ".aw" / "records")
    rc_bad_out_prev = research_cmd.run_set_outcome(
        argparse.Namespace(
            dir=str(repo),
            id=pub.id6,
            to="not-a-valid-outcome",
            consumed_by=None,
            apply=False,
        )
    )
    err_out_prev = capsys.readouterr().out
    rc_bad_out_app = research_cmd.run_set_outcome(
        argparse.Namespace(
            dir=str(repo),
            id=pub.id6,
            to="not-a-valid-outcome",
            consumed_by=None,
            apply=True,
        )
    )
    err_out_app = capsys.readouterr().out
    assert rc_bad_out_prev == 2 and rc_bad_out_app == 2
    assert err_out_prev == err_out_app and "outcome must be one of" in err_out_app

    rc_empty_prev = research_cmd.run_set_outcome(
        argparse.Namespace(
            dir=str(repo), id=pub.id6, to=None, consumed_by=None, apply=False
        )
    )
    err_empty_prev = capsys.readouterr().out
    rc_empty_app = research_cmd.run_set_outcome(
        argparse.Namespace(
            dir=str(repo), id=pub.id6, to=None, consumed_by=None, apply=True
        )
    )
    err_empty_app = capsys.readouterr().out
    assert rc_empty_prev == 2 and rc_empty_app == 2
    assert err_empty_prev == err_empty_app and "nothing to set" in err_empty_app

    rc_bad_prio_prev = research_cmd.run_set_priority(
        argparse.Namespace(dir=str(repo), id=pub.id6, to="urgent", apply=False)
    )
    err_prio_prev = capsys.readouterr().out
    rc_bad_prio_app = research_cmd.run_set_priority(
        argparse.Namespace(dir=str(repo), id=pub.id6, to="urgent", apply=True)
    )
    err_prio_app = capsys.readouterr().out
    assert rc_bad_prio_prev == 2 and rc_bad_prio_app == 2
    assert err_prio_prev == err_prio_app and "priority must be one of" in err_prio_app
    assert _tree_digest(repo / ".aw" / "records") == before_invalid

    # 3. Preview mode leaves disk untouched; apply mode persists outcome, consumed_by, and priority.
    before_preview = _tree_digest(repo / ".aw" / "records")
    rc_prev_out = research_cmd.run_set_outcome(
        argparse.Namespace(
            dir=str(repo),
            id=pub.id6,
            to="adopted",
            consumed_by="79xen-quc97",
            apply=False,
        )
    )
    out_prev = capsys.readouterr().out
    assert rc_prev_out == 0
    assert "--- would update" in out_prev and "outcome=adopted" in out_prev

    rc_prev_prio = research_cmd.run_set_priority(
        argparse.Namespace(dir=str(repo), id=pub.id6, to="high", apply=False)
    )
    prio_prev = capsys.readouterr().out
    assert rc_prev_prio == 0
    assert "--- would update" in prio_prev and "priority=high" in prio_prev
    assert _tree_digest(repo / ".aw" / "records") == before_preview

    rc_app_out = research_cmd.run_set_outcome(
        argparse.Namespace(
            dir=str(repo),
            id=pub.id6,
            to="adopted",
            consumed_by="79xen-quc97",
            apply=True,
        )
    )
    out_app = capsys.readouterr().out
    assert rc_app_out == 0 and out_app.startswith("updated ")

    rc_app_prio = research_cmd.run_set_priority(
        argparse.Namespace(dir=str(repo), id=pub.id6, to="high", apply=True)
    )
    prio_app = capsys.readouterr().out
    assert rc_app_prio == 0 and prio_app.startswith("updated ")

    meta_ctx = artifact_meta.legacy_context(repo)
    st = artifact_meta.read(pub.id6, project_context=meta_ctx)
    assert st.fields.get("outcome") == "adopted"
    assert st.fields.get("consumed_by") == ["79xen-quc97"]
    assert st.fields.get("priority") == "high"

    # Clearing priority and consumed_by under --apply persists cleanly as well.
    rc_clr_prio = research_cmd.run_set_priority(
        argparse.Namespace(dir=str(repo), id=pub.id6, to="-", apply=True)
    )
    assert rc_clr_prio == 0
    capsys.readouterr()
    rc_clr_cons = research_cmd.run_set_outcome(
        argparse.Namespace(
            dir=str(repo), id=pub.id6, to=None, consumed_by="-", apply=True
        )
    )
    assert rc_clr_cons == 0
    capsys.readouterr()
    st_cleared = artifact_meta.read(pub.id6, project_context=meta_ctx)
    assert st_cleared.fields.get("priority") is None
    assert st_cleared.fields.get("consumed_by") == []

    # Unlogged legacy doc returns identical no-metadata-log error in both preview and apply modes.
    rc_leg_out_prev = research_cmd.run_set_outcome(
        argparse.Namespace(
            dir=str(repo),
            id=legacy_id6,
            to="informational",
            consumed_by="42tus-fij77",
            apply=False,
        )
    )
    leg_out_prev = capsys.readouterr().out
    rc_leg_out_app = research_cmd.run_set_outcome(
        argparse.Namespace(
            dir=str(repo),
            id=legacy_id6,
            to="informational",
            consumed_by="42tus-fij77",
            apply=True,
        )
    )
    leg_out_app = capsys.readouterr().out
    assert rc_leg_out_prev == 2 and rc_leg_out_app == 2
    assert leg_out_prev == leg_out_app and "has no metadata log" in leg_out_app

    rc_leg_prio_prev = research_cmd.run_set_priority(
        argparse.Namespace(dir=str(repo), id=legacy_id6, to="medium", apply=False)
    )
    leg_prio_prev = capsys.readouterr().out
    rc_leg_prio_app = research_cmd.run_set_priority(
        argparse.Namespace(dir=str(repo), id=legacy_id6, to="medium", apply=True)
    )
    leg_prio_app = capsys.readouterr().out
    assert rc_leg_prio_prev == 2 and rc_leg_prio_app == 2
    assert leg_prio_prev == leg_prio_app and "has no metadata log" in leg_prio_app
