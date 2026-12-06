"""Behavioral tests for the statusline renderer and refresh class (IPD 50web-vuy80).

Covers the box renderer invariants, hostile inputs, scalar/label formatters,
activity/action logic, and the Statusline lifecycle without pinning layout bytes.
"""

from __future__ import annotations

import io
import itertools
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import render_stream as rs
from agent_workflows import term as _T


def generate_pairwise_covering_array(domains: list[list[Any]]) -> list[list[Any]]:
    """Deterministic in-repo pairwise covering array generator (plan 16keq-fex94 E-02).

    Takes a list of domains and returns rows covering every value of every dimension
    and every value-pair across every dimension pair.
    Uses no RNG or random module.
    Seeded from the lexicographically smallest uncovered pair on each row.
    Guarded against non-convergence by raising if a constructed row covers no new pair.
    Operates on domain indices so non-hashable/complex values need no special handling.
    """
    num_dims = len(domains)
    if num_dims == 0:
        return []
    if num_dims == 1:
        return [[v] for v in domains[0]]

    dim_sizes = [len(d) for d in domains]
    uncovered = set()
    for d1 in range(num_dims):
        for d2 in range(d1 + 1, num_dims):
            for v1 in range(dim_sizes[d1]):
                for v2 in range(dim_sizes[d2]):
                    uncovered.add(((d1, v1), (d2, v2)))

    rows = []
    while uncovered:
        # Seed from the lexicographically smallest uncovered pair
        seed = min(uncovered)
        (sd1, sv1), (sd2, sv2) = seed
        row = [None] * num_dims
        row[sd1] = sv1
        row[sd2] = sv2

        # Greedily fill remaining dimensions in order
        for d in range(num_dims):
            if row[d] is not None:
                continue
            best_val = 0
            best_score = -1
            for v in range(dim_sizes[d]):
                score = 0
                for other_d in range(num_dims):
                    if row[other_d] is not None:
                        d_min, d_max = (d, other_d) if d < other_d else (other_d, d)
                        v_min, v_max = (
                            (v, row[other_d]) if d < other_d else (row[other_d], v)
                        )
                        if ((d_min, v_min), (d_max, v_max)) in uncovered:
                            score += 1
                if score > best_score:
                    best_score = score
                    best_val = v
            row[d] = best_val

        # Guard against non-convergence
        covered_by_row = set()
        for d1 in range(num_dims):
            for d2 in range(d1 + 1, num_dims):
                pair = ((d1, row[d1]), (d2, row[d2]))
                if pair in uncovered:
                    covered_by_row.add(pair)

        if not covered_by_row:
            raise RuntimeError(
                "Covering array generator failed to converge: constructed row covers no new pair"
            )

        uncovered -= covered_by_row
        rows.append([domains[d][row[d]] for d in range(num_dims)])

    return rows


_POPULATED_TRACKER = rs.StreamTracker()
_POPULATED_TRACKER.update(inp=119000, out=110700, cache=4500000, cost=6.16)

# Swept dimensions: kept strictly free of zero-width and newline characters (PR-302, F-10).
_STATUSLINE_SWEPT_SETIDS = [
    "",
    "statuscov",
    "very-long-setid-alpha-beta",
]  # 3: absent, present, long
_STATUSLINE_SWEPT_ID6S = ["", "50web-vuy80"]  # 2: absent, present
_STATUSLINE_SWEPT_ACTIONS = [
    "execute",
    "customact",
    None,
]  # 3: mapped, unmapped, absent
_STATUSLINE_SWEPT_ARTIFACT_KINDS = [
    "ipd",
    "customart",
    None,
]  # 3: mapped, unmapped, absent
_STATUSLINE_SWEPT_STALL_REMAININGS = [None, 0.0, 500.0]  # 3: absent, zero, large
_STATUSLINE_SWEPT_PROGRESS_SOURCES = ["stdout", None]  # 2: present, absent
_STATUSLINE_SWEPT_ACTIVITIES = [
    None,
    "verifying",
    "reading a file",
]  # 3: absent, real stage, free text
_STATUSLINE_SWEPT_PROGRESS_PAIRS = [
    (0, 0),
    (0, 5),
    (3, 5),
    (5, 5),
]  # 4: 0/0, 0/N, mid, N/N
_STATUSLINE_SWEPT_TRACKERS = [None, _POPULATED_TRACKER]  # 2: absent, populated

_STATUSLINE_SWEPT_DOMAINS = [
    _STATUSLINE_SWEPT_SETIDS,
    _STATUSLINE_SWEPT_ID6S,
    _STATUSLINE_SWEPT_ACTIONS,
    _STATUSLINE_SWEPT_ARTIFACT_KINDS,
    _STATUSLINE_SWEPT_STALL_REMAININGS,
    _STATUSLINE_SWEPT_PROGRESS_SOURCES,
    _STATUSLINE_SWEPT_ACTIVITIES,
    _STATUSLINE_SWEPT_PROGRESS_PAIRS,
    _STATUSLINE_SWEPT_TRACKERS,
]


def _check_statusline_box_invariants_for_combo(
    setid: str,
    id6: str,
    action: str | None,
    art_kind: str | None,
    stall: float | None,
    prog_src: str | None,
    activity: str | None,
    progress_pair: tuple[int, int],
    tracker: rs.StreamTracker | None,
    pal_plain: rs.Palette,
    pal_styled: rs.Palette,
    now_ts: float,
    run_start_ts: float,
    item_start_ts: float,
    last_act_ts: float,
) -> int:
    """Assert four box renderer invariants across both styling modes and both unicode modes.
    Returns number of renders performed (4).
    """
    cur_idx, tot_items = progress_pair
    renders = 0

    for use_unicode in (True, False):
        # 1. Unstyled render
        plain_lines = rs.format_statusline_lines(
            now_ts=now_ts,
            run_start_ts=run_start_ts,
            item_start_ts=item_start_ts,
            last_act_ts=last_act_ts,
            current_idx=cur_idx,
            total_items=tot_items,
            setid=setid,
            id6=id6,
            tracker=tracker,
            pal=pal_plain,
            stall_remaining=stall,
            progress_source=prog_src,
            action=action,
            artifact_kind=art_kind,
            use_unicode=use_unicode,
            activity=activity,
        )
        plain_str = rs.format_statusline(
            now_ts=now_ts,
            start_ts=run_start_ts,
            last_act_ts=last_act_ts,
            current_idx=cur_idx,
            total_items=tot_items,
            setid=setid,
            id6=id6,
            tracker=tracker,
            pal=pal_plain,
            item_start_ts=item_start_ts,
            stall_remaining=stall,
            progress_source=prog_src,
            action=action,
            artifact_kind=art_kind,
            use_unicode=use_unicode,
            activity=activity,
        )
        renders += 1

        # (a) exactly 5 lines returned (without artifact_title), joined into 5 newline-delimited lines
        assert len(plain_lines) == 5
        assert plain_str == "\n".join(plain_lines)

        # (b) every line has the same visible width (single distinct value)
        plain_widths = [_T.visible_width(line) for line in plain_lines]
        assert len(set(plain_widths)) == 1

        # (d) repeat render is byte-identical
        plain_repeat = rs.format_statusline_lines(
            now_ts=now_ts,
            run_start_ts=run_start_ts,
            item_start_ts=item_start_ts,
            last_act_ts=last_act_ts,
            current_idx=cur_idx,
            total_items=tot_items,
            setid=setid,
            id6=id6,
            tracker=tracker,
            pal=pal_plain,
            stall_remaining=stall,
            progress_source=prog_src,
            action=action,
            artifact_kind=art_kind,
            use_unicode=use_unicode,
            activity=activity,
        )
        assert plain_repeat == plain_lines

        # 2. Styled render
        styled_lines = rs.format_statusline_lines(
            now_ts=now_ts,
            run_start_ts=run_start_ts,
            item_start_ts=item_start_ts,
            last_act_ts=last_act_ts,
            current_idx=cur_idx,
            total_items=tot_items,
            setid=setid,
            id6=id6,
            tracker=tracker,
            pal=pal_styled,
            stall_remaining=stall,
            progress_source=prog_src,
            action=action,
            artifact_kind=art_kind,
            use_unicode=use_unicode,
            activity=activity,
        )
        styled_str = rs.format_statusline(
            now_ts=now_ts,
            start_ts=run_start_ts,
            last_act_ts=last_act_ts,
            current_idx=cur_idx,
            total_items=tot_items,
            setid=setid,
            id6=id6,
            tracker=tracker,
            pal=pal_styled,
            item_start_ts=item_start_ts,
            stall_remaining=stall,
            progress_source=prog_src,
            action=action,
            artifact_kind=art_kind,
            use_unicode=use_unicode,
            activity=activity,
        )
        renders += 1

        # (a) exactly 5 lines returned (without artifact_title), joined into 5 newline-delimited lines
        assert len(styled_lines) == 5
        assert styled_str == "\n".join(styled_lines)

        # (b) every line has the same visible width (single distinct value)
        styled_widths = [_T.visible_width(line) for line in styled_lines]
        assert len(set(styled_widths)) == 1

        # (c) _strip_ansi(styled) == plain line for line
        stripped = tuple(rs._strip_ansi(line) for line in styled_lines)
        assert stripped == plain_lines

        # (d) repeat render is byte-identical
        styled_repeat = rs.format_statusline_lines(
            now_ts=now_ts,
            run_start_ts=run_start_ts,
            item_start_ts=item_start_ts,
            last_act_ts=last_act_ts,
            current_idx=cur_idx,
            total_items=tot_items,
            setid=setid,
            id6=id6,
            tracker=tracker,
            pal=pal_styled,
            stall_remaining=stall,
            progress_source=prog_src,
            action=action,
            artifact_kind=art_kind,
            use_unicode=use_unicode,
            activity=activity,
        )
        assert styled_repeat == styled_lines

    return renders


class TestStatuslineBoxInvariants:
    """E-01: Box renderer invariants across swept inputs."""

    def test_covering_array_generator_contract(self) -> None:
        """Assert the pairwise generator contract (plan 16keq-fex94 E-03).
        - Every value of every dimension appears in at least one row.
        - Every cross-dimension value-pair appears in at least one row.
        - Regenerating yields identical rows (determinism).
        """
        rows1 = generate_pairwise_covering_array(_STATUSLINE_SWEPT_DOMAINS)
        rows2 = generate_pairwise_covering_array(_STATUSLINE_SWEPT_DOMAINS)
        assert rows1 == rows2, "Generator must be deterministic across runs"

        num_dims = len(_STATUSLINE_SWEPT_DOMAINS)

        # 1-way coverage: every value of every dimension appears
        for d in range(num_dims):
            domain_vals = _STATUSLINE_SWEPT_DOMAINS[d]
            seen_indices = {domain_vals.index(row[d]) for row in rows1}
            assert len(seen_indices) == len(
                domain_vals
            ), f"Dimension {d} missing values: {len(domain_vals) - len(seen_indices)}"

        # 2-way coverage: every value pair across every dimension pair appears
        for d1 in range(num_dims):
            for d2 in range(d1 + 1, num_dims):
                dom1 = _STATUSLINE_SWEPT_DOMAINS[d1]
                dom2 = _STATUSLINE_SWEPT_DOMAINS[d2]
                seen_pairs = {
                    (dom1.index(row[d1]), dom2.index(row[d2])) for row in rows1
                }
                expected_pair_count = len(dom1) * len(dom2)
                assert (
                    len(seen_pairs) == expected_pair_count
                ), f"Dimension pair ({d1}, {d2}) missing {expected_pair_count - len(seen_pairs)} pairs"

    def test_box_renderer_invariants_across_swept_inputs(self) -> None:
        """Assert four properties across the swept input space using pairwise covering array (plan 16keq-fex94 E-04):
        (a) exactly 4 lines returned, joined into 4 newline-delimited lines;
        (b) every line has the SAME visible width (single distinct visible width);
        (c) _strip_ansi(styled) == plain line for line (0 mismatches);
        (d) two renders with identical arguments are byte-identical.
        """
        now_ts = 1700000000.0
        run_start_ts = 1699990000.0
        item_start_ts = 1699999000.0
        last_act_ts = 1699999900.0

        pal_plain = rs.Palette(False)
        pal_styled = rs.Palette(True)

        rows = generate_pairwise_covering_array(_STATUSLINE_SWEPT_DOMAINS)
        render_count = 0

        for row in rows:
            render_count += _check_statusline_box_invariants_for_combo(
                *row,
                pal_plain=pal_plain,
                pal_styled=pal_styled,
                now_ts=now_ts,
                run_start_ts=run_start_ts,
                item_start_ts=item_start_ts,
                last_act_ts=last_act_ts,
            )

        # Derived relationship: each row rendered in 2 unicode modes x 2 styling modes = 4 renders
        assert render_count == len(rows) * 4

    @pytest.mark.slow
    @pytest.mark.timeout(300)
    def test_box_renderer_invariants_exhaustive_sweep(self) -> None:
        """Exhaustive 7,776-combination cartesian sweep preserved in slow suite (plan 16keq-fex94 E-05).

        Budget rationale: 300s timeout provides >3x headroom over the measured in-suite
        contended duration of ~68.16s (and ~31.2s serial) under parallel -n auto execution.
        """
        now_ts = 1700000000.0
        run_start_ts = 1699990000.0
        item_start_ts = 1699999000.0
        last_act_ts = 1699999900.0

        pal_plain = rs.Palette(False)
        pal_styled = rs.Palette(True)

        combos = list(itertools.product(*_STATUSLINE_SWEPT_DOMAINS))
        expected_combos = 1
        for d in _STATUSLINE_SWEPT_DOMAINS:
            expected_combos *= len(d)
        assert len(combos) == expected_combos

        render_count = 0
        for combo in combos:
            render_count += _check_statusline_box_invariants_for_combo(
                *combo,
                pal_plain=pal_plain,
                pal_styled=pal_styled,
                now_ts=now_ts,
                run_start_ts=run_start_ts,
                item_start_ts=item_start_ts,
                last_act_ts=last_act_ts,
            )

        assert render_count == len(combos) * 4


class TestStatuslineHostileInputs:
    """E-02: Hostile-input coverage for the box renderer."""

    @pytest.mark.parametrize(
        "desc,kwargs",
        [
            ("total_items_zero", {"current_idx": 0, "total_items": 0}),
            ("current_idx_greater_than_total", {"current_idx": 10, "total_items": 5}),
            ("negative_current_idx", {"current_idx": -1, "total_items": 5}),
            ("long_setid_200_chars", {"setid": "s" * 200}),
            (
                "empty_free_text_fields",
                {
                    "action": "",
                    "artifact_kind": "",
                    "activity": "",
                    "progress_source": "",
                },
            ),
            (
                "zero_now_ts",
                {
                    "now_ts": 0.0,
                    "run_start_ts": 0.0,
                    "item_start_ts": 0.0,
                    "last_act_ts": 0.0,
                },
            ),
            ("negative_stall_remaining", {"stall_remaining": -10.0}),
            ("tracker_none", {"tracker": None}),
            (
                "clock_skew_now_earlier_than_start",
                {
                    "now_ts": 100.0,
                    "run_start_ts": 200.0,
                    "item_start_ts": 150.0,
                    "last_act_ts": 120.0,
                },
            ),
        ],
    )
    def test_hostile_inputs_return_well_formed_rectangular_box(
        self, desc: str, kwargs: dict[str, Any]
    ) -> None:
        """Each hostile input must neither raise nor malform the box: asserts 4-tuple and single visible width."""
        base_args: dict[str, Any] = {
            "now_ts": 1700000000.0,
            "run_start_ts": 1699990000.0,
            "item_start_ts": 1699999000.0,
            "last_act_ts": 1699999900.0,
            "current_idx": 1,
            "total_items": 5,
            "setid": "hostile",
            "id6": "50web-vuy80",
            "tracker": None,
            "pal": rs.Palette(False),
            "stall_remaining": 60.0,
            "progress_source": "stdout",
            "action": "execute",
            "artifact_kind": "ipd",
            "use_unicode": True,
            "activity": "verifying",
        }
        base_args.update(kwargs)

        lines = rs.format_statusline_lines(**base_args)
        assert len(lines) == 5, f"Failed 5-line count for {desc}"
        widths = [_T.visible_width(line) for line in lines]
        assert (
            len(set(widths)) == 1
        ), f"Failed rectangularity for {desc}: widths={widths}"

    def test_zero_width_space_setid_characterization(self) -> None:
        """Characterization only: zero-width code point neither raises nor corrupts tuple length (PR-301, F-10)."""
        lines = rs.format_statusline_lines(
            now_ts=1700000000.0,
            run_start_ts=1699990000.0,
            item_start_ts=1699999000.0,
            last_act_ts=1699999900.0,
            current_idx=1,
            total_items=5,
            setid="a\u200bb",
            id6="50web-vuy80",
            pal=rs.Palette(False),
        )
        assert len(lines) == 5

    def test_newline_in_setid_characterization(self) -> None:
        """Characterization only: newline in setid is sanitized and returns a 5-tuple without raising (F-05)."""
        lines = rs.format_statusline_lines(
            now_ts=1700000000.0,
            run_start_ts=1699990000.0,
            item_start_ts=1699999000.0,
            last_act_ts=1699999900.0,
            current_idx=1,
            total_items=5,
            setid="line1\nline2",
            id6="50web-vuy80",
            pal=rs.Palette(False),
        )
        assert len(lines) == 5


class TestStatuslineFormatters:
    """E-03: Scalar and label formatters as input/output tables."""

    @pytest.mark.parametrize(
        "n,expected_compact,expected_tokens",
        [
            (0, "0", "0"),
            (1, "1", "1"),
            (999, "999", "999"),
            (1000, "1k", "1.00K"),
            # OQ-01 characterization: rounds to 1000.0 and strips to 1000k / 1000m
            (999999, "1000k", "1000.00K"),
            (1000000, "1m", "1.00M"),
            (999999999, "1000m", "1000.00M"),
            (1000000000, "1g", "1.00G"),
            (5000000000, "5g", "5.00G"),
        ],
    )
    def test_token_magnitude_boundaries(
        self, n: float, expected_compact: str, expected_tokens: str
    ) -> None:
        """Cover token formatting across magnitude thresholds and characterization cases."""
        assert rs.format_compact_tokens(n) == expected_compact
        assert rs.format_tokens(n) == expected_tokens

    @pytest.mark.parametrize(
        "seconds,expected_compact,expected_duration",
        [
            (None, "0m00s", "0s"),
            (-10, "0m00s", "0s"),
            (0, "0m00s", "0s"),
            (59, "0m59s", "59s"),
            (60, "1m00s", "1m 00s"),
            (3599, "59m59s", "59m 59s"),
            (3600, "1h00m00s", "1h 00m 00s"),
            (86400, "1d 0h00m00s", "1d 0h 00m 00s"),
        ],
    )
    def test_duration_boundaries(
        self, seconds: float | None, expected_compact: str, expected_duration: str
    ) -> None:
        """Cover duration formatting across time unit boundaries and clamp cases."""
        assert rs.format_compact_duration(seconds) == expected_compact
        assert rs.format_duration(seconds) == expected_duration

    def test_stall_countdown_behaviors(self) -> None:
        """Cover format_stall_countdown's four documented behaviors."""
        # 1. None returns empty string
        assert rs.format_stall_countdown(None) == ""
        assert rs.format_stall_countdown(None, "stdout") == ""

        # 2. Sub-minute renders seconds only
        assert rs.format_stall_countdown(45.0) == "kill in 45s"
        assert rs.format_stall_countdown(0.0) == "kill in 0s"

        # 3. Minute-or-more renders XmYYs
        assert rs.format_stall_countdown(60.0) == "kill in 1m00s"
        assert rs.format_stall_countdown(90.0) == "kill in 1m30s"
        assert rs.format_stall_countdown(591.0) == "kill in 9m51s"

        # 4. progress_source appends suffix
        assert (
            rs.format_stall_countdown(90.0, "stdout") == "kill in 1m30s (last: stdout)"
        )
        assert (
            rs.format_stall_countdown(45.0, "subagent")
            == "kill in 45s (last: subagent)"
        )

    def test_label_formatters_derived_from_maps(self) -> None:
        """Derive label formatter cases from the display maps, covering aliases and defaults."""
        # ACTION_DISPLAY_MAP derivation
        for key, expected in rs.ACTION_DISPLAY_MAP.items():
            assert rs.format_action_label(key) == expected
            assert rs.format_action_label(key.upper()) == expected
            assert rs.format_action_label(f"  {key}  ") == expected

        # ARTIFACT_DISPLAY_MAP derivation
        for key, expected in rs.ARTIFACT_DISPLAY_MAP.items():
            assert rs.format_artifact_kind_label(key) == expected
            assert rs.format_artifact_kind_label(key.upper()) == expected
            assert rs.format_artifact_kind_label(f"  {key}  ") == expected

        # Alias pairs per map
        assert (
            rs.format_action_label("execute")
            == rs.format_action_label("exec")
            == "Execute"
        )
        assert (
            rs.format_action_label("graduate")
            == rs.format_action_label("graduat")
            == "Graduat"
        )
        assert (
            rs.format_action_label("validate")
            == rs.format_action_label("validat")
            == "Validat"
        )
        assert (
            rs.format_action_label("orchestrate")
            == rs.format_action_label("orchest")
            == "Orchest"
        )

        assert (
            rs.format_artifact_kind_label("ipd")
            == rs.format_artifact_kind_label("plan")
            == "IPD"
        )
        assert (
            rs.format_artifact_kind_label("walkthrough")
            == rs.format_artifact_kind_label("walkthr")
            == "Walkthr"
        )

        # PR-304: format_action_label('plan') is NOT in ACTION_DISPLAY_MAP; returns fallback 'Plan'
        assert rs.format_action_label("plan") == "Plan"

        # None / empty defaults
        assert rs.format_action_label(None) == "Review"
        assert rs.format_action_label("") == "Review"
        assert rs.format_artifact_kind_label(None) == "IPD"
        assert rs.format_artifact_kind_label("") == "IPD"

    def test_label_fallback_visible_width_truncation(self) -> None:
        """Fallback truncation must be bounded in visible columns (<= 7) rather than code points."""
        for unmapped in [
            "customlongaction",
            "unmappedartifact",
            "abcdefghijk",
            "verylongname",
        ]:
            action_label = rs.format_action_label(unmapped)
            art_label = rs.format_artifact_kind_label(unmapped)
            assert _T.visible_width(action_label) <= 7
            assert _T.visible_width(art_label) <= 7
            assert action_label[0].isupper()
            assert art_label[0].isupper()


class TestStatuslineActivityAndActionDerivation:
    """E-04: format_activity_cell and statusline_action_for_item."""

    def test_activity_cell_closed_vocabulary_and_visible_width(self) -> None:
        """Cover closed vocabulary, positive width, visible width with variation selector, and styled agreement."""
        pal_plain = rs.Palette(False)
        pal_styled = rs.Palette(True)

        # 1. Free text returns ("", 0)
        for free_text in [
            "reading a file",
            "running pytest",
            "custom_task",
            "unknown_token",
        ]:
            assert rs.format_activity_cell(free_text, pal_plain) == ("", 0)
            assert rs.format_activity_cell(free_text, pal_styled) == ("", 0)
        assert rs.format_activity_cell(None, pal_plain) == ("", 0)
        assert rs.format_activity_cell("", pal_plain) == ("", 0)

        # 2. Real stage returns non-empty cell with positive width
        text, width = rs.format_activity_cell("abandoned", pal_plain)
        assert text != ""
        assert width > 0

        # 3. Visible-width measurement using variation-selector stage: 'recovering' glyph is U+21A9 + U+FE0E
        rec_text, rec_width = rs.format_activity_cell("recovering", pal_plain)
        assert rec_width > 0
        assert rec_width < len(rec_text)

        # 4. Styled cell agrees with plain width
        for stage in [
            "verifying",
            "executing",
            "recovering",
            "abandoned",
            "integrating",
        ]:
            p_text, p_width = rs.format_activity_cell(stage, pal_plain)
            s_text, s_width = rs.format_activity_cell(stage, pal_styled)
            assert s_width == p_width
            assert s_width == _T.visible_width(p_text)
            assert rs._strip_ansi(s_text) == p_text

    def test_statusline_action_for_item_table_and_precedence(self) -> None:
        """Cover all five action derivation shapes and verify that explicit action takes precedence."""
        # 1. Explicit action wins
        assert rs.statusline_action_for_item({"action": "execute"}) == "execute"
        assert rs.statusline_action_for_item({"action": "review"}) == "review"
        assert rs.statusline_action_for_item({"action": "orchestrate"}) == "orchestrate"

        # Precedence: explicit action wins over contradicting initial_status and status
        assert (
            rs.statusline_action_for_item(
                {
                    "action": "orchestrate",
                    "initial_status": "to-review",
                    "status": "draft",
                }
            )
            == "orchestrate"
        )
        assert (
            rs.statusline_action_for_item(
                {"action": "execute", "initial_status": "to-review"}
            )
            == "execute"
        )
        assert (
            rs.statusline_action_for_item(
                {"action": "review", "initial_status": "approved"}
            )
            == "review"
        )

        # 2. Absent action, initial_status in ('to-review', 'draft') -> review
        assert (
            rs.statusline_action_for_item({"initial_status": "to-review"}) == "review"
        )
        assert rs.statusline_action_for_item({"initial_status": "draft"}) == "review"

        # 3. Absent action, other initial_status -> execute
        assert (
            rs.statusline_action_for_item({"initial_status": "approved"}) == "execute"
        )
        assert (
            rs.statusline_action_for_item({"initial_status": "executed"}) == "execute"
        )

        # 4. Absent action and initial_status, status in ('to-review', 'draft') -> review
        assert rs.statusline_action_for_item({"status": "to-review"}) == "review"
        assert rs.statusline_action_for_item({"status": "draft"}) == "review"

        # 5. Absent action and initial_status, other status or empty item -> execute
        assert rs.statusline_action_for_item({"status": "running"}) == "execute"
        assert rs.statusline_action_for_item({}) == "execute"


class FakeTTY(io.StringIO):
    """StringIO subclass simulating a TTY stream for interactive statusline tests."""

    def isatty(self) -> bool:
        return True


class TestStatuslineClass:
    """E-05: Statusline class lifecycle, stream contracts, and merge semantics."""

    def test_non_tty_contract(self) -> None:
        """Non-TTY stream: redraw() writes nothing, write_event() writes plain event text without escapes."""
        stream = io.StringIO()
        sl = rs.Statusline(rs.Palette(False), stream)
        sl.redraw()
        assert stream.getvalue() == ""

        sl.write_event("sample non-tty event")
        assert stream.getvalue() == "sample non-tty event\n"
        assert "\033" not in stream.getvalue()

    def test_tty_stickiness_and_structural_escapes(self) -> None:
        """TTY stream: first redraw has no cursor-up, second has cursor-up, pause clears, resume draws."""
        stream = FakeTTY()
        sl = rs.Statusline(rs.Palette(False), stream)

        # First redraw has no cursor-up sequence
        sl.redraw()
        first_output = stream.getvalue()
        assert "\033[4A" not in first_output
        assert len(first_output) > 0
        assert sl._has_drawn

        # Second redraw emits cursor-up (4 lines up for 5-line box) to stick to position
        sl.redraw()
        second_output = stream.getvalue()
        delta_redraw = second_output[len(first_output) :]
        assert "\033[4A" in delta_redraw

        # write_event writes event text and redraws around it
        pos = len(stream.getvalue())
        sl.write_event("my-test-event")
        event_output = stream.getvalue()[pos:]
        assert "my-test-event\n" in event_output

        # pause clears the active statusline
        pos = len(stream.getvalue())
        sl.pause()
        pause_output = stream.getvalue()[pos:]
        assert "\033[4A\r\033[K" in pause_output
        assert not sl._has_drawn
        assert sl._paused

        # resume unpauses and redraws
        pos = len(stream.getvalue())
        sl.resume()
        resume_output = stream.getvalue()[pos:]
        assert len(resume_output) > 0
        assert sl._has_drawn
        assert not sl._paused

    def test_update_item_merge_semantics(self) -> None:
        """Empty string preserves setid/id6; None preserves action/artifact_kind/activity; non-empty/non-None replaces."""
        stream = io.StringIO()
        sl = rs.Statusline(
            rs.Palette(False),
            stream,
            setid="set1",
            id6="id6a",
            action="act1",
            artifact_kind="art1",
            activity="verifying",
        )

        # Empty strings preserve setid and id6
        sl.update_item(1, 10, setid="", id6="")
        assert sl.setid == "set1"
        assert sl.id6 == "id6a"

        # Non-empty strings replace setid and id6
        sl.update_item(2, 10, setid="set2", id6="id6b")
        assert sl.setid == "set2"
        assert sl.id6 == "id6b"

        # None preserves action, artifact_kind, activity
        sl.update_item(3, 10, action=None, artifact_kind=None, activity=None)
        assert sl.action == "act1"
        assert sl.artifact_kind == "art1"
        assert sl.activity == "verifying"

        # Non-None replaces action, artifact_kind, activity
        sl.update_item(
            4, 10, action="execute", artifact_kind="spec", activity="executing"
        )
        assert sl.action == "execute"
        assert sl.artifact_kind == "spec"
        assert sl.activity == "executing"

    def test_duck_typed_watchdog_contract(self) -> None:
        """Watchdog contract: None returns None, working remaining() returns float, raising remaining() returns None."""
        # 1. No watchdog
        sl_none = rs.Statusline(rs.Palette(False), io.StringIO(), watchdog=None)
        assert sl_none.stall_remaining() is None

        # 2. Working watchdog
        class GoodWatchdog:
            def remaining(self) -> float:
                return 42.0

        sl_good = rs.Statusline(
            rs.Palette(False), io.StringIO(), watchdog=GoodWatchdog()
        )
        assert sl_good.stall_remaining() == 42.0

        # 3. Raising watchdog does not propagate
        class RaisingWatchdog:
            def remaining(self) -> float:
                raise RuntimeError("watchdog failed")

        sl_raising = rs.Statusline(
            rs.Palette(False), io.StringIO(), watchdog=RaisingWatchdog()
        )
        assert sl_raising.stall_remaining() is None

    def test_context_manager_thread_lifecycle_and_active_registration(self) -> None:
        """Context manager starts thread on TTY, registers in _ACTIVE_STATUSLINE, and cleans up completely."""
        stream = FakeTTY()
        sl = rs.Statusline(rs.Palette(False), stream, interval=0.02)
        assert rs._ACTIVE_STATUSLINE is None

        with sl as active:
            assert active is sl
            assert rs._ACTIVE_STATUSLINE is sl
            assert sl._thread is not None
            assert sl._thread.is_alive()
            time.sleep(0.06)
            assert len(stream.getvalue()) > 0

        assert rs._ACTIVE_STATUSLINE is None
        assert sl._thread is not None
        assert not sl._thread.is_alive()

    def test_cross_thread_pause_resume_reentrancy_bounded_join(self) -> None:
        """Pause and resume called from another thread while active complete without deadlock under bounded join."""
        stream = FakeTTY()
        sl = rs.Statusline(rs.Palette(False), stream, interval=0.02)

        with sl:

            def worker() -> None:
                sl.pause()
                sl.resume()

            t = threading.Thread(target=worker)
            t.start()
            t.join(timeout=2.0)
            assert not t.is_alive(), "Cross-thread pause/resume reentrancy deadlocked"

    def test_module_level_pause_and_resume_active_statusline(self) -> None:
        """pause_active_statusline / resume_active_statusline operate on active instance and no-op when inactive."""
        # Inactive case: no-op, no exception
        assert rs._ACTIVE_STATUSLINE is None
        rs.pause_active_statusline()
        rs.resume_active_statusline()

        # Active case
        stream = FakeTTY()
        sl = rs.Statusline(rs.Palette(False), stream, interval=0.02)
        with sl:
            assert not sl._paused
            rs.pause_active_statusline()
            assert sl._paused
            rs.resume_active_statusline()
            assert not sl._paused

    def test_open_or_reuse_statusline_keeps_bar_drawn_and_ticking_after_turn(
        self,
    ) -> None:
        """Inner turn reuse detaches watchdog and redraws immediately while outer bar keeps ticking."""

        class FakeWatchdog:
            timeout = 1800.0

            def remaining(self) -> float:
                return 1795.0

        stream = FakeTTY()
        item: dict[str, Any] = {
            "id6": "76wuk-xij49",
            "setid": "76wuk-xij49",
            "action": "plan",
            "kind": "backlog",
            "status": "running",
        }
        outer = rs.Statusline(
            rs.Palette(False),
            stream,
            interval=0.02,
            current_idx=1,
            total_items=2,
            setid="76wuk-xij49",
            id6="76wuk-xij49",
            action="plan",
            artifact_kind="backlog",
            item=item,
            width=140,
        )
        with outer:
            with rs.open_or_reuse_statusline(
                pal=rs.Palette(False),
                stream=stream,
                interval=0.02,
                current_idx=1,
                total_items=2,
                setid="76wuk-xij49",
                id6="76wuk-xij49",
                watchdog=FakeWatchdog(),
                action="plan",
                artifact_kind="backlog",
                activity=None,
            ) as inner:
                assert inner is outer
                assert inner.watchdog is not None
                inner.write_event("  \u2713 Antigravity turn finished: SUCCESS")

            # After the child turn finishes, the outer statusline stays active, clear of the
            # subprocess watchdog, immediately redrawn below the finish line, and still ticking.
            assert rs.get_active_statusline() is outer
            assert outer._has_drawn is True
            assert outer.watchdog is None
            assert outer._thread is not None and outer._thread.is_alive()

            size_after_detach = len(stream.getvalue())
            deadline = time.monotonic() + 1.0
            while (
                len(stream.getvalue()) <= size_after_detach
                and time.monotonic() < deadline
            ):
                time.sleep(0.02)
            assert len(stream.getvalue()) > size_after_detach
            assert "Timeout:none" in outer.render_line()

            item["integration_signal"] = "integrating"
            assert "Integrating" in outer.render_line()

        assert rs.get_active_statusline() is None

    def test_redirect_stdio_routes_stderr_and_stdout_above_statusline(self) -> None:
        """redirect_stdio forwards sys.stdout/sys.stderr prints above the sticky status box."""
        stream = FakeTTY()
        orig_out, orig_err = sys.stdout, sys.stderr
        sl = rs.Statusline(
            rs.Palette(False),
            stream,
            interval=0.02,
            current_idx=1,
            total_items=1,
            setid="76wuk-xij49",
            id6="76wuk-xij49",
            redirect_stdio=True,
        )
        sys.stdout = stream
        sys.stderr = stream
        try:
            with sl:
                print(
                    "[BACKLOG-CROSS-TREE] Warning: check.orphaned-live-blocker",
                    file=sys.stderr,
                )
                out_after = stream.getvalue()
                idx_warn = out_after.rfind("[BACKLOG-CROSS-TREE] Warning:")
                assert idx_warn != -1
                # Boxed statusline is immediately redrawn after the warning.
                assert "76wuk-xij49" in out_after[idx_warn:]
        finally:
            assert sys.stdout is stream
            assert sys.stderr is stream
            sys.stdout = orig_out
            sys.stderr = orig_err


class TestUnifiedStatuslineLayout:
    """Verifies the unified statusline layout, model badge, and Alternative A source formatting."""

    def test_format_runner_name(self) -> None:
        assert rs.format_runner_name("agy") == "agy"
        assert rs.format_runner_name("AGY") == "agy"
        assert rs.format_runner_name("antigravity") == "agy"
        assert rs.format_runner_name("oc") == "opencode"
        assert rs.format_runner_name("OC") == "opencode"
        assert rs.format_runner_name("opencode") == "opencode"
        assert rs.format_runner_name("custom") == "custom"

    def test_make_badge_unicode_and_ascii(self) -> None:
        # Unicode with variant
        c_badge, p_badge = rs.make_badge(
            "agy", "gemini-2.5-pro", "high", divider_style="chevron", use_unicode=True
        )
        assert p_badge == " agy › gemini-2.5-pro (high) "
        assert rs._strip_ansi(c_badge) == p_badge

        # Unicode without variant
        c_badge_novar, p_badge_novar = rs.make_badge(
            "agy", "gemini-2.5-pro", None, divider_style="chevron", use_unicode=True
        )
        assert p_badge_novar == " agy › gemini-2.5-pro "
        assert rs._strip_ansi(c_badge_novar) == p_badge_novar

        # ASCII mode
        c_ascii, p_ascii = rs.make_badge(
            "oc",
            "claude-3-7-sonnet",
            "thinking",
            divider_style="chevron",
            use_unicode=False,
        )
        assert p_ascii == " opencode > claude-3-7-sonnet (thinking) "
        assert rs._strip_ansi(c_ascii) == p_ascii
        assert all(ord(c) < 128 for c in p_ascii)

    def test_format_model_name(self) -> None:
        assert (
            rs.format_model_name("uri/its_direct/pt3-claude-opus-5.5-1m-us")
            == "claude-opus-5.5-1m-us"
        )
        assert (
            rs.format_model_name("its_direct/pt3-claude-opus-5.5-1m-us")
            == "claude-opus-5.5-1m-us"
        )
        assert (
            rs.format_model_name("uri/its_direct/pt3-claude-3-7-sonnet")
            == "claude-3-7-sonnet"
        )
        assert rs.format_model_name("uri/its_direct/pt2-kimi-k2.5-us") == "kimi-k2.5-us"
        assert (
            rs.format_model_name("anthropic/claude-3-7-sonnet") == "claude-3-7-sonnet"
        )
        assert rs.format_model_name("google/gemini-2.5-pro") == "gemini-2.5-pro"
        assert rs.format_model_name("openai/gpt-4o") == "gpt-4o"
        assert rs.format_model_name("azure/gpt-4o") == "gpt-4o"
        assert (
            rs.format_model_name("bedrock/anthropic.claude-3-5-sonnet")
            == "anthropic.claude-3-5-sonnet"
        )
        assert rs.format_model_name("Gemini 4 Argon") == "Gemini 4 Argon"
        assert rs.format_model_name("gemini-2.5-pro") == "gemini-2.5-pro"
        assert rs.format_model_name("") == ""
        assert rs.format_model_name(None) == ""

    def test_opencode_uri_badge_formatting_and_colors(self) -> None:
        c_badge, p_badge = rs.make_badge(
            "oc", "uri/its_direct/pt3-claude-opus-5.5-1m-us"
        )
        assert p_badge == " opencode › claude-opus-5.5-1m-us "
        assert rs._strip_ansi(c_badge) == p_badge
        assert "\033[1;38;5;51mopencode" in c_badge
        assert "\033[1;38;5;215mclaude-opus-5.5-1m-us" in c_badge

        lines = rs.format_statusline_lines(
            now_ts=1700000000.0,
            run_start_ts=1700000000.0 - 100.0,
            item_start_ts=1700000000.0 - 50.0,
            last_act_ts=1700000000.0 - 5.0,
            current_idx=1,
            total_items=1,
            setid="cleantgt",
            id6="63dij-pay47",
            runner="opencode",
            model="uri/its_direct/pt3-claude-opus-5.5-1m-us",
            pal=rs.Palette(True),
        )
        assert len(lines) == 5
        # Shows normalized model name instead of truncated provider URI
        assert "opencode › claude-opus-5.5-1m-us" in rs._strip_ansi(lines[0])
        # Retains ANSI colors
        assert "\033[1;38;5;51mopencode" in lines[0]
        assert "\033[1;38;5;215mclaude-opus-5.5-1m-us" in lines[0]
        # Rectangular width integrity
        widths = [_T.visible_width(line) for line in lines]
        assert len(set(widths)) == 1

    def test_statusline_top_border_badge_truncation_preserves_color(self) -> None:
        # Excessively long model forces top border badge truncation on narrow terminal while preserving full run_id
        long_model = "very-long-custom-model-opus-5.5-extreme-context-window-2026"
        lines = rs.format_statusline_lines(
            now_ts=1700000000.0,
            run_start_ts=1700000000.0 - 100.0,
            item_start_ts=1700000000.0 - 50.0,
            last_act_ts=1700000000.0 - 5.0,
            current_idx=1,
            total_items=1,
            setid="cleantgt",
            id6="63dij-pay47",
            runner="opencode",
            model=long_model,
            run_id="run-20261121T194011Z-882104",
            width=90,
            pal=rs.Palette(True),
        )
        assert len(lines) == 5
        # Truncation must not strip ANSI styling to plain monochrome text
        assert "\033[1;38;5;51mopencode" in lines[0]
        assert "\033[1;38;5;215m" in lines[0]
        assert "run-20261121T194011Z-882104" in rs._strip_ansi(lines[0])
        widths = [_T.visible_width(line) for line in lines]
        assert len(set(widths)) == 1

    def test_statusbar_labels_and_alternative_a(self) -> None:
        tracker = rs.StreamTracker()
        tracker.update(inp=119000, out=110700, cache=4500000, cost=6.16)

        # 1. Normal turn with stdout (Alternative A: stdout is omitted)
        lines = rs.format_statusline_lines(
            now_ts=1700000000.0,
            run_start_ts=1700000000.0 - 1668.0,
            item_start_ts=1700000000.0 - 1668.0,
            last_act_ts=1700000000.0 - 8.0,
            current_idx=1,
            total_items=1,
            setid="wtisoland",
            id6="49jab-din22",
            tracker=tracker,
            pal=rs.Palette(False),
            stall_remaining=591.0,
            progress_source="stdout",
            action="Review",
            artifact_kind="IPD",
            runner="agy",
            model="gemini-2.5-pro",
            variant="high",
        )
        assert len(lines) == 5
        # Top border has badge and CWD
        assert "agy › gemini-2.5-pro (high)" in lines[0]
        assert "Tokens" not in lines[0]

        # Line 1 has Now, Timeout (idle/limit), and compact Tok: breakdown
        assert "Now:    " in lines[1]
        assert "Timeout:00:08/09:59" in lines[1]
        assert "Tok:4.7m (in:119k out:110.7k c:4.5m)" in lines[1]
        # Spend and Tokens share one column with no vertical divider between them
        assert len(lines[1].split("│")[1:-1]) == 5

        # Line 2 has Elapsed, Current, unparenthesized out tag, and Spend
        assert "Elapsed:00:27:48" in lines[2]
        assert "Current:00:27:48 out " in lines[2]
        assert "(out)" not in lines[2]
        assert "Spend:$6.16 ($6.16/item)" in lines[2]

        # 2. Subagent active: unparenthesized 'chat' displayed
        subagent_lines = rs.format_statusline_lines(
            now_ts=1700000000.0,
            run_start_ts=1700000000.0 - 1668.0,
            item_start_ts=1700000000.0 - 568.0,
            last_act_ts=1700000000.0 - 2.0,
            current_idx=1,
            total_items=1,
            setid="wtisoland",
            id6="49jab-din22",
            tracker=tracker,
            pal=rs.Palette(False),
            stall_remaining=591.0,
            stall_timeout=1800.0,
            progress_source="subagent",
            action="Review",
            artifact_kind="IPD",
            runner="opencode",
            model="claude-3-7-sonnet",
            variant="thinking",
        )
        assert "Timeout:00:02/30:00" in subagent_lines[1]
        assert "Current:00:09:28 chat" in subagent_lines[2]
        assert "(chat)" not in subagent_lines[2]

    def test_statusbar_width_never_exceeds_127(self) -> None:
        """Assert statusbar honors requested/default width consistently across sources."""
        tracker_heavy = rs.StreamTracker()
        tracker_heavy.update(inp=1200000, out=450200, cache=13100000, cost=148.50)

        lines = rs.format_statusline_lines(
            now_ts=1700000000.0,
            run_start_ts=1700000000.0 - 5700.0,
            item_start_ts=1700000000.0 - 2710.0,
            last_act_ts=1700000000.0 - 12.0,
            current_idx=1,
            total_items=1,
            setid="component-runner",
            id6="9kx7pz",
            tracker=tracker_heavy,
            pal=rs.Palette(True),
            stall_remaining=870.0,
            progress_source="subagent",
            action="Implement",
            artifact_kind="IPD",
            runner="opencode",
            model="claude-3-7-sonnet",
            variant="thinking",
            width=126,
        )
        widths = [_T.visible_width(line) for line in lines]
        assert len(set(widths)) == 1
        width = widths[0]
        assert width == 126

        # Equal-sized labels keep the statusbar the exact same width across sources (both 126)
        lines_stdout = rs.format_statusline_lines(
            now_ts=1700000000.0,
            run_start_ts=1700000000.0 - 5700.0,
            item_start_ts=1700000000.0 - 2710.0,
            last_act_ts=1700000000.0 - 12.0,
            current_idx=1,
            total_items=1,
            setid="component-runner",
            id6="9kx7pz",
            tracker=tracker_heavy,
            pal=rs.Palette(True),
            stall_remaining=870.0,
            progress_source="stdout",
            action="Implement",
            artifact_kind="IPD",
            runner="opencode",
            model="claude-3-7-sonnet",
            variant="thinking",
            width=126,
        )
        assert _T.visible_width(lines_stdout[0]) == width == 126


class TestCwdBadgeAndOptionARunId:
    """Validate top-right CWD pill, top-center full run_id, and responsive progress bar."""

    def test_format_cwd_path_home_and_middle_truncation(self) -> None:
        home = str(Path.home())
        # Short path under home
        p1 = f"{home}/repos/myrepo"
        assert rs.format_cwd_path(p1, max_chars=30) == "~/repos/myrepo"

        # Long path requiring middle truncation with [...]
        p2 = f"{home}/repos/myrepo/deep/sub/directory/feature-worktree"
        res = rs.format_cwd_path(p2, max_chars=30)
        assert len(res) == 30
        assert res.startswith("~/repos/myre")
        assert "[...]" in res
        assert res.endswith("ture-worktree")

        # Empty / None
        assert rs.format_cwd_path("", max_chars=30) == ""
        assert rs.format_cwd_path(None, max_chars=30) != ""

    def test_top_right_cwd_standard_fits_col5(self) -> None:
        """Standard path renders in rounded CWD pill on top border with Tokens column and full bar."""
        pal = rs.Palette(True, use_unicode=True)
        lines = rs.format_statusline_lines(
            now_ts=1700000000.0,
            run_start_ts=1700000000.0 - 100.0,
            item_start_ts=1700000000.0 - 50.0,
            last_act_ts=1700000000.0 - 10.0,
            current_idx=8,
            total_items=8,
            setid="27heh-mit31",
            id6="91fig-cok22",
            cwd="~/repo/agent-workflows",
            pal=pal,
            use_unicode=True,
        )
        assert len(lines) == 5
        assert _T.visible_width(lines[0]) == 140
        # CWD badge appears in top border
        assert " ~/repo/agent-workflows " in rs._strip_ansi(lines[0])
        # Column 5 header has compact "Tok:" (not "Total")
        assert "Tok:" in lines[1]
        assert "Total" not in lines[1]
        # Progress bar fills column to 100%
        row2 = rs._strip_ansi(lines[2])
        assert "8/8[████████████████" in row2
        assert "]100%" in row2

    def test_top_right_cwd_leftward_bleeding_preserves_interior_columns(self) -> None:
        """Deep CWD renders cleanly in top border without distorting interior column widths."""
        pal = rs.Palette(True, use_unicode=True)
        deep_cwd = "/home/user/repos/agent-workflows/.aw/worktrees/statusbar-cwd-badge"
        lines = rs.format_statusline_lines(
            now_ts=1700000000.0,
            run_start_ts=1700000000.0 - 100.0,
            item_start_ts=1700000000.0 - 50.0,
            last_act_ts=1700000000.0 - 10.0,
            current_idx=8,
            total_items=8,
            setid="27heh-mit31",
            id6="91fig-cok22",
            cwd=deep_cwd,
            pal=pal,
            use_unicode=True,
            width=120,
        )
        assert len(lines) == 5
        widths = [_T.visible_width(line) for line in lines]
        assert widths == [120, 120, 120, 120, 120]
        # Interior rows keep 5 columns
        cols_l1 = lines[1].split("│")[1:-1]
        assert len(cols_l1) == 5
        assert sum(_T.visible_width(c) for c in cols_l1) + 6 == 120

    def test_option_a_run_id_bottom_center(self) -> None:
        """Full run_id is centered on top border with single-space framing; bottom holds tally and stop badge."""
        pal = rs.Palette(True, use_unicode=True)
        run_id = "run-20261014T004917Z-3785780"
        lines = rs.format_statusline_lines(
            now_ts=1700000000.0,
            run_start_ts=1700000000.0 - 100.0,
            item_start_ts=1700000000.0 - 50.0,
            last_act_ts=1700000000.0 - 10.0,
            current_idx=6,
            total_items=8,
            setid="27heh-mit31",
            id6="91fig-cok22",
            run_id=run_id,
            items_passed=6,
            items_failed=2,
            stop_level=1,
            pal=pal,
            use_unicode=True,
        )
        assert len(lines) == 5
        widths = [_T.visible_width(line) for line in lines]
        assert len(set(widths)) == 1
        top_plain = rs._strip_ansi(lines[0])
        bot_plain = rs._strip_ansi(lines[-1])
        # Full run_id centered on top border with space padding for double-click copy
        assert f" {run_id} " in top_plain
        # Tally at bottom left
        assert bot_plain.startswith("╰─[✓ 6 ok · ✗ 2 fail]")
        # Stop badge at bottom right
        assert bot_plain.endswith("─ ⏹ STOP: finish current ─╯")

    def test_run_id_has_single_space_padding_for_double_click_selection(self) -> None:
        """Top-border run_id always has single-space framing across Unicode/ASCII and lengths without truncation."""
        for use_unicode in (True, False):
            for run_id in (
                "run-20261014T004917Z-378578",  # 27 chars
                "run-20261014T004917Z-3785780",  # 28 chars
                "run-20261014T004917Z-12345678",  # 29 chars
                "run-20261014T004917Z-123456789012345",  # 36 chars (still untruncated!)
            ):
                pal = rs.Palette(True, use_unicode=use_unicode)
                lines = rs.format_statusline_lines(
                    now_ts=1700000000.0,
                    run_start_ts=1700000000.0 - 10.0,
                    item_start_ts=1700000000.0 - 5.0,
                    last_act_ts=1700000000.0 - 1.0,
                    current_idx=1,
                    total_items=2,
                    setid="27heh-mit31",
                    id6="91fig-cok22",
                    run_id=run_id,
                    pal=pal,
                    use_unicode=use_unicode,
                )
                widths = [_T.visible_width(line) for line in lines]
                assert len(set(widths)) == 1
                top_plain = rs._strip_ansi(lines[0])
                assert f" {run_id} " in top_plain
                assert f"  {run_id}" not in top_plain
                assert f"{run_id}  " not in top_plain

    def test_now_time_shares_muted_header_color(self) -> None:
        """Now: renders muted label with formatted HH:MM:SS clock in Col 0."""
        pal = rs.Palette(True, use_unicode=True)
        lines = rs.format_statusline_lines(
            now_ts=1700000000.0,
            run_start_ts=1700000000.0 - 100.0,
            item_start_ts=1700000000.0 - 50.0,
            last_act_ts=1700000000.0 - 10.0,
            current_idx=1,
            total_items=2,
            setid="27heh-mit31",
            id6="91fig-cok22",
            pal=pal,
            use_unicode=True,
        )
        col0_h = rs._strip_ansi(lines[1]).split("│")[1]
        t_str = time.strftime("%H:%M:%S", time.localtime(1700000000.0))
        assert f"Now:    {t_str}" in col0_h

    def test_statusline_reads_watchdog_timeout_and_elapsed_timers(self) -> None:
        """Statusline renders idle/limit Timeout and separate Elapsed vs Current timers."""
        import io as _io

        class _FakeWatchdog:
            timeout = 1800.0

            def remaining(self) -> float:
                return 1792.0

        buf = _io.StringIO()
        mono = time.monotonic()
        sl = rs.Statusline(
            pal=rs.Palette(False, use_unicode=True),
            stream=buf,
            run_start_mono=mono - 3725.0,
            watchdog=_FakeWatchdog(),
            setid="metastore",
            id6="33jud-pub66",
            current_idx=3,
            total_items=209,
        )
        sl._item_start_mono = mono - 568.0
        sl._last_activity = mono - 8.0
        sl.progress_source = "chat"
        rendered = sl.render_line().splitlines()
        assert len(rendered) == 5
        assert "Timeout:00:08/30:00" in rendered[1]
        assert "Elapsed:01:02:0" in rendered[2]
        assert "Current:00:09:2" in rendered[2]
        assert " chat " in rendered[2]
        assert "(chat)" not in rendered[2]

    def test_resolve_invocation_start_mono_preserves_script_start(self) -> None:
        """AW_INVOCATION_START_WALL restores elapsed script start across restarts."""
        from agent_workflows import runner_shared

        t0 = time.time() - 125.0
        now_m = time.monotonic()
        resolved = runner_shared.resolve_invocation_start_mono(
            {"AW_INVOCATION_START_WALL": repr(t0)}
        )
        elapsed = now_m - resolved
        assert 124.0 <= elapsed <= 127.0

    def test_make_badge_and_statusline_show_runner_when_model_is_none(self) -> None:
        """Top-border badge renders runner + explicit 'model not detected' when model is None."""
        for raw_runner, expected_label in (
            ("agy", "agy"),
            ("oc", "opencode"),
            ("kiro", "kiro"),
        ):
            for use_unicode in (True, False):
                sep = " › " if use_unicode else " > "
                c_badge, p_badge = rs.make_badge(
                    raw_runner, None, use_unicode=use_unicode, color=True
                )
                assert p_badge == f" {expected_label}{sep}model not detected "
                assert rs._strip_ansi(c_badge) == p_badge
                assert "\033[1;38;5;51m" in c_badge
                assert "\033[1;38;5;203mmodel not detected" in c_badge

        # Backlog graduation (action=plan) with model=None shows runner + 'model not detected' + run_id
        for width in (64, 100, 140):
            for use_unicode in (True, False):
                sep = " › " if use_unicode else " > "
                lines = rs.format_statusline_lines(
                    now_ts=1700000000.0,
                    run_start_ts=1700000000.0 - 100.0,
                    item_start_ts=1700000000.0 - 50.0,
                    last_act_ts=1700000000.0 - 5.0,
                    current_idx=0,
                    total_items=1,
                    setid="pubrun-scripts",
                    id6="21viy-far27",
                    action="plan",
                    artifact_kind="backlog",
                    runner="agy",
                    model=None,
                    run_id="run-20261206T151758Z-481270",
                    cwd="/tmp/demo-repo",
                    pal=rs.Palette(True, use_unicode=use_unicode),
                    use_unicode=use_unicode,
                    width=width,
                )
                top_plain = rs._strip_ansi(lines[0])
                assert " agy" in top_plain, f"width={width}: {top_plain!r}"
                if width >= 100:
                    assert f" agy{sep}model not detected " in top_plain
                assert "run-20261206T151758Z-481270" in top_plain
                widths = [_T.visible_width(line) for line in lines]
                assert len(set(widths)) == 1
                assert widths[0] == width

    def test_extract_stream_event_model_across_hosts(self) -> None:
        """extract_stream_event_model gleans model IDs from agy, opencode, and kiro JSONL events."""
        import json as _json

        assert (
            rs.extract_stream_event_model(
                {"event": "init", "init": {"model": "gemini-4-neon-high"}}
            )
            == "gemini-4-neon-high"
        )
        assert (
            rs.extract_stream_event_model(
                {"event": "step_update", "step_update": {"model": "gemini-4-neon-high"}}
            )
            == "gemini-4-neon-high"
        )
        assert (
            rs.extract_stream_event_model(
                _json.dumps(
                    {
                        "type": "step_finish",
                        "part": {
                            "providerID": "google",
                            "modelID": "gemini-3.8-flash",
                        },
                    }
                )
            )
            == "google/gemini-3.8-flash"
        )
        assert (
            rs.extract_stream_event_model(
                {
                    "info": {
                        "model": {
                            "providerID": "anthropic",
                            "modelID": "claude-opus-5.5",
                        }
                    }
                }
            )
            == "anthropic/claude-opus-5.5"
        )
        assert (
            rs.extract_stream_event_model(
                _json.dumps(
                    {"type": "session", "metadata": {"model": "claude-sonnet-4"}}
                )
            )
            == "claude-sonnet-4"
        )
        assert rs.extract_stream_event_model("not json") is None
        assert rs.extract_stream_event_model({}) is None

    def test_item_statusline_and_final_statusline_resolve_model_from_cost_attribution(
        self,
    ) -> None:
        """item_statusline and print_final_statusline fall back to cost_attribution.model."""
        import io as _io

        state = {
            "run_id": "run-20261206T151758Z-999999",
            "repo": "/tmp/demo-repo",
            "options": {
                "model": None,
                "output_mode": "clean",
                "cost_attribution": {
                    "model": "google/gemini-3.8-flash",
                    "model_source": "opencode.json",
                },
            },
            "queue": [
                {
                    "id6": "21viy-far27",
                    "setid": "pubrun-scripts",
                    "action": "plan",
                    "from_backlog": True,
                    "status": "running",
                }
            ],
        }
        item = state["queue"][0]
        buf = _io.StringIO()
        with rs.item_statusline(
            None,
            state,
            item,
            pal=rs.Palette(False, use_unicode=True),
            runner="opencode",
            stream=buf,
        ) as sl:
            assert sl.model == "google/gemini-3.8-flash"
            top_line = sl.render_line().splitlines()[0]
            assert "opencode › gemini-3.8-flash" in top_line

        final_buf = _io.StringIO()
        rs.print_final_statusline(
            state,
            None,
            pal=rs.Palette(False, use_unicode=True),
            runner="opencode",
            stream=final_buf,
            width=120,
        )
        final_top = final_buf.getvalue().splitlines()[0]
        assert "opencode › gemini-3.8-flash" in final_top
