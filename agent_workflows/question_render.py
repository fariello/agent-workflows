"""Shared bordered box renderer for ``aw.question/v2`` runner prompts.

Implements specification ``95cah-bic45`` R-05 ("Standardized structured open questions and
runner prompt format"). Used exclusively by programmatic runner display paths (parked drain,
preflight sweep, ``aw runs answer``, ``aw oq show``, and offline ``answers.md`` recommendation
formatting), never by live interactive chat agents.
"""

from __future__ import annotations

import shutil
import sys
from typing import Any, Mapping, Optional, Sequence, TextIO

from agent_workflows import question_schema, term

MIN_BOX_WIDTH = 72
MAX_BOX_WIDTH = 120
DEFAULT_BOX_WIDTH = 110

_UNICODE_BOX_CHARS = "╭─╮│├┤╰╯"

_PLAIN_ARTIFACT_TYPE_LABELS: dict[str, str] = {
    "ipd": "plan",
    "spec": "spec",
    "backlog": "backlog item",
    "research": "research",
    "release": "release",
}


def format_artifact_type_label(artifact_type: Any) -> str:
    """Map internal artifact type names to plain-language labels (14maq-vav20 R2.3)."""
    cleaned = _sanitize_single_line(artifact_type)
    if not cleaned:
        return ""
    return _PLAIN_ARTIFACT_TYPE_LABELS.get(cleaned.lower(), cleaned)


def _sanitize_body_text(value: Any) -> str:
    """Strip ANSI escapes and disallowed control chars, and expand tabs to spaces."""
    raw = "" if value is None else str(value)
    cleaned = question_schema.strip_disallowed_control_chars(term.strip_ansi(raw))
    return cleaned.expandtabs(4)


def _sanitize_single_line(value: Any) -> str:
    """Sanitize metadata text onto one space-collapsed line with no tabs or newlines."""
    cleaned = _sanitize_body_text(value)
    return " ".join(cleaned.replace("\n", " ").split())


def _use_unicode_box(stream: TextIO) -> bool:
    """Return True when ``stream`` supports Unicode box-drawing characters."""
    if not term.should_unicode(stream):
        return False
    enc = getattr(stream, "encoding", None)
    if enc:
        try:
            _UNICODE_BOX_CHARS.encode(enc)
        except (UnicodeEncodeError, LookupError):
            return False
    return True


def _resolve_box_width(width: Optional[int]) -> int:
    """Resolve and clamp box width to ``[MIN_BOX_WIDTH, MAX_BOX_WIDTH]``."""
    raw_width = (
        width
        if width is not None
        else shutil.get_terminal_size(fallback=(DEFAULT_BOX_WIDTH, 24)).columns
    )
    return max(MIN_BOX_WIDTH, min(MAX_BOX_WIDTH, int(raw_width)))


def _split_graphemes(text: str) -> list[str]:
    """Group combining and zero-width marks with their preceding base character."""
    units: list[str] = []
    for ch in text:
        if units and term.is_zero_width(ch):
            units[-1] += ch
        else:
            units.append(ch)
    return units


def _split_overlong_word(word: str, limit: int) -> list[str]:
    """Split a single word into chunks whose ``term.visible_width`` fits within ``limit``."""
    if limit <= 0:
        return [word]
    units = _split_graphemes(word)
    chunks: list[str] = []
    cur: list[str] = []
    cur_w = 0
    for unit in units:
        uw = term.visible_width(unit)
        if cur and cur_w + uw > limit:
            chunks.append("".join(cur))
            cur = [unit]
            cur_w = uw
        else:
            cur.append(unit)
            cur_w += uw
    if cur:
        chunks.append("".join(cur))
    return chunks or [""]


def _wrap_visible_block(
    text: str,
    width: int,
    *,
    first_prefix: str = "",
    styled_first_prefix: Optional[str] = None,
    subsequent_indent: str = "",
) -> list[str]:
    """Wrap sanitized multi-line ``text`` to ``width`` visible columns using ``term.visible_width``."""
    first_render = first_prefix if styled_first_prefix is None else styled_first_prefix
    first_avail = max(1, width - term.visible_width(first_prefix))
    sub_avail = max(1, width - term.visible_width(subsequent_indent))

    stripped = text.strip("\n")
    if not stripped.strip():
        return [first_render.rstrip()] if first_prefix else [""]

    lines: list[str] = []
    is_first_line = True

    def _emit(content: str) -> None:
        nonlocal is_first_line
        if is_first_line:
            if content:
                lines.append(f"{first_render}{content}")
            else:
                lines.append(first_render.rstrip())
            is_first_line = False
        else:
            if content:
                lines.append(f"{subsequent_indent}{content}")
            else:
                lines.append(subsequent_indent.rstrip())

    for para in stripped.split("\n"):
        words = para.split()
        if not words:
            _emit("")
            continue

        cur_words: list[str] = []
        cur_w = 0

        for word in words:
            budget = first_avail if is_first_line else sub_avail
            ww = term.visible_width(word)

            if cur_words:
                if cur_w + 1 + ww <= budget:
                    cur_words.append(word)
                    cur_w += 1 + ww
                    continue
                _emit(" ".join(cur_words))
                cur_words = []
                cur_w = 0
                budget = sub_avail

            if ww <= budget:
                cur_words = [word]
                cur_w = ww
            elif is_first_line and ww <= sub_avail:
                _emit("")
                cur_words = [word]
                cur_w = ww
            else:
                if is_first_line and first_avail != sub_avail:
                    first_chunk = _split_overlong_word(word, first_avail)[0]
                    rem = word[len(first_chunk) :]
                    _emit(first_chunk)
                    if rem:
                        rem_chunks = _split_overlong_word(rem, sub_avail)
                        for ch in rem_chunks[:-1]:
                            _emit(ch)
                        cur_words = [rem_chunks[-1]]
                        cur_w = term.visible_width(rem_chunks[-1])
                else:
                    chunks = _split_overlong_word(word, budget)
                    for ch in chunks[:-1]:
                        _emit(ch)
                    cur_words = [chunks[-1]]
                    cur_w = term.visible_width(chunks[-1])

        if cur_words:
            _emit(" ".join(cur_words))

    return lines


def _extract_options(question: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Extract sanitized ``(label, description)`` pairs from a v2 or v1-like question dict."""
    raw_opts = question.get("options")
    if not isinstance(raw_opts, Sequence) or isinstance(raw_opts, (str, bytes)):
        return []
    raw_details = question.get("option_details")
    details_seq = (
        raw_details
        if isinstance(raw_details, Sequence)
        and not isinstance(raw_details, (str, bytes))
        else ()
    )
    parsed: list[tuple[str, str]] = []
    for idx, opt in enumerate(raw_opts):
        if isinstance(opt, Mapping):
            label = _sanitize_body_text(opt.get("label") or "").strip()
            desc = _sanitize_body_text(opt.get("description") or "").strip()
        else:
            label = _sanitize_body_text(opt).strip()
            desc = (
                _sanitize_body_text(details_seq[idx]).strip()
                if idx < len(details_seq)
                else ""
            )
        if label:
            parsed.append((label, desc))
    return parsed


def _format_recommendation_body(
    opt_num: Optional[int], opt_label: str, reason: str
) -> str:
    """Format an object recommendation body without duplicating a leading 'Choose'."""
    if reason and reason.lower().startswith("choose "):
        collapsed = reason
        while collapsed.lower().startswith("choose choose "):
            collapsed = collapsed[len("choose ") :]
        lowered = collapsed.lower()
        names_num = opt_num is not None and f"option {opt_num}" in lowered
        names_label = bool(opt_label) and opt_label.lower() in lowered
        if names_num or names_label:
            return collapsed
        reason = collapsed[len("choose ") :].lstrip()

    if opt_num is not None and opt_label:
        prefix = f"Choose Option {opt_num}: {opt_label}"
    elif opt_num is not None:
        prefix = f"Choose Option {opt_num}"
    elif opt_label:
        prefix = f"Choose {opt_label}"
    else:
        return reason or "No recommendation was recorded."

    if not reason:
        return prefix if prefix.endswith((".", "!", "?")) else f"{prefix}."
    sep = " " if prefix.endswith((".", "!", "?")) else ". "
    return f"{prefix}{sep}{reason}"


def format_recommendation_parts(question: Mapping[str, Any]) -> tuple[str, str]:
    """Return ``(strength, body)`` for a question's recommendation section."""
    parsed_options = _extract_options(question)
    raw_rec = question.get("recommendation")

    if isinstance(raw_rec, Mapping):
        strength = (
            _sanitize_single_line(
                raw_rec.get("strength") or question.get("recommendation_strength")
            )
            or "none"
        )
        opt_ref = raw_rec.get("option")
        raw_reason = _sanitize_body_text(raw_rec.get("reason") or "").strip()

        opt_num: Optional[int] = None
        opt_label = ""
        if isinstance(opt_ref, int) and not isinstance(opt_ref, bool):
            opt_num = opt_ref
            if 1 <= opt_ref <= len(parsed_options):
                opt_label = parsed_options[opt_ref - 1][0]
        elif isinstance(opt_ref, str):
            ref_clean = _sanitize_single_line(opt_ref)
            opt_label = ref_clean
            for idx, (lbl, _desc) in enumerate(parsed_options, 1):
                if _sanitize_single_line(lbl) == ref_clean:
                    opt_num = idx
                    break

        body = _format_recommendation_body(opt_num, opt_label, raw_reason)
        return strength, body

    if isinstance(raw_rec, str) and raw_rec.strip():
        strength = (
            _sanitize_single_line(question.get("recommendation_strength")) or "none"
        )
        return strength, _sanitize_body_text(raw_rec).strip()

    absence = _sanitize_body_text(
        question.get("recommendation_absence_reason") or ""
    ).strip()
    return "none", (absence or "No recommendation was recorded.")


def _normalize_artifact_context(
    item: Any,
) -> tuple[str, str, str, str, str, str]:
    """Extract sanitized ``(set_id, artifact_id, title, plain_type, rel_path, summary)``."""
    if isinstance(item, Mapping):
        raw_set = item.get("set_id")
        raw_id = item.get("artifact_id") or item.get("artifact_id6")
        raw_title = item.get("title")
        raw_type = item.get("artifact_type") or item.get("type")
        raw_path = item.get("rel_path") or item.get("artifact_path")
        raw_summary = item.get("summary") or item.get("short_description")
    else:
        raw_set = getattr(item, "set_id", "")
        raw_id = getattr(item, "artifact_id", "") or getattr(item, "artifact_id6", "")
        raw_title = getattr(item, "title", "")
        raw_type = getattr(item, "artifact_type", "") or getattr(item, "type", "")
        raw_path = getattr(item, "rel_path", "") or getattr(item, "artifact_path", "")
        raw_summary = getattr(item, "summary", "") or getattr(
            item, "short_description", ""
        )
    return (
        _sanitize_single_line(raw_set),
        _sanitize_single_line(raw_id),
        _sanitize_single_line(raw_title),
        format_artifact_type_label(raw_type),
        _sanitize_single_line(raw_path),
        _sanitize_single_line(raw_summary),
    )


def render_question_box(
    question: Mapping[str, Any],
    *,
    position: int,
    total: int,
    stream: Optional[TextIO] = None,
    width: Optional[int] = None,
    affects: Optional[Sequence[str]] = None,
    artifact_contexts: Optional[Sequence[Any]] = None,
    prior_exchanges: Optional[Sequence[Mapping[str, Any]]] = None,
) -> str:
    """Render one ``aw.question/v2`` dict in the standard bordered box (spec ``95cah-bic45`` R-05)."""
    target_stream = sys.stdout if stream is None else stream
    use_color = term.should_color(target_stream)
    depth = term.resolve_color_depth(target_stream) if use_color else term.DEPTH_NONE
    styler = term.Term(target_stream, color=use_color, depth=depth)
    use_unicode = _use_unicode_box(target_stream)
    use_pills = use_unicode and depth != term.DEPTH_NONE
    if use_pills:
        encoding = getattr(target_stream, "encoding", None)
        if encoding:
            try:
                "\ue0b6\ue0b4".encode(encoding)
            except (UnicodeEncodeError, LookupError):
                use_pills = False

    if use_unicode:
        tl, tr, bl, br, h, v, ml, mr = "╭", "╮", "╰", "╯", "─", "│", "├", "┤"
    else:
        tl, tr, bl, br, h, v, ml, mr = "+", "+", "+", "+", "-", "|", "+", "+"

    box_width = _resolve_box_width(width)
    inner_width = box_width - 4

    def _border(text: str) -> str:
        return styler.color256(text, 67)

    def _border_with_label(left: str, right: str, label: str) -> str:
        max_label = box_width - (8 if use_pills else 6)
        clean_label = label
        if term.visible_width(clean_label) > max_label:
            clean_label = term.truncate_visible(clean_label, max_label)
        if use_pills:
            from agent_workflows.render_stream import format_capped_pill

            styled_label, plain_label = format_capped_pill(
                clean_label, bg_code=110, color=True, depth=depth
            )
        else:
            styled_label = plain_label = f" {clean_label} "
        fill = max(1, box_width - 3 - term.visible_width(plain_label))
        return _border(left + h) + styled_label + _border(h * fill + right)

    def _box_row(content: str) -> str:
        return f"{_border(v)} {term.pad_visible(content, inner_width)} {_border(v)}"

    set_id = _sanitize_single_line(question.get("set_id")) or "none"
    artifact_id = (
        _sanitize_single_line(
            question.get("artifact_id") or question.get("artifact_id6")
        )
        or "none"
    )
    qid = (
        _sanitize_single_line(
            question.get("qid") or question.get("question_id") or question.get("oq_id")
        )
        or "none"
    )

    pos_label = f"Question {int(position)} of {int(total)}"
    meta_label = f"Set: {set_id} ID: {artifact_id} QID: {qid}"
    full_header = f"{pos_label}: {meta_label}"

    rows: list[str] = []
    if term.visible_width(full_header) <= box_width - (8 if use_pills else 6):
        rows.append(_border_with_label(tl, tr, full_header))
    else:
        rows.append(_border_with_label(tl, tr, pos_label))
        for line in _wrap_visible_block(meta_label, inner_width):
            rows.append(_box_row(line))

    norm_contexts: list[tuple[str, str, str, str, str, str]] = []
    if artifact_contexts:
        seen_ctx: set[tuple[str, str, str, str, str, str]] = set()
        for ctx_item in artifact_contexts:
            norm = _normalize_artifact_context(ctx_item)
            if any(norm) and norm not in seen_ctx:
                seen_ctx.add(norm)
                norm_contexts.append(norm)

    if len(norm_contexts) == 1:
        _c_set, c_id, c_title, c_type, c_path, c_summary = norm_contexts[0]
        if c_title and c_type:
            art_desc = f"{c_title} ({c_type})"
        elif c_title:
            art_desc = c_title
        elif c_type and c_id:
            art_desc = f"{c_id} ({c_type})"
        elif c_type:
            art_desc = c_type
        else:
            art_desc = ""
        if art_desc:
            art_label = "Artifact:"
            styled_art = styler.colorize(art_label, "bold")
            for line in _wrap_visible_block(
                art_desc,
                inner_width,
                first_prefix=f"{art_label} ",
                styled_first_prefix=f"{styled_art} ",
                subsequent_indent="  ",
            ):
                rows.append(_box_row(line))
        if c_path:
            for line in _wrap_visible_block(
                c_path,
                inner_width,
                first_prefix="  Path: ",
                subsequent_indent="    ",
            ):
                rows.append(_box_row(line))
        if c_summary:
            for line in _wrap_visible_block(
                c_summary,
                inner_width,
                first_prefix="  Summary: ",
                subsequent_indent="    ",
            ):
                rows.append(_box_row(line))
    elif len(norm_contexts) > 1:
        rows.append(_box_row(f"Affects {len(norm_contexts)} items:"))
        for c_set, c_id, c_title, c_type, c_path, c_summary in norm_contexts:
            set_disp = c_set or "none"
            id_disp = c_id or "unknown"
            if c_title and c_type:
                bullet_head = f"{c_title} ({c_type}, {set_disp}/{id_disp})"
            elif c_title:
                bullet_head = f"{c_title} ({set_disp}/{id_disp})"
            elif c_type:
                bullet_head = f"{set_disp}/{id_disp} ({c_type})"
            else:
                bullet_head = f"{set_disp}/{id_disp}"
            for line in _wrap_visible_block(
                bullet_head,
                inner_width,
                first_prefix="  - ",
                subsequent_indent="    ",
            ):
                rows.append(_box_row(line))
            if c_path:
                for line in _wrap_visible_block(
                    c_path,
                    inner_width,
                    first_prefix="    Path: ",
                    subsequent_indent="      ",
                ):
                    rows.append(_box_row(line))
            if c_summary:
                for line in _wrap_visible_block(
                    c_summary,
                    inner_width,
                    first_prefix="    Summary: ",
                    subsequent_indent="      ",
                ):
                    rows.append(_box_row(line))
    elif affects:
        clean_affects = [_sanitize_single_line(entry) for entry in affects]
        clean_affects = [entry for entry in clean_affects if entry]
        if len(clean_affects) > 1:
            affects_prefix = f"Affects {len(clean_affects)} items: "
            affects_text = ", ".join(clean_affects)
            for line in _wrap_visible_block(
                affects_text,
                inner_width,
                first_prefix=affects_prefix,
                subsequent_indent="  ",
            ):
                rows.append(_box_row(line))

    subject = _sanitize_body_text(
        question.get("subject_and_purpose") or question.get("text") or ""
    ).strip()
    subj_label = "Subject and purpose:"
    styled_subj = styler.colorize(subj_label, "bold")
    for line in _wrap_visible_block(
        subject,
        inner_width,
        first_prefix=f"{subj_label} ",
        styled_first_prefix=f"{styled_subj} ",
        subsequent_indent="",
    ):
        rows.append(_box_row(line))

    # Optional Earlier exchange section (between Subject and purpose and Evidence)
    clean_exchanges: list[tuple[str, str, str]] = []
    if prior_exchanges:
        for ex in prior_exchanges:
            if not isinstance(ex, Mapping):
                continue
            ex_qid = _sanitize_single_line(ex.get("question_id") or ex.get("qid") or "")
            ex_q = _sanitize_body_text(
                ex.get("subject_and_purpose") or ex.get("text") or ""
            ).strip()
            ex_ans = _sanitize_body_text(ex.get("answer") or "").strip()
            if ex_qid or ex_q or ex_ans:
                clean_exchanges.append((ex_qid, ex_q, ex_ans))

    if clean_exchanges:
        rows.append(_border_with_label(ml, mr, "Earlier exchange"))
        for ex_idx, (ex_qid, ex_q, ex_ans) in enumerate(clean_exchanges, 1):
            round_head = f"Round {ex_idx} ({ex_qid}):" if ex_qid else f"Round {ex_idx}:"
            styled_round_head = styler.colorize(round_head, "bold")
            for line in _wrap_visible_block(
                ex_q or "(question text unavailable)",
                inner_width,
                first_prefix=f"{round_head} ",
                styled_first_prefix=f"{styled_round_head} ",
                subsequent_indent="  ",
            ):
                rows.append(_box_row(line))
            reply_label = "  Your reply:"
            styled_reply_label = styler.colorize(reply_label, "bold")
            for line in _wrap_visible_block(
                ex_ans or "(no reply recorded)",
                inner_width,
                first_prefix=f"{reply_label} ",
                styled_first_prefix=f"{styled_reply_label} ",
                subsequent_indent="    ",
            ):
                rows.append(_box_row(line))

    # Evidence section
    rows.append(_border_with_label(ml, mr, "Evidence"))
    raw_evidence = question.get("evidence")
    evidence_items: list[str] = []
    if isinstance(raw_evidence, Sequence) and not isinstance(
        raw_evidence, (str, bytes)
    ):
        for item in raw_evidence:
            cleaned_ev = _sanitize_body_text(item).strip()
            if cleaned_ev:
                evidence_items.append(cleaned_ev)

    if evidence_items:
        for ev_item in evidence_items:
            for line in _wrap_visible_block(
                ev_item,
                inner_width,
                first_prefix="- ",
                subsequent_indent="  ",
            ):
                rows.append(_box_row(line))
    else:
        ev_none = (
            _sanitize_body_text(question.get("evidence_none_reason") or "").strip()
            or "No repository evidence recorded."
        )
        for line in _wrap_visible_block(ev_none, inner_width):
            rows.append(_box_row(line))

    # Options section (omitted for free_text or empty options)
    question_kind = _sanitize_single_line(question.get("question_kind"))
    parsed_options = _extract_options(question)
    if question_kind != "free_text" and parsed_options:
        rows.append(_border_with_label(ml, mr, "Options"))
        for idx, (opt_label, opt_desc) in enumerate(parsed_options, 1):
            opt_prefix_word = f"Option {idx}:"
            styled_opt_prefix = styler.colorize(opt_prefix_word, "bold")
            for line in _wrap_visible_block(
                opt_label,
                inner_width,
                first_prefix=f"{opt_prefix_word} ",
                styled_first_prefix=f"{styled_opt_prefix} ",
                subsequent_indent="  ",
            ):
                rows.append(_box_row(line))
            if opt_desc:
                for line in _wrap_visible_block(
                    opt_desc,
                    inner_width,
                    first_prefix="    ",
                    subsequent_indent="    ",
                ):
                    rows.append(_box_row(line))

    # Recommendation section
    rec_strength, rec_body = format_recommendation_parts(question)
    rows.append(_border_with_label(ml, mr, f"Recommendation ({rec_strength})"))
    for line in _wrap_visible_block(rec_body, inner_width):
        rows.append(_box_row(line))

    # Optional Uncertainty section (omitted when None or blank after stripping)
    uncertainty = _sanitize_body_text(question.get("uncertainty") or "").strip()
    if uncertainty:
        rows.append(_border_with_label(ml, mr, "Uncertainty"))
        for line in _wrap_visible_block(uncertainty, inner_width):
            rows.append(_box_row(line))

    rows.append(_border(f"{bl}{h * (box_width - 2)}{br}"))
    return "\n".join(rows)


def render_answer_hint(
    *,
    allow_free_text: bool = True,
    timeout: Optional[float] = None,
    has_options: bool = True,
) -> str:
    """Return the guidance line shown above ``Answer: `` for interactive runner prompts."""
    if has_options and allow_free_text:
        base = (
            "Enter an option number, or type a free-text answer "
            "(a decision, a question, or a request for more context)."
        )
    elif has_options and not allow_free_text:
        base = "Enter an option number."
    else:
        base = (
            "Type a free-text answer "
            "(a decision, a question, or a request for more context)."
        )

    if timeout is not None and timeout > 0:
        return f"{base} This prompt times out after {int(round(timeout))}s."
    return base


def render_timeout_notice(seconds: float, *, run_id: Optional[str] = None) -> str:
    """Return the timeout notice printed when an interactive question prompt expires."""
    n = int(round(seconds))
    rid = _sanitize_single_line(run_id) if run_id else ""
    if rid:
        return (
            f"Question prompt timed out after {n}s; the question stays parked. "
            f"Answer it later with: aw runs answer {rid}."
        )
    return (
        f"Question prompt timed out after {n}s; the question stays parked. "
        "Answer it later with: aw runs answer."
    )
