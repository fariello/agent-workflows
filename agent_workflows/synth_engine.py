"""Foreground stage-machine engine and operational workflows for ``aw synth``.

Implements specification ``37jip-mej96`` execution orchestration, stage gates,
recovery, imports, cancellation, status, findings, listing, and pruning:

- Preview (``run_preview``) and foreground execution (``run_start``) for both
  ``spec`` and ``research`` stage graphs (R-02, R-03, R-04, R-04a, R-05, R-40,
  R-49, R-60, R-61, R-85, R-95, R-97, R-120..R-122);
- Stage gates (``--gates each``), ``run_accept`` (loop, gate, and ``--edit``
  adoption at ``artifact-modified``), ``run_reject`` (candidate regeneration and
  synthesis redo caps), and ``run_decide`` (conflicts and ``unknown-outcome``
  recovery/abandonment);
- ``run_import_candidates`` (R-06), ``run_import_returns`` (R-06a),
  ``run_resume`` (R-86, Table 6.4 11-reason ``WAITING_REASONS`` table),
  ``run_cancel`` (R-07, R-63a receipt guard, cross-terminal signaling),
  lock-free redacted ``run_status``, ``run_findings``, ``run_list``, and
  path-contained ``run_prune``.

Finalization under ``--finalize`` is wired through an injectable ``finalize_fn``
seam defaulting to a lazy import of ``agent_workflows.synth_finalize.run_finalize``
so this module has no top-level dependency on ``synth_finalize``.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import datetime
import io
import json
import re
import shlex
import shutil
import signal
from dataclasses import dataclass, field
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    FrozenSet,
    List,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
    Union,
)

from agent_workflows import agent_schema as _agent_schema
from agent_workflows import artifact_meta as _artifact_meta
from agent_workflows import artifact_naming as _artifact_naming
from agent_workflows import leak_sanitizer as _leak_sanitizer
from agent_workflows import production_checks as _production_checks
from agent_workflows import project_context as _project_context
from agent_workflows import research_contract as _research_contract
from agent_workflows import review_findings as _review_findings
from agent_workflows import runner_profiles as _runner_profiles
from agent_workflows import runner_shared as _runner_shared
from agent_workflows import selectors as _selectors
from agent_workflows import specs as _specs
from agent_workflows import synth_budget as _synth_budget
from agent_workflows import synth_config as _synth_config
from agent_workflows import synth_dispatch as _synth_dispatch
from agent_workflows import synth_freeze as _synth_freeze
from agent_workflows import synth_loops as _synth_loops
from agent_workflows import synth_outcome as _synth_outcome
from agent_workflows import synth_research as _synth_research
from agent_workflows import synth_state as _synth_state
from agent_workflows import synth_synthesis as _synth_synthesis
from agent_workflows import synth_templates as _synth_templates
from agent_workflows import work_cmd as _work_cmd

# ==================================================================================================
# Constants & types
# ==================================================================================================

DEFAULT_PRUNE_OLDER_THAN_DAYS = 30
MAX_CANDIDATE_REGENERATIONS = 1  # R-76: at most 1 regeneration per participant
MAX_SYNTHESIS_REJECTIONS = (
    2  # R-44: at most 2 synthesis redos; 3rd -> stage-rejected-cap
)

IMPORT_FROM_STAGES: FrozenSet[str] = frozenset(("refine", "synthesize"))
INCUMBENT_MODES: FrozenSet[str] = frozenset(("hidden", "visible"))
PARTITION_MODES: FrozenSet[str] = frozenset(("same", "split"))

_SOFT_LIMITATION_LOOP_OUTCOMES: FrozenSet[str] = frozenset(
    ("capped-open", "capped-unverified", "oscillating", "failed", "skipped")
)

_INPUT_DIGEST_RE = re.compile(r'"input_digest"\s*:\s*"(sha256:[0-9a-f]{64})"')
_CONFLICT_ID_RE = re.compile(r"\AX-[1-9][0-9]*\Z", re.ASCII)

ProgressFn = Callable[[Dict[str, Any]], None]
FinalizeFn = Callable[..., Any]


# ==================================================================================================
# Error & Result models
# ==================================================================================================


class SynthEngineError(_synth_config.SynthConfigError):
    """Structured error raised by synth_engine operations (always exit code 1 or 2)."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        exit_code: int = 2,
        detail: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(code, message, exit_code=exit_code, detail=detail)


@dataclass
class EngineResult:
    """Uniform structured result returned by every ``synth_engine`` operation."""

    cmd: str
    exit_code: int
    outcome: str  # preview | ok | findings | partial | error | cannot-run
    state: Optional[str]
    applied: bool
    verified: bool
    complete: bool
    run_id: Optional[str] = None
    set_id: Optional[str] = None
    reason: Optional[str] = None
    next: str = ""
    next_actions: Tuple[str, ...] = ()
    warnings: Tuple[str, ...] = ()
    message: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    plan: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "cmd": self.cmd,
            "exit": self.exit_code,
            "outcome": self.outcome,
            "state": self.state,
            "applied": self.applied,
            "verified": self.verified,
            "complete": self.complete,
            "run": self.run_id,
            "set_id": self.set_id,
            "reason": self.reason,
            "message": self.message,
            "warnings": list(self.warnings),
            "next": self.next,
            "next_actions": list(self.next_actions),
            "data": copy.deepcopy(self.data),
        }
        if self.plan is not None:
            out["plan"] = copy.deepcopy(self.plan)
        return out


# ==================================================================================================
# Centralized WAITING_REASONS table (Table 6.4, AC-81, F-01; consumed by synth_finalize & synth_cli)
# ==================================================================================================


@dataclass(frozen=True)
class WaitingReasonSpec:
    """Normative specification for one ``waiting-for-human`` reason (37jip-mej96 Section 6.4)."""

    reason: str
    hard_block_rule: str  # "always" | "never" | "when-no-candidate" | "when-no-working-doc" | "when-no-earlier-working-revision"
    refusal_code: str
    required_resume_flag: Optional[
        str
    ]  # "continue_reduced" | "defer_decisions" | "retry_stage" | None
    can_continue_in_same_run: bool
    summary: str


WAITING_REASONS: Dict[str, WaitingReasonSpec] = {
    "reduced-participation": WaitingReasonSpec(
        reason="reduced-participation",
        hard_block_rule="when-no-candidate",
        refusal_code="reduced-participation-unconfirmed",
        required_resume_flag="continue_reduced",
        can_continue_in_same_run=True,
        summary="One or more participants failed generation; confirm with --continue-reduced.",
    ),
    "decision-needed": WaitingReasonSpec(
        reason="decision-needed",
        hard_block_rule="never",
        refusal_code="decisions-pending",
        required_resume_flag="defer_decisions",
        can_continue_in_same_run=True,
        summary="Open needs: maintainer conflicts require decide or --defer-decisions.",
    ),
    "stage-gate": WaitingReasonSpec(
        reason="stage-gate",
        hard_block_rule="never",
        refusal_code="stage-gate-pending",
        required_resume_flag=None,
        can_continue_in_same_run=True,
        summary="Accept each gated document with --by-human --message before resuming.",
    ),
    "unknown-outcome": WaitingReasonSpec(
        reason="unknown-outcome",
        hard_block_rule="always",
        refusal_code="unknown-outcome-unresolved",
        required_resume_flag=None,
        can_continue_in_same_run=True,
        summary="Resolve each unknown-outcome dispatch with decide --recover-result or --abandon-attempt --by-human.",
    ),
    "artifact-modified": WaitingReasonSpec(
        reason="artifact-modified",
        hard_block_rule="always",
        refusal_code="artifact-modified-unresolved",
        required_resume_flag=None,
        can_continue_in_same_run=True,
        summary="Adopt the hand edit with accept <id6> --edit --by-human or restore the file before resuming.",
    ),
    "leak-detected": WaitingReasonSpec(
        reason="leak-detected",
        hard_block_rule="always",
        refusal_code="retry-stage-required",
        required_resume_flag="retry_stage",
        can_continue_in_same_run=True,
        summary="Quarantined output failed leak scan; resume with --retry-stage to rerun cleanly.",
    ),
    "identity-mismatch": WaitingReasonSpec(
        reason="identity-mismatch",
        hard_block_rule="always",
        refusal_code="retry-stage-required",
        required_resume_flag="retry_stage",
        can_continue_in_same_run=True,
        summary="Observed host identity did not match requested launch; fix host config then resume with --retry-stage.",
    ),
    "catalog-missing": WaitingReasonSpec(
        reason="catalog-missing",
        hard_block_rule="never",
        refusal_code="retry-stage-required",
        required_resume_flag="retry_stage",
        can_continue_in_same_run=True,
        summary="Frozen model id disappeared from host catalog; restore catalog entry then resume with --retry-stage.",
    ),
    "stage-failed": WaitingReasonSpec(
        reason="stage-failed",
        hard_block_rule="when-no-earlier-working-revision",
        refusal_code="retry-stage-required",
        required_resume_flag="retry_stage",
        can_continue_in_same_run=True,
        summary="Stage exhausted retries; resume with --retry-stage to grant one new retry budget.",
    ),
    "context-overflow": WaitingReasonSpec(
        reason="context-overflow",
        hard_block_rule="when-no-working-doc",
        refusal_code="use-from-run",
        required_resume_flag=None,
        can_continue_in_same_run=False,
        summary="Stage input exceeds every permitted participant budget; start a new run with --from-run --reuse refine.",
    ),
    "stage-rejected-cap": WaitingReasonSpec(
        reason="stage-rejected-cap",
        hard_block_rule="never",
        refusal_code="use-from-run",
        required_resume_flag=None,
        can_continue_in_same_run=False,
        summary="Rejection retry limit reached; start a new run with --from-run.",
    ),
    "synthesis-selection-needed": WaitingReasonSpec(
        reason="synthesis-selection-needed",
        hard_block_rule="when-no-working-doc",
        refusal_code="selection-pending",
        required_resume_flag=None,
        can_continue_in_same_run=True,
        summary="Multiple alternative syntheses await selection via aw synth decide <run> selection --choose <alt-id6|label> --message <text> --by-human.",
    ),
}


def is_waiting_reason_hard_block(
    reason: Optional[str],
    *,
    has_candidates: bool = True,
    has_working_doc: bool = True,
    has_earlier_working_revision: bool = True,
) -> bool:
    """Return True when ``reason`` is a finalize hard block under 37jip-mej96 Section 6.4."""
    if not reason:
        return False
    spec = WAITING_REASONS.get(reason)
    if spec is None:
        return True
    rule = spec.hard_block_rule
    if rule == "always":
        return True
    if rule == "never":
        return False
    if rule == "when-no-candidate":
        return not has_candidates
    if rule == "when-no-working-doc":
        return not has_working_doc
    if rule == "when-no-earlier-working-revision":
        return not has_earlier_working_revision
    return True


def _pending_alternatives_for_actions(
    run_doc: Mapping[str, Any],
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Extract active pending alternative syntheses and optional selector recommendation from run_doc."""
    raw_alts = run_doc.get("alternative_syntheses")
    pending: List[Dict[str, Any]] = []
    if isinstance(raw_alts, Mapping):
        for lbl, info in raw_alts.items():
            if not isinstance(info, Mapping):
                continue
            if info.get("rejected") or info.get("failed"):
                continue
            aid = info.get("id6")
            if isinstance(aid, str) and aid.strip():
                pending.append(
                    {
                        "id6": aid.strip(),
                        "participant": str(info.get("participant") or lbl),
                    }
                )
    elif isinstance(raw_alts, Sequence) and not isinstance(raw_alts, (str, bytes)):
        for info in raw_alts:
            if not isinstance(info, Mapping):
                continue
            if info.get("rejected") or info.get("failed"):
                continue
            aid = info.get("id6")
            if isinstance(aid, str) and aid.strip():
                pending.append(
                    {
                        "id6": aid.strip(),
                        "participant": str(info.get("participant") or ""),
                    }
                )
    sel = run_doc.get("synthesis_selection")
    rec: Optional[str] = None
    if isinstance(sel, Mapping):
        raw_rec = sel.get("recommendation") or sel.get("recommendation_blind_label")
        if isinstance(raw_rec, str) and raw_rec.strip():
            rec = raw_rec.strip()
    return pending, rec


def build_next_actions(
    run_id: str,
    *,
    state: str,
    waiting_reason: Optional[str] = None,
    kind: str = "spec",
    brief_path: str = "<brief>",
    working_doc_id6: Optional[str] = None,
    open_conflicts: Sequence[str] = (),
    pending_gate_docs: Sequence[str] = (),
    pending_alternatives: Sequence[Any] = (),
    selector_recommendation: Optional[str] = None,
    unknown_dispatches: Sequence[str] = (),
    modified_docs: Sequence[str] = (),
    has_candidates: bool = True,
    has_working_doc: bool = False,
    has_earlier_working_revision: bool = False,
    auto_advance: Optional[str] = None,
) -> Tuple[str, Tuple[str, ...]]:
    """Compute canonical ``(next, next_actions)`` for any run state and waiting reason (R-103, AC-81)."""
    actions: List[str] = []
    cancel_cmd = f"aw synth cancel {run_id} --reason <text> --apply"
    finalize_cmd = f"aw synth finalize {run_id} --apply"
    from_run_refine = (
        f"aw synth {kind} {brief_path} --from-run {run_id} --reuse refine --apply"
    )
    from_run_none = (
        f"aw synth {kind} {brief_path} --from-run {run_id} --reuse none --apply"
    )

    if state == "prepared":
        actions.append(f"aw synth resume {run_id} --apply")
        actions.append(f"aw synth import {run_id} --returns <manifest.json> --apply")
        actions.append(cancel_cmd)
    elif state == "running":
        actions.append(f"aw synth status {run_id}")
        actions.append(cancel_cmd)
    elif state == "interrupted":
        actions.append(f"aw synth resume {run_id} --apply")
        actions.append(cancel_cmd)
    elif state == "capped":
        actions.append(f"aw synth findings {run_id} --open")
        if has_working_doc:
            actions.append(finalize_cmd)
        actions.append(from_run_refine)
        actions.append(cancel_cmd)
    elif state == "ready-to-finalize":
        actions.append(finalize_cmd)
        if working_doc_id6:
            actions.append(
                f"aw synth accept {run_id} {working_doc_id6} --by-human --message <text>"
            )
        actions.append(cancel_cmd)
    elif state == "waiting-for-human":
        if waiting_reason == "reduced-participation":
            if has_candidates:
                actions.append(f"aw synth resume {run_id} --continue-reduced --apply")
                if has_working_doc:
                    actions.append(finalize_cmd)
            else:
                actions.append(from_run_none)
            actions.append(cancel_cmd)
        elif waiting_reason == "decision-needed":
            if open_conflicts:
                for cid in open_conflicts:
                    actions.append(
                        f"aw synth decide {run_id} {cid} --choose <option> --message <text> --by-human"
                    )
            else:
                actions.append(
                    f"aw synth decide {run_id} <conflict-id> --choose <option> --message <text> --by-human"
                )
            actions.append(f"aw synth resume {run_id} --defer-decisions --apply")
            if has_working_doc:
                actions.append(finalize_cmd)
            actions.append(cancel_cmd)
        elif waiting_reason == "stage-gate":
            if pending_gate_docs:
                for doc_id in pending_gate_docs:
                    actions.append(
                        f"aw synth accept {run_id} {doc_id} --by-human --message <text>"
                    )
                for doc_id in pending_gate_docs:
                    actions.append(
                        f"aw synth reject {run_id} {doc_id} --reason <text> --apply"
                    )
            else:
                actions.append(
                    f"aw synth accept {run_id} <doc-id6> --by-human --message <text>"
                )
            actions.append(f"aw synth resume {run_id} --apply")
            actions.append(cancel_cmd)
        elif waiting_reason == "unknown-outcome":
            dids = list(unknown_dispatches) or ["<did>"]
            for did in dids:
                actions.append(
                    f"aw synth decide {run_id} {did} --recover-result <file> --apply"
                )
                actions.append(
                    f"aw synth decide {run_id} {did} --abandon-attempt --reason <text> --by-human --apply"
                )
            actions.append(cancel_cmd)
        elif waiting_reason == "artifact-modified":
            docs = list(modified_docs) or ["<doc-id6>"]
            for doc_id in docs:
                actions.append(f"aw synth accept {run_id} {doc_id} --edit --by-human")
            actions.append(f"aw synth resume {run_id} --apply")
            actions.append(cancel_cmd)
        elif waiting_reason in (
            "leak-detected",
            "identity-mismatch",
            "catalog-missing",
            "stage-failed",
        ):
            actions.append(f"aw synth resume {run_id} --retry-stage --apply")
            if waiting_reason == "catalog-missing" and has_working_doc:
                actions.append(finalize_cmd)
            if (
                waiting_reason == "stage-failed"
                and has_working_doc
                and has_earlier_working_revision
            ):
                actions.append(finalize_cmd)
            actions.append(cancel_cmd)
        elif waiting_reason == "context-overflow":
            actions.append(from_run_refine)
            if has_working_doc:
                actions.append(finalize_cmd)
            actions.append(cancel_cmd)
        elif waiting_reason == "stage-rejected-cap":
            actions.append(from_run_refine)
            if has_working_doc:
                actions.append(finalize_cmd)
            actions.append(cancel_cmd)
        elif waiting_reason == "synthesis-selection-needed":
            if selector_recommendation:
                actions.append(
                    f"aw synth decide {run_id} selection --choose recommendation --message <text> --by-human"
                )
            if pending_alternatives:
                for alt in pending_alternatives:
                    if isinstance(alt, Mapping):
                        alt_id = str(
                            alt.get("id6") or alt.get("participant") or ""
                        ).strip()
                    else:
                        alt_id = str(alt or "").strip()
                    if alt_id:
                        actions.append(
                            f"aw synth decide {run_id} selection --choose {alt_id} --message <text> --by-human"
                        )
            elif not selector_recommendation:
                actions.append(
                    f"aw synth decide {run_id} selection --choose <alt-id6|label> --message <text> --by-human"
                )
            actions.append(f"aw synth resume {run_id} --apply")
            if has_working_doc:
                actions.append(finalize_cmd)
            actions.append(cancel_cmd)
        else:
            actions.append(f"aw synth status {run_id}")
            actions.append(cancel_cmd)
    elif state == "finalized-clean":
        if kind == "spec" and working_doc_id6:
            if auto_advance in ("multi-model", "limitations"):
                actions.append(f"/aw-spec-review {working_doc_id6}")
            else:
                actions.append(f"aw specs set to-review {working_doc_id6}")
        elif working_doc_id6:
            actions.append(f"aw show {working_doc_id6}")
        else:
            actions.append(f"aw synth status {run_id}")
    elif state == "finalized-with-limitations":
        if kind == "spec":
            actions.append(
                f"aw synth finalize {run_id} --accept-limitations <text> --by-human --apply"
            )
            if working_doc_id6:
                actions.append(f"aw specs set to-review {working_doc_id6}")
        else:
            actions.append(f"aw synth findings {run_id} --open")
    elif state == "failed":
        actions.append(from_run_none)
        actions.append(cancel_cmd)
    elif state in ("cancelled", "superseded"):
        actions.append(from_run_none)
        actions.append("aw synth list")
    else:
        actions.append(f"aw synth status {run_id}")

    deduped = tuple(dict.fromkeys(actions))
    return (deduped[0] if deduped else f"aw synth status {run_id}", deduped)


# ==================================================================================================
# Internal helpers: state, companion resolution, redaction, commits, selectors
# ==================================================================================================


def _redact_payload(repo_root: Path, payload: Any) -> Any:
    """Redact host/user/path strings via project_context.redact_public_context and agent_schema (R-88)."""
    if isinstance(payload, dict):
        redacted_ctx = _project_context.redact_public_context(payload)
        cleaned = _synth_state.redact_run_view(redacted_ctx, repo_root=repo_root)
        return _agent_schema.redact_home_paths(cleaned)
    if isinstance(payload, list):
        return [_redact_payload(repo_root, v) for v in payload]
    if isinstance(payload, tuple):
        return [_redact_payload(repo_root, v) for v in payload]
    if isinstance(payload, Path):
        rel = _synth_state.repo_relative_posix(payload, repo_root)
        return _agent_schema.redact_home_paths(rel)
    if isinstance(payload, str):
        return _agent_schema.redact_home_paths(payload)
    return payload


def _emit_progress(
    progress_fn: Optional[ProgressFn],
    *,
    run_id: str,
    stage: str,
    event: str,
    doc: Optional[str] = None,
    participant: Optional[str] = None,
    detail: Optional[Dict[str, Any]] = None,
) -> None:
    if progress_fn is None:
        return
    payload: Dict[str, Any] = {
        "run": run_id,
        "stage": stage,
        "doc": doc,
        "participant": participant,
        "event": event,
    }
    if detail:
        payload["detail"] = dict(detail)
    with contextlib.suppress(Exception):
        progress_fn(payload)


def _load_run_doc(run_dir: Path, repo_root: Path) -> Dict[str, Any]:
    """Load run.json from run_dir (falling back to companion directory if needed)."""
    p = Path(run_dir) / _synth_state.RUN_FILENAME
    if p.is_file():
        return dict(json.loads(p.read_text(encoding="utf-8")))
    state_p = Path(run_dir) / _synth_state.STATE_FILENAME
    if state_p.is_file():
        st = json.loads(state_p.read_text(encoding="utf-8"))
        bpath = st.get("brief_path")
        if isinstance(bpath, str) and bpath:
            bp = Path(bpath)
            if not bp.is_absolute():
                bp = Path(repo_root) / bp
            comp_run = (
                _research_contract.companion_dir_for(bp) / _synth_state.RUN_FILENAME
            )
            if comp_run.is_file():
                return dict(json.loads(comp_run.read_text(encoding="utf-8")))
    raise SynthEngineError(
        "corrupt-run-state",
        f"cannot locate run.json for run {Path(run_dir).name}",
        exit_code=2,
    )


def _resolve_companion_dir(
    run_doc: Mapping[str, Any], repo_root: Path
) -> Optional[Path]:
    """Resolve the brief companion directory dynamically (surviving brief promotion)."""
    brief = run_doc.get("brief")
    if isinstance(brief, Mapping):
        bpath = brief.get("path")
        if isinstance(bpath, str) and bpath:
            bp = Path(bpath)
            if not bp.is_absolute():
                bp = Path(repo_root) / bp
            comp = _research_contract.companion_dir_for(bp)
            if comp.is_dir():
                return comp
        bid6 = brief.get("id6")
        if isinstance(bid6, str) and bid6:
            rroot = _research_contract.resolve_research_root(repo_root)
            if rroot.is_dir():
                for cand in sorted(rroot.rglob(f"*{bid6}*.md")):
                    if _research_contract.companion_owner_stem(cand, rroot) is not None:
                        continue
                    c = _research_contract.companion_dir_for(cand)
                    if c.is_dir():
                        return c
    return None


def _save_run_doc(
    run_dir: Path,
    run_doc: Mapping[str, Any],
    *,
    repo_root: Path,
    companion_dir: Optional[Path] = None,
) -> None:
    """Persist run.json atomically to <run_dir> and mirror to brief companion <C>."""
    _synth_state.atomic_write_json(
        Path(run_dir) / _synth_state.RUN_FILENAME, dict(run_doc)
    )
    comp = companion_dir or _resolve_companion_dir(run_doc, repo_root)
    if comp is not None and comp.is_dir():
        _synth_state.mirror_companion_provenance(
            run_dir,
            comp,
            repo_root=repo_root,
            run_doc=run_doc,
        )


def _check_receipt_exists(
    run_dir: Path, run_doc: Mapping[str, Any], repo_root: Path
) -> bool:
    """Return True if either <run_dir>/receipt.json or <C>/receipt.json exists (R-63a)."""
    if (Path(run_dir) / "receipt.json").is_file():
        return True
    comp = _resolve_companion_dir(run_doc, repo_root)
    if comp is not None and (comp / "receipt.json").is_file():
        return True
    return False


def _record_state_transition(
    run_dir: Path,
    run_doc: Dict[str, Any],
    new_state: str,
    *,
    repo_root: Path,
    companion_dir: Optional[Path] = None,
    reason: Optional[str] = None,
    extra_event: Optional[Mapping[str, Any]] = None,
    extra_state: Optional[Mapping[str, Any]] = None,
) -> None:
    """Atomically record a state transition in events.jsonl, state.json, and run.json."""
    run_id = str(run_doc.get("run_id") or Path(run_dir).name)
    ev_data: Dict[str, Any] = {"to": new_state, "state": new_state}
    if reason is not None:
        ev_data["reason"] = reason
    if extra_event:
        ev_data.update(dict(extra_event))
    _synth_state.append_event(
        run_dir,
        "state-changed",
        ev_data,
        run_id=run_id,
        companion_dir=companion_dir,
        repo_root=repo_root,
    )
    _synth_state.update_run_state_status(
        run_dir,
        new_state,
        reason=reason,
        extra=extra_state,
    )
    run_doc["state"] = new_state
    if new_state == "waiting-for-human":
        run_doc["waiting_reason"] = reason
    elif new_state in ("capped", "cancelled", "interrupted"):
        run_doc["waiting_reason"] = None
        if reason is not None:
            run_doc["stop_reason"] = reason
    else:
        run_doc["waiting_reason"] = None
    _save_run_doc(run_dir, run_doc, repo_root=repo_root, companion_dir=companion_dir)


def _replay_effective_state(
    run_dir: Path, *, fail_closed_state: bool = True
) -> Tuple[_synth_state.ReplayedRunState, List[Dict[str, Any]]]:
    """Replay events.jsonl and also reconcile any ``run-state-changed`` events from loop/synthesis modules."""
    replayed = _synth_state.replay_run_state(
        run_dir, fail_closed_state=fail_closed_state
    )
    events_path = Path(run_dir) / _synth_state.EVENTS_FILENAME
    valid, raw_events, _err = _synth_state.verify_event_log(events_path)
    if not replayed.valid or not valid:
        return replayed, []

    # Overlay any state transitions emitted as ``run-state-changed`` by synth_loops/synth_synthesis
    eff_state = replayed.state
    eff_reason = replayed.waiting_reason
    for rec in raw_events:
        ev = rec.get("event")
        d = rec.get("data") if isinstance(rec.get("data"), dict) else {}
        if ev in ("state-changed", "run-state-changed"):
            nst = d.get("to") or d.get("state")
            if isinstance(nst, str) and nst in _synth_state.ALL_RUN_STATES:
                eff_state = nst
                eff_reason = (
                    str(d.get("reason"))
                    if nst == "waiting-for-human" and d.get("reason")
                    else None
                )
        elif ev == "leak-detected":
            eff_state = "waiting-for-human"
            eff_reason = "leak-detected"
        elif ev == "run-superseded":
            eff_state = "superseded"
            eff_reason = None
        elif ev == "run-cancelled":
            eff_state = "cancelled"
            eff_reason = None
        elif ev == "run-finalized":
            fst = d.get("state")
            if fst in ("finalized-clean", "finalized-with-limitations"):
                eff_state = str(fst)
                eff_reason = None

    if eff_state != replayed.state or eff_reason != replayed.waiting_reason:
        replayed = _synth_state.ReplayedRunState(
            run_id=replayed.run_id,
            state=eff_state,
            valid=replayed.valid,
            error=replayed.error,
            waiting_reason=eff_reason,
            set_id=replayed.set_id,
            kind=replayed.kind,
            brief_id6=replayed.brief_id6,
            brief_path=replayed.brief_path,
            working_doc_id6=replayed.working_doc_id6,
            working_doc_type=replayed.working_doc_type,
            matrix_id6=replayed.matrix_id6,
            superseded_by=replayed.superseded_by,
            cancel_reason=replayed.cancel_reason,
            records=replayed.records,
            dispatches=replayed.dispatches,
            decisions=replayed.decisions,
            leaks=replayed.leaks,
            event_count=replayed.event_count,
            last_seq=replayed.last_seq,
            last_hash=replayed.last_hash,
        )
    return replayed, raw_events


def _collect_stage_commit_paths(
    repo_root: Path,
    *,
    record_ids: Sequence[str],
    companion_dir: Optional[Path],
) -> List[str]:
    """Collect strictly the tracked record paths, metadata logs, and brief companion files for --commit."""
    repo = Path(repo_root)
    meta_ctx = _artifact_meta.legacy_context(repo)
    records_root = Path(meta_ctx.logical_roots["records"])
    paths: List[str] = []

    for rid in record_ids:
        with contextlib.suppress(Exception):
            st = _artifact_meta.read(rid, project_context=meta_ctx)
            if st.path:
                rec_path = records_root / st.path
                if rec_path.is_file():
                    paths.append(_synth_state.repo_relative_posix(rec_path, repo))
        meta_path = repo / ".aw" / "records" / "meta" / f"{rid}.jsonl"
        if meta_path.is_file():
            paths.append(_synth_state.repo_relative_posix(meta_path, repo))

    if companion_dir is not None and companion_dir.is_dir():
        for child in sorted(companion_dir.rglob("*")):
            if child.is_file():
                rel = _synth_state.repo_relative_posix(child, repo)
                if not rel.startswith(".."):
                    paths.append(rel)

    return list(dict.fromkeys(paths))


def _commit_stage_if_enabled(
    repo_root: Path,
    *,
    commit_enabled: bool,
    set_id: str,
    stage: str,
    record_ids: Sequence[str],
    companion_dir: Optional[Path],
) -> Optional[str]:
    """Commit strictly the stage's published records, metadata logs, and brief companion via work_cmd.run_commit."""
    if not commit_enabled:
        return None
    commit_paths = _collect_stage_commit_paths(
        repo_root, record_ids=record_ids, companion_dir=companion_dir
    )
    if not commit_paths:
        return None
    c_args = argparse.Namespace(
        no_plan=True,
        message=f"synth({set_id}): publish {stage} stage outputs",
        path_argv=["--", *commit_paths],
        dir=str(repo_root),
        commit=True,
        no_commit=False,
        trailers=[],
    )
    buf_out = io.StringIO()
    buf_err = io.StringIO()
    with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
        rc = _work_cmd.run_commit(c_args)
    if rc != 0:
        return f"commit-stage-{stage}-failed(exit={rc})"
    return None


def _resolve_from_spec(
    repo_root: Path,
    selector: str,
    *,
    kind: str,
) -> Dict[str, Any]:
    """Resolve --from-spec <selector> strictly to one existing spec without mutating it (R-05)."""
    if kind == "research":
        raise SynthEngineError(
            "from-spec-not-allowed",
            "--from-spec is only valid for 'aw synth spec' runs, not research runs",
            exit_code=2,
        )
    res = _selectors.resolve(Path(repo_root), "specs", selector)
    if not res.is_match:
        raise SynthEngineError(
            "from-spec-unresolved",
            f"--from-spec selector {selector!r} did not match any spec record",
            exit_code=2,
            detail={"selector": selector},
        )
    if res.is_ambiguous:
        rel_matches = [
            _synth_state.repo_relative_posix(p, repo_root) for p in res.paths
        ]
        raise SynthEngineError(
            "from-spec-ambiguous",
            f"--from-spec selector {selector!r} matched multiple specs: {', '.join(rel_matches)}",
            exit_code=2,
            detail={"selector": selector, "matches": rel_matches},
        )
    spec_path = res.paths[0]
    raw_bytes = spec_path.read_bytes()
    raw_text = raw_bytes.decode("utf-8")
    body = _synth_synthesis.strip_yaml_frontmatter(raw_text)
    meta_ctx = _artifact_meta.legacy_context(Path(repo_root))
    id6 = _extract_id6_from_record_path(spec_path, raw_text)
    if id6 is None:
        raise SynthEngineError(
            "from-spec-unresolved",
            f"cannot determine id6 for incumbent spec {spec_path.name}",
            exit_code=2,
        )
    with contextlib.suppress(Exception):
        _artifact_meta.read(id6, project_context=meta_ctx)
    return {
        "id6": id6,
        "path": _synth_state.repo_relative_posix(spec_path, repo_root),
        "abs_path": spec_path,
        "sha256": _synth_state.sha256_bytes(raw_bytes),
        "body": body,
        "raw_text": raw_text,
    }


def _extract_id6_from_record_path(path: Path, raw_text: str) -> Optional[str]:
    """Extract id6 from YAML front-matter mirror or clustered filename."""
    m_fm = re.search(r"^id:\s*([a-z0-9-]+)\s*$", raw_text, flags=re.MULTILINE)
    if m_fm:
        return m_fm.group(1).strip()
    m_name = _artifact_naming.parse_clustered_prefix(path.name)
    if m_name is not None:
        return m_name.group("id6")
    return None


def _resolve_research_from(
    repo_root: Path,
    selector: str,
    *,
    kind: str,
) -> Dict[str, Any]:
    """Resolve --research-from <run|id6> to a finalized research report (37jip-mej96 Sections 3.2 & 3.5)."""
    if kind == "research":
        raise SynthEngineError(
            "research-from-not-allowed",
            "--research-from is only valid for 'aw synth spec' runs, not research runs",
            exit_code=2,
        )
    raw = (selector or "").strip()
    if not raw:
        raise SynthEngineError(
            "research-from-unresolved",
            "--research-from requires a finalized research run selector or findings id6",
            exit_code=2,
        )

    repo = Path(repo_root)
    meta_ctx = _artifact_meta.legacy_context(repo)
    records_root = Path(meta_ctx.logical_roots["records"])

    # 1. Try resolving as a synth research run
    try:
        run_entry = _synth_state.resolve_run_selector(repo, raw, mutating=False)
    except _synth_state.SynthStateError as exc:
        if exc.code == "run-ambiguous":
            raise SynthEngineError(
                "research-from-ambiguous",
                f"--research-from {raw!r} matched multiple synth runs: {exc.message}",
                exit_code=2,
                detail=exc.detail,
            ) from exc
        run_entry = None

    if run_entry is not None:
        if run_entry.kind != "research":
            raise SynthEngineError(
                "research-from-not-research",
                f"--research-from run {run_entry.run_id} has kind {run_entry.kind!r}, expected 'research'",
                exit_code=2,
            )
        if run_entry.state not in ("finalized-clean", "finalized-with-limitations"):
            raise SynthEngineError(
                "research-from-not-finalized",
                f"--research-from run {run_entry.run_id} is in state {run_entry.state!r}; "
                "finalize the research run before using it as a source",
                exit_code=2,
            )
        rdoc = _load_run_doc(run_entry.run_dir, repo)
        findings_id6 = rdoc.get("working_doc_id6")
        if not findings_id6:
            replayed, _ = _replay_effective_state(
                run_entry.run_dir, fail_closed_state=False
            )
            findings_id6 = replayed.working_doc_id6
        if not findings_id6:
            raise SynthEngineError(
                "research-from-unresolved",
                f"finalized research run {run_entry.run_id} has no recorded findings record",
                exit_code=2,
            )
        st = _artifact_meta.read(str(findings_id6), project_context=meta_ctx)
        if not st.path:
            raise SynthEngineError(
                "research-from-unresolved",
                f"findings record {findings_id6} has no recorded path",
                exit_code=2,
            )
        fpath = records_root / st.path
        if not fpath.is_file():
            raise SynthEngineError(
                "research-from-unresolved",
                f"findings file for {findings_id6} does not exist on disk",
                exit_code=2,
            )
        raw_bytes = fpath.read_bytes()
        return {
            "source_ref": run_entry.run_id,
            "run_id": run_entry.run_id,
            "id6": str(findings_id6),
            "path": _synth_state.repo_relative_posix(fpath, repo),
            "abs_path": fpath,
            "sha256": _synth_state.sha256_bytes(raw_bytes),
            "body": _synth_synthesis.strip_yaml_frontmatter(raw_bytes.decode("utf-8")),
        }

    # 2. Try resolving as a finalized research 'findings' record
    res = _selectors.resolve(repo, "research", raw)
    if not res.is_match:
        raise SynthEngineError(
            "research-from-unresolved",
            f"--research-from {raw!r} did not match any finalized research run or findings record",
            exit_code=2,
            detail={"selector": raw},
        )
    if res.is_ambiguous:
        rel_matches = [_synth_state.repo_relative_posix(p, repo) for p in res.paths]
        raise SynthEngineError(
            "research-from-ambiguous",
            f"--research-from {raw!r} matched multiple research records: {', '.join(rel_matches)}",
            exit_code=2,
            detail={"selector": raw, "matches": rel_matches},
        )
    fpath = res.paths[0]
    raw_bytes = fpath.read_bytes()
    raw_text = raw_bytes.decode("utf-8")
    rid = _extract_id6_from_record_path(fpath, raw_text)
    if rid is None:
        raise SynthEngineError(
            "research-from-unresolved",
            f"cannot determine id6 for research record {fpath.name}",
            exit_code=2,
        )
    st = _artifact_meta.read(rid, project_context=meta_ctx)
    if st.fields.get("research_kind") != "findings":
        raise SynthEngineError(
            "research-from-not-findings",
            f"--research-from record {rid} has kind {st.fields.get('research_kind')!r}, expected 'findings'",
            exit_code=2,
        )
    if st.status != "reference":
        raise SynthEngineError(
            "research-from-not-finalized",
            f"--research-from findings record {rid} has status {st.status!r}, expected 'reference'",
            exit_code=2,
        )
    return {
        "source_ref": rid,
        "run_id": None,
        "id6": rid,
        "path": _synth_state.repo_relative_posix(fpath, repo),
        "abs_path": fpath,
        "sha256": _synth_state.sha256_bytes(raw_bytes),
        "body": _synth_synthesis.strip_yaml_frontmatter(raw_text),
    }


def _validate_identity_spec(
    identity_str: Optional[str], *, repo_root: Path
) -> Tuple[Optional[str], Optional[str], str, bool]:
    """Validate optional ``@<ace>/<token>`` or ``@<token>`` identity string (R-06, R-06a).

    Returns ``(ace, model_token, identity_class, identity_supplied)``.
    """
    if identity_str is None:
        return None, None, "unknown", False

    cleaned = identity_str.strip()
    if cleaned.startswith("@"):
        cleaned = cleaned[1:]
    if not cleaned:
        raise SynthEngineError(
            "invalid-identity",
            "empty identity after '@' (expected @<ace>/<token> or @<token>)",
            exit_code=2,
        )

    ace: Optional[str] = None
    token: str
    if "/" in cleaned:
        parts = cleaned.split("/")
        if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
            raise SynthEngineError(
                "invalid-identity",
                f"invalid identity {identity_str!r}: expected @<ace>/<token> or @<token>",
                exit_code=2,
            )
        ace = parts[0].strip().lower()
        token = parts[1].strip()
        if ace not in _artifact_naming.ACES:
            raise SynthEngineError(
                "invalid-ace",
                f"ACE {ace!r} is not in closed list {list(_artifact_naming.ACES)}",
                exit_code=2,
                detail={"ace": ace, "allowed": list(_artifact_naming.ACES)},
            )
    else:
        token = cleaned

    if token == "reconciliation" or token.lower() in _artifact_naming.ACES:
        raise SynthEngineError(
            "token-unknown",
            f"model token {token!r} is reserved and cannot be used for a single-author candidate",
            exit_code=2,
            detail={"token": token},
        )
    norm = _research_contract.normalize_model(token, repo_root=repo_root)
    if not norm.ok or not norm.recognized or not norm.value:
        raise SynthEngineError(
            "token-unknown",
            f"model token {token!r} is not recognized by the model vocabulary; "
            f"run 'aw research add-model {token} --apply' first",
            exit_code=2,
            detail={"token": token},
        )
    return ace, norm.value, "unobservable", True


def _parse_candidate_spec(raw: str, *, repo_root: Path) -> Dict[str, Any]:
    """Parse ``<label>=<file>[@<ace>/<token>|@<token>]`` splitting at first '=' and last '@' (R-06)."""
    if not isinstance(raw, str) or "=" not in raw:
        raise SynthEngineError(
            "invalid-candidate",
            f"--candidate {raw!r} must use '<label>=<file>[@<ace>/<token>|@<token>]'",
            exit_code=2,
        )
    label_raw, rhs = raw.split("=", 1)
    label = _synth_config.validate_participant_label(label_raw.strip())
    rhs = rhs.strip()
    if not rhs:
        raise SynthEngineError(
            "invalid-candidate",
            f"--candidate {raw!r} is missing a file path after '='",
            exit_code=2,
        )

    file_part = rhs
    identity_part: Optional[str] = None
    if "@" in rhs:
        cand_file, cand_ident = rhs.rsplit("@", 1)
        if cand_file:
            file_part = cand_file
            identity_part = f"@{cand_ident}"

    ace, token, identity_class, identity_supplied = _validate_identity_spec(
        identity_part, repo_root=repo_root
    )
    fpath = Path(file_part)
    if not fpath.is_file():
        raise SynthEngineError(
            "candidate-file-missing",
            f"candidate file for {label!r} does not exist: {file_part}",
            exit_code=2,
            detail={"label": label},
        )
    try:
        text = (
            fpath.read_bytes().decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        )
    except (OSError, UnicodeDecodeError) as exc:
        raise SynthEngineError(
            "candidate-file-unreadable",
            f"candidate file for {label!r} must be readable UTF-8: {exc}",
            exit_code=2,
            detail={"label": label},
        ) from exc

    return {
        "label": label,
        "path": fpath,
        "text": text,
        "ace": ace,
        "model": token,
        "identity_class": identity_class,
        "identity_supplied": identity_supplied,
    }


def format_explicit_start_command(
    *,
    kind: str,
    brief_arg: str,
    set_id: str,
    slug: str,
    resolved_config: Mapping[str, Any],
    budgets: Optional[Mapping[str, Mapping[str, Any]]] = None,
    as_of: Optional[str] = None,
    partition: Optional[str] = None,
    from_spec: Optional[str] = None,
    incumbent: str = "hidden",
    research_from: Optional[str] = None,
    source_commit: Optional[str] = None,
    source_scopes: Sequence[str] = (),
    max_seconds: Optional[int] = None,
    apply_flag: bool = True,
) -> str:
    """Render the explicit, reproducible start command equivalent to a frozen run (R-09, R-121, AC-59, AC-102)."""
    parts: List[str] = ["aw", "synth", kind, brief_arg]
    parts.extend(["--set", set_id, "--slug", slug])
    mode = str(resolved_config.get("mode") or "thorough")
    parts.extend(["--mode", mode])

    participants = resolved_config.get("participants") or []
    for p in participants:
        if not isinstance(p, Mapping):
            continue
        lbl = str(p.get("label") or "")
        prof = str(p.get("profile") or "")
        tok = str(p.get("model_token") or p.get("model") or "")
        if lbl and prof and tok:
            parts.extend(["--with", f"{lbl}={prof}:{tok}"])

    synthesizers_list = [
        str(s).strip()
        for s in (resolved_config.get("synthesizers") or ())
        if str(s).strip()
    ]
    if synthesizers_list:
        parts.extend(["--synthesizers", ",".join(synthesizers_list)])
        sel_mode = str(resolved_config.get("selection_mode") or "auto").strip().lower()
        if sel_mode != "auto":
            parts.extend(["--selection-mode", sel_mode])

    roles = resolved_config.get("roles")
    if isinstance(roles, Mapping):
        for role_keys, cli_name in (
            (("synthesize",), "synthesize"),
            (("select",), "select"),
            (("synth-refine", "synth_refine"), "synth-refine"),
            (("verify",), "verify"),
            (("explicit_refine_role", "refine"), "refine"),
        ):
            val = next((roles.get(k) for k in role_keys if roles.get(k)), None)
            if isinstance(val, str) and val:
                parts.extend(["--role", f"{cli_name}={val}"])

    eff_budgets = budgets or {}
    for p in participants:
        if not isinstance(p, Mapping):
            continue
        lbl = str(p.get("label") or "")
        b = eff_budgets.get(lbl) or p.get("budget") or {}
        if isinstance(b, Mapping):
            for bkey in (
                "task_size",
                "max_input_tokens",
                "max_output_tokens",
                "reserve_fraction",
            ):
                if bkey in b and b[bkey] is not None:
                    parts.extend(["--budget", f"{lbl}:{bkey}={b[bkey]}"])

    parts.extend(["--refine-cap", str(resolved_config.get("refine_cap", 3))])
    parts.extend(
        ["--synth-refine-cap", str(resolved_config.get("synth_refine_cap", 3))]
    )
    parts.extend(["--max-dispatches", str(resolved_config.get("max_dispatches", 40))])
    parts.extend(["--retry-budget", str(resolved_config.get("retry_budget", 2))])
    parts.extend(["--concurrency", str(resolved_config.get("concurrency", 1))])

    review = resolved_config.get("review")
    if isinstance(review, str) and review in ("self", "cross"):
        parts.extend(["--review", review])

    gates = str(resolved_config.get("gates") or "exceptions")
    parts.extend(["--gates", gates])

    parts.append(
        "--allow-reduced"
        if resolved_config.get("allow_reduced")
        else "--no-allow-reduced"
    )
    parts.append("--commit" if resolved_config.get("commit") else "--no-commit")

    for u in resolved_config.get("allow_uncataloged") or ():
        parts.extend(["--allow-uncataloged", str(u)])

    if kind == "research":
        if as_of:
            parts.extend(["--as-of", as_of])
        if partition:
            parts.extend(["--partition", partition])
    else:
        if from_spec:
            parts.extend(["--from-spec", from_spec, "--incumbent", incumbent])
        if research_from:
            parts.extend(["--research-from", research_from])

    if source_commit:
        parts.extend(["--source-commit", source_commit])
    for sc in source_scopes:
        parts.extend(["--source-scope", str(sc)])
    if max_seconds is not None:
        parts.extend(["--max-seconds", str(max_seconds)])
    if apply_flag:
        parts.append("--apply")

    return " ".join(shlex.quote(p) for p in parts)


def _participant_handles_from_frozen(
    resolved_config: Mapping[str, Any],
    budgets_map: Mapping[str, Mapping[str, Any]],
) -> List[_synth_loops.ParticipantHandle]:
    """Reconstruct ``ParticipantHandle`` instances strictly from frozen ``run.json`` config."""
    handles: List[_synth_loops.ParticipantHandle] = []
    for raw_p in resolved_config.get("participants") or []:
        if not isinstance(raw_p, Mapping):
            continue
        label = str(raw_p.get("label") or "")
        raw_launch = raw_p.get("launch")
        launch: Mapping[str, Any] = (
            raw_launch if isinstance(raw_launch, Mapping) else {}
        )
        cap = (
            raw_p.get("capability")
            if isinstance(raw_p.get("capability"), Mapping)
            else {}
        )
        runner = str(
            launch.get("runner") or raw_p.get("runner") or cap.get("runner") or "oc"
        )
        ace = str(
            cap.get("ace")
            or raw_p.get("ace")
            or ("opencode" if runner == "oc" else "agy")
        )
        model_id = str(
            launch.get("model") or raw_p.get("model_id") or cap.get("model_id") or ""
        )
        model_token = str(
            raw_p.get("model_token")
            or raw_p.get("model")
            or cap.get("model_token")
            or ""
        )
        isolation = str(
            cap.get("isolation")
            or raw_p.get("isolation")
            or _synth_dispatch.isolation_label_for_runner(runner)
        )
        raw_variant = (
            launch["variant"]
            if "variant" in launch and launch["variant"] is not None
            else raw_p.get("variant")
        )
        raw_agent = (
            launch["agent"]
            if "agent" in launch and launch["agent"] is not None
            else raw_p.get("agent")
        )
        braw = budgets_map.get(label) or raw_p.get("budget") or {}
        budget_obj: Optional[_synth_budget.ParticipantBudget] = None
        if isinstance(braw, Mapping) and braw:
            budget_obj = _synth_budget.ParticipantBudget(
                label=label,
                max_input_tokens=int(
                    braw.get(
                        "max_input_tokens", _synth_budget.FALLBACK_MAX_INPUT_TOKENS
                    )
                ),
                max_output_tokens=int(
                    braw.get(
                        "max_output_tokens", _synth_budget.FALLBACK_MAX_OUTPUT_TOKENS
                    )
                ),
                reserve_fraction=float(
                    braw.get("reserve_fraction", _synth_budget.DEFAULT_RESERVE_FRACTION)
                ),
                task_size=str(braw.get("task_size", _synth_budget.DEFAULT_TASK_SIZE)),
                sources=dict(braw.get("sources") or {}),
            )
        handles.append(
            _synth_loops.ParticipantHandle(
                label=label,
                runner=runner,
                model_id=model_id,
                model_token=model_token,
                ace=ace,
                profile=str(raw_p.get("profile") or ""),
                variant=str(raw_variant) if raw_variant is not None else None,
                agent=str(raw_agent) if raw_agent is not None else None,
                budget=budget_obj,
                isolation=isolation,
            )
        )
    return handles


def _read_record_current_body(
    repo_root: Path,
    id6: str,
    companion_dir: Optional[Path],
) -> Optional[str]:
    """Read the current on-disk body of a published record (or its companion live body)."""
    repo = Path(repo_root)
    meta_ctx = _artifact_meta.legacy_context(repo)
    try:
        st = _artifact_meta.read(id6, project_context=meta_ctx)
    except Exception:
        return None
    if not st.path:
        return None
    records_root = Path(meta_ctx.logical_roots["records"])
    rpath = records_root / st.path
    if not rpath.is_file():
        return None
    research_kind = st.fields.get("research_kind")
    is_deferred = (
        st.type == "research"
        and research_kind in _synth_state.DEFERRED_BODY_RESEARCH_KINDS
        and st.status in _research_contract.HOT_STATUSES
    )
    if is_deferred and companion_dir is not None:
        live_name = (
            "matrix.md" if research_kind == "reconciliation-report" else "working.md"
        )
        live_p = Path(companion_dir) / live_name
        if live_p.is_file():
            return live_p.read_text(encoding="utf-8")
    raw = rpath.read_text(encoding="utf-8")
    return _synth_synthesis.strip_yaml_frontmatter(raw)


def _check_published_digests(
    repo_root: Path,
    run_doc: Mapping[str, Any],
    doc_ids: Sequence[str],
    *,
    companion_dir: Optional[Path],
) -> List[Dict[str, Any]]:
    """Verify every listed record's current on-disk body matches its recorded SHA-256 (R-87)."""
    modified: List[Dict[str, Any]] = []
    recs = run_doc.get("records") if isinstance(run_doc.get("records"), Mapping) else {}
    for rid in doc_ids:
        rinfo = recs.get(rid)
        if not isinstance(rinfo, Mapping):
            continue
        expected_sha = rinfo.get("body_sha256")
        if not isinstance(expected_sha, str) or not expected_sha:
            continue
        cur_body = _read_record_current_body(repo_root, rid, companion_dir)
        if cur_body is None:
            modified.append(
                {
                    "id6": rid,
                    "expected_sha256": expected_sha,
                    "actual_sha256": None,
                    "reason": "missing-on-disk",
                }
            )
            continue
        actual_sha = _synth_state.sha256_text(cur_body)
        if actual_sha != expected_sha:
            modified.append(
                {
                    "id6": rid,
                    "expected_sha256": expected_sha,
                    "actual_sha256": actual_sha,
                    "reason": "digest-mismatch",
                }
            )
    return modified


def _make_spec_deterministic_check(
    repo_root: Path,
    *,
    spec_id6: str,
    obligation_ids: Sequence[str],
) -> _synth_loops.DeterministicCheckFn:
    """Build the R-34 (c) / R-63 deterministic check callback for a working spec document."""
    repo = Path(repo_root)
    meta_ctx = _artifact_meta.legacy_context(repo)

    def _check(
        doc_text: str, coverage: Optional[Mapping[str, Any]]
    ) -> Sequence[Mapping[str, Any]]:
        defects: List[Dict[str, Any]] = []
        placeholders = _synth_loops.scan_placeholder_text(doc_text)
        if placeholders:
            defects.append(
                {
                    "id": f"det-{len(defects) + 1}",
                    "severity": "high",
                    "class": "completeness",
                    "affects": ["placeholder-text"],
                    "evidence": f"Working spec contains placeholder text: {', '.join(placeholders[:5])}",
                    "remedy": "Replace all placeholder markers (TODO, TBD, <fill) with concrete text.",
                    "disposition": "open",
                }
            )
        if obligation_ids and coverage is not None:
            missing_obs = _synth_loops.check_obligation_coverage_map(
                coverage, obligation_ids
            )
            if missing_obs:
                defects.append(
                    {
                        "id": f"det-{len(defects) + 1}",
                        "severity": "high",
                        "class": "completeness",
                        "affects": list(missing_obs),
                        "evidence": f"Working spec coverage omits obligations: {', '.join(missing_obs)}",
                        "remedy": "Cover every brief obligation in the working spec and coverage map.",
                        "disposition": "open",
                    }
                )
        req_ids, _ac_ids = _production_checks.parse_spec_requirement_ids(doc_text)
        if not req_ids:
            defects.append(
                {
                    "id": f"det-{len(defects) + 1}",
                    "severity": "high",
                    "class": "contract",
                    "affects": ["requirements"],
                    "evidence": "Working spec declares zero R-* requirement identifiers.",
                    "remedy": "Add at least one R-* requirement identifier to the specification.",
                    "disposition": "open",
                }
            )
        leaks = _synth_state.scan_text_for_leaks(repo, doc_text, f"spec:{spec_id6}")
        if leaks:
            defects.append(
                {
                    "id": f"det-{len(defects) + 1}",
                    "severity": "blocker",
                    "class": "security",
                    "affects": ["leak-detected"],
                    "evidence": f"Leak sanitizer reported {len(leaks)} fail-level finding(s).",
                    "remedy": "Remove all machine-local paths, secrets, and identifying data.",
                    "disposition": "open",
                }
            )
        # Run aw specs check against the tracked working spec path when available
        with contextlib.suppress(Exception):
            st = _artifact_meta.read(spec_id6, project_context=meta_ctx)
            if st.path:
                records_root = Path(meta_ctx.logical_roots["records"])
                spec_file = records_root / st.path
                if spec_file.is_file():
                    ns = argparse.Namespace(
                        dir=str(repo),
                        path=str(spec_file),
                        agent=False,
                        json=False,
                        fields=None,
                        verbose=False,
                        no_color=True,
                        color=None,
                        interactive=False,
                    )
                    buf_out = io.StringIO()
                    buf_err = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf_out),
                        contextlib.redirect_stderr(buf_err),
                    ):
                        rc = _specs.run_check(ns)
                    if rc != 0:
                        msg = (buf_err.getvalue() or buf_out.getvalue()).strip()
                        defects.append(
                            {
                                "id": f"det-{len(defects) + 1}",
                                "severity": "high",
                                "class": "contract",
                                "affects": ["aw-specs-check"],
                                "evidence": f"aw specs check failed (exit {rc}): {msg[:240]}",
                                "remedy": "Fix specification structural defects reported by aw specs check.",
                                "disposition": "open",
                            }
                        )
        return defects

    return _check


def _make_research_deterministic_check(
    *,
    companion_dir: Path,
    frozen_obligations: Sequence[Any],
    investigated_questions: Mapping[str, Sequence[str]],
    citation_verdicts_ref: Dict[str, str],
    candidate_max_confidence: Mapping[str, str],
    last_checked_snapshot: Optional[Mapping[str, Any]],
) -> _synth_loops.DeterministicCheckFn:
    """Build the R-34 (c) deterministic check callback for research working documents (R-114d..f, R-115, R-117a)."""

    def _check(
        doc_text: str, coverage: Optional[Mapping[str, Any]]
    ) -> Sequence[Mapping[str, Any]]:
        defects: List[Dict[str, Any]] = []
        placeholders = _synth_loops.scan_placeholder_text(doc_text)
        if placeholders:
            defects.append(
                {
                    "id": f"det-{len(defects) + 1}",
                    "severity": "high",
                    "class": "completeness",
                    "affects": ["placeholder-text"],
                    "evidence": f"Research report contains placeholder text: {', '.join(placeholders[:5])}",
                    "remedy": "Replace all placeholder markers with concrete findings.",
                    "disposition": "open",
                }
            )
        claims_ledger = _synth_research.load_claims_ledger(companion_dir)
        if claims_ledger is not None:
            res = _synth_research.check_research_working_deterministic(
                doc_text,
                claims_ledger,
                frozen_obligations=frozen_obligations,
                investigated_questions=investigated_questions,
                citation_verdicts=citation_verdicts_ref,
                candidate_max_confidence=candidate_max_confidence,
                last_checked_snapshot=last_checked_snapshot,
            )
            cap_res = res["cap_result"]
            _synth_research.write_claims_ledger(companion_dir, cap_res.claims_ledger)
            for d in res["defects"]:
                defects.append(
                    {
                        "id": f"det-{len(defects) + 1}",
                        "severity": "high",
                        "class": "completeness",
                        "affects": [
                            str(d.get("subject") or d.get("code") or "research")
                        ],
                        "evidence": str(d.get("message") or d.get("code")),
                        "remedy": "Fix the research report structure or evidence requirement.",
                        "disposition": "open",
                    }
                )
        return defects

    return _check


class _EngineRunGuard:
    """Scoped SIGINT/SIGTERM handler and cross-terminal cancel-request poller (R-07, R-08, R-85)."""

    def __init__(
        self,
        run_dir: Path,
        *,
        install_signals: bool = True,
    ) -> None:
        self.run_dir = Path(run_dir)
        self._install_signals = install_signals
        self.interrupt_controller = _synth_dispatch.InterruptController(
            install_signal=False
        )
        self.cancel_requested: bool = False
        self.cancel_reason: Optional[str] = None
        self.sigint_received: bool = False
        self.sigterm_received: bool = False
        self._prev_sigint: Any = None
        self._prev_sigterm: Any = None
        self._installed = False

    def _on_sigint(self, signum: int, frame: Any) -> None:
        self.sigint_received = True
        self.interrupt_controller.handle_sigint(signum, frame)

    def _on_sigterm(self, signum: int, frame: Any) -> None:
        self.sigterm_received = True
        creq = _synth_state.read_cancel_request(self.run_dir)
        if creq is not None:
            self.cancel_requested = True
            self.cancel_reason = str(creq.get("reason")) if creq.get("reason") else None
        else:
            self.cancel_requested = True
            self.cancel_reason = "SIGTERM"
        self.interrupt_controller.handle_sigint(signum, frame)

    def poll_cancel_request(self) -> bool:
        """Check whether another terminal wrote <run_dir>/cancel-requested.json."""
        if self.cancel_requested:
            return True
        creq = _synth_state.read_cancel_request(self.run_dir)
        if creq is not None:
            self.cancel_requested = True
            self.cancel_reason = str(creq.get("reason")) if creq.get("reason") else None
            self.interrupt_controller.terminate_all_gracefully()
            return True
        return False

    def __enter__(self) -> "_EngineRunGuard":
        if self._install_signals:
            with contextlib.suppress(ValueError, OSError):
                self._prev_sigint = signal.getsignal(signal.SIGINT)
                self._prev_sigterm = signal.getsignal(signal.SIGTERM)
                signal.signal(signal.SIGINT, self._on_sigint)
                signal.signal(signal.SIGTERM, self._on_sigterm)
                self._installed = True
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._installed:
            with contextlib.suppress(ValueError, OSError):
                if self._prev_sigint is not None:
                    signal.signal(signal.SIGINT, self._prev_sigint)
                if self._prev_sigterm is not None:
                    signal.signal(signal.SIGTERM, self._prev_sigterm)
            self._installed = False


def _perform_cancel_teardown(
    repo_root: Path,
    run_dir: Path,
    run_doc: Dict[str, Any],
    *,
    reason: Optional[str],
    companion_dir: Optional[Path],
    interrupt_controller: Optional[_synth_dispatch.InterruptController] = None,
) -> Dict[str, Any]:
    """Perform full R-07 cancel teardown while holding the per-run lock; delete zero tracked files (R-68)."""
    repo = Path(repo_root)
    rdir = Path(run_dir)
    run_id = str(run_doc.get("run_id") or rdir.name)
    comp = companion_dir or _resolve_companion_dir(run_doc, repo)
    clean_reason = (reason or "cancelled by operator").strip()

    if interrupt_controller is not None:
        interrupt_controller.terminate_all_gracefully()
        interrupt_controller.wait_for_reapers(timeout=10.0)

    replayed, _ = _replay_effective_state(rdir, fail_closed_state=False)
    all_records: Dict[str, Dict[str, Any]] = {}
    if replayed.valid:
        all_records.update(replayed.records)
    if isinstance(run_doc.get("records"), Mapping):
        for rid, rinfo in run_doc["records"].items():
            if rid not in all_records and isinstance(rinfo, Mapping):
                all_records[rid] = dict(rinfo)
    raw_alts = run_doc.get("alternative_syntheses")
    alt_iter = (
        raw_alts.values()
        if isinstance(raw_alts, Mapping)
        else (
            raw_alts
            if isinstance(raw_alts, Sequence) and not isinstance(raw_alts, (str, bytes))
            else ()
        )
    )
    for ainfo in alt_iter:
        if isinstance(ainfo, Mapping) and ainfo.get("id6"):
            aid = str(ainfo["id6"])
            if aid not in all_records:
                all_records[aid] = {
                    "id6": aid,
                    "record_type": "research",
                    "kind": "source-draft",
                    "run_role": "alternative-synthesis",
                }
    sel_info = run_doc.get("synthesis_selection")
    if isinstance(sel_info, Mapping) and sel_info.get("assessment_id6"):
        sel_aid = str(sel_info["assessment_id6"])
        if sel_aid not in all_records:
            all_records[sel_aid] = {
                "id6": sel_aid,
                "record_type": "research",
                "kind": "assessment",
                "run_role": "assessment",
            }

    meta_ctx = _artifact_meta.legacy_context(repo)
    archived_records: List[str] = []
    parked_specs: List[str] = []
    flushed_records: List[str] = []

    for rid, rec in sorted(all_records.items()):
        rec_type = rec.get("record_type")
        rkind = rec.get("kind")
        run_role = rec.get("run_role")

        if rec_type == "research":
            if rkind == "research-prompt" or run_role == "brief":
                continue
            try:
                st = _artifact_meta.read(rid, project_context=meta_ctx)
            except Exception:
                continue
            if st.status in _research_contract.HOT_STATUSES:
                if (
                    rkind in _synth_state.DEFERRED_BODY_RESEARCH_KINDS
                    and comp is not None
                ):
                    _synth_state.flush_deferred_body(repo, rid, comp)
                    flushed_records.append(rid)
                _synth_state.transition_research_record(
                    repo, rid, "archive", outcome="rejected"
                )
                archived_records.append(rid)
                if (
                    isinstance(run_doc.get("records"), dict)
                    and rid in run_doc["records"]
                ):
                    run_doc["records"][rid]["status"] = "archive"
                    run_doc["records"][rid]["outcome"] = "rejected"
        elif rec_type == "spec":
            try:
                st = _artifact_meta.read(rid, project_context=meta_ctx)
            except Exception:
                continue
            if st.status not in ("parked", "superseded", "implemented"):
                _synth_state.transition_working_spec(
                    repo,
                    rid,
                    "parked",
                    message=f"synth run {run_id} cancelled: {clean_reason}",
                )
                parked_specs.append(rid)
                if (
                    isinstance(run_doc.get("records"), dict)
                    and rid in run_doc["records"]
                ):
                    run_doc["records"][rid]["status"] = "parked"

    removed_worktrees = _synth_dispatch.cleanup_run_worktrees(repo, run_id)

    _synth_state.append_event(
        rdir,
        "run-cancelled",
        {
            "reason": clean_reason,
            "archived_records": archived_records,
            "parked_specs": parked_specs,
            "flushed_records": flushed_records,
        },
        run_id=run_id,
        companion_dir=comp,
        repo_root=repo,
    )
    _synth_state.append_event(
        rdir,
        "state-changed",
        {"to": "cancelled", "state": "cancelled", "reason": clean_reason},
        run_id=run_id,
        companion_dir=comp,
        repo_root=repo,
    )
    _synth_state.update_run_state_status(
        rdir,
        "cancelled",
        reason=clean_reason,
        extra={"cancel_reason": clean_reason},
    )
    run_doc["state"] = "cancelled"
    run_doc["waiting_reason"] = None
    run_doc["cancel_reason"] = clean_reason
    _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)

    return {
        "run_id": run_id,
        "reason": clean_reason,
        "archived_records": archived_records,
        "parked_specs": parked_specs,
        "flushed_records": flushed_records,
        "removed_worktrees": [
            _synth_state.repo_relative_posix(p, repo) for p in removed_worktrees
        ],
    }


def _extract_input_digest_from_prompt(prompt_text: str) -> Optional[str]:
    m = _INPUT_DIGEST_RE.search(prompt_text)
    return m.group(1) if m else None


def _next_dispatch_seq_from_run(run_dir: Path, run_doc: Mapping[str, Any]) -> int:
    """Compute the next unused dispatch sequence number from events and prepared dispatches."""
    max_num = 0
    replayed, _ = _replay_effective_state(run_dir, fail_closed_state=False)
    for did in replayed.dispatches:
        m = re.match(r"^d([0-9]+)$", str(did))
        if m:
            max_num = max(max_num, int(m.group(1)))
    prep = run_doc.get("prepared_dispatches")
    if isinstance(prep, Mapping):
        for did in prep:
            m = re.match(r"^d([0-9]+)$", str(did))
            if m:
                max_num = max(max_num, int(m.group(1)))
    dispatches_dir = Path(run_dir) / "dispatches"
    if dispatches_dir.is_dir():
        for entry in dispatches_dir.iterdir():
            m = re.match(r"^d([0-9]+)$", entry.name)
            if m:
                max_num = max(max_num, int(m.group(1)))
    return max_num + 1


def _count_used_dispatches(run_dir: Path) -> int:
    """Count total dispatch attempts executed so far across events.jsonl (R-37)."""
    events_path = Path(run_dir) / _synth_state.EVENTS_FILENAME
    valid, records, _err = _synth_state.verify_event_log(events_path)
    if not valid:
        return 0
    return sum(1 for r in records if r.get("event") == "dispatch-launched")


def _load_dispatch_summaries(
    run_dir: Path, companion_dir: Optional[Path]
) -> Dict[str, Dict[str, Any]]:
    """Load all persisted dispatch summaries from <C>/dispatches/ or <run_dir>/dispatches/."""
    summaries: Dict[str, Dict[str, Any]] = {}
    if companion_dir is not None and (companion_dir / "dispatches").is_dir():
        for p in sorted((companion_dir / "dispatches").glob("d*.json")):
            with contextlib.suppress(OSError, ValueError):
                doc = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(doc, dict):
                    did = str(doc.get("dispatch_id") or p.stem)
                    summaries[did] = doc
    ddir = Path(run_dir) / "dispatches"
    if ddir.is_dir():
        for sub in sorted(ddir.iterdir()):
            sp = sub / "summary.json"
            if sp.is_file() and sub.name not in summaries:
                with contextlib.suppress(OSError, ValueError):
                    doc = json.loads(sp.read_text(encoding="utf-8"))
                    if isinstance(doc, dict):
                        summaries[sub.name] = doc
    return summaries


def _compute_participation_and_soft_limitations(
    repo_root: Path,
    run_doc: Mapping[str, Any],
    ledger: _synth_loops.FindingsLedger,
) -> Dict[str, Any]:
    """Summarize participation, model diversity, loop outcomes, open conflicts, and soft limitations."""
    cfg = run_doc.get("resolved_config") or {}
    participants = cfg.get("participants") or []
    total_n = len(participants)
    candidates = run_doc.get("candidates") or {}
    surviving = [
        lbl
        for lbl, cinfo in candidates.items()
        if isinstance(cinfo, Mapping)
        and cinfo.get("id6")
        and not cinfo.get("failed")
        and not cinfo.get("rejected")
    ]
    k = len(surviving)
    participation = (
        str(run_doc.get("participation"))
        if run_doc.get("participation")
        else (f"{k} of {total_n}" if total_n > 0 else "0 of 0")
    )

    loops_raw = (
        run_doc.get("loops") if isinstance(run_doc.get("loops"), Mapping) else {}
    )
    loops_list: List[Dict[str, Any]] = []
    warnings: List[str] = list(run_doc.get("warnings") or [])
    soft_limitations: List[str] = []

    working_doc_id6 = run_doc.get("working_doc_id6")

    for doc_id6, linfo in sorted(loops_raw.items()):
        if not isinstance(linfo, Mapping):
            continue
        outcome = str(linfo.get("outcome") or "unknown")
        open_mat = ledger.open_material_for_doc(doc_id6, repo_root)
        unverified = list(linfo.get("unverified_finding_ids") or [])
        if outcome == "capped-unverified" and "fixes-unverified" not in warnings:
            warnings.append("fixes-unverified")
        loops_list.append(
            {
                "doc": doc_id6,
                "outcome": outcome,
                "iterations": int(linfo.get("iterations", 0)),
                "cap": int(linfo.get("cap", 0)),
                "open_material": len(open_mat),
                "open_material_ids": [str(f.get("id")) for f in open_mat],
                "unverified_finding_ids": unverified,
                "convergence_note": (
                    "convergence means only that the last review found nothing new that it rated material"
                    if outcome == "converged"
                    else None
                ),
            }
        )
        if working_doc_id6 and doc_id6 == working_doc_id6:
            if outcome in _SOFT_LIMITATION_LOOP_OUTCOMES:
                soft_limitations.append(f"working-loop:{outcome}")
            elif outcome == "accepted" and len(open_mat) > 0:
                soft_limitations.append("working-loop:accepted-with-open-material")

    conflicts = run_doc.get("conflicts") or []
    open_maintainer_conflicts = [
        str(c.get("id"))
        for c in conflicts
        if isinstance(c, Mapping)
        and c.get("needs") == "maintainer"
        and not c.get("decided")
    ]
    if open_maintainer_conflicts:
        soft_limitations.append(
            f"open-maintainer-conflicts:{','.join(open_maintainer_conflicts)}"
        )

    if total_n > 0 and k < total_n and run_doc.get("generation_completed"):
        soft_limitations.append(f"reduced-participation:{k}-of-{total_n}")

    return {
        "participation": participation,
        "surviving_count": k,
        "total_participants": total_n,
        "model_diversity": str(
            run_doc.get("model_diversity")
            or cfg.get("model_diversity")
            or f"{cfg.get('distinct_model_count', 0)} of {total_n}"
        ),
        "loops": loops_list,
        "open_maintainer_conflicts": open_maintainer_conflicts,
        "warnings": list(dict.fromkeys(warnings)),
        "soft_limitations": list(dict.fromkeys(soft_limitations)),
    }


def _lazy_import_finalize() -> FinalizeFn:
    """Lazily import synth_finalize.run_finalize when --finalize is requested."""
    from agent_workflows import synth_finalize as _synth_finalize

    return _synth_finalize.run_finalize


def _invoke_finalize_seam(
    repo: Path,
    run_id: str,
    run_doc: Mapping[str, Any],
    result: EngineResult,
    *,
    cmd: str,
    finalize_fn: Optional[FinalizeFn],
    commit: bool,
) -> EngineResult:
    """Invoke the finalize seam consistently across start, import, and resume."""
    fn = finalize_fn if finalize_fn is not None else _lazy_import_finalize()
    fin_out = fn(repo, run_id, apply=True, commit=commit)
    if isinstance(fin_out, EngineResult):
        return fin_out
    if isinstance(fin_out, Mapping):
        kind = str(run_doc.get("kind") or "spec")
        f_state = str(fin_out.get("state") or "finalized-clean")
        f_exit = int(
            fin_out.get(
                "exit",
                fin_out.get("exit_code", 0 if f_state == "finalized-clean" else 1),
            )
        )
        f_outcome = str(
            fin_out.get("outcome")
            or ("ok" if f_state == "finalized-clean" else "findings")
        )
        nxt, nxt_acts = build_next_actions(
            run_id,
            state=f_state,
            kind=kind,
            working_doc_id6=run_doc.get("working_doc_id6"),
            auto_advance=fin_out.get("auto_advance"),
        )
        return EngineResult(
            cmd=cmd,
            exit_code=f_exit,
            outcome=f_outcome,
            state=f_state,
            applied=True,
            verified=True,
            complete=True,
            run_id=run_id,
            set_id=str(run_doc.get("set_id") or result.set_id or ""),
            next=str(fin_out.get("next") or nxt),
            next_actions=tuple(fin_out.get("next_actions") or nxt_acts),
            warnings=tuple(fin_out.get("warnings") or result.warnings),
            message=str(fin_out.get("message") or f"Finalized run {run_id}."),
            data=_redact_payload(repo, dict(fin_out)),
        )
    return result


def _adopt_recovered_generation_outcome(
    repo: Path,
    run_dir: Path,
    run_doc: Dict[str, Any],
    comp: Path,
    *,
    dispatch_id: str,
    participant: str,
    outcome: _synth_outcome.ValidatedOutcome,
) -> Optional[str]:
    """Publish a recovered generation outcome into ``run_doc`` if not yet published."""
    if not outcome.documents or not participant:
        return None
    cands = run_doc.setdefault("candidates", {})
    if participant in cands and cands[participant].get("id6"):
        return str(cands[participant]["id6"])
    kind = str(run_doc["kind"])
    run_id = str(run_doc["run_id"])
    cfg = run_doc.get("resolved_config") or {}
    handles = {
        h.label: h
        for h in _participant_handles_from_frozen(cfg, run_doc.get("budgets") or {})
    }
    h = handles.get(participant)
    body = outcome.documents[0].publishable_text
    from_spec_info = run_doc.get("from_spec")
    if len(handles) == 1 and not cfg.get("has_hidden_incumbent"):
        if kind == "spec":
            pub = _synth_state.publish_working_spec(
                repo,
                run_dir,
                set_id=str(run_doc["set_id"]),
                slug=str(run_doc["slug"]),
                title=str((run_doc.get("brief") or {}).get("title") or run_doc["slug"]),
                body=body,
                summary=f"Recovered working spec for {participant}",
                companion_dir=comp,
                date_str=str(run_doc["date"]),
                assurance=str(cfg.get("mode") or "thorough"),
                from_spec=(
                    str(from_spec_info["id6"])
                    if isinstance(from_spec_info, Mapping) and from_spec_info.get("id6")
                    else None
                ),
                run_id=run_id,
            )
        else:
            pub = _synth_research.stage_research_findings(
                repo,
                run_dir,
                set_id=str(run_doc["set_id"]),
                slug=str(run_doc["slug"]),
                summary=f"Recovered research findings for {participant}",
                body=body,
                companion_dir=comp,
                stage="generate",
                participant_count=1,
                has_incumbent=False,
                participant=participant,
                ace=h.effective_ace if h else None,
                model=h.model_token if h else None,
                identity_class="unobservable",
                isolation=h.effective_isolation if h else "enforced",
                assurance=str(cfg.get("mode") or "thorough"),
                date_str=str(run_doc["date"]),
                run_id=run_id,
            )
        run_doc["working_doc_id6"] = pub.id6
        run_doc["working_doc_type"] = pub.record_type
    else:
        pub = _synth_state.publish_research_record(
            repo,
            run_dir,
            set_id=str(run_doc["set_id"]),
            kind="source-draft",
            slug=str(run_doc["slug"]),
            summary=f"Recovered candidate for {participant}",
            body=body,
            run_role="candidate",
            run_kind=kind,
            participant=participant,
            ace=h.effective_ace if h else None,
            model=h.model_token if h else None,
            identity_class="unobservable",
            isolation=h.effective_isolation if h else "enforced",
            assurance=str(cfg.get("mode") or "thorough"),
            date_str=str(run_doc["date"]),
            companion_dir=comp,
            target_status="active",
            run_id=run_id,
        )
    run_doc.setdefault("records", {})[pub.id6] = pub.to_dict()
    cands[participant] = {
        "id6": pub.id6,
        "participant": participant,
        "record_type": pub.record_type,
        "path": pub.rel_path,
        "revision": 0,
        "rev0_sha256": pub.body_sha256,
        "body_sha256": pub.body_sha256,
        "coverage": dict(outcome.coverage) if outcome.coverage is not None else None,
        "ace": h.effective_ace if h else None,
        "model": h.model_token if h else None,
        "model_id": h.model_id if h else None,
        "identity_class": "unobservable",
        "identity_supplied": True,
        "isolation": h.effective_isolation if h else "enforced",
        "independence": _synth_dispatch.format_independence_label(
            "independent", h.effective_isolation if h else "enforced"
        ),
        "dispatch_id": dispatch_id,
        "failed": False,
        "rejected": False,
    }
    return pub.id6


def _build_staged_input_files(
    *,
    brief_body: str,
    obligations_doc: Mapping[str, Any],
    packet_doc: Mapping[str, Any],
    sources_extra: Optional[Mapping[str, str]] = None,
) -> Dict[str, Union[str, bytes]]:
    files: Dict[str, Union[str, bytes]] = {
        "brief.md": brief_body,
        "obligations.json": json.dumps(obligations_doc, indent=2, sort_keys=True)
        + "\n",
        "packet.json": json.dumps(packet_doc, indent=2, sort_keys=True) + "\n",
        "sources.json": json.dumps(
            packet_doc.get("external_sources") or [], indent=2, sort_keys=True
        )
        + "\n",
    }
    if sources_extra:
        for k, v in sources_extra.items():
            files[k] = v
    return files


def _run_research_citation_check(
    *,
    repo_root: Path,
    run_dir: Path,
    run_doc: Dict[str, Any],
    companion_dir: Path,
    phase: str,  # "pre-reconciliation" | "post-reconciliation"
    claims: Sequence[Mapping[str, Any]],
    sources: Sequence[Mapping[str, Any]],
    verify_handle: _synth_loops.ParticipantHandle,
    brief_body: str,
    obligations: Sequence[Any],
    source_commit: str,
    mode: str,
    has_web_access: bool,
    existing_verdicts: Mapping[str, str],
    dispatch_counter: _synth_dispatch.DispatchCounter,
    wall_clock: _synth_loops.ActiveWallClock,
    dispatch_id_seq: _synth_loops.DispatchIdSequence,
    retry_budget: int,
    delimiter_token: str,
    template_dir: Optional[Union[str, Path]],
    subprocess_launcher: Optional[_synth_dispatch.ProcessLauncher],
    oc_export_launcher: Optional[Callable[..., Any]],
    clock_fn: Optional[_synth_dispatch.ClockFn],
    sleep_fn: Optional[_synth_dispatch.SleepFn],
    start_token_fn: Optional[_synth_dispatch.StartTokenFn],
    interrupt_controller: _synth_dispatch.InterruptController,
    progress_fn: Optional[ProgressFn],
) -> Tuple[Dict[str, str], Optional[Tuple[str, Optional[str]]]]:
    """Run one verify-role research citation check dispatch and merge verdicts (R-114)."""
    run_id = str(run_doc["run_id"])
    selection = _synth_research.select_citation_check_sources(
        claims,
        sources,
        mode=mode,
        has_web_access=has_web_access,
        phase=phase,
    )
    if not selection.sources_to_check:
        merged = _synth_research.merge_citation_verdicts(
            selection, {}, existing_verdicts=existing_verdicts
        )
        return merged, None

    if wall_clock.is_exceeded():
        return dict(existing_verdicts), ("capped", "max-seconds")

    did = dispatch_id_seq.next_id()
    claims_json = json.dumps(
        {
            "phase": phase,
            "selected_claim_ids": list(selection.selected_claim_ids),
            "sources_to_check": list(selection.sources_to_check),
            "claims": list(claims),
            "sources": list(sources),
        },
        indent=2,
        sort_keys=True,
    )
    ob_text = "\n".join(
        f"- {o['id']} ({o.get('section', '')}): {o.get('text', '')}"
        if isinstance(o, Mapping)
        else f"- {o.id} ({o.section}): {o.text}"
        for o in obligations
    )
    input_hex = _synth_state.sha256_text(
        json.dumps(
            {
                "stage": "verify",
                "phase": phase,
                "brief": brief_body,
                "claims": claims_json,
                "commit": source_commit,
            },
            sort_keys=True,
        )
    )
    input_digest = f"sha256:{input_hex}"
    input_files: Dict[str, Union[str, bytes]] = {
        "brief.md": brief_body,
        "obligations.md": ob_text,
        "candidates.md": "(citation-check phase)",
        "matrix.md": "(citation-check phase)",
        "document.md": "(citation-check phase)",
        "claims.json": claims_json,
    }
    staged_paths: Optional[Dict[str, str]] = None
    if verify_handle.runner == "agy":
        prefix = _synth_templates.synth_inputs_dir_for(did)
        staged_paths = {
            "brief": f"{prefix}brief.md",
            "obligations": f"{prefix}obligations.md",
            "candidates": f"{prefix}candidates.md",
            "matrix": f"{prefix}matrix.md",
            "document": f"{prefix}document.md",
            "claims": f"{prefix}claims.json",
        }

    rendered = _synth_templates.render_prompt(
        "verify",
        run_id=run_id,
        dispatch_id=did,
        input_digest=input_digest,
        source_commit=source_commit,
        delimiter_token=delimiter_token,
        data_blocks={
            "brief": brief_body,
            "obligations": ob_text,
            "candidates": "(citation-check phase)",
            "matrix": "(citation-check phase)",
            "document": "(citation-check phase)",
            "claims": claims_json,
        },
        staged_input_paths=staged_paths,
        variables={
            "subject": str(run_doc.get("working_doc_id6") or run_doc["brief"]["id6"]),
            "subject_revision": "0",
            "budget_summary": verify_handle.budget_summary_text(),
        },
        runner=verify_handle.runner,
        repo_root=repo_root,
        template_dir=template_dir,
        budget=verify_handle.budget,
    )
    req = _synth_dispatch.DispatchRequest(
        run_id=run_id,
        dispatch_id=did,
        stage="verify",
        participant=verify_handle.label,
        runner=verify_handle.runner,
        model=verify_handle.model_id,
        source_commit=source_commit,
        input_digest=input_digest,
        prompt_text=rendered.text,
        input_files=input_files,
        profile=verify_handle.profile,
        variant=verify_handle.variant,
        agent=verify_handle.agent,
        retry_budget=retry_budget,
    )
    _emit_progress(
        progress_fn,
        run_id=run_id,
        stage=f"citation-check:{phase}",
        participant=verify_handle.label,
        event="started",
        detail={"dispatch_id": did},
    )
    res = _synth_dispatch.run_dispatch(
        repo_root,
        run_dir,
        req,
        companion_dir=companion_dir,
        dispatch_counter=dispatch_counter,
        subprocess_launcher=subprocess_launcher,
        oc_export_launcher=oc_export_launcher,
        clock_fn=clock_fn,
        sleep_fn=sleep_fn,
        start_token_fn=start_token_fn,
        interrupt_controller=interrupt_controller,
        install_sigint_handler=False,
    )
    if res.run_state in ("capped", "interrupted", "waiting-for-human"):
        return dict(existing_verdicts), (
            res.run_state,
            res.waiting_reason or res.failure_class,
        )
    if not res.ok or res.outcome is None:
        return dict(existing_verdicts), ("waiting-for-human", "stage-failed")

    incoming = res.outcome.citation_verdicts or {}
    merged = _synth_research.merge_citation_verdicts(
        selection, incoming, existing_verdicts=existing_verdicts
    )
    _emit_progress(
        progress_fn,
        run_id=run_id,
        stage=f"citation-check:{phase}",
        participant=verify_handle.label,
        event="finished",
        detail={"dispatch_id": did, "verdict_count": len(merged)},
    )
    return merged, None


# ==================================================================================================
# Core Foreground Stage Machine (shared by run_start, run_import_candidates, run_resume)
# ==================================================================================================


def _execute_stage_machine(
    *,
    repo_root: Path,
    run_dir: Path,
    run_doc: Dict[str, Any],
    companion_dir: Path,
    guard: _EngineRunGuard,
    start_from_stage: str = "generate",  # "generate" | "refine" | "synthesize"
    continue_reduced_confirmed: bool = False,
    defer_decisions_confirmed: bool = False,
    retry_stage_budget: bool = False,
    subprocess_launcher: Optional[_synth_dispatch.ProcessLauncher] = None,
    oc_export_launcher: Optional[Callable[..., Any]] = None,
    clock_fn: Optional[_synth_dispatch.ClockFn] = None,
    sleep_fn: Optional[_synth_dispatch.SleepFn] = None,
    start_token_fn: Optional[_synth_dispatch.StartTokenFn] = None,
    progress_fn: Optional[ProgressFn] = None,
    has_web_access: bool = True,
) -> EngineResult:
    """Execute spec or research stages to a valid stopping state while holding the run lock."""
    repo = Path(repo_root)
    rdir = Path(run_dir)
    comp = Path(companion_dir)
    run_id = str(run_doc["run_id"])
    kind = str(run_doc["kind"])
    set_id = str(run_doc["set_id"])
    base_slug = str(run_doc["slug"])
    date_str = str(run_doc["date"])
    as_of = str(run_doc["as_of"])
    source_commit = str(run_doc["source_commit"])
    brief_info = dict(run_doc.get("brief") or {})
    brief_id6 = str(brief_info.get("id6") or "")
    brief_path_rel = str(brief_info.get("path") or "<brief>")
    brief_title = str(brief_info.get("title") or base_slug)
    cfg = dict(run_doc.get("resolved_config") or {})
    mode = str(cfg.get("mode") or "thorough")
    gates = str(cfg.get("gates") or "exceptions")
    commit_enabled = bool(cfg.get("commit", False))
    allow_reduced = bool(cfg.get("allow_reduced", False))
    refine_cap = int(cfg.get("refine_cap", 3 if mode == "thorough" else 0))
    synth_refine_cap = int(cfg.get("synth_refine_cap", 3 if mode == "thorough" else 1))
    max_dispatches = int(cfg.get("max_dispatches", 40 if mode == "thorough" else 12))
    retry_budget = int(cfg.get("retry_budget", 2))
    concurrency = int(cfg.get("concurrency", 1))
    review_mode = str(cfg.get("review") or ("cross" if mode == "thorough" else "self"))
    verify_enabled = bool(cfg.get("verify", mode == "thorough"))
    has_hidden_incumbent = bool(cfg.get("has_hidden_incumbent", False))
    max_seconds = run_doc.get("max_seconds")
    partition_mode = str(run_doc.get("partition") or "same")
    template_dir = (
        (cfg.get("policy") or {}).get("template_dir")
        if isinstance(cfg.get("policy"), Mapping)
        else None
    )
    delimiter_token = str(
        run_doc.get("delimiter_token") or _synth_templates.generate_delimiter_token()
    )
    run_doc["delimiter_token"] = delimiter_token

    # Load frozen brief body, obligations, and packet
    brief_abs = repo / brief_path_rel
    if brief_abs.is_file():
        brief_body = _synth_synthesis.strip_yaml_frontmatter(
            brief_abs.read_text(encoding="utf-8")
        )
    else:
        brief_body = str(run_doc.get("brief_body_cache") or "")

    obligations_file = comp / "obligations.json"
    obligations_doc: Dict[str, Any] = (
        json.loads(obligations_file.read_text(encoding="utf-8"))
        if obligations_file.is_file()
        else {"synth_schema": 1, "kind": kind, "obligations": []}
    )
    obligations: List[Dict[str, Any]] = list(obligations_doc.get("obligations") or [])
    obligation_ids = [str(o.get("id")) for o in obligations if isinstance(o, Mapping)]
    obligations_text = "\n".join(
        f"- {o.get('id')} ({o.get('section', '')}): {o.get('text', '')}"
        for o in obligations
        if isinstance(o, Mapping)
    )
    packet_file = comp / "packet.json"
    packet_doc: Dict[str, Any] = (
        json.loads(packet_file.read_text(encoding="utf-8"))
        if packet_file.is_file()
        else dict(run_doc.get("packet") or {})
    )

    budgets_map = dict(run_doc.get("budgets") or {})
    handles = _participant_handles_from_frozen(cfg, budgets_map)
    handles_by_label = {h.label: h for h in handles}
    roster_labels = [h.label for h in handles]
    total_n = len(handles)
    permitted_budgets: Dict[str, _synth_budget.ParticipantBudget] = {
        h.label: h.budget for h in handles if h.budget is not None
    }

    used_before = _count_used_dispatches(rdir)
    dispatch_counter = _synth_dispatch.DispatchCounter(max_dispatches, used=used_before)
    dispatch_id_seq = _synth_loops.DispatchIdSequence(
        _next_dispatch_seq_from_run(rdir, run_doc)
    )
    wall_clock = _synth_loops.ActiveWallClock(
        max_seconds=float(max_seconds) if max_seconds is not None else None,
        clock_fn=clock_fn,
    )
    prior_active_s = float(run_doc.get("elapsed_active_seconds") or 0.0)
    if max_seconds is not None and prior_active_s >= float(max_seconds):
        _record_state_transition(
            rdir,
            run_doc,
            "capped",
            repo_root=repo,
            companion_dir=comp,
            reason="max-seconds",
        )
        nxt, nxt_acts = build_next_actions(
            run_id,
            state="capped",
            kind=kind,
            brief_path=brief_path_rel,
            working_doc_id6=run_doc.get("working_doc_id6"),
            has_working_doc=bool(run_doc.get("working_doc_id6")),
        )
        return EngineResult(
            cmd=f"synth {kind}",
            exit_code=1,
            outcome="partial",
            state="capped",
            reason="max-seconds",
            applied=True,
            verified=True,
            complete=False,
            run_id=run_id,
            set_id=set_id,
            next=nxt,
            next_actions=nxt_acts,
            warnings=tuple(run_doc.get("warnings") or ()),
            message=f"Run {run_id} reached --max-seconds ({max_seconds}s).",
            data=_redact_payload(
                repo,
                {
                    "dispatches": {
                        "used": dispatch_counter.used,
                        "limit": max_dispatches,
                    }
                },
            ),
        )

    ledger = _synth_loops.FindingsLedger.load(comp, run_id=run_id)
    run_doc.setdefault("candidates", {})
    run_doc.setdefault("loops", {})
    run_doc.setdefault("stage_gates", {})
    run_doc.setdefault("conflicts", [])
    run_doc.setdefault("candidate_rejections", {})
    run_doc.setdefault("pending_regenerations", {})
    run_doc.setdefault("assessments", {})
    run_doc.setdefault("warnings", [])

    if continue_reduced_confirmed:
        run_doc["continue_reduced_confirmed"] = True
    if defer_decisions_confirmed:
        run_doc["defer_decisions_confirmed"] = True

    def _persist_elapsed() -> None:
        run_doc["elapsed_active_seconds"] = round(
            prior_active_s + wall_clock.elapsed_active_seconds(), 3
        )

    def _stop_result(
        state: str,
        *,
        reason: Optional[str] = None,
        extra_event: Optional[Mapping[str, Any]] = None,
        extra_state: Optional[Mapping[str, Any]] = None,
        extra_data: Optional[Mapping[str, Any]] = None,
        message: str = "",
        record_transition: bool = True,
    ) -> EngineResult:
        _persist_elapsed()
        if record_transition:
            _record_state_transition(
                rdir,
                run_doc,
                state,
                repo_root=repo,
                companion_dir=comp,
                reason=reason,
                extra_event=extra_event,
                extra_state=extra_state,
            )
        else:
            _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)

        summary = _compute_participation_and_soft_limitations(repo, run_doc, ledger)
        has_candidates = summary["surviving_count"] > 0
        wdoc_id = run_doc.get("working_doc_id6")
        has_wdoc = bool(wdoc_id)
        has_earlier_rev = has_wdoc and (
            int((run_doc.get("records") or {}).get(str(wdoc_id), {}).get("revision", 0))
            >= 0
        )
        pending_gate = list(
            (run_doc.get("active_stage_gate") or {}).get("pending_docs") or []
        )
        modified_docs = [
            str(m.get("id6")) for m in (run_doc.get("modified_artifacts") or [])
        ]
        unknown_dids = [
            did
            for did, dinfo in _replay_effective_state(rdir, fail_closed_state=False)[
                0
            ].dispatches.items()
            if dinfo.get("status") == "unknown-outcome"
        ]

        pending_alts, sel_rec = _pending_alternatives_for_actions(run_doc)
        nxt, nxt_acts = build_next_actions(
            run_id,
            state=state,
            waiting_reason=reason if state == "waiting-for-human" else None,
            kind=kind,
            brief_path=brief_path_rel,
            working_doc_id6=wdoc_id,
            open_conflicts=summary["open_maintainer_conflicts"],
            pending_gate_docs=pending_gate,
            pending_alternatives=pending_alts,
            selector_recommendation=sel_rec,
            unknown_dispatches=unknown_dids,
            modified_docs=modified_docs,
            has_candidates=has_candidates,
            has_working_doc=has_wdoc,
            has_earlier_working_revision=has_earlier_rev,
        )

        if state == "ready-to-finalize":
            is_clean = not summary["warnings"] and not summary["soft_limitations"]
            exit_code = 0 if is_clean else 1
            outcome = "ok" if is_clean else "findings"
            complete = True
        elif state == "failed":
            exit_code = 2
            outcome = "error"
            complete = False
        else:
            exit_code = 1
            outcome = "partial"
            complete = False

        data: Dict[str, Any] = {
            "dispatches": {
                "used": dispatch_counter.used,
                "limit": dispatch_counter.max_dispatches,
                "remaining": dispatch_counter.remaining,
            },
            "participation": summary["participation"],
            "model_diversity": summary["model_diversity"],
            "loops": summary["loops"],
            "soft_limitations": summary["soft_limitations"],
            "working_doc_id6": wdoc_id,
            "matrix_id6": run_doc.get("matrix_id6"),
            "brief_id6": brief_id6,
            "elapsed_active_seconds": run_doc.get("elapsed_active_seconds", 0.0),
        }
        if run_doc.get("alternative_syntheses"):
            data["alternative_syntheses"] = copy.deepcopy(
                run_doc["alternative_syntheses"]
            )
        if run_doc.get("synthesis_selection") is not None:
            data["synthesis_selection"] = copy.deepcopy(run_doc["synthesis_selection"])
        if extra_data:
            data.update(dict(extra_data))

        return EngineResult(
            cmd=f"synth {kind}",
            exit_code=exit_code,
            outcome=outcome,
            state=state,
            reason=reason,
            applied=True,
            verified=True,
            complete=complete,
            run_id=run_id,
            set_id=set_id,
            next=nxt,
            next_actions=nxt_acts,
            warnings=tuple(summary["warnings"]),
            message=message or f"Run {run_id} reached state {state}.",
            data=_redact_payload(repo, data),
        )

    def _check_interrupt_or_cancel() -> Optional[EngineResult]:
        if guard.poll_cancel_request() or guard.sigterm_received:
            teardown = _perform_cancel_teardown(
                repo,
                rdir,
                run_doc,
                reason=guard.cancel_reason or "cancel requested",
                companion_dir=comp,
                interrupt_controller=guard.interrupt_controller,
            )
            nxt, nxt_acts = build_next_actions(
                run_id, state="cancelled", kind=kind, brief_path=brief_path_rel
            )
            return EngineResult(
                cmd=f"synth {kind}",
                exit_code=1,
                outcome="partial",
                state="cancelled",
                reason=teardown["reason"],
                applied=True,
                verified=True,
                complete=False,
                run_id=run_id,
                set_id=set_id,
                next=nxt,
                next_actions=nxt_acts,
                warnings=tuple(run_doc.get("warnings") or ()),
                message=f"Run {run_id} cancelled: {teardown['reason']}",
                data=_redact_payload(repo, teardown),
            )
        if guard.sigint_received or guard.interrupt_controller.interrupted:
            guard.interrupt_controller.terminate_all_gracefully()
            return _stop_result(
                "interrupted",
                reason="sigint",
                message=f"Run {run_id} interrupted by SIGINT.",
            )
        if max_seconds is not None and (
            prior_active_s + wall_clock.elapsed_active_seconds()
        ) >= float(max_seconds):
            return _stop_result(
                "capped",
                reason="max-seconds",
                message=f"Run {run_id} reached --max-seconds ({max_seconds}s).",
            )
        return None

    # Ensure running state is recorded
    if run_doc.get("state") != "running":
        _record_state_transition(
            rdir, run_doc, "running", repo_root=repo, companion_dir=comp
        )

    # Extra read-only sources for generation packets (--incumbent visible, --research-from)
    from_spec_info = (
        run_doc.get("from_spec")
        if isinstance(run_doc.get("from_spec"), Mapping)
        else None
    )
    incumbent_mode = (
        str(from_spec_info.get("incumbent") or "hidden") if from_spec_info else "hidden"
    )
    research_from_info = (
        run_doc.get("research_from")
        if isinstance(run_doc.get("research_from"), Mapping)
        else None
    )

    gen_extra_sources_text_parts: List[str] = []
    gen_extra_files: Dict[str, str] = {}
    if from_spec_info and incumbent_mode == "visible":
        inc_path = repo / str(from_spec_info["path"])
        inc_body = (
            _synth_synthesis.strip_yaml_frontmatter(
                inc_path.read_text(encoding="utf-8")
            )
            if inc_path.is_file()
            else ""
        )
        gen_extra_sources_text_parts.append(
            f"### Incumbent Spec ({from_spec_info['id6']})\n\n{inc_body}"
        )
        gen_extra_files["incumbent.md"] = inc_body

    if research_from_info:
        rf_path = repo / str(research_from_info["path"])
        rf_body = (
            _synth_synthesis.strip_yaml_frontmatter(rf_path.read_text(encoding="utf-8"))
            if rf_path.is_file()
            else ""
        )
        gen_extra_sources_text_parts.append(
            f"### Prior Research Findings ({research_from_info['id6']})\n\n{rf_body}"
        )
        gen_extra_files["research-from.md"] = rf_body

    # Research question partitioning (R-111)
    q_partition: Optional[_synth_research.QuestionPartitionPlan] = None
    if kind == "research":
        q_partition = _synth_research.partition_questions(
            obligations, roster_labels, partition_mode
        )
        run_doc["question_partition"] = q_partition.to_dict()

    # ==============================================================================================
    # STAGE 1: GENERATE (plus split units, assembly, and integration review)
    # ==============================================================================================
    if start_from_stage == "generate":
        early = _check_interrupt_or_cancel()
        if early is not None:
            return early

        pending_regens: Dict[str, str] = dict(
            run_doc.get("pending_regenerations") or {}
        )
        candidates_map: Dict[str, Dict[str, Any]] = dict(
            run_doc.get("candidates") or {}
        )
        prepared_dispatches: Dict[str, Dict[str, Any]] = dict(
            run_doc.get("prepared_dispatches") or {}
        )
        prepared_by_label: Dict[str, Dict[str, Any]] = {
            str(v.get("participant")): v
            for v in prepared_dispatches.values()
            if isinstance(v, Mapping) and v.get("participant")
        }

        # Identify which participants still need generation (or regeneration after reject)
        persisted_start = str(run_doc.get("start_from_stage") or "generate")
        labels_to_generate: List[str] = []
        for h in handles:
            if h.label in pending_regens:
                labels_to_generate.append(h.label)
                continue
            if persisted_start != "generate":
                continue
            existing_c = candidates_map.get(h.label)
            if (
                isinstance(existing_c, Mapping)
                and existing_c.get("id6")
                and not existing_c.get("rejected")
            ):
                continue
            if existing_c and existing_c.get("failed") and not retry_stage_budget:
                continue
            labels_to_generate.append(h.label)

        if labels_to_generate:
            # Build unsplit vs split generation requests
            unsplit_requests: List[_synth_dispatch.DispatchRequest] = []
            unsplit_meta: Dict[str, Dict[str, Any]] = {}
            split_plans: Dict[str, _synth_loops.UnitPartitionPlan] = {}

            ext_sources_json = json.dumps(
                packet_doc.get("external_sources") or [], indent=2, sort_keys=True
            )
            if gen_extra_sources_text_parts:
                sources_block_text = (
                    ext_sources_json
                    + "\n\n"
                    + "\n\n".join(gen_extra_sources_text_parts)
                )
            else:
                sources_block_text = ext_sources_json or "None"

            base_staged_files = _build_staged_input_files(
                brief_body=brief_body,
                obligations_doc=obligations_doc,
                packet_doc=packet_doc,
                sources_extra=gen_extra_files,
            )
            gen_stage_template = (
                "generate-spec" if kind == "spec" else "generate-research"
            )
            gen_timeout = _synth_dispatch.resolve_dispatch_timeout("generate")

            for label in labels_to_generate:
                h = handles_by_label[label]
                # If participant has a prepared prompt (from --prepare-only) and not regenerating:
                prep_entry = (
                    prepared_by_label.get(label)
                    if label not in pending_regens
                    else None
                )
                if prep_entry is not None:
                    pfname = str(prep_entry["prompt_filename"])
                    ppath = comp / "prompts" / pfname
                    if ppath.is_file():
                        ptext = ppath.read_text(encoding="utf-8")
                        pdid = str(prep_entry["dispatch_id"])
                        pdigest = str(
                            prep_entry.get("input_digest")
                            or _extract_input_digest_from_prompt(ptext)
                            or _synth_state.sha256_text(ptext)
                        )
                        req = _synth_dispatch.DispatchRequest(
                            run_id=run_id,
                            dispatch_id=pdid,
                            stage=gen_stage_template,
                            participant=label,
                            runner=h.runner,
                            model=h.model_id,
                            source_commit=source_commit,
                            input_digest=pdigest,
                            prompt_text=ptext,
                            input_files=dict(base_staged_files),
                            profile=h.profile,
                            variant=h.variant,
                            agent=h.agent,
                            prompt_filename=pfname,
                            retry_budget=retry_budget,
                            dispatch_timeout=gen_timeout,
                        )
                        unsplit_requests.append(req)
                        unsplit_meta[label] = {
                            "dispatch_id": pdid,
                            "prompt_filename": pfname,
                            "prepared": True,
                        }
                        continue

                # Determine obligations assigned to this participant (research split partition)
                p_obligations = obligations
                if q_partition is not None and partition_mode == "split":
                    assigned_ids = set(
                        q_partition.participant_to_questions.get(label) or ()
                    )
                    p_obligations = [
                        o for o in obligations if str(o.get("id")) in assigned_ids
                    ]

                # Check context budget / task_size splitting (R-52)
                p_budget = h.budget or _synth_budget.ParticipantBudget(
                    label=label,
                    max_input_tokens=_synth_budget.FALLBACK_MAX_INPUT_TOKENS,
                    max_output_tokens=_synth_budget.FALLBACK_MAX_OUTPUT_TOKENS,
                    reserve_fraction=_synth_budget.DEFAULT_RESERVE_FRACTION,
                    task_size=_synth_budget.DEFAULT_TASK_SIZE,
                    sources={},
                )
                repo_files_bytes = sum(
                    int(rf.get("bytes", 0))
                    for rf in (packet_doc.get("repo_files") or [])
                    if isinstance(rf, Mapping)
                )
                unit_plan = _synth_loops.partition_obligations_into_units(
                    p_obligations,
                    p_budget,
                    shared_brief_bytes=len(brief_body.encode("utf-8")),
                    repo_files_bytes=repo_files_bytes,
                    doc_id6=f"pending-{label}",
                    participant_label=label,
                )
                if unit_plan.is_split:
                    split_plans[label] = unit_plan
                    continue

                did = dispatch_id_seq.next_id()
                p_ob_text = (
                    "\n".join(
                        f"- {o.get('id')} ({o.get('section', '')}): {o.get('text', '')}"
                        for o in p_obligations
                    )
                    if p_obligations
                    else obligations_text
                )
                input_hex = _synth_state.sha256_text(
                    json.dumps(
                        {
                            "brief_body": brief_body,
                            "obligations": p_ob_text,
                            "packet": packet_doc,
                            "sources": sources_block_text,
                            "source_commit": source_commit,
                            "as_of": as_of,
                        },
                        sort_keys=True,
                        separators=(",", ":"),
                    )
                )
                input_digest = f"sha256:{input_hex}"
                staged_paths: Optional[Dict[str, str]] = None
                if h.runner == "agy":
                    prefix = _synth_templates.synth_inputs_dir_for(did)
                    staged_paths = {
                        "brief": f"{prefix}brief.md",
                        "obligations": f"{prefix}obligations.json",
                        "packet": f"{prefix}packet.json",
                        "sources": f"{prefix}sources.json",
                    }
                rendered = _synth_templates.render_prompt(
                    gen_stage_template,
                    run_id=run_id,
                    dispatch_id=did,
                    input_digest=input_digest,
                    source_commit=source_commit,
                    delimiter_token=delimiter_token,
                    data_blocks={
                        "brief": brief_body,
                        "obligations": p_ob_text,
                        "packet": json.dumps(packet_doc, indent=2, sort_keys=True),
                        "sources": sources_block_text,
                    },
                    staged_input_paths=staged_paths,
                    variables={
                        "as_of": as_of,
                        "budget_summary": h.budget_summary_text(),
                        "unit_assignment": "all obligations (unsplit)",
                    },
                    runner=h.runner,
                    repo_root=repo,
                    template_dir=template_dir,
                    budget=h.budget,
                )
                pfname = f"{did}-generate-{label}.md"
                _synth_state.atomic_write_text(comp / "prompts" / pfname, rendered.text)
                req = _synth_dispatch.DispatchRequest(
                    run_id=run_id,
                    dispatch_id=did,
                    stage=gen_stage_template,
                    participant=label,
                    runner=h.runner,
                    model=h.model_id,
                    source_commit=source_commit,
                    input_digest=input_digest,
                    prompt_text=rendered.text,
                    input_files=dict(base_staged_files),
                    profile=h.profile,
                    variant=h.variant,
                    agent=h.agent,
                    prompt_filename=pfname,
                    retry_budget=retry_budget,
                    dispatch_timeout=gen_timeout,
                )
                unsplit_requests.append(req)
                unsplit_meta[label] = {
                    "dispatch_id": did,
                    "prompt_filename": pfname,
                    "prepared": False,
                }

            # Execute unsplit generation batch
            if unsplit_requests:
                _emit_progress(
                    progress_fn,
                    run_id=run_id,
                    stage="generate",
                    event="started",
                    detail={"participants": [r.participant for r in unsplit_requests]},
                )
                batch_res = _synth_dispatch.run_dispatch_batch(
                    repo,
                    rdir,
                    unsplit_requests,
                    concurrency=concurrency,
                    companion_dir=comp,
                    dispatch_counter=dispatch_counter,
                    subprocess_launcher=subprocess_launcher,
                    oc_export_launcher=oc_export_launcher,
                    clock_fn=clock_fn,
                    sleep_fn=sleep_fn,
                    start_token_fn=start_token_fn,
                    install_sigint_handler=False,
                    verify_generation_parity=(
                        partition_mode == "same"
                        and not any(m.get("prepared") for m in unsplit_meta.values())
                    ),
                )
                early = _check_interrupt_or_cancel()
                if early is not None:
                    return early
                if batch_res.interrupted:
                    return _stop_result(
                        "interrupted",
                        reason="sigint",
                        message=f"Run {run_id} interrupted during generation.",
                    )
                if batch_res.capped:
                    return _stop_result(
                        "capped",
                        reason="max-dispatches",
                        message=f"Run {run_id} reached --max-dispatches ({max_dispatches}) during generation.",
                    )

                # Process each generation result
                stage_published_ids: List[str] = []
                hard_waiting: Optional[Tuple[str, str]] = None
                for req, dres in zip(unsplit_requests, batch_res.results):
                    label = req.participant
                    h = handles_by_label[label]
                    if dres.waiting_reason in ("leak-detected", "identity-mismatch"):
                        hard_waiting = (
                            dres.waiting_reason,
                            f"Generation for {label} stopped with {dres.waiting_reason}.",
                        )
                        break
                    if (
                        not dres.ok
                        or dres.outcome is None
                        or not dres.outcome.documents
                    ):
                        candidates_map[label] = {
                            "participant": label,
                            "failed": True,
                            "failure_class": dres.failure_class or dres.status,
                            "dispatch_id": dres.dispatch_id,
                        }
                        continue

                    body = dres.outcome.documents[0].publishable_text
                    # Research candidate ledger validation (R-112)
                    cand_ledger_dict: Optional[Dict[str, Any]] = None
                    if kind == "research":
                        try:
                            v_ledger = _synth_research.validate_candidate_ledger(
                                dres.outcome.claims or [],
                                dres.outcome.sources or [],
                                as_of=as_of,
                                candidate_label=label,
                            )
                            cand_ledger_dict = v_ledger.to_dict()
                        except _synth_research.SynthResearchError as exc:
                            candidates_map[label] = {
                                "participant": label,
                                "failed": True,
                                "failure_class": exc.code,
                                "error": exc.message,
                                "dispatch_id": dres.dispatch_id,
                            }
                            continue

                    supersedes_id6 = pending_regens.pop(label, None)
                    pub_rec: _synth_state.PublishedRecord
                    try:
                        if total_n == 1 and not has_hidden_incumbent:
                            if kind == "spec":
                                pub_rec = _synth_state.publish_working_spec(
                                    repo,
                                    rdir,
                                    set_id=set_id,
                                    slug=base_slug,
                                    title=brief_title,
                                    body=body,
                                    summary=f"Working spec generated by {label}",
                                    companion_dir=comp,
                                    date_str=date_str,
                                    assurance=mode,
                                    from_spec=(
                                        str(from_spec_info["id6"])
                                        if from_spec_info
                                        else None
                                    ),
                                    actor_model=h.model_id,
                                    actor_variant=h.variant,
                                    run_id=run_id,
                                )
                            else:
                                pub_rec = _synth_research.stage_research_findings(
                                    repo,
                                    rdir,
                                    set_id=set_id,
                                    slug=base_slug,
                                    summary=f"Research findings generated by {label}",
                                    body=body,
                                    companion_dir=comp,
                                    stage="generate",
                                    participant_count=1,
                                    has_incumbent=False,
                                    participant=label,
                                    ace=h.effective_ace,
                                    model=h.model_token,
                                    identity_class=dres.identity_class,
                                    isolation=h.effective_isolation,
                                    assurance=mode,
                                    date_str=date_str,
                                    actor_model=h.model_id,
                                    actor_variant=h.variant,
                                    run_id=run_id,
                                )
                            run_doc["working_doc_id6"] = pub_rec.id6
                            run_doc["working_doc_type"] = pub_rec.record_type
                            run_doc["working_doc_coverage"] = (
                                dict(dres.outcome.coverage)
                                if dres.outcome.coverage
                                else None
                            )
                        else:
                            pub_rec = _synth_state.publish_research_record(
                                repo,
                                rdir,
                                set_id=set_id,
                                kind="source-draft",
                                slug=base_slug,
                                summary=f"Candidate draft by {label}",
                                body=body,
                                run_role="candidate",
                                run_kind=kind,
                                participant=label,
                                ace=h.effective_ace,
                                model=h.model_token,
                                identity_class=dres.identity_class,
                                isolation=h.effective_isolation,
                                assurance=mode,
                                supersedes=supersedes_id6,
                                date_str=date_str,
                                companion_dir=comp,
                                target_status="active",
                                actor_model=h.model_id,
                                actor_variant=h.variant,
                                run_id=run_id,
                            )
                    except _synth_state.SynthStateError as exc:
                        if exc.code == "leak-detected":
                            hard_waiting = (
                                "leak-detected",
                                f"Publish for {label} failed leak scan: {exc.message}",
                            )
                            break
                        raise

                    stage_published_ids.append(pub_rec.id6)
                    run_doc.setdefault("records", {})[pub_rec.id6] = pub_rec.to_dict()
                    candidates_map[label] = {
                        "id6": pub_rec.id6,
                        "participant": label,
                        "record_type": pub_rec.record_type,
                        "path": pub_rec.rel_path,
                        "revision": 0,
                        "rev0_sha256": pub_rec.body_sha256,
                        "body_sha256": pub_rec.body_sha256,
                        "coverage": (
                            dict(dres.outcome.coverage)
                            if dres.outcome.coverage is not None
                            else None
                        ),
                        "ace": h.effective_ace,
                        "model": h.model_token,
                        "model_id": h.model_id,
                        "identity_class": dres.identity_class,
                        "identity_supplied": True,
                        "isolation": h.effective_isolation,
                        "independence": _synth_dispatch.format_independence_label(
                            "incumbent-visible"
                            if (from_spec_info and incumbent_mode == "visible")
                            else "independent",
                            h.effective_isolation,
                        ),
                        "dispatch_id": dres.dispatch_id,
                        "supersedes": supersedes_id6,
                        "failed": False,
                        "rejected": False,
                        "claims_ledger": cand_ledger_dict,
                    }
                    _emit_progress(
                        progress_fn,
                        run_id=run_id,
                        stage="generate",
                        doc=pub_rec.id6,
                        participant=label,
                        event="finished",
                        detail={"dispatch_id": dres.dispatch_id},
                    )

                run_doc["candidates"] = candidates_map
                run_doc["pending_regenerations"] = pending_regens
                _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)
                _synth_dispatch.cleanup_run_worktrees(repo, run_id)

                if hard_waiting is not None:
                    return _stop_result(
                        "waiting-for-human",
                        reason=hard_waiting[0],
                        message=hard_waiting[1],
                    )
                if stage_published_ids:
                    cw = _commit_stage_if_enabled(
                        repo,
                        commit_enabled=commit_enabled,
                        set_id=set_id,
                        stage="generate",
                        record_ids=stage_published_ids,
                        companion_dir=comp,
                    )
                    if cw:
                        run_doc["warnings"].append(cw)

            # Execute split-unit generation, assembly, and integration review (R-52, R-53)
            for label, uplan in split_plans.items():
                early = _check_interrupt_or_cancel()
                if early is not None:
                    return early
                h = handles_by_label[label]
                unit_records: Dict[str, Dict[str, Any]] = {}
                unit_coverages: Dict[str, Mapping[str, Any]] = {}
                unit_failed = False
                hard_waiting_split: Optional[Tuple[str, str]] = None
                temp_doc_key = uplan.doc_id6

                for unit in uplan.units:
                    did = dispatch_id_seq.next_id()
                    u_ctx = _synth_loops.build_unit_assignment_context(
                        uplan, unit, all_obligations=obligations
                    )
                    input_hex = _synth_state.sha256_text(
                        json.dumps(
                            {
                                "brief": brief_body,
                                "unit": unit.unit_id,
                                "obligations": list(unit.obligation_ids),
                                "commit": source_commit,
                            },
                            sort_keys=True,
                        )
                    )
                    input_digest = f"sha256:{input_hex}"
                    staged_paths = None
                    if h.runner == "agy":
                        prefix = _synth_templates.synth_inputs_dir_for(did)
                        staged_paths = {
                            "brief": f"{prefix}brief.md",
                            "obligations": f"{prefix}obligations.json",
                            "packet": f"{prefix}packet.json",
                            "sources": f"{prefix}sources.json",
                        }
                    rendered = _synth_templates.render_prompt(
                        gen_stage_template,
                        run_id=run_id,
                        dispatch_id=did,
                        input_digest=input_digest,
                        source_commit=source_commit,
                        delimiter_token=delimiter_token,
                        data_blocks={
                            "brief": brief_body,
                            "obligations": obligations_text,
                            "packet": json.dumps(packet_doc, indent=2, sort_keys=True),
                            "sources": sources_block_text,
                        },
                        staged_input_paths=staged_paths,
                        variables={
                            "as_of": as_of,
                            "budget_summary": h.budget_summary_text(),
                            "unit_assignment": u_ctx,
                        },
                        runner=h.runner,
                        repo_root=repo,
                        template_dir=template_dir,
                        budget=h.budget,
                    )
                    pfname = f"{did}-generate-{label}-{unit.unit_id}.md"
                    _synth_state.atomic_write_text(
                        comp / "prompts" / pfname, rendered.text
                    )
                    req = _synth_dispatch.DispatchRequest(
                        run_id=run_id,
                        dispatch_id=did,
                        stage=gen_stage_template,
                        participant=label,
                        runner=h.runner,
                        model=h.model_id,
                        source_commit=source_commit,
                        input_digest=input_digest,
                        prompt_text=rendered.text,
                        input_files=dict(base_staged_files),
                        profile=h.profile,
                        variant=h.variant,
                        agent=h.agent,
                        prompt_filename=pfname,
                        retry_budget=retry_budget,
                        dispatch_timeout=gen_timeout,
                    )
                    dres = _synth_dispatch.run_dispatch(
                        repo,
                        rdir,
                        req,
                        companion_dir=comp,
                        dispatch_counter=dispatch_counter,
                        subprocess_launcher=subprocess_launcher,
                        oc_export_launcher=oc_export_launcher,
                        clock_fn=clock_fn,
                        sleep_fn=sleep_fn,
                        start_token_fn=start_token_fn,
                        interrupt_controller=guard.interrupt_controller,
                        install_sigint_handler=False,
                    )
                    if dres.run_state == "capped":
                        return _stop_result("capped", reason="max-dispatches")
                    if dres.run_state == "interrupted":
                        return _stop_result("interrupted", reason="sigint")
                    if dres.waiting_reason in ("leak-detected", "identity-mismatch"):
                        hard_waiting_split = (
                            dres.waiting_reason,
                            f"Unit {unit.unit_id} for {label} stopped with {dres.waiting_reason}.",
                        )
                        break
                    if (
                        not dres.ok
                        or dres.outcome is None
                        or not dres.outcome.documents
                    ):
                        unit_failed = True
                        candidates_map[label] = {
                            "participant": label,
                            "failed": True,
                            "failure_class": dres.failure_class or "unit-missing",
                            "dispatch_id": did,
                        }
                        break
                    ubody = dres.outcome.documents[0].publishable_text
                    _upath, urel, usha = _synth_loops.write_unit_output(
                        comp, doc_id6=temp_doc_key, unit_id=unit.unit_id, body=ubody
                    )
                    unit_records[unit.unit_id] = unit.to_manifest_entry(
                        path=urel,
                        sha256=usha,
                        dispatch_id=did,
                        status="published",
                    )
                    if dres.outcome.coverage:
                        unit_coverages[unit.unit_id] = dict(dres.outcome.coverage)

                if hard_waiting_split is not None:
                    return _stop_result(
                        "waiting-for-human",
                        reason=hard_waiting_split[0],
                        message=hard_waiting_split[1],
                    )
                if unit_failed:
                    continue

                expected_ob_ids = [
                    ob_id for u in uplan.units for ob_id in u.obligation_ids
                ]
                _synth_loops.write_unit_index(
                    comp,
                    run_id=run_id,
                    plan=uplan,
                    unit_records=unit_records,
                    assembled_sha256=None,
                )
                try:
                    assembled = _synth_loops.assemble_split_units(
                        comp,
                        doc_id6=temp_doc_key,
                        expected_obligation_ids=expected_ob_ids,
                        unit_coverages=unit_coverages,
                    )
                except _synth_loops.SynthLoopError as exc:
                    candidates_map[label] = {
                        "participant": label,
                        "failed": True,
                        "failure_class": exc.code,
                        "error": exc.message,
                    }
                    continue

                supersedes_id6 = pending_regens.pop(label, None)
                if total_n == 1 and not has_hidden_incumbent and kind == "spec":
                    pub_rec = _synth_state.publish_working_spec(
                        repo,
                        rdir,
                        set_id=set_id,
                        slug=base_slug,
                        title=brief_title,
                        body=assembled.body,
                        summary=f"Assembled working spec by {label}",
                        companion_dir=comp,
                        date_str=date_str,
                        assurance=mode,
                        from_spec=(
                            str(from_spec_info["id6"]) if from_spec_info else None
                        ),
                        actor_model=h.model_id,
                        actor_variant=h.variant,
                        run_id=run_id,
                    )
                    run_doc["working_doc_id6"] = pub_rec.id6
                    run_doc["working_doc_type"] = pub_rec.record_type
                    run_doc["working_doc_coverage"] = dict(assembled.coverage)
                elif total_n == 1 and not has_hidden_incumbent and kind == "research":
                    pub_rec = _synth_research.stage_research_findings(
                        repo,
                        rdir,
                        set_id=set_id,
                        slug=base_slug,
                        summary=f"Assembled research findings by {label}",
                        body=assembled.body,
                        companion_dir=comp,
                        stage="generate",
                        participant_count=1,
                        has_incumbent=False,
                        participant=label,
                        ace=h.effective_ace,
                        model=h.model_token,
                        identity_class="unobservable",
                        isolation=h.effective_isolation,
                        assurance=mode,
                        date_str=date_str,
                        actor_model=h.model_id,
                        actor_variant=h.variant,
                        run_id=run_id,
                    )
                    run_doc["working_doc_id6"] = pub_rec.id6
                    run_doc["working_doc_type"] = pub_rec.record_type
                    run_doc["working_doc_coverage"] = dict(assembled.coverage)
                else:
                    pub_rec = _synth_state.publish_research_record(
                        repo,
                        rdir,
                        set_id=set_id,
                        kind="source-draft",
                        slug=base_slug,
                        summary=f"Assembled candidate by {label}",
                        body=assembled.body,
                        run_role="candidate",
                        run_kind=kind,
                        participant=label,
                        ace=h.effective_ace,
                        model=h.model_token,
                        identity_class="unobservable",
                        isolation=h.effective_isolation,
                        assurance=mode,
                        supersedes=supersedes_id6,
                        date_str=date_str,
                        companion_dir=comp,
                        target_status="active",
                        actor_model=h.model_id,
                        actor_variant=h.variant,
                        run_id=run_id,
                    )

                run_doc.setdefault("records", {})[pub_rec.id6] = pub_rec.to_dict()
                int_res = _synth_loops.run_integration_review(
                    repo,
                    rdir,
                    companion_dir=comp,
                    set_id=set_id,
                    base_slug=base_slug,
                    doc_id6=pub_rec.id6,
                    assembled_body=assembled.body,
                    unit_index_path=assembled.unit_index_path,
                    brief_text=brief_body,
                    obligations=obligations,
                    source_commit=source_commit,
                    author=h,
                    refine_cap=refine_cap,
                    participant_count=total_n,
                    mode=mode,
                    initial_coverage=assembled.coverage,
                    ledger=ledger,
                    dispatch_counter=dispatch_counter,
                    wall_clock=wall_clock,
                    dispatch_id_seq=dispatch_id_seq,
                    retry_budget=retry_budget,
                    delimiter_token=delimiter_token,
                    template_dir=template_dir,
                    subprocess_launcher=subprocess_launcher,
                    oc_export_launcher=oc_export_launcher,
                    clock_fn=clock_fn,
                    sleep_fn=sleep_fn,
                    start_token_fn=start_token_fn,
                    interrupt_controller=guard.interrupt_controller,
                    install_sigint_handler=False,
                    run_id=run_id,
                )
                if int_res.run_state in ("capped", "interrupted", "waiting-for-human"):
                    return _stop_result(int_res.run_state, reason=int_res.stop_reason)

                candidates_map[label] = {
                    "id6": pub_rec.id6,
                    "participant": label,
                    "record_type": pub_rec.record_type,
                    "path": pub_rec.rel_path,
                    "revision": int_res.final_revision,
                    "rev0_sha256": pub_rec.body_sha256,
                    "body_sha256": _synth_state.sha256_text(int_res.final_body),
                    "coverage": int_res.final_coverage,
                    "ace": h.effective_ace,
                    "model": h.model_token,
                    "model_id": h.model_id,
                    "identity_class": "unobservable",
                    "identity_supplied": True,
                    "isolation": h.effective_isolation,
                    "independence": _synth_dispatch.format_independence_label(
                        "independent", h.effective_isolation
                    ),
                    "supersedes": supersedes_id6,
                    "failed": False,
                    "rejected": False,
                }
                if int_res.assessment_id6:
                    run_doc["assessments"].setdefault(pub_rec.id6, []).append(
                        {
                            "id6": int_res.assessment_id6,
                            "reviewer_label": label,
                        }
                    )

            run_doc["candidates"] = candidates_map
            run_doc["pending_regenerations"] = pending_regens
            run_doc["generation_completed"] = True
            _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)

        # ---- Generation Barrier & Reduced Participation (R-49) ----
        surviving_labels = [
            lbl
            for lbl in roster_labels
            if isinstance(candidates_map.get(lbl), Mapping)
            and candidates_map[lbl].get("id6")
            and not candidates_map[lbl].get("failed")
            and not candidates_map[lbl].get("rejected")
        ]
        # Also include imported candidates whose labels might not be in roster_labels
        for lbl, cinfo in candidates_map.items():
            if (
                lbl not in surviving_labels
                and isinstance(cinfo, Mapping)
                and cinfo.get("id6")
                and not cinfo.get("failed")
                and not cinfo.get("rejected")
            ):
                surviving_labels.append(lbl)

        k_surviving = len(surviving_labels)
        run_doc["participation"] = f"{k_surviving} of {total_n}"
        run_doc["generation_completed"] = True

        if k_surviving == 0:
            # Always stop even under --allow-reduced (R-49, AC-32b)
            return _stop_result(
                "waiting-for-human",
                reason="reduced-participation",
                extra_event={"surviving": 0, "total": total_n},
                message="Zero participants produced a usable candidate.",
            )
        if k_surviving < total_n and not (
            allow_reduced or bool(run_doc.get("continue_reduced_confirmed"))
        ):
            return _stop_result(
                "waiting-for-human",
                reason="reduced-participation",
                extra_event={
                    "surviving": k_surviving,
                    "total": total_n,
                    "surviving_labels": surviving_labels,
                },
                message=(
                    f"Reduced participation ({k_surviving} of {total_n} candidates available); "
                    "confirm with resume --continue-reduced."
                ),
            )

    # Refresh surviving candidates list (also used when entering at refine or synthesize)
    candidates_map = dict(run_doc.get("candidates") or {})
    surviving_labels = [
        lbl
        for lbl in roster_labels
        if isinstance(candidates_map.get(lbl), Mapping)
        and candidates_map[lbl].get("id6")
        and not candidates_map[lbl].get("failed")
        and not candidates_map[lbl].get("rejected")
    ]
    for lbl, cinfo in candidates_map.items():
        if (
            lbl not in surviving_labels
            and isinstance(cinfo, Mapping)
            and cinfo.get("id6")
            and not cinfo.get("failed")
            and not cinfo.get("rejected")
        ):
            surviving_labels.append(lbl)

    total_sources_count = len(surviving_labels) + (1 if has_hidden_incumbent else 0)
    needs_synthesis = total_sources_count >= 2

    # ==============================================================================================
    # STAGE 2 (Research only): Pre-reconciliation citation check (R-114)
    # ==============================================================================================
    citation_verdicts: Dict[str, str] = dict(run_doc.get("citation_verdicts") or {})
    if kind == "research" and not run_doc.get("pre_citation_check_done"):
        early = _check_interrupt_or_cancel()
        if early is not None:
            return early
        all_cand_claims: List[Dict[str, Any]] = []
        all_cand_sources: List[Dict[str, Any]] = []
        for lbl in surviving_labels:
            cled = candidates_map[lbl].get("claims_ledger")
            if isinstance(cled, Mapping):
                all_cand_claims.extend(
                    c for c in (cled.get("claims") or []) if isinstance(c, Mapping)
                )
                all_cand_sources.extend(
                    s for s in (cled.get("sources") or []) if isinstance(s, Mapping)
                )
        if all_cand_claims and all_cand_sources:
            roles_cfg = cfg.get("roles") or {}
            verify_lbl = str(
                roles_cfg.get("verify")
                or roles_cfg.get("synth-refine")
                or roles_cfg.get("synth_refine")
                or surviving_labels[0]
            )
            verify_handle = handles_by_label.get(verify_lbl) or handles[0]
            citation_verdicts, stop_pair = _run_research_citation_check(
                repo_root=repo,
                run_dir=rdir,
                run_doc=run_doc,
                companion_dir=comp,
                phase="pre-reconciliation",
                claims=all_cand_claims,
                sources=all_cand_sources,
                verify_handle=verify_handle,
                brief_body=brief_body,
                obligations=obligations,
                source_commit=source_commit,
                mode=mode,
                has_web_access=has_web_access,
                existing_verdicts=citation_verdicts,
                dispatch_counter=dispatch_counter,
                wall_clock=wall_clock,
                dispatch_id_seq=dispatch_id_seq,
                retry_budget=retry_budget,
                delimiter_token=delimiter_token,
                template_dir=template_dir,
                subprocess_launcher=subprocess_launcher,
                oc_export_launcher=oc_export_launcher,
                clock_fn=clock_fn,
                sleep_fn=sleep_fn,
                start_token_fn=start_token_fn,
                interrupt_controller=guard.interrupt_controller,
                progress_fn=progress_fn,
            )
            if stop_pair is not None:
                return _stop_result(stop_pair[0], reason=stop_pair[1])
            run_doc["citation_verdicts"] = citation_verdicts
        run_doc["pre_citation_check_done"] = True
        _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)

    # ==============================================================================================
    # STAGE 3: CANDIDATE REFINE LOOPS (only when sources >= 2 and refine_cap > 0)
    # ==============================================================================================
    if (
        start_from_stage in ("generate", "refine")
        and needs_synthesis
        and refine_cap > 0
    ):
        early = _check_interrupt_or_cancel()
        if early is not None:
            return early

        cand_doc_ids = [str(candidates_map[lbl]["id6"]) for lbl in surviving_labels]
        modified = _check_published_digests(
            repo, run_doc, cand_doc_ids, companion_dir=comp
        )
        if modified:
            run_doc["modified_artifacts"] = modified
            return _stop_result(
                "waiting-for-human",
                reason="artifact-modified",
                extra_event={"modified": modified},
                message=f"Candidate file(s) modified outside synth: {', '.join(m['id6'] for m in modified)}",
            )

        roles_cfg = cfg.get("roles") or {}
        explicit_refine_role = roles_cfg.get("explicit_refine_role")

        for lbl in surviving_labels:
            early = _check_interrupt_or_cancel()
            if early is not None:
                return early
            cinfo = candidates_map[lbl]
            cid6 = str(cinfo["id6"])
            existing_loop = run_doc["loops"].get(cid6)
            if (
                isinstance(existing_loop, Mapping)
                and existing_loop.get("done")
                and not existing_loop.get("stale")
            ):
                continue

            author_h = handles_by_label.get(lbl) or handles[0]
            reviewer_lbl, cand_ind_base = _synth_loops.select_candidate_reviewer(
                lbl,
                roster_labels,
                available_labels=surviving_labels,
                mode=mode,
                review_mode=review_mode,
                refine_role_override=(
                    str(explicit_refine_role) if explicit_refine_role else None
                ),
            )
            reviewer_h = handles_by_label.get(reviewer_lbl) or author_h
            cur_body = _read_record_current_body(repo, cid6, comp) or ""
            cur_rev = int(cinfo.get("revision", 0))

            loop_res = _synth_loops.run_refinement_loop(
                repo,
                rdir,
                companion_dir=comp,
                set_id=set_id,
                base_slug=base_slug,
                doc_id6=cid6,
                doc_kind=kind,
                is_working_document=False,
                initial_body=cur_body,
                initial_revision=cur_rev,
                initial_coverage=cinfo.get("coverage"),
                brief_text=brief_body,
                brief_path=brief_path_rel,
                obligations=obligations,
                source_commit=source_commit,
                author=author_h,
                reviewer=reviewer_h,
                cap=refine_cap,
                mode=mode,
                independence_base=cand_ind_base,
                ledger=ledger,
                dispatch_counter=dispatch_counter,
                wall_clock=wall_clock,
                dispatch_id_seq=dispatch_id_seq,
                retry_budget=retry_budget,
                delimiter_token=delimiter_token,
                template_dir=template_dir,
                subprocess_launcher=subprocess_launcher,
                oc_export_launcher=oc_export_launcher,
                clock_fn=clock_fn,
                sleep_fn=sleep_fn,
                start_token_fn=start_token_fn,
                interrupt_controller=guard.interrupt_controller,
                install_sigint_handler=False,
                run_id=run_id,
            )
            cinfo["revision"] = loop_res.final_revision
            cinfo["body_sha256"] = _synth_state.sha256_text(loop_res.final_body)
            cinfo["coverage"] = loop_res.final_coverage
            cinfo["independence"] = loop_res.independence_label
            if cid6 in run_doc.get("records", {}):
                run_doc["records"][cid6]["revision"] = loop_res.final_revision
                run_doc["records"][cid6]["body_sha256"] = cinfo["body_sha256"]
            if loop_res.assessment_id6:
                run_doc["assessments"].setdefault(cid6, []).append(
                    {
                        "id6": loop_res.assessment_id6,
                        "reviewer_label": reviewer_lbl,
                    }
                )
            run_doc["loops"][cid6] = {
                **loop_res.to_dict(),
                "done": loop_res.run_state is None,
                "stale": False,
            }
            ledger.save(comp)
            _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)
            _synth_dispatch.cleanup_run_worktrees(repo, run_id)

            if loop_res.run_state in ("capped", "interrupted", "waiting-for-human"):
                return _stop_result(
                    loop_res.run_state,
                    reason=loop_res.stop_reason,
                    message=f"Candidate {cid6} refinement stopped in {loop_res.run_state}.",
                )
            _commit_stage_if_enabled(
                repo,
                commit_enabled=commit_enabled,
                set_id=set_id,
                stage=f"refine-{lbl}",
                record_ids=[cid6]
                + ([loop_res.assessment_id6] if loop_res.assessment_id6 else []),
                companion_dir=comp,
            )

    # ==============================================================================================
    # STAGE 4: --gates each Pre-Synthesize Gate (R-120, AC-102)
    # ==============================================================================================
    if gates == "each" and needs_synthesis and not run_doc.get("synthesis_completed"):
        cand_doc_ids = [str(candidates_map[lbl]["id6"]) for lbl in surviving_labels]
        accepted_gates: Dict[str, Any] = dict(
            run_doc.get("stage_gates", {}).get("before-synthesize") or {}
        )
        pending_gate_docs = [
            cid
            for cid in cand_doc_ids
            if cid not in accepted_gates
            or accepted_gates[cid].get("revision")
            != int(
                next(
                    (
                        c.get("revision", 0)
                        for c in candidates_map.values()
                        if c.get("id6") == cid
                    ),
                    0,
                )
            )
        ]
        if pending_gate_docs:
            run_doc["active_stage_gate"] = {
                "gate": "before-synthesize",
                "pending_docs": pending_gate_docs,
                "all_docs": cand_doc_ids,
            }
            return _stop_result(
                "waiting-for-human",
                reason="stage-gate",
                extra_event={
                    "gate": "before-synthesize",
                    "pending_docs": pending_gate_docs,
                },
                extra_data={
                    "stage_gate": {
                        "gate": "before-synthesize",
                        "pending_docs": pending_gate_docs,
                    }
                },
                message=f"Stage gate before synthesize awaiting acceptance for: {', '.join(pending_gate_docs)}",
            )
        run_doc["active_stage_gate"] = None

    # ==============================================================================================
    # STAGE 5: SYNTHESIZE (or Single-Survivor Working Document Creation, R-40, R-60, R-61)
    # ==============================================================================================
    early = _check_interrupt_or_cancel()
    if early is not None:
        return early

    # Verify candidate digests before synthesis or single-survivor working-doc creation (R-87)
    cand_doc_ids = [str(candidates_map[lbl]["id6"]) for lbl in surviving_labels]
    if not run_doc.get("synthesis_completed"):
        modified = _check_published_digests(
            repo, run_doc, cand_doc_ids, companion_dir=comp
        )
        if modified:
            run_doc["modified_artifacts"] = modified
            return _stop_result(
                "waiting-for-human",
                reason="artifact-modified",
                extra_event={"modified": modified},
                message=f"Candidate file(s) modified outside synth: {', '.join(m['id6'] for m in modified)}",
            )

    synth_result_label_map: Optional[_synth_synthesis.BlindLabelMap] = None
    restored_matrix_rows: List[Dict[str, Any]] = list(
        run_doc.get("restored_matrix") or []
    )
    matrix_body_text = ""
    if (comp / "matrix.md").is_file():
        matrix_body_text = (comp / "matrix.md").read_text(encoding="utf-8")

    if not needs_synthesis:
        # Single source: N == 1 without incumbent, OR N >= 2 dropped to 1 survivor (R-61)
        sole_label = surviving_labels[0]
        sole_info = candidates_map[sole_label]
        sole_id6 = str(sole_info["id6"])
        sole_body = _read_record_current_body(repo, sole_id6, comp) or ""
        sole_h = handles_by_label.get(sole_label) or handles[0]

        if not run_doc.get("working_doc_id6"):
            # Single-survivor fallback (R-61): create working spec / findings from survivor's last revision
            if kind == "spec":
                wpub = _synth_state.publish_working_spec(
                    repo,
                    rdir,
                    set_id=set_id,
                    slug=base_slug,
                    title=brief_title,
                    body=sole_body,
                    summary=f"Working spec promoted from sole survivor {sole_id6} ({run_doc['participation']})",
                    companion_dir=comp,
                    date_str=date_str,
                    assurance=mode,
                    from_spec=(str(from_spec_info["id6"]) if from_spec_info else None),
                    actor_model=sole_h.model_id,
                    actor_variant=sole_h.variant,
                    run_id=run_id,
                )
            else:
                wpub = _synth_research.stage_research_findings(
                    repo,
                    rdir,
                    set_id=set_id,
                    slug=base_slug,
                    summary=f"Research findings promoted from sole survivor {sole_id6} ({run_doc['participation']})",
                    body=sole_body,
                    companion_dir=comp,
                    stage="single-survivor",
                    participant_count=total_n,
                    has_incumbent=False,
                    participant=sole_label,
                    ace=sole_h.effective_ace,
                    model=sole_h.model_token,
                    identity_class=str(
                        sole_info.get("identity_class") or "unobservable"
                    ),
                    isolation=sole_h.effective_isolation,
                    assurance=mode,
                    date_str=date_str,
                    actor_model=sole_h.model_id,
                    actor_variant=sole_h.variant,
                    run_id=run_id,
                )
            run_doc["working_doc_id6"] = wpub.id6
            run_doc["working_doc_type"] = wpub.record_type
            run_doc["working_doc_coverage"] = sole_info.get("coverage")
            run_doc.setdefault("records", {})[wpub.id6] = wpub.to_dict()
            _commit_stage_if_enabled(
                repo,
                commit_enabled=commit_enabled,
                set_id=set_id,
                stage="single-survivor",
                record_ids=[wpub.id6],
                companion_dir=comp,
            )

        # For single-source research runs, merge & cap claims ledger before synth-refine
        if kind == "research" and not run_doc.get("claims_merged"):
            cled = sole_info.get("claims_ledger")
            if isinstance(cled, Mapping):
                v_led = _synth_research.ValidatedCandidateLedger(
                    candidate=sole_label,
                    as_of=as_of,
                    claims=tuple(cled.get("claims") or ()),
                    sources=tuple(cled.get("sources") or ()),
                    after_as_of_source_ids=tuple(
                        cled.get("after_as_of_source_ids") or ()
                    ),
                )
                merged_ledger = _synth_research.merge_claims_ledger(
                    {sole_label: v_led},
                    as_of=as_of,
                    citation_verdicts=citation_verdicts,
                    run_id=run_id,
                )
                cand_max = {
                    str(c.get("id")): str(c.get("confidence", "low"))
                    for c in v_led.claims
                    if isinstance(c, Mapping) and c.get("id")
                }
                snapshot = _synth_research.capture_last_checked_snapshot(
                    merged_ledger, citation_verdicts
                )
                cap_res = _synth_research.enforce_confidence_caps(
                    merged_ledger, citation_verdicts, cand_max, snapshot
                )
                _synth_research.write_claims_ledger(comp, cap_res.claims_ledger)
                run_doc["candidate_max_confidence"] = cand_max
                run_doc["last_checked_snapshot"] = snapshot
            run_doc["claims_merged"] = True

        run_doc["synthesis_completed"] = True
        _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)
    elif not run_doc.get("synthesis_completed") or run_doc.get("synthesis_stale"):
        # Multi-source synthesis (sources >= 2)
        sources_list: List[_synth_synthesis.SynthesisSource] = []
        for lbl in surviving_labels:
            cinfo = candidates_map[lbl]
            cid6 = str(cinfo["id6"])
            cbody = _read_record_current_body(repo, cid6, comp) or ""
            c_assessments: List[_synth_synthesis.SourceAssessment] = []
            for aentry in run_doc.get("assessments", {}).get(cid6) or []:
                aid6 = str(aentry.get("id6") or "")
                rlbl = str(aentry.get("reviewer_label") or lbl)
                rh = handles_by_label.get(rlbl)
                abody = _read_record_current_body(repo, aid6, comp) or ""
                if abody:
                    c_assessments.append(
                        _synth_synthesis.SourceAssessment(
                            body=abody,
                            reviewer_label=rlbl,
                            reviewer_ace=rh.effective_ace if rh else None,
                            reviewer_model_token=rh.model_token if rh else None,
                            reviewer_model_id=rh.model_id if rh else None,
                            reviewer_identity_class="unobservable",
                        )
                    )
            sources_list.append(
                _synth_synthesis.SynthesisSource(
                    doc_id6=cid6,
                    source_kind="candidate",
                    revision=int(cinfo.get("revision", 0)),
                    body=cbody,
                    rev0_sha256=str(
                        cinfo.get("rev0_sha256") or _synth_state.sha256_text(cbody)
                    ),
                    participant_label=lbl,
                    ace=cinfo.get("ace"),
                    model_token=cinfo.get("model"),
                    model_id=cinfo.get("model_id"),
                    identity_class=str(cinfo.get("identity_class") or "unknown"),
                    isolation=str(cinfo.get("isolation") or "enforced"),
                    independence=str(cinfo.get("independence") or "independent"),
                    filename=Path(str(cinfo.get("path") or "")).name or None,
                    assessments=tuple(c_assessments),
                )
            )

        if has_hidden_incumbent and from_spec_info:
            inc_path = repo / str(from_spec_info["path"])
            inc_body = (
                _synth_synthesis.strip_yaml_frontmatter(
                    inc_path.read_text(encoding="utf-8")
                )
                if inc_path.is_file()
                else ""
            )
            sources_list.append(
                _synth_synthesis.SynthesisSource(
                    doc_id6=str(from_spec_info["id6"]),
                    source_kind="incumbent",
                    revision=0,
                    body=inc_body,
                    rev0_sha256=str(from_spec_info["sha256"]),
                    participant_label=None,
                    ace=None,
                    model_token=None,
                    model_id=None,
                    identity_class="unknown",
                    isolation="enforced",
                    independence="incumbent",
                    filename=inc_path.name,
                )
            )

        roles_cfg = cfg.get("roles") or {}
        synthesizers_cfg = tuple(
            str(s).strip() for s in (cfg.get("synthesizers") or ()) if str(s).strip()
        )
        claims_text_for_synth: Optional[str] = None
        cand_ledgers: List[_synth_research.ValidatedCandidateLedger] = []
        if kind == "research":
            for lbl in surviving_labels:
                cled = candidates_map[lbl].get("claims_ledger")
                if isinstance(cled, Mapping):
                    cand_ledgers.append(
                        _synth_research.ValidatedCandidateLedger(
                            candidate=lbl,
                            as_of=as_of,
                            claims=tuple(cled.get("claims") or ()),
                            sources=tuple(cled.get("sources") or ()),
                            after_as_of_source_ids=tuple(
                                cled.get("after_as_of_source_ids") or ()
                            ),
                        )
                    )
            if cand_ledgers:
                claims_text_for_synth = json.dumps(
                    {
                        "candidate_ledgers": [cl.to_dict() for cl in cand_ledgers],
                        "pre_citation_verdicts": citation_verdicts,
                    },
                    indent=2,
                    sort_keys=True,
                )

        run_doc["synthesize_launched"] = True
        _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)

        if len(synthesizers_cfg) >= 2:
            # ---- Multi-synthesizer path (backlog 12sej-sef30) ----
            synth_handles = [
                handles_by_label[lbl]
                for lbl in synthesizers_cfg
                if lbl in handles_by_label
            ]
            pending_alt_regens: Dict[str, str] = dict(
                run_doc.get("pending_alt_regenerations") or {}
            )

            # Reconstruct already-published non-rejected alternatives from run_doc and replayed events
            existing_alts: Dict[str, _synth_synthesis.AlternativeSynthesis] = {}
            replayed_now, _ = _replay_effective_state(rdir, fail_closed_state=False)
            alt_candidates_meta: Dict[str, Dict[str, Any]] = {}
            raw_alt_map = run_doc.get("alternative_syntheses")
            if isinstance(raw_alt_map, Mapping):
                for lbl, ainfo in raw_alt_map.items():
                    if isinstance(ainfo, Mapping):
                        alt_candidates_meta[str(lbl)] = dict(ainfo)
            elif isinstance(raw_alt_map, Sequence) and not isinstance(
                raw_alt_map, (str, bytes)
            ):
                for ainfo in raw_alt_map:
                    if isinstance(ainfo, Mapping) and ainfo.get("participant"):
                        alt_candidates_meta[str(ainfo["participant"])] = dict(ainfo)

            # Also pick up alternatives recorded in events.jsonl if crash occurred before run.json save
            if replayed_now.valid:
                records_map_now = run_doc.get("records") or {}
                for rid, rinfo in replayed_now.records.items():
                    if rinfo.get("run_role") != "alternative-synthesis":
                        continue
                    if (
                        rinfo.get("status") == "archive"
                        or rinfo.get("outcome") == "rejected"
                    ):
                        continue
                    rec_entry = records_map_now.get(rid)
                    if isinstance(rec_entry, Mapping) and (
                        rec_entry.get("status") == "archive"
                        or rec_entry.get("outcome") == "rejected"
                    ):
                        continue
                    part = str(rinfo.get("participant") or "")
                    if not part or part not in synthesizers_cfg:
                        continue
                    existing_meta = alt_candidates_meta.get(part)
                    if (
                        not isinstance(existing_meta, Mapping)
                        or not existing_meta.get("id6")
                        or existing_meta.get("rejected")
                    ):
                        alt_candidates_meta[part] = {
                            "id6": rid,
                            "participant": part,
                            "rejected": False,
                            "failed": False,
                        }

            failed_skip_synths: List[str] = []
            for lbl in synthesizers_cfg:
                if lbl in pending_alt_regens:
                    continue
                ainfo = alt_candidates_meta.get(lbl)
                if not isinstance(ainfo, Mapping):
                    continue
                if ainfo.get("rejected"):
                    continue
                if ainfo.get("failed"):
                    if not retry_stage_budget:
                        failed_skip_synths.append(lbl)
                    continue
                aid6 = str(ainfo.get("id6") or "").strip()
                if not aid6:
                    continue
                rec_entry = (run_doc.get("records") or {}).get(aid6)
                if isinstance(rec_entry, Mapping) and (
                    rec_entry.get("status") == "archive"
                    or rec_entry.get("outcome") == "rejected"
                ):
                    continue
                fallback_body = _read_record_current_body(repo, aid6, comp)
                loaded_alt = _synth_synthesis.load_alternative_synthesis_from_disk(
                    comp, aid6, fallback_body=fallback_body
                )
                if loaded_alt is not None:
                    existing_alts[lbl] = loaded_alt
                    run_doc.setdefault("alternative_syntheses", {})[lbl] = (
                        loaded_alt.to_metadata_dict()
                    )

            def _on_alt_published(alt: _synth_synthesis.AlternativeSynthesis) -> None:
                alt_dict = run_doc.setdefault("alternative_syntheses", {})
                if isinstance(alt_dict, dict):
                    alt_dict[alt.participant] = alt.to_metadata_dict()
                if alt.record is not None:
                    run_doc.setdefault("records", {})[alt.id6] = alt.record.to_dict()
                pending_alt_regens.pop(alt.participant, None)
                run_doc["pending_alt_regenerations"] = dict(pending_alt_regens)
                _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)
                _emit_progress(
                    progress_fn,
                    run_id=run_id,
                    stage="synthesize",
                    doc=alt.id6,
                    participant=alt.participant,
                    event="alternative-published",
                )

            _emit_progress(
                progress_fn,
                run_id=run_id,
                stage="synthesize",
                event="started",
                detail={"synthesizers": list(synthesizers_cfg)},
            )
            try:
                mres = _synth_synthesis.run_alternative_syntheses(
                    repo,
                    rdir,
                    companion_dir=comp,
                    set_id=set_id,
                    base_slug=base_slug,
                    kind=kind,
                    sources=sources_list,
                    synthesizers=synth_handles,
                    permitted_budgets=permitted_budgets,
                    all_participants=handles,
                    brief_text=brief_body,
                    obligations=obligations,
                    source_commit=source_commit,
                    as_of=as_of,
                    mode=mode,
                    date_str=date_str,
                    claims_text=claims_text_for_synth,
                    concurrency=concurrency,
                    existing_alternatives=existing_alts,
                    skip_participants=failed_skip_synths,
                    supersedes_by_participant=pending_alt_regens,
                    on_alternative_published=_on_alt_published,
                    dispatch_counter=dispatch_counter,
                    wall_clock=wall_clock,
                    dispatch_id_seq=dispatch_id_seq,
                    retry_budget=retry_budget,
                    delimiter_token=delimiter_token,
                    template_dir=template_dir,
                    subprocess_launcher=subprocess_launcher,
                    oc_export_launcher=oc_export_launcher,
                    clock_fn=clock_fn,
                    sleep_fn=sleep_fn,
                    start_token_fn=start_token_fn,
                    interrupt_controller=guard.interrupt_controller,
                    install_sigint_handler=False,
                    run_id=run_id,
                )
            except _synth_loops.SynthLoopError as exc:
                _synth_dispatch.cleanup_run_worktrees(repo, run_id)
                if exc.code == "context-overflow":
                    return _stop_result(
                        "waiting-for-human",
                        reason="context-overflow",
                        extra_event=exc.detail,
                        message=exc.message,
                    )
                raise
            except _synth_synthesis.SynthSynthesisError as exc:
                _synth_dispatch.cleanup_run_worktrees(repo, run_id)
                if exc.code == "max-seconds":
                    return _stop_result(
                        "capped", reason="max-seconds", message=exc.message
                    )
                if exc.code == "max-dispatches":
                    return _stop_result(
                        "capped", reason="max-dispatches", message=exc.message
                    )
                if exc.code in ("leak-detected", "identity-mismatch"):
                    return _stop_result(
                        "waiting-for-human", reason=exc.code, message=exc.message
                    )
                return _stop_result(
                    "waiting-for-human",
                    reason="stage-failed",
                    extra_event={"stage": "synthesize", "error": exc.code},
                    message=exc.message,
                )

            _synth_dispatch.cleanup_run_worktrees(repo, run_id)
            early = _check_interrupt_or_cancel()
            if early is not None:
                return early

            if mres.interrupted:
                return _stop_result(
                    "interrupted",
                    reason="sigint",
                    message=f"Run {run_id} interrupted during multi-synthesizer execution.",
                )
            if mres.capped:
                return _stop_result(
                    "capped",
                    reason=mres.waiting_reason or "max-dispatches",
                    message=f"Run {run_id} reached cap during multi-synthesizer execution.",
                )
            if mres.waiting_reason in ("leak-detected", "identity-mismatch"):
                return _stop_result(
                    "waiting-for-human",
                    reason=mres.waiting_reason,
                    message=f"Alternative synthesis stopped with {mres.waiting_reason}.",
                )

            # Record any synthesizer failures into alternative_syntheses metadata
            for flbl, finfo in mres.failed_synthesizers.items():
                run_doc.setdefault("alternative_syntheses", {})[flbl] = {
                    "participant": flbl,
                    "failed": True,
                    "rejected": False,
                    **dict(finfo),
                }
            _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)

            surviving_alts = list(mres.alternatives)
            expected_synth_count = len(synthesizers_cfg)
            if len(surviving_alts) == 0:
                return _stop_result(
                    "waiting-for-human",
                    reason="stage-failed",
                    extra_event={
                        "stage": "synthesize",
                        "failed_synthesizers": dict(mres.failed_synthesizers),
                    },
                    message="All named synthesizers failed to produce a valid alternative synthesis.",
                )

            if len(surviving_alts) < expected_synth_count:
                red_warn = f"reduced-synthesizers:{len(surviving_alts)}-of-{expected_synth_count}"
                if red_warn not in run_doc["warnings"]:
                    run_doc["warnings"].append(red_warn)
                if not (
                    allow_reduced or bool(run_doc.get("continue_reduced_confirmed"))
                ):
                    return _stop_result(
                        "waiting-for-human",
                        reason="reduced-participation",
                        extra_event={
                            "stage": "synthesize",
                            "surviving_synthesizers": [
                                a.participant for a in surviving_alts
                            ],
                            "expected_synthesizers": list(synthesizers_cfg),
                        },
                        message=(
                            f"Reduced synthesizer participation ({len(surviving_alts)} of "
                            f"{expected_synth_count} alternative syntheses succeeded); "
                            "confirm with resume --continue-reduced."
                        ),
                    )

            # Determine selection decision (sole survivor, existing decision, auto selector, or human pause)
            sel_decision: Optional[_synth_synthesis.SelectionDecision] = None
            selected_alt: Optional[_synth_synthesis.AlternativeSynthesis] = None
            surv_by_id6 = {a.id6: a for a in surviving_alts}

            if len(surviving_alts) == 1:
                selected_alt = surviving_alts[0]
                sel_decision = _synth_synthesis.SelectionDecision(
                    selected_id6=selected_alt.id6,
                    selected_participant=selected_alt.participant,
                    selected_blind_label=None,
                    rationale=(
                        f"Sole surviving alternative synthesis ({selected_alt.participant}) "
                        "selected under reduced participation."
                    ),
                    mode="sole-survivor",
                    needs="none",
                )
                run_doc["synthesis_selection"] = sel_decision.to_dict()
                _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)
            else:
                existing_sel = run_doc.get("synthesis_selection")
                if (
                    isinstance(existing_sel, Mapping)
                    and existing_sel.get("selected_id6")
                    and str(existing_sel["selected_id6"]) in surv_by_id6
                ):
                    selected_alt = surv_by_id6[str(existing_sel["selected_id6"])]
                    sel_decision = _synth_synthesis.SelectionDecision(
                        selected_id6=selected_alt.id6,
                        selected_participant=selected_alt.participant,
                        selected_blind_label=(
                            str(existing_sel["selected_blind_label"])
                            if existing_sel.get("selected_blind_label")
                            else None
                        ),
                        rationale=str(existing_sel.get("rationale") or ""),
                        mode=str(existing_sel.get("mode") or "maintainer"),
                        needs="none",
                        recommendation_blind_label=(
                            str(existing_sel["recommendation_blind_label"])
                            if existing_sel.get("recommendation_blind_label")
                            else None
                        ),
                        recommendation_id6=(
                            str(existing_sel["recommendation_id6"])
                            if existing_sel.get("recommendation_id6")
                            else None
                        ),
                        unselected_notes=tuple(
                            dict(n)
                            for n in (existing_sel.get("unselected_notes") or ())
                            if isinstance(n, Mapping)
                        ),
                        selector_label=(
                            str(existing_sel["selector_label"])
                            if existing_sel.get("selector_label")
                            else None
                        ),
                        selector_ace=(
                            str(existing_sel["selector_ace"])
                            if existing_sel.get("selector_ace")
                            else None
                        ),
                        selector_model_token=(
                            str(existing_sel["selector_model_token"])
                            if existing_sel.get("selector_model_token")
                            else None
                        ),
                        selector_identity_class=(
                            str(existing_sel["selector_identity_class"])
                            if existing_sel.get("selector_identity_class")
                            else None
                        ),
                        selector_isolation=(
                            str(existing_sel["selector_isolation"])
                            if existing_sel.get("selector_isolation")
                            else None
                        ),
                        assessment_id6=(
                            str(existing_sel["assessment_id6"])
                            if existing_sel.get("assessment_id6")
                            else None
                        ),
                        dispatch_id=(
                            str(existing_sel["dispatch_id"])
                            if existing_sel.get("dispatch_id")
                            else None
                        ),
                    )
                else:
                    selection_mode = str(cfg.get("selection_mode") or "auto")
                    select_lbl_raw = roles_cfg.get("select")
                    select_lbl = (
                        str(select_lbl_raw).strip()
                        if isinstance(select_lbl_raw, str) and select_lbl_raw.strip()
                        else None
                    )
                    selector_h = (
                        handles_by_label.get(select_lbl) if select_lbl else None
                    )
                    already_escalated = (
                        isinstance(existing_sel, Mapping)
                        and existing_sel.get("assessment_id6")
                        and existing_sel.get("needs") == "maintainer"
                    )

                    if (
                        selection_mode == "auto"
                        and selector_h is not None
                        and gates != "each"
                        and not already_escalated
                    ):
                        _emit_progress(
                            progress_fn,
                            run_id=run_id,
                            stage="select-synthesis",
                            participant=selector_h.label,
                            event="started",
                        )
                        try:
                            sel_decision = _synth_synthesis.run_synthesis_selector(
                                repo,
                                rdir,
                                companion_dir=comp,
                                set_id=set_id,
                                base_slug=base_slug,
                                kind=kind,
                                alternatives=surviving_alts,
                                selector=selector_h,
                                permitted_budgets=permitted_budgets,
                                all_participants=handles,
                                brief_text=brief_body,
                                obligations=obligations,
                                source_commit=source_commit,
                                mode=mode,
                                date_str=date_str,
                                dispatch_counter=dispatch_counter,
                                wall_clock=wall_clock,
                                dispatch_id_seq=dispatch_id_seq,
                                retry_budget=retry_budget,
                                delimiter_token=delimiter_token,
                                template_dir=template_dir,
                                subprocess_launcher=subprocess_launcher,
                                oc_export_launcher=oc_export_launcher,
                                clock_fn=clock_fn,
                                sleep_fn=sleep_fn,
                                start_token_fn=start_token_fn,
                                interrupt_controller=guard.interrupt_controller,
                                install_sigint_handler=False,
                                run_id=run_id,
                            )
                        except _synth_loops.SynthLoopError as exc:
                            _synth_dispatch.cleanup_run_worktrees(repo, run_id)
                            if exc.code == "context-overflow":
                                return _stop_result(
                                    "waiting-for-human",
                                    reason="context-overflow",
                                    extra_event=exc.detail,
                                    message=exc.message,
                                )
                            raise
                        except _synth_synthesis.SynthSynthesisError as exc:
                            _synth_dispatch.cleanup_run_worktrees(repo, run_id)
                            if exc.code == "max-seconds":
                                return _stop_result(
                                    "capped", reason="max-seconds", message=exc.message
                                )
                            if exc.code == "max-dispatches":
                                return _stop_result(
                                    "capped",
                                    reason="max-dispatches",
                                    message=exc.message,
                                )
                            if exc.code in ("interrupted", "sigint"):
                                return _stop_result(
                                    "interrupted", reason="sigint", message=exc.message
                                )
                            if exc.code in ("leak-detected", "identity-mismatch"):
                                return _stop_result(
                                    "waiting-for-human",
                                    reason=exc.code,
                                    message=exc.message,
                                )
                            return _stop_result(
                                "waiting-for-human",
                                reason="stage-failed",
                                extra_event={
                                    "stage": "select-synthesis",
                                    "error": exc.code,
                                },
                                message=exc.message,
                            )

                        _synth_dispatch.cleanup_run_worktrees(repo, run_id)
                        early = _check_interrupt_or_cancel()
                        if early is not None:
                            return early

                        if sel_decision.assessment_record is not None:
                            run_doc.setdefault("records", {})[
                                sel_decision.assessment_record.id6
                            ] = sel_decision.assessment_record.to_dict()
                        run_doc["synthesis_selection"] = sel_decision.to_dict()
                        _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)

                        if sel_decision.selected_id6 is None:
                            alt_summary_str = ", ".join(
                                f"{a.id6} ({a.participant})" for a in surviving_alts
                            )
                            return _stop_result(
                                "waiting-for-human",
                                reason="synthesis-selection-needed",
                                extra_event={
                                    "alternatives": [
                                        {"id6": a.id6, "participant": a.participant}
                                        for a in surviving_alts
                                    ],
                                    "assessment_id6": sel_decision.assessment_id6,
                                    "recommendation": sel_decision.recommendation_blind_label,
                                },
                                extra_data={
                                    "pending_alternatives": [
                                        {"id6": a.id6, "participant": a.participant}
                                        for a in surviving_alts
                                    ],
                                    "selector_recommendation": sel_decision.recommendation_blind_label,
                                },
                                message=(
                                    f"Blind selector escalated synthesis selection to maintainer "
                                    f"(alternatives: {alt_summary_str})."
                                ),
                            )
                        selected_alt = surv_by_id6[sel_decision.selected_id6]
                    else:
                        if not already_escalated:
                            run_doc["synthesis_selection"] = {
                                "selected_id6": None,
                                "selected_participant": None,
                                "selected_blind_label": None,
                                "rationale": None,
                                "mode": "maintainer",
                                "needs": "maintainer",
                                "recommendation": None,
                                "recommendation_blind_label": None,
                                "recommendation_id6": None,
                                "unselected_notes": [],
                                "assessment_id6": None,
                                "pending_alternatives": [
                                    {"id6": a.id6, "participant": a.participant}
                                    for a in surviving_alts
                                ],
                            }
                            _save_run_doc(
                                rdir, run_doc, repo_root=repo, companion_dir=comp
                            )
                        alt_summary_str = ", ".join(
                            f"{a.id6} ({a.participant})" for a in surviving_alts
                        )
                        return _stop_result(
                            "waiting-for-human",
                            reason="synthesis-selection-needed",
                            extra_event={
                                "alternatives": [
                                    {"id6": a.id6, "participant": a.participant}
                                    for a in surviving_alts
                                ],
                            },
                            extra_data={
                                "pending_alternatives": [
                                    {"id6": a.id6, "participant": a.participant}
                                    for a in surviving_alts
                                ],
                            },
                            message=(
                                f"Alternative syntheses ready for maintainer selection: {alt_summary_str}."
                            ),
                        )

            assert selected_alt is not None and sel_decision is not None
            unselected_alts = [a for a in surviving_alts if a.id6 != selected_alt.id6]
            selected_synth_h = (
                handles_by_label.get(selected_alt.participant) or handles[0]
            )
            synth_result_label_map = mres.label_map

            base_restored = list(selected_alt.restored_matrix)
            if kind == "research" and q_partition is not None:
                ss_questions = q_partition.single_source_for_survivors(surviving_labels)
                if ss_questions:
                    base_restored = _synth_research.annotate_single_source_matrix(
                        base_restored, ss_questions, coverage=selected_alt.coverage
                    )

            restored_matrix_rows = (
                _synth_synthesis.attach_unselected_syntheses_to_matrix(
                    base_restored,
                    selected=selected_alt,
                    unselected=unselected_alts,
                    selection_decision=sel_decision,
                    fallback_rationale=sel_decision.rationale,
                )
            )
            alt_meta_list = [a.to_metadata_dict() for a in surviving_alts]
            matrix_body_text = _synth_synthesis.render_matrix_markdown(
                restored_matrix=restored_matrix_rows,
                conflicts=selected_alt.conflicts,
                label_map=mres.label_map,
                coverage=selected_alt.coverage,
                obligation_ids=obligation_ids,
                run_id=run_id,
                model_diversity=selected_alt.model_diversity,
                same_model_warnings=selected_alt.same_model_warnings,
                alternative_syntheses=alt_meta_list,
                selected_alternative_id6=selected_alt.id6,
            )
            matrix_pub = _synth_synthesis.publish_reconciliation_matrix(
                repo,
                rdir,
                set_id=set_id,
                base_slug=base_slug,
                companion_dir=comp,
                matrix_body=matrix_body_text,
                assurance=mode,
                run_id=run_id,
            )

            run_doc["restored_matrix"] = restored_matrix_rows
            run_doc["model_diversity"] = selected_alt.model_diversity

            prior_rejected_matrix = run_doc.pop("supersedes_matrix_id6", None)
            mid6 = matrix_pub.id6
            if prior_rejected_matrix:
                meta_ctx = _artifact_meta.legacy_context(repo)
                with contextlib.suppress(Exception):
                    _artifact_meta.append(
                        mid6,
                        [
                            {
                                "op": "set",
                                "fields": {"supersedes": prior_rejected_matrix},
                            }
                        ],
                        project_context=meta_ctx,
                        actor={"tool": "aw-synth", "run_id": run_id},
                    )
            run_doc["matrix_id6"] = mid6
            run_doc.setdefault("records", {})[mid6] = matrix_pub.to_dict()

            # Create or revise working document in place strictly from selected_alt.merged_body
            existing_wdoc = run_doc.get("working_doc_id6")
            if existing_wdoc:
                rev_rec = _synth_state.update_revision(
                    repo,
                    rdir,
                    id6=str(existing_wdoc),
                    new_body=selected_alt.merged_body,
                    companion_dir=comp,
                    run_id=run_id,
                )
                if str(existing_wdoc) in run_doc.get("records", {}):
                    run_doc["records"][str(existing_wdoc)]["revision"] = (
                        rev_rec.revision
                    )
                    run_doc["records"][str(existing_wdoc)]["body_sha256"] = (
                        rev_rec.body_sha256
                    )
                if str(existing_wdoc) in run_doc.get("loops", {}):
                    run_doc["loops"][str(existing_wdoc)]["stale"] = True
                run_doc["verify_completed"] = False
                wdoc_id6 = str(existing_wdoc)
            else:
                if kind == "spec":
                    wpub = _synth_state.publish_working_spec(
                        repo,
                        rdir,
                        set_id=set_id,
                        slug=base_slug,
                        title=brief_title,
                        body=selected_alt.merged_body,
                        summary=f"Synthesized working spec for {set_id} (selected {selected_alt.id6})",
                        companion_dir=comp,
                        date_str=date_str,
                        assurance=mode,
                        from_spec=(
                            str(from_spec_info["id6"]) if from_spec_info else None
                        ),
                        actor_model=selected_synth_h.model_id,
                        actor_variant=selected_synth_h.variant,
                        run_id=run_id,
                    )
                else:
                    wpub = _synth_research.stage_research_findings(
                        repo,
                        rdir,
                        set_id=set_id,
                        slug=base_slug,
                        summary=f"Synthesized research findings for {set_id} (selected {selected_alt.id6})",
                        body=selected_alt.merged_body,
                        companion_dir=comp,
                        stage="synthesize",
                        participant_count=len(surviving_labels),
                        has_incumbent=has_hidden_incumbent,
                        ace=None,
                        model="reconciliation",
                        isolation=selected_synth_h.effective_isolation,
                        assurance=mode,
                        date_str=date_str,
                        actor_model=selected_synth_h.model_id,
                        actor_variant=selected_synth_h.variant,
                        run_id=run_id,
                    )
                wdoc_id6 = wpub.id6
                run_doc["working_doc_id6"] = wdoc_id6
                run_doc["working_doc_type"] = wpub.record_type
                run_doc.setdefault("records", {})[wdoc_id6] = wpub.to_dict()

            run_doc["working_doc_coverage"] = selected_alt.coverage
            run_doc["conflicts"] = [
                {**dict(c), "decided": False, "chosen": None}
                for c in selected_alt.conflicts
            ]

            if kind == "research" and cand_ledgers:
                merged_ledger = _synth_research.merge_claims_ledger(
                    {cl.candidate: cl for cl in cand_ledgers},
                    as_of=as_of,
                    citation_verdicts=citation_verdicts,
                    run_id=run_id,
                )
                verify_lbl = str(
                    roles_cfg.get("verify")
                    or roles_cfg.get("synth-refine")
                    or roles_cfg.get("synth_refine")
                    or surviving_labels[0]
                )
                verify_handle = handles_by_label.get(verify_lbl) or handles[0]
                citation_verdicts, stop_pair = _run_research_citation_check(
                    repo_root=repo,
                    run_dir=rdir,
                    run_doc=run_doc,
                    companion_dir=comp,
                    phase="post-reconciliation",
                    claims=merged_ledger.get("claims") or [],
                    sources=merged_ledger.get("sources") or [],
                    verify_handle=verify_handle,
                    brief_body=brief_body,
                    obligations=obligations,
                    source_commit=source_commit,
                    mode=mode,
                    has_web_access=has_web_access,
                    existing_verdicts=citation_verdicts,
                    dispatch_counter=dispatch_counter,
                    wall_clock=wall_clock,
                    dispatch_id_seq=dispatch_id_seq,
                    retry_budget=retry_budget,
                    delimiter_token=delimiter_token,
                    template_dir=template_dir,
                    subprocess_launcher=subprocess_launcher,
                    oc_export_launcher=oc_export_launcher,
                    clock_fn=clock_fn,
                    sleep_fn=sleep_fn,
                    start_token_fn=start_token_fn,
                    interrupt_controller=guard.interrupt_controller,
                    progress_fn=progress_fn,
                )
                if stop_pair is not None:
                    return _stop_result(stop_pair[0], reason=stop_pair[1])
                run_doc["citation_verdicts"] = citation_verdicts

                cand_max_multi_alt: Dict[str, str] = {}
                rank_map_alt = {"low": 1, "medium": 2, "high": 3}
                for cl in cand_ledgers:
                    for c in cl.claims:
                        cid = str(c.get("id") or "")
                        conf = str(c.get("confidence") or "low")
                        if cid and rank_map_alt.get(conf, 1) > rank_map_alt.get(
                            cand_max_multi_alt.get(cid, "low"), 0
                        ):
                            cand_max_multi_alt[cid] = conf
                snapshot = _synth_research.capture_last_checked_snapshot(
                    merged_ledger, citation_verdicts
                )
                cap_res = _synth_research.enforce_confidence_caps(
                    merged_ledger, citation_verdicts, cand_max_multi_alt, snapshot
                )
                _synth_research.write_claims_ledger(comp, cap_res.claims_ledger)
                run_doc["candidate_max_confidence"] = cand_max_multi_alt
                run_doc["last_checked_snapshot"] = snapshot
                run_doc["claims_merged"] = True

            run_doc["synthesis_completed"] = True
            run_doc["synthesis_stale"] = False
            _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)
            _synth_dispatch.cleanup_run_worktrees(repo, run_id)

            stage_ids = [wdoc_id6, mid6] + [a.id6 for a in surviving_alts]
            if sel_decision.assessment_id6:
                stage_ids.append(sel_decision.assessment_id6)
            _commit_stage_if_enabled(
                repo,
                commit_enabled=commit_enabled,
                set_id=set_id,
                stage="synthesize",
                record_ids=stage_ids,
                companion_dir=comp,
            )
            _emit_progress(
                progress_fn,
                run_id=run_id,
                stage="synthesize",
                doc=wdoc_id6,
                participant=selected_synth_h.label,
                event="finished",
            )
        else:
            # ---- Single-synthesizer path ----
            synth_lbl = str(roles_cfg.get("synthesize") or surviving_labels[0])
            synthesizer_h = handles_by_label.get(synth_lbl) or handles[0]
            _emit_progress(
                progress_fn,
                run_id=run_id,
                stage="synthesize",
                participant=synthesizer_h.label,
                event="started",
            )

            try:
                sres = _synth_synthesis.run_synthesis(
                    repo,
                    rdir,
                    companion_dir=comp,
                    set_id=set_id,
                    base_slug=base_slug,
                    kind=kind,
                    sources=sources_list,
                    synthesizer=synthesizer_h,
                    permitted_budgets=permitted_budgets,
                    all_participants=handles,
                    brief_text=brief_body,
                    obligations=obligations,
                    source_commit=source_commit,
                    as_of=as_of,
                    mode=mode,
                    claims_text=claims_text_for_synth,
                    dispatch_counter=dispatch_counter,
                    wall_clock=wall_clock,
                    dispatch_id_seq=dispatch_id_seq,
                    retry_budget=retry_budget,
                    delimiter_token=delimiter_token,
                    template_dir=template_dir,
                    subprocess_launcher=subprocess_launcher,
                    oc_export_launcher=oc_export_launcher,
                    clock_fn=clock_fn,
                    sleep_fn=sleep_fn,
                    start_token_fn=start_token_fn,
                    interrupt_controller=guard.interrupt_controller,
                    install_sigint_handler=False,
                    run_id=run_id,
                )
            except _synth_loops.SynthLoopError as exc:
                if exc.code == "context-overflow":
                    return _stop_result(
                        "waiting-for-human",
                        reason="context-overflow",
                        extra_event=exc.detail,
                        message=exc.message,
                    )
                raise
            except _synth_synthesis.SynthSynthesisError as exc:
                if exc.code == "max-seconds":
                    return _stop_result(
                        "capped", reason="max-seconds", message=exc.message
                    )
                if exc.code == "max-dispatches":
                    return _stop_result(
                        "capped", reason="max-dispatches", message=exc.message
                    )
                if exc.code in ("leak-detected", "identity-mismatch"):
                    return _stop_result(
                        "waiting-for-human", reason=exc.code, message=exc.message
                    )
                return _stop_result(
                    "waiting-for-human",
                    reason="stage-failed",
                    extra_event={"stage": "synthesize", "error": exc.code},
                    message=exc.message,
                )

            early = _check_interrupt_or_cancel()
            if early is not None:
                return early

            synth_result_label_map = sres.label_map
            restored_matrix_rows = list(sres.restored_matrix)
            matrix_body_text = sres.matrix_body
            run_doc["restored_matrix"] = restored_matrix_rows
            run_doc["model_diversity"] = sres.model_diversity

            # If this synthesis redid a rejected matrix, attach supersedes relation on the new matrix (R-76)
            prior_rejected_matrix = run_doc.pop("supersedes_matrix_id6", None)
            if sres.matrix_record is not None:
                mid6 = sres.matrix_record.id6
                if prior_rejected_matrix:
                    meta_ctx = _artifact_meta.legacy_context(repo)
                    with contextlib.suppress(Exception):
                        _artifact_meta.append(
                            mid6,
                            [
                                {
                                    "op": "set",
                                    "fields": {"supersedes": prior_rejected_matrix},
                                }
                            ],
                            project_context=meta_ctx,
                            actor={"tool": "aw-synth", "run_id": run_id},
                        )
                run_doc["matrix_id6"] = mid6
                run_doc.setdefault("records", {})[mid6] = sres.matrix_record.to_dict()

            # Single-source annotation for research split partition (R-111)
            if kind == "research" and q_partition is not None:
                ss_questions = q_partition.single_source_for_survivors(surviving_labels)
                if ss_questions:
                    annotated = _synth_research.annotate_single_source_matrix(
                        restored_matrix_rows, ss_questions, coverage=sres.coverage
                    )
                    restored_matrix_rows = annotated
                    run_doc["restored_matrix"] = restored_matrix_rows

            # Create or revise working document in place (R-44, R-60, R-118)
            existing_wdoc = run_doc.get("working_doc_id6")
            if existing_wdoc:
                # Synthesis redo after reject: revise working doc IN PLACE with SAME id6 (R-44, R-75)
                rev_rec = _synth_state.update_revision(
                    repo,
                    rdir,
                    id6=str(existing_wdoc),
                    new_body=sres.merged_body,
                    companion_dir=comp,
                    run_id=run_id,
                )
                if str(existing_wdoc) in run_doc.get("records", {}):
                    run_doc["records"][str(existing_wdoc)]["revision"] = (
                        rev_rec.revision
                    )
                    run_doc["records"][str(existing_wdoc)]["body_sha256"] = (
                        rev_rec.body_sha256
                    )
                if str(existing_wdoc) in run_doc.get("loops", {}):
                    run_doc["loops"][str(existing_wdoc)]["stale"] = True
                run_doc["verify_completed"] = False
                wdoc_id6 = str(existing_wdoc)
            else:
                if kind == "spec":
                    wpub = _synth_state.publish_working_spec(
                        repo,
                        rdir,
                        set_id=set_id,
                        slug=base_slug,
                        title=brief_title,
                        body=sres.merged_body,
                        summary=f"Synthesized working spec for {set_id}",
                        companion_dir=comp,
                        date_str=date_str,
                        assurance=mode,
                        from_spec=(
                            str(from_spec_info["id6"]) if from_spec_info else None
                        ),
                        actor_model=synthesizer_h.model_id,
                        actor_variant=synthesizer_h.variant,
                        run_id=run_id,
                    )
                else:
                    wpub = _synth_research.stage_research_findings(
                        repo,
                        rdir,
                        set_id=set_id,
                        slug=base_slug,
                        summary=f"Synthesized research findings for {set_id}",
                        body=sres.merged_body,
                        companion_dir=comp,
                        stage="synthesize",
                        participant_count=len(surviving_labels),
                        has_incumbent=has_hidden_incumbent,
                        ace=None,
                        model="reconciliation",
                        isolation=synthesizer_h.effective_isolation,
                        assurance=mode,
                        date_str=date_str,
                        actor_model=synthesizer_h.model_id,
                        actor_variant=synthesizer_h.variant,
                        run_id=run_id,
                    )
                wdoc_id6 = wpub.id6
                run_doc["working_doc_id6"] = wdoc_id6
                run_doc["working_doc_type"] = wpub.record_type
                run_doc.setdefault("records", {})[wdoc_id6] = wpub.to_dict()

            run_doc["working_doc_coverage"] = sres.coverage
            run_doc["conflicts"] = [
                {**dict(c), "decided": False, "chosen": None} for c in sres.conflicts
            ]

            # Research post-reconciliation ledger merge, citation check, snapshot, and confidence caps
            if kind == "research" and cand_ledgers:
                merged_ledger = _synth_research.merge_claims_ledger(
                    {cl.candidate: cl for cl in cand_ledgers},
                    as_of=as_of,
                    citation_verdicts=citation_verdicts,
                    run_id=run_id,
                )
                roles_cfg = cfg.get("roles") or {}
                verify_lbl = str(
                    roles_cfg.get("verify")
                    or roles_cfg.get("synth-refine")
                    or roles_cfg.get("synth_refine")
                    or surviving_labels[0]
                )
                verify_handle = handles_by_label.get(verify_lbl) or handles[0]
                citation_verdicts, stop_pair = _run_research_citation_check(
                    repo_root=repo,
                    run_dir=rdir,
                    run_doc=run_doc,
                    companion_dir=comp,
                    phase="post-reconciliation",
                    claims=merged_ledger.get("claims") or [],
                    sources=merged_ledger.get("sources") or [],
                    verify_handle=verify_handle,
                    brief_body=brief_body,
                    obligations=obligations,
                    source_commit=source_commit,
                    mode=mode,
                    has_web_access=has_web_access,
                    existing_verdicts=citation_verdicts,
                    dispatch_counter=dispatch_counter,
                    wall_clock=wall_clock,
                    dispatch_id_seq=dispatch_id_seq,
                    retry_budget=retry_budget,
                    delimiter_token=delimiter_token,
                    template_dir=template_dir,
                    subprocess_launcher=subprocess_launcher,
                    oc_export_launcher=oc_export_launcher,
                    clock_fn=clock_fn,
                    sleep_fn=sleep_fn,
                    start_token_fn=start_token_fn,
                    interrupt_controller=guard.interrupt_controller,
                    progress_fn=progress_fn,
                )
                if stop_pair is not None:
                    return _stop_result(stop_pair[0], reason=stop_pair[1])
                run_doc["citation_verdicts"] = citation_verdicts

                cand_max_multi: Dict[str, str] = {}
                rank_map = {"low": 1, "medium": 2, "high": 3}
                for cl in cand_ledgers:
                    for c in cl.claims:
                        cid = str(c.get("id") or "")
                        conf = str(c.get("confidence") or "low")
                        if cid and rank_map.get(conf, 1) > rank_map.get(
                            cand_max_multi.get(cid, "low"), 0
                        ):
                            cand_max_multi[cid] = conf
                snapshot = _synth_research.capture_last_checked_snapshot(
                    merged_ledger, citation_verdicts
                )
                cap_res = _synth_research.enforce_confidence_caps(
                    merged_ledger, citation_verdicts, cand_max_multi, snapshot
                )
                _synth_research.write_claims_ledger(comp, cap_res.claims_ledger)
                run_doc["candidate_max_confidence"] = cand_max_multi
                run_doc["last_checked_snapshot"] = snapshot
                run_doc["claims_merged"] = True

            run_doc["synthesis_completed"] = True
            run_doc["synthesis_stale"] = False
            _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)
            _synth_dispatch.cleanup_run_worktrees(repo, run_id)

            stage_ids = [wdoc_id6]
            if sres.matrix_record is not None:
                stage_ids.append(sres.matrix_record.id6)
            _commit_stage_if_enabled(
                repo,
                commit_enabled=commit_enabled,
                set_id=set_id,
                stage="synthesize",
                record_ids=stage_ids,
                companion_dir=comp,
            )
            _emit_progress(
                progress_fn,
                run_id=run_id,
                stage="synthesize",
                doc=wdoc_id6,
                participant=synthesizer_h.label,
                event="finished",
            )

    # ==============================================================================================
    # STAGE 6: DECISION-WAIT (R-46)
    # ==============================================================================================
    open_maintainer_conflicts = [
        str(c["id"])
        for c in (run_doc.get("conflicts") or [])
        if isinstance(c, Mapping)
        and c.get("needs") == "maintainer"
        and not c.get("decided")
    ]
    if open_maintainer_conflicts and not bool(run_doc.get("defer_decisions_confirmed")):
        return _stop_result(
            "waiting-for-human",
            reason="decision-needed",
            extra_event={"conflicts": open_maintainer_conflicts},
            extra_state={"open_conflicts": open_maintainer_conflicts},
            extra_data={"open_conflicts": open_maintainer_conflicts},
            message=(
                f"Synthesis has {len(open_maintainer_conflicts)} open needs: maintainer conflict(s): "
                f"{', '.join(open_maintainer_conflicts)}"
            ),
        )

    # ==============================================================================================
    # STAGE 7: SYNTH-REFINE LOOP (R-47)
    # ==============================================================================================
    early = _check_interrupt_or_cancel()
    if early is not None:
        return early

    working_doc_id6 = str(run_doc.get("working_doc_id6") or "")
    if not working_doc_id6:
        return _stop_result(
            "waiting-for-human",
            reason="stage-failed",
            message="No working document exists before synth-refine.",
        )

    modified = _check_published_digests(
        repo, run_doc, [working_doc_id6], companion_dir=comp
    )
    if modified:
        run_doc["modified_artifacts"] = modified
        return _stop_result(
            "waiting-for-human",
            reason="artifact-modified",
            extra_event={"modified": modified},
            message=f"Working document {working_doc_id6} modified outside synth.",
        )

    roles_cfg = cfg.get("roles") or {}
    sel_info = run_doc.get("synthesis_selection")
    selected_part = (
        str(sel_info.get("selected_participant") or "").strip()
        if isinstance(sel_info, Mapping)
        else ""
    )
    synth_lbl = selected_part or str(roles_cfg.get("synthesize") or surviving_labels[0])
    author_wdoc_h = (
        handles_by_label.get(synth_lbl)
        or handles_by_label.get(surviving_labels[0])
        or handles[0]
    )
    sr_role_val = roles_cfg.get("synth-refine") or roles_cfg.get("synth_refine")
    roles_sources = (
        roles_cfg.get("sources")
        if isinstance(roles_cfg.get("sources"), Mapping)
        else {}
    )
    sr_role_source = str(roles_sources.get("roles.synth-refine") or "")
    eff_sr_role: Optional[str] = str(sr_role_val) if sr_role_val else None
    if (
        selected_part
        and eff_sr_role == author_wdoc_h.label
        and sr_role_source in ("", "default")
        and len(surviving_labels) > 1
    ):
        eff_sr_role = None
    sr_reviewer_lbl = _synth_loops.select_synth_refine_reviewer(
        author_wdoc_h.label,
        roster_labels,
        available_labels=surviving_labels,
        synth_refine_role=eff_sr_role,
    )
    sr_reviewer_h = handles_by_label.get(sr_reviewer_lbl) or author_wdoc_h

    det_check_fn: _synth_loops.DeterministicCheckFn
    if kind == "spec":
        det_check_fn = _make_spec_deterministic_check(
            repo, spec_id6=working_doc_id6, obligation_ids=obligation_ids
        )
    else:
        investigated_map = (
            q_partition.question_to_participants
            if q_partition is not None
            else {oid: tuple(surviving_labels) for oid in obligation_ids}
        )
        det_check_fn = _make_research_deterministic_check(
            companion_dir=comp,
            frozen_obligations=obligations,
            investigated_questions=investigated_map,
            citation_verdicts_ref=citation_verdicts,
            candidate_max_confidence=dict(
                run_doc.get("candidate_max_confidence") or {}
            ),
            last_checked_snapshot=run_doc.get("last_checked_snapshot"),
        )

    def _post_revise_hook(
        revised_text: str, rev_num: int, rev_outcome: _synth_outcome.ValidatedOutcome
    ) -> Sequence[Mapping[str, Any]]:
        hook_defects: List[Dict[str, Any]] = []
        if restored_matrix_rows:
            t_defects = _synth_synthesis.check_matrix_targets_after_revise(
                matrix=restored_matrix_rows, revised_text=revised_text
            )
            for td in t_defects:
                hook_defects.append(
                    {
                        "id": f"det-{len(hook_defects) + 1}",
                        "severity": "high",
                        "class": "consistency",
                        "affects": [str(td.row_id or "matrix")],
                        "evidence": td.message,
                        "remedy": "Restore or update the missing section anchor referenced by the matrix.",
                        "disposition": "open",
                    }
                )
        if kind == "research" and (rev_outcome.claims or rev_outcome.sources):
            existing_ledger = _synth_research.load_claims_ledger(comp)
            if existing_ledger is not None:
                updated = copy.deepcopy(existing_ledger)
                if rev_outcome.claims:
                    updated["claims"] = list(rev_outcome.claims)
                if rev_outcome.sources:
                    updated["sources"] = list(rev_outcome.sources)
                cap_res = _synth_research.enforce_confidence_caps(
                    updated,
                    citation_verdicts,
                    dict(run_doc.get("candidate_max_confidence") or {}),
                    run_doc.get("last_checked_snapshot"),
                )
                _synth_research.write_claims_ledger(comp, cap_res.claims_ledger)
        return hook_defects

    wdoc_loop_info = run_doc["loops"].get(working_doc_id6)
    if not (
        isinstance(wdoc_loop_info, Mapping)
        and wdoc_loop_info.get("done")
        and not wdoc_loop_info.get("stale")
    ):
        run_doc["synth_refine_started"] = True
        _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)
        cur_wbody = _read_record_current_body(repo, working_doc_id6, comp) or ""
        cur_wrev = int(
            (run_doc.get("records") or {}).get(working_doc_id6, {}).get("revision", 0)
        )
        sr_res = _synth_loops.run_refinement_loop(
            repo,
            rdir,
            companion_dir=comp,
            set_id=set_id,
            base_slug=base_slug,
            doc_id6=working_doc_id6,
            doc_kind=kind,
            is_working_document=True,
            initial_body=cur_wbody,
            initial_revision=cur_wrev,
            initial_coverage=run_doc.get("working_doc_coverage"),
            brief_text=brief_body,
            brief_path=brief_path_rel,
            obligations=obligations,
            source_commit=source_commit,
            author=author_wdoc_h,
            reviewer=sr_reviewer_h,
            cap=synth_refine_cap,
            mode=mode,
            ledger=ledger,
            dispatch_counter=dispatch_counter,
            wall_clock=wall_clock,
            dispatch_id_seq=dispatch_id_seq,
            deterministic_check_fn=det_check_fn,
            post_revise_hook=_post_revise_hook,
            retry_budget=retry_budget,
            delimiter_token=delimiter_token,
            template_dir=template_dir,
            subprocess_launcher=subprocess_launcher,
            oc_export_launcher=oc_export_launcher,
            clock_fn=clock_fn,
            sleep_fn=sleep_fn,
            start_token_fn=start_token_fn,
            interrupt_controller=guard.interrupt_controller,
            install_sigint_handler=False,
            run_id=run_id,
        )
        if working_doc_id6 in run_doc.get("records", {}):
            run_doc["records"][working_doc_id6]["revision"] = sr_res.final_revision
            run_doc["records"][working_doc_id6]["body_sha256"] = (
                _synth_state.sha256_text(sr_res.final_body)
            )
        run_doc["working_doc_coverage"] = sr_res.final_coverage
        run_doc["synth_refine_assessment_id6"] = sr_res.assessment_id6
        run_doc["loops"][working_doc_id6] = {
            **sr_res.to_dict(),
            "done": sr_res.run_state is None,
            "stale": False,
        }
        ledger.save(comp)
        _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)
        _synth_dispatch.cleanup_run_worktrees(repo, run_id)

        if sr_res.run_state in ("capped", "interrupted", "waiting-for-human"):
            return _stop_result(
                sr_res.run_state,
                reason=sr_res.stop_reason,
                message=f"Working document {working_doc_id6} synth-refine stopped in {sr_res.run_state}.",
            )
        _commit_stage_if_enabled(
            repo,
            commit_enabled=commit_enabled,
            set_id=set_id,
            stage="synth-refine",
            record_ids=[working_doc_id6]
            + ([sr_res.assessment_id6] if sr_res.assessment_id6 else []),
            companion_dir=comp,
        )

    # ==============================================================================================
    # STAGE 8: VERIFY (thorough mode only, at most once per run, R-48)
    # ==============================================================================================
    if verify_enabled and not run_doc.get("verify_completed"):
        early = _check_interrupt_or_cancel()
        if early is not None:
            return early

        verify_lbl = str(roles_cfg.get("verify") or sr_reviewer_lbl)
        verify_h = handles_by_label.get(verify_lbl) or sr_reviewer_h

        # Rebuild BlindLabelMap if synthesis ran in an earlier turn or was skipped
        if synth_result_label_map is None:
            v_sources: List[_synth_synthesis.SynthesisSource] = []
            for lbl in surviving_labels:
                cinfo = candidates_map[lbl]
                cid6 = str(cinfo["id6"])
                cbody = _read_record_current_body(repo, cid6, comp) or ""
                v_sources.append(
                    _synth_synthesis.SynthesisSource(
                        doc_id6=cid6,
                        source_kind="candidate",
                        revision=int(cinfo.get("revision", 0)),
                        body=cbody,
                        rev0_sha256=str(
                            cinfo.get("rev0_sha256") or _synth_state.sha256_text(cbody)
                        ),
                        participant_label=lbl,
                        ace=cinfo.get("ace"),
                        model_token=cinfo.get("model"),
                        model_id=cinfo.get("model_id"),
                        identity_class=str(cinfo.get("identity_class") or "unknown"),
                        isolation=str(cinfo.get("isolation") or "enforced"),
                        independence=str(cinfo.get("independence") or "independent"),
                    )
                )
            synth_result_label_map = _synth_synthesis.assign_blind_labels(
                v_sources, run_id=run_id
            )

        cur_wbody = _read_record_current_body(repo, working_doc_id6, comp) or ""
        cur_wrev = int(
            (run_doc.get("records") or {}).get(working_doc_id6, {}).get("revision", 0)
        )
        cur_wloop = dict(run_doc["loops"].get(working_doc_id6) or {})
        claims_text_verify: Optional[str] = None
        if kind == "research":
            cl_loaded = _synth_research.load_claims_ledger(comp)
            if cl_loaded is not None:
                claims_text_verify = json.dumps(cl_loaded, indent=2, sort_keys=True)

        try:
            vres = _synth_synthesis.run_verify_dispatch(
                repo,
                rdir,
                companion_dir=comp,
                set_id=set_id,
                base_slug=base_slug,
                working_doc_id6=working_doc_id6,
                working_doc_kind=kind,
                working_doc_body=cur_wbody,
                working_doc_revision=cur_wrev,
                working_doc_coverage=run_doc.get("working_doc_coverage"),
                matrix_body=matrix_body_text,
                label_map=synth_result_label_map,
                verify_participant=verify_h,
                synth_refine_reviewer_label=sr_reviewer_lbl,
                synth_refine_assessment_id6=run_doc.get("synth_refine_assessment_id6"),
                synth_refine_loop_outcome=str(cur_wloop.get("outcome") or "skipped"),
                synth_refine_iterations=int(cur_wloop.get("iterations", 0)),
                synth_refine_cap=synth_refine_cap,
                brief_text=brief_body,
                brief_path=brief_path_rel,
                obligations=obligations,
                source_commit=source_commit,
                all_participants=handles,
                permitted_budgets=permitted_budgets,
                claims_text=claims_text_verify,
                verify_already_ran=bool(run_doc.get("verify_completed")),
                deterministic_check_fn=det_check_fn,
                ledger=ledger,
                dispatch_counter=dispatch_counter,
                wall_clock=wall_clock,
                dispatch_id_seq=dispatch_id_seq,
                retry_budget=retry_budget,
                delimiter_token=delimiter_token,
                template_dir=template_dir,
                subprocess_launcher=subprocess_launcher,
                oc_export_launcher=oc_export_launcher,
                clock_fn=clock_fn,
                sleep_fn=sleep_fn,
                start_token_fn=start_token_fn,
                interrupt_controller=guard.interrupt_controller,
                install_sigint_handler=False,
                run_id=run_id,
            )
        except _synth_loops.SynthLoopError as exc:
            _synth_dispatch.cleanup_run_worktrees(repo, run_id)
            if exc.code == "context-overflow":
                return _stop_result(
                    "waiting-for-human",
                    reason="context-overflow",
                    extra_event=exc.detail,
                    message=exc.message,
                )
            raise
        except _synth_synthesis.SynthSynthesisError as exc:
            _synth_dispatch.cleanup_run_worktrees(repo, run_id)
            if exc.code == "max-seconds":
                return _stop_result("capped", reason="max-seconds", message=exc.message)
            if exc.code == "max-dispatches":
                return _stop_result(
                    "capped", reason="max-dispatches", message=exc.message
                )
            if exc.code in ("interrupted", "sigint"):
                return _stop_result("interrupted", reason="sigint", message=exc.message)
            if exc.code in ("leak-detected", "identity-mismatch"):
                return _stop_result(
                    "waiting-for-human", reason=exc.code, message=exc.message
                )
            return _stop_result(
                "waiting-for-human",
                reason="stage-failed",
                extra_event={"stage": "verify", "error": exc.code},
                message=exc.message,
            )
        if vres.run_state in ("capped", "interrupted", "waiting-for-human"):
            ledger.save(comp)
            _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)
            _synth_dispatch.cleanup_run_worktrees(repo, run_id)
            return _stop_result(vres.run_state, reason=vres.stop_reason)

        run_doc["verify_completed"] = True
        cur_wloop["outcome"] = vres.final_loop_outcome
        if vres.promoted_from_capped_unverified:
            cur_wloop["unverified_finding_ids"] = []
        run_doc["loops"][working_doc_id6] = cur_wloop
        ledger.save(comp)
        _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)
        _synth_dispatch.cleanup_run_worktrees(repo, run_id)

        # If verify reopened synth-refine with remaining cap, run remaining iterations (R-48)
        if vres.reopen_synth_refine:
            used_iters = int(cur_wloop.get("iterations", 0))
            rem_cap = max(0, synth_refine_cap - used_iters)
            if rem_cap > 0:
                reopen_res = _synth_loops.run_refinement_loop(
                    repo,
                    rdir,
                    companion_dir=comp,
                    set_id=set_id,
                    base_slug=base_slug,
                    doc_id6=working_doc_id6,
                    doc_kind=kind,
                    is_working_document=True,
                    initial_body=cur_wbody,
                    initial_revision=cur_wrev,
                    initial_coverage=run_doc.get("working_doc_coverage"),
                    brief_text=brief_body,
                    brief_path=brief_path_rel,
                    obligations=obligations,
                    source_commit=source_commit,
                    author=author_wdoc_h,
                    reviewer=sr_reviewer_h,
                    cap=rem_cap,
                    mode=mode,
                    ledger=ledger,
                    dispatch_counter=dispatch_counter,
                    wall_clock=wall_clock,
                    dispatch_id_seq=dispatch_id_seq,
                    existing_assessment_id6=run_doc.get("synth_refine_assessment_id6"),
                    start_round_number=used_iters + 1,
                    deterministic_check_fn=det_check_fn,
                    post_revise_hook=_post_revise_hook,
                    retry_budget=retry_budget,
                    delimiter_token=delimiter_token,
                    template_dir=template_dir,
                    subprocess_launcher=subprocess_launcher,
                    oc_export_launcher=oc_export_launcher,
                    clock_fn=clock_fn,
                    sleep_fn=sleep_fn,
                    start_token_fn=start_token_fn,
                    interrupt_controller=guard.interrupt_controller,
                    install_sigint_handler=False,
                    run_id=run_id,
                )
                if working_doc_id6 in run_doc.get("records", {}):
                    run_doc["records"][working_doc_id6]["revision"] = (
                        reopen_res.final_revision
                    )
                    run_doc["records"][working_doc_id6]["body_sha256"] = (
                        _synth_state.sha256_text(reopen_res.final_body)
                    )
                run_doc["loops"][working_doc_id6] = {
                    **reopen_res.to_dict(),
                    "iterations": used_iters + reopen_res.iterations,
                    "cap": synth_refine_cap,
                    "done": reopen_res.run_state is None,
                    "stale": False,
                }
                ledger.save(comp)
                _save_run_doc(rdir, run_doc, repo_root=repo, companion_dir=comp)
                _synth_dispatch.cleanup_run_worktrees(repo, run_id)
                if reopen_res.run_state in (
                    "capped",
                    "interrupted",
                    "waiting-for-human",
                ):
                    return _stop_result(
                        reopen_res.run_state, reason=reopen_res.stop_reason
                    )

    # ==============================================================================================
    # STAGE 9: --gates each Pre-Finalize Gate (R-120, AC-102)
    # ==============================================================================================
    if gates == "each":
        cur_wrev = int(
            (run_doc.get("records") or {}).get(working_doc_id6, {}).get("revision", 0)
        )
        accepted_fin = dict(run_doc.get("stage_gates", {}).get("before-finalize") or {})
        gate_entry = accepted_fin.get(working_doc_id6)
        if not (
            isinstance(gate_entry, Mapping) and gate_entry.get("revision") == cur_wrev
        ):
            run_doc["active_stage_gate"] = {
                "gate": "before-finalize",
                "pending_docs": [working_doc_id6],
                "all_docs": [working_doc_id6],
            }
            return _stop_result(
                "waiting-for-human",
                reason="stage-gate",
                extra_event={
                    "gate": "before-finalize",
                    "pending_docs": [working_doc_id6],
                },
                extra_data={
                    "stage_gate": {
                        "gate": "before-finalize",
                        "pending_docs": [working_doc_id6],
                    }
                },
                message=f"Stage gate before finalize awaiting acceptance for: {working_doc_id6}",
            )
        run_doc["active_stage_gate"] = None

    # ==============================================================================================
    # STAGE 10: READY-TO-FINALIZE
    # ==============================================================================================
    _synth_dispatch.cleanup_run_worktrees(repo, run_id)
    return _stop_result(
        "ready-to-finalize",
        message=f"Run {run_id} is ready-to-finalize.",
    )


# ==================================================================================================
# E-01: run_preview & run_start
# ==================================================================================================


def _validate_and_plan_start(
    *,
    repo_root: Path,
    kind: str,
    brief_path: Optional[Union[str, Path]] = None,
    brief_text: Optional[str] = None,
    stdin_stream: Optional[Any] = None,
    slug: Optional[str] = None,
    set_id: Optional[str] = None,
    as_of: Optional[str] = None,
    partition: str = "same",
    from_spec: Optional[str] = None,
    incumbent: str = "hidden",
    research_from: Optional[str] = None,
    mode: Optional[str] = None,
    roster: Optional[str] = None,
    with_participants: Optional[Sequence[str]] = None,
    only: Optional[Union[str, Sequence[str]]] = None,
    roles: Optional[Sequence[str]] = None,
    budget_flags: Optional[Sequence[str]] = None,
    gates: Optional[str] = None,
    commit: Optional[bool] = None,
    concurrency: Optional[int] = None,
    allow_reduced: Optional[bool] = None,
    refine_cap: Optional[int] = None,
    synth_refine_cap: Optional[int] = None,
    max_dispatches: Optional[int] = None,
    max_seconds: Optional[int] = None,
    retry_budget: Optional[int] = None,
    review: Optional[str] = None,
    allow_uncataloged: Optional[Sequence[str]] = None,
    synthesizers: Optional[Sequence[str]] = None,
    selection_mode: Optional[str] = None,
    config_file: Optional[Union[str, Path]] = None,
    from_run: Optional[str] = None,
    reuse: str = "none",
    source_commit: Optional[str] = None,
    freeze_worktree: bool = False,
    repo_paths: Sequence[str] = (),
    external_sources: Sequence[Union[str, Path]] = (),
    source_scopes: Sequence[str] = (),
    request_id: Optional[str] = None,
    allow_leaks: bool = False,
    apply: bool = False,
    prefs_path: Optional[Path] = None,
    profiles_path: Optional[Path] = None,
    profile_config: Optional[_runner_profiles.ProfileConfig] = None,
    aw_home: Optional[Path] = None,
    oc_catalog_probe: Optional[Any] = None,
    agy_catalog_probe: Optional[Any] = None,
    host_capability_checker: Optional[Any] = None,
    opencode_limits_probe: Optional[Any] = None,
    subprocess_runner: Optional[Any] = None,
    now_utc: Optional[datetime.datetime] = None,
) -> Dict[str, Any]:
    """Run every start validation check (read-only) and return the resolved config, brief, packet, and plan."""
    repo = Path(repo_root)
    if kind not in ("spec", "research"):
        raise SynthEngineError(
            "invalid-kind",
            f"kind must be 'spec' or 'research', got {kind!r}",
            exit_code=2,
        )
    if incumbent not in INCUMBENT_MODES:
        raise SynthEngineError(
            "invalid-incumbent",
            f"--incumbent must be 'hidden' or 'visible', got {incumbent!r}",
            exit_code=2,
        )
    if partition not in PARTITION_MODES:
        raise SynthEngineError(
            "invalid-partition",
            f"--partition must be 'same' or 'split', got {partition!r}",
            exit_code=2,
        )
    if max_seconds is not None and (
        isinstance(max_seconds, bool)
        or not isinstance(max_seconds, int)
        or max_seconds <= 0
    ):
        raise SynthEngineError(
            "invalid-max-seconds",
            f"--max-seconds must be a positive integer, got {max_seconds!r}",
            exit_code=2,
        )
    if reuse not in _synth_freeze.REUSE_MODES:
        raise SynthEngineError(
            "invalid-reuse",
            f"--reuse must be one of {sorted(_synth_freeze.REUSE_MODES)}, got {reuse!r}",
            exit_code=2,
        )
    if from_run is None and reuse != "none":
        raise SynthEngineError(
            "invalid-reuse", "--reuse requires --from-run <run>", exit_code=2
        )
    _synth_freeze.validate_request_id(request_id)

    # --from-spec & --research-from validation (R-05, Sections 3.2 & 3.5)
    from_spec_info: Optional[Dict[str, Any]] = None
    if from_spec is not None:
        from_spec_info = _resolve_from_spec(repo, from_spec, kind=kind)
    has_hidden_incumbent = bool(from_spec_info is not None and incumbent == "hidden")

    research_from_info: Optional[Dict[str, Any]] = None
    if research_from is not None:
        research_from_info = _resolve_research_from(repo, research_from, kind=kind)

    # Brief ingestion (R-01, R-21, R-88, R-110)
    brief = _synth_freeze.ingest_brief(
        repo_root=repo,
        brief_path=brief_path,
        brief_text=brief_text,
        stdin_stream=stdin_stream,
        slug=slug,
        set_id=set_id,
        kind=kind,
        as_of=as_of,
        now_utc=now_utc,
        allow_leaks=allow_leaks,
    )

    # --from-run read-only validation & commit inheritance check
    old_entry: Optional[_synth_state.SynthRunEntry] = None
    old_run_doc: Optional[Dict[str, Any]] = None
    reused_candidate_count = 0
    eff_source_commit_arg = source_commit
    if from_run is not None:
        old_entry = _synth_state.resolve_run_selector(repo, from_run, mutating=False)
        old_run_doc = _load_run_doc(old_entry.run_dir, repo)
        old_commit = str(old_run_doc.get("source_commit") or "")
        if reuse in ("generate", "refine"):
            if not old_commit:
                raise SynthEngineError(
                    "corrupt-run-state",
                    f"prior run {old_entry.run_id} has no recorded source_commit",
                    exit_code=2,
                )
            if source_commit is not None:
                explicit_sha, _ = _synth_freeze.resolve_source_commit(
                    repo, source_commit=source_commit, freeze_worktree=False
                )
                if explicit_sha != old_commit:
                    raise SynthEngineError(
                        "commit-mismatch-under-reuse",
                        f"--source-commit {source_commit!r} differs from prior run {old_entry.run_id}'s commit",
                        exit_code=2,
                    )
            eff_source_commit_arg = old_commit
            replayed_old, _ = _replay_effective_state(
                old_entry.run_dir, fail_closed_state=False
            )
            reused_candidate_count = sum(
                1
                for r in replayed_old.records.values()
                if r.get("record_type") == "research"
                and r.get("kind") == "source-draft"
                and r.get("run_role") in ("candidate", "imported-candidate")
            )

    # set-busy check (R-95, excluding --from-run and excluding matching request-id reuse)
    exempt_id = old_entry.run_id if old_entry is not None else None
    existing_runs = _synth_state.list_synth_runs(repo)
    matching_req = (
        next((er for er in existing_runs if er.request_id == request_id), None)
        if request_id
        else None
    )
    if matching_req is None:
        busy_runs = [
            er
            for er in existing_runs
            if er.set_id == brief.set_id
            and not er.is_terminal
            and er.run_id != exempt_id
        ]
        if busy_runs:
            raise SynthEngineError(
                "set-busy",
                f"set {brief.set_id!r} already has an active synth run ({busy_runs[0].run_id})",
                exit_code=2,
                detail={
                    "set_id": brief.set_id,
                    "blocking_runs": [r.run_id for r in busy_runs],
                },
            )

    # Commit & source packet (R-24, R-24a)
    commit_sha, commit_warnings = _synth_freeze.resolve_source_commit(
        repo, source_commit=eff_source_commit_arg, freeze_worktree=freeze_worktree
    )
    eff_external_sources: List[Union[str, Path]] = list(external_sources)
    if research_from_info is not None:
        eff_external_sources.append(research_from_info["abs_path"])
    if from_spec_info is not None and incumbent == "visible":
        eff_external_sources.append(from_spec_info["abs_path"])

    packet = _synth_freeze.build_source_packet(
        repo,
        source_commit=commit_sha,
        repo_paths=repo_paths,
        external_sources=eff_external_sources,
        source_scopes=source_scopes,
        allow_leaks=allow_leaks,
    )

    # Config resolution (R-10..R-19a, R-45, R-73, R-80, R-99)
    resolved_cfg = _synth_config.resolve_synth_config(
        repo_root=repo,
        kind=kind,
        mode=mode,
        roster=roster,
        with_participants=with_participants,
        only=only,
        roles=roles,
        gates=gates,
        commit=commit,
        concurrency=concurrency,
        allow_reduced=allow_reduced,
        refine_cap=refine_cap,
        synth_refine_cap=synth_refine_cap,
        max_dispatches=max_dispatches,
        retry_budget=retry_budget,
        review=review,
        allow_uncataloged=allow_uncataloged,
        synthesizers=synthesizers,
        selection_mode=selection_mode,
        config_file=config_file,
        has_hidden_incumbent=has_hidden_incumbent,
        apply=apply,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        profile_config=profile_config,
        aw_home=aw_home,
        oc_catalog_probe=oc_catalog_probe,
        agy_catalog_probe=agy_catalog_probe,
        host_capability_checker=host_capability_checker,
        subprocess_runner=subprocess_runner,
    )

    # Template manifest validation (R-23)
    stages_needed_list: List[str] = (
        [
            "generate-spec",
            "review",
            "revise",
            "integrate-review",
            "synthesize-spec",
            "verify",
        ]
        if kind == "spec"
        else [
            "generate-research",
            "review",
            "revise",
            "integrate-review",
            "synthesize-research",
            "verify",
        ]
    )
    if len(resolved_cfg.synthesizers) >= 2 and resolved_cfg.roles.select is not None:
        stages_needed_list.append("select-synthesis")
    stages_needed = tuple(stages_needed_list)
    template_manifest = _synth_templates.collect_template_manifest(
        stages_needed,
        repo_root=repo,
        template_dir=resolved_cfg.policy.template_dir,
        use_project_policy=True,
    )

    # Set date, budgets, dispatch arithmetic, NN capacity, filename check, gate checkpoints
    today_compact = (now_utc or datetime.datetime.now(datetime.timezone.utc)).strftime(
        "%Y%m%d"
    )
    set_date = _synth_state.resolve_set_date(
        repo, brief.set_id, default_date=today_compact
    )
    repo_files_bytes = sum(int(rf.get("bytes", 0)) for rf in packet.repo_files)
    inline_bytes = len(brief.raw_bytes) + sum(
        len(b) for b in packet.external_payloads.values()
    )
    plan = _synth_budget.build_synth_plan(
        resolved_cfg,
        set_id=brief.set_id,
        slug=brief.base_slug,
        date_str=set_date,
        repo_root=repo,
        budget_flags=budget_flags,
        prompt_bytes=4096,
        inline_bytes=inline_bytes,
        repo_files_bytes=repo_files_bytes,
        obligation_count=len(brief.obligations.obligations),
        reused_candidates=reused_candidate_count,
        opencode_limits_probe=opencode_limits_probe,
        subprocess_runner=subprocess_runner,
    )

    warnings = list(
        dict.fromkeys(
            list(brief.warnings)
            + list(commit_warnings)
            + list(resolved_cfg.warnings)
            + list(plan.warnings)
        )
    )
    return {
        "brief": brief,
        "from_spec_info": from_spec_info,
        "has_hidden_incumbent": has_hidden_incumbent,
        "incumbent": incumbent,
        "research_from_info": research_from_info,
        "old_entry": old_entry,
        "old_run_doc": old_run_doc,
        "commit_sha": commit_sha,
        "packet": packet,
        "eff_external_sources": eff_external_sources,
        "resolved_cfg": resolved_cfg,
        "template_manifest": template_manifest,
        "set_date": set_date,
        "plan": plan,
        "warnings": warnings,
    }


def run_preview(
    repo_root: Path,
    *,
    kind: str = "spec",
    brief_path: Optional[Union[str, Path]] = None,
    brief_text: Optional[str] = None,
    stdin_stream: Optional[Any] = None,
    slug: Optional[str] = None,
    set_id: Optional[str] = None,
    as_of: Optional[str] = None,
    partition: str = "same",
    from_spec: Optional[str] = None,
    incumbent: str = "hidden",
    research_from: Optional[str] = None,
    mode: Optional[str] = None,
    roster: Optional[str] = None,
    with_participants: Optional[Sequence[str]] = None,
    only: Optional[Union[str, Sequence[str]]] = None,
    roles: Optional[Sequence[str]] = None,
    budget_flags: Optional[Sequence[str]] = None,
    gates: Optional[str] = None,
    commit: Optional[bool] = None,
    concurrency: Optional[int] = None,
    allow_reduced: Optional[bool] = None,
    refine_cap: Optional[int] = None,
    synth_refine_cap: Optional[int] = None,
    max_dispatches: Optional[int] = None,
    max_seconds: Optional[int] = None,
    retry_budget: Optional[int] = None,
    review: Optional[str] = None,
    allow_uncataloged: Optional[Sequence[str]] = None,
    synthesizers: Optional[Sequence[str]] = None,
    selection_mode: Optional[str] = None,
    config_file: Optional[Union[str, Path]] = None,
    from_run: Optional[str] = None,
    reuse: str = "none",
    source_commit: Optional[str] = None,
    freeze_worktree: bool = False,
    repo_paths: Sequence[str] = (),
    external_sources: Sequence[Union[str, Path]] = (),
    source_scopes: Sequence[str] = (),
    request_id: Optional[str] = None,
    allow_leaks: bool = False,
    prefs_path: Optional[Path] = None,
    profiles_path: Optional[Path] = None,
    profile_config: Optional[_runner_profiles.ProfileConfig] = None,
    aw_home: Optional[Path] = None,
    oc_catalog_probe: Optional[Any] = None,
    agy_catalog_probe: Optional[Any] = None,
    host_capability_checker: Optional[Any] = None,
    opencode_limits_probe: Optional[Any] = None,
    subprocess_runner: Optional[Any] = None,
    now_utc: Optional[datetime.datetime] = None,
) -> EngineResult:
    """Validate all start checks and render the resolved plan without mutating disk (R-02, AC-2)."""
    repo = Path(repo_root)
    ctx = _validate_and_plan_start(
        repo_root=repo,
        kind=kind,
        brief_path=brief_path,
        brief_text=brief_text,
        stdin_stream=stdin_stream,
        slug=slug,
        set_id=set_id,
        as_of=as_of,
        partition=partition,
        from_spec=from_spec,
        incumbent=incumbent,
        research_from=research_from,
        mode=mode,
        roster=roster,
        with_participants=with_participants,
        only=only,
        roles=roles,
        budget_flags=budget_flags,
        gates=gates,
        commit=commit,
        concurrency=concurrency,
        allow_reduced=allow_reduced,
        refine_cap=refine_cap,
        synth_refine_cap=synth_refine_cap,
        max_dispatches=max_dispatches,
        max_seconds=max_seconds,
        retry_budget=retry_budget,
        review=review,
        allow_uncataloged=allow_uncataloged,
        synthesizers=synthesizers,
        selection_mode=selection_mode,
        config_file=config_file,
        from_run=from_run,
        reuse=reuse,
        source_commit=source_commit,
        freeze_worktree=freeze_worktree,
        repo_paths=repo_paths,
        external_sources=external_sources,
        source_scopes=source_scopes,
        request_id=request_id,
        allow_leaks=allow_leaks,
        apply=False,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        profile_config=profile_config,
        aw_home=aw_home,
        oc_catalog_probe=oc_catalog_probe,
        agy_catalog_probe=agy_catalog_probe,
        host_capability_checker=host_capability_checker,
        opencode_limits_probe=opencode_limits_probe,
        subprocess_runner=subprocess_runner,
        now_utc=now_utc,
    )
    brief: _synth_freeze.IngestedBrief = ctx["brief"]
    plan: _synth_budget.SynthExecutionPlan = ctx["plan"]
    resolved_cfg: _synth_config.ResolvedSynthConfig = ctx["resolved_cfg"]
    plan_dict = plan.to_dict()
    brief_arg = (
        str(brief_path)
        if brief_path is not None
        else (f"--brief-text {brief_text}" if brief_text is not None else "-")
    )
    budgets_plain = {lbl: b.to_dict() for lbl, b in plan.budgets.items()}
    explicit_cmd = format_explicit_start_command(
        kind=kind,
        brief_arg=brief_arg if brief_path is not None else "<brief>",
        set_id=brief.set_id,
        slug=brief.base_slug,
        resolved_config=resolved_cfg.to_dict(),
        budgets=budgets_plain,
        as_of=brief.as_of if kind == "research" else None,
        partition=partition if kind == "research" else None,
        from_spec=ctx["from_spec_info"]["id6"] if ctx["from_spec_info"] else None,
        incumbent=incumbent,
        research_from=(
            ctx["research_from_info"]["source_ref"]
            if ctx["research_from_info"]
            else None
        ),
        source_commit=source_commit,
        source_scopes=source_scopes,
        max_seconds=max_seconds,
        apply_flag=True,
    )
    preview_text = _synth_budget.format_plan_preview(plan)
    data: Dict[str, Any] = {
        "plan": plan_dict,
        "preview_text": preview_text,
        "explicit_command": explicit_cmd,
        "brief_title": brief.title,
        "obligation_count": len(brief.obligations.obligations),
        "source_commit": ctx["commit_sha"],
        "from_spec": (
            {
                "id6": ctx["from_spec_info"]["id6"],
                "path": ctx["from_spec_info"]["path"],
                "incumbent": incumbent,
            }
            if ctx["from_spec_info"]
            else None
        ),
        "research_from": (
            {
                "source_ref": ctx["research_from_info"]["source_ref"],
                "id6": ctx["research_from_info"]["id6"],
                "path": ctx["research_from_info"]["path"],
            }
            if ctx["research_from_info"]
            else None
        ),
        "from_run": (
            {
                "run_id": ctx["old_entry"].run_id,
                "reuse": reuse,
                "will_supersede": not ctx["old_entry"].is_terminal,
            }
            if ctx["old_entry"] is not None
            else None
        ),
        "providers": list(resolved_cfg.providers),
        "isolation": {
            p.label: p.capability.isolation for p in resolved_cfg.participants
        },
        "dispatches": plan.dispatches.to_dict(),
        "nn_plan": plan.nn_plan.to_dict(),
        "gates": [g.to_dict() for g in plan.gates],
    }

    return EngineResult(
        cmd=f"synth {kind}",
        exit_code=0,
        outcome="preview",
        state="previewed",
        applied=False,
        verified=True,
        complete=False,
        run_id=None,
        set_id=brief.set_id,
        next=explicit_cmd,
        next_actions=(explicit_cmd,),
        warnings=tuple(ctx["warnings"]),
        message=f"Preview for synth {kind} set {brief.set_id} ({len(resolved_cfg.participants)} participant(s)).",
        data=_redact_payload(repo, data),
        plan=_redact_payload(repo, plan_dict),
    )


def run_start(
    repo_root: Path,
    *,
    kind: str = "spec",
    brief_path: Optional[Union[str, Path]] = None,
    brief_text: Optional[str] = None,
    stdin_stream: Optional[Any] = None,
    slug: Optional[str] = None,
    set_id: Optional[str] = None,
    as_of: Optional[str] = None,
    partition: str = "same",
    from_spec: Optional[str] = None,
    incumbent: str = "hidden",
    research_from: Optional[str] = None,
    mode: Optional[str] = None,
    roster: Optional[str] = None,
    with_participants: Optional[Sequence[str]] = None,
    only: Optional[Union[str, Sequence[str]]] = None,
    roles: Optional[Sequence[str]] = None,
    budget_flags: Optional[Sequence[str]] = None,
    gates: Optional[str] = None,
    commit: Optional[bool] = None,
    concurrency: Optional[int] = None,
    allow_reduced: Optional[bool] = None,
    refine_cap: Optional[int] = None,
    synth_refine_cap: Optional[int] = None,
    max_dispatches: Optional[int] = None,
    max_seconds: Optional[int] = None,
    retry_budget: Optional[int] = None,
    review: Optional[str] = None,
    allow_uncataloged: Optional[Sequence[str]] = None,
    synthesizers: Optional[Sequence[str]] = None,
    selection_mode: Optional[str] = None,
    config_file: Optional[Union[str, Path]] = None,
    from_run: Optional[str] = None,
    reuse: str = "none",
    source_commit: Optional[str] = None,
    freeze_worktree: bool = False,
    repo_paths: Sequence[str] = (),
    external_sources: Sequence[Union[str, Path]] = (),
    source_scopes: Sequence[str] = (),
    request_id: Optional[str] = None,
    prepare_only: bool = False,
    finalize: bool = False,
    finalize_fn: Optional[FinalizeFn] = None,
    allow_leaks: bool = False,
    apply: bool = False,
    prefs_path: Optional[Path] = None,
    profiles_path: Optional[Path] = None,
    profile_config: Optional[_runner_profiles.ProfileConfig] = None,
    aw_home: Optional[Path] = None,
    oc_catalog_probe: Optional[Any] = None,
    agy_catalog_probe: Optional[Any] = None,
    host_capability_checker: Optional[Any] = None,
    opencode_limits_probe: Optional[Any] = None,
    subprocess_runner: Optional[Any] = None,
    subprocess_launcher: Optional[_synth_dispatch.ProcessLauncher] = None,
    oc_export_launcher: Optional[Callable[..., Any]] = None,
    clock_fn: Optional[_synth_dispatch.ClockFn] = None,
    sleep_fn: Optional[_synth_dispatch.SleepFn] = None,
    start_token_fn: Optional[_synth_dispatch.StartTokenFn] = None,
    progress_fn: Optional[ProgressFn] = None,
    install_signals: bool = True,
    has_web_access: bool = True,
    now_utc: Optional[datetime.datetime] = None,
) -> EngineResult:
    """Preview (``apply=False``) or freeze and execute a foreground synth run (``apply=True``)."""
    if not apply:
        return run_preview(
            repo_root,
            kind=kind,
            brief_path=brief_path,
            brief_text=brief_text,
            stdin_stream=stdin_stream,
            slug=slug,
            set_id=set_id,
            as_of=as_of,
            partition=partition,
            from_spec=from_spec,
            incumbent=incumbent,
            research_from=research_from,
            mode=mode,
            roster=roster,
            with_participants=with_participants,
            only=only,
            roles=roles,
            budget_flags=budget_flags,
            gates=gates,
            commit=commit,
            concurrency=concurrency,
            allow_reduced=allow_reduced,
            refine_cap=refine_cap,
            synth_refine_cap=synth_refine_cap,
            max_dispatches=max_dispatches,
            max_seconds=max_seconds,
            retry_budget=retry_budget,
            review=review,
            allow_uncataloged=allow_uncataloged,
            synthesizers=synthesizers,
            selection_mode=selection_mode,
            config_file=config_file,
            from_run=from_run,
            reuse=reuse,
            source_commit=source_commit,
            freeze_worktree=freeze_worktree,
            repo_paths=repo_paths,
            external_sources=external_sources,
            source_scopes=source_scopes,
            request_id=request_id,
            allow_leaks=allow_leaks,
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            profile_config=profile_config,
            aw_home=aw_home,
            oc_catalog_probe=oc_catalog_probe,
            agy_catalog_probe=agy_catalog_probe,
            host_capability_checker=host_capability_checker,
            opencode_limits_probe=opencode_limits_probe,
            subprocess_runner=subprocess_runner,
            now_utc=now_utc,
        )

    repo = Path(repo_root)
    ctx = _validate_and_plan_start(
        repo_root=repo,
        kind=kind,
        brief_path=brief_path,
        brief_text=brief_text,
        stdin_stream=stdin_stream,
        slug=slug,
        set_id=set_id,
        as_of=as_of,
        partition=partition,
        from_spec=from_spec,
        incumbent=incumbent,
        research_from=research_from,
        mode=mode,
        roster=roster,
        with_participants=with_participants,
        only=only,
        roles=roles,
        budget_flags=budget_flags,
        gates=gates,
        commit=commit,
        concurrency=concurrency,
        allow_reduced=allow_reduced,
        refine_cap=refine_cap,
        synth_refine_cap=synth_refine_cap,
        max_dispatches=max_dispatches,
        max_seconds=max_seconds,
        retry_budget=retry_budget,
        review=review,
        allow_uncataloged=allow_uncataloged,
        synthesizers=synthesizers,
        selection_mode=selection_mode,
        config_file=config_file,
        from_run=from_run,
        reuse=reuse,
        source_commit=source_commit,
        freeze_worktree=freeze_worktree,
        repo_paths=repo_paths,
        external_sources=external_sources,
        source_scopes=source_scopes,
        request_id=request_id,
        allow_leaks=allow_leaks,
        apply=True,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        profile_config=profile_config,
        aw_home=aw_home,
        oc_catalog_probe=oc_catalog_probe,
        agy_catalog_probe=agy_catalog_probe,
        host_capability_checker=host_capability_checker,
        opencode_limits_probe=opencode_limits_probe,
        subprocess_runner=subprocess_runner,
        now_utc=now_utc,
    )
    resolved_cfg: _synth_config.ResolvedSynthConfig = ctx["resolved_cfg"]
    plan: _synth_budget.SynthExecutionPlan = ctx["plan"]
    delimiter_token = _synth_templates.generate_delimiter_token()

    prompt_renderer = (
        _synth_templates.make_prompt_renderer(
            repo_root=repo,
            template_dir=resolved_cfg.policy.template_dir,
            use_project_policy=True,
            delimiter_token=delimiter_token,
        )
        if prepare_only
        else None
    )

    budgets_plain = {lbl: b.to_dict() for lbl, b in plan.budgets.items()}

    freeze_res = _synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=resolved_cfg,
        brief_path=brief_path,
        brief_text=brief_text,
        stdin_stream=stdin_stream,
        slug=slug,
        set_id=set_id,
        kind=kind,
        as_of=as_of,
        source_commit=source_commit,
        freeze_worktree=freeze_worktree,
        repo_paths=repo_paths,
        external_sources=ctx["eff_external_sources"],
        source_scopes=source_scopes,
        request_id=request_id,
        prepare_only=prepare_only,
        prompt_renderer=prompt_renderer,
        templates=ctx["template_manifest"],
        from_run=from_run,
        reuse=reuse,
        allow_leaks=allow_leaks,
        now_utc=now_utc,
        budgets=budgets_plain,
    )

    # R-04a: Idempotent --request-id reuse returns existing run immediately without launching
    if freeze_res.request_id_reused:
        nxt, nxt_acts = build_next_actions(
            freeze_res.run_id,
            state=freeze_res.state,
            kind=freeze_res.kind,
            brief_path=freeze_res.brief_path,
        )
        is_clean = freeze_res.state in ("ready-to-finalize", "finalized-clean")
        return EngineResult(
            cmd=f"synth {kind}",
            exit_code=0 if is_clean else 1,
            outcome="ok" if is_clean else "partial",
            state=freeze_res.state,
            applied=True,
            verified=True,
            complete=is_clean,
            run_id=freeze_res.run_id,
            set_id=freeze_res.set_id,
            next=nxt,
            next_actions=nxt_acts,
            warnings=freeze_res.warnings,
            message=f"Reused existing run {freeze_res.run_id} for --request-id {request_id}.",
            data=_redact_payload(
                repo,
                {
                    "request_id_reused": True,
                    "request_id": freeze_res.request_id,
                    "request_digest": freeze_res.request_digest,
                    "brief_id6": freeze_res.brief_id6,
                },
            ),
        )

    # Enrich frozen run.json with budgets, plan, incumbent, research-from, and prepared dispatches
    run_dir = freeze_res.run_dir
    comp = freeze_res.companion_dir
    run_doc = _load_run_doc(run_dir, repo)
    budgets_plain = {lbl: b.to_dict() for lbl, b in plan.budgets.items()}
    run_doc["budgets"] = budgets_plain
    run_doc["plan"] = plan.to_dict()
    run_doc["partition"] = partition
    run_doc["max_seconds"] = max_seconds
    run_doc["delimiter_token"] = delimiter_token
    if brief_path is not None:
        run_doc["original_brief_path"] = _synth_state.repo_relative_posix(
            Path(brief_path), repo
        )
    if ctx["from_spec_info"] is not None:
        run_doc["from_spec"] = {
            "id6": ctx["from_spec_info"]["id6"],
            "path": ctx["from_spec_info"]["path"],
            "sha256": ctx["from_spec_info"]["sha256"],
            "incumbent": incumbent,
        }
        if incumbent == "visible":
            run_doc["independence"] = "incumbent-visible"
    if ctx["research_from_info"] is not None:
        run_doc["research_from"] = {
            "source_ref": ctx["research_from_info"]["source_ref"],
            "id6": ctx["research_from_info"]["id6"],
            "path": ctx["research_from_info"]["path"],
            "sha256": ctx["research_from_info"]["sha256"],
        }
    run_doc["warnings"] = list(
        dict.fromkeys(list(run_doc.get("warnings") or []) + list(ctx["warnings"]))
    )

    # Seed reused candidates from --from-run --reuse generate|refine
    if freeze_res.reused_candidates:
        cands = dict(run_doc.get("candidates") or {})
        loops = dict(run_doc.get("loops") or {})
        for rc in freeze_res.reused_candidates:
            nr = rc.new_record
            lbl = nr.participant or nr.id6
            cands[lbl] = {
                "id6": nr.id6,
                "participant": lbl,
                "record_type": nr.record_type,
                "path": nr.rel_path,
                "revision": 0,
                "rev0_sha256": nr.body_sha256,
                "body_sha256": nr.body_sha256,
                "ace": nr.ace,
                "model": nr.model,
                "identity_class": "unobservable" if nr.model else "unknown",
                "identity_supplied": bool(nr.model),
                "isolation": "enforced",
                "independence": "independent",
                "reused_from": rc.reused_from,
                "failed": False,
                "rejected": False,
            }
            if reuse == "refine" and rc.prior_loop_outcome is not None:
                loops[nr.id6] = {
                    "doc_id6": nr.id6,
                    "outcome": rc.prior_loop_outcome,
                    "done": True,
                    "stale": False,
                }
        run_doc["candidates"] = cands
        run_doc["loops"] = loops

    # Record prepared dispatches for --prepare-only (enabling resume & import --returns)
    if prepare_only:
        gen_stage_name = "generate-spec" if kind == "spec" else "generate-research"
        prepared_dispatches: Dict[str, Dict[str, Any]] = {}
        for idx, p in enumerate(resolved_cfg.participants, start=1):
            did = f"d{idx:03d}"
            pfname = f"{did}-generate-{p.label}.md"
            pmeta = freeze_res.prepared_prompts.get(pfname) or {}
            ppath = comp / "prompts" / pfname
            ptext = ppath.read_text(encoding="utf-8") if ppath.is_file() else ""
            idigest = (
                _extract_input_digest_from_prompt(ptext)
                or f"sha256:{_synth_state.sha256_text(ptext)}"
            )
            prepared_dispatches[did] = {
                "dispatch_id": did,
                "stage": gen_stage_name,
                "participant": p.label,
                "prompt_filename": pfname,
                "prompt_sha256": pmeta.get("sha256") or _synth_state.sha256_text(ptext),
                "input_digest": idigest,
                "status": "planned",
            }
            _synth_state.append_event(
                run_dir,
                "dispatch-planned",
                {
                    "dispatch_id": did,
                    "stage": gen_stage_name,
                    "participant": p.label,
                    "status": "planned",
                    "input_digest": idigest,
                },
                run_id=freeze_res.run_id,
                companion_dir=comp,
                repo_root=repo,
            )
            _synth_state.upsert_dispatch_queue_item(
                run_dir,
                _synth_state.make_dispatch_queue_entry(
                    position=idx,
                    dispatch_id=did,
                    stage=gen_stage_name,
                    participant=p.label,
                    status="planned",
                    setid=freeze_res.set_id,
                ),
            )
        run_doc["prepared_dispatches"] = prepared_dispatches
        _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)
        nxt, nxt_acts = build_next_actions(
            freeze_res.run_id,
            state="prepared",
            kind=kind,
            brief_path=freeze_res.brief_path,
        )
        return EngineResult(
            cmd=f"synth {kind}",
            exit_code=1,
            outcome="partial",
            state="prepared",
            applied=True,
            verified=True,
            complete=False,
            run_id=freeze_res.run_id,
            set_id=freeze_res.set_id,
            next=nxt,
            next_actions=nxt_acts,
            warnings=tuple(run_doc["warnings"]),
            message=f"Prepared run {freeze_res.run_id} with {len(prepared_dispatches)} rendered prompt(s).",
            data=_redact_payload(
                repo,
                {
                    "brief_id6": freeze_res.brief_id6,
                    "request_digest": freeze_res.request_digest,
                    "prepared_prompts": freeze_res.prepared_prompts,
                    "prepared_dispatches": prepared_dispatches,
                    "request_id_reused": False,
                },
            ),
        )

    start_stage = (
        "synthesize"
        if reuse == "refine"
        else ("refine" if reuse == "generate" else "generate")
    )
    run_doc["start_from_stage"] = start_stage
    _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)

    # Acquire per-run lock and execute foreground stage machine
    lock = _synth_state.acquire_run_lock(run_dir)
    try:
        with _EngineRunGuard(run_dir, install_signals=install_signals) as guard:
            result = _execute_stage_machine(
                repo_root=repo,
                run_dir=run_dir,
                run_doc=run_doc,
                companion_dir=comp,
                guard=guard,
                start_from_stage=start_stage,
                subprocess_launcher=subprocess_launcher,
                oc_export_launcher=oc_export_launcher,
                clock_fn=clock_fn,
                sleep_fn=sleep_fn,
                start_token_fn=start_token_fn,
                progress_fn=progress_fn,
                has_web_access=has_web_access,
            )
    finally:
        lock.release()

    # Optional --finalize seam (invoked after releasing our run lock so synth_finalize can lock cleanly)
    if finalize and result.state == "ready-to-finalize":
        return _invoke_finalize_seam(
            repo,
            freeze_res.run_id,
            run_doc,
            result,
            cmd=f"synth {kind}",
            finalize_fn=finalize_fn,
            commit=bool(resolved_cfg.commit),
        )

    return result


# ==================================================================================================
# E-02: run_accept, run_reject, run_decide
# ==================================================================================================


def run_accept(
    repo_root: Path,
    run_selector: str,
    doc_id6: str,
    *,
    edit: bool = False,
    message: Optional[str] = None,
    by_human: bool = False,
) -> EngineResult:
    """Accept a loop, pass a ``--gates each`` stage-gate, or adopt a hand edit at ``artifact-modified``."""
    repo = Path(repo_root)
    entry = _synth_state.resolve_run_selector(repo, run_selector, mutating=True)
    run_dir = entry.run_dir
    run_id = entry.run_id

    lock = _synth_state.acquire_run_lock(run_dir)
    try:
        run_doc = _load_run_doc(run_dir, repo)
        comp = _resolve_companion_dir(run_doc, repo)
        if comp is None:
            raise SynthEngineError(
                "corrupt-run-state",
                f"brief companion directory missing for run {run_id}",
                exit_code=2,
            )
        replayed, _ = _replay_effective_state(run_dir, fail_closed_state=True)
        if not replayed.valid:
            raise SynthEngineError(
                "corrupt-event-log",
                f"run {run_id} event log is corrupt: {replayed.error}",
                exit_code=2,
            )

        doc_rec = _synth_state.resolve_doc_in_run(run_dir, doc_id6)
        cur_state = replayed.state
        cur_reason = replayed.waiting_reason or run_doc.get("waiting_reason")
        modified_list = list(run_doc.get("modified_artifacts") or [])
        is_doc_modified = (
            cur_state == "waiting-for-human"
            and cur_reason == "artifact-modified"
            and any(m.get("id6") == doc_id6 for m in modified_list)
        )

        # ---- Branch A: accept --edit --by-human at artifact-modified (R-87, AC-49) ----
        if edit:
            if not is_doc_modified:
                raise SynthEngineError(
                    "not-artifact-modified",
                    f"record {doc_id6} is not currently stopped at artifact-modified in run {run_id}",
                    exit_code=2,
                )
            if not by_human:
                raise SynthEngineError(
                    "human-attestation-required",
                    "adopting a hand edit with accept --edit requires --by-human (R-87)",
                    exit_code=2,
                )
            edited_body = _read_record_current_body(repo, doc_id6, comp)
            if edited_body is None:
                raise SynthEngineError(
                    "artifact-missing",
                    f"edited file for {doc_id6} could not be read on disk",
                    exit_code=2,
                )
            # Leak-scan edited body before adoption (R-88)
            leaks = _synth_state.scan_text_for_leaks(
                repo, edited_body, f"accept-edit:{doc_id6}"
            )
            if leaks:
                q_path = _synth_state.quarantine_leaked_text(
                    run_dir,
                    label=f"accept-edit-{doc_id6}",
                    text=edited_body,
                    findings=leaks,
                    companion_dir=comp,
                    repo_root=repo,
                )
                _record_state_transition(
                    run_dir,
                    run_doc,
                    "waiting-for-human",
                    repo_root=repo,
                    companion_dir=comp,
                    reason="leak-detected",
                    extra_event={"doc_id6": doc_id6, "quarantine_file": q_path.name},
                )
                raise SynthEngineError(
                    "leak-detected",
                    f"edited body of {doc_id6} failed leak scan ({len(leaks)} finding(s) quarantined)",
                    exit_code=2,
                    detail={"doc_id6": doc_id6, "quarantine_file": q_path.name},
                )

            rev_rec = _synth_state.update_revision(
                repo,
                run_dir,
                id6=doc_id6,
                new_body=edited_body,
                companion_dir=comp,
                actor={"tool": "human", "run_id": run_id},
                run_id=run_id,
            )
            # Update recorded digest & revision and mark downstream stages stale (R-87)
            if doc_id6 in run_doc.get("records", {}):
                run_doc["records"][doc_id6]["revision"] = rev_rec.revision
                run_doc["records"][doc_id6]["body_sha256"] = rev_rec.body_sha256

            stale_stages: List[str] = []
            for lbl, cinfo in (run_doc.get("candidates") or {}).items():
                if isinstance(cinfo, dict) and cinfo.get("id6") == doc_id6:
                    cinfo["revision"] = rev_rec.revision
                    cinfo["body_sha256"] = rev_rec.body_sha256
                    if doc_id6 in run_doc.get("loops", {}):
                        run_doc["loops"][doc_id6]["stale"] = True
                        stale_stages.append(f"refine:{doc_id6}")
                    if run_doc.get("synthesis_completed"):
                        run_doc["synthesis_stale"] = True
                        stale_stages.append("synthesize")
            if run_doc.get("working_doc_id6") == doc_id6:
                if doc_id6 in run_doc.get("loops", {}):
                    run_doc["loops"][doc_id6]["stale"] = True
                    stale_stages.append("synth-refine")
                if run_doc.get("verify_completed"):
                    run_doc["verify_completed"] = False
                    stale_stages.append("verify")

            remaining_mod = [m for m in modified_list if m.get("id6") != doc_id6]
            run_doc["modified_artifacts"] = remaining_mod
            run_doc["stale_stages"] = list(
                dict.fromkeys(list(run_doc.get("stale_stages") or []) + stale_stages)
            )

            _synth_state.append_event(
                run_dir,
                "human-decision",
                {
                    "kind": "accept-edit",
                    "doc_id6": doc_id6,
                    "revision": rev_rec.revision,
                    "body_sha256": rev_rec.body_sha256,
                    "actor": "human",
                    "stale_stages": stale_stages,
                    "message": (message or "").strip() or None,
                    "by_human": True,
                },
                run_id=run_id,
                companion_dir=comp,
                repo_root=repo,
            )
            if not remaining_mod:
                _record_state_transition(
                    run_dir,
                    run_doc,
                    "interrupted",
                    repo_root=repo,
                    companion_dir=comp,
                    reason="artifact-modified-resolved",
                )
            else:
                _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)

            nxt, nxt_acts = build_next_actions(
                run_id,
                state=str(run_doc["state"]),
                waiting_reason=run_doc.get("waiting_reason"),
                kind=str(run_doc["kind"]),
                modified_docs=[str(m.get("id6")) for m in remaining_mod],
            )
            return EngineResult(
                cmd="synth accept",
                exit_code=0,
                outcome="ok",
                state=str(run_doc["state"]),
                applied=True,
                verified=True,
                complete=True,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=nxt,
                next_actions=nxt_acts,
                message=f"Adopted human edit for {doc_id6} as revision {rev_rec.revision}.",
                data=_redact_payload(
                    repo,
                    {
                        "doc_id6": doc_id6,
                        "revision": rev_rec.revision,
                        "actor": "human",
                        "stale_stages": stale_stages,
                    },
                ),
            )

        # ---- Branch B: accept without --edit ----
        if is_doc_modified:
            raise SynthEngineError(
                "accept-edit-required",
                f"record {doc_id6} was modified outside synth; run "
                f"'aw synth accept {run_id} {doc_id6} --edit --by-human' to adopt the edit",
                exit_code=2,
                detail={"run_id": run_id, "doc_id6": doc_id6},
            )

        active_gate = run_doc.get("active_stage_gate")
        in_active_gate = (
            cur_state == "waiting-for-human"
            and cur_reason == "stage-gate"
            and isinstance(active_gate, Mapping)
            and doc_id6 in (active_gate.get("pending_docs") or [])
        )

        if in_active_gate:
            assert isinstance(active_gate, Mapping)
            if not by_human:
                raise SynthEngineError(
                    "human-attestation-required",
                    "accepting a --gates each stage-gate requires --by-human (R-120)",
                    exit_code=2,
                )
            clean_msg = (message or "").strip()
            if not clean_msg:
                raise SynthEngineError(
                    "message-required",
                    "accepting a --gates each stage-gate requires a non-empty --message (R-120)",
                    exit_code=2,
                )
            gate_name = str(active_gate["gate"])
            doc_rev = int(
                (run_doc.get("records") or {}).get(doc_id6, {}).get("revision", 0)
            )
            run_doc.setdefault("stage_gates", {}).setdefault(gate_name, {})[doc_id6] = {
                "accepted": True,
                "revision": doc_rev,
                "message": clean_msg,
                "by_human": True,
                "at": _synth_state.utc_now_iso(),
            }
            remaining_gate = [
                d for d in (active_gate.get("pending_docs") or []) if d != doc_id6
            ]
            run_doc["active_stage_gate"] = {
                **dict(active_gate),
                "pending_docs": remaining_gate,
            }
            _synth_state.append_event(
                run_dir,
                "human-decision",
                {
                    "kind": "stage-gate",
                    "gate": gate_name,
                    "doc_id6": doc_id6,
                    "revision": doc_rev,
                    "message": clean_msg,
                    "by_human": True,
                },
                run_id=run_id,
                companion_dir=comp,
                repo_root=repo,
            )
            _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)
            nxt, nxt_acts = build_next_actions(
                run_id,
                state="waiting-for-human",
                waiting_reason="stage-gate",
                kind=str(run_doc["kind"]),
                pending_gate_docs=remaining_gate,
            )
            if not remaining_gate:
                nxt = f"aw synth resume {run_id} --apply"
                nxt_acts = (nxt, f"aw synth cancel {run_id} --reason <text> --apply")
            return EngineResult(
                cmd="synth accept",
                exit_code=0,
                outcome="ok",
                state=str(run_doc["state"]),
                applied=True,
                verified=True,
                complete=True,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=nxt,
                next_actions=nxt_acts,
                message=f"Accepted stage-gate '{gate_name}' for {doc_id6}.",
                data=_redact_payload(
                    repo,
                    {
                        "doc_id6": doc_id6,
                        "gate": gate_name,
                        "remaining_gate_docs": remaining_gate,
                    },
                ),
            )

        # ---- Loop acceptance (R-96, AC-24b) ----
        ledger = _synth_loops.FindingsLedger.load(comp, run_id=run_id)
        open_mat = ledger.open_material_for_doc(doc_id6, repo)
        open_mat_ids = [str(f.get("id")) for f in open_mat]
        loop_entry = run_doc.get("loops", {}).get(doc_id6)
        cur_outcome = (
            str(loop_entry.get("outcome") or "")
            if isinstance(loop_entry, Mapping)
            else ""
        )
        acceptable_loop = (
            cur_outcome in ("capped-open", "capped-unverified", "oscillating")
            or len(open_mat_ids) > 0
        )
        if not acceptable_loop:
            raise SynthEngineError(
                "not-acceptable",
                f"record {doc_id6} is neither in an open/capped/oscillating loop nor named by an active stage-gate",
                exit_code=2,
                detail={"doc_id6": doc_id6, "loop_outcome": cur_outcome or None},
            )

        needs_human = len(open_mat_ids) > 0 or cur_outcome in (
            "capped-open",
            "capped-unverified",
            "oscillating",
        )
        clean_msg = (message or "").strip()
        if needs_human:
            if not by_human:
                raise SynthEngineError(
                    "human-attestation-required",
                    f"accepting loop for {doc_id6} ({cur_outcome}) requires --by-human (R-96)",
                    exit_code=2,
                )
            if not clean_msg:
                raise SynthEngineError(
                    "message-required",
                    f"accepting loop for {doc_id6} ({cur_outcome}) requires a non-empty --message (R-96)",
                    exit_code=2,
                )

        run_doc.setdefault("loops", {}).setdefault(doc_id6, {})
        run_doc["loops"][doc_id6]["outcome"] = "accepted"
        run_doc["loops"][doc_id6]["accepted_open_findings"] = open_mat_ids
        run_doc["loops"][doc_id6]["accepted_clean"] = len(open_mat_ids) == 0
        run_doc["loops"][doc_id6]["unverified_finding_ids"] = []
        run_doc["loops"][doc_id6]["done"] = True

        _synth_state.append_event(
            run_dir,
            "human-decision",
            {
                "kind": "accept-loop",
                "doc_id6": doc_id6,
                "previous_outcome": cur_outcome,
                "new_outcome": "accepted",
                "open_material_findings": open_mat_ids,
                "message": clean_msg or None,
                "by_human": bool(by_human),
            },
            run_id=run_id,
            companion_dir=comp,
            repo_root=repo,
        )

        # For a working spec, append exact note "synth accept: <message>" via aw specs note (R-96)
        if doc_rec.get("record_type") == "spec" and clean_msg:
            _synth_state.note_working_spec(repo, doc_id6, f"synth accept: {clean_msg}")

        _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)
        nxt, nxt_acts = build_next_actions(
            run_id,
            state=str(run_doc["state"]),
            waiting_reason=run_doc.get("waiting_reason"),
            kind=str(run_doc["kind"]),
            working_doc_id6=run_doc.get("working_doc_id6"),
            has_working_doc=bool(run_doc.get("working_doc_id6")),
        )
        return EngineResult(
            cmd="synth accept",
            exit_code=0,
            outcome="ok",
            state=str(run_doc["state"]),
            applied=True,
            verified=True,
            complete=True,
            run_id=run_id,
            set_id=str(run_doc["set_id"]),
            next=nxt,
            next_actions=nxt_acts,
            message=(
                f"Loop accepted for {doc_id6} "
                f"({len(open_mat_ids)} open material finding(s))."
            ),
            data=_redact_payload(
                repo,
                {
                    "doc_id6": doc_id6,
                    "outcome": "accepted",
                    "clean": len(open_mat_ids) == 0,
                    "open_material_findings": open_mat_ids,
                },
            ),
        )
    finally:
        lock.release()


def run_reject(
    repo_root: Path,
    run_selector: str,
    doc_id6: str,
    *,
    reason: str,
    apply: bool = False,
) -> EngineResult:
    """Reject a candidate, matrix, or working document with regeneration/redo caps (R-44, R-68, R-76, R-98)."""
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise SynthEngineError(
            "reason-required",
            "aw synth reject requires a non-empty --reason",
            exit_code=2,
        )

    repo = Path(repo_root)
    entry = _synth_state.resolve_run_selector(repo, run_selector, mutating=False)
    run_dir = entry.run_dir
    run_id = entry.run_id
    run_doc_probe = _load_run_doc(run_dir, repo)
    if _check_receipt_exists(run_dir, run_doc_probe, repo) or entry.state in (
        "finalized-clean",
        "finalized-with-limitations",
    ):
        raise SynthEngineError(
            "already-finalized",
            f"cannot reject record in already-finalized run {run_id}",
            exit_code=2,
        )
    if entry.is_terminal:
        raise SynthEngineError(
            "run-terminal",
            f"cannot reject record in terminal run {run_id} (state: {entry.state})",
            exit_code=2,
        )

    lock = _synth_state.acquire_run_lock(run_dir)
    try:
        run_doc = _load_run_doc(run_dir, repo)
        comp = _resolve_companion_dir(run_doc, repo)
        if comp is None:
            raise SynthEngineError(
                "corrupt-run-state",
                f"brief companion directory missing for run {run_id}",
                exit_code=2,
            )
        doc_rec = _synth_state.resolve_doc_in_run(run_dir, doc_id6)
        kind = str(run_doc["kind"])
        brief_path_rel = str((run_doc.get("brief") or {}).get("path") or "<brief>")

        rec_type = doc_rec.get("record_type")
        rkind = doc_rec.get("kind")
        run_role = doc_rec.get("run_role")

        is_candidate = (
            rec_type == "research"
            and rkind == "source-draft"
            and run_role in ("candidate", "imported-candidate")
        )
        is_alt_synthesis = (
            rec_type == "research"
            and rkind == "source-draft"
            and run_role == "alternative-synthesis"
        )
        is_matrix = rec_type == "research" and rkind == "reconciliation-report"
        is_working = doc_id6 == run_doc.get("working_doc_id6")

        if not (is_candidate or is_alt_synthesis or is_matrix or is_working):
            raise SynthEngineError(
                "cannot-reject-record",
                f"record {doc_id6} ({rkind or rec_type}) cannot be rejected",
                exit_code=2,
            )

        # ---- Candidate rejection (R-76, R-98, AC-29c, AC-43) ----
        if is_candidate:
            if run_doc.get("synthesize_launched") or run_doc.get("synthesis_completed"):
                raise SynthEngineError(
                    "candidate-already-synthesized",
                    f"cannot reject candidate {doc_id6} after synthesize has started; "
                    f"start a new run with --from-run {run_id} --reuse generate or --reuse none",
                    exit_code=2,
                    detail={
                        "run_id": run_id,
                        "doc_id6": doc_id6,
                        "alternatives": [
                            f"--from-run {run_id} --reuse generate",
                            f"--from-run {run_id} --reuse none",
                        ],
                    },
                )
            participant = str(doc_rec.get("participant") or "")
            if not participant:
                for lbl, cinfo in (run_doc.get("candidates") or {}).items():
                    if isinstance(cinfo, Mapping) and cinfo.get("id6") == doc_id6:
                        participant = lbl
                        break
            prev_count = int(
                (run_doc.get("candidate_rejections") or {}).get(participant, 0)
            )
            will_hit_cap = prev_count >= MAX_CANDIDATE_REGENERATIONS

            if not apply:
                return EngineResult(
                    cmd="synth reject",
                    exit_code=0,
                    outcome="preview",
                    state=str(run_doc["state"]),
                    applied=False,
                    verified=True,
                    complete=False,
                    run_id=run_id,
                    set_id=str(run_doc["set_id"]),
                    next=f"aw synth reject {run_id} {doc_id6} --reason {shlex.quote(clean_reason)} --apply",
                    next_actions=(
                        f"aw synth reject {run_id} {doc_id6} --reason {shlex.quote(clean_reason)} --apply",
                    ),
                    message=(
                        f"Preview: rejecting candidate {doc_id6} ({participant}) will "
                        + (
                            "hit stage-rejected-cap (second rejection)."
                            if will_hit_cap
                            else "archive it with outcome rejected and requeue regeneration."
                        )
                    ),
                    data=_redact_payload(
                        repo,
                        {
                            "doc_id6": doc_id6,
                            "participant": participant,
                            "will_hit_cap": will_hit_cap,
                            "reason": clean_reason,
                        },
                    ),
                )

            if will_hit_cap:
                _synth_state.append_event(
                    run_dir,
                    "human-decision",
                    {
                        "kind": "reject-candidate",
                        "doc_id6": doc_id6,
                        "participant": participant,
                        "reason": clean_reason,
                        "cap_reached": True,
                    },
                    run_id=run_id,
                    companion_dir=comp,
                    repo_root=repo,
                )
                _record_state_transition(
                    run_dir,
                    run_doc,
                    "waiting-for-human",
                    repo_root=repo,
                    companion_dir=comp,
                    reason="stage-rejected-cap",
                    extra_event={"doc_id6": doc_id6, "participant": participant},
                )
                nxt, nxt_acts = build_next_actions(
                    run_id,
                    state="waiting-for-human",
                    waiting_reason="stage-rejected-cap",
                    kind=kind,
                    brief_path=brief_path_rel,
                    has_working_doc=bool(run_doc.get("working_doc_id6")),
                )
                return EngineResult(
                    cmd="synth reject",
                    exit_code=1,
                    outcome="partial",
                    state="waiting-for-human",
                    reason="stage-rejected-cap",
                    applied=True,
                    verified=True,
                    complete=False,
                    run_id=run_id,
                    set_id=str(run_doc["set_id"]),
                    next=nxt,
                    next_actions=nxt_acts,
                    message=f"Candidate {doc_id6} ({participant}) rejected a second time; stage-rejected-cap reached.",
                    data=_redact_payload(
                        repo,
                        {
                            "doc_id6": doc_id6,
                            "participant": participant,
                            "cap_reached": True,
                        },
                    ),
                )

            # Archive old candidate with outcome rejected via owner verbs (R-76, R-68)
            _synth_state.transition_research_record(
                repo, doc_id6, "archive", outcome="rejected"
            )
            run_doc.setdefault("candidate_rejections", {})[participant] = prev_count + 1
            run_doc.setdefault("pending_regenerations", {})[participant] = doc_id6
            if participant in run_doc.get("candidates", {}):
                run_doc["candidates"][participant]["rejected"] = True
            if doc_id6 in run_doc.get("records", {}):
                run_doc["records"][doc_id6]["status"] = "archive"
                run_doc["records"][doc_id6]["outcome"] = "rejected"
            # Clear pre-synthesize stage gate for this rejected candidate
            if isinstance(run_doc.get("stage_gates"), dict):
                run_doc["stage_gates"].pop("before-synthesize", None)
            run_doc["active_stage_gate"] = None

            _synth_state.append_event(
                run_dir,
                "human-decision",
                {
                    "kind": "reject-candidate",
                    "doc_id6": doc_id6,
                    "participant": participant,
                    "reason": clean_reason,
                    "requeued": True,
                },
                run_id=run_id,
                companion_dir=comp,
                repo_root=repo,
            )
            _record_state_transition(
                run_dir,
                run_doc,
                "interrupted",
                repo_root=repo,
                companion_dir=comp,
                reason="candidate-rejected-requeued",
            )
            nxt = f"aw synth resume {run_id} --apply"
            return EngineResult(
                cmd="synth reject",
                exit_code=0,
                outcome="ok",
                state="interrupted",
                applied=True,
                verified=True,
                complete=True,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=nxt,
                next_actions=(nxt, f"aw synth cancel {run_id} --reason <text> --apply"),
                message=f"Rejected candidate {doc_id6} ({participant}); archived as rejected and requeued regeneration.",
                data=_redact_payload(
                    repo,
                    {
                        "doc_id6": doc_id6,
                        "participant": participant,
                        "supersedes_pending": doc_id6,
                        "requeued": True,
                    },
                ),
            )

        # ---- Alternative synthesis rejection (12sej-sef30, R-44, R-68) ----
        if is_alt_synthesis:
            if run_doc.get("synth_refine_started"):
                raise SynthEngineError(
                    "use-from-run",
                    f"cannot reject alternative synthesis {doc_id6} after synth-refine has started; "
                    f"start a new run with --from-run {run_id} --reuse refine",
                    exit_code=2,
                    detail={
                        "run_id": run_id,
                        "doc_id6": doc_id6,
                        "next": f"aw synth {kind} {brief_path_rel} --from-run {run_id} --reuse refine --apply",
                    },
                )

            alt_participant = str(doc_rec.get("participant") or "")
            if not alt_participant and isinstance(
                run_doc.get("alternative_syntheses"), Mapping
            ):
                for lbl, ainfo in run_doc["alternative_syntheses"].items():
                    if isinstance(ainfo, Mapping) and ainfo.get("id6") == doc_id6:
                        alt_participant = str(ainfo.get("participant") or lbl)
                        break

            synth_rej_count = int(run_doc.get("synthesis_rejections", 0))
            will_hit_cap = synth_rej_count >= MAX_SYNTHESIS_REJECTIONS

            if not apply:
                return EngineResult(
                    cmd="synth reject",
                    exit_code=0,
                    outcome="preview",
                    state=str(run_doc["state"]),
                    applied=False,
                    verified=True,
                    complete=False,
                    run_id=run_id,
                    set_id=str(run_doc["set_id"]),
                    next=f"aw synth reject {run_id} {doc_id6} --reason {shlex.quote(clean_reason)} --apply",
                    next_actions=(
                        f"aw synth reject {run_id} {doc_id6} --reason {shlex.quote(clean_reason)} --apply",
                    ),
                    message=(
                        f"Preview: rejecting alternative synthesis {doc_id6} ({alt_participant}) will "
                        + (
                            "hit stage-rejected-cap."
                            if will_hit_cap
                            else "archive it with outcome rejected and regenerate on resume."
                        )
                    ),
                    data=_redact_payload(
                        repo,
                        {
                            "doc_id6": doc_id6,
                            "participant": alt_participant,
                            "synthesis_rejections": synth_rej_count,
                            "will_hit_cap": will_hit_cap,
                            "reason": clean_reason,
                        },
                    ),
                )

            if will_hit_cap:
                _synth_state.append_event(
                    run_dir,
                    "human-decision",
                    {
                        "kind": "reject-alternative-synthesis",
                        "doc_id6": doc_id6,
                        "participant": alt_participant,
                        "reason": clean_reason,
                        "cap_reached": True,
                    },
                    run_id=run_id,
                    companion_dir=comp,
                    repo_root=repo,
                )
                _record_state_transition(
                    run_dir,
                    run_doc,
                    "waiting-for-human",
                    repo_root=repo,
                    companion_dir=comp,
                    reason="stage-rejected-cap",
                    extra_event={
                        "doc_id6": doc_id6,
                        "synthesis_rejections": synth_rej_count,
                    },
                )
                nxt, nxt_acts = build_next_actions(
                    run_id,
                    state="waiting-for-human",
                    waiting_reason="stage-rejected-cap",
                    kind=kind,
                    brief_path=brief_path_rel,
                    has_working_doc=bool(run_doc.get("working_doc_id6")),
                )
                return EngineResult(
                    cmd="synth reject",
                    exit_code=1,
                    outcome="partial",
                    state="waiting-for-human",
                    reason="stage-rejected-cap",
                    applied=True,
                    verified=True,
                    complete=False,
                    run_id=run_id,
                    set_id=str(run_doc["set_id"]),
                    next=nxt,
                    next_actions=nxt_acts,
                    message="Alternative synthesis rejection reached stage-rejected-cap.",
                    data=_redact_payload(
                        repo,
                        {
                            "doc_id6": doc_id6,
                            "participant": alt_participant,
                            "synthesis_rejections": synth_rej_count,
                            "cap_reached": True,
                        },
                    ),
                )

            _synth_state.transition_research_record(
                repo, doc_id6, "archive", outcome="rejected"
            )
            if doc_id6 in run_doc.get("records", {}):
                run_doc["records"][doc_id6]["status"] = "archive"
                run_doc["records"][doc_id6]["outcome"] = "rejected"
            if isinstance(run_doc.get("alternative_syntheses"), dict):
                if alt_participant in run_doc["alternative_syntheses"]:
                    run_doc["alternative_syntheses"][alt_participant]["rejected"] = True
                else:
                    for ainfo in run_doc["alternative_syntheses"].values():
                        if isinstance(ainfo, dict) and ainfo.get("id6") == doc_id6:
                            ainfo["rejected"] = True
            if alt_participant:
                run_doc.setdefault("pending_alt_regenerations", {})[alt_participant] = (
                    doc_id6
                )

            # Archive any pending selector assessment record and clear pending selection
            prior_sel = run_doc.get("synthesis_selection")
            if isinstance(prior_sel, Mapping) and prior_sel.get("assessment_id6"):
                sel_aid = str(prior_sel["assessment_id6"])
                with contextlib.suppress(Exception):
                    _synth_state.transition_research_record(
                        repo, sel_aid, "archive", outcome="rejected"
                    )
                if sel_aid in run_doc.get("records", {}):
                    run_doc["records"][sel_aid]["status"] = "archive"
                    run_doc["records"][sel_aid]["outcome"] = "rejected"
            run_doc["synthesis_selection"] = None
            sel_map_file = run_dir / _synth_synthesis.SELECTOR_LABEL_MAP_FILENAME
            if sel_map_file.is_file():
                with contextlib.suppress(OSError):
                    sel_map_file.unlink()

            # If a matrix was already published before synth-refine started (e.g. paused at
            # decision-needed), archive it as rejected so redo publishes a single superseding matrix.
            prior_mat_id6 = run_doc.get("matrix_id6")
            if prior_mat_id6:
                with contextlib.suppress(Exception):
                    _synth_state.flush_deferred_body(repo, str(prior_mat_id6), comp)
                with contextlib.suppress(Exception):
                    _synth_state.transition_research_record(
                        repo, str(prior_mat_id6), "archive", outcome="rejected"
                    )
                if str(prior_mat_id6) in run_doc.get("records", {}):
                    run_doc["records"][str(prior_mat_id6)]["status"] = "archive"
                    run_doc["records"][str(prior_mat_id6)]["outcome"] = "rejected"
                run_doc["supersedes_matrix_id6"] = str(prior_mat_id6)
                run_doc["matrix_id6"] = None

            run_doc["synthesis_rejections"] = synth_rej_count + 1
            run_doc["synthesis_completed"] = False
            run_doc["synthesis_stale"] = True
            run_doc["conflicts"] = []
            run_doc["active_stage_gate"] = None

            _synth_state.append_event(
                run_dir,
                "human-decision",
                {
                    "kind": "reject-alternative-synthesis",
                    "doc_id6": doc_id6,
                    "participant": alt_participant,
                    "reason": clean_reason,
                    "redo_number": synth_rej_count + 1,
                },
                run_id=run_id,
                companion_dir=comp,
                repo_root=repo,
            )
            _record_state_transition(
                run_dir,
                run_doc,
                "interrupted",
                repo_root=repo,
                companion_dir=comp,
                reason="alternative-synthesis-rejected-requeued",
            )
            nxt = f"aw synth resume {run_id} --apply"
            return EngineResult(
                cmd="synth reject",
                exit_code=0,
                outcome="ok",
                state="interrupted",
                applied=True,
                verified=True,
                complete=True,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=nxt,
                next_actions=(nxt, f"aw synth cancel {run_id} --reason <text> --apply"),
                message=(
                    f"Rejected alternative synthesis {doc_id6} ({alt_participant}); "
                    f"archived as rejected and requeued regeneration."
                ),
                data=_redact_payload(
                    repo,
                    {
                        "doc_id6": doc_id6,
                        "participant": alt_participant,
                        "supersedes_pending": doc_id6,
                        "synthesis_rejections": synth_rej_count + 1,
                        "requeued": True,
                    },
                ),
            )

        # ---- Matrix or Working Document rejection (R-44, AC-29, AC-29b) ----
        if run_doc.get("synth_refine_started"):
            raise SynthEngineError(
                "use-from-run",
                f"cannot reject working document/matrix {doc_id6} after synth-refine has started; "
                f"start a new run with --from-run {run_id} --reuse refine",
                exit_code=2,
                detail={
                    "run_id": run_id,
                    "doc_id6": doc_id6,
                    "next": f"aw synth {kind} {brief_path_rel} --from-run {run_id} --reuse refine --apply",
                },
            )

        synth_rej_count = int(run_doc.get("synthesis_rejections", 0))
        will_hit_cap = synth_rej_count >= MAX_SYNTHESIS_REJECTIONS
        matrix_id6 = run_doc.get("matrix_id6")

        if not apply:
            return EngineResult(
                cmd="synth reject",
                exit_code=0,
                outcome="preview",
                state=str(run_doc["state"]),
                applied=False,
                verified=True,
                complete=False,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=f"aw synth reject {run_id} {doc_id6} --reason {shlex.quote(clean_reason)} --apply",
                next_actions=(
                    f"aw synth reject {run_id} {doc_id6} --reason {shlex.quote(clean_reason)} --apply",
                ),
                message=(
                    f"Preview: rejecting synthesis ({doc_id6}) will "
                    + (
                        "hit stage-rejected-cap (third rejection)."
                        if will_hit_cap
                        else "archive old matrix as rejected and redo synthesis revising the working record in place."
                    )
                ),
                data=_redact_payload(
                    repo,
                    {
                        "doc_id6": doc_id6,
                        "matrix_id6": matrix_id6,
                        "synthesis_rejections": synth_rej_count,
                        "will_hit_cap": will_hit_cap,
                        "reason": clean_reason,
                    },
                ),
            )

        if will_hit_cap:
            _synth_state.append_event(
                run_dir,
                "human-decision",
                {
                    "kind": "reject-synthesis",
                    "doc_id6": doc_id6,
                    "matrix_id6": matrix_id6,
                    "reason": clean_reason,
                    "cap_reached": True,
                },
                run_id=run_id,
                companion_dir=comp,
                repo_root=repo,
            )
            _record_state_transition(
                run_dir,
                run_doc,
                "waiting-for-human",
                repo_root=repo,
                companion_dir=comp,
                reason="stage-rejected-cap",
                extra_event={
                    "doc_id6": doc_id6,
                    "synthesis_rejections": synth_rej_count,
                },
            )
            nxt, nxt_acts = build_next_actions(
                run_id,
                state="waiting-for-human",
                waiting_reason="stage-rejected-cap",
                kind=kind,
                brief_path=brief_path_rel,
                has_working_doc=bool(run_doc.get("working_doc_id6")),
            )
            return EngineResult(
                cmd="synth reject",
                exit_code=1,
                outcome="partial",
                state="waiting-for-human",
                reason="stage-rejected-cap",
                applied=True,
                verified=True,
                complete=False,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=nxt,
                next_actions=nxt_acts,
                message="Synthesis rejected a third time; stage-rejected-cap reached.",
                data=_redact_payload(
                    repo,
                    {
                        "doc_id6": doc_id6,
                        "synthesis_rejections": synth_rej_count,
                        "cap_reached": True,
                    },
                ),
            )

        # Flush and archive the old matrix with outcome rejected (R-44, R-68, R-97)
        if matrix_id6:
            with contextlib.suppress(Exception):
                _synth_state.flush_deferred_body(repo, str(matrix_id6), comp)
            _synth_state.transition_research_record(
                repo, str(matrix_id6), "archive", outcome="rejected"
            )
            if str(matrix_id6) in run_doc.get("records", {}):
                run_doc["records"][str(matrix_id6)]["status"] = "archive"
                run_doc["records"][str(matrix_id6)]["outcome"] = "rejected"
            run_doc["supersedes_matrix_id6"] = str(matrix_id6)

        # In multi-synthesizer runs, also archive all active alternative syntheses and selector assessment
        raw_alts_rej = run_doc.get("alternative_syntheses")
        alt_vals_rej = (
            list(raw_alts_rej.values())
            if isinstance(raw_alts_rej, Mapping)
            else (
                list(raw_alts_rej)
                if isinstance(raw_alts_rej, Sequence)
                and not isinstance(raw_alts_rej, (str, bytes))
                else []
            )
        )
        for ainfo in alt_vals_rej:
            if not isinstance(ainfo, Mapping):
                continue
            if ainfo.get("rejected") or ainfo.get("failed"):
                continue
            aid6 = str(ainfo.get("id6") or "").strip()
            if not aid6:
                continue
            with contextlib.suppress(Exception):
                _synth_state.transition_research_record(
                    repo, aid6, "archive", outcome="rejected"
                )
            if aid6 in run_doc.get("records", {}):
                run_doc["records"][aid6]["status"] = "archive"
                run_doc["records"][aid6]["outcome"] = "rejected"
        prior_sel_rej = run_doc.get("synthesis_selection")
        if isinstance(prior_sel_rej, Mapping) and prior_sel_rej.get("assessment_id6"):
            sel_aid = str(prior_sel_rej["assessment_id6"])
            with contextlib.suppress(Exception):
                _synth_state.transition_research_record(
                    repo, sel_aid, "archive", outcome="rejected"
                )
            if sel_aid in run_doc.get("records", {}):
                run_doc["records"][sel_aid]["status"] = "archive"
                run_doc["records"][sel_aid]["outcome"] = "rejected"
        if raw_alts_rej:
            run_doc["alternative_syntheses"] = {}
        run_doc["pending_alt_regenerations"] = {}
        run_doc["synthesis_selection"] = None
        sel_map_file = run_dir / _synth_synthesis.SELECTOR_LABEL_MAP_FILENAME
        if sel_map_file.is_file():
            with contextlib.suppress(OSError):
                sel_map_file.unlink()

        run_doc["synthesis_rejections"] = synth_rej_count + 1
        run_doc["synthesis_completed"] = False
        run_doc["synthesis_stale"] = True
        run_doc["conflicts"] = []
        run_doc["active_stage_gate"] = None

        _synth_state.append_event(
            run_dir,
            "human-decision",
            {
                "kind": "reject-synthesis",
                "doc_id6": doc_id6,
                "matrix_id6": matrix_id6,
                "reason": clean_reason,
                "redo_number": synth_rej_count + 1,
            },
            run_id=run_id,
            companion_dir=comp,
            repo_root=repo,
        )
        _record_state_transition(
            run_dir,
            run_doc,
            "interrupted",
            repo_root=repo,
            companion_dir=comp,
            reason="synthesis-rejected-requeued",
        )
        nxt = f"aw synth resume {run_id} --apply"
        return EngineResult(
            cmd="synth reject",
            exit_code=0,
            outcome="ok",
            state="interrupted",
            applied=True,
            verified=True,
            complete=True,
            run_id=run_id,
            set_id=str(run_doc["set_id"]),
            next=nxt,
            next_actions=(nxt, f"aw synth cancel {run_id} --reason <text> --apply"),
            message=(
                f"Rejected synthesis ({doc_id6}); archived matrix {matrix_id6} as rejected "
                f"(redo {synth_rej_count + 1} of {MAX_SYNTHESIS_REJECTIONS})."
            ),
            data=_redact_payload(
                repo,
                {
                    "doc_id6": doc_id6,
                    "archived_matrix_id6": matrix_id6,
                    "synthesis_rejections": synth_rej_count + 1,
                    "working_doc_id6": run_doc.get("working_doc_id6"),
                },
            ),
        )
    finally:
        lock.release()


def run_decide(
    repo_root: Path,
    run_selector: str,
    target_id: str,
    *,
    choose: Optional[str] = None,
    message: Optional[str] = None,
    recover_result: Optional[Union[str, Path]] = None,
    abandon_attempt: bool = False,
    reason: Optional[str] = None,
    by_human: bool = False,
    apply: bool = False,
) -> EngineResult:
    """Resolve a synthesis conflict (``--choose``) or ``unknown-outcome`` dispatch (R-46, R-86a)."""
    mode_count = sum(
        [choose is not None, recover_result is not None, bool(abandon_attempt)]
    )
    if mode_count != 1:
        raise SynthEngineError(
            "invalid-decide-mode",
            "aw synth decide requires exactly one of --choose, --recover-result, or --abandon-attempt",
            exit_code=2,
        )

    repo = Path(repo_root)
    entry = _synth_state.resolve_run_selector(repo, run_selector, mutating=True)
    run_dir = entry.run_dir
    run_id = entry.run_id

    lock = _synth_state.acquire_run_lock(run_dir)
    try:
        run_doc = _load_run_doc(run_dir, repo)
        comp = _resolve_companion_dir(run_doc, repo)
        if comp is None:
            raise SynthEngineError(
                "corrupt-run-state",
                f"brief companion directory missing for run {run_id}",
                exit_code=2,
            )

        # ---- Mode 1: Conflict or synthesis selection resolution --choose (immediate without --apply, Section 3.6) ----
        if choose is not None:
            if target_id.strip().lower() == "selection":
                if _check_receipt_exists(run_dir, run_doc, repo) or entry.state in (
                    "finalized-clean",
                    "finalized-with-limitations",
                ):
                    raise SynthEngineError(
                        "already-finalized",
                        f"cannot record synthesis selection for already-finalized run {run_id}",
                        exit_code=2,
                    )
                if entry.is_terminal:
                    raise SynthEngineError(
                        "run-terminal",
                        f"cannot record synthesis selection for terminal run {run_id} (state: {entry.state})",
                        exit_code=2,
                    )
                if not by_human:
                    raise SynthEngineError(
                        "human-attestation-required",
                        "aw synth decide selection --choose requires --by-human",
                        exit_code=2,
                    )
                clean_msg = (message or "").strip()
                if not clean_msg:
                    raise SynthEngineError(
                        "message-required",
                        "aw synth decide selection --choose requires a non-empty --message",
                        exit_code=2,
                    )

                existing_sel = run_doc.get("synthesis_selection")
                if isinstance(existing_sel, Mapping) and existing_sel.get(
                    "selected_id6"
                ):
                    raise SynthEngineError(
                        "selection-already-decided",
                        f"synthesis selection is already decided in run {run_id} "
                        f"(selected {existing_sel['selected_id6']})",
                        exit_code=2,
                    )

                pending_alts, _sel_rec = _pending_alternatives_for_actions(run_doc)
                if not pending_alts:
                    raise SynthEngineError(
                        "selection-not-pending",
                        f"run {run_id} has no pending alternative syntheses awaiting selection",
                        exit_code=2,
                    )

                # Load private selector label map ONLY when selector ran and wrote it
                sel_map_path = run_dir / _synth_synthesis.SELECTOR_LABEL_MAP_FILENAME
                blind_to_id6: Dict[str, str] = {}
                if sel_map_path.is_file():
                    with contextlib.suppress(OSError, ValueError):
                        raw_smap = json.loads(sel_map_path.read_text(encoding="utf-8"))
                        if isinstance(raw_smap, Mapping) and isinstance(
                            raw_smap.get("entries"), Mapping
                        ):
                            for blbl, bentry in raw_smap["entries"].items():
                                if isinstance(bentry, Mapping) and bentry.get(
                                    "doc_id6"
                                ):
                                    blind_to_id6[str(blbl)] = str(bentry["doc_id6"])

                alt_by_id6 = {a["id6"]: a for a in pending_alts}
                alts_by_part: Dict[str, List[Dict[str, Any]]] = {}
                for a in pending_alts:
                    alts_by_part.setdefault(a["participant"], []).append(a)

                chosen_raw = choose.strip()
                matched_alt: Optional[Dict[str, Any]] = None
                matched_blind: Optional[str] = None

                if chosen_raw == "recommendation":
                    rec_lbl = (
                        str(
                            existing_sel.get("recommendation")
                            or existing_sel.get("recommendation_blind_label")
                            or ""
                        ).strip()
                        if isinstance(existing_sel, Mapping)
                        else ""
                    )
                    rec_id6 = blind_to_id6.get(rec_lbl) if rec_lbl else None
                    if rec_id6 and rec_id6 in alt_by_id6:
                        matched_alt = alt_by_id6[rec_id6]
                        matched_blind = rec_lbl
                elif chosen_raw in alt_by_id6:
                    matched_alt = alt_by_id6[chosen_raw]
                elif chosen_raw in alts_by_part and len(alts_by_part[chosen_raw]) == 1:
                    matched_alt = alts_by_part[chosen_raw][0]
                elif (
                    chosen_raw in blind_to_id6
                    and blind_to_id6[chosen_raw] in alt_by_id6
                ):
                    matched_alt = alt_by_id6[blind_to_id6[chosen_raw]]
                    matched_blind = chosen_raw

                if matched_alt is None:
                    allowed = [a["id6"] for a in pending_alts] + [
                        a["participant"] for a in pending_alts
                    ]
                    if blind_to_id6:
                        allowed.extend(sorted(blind_to_id6.keys()))
                        if isinstance(existing_sel, Mapping) and (
                            existing_sel.get("recommendation")
                            or existing_sel.get("recommendation_blind_label")
                        ):
                            allowed.append("recommendation")
                    raise SynthEngineError(
                        "unknown-option",
                        f"option {chosen_raw!r} does not match any pending alternative synthesis "
                        f"(allowed: {', '.join(dict.fromkeys(allowed))})",
                        exit_code=2,
                        detail={"allowed_options": list(dict.fromkeys(allowed))},
                    )

                decided_at = _synth_state.utc_now_iso()
                sel_entry: Dict[str, Any] = {
                    "kind": "synthesis-selection",
                    "selected_id6": matched_alt["id6"],
                    "selected_participant": matched_alt["participant"],
                    "selected_blind_label": matched_blind,
                    "chosen_input": chosen_raw,
                    "message": clean_msg,
                    "by_human": True,
                    "at": decided_at,
                }
                _synth_state.append_event(
                    run_dir,
                    "human-decision",
                    sel_entry,
                    run_id=run_id,
                    companion_dir=comp,
                    repo_root=repo,
                )

                # Persist <C>/decisions.json (do NOT touch <C>/matrix.md or call note_working_spec)
                sel_dec_path = comp / "decisions.json"
                existing_sel_dec_list: List[Dict[str, Any]] = []
                if sel_dec_path.is_file():
                    with contextlib.suppress(OSError, ValueError):
                        loaded = json.loads(sel_dec_path.read_text(encoding="utf-8"))
                        if isinstance(loaded, dict) and isinstance(
                            loaded.get("decisions"), list
                        ):
                            existing_sel_dec_list = list(loaded["decisions"])
                existing_sel_dec_list.append(sel_entry)
                _synth_state.mirror_companion_provenance(
                    run_dir,
                    comp,
                    repo_root=repo,
                    decisions={
                        "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
                        "run_id": run_id,
                        "decisions": existing_sel_dec_list,
                    },
                )

                updated_sel = (
                    copy.deepcopy(dict(existing_sel))
                    if isinstance(existing_sel, Mapping)
                    else {}
                )
                updated_sel.update(
                    {
                        "selected_id6": matched_alt["id6"],
                        "selected_participant": matched_alt["participant"],
                        "selected_blind_label": matched_blind,
                        "rationale": clean_msg,
                        "mode": "maintainer",
                        "needs": "none",
                        "chosen_input": chosen_raw,
                        "decided_at": decided_at,
                        "decided_by": "human",
                    }
                )
                run_doc["synthesis_selection"] = updated_sel
                _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)

                nxt = f"aw synth resume {run_id} --apply"
                return EngineResult(
                    cmd="synth decide",
                    exit_code=0,
                    outcome="ok",
                    state=str(run_doc["state"]),
                    applied=True,
                    verified=True,
                    complete=True,
                    run_id=run_id,
                    set_id=str(run_doc["set_id"]),
                    next=nxt,
                    next_actions=(
                        nxt,
                        f"aw synth cancel {run_id} --reason <text> --apply",
                    ),
                    message=(
                        f"Recorded synthesis selection: chose {matched_alt['id6']} "
                        f"({matched_alt['participant']})."
                    ),
                    data=_redact_payload(
                        repo,
                        {
                            "selected_id6": matched_alt["id6"],
                            "selected_participant": matched_alt["participant"],
                            "selected_blind_label": matched_blind,
                            "chosen_input": chosen_raw,
                            "mode": "maintainer",
                        },
                    ),
                )

            if not by_human:
                raise SynthEngineError(
                    "human-attestation-required",
                    "aw synth decide --choose requires --by-human (R-46)",
                    exit_code=2,
                )
            clean_msg = (message or "").strip()
            if not clean_msg:
                raise SynthEngineError(
                    "message-required",
                    "aw synth decide --choose requires a non-empty --message (R-46)",
                    exit_code=2,
                )
            cid = target_id.strip()
            if not _CONFLICT_ID_RE.match(cid):
                raise SynthEngineError(
                    "unknown-conflict",
                    f"invalid conflict id {cid!r} (expected X-<n>)",
                    exit_code=2,
                )
            conflicts = list(run_doc.get("conflicts") or [])
            match_idx: Optional[int] = None
            for idx, c in enumerate(conflicts):
                if isinstance(c, Mapping) and str(c.get("id")) == cid:
                    match_idx = idx
                    break
            if match_idx is None:
                raise SynthEngineError(
                    "unknown-conflict",
                    f"conflict {cid!r} does not exist in run {run_id}",
                    exit_code=2,
                )
            conflict = dict(conflicts[match_idx])
            if conflict.get("decided"):
                raise SynthEngineError(
                    "conflict-already-decided",
                    f"conflict {cid!r} is already decided in run {run_id}",
                    exit_code=2,
                )

            raw_options = conflict.get("options") or []
            option_names: List[str] = []
            for opt in raw_options:
                if isinstance(opt, Mapping):
                    lbl = (
                        opt.get("label")
                        or opt.get("id")
                        or opt.get("option")
                        or opt.get("name")
                    )
                    if lbl is not None:
                        option_names.append(str(lbl))
                elif isinstance(opt, str):
                    option_names.append(opt)

            chosen_raw = choose.strip()
            if chosen_raw == "recommendation":
                rec_val = conflict.get("recommendation")
                chosen_val = str(rec_val) if rec_val is not None else "recommendation"
            elif chosen_raw in option_names:
                chosen_val = chosen_raw
            else:
                raise SynthEngineError(
                    "unknown-option",
                    f"option {chosen_raw!r} is not listed for conflict {cid} "
                    f"(allowed: {', '.join(option_names + ['recommendation'])})",
                    exit_code=2,
                    detail={"conflict_id": cid, "allowed_options": option_names},
                )

            conflict["decided"] = True
            conflict["chosen"] = chosen_val
            conflict["chosen_input"] = chosen_raw
            conflict["decision_message"] = clean_msg
            conflict["decided_at"] = _synth_state.utc_now_iso()
            conflict["decided_by"] = "human"
            conflicts[match_idx] = conflict
            run_doc["conflicts"] = conflicts

            decision_entry = {
                "kind": "conflict-decision",
                "conflict_id": cid,
                "chosen": chosen_val,
                "chosen_input": chosen_raw,
                "message": clean_msg,
                "by_human": True,
                "at": conflict["decided_at"],
            }
            _synth_state.append_event(
                run_dir,
                "human-decision",
                decision_entry,
                run_id=run_id,
                companion_dir=comp,
                repo_root=repo,
            )

            # Persist <C>/decisions.json
            dec_path = comp / "decisions.json"
            existing_dec_list: List[Dict[str, Any]] = []
            if dec_path.is_file():
                with contextlib.suppress(OSError, ValueError):
                    loaded = json.loads(dec_path.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict) and isinstance(
                        loaded.get("decisions"), list
                    ):
                        existing_dec_list = list(loaded["decisions"])
            existing_dec_list.append(decision_entry)
            _synth_state.mirror_companion_provenance(
                run_dir,
                comp,
                repo_root=repo,
                decisions={
                    "synth_schema": _synth_state.SYNTH_SCHEMA_VERSION,
                    "run_id": run_id,
                    "decisions": existing_dec_list,
                },
            )

            # Update <C>/matrix.md with the recorded human decision (R-46, AC-30)
            matrix_path = comp / "matrix.md"
            matrix_text = (
                matrix_path.read_text(encoding="utf-8") if matrix_path.is_file() else ""
            )
            decision_line = (
                f"\n- Decision ({cid}): chose `{chosen_val}` by human: {clean_msg}\n"
            )
            if "## Human decisions" not in matrix_text:
                matrix_text = (
                    matrix_text.rstrip() + "\n\n## Human decisions\n" + decision_line
                )
            else:
                matrix_text = matrix_text.rstrip() + decision_line
            _synth_state.atomic_write_text(matrix_path, matrix_text)

            # For a working spec, record decision via aw specs note (R-46, AC-30)
            wdoc_id6 = run_doc.get("working_doc_id6")
            if wdoc_id6 and run_doc.get("working_doc_type") == "spec":
                _synth_state.note_working_spec(
                    repo,
                    str(wdoc_id6),
                    f"synth decide {cid}: chose {chosen_val} ({clean_msg})",
                )

            _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)
            open_rem = [
                str(c["id"])
                for c in conflicts
                if isinstance(c, Mapping)
                and c.get("needs") == "maintainer"
                and not c.get("decided")
            ]
            if not open_rem:
                nxt = f"aw synth resume {run_id} --apply"
                nxt_acts: Tuple[str, ...] = (
                    nxt,
                    f"aw synth cancel {run_id} --reason <text> --apply",
                )
            else:
                nxt, nxt_acts = build_next_actions(
                    run_id,
                    state="waiting-for-human",
                    waiting_reason="decision-needed",
                    kind=str(run_doc["kind"]),
                    open_conflicts=open_rem,
                    has_working_doc=bool(wdoc_id6),
                )
            return EngineResult(
                cmd="synth decide",
                exit_code=0,
                outcome="ok",
                state=str(run_doc["state"]),
                applied=True,
                verified=True,
                complete=True,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=nxt,
                next_actions=nxt_acts,
                message=f"Recorded decision for conflict {cid}: chose {chosen_val}.",
                data=_redact_payload(
                    repo,
                    {
                        "conflict_id": cid,
                        "chosen": chosen_val,
                        "remaining_open_conflicts": open_rem,
                    },
                ),
            )

        # ---- Mode 2: --recover-result <file> (preview by default, R-86a, AC-91) ----
        if recover_result is not None:
            replayed, _ = _replay_effective_state(run_dir, fail_closed_state=False)
            dinfo = replayed.dispatches.get(target_id)
            if dinfo is None or dinfo.get("status") != "unknown-outcome":
                raise SynthEngineError(
                    "not-unknown-outcome",
                    f"dispatch {target_id!r} is not in unknown-outcome state in run {run_id}",
                    exit_code=2,
                )
            res_path = Path(recover_result)
            if not res_path.exists():
                raise SynthEngineError(
                    "recovery-file-not-found",
                    f"recovery result file does not exist: {res_path.name}",
                    exit_code=2,
                )
            if not apply:
                # Non-destructive validation preview
                src_outbox = res_path if res_path.is_dir() else res_path.parent
                outcome_fname = "outcome.json" if res_path.is_dir() else res_path.name
                validated = _synth_outcome.validate_outcome_file(
                    src_outbox,
                    expected_run=run_id,
                    expected_dispatch=target_id,
                    expected_stage=str(dinfo.get("stage") or "generate"),
                    expected_input_digest=str(dinfo.get("input_digest") or ""),
                    outcome_filename=outcome_fname,
                )
                for doc in validated.documents:
                    leaks = _synth_state.scan_text_for_leaks(
                        repo, doc.publishable_text, f"recover-preview:{target_id}"
                    )
                    if leaks:
                        raise SynthEngineError(
                            "leak-detected",
                            f"recovery result for {target_id} contains {len(leaks)} fail-level leak(s)",
                            exit_code=2,
                        )
                nxt = f"aw synth decide {run_id} {target_id} --recover-result {shlex.quote(str(recover_result))} --apply"
                return EngineResult(
                    cmd="synth decide",
                    exit_code=0,
                    outcome="preview",
                    state=str(run_doc["state"]),
                    applied=False,
                    verified=True,
                    complete=False,
                    run_id=run_id,
                    set_id=str(run_doc["set_id"]),
                    next=nxt,
                    next_actions=(nxt,),
                    message=f"Preview: recovery result for {target_id} validated cleanly.",
                    data=_redact_payload(
                        repo,
                        {
                            "dispatch_id": target_id,
                            "documents": [d.to_dict() for d in validated.documents],
                        },
                    ),
                )

            rec_out = _synth_dispatch.recover_unknown_outcome(
                run_dir,
                target_id,
                res_path,
                repo_root=repo,
                companion_dir=comp,
                scan_leaks=True,
            )
            # Refresh state from run_dir after dispatch recovery
            new_replayed, _ = _replay_effective_state(run_dir, fail_closed_state=False)
            run_doc["state"] = new_replayed.state
            run_doc["waiting_reason"] = new_replayed.waiting_reason
            pub_id6: Optional[str] = None
            if dinfo.get("stage") in ("generate", "generate-spec", "generate-research"):
                pub_id6 = _adopt_recovered_generation_outcome(
                    repo,
                    run_dir,
                    run_doc,
                    comp,
                    dispatch_id=target_id,
                    participant=str(dinfo.get("participant") or ""),
                    outcome=rec_out.outcome,
                )
            run_doc.setdefault("recovered_dispatches", {})[target_id] = {
                "dispatch_id": target_id,
                "stage": dinfo.get("stage"),
                "participant": dinfo.get("participant"),
                "id6": pub_id6,
                "documents": [d.to_dict() for d in rec_out.outcome.documents],
            }
            _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)
            nxt = f"aw synth resume {run_id} --apply"
            return EngineResult(
                cmd="synth decide",
                exit_code=0,
                outcome="ok",
                state=str(run_doc["state"]),
                applied=True,
                verified=True,
                complete=True,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=nxt,
                next_actions=(nxt, f"aw synth cancel {run_id} --reason <text> --apply"),
                message=f"Recovered outcome for unknown-outcome dispatch {target_id}.",
                data=_redact_payload(
                    repo,
                    {
                        "dispatch_id": target_id,
                        "status": "recovered-output",
                        "documents": [d.to_dict() for d in rec_out.outcome.documents],
                    },
                ),
            )

        # ---- Mode 3: --abandon-attempt --reason <text> --by-human (preview by default, R-86a, AC-91) ----
        if not by_human:
            raise SynthEngineError(
                "human-attestation-required",
                "abandoning an unknown-outcome dispatch requires --by-human (R-86a)",
                exit_code=2,
            )
        clean_reason = (reason or "").strip()
        if not clean_reason:
            raise SynthEngineError(
                "reason-required",
                "abandoning an unknown-outcome dispatch requires a non-empty --reason (R-86a)",
                exit_code=2,
            )
        replayed, _ = _replay_effective_state(run_dir, fail_closed_state=False)
        dinfo = replayed.dispatches.get(target_id)
        if dinfo is None or dinfo.get("status") != "unknown-outcome":
            raise SynthEngineError(
                "not-unknown-outcome",
                f"dispatch {target_id!r} is not in unknown-outcome state in run {run_id}",
                exit_code=2,
            )
        if not apply:
            nxt = (
                f"aw synth decide {run_id} {target_id} --abandon-attempt "
                f"--reason {shlex.quote(clean_reason)} --by-human --apply"
            )
            return EngineResult(
                cmd="synth decide",
                exit_code=0,
                outcome="preview",
                state=str(run_doc["state"]),
                applied=False,
                verified=True,
                complete=False,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=nxt,
                next_actions=(nxt,),
                message=f"Preview: will mark dispatch {target_id} abandoned and allow retry on resume.",
                data=_redact_payload(
                    repo,
                    {"dispatch_id": target_id, "reason": clean_reason},
                ),
            )

        ab_res = _synth_dispatch.abandon_unknown_outcome(
            run_dir,
            target_id,
            reason=clean_reason,
            by_human=True,
            companion_dir=comp,
            repo_root=repo,
        )
        new_replayed, _ = _replay_effective_state(run_dir, fail_closed_state=False)
        run_doc["state"] = new_replayed.state
        run_doc["waiting_reason"] = new_replayed.waiting_reason
        _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)
        nxt = f"aw synth resume {run_id} --apply"
        return EngineResult(
            cmd="synth decide",
            exit_code=0,
            outcome="ok",
            state=str(run_doc["state"]),
            applied=True,
            verified=True,
            complete=True,
            run_id=run_id,
            set_id=str(run_doc["set_id"]),
            next=nxt,
            next_actions=(nxt, f"aw synth cancel {run_id} --reason <text> --apply"),
            message=f"Abandoned unknown-outcome dispatch {target_id}; stage may retry on resume.",
            data=_redact_payload(repo, ab_res),
        )
    finally:
        lock.release()


# ==================================================================================================
# E-03: run_import_candidates, run_import_returns, run_resume, run_cancel, status, findings, list, prune
# ==================================================================================================


def run_import_candidates(
    repo_root: Path,
    *,
    kind: str,
    candidates: Sequence[str],
    brief_path: Optional[Union[str, Path]] = None,
    brief_text: Optional[str] = None,
    stdin_stream: Optional[Any] = None,
    from_stage: str = "synthesize",
    allow_leaks: bool = False,
    by_human: bool = False,
    slug: Optional[str] = None,
    set_id: Optional[str] = None,
    as_of: Optional[str] = None,
    mode: Optional[str] = None,
    roster: Optional[str] = None,
    with_participants: Optional[Sequence[str]] = None,
    only: Optional[Union[str, Sequence[str]]] = None,
    roles: Optional[Sequence[str]] = None,
    budget_flags: Optional[Sequence[str]] = None,
    gates: Optional[str] = None,
    commit: Optional[bool] = None,
    concurrency: Optional[int] = None,
    allow_reduced: Optional[bool] = None,
    refine_cap: Optional[int] = None,
    synth_refine_cap: Optional[int] = None,
    max_dispatches: Optional[int] = None,
    max_seconds: Optional[int] = None,
    retry_budget: Optional[int] = None,
    review: Optional[str] = None,
    allow_uncataloged: Optional[Sequence[str]] = None,
    synthesizers: Optional[Sequence[str]] = None,
    selection_mode: Optional[str] = None,
    config_file: Optional[Union[str, Path]] = None,
    source_commit: Optional[str] = None,
    freeze_worktree: bool = False,
    repo_paths: Sequence[str] = (),
    external_sources: Sequence[Union[str, Path]] = (),
    source_scopes: Sequence[str] = (),
    request_id: Optional[str] = None,
    finalize: bool = False,
    finalize_fn: Optional[FinalizeFn] = None,
    apply: bool = False,
    prefs_path: Optional[Path] = None,
    profiles_path: Optional[Path] = None,
    profile_config: Optional[_runner_profiles.ProfileConfig] = None,
    aw_home: Optional[Path] = None,
    oc_catalog_probe: Optional[Any] = None,
    agy_catalog_probe: Optional[Any] = None,
    host_capability_checker: Optional[Any] = None,
    opencode_limits_probe: Optional[Any] = None,
    subprocess_runner: Optional[Any] = None,
    subprocess_launcher: Optional[_synth_dispatch.ProcessLauncher] = None,
    oc_export_launcher: Optional[Callable[..., Any]] = None,
    clock_fn: Optional[_synth_dispatch.ClockFn] = None,
    sleep_fn: Optional[_synth_dispatch.SleepFn] = None,
    start_token_fn: Optional[_synth_dispatch.StartTokenFn] = None,
    progress_fn: Optional[ProgressFn] = None,
    install_signals: bool = True,
    now_utc: Optional[datetime.datetime] = None,
) -> EngineResult:
    """Import pre-authored candidate files as ``source-draft`` records and start at ``from_stage`` (R-06, AC-6, AC-6b)."""
    repo = Path(repo_root)
    if from_stage not in IMPORT_FROM_STAGES:
        raise SynthEngineError(
            "invalid-from-stage",
            f"--from-stage must be one of {sorted(IMPORT_FROM_STAGES)}, got {from_stage!r}",
            exit_code=2,
        )
    if allow_leaks and not by_human:
        raise SynthEngineError(
            "human-attestation-required",
            "--allow-leaks requires --by-human (R-06)",
            exit_code=2,
        )
    if not candidates:
        raise SynthEngineError(
            "candidates-required",
            "aw synth import requires at least one --candidate <label>=<file>[@<ace>/<token>]",
            exit_code=2,
        )

    # Parse, deduplicate labels, and leak-scan every candidate file
    parsed_candidates: List[Dict[str, Any]] = []
    seen_labels: Set[str] = set()
    ruleset = _leak_sanitizer.build_ruleset(repo, include_warn=False)
    for raw_c in candidates:
        parsed = _parse_candidate_spec(raw_c, repo_root=repo)
        if parsed["label"] in seen_labels:
            raise SynthEngineError(
                "duplicate-candidate-label",
                f"duplicate --candidate label {parsed['label']!r}",
                exit_code=2,
            )
        seen_labels.add(parsed["label"])
        findings = _leak_sanitizer.scan_text(
            parsed["text"], f"import:{parsed['label']}", ruleset
        )
        fail_findings = [f for f in findings if f.severity == "fail"]
        if fail_findings and not (allow_leaks and by_human):
            raise SynthEngineError(
                "leak-detected",
                f"imported candidate {parsed['label']!r} failed leak scan with "
                f"{len(fail_findings)} fail-level finding(s); scrub the file or pass --allow-leaks --by-human",
                exit_code=2,
                detail={
                    "label": parsed["label"],
                    "finding_count": len(fail_findings),
                },
            )
        parsed_candidates.append(parsed)

    # Validate brief, config, and plan
    ctx = _validate_and_plan_start(
        repo_root=repo,
        kind=kind,
        brief_path=brief_path,
        brief_text=brief_text,
        stdin_stream=stdin_stream,
        slug=slug,
        set_id=set_id,
        as_of=as_of,
        mode=mode,
        roster=roster,
        with_participants=with_participants,
        only=only,
        roles=roles,
        budget_flags=budget_flags,
        gates=gates,
        commit=commit,
        concurrency=concurrency,
        allow_reduced=allow_reduced,
        refine_cap=refine_cap,
        synth_refine_cap=synth_refine_cap,
        max_dispatches=max_dispatches,
        max_seconds=max_seconds,
        retry_budget=retry_budget,
        review=review,
        allow_uncataloged=allow_uncataloged,
        synthesizers=synthesizers,
        selection_mode=selection_mode,
        config_file=config_file,
        source_commit=source_commit,
        freeze_worktree=freeze_worktree,
        repo_paths=repo_paths,
        external_sources=external_sources,
        source_scopes=source_scopes,
        request_id=request_id,
        allow_leaks=allow_leaks,
        apply=apply,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        profile_config=profile_config,
        aw_home=aw_home,
        oc_catalog_probe=oc_catalog_probe,
        agy_catalog_probe=agy_catalog_probe,
        host_capability_checker=host_capability_checker,
        opencode_limits_probe=opencode_limits_probe,
        subprocess_runner=subprocess_runner,
        now_utc=now_utc,
    )
    resolved_cfg: _synth_config.ResolvedSynthConfig = ctx["resolved_cfg"]
    roster_labels = {p.label for p in resolved_cfg.participants}

    # R-06 / AC-6b: Under --from-stage refine, every candidate label must match a roster participant
    if from_stage == "refine":
        mismatched = [
            c["label"] for c in parsed_candidates if c["label"] not in roster_labels
        ]
        if mismatched:
            raise SynthEngineError(
                "import-roster-mismatch",
                f"--from-stage refine requires every candidate label to match the resolved roster "
                f"{sorted(roster_labels)}; unmatched: {', '.join(mismatched)}",
                exit_code=2,
                detail={
                    "unmatched": mismatched,
                    "roster_labels": sorted(roster_labels),
                },
            )

    brief: _synth_freeze.IngestedBrief = ctx["brief"]
    plan: _synth_budget.SynthExecutionPlan = ctx["plan"]

    if not apply:
        return EngineResult(
            cmd="synth import",
            exit_code=0,
            outcome="preview",
            state="previewed",
            applied=False,
            verified=True,
            complete=False,
            run_id=None,
            set_id=brief.set_id,
            next=f"aw synth import --kind {kind} --from-stage {from_stage} --apply",
            next_actions=(
                f"aw synth import --kind {kind} --from-stage {from_stage} --apply",
            ),
            warnings=tuple(ctx["warnings"]),
            message=(
                f"Preview: import {len(parsed_candidates)} candidate(s) into set {brief.set_id} "
                f"starting at {from_stage}."
            ),
            data=_redact_payload(
                repo,
                {
                    "kind": kind,
                    "from_stage": from_stage,
                    "candidates": [
                        {
                            "label": c["label"],
                            "ace": c["ace"],
                            "model": c["model"],
                            "identity_class": c["identity_class"],
                        }
                        for c in parsed_candidates
                    ],
                    "plan": plan.to_dict(),
                },
            ),
            plan=_redact_payload(repo, plan.to_dict()),
        )

    delimiter_token = _synth_templates.generate_delimiter_token()
    budgets_plain = {lbl: b.to_dict() for lbl, b in plan.budgets.items()}
    freeze_res = _synth_freeze.freeze_run(
        repo_root=repo,
        resolved_config=resolved_cfg,
        brief_path=brief_path,
        brief_text=brief_text,
        stdin_stream=stdin_stream,
        slug=slug,
        set_id=set_id,
        kind=kind,
        as_of=as_of,
        source_commit=source_commit,
        freeze_worktree=freeze_worktree,
        repo_paths=repo_paths,
        external_sources=ctx["eff_external_sources"],
        source_scopes=source_scopes,
        request_id=request_id,
        prepare_only=False,
        templates=ctx["template_manifest"],
        allow_leaks=allow_leaks,
        now_utc=now_utc,
        budgets=budgets_plain,
    )

    run_dir = freeze_res.run_dir
    comp = freeze_res.companion_dir
    run_doc = _load_run_doc(run_dir, repo)
    run_doc["budgets"] = {lbl: b.to_dict() for lbl, b in plan.budgets.items()}
    run_doc["plan"] = plan.to_dict()
    run_doc["max_seconds"] = max_seconds
    run_doc["delimiter_token"] = delimiter_token
    if brief_path is not None:
        run_doc["original_brief_path"] = _synth_state.repo_relative_posix(
            Path(brief_path), repo
        )

    lock = _synth_state.acquire_run_lock(run_dir)
    try:
        candidates_map: Dict[str, Dict[str, Any]] = {}
        published_ids: List[str] = []
        for c in parsed_candidates:
            pub = _synth_state.publish_research_record(
                repo,
                run_dir,
                set_id=freeze_res.set_id,
                kind="source-draft",
                slug=freeze_res.slug,
                summary=f"Imported candidate {c['label']}",
                body=c["text"],
                run_role="imported-candidate",
                run_kind=kind,
                participant=c["label"],
                ace=c["ace"],
                model=c["model"],
                identity_class=c["identity_class"],
                isolation="instruction-only",
                assurance=resolved_cfg.mode,
                date_str=freeze_res.date_str,
                companion_dir=comp,
                target_status="active",
                allow_leaks=bool(allow_leaks and by_human),
                run_id=freeze_res.run_id,
            )
            published_ids.append(pub.id6)
            run_doc.setdefault("records", {})[pub.id6] = pub.to_dict()
            candidates_map[c["label"]] = {
                "id6": pub.id6,
                "participant": c["label"],
                "record_type": pub.record_type,
                "path": pub.rel_path,
                "revision": 0,
                "rev0_sha256": pub.body_sha256,
                "body_sha256": pub.body_sha256,
                "ace": c["ace"],
                "model": c["model"],
                "model_id": (
                    f"{c['ace']}/{c['model']}"
                    if c["ace"] and c["model"]
                    else (c["model"] if c["model"] else None)
                ),
                "identity_class": c["identity_class"],
                "identity_supplied": c["identity_supplied"],
                "isolation": "instruction-only",
                "independence": "independent (instruction-only)",
                "imported": True,
                "failed": False,
                "rejected": False,
            }

        run_doc["candidates"] = candidates_map
        run_doc["generation_completed"] = True
        run_doc["start_from_stage"] = from_stage
        run_doc["participation"] = (
            f"{len(parsed_candidates)} of {len(parsed_candidates)}"
        )
        _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)
        _commit_stage_if_enabled(
            repo,
            commit_enabled=bool(resolved_cfg.commit),
            set_id=freeze_res.set_id,
            stage="import",
            record_ids=published_ids,
            companion_dir=comp,
        )

        with _EngineRunGuard(run_dir, install_signals=install_signals) as guard:
            result = _execute_stage_machine(
                repo_root=repo,
                run_dir=run_dir,
                run_doc=run_doc,
                companion_dir=comp,
                guard=guard,
                start_from_stage=from_stage,
                subprocess_launcher=subprocess_launcher,
                oc_export_launcher=oc_export_launcher,
                clock_fn=clock_fn,
                sleep_fn=sleep_fn,
                start_token_fn=start_token_fn,
                progress_fn=progress_fn,
            )
    finally:
        lock.release()

    if finalize and result.state == "ready-to-finalize":
        return _invoke_finalize_seam(
            repo,
            freeze_res.run_id,
            run_doc,
            result,
            cmd="synth import",
            finalize_fn=finalize_fn,
            commit=bool(resolved_cfg.commit),
        )

    result.cmd = "synth import"
    return result


def run_import_returns(
    repo_root: Path,
    run_selector: str,
    manifest_path: Union[str, Path],
    *,
    apply: bool = False,
) -> EngineResult:
    """Adopt externally executed dispatch outputs from a JSON manifest (R-06a, R-28a, AC-93, AC-104)."""
    repo = Path(repo_root)
    entry = _synth_state.resolve_run_selector(repo, run_selector, mutating=True)
    run_dir = entry.run_dir
    run_id = entry.run_id

    lock = _synth_state.acquire_run_lock(run_dir)
    try:
        run_doc = _load_run_doc(run_dir, repo)
        comp = _resolve_companion_dir(run_doc, repo)
        if comp is None:
            raise SynthEngineError(
                "corrupt-run-state",
                f"brief companion directory missing for run {run_id}",
                exit_code=2,
            )
        replayed, _ = _replay_effective_state(run_dir, fail_closed_state=True)
        if not replayed.valid:
            raise SynthEngineError(
                "corrupt-event-log",
                f"run {run_id} event log is corrupt: {replayed.error}",
                exit_code=2,
            )

        # Must be prepared or stopped with unrun or unknown-outcome dispatches
        allowed_states = {"prepared", "waiting-for-human", "interrupted", "capped"}
        if replayed.state not in allowed_states:
            raise SynthEngineError(
                "wrong-run-state",
                f"import --returns requires a prepared or stopped run (got {replayed.state!r})",
                exit_code=2,
            )

        # Collect eligible unfinished or unknown-outcome dispatches
        eligible_dispatches: Dict[str, Dict[str, Any]] = {}
        for did, pinfo in (run_doc.get("prepared_dispatches") or {}).items():
            if isinstance(pinfo, Mapping) and pinfo.get("status") not in (
                "finished",
                "imported-output",
                "recovered-output",
            ):
                eligible_dispatches[str(did)] = dict(pinfo)
        for did, dinfo in replayed.dispatches.items():
            st_val = str(dinfo.get("status") or "")
            if st_val in ("planned", "unknown-outcome", "lost"):
                merged_d = dict(eligible_dispatches.get(did, {}))
                merged_d.update(dinfo)
                eligible_dispatches[did] = merged_d
            elif st_val in ("finished", "imported-output", "recovered-output"):
                eligible_dispatches.pop(did, None)

        if not eligible_dispatches:
            raise SynthEngineError(
                "no-unfinished-dispatches",
                f"run {run_id} has no unrun or unknown-outcome dispatches eligible for import --returns",
                exit_code=2,
            )

        mpath = Path(manifest_path)
        if not mpath.is_file():
            raise SynthEngineError(
                "manifest-not-found",
                f"returns manifest file does not exist: {mpath.name}",
                exit_code=2,
            )
        try:
            raw_manifest = json.loads(mpath.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SynthEngineError(
                "invalid-manifest",
                f"returns manifest must be valid JSON: {exc}",
                exit_code=2,
            ) from exc

        if not isinstance(raw_manifest, list) or not raw_manifest:
            raise SynthEngineError(
                "invalid-manifest",
                "returns manifest must be a non-empty JSON list of {dispatch, outbox} entries",
                exit_code=2,
            )

        valid_entries: List[Dict[str, Any]] = []
        refused_entries: List[Dict[str, Any]] = []
        seen_dids: Set[str] = set()

        for idx, item in enumerate(raw_manifest):
            if not isinstance(item, Mapping):
                refused_entries.append(
                    {
                        "index": idx,
                        "dispatch": None,
                        "code": "invalid-entry",
                        "reason": "manifest entry must be a JSON object",
                    }
                )
                continue
            did = str(item.get("dispatch") or "").strip()
            outbox_raw = item.get("outbox")
            ident_raw = item.get("identity")
            if not did or not isinstance(outbox_raw, str) or not outbox_raw.strip():
                refused_entries.append(
                    {
                        "index": idx,
                        "dispatch": did or None,
                        "code": "invalid-entry",
                        "reason": "entry must specify non-empty 'dispatch' and 'outbox'",
                    }
                )
                continue
            if did in seen_dids:
                refused_entries.append(
                    {
                        "index": idx,
                        "dispatch": did,
                        "code": "duplicate-dispatch",
                        "reason": f"duplicate manifest entry for dispatch {did}",
                    }
                )
                continue
            seen_dids.add(did)

            dctx = eligible_dispatches.get(did)
            if dctx is None:
                refused_entries.append(
                    {
                        "index": idx,
                        "dispatch": did,
                        "code": "unknown-or-finished-dispatch",
                        "reason": f"dispatch {did} does not exist or has already finished",
                    }
                )
                continue

            # Validate optional identity @<ace>/<token> or @<token>
            try:
                ace, model_tok, id_class, id_supplied = _validate_identity_spec(
                    str(ident_raw) if ident_raw is not None else None,
                    repo_root=repo,
                )
            except SynthEngineError as exc:
                refused_entries.append(
                    {
                        "index": idx,
                        "dispatch": did,
                        "code": exc.code,
                        "reason": exc.message,
                    }
                )
                continue

            outbox_path = Path(outbox_raw)
            if not outbox_path.is_absolute():
                outbox_path = mpath.parent / outbox_path
            if outbox_path.is_symlink() or not outbox_path.is_dir():
                refused_entries.append(
                    {
                        "index": idx,
                        "dispatch": did,
                        "code": "invalid-outbox",
                        "reason": "outbox must be a real non-symlink directory",
                    }
                )
                continue

            # Validate envelope, strict path confinement, input_digest, sha256/bytes, end marker
            try:
                validated = _synth_outcome.validate_outcome_file(
                    outbox_path,
                    expected_run=run_id,
                    expected_dispatch=did,
                    expected_stage=str(dctx.get("stage") or "generate"),
                    expected_input_digest=str(dctx.get("input_digest") or ""),
                )
            except _synth_outcome.SynthOutcomeError as exc:
                refused_entries.append(
                    {
                        "index": idx,
                        "dispatch": did,
                        "code": exc.code,
                        "reason": exc.message,
                    }
                )
                continue

            # Leak-scan every validated document
            leak_hit = False
            for doc in validated.documents:
                leaks = _synth_state.scan_text_for_leaks(
                    repo, doc.publishable_text, f"returns:{did}:{doc.path}"
                )
                if leaks:
                    refused_entries.append(
                        {
                            "index": idx,
                            "dispatch": did,
                            "code": "leak-detected",
                            "reason": f"document {doc.path} failed leak scan ({len(leaks)} fail finding(s))",
                        }
                    )
                    leak_hit = True
                    break
            if leak_hit:
                continue

            valid_entries.append(
                {
                    "dispatch": did,
                    "dctx": dctx,
                    "outbox_path": outbox_path,
                    "validated": validated,
                    "ace": ace,
                    "model": model_tok,
                    "identity_class": id_class,
                    "identity_supplied": id_supplied,
                }
            )

        if not valid_entries:
            raise SynthEngineError(
                "all-returns-refused",
                f"every entry in returns manifest was refused ({len(refused_entries)} refused)",
                exit_code=2,
                detail={"refused": refused_entries},
            )

        if not apply:
            partial = len(refused_entries) > 0
            return EngineResult(
                cmd="synth import",
                exit_code=1 if partial else 0,
                outcome="preview",
                state=str(run_doc["state"]),
                applied=False,
                verified=True,
                complete=False,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=f"aw synth import {run_id} --returns {shlex.quote(str(manifest_path))} --apply",
                next_actions=(
                    f"aw synth import {run_id} --returns {shlex.quote(str(manifest_path))} --apply",
                ),
                message=(
                    f"Preview: {len(valid_entries)} return(s) valid, "
                    f"{len(refused_entries)} refused."
                ),
                data=_redact_payload(
                    repo,
                    {
                        "adopted": [v["dispatch"] for v in valid_entries],
                        "refused": refused_entries,
                    },
                ),
            )

        # Adopt each valid entry
        kind = str(run_doc["kind"])
        set_id = str(run_doc["set_id"])
        base_slug = str(run_doc["slug"])
        date_str = str(run_doc["date"])
        cfg = dict(run_doc.get("resolved_config") or {})
        mode = str(cfg.get("mode") or "thorough")
        participants_cfg = cfg.get("participants") or []
        total_n = len(participants_cfg)
        has_hidden_incumbent = bool(cfg.get("has_hidden_incumbent", False))
        brief_title = str((run_doc.get("brief") or {}).get("title") or base_slug)
        from_spec_info = run_doc.get("from_spec")

        adopted_records: List[Dict[str, Any]] = []
        for ve in valid_entries:
            did = ve["dispatch"]
            dctx = ve["dctx"]
            v_out: _synth_outcome.ValidatedOutcome = ve["validated"]
            src_outbox: Path = ve["outbox_path"]
            participant = str(dctx.get("participant") or "unknown")
            stage = str(dctx.get("stage") or "generate")
            ace = ve["ace"]
            model_tok = ve["model"]
            id_class = ve["identity_class"]
            id_supplied = ve["identity_supplied"]

            # Copy outbox safely into <run_dir>/dispatches/<did>/outbox/
            dst_outbox = run_dir / "dispatches" / did / "outbox"
            if dst_outbox.exists():
                shutil.rmtree(dst_outbox)
            dst_outbox.mkdir(parents=True, exist_ok=True)
            _synth_state.atomic_write_bytes(
                dst_outbox / "outcome.json",
                (src_outbox / "outcome.json").read_bytes(),
            )
            for doc in v_out.documents:
                _synth_state.atomic_write_bytes(
                    dst_outbox / doc.path,
                    (src_outbox / doc.path).read_bytes(),
                )

            pub_id6: Optional[str] = None
            if (
                stage in ("generate", "generate-spec", "generate-research")
                and v_out.documents
            ):
                body = v_out.documents[0].publishable_text
                if total_n == 1 and not has_hidden_incumbent:
                    if kind == "spec":
                        pub = _synth_state.publish_working_spec(
                            repo,
                            run_dir,
                            set_id=set_id,
                            slug=base_slug,
                            title=brief_title,
                            body=body,
                            summary=f"Imported working spec return for {participant}",
                            companion_dir=comp,
                            date_str=date_str,
                            assurance=mode,
                            from_spec=(
                                str(from_spec_info["id6"])
                                if isinstance(from_spec_info, Mapping)
                                else None
                            ),
                            run_id=run_id,
                        )
                    else:
                        pub = _synth_research.stage_research_findings(
                            repo,
                            run_dir,
                            set_id=set_id,
                            slug=base_slug,
                            summary=f"Imported research findings return for {participant}",
                            body=body,
                            companion_dir=comp,
                            stage="generate",
                            participant_count=1,
                            has_incumbent=False,
                            participant=participant,
                            ace=ace,
                            model=model_tok,
                            identity_class=id_class,
                            isolation="instruction-only",
                            assurance=mode,
                            date_str=date_str,
                            run_id=run_id,
                        )
                    run_doc["working_doc_id6"] = pub.id6
                    run_doc["working_doc_type"] = pub.record_type
                else:
                    pub = _synth_state.publish_research_record(
                        repo,
                        run_dir,
                        set_id=set_id,
                        kind="source-draft",
                        slug=base_slug,
                        summary=f"Imported return candidate for {participant}",
                        body=body,
                        run_role="imported-candidate",
                        run_kind=kind,
                        participant=participant,
                        ace=ace,
                        model=model_tok,
                        identity_class=id_class,
                        isolation="instruction-only",
                        assurance=mode,
                        date_str=date_str,
                        companion_dir=comp,
                        target_status="active",
                        run_id=run_id,
                    )
                pub_id6 = pub.id6
                run_doc.setdefault("records", {})[pub.id6] = pub.to_dict()
                run_doc.setdefault("candidates", {})[participant] = {
                    "id6": pub.id6,
                    "participant": participant,
                    "record_type": pub.record_type,
                    "path": pub.rel_path,
                    "revision": 0,
                    "rev0_sha256": pub.body_sha256,
                    "body_sha256": pub.body_sha256,
                    "coverage": (
                        dict(v_out.coverage) if v_out.coverage is not None else None
                    ),
                    "ace": ace,
                    "model": model_tok,
                    "model_id": (
                        f"{ace}/{model_tok}"
                        if (id_supplied and ace and model_tok)
                        else (model_tok if id_supplied else None)
                    ),
                    "identity_class": id_class,
                    "identity_supplied": id_supplied,
                    "isolation": "instruction-only",
                    "independence": "independent (instruction-only)",
                    "dispatch_id": did,
                    "imported": True,
                    "failed": False,
                    "rejected": False,
                }

            _synth_state.append_event(
                run_dir,
                "imported-output",
                {
                    "dispatch_id": did,
                    "stage": stage,
                    "participant": participant,
                    "id6": pub_id6,
                    "ace": ace,
                    "model": model_tok,
                    "identity_class": id_class,
                    "identity_supplied": id_supplied,
                },
                run_id=run_id,
                companion_dir=comp,
                repo_root=repo,
            )
            _synth_state.append_event(
                run_dir,
                "dispatch-finished",
                {
                    "dispatch_id": did,
                    "stage": stage,
                    "participant": participant,
                    "status": "imported-output",
                    "id6": pub_id6,
                },
                run_id=run_id,
                companion_dir=comp,
                repo_root=repo,
            )
            if did in run_doc.get("prepared_dispatches", {}):
                run_doc["prepared_dispatches"][did]["status"] = "imported-output"
            adopted_records.append(
                {
                    "dispatch": did,
                    "participant": participant,
                    "id6": pub_id6,
                    "identity_class": id_class,
                    "identity_supplied": id_supplied,
                }
            )

        # If the run was waiting on unknown-outcome and none remain, clear waiting state
        if (
            replayed.state == "waiting-for-human"
            and (replayed.waiting_reason or run_doc.get("waiting_reason"))
            == "unknown-outcome"
        ):
            after_replayed, _ = _replay_effective_state(
                run_dir, fail_closed_state=False
            )
            still_unknown = [
                d
                for d, info in after_replayed.dispatches.items()
                if info.get("status") == "unknown-outcome"
            ]
            if not still_unknown:
                _record_state_transition(
                    run_dir,
                    run_doc,
                    "interrupted",
                    repo_root=repo,
                    companion_dir=comp,
                    reason="unknown-outcome-imported",
                )

        _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)
        partial = len(refused_entries) > 0
        nxt = f"aw synth resume {run_id} --apply"
        return EngineResult(
            cmd="synth import",
            exit_code=1 if partial else 0,
            outcome="partial" if partial else "ok",
            state=str(run_doc["state"]),
            applied=True,
            verified=True,
            complete=not partial,
            run_id=run_id,
            set_id=set_id,
            next=nxt,
            next_actions=(nxt, f"aw synth cancel {run_id} --reason <text> --apply"),
            message=(
                f"Adopted {len(adopted_records)} external return(s)"
                + (f"; refused {len(refused_entries)} entry(ies)." if partial else ".")
            ),
            data=_redact_payload(
                repo,
                {
                    "adopted": adopted_records,
                    "refused": refused_entries,
                },
            ),
        )
    finally:
        lock.release()


def _check_frozen_profiles_and_catalogs_on_resume(
    run_doc: Mapping[str, Any],
    *,
    profiles_path: Optional[Path] = None,
    profile_config: Optional[_runner_profiles.ProfileConfig] = None,
    oc_catalog_probe: Optional[Any] = None,
    agy_catalog_probe: Optional[Any] = None,
) -> Tuple[List[str], List[Dict[str, Any]]]:
    """Compare current runner profiles and catalogs against frozen launches without modifying them (R-86, AC-48b)."""
    warnings: List[str] = []
    missing_catalog: List[Dict[str, Any]] = []
    cfg = run_doc.get("resolved_config") or {}
    allow_uncataloged = set(cfg.get("allow_uncataloged") or ())

    cur_profile_cfg = profile_config
    if cur_profile_cfg is None:
        with contextlib.suppress(Exception):
            cur_profile_cfg = _runner_profiles.load(profiles_path)

    catalog_cache: Dict[str, Optional[Set[str]]] = {}

    for raw_p in cfg.get("participants") or []:
        if not isinstance(raw_p, Mapping):
            continue
        label = str(raw_p.get("label") or "")
        prof_name = str(raw_p.get("profile") or "")
        raw_fl = raw_p.get("launch")
        frozen_launch: Mapping[str, Any] = raw_fl if isinstance(raw_fl, Mapping) else {}
        frozen_runner = str(frozen_launch.get("runner") or raw_p.get("runner") or "")
        frozen_model = str(frozen_launch.get("model") or raw_p.get("model_id") or "")
        frozen_variant = (
            frozen_launch.get("variant")
            if "variant" in frozen_launch
            else raw_p.get("variant")
        )
        frozen_agent = (
            frozen_launch.get("agent")
            if "agent" in frozen_launch
            else raw_p.get("agent")
        )

        # Profile drift warning (never replaces frozen launch, AC-48b)
        if cur_profile_cfg is not None and prof_name:
            try:
                cur_launch = _synth_config.resolve_participant_launch(
                    cur_profile_cfg, prof_name
                )
                if (
                    cur_launch.runner != frozen_runner
                    or cur_launch.model != frozen_model
                    or cur_launch.variant != frozen_variant
                    or cur_launch.agent != frozen_agent
                ):
                    if "profile-changed-since-freeze" not in warnings:
                        warnings.append("profile-changed-since-freeze")
            except Exception:
                if "profile-changed-since-freeze" not in warnings:
                    warnings.append("profile-changed-since-freeze")

        # Catalog check (R-86: if frozen model disappeared, stop with catalog-missing)
        if (
            frozen_runner in ("oc", "agy")
            and frozen_model
            and label not in allow_uncataloged
            and (oc_catalog_probe is not None or agy_catalog_probe is not None)
        ):
            if frozen_runner not in catalog_cache:
                cat = _synth_config.discover_runner_catalog(
                    frozen_runner,
                    oc_catalog_probe=oc_catalog_probe,
                    agy_catalog_probe=agy_catalog_probe,
                )
                catalog_cache[frozen_runner] = set(cat) if cat is not None else None
            cat_set = catalog_cache[frozen_runner]
            if cat_set is not None and frozen_model not in cat_set:
                missing_catalog.append(
                    {
                        "label": label,
                        "runner": frozen_runner,
                        "model": frozen_model,
                    }
                )

    return warnings, missing_catalog


def run_resume(
    repo_root: Path,
    run_selector: str,
    *,
    continue_reduced: bool = False,
    defer_decisions: bool = False,
    retry_stage: bool = False,
    brief_path: Optional[Union[str, Path]] = None,
    brief_bytes: Optional[bytes] = None,
    resolved_config: Optional[
        Union[_synth_config.ResolvedSynthConfig, Mapping[str, Any]]
    ] = None,
    finalize: bool = False,
    finalize_fn: Optional[FinalizeFn] = None,
    apply: bool = False,
    profiles_path: Optional[Path] = None,
    profile_config: Optional[_runner_profiles.ProfileConfig] = None,
    oc_catalog_probe: Optional[Any] = None,
    agy_catalog_probe: Optional[Any] = None,
    host_session_probe: Optional[_synth_dispatch.HostSessionProbe] = None,
    pid_alive_fn: Optional[_synth_dispatch.PidAliveFn] = None,
    start_token_fn: Optional[_synth_dispatch.StartTokenFn] = None,
    subprocess_launcher: Optional[_synth_dispatch.ProcessLauncher] = None,
    oc_export_launcher: Optional[Callable[..., Any]] = None,
    clock_fn: Optional[_synth_dispatch.ClockFn] = None,
    sleep_fn: Optional[_synth_dispatch.SleepFn] = None,
    progress_fn: Optional[ProgressFn] = None,
    install_signals: bool = True,
    has_web_access: bool = True,
) -> EngineResult:
    """Resume a prepared, interrupted, or waiting synth run from its last durable event (R-04, R-86, Table 6.4)."""
    repo = Path(repo_root)
    entry = _synth_state.resolve_run_selector(repo, run_selector, mutating=False)
    run_dir = entry.run_dir
    run_id = entry.run_id

    if entry.is_terminal:
        raise SynthEngineError(
            "run-terminal",
            f"cannot resume terminal run {run_id} (state: {entry.state})",
            exit_code=2,
        )

    lock = _synth_state.acquire_run_lock(run_dir)
    should_finalize = False
    final_result: Optional[EngineResult] = None
    try:
        replayed, _raw_events = _replay_effective_state(run_dir, fail_closed_state=True)
        if not replayed.valid:
            raise SynthEngineError(
                "corrupt-event-log",
                f"cannot resume run {run_id}: event log is corrupt ({replayed.error})",
                exit_code=2,
            )
        if _synth_state.is_terminal_state(replayed.state) or replayed.state == "failed":
            raise SynthEngineError(
                "run-not-resumable",
                f"cannot resume run {run_id} in state {replayed.state!r}",
                exit_code=2,
            )

        run_doc = _load_run_doc(run_dir, repo)
        comp = _resolve_companion_dir(run_doc, repo)
        if comp is None:
            raise SynthEngineError(
                "corrupt-run-state",
                f"brief companion directory missing for run {run_id}",
                exit_code=2,
            )
        kind = str(run_doc["kind"])
        brief_path_rel = str((run_doc.get("brief") or {}).get("path") or "<brief>")

        # Verify brief & config digests (R-25, AC-16)
        eff_brief_path: Optional[Union[str, Path]] = brief_path
        if eff_brief_path is None and brief_bytes is None:
            orig_bp = run_doc.get("original_brief_path")
            if isinstance(orig_bp, str) and orig_bp:
                cand_bp = repo / orig_bp
                if cand_bp.is_file():
                    eff_brief_path = cand_bp
        _synth_freeze.verify_resume_digests(
            run_dir,
            brief_bytes=brief_bytes,
            brief_path=eff_brief_path,
            resolved_config=resolved_config,
        )

        # For prepared runs, verify stored prompt digests without re-rendering (R-04, AC-4)
        if replayed.state == "prepared":
            _synth_freeze.verify_prepared_prompts(
                run_dir, repo_root=repo, companion_dir=comp
            )

        # Check profile drift (warn only) and catalog presence (stop with catalog-missing)
        prof_warnings, missing_catalog = _check_frozen_profiles_and_catalogs_on_resume(
            run_doc,
            profiles_path=profiles_path,
            profile_config=profile_config,
            oc_catalog_probe=oc_catalog_probe,
            agy_catalog_probe=agy_catalog_probe,
        )
        for w in prof_warnings:
            if w not in run_doc.setdefault("warnings", []):
                run_doc["warnings"].append(w)

        # Enforce all 11 waiting-for-human resolution rules from WAITING_REASONS (Table 6.4, AC-81)
        cur_state = replayed.state
        cur_reason = replayed.waiting_reason or run_doc.get("waiting_reason")
        if cur_state == "waiting-for-human" and cur_reason:
            if cur_reason == "reduced-participation":
                surviving = [
                    lbl
                    for lbl, cinfo in (run_doc.get("candidates") or {}).items()
                    if isinstance(cinfo, Mapping)
                    and cinfo.get("id6")
                    and not cinfo.get("failed")
                    and not cinfo.get("rejected")
                ]
                if not continue_reduced:
                    raise SynthEngineError(
                        "reduced-participation-unconfirmed",
                        f"run {run_id} stopped with reduced-participation; "
                        "pass --continue-reduced to continue with surviving candidates",
                        exit_code=2,
                    )
                if len(surviving) == 0:
                    raise SynthEngineError(
                        "no-candidates-available",
                        f"cannot continue run {run_id}: zero candidates survived",
                        exit_code=2,
                    )
            elif cur_reason == "decision-needed":
                open_conflicts = [
                    str(c["id"])
                    for c in (run_doc.get("conflicts") or [])
                    if isinstance(c, Mapping)
                    and c.get("needs") == "maintainer"
                    and not c.get("decided")
                ]
                if open_conflicts and not defer_decisions:
                    raise SynthEngineError(
                        "decisions-pending",
                        f"run {run_id} has undecided needs: maintainer conflict(s): "
                        f"{', '.join(open_conflicts)}; run decide or pass --defer-decisions",
                        exit_code=2,
                        detail={"open_conflicts": open_conflicts},
                    )
            elif cur_reason == "stage-gate":
                active_gate = run_doc.get("active_stage_gate") or {}
                pending_docs = list(active_gate.get("pending_docs") or [])
                if pending_docs:
                    raise SynthEngineError(
                        "stage-gate-pending",
                        f"stage-gate awaits accept --by-human --message for: {', '.join(pending_docs)}",
                        exit_code=2,
                        detail={"pending_docs": pending_docs},
                    )
            elif cur_reason == "unknown-outcome":
                _synth_dispatch.require_no_unknown_outcome(run_dir)
            elif cur_reason == "artifact-modified":
                # Check Table 6.4 restore path: if every modified file was restored to match recorded digest, clear!
                mod_docs = [
                    str(m.get("id6"))
                    for m in (run_doc.get("modified_artifacts") or [])
                    if isinstance(m, Mapping) and m.get("id6")
                ]
                still_modified = _check_published_digests(
                    repo, run_doc, mod_docs, companion_dir=comp
                )
                if still_modified:
                    raise SynthEngineError(
                        "artifact-modified-unresolved",
                        f"modified artifact(s) remain unresolved: "
                        f"{', '.join(m['id6'] for m in still_modified)}; "
                        "adopt with accept <id6> --edit --by-human or restore original bytes",
                        exit_code=2,
                        detail={"modified": still_modified},
                    )
                run_doc["modified_artifacts"] = []
            elif cur_reason in (
                "leak-detected",
                "identity-mismatch",
                "catalog-missing",
                "stage-failed",
            ):
                if not retry_stage:
                    raise SynthEngineError(
                        "retry-stage-required",
                        f"run {run_id} stopped with {cur_reason}; pass --retry-stage to retry the stage",
                        exit_code=2,
                        detail={"waiting_reason": cur_reason},
                    )
            elif cur_reason in ("context-overflow", "stage-rejected-cap"):
                raise SynthEngineError(
                    "use-from-run",
                    f"run {run_id} stopped with {cur_reason} and cannot continue in-place; "
                    f"start a new run with --from-run {run_id} --reuse refine",
                    exit_code=2,
                    detail={"waiting_reason": cur_reason},
                )
            elif cur_reason == "synthesis-selection-needed":
                sel_info = run_doc.get("synthesis_selection")
                if not (isinstance(sel_info, Mapping) and sel_info.get("selected_id6")):
                    pending_alts, _rec = _pending_alternatives_for_actions(run_doc)
                    raise SynthEngineError(
                        "selection-pending",
                        f"run {run_id} awaits synthesis selection; run "
                        f"'aw synth decide {run_id} selection --choose <alt-id6|label> --message <text> --by-human' "
                        "before resuming",
                        exit_code=2,
                        detail={"pending_alternatives": pending_alts},
                    )
            else:
                spec = WAITING_REASONS.get(cur_reason)
                code = spec.refusal_code if spec else "waiting-unresolved"
                raise SynthEngineError(
                    code,
                    f"run {run_id} is waiting for human resolution ({cur_reason})",
                    exit_code=2,
                )

        # If frozen model disappeared from catalog, stop in waiting-for-human (catalog-missing)
        if missing_catalog:
            if not apply:
                return EngineResult(
                    cmd="synth resume",
                    exit_code=1,
                    outcome="preview",
                    state="waiting-for-human",
                    reason="catalog-missing",
                    applied=False,
                    verified=True,
                    complete=False,
                    run_id=run_id,
                    set_id=str(run_doc["set_id"]),
                    warnings=tuple(run_doc.get("warnings") or ()),
                    next=f"aw synth resume {run_id} --retry-stage --apply",
                    next_actions=(
                        f"aw synth resume {run_id} --retry-stage --apply",
                        f"aw synth cancel {run_id} --reason <text> --apply",
                    ),
                    message=f"Frozen model(s) missing from catalog: {', '.join(m['model'] for m in missing_catalog)}",
                    data=_redact_payload(repo, {"missing_catalog": missing_catalog}),
                )
            _record_state_transition(
                run_dir,
                run_doc,
                "waiting-for-human",
                repo_root=repo,
                companion_dir=comp,
                reason="catalog-missing",
                extra_event={"missing_catalog": missing_catalog},
            )
            nxt, nxt_acts = build_next_actions(
                run_id,
                state="waiting-for-human",
                waiting_reason="catalog-missing",
                kind=kind,
                brief_path=brief_path_rel,
                has_working_doc=bool(run_doc.get("working_doc_id6")),
            )
            return EngineResult(
                cmd="synth resume",
                exit_code=1,
                outcome="partial",
                state="waiting-for-human",
                reason="catalog-missing",
                applied=True,
                verified=True,
                complete=False,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=nxt,
                next_actions=nxt_acts,
                warnings=tuple(run_doc.get("warnings") or ()),
                message=f"Frozen model(s) missing from catalog: {', '.join(m['model'] for m in missing_catalog)}",
                data=_redact_payload(repo, {"missing_catalog": missing_catalog}),
            )

        if not apply:
            nxt = f"aw synth resume {run_id} --apply"
            return EngineResult(
                cmd="synth resume",
                exit_code=0,
                outcome="preview",
                state=cur_state,
                applied=False,
                verified=True,
                complete=False,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=nxt,
                next_actions=(nxt,),
                warnings=tuple(run_doc.get("warnings") or ()),
                message=f"Preview: resume run {run_id} from state {cur_state}.",
                data=_redact_payload(
                    repo,
                    {
                        "state": cur_state,
                        "waiting_reason": cur_reason,
                        "warnings": list(run_doc.get("warnings") or ()),
                    },
                ),
            )

        # Reconcile interrupted dispatches (R-86, R-86a, AC-48, AC-91)
        rec_res = _synth_dispatch.reconcile_interrupted_dispatches(
            run_dir,
            repo_root=repo,
            companion_dir=comp,
            host_session_probe=host_session_probe,
            pid_alive_fn=pid_alive_fn,
            start_token_fn=start_token_fn,
            refuse_existing_unknown=True,
        )
        if rec_res.waiting_reason == "unknown-outcome":
            run_doc["state"] = "waiting-for-human"
            run_doc["waiting_reason"] = "unknown-outcome"
            _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)
            nxt, nxt_acts = build_next_actions(
                run_id,
                state="waiting-for-human",
                waiting_reason="unknown-outcome",
                kind=kind,
                brief_path=brief_path_rel,
                unknown_dispatches=rec_res.unknown_outcome_dispatches,
            )
            return EngineResult(
                cmd="synth resume",
                exit_code=1,
                outcome="partial",
                state="waiting-for-human",
                reason="unknown-outcome",
                applied=True,
                verified=True,
                complete=False,
                run_id=run_id,
                set_id=str(run_doc["set_id"]),
                next=nxt,
                next_actions=nxt_acts,
                warnings=tuple(run_doc.get("warnings") or ()),
                message=(
                    f"Interrupted dispatch(es) entered unknown-outcome: "
                    f"{', '.join(rec_res.unknown_outcome_dispatches)}"
                ),
                data=_redact_payload(repo, rec_res.to_dict()),
            )

        # Adopt any recovered generation outcomes that were not yet published
        for rec_did, rec_outcome in rec_res.recovered_outcomes.items():
            dinfo = replayed.dispatches.get(rec_did, {})
            if (
                dinfo.get("stage") in ("generate", "generate-spec", "generate-research")
                and rec_outcome.documents
            ):
                _adopt_recovered_generation_outcome(
                    repo,
                    run_dir,
                    run_doc,
                    comp,
                    dispatch_id=rec_did,
                    participant=str(dinfo.get("participant") or ""),
                    outcome=rec_outcome,
                )

        # Reclaim stale worktrees from completed stages before continuing (R-81, AC-44c)
        _synth_dispatch.cleanup_run_worktrees(repo, run_id)
        _save_run_doc(run_dir, run_doc, repo_root=repo, companion_dir=comp)

        effective_start = (
            "generate"
            if run_doc.get("pending_regenerations")
            else str(run_doc.get("start_from_stage") or "generate")
        )
        with _EngineRunGuard(run_dir, install_signals=install_signals) as guard:
            final_result = _execute_stage_machine(
                repo_root=repo,
                run_dir=run_dir,
                run_doc=run_doc,
                companion_dir=comp,
                guard=guard,
                start_from_stage=effective_start,
                continue_reduced_confirmed=continue_reduced,
                defer_decisions_confirmed=defer_decisions,
                retry_stage_budget=retry_stage,
                subprocess_launcher=subprocess_launcher,
                oc_export_launcher=oc_export_launcher,
                clock_fn=clock_fn,
                sleep_fn=sleep_fn,
                start_token_fn=start_token_fn,
                progress_fn=progress_fn,
                has_web_access=has_web_access,
            )
        final_result.cmd = "synth resume"
        if rec_res.recovered_dispatches or rec_res.lost_dispatches:
            final_result.data["reconciled"] = rec_res.to_dict()
        should_finalize = bool(finalize and final_result.state == "ready-to-finalize")
        commit_on_finalize = bool((run_doc.get("resolved_config") or {}).get("commit"))
    finally:
        lock.release()

    if should_finalize:
        assert final_result is not None
        return _invoke_finalize_seam(
            repo,
            run_id,
            run_doc,
            final_result,
            cmd="synth resume",
            finalize_fn=finalize_fn,
            commit=commit_on_finalize,
        )

    assert final_result is not None
    return final_result


def run_cancel(
    repo_root: Path,
    run_selector: str,
    *,
    reason: Optional[str] = None,
    apply: bool = False,
    signal_fn: Optional[Callable[[int, int], None]] = None,
    start_token_fn: Optional[Callable[[int], Optional[str]]] = None,
) -> EngineResult:
    """Cancel a non-terminal synth run (R-07, R-63a receipt guard, R-85 cross-terminal signaling)."""
    repo = Path(repo_root)
    entry = _synth_state.resolve_run_selector(repo, run_selector, mutating=False)
    run_dir = entry.run_dir
    run_id = entry.run_id
    run_doc = _load_run_doc(run_dir, repo)
    clean_reason = (reason or "cancelled by operator").strip()

    # R-63a receipt guard: refuse already-published even before checking lock/terminal
    if _check_receipt_exists(run_dir, run_doc, repo):
        raise SynthEngineError(
            "already-published",
            f"cannot cancel run {run_id}: finalize receipt already exists (R-63a)",
            exit_code=2,
            detail={"run_id": run_id},
        )
    if entry.is_terminal:
        raise SynthEngineError(
            "run-terminal",
            f"run {run_id} is already in terminal state {entry.state!r}",
            exit_code=2,
            detail={"run_id": run_id, "state": entry.state},
        )

    if not apply:
        locked = _synth_state.is_run_locked(run_dir)
        nxt = f"aw synth cancel {run_id} --reason {shlex.quote(clean_reason)} --apply"
        return EngineResult(
            cmd="synth cancel",
            exit_code=0,
            outcome="preview",
            state=entry.state,
            applied=False,
            verified=True,
            complete=False,
            run_id=run_id,
            set_id=entry.set_id,
            next=nxt,
            next_actions=(nxt,),
            message=f"Preview: cancel run {run_id} ({'locked/live' if locked else entry.state}).",
            data=_redact_payload(
                repo,
                {
                    "run_id": run_id,
                    "state": entry.state,
                    "locked": locked,
                    "reason": clean_reason,
                },
            ),
        )

    # Cross-terminal cancel on a locked run: write cancel-requested.json + SIGTERM without blocking (R-85, AC-47b)
    if _synth_state.is_run_locked(run_dir):
        creq = _synth_state.request_cancel_locked_run(
            run_dir,
            reason=clean_reason,
            signal_fn=signal_fn,
            start_token_fn=start_token_fn,
        )
        nxt = f"aw synth status {run_id}"
        return EngineResult(
            cmd="synth cancel",
            exit_code=0,
            outcome="ok",
            state="running",
            reason=clean_reason,
            applied=True,
            verified=True,
            complete=False,
            run_id=run_id,
            set_id=entry.set_id,
            next=nxt,
            next_actions=(nxt,),
            message=f"Signalled active run {run_id} to cancel ({clean_reason}).",
            data=_redact_payload(
                repo,
                {
                    "cross_terminal": True,
                    **creq.to_dict(),
                },
            ),
        )

    # Unlocked run: acquire lock and perform full R-07 teardown
    lock = _synth_state.acquire_run_lock(run_dir)
    try:
        run_doc = _load_run_doc(run_dir, repo)
        if _check_receipt_exists(run_dir, run_doc, repo):
            raise SynthEngineError(
                "already-published",
                f"cannot cancel run {run_id}: finalize receipt already exists (R-63a)",
                exit_code=2,
            )
        comp = _resolve_companion_dir(run_doc, repo)
        teardown = _perform_cancel_teardown(
            repo, run_dir, run_doc, reason=clean_reason, companion_dir=comp
        )
        nxt, nxt_acts = build_next_actions(
            run_id,
            state="cancelled",
            kind=str(run_doc["kind"]),
            brief_path=str((run_doc.get("brief") or {}).get("path") or "<brief>"),
        )
        return EngineResult(
            cmd="synth cancel",
            exit_code=0,
            outcome="ok",
            state="cancelled",
            reason=clean_reason,
            applied=True,
            verified=True,
            complete=True,
            run_id=run_id,
            set_id=str(run_doc["set_id"]),
            next=nxt,
            next_actions=nxt_acts,
            message=f"Cancelled run {run_id}: {clean_reason}",
            data=_redact_payload(repo, teardown),
        )
    finally:
        lock.release()


def run_status(
    repo_root: Path,
    run_selector: str = "last",
    *,
    plan: bool = False,
    explicit: bool = False,
    export_config: bool = False,
    verbose: bool = False,
) -> EngineResult:
    """Lock-free status inspection supporting --plan, --explicit, --export-config, and --verbose (R-09, R-85, R-88)."""
    repo = Path(repo_root)
    entry = _synth_state.resolve_run_selector(repo, run_selector, mutating=False)
    run_dir = entry.run_dir
    run_id = entry.run_id

    run_doc = _load_run_doc(run_dir, repo)
    comp = _resolve_companion_dir(run_doc, repo)
    replayed, raw_events = _replay_effective_state(run_dir, fail_closed_state=False)
    cur_state = replayed.state if replayed.valid else "failed"
    cur_reason = replayed.waiting_reason or run_doc.get("waiting_reason")

    ledger = (
        _synth_loops.FindingsLedger.load(comp, run_id=run_id)
        if comp is not None
        else _synth_loops.FindingsLedger(run_id=run_id)
    )
    summary = _compute_participation_and_soft_limitations(repo, run_doc, ledger)
    warnings = list(summary["warnings"])

    summaries_map = _load_dispatch_summaries(run_dir, comp)
    metrics_totals = _synth_dispatch.summarize_dispatch_metrics(
        list(summaries_map.values())
    )
    cfg = dict(run_doc.get("resolved_config") or {})
    max_dispatches = int(cfg.get("max_dispatches", 40))
    used_dispatches = _count_used_dispatches(run_dir)
    isolation_map = {
        str(p.get("label")): str(
            (p.get("capability") or {}).get("isolation")
            or p.get("isolation")
            or "enforced"
        )
        for p in (cfg.get("participants") or [])
        if isinstance(p, Mapping) and p.get("label")
    }

    companion_validation: Optional[Dict[str, Any]] = None
    if verbose and comp is not None:
        cval = _synth_outcome.validate_companion_files(comp)
        companion_validation = cval.to_dict()
        if not cval.valid and "companion-invalid" not in warnings:
            warnings.append("companion-invalid")

    # --explicit reproducible command (R-09, R-121, AC-59, AC-102)
    explicit_cmd: Optional[str] = None
    if explicit or plan:
        brief_arg = str(
            run_doc.get("original_brief_path")
            or (run_doc.get("brief") or {}).get("path")
            or "<brief>"
        )
        fs_info = run_doc.get("from_spec")
        rf_info = run_doc.get("research_from")
        explicit_cmd = format_explicit_start_command(
            kind=str(run_doc["kind"]),
            brief_arg=brief_arg,
            set_id=str(run_doc["set_id"]),
            slug=str(run_doc["slug"]),
            resolved_config=cfg,
            budgets=run_doc.get("budgets"),
            as_of=str(run_doc.get("as_of") or "")
            if run_doc["kind"] == "research"
            else None,
            partition=str(run_doc.get("partition") or "same")
            if run_doc["kind"] == "research"
            else None,
            from_spec=str(fs_info["id6"]) if isinstance(fs_info, Mapping) else None,
            incumbent=str(fs_info.get("incumbent", "hidden"))
            if isinstance(fs_info, Mapping)
            else "hidden",
            research_from=str(rf_info["source_ref"])
            if isinstance(rf_info, Mapping)
            else None,
            source_commit=str(run_doc.get("source_commit") or ""),
            source_scopes=list(run_doc.get("source_scope") or ()),
            max_seconds=run_doc.get("max_seconds"),
            apply_flag=True,
        )

    # --export-config via synth_config.export_frozen_config (R-09, R-19a, AC-59)
    exported_cfg: Optional[Dict[str, Any]] = None
    if export_config:
        exported_cfg = _export_frozen_config_from_run_doc(run_doc)

    pending_gate_docs = list(
        (run_doc.get("active_stage_gate") or {}).get("pending_docs") or []
    )
    modified_docs = [
        str(m.get("id6"))
        for m in (run_doc.get("modified_artifacts") or [])
        if isinstance(m, Mapping) and m.get("id6")
    ]
    unknown_dids = [
        did
        for did, dinfo in replayed.dispatches.items()
        if dinfo.get("status") == "unknown-outcome"
    ]
    wdoc_id6 = run_doc.get("working_doc_id6")
    pending_alts, sel_rec = _pending_alternatives_for_actions(run_doc)
    nxt, nxt_acts = build_next_actions(
        run_id,
        state=cur_state,
        waiting_reason=cur_reason if cur_state == "waiting-for-human" else None,
        kind=str(run_doc["kind"]),
        brief_path=str((run_doc.get("brief") or {}).get("path") or "<brief>"),
        working_doc_id6=wdoc_id6,
        open_conflicts=summary["open_maintainer_conflicts"],
        pending_gate_docs=pending_gate_docs,
        pending_alternatives=pending_alts,
        selector_recommendation=sel_rec,
        unknown_dispatches=unknown_dids,
        modified_docs=modified_docs,
        has_candidates=summary["surviving_count"] > 0,
        has_working_doc=bool(wdoc_id6),
        has_earlier_working_revision=bool(wdoc_id6),
        auto_advance=run_doc.get("auto_advance"),
    )

    total_open_material = sum(int(lp["open_material"]) for lp in summary["loops"])
    is_clean = (
        cur_state in ("running", "ready-to-finalize", "finalized-clean")
        and not warnings
        and not summary["soft_limitations"]
        and total_open_material == 0
    )
    exit_code = 0 if is_clean else 1
    if cur_state == "failed":
        outcome = "error"
    elif is_clean:
        outcome = "ok"
    elif cur_state in ("ready-to-finalize", "finalized-with-limitations"):
        outcome = "findings"
    else:
        outcome = "partial"

    data: Dict[str, Any] = {
        "run_id": run_id,
        "set_id": str(run_doc["set_id"]),
        "kind": str(run_doc["kind"]),
        "state": cur_state,
        "waiting_reason": cur_reason if cur_state == "waiting-for-human" else None,
        "locked": _synth_state.is_run_locked(run_dir),
        "participation": summary["participation"],
        "model_diversity": summary["model_diversity"],
        "isolation": isolation_map,
        "gates": str(cfg.get("gates") or "exceptions"),
        "loops": summary["loops"],
        "open_material_total": total_open_material,
        "open_conflicts": summary["open_maintainer_conflicts"],
        "soft_limitations": summary["soft_limitations"],
        "dispatches": {
            "used": used_dispatches,
            "limit": max_dispatches,
            "remaining": max(0, max_dispatches - used_dispatches),
        },
        "elapsed_active_seconds": float(run_doc.get("elapsed_active_seconds") or 0.0),
        "max_seconds": run_doc.get("max_seconds"),
        "unknown_cost_dispatches": int(
            metrics_totals.get("unknown_cost_dispatches", 0)
        ),
        "metrics_totals": metrics_totals,
        "working_doc_id6": wdoc_id6,
        "matrix_id6": run_doc.get("matrix_id6"),
        "brief_id6": (run_doc.get("brief") or {}).get("id6"),
        "request_digest": run_doc.get("request_digest"),
        "config_digest": run_doc.get("config_digest"),
    }
    if run_doc.get("alternative_syntheses"):
        data["alternative_syntheses"] = copy.deepcopy(run_doc["alternative_syntheses"])
    if run_doc.get("synthesis_selection") is not None:
        data["synthesis_selection"] = copy.deepcopy(run_doc["synthesis_selection"])
    if plan:
        data["plan"] = run_doc.get("plan")
    if explicit_cmd is not None:
        data["explicit_command"] = explicit_cmd
    if exported_cfg is not None:
        data["exported_config"] = exported_cfg
    if verbose:
        data["events"] = raw_events
        data["companion_validation"] = companion_validation

    return EngineResult(
        cmd="synth status",
        exit_code=exit_code,
        outcome=outcome,
        state=cur_state,
        reason=cur_reason,
        applied=False,
        verified=True,
        complete=cur_state
        in ("ready-to-finalize", "finalized-clean", "finalized-with-limitations"),
        run_id=run_id,
        set_id=str(run_doc["set_id"]),
        next=nxt,
        next_actions=nxt_acts,
        warnings=tuple(warnings),
        message=f"Run {run_id}: state={cur_state} ({summary['participation']}).",
        data=_redact_payload(repo, data),
        plan=_redact_payload(repo, run_doc.get("plan")) if plan else None,
    )


def _export_frozen_config_from_run_doc(run_doc: Mapping[str, Any]) -> Dict[str, Any]:
    """Reconstruct a ``ResolvedSynthConfig`` from frozen ``run.json`` and call ``synth_config.export_frozen_config``."""
    cfg = dict(run_doc.get("resolved_config") or {})
    budgets = dict(run_doc.get("budgets") or {})
    participants: List[_synth_config.ResolvedParticipant] = []
    for raw_p in cfg.get("participants") or []:
        if not isinstance(raw_p, Mapping):
            continue
        lbl = str(raw_p.get("label") or "")
        launch_d = dict(raw_p.get("launch") or {})
        cap_d = dict(raw_p.get("capability") or {})
        runner = str(
            launch_d.get("runner") or raw_p.get("runner") or cap_d.get("runner") or "oc"
        )
        model_id = str(
            launch_d.get("model")
            or raw_p.get("model_id")
            or cap_d.get("model_id")
            or ""
        )
        variant_val = (
            launch_d.get("variant") if "variant" in launch_d else raw_p.get("variant")
        )
        agent_val = launch_d.get("agent") if "agent" in launch_d else raw_p.get("agent")
        launch = _runner_profiles.ResolvedLaunch(
            runner=runner,
            model=model_id,
            variant=variant_val,
            agent=agent_val,
            validate=bool(launch_d.get("validate", False)),
            requested_profile=str(raw_p.get("profile") or ""),
            applied_profile=str(raw_p.get("profile") or ""),
            config_source=launch_d.get("config_source"),
            config_present=bool(launch_d.get("config_present", True)),
            config_digest=str(launch_d.get("config_digest") or ""),
            provenance=dict(
                launch_d.get("provenance") or raw_p.get("launch_provenance") or {}
            ),
        )
        cap = _synth_config.ParticipantCapability(
            label=lbl,
            runner=runner,
            ace=str(cap_d.get("ace") or ("opencode" if runner == "oc" else "agy")),
            profile=str(raw_p.get("profile") or ""),
            model_id=model_id,
            model_token=str(
                raw_p.get("model_token")
                or raw_p.get("model")
                or cap_d.get("model_token")
                or ""
            ),
            variant=variant_val,
            provider=str(
                cap_d.get("provider") or _synth_config.derive_provider(runner, model_id)
            ),
            verdict=str(cap_d.get("verdict") or "ok"),
            effort_verdict=str(cap_d.get("effort_verdict") or "ok"),
            catalog_present=cap_d.get("catalog_present"),
            uncataloged_allowed=bool(cap_d.get("uncataloged_allowed", False)),
            read_only_satisfied=bool(cap_d.get("read_only_satisfied", True)),
            worktree_isolation=str(cap_d.get("worktree_isolation") or "enforced"),
            out_of_worktree_access=str(
                cap_d.get("out_of_worktree_access") or "denied-by-host"
            ),
            isolation=str(
                cap_d.get("isolation")
                or _synth_dispatch.isolation_label_for_runner(runner)
            ),
            write_confinement=str(
                cap_d.get("write_confinement") or _synth_config.WRITE_CONFINEMENT_LABEL
            ),
            network=str(cap_d.get("network") or _synth_config.NETWORK_ISOLATION_LABEL),
            warnings=tuple(cap_d.get("warnings") or ()),
        )
        participants.append(
            _synth_config.ResolvedParticipant(
                label=lbl,
                profile=str(raw_p.get("profile") or ""),
                model_token=str(
                    raw_p.get("model_token")
                    or raw_p.get("model")
                    or cap_d.get("model_token")
                    or ""
                ),
                launch=launch,
                capability=cap,
                budget_overrides=dict(raw_p.get("budget_overrides") or {}),
                budget_source=str(raw_p.get("budget_source") or "fallback"),
            )
        )

    roles_d = dict(cfg.get("roles") or {})
    sr_val = (
        roles_d.get("synth-refine")
        or roles_d.get("synth_refine")
        or (participants[0].label if participants else "")
    )
    roles = _synth_config.ResolvedStageRoles(
        synthesize=roles_d.get("synthesize"),
        synth_refine=str(sr_val),
        verify=roles_d.get("verify"),
        refine_reviewers=dict(roles_d.get("refine_reviewers") or {}),
        explicit_refine_role=roles_d.get("explicit_refine_role")
        or roles_d.get("refine"),
        sources=dict(roles_d.get("sources") or {}),
        select=roles_d.get("select"),
    )
    pol_d = dict(cfg.get("policy") or {})
    policy = _synth_config.ProjectSynthPolicy(
        max_participants=pol_d.get("max_participants"),
        max_dispatches_ceiling=pol_d.get("max_dispatches_ceiling"),
        allowed_providers=(
            tuple(pol_d["allowed_providers"])
            if pol_d.get("allowed_providers") is not None
            else None
        ),
        template_dir=pol_d.get("template_dir"),
        roster_templates=dict(pol_d.get("roster_templates") or {}),
        source=None,
        present=bool(pol_d.get("present", False)),
    )
    resolved_obj = _synth_config.ResolvedSynthConfig(
        kind=str(cfg.get("kind") or run_doc["kind"]),
        mode=str(cfg.get("mode") or "thorough"),
        gates=str(cfg.get("gates") or "exceptions"),
        commit=bool(cfg.get("commit", False)),
        concurrency=int(cfg.get("concurrency", 1)),
        allow_reduced=bool(cfg.get("allow_reduced", False)),
        refine_cap=int(cfg.get("refine_cap", 3)),
        synth_refine_cap=int(cfg.get("synth_refine_cap", 3)),
        max_dispatches=int(cfg.get("max_dispatches", 40)),
        retry_budget=int(cfg.get("retry_budget", 2)),
        review=str(cfg.get("review") or "cross"),
        verify=bool(cfg.get("verify", True)),
        participants=tuple(participants),
        roles=roles,
        value_sources=dict(cfg.get("value_sources") or {}),
        distinct_model_count=int(cfg.get("distinct_model_count", len(participants))),
        model_diversity=str(
            cfg.get("model_diversity") or f"{len(participants)} of {len(participants)}"
        ),
        providers=tuple(cfg.get("providers") or ()),
        allow_uncataloged=tuple(cfg.get("allow_uncataloged") or ()),
        policy=policy,
        roster_name=cfg.get("roster_name"),
        from_frozen_config=bool(cfg.get("from_frozen_config", False)),
        has_hidden_incumbent=bool(cfg.get("has_hidden_incumbent", False)),
        warnings=tuple(cfg.get("warnings") or ()),
        synthesizers=tuple(cfg.get("synthesizers") or ()),
        selection_mode=str(cfg.get("selection_mode") or "auto"),
    )
    return _synth_config.export_frozen_config(resolved_obj, resolved_budgets=budgets)


def run_findings(
    repo_root: Path,
    run_selector: str,
    *,
    open_only: bool = False,
    doc: Optional[str] = None,
    severity: Optional[str] = None,
) -> EngineResult:
    """Lock-free inspection of ``<C>/findings.json`` filtered by --open, --doc, and --severity (Section 3.6)."""
    repo = Path(repo_root)
    if severity is not None and severity not in _review_findings.SEVERITIES:
        raise SynthEngineError(
            "invalid-severity",
            f"--severity must be one of {list(_review_findings.SEVERITIES)}, got {severity!r}",
            exit_code=2,
        )

    entry = _synth_state.resolve_run_selector(repo, run_selector, mutating=False)
    run_dir = entry.run_dir
    run_id = entry.run_id
    run_doc = _load_run_doc(run_dir, repo)
    comp = _resolve_companion_dir(run_doc, repo)

    if doc is not None:
        _synth_state.resolve_doc_in_run(run_dir, doc)

    ledger = (
        _synth_loops.FindingsLedger.load(comp, run_id=run_id)
        if comp is not None
        else _synth_loops.FindingsLedger(run_id=run_id)
    )

    sev_rank = {s: i for i, s in enumerate(_review_findings.SEVERITIES)}
    min_rank = sev_rank[severity] if severity is not None else -1

    matched: List[Dict[str, Any]] = []
    for f in ledger.findings:
        if open_only and str(f.get("disposition") or "open") != "open":
            continue
        if doc is not None:
            fdoc = str(f.get("doc_id6") or "")
            fid = str(f.get("id") or "")
            if fdoc != doc and not fid.startswith(f"{doc}."):
                continue
        fsev = str(f.get("severity") or "low")
        if sev_rank.get(fsev, 0) < min_rank:
            continue
        matched.append(copy.deepcopy(f))

    replayed, _ = _replay_effective_state(run_dir, fail_closed_state=False)
    cur_state = replayed.state if replayed.valid else "failed"
    open_material_count = sum(
        1
        for f in ledger.findings
        if str(f.get("disposition") or "open") == "open"
        and _synth_outcome.is_finding_material(
            str(f.get("severity") or "low"), str(f.get("class") or "clarity"), repo
        )
    )
    is_clean = (
        cur_state in ("running", "ready-to-finalize", "finalized-clean")
        and open_material_count == 0
    )
    nxt, nxt_acts = build_next_actions(
        run_id,
        state=cur_state,
        waiting_reason=replayed.waiting_reason,
        kind=str(run_doc["kind"]),
        working_doc_id6=run_doc.get("working_doc_id6"),
        has_working_doc=bool(run_doc.get("working_doc_id6")),
        auto_advance=run_doc.get("auto_advance"),
    )
    return EngineResult(
        cmd="synth findings",
        exit_code=0 if is_clean else 1,
        outcome="ok" if is_clean else "findings",
        state=cur_state,
        applied=False,
        verified=True,
        complete=True,
        run_id=run_id,
        set_id=str(run_doc["set_id"]),
        next=nxt,
        next_actions=nxt_acts,
        message=f"Found {len(matched)} finding(s) for run {run_id}.",
        data=_redact_payload(
            repo,
            {
                "run_id": run_id,
                "count": len(matched),
                "open_material_total": open_material_count,
                "filters": {
                    "open": open_only,
                    "doc": doc,
                    "severity": severity,
                },
                "findings": matched,
            },
        ),
    )


def run_list(
    repo_root: Path,
    *,
    active: bool = False,
    set_id: Optional[str] = None,
) -> EngineResult:
    """Lock-free listing of synth runs (``driver.id == 'synth'`` only), filtered by --active and --set."""
    repo = Path(repo_root)
    if set_id is not None:
        _synth_freeze.validate_synth_setid(repo, set_id)

    entries = _synth_state.list_synth_runs(repo)
    filtered: List[Dict[str, Any]] = []
    for e in entries:
        if active and e.is_terminal:
            continue
        if set_id is not None and e.set_id != set_id:
            continue
        row = e.to_dict()
        row["locked"] = _synth_state.is_run_locked(e.run_dir)
        row["run_dir"] = _synth_state.repo_relative_posix(e.run_dir, repo)
        filtered.append(row)

    nxt = (
        f"aw synth status {filtered[0]['run_id']}"
        if filtered
        else "aw synth spec <brief.md>"
    )
    return EngineResult(
        cmd="synth list",
        exit_code=0,
        outcome="ok",
        state=None,
        applied=False,
        verified=True,
        complete=True,
        set_id=set_id,
        next=nxt,
        next_actions=(nxt,),
        message=f"Listed {len(filtered)} synth run(s).",
        data=_redact_payload(
            repo,
            {
                "count": len(filtered),
                "active_only": active,
                "set_id": set_id,
                "runs": filtered,
            },
        ),
    )


def _parse_iso_utc(raw: str) -> Optional[datetime.datetime]:
    text = (raw or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(datetime.timezone.utc)


def _is_strictly_inside(child: Path, parent: Path) -> bool:
    """Return True strictly when ``child`` resolves inside ``parent`` and is not ``parent`` itself."""
    try:
        resolved_parent = parent.resolve()
        resolved_child = child.resolve()
    except OSError:
        return False
    if resolved_child == resolved_parent:
        return False
    try:
        resolved_child.relative_to(resolved_parent)
        return True
    except ValueError:
        return False


def run_prune(
    repo_root: Path,
    *,
    older_than: Union[int, float] = DEFAULT_PRUNE_OLDER_THAN_DAYS,
    apply: bool = False,
    clock_fn: Optional[Callable[[], Union[datetime.datetime, float]]] = None,
) -> EngineResult:
    """Preview or delete disposable terminal synth run directories and surviving worktrees older than N days."""
    if (
        isinstance(older_than, bool)
        or not isinstance(older_than, (int, float))
        or older_than <= 0
    ):
        raise SynthEngineError(
            "invalid-older-than",
            f"--older-than must be a positive number of days, got {older_than!r}",
            exit_code=2,
        )

    repo = Path(repo_root)
    if clock_fn is not None:
        now_raw = clock_fn()
        if isinstance(now_raw, datetime.datetime):
            now_dt = (
                now_raw.astimezone(datetime.timezone.utc)
                if now_raw.tzinfo is not None
                else now_raw.replace(tzinfo=datetime.timezone.utc)
            )
        else:
            now_dt = datetime.datetime.fromtimestamp(
                float(now_raw), tz=datetime.timezone.utc
            )
    else:
        now_dt = datetime.datetime.now(datetime.timezone.utc)

    cutoff = now_dt - datetime.timedelta(days=float(older_than))
    state_root = _runner_shared.state_root(repo)
    runs = _synth_state.list_synth_runs(repo)

    eligible: List[Dict[str, Any]] = []
    for entry in runs:
        if not entry.is_terminal:
            continue
        if _synth_state.is_run_locked(entry.run_dir):
            continue
        # Strict containment check inside runner_shared.state_root(repo)
        if not entry.run_dir.name.startswith("run-") or not _is_strictly_inside(
            entry.run_dir, state_root
        ):
            continue
        ts = _parse_iso_utc(entry.updated_at) or _parse_iso_utc(entry.created_at)
        if ts is None:
            try:
                ts = datetime.datetime.fromtimestamp(
                    entry.run_dir.stat().st_mtime, tz=datetime.timezone.utc
                )
            except OSError:
                continue
        if ts >= cutoff:
            continue

        # Discover surviving worktrees matching synth-<run_id>-*
        wt_root = _synth_dispatch._worktree_lease.worktrees_root(repo)
        surviving_wts: List[str] = []
        if wt_root.is_dir():
            prefix = f"synth-{entry.run_id}-"
            for child in sorted(wt_root.iterdir()):
                if child.is_dir() and child.name.startswith(prefix):
                    surviving_wts.append(_synth_state.repo_relative_posix(child, repo))

        eligible.append(
            {
                "run_id": entry.run_id,
                "state": entry.state,
                "set_id": entry.set_id,
                "age_days": round((now_dt - ts).total_seconds() / 86400.0, 2),
                "run_dir": _synth_state.repo_relative_posix(entry.run_dir, repo),
                "_abs_run_dir": entry.run_dir,
                "surviving_worktrees": surviving_wts,
            }
        )

    if not eligible:
        return EngineResult(
            cmd="synth prune",
            exit_code=1,
            outcome="findings",
            state=None,
            applied=bool(apply),
            verified=True,
            complete=True,
            next="aw synth list",
            next_actions=("aw synth list",),
            message=f"No terminal synth runs older than {older_than} day(s) are eligible for pruning.",
            data=_redact_payload(
                repo,
                {"older_than_days": older_than, "eligible": [], "deleted": []},
            ),
        )

    if not apply:
        public_eligible = [
            {k: v for k, v in item.items() if not k.startswith("_")}
            for item in eligible
        ]
        nxt = f"aw synth prune --older-than {older_than} --apply"
        return EngineResult(
            cmd="synth prune",
            exit_code=0,
            outcome="preview",
            state=None,
            applied=False,
            verified=True,
            complete=False,
            next=nxt,
            next_actions=(nxt,),
            message=f"Preview: {len(eligible)} terminal synth run(s) eligible for pruning.",
            data=_redact_payload(
                repo,
                {
                    "older_than_days": older_than,
                    "eligible": public_eligible,
                    "deleted": [],
                },
            ),
        )

    deleted: List[Dict[str, Any]] = []
    for item in eligible:
        abs_dir: Path = item["_abs_run_dir"]
        if not abs_dir.name.startswith("run-") or not _is_strictly_inside(
            abs_dir, state_root
        ):
            raise SynthEngineError(
                "prune-path-escape",
                f"refusing to delete directory outside state_root: {abs_dir.name}",
                exit_code=2,
            )
        removed_wts = _synth_dispatch.cleanup_run_worktrees(repo, item["run_id"])
        if abs_dir.is_dir():
            shutil.rmtree(abs_dir)
        deleted.append(
            {
                "run_id": item["run_id"],
                "state": item["state"],
                "run_dir": item["run_dir"],
                "removed_worktrees": [
                    _synth_state.repo_relative_posix(p, repo) for p in removed_wts
                ],
            }
        )

    return EngineResult(
        cmd="synth prune",
        exit_code=0,
        outcome="ok",
        state=None,
        applied=True,
        verified=True,
        complete=True,
        next="aw synth list",
        next_actions=("aw synth list",),
        message=f"Pruned {len(deleted)} terminal synth run(s).",
        data=_redact_payload(
            repo,
            {
                "older_than_days": older_than,
                "deleted": deleted,
            },
        ),
    )


__all__ = [
    "DEFAULT_PRUNE_OLDER_THAN_DAYS",
    "EngineResult",
    "MAX_CANDIDATE_REGENERATIONS",
    "MAX_SYNTHESIS_REJECTIONS",
    "SynthEngineError",
    "WAITING_REASONS",
    "WaitingReasonSpec",
    "build_next_actions",
    "format_explicit_start_command",
    "is_waiting_reason_hard_block",
    "run_accept",
    "run_cancel",
    "run_decide",
    "run_findings",
    "run_import_candidates",
    "run_import_returns",
    "run_list",
    "run_preview",
    "run_prune",
    "run_reject",
    "run_resume",
    "run_start",
    "run_status",
]
