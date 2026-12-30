"""Behavioral tests for append-only `review_rebind`, confirmed `aw meta repair`, and `aw meta log-review` guard.

Covers IPD `92gum-yiz22` (E-01 through E-04 / V-01 through V-04) and backlog `56buf-zut96`.
Every test exercises real functions and CLI entry points and asserts on observable outputs,
exit codes, SQLite cache rows, and log bytes without inspecting production source code.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import check_engine, cli, meta_cli, reviews
from agent_workflows.hooks import meta_log_append_gate

pytestmark = pytest.mark.core

_PLAN_ID = "ab12cd"
_SPEC_ID = "sp34ef"
_BACKLOG_ID = "bk56gh"
_PLAN_REL = f"plans/pending/20261221-demo-01-{_PLAN_ID}-sample-plan.ipd.md"
_EXEC_REL = f"plans/executed/20261221-demo-01-{_PLAN_ID}-sample-plan.ipd.md"
_SPEC_REL = f"specs/draft/20261221-demo-01-{_SPEC_ID}-sample-spec.spec.md"
_BACKLOG_REL = f"backlog/open/20261221-demo-01-{_BACKLOG_ID}-sample-backlog.backlog.md"
_GATE_VERDICT_OPEN = "REVIEWED - OPEN QUESTIONS"
_GATE_VERDICT_OK = "APPROVE WITH REVISIONS APPLIED"
_REFINE_VERDICT = "REVIEWED - MATERIAL CHANGES APPLIED"


def _git(repo: Path, *args: str) -> None:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, f"git {' '.join(args)} failed: {proc.stderr}"


def _init_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str = "repo",
    with_git: bool = False,
) -> Path:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    repo = (tmp_path / name).resolve()
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "reviews").mkdir(parents=True, exist_ok=True)
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
    )
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    if with_git:
        _git(repo, "init", "-q")
        _git(repo, "config", "user.name", "Test Agent")
        _git(repo, "config", "user.email", "test-agent@example.invalid")
    return repo


def _write_doc_and_log(
    repo: Path,
    id6: str,
    rel_path: str,
    art_type: str,
    status: str,
    events: List[Dict[str, Any]],
) -> Tuple[Path, Path]:
    doc_p = repo / ".aw" / "records" / rel_path
    doc_p.parent.mkdir(parents=True, exist_ok=True)
    doc_p.write_text(
        f"---\nid: {id6}\nstatus: {status}\n---\n"
        f"<!-- aw-managed: metadata lives in .aw/records/meta/{id6}.jsonl; "
        f"use `aw show {id6}`; agents read .aw/AGENT_QUICKSTART.md -->\n"
        f"# Sample {art_type} {id6}\n",
        encoding="utf-8",
        newline="\n",
    )
    log_p = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    log_p.parent.mkdir(parents=True, exist_ok=True)
    log_p.write_text(
        "".join(meta.encode_event(ev) for ev in events),
        encoding="utf-8",
        newline="\n",
    )
    return doc_p, log_p


def _write_review_file(
    repo: Path,
    rel_under_reviews: str,
    *,
    subject: str,
    subject_type: str = "ipd",
    ref: Optional[str] = None,
    rounds: Tuple[int, ...] = (1,),
) -> Path:
    rf_p = repo / ".aw" / "records" / "reviews" / rel_under_reviews
    rf_p.parent.mkdir(parents=True, exist_ok=True)
    fm_lines = ["---", f"subject: {subject}", f"subject_type: {subject_type}"]
    if ref is not None:
        fm_lines.append(f"ref: {ref}")
    fm_lines.append("---")
    body_parts = [
        "\n".join(fm_lines),
        f"<!-- aw-managed: review metadata lives in .aw/records/meta/{subject}.jsonl -->",
        f"# Review findings: {subject_type} {subject}",
    ]
    for rnd in rounds:
        body_parts.append(
            f"\n## Round {rnd}\n\n### Findings\n\n| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |\n"
            f"| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
        )
    rf_p.write_text("\n".join(body_parts) + "\n", encoding="utf-8", newline="\n")
    return rf_p


def _base_plan_create_event(
    id6: str = _PLAN_ID,
    rel_path: str = _PLAN_REL,
    status: str = "draft",
) -> Dict[str, Any]:
    return {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-21T10:00:00Z",
        "actor": {"tool": "aw test"},
        "op": "create",
        "path": rel_path,
        "fields": {
            "id": id6,
            "type": "ipd",
            "status": status,
            "set": "demo",
            "order": 1,
            "filename_date": "2026-12-21",
            "title": "Sample plan",
        },
    }


def _split_binding_plan_fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str = "split_plan",
    with_git: bool = False,
    executed: bool = True,
) -> Tuple[Path, Path, str]:
    """Reproduce 62qez-yen27's exact shape: Round 1 has path review_ref, Round 2 has None."""
    repo = _init_repo(tmp_path, monkeypatch, name=name, with_git=with_git)
    rf_name = f"20261221-demo-01-{_PLAN_ID}-sample-plan.review.md"
    rf_ref = f".aw/records/reviews/{rf_name}"
    _write_review_file(
        repo,
        rf_name,
        subject=_PLAN_ID,
        subject_type="ipd",
        ref=rf_ref,
        rounds=(1, 2),
    )
    events: List[Dict[str, Any]] = [
        _base_plan_create_event(_PLAN_ID, _PLAN_REL, "draft"),
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-12-21T10:01:00Z",
            "actor": {"tool": "aw set"},
            "op": "transition",
            "from": "draft",
            "to": "to-review",
        },
        {
            "v": 1,
            "seq": 3,
            "append": 3,
            "at": "2026-12-21T10:02:00Z",
            "actor": {"tool": "aw meta log-review"},
            "op": "review",
            "round": 1,
            "review_kind": "gate",
            "verdict": _GATE_VERDICT_OPEN,
            "readiness": "no-go",
            "review_depth": "standard",
            "review_ref": rf_ref,
            "reviewer": "test/model",
        },
        {
            "v": 1,
            "seq": 4,
            "append": 4,
            "at": "2026-12-21T10:03:00Z",
            "actor": {"tool": "aw set"},
            "op": "transition",
            "from": "to-review",
            "to": "reviewed",
        },
        {
            "v": 1,
            "seq": 5,
            "append": 5,
            "at": "2026-12-21T10:04:00Z",
            "actor": {"tool": "aw set"},
            "op": "transition",
            "from": "reviewed",
            "to": "to-review",
        },
        {
            "v": 1,
            "seq": 6,
            "append": 5,
            "at": "2026-12-21T10:04:00Z",
            "actor": {"tool": "aw set"},
            "op": "unset",
            "fields": ["readiness"],
        },
        {
            "v": 1,
            "seq": 7,
            "append": 7,
            "at": "2026-12-21T10:05:00Z",
            "actor": {"tool": "aw meta log-review"},
            "op": "review",
            "round": 2,
            "review_kind": "gate",
            "verdict": _GATE_VERDICT_OK,
            "readiness": "go-pending-approval",
            "review_depth": "standard",
            "reviewer": "test/model",
        },
        {
            "v": 1,
            "seq": 8,
            "append": 8,
            "at": "2026-12-21T10:06:00Z",
            "actor": {"tool": "aw set"},
            "op": "transition",
            "from": "to-review",
            "to": "reviewed",
        },
    ]
    final_rel = _PLAN_REL
    final_status = "reviewed"
    if executed:
        events.extend(
            [
                {
                    "v": 1,
                    "seq": 9,
                    "append": 9,
                    "at": "2026-12-21T10:07:00Z",
                    "actor": {"tool": "aw set"},
                    "by_human": True,
                    "op": "transition",
                    "from": "reviewed",
                    "to": "approved",
                },
                {
                    "v": 1,
                    "seq": 10,
                    "append": 9,
                    "at": "2026-12-21T10:07:00Z",
                    "actor": {"tool": "aw set"},
                    "by_human": True,
                    "op": "set",
                    "fields": {"approval": "2026-12-21, human"},
                },
                {
                    "v": 1,
                    "seq": 11,
                    "append": 11,
                    "at": "2026-12-21T10:08:00Z",
                    "actor": {"tool": "aw ipd finalize"},
                    "op": "transition",
                    "from": "approved",
                    "to": "executed",
                    "path": _EXEC_REL,
                },
                {
                    "v": 1,
                    "seq": 12,
                    "append": 11,
                    "at": "2026-12-21T10:08:00Z",
                    "actor": {"tool": "aw ipd finalize"},
                    "op": "unset",
                    "fields": ["approval"],
                },
                {
                    "v": 1,
                    "seq": 13,
                    "append": 11,
                    "at": "2026-12-21T10:08:00Z",
                    "actor": {"tool": "aw ipd finalize"},
                    "op": "set",
                    "fields": {
                        "scope_result": "within",
                        "out_of_scope_paths": [],
                        "widened_paths": [],
                    },
                },
            ]
        )
        final_rel = _EXEC_REL
        final_status = "executed"

    _, log_p = _write_doc_and_log(
        repo, _PLAN_ID, final_rel, "ipd", final_status, events
    )
    if with_git:
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "initial fixture")
    return repo, log_p, rf_ref


def _run_agent(
    capsys: pytest.CaptureFixture[str], argv: List[str]
) -> Tuple[int, List[Dict[str, Any]]]:
    rc = cli.main(argv + ["--agent"])
    out = capsys.readouterr().out
    recs = [json.loads(line) for line in out.splitlines() if line.strip()]
    return rc, recs


# ---------------------------------------------------------------------------------------------
# V-01: review_rebind replay, validation, cache rebuild, terminal append gate, show, check meta
# ---------------------------------------------------------------------------------------------


def test_review_rebind_replay_both_directions_preserves_other_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _log_p, rf_ref = _split_binding_plan_fixture(
        tmp_path, monkeypatch, name="rebind_both"
    )
    ctx = meta_cli.meta_context(repo)

    # Direction 1: None -> str (rebind seq 7 to rf_ref)
    res1 = meta.append(
        _PLAN_ID,
        [
            {
                "op": "review_rebind",
                "target_seq": 7,
                "review_ref": rf_ref,
                "message": "bind round 2 to review file ref",
            }
        ],
        project_context=ctx,
        actor={"tool": "aw meta repair"},
    )
    assert res1.get("committed") is True
    assert res1["status"] == "executed"

    conn = meta.open_cache(ctx.records_root, ctx.state_root)
    try:
        rows = conn.execute(
            "SELECT seq, review_ref, round, review_kind, verdict, readiness, review_depth "
            "FROM reviews WHERE subject_id6 = ? AND source_path = '' ORDER BY seq",
            (_PLAN_ID,),
        ).fetchall()
    finally:
        conn.close()
    assert rows == [
        (3, rf_ref, 1, "gate", _GATE_VERDICT_OPEN, "no-go", "standard"),
        (7, rf_ref, 2, "gate", _GATE_VERDICT_OK, "go-pending-approval", "standard"),
    ]

    # Direction 2: str -> None (rebind seq 7 back to default by omitting review_ref)
    res2 = meta.append(
        _PLAN_ID,
        [
            {
                "op": "review_rebind",
                "target_seq": 7,
                "message": "rebind round 2 back to default",
            }
        ],
        project_context=ctx,
        actor={"tool": "aw meta repair"},
    )
    assert res2.get("committed") is True

    st = meta.read(_PLAN_ID, project_context=ctx)
    assert st.status == "executed"
    assert st.fields.get("readiness") == "go-pending-approval"
    assert st.fields.get("review_depth") == "standard"

    conn = meta.open_cache(ctx.records_root, ctx.state_root)
    try:
        row7 = conn.execute(
            "SELECT review_ref, round, review_kind, verdict, readiness, review_depth "
            "FROM reviews WHERE subject_id6 = ? AND source_path = '' AND seq = 7",
            (_PLAN_ID,),
        ).fetchone()
    finally:
        conn.close()
    assert row7 == (
        None,
        2,
        "gate",
        _GATE_VERDICT_OK,
        "go-pending-approval",
        "standard",
    )


def test_review_rebind_validation_and_replay_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, monkeypatch, name="rebind_refusals")
    ctx = meta_cli.meta_context(repo)

    base_ev = {
        "v": 1,
        "seq": 3,
        "append": 3,
        "at": "2026-12-21T10:05:00Z",
        "actor": {"tool": "aw meta repair"},
        "op": "review_rebind",
        "target_seq": 2,
    }

    # Wrong artifact type
    with pytest.raises(ValueError, match="artifact_type"):
        meta.validate_event(dict(base_ev), artifact_type="backlog")
    with pytest.raises(ValueError, match="artifact_type"):
        meta.validate_event(dict(base_ev), artifact_type="research")
    # Allowed for None, ipd, spec
    meta.validate_event(dict(base_ev), artifact_type=None)
    meta.validate_event(dict(base_ev), artifact_type="ipd")
    meta.validate_event(dict(base_ev), artifact_type="spec")

    # Invalid target_seq (missing, bool, <= 0)
    for bad_seq in (None, True, False, 0, -1, "2"):
        ev = dict(base_ev)
        if bad_seq is None:
            ev.pop("target_seq")
        else:
            ev["target_seq"] = bad_seq
        with pytest.raises(ValueError, match="target_seq"):
            meta.validate_event(ev, artifact_type="ipd")

    # Blank, untrimmed, or null review_ref
    for bad_ref in ("", "   ", " ref", "ref ", None, 123):
        ev = dict(base_ev, review_ref=bad_ref)
        with pytest.raises(ValueError, match="review_ref"):
            meta.validate_event(ev, artifact_type="ipd")

    # Writer-side string safety, absolute path, and leak sanitizer checks
    with pytest.raises(ValueError):
        meta.validate_new_events(
            "ipd",
            [dict(base_ev, review_ref="bad\x07ref")],
            records_root=ctx.records_root,
            repo_root=ctx.repo_root,
        )
    with pytest.raises(ValueError, match="absolute"):
        meta.validate_new_events(
            "ipd",
            [dict(base_ev, review_ref="/home/alice/reviews/foo.review.md")],
            records_root=ctx.records_root,
            repo_root=ctx.repo_root,
        )
    fake_session = "ses" + "_" + "1234567890abcdef123456"
    with pytest.raises(ValueError, match="leak sanitizer"):
        meta.validate_new_events(
            "ipd",
            [dict(base_ev, review_ref=fake_session)],
            records_root=ctx.records_root,
            repo_root=ctx.repo_root,
        )

    # Replay refusals: non-review target_seq, forward target_seq, duplicate (review_ref, round)
    create_ev = _base_plan_create_event()
    rev1_a = {
        "v": 1,
        "seq": 2,
        "append": 2,
        "at": "2026-12-21T10:01:00Z",
        "actor": {"tool": "aw meta log-review"},
        "op": "review",
        "round": 1,
        "review_kind": "gate",
        "verdict": _GATE_VERDICT_OPEN,
        "review_ref": "ref-a",
    }
    rev1_b = {
        "v": 1,
        "seq": 3,
        "append": 3,
        "at": "2026-12-21T10:02:00Z",
        "actor": {"tool": "aw meta log-review"},
        "op": "review",
        "round": 1,
        "review_kind": "gate",
        "verdict": _GATE_VERDICT_OK,
    }

    # Target seq references create (not a review event)
    with pytest.raises(ValueError, match="prior review event"):
        meta.replay(
            _PLAN_ID,
            "ipd",
            [
                create_ev,
                rev1_a,
                {
                    "v": 1,
                    "seq": 3,
                    "append": 3,
                    "at": "2026-12-21T10:03:00Z",
                    "actor": {"tool": "aw meta repair"},
                    "op": "review_rebind",
                    "target_seq": 1,
                    "review_ref": "ref-x",
                },
            ],
        )

    # Forward/self target_seq (>= s)
    with pytest.raises(ValueError, match="strictly earlier"):
        meta.replay(
            _PLAN_ID,
            "ipd",
            [
                create_ev,
                rev1_a,
                {
                    "v": 1,
                    "seq": 3,
                    "append": 3,
                    "at": "2026-12-21T10:03:00Z",
                    "actor": {"tool": "aw meta repair"},
                    "op": "review_rebind",
                    "target_seq": 3,
                    "review_ref": "ref-x",
                },
            ],
        )

    # Duplicate (review_ref, round) collision onto existing string ref
    with pytest.raises(ValueError, match="collision"):
        meta.replay(
            _PLAN_ID,
            "ipd",
            [
                create_ev,
                rev1_a,
                rev1_b,
                {
                    "v": 1,
                    "seq": 4,
                    "append": 4,
                    "at": "2026-12-21T10:04:00Z",
                    "actor": {"tool": "aw meta repair"},
                    "op": "review_rebind",
                    "target_seq": 3,
                    "review_ref": "ref-a",
                },
            ],
        )

    # Duplicate (None, round) collision onto existing default binding
    with pytest.raises(ValueError, match="collision"):
        meta.replay(
            _PLAN_ID,
            "ipd",
            [
                create_ev,
                rev1_a,
                rev1_b,
                {
                    "v": 1,
                    "seq": 4,
                    "append": 4,
                    "at": "2026-12-21T10:04:00Z",
                    "actor": {"tool": "aw meta repair"},
                    "op": "review_rebind",
                    "target_seq": 2,
                },
            ],
        )


def test_loader_version_log_v9_and_rebuilds_log_v8_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert meta.LOADER_VERSION.startswith("log_v")
    assert int(meta.LOADER_VERSION.removeprefix("log_v")) >= 9

    repo, _log_p, rf_ref = _split_binding_plan_fixture(
        tmp_path, monkeypatch, name="cache_v8_rebuild"
    )
    ctx = meta_cli.meta_context(repo)
    meta.append(
        _PLAN_ID,
        [{"op": "review_rebind", "target_seq": 7, "review_ref": rf_ref}],
        project_context=ctx,
        actor={"tool": "aw meta repair"},
    )

    # Corrupt cached reviews row to simulate a stale log_v8 cache (where review_rebind was not replayed)
    # and stamp the meta table with a log_v8 schema hash.
    conn = meta.open_cache(ctx.records_root, ctx.state_root)
    try:
        conn.execute(
            "UPDATE reviews SET review_ref = NULL WHERE subject_id6 = ? AND seq = 7",
            (_PLAN_ID,),
        )
        conn.execute(
            "INSERT OR REPLACE INTO meta(key, value) VALUES ('schema_hash', 'stale_log_v8_hash')"
        )
        conn.commit()
    finally:
        conn.close()

    # Next read triggers schema_hash mismatch rebuild and restores the replayed review_ref
    res = meta_cli.check_meta(repo)
    assert res.exit_code == 0, res.diagnostics

    conn2 = meta.open_cache(ctx.records_root, ctx.state_root)
    try:
        rref = conn2.execute(
            "SELECT review_ref FROM reviews WHERE subject_id6 = ? AND source_path = '' AND seq = 7",
            (_PLAN_ID,),
        ).fetchone()
    finally:
        conn2.close()
    assert rref == (rf_ref,)


def test_terminal_append_gate_check_meta_and_show_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, log_p, rf_ref = _split_binding_plan_fixture(
        tmp_path, monkeypatch, name="gate_and_show", with_git=True, executed=True
    )
    ctx = meta_cli.meta_context(repo)

    # Before repair: aw check meta reports both meta.review-rounds-drift errors
    before = meta_cli.check_meta(repo)
    assert before.exit_code == 1
    drift_rules = [d.rule for d in before.diagnostics]
    assert drift_rules == ["meta.review-rounds-drift", "meta.review-rounds-drift"]

    # Append review_rebind onto the terminal executed plan log and stage it
    res = meta.append(
        _PLAN_ID,
        [
            {
                "op": "review_rebind",
                "target_seq": 7,
                "review_ref": rf_ref,
                "message": f"rebind review seq 7 (round 2) from default to {rf_ref}",
            }
        ],
        project_context=ctx,
        actor={"tool": "aw meta repair"},
    )
    assert res.get("committed") is True
    _git(repo, "add", str(log_p.relative_to(repo)))

    # Terminal append gate and check_engine both accept review_rebind on an executed plan
    msgs = meta_log_append_gate.staged_log_messages(repo)
    assert msgs == []
    ce_findings = check_engine.check_staged_meta_log_append(repo)
    assert ce_findings == []

    # After repair: aw check meta exits 0 with zero findings
    after = meta_cli.check_meta(repo)
    assert after.exit_code == 0
    assert after.diagnostics == []

    # aw show <id6> --history renders review_rebind clearly (both explicit ref and default)
    hist_res = meta_cli.show_history(repo, _PLAN_ID)
    assert hist_res.exit_code == 0
    rendered = meta_cli.render_history_human(hist_res)
    assert f"review_rebind seq 7 -> {rf_ref}" in rendered

    # Rebind to default (None) renders '-> default'
    res_def = meta.append(
        _PLAN_ID,
        [{"op": "review_rebind", "target_seq": 7}],
        project_context=ctx,
        actor={"tool": "aw meta repair"},
    )
    assert res_def.get("committed") is True
    hist_def = meta_cli.render_history_human(meta_cli.show_history(repo, _PLAN_ID))
    assert "review_rebind seq 7 -> default" in hist_def


# ---------------------------------------------------------------------------------------------
# V-02: aw meta repair review-rebind CLI workflow (preview, confirm, apply, reverse, fail-closed)
# ---------------------------------------------------------------------------------------------


def test_meta_repair_review_rebind_end_to_end_none_to_str(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo, log_p, rf_ref = _split_binding_plan_fixture(
        tmp_path, monkeypatch, name="repair_none_to_str"
    )
    original_bytes = log_p.read_bytes()

    # 1. Preview exits 0, plans review_rebind, writes nothing
    rc, recs = _run_agent(capsys, ["meta", "repair", _PLAN_ID, "--dir", str(repo)])
    assert rc == 0
    assert log_p.read_bytes() == original_bytes
    preview = meta_cli.meta_repair(repo, _PLAN_ID, apply=False, confirm=False)
    assert preview.exit_code == 0
    assert preview.status == "preview"
    assert len(preview.data["planned_actions"]) == 1
    act = preview.data["planned_actions"][0]
    assert act["kind"] == "review_rebind"
    assert act["target_seq"] == 7
    assert act["round"] == 2
    assert act["from_ref"] is None
    assert act["to_ref"] == rf_ref
    assert (
        preview.next_actions[0].command
        == f"aw meta repair {_PLAN_ID} --apply --confirm"
    )

    # 2. --apply without --confirm exits 2 with review-rebind-confirm-required and writes nothing
    rc_nc, recs_nc = _run_agent(
        capsys, ["meta", "repair", _PLAN_ID, "--apply", "--dir", str(repo)]
    )
    assert rc_nc == 2
    assert log_p.read_bytes() == original_bytes
    rules_nc = [d["rule"] for d in recs_nc[-1].get("diagnostics", [])]
    assert "review-rebind-confirm-required" in rules_nc

    # 3. --apply --confirm exits 0, preserves prefix byte-identically, appends one review_rebind
    rc_ok, _recs_ok = _run_agent(
        capsys,
        ["meta", "repair", _PLAN_ID, "--apply", "--confirm", "--dir", str(repo)],
    )
    assert rc_ok == 0
    updated_bytes = log_p.read_bytes()
    assert updated_bytes.startswith(original_bytes)
    added_lines = updated_bytes[len(original_bytes) :].decode("utf-8").splitlines()
    assert len(added_lines) == 1
    rebind_ev = json.loads(added_lines[0])
    assert rebind_ev["op"] == "review_rebind"
    assert rebind_ev["target_seq"] == 7
    assert rebind_ev["review_ref"] == rf_ref
    assert rebind_ev["actor"]["tool"] == "aw meta repair"

    # 4. aw check meta --agent exits 0
    rc_chk, recs_chk = _run_agent(capsys, ["check", "meta", "--dir", str(repo)])
    assert rc_chk == 0
    assert recs_chk[-1]["outcome"] == "clean"
    assert recs_chk[-1]["total"] == 0

    # 5. Second aw meta repair reports nothing to repair
    second = meta_cli.meta_repair(repo, _PLAN_ID, apply=False, confirm=False)
    assert second.exit_code == 0
    assert second.status == "clean"
    assert "nothing to repair" in second.summary


def test_meta_repair_review_rebind_reverse_direction_str_to_none(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Reproduce 37juk-joh93/41jud-vog96: sole review file has no ref:, logged event has path review_ref."""
    repo = _init_repo(tmp_path, monkeypatch, name="repair_str_to_none")
    rf_name = f"20261221-demo-01-{_PLAN_ID}-sample-plan.review.md"
    rf_path_str = f".aw/records/reviews/{rf_name}"
    _write_review_file(
        repo,
        rf_name,
        subject=_PLAN_ID,
        subject_type="ipd",
        ref=None,  # sole default review file with no ref:
        rounds=(1,),
    )
    events = [
        _base_plan_create_event(_PLAN_ID, _PLAN_REL, "draft"),
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-12-21T10:01:00Z",
            "actor": {"tool": "aw set"},
            "op": "transition",
            "from": "draft",
            "to": "to-review",
        },
        {
            "v": 1,
            "seq": 3,
            "append": 3,
            "at": "2026-12-21T10:02:00Z",
            "actor": {"tool": "aw meta log-review"},
            "op": "review",
            "round": 1,
            "review_kind": "gate",
            "verdict": _GATE_VERDICT_OK,
            "readiness": "go-pending-approval",
            "review_ref": rf_path_str,
        },
    ]
    _, log_p = _write_doc_and_log(repo, _PLAN_ID, _PLAN_REL, "ipd", "to-review", events)
    original_bytes = log_p.read_bytes()

    assert meta_cli.check_meta(repo).exit_code == 1

    res = meta_cli.meta_repair(repo, _PLAN_ID, apply=True, confirm=True)
    assert res.exit_code == 0
    assert res.data["repaired"] is True

    updated_bytes = log_p.read_bytes()
    assert updated_bytes.startswith(original_bytes)
    added = json.loads(updated_bytes[len(original_bytes) :].decode("utf-8").strip())
    assert added["op"] == "review_rebind"
    assert added["target_seq"] == 3
    assert "review_ref" not in added

    rc_chk, recs_chk = _run_agent(capsys, ["check", "meta", "--dir", str(repo)])
    assert rc_chk == 0
    assert recs_chk[-1]["total"] == 0


def test_meta_repair_review_rebind_fail_closed_cases_and_malformed_isolation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Case 1: 0 matching review files -> exit 2 review-rebind-no-target, zero writes
    repo0 = _init_repo(tmp_path, monkeypatch, name="rebind_zero")
    events0 = [
        _base_plan_create_event(_PLAN_ID, _PLAN_REL, "draft"),
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-12-21T10:01:00Z",
            "actor": {"tool": "aw meta log-review"},
            "op": "review",
            "round": 1,
            "review_kind": "gate",
            "verdict": _GATE_VERDICT_OK,
            "review_ref": "missing-ref",
        },
    ]
    _, log0 = _write_doc_and_log(repo0, _PLAN_ID, _PLAN_REL, "ipd", "draft", events0)
    b0 = log0.read_bytes()
    res0 = meta_cli.meta_repair(repo0, _PLAN_ID, apply=True, confirm=True)
    assert res0.exit_code == 2
    assert [d.rule for d in res0.diagnostics] == ["review-rebind-no-target"]
    assert log0.read_bytes() == b0

    # Case 2: 2 candidate review files both containing orphaned round -> review-rebind-ambiguous
    repo2 = _init_repo(tmp_path, monkeypatch, name="rebind_ambig")
    _write_review_file(
        repo2,
        f"20261220-demo-01-{_PLAN_ID}-first.review.md",
        subject=_PLAN_ID,
        ref="20261220-demo-01",
        rounds=(1,),
    )
    _write_review_file(
        repo2,
        f"20261221-demo-01-{_PLAN_ID}-second.review.md",
        subject=_PLAN_ID,
        ref="20261221-demo-01",
        rounds=(1,),
    )
    _, log2 = _write_doc_and_log(repo2, _PLAN_ID, _PLAN_REL, "ipd", "draft", events0)
    b2 = log2.read_bytes()
    res2 = meta_cli.meta_repair(repo2, _PLAN_ID, apply=True, confirm=True)
    assert res2.exit_code == 2
    assert [d.rule for d in res2.diagnostics] == ["review-rebind-ambiguous"]
    assert log2.read_bytes() == b2

    # Case 3: Mixed repairable + unrepairable orphans -> fail closed with zero writes
    repo_mix = _init_repo(tmp_path, monkeypatch, name="rebind_mixed")
    _write_review_file(
        repo_mix,
        f"20261221-demo-01-{_PLAN_ID}-only.review.md",
        subject=_PLAN_ID,
        ref="valid-ref",
        rounds=(1,),  # round 1 matches, round 2 has 0 candidates
    )
    events_mix = [
        _base_plan_create_event(_PLAN_ID, _PLAN_REL, "draft"),
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-12-21T10:01:00Z",
            "actor": {"tool": "aw meta log-review"},
            "op": "review",
            "round": 1,
            "review_kind": "gate",
            "verdict": _GATE_VERDICT_OPEN,
        },
        {
            "v": 1,
            "seq": 3,
            "append": 3,
            "at": "2026-12-21T10:02:00Z",
            "actor": {"tool": "aw meta log-review"},
            "op": "review",
            "round": 2,
            "review_kind": "gate",
            "verdict": _GATE_VERDICT_OK,
        },
    ]
    _, log_mix = _write_doc_and_log(
        repo_mix, _PLAN_ID, _PLAN_REL, "ipd", "draft", events_mix
    )
    b_mix = log_mix.read_bytes()
    res_mix = meta_cli.meta_repair(repo_mix, _PLAN_ID, apply=True, confirm=True)
    assert res_mix.exit_code == 2
    assert [d.rule for d in res_mix.diagnostics] == ["review-rebind-no-target"]
    assert log_mix.read_bytes() == b_mix

    # Case 4: Malformed review file with duplicate round headings -> not eligible, fails closed
    repo_dup = _init_repo(tmp_path, monkeypatch, name="rebind_dup_rounds")
    _write_review_file(
        repo_dup,
        f"20261221-demo-01-{_PLAN_ID}-dup.review.md",
        subject=_PLAN_ID,
        ref="dup-ref",
        rounds=(1, 1),
    )
    _, log_dup = _write_doc_and_log(
        repo_dup, _PLAN_ID, _PLAN_REL, "ipd", "draft", events0
    )
    b_dup = log_dup.read_bytes()
    res_dup = meta_cli.meta_repair(repo_dup, _PLAN_ID, apply=True, confirm=True)
    assert res_dup.exit_code == 2
    assert [d.rule for d in res_dup.diagnostics] == ["review-rebind-no-target"]
    assert log_dup.read_bytes() == b_dup

    # Case 5: Unrelated malformed review file for another subject does not crash repair
    repo_unrel, log_unrel, _rf_ref = _split_binding_plan_fixture(
        tmp_path, monkeypatch, name="rebind_unrelated_malformed"
    )
    bad_other = repo_unrel / ".aw" / "records" / "reviews" / "broken-other.review.md"
    bad_other.write_text(
        "---\nsubject: NOT_A_VALID_ID!!!\n---\n# Broken\n", encoding="utf-8"
    )
    res_unrel = meta_cli.meta_repair(repo_unrel, _PLAN_ID, apply=True, confirm=True)
    assert res_unrel.exit_code == 0
    assert res_unrel.data["repaired"] is True

    # Case 6: Stale mirror (non-rebind action) + mixed unrepairable orphan ->
    # mirror is repaired, partial rebind is omitted, and unrepairable diagnostics remain visible
    repo_combo = _init_repo(
        tmp_path, monkeypatch, name="rebind_mirror_plus_unrepairable"
    )
    _write_review_file(
        repo_combo,
        f"20261221-demo-01-{_PLAN_ID}-only.review.md",
        subject=_PLAN_ID,
        ref="valid-ref",
        rounds=(1,),
    )
    doc_combo, log_combo = _write_doc_and_log(
        repo_combo, _PLAN_ID, _PLAN_REL, "ipd", "draft", events_mix
    )
    # Introduce mirror drift on the doc file
    doc_combo.write_text(
        doc_combo.read_text(encoding="utf-8").replace(
            "status: draft", "status: reviewed"
        ),
        encoding="utf-8",
    )
    log_combo_before = log_combo.read_bytes()
    res_combo = meta_cli.meta_repair(repo_combo, _PLAN_ID, apply=True, confirm=False)
    assert res_combo.exit_code == 0
    assert [d.rule for d in res_combo.diagnostics] == ["review-rebind-no-target"]
    assert log_combo.read_bytes() == log_combo_before
    assert "status: draft" in doc_combo.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------------------------
# V-03: aw meta log-review mismatch guard and rebound duplicate-round detection
# ---------------------------------------------------------------------------------------------


def test_log_review_mismatch_guard_refuses_all_three_conditions_and_writes_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Condition (a): 62qez-yen27 Round 2 scenario (omitting --review-ref against gate file with ref:)
    repo_a = _init_repo(tmp_path, monkeypatch, name="guard_cond_a")
    rf_name = f"20261221-demo-01-{_PLAN_ID}-sample-plan.review.md"
    rf_ref = f".aw/records/reviews/{rf_name}"
    _write_review_file(
        repo_a, rf_name, subject=_PLAN_ID, subject_type="ipd", ref=rf_ref, rounds=(1, 2)
    )
    events_a = [
        _base_plan_create_event(_PLAN_ID, _PLAN_REL, "draft"),
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-12-21T10:01:00Z",
            "actor": {"tool": "aw meta log-review"},
            "op": "review",
            "round": 1,
            "review_kind": "gate",
            "verdict": _GATE_VERDICT_OPEN,
            "readiness": "no-go",
            "review_ref": rf_ref,
        },
    ]
    _, log_a = _write_doc_and_log(repo_a, _PLAN_ID, _PLAN_REL, "ipd", "draft", events_a)
    before_a = log_a.read_bytes()

    rc_a, recs_a = _run_agent(
        capsys,
        [
            "meta",
            "log-review",
            _PLAN_ID,
            "--round",
            "2",
            "--kind",
            "gate",
            "--verdict",
            _GATE_VERDICT_OK,
            "--readiness",
            "go-pending-approval",
            "--dir",
            str(repo_a),
        ],
    )
    assert rc_a == 2
    assert log_a.read_bytes() == before_a
    diags_a = recs_a[-1].get("diagnostics", [])
    assert [d["rule"] for d in diags_a] == ["meta-log-review.review-ref-mismatch"]
    assert f"--review-ref {rf_ref}" in recs_a[-1].get("next", "")
    res_a = reviews.record_review(
        repo_a,
        _PLAN_ID,
        round_number=2,
        review_kind="gate",
        verdict=_GATE_VERDICT_OK,
        readiness="go-pending-approval",
    )
    assert res_a.exit_code == 2
    assert rf_ref in res_a.diagnostics[0].detail
    assert f"--review-ref {rf_ref}" in (res_a.diagnostics[0].fix or "")

    # Matching --review-ref succeeds
    rc_a_ok, _ = _run_agent(
        capsys,
        [
            "meta",
            "log-review",
            _PLAN_ID,
            "--round",
            "2",
            "--kind",
            "gate",
            "--verdict",
            _GATE_VERDICT_OK,
            "--readiness",
            "go-pending-approval",
            "--review-ref",
            rf_ref,
            "--dir",
            str(repo_a),
        ],
    )
    assert rc_a_ok == 0

    # Condition (a) & (b): 37juk-joh93 Round 1 scenario (passing --review-ref <path> against file with no ref:)
    repo_b = _init_repo(tmp_path, monkeypatch, name="guard_cond_b")
    _write_review_file(
        repo_b, rf_name, subject=_PLAN_ID, subject_type="ipd", ref=None, rounds=(1,)
    )
    _, log_b = _write_doc_and_log(
        repo_b, _PLAN_ID, _PLAN_REL, "ipd", "draft", [_base_plan_create_event()]
    )
    before_b = log_b.read_bytes()

    # Round 1 hits condition (a); Round 2 (not in file) hits condition (b) by path match
    for rnd in ("1", "2"):
        rc_b, recs_b = _run_agent(
            capsys,
            [
                "meta",
                "log-review",
                _PLAN_ID,
                "--round",
                rnd,
                "--kind",
                "gate",
                "--verdict",
                _GATE_VERDICT_OK,
                "--review-ref",
                rf_ref,
                "--dir",
                str(repo_b),
            ],
        )
        assert rc_b == 2
        assert log_b.read_bytes() == before_b
        diags_b = recs_b[-1].get("diagnostics", [])
        assert [d["rule"] for d in diags_b] == ["meta-log-review.review-ref-mismatch"]
        assert "--review-ref" not in recs_b[-1].get("next", "")
        res_b = reviews.record_review(
            repo_b,
            _PLAN_ID,
            round_number=int(rnd),
            review_kind="gate",
            verdict=_GATE_VERDICT_OK,
            review_ref=rf_ref,
        )
        assert res_b.exit_code == 2
        assert "default binding" in res_b.diagnostics[0].detail
        assert "--review-ref" not in (res_b.diagnostics[0].fix or "")

    # Condition (c): omitting --review-ref when all gate review files carry explicit ref: (even for new round 3)
    rc_c, recs_c = _run_agent(
        capsys,
        [
            "meta",
            "log-review",
            _PLAN_ID,
            "--round",
            "3",
            "--kind",
            "gate",
            "--verdict",
            _GATE_VERDICT_OK,
            "--dir",
            str(repo_a),
        ],
    )
    assert rc_c == 2
    diags_c = recs_c[-1].get("diagnostics", [])
    assert [d["rule"] for d in diags_c] == ["meta-log-review.review-ref-mismatch"]
    assert f"--review-ref {rf_ref}" in recs_c[-1].get("next", "")
    res_c = reviews.record_review(
        repo_a,
        _PLAN_ID,
        round_number=3,
        review_kind="gate",
        verdict=_GATE_VERDICT_OK,
    )
    assert res_c.exit_code == 2
    assert rf_ref in res_c.diagnostics[0].detail


def test_log_review_allows_no_file_refinement_only_and_refinement_calls_and_tracks_rebind_duplicates(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # 1. No review file on disk -> gate log-review succeeds
    repo_nf = _init_repo(tmp_path, monkeypatch, name="guard_no_file")
    _write_doc_and_log(
        repo_nf, _PLAN_ID, _PLAN_REL, "ipd", "draft", [_base_plan_create_event()]
    )
    rc_nf, _ = _run_agent(
        capsys,
        [
            "meta",
            "log-review",
            _PLAN_ID,
            "--round",
            "1",
            "--kind",
            "gate",
            "--verdict",
            _GATE_VERDICT_OK,
            "--dir",
            str(repo_nf),
        ],
    )
    assert rc_nf == 0

    # 2. Only refinement review files with explicit ref: on disk (60tad-deg11 shape)
    # -> default gate review succeeds, and refinement calls remain unchecked
    repo_ref = _init_repo(tmp_path, monkeypatch, name="guard_refinement_only")
    spec_create = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-21T10:00:00Z",
        "actor": {"tool": "aw test"},
        "op": "create",
        "path": _SPEC_REL,
        "fields": {
            "id": _SPEC_ID,
            "type": "spec",
            "status": "draft",
            "set": "demo",
            "order": 1,
            "filename_date": "2026-12-21",
            "title": "Sample spec",
        },
    }
    _write_doc_and_log(repo_ref, _SPEC_ID, _SPEC_REL, "spec", "draft", [spec_create])
    _write_review_file(
        repo_ref,
        "20261221-specflow-01-94mud-rif85-spec-refinement.review.md",
        subject=_SPEC_ID,
        subject_type="spec",
        ref="94mud-rif85",
        rounds=(1,),
    )
    # Default gate review succeeds despite the refinement file carrying ref: 94mud-rif85
    rc_gate, _ = _run_agent(
        capsys,
        [
            "meta",
            "log-review",
            _SPEC_ID,
            "--round",
            "1",
            "--kind",
            "gate",
            "--verdict",
            _GATE_VERDICT_OK,
            "--dir",
            str(repo_ref),
        ],
    )
    assert rc_gate == 0

    # Refinement call with a different ref succeeds unchecked
    rc_ref_call, _ = _run_agent(
        capsys,
        [
            "meta",
            "log-review",
            _SPEC_ID,
            "--round",
            "1",
            "--kind",
            "refinement",
            "--verdict",
            _REFINE_VERDICT,
            "--review-ref",
            "other-assessment-ref",
            "--dir",
            str(repo_ref),
        ],
    )
    assert rc_ref_call == 0

    # 3. Duplicate-round detection honors review_rebind in _scan_subject_log
    repo_dup, _log_dup, rf_ref = _split_binding_plan_fixture(
        tmp_path, monkeypatch, name="guard_rebind_dup", executed=False
    )
    res_rep = meta_cli.meta_repair(repo_dup, _PLAN_ID, apply=True, confirm=True)
    assert res_rep.exit_code == 0

    # Round 2 is now bound to rf_ref via review_rebind; re-logging (rf_ref, 2) must hit duplicate-round
    res_dup = reviews.record_review(
        repo_dup,
        _PLAN_ID,
        round_number=2,
        review_kind="gate",
        verdict=_GATE_VERDICT_OK,
        review_ref=rf_ref,
    )
    assert res_dup.exit_code == 2
    assert [d.rule for d in res_dup.diagnostics] == ["meta-log-review.duplicate-round"]
