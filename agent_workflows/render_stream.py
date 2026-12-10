#!/usr/bin/env python3
"""Shared interactive streaming renderer for IPD-runner drivers.

This module holds the normalized progress/streaming render layer extracted from
``oc_runipd`` so any consumer (the OpenCode driver, the Antigravity driver, or a
future host adapter) can share a single definition instead of duplicating it:

- :data:`_ANSI_RESET`/:data:`_ANSI_CODES`/:data:`_ANSI_STRIP_RE` and the helpers
  :func:`_strip_ansi`/:func:`_one_line` are the coupled primitives.
- LIFECYCLE color and glyphs are NOT owned here. They resolve through the shared
  :mod:`agent_workflows.lifecycle_style` vocabulary via :func:`lifecycle_marker_and_color`
  (spec `40guz-bip54` R10.3). The module's own EVENT glyphs and severity colors
  (:data:`STATUS_GLYPHS`, :func:`_status_glyph_char`, :data:`EVENT_PREFIXES`) are a
  DIFFERENT axis that R10.3 explicitly permits this module to keep; do not fold them in.
- :class:`Palette` is a tiny colorizer that no-ops when color is disabled. The color
  decision (whether a TTY should be colored) is supplied BY THE CALLER, so this module
  does not own the duplicated ``should_color`` TTY logic (see runnernorm child 39how-yos11
  OQ-01; that consolidation is deferred).
- :func:`render_event` translates one raw JSONL event from ``opencode run --format json``
  into a concise, colored terminal line.
- :class:`Heartbeat` prints a periodic "still working" line when the child stream is quiet.

The behavior here is a byte-for-byte extraction; consumers keep identical rendered
output for the same event stream.
"""

from __future__ import annotations

import atexit
import contextlib
import datetime as dt
import json
import os
import re
import shutil
import signal
import sys
import threading
import time
import types
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, TextIO

from agent_workflows import agy_quota as _agy_quota
from agent_workflows import lifecycle_style as _LS
from agent_workflows import opencode_cli as _opencode_cli

# 80hip-cic19 (30suv-vaf93) E-01: import run_selection_policy for summarize_dispositions.
# This import is safe and does not create an import cycle: run_selection_policy's
# module-level first-party imports are exactly {selectors, status_set}, and neither
# transitive closure reaches render_stream, runner_shared, or either driver (F-08).
from agent_workflows import run_selection_policy
from agent_workflows import statusline_layout as _statusline_layout
from agent_workflows import term as _T

# ANSI SGR codes. Kept local because they are the EVENT/severity palette (see the module
# docstring), a different axis from lifecycle styling, which resolves through `_LS`/`_T`.
_ANSI_RESET = "\033[0m"
_ANSI_CODES = {
    "bold": "1",
    "dim": "2",
    "red": "31",
    "green": "32",
    "yellow": "33",
    "blue": "34",
    "magenta": "35",
    "cyan": "36",
    "gray": "90",
}
_ANSI_STRIP_RE = re.compile(r"\033\[[0-9;]*m")


# ==================================================================================================
# The LIFECYCLE seam (spec `40guz-bip54` R10.3, Sections 7.1 / 7.2, criterion A17)
# ==================================================================================================
#
# THE TABLE THAT USED TO LIVE HERE WAS THE SPEC'S WORKED EXAMPLE OF THE DEFECT. `_STATUS_COLOR`
# mapped `executed`, `reviewed`, `approved` AND `substantially-complete` ALL to one `green`, so the
# runner views painted READY work (`approved`, an unstarted plan) the same color as COMPLETED work
# (`executed`). That is precisely the collapse spec Section 5 exists to forbid ("Green is reserved
# for successful completion. Ready work is cyan, not green"), and because the table was re-exported
# into BOTH drivers and consumed by `runner_shared`, the one wrong palette reached every runner view.
# It is now resolved through `lifecycle_style`, where `approved` is `ready` (45 cyan) and `executed`
# is `done` (46 green).
#
# WHY THIS MODULE MAY IMPORT `term` AND `lifecycle_style` WHEN IT IMPORTS NOTHING ELSE FIRST-PARTY.
# The standing rule exists because `runner_shared` imports THIS module, so an import reaching back
# would cycle; the former guard in `tests/test_refusal_surfacing.py` was a code pin removed in
# `80db6750c` under P16 (the file was deleted in `19313eed`). These two do NOT reach back:
# measured over the transitive closure of ALL imports including function-local ones, `term` reaches
# only `lifecycle_style` and (lazily) `config`, and `lifecycle_style` reaches nothing first-party at
# all. Neither reaches `render_stream`, `runner_shared` or either driver, so the cycle the rule
# guarded against is unreachable through them. The convention is maintained by review.
#
# WHAT IS DELIBERATELY *NOT* LIFECYCLE IN THIS MODULE, because two of its keys look like lifecycle
# words and a grep-driven edit would fold them in: `STATUS_GLYPHS`/`STATUS_GLYPHS_ASCII` are keyed
# `completed`/`error`/`running`/`other` and are TOOL-EVENT outcomes; `EVENT_PREFIXES` is a tool
# CLASS table; and the severity colors in `render_event` are a severity axis. R10.3 permits all of
# them explicitly and criterion A18 requires proving they were not remapped. Leave them alone.


#: Runner-item statuses that mean "work is in flight", i.e. the only ones for which spec Section
#: 7.2 asks for an ACTION-AWARE activity overlay rather than the native mapping.
_IN_FLIGHT_ITEM_STATUSES = frozenset(("running", "in-flight", "in_flight"))


def resolve_item_lifecycle(
    status: str | None,
    *,
    action: str | None = None,
    activity: str | None = None,
) -> _LS.Resolved:
    """Resolve a RUNNER ITEM status (spec Section 7.2) through the shared resolver.

    ``activity`` is an ALREADY-DECIDED activity word (`verifying`, `integrating`, `recovering`, ...)
    for a caller that holds a signal `action` cannot express; see :func:`activity_for_item`.
    ``action`` is the queue item's action and supplies the `reviewing`/`executing` pair.

    AN ACTIVITY IS APPLIED ONLY TO AN IN-FLIGHT ITEM, and that guard is what criterion A8 is about:
    the activity overlay OUTRANKS the native mapping in Section 8's precedence, so passing one
    unconditionally would paint a FINISHED row as though its work were still running. A settled
    item resolves from its native status alone.

    AN UNRECOGNIZED ACTIVITY IS DROPPED RATHER THAN PASSED. `runner_shared.ACTION_CHOICES` includes
    `plan`, which `lifecycle_style.ACTIVITY_FROM_ACTION` deliberately does not map; handing it over
    resolves `unknown` and prints `?` for an item whose own `running` status already earns generic
    `active`. Section 7.2's wording is "action-aware activity from 7.1, OTHERWISE active", so
    falling back is what the spec asks for. This widens no vocabulary and hides no gap.
    """

    token = (status or "").strip().lower()
    chosen: str | None = None
    if token in _IN_FLIGHT_ITEM_STATUSES:
        for candidate in (activity, action):
            if not candidate:
                continue
            cand = str(candidate).strip().lower()
            if cand in _LS.ACTIVITY_FROM_ACTION or cand in _LS.ACTIVITY_STAGES:
                chosen = cand
                break
    return _T.resolve_lifecycle(_LS.FAMILY_RUNNER_ITEM, status, activity=chosen)


def resolve_reached_success_lifecycle(native_status: str | None) -> _LS.Resolved:
    """Resolve the `done` stage while PRINTING ``native_status`` as the word (Section 7.2).

    For the one caller that has already judged success by a rule the status alone cannot express:
    an EXECUTE item that ended `reviewed` did no work, so `runner_shared.item_reached_success`
    decides, and this renders that verdict as spec Section 5's `done` (`✓`, green 46) while keeping
    the item's own disposition as the printed word. Living HERE rather than at the call site is what
    keeps `runner_shared` to its single module-level first-party import.
    """

    return _LS.Resolved(
        stage=_LS.DONE,
        style=_LS.style_for(_LS.DONE),
        family=_LS.FAMILY_RUNNER_ITEM,
        native_status=native_status,
    )


def activity_for_item(
    item: dict[str, Any],
    *,
    telemetry_phase: str | None = None,
    is_verifier: bool = False,
) -> str | None:
    """The Section 7.1 activity a QUEUE ENTRY can actually signal, or ``None``.

    ACTION CARRIES ONLY TWO OF THE FIVE ACTIVITIES, measured rather than assumed:
    `runner_shared.INTEGRATION_ACTION_KINDS` is exactly `('execute', 'review')`. The other three
    live on DIFFERENT fields, so each is derived from the field that actually carries it:

        reviewing    `action == "review"`
        executing    `action == "execute"`
        verifying    active verifier/validate turn (`is_verifier` or `telemetry_phase == "validate"`),
                     or `item["verification_status"]` is present and still running
        integrating  `item["integration_signal"]` is present
        recovering   the retry / correction state (`correction_required`, a recovery attempt)

    PRECEDENCE IS MOST-SPECIFIC-FIRST and follows the run's own causal order: an active verifier
    turn is `verifying` even when `item["action"] == "execute"` or a prior attempt was a recovery,
    a lane being merged is `integrating` even though its action is `execute`, and an item being
    re-attempted is `recovering` even though it is also executing, because the narrower word is the
    one that tells an operator what the run is doing right now.

    Returns ``None`` when no signal is present, which lets the caller fall back to the item's native
    status (generic `active` for a `running` item). Deliberately NOT a guess: inventing an activity
    from an absent signal is what criterion A3's evidence rule forbids.

    Refuses a non-mapping entry by returning None, since an unreadable entry cannot signal any in-flight activity.
    """
    if not isinstance(item, Mapping):
        return None
    if is_verifier or str(telemetry_phase or "").strip().lower() == "validate":
        return _LS.VERIFYING

    def _present(value: Any) -> bool:
        return bool(value) and str(value).strip().lower() not in ("none", "unknown")

    if _present(item.get("correction_required")) or _present(item.get("recovery")):
        return _LS.RECOVERING
    attempts = item.get("attempts") or ()
    if isinstance(attempts, (list, tuple)) and any(
        isinstance(a, dict) and a.get("recovery") for a in attempts
    ):
        return _LS.RECOVERING
    if _present(item.get("integration_signal")):
        return _LS.INTEGRATING
    verify = item.get("verification_status")
    if _present(verify) and str(verify).strip().lower() in ("verifying", "running"):
        return _LS.VERIFYING
    action = item.get("action")
    if action:
        token = str(action).strip().lower()
        if token in _LS.ACTIVITY_FROM_ACTION:
            return _LS.ACTIVITY_FROM_ACTION[token]
    return None


class Palette:
    """Tiny colorizer: no-ops cleanly when color is disabled.

    TWO AXES, ONE FLAG. ``__call__`` emits this module's own EVENT/severity colors from
    :data:`_ANSI_CODES`; :meth:`status` and :meth:`lifecycle` emit LIFECYCLE styling resolved
    through the shared module. Both honor the single ``enabled`` decision the caller supplied,
    and both honor the resolved color depth tier, so pin 'none', `NO_COLOR`, a pipe and
    `TERM=dumb` stay escape-free on both axes (criterion A11).
    """

    def __init__(self, enabled: bool, *, use_unicode: bool = True) -> None:
        self.enabled = enabled
        self.use_unicode = use_unicode
        self._term: _T.Term | None = None

    def __call__(self, text: str, *styles: str) -> str:
        if not self.enabled or not styles:
            return text
        if self.lifecycle_term().lifecycle_depth() == _T.DEPTH_NONE:
            return text
        codes = ";".join(_ANSI_CODES[s] for s in styles if s in _ANSI_CODES)
        if not codes:
            return text
        return f"\033[{codes}m{text}{_ANSI_RESET}"

    def lifecycle_term(self) -> _T.Term:
        """The `Term` this palette renders lifecycle elements through, resolved ONCE.

        THE DEPTH RUNGS ARE SPLIT EXACTLY AS R9.3a.2 SPLITS THEM, and the reason matters. Rung 1
        ("is color on at all?") was ALREADY ANSWERED by the caller and is what ``enabled`` holds, so
        it is not re-derived here. Rungs 2 to 4 (a user's pinned depth, detected capability, then
        the 256 default) still have to be consulted, which is why ``override=True`` is passed: it
        tells :func:`term.resolve_color_depth` not to re-litigate rung 1 against a stream this
        object does not own. Constructing a `Term` WITHOUT a depth would instead re-run rung 1
        against `sys.stdout` and silently return `none` on a pipe, discarding the caller's decision.
        """

        if self._term is None:
            if self.enabled:
                self._term = _T.Term(
                    color=True,
                    unicode=self.use_unicode,
                    depth=_T.resolve_color_depth(override=True),
                )
            else:
                self._term = _T.Term(
                    color=False, unicode=self.use_unicode, depth=_T.DEPTH_NONE
                )
        return self._term

    def lifecycle(
        self,
        resolved: _LS.Resolved,
        text: str | None = None,
        *,
        bold: bool | None = None,
    ) -> str:
        """Style ``text`` (default: the native word) with ``resolved``'s lifecycle color and weight."""

        term = self.lifecycle_term()
        return term.style_lifecycle_text(
            _T.lifecycle_word(resolved) if text is None else text,
            resolved,
            bold=bold,
        )

    def lifecycle_glyph(self, resolved: _LS.Resolved, *, width: int = 0) -> str:
        """The Section 5 lifecycle GLYPH for ``resolved``, styled and padded by VISIBLE columns."""

        return self.lifecycle_term().format_lifecycle_marker(resolved, width=width)

    def status(self, status: str, *, action: str | None = None) -> str:
        """Style one RUNNER ITEM status word through the shared resolver (Section 7.2).

        KEPT AS A PUBLIC METHOD rather than removed, because it is re-exported into both drivers via
        `Palette` and instantiated there; deleting it would break a public surface at call time.
        Its BODY changed: it no longer reads a local color table.

        An unmapped status resolves `unknown` and still returns the word, which preserves the old
        contract that a new status word degrades to plain text rather than crashing a run.
        """

        return self.lifecycle(resolve_item_lifecycle(status, action=action), status)


def _strip_ansi(text: str) -> str:
    return _ANSI_STRIP_RE.sub("", text)


# ---------------------------------------------------------------------------------------------
# streamfmt (78jim-foc28) E-01/E-09: the canonical fixed-width event prefix grammar.
# ---------------------------------------------------------------------------------------------
#
# WIDTH POLICY, stated here because it is the one thing about this table that is NOT exact.
# `EVENT_PREFIX_PAD` is computed in CODEPOINTS (`len`), so the payload column is exact only for
# glyphs a terminal renders SINGLE-WIDTH. Measured with `unicodedata.east_asian_width`, five of
# the ten glyphs are `"A"` (AMBIGUOUS, i.e. terminal-dependent and commonly double-width in a
# CJK-configured terminal): `◀` U+25C0, `▶` U+25B6, `◇` U+25C7, `◈` U+25C8, `•` U+2022. The other five
# (`✎` U+270E, `⌕` U+2315, `☑` U+2611, `↳` U+21B3, `❯` U+276F) are `"N"` (Narrow). So do NOT
# claim every glyph is single-width: it is false for five of them, and on a terminal that
# resolves Ambiguous to two columns exactly those five rows shift by one column.
# `EVENT_PREFIXES_ASCII` (E-09) is the bounded fix: it substitutes the Ambiguous glyphs for
# narrow ASCII ones and is selected by the same `use_unicode` flag `format_statusline_lines`
# already threads for its box-drawing characters. A TRUE display-width helper (a wcwidth-style
# 0/1/2 table) is deliberately NOT built here; see the plan's deferred list.
EVENT_PREFIXES: dict[str, str] = {
    "read": "\u25c0 read:",  # ◀  EAW=A (see width policy above)
    "write": "\u25b6 write:",  # ▶  EAW=A
    "edit": "\u270e edit:",  # ✎  EAW=N
    "find": "\u2315 find:",  # ⌕  EAW=N
    "todo": "\u2611 todo:",  # ☑  EAW=N
    "diag": "\u25c7 diag:",  # ◇  EAW=A
    "think": "\u25c8 think:",  # ◈  EAW=A
    "child": "\u21b3 child:",  # ↳  EAW=N
    "bash": "\u276f bash:",  # ❯  EAW=N
    "tool": "\u2022 tool:",  # •  EAW=A
}

#: The narrow-safe table (E-09). ONLY the Ambiguous glyphs are substituted; the five Narrow
#: ones are already exact, so replacing them would lose information for no width gain. The
#: substitutions are 1:1 codepoint swaps, so both tables have identical per-key lengths and
#: therefore the same derived pad.
EVENT_PREFIXES_ASCII: dict[str, str] = {
    "read": "< read:",
    "write": "> write:",
    "edit": "\u270e edit:",
    "find": "\u2315 find:",
    "todo": "\u2611 todo:",
    "diag": "! diag:",
    "think": "~ think:",
    "child": "\u21b3 child:",
    "bash": "\u276f bash:",
    "tool": "- tool:",
}


def event_prefix_table(use_unicode: bool = True) -> dict[str, str]:
    """The prefix table for the requested width policy (E-09)."""
    return EVENT_PREFIXES if use_unicode else EVENT_PREFIXES_ASCII


def event_prefix_pad(use_unicode: bool = True) -> int:
    """The payload column offset, DERIVED from the prefix table rather than hardcoded.

    Deliberately computed instead of written as the literal `12`: a hardcoded constant is correct
    only until a longer label is added, and then it is silently wrong in a way no test notices.
    """
    table = event_prefix_table(use_unicode)
    return max(len(p) for p in table.values()) + 1


#: The pad for the default (Unicode) table, exposed as a module constant for callers that want it
#: without re-deriving. It is DERIVED, not written out; `event_prefix_pad()` is the definition.
EVENT_PREFIX_PAD = event_prefix_pad(True)

#: Per-status glyphs. `✓` and `✗` are Narrow; `…` (U+2026) and `•` (U+2022) are AMBIGUOUS, so the
#: narrow-safe table substitutes them for the same reason the four prefix glyphs are substituted.
#: OQ-01 (resolved): the status glyph is KEPT ALONGSIDE the tool-class prefix in a fixed
#: two-column gutter, rather than replaced by it. The two encode ORTHOGONAL axes (outcome versus
#: tool class) and a status conveyed only by COLOR would be invisible in a non-TTY transcript,
#: which is exactly where the 40 measured `error` tool events matter most. A constant-width
#: gutter keeps the payload column fixed, so alignment is unaffected by the merge.
STATUS_GLYPHS: dict[str, str] = {
    "completed": "\u2713",
    "error": "\u2717",
    "running": "\u2026",
    "other": "\u2022",
}
STATUS_GLYPHS_ASCII: dict[str, str] = {
    "completed": "+",
    "error": "x",
    "running": ".",
    "other": "-",
}


def _status_glyph_char(status: str, use_unicode: bool = True) -> tuple[str, str]:
    """Return ``(glyph, color)`` for a tool status, in the requested width policy."""
    table = STATUS_GLYPHS if use_unicode else STATUS_GLYPHS_ASCII
    if status == "completed":
        return table["completed"], "green"
    if status in ("error", "failed"):
        return table["error"], "red"
    if status in ("running", "pending", "in_progress"):
        return table["running"], "yellow"
    return table["other"], "gray"


def format_event_prefix(
    kind: str,
    pal: Palette | None = None,
    use_unicode: bool = True,
    style: str = "bold",
) -> str:
    """Render one padded, optionally colored event prefix.

    PADDING IS COMPUTED ON THE UNCOLORED TEXT and the ANSI escape is applied afterwards, because
    `len()` of a colorized string counts the invisible escape bytes and would leave every colored
    line short by exactly the escape length. `_strip_ansi` is the ANSI-aware measurement helper
    used by the tests that pin this invariant.
    """
    table = event_prefix_table(use_unicode)
    label = table.get(kind)
    if label is None:
        # An unmapped tool falls back to the canonical "tool" prefix
        label = table["tool"]
    padded = label.ljust(event_prefix_pad(use_unicode))
    if pal is None or not pal.enabled:
        return padded
    # Color the LABEL only; the trailing spaces stay outside the escape so a terminal that
    # mishandles a reset mid-run cannot paint the gutter.
    tail = padded[len(label) :]
    return pal(label, style) + tail


def _one_line(
    text: str,
    limit: int | None = 350,
    ellipsis: str = "\u2026",
) -> str:
    """Collapse whitespace/newlines to a single line and clip to ``limit`` VISIBLE columns.

    THE CLIP WAS SEVERING VARIATION SELECTORS (spec Section 9.4 bullet 1, criterion A15). It was
    `collapsed[: limit - 1]`, a raw CODEPOINT slice, so a boundary falling between a base character
    and its following U+FE0E dropped the selector and emitted the EMOJI presentation form of the
    glyph, which criterion A5 forbids outright. `⚠︎` (U+26A0 U+FE0E) and `↩︎` (U+21A9 U+FE0E) are
    both reachable here, since a streamed payload can carry any text.

    IT CONSUMES THE SHARED PRIMITIVE RATHER THAN A SECOND LOCAL GUESS, which is what Section 9.4
    requires ("MUST NOT create per-renderer width guesses"): `term.truncate_visible` never separates
    a zero-width code point from its base, measures in visible columns, and appends the ellipsis
    itself. The rendered result is unchanged for the ASCII-only payloads that are the common case.
    """
    collapsed = " ".join(text.split())
    if limit is None or limit <= 0:
        return collapsed
    return _T.truncate_visible(collapsed, limit, ellipsis=ellipsis)


def format_tokens(n: float) -> str:
    """Format token count into compact human-readable string with K/M/G suffix."""
    val = float(n)
    if val >= 1_000_000_000:
        return f"{val / 1_000_000_000:.2f}G"
    if val >= 1_000_000:
        return f"{val / 1_000_000:.2f}M"
    if val >= 1_000:
        return f"{val / 1_000:.2f}K"
    return str(int(val))


class StreamTracker:
    """Tracks cumulative usage metrics across streamed events in a run.

    LIFETIME, because two of the fields below are only correct if you know it: ONE tracker is
    constructed per driver INVOCATION (`oc_runipd.run_queue`) and passed to every queue item's
    turn, so everything accumulated here is RUN-SCOPED unless something resets it.

    * ``input_tokens``/``output_tokens``/``cache_tokens``/``cost`` are deliberately run-scoped
      totals (the statusline and the end-of-run summary both read them that way).
    * ``modified_files`` is likewise a RUN-SCOPED set, read by ``render_run_summary_table``'s
      banner ("Files touched: N"), which is a per-run report (streamfmt E-08).
    * ``todos`` is PER-TURN state and MUST be reset by ``begin_turn()`` at each turn start.
      Without that reset, the first ``todowrite`` of queue item 2 is diffed against item 1's
      final list and renders a transition that never happened. This only shows up on a
      multi-item queue, which is the normal case for `aw oc run all`.
    """

    def __init__(self) -> None:
        self.input_tokens: int = 0
        self.output_tokens: int = 0
        self.cache_tokens: int = 0
        self.cost: float = 0.0
        # streamfmt (78jim-foc28) E-02: the PREVIOUS todowrite item list for this TURN, used to compute
        # transitions. Items are the host's own dicts: `{content, status, priority}`.
        self.todos: list[dict[str, Any]] = []
        # streamfmt (78jim-foc28) E-03/E-08: every path an `edit` or `write` touched in this RUN.
        self.modified_files: set[str] = set()

    def begin_turn(self) -> None:
        """Reset PER-TURN state at the start of an agent turn (E-02).

        Only ``todos`` is reset. Token/cost totals and ``modified_files`` are run-scoped by
        design, so resetting them here would erase the run's own accounting.
        """
        self.todos = []

    def note_modified_file(self, path: str) -> None:
        if path:
            norm = path.replace("\\", "/")
            if norm.startswith(".aw/worktrees/"):
                parts = norm.split("/", 3)
                if len(parts) == 4 and parts[3]:
                    norm = parts[3]
            self.modified_files.add(norm)

    def update(
        self,
        inp: int = 0,
        out: int = 0,
        cache: int = 0,
        cost: float = 0.0,
    ) -> None:
        self.input_tokens += inp
        self.output_tokens += out
        self.cache_tokens += cache
        self.cost += cost

    def seed_from_state(self, state: Mapping[str, Any] | None) -> None:
        """Seed cumulative run cost and token totals from persisted attempts in ``state['queue']``.

        Prevents driver restarts/resumes from resetting the live statusbar's Spend and Tokens back
        to zero (backlog ``66zir-fes16``). Reads each attempt's ``cost`` and ``tokens`` (and any nested
        ``verification`` usage dict), ignoring malformed or non-numeric fields.
        """
        if not isinstance(state, Mapping):
            return
        queue = state.get("queue")
        if not isinstance(queue, list):
            return

        def _accumulate_usage(rec: Mapping[str, Any]) -> None:
            raw_cost = rec.get("cost")
            if raw_cost is not None:
                try:
                    self.cost += float(raw_cost)
                except (TypeError, ValueError):
                    pass
            tok = rec.get("tokens")
            if isinstance(tok, Mapping):
                for key, attr in (
                    ("input", "input_tokens"),
                    ("input_tokens", "input_tokens"),
                    ("output", "output_tokens"),
                    ("output_tokens", "output_tokens"),
                    ("cache", "cache_tokens"),
                    ("cache_tokens", "cache_tokens"),
                ):
                    if key in tok and tok[key] is not None:
                        # Prefer canonical short key if both short and long are present.
                        if key.endswith("_tokens") and key[:-7] in tok:
                            continue
                        try:
                            setattr(self, attr, getattr(self, attr) + int(tok[key]))
                        except (TypeError, ValueError):
                            pass
                if "cache" not in tok and "cache_tokens" not in tok:
                    for ck in ("cache_read", "cache_write"):
                        if tok.get(ck) is not None:
                            try:
                                self.cache_tokens += int(tok[ck])
                            except (TypeError, ValueError):
                                pass
            else:
                for key, attr in (
                    ("input_tokens", "input_tokens"),
                    ("output_tokens", "output_tokens"),
                    ("cache_tokens", "cache_tokens"),
                ):
                    if rec.get(key) is not None:
                        try:
                            setattr(self, attr, getattr(self, attr) + int(rec[key]))
                        except (TypeError, ValueError):
                            pass

        for entry in queue:
            if not isinstance(entry, Mapping):
                continue
            attempts = entry.get("attempts")
            if not isinstance(attempts, list):
                continue
            for att in attempts:
                if not isinstance(att, Mapping):
                    continue
                _accumulate_usage(att)
                ver = att.get("verification")
                if isinstance(ver, Mapping) and (
                    ver.get("cost") is not None or ver.get("tokens") is not None
                ):
                    _accumulate_usage(ver)


def todo_items_from_state(state: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Extract the todo item list from a ``todowrite`` tool state (E-02).

    READS ``metadata.todos``, NOT ``state.title``. Measured over 984 real `todowrite` events,
    `title` is only ever the string `"<N> todos"` (top values `0 todos` x164, `1 todos` x124,
    `4 todos` x110), i.e. it carries a count and nothing else, while `metadata.todos` is the full
    item list with keys exactly `{content, status, priority}` (`metadata.truncated` was `False` in
    982 of 982 cases). `input.todos` carries the same list (0 length mismatches over 981 paired
    samples), so it is the FALLBACK for a metadata-less event rather than the primary source.

    Returns None when neither source is present, so the caller can degrade instead of inventing
    an empty list (which would render a bogus "initialized 0 tasks").
    """
    for container_key in ("metadata", "input"):
        container = state.get(container_key)
        if isinstance(container, dict):
            todos = container.get("todos")
            if isinstance(todos, list):
                return [t for t in todos if isinstance(t, dict)]
    return None


def _todo_title(item: dict[str, Any]) -> str:
    return _one_line(str(item.get("content") or ""), 60)


def format_todo_transition(
    prev: list[dict[str, Any]] | None,
    curr: list[dict[str, Any]],
) -> str:
    """Format the state TRANSITION between two todo lists (E-02).

    HANDLES THE FOUR REAL STATUS VALUES the corpus contains, so this cannot raise or misreport on
    live input: `completed` (3,438 occurrences), `pending` (3,246), `in_progress` (837) and
    `cancelled` (4). `cancelled` is counted as NEITHER done nor active: a cancelled task was not
    accomplished, so folding it into "done" would inflate progress.

    ALSO HANDLES ZERO AND MANY ACTIVE TASKS. The count of `in_progress` items per event is NOT
    always 1 (measured 1 x797, 0 x169, 2 x10, 3 x4, 4 x2), so a format assuming exactly one
    active task is wrong for 185 of 984 events. Zero active renders `no active task`; multiple
    active render as a comma-joined list.

    ``prev`` of None means "no tracker was supplied", so no transition can be computed and a
    SNAPSHOT is rendered instead of a fabricated transition.
    """
    total = len(curr)
    done = sum(1 for t in curr if t.get("status") == "completed")
    cancelled = sum(1 for t in curr if t.get("status") == "cancelled")
    pending = sum(1 for t in curr if t.get("status") == "pending")
    active = [_todo_title(t) for t in curr if t.get("status") == "in_progress"]

    if active:
        active_part = "active " + ", ".join(f'"{t}"' for t in active)
    else:
        active_part = "no active task"

    if prev is None:
        return f"{total} tasks ({done} done, {len(active)} active)"

    if total == 0:
        return "0 tasks"

    if not prev:
        head = f"initialized {total} tasks ({len(active)} active, {pending} pending"
        if cancelled:
            head += f", {cancelled} cancelled"
        return head + ")"

    if done == total:
        return f"all {total} tasks completed"

    prev_status = {
        str(t.get("content") or ""): t.get("status")
        for t in prev
        if isinstance(t, dict)
    }
    newly_completed = [
        _todo_title(t)
        for t in curr
        if t.get("status") == "completed"
        and prev_status.get(str(t.get("content") or "")) != "completed"
    ]
    counter = f"[{done}/{total} done]"
    if newly_completed:
        finished = ", ".join(f'"{t}"' for t in newly_completed)
        return f"{counter}: completed {finished} -> {active_part}"
    return f"{counter}: {active_part}"


def _relativize_path(
    raw: str,
    repo_root: str | Path | None = None,
    work_dir: str | Path | None = None,
) -> str:
    """Render a file path repo-relative when it is inside the repo (E-03).

    Both `metadata.filediff.file` (edit) and `metadata.filepath` (write) are ABSOLUTE in the
    corpus. An absolute path is noisier to read and is also what `aw sanitize --agent` flags if it
    ever reaches a shared artifact, so it is relativized against the repo root when one is known
    and against the process cwd otherwise. When the agent runs inside an isolated lane worktree
    (`work_dir`), relativizing against `repo_root` preserves `.aw/worktrees/<lane>/...` so the
    displayed path is the actual path from the repository root rather than a worktree-local path.
    """
    if not raw:
        return raw
    candidate = Path(raw)
    # A ROOTED path is a relativization candidate even without a drive: on Windows `/repo/x`
    # is rooted but not `is_absolute()`, and it is still not a repo-relative path.
    if not (candidate.is_absolute() or candidate.root):
        if work_dir and repo_root:
            raw_posix = raw.replace("\\", "/")
            if not raw_posix.startswith(".aw/worktrees/"):
                w_path = Path(work_dir)
                r_path = Path(repo_root)
                for w_cand, r_cand in (
                    (w_path, r_path),
                    (w_path.resolve(), r_path.resolve()),
                ):
                    try:
                        rel = (w_cand / candidate).relative_to(r_cand).as_posix()
                        if rel != ".":
                            return rel
                    except (ValueError, OSError):
                        continue
        return raw
    roots: list[Path] = []
    if repo_root:
        roots.append(Path(repo_root))
    if work_dir:
        roots.append(Path(work_dir))
    try:
        roots.append(Path.cwd())
    except OSError:
        pass
    for root in roots:
        try:
            return candidate.relative_to(root).as_posix()
        except ValueError:
            try:
                return candidate.resolve().relative_to(root.resolve()).as_posix()
            except (ValueError, OSError):
                continue
    return raw


def format_edit_payload(
    state: dict[str, Any],
    repo_root: str | Path | None = None,
    work_dir: str | Path | None = None,
) -> str | None:
    """Format an `edit` tool payload as ``<path> (+A, -D)`` (E-03).

    `filediff` EXISTS ON `edit` ONLY. Measured over every `filediff` occurrence in the corpus
    (4,685 dict-valued instances, 4,663 of them on the `edit` tool and ZERO on any other tool),
    `state.metadata.filediff` is a dict with keys exactly `{file, patch, additions, deletions}`
    and `additions`/`deletions` are `int` in 4,685 of 4,685 cases (no string coercion needed).
    """
    metadata = state.get("metadata")
    if not isinstance(metadata, dict):
        return None
    diff = metadata.get("filediff")
    if not isinstance(diff, dict):
        return None
    path = _relativize_path(str(diff.get("file") or ""), repo_root, work_dir=work_dir)
    adds = diff.get("additions")
    dels = diff.get("deletions")
    if isinstance(adds, int) and isinstance(dels, int):
        stat = f" (+{adds}, -{dels})"
    else:
        stat = ""
    return f"{path}{stat}" if path else None


def format_write_payload(
    state: dict[str, Any],
    repo_root: str | Path | None = None,
    work_dir: str | Path | None = None,
) -> str | None:
    """Format a `write` tool payload as ``<path> (new file|overwrote, N lines)`` (E-03).

    `write` HAS NO `filediff` AND NO LINE COUNT, so nothing here may read one. Measured over 480
    completed `write` events, `state.metadata` keys are exactly
    `{diagnostics, filepath, exists, truncated}` and `metadata.filediff` was `None` in 480 of 480.
    The line count is therefore DERIVED from `input.content`, and the new-versus-overwrite word
    comes from `metadata.exists` (measured `False` x465, `True` x15). With no `input.content` the
    path renders with NO count, because guessing one would print a confident wrong number.
    """
    metadata = state.get("metadata")
    metadata = metadata if isinstance(metadata, dict) else {}
    inp = state.get("input")
    inp = inp if isinstance(inp, dict) else {}
    raw_path = str(metadata.get("filepath") or inp.get("filePath") or "")
    if not raw_path:
        return None
    path = _relativize_path(raw_path, repo_root, work_dir=work_dir)
    word = "overwrote" if metadata.get("exists") else "new file"
    content = inp.get("content")
    if isinstance(content, str):
        lines = len(content.splitlines())
        return f"{path} ({word}, {lines} lines)"
    return f"{path} ({word})"


def format_read_payload(
    state: dict[str, Any],
    repo_root: str | Path | None = None,
    work_dir: str | Path | None = None,
) -> str | None:
    """Format a `read` tool payload as ``<path> (lines A-B of T)`` (E-04, verbose tier).

    THERE IS NO BYTE SIZE ANYWHERE in a read payload: measured over 2,110 `read` events, zero
    carry any `bytes`/`size`/`byteSize` field. The available context is the LINE RANGE, from
    `metadata.display.lineStart`/`lineEnd`/`totalLines` (present on 2,103 of 2,103 read events
    that carry a display block) with `input.offset`/`limit` as the fallback (both present on 1,543
    of 2,110, neither on 509).
    """
    metadata = state.get("metadata")
    metadata = metadata if isinstance(metadata, dict) else {}
    inp = state.get("input")
    inp = inp if isinstance(inp, dict) else {}
    display = metadata.get("display")
    display = display if isinstance(display, dict) else {}
    raw_path = str(display.get("path") or inp.get("filePath") or "")
    if not raw_path:
        return None
    path = _relativize_path(raw_path, repo_root, work_dir=work_dir)
    start = display.get("lineStart")
    end = display.get("lineEnd")
    total = display.get("totalLines")
    if isinstance(start, int) and isinstance(end, int):
        span = f" (lines {start}-{end}"
        span += f" of {total})" if isinstance(total, int) else ")"
        return f"{path}{span}"
    offset = inp.get("offset")
    limit = inp.get("limit")
    if isinstance(offset, int) and isinstance(limit, int):
        return f"{path} (lines {offset}-{offset + limit})"
    return path


def format_find_payload(tool: str, state: dict[str, Any]) -> str:
    """Format a `grep`/`glob` payload with its hit count (E-04, verbose tier).

    THE TWO TOOLS USE DIFFERENT FIELD NAMES: `grep` reports `metadata.matches` (47 events) and
    `glob` reports `metadata.count` (21 events). A single lookup would silently render no count
    for one of them, so both are read and the first present one wins.
    """
    metadata = state.get("metadata")
    metadata = metadata if isinstance(metadata, dict) else {}
    inp = state.get("input")
    inp = inp if isinstance(inp, dict) else {}
    query = str(inp.get("pattern") or inp.get("query") or "")
    hits = metadata.get("matches")
    if not isinstance(hits, int):
        hits = metadata.get("count")
    head = f"{tool} {query}".strip() if query else tool
    if isinstance(hits, int):
        noun = "hit" if hits == 1 else "hits"
        return f"{head} ({hits} {noun})"
    return head


#: Tool name -> prefix key in `EVENT_PREFIXES`. A tool NOT listed here keeps its own name as the
#: label (see `format_event_prefix`), so a newly introduced host tool still renders in grammar.
#: Measured tool mix over 27,673 `tool_use` events: `bash` 19,289 (69.7%), `edit` 4,721 (17.1%),
#: `read` 2,110 (7.6%), `todowrite` 984 (3.6%), `write` 488 (1.8%), `grep` 47, `glob` 21, `task` 11.
TOOL_PREFIX_KIND: dict[str, str] = {
    "bash": "bash",
    "edit": "edit",
    "write": "write",
    "read": "read",
    "grep": "find",
    "glob": "find",
    "todowrite": "todo",
    "task": "child",
}

#: Tools suppressed at the DEFAULT verbosity tier (level 0), surfaced at `-v` (level 1).
#:
#: THE REASON IS SIGNAL, NOT VOLUME, and it must not be misstated as flood control. Measured
#: across 380 sessions and 27,673 `tool_use` events, `read`+`grep`+`glob` are 7.9% of tool calls
#: (median 3 per session, mean 5.7, max 53) while `bash`, which the default tier KEEPS, is 69.7%
#: (median 28, max 219) and `text` narration is 41.7% of all rendered lines. Hiding 7.9% while
#: keeping 69.7% cannot be described as reducing flooding. The defensible reason is that a read or
#: a glob does not CHANGE the repository and so is low-signal for an operator watching for
#: effects, whereas `bash`, `edit` and `write` are the mutating operations.
VERBOSE_ONLY_TOOLS = frozenset({"read", "grep", "glob"})

_SYSTEM_PROTOCOL_MSG_RE = re.compile(r"\[System:\s*Empty\b[^\]]*\]", re.IGNORECASE)


def strip_system_protocol_prefix(text: str) -> str:
    """Strip a leading run of synthetic platform protocol placeholders from text.

    THE STRIP IS ANCHORED TO A LEADING RUN: the placeholder sits at position 0 in
    4,058 of 4,059 occurrences across historical session logs (F-3). Anchoring to a
    leading run prevents deleting the placeholder when an agent legitimately quotes it
    mid-sentence inside genuine narration (F-4).

    FILTERING IS DISPLAY ONLY: raw session logs under ``.aw/records/runs/`` are written
    and flushed before rendering, preserving the complete transcript on disk (F-5).

    The Antigravity driver imports this helper for unevidenced host parity on unparseable
    lines (F-9), ensuring identical suppression across hosts without duplicating logic.
    """
    s = text.lstrip()
    while True:
        match = _SYSTEM_PROTOCOL_MSG_RE.match(s)
        if not match:
            break
        s = s[match.end() :].lstrip()
    return s.strip()


def host_error_of_event(event: Any) -> tuple[str, str] | None:
    """Extract host error (name, message) from an OpenCode, Antigravity, or Codex session event.

    Pure helper shared between render_event and session log scanners (IPD 81cop-gid51 E-02).
    Returns (name, message) bounded to one line (name <= 80 chars, message <= 300 chars),
    or None if the event is not an error/failed-result event.
    """
    if not isinstance(event, dict):
        return None
    etype = event.get("type")
    if etype == "error":
        err = event.get("error")
        err_dict = err if isinstance(err, dict) else {}
        name = str(err_dict.get("name") or "error")
        data = err_dict.get("data")
        message = ""
        if isinstance(data, dict):
            message = str(data.get("message") or "")
        elif isinstance(data, str):
            message = data
        if not message:
            message = str(err_dict.get("message") or "")
        if not message:
            if isinstance(err, str):
                message = err
            elif event.get("message") is not None:
                message = str(event.get("message") or "")
        return _one_line(name, 80), _one_line(message, 300)
    if etype == "turn.failed":
        err = event.get("error")
        message = ""
        if isinstance(err, dict):
            raw_msg = err.get("message")
            if raw_msg is not None and str(raw_msg):
                message = str(raw_msg)
            elif err:
                message = str(err)
        elif err is not None:
            message = str(err)
        if not message and event.get("message") is not None:
            message = str(event.get("message") or "")
        return _one_line("turn.failed", 80), _one_line(message, 300)
    event_type = event.get("event")
    if event_type == "result":
        res = event.get("result")
        res = res if isinstance(res, dict) else {}
        status = str(res.get("status", "UNKNOWN"))
        if status != "SUCCESS":
            err = res.get("error")
            err_str = str(err) if err is not None else ""
            return _one_line(status, 80), _one_line(err_str, 300)
    return None


def scan_last_host_error(log_path: Path | str | None) -> tuple[str, str] | None:
    """Scan a session log for the LAST host error event and return (name, message) or None.

    Pure, safe scanner (IPD 81cop-gid51 E-02). An unreadable or missing log yields nothing
    and never raises.
    """
    if not log_path:
        return None
    p = Path(log_path)
    if not p.is_file():
        return None
    last_err: tuple[str, str] | None = None
    try:
        with p.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line or not (line.startswith("{") and line.endswith("}")):
                    continue
                try:
                    ev = json.loads(line)
                except Exception:
                    continue
                err = host_error_of_event(ev)
                if err is not None:
                    last_err = err
    except Exception:
        return None
    return last_err


def render_event(  # type: ignore[return]  # checker-limitation: intentional fallthrough returns None for unrendered events (PR-006)
    raw_line: str,
    pal: Palette,
    tracker: StreamTracker | None = None,
    verbosity: int = 0,
    use_unicode: bool = True,
    repo_root: str | Path | None = None,
    work_dir: str | Path | None = None,
) -> str | None:
    """Translate one raw JSONL event from `opencode run --format json` into a
    concise, colored terminal line.

    VERBOSITY TIERS (streamfmt 78jim-foc28 E-04):

    * ``verbosity=0`` (default): narration, `bash`, `edit`/`write` with their stats, todo
      transitions, subagent lifecycle, and errors. `read`/`grep`/`glob` are SUPPRESSED (see
      `VERBOSE_ONLY_TOOLS` for why, which is signal and not volume).
    * ``verbosity=1`` (`-v`): additionally surfaces `read` with its LINE RANGE and `find`
      (`grep`/`glob`) with its hit count.
    * ``verbosity=2`` (`-vv`): additionally surfaces the `filediff.patch` hunk for an edit and the
      `metadata.diagnostics` payload.

    ``quiet`` IS NOT A TIER HERE. `output_mode == "quiet"` is implemented by the CALL SITE, which
    simply does not call this function (`oc_runipd.py`'s stream loop branches `raw`/`clean` and
    falls through for `quiet`). Adding a second suppression path inside the renderer would give
    the same policy two owners that could disagree.
    """
    line = raw_line.rstrip("\n")
    if not line.strip():
        return None
    trunc_ellipsis = "[\u2026]" if use_unicode else "[...]"
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        if not strip_system_protocol_prefix(line):
            return None
        return pal(_one_line(line, 350, ellipsis=trunc_ellipsis), "dim")
    etype = event.get("type")
    part = event.get("part") or {}
    if etype == "text":
        text = part.get("text") or ""
        text = strip_system_protocol_prefix(text)
        text = _one_line(text, 400)
        if not text:
            return None
        prefix = format_event_prefix("think", pal, use_unicode, style="cyan")
        return f"{prefix}{text}"
    if etype == "error":
        # streamfmt (78jim-foc28) E-04: this branch DID NOT EXIST, so a real observed event
        # (`{"type":"error","error":{"name":"UnknownError","data":{"message":"The operation timed
        # out."}}}`) rendered as `None` and the operator saw nothing at all. It is rendered at
        # EVERY verbosity level, deliberately and without a tier check: an error is the one event
        # class that must never be filtered by a display preference.
        # Factored via host_error_of_event (81cop-gid51 E-02).
        host_err = host_error_of_event(event)
        name, message = host_err if host_err is not None else ("error", "")
        body = f"{name}: {message}" if message else name
        prefix = format_event_prefix("diag", pal, use_unicode, style="red")
        return prefix + pal(_one_line(body, 300), "red")

    if etype == "tool_use":
        part = _opencode_cli.normalize_tool_part(part)
        state = part.get("state") or {}
        tool = part.get("tool") or "tool"
        status = state.get("status") or ""
        if tool in VERBOSE_ONLY_TOOLS and verbosity < 1:
            return None

        kind = TOOL_PREFIX_KIND.get(tool, "tool")
        payload: str | None = None
        extra_lines: list[str] = []

        if tool == "edit":
            payload = format_edit_payload(state, repo_root, work_dir=work_dir)
            if tracker is not None:
                metadata = state.get("metadata")
                if isinstance(metadata, dict):
                    diff = metadata.get("filediff")
                    if isinstance(diff, dict) and diff.get("file"):
                        tracker.note_modified_file(
                            _relativize_path(
                                str(diff["file"]), repo_root, work_dir=work_dir
                            )
                        )
            if verbosity >= 2:
                metadata = state.get("metadata")
                if isinstance(metadata, dict):
                    diff = metadata.get("filediff")
                    if isinstance(diff, dict) and isinstance(diff.get("patch"), str):
                        for hunk in diff["patch"].splitlines():
                            extra_lines.append(
                                pal(
                                    "      "
                                    + _one_line(hunk, 350, ellipsis=trunc_ellipsis),
                                    "dim",
                                )
                            )
        elif tool == "write":
            payload = format_write_payload(state, repo_root, work_dir=work_dir)
            if tracker is not None:
                metadata = state.get("metadata")
                metadata = metadata if isinstance(metadata, dict) else {}
                if metadata.get("filepath"):
                    tracker.note_modified_file(
                        _relativize_path(
                            str(metadata["filepath"]), repo_root, work_dir=work_dir
                        )
                    )
        elif tool == "read":
            payload = format_read_payload(state, repo_root, work_dir=work_dir)
        elif tool in ("grep", "glob"):
            payload = format_find_payload(tool, state)
        elif tool == "todowrite":
            todos = todo_items_from_state(state)
            if todos is not None:
                prev = None if tracker is None else list(tracker.todos)
                payload = format_todo_transition(prev, todos)
                if tracker is not None:
                    tracker.todos = [dict(t) for t in todos]

        if payload is None:
            title = state.get("title") or ""
            if not title:
                inp = state.get("input")
                if isinstance(inp, dict):
                    title = _one_line(
                        json.dumps(inp, sort_keys=True), 350, ellipsis=trunc_ellipsis
                    )
            payload = _one_line(title, 350, ellipsis=trunc_ellipsis)
        else:
            payload = _one_line(payload, 350, ellipsis=trunc_ellipsis)

        if kind == "tool":
            if payload:
                if not payload.startswith(f"{tool}:") and not payload.startswith(
                    f"{tool} "
                ):
                    payload = f"{tool}: {payload}"
            else:
                payload = str(tool)

        if verbosity >= 2:
            metadata = state.get("metadata")
            if isinstance(metadata, dict):
                diagnostics = metadata.get("diagnostics")
                if diagnostics:
                    extra_lines.append(
                        pal(
                            "      "
                            + _one_line(
                                json.dumps(diagnostics, sort_keys=True, default=str),
                                200,
                            ),
                            "dim",
                        )
                    )

        if status in ("error", "failed"):
            prefix_style = "red"
        elif status in ("running", "pending", "in_progress"):
            prefix_style = "yellow"
        else:
            prefix_style = "bold"
        prefix = format_event_prefix(kind, pal, use_unicode, style=prefix_style)
        head = f"{prefix}{payload}" if payload else prefix.rstrip()
        if extra_lines:
            return "\n".join([head, *extra_lines])
        return head
    if etype == "step_finish":
        tok_dict = part.get("tokens") or {}
        cost_raw = part.get("cost")
        if not tok_dict and cost_raw is None:
            return None

        inp = tok_dict.get("input") or 0
        out = tok_dict.get("output") or 0
        cache_raw = tok_dict.get("cache") or 0
        if isinstance(cache_raw, dict):
            cache_val = (cache_raw.get("read") or 0) + (cache_raw.get("write") or 0)
        elif isinstance(cache_raw, (int, float)):
            cache_val = int(cache_raw)
        else:
            cache_val = 0

        cost = cost_raw or 0.0

        if tracker is not None:
            tracker.update(inp=inp, out=out, cache=cache_val, cost=cost)

        return None


def format_compact_tokens(n: float) -> str:
    """Format token count into compact string with k/m/g suffix (e.g. 24.5k, 4.1k, 1.2M)."""
    val = float(n)
    if val >= 1_000_000_000:
        s = f"{val / 1_000_000_000:.1f}".rstrip("0").rstrip(".")
        return f"{s}g"
    if val >= 1_000_000:
        s = f"{val / 1_000_000:.1f}".rstrip("0").rstrip(".")
        return f"{s}m"
    if val >= 1_000:
        s = f"{val / 1_000:.1f}".rstrip("0").rstrip(".")
        return f"{s}k"
    return str(int(val))


_FRACTIONAL_BLOCKS = ["", "▏", "▎", "▍", "▌", "▋", "▊", "▉", "█"]


def format_progress_bar(
    current: int, total: int, width: int = 10, use_unicode: bool = True
) -> str:
    """Format a block progress bar with blank spaces and fraction eighths (e.g. ' 0/80  [          ]   0.00%')."""
    if total <= 0:
        frac = 0.0
        tot_str = "0"
        cur_str = "0"
    else:
        frac = max(0.0, min(1.0, float(current) / float(total)))
        tot_str = str(total)
        cur_str = f"{current:>{len(tot_str)}}"

    if use_unicode:
        eighths = int(round(frac * width * 8))
        full = eighths // 8
        rem = eighths % 8
        if rem > 0 and full < width:
            bar = "█" * full + _FRACTIONAL_BLOCKS[rem] + " " * (width - full - 1)
        else:
            bar = "█" * full + " " * (width - full)
    else:
        if width <= 0:
            bar = ""
        else:
            full = int(frac * width)
            if frac > 0.0 and full == 0:
                full = 1
            if frac < 1.0 and full == width:
                full = max(0, width - 1)
            bar = "#" * full + " " * (width - full)

    pct = int(round(frac * 100))
    return f"{cur_str}/{tot_str}  [{bar}] {pct:>3}%"


def format_stall_countdown(
    remaining: float | None, progress_source: str | None = None
) -> str:
    """Render the stall-kill countdown for the live display.

    ``remaining`` MUST come from the watchdog that actually kills the turn (see
    ``StallWatchdog.remaining``), never from a second independent timestamp.

    Returns ``""`` when ``remaining`` is None, i.e. when no stall timeout is configured
    (``--stall-timeout 0``). Claiming a countdown in that case would be a lie: nothing is
    going to kill the turn.
    """
    if remaining is None:
        return ""
    secs = max(0, int(remaining))
    mins, rem = divmod(secs, 60)
    label = f"kill in {mins}m{rem:02d}s" if mins else f"kill in {rem}s"
    if progress_source:
        return f"{label} (last: {progress_source})"
    return label


ACTION_DISPLAY_MAP: dict[str, str] = {
    "review": "Review",
    "execute": "Execute",
    "exec": "Execute",
    "graduate": "Graduat",
    "graduat": "Graduat",
    "validate": "Validat",
    "validat": "Validat",
    "orchestrate": "Orchest",
    "orchest": "Orchest",
}

ARTIFACT_DISPLAY_MAP: dict[str, str] = {
    "ipd": "IPD",
    "plan": "IPD",
    "child": "IPD",
    "orchestrator": "IPD",
    "spec": "Spec",
    "prompt": "Prompt",
    "roadmap": "Roadmap",
    "walkthrough": "Walkthr",
    "walkthr": "Walkthr",
    "backlog": "Backlog",
}


#: The statusline label for each Section 7.1 ACTIVITY. Full readable words are used on responsive
#: columns (`_pad_pair` still truncates cleanly on ultra-narrow widths).
ACTIVITY_DISPLAY_MAP: dict[str, str] = {
    _LS.REVIEWING: "Reviewing",
    _LS.EXECUTING: "Executing",
    _LS.VERIFYING: "Validating",
    _LS.INTEGRATING: "Integrating",
    _LS.RECOVERING: "Recovering",
    _LS.ACTIVE: "Active",
    _LS.WAITING_INPUT: "Waiting",
}

#: Statusline-only Unicode glyph overrides (ASCII fallback still uses `_LS.glyph_for`).
#: Keeps `lifecycle_style._STAGE_ROWS` spec-normative while showing the microscope glyph on the
#: live statusbar during validation phases (matching `tab_status.STATE_VALIDATING`).
_STATUSLINE_ACTIVITY_UNICODE_GLYPHS: dict[str, str] = {
    _LS.VERIFYING: "\U0001f52c",  # 🔬
}

#: Normalized statusline label for progress sources.
#: Equal-sized labels (logs, task, chat, out) ensure the statusbar width stays invariant.
PROGRESS_SOURCE_DISPLAY_MAP: dict[str, str] = {
    "session": "logs",
    "logs": "logs",
    "task": "task",
    "transcript": "chat",
    "subagent": "chat",
    "chat": "chat",
    "stdout": "out",
    "out": "out",
    "gate": "gate",
    "suite": "test",
    "test": "test",
    "lock": "lock",
    "integrating": "int",
    "int": "int",
    "coord": "ctrl",
    "ctrl": "ctrl",
}


def format_progress_source_tag(source: str | None) -> str:
    """Format the progress source into a fixed-width 4-char tag (or 4 spaces when detached).

    Always returns exactly 4 visible characters without parentheses.
    """
    if not source:
        return "    "
    norm = PROGRESS_SOURCE_DISPLAY_MAP.get(str(source).strip().lower(), "out")
    if norm == "out":
        return "out "
    if len(norm) < 4:
        return f"{norm:<4}"
    return norm[:4]


def format_action_label(action: str | None) -> str:
    """Format the workflow action into a compact statusline column label (max 7 chars).

    Supported: Review, Execute, Graduat (Graduate), Validat (Validate), Orchest (Orchestrate).
    """
    if not action:
        return "Review"
    key = action.strip().lower()
    return ACTION_DISPLAY_MAP.get(
        key, _T.truncate_visible(action.strip(), 7).capitalize()
    )


def format_activity_cell(
    activity: str | None,
    pal: Palette | None = None,
) -> tuple[str, int]:
    """The statusline ACTIVITY cell as ``(rendered, visible_width)``, or ``("", 0)`` for none.

    THE WIDTH IS RETURNED RATHER THAN MEASURED BY THE CALLER, and that is the whole point of this
    helper rather than an f-string at the call site. Spec Section 9.4 forbids `len(styled_text)` as a
    column measurement, and this cell is exactly where that breaks: the `recovering` glyph `↩︎` is
    U+21A9 PLUS U+FE0E, so `len()` reports 2 for a 1-column grapheme AND counts every ANSI byte when
    color is on. Both errors are silent and both shift the box by a column. The visible width comes
    from `term.visible_width`, the one shared measurement, so the cell aligns whether or not the
    glyph carries a variation selector and whether or not it is styled.

    RETURNS `("", 0)` WHEN THERE IS NO ACTIVITY, which keeps a statusline with no live signal
    BYTE-IDENTICAL to the pre-conversion output. That is deliberate: the box layout was pinned
    byte-for-byte by `tests/test_render_stream.py` (deleted in `19313eed`; no live guard currently
    asserts this byte-for-byte pin), and an unconditional glyph would have changed every statusline
    in the suite while proving nothing about the activity path.
    """

    if not activity:
        return "", 0
    token = str(activity).strip().lower()
    if token not in _LS.ALL_STAGES:
        return "", 0
    resolved = _LS.Resolved(
        stage=token, style=_LS.style_for(token), family=_LS.FAMILY_RUNNER_ITEM
    )
    use_unicode = pal.use_unicode if pal is not None else True
    glyph = (
        _STATUSLINE_ACTIVITY_UNICODE_GLYPHS.get(
            token, _LS.glyph_for(token, unicode=True)
        )
        if use_unicode
        else _LS.glyph_for(token, unicode=False)
    )
    label = ACTIVITY_DISPLAY_MAP.get(token, token[:8].capitalize())
    plain = f"{glyph}{label}"
    if pal is None or not pal.enabled:
        return plain, _T.visible_width(plain)
    styled = pal.lifecycle(resolved, glyph, bold=False) + pal.lifecycle(resolved, label)
    return styled, _T.visible_width(plain)


def format_artifact_kind_label(artifact_kind: str | None) -> str:
    """Format the workflow artifact kind into a compact statusline column label (max 7 chars).

    Supported: IPD, Spec, Prompt, Roadmap, Walkthr (Walkthrough), Backlog.
    """
    if not artifact_kind:
        return "IPD"
    key = artifact_kind.strip().lower()
    if not key or key == "none":
        return "IPD"
    return ARTIFACT_DISPLAY_MAP.get(
        key, _T.truncate_visible(artifact_kind.strip(), 7).capitalize()
    )


def statusline_artifact_kind_for_item(item: Mapping[str, Any] | None) -> str:
    """Derive the workflow artifact kind token for a queue item ('ipd', 'spec', 'backlog', ...).

    Queue entries for non-IPD artifacts (backlog items, specs) set ``artifact_type`` and leave
    IPD-only ``kind`` as ``None``. Check ``artifact_type`` first, never stringify ``None`` into
    ``"None"``, and fall back to filename suffix inference before defaulting to ``"ipd"``.
    """
    if not isinstance(item, Mapping):
        return "ipd"
    for key in ("artifact_type", "type", "kind"):
        raw = item.get(key)
        if isinstance(raw, str):
            tok = raw.strip()
            if tok and tok.lower() != "none":
                return tok
    raw_file = (
        item.get("file")
        or item.get("configured_file")
        or item.get("path")
        or item.get("plan_path")
    )
    if isinstance(raw_file, (str, Path)):
        name = Path(str(raw_file)).name.lower()
        for suffix, kind in (
            (".backlog.md", "backlog"),
            (".spec.md", "spec"),
            (".prompt.md", "prompt"),
            (".walkthrough.md", "walkthrough"),
            (".roadmap.md", "roadmap"),
        ):
            if name.endswith(suffix):
                return kind
    return "ipd"


def statusline_action_for_item(item: dict[str, Any]) -> str:
    """Derive the statusline action label from a queue item (49hat-pex48).

    A queued item's 'status' tracks execution state ('queued' -> 'running' -> 'executed'),
    NOT plan readiness. The workflow action lives in 'action' ('execute', 'review',
    'orchestrate'), with fallback to 'initial_status' or 'execute'.
    """
    act = item.get("action")
    if act:
        return str(act)
    initial = item.get("initial_status")
    if initial and initial in ("to-review", "draft"):
        return "review"
    if initial:
        return "execute"
    status = item.get("status")
    if status in ("to-review", "draft"):
        return "review"
    return "execute"


def _pad_to(s: str, width: int, align: str = "left", use_unicode: bool = True) -> str:
    """Pad (or truncate if too long) a string to exact visible column width."""
    vis = _T.visible_width(s)
    if vis > width:
        plain = _strip_ansi(s)
        if len(plain) > width:
            ellipsis_char = "…" if use_unicode else "."
            return plain[: max(0, width - 1)] + ellipsis_char
    pad = max(0, width - vis)
    if align == "right":
        return (" " * pad) + s
    if align == "center":
        left = pad // 2
        right = pad - left
        return (" " * left) + s + (" " * right)
    return s + (" " * pad)


def format_runner_name(runner: str) -> str:
    """Format runner name according to conventions:
    - 'agy' is always lowercase
    - 'oc' is expanded to 'opencode' (lowercase)
    - 'codex' and 'openai-codex' normalize to 'codex' (lowercase)
    """
    r = runner.lower().strip()
    if r in ("oc", "opencode"):
        return "opencode"
    if r in ("agy", "antigravity"):
        return "agy"
    if r in ("codex", "openai-codex"):
        return "codex"
    return r


def format_model_name(model: str | None) -> str:
    """Format model name for statusline display according to conventions:
    - Strip endpoint / provider prefixes (e.g. 'uri/its_direct/', 'its_direct/', 'anthropic/', 'google/', etc.)
    - Strip gateway routing prefixes like 'pt3-', 'pt2-', 'pt1-'
    """
    if not model:
        return ""
    m = model.strip()
    while True:
        matched = False
        for pfx in (
            "uri/",
            "its_direct/",
            "anthropic/",
            "google/",
            "openai/",
            "azure/",
            "bedrock/",
            "openrouter/",
        ):
            if m.startswith(pfx):
                m = m[len(pfx) :]
                matched = True
                break
        if not matched:
            break
    return re.sub(r"^pt\d+-", "", m)


def _effective_color_depth(
    color: bool, *, pal: Palette | None = None, depth: str | None = None
) -> str:
    """Return effective color depth tier based on color flag, palette, and optional depth."""
    if not color:
        return _T.DEPTH_NONE
    if depth in _T.COLOR_DEPTHS:
        return depth
    if pal is not None:
        return pal.lifecycle_term().lifecycle_depth()
    return _T.resolve_color_depth(override=True)


def _sgr256(code: int, *, bold: bool = False, depth: str = _T.DEPTH_256) -> str:
    """Format 256-color foreground SGR escape honoring depth."""
    if depth == _T.DEPTH_NONE:
        return ""
    prefix = "1;" if bold else ""
    if depth == _T.DEPTH_16:
        return f"\033[{prefix}{_T.color_16_for_index(code)}m"
    return f"\033[{prefix}38;5;{code}m"


def _sgr_bg256(code: int, *, depth: str = _T.DEPTH_256) -> str:
    """Format 256-color background SGR escape honoring depth."""
    if depth == _T.DEPTH_NONE:
        return ""
    if depth == _T.DEPTH_16:
        return f"\033[{_T.color_16_for_index(code) + 10}m"
    return f"\033[48;5;{code}m"


def _sgr_dark_fg(depth: str = _T.DEPTH_256) -> str:
    """Format dark foreground text SGR escape for pill badges honoring depth."""
    if depth == _T.DEPTH_NONE:
        return ""
    if depth == _T.DEPTH_16:
        return "\033[1;30m"
    return "\033[38;5;16;1m"


def format_capped_pill(
    text: str,
    *,
    bg_code: int = 214,
    use_unicode: bool = True,
    color: bool = True,
    depth: str | None = None,
) -> tuple[str, str]:
    """Render a rounded powerline-capped pill badge matching the statusline style.

    Returns ``(styled_pill, plain_pill)`` honoring color depth (256/16/none) and Unicode/ASCII.
    """
    tier = _effective_color_depth(color, depth=depth)
    styled = tier != _T.DEPTH_NONE
    reset = "\033[0m"
    if use_unicode:
        plain = f"\ue0b6 {text} \ue0b4"
        if styled:
            fg_col = _sgr256(bg_code, depth=tier)
            bg_col = _sgr_bg256(bg_code, depth=tier)
            fg_dark = _sgr_dark_fg(depth=tier)
            colored = (
                f"{fg_col}\ue0b6{bg_col}{fg_dark} {text} {reset}{fg_col}\ue0b4{reset}"
            )
        else:
            colored = plain
    else:
        plain = f"[{text}]"
        if styled:
            fg_col = _sgr256(bg_code, bold=True, depth=tier)
            colored = f"{fg_col}[{text}]{reset}"
        else:
            colored = plain
    return colored, plain


def render_capped_box(
    title: str,
    body_lines: Sequence[str],
    *,
    inner_width: int = 60,
    border_color: str = "yellow",
    pill_bg_code: int = 214,
    use_unicode: bool = True,
    color: bool = True,
    depth: str | None = None,
) -> str:
    """Render a rectangular rounded box with a statusline-style capped pill header.

    Every row is padded or truncated using ANSI-aware ``visible_width`` so the left and right
    borders align cleanly to ``inner_width + 2`` columns in both Unicode and ASCII modes.
    """
    pal = Palette(color, use_unicode=use_unicode)
    if use_unicode:
        tl, tr = "╭─", "╮"
        bl, br = "╰", "╯"
        v = "│"
        h = "─"
        pill_overhead = 4  # " " + " "
    else:
        tl, tr = "+-", "+"
        bl, br = "+", "+"
        v = "|"
        h = "-"
        pill_overhead = 2  # "[" + "]"

    # Keep room for leading dash (`╭─`) and at least 1 trailing dash before `╮`.
    max_title_w = max(8, inner_width - 2 - pill_overhead)
    clipped_title = (
        _T.truncate_visible(title, max_title_w, ellipsis="…" if use_unicode else "...")
        if _T.visible_width(title) > max_title_w
        else title
    )
    pill_colored, pill_plain = format_capped_pill(
        clipped_title,
        bg_code=pill_bg_code,
        use_unicode=use_unicode,
        color=color,
        depth=depth,
    )
    # Total top width = 2 ("╭─") + vis(pill) + dashes + 1 ("╮") == inner_width + 2
    dashes = max(0, inner_width - 1 - _T.visible_width(pill_plain))
    top = (
        pal(tl, border_color)
        + pill_colored
        + pal(h * dashes, border_color)
        + pal(tr, border_color)
    )

    rows: list[str] = []
    for raw_line in body_lines:
        vis_w = _T.visible_width(raw_line)
        if vis_w > inner_width:
            content = _T.truncate_visible(
                raw_line,
                max(1, inner_width - 1),
                ellipsis="…" if use_unicode else "...",
            )
            pad = max(0, inner_width - _T.visible_width(content))
        else:
            content = raw_line
            pad = inner_width - vis_w
        rows.append(pal(v, border_color) + content + (" " * pad) + pal(v, border_color))

    bot = (
        pal(bl, border_color)
        + pal(h * inner_width, border_color)
        + pal(br, border_color)
    )
    return "\n".join([top, *rows, bot])


MODEL_NOT_DETECTED_LABEL = "model not detected"


def _extract_model_value(val: Any, provider_hint: Any = None) -> str | None:
    """Normalize a raw model field (string or provider/model dict) from a host stream event."""
    if isinstance(val, str):
        cleaned = val.strip()
        if not cleaned:
            return None
        if (
            isinstance(provider_hint, str)
            and provider_hint.strip()
            and "/" not in cleaned
        ):
            return f"{provider_hint.strip()}/{cleaned}"
        return cleaned
    if isinstance(val, Mapping):
        prov = (
            val.get("providerID")
            or val.get("provider_id")
            or val.get("provider")
            or provider_hint
        )
        for key in ("modelID", "model_id", "id", "name", "model"):
            raw = val.get(key)
            if isinstance(raw, str) and raw.strip():
                return _extract_model_value(raw, provider_hint=prov)
    return None


def extract_stream_event_model(event: Mapping[str, Any] | str | None) -> str | None:
    """Extract a model identifier from one live host JSONL event (agy, opencode, or kiro)."""
    if event is None:
        return None
    if isinstance(event, str):
        raw = event.strip()
        if not raw or not raw.startswith("{"):
            return None
        try:
            parsed = json.loads(raw)
        except ValueError:
            return None
        if not isinstance(parsed, Mapping):
            return None
        ev: Mapping[str, Any] = parsed
    elif isinstance(event, Mapping):
        ev = event
    else:
        return None

    top_prov = ev.get("providerID") or ev.get("provider_id") or ev.get("provider")
    for key in ("model", "modelID", "model_id"):
        found = _extract_model_value(ev.get(key), provider_hint=top_prov)
        if found:
            return found

    for container_key in (
        "init",
        "part",
        "info",
        "step_update",
        "result",
        "metadata",
        "message",
    ):
        sub = ev.get(container_key)
        if not isinstance(sub, Mapping):
            continue
        sub_prov = (
            sub.get("providerID")
            or sub.get("provider_id")
            or sub.get("provider")
            or top_prov
        )
        for key in ("model", "modelID", "model_id"):
            found = _extract_model_value(sub.get(key), provider_hint=sub_prov)
            if found:
                return found
    return None


def resolve_statusline_model(
    options: Mapping[str, Any] | None,
    *,
    role: str = "execute",
    state: Mapping[str, Any] | None = None,
) -> str | None:
    """Resolve the active display model from frozen run options across all hosts and actions.

    Delegates to ``runner_shared.launch_model_for_role`` so statuslines honor ``options["model"]``,
    ``options["explicit_model"]``, ``options["cost_attribution"]["model"]`` (e.g. host-default
    OpenCode runs), verifier-role overrides, and live-observed stream models consistently.
    """
    if isinstance(options, Mapping):
        try:
            from agent_workflows import runner_shared

            model, _source = runner_shared.launch_model_for_role(options, role=role)
            if model and model.strip():
                return model.strip()
        except Exception:
            pass
        raw = options.get("model") or options.get("explicit_model")
        if isinstance(raw, str) and raw.strip():
            return raw.strip()
    if isinstance(state, Mapping):
        obs = state.get("_observed_model")
        if isinstance(obs, str) and obs.strip():
            return obs.strip()
    return None


def make_badge(
    runner: str,
    model: str | None = None,
    variant: str | None = None,
    divider_style: str = "chevron",
    use_unicode: bool = True,
    color: bool = True,
    *,
    depth: str | None = None,
) -> tuple[str, str]:
    """Generate badge for statusbar top border with specified divider style.

    Supported divider styles: 'chevron' (default), 'dot', 'slash', 'colon', 'bullet'.
    When ``model`` is None or empty and ``runner`` is known, renders an explicit
    ``model not detected`` warning label so missing model detection is never hidden.
    Returns (colored_badge, plain_badge).
    """
    tier = _effective_color_depth(color, depth=depth)
    styled = tier != _T.DEPTH_NONE

    r_name = format_runner_name(runner) if runner else ""
    m_name = format_model_name(model)
    if not r_name and not m_name:
        return "", ""

    if use_unicode:
        div_map = {
            "dot": " · ",
            "slash": " / ",
            "chevron": " › ",
            "colon": ": ",
            "bullet": " • ",
        }
    else:
        div_map = {
            "dot": " . ",
            "slash": " / ",
            "chevron": " > ",
            "colon": ": ",
            "bullet": " * ",
        }
    p_div = div_map.get(divider_style, div_map["chevron"])

    v_str = f" ({variant})" if variant else ""
    if r_name and m_name:
        plain = f" {r_name}{p_div}{m_name}{v_str} "
    elif r_name:
        plain = f" {r_name}{p_div}{MODEL_NOT_DETECTED_LABEL}{v_str} "
    else:
        plain = f" {m_name}{v_str} "
    if not styled:
        return plain, plain

    c_runner = _sgr256(51, bold=True, depth=tier)
    c_model = _sgr256(215, bold=True, depth=tier)
    c_missing = _sgr256(203, bold=True, depth=tier)
    c_variant = _sgr256(183, bold=True, depth=tier)
    c_bdr = _sgr256(67, depth=tier)

    c_v_str = f" {c_variant}({variant}){c_bdr}" if variant else ""
    if r_name and m_name:
        colored = f" {c_runner}{r_name}{c_bdr}{p_div}{c_model}{m_name}{c_bdr}{c_v_str} "
    elif r_name:
        colored = (
            f" {c_runner}{r_name}{c_bdr}{p_div}"
            f"{c_missing}{MODEL_NOT_DETECTED_LABEL}{c_bdr}{c_v_str} "
        )
    else:
        colored = f" {c_model}{m_name}{c_bdr}{c_v_str} "
    return colored, plain


def format_stop_badge(
    stop_level: int | str | None,
    *,
    use_unicode: bool = True,
    color: bool = True,
    depth: str | None = None,
) -> tuple[str, str]:
    """Return (colored_badge, plain_badge) for the statusline bottom-right border.

    Returns ("", "") if no stop level is active.
    """
    if (
        stop_level is None
        or stop_level == 0
        or stop_level == "none"
        or stop_level == ""
    ):
        return "", ""

    tier = _effective_color_depth(color, depth=depth)
    styled = tier != _T.DEPTH_NONE

    if isinstance(stop_level, int):
        level_map = {1: "after-call", 2: "after-set", 3: "now", 4: "now-force"}
        level_name = level_map.get(stop_level, "after-call")
    else:
        level_name = str(stop_level).strip().lower()

    b_on = "\033[1m" if styled else ""
    reset = _ANSI_RESET if styled else ""

    if level_name in ("after-call", "1"):
        desc = "finish current"
        prefix = "STOP:"
        bg_col = _sgr_bg256(214, depth=tier)
        fg_col = _sgr256(214, depth=tier)
        lvl_color = _sgr256(208, bold=True, depth=tier)
    elif level_name in ("after-set", "2"):
        desc = "finish set"
        prefix = "STOP-SET:"
        bg_col = _sgr_bg256(214, depth=tier)
        fg_col = _sgr256(214, depth=tier)
        lvl_color = _sgr256(208, bold=True, depth=tier)
    elif level_name in ("now", "3"):
        desc = "checkpoint"
        prefix = "STOP NOW:"
        bg_col = _sgr_bg256(196, depth=tier)
        fg_col = _sgr256(196, depth=tier)
        lvl_color = "\033[1;31m" if styled else ""
    elif level_name in ("now-force", "4"):
        desc = "force stop"
        prefix = "FORCE STOP:"
        bg_col = _sgr_bg256(196, depth=tier)
        fg_col = _sgr256(196, depth=tier)
        lvl_color = "\033[1;31m" if styled else ""
    else:
        desc = "requested"
        prefix = "STOP:"
        bg_col = _sgr_bg256(214, depth=tier)
        fg_col = _sgr256(214, depth=tier)
        lvl_color = _sgr256(208, bold=True, depth=tier)

    if use_unicode:
        plain = f" ⏹ {prefix} {desc} "
        if styled:
            fg_dark = _sgr_dark_fg(depth=tier)
            colored = f"{fg_col}{bg_col}{fg_dark} ⏹ {prefix} {desc} {reset}{fg_col}"
        else:
            colored = plain
    else:
        plain = f"[{prefix} {desc}]"
        if styled:
            colored = f"{lvl_color}[{b_on}{prefix}{reset}{lvl_color} {desc}]{reset}"
        else:
            colored = plain

    return colored, plain


def format_tally_badge(
    passed: int,
    failed: int,
    *,
    dep_blocked: int = 0,
    skipped: int = 0,
    use_unicode: bool = True,
    color: bool = True,
    depth: str | None = None,
) -> tuple[str, str]:
    """Return (colored_badge, plain_badge) for the statusline progress column border."""
    tier = _effective_color_depth(color, depth=depth)
    styled = tier != _T.DEPTH_NONE

    c_ok = _sgr256(78, bold=True, depth=tier) if styled else ""
    if styled:
        c_fail = "\033[1;31m" if failed > 0 else _sgr256(244, depth=tier)
        c_dep = (
            _sgr256(214, bold=True, depth=tier)
            if dep_blocked > 0
            else _sgr256(244, depth=tier)
        )
        c_skip = (
            _sgr256(110, bold=True, depth=tier)
            if skipped > 0
            else _sgr256(244, depth=tier)
        )
    else:
        c_fail = ""
        c_dep = ""
        c_skip = ""
    bdr_color = _sgr256(67, depth=tier) if styled else ""
    reset = _ANSI_RESET if styled else ""

    if use_unicode:
        dep_p = f" · ⊘ {dep_blocked} dep" if dep_blocked > 0 else ""
        skip_p = f" · ↷ {skipped} skip" if skipped > 0 else ""
        plain = f"[✓ {passed} ok · ✗ {failed} fail{dep_p}{skip_p}]"
        if styled:
            dep_c = (
                f"{bdr_color} · {c_dep}⊘ {dep_blocked} dep" if dep_blocked > 0 else ""
            )
            skip_c = f"{bdr_color} · {c_skip}↷ {skipped} skip" if skipped > 0 else ""
            colored = f"{bdr_color}[{c_ok}✓ {passed} ok{bdr_color} · {c_fail}✗ {failed} fail{dep_c}{skip_c}{bdr_color}]{reset}"
        else:
            colored = plain
    else:
        dep_p = f", {dep_blocked} dep" if dep_blocked > 0 else ""
        skip_p = f", {skipped} skip" if skipped > 0 else ""
        plain = f"[{passed} ok, {failed} fail{dep_p}{skip_p}]"
        if styled:
            dep_c = f"{bdr_color}, {c_dep}{dep_blocked} dep" if dep_blocked > 0 else ""
            skip_c = f"{bdr_color}, {c_skip}{skipped} skip" if skipped > 0 else ""
            colored = f"{bdr_color}[{c_ok}{passed} ok{bdr_color}, {c_fail}{failed} fail{dep_c}{skip_c}{bdr_color}]{reset}"
        else:
            colored = plain

    return colored, plain


#: Queue statuses representing upstream dependency blocks rather than direct item failures.
_DEP_BLOCKED_TALLY_STATUSES: frozenset[str] = frozenset(
    {"fail-depend", "dependency-blocked"}
)


def compute_queue_tally_detailed(
    queue: Sequence[Mapping[str, Any]] | None,
    *,
    in_flight_id6: str | None = None,
) -> tuple[int, int, int, int]:
    """Compute (passed_count, failed_count, dep_blocked_count, skipped_count) for queue items in this run.

    Excludes pre-executed historical items (``initial_status == "executed"``). Counts non-executed
    ``action == "skip"`` items and unattempted ``reviewed`` items held awaiting approval
    (``action != "review"`` and no ``attempts``) in ``skipped_count``. Separates ``fail-depend``
    and ``dependency-blocked`` items into ``dep_blocked_count`` so direct failures are not inflated
    by cascading upstream dependency blocks.
    """
    if not queue:
        return 0, 0, 0, 0
    passed = 0
    failed = 0
    dep_blocked = 0
    skipped = 0
    from agent_workflows.runner_shared import item_reached_success, TERMINAL_STATES

    for it in queue:
        if not isinstance(it, Mapping):
            continue
        initial_status = str(it.get("initial_status") or "").strip()
        if initial_status == "executed":
            continue
        action = str(it.get("action") or "").strip()
        if action == "skip":
            skipped += 1
            continue
        st = it.get("status")
        if not st or st in ("queued", "not-run", "not-started"):
            continue
        if st == "reviewed" and action != "review" and not it.get("attempts"):
            skipped += 1
            continue
        if item_reached_success(it):
            passed += 1
        elif in_flight_id6 and it.get("id6") == in_flight_id6:
            continue
        elif str(st) in _DEP_BLOCKED_TALLY_STATUSES:
            dep_blocked += 1
        elif st in TERMINAL_STATES or str(st).startswith("fail") or "error" in str(st):
            failed += 1
    return passed, failed, dep_blocked, skipped


def compute_queue_tally(
    queue: Sequence[Mapping[str, Any]] | None,
    *,
    in_flight_id6: str | None = None,
) -> tuple[int, int]:
    """Compute (passed_count, failed_count) for dispatchable items settled in this run.

    Excludes entries this run did not dispatch: ``action == "skip"`` items, pre-executed entries
    with ``initial_status == "executed"``, and frozen unattempted ``reviewed`` entries awaiting
    approval (when ``action != "review"``). This keeps the bottom-border tally aligned with the
    progress counter (`completed_work_count` / `dispatchable_work_total`) so prior completed work
    never inflates `ok` or `fail`.
    """
    passed, failed, dep_blocked, _skipped = compute_queue_tally_detailed(
        queue, in_flight_id6=in_flight_id6
    )
    return passed, failed + dep_blocked


def format_cwd_path(cwd: str | Path | None = None, max_chars: int = 30) -> str:
    """Format CWD path with ~ prefix for home and middle truncation with '[...]' if > max_chars."""
    if cwd is None:
        cwd_str = os.getcwd()
    else:
        cwd_str = str(cwd)
    if not cwd_str:
        return ""
    home = (os.environ.get("HOME") if os.name != "nt" else None) or str(Path.home())
    user = os.environ.get("USER", "")
    for h in (home, f"/home/{user}", f"/mnt/md1/{user}", f"/mnt/md1/home/{user}"):
        if h and cwd_str.startswith(h):
            p = "~" + cwd_str[len(h) :]
            break
    else:
        if "/mnt/md1/" in cwd_str:
            idx = cwd_str.find("/mnt/md1/")
            p = "~/" + cwd_str[idx + len("/mnt/md1/") :]
        else:
            p = cwd_str
    if len(p) <= max_chars:
        return p
    marker = "[...]"
    avail = max(0, max_chars - len(marker))
    left_w = avail // 2
    right_w = avail - left_w
    return f"{p[:left_w]}{marker}{p[-right_w:]}"


def format_statusline_lines(
    now_ts: float,
    run_start_ts: float,
    item_start_ts: float,
    last_act_ts: float,
    current_idx: int,
    total_items: int,
    setid: str,
    id6: str,
    tracker: StreamTracker | None = None,
    pal: Palette | None = None,
    stall_remaining: float | None = None,
    progress_source: str | None = None,
    action: str | None = None,
    artifact_kind: str | None = None,
    use_unicode: bool = True,
    activity: str | None = None,
    runner: str = "agy",
    model: str | None = None,
    variant: str | None = None,
    divider_style: str = "chevron",
    stop_level: int | str | None = None,
    items_passed: int | None = None,
    items_failed: int | None = None,
    items_dep_blocked: int = 0,
    cwd: str | Path | None = None,
    run_id: str | None = None,
    parked_questions: int | None = None,
    stall_timeout: float | None = None,
    *,
    items_skipped: int = 0,
    width: int | None = None,
    artifact_title: str | None = None,
    eta_seconds: float | None = None,
    avg_item_seconds: float | None = None,
    avg_step_seconds: float | None = None,
    validation_errors: int = 0,
    retries: int = 0,
    fix_its: int = 0,
    attempt_no: int = 1,
    retry_budget: int = 2,
    attempted_items: int | None = None,
    step_tokens: int | None = None,
    agy_quota: _agy_quota.AgyQuotaSnapshot | None = None,
) -> tuple[str, ...]:
    """Format the responsive boxed runner statusline (5 lines, or 7 with artifact_title).

    Expands and contracts cleanly to ``width`` (defaulting to 140 columns when omitted),
    keeping the full ``run_id`` centered on the top border (truncating model and CWD first),
    optional full-width artifact description row inside the box, 3 metric rows (timers/ETA,
    timeout/pace, set/id6 + progress + val-err/retry/fix, action/kind/attempt, and spend/tokens
    or model-filtered ``agy`` quota with burnout warnings), and bottom tally + questions/stop pills.
    """
    tier = _effective_color_depth(pal is not None and pal.enabled, pal=pal)
    return _statusline_layout.render_option2_statusline_lines(
        now_ts=now_ts,
        run_start_ts=run_start_ts,
        item_start_ts=item_start_ts,
        last_act_ts=last_act_ts,
        current_idx=current_idx,
        total_items=total_items,
        setid=setid,
        id6=id6,
        tracker=tracker,
        stall_remaining=stall_remaining,
        progress_source=progress_source,
        action=action,
        artifact_kind=artifact_kind,
        use_unicode=use_unicode,
        activity=activity,
        runner=runner,
        model=model,
        variant=variant,
        divider_style=divider_style,
        stop_level=stop_level,
        items_passed=items_passed,
        items_failed=items_failed,
        items_dep_blocked=items_dep_blocked,
        items_skipped=items_skipped,
        cwd=cwd,
        run_id=run_id,
        parked_questions=parked_questions,
        stall_timeout=stall_timeout,
        width=width,
        artifact_title=artifact_title,
        eta_seconds=eta_seconds,
        avg_item_seconds=avg_item_seconds,
        avg_step_seconds=avg_step_seconds,
        validation_errors=validation_errors,
        retries=retries,
        fix_its=fix_its,
        attempt_no=attempt_no,
        retry_budget=retry_budget,
        attempted_items=attempted_items,
        step_tokens=step_tokens,
        agy_quota=agy_quota,
        tier=tier,
        sgr256=_sgr256,
        sgr_bg256=_sgr_bg256,
        sgr_dark_fg=_sgr_dark_fg,
        format_digital_duration=format_digital_duration,
        format_mmss_duration=format_mmss_duration,
        format_progress_source_tag=format_progress_source_tag,
        format_action_label=format_action_label,
        format_artifact_kind_label=format_artifact_kind_label,
        format_activity_cell=format_activity_cell,
        format_compact_tokens=format_compact_tokens,
        format_cwd_path=format_cwd_path,
        make_badge=make_badge,
        format_stop_badge=format_stop_badge,
        format_tally_badge=format_tally_badge,
        pal=pal,
    )


def format_statusline(
    now_ts: float,
    start_ts: float,
    last_act_ts: float,
    current_idx: int,
    total_items: int,
    setid: str,
    id6: str,
    tracker: StreamTracker | None = None,
    pal: Palette | None = None,
    item_start_ts: float | None = None,
    stall_remaining: float | None = None,
    progress_source: str | None = None,
    action: str | None = None,
    artifact_kind: str | None = None,
    use_unicode: bool = True,
    activity: str | None = None,
    runner: str = "agy",
    model: str | None = None,
    variant: str | None = None,
    divider_style: str = "chevron",
    stop_level: int | str | None = None,
    items_passed: int | None = None,
    items_failed: int | None = None,
    items_dep_blocked: int = 0,
    cwd: str | Path | None = None,
    run_id: str | None = None,
    parked_questions: int | None = None,
    stall_timeout: float | None = None,
    *,
    items_skipped: int = 0,
    width: int | None = None,
    artifact_title: str | None = None,
    eta_seconds: float | None = None,
    avg_item_seconds: float | None = None,
    avg_step_seconds: float | None = None,
    validation_errors: int = 0,
    retries: int = 0,
    fix_its: int = 0,
    attempt_no: int = 1,
    retry_budget: int = 2,
    attempted_items: int | None = None,
    step_tokens: int | None = None,
    agy_quota: _agy_quota.AgyQuotaSnapshot | None = None,
) -> str:
    """Format the responsive unified runner statusline box as a newline-delimited string."""
    item_ts = start_ts if item_start_ts is None else item_start_ts
    lines = format_statusline_lines(
        now_ts=now_ts,
        run_start_ts=start_ts,
        item_start_ts=item_ts,
        last_act_ts=last_act_ts,
        current_idx=current_idx,
        total_items=total_items,
        setid=setid,
        id6=id6,
        tracker=tracker,
        pal=pal,
        stall_remaining=stall_remaining,
        progress_source=progress_source,
        action=action,
        artifact_kind=artifact_kind,
        use_unicode=use_unicode,
        activity=activity,
        runner=runner,
        model=model,
        variant=variant,
        divider_style=divider_style,
        stop_level=stop_level,
        items_passed=items_passed,
        items_failed=items_failed,
        items_dep_blocked=items_dep_blocked,
        items_skipped=items_skipped,
        cwd=cwd,
        run_id=run_id,
        parked_questions=parked_questions,
        stall_timeout=stall_timeout,
        width=width,
        artifact_title=artifact_title,
        eta_seconds=eta_seconds,
        avg_item_seconds=avg_item_seconds,
        avg_step_seconds=avg_step_seconds,
        validation_errors=validation_errors,
        retries=retries,
        fix_its=fix_its,
        attempt_no=attempt_no,
        retry_budget=retry_budget,
        attempted_items=attempted_items,
        step_tokens=step_tokens,
        agy_quota=agy_quota,
    )
    return "\n".join(lines)


_CURSOR_HIDE = "\033[?25l"
_CURSOR_SHOW = "\033[?25h"


def _restore_terminal_cursor() -> None:
    """Restore terminal cursor visibility if stdout is a tty."""
    try:
        if sys.stdout and getattr(sys.stdout, "isatty", None) and sys.stdout.isatty():
            sys.stdout.write(_CURSOR_SHOW)
            sys.stdout.flush()
    except Exception:
        pass


atexit.register(_restore_terminal_cursor)


class _StatuslineStreamProxy:
    """Line-buffered stdout/stderr proxy keeping prints cleanly above an active Statusline."""

    def __init__(self, statusline: Statusline, orig_stream: TextIO) -> None:
        self._statusline = statusline
        self._orig_stream = orig_stream
        self._buf = ""

    def write(self, s: str) -> int:
        if not s:
            return 0
        with self._statusline._lock:
            if self._statusline._paused or not self._statusline._has_drawn:
                text = f"{self._buf}{s}" if self._buf else s
                self._buf = ""
                self._orig_stream.write(text)
                return len(s)
            self._buf += s
            while "\n" in self._buf:
                line, self._buf = self._buf.split("\n", 1)
                self._statusline.write_event(line)
            return len(s)

    def flush(self) -> None:
        with self._statusline._lock:
            if self._buf and (
                self._statusline._paused or not self._statusline._has_drawn
            ):
                self._orig_stream.write(self._buf)
                self._buf = ""
            self._orig_stream.flush()

    def pop_remainder(self) -> str:
        with self._statusline._lock:
            rem = self._buf
            self._buf = ""
            return rem

    def isatty(self) -> bool:
        fn = getattr(self._orig_stream, "isatty", None)
        return bool(fn()) if callable(fn) else False

    def fileno(self) -> int:
        return self._orig_stream.fileno()

    @property
    def encoding(self) -> str:
        return getattr(self._orig_stream, "encoding", "utf-8")

    @property
    def errors(self) -> str | None:
        return getattr(self._orig_stream, "errors", None)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._orig_stream, name)


def _live_terminal_width(stream: TextIO | None) -> int | None:
    """Return live terminal column width for a real TTY stream, else None."""
    if stream is None or not (getattr(stream, "isatty", None) and stream.isatty()):
        return None
    try:
        fd = stream.fileno()
    except Exception:
        env_cols = os.environ.get("COLUMNS", "").strip()
        if env_cols.isdigit() and int(env_cols) > 0:
            return int(env_cols)
        return None
    try:
        cols = os.get_terminal_size(fd).columns
        return cols if cols > 0 else None
    except OSError:
        try:
            cols = shutil.get_terminal_size(
                (_statusline_layout.DEFAULT_STATUSLINE_WIDTH, 24)
            ).columns
            return cols if cols > 0 else None
        except Exception:
            return None


def _tracker_total_tokens(tracker: StreamTracker | None) -> int | None:
    if tracker is None:
        return None
    return int(tracker.input_tokens + tracker.output_tokens + tracker.cache_tokens)


class Statusline:
    """A live sticky boxed statusline pinned to the bottom of the terminal during execution."""

    def __init__(
        self,
        pal: Palette,
        stream: TextIO,
        tracker: StreamTracker | None = None,
        interval: float = 1.0,
        current_idx: int = 0,
        total_items: int = 0,
        setid: str = "",
        id6: str = "",
        run_start_mono: float | None = None,
        watchdog: object | None = None,
        action: str | None = None,
        artifact_kind: str | None = None,
        activity: str | None = None,
        use_unicode: bool | None = None,
        runner: str = "agy",
        model: str | None = None,
        variant: str | None = None,
        divider_style: str = "chevron",
        run_dir: Path | str | None = None,
        state: Mapping[str, Any] | None = None,
        stop_level: int | str | None = None,
        items_passed: int | None = None,
        items_failed: int | None = None,
        cwd: str | Path | None = None,
        run_id: str | None = None,
        stall_timeout: float | None = None,
        redirect_stdio: bool = False,
        item: Mapping[str, Any] | None = None,
        artifact_title: str | None = None,
        width: int | None = None,
        *,
        items_dep_blocked: int = 0,
        items_skipped: int = 0,
    ) -> None:
        self.pal = pal
        self.use_unicode = use_unicode if use_unicode is not None else pal.use_unicode
        self.stream = stream
        self.tracker = tracker
        self.interval = interval
        self.current_idx = current_idx
        self.total_items = total_items
        self.setid = setid
        self.id6 = id6
        self.action = action
        self.artifact_kind = artifact_kind
        # The live Section 7.1 ACTIVITY, when the runner can signal one. `None` means "no signal",
        # which renders no activity cell at all rather than a guessed one.
        self.activity = activity
        # The stall watchdog is the SINGLE authority for the countdown. It is duck-typed
        # (anything exposing `remaining()`) so this display module keeps no dependency on a
        # driver module, and stays None-safe for callers that pass no watchdog.
        self.watchdog = watchdog
        self.runner = runner
        self.model = model
        self.variant = variant
        self.divider_style = divider_style
        # Which source last showed progress: "stdout" or "subagent". Names WHY the turn is
        # considered alive, so a quiet-stdout turn is not mistaken for a dead one.
        self.progress_source: str | None = None
        self.run_dir = Path(run_dir) if run_dir is not None else None
        self.state = state
        self.stop_level = stop_level
        self.items_passed = items_passed
        self.items_failed = items_failed
        self.items_dep_blocked = items_dep_blocked
        self.items_skipped = items_skipped
        self.cwd = cwd
        self.run_id = run_id
        self._stall_timeout = stall_timeout
        self._redirect_stdio = bool(redirect_stdio)
        self._item = item
        self.width = width
        self.artifact_title = self._resolve_initial_title(
            artifact_title, item, state, id6, cwd
        )
        self._step_start_tokens = _tracker_total_tokens(tracker)
        self._turn_activity_override = False
        self._saved_stdio: tuple[TextIO, TextIO] | None = None
        self._stdio_proxies: (
            tuple[_StatuslineStreamProxy, _StatuslineStreamProxy] | None
        ) = None

        mono_now = time.monotonic()
        self._item_start_mono = mono_now
        self._run_start_mono = (
            run_start_mono if run_start_mono is not None else mono_now
        )
        self._last_activity = mono_now
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.RLock()
        self._is_tty = bool(getattr(stream, "isatty", None) and stream.isatty())
        self._has_drawn = False
        self._drawn_lines = 0
        self._paused = False

    @staticmethod
    def _resolve_initial_title(
        explicit_title: str | None,
        item: Mapping[str, Any] | None,
        state: Mapping[str, Any] | None,
        id6: str,
        cwd: str | Path | None,
    ) -> str | None:
        if explicit_title is not None:
            return explicit_title
        repo = (state.get("repo") if isinstance(state, Mapping) else None) or cwd
        if item is not None:
            resolved = _statusline_layout.resolve_artifact_title(item, repo=repo)
            return resolved or None
        if id6 and isinstance(state, Mapping):
            queue = state.get("queue")
            if isinstance(queue, list):
                for entry in queue:
                    if (
                        isinstance(entry, Mapping)
                        and str(entry.get("id6") or "") == id6
                    ):
                        resolved = _statusline_layout.resolve_artifact_title(
                            entry, repo=repo
                        )
                        if resolved:
                            return resolved
        return None

    def touch(self, source: str | None = None) -> None:
        with self._lock:
            self._last_activity = time.monotonic()
            if source:
                self.progress_source = source

    def stall_remaining(self) -> float | None:
        """Remaining time before the stall kill, read from the watchdog itself.

        Returns None when there is no watchdog or it is disabled, so the display omits the
        countdown rather than inventing one.
        """
        watchdog = self.watchdog
        if watchdog is None:
            return None
        try:
            return watchdog.remaining()  # type: ignore[attr-defined]
        except Exception:
            return None

    def stall_limit(self) -> float | None:
        """Configured stall timeout in seconds, read from explicit override or watchdog."""
        if self._stall_timeout is not None and self._stall_timeout > 0:
            return float(self._stall_timeout)
        watchdog = self.watchdog
        if watchdog is None:
            return None
        try:
            limit = getattr(watchdog, "timeout", None)
            if limit is not None and float(limit) > 0:
                return float(limit)
        except (TypeError, ValueError):
            pass
        return None

    def update_tally(
        self,
        passed: int | None,
        failed: int | None,
        *,
        dep_blocked: int = 0,
        skipped: int = 0,
    ) -> None:
        """Update explicit queue tally counts for the statusline bottom border."""
        with self._lock:
            self.items_passed = passed
            self.items_failed = failed
            self.items_dep_blocked = dep_blocked
            self.items_skipped = skipped

    def update_stop(self, level: int | str | None) -> None:
        """Update explicit stop level indicator for the statusline bottom border."""
        with self._lock:
            self.stop_level = level

    def update_model(self, model: str | None, *, variant: str | None = None) -> None:
        """Update the displayed model (and optional variant) on the live statusline."""
        with self._lock:
            if model is not None:
                self.model = model
            if variant is not None:
                self.variant = variant
            self.redraw()

    def update_item(
        self,
        current_idx: int,
        total_items: int,
        setid: str = "",
        id6: str = "",
        action: str | None = None,
        artifact_kind: str | None = None,
        activity: str | None = None,
        model: str | None = None,
        variant: str | None = None,
        artifact_title: str | None = None,
    ) -> None:
        with self._lock:
            self.current_idx = current_idx
            self.total_items = total_items
            self._item_start_mono = time.monotonic()
            self._step_start_tokens = _tracker_total_tokens(self.tracker)
            if setid:
                self.setid = setid
            if id6:
                self.id6 = id6
            if action is not None:
                self.action = action
            if artifact_kind is not None:
                self.artifact_kind = artifact_kind
            if activity is not None:
                self.activity = activity
            if model is not None:
                self.model = model
            if variant is not None:
                self.variant = variant
            if artifact_title is not None:
                self.artifact_title = artifact_title

    def attach_turn(
        self,
        *,
        watchdog: object | None = None,
        activity: str | None = None,
        current_idx: int | None = None,
        total_items: int | None = None,
        model: str | None = None,
        variant: str | None = None,
        stall_timeout: float | None = None,
    ) -> None:
        """Bind a child-process turn (watchdog, activity, model) onto an active Statusline."""
        with self._lock:
            self.watchdog = watchdog
            self.activity = activity
            self._turn_activity_override = activity is not None
            if current_idx is not None:
                self.current_idx = current_idx
            if total_items is not None:
                self.total_items = total_items
            if model is not None:
                self.model = model
            if variant is not None:
                self.variant = variant
            if stall_timeout is not None:
                self._stall_timeout = stall_timeout
            self._last_activity = time.monotonic()
            self.progress_source = "stdout"
            self.redraw()

    def detach_turn(self, *, activity: str | None = None) -> None:
        """Detach a finished child turn while keeping the Statusline visible and ticking."""
        with self._lock:
            self.watchdog = None
            self.progress_source = None
            self._turn_activity_override = activity is not None
            self.activity = activity
            self._last_activity = time.monotonic()
            self.redraw()

    def _render_lines_unlocked(self) -> tuple[str, ...]:
        now_wall = time.time()
        cur_mono = time.monotonic()
        run_wall = now_wall - (cur_mono - self._run_start_mono)
        item_wall = now_wall - (cur_mono - self._item_start_mono)
        last_wall = now_wall - (cur_mono - self._last_activity)

        stop_level = self.stop_level
        if stop_level is None and self.run_dir is not None:
            try:
                from agent_workflows import runner_stop

                stop_level = runner_stop.poll_stop(self.run_dir)
            except Exception:
                stop_level = None

        if (
            self.items_passed is not None
            or self.items_failed is not None
            or self.items_dep_blocked > 0
            or self.items_skipped > 0
        ):
            passed: int | None = self.items_passed or 0
            failed: int | None = self.items_failed or 0
            dep_blocked = self.items_dep_blocked
            skipped = self.items_skipped
        elif self.state is not None and self.state.get("queue"):
            passed, failed, dep_blocked, skipped = compute_queue_tally_detailed(
                self.state.get("queue"), in_flight_id6=self.id6 or None
            )
        else:
            passed, failed, dep_blocked, skipped = None, None, 0, 0

        # Resolve CWD
        cwd = self.cwd
        if not cwd and self.state:
            cwd = self.state.get("repo") or self.state.get("cwd")
        if not cwd:
            cwd = os.getcwd()

        # Resolve Run ID
        run_id = self.run_id
        if not run_id and self.state:
            run_id = self.state.get("run_id")
        if not run_id and self.run_dir is not None:
            dir_name = self.run_dir.name
            if dir_name.startswith("run-"):
                run_id = dir_name

        parked_questions = None
        if self.state is not None:
            try:
                from agent_workflows import runner_shared

                parked_questions = runner_shared.parked_question_count(self.state)
            except Exception:
                parked_questions = None

        if self._turn_activity_override:
            eff_activity = self.activity
        elif self._item is not None:
            eff_activity = activity_for_item(dict(self._item)) or self.activity
        else:
            eff_activity = self.activity

        telemetry = _statusline_layout.compute_queue_telemetry(
            self.state,
            current_item=self._item,
            now_ts=now_wall,
            run_start_ts=run_wall,
            item_elapsed_seconds=max(0.0, cur_mono - self._item_start_mono),
        )

        cur_tot = _tracker_total_tokens(self.tracker)
        if cur_tot is not None and self._step_start_tokens is not None:
            step_tokens: int | None = max(0, cur_tot - self._step_start_tokens)
        else:
            step_tokens = None

        agy_quota = (
            _agy_quota.load_agy_quota_snapshot()
            if str(self.runner or "").strip().lower() in ("agy", "antigravity")
            else None
        )

        eff_width = (
            self.width if self.width is not None else _live_terminal_width(self.stream)
        )

        return format_statusline_lines(
            now_ts=now_wall,
            run_start_ts=run_wall,
            item_start_ts=item_wall,
            last_act_ts=last_wall,
            current_idx=self.current_idx,
            total_items=self.total_items,
            setid=self.setid,
            id6=self.id6,
            tracker=self.tracker,
            pal=self.pal,
            stall_remaining=self.stall_remaining(),
            progress_source=self.progress_source,
            action=self.action,
            artifact_kind=self.artifact_kind,
            activity=eff_activity,
            use_unicode=self.use_unicode,
            runner=self.runner,
            model=self.model,
            variant=self.variant,
            divider_style=self.divider_style,
            stop_level=stop_level,
            items_passed=passed,
            items_failed=failed,
            items_dep_blocked=dep_blocked,
            items_skipped=skipped,
            cwd=cwd,
            run_id=run_id,
            parked_questions=parked_questions,
            stall_timeout=self.stall_limit(),
            width=eff_width,
            artifact_title=self.artifact_title,
            eta_seconds=telemetry["eta_seconds"],
            avg_item_seconds=telemetry["avg_item_seconds"],
            avg_step_seconds=telemetry["avg_step_seconds"],
            validation_errors=telemetry["validation_errors"],
            retries=telemetry["retries"],
            fix_its=telemetry["fix_its"],
            attempt_no=telemetry["attempt_no"],
            retry_budget=telemetry["retry_budget"],
            attempted_items=telemetry["attempted_items"],
            step_tokens=step_tokens,
            agy_quota=agy_quota,
        )

    def render_line(self) -> str:
        with self._lock:
            return "\n".join(self._render_lines_unlocked())

    def redraw(self) -> None:
        if not self._is_tty or self._paused:
            return
        with self._lock:
            if self._paused:
                return
            lines = self._render_lines_unlocked()
            new_n = len(lines)
            body = "\n".join(f"\r\033[K{line}" for line in lines)
            if self._has_drawn and self._drawn_lines > 0:
                prev_n = self._drawn_lines
                up = f"\033[{prev_n - 1}A" if prev_n > 1 else ""
                if prev_n > new_n:
                    extra = prev_n - new_n
                    clear_tail = "".join("\n\r\033[K" for _ in range(extra))
                    back_up = f"\033[{extra}A"
                    self.stream.write(f"{_CURSOR_HIDE}{up}{body}{clear_tail}{back_up}")
                else:
                    self.stream.write(f"{_CURSOR_HIDE}{up}{body}")
            else:
                self.stream.write(f"{_CURSOR_HIDE}{body}")
            self.stream.flush()
            self._has_drawn = True
            self._drawn_lines = new_n

    def pause(self) -> None:
        """Temporarily pause redrawing and clear the active statusline."""
        with self._lock:
            self._paused = True
            self.clear()
            if self._is_tty:
                self.stream.write(_CURSOR_SHOW)
                self.stream.flush()

    def resume(self) -> None:
        """Unpause redrawing and redraw the statusline."""
        with self._lock:
            self._paused = False
            self.redraw()

    def clear(self) -> None:
        with self._lock:
            if not self._is_tty or not self._has_drawn:
                return
            prev_n = max(1, self._drawn_lines)
            up = f"\033[{prev_n - 1}A" if prev_n > 1 else ""
            wipe = "\n".join("\r\033[K" for _ in range(prev_n))
            self.stream.write(f"{up}{wipe}{up}\r{_CURSOR_SHOW}")
            self.stream.flush()
            self._has_drawn = False
            self._drawn_lines = 0

    def write_event(self, rendered_text: str) -> None:
        """Write a log event line above the live boxed statusline."""
        with self._lock:
            if self._is_tty and self._has_drawn:
                prev_n = max(1, self._drawn_lines)
                lines = self._render_lines_unlocked()
                up = f"\033[{prev_n - 1}A" if prev_n > 1 else ""
                wipe = "\n".join("\r\033[K" for _ in range(prev_n))
                body = "\n".join(lines)
                self.stream.write(
                    f"{up}{wipe}{up}\r{rendered_text}\n{_CURSOR_HIDE}{body}"
                )
                self.stream.flush()
                self._drawn_lines = len(lines)
            else:
                self.stream.write(f"{rendered_text}\n")
                self.stream.flush()

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            self.redraw()

    def __enter__(self) -> Statusline:
        global _ACTIVE_STATUSLINE
        _ACTIVE_STATUSLINE = self
        if self._is_tty:
            self.stream.write(_CURSOR_HIDE)
            self.stream.flush()
            if self.interval > 0:
                if self._redirect_stdio:
                    orig_out, orig_err = sys.stdout, sys.stderr
                    out_proxy = _StatuslineStreamProxy(self, orig_out)
                    err_proxy = _StatuslineStreamProxy(self, orig_err)
                    self._saved_stdio = (orig_out, orig_err)
                    self._stdio_proxies = (out_proxy, err_proxy)
                    sys.stdout = out_proxy  # type: ignore[assignment]
                    sys.stderr = err_proxy  # type: ignore[assignment]
                self.redraw()
                self._thread = threading.Thread(target=self._run, daemon=True)
                self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        global _ACTIVE_STATUSLINE
        if _ACTIVE_STATUSLINE is self:
            _ACTIVE_STATUSLINE = None
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        rem_out = ""
        rem_err = ""
        if self._saved_stdio is not None:
            orig_out, orig_err = self._saved_stdio
            if self._stdio_proxies is not None:
                rem_out = self._stdio_proxies[0].pop_remainder()
                rem_err = self._stdio_proxies[1].pop_remainder()
            sys.stdout = orig_out
            sys.stderr = orig_err
            self._saved_stdio = None
            self._stdio_proxies = None
        self.clear()
        if rem_out and self._is_tty:
            sys.stdout.write(rem_out)
            sys.stdout.flush()
        if rem_err and self._is_tty:
            sys.stderr.write(rem_err)
            sys.stderr.flush()
        if self._is_tty:
            self.stream.write(_CURSOR_SHOW)
            self.stream.flush()


def print_final_statusline(
    state: Mapping[str, Any] | None,
    run_dir: Path | str | None = None,
    *,
    tracker: StreamTracker | None = None,
    pal: Palette | None = None,
    runner: str = "agy",
    model: str | None = None,
    variant: str | None = None,
    divider_style: str = "chevron",
    stream: TextIO | None = None,
    width: int | None = None,
) -> None:
    """Print the final boxed statusline as the closing runner output."""
    if state is not None and isinstance(state, dict):
        if state.get("_final_statusline_printed"):
            return
        state["_final_statusline_printed"] = True

    stream = stream if stream is not None else sys.stdout
    if pal is None:
        use_unicode = _T.should_unicode(stream)
        color = _T.should_color(stream)
        pal = Palette(color, use_unicode=use_unicode)

    now_wall = time.time()
    run_start_ts = now_wall
    if state is not None:
        if "_invocation_start_mono" in state:
            el = max(0.0, time.monotonic() - state["_invocation_start_mono"])
            run_start_ts = now_wall - el
        elif "created_at" in state:
            try:
                cat = state["created_at"]
                if isinstance(cat, (int, float)):
                    run_start_ts = float(cat)
                elif isinstance(cat, str):
                    ts = dt.datetime.fromisoformat(
                        cat.replace("Z", "+00:00")
                    ).timestamp()
                    run_start_ts = ts
            except Exception:
                pass

    queue = state.get("queue") if state else None
    passed, failed, dep_blocked, skipped = compute_queue_tally_detailed(queue)
    total_items = progress_display_total(queue) if queue else 0
    finished_count = (
        sum(
            1
            for it in queue
            if isinstance(it, Mapping)
            and it.get("status") not in ("queued", "not-run", "not-started")
            and item_is_dispatchable_work(it)
        )
        if queue
        else 0
    )
    current_idx = min(total_items, finished_count)

    setid = ""
    id6 = ""
    action = None
    last_item: Mapping[str, Any] | None = None
    if state:
        setid = state.get("setid") or ""
        id6 = state.get("id6") or ""
        action = state.get("action")
        if queue:
            if not setid:
                for it in reversed(queue):
                    if isinstance(it, Mapping) and it.get("setid"):
                        setid = it["setid"]
                        break
            if not id6 and len(queue) == 1 and isinstance(queue[0], Mapping):
                id6 = queue[0].get("id6", "")
            if not action:
                for it in reversed(queue):
                    if isinstance(it, Mapping) and it.get("action"):
                        action = it["action"]
                        break
            if len(queue) == 1 and isinstance(queue[0], Mapping):
                last_item = queue[0]

    options = state.get("options") if state else {}
    if not model:
        model = resolve_statusline_model(options, role="execute", state=state)
    if not variant and options:
        variant = options.get("variant")

    if tracker is None and state and "_tracker" in state:
        tracker = state.get("_tracker")
    if tracker is None and state and queue:
        fallback_tracker = StreamTracker()
        fallback_tracker.seed_from_state(state)
        if (
            fallback_tracker.cost > 0
            or fallback_tracker.input_tokens > 0
            or fallback_tracker.output_tokens > 0
            or fallback_tracker.cache_tokens > 0
        ):
            tracker = fallback_tracker

    stop_level = None
    if state and "_stop_level" in state:
        stop_level = state["_stop_level"]
    elif run_dir is not None:
        try:
            from agent_workflows import runner_stop

            stop_level = runner_stop.poll_stop(run_dir)
        except Exception:
            stop_level = None

    cwd = None
    run_id = None
    if state:
        cwd = state.get("repo") or state.get("cwd")
        run_id = state.get("run_id")
    if not run_id and run_dir is not None:
        p_rd = Path(run_dir)
        if p_rd.name.startswith("run-"):
            run_id = p_rd.name
    if not cwd:
        cwd = os.getcwd()

    parked_questions = None
    if state is not None:
        try:
            from agent_workflows import runner_shared

            parked_questions = runner_shared.parked_question_count(state)
        except Exception:
            parked_questions = None

    telemetry = _statusline_layout.compute_queue_telemetry(
        state,
        current_item=last_item,
        now_ts=now_wall,
        run_start_ts=run_start_ts,
    )
    agy_quota = (
        _agy_quota.load_agy_quota_snapshot()
        if str(runner or "").strip().lower() in ("agy", "antigravity")
        else None
    )
    artifact_title = (
        _statusline_layout.resolve_artifact_title(last_item, repo=cwd) or None
        if last_item is not None
        else None
    )
    eff_width = width if width is not None else _live_terminal_width(stream)

    lines = format_statusline_lines(
        now_ts=now_wall,
        run_start_ts=run_start_ts,
        item_start_ts=now_wall,
        last_act_ts=now_wall,
        current_idx=current_idx,
        total_items=total_items,
        setid=setid,
        id6=id6,
        tracker=tracker,
        pal=pal,
        stall_remaining=None,
        progress_source=None,
        action=action,
        artifact_kind=(
            statusline_artifact_kind_for_item(last_item)
            if last_item is not None
            else None
        ),
        use_unicode=pal.use_unicode,
        activity=None,
        runner=runner,
        model=model,
        variant=variant,
        divider_style=divider_style,
        stop_level=stop_level,
        items_passed=passed if queue else None,
        items_failed=failed if queue else None,
        items_dep_blocked=dep_blocked if queue else 0,
        items_skipped=skipped if queue else 0,
        cwd=cwd,
        run_id=run_id,
        parked_questions=parked_questions,
        width=eff_width,
        artifact_title=artifact_title,
        eta_seconds=telemetry["eta_seconds"],
        avg_item_seconds=telemetry["avg_item_seconds"],
        avg_step_seconds=telemetry["avg_step_seconds"],
        validation_errors=telemetry["validation_errors"],
        retries=telemetry["retries"],
        fix_its=telemetry["fix_its"],
        attempt_no=telemetry["attempt_no"],
        retry_budget=telemetry["retry_budget"],
        attempted_items=telemetry["attempted_items"],
        agy_quota=agy_quota,
    )

    stream.write("\n".join(lines) + "\n")
    if getattr(stream, "isatty", None) and stream.isatty():
        stream.write(_CURSOR_SHOW)
    stream.flush()


_ACTIVE_STATUSLINE: Statusline | None = None


def pause_active_statusline() -> None:
    """Pause any active statusline so prompts or critical messages aren't overwritten."""
    if _ACTIVE_STATUSLINE is not None:
        _ACTIVE_STATUSLINE.pause()


def resume_active_statusline() -> None:
    """Resume any active statusline after a prompt completes."""
    if _ACTIVE_STATUSLINE is not None:
        _ACTIVE_STATUSLINE.resume()


def get_active_statusline() -> Statusline | None:
    """Return the currently active Statusline instance, if any."""
    return _ACTIVE_STATUSLINE


class _PhaseTimeout:
    """Lightweight watchdog-shaped deadline for bounded coordinator phases (lock wait, suite check)."""

    def __init__(self, timeout: float, start_mono: float | None = None) -> None:
        self.timeout = float(timeout)
        self.start_mono = time.monotonic() if start_mono is None else float(start_mono)

    def remaining(self) -> float:
        return max(0.0, self.timeout - (time.monotonic() - self.start_mono))


@contextlib.contextmanager
def temporary_active_activity(
    activity: str,
    *,
    timeout: float | None = None,
    progress_source: str | None = None,
) -> Any:
    """Temporarily override the live Statusline's activity (and optional phase timeout/source)."""
    sl = _ACTIVE_STATUSLINE
    if sl is None:
        yield
        return
    with sl._lock:
        prev_activity = sl.activity
        prev_override = sl._turn_activity_override
        prev_watchdog = sl.watchdog
        prev_stall_timeout = sl._stall_timeout
        prev_progress_source = sl.progress_source
        prev_last_activity = sl._last_activity
        sl.activity = activity
        sl._turn_activity_override = True
        can_set_phase_wd = sl.watchdog is None or isinstance(sl.watchdog, _PhaseTimeout)
        if can_set_phase_wd:
            if timeout is not None and float(timeout) > 0:
                phase_wd = _PhaseTimeout(float(timeout))
                sl.watchdog = phase_wd
                sl._stall_timeout = phase_wd.timeout
                sl._last_activity = phase_wd.start_mono
            elif isinstance(sl.watchdog, _PhaseTimeout):
                sl.watchdog = None
                sl._stall_timeout = None
                sl._last_activity = time.monotonic()
        if progress_source is not None and can_set_phase_wd:
            sl.progress_source = progress_source
        sl.redraw()
    try:
        yield
    finally:
        with sl._lock:
            sl.activity = prev_activity
            sl._turn_activity_override = prev_override
            if sl.watchdog is None or isinstance(sl.watchdog, _PhaseTimeout):
                sl.watchdog = prev_watchdog
                sl._stall_timeout = prev_stall_timeout
                sl.progress_source = prev_progress_source
                sl._last_activity = prev_last_activity
            sl.redraw()


@contextlib.contextmanager
def temporary_active_timeout(
    timeout: float | None,
    *,
    progress_source: str | None = None,
) -> Any:
    """Attach a phase-scoped timeout to the active foreground Statusline without clobbering a turn watchdog."""
    sl = _ACTIVE_STATUSLINE
    if sl is None or threading.current_thread() is not threading.main_thread():
        yield
        return
    with sl._lock:
        if sl.watchdog is not None and not isinstance(sl.watchdog, _PhaseTimeout):
            yield_without_change = True
        else:
            yield_without_change = False
            prev_watchdog = sl.watchdog
            prev_stall_timeout = sl._stall_timeout
            prev_progress_source = sl.progress_source
            prev_last_activity = sl._last_activity
            if timeout is not None and float(timeout) > 0:
                phase_wd = _PhaseTimeout(float(timeout))
                sl.watchdog = phase_wd
                sl._stall_timeout = phase_wd.timeout
                sl._last_activity = phase_wd.start_mono
            if progress_source is not None:
                sl.progress_source = progress_source
            sl.redraw()
    if yield_without_change:
        yield
        return
    try:
        yield
    finally:
        with sl._lock:
            if sl.watchdog is None or isinstance(sl.watchdog, _PhaseTimeout):
                sl.watchdog = prev_watchdog
                sl._stall_timeout = prev_stall_timeout
                sl.progress_source = prev_progress_source
                sl._last_activity = prev_last_activity
            sl.redraw()


@contextlib.contextmanager
def item_statusline(
    run_dir: Path | str | None,
    state: Mapping[str, Any],
    item: Mapping[str, Any],
    *,
    pal: Palette,
    tracker: StreamTracker | None = None,
    runner: str = "agy",
    model: str | None = None,
    variant: str | None = None,
    stream: TextIO | None = None,
) -> Any:
    """Keep a live Statusline pinned and ticking for the full item lifecycle (turn + post-turn work)."""
    if _ACTIVE_STATUSLINE is not None:
        yield _ACTIVE_STATUSLINE
        return
    options = state.get("options") or {}
    output_mode = options.get("output_mode", "clean")
    out_stream = sys.stdout if stream is None else stream
    is_tty = bool(getattr(out_stream, "isatty", None) and out_stream.isatty())
    queue = state.get("queue", []) or []
    total_items = dispatchable_work_total(queue) or 1
    current_idx = completed_work_count(dict(item), dict(state))
    run_start_mono = state.get("_invocation_start_mono")
    if run_start_mono is None:
        run_start_mono = time.monotonic()
    active_tty_clean = is_tty and output_mode == "clean"
    artifact_title = (
        _statusline_layout.resolve_artifact_title(
            item, repo=state.get("repo") or state.get("cwd")
        )
        or None
    )
    sl = Statusline(
        pal=pal,
        stream=out_stream,
        tracker=tracker,
        interval=1.0 if active_tty_clean else 0.0,
        current_idx=current_idx,
        total_items=total_items,
        setid=str(item.get("setid", "")),
        id6=str(item.get("id6", "")),
        run_start_mono=run_start_mono,
        action=statusline_action_for_item(dict(item)),
        artifact_kind=statusline_artifact_kind_for_item(item),
        activity=activity_for_item(dict(item)),
        runner=runner,
        model=model
        if model is not None
        else resolve_statusline_model(options, role="execute", state=state),
        variant=variant if variant is not None else options.get("variant"),
        run_dir=run_dir,
        state=state,
        redirect_stdio=active_tty_clean,
        item=item,
        artifact_title=artifact_title,
    )
    with sl:
        yield sl


@contextlib.contextmanager
def open_or_reuse_statusline(
    *,
    pal: Palette,
    stream: TextIO,
    tracker: StreamTracker | None = None,
    interval: float = 1.0,
    current_idx: int = 0,
    total_items: int = 0,
    setid: str = "",
    id6: str = "",
    run_start_mono: float | None = None,
    watchdog: object | None = None,
    action: str | None = None,
    artifact_kind: str | None = None,
    activity: str | None = None,
    runner: str = "agy",
    model: str | None = None,
    variant: str | None = None,
    run_dir: Path | str | None = None,
    state: Mapping[str, Any] | None = None,
    stall_timeout: float | None = None,
) -> Any:
    """Attach a turn to the outer item Statusline if active, else manage a turn-scoped Statusline."""
    active = _ACTIVE_STATUSLINE
    if active is not None:
        active.attach_turn(
            watchdog=watchdog,
            activity=activity,
            current_idx=current_idx,
            total_items=total_items,
            model=model,
            variant=variant,
            stall_timeout=stall_timeout,
        )
        try:
            yield active
        finally:
            active.detach_turn()
        return

    sl = Statusline(
        pal=pal,
        stream=stream,
        tracker=tracker,
        interval=interval,
        current_idx=current_idx,
        total_items=total_items,
        setid=setid,
        id6=id6,
        run_start_mono=run_start_mono,
        watchdog=watchdog,
        action=action,
        artifact_kind=artifact_kind,
        activity=activity,
        runner=runner,
        model=model,
        variant=variant,
        run_dir=run_dir,
        state=state,
        stall_timeout=stall_timeout,
    )
    with sl:
        yield sl


class Heartbeat:
    """Periodic quiet-stream line for a driver turn, stating the stall countdown.

    The line deliberately does NOT say a bare "still working": that wording read as
    reassurance while a kill countdown ran invisibly, making a doomed turn
    indistinguishable from a healthy one. Instead it reports time since the last OBSERVED
    PROGRESS, the remaining time before the stall kill, and WHICH source last showed
    progress (``stdout`` or ``subagent``).

    The countdown is sourced from the stall watchdog itself (duck-typed ``remaining()``),
    never from ``self._last_activity``, so the number displayed cannot disagree with the
    clock that actually terminates the child.
    """

    def __init__(
        self,
        pal: Palette,
        label: str,
        stream: TextIO,
        interval: float = 15.0,
        watchdog: object | None = None,
    ) -> None:
        self.pal = pal
        self.label = label
        self.stream = stream
        self.interval = interval
        self.watchdog = watchdog
        self.progress_source: str | None = None
        self._last_activity = time.monotonic()
        self._start = time.monotonic()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._enabled = interval > 0

    def touch(self, source: str | None = None) -> None:
        self._last_activity = time.monotonic()
        if source:
            self.progress_source = source

    def stall_remaining(self) -> float | None:
        """Remaining time before the stall kill, read from the watchdog (None if absent)."""
        watchdog = self.watchdog
        if watchdog is None:
            return None
        try:
            return watchdog.remaining()  # type: ignore[attr-defined]
        except Exception:
            return None

    def format_idle(self) -> str:
        idle = int(time.monotonic() - self._last_activity)
        return format_compact_duration(idle)

    def format_message(self) -> str:
        elapsed = int(time.monotonic() - self._start)
        el_str = format_compact_duration(elapsed)
        idle_str = self.format_idle()
        countdown = format_stall_countdown(self.stall_remaining(), self.progress_source)
        tail = f", stall {countdown}" if countdown else ""
        return (
            f"    \u2026 {self.label}: no progress {idle_str} ({el_str} elapsed{tail})"
        )

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            idle = time.monotonic() - self._last_activity
            if idle >= self.interval:
                msg = self.pal(self.format_message(), "dim")
                self.stream.write(msg + "\n")
                self.stream.flush()

    def __enter__(self) -> Heartbeat:
        if self._enabled:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)


def format_digital_duration(seconds: float | None) -> str:
    """Format duration seconds into HH:MM:SS stopwatch format (e.g. '00:08:42', '00:14:22', '01:04:12')."""
    if seconds is None or seconds < 0:
        return "00:00:00"
    total_secs = int(round(seconds))
    hrs, rem = divmod(total_secs, 3600)
    mins, rem_s = divmod(rem, 60)
    return f"{hrs:02d}:{mins:02d}:{rem_s:02d}"


def format_mmss_duration(seconds: float | None) -> str:
    """Format duration seconds into MM:SS format (or HH:MM:SS if >= 3600 seconds).

    Examples: 0 -> '00:00', 900 -> '15:00', 3661 -> '01:01:01'.
    """
    if seconds is None or seconds < 0:
        return "00:00"
    total_secs = int(round(seconds))
    hrs, rem = divmod(total_secs, 3600)
    mins, rem_s = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{rem_s:02d}"
    return f"{mins:02d}:{rem_s:02d}"


def format_compact_duration(seconds: float | None) -> str:
    """Format duration seconds into compact statusline format (e.g. '0m00s', '4m08s', '1h04m21s', '3h07m56s', '1d 3h07m56s')."""
    if seconds is None or seconds < 0:
        return "0m00s"
    secs = int(round(seconds))
    if secs < 3600:
        mins, rem_s = divmod(secs, 60)
        return f"{mins}m{rem_s:02d}s"
    hrs, rem = divmod(secs, 3600)
    mins, rem_s = divmod(rem, 60)
    if hrs < 24:
        return f"{hrs}h{mins:02d}m{rem_s:02d}s"
    days, rem_h = divmod(hrs, 24)
    return f"{days}d {rem_h}h{mins:02d}m{rem_s:02d}s"


def format_duration(seconds: float | None) -> str:
    """Format duration seconds into a human-readable string (e.g. '0s', '12s', '4m 12s', '1h 04m 12s', '1d 03h 07m 56s')."""
    if seconds is None or seconds < 0:
        return "0s"
    secs = int(round(seconds))
    if secs < 60:
        return f"{secs}s"
    mins, rem_s = divmod(secs, 60)
    if mins < 60:
        return f"{mins}m {rem_s:02d}s"
    hrs, rem_m = divmod(mins, 60)
    if hrs < 24:
        return f"{hrs}h {rem_m:02d}m {rem_s:02d}s"
    days, rem_h = divmod(hrs, 24)
    return f"{days}d {rem_h}h {rem_m:02d}m {rem_s:02d}s"


def format_spec_impact_announcement(
    impacts: list[dict[str, Any]],
    pal: Palette | None = None,
) -> list[str]:
    """Announce, BEFORE the run starts, which queued plans declare they will change a SPEC.

    WHY THIS EXISTS (maintainer request 2026-09-07). A plan's `- Scope-Paths:` is its declared
    allowlist of files it may touch, and the finalize gate already reconciles the real change set
    against it. But nothing SURFACED a spec edit to the operator: `aw oc run` printed the run order and
    nothing else, so "this run will rewrite an approved specification" was discoverable only by opening
    each plan. A spec is the contract other plans are reviewed against, so an unnoticed spec edit is the
    single highest-leverage change a run can make, and it was the least visible.

    The related policy decision, recorded here because it explains the shape: an IPD MAY edit a spec.
    Plan `23cok-mih99` measured the alternative and found it a dead end, since the flag table it must extend
    is spec-governed while the plan had no spec-edit authority, leaving no route that did not either
    edit an approved spec or weaken a shipped contract test. Specs are living contracts, so the answer
    is to let plans amend them and make the amendment LOUD rather than to forbid it and have the two
    drift apart.

    ``impacts`` is a list of ``{"id6", "setid", "specs": [path, ...]}`` dicts, already computed by the
    caller from each queued item's declared scope. Pure: builds and returns lines, prints nothing.
    """
    if pal is None:
        pal = Palette(False)
    touching = [i for i in impacts if i.get("specs")]
    if not touching:
        return []

    total = sum(len(i.get("specs") or []) for i in touching)
    lines: list[str] = [
        pal(
            f"SPEC CHANGES: {len(touching)} queued plan(s) declare edits to {total} specification "
            "file(s).",
            "bold",
            "yellow",
        ),
        pal(
            "  A spec is the contract other plans are reviewed against, so review these first.",
            "dim",
        ),
    ]
    for item in touching:
        id6 = item.get("id6") or "?"
        setid = item.get("setid") or "?"
        for path in item.get("specs") or []:
            lines.append(pal(f"    {id6} ({setid}) -> {path}", "yellow"))
    return lines


def format_spec_impact_failure(
    exc: BaseException,
    pal: Palette | None = None,
) -> list[str]:
    """Say that the declared-spec-edit computation FAILED, rather than printing nothing (93gar-yeh27 E-01).

    WHY A FAILURE NEEDS ITS OWN WORDING. The announcement is deliberately advisory: a run must start
    even when the impact set could not be built, because refusing to start over a missing line of
    output would be a worse failure than the missing line. But the original handler was
    `except Exception: pass`, which made SILENCE MEAN TWO THINGS: "this run declares no spec edits"
    and "the computation crashed" rendered identically, so an operator could not distinguish a clean
    run from a broken announcer. This restores the distinction: an empty impact set still prints
    nothing (see `format_spec_impact_announcement`), while a failure prints one line naming the
    exception CLASS, which is what tells a reader where to look.

    The exception class is named rather than the full message because the class is the stable,
    non-sensitive part; the message can carry a filesystem path from the operator's machine, and this
    line is pasted into reports. Pure: builds and returns lines, prints nothing.
    """
    if pal is None:
        pal = Palette(False)
    return [
        pal(
            "SPEC CHANGES: could not be computed "
            f"({type(exc).__name__}); the run is starting anyway. Any declared "
            "spec edit in this queue is therefore UNREPORTED, not absent.",
            "bold",
            "yellow",
        )
    ]


def format_spec_edit_report(
    summary: dict[str, Any],
    pal: Palette | None = None,
    *,
    partial: bool = False,
) -> list[str]:
    """Report, at RUN END, which specs the run declared and which it actually changed (93gar-yeh27 E-03).

    WHY AN END-OF-RUN REPORT IS NEEDED WHEN A START ONE EXISTS. The start announcement is made before
    any work is dispatched, which is the right moment to warn but the wrong moment to be believed: it
    can only report what plans DECLARE, and on a long run it is buried at the top of a scrollback by
    the time anything has happened. This one runs where the run summary is read and reports what was
    RECONCILED - the declared set compared against the paths the finalize gate actually saw change.

    WHAT IT REFUSES TO CLAIM, which is most of its design. The reconciliation it consumes is per-ITEM
    and exists only for an item that reached finalize, and it returns an EMPTY result both when the
    delta was clean and when the precheck REFUSED. So an empty result is ambiguous in exactly the way
    the start announcement's swallowed exception used to be, and this renderer therefore never prints a
    positive all-clear on the strength of emptiness alone:

      * `reconciled` items are vouched for, and only these produce a clean statement.
      * `refused` items are named as UNVERIFIED, because their scope was never actually checked.
      * `not_finalized` items are named as such, because there is no delta for them at all.

    ``partial`` marks the two non-primary summary sites per host (interrupt/SIGTERM, DriverError), where
    the run did not complete and the reconciliation is necessarily half-computed. The maintainer
    required those sites be WIRED and LABELLED rather than suppressed (OQ-01, 2026-09-08): an aborted
    run is when an operator most needs to know a spec was rewritten.

    ``summary`` is the JSON-safe dict the runner's `spec_edit_summary` produces. Pure: builds and
    returns lines, prints nothing, and imports no runner.
    """
    if pal is None:
        pal = Palette(False)
    declared = summary.get("declared") or {}
    reconciled = summary.get("reconciled") or []
    refused = list(summary.get("refused") or [])
    not_finalized = list(summary.get("not_finalized") or [])

    changed = [r for r in reconciled if r.get("modified_not_declared")]
    unfulfilled = [r for r in reconciled if r.get("declared_not_modified")]
    # Say NOTHING when the run had nothing to do with specs AND nothing was left unverifiable. A run
    # that touched no spec should not grow a section telling the operator so; but if any item's scope
    # went unchecked we must still speak, because silence there would be the false all-clear.
    if not declared and not changed and not unfulfilled and not refused:
        return []

    lines: list[str] = [
        pal("SPEC EDITS THIS RUN", "bold", "yellow"),
    ]
    if partial:
        lines.append(
            pal(
                "  POSSIBLY INCOMPLETE: this run did not finish, so the reconciliation below "
                "covers only the items that reached finalize.",
                "bold",
                "yellow",
            )
        )
    if declared:
        total = sum(len(v) for v in declared.values())
        lines.append(
            pal(
                f"  Declared: {len(declared)} plan(s) declared edits to {total} "
                "specification file(s).",
                "dim",
            )
        )
        for id6 in sorted(declared):
            for path in declared[id6]:
                lines.append(pal(f"    {id6} declared -> {path}", "yellow"))
    if changed:
        lines.append(
            pal(
                "  UNDECLARED SPEC CHANGE(S): a spec was modified WITHOUT being declared in "
                "`- Scope-Paths:`.",
                "bold",
                "red",
            )
        )
        for rec in changed:
            for path in rec.get("modified_not_declared") or []:
                lines.append(
                    pal(f"    {rec.get('id6')} modified (undeclared) -> {path}", "red")
                )
    if unfulfilled:
        lines.append(
            pal(
                "  DECLARED BUT NOT MODIFIED: the plan promised this amendment and did not "
                "make it.",
                "yellow",
            )
        )
        for rec in unfulfilled:
            for path in rec.get("declared_not_modified") or []:
                lines.append(
                    pal(
                        f"    {rec.get('id6')} declared, unmodified -> {path}", "yellow"
                    )
                )
    # The aggregation counts, always, because they are what tell a reader how much of the above to
    # trust. Printed even when every number is 0 for the reconciled case: "reconciled 0 item(s)" is a
    # materially different report from a clean one and must not look like it.
    lines.append(
        pal(
            f"  Reconciled {len(reconciled)} item(s); "
            f"{len(refused)} could NOT be reconciled (finalize precheck refused); "
            f"{len(not_finalized)} never finalized.",
            "dim",
        )
    )
    if refused:
        lines.append(
            pal(
                "  UNVERIFIED: the finalize precheck refused for "
                + ", ".join(sorted(refused))
                + ", so no spec-edit claim is made for these items (an empty "
                "reconciliation is NOT an all-clear).",
                "bold",
                "yellow",
            )
        )
    if not_finalized:
        lines.append(
            pal(
                "  NOT FINALIZED: " + ", ".join(sorted(not_finalized)) + ".",
                "dim",
            )
        )
    return lines


def format_run_order_announcement(
    rationale: dict[str, Any],
    pal: Palette | None = None,
    *,
    omitted_ids: Collection[str] | None = None,
) -> list[str]:
    """Render the run's execution order, warning distinctly when it diverges from what was requested.

    runorder (88ruy-joy12) E-04. The ONE definition of this wording in the package: both host drivers call
    it, so an improvement here reaches `aw oc run` and `aw agy run` together and cannot re-fork (the
    `Heartbeat` divergence this module's docstring records is exactly that failure).

    ``rationale`` is the JSON-safe dict produced by the runner's ``run_order_rationale``: ``requested``
    and ``executed`` id6 lists, ``reordered``, per-item ``causes``, ``request_kind``, ``selectors``.

    Two deliberate wording rules:

    * The order is ALWAYS rendered, reordered or not, so the log is an audit trail rather than
      something to reconstruct from event timestamps.
    * "typed order" is used ONLY when ``request_kind == "typed"``, i.e. the selectors were literal
      id6 tokens the operator actually typed in that sequence. An expansion (a setid, `all`,
      `reviews`, a path) is called the "requested order" and names the selector it came from, because
      claiming the operator typed a manifest-derived order would misinform in exactly the direction
      that teaches people to ignore the warning.

    Pure: builds and returns lines, prints nothing, and imports no runner.
    """
    if pal is None:
        pal = Palette(False)
    requested = list(rationale.get("requested") or [])
    executed = list(rationale.get("executed") or [])
    causes = dict(rationale.get("causes") or {})
    reordered = bool(rationale.get("reordered"))
    typed = str(rationale.get("request_kind") or "expanded") == "typed"
    selectors = list(rationale.get("selectors") or [])

    omitted_set = {str(x) for x in omitted_ids if x} if omitted_ids else set()
    req_label = "typed order" if typed else "requested order"
    lines: list[str] = []

    if omitted_set:
        visible_executed = [id6 for id6 in executed if str(id6) not in omitted_set]
        visible_requested = [id6 for id6 in requested if str(id6) not in omitted_set]
        source_for_count = executed if executed else requested
        omitted_count = sum(1 for id6 in source_for_count if str(id6) in omitted_set)
        seq = "  ".join(
            f"{idx:02d} {id6}" for idx, id6 in enumerate(visible_executed, start=1)
        )
        display_seq = seq if visible_executed else "(none)"
        lines.append(
            pal(f"Run order ({len(visible_executed)} item(s)): {display_seq}", "bold")
        )
        if omitted_count > 0:
            lines.append(
                pal(
                    f"  Omitted {omitted_count} already-executed item(s) from display.",
                    "dim",
                )
            )
        visible_reordered = visible_requested != visible_executed
    else:
        visible_executed = executed
        visible_requested = requested
        seq = "  ".join(
            f"{idx:02d} {id6}" for idx, id6 in enumerate(visible_executed, start=1)
        )
        lines.append(pal(f"Run order ({len(visible_executed)} item(s)): {seq}", "bold"))
        visible_reordered = reordered

    if not typed and selectors:
        lines.append(
            pal(
                "  Requested order was expanded from selector "
                f"{' '.join(selectors)} in manifest order, not typed item by item.",
                "dim",
            )
        )

    if not visible_reordered:
        lines.append(pal(f"  Matches the {req_label}; nothing was reordered.", "dim"))
        return lines

    req_seq = "  ".join(
        f"{idx:02d} {id6}" for idx, id6 in enumerate(visible_requested, start=1)
    )
    lines.append(
        pal(
            f"WARNING: the execution order DIFFERS from the {req_label}.",
            "bold",
            "yellow",
        )
    )
    lines.append(pal(f"  {req_label}:  {req_seq}", "yellow"))
    lines.append(pal(f"  execution order: {seq}", "yellow"))
    if omitted_set:
        visible_req_idx = {id6: i for i, id6 in enumerate(visible_requested)}
        for visible_exec_idx, id6 in enumerate(visible_executed):
            if visible_req_idx.get(id6) != visible_exec_idx:
                reason = causes.get(id6)
                if reason:
                    lines.append(pal(f"  - {id6}: {reason}", "yellow"))
    else:
        for id6 in visible_executed:
            reason = causes.get(id6)
            if reason:
                lines.append(pal(f"  - {id6}: {reason}", "yellow"))
    return lines


def item_is_dispatchable_work(item: Mapping[str, Any]) -> bool:
    """Will this queue entry ever be HANDED TO AN AGENT in this run? The progress denominator.

    THE DEFECT THIS FIXES, measured on live run `run-20260922T003657Z-1022108` (2026-09-22). Selecting
    two Sets whose members are partly already done put 62 entries in the queue of which TEN arrived
    `initial_status: executed` and two arrived needing approval, so the runner announced `IPD 07/62`
    and `Progress: .../62` while only 50 items could ever be dispatched. The maintainer's statement of
    it is exact: running a 5-member and a 6-member Set with 3 and 2 already executed "will start
    counting at 5/11 instead of 0/6. The run will not run the 5 that are executed and therefore it
    MUST NOT count them in the progress."

    IT INFLATES BOTH HALVES OF THE FRACTION, which is why the number looks plausible and is wrong
    twice. A pre-executed entry is counted in `total_items` because that is `len(queue)`, AND in
    `completed_count` because its status is not `queued`, so a run that has done nothing opens at
    `10/62` instead of `0/50`. Neither figure describes work this run will perform.

    WHAT COUNTS AS DISPATCHABLE: an entry whose `initial_status` was NOT already terminal-successful,
    and which is not frozen `reviewed` awaiting approval. Both exclusions are read from state the
    queue builder ALREADY writes (`initial_status`, set at `runner_shared.initialize_run`), so this
    invents no new field and cannot disagree with the dispatcher about what it will pick up.

    EXCLUDED FROM THE COUNT, NOT FROM THE TABLE, and the distinction is deliberate. A Set member that
    executed in an earlier run is legitimate provenance: it belongs in the summary listing, because a
    reader needs to see the Set is complete rather than wonder where its other members went. What it
    must not do is claim a share of THIS run's progress. Callers therefore keep iterating the whole
    queue and use this predicate only where a count of WORK is meant.

    ``reviewed`` IS EXCLUDED FOR THE SAME REASON AS ``executed``, not as a bonus fix: a frozen
    `reviewed` entry is never dispatched (`initial_queue_status` gives it that status precisely because
    its plan status is outside `NON_TERMINAL_QUEUE_STATUSES`), so counting it promises an agent turn
    that cannot happen. Measured in the same run: 2 of the 62.

    Refuses a non-mapping entry by returning False, which is fail-closed and ensures an unreadable entry never inflates the progress denominator or claims to be dispatchable work.
    """

    if not isinstance(item, Mapping):
        return False

    initial = str(item.get("initial_status") or "").strip()
    # The queue builder preserves exactly one terminal status, `executed` (see
    # `runner_shared.initial_queue_status`, whose fix is deliberately narrow). So that single value is
    # what "arrived already done" means here; a broader terminal set would be inventing cases the
    # builder cannot produce.
    if initial == "executed":
        return False
    # Frozen awaiting approval. Read the LIVE status, because this is the state the builder assigns at
    # queue build and nothing in a run promotes it without an explicit operator act.
    if str(item.get("status") or "").strip() == "reviewed" and not item.get("attempts"):
        return False
    return True


def dispatchable_work_total(queue: Sequence[Mapping[str, Any]]) -> int:
    """How many queue entries this run can actually dispatch. The honest progress denominator.

    Returns at least 1 when the queue is non-empty but nothing is dispatchable, so a caller dividing
    by it cannot raise; a `0/0` run is reported by the `queued` count being zero rather than by a
    crash in the progress bar. An EMPTY queue returns 0, because there is genuinely nothing.
    """

    if not queue:
        return 0
    return sum(1 for item in queue if item_is_dispatchable_work(item)) or 1


def progress_display_total(queue: Sequence[Mapping[str, Any]]) -> int:
    """The honest progress denominator for the run summary display.

    Returns 0 for an empty queue, the true dispatchable count when that count is
    non-zero, and len(queue) (the MATCHED artifact count) when the queue is non-empty
    but nothing is dispatchable.

    THE MEASURED DEFECT (F-01):
    In a zero-dispatch run matching 8 artifacts, collapsing the denominator to 1
    caused the run summary to render 'Progress: 0/1' and 'Total (0/1 items run)'
    directly above 8 per-artifact rows and alongside '(8 reviewed)' and '8 matched',
    contradicting the table and disposition summary.

    WHY THE FALLBACK IS THE MATCHED COUNT RATHER THAN 1 (F-02):
    The trailing 'or 1' in dispatchable_work_total was justified solely as a divide
    guard ('so a caller dividing by it cannot raise'). Nothing justified collapsing
    the displayed denominator, which was an unchosen side effect. Falling back to
    len(queue) for a non-empty zero-dispatch queue makes the denominator honestly
    state the matched artifact count, agreeing by construction with the disposition
    summary (F-08).

    WHY THIS IS A SECOND ACCESSOR RATHER THAN AN EDIT TO dispatchable_work_total (F-04, F-06):
    The obvious fix of removing the 'or 1' from dispatchable_work_total measurably
    regresses the outcome word across five queue shapes, flipping NO WORK PERFORMED
    and COMPLETED to QUEUED (F-04). Furthermore, three call sites consume
    dispatchable_work_total for live display: runner_shared.run_ipd binds it bare
    for the 'IPD nn/NN' banner, and oc_runipd plus agy_runipd each add their own
    'or 1' for the live statusline. All three are reached only for an item being
    dispatched, at which point the item is marked running with an attempt appended,
    so the raw dispatchable count is >= 1 and the zero-dispatch fallback is
    unreachable (F-06). Keeping dispatchable_work_total untouched guarantees the
    banner and live statuslines remain completely unaffected.
    """
    if not queue:
        return 0
    return sum(1 for item in queue if item_is_dispatchable_work(item)) or len(queue)


#: Queue statuses that mean an entry's turn in this run is over, for progress counting.
_SETTLED_PROGRESS_STATUSES: frozenset[str] = frozenset(
    {
        "executed",
        "reviewed",
        "approved",
        "substantially-complete",
        "partial",
        "blocked",
        "dependency-blocked",
        "failed-safely",
        "fail-gate",
        "fail-begin",
        "fail-lane",
        "fail-verify",
        "fail-depend",
        "fail-merge",
        "not-run",
        "failed",
        "integration-blocked",
        "merge-conflict",
        "merge-needs-human",
        "merge-refused",
    }
)


def _item_is_settled_progress(item: Mapping[str, Any]) -> bool:
    """Whether a dispatchable queue entry has settled in this run for progress counting.

    Zero-attempt settled entries (such as a programmatically retired orchestrator with
    ``action="orchestrate", status="executed", attempts=[]`` or pre-turn settled blocks/failures
    like ``dependency-blocked``, ``fail-depend``, ``fail-begin``, ``fail-gate``, or ``not-run``)
    count as settled without requiring an agent attempt. Only ``status == "approved"`` is ambiguous
    when ``attempts`` is empty (an unstarted execute entry can carry ``status="approved"`` alongside
    a settled review/approve outcome), so ``"approved"`` requires at least one recorded attempt.
    """
    status = item.get("status")
    if status not in _SETTLED_PROGRESS_STATUSES:
        return False
    if status == "approved" and not item.get("attempts"):
        return False
    return True


def completed_work_count(item: Mapping[str, Any], state: Mapping[str, Any]) -> int:
    """How many OTHER dispatchable entries have settled: the live statusline's progress numerator.

    `execution_index` is a position in the run order, so `seq - 1` under-counts whenever an item
    resumes after later items finished. Measured on `run-20261118T041454Z-805005`: `14nep-vod52` (first
    in the run order) paused for a question while `87wig-zuq82` was reviewed, and on resume the live box
    read `0/3` beside `1 ok`. Counting settled entries keeps the live box consistent with its tally.
    Pre-existing `initial_status == "executed"` and unattempted `status == "reviewed"` entries are
    excluded by `item_is_dispatchable_work`, while `_item_is_settled_progress` counts zero-attempt
    programmatic settlements (such as retired orchestrators and pre-turn dependency blocks) without
    counting unstarted `status == "approved"` execute entries.
    """
    id6 = str(item.get("id6") or "")
    return sum(
        1
        for it in state.get("queue") or []
        if isinstance(it, Mapping)
        and str(it.get("id6") or "") != id6
        and item_is_dispatchable_work(it)
        and _item_is_settled_progress(it)
    )


def execution_index(item: dict[str, Any], state: dict[str, Any]) -> int:
    """The 1-based index of an item in the run's execution sequence.

    runorder (88ruy-joy12) sequence alignment. `item['position']` is the item's
    frozen queue identity (used for session/outcome/prompt filenames and tiebreaking),
    which equals the execution order only when nothing was reordered. When dependencies
    or operators cause the execution order to diverge from requested position, the
    execution sequence index (1..total) must reflect the order in which items actually
    run, matching `state["run_order"]["executed"]` and the run order announcement.

    Returns the 1-based execution index if found in `state["run_order"]["executed"]`,
    otherwise falls back to `item.get("position", 1)`.
    """
    executed = (state.get("run_order") or {}).get("executed")
    id6 = str(item.get("id6") or "")
    queue = state.get("queue") or []
    # Count only entries this run can dispatch, so the NUMERATOR matches the
    # `dispatchable_work_total` denominator. Without this, a Set with 4 of 10 members already
    # executed opened at `5/6` instead of `1/6` (the denominator was fixed on 2026-09-22 and the
    # index was not; branch `statusbar-run-progress` held the original fix).
    not_work = {str(it.get("id6")) for it in queue if not item_is_dispatchable_work(it)}
    if executed and id6 in executed:
        if id6 in not_work:
            return executed.index(id6) + 1
        return [x for x in executed if x not in not_work].index(id6) + 1

    completed = 0
    for it in queue:
        if str(it.get("id6")) in not_work:
            continue
        if str(it.get("id6")) != id6 and (
            _item_is_settled_progress(it)
            or (it.get("attempts") and it.get("status") != "queued")
        ):
            completed += 1

    if completed > 0:
        return completed + 1

    pos = item.get("position")
    return int(pos) if isinstance(pos, int) and pos > 0 else 1


def _parse_iso_timestamp(ts_str: str | None) -> float | None:
    """Parse ISO8601 or similar UTC timestamp string into a float epoch timestamp."""
    if not ts_str:
        return None
    try:
        cleaned = ts_str.replace("Z", "+00:00")
        return dt.datetime.fromisoformat(cleaned).timestamp()
    except Exception:
        return None


#: The key a per-item refusal record is stored under on a queue item, so a run's durable state
#: carries the refusal rather than only its stdout. ONE name, referenced by producers and both read
#: surfaces, because the defect this whole record exists to fix (orchprobe 47sav-zer94 F-4) was a renderer
#: reading `driver_error` while the producing code wrote `integration_deferral`: a literal spelled at
#: N sites is exactly how a reader and a writer drift apart.
REFUSAL_KEY = "refusal"

#: The two `integration_signal` values that EARN integration, mirrored here so a LEAF renderer can ask
#: the landing question without importing a runner (98xit-miy78 E-01, option (b)).
#:
#: THE PRODUCER IS `runner_shared` (`INTEGRATION_EARNED_BY_VERIFIER` / `INTEGRATION_EARNED_BY_SUITE`,
#: re-exported by both hosts), and the direction of the copy is FORCED rather than chosen: this module
#: imports NO first-party module at all (stdlib only) and `runner_shared` imports FROM it at module
#: level, so reading the constants from their home would be a circular import. That is the same
#: argument `Refusal`'s docstring makes about living here.
#:
#: WHY THE EARNED VALUES AND NOT THE REFUSED ONES, which is the whole design decision: the renderer
#: must treat an UNKNOWN future signal as a refusal, not as success. Enumerating the three refusal
#: reasons would make every signal added later read as landed until somebody remembered to extend the
#: list - the same miss class as the `integration-blocked` allowlist that once rendered nothing. So
#: EARNED is a closed set of two and everything else non-empty is a refusal BY CONSTRUCTION.
#: `test_run_summary_table.py` cross-checks these two strings against `runner_shared`'s definitions so
#: the copy cannot silently go stale.
INTEGRATION_EARNED_SIGNALS: frozenset[str] = frozenset(
    {
        "verifier",  # runner_shared.INTEGRATION_EARNED_BY_VERIFIER
        "driver-run-suite",  # runner_shared.INTEGRATION_EARNED_BY_SUITE
    }
)

#: The outcome word for a run whose work never reached the project. It must SCREAM, and it must not be
#: a synonym a reader skims past, so it is deliberately NOT `PARTIAL` (which already means "some items
#: completed"), NOT `BLOCKED` (dependency-blocked) and NOT `FAILED` (`failed-safely` /
#: `integration-blocked` / `merge-conflict`, all of which keep their existing word).
#:
#: THE SAME WORD THE CROSS-TREE VIEW USES (`runner_shared.LANE_STRANDED`), so the run summary and
#: `aw attention` name one condition identically instead of teaching an operator two vocabularies.
STRANDED_OUTCOME = "STRANDED"

#: The outcome word for a run whose queue was matched, whose items were never dispatched,
#: and whose dispositions carry an operator remedy (backlog 80hip-cic19 / plan 30suv-vaf93).
#: Spelled as a constant so the table renderer and tests reference the single definition
#: rather than repeating a literal string.
NO_WORK_OUTCOME = "NO WORK PERFORMED"

#: The render-facing status token :func:`render_run_summary_table` emits for a queue entry that
#: was NOT a mapping (77gor-dap43 E-02).
#:
#: CENSUS CONTRACT: A corrupted or non-mapping entry gets its own visible row and its own counted
#: bucket in the `Progress:` status census, preserving the one-row-per-entry census property so a
#: corrupted state file cannot read as a shorter or cleaner run than it was.
#:
#: COORDINATED DUPLICATION WITH SIBLING PLAN 11her-rof44 (F-12): Pending plan 11her-rof44 (from 61puv-nib81) adds a
#: report-facing token of the SAME SPELLING in `runner_shared`. `render_stream` cannot import it:
#: `runner_shared` imports `render_stream` at module level, so a reverse import would cycle, and this
#: module's header restricts first-party imports to `term` and `lifecycle_style`. The two constants
#: are therefore independent definitions with the same spelling by design.
#:
#: LIFECYCLE RESOLUTION (F-13): This token deliberately resolves to the `unknown` stage through
#: :func:`resolve_item_lifecycle` with a diagnostic, which is the correct and honest resolution for an
#: entry whose state genuinely cannot be determined (spec `40guz-bip54` Section 7.2). It must NOT be added
#: to `lifecycle_style._RUNNER_ITEM_PAIRS` (which would assert it is a known runner state) or to
#: `runner_shutdown.KNOWN_ITEM_STATUSES` (which would cause Phase 0 shutdown coherence checks to treat
#: it as a driver-written status).
MALFORMED_ENTRY_TOKEN = "malformed-entry"

#: Placeholder marker in summary table cells for fields that could not be read from a non-mapping queue entry.
UNREADABLE_MARKER = "(unreadable)"

#: Outcome classes used by :func:`render_run_summary_table`'s outcome-word ladder.
OUTCOME_CLASS_SUCCESS: str = "success"
OUTCOME_CLASS_FAILED: str = "failed"
OUTCOME_CLASS_BLOCKED: str = "blocked"
OUTCOME_CLASS_INTERRUPTED: str = "interrupted"
OUTCOME_CLASS_NONE: str = "none"

# --------------------------------------------------------------------------------------------------
# Outcome-word ladder status classification (IPD 18sab-pam85)
#
# RULE: A legacy alias is classified by what its spelling MEANT when it was written,
# because TERMINAL_STATUS_ALIASES is lossy (three distinct historical meanings fold
# into fail-gate) and a run summary must be reproducible from the run's own record
# without re-labelling history; the canonical fail-gate is BLOCKED at token level
# and is discriminated per item by outcome_class_of_item.
# --------------------------------------------------------------------------------------------------

#: Total mapping of every terminal runner status token in runner_shared.TERMINAL_STATES
#: to exactly one outcome class. Defined with literal strings here rather than importing
#: runner_shared at module level to avoid an import cycle (runner_shared imports render_stream
#: at module level).
RUN_OUTCOME_CLASS_BY_STATUS: Mapping[str, str] = types.MappingProxyType(
    {
        # Success class: executed, reviewed, approved, substantially-complete, verified-split
        "executed": OUTCOME_CLASS_SUCCESS,
        "reviewed": OUTCOME_CLASS_SUCCESS,
        "approved": OUTCOME_CLASS_SUCCESS,
        "substantially-complete": OUTCOME_CLASS_SUCCESS,
        "verified-split": OUTCOME_CLASS_SUCCESS,
        # Failed class: failed, failed-safely, fail-lane, fail-verify, fail-merge,
        # integration-blocked, merge-conflict, merge-needs-human, merge-refused
        "failed": OUTCOME_CLASS_FAILED,
        "failed-safely": OUTCOME_CLASS_FAILED,
        "fail-lane": OUTCOME_CLASS_FAILED,
        "fail-verify": OUTCOME_CLASS_FAILED,
        "fail-merge": OUTCOME_CLASS_FAILED,
        "integration-blocked": OUTCOME_CLASS_FAILED,
        "merge-conflict": OUTCOME_CLASS_FAILED,
        "merge-needs-human": OUTCOME_CLASS_FAILED,
        "merge-refused": OUTCOME_CLASS_FAILED,
        # Blocked class: blocked, dependency-blocked, fail-gate, fail-begin, fail-depend, not-run
        "blocked": OUTCOME_CLASS_BLOCKED,
        "dependency-blocked": OUTCOME_CLASS_BLOCKED,
        "fail-gate": OUTCOME_CLASS_BLOCKED,
        "fail-begin": OUTCOME_CLASS_BLOCKED,
        "fail-depend": OUTCOME_CLASS_BLOCKED,
        "not-run": OUTCOME_CLASS_BLOCKED,
        # Interrupted class: interrupted
        "interrupted": OUTCOME_CLASS_INTERRUPTED,
        # None class (contributes no class, reaches PARTIAL/QUEUED tail):
        # partial, not-attempted, retired, already-landed
        "partial": OUTCOME_CLASS_NONE,
        "not-attempted": OUTCOME_CLASS_NONE,
        "retired": OUTCOME_CLASS_NONE,
        "already-landed": OUTCOME_CLASS_NONE,
    }
)

#: Declared legacy alias divergences whose outcome class deliberately differs from its canonical
#: token's class. Each reason cites the record establishing the decision.
DECLARED_OUTCOME_ALIAS_DIVERGENCES: Mapping[str, str] = types.MappingProxyType(
    {
        "failed-safely": (
            "FAILED vs canonical fail-gate BLOCKED at token level (discriminated per item by "
            "outcome_class_of_item): the alias is lossy, failed-safely meant a "
            "nonzero-exit or retry-exhausted turn, and it is still written today by retry and error "
            "handlers (cite 89kax-kij97 F-08 and backlog 17xim-dac32)"
        ),
        "not-attempted": (
            "none vs canonical not-run BLOCKED: pinned QUEUED by plan 30suv-vaf93's E-02 placement "
            "shapes (note spec 40guz-bip54 7.2 puts both spellings in stage abandoned, so this divergence "
            "rests on 30suv-vaf93, not on the spec)"
        ),
        "partial": (
            "none vs canonical fail-verify FAILED: a historical partial meant exit 0 with "
            "incomplete work and renders PARTIAL (cite 46fan-dar37 OQ-03 raw-first precedent)"
        ),
        "substantially-complete": (
            "success vs canonical fail-gate BLOCKED at token level (discriminated per item by "
            "outcome_class_of_item): pinned COMPLETED by plan 30suv-vaf93, and its "
            "non-landing case is caught by the refusal_of_item / work_did_not_land guards rather "
            "than by the status (cite 77tin-nad45, 98xit-miy78, 30suv-vaf93)"
        ),
    }
)

_PRODUCTION_FAILED_REFUSAL_CODES = (
    "SPEC-PRODUCTION-FAILED",
    "BACKLOG-PRODUCTION-FAILED",
)
_CLAIMED_SUCCESS_DISPOSITIONS = ("executed", "completed", "substantially-complete")


def outcome_class_of_item(item: Mapping[str, Any]) -> str:
    """Classify one queue item's outcome for the run summary outcome-word ladder.

    Returns the item's token-level class from RUN_OUTCOME_CLASS_BY_STATUS for all statuses other
    than "fail-gate". For "fail-gate", discriminates live producers using recorded fields:
    crashed/nonzero-exit/production-failed turns -> OUTCOME_CLASS_FAILED, gate refusals ->
    OUTCOME_CLASS_BLOCKED, and refusal-free executed-claim turns with recorded exit 0 ->
    OUTCOME_CLASS_SUCCESS.
    """
    if not isinstance(item, Mapping):
        return OUTCOME_CLASS_NONE
    status = item.get("status")
    if status != "fail-gate":
        return RUN_OUTCOME_CLASS_BY_STATUS.get(status, OUTCOME_CLASS_NONE)
    attempts = item.get("attempts")
    last = (
        next((a for a in reversed(attempts) if isinstance(a, Mapping)), None)
        if isinstance(attempts, list)
        else None
    )
    exit_code = last.get("exit_code") if last is not None else None
    ran = isinstance(exit_code, int) and not isinstance(exit_code, bool)
    if last is not None:
        tfk = last.get("turn_failure_kind")
        if (
            (isinstance(tfk, str) and tfk.strip())
            or (ran and exit_code != 0)
            or last.get("host_error")
        ):
            return OUTCOME_CLASS_FAILED
    if item.get("host_error"):
        return OUTCOME_CLASS_FAILED
    refusal = refusal_of_item(item if isinstance(item, dict) else dict(item))
    if refusal is not None:
        return (
            OUTCOME_CLASS_FAILED
            if refusal.code in _PRODUCTION_FAILED_REFUSAL_CODES
            else OUTCOME_CLASS_BLOCKED
        )
    lo = item.get("last_outcome")
    if (
        ran
        and exit_code == 0
        and str(item.get("action") or "execute") == "execute"
        and not item.get("proposal_record")
        and not item.get("needs_input")
        and isinstance(lo, Mapping)
        and str(lo.get("disposition") or "").strip().lower()
        in _CLAIMED_SUCCESS_DISPOSITIONS
    ):
        return OUTCOME_CLASS_SUCCESS
    return OUTCOME_CLASS_BLOCKED


def _host_error_text(item: Mapping[str, Any]) -> str:
    """The recorded host error as one readable phrase, dropping a generic `ERROR` name."""
    h_err = item.get("host_error")
    if not isinstance(h_err, Mapping):
        return str(h_err or "")
    h_name = str(h_err.get("name") or "").strip()
    h_msg = str(h_err.get("message") or "").strip()
    if h_msg and h_name.lower() in ("", "error"):
        return h_msg
    if h_msg:
        return f"{h_name}: {h_msg}"
    return h_name or "unknown error"


def format_host_error_bullet(item: Mapping[str, Any]) -> list[str]:
    """Diagnostics lines for an item whose session log ended with a host (AI service) error.

    The host error is scraped from the LAST error event of the session log, so it can be the very
    last thing a turn emitted AFTER the agent finished: measured on run-20261114T011406Z-590956,
    where 26heg-neq47's session ended with a 503 `result` event whose `response` held the complete
    review, and the driver then collected the outcome, merged the lane and scored it `reviewed`.
    So the wording is decided by the item's OUTCOME, not by the presence of the error: a
    successful item says the error came after the work and that nothing is needed, and any other
    item says the turn failed and what to do.
    """
    id6 = item.get("id6")
    st = item.get("status")
    err = _host_error_text(item)
    if outcome_class_of_item(item) == OUTCOME_CLASS_SUCCESS:
        merged = bool(item.get("review_integrated") or item.get("integrated"))
        done = f"{st} and merged" if merged else str(st)
        return [
            f"  • {id6}: {done}. The AI service reported an error at the end of the turn, "
            f"after the work was complete ({err}). No action needed."
        ]
    return [
        f"  • {id6}: {st}. The turn failed with an AI service error ({err}).",
        f"    → remedy: read the session log for {id6}; if the service was unavailable, "
        f"re-run this item once it is back.",
    ]


def queue_performed_no_work(queue: Sequence[Mapping[str, Any]]) -> bool:
    """True when this run dispatched nothing AND at least one artifact carries an actionable remedy.

    Consumes :func:`run_selection_policy.summarize_dispositions` with :func:`refusal_of_item`
    as the refusal reader, so this predicate reads the exact same judgement that the closing
    disposition summary reads.

    Returns False for an empty queue, False when any artifact was acted on, and False when
    every matched disposition legitimately needs no remedy (such as an all-already-executed
    queue, which legitimately completed).
    """
    if not queue:
        return False
    if any(isinstance(it, Mapping) and bool(it.get("attempts")) for it in queue):
        return False
    in_queue_id6s = [
        str(it["id6"]) for it in queue if isinstance(it, Mapping) and it.get("id6")
    ]
    rows = run_selection_policy.summarize_dispositions(
        queue, refusal_reader=refusal_of_item, in_queue_id6s=in_queue_id6s
    )
    if not rows:
        return False
    acted = sum(
        count
        for code, count, _ in rows
        if code == run_selection_policy.DISPOSITION_ACTED_ON
    )
    if acted > 0:
        return False
    return any(
        (
            remedy is not None
            or run_selection_policy.remedy_for_disposition(code) is not None
        )
        for code, _count, remedy in rows
    )


#: The `Refusal.code` for an item whose agent answered `needs-human` about a failing test suite
#: (gatewire-01 `33wow-caf98` E-06).
#:
#: DEFINED HERE, AND THE DIRECTION IS FORCED rather than chosen: `runner_shared` already imports this
#: module at module level, so the edge a RENDERER needs to recognize this code cannot run the other
#: way without a circular import. That is the identical reason `Refusal` itself lives here (see its
#: docstring). `runner_shared` imports this name and is the only writer.
#:
#: IT EXISTS AS A CONSTANT rather than as a string compared in two places because the diagnostics
#: block must render this refusal DIFFERENTLY from every other one, and a literal spelled at both the
#: writing and the reading site is exactly how this module's F-4 defect happened (a renderer read
#: `driver_error` while the producer wrote `integration_deferral`).
GATE_ANSWER_NEEDS_HUMAN_CODE = "awaiting-human-decision"


@dataclass(frozen=True)
class Refusal:
    """WHY a run refused one item, and WHAT THE READER SHOULD DO ABOUT IT.

    THE `remedy` FIELD IS THE POINT, AND IT IS REQUIRED RATHER THAN OPTIONAL. `AGENTS.md` records
    the measured failure mode this guards: a gate that says only "X is forbidden" gets complied with
    by DELETION, so a message like "abd123 contains items that are not allowed" very plausibly gets
    "fixed" by deleting items someone thought important enough to write, when a correct
    non-destructive fix existed. A refusal that cannot say what to do next is therefore incomplete by
    construction, which is why omitting `remedy` is a `TypeError` and an empty one is a `ValueError`.

    WHY THIS TYPE LIVES IN `render_stream` AND NOT IN `runner_shared` (orchprobe 47sav-zer94 E-01/F-7),
    stated because the obvious home is the wrong one: `runner_shared` ALREADY imports this module at
    module level (``from agent_workflows.render_stream import Palette, render_run_summary_table``), so
    the edge a renderer needs to READ this record cannot run the other way without a circular import.
    This module imports NO first-party module at all (stdlib only), which is what makes it the safe
    home for a type that both a renderer and the runners must see. Siting it in `runner_shared`
    instead would first require moving `render_run_summary_table`'s import, a different change with
    its own risk.

    Fields:
      ``code``   stable, machine-readable reason code (e.g. ``integration-blocked``), for tooling.
      ``reason`` what happened, in human words.
      ``remedy`` what the reader should DO next. Required, non-empty.
    """

    code: str
    reason: str
    remedy: str

    def __post_init__(self) -> None:
        for field_name in ("code", "reason", "remedy"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"Refusal.{field_name} must be a non-empty string "
                    f"(got {value!r}); a refusal that cannot say what happened "
                    f"or what to do next is incomplete by construction"
                )

    def to_dict(self) -> dict[str, str]:
        """The JSON-safe mapping stored in run state and emitted by machine surfaces."""
        return {"code": self.code, "reason": self.reason, "remedy": self.remedy}

    @classmethod
    def from_obj(cls, obj: Any) -> Refusal | None:
        """Rebuild a :class:`Refusal` from durable state, or ``None`` when there is none.

        TOLERANT BY DESIGN, because the input is a JSON file a previous driver version wrote: a run
        directory frozen before this record existed, or one carrying a malformed value, must render
        the rest of the summary rather than raise. A record missing its ``remedy`` is reported with
        an explicit placeholder instead of being dropped, so the reader learns a refusal happened
        even when the producer failed to say what to do.
        """
        if isinstance(obj, cls):
            return obj
        if not isinstance(obj, dict):
            return None
        code = str(obj.get("code") or "").strip()
        reason = str(obj.get("reason") or "").strip()
        remedy = str(obj.get("remedy") or "").strip()
        if not (code or reason or remedy):
            return None
        return cls(
            code=code or "refused",
            reason=reason or "no reason recorded",
            remedy=remedy or "no remedy recorded; inspect the run records",
        )


def _interrupt_reason_of(item: dict[str, Any]) -> str | None:
    """The interrupt reason for one item, read from WHERE THE RUNNERS ACTUALLY WRITE IT.

    A THIRD INSTANCE OF F-4's DEFECT CLASS, found by this plan's own E-07 guard rather than by
    inspection, which is the strongest argument for that guard existing. The diagnostics block read
    ``item["interrupt_reason"]``, but EVERY producing site writes ``attempt["interrupt_reason"]`` and
    sets only ``item["status"] = "interrupted"``: `oc_runipd` (3 sites), `agy_runipd` (3 sites) and
    `runner_shared.reconcile_item_on_interrupt` (2 sites). So the `interrupted` arm rendered NOTHING
    for the state a real run persists, and the existing test passed only because it HOISTS the reason
    onto the item, a shape no runner produces.

    Read here rather than "fixed" by having eight sites also write an item-level copy, because
    duplicating a field is how the two copies come to disagree; the attempt record is the one place
    that reason legitimately lives. The item-level read is kept FIRST so an already-hoisted value (and
    any future runner that does write one) still wins.

    Refuses a non-mapping entry by returning None, since an unreadable entry carries no attempt record or interrupt reason.
    """
    if not isinstance(item, Mapping):
        return None
    direct = item.get("interrupt_reason")
    if direct:
        return str(direct)
    attempts = item.get("attempts")
    if isinstance(attempts, list):
        for attempt in reversed(attempts):
            if isinstance(attempt, dict) and attempt.get("interrupt_reason"):
                return str(attempt["interrupt_reason"])
    return None


def explain_fail_verify_outcome(
    item: Mapping[str, Any],
    outcome: Mapping[str, Any] | None = None,
    *,
    run_id: str | None = None,
) -> tuple[str, str, str]:
    """Derive ``(code, reason, remedy)`` explaining why an item ended in ``fail-verify``.

    When ``reconcile_disposition`` scores an execute turn as ``fail-verify`` (or ``partial``)
    before the verifier runs, the verifier never executes and no verifier refusal is recorded.
    This helper inspects the collected outcome JSON and attempt metadata to state the exact cause
    (missing outcome file, missing ``disposition`` field such as writing ``status`` instead,
    unrecognized ``disposition``, or an agent-reported ``partial``/``fail-verify`` disposition)
    and names the durable collected outcome path under ``.aw/records/runs/<run-id>/outcomes/``.
    """
    if outcome is None:
        raw_last = item.get("last_outcome")
        if isinstance(raw_last, Mapping):
            outcome = raw_last

    id6 = str(item.get("id6") or "unknown").strip() or "unknown"
    pos = item.get("position")
    rid = str(run_id or "").strip()
    if not rid and isinstance(outcome, Mapping) and outcome.get("run_id"):
        rid = str(outcome["run_id"]).strip()
    attempts = item.get("attempts")
    last_attempt: Mapping[str, Any] | None = None
    if isinstance(attempts, list) and attempts:
        if isinstance(attempts[-1], Mapping):
            last_attempt = attempts[-1]
            if not rid:
                for p_key in ("log", "prompt", "defect_reask_prompt"):
                    p_val = str(last_attempt.get(p_key) or "")
                    m_run = re.search(r"(run-\d{8}T\d{6}Z-\d+)", p_val)
                    if m_run:
                        rid = m_run.group(1)
                        break

    if rid and isinstance(pos, int):
        rel_outcome_path = f".aw/records/runs/{rid}/outcomes/{pos:02d}-{id6}.json"
    elif isinstance(pos, int):
        rel_outcome_path = f"outcomes/{pos:02d}-{id6}.json"
    else:
        rel_outcome_path = f"outcomes/{id6}.json"

    preserved_branch = str(
        item.get("preserved_branch")
        or (last_attempt.get("worktree_branch") if last_attempt else "")
        or ""
    ).strip()
    lane_hint = (
        f" (work preserved on branch {preserved_branch})" if preserved_branch else ""
    )

    if outcome is None:
        return (
            "outcome-missing",
            (
                f"turn exited 0 without writing a readable outcome file at {rel_outcome_path}; "
                f"verification could not run{lane_hint}"
            ),
            (
                f"inspect the session log and preserved lane for {id6}, write {rel_outcome_path} "
                f"with a valid 'disposition', or re-run {id6}"
            ),
        )

    raw_disp = outcome.get("disposition")
    if raw_disp is None or str(raw_disp).strip() == "":
        wrong_status = outcome.get("status")
        if wrong_status is not None and str(wrong_status).strip() != "":
            status_note = f" (wrote 'status': {wrong_status!r} instead)"
        else:
            status_note = ""
        return (
            "outcome-missing-disposition",
            (
                f"outcome file {rel_outcome_path} omitted required field 'disposition'"
                f"{status_note}; verification could not run{lane_hint}"
            ),
            (
                f"set a valid 'disposition' in {rel_outcome_path} and integrate or re-run {id6}"
            ),
        )

    disp_str = str(raw_disp).strip()
    if disp_str.lower() in ("fail-verify", "partial"):
        parts: list[str] = []
        inc = outcome.get("incomplete_requirements")
        if isinstance(inc, list) and inc:
            parts.append("incomplete: " + ", ".join(str(x) for x in inc[:4]))
        def_q = outcome.get("deferred_question_ids")
        if isinstance(def_q, list) and def_q:
            parts.append("deferred: " + ", ".join(str(x) for x in def_q[:4]))
        summary = " ".join(str(outcome.get("summary") or "").split())
        if summary:
            parts.append(_one_line(summary, 160))
        detail = "; ".join(parts) if parts else "no summary recorded"
        next_act = " ".join(str(outcome.get("recommended_next_action") or "").split())
        remedy = (
            next_act
            if next_act
            else f"inspect {rel_outcome_path}, complete remaining requirements for {id6}, and re-run"
        )
        return (
            "agent-reported-partial",
            f"agent reported disposition {disp_str!r} in {rel_outcome_path} ({detail}){lane_hint}",
            remedy,
        )

    return (
        "outcome-invalid-disposition",
        (
            f"outcome file {rel_outcome_path} recorded unrecognized disposition {disp_str!r}; "
            f"verification could not run{lane_hint}"
        ),
        f"set a valid 'disposition' in {rel_outcome_path} and integrate or re-run {id6}",
    )


def refusal_of_item(item: dict[str, Any]) -> Refusal | None:
    """The refusal recorded on one queue item, or ``None``.

    THE ONE READER every surface goes through, so no surface can look under a different key than the
    producers write (F-4's defect class). Consume this instead of indexing ``item[REFUSAL_KEY]``.

    THE LEGACY `finalize_refusal` FALLBACK (finalback `77tin-nad45` E-01) is a THIRD instance of the same
    defect class as ``_interrupt_reason_of``, and it is read here rather than "fixed" at the producer
    for a reason no producer change can address: the run directories ALREADY ON DISK. Both refusal arms
    now record a proper :class:`Refusal`, but every run frozen before that - including
    `run-20260908T213552Z-3724920`, the measured incident this fallback exists to render honestly -
    carries ONLY the flat ``finalize_refusal`` string. Without this arm those runs would keep reporting
    `COMPLETED` over a refused finalize forever, since the record they are judged by does not exist in
    them. Ordered SECOND so a real record always wins and this never overrides a producer.
    """
    if not isinstance(item, dict):
        return None
    recorded = Refusal.from_obj(item.get(REFUSAL_KEY))
    if recorded is not None:
        return recorded
    legacy = item.get("finalize_refusal")
    if isinstance(legacy, str) and legacy.strip():
        return Refusal(
            code="finalize-refused",
            # FLATTENED TO ONE LINE, because the gate's raw message is MULTI-LINE (a summary plus one
            # indented line per finding) and the diagnostics block renders a reason inside a single
            # `  • <id6>: <status> (<reason>)` line. Interpolating the raw text there pushes the
            # remedy off its own line and breaks the block's alignment, which is the one thing that
            # block exists to keep readable. The full untruncated message stays in durable state
            # (`item["finalize_refusal"]`) and in the stderr line the refusal arm prints.
            reason=(
                "the finalize gate refused and the plan was left unmoved: "
                + " ".join(legacy.split())
            ),
            remedy=(
                "complete the plan's `E-*`/`V-*` bookkeeping (tick each performed item and paste the "
                "real observed evidence), confirm with `aw ipd lint <id6> --phase pre-transition`, "
                "then finalize. This run predates the structured refusal record, so its reason is the "
                "gate's raw message; the work itself is preserved on the item's lane"
            ),
        )
    if str(item.get("status") or "").strip() == "fail-verify" and (
        item.get("last_outcome") is not None or item.get("attempts")
    ):
        fv_code, fv_reason, fv_remedy = explain_fail_verify_outcome(item)
        return Refusal(
            code=fv_code,
            reason=_redact_absolute_paths(fv_reason),
            remedy=_redact_absolute_paths(fv_remedy),
        )
    return None


def integration_was_refused(item: dict[str, Any]) -> bool:
    """Did this item's OWN RECORD say integration was REFUSED? (98xit-miy78 E-01)

    THE MISSING QUESTION, and the reason a fully stranded run printed green `COMPLETED` at `100%`.
    MEASURED on `run-20260908T140845Z-2489897`: its single item's `status` was `substantially-complete`
    (inside the outcome's success tuple) while its `integration_signal` was `suite-failed` and its work
    sat on `aw/lane/03ie04_attempt2`. The outcome asked only about STATUS, so a stranded run and a
    landed one were indistinguishable to it.

    ABSENT IS NOT REFUSING, and this is the most likely false positive so it is the first rule: an item
    that was never ELIGIBLE for integration carries NO `integration_signal` key at all (a review-only
    run, a queued item, an interrupted turn that never reached the gate). Presence is therefore tested,
    never truthiness alone; reading absence as a refusal would report every review run as stranded.

    EARNED IS A CLOSED SET OF TWO AND EVERYTHING ELSE IS A REFUSAL, deliberately (see
    `INTEGRATION_EARNED_SIGNALS`): an unknown future signal must fail SAFE, which here means reading as
    a refusal rather than as success.

    A RELEASED REFUSAL IS NOT A REFUSAL. `gatewire-01` added a rung the original defect predates: when
    the agent adjudicates a suite failure and its answer RELEASES the gate, the run integrates and the
    item is `executed`, yet `integration_signal` KEEPS its refusing value (`suite-failed`) because it
    records what the SUITE said, and only `integration_released_by_answer` records that the refusal was
    overridden. Ignoring that would report a landed run as stranded, so the release is honored here.
    """
    if not isinstance(item, dict):
        return False
    if "integration_signal" not in item:
        return False
    signal = item.get("integration_signal")
    if not signal:
        # An explicit empty/None value carries no verdict either way; treat it as absent rather than
        # inventing a refusal the record does not state.
        return False
    if str(signal) in INTEGRATION_EARNED_SIGNALS:
        return False
    if item.get("integration_released_by_answer"):
        return False
    return True


def review_integration_was_refused(item: dict[str, Any]) -> bool:
    """Did a REVIEW item's integration fail to land? (`47juw-piy62` E-08)

    THE MISSING QUESTION FOR THE REVIEW PATH, and the reason a stranded review was invisible.
    `integration_was_refused` above asks about `integration_signal`, which only the EXECUTE path writes
    (it records what earned integration, and a review earns nothing because it validates nothing). So a
    run whose review was refused carried NO refusing signal, its status sat in the success tuple, and
    the summary printed `COMPLETED` with no blocked items. MEASURED on
    `run-20260917T193010Z-1207513`: a $13.27 / 32m46s review of plan `89tiv-pec73` reported
    `Outcome: COMPLETED` / `1 reviewed` while its work sat unmerged on the sweep lane until a human
    noticed. An unmerged review is also invisible to `aw att`, so nothing anywhere said the work had not
    landed.

    ASKS THE FIELD THE REVIEW PATH ACTUALLY WRITES, which is `review_integrated` (a bool written by
    `runner_shared.execute_item_core` on every review turn that reached the merge). ABSENT IS NOT
    REFUSING, exactly as in `integration_was_refused`: an execute item, a queued item, or a review whose
    turn never reached the merge carries no such key, and reading absence as a refusal would report every
    execute run as stranded. This is the F-4 discipline restated - the renderer reads the name the
    producer writes, and `test_refusal_surfacing.py`'s field-mismatch guard is what keeps that true.
    """
    if not isinstance(item, dict):
        return False
    if "review_integrated" not in item:
        return False
    return item.get("review_integrated") is False


def work_did_not_land(item: dict[str, Any] | Mapping[str, Any]) -> bool:
    """Did this item's own record say its work failed to land? (89riy-cum27 E-02)

    ONE EXPORTED QUESTION FOR BOTH STRANDED SHAPES. Composes :func:`integration_was_refused`
    (the EXECUTE path, keyed on `integration_signal`) and :func:`review_integration_was_refused`
    (the REVIEW path, keyed on `review_integrated`).

    This is the one question the exit code and the headline must both ask so the two cannot drift:
    an item whose work did not land in the project repository is stranded regardless of whether
    its turn was an execute or a review action.
    """
    if isinstance(item, Mapping) and not isinstance(item, dict):
        item = dict(item)
    return bool(integration_was_refused(item) or review_integration_was_refused(item))


def review_integration_refusal_detail(item: dict[str, Any]) -> str | None:
    """Why a review's integration was refused, path-redacted, or None.

    Read from `review_integration_refusal` (the item field the review path writes) and redacted through
    the same `_redact_absolute_paths` the execute detail uses, for the same reason: the run summary is
    the most-copied output in the product and `AGENTS.md`'s leak rule forbids machine-identifying strings
    in it.
    """
    if not isinstance(item, dict):
        return None
    detail = item.get("review_integration_refusal")
    if not detail:
        return None
    return _redact_absolute_paths(str(detail))


def integration_refusal_detail(item: dict[str, Any]) -> str | None:
    """The human-readable reason integration was refused, made REPOSITORY-RELATIVE, or None.

    READ FROM THE ATTEMPT, NOT THE ITEM, because that is where both drivers write it
    (`attempt["integration_detail"]`); the item carries only `integration_signal`. Measured on
    `run-20260908T140845Z-2489897`, whose item has 21 keys and no `integration_detail` among them. An
    item with no attempts, or a record frozen by an older driver, simply has no detail and that is
    tolerated rather than raised.

    **THE ABSOLUTE PATH IS STRIPPED HERE, AND THAT IS THE POINT.** The recorded text embeds the
    repository's absolute path: `...suite FAILED with exit 1 in /home/<user>/VC/agent-workflows (no
    summary line parsed)`. The end-of-run summary is the most-copied output in the product (an operator
    pastes it into an issue, a chat, or a plan's `Observed evidence`), and `AGENTS.md`'s leak rule
    forbids machine-identifying strings in a public artifact, so every absolute path in the text is
    replaced with a repository-relative marker rather than printed. `preserved_worktree` is NOT read at
    all here: it is an absolute home path in most records and has no safe rendering in this context.
    """
    if not isinstance(item, dict):
        return None
    attempts = item.get("attempts")
    detail: str | None = None
    if isinstance(attempts, list):
        for attempt in reversed(attempts):
            if isinstance(attempt, dict) and attempt.get("integration_detail"):
                detail = str(attempt["integration_detail"])
                break
    if not detail:
        return None
    return _redact_absolute_paths(detail)


#: An absolute POSIX path embedded in recorded prose.
#:
#: Requires at least one interior '/' separator (`(?:[\w.\-+@]+/)+` rather than `*`) so single-segment
#: root-relative tokens such as slash commands (`/spec-review`, `/plan-review`, `/exec-set`, `/whatnext`)
#: are NOT matched or mangled into `<path>` (IPD 63qew-jay86, F-05/F-06).
#:
#: DELIBERATE LOSSES (F-06b): Four single-segment system roots (`/home`, `/tmp`, `/root`, `/var`) stop being
#: redacted to `<path>` under this pattern. This trade is intentional: a bare root names no user, machine,
#: or repository and carries no leak hazard under AGENTS.md, while destroying an operator-facing slash command
#: in a refusal remedy breaks actionable remedies. Multi-segment paths such as `/home/<user>/VC/proj` or
#: `/Users/<user>/proj` are still caught.
#:
#: The leading `(?<![\w/~])` lookbehind is load-bearing (F-06c): it prevents matching URLs (`https://...`),
#: git refs (`main..aw/lane/x`), dates (`2026/09/30`), repo-relative paths (`.aw/...`), portable home-relative
#: paths (`~/...`, preserving them instead of mangling them into `~<path>`), test node ids,
#: flags (`--dist=worksteal`), or prose slashes (`and/or`, `50/50`). It must not be dropped.
_ABSOLUTE_PATH_IN_TEXT = re.compile(
    r"(?:(?<![\w/\\])[A-Za-z]:[/\\]+(?:[\w.\-+@~]+[/\\]+)+[\w.\-+@~]+|(?<![\w/~])/(?:[\w.\-+@~]+/)+[\w.\-+@~]+)"
)


def _redact_absolute_paths(text: str) -> str:
    """Replace every absolute path in ``text`` with a repository-relative or elided form.

    A path that lies under a recognizable repository root is rendered as its tail (`.aw/worktrees/x`),
    which keeps the useful part; anything else becomes `<path>` rather than being truncated into a
    wrong-looking short path. Applied to DRIVER-AUTHORED prose only, never to a git ref: a branch name
    such as `aw/lane/03ie04_attempt2` is relative and is safe to print verbatim.
    """

    def _replace(match: re.Match[str]) -> str:
        raw = match.group(0)
        parts = [
            p
            for p in re.split(r"[/\\]+", raw.strip("/\\"))
            if p and not re.fullmatch(r"[A-Za-z]:", p)
        ]
        for marker in (".aw", "agent_workflows", "tests"):
            if marker in parts:
                return "/".join(parts[parts.index(marker) :])
        return "<path>"

    return _ABSOLUTE_PATH_IN_TEXT.sub(_replace, text)


def format_stranded_work_section(
    queue: list[dict[str, Any]],
    *,
    bold: str = "",
    red: str = "",
    reset: str = "",
) -> list[str]:
    """The RECOVERY ROUTE for every item whose work never landed, or ``[]`` (98xit-miy78 E-03).

    WHY AN OPERATOR NEEDS THIS AND NOT ONLY THE HEADLINE: an alarm a reader cannot ACT on trains them
    to ignore it. `STRANDED` says work is missing; this says WHERE it is and WHAT TO DO with it. The
    single most destructive wrong move after a refused integration is to assume the lane is gone and
    re-run the item from scratch, which is exactly what happened to `79boq-raf31` (paid for twice, $16.59
    then $32.83), so the branch is named and deleting it is called out as irreversible.

    A SECTION RATHER THAN TABLE COLUMNS, following the `Diagnostics / Blocked Items` block: the table's
    column contract is pinned by tests and read by operators, and this repository has twice recorded
    that new facts go in sections so that contract stays stable.

    **`preserved_worktree` IS NOT PRINTED AND THE REASON TEXT IS REDACTED.** Measured on
    `run-20260908T140845Z-2489897`: that field is an absolute path under the maintainer's home, and
    `integration_detail` embeds the repository's absolute path too. This is the most-copied output in
    the product, so only the BRANCH (a git ref, relative by construction) and a path-redacted reason
    reach it. `aw sanitize --agent` over a captured render is the standing evidence for that claim.

    A SEPARATE FUNCTION, DELIBERATELY, and the reason is a guard rather than taste: `test_refusal_
    surfacing.py` AST-scans everything after the renderer's `# Failure / Dependency block diagnostics`
    marker and requires every item field read there to be written by `oc_runipd`, `agy_runipd` or
    `runner_shared`. `preserved_branch` is written by `lane_containment.record_preserved_lane_state`,
    which that guard does not scan, so siting this block inline would have failed it for a field that
    IS faithfully produced. The guard is right to be narrow, so the new reader lives outside its window
    and proves its own provenance in `test_run_summary_table.py` instead.
    """
    out: list[str] = []
    for item in queue or ():
        # `47juw-piy62` E-08: A STRANDED REVIEW IS REPORTED HERE TOO, and it needs its own question because
        # the execute question cannot see it (see `review_integration_was_refused` for the measurement).
        # Asked FIRST and with `continue`, so an item can never produce two rows: the two predicates read
        # different fields written by different paths, and an item that somehow carried both would
        # otherwise be listed twice with contradictory advice.
        if review_integration_was_refused(item):
            id6 = item.get("id6") or "(unknown)"
            branch = _review_lane_branch(item)
            where = (
                f"branch {branch}" if branch else "its review lane (no branch recorded)"
            )
            out.append(f"  • {id6}: REVIEW NOT INTEGRATED; its work is on {where}")
            detail = review_integration_refusal_detail(item)
            if detail:
                out.append(f"    → why: {detail}")
            ladder = item.get("integration_ladder") or {}
            if ladder.get("deferred"):
                # The ladder OWNS it, so the operator must not act: saying "merge it by hand" here would
                # invite a human into a race with the run's own next re-attempt.
                out.append(
                    "    → next: NOTHING from you - the run's deferral ladder re-attempts this "
                    "integration itself through the full merge-and-revalidate gate"
                )
            elif branch:
                out.append(
                    f"    → next: the review's work is PRESERVED on {branch} and was never merged. "
                    f"Inspect it with `git log HEAD..{branch}`, then recover it with "
                    f"`aw <host> integrate {id6}` (it needs a CLEAN base). Do NOT delete the branch: "
                    f"that is the one irreversible move here"
                )
            else:
                out.append(
                    "    → next: the review's work was never merged and no branch was recorded; find "
                    "the lane with `aw attention` (or `git worktree list`) before acting"
                )
            continue
        if not integration_was_refused(item):
            continue
        id6 = item.get("id6") or "(unknown)"
        signal = str(item.get("integration_signal") or "unrecorded")
        branch = item.get("preserved_branch")
        where = f"branch {branch}" if branch else "its lane (no branch recorded)"
        out.append(f"  • {id6}: NOT INTEGRATED ({signal}); work is on {where}")
        detail = integration_refusal_detail(item)
        if detail:
            out.append(f"    → why: {detail}")
        if branch:
            out.append(
                f"    → next: the work is PRESERVED on {branch} and was never merged. "
                f"Inspect it with `git log HEAD..{branch}`, then merge it or re-run the item. "
                f"Do NOT delete the branch: that is the one irreversible move here"
            )
        else:
            out.append(
                "    → next: the work was never merged and no branch was recorded; find the lane "
                "with `aw attention` (or `git worktree list`) before re-running the item"
            )
    if not out:
        return []
    return ["", f"{bold}{red}STRANDED WORK - NOT IN YOUR PROJECT:{reset}"] + out


def format_generated_next_actions_summary_block(
    queue: list[dict[str, Any]],
    *,
    host_command: str = "oc",
    bold: str = "",
    reset: str = "",
) -> list[str]:
    """The generated next actions block for the run summary table (E-06).

    Skips non-mapping queue entries, since an unreadable entry cannot carry generated next actions.
    """
    actions: list[tuple[str, dict[str, Any]]] = []
    for item in queue or ():
        if not isinstance(item, Mapping):
            continue
        for act in item.get("generated_next_actions") or []:
            actions.append((str(item.get("id6") or ""), act))
    if not actions:
        return []
    lines = [
        "",
        f"{bold}Generated next actions (not run in this run):{reset}",
    ]
    cmd_prefix = (
        host_command if host_command.startswith("aw ") else f"aw {host_command} run"
    )
    for src_id6, act in actions:
        p_id6 = act.get("id6", "")
        lines.append(
            f"  • {p_id6} (from {src_id6}): review with `{cmd_prefix} {p_id6}`"
        )
    return lines


def format_stale_orchestrator_coverage_block(
    state: Mapping[str, Any],
    *,
    bold: str = "",
    yellow: str = "",
    reset: str = "",
) -> list[str]:
    """Render the deduplicated post-sweep stale orchestrator coverage next-step block.

    Reads ``state["post_sweep_stale_orchestrators"]``, deduplicates entries by ``id6``
    preserving first-seen order, redacts absolute paths in ``reason``, and returns ``[]``
    when empty so unaffected run summaries remain byte-identical.
    """
    raw_entries = state.get("post_sweep_stale_orchestrators") or []
    if not isinstance(raw_entries, Sequence) or isinstance(raw_entries, (str, bytes)):
        return []
    unique_entries: list[tuple[str, str, str, str]] = []
    seen_ids: set[str] = set()
    for entry in raw_entries:
        if not isinstance(entry, Mapping):
            continue
        id6 = str(entry.get("id6") or "").strip()
        if not id6 or id6 in seen_ids:
            continue
        seen_ids.add(id6)
        setid = str(entry.get("setid") or "").strip()
        raw_reason = str(entry.get("reason") or "coverage record is stale")
        reason = (
            _redact_absolute_paths(" ".join(raw_reason.split())).strip()
            or "coverage record is stale"
        )
        raw_cmd = str(entry.get("command") or f"aw ipd coverage {id6}")
        cmd = (
            _redact_absolute_paths(" ".join(raw_cmd.split())).strip()
            or f"aw ipd coverage {id6}"
        )
        unique_entries.append((id6, setid, reason, cmd))

    if not unique_entries:
        return []

    lines: list[str] = [
        "",
        f"{bold}Post-sweep orchestrator coverage refresh required:{reset}",
    ]
    for id6, setid, reason, cmd in unique_entries:
        if setid:
            lines.append(f"  • {id6} (set {setid}): {reason} -> {cmd}")
        else:
            lines.append(f"  • {id6}: {reason} -> {cmd}")

    unique_ids = [id6 for id6, _setid, _reason, _cmd in unique_entries]
    if len(unique_ids) == 1:
        lines.append(f"  Next: {yellow}aw ipd coverage {unique_ids[0]}{reset}")
    else:
        lines.append(f"  Next: {yellow}aw ipd coverage {' '.join(unique_ids)}{reset}")
    return lines


def _review_lane_branch(item: dict[str, Any]) -> str | None:
    """The review sweep lane's BRANCH for this item, from the attempt that ran the merge.

    A BRANCH ONLY, never `preserved_worktree`: a git ref is relative by construction and safe to print,
    while the worktree is an absolute path under the maintainer's home and has no safe rendering in the
    product's most-copied output (the same rule `format_stranded_work_section`'s docstring states).

    READ FROM THE ATTEMPT, because the sweep lane belongs to no ITEM (it is recorded at run level), so an
    item carries the branch only through the attempt that used it (`worktree_branch`, written immediately
    after the sweep lane is acquired). `preserved_branch` is consulted as a fallback for a record shaped
    by an older driver, and the newest attempt wins so a retried item names the lane it used THIS time.
    """
    if not isinstance(item, dict):
        return None
    attempts = item.get("attempts")
    if isinstance(attempts, list):
        for attempt in reversed(attempts):
            if isinstance(attempt, dict) and attempt.get("worktree_branch"):
                return str(attempt["worktree_branch"])
    branch = item.get("preserved_branch")
    return str(branch) if branch else None


def record_refusal(
    item: dict[str, Any],
    code: str,
    reason: str,
    remedy: str,
) -> Refusal:
    """Attach a refusal to a queue item and return it.

    THE ONE WRITER, paired with :func:`refusal_of_item`. Both hosts call this rather than assigning
    the key themselves, so the reader and the writer cannot drift apart the way F-4 measured.

    PATH REDACTION AT THE WRITER (IPD 63qew-jay86): `reason` and `remedy` are redacted through
    :func:`_redact_absolute_paths` before constructing the :class:`Refusal`. Precedent: the two sibling
    readers (:func:`integration_refusal_detail` and :func:`review_integration_refusal_detail`) already
    redact for this exact surface because the run summary is the most-copied output in the product.
    Performing redaction here ensures all producer call sites and future refusal codes inherit leak
    protection uniformly. `code` is deliberately not redacted because it is a machine token.
    """
    redacted_reason = _redact_absolute_paths(reason)
    redacted_remedy = _redact_absolute_paths(remedy)
    refusal = Refusal(code=code, reason=redacted_reason, remedy=redacted_remedy)
    item[REFUSAL_KEY] = refusal.to_dict()
    return refusal


def record_integration_refusal(
    item: dict[str, Any],
    code: str,
    reason: str,
    branch: str | None = None,
) -> Refusal:
    """Record the refusal for a lane that finalized but could NOT be integrated into main.

    THE REMEDY WORDING LIVES HERE, IN THE ONE MODULE BOTH HOSTS IMPORT, for the reason this module's
    docstring already gives about `Heartbeat`: a message duplicated per host drifts, and this one is
    the message a human reads at 3am about work that cost real money and is still recoverable. It
    names the branch explicitly, because the single most destructive wrong move after this refusal is
    to assume the lane is gone and re-run the item from scratch.
    """
    if branch:
        remedy = (
            f"the verified work is PRESERVED on branch {branch} and main is untouched; "
            f"inspect it with `git log main..{branch}`, resolve the blocking condition named above, "
            f"then re-integrate with `aw runs` / a resume rather than re-running the item from scratch. "
            f"Do NOT delete the branch or discard the lane: that is the one irreversible move here"
        )
    else:
        remedy = (
            "main is untouched and the lane was preserved; resolve the blocking condition named "
            "above, then re-integrate rather than re-running the item from scratch. Do NOT discard "
            "the lane: that is the one irreversible move here"
        )
    return record_refusal(item, code=code, reason=reason, remedy=remedy)


def _outcome_explanation(outcome: str, completed: int, total: int) -> str:
    """One plain sentence saying why the run stopped, for the summary banner ("" when unknown)."""
    if outcome == "COMPLETED":
        return f"the queue is finished: all {total} item(s) ran and their results were merged to main."
    if outcome == STRANDED_OUTCOME:
        return "some finished work was not merged to main; the recovery section below names it."
    if outcome == "FAILED":
        return "one or more items failed; see Diagnostics below for which and why."
    if outcome == "BLOCKED":
        return "one or more items could not start because a prerequisite or gate was not met; see Diagnostics below."
    if outcome == "INTERRUPTED":
        return "the run was stopped early (signal or stop request); resume it with the command below."
    if outcome == "PARTIAL":
        return f"the run ended before its queue finished ({completed} of {total} item(s) ran)."
    if outcome == NO_WORK_OUTCOME:
        return "nothing was dispatched; see the remedy below."
    return ""


def is_review_completed_queued_execute(item: Mapping[str, Any]) -> bool:
    """Return True when a queued item already completed a --full-auto review phase.

    Reads only fields already written by execute_item_core (`status`, `action`,
    `auto_approved`, and `attempts`) so historical and newly written `state.json`
    records render identically without adding a new queue-item field.
    """
    if not isinstance(item, Mapping):
        return False
    if item.get("status") != "queued":
        return False
    action = item.get("action")
    if not isinstance(action, str) or not action.strip() or action == "review":
        return False
    if not item.get("auto_approved"):
        return False
    attempts = item.get("attempts")
    if (
        not isinstance(attempts, Sequence)
        or isinstance(attempts, (str, bytes))
        or not attempts
    ):
        return False
    last_attempt = attempts[-1]
    if not isinstance(last_attempt, Mapping):
        return False
    return last_attempt.get("action") == "review" and last_attempt.get(
        "disposition"
    ) in ("reviewed", "approved")


def render_run_summary_table(
    state: dict[str, Any],
    run_dir: Path | str | None = None,
    tracker: StreamTracker | None = None,
    pal: Palette | None = None,
    exit_reason: str | None = None,
    driver_label: str = "opencode",
    use_unicode: bool = True,
    *,
    include_skipped: bool = False,
) -> str:
    """Render a visually compelling box-art summary table aggregating runner metrics at exit.

    Includes run duration, spend, token breakdown (total, input, output, cache), progress bar,
    per-item status, duration, cost, tokens, verify outcome, and diagnostic notes for failures.

    ROW ORDER IS EXECUTION ORDER (runorder 88ruy-joy12 E-05). This table used to iterate `state["queue"]`
    in STORED order and print `position` under a `#` header, so `--prepare-only` previewed the frozen
    IDENTITY sequence while the run dispatched in a different one; a careful operator preflighting the
    measured bug would have been shown `01 38huh-fuv41, 02 32dap-xoq69` and still watched `32dap-xoq69` go first. The
    fix belongs HERE rather than in one driver's `print_status`, because both hosts call this one
    renderer, so a per-driver fix could drift. Both sequences are now shown and LABELLED: `Run` is the
    order the run executes in, `Pos` is the frozen identity that outcome/prompt/session filenames key
    on. The execution order is read from the runner-recorded `state["run_order"]["executed"]`, which
    is deliberately how this stays a PURE renderer: it must not import a runner to reach
    `queue_sort_key`, and a run directory frozen before that key existed simply falls back to stored
    order rather than failing.
    """
    # VISIBLE-WIDTH RULE (IPD 14tun-vaz31, spec 40guz-bip54 Section 9.4 bullet 4):
    # Every cell and banner pad in this function is computed with `_T.visible_width`,
    # never `len()`, because `len()` counts zero-width code points (combining marks,
    # variation selectors, format controls) as terminal columns, misaligning the box.
    # Zero-width code points reach this table via two categories of reachable input:
    #   1. Lifecycle glyphs in table cells (e.g. U+26A0 U+FE0E '⚠︎', U+21A9 U+FE0E '↩︎')
    #   2. Free text in the banner (e.g. exit_reason embedding NFD filesystem paths like 'cafe\u0301')
    # Guarded by tests/test_run_summary_visible_width.py.
    # WHAT IS NOT FIXED: ambiguous-width characters are NOT handled (spec 40guz-bip54 Section 9.4);
    # the box-drawing characters (│, ─, ╭, etc.) and progress blocks are themselves East Asian
    # Width 'A' (Ambiguous), so ambiguous-width terminals scale the box regardless. This fix
    # closes the deterministic zero-width half only. See term.visible_width for rationale.
    if pal is None:
        pal = Palette(True)
    pal_term = pal.lifecycle_term()
    color = pal.enabled and pal_term.lifecycle_depth() != _T.DEPTH_NONE
    glyph_term = _T.Term(
        color=color, unicode=use_unicode, depth=pal_term.lifecycle_depth()
    )

    # Box-drawing primitives
    if use_unicode:
        tl, tm, tr = "╭", "┬", "╮"
        ml, mm, mr = "├", "┼", "┤"
        bl, bm, br = "╰", "┴", "╯"
        vl, hl = "│", "─"
    else:
        tl = tm = tr = ml = mm = mr = bl = bm = br = "+"
        vl, hl = "|", "-"

    queue = state.get("queue", [])
    # runorder (88ruy-joy12) E-05: list rows in the order the run EXECUTES in. `state["run_order"]` is the
    # runner's own recorded rationale, so no runner import is needed here; anything it does not name
    # keeps its stored relative position, which makes a legacy/partial record degrade instead of drop
    # rows. `queue` itself is NEVER mutated and no `position` is renumbered.
    _exec_order = ((state.get("run_order") or {}).get("executed")) or []
    if _exec_order:
        _rank = {str(id6): idx for idx, id6 in enumerate(_exec_order)}
        _fallback = len(_rank)
        queue = sorted(
            queue,
            key=lambda it: (
                _rank.get(str(it.get("id6")), _fallback)
                if isinstance(it, Mapping)
                else _fallback,
            ),
        )
    run_id = state.get("run_id", "run-unknown")
    created_ts = _parse_iso_timestamp(state.get("created_at"))
    updated_ts = _parse_iso_timestamp(state.get("updated_at"))
    now_ts = time.time()

    # Calculate run duration
    if created_ts:
        end_anchor = updated_ts or now_ts
        run_duration_sec = max(0.0, end_anchor - created_ts)
    else:
        run_duration_sec = 0.0

    # Aggregate item data
    items_data = []
    tot_item_dur = 0.0
    tot_item_cost = 0.0
    tot_item_tok = 0
    tot_item_in = 0
    tot_item_out = 0
    tot_item_cache = 0

    from agent_workflows.runner_shared import canonical_terminal_status

    status_counts: dict[str, int] = {}
    completed_count = 0
    skipped_executed_count = 0

    for idx, item in enumerate(queue):
        if not isinstance(item, Mapping):
            # 77gor-dap43 E-03 / PR-103: placeholder row for an unreadable queue entry.
            # pos is pre-formatted as string to bypass ':02d' format strings (F-20)
            # and position is the entry's frozen identity so we never fabricate a number.
            status_counts[MALFORMED_ENTRY_TOKEN] = (
                status_counts.get(MALFORMED_ENTRY_TOKEN, 0) + 1
            )
            items_data.append(
                {
                    "seq": f"{len(items_data) + 1:02d}",
                    "pos": UNREADABLE_MARKER,
                    "id6": UNREADABLE_MARKER,
                    "setid": UNREADABLE_MARKER,
                    "action": UNREADABLE_MARKER,
                    "status": MALFORMED_ENTRY_TOKEN,
                    "display_action": UNREADABLE_MARKER,
                    "display_status": MALFORMED_ENTRY_TOKEN,
                    "activity": None,
                    "verify": "-",
                    "dur_str": "-",
                    "cost_str": "-",
                    "tok_tot_str": "-",
                    "tok_in_str": "-",
                    "tok_out_str": "-",
                    "tok_cache_str": "-",
                    "has_run": False,
                }
            )
            continue

        if (
            not include_skipped
            and run_selection_policy.is_pre_executed_skip_item(item)
            and refusal_of_item(item) is None
            and not work_did_not_land(item)
        ):
            skipped_executed_count += 1
            continue

        # runorder (88ruy-joy12) E-05: `seq` is this row's place in the displayed execution sequence,
        # `pos` is the item's FROZEN identity.
        seq = len(items_data) + 1
        pos = item.get("position", idx + 1)
        id6 = item.get("id6", "-")
        setid = item.get("setid", "-")
        action = item.get("action", "execute")
        status = item.get("status", "queued")
        completed_review_handoff = is_review_completed_queued_execute(item)
        display_action = f"review -> {action}" if completed_review_handoff else action
        item_refusal = refusal_of_item(item)
        is_attended_held = (
            status == "not-run"
            and item_refusal is not None
            and item_refusal.code == "attended-session-required"
        )
        is_attended_queued = bool(item.get("attended")) and status == "queued"
        if completed_review_handoff:
            display_status = "reviewed -> queued"
        elif is_attended_held:
            display_status = "needs-input (attended)"
        elif is_attended_queued:
            display_status = "attended"
        else:
            display_status = status
        style_status = (
            "needs_input" if (is_attended_held or is_attended_queued) else status
        )
        verify = item.get("verification_status") or "-"
        status_counts[display_status] = status_counts.get(display_status, 0) + 1

        # COUNTED ONLY IF THIS RUN COULD DISPATCH IT (`progdenom`). Both halves of the fraction must
        # exclude the same entries or the bar is wrong twice: a pre-executed Set member used to be
        # counted here (its status is not `queued`) AND in the total, so a run that had performed
        # nothing opened at `10/62` rather than `0/50`.
        if (
            canonical_terminal_status(status) not in ("queued", "not-run")
            or completed_review_handoff
        ) and item_is_dispatchable_work(item):
            completed_count += 1

        # Calculate item duration, cost, tokens
        item_dur = 0.0
        item_cost = 0.0
        has_cost = False
        item_tok = 0
        item_in = 0
        item_out = 0
        item_cache = 0
        has_run = False

        attempts = item.get("attempts", [])
        for att in attempts:
            has_run = True
            att_s = _parse_iso_timestamp(att.get("started_at"))
            att_e = _parse_iso_timestamp(
                att.get("ended_at") or att.get("interrupted_at")
            )
            if att_s:
                dur = max(0.0, (att_e or now_ts) - att_s)
                item_dur += dur

            c = att.get("cost")
            if c is not None:
                item_cost += float(c)
                has_cost = True
            vc = att.get("verification_cost")
            if vc is not None:
                item_cost += float(vc)
                has_cost = True

            toks = att.get("tokens") or {}
            if toks:
                a_in = toks.get("input", 0)
                a_out = toks.get("output", 0)
                a_cache = toks.get("cache", 0)
                item_tok += max(toks.get("total", 0), a_in + a_out + a_cache)
                item_in += a_in
                item_out += a_out
                item_cache += a_cache

            v_toks = att.get("verification_tokens") or {}
            if v_toks:
                v_in = v_toks.get("input", 0)
                v_out = v_toks.get("output", 0)
                v_cache = v_toks.get("cache", 0)
                item_tok += max(v_toks.get("total", 0), v_in + v_out + v_cache)
                item_in += v_in
                item_out += v_out
                item_cache += v_cache

        tot_item_dur += item_dur
        tot_item_cost += item_cost
        tot_item_tok += item_tok
        tot_item_in += item_in
        tot_item_out += item_out
        tot_item_cache += item_cache

        dur_str = format_duration(item_dur) if has_run else "-"
        cost_str = f"${item_cost:.2f}" if (has_run and has_cost) else "-"
        tok_tot_str = (
            format_compact_tokens(item_tok) if (has_run and item_tok > 0) else "-"
        )
        tok_in_str = (
            format_compact_tokens(item_in) if (has_run and item_in > 0) else "-"
        )
        tok_out_str = (
            format_compact_tokens(item_out) if (has_run and item_out > 0) else "-"
        )
        tok_cache_str = (
            format_compact_tokens(item_cache) if (has_run and item_cache > 0) else "-"
        )

        items_data.append(
            {
                "seq": f"{seq:02d}",
                "pos": f"{pos:02d}",
                "id6": id6,
                "setid": setid,
                "action": action,
                "status": status,
                "style_status": style_status,
                "display_action": display_action,
                "display_status": display_status,
                # lifeglyph (`34yut-qek52`) E-03: the Section 7.1 activity this entry can actually
                # SIGNAL, derived from the field that carries it rather than from `action` alone.
                # `None` when nothing is in flight, which is the honest answer for a settled row.
                "activity": activity_for_item(item),
                "verify": verify,
                "dur_str": dur_str,
                "cost_str": cost_str,
                "tok_tot_str": tok_tot_str,
                "tok_in_str": tok_in_str,
                "tok_out_str": tok_out_str,
                "tok_cache_str": tok_cache_str,
                "has_run": has_run,
            }
        )

    # Tracker overrides if tracker observed more
    if tracker:
        tot_cost = max(tot_item_cost, tracker.cost)
        tot_in = max(tot_item_in, tracker.input_tokens)
        tot_out = max(tot_item_out, tracker.output_tokens)
        tot_cache = max(tot_item_cache, tracker.cache_tokens)
        tot_tokens = max(
            tot_item_tok,
            tracker.input_tokens + tracker.output_tokens + tracker.cache_tokens,
        )
    else:
        tot_cost = tot_item_cost
        tot_in = tot_item_in
        tot_out = tot_item_out
        tot_cache = tot_item_cache
        tot_tokens = tot_item_tok

    # THE DENOMINATOR IS DISPATCHABLE WORK, NOT QUEUE LENGTH (`progdenom`). `len(queue)` counts Set
    # members that arrived already `executed` and entries frozen `reviewed` awaiting approval, neither
    # of which this run can dispatch, so it promised turns that could not happen. See
    # `item_is_dispatchable_work` for the measurement.
    #
    # DISPLAY VS OUTCOME GUARD SEPARATION (IPD 29yib-yug98 E-02):
    # display_total feeds the rendered fraction (the progress bar and the totals row),
    # falling back to len(queue) when dispatchable work is 0.
    # total_items retains dispatchable_work_total(queue) (> 0 for non-empty queues)
    # to feed the outcome-word chain's 'and total_items > 0' guards. Feeding those
    # guards a true 0 was PROTOTYPED and relabels both COMPLETED and NO WORK PERFORMED
    # to QUEUED (F-04), which is why the guard and the display are separate reads.
    total_items = dispatchable_work_total(queue)
    display_total = progress_display_total(queue)
    prog_bar = format_progress_bar(
        completed_count, display_total, width=10, use_unicode=use_unicode
    )

    # Status summary line
    status_parts = []
    for st, cnt in sorted(status_counts.items(), key=lambda x: (-x[1], x[0])):
        status_parts.append(f"{cnt} {st}")
    if skipped_executed_count > 0:
        if status_parts:
            status_summary_str = (
                f"{', '.join(status_parts)}; "
                f"{skipped_executed_count} already executed skipped"
            )
        else:
            status_summary_str = f"{skipped_executed_count} already executed (skipped)"
    else:
        status_summary_str = ", ".join(status_parts) if status_parts else "0 items"

    # Outcome label
    if exit_reason:
        outcome_str = exit_reason
    elif any(
        isinstance(it, Mapping)
        and outcome_class_of_item(it) == OUTCOME_CLASS_INTERRUPTED
        for it in queue
    ):
        outcome_str = "INTERRUPTED"
    elif any(
        isinstance(it, Mapping) and outcome_class_of_item(it) == OUTCOME_CLASS_FAILED
        for it in queue
    ):
        outcome_str = "FAILED"
    elif any(
        isinstance(it, Mapping) and outcome_class_of_item(it) == OUTCOME_CLASS_BLOCKED
        for it in queue
    ):
        outcome_str = "BLOCKED"
    elif (
        all(
            isinstance(it, Mapping)
            and outcome_class_of_item(it) == OUTCOME_CLASS_SUCCESS
            for it in queue
        )
        and total_items > 0
        # finalback (`77tin-nad45`) E-01: A RUN WITH A REFUSED TRANSITION IS NOT `COMPLETED`.
        #
        # MEASURED, `run-20260908T213552Z-3724920`: a single-item agy run whose `aw ipd finalize` was
        # refused with nine `IPD-S404` findings printed green `COMPLETED` at `100%` while its two
        # commits sat stranded on `aw/lane/83xuk-zow83`. Order 01 of a ten-plan Set had not landed.
        #
        # DISCRIMINATE ON THE RECORDED REFUSAL, NOT ON THE DISPOSITION, and do NOT "fix" this by
        # removing `substantially-complete` from the tuple above. That status legitimately describes an
        # item that finished WITHOUT a refused transition, and dropping it would recategorize runs this
        # has nothing to do with. The signal is the `Refusal` record itself.
        #
        # THE EXIT CODE IS NOT TOUCHED AND WAS NEVER WRONG: it comes from
        # `runner_stop.deliberate_stop_exit_code` via `item_reached_success`, whose execute-action bar
        # already excludes `substantially-complete`, so the measured run exited 1. Only this SUMMARY
        # lied, and changing the exit code here would be a real regression.
        and not any(refusal_of_item(it) is not None for it in queue)
        # 98xit-miy78 E-01: AND ASK WHETHER THE WORK ACTUALLY LANDED.
        #
        # MEASURED 2026-09-08 on `run-20260908T140845Z-2489897`: `Outcome: COMPLETED  Spend: $32.83`
        # and `Progress: 1/1 [##########] 100% (1 substantially-complete)` for a run that integrated
        # NOTHING; the work sat on `aw/lane/03ie04_attempt2` and the maintainer found it only by
        # auditing `git worktree list` by hand. Eleven lanes were stranded that way on one unrelated
        # red test, and plan `79boq-raf31` was paid for twice ($16.59, then $32.83).
        #
        # PLACED LAST IN THE SUCCESS BRANCH, WHICH IS LOAD-BEARING rather than stylistic. The `FAILED`
        # branch above already fires on an `integration-blocked` status, and such an item ALSO carries
        # a refusing `integration_signal`. Testing the signal BEFORE the status would RELABEL that
        # existing outcome to `STRANDED`, which is a regression dressed as the feature. Asking here
        # means only the case nothing else catches - a SUCCESS-TUPLE status with a refusing signal -
        # reaches the new word.
        #
        # THE VERDICT COMES FROM THE RUN'S OWN RECORD AND NOTHING ELSE, which is this whole plan's
        # reason for existing. The rejected design (`21xig-cog77`) derived it from a filesystem audit, and
        # its own review measured the consequence: re-rendering a run that had since been recovered by
        # hand reported `COMPLETED` again, so the summary silently REWROTE HISTORY. A run summary is a
        # statement about what THAT RUN DID, so it must be reproducible from `state.json` alone. Do NOT
        # "improve" this by consulting plan directories, `git`, or current statuses.
        and not any(work_did_not_land(it) for it in queue)
        # 80hip-cic19 (30suv-vaf93) E-02: a run that dispatched nothing and carries an operator remedy is
        # NO WORK PERFORMED, not COMPLETED. Placement last is load-bearing: the FAILED and BLOCKED
        # branches above already fire for refused or dependency-blocked items, and testing earlier
        # would relabel those existing outcomes (F-05, F-14).
        and not queue_performed_no_work(queue)
    ):
        outcome_str = "COMPLETED"
    elif (
        all(
            isinstance(it, Mapping)
            and outcome_class_of_item(it) == OUTCOME_CLASS_SUCCESS
            for it in queue
        )
        and total_items > 0
        and not any(refusal_of_item(it) is not None for it in queue)
        and not any(work_did_not_land(it) for it in queue)
        and queue_performed_no_work(queue)
    ):
        # 80hip-cic19 (30suv-vaf93) E-02: say NO WORK PERFORMED when nothing was dispatched and an operator
        # remedy exists, matching the closing disposition summary. Placed beside STRANDED so the two
        # honest-verdict words sit together.
        outcome_str = NO_WORK_OUTCOME
    elif any(work_did_not_land(it) for it in queue):
        # 98xit-miy78 E-02: a run holding unintegrated work is STRANDED, and a PARTIALLY stranded run is
        # still stranded (OQ-02, resolved). Precedence matches the `FAILED` branch's established shape
        # in this same function: one bad item colors the whole outcome, and the recovery section below
        # names exactly which items are affected so the body distinguishes "all of it" from "one of
        # four" while the headline stays honest.
        #
        # 38gic-pir37 E-03: work_did_not_land composes two predicates reading DIFFERENT fields written by
        # DIFFERENT paths (integration_signal by the execute path, review_integrated by the review path).
        # It is the SAME question runner_shared asks for the exit code, and the two surfaces call one
        # predicate precisely so they cannot drift.
        outcome_str = STRANDED_OUTCOME
    elif completed_count > 0:
        outcome_str = "PARTIAL"
    else:
        outcome_str = "QUEUED"

    # Colors
    c_bold = "\033[1m" if color else ""
    c_cyan = "\033[36m" if color else ""
    c_green = "\033[32m" if color else ""
    c_yellow = "\033[33m" if color else ""
    c_red = "\033[31m" if color else ""
    c_reset = "\033[0m" if color else ""

    # 98xit-miy78 E-02: THE STRANDED BRANCH IS EXPLICIT, AND DELIBERATELY FIRST AFTER `COMPLETED`.
    # 88kin-hum76 E-01: BLOCKED is styled through the shared lifecycle resolver (orange 208, depth-aware,
    # unbolded). Only QUEUED (and exit_reason passthrough strings matching no earlier branch) reaches
    # the c_cyan fallback.
    #
    # This selection is a set of SUBSTRING tests whose ELSE-BRANCH IS CYAN, not an obviously-wrong
    # color, so an unhandled outcome word looks deliberate while being wrong - exactly the miss class
    # this plan exists to remove. `STRANDED` contains no `FAIL`, no `INTERRUPT` and no `STOP`, so with
    # no branch of its own it would render CYAN. Relying on a substring coincidence (a word containing
    # `FAIL` is red for free) is how the NEXT word breaks, so the test is on the constant itself.
    outcome_color = (
        c_green
        if outcome_str == "COMPLETED"
        else (
            c_red
            if (outcome_str == STRANDED_OUTCOME or "RUNAWAY" in outcome_str)
            else (
                c_yellow
                if (
                    "INTERRUPT" in outcome_str
                    or "STOP" in outcome_str
                    or outcome_str == "PARTIAL"
                    or outcome_str == NO_WORK_OUTCOME
                )
                else (c_red if "FAIL" in outcome_str else c_cyan)
            )
        )
    )
    if outcome_str == "BLOCKED":
        blocked_resolved = _LS.Resolved(
            stage=_LS.BLOCKED,
            style=_LS.style_for(_LS.BLOCKED),
            family=_LS.FAMILY_RUNNER_ITEM,
        )
        outcome_display = pal.lifecycle(blocked_resolved, outcome_str, bold=False)
    else:
        outcome_display = f"{outcome_color}{outcome_str}{c_reset}"

    # runorder (88ruy-joy12) E-05: `Run` is the execution sequence, `Pos` the frozen identity. The old
    # single `#` column showed `position` and a reader inevitably read it as sequence.
    headers = [
        "Run",
        "Pos",
        "ID",
        "Set",
        "Action",
        "Status",
        "Verify",
        "Duration",
        "Spend",
        "Tok tot",
        "Tok in",
        "Tok out",
        "Tok cache",
    ]
    aligns = [
        "right",
        "right",
        "left",
        "left",
        "left",
        "left",
        "left",
        "right",
        "right",
        "right",
        "right",
        "right",
        "right",
    ]

    raw_rows = []
    styled_rows = []
    for it in items_data:
        st_val = it["status"]
        style_st_val = it.get("style_status", st_val)
        display_st_str = str(it.get("display_status", st_val))
        display_act_str = it.get("display_action", it["action"])
        # THE STATUS CELL RESOLVES THROUGH THE SHARED MODULE (E-03, spec Section 7.2), and it is
        # ACTION-AWARE for an in-flight row: a running `review` turn styles `reviewing` and a running
        # `execute` turn styles `executing`, while a SETTLED row keeps its native mapping so a stale
        # runtime field cannot paint a finished item as active (criterion A8).
        #
        # THE PRINTED WORD IS STILL THE ITEM'S OWN STATUS, unchanged, because Section 0 makes the
        # native word authoritative and this column's contract is the status. The activity changes the
        # GLYPH and COLOR only; the `Action` column beside it already names the action.
        st_resolved = resolve_item_lifecycle(
            style_st_val, action=it["action"], activity=it["activity"]
        )
        st_marker_raw = glyph_term.format_lifecycle_marker(
            st_resolved, width=2, style=False
        )
        raw_status = f"{st_marker_raw}{display_st_str}"
        st_marker_styled = glyph_term.format_lifecycle_marker(
            st_resolved, width=2, style=color
        )
        st_styled = (
            pal.lifecycle(st_resolved, display_st_str) if color else display_st_str
        )
        styled_status = f"{st_marker_styled}{st_styled}"
        v_val = it["verify"]
        if v_val == "pass":
            v_styled = f"{c_green}pass{c_reset}" if color else "pass"
        elif v_val == "fail":
            v_styled = f"{c_red}fail{c_reset}" if color else "fail"
        else:
            v_styled = v_val

        cost_val = it["cost_str"]
        cost_styled = (
            f"{c_green}{cost_val}{c_reset}" if (color and cost_val != "-") else cost_val
        )

        raw_row = [
            it["seq"],
            it["pos"],
            it["id6"],
            it["setid"],
            display_act_str,
            raw_status,
            v_val,
            it["dur_str"],
            cost_val,
            it["tok_tot_str"],
            it["tok_in_str"],
            it["tok_out_str"],
            it["tok_cache_str"],
        ]
        styled_row = [
            it["seq"],
            it["pos"],
            it["id6"],
            it["setid"],
            display_act_str,
            styled_status,
            v_styled,
            it["dur_str"],
            cost_styled,
            it["tok_tot_str"],
            it["tok_in_str"],
            it["tok_out_str"],
            it["tok_cache_str"],
        ]
        raw_rows.append(raw_row)
        styled_rows.append(styled_row)

    col_widths = [_T.visible_width(h) for h in headers]
    for row in raw_rows:
        for idx, cell in enumerate(row):
            col_widths[idx] = max(col_widths[idx], _T.visible_width(str(cell)))

    tot_dur_str = format_duration(run_duration_sec or tot_item_dur)
    tot_cost_str = f"${tot_cost:.2f}"
    tot_tok_str = format_compact_tokens(tot_tokens)
    tot_in_str = format_compact_tokens(tot_in)
    tot_out_str = format_compact_tokens(tot_out)
    tot_cache_str = format_compact_tokens(tot_cache)

    # runorder (88ruy-joy12) E-05: the boundary between the identity/status block (spanned by the totals
    # label) and the six metric columns, derived from `headers` instead of hardcoded. It was the
    # literal 6 in five places, which is exactly what makes adding the `Run` column risky; deriving it
    # means the next column added cannot silently mis-span the totals row.
    metrics_start = headers.index("Duration")
    total_label = f"Total ({completed_count}/{display_total} items run)"
    for offset, tot_str in enumerate(
        (
            tot_dur_str,
            tot_cost_str,
            tot_tok_str,
            tot_in_str,
            tot_out_str,
            tot_cache_str,
        )
    ):
        idx_c = metrics_start + offset
        col_widths[idx_c] = max(col_widths[idx_c], _T.visible_width(tot_str))

    b_title = f"AW RUN SUMMARY: {run_id} ({driver_label})"
    restarts_cnt = state.get("driver_restarts", 0)
    restarts_str = f"   Restarts: {restarts_cnt}" if restarts_cnt > 0 else ""
    b_line1 = (
        f"Outcome: {outcome_display}{restarts_str}   "
        f"Duration: {c_cyan}{tot_dur_str}{c_reset}   "
        f"Spend: {c_green}{tot_cost_str}{c_reset}   "
        f"Tokens: {tot_tok_str} (In: {tot_in_str} {vl} Out: {tot_out_str} {vl} Cache: {tot_cache_str})"
    )
    b_line2 = f"Progress: {prog_bar} ({status_summary_str})"
    b_why_text = _outcome_explanation(outcome_str, completed_count, display_total)
    b_why = f"Why: {b_why_text}" if b_why_text else None
    # streamfmt (78jim-foc28) E-08: the NAMED READER for `StreamTracker.modified_files`. The set is
    # RUN-SCOPED (one tracker per invocation, shared by every queue item), and this banner is a
    # per-RUN report, so the scopes match. It is appended to the progress line rather than added as
    # a statusline column because the live 4-line box is byte-pinned by
    # `test_format_statusline_user_example_box_layout`, so a column there is a wider change than it
    # looks. Rendered ONLY when the tracker observed at least one touched file, so a run with no
    # edits (or a caller passing no tracker) is byte-identical to before.
    if tracker is not None:
        touched = len(getattr(tracker, "modified_files", ()) or ())
        if touched:
            noun = "file" if touched == 1 else "files"
            b_line2 += f"   Files touched: {touched} {noun}"

    b_chk = None
    chk_str = state.get("checkup_line")
    if not chk_str and run_dir:
        try:
            from agent_workflows import checkup as _chk

            _repo_val = state.get("repo")
            if _repo_val:
                _rec = _chk.read_checkup_record(Path(_repo_val))
                if _rec is not None:
                    chk_str = _chk.format_checkup_line(_rec, repo_root=Path(_repo_val))
        except Exception:
            pass
    if chk_str:
        b_chk = f"Checkup: {chk_str}"

    banner_plain = [
        b_title,
        b_line1,
        b_line2,
    ]
    if b_why:
        banner_plain.insert(2, b_why)
    if b_chk:
        banner_plain.append(b_chk)
    base_table_width = sum(col_widths) + (len(col_widths) - 1) * 3 + 4
    max_banner_w = max((_T.visible_width(t) for t in banner_plain), default=0) + 4
    if max_banner_w > base_table_width:
        diff = max_banner_w - base_table_width
        col_widths[headers.index("Set")] += diff
        base_table_width += diff

    total_table_width = base_table_width
    left_span_w = (
        sum(col_widths[:metrics_start]) + ((metrics_start - 1) * 3)
        if metrics_start
        else 0
    )

    top_border = tl + hl * (total_table_width - 2) + tr
    sep_banner_table = ml + tm.join(hl * (w + 2) for w in col_widths) + mr
    sep_headers_rows = ml + mm.join(hl * (w + 2) for w in col_widths) + mr
    sep_totals_border = (
        ml
        + bm.join(hl * (w + 2) for w in col_widths[:metrics_start])
        + mm
        + mm.join(hl * (w + 2) for w in col_widths[metrics_start:])
        + mr
    )
    bot_border = (
        bl
        + hl * (left_span_w + 2)
        + bm
        + bm.join(hl * (w + 2) for w in col_widths[metrics_start:])
        + br
    )

    lines = []
    lines.append(top_border)

    # Banner Title
    pad_title = " " * max(0, total_table_width - 4 - _T.visible_width(b_title))
    lines.append(f"{vl} {c_bold}{b_title}{c_reset}{pad_title} {vl}")

    # Banner Line 1
    pad_1 = " " * max(0, total_table_width - 4 - _T.visible_width(b_line1))
    lines.append(f"{vl} {b_line1}{pad_1} {vl}")
    if b_why:
        pad_why = " " * max(0, total_table_width - 4 - _T.visible_width(b_why))
        lines.append(f"{vl} {b_why}{pad_why} {vl}")

    # Banner Line 2
    pad_2 = " " * max(0, total_table_width - 4 - _T.visible_width(b_line2))
    lines.append(f"{vl} {b_line2}{pad_2} {vl}")
    if b_chk:
        pad_chk = " " * max(0, total_table_width - 4 - _T.visible_width(b_chk))
        lines.append(f"{vl} {b_chk}{pad_chk} {vl}")
    lines.append(sep_banner_table)

    # Table Header
    hdr_cells = []
    for h, w, a in zip(headers, col_widths, aligns):
        pad = w - _T.visible_width(h)
        h_txt = f"{c_bold}{h}{c_reset}" if color else h
        spaces = " " * pad
        if a == "right":
            hdr_cells.append(f" {spaces}{h_txt} ")
        else:
            hdr_cells.append(f" {h_txt}{spaces} ")
    lines.append(vl + vl.join(hdr_cells) + vl)
    lines.append(sep_headers_rows)

    # Table Rows
    for s_row in styled_rows:
        row_cells = []
        for cell, w, a in zip(s_row, col_widths, aligns):
            raw_len = _T.visible_width(str(cell))
            pad = w - raw_len
            spaces = " " * pad
            if a == "right":
                row_cells.append(f" {spaces}{cell} ")
            else:
                row_cells.append(f" {cell}{spaces} ")
        lines.append(vl + vl.join(row_cells) + vl)

    # Totals Row
    pad_tot_lbl = " " * max(0, left_span_w - _T.visible_width(total_label))
    tot_lbl_txt = f"{c_bold}{total_label}{c_reset}" if color else total_label
    tot_lbl_cell = f" {tot_lbl_txt}{pad_tot_lbl} "

    w_dur = col_widths[metrics_start]
    w_cost = col_widths[metrics_start + 1]
    dur_cell_str = (
        f" {' ' * max(0, w_dur - _T.visible_width(tot_dur_str))}{c_cyan}{tot_dur_str}{c_reset} "
        if color
        else f" {' ' * max(0, w_dur - _T.visible_width(tot_dur_str))}{tot_dur_str} "
    )
    cost_cell_str = (
        f" {' ' * max(0, w_cost - _T.visible_width(tot_cost_str))}{c_green}{tot_cost_str}{c_reset} "
        if color
        else f" {' ' * max(0, w_cost - _T.visible_width(tot_cost_str))}{tot_cost_str} "
    )

    tot_cells = [
        tot_lbl_cell,
        dur_cell_str,
        cost_cell_str,
    ]
    for offset, tot_str in enumerate(
        (tot_tok_str, tot_in_str, tot_out_str, tot_cache_str), start=2
    ):
        width = col_widths[metrics_start + offset]
        tot_cells.append(
            f" {' ' * max(0, width - _T.visible_width(tot_str))}{tot_str} "
        )
    lines.append(sep_totals_border)
    lines.append(vl + vl.join(tot_cells) + vl)
    lines.append(bot_border)

    # Failure / Dependency block diagnostics
    #
    # NO STATUS ALLOWLIST GATES THIS BLOCK ANY MORE (orchprobe 47sav-zer94 E-02/F-1). It used to key on a
    # hardcoded set of five statuses with NO default branch, so a refusal of any other kind produced a
    # table row and NOT ONE WORD of diagnosis: every future refusal kind was invisible until somebody
    # remembered to extend the list. A `Refusal` record is therefore rendered for ANY status, and the
    # named statuses below are now merely the ones that carry their reason in a legacy field instead
    # of a record.
    #
    # THE `integration-blocked`/`merge-conflict` REPAIR (F-4), stated because the fix is at the OTHER
    # END than it looks: those two were in the old allowlist yet rendered NOTHING, because the branch
    # required `driver_error` while the code setting those statuses wrote `integration_deferral`. Per
    # OQ-02's resolution the fix went to the SOURCE (both runners now also record a `Refusal` through
    # `record_refusal`) rather than teaching this renderer a second field name. The legacy
    # `integration_deferral` read is kept as a FALLBACK so a run directory frozen by an older driver
    # still renders its reason instead of silence.
    diag_lines = []
    for it in queue:
        if not isinstance(it, Mapping):
            continue
        st = it.get("status")
        st_canon = canonical_terminal_status(st)
        id6 = it.get("id6")
        refusal = refusal_of_item(it)
        if refusal is not None and refusal.code == GATE_ANSWER_NEEDS_HUMAN_CODE:
            # gatewire-01 (`33wow-caf98`) E-06: a `needs-human` answer is NOT an ordinary refusal and must
            # not read like one. It means the item is waiting on a DECISION rather than on work, and
            # those two route to different people: "decide this" goes to the maintainer, "fix this"
            # goes to a later turn. So it is LABELLED as a decision request and stated FIRST in the
            # block, because a reader scanning refusals for something to re-run would otherwise
            # re-dispatch an item that will arrive at the same unanswered question.
            #
            # RENDERED THROUGH THE SAME `Refusal` RECORD as every other entry, deliberately: only the
            # PRESENTATION differs, so nothing here can disagree with the durable record about whether
            # the item was refused.
            diag_lines.insert(0, f"    → decision needed: {refusal.remedy}")
            prop = it.get("proposal_record")
            if isinstance(prop, Mapping):
                rec_path = prop.get("record_path") or prop.get("path") or ""
                rec_id6 = prop.get("record_id6") or prop.get("id6") or ""
                blocked = prop.get("blocked_by") or ""
                view_cmd = prop.get("view_cmd")
                if not view_cmd:
                    view_cmd = (
                        f"aw show {rec_id6}"
                        if (rec_id6 and prop.get("filed", True))
                        else f"cat {rec_path}"
                    )
                if view_cmd:
                    diag_lines.insert(0, f"    view: {view_cmd}")
                if blocked:
                    diag_lines.insert(0, f"    blocked by: {blocked}")
                if rec_path and rec_id6:
                    diag_lines.insert(0, f"    proposal: {rec_path} ({rec_id6})")
                elif rec_path:
                    diag_lines.insert(0, f"    proposal: {rec_path}")
            if it.get("host_error"):
                h_err = it["host_error"]
                h_name = h_err.get("name", "error")
                h_msg = h_err.get("message", "")
                h_body = f"{h_name}: {h_msg}" if h_msg else str(h_name)
                diag_lines.insert(0, f"    host error: {h_body}")
            diag_lines.insert(
                0,
                f"  • {id6}: AWAITING HUMAN DECISION ({st}) - {refusal.reason}",
            )
        elif refusal is not None:
            # The remedy is on its own line so it survives the `head`/`tail` pipelines agents use, and
            # so a long reason cannot push it off the reader's screen.
            diag_lines.append(f"  • {id6}: {st} ({refusal.reason})")
            if it.get("host_error"):
                h_err = it["host_error"]
                h_name = h_err.get("name", "error")
                h_msg = h_err.get("message", "")
                h_body = f"{h_name}: {h_msg}" if h_msg else str(h_name)
                diag_lines.append(f"    host error: {h_body}")
            diag_lines.append(f"    → remedy: {refusal.remedy}")
        elif bool(it.get("attended")) and st == "queued":
            diag_lines.append(
                f"  • {id6}: attended (declares attended: required; runs interactively at a terminal, "
                "held as attended-session-required if dispatched headless/unattended)"
            )
        elif st in ("fail-depend", "dependency-blocked"):
            reasons = it.get("unsatisfied_dependency_reasons") or {}
            reasons_map = reasons if isinstance(reasons, dict) else {}
            deps = it.get("unsatisfied_dependencies") or []
            # Frozen-record repair (77deg-mog59 E-03): render f"{d} ({reasons[d]})" only when a
            # reason was actually recorded, and bare d otherwise. Live post-E-01 cascade items
            # carry a reason map so the placeholder was never consulted for them; this changes
            # only frozen historical run records where the token already carried an embedded reason
            # and no map existed, preventing a double parenthetical such as "... (blocked)".
            dep_msg = (
                ", ".join(
                    f"{d} ({run_selection_policy.strip_dependency_reason_prefix(d, reasons_map[d])})"
                    if d in reasons_map
                    else str(d)
                    for d in deps
                )
                if deps
                else "unmet dependencies"
            )
            diag_lines.append(f"  • {id6}: {st} ({dep_msg})")
            if it.get("host_error"):
                h_err = it["host_error"]
                h_name = h_err.get("name", "error")
                h_msg = h_err.get("message", "")
                h_body = f"{h_name}: {h_msg}" if h_msg else str(h_name)
                diag_lines.append(f"    host error: {h_body}")
        elif (
            st_canon in ("fail-gate", "fail-merge")
            or st
            in (
                "failed-safely",
                "integration-blocked",
                "merge-conflict",
                "merge-needs-human",
                "merge-refused",
            )
        ) and it.get("driver_error"):
            diag_lines.append(f"  • {id6}: {st} ({it['driver_error']})")
            if it.get("host_error"):
                h_err = it["host_error"]
                h_name = h_err.get("name", "error")
                h_msg = h_err.get("message", "")
                h_body = f"{h_name}: {h_msg}" if h_msg else str(h_name)
                diag_lines.append(f"    host error: {h_body}")
        elif (
            st_canon == "fail-merge"
            or st
            in (
                "integration-blocked",
                "merge-conflict",
                # `22yeh-vuq95`: the renamed spellings, INCLUDING the deferrable pair. A deferred item also
                # carries `integration_deferral`, and its reason is exactly what a reader needs to see.
                "merge-needs-human",
                "merge-refused",
                "merge-retry",
                "merge-unchecked",
            )
        ) and it.get("integration_deferral"):
            # F-4's repair, legacy-record arm: these two statuses render their reason instead of
            # nothing even when no `Refusal` was recorded (a pre-47sav-zer94 run directory).
            diag_lines.append(f"  • {id6}: {st} ({it['integration_deferral']})")
            if it.get("host_error"):
                h_err = it["host_error"]
                h_name = h_err.get("name", "error")
                h_msg = h_err.get("message", "")
                h_body = f"{h_name}: {h_msg}" if h_msg else str(h_name)
                diag_lines.append(f"    host error: {h_body}")
        elif st == "interrupted" and _interrupt_reason_of(it):
            diag_lines.append(f"  • {id6}: interrupted ({_interrupt_reason_of(it)})")
            if it.get("host_error"):
                h_err = it["host_error"]
                h_name = h_err.get("name", "error")
                h_msg = h_err.get("message", "")
                h_body = f"{h_name}: {h_msg}" if h_msg else str(h_name)
                diag_lines.append(f"    host error: {h_body}")
        elif it.get("host_error"):
            # 81cop-gid51 E-03: own bullet when the item has none
            diag_lines.extend(format_host_error_bullet(it))

    dr_refusal = state.get("driver_restart_refusal")
    if isinstance(dr_refusal, dict):
        dr_reason = dr_refusal.get("reason", "")
        dr_remedy = dr_refusal.get("remedy", "")
        diag_lines.append(f"  • driver-restart-limit: {dr_reason}")
        if dr_remedy:
            diag_lines.append(f"    → remedy: {dr_remedy}")

    if diag_lines:
        lines.append("")
        lines.append(f"{c_bold}Diagnostics / Blocked Items:{c_reset}")
        lines.extend(diag_lines)

    # 98xit-miy78 E-03: the recovery route for work that never landed. Delegated (see that function's
    # docstring for why it is not inline) and empty for every run that integrated cleanly, so an
    # unaffected summary is byte-identical to before.
    lines.extend(
        format_stranded_work_section(queue, bold=c_bold, red=c_red, reset=c_reset)
    )

    host_cmd = (
        "agy"
        if "agy" in str(driver_label).lower()
        or "antigravity" in str(driver_label).lower()
        else "oc"
    )
    lines.extend(
        format_generated_next_actions_summary_block(
            queue,
            host_command=host_cmd,
            bold=c_bold,
            reset=c_reset,
        )
    )

    lines.extend(
        format_stale_orchestrator_coverage_block(
            state,
            bold=c_bold,
            yellow=c_yellow,
            reset=c_reset,
        )
    )

    return "\n".join(lines)


def install_exit_signal_handler(
    handler: Callable[[int, Any], None] | None = None,
) -> Any:
    """Install SIGTERM exit handler on the main thread if supported."""
    if handler is None:

        def _default_handler(signum: int, frame: Any) -> None:
            raise KeyboardInterrupt("Terminated by SIGTERM")

        handler = _default_handler
    try:
        if threading.current_thread() is threading.main_thread():
            return signal.signal(signal.SIGTERM, handler)
    except (ValueError, AttributeError):
        pass
    return None
