"""Behavioral CLI tests for the ``aw oq`` structured open-question command group.

Covers IPD ``15dat-bor18`` (E-01..E-05, V-01..V-05) and specification ``95cah-bic45``
R-06 / AC-05. Runs the real CLI against temporary git repositories across all seven
leaves (``add``, ``revise``, ``list``, ``show``, ``resolve``, ``defer``, ``check``) and
bare ``aw oq`` in human, ``--json``, and ``--agent`` modes without inspecting production
source code (GUIDING_PRINCIPLES.md P16).
"""

from __future__ import annotations

import builtins
import contextlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple
from unittest import mock

import pytest

from agent_workflows import agent_schema
from agent_workflows import artifact_meta as meta
from agent_workflows import cli
from agent_workflows import completion
from agent_workflows import open_questions as oq
from agent_workflows import question_schema as qschema

pytestmark = pytest.mark.core

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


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
    assert proc.returncode == 0, f"git {' '.join(args)} failed:\n{proc.stderr}"
    return proc


def _run_cli(
    argv: Sequence[str],
    *,
    stdin_text: Optional[str] = None,
) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        if stdin_text is not None:
            with mock.patch("sys.stdin", io.StringIO(stdin_text)):
                try:
                    rc = cli.main(list(argv))
                except SystemExit as exc:
                    rc = int(exc.code) if isinstance(exc.code, int) else 2
        else:
            try:
                rc = cli.main(list(argv))
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 2
    return rc, out.getvalue(), err.getvalue()


def _parse_agent_records(
    stdout: str,
    *,
    expected_exit: int,
    expected_cmd: str,
    repo_root: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    lines = [ln.strip() for ln in stdout.splitlines() if ln.strip()]
    assert lines, f"Expected non-empty --agent JSONL output for {expected_cmd!r}"
    assert not _ANSI_RE.search(
        stdout
    ), f"ANSI escape leaked in --agent output: {stdout!r}"
    assert "/home/" not in stdout, f"/home/ path leaked in --agent output: {stdout!r}"
    assert "/tmp/" not in stdout, f"/tmp/ path leaked in --agent output: {stdout!r}"
    if repo_root is not None:
        assert (
            str(repo_root) not in stdout
        ), f"repo_root absolute path leaked in --agent output: {stdout!r}"
    records: List[Dict[str, Any]] = []
    for ln in lines:
        rec = json.loads(ln)
        assert isinstance(rec, dict)
        errs = agent_schema.validate_agent_record(rec)
        assert (
            errs == []
        ), f"Invalid aw.agent/v1 record for {expected_cmd!r}: {errs}\n{rec}"
        assert rec.get("cmd") == expected_cmd
        records.append(rec)
    terminal = records[-1]
    assert terminal.get("kind") in ("result", "summary", "error")
    assert terminal.get("exit") == expected_exit
    return records


def _seed_artifact(
    repo: Path,
    *,
    id6: str,
    art_type: str,
    status: str,
    rel_path: str,
    body: str = "# Sample\n\nBody text.\n",
    set_id: str = "demo",
    title: str = "Sample artifact",
    order: Optional[int] = None,
) -> Path:
    records_root = repo / ".aw" / "records"
    md_path = records_root / rel_path
    md_path.parent.mkdir(parents=True, exist_ok=True)
    mirror = meta.render_in_file_mirror(id6, art_type, status)
    md_path.write_text(f"{mirror}\n{body}", encoding="utf-8")

    fields: Dict[str, Any] = {
        "id": id6,
        "type": art_type,
        "status": status,
        "title": title,
    }
    if set_id:
        fields["set"] = set_id
    if art_type == "ipd":
        fields["order"] = order if order is not None else 1
    ev = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-06T12:00:00Z",
        "actor": {"tool": "test-seed"},
        "op": "create",
        "path": rel_path,
        "fields": fields,
    }
    log_path = records_root / "meta" / f"{id6}.jsonl"
    log_path.write_bytes(meta.encode_event(ev).encode("utf-8"))
    return md_path


def _init_project_repo(tmp_path: Path, name: str = "repo") -> Dict[str, Any]:
    """Create a real git-backed metadata-v2 repo with plan, spec, backlog, research, terminal, and legacy artifacts."""
    repo = (tmp_path / name).resolve()
    recs = repo / ".aw" / "records"
    for sub in (
        "meta",
        "plans/pending",
        "plans/executed",
        "specs/draft",
        "specs/approved",
        "backlog/open",
        "backlog/done",
        "research",
        "walkthroughs",
    ):
        (recs / sub).mkdir(parents=True, exist_ok=True)
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "metadata_schema": 2,
                "preset": "private-target",
                "role": "target",
                "placements": {
                    "system": "target-tracked",
                    "config_project": "target-tracked",
                    "config_local": "target-ignored",
                    "state_durable": "target-tracked",
                    "state_runtime": "target-ignored",
                    "records": "target-tracked",
                },
                "records_backend": "repository",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")

    ids = {
        "plan": "11bab-bob11",
        "spec": "22cad-cod22",
        "backlog": "33def-duf33",
        "research": "44fag-fog44",
        "terminal": "55gah-goh55",
        "legacy": "66hak-hok66",
        "carrier1": "77jam-jom77",
        "carrier2": "88kam-kom88",
    }

    _seed_artifact(
        repo,
        id6=ids["plan"],
        art_type="ipd",
        status="draft",
        rel_path=f"plans/pending/20261206-demo-01-{ids['plan']}-sample-plan.ipd.md",
        set_id="demo",
        title="Sample pending plan",
        order=1,
    )
    _seed_artifact(
        repo,
        id6=ids["spec"],
        art_type="spec",
        status="draft",
        rel_path=f"specs/draft/20261206-demo-01-{ids['spec']}-sample-spec.spec.md",
        set_id="demo",
        title="Sample draft spec",
    )
    _seed_artifact(
        repo,
        id6=ids["backlog"],
        art_type="backlog",
        status="open",
        rel_path=f"backlog/open/20261206-demo-01-{ids['backlog']}-sample-backlog.backlog.md",
        set_id="demo",
        title="Sample open backlog",
    )
    _seed_artifact(
        repo,
        id6=ids["research"],
        art_type="research",
        status="active",
        rel_path=f"research/20261206-demo-01-{ids['research']}-sample-research.research.md",
        set_id="demo",
        title="Sample research record",
    )
    _seed_artifact(
        repo,
        id6=ids["terminal"],
        art_type="ipd",
        status="executed",
        rel_path=f"plans/executed/20261206-demo-02-{ids['terminal']}-done-plan.ipd.md",
        set_id="demo",
        title="Executed terminal plan",
        order=2,
    )
    _seed_artifact(
        repo,
        id6=ids["legacy"],
        art_type="ipd",
        status="draft",
        rel_path=f"plans/pending/20261206-legacy-01-{ids['legacy']}-legacy-plan.ipd.md",
        set_id="legacy",
        title="Legacy OQ plan",
        order=1,
        body=(
            "# Legacy OQ plan\n\n"
            "## Open questions\n\n"
            "### OQ-01: Keep the legacy cache path?\n\n"
            "- Blocking: yes\n"
            "- Status: open\n"
            "- Owner: maintainer\n"
        ),
    )
    _seed_artifact(
        repo,
        id6=ids["carrier1"],
        art_type="backlog",
        status="open",
        rel_path=f"backlog/open/20261206-demo-02-{ids['carrier1']}-carrier-one.backlog.md",
        set_id="demo",
        title="Carrier item one",
    )
    _seed_artifact(
        repo,
        id6=ids["carrier2"],
        art_type="backlog",
        status="open",
        rel_path=f"backlog/open/20261206-demo-03-{ids['carrier2']}-carrier-two.backlog.md",
        set_id="demo",
        title="Carrier item two",
    )

    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "Test Agent")
    _git(repo, "config", "user.email", "test-agent@example.invalid")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "--no-verify", "-m", "initial seed")

    return {"repo": repo, "ids": ids, "ctx": meta.legacy_context(repo)}


def _sample_v2_payload(
    *,
    qid: Optional[str] = "OQ-01",
    artifact_id: Optional[str] = None,
    set_id: Optional[str] = None,
    blocking: bool = True,
    subject_and_purpose: str = (
        "This sample plan needs a retry limit for transient storage failures. "
        "Choose how many retries the tool should run before failing closed."
    ),
    strength: str = "medium",
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "schema": qschema.QUESTION_SCHEMA_V2,
        "question_kind": "choice",
        "subject_and_purpose": subject_and_purpose,
        "evidence": [
            "Current storage callers retry 3 times before reporting an error."
        ],
        "options": [
            {
                "label": "Keep 3 retries",
                "description": "Matches existing callers and bounds worst-case wait.",
            },
            {
                "label": "Increase to 5 retries",
                "description": "Tolerates longer stalls at the cost of extra wait time.",
            },
        ],
        "recommendation": {
            "option": 1,
            "reason": "Three retries already clear transient stalls without delaying failure.",
            "strength": strength,
        },
        "uncertainty": None,
        "blocking": blocking,
        "allow_free_text": True,
        "owner": "plan author",
    }
    if qid is not None:
        payload["qid"] = qid
    if artifact_id is not None:
        payload["artifact_id"] = artifact_id
    if set_id is not None:
        payload["set_id"] = set_id
    return payload


# --------------------------------------------------------------------------------------
# Bare `aw oq` and completion discovery
# --------------------------------------------------------------------------------------


def test_bare_oq_human_and_agent_and_completion() -> None:
    rc_h, out_h, _err_h = _run_cli(["oq"])
    assert rc_h == 2
    for leaf in ("add", "revise", "list", "show", "resolve", "defer", "check"):
        assert leaf in out_h
    assert "aw oq list" in out_h

    rc_a, out_a, _err_a = _run_cli(["oq", "--agent"])
    assert rc_a == 2
    recs = _parse_agent_records(out_a, expected_exit=2, expected_cmd="oq")
    assert recs[-1]["kind"] == "error"
    assert recs[-1]["outcome"] == "cannot-run"
    assert recs[-1]["next"] == "aw oq list"

    tree = completion.introspect_cli_tree(cli._build_parser())
    oq_subs = set(tree["subcommands"]["oq"]["subcommands"].keys())
    assert oq_subs == {"add", "revise", "list", "show", "resolve", "defer", "check"}


# --------------------------------------------------------------------------------------
# E-02: `aw oq add` and `aw oq revise`
# --------------------------------------------------------------------------------------


def test_oq_add_all_four_record_types_and_stdin(tmp_path: Path) -> None:
    env = _init_project_repo(tmp_path)
    repo: Path = env["repo"]
    ids: Dict[str, str] = env["ids"]
    ctx = env["ctx"]

    # 1. Plan via file with omitted qid/artifact_id/set_id (auto-filled via next_qid and metadata)
    qfile = tmp_path / "q_plan.json"
    qfile.write_text(
        json.dumps(_sample_v2_payload(qid=None, artifact_id=None, set_id=None)),
        encoding="utf-8",
    )
    rc, out, _err = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(qfile),
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 0
    recs = _parse_agent_records(
        out, expected_exit=0, expected_cmd="oq add", repo_root=repo
    )
    assert recs[-1]["qid"] == "OQ-01"
    assert recs[-1]["op"] == "oq_open"
    assert recs[-1]["committed"] is False
    assert recs[-1]["path"] == f".aw/records/meta/{ids['plan']}.jsonl"

    # 2. Spec via stdin ('-') with explicit --qid
    rc_s, out_s, _ = _run_cli(
        [
            "oq",
            "add",
            ids["spec"],
            "--from-json",
            "-",
            "--qid",
            "OQ-05",
            "--yes",
            "--json",
            "--dir",
            str(repo),
        ],
        stdin_text=json.dumps(_sample_v2_payload(qid=None)),
    )
    assert rc_s == 0
    data_s = json.loads(out_s)
    assert data_s["qid"] == "OQ-05"
    assert data_s["committed"] is False

    # 3. Backlog via file in human mode
    qfile_b = tmp_path / "q_backlog.json"
    qfile_b.write_text(json.dumps(_sample_v2_payload(qid=None)), encoding="utf-8")
    rc_b, out_b, _ = _run_cli(
        [
            "oq",
            "add",
            ids["backlog"],
            "--from-json",
            str(qfile_b),
            "--yes",
            "--dir",
            str(repo),
        ]
    )
    assert rc_b == 0
    assert "OQ-01" in out_b

    # 4. Research via file
    qfile_r = tmp_path / "q_research.json"
    qfile_r.write_text(json.dumps(_sample_v2_payload(qid=None)), encoding="utf-8")
    rc_r, out_r, _ = _run_cli(
        [
            "oq",
            "add",
            ids["research"],
            "--from-json",
            str(qfile_r),
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_r == 0
    _parse_agent_records(out_r, expected_exit=0, expected_cmd="oq add", repo_root=repo)

    # Confirm each log has exactly one oq_open event
    for key, expected_qid in (
        ("plan", "OQ-01"),
        ("spec", "OQ-05"),
        ("backlog", "OQ-01"),
        ("research", "OQ-01"),
    ):
        hist = meta.history(ids[key], project_context=ctx)
        oq_opens = [ev for ev in hist if ev.get("op") == "oq_open"]
        assert len(oq_opens) == 1
        assert oq_opens[0]["qid"] == expected_qid


def test_oq_add_refusals_leave_log_unchanged(tmp_path: Path) -> None:
    env = _init_project_repo(tmp_path)
    repo: Path = env["repo"]
    ids: Dict[str, str] = env["ids"]

    plan_log = repo / ".aw" / "records" / "meta" / f"{ids['plan']}.jsonl"
    before_bytes = plan_log.read_bytes()

    # Missing file
    rc, out, _ = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(tmp_path / "missing.json"),
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 2
    _parse_agent_records(out, expected_exit=2, expected_cmd="oq add", repo_root=repo)

    # Non-UTF-8 file
    bad_utf8 = tmp_path / "bad_utf8.json"
    bad_utf8.write_bytes(b"\xff\xfe\x00invalid")
    rc, out, _ = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(bad_utf8),
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 2
    _parse_agent_records(out, expected_exit=2, expected_cmd="oq add", repo_root=repo)

    # Invalid JSON syntax
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    rc, out, _ = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(bad_json),
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 2
    _parse_agent_records(out, expected_exit=2, expected_cmd="oq add", repo_root=repo)

    # Non-mapping JSON
    list_json = tmp_path / "list.json"
    list_json.write_text("[1, 2, 3]", encoding="utf-8")
    rc, out, _ = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(list_json),
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 2
    _parse_agent_records(out, expected_exit=2, expected_cmd="oq add", repo_root=repo)

    # Invalid v2 payload (multiple violations: missing schema, bad strength, empty options)
    invalid_payload = _sample_v2_payload(qid="OQ-01")
    del invalid_payload["schema"]
    invalid_payload["options"] = []
    invalid_payload["recommendation"]["strength"] = "mega-strong"
    bad_v2 = tmp_path / "bad_v2.json"
    bad_v2.write_text(json.dumps(invalid_payload), encoding="utf-8")
    rc, out, _ = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(bad_v2),
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 2
    recs = _parse_agent_records(
        out, expected_exit=2, expected_cmd="oq add", repo_root=repo
    )
    viols = recs[-1].get("violations") or []
    assert any("schema" in v for v in viols)
    assert any("options" in v for v in viols)
    assert any("recommendation.strength" in v for v in viols)

    # Terminal artifact refused
    term_log = repo / ".aw" / "records" / "meta" / f"{ids['terminal']}.jsonl"
    term_before = term_log.read_bytes()
    good_file = tmp_path / "good.json"
    good_file.write_text(json.dumps(_sample_v2_payload(qid="OQ-01")), encoding="utf-8")
    rc, out, _ = _run_cli(
        [
            "oq",
            "add",
            ids["terminal"],
            "--from-json",
            str(good_file),
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 2
    _parse_agent_records(out, expected_exit=2, expected_cmd="oq add", repo_root=repo)
    assert term_log.read_bytes() == term_before

    # Leak/absolute path rejected by writer safety check
    leak_payload = _sample_v2_payload(
        qid="OQ-01",
        subject_and_purpose="Should we read /home/alice/private.txt on startup?",
    )
    leak_file = tmp_path / "leak.json"
    leak_file.write_text(json.dumps(leak_payload), encoding="utf-8")
    rc, out, _ = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(leak_file),
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 2
    _parse_agent_records(out, expected_exit=2, expected_cmd="oq add", repo_root=repo)

    # Log must be completely unchanged across all refusals
    assert plan_log.read_bytes() == before_bytes


def test_oq_add_confirmation_and_log_only_commit(tmp_path: Path) -> None:
    env = _init_project_repo(tmp_path)
    repo: Path = env["repo"]
    ids: Dict[str, str] = env["ids"]
    plan_log = repo / ".aw" / "records" / "meta" / f"{ids['plan']}.jsonl"
    before_bytes = plan_log.read_bytes()

    qfile = tmp_path / "q1.json"
    qfile.write_text(json.dumps(_sample_v2_payload(qid="OQ-01")), encoding="utf-8")

    # 1. Without --yes in --agent mode: exits 2, next names --yes, writes nothing
    rc, out, _ = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(qfile),
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 2
    recs = _parse_agent_records(
        out, expected_exit=2, expected_cmd="oq add", repo_root=repo
    )
    assert "--yes" in (recs[-1].get("next") or "")
    assert plan_log.read_bytes() == before_bytes

    # 2. Without --yes in --json mode: exits 2, next_actions names --yes, writes nothing
    rc, out, _ = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(qfile),
            "--json",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 2
    data = json.loads(out)
    assert data["status"] == "cannot-run"
    assert any("--yes" in a["command"] for a in data["next_actions"])
    assert plan_log.read_bytes() == before_bytes

    # 3. Without --yes in non-TTY human mode (--no-interactive): exits 2, writes nothing
    rc, _out, err = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(qfile),
            "--no-interactive",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 2
    assert "--yes" in err
    assert plan_log.read_bytes() == before_bytes

    # 4. Interactive TTY without --yes: renders question box and honors decline/confirm
    with mock.patch(
        "agent_workflows.term.is_interactive", return_value=True
    ), mock.patch("builtins.input", return_value="n"):
        rc_decl, out_decl, _ = _run_cli(
            ["oq", "add", ids["plan"], "--from-json", str(qfile), "--dir", str(repo)]
        )
    assert rc_decl == 2
    assert "Question 1 of 1" in out_decl
    assert "QID: OQ-01" in out_decl
    assert plan_log.read_bytes() == before_bytes

    # 5. --yes without --commit: modifies log and leaves it uncommitted
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()
    rc, out, _ = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(qfile),
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 0
    recs = _parse_agent_records(
        out, expected_exit=0, expected_cmd="oq add", repo_root=repo
    )
    assert recs[-1]["committed"] is False
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head_before
    status_lines = _git(repo, "status", "--porcelain").stdout.strip().splitlines()
    assert any(f".aw/records/meta/{ids['plan']}.jsonl" in ln for ln in status_lines)

    # Duplicate qid refused
    rc_dup, out_dup, _ = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(qfile),
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_dup == 2
    _parse_agent_records(
        out_dup, expected_exit=2, expected_cmd="oq add", repo_root=repo
    )

    # 6. --yes --commit on a second question: commits ONLY the log path (not modified .md or unrelated file)
    unrelated = repo / "unrelated.txt"
    unrelated.write_text("do not commit me\n", encoding="utf-8")
    plan_md = next(
        (repo / ".aw" / "records" / "plans" / "pending").glob(f"*{ids['plan']}*")
    )
    plan_md.write_text(
        plan_md.read_text(encoding="utf-8") + "\nUnrelated edit.\n", encoding="utf-8"
    )

    qfile2 = tmp_path / "q2.json"
    qfile2.write_text(json.dumps(_sample_v2_payload(qid="OQ-02")), encoding="utf-8")
    rc_c, out_c, _ = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(qfile2),
            "--yes",
            "--commit",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_c == 0
    recs_c = _parse_agent_records(
        out_c, expected_exit=0, expected_cmd="oq add", repo_root=repo
    )
    assert recs_c[-1]["committed"] is True
    assert recs_c[-1]["commit"]
    head_after = _git(repo, "rev-parse", "HEAD").stdout.strip()
    assert head_after != head_before
    committed_files = [
        ln.strip()
        for ln in _git(
            repo, "show", "--name-only", "--pretty=format:", "HEAD"
        ).stdout.splitlines()
        if ln.strip()
    ]
    assert committed_files == [f".aw/records/meta/{ids['plan']}.jsonl"]


def test_oq_revise_links_previous_seq_and_guards_blocking_downgrade(
    tmp_path: Path,
) -> None:
    env = _init_project_repo(tmp_path)
    repo: Path = env["repo"]
    ids: Dict[str, str] = env["ids"]
    ctx = env["ctx"]

    qfile = tmp_path / "q1.json"
    qfile.write_text(
        json.dumps(_sample_v2_payload(qid="OQ-01", blocking=True)), encoding="utf-8"
    )
    rc, _, _ = _run_cli(
        [
            "oq",
            "add",
            ids["plan"],
            "--from-json",
            str(qfile),
            "--yes",
            "--dir",
            str(repo),
        ]
    )
    assert rc == 0
    open_rec = oq.load_question_record(repo, ids["plan"], "OQ-01", project_context=ctx)
    assert open_rec is not None
    first_seq = open_rec.state["active_seq"]

    # Downgrading blocking true -> false without --blocking-change-reason exits 2
    downgrade = _sample_v2_payload(
        qid="OQ-01",
        blocking=False,
        subject_and_purpose="Clarified non-blocking retry default question.",
    )
    down_file = tmp_path / "q1_down.json"
    down_file.write_text(json.dumps(downgrade), encoding="utf-8")
    rc_ref, out_ref, _ = _run_cli(
        [
            "oq",
            "revise",
            ids["plan"],
            "OQ-01",
            "--from-json",
            str(down_file),
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_ref == 2
    _parse_agent_records(
        out_ref, expected_exit=2, expected_cmd="oq revise", repo_root=repo
    )

    # Missing --yes refused in --agent mode
    rc_noyes, out_noyes, _ = _run_cli(
        [
            "oq",
            "revise",
            ids["plan"],
            "OQ-01",
            "--from-json",
            str(down_file),
            "--blocking-change-reason",
            "Deferred to post-MVP polish.",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_noyes == 2
    recs_ny = _parse_agent_records(
        out_noyes, expected_exit=2, expected_cmd="oq revise", repo_root=repo
    )
    assert "--yes" in (recs_ny[-1].get("next") or "")

    # With --blocking-change-reason and --yes --commit: succeeds and links previous_seq
    rc_ok, out_ok, _ = _run_cli(
        [
            "oq",
            "revise",
            ids["plan"],
            "OQ-01",
            "--from-json",
            str(down_file),
            "--blocking-change-reason",
            "Deferred to post-MVP polish.",
            "--yes",
            "--commit",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_ok == 0
    recs_ok = _parse_agent_records(
        out_ok, expected_exit=0, expected_cmd="oq revise", repo_root=repo
    )
    assert recs_ok[-1]["op"] == "oq_revise"
    assert recs_ok[-1]["previous_seq"] == first_seq
    assert recs_ok[-1]["committed"] is True

    hist = meta.history(ids["plan"], project_context=ctx)
    rev_events = [ev for ev in hist if ev.get("op") == "oq_revise"]
    assert len(rev_events) == 1
    assert rev_events[0]["previous_seq"] == first_seq
    assert rev_events[0]["blocking_change_reason"] == "Deferred to post-MVP polish."
    committed_files = [
        ln.strip()
        for ln in _git(
            repo, "show", "--name-only", "--pretty=format:", "HEAD"
        ).stdout.splitlines()
        if ln.strip()
    ]
    assert committed_files == [f".aw/records/meta/{ids['plan']}.jsonl"]


# --------------------------------------------------------------------------------------
# E-03: `aw oq resolve` and `aw oq defer`
# --------------------------------------------------------------------------------------


def test_oq_resolve_user_default_vs_evidence_and_commit(tmp_path: Path) -> None:
    env = _init_project_repo(tmp_path)
    repo: Path = env["repo"]
    ids: Dict[str, str] = env["ids"]
    ctx = env["ctx"]

    for qid in ("OQ-01", "OQ-02"):
        qf = tmp_path / f"{qid}.json"
        qf.write_text(json.dumps(_sample_v2_payload(qid=qid)), encoding="utf-8")
        rc, _, _ = _run_cli(
            [
                "oq",
                "add",
                ids["plan"],
                "--from-json",
                str(qf),
                "--yes",
                "--dir",
                str(repo),
            ]
        )
        assert rc == 0

    # Missing --yes refused
    rc_ny, out_ny, _ = _run_cli(
        [
            "oq",
            "resolve",
            ids["plan"],
            "OQ-01",
            "--answer",
            "Keep 3 retries",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_ny == 2
    recs_ny = _parse_agent_records(
        out_ny, expected_exit=2, expected_cmd="oq resolve", repo_root=repo
    )
    assert "--yes" in (recs_ny[-1].get("next") or "")

    # --by user without --reason records "No reason was given." (and without --commit stays uncommitted)
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()
    rc_u, out_u, _ = _run_cli(
        [
            "oq",
            "resolve",
            ids["plan"],
            "OQ-01",
            "--answer",
            "Keep 3 retries",
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_u == 0
    recs_u = _parse_agent_records(
        out_u, expected_exit=0, expected_cmd="oq resolve", repo_root=repo
    )
    assert recs_u[-1]["reason"] == qschema.NO_REASON_GIVEN
    assert recs_u[-1]["committed"] is False
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head_before

    rec1 = oq.load_question_record(repo, ids["plan"], "OQ-01", project_context=ctx)
    assert rec1 is not None and rec1.resolution is not None
    assert rec1.state["status"] == "resolved"
    assert rec1.resolution["reason"] == "No reason was given."
    assert rec1.resolution["resolved_by"] == "user"
    assert rec1.resolution["resolution_source"] == "cli"

    # Re-resolving already resolved qid exits 2
    rc_dup, out_dup, _ = _run_cli(
        [
            "oq",
            "resolve",
            ids["plan"],
            "OQ-01",
            "--answer",
            "Keep 3 retries",
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_dup == 2
    _parse_agent_records(
        out_dup, expected_exit=2, expected_cmd="oq resolve", repo_root=repo
    )

    # --by evidence with omitted, blank, or "No reason was given." reason exits 2
    for bad_args in (
        [],
        ["--reason", "   "],
        ["--reason", qschema.NO_REASON_GIVEN],
    ):
        rc_e, out_e, _ = _run_cli(
            [
                "oq",
                "resolve",
                ids["plan"],
                "OQ-02",
                "--answer",
                "Keep 3 retries",
                "--by",
                "evidence",
                *bad_args,
                "--yes",
                "--agent",
                "--dir",
                str(repo),
            ]
        )
        assert rc_e == 2
        _parse_agent_records(
            out_e, expected_exit=2, expected_cmd="oq resolve", repo_root=repo
        )

    # Disallowed control character in --answer exits 2
    rc_ctrl, out_ctrl, _ = _run_cli(
        [
            "oq",
            "resolve",
            ids["plan"],
            "OQ-02",
            "--answer",
            "bad\x07answer",
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_ctrl == 2
    _parse_agent_records(
        out_ctrl, expected_exit=2, expected_cmd="oq resolve", repo_root=repo
    )

    # Valid --by evidence with --commit commits ONLY the metadata log
    rc_ev_ok, out_ev_ok, _ = _run_cli(
        [
            "oq",
            "resolve",
            ids["plan"],
            "OQ-02",
            "--answer",
            "Keep 3 retries",
            "--by",
            "evidence",
            "--reason",
            "Approved spec 95cah-bic45 R-02 fixes retry count.",
            "--source",
            "askme",
            "--yes",
            "--commit",
            "--json",
            "--dir",
            str(repo),
        ]
    )
    assert rc_ev_ok == 0
    data_ev = json.loads(out_ev_ok)
    assert data_ev["committed"] is True
    assert data_ev["resolved_by"] == "evidence"
    assert data_ev["resolution_source"] == "askme"
    committed_files = [
        ln.strip()
        for ln in _git(
            repo, "show", "--name-only", "--pretty=format:", "HEAD"
        ).stdout.splitlines()
        if ln.strip()
    ]
    assert committed_files == [f".aw/records/meta/{ids['plan']}.jsonl"]


def test_oq_defer_blocking_refusal_and_nonblocking_with_carriers(
    tmp_path: Path,
) -> None:
    env = _init_project_repo(tmp_path)
    repo: Path = env["repo"]
    ids: Dict[str, str] = env["ids"]
    ctx = env["ctx"]

    qf_block = tmp_path / "block.json"
    qf_block.write_text(
        json.dumps(_sample_v2_payload(qid="OQ-01", blocking=True)), encoding="utf-8"
    )
    qf_non = tmp_path / "nonblock.json"
    qf_non.write_text(
        json.dumps(_sample_v2_payload(qid="OQ-02", blocking=False)), encoding="utf-8"
    )
    assert (
        _run_cli(
            [
                "oq",
                "add",
                ids["plan"],
                "--from-json",
                str(qf_block),
                "--yes",
                "--dir",
                str(repo),
            ]
        )[0]
        == 0
    )
    assert (
        _run_cli(
            [
                "oq",
                "add",
                ids["plan"],
                "--from-json",
                str(qf_non),
                "--yes",
                "--dir",
                str(repo),
            ]
        )[0]
        == 0
    )

    # Deferring a blocking question exits 2
    rc_b, out_b, _ = _run_cli(
        [
            "oq",
            "defer",
            ids["plan"],
            "OQ-01",
            "--trigger",
            "Revisit after beta.",
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_b == 2
    _parse_agent_records(
        out_b, expected_exit=2, expected_cmd="oq defer", repo_root=repo
    )

    # Empty trigger exits 2
    rc_t, out_t, _ = _run_cli(
        [
            "oq",
            "defer",
            ids["plan"],
            "OQ-02",
            "--trigger",
            "   ",
            "--yes",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_t == 2
    _parse_agent_records(
        out_t, expected_exit=2, expected_cmd="oq defer", repo_root=repo
    )

    # Missing --yes refused
    rc_ny, out_ny, _ = _run_cli(
        [
            "oq",
            "defer",
            ids["plan"],
            "OQ-02",
            "--trigger",
            "Revisit when v2 ships.",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_ny == 2
    recs_ny = _parse_agent_records(
        out_ny, expected_exit=2, expected_cmd="oq defer", repo_root=repo
    )
    assert "--yes" in (recs_ny[-1].get("next") or "")

    # Valid non-blocking defer with repeatable --carrier, --carrier-evidence, --carrier-declined, and --commit
    rc_ok, out_ok, _ = _run_cli(
        [
            "oq",
            "defer",
            ids["plan"],
            "OQ-02",
            "--trigger",
            "Revisit after storage migration completes.",
            "--carrier",
            ids["carrier1"],
            "--carrier",
            ids["carrier2"],
            "--carrier-evidence",
            "docs/carrier-note.md",
            "--carrier-declined",
            "Covered by carrier backlog items.",
            "--yes",
            "--commit",
            "--agent",
            "--dir",
            str(repo),
        ]
    )
    assert rc_ok == 0
    recs_ok = _parse_agent_records(
        out_ok, expected_exit=0, expected_cmd="oq defer", repo_root=repo
    )
    assert recs_ok[-1]["op"] == "oq_defer"
    assert recs_ok[-1]["committed"] is True

    rec2 = oq.load_question_record(repo, ids["plan"], "OQ-02", project_context=ctx)
    assert rec2 is not None and rec2.resolution is not None
    assert rec2.state["status"] == "deferred"
    assert (
        rec2.resolution["defer_trigger"] == "Revisit after storage migration completes."
    )
    assert rec2.question["carrier"] == [ids["carrier1"], ids["carrier2"]]
    assert rec2.question["carrier_evidence"] == "docs/carrier-note.md"
    assert rec2.question["carrier_declined"] == "Covered by carrier backlog items."
    committed_files = [
        ln.strip()
        for ln in _git(
            repo, "show", "--name-only", "--pretty=format:", "HEAD"
        ).stdout.splitlines()
        if ln.strip()
    ]
    assert committed_files == [f".aw/records/meta/{ids['plan']}.jsonl"]


# --------------------------------------------------------------------------------------
# E-04: `aw oq list`, `aw oq show`, and `aw oq check`
# --------------------------------------------------------------------------------------


def test_oq_list_filters_agent_items_and_zero_markdown_opens(tmp_path: Path) -> None:
    env = _init_project_repo(tmp_path)
    repo: Path = env["repo"]
    ids: Dict[str, str] = env["ids"]
    ctx = env["ctx"]

    # Add open blocking (plan OQ-01), open non-blocking (spec OQ-01), and resolved (plan OQ-02)
    oq.add_question(
        repo,
        ids["plan"],
        _sample_v2_payload(
            qid="OQ-01", artifact_id=ids["plan"], set_id="demo", blocking=True
        ),
        actor="test",
        project_context=ctx,
    )
    oq.add_question(
        repo,
        ids["plan"],
        _sample_v2_payload(
            qid="OQ-02", artifact_id=ids["plan"], set_id="demo", blocking=False
        ),
        actor="test",
        project_context=ctx,
    )
    oq.resolve_question(
        repo,
        ids["plan"],
        "OQ-02",
        answer="Keep 3 retries",
        reason="",
        resolved_by="user",
        resolution_source="cli",
        actor="test",
        project_context=ctx,
    )
    oq.add_question(
        repo,
        ids["spec"],
        _sample_v2_payload(
            qid="OQ-01", artifact_id=ids["spec"], set_id="demo", blocking=False
        ),
        actor="test",
        project_context=ctx,
    )

    # Age fixture mtimes past artifact_meta's racy-mtime window, then warm the SQLite index
    # so subsequent `aw oq list` calls read SQLite only with zero Markdown opens.
    old_ns = time.time_ns() - (10 * 1_000_000_000)
    for p in (repo / ".aw" / "records").rglob("*"):
        if p.is_file() or p.is_dir():
            os.utime(p, ns=(old_ns, old_ns))
    meta.open_question_rows(status="all", fmt="all", project_context=ctx)

    # Patch builtins.open and verify NO .md record body is opened during aw oq list.
    opened_md: List[str] = []
    real_open = builtins.open

    def _tracking_open(file: Any, *args: Any, **kwargs: Any) -> Any:
        p_str = str(file)
        if p_str.endswith(".md"):
            opened_md.append(p_str)
        return real_open(file, *args, **kwargs)

    with mock.patch("builtins.open", side_effect=_tracking_open):
        # Default: --status open --format all -> plan OQ-01, spec OQ-01, legacy OQ-01
        rc, out, _ = _run_cli(["oq", "list", "--agent", "--dir", str(repo)])
        assert rc == 0
        recs = _parse_agent_records(
            out, expected_exit=0, expected_cmd="oq list", repo_root=repo
        )
        items = [r for r in recs if r["kind"] == "item"]
        assert len(items) == 3
        pairs = {(r["artifact_id"], r["qid"], r["format"]) for r in items}
        assert pairs == {
            (ids["plan"], "OQ-01", "v2"),
            (ids["spec"], "OQ-01", "v2"),
            (ids["legacy"], "OQ-01", "legacy"),
        }
        assert recs[-1]["kind"] == "result"
        assert recs[-1]["outcome"] == "clean"
        assert all(not r["source_path"].startswith("/") for r in items)

        # --blocking --format v2
        rc_b, out_b, _ = _run_cli(
            ["oq", "list", "--blocking", "--format", "v2", "--json", "--dir", str(repo)]
        )
        assert rc_b == 0
        data_b = json.loads(out_b)
        assert [(q["artifact_id"], q["qid"]) for q in data_b["questions"]] == [
            (ids["plan"], "OQ-01")
        ]

        # --set legacy --format legacy
        rc_l, out_l, _ = _run_cli(
            [
                "oq",
                "list",
                "--set",
                "legacy",
                "--format",
                "legacy",
                "--json",
                "--dir",
                str(repo),
            ]
        )
        assert rc_l == 0
        data_l = json.loads(out_l)
        assert [(q["artifact_id"], q["qid"]) for q in data_l["questions"]] == [
            (ids["legacy"], "OQ-01")
        ]

        # --status resolved --id <plan>
        rc_res, out_res, _ = _run_cli(
            [
                "oq",
                "list",
                "--status",
                "resolved",
                "--id",
                ids["plan"],
                "--json",
                "--dir",
                str(repo),
            ]
        )
        assert rc_res == 0
        data_res = json.loads(out_res)
        assert [(q["artifact_id"], q["qid"]) for q in data_res["questions"]] == [
            (ids["plan"], "OQ-02")
        ]

        # Human table headers
        rc_h, out_h, _ = _run_cli(["oq", "list", "--dir", str(repo)])
        assert rc_h == 0
        for col in ("ID", "QID", "Status", "Blocking", "Format", "Summary"):
            assert col in out_h

    assert opened_md == [], f"aw oq list must not open .md files, opened: {opened_md}"


def test_oq_show_v2_box_legacy_plain_and_unknown_refusals(tmp_path: Path) -> None:
    env = _init_project_repo(tmp_path)
    repo: Path = env["repo"]
    ids: Dict[str, str] = env["ids"]
    ctx = env["ctx"]

    oq.add_question(
        repo,
        ids["plan"],
        _sample_v2_payload(
            qid="OQ-01", artifact_id=ids["plan"], set_id="demo", blocking=True
        ),
        actor="test",
        project_context=ctx,
    )

    # Human v2 box rendering
    rc, out, _ = _run_cli(["oq", "show", ids["plan"], "--dir", str(repo)])
    assert rc == 0
    assert "Question 1 of 1" in out
    assert "QID: OQ-01" in out
    assert "Subject and purpose:" in out
    assert "Recommendation (medium)" in out

    # --json full v2 payload
    rc_j, out_j, _ = _run_cli(
        ["oq", "show", ids["plan"], "OQ-01", "--json", "--dir", str(repo)]
    )
    assert rc_j == 0
    data_j = json.loads(out_j)
    assert len(data_j["questions"]) == 1
    assert data_j["questions"][0]["question"]["schema"] == qschema.QUESTION_SCHEMA_V2

    # --agent v2 record
    rc_a, out_a, _ = _run_cli(
        ["oq", "show", ids["plan"], "--agent", "--dir", str(repo)]
    )
    assert rc_a == 0
    recs_a = _parse_agent_records(
        out_a, expected_exit=0, expected_cmd="oq show", repo_root=repo
    )
    assert any(r["kind"] == "item" and r["qid"] == "OQ-01" for r in recs_a)

    # Legacy plain text rendering (must not fail when load_question returns None)
    rc_leg, out_leg, _ = _run_cli(["oq", "show", ids["legacy"], "--dir", str(repo)])
    assert rc_leg == 0
    assert "QID: OQ-01" in out_leg
    assert "Status: open" in out_leg
    assert "Blocking: yes" in out_leg
    assert "Owner: maintainer" in out_leg
    assert "Keep the legacy cache path?" in out_leg
    assert (
        f".aw/records/plans/pending/20261206-legacy-01-{ids['legacy']}-legacy-plan.ipd.md"
        in out_leg
    )

    # Legacy --agent record
    rc_la, out_la, _ = _run_cli(
        ["oq", "show", ids["legacy"], "--agent", "--dir", str(repo)]
    )
    assert rc_la == 0
    recs_la = _parse_agent_records(
        out_la, expected_exit=0, expected_cmd="oq show", repo_root=repo
    )
    assert any(r["kind"] == "item" and r["format"] == "legacy" for r in recs_la)

    # Unknown artifact exits 2
    rc_ua, out_ua, _ = _run_cli(
        ["oq", "show", "99zab-zob99", "--agent", "--dir", str(repo)]
    )
    assert rc_ua == 2
    _parse_agent_records(
        out_ua, expected_exit=2, expected_cmd="oq show", repo_root=repo
    )

    # Unknown qid on existing artifact exits 2
    rc_uq, out_uq, _ = _run_cli(
        ["oq", "show", ids["plan"], "OQ-99", "--agent", "--dir", str(repo)]
    )
    assert rc_uq == 2
    _parse_agent_records(
        out_uq, expected_exit=2, expected_cmd="oq show", repo_root=repo
    )


def test_oq_check_clean_and_hand_appended_corrupt_log(tmp_path: Path) -> None:
    env = _init_project_repo(tmp_path)
    repo: Path = env["repo"]
    ids: Dict[str, str] = env["ids"]
    ctx = env["ctx"]

    oq.add_question(
        repo,
        ids["plan"],
        _sample_v2_payload(qid="OQ-01", artifact_id=ids["plan"], set_id="demo"),
        actor="test",
        project_context=ctx,
    )

    # Clean repository exits 0 in human, --json, and --agent
    rc_h, out_h, _ = _run_cli(["oq", "check", "--dir", str(repo)])
    assert rc_h == 0
    assert "0 findings" in out_h

    rc_a, out_a, _ = _run_cli(["oq", "check", "--agent", "--dir", str(repo)])
    assert rc_a == 0
    recs_a = _parse_agent_records(
        out_a, expected_exit=0, expected_cmd="oq check", repo_root=repo
    )
    assert recs_a[-1]["outcome"] == "clean"
    assert recs_a[-1]["findings"] == 0

    # Unknown artifact exits 2
    rc_u, out_u, _ = _run_cli(
        ["oq", "check", "99zab-zob99", "--agent", "--dir", str(repo)]
    )
    assert rc_u == 2
    _parse_agent_records(
        out_u, expected_exit=2, expected_cmd="oq check", repo_root=repo
    )

    # Hand-append an invalid oq_open event (invalid recommendation.strength) so cache marks valid=0
    bad_q = _sample_v2_payload(qid="OQ-09", artifact_id=ids["spec"], set_id="demo")
    bad_q["recommendation"]["strength"] = "totally-invalid-strength"
    corrupt_ev = {
        "v": 1,
        "seq": 2,
        "append": 2,
        "at": "2026-12-06T12:05:00Z",
        "actor": {"tool": "hand-edit"},
        "op": "oq_open",
        "qid": "OQ-09",
        "question": bad_q,
    }
    spec_log = repo / ".aw" / "records" / "meta" / f"{ids['spec']}.jsonl"
    with spec_log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(corrupt_ev, sort_keys=True) + "\n")

    # Human mode exits 1 naming artifact_id, qid, and failing field
    rc_fh, out_fh, _ = _run_cli(["oq", "check", "--dir", str(repo)])
    assert rc_fh == 1
    assert ids["spec"] in out_fh
    assert "OQ-09" in out_fh
    assert "recommendation.strength" in out_fh

    # --agent mode exits 1 with kind="result", outcome="findings", exit=1, diagnostics
    rc_fa, out_fa, _ = _run_cli(
        ["oq", "check", ids["spec"], "--agent", "--dir", str(repo)]
    )
    assert rc_fa == 1
    recs_fa = _parse_agent_records(
        out_fa, expected_exit=1, expected_cmd="oq check", repo_root=repo
    )
    assert recs_fa[-1]["kind"] == "result"
    assert recs_fa[-1]["outcome"] == "findings"
    assert recs_fa[-1]["findings"] >= 1
    diags = recs_fa[-1]["diagnostics"]
    assert any(
        d["artifact_id"] == ids["spec"]
        and d["qid"] == "OQ-09"
        and "recommendation.strength" in d["field"]
        for d in diags
    )

    # --json mode exits 1 with violations list
    rc_fj, out_fj, _ = _run_cli(["oq", "check", "--json", "--dir", str(repo)])
    assert rc_fj == 1
    data_fj = json.loads(out_fj)
    assert data_fj["status"] == "findings"
    assert any(
        v["artifact_id"] == ids["spec"]
        and v["qid"] == "OQ-09"
        and "recommendation.strength" in v["field"]
        for v in data_fj["violations"]
    )


# --------------------------------------------------------------------------------------
# Non-project directory refusal across all seven leaves
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cmd_name", "argv_builder"),
    [
        (
            "oq add",
            lambda d, qf: [
                "oq",
                "add",
                "11bab-bob11",
                "--from-json",
                str(qf),
                "--yes",
                "--dir",
                str(d),
            ],
        ),
        (
            "oq revise",
            lambda d, qf: [
                "oq",
                "revise",
                "11bab-bob11",
                "OQ-01",
                "--from-json",
                str(qf),
                "--yes",
                "--dir",
                str(d),
            ],
        ),
        ("oq list", lambda d, _qf: ["oq", "list", "--dir", str(d)]),
        ("oq show", lambda d, _qf: ["oq", "show", "11bab-bob11", "--dir", str(d)]),
        (
            "oq resolve",
            lambda d, _qf: [
                "oq",
                "resolve",
                "11bab-bob11",
                "OQ-01",
                "--answer",
                "opt",
                "--yes",
                "--dir",
                str(d),
            ],
        ),
        (
            "oq defer",
            lambda d, _qf: [
                "oq",
                "defer",
                "11bab-bob11",
                "OQ-01",
                "--trigger",
                "later",
                "--yes",
                "--dir",
                str(d),
            ],
        ),
        ("oq check", lambda d, _qf: ["oq", "check", "--dir", str(d)]),
    ],
)
def test_non_project_dir_exits_2_without_traceback_or_path_leak(
    tmp_path: Path, cmd_name: str, argv_builder: Any
) -> None:
    non_proj = (tmp_path / "not_a_project").resolve()
    non_proj.mkdir()
    qf = tmp_path / "dummy.json"
    qf.write_text(json.dumps(_sample_v2_payload()), encoding="utf-8")

    # --agent
    rc_a, out_a, err_a = _run_cli(argv_builder(non_proj, qf) + ["--agent"])
    assert rc_a == 2
    assert "Traceback" not in err_a
    recs = _parse_agent_records(
        out_a, expected_exit=2, expected_cmd=cmd_name, repo_root=non_proj
    )
    assert recs[-1]["outcome"] == "cannot-run"

    # --json
    rc_j, out_j, err_j = _run_cli(argv_builder(non_proj, qf) + ["--json"])
    assert rc_j == 2
    assert "Traceback" not in err_j
    assert str(non_proj) not in out_j
    data_j = json.loads(out_j)
    assert data_j["status"] == "cannot-run"
    assert data_j["exit_code"] == 2

    # human
    rc_h, out_h, err_h = _run_cli(argv_builder(non_proj, qf))
    assert rc_h == 2
    assert out_h == ""
    assert "Traceback" not in err_h
    assert err_h.strip() != ""
