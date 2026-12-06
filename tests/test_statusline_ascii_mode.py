"""Regression guard asserting ASCII-mode purity, visible width parity, and boundary preservation.

Spec 40guz-bip54 Section 9.4 contract: guaranteed single-byte alignment in ASCII mode.
Validates IPD 82boy-hif29 (E-01 through E-05).
"""

from __future__ import annotations

import io
import time
import pytest

from agent_workflows import term as _T
from agent_workflows.render_stream import (
    Palette,
    Statusline,
    format_progress_bar,
    format_statusline_lines,
)


class TestStatuslineAsciiModePurity:
    """Assert ASCII-mode purity, width parity, and boundary properties across renderer and class."""

    def test_format_statusline_lines_ascii_purity_swept_states(self) -> None:
        """Level 1 (renderer): format_statusline_lines under use_unicode=False emits only ASCII across all 16 swept states."""
        swept_states = [
            (0, 0),  # degenerate zero total
            (0, 10),  # un-started run (0/N)
            (1, 10),  # started run
            (3, 10),  # fractional eighth state
            (5, 10),  # mid state
            (10, 10),  # completed run (N/N)
            (3, 80),  # fractional eighths on wider total
            (79, 80),  # 99% boundary
        ]
        failures = []
        for enabled in [False, True]:
            for cur, tot in swept_states:
                case_id = f"enabled={enabled}_cur={cur}_tot={tot}"
                pal = Palette(enabled, use_unicode=False)
                lines = format_statusline_lines(
                    now_ts=1700000000.0,
                    run_start_ts=1700000000.0,
                    item_start_ts=1700000000.0,
                    last_act_ts=1700000000.0,
                    current_idx=cur,
                    total_items=tot,
                    setid="statuscov",
                    id6="82boy-hif29",
                    pal=pal,
                    use_unicode=False,
                )
                if len(lines) != 5:
                    failures.append(
                        f"[{case_id}] Expected 5 lines, got {len(lines)} (why: statusline box height invariant)"
                    )
                    continue
                for i, line in enumerate(lines):
                    non_ascii = [c for c in line if ord(c) >= 128]
                    if non_ascii:
                        failures.append(
                            f"[{case_id}] Line {i} contains non-ASCII: {non_ascii} (why: ascii mode purity invariant)"
                        )
                widths = {_T.visible_width(line) for line in lines}
                if len(widths) != 1:
                    failures.append(
                        f"[{case_id}] Non-uniform visible width across 5 lines: {widths} (why: uniform visible width invariant)"
                    )

        if failures:
            pytest.fail(
                f"{len(failures)} renderer ascii purity combination(s) failed:\n"
                + "\n".join(failures)
            )

    def test_statusline_class_ascii_purity_swept_states(self) -> None:
        """Level 2 (class): Statusline with a use_unicode=False palette forwards ASCII mode across all 16 swept states."""
        swept_states = [
            (0, 0),
            (0, 10),
            (1, 10),
            (3, 10),
            (5, 10),
            (10, 10),
            (3, 80),
            (79, 80),
        ]
        failures = []
        for enabled in [False, True]:
            for cur, tot in swept_states:
                case_id = f"enabled={enabled}_cur={cur}_tot={tot}"
                pal = Palette(enabled, use_unicode=False)
                sl = Statusline(
                    pal=pal,
                    stream=io.StringIO(),
                    current_idx=cur,
                    total_items=tot,
                    setid="statuscov",
                    id6="82boy-hif29",
                    run_start_mono=time.monotonic(),
                )
                box = sl.render_line()
                lines = box.splitlines()
                if len(lines) != 5:
                    failures.append(
                        f"[{case_id}] Expected 5 lines in rendered statusline, got {len(lines)} (why: statusline box height invariant)"
                    )
                    continue
                for i, line in enumerate(lines):
                    non_ascii = [c for c in line if ord(c) >= 128]
                    if non_ascii:
                        failures.append(
                            f"[{case_id}] Statusline line {i} contains non-ASCII: {non_ascii} (why: ascii mode purity invariant)"
                        )
                widths = {_T.visible_width(line) for line in lines}
                if len(widths) != 1:
                    failures.append(
                        f"[{case_id}] Expected uniform visible width across 5 statusline lines, got {widths} (why: uniform visible width invariant)"
                    )

        if failures:
            pytest.fail(
                f"{len(failures)} class ascii purity combination(s) failed:\n"
                + "\n".join(failures)
            )

    def test_statusline_explicit_use_unicode_override(self) -> None:
        """Statusline constructor honors explicit use_unicode parameter override."""
        pal = Palette(True, use_unicode=True)
        sl = Statusline(
            pal=pal,
            stream=io.StringIO(),
            current_idx=3,
            total_items=10,
            setid="statuscov",
            id6="82boy-hif29",
            use_unicode=False,
        )
        box = sl.render_line()
        non_ascii = [c for c in box if ord(c) >= 128]
        assert (
            not non_ascii
        ), f"Expected pure ASCII with use_unicode=False override, got: {non_ascii}"

    @pytest.mark.parametrize(
        ("cur", "tot"),
        [
            (0, 0),
            (0, 10),
            (1, 10),
            (3, 10),
            (5, 10),
            (10, 10),
            (3, 80),
            (79, 80),
            (80, 80),
        ],
    )
    def test_progress_bar_visible_width_parity_and_ascii_purity(
        self, cur: int, tot: int
    ) -> None:
        """ASCII progress bar matches Unicode progress bar visible width at all swept states."""
        u_bar = format_progress_bar(cur, tot, width=10, use_unicode=True)
        a_bar = format_progress_bar(cur, tot, width=10, use_unicode=False)
        # ASCII purity
        non_ascii = [c for c in a_bar if ord(c) >= 128]
        assert (
            not non_ascii
        ), f"ASCII bar for cur={cur}, tot={tot} contains non-ASCII: {non_ascii}"
        # Width parity
        u_width = _T.visible_width(u_bar)
        a_width = _T.visible_width(a_bar)
        assert (
            a_width == u_width
        ), f"Width mismatch for ({cur}/{tot}): ascii width {a_width} != unicode width {u_width}"

    def test_progress_bar_boundary_distinguishability(self) -> None:
        """Boundary preservation (F-12): started != unstarted (1/80 != 0/80) and incomplete != complete (79/80 != 80/80)."""
        b0 = format_progress_bar(0, 80, width=10, use_unicode=False)
        b1 = format_progress_bar(1, 80, width=10, use_unicode=False)
        b79 = format_progress_bar(79, 80, width=10, use_unicode=False)
        b80 = format_progress_bar(80, 80, width=10, use_unicode=False)

        assert (
            b1 != b0
        ), f"Boundary collision: started run (1/80: '{b1}') must differ from unstarted (0/80: '{b0}')"
        assert (
            b79 != b80
        ), f"Boundary collision: incomplete run (79/80: '{b79}') must differ from complete (80/80: '{b80}')"
