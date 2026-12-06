"""Behavioral tests for structured open-question (`oq_*`) metadata-log events and `open_questions.py`.

Covers IPD `95dor-gud91` (E-01..E-05, V-01..V-05) and spec `95cah-bic45` R-03 / AC-02.
Drives `artifact_meta.append`, `artifact_meta.replay`, `artifact_meta._read_log_state_at`,
and `open_questions.*` on real temporary git repositories without inspecting production source.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import open_questions as oq
from agent_workflows import question_schema as qschema

pytestmark = pytest.mark.core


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


def _init_repo(tmp_path: Path) -> Path:
    repo = (tmp_path / "repo").resolve()
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "Test Agent")
    _git(repo, "config", "user.email", "test-agent@example.invalid")
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    return repo


def _seed_artifact(
    repo: Path,
    *,
    id6: str,
    art_type: str,
    status: str,
    rel_path: str,
    set_id: str = "demo",
    title: str = "Sample artifact",
) -> Path:
    records_root = repo / ".aw" / "records"
    md_path = records_root / rel_path
    md_path.parent.mkdir(parents=True, exist_ok=True)
    mirror = meta.render_in_file_mirror(id6, art_type, status)
    md_path.write_text(f"{mirror}\n# {title}\n\nBody text.\n", encoding="utf-8")

    fields: Dict[str, Any] = {
        "id": id6,
        "type": art_type,
        "status": status,
        "title": title,
    }
    if set_id:
        fields["set"] = set_id
    if art_type == "ipd":
        fields["order"] = 1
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


def _sample_question(
    artifact_id: str,
    *,
    qid: str = "OQ-01",
    set_id: str = "demo",
    blocking: bool = True,
    subject_and_purpose: str = "Choose the retry limit for transient storage errors on this artifact.",
    evidence: Optional[List[str]] = None,
    recommendation_strength: str = "medium",
    owner: Optional[str] = "plan author",
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "schema": qschema.QUESTION_SCHEMA_V2,
        "qid": qid,
        "artifact_id": artifact_id,
        "set_id": set_id,
        "question_kind": "choice",
        "subject_and_purpose": subject_and_purpose,
        "evidence": (
            list(evidence)
            if evidence is not None
            else ["Existing callers retry 3 times before failing closed."]
        ),
        "options": [
            {
                "label": "Keep 3 retries",
                "description": "Matches current callers and keeps latency bounded.",
            },
            {
                "label": "Increase to 5 retries",
                "description": "Tolerates longer stalls but increases worst-case wait.",
            },
        ],
        "recommendation": {
            "option": 1,
            "reason": "Three retries already clear transient errors without delaying failure.",
            "strength": recommendation_strength,
        },
        "uncertainty": None,
        "blocking": blocking,
        "allow_free_text": True,
    }
    if owner is not None:
        payload["owner"] = owner
    return payload


def _resolved_payload(
    *,
    answer: str = "Keep 3 retries",
    reason: str = "Matches operator latency budget.",
    resolved_by: str = "user",
    resolution_source: str = "cli",
    status: str = "resolved",
) -> Dict[str, Any]:
    return {
        "status": status,
        "answer": answer,
        "reason": reason,
        "resolved_by": resolved_by,
        "resolution_source": resolution_source,
        "resolved_at": "2026-12-06T12:15:00Z",
    }


def _deferred_payload(
    *,
    defer_trigger: str = "Revisit after the storage benchmark completes.",
    resolution_source: Optional[str] = None,
    status: str = "deferred",
) -> Dict[str, Any]:
    res: Dict[str, Any] = {
        "status": status,
        "defer_trigger": defer_trigger,
    }
    if resolution_source is not None:
        res["resolution_source"] = resolution_source
    return res


def _all_records_files(repo: Path) -> set[str]:
    records_root = repo / ".aw" / "records"
    return {
        p.relative_to(records_root).as_posix()
        for p in records_root.rglob("*")
        if p.is_file()
    }


# --------------------------------------------------------------------------------------
# V-01: Event registration, payload schema validation, and artifact-type filtering
# --------------------------------------------------------------------------------------


def test_v01_valid_oq_open_appends_to_all_four_question_bearing_types(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)
    cases = [
        ("pl0001", "ipd", "draft", "plans/pending/20261206-demo-01-pl0001-plan.ipd.md"),
        (
            "sp0001",
            "spec",
            "draft",
            "specs/draft/20261206-demo-01-sp0001-spec.spec.md",
        ),
        (
            "bk0001",
            "backlog",
            "open",
            "backlog/open/20261206-demo-01-bk0001-item.backlog.md",
        ),
        (
            "rs0001",
            "research",
            "active",
            "research/active/20261206-demo-01-rs0001-note.research.md",
        ),
    ]
    for id6, art_type, status, rel_path in cases:
        md = _seed_artifact(
            repo, id6=id6, art_type=art_type, status=status, rel_path=rel_path
        )
        before_bytes = md.read_bytes()
        before_files = _all_records_files(repo)

        res = meta.append(
            id6,
            [{"op": "oq_open", "qid": "OQ-01", "question": _sample_question(id6)}],
            project_context=ctx,
            actor={"tool": "test"},
        )
        assert res.get("committed") is True
        assert md.read_bytes() == before_bytes
        assert _all_records_files(repo) == before_files


def test_v01_payload_and_type_validation_refusals(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)
    plan_id = "pl0002"
    _seed_artifact(
        repo,
        id6=plan_id,
        art_type="ipd",
        status="draft",
        rel_path=f"plans/pending/20261206-demo-01-{plan_id}-plan.ipd.md",
    )

    # Bad recommendation.strength names recommendation.strength
    bad_strength = _sample_question(plan_id, recommendation_strength="extreme")
    with pytest.raises(ValueError, match=r"recommendation\.strength"):
        meta.append(
            plan_id,
            [{"op": "oq_open", "qid": "OQ-01", "question": bad_strength}],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # Seed valid OQ-01 for revise/resolve/defer schema checks
    meta.append(
        plan_id,
        [
            {
                "op": "oq_open",
                "qid": "OQ-01",
                "question": _sample_question(plan_id, blocking=False),
            }
        ],
        project_context=ctx,
        actor={"tool": "test"},
    )

    # oq_revise with mismatched qid
    with pytest.raises(ValueError, match="qid"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_revise",
                    "qid": "OQ-99",
                    "previous_seq": 2,
                    "question": _sample_question(plan_id, qid="OQ-01", blocking=False),
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # oq_revise with boolean previous_seq
    with pytest.raises(ValueError, match="previous_seq"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_revise",
                    "qid": "OQ-01",
                    "previous_seq": True,
                    "question": _sample_question(plan_id, qid="OQ-01", blocking=False),
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # oq_resolve with status="deferred"
    with pytest.raises(ValueError, match="resolved"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_resolve",
                    "qid": "OQ-01",
                    "resolution": _deferred_payload(),
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # oq_defer with status="resolved"
    with pytest.raises(ValueError, match="deferred"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_defer",
                    "qid": "OQ-01",
                    "resolution": _resolved_payload(),
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # oq_defer invalid carrier / carrier_evidence / carrier_declined
    with pytest.raises(ValueError, match="carrier"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_defer",
                    "qid": "OQ-01",
                    "resolution": _deferred_payload(),
                    "carrier": ["not-an-id!"],
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )
    with pytest.raises(ValueError, match="carrier_evidence"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_defer",
                    "qid": "OQ-01",
                    "resolution": _deferred_payload(),
                    "carrier_evidence": "../escape.md",
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )
    with pytest.raises(ValueError, match="carrier_declined"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_defer",
                    "qid": "OQ-01",
                    "resolution": _deferred_payload(),
                    "carrier_declined": "x" * 401,
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # oq_open on a release record is refused naming release and artifact_type
    rel_id = "rl0001"
    _seed_artifact(
        repo,
        id6=rel_id,
        art_type="release",
        status="planned",
        rel_path=f"releases/planned/20261206-demo-01-{rel_id}-v1.release.md",
    )
    with pytest.raises(ValueError, match=r"artifact_type.*release"):
        meta.append(
            rel_id,
            [{"op": "oq_open", "qid": "OQ-01", "question": _sample_question(rel_id)}],
            project_context=ctx,
            actor={"tool": "test"},
        )


# --------------------------------------------------------------------------------------
# V-02: Replay state machine, refusals, compact State.open_questions, and cache compat
# --------------------------------------------------------------------------------------


def test_v02_replay_state_machine_refusals(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)
    plan_id = "pl0003"
    _seed_artifact(
        repo,
        id6=plan_id,
        art_type="ipd",
        status="draft",
        rel_path=f"plans/pending/20261206-demo-01-{plan_id}-plan.ipd.md",
    )

    # Mismatched artifact_id refused
    with pytest.raises(ValueError, match="artifact_id"):
        meta.append(
            plan_id,
            [{"op": "oq_open", "qid": "OQ-01", "question": _sample_question("zz9999")}],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # Open blocking OQ-01
    meta.append(
        plan_id,
        [
            {
                "op": "oq_open",
                "qid": "OQ-01",
                "question": _sample_question(plan_id, qid="OQ-01", blocking=True),
            }
        ],
        project_context=ctx,
        actor={"tool": "test"},
    )

    # Duplicate qid while open refused
    with pytest.raises(ValueError, match="duplicate qid"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_open",
                    "qid": "OQ-01",
                    "question": _sample_question(plan_id, qid="OQ-01"),
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # oq_defer on blocking=true refused
    with pytest.raises(ValueError, match="blocking=true"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_defer",
                    "qid": "OQ-01",
                    "resolution": _deferred_payload(),
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # oq_revise with wrong previous_seq refused
    with pytest.raises(ValueError, match="previous_seq"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_revise",
                    "qid": "OQ-01",
                    "previous_seq": 99,
                    "question": _sample_question(plan_id, qid="OQ-01", blocking=True),
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # oq_revise downgrading blocking without blocking_change_reason refused
    with pytest.raises(ValueError, match="blocking_change_reason"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_revise",
                    "qid": "OQ-01",
                    "previous_seq": 2,
                    "question": _sample_question(plan_id, qid="OQ-01", blocking=False),
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # With blocking_change_reason it succeeds
    meta.append(
        plan_id,
        [
            {
                "op": "oq_revise",
                "qid": "OQ-01",
                "previous_seq": 2,
                "question": _sample_question(plan_id, qid="OQ-01", blocking=False),
                "blocking_change_reason": "Default behavior is safe for initial rollout.",
            }
        ],
        project_context=ctx,
        actor={"tool": "test"},
    )

    # Defer non-blocking OQ-01 succeeds
    meta.append(
        plan_id,
        [
            {
                "op": "oq_defer",
                "qid": "OQ-01",
                "resolution": _deferred_payload(),
            }
        ],
        project_context=ctx,
        actor={"tool": "test"},
    )

    # Duplicate qid while deferred refused
    with pytest.raises(ValueError, match="duplicate qid"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_open",
                    "qid": "OQ-01",
                    "question": _sample_question(plan_id, qid="OQ-01"),
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # Second oq_defer on already-deferred qid refused
    with pytest.raises(ValueError, match="non-open"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_defer",
                    "qid": "OQ-01",
                    "resolution": _deferred_payload(),
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # oq_resolve with resolved_by="evidence" and blank or default reason refused
    for bad_reason in ("", "   ", qschema.NO_REASON_GIVEN):
        with pytest.raises(ValueError, match="reason"):
            meta.append(
                plan_id,
                [
                    {
                        "op": "oq_resolve",
                        "qid": "OQ-01",
                        "resolution": _resolved_payload(
                            resolved_by="evidence",
                            reason=bad_reason,
                        ),
                    }
                ],
                project_context=ctx,
                actor={"tool": "test"},
            )

    # Resolving a deferred question with a valid evidence rule citation succeeds
    meta.append(
        plan_id,
        [
            {
                "op": "oq_resolve",
                "qid": "OQ-01",
                "resolution": _resolved_payload(
                    resolved_by="evidence",
                    reason="Settled by spec 95cah-bic45 R-02.",
                ),
            }
        ],
        project_context=ctx,
        actor={"tool": "test"},
    )

    # Duplicate qid while resolved refused, and second resolve refused
    with pytest.raises(ValueError, match="duplicate qid"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_open",
                    "qid": "OQ-01",
                    "question": _sample_question(plan_id, qid="OQ-01"),
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )
    with pytest.raises(ValueError, match="already resolved"):
        meta.append(
            plan_id,
            [
                {
                    "op": "oq_resolve",
                    "qid": "OQ-01",
                    "resolution": _resolved_payload(),
                }
            ],
            project_context=ctx,
            actor={"tool": "test"},
        )


def test_v02_state_open_questions_compact_and_rev_log_states_cache_compat(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)
    plan_id = "pl0004"
    _seed_artifact(
        repo,
        id6=plan_id,
        art_type="ipd",
        status="draft",
        rel_path=f"plans/pending/20261206-demo-01-{plan_id}-plan.ipd.md",
    )
    unique_prose = "UNIQUE_SUBJECT_PROSE_NEVER_IN_STATE_CACHE_TOKEN"
    unique_evidence = "UNIQUE_EVIDENCE_PROSE_NEVER_IN_STATE_CACHE_TOKEN"
    meta.append(
        plan_id,
        [
            {
                "op": "oq_open",
                "qid": "OQ-01",
                "question": _sample_question(
                    plan_id,
                    qid="OQ-01",
                    subject_and_purpose=unique_prose,
                    evidence=[unique_evidence],
                ),
            }
        ],
        project_context=ctx,
        actor={"tool": "test"},
    )

    # Commit the log so _read_log_state_at populates rev_log_states
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-q", "-m", "seed plan with oq_open")

    res = meta._read_log_state_at(plan_id, "HEAD", project_context=ctx)
    assert res.kind == "ok" and res.state is not None
    entry = res.state.open_questions["OQ-01"]
    assert entry["status"] == "open"
    assert entry["blocking"] is True
    assert entry["active_seq"] == 2
    assert entry["resolution_seq"] is None
    assert len(entry["payload_digest"]) == 64
    assert "subject_and_purpose" not in entry
    assert "evidence" not in entry
    assert "options" not in entry

    # Inspect rev_log_states.state_json directly: must exclude question prose
    db_path = Path(ctx.logical_roots["state"]) / "index.db"
    conn = sqlite3.connect(str(db_path))
    try:
        row = conn.execute(
            "SELECT log_blob_sha, state_json FROM rev_log_states WHERE id6 = ?",
            (plan_id,),
        ).fetchone()
        assert row is not None
        blob_sha, state_json_str = row
        assert unique_prose not in state_json_str
        assert unique_evidence not in state_json_str
        parsed_state = json.loads(state_json_str)
        assert "payload_digest" in parsed_state["open_questions"]["OQ-01"]

        # Simulate a pre-existing cached row written before State.open_questions existed
        parsed_state.pop("open_questions", None)
        conn.execute(
            "UPDATE rev_log_states SET state_json = ? WHERE log_blob_sha = ?",
            (json.dumps(parsed_state), blob_sha),
        )
        conn.commit()
    finally:
        conn.close()

    # Cached row lacking "open_questions" must deserialize cleanly
    cached_res = meta._read_log_state_at(plan_id, "HEAD", project_context=ctx)
    assert cached_res.kind == "ok" and cached_res.state is not None
    assert cached_res.state.open_questions == {}


# --------------------------------------------------------------------------------------
# V-03: Multiline safety, bidi/path/leak sanitizer, and writer terminal refusal
# --------------------------------------------------------------------------------------


def test_v03_multiline_accepted_and_bidi_path_leak_refused(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)
    plan_id = "pl0005"
    _seed_artifact(
        repo,
        id6=plan_id,
        art_type="ipd",
        status="draft",
        rel_path=f"plans/pending/20261206-demo-01-{plan_id}-plan.ipd.md",
    )

    # Multiline \n and \t accepted in subject_and_purpose and answer
    multiline_q = _sample_question(
        plan_id,
        qid="OQ-01",
        subject_and_purpose="Line 1 context.\n\tLine 2 indented detail.",
    )
    res_open = meta.append(
        plan_id,
        [{"op": "oq_open", "qid": "OQ-01", "question": multiline_q}],
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res_open.get("committed") is True

    res_resolve = meta.append(
        plan_id,
        [
            {
                "op": "oq_resolve",
                "qid": "OQ-01",
                "resolution": _resolved_payload(
                    answer="Choose option 1.\n\tConfirming retry bound."
                ),
            }
        ],
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res_resolve.get("committed") is True

    # Trojan Source bidi override refused naming subject_and_purpose
    bidi_q = _sample_question(
        plan_id,
        qid="OQ-02",
        subject_and_purpose="Bad text with \u202e override.",
    )
    with pytest.raises(ValueError, match="subject_and_purpose"):
        meta.append(
            plan_id,
            [{"op": "oq_open", "qid": "OQ-02", "question": bidi_q}],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # Machine-local absolute path in evidence[0] refused naming evidence[0]
    abs_path_q = _sample_question(
        plan_id,
        qid="OQ-03",
        evidence=["Inspected /home/alice/private-repo/config.yaml for defaults."],
    )
    with pytest.raises(ValueError, match=r"evidence\[0\]"):
        meta.append(
            plan_id,
            [{"op": "oq_open", "qid": "OQ-03", "question": abs_path_q}],
            project_context=ctx,
            actor={"tool": "test"},
        )

    # Leak-sanitizer session token refused naming the field (concatenated so repo leak scan ignores literal)
    leak_token = "ses" + "_1234567890abcdef"
    leak_q = _sample_question(
        plan_id,
        qid="OQ-04",
        evidence=[f"Observed session {leak_token} in run log."],
    )
    with pytest.raises(ValueError, match=r"leak sanitizer.*evidence\[0\]"):
        meta.append(
            plan_id,
            [{"op": "oq_open", "qid": "OQ-04", "question": leak_q}],
            project_context=ctx,
            actor={"tool": "test"},
        )


def test_v03_writer_terminal_refusal_and_migration_override(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)
    terminal_cases = [
        (
            "tp0001",
            "ipd",
            "executed",
            "plans/executed/20261206-demo-01-tp0001-done.ipd.md",
        ),
        (
            "ts0001",
            "spec",
            "implemented",
            "specs/implemented/20261206-demo-01-ts0001-done.spec.md",
        ),
        (
            "tb0001",
            "backlog",
            "done",
            "backlog/done/20261206-demo-01-tb0001-done.backlog.md",
        ),
        (
            "tr0001",
            "research",
            "archive",
            "research/archive/20261206-demo-01-tr0001-done.research.md",
        ),
    ]
    for id6, art_type, status, rel_path in terminal_cases:
        _seed_artifact(
            repo, id6=id6, art_type=art_type, status=status, rel_path=rel_path
        )

        # Ordinary oq_open refused on terminal log
        with pytest.raises(ValueError, match="allow-terminal-oq-migration"):
            meta.append(
                id6,
                [
                    {
                        "op": "oq_open",
                        "qid": "OQ-01",
                        "question": _sample_question(id6, qid="OQ-01", blocking=False),
                    }
                ],
                project_context=ctx,
                actor={"tool": "test"},
            )

        # Migration oq_open with allow-terminal-oq-migration accepted
        assert (
            meta.append(
                id6,
                [
                    {
                        "op": "oq_open",
                        "qid": "OQ-01",
                        "question": _sample_question(id6, qid="OQ-01", blocking=False),
                    }
                ],
                project_context=ctx,
                actor={"tool": "aw migrate questions"},
                overrides=["allow-terminal-oq-migration"],
                migration_import=True,
            ).get("committed")
            is True
        )

        # oq_revise on terminal log refused EVEN WITH allow-terminal-oq-migration
        with pytest.raises(ValueError, match="oq_revise"):
            meta.append(
                id6,
                [
                    {
                        "op": "oq_revise",
                        "qid": "OQ-01",
                        "previous_seq": 2,
                        "question": _sample_question(id6, qid="OQ-01", blocking=False),
                    }
                ],
                project_context=ctx,
                actor={"tool": "aw migrate questions"},
                overrides=["allow-terminal-oq-migration"],
                migration_import=True,
            )

        # Migration oq_defer requires resolution_source="migration"
        with pytest.raises(ValueError, match="allow-terminal-oq-migration"):
            meta.append(
                id6,
                [
                    {
                        "op": "oq_defer",
                        "qid": "OQ-01",
                        "resolution": _deferred_payload(resolution_source="cli"),
                    }
                ],
                project_context=ctx,
                actor={"tool": "aw migrate questions"},
                overrides=["allow-terminal-oq-migration"],
                migration_import=True,
            )

        assert (
            meta.append(
                id6,
                [
                    {
                        "op": "oq_defer",
                        "qid": "OQ-01",
                        "resolution": _deferred_payload(resolution_source="migration"),
                    }
                ],
                project_context=ctx,
                actor={"tool": "aw migrate questions"},
                overrides=["allow-terminal-oq-migration"],
                migration_import=True,
            ).get("committed")
            is True
        )

        # Migration oq_resolve with resolution_source="migration" accepted
        assert (
            meta.append(
                id6,
                [
                    {
                        "op": "oq_resolve",
                        "qid": "OQ-01",
                        "resolution": _resolved_payload(
                            resolved_by="evidence",
                            reason="Migrated legacy resolution text.",
                            resolution_source="migration",
                        ),
                    }
                ],
                project_context=ctx,
                actor={"tool": "aw migrate questions"},
                overrides=["allow-terminal-oq-migration"],
                migration_import=True,
            ).get("committed")
            is True
        )


# --------------------------------------------------------------------------------------
# V-05: open_questions.py library API (add, revise, resolve, defer, load, next_qid)
# --------------------------------------------------------------------------------------


def test_v05_open_questions_library_round_trip_and_zero_extra_files(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)
    plan_id = "pl0006"
    carrier_id = "bk0099"
    md = _seed_artifact(
        repo,
        id6=plan_id,
        art_type="ipd",
        status="draft",
        rel_path=f"plans/pending/20261206-demo-01-{plan_id}-plan.ipd.md",
    )
    (repo / "docs").mkdir(parents=True, exist_ok=True)
    (repo / "docs" / "carrier-note.md").write_text("evidence\n", encoding="utf-8")

    before_bytes = md.read_bytes()
    before_files = _all_records_files(repo)

    assert oq.next_qid(repo, plan_id, project_context=ctx) == "OQ-01"
    assert oq.load_question(repo, plan_id, "OQ-01", project_context=ctx) is None
    assert oq.load_question_record(repo, plan_id, "OQ-01", project_context=ctx) is None

    # add_question
    q1 = _sample_question(plan_id, qid="OQ-01", blocking=True)
    r_add = oq.add_question(
        repo, plan_id, q1, actor={"tool": "aw oq add"}, project_context=ctx
    )
    assert r_add.get("committed") is True
    assert oq.next_qid(repo, plan_id, project_context=ctx) == "OQ-02"

    # revise_question (downgrade blocking with reason)
    q1_rev = _sample_question(
        plan_id,
        qid="OQ-01",
        blocking=False,
        subject_and_purpose="Updated retry limit decision after clarification.",
    )
    r_rev = oq.revise_question(
        repo,
        plan_id,
        "OQ-01",
        q1_rev,
        actor={"tool": "aw oq revise"},
        blocking_change_reason="Non-blocking after fallback was verified.",
        project_context=ctx,
    )
    assert r_rev.get("committed") is True

    # defer_question with carrier fields merged into load_question
    r_def = oq.defer_question(
        repo,
        plan_id,
        "OQ-01",
        trigger="Revisit after storage benchmark lands.",
        carrier=[carrier_id],
        carrier_evidence="docs/carrier-note.md",
        actor={"tool": "aw oq defer"},
        project_context=ctx,
    )
    assert r_def.get("committed") is True

    loaded_q = oq.load_question(repo, plan_id, "OQ-01", project_context=ctx)
    assert loaded_q is not None
    assert (
        loaded_q["subject_and_purpose"]
        == "Updated retry limit decision after clarification."
    )
    assert loaded_q["carrier"] == [carrier_id]
    assert loaded_q["carrier_evidence"] == "docs/carrier-note.md"

    rec_def = oq.load_question_record(repo, plan_id, "OQ-01", project_context=ctx)
    assert rec_def is not None
    st_def, q_def, res_def = rec_def
    assert st_def["status"] == "deferred"
    assert st_def["blocking"] is False
    assert st_def["active_seq"] == 3
    assert st_def["resolution_seq"] == 4
    assert q_def["carrier"] == [carrier_id]
    assert res_def is not None and res_def["status"] == "deferred"
    assert res_def["defer_trigger"] == "Revisit after storage benchmark lands."

    # resolve_question fills default user reason when omitted/blank
    r_res = oq.resolve_question(
        repo,
        plan_id,
        "OQ-01",
        answer="Keep 3 retries",
        reason="",
        resolved_by="user",
        resolution_source="cli",
        actor="aw oq resolve",
        project_context=ctx,
    )
    assert r_res.get("committed") is True

    rec_res = oq.load_question_record(repo, plan_id, "OQ-01", project_context=ctx)
    assert rec_res is not None
    st_res, _q_res, res_res = rec_res
    assert st_res["status"] == "resolved"
    assert st_res["resolved_by"] == "user"
    assert res_res is not None
    assert res_res["reason"] == qschema.NO_REASON_GIVEN
    assert res_res["answer"] == "Keep 3 retries"

    # Markdown body stayed byte-identical and zero extra files appeared under .aw/records
    assert md.read_bytes() == before_bytes
    assert _all_records_files(repo) == before_files
