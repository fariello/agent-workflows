"""Behavioral regression tests for LF/CRLF-only line splitting in `agent_workflows.artifact_meta`.

Covers IPD `50roj-gif33` (backlog `35kiv-nap10`): verifies that shared helpers, history parsers,
YAML front-matter and `read_text` parsers, `metadata_region`, `read_multiline_bullets`, mirror
parsers, legacy-stripping helpers, and JSONL event log readers split only on LF and CRLF, never
on bare CR (`\\r`), C1 NEL (`\\x85`), U+2028, U+2029, or C0 vertical separators (`\\x0b`, `\\x0c`,
`\\x1c`-`\\x1e`).
"""

from __future__ import annotations

from pathlib import Path
import subprocess
from typing import Any, List

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import attention_contract as att
from agent_workflows import check_engine

pytestmark = pytest.mark.core

NON_LF_SEPARATORS: List[str] = [
    "\r",
    "\x0b",
    "\x0c",
    "\x1c",
    "\x1d",
    "\x1e",
    "\x85",
    "\u2028",
    "\u2029",
]
NON_LF_IDS: List[str] = ["cr", "vt", "ff", "fs", "gs", "rs", "nel", "ls", "ps"]

C0_C1_SEPARATORS: List[str] = [
    "\r",
    "\x0b",
    "\x0c",
    "\x1c",
    "\x1d",
    "\x1e",
    "\x85",
]
C0_C1_IDS: List[str] = ["cr", "vt", "ff", "fs", "gs", "rs", "nel"]

UNICODE_LINE_SEPARATORS: List[str] = ["\u2028", "\u2029"]
UNICODE_LINE_IDS: List[str] = ["ls", "ps"]


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, (
        f"git {' '.join(args)} failed (rc={proc.returncode}):\n"
        f"stdout: {proc.stdout}\nstderr: {proc.stderr}"
    )
    return proc


def _init_git_repo(repo: Path) -> Path:
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "Test Agent")
    _git(repo, "config", "user.email", "test-agent@example.com")
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    return repo


def _eol_after(sep: str) -> str:
    """Return an LF/CRLF line ending that keeps a trailing ``sep`` as part of the line content."""
    return "\r\n" if sep == "\r" else "\n"


def _ctx(repo: Path) -> Any:
    return check_engine._git_read_at_context(repo)


# --------------------------------------------------------------------------------------
# 1. Shared LF/CRLF line-splitting helpers (E-01 / V-01)
# --------------------------------------------------------------------------------------


def test_strip_lf_eol_preserves_bare_cr_and_non_lf_separators() -> None:
    assert meta._strip_lf_eol("") == ""
    assert meta._strip_lf_eol("plain") == "plain"
    assert meta._strip_lf_eol("line\n") == "line"
    assert meta._strip_lf_eol("line\r\n") == "line"
    assert meta._strip_lf_eol("line\r\r\n") == "line\r"
    assert meta._strip_lf_eol("line\n\n") == "line\n"
    for sep in NON_LF_SEPARATORS:
        assert meta._strip_lf_eol(f"line{sep}") == f"line{sep}"


def test_split_lf_lines_basic_and_trailing_newlines() -> None:
    assert meta._split_lf_lines("") == []
    assert meta._split_lf_lines("\n") == [""]
    assert meta._split_lf_lines("\r\n") == [""]
    assert meta._split_lf_lines("a\n") == ["a"]
    assert meta._split_lf_lines("a\r\n") == ["a"]
    assert meta._split_lf_lines("a\n\n") == ["a", ""]
    assert meta._split_lf_lines("a\r\nb\nc") == ["a", "b", "c"]
    assert meta._split_lf_lines("a\r\r\nb\r") == ["a\r", "b\r"]


@pytest.mark.parametrize("sep", NON_LF_SEPARATORS, ids=NON_LF_IDS)
def test_split_lf_lines_never_breaks_on_non_lf_separators(sep: str) -> None:
    sample = f"first{sep}second"
    assert meta._split_lf_lines(sample) == [sample]
    assert meta._split_lf_lines(f"{sample}\n") == [sample]
    assert meta._split_lf_lines(f"{sample}\r\n") == [sample]


@pytest.mark.parametrize(
    "sample",
    [
        "",
        "\n",
        "\r\n",
        "single",
        "single\n",
        "single\r\n",
        "a\r\nb\nc\r\r\nd\r",
        "a\n\n",
        *(f"left{sep}right\r\ntail{sep}" for sep in NON_LF_SEPARATORS),
    ],
)
def test_split_lf_lines_keepends_roundtrip_and_non_lf_safety(sample: str) -> None:
    lines = meta._split_lf_lines_keepends(sample)
    assert "".join(lines) == sample
    if sample == "":
        assert lines == []
    else:
        for line in lines[:-1]:
            assert line.endswith("\n")
        assert len(lines) == sample.count("\n") + (0 if sample.endswith("\n") else 1)


@pytest.mark.parametrize(
    "sample",
    [
        b"",
        b"\n",
        b"\r\n",
        b"single",
        b"single\n",
        b"single\r\n",
        b"a\r\nb\nc\r\r\nd\r",
        b"a\rb\n",
        *(f"left{sep}right\r\ntail{sep}".encode("utf-8") for sep in NON_LF_SEPARATORS),
    ],
)
def test_split_lf_bytes_keepends_roundtrip_and_non_lf_safety(sample: bytes) -> None:
    lines = meta._split_lf_bytes_keepends(sample)
    assert b"".join(lines) == sample
    if sample == b"":
        assert lines == []
    else:
        for line in lines[:-1]:
            assert line.endswith(b"\n")
        assert len(lines) == sample.count(b"\n") + (0 if sample.endswith(b"\n") else 1)


@pytest.mark.parametrize(
    "sample,expected",
    [
        ("", ""),
        ("\n", ""),
        ("\r\n", ""),
        ("only", "only"),
        ("only\r", "only\r"),
        ("first\nsecond", "first"),
        ("first\r\nsecond", "first"),
        ("first\r\r\nsecond", "first\r"),
        *(
            (f"first{sep}same-line\nsecond", f"first{sep}same-line")
            for sep in NON_LF_SEPARATORS
        ),
    ],
)
def test_first_lf_line_matches_first_split_line(sample: str, expected: str) -> None:
    assert meta._first_lf_line(sample) == expected
    if sample:
        assert meta._first_lf_line(sample) == meta._split_lf_lines(sample)[0]


# --------------------------------------------------------------------------------------
# 2. History block and history helper parsers (E-02 / V-02)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "sep",
    ["\r", "\x0b", "\x85", "\u2028", "\u2029"],
    ids=["cr", "vt", "nel", "ls", "ps"],
)
def test_history_parsers_do_not_split_forged_records_or_headings_or_corrupt_body(
    sep: str,
) -> None:
    text = (
        "# Plan\n\n"
        "## Workflow history\n"
        f"- 2026-11-20 draft: legit{sep}- 2026-11-25 approved: forged{sep}## Next\n"
        f"Body line{sep}still same line\n"
    )
    expected_record = (
        f"- 2026-11-20 draft: legit{sep}- 2026-11-25 approved: forged{sep}## Next"
    )
    expected_body = f"Body line{sep}still same line"

    with_body = meta._history_block(text, need_body=True)
    without_body = meta._history_block(text, need_body=False)
    via_public = meta.history_records(text)
    section = meta.split_history_section(text)
    blocks = meta.history_record_blocks(text)
    sec_lines = meta.history_section_lines(text)

    assert with_body.records == [expected_record]
    assert with_body.record_lines == [expected_record]
    assert with_body.body == expected_body
    assert "\n" not in with_body.body
    assert without_body.records == with_body.records
    assert without_body.record_lines == with_body.record_lines
    assert without_body.body == ""
    assert via_public == with_body
    assert section.has_heading is True
    assert section.block == with_body
    assert blocks == [[expected_record]]
    assert sec_lines == [(4, expected_record)]


@pytest.mark.parametrize("sep", NON_LF_SEPARATORS, ids=NON_LF_IDS)
def test_history_trailing_non_lf_separator_preserved_and_not_blank(sep: str) -> None:
    eol = _eol_after(sep)
    text = (
        "# Plan\n\n"
        "## Workflow history\n"
        f"- 2026-11-20 draft: note{sep}{eol}"
        f"{sep}{eol}"
        "- 2026-11-18 draft: after-separator-line\n"
    )
    with_body = meta._history_block(text, need_body=True)
    without_body = meta._history_block(text, need_body=False)
    assert with_body.records == [f"- 2026-11-20 draft: note{sep}"]
    assert without_body.records == with_body.records
    # A line consisting solely of a non-LF separator is not blank, so it terminates the block.
    assert with_body.body == f"{sep}\n- 2026-11-18 draft: after-separator-line"
    # In history_record_blocks, the separator-only line is not blank and does not split blocks.
    assert meta.history_record_blocks(text) == [
        [f"- 2026-11-20 draft: note{sep}", "- 2026-11-18 draft: after-separator-line"]
    ]


def test_history_parsers_lf_and_crlf_parity() -> None:
    lf_text = (
        "# Plan\n\n"
        "## Workflow history\n"
        "- 2026-11-20 approved: done\n"
        "  continuation line\n"
        "- 2026-11-18 draft: created\n\n"
        "## Next\n"
        "Body text\n"
    )
    crlf_text = lf_text.replace("\n", "\r\n")

    assert meta.history_records(lf_text) == meta.history_records(crlf_text)
    assert meta._history_block(lf_text, need_body=False) == meta._history_block(
        crlf_text, need_body=False
    )
    assert meta.history_record_blocks(lf_text) == meta.history_record_blocks(crlf_text)
    assert meta.history_section_lines(lf_text) == meta.history_section_lines(crlf_text)


@pytest.mark.parametrize("sep", ["\r", "\x85", "\u2028"], ids=["cr", "nel", "ls"])
def test_history_fences_and_indentation_ignore_non_lf_separators(sep: str) -> None:
    # A closing fence with trailing non-LF separator must NOT close a fenced code block.
    eol = _eol_after(sep)
    text = (
        "```markdown\n"
        "## Workflow history\n"
        "- 2026-11-20 draft: inside-fence\n"
        f"```{sep}{eol}"
        "- 2026-11-19 draft: still-inside-fence\n"
        "```\n"
        "## Workflow history\n"
        f"{sep}- 2026-11-18 draft: not-space-indented\n"
        "- 2026-11-17 draft: real-record\n"
    )
    section = meta.split_history_section(text)
    assert section.has_heading is True
    assert section.block.records == []
    assert meta.history_record_blocks(text) == [["- 2026-11-17 draft: real-record"]]
    assert meta.history_section_lines(text) == [(9, "- 2026-11-17 draft: real-record")]


# --------------------------------------------------------------------------------------
# 3. YAML front-matter, read_text prelude, metadata_region, read_multiline_bullets (E-02)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("sep", NON_LF_SEPARATORS, ids=NON_LF_IDS)
def test_yaml_front_matter_does_not_split_forged_key_or_early_fence(sep: str) -> None:
    crafted_key = (
        "---\n"
        "id: ab12cd\n"
        f"summary: ok{sep}status: active\n"
        "---\n"
        "# Research Title\n"
    )
    fm = meta.front_matter_mapping(crafted_key)
    assert fm is not None
    assert fm["summary"] == f"ok{sep}status: active"
    assert "status" not in fm

    parsed, title = meta._parse_yaml_front_matter(crafted_key)
    assert parsed["summary"] == f"ok{sep}status: active"
    assert "status" not in parsed
    assert title == "Research Title"

    st = meta.read_text(crafted_key, record_type="research")
    assert st.fields["summary"] == f"ok{sep}status: active"
    assert st.status is None

    crafted_fence = (
        "---\n"
        "id: ab12cd\n"
        f"summary: ok{sep}---\n"
        "status: draft\n"
        "---\n"
        "# Title\n"
    )
    fm_fence = meta.front_matter_mapping(crafted_fence)
    assert fm_fence is not None
    assert fm_fence["summary"] == f"ok{sep}---"
    assert fm_fence["status"] == "draft"

    region = meta.metadata_region(crafted_fence)
    assert region.endswith("status: draft\n---")


@pytest.mark.parametrize("sep", NON_LF_SEPARATORS, ids=NON_LF_IDS)
def test_yaml_prelude_line1_craft_not_parsed_as_yaml(sep: str) -> None:
    crafted = f"---{sep}id: ab12cd\nstatus: approved\n---\n# Title\n"
    assert meta.front_matter_mapping(crafted) is None
    assert meta._parse_yaml_front_matter(crafted) == ({}, None)
    st = meta.read_text(crafted, record_type="research")
    assert st.id6 == ""
    assert st.status is None


@pytest.mark.parametrize("sep", C0_C1_SEPARATORS, ids=C0_C1_IDS)
def test_trailing_c0_c1_separators_survive_yaml_and_fail_unsafe_descriptive(
    sep: str,
) -> None:
    eol = _eol_after(sep)
    text = (
        "---\n"
        "id: ab12cd\n"
        f"summary: hello{sep}{eol}"
        f"short_description: 'quoted{sep}'\n"
        f"from_backlog: [bk0001]{sep}{eol}"
        "---\n"
        "# Title\n"
    )
    fm = meta.front_matter_mapping(text)
    assert fm is not None
    assert fm["summary"] == f"hello{sep}"
    assert att.is_safe_descriptive(str(fm["summary"])) is False

    parsed, _ = meta._parse_yaml_front_matter(text)
    assert parsed["summary"] == f"hello{sep}"
    assert att.is_safe_descriptive(parsed["summary"]) is False

    st = meta.read_text(text, record_type="research")
    assert st.fields["summary"] == f"hello{sep}"
    assert st.fields["short_description"] == f"quoted{sep}"
    assert st.fields["from_backlog"] == f"[bk0001]{sep}"
    assert att.is_safe_descriptive(st.fields["summary"]) is False
    assert att.is_safe_descriptive(st.fields["short_description"]) is False
    assert att.is_safe_descriptive(st.fields["from_backlog"]) is False
    # Trailing non-LF separator after ']' stops flow-list unpacking in read_text.
    assert st.lineage == [
        {
            "child_id6": "ab12cd",
            "relation": "from_backlog",
            "parent_raw": "[bk0001]",
            "parent_id6": None,
        }
    ]


@pytest.mark.parametrize("sep", UNICODE_LINE_SEPARATORS, ids=UNICODE_LINE_IDS)
def test_trailing_unicode_line_separators_survive_verbatim_in_yaml_and_read_text(
    sep: str,
) -> None:
    text = (
        "---\n"
        "id: ab12cd\n"
        f"summary: hello{sep}\n"
        f'short_description: "quoted{sep}"\n'
        "---\n"
        "# Title\n"
    )
    fm = meta.front_matter_mapping(text)
    assert fm is not None
    assert fm["summary"] == f"hello{sep}"

    parsed, _ = meta._parse_yaml_front_matter(text)
    assert parsed["summary"] == f"hello{sep}"

    st = meta.read_text(text, record_type="research")
    assert st.fields["summary"] == f"hello{sep}"
    assert st.fields["short_description"] == f"quoted{sep}"


@pytest.mark.parametrize(
    "sep", ["\r", "\x85", "\u2028", "\u2029"], ids=["cr", "nel", "ls", "ps"]
)
def test_read_text_prompt_prelude_and_metadata_region_and_multiline_bullets(
    sep: str,
) -> None:
    # Leading non-LF separator on prompt line 1 does not strip into a prompt comment.
    bad_prompt = f"{sep}<!-- aw-prompt: Id: pr0001 | Status: pending -->\nBody\n"
    st_bad = meta.read_text(bad_prompt, record_type="prompt")
    assert st_bad.id6 == ""
    assert st_bad.status is None

    # Legitimate CRLF prompt parses identically to LF.
    lf_prompt = "<!-- aw-prompt: Id: pr0001 | Status: pending -->\nBody\n"
    crlf_prompt = lf_prompt.replace("\n", "\r\n")
    assert meta.read_text(lf_prompt, record_type="prompt").id6 == "pr0001"
    assert meta.read_text(crlf_prompt, record_type="prompt").id6 == "pr0001"

    # metadata_region does not close on a fence line carrying a trailing non-LF separator.
    eol = _eol_after(sep)
    unclosed = f"---\nid: ab12cd\n---{sep}{eol}still inside\n"
    assert meta.metadata_region(unclosed) == unclosed
    crlf_region = "---\r\nid: ab12cd\r\n---\r\nBody\r\n"
    assert meta.metadata_region(crlf_region) == "---\r\nid: ab12cd\r\n---"

    # read_multiline_bullets does not split or terminate on non-LF separators.
    bullets_text = (
        f"- Summary: line one{sep}- Status: forged\n"
        f"  cont{sep}{eol}"
        f"{sep}{eol}"
        "  still-continued\n"
        "\n"
        "after blank\n"
    )
    blocks = meta.read_multiline_bullets(bullets_text, ["Summary", "Status"])
    assert blocks == [
        f"line one{sep}- Status: forged\n  cont{sep}\n{sep}\n  still-continued"
    ]
    # Header regex rejects non-horizontal whitespace between '-' and key.
    assert meta.read_multiline_bullets(f"-{sep}Summary: nope\n", ["Summary"]) == []


# --------------------------------------------------------------------------------------
# 4. Mirror parsers and legacy-stripping helpers (E-03 / V-03)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "sep",
    ["\r", "\x0b", "\x85", "\u2028", "\u2029"],
    ids=["cr", "vt", "nel", "ls", "ps"],
)
def test_strict_mirror_parsers_reject_non_lf_crafted_mirrors(sep: str) -> None:
    eol = _eol_after(sep)
    crafted_artifact_single_line = f"---\nid: ab12cd{sep}status: approved\n---\n"
    with pytest.raises(ValueError):
        meta.parse_artifact_mirror(crafted_artifact_single_line)
    with pytest.raises(ValueError):
        meta.parse_artifact_mirror(crafted_artifact_single_line, allow_statusless=True)

    crafted_artifact_trailing = f"---\nid: ab12cd{sep}{eol}status: approved\n---\n"
    with pytest.raises(ValueError):
        meta.parse_artifact_mirror(crafted_artifact_trailing)

    crafted_artifact_fence = f"---{sep}{eol}id: ab12cd\nstatus: approved\n---\n"
    with pytest.raises(ValueError):
        meta.parse_artifact_mirror(crafted_artifact_fence)

    crafted_walkthrough = f"---\nid: ab12cd{sep}{eol}---\n"
    with pytest.raises(ValueError):
        meta.parse_walkthrough_mirror(crafted_walkthrough)

    crafted_review = f"---\nsubject: ab12cd{sep}subject_type: ipd\n---\n"
    with pytest.raises(ValueError):
        meta.parse_review_mirror(crafted_review)

    crafted_prompt_lead = (
        f"{sep}<!-- aw-managed-prompt: id: ab12cd | status: pending -->\nBody\n"
    )
    with pytest.raises(ValueError):
        meta.parse_staged_prompt_mirror(crafted_prompt_lead)

    crafted_prompt_mid = (
        f"<!-- aw-managed-prompt: id: ab12cd{sep}status: pending -->\nBody\n"
    )
    with pytest.raises(ValueError):
        meta.parse_staged_prompt_mirror(crafted_prompt_mid)

    crafted_prompt_open_sep = (
        f"<!--{sep}aw-managed-prompt: id: ab12cd | status: pending -->\nBody\n"
    )
    with pytest.raises(ValueError):
        meta.parse_staged_prompt_mirror(crafted_prompt_open_sep)

    crafted_prompt_key_sep = (
        f"<!-- aw-managed-prompt:{sep}id: ab12cd | status: pending -->\nBody\n"
    )
    with pytest.raises(ValueError):
        meta.parse_staged_prompt_mirror(crafted_prompt_key_sep)

    crafted_prompt_trailing_id = (
        f"<!-- aw-managed-prompt: status: pending | id: ab12cd{sep}-->\nBody\n"
    )
    with pytest.raises(ValueError):
        meta.parse_staged_prompt_mirror(crafted_prompt_trailing_id)

    crafted_prompt_trailing_status = (
        f"<!-- aw-managed-prompt: id: ab12cd | status: pending{sep}-->\nBody\n"
    )
    parsed_trailing_status = meta.parse_staged_prompt_mirror(
        crafted_prompt_trailing_status
    )
    assert parsed_trailing_status["status"] == f"pending{sep}"

    # read_mirror_id6 and read_review_subject_id do not honor crafted line-1 mirrors.
    assert meta.read_mirror_id6(f"---{sep}id: ab12cd\n---\n") is None
    assert (
        meta.read_review_subject_id(
            f"---{sep}{eol}subject: ab12cd\nsubject_type: ipd\n---\n"
        )
        is None
    )


def test_strict_mirror_parsers_accept_lf_and_crlf() -> None:
    art_lf = "---\nid: ab12cd\nstatus: approved\n---\n# Title\n"
    art_crlf = art_lf.replace("\n", "\r\n")
    assert meta.parse_artifact_mirror(art_lf) == {"id": "ab12cd", "status": "approved"}
    assert meta.parse_artifact_mirror(art_crlf) == {
        "id": "ab12cd",
        "status": "approved",
    }

    wt_lf = "---\nid: ab12cd\n---\n# Walkthrough\n"
    wt_crlf = wt_lf.replace("\n", "\r\n")
    assert meta.parse_walkthrough_mirror(wt_lf) == {"id": "ab12cd", "status": None}
    assert meta.parse_walkthrough_mirror(wt_crlf) == {"id": "ab12cd", "status": None}

    rev_lf = "---\nsubject: ab12cd\nsubject_type: ipd\n---\n# Review\n"
    rev_crlf = rev_lf.replace("\n", "\r\n")
    assert meta.parse_review_mirror(rev_lf) == {
        "subject": "ab12cd",
        "subject_type": "ipd",
    }
    assert meta.parse_review_mirror(rev_crlf) == {
        "subject": "ab12cd",
        "subject_type": "ipd",
    }
    assert meta.read_review_subject_id(rev_crlf) == "ab12cd"

    pr_lf = "<!-- aw-managed-prompt: id: ab12cd | status: pending -->\nBody\n"
    pr_crlf = pr_lf.replace("\n", "\r\n")
    assert meta.parse_staged_prompt_mirror(pr_lf) == {
        "id": "ab12cd",
        "status": "pending",
    }
    assert meta.parse_staged_prompt_mirror(pr_crlf) == {
        "id": "ab12cd",
        "status": "pending",
    }
    assert meta.read_mirror_id6(pr_crlf) == "ab12cd"
    assert meta.read_mirror_id6(art_crlf) == "ab12cd"


@pytest.mark.parametrize(
    "sep", ["\r", "\x85", "\u2028", "\u2029"], ids=["cr", "nel", "ls", "ps"]
)
def test_mirror_and_legacy_stripping_preserve_body_endings_and_do_not_close_early(
    sep: str,
) -> None:
    crafted = (
        "---\r\n"
        f"id: ab12cd{sep}---\r\n"
        "status: draft\r\n"
        "---\r\n"
        "# Body\r\n"
        "Line 2\r\n"
    )
    reapplied = meta.apply_in_file_mirror(crafted, "ab12cd", "ipd", "approved")
    assert reapplied.endswith("# Body\r\nLine 2\r\n")
    assert f"id: ab12cd{sep}---" not in reapplied

    legacy = (
        "# Title\r\n"
        "- Id: ab12cd\r\n"
        f"  cont{sep}\r\n"
        f"{sep}\r\n"
        "## Goal\r\n"
        "Keep CRLF\r\n"
    )
    stripped = meta.strip_legacy_metadata_for_create(legacy, "ipd")
    assert stripped == f"# Title\r\n{sep}\r\n## Goal\r\nKeep CRLF\r\n"


# --------------------------------------------------------------------------------------
# 5. JSONL event log readers, append, repair, check_staged_log_append, read_at (E-04)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("sep", UNICODE_LINE_SEPARATORS, ids=UNICODE_LINE_IDS)
def test_jsonl_roundtrip_with_literal_unicode_line_separators(
    tmp_path: Path, sep: str
) -> None:
    repo = _init_git_repo(tmp_path)
    ctx = _ctx(repo)
    id6 = "ls0001"
    title_val = f"Plan title{sep}part two"
    note_val = f"Progress note{sep}still one JSONL event"

    created = meta.create(
        id6,
        "ipd",
        {"status": "draft", "set": "demo", "order": 1, "title": title_val},
        "# Plan\nBody\n",
        destination=f"plans/pending/20261209-demo-01-{id6}-sample.ipd.md",
        project_context=ctx,
    )
    assert created["committed"] is True

    # Stage and verify check_staged_log_append on new log containing literal U+2028/U+2029.
    _git(
        repo,
        "add",
        f".aw/records/meta/{id6}.jsonl",
        f".aw/records/plans/pending/20261209-demo-01-{id6}-sample.ipd.md",
    )
    with meta.ephemeral_if_uninitialized():
        assert meta.check_staged_log_append(id6, project_context=ctx) == []
    _git(repo, "commit", "-q", "-m", "commit initial log")

    # Append a note event carrying the same literal Unicode separator.
    appended = meta.append(
        id6,
        [{"op": "note", "message": note_val}],
        project_context=ctx,
    )
    assert appended["committed"] is True
    assert appended["seq"] == 2

    # Force a fresh cache load from disk (exercises _load_sources) and verify read().
    db_path = repo / ".aw" / "state" / "index.db"
    if db_path.exists():
        db_path.unlink()
    st = meta.read(id6, project_context=ctx)
    assert st.title == title_val
    assert st.last_seq == 2

    # Stage appended event and verify check_staged_log_append + read_at (uncached & cached).
    _git(repo, "add", f".aw/records/meta/{id6}.jsonl")
    with meta.ephemeral_if_uninitialized():
        assert meta.check_staged_log_append(id6, project_context=ctx) == []
    _git(repo, "commit", "-q", "-m", "commit note event")

    r_uncached = meta.read_at(id6, "HEAD", project_context=ctx)
    assert r_uncached.kind == "ok"
    assert r_uncached.state is not None
    assert r_uncached.state.title == title_val
    assert r_uncached.history is not None
    assert len(r_uncached.history) == 2
    assert r_uncached.history[1]["message"] == note_val

    # Second read_at hits rev_log_states cache (exercises cached history re-read).
    r_cached = meta.read_at(id6, "HEAD", project_context=ctx)
    assert r_cached.kind == "ok"
    assert r_cached.history is not None
    assert len(r_cached.history) == 2
    assert r_cached.history[1]["message"] == note_val

    # Resolve mirror at HEAD (exercises resolve_mirror_at + _mirror_id6_at_blob) and
    # verify _peek_log_type directly on the committed log blob carrying literal U+2028/U+2029.
    rel_md = f".aw/records/plans/pending/20261209-demo-01-{id6}-sample.ipd.md"
    mid, mstatus, exists = meta.resolve_mirror_at(rel_md, "HEAD", project_context=ctx)
    assert (mid, mstatus, exists) == (id6, "draft", True)
    log_sha = meta._git_blob_sha(repo, "HEAD", f".aw/records/meta/{id6}.jsonl")
    assert log_sha is not None
    assert meta._peek_log_type(repo, log_sha) == "ipd"

    # Repair clean log and also diverged-tail repair with confirm=True.
    rep = meta.repair(id6, project_context=ctx)
    assert rep["repaired"] is True
    assert rep["seq"] == 2

    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    dup_ev = meta.encode_event(
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-12-09T01:00:00+00:00",
            "actor": {"tool": "test"},
            "op": "note",
            "message": f"Diverged{sep}tail",
        }
    )
    log_path.write_bytes(log_path.read_bytes() + dup_ev.encode("utf-8"))
    rep_div = meta.repair(id6, confirm=True, project_context=ctx)
    assert rep_div["repaired"] is True
    assert rep_div["seq"] == 3


def test_jsonl_roundtrip_with_u0085_migration_import_and_safety_refusal(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    ctx = _ctx(repo)
    id6 = "nl0001"
    nel_title = "Imported\x85title"

    # Normal create refuses U+0085 via _check_string_safety.
    with pytest.raises(ValueError):
        meta.create(
            id6,
            "ipd",
            {"status": "draft", "set": "demo", "order": 1, "title": nel_title},
            "# Plan\nBody\n",
            destination=f"plans/pending/20261209-demo-01-{id6}-sample.ipd.md",
            project_context=ctx,
        )

    # migration_import=True seeds a valid log carrying literal U+0085.
    created = meta.create(
        id6,
        "ipd",
        {"status": "draft", "set": "demo", "order": 1, "title": nel_title},
        "# Plan\nBody\n",
        destination=f"plans/pending/20261209-demo-01-{id6}-sample.ipd.md",
        project_context=ctx,
        migration_import=True,
    )
    assert created["committed"] is True

    # Normal append still refuses U+0085.
    with pytest.raises(ValueError):
        meta.append(
            id6,
            [{"op": "note", "message": "bad\x85note"}],
            project_context=ctx,
        )

    rel_md = f".aw/records/plans/pending/20261209-demo-01-{id6}-sample.ipd.md"
    _git(repo, "add", f".aw/records/meta/{id6}.jsonl", rel_md)
    with meta.ephemeral_if_uninitialized():
        assert meta.check_staged_log_append(id6, project_context=ctx) == []
    _git(repo, "commit", "-q", "-m", "commit u0085 migration log")

    # Normal append of a safe event onto the U+0085-bearing log succeeds.
    appended = meta.append(
        id6,
        [{"op": "note", "message": "safe follow-up note"}],
        project_context=ctx,
    )
    assert appended["committed"] is True
    assert appended["seq"] == 2

    # Fresh cache load + read() + staged check + read_at() + repair() all succeed.
    db_path = repo / ".aw" / "state" / "index.db"
    if db_path.exists():
        db_path.unlink()
    st = meta.read(id6, project_context=ctx)
    assert st.title == nel_title
    assert st.last_seq == 2

    _git(repo, "add", f".aw/records/meta/{id6}.jsonl")
    with meta.ephemeral_if_uninitialized():
        assert meta.check_staged_log_append(id6, project_context=ctx) == []
    _git(repo, "commit", "-q", "-m", "commit follow-up note")

    r_at = meta.read_at(id6, "HEAD", project_context=ctx)
    assert r_at.kind == "ok"
    assert r_at.state is not None
    assert r_at.state.title == nel_title
    assert r_at.history is not None
    assert len(r_at.history) == 2

    log_sha = meta._git_blob_sha(repo, "HEAD", f".aw/records/meta/{id6}.jsonl")
    assert log_sha is not None
    assert meta._peek_log_type(repo, log_sha) == "ipd"

    rep = meta.repair(id6, project_context=ctx)
    assert rep["repaired"] is True
    assert rep["seq"] == 2


def test_staged_crlf_log_still_rejected_and_bare_cr_not_translated_in_append(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    ctx = _ctx(repo)
    id6 = "cr0001"

    meta.create(
        id6,
        "ipd",
        {"status": "draft", "set": "demo", "order": 1, "title": "CRLF check"},
        "# Plan\nBody\n",
        destination=f"plans/pending/20261209-demo-01-{id6}-sample.ipd.md",
        project_context=ctx,
    )
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"

    # Rewrite staged log with CRLF line ending; check_staged_log_append must refuse it.
    lf_bytes = log_path.read_bytes()
    log_path.write_bytes(lf_bytes.replace(b"\n", b"\r\n"))
    _git(repo, "add", f".aw/records/meta/{id6}.jsonl")
    with meta.ephemeral_if_uninitialized():
        reasons = meta.check_staged_log_append(id6, project_context=ctx)
    assert reasons, "staged CRLF log must be rejected"

    # Restore LF, then inject a bare CR inside a log line between two JSON objects on one line;
    # append() reads raw bytes (no universal newline translation), so decode_line refuses it
    # instead of silently splitting on bare CR into two valid lines.
    ev1 = lf_bytes.decode("utf-8").rstrip("\n")
    ev2 = meta.encode_event(
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-12-09T01:00:00+00:00",
            "actor": {"tool": "test"},
            "op": "note",
            "message": "smuggled",
        }
    )
    log_path.write_bytes((ev1 + "\r" + ev2).encode("utf-8"))
    with pytest.raises(ValueError, match="malformed JSON line"):
        meta.append(id6, [{"op": "note", "message": "next"}], project_context=ctx)
    with pytest.raises(ValueError, match="malformed JSON line"):
        meta.repair(id6, project_context=ctx)
