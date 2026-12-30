"""Behavioral tests: `aw show --history` displays current filenames for renamed legacy citations.

Spec `45xew-rij49` AC-41 case 4 (OQ-27, OQ-28), plan `71jev-pop83`, backlog `45buw-six18`. An imported history
line that cites a legacy-timestamp filename which migration later renamed keeps its raw text in
storage and in every structured output, while the human `aw show --history` table displays the
artifact's CURRENT clustered filename.

Every case builds a temp repository, drives `cli.main` (or the `meta_cli` functions it calls), and
asserts on stdout, exit codes, parsed JSON and files on disk. No test reads production source.

Log-format fixtures are written directly from `artifact_meta.encode_event` lines plus a two-key
front-matter mirror, as `tests/test_show_history.py` does, so they do not depend on which format
`artifact_meta.append` writes in an unmigrated repository.
"""

from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple
from unittest.mock import patch

import pytest

from agent_workflows import artifact_meta, cli, meta_cli

pytestmark = pytest.mark.core

# Artifact renamed by migration: `checkpoint` at the old path (seq 0), then `rename` (seq 1).
SPEC_ID = "sp0001"
SPEC_OLD = "20260727-1910-01-old-spec.spec.md"
SPEC_NEW = f"20260727-{SPEC_ID}-01-{SPEC_ID}-old-spec.spec.md"
SPEC_OLD_REL = f"specs/approved/{SPEC_OLD}"
SPEC_NEW_REL = f"specs/approved/{SPEC_NEW}"

# Artifact renamed after a log-era `create`: `create` (seq 1), then `rename` (seq 2).
PLAN_ID = "pl0002"
PLAN_OLD = "20261101-1200-01-old-plan.ipd.md"
PLAN_NEW = f"20261101-pset-01-{PLAN_ID}-old-plan.ipd.md"
PLAN_OLD_REL = f"plans/pending/{PLAN_OLD}"
PLAN_NEW_REL = f"plans/pending/{PLAN_NEW}"

# Artifact that only changed disposition directory: same basename before and after.
MOVED_ID = "mv0003"
MOVED_NAME = f"20261102-pset-03-{MOVED_ID}-moved-plan.ipd.md"

# Two artifacts renamed away from the SAME old basename in different directories.
AMB_A, AMB_B = "am0004", "am0005"
AMB_OLD = "20261103-0900-01-shared-name.spec.md"
AMB_A_NEW = f"20261103-{AMB_A}-01-{AMB_A}-shared-name.spec.md"
AMB_B_NEW = f"20261103-{AMB_B}-01-{AMB_B}-shared-name.spec.md"

# Legacy (pre-log) artifact whose imported history cites the renamed files.
CITER_ID = "hx0001"
CITER_NAME = f"20261106-hxset-01-{CITER_ID}-legacy-plan.ipd.md"


def _run(repo: Path, argv: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdout", out), patch("sys.stderr", err):
        rc = cli.main(["show"] + argv + ["--dir", str(repo)])
    return rc, out.getvalue(), err.getvalue()


def _repo(tmp_path: Path) -> Path:
    repo = (tmp_path / "repo").resolve()
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    return repo


def _records(repo: Path) -> Path:
    return repo / ".aw" / "records"


def _ev(seq: int, op: str, **extra: Any) -> Dict[str, Any]:
    ev: Dict[str, Any] = {
        "v": 1,
        "seq": seq,
        "append": seq,
        "at": f"2026-11-09T12:00:{seq:02d}Z",
        "actor": {"tool": "aw migrate metadata"},
        "op": op,
    }
    ev.update(extra)
    return ev


def _write_log_artifact(
    repo: Path, id6: str, events: List[Dict[str, Any]], status: str
) -> None:
    records = _records(repo)
    (records / "meta").mkdir(parents=True, exist_ok=True)
    (records / "meta" / f"{id6}.jsonl").write_text(
        "".join(artifact_meta.encode_event(e) for e in events), encoding="utf-8"
    )
    current = records / str(events[-1].get("path") or events[0]["path"])
    for e in events:
        if e.get("path"):
            current = records / str(e["path"])
    current.parent.mkdir(parents=True, exist_ok=True)
    current.write_text(
        f"---\nid: {id6}\nstatus: {status}\n---\n# Record {id6}\n\nBody.\n",
        encoding="utf-8",
    )


def _write_renamed_spec(repo: Path) -> None:
    _write_log_artifact(
        repo,
        SPEC_ID,
        [
            _ev(
                0,
                "checkpoint",
                path=SPEC_OLD_REL,
                fields={
                    "id": SPEC_ID,
                    "type": "spec",
                    "status": "approved",
                    "title": "Old spec",
                },
            ),
            _ev(1, "rename", verb="rename", path=SPEC_NEW_REL),
        ],
        "approved",
    )


def _write_renamed_plan(repo: Path) -> None:
    _write_log_artifact(
        repo,
        PLAN_ID,
        [
            _ev(
                1,
                "create",
                path=PLAN_OLD_REL,
                fields={
                    "id": PLAN_ID,
                    "type": "ipd",
                    "status": "draft",
                    "set": "pset",
                    "order": 1,
                    "title": "Old plan",
                },
            ),
            _ev(2, "rename", verb="rename", path=PLAN_NEW_REL),
        ],
        "draft",
    )


def _write_moved_plan(repo: Path) -> None:
    _write_log_artifact(
        repo,
        MOVED_ID,
        [
            _ev(
                1,
                "create",
                path=f"plans/pending/{MOVED_NAME}",
                fields={
                    "id": MOVED_ID,
                    "type": "ipd",
                    "status": "approved",
                    "set": "pset",
                    "order": 3,
                    "title": "Moved plan",
                },
            ),
            _ev(
                2,
                "transition",
                path=f"plans/executed/{MOVED_NAME}",
                **{"from": "approved", "to": "executed"},
            ),
            _ev(
                3,
                "finalize",
                append=2,
                at="2026-11-09T12:00:02Z",
                changed_paths=[],
                scope_result="within",
                out_of_scope_paths=[],
                widened_paths=[],
                items=[],
                turns=[],
            ),
        ],
        "executed",
    )


def _write_ambiguous_specs(repo: Path) -> None:
    for id6, folder, new in (
        (AMB_A, "approved", AMB_A_NEW),
        (AMB_B, "draft", AMB_B_NEW),
    ):
        _write_log_artifact(
            repo,
            id6,
            [
                _ev(
                    0,
                    "checkpoint",
                    path=f"specs/{folder}/{AMB_OLD}",
                    fields={
                        "id": id6,
                        "type": "spec",
                        "status": folder,
                        "title": f"Shared {id6}",
                    },
                ),
                _ev(1, "rename", verb="rename", path=f"specs/{folder}/{new}"),
            ],
            folder,
        )


def _write_citer(repo: Path, lines: List[str]) -> Path:
    at = "2026-11-09T12:00:00Z"
    events: List[Dict[str, Any]] = [
        _ev(
            0,
            "checkpoint",
            append=0,
            at=at,
            path=f"plans/pending/{CITER_NAME}",
            fields={
                "id": CITER_ID,
                "type": "ipd",
                "status": "approved",
                "set": "hxset",
                "order": 1,
                "title": "Legacy plan",
            },
        )
    ]
    for pos, raw_line in enumerate(lines):
        events.append(
            _ev(
                pos + 1,
                "legacy",
                append=0,
                at=at,
                source="history",
                position=pos,
                ordering_confidence="unknown",
                line=raw_line,
            )
        )
    _write_log_artifact(repo, CITER_ID, events, "approved")
    return _records(repo) / "plans" / "pending" / CITER_NAME


CITE_BASENAME = f"- 2026-11-03 approved (aw set): supersedes {SPEC_OLD} per review"
CITE_REL = f"- 2026-11-02 to-review (author): see {SPEC_OLD_REL} and {PLAN_OLD_REL}."
CITE_PREFIXED = (
    f"- 2026-11-01 draft (author): from `.aw/records/{SPEC_OLD_REL}` "
    f"and ({PLAN_OLD})"
)
CITER_LINES = [CITE_BASENAME, CITE_REL, CITE_PREFIXED]


def _renamed_repo(tmp_path: Path) -> Path:
    repo = _repo(tmp_path)
    _write_renamed_spec(repo)
    _write_renamed_plan(repo)
    _write_citer(repo, CITER_LINES)
    return repo


def _detail_lines(out: str) -> List[str]:
    return [ln for ln in out.splitlines() if " legacy " in ln]


# ---------------------------------------------------------------------------------------------
# (a) human output displays the current clustered filename
# ---------------------------------------------------------------------------------------------


def test_cli_history_displays_current_filenames_for_renamed_citations(
    tmp_path: Path,
) -> None:
    repo = _renamed_repo(tmp_path)
    rc, out, _ = _run(repo, [CITER_ID, "--history"])
    assert rc == 0, out
    rows = _detail_lines(out)
    assert len(rows) == 3
    assert f"supersedes {SPEC_NEW} per review" in rows[0]
    assert f"see {SPEC_NEW_REL} and {PLAN_NEW_REL}." in rows[1]
    assert f"from `.aw/records/{SPEC_NEW_REL}` and ({PLAN_NEW})" in rows[2]
    assert SPEC_OLD not in out and PLAN_OLD not in out


def test_render_history_human_of_show_history_displays_current_filenames(
    tmp_path: Path,
) -> None:
    repo = _renamed_repo(tmp_path)
    text = meta_cli.render_history_human(meta_cli.show_history(repo, CITER_ID))
    assert f"supersedes {SPEC_NEW} per review" in text
    assert f".aw/records/{SPEC_NEW_REL}" in text
    assert f"({PLAN_NEW})" in text
    assert SPEC_OLD not in text and PLAN_OLD not in text
    # An explicit empty map renders the stored text verbatim.
    raw = meta_cli.render_history_human(
        meta_cli.show_history(repo, CITER_ID), rename_map={}
    )
    assert CITE_BASENAME in raw and CITE_REL in raw and CITE_PREFIXED in raw


def test_renamed_artifact_own_history_still_renders(tmp_path: Path) -> None:
    repo = _renamed_repo(tmp_path)
    rc, out, _ = _run(repo, [SPEC_ID, "--history"])
    assert rc == 0
    assert f"== {SPEC_NEW_REL} ({SPEC_ID}" in out
    assert "checkpoint" in out and "rename" in out


def test_display_replacement_is_neutralized(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write_renamed_spec(repo)
    _write_citer(repo, [f"- 2026-11-04 note (author): bell\x07 then {SPEC_OLD}"])
    rc, out, _ = _run(repo, [CITER_ID, "--history"])
    assert rc == 0
    assert f"bell\ufffd then {SPEC_NEW}" in out
    assert "\x07" not in out


# ---------------------------------------------------------------------------------------------
# (b) storage and structured outputs keep the raw message byte for byte
# ---------------------------------------------------------------------------------------------


def test_stored_history_keeps_raw_legacy_filenames(tmp_path: Path) -> None:
    repo = _renamed_repo(tmp_path)
    citer = _records(repo) / "plans" / "pending" / CITER_NAME
    log = _records(repo) / "meta" / f"{CITER_ID}.jsonl"
    before_md = citer.read_bytes()
    before_log = log.read_bytes()
    rc, out, _ = _run(repo, [CITER_ID, "--history"])
    assert rc == 0, out
    assert citer.read_bytes() == before_md
    assert log.read_bytes() == before_log
    rows = artifact_meta.history(CITER_ID, project_context=meta_cli.meta_context(repo))
    lines = [r.get("line") for r in rows if r.get("op") == "legacy"]
    assert lines == CITER_LINES


@pytest.mark.parametrize(
    "argv",
    [
        ["--format", "json", "--history"],
        ["--json", "--history"],
    ],
)
def test_json_outputs_keep_raw_message_and_schema(
    tmp_path: Path, argv: List[str]
) -> None:
    repo = _renamed_repo(tmp_path)
    rc, out, _ = _run(repo, [CITER_ID] + argv)
    assert rc == 0, out
    doc = json.loads(out)
    assert set(doc["data"]) == {"selector", "records"}
    [rec] = doc["data"]["records"]
    assert [
        e["message"] for e in rec["history"] if e.get("op") == "legacy"
    ] == CITER_LINES
    assert SPEC_NEW not in out and PLAN_NEW not in out


def test_show_history_data_carries_no_rename_map(tmp_path: Path) -> None:
    repo = _renamed_repo(tmp_path)
    res = meta_cli.show_history(repo, CITER_ID)
    assert set(res.data) == {"selector", "records"}
    serialized = json.dumps(res.to_dict())
    assert SPEC_NEW not in serialized and PLAN_NEW not in serialized
    assert [
        e["message"]
        for e in res.data["records"][0]["history"]
        if e.get("op") == "legacy"
    ] == CITER_LINES


def test_agent_output_is_unchanged_by_rename_display(tmp_path: Path) -> None:
    repo = _renamed_repo(tmp_path)
    rc, out, _ = _run(repo, [CITER_ID, "--history", "--agent"])
    assert rc == 0
    assert f"{CITER_ID}-events:4" in out
    assert SPEC_NEW not in out and PLAN_NEW not in out


# ---------------------------------------------------------------------------------------------
# (c) non-renamed names, disposition moves, lookalikes and ambiguous basenames stay verbatim
# ---------------------------------------------------------------------------------------------


def test_non_renamed_moves_lookalikes_and_ambiguous_basenames_stay_verbatim(
    tmp_path: Path,
) -> None:
    repo = _repo(tmp_path)
    _write_renamed_spec(repo)
    _write_moved_plan(repo)
    _write_ambiguous_specs(repo)
    lines = [
        f"- 2026-11-05 note (author): moved plans/pending/{MOVED_NAME} done",
        f"- 2026-11-04 note (author): lookalikes x{SPEC_OLD} and {SPEC_OLD}.bak and {SPEC_OLD}/sub",
        f"- 2026-11-03 note (author): ambiguous {AMB_OLD} stays",
        "- 2026-11-02 note (author): unrelated 20260101-0000-01-never-renamed.spec.md stays",
        f"- 2026-11-01 note (author): qualified specs/draft/{AMB_OLD} resolves",
    ]
    _write_citer(repo, lines)
    rc, out, _ = _run(repo, [CITER_ID, "--history"])
    assert rc == 0, out
    rows = _detail_lines(out)
    assert len(rows) == 5
    assert f"moved plans/pending/{MOVED_NAME} done" in rows[0]
    assert f"lookalikes x{SPEC_OLD} and {SPEC_OLD}.bak and {SPEC_OLD}/sub" in rows[1]
    assert f"ambiguous {AMB_OLD} stays" in rows[2]
    assert "unrelated 20260101-0000-01-never-renamed.spec.md stays" in rows[3]
    # A path-qualified citation of an ambiguous basename is unique, so it resolves.
    assert f"qualified specs/draft/{AMB_B_NEW} resolves" in rows[4]


def test_map_skips_disposition_moves_and_ambiguous_basenames(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write_renamed_spec(repo)
    _write_moved_plan(repo)
    _write_ambiguous_specs(repo)
    mapping = meta_cli._historical_filename_map(meta_cli.meta_context(repo))
    assert mapping[SPEC_OLD] == SPEC_NEW
    assert mapping[SPEC_OLD_REL] == SPEC_NEW_REL
    assert mapping[f".aw/records/{SPEC_OLD_REL}"] == f".aw/records/{SPEC_NEW_REL}"
    assert AMB_OLD not in mapping
    assert mapping[f"specs/approved/{AMB_OLD}"] == f"specs/approved/{AMB_A_NEW}"
    assert mapping[f"specs/draft/{AMB_OLD}"] == f"specs/draft/{AMB_B_NEW}"
    assert MOVED_NAME not in mapping
    assert f"plans/pending/{MOVED_NAME}" not in mapping


def test_old_basename_still_current_for_another_artifact_is_not_mapped(
    tmp_path: Path,
) -> None:
    repo = _repo(tmp_path)
    _write_renamed_spec(repo)
    # A different artifact currently carries the spec's OLD basename in another folder.
    _write_log_artifact(
        repo,
        "ot0006",
        [
            _ev(
                1,
                "create",
                path=f"specs/draft/{SPEC_OLD}",
                fields={
                    "id": "ot0006",
                    "type": "spec",
                    "status": "draft",
                    "title": "Other",
                },
            )
        ],
        "draft",
    )
    mapping = meta_cli._historical_filename_map(meta_cli.meta_context(repo))
    assert SPEC_OLD not in mapping
    assert mapping[SPEC_OLD_REL] == SPEC_NEW_REL


# ---------------------------------------------------------------------------------------------
# (d) uninitialized, empty, and no-rename repositories
# ---------------------------------------------------------------------------------------------


def test_map_on_empty_repo_is_empty_and_creates_no_cache(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    assert meta_cli._historical_filename_map(meta_cli.meta_context(repo)) == {}
    assert not (repo / ".aw" / "state" / "index.db").exists()


def test_map_on_unmigrated_legacy_repo_is_empty_and_creates_no_cache(
    tmp_path: Path,
) -> None:
    """Repository with imported legacy history events and zero rename events returns {}."""
    repo = _repo(tmp_path)
    _write_citer(repo, CITER_LINES)
    assert meta_cli._historical_filename_map(meta_cli.meta_context(repo)) == {}
    assert not (repo / ".aw" / "state" / "index.db").exists()


def test_unmigrated_legacy_repo_history_renders_verbatim(tmp_path: Path) -> None:
    """Imported legacy history renders verbatim when no rename events exist."""
    repo = _repo(tmp_path)
    _write_citer(repo, CITER_LINES)
    rc, out, _ = _run(repo, [CITER_ID, "--history"])
    assert rc == 0, out
    rows = _detail_lines(out)
    assert len(rows) == 3
    for row, line in zip(rows, CITER_LINES):
        assert row.endswith(line)
