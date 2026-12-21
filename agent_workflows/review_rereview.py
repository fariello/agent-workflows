"""AW-REVIEW re-review marker parser, runner triggers, and bounded re-review loop.

Implements spec 34var-nim29 Section 8 and Set revsteps IPD 89mir-deq42 (Orders 01-05).
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Literal, NamedTuple, Sequence

from agent_workflows import (
    artifact_meta,
    ipd_lint,
    ipd_schema,
    plan_readiness,
    review_sequence,
)


class ClearingDecision(NamedTuple):
    """Decision for clearing a reviewed + no-go plan after a blocking question is answered."""

    action: Literal["clear", "reask", "targeted-rereview"]
    marker: Literal["yes", "no"] | None
    contract_changed: bool
    reason: str


class RereviewResult(NamedTuple):
    """Result of the re-review loop."""

    outcome: str  # "done" | "limit-reached" | "incomplete"
    passes: int
    reasons: list[str]
    marker: str | None


def parse_rereview_marker(reply_text: str) -> str | None:
    """Parse the re-review marker per spec Section 8.1.

    Rules:
    1. Only the last non-empty line counts. The marker text elsewhere in the reply has no effect.
    2. Leading and trailing whitespace is ignored. The comparison is otherwise exact and
       case-sensitive against 'AW-REVIEW: AGAIN' and 'AW-REVIEW: DONE'. A trailing code fence
       line is ignored.
    3. Returns 'AGAIN', 'DONE', or None.
    """
    if not reply_text:
        return None
    lines = [line.strip() for line in reply_text.splitlines() if line.strip()]
    if not lines:
        return None
    if lines[-1].startswith("```") or lines[-1].startswith("~~~"):
        lines.pop()
    if not lines:
        return None
    last = lines[-1]
    if last == "AW-REVIEW: AGAIN":
        return "AGAIN"
    if last == "AW-REVIEW: DONE":
        return "DONE"
    return None


def parse_material_marker(reply_text: str) -> Literal["yes", "no"] | None:
    """Parse the AW-MATERIAL reply marker per spec 34var-nim29 Section 9.4.

    Rules mirror ``parse_rereview_marker``:
    1. Only the last non-empty line counts; marker text elsewhere has no effect.
    2. Leading and trailing whitespace is ignored; one trailing code fence line
       (````` or ``~~~``) is ignored.
    3. Exact case-sensitive match against ``AW-MATERIAL: yes`` and ``AW-MATERIAL: no``.
    4. Returns ``"yes"``, ``"no"``, or ``None``.
    """
    if not reply_text:
        return None
    lines = [line.strip() for line in reply_text.splitlines() if line.strip()]
    if not lines:
        return None
    if lines[-1].startswith("```") or lines[-1].startswith("~~~"):
        lines.pop()
    if not lines:
        return None
    last = lines[-1]
    if last == "AW-MATERIAL: yes":
        return "yes"
    if last == "AW-MATERIAL: no":
        return "no"
    return None


def evaluate_nogo_clearing(
    reviewed_text: str | None,
    current_text: str,
    reply_text: str,
    *,
    reviewed_commit: str = "baseline",
    reviewed_scope_paths: Any = None,
    current_scope_paths: Any = None,
    reviewed_state: Any = None,
    current_state: Any = None,
    already_reasked: bool = False,
) -> ClearingDecision:
    """Evaluate Section 9.4 no-go clearing vs targeted re-review.

    Combines the agent's ``AW-MATERIAL: yes|no`` marker with the deterministic
    reviewed-contract hash and ``scope_paths`` comparison against the last
    ``plan-review:`` commit (checking strictly ``"substantive-edit"`` in
    ``plan_readiness.review_staleness_from_texts`` so resolving a legacy Markdown
    open question alone does not count as a contract edit). Each side's digest is
    computed with that side's metadata state (``reviewed_state`` and
    ``current_state``), because a migrated plan's ``Scope-Paths`` exist only in its
    metadata log.

    Fails safe to ``"targeted-rereview"`` when ``reviewed_text is None`` (no verifiable
    ``plan-review:`` baseline). Returns ``"clear"`` only when the baseline is verified,
    the contract is unchanged, and the marker is ``"no"``.
    """
    marker = parse_material_marker(reply_text)
    if reviewed_text is None:
        return ClearingDecision(
            action="targeted-rereview",
            marker=marker,
            contract_changed=False,
            reason="no verifiable plan-review: baseline exists",
        )

    staleness = plan_readiness.review_staleness_from_texts(
        reviewed_text,
        current_text,
        reviewed_commit,
        reviewed_scope_paths=reviewed_scope_paths,
        current_scope_paths=current_scope_paths,
        reviewed_state=reviewed_state,
        current_state=current_state,
    )
    contract_changed = bool(
        staleness is not None and "substantive-edit" in staleness.reasons
    )

    if marker is None:
        if not already_reasked:
            return ClearingDecision(
                action="reask",
                marker=None,
                contract_changed=contract_changed,
                reason="missing or malformed AW-MATERIAL marker",
            )
        return ClearingDecision(
            action="targeted-rereview",
            marker="yes",
            contract_changed=contract_changed,
            reason="missing or malformed AW-MATERIAL marker after re-ask; treated as AW-MATERIAL: yes",
        )

    if contract_changed and marker == "yes":
        return ClearingDecision(
            action="targeted-rereview",
            marker="yes",
            contract_changed=True,
            reason="reviewed contract changed and AW-MATERIAL: yes",
        )
    if contract_changed:
        return ClearingDecision(
            action="targeted-rereview",
            marker=marker,
            contract_changed=True,
            reason="reviewed contract hash or scope_paths changed since last plan-review: commit",
        )
    if marker == "yes":
        return ClearingDecision(
            action="targeted-rereview",
            marker="yes",
            contract_changed=False,
            reason="agent reported AW-MATERIAL: yes",
        )
    return ClearingDecision(
        action="clear",
        marker="no",
        contract_changed=False,
        reason="reviewed contract unchanged and AW-MATERIAL: no",
    )


def rereview_triggers(
    pass_start_text: str,
    now_text: str,
    *,
    after_r_text: str | None,
    state_start: Any = None,
    state_now: Any = None,
    state_after_r: Any = None,
) -> list[str]:
    """Compute runner re-review triggers per spec Section 8.2 and E-02.

    Over ipd_lint.parse:
    (a) The set of E-*/V-* ids differs between pass_start_text and now_text (added or removed, naming ids).
    (b) Scope-Paths meta value changed.
    (c) Item-Dependencies meta value changed.
    (d) When after_r_text is not None, structural_diff returns any confirm-only entry.
        after_r_text=None disables (d).

    The baseline for (a) to (c) is the plan at the start of the current pass.
    An empty list means no trigger.
    """
    st_start = (
        state_start
        if state_start is not None
        else artifact_meta.read_text(pass_start_text or "", record_type="ipd")
    )
    st_now = (
        state_now
        if state_now is not None
        else artifact_meta.read_text(now_text or "", record_type="ipd")
    )
    doc_start = ipd_lint.parse(pass_start_text or "", state=st_start)
    doc_now = ipd_lint.parse(now_text or "", state=st_now)

    reasons: list[str] = []

    # (a) E-* and V-* id sets
    start_ids = {lf.ident for lf in doc_start.exec_leaves + doc_start.valid_leaves}
    now_ids = {lf.ident for lf in doc_now.exec_leaves + doc_now.valid_leaves}
    if start_ids != now_ids:
        added = sorted(now_ids - start_ids)
        removed = sorted(start_ids - now_ids)
        parts: list[str] = []
        if added:
            parts.append(f"added {', '.join(added)}")
        if removed:
            parts.append(f"removed {', '.join(removed)}")
        reasons.append(f"E/V items changed: {'; '.join(parts)}")

    # (b) Scope-Paths
    sp_start = (getattr(st_start, "fields", None) or {}).get("scope_paths")
    sp_now = (getattr(st_now, "fields", None) or {}).get("scope_paths")
    if sp_start != sp_now:
        reasons.append(f"Scope-Paths changed from {sp_start!r} to {sp_now!r}")

    # (c) Item-Dependencies
    dep_start = (getattr(st_start, "fields", None) or {}).get("item_dependencies")
    dep_now = (getattr(st_now, "fields", None) or {}).get("item_dependencies")
    if dep_start != dep_now:
        reasons.append(f"Item-Dependencies changed from {dep_start!r} to {dep_now!r}")

    # (d) Confirm-only changes after R2/R4
    if after_r_text is not None:
        _refused, confirm = review_sequence.structural_diff(
            after_r_text,
            now_text,
            state_before=state_after_r,
            state_after=state_now,
        )
        if confirm:
            reasons.append(
                f"Confirm-listed items changed after R2/R4: {'; '.join(confirm)}"
            )

    return reasons


def limit_reached_instruction(result: RereviewResult) -> str:
    """Return instructions for S7 when the re-review limit is reached (spec Section 8.3, E-04)."""
    reasons_str = "; ".join(result.reasons) if result.reasons else "active changes"
    marker_str = result.marker or "AGAIN"
    return (
        "## Re-review pass limit reached\n\n"
        "Two re-review passes have run and changes or re-review requests are still active.\n"
        f"- Marker: {marker_str}\n"
        f"- Reasons: {reasons_str}\n\n"
        "You MUST:\n"
        "1. Set `- Readiness: no-go` in the plan front-matter.\n"
        f"2. Add an open question with `Blocking: yes` and `Status: open` explaining what still changed ({reasons_str}; marker: {marker_str}) "
        "so that `aw ipd recheck-readiness` can clear it after human review.\n"
    )


def check_limit_s7(
    plan_before: str,
    plan_after: str,
    *,
    state_after: Any = None,
) -> str | None:
    """Postcondition check for S7 when re-review limit is reached (spec Section 8.3, E-04).

    Returns None when readiness from `state_after` (or `artifact_meta.read_text(plan_after)`)
    is 'no-go' and ipd_lint.parse(plan_after).open_questions holds a question id
    absent from plan_before with Blocking: yes and Status: open;
    otherwise the failed postcondition text.
    """
    resolved_state = (
        state_after
        if state_after is not None
        else artifact_meta.read_text(plan_after or "", record_type="ipd")
    )
    raw_rd = (getattr(resolved_state, "fields", None) or {}).get("readiness")
    rd_val = str(raw_rd).strip().lower() if raw_rd is not None else ""
    rd = rd_val if rd_val in ipd_schema.READINESS_VALUES else None
    if rd != "no-go":
        return "When re-review pass limit is reached, plan front-matter must specify `- Readiness: no-go`."

    try:
        doc_before = ipd_lint.parse(plan_before or "")
        doc_after = ipd_lint.parse(plan_after or "", state=resolved_state)
    except Exception as e:
        return f"Failed to parse plan for limit check: {e}"

    before_ids = {
        str(q.get("id") or "").strip() for q in doc_before.open_questions if q.get("id")
    }

    new_blocking_open = False
    for q in doc_after.open_questions:
        qid = str(q.get("id") or "").strip()
        if not qid or qid in before_ids:
            continue
        blk = str(q.get("Blocking") or "").strip().lower()
        st = str(q.get("Status") or "").strip().lower()
        if blk == "yes" and st == "open":
            new_blocking_open = True
            break

    if not new_blocking_open:
        return (
            "When re-review pass limit is reached, plan must add an open question "
            "with `Blocking: yes` and `Status: open`."
        )

    return None


def compute_plan_diff(before: str, after: str) -> str:
    """Compute git diff --no-index between before and after plan texts (spec Section 8.3)."""
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", delete=False
    ) as f1, tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as f2:
        f1.write(before)
        f1.flush()
        f2.write(after)
        f2.flush()
        p1 = Path(f1.name)
        p2 = Path(f2.name)

    try:
        res = subprocess.run(
            ["git", "diff", "--no-index", str(p1), str(p2)],
            capture_output=True,
            text=True,
        )
        return res.stdout
    finally:
        p1.unlink(missing_ok=True)
        p2.unlink(missing_ok=True)


def rereview_prompt_groups(
    tier: str,
    variant: str,
    checks_run: set[str],
    *,
    in_set: bool = True,
    quick_ok: bool = False,
) -> list[tuple[str, ...]]:
    """Determine prompt groups for a re-review pass per spec Section 8.3 and E-03.

    Removes P, T, S5, S6, S7 and keeps only checks in checks_run, dropping empty groups.
    Then appends S5+S6. Never S7.
    """
    raw_groups = list(
        review_sequence.prompt_plan(tier, variant, in_set=in_set, quick_ok=quick_ok)
    )
    filtered: list[tuple[str, ...]] = []
    for grp in raw_groups:
        kept = tuple(
            c for c in grp if c not in {"P", "T", "S5", "S6", "S7"} and c in checks_run
        )
        if kept:
            filtered.append(kept)

    if any(grp == ("S6",) for grp in raw_groups):
        filtered.append(("S5",))
        filtered.append(("S6",))
    else:
        filtered.append(("S5", "S6"))

    return filtered


def targeted_rereview_groups(
    tier: str,
    variant: str = "single-12",
    *,
    in_set: bool = True,
) -> list[tuple[str, ...]]:
    """Return prompt groups for a Section 9.4 targeted re-review invocation.

    Strips ``P`` and ``T`` from ``review_sequence.prompt_plan`` while preserving the
    tier's review checks (``Q`` for ``simple``, ``R1..R4`` for ``standard``, ``R1..R7``
    for ``complex``, ``R1, R2, R7`` for ``orchestrator``), followed by ``S5``, ``S6``,
    and ``S7``.
    """
    raw_groups = list(
        review_sequence.prompt_plan(tier, variant, in_set=in_set, quick_ok=False)
    )
    out: list[tuple[str, ...]] = []
    for grp in raw_groups:
        kept = tuple(c for c in grp if c not in {"P", "T"})
        if kept:
            out.append(kept)
    return out


def render_rereview_prompt(
    group_checks: tuple[str, ...],
    pass_no: int,
    reasons: list[str],
    marker: str | None,
    plan_rel: str,
    *,
    is_first: bool = False,
    diff_text: str | None = None,
    all_pass_checks: Sequence[str] = (),
) -> str:
    """Render a re-review prompt per spec Section 8.3 and E-03."""
    base = review_sequence.render_prompt(
        group_checks,
        first=False,
        plan_rel=plan_rel,
    )
    lines = [base, ""]
    lines.append(f"## Re-review pass {pass_no}")
    lines.append("")
    lines.append(
        "Instruction: Limit your check to the changed sections and the sections that depend on them."
    )
    if reasons:
        lines.append(f"Trigger reasons: {'; '.join(reasons)}")
    if marker:
        lines.append(f"Starting marker: {marker}")

    if is_first:
        lines.append("")
        rerun_str = (
            ", ".join(all_pass_checks) if all_pass_checks else ", ".join(group_checks)
        )
        lines.append(
            f"Add a `### Pass {pass_no}` subsection to the current `## Round <n>` section in the review record "
            f"naming the checks re-run in this pass ({rerun_str})."
        )
        lines.append(
            "Record any history progress note only as `- <date> review progress (<agent/model>): ...`, "
            "never with a `/aw-plan-review` label."
        )
        if diff_text and diff_text.strip():
            lines.append("")
            lines.append(
                "### Plan changes from start of previous pass to start of this pass:"
            )
            lines.append("```diff")
            lines.append(diff_text.rstrip())
            lines.append("```")

    return "\n".join(lines)


def run_rereview_loop(
    ctx: review_sequence.ReviewSequenceContext,
    s6_reply: str,
    *,
    after_r_text: str | None,
    pass_start_state: Any = None,
    after_r_state: Any = None,
    read_state: Callable[[Path], Any] | None = None,
) -> RereviewResult:
    """Run the bounded re-review loop (spec Section 8.3, E-03).

    ctx: ReviewSequenceContext defines send_prompt, tier, variant, checks_run,
         plan_path, review_path, pass_start_text, pass_no, baseline, review_steps.
    s6_reply: S6 reply text from pass 1 (or empty string if resuming mid-pass).
    after_r_text: plan text after last prompt containing R2/R4 in pass 1.
    """
    plan_rel = ctx.plan_path.name
    groups = rereview_prompt_groups(ctx.tier, ctx.variant, ctx.checks_run)

    def _read_current_state() -> Any:
        if read_state is None:
            return None
        return read_state(ctx.plan_path)

    # Check if resuming inside an already-started re-review pass
    resuming_pass = False
    if ctx.pass_no >= 2:
        completed_in_pass = len(
            [s for s in ctx.review_steps if s.get("pass") == ctx.pass_no]
        )
        if completed_in_pass < len(groups):
            resuming_pass = True

    current_pass_start_text = ctx.pass_start_text
    current_pass_start_state: Any = pass_start_state
    current_reasons: list[str] = []
    current_marker: str | None = None

    if not resuming_pass:
        # 1. Parse initial S6 marker
        marker = parse_rereview_marker(s6_reply)
        if marker is None:
            reask_text = (
                "Your last reply did not end with the re-review marker. "
                "Reply with exactly one last line: AW-REVIEW: AGAIN or AW-REVIEW: DONE."
            )
            try:
                s6_reply = ctx.send_prompt(reask_text, ())
            except TypeError:
                s6_reply = ctx.send_prompt(reask_text)
            marker = parse_rereview_marker(s6_reply)
            if marker is None:
                return RereviewResult("incomplete", ctx.pass_no, [], None)

        # 2. Check triggers for current pass
        plan_text_now = ctx.plan_path.read_text(encoding="utf-8")
        state_now = _read_current_state()
        triggers = rereview_triggers(
            ctx.pass_start_text,
            plan_text_now,
            after_r_text=after_r_text,
            state_start=current_pass_start_state,
            state_now=state_now,
            state_after_r=after_r_state,
        )

        if marker == "DONE" and not triggers:
            return RereviewResult("done", ctx.pass_no, [], "DONE")

        current_reasons = triggers
        current_marker = marker
        pass_to_run = 2
    else:
        pass_to_run = ctx.pass_no

    # Loop for re-review passes (up to 2 passes: pass 2 and pass 3)
    while pass_to_run <= 3:
        current_plan_text = ctx.plan_path.read_text(encoding="utf-8")
        if not resuming_pass:
            diff_text = compute_plan_diff(current_pass_start_text, current_plan_text)
            current_pass_start_text = current_plan_text
            current_pass_start_state = _read_current_state()
            if hasattr(ctx, "_replace"):
                ctx = ctx._replace(
                    pass_no=pass_to_run,
                    pass_start_text=current_pass_start_text,
                )
            else:
                ctx.pass_no = pass_to_run
                ctx.pass_start_text = current_pass_start_text
        else:
            diff_text = compute_plan_diff(current_pass_start_text, current_plan_text)
            resuming_pass = False

        all_checks = [c for grp in groups for c in grp]
        pass_after_r_text: str | None = None
        pass_after_r_state: Any = None

        completed_in_pass = len(
            [s for s in ctx.review_steps if s.get("pass") == ctx.pass_no]
        )

        for i, grp in enumerate(groups):
            if i < completed_in_pass:
                if any(c in ("R2", "R4") for c in grp):
                    pass_after_r_text = ctx.plan_path.read_text(encoding="utf-8")
                    pass_after_r_state = _read_current_state()
                continue

            is_first = i == 0
            p_text = render_rereview_prompt(
                grp,
                ctx.pass_no,
                current_reasons,
                current_marker,
                plan_rel,
                is_first=is_first,
                diff_text=diff_text,
                all_pass_checks=all_checks,
            )

            # Send prompt through Order 04's per-prompt path
            try:
                reply = ctx.send_prompt(p_text, grp, ctx.pass_no)
            except TypeError:
                try:
                    reply = ctx.send_prompt(p_text, grp)
                except TypeError:
                    reply = ctx.send_prompt(p_text)

            if any(c in ("R2", "R4") for c in grp):
                pass_after_r_text = ctx.plan_path.read_text(encoding="utf-8")
                pass_after_r_state = _read_current_state()
            if "S6" in grp:
                s6_reply = reply

        # Check marker from this pass's S6 reply
        marker = parse_rereview_marker(s6_reply)
        if marker is None:
            reask_text = (
                "Your last reply did not end with the re-review marker. "
                "Reply with exactly one last line: AW-REVIEW: AGAIN or AW-REVIEW: DONE."
            )
            try:
                s6_reply = ctx.send_prompt(reask_text, ())
            except TypeError:
                s6_reply = ctx.send_prompt(reask_text)
            marker = parse_rereview_marker(s6_reply)
            if marker is None:
                return RereviewResult("incomplete", ctx.pass_no, current_reasons, None)

        current_plan_text = ctx.plan_path.read_text(encoding="utf-8")
        current_plan_state = _read_current_state()
        current_reasons = rereview_triggers(
            ctx.pass_start_text,
            current_plan_text,
            after_r_text=pass_after_r_text,
            state_start=current_pass_start_state,
            state_now=current_plan_state,
            state_after_r=pass_after_r_state,
        )
        current_marker = marker

        if current_marker == "DONE" and not current_reasons:
            return RereviewResult("done", ctx.pass_no, [], "DONE")

        pass_to_run += 1

    return RereviewResult("limit-reached", 3, current_reasons, current_marker)
