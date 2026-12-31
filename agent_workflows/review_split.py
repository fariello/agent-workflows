"""Automated post-review plan split engine (spec 34var-nim29 Section 10, Section 12).

Implements:
- Detection of an R6 split recommendation and proposed breakdown from the newest
  review round (`extract_r6_split_recommendation`).
- Split eligibility refusal checks (`check_split_eligibility`) enforcing:
  1. Plans whose pre-review status (checking both `initial_status` captured before
     review-start demotion and the pre-Prompt-1 metadata state) was `approved` are
     never split automatically (spec 34var-nim29 Section 10 item 1, AC-12).
  2. Plans carrying a non-empty `split_from` metadata field are never split
     automatically (spec 34var-nim29 Section 10 item 7).
- Deterministic validation of a newly authored replacement Set (`validate_split_set`)
  checking setid grammar/length/uniqueness, Order-00 orchestrator + Order-01+ child
  membership, `to-review` status, `ipd_lint.lint_file(..., checkpoint="author")`,
  `check_engine.evaluate_durable_carrier`, `orchestrator_readiness.review_readiness`,
  and (when `original_text` is provided) the `## Split coverage` obligation map.
- Transactional metadata-log graph transfer, dependent `item_dependencies` rewriting,
  exact per-child prerequisite preservation check, retirement via `aw ipd set superseded`,
  and full rollback on any failure (`apply_split_graph_and_retire`, `rollback_split_artifacts`).
"""

from __future__ import annotations

import argparse
import contextlib
import re
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent_workflows import (
    artifact_core as _core,
    artifact_meta as _meta,
    artifact_naming as _naming,
    check_engine as _check_engine,
    ipd_lint as _ipd_lint,
    open_questions as _open_questions,
    orchestrator_readiness as _orch_readiness,
    plans as _plans,
    split_coverage as _split_coverage,
    status_set as _status_set,
)

# Refusal codes (individually detectable per GUIDING_PRINCIPLES P16).
REFUSAL_APPROVED = "split-refused-approved"
REFUSAL_ALREADY_SPLIT = "split-refused-already-split"

# Strict dispatch-authorization codes (Phase 1B, research 32sum-ken83 Section 3.4).
AUTH_NO_R6 = "split-auth-no-r6"
AUTH_MISSING_CHECKED = "split-auth-missing-checked"
AUTH_DECISION_MISSING = "split-auth-decision-missing"
AUTH_DECISION_CONFLICT = "split-auth-decision-conflict"
AUTH_DECLINED = "split-auth-declined"
AUTH_INCOMPLETE_BREAKDOWN = "split-auth-incomplete-breakdown"
AUTH_NO_SPLIT_FINDING = "split-auth-no-split-finding"
AUTH_VERDICT_MISMATCH = "split-auth-verdict-mismatch"

_STRICT_ROUND_HEADING_RE = re.compile(r"(?m)^##\s+Round\s+(\d+)\b.*$")
_H2_OR_H3_HEADING_RE = re.compile(r"(?m)^#{2,3}\s+")
_SPLIT_DECISION_LINE_RE = re.compile(r"(?im)^\s*(?:-\s*)?Split-Recommended\s*:(.*)$")
_SET_ID_GRAMMAR_RE = re.compile(r"^[a-z][a-z0-9-]{0,23}$")
_SPLIT_FINDING_AREA_RE = re.compile(r"\b(?:r6|decomposition|split)\b", re.IGNORECASE)
_SPLIT_FINDING_SPEC_REF_RE = re.compile(r"\bR6\.\d", re.IGNORECASE)
_SPLIT_FINDING_ACTION_RE = re.compile(
    r"\b(?:split\s+into|separate\s+child\s+(?:plans?|ipds?)|"
    r"replacement\s+(?:plans?|sets?|child(?:ren)?)|decompose\s+into)\b",
    re.IGNORECASE,
)
_SPLIT_FINDING_NEGATED_RE = re.compile(
    r"\b(?:no\s+(?:child[- ]plan\s+)?split|split\s+not\s+(?:needed|recommended)|"
    r"do\s+not\s+split|declined?\s+(?:a\s+)?split)\b",
    re.IGNORECASE,
)

# Provenance and release-gate fields transferred off the superseded original onto the new Set.
TRANSFER_FIELDS: tuple[str, ...] = ("from_backlog", "from_spec", "blocks_release")

# Patterns for parsing R6 split recommendations from review records.
_ROUND_HEADING_RE = re.compile(r"(?m)^##\s+Round\s+\d+\b.*$")
_STEP_R6_HEADING_RE = re.compile(r"(?im)^###\s+Step\s+R6\b.*$")
_H3_HEADING_RE = re.compile(r"(?m)^###\s+")
_FINDINGS_HEADING_RE = re.compile(r"(?im)^###\s+Findings\b.*$")

_SPLIT_RECOMMENDED_RE = re.compile(
    r"(?im)^\s*(?:-\s*)?Split-Recommended\s*:\s*(yes|no)\b"
)
_AW_SPLIT_MARKER_RE = re.compile(
    r"(?im)^\s*AW-SPLIT\s*:\s*(yes|no|[a-z][a-z0-9-]*)\s*$"
)
_PROPOSED_SET_RE = re.compile(
    r"(?im)^\s*(?:-\s*)?Proposed[- ]Set(?:\s+id)?\s*:\s*`?([A-Za-z0-9_-]+)`?"
)
_ORCHESTRATOR_SCOPE_RE = re.compile(
    r"(?im)^\s*(?:-\s*)?Orchestrator[- ]Scope\s*:\s*(.+?)\s*$"
)
_CHILD_PLANS_HEADER_RE = re.compile(
    r"(?im)^\s*(?:-\s*)?Child[- ](?:Plans|Boundaries)\s*:\s*(.*)$"
)
_NO_SPLIT_PROSE_RE = re.compile(
    r"(?i)\b(?:no\s+split(?:\s+is)?\s+recommended|split\s+not\s+recommended|"
    r"does\s+not\s+recommend\s+(?:a\s+)?split|do\s+not\s+split|result\s*:\s*no\s+findings)\b"
)
_AW_SPLIT_SET_REPLY_RE = re.compile(
    r"(?m)^\s*AW-SPLIT-SET\s*:\s*`?([A-Za-z0-9_-]+)`?\s*$"
)

# Dependency edge prefix + artifact id pattern (supports both id6 and id10 tokens).
_DEP_TOKEN_RE = re.compile(
    r"^(?P<prefix>(?:executed:|exists:[^:\s]+:|exists:|state:[^:\s]+:[^:\s]+:)?)"
    r"(?P<id>[0-9]{2}[a-z]{3}-[a-z]{3}[0-9]{2}|[a-z0-9]{6})$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SplitRecommendation:
    """Parsed R6 split recommendation from a review record's current round."""

    recommended: bool
    proposed_set_id: str | None = None
    orchestrator_scope: str | None = None
    child_boundaries: tuple[str, ...] = ()
    raw_section: str = ""


@dataclass(frozen=True)
class SplitEligibility:
    """Eligibility result for automatic post-review splitting."""

    eligible: bool
    code: str | None = None
    reason: str = ""


@dataclass(frozen=True)
class SplitAuthorization:
    """Strict dispatch-authorization result for automatic post-review replacement."""

    authorized: bool
    code: str | None = None
    reason: str = ""
    recommendation: SplitRecommendation = SplitRecommendation(recommended=False)


@dataclass(frozen=True)
class SplitSetValidation:
    """Validation verdict for a newly authored split Set before graph mutation."""

    valid: bool
    errors: tuple[str, ...] = ()
    orchestrator_path: Path | None = None
    orchestrator_id6: str | None = None
    child_paths: tuple[Path, ...] = ()
    child_id6s: tuple[str, ...] = ()
    plan_id6s: tuple[str, ...] = ()
    coverage_mapping: tuple[tuple[str, str, str, str], ...] = ()


@dataclass(frozen=True)
class SplitApplyResult:
    """Summary of an applied transactional split, graph transfer, and retirement."""

    original_id6: str
    new_set_id: str
    orchestrator_id6: str
    child_id6s: tuple[str, ...]
    new_plan_paths: tuple[str, ...]
    superseded_path: str
    rewritten_dependents: tuple[str, ...]
    transferred_fields: dict[str, Any]
    touched_paths: tuple[str, ...]


def _latest_round_text(review_text: str) -> str:
    """Return the newest `## Round <n>` section, or the entire text if unrounded."""
    matches = list(_ROUND_HEADING_RE.finditer(review_text or ""))
    if not matches:
        return review_text or ""
    return review_text[matches[-1].start() :]


def _extract_h3_section(text: str, heading_re: re.Pattern[str]) -> str:
    """Return the body of the last matching `### ...` subsection up to the next `### `."""
    matches = list(heading_re.finditer(text))
    if not matches:
        return ""
    start = matches[-1].end()
    next_h3 = _H3_HEADING_RE.search(text, start)
    end = next_h3.start() if next_h3 else len(text)
    return text[start:end].strip()


def _extract_child_boundaries(section_text: str) -> tuple[str, ...]:
    """Extract child boundary bullet lines under `Child-Plans:` / `Child-Boundaries:`."""
    lines = section_text.splitlines()
    collecting = False
    boundaries: list[str] = []
    for line in lines:
        m_hdr = _CHILD_PLANS_HEADER_RE.match(line)
        if m_hdr:
            collecting = True
            inline = m_hdr.group(1).strip()
            if inline:
                boundaries.append(inline)
            continue
        if not collecting:
            continue
        stripped = line.strip()
        if not stripped:
            if boundaries:
                break
            continue
        # Stop if a new top-level bullet key starts (e.g. `- Checked:` or `- Result:`)
        if re.match(r"^-\s+[A-Z][A-Za-z0-9 -]*\s*:", line):
            break
        if re.match(r"^(?:\s*[-*]|\s*\d+[.)])\s+", line):
            cleaned = re.sub(r"^(?:\s*[-*]|\s*\d+[.)])\s+", "", line).strip()
            if cleaned:
                boundaries.append(cleaned)
        else:
            break
    return tuple(boundaries)


def extract_r6_split_recommendation(review_text: str) -> SplitRecommendation:
    """Detect whether the current review round recommends splitting the plan into a Set.

    Inspects the newest `## Round <n>` section's `### Step R6` and `### Findings`
    subsections. Explicit markers (`- Split-Recommended: yes|no` or `AW-SPLIT: yes|no|<set>`)
    take precedence over prose heuristics.
    """
    if not review_text or not review_text.strip():
        return SplitRecommendation(recommended=False)

    round_text = _latest_round_text(review_text)
    r6_section = _extract_h3_section(round_text, _STEP_R6_HEADING_RE)
    findings_section = _extract_h3_section(round_text, _FINDINGS_HEADING_RE)

    proposed_set_id: str | None = None
    m_set = _PROPOSED_SET_RE.search(r6_section) if r6_section else None
    if m_set:
        proposed_set_id = m_set.group(1).strip()

    orchestrator_scope: str | None = None
    m_orch = _ORCHESTRATOR_SCOPE_RE.search(r6_section) if r6_section else None
    if m_orch:
        orchestrator_scope = m_orch.group(1).strip()

    child_boundaries = _extract_child_boundaries(r6_section) if r6_section else ()

    # Priority 1 & 2: Explicit Split-Recommended or AW-SPLIT marker in Step R6.
    if r6_section:
        m_flag = _SPLIT_RECOMMENDED_RE.search(r6_section)
        if m_flag:
            val = m_flag.group(1).strip().lower()
            if val == "no":
                return SplitRecommendation(recommended=False, raw_section=r6_section)
            return SplitRecommendation(
                recommended=True,
                proposed_set_id=proposed_set_id,
                orchestrator_scope=orchestrator_scope,
                child_boundaries=child_boundaries,
                raw_section=r6_section,
            )

        m_aw = _AW_SPLIT_MARKER_RE.search(r6_section)
        if m_aw:
            tok = m_aw.group(1).strip().lower()
            if tok == "no":
                return SplitRecommendation(recommended=False, raw_section=r6_section)
            if tok != "yes" and not proposed_set_id:
                proposed_set_id = tok
            return SplitRecommendation(
                recommended=True,
                proposed_set_id=proposed_set_id,
                orchestrator_scope=orchestrator_scope,
                child_boundaries=child_boundaries,
                raw_section=r6_section,
            )

    # Priority 3: Fallback when Step R6 provides a proposed breakdown without negating it,
    # or when Findings records an explicit R6 split finding.
    r6_negated = bool(r6_section and _NO_SPLIT_PROSE_RE.search(r6_section))
    if not r6_negated:
        if r6_section and proposed_set_id:
            return SplitRecommendation(
                recommended=True,
                proposed_set_id=proposed_set_id,
                orchestrator_scope=orchestrator_scope,
                child_boundaries=child_boundaries,
                raw_section=r6_section,
            )
        if findings_section:
            for row in findings_section.splitlines():
                if not row.strip().startswith("|"):
                    continue
                if re.search(r"\bR6\b", row) and re.search(r"\bsplit\b", row, re.I):
                    return SplitRecommendation(
                        recommended=True,
                        proposed_set_id=proposed_set_id,
                        orchestrator_scope=orchestrator_scope,
                        child_boundaries=child_boundaries,
                        raw_section=r6_section or findings_section,
                    )

    return SplitRecommendation(recommended=False, raw_section=r6_section)


def _latest_round_info(review_text: str) -> tuple[int | None, str]:
    """Return ``(round_number_or_None, text)`` for the newest ``## Round <n>`` section."""
    matches = list(_STRICT_ROUND_HEADING_RE.finditer(review_text or ""))
    if not matches:
        return None, review_text or ""
    last = matches[-1]
    return int(last.group(1)), (review_text or "")[last.start() :]


def _has_corresponding_split_finding(
    round_text: str, proposed_set_id: str | None
) -> bool:
    """Return True iff the current round has a ``REPLAN`` finding tied to decomposition/split."""
    from agent_workflows import review_findings as _review_findings

    doc = _review_findings.parse_review_text(round_text)
    if not doc.rounds:
        return False
    findings = doc.rounds[-1].findings
    if not findings:
        return False
    set_re = (
        re.compile(rf"\b{re.escape(proposed_set_id)}\b", re.IGNORECASE)
        if proposed_set_id
        else None
    )
    for finding in findings:
        if finding.decision != "replan":
            continue
        area = (finding.area or "").strip()
        summary = f"{finding.finding or ''} {finding.resolution or ''}"
        if (
            area
            and _SPLIT_FINDING_AREA_RE.search(area)
            and not _SPLIT_FINDING_SPEC_REF_RE.search(area)
        ):
            if not _SPLIT_FINDING_NEGATED_RE.search(finding.finding or ""):
                return True
        if _SPLIT_FINDING_NEGATED_RE.search(finding.finding or ""):
            continue
        if _SPLIT_FINDING_ACTION_RE.search(summary):
            return True
        if set_re is not None and set_re.search(summary):
            return True
    return False


def authorize_post_review_split(
    review_text: str,
    *,
    gate_event: Mapping[str, Any] | None = None,
) -> SplitAuthorization:
    """Strictly authorize automatic post-review replacement for the current round.

    Unlike :func:`extract_r6_split_recommendation`, which preserves historical parsing
    (including shorthand markers and legacy Findings fallbacks), this gate authorizes
    automated replacement ONLY when all of the following hold for the current round:
    1. Exactly one ``### Step R6`` section exists and starts with ``- Checked:``.
    2. Exactly one standalone ``- Split-Recommended: yes|no`` line appears inside it.
    3. When ``yes``, ``Proposed-Set``, ``Orchestrator-Scope``, and at least one
       ``Child-Plans`` boundary are present and valid.
    4. A current-round ``REPLAN`` finding substantively corresponds to the split.
    5. The recorded gate review event matches the current round and records verdict
       ``REJECT - NEEDS REPLAN`` with readiness ``no-go``.
    """
    if not review_text or not review_text.strip():
        return SplitAuthorization(
            authorized=False,
            code=AUTH_NO_R6,
            reason="refused automatic split: review text is empty; no Step R6 section found",
        )

    round_num, round_text = _latest_round_info(review_text)
    r6_matches = list(_STEP_R6_HEADING_RE.finditer(round_text))
    if not r6_matches:
        return SplitAuthorization(
            authorized=False,
            code=AUTH_NO_R6,
            reason=(
                "refused automatic split: current round has no '### Step R6' section; "
                "prose or Findings text alone cannot authorize replacement"
            ),
        )
    if len(r6_matches) > 1:
        return SplitAuthorization(
            authorized=False,
            code=AUTH_DECISION_CONFLICT,
            reason=(
                f"refused automatic split: current round contains {len(r6_matches)} "
                "'### Step R6' sections; decision is ambiguous"
            ),
        )

    start = r6_matches[0].end()
    next_heading = _H2_OR_H3_HEADING_RE.search(round_text, start)
    end = next_heading.start() if next_heading else len(round_text)
    r6_body = round_text[start:end].strip()

    non_blank = [line.strip() for line in r6_body.splitlines() if line.strip()]
    if not non_blank or not non_blank[0].startswith("- Checked:"):
        return SplitAuthorization(
            authorized=False,
            code=AUTH_MISSING_CHECKED,
            reason="refused automatic split: '### Step R6' must start with '- Checked:'",
        )

    decision_matches = list(_SPLIT_DECISION_LINE_RE.finditer(r6_body))
    if not decision_matches:
        return SplitAuthorization(
            authorized=False,
            code=AUTH_DECISION_MISSING,
            reason=(
                "refused automatic split: '### Step R6' lacks a standalone "
                "'- Split-Recommended: yes|no' line"
            ),
        )
    if len(decision_matches) > 1:
        return SplitAuthorization(
            authorized=False,
            code=AUTH_DECISION_CONFLICT,
            reason=(
                f"refused automatic split: '### Step R6' contains {len(decision_matches)} "
                "'Split-Recommended:' lines; exactly one is required"
            ),
        )

    raw_val = decision_matches[0].group(1).strip()
    norm_val = raw_val.lower()
    if norm_val not in ("yes", "no"):
        return SplitAuthorization(
            authorized=False,
            code=AUTH_DECISION_CONFLICT,
            reason=(
                f"refused automatic split: invalid Split-Recommended value {raw_val!r}; "
                "expected exactly 'yes' or 'no'"
            ),
        )

    if norm_val == "no":
        return SplitAuthorization(
            authorized=False,
            code=AUTH_DECLINED,
            reason="no split authorized: Step R6 recorded '- Split-Recommended: no'",
            recommendation=SplitRecommendation(recommended=False, raw_section=r6_body),
        )

    m_set = _PROPOSED_SET_RE.search(r6_body)
    proposed_set_id = m_set.group(1).strip() if m_set else None
    m_orch = _ORCHESTRATOR_SCOPE_RE.search(r6_body)
    orchestrator_scope = m_orch.group(1).strip() if m_orch else None
    child_boundaries = _extract_child_boundaries(r6_body)

    missing_parts: list[str] = []
    if (
        not proposed_set_id
        or not _SET_ID_GRAMMAR_RE.match(proposed_set_id)
        or "--" in proposed_set_id
        or proposed_set_id.endswith("-")
    ):
        missing_parts.append("valid lowercase letter-first Proposed-Set (<= 24 chars)")
    if not orchestrator_scope:
        missing_parts.append("Orchestrator-Scope")
    if not child_boundaries:
        missing_parts.append("at least one Child-Plans boundary")
    if missing_parts:
        return SplitAuthorization(
            authorized=False,
            code=AUTH_INCOMPLETE_BREAKDOWN,
            reason=(
                "refused automatic split: Step R6 breakdown is incomplete (missing "
                + ", ".join(missing_parts)
                + ")"
            ),
        )

    rec = SplitRecommendation(
        recommended=True,
        proposed_set_id=proposed_set_id,
        orchestrator_scope=orchestrator_scope,
        child_boundaries=child_boundaries,
        raw_section=r6_body,
    )

    if not _has_corresponding_split_finding(round_text, proposed_set_id):
        return SplitAuthorization(
            authorized=False,
            code=AUTH_NO_SPLIT_FINDING,
            reason=(
                "refused automatic split: current round has no REPLAN finding "
                "corresponding to the R6 split recommendation"
            ),
            recommendation=rec,
        )

    if not isinstance(gate_event, Mapping):
        return SplitAuthorization(
            authorized=False,
            code=AUTH_VERDICT_MISMATCH,
            reason="refused automatic split: no recorded gate review event matches this round",
            recommendation=rec,
        )
    ev_kind = str(gate_event.get("review_kind") or "").strip().lower()
    ev_verdict = str(gate_event.get("verdict") or "").strip().upper()
    ev_readiness = str(gate_event.get("readiness") or "").strip().lower()
    ev_round = gate_event.get("round")
    if (
        ev_kind != "gate"
        or ev_verdict != "REJECT - NEEDS REPLAN"
        or ev_readiness != "no-go"
    ):
        return SplitAuthorization(
            authorized=False,
            code=AUTH_VERDICT_MISMATCH,
            reason=(
                "refused automatic split: recorded gate review event must be "
                f"kind='gate', verdict='REJECT - NEEDS REPLAN', readiness='no-go' "
                f"(got kind={ev_kind!r}, verdict={ev_verdict!r}, readiness={ev_readiness!r})"
            ),
            recommendation=rec,
        )
    if round_num is not None and ev_round != round_num:
        return SplitAuthorization(
            authorized=False,
            code=AUTH_VERDICT_MISMATCH,
            reason=(
                f"refused automatic split: review file latest round ({round_num}) does not "
                f"match recorded gate review event round ({ev_round!r})"
            ),
            recommendation=rec,
        )
    if round_num is None and ev_round is not None:
        return SplitAuthorization(
            authorized=False,
            code=AUTH_VERDICT_MISMATCH,
            reason=(
                f"refused automatic split: review file has no '## Round <n>' heading "
                f"matching recorded gate review event round ({ev_round!r})"
            ),
            recommendation=rec,
        )

    return SplitAuthorization(
        authorized=True,
        code=None,
        reason="authorized",
        recommendation=rec,
    )


def extract_split_set_from_reply(reply_text: str) -> str | None:
    """Extract `AW-SPLIT-SET: <set-id>` from a split-authoring agent's reply."""
    if not reply_text:
        return None
    matches = list(_AW_SPLIT_SET_REPLY_RE.finditer(reply_text))
    if not matches:
        return None
    return matches[-1].group(1).strip()


def check_split_eligibility(
    pre_review_status: str | None,
    plan_state: Any,
    *,
    initial_status: str | None = None,
) -> SplitEligibility:
    """Determine whether a plan may be split automatically after an R6 `no-go` review.

    Refuses when:
    - `initial_status` (captured prior to any runner demotion to `to-review`) is `approved`;
    - `pre_review_status` (the pre-Prompt-1 metadata status) is `approved`;
    - `plan_state` has status `approved` when `pre_review_status` is absent; or
    - `plan_state` carries a non-empty `split_from` metadata field (spec Section 10 item 7).
    """
    init_norm = (initial_status or "").strip().lower()
    pre_norm = (pre_review_status or "").strip().lower()
    state_status = (
        str(getattr(plan_state, "status", "") or "").strip().lower()
        if plan_state is not None and not isinstance(plan_state, Mapping)
        else str((plan_state or {}).get("status") or "").strip().lower()
    )

    if (
        init_norm == "approved"
        or pre_norm == "approved"
        or (not pre_norm and state_status == "approved")
    ):
        return SplitEligibility(
            eligible=False,
            code=REFUSAL_APPROVED,
            reason=(
                "refused automatic split: plan status before review started was 'approved' "
                "(spec 34var-nim29 Section 10 item 1)"
            ),
        )

    fields: Mapping[str, Any]
    if plan_state is None:
        fields = {}
    elif isinstance(plan_state, Mapping):
        raw_f = plan_state.get("fields")
        fields = raw_f if isinstance(raw_f, Mapping) else plan_state
    else:
        raw_f = getattr(plan_state, "fields", None)
        fields = raw_f if isinstance(raw_f, Mapping) else {}

    split_from = str(fields.get("split_from") or "").strip()
    if split_from:
        return SplitEligibility(
            eligible=False,
            code=REFUSAL_ALREADY_SPLIT,
            reason=(
                f"refused automatic split: plan already carries split_from={split_from!r} "
                "(spec 34var-nim29 Section 10 item 7)"
            ),
        )

    return SplitEligibility(eligible=True, code=None, reason="eligible")


def _meta_context(repo_root: Path) -> Any:
    """Resolve `artifact_meta` context consistently with `status_set`."""
    return _status_set._meta_context_for_repo(repo_root)


def _records_root(repo_root: Path, meta_ctx: Any) -> Path:
    return Path(meta_ctx.logical_roots["records"])


def _read_plan_state_fresh(
    repo_root: Path, path: Path, *, meta_ctx: Any
) -> tuple[str | None, Any | None]:
    """Read a plan's canonical id6 and `artifact_meta.State` from its log."""
    text = path.read_text(encoding="utf-8")
    id6 = _meta.read_mirror_id6(text)
    if not id6:
        parts = _naming.identity_parts(path.name)
        if parts and parts[3]:
            id6 = parts[3]
    if not id6:
        return None, None
    try:
        with _meta.ephemeral_if_uninitialized():
            st = _meta.read(id6, project_context=meta_ctx)
        return id6, st
    except Exception:
        return id6, None


def validate_split_set(
    repo_root: Path | str,
    new_set_id: str,
    new_plan_paths: Sequence[Path | str],
    *,
    original_set_id: str | None = None,
    original_text: str | None = None,
    original_id6: str | None = None,
    coverage_ask: bool = False,
    coverage_runner: Any = None,
    coverage_asker: Any = None,
    coverage_model: str | None = None,
    coverage_host: str | None = None,
    coverage_state: Mapping[str, Any] | None = None,
) -> SplitSetValidation:
    """Validate a newly authored split Set before any graph mutation occurs.

    Checks:
    1. `new_set_id` is a valid mnemonic setid (`<= 24` chars), distinct from
       `original_set_id`, and unused by any existing Set orchestrator or plan outside
       `new_plan_paths`.
    2. `new_plan_paths` contains existing files with unique valid id6s, all belonging to
       `new_set_id`, with exactly one Order-00 orchestrator and at least one Order-01+
       child plan.
    3. Every new plan has status `to-review`.
    4. Every new plan passes `ipd_lint.lint_file(..., checkpoint="author")` with zero errors.
    5. Every new plan passes `check_engine.evaluate_durable_carrier(...)` with zero errors.
    6. The Order-00 orchestrator passes `orchestrator_readiness.review_readiness(...)`.
    7. When `original_text` is provided and exactly one Order-00 orchestrator was
       identified, the orchestrator's `## Split coverage` table must map every original
       `E-*` leaf, deferred row, and live open question (including `v2` metadata-log
       questions resolved with `original_id6`) through `split_coverage.check_obligation_map`.
    """
    root = Path(repo_root).resolve()
    errors: list[str] = []

    if not isinstance(new_set_id, str) or not new_set_id.strip():
        return SplitSetValidation(valid=False, errors=("new set id must be non-empty",))

    # Refresh cache so newly authored files/logs are visible.
    _meta.drop_scan_freshness()
    meta_ctx = _meta_context(root)

    # 1. Validate set id syntax and length (<= 24 chars).
    set_err, _set_warn = _naming.validate_mnemonic_set_id(new_set_id, max_len=24)
    if set_err:
        errors.append(f"invalid new set id {new_set_id!r}: {set_err}")

    if (
        original_set_id
        and new_set_id.strip().lower() == original_set_id.strip().lower()
    ):
        errors.append(
            f"new set id {new_set_id!r} must be distinct from original set id {original_set_id!r}"
        )

    # Normalize candidate paths.
    resolved_paths: list[Path] = []
    seen_paths: set[Path] = set()
    for raw_p in new_plan_paths:
        p = Path(raw_p)
        abs_p = p.resolve() if p.is_absolute() else (root / p).resolve()
        if abs_p not in seen_paths:
            seen_paths.add(abs_p)
            resolved_paths.append(abs_p)

    if not resolved_paths:
        errors.append("split Set contains no plan files")
        return SplitSetValidation(valid=False, errors=tuple(errors))

    # Check whether `new_set_id` collides with any existing Set orchestrator/plan outside new_plan_paths.
    with _meta.ephemeral_if_uninitialized():
        existing_rows = _meta.query(record_type="ipd", project_context=meta_ctx).rows
    records_root = _records_root(root, meta_ctx)
    scan_repo = _meta._scan_repo_root(meta_ctx, records_root)

    # Read metadata states for the new plans first so we know their id6s.
    plan_entries: list[tuple[Path, str | None, Any | None]] = []
    new_id6_set: set[str] = set()
    for p in resolved_paths:
        if not p.is_file():
            errors.append(f"plan file does not exist: {p}")
            continue
        pid6, pst = _read_plan_state_fresh(root, p, meta_ctx=meta_ctx)
        if not pid6 or pst is None:
            errors.append(f"plan file has no valid metadata log: {p.name}")
            continue
        if pid6 in new_id6_set:
            errors.append(f"duplicate id6 {pid6!r} in split Set")
            continue
        new_id6_set.add(pid6)
        plan_entries.append((p, pid6, pst))

    for row in existing_rows:
        if row.id6 in new_id6_set:
            continue
        row_set = (row.set_id or "").strip().lower()
        if row_set != new_set_id.strip().lower():
            continue
        if row.path:
            with contextlib.suppress(Exception):
                row_abs = _meta.source_path(row.path, records_root, scan_repo).resolve()
                if row_abs in seen_paths:
                    continue
        row_order = getattr(row, "order_nn", None)
        if row_order is None:
            row_order = (getattr(row, "fields", None) or {}).get("order")
        if row_order == 0:
            errors.append(
                f"new set id {new_set_id!r} already has an existing orchestrator ({row.id6})"
            )
        else:
            errors.append(
                f"new set id {new_set_id!r} is already used by existing plan {row.id6}"
            )
        break

    # 2 & 3. Check Set membership, Order-00 orchestrator, Order-01+ children, and status.
    orchestrators: list[tuple[Path, str, Any]] = []
    children: list[tuple[Path, str, int, Any]] = []
    seen_orders: set[int] = set()

    for p, pid6, pst in plan_entries:
        assert pid6 is not None and pst is not None
        fields = getattr(pst, "fields", None) or {}
        st_set = str(getattr(pst, "set_id", None) or fields.get("set") or "").strip()
        if st_set != new_set_id:
            errors.append(
                f"plan {pid6} belongs to set {st_set!r}, expected {new_set_id!r}"
            )

        status_val = str(getattr(pst, "status", None) or "").strip().lower()
        if status_val != "to-review":
            errors.append(
                f"plan {pid6} has status {status_val!r}; expected 'to-review'"
            )

        raw_order = getattr(pst, "order_nn", None)
        if raw_order is None:
            raw_order = fields.get("order")
        try:
            order_val = int(raw_order)
        except (TypeError, ValueError):
            errors.append(f"plan {pid6} has invalid order {raw_order!r}")
            continue

        if order_val in seen_orders:
            errors.append(
                f"duplicate order {order_val:02d} in split Set {new_set_id!r}"
            )
        seen_orders.add(order_val)

        role = str(fields.get("plan_role") or "").strip().lower()
        if order_val == 0 or role == "orchestrator":
            if order_val != 0:
                errors.append(
                    f"orchestrator plan {pid6} must have order 0, got {order_val}"
                )
            if role and role != "orchestrator":
                errors.append(
                    f"order-00 plan {pid6} must have plan_role 'orchestrator', got {role!r}"
                )
            orchestrators.append((p, pid6, pst))
        else:
            if order_val < 1:
                errors.append(
                    f"child plan {pid6} must have order >= 1, got {order_val}"
                )
            children.append((p, pid6, order_val, pst))

    if len(orchestrators) != 1:
        errors.append(
            f"split Set {new_set_id!r} must have exactly 1 Order-00 orchestrator, found {len(orchestrators)}"
        )
    if not children:
        errors.append(
            f"split Set {new_set_id!r} must have at least 1 Order-01+ child plan, found 0"
        )

    # 4 & 5. Author lint + durable carrier check on every new plan.
    plan_texts_by_id6: dict[str, str] = {}
    for p, pid6, _pst in plan_entries:
        assert pid6 is not None
        lint_res = _ipd_lint.lint_file(p, checkpoint="author")
        lint_errors = [
            d
            for d in lint_res.diagnostics
            if getattr(d, "severity", "error") == "error"
        ]
        if lint_errors:
            detail = "; ".join(f"{d.code}: {d.message}" for d in lint_errors)
            errors.append(f"plan {pid6} failed author lint: {detail}")

        plan_text = p.read_text(encoding="utf-8")
        plan_texts_by_id6[pid6] = plan_text
        carrier_drifts = _check_engine.evaluate_durable_carrier(
            root, plan_path=p, plan_text=plan_text
        )
        carrier_errors = [
            d for d in carrier_drifts if getattr(d, "severity", "error") == "error"
        ]
        if carrier_errors:
            detail = "; ".join(f"{d.rule}: {d.detail}" for d in carrier_errors)
            errors.append(f"plan {pid6} failed durable carrier check: {detail}")

    # 6. Orchestrator readiness / coverage check (aw ipd coverage).
    orch_path: Path | None = None
    orch_id6: str | None = None
    if len(orchestrators) == 1:
        orch_path, orch_id6, _orch_st = orchestrators[0]
        rr = _orch_readiness.review_readiness(
            root,
            orch_path,
            ask=coverage_ask,
            runner=coverage_runner,
            asker=coverage_asker,
            model=coverage_model,
            host=coverage_host,
            state=coverage_state,
            suppress_commit=True,
        )
        if not rr.ready:
            for f in rr.findings:
                errors.append(
                    f"orchestrator {orch_id6} failed readiness/coverage ({f.code}): {f.detail}"
                )

    children_sorted = sorted(children, key=lambda x: (x[2], x[1]))
    child_paths = tuple(c[0] for c in children_sorted)
    child_id6s = tuple(c[1] for c in children_sorted)
    all_id6s = ((orch_id6,) if orch_id6 else ()) + child_id6s

    # 7. Obligation coverage map check against the original plan (when original_text is given).
    coverage_mapping: tuple[tuple[str, str, str, str], ...] = ()
    if original_text is not None and len(orchestrators) == 1 and orch_path is not None:
        orig_oqs = _open_questions.unified_open_questions(
            root, None, original_text, artifact_id=original_id6
        )
        obligations = _split_coverage.original_obligations(
            original_text, open_questions=orig_oqs
        )
        orch_text = (
            plan_texts_by_id6[orch_id6]
            if (orch_id6 and orch_id6 in plan_texts_by_id6)
            else orch_path.read_text(encoding="utf-8")
        )
        child_texts_by_id6 = {
            cid: (
                plan_texts_by_id6[cid]
                if cid in plan_texts_by_id6
                else cp.read_text(encoding="utf-8")
            )
            for cid, cp in zip(child_id6s, child_paths)
        }
        map_res = _split_coverage.check_obligation_map(
            original_id6 or "",
            obligations,
            orch_text,
            child_texts_by_id6,
        )
        coverage_mapping = map_res.mapping
        if not map_res.ok:
            for merr in map_res.errors:
                errors.append(f"split coverage: {merr}")

    return SplitSetValidation(
        valid=not errors,
        errors=tuple(errors),
        orchestrator_path=orch_path,
        orchestrator_id6=orch_id6,
        child_paths=child_paths,
        child_id6s=child_id6s,
        plan_id6s=all_id6s,
        coverage_mapping=coverage_mapping,
    )


def _rewrite_dep_token(token: str, old_norm: str, new_id6: str) -> tuple[str, bool]:
    """Rewrite a single dependency token if its target matches `old_norm`, preserving prefix."""
    stripped = token.strip()
    if not stripped:
        return token, False
    m = _DEP_TOKEN_RE.match(stripped)
    if not m:
        return stripped, False
    prefix = m.group("prefix") or ""
    tid = m.group("id")
    tid_norm = _core.normalize_artifact_id_lookup(tid) or tid.lower()
    if tid_norm != old_norm:
        return stripped, False
    return f"{prefix}{new_id6}", True


def rewrite_item_dependencies_value(
    raw_deps: Any, old_id6: str, new_id6: str
) -> tuple[Any, bool]:
    """Rewrite references to `old_id6` into `new_id6` inside `item_dependencies`.

    Handles both comma-separated string and parsed structured-list representations while
    preserving edge prefixes such as `executed:`, `exists:`, and `state:<type>:<status>:`.
    Returns `(new_value, changed)`.
    """
    if raw_deps is None:
        return raw_deps, False
    old_norm = _core.normalize_artifact_id_lookup(old_id6) or old_id6.strip().lower()

    if isinstance(raw_deps, str):
        stripped = raw_deps.strip()
        if not stripped or stripped.lower() in ("none", "unresolved"):
            return raw_deps, False
        parts = [p.strip() for p in stripped.split(",") if p.strip()]
        out_parts: list[str] = []
        seen: set[str] = set()
        changed = False
        for tok in parts:
            rewritten, hit = _rewrite_dep_token(tok, old_norm, new_id6)
            if hit:
                changed = True
            key = rewritten.lower()
            if key not in seen:
                seen.add(key)
                out_parts.append(rewritten)
        if not changed:
            return raw_deps, False
        return ", ".join(out_parts), True

    if isinstance(raw_deps, list):
        out_list: list[Any] = []
        seen_raw: set[str] = set()
        changed = False
        for entry in raw_deps:
            if isinstance(entry, dict):
                tid = str(entry.get("target_id6") or "").strip()
                tid_norm = _core.normalize_artifact_id_lookup(tid) or tid.lower()
                if tid_norm == old_norm:
                    changed = True
                    updated = dict(entry)
                    updated["target_id6"] = new_id6
                    old_raw = str(entry.get("raw") or "").strip()
                    rewritten_raw, hit_raw = _rewrite_dep_token(
                        old_raw, old_norm, new_id6
                    )
                    if hit_raw:
                        updated["raw"] = rewritten_raw
                    else:
                        cond = str(entry.get("condition") or "executed")
                        ttype = str(entry.get("target_type") or "plans")
                        req_st = entry.get("required_status")
                        if cond == "state" and req_st:
                            updated["raw"] = f"state:{ttype}:{req_st}:{new_id6}"
                        else:
                            updated["raw"] = f"{cond}:{new_id6}"
                    dedup_key = str(updated.get("raw") or "").lower()
                    if dedup_key not in seen_raw:
                        seen_raw.add(dedup_key)
                        out_list.append(updated)
                else:
                    dedup_key = str(entry.get("raw") or tid).lower()
                    if dedup_key not in seen_raw:
                        seen_raw.add(dedup_key)
                        out_list.append(dict(entry))
            elif isinstance(entry, str):
                rewritten, hit = _rewrite_dep_token(entry, old_norm, new_id6)
                if hit:
                    changed = True
                dedup_key = rewritten.lower()
                if dedup_key not in seen_raw:
                    seen_raw.add(dedup_key)
                    out_list.append(rewritten)
            else:
                out_list.append(entry)
        if not changed:
            return raw_deps, False
        return out_list, True

    return raw_deps, False


def _edge_signature(edge: Mapping[str, Any]) -> tuple[str, str, str, str]:
    cond = str(edge.get("condition") or "").strip().lower()
    ttype = str(edge.get("target_type") or "").strip().lower()
    ttype = _meta._LEGACY_PLURAL_TO_TYPE.get(ttype, ttype)
    req_st = str(edge.get("required_status") or "").strip().lower()
    tid = str(edge.get("target_id6") or "").strip().lower()
    tid_norm = _core.normalize_artifact_id_lookup(tid) or tid
    return (cond, ttype, req_st, tid_norm)


def _normalize_actor(
    actor: str | Mapping[str, Any] | None,
) -> tuple[str, dict[str, Any]]:
    """Return `(actor_str, actor_dict)` accepted by both `status_set` and `artifact_meta`."""
    if isinstance(actor, Mapping):
        actor_dict = dict(actor)
        actor_str = (
            str(actor_dict.get("tool") or actor_dict.get("model") or "").strip()
            or "review-split"
        )
        actor_str = (
            actor_str.replace("(", "").replace(")", "").strip() or "review-split"
        )
        if "tool" not in actor_dict:
            actor_dict["tool"] = "review-split"
        return actor_str, actor_dict
    actor_str = (str(actor).strip() if actor else "") or "review-split"
    actor_str = actor_str.replace("(", "").replace(")", "").strip() or "review-split"
    return actor_str, _status_set._build_event_actor(
        actor_str, default_tool="review-split"
    )


def _rel_posix(repo_root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _unstage_paths_if_git(repo_root: Path, paths: Sequence[Path]) -> None:
    """Best-effort unstage of exact touched paths inside a git repo after rollback."""
    if not (repo_root / ".git").exists():
        return
    rels: list[str] = []
    root_res = repo_root.resolve()
    for p in paths:
        try:
            rels.append(p.resolve().relative_to(root_res).as_posix())
        except ValueError:
            continue
    if not rels:
        return
    with contextlib.suppress(Exception):
        subprocess.run(
            ["git", "reset", "HEAD", "--", *sorted(set(rels))],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
        )


def rollback_split_artifacts(
    repo_root: Path | str,
    *,
    new_plan_paths: Sequence[Path | str] = (),
    new_meta_logs: Sequence[Path | str] = (),
    snapshots: Mapping[Path, bytes] | None = None,
    original_plan_path: Path | None = None,
    original_plan_bytes: bytes | None = None,
    superseded_plan_path: Path | None = None,
) -> None:
    """Restore snapshotted logs/original plan, delete split artifacts, and drop meta cache."""
    root = Path(repo_root).resolve()
    touched_for_unstage: list[Path] = []

    # 1. Restore every snapshotted metadata log.
    for log_p, raw_bytes in (snapshots or {}).items():
        p = Path(log_p)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw_bytes)
        touched_for_unstage.append(p)

    # 2. Restore original plan file if snapshotted.
    if original_plan_path is not None and original_plan_bytes is not None:
        orig_p = Path(original_plan_path)
        orig_p.parent.mkdir(parents=True, exist_ok=True)
        orig_p.write_bytes(original_plan_bytes)
        touched_for_unstage.append(orig_p)

    # 3. Remove any partial superseded copy of the original plan.
    if superseded_plan_path is not None:
        sup_p = Path(superseded_plan_path)
        if (
            original_plan_path is None
            or sup_p.resolve() != Path(original_plan_path).resolve()
        ):
            if sup_p.exists():
                with contextlib.suppress(OSError):
                    sup_p.unlink()
            touched_for_unstage.append(sup_p)

    # 4. Delete all newly created plan files and metadata logs.
    for raw_p in new_plan_paths:
        p = Path(raw_p)
        abs_p = p if p.is_absolute() else (root / p)
        if abs_p.exists():
            with contextlib.suppress(OSError):
                abs_p.unlink()
        touched_for_unstage.append(abs_p)

    for raw_log in new_meta_logs:
        lp = Path(raw_log)
        abs_lp = lp if lp.is_absolute() else (root / lp)
        if abs_lp.exists():
            with contextlib.suppress(OSError):
                abs_lp.unlink()
        touched_for_unstage.append(abs_lp)

    # 5. Unstage only the exact paths touched by this aborted split if inside git.
    _unstage_paths_if_git(root, touched_for_unstage)

    # 6. Drop SQLite scan freshness cache so callers immediately see restored state.
    _meta.drop_scan_freshness()


def apply_split_graph_and_retire(
    repo_root: Path | str,
    original_id6: str,
    new_set_id: str,
    new_plan_paths: Sequence[Path | str],
    orchestrator_id6: str,
    *,
    actor: str | Mapping[str, Any] = "review-split",
    retire_fn: Any = None,
    policy_override: Any = None,
    coverage_evidence: _split_coverage.SplitCoverageEvidence | None = None,
) -> SplitApplyResult:
    """Atomically transfer provenance/gates/dependencies to the new Set and retire the original.

    Requires current `covered` `coverage_evidence` bound to `original_id6` and the current
    `original_plan_bytes` before Step A; raises `ValueError` (triggering full rollback) if
    evidence is missing, non-covered, bound to another id6, or stale. Also verifies before
    Step A that every new child in `child_id6s` carries every non-self prerequisite edge of
    the original plan with an exact `_edge_signature` match. In Step A, bundles a durable
    `note` event recording the split coverage judgment onto the new orchestrator's metadata
    log in the same atomic `_meta.append` call as its `set` event.
    Snapshots every affected `.aw/records/meta/*.jsonl` log (including the original Set's
    orchestrator log and every affected dependent plan's log) and the original plan file
    before any mutation. On any exception during coverage verification, prerequisite
    verification, graph transfer, or retirement, restores every snapshot, deletes all newly
    created plan files, new meta logs, and any partial `superseded/` copy, and calls
    `artifact_meta.drop_scan_freshness()`.
    """
    root = Path(repo_root).resolve()
    meta_ctx = _meta_context(root)
    records_root = _records_root(root, meta_ctx)
    scan_repo = _meta._scan_repo_root(meta_ctx, records_root)
    meta_dir = records_root / "meta"

    actor_str, actor_dict = _normalize_actor(actor)
    orig_norm = (
        _core.normalize_artifact_id_lookup(original_id6) or original_id6.strip().lower()
    )

    # Resolve new plan paths and read their id6s + logs upfront so rollback always knows them.
    resolved_new_paths: list[Path] = []
    new_id6s: list[str] = []
    new_meta_logs: list[Path] = []
    child_id6s: list[str] = []
    new_states_by_id6: dict[str, Any] = {}

    _meta.drop_scan_freshness()
    for raw_p in new_plan_paths:
        p = Path(raw_p)
        abs_p = p.resolve() if p.is_absolute() else (root / p).resolve()
        resolved_new_paths.append(abs_p)
        if abs_p.is_file():
            pid6, pst = _read_plan_state_fresh(root, abs_p, meta_ctx=meta_ctx)
            if pid6:
                new_id6s.append(pid6)
                new_meta_logs.append(meta_dir / f"{pid6}.jsonl")
                if pst is not None:
                    new_states_by_id6[pid6] = pst
                    if pid6 != orchestrator_id6:
                        child_id6s.append(pid6)

    # Snapshot original plan file & log, original Set orchestrator log, and affected dependent logs.
    snapshots: dict[Path, bytes] = {}
    original_plan_path: Path | None = None
    original_plan_bytes: bytes | None = None
    superseded_plan_path: Path | None = None

    orig_log_path = meta_dir / f"{original_id6}.jsonl"
    if orig_log_path.is_file():
        snapshots[orig_log_path] = orig_log_path.read_bytes()

    try:
        with _meta.ephemeral_if_uninitialized():
            orig_state = _meta.read(original_id6, project_context=meta_ctx)
        if not orig_state.path:
            raise ValueError(f"original plan {original_id6!r} has no recorded path")
        original_plan_path = _meta.source_path(
            orig_state.path, records_root, scan_repo
        ).resolve()
        if not original_plan_path.is_file():
            raise FileNotFoundError(
                f"original plan file not found: {original_plan_path}"
            )
        original_plan_bytes = original_plan_path.read_bytes()
        superseded_plan_path = (
            records_root / "plans" / "superseded" / original_plan_path.name
        )

        # Require current `covered` semantic coverage evidence before any graph mutation.
        if coverage_evidence is None:
            raise ValueError(
                "split coverage not established: coverage evidence is required"
            )
        permitted, perm_reason = coverage_evidence.permits_retirement(
            original_plan_bytes.decode("utf-8"),
            expected_original_id6=original_id6,
        )
        if not permitted:
            raise ValueError(f"split coverage not established: {perm_reason}")

        # Snapshot original Set's orchestrator log (status_set updates it when retiring a child).
        orig_set_id = str(
            getattr(orig_state, "set_id", None)
            or (getattr(orig_state, "fields", None) or {}).get("set")
            or ""
        ).strip()
        orig_orch_log_path: Path | None = None
        with _meta.ephemeral_if_uninitialized():
            all_plan_rows = _meta.query(
                record_type="ipd", project_context=meta_ctx
            ).rows

        if orig_set_id:
            for row in all_plan_rows:
                row_ord = getattr(row, "order_nn", None)
                if row_ord is None:
                    row_ord = (getattr(row, "fields", None) or {}).get("order")
                if (
                    row.id6 != original_id6
                    and (row.set_id or "").strip() == orig_set_id
                    and row_ord == 0
                ):
                    cand_log = meta_dir / f"{row.id6}.jsonl"
                    if cand_log.is_file():
                        orig_orch_log_path = cand_log
                        snapshots[cand_log] = cand_log.read_bytes()
                    break

        # Identify all non-terminal dependent plans referencing original_id6 and snapshot their logs.
        terminal_statuses = {s.strip().lower() for s in _plans.TERMINAL}
        new_id6_set = set(new_id6s) | {orchestrator_id6}
        dependents_to_rewrite: list[tuple[str, Any, Path]] = []

        for row in all_plan_rows:
            if row.id6 == original_id6 or row.id6 in new_id6_set:
                continue
            row_status = str(row.status or "").strip().lower()
            if row_status in terminal_statuses:
                continue
            row_path_str = str(row.path or "")
            if any(
                seg in f"/{row_path_str.strip('/')}/"
                for seg in ("/executed/", "/superseded/", "/not-executed/")
            ):
                continue
            dep_log = meta_dir / f"{row.id6}.jsonl"
            if not dep_log.is_file():
                continue
            with _meta.ephemeral_if_uninitialized():
                dep_state = _meta.read(row.id6, project_context=meta_ctx)
            raw_deps = (getattr(dep_state, "fields", None) or {}).get(
                "item_dependencies"
            )
            new_deps, changed = rewrite_item_dependencies_value(
                raw_deps, original_id6, orchestrator_id6
            )
            if changed:
                snapshots[dep_log] = dep_log.read_bytes()
                dependents_to_rewrite.append((row.id6, new_deps, dep_log))

        # Verify all new plans exist and orchestrator_id6 is among them.
        if orchestrator_id6 not in new_states_by_id6:
            raise ValueError(
                f"new orchestrator {orchestrator_id6!r} is missing from new_plan_paths"
            )
        if not child_id6s:
            raise ValueError(
                f"split Set {new_set_id!r} has no child plans to carry work"
            )

        # Verify every new child carries every original prerequisite edge exactly.
        orig_fields = getattr(orig_state, "fields", None) or {}
        orig_dep_decl, orig_dep_edges = _meta.parse_item_dependencies_field(
            orig_fields.get("item_dependencies")
        )
        if orig_dep_decl == "listed" and orig_dep_edges:
            required_edges = [
                (oe, _edge_signature(oe))
                for oe in orig_dep_edges
                if _edge_signature(oe)[3] != orig_norm
            ]
            if required_edges:
                missing_prereqs: list[str] = []
                for cid in child_id6s:
                    cst = new_states_by_id6.get(cid)
                    cfields = getattr(cst, "fields", None) or {}
                    cdecl, cedges = _meta.parse_item_dependencies_field(
                        cfields.get("item_dependencies")
                    )
                    child_sigs = (
                        {_edge_signature(ce) for ce in cedges}
                        if cdecl == "listed"
                        else set()
                    )
                    for oe, sig in required_edges:
                        if sig not in child_sigs:
                            raw_edge = str(oe.get("raw") or sig[3])
                            missing_prereqs.append(f"{cid}: {raw_edge}")
                if missing_prereqs:
                    raise ValueError(
                        "original prerequisite(s) not carried onto every new child plan: "
                        + ", ".join(missing_prereqs)
                    )

        # Collect transferable provenance and release-gate fields from original.
        transferred_fields: dict[str, Any] = {}
        for fld in TRANSFER_FIELDS:
            val = orig_fields.get(fld)
            if val is not None and str(val).strip() not in ("", "-"):
                transferred_fields[fld] = val

        # Step A: Copy provenance/release gates and set `split_from` on every new Set plan.
        # Bundle the durable coverage note on the new orchestrator in the same atomic append.
        for nid in new_id6s:
            set_payload: dict[str, Any] = {"split_from": original_id6}
            set_payload.update(transferred_fields)
            events_to_append: list[dict[str, Any]] = [
                {"op": "set", "fields": set_payload}
            ]
            if nid == orchestrator_id6:
                events_to_append.append(
                    {
                        "op": "note",
                        "message": (
                            f"split coverage of {original_id6}: covered by "
                            f"{coverage_evidence.host or 'unknown'} judge; "
                            f"obligation map in ## Split coverage; "
                            f"original digest {coverage_evidence.original_digest[:12]}"
                        ),
                    }
                )
            res = _meta.append(
                nid,
                events_to_append,
                project_context=meta_ctx,
                actor=actor_dict,
                message=f"split from {original_id6} into Set {new_set_id}",
            )
            if not res.get("committed"):
                raise RuntimeError(
                    f"failed to set split metadata on {nid}: {res.get('error')}"
                )

        # Step B: Unset transferred provenance/release gates from the original plan so
        # `_carrier_is_executed` closes release gates and backlog items through the new Set.
        if transferred_fields:
            unset_res = _meta.append(
                original_id6,
                [{"op": "unset", "fields": sorted(transferred_fields.keys())}],
                project_context=meta_ctx,
                actor=actor_dict,
                message=f"transfer provenance and release gates to Set {new_set_id}",
            )
            if not unset_res.get("committed"):
                raise RuntimeError(
                    f"failed to unset transferred fields on {original_id6}: "
                    f"{unset_res.get('error')}"
                )

        # Step C: Rewrite dependent non-terminal plans' `item_dependencies` to new orchestrator.
        rewritten_dependents: list[str] = []
        for dep_id6, new_deps, _dep_log in dependents_to_rewrite:
            dep_res = _meta.append(
                dep_id6,
                [{"op": "set", "fields": {"item_dependencies": new_deps}}],
                project_context=meta_ctx,
                actor=actor_dict,
                message=(
                    f"rewrite dependency {original_id6} -> {orchestrator_id6} "
                    f"(split into Set {new_set_id})"
                ),
            )
            if not dep_res.get("committed"):
                raise RuntimeError(
                    f"failed to rewrite item_dependencies on {dep_id6}: "
                    f"{dep_res.get('error')}"
                )
            rewritten_dependents.append(dep_id6)

        # Step D: Retire the original via `aw ipd set superseded <id6> -m "split into Set <new>"`.
        # Gate through lifecycle_policy BEFORE both `retire_fn` and `_status_set.run_set_command`
        # under registered site `"review_split.retire_original"` (spec 96neb-muh63 Section 5.5).
        from agent_workflows import config as _config
        from agent_workflows import lifecycle_policy as _lifecycle_policy

        _lifecycle_policy.assert_registered_site("review_split.retire_original")
        orig_status = (
            str(getattr(orig_state, "status", None) or "to-review").strip().lower()
            or "to-review"
        )
        retire_verdict = _lifecycle_policy.evaluate_transition(
            "ipd",
            orig_status,
            "superseded",
            _lifecycle_policy.ConditionState(is_automated=True),
            lambda: _config.read_lifecycle_automation_policy(root),
            policy_override,
            actor=actor_str,
        )
        if not retire_verdict.permitted:
            raise RuntimeError(
                f"aw ipd set superseded {original_id6} refused by lifecycle policy "
                f"({retire_verdict.closure_kind}): {retire_verdict.reason}"
            )

        _meta.drop_scan_freshness()
        retire_message = f"split into Set {new_set_id}"
        if retire_fn is not None:
            retire_rc = retire_fn(root, original_id6, retire_message, actor_str)
        else:
            retire_args = argparse.Namespace(
                message=retire_message,
                actor=actor_str,
                yes=True,
                no_commit=True,
                dry_run=False,
                agent=False,
                json=False,
                quiet=True,
                _verb_label="aw ipd set",
                policy_allow=list(retire_verdict.effective_overrides) or None,
                policy_deny=(
                    list(policy_override.deny)
                    if policy_override is not None
                    and getattr(policy_override, "deny", None)
                    else None
                ),
            )
            retire_rc = _status_set.run_set_command(
                ["superseded", original_id6],
                scoped_type="plans",
                repo_root=root,
                args=retire_args,
            )
        if retire_rc != 0:
            raise RuntimeError(
                f"aw ipd set superseded {original_id6} failed with exit code {retire_rc}"
            )

        if not superseded_plan_path.is_file():
            raise RuntimeError(
                f"expected retired plan at {superseded_plan_path}, but file is missing"
            )

        _meta.drop_scan_freshness()

        # Collect all touched repo-relative paths for review-lane write-scope allowlisting.
        touched: list[str] = []

        def _add_touched(p: Path | None) -> None:
            if p is None:
                return
            rel = _rel_posix(root, p)
            if rel not in touched:
                touched.append(rel)

        _add_touched(original_plan_path)
        _add_touched(superseded_plan_path)
        _add_touched(orig_log_path)
        if orig_orch_log_path is not None and orig_orch_log_path.is_file():
            if orig_orch_log_path.read_bytes() != snapshots.get(orig_orch_log_path):
                _add_touched(orig_orch_log_path)
        for p in resolved_new_paths:
            _add_touched(p)
        for lp in new_meta_logs:
            _add_touched(lp)
        for _did, _nd, dep_log in dependents_to_rewrite:
            _add_touched(dep_log)

        return SplitApplyResult(
            original_id6=original_id6,
            new_set_id=new_set_id,
            orchestrator_id6=orchestrator_id6,
            child_id6s=tuple(child_id6s),
            new_plan_paths=tuple(_rel_posix(root, p) for p in resolved_new_paths),
            superseded_path=_rel_posix(root, superseded_plan_path),
            rewritten_dependents=tuple(rewritten_dependents),
            transferred_fields=transferred_fields,
            touched_paths=tuple(touched),
        )
    except Exception:
        rollback_split_artifacts(
            root,
            new_plan_paths=resolved_new_paths,
            new_meta_logs=new_meta_logs,
            snapshots=snapshots,
            original_plan_path=original_plan_path,
            original_plan_bytes=original_plan_bytes,
            superseded_plan_path=superseded_plan_path,
        )
        raise


def render_split_authoring_prompt(
    *,
    original_id6: str,
    original_rel: str,
    original_set_id: str | None,
    original_dependencies: str | None,
    recommendation: SplitRecommendation,
    lane_notice: str | None = None,
) -> str:
    """Render the agent prompt for authoring the replacement split Set in the review lane."""
    lines: list[str] = [
        f"Split over-large plan `{original_id6}` (`{original_rel}`) into a complete review-ready Plan Set.",
        "",
        "Check R6 recommended splitting this plan and Check S7 recorded `no-go`.",
        "Complete these steps in order:",
        "",
        "1. Choose a NEW valid mnemonic Set id (lowercase letters/digits/hyphens, <= 14 chars preferred, max 24 chars, distinct from any existing Set"
        + (f" and from `{original_set_id}`" if original_set_id else "")
        + ")."
        + (
            f" Suggested Set id from R6: `{recommendation.proposed_set_id}`."
            if recommendation.proposed_set_id
            else ""
        ),
        "2. Author the complete new Set using `aw ipd scaffold`: exactly ONE Order-00 orchestrator (`--order 0 --kind orchestrator`) and at least ONE Order-01+ child plan (`--order 1`, `2`, ...). Write every plan in full with zero `TODO` placeholders, real `scope_paths`, valid `E-*`/`V-*` bijection, concrete pasted-evidence `V-*` checks, and durable carriers for any deferred items or open questions.",
    ]
    if original_dependencies and original_dependencies.strip().lower() not in (
        "",
        "none",
    ):
        lines.append(
            f"3. Carry every one of the original plan's prerequisites (`{original_dependencies}`) "
            "exactly as written onto EVERY new child plan (the runner refuses the split if any "
            "child omits an edge or uses a different condition)."
        )
        next_num = 4
    else:
        next_num = 3
    lines.extend(
        [
            (
                f"{next_num}. Add a `## Split coverage` section to the new Order-00 orchestrator "
                "(placed after `## Cross-IPD validation` and before "
                "`## Deferred / out of scope (with reason)`) containing a markdown table with the "
                "header `| Original | Disposition | Carrier | Replacement item |` and one row for "
                "each original `E-*` item, deferred row (`deferred row N`), and open question with "
                "status `open` or `deferred`. Use only two dispositions: `covered` (Carrier is a "
                "new child id6 and Replacement item is one or more comma-separated `E-*` ids "
                "present in that child) or `deferred` (allowed only for an original deferred row "
                "or open question, keeping the original row's exact `Carrier` id6 set, or `-` when "
                "the original row carried only `Carrier-Declined` or `Carrier-Evidence`; never "
                "defer an `E-*` item and never re-home to a different carrier). Stop and report "
                "rather than drop, decline, or reduce scope for any obligation."
            ),
            f"{next_num + 1}. Set every new plan's status to `to-review` (`aw ipd set to-review <id6> --no-commit --yes`) and verify `aw ipd lint --phase author` passes with zero errors.",
            f"{next_num + 2}. Run `aw ipd coverage <orchestrator-id6>` on the new Order-00 orchestrator so its coverage verdict is recorded and passes.",
            f"{next_num + 3}. Do NOT modify `{original_id6}` (`{original_rel}`) or its metadata log at all (the runner refuses the split if either changes), do NOT retire `{original_id6}`, do NOT unset its provenance/release gates, and do NOT rewrite other plans' dependencies; the runner performs the graph transfer and retirement transactionally after validating the new Set.",
            f"{next_num + 4}. End your reply with `AW-SPLIT-SET: <new-set-id>` on its own last line.",
        ]
    )
    if recommendation.orchestrator_scope:
        lines.extend(
            ["", f"R6 Orchestrator scope: {recommendation.orchestrator_scope}"]
        )
    if recommendation.child_boundaries:
        lines.extend(["", "R6 Proposed child boundaries:"])
        for b in recommendation.child_boundaries:
            lines.append(f"- {b}")
    elif recommendation.raw_section:
        lines.extend(["", "R6 Review notes:", recommendation.raw_section])
    if lane_notice:
        lines.extend(["", lane_notice.strip()])
    return "\n".join(lines)
