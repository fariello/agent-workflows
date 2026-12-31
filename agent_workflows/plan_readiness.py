"""The SINGLE shared plan-readiness predicate the runners' auto-approve gate consumes.

Set fullauto, Order 01 (plan 62haf-ser76). This module exists for two reasons, and the second one is the
bug the plan was written to fix.

1. DE-DUPLICATION. ``is_plan_review_approved`` and its history helper lived TWICE, once in
   ``oc_runipd`` and once in ``agy_runipd``, and the copies had ALREADY drifted (the agy copies had
   lost their docstrings). Two copies of a safety gate is one copy too many: fixing only one would
   have left ``aw agy run --full-auto`` broken. Both drivers now import from here.

2. THE HISTORY SECTION IS BOUNDED AND NEWEST-FIRST, and the shipped reader honored neither.
   The old ``extract_last_history_entry`` did ``text[text.rfind("## Workflow history"):]`` with NO
   upper bound, so the slice ran to END OF FILE across every later section (measured: 15,654 chars
   over 13 headings on one real plan), and then returned the LAST ``- `` bullet in it - typically a
   final-section trailer such as ``- Cohesion rationale: ...``. Measured before the fix: for 35 of 35
   plans in ``.aw/records/plans/pending/`` the returned string was not a history record at all, so
   the gate returned False for EVERY plan regardless of what any review had written.

   Even bounded, "last" would still be wrong. ``aw set`` PREPENDS each new record directly under the
   heading (``status_set.py:799``, ``new_lines.insert(i + 1, hist_entry)``), so the section is
   NEWEST-FIRST and the CURRENT state is the FIRST record. The surrounding comment there said
   "Append" and ``.aw/records/plans/README.md`` said "an appended, dated line"; both were corrected
   to say newest-first (E-07) precisely so a future reader does not "fix" this back into the bug.

   The bounding and the record grammar are REUSED, not re-implemented: ``artifact_meta.history_records``
   already bounds the section canonically and applies the ``- YYYY-MM-DD <text>`` record grammar
   (``artifact_meta.is_history_record``). A fourth hand-rolled history parser
   would have been the wrong move.

DECISION ORDER (field first, prose only as a bounded fallback):

- ``- Readiness: go`` or ``go-pending-approval`` -> approvable, BUT ONLY IF the plan's own
  ``## Workflow history`` contains a REVIEW RECORD that could have produced it
  (:func:`history_has_review_record`). ``no-go`` -> refused. A valid field with NO review behind it
  is refused too: it asserts a clearance that never happened (rdattest ``92muw-hih25``; see
  :func:`is_plan_review_approved` for the measured forgery). The field still decides WHAT the answer
  is when it is attested, so prose is never consulted to overrule an attested field.
- Field ABSENT -> fall back to the CORRECTED newest history record, requiring review provenance
  (:func:`is_review_history_entry`) on that record and accepting only verdict
  ``APPROVE`` / ``APPROVE WITH REVISIONS APPLIED`` with no negative readiness token and no
  unresolved blocking open question. Absence does not fail closed outright; it falls back to
  an unforgeable review record.
- Field PRESENT but OUT-OF-VOCAB (e.g. ``Readiness: bogus``) -> refused OUTRIGHT, with no fallback.
  This case is deliberately NOT treated as absence: the review DID try to record a readiness and we
  cannot tell what it meant, so falling back to prose could approve a plan whose author was trying
  to say ``no-go``. Absence means "no signal was recorded"; a bad value means "the signal is
  corrupt", and only the former is safe to fall back from.
- Anything unparseable, unreadable, or unrecognized -> ``False``. The gate FAILS CLOSED; absence of
  evidence is never treated as evidence of approval.

The predicate answers exactly one question: has review CLEARED this plan? It deliberately does NOT
read ``Status:``. Gating on ``Status: reviewed`` stays with the caller, so this module cannot widen
what ``--full-auto`` is allowed to approve.

--------------------------------------------------------------------------------------------------
Set apprvguard, Order 01 (plan 90cig-mux28) EXTENDED this module with the APPROVAL gate, which is a
DIFFERENT question from the auto-approve gate above, asked by a different caller for a different
reason. Keep the two straight, because they deliberately disagree:

- :func:`is_plan_review_approved` answers "may AUTOMATION approve this with no human in the loop?"
  It FAILS CLOSED. A false negative merely means ``--full-auto`` leaves the plan for a human, which
  costs nothing.
- :func:`approval_refusals` answers "must this HUMAN-DRIVEN approval be REFUSED?" Its verdict half
  has NO override by design, so a false POSITIVE is a hard lockout that no flag can clear. It is
  therefore deliberately LOOSER about prose than the predicate above (see :func:`newest_verdict`).

The vocabulary itself now lives in ONE place, :data:`VERDICTS` and :data:`READINESS_TOKENS`, with
:func:`history_verdict_approves` rebuilt on top of it. It used to be three separate private regexes;
two independent encodings of one vocabulary is how two gates end up giving two answers about the
same plan, so they were replaced rather than added to (90cig-mux28 D1).
"""

from __future__ import annotations

import contextlib
import dataclasses
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Mapping, NamedTuple, Optional, Sequence, Set, Tuple

from agent_workflows import ipd_schema as _schema

__all__ = [
    "POSITIVE",
    "NEUTRAL",
    "NEGATIVE",
    "VERDICTS",
    "READINESS_TOKENS",
    "RECHECK_SOURCE_READINESS",
    "RECHECK_TARGET_READINESS",
    "ConditionResult",
    "RecheckResult",
    "ReviewBaseline",
    "ReviewStaleness",
    "approval_refusals",
    "classify_verdict",
    "clear_review_staleness_cache",
    "extract_newest_history_entry",
    "format_recheck_history_entry",
    "history_has_review_record",
    "history_verdict_approves",
    "has_unresolved_blocking_question",
    "is_plan_review_approved",
    "is_review_history_entry",
    "last_plan_review_baseline",
    "last_plan_review_baseline_detail",
    "latest_gate_findings_summary",
    "format_gate_findings_summary",
    "newest_verdict",
    "recheck_conditions",
    "recheck_readiness",
    "review_contract_diff",
    "review_staleness_from_texts",
    "review_staleness_index",
    "unresolved_blocking_questions",
]

# ------------------------------------------------------------------------------------------------
# The ONE encoding of `/plan-review`'s two closed vocabularies (apprvguard 90cig-mux28 E-02).
# ------------------------------------------------------------------------------------------------
# Polarity labels. Deliberately three, not a bool: `REVIEWED - OPEN QUESTIONS` is neither a clearance
# nor a rejection, and collapsing it either way loses the distinction both gates need.
POSITIVE = "positive"
NEUTRAL = "neutral"
NEGATIVE = "negative"

# The VERDICT vocabulary, verbatim from the plan-review workflow's verdict list
# (`.aw/system/workflows/plan-review/steps/s7-finalize.md`, "Verdict and readiness"). Exactly four values.
VERDICTS: Dict[str, str] = {
    "APPROVE": POSITIVE,
    "APPROVE WITH REVISIONS APPLIED": POSITIVE,
    "REVIEWED - OPEN QUESTIONS": NEUTRAL,
    "REJECT - NEEDS REPLAN": NEGATIVE,
}

# The READINESS vocabulary, which the same workflow section defines as SEPARATE from the verdict.
# `CONDITIONAL-GO` appears in NEITHER documented vocabulary (90cig-mux28 F-4) but the shipped gate has
# always treated it as not-ready, so it is kept negative for backward compatibility and marked
# UNDOCUMENTED here rather than silently propagated as if the workflow defined it.
READINESS_TOKENS: Dict[str, str] = {
    "GO": POSITIVE,
    "GO - PENDING HUMAN APPROVAL": POSITIVE,
    "NO-GO": NEGATIVE,
    "CONDITIONAL-GO": NEGATIVE,  # UNDOCUMENTED: in no workflow vocabulary; negative for compat.
}


def _vocabulary_scan_re(vocabulary: Sequence[str]) -> "re.Pattern[str]":
    """One scanning regex over ``vocabulary``, LONGEST ALTERNATIVE FIRST.

    The ordering is the whole point and is why this is derived rather than hand-written: Python's
    ``|`` is first-match-wins, so with ``APPROVE`` ahead of ``APPROVE WITH REVISIONS APPLIED`` the
    longer verdict could never be recognized as itself. Internal runs of spaces and the ``-`` in
    ``REVIEWED - OPEN QUESTIONS`` are relaxed to flexible whitespace so a reviewer's spacing does not
    change the classification.
    """
    parts = []
    for phrase in sorted(vocabulary, key=len, reverse=True):
        pattern = re.escape(phrase)
        pattern = re.sub(r"(?:\\\s|\s)+", r"\\s+", pattern)
        pattern = pattern.replace(r"\s+\-\s+", r"\s*-\s*")
        parts.append(pattern)
    return re.compile(r"\b(?:" + "|".join(parts) + r")\b", re.IGNORECASE)


_VERDICT_SCAN_RE = _vocabulary_scan_re(tuple(VERDICTS))
_READINESS_SCAN_RE = _vocabulary_scan_re(tuple(READINESS_TOKENS))
_NEGATIVE_READINESS_SCAN_RE = _vocabulary_scan_re(
    tuple(k for k, v in READINESS_TOKENS.items() if v == NEGATIVE)
)

#: A negative readiness token that the SAME SENTENCE reports CLEARING rather than asserting.
#:
#: HISTORICAL INCIDENT: measured in production 2026-09-19, and the cost was a whole run. Three
#: `reaskscore` plans recorded "clearing this plan's only blocking question and with it its `no-go`",
#: which is a statement that the no-go is GONE. `_NEGATIVE_READINESS_SCAN_RE` was a plain substring
#: scan, so it matched the token inside that clause and `newest_verdict` historically returned NEGATIVE
#: for three plans that had just been cleared. That reddened the guard in
#: `tests/test_review_record_classifier.py::TestLivePendingCorpus::test_no_pending_plan_has_verdict_class_refusal`
#: (now marked `livecorpus`), which reads the LIVE pending tree; the red test failed the driver-run suite
#: in every lane of run `run-20260919T194413Z-2056285`; a failed suite made `integration_is_earned`
#: return `suite-failed`; and that gates self-finalize, so nothing integrated, three lanes were
#: preserved unmerged, and eight further items cascaded to `dependency-blocked`. Total: 2h10m and
#: $55.02 for zero integrated work.
#:
#: CURRENT CALL STATUS: `newest_verdict` no longer consults this pattern or `negative_readiness_asserted`
#: at all (`83fiq-tof22` E-04 removed the fallback call so an unrecognized verdict token yields `(None, candidate)`).
#: The `/askme` shape is now refusal-free for a different reason: `is_review_history_entry` returns False
#: for `/askme` records, so the gate bypasses them and sources its verdict from the older review record
#: beneath them. This regex and helper are retained as the repository's one pure encoding of the
#: cleared-versus-asserted distinction, now pinned by in-memory tests in
#: `tests/test_review_record_classifier.py` (`TestA3ugp1IncidentAndClearedShapes`, `TestNegativeReadinessAsserted`),
#: for any readiness-token consumer that needs it.
#:
#: TWO SHAPES, both observed in this repository's own history lines:
#:   1. a CLEARING VERB before the token ("clearing ... its `no-go`", "resolved ... the no-go");
#:   2. an ARROW TRANSITION away from it ("CHANGED `no-go` -> `go-pending-approval`").
#:
#: WHAT THIS DELIBERATELY DOES NOT DO: it does not relax the gate for a real rejection. A bare
#: "readiness no-go", a "REJECT - NEEDS REPLAN ... no-go", and a REGRESSION *to* no-go
#: ("go-pending-approval -> no-go") all still refuse, because none of them matches. The 80-character
#: bound and the `[^.]` class ensure the clearing verb sits within 80 characters and within one sentence
#: OF THE TOKEN IT EXCUSES, so `we cleared OQ-01. readiness no-go` correctly returns True.
#: RESIDUAL LIMIT (KNOWN LIMIT): because `negative_readiness_asserted` checks `not search(...)`, one
#: clearing clause anywhere in a message suppresses a later assertion in the same message (e.g.
#: `clearing OQ-01 and with it its no-go. A new blocking question asserts readiness no-go` returns False).
#: This known limit is pinned as False by tests rather than an intended behavior.
_CLEARED_NEGATIVE_READINESS_RE = re.compile(
    r"(?:clear(?:ing|ed|s)?|resolv(?:ing|ed|es)?|lift(?:ing|ed|s)?|remov(?:ing|ed|es)?|"
    r"no longer|with it its|and with it)\b[^.]{0,80}?\b(?:no-go)\b"
    r"|\b(?:no-go)\b\s*`?\s*(?:->|-->|\u2192)\s*`?\s*(?:go|go-pending-approval)\b",
    re.IGNORECASE,
)


def negative_readiness_asserted(message: str) -> bool:
    """Whether ``message`` ASSERTS a negative readiness, as against reporting one CLEARED.

    Pure and side-effect free, so the distinction is testable without a plan on disk. Returns False
    for an empty message. Retained as the repository's one encoding of the cleared-versus-asserted
    distinction, pinned by ``TestNegativeReadinessAsserted``. Note that ``newest_verdict`` no longer
    consults this helper (call removed in ``83fiq-tof22`` E-04). See ``_CLEARED_NEGATIVE_READINESS_RE``
    above for the history, the shapes recognized, and the known clear-then-assert limit.
    """

    if not message:
        return False
    if not _NEGATIVE_READINESS_SCAN_RE.search(message):
        return False
    return not _CLEARED_NEGATIVE_READINESS_RE.search(message)


def _normalize_token(raw: str) -> str:
    """A matched phrase folded to its canonical vocabulary key (upper, single-spaced, ``-`` tight)."""
    token = re.sub(r"\s+", " ", raw.strip()).upper()
    return (
        re.sub(r"\s*-\s*", " - ", token) if " - " in token or "- " in token else token
    )


def classify_verdict(text: str) -> Tuple[Optional[str], Optional[str]]:
    """The FIRST verdict token stated in ``text`` and its polarity, or ``(None, None)``.

    FIRST, not strongest and not last: a reviewer states their verdict at the head of the record and
    spends the rest of it on rationale, so a later mention is nearly always narration. Measured over
    all 577 review history records in this repository, 11 state more than one verdict token and in
    every case the leading one is the record's own verdict (90cig-mux28 D2).

    Pure. ``text`` is a single history record's message, not a whole plan.
    """
    m = _VERDICT_SCAN_RE.search(text or "")
    if not m:
        return None, None
    token = _normalize_token(m.group(0))
    # `VERDICTS` keys use the canonical `REVIEWED - OPEN QUESTIONS` spacing; fold anything else in.
    for key in VERDICTS:
        if _normalize_token(key) == token:
            return key, VERDICTS[key]
    return None, None


def readiness_field_present(text: str) -> bool:
    """Whether a `- Readiness:` bullet is PRESENT AT ALL in the metadata block, regardless of value.

    Needed because `read_readiness` collapses "absent" and "out-of-vocab" to None, and the two must
    be distinguished: absent falls back to prose, corrupt refuses outright (see
    `is_plan_review_approved`). Reads the same metadata block `read_readiness` reads, so a
    `- Readiness:` line in the body is neither the field nor evidence that the field is present.
    The LOOSE bullet spelling (`-Readiness:`) counts as present, so a malformed bullet still refuses
    as corrupt rather than falling back to prose.
    """
    if not text or "Readiness:" not in text:
        return False
    from agent_workflows import artifact_meta as _meta

    return _meta.has_loose_field(text, "Readiness")


def _declared_id6(text: str) -> Optional[str]:
    """The artifact's own id6 from its YAML mirror or `- Id:` bullet via ``artifact_meta``, or None."""
    from agent_workflows import artifact_meta as _meta

    return _meta.read_mirror_id6(text or "") or _meta.read_loose_id(text or "")


_OQ_HEADING_RE = _schema.OQ_HEADING_RE
_OQ_FIELD_RE = re.compile(r"^-[ \t]*([A-Za-z][A-Za-z /-]*?):[ \t]?(.*)$")


def extract_newest_history_entry(text: str) -> Optional[str]:
    """The NEWEST ``## Workflow history`` record of ``text``, or None when there is none.

    The FIRST record is the newest: ``aw set`` prepends each new record directly under the heading
    (``status_set.apply_status_change``, ``new_lines.insert(i + 1, hist_entry)``), so the section is
    newest-first despite the word "append" that used to appear in its comment and in the plans README.
    Do NOT "fix" this to return the last record; that is the bug this function replaced.

    THE RULE ITSELF NOW LIVES IN ONE PLACE (plan ``36hub-bih34`` E-02): this function delegates to
    ``artifact_meta._newest_history_record``, which ``artifact_meta._last_history_at`` also
    consumes. Those two used to implement OPPOSITE rules (first record here, last record there), and
    the disagreement was a live bug on 534 artifacts; see that function for the measurement and for
    why the rule is deliberately POSITIONAL rather than greatest-by-date.

    The section is BOUNDED at the next ``## `` heading or non-record block boundary (via
    ``artifact_meta.history_records``), so a bullet in a later section can never be returned, and
    a bullet must match the ``- YYYY-MM-DD ...`` record grammar (``artifact_meta.is_history_record``) to count, so
    an undated stray bullet inside the section is skipped rather than returned.

    Pure. Returns the record with surrounding whitespace stripped.
    """
    from agent_workflows import artifact_meta as _meta

    return _meta._newest_history_record(_meta.history_records(text or "").records)


def history_verdict_approves(entry: Optional[str]) -> bool:
    """Whether a history RECORD states a review verdict that clears the plan (fallback path only).

    True only for ``APPROVE`` or ``APPROVE WITH REVISIONS APPLIED`` with NO negative readiness token
    (``NO-GO`` / ``CONDITIONAL-GO``) ANYWHERE in the record and no other verdict token anywhere in
    it. Fails closed on None.

    THE ANY-MENTION RULE IS DELIBERATE HERE AND DELIBERATELY NOT SHARED with
    :func:`newest_verdict`, which classifies from the FIRST verdict token only. This function gates
    UNATTENDED approval, where a false negative costs one deferral to a human; that one refuses a
    human's own approval with no override, where a false positive is a lockout. Measured: 6 review
    records in this repository state a POSITIVE verdict and also contain the word ``NO-GO`` while
    narrating a readiness transition ("readiness moves NO-GO -> GO - PENDING HUMAN APPROVAL"), so
    this rule declines 6 plans that the approval gate must NOT refuse (90cig-mux28 D2).

    Rebuilt at apprvguard 90cig-mux28 E-02 on :data:`VERDICTS` / :data:`READINESS_TOKENS`; the truth table
    is unchanged from the three private regexes it replaced.
    """
    if not entry:
        return False
    # DELIBERATELY THE PLAIN SCAN, NOT `negative_readiness_asserted`. This is the STRICTER
    # auto-approve rule, and it disqualifies on ANY mention of a negative readiness token, including
    # one a record narrates as CLEARED. The asymmetry with `newest_verdict` is intentional and pinned
    # by `ReviewEntryDiscriminatorTests::test_the_newest_review_records_verdict_is_read_from_every_
    # history_shape`: this rule's false negative costs ONE deferral to a human, while the approval
    # gate's false positive is an UNOVERRIDABLE LOCKOUT, so the two accept opposite risks on purpose.
    # Relaxing this line is a policy change about which risk we accept, not a bug fix.
    if _NEGATIVE_READINESS_SCAN_RE.search(entry):
        return False
    # ANY verdict token that is not itself a clearance disqualifies, wherever it appears, so a record
    # stating both (e.g. "REVIEWED - OPEN QUESTIONS ... will be APPROVE once decided") is refused.
    for m in _VERDICT_SCAN_RE.finditer(entry):
        token = _normalize_token(m.group(0))
        for key, polarity in VERDICTS.items():
            if _normalize_token(key) == token and polarity is not POSITIVE:
                return False
    return bool(_VERDICT_SCAN_RE.search(entry))


def _open_question_blocks(text: str) -> List[List[str]]:
    """The raw line groups under each ``### OQ-NN:`` heading in the ``## Open questions`` section."""
    blocks: List[List[str]] = []
    current: Optional[List[str]] = None
    in_section = False
    for line in text.split("\n"):
        if line.startswith("## "):
            if current is not None:
                blocks.append(current)
                current = None
            in_section = line.strip() == "## " + _schema.H_OPEN_QUESTIONS
            continue
        if not in_section:
            continue
        if line.startswith("### "):
            if current is not None:
                blocks.append(current)
            current = [line] if _OQ_HEADING_RE.match(line.rstrip()) else None
            continue
        if current is not None:
            current.append(line)
    if current is not None:
        blocks.append(current)
    return blocks


def _block_is_unresolved_blocking(block: Sequence[str]) -> bool:
    """Fail-closed predicate for one legacy Markdown ``### OQ-NN:`` block."""
    blocking: Optional[str] = None
    status: Optional[str] = None
    for line in block[1:]:
        m = _OQ_FIELD_RE.match(line.strip())
        if not m:
            continue
        field = m.group(1).strip().lower()
        value = m.group(2).strip().lower()
        if field == "blocking" and blocking is None:
            blocking = value
        elif field == "status" and status is None:
            status = value
    if blocking is None or status is None:
        return True  # unparseable -> treat as blocking
    if blocking not in _schema.OQ_BLOCKING_VALUES:
        return True  # unrecognized -> treat as blocking
    return blocking == "yes" and status != "resolved"


def has_unresolved_blocking_question(text: str) -> bool:
    """Whether the plan carries an UNRESOLVED BLOCKING open question, decided MECHANICALLY.

    The test is the one the shipped pre-execution gate already uses (``ipd_lint.py``'s checkpoint
    rule): an ``### OQ-*`` block whose ``- Blocking:`` is ``yes`` and whose ``- Status:`` is not
    ``resolved``. It is deliberately NOT a prose judgement.

    FAIL-CLOSED RULE: an OQ block whose ``Blocking``/``Status`` fields cannot be parsed counts as
    BLOCKING. A question we cannot read is not a question we may assume was answered.
    """
    for block in _open_question_blocks(text):
        if _block_is_unresolved_blocking(block):
            return True
    return False


def _strip_legacy_heading_prefix(heading: str) -> str:
    """Strip a leading ``### OQ-NN:`` heading prefix when present, leaving the title text."""
    stripped = (heading or "").strip()
    m = _OQ_HEADING_RE.match(stripped)
    if m:
        return m.group(2).strip()
    return stripped


def unresolved_blocking_questions(
    repo_root: Any,
    path: Any,
    text: str,
) -> List[Tuple[str, str]]:
    """Return ``(qid, heading)`` for every unresolved blocking question across ``v2`` and ``legacy``.

    For ``v2`` entries (from ``open_questions.unified_open_questions``), a question is unresolved
    blocking when ``Blocking == "yes"`` and ``Status != "resolved"``. For non-superseded legacy
    entries, preserves :func:`has_unresolved_blocking_question`'s strict fail-closed semantics
    (missing or unrecognized ``Blocking``/``Status`` counts as blocking), while allowing a ``v2``
    entry (including a ``resolved`` one) on the same ``qid`` to supersede and clear the legacy block.
    """
    from agent_workflows import open_questions as _oq

    unified = _oq.unified_open_questions(repo_root, path, text or "")
    v2_qids: Set[str] = {
        str(oq.get("id") or "").strip()
        for oq in unified
        if oq.get("format") == "v2" and str(oq.get("id") or "").strip()
    }

    results: List[Tuple[str, str]] = []
    seen_legacy_qids: Set[str] = set()

    # Evaluate legacy Markdown `## Open questions` / `### OQ-NN:` blocks with strict fail-closed
    # parsing, skipping any qid superseded by a v2 entry.
    for block in _open_question_blocks(text or ""):
        heading = _OQ_HEADING_RE.match(block[0].rstrip())
        qid = heading.group(1) if heading else "OQ"
        title = heading.group(2).strip() if heading else block[0].strip()
        if qid in v2_qids:
            continue
        seen_legacy_qids.add(qid)
        if _block_is_unresolved_blocking(block):
            results.append((qid, title))

    # Evaluate any additional legacy entries returned by unified_open_questions (for example spec
    # or backlog fallback entries under numbered `## 10. Open questions` or `### RQ-`), plus all
    # v2 entries.
    for oq in unified:
        fmt = oq.get("format")
        qid = str(oq.get("id") or "OQ").strip() or "OQ"
        blocking = str(oq.get("Blocking") or "").strip().lower()
        status = str(oq.get("Status") or "").strip().lower()
        if fmt == "v2":
            if blocking == "yes" and status != "resolved":
                results.append((qid, str(oq.get("heading") or "").strip()))
            continue
        if qid in v2_qids or qid in seen_legacy_qids:
            continue
        if (
            not blocking
            or not status
            or blocking not in _schema.OQ_BLOCKING_VALUES
            or (blocking == "yes" and status != "resolved")
        ):
            results.append(
                (qid, _strip_legacy_heading_prefix(str(oq.get("heading") or "")))
            )

    return results


def _format_blocking_questions(items: Sequence[Tuple[str, str]]) -> str:
    """Format ``(qid, heading)`` pairs into a human-readable comma-separated summary."""
    formatted: List[str] = []
    for qid, heading in items:
        h = (heading or "").strip()
        formatted.append(f"{qid}: {h}" if h else qid)
    return ", ".join(formatted)


def _is_gate_review_log_event(ev: Mapping[str, Any]) -> bool:
    """Whether a log event from `artifact_meta.history` provides gate review provenance."""
    op = ev.get("op")
    if op == "review":
        if ev.get("source") == "review-file":
            return False
        if ev.get("review_kind") != "gate":
            return False
        actor = ev.get("actor")
        tool = (
            str(actor.get("tool") or "").strip() if isinstance(actor, Mapping) else ""
        )
        if (
            tool == "aw ipd recheck-readiness"
            or str(ev.get("actor_id") or "").strip() == "aw ipd recheck-readiness"
        ):
            return False
        return True
    if op in ("transition", "status"):
        to_val = str(ev.get("to") or ev.get("to_status") or "").strip().lower()
        if to_val != "reviewed":
            return False
        msg = str(ev.get("message") or "").strip()
        if _LEADING_VERDICT_RE.search(msg):
            return True
        first_clause = re.split(r"[:;]", msg, maxsplit=1)[0]
        if _WORKFLOW_NAME_CLAUSE_RE.search(first_clause):
            return True
        return False
    if op == "legacy":
        line = ev.get("line")
        return isinstance(line, str) and is_review_history_entry(line)
    return False


def _log_event_verdict_approves(ev: Mapping[str, Any]) -> bool:
    """Whether a gate-review log event states an approving verdict (fallback path)."""
    op = ev.get("op")
    if op == "review":
        verdict = ev.get("verdict")
        if isinstance(verdict, str) and verdict.strip():
            return history_verdict_approves(verdict)
        leg_verdict = ev.get("legacy_verdict")
        if isinstance(leg_verdict, str) and leg_verdict.strip():
            return history_verdict_approves(leg_verdict)
        return history_verdict_approves(str(ev.get("message") or "").strip())
    if op in ("transition", "status"):
        return history_verdict_approves(str(ev.get("message") or "").strip())
    if op == "legacy":
        return history_verdict_approves(str(ev.get("line") or "").strip())
    return False


def _plan_repo_root(plan_path: Path) -> Path:
    """Derive the owning repository root from ``plan_path``."""
    from agent_workflows import artifact_core as _core
    from agent_workflows import project_context as _proj_ctx

    resolved = Path(plan_path).resolve()
    owner_root = _proj_ctx.record_owner_root(resolved)
    if owner_root is None:
        cand = _core.repo_root_of(resolved)
        owner_root = resolved.parent if cand == resolved else cand
    return owner_root


def _load_plan_log_state_and_history(
    plan_path: Path, text: str
) -> Tuple[bool, Optional[Any], Sequence[Mapping[str, Any]]]:
    """Resolve companion log `(has_log, state, events)` for `plan_path`."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import artifact_naming as _naming

    resolved = Path(plan_path).resolve()
    owner_root = _plan_repo_root(resolved)

    cand_id6 = _meta.read_mirror_id6(text) or _meta.read_loose_id(text)
    if not cand_id6:
        parts = _naming.identity_parts(resolved.name)
        if parts and parts[3]:
            cand_id6 = parts[3]
    if not cand_id6:
        return False, None, ()

    ctx = _meta.legacy_context(owner_root)
    log_path = Path(ctx.logical_roots["records"]) / "meta" / f"{cand_id6}.jsonl"
    if not log_path.is_file():
        return False, None, ()

    try:
        with _meta.ephemeral_if_uninitialized():
            st = _meta.read(cand_id6, project_context=ctx)
            evts = _meta.history(cand_id6, project_context=ctx)
        return True, st, evts
    except Exception:
        return True, None, ()


def is_plan_review_approved(plan_path: Path) -> bool:
    """Whether REVIEW has cleared this plan for automated approval. FAILS CLOSED.

    Decision order (see the module docstring): a valid structured ``- Readiness:`` field decides WHAT
    the answer is, but only once the plan's own ``## Workflow history`` shows a review PRODUCED it;
    when the field is absent, a bounded back-compat fallback reads the CORRECTED newest history record,
    requires review provenance on that record (:func:`is_review_history_entry`), and accepts only an
    approving verdict with no unresolved blocking open question; when the field is present but
    out-of-vocab, the plan is refused outright with no fallback.

    THE FIELD IS NO LONGER BELIEVED ON ITS OWN (rdattest ``92muw-hih25``). ``IPD-M107`` already refuses a
    hand-written ``- Readiness:`` at LINT time, but this PREDICATE accepted one, and it is the
    predicate that ``--full-auto`` consults to clear a `reviewed` plan to `auto-approved` (a shipped
    READY-TO-EXECUTE tier) and flip its queue action to `execute`. MEASURED at `b83a6cd9`: a plan
    carrying ``- Readiness: go`` whose whole history is one `to-review` record returned True, so a
    field typed at authoring time was a route from unreviewed to executable. The field and the history
    must now AGREE: :func:`history_has_review_record` must find a record whose own status/workflow
    middle marks it a review, which a MENTION of `plan-review`/`APPROVE`/`REJECT` in a non-review
    record does not satisfy.

    THE FALLBACK ARM REQUIRES PROVENANCE ON THE RECORD WHOSE VERDICT IT READS (plan ``78fir-rat34``).
    The arm now answers BOTH questions the field arm answers (did a review run, and did it clear
    the plan) about the ONE record it reads. :func:`is_review_history_entry` guarantees review
    provenance; :func:`history_verdict_approves` alone is a vocabulary scan over one record's text
    and cannot tell a review record from a `to-review` or `draft` record quoting the word `APPROVE`.
    An ANY-record provenance test (:func:`history_has_review_record`) is deliberately NOT used here
    because it would let a non-review record supply the verdict for a plan whose actual review rejected
    it (e.g. a `/plan-review REJECT` followed by a newer `to-review: now APPROVE`).
    Note that the three documents' "absence FAILS CLOSED" claim remains FALSE even after this change:
    absence still falls back to prose; it is now merely unforgeable.

    WHAT THIS DELIBERATELY DOES NOT CHECK: that the review's verdict was POSITIVE. The question here
    is PROVENANCE ("did a review write this field"), and the verdict question is already owned by
    :func:`newest_verdict` / :func:`approval_refusals`; asking it twice gives one plan two verdict
    gates that can disagree. So a plan whose review said NO-GO while its field says ``go`` is caught by
    the field's own vocabulary, by ``approval_refusals``, and by human approval, not here.

    This function does NOT read ``- Status:``. The caller must independently require
    ``Status: reviewed`` before acting, which is what keeps this from widening the gate.
    """
    path = Path(plan_path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False

    repo_root = _plan_repo_root(path)
    has_log, log_state, log_events = _load_plan_log_state_and_history(path, text)
    if has_log:
        if log_state is None:
            return False
        fields = getattr(log_state, "fields", None) or {}
        if "readiness" in fields and fields["readiness"] is not None:
            val = str(fields["readiness"]).strip().lower()
            if val not in _schema.READINESS_VALUES:
                return False
            if not any(_is_gate_review_log_event(ev) for ev in log_events):
                return False
            if val not in _schema.READINESS_APPROVABLE:
                return False
            if unresolved_blocking_questions(repo_root, path, text):
                return False
            return True
        if not log_events:
            return False
        newest_ev = log_events[-1]
        if not _is_gate_review_log_event(newest_ev):
            return False
        if not _log_event_verdict_approves(newest_ev):
            return False
        if unresolved_blocking_questions(repo_root, path, text):
            return False
        return True

    readiness = _schema.read_readiness(text)
    if readiness is not None:
        # The STRUCTURED signal decides the ANSWER and beats any prose verdict in the history, but it
        # must first be ATTESTED: a field no review produced asserts a clearance that never happened.
        if not history_has_review_record(text):
            return False
        if readiness not in _schema.READINESS_APPROVABLE:
            return False
        if unresolved_blocking_questions(repo_root, path, text):
            return False
        return True
    if readiness_field_present(text):
        # PRESENT but out-of-vocab (`read_readiness` normalizes that to None). Refuse OUTRIGHT: the
        # review tried to record a readiness and we cannot tell what it meant, so falling back to
        # prose could approve a plan whose author meant `no-go`. Absence -> fall back; corrupt -> no.
        return False

    # Back-compat fallback for a plan reviewed before the field existed.
    # The arm answers BOTH questions the field arm answers (did a review run, and did it clear
    # the plan) about the ONE record it reads. :func:`is_review_history_entry` guarantees review
    # provenance; :func:`history_verdict_approves` alone is a vocabulary scan over one record's
    # text and cannot tell a review record from a `to-review` or `draft` record quoting the word
    # `APPROVE`.
    #
    # We deliberately test the NEWEST record rather than using `history_has_review_record` here:
    # in this arm the verdict comes from that specific record, and an any-record test would let a
    # newer non-review record supply an APPROVE verdict for a plan whose real review rejected it.
    # Note that absence still falls back rather than failing closed outright; it is merely unforgeable.
    newest = extract_newest_history_entry(text)
    if not is_review_history_entry(newest):
        return False
    if not history_verdict_approves(newest):
        return False
    if unresolved_blocking_questions(repo_root, path, text):
        return False
    return True


# ------------------------------------------------------------------------------------------------
# The APPROVAL gate (Set apprvguard, Order 01 / plan 90cig-mux28).
#
# `aw set approved` used to read STATUS ALONE. On 2026-08-30 a blanket "I APPROVE all the reviewed
# IPDs" therefore swept five plans whose own newest review said `REJECT - NEEDS REPLAN` into
# `approved`, the state that licenses execution, and only an unrelated pre-execution gate firing for
# an unrelated reason stopped them from rebuilding shipped subsystems. Everything below exists so
# that `approved` is UNREACHABLE for a plan whose own review said do not build it.
# ------------------------------------------------------------------------------------------------

# A history record's "middle" is the status/workflow token between the date and the `(actor)`, e.g.
# `- 2026-09-03 reviewed (opencode/...): ...` or `- 2026-08-30 /plan-review pass 2 (OpenCode ...): `.
#
# BOTH THE MIDDLE AND THE ACTOR CAPTURE LAZILY (plan 58vog-kom81 E-08a), AND THIS PATTERN BACKED A GATE
# THAT FAILED OPEN. With `(?P<mid>[^(]*?)` plus `(?P<actor>[^)]*)`, a record whose actor CONTAINED
# parentheses did not match at all, so `is_review_history_entry` returned False, so `newest_verdict`
# returned None, so `approval_refusals` emitted ZERO refusals for a plan whose own newest review said
# `REJECT - NEEDS REPLAN`. Reproduced end to end through the real CLI before the fix: with a
# parenthesized actor, `aw set reviewed <id6> -m "/plan-review: REJECT - NEEDS REPLAN"` followed by
# `aw set approved <id6> --by-human` EXITED 0 and wrote `- Status: approved`; with a slash-form actor
# the identical second command EXITED 1 with "This refusal has NO override." A formatting accident
# therefore silently disabled the one un-overridable refusal this whole section exists to enforce.
#
# The widening is strictly ADDITIVE, measured over all 3073 tracked history records: ZERO
# previously-parsing records have any capture changed, and 336 newly parse. Note the actor guard at
# `status_set` now also refuses NEW records of that shape (58vog-kom81 E-07), so the hole is closed from
# both ends; this half is what makes the records ALREADY on disk readable, which a setter guard cannot
# do. Widen IN PLACE: `tests/test_review_record_classifier.py` asserts there is only ONE encoding of this
# vocabulary, so do not add a third parser.
_HISTORY_RECORD_PARTS_RE = re.compile(
    r"^-\s*(?P<date>\d{4}-\d{2}-\d{2})\s+(?P<mid>.*?)\s*\((?P<actor>.*?)\):\s*(?P<msg>.*)$"
)

# The tokens and patterns that mark a record as a REVIEW record (verdictread 83fiq-tof22).
_REVIEW_WORDS = frozenset(("reviewed", "re-reviewed", "review", "re-review"))
# `aw[\s-]+` admits the current `/aw-plan-review` and `/aw-spec-review` forms (DECISIONS.md D178)
# as well as the historical `/aw plan-review` dispatcher form and the bare `/plan-review`.
_WORKFLOW_LABEL_RE = re.compile(r"/(?:aw[\s-]+)?(?:plan|spec)-review", re.IGNORECASE)
_WORKFLOW_NAME_CLAUSE_RE = re.compile(
    r"(?:/aw[\s-]+|/)?(?:plan|spec)-review", re.IGNORECASE
)
_LEADING_VERDICT_RE = re.compile(r"^(?:APPROVE|REJECT|REVIEWED\s*-)", re.IGNORECASE)


def is_review_history_entry(entry: str) -> bool:
    """Whether a history RECORD is itself a review record, as opposed to one merely mentioning review.

    THIS DISCRIMINATOR IS THE CENTRAL CORRECTNESS REQUIREMENT of the approval gate, and classifying
    by structure rather than review words in prose fixes three defect classes (96jam-ziv99, 26qek-bec90, 95nep-des55).
    A parsed record is a review record iff:
      A. Its middle contains a workflow label `/aw-plan-review`, `/aw-spec-review`, or a historical
         `/plan-review`, `/spec-review`, or `/aw plan-review` (with any suffix such as ` pass 2` or
         `-long`); or
      B. Its middle's FIRST token is in `_REVIEW_WORDS` AND its message either begins with a verdict token
         (`APPROVE`, `REJECT`, `REVIEWED -`) or names the review workflow (`plan-review`/`spec-review`)
         before its first `:` or `;`.

    Measured over 776 plans: withdraws review attestation from 6 terminal plans (including one
    genuine self-review `98fuw-xuj89` lacking a verdict-leading message), with 0 changes to live pending
    refusals, 0 auto-approval flips, and correcting 2 recheck citations.

    Pure. False for an unparseable record, which is the safe answer: an unreadable record states no
    verdict, so no refusal is derived from it.
    """
    m = _HISTORY_RECORD_PARTS_RE.match((entry or "").strip())
    if not m:
        return False
    mid = m.group("mid").strip()
    # Rule A: Middle contains a workflow label (/aw-plan-review, /aw-spec-review, /plan-review,
    # /spec-review, /aw plan-review, etc.)
    if _WORKFLOW_LABEL_RE.search(mid):
        return True

    # Rule B: First token of middle in _REVIEW_WORDS and message leads with verdict or review workflow
    tokens = mid.replace(",", " ").split()
    if tokens and tokens[0].lower() in _REVIEW_WORDS:
        msg = m.group("msg").strip()
        if _LEADING_VERDICT_RE.search(msg):
            return True
        first_clause = re.split(r"[:;]", msg, maxsplit=1)[0]
        if _WORKFLOW_NAME_CLAUSE_RE.search(first_clause):
            return True

    return False


def history_has_review_record(text: str) -> bool:
    """Whether ANY record in the plan's bounded ``## Workflow history`` is a REVIEW record.

    THE PROVENANCE QUESTION, and it is deliberately a different question from
    :func:`newest_verdict`'s. This answers "did a review ever run on this plan", not "what is the
    current verdict"; the latter is already owned by :func:`newest_verdict` / :func:`approval_refusals`
    and duplicating it here would give one plan two verdict gates that can disagree. Its sole consumer
    is :func:`is_plan_review_approved`, which uses it to require that a PRESENT ``- Readiness:`` field
    be accounted for by a review in the plan's own history (rdattest ``92muw-hih25`` E-01).

    ANY RECORD, NOT THE NEWEST, and that choice is measured rather than aesthetic. A plan's newest
    record is routinely a LATER lifecycle transition (`approved`, `executed`, a maintainer note) that
    legitimately post-dates the review which wrote the field, so a newest-record test would refuse a
    correctly reviewed plan for having progressed. MEASURED over all 694 tracked plans on 2026-09-20:
    the any-record rule flips ZERO auto-approve verdicts while a newest-record rule would flip 237 of
    the 238 that answer True, i.e. it would disable the gate's positive half almost entirely. Refusing
    a forgery does not need the stricter rule either, because a forged plan has NO review record
    anywhere.

    IT REUSES :func:`is_review_history_entry` (now classified by structural rule, verdictread 83fiq-tof22)
    RATHER THAN A MENTION-MATCHER, which is the whole point of the fix. ``ipd_lint._REVIEW_EVIDENCE_RE``
    scans the WHOLE history text for `/plan-review`, `APPROVE`, `NO-GO` or `REJECT`, so it matches a
    bare MENTION in a non-review record: a `to-review` line saying "I mention plan-review in passing", a
    `draft` line containing the word `APPROVE`, and a successor narrating its predecessor's `REJECT` all
    satisfy it, and each is exactly the forged field this gate must refuse. The structural discriminator
    instead requires a review token in the record's OWN status/workflow middle and a leading verdict or
    workflow name, so it refuses all three. Measured over 776 plans: withdraws attestation from 6
    terminal plans with 0 auto-approval flips.

    Pure. False for text with no history section, which is the fail-closed answer.
    """
    from agent_workflows import artifact_meta as _meta

    for candidate in _meta.history_records(text or "").records:
        if is_review_history_entry(candidate):
            return True
    return False


def newest_verdict(text: str) -> Tuple[Optional[str], str]:
    """The polarity of the NEWEST REVIEW record's own verdict, and the raw record it was read from.

    Returns ``(polarity, raw_entry)`` where polarity is one of :data:`POSITIVE` / :data:`NEUTRAL` /
    :data:`NEGATIVE`, or ``None`` when no verdict could be read at all (no history, no review record,
    or a review record stating no verdict token in :data:`VERDICTS`). ``raw_entry`` is ``""`` when
    nothing was read, so a caller can quote the evidence in its refusal message.

    TWO RULES, both measured rather than guessed (90cig-mux28 D2, verdictread 83fiq-tof22):

    1. Only REVIEW records are consulted (:func:`is_review_history_entry`), and only the NEWEST one.
       The newest record of ANY kind is the wrong input; see that function for the measured reason.
    2. Within that record, the FIRST verdict token wins (:func:`classify_verdict`). An unrecognized
       verdict token yields ``(None, candidate)`` rather than guessing a negative polarity.

    THIS IS THE PROSE PATH ONLY. It deliberately does NOT read the structured ``- Readiness:`` field,
    so that the field-versus-prose decision order lives in exactly one place. :func:`approval_refusals`
    consults the field FIRST and reaches this function only as a fallback, matching the three-way rule
    :func:`is_plan_review_approved` also implements (valid field decides / absent field falls back to
    prose / out-of-vocab field refuses outright). Two gates disagreeing about the same plan is worse
    than either rule alone, which is why the ordering is stated in both docstrings.

    ONE DIFFERENCE, AND IT IS DELIBERATE (rdattest ``92muw-hih25``): :func:`is_plan_review_approved`
    additionally requires the FIELD to be ATTESTED by a review record in the plan's history before
    honoring it, and THIS gate does not. That is not drift. This half backs a HUMAN's approval and its
    verdict refusal has NO override, so a false positive here is a lockout; the auto-approve predicate
    gates UNATTENDED promotion to an executable tier, where a forged field is the worse risk. The
    field-versus-prose ORDER is identical in both; only the provenance requirement differs.

    Pure; takes whole plan text.
    """
    from agent_workflows import artifact_meta as _meta

    for candidate in _meta.history_records(text or "").records:
        if not is_review_history_entry(candidate):
            continue  # a non-review record states no verdict of its own; keep looking backwards.
        m = _HISTORY_RECORD_PARTS_RE.match(candidate)
        message = m.group("msg") if m else candidate
        _, polarity = classify_verdict(message)
        if polarity is not None:
            return polarity, candidate
        return None, candidate
    return None, ""


class _ReadinessReviewSnapshot(NamedTuple):
    """Shared log-aware snapshot of readiness and newest genuine review verdict."""

    id6: Optional[str]
    has_log: bool
    readiness: Optional[str]
    readiness_present: bool
    verdict_polarity: Optional[str]
    verdict_token: Optional[str]
    reviewed_entry: str


def _format_log_review_citation_entry(ev: Mapping[str, Any]) -> str:
    """Format a review log event as `- YYYY-MM-DD <mid> (<actor>): <msg>` for citations/refusals."""
    op = ev.get("op")
    if op == "legacy":
        return str(ev.get("line") or "").strip()
    raw_date = str(ev.get("observed_day") or ev.get("at") or "").strip()
    date_part = (
        raw_date[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", raw_date) else "0000-00-00"
    )
    actor_obj = ev.get("actor")
    if isinstance(actor_obj, Mapping):
        actor_part = str(
            actor_obj.get("tool")
            or actor_obj.get("id")
            or actor_obj.get("model")
            or "review"
        ).strip()
    else:
        actor_part = str(ev.get("actor_id") or "review").strip()
    if not actor_part:
        actor_part = "review"
    mid = "/plan-review" if op == "review" else "reviewed"
    verdict = str(ev.get("verdict") or ev.get("legacy_verdict") or "").strip()
    msg = str(ev.get("message") or "").strip()
    findings_summary = str(ev.get("findings_summary") or "").strip()
    parts: List[str] = []
    if verdict and msg:
        if verdict.upper() in msg.upper():
            parts.append(msg)
        else:
            parts.append(f"{verdict}; {msg}")
    elif verdict:
        parts.append(verdict)
    elif msg:
        parts.append(msg)
    if findings_summary and findings_summary not in " ".join(parts):
        parts.append(findings_summary)
    return f"- {date_part} {mid} ({actor_part}): {'; '.join(parts)}"


def latest_gate_findings_summary(
    events: Sequence[Mapping[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Return the newest gate review event's ``findings_summary`` metadata, or None.

    Inspects ONLY the newest ``op == "review"`` event with ``review_kind == "gate"``.
    Never falls back to an earlier round's summary when the latest gate review omits
    ``findings_summary``. No automation may infer approval or split authority from this text.
    """
    for ev in reversed(events):
        if not isinstance(ev, Mapping):
            continue
        if ev.get("op") != "review":
            continue
        if str(ev.get("review_kind") or "").strip().lower() != "gate":
            continue
        raw = ev.get("findings_summary")
        summary = " ".join(str(raw).split()) if isinstance(raw, str) else ""
        if not summary:
            return None
        return {
            "round": ev.get("round"),
            "verdict": str(ev.get("verdict") or ev.get("legacy_verdict") or "").strip(),
            "readiness": str(ev.get("readiness") or "").strip(),
            "findings_summary": summary,
        }
    return None


def format_gate_findings_summary(
    info: Optional[Mapping[str, Any]],
    *,
    stale: bool = False,
) -> str:
    """Format a latest gate ``findings_summary`` line for human display, or ``""``."""
    if not isinstance(info, Mapping):
        return ""
    summary = str(info.get("findings_summary") or "").strip()
    if not summary:
        return ""
    rnd = info.get("round")
    verdict = str(info.get("verdict") or "").strip()
    labels: List[str] = []
    if rnd is not None:
        labels.append(f"round {rnd}")
    if verdict:
        labels.append(verdict)
    if stale:
        labels.append("STALE")
    meta = f" ({', '.join(labels)})" if labels else ""
    return f"review summary{meta}: {summary}"


def _newest_log_review_verdict(
    events: Sequence[Mapping[str, Any]],
) -> Tuple[Optional[str], Optional[str], str]:
    """Return `(polarity, verdict_token, citation_entry)` from the newest genuine review event."""
    for ev in reversed(events):
        if not _is_gate_review_log_event(ev):
            continue
        entry = _format_log_review_citation_entry(ev)
        op = ev.get("op")
        token: Optional[str] = None
        polarity: Optional[str] = None
        if op == "review":
            verdict = ev.get("verdict")
            if isinstance(verdict, str) and verdict.strip():
                token, polarity = classify_verdict(verdict)
            else:
                leg_verdict = ev.get("legacy_verdict")
                if isinstance(leg_verdict, str) and leg_verdict.strip():
                    token, polarity = classify_verdict(leg_verdict)
                else:
                    token, polarity = classify_verdict(
                        str(ev.get("message") or "").strip()
                    )
        elif op in ("transition", "status"):
            token, polarity = classify_verdict(str(ev.get("message") or "").strip())
        elif op == "legacy":
            m = _HISTORY_RECORD_PARTS_RE.match(entry)
            token, polarity = classify_verdict(m.group("msg") if m else entry)
        return polarity, token, entry
    return None, None, ""


def _read_readiness_and_review(
    repo_root: Any,
    plan_path: Any,
    plan_text: str,
) -> _ReadinessReviewSnapshot:
    """Shared log-aware reader for `readiness` and newest genuine review verdict.

    Loads companion log `State` and `history` (`artifact_meta.read` and `artifact_meta.history`
    via `artifact_meta.legacy_context(repo_root)` inside `ephemeral_if_uninitialized()`) when a
    companion log exists for `declared_id6`, falling back to inline text parsing for unlogged
    legacy files.
    """
    from agent_workflows import artifact_meta as _meta

    declared_id6 = _declared_id6(plan_text)
    if declared_id6 and repo_root is not None:
        ctx = None
        log_path: Optional[Path] = None
        try:
            ctx = _meta.legacy_context(Path(repo_root))
            log_path = (
                Path(ctx.logical_roots["records"]) / "meta" / f"{declared_id6}.jsonl"
            )
        except Exception:
            ctx = None
            log_path = None
        if ctx is not None and log_path is not None and log_path.is_file():
            try:
                with _meta.ephemeral_if_uninitialized():
                    st = _meta.read(declared_id6, project_context=ctx)
                    evts = _meta.history(declared_id6, project_context=ctx)
            except Exception:
                # Fail closed when a companion log exists on disk but cannot be read/replayed:
                # `readiness=None` with `readiness_present=True` causes both `approval_refusals`
                # and `recheck_conditions` to refuse rather than approving a corrupt log.
                return _ReadinessReviewSnapshot(
                    id6=declared_id6,
                    has_log=True,
                    readiness=None,
                    readiness_present=True,
                    verdict_polarity=None,
                    verdict_token=None,
                    reviewed_entry="",
                )
            fields = getattr(st, "fields", None) or {}
            raw_readiness = fields.get("readiness")
            if raw_readiness is not None and str(raw_readiness).strip() != "":
                norm_r = str(raw_readiness).strip().lower()
                if norm_r in _schema.READINESS_VALUES:
                    readiness: Optional[str] = norm_r
                    readiness_present = True
                else:
                    readiness = None
                    readiness_present = True
            else:
                readiness = None
                readiness_present = False
            polarity, verdict_token, reviewed_entry = _newest_log_review_verdict(evts)
            return _ReadinessReviewSnapshot(
                id6=declared_id6,
                has_log=True,
                readiness=readiness,
                readiness_present=readiness_present,
                verdict_polarity=polarity,
                verdict_token=verdict_token,
                reviewed_entry=reviewed_entry,
            )

    # Unlogged legacy fallback: inline text parsing.
    readiness = _schema.read_readiness(plan_text)
    readiness_present = (readiness is not None) or readiness_field_present(plan_text)
    polarity, reviewed_entry = newest_verdict(plan_text)
    verdict_token = _extract_verdict_token(reviewed_entry)
    return _ReadinessReviewSnapshot(
        id6=declared_id6,
        has_log=False,
        readiness=readiness,
        readiness_present=readiness_present,
        verdict_polarity=polarity,
        verdict_token=verdict_token,
        reviewed_entry=reviewed_entry,
    )


def approval_refusals(
    repo_root,
    plan_path,
    plan_text: Optional[str] = None,
    *,
    allow_open_questions: bool = False,
) -> List[str]:
    """Every reason this artifact may NOT be moved to a ready-to-execute status. Empty means allowed.

    THE ONE PREDICATE EVERY APPROVAL SURFACE CONSUMES. There are two such surfaces
    (``status_set.validate_transition_allowed`` and the forked ``specs.run_set``, reached by a
    different CLI spelling), and a gate installed in one of them is simply bypassed by choosing the
    other, so both call HERE rather than implementing this twice.

    It COMPOSES three shipped sources and reimplements none of them:

    1. THE PROSE VERDICT, via :func:`newest_verdict` (or companion log `history`), but only after
       the structured ``readiness`` field has been consulted, in the SAME three-way order
       :func:`is_plan_review_approved` uses: a valid field is authoritative and prose is never read;
       an ABSENT field falls back to review verdict; an OUT-OF-VOCAB field refuses outright with no
       fallback, because absence means "no signal recorded" while a bad value means "the signal is
       corrupt".
       THIS GATE DOES NOT ADD THE PROVENANCE REQUIREMENT the auto-approve predicate now applies
       (rdattest ``92muw-hih25``): an unattested field there refuses UNATTENDED promotion, which costs one
       deferral, while refusing it here would be an un-overridable lockout on a human's own approval.
       The ORDER is shared; only that extra requirement is not, and the difference is a risk choice.
    2. THE TYPED REVIEW ARTIFACT, via ``review_findings.subject_gating_blocks``, reused UNCHANGED so the
       one severity comparison (``review_findings.is_gating``) is not forked; an anti-fork source guard
       at ``tests/test_review_findings_gate.py`` was removed in ``80db6750c`` under P16 (the file was
       deleted in ``19313eed``). An ABSENT review artifact is SILENT, not blocking, which is that
       function's documented contract and is required for safety rather than laziness: only 34
       ``.review.md`` files exist against 400+ plans.
    3. UNRESOLVED BLOCKING OPEN QUESTIONS, via :func:`has_unresolved_blocking_question`, the SHIPPED
       predicate rather than a third copy. Note it is STRICTER than ``ipd_lint``'s checkpoint form
       (``Status != "resolved"`` versus ``Status == "open"``) and fails closed on an unparseable
       block; the stricter rule is chosen deliberately, since this half IS overridable and the
       override is where an unreadable question gets a human's attention.

    OVERRIDE ASYMMETRY, which is the design's core: ``allow_open_questions`` suppresses ONLY the
    open-question refusals. A negative verdict and a typed gating finding have NO override at all,
    because the whole point is that no flag should be able to turn "do not build this" into
    "executable". A caller wanting to approve anyway must get the review's verdict changed.

    ``plan_text`` is accepted so a caller that already holds the text does not re-read it. Never
    raises: an unreadable path yields no refusals, matching the shipped absent-is-silent precedent
    (a crashing gate is a disabled gate, and one that refuses everything is worse than none).
    """
    path = Path(plan_path)
    if plan_text is None:
        try:
            plan_text = path.read_text(encoding="utf-8")
        except OSError:
            return []

    refusals: List[str] = []
    snap = _read_readiness_and_review(repo_root, path, plan_text)

    # (1) Structured field FIRST, newest genuine review verdict only as a bounded fallback.
    if snap.readiness is not None:
        if snap.readiness not in _schema.READINESS_APPROVABLE:
            refusals.append(
                "review recorded `- Readiness: {0}`, which does not clear this plan for "
                "execution. This refusal has NO override: get the review's readiness changed "
                "(re-run /aw-plan-review) rather than forcing the approval.".format(
                    snap.readiness
                )
            )
    elif snap.readiness_present:
        refusals.append(
            "a `- Readiness:` field is present but its value is not one of {0}. A CORRUPT "
            "readiness is not treated as an absent one: the review tried to record a readiness "
            "and we cannot tell what it meant. Fix the field.".format(
                ", ".join(sorted(_schema.READINESS_VALUES))
            )
        )
    else:
        if snap.verdict_polarity == NEGATIVE:
            refusals.append(
                "the newest review record states a verdict that does not clear this plan, so "
                "approving it would license execution of a plan its own review rejected. This "
                "refusal has NO override. Record: {0}".format(
                    _one_line(snap.reviewed_entry)
                )
            )

    # (2) The TYPED review artifact, reused unchanged. Absent artifact -> silent, by contract.
    declared_id6 = snap.id6
    if declared_id6 is not None:
        try:
            from agent_workflows import review_findings as _rf

            for block in _rf.subject_gating_blocks(repo_root, declared_id6):
                refusals.append(
                    "the typed review artifact records an unresolved gating finding: {0}".format(
                        block.describe()
                    )
                )
        except Exception:
            # A crashing gate is a disabled gate; never let an unreadable review tree refuse an
            # approval on its own. The prose half above still applies.
            pass

    # (3) Blocking open questions - the ONLY overridable half.
    if not allow_open_questions:
        blocking_items = unresolved_blocking_questions(repo_root, path, plan_text)
        if blocking_items:
            refusals.append(
                "an unresolved BLOCKING open question remains ({0}). Resolve it, or pass "
                "--allow-open-questions to approve over it (the override is recorded in the "
                "artifact's history).".format(
                    _format_blocking_questions(blocking_items) or "OQ"
                )
            )

    return refusals


def _blocking_question_ids(text: str, *, with_heading: bool = True) -> str:
    """The ``OQ-NN`` ids (and headings) of every unresolved blocking question, comma-joined.

    A refusal that does not name its cause is the failure mode this whole area exists to remove, so
    the message quotes the ids and heading text rather than saying "a blocking question".
    """
    items: List[str] = []
    for block in _open_question_blocks(text):
        heading = _OQ_HEADING_RE.match(block[0].rstrip())
        if not heading:
            continue
        single = "\n".join(block)
        if has_unresolved_blocking_question(
            "## " + _schema.H_OPEN_QUESTIONS + "\n" + single + "\n"
        ):
            if with_heading:
                items.append(f"{heading.group(1)}: {heading.group(2).strip()}")
            else:
                items.append(heading.group(1))
    return ", ".join(items)


def _one_line(text: str, limit: int = 220) -> str:
    """``text`` collapsed to one bounded line, so a refusal cannot dump a 2000-char history record."""
    flat = re.sub(r"\s+", " ", (text or "").strip())
    return flat if len(flat) <= limit else flat[: limit - 3] + "..."


# ------------------------------------------------------------------------------------------------
# The READINESS RE-CHECK (Set rdyrecheck, Order 01 / plan 39vic-bis53).
#
# THE DEFECT. A `- Readiness: no-go` records a MOMENT, not a condition. Nothing re-evaluates it when
# the cause it was set for is removed, so a plan whose blocking question has been answered stays
# permanently unapprovable behind a refusal that, by design, has NO override (see the message in
# `approval_refusals` above: "get the review's readiness changed (re-run /aw-plan-review)"). The only
# sanctioned remedy was therefore a FULL RE-REVIEW of a document whose findings were already swept.
#
# WHY A COMPUTATION AND NOT AN EDITING LICENCE. `AGENTS.md` forbids an agent hand-writing a
# `- Readiness:` value, because the auto-approve predicate reads that FIELD FIRST and a hand-written
# value asserts a review that never happened. That prohibition is NOT relaxed here. What makes this
# verb legitimate is three properties, each pinned by a test:
#   1. It COMPUTES the value from the three conditions the plan-review contract already enumerates,
#      using the SHIPPED predicates (no fork).
#   2. It can only ever write `no-go` -> `go-pending-approval`, a state that STILL REQUIRES a human.
#      `go` is unreachable from here; only a review may set it.
#   3. It RECORDS its computed evidence in the plan's own history, labelled a re-check, so the new
#      value carries its basis exactly as a review's verdict does.
#
# WHY THE RESULT IS PER-CONDITION AND NOT A BOOLEAN. The whole defect is that a verdict lost its
# reason. A re-check that also collapses to one bit reintroduces the same defect one layer down, so
# the caller must be able to say WHICH condition still holds and the record must name it.
# ------------------------------------------------------------------------------------------------

#: The ONLY readiness value this re-check will read as its input, and the ONLY one it will write as
#: its output. Named constants rather than inline literals because E-02's pinning test asserts the
#: write target by NAME: a future edit that widens the target has to change a constant every test in
#: the test suite reads, instead of a bare string buried in a function.
RECHECK_SOURCE_READINESS = "no-go"
RECHECK_TARGET_READINESS = "go-pending-approval"


class ConditionResult(NamedTuple):
    """One of the three `no-go` conditions, recomputed: whether it HOLDS and the reason why.

    ``holds`` True means the condition is STILL TRUE and therefore still justifies `no-go`.
    ``reason`` is a human-readable clause naming the specific cause when it holds, and the evidence
    of clearance when it does not; it is never empty, because a condition result that does not state
    its basis is the failure mode this whole module exists to remove.
    """

    name: str
    holds: bool
    reason: str


class RecheckResult(NamedTuple):
    """The full per-condition recomputation for one plan, plus whether a write is permitted.

    ``conditions`` is always the three results in a stable order (blocking question, gating finding,
    negative verdict), so a caller renders a fixed table rather than discovering fields.

    ``refusals`` is every reason NOT to write, which is deliberately WIDER than "a condition holds":
    it also carries the precondition refusals (an absent field, an out-of-vocab field, a readiness
    that is not `no-go`). Empty ``refusals`` is the ONE state in which a write is permitted, and the
    write is then unconditionally to :data:`RECHECK_TARGET_READINESS`.
    """

    id6: str
    readiness: Optional[str]
    readiness_present: bool
    conditions: Tuple[ConditionResult, ...]
    refusals: Tuple[str, ...]

    @property
    def may_write(self) -> bool:
        """Whether the re-check is permitted to write. Empty refusals and nothing else."""
        return not self.refusals

    def holding(self) -> Tuple[ConditionResult, ...]:
        """Only the conditions that STILL HOLD, for a caller naming the surviving cause."""
        return tuple(c for c in self.conditions if c.holds)


C_BLOCKING_QUESTION = "unresolved-blocking-question"
C_GATING_FINDING = "unresolved-gating-finding"
C_NEGATIVE_VERDICT = "negative-review-verdict"


def recheck_conditions(
    repo_root, plan_path, plan_text: Optional[str] = None
) -> RecheckResult:
    """Recompute the three `no-go` conditions INDIVIDUALLY, composing the shipped predicates.

    THE THREE CONDITIONS ARE THE CONTRACT'S OWN, not new policy: `/plan-review` enumerates them
    (`.aw/system/workflows/plan-review/plan-review.md`, the readiness vocabulary) and this module
    already computes all three inside :func:`approval_refusals`. The gap this function closes is that
    nothing recomputed them AFTER the fact.

    IT FORKS NOTHING. Condition 1 is :func:`has_unresolved_blocking_question`, condition 2 is
    ``review_findings.subject_gating_blocks``, condition 3 is :func:`newest_verdict`; each is the
    shipped predicate :func:`approval_refusals` itself composes, called here rather than copied.
    The former anti-fork guard in ``tests/test_review_findings_gate.py`` was removed in ``80db6750c``
    under P16 (the file was deleted in ``19313eed``).

    CONDITION 1 IS BLOCKING-ONLY, AND THAT IS A DELIBERATE DEPARTURE recorded as the maintainer's
    2026-09-10 ruling on this plan's OQ-01: a NON-BLOCKING open question does NOT make a plan
    not-ready, because the `- Blocking:` flag exists precisely to record which questions must stop
    work and treating both kinds alike discards the distinction. Measured scale behind the ruling: 43
    of 104 pending plans carried ONLY non-blocking questions, so the contract's former literal
    wording ("any open question") was holding 43 plans for reasons their own authors judged
    non-stopping. The contract wording was amended in the same change (this plan's E-05), so the code
    and the document agree rather than drift.

    HOW THE OVERRIDABLE HALF IS CONSUMED, stated rather than inherited silently. :func:`approval_refusals`
    applies the STRICTER ``Status != "resolved"`` rule to open questions and exposes
    ``allow_open_questions`` to suppress exactly that half. This function calls
    :func:`has_unresolved_blocking_question` DIRECTLY for condition 1, which is the blocking-only test
    the ruling requires, and it does NOT consult ``allow_open_questions`` at all: there is no override
    here, because a re-check that could be told to ignore a blocking question would be a bypass of the
    very gate it is recomputing. A caller wanting to approve over a blocking question uses
    ``aw ipd set approved --allow-open-questions``, which records the override in the artifact.

    Never raises. An unreadable plan yields a refusal naming that, not an exception: this function is
    consulted to decide whether to WRITE, and a crash would strand the plan exactly as the stale field
    does.
    """
    path = Path(plan_path)
    if plan_text is None:
        try:
            plan_text = path.read_text(encoding="utf-8")
        except OSError as exc:
            return RecheckResult(
                id6="",
                readiness=None,
                readiness_present=False,
                conditions=(),
                refusals=(
                    "the plan file could not be read ({0}), so nothing was recomputed".format(
                        exc
                    ),
                ),
            )

    snap = _read_readiness_and_review(repo_root, path, plan_text)
    id6 = snap.id6 or ""

    # ---- Condition 1: an unresolved BLOCKING open question (unified v2 + legacy predicate).
    blocking_items = unresolved_blocking_questions(repo_root, path, plan_text)
    blocking = bool(blocking_items)
    if blocking:
        ids = _format_blocking_questions(blocking_items) or "OQ"
        c1_reason = (
            "an unresolved BLOCKING open question remains ({0}); `unresolved_blocking_questions` "
            "-> {1}".format(ids, len(blocking_items))
        )
    else:
        c1_reason = (
            "no unresolved BLOCKING open question; `unresolved_blocking_questions` -> empty "
            "(a NON-blocking open question is deliberately not counted, per the maintainer's "
            "2026-09-10 ruling on 39vic-bis53 OQ-01)"
        )
    c1 = ConditionResult(C_BLOCKING_QUESTION, blocking, c1_reason)

    # ---- Condition 2: an unresolved GATING finding in the TYPED review record.
    #
    # ABSENT REVIEW ARTIFACT IS SILENT, which is `subject_gating_blocks`'s documented contract and is
    # required for safety rather than laziness (only a minority of plans have a `.review.md`). A plan
    # with no review record therefore clears THIS condition, and the other two still apply.
    #
    # AN UNREADABLE REVIEW TREE IS A REFUSAL HERE, and that asymmetry with `approval_refusals` is
    # deliberate. There, a crashing review tree is swallowed because a crashing gate is a DISABLED
    # gate and swallowing it only makes the gate more permissive about refusing a human. Here the
    # output is a WRITE to an attestation field, so failing open would clear a plan on the strength of
    # an exception rather than on evidence. Fail closed instead.
    gating_blocks: Tuple = ()
    gating_error: Optional[str] = None
    if id6:
        try:
            from agent_workflows import review_findings as _rf

            gating_blocks = tuple(_rf.subject_gating_blocks(repo_root, id6))
        except Exception as exc:  # pragma: no cover - defensive
            gating_error = str(exc)
    if gating_error is not None:
        c2 = ConditionResult(
            C_GATING_FINDING,
            True,
            "the typed review artifact could not be evaluated ({0}); treated as HOLDING, because "
            "clearing a readiness on the strength of an exception would be fail-open".format(
                gating_error
            ),
        )
    elif not id6:
        c2 = ConditionResult(
            C_GATING_FINDING,
            True,
            "the plan carries no `- Id:` bullet, so no typed review record can be matched to it; "
            "treated as HOLDING, since an unidentifiable plan cannot be shown clear",
        )
    elif gating_blocks:
        c2 = ConditionResult(
            C_GATING_FINDING,
            True,
            "the typed review artifact records an unresolved gating finding: "
            + "; ".join(b.describe() for b in gating_blocks),
        )
    else:
        c2 = ConditionResult(
            C_GATING_FINDING,
            False,
            "no unresolved gating finding; `review_findings.subject_gating_blocks` -> empty "
            "(an ABSENT review artifact is silent by that predicate's documented contract)",
        )

    # ---- Condition 3: a NEGATIVE, ABSENT, or UNRECOGNIZED verdict in the newest REVIEW history record.
    polarity = snap.verdict_polarity
    entry = snap.reviewed_entry
    verdict_token = snap.verdict_token
    if polarity == NEGATIVE:
        c3 = ConditionResult(
            C_NEGATIVE_VERDICT,
            True,
            "the newest review record states a verdict that does not clear this plan; "
            "`newest_verdict` -> negative. Record: {0}".format(_one_line(entry)),
        )
    elif not entry or verdict_token is None or verdict_token not in VERDICTS:
        c3 = ConditionResult(
            C_NEGATIVE_VERDICT,
            True,
            "the newest review record carries no verdict token in `plan_readiness.VERDICTS` ({0}); "
            "failing closed rather than minting or omitting `verdict` (`45xew-rij49` 4.1a K2){1}".format(
                ", ".join(VERDICTS),
                ". Record: {0}".format(_one_line(entry)) if entry else "",
            ),
        )
    else:
        c3 = ConditionResult(
            C_NEGATIVE_VERDICT,
            False,
            "the newest review record's verdict is not negative; `newest_verdict` -> {0}".format(
                polarity
            ),
        )

    conditions = (c1, c2, c3)

    # ---- Preconditions on the FIELD ITSELF and DISPOSITION. These are refusals, not conditions:
    # they are reasons the re-check may not act at all, as distinct from reasons the plan is not ready.
    refusals: List[str] = []
    readiness = snap.readiness
    present = snap.readiness_present
    if readiness is None and not present:
        # ABSENT. Refuse rather than mint: absence means NO REVIEW RECORDED A SIGNAL, and writing one
        # here would be exactly the forgery `AGENTS.md` forbids. Absence is also a LEGITIMATE state
        # that `approval_refusals` falls back to prose for, so it is not a defect to repair.
        refusals.append(
            "the plan has NO `- Readiness:` field. A re-check RE-EVALUATES a recorded readiness; it "
            "does not mint one. Absence means no review recorded a signal, and writing a value here "
            "would assert a review that never happened."
        )
    elif readiness is None:
        # PRESENT but out-of-vocab. `read_readiness` normalizes that to None, matching its fail-closed
        # contract; refuse, mirroring `approval_refusals`'s treatment of a CORRUPT field.
        refusals.append(
            "a `- Readiness:` field is present but its value is not one of {0}. A CORRUPT readiness "
            "is not treated as an absent one: fix the field, then re-check.".format(
                ", ".join(sorted(_schema.READINESS_VALUES))
            )
        )
    elif readiness != RECHECK_SOURCE_READINESS:
        refusals.append(
            "the plan's readiness is `{0}`, not `{1}`. This verb only ever re-evaluates a `{1}`; it "
            "has no path that lowers or re-asserts a readiness.".format(
                readiness, RECHECK_SOURCE_READINESS
            )
        )

    # Precondition on DISPOSITION: a terminal plan's record is history.
    # Refusal beside the readiness-field refusals, not a fourth condition: disposition is a reason
    # the re-check may not act at all. Derived from the path's first component under the resolved
    # plans dir via `check_engine._plan_disposition` (lazy import avoids layering/cost overheads;
    # handles sharded archive paths and companion records roots). Normalized via `plans.normalize_status`.
    try:
        from agent_workflows import check_engine as _ce
        from agent_workflows import plans as _plans

        disp = _ce._plan_disposition(Path(repo_root), path)
    except Exception:
        disp = None
    if disp and _plans.normalize_status(disp) in _plans.TERMINAL:
        refusals.append(
            "the plan is in terminal disposition `{0}`; a terminal plan's record is history and may not be rewritten.".format(
                disp
            )
        )

    refusals.extend(c.reason for c in conditions if c.holds)

    return RecheckResult(
        id6=id6,
        readiness=readiness,
        readiness_present=present,
        conditions=conditions,
        refusals=tuple(refusals),
    )


#: The four `/plan-review` VERDICT tokens, which a re-check history entry must NOT contain.
#:
#: WHY THIS MATTERS MECHANICALLY: :func:`newest_verdict` scans history prose for exactly these tokens
#: and reads the NEWEST review record. A re-check entry containing one would either be read as a
#: review verdict itself or shadow the real review's, so the entry is checked against this tuple
#: before it is written and the assertion is pinned by a test.
REVIEW_VERDICT_TOKENS: Tuple[str, ...] = tuple(VERDICTS)

#: The finding ids a review record mentions, e.g. `PR-001..PR-008` or `PR-801`. Used to cite a review
#: by its FINDING SPAN rather than by quoting its text.
_FINDING_ID_RE = re.compile(r"\b([A-Z]{1,4}-\d{1,4})\b")


def cite_review_entry(entry: str) -> str:
    """A review record cited by its DATE and FINDING SPAN, carrying NO verdict token.

    QUOTING THE RECORD VERBATIM IS THE OBVIOUS WRONG IMPLEMENTATION, and it was the first one written
    here: a review record almost always states its verdict in its own message, so copying that message
    into the re-check entry imports the token, and :func:`newest_verdict` would then read the RE-CHECK
    as the newest review. The failure was caught by this plan's own V-03 assertion rather than in
    production, which is what that assertion exists for.

    So the citation is DERIVED, not copied: the record's date plus the span of finding ids it mentions,
    which is exactly what E-03 asks for ("its date and its finding span") and is enough for a reader to
    find the record being re-checked without re-running anything.

    Pure. Returns the empty string when nothing citable can be read.
    """
    if not entry:
        return ""
    m = _HISTORY_RECORD_PARTS_RE.match(entry.strip())
    if m is None:
        return ""
    date = m.group("date")
    ids = _FINDING_ID_RE.findall(m.group("msg") or "")
    # De-dupe preserving order, then state the SPAN rather than every id, so a 14-finding review cites
    # compactly and a reader still knows which rows were swept.
    seen: List[str] = []
    for i in ids:
        if i not in seen:
            seen.append(i)
    if not seen:
        return "the review of {0} (no finding ids stated in its record)".format(date)
    if len(seen) == 1:
        span = seen[0]
    else:
        span = "{0}..{1}".format(seen[0], seen[-1])
    return "the review of {0}, findings {1}".format(date, span)


def _format_recheck_history_message(
    result: RecheckResult,
    *,
    reviewed_entry: str = "",
    head: str = "",
) -> str:
    """Render the message body (after `- <date> readiness re-check (<actor>): `) for a re-check."""
    target_readiness = RECHECK_TARGET_READINESS
    parts: List[str] = [
        "`- Readiness:` CHANGED `{0}` -> `{1}`.".format(
            RECHECK_SOURCE_READINESS, target_readiness
        ),
        "THIS IS A RE-CHECK, NOT A REVIEW: no finding was re-derived and no plan content was "
        "re-critiqued.",
        "The three `no-go` conditions were RECOMPUTED with the shipped predicates and each was found "
        "clear:",
    ]
    clauses = []
    for cond in result.conditions:
        clauses.append("{0} -> clear ({1})".format(cond.name, cond.reason))
    parts.append("; ".join(clauses) + ".")
    # CITED BY DATE AND FINDING SPAN, NEVER QUOTED. A review record states its own verdict in its
    # message, so quoting it would import a verdict token and make `newest_verdict` read THIS entry as
    # the newest review. See `cite_review_entry`.
    citation = cite_review_entry(reviewed_entry)
    if citation:
        parts.append("RE-CHECKED REVIEW: {0}.".format(citation))
    if head:
        parts.append("Recomputed at HEAD `{0}`.".format(head))
    parts.append(
        "HUMAN APPROVAL IS STILL REQUIRED AND WAS NOT GIVEN: `{0}` means the plan awaits sign-off, "
        "and nothing here approves it or clears it to execute. Only a review may set `go`.".format(
            target_readiness
        )
    )
    return " ".join(parts)


def format_recheck_history_entry(
    result: RecheckResult,
    *,
    date: str,
    actor: str,
    reviewed_entry: str = "",
    head: str = "",
) -> str:
    """Render the `## Workflow history` record for a performed re-check, carrying its evidence.

    THE ENTRY IS THE ATTESTATION, so it names the three conditions it evaluated, states that each was
    found clear, and cites the review it re-checked. A reader must be able to tell a re-check from a
    review AT A GLANCE and audit the claim WITHOUT re-running anything, which is the standard a
    review's own verdict record meets.

    IT MUST NOT READ AS A REVIEW VERDICT. The entry is labelled ``readiness re-check`` in the record's
    status/workflow middle, which :func:`is_review_history_entry` does NOT classify as a review, and it
    contains none of :data:`REVIEW_VERDICT_TOKENS`, which :func:`newest_verdict` scans for. Both
    properties are asserted by this function's caller before the write and pinned by tests, so
    `newest_verdict` keeps resolving to the REVIEW's record rather than to this one.

    Pure: builds a string, touches no disk. ``reviewed_entry`` is the review record being re-checked;
    it is CITED by date and finding span via :func:`cite_review_entry` and never quoted, because a
    review states its verdict in its own message and copying that would import the token. ``head`` is
    the commit the recomputation was performed at.
    """
    msg_body = _format_recheck_history_message(
        result, reviewed_entry=reviewed_entry, head=head
    )
    return "- {0} readiness re-check ({1}): {2}".format(date, actor, msg_body)


def _extract_verdict_token(entry: str) -> Optional[str]:
    """Read the canonical `VERDICTS` token from a single history record line, or None."""
    if not entry:
        return None
    m_parts = _HISTORY_RECORD_PARTS_RE.match(entry.strip())
    verdict_msg = m_parts.group("msg") if m_parts else entry
    token, _ = classify_verdict(verdict_msg)
    return token


def _resolve_recheck_review_binding(
    repo_root: Path, id6: str
) -> Tuple[int, Optional[str]]:
    """Return `(round_num, review_ref)` from conforming review files inside `repo_root` or external reviews root."""
    if not id6:
        return 1, None
    try:
        from agent_workflows import artifact_core as _core
        from agent_workflows import project_context as _proj_ctx
        from agent_workflows import review_findings as _rf

        candidates = _rf.subject_review_records(repo_root, id6)
    except Exception:
        return 1, None
    resolved_root = repo_root.resolve()
    try:
        reviews_root: Optional[Path] = (
            _proj_ctx.project_records_dir(resolved_root) / "reviews"
        ).resolve()
    except Exception:
        reviews_root = None
    matched: Optional[Tuple[int, str]] = None
    for rev_path in candidates:
        try:
            doc = _rf.parse_review_file(rev_path)
        except Exception:
            continue
        if doc.diagnostics:
            continue
        try:
            resolved_rev = Path(rev_path).resolve()
            in_repo = (
                resolved_rev.is_relative_to(resolved_root)
                and resolved_rev != resolved_root
            )
            in_ext_reviews = (
                reviews_root is not None
                and resolved_rev.is_relative_to(reviews_root)
                and resolved_rev != reviews_root
            )
            if not (in_repo or in_ext_reviews):
                continue
            rel_posix = _core.repo_relative_posix(resolved_rev, resolved_root)
        except Exception:
            continue
        cur_round = doc.current_round()
        round_num = cur_round.number if cur_round is not None else 1
        matched = (round_num, rel_posix)
    if matched is not None:
        return matched
    return 1, None


def recheck_readiness(
    repo_root,
    plan_path,
    *,
    apply: bool = False,
    date: str,
    actor: str,
    head: str = "",
) -> Tuple[RecheckResult, Optional[str]]:
    """Recompute, and when permitted rewrite `no-go` -> `go-pending-approval` WITH its evidence.

    Returns ``(result, new_text)``. ``new_text`` is the amended plan text when a write is PERMITTED
    (whether or not ``apply`` wrote it, so a dry run can diff), and ``None`` when it is refused.

    THE WRITE TARGET IS PINNED, not merely documented. The value written is
    :data:`RECHECK_TARGET_READINESS` unconditionally: there is no parameter, no branch, and no caller
    input that can change it, so `go` is unreachable through this function by construction rather than
    by discipline. That matters because the field is read FIRST by the auto-approve predicate, making a
    silent widening the highest-consequence regression this area could carry.

    AN ASSERTION GUARDS THE ENTRY TOO, because the history record is the other half of the
    attestation: if the rendered entry ever contained a review verdict token, :func:`newest_verdict`
    would read this re-check as a review. That is checked here rather than trusted.
    """
    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _meta

    repo_root_path = Path(repo_root)
    path = Path(plan_path)
    result = recheck_conditions(repo_root_path, path)
    if not result.may_write:
        return result, None

    try:
        text = path.read_text(encoding="utf-8")
    except OSError:  # pragma: no cover - recheck_conditions already read it
        return result, None

    snap = _read_readiness_and_review(repo_root_path, path, text)
    reviewed_entry = snap.reviewed_entry
    verdict_token = snap.verdict_token
    resolved_date = (date or "").strip() or _core.utc_history_date()
    msg_body = _format_recheck_history_message(
        result, reviewed_entry=reviewed_entry, head=head
    )
    entry = format_recheck_history_entry(
        result,
        date=resolved_date,
        actor=actor,
        reviewed_entry=reviewed_entry,
        head=head,
    )
    # GUARD THE ENTRY, NOT JUST THE FIELD, because the history record is the other half of the
    # attestation: an entry `newest_verdict` could read as a review would forge the very verdict this
    # design refuses to write.
    #
    # THE GUARD USES THE CONSUMER'S OWN SCANNERS, NOT A SUBSTRING SEARCH, and that distinction is
    # measured rather than stylistic. A naive `"APPROVE" in entry.upper()` matched the word
    # "approves" inside this entry's own closing sentence ("nothing here approves it"), which is not a
    # verdict token at all: `_VERDICT_SCAN_RE` is word-bounded, so the consumer would never have read
    # it as one. Guarding on a stricter rule than the consumer applies produces false alarms on
    # correct output, which is how a guard gets deleted.
    assert classify_verdict(entry) == (None, None), (
        "a re-check history entry must state no /plan-review verdict token; `classify_verdict` read "
        + repr(classify_verdict(entry)[0])
    )
    assert not is_review_history_entry(entry), (
        "a re-check history entry must not be classified as a REVIEW record; its status/workflow "
        "middle must remain `readiness re-check`"
    )

    # Read RECHECK_TARGET_READINESS dynamically at call time (never caller input / baked literal).
    target_readiness = RECHECK_TARGET_READINESS
    id6 = result.id6 or None
    round_num, review_ref = _resolve_recheck_review_binding(repo_root_path, result.id6)
    event: dict[str, object] = {
        "op": "review",
        "review_kind": "gate",
        "round": round_num,
        "readiness": target_readiness,
        "message": msg_body,
    }
    if verdict_token is not None:
        event["verdict"] = verdict_token
    if review_ref is not None:
        event["review_ref"] = review_ref

    meta_ctx = _meta.legacy_context(repo_root_path)
    target_id6 = _meta.file_id6(path, id6)
    write_res = _meta.append(
        target_id6,
        [event],
        actor={"tool": "aw ipd recheck-readiness"},
        project_context=meta_ctx,
        dry_run=not apply,
    )
    if apply and not write_res.get("committed"):
        raise RuntimeError(
            str(write_res.get("error") or f"{path}: readiness re-check write failed")
        )
    if not apply:
        write_state = write_res.get("state")
    else:
        with _meta.ephemeral_if_uninitialized():
            write_state = _meta.read(
                target_id6,
                project_context=meta_ctx,
            )
    new_text = path.read_text(encoding="utf-8")
    # Guard the WRITE TARGET. Re-read the replayed state the log produces (the file carries only the
    # in-file mirror), so the assertion tests the OBSERVABLE value rather than the one we intended.
    _raw_written = (getattr(write_state, "fields", None) or {}).get("readiness")
    written = str(_raw_written).strip().lower() if _raw_written else None
    assert (
        written == target_readiness
    ), "the re-check may write ONLY {0}; refusing to write {1!r}".format(
        target_readiness, written
    )
    return result, new_text


# ------------------------------------------------------------------------------------------------
# Review staleness advisory (Set rereview, plan 45hes-hab67).
# ------------------------------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class ReviewStaleness:
    reasons: Tuple[str, ...]
    reviewed_commit: str
    question_ids: Tuple[str, ...] = ()


def _normalize_scope_paths_for_staleness(raw: Any) -> Tuple[bool, Tuple[str, ...]]:
    """Normalize a log or inline `scope_paths` value to `(is_grandfathered, sorted_paths)`."""
    if raw is None:
        return False, ()
    if isinstance(raw, str):
        joined = raw.strip()
    elif isinstance(raw, Sequence):
        joined = ", ".join(str(x).strip() for x in raw if str(x).strip())
    else:
        joined = str(raw).strip()
    if not joined:
        return False, ()
    paths, is_grandfathered, _errs = _schema.parse_scope_paths(joined)
    if is_grandfathered:
        return True, ()
    return False, tuple(sorted(paths))


def _extract_oq_states(text: str) -> Dict[str, Tuple[Optional[str], Optional[str]]]:
    """Map each ``### OQ-NN:`` heading id in ``text`` to ``(blocking, status)`` (lowercased)."""
    oqs: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
    for block in _open_question_blocks(text):
        m_head = _OQ_HEADING_RE.match(block[0].rstrip())
        if not m_head:
            continue
        oq_id = m_head.group(1)
        blk_val: Optional[str] = None
        st_val: Optional[str] = None
        for line in block[1:]:
            m = _OQ_FIELD_RE.match(line.strip())
            if not m:
                continue
            f = m.group(1).strip().lower()
            v = m.group(2).strip().lower()
            if f == "blocking" and blk_val is None:
                blk_val = v
            elif f == "status" and st_val is None:
                st_val = v
        oqs[oq_id] = (blk_val, st_val)
    return oqs


def review_contract_diff(
    reviewed_text: str,
    current_text: str,
    *,
    reviewed_scope_paths: Any = None,
    current_scope_paths: Any = None,
) -> Dict[str, Any]:
    """Compute a structured diff of the reviewed contract between baseline and current plan state.

    Pure; uses no external diff binary. Returns:
      - ``scope_paths_added`` / ``scope_paths_removed``: sorted ``Scope-Paths`` deltas (comparing
        ``reviewed_scope_paths`` and ``current_scope_paths`` via
        ``_normalize_scope_paths_for_staleness`` when provided, falling back to inline
        ``- Scope-Paths:`` parsed from text when omitted);
      - ``items_added`` / ``items_removed`` / ``items_changed``: ``E-*`` and ``V-*`` leaves paired
        by ``Leaf.ident`` (from ``ipd_lint.parse``) with their full action blocks (from
        ``ipd_lint.leaf_action_blocks``);
      - ``resolved_blocking_oqs``: sorted ids of blocking open questions that moved from ``open``
        to ``resolved``.
    """
    from agent_workflows import ipd_lint as _lint

    rev_doc = _lint.parse(reviewed_text or "")
    cur_doc = _lint.parse(current_text or "")

    raw_rev_sp = (
        reviewed_scope_paths
        if reviewed_scope_paths is not None
        else rev_doc.meta_fields.get(_schema.META_SCOPE_PATHS)
    )
    raw_cur_sp = (
        current_scope_paths
        if current_scope_paths is not None
        else cur_doc.meta_fields.get(_schema.META_SCOPE_PATHS)
    )
    rev_gf, rev_norm = _normalize_scope_paths_for_staleness(raw_rev_sp)
    cur_gf, cur_norm = _normalize_scope_paths_for_staleness(raw_cur_sp)
    if rev_gf or cur_gf:
        scope_paths_added: List[str] = []
        scope_paths_removed: List[str] = []
    else:
        rev_sp_set = set(rev_norm)
        cur_sp_set = set(cur_norm)
        scope_paths_added = sorted(cur_sp_set - rev_sp_set)
        scope_paths_removed = sorted(rev_sp_set - cur_sp_set)

    def _leaf_map(text: str, doc: Any) -> Dict[str, str]:
        out: Dict[str, str] = {}
        leaves = [lf for lf in doc.exec_leaves if lf.kind == "E"] + [
            lf for lf in doc.valid_leaves if lf.kind == "V"
        ]
        for lf in leaves:
            blocks = _lint.leaf_action_blocks(text, (lf,))
            out[lf.ident] = blocks[0] if blocks else ""
        return out

    rev_items = _leaf_map(reviewed_text or "", rev_doc)
    cur_items = _leaf_map(current_text or "", cur_doc)

    items_added = [
        {"id": ident, "new": cur_items[ident]}
        for ident in sorted(cur_items.keys() - rev_items.keys())
    ]
    items_removed = [
        {"id": ident, "old": rev_items[ident]}
        for ident in sorted(rev_items.keys() - cur_items.keys())
    ]
    items_changed = [
        {"id": ident, "old": rev_items[ident], "new": cur_items[ident]}
        for ident in sorted(rev_items.keys() & cur_items.keys())
        if rev_items[ident] != cur_items[ident]
    ]

    reviewed_oqs = _extract_oq_states(reviewed_text or "")
    current_oqs = _extract_oq_states(current_text or "")
    resolved_blocking_oqs = sorted(
        oq_id
        for oq_id, (blk_val, st_val) in reviewed_oqs.items()
        if blk_val == "yes"
        and st_val == "open"
        and current_oqs.get(oq_id, (None, None))[1] == "resolved"
    )

    return {
        "scope_paths_added": scope_paths_added,
        "scope_paths_removed": scope_paths_removed,
        "items_added": items_added,
        "items_removed": items_removed,
        "items_changed": items_changed,
        "resolved_blocking_oqs": resolved_blocking_oqs,
    }


def review_staleness_from_texts(
    reviewed_text: str,
    current_text: str,
    reviewed_commit: str,
    *,
    reviewed_scope_paths: Any = None,
    current_scope_paths: Any = None,
    reviewed_state: Any = None,
    current_state: Any = None,
) -> Optional[ReviewStaleness]:
    """Determine whether review may be stale by comparing reviewed blob to current text.

    Pure. Evaluates:
    (a) answered-blocking-question: any ### OQ-NN block that read `Blocking: yes` and `Status: open`
        in reviewed_text and reads `Status: resolved` in current_text;
    (b) substantive-edit: `ipd_lifecycle.frozen_region_digest` differs between reviewed and current,
        or normalized non-grandfathered `reviewed_scope_paths` and `current_scope_paths` differ.
        Each side's digest is computed with that side's metadata state (`reviewed_state` and
        `current_state`), because a migrated plan's `Scope-Paths` exist only in its metadata log.

    Returns None when neither reason holds.
    """
    scope_paths_differ = False
    if reviewed_scope_paths is not None or current_scope_paths is not None:
        rev_gf, rev_norm = _normalize_scope_paths_for_staleness(reviewed_scope_paths)
        cur_gf, cur_norm = _normalize_scope_paths_for_staleness(current_scope_paths)
        if not rev_gf and not cur_gf and rev_norm != cur_norm:
            scope_paths_differ = True

    states_may_differ = reviewed_state is not current_state
    if (
        reviewed_text == current_text
        and not scope_paths_differ
        and not states_may_differ
    ):
        return None
    reviewed_oqs = _extract_oq_states(reviewed_text)
    current_oqs = _extract_oq_states(current_text)

    answered_blocking_oqs: List[str] = []
    for oq_id, (blk_val, st_val) in reviewed_oqs.items():
        if blk_val == "yes" and st_val == "open":
            cur_blk, cur_st = current_oqs.get(oq_id, (None, None))
            if cur_st == "resolved":
                answered_blocking_oqs.append(oq_id)

    from agent_workflows import ipd_lifecycle as _lifecycle

    substantive_edit = scope_paths_differ
    if not substantive_edit and (reviewed_text != current_text or states_may_differ):
        try:
            if _lifecycle.frozen_region_digest(
                reviewed_text, state=reviewed_state
            ) != _lifecycle.frozen_region_digest(current_text, state=current_state):
                substantive_edit = True
        except Exception:
            pass

    reasons: List[str] = []
    if answered_blocking_oqs:
        reasons.append("answered-blocking-question")
    if substantive_edit:
        reasons.append("substantive-edit")

    if not reasons:
        return None

    return ReviewStaleness(
        reasons=tuple(reasons),
        reviewed_commit=reviewed_commit,
        question_ids=tuple(answered_blocking_oqs),
    )


_HEX_SHA_RE = re.compile(r"\A(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})\Z")
_MAX_SYMREF_DEPTH = 16

_STALENESS_CACHE: Dict[Tuple[Any, ...], Optional[ReviewStaleness]] = {}
_SEEN_STALENESS_REPOS: Set[Path] = set()
_STALENESS_CLEAR_GEN: int = 0
_CLEARED_REPOS_AT_GEN: Dict[Path, int] = {}


def _lookup_packed_ref(packed_refs_path: Path, ref_name: str) -> Optional[str]:
    """Look up ``ref_name`` in a git ``packed-refs`` file; return lowercase hex SHA or None."""
    try:
        if not packed_refs_path.is_file():
            return None
        text = packed_refs_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.startswith("^"):
            continue
        parts = s.split()
        if len(parts) >= 2 and parts[1] == ref_name and _HEX_SHA_RE.match(parts[0]):
            return parts[0].lower()
    return None


def _resolve_head_sha(repo_root: Path) -> Optional[str]:
    """Resolve the current Git ``HEAD`` commit SHA (40- or 64-hex) for ``repo_root``.

    Reads ``.git/HEAD`` directly (reusing relative-safe ``gitdir:`` and ``commondir`` resolution
    plus ``packed-refs`` and bounded symbolic-ref traversal) to avoid spawning git in the common
    case. Falls back to ``git rev-parse HEAD`` when direct ref parsing does not resolve (for
    example, reftable storage or a repository subdirectory). Returns ``None`` for non-git
    directories or an unborn ``HEAD``.
    """
    from agent_workflows import artifact_core as _core

    repo_root_path = Path(repo_root)
    dot_git = repo_root_path / ".git"
    try:
        has_dot_git = dot_git.exists()
    except OSError:
        has_dot_git = False

    if has_dot_git:
        git_dir, common_dir = _core._resolve_git_metadata_dirs(repo_root_path)
        head_file = git_dir / "HEAD"
        try:
            if head_file.is_file():
                raw = head_file.read_text(encoding="utf-8", errors="replace").strip()
                seen_refs: Set[str] = set()
                for _ in range(_MAX_SYMREF_DEPTH):
                    if _HEX_SHA_RE.match(raw):
                        return raw.lower()
                    if not raw.startswith("ref:"):
                        break
                    ref_name = raw[len("ref:") :].strip()
                    if not ref_name or ref_name in seen_refs:
                        break
                    ref_rel = Path(ref_name)
                    if ref_rel.is_absolute() or ".." in ref_rel.parts:
                        break
                    seen_refs.add(ref_name)
                    ref_val: Optional[str] = None
                    for base_dir in (git_dir, common_dir):
                        cand_ref = base_dir / ref_rel
                        if cand_ref.is_file():
                            ref_val = cand_ref.read_text(
                                encoding="utf-8", errors="replace"
                            ).strip()
                            break
                    if ref_val is not None:
                        raw = ref_val
                        continue
                    packed_sha = _lookup_packed_ref(
                        common_dir / "packed-refs", ref_name
                    )
                    if packed_sha is None and git_dir != common_dir:
                        packed_sha = _lookup_packed_ref(
                            git_dir / "packed-refs", ref_name
                        )
                    if packed_sha is not None:
                        return packed_sha
                    break
        except OSError:
            pass

    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root_path,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    out = proc.stdout.strip()
    if _HEX_SHA_RE.match(out):
        return out.lower()
    return None


def _encode_staleness_cache_row(
    rel_posix: str,
    head_sha: str,
    plan_mtime_ns: int,
    plan_size: int,
    log_mtime_ns: int,
    log_size: int,
    stale: Optional[ReviewStaleness],
) -> Dict[str, Any]:
    """Serialize a ``ReviewStaleness`` verdict (or ``None``) for ``review_staleness_cache``."""
    if stale is None:
        return {
            "rel_posix": rel_posix,
            "head_sha": head_sha,
            "plan_mtime_ns": plan_mtime_ns,
            "plan_size": plan_size,
            "log_mtime_ns": log_mtime_ns,
            "log_size": log_size,
            "reviewed_commit": None,
            "reasons_json": "[]",
            "question_ids_json": "[]",
        }
    return {
        "rel_posix": rel_posix,
        "head_sha": head_sha,
        "plan_mtime_ns": plan_mtime_ns,
        "plan_size": plan_size,
        "log_mtime_ns": log_mtime_ns,
        "log_size": log_size,
        "reviewed_commit": stale.reviewed_commit,
        "reasons_json": json.dumps(list(stale.reasons)),
        "question_ids_json": json.dumps(list(stale.question_ids)),
    }


def _decode_staleness_cache_row(
    row: Mapping[str, Any],
) -> Tuple[bool, Optional[ReviewStaleness]]:
    """Deserialize a ``review_staleness_cache`` row; return ``(valid, staleness_or_none)``."""
    try:
        reasons_raw = json.loads(row["reasons_json"])
        qids_raw = json.loads(row["question_ids_json"])
    except (KeyError, TypeError, ValueError):
        return False, None
    if not isinstance(reasons_raw, list) or not isinstance(qids_raw, list):
        return False, None
    if not all(isinstance(x, str) for x in reasons_raw) or not all(
        isinstance(x, str) for x in qids_raw
    ):
        return False, None
    rev_commit = row.get("reviewed_commit")
    if rev_commit is None:
        if reasons_raw or qids_raw:
            return False, None
        return True, None
    if not isinstance(rev_commit, str) or not rev_commit or not reasons_raw:
        return False, None
    return True, ReviewStaleness(
        reasons=tuple(reasons_raw),
        reviewed_commit=rev_commit,
        question_ids=tuple(qids_raw),
    )


_LEGACY_HUMAN_APPROVAL_HIST_RE = re.compile(
    r"^- \d{4}-\d{2}-\d{2} (?:approved|same-status) \([^)]*--by-human[^)]*\):"
)


def _parse_touched_plans_git_log(
    stdout: str,
    plan_set: Mapping[str, Any] | Set[str],
    log_rel_to_plan: Mapping[str, str],
) -> Set[str]:
    """Return every candidate plan path touched (directly or via companion log) in a ``git log`` walk."""
    touched: Set[str] = set()
    target_count = len(plan_set)
    for section in stdout.split("\x01")[1:]:
        lines = section.splitlines()
        if not lines:
            continue
        if "\x00" not in lines[0]:
            continue
        for raw_line in lines[1:]:
            f = raw_line.strip()
            if not f:
                continue
            target_rel = f if f in plan_set else log_rel_to_plan.get(f)
            if target_rel:
                touched.add(target_rel)
        if len(touched) == target_count:
            break
    return touched


def _parse_baseline_candidates_git_log(
    stdout: str,
    candidate_map: Mapping[str, "_StalenessEvalTarget"],
    log_rel_to_plan: Mapping[str, str],
) -> Tuple[Dict[str, str], Dict[str, List[str]], Dict[str, List[str]]]:
    """Walk one subject-agnostic ``git log`` to collect each plan's baseline candidates.

    Collects all paths touched by each commit before classifying plans in that commit so a
    commit touching both a plan file and its companion metadata log is never misclassified as
    a plan-only commit. For each plan in ``candidate_map``:
      - Records the newest commit touching the plan or its companion log whose subject starts
        with ``plan-review:`` in ``plan_review_commits[rel]``.
      - Records strictly newer commits (in newest-first order) that modified ``target.log_rel``
        (or ``rel`` for legacy plans where ``target.log_rel is None``) in
        ``approval_candidates[rel]``.
      - For plans whose ``target.log_rel`` is set, records non-``plan-review:`` commits newer
        than the latest ``plan-review:`` commit that modified ``rel`` without modifying
        ``target.log_rel`` in ``legacy_candidates[rel]`` (newest-first). When at least one
        ``target.log_rel`` commit was collected, keeps only plan-only commits strictly older
        than the oldest collected ``target.log_rel`` commit. When no ``target.log_rel`` commit
        was collected, drops plan-only commits if the ``plan-review:`` commit itself touched
        ``target.log_rel``, and keeps them otherwise so an uncommitted migration can still find
        a pre-migration approval.
      - Stops collecting for a plan once its latest ``plan-review:`` commit is seen, and stops
        the walk early once every candidate plan has found one.
      - Discards collected approval and legacy commits for any plan with no ``plan-review:``
        commit in its history (an approval never creates a baseline on its own).
    """
    plan_review_commits: Dict[str, str] = {}
    approval_candidates: Dict[str, List[str]] = {}
    legacy_candidates: Dict[str, List[str]] = {}
    pr_touched_log: Set[str] = set()
    target_count = len(candidate_map)
    for section in stdout.split("\x01")[1:]:
        lines = section.splitlines()
        if not lines:
            continue
        header = lines[0]
        if "\x00" not in header:
            continue
        sha, subject = header.split("\x00", 1)
        is_plan_review = subject.startswith("plan-review:")
        touched_paths: Set[str] = {
            raw_line.strip() for raw_line in lines[1:] if raw_line.strip()
        }
        touched_plans: Set[str] = set()
        for f in touched_paths:
            if f in candidate_map:
                touched_plans.add(f)
            elif f in log_rel_to_plan:
                touched_plans.add(log_rel_to_plan[f])
        for target_rel in touched_plans:
            if target_rel in plan_review_commits:
                continue
            target = candidate_map[target_rel]
            if is_plan_review:
                plan_review_commits[target_rel] = sha
                if target.log_rel is not None and target.log_rel in touched_paths:
                    pr_touched_log.add(target_rel)
            elif target.log_rel is None:
                approval_candidates.setdefault(target_rel, []).append(sha)
            elif target.log_rel in touched_paths:
                approval_candidates.setdefault(target_rel, []).append(sha)
                # Keep only plan-only commits strictly older than the oldest log commit.
                legacy_candidates.pop(target_rel, None)
            elif target_rel in touched_paths:
                legacy_candidates.setdefault(target_rel, []).append(sha)
        if len(plan_review_commits) == target_count:
            break
    # Discard candidate commits for plans with no plan-review: commit in history.
    filtered_approvals = {
        rel: shas
        for rel, shas in approval_candidates.items()
        if rel in plan_review_commits
    }
    filtered_legacy = {
        rel: shas
        for rel, shas in legacy_candidates.items()
        if rel in plan_review_commits
        and shas
        and (rel in filtered_approvals or rel not in pr_touched_log)
    }
    return plan_review_commits, filtered_approvals, filtered_legacy


def _batch_read_git_blobs(
    repo_root_path: Path, specs: Sequence[Tuple[str, str]]
) -> Optional[Dict[Tuple[str, str], Optional[str]]]:
    """Read deduplicated ``(sha, path)`` git blobs in a single ``git cat-file --batch`` call."""
    unique_specs: List[Tuple[str, str]] = []
    seen: Set[Tuple[str, str]] = set()
    for spec in specs:
        if spec not in seen:
            seen.add(spec)
            unique_specs.append(spec)
    if not unique_specs:
        return {}
    batch_input = "".join(f"{sha}:{path}\n" for sha, path in unique_specs)
    proc = subprocess.Popen(
        ["git", "cat-file", "--batch"],
        cwd=repo_root_path,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    stdout_bytes, _ = proc.communicate(batch_input.encode("utf-8"))
    if proc.returncode != 0:
        return None
    out: Dict[Tuple[str, str], Optional[str]] = {}
    stream = stdout_bytes
    idx = 0
    for spec in unique_specs:
        newline_pos = stream.find(b"\n", idx)
        if newline_pos == -1:
            break
        header_line = stream[idx:newline_pos].decode("utf-8", errors="replace")
        idx = newline_pos + 1
        if header_line.endswith(" missing"):
            out[spec] = None
            continue
        parts = header_line.split()
        if len(parts) >= 3 and parts[1] == "blob":
            size = int(parts[2])
            blob_bytes = stream[idx : idx + size]
            idx += size
            if idx < len(stream) and stream[idx : idx + 1] == b"\n":
                idx += 1
            out[spec] = (
                blob_bytes.decode("utf-8", errors="replace")
                .replace("\r\n", "\n")
                .replace("\r", "\n")
            )
        else:
            out[spec] = None
    return out


def _qualifying_human_approval_from_log_blob(
    id6: str, raw_log: str, *, records_root: Optional[Path] = None
) -> Tuple[bool, Optional[Any]]:
    """Whether a committed metadata-v2 log blob's final append group is a ``--by-human`` approval.

    Returns ``(True, replayed_state)`` iff the log replays to status ``approved`` and its final
    ``append`` group (all events sharing the final event's ``append`` sequence number) carries
    ``"by_human": True`` and contains either ``op == "transition"`` with ``to == "approved"`` or
    ``op == "note"`` (a same-status re-affirmation).
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import check_engine as _ce

    try:
        lines = [
            ln
            for ln in raw_log.replace("\r\n", "\n").splitlines(keepends=True)
            if ln.strip()
        ]
        if not lines:
            return False, None
        events = [_meta.decode_line(ln) for ln in lines]
        state, _, _, _ = _meta.replay(id6, "ipd", events, records_root=records_root)
    except Exception:
        return False, None

    if _ce._plan_status_from_state(state) != "approved":
        return False, None

    events.sort(key=lambda e: e["seq"])
    final_append = events[-1].get("append")
    final_group = [e for e in events if e.get("append") == final_append]
    if not final_group:
        return False, None
    if not all(e.get("by_human") is True for e in final_group):
        return False, None
    has_qualifying_op = any(
        (
            e.get("op") == "transition"
            and str(e.get("to") or "").strip().lower() == "approved"
        )
        or e.get("op") == "note"
        for e in final_group
    )
    if not has_qualifying_op:
        return False, None
    return True, state


def _newest_legacy_history_record(raw_text: Optional[str]) -> Optional[str]:
    """Return the newest ``## Workflow history`` record in legacy plan text, or None."""
    if not raw_text:
        return None
    from agent_workflows import artifact_meta as _meta

    try:
        return _meta._newest_history_record(_meta.history_records(raw_text).records)
    except Exception:
        return None


def _qualifying_human_approval_from_legacy_blob(
    raw_text: str, newest_record: Optional[str] = None
) -> bool:
    """Whether a committed legacy bullet-format plan blob is a ``--by-human`` approval."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import check_engine as _ce

    try:
        cand_state = _meta.read_text(raw_text, record_type="ipd")
        if _ce._plan_status_from_state(cand_state) != "approved":
            return False
        newest = (
            newest_record
            if newest_record is not None
            else _newest_legacy_history_record(raw_text)
        )
        return bool(newest and _LEGACY_HUMAN_APPROVAL_HIST_RE.match(newest))
    except Exception:
        return False


class _StalenessPlanInput(NamedTuple):
    """Stat snapshot for one caller-supplied plan path prior to cache/metadata resolution."""

    rel_posix: str
    out_key: str
    abs_path: Path
    plan_records_root: Path
    plan_mtime_ns: int
    plan_size: int
    log_mtime_ns: int
    log_size: int
    has_log: bool
    cand_id6: Optional[str]
    log_path: Optional[Path]
    log_rel: Optional[str]
    cache_key: Tuple[Any, ...]


class _StalenessEvalTarget(NamedTuple):
    """True review-staleness candidate that requires git history and blob comparison."""

    out_key: str
    abs_path: Path
    plan_records_root: Path
    text: str
    plan_mtime_ns: int
    plan_size: int
    log_mtime_ns: int
    log_size: int
    cache_key: Tuple[Any, ...]
    log_id6: Optional[str]
    cur_log_state: Optional[Any]
    log_rel: Optional[str]


def clear_review_staleness_cache(repo_root: Optional[Path | str] = None) -> None:
    """Clear in-memory and persistent ``review_staleness_cache`` entries.

    When ``repo_root`` is supplied, clears the in-memory cache and deletes persistent SQLite
    rows for that repository. When called with no arguments (backward-compatible signature),
    clears the in-memory cache, clears persistent rows for all repositories previously seen in
    this process, and increments ``_STALENESS_CLEAR_GEN`` so the next ``review_staleness_index``
    call for any repository clears pre-existing SQLite rows once (including across processes).
    """
    global _STALENESS_CLEAR_GEN
    from agent_workflows import artifact_meta as _meta

    _STALENESS_CACHE.clear()
    if repo_root is not None:
        resolved = Path(repo_root).resolve()
        with contextlib.suppress(Exception):
            _meta.clear_review_staleness_cache_rows(
                project_context=_meta.legacy_context(resolved)
            )
        _CLEARED_REPOS_AT_GEN[resolved] = _STALENESS_CLEAR_GEN
        return

    for seen_repo in list(_SEEN_STALENESS_REPOS):
        with contextlib.suppress(Exception):
            _meta.clear_review_staleness_cache_rows(
                project_context=_meta.legacy_context(seen_repo)
            )
    _SEEN_STALENESS_REPOS.clear()
    _STALENESS_CLEAR_GEN += 1
    _CLEARED_REPOS_AT_GEN.clear()


def review_staleness_index(
    repo_root: Path | str, plan_paths: Sequence[Path | str]
) -> Dict[str, ReviewStaleness]:
    """Bulk-resolve review staleness for candidates among ``plan_paths``.

    Processes strictly the caller-supplied ``plan_paths``. The staleness baseline for each
    ``reviewed``/``approved``/``auto-approved`` plan is the newest of:
      (a) the latest commit touching the plan or its companion metadata log whose subject starts
          with ``plan-review:``; or
      (b) any strictly newer committed ``--by-human`` approval or same-status re-affirmation
          commit (subject-agnostic: for metadata-v2 plans, a commit modifying the companion log
          whose replayed status is ``approved`` and whose final ``append`` group carries
          ``"by_human": True`` with ``transition(to="approved")`` or ``note``, or a pre-log
          commit committed before the plan had a metadata log whose legacy plan text has status
          ``approved`` and a newest ``## Workflow history`` record matching
          ``approved|same-status (...--by-human...)``; for legacy bullet-format plans, a commit
          modifying the plan with that legacy history record).
    Each comparison passes both the baseline's metadata state (or ``None`` when the baseline
    predates the metadata log) and the plan's current metadata state into
    :func:`review_staleness_from_texts`, so a metadata migration alone never reports a
    substantive edit. A plan with no ``plan-review:`` commit in its history stays silent (an
    approval alone never creates a baseline), and an uncommitted approval does not clear
    staleness until committed.

    Keys both in-memory ``_STALENESS_CACHE`` and SQLite ``review_staleness_cache`` by
    ``(head_sha, plan_mtime_ns, plan_size, log_mtime_ns, log_size)`` so warm hits perform zero
    Markdown reads and zero ``git log`` / ``git cat-file`` subprocesses. When ``HEAD`` advances
    on a verified ancestor commit while plan and companion-log stats are unchanged, runs a
    subject-agnostic incremental ``git log <prev_head>..HEAD`` check over the plan and
    companion-log paths so committing an already-cached approval under any commit subject
    invalidates the cached verdict, while untouched plans reuse cached verdicts. On cold misses in
    metadata-v2 repositories, batch-queries ``artifact_meta.query(type="ipd", id6s=...)`` to
    skip non-candidate statuses without reading Markdown files, then executes one subject-agnostic
    ``git log`` walk and one ``git cat-file --batch`` call.

    Returns a dict mapping repo-relative POSIX paths to ``ReviewStaleness``.
    Never raises: any git error, unborn ``HEAD``, or non-git environment yields an empty dict.
    """
    if not plan_paths:
        return {}
    try:
        from agent_workflows import artifact_core as _core
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import artifact_naming as _naming
        from agent_workflows import attention as _att
        from agent_workflows import check_engine as _ce
        from agent_workflows import project_context as _proj_ctx

        repo_root_path = Path(repo_root).resolve()
        ctx = _meta.legacy_context(repo_root_path)
        records_root = Path(ctx.logical_roots["records"]).resolve()

        if _CLEARED_REPOS_AT_GEN.get(repo_root_path, 0) < _STALENESS_CLEAR_GEN:
            _meta.clear_review_staleness_cache_rows(project_context=ctx)
            _CLEARED_REPOS_AT_GEN[repo_root_path] = _STALENESS_CLEAR_GEN
        _SEEN_STALENESS_REPOS.add(repo_root_path)

        def _plan_records_root_for(abs_p: Path) -> Path:
            for anc in abs_p.parents:
                if anc.name == "plans" and (anc.parent / "meta").is_dir():
                    return anc.parent.resolve()
            return records_root

        # Partition inputs by enclosing record_git_root (skipping unversioned roots such as ~/.aw/).
        buckets: Dict[Path, List[Tuple[Path, str, str, Path]]] = {}
        for raw_path in plan_paths:
            try:
                abs_path = _att.resolve_logical_record_path(
                    repo_root_path, raw_path, records_root=records_root
                )
            except (OSError, ValueError):
                continue
            git_root = _proj_ctx.record_git_root(abs_path)
            if git_root is None:
                continue
            git_root_res = git_root.resolve()
            try:
                git_rel = abs_path.relative_to(git_root_res).as_posix()
            except ValueError:
                continue
            out_key = _core.repo_relative_posix(abs_path, repo_root_path)
            plan_rr = _plan_records_root_for(abs_path)
            buckets.setdefault(git_root_res, []).append(
                (abs_path, git_rel, out_key, plan_rr)
            )

        if not buckets:
            return {}

        results: Dict[str, ReviewStaleness] = {}
        rows_to_persist: List[Dict[str, Any]] = []

        for git_root_res, bucket_entries in buckets.items():
            head_sha = _resolve_head_sha(git_root_res)
            if head_sha is None:
                continue

            mem_misses: Dict[str, _StalenessPlanInput] = {}
            for abs_path, git_rel, out_key, plan_rr in bucket_entries:
                try:
                    st = abs_path.stat()
                except OSError:
                    continue

                cand_id6: Optional[str] = None
                parts = _naming.identity_parts(abs_path.name)
                if parts and parts[3]:
                    cand_id6 = parts[3]

                log_path = (
                    (plan_rr / "meta" / f"{cand_id6}.jsonl") if cand_id6 else None
                )
                log_rel: Optional[str] = None
                if log_path is not None:
                    try:
                        lst = log_path.stat()
                        log_sig = (lst.st_mtime_ns, lst.st_size)
                        has_log = True
                        try:
                            log_rel = (
                                log_path.resolve().relative_to(git_root_res).as_posix()
                            )
                        except ValueError:
                            log_rel = None
                    except OSError:
                        log_sig = (0, 0)
                        has_log = False
                else:
                    log_sig = (0, 0)
                    has_log = False

                cache_key: Tuple[Any, ...] = (
                    git_root_res,
                    git_rel,
                    head_sha,
                    st.st_mtime_ns,
                    st.st_size,
                    log_sig[0],
                    log_sig[1],
                )
                if cache_key in _STALENESS_CACHE:
                    cached = _STALENESS_CACHE[cache_key]
                    if cached is not None:
                        results[out_key] = cached
                    continue

                mem_misses[git_rel] = _StalenessPlanInput(
                    rel_posix=git_rel,
                    out_key=out_key,
                    abs_path=abs_path,
                    plan_records_root=plan_rr,
                    plan_mtime_ns=st.st_mtime_ns,
                    plan_size=st.st_size,
                    log_mtime_ns=log_sig[0],
                    log_size=log_sig[1],
                    has_log=has_log,
                    cand_id6=cand_id6,
                    log_path=log_path,
                    log_rel=log_rel,
                    cache_key=cache_key,
                )

            if not mem_misses:
                continue

            persisted = _meta.read_review_staleness_cache(
                [m.out_key for m in mem_misses.values()], project_context=ctx
            )

            head_moved_groups: Dict[
                str, List[Tuple[_StalenessPlanInput, Optional[ReviewStaleness]]]
            ] = {}
            cold_misses: List[_StalenessPlanInput] = []

            for miss in mem_misses.values():
                row = persisted.get(miss.out_key)
                if row is not None and (
                    row.get("plan_mtime_ns"),
                    row.get("plan_size"),
                    row.get("log_mtime_ns"),
                    row.get("log_size"),
                ) == (
                    miss.plan_mtime_ns,
                    miss.plan_size,
                    miss.log_mtime_ns,
                    miss.log_size,
                ):
                    ok, decoded = _decode_staleness_cache_row(row)
                    if not ok:
                        cold_misses.append(miss)
                        continue
                    row_head = str(row.get("head_sha") or "").strip().lower()
                    if row_head == head_sha:
                        _STALENESS_CACHE[miss.cache_key] = decoded
                        if decoded is not None:
                            results[miss.out_key] = decoded
                        continue
                    if _HEX_SHA_RE.match(row_head):
                        head_moved_groups.setdefault(row_head, []).append(
                            (miss, decoded)
                        )
                        continue
                cold_misses.append(miss)

            for prev_head_sha, group_items in head_moved_groups.items():
                anc_proc = subprocess.run(
                    ["git", "merge-base", "--is-ancestor", prev_head_sha, head_sha],
                    cwd=git_root_res,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    check=False,
                )
                if anc_proc.returncode != 0:
                    cold_misses.extend(m for m, _ in group_items)
                    continue

                group_plan_set: Set[str] = set()
                group_log_to_plan: Dict[str, str] = {}
                inc_query_paths: List[str] = []
                for miss, _ in group_items:
                    group_plan_set.add(miss.rel_posix)
                    inc_query_paths.append(miss.rel_posix)
                    if miss.log_rel and miss.log_rel not in group_log_to_plan:
                        group_log_to_plan[miss.log_rel] = miss.rel_posix
                inc_query_paths.extend(
                    lr for lr in group_log_to_plan if lr not in group_plan_set
                )

                inc_cmd = [
                    "git",
                    "log",
                    "--format=%x01%H%x00%s",
                    "--name-only",
                    f"{prev_head_sha}..{head_sha}",
                    "--",
                ] + inc_query_paths
                inc_proc = subprocess.run(
                    inc_cmd,
                    cwd=git_root_res,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    check=False,
                )
                if inc_proc.returncode != 0:
                    cold_misses.extend(m for m, _ in group_items)
                    continue

                touched = _parse_touched_plans_git_log(
                    inc_proc.stdout, group_plan_set, group_log_to_plan
                )
                for miss, decoded in group_items:
                    if miss.rel_posix in touched:
                        cold_misses.append(miss)
                    else:
                        _STALENESS_CACHE[miss.cache_key] = decoded
                        if decoded is not None:
                            results[miss.out_key] = decoded
                        rows_to_persist.append(
                            _encode_staleness_cache_row(
                                miss.out_key,
                                head_sha,
                                miss.plan_mtime_ns,
                                miss.plan_size,
                                miss.log_mtime_ns,
                                miss.log_size,
                                decoded,
                            )
                        )

            if not cold_misses:
                continue

            candidate_map: Dict[str, _StalenessEvalTarget] = {}
            log_rel_to_plan: Dict[str, str] = {}

            def _ctx_for_records_root(rr: Path) -> Any:
                if rr == records_root:
                    return ctx
                return type(
                    "LegacyContext",
                    (),
                    {
                        "logical_roots": {
                            "records": str(rr),
                            "state": ctx.logical_roots["state"],
                        },
                        "repo_root": repo_root_path,
                    },
                )()

            with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
                queried_states: Dict[Tuple[Path, str], Any] = {}
                ids_by_rr: Dict[Path, List[str]] = {}
                for m in cold_misses:
                    if (
                        m.has_log
                        and m.cand_id6
                        and (m.plan_records_root / "meta").is_dir()
                    ):
                        ids_by_rr.setdefault(m.plan_records_root, []).append(m.cand_id6)
                for rr, rr_id6s in ids_by_rr.items():
                    try:
                        qres = _meta.query(
                            type="ipd",
                            id6s=rr_id6s,
                            project_context=_ctx_for_records_root(rr),
                            include_fields=True,
                        )
                        for st_row in qres.rows:
                            if st_row.id6:
                                queried_states[(rr, st_row.id6)] = st_row
                    except Exception:
                        pass

                for miss in cold_misses:
                    qkey = (
                        (miss.plan_records_root, miss.cand_id6)
                        if miss.cand_id6
                        else None
                    )
                    if miss.has_log and qkey is not None and qkey in queried_states:
                        cur_state = queried_states[qkey]
                        status = _ce._plan_status_from_state(cur_state)
                        if status not in ("reviewed", "approved", "auto-approved"):
                            _STALENESS_CACHE[miss.cache_key] = None
                            rows_to_persist.append(
                                _encode_staleness_cache_row(
                                    miss.out_key,
                                    head_sha,
                                    miss.plan_mtime_ns,
                                    miss.plan_size,
                                    miss.log_mtime_ns,
                                    miss.log_size,
                                    None,
                                )
                            )
                            continue
                        try:
                            text = miss.abs_path.read_text(encoding="utf-8")
                        except OSError:
                            continue
                        candidate_map[miss.rel_posix] = _StalenessEvalTarget(
                            out_key=miss.out_key,
                            abs_path=miss.abs_path,
                            plan_records_root=miss.plan_records_root,
                            text=text,
                            plan_mtime_ns=miss.plan_mtime_ns,
                            plan_size=miss.plan_size,
                            log_mtime_ns=miss.log_mtime_ns,
                            log_size=miss.log_size,
                            cache_key=miss.cache_key,
                            log_id6=miss.cand_id6,
                            cur_log_state=cur_state,
                            log_rel=miss.log_rel,
                        )
                        if miss.log_rel:
                            log_rel_to_plan[miss.log_rel] = miss.rel_posix
                        continue

                    try:
                        text = miss.abs_path.read_text(encoding="utf-8")
                    except OSError:
                        continue

                    cand_id6 = miss.cand_id6
                    has_log = miss.has_log
                    log_path = miss.log_path
                    log_sig = (miss.log_mtime_ns, miss.log_size)
                    log_rel = miss.log_rel
                    cache_key = miss.cache_key

                    if not cand_id6:
                        cand_id6 = _meta.read_mirror_id6(text) or _meta.read_loose_id(
                            text
                        )
                        if cand_id6:
                            log_path = (
                                miss.plan_records_root / "meta" / f"{cand_id6}.jsonl"
                            )
                            try:
                                lst = log_path.stat()
                                log_sig = (lst.st_mtime_ns, lst.st_size)
                                has_log = True
                                try:
                                    log_rel = (
                                        log_path.resolve()
                                        .relative_to(git_root_res)
                                        .as_posix()
                                    )
                                except ValueError:
                                    log_rel = None
                            except OSError:
                                log_sig = (0, 0)
                                has_log = False
                                log_rel = None
                            cache_key = (
                                git_root_res,
                                miss.rel_posix,
                                head_sha,
                                miss.plan_mtime_ns,
                                miss.plan_size,
                                log_sig[0],
                                log_sig[1],
                            )
                            if cache_key in _STALENESS_CACHE:
                                cached = _STALENESS_CACHE[cache_key]
                                if cached is not None:
                                    results[miss.out_key] = cached
                                continue
                            row = persisted.get(miss.out_key)
                            if (
                                row is not None
                                and str(row.get("head_sha") or "").strip().lower()
                                == head_sha
                                and (
                                    row.get("plan_mtime_ns"),
                                    row.get("plan_size"),
                                    row.get("log_mtime_ns"),
                                    row.get("log_size"),
                                )
                                == (
                                    miss.plan_mtime_ns,
                                    miss.plan_size,
                                    log_sig[0],
                                    log_sig[1],
                                )
                            ):
                                ok, decoded = _decode_staleness_cache_row(row)
                                if ok:
                                    _STALENESS_CACHE[cache_key] = decoded
                                    if decoded is not None:
                                        results[miss.out_key] = decoded
                                    continue

                    cur_state = None
                    log_state_ok = False
                    if has_log and cand_id6:
                        if (miss.plan_records_root, cand_id6) in queried_states:
                            cur_state = queried_states[
                                (miss.plan_records_root, cand_id6)
                            ]
                            log_state_ok = True
                        else:
                            try:
                                cur_state = _meta.read(
                                    cand_id6,
                                    project_context=_ctx_for_records_root(
                                        miss.plan_records_root
                                    ),
                                )
                                log_state_ok = True
                            except Exception:
                                cur_state = None
                                log_state_ok = False
                    if cur_state is None:
                        cur_state = _meta.read_text(text, record_type="ipd")

                    status = _ce._plan_status_from_state(cur_state)
                    if status in ("reviewed", "approved", "auto-approved"):
                        eff_log_rel = log_rel if log_state_ok else None
                        candidate_map[miss.rel_posix] = _StalenessEvalTarget(
                            out_key=miss.out_key,
                            abs_path=miss.abs_path,
                            plan_records_root=miss.plan_records_root,
                            text=text,
                            plan_mtime_ns=miss.plan_mtime_ns,
                            plan_size=miss.plan_size,
                            log_mtime_ns=log_sig[0],
                            log_size=log_sig[1],
                            cache_key=cache_key,
                            log_id6=cand_id6 if log_state_ok else None,
                            cur_log_state=cur_state if log_state_ok else None,
                            log_rel=eff_log_rel,
                        )
                        if eff_log_rel:
                            log_rel_to_plan[eff_log_rel] = miss.rel_posix
                    else:
                        _STALENESS_CACHE[cache_key] = None
                        rows_to_persist.append(
                            _encode_staleness_cache_row(
                                miss.out_key,
                                head_sha,
                                miss.plan_mtime_ns,
                                miss.plan_size,
                                log_sig[0],
                                log_sig[1],
                                None,
                            )
                        )

                if not candidate_map:
                    continue

                git_query_paths = list(candidate_map.keys()) + [
                    lr for lr in log_rel_to_plan if lr not in candidate_map
                ]
                cmd = [
                    "git",
                    "log",
                    "--format=%x01%H%x00%s",
                    "--name-only",
                    "--",
                ] + git_query_paths
                proc = subprocess.run(
                    cmd,
                    cwd=git_root_res,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    check=False,
                )
                if proc.returncode != 0:
                    continue

                plan_review_commits, approval_candidates, legacy_candidates = (
                    _parse_baseline_candidates_git_log(
                        proc.stdout, candidate_map, log_rel_to_plan
                    )
                )

                for rel, target in candidate_map.items():
                    if rel not in plan_review_commits:
                        _STALENESS_CACHE[target.cache_key] = None
                        rows_to_persist.append(
                            _encode_staleness_cache_row(
                                target.out_key,
                                head_sha,
                                target.plan_mtime_ns,
                                target.plan_size,
                                target.log_mtime_ns,
                                target.log_size,
                                None,
                            )
                        )

                if not plan_review_commits:
                    continue

                blob_specs: List[Tuple[str, str]] = []
                for rel, pr_sha in plan_review_commits.items():
                    target = candidate_map[rel]
                    blob_specs.append((pr_sha, rel))
                    if target.log_rel is not None:
                        blob_specs.append((pr_sha, target.log_rel))
                    for cand_sha in approval_candidates.get(rel, ()):
                        blob_specs.append((cand_sha, rel))
                        if target.log_rel is not None:
                            blob_specs.append((cand_sha, target.log_rel))
                    for cand_sha in legacy_candidates.get(rel, ()):
                        blob_specs.append((cand_sha, rel))
                        if target.log_rel is not None:
                            blob_specs.append((cand_sha, target.log_rel))

                blobs = _batch_read_git_blobs(git_root_res, blob_specs)
                if blobs is None:
                    continue

                for rel, pr_sha in plan_review_commits.items():
                    target = candidate_map[rel]
                    baseline_sha: str = pr_sha
                    reviewed_text: Optional[str] = None
                    rev_sp: Any = None
                    cur_sp: Any = None
                    rev_state: Any = None
                    approved_baseline_found = False

                    if target.log_rel is not None and target.log_id6 is not None:
                        for cand_sha in approval_candidates.get(rel, ()):
                            raw_log = blobs.get((cand_sha, target.log_rel))
                            if raw_log is None:
                                continue
                            ok_apprv, apprv_state = (
                                _qualifying_human_approval_from_log_blob(
                                    target.log_id6,
                                    raw_log,
                                    records_root=target.plan_records_root,
                                )
                            )
                            if ok_apprv and apprv_state is not None:
                                baseline_sha = cand_sha
                                reviewed_text = blobs.get((cand_sha, rel))
                                rev_sp = (apprv_state.fields or {}).get("scope_paths")
                                if target.cur_log_state is not None:
                                    cur_sp = (target.cur_log_state.fields or {}).get(
                                        "scope_paths"
                                    )
                                rev_state = apprv_state
                                approved_baseline_found = True
                                break
                        if not approved_baseline_found and legacy_candidates.get(rel):
                            prev_newest = _newest_legacy_history_record(
                                blobs.get((pr_sha, rel))
                            )
                            for cand_sha in reversed(legacy_candidates.get(rel, ())):
                                if blobs.get((cand_sha, target.log_rel)) is not None:
                                    continue
                                cand_text = blobs.get((cand_sha, rel))
                                if cand_text is None:
                                    continue
                                cand_newest = _newest_legacy_history_record(cand_text)
                                if (
                                    cand_newest != prev_newest
                                    and _qualifying_human_approval_from_legacy_blob(
                                        cand_text, newest_record=cand_newest
                                    )
                                ):
                                    baseline_sha = cand_sha
                                    reviewed_text = cand_text
                                    approved_baseline_found = True
                                prev_newest = cand_newest
                            if approved_baseline_found and reviewed_text is not None:
                                try:
                                    rev_sp = (
                                        _meta.read_text(
                                            reviewed_text, record_type="ipd"
                                        ).fields
                                        or {}
                                    ).get("scope_paths")
                                except Exception:
                                    rev_sp = None
                                cur_sp = (
                                    (target.cur_log_state.fields or {}).get(
                                        "scope_paths"
                                    )
                                    if target.cur_log_state is not None
                                    else None
                                )
                                rev_state = None
                    elif target.log_rel is None:
                        prev_newest = _newest_legacy_history_record(
                            blobs.get((pr_sha, rel))
                        )
                        for cand_sha in reversed(approval_candidates.get(rel, ())):
                            cand_text = blobs.get((cand_sha, rel))
                            if cand_text is None:
                                continue
                            cand_newest = _newest_legacy_history_record(cand_text)
                            if (
                                cand_newest != prev_newest
                                and _qualifying_human_approval_from_legacy_blob(
                                    cand_text, newest_record=cand_newest
                                )
                            ):
                                baseline_sha = cand_sha
                                reviewed_text = cand_text
                                approved_baseline_found = True
                            prev_newest = cand_newest

                    if not approved_baseline_found:
                        baseline_sha = pr_sha
                        reviewed_text = blobs.get((pr_sha, rel))
                        if (
                            target.log_id6 is not None
                            and target.cur_log_state is not None
                        ):
                            pr_log_raw = (
                                blobs.get((pr_sha, target.log_rel))
                                if target.log_rel is not None
                                else None
                            )
                            if pr_log_raw is not None:
                                try:
                                    pr_lines = [
                                        ln
                                        for ln in pr_log_raw.replace(
                                            "\r\n", "\n"
                                        ).splitlines(keepends=True)
                                        if ln.strip()
                                    ]
                                    pr_events = [
                                        _meta.decode_line(ln) for ln in pr_lines
                                    ]
                                    pr_state, _, _, _ = _meta.replay(
                                        target.log_id6,
                                        "ipd",
                                        pr_events,
                                        records_root=target.plan_records_root,
                                    )
                                    rev_sp = (pr_state.fields or {}).get("scope_paths")
                                    cur_sp = (target.cur_log_state.fields or {}).get(
                                        "scope_paths"
                                    )
                                    rev_state = pr_state
                                except Exception:
                                    rev_sp = None
                                    cur_sp = None
                                    rev_state = None
                            else:
                                try:
                                    rev_res = _meta.read_at(
                                        target.log_id6,
                                        pr_sha,
                                        project_context=_ctx_for_records_root(
                                            target.plan_records_root
                                        ),
                                    )
                                    if (
                                        rev_res.kind == "ok"
                                        and rev_res.state is not None
                                    ):
                                        rev_sp = (rev_res.state.fields or {}).get(
                                            "scope_paths"
                                        )
                                        cur_sp = (
                                            target.cur_log_state.fields or {}
                                        ).get("scope_paths")
                                        rev_state = rev_res.state
                                except Exception:
                                    rev_sp = None
                                    cur_sp = None
                                    rev_state = None

                    if reviewed_text is None:
                        _STALENESS_CACHE[target.cache_key] = None
                        rows_to_persist.append(
                            _encode_staleness_cache_row(
                                target.out_key,
                                head_sha,
                                target.plan_mtime_ns,
                                target.plan_size,
                                target.log_mtime_ns,
                                target.log_size,
                                None,
                            )
                        )
                        continue

                    stale = review_staleness_from_texts(
                        reviewed_text,
                        target.text,
                        baseline_sha,
                        reviewed_scope_paths=rev_sp,
                        current_scope_paths=cur_sp,
                        reviewed_state=rev_state,
                        current_state=target.cur_log_state,
                    )
                    _STALENESS_CACHE[target.cache_key] = stale
                    if stale is not None:
                        results[target.out_key] = stale
                    rows_to_persist.append(
                        _encode_staleness_cache_row(
                            target.out_key,
                            head_sha,
                            target.plan_mtime_ns,
                            target.plan_size,
                            target.log_mtime_ns,
                            target.log_size,
                            stale,
                        )
                    )

        if rows_to_persist:
            _meta.write_review_staleness_cache(rows_to_persist, project_context=ctx)
        return results
    except Exception:
        return {}


def _coerce_scope_paths_list(raw: Any) -> Optional[List[str]]:
    """Normalize a metadata `scope_paths` field into `list[str] | None`."""
    if raw is None:
        return None
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return []
        return [tok.strip() for tok in stripped.split(",") if tok.strip()]
    if isinstance(raw, Sequence):
        return [str(x).strip() for x in raw if str(x).strip()]
    val = str(raw).strip()
    return [val] if val else []


class ReviewBaseline(NamedTuple):
    """Baseline snapshot returned by ``last_plan_review_baseline_detail``."""

    commit: str
    text: str
    scope_paths: Optional[List[str]]
    state: Any


def last_plan_review_baseline_detail(
    repo_root: Path | str,
    plan_path: Path | str,
) -> Optional[ReviewBaseline]:
    """Return a :class:`ReviewBaseline` from the newest ``plan-review:`` commit.

    Locates the newest commit touching ``plan_path`` or its companion metadata log
    (``.aw/records/meta/<id6>.jsonl``) whose subject starts with ``plan-review:``, using
    argv-only ``git`` subprocess calls with ``--``. When the companion metadata log existed
    at that commit, replays it to return both ``state`` and ``scope_paths``. When the
    baseline commit predates the metadata log (legacy bullet format), keeps ``state`` as
    ``None`` and reads ``scope_paths`` from the reviewed text's inline ``- Scope-Paths:``
    bullet.

    Returns ``None`` when no verifiable ``plan-review:`` baseline exists, the path is
    outside git, or git cannot read the baseline blob. Never raises.
    """
    try:
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import artifact_naming as _naming
        from agent_workflows import attention as _att
        from agent_workflows import project_context as _proj_ctx

        repo_root_path = Path(repo_root).resolve()
        ctx = _meta.legacy_context(repo_root_path)
        records_root = Path(ctx.logical_roots["records"]).resolve()

        raw_p = Path(plan_path)
        try:
            abs_plan = _att.resolve_logical_record_path(
                repo_root_path, raw_p, records_root=records_root
            )
        except (OSError, ValueError):
            abs_plan = (
                raw_p.resolve()
                if raw_p.is_absolute()
                else (repo_root_path / raw_p).resolve()
            )

        git_root = _proj_ctx.record_git_root(abs_plan)
        if git_root is None:
            return None
        git_root_res = git_root.resolve()
        try:
            plan_rel = abs_plan.relative_to(git_root_res).as_posix()
        except ValueError:
            return None

        plan_records_root = records_root
        for anc in abs_plan.parents:
            if anc.name == "plans" and (anc.parent / "meta").is_dir():
                plan_records_root = anc.parent.resolve()
                break

        cand_id6: Optional[str] = None
        parts = _naming.identity_parts(abs_plan.name)
        if parts and parts[3]:
            cand_id6 = parts[3]
        if not cand_id6 and abs_plan.is_file():
            try:
                cur_text = abs_plan.read_text(encoding="utf-8")
                cand_id6 = _meta.read_mirror_id6(cur_text) or _meta.read_loose_id(
                    cur_text
                )
            except OSError:
                cand_id6 = None

        log_rel: Optional[str] = None
        if cand_id6:
            log_path = (plan_records_root / "meta" / f"{cand_id6}.jsonl").resolve()
            try:
                log_rel = log_path.relative_to(git_root_res).as_posix()
            except ValueError:
                log_rel = None

        query_paths: List[str] = [plan_rel]
        if log_rel and log_rel != plan_rel:
            query_paths.append(log_rel)

        proc = subprocess.run(
            [
                "git",
                "log",
                "--format=%x01%H%x00%s",
                "--name-only",
                "--",
                *query_paths,
            ],
            cwd=git_root_res,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            return None

        baseline_sha: Optional[str] = None
        valid_paths = set(query_paths)
        for section in proc.stdout.split("\x01")[1:]:
            lines = section.splitlines()
            if not lines or "\x00" not in lines[0]:
                continue
            sha, subject = lines[0].split("\x00", 1)
            if not subject.startswith("plan-review:"):
                continue
            touched = {ln.strip() for ln in lines[1:] if ln.strip()}
            if touched & valid_paths:
                baseline_sha = sha.strip()
                break

        if not baseline_sha:
            return None

        blob_specs: List[Tuple[str, str]] = [(baseline_sha, plan_rel)]
        if log_rel is not None:
            blob_specs.append((baseline_sha, log_rel))

        blobs = _batch_read_git_blobs(git_root_res, blob_specs)
        if blobs is None:
            return None

        reviewed_text = blobs.get((baseline_sha, plan_rel))
        if reviewed_text is None:
            return None

        reviewed_state: Any = None
        reviewed_scope_paths: Optional[List[str]] = None
        raw_log = (
            blobs.get((baseline_sha, log_rel))
            if (log_rel is not None and cand_id6 is not None)
            else None
        )
        if raw_log is not None and cand_id6 is not None:
            try:
                pr_lines = [
                    ln
                    for ln in raw_log.replace("\r\n", "\n").splitlines(keepends=True)
                    if ln.strip()
                ]
                pr_events = [_meta.decode_line(ln) for ln in pr_lines]
                pr_state, _, _, _ = _meta.replay(
                    cand_id6,
                    "ipd",
                    pr_events,
                    records_root=plan_records_root,
                )
                reviewed_state = pr_state
                reviewed_scope_paths = _coerce_scope_paths_list(
                    (pr_state.fields or {}).get("scope_paths")
                )
            except Exception:
                reviewed_state = None
                reviewed_scope_paths = None
        else:
            try:
                reviewed_scope_paths = _coerce_scope_paths_list(
                    (
                        _meta.read_text(reviewed_text, record_type="ipd").fields or {}
                    ).get("scope_paths")
                )
            except Exception:
                reviewed_scope_paths = None

        return ReviewBaseline(
            commit=baseline_sha,
            text=reviewed_text,
            scope_paths=reviewed_scope_paths,
            state=reviewed_state,
        )
    except Exception:
        return None


def last_plan_review_baseline(
    repo_root: Path | str,
    plan_path: Path | str,
) -> Tuple[Optional[str], Optional[str], Optional[List[str]]]:
    """Return ``(commit_sha, reviewed_text, reviewed_scope_paths)`` from the newest ``plan-review:`` commit.

    Wrapper over :func:`last_plan_review_baseline_detail` that preserves the 3-tuple return
    shape. Replays the companion metadata log at the baseline commit when present; for a
    legacy baseline that predates the metadata log, ``reviewed_scope_paths`` comes from its
    inline ``- Scope-Paths:`` bullet.

    Returns ``(None, None, None)`` when no verifiable ``plan-review:`` baseline exists, the
    path is outside git, or git cannot read the baseline blob. Never raises.
    """
    detail = last_plan_review_baseline_detail(repo_root, plan_path)
    if detail is None:
        return None, None, None
    return detail.commit, detail.text, detail.scope_paths
