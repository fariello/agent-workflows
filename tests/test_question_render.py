# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Behavioral tests for ``agent_workflows.question_render`` (spec ``95cah-bic45`` R-05 / AC-04)."""

from __future__ import annotations

import copy
import io
import os
from typing import Any
from unittest import mock


from agent_workflows import question_render, term


class _FakeStream(io.StringIO):
    """Fake text stream with controllable TTY and encoding attributes."""

    def __init__(self, *, is_tty: bool = False, encoding: str = "utf-8") -> None:
        super().__init__()
        self._is_tty = is_tty
        self._encoding = encoding

    def isatty(self) -> bool:
        return self._is_tty

    @property
    def encoding(self) -> str:
        return self._encoding


def _base_choice_question() -> dict[str, Any]:
    return {
        "schema": "aw.question/v2",
        "qid": "OQ-01",
        "artifact_id": "41yev-hew25",
        "set_id": "runneroq",
        "question_kind": "choice",
        "subject_and_purpose": (
            "This plan updates runner question prompts. Choose the cache backend for "
            "storing session state across restarts."
        ),
        "evidence": [
            "agent_workflows/cache.py currently keeps session state in memory only.",
            "Benchmarks measured 12 ms median read latency on local SQLite.",
        ],
        "options": [
            {
                "label": "SQLite file cache",
                "description": "Persists across restarts with zero external services.",
            },
            {
                "label": "In-memory dictionary",
                "description": "Fastest access, but state resets on every restart.",
            },
        ],
        "recommendation": {
            "option": 1,
            "reason": "Persists state without adding an external daemon.",
            "strength": "strong",
        },
        "uncertainty": "Concurrent write contention above 16 lanes is unmeasured.",
        "blocking": True,
        "allow_free_text": True,
    }


def _assert_box_geometry(box: str, expected_width: int, *, context: str = "") -> None:
    """Assert every row has exact ``term.visible_width == expected_width`` and zero raw tabs."""
    rows = box.splitlines()
    assert rows, f"empty box output ({context})"
    bad_rows: list[str] = []
    for idx, row in enumerate(rows, 1):
        if "\t" in row:
            bad_rows.append(f"row {idx} contains raw tab: {row!r}")
        vw = term.visible_width(row)
        if vw != expected_width:
            bad_rows.append(
                f"row {idx} visible_width={vw} != expected {expected_width}: {row!r}"
            )
    assert not bad_rows, f"box geometry errors ({context}):\n" + "\n".join(bad_rows)


def _q_with(**overrides: Any) -> dict[str, Any]:
    q = _base_choice_question()
    q.update(overrides)
    return q


def test_full_choice_question_layout_and_section_order() -> None:
    """R-05 full choice layout: sections appear in exact order with aligned Unicode borders.

    Kept separate from the matrix table because it asserts full top-to-bottom section ordering
    and prints one rendered box for reviewer inspection under pytest -s.
    """
    stream = _FakeStream(is_tty=False, encoding="utf-8")
    with mock.patch.dict(
        os.environ, {"NO_COLOR": "1", "TERM": "xterm-256color"}, clear=False
    ):
        os.environ.pop("FORCE_COLOR", None)
        os.environ.pop("AW_ASCII_ONLY", None)
        os.environ.pop("FORCE_ASCII", None)
        box = question_render.render_question_box(
            _base_choice_question(),
            position=3,
            total=4,
            stream=stream,
            width=100,
        )

    print("\n" + box)
    _assert_box_geometry(box, 100, context="full choice layout")

    assert "\033[" not in box
    assert "[g-" not in box

    rows = box.splitlines()
    assert rows[0].startswith(
        "╭─ Question 3 of 4: Set: runneroq ID: 41yev-hew25 QID: OQ-01 ─"
    )
    assert rows[0].endswith("╮")
    assert rows[-1].startswith("╰") and rows[-1].endswith("╯")

    order_markers = [
        "│ Subject and purpose:",
        "├─ Evidence ─",
        "│ - agent_workflows/cache.py",
        "├─ Options ─",
        "│ Option 1: SQLite file cache",
        "│     Persists across restarts",
        "│ Option 2: In-memory dictionary",
        "│     Fastest access",
        "├─ Recommendation (strong) ─",
        "│ Choose Option 1: SQLite file cache. Persists state without adding an external daemon.",
        "├─ Uncertainty ─",
        "│ Concurrent write contention above 16 lanes is unmeasured.",
    ]
    positions = [box.index(marker) for marker in order_markers]
    assert positions == sorted(positions), f"sections out of order: {positions}"


# Table-driven layout/wrapping/sanitization matrix (GUIDING_PRINCIPLES.md P16: case-first, trailing why).
# Row columns: (case, question, kwargs, expected_width, must_contain, must_not_contain, why)
_RENDER_MATRIX: tuple[
    tuple[
        str, dict[str, Any], dict[str, Any], int, tuple[str, ...], tuple[str, ...], str
    ],
    ...,
] = (
    (
        "free-text-omits-options",
        _q_with(
            question_kind="free_text",
            options=[],
            recommendation=None,
            recommendation_strength="none",
            recommendation_absence_reason="Release headline is an editorial choice.",
            uncertainty=None,
        ),
        {"position": 1, "total": 2, "width": 88},
        88,
        (
            "Question 1 of 2: Set: runneroq ID: 41yev-hew25 QID: OQ-01",
            "├─ Evidence ─",
            "├─ Recommendation (none) ─",
            "Release headline is an editorial choice.",
        ),
        ("├─ Options ─", "Option 1:", "├─ Uncertainty ─", "[g-"),
        "free_text questions must omit the Options divider and show Recommendation (none) with absence reason",
    ),
    (
        "recommendation-by-label-str",
        _q_with(
            recommendation={
                "option": "In-memory dictionary",
                "reason": "Zero disk writes are needed in ephemeral CI runs.",
                "strength": "medium",
            }
        ),
        {"position": 1, "total": 1, "width": 96},
        96,
        (
            "├─ Recommendation (medium) ─",
            "Choose Option 2: In-memory dictionary. Zero disk writes are needed in ephemeral CI runs.",
        ),
        ("Choose Choose",),
        "string recommendation.option matching an option label resolves its 1-based option number",
    ),
    (
        "recommendation-choose-already-names-option",
        _q_with(
            recommendation={
                "option": 1,
                "reason": "Choose Option 1: SQLite file cache because it needs no external service.",
                "strength": "very strong",
            }
        ),
        {"position": 1, "total": 1, "width": 100},
        100,
        (
            "├─ Recommendation (very strong) ─",
            "Choose Option 1: SQLite file cache because it needs no external service.",
        ),
        ("Choose Option 1: SQLite file cache. Choose", "Choose Choose"),
        "reason starting with Choose naming the option must be used directly without doubling Choose",
    ),
    (
        "recommendation-choose-prefix-stripped-when-not-naming-option",
        _q_with(
            recommendation={
                "option": 1,
                "reason": "Choose the local file store for simplicity.",
                "strength": "weak",
            }
        ),
        {"position": 1, "total": 1, "width": 100},
        100,
        (
            "├─ Recommendation (weak) ─",
            "Choose Option 1: SQLite file cache. the local file store for simplicity.",
        ),
        ("Choose Choose", "Choose Option 1: SQLite file cache. Choose"),
        "leading Choose without naming the option must be stripped so Choose is never doubled",
    ),
    (
        "recommendation-null-and-empty-evidence",
        _q_with(
            evidence=[],
            evidence_none_reason="No prior cache benchmarks exist in this repository.",
            recommendation=None,
            recommendation_strength="none",
            recommendation_absence_reason="Both backends trade off latency against persistence equally.",
            uncertainty=None,
        ),
        {"position": 2, "total": 5, "width": 92},
        92,
        (
            "No prior cache benchmarks exist in this repository.",
            "├─ Recommendation (none) ─",
            "Both backends trade off latency against persistence equally.",
        ),
        ("│ - ", "├─ Uncertainty ─"),
        "empty evidence must print evidence_none_reason without a bullet, and null recommendation must show none",
    ),
    (
        "uncertainty-whitespace-omitted",
        _q_with(uncertainty="   \n\t  "),
        {"position": 1, "total": 1, "width": 84},
        84,
        ("├─ Recommendation (strong) ─",),
        ("├─ Uncertainty ─",),
        "whitespace-only uncertainty must omit the Uncertainty divider completely",
    ),
    (
        "standalone-set-id-none-and-legacy-fallback-keys",
        {
            "schema": "aw.question/v2",
            "question_id": "01-abc123-a1-q1",
            "artifact_id6": "abc123",
            "set_id": "",
            "question_kind": "free_text",
            "subject_and_purpose": "Standalone plan decision.",
            "evidence": ["README.md"],
            "options": [],
            "recommendation": None,
            "recommendation_strength": "none",
            "recommendation_absence_reason": "Maintainer choice.",
            "uncertainty": None,
        },
        {"position": 1, "total": 1, "width": 90},
        90,
        ("Question 1 of 1: Set: none ID: abc123 QID: 01-abc123-a1-q1",),
        ("Set:  ",),
        "empty set_id displays as none and artifact_id6/question_id fallbacks are read",
    ),
    (
        "grouped-three-items-affects-row",
        _base_choice_question(),
        {
            "position": 1,
            "total": 1,
            "width": 100,
            "affects": [
                "runneroq/26mew-ziv99 (Schema validator)",
                "runneroq/41vow-paz55 (Inbox v2)",
                "none/abc123",
            ],
        },
        100,
        (
            "Affects 3 items: runneroq/26mew-ziv99 (Schema validator),",
            "runneroq/41vow-paz55 (Inbox v2),",
            "none/abc123",
        ),
        ("[g-",),
        "multi-member groups display Affects K items at the top of the box body",
    ),
    (
        "header-overflow-at-72-columns",
        _q_with(
            set_id="runneroq",
            artifact_id="41yev-hew25",
            qid="05-41yev-hew25-a12-very-long-run-scoped-question-identifier",
        ),
        {"position": 2, "total": 10, "width": 72},
        72,
        (
            "╭─ Question 2 of 10 ─",
            "Set: runneroq ID: 41yev-hew25",
            "05-41yev-hew25-a12-very-long-run-scoped-question-identifier",
        ),
        (),
        "long header at 72 columns keeps only Question N of M on top border and wraps metadata in body",
    ),
    (
        "width-clamped-below-72",
        _base_choice_question(),
        {"position": 1, "total": 1, "width": 40},
        72,
        ("Question 1 of 1", "Subject and purpose:"),
        (),
        "widths below 72 must clamp up to 72 columns",
    ),
    (
        "width-clamped-above-120",
        _base_choice_question(),
        {"position": 1, "total": 1, "width": 200},
        120,
        ("Question 1 of 1", "Subject and purpose:"),
        (),
        "widths above 120 must clamp down to 120 columns",
    ),
    (
        "embedded-newlines-and-tabs-sanitized",
        _q_with(
            set_id="run\tner\noq",
            artifact_id="41yev\n-hew25",
            qid="OQ\t-01\n",
            subject_and_purpose="First line\twith tab.\nSecond line after newline.",
            evidence=["Item one\tcolumn\nsecond line of evidence item"],
        ),
        {"position": 1, "total": 1, "width": 88},
        88,
        (
            "Set: run ner oq ID: 41yev -hew25 QID: OQ -01",
            "First line",
            "Second line after newline.",
            "second line of evidence item",
        ),
        ("\t",),
        "header metadata collapses newlines/tabs to spaces and body splits newlines with zero raw tabs",
    ),
    (
        "ansi-and-control-chars-stripped",
        _q_with(
            set_id="\x1b[31mrunneroq\x1b[0m\x07",
            subject_and_purpose="\x1b[31mDanger\x1b[0m\x00\x07: choose safe mode\x1f.",
            evidence=["\x1b[32mchecked.py\x1b[0m\x01 line 10"],
            uncertainty="\x1b[33mUnknown\x1b[0m\x08 load",
        ),
        {
            "position": 1,
            "total": 1,
            "width": 90,
            "affects": ["\x1b[31mrunneroq/a1\x1b[0m\x07", "runneroq/a2\x00"],
        },
        90,
        (
            "Set: runneroq ID: 41yev-hew25",
            "Affects 2 items: runneroq/a1, runneroq/a2",
            "Danger: choose safe mode.",
            "checked.py line 10",
            "Unknown load",
        ),
        ("\x1b", "\x00", "\x07", "\x01", "\x08", "\x1f"),
        "ANSI escape sequences and disallowed control characters must be stripped from all fields",
    ),
    (
        "cjk-and-overlong-word-visible-width-alignment",
        _q_with(
            subject_and_purpose=(
                "日本語のテスト説明文です。ワイド文字の幅を正しく計算して右枠線を揃える必要があります。"
                " https://example.invalid/" + "a" * 80
            ),
            evidence=["漢字とかなが混在する証拠テキスト" * 4],
        ),
        {"position": 1, "total": 1, "width": 72},
        72,
        ("日本語のテスト説明文です", "https://example.invalid/"),
        (),
        "CJK double-width text and overlong single words must wrap by visible_width without breaking borders",
    ),
)


def test_render_question_box_layout_matrix() -> None:
    """Table-driven accumulate test for R-05 layout, wrapping, clamping, and sanitization."""
    failures: list[str] = []
    stream = _FakeStream(is_tty=False, encoding="utf-8")

    with mock.patch.dict(
        os.environ, {"NO_COLOR": "1", "TERM": "xterm-256color"}, clear=False
    ):
        os.environ.pop("FORCE_COLOR", None)
        os.environ.pop("AW_ASCII_ONLY", None)
        os.environ.pop("FORCE_ASCII", None)

        for (
            case,
            question,
            kwargs,
            expected_width,
            must_have,
            must_not_have,
            why,
        ) in _RENDER_MATRIX:
            box = question_render.render_question_box(
                copy.deepcopy(question), stream=stream, **kwargs
            )
            rows = box.splitlines()
            for idx, row in enumerate(rows, 1):
                if "\t" in row:
                    failures.append(
                        f"[{case}] row {idx} has raw tab ({row!r}); this row exists because: {why}"
                    )
                vw = term.visible_width(row)
                if vw != expected_width:
                    failures.append(
                        f"[{case}] row {idx} visible_width={vw} != {expected_width} ({row!r}); "
                        f"this row exists because: {why}"
                    )
            for needle in must_have:
                if needle not in box:
                    failures.append(
                        f"[{case}] missing {needle!r} in box; this row exists because: {why}"
                    )
            for forbidden in must_not_have:
                if forbidden in box:
                    failures.append(
                        f"[{case}] unexpected {forbidden!r} in box; this row exists because: {why}"
                    )

    assert not failures, (
        f"{len(failures)} failure(s) across {len(_RENDER_MATRIX)} layout rows:\n"
        + "\n".join(failures)
    )


def test_render_question_box_default_terminal_width_fallback() -> None:
    """When width=None, box width reads shutil.get_terminal_size and clamps to [72, 120].

    Kept separate because it patches shutil.get_terminal_size directly.
    """
    stream = _FakeStream(is_tty=False, encoding="utf-8")
    with (
        mock.patch.dict(os.environ, {"NO_COLOR": "1"}, clear=False),
        mock.patch(
            "agent_workflows.question_render.shutil.get_terminal_size",
            return_value=os.terminal_size((98, 24)),
        ),
    ):
        os.environ.pop("FORCE_COLOR", None)
        os.environ.pop("AW_ASCII_ONLY", None)
        os.environ.pop("FORCE_ASCII", None)
        box = question_render.render_question_box(
            _base_choice_question(), position=1, total=1, stream=stream
        )
    _assert_box_geometry(box, 98, context="default terminal size 98")


# Table-driven color and Unicode/ASCII fallback matrix (V-02).
# Row columns: (case, is_tty, encoding, env_overrides, expect_bold, expect_ascii, why)
_CAPABILITY_MATRIX: tuple[
    tuple[str, bool, str, dict[str, str | None], bool, bool, str], ...
] = (
    (
        "tty-xterm-color-and-unicode",
        True,
        "utf-8",
        {
            "TERM": "xterm-256color",
            "NO_COLOR": None,
            "FORCE_COLOR": None,
            "AW_ASCII_ONLY": None,
            "FORCE_ASCII": None,
        },
        True,
        False,
        "a UTF-8 TTY with xterm-256color enables bold styling and Unicode borders",
    ),
    (
        "non-tty-force-color-1",
        False,
        "utf-8",
        {
            "TERM": "xterm-256color",
            "NO_COLOR": None,
            "FORCE_COLOR": "1",
            "AW_ASCII_ONLY": None,
            "FORCE_ASCII": None,
        },
        True,
        False,
        "FORCE_COLOR=1 enables bold styling even on a non-TTY stream",
    ),
    (
        "tty-no-color-1",
        True,
        "utf-8",
        {
            "TERM": "xterm-256color",
            "NO_COLOR": "1",
            "FORCE_COLOR": None,
            "AW_ASCII_ONLY": None,
            "FORCE_ASCII": None,
        },
        False,
        False,
        "NO_COLOR=1 disables all ANSI escapes on a TTY",
    ),
    (
        "tty-term-dumb",
        True,
        "utf-8",
        {
            "TERM": "dumb",
            "NO_COLOR": None,
            "FORCE_COLOR": None,
            "AW_ASCII_ONLY": None,
            "FORCE_ASCII": None,
        },
        False,
        False,
        "TERM=dumb disables all ANSI escapes",
    ),
    (
        "non-tty-plain",
        False,
        "utf-8",
        {
            "TERM": "xterm-256color",
            "NO_COLOR": None,
            "FORCE_COLOR": None,
            "AW_ASCII_ONLY": None,
            "FORCE_ASCII": None,
        },
        False,
        False,
        "non-TTY stream without FORCE_COLOR emits zero ANSI escapes",
    ),
    (
        "ascii-stream-encoding",
        False,
        "ascii",
        {
            "TERM": "xterm-256color",
            "NO_COLOR": None,
            "FORCE_COLOR": None,
            "AW_ASCII_ONLY": None,
            "FORCE_ASCII": None,
        },
        False,
        True,
        "an ascii-encoded stream falls back to +, -, | borders",
    ),
    (
        "latin1-stream-encoding-cannot-encode-box",
        False,
        "latin-1",
        {
            "TERM": "xterm-256color",
            "NO_COLOR": None,
            "FORCE_COLOR": None,
            "AW_ASCII_ONLY": None,
            "FORCE_ASCII": None,
        },
        False,
        True,
        "a latin-1 stream cannot encode Unicode box chars and must fall back to ASCII via str.encode check",
    ),
    (
        "aw-ascii-only-env",
        True,
        "utf-8",
        {
            "TERM": "xterm-256color",
            "NO_COLOR": "1",
            "FORCE_COLOR": None,
            "AW_ASCII_ONLY": "1",
            "FORCE_ASCII": None,
        },
        False,
        True,
        "AW_ASCII_ONLY=1 forces ASCII borders even on a UTF-8 stream",
    ),
)


def test_render_question_box_color_and_encoding_matrix() -> None:
    """Table-driven accumulate test for V-02 color policy and ASCII encoding fallbacks."""
    failures: list[str] = []
    q = _base_choice_question()
    prev_override = term.get_color_override()
    term.set_color_override(None)
    try:
        for (
            case,
            is_tty,
            encoding,
            env_overrides,
            expect_bold,
            expect_ascii,
            why,
        ) in _CAPABILITY_MATRIX:
            stream = _FakeStream(is_tty=is_tty, encoding=encoding)
            patched_env = dict(os.environ)
            for k, v in env_overrides.items():
                if v is None:
                    patched_env.pop(k, None)
                else:
                    patched_env[k] = v

            with (
                mock.patch.dict(os.environ, patched_env, clear=True),
                mock.patch(
                    "agent_workflows.term._configured_color_depth",
                    return_value=None,
                ),
            ):
                box = question_render.render_question_box(
                    q, position=1, total=2, stream=stream, width=90
                )

            rows = box.splitlines()
            for idx, row in enumerate(rows, 1):
                if "\t" in row:
                    failures.append(
                        f"[{case}] row {idx} has raw tab; this row exists because: {why}"
                    )
                vw = term.visible_width(row)
                if vw != 90:
                    failures.append(
                        f"[{case}] row {idx} visible_width={vw} != 90 ({row!r}); "
                        f"this row exists because: {why}"
                    )

            has_ansi = "\033[" in box
            if expect_bold:
                if "\033[1mSubject and purpose:\033[0m" not in box:
                    failures.append(
                        f"[{case}] missing bold Subject and purpose; this row exists because: {why}"
                    )
                if "\033[1mOption 1:\033[0m" not in box:
                    failures.append(
                        f"[{case}] missing bold Option 1; this row exists because: {why}"
                    )
            else:
                if has_ansi:
                    failures.append(
                        f"[{case}] unexpected ANSI escape in plain mode; this row exists because: {why}"
                    )

            plain_rows = [term.strip_ansi(row) for row in rows]
            if expect_ascii:
                if not (
                    plain_rows[0].startswith("+- ") and plain_rows[0].endswith("+")
                ):
                    failures.append(
                        f"[{case}] expected ASCII top border, got {rows[0]!r}; this row exists because: {why}"
                    )
                if not any(
                    r.startswith("| ") and r.endswith(" |") for r in plain_rows[1:-1]
                ):
                    failures.append(
                        f"[{case}] expected ASCII vertical bars; this row exists because: {why}"
                    )
                if any(ch in box for ch in "╭─╮│├┤╰╯"):
                    failures.append(
                        f"[{case}] Unicode box char leaked in ASCII mode; this row exists because: {why}"
                    )
            else:
                if not (plain_rows[0].startswith("╭─") and plain_rows[0].endswith("╮")):
                    failures.append(
                        f"[{case}] expected Unicode top border, got {rows[0]!r}; this row exists because: {why}"
                    )
    finally:
        term.set_color_override(prev_override)

    assert not failures, (
        f"{len(failures)} failure(s) across {len(_CAPABILITY_MATRIX)} capability rows:\n"
        + "\n".join(failures)
    )


def test_colored_question_borders_and_capped_section_headings() -> None:
    q = _base_choice_question()
    stream = _FakeStream(is_tty=True)
    for depth in (term.DEPTH_256, term.DEPTH_16):
        with (
            mock.patch.dict(os.environ, {"TERM": "xterm-256color"}, clear=True),
            mock.patch(
                "agent_workflows.term._configured_color_depth", return_value=depth
            ),
        ):
            box = question_render.render_question_box(
                q, position=1, total=1, stream=stream, width=72
            )
        _assert_box_geometry(box, 72, context=depth)
        rows = box.splitlines()
        assert rows[0].startswith("\x1b[")
        assert "\x1b[" in rows[-1]
        assert any(
            row.startswith("\x1b[") and "Subject and purpose:" in row for row in rows
        )
        for heading in (
            "Evidence",
            "Options",
            "Recommendation (strong)",
            "Uncertainty",
        ):
            row = next(row for row in rows if heading in row and "\ue0b6" in row)
            assert f"\ue0b6 {heading} \ue0b4" in term.strip_ansi(row)
            expected_background = "\x1b[48;5;" if depth == term.DEPTH_256 else "\x1b[4"
            assert expected_background in row


def test_colored_box_falls_back_when_stream_cannot_encode_pills() -> None:
    # Big5 can encode these box-drawing characters but not the pill glyphs.
    stream = _FakeStream(is_tty=True, encoding="big5")
    with (
        mock.patch.dict(os.environ, {"TERM": "xterm-256color"}, clear=True),
        mock.patch(
            "agent_workflows.term._configured_color_depth", return_value=term.DEPTH_256
        ),
    ):
        box = question_render.render_question_box(
            _base_choice_question(), position=1, total=1, stream=stream, width=72
        )
    _assert_box_geometry(box, 72)
    assert "\ue0b6" not in box and "\ue0b4" not in box
    assert "├─ Evidence ─" in term.strip_ansi(box)
    box.encode("big5")


# Table-driven answer hint matrix (V-02).
# Row columns: (case, kwargs, expected, why)
_HINT_MATRIX: tuple[tuple[str, dict[str, Any], str, str], ...] = (
    (
        "choice-free-text-no-timeout",
        {"allow_free_text": True, "timeout": None, "has_options": True},
        "Enter an option number, or type a free-text answer (a decision, a question, or a request for more context).",
        "choice question with free text allowed and no timeout names option numbers and all free-text reply types",
    ),
    (
        "choice-strict-no-timeout",
        {"allow_free_text": False, "timeout": None, "has_options": True},
        "Enter an option number.",
        "choice question with allow_free_text=False asks only for an option number",
    ),
    (
        "free-text-no-options",
        {"allow_free_text": True, "timeout": None, "has_options": False},
        "Type a free-text answer (a decision, a question, or a request for more context).",
        "free-text question omits option-number guidance and states decision, question, or more context",
    ),
    (
        "choice-with-timeout",
        {"allow_free_text": True, "timeout": 300.0, "has_options": True},
        "Enter an option number, or type a free-text answer (a decision, a question, or a request for more context). This prompt times out after 300s.",
        "positive timeout appends exact rounded-second timeout suffix",
    ),
    (
        "free-text-with-fractional-timeout",
        {"allow_free_text": True, "timeout": 12.6, "has_options": False},
        "Type a free-text answer (a decision, a question, or a request for more context). This prompt times out after 13s.",
        "fractional timeout rounds to integer seconds",
    ),
    (
        "zero-timeout-omits-suffix",
        {"allow_free_text": False, "timeout": 0.0, "has_options": True},
        "Enter an option number.",
        "non-positive timeout must not append timeout suffix",
    ),
)


def test_render_answer_hint_matrix() -> None:
    """Table-driven accumulate test for ``render_answer_hint`` across all modes."""
    failures: list[str] = []
    for case, kwargs, expected, why in _HINT_MATRIX:
        got = question_render.render_answer_hint(**kwargs)
        if got != expected:
            failures.append(
                f"[{case}] got {got!r} != expected {expected!r}; this row exists because: {why}"
            )
    assert not failures, (
        f"{len(failures)} failure(s) across {len(_HINT_MATRIX)} hint rows:\n"
        + "\n".join(failures)
    )


# Table-driven timeout notice matrix (V-02).
# Row columns: (case, seconds, run_id, expected, why)
_TIMEOUT_MATRIX: tuple[tuple[str, float, str | None, str, str], ...] = (
    (
        "with-run-id",
        300.0,
        "run-20261206T192153Z-3938720",
        "Question prompt timed out after 300s; the question stays parked. Answer it later with: aw runs answer run-20261206T192153Z-3938720.",
        "drain timeout notice includes the run_id in the aw runs answer command",
    ),
    (
        "without-run-id-none",
        60.0,
        None,
        "Question prompt timed out after 60s; the question stays parked. Answer it later with: aw runs answer.",
        "preflight timeout notice omits run_id when run_id is None",
    ),
    (
        "without-run-id-empty",
        45.4,
        "",
        "Question prompt timed out after 45s; the question stays parked. Answer it later with: aw runs answer.",
        "empty run_id omits run_id argument and rounds seconds",
    ),
)


def test_render_timeout_notice_matrix() -> None:
    """Table-driven accumulate test for ``render_timeout_notice`` with and without ``run_id``."""
    failures: list[str] = []
    for case, seconds, run_id, expected, why in _TIMEOUT_MATRIX:
        got = question_render.render_timeout_notice(seconds, run_id=run_id)
        if got != expected:
            failures.append(
                f"[{case}] got {got!r} != expected {expected!r}; this row exists because: {why}"
            )
    assert not failures, (
        f"{len(failures)} failure(s) across {len(_TIMEOUT_MATRIX)} timeout-notice rows:\n"
        + "\n".join(failures)
    )


# Table-driven plain-language artifact type mapping matrix (82wat-baz56 E-01/E-02).
# Row columns: (case, raw_type, expected, why)
_ARTIFACT_TYPE_MATRIX: tuple[tuple[str, Any, str, str], ...] = (
    ("ipd-lower", "ipd", "plan", "ipd maps to plain-language plan"),
    ("ipd-upper", "IPD", "plan", "mapping is case-insensitive"),
    ("spec-mixed", "Spec", "spec", "spec maps to spec"),
    (
        "backlog-upper",
        "BACKLOG",
        "backlog item",
        "backlog maps to plain-language backlog item",
    ),
    ("research-lower", "research", "research", "research maps to research"),
    ("release-lower", "release", "release", "release maps to release"),
    (
        "custom-passthrough",
        "runbook",
        "runbook",
        "unknown non-empty type passes through unchanged",
    ),
    ("empty-blank", "   ", "", "blank type returns empty string"),
    ("none-value", None, "", "None returns empty string"),
)


def test_format_artifact_type_label_matrix() -> None:
    """Table-driven accumulate test for case-insensitive plain-language artifact type mapping."""
    failures: list[str] = []
    for case, raw_type, expected, why in _ARTIFACT_TYPE_MATRIX:
        got = question_render.format_artifact_type_label(raw_type)
        if got != expected:
            failures.append(
                f"[{case}] got {got!r} != expected {expected!r}; this row exists because: {why}"
            )
    assert not failures, (
        f"{len(failures)} failure(s) across {len(_ARTIFACT_TYPE_MATRIX)} artifact-type rows:\n"
        + "\n".join(failures)
    )


# Table-driven artifact_contexts rendering matrix (82wat-baz56 E-02 / 14maq-vav20 R2).
# Row columns: (case, kwargs, expected_width, must_contain, must_not_contain, why)
_ARTIFACT_CONTEXT_MATRIX: tuple[
    tuple[str, dict[str, Any], int, tuple[str, ...], tuple[str, ...], str], ...
] = (
    (
        "single-plan-full-context",
        {
            "position": 1,
            "total": 1,
            "width": 100,
            "affects": ["runneroq/41yev-hew25 (Should be superseded)"],
            "artifact_contexts": [
                {
                    "set_id": "runneroq",
                    "artifact_id": "41yev-hew25",
                    "title": "Runner Question Prompts",
                    "artifact_type": "ipd",
                    "rel_path": ".aw/records/plans/pending/20261208-runneroq-01-41yev-hew25-prompts.ipd.md",
                    "summary": "Show full artifact context on every runner question.",
                }
            ],
        },
        100,
        (
            "│ Artifact: Runner Question Prompts (plan)",
            "│   Path: .aw/records/plans/pending/20261208-runneroq-01-41yev-hew25-prompts.ipd.md",
            "│   Summary: Show full artifact context on every runner question.",
            "│ Subject and purpose:",
        ),
        ("Affects ", "Should be superseded", "Type: ipd", "[g-"),
        "single artifact context renders Artifact, Path, and Summary above Subject and purpose and supersedes affects",
    ),
    (
        "single-backlog-omits-empty-summary",
        {
            "position": 1,
            "total": 1,
            "width": 96,
            "artifact_contexts": [
                {
                    "set_id": "askmeclarify",
                    "artifact_id": "14maq-vav20",
                    "title": "Askme runner questions",
                    "artifact_type": "backlog",
                    "rel_path": ".aw/records/backlog/open/20261105-askmeclarify-01-14maq-vav20.backlog.md",
                    "summary": "",
                }
            ],
        },
        96,
        (
            "│ Artifact: Askme runner questions (backlog item)",
            "│   Path: .aw/records/backlog/open/20261105-askmeclarify-01-14maq-vav20.backlog.md",
        ),
        ("Summary:", "Affects "),
        "single artifact omits empty Summary line and renders plain-language backlog item type",
    ),
    (
        "multi-artifact-supersedes-affects",
        {
            "position": 1,
            "total": 2,
            "width": 100,
            "affects": [
                "runneroq/a1 (Legacy affects)",
                "runneroq/a2 (Legacy affects 2)",
            ],
            "artifact_contexts": [
                {
                    "set_id": "runneroq",
                    "artifact_id": "26mew-ziv99",
                    "title": "Schema validator",
                    "artifact_type": "ipd",
                    "rel_path": ".aw/records/plans/pending/20261208-runneroq-01-26mew-ziv99-schema.ipd.md",
                    "summary": "Validate aw.question/v2 fields.",
                },
                {
                    "set_id": "runneroq",
                    "artifact_id": "95cah-bic45",
                    "title": "Question Prompt Contract",
                    "artifact_type": "spec",
                    "rel_path": ".aw/records/specs/20261208-runneroq-01-95cah-bic45-contract.spec.md",
                    "summary": "Define structured runner open questions.",
                },
            ],
        },
        100,
        (
            "│ Affects 2 items:",
            "│   - Schema validator (plan, runneroq/26mew-ziv99)",
            "│     Path: .aw/records/plans/pending/20261208-runneroq-01-26mew-ziv99-schema.ipd.md",
            "│     Summary: Validate aw.question/v2 fields.",
            "│   - Question Prompt Contract (spec, runneroq/95cah-bic45)",
            "│     Path: .aw/records/specs/20261208-runneroq-01-95cah-bic45-contract.spec.md",
            "│     Summary: Define structured runner open questions.",
        ),
        ("Legacy affects", "[g-"),
        "multi-artifact contexts render Affects K items with indented bullets and never duplicate Affects",
    ),
    (
        "artifact-contexts-sanitizes-ansi-and-controls",
        {
            "position": 1,
            "total": 1,
            "width": 90,
            "artifact_contexts": [
                {
                    "set_id": "runneroq",
                    "artifact_id": "41yev-hew25",
                    "title": "\x1b[31mSafe\x1b[0m\x07 Title",
                    "artifact_type": "IPD",
                    "rel_path": ".aw/records/plans/\x00plan.ipd.md",
                    "summary": "\x1b[32mLine1\x1b[0m\nLine2\tSummary\x1f.",
                }
            ],
        },
        90,
        (
            "Artifact: Safe Title (plan)",
            "Path: .aw/records/plans/plan.ipd.md",
            "Summary: Line1 Line2 Summary.",
        ),
        ("\x1b", "\x07", "\x00", "\x1f", "\t"),
        "interpolated artifact context fields strip ANSI escapes and control characters cleanly",
    ),
    (
        "empty-artifact-contexts-falls-back-to-affects",
        {
            "position": 1,
            "total": 1,
            "width": 100,
            "affects": ["runneroq/a1 (One)", "runneroq/a2 (Two)"],
            "artifact_contexts": [],
        },
        100,
        ("Affects 2 items: runneroq/a1 (One), runneroq/a2 (Two)",),
        ("│ Artifact:",),
        "empty artifact_contexts preserves legacy affects output unchanged",
    ),
)


def test_render_question_box_artifact_contexts_matrix() -> None:
    """Table-driven accumulate test for single- and multi-artifact context rendering in boxes."""
    failures: list[str] = []
    stream = _FakeStream(is_tty=False, encoding="utf-8")

    with mock.patch.dict(
        os.environ, {"NO_COLOR": "1", "TERM": "xterm-256color"}, clear=False
    ):
        os.environ.pop("FORCE_COLOR", None)
        os.environ.pop("AW_ASCII_ONLY", None)
        os.environ.pop("FORCE_ASCII", None)

        for (
            case,
            kwargs,
            expected_width,
            must_have,
            must_not_have,
            why,
        ) in _ARTIFACT_CONTEXT_MATRIX:
            box = question_render.render_question_box(
                _base_choice_question(), stream=stream, **kwargs
            )
            rows = box.splitlines()
            for idx, row in enumerate(rows, 1):
                if "\t" in row:
                    failures.append(
                        f"[{case}] row {idx} contains raw tab; this row exists because: {why}"
                    )
                vw = term.visible_width(row)
                if vw != expected_width:
                    failures.append(
                        f"[{case}] row {idx} visible_width={vw} != {expected_width} ({row!r}); "
                        f"this row exists because: {why}"
                    )
            if kwargs.get("artifact_contexts"):
                if box.count("Affects ") > (
                    1 if len(kwargs["artifact_contexts"]) > 1 else 0
                ):
                    failures.append(
                        f"[{case}] duplicate Affects block rendered; this row exists because: {why}"
                    )
                first_ctx_marker = (
                    "│ Artifact:"
                    if len(kwargs["artifact_contexts"]) == 1
                    else "│ Affects "
                )
                if first_ctx_marker in box and "│ Subject and purpose:" in box:
                    if box.index(first_ctx_marker) >= box.index(
                        "│ Subject and purpose:"
                    ):
                        failures.append(
                            f"[{case}] artifact context must appear above Subject and purpose; "
                            f"this row exists because: {why}"
                        )
            for needle in must_have:
                if needle not in box:
                    failures.append(
                        f"[{case}] missing {needle!r}; this row exists because: {why}"
                    )
            for forbidden in must_not_have:
                if forbidden in box:
                    failures.append(
                        f"[{case}] unexpected {forbidden!r}; this row exists because: {why}"
                    )

    assert not failures, (
        f"{len(failures)} failure(s) across {len(_ARTIFACT_CONTEXT_MATRIX)} artifact-context rows:\n"
        + "\n".join(failures)
    )


def test_render_question_box_prior_exchanges_order_placement_and_sanitization() -> None:
    """80zoc-hij59 E-04 / V-04: Earlier exchange renders between Subject and purpose and Evidence with ANSI stripping."""
    stream = _FakeStream(is_tty=False, encoding="utf-8")
    with mock.patch.dict(
        os.environ, {"NO_COLOR": "1", "TERM": "xterm-256color"}, clear=False
    ):
        os.environ.pop("FORCE_COLOR", None)
        os.environ.pop("AW_ASCII_ONLY", None)
        os.environ.pop("FORCE_ASCII", None)

        base_q = _base_choice_question()
        box_default = question_render.render_question_box(
            base_q, position=1, total=1, stream=stream, width=96
        )
        box_empty = question_render.render_question_box(
            base_q, position=1, total=1, stream=stream, width=96, prior_exchanges=[]
        )
        assert box_empty == box_default
        assert "Earlier exchange" not in box_default

        exchanges = [
            {
                "question_id": "01-41yev-hew25-a1-q1",
                "subject_and_purpose": "\x1b[31mInitial cache question?\x1b[0m",
                "answer": "I do not understand what option 2 changes.\x07",
                "channel": "terminal",
                "answered_at": "2026-12-08T10:00:00+00:00",
            },
            {
                "question_id": "01-41yev-hew25-a2-q1",
                "subject_and_purpose": "Clarified cache question explaining option 2.",
                "answer": "What does restart persistence affect?",
                "channel": "answers-file",
                "answered_at": "2026-12-08T10:05:00+00:00",
            },
        ]
        box_with = question_render.render_question_box(
            base_q,
            position=1,
            total=1,
            stream=stream,
            width=96,
            prior_exchanges=exchanges,
        )
        _assert_box_geometry(box_with, 96, context="prior_exchanges_unicode")

        assert "\x1b[" not in box_with
        assert "\x07" not in box_with
        subj_idx = box_with.index("Subject and purpose:")
        earlier_idx = box_with.index("├─ Earlier exchange ─")
        ev_idx = box_with.index("├─ Evidence ─")
        assert subj_idx < earlier_idx < ev_idx

        r1_idx = box_with.index(
            "Round 1 (01-41yev-hew25-a1-q1): Initial cache question?"
        )
        rep1_idx = box_with.index(
            "Your reply: I do not understand what option 2 changes."
        )
        r2_idx = box_with.index(
            "Round 2 (01-41yev-hew25-a2-q1): Clarified cache question explaining option 2."
        )
        rep2_idx = box_with.index("Your reply: What does restart persistence affect?")
        assert earlier_idx < r1_idx < rep1_idx < r2_idx < rep2_idx < ev_idx
