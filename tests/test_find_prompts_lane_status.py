"""Tests for aw find prompts lane status column and filter (IPD 65zin-cow15)."""

from __future__ import annotations

import argparse
from pathlib import Path

import pytest

from agent_workflows import cli
from agent_workflows.term import Term
from tests.record_builder import RecordBuilder


def _make_args(
    repo_root: Path,
    *,
    status: str | None = None,
    id: str | None = None,
    set: str | None = None,
    topic: str | None = None,
    disposition: str | None = None,
) -> argparse.Namespace:
    return argparse.Namespace(
        dir=str(repo_root),
        id=id,
        set=set,
        status=status,
        topic=topic,
        disposition=disposition,
    )


@pytest.fixture
def tmp_repo(tmp_path: Path) -> Path:
    import json

    repo = tmp_path / "repo"
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n",
        encoding="utf-8",
    )
    rb = RecordBuilder(repo)
    prompts_dir = repo / ".aw" / "records" / "prompts"
    walkthroughs_dir = repo / ".aw" / "records" / "walkthroughs"

    lanes = ["pending", "executed", "reusable", "superseded", "not-executed"]
    for lane in lanes:
        lane_dir = prompts_dir / lane
        lane_dir.mkdir(parents=True, exist_ok=True)
        id6 = f"pr{lane[:4]}"
        if id6 == "prnot-":
            # prnot- is intentionally invalid under ID6_RE (tested in test_prompt_id6_rendered_for_existing_fixture_prompts).
            prompt_file = lane_dir / f"20260927-{id6}-01-{id6}-{lane}-prompt.prompt.md"
            prompt_file.write_text(
                RecordBuilder().prompt(
                    prompt_kind="research",
                    status=lane,
                    when="2026-09-27",
                    body=f"# {lane.title()} Prompt\n\nPrompt in {lane} lane.\n",
                    raw_fields={"Id": id6, "Set": None},
                    text_only=True,
                ),
                encoding="utf-8",
            )
        else:
            rb.prompt(
                prompt_kind="research",
                id6=id6,
                set=id6,
                order=1,
                slug=f"{lane}-prompt",
                status=lane,
                disposition=lane,
                when="2026-09-27",
                body=f"# {lane.title()} Prompt\n\nPrompt in {lane} lane.\n",
            )

    # Divergent prompt in pending lane whose declared metadata status is superseded
    rb.prompt(
        prompt_kind="research",
        id6="prmdiv",
        set="prmdiv",
        order=1,
        slug="divergent-status",
        status="superseded",
        disposition="pending",
        when="2026-09-27",
        body="# Divergent Prompt\n\nPrompt body text with explicit diverging metadata status.",
    )

    # Prompt in no lane directory (directly under .aw/records/prompts/) with no status
    no_lane_p = prompts_dir / "20260927-prmnol-01-prmnol-no-lane-prompt.prompt.md"
    no_lane_p.write_text(
        "<!-- aw-managed-prompt: id: prmnol | kind: research -->\n"
        "# No Lane Prompt\n\nPrompt sitting directly in prompts root.\n",
        encoding="utf-8",
    )

    # Walkthrough file for generic type non-leakage verification
    walkthroughs_dir.mkdir(parents=True, exist_ok=True)
    wt_p = walkthroughs_dir / "20260927-wt0001-01-wt0001-sample-flow.walkthrough.md"
    wt_p.write_text(
        "# Sample Walkthrough\n\nWalkthrough body without status.\n",
        encoding="utf-8",
    )

    return repo


def test_all_five_lanes_render_status(tmp_repo: Path) -> None:
    """(a) Each of the five lanes renders its own lane word in the status column."""
    term = Term(color=False)
    args = _make_args(tmp_repo)
    lines, paths, _ = cli._find_type_records(tmp_repo, "prompts", [], args, term)

    path_to_line = dict(zip(paths, lines))
    lanes = ["pending", "executed", "reusable", "superseded", "not-executed"]

    for lane in lanes:
        id6 = f"pr{lane[:4]}"
        expected_rel = f".aw/records/prompts/{lane}/20260927-{id6}-01-{id6}-{lane}-prompt.prompt.md"
        assert (
            expected_rel in path_to_line
        ), f"Missing path for lane {lane}: {expected_rel}"
        line = path_to_line[expected_rel]
        tokens = line.split()
        assert (
            tokens[1] == lane
        ), f"Expected status column '{lane}', got '{tokens[1]}' in line: {line}"


def test_divergent_bullet_status_takes_precedence_over_lane(tmp_repo: Path) -> None:
    """(b) A prompt carrying an explicit - Status: bullet that disagrees with its lane renders the bullet value."""
    term = Term(color=False)
    args = _make_args(tmp_repo)
    lines, paths, _ = cli._find_type_records(tmp_repo, "prompts", [], args, term)

    div_rel = ".aw/records/prompts/pending/20260927-prmdiv-01-prmdiv-divergent-status.prompt.md"
    path_to_line = dict(zip(paths, lines))
    assert div_rel in path_to_line
    line = path_to_line[div_rel]
    assert "superseded" in line
    # Must NOT report pending from its directory
    tokens = line.split()
    assert tokens[1] == "superseded"


def test_prompt_in_no_lane_renders_dash(tmp_repo: Path) -> None:
    """(c) A prompt in no lane directory still renders '-' rather than raising."""
    term = Term(color=False)
    args = _make_args(tmp_repo)
    lines, paths, _ = cli._find_type_records(tmp_repo, "prompts", [], args, term)

    no_lane_rel = (
        ".aw/records/prompts/20260927-prmnol-01-prmnol-no-lane-prompt.prompt.md"
    )
    path_to_line = dict(zip(paths, lines))
    assert no_lane_rel in path_to_line
    line = path_to_line[no_lane_rel]
    tokens = line.split()
    assert tokens[1] == "-"


def test_status_filter_matches_each_lane(tmp_repo: Path) -> None:
    """(d) --status <lane> returns exactly the matching rows, covering the filter."""
    term = Term(color=False)

    # pending: only the standard pending prompt (divergent prompt has bullet superseded)
    args = _make_args(tmp_repo, status="pending")
    lines, paths, _ = cli._find_type_records(tmp_repo, "prompts", [], args, term)
    assert len(paths) == 1
    assert (
        paths[0]
        == ".aw/records/prompts/pending/20260927-prpend-01-prpend-pending-prompt.prompt.md"
    )

    # executed: exactly 1
    args = _make_args(tmp_repo, status="executed")
    lines, paths, _ = cli._find_type_records(tmp_repo, "prompts", [], args, term)
    assert len(paths) == 1
    assert (
        paths[0]
        == ".aw/records/prompts/executed/20260927-prexec-01-prexec-executed-prompt.prompt.md"
    )

    # reusable: exactly 1
    args = _make_args(tmp_repo, status="reusable")
    lines, paths, _ = cli._find_type_records(tmp_repo, "prompts", [], args, term)
    assert len(paths) == 1
    assert (
        paths[0]
        == ".aw/records/prompts/reusable/20260927-prreus-01-prreus-reusable-prompt.prompt.md"
    )

    # not-executed: exactly 1
    args = _make_args(tmp_repo, status="not-executed")
    lines, paths, _ = cli._find_type_records(tmp_repo, "prompts", [], args, term)
    assert len(paths) == 1
    assert (
        paths[0]
        == ".aw/records/prompts/not-executed/20260927-prnot--01-prnot--not-executed-prompt.prompt.md"
    )

    # superseded: matches the superseded-lane prompt AND the divergent prompt with bullet superseded
    args = _make_args(tmp_repo, status="superseded")
    lines, paths, _ = cli._find_type_records(tmp_repo, "prompts", [], args, term)
    assert len(paths) == 2
    assert set(paths) == {
        ".aw/records/prompts/superseded/20260927-prsupe-01-prsupe-superseded-prompt.prompt.md",
        ".aw/records/prompts/pending/20260927-prmdiv-01-prmdiv-divergent-status.prompt.md",
    }


def test_status_filter_case_variant(tmp_repo: Path) -> None:
    """(g) A case-variant --status argument (e.g. PENDING) returns the same rows as lowercase."""
    term = Term(color=False)
    args_lower = _make_args(tmp_repo, status="pending")
    _, paths_lower, _ = cli._find_type_records(
        tmp_repo, "prompts", [], args_lower, term
    )

    args_upper = _make_args(tmp_repo, status="PENDING")
    _, paths_upper, _ = cli._find_type_records(
        tmp_repo, "prompts", [], args_upper, term
    )

    assert paths_lower == paths_upper
    assert len(paths_upper) == 1


def test_walkthroughs_generic_type_column_and_filter_non_leakage(
    tmp_repo: Path,
) -> None:
    """(e) Non-prompts generic type (walkthroughs) renders '-' in status column.
    (f) --status <lane> against walkthroughs returns nothing (filter non-leakage).
    """
    term = Term(color=False)

    # (e) Column rendering: status is '-'
    args_all = _make_args(tmp_repo)
    lines, paths, _ = cli._find_type_records(
        tmp_repo, "walkthroughs", [], args_all, term
    )
    assert len(lines) == 1
    assert (
        paths[0]
        == ".aw/records/walkthroughs/20260927-wt0001-01-wt0001-sample-flow.walkthrough.md"
    )
    tokens = lines[0].split()
    assert tokens[1] == "-"

    # (f) Filter non-leakage: --status pending returns 0 rows
    for lane in ("pending", "executed", "reusable", "superseded", "not-executed"):
        args_filter = _make_args(tmp_repo, status=lane)
        flines, fpaths, _ = cli._find_type_records(
            tmp_repo, "walkthroughs", [], args_filter, term
        )
        assert (
            len(flines) == 0
        ), f"Expected 0 walkthroughs for status '{lane}', got: {flines}"
        assert len(fpaths) == 0


def test_prompt_id6_rendered_for_existing_fixture_prompts(tmp_repo: Path) -> None:
    """Assert tokens[2] (id6 cell) for every prompt that tmp_repo writes.

    The 5 lanes write prpend, prexec, prreus, prsupe, and prnot-.
    prnot- is rejected by ID6_RE (contains a hyphen), so it resolves to '-' by design.
    The divergent prompt writes prmdiv, and the no-lane prompt writes prmnol.
    """
    term = Term(color=False)
    args = _make_args(tmp_repo)
    lines, paths, _ = cli._find_type_records(tmp_repo, "prompts", [], args, term)
    path_to_line = dict(zip(paths, lines))

    lanes = ["pending", "executed", "reusable", "superseded", "not-executed"]
    for lane in lanes:
        id6 = f"pr{lane[:4]}"
        expected_rel = f".aw/records/prompts/{lane}/20260927-{id6}-01-{id6}-{lane}-prompt.prompt.md"
        assert expected_rel in path_to_line
        tokens = path_to_line[expected_rel].split()
        expected_id6 = "-" if id6 == "prnot-" else id6
        assert (
            tokens[2] == expected_id6
        ), f"Expected id6 '{expected_id6}' for {lane}, got '{tokens[2]}' in: {path_to_line[expected_rel]}"

    # Divergent prompt
    div_rel = ".aw/records/prompts/pending/20260927-prmdiv-01-prmdiv-divergent-status.prompt.md"
    assert div_rel in path_to_line
    div_tokens = path_to_line[div_rel].split()
    assert (
        div_tokens[2] == "prmdiv"
    ), f"Expected id6 'prmdiv', got '{div_tokens[2]}' in: {path_to_line[div_rel]}"

    # No-lane prompt
    no_lane_rel = (
        ".aw/records/prompts/20260927-prmnol-01-prmnol-no-lane-prompt.prompt.md"
    )
    assert no_lane_rel in path_to_line
    no_lane_tokens = path_to_line[no_lane_rel].split()
    assert (
        no_lane_tokens[2] == "prmnol"
    ), f"Expected id6 'prmnol', got '{no_lane_tokens[2]}' in: {path_to_line[no_lane_rel]}"


def test_prompt_id6_resolution_paths_and_filters(tmp_path: Path) -> None:
    """Test the 4 resolution paths not covered by tmp_repo, plus --id and --set filters:
    (a) comment Id AND matching filename slot (pr0001)
    (b) comment Id (pr0002) and legacy YYYYMMDD-HHMM-NN-<slug> filename with no id6 slot
    (c) no metadata comment, id6 in filename slot only (pr0003, digit-bearing)
    (d) comment Id (pr0004) and Set (set004) whose body quotes - Id: bogus1 and - Set: bogus2
    """
    import json

    repo = tmp_path / "repo"
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n",
        encoding="utf-8",
    )
    rb = RecordBuilder(repo)
    prompts_dir = repo / ".aw" / "records" / "prompts" / "executed"
    prompts_dir.mkdir(parents=True, exist_ok=True)

    # (a) comment Id AND matching filename slot
    rb.prompt(
        prompt_kind="research",
        id6="pr0001",
        set="pr0001",
        order=1,
        slug="matching-slot",
        status="executed",
        disposition="executed",
        when="2026-09-27",
        body="# Matching Prompt\n\nPrompt with matching comment and slot.",
    )

    # (b) comment Id and legacy YYYYMMDD-HHMM-NN-<slug> filename (no id6 slot)
    pb = prompts_dir / "20260810-1958-01-legacy-format.prompt.md"
    pb.write_text(
        RecordBuilder().prompt(
            prompt_kind="research",
            id6="pr0002",
            status="executed",
            when="2026-08-10",
            body="# Legacy Prompt\n\nLegacy name without id6 slot.",
            text_only=True,
        ),
        encoding="utf-8",
    )

    # (c) no metadata comment, id6 exists only in filename slot (digit-bearing id6)
    pc = prompts_dir / "20260927-pr0003-01-pr0003-slot-only.prompt.md"
    pc.write_text(
        "# Slot Only Prompt\n\nPrompt with no leading comment, only filename slot.\n",
        encoding="utf-8",
    )

    # (d) comment Id and Set, body quotes - Id: and - Set: bullets above first ## heading
    from agent_workflows import artifact_meta

    pd_created = rb.prompt(
        prompt_kind="research",
        id6="pr0004",
        set="set004",
        order=1,
        slug="quoted-bullets",
        status="executed",
        disposition="executed",
        when="2026-09-27",
        body="# Quoted Bullets Prompt\n\n- Id: bogus1\n- Set: bogus2\n\n## Real Section\n\nBody content after heading.",
    )
    pd = prompts_dir / "20260927-pr0004-01-pr0004-quoted-bullets.prompt.md"
    if pd_created != pd:
        pd_created.rename(pd)
        artifact_meta.append(
            "pr0004",
            [
                {
                    "op": "rename",
                    "verb": "rename",
                    "path": f"prompts/executed/{pd.name}",
                    "message": "rename prompt fixture",
                }
            ],
            actor={"tool": "test"},
            project_context=artifact_meta.legacy_context(repo),
        )

    term = Term(color=False)
    args_all = _make_args(repo)
    lines, paths, _ = cli._find_type_records(repo, "prompts", [], args_all, term)
    path_to_line = dict(zip(paths, lines))

    # Assert id6 cell (tokens[2]) for each case
    rel_a = (
        ".aw/records/prompts/executed/20260927-pr0001-01-pr0001-matching-slot.prompt.md"
    )
    assert rel_a in path_to_line
    assert (
        path_to_line[rel_a].split()[2] == "pr0001"
    ), f"Expected id6 'pr0001', got '{path_to_line[rel_a].split()[2]}'"

    rel_b = ".aw/records/prompts/executed/20260810-1958-01-legacy-format.prompt.md"
    assert rel_b in path_to_line
    assert (
        path_to_line[rel_b].split()[2] == "pr0002"
    ), f"Expected id6 'pr0002', got '{path_to_line[rel_b].split()[2]}'"

    rel_c = ".aw/records/prompts/executed/20260927-pr0003-01-pr0003-slot-only.prompt.md"
    assert rel_c in path_to_line
    assert (
        path_to_line[rel_c].split()[2] == "pr0003"
    ), f"Expected id6 'pr0003', got '{path_to_line[rel_c].split()[2]}'"

    rel_d = ".aw/records/prompts/executed/20260927-pr0004-01-pr0004-quoted-bullets.prompt.md"
    assert rel_d in path_to_line
    assert (
        path_to_line[rel_d].split()[2] == "pr0004"
    ), f"Expected id6 'pr0004', got '{path_to_line[rel_d].split()[2]}'"

    # Filter test: --id matches
    args_id = _make_args(repo, id="pr0001")
    lines_id, paths_id, _ = cli._find_type_records(repo, "prompts", [], args_id, term)
    assert len(paths_id) == 1, f"Expected 1 match for --id pr0001, got {len(paths_id)}"
    assert paths_id[0] == rel_a

    # Filter test: --set matches
    args_set = _make_args(repo, set="set004")
    lines_set, paths_set, _ = cli._find_type_records(
        repo, "prompts", [], args_set, term
    )
    assert (
        len(paths_set) == 1
    ), f"Expected 1 match for --set set004, got {len(paths_set)}"
    assert paths_set[0] == rel_d
