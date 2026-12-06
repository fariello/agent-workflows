"""Behavioral tests for ``aw migrate questions`` and ``agent_workflows.question_migration``.

Covers plan ``84qum-vin29`` (E-01..E-04, V-01..V-04) and specification ``95cah-bic45``
R-07 / AC-06. Drives the real engine and CLI (human, ``--json``, and ``--agent`` modes)
against seeded temporary git repositories without inspecting production source code
(``GUIDING_PRINCIPLES.md`` P16).
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pytest

from agent_workflows import agent_schema
from agent_workflows import artifact_meta as meta
from agent_workflows import cli
from agent_workflows import meta_cli
from agent_workflows import open_questions as oq
from agent_workflows import question_migration as qmig
from agent_workflows import question_schema as qschema
from agent_workflows.hooks import meta_log_append_gate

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
    repo: Path,
    argv: Sequence[str],
) -> Tuple[int, str, str]:
    old_cwd = os.getcwd()
    out, err = io.StringIO(), io.StringIO()
    os.chdir(str(repo))
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = cli.main(list(argv))
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 2
    finally:
        os.chdir(old_cwd)
    return rc, out.getvalue(), err.getvalue()


def _parse_agent_record(
    stdout: str,
    *,
    expected_exit: int,
    expected_cmd: str = "migrate questions",
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    lines = [ln.strip() for ln in stdout.splitlines() if ln.strip()]
    assert lines, f"Expected non-empty --agent JSONL output for {expected_cmd!r}"
    assert not _ANSI_RE.search(stdout), f"ANSI leaked in --agent stdout: {stdout!r}"
    assert "/home/" not in stdout, f"/home/ leaked in --agent stdout: {stdout!r}"
    assert "/tmp/" not in stdout, f"/tmp/ leaked in --agent stdout: {stdout!r}"
    if repo_root is not None:
        assert (
            str(repo_root) not in stdout
        ), f"Absolute repo_root leaked in --agent stdout: {stdout!r}"
    records: List[Dict[str, Any]] = []
    for ln in lines:
        rec = json.loads(ln)
        errs = agent_schema.validate_agent_record(rec)
        assert errs == [], f"Invalid aw.agent/v1 record: {errs}\n{rec}"
        assert rec.get("cmd") == expected_cmd
        records.append(rec)
    last = records[-1]
    assert last.get("exit") == expected_exit
    return last


def _hash_tree(
    root: Path, *, ignore_prefixes: Tuple[str, ...] = (".git/", ".aw/state/")
) -> Dict[str, str]:
    hashes: Dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if any(rel.startswith(pref) for pref in ignore_prefixes):
            continue
        hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes


def _seed_artifact(
    repo: Path,
    *,
    id6: str,
    art_type: str,
    status: str,
    rel_path: str,
    body: str,
    set_id: str = "migdemo",
    title: str = "Migration test artifact",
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
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_bytes(meta.encode_event(ev).encode("utf-8"))
    return md_path


def _seed_rich_repo(tmp_path: Path, name: str = "repo") -> Dict[str, Any]:
    """Seed a git-backed metadata-v2 repository covering all E-04 test scenarios."""
    repo = (tmp_path / name).resolve()
    recs = repo / ".aw" / "records"
    for sub in (
        "meta",
        "plans/pending",
        "plans/executed",
        "specs/approved",
        "backlog/open",
        "research",
    ):
        (recs / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "state").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"schema_version": 2, "metadata_schema": 2}, indent=2) + "\n",
        encoding="utf-8",
    )
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")

    long_defer_trigger = (
        "Wait until the integration pipeline stabilizes across all cluster queues: "
        + ("revisit after queue telemetry confirms zero timeout regressions; " * 8)
    )
    assert len(long_defer_trigger) > 400

    long_spec_prose = (
        "Detailed architectural background describing legacy queue partitioning and "
        + (
            "cross-node metadata cache synchronization behavior under shared storage. "
            * 35
        )
    )
    assert len(long_spec_prose) > 2000

    long_owner = "platform-engineering-release-coordination-owner-" + ("x" * 100)
    assert len(long_owner) > 120

    long_carrier_declined = "Declined carrier tracking because " + (
        "the issue stays in this spec; " * 20
    )
    assert len(long_carrier_declined) > 400

    # 1. Active plan with open, resolved (empty rationale), resolved (historical local path),
    # non-blocking deferred (with Finding, Carrier + malformed token, Carrier-Evidence, Carrier-Declined),
    # blocking deferred (kept open), and one QID already present in v2.
    plan_id = "11bap-ced21"
    carrier_target_id = "22daf-gef32"
    plan_body = f"""# IPD: Active plan with legacy questions

## Goal

Exercise all active legacy open-question migration shapes.

## Open questions

### OQ-01: Active open question with context prose
Background context paragraph that belongs in subject_and_purpose.
- Blocking: yes
- Status: open
- Owner: maintainer
- Resolution or deferral rationale:

### OQ-02: Resolved question with empty rationale
- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale:

### OQ-03: Resolved question with historical local path
- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Verified against historical build log at /opt/legacy-ci/builds/run-42.log on 2026-11-01.

### OQ-04: Non-blocking deferred question with governance fields
Extra detail about deferred follow-up work.
- Blocking: no
- Status: deferred
- Owner: {long_owner}
- Finding: F-03, F-05; PR-001
- Carrier: {carrier_target_id}, not-a-valid-carrier
- Carrier-Evidence: `.aw/records/backlog/open/20261206-migdemo-01-{carrier_target_id}-carrier-backlog.backlog.md`
- Carrier-Declined: {long_carrier_declined}
- Resolution or deferral rationale: Defer until downstream queue rollout completes.

### OQ-05: Blocking deferred question must stay open
- Blocking: yes
- Status: deferred
- Owner: maintainer
- Resolution or deferral rationale: Waiting on maintainer decision before deferral.

### OQ-06: Question already present in v2 log
- Blocking: no
- Status: open
- Owner: maintainer
- Resolution or deferral rationale:
"""
    plan_md = _seed_artifact(
        repo,
        id6=plan_id,
        art_type="ipd",
        status="approved",
        rel_path=f"plans/pending/20261206-migdemo-01-{plan_id}-active-plan.ipd.md",
        body=plan_body,
        order=1,
    )

    # Pre-seed OQ-06 as an existing v2 question in the active plan's metadata log.
    ctx = meta_cli.meta_context(repo)
    oq.add_question(
        repo,
        plan_id,
        {
            "schema": qschema.QUESTION_SCHEMA_V2,
            "qid": "OQ-06",
            "artifact_id": plan_id,
            "set_id": "migdemo",
            "question_kind": "free_text",
            "subject_and_purpose": "Already migrated question in v2 metadata log.",
            "evidence": ["Pre-seeded directly in v2 metadata log."],
            "options": [],
            "recommendation": None,
            "recommendation_strength": "none",
            "recommendation_absence_reason": "Already tracked in v2.",
            "uncertainty": None,
            "blocking": False,
            "allow_free_text": True,
            "owner": "maintainer",
        },
        actor={"tool": "test-seed"},
        project_context=ctx,
    )

    # 2. Active spec with numbered heading, multiline rationale, >400 defer_trigger, >2000 prose,
    # invalid Carrier-Evidence, and ANSI/control chars.
    spec_id = "33haf-jik43"
    spec_body = f"""# Spec: Active spec with numbered open questions

## 6. Open questions

### OQ-01: Multiline deferred spec question with over-limit trigger
- Blocking: no
- Status: deferred
- Owner: spec-owner
- Carrier-Evidence: ../outside/forbidden.md
- Resolution or deferral rationale: {long_defer_trigger}
  Additional indented continuation line for trigger context.

### OQ-02: Over-2000-char legacy entry with \x1b[31mANSI\x1b[0m and control\x07 char
{long_spec_prose}
- Blocking: no
- Status: open
- Owner: spec-owner
- Resolution or deferral rationale:
"""
    spec_md = _seed_artifact(
        repo,
        id6=spec_id,
        art_type="spec",
        status="approved",
        rel_path=f"specs/approved/20261206-migdemo-01-{spec_id}-active-spec.spec.md",
        body=spec_body,
    )

    # 3. Active backlog item with one question (also serves as valid carrier target).
    backlog_body = """# Backlog: Carrier target item

## Open questions

### OQ-01: Backlog item question
- Blocking: no
- Status: open
- Owner: maintainer
- Resolution or deferral rationale:
"""
    backlog_md = _seed_artifact(
        repo,
        id6=carrier_target_id,
        art_type="backlog",
        status="open",
        rel_path=f"backlog/open/20261206-migdemo-01-{carrier_target_id}-carrier-backlog.backlog.md",
        body=backlog_body,
    )

    # 4. Active research record with one question.
    research_id = "44bam-nop54"
    research_body = """# Research: Storage latency study

## Open questions

### OQ-01: Research record question
- Blocking: no
- Status: open
- Owner: researcher
- Resolution or deferral rationale:
"""
    research_md = _seed_artifact(
        repo,
        id6=research_id,
        art_type="research",
        status="draft",
        rel_path=f"research/20261206-migdemo-01-{research_id}-latency-study.research.md",
        body=research_body,
    )

    # 5. Terminal executed plan with open, resolved, and deferred legacy questions.
    term_id = "55qap-ruv65"
    term_body = """# IPD: Executed historical plan

## Open questions

### OQ-01: Historical open question on executed plan
- Blocking: no
- Status: open
- Owner: maintainer
- Resolution or deferral rationale:

### OQ-02: Historical resolved question with sentinel reason
- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: No reason was given.

### OQ-03: Historical deferred question with blank rationale
- Blocking: no
- Status: deferred
- Owner: maintainer
- Resolution or deferral rationale:
"""
    term_md = _seed_artifact(
        repo,
        id6=term_id,
        art_type="ipd",
        status="executed",
        rel_path=f"plans/executed/20261206-migdemo-02-{term_id}-executed-plan.ipd.md",
        body=term_body,
        order=2,
    )

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "seed test repository")

    return {
        "repo": repo,
        "plan_id": plan_id,
        "spec_id": spec_id,
        "backlog_id": carrier_target_id,
        "research_id": research_id,
        "term_id": term_id,
        "md_files": [plan_md, spec_md, backlog_md, research_md, term_md],
    }


def test_scan_and_legacy_to_v2_covers_all_types_bounds_and_warnings(
    tmp_path: Path,
) -> None:
    """V-01: scan discovers all 4 types, classifies terminal, skips existing v2, strips bullets, bounds fields."""
    seeded = _seed_rich_repo(tmp_path)
    repo = seeded["repo"]

    # Default scan excludes terminal artifacts from planned while still counting them.
    sr = qmig.scan(repo, include_terminal=False)
    assert sr.counts_by_type == {"ipd": 5, "spec": 2, "backlog": 1, "research": 1}
    assert sr.counts_by_scope == {"active": 9, "terminal": 3}
    assert sr.terminal_skipped_count == 3
    assert sr.already_v2_count == 1  # OQ-06 on active plan skipped
    assert sr.kept_open_count == 1  # OQ-05 blocking deferred
    assert len(sr.planned) == 9

    by_key = {(item.artifact_id, item.qid): item for item in sr.planned}
    assert (seeded["plan_id"], "OQ-06") not in by_key
    assert (seeded["term_id"], "OQ-01") not in by_key

    # Structured metadata bullets must not duplicate into subject_and_purpose.
    oq1 = by_key[(seeded["plan_id"], "OQ-01")]
    assert "Background context paragraph" in oq1.question_v2["subject_and_purpose"]
    assert "- Blocking:" not in oq1.question_v2["subject_and_purpose"]
    assert "- Status:" not in oq1.question_v2["subject_and_purpose"]
    assert "- Owner:" not in oq1.question_v2["subject_and_purpose"]
    assert oq1.question_v2["question_kind"] == "free_text"
    assert oq1.question_v2["options"] == []
    assert oq1.question_v2["evidence"] == []
    assert oq1.question_v2["evidence_none_reason"] == qmig.LEGACY_EVIDENCE_NONE_REASON
    assert oq1.question_v2["recommendation"] is None
    assert oq1.question_v2["recommendation_strength"] == "none"
    assert (
        oq1.question_v2["recommendation_absence_reason"]
        == qmig.LEGACY_RECOMMENDATION_ABSENCE_REASON
    )
    assert oq1.question_v2["blocking"] is True

    # Governance fields on OQ-04: valid carrier preserved, malformed token warned,
    # finding_ids parsed, owner and carrier_declined truncated with suffix.
    oq4 = by_key[(seeded["plan_id"], "OQ-04")]
    assert oq4.question_v2["finding_ids"] == ["F-03", "F-05", "PR-001"]
    assert oq4.question_v2["carrier"] == [seeded["backlog_id"]]
    assert oq4.question_v2["carrier_evidence"].endswith("carrier-backlog.backlog.md")
    assert len(oq4.question_v2["owner"]) <= qschema.MAX_OWNER_LENGTH
    assert oq4.question_v2["owner"].endswith(qmig.TRUNCATION_SUFFIX)
    assert (
        len(oq4.question_v2["carrier_declined"]) <= qschema.MAX_CARRIER_DECLINED_LENGTH
    )
    assert oq4.question_v2["carrier_declined"].endswith(qmig.TRUNCATION_SUFFIX)
    assert any("not-a-valid-carrier" in w for w in oq4.warnings)

    # Active spec: numbered heading parsed, multiline defer_trigger truncated <= 400,
    # invalid Carrier-Evidence omitted with warning, >2000 subject_and_purpose truncated,
    # ANSI and control chars stripped.
    spec_oq1 = by_key[(seeded["spec_id"], "OQ-01")]
    assert spec_oq1.defer_trigger is not None
    assert len(spec_oq1.defer_trigger) <= qschema.MAX_DEFER_TRIGGER_LENGTH
    assert spec_oq1.defer_trigger.endswith(qmig.TRUNCATION_SUFFIX)
    assert "carrier_evidence" not in spec_oq1.question_v2
    assert any("Carrier-Evidence" in w for w in spec_oq1.warnings)

    spec_oq2 = by_key[(seeded["spec_id"], "OQ-02")]
    subj2 = spec_oq2.question_v2["subject_and_purpose"]
    assert len(subj2) <= qschema.MAX_SUBJECT_AND_PURPOSE_LENGTH
    assert subj2.endswith(qmig.TRUNCATION_SUFFIX)
    assert "\x1b[" not in subj2
    assert "\x07" not in subj2

    # Every mapped v2 payload passes validate_question_v2.
    for item in sr.planned:
        verdict = qschema.validate_question_v2(item.question_v2, scope="artifact")
        assert verdict.ok, f"{item.artifact_id} {item.qid} failed: {verdict.violations}"

    # Missing .md body is reported in skipped/warnings without aborting scan.
    seeded["md_files"][3].unlink()
    sr_missing = qmig.scan(repo, include_terminal=False)
    assert any(seeded["research_id"] in s for s in sr_missing.skipped)
    assert any(seeded["research_id"] in w for w in sr_missing.warnings)


def test_preview_invariance_token_staleness_apply_and_idempotence(
    tmp_path: Path,
) -> None:
    """V-02 / V-04: preview is byte-invariant, bad/stale tokens exit 2, apply writes v2 and is idempotent."""
    seeded = _seed_rich_repo(tmp_path)
    repo = seeded["repo"]

    # Record tree hashes before preview.
    before_hashes = _hash_tree(repo)
    md_before = {p: p.read_bytes() for p in seeded["md_files"]}

    # Preview in human, --json, and --agent modes leaves every tracked/record file byte-identical.
    rc_h, out_h, err_h = _run_cli(repo, ["migrate", "questions"])
    assert rc_h == 0, err_h
    assert "--apply" in out_h and "--preview-token" in out_h

    rc_j, out_j, err_j = _run_cli(repo, ["migrate", "questions", "--json"])
    assert rc_j == 0, err_j
    assert str(repo) not in out_j
    j_payload = json.loads(out_j)
    assert j_payload["status"] == "preview"
    token = j_payload["data"]["preview_token"]
    assert isinstance(token, str) and len(token) == 64

    rc_a, out_a, err_a = _run_cli(repo, ["migrate", "questions", "--agent"])
    assert rc_a == 0, err_a
    a_rec = _parse_agent_record(out_a, expected_exit=0, repo_root=repo)
    assert a_rec["outcome"] == "preview"
    assert a_rec["applied"] is False
    assert "--apply" in str(a_rec.get("next") or "")

    assert _hash_tree(repo) == before_hashes

    # Group-level `aw migrate --apply questions` previews only and writes nothing.
    rc_grp, out_grp, _ = _run_cli(repo, ["migrate", "--apply", "questions", "--json"])
    assert rc_grp == 0
    assert json.loads(out_grp)["status"] == "preview"
    assert _hash_tree(repo) == before_hashes

    # Apply with missing token, wrong token, .md-stale token, and log-stale token each exit 2 and write nothing.
    for argv in (
        ["migrate", "questions", "--apply", "--agent"],
        ["migrate", "questions", "--apply", "--preview-token", "0" * 64, "--agent"],
    ):
        rc_bad, out_bad, _ = _run_cli(repo, argv)
        assert rc_bad == 2
        bad_rec = _parse_agent_record(out_bad, expected_exit=2, repo_root=repo)
        assert bad_rec["outcome"] == "cannot-run"
        assert token in str(bad_rec.get("next") or "")
        assert _hash_tree(repo) == before_hashes

    # Make token stale by editing one .md file (adding trailing newline).
    backlog_md = seeded["md_files"][2]
    orig_backlog_bytes = backlog_md.read_bytes()
    backlog_md.write_bytes(orig_backlog_bytes + b"\n")
    rc_md_stale, out_md_stale, _ = _run_cli(
        repo, ["migrate", "questions", "--apply", "--preview-token", token, "--json"]
    )
    assert rc_md_stale == 2
    md_stale_payload = json.loads(out_md_stale)
    assert md_stale_payload["status"] == "cannot-run"
    fresh_after_md = md_stale_payload["next_actions"][0]["command"].split(
        "--preview-token "
    )[-1]
    assert fresh_after_md != token
    # Restore .md file so original bytes match.
    backlog_md.write_bytes(orig_backlog_bytes)

    # Make token stale by appending a note to one active metadata log via artifact_meta.append.
    ctx = meta_cli.meta_context(repo)
    meta.append(
        seeded["research_id"],
        [{"op": "note", "message": "concurrent log update"}],
        project_context=ctx,
        actor={"tool": "test-stale"},
    )
    rc_log_stale, out_log_stale, _ = _run_cli(
        repo, ["migrate", "questions", "--apply", "--preview-token", token, "--json"]
    )
    assert rc_log_stale == 2
    log_stale_payload = json.loads(out_log_stale)
    assert log_stale_payload["status"] == "cannot-run"
    fresh_token = log_stale_payload["next_actions"][0]["command"].split(
        "--preview-token "
    )[-1]
    assert fresh_token != token

    # Apply with the fresh token (without --commit) writes v2 events, leaves .md untouched,
    # leaves logs uncommitted, and leaves executed plan untouched.
    term_log_path = repo / ".aw" / "records" / "meta" / f"{seeded['term_id']}.jsonl"
    term_log_before = term_log_path.read_bytes()

    rc_apply, out_apply, err_apply = _run_cli(
        repo,
        ["migrate", "questions", "--apply", "--preview-token", fresh_token, "--json"],
    )
    assert rc_apply == 0, err_apply
    assert str(repo) not in out_apply
    apply_payload = json.loads(out_apply)
    assert apply_payload["status"] == "ok"
    assert apply_payload["data"]["applied"] is True
    assert apply_payload["data"]["ops_counts"] == {
        "oq_open": 9,
        "oq_resolve": 2,
        "oq_defer": 2,
        "kept_open": 1,
    }
    # Every .md file is byte-identical after apply.
    for md_path, orig_bytes in md_before.items():
        assert md_path.read_bytes() == orig_bytes
    # Terminal plan log untouched without --include-terminal.
    assert term_log_path.read_bytes() == term_log_before

    # Verify migrated events on active plan: empty resolution fallback, historical path accepted,
    # non-blocking deferred with resolution_source="migration", blocking deferred kept open.
    rec_oq2 = oq.load_question_record(
        repo, seeded["plan_id"], "OQ-02", project_context=ctx
    )
    assert rec_oq2 is not None and rec_oq2.state["status"] == "resolved"
    assert rec_oq2.resolution is not None
    assert rec_oq2.resolution["resolution_source"] == "migration"
    assert rec_oq2.resolution["resolved_by"] == "evidence"
    assert rec_oq2.resolution["answer"] == qmig.LEGACY_NO_RESOLUTION_TEXT
    assert rec_oq2.resolution["reason"] == qmig.LEGACY_NO_RESOLUTION_TEXT

    rec_oq3 = oq.load_question_record(
        repo, seeded["plan_id"], "OQ-03", project_context=ctx
    )
    assert rec_oq3 is not None and rec_oq3.state["status"] == "resolved"
    assert rec_oq3.resolution is not None
    assert "/opt/legacy-ci/builds/run-42.log" in rec_oq3.resolution["answer"]

    rec_oq4 = oq.load_question_record(
        repo, seeded["plan_id"], "OQ-04", project_context=ctx
    )
    assert rec_oq4 is not None and rec_oq4.state["status"] == "deferred"
    assert rec_oq4.resolution is not None
    assert rec_oq4.resolution["resolution_source"] == "migration"
    assert rec_oq4.question["carrier"] == [seeded["backlog_id"]]

    rec_oq5 = oq.load_question_record(
        repo, seeded["plan_id"], "OQ-05", project_context=ctx
    )
    assert rec_oq5 is not None and rec_oq5.state["status"] == "open"
    assert rec_oq5.resolution is None

    # Logs are modified and uncommitted because --commit was not passed.
    porcelain = _git(repo, "status", "--porcelain").stdout
    assert f".aw/records/meta/{seeded['plan_id']}.jsonl" in porcelain

    # V-04: Every migrated active record passes `aw oq check` and direct schema validation.
    rc_chk, out_chk, err_chk = _run_cli(repo, ["oq", "check", "--agent"])
    assert rc_chk == 0, f"aw oq check failed: {out_chk}\n{err_chk}"
    _parse_agent_record(
        out_chk, expected_exit=0, expected_cmd="oq check", repo_root=repo
    )

    # Idempotence: second preview plans zero items, second apply with fresh token exits 0 appending nothing.
    after_apply_hashes = _hash_tree(repo)
    rc_p2, out_p2, _ = _run_cli(repo, ["migrate", "questions", "--json"])
    assert rc_p2 == 0
    p2_payload = json.loads(out_p2)
    assert p2_payload["status"] == "ok"
    assert p2_payload["data"]["idempotent_noop"] is True
    assert p2_payload["data"]["planned_count"] == 0
    noop_token = p2_payload["data"]["preview_token"]

    rc_p2a, out_p2a, _ = _run_cli(repo, ["migrate", "questions", "--agent"])
    assert rc_p2a == 0
    p2a_rec = _parse_agent_record(out_p2a, expected_exit=0, repo_root=repo)
    assert p2a_rec["outcome"] == "ok"
    assert p2a_rec["applied"] is False

    rc_a2, out_a2, _ = _run_cli(
        repo,
        ["migrate", "questions", "--apply", "--preview-token", noop_token, "--json"],
    )
    assert rc_a2 == 0
    a2_payload = json.loads(out_a2)
    assert a2_payload["data"]["idempotent_noop"] is True
    assert a2_payload["data"]["applied"] is False
    assert _hash_tree(repo) == after_apply_hashes


def test_prevalidation_fails_closed_with_zero_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """V-02: if any planned item fails pre-validation, apply exits 1 with zero partial writes."""
    seeded = _seed_rich_repo(tmp_path)
    repo = seeded["repo"]

    prev = qmig.preview(repo)
    assert prev.preview_token is not None
    before_hashes = _hash_tree(repo)

    orig_legacy_to_v2 = qmig.legacy_to_v2

    def _corrupt_one(
        entry: Any, *, artifact_id: str, set_id: str = "", warnings: Any = None
    ) -> Dict[str, Any]:
        payload = orig_legacy_to_v2(
            entry, artifact_id=artifact_id, set_id=set_id, warnings=warnings
        )
        if artifact_id == seeded["research_id"]:
            payload["question_kind"] = "invalid-kind"
        return payload

    monkeypatch.setattr(qmig, "legacy_to_v2", _corrupt_one)
    bad_prev = qmig.preview(repo)
    res = qmig.apply(repo, preview_token=bad_prev.preview_token)
    assert res.ok is False
    assert res.exit_code == 1
    assert res.applied is False
    assert res.errors
    assert _hash_tree(repo) == before_hashes


def test_include_terminal_override_meta_log_append_gate_and_scoped_commit(
    tmp_path: Path,
) -> None:
    """V-03 / V-04: --include-terminal sets override + migration source, passes check.meta-log-append, and --commit scopes only changed logs."""
    seeded = _seed_rich_repo(tmp_path)
    repo = seeded["repo"]

    # Create an unrelated dirty file that must NOT be swept into --apply --commit.
    unrelated = repo / "unrelated-note.txt"
    unrelated.write_text("do not commit me\n", encoding="utf-8")

    # Preview with --include-terminal.
    rc_p, out_p, err_p = _run_cli(
        repo, ["migrate", "questions", "--include-terminal", "--json"]
    )
    assert rc_p == 0, err_p
    p_payload = json.loads(out_p)
    assert p_payload["status"] == "preview"
    assert p_payload["data"]["planned_count"] == 12
    assert "--include-terminal" in p_payload["next_actions"][0]["command"]
    token = p_payload["data"]["preview_token"]

    # Apply with --include-terminal --commit.
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()
    rc_a, out_a, err_a = _run_cli(
        repo,
        [
            "migrate",
            "questions",
            "--apply",
            "--include-terminal",
            "--preview-token",
            token,
            "--commit",
            "--agent",
        ],
    )
    assert rc_a == 0, err_a
    a_rec = _parse_agent_record(out_a, expected_exit=0, repo_root=repo)
    assert a_rec["outcome"] == "ok"
    assert a_rec["applied"] is True
    assert a_rec["complete"] is True

    # Exactly one commit created, containing ONLY the changed metadata logs (never unrelated-note.txt or .md files).
    head_after = _git(repo, "rev-parse", "HEAD").stdout.strip()
    assert head_after != head_before
    committed_files = [
        ln.strip()
        for ln in _git(
            repo, "diff-tree", "--no-commit-id", "--name-only", "-r", head_after
        ).stdout.splitlines()
        if ln.strip()
    ]
    assert len(committed_files) == 5
    assert all(
        f.startswith(".aw/records/meta/") and f.endswith(".jsonl")
        for f in committed_files
    )
    assert "unrelated-note.txt" not in committed_files
    assert "unrelated-note.txt" in _git(repo, "status", "--porcelain").stdout

    # Inspect terminal plan's migrated events: override + resolution_source="migration" + fallback texts.
    ctx = meta_cli.meta_context(repo)
    term_events = meta.history(seeded["term_id"], project_context=ctx)
    oq_events = [ev for ev in term_events if ev.get("op") in meta.OQ_OPS]
    assert [ev["op"] for ev in oq_events] == [
        "oq_open",
        "oq_open",
        "oq_resolve",
        "oq_open",
        "oq_defer",
    ]
    for ev in oq_events:
        assert qmig.TERMINAL_MIGRATION_OVERRIDE in (ev.get("overrides") or [])
        if "resolution" in ev:
            assert ev["resolution"]["resolution_source"] == "migration"

    rec_term_oq2 = oq.load_question_record(
        repo, seeded["term_id"], "OQ-02", project_context=ctx
    )
    assert rec_term_oq2 is not None and rec_term_oq2.resolution is not None
    assert rec_term_oq2.resolution["answer"] == qmig.LEGACY_NO_RESOLUTION_TEXT

    rec_term_oq3 = oq.load_question_record(
        repo, seeded["term_id"], "OQ-03", project_context=ctx
    )
    assert rec_term_oq3 is not None and rec_term_oq3.resolution is not None
    assert rec_term_oq3.resolution["defer_trigger"] == qmig.LEGACY_NO_DEFER_TRIGGER_TEXT

    # Verify check.meta-log-append accepts the staged terminal migration commit.
    # Reset soft to stage the exact same terminal log diff and run the hook gate directly.
    _git(repo, "reset", "--soft", head_before)
    gate_rc, gate_errors = meta_log_append_gate.check(repo)
    assert (
        gate_rc == 0 and gate_errors == []
    ), f"check.meta-log-append rejected migrated logs: {gate_errors}"

    # Verify every migrated record (active + terminal) passes `aw oq check` and direct validation.
    rc_chk, out_chk, err_chk = _run_cli(repo, ["oq", "check", "--json"])
    assert rc_chk == 0, f"aw oq check failed: {out_chk}\n{err_chk}"
    for art_id, expected_qids in (
        (seeded["plan_id"], ("OQ-01", "OQ-02", "OQ-03", "OQ-04", "OQ-05", "OQ-06")),
        (seeded["spec_id"], ("OQ-01", "OQ-02")),
        (seeded["backlog_id"], ("OQ-01",)),
        (seeded["research_id"], ("OQ-01",)),
        (seeded["term_id"], ("OQ-01", "OQ-02", "OQ-03")),
    ):
        for qid in expected_qids:
            qrec = oq.load_question_record(repo, art_id, qid, project_context=ctx)
            assert qrec is not None, f"Missing migrated record {art_id} {qid}"
            assert qschema.validate_question_v2(qrec.question, scope="artifact").ok
            if qrec.resolution is not None:
                assert qschema.validate_resolution_v2(qrec.resolution).ok


def test_non_project_dir_and_help_surface(tmp_path: Path) -> None:
    """V-03: non-project dir exits 2 (cannot-run) with no traceback; --help exits 0 with no em/en dashes."""
    empty_dir = (tmp_path / "not_a_project").resolve()
    empty_dir.mkdir(parents=True, exist_ok=True)

    rc_h, out_h, err_h = _run_cli(empty_dir, ["migrate", "questions"])
    assert rc_h == 2
    assert "Traceback" not in err_h
    assert out_h == ""

    rc_a, out_a, err_a = _run_cli(empty_dir, ["migrate", "questions", "--agent"])
    assert rc_a == 2
    assert "Traceback" not in err_a
    rec = _parse_agent_record(out_a, expected_exit=2, repo_root=empty_dir)
    assert rec["outcome"] == "cannot-run"

    rc_j, out_j, err_j = _run_cli(empty_dir, ["migrate", "questions", "--json"])
    assert rc_j == 2
    assert "Traceback" not in err_j
    assert str(empty_dir) not in out_j
    assert json.loads(out_j)["status"] == "cannot-run"

    rc_help, out_help, err_help = _run_cli(
        empty_dir, ["migrate", "questions", "--help"]
    )
    assert rc_help == 0, err_help
    assert "--preview-token" in out_help
    assert "--include-terminal" in out_help
    assert "--apply" in out_help
    assert "\u2014" not in out_help and "\u2013" not in out_help
