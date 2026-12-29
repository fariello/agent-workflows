"""Behavioral tests for `aw check meta` (spec `45xew-rij49` 4.6; IPD `77zot-vet48` E-01 / V-01).

Every test builds an isolated `tmp_path` fixture repository, runs the real `aw` CLI via
`cli.main`, and asserts on exit codes, parsed `aw.agent/v1` JSONL records, and rule ids.
No test reads production source code.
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
from agent_workflows.agent_schema import validate_agent_record
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout


def _init_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = (tmp_path / name).resolve()
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps({"schema_version": 2, "metadata_schema": 2}),
        encoding="utf-8",
    )
    return repo


def _run_cli(argv: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdout", out), patch("sys.stderr", err):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else 1
    return rc, out.getvalue(), err.getvalue()


def _run_check_meta(repo: Path, *extra: str) -> Tuple[int, str, str]:
    return _run_cli(["check", "meta", "--dir", str(repo), *extra])


def _parse_jsonl(raw: str) -> List[Dict[str, Any]]:
    return [json.loads(ln) for ln in raw.splitlines() if ln.strip()]


def _write_clean_plan(
    repo: Path,
    id6: str = "cm0001",
    *,
    set_id: str = "cmset",
    order: int = 1,
    date_compact: str = "20261109",
    date_iso: str = "2026-11-09",
    status: str = "approved",
    disposition: str = "pending",
    ace: str | None = None,
    model: str | None = None,
    filename_override: str | None = None,
) -> Path:
    fname = (
        filename_override
        or f"{date_compact}-{set_id}-{order:02d}-{id6}-clean-plan.ipd.md"
    )
    rel_dest = f".aw/records/plans/{disposition}/{fname}"
    fields: dict[str, Any] = {
        "title": f"Clean plan {id6}",
        "status": status,
        "set": set_id,
        "order": order,
        "created_day": date_iso,
        "plan_role": "child",
        "priority": "medium",
        "work_kind": "chore",
        "scope_paths": "agent_workflows/demo.py",
        "item_dependencies": "none",
    }
    if ace is not None:
        fields["ace"] = ace
    if model is not None:
        fields["model"] = model
    return RecordBuilder(repo).materialize(
        "ipd",
        id6=id6,
        fields=fields,
        body=f"# IPD: Clean plan {id6}\n\n## Goal\n\nBody text.\n",
        destination=rel_dest,
    )


def _write_log(repo: Path, id6: str, events: List[Dict[str, Any]]) -> Path:
    meta_dir = repo / ".aw" / "records" / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    log_p = meta_dir / f"{id6}.jsonl"
    log_p.write_text(
        "".join(artifact_meta.encode_event(ev) for ev in events),
        encoding="utf-8",
    )
    return log_p


def _finding_rules(records: List[Dict[str, Any]]) -> List[str]:
    return [r["rule"] for r in records if r.get("kind") == "item"]


# --------------------------------------------------------------------------------------------------
# Clean fixture
# --------------------------------------------------------------------------------------------------


def test_clean_fixture_exits_zero_and_names_not_applicable_rows(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "clean")
    _write_clean_plan(repo, "cl0001", order=1)

    RecordBuilder(repo).spec(
        title="Clean",
        when="2026-11-09",
        id6="cl0002",
        status="approved",
        disposition="approved",
        set="cmset",
        order=1,
        slug="clean-spec",
        body="## Scope\n\nText.",
    )

    RecordBuilder(repo).walkthrough(
        id6="cl0003",
        when="2026-11-09",
        set_name="cmset",
        order=1,
        slug="clean-walk",
        body="# Walkthrough: Clean\n\nText.\n",
    )

    RecordBuilder(repo).research(
        id6="cl0004",
        when="2026-11-09",
        set="cmset",
        order=1,
        model="opus",
        research_kind="findings",
        status="active",
        slug="clean-note",
        body="\n# Clean Research\n\nBody.\n",
    )

    RecordBuilder(repo).review(
        subject="cl0001",
        when="2026-11-09",
        set="cmset",
        order=1,
        slug="clean-plan",
        verdict="APPROVE",
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    assert rc == 0, out
    recs = _parse_jsonl(out)
    assert len(recs) == 1
    summary = recs[-1]
    assert validate_agent_record(summary) == []
    assert summary["kind"] == "summary"
    assert summary["outcome"] == "clean"
    assert summary["exit"] == 0
    assert summary["total"] == 0
    assert summary["counts_by_rule"] == {}
    assert summary["not_applicable"] == []


# --------------------------------------------------------------------------------------------------
# One named test per drift kind
# --------------------------------------------------------------------------------------------------


def test_drift_status_mirror(tmp_path: Path) -> None:
    """In-file status mirror disagrees with replayed log status -> meta.status-mirror-drift."""
    repo = _init_repo(tmp_path, "status_mirror")
    rel = "plans/pending/20261109-smset-01-sm0001-status-drift.ipd.md"
    p = repo / ".aw" / "records" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        artifact_meta.render_in_file_mirror("sm0001", "ipd", "draft")
        + "\n# Plan\n\nBody.\n",
        encoding="utf-8",
    )
    _write_log(
        repo,
        "sm0001",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-11-09T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": rel,
                "fields": {
                    "id": "sm0001",
                    "type": "ipd",
                    "status": "approved",
                    "set": "smset",
                    "order": 1,
                    "filename_date": "2026-11-09",
                },
            }
        ],
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 1
    assert _finding_rules(recs) == ["meta.status-mirror-drift"]
    assert recs[-1]["counts_by_rule"] == {"meta.status-mirror-drift": 1}


def test_drift_id_mirror(tmp_path: Path) -> None:
    """In-file id mirror disagrees with log id -> meta.id-mirror-drift."""
    repo = _init_repo(tmp_path, "id_mirror")
    rel = "plans/pending/20261109-idset-01-im0001-id-drift.ipd.md"
    p = repo / ".aw" / "records" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        artifact_meta.render_in_file_mirror("zzzzzz", "ipd", "approved")
        + "\n# Plan\n\nBody.\n",
        encoding="utf-8",
    )
    _write_log(
        repo,
        "im0001",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-11-09T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": rel,
                "fields": {
                    "id": "im0001",
                    "type": "ipd",
                    "status": "approved",
                    "set": "idset",
                    "order": 1,
                    "filename_date": "2026-11-09",
                },
            }
        ],
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 1
    assert sorted(_finding_rules(recs)) == [
        "meta.id-mirror-drift",
        "meta.invalid-record",
    ]


def test_drift_filename_set(tmp_path: Path) -> None:
    """Filename Set disagrees with declared Set -> meta.filename-set-drift."""
    repo = _init_repo(tmp_path, "fn_set")
    _write_clean_plan(
        repo,
        "fs0001",
        set_id="rightset",
        filename_override="20261109-wrongset-01-fs0001-clean-plan.ipd.md",
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 1
    assert _finding_rules(recs) == ["meta.filename-set-drift"]


def test_drift_filename_nn(tmp_path: Path) -> None:
    """Filename NN disagrees with declared Order -> meta.filename-order-drift."""
    repo = _init_repo(tmp_path, "fn_nn")
    _write_clean_plan(
        repo,
        "fn0001",
        order=2,
        filename_override="20261109-cmset-01-fn0001-clean-plan.ipd.md",
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 1
    assert _finding_rules(recs) == ["meta.filename-order-drift"]


def test_drift_filename_id6(tmp_path: Path) -> None:
    """Filename id6 disagrees with declared Id -> meta.filename-id-drift."""
    repo = _init_repo(tmp_path, "fn_id6")
    _write_clean_plan(
        repo,
        "fi0001",
        filename_override="20261109-cmset-01-fi9999-clean-plan.ipd.md",
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 1
    assert _finding_rules(recs) == ["meta.filename-id-drift"]


def test_drift_filename_date(tmp_path: Path) -> None:
    """Filename date disagrees with logged filename_date -> meta.filename-date-drift."""
    repo = _init_repo(tmp_path, "fn_date")
    rel = "plans/pending/20261109-cmset-01-fd0001-clean-plan.ipd.md"
    p = repo / ".aw" / "records" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        artifact_meta.render_in_file_mirror("fd0001", "ipd", "approved")
        + "\n# IPD: Clean plan fd0001\n\n## Goal\n\nBody text.\n",
        encoding="utf-8",
    )
    _write_log(
        repo,
        "fd0001",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-11-09T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": rel,
                "fields": {
                    "id": "fd0001",
                    "type": "ipd",
                    "status": "approved",
                    "set": "cmset",
                    "order": 1,
                    "filename_date": "2026-11-08",
                },
            }
        ],
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 1
    assert _finding_rules(recs) == ["meta.filename-date-drift"]


def test_drift_d177_facet(tmp_path: Path) -> None:
    """D177 attribution facets (.ace.model.) disagree with cached fields -> meta.filename-d177-drift."""
    repo = _init_repo(tmp_path, "d177")
    _write_clean_plan(
        repo,
        "d10001",
        ace="opencode",
        model="sonnet",
        filename_override="20261109-cmset-01-d10001-clean-plan.opencode.opus.ipd.md",
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 1
    assert _finding_rules(recs) == ["meta.filename-d177-drift"]


def test_drift_research_facet(tmp_path: Path) -> None:
    """Research filename facets (order, model, kind) disagree with log fields -> meta.research-facet-drift."""
    repo = _init_repo(tmp_path, "research_facet")
    RecordBuilder(repo).materialize(
        "research",
        id6="rf0001",
        destination=".aw/records/research/20261109-cmset-01-rf0001-study.opus.findings.md",
        fields={
            "set": "cmset",
            "order": 1,
            "model": "opus",
            "research_kind": "survey",
            "status": "active",
            "created_day": "2026-11-09",
            "topic": "Study",
        },
        body="# Study\n\nBody.\n",
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 1
    assert _finding_rules(recs) == ["meta.research-facet-drift"]


def test_drift_disposition(tmp_path: Path) -> None:
    """Disposition directory disagrees with status -> meta.disposition-drift."""
    repo = _init_repo(tmp_path, "disposition")
    _write_clean_plan(
        repo,
        "dp0001",
        status="executed",
        disposition="pending",
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 1
    assert _finding_rules(recs) == ["meta.disposition-drift"]


def test_drift_review_rounds(tmp_path: Path) -> None:
    """Duplicate headings and logged-vs-file round mismatches report drift; sparse, unanchored, and fenced headings do not."""
    # (a1) Logged-vs-file round mismatch reports meta.review-rounds-drift.
    repo_mismatch = _init_repo(tmp_path, "review_rounds_mismatch")
    _write_clean_plan(repo_mismatch, "rr0001")
    rev_mismatch = RecordBuilder(repo_mismatch).review(
        subject="rr0001",
        when="2026-11-09",
        set="cmset",
        order=1,
        slug="clean-plan",
        verdict="APPROVE",
        rounds=[{"number": 1}, {"number": 2}, {"number": 3}],
    )
    rev_mismatch.write_text(
        str(
            RecordBuilder().review(
                subject="rr0001",
                verdict="APPROVE",
                rounds=[{"number": 1}, {"number": 3}],
                text_only=True,
            )
        ),
        encoding="utf-8",
    )
    rc, out, _ = _run_check_meta(repo_mismatch, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 1
    assert _finding_rules(recs) == ["meta.review-rounds-drift"]

    # (a2) Genuine duplicate round headings (## Round 1 repeated twice) report meta.review-rounds-drift.
    repo_dup = _init_repo(tmp_path, "review_rounds_dup")
    _write_clean_plan(repo_dup, "rr0002")
    rev_dup = RecordBuilder(repo_dup).review(
        subject="rr0002",
        when="2026-11-09",
        set="cmset",
        order=1,
        slug="clean-plan",
        verdict="APPROVE",
        rounds=[{"number": 1}],
    )
    rev_dup.write_text(
        rev_dup.read_text(encoding="utf-8") + "\n## Round 1\n\nDuplicate heading.\n",
        encoding="utf-8",
    )
    rc_dup, out_dup, _ = _run_check_meta(repo_dup, "--agent")
    recs_dup = _parse_jsonl(out_dup)
    assert rc_dup == 1
    assert _finding_rules(recs_dup) == ["meta.review-rounds-drift"]

    # (b1) Sparse review file (## Round 1, ## Round 3) reports zero meta.review-rounds-drift errors.
    repo_sparse = _init_repo(tmp_path, "review_rounds_sparse")
    _write_clean_plan(repo_sparse, "rr0003")
    RecordBuilder(repo_sparse).review(
        subject="rr0003",
        when="2026-11-09",
        set="cmset",
        order=1,
        slug="clean-plan",
        verdict="APPROVE",
        rounds=[{"number": 1}, {"number": 3}],
    )
    rc_sparse, out_sparse, _ = _run_check_meta(repo_sparse, "--agent")
    recs_sparse = _parse_jsonl(out_sparse)
    assert rc_sparse == 0, out_sparse
    assert _finding_rules(recs_sparse) == []

    # (b2) Review file containing unanchored (## Round 2 escalation) and fenced (## Round 4) headings
    # reports zero meta.review-rounds-drift errors.
    repo_fenced = _init_repo(tmp_path, "review_rounds_fenced")
    _write_clean_plan(repo_fenced, "rr0004")
    rev_fenced = RecordBuilder(repo_fenced).review(
        subject="rr0004",
        when="2026-11-09",
        set="cmset",
        order=1,
        slug="clean-plan",
        verdict="APPROVE",
        rounds=[{"number": 1}, {"number": 3}],
    )
    rev_fenced.write_text(
        rev_fenced.read_text(encoding="utf-8")
        + "\n## Round 2 escalation\n\nEscalation prose.\n\n```markdown\n## Round 4\n```\n",
        encoding="utf-8",
    )
    rc_fenced, out_fenced, _ = _run_check_meta(repo_fenced, "--agent")
    recs_fenced = _parse_jsonl(out_fenced)
    assert rc_fenced == 0, out_fenced
    assert _finding_rules(recs_fenced) == []


def test_drift_orphan_log(tmp_path: Path) -> None:
    """A meta/<id6>.jsonl file with no tracked record -> meta.orphan-log."""
    repo = _init_repo(tmp_path, "orphan_log")
    _write_clean_plan(repo, "ol0001")
    _write_log(
        repo,
        "orp999",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-11-09T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": "plans/pending/20261109-cmset-02-orp999-missing.ipd.md",
                "fields": {
                    "id": "orp999",
                    "type": "ipd",
                    "status": "draft",
                    "set": "cmset",
                    "order": 2,
                },
            }
        ],
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 1
    assert sorted(_finding_rules(recs)) == ["meta.orphan-log", "meta.path-drift"]
    item = next(
        r for r in recs if r["kind"] == "item" and r["rule"] == "meta.orphan-log"
    )
    assert item["location"].endswith("meta/orp999.jsonl")


# --------------------------------------------------------------------------------------------------
# CLI contract: help, phase-B exclusion from `check all`, --limit, cannot-run
# --------------------------------------------------------------------------------------------------


def test_check_help_names_meta() -> None:
    rc, out, _ = _run_cli(["check", "--help"])
    assert rc == 0
    assert "meta" in out


def test_check_all_excludes_meta_rules_in_phase_b(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "all_excl")
    # Create an orphan log that `aw check meta` flags, and verify `aw check all` does not.
    _write_clean_plan(repo, "ae0001")
    _write_log(
        repo,
        "orp888",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-11-09T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": "plans/pending/20261109-cmset-02-orp888-missing.ipd.md",
                "fields": {"id": "orp888", "type": "ipd", "status": "draft"},
            }
        ],
    )
    rc_meta, out_meta, _ = _run_check_meta(repo, "--agent")
    assert rc_meta == 1
    assert "meta.orphan-log" in _finding_rules(_parse_jsonl(out_meta))

    _rc_all, out_all, _ = _run_cli(["check", "all", "--dir", str(repo), "--agent"])
    all_rec = _parse_jsonl(out_all)[-1]
    all_rules = [d.get("rule", "") for d in all_rec.get("diagnostics", [])]
    assert not any(r.startswith("meta.") for r in all_rules)


def test_check_meta_agent_limit_and_schema_validity(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "limit_test")
    _write_clean_plan(repo, "lm0001", status="executed", disposition="pending")
    _write_clean_plan(
        repo,
        "lm0002",
        order=2,
        filename_override="20261109-wrongset-02-lm0002-clean-plan.ipd.md",
    )

    rc, out, _ = _run_check_meta(repo, "--agent", "--limit", "1")
    assert rc == 1
    recs = _parse_jsonl(out)
    assert len(recs) == 2
    assert recs[0]["kind"] == "item"
    assert "location" in recs[0] and "rule" in recs[0]
    assert validate_agent_record(recs[0]) == []
    summary = recs[1]
    assert validate_agent_record(summary) == []
    assert summary["kind"] == "summary"
    assert summary["total"] == 2
    assert summary["emitted"] == 1
    assert summary["omitted"] == 1
    assert summary["complete"] is False
    assert "--limit 2" in summary["next"]


def test_duplicate_seq_log_never_passes_check_meta(tmp_path: Path) -> None:
    """A duplicate seq in a metadata log always produces a meta.invalid-log finding (AC-17)."""
    repo = _init_repo(tmp_path, "dup_seq")
    rel = "plans/pending/20261109-dvset-01-dv0002-dup-seq.ipd.md"
    p = repo / ".aw" / "records" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        artifact_meta.render_in_file_mirror("dv0002", "ipd", "draft")
        + "\n# Plan\n\nBody.\n",
        encoding="utf-8",
    )
    _write_log(
        repo,
        "dv0002",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-11-09T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": rel,
                "fields": {
                    "id": "dv0002",
                    "type": "ipd",
                    "status": "draft",
                    "set": "dvset",
                    "order": 1,
                },
            },
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-11-09T12:05:00Z",
                "actor": {"tool": "test"},
                "op": "transition",
                "from": "draft",
                "to": "to-review",
            },
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-11-09T12:06:00Z",
                "actor": {"tool": "test"},
                "op": "set",
                "fields": {"priority": "high"},
            },
        ],
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 1
    assert _finding_rules(recs) == ["meta.invalid-log"]


def test_check_meta_outside_project_exits_two(tmp_path: Path) -> None:
    bare = (tmp_path / "bare").resolve()
    bare.mkdir()
    _git(bare, "init", "-q")

    rc, out, _ = _run_check_meta(bare, "--agent")
    assert rc == 2
    rec = _parse_jsonl(out)[-1]
    assert validate_agent_record(rec) == []
    assert rec["outcome"] == "cannot-run"
    assert rec["exit"] == 2


def test_nonartifact_templates_and_prompt_library_excluded(tmp_path: Path) -> None:
    """Files under prompt-library/ and *-template.md files are not indexed as records."""
    repo = _init_repo(tmp_path, "templates_excl")
    _write_clean_plan(repo, "tp0001")

    pl_dir = repo / ".aw" / "records" / "prompt-library"
    (pl_dir / "nested").mkdir(parents=True, exist_ok=True)
    (pl_dir / "reusable-prompt.md").write_text(
        "# Reusable prompt\n\nBody.\n", encoding="utf-8"
    )
    (pl_dir / "nested" / "sub-template.md").write_text(
        "# Nested\n\nBody.\n", encoding="utf-8"
    )

    res_dir = repo / ".aw" / "records" / "research"
    res_dir.mkdir(parents=True, exist_ok=True)
    (res_dir / "conformance-results-template.md").write_text(
        "---\ntitle: Conformance template\n---\n\n# Template\n",
        encoding="utf-8",
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 0, out
    assert _finding_rules(recs) == []
    assert not any(
        r.get("kind") == "item" and r.get("rule") == "meta.invalid-record" for r in recs
    )


def test_review_round_escalation_heading_not_counted_as_duplicate(
    tmp_path: Path,
) -> None:
    """A heading such as '## Round 1 escalation' is not counted as a duplicate Round 1."""
    repo = _init_repo(tmp_path, "round_escalation")
    _write_clean_plan(repo, "re0001")
    rev_p = RecordBuilder(repo).review(
        subject="re0001",
        when="2026-11-09",
        set="cmset",
        order=1,
        slug="clean-plan",
        verdict="APPROVE",
        rounds=[{"number": 1}],
    )
    rev_p.write_text(
        rev_p.read_text(encoding="utf-8")
        + "\n## Round 1 escalation\n\nEscalation notes.\n",
        encoding="utf-8",
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 0, out
    assert _finding_rules(recs) == []
    assert not any(
        r.get("kind") == "item" and r.get("rule") == "meta.review-rounds-drift"
        for r in recs
    )


def test_prompts_untracked_lane_is_excluded_from_orphan_check(
    tmp_path: Path,
) -> None:
    """Gitignored records/*/untracked/ files (e.g. prompts/untracked/) are not orphans."""
    repo = _init_repo(tmp_path, "prompts_untracked")
    _write_clean_plan(repo, "pu0001")
    untracked_dir = repo / ".aw" / "records" / "prompts" / "untracked"
    untracked_dir.mkdir(parents=True, exist_ok=True)
    (untracked_dir / "20261203-1000-01-session-handoff.md").write_text(
        "# Local handoff\n\nGitignored draft.\n", encoding="utf-8"
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 0, out
    assert _finding_rules(recs) == []
    assert not any(
        r.get("kind") == "item" and r.get("rule") == "meta.invalid-record" for r in recs
    )


def test_specs_candidates_draft_has_no_disposition_drift(tmp_path: Path) -> None:
    """Draft specs staged under specs/candidates/ do not trigger meta.disposition-drift."""
    repo = _init_repo(tmp_path, "specs_candidates")
    cand_dir = repo / ".aw" / "records" / "specs" / "candidates" / "topic-a" / "model-x"
    cand_dir.mkdir(parents=True, exist_ok=True)
    spec_rel = "specs/candidates/topic-a/model-x/20261205-candset-01-ca1001-candidate-draft.spec.md"
    (repo / ".aw" / "records" / spec_rel).write_text(
        "---\nid: ca1001\nstatus: draft\n---\n\n# Candidate Spec\n",
        encoding="utf-8",
    )
    _write_log(
        repo,
        "ca1001",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-05T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": spec_rel,
                "fields": {
                    "id": "ca1001",
                    "type": "spec",
                    "status": "draft",
                    "set": "candset",
                    "order": 1,
                },
            }
        ],
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    recs = _parse_jsonl(out)
    assert rc == 0, out
    assert _finding_rules(recs) == []


def test_headingless_single_round_review_matches_logged_round_one(
    tmp_path: Path,
) -> None:
    """A single-round review file with no `## Round N` heading matches logged [1], not [1, 2]."""
    repo_ok = _init_repo(tmp_path, "review_implicit_r1")
    _write_clean_plan(repo_ok, "ir0001")
    rev_ok = RecordBuilder(repo_ok).review(
        subject="ir0001",
        when="2026-11-22",
        set="cmset",
        order=1,
        slug="clean-plan",
        verdict="APPROVE",
        rounds=[{"number": 1}],
    )
    rev_ok.write_text(
        "---\nsubject: ir0001\nsubject_type: ipd\n---\n\n# Plan Review\n\n## Review summary\n\nAll checks passed.\n",
        encoding="utf-8",
    )
    rc_ok, out_ok, _ = _run_check_meta(repo_ok, "--agent")
    recs_ok = _parse_jsonl(out_ok)
    assert rc_ok == 0, out_ok
    assert _finding_rules(recs_ok) == []

    repo_bad = _init_repo(tmp_path, "review_implicit_mismatch")
    _write_clean_plan(repo_bad, "ir0002")
    rev_bad = RecordBuilder(repo_bad).review(
        subject="ir0002",
        when="2026-11-22",
        set="cmset",
        order=1,
        slug="clean-plan",
        verdict="APPROVE",
        rounds=[{"number": 1}, {"number": 2}],
    )
    rev_bad.write_text(
        "---\nsubject: ir0002\nsubject_type: ipd\n---\n\n# Plan Review\n\n## Review summary\n\nMissing rounds.\n",
        encoding="utf-8",
    )
    rc_bad, out_bad, _ = _run_check_meta(repo_bad, "--agent")
    recs_bad = _parse_jsonl(out_bad)
    assert rc_bad == 1, out_bad
    assert _finding_rules(recs_bad) == ["meta.review-rounds-drift"]


def test_legacy_multi_file_null_ref_review_rounds_checked_per_source_path(
    tmp_path: Path,
) -> None:
    """Two subject-named legacy review files without a subject log produce zero drift unless one has duplicate rounds."""
    repo = _init_repo(tmp_path, "legacy_multi_null_ref")
    rev_dir = repo / ".aw" / "records" / "reviews"
    rev_dir.mkdir(parents=True, exist_ok=True)

    f1 = rev_dir / "20261122-cmset-01-lr0001-first-review.review.md"
    f2 = rev_dir / "20261123-cmset-01-lr0001-second-review.review.md"
    f1.write_text(
        "# Plan Review\n\n"
        "- Subject-Id: lr0001\n"
        "- Verdict: APPROVE\n"
        "- Reviewer: reviewer-a\n"
        "- Reviewed-At: 2026-11-22\n\n"
        "## Round 1\n\nInitial review.\n\n"
        "## Round 2\n\nApproved.\n",
        encoding="utf-8",
    )
    f2.write_text(
        "# Plan Review\n\n"
        "- Subject-Id: lr0001\n"
        "- Verdict: REVISE\n"
        "- Reviewer: reviewer-b\n"
        "- Reviewed-At: 2026-11-23\n\n"
        "## Round 1\n\nFollow-up review.\n",
        encoding="utf-8",
    )

    rc_ok, out_ok, _ = _run_check_meta(repo, "--agent")
    recs_ok = _parse_jsonl(out_ok)
    assert rc_ok == 0, out_ok
    assert "meta.review-rounds-drift" not in _finding_rules(recs_ok)

    # Duplicate round heading in one of the two files must still report meta.review-rounds-drift.
    f2.write_text(
        f2.read_text(encoding="utf-8") + "\n## Round 1\n\nDuplicate heading.\n",
        encoding="utf-8",
    )
    rc_dup, out_dup, _ = _run_check_meta(repo, "--agent")
    recs_dup = _parse_jsonl(out_dup)
    assert rc_dup == 1, out_dup
    assert _finding_rules(recs_dup) == ["meta.review-rounds-drift"]


# --------------------------------------------------------------------------------------------------
# Post-finalize evidence integrity check (spec 34yef-mak44 R-08 / AC-03(b); IPD 40nex-vig96)
# --------------------------------------------------------------------------------------------------


def _build_finalized_plan_body(
    id6: str,
    *,
    status: str = "executed",
    evidence_block: str = "    ```text\n    5 passed in 0.12s\n    line two\n    ```",
    extra_exec_items: str = "",
    extra_valid_items: str = "",
    include_e01: bool = True,
    include_v01: bool = True,
) -> str:
    exec_section = ""
    if include_e01:
        exec_section += (
            "- [x] E-01 Implement feature\n"
            "  - Depends on: none\n"
            "  - Expected outcome: feature works\n"
            "  - Execution state: performed\n"
        )
    if extra_exec_items:
        exec_section += extra_exec_items

    valid_section = ""
    if include_v01:
        ev_line = (
            f"  - Observed evidence:\n{evidence_block}\n"
            if evidence_block
            else "  - Observed evidence:\n"
        )
        valid_section += (
            "- [x] V-01 validates E-01\n"
            "  - Required evidence: pytest output\n"
            f"{ev_line}"
            "  - Result: pass\n"
        )
    if extra_valid_items:
        valid_section += extra_valid_items

    return (
        artifact_meta.render_in_file_mirror(id6, "ipd", status)
        + f"\n# IPD: Finalized plan {id6}\n\n"
        "## Goal\n\nVerify post-finalize evidence integrity.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        f"{exec_section}\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        f"{valid_section}"
    )


def _finalize_items_from_body(body_text: str) -> List[Dict[str, Any]]:
    extracted = artifact_meta.extract_plan_items_from_text(body_text)
    out: List[Dict[str, Any]] = []
    for it in extracted:
        if it["item_kind"] == "execution":
            out.append(
                {
                    "item_id": it["item_id"],
                    "item_kind": "execution",
                    "execution_state": it["execution_state"] or "performed",
                }
            )
        else:
            out.append(
                {
                    "item_id": it["item_id"],
                    "item_kind": "validation",
                    "validates": it["validates"] or ["E-01"],
                    "result": it["result"] or "pass",
                    "verification": {
                        "evidence_present": bool(it["evidence_present"]),
                        "evidence_digest": it["evidence_digest"],
                        "verifier_verdict": "agrees",
                        "decided_by": "verifier",
                        "decision": "verified",
                    },
                }
            )
    return out


def _write_finalized_plan(
    repo: Path,
    id6: str,
    *,
    body_text: str | None = None,
    set_id: str = "evset",
    order: int = 1,
    reopened_status: str | None = None,
) -> Path:
    pending_rel = (
        f"plans/pending/20261229-{set_id}-{order:02d}-{id6}-finalized-plan.ipd.md"
    )
    executed_rel = (
        f"plans/executed/20261229-{set_id}-{order:02d}-{id6}-finalized-plan.ipd.md"
    )
    final_status = reopened_status or "executed"
    final_rel = pending_rel if reopened_status else executed_rel
    text = (
        body_text
        if body_text is not None
        else _build_finalized_plan_body(id6, status=final_status)
    )
    plan_path = repo / ".aw" / "records" / final_rel
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(text, encoding="utf-8")

    fin_items = _finalize_items_from_body(text)
    events: List[Dict[str, Any]] = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-12-29T10:00:00Z",
            "actor": {"tool": "test"},
            "op": "create",
            "path": pending_rel,
            "fields": {
                "id": id6,
                "type": "ipd",
                "status": "approved",
                "set": set_id,
                "order": order,
                "plan_role": "child",
                "filename_date": "2026-12-29",
            },
        },
        {
            "v": 1,
            "seq": 2,
            "append": 2,
            "at": "2026-12-29T11:00:00Z",
            "actor": {"tool": "aw ipd finalize", "model": "test-model"},
            "op": "transition",
            "from": "approved",
            "to": "executed",
            "path": executed_rel,
            "message": "finalize plan",
        },
        {
            "v": 1,
            "seq": 3,
            "append": 2,
            "at": "2026-12-29T11:00:00Z",
            "actor": {"tool": "aw ipd finalize", "model": "test-model"},
            "op": "finalize",
            "changed_paths": [
                {"path": "agent_workflows/meta_cli.py", "change": "modified"}
            ],
            "scope_result": "within",
            "out_of_scope_paths": [],
            "widened_paths": [],
            "items": fin_items,
            "turns": [],
        },
    ]
    if reopened_status is not None:
        events.append(
            {
                "v": 1,
                "seq": 4,
                "append": 4,
                "at": "2026-12-29T12:00:00Z",
                "actor": {"tool": "aw ipd set"},
                "by_human": True,
                "op": "transition",
                "from": "executed",
                "to": reopened_status,
                "path": pending_rel,
                "overrides": ["allow-terminal-reopen"],
                "message": "reopen via --allow-terminal-reopen",
            }
        )
    _write_log(repo, id6, events)
    return plan_path


def test_finalized_plan_unchanged_evidence_passes_check_meta(tmp_path: Path) -> None:
    """A finalized plan whose E-*/V-* items and Observed evidence match op: finalize exits 0."""
    repo = _init_repo(tmp_path, "fin_clean")
    _write_finalized_plan(repo, "ef0001")

    rc_agent, out_agent, _ = _run_check_meta(repo, "--agent")
    assert rc_agent == 0, out_agent
    recs = _parse_jsonl(out_agent)
    assert len(recs) == 1
    assert validate_agent_record(recs[0]) == []
    assert recs[0]["outcome"] == "clean"
    assert recs[0]["counts_by_rule"] == {}

    rc_human, out_human, _ = _run_check_meta(repo)
    assert rc_human == 0, out_human
    assert "0 metadata drift findings" in out_human


def test_finalized_evidence_edit_reports_rule_in_human_and_agent_without_rewriting(
    tmp_path: Path,
) -> None:
    """Editing Observed evidence after finalize exits 1 in human/agent/json, omits repair next_action, and never rewrites body."""
    repo = _init_repo(tmp_path, "fin_tamper_evidence")
    plan_path = _write_finalized_plan(repo, "ef0002")

    tampered = plan_path.read_text(encoding="utf-8").replace(
        "5 passed in 0.12s", "5 passed in 0.12s (edited after finalize)"
    )
    plan_path.write_text(tampered, encoding="utf-8")
    before_bytes = plan_path.read_bytes()

    rc_agent, out_agent, _ = _run_check_meta(repo, "--agent")
    assert rc_agent == 1, out_agent
    recs = _parse_jsonl(out_agent)
    for rec in recs:
        assert validate_agent_record(rec) == []
    assert _finding_rules(recs) == ["evidence-changed-after-finalize"]
    item = next(r for r in recs if r["kind"] == "item")
    assert item["location"].endswith(plan_path.name)
    assert "V-01" in item["detail"]
    assert recs[-1]["counts_by_rule"] == {"evidence-changed-after-finalize": 1}
    assert plan_path.read_bytes() == before_bytes

    rc_human, out_human, _ = _run_check_meta(repo)
    assert rc_human == 1, out_human
    assert "evidence-changed-after-finalize" in out_human
    assert "V-01" in out_human
    assert plan_path.read_bytes() == before_bytes

    rc_json, out_json, _ = _run_check_meta(repo, "--json")
    assert rc_json == 1, out_json
    payload = json.loads(out_json)
    assert payload.get("next_actions") == []

    res = meta_cli.check_meta(repo)
    assert res.exit_code == 1
    assert res.next_actions == []

    # `aw meta repair` never rewrites the plan body from the log.
    rc_rep, out_rep, _ = _run_cli(
        ["meta", "repair", "ef0002", "--apply", "--dir", str(repo)]
    )
    assert rc_rep == 0, out_rep
    assert plan_path.read_bytes() == before_bytes

    # When a repairable metadata drift is ALSO present, next_actions includes `aw meta repair <id6>`.
    _write_clean_plan(repo, "ef0099", status="executed", disposition="pending")
    res_mixed = meta_cli.check_meta(repo)
    assert res_mixed.exit_code == 1
    assert [na.command for na in res_mixed.next_actions] == ["aw meta repair <id6>"]


def test_finalized_evidence_presence_mismatch_reports_rule(tmp_path: Path) -> None:
    """Clearing or adding Observed evidence after finalize reports evidence-changed-after-finalize."""
    # Case 1: evidence_present True -> False
    repo_cleared = _init_repo(tmp_path, "fin_ev_cleared")
    p_cleared = _write_finalized_plan(repo_cleared, "ef0003")
    p_cleared.write_text(
        _build_finalized_plan_body("ef0003", evidence_block=""),
        encoding="utf-8",
    )
    rc1, out1, _ = _run_check_meta(repo_cleared, "--agent")
    assert rc1 == 1, out1
    recs1 = _parse_jsonl(out1)
    assert _finding_rules(recs1) == ["evidence-changed-after-finalize"]
    assert "evidence_present" in recs1[0]["detail"]

    # Case 2: evidence_present False -> True
    repo_added = _init_repo(tmp_path, "fin_ev_added")
    p_added = _write_finalized_plan(
        repo_added,
        "ef0004",
        body_text=_build_finalized_plan_body("ef0004", evidence_block=""),
    )
    rc_clean, out_clean, _ = _run_check_meta(repo_added, "--agent")
    assert rc_clean == 0, out_clean

    p_added.write_text(
        _build_finalized_plan_body(
            "ef0004", evidence_block="    ```text\n    fabricated output\n    ```"
        ),
        encoding="utf-8",
    )
    rc2, out2, _ = _run_check_meta(repo_added, "--agent")
    assert rc2 == 1, out2
    recs2 = _parse_jsonl(out2)
    assert _finding_rules(recs2) == ["evidence-changed-after-finalize"]
    assert "evidence_present" in recs2[0]["detail"]


def test_finalized_item_added_deleted_or_duplicated_reports_rule(
    tmp_path: Path,
) -> None:
    """Adding, deleting, or duplicating an E-* or V-* item after finalize emits evidence-changed-after-finalize."""
    # (a) Added E-02 and V-02 after finalize
    repo_add = _init_repo(tmp_path, "fin_add_item")
    p_add = _write_finalized_plan(repo_add, "ef0005")
    p_add.write_text(
        _build_finalized_plan_body(
            "ef0005",
            extra_exec_items=(
                "- [x] E-02 Added step\n"
                "  - Depends on: E-01\n"
                "  - Expected outcome: added\n"
                "  - Execution state: performed\n"
            ),
            extra_valid_items=(
                "- [x] V-02 validates E-02\n"
                "  - Required evidence: extra\n"
                "  - Observed evidence: extra pass\n"
                "  - Result: pass\n"
            ),
        ),
        encoding="utf-8",
    )
    rc_add, out_add, _ = _run_check_meta(repo_add, "--agent")
    assert rc_add == 1, out_add
    recs_add = _parse_jsonl(out_add)
    assert _finding_rules(recs_add) == [
        "evidence-changed-after-finalize",
        "evidence-changed-after-finalize",
    ]
    details_add = " ".join(r["detail"] for r in recs_add if r["kind"] == "item")
    assert "E-02" in details_add and "V-02" in details_add

    # (b) Deleted E-01 after finalize
    repo_del_e = _init_repo(tmp_path, "fin_del_e")
    p_del_e = _write_finalized_plan(repo_del_e, "ef0006")
    p_del_e.write_text(
        _build_finalized_plan_body("ef0006", include_e01=False),
        encoding="utf-8",
    )
    rc_de, out_de, _ = _run_check_meta(repo_del_e, "--agent")
    assert rc_de == 1, out_de
    recs_de = _parse_jsonl(out_de)
    assert _finding_rules(recs_de) == ["evidence-changed-after-finalize"]
    assert "deleted item E-01" in recs_de[0]["detail"]

    # (c) Deleted V-01 after finalize
    repo_del_v = _init_repo(tmp_path, "fin_del_v")
    p_del_v = _write_finalized_plan(repo_del_v, "ef0007")
    p_del_v.write_text(
        _build_finalized_plan_body("ef0007", include_v01=False),
        encoding="utf-8",
    )
    rc_dv, out_dv, _ = _run_check_meta(repo_del_v, "--agent")
    assert rc_dv == 1, out_dv
    recs_dv = _parse_jsonl(out_dv)
    assert _finding_rules(recs_dv) == ["evidence-changed-after-finalize"]
    assert "deleted item V-01" in recs_dv[0]["detail"]

    # (d) Duplicated E-01 and duplicated V-01 after finalize
    repo_dup = _init_repo(tmp_path, "fin_dup_item")
    p_dup = _write_finalized_plan(repo_dup, "ef0008")
    p_dup.write_text(
        _build_finalized_plan_body(
            "ef0008",
            extra_exec_items=(
                "- [x] E-01 Duplicate step\n"
                "  - Depends on: none\n"
                "  - Expected outcome: dup\n"
                "  - Execution state: performed\n"
            ),
            extra_valid_items=(
                "- [x] V-01 validates E-01\n"
                "  - Required evidence: pytest output\n"
                "  - Observed evidence:\n"
                "    ```text\n"
                "    5 passed in 0.12s\n"
                "    line two\n"
                "    ```\n"
                "  - Result: pass\n"
            ),
        ),
        encoding="utf-8",
    )
    rc_dup, out_dup, _ = _run_check_meta(repo_dup, "--agent")
    assert rc_dup == 1, out_dup
    recs_dup = _parse_jsonl(out_dup)
    assert _finding_rules(recs_dup) == [
        "evidence-changed-after-finalize",
        "evidence-changed-after-finalize",
    ]
    details_dup = " ".join(r["detail"] for r in recs_dup if r["kind"] == "item")
    assert "duplicate item E-01" in details_dup and "duplicate item V-01" in details_dup


def test_finalized_crlf_and_trailing_whitespace_no_false_positive(
    tmp_path: Path,
) -> None:
    """CRLF line endings and trailing horizontal whitespace normalize cleanly with zero findings."""
    repo = _init_repo(tmp_path, "fin_crlf_ws")
    plan_path = _write_finalized_plan(repo, "ef0009")

    orig = plan_path.read_text(encoding="utf-8")
    normalized_variant = (
        orig.replace("5 passed in 0.12s", "5 passed in 0.12s   \t ")
        .replace("line two", "line two  ")
        .replace("\n", "\r\n")
    )
    plan_path.write_bytes(normalized_variant.encode("utf-8"))

    rc, out, _ = _run_check_meta(repo, "--agent")
    assert rc == 0, out
    recs = _parse_jsonl(out)
    assert _finding_rules(recs) == []
    assert recs[-1]["outcome"] == "clean"


def test_historical_rollup_and_reopened_plans_excluded_from_evidence_check(
    tmp_path: Path,
) -> None:
    """Pre-34yef-mak44 finalized plans, rollup-retired orchestrators, and reopened plans produce zero false positives."""
    repo = _init_repo(tmp_path, "fin_exclusions")

    # 1. Pre-34yef-mak44 finalized plan (transition -> executed + op: set scope_result, no op: finalize)
    hist_rel = "plans/executed/20261205-hset-01-ef0010-historical-plan.ipd.md"
    hist_p = repo / ".aw" / "records" / hist_rel
    hist_p.parent.mkdir(parents=True, exist_ok=True)
    hist_p.write_text(
        _build_finalized_plan_body(
            "ef0010",
            evidence_block="    ```text\n    edited freely on historical plan\n    ```",
        ),
        encoding="utf-8",
    )
    _write_log(
        repo,
        "ef0010",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-05T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": "plans/pending/20261205-hset-01-ef0010-historical-plan.ipd.md",
                "fields": {
                    "id": "ef0010",
                    "type": "ipd",
                    "status": "approved",
                    "set": "hset",
                    "order": 1,
                    "plan_role": "child",
                    "filename_date": "2026-12-05",
                },
            },
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-05T11:00:00Z",
                "actor": {"tool": "aw ipd finalize", "model": "test-model"},
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": hist_rel,
                "message": "historical finalize before 34yef-mak44",
            },
            {
                "v": 1,
                "seq": 3,
                "append": 2,
                "at": "2026-12-05T11:00:00Z",
                "actor": {"tool": "aw ipd finalize", "model": "test-model"},
                "op": "set",
                "fields": {
                    "scope_result": "within",
                    "out_of_scope_paths": [],
                    "widened_paths": [],
                },
            },
        ],
    )

    # 2. Rollup-retired orchestrator (transition -> executed with path, no op: finalize; plan_items source='body')
    orch_rel = "plans/executed/20261229-hset-00-ef0011-rollup-orch.ipd.md"
    orch_p = repo / ".aw" / "records" / orch_rel
    orch_p.parent.mkdir(parents=True, exist_ok=True)
    orch_p.write_text(
        _build_finalized_plan_body("ef0011"),
        encoding="utf-8",
    )
    _write_log(
        repo,
        "ef0011",
        [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-29T10:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": "plans/pending/20261229-hset-00-ef0011-rollup-orch.ipd.md",
                "fields": {
                    "id": "ef0011",
                    "type": "ipd",
                    "status": "approved",
                    "set": "hset",
                    "order": 0,
                    "plan_role": "orchestrator",
                    "filename_date": "2026-12-29",
                },
            },
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-29T11:00:00Z",
                "actor": {"tool": "aw ipd execute-set", "model": "test-model"},
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": orch_rel,
                "message": "rollup retire orchestrator",
            },
        ],
    )

    # 3. Reopened plan (--allow-terminal-reopen: has source='finalize' rows in cache, status != 'executed')
    reopened_p = _write_finalized_plan(
        repo,
        "ef0012",
        order=2,
        reopened_status="to-review",
    )
    reopened_p.write_text(
        reopened_p.read_text(encoding="utf-8").replace(
            "5 passed in 0.12s", "edited while reopened for rework"
        ),
        encoding="utf-8",
    )

    rc, out, _ = _run_check_meta(repo, "--agent")
    assert rc == 0, out
    recs = _parse_jsonl(out)
    assert _finding_rules(recs) == []
    assert recs[-1]["outcome"] == "clean"
    assert recs[-1]["checked"] == 3

    # Confirm cache contents: historical & rollup plans have source='body'; reopened still has source='finalize'.
    ctx = meta_cli.meta_context(repo)
    conn = artifact_meta.open_cache(ctx.records_root, ctx.state_root)
    try:
        sources = {
            row[0]: row[1]
            for row in conn.execute(
                "SELECT DISTINCT id6, source FROM plan_items"
            ).fetchall()
        }
    finally:
        conn.close()
    assert sources["ef0010"] == "body"
    assert sources["ef0011"] == "body"
    assert sources["ef0012"] == "finalize"


def test_finalized_item_kind_mismatch_reports_rule() -> None:
    """An item_kind disagreement between finalized plan_items and body emits a discrepancy detail."""
    body = _build_finalized_plan_body("ef0013")
    finalized_rows = [
        {
            "item_id": "E-01",
            "item_kind": "validation",
            "evidence_present": 1,
            "evidence_digest": "0" * 64,
        },
        {
            "item_id": "V-01",
            "item_kind": "execution",
            "evidence_present": None,
            "evidence_digest": None,
        },
    ]
    details = meta_cli._check_finalized_evidence_integrity(body, finalized_rows)
    assert len(details) == 2
    assert any("E-01" in d and "item_kind" in d for d in details)
    assert any("V-01" in d and "item_kind" in d for d in details)
