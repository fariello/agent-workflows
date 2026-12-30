"""Behavioral tests for `aw show <ref> --history` and `aw show <ref> --format json` (IPD `90pak-fox29`).

Every case builds a temp repository, drives `cli.main` (or the `meta_cli` functions it calls), and
asserts on stdout, exit codes and parsed JSON. No test reads production source (GUIDING_PRINCIPLES
P16).
"""

from __future__ import annotations

import io
import json
import random
import subprocess
from pathlib import Path
from typing import List, Tuple
from unittest.mock import patch

import pytest

from agent_workflows import artifact_meta, cli, meta_cli
from tests.record_builder import RecordBuilder


PLAN_ID = "hx0001"
LOG_ID = "lg0001"
PLAN_NAME = f"20261106-hxset-01-{PLAN_ID}-plan.ipd.md"
LOG_NAME = f"20261106-hxset-02-{LOG_ID}-log-plan.ipd.md"


def _run(repo: Path, argv: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdout", out), patch("sys.stderr", err):
        rc = cli.main(["show"] + argv + ["--dir", str(repo)])
    return rc, out.getvalue(), err.getvalue()


def _repo(tmp_path: Path) -> Path:
    repo = (tmp_path / "repo").resolve()
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.invalid"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    return repo


def _write_plan_fixture(repo: Path, extra_line: str = "") -> Path:
    history = [
        "- 2026-11-01 draft (author): author-appended oldest line",
        "- 2026-11-02 to-review (author): appended out of date order",
        "- 2026-11-03 approved (aw set): tool-prepended newest line",
    ]
    if extra_line:
        history.append(extra_line)
    return Path(
        RecordBuilder(repo).plan(
            id6=PLAN_ID,
            title="Plan",
            when="2026-11-06",
            status="approved",
            set="hxset",
            order=1,
            slug="plan",
            history=history,
            body="## Goal\n\nBody.\n",
        )
    )


def _log_events(id6: str = LOG_ID, name: str = LOG_NAME) -> List[dict]:
    path = f"plans/pending/{name}"
    return [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-11-06T12:00:00Z",
            "actor": {"tool": "aw"},
            "op": "create",
            "path": path,
            "fields": {
                "id": id6,
                "type": "ipd",
                "status": "draft",
                "set": "hxset",
                "order": 2,
                "title": "Log plan",
            },
        },
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-11-06T12:01:00Z",
            "actor": {"tool": "aw", "model": "m1"},
            "op": "transition",
            "from": "draft",
            "to": "to-review",
            "message": "authored",
        },
        {
            "v": 1,
            "seq": 3,
            "append": 3,
            "at": "2026-11-06T12:02:00Z",
            "actor": {"tool": "aw"},
            "op": "set",
            "fields": {"blocks_release": "next"},
        },
        {
            "v": 1,
            "seq": 4,
            "append": 4,
            "at": "2026-11-06T12:03:00Z",
            "actor": {"tool": "aw"},
            "op": "review",
            "review_kind": "gate",
            "round": 1,
            "verdict": "APPROVE",
        },
    ]


def _write_log_plan(repo: Path, *, shuffle: bool = False) -> Path:
    records = repo / ".aw" / "records"
    (records / "meta").mkdir(parents=True, exist_ok=True)
    lines = [artifact_meta.encode_event(e) for e in _log_events()]
    if shuffle:
        rnd = random.Random(7)
        while lines == sorted(lines, key=lambda s: json.loads(s)["seq"]):
            rnd.shuffle(lines)
    log = records / "meta" / f"{LOG_ID}.jsonl"
    log.write_text("".join(lines), encoding="utf-8")
    mirror = artifact_meta.render_in_file_mirror(LOG_ID, "ipd", "to-review")
    (records / "plans" / "pending" / LOG_NAME).write_text(
        mirror + "\n# IPD: Log plan\n\nBody.\n",
        encoding="utf-8",
    )
    return log


# ---------------------------------------------------------------------------------------------
# meta_cli functions (V-02: `-k meta_cli`)
# ---------------------------------------------------------------------------------------------


@pytest.mark.core
def test_meta_cli_show_history_returns_events_in_seq_order(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write_log_plan(repo, shuffle=True)
    res = meta_cli.show_history(repo, LOG_ID)
    assert res.exit_code == 0
    [rec] = res.data["records"]
    assert [e["seq"] for e in rec["history"]] == [1, 2, 3, 4]
    assert (
        rec["history"][1]["from"] == "draft" and rec["history"][1]["to"] == "to-review"
    )
    assert rec["history"][1]["actor"] == {"tool": "aw", "model": "m1"}


@pytest.mark.core
def test_meta_cli_neutralizes_control_characters_in_imported_lines(
    tmp_path: Path,
) -> None:
    repo = _repo(tmp_path)
    log = _write_log_plan(repo)
    ctrl_ev = {
        "v": 1,
        "seq": 5,
        "append": 5,
        "at": "2026-11-06T12:04:00Z",
        "actor": {"tool": "aw"},
        "op": "note",
        "message": "2026-11-04 note (author): bell\x07here",
    }
    log.write_text(
        log.read_text(encoding="utf-8") + artifact_meta.encode_event(ctrl_ev),
        encoding="utf-8",
    )
    res = meta_cli.show_history(repo, LOG_ID)
    assert res.exit_code == 0
    messages = [
        e.get("message", "")
        for e in res.data["records"][0]["history"]
        if e.get("message")
    ]
    assert "2026-11-04 note (author): bell\ufffdhere" in messages
    assert not any("\x07" in m for m in messages)


@pytest.mark.core
def test_meta_cli_invalid_record_exits_2_naming_defect(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    log = _write_log_plan(repo)
    lines = log.read_text(encoding="utf-8").splitlines(keepends=True)
    log.write_text(lines[0] + lines[2], encoding="utf-8")  # seq gap: 1 then 3
    res = meta_cli.show_history(repo, LOG_ID)
    assert res.exit_code == 2
    assert res.diagnostics and res.diagnostics[0].rule == "invalid-record"
    assert "seq-gap" in res.diagnostics[0].detail
    js = meta_cli.show_json(repo, LOG_ID)
    assert js.exit_code == 2 and "seq-gap" in js.data["records"][0]["defect"]


@pytest.mark.core
def test_meta_cli_show_json_returns_replayed_state(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write_log_plan(repo)
    res = meta_cli.show_json(repo, LOG_ID, history=True)
    [rec] = res.data["records"]
    assert rec["status"] == "to-review"
    assert rec["set"] == "hxset" and rec["order"] == 2
    assert rec["fields"]["blocks_release"] == "next"
    assert rec["valid"] is True and rec["defect"] is None
    assert len(rec["history"]) == 4


# ---------------------------------------------------------------------------------------------
# E-04 (b) to (g): CLI behavior
# ---------------------------------------------------------------------------------------------


@pytest.mark.core
def test_b_log_events_in_seq_order_when_shuffled_on_disk(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    log = _write_log_plan(repo, shuffle=True)
    on_disk = [
        json.loads(s)["seq"] for s in log.read_text(encoding="utf-8").splitlines()
    ]
    assert on_disk != sorted(on_disk)
    rc, out, _ = _run(repo, [LOG_ID, "--history"])
    assert rc == 0
    rows = [ln.split()[0] for ln in out.splitlines() if ln.strip()[:1].isdigit()]
    assert rows == ["1", "2", "3", "4"]
    assert "draft -> to-review" in out


def test_c_review_rounds_are_events_of_the_subject(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write_plan_fixture(repo)
    reviews = repo / ".aw" / "records" / "reviews"
    reviews.mkdir(parents=True, exist_ok=True)
    (reviews / f"20261106-hxset-01-{PLAN_ID}-plan.review.md").write_text(
        str(
            RecordBuilder().review(
                subject=PLAN_ID,
                subject_type="ipd",
                verdict="APPROVE",
                reviewer="r1",
                rounds=[{"number": 1}, {"number": 2}],
                text_only=True,
            )
        ),
        encoding="utf-8",
    )
    artifact_meta.append(
        PLAN_ID,
        [
            {"op": "review", "round": 1, "review_kind": "gate", "reviewer": "r1"},
            {
                "op": "review",
                "round": 2,
                "review_kind": "gate",
                "reviewer": "r1",
                "verdict": "APPROVE",
            },
        ],
        dry_run=False,
        project_context=artifact_meta.legacy_context(repo),
        actor={"tool": "test"},
    )
    rc, out, _ = _run(repo, [PLAN_ID, "--history", "--format", "json"])
    assert rc == 0
    data = json.loads(out)["data"]["records"]
    assert [r["id6"] for r in data] == [
        PLAN_ID
    ]  # no separate record for the review file
    review_events = [e for e in data[0]["history"] if e["op"] == "review"]
    assert [e["round"] for e in review_events] == [1, 2]
    assert review_events[-1]["verdict"] == "APPROVE"
    assert "verdict" not in review_events[0]


@pytest.mark.core
def test_d_format_json_round_trips(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write_log_plan(repo)
    rc, out, _ = _run(repo, [LOG_ID, "--format", "json"])
    assert rc == 0
    doc = json.loads(out)
    [rec] = doc["data"]["records"]
    assert rec["status"] == "to-review"
    assert "fields" in rec and "history" not in rec
    assert json.loads(json.dumps(doc)) == doc
    rc2, out2, _ = _run(repo, [LOG_ID, "--format", "json", "--history"])
    assert rc2 == 0 and len(json.loads(out2)["data"]["records"][0]["history"]) == 4


@pytest.mark.core
def test_e_corrupt_log_exits_2_and_names_defect_never_stale(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    log = _write_log_plan(repo)
    rc0, out0, _ = _run(repo, [LOG_ID, "--history"])
    assert rc0 == 0 and "to-review" in out0  # warm cache with valid state
    log.write_text(log.read_text(encoding="utf-8") + "{not json\n", encoding="utf-8")
    rc, out, err = _run(repo, [LOG_ID, "--history"])
    assert rc == 2
    assert "invalid record" in out
    assert "draft -> to-review" not in out
    rc_a, out_a, _ = _run(repo, [LOG_ID, "--history", "--agent"])
    rec = json.loads(out_a.strip().splitlines()[-1])
    assert (
        rc_a == 2
        and rec["exit"] == 2
        and rec["diagnostics"][0]["rule"] == "invalid-record"
    )


def test_f_missing_cache_gives_same_output_as_warm(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write_log_plan(repo)
    _write_plan_fixture(repo)
    _, warm1, _ = _run(repo, [LOG_ID, "--history", "--format", "json"])
    _, warm2, _ = _run(repo, [LOG_ID, "--history", "--format", "json"])
    db = repo / ".aw" / "state" / "index.db"
    assert db.is_file()
    db.unlink()
    _, cold, _ = _run(repo, [LOG_ID, "--history", "--format", "json"])
    assert warm1 == warm2 == cold
    db.write_bytes(b"garbage, not sqlite")
    rc, corrupt, _ = _run(repo, [LOG_ID, "--history", "--format", "json"])
    assert rc == 0 and corrupt == warm1


@pytest.mark.core
def test_g_staged_log_edit_appears_on_next_call_without_rebuild(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    log = _write_log_plan(repo)
    _, before, _ = _run(repo, [LOG_ID, "--history", "--agent"])
    assert f"{LOG_ID}-events:4" in before
    nxt = {
        "v": 1,
        "seq": 5,
        "append": 5,
        "at": "2026-11-06T12:04:00Z",
        "actor": {"tool": "aw"},
        "op": "note",
        "message": "added outside artifact_meta",
    }
    log.write_text(
        log.read_text(encoding="utf-8") + artifact_meta.encode_event(nxt),
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(repo), "add", str(log)], check=True)
    rc, after, _ = _run(repo, [LOG_ID, "--history"])
    assert rc == 0
    assert "added outside artifact_meta" in after


@pytest.mark.core
def test_unknown_selector_keeps_zero_match_refusal(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write_log_plan(repo)
    rc, out, _ = _run(repo, ["zz9999", "--history", "--agent"])
    rec = json.loads(out.strip().splitlines()[-1])
    assert (
        rc == 2 and rec["kind"] == "error" and rec["unresolved_selectors"] == ["zz9999"]
    )


def test_set_selector_returns_every_match(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write_log_plan(repo)
    _write_plan_fixture(repo)
    rc, out, _ = _run(repo, ["hxset", "--history", "--format", "json"])
    assert rc == 0
    assert sorted(r["id6"] for r in json.loads(out)["data"]["records"]) == sorted(
        [LOG_ID, PLAN_ID]
    )


# ---------------------------------------------------------------------------------------------
# Cache freshness regressions found while building these commands (fixed in `artifact_meta`)
# ---------------------------------------------------------------------------------------------


def test_record_still_shown_after_git_mv_between_dispositions(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write_plan_fixture(repo)
    subprocess.run(["git", "add", ".aw/records"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "seed plan"], cwd=repo, check=True)
    assert _run(repo, [PLAN_ID, "--history"])[0] == 0  # warm the cache
    ctx = artifact_meta.legacy_context(repo)
    res = artifact_meta.append(
        PLAN_ID,
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": f"plans/executed/{PLAN_NAME}",
            },
            {
                "op": "finalize",
                "changed_paths": [],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": [],
                "turns": [],
            },
        ],
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res.get("committed")
    rc, out, _ = _run(repo, [PLAN_ID, "--format", "json"])
    assert rc == 0
    assert (
        json.loads(out)["data"]["records"][0]["path"] == f"plans/executed/{PLAN_NAME}"
    )


def test_record_still_shown_after_its_review_file_changes(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write_plan_fixture(repo)
    rv = Path(
        RecordBuilder(repo).review(
            subject=PLAN_ID,
            subject_type="ipd",
            verdict="APPROVE",
            set="hxset",
            order=1,
            when="2026-11-06",
            slug="plan",
            rounds=[{"number": 1}],
        )
    )
    assert _run(repo, [PLAN_ID, "--history"])[0] == 0
    rv.write_text(rv.read_text(encoding="utf-8") + "\n## Round 2\n", encoding="utf-8")
    artifact_meta.append(
        PLAN_ID,
        [
            {
                "op": "review",
                "round": 2,
                "review_kind": "gate",
                "verdict": "APPROVE",
            }
        ],
        dry_run=False,
        project_context=artifact_meta.legacy_context(repo),
        actor={"tool": "test"},
    )
    rc, out, _ = _run(repo, [PLAN_ID, "--history", "--format", "json"])
    assert rc == 0
    rounds = [
        e["round"]
        for e in json.loads(out)["data"]["records"][0]["history"]
        if e["op"] == "review"
    ]
    assert rounds == [1, 2]


@pytest.mark.core
def test_mirror_file_does_not_replace_the_log_state(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    _write_log_plan(repo)
    mirror = repo / ".aw" / "records" / "plans" / "pending" / LOG_NAME
    mirror.write_text(
        mirror.read_text(encoding="utf-8") + "\nedited body\n", encoding="utf-8"
    )
    rc, out, _ = _run(repo, [LOG_ID, "--format", "json", "--history"])
    assert rc == 0
    [rec] = json.loads(out)["data"]["records"]
    assert rec["status"] == "to-review" and len(rec["history"]) == 4


def test_sparse_anchored_fenced_review_round_trip(tmp_path: Path) -> None:
    """Sparse, unanchored, and fenced review headings round-trip through SQLite and `aw show --history`."""
    repo = _repo(tmp_path)
    _write_plan_fixture(repo)
    reviews_dir = repo / ".aw" / "records" / "reviews"
    reviews_dir.mkdir(parents=True, exist_ok=True)
    ctx = artifact_meta.legacy_context(repo)

    # 1. Post-cutover plan + review file with sparse rounds, unanchored heading, and fenced heading:
    #    verify `aw show <id6> --history --format json` and SQLite `review_files` via `review_rows`.
    plan_rev = reviews_dir / f"20261106-hxset-01-{PLAN_ID}-plan.review.md"
    plan_rev.write_text(
        str(
            RecordBuilder().review(
                subject=PLAN_ID,
                subject_type="ipd",
                verdict="APPROVE",
                reviewer="r1",
                rounds=[{"number": 1}, {"number": 3}],
                text_only=True,
            )
        )
        + "\n## Round 2 escalation\n\nEscalation prose.\n\n```markdown\n## Round 4\n```\n",
        encoding="utf-8",
    )
    artifact_meta.append(
        PLAN_ID,
        [
            {"op": "review", "round": 1, "review_kind": "gate", "reviewer": "r1"},
            {
                "op": "review",
                "round": 3,
                "review_kind": "gate",
                "reviewer": "r1",
                "verdict": "APPROVE",
            },
        ],
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )

    rc, out, _ = _run(repo, [PLAN_ID, "--history", "--format", "json"])
    assert rc == 0
    records = json.loads(out)["data"]["records"]
    assert [r["id6"] for r in records] == [PLAN_ID]
    review_events = [e for e in records[0]["history"] if e["op"] == "review"]
    assert [e["round"] for e in review_events] == [1, 3]
    assert "verdict" not in review_events[0]
    assert review_events[1]["verdict"] == "APPROVE"

    rows = artifact_meta.review_rows(PLAN_ID, project_context=ctx)
    assert len(rows) == 1
    assert rows[0]["round_count"] == 2

    # 2. Legacy 5-bullet review file whose subject has no metadata log:
    #    verify `check_freshness` populates SQLite `reviews` and `review_files` without phantom rounds.
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps({"schema_version": 2, "metadata_schema": 2}),
        encoding="utf-8",
    )
    legacy_subject = "sp0001"
    legacy_rev = reviews_dir / f"20261106-hxset-01-{legacy_subject}-sparse.review.md"
    legacy_rev.write_text(
        "# Plan Review\n\n"
        f"- Subject-Id: {legacy_subject}\n"
        "- Verdict: APPROVE\n"
        "- Reviewer: r1\n"
        "- Reviewed-At: 2026-11-06\n\n"
        "## Round 1\n\nInitial findings.\n\n"
        "## Round 2 escalation\n\nUnanchored escalation notes.\n\n"
        "```markdown\n## Round 4\n```\n\n"
        "## Round 3\n\nFinal approval.\n",
        encoding="utf-8",
    )
    legacy_history = [
        e
        for e in artifact_meta.history(legacy_subject, project_context=ctx)
        if e["op"] == "review"
    ]
    assert [e["round"] for e in legacy_history] == [1, 3]
    assert "verdict" not in legacy_history[0]
    assert legacy_history[1]["verdict"] == "APPROVE"
    legacy_rf_rows = artifact_meta.review_rows(legacy_subject, project_context=ctx)
    assert len(legacy_rf_rows) == 1
    assert legacy_rf_rows[0]["round_count"] == 2


def test_show_history_renders_all_four_oq_ops_concisely(tmp_path: Path) -> None:
    """`aw show <id> --history` renders oq_open, oq_revise, oq_resolve, and oq_defer without prose."""
    from agent_workflows import open_questions as oq

    repo = _repo(tmp_path)
    _write_log_plan(repo)
    ctx = artifact_meta.legacy_context(repo)

    secret_subject = "SECRET_SUBJECT_AND_PURPOSE_SHOULD_NOT_APPEAR"
    secret_answer = "SECRET_ANSWER_TEXT_SHOULD_NOT_APPEAR"
    long_trigger = (
        "Revisit once the cluster storage benchmark finishes and publishes numbers"
    )
    assert len(long_trigger) > 60

    q1 = {
        "schema": "aw.question/v2",
        "qid": "OQ-01",
        "artifact_id": LOG_ID,
        "set_id": "hxset",
        "question_kind": "choice",
        "subject_and_purpose": secret_subject,
        "evidence": ["Verified existing benchmark configuration."],
        "options": [
            {"label": "Option A", "description": "Keep default."},
            {"label": "Option B", "description": "Double buffer."},
        ],
        "recommendation": {
            "option": 1,
            "reason": "Default keeps memory usage predictable.",
            "strength": "medium",
        },
        "uncertainty": None,
        "blocking": True,
        "allow_free_text": True,
    }
    oq.add_question(repo, LOG_ID, q1, actor={"tool": "aw oq add"}, project_context=ctx)

    q1_rev = dict(q1, blocking=False)
    oq.revise_question(
        repo,
        LOG_ID,
        "OQ-01",
        q1_rev,
        actor={"tool": "aw oq revise"},
        blocking_change_reason="Confirmed non-blocking.",
        project_context=ctx,
    )
    oq.resolve_question(
        repo,
        LOG_ID,
        "OQ-01",
        answer=secret_answer,
        reason="",
        resolved_by="user",
        resolution_source="cli",
        actor={"tool": "aw oq resolve"},
        project_context=ctx,
    )

    q2 = dict(q1, qid="OQ-02", blocking=False)
    oq.add_question(repo, LOG_ID, q2, actor={"tool": "aw oq add"}, project_context=ctx)
    oq.defer_question(
        repo,
        LOG_ID,
        "OQ-02",
        trigger=long_trigger,
        actor={"tool": "aw oq defer"},
        project_context=ctx,
    )

    rc, out, err = _run(repo, [LOG_ID, "--history"])
    assert rc == 0, err
    assert "oq_open OQ-01 blocking" in out
    assert "oq_revise OQ-01 (prev 5)" in out
    assert "oq_resolve OQ-01 by user" in out
    assert "oq_open OQ-02 non-blocking" in out
    assert f"oq_defer OQ-02 trigger: {long_trigger[:60]}" in out
    assert long_trigger not in out
    assert secret_subject not in out
    assert secret_answer not in out
    seq_nums = [
        int(ln.split()[0]) for ln in out.splitlines() if ln.strip()[:1].isdigit()
    ]
    assert seq_nums == [1, 2, 3, 4, 5, 6, 7, 8, 9]
