"""Core behavioral tests for log-aware review mirrors, prompt metadata, and check_engine plan checks (83pot-zov48)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from agent_workflows import (
    artifact_meta as meta,
)
from agent_workflows import (
    artifact_rename,
    check_engine,
    prompts,
)
from agent_workflows import (
    review_findings as rf,
)

pytestmark = pytest.mark.core


def _init_log_repo(tmp_path: Path, *, name: str = "repo") -> Path:
    repo = tmp_path / name
    for sub in (
        ".aw/config",
        ".aw/state",
        ".aw/records/meta",
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/specs/to-review",
        ".aw/records/specs/approved",
        ".aw/records/backlog/open",
        ".aw/records/prompts/pending",
        ".aw/records/prompts/executed",
        ".aw/records/reviews",
    ):
        (repo / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "metadata_schema": 2,
                "records_backend": "repository",
                "placements": {"records": "target-tracked"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return repo


def _write_log(repo: Path, id6: str, events: list[dict]) -> Path:
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    norm = []
    for ev in events:
        row = {"v": 1, **ev}
        if row.get("by_human") is False:
            row.pop("by_human", None)
        norm.append(row)
    log_path.write_text(
        "\n".join(json.dumps(ev, separators=(",", ":")) for ev in norm) + "\n",
        encoding="utf-8",
    )
    return log_path


def _create_log_plan(
    repo: Path,
    id6: str,
    *,
    status: str = "to-review",
    bucket: str = "pending",
    slug: str = "sample-plan",
    set_id: str = "demo",
    order: int = 1,
    priority: str | None = "medium",
    work_kind: str | None = "bug",
    scope_paths: list[str] | None = None,
    item_dependencies: list[dict] | None = None,
    body_extra: str = "",
    extra_events: list[dict] | None = None,
) -> Path:
    rel = f"plans/{bucket}/20261126-{set_id}-{order:02d}-{id6}-{slug}.ipd.md"
    plan_path = repo / ".aw" / "records" / rel
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    mirror = meta.render_in_file_mirror(id6, "ipd", status)
    plan_path.write_text(
        mirror
        + f"# IPD: {slug}\n\n"
        + "## Goal\n\nVerify log-aware checks.\n\n"
        + "## Open questions\n\n"
        + (body_extra if body_extra else "None open.\n"),
        encoding="utf-8",
    )
    fields: dict = {
        "type": "ipd",
        "status": status,
        "plan_role": "child",
        "set": set_id,
        "order": order,
        "author": "test-agent",
        "scope_paths": scope_paths
        if scope_paths is not None
        else [f".aw/records/{rel}"],
    }
    if priority is not None:
        fields["priority"] = priority
    if work_kind is not None:
        fields["work_kind"] = work_kind
    if item_dependencies is not None:
        fields["item_dependencies"] = item_dependencies
    else:
        fields["dependency_declaration"] = "none"
    events: list[dict] = [
        {
            "seq": 0,
            "append": 0,
            "op": "checkpoint",
            "at": "2026-11-26T10:00:00Z",
            "actor": {"tool": "test"},
            "path": rel,
            "fields": fields,
            "message": "created",
        }
    ]
    if extra_events:
        events.extend(extra_events)
    _write_log(repo, id6, events)
    return plan_path


def _create_log_spec(
    repo: Path,
    id6: str,
    *,
    status: str = "to-review",
    bucket: str = "to-review",
    slug: str = "sample-spec",
    extra_events: list[dict] | None = None,
) -> Path:
    rel = f"specs/{bucket}/20261126-{id6}-01-{id6}-{slug}.spec.md"
    spec_path = repo / ".aw" / "records" / rel
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    mirror = meta.render_in_file_mirror(id6, "spec", status)
    spec_path.write_text(mirror + f"# Spec: {slug}\n\nBody.\n", encoding="utf-8")
    events: list[dict] = [
        {
            "seq": 0,
            "append": 0,
            "op": "checkpoint",
            "at": "2026-11-26T10:00:00Z",
            "actor": {"tool": "test"},
            "path": rel,
            "fields": {"type": "spec", "status": status, "set": id6, "order": 1},
            "message": "created",
        }
    ]
    if extra_events:
        events.extend(extra_events)
    _write_log(repo, id6, events)
    return spec_path


def _render_mirror_review(
    subject_id: str,
    subject_type: str = "ipd",
    *,
    review_ref: str | None = None,
    findings_rows: list[str] | None = None,
    decisions_rows: list[str] | None = None,
    include_rounds: bool = True,
) -> str:
    header = meta.render_review_mirror(subject_id, subject_type, review_ref=review_ref)
    parts = [header, "# Plan Review\n"]
    if include_rounds:
        parts.append("## Round 1\n\n### Findings\n\n")
        parts.append(
            "| Id | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |\n"
            "|---|---|---|---|---|---|---|---|---|\n"
        )
        for row in findings_rows or []:
            parts.append(row.rstrip("\n") + "\n")
        parts.append("\n### Decisions\n\n")
        parts.append(
            "| Id | Question | Chosen | Alternatives | Basis | Reversible |\n"
            "|---|---|---|---|---|---|\n"
        )
        for row in decisions_rows or []:
            parts.append(row.rstrip("\n") + "\n")
    return "".join(parts)


# --------------------------------------------------------------------------------------
# 1. Spec 45xew-rij49 Section 4.1a .review.md mirrors, SQLite projection, and review checks
# --------------------------------------------------------------------------------------


def test_review_mirror_parsing_and_subject_id_with_legacy_parity() -> None:
    valid_text = _render_mirror_review("ab12cd", "ipd", review_ref="20261126-demo-01")
    parsed = meta.parse_review_mirror(valid_text)
    assert parsed == {
        "subject": "ab12cd",
        "subject_type": "ipd",
        "ref": "20261126-demo-01",
    }
    assert meta.read_review_subject_id(valid_text) == "ab12cd"

    # BOM-prefixed mirror parses cleanly
    bom_text = "\ufeff" + valid_text
    assert meta.parse_review_mirror(bom_text) == parsed
    assert meta.read_review_subject_id(bom_text) == "ab12cd"

    # Unknown YAML key fails closed
    bad_key_text = (
        "---\n"
        "subject: ab12cd\n"
        "subject_type: ipd\n"
        "unexpected_key: oops\n"
        "---\n"
        "## Round 1\n"
    )
    with pytest.raises(ValueError, match="unknown review front matter key"):
        meta.parse_review_mirror(bad_key_text)

    # parse_review_text on valid spec-4.1a mirror produces zero REV-M101 diagnostics
    doc = rf.parse_review_text(valid_text)
    assert doc.diagnostics == ()
    assert doc.subject_id == "ab12cd"
    assert doc.subject_type == "ipd"
    assert len(doc.rounds) == 1

    # Invalid subject_type emits REV-M102 (D_UNKNOWN_SUBJECT_TYPE), not REV-M101
    bad_type_text = _render_mirror_review("ab12cd", "bogus")
    bad_type_doc = rf.parse_review_text(bad_type_text)
    assert [d.code for d in bad_type_doc.diagnostics] == [rf.D_UNKNOWN_SUBJECT_TYPE]

    # Missing rounds emits REV-R001 (D_NO_ROUNDS)
    no_rounds_text = _render_mirror_review("ab12cd", "ipd", include_rounds=False)
    no_rounds_doc = rf.parse_review_text(no_rounds_text)
    assert [d.code for d in no_rounds_doc.diagnostics] == [rf.D_NO_ROUNDS]

    # Malformed YAML header fails closed with REV-M101 (even if legacy-named keys are present)
    bad_key_doc = rf.parse_review_text(bad_key_text)
    assert rf.D_MISSING_META in {d.code for d in bad_key_doc.diagnostics}
    malformed_five_key_yaml = (
        "---\n"
        "subject_id: ab12cd\n"
        "subject_type: ipd\n"
        "reviewed_at: 2026-11-26\n"
        "reviewer: test-agent\n"
        "verdict: APPROVE\n"
        "---\n"
        "## Round 1\n"
    )
    assert meta.read_review_subject_id(malformed_five_key_yaml) is None
    malformed_five_doc = rf.parse_review_text(malformed_five_key_yaml)
    assert rf.D_MISSING_META in {d.code for d in malformed_five_doc.diagnostics}

    # Legacy 5-bullet review preserves existing validation and subject-id reading
    legacy_text = rf.render_review(
        subject_id="ef34gh",
        subject_type="spec",
        reviewed_at="2026-11-26",
        reviewer="test-agent",
        verdict="APPROVE",
        rounds=[rf.Round(1, (), ())],
    )
    assert meta.read_review_subject_id(legacy_text) == "ef34gh"
    assert rf.parse_review_text(legacy_text).diagnostics == ()

    incomplete_legacy = (
        "# Review\n\n- Subject-Id: ef34gh\n- Subject-Type: spec\n\n## Round 1\n"
    )
    incomplete_doc = rf.parse_review_text(incomplete_legacy)
    assert rf.D_MISSING_META in {d.code for d in incomplete_doc.diagnostics}


def test_sqlite_review_projection_preserves_log_rows_and_tracks_parse_ok(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path)
    gate_event = {
        "seq": 1,
        "append": 1,
        "op": "review",
        "at": "2026-11-26T11:00:00Z",
        "actor": {"tool": "spec-review"},
        "by_human": False,
        "review_kind": "gate",
        "round": 1,
        "review_ref": "20261126-rev-r1",
        "verdict": "APPROVE",
        "observed_day": "2026-11-26",
        "readiness": None,
        "review_depth": "standard",
        "findings_summary": "0 findings",
        "reviewer": "test-reviewer",
    }
    _create_log_spec(repo, "sp1001", extra_events=[gate_event])

    ctx = meta.legacy_context(repo)
    # Log-sourced op: "review" is visible to query(latest_gate_review_of=...) and attestation
    res = meta.query(latest_gate_review_of="sp1001", project_context=ctx)
    assert [st.id6 for st in res.rows] == ["sp1001"]
    assert rf.review_attestation_missing(repo, "sp1001", "spec") is None

    # Adding a spec-4.1a .review.md with explicit ref: indexes review_files without clobbering reviews
    rev_path = (
        repo
        / ".aw"
        / "records"
        / "reviews"
        / "20261126-sp1001-01-xx9999-sample-spec.review.md"
    )
    rev_path.write_text(
        _render_mirror_review("sp1001", "spec", review_ref="20261126-rev-r1"),
        encoding="utf-8",
    )
    rows = meta.review_rows("sp1001", project_context=ctx)
    assert len(rows) == 1
    assert rows[0]["parse_ok"] is True

    db_path = Path(ctx.logical_roots["state"]) / "index.db"
    conn = sqlite3.connect(db_path)
    try:
        rf_row = conn.execute(
            "SELECT subject_id6, review_ref, parse_ok FROM review_files WHERE subject_id6 = ?",
            ("sp1001",),
        ).fetchone()
        assert rf_row == ("sp1001", "20261126-rev-r1", 1)
        rev_rows = conn.execute(
            "SELECT subject_id6, seq, review_ref, round, review_kind, verdict, reviewer "
            "FROM reviews WHERE subject_id6 = ?",
            ("sp1001",),
        ).fetchall()
        assert rev_rows == [
            ("sp1001", 1, "20261126-rev-r1", 1, "gate", "APPROVE", "test-reviewer")
        ]
    finally:
        conn.close()

    # Removing the .review.md deletes only review_files; log-owned reviews rows survive
    rev_path.unlink()
    assert meta.review_rows("sp1001", project_context=ctx) == []
    res_after_rm = meta.query(latest_gate_review_of="sp1001", project_context=ctx)
    assert [st.id6 for st in res_after_rm.rows] == ["sp1001"]
    assert rf.review_attestation_missing(repo, "sp1001", "spec") is None

    # Malformed .review.md (missing rounds) caches parse_ok=False
    bad_rev = (
        repo
        / ".aw"
        / "records"
        / "reviews"
        / "20261126-sp1001-02-sp1001-broken.review.md"
    )
    bad_rev.write_text(
        _render_mirror_review("sp1001", "spec", include_rounds=False),
        encoding="utf-8",
    )
    bad_rows = meta.review_rows("sp1001", project_context=ctx)
    assert len(bad_rows) == 1
    assert bad_rows[0]["parse_ok"] is False


def test_review_dangling_and_escalation_checks_on_log_format_plans(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path)
    plan_path = _create_log_plan(repo, "pl1001", status="to-review")
    _create_log_spec(repo, "sp2001", status="to-review")

    reviews_dir = repo / ".aw" / "records" / "reviews"
    # Valid ipd and spec review mirrors
    valid_ipd_rev = reviews_dir / "20261126-demo-01-pl1001-plan.review.md"
    valid_ipd_rev.write_text(
        _render_mirror_review(
            "pl1001",
            "ipd",
            findings_rows=[
                "| PR-001 | high | in-scope | logic | file.py | unescalated bug | med | open | pending |"
            ],
            decisions_rows=["| D-01 | change schema? | yes | keep old | spec | no |"],
        ),
        encoding="utf-8",
    )
    (reviews_dir / "20261126-sp2001-01-sp2001-spec.review.md").write_text(
        _render_mirror_review("sp2001", "spec"), encoding="utf-8"
    )
    # Dangling ipd and spec mirrors
    dangling_ipd = reviews_dir / "20261126-demo-02-zz1111-missing-plan.review.md"
    dangling_ipd.write_text(_render_mirror_review("zz1111", "ipd"), encoding="utf-8")
    dangling_spec = reviews_dir / "20261126-zz2222-01-zz2222-missing-spec.review.md"
    dangling_spec.write_text(_render_mirror_review("zz2222", "spec"), encoding="utf-8")
    # Invalid subject_type must NOT default to ipd
    invalid_type_rev = reviews_dir / "20261126-demo-03-zz3333-bad-type.review.md"
    invalid_type_rev.write_text(
        _render_mirror_review("zz3333", "bogus"), encoding="utf-8"
    )

    dangling = check_engine.check_review_dangling(repo)
    dangling_paths = {Path(d.location).name for d in dangling}
    assert dangling_paths == {dangling_ipd.name, dangling_spec.name}
    assert all(d.rule == "check.review-dangling" for d in dangling)

    # Finding escalation flags unescalated HIGH finding without false REV-M101 malformed drift
    plan_text = plan_path.read_text(encoding="utf-8")
    f_drift = check_engine.evaluate_review_finding_escalation(
        repo, plan_path=plan_path, plan_text=plan_text, threshold="high"
    )
    assert len(f_drift) == 1
    assert f_drift[0].rule == "check.review-finding-unescalated"
    assert "PR-001" in f_drift[0].detail
    assert "REV-M101" not in f_drift[0].detail

    # Decision escalation flags unescalated Reversible: no decision
    d_drift = check_engine.evaluate_review_decision_escalation(
        repo, plan_path=plan_path, plan_text=plan_text
    )
    assert len(d_drift) == 1
    assert d_drift[0].rule == "check.review-decision-unescalated"
    assert "D-01" in d_drift[0].detail

    # Escalating via a blocking OQ carrying - Finding: PR-001 clears both
    escalated_plan_path = _create_log_plan(
        repo,
        "pl1001",
        status="to-review",
        body_extra=(
            "### OQ-01: Resolve PR-001 and D-01\n\n"
            "- Status: open\n"
            "- Blocking: yes\n"
            "- Finding: PR-001\n"
            "- Question: Should we proceed?\n"
        ),
    )
    escalated_text = escalated_plan_path.read_text(encoding="utf-8")
    assert (
        check_engine.evaluate_review_finding_escalation(
            repo,
            plan_path=escalated_plan_path,
            plan_text=escalated_text,
            threshold="high",
        )
        == []
    )
    assert (
        check_engine.evaluate_review_decision_escalation(
            repo, plan_path=escalated_plan_path, plan_text=escalated_text
        )
        == []
    )


# --------------------------------------------------------------------------------------
# 2. Staged-prompt mirrors and check_engine.validate_prompt_content
# --------------------------------------------------------------------------------------


def test_staged_prompt_mirror_detection_parsing_and_legacy_non_corruption(
    tmp_path: Path,
) -> None:
    managed = (
        meta.render_in_file_mirror("pr1001", "prompt", "pending")
        + "# Prompt Body\n\nAnalyze the repository.\n"
    )
    bom_managed = "\ufeff" + managed
    legacy = (
        "<!-- aw-prompt: Kind: research | Status: pending . "
        + meta.PROMPT_METADATA_TRAILER
        + " -->\n# Legacy Prompt\n"
    )
    commentless = "# Plain Prompt\n\nNo metadata comment.\n"
    line2_comment = "# Heading\n" + managed

    assert meta.has_prompt_metadata_comment(managed) is True
    assert meta.has_prompt_metadata_comment(bom_managed) is True
    assert meta.has_prompt_metadata_comment(legacy) is True
    assert meta.has_prompt_metadata_comment(commentless) is False
    assert meta.has_prompt_metadata_comment(line2_comment) is False

    # parse_staged_prompt_mirror and read_text extract clean id and status without trailer
    assert meta.parse_staged_prompt_mirror(managed) == {
        "id": "pr1001",
        "status": "pending",
    }
    assert meta.parse_staged_prompt_mirror(bom_managed) == {
        "id": "pr1001",
        "status": "pending",
    }
    for sample in (managed, bom_managed):
        st = meta.read_text(sample, record_type="prompt")
        assert st.id6 == "pr1001"
        assert st.status == "pending"
        assert st.legacy_raw_status == "pending"

    # Legacy rewriters must never corrupt a post-cutover managed prompt mirror
    assert (
        meta.inject_prompt_metadata_id6(managed, id6="zz9999", set_id="demo") == managed
    )
    assert meta.update_prompt_metadata_status(managed, "executed") == managed
    assert meta.inject_prompt_metadata_id6(bom_managed, id6="zz9999") == bom_managed
    assert meta.update_prompt_metadata_status(bom_managed, "executed") == bom_managed

    # Legacy aw-prompt rewriters still work on legacy comments
    updated_legacy = meta.inject_prompt_metadata_id6(legacy, id6="lg1001")
    assert "Id: lg1001" in updated_legacy
    updated_legacy_status = meta.update_prompt_metadata_status(
        updated_legacy, "executed"
    )
    assert "Status: executed" in updated_legacy_status

    # Downstream callers recognize post-cutover managed prompts cleanly
    repo = _init_log_repo(tmp_path)
    p_dir = repo / ".aw" / "records" / "prompts" / "pending"
    p_file = p_dir / "20261126-demo-01-pr1001-check.prompt.md"
    p_file.write_text(bom_managed, encoding="utf-8")
    assert "pr1001" in prompts._existing_id6s(repo / ".aw" / "records" / "prompts")
    assert artifact_rename._read_existing_id6(p_file, "prompts") == "pr1001"


def test_validate_prompt_content_with_and_without_companion_log(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path)
    pending_dir = repo / ".aw" / "records" / "prompts" / "pending"
    executed_dir = repo / ".aw" / "records" / "prompts" / "executed"

    # 1. Valid post-cutover prompt with companion log -> zero drift
    p_ok_rel = "prompts/pending/20261126-demo-01-pr2001-valid.prompt.md"
    p_ok = repo / ".aw" / "records" / p_ok_rel
    p_ok.write_text(
        meta.render_in_file_mirror("pr2001", "prompt", "pending") + "# Prompt\n",
        encoding="utf-8",
    )
    _write_log(
        repo,
        "pr2001",
        [
            {
                "seq": 0,
                "append": 0,
                "op": "checkpoint",
                "at": "2026-11-26T10:00:00Z",
                "actor": {"tool": "test"},
                "path": p_ok_rel,
                "fields": {
                    "type": "prompt",
                    "status": "pending",
                    "prompt_kind": "research",
                    "set": "demo",
                    "order": 1,
                },
                "message": "created",
            }
        ],
    )
    assert check_engine.validate_prompt_content(p_ok, repo_root=repo) == []

    # 2. Valid post-cutover prompt WITHOUT companion log -> zero drift
    p_nolog = pending_dir / "20261126-demo-02-pr2002-nolog.prompt.md"
    p_nolog.write_text(
        meta.render_in_file_mirror("pr2002", "prompt", "pending") + "# Prompt\n",
        encoding="utf-8",
    )
    assert check_engine.validate_prompt_content(p_nolog, repo_root=repo) == []

    # 3. Filename / id mismatch -> check.prompt-id-mismatch
    p_bad_id = pending_dir / "20261126-demo-03-pr2003-mismatch.prompt.md"
    p_bad_id.write_text(
        meta.render_in_file_mirror("zz8888", "prompt", "pending") + "# Prompt\n",
        encoding="utf-8",
    )
    id_drift = check_engine.validate_prompt_content(p_bad_id, repo_root=repo)
    assert [d.rule for d in id_drift] == ["check.prompt-id-mismatch"]

    # 4. Status / bucket mismatch WITHOUT companion log -> check.prompt-status-mismatch
    p_bad_st_nolog = pending_dir / "20261126-demo-04-pr2004-wrong-bucket.prompt.md"
    p_bad_st_nolog.write_text(
        meta.render_in_file_mirror("pr2004", "prompt", "executed") + "# Prompt\n",
        encoding="utf-8",
    )
    st_drift_nolog = check_engine.validate_prompt_content(
        p_bad_st_nolog, repo_root=repo
    )
    assert [d.rule for d in st_drift_nolog] == ["check.prompt-status-mismatch"]

    # 5. Status / bucket mismatch WITH companion log -> check.prompt-status-mismatch
    p_bad_st_rel = "prompts/executed/20261126-demo-05-pr2005-logged-mismatch.prompt.md"
    p_bad_st_log = executed_dir / "20261126-demo-05-pr2005-logged-mismatch.prompt.md"
    p_bad_st_log.write_text(
        meta.render_in_file_mirror("pr2005", "prompt", "pending") + "# Prompt\n",
        encoding="utf-8",
    )
    _write_log(
        repo,
        "pr2005",
        [
            {
                "seq": 0,
                "append": 0,
                "op": "checkpoint",
                "at": "2026-11-26T10:00:00Z",
                "actor": {"tool": "test"},
                "path": p_bad_st_rel,
                "fields": {
                    "type": "prompt",
                    "status": "pending",
                    "prompt_kind": "research",
                    "set": "demo",
                    "order": 5,
                },
                "message": "created",
            }
        ],
    )
    st_drift_log = check_engine.validate_prompt_content(p_bad_st_log, repo_root=repo)
    assert [d.rule for d in st_drift_log] == ["check.prompt-status-mismatch"]

    # 6. Commentless post-cutover prompt -> check.prompt-metadata-missing
    p_nocomment = pending_dir / "20261126-demo-06-pr2006-commentless.prompt.md"
    p_nocomment.write_text("# Commentless Prompt\n\nBody.\n", encoding="utf-8")
    missing_drift = check_engine.validate_prompt_content(p_nocomment, repo_root=repo)
    assert [d.rule for d in missing_drift] == ["check.prompt-metadata-missing"]
    assert "aw-managed-prompt" in missing_drift[0].detail


# --------------------------------------------------------------------------------------
# 3. check_engine log-backed plan checks (priority, stale scope, carrier ungated)
# --------------------------------------------------------------------------------------


def test_check_plan_priority_required_on_log_format_plans(tmp_path: Path) -> None:
    repo = _init_log_repo(tmp_path)

    # Missing Priority and Work-Kind on approved -> flagged
    p_missing = _create_log_plan(
        repo,
        "pl3001",
        status="approved",
        order=1,
        priority=None,
        work_kind=None,
    )
    # Populated Priority and Work-Kind on approved -> clean
    _create_log_plan(
        repo,
        "pl3002",
        status="approved",
        order=2,
        priority="high",
        work_kind="feature",
    )
    # Draft plan missing Priority and Work-Kind -> exempt
    _create_log_plan(
        repo,
        "pl3003",
        status="draft",
        order=3,
        priority=None,
        work_kind=None,
    )

    drift = check_engine.check_plan_priority_required(repo)
    by_rule = {d.rule: Path(d.location).resolve() for d in drift}
    assert set(by_rule.keys()) == {
        "check.ipd-priority-required",
        "check.ipd-work-kind-required",
    }
    assert all(path == p_missing.resolve() for path in by_rule.values())


def test_stale_record_scope_paths_reads_log_scope_paths(tmp_path: Path) -> None:
    repo = _init_log_repo(tmp_path)

    # Create an executed target to test moved-terminal detection as well
    _create_log_plan(repo, "tg1001", status="executed", bucket="executed", order=1)

    vanished_target = ".aw/records/plans/pending/20261126-demo-99-va9999-gone.ipd.md"
    moved_old_path = (
        ".aw/records/plans/pending/20261126-demo-01-tg1001-sample-plan.ipd.md"
    )

    plan_path = _create_log_plan(
        repo,
        "pl4001",
        status="approved",
        order=2,
        scope_paths=[vanished_target, moved_old_path],
    )
    plan_text = plan_path.read_text(encoding="utf-8")

    # Direct call (no state= passed) resolves log state automatically
    stale = check_engine.stale_record_scope_paths(repo, plan_text)
    classifications = {s.path: s.classification for s in stale}
    assert classifications == {
        vanished_target: check_engine.SCOPE_STALE_VANISHED,
        moved_old_path: check_engine.SCOPE_STALE_MOVED_TERMINAL,
    }

    # Sweep caller also reports both findings
    sweep_drift = check_engine.check_scope_path_target_stale(repo)
    assert len(sweep_drift) == 2
    assert all(d.rule == "check.scope-path-target-stale" for d in sweep_drift)


def test_carrier_ungated_and_find_obligations_carried_by_on_log_format_plans(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path)

    oq_body = (
        "### OQ-01: Decide rollout order\n\n"
        "- Status: open\n"
        "- Blocking: yes\n"
        "- Carrier: bk1001\n"
        "- Question: Which stage runs first?\n"
    )
    # Edged plan declares matching item_dependencies in its log -> zero drift
    edged_path = _create_log_plan(
        repo,
        "pl5001",
        status="approved",
        order=1,
        item_dependencies=[
            {
                "condition": "state",
                "target_type": "backlog",
                "required_status": "done",
                "raw": "state:backlog:done:bk1001",
                "target_id6": "bk1001",
            }
        ],
        body_extra=oq_body,
    )
    # Unedged plan has no item_dependencies in its log -> flagged
    unedged_path = _create_log_plan(
        repo,
        "pl5002",
        status="approved",
        order=2,
        item_dependencies=[],
        body_extra=oq_body,
    )

    # Direct calls without state= resolve log item_dependencies automatically
    assert (
        check_engine.evaluate_carrier_ungated(
            repo, plan_path=edged_path, plan_text=edged_path.read_text(encoding="utf-8")
        )
        == []
    )
    unedged_drift = check_engine.evaluate_carrier_ungated(
        repo, plan_path=unedged_path, plan_text=unedged_path.read_text(encoding="utf-8")
    )
    assert [d.rule for d in unedged_drift] == ["check.ipd-carrier-ungated"]
    assert "bk1001" in unedged_drift[0].detail

    # Sweep caller flags only the unedged plan
    sweep = check_engine.check_carrier_ungated(repo)
    assert len(sweep) == 1
    assert Path(sweep[0].location).resolve() == unedged_path.resolve()

    # find_obligations_carried_by resolves plan_id6 from YAML mirrors
    carried = check_engine.find_obligations_carried_by(repo, "bk1001")
    assert {c.plan_id6 for c in carried} == {"pl5001", "pl5002"}
