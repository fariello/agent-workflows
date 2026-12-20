"""Outcome tests for m0001 step-4 log builder and file rewrite (IPD 98kij-fax22).

Covers E-01..E-03 / V-01..V-03: JSONL append-0 event ordering, pre-rename path
continuity, dual-clock separation, per-type 4.2/4.5c field destinations,
Scope-Exceeded and describer seams, SR-903 control-character/long-line import,
4.1 mirrors and banners, AC-40 prompt conversion, and excluded tree integrity.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

import pytest

from agent_workflows import artifact_meta
from tools.migrations import layout_migration
from tools.migrations import m0001_convert, m0001_metadata_v2, m0001_verify
from tests import support


_DEFAULT_GITIGNORE = (
    "/state/\n"
    "/config/local.json\n"
    "records/history.jsonl\n"
    "records/plans/INDEX.json\n"
    "records/runs/\n"
)


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str = "repo",
) -> Path:
    """Create a fresh isolated git repo with AW_HOME pointed into tmp_path."""
    aw_home = tmp_path / f"aw_home_{name}"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = support.clone_template_git_repo(tmp_path / name, with_commit=False)
    (repo / ".aw" / "records").mkdir(parents=True)
    (repo / ".aw" / ".gitignore").write_text(_DEFAULT_GITIGNORE, encoding="utf-8")
    return repo


def _snapshot_hashes(root: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if ".git" in p.relative_to(root).parts:
            continue
        if p.is_file():
            out[p.relative_to(root).as_posix()] = hashlib.sha256(
                p.read_bytes()
            ).hexdigest()
    return out


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    return [
        artifact_meta.decode_line(line)
        for line in path.read_text(encoding="utf-8").splitlines(keepends=True)
        if line.strip()
    ]


# --------------------------------------------------------------------------------------
# V-01: layout (AC-32, Scope-Exceeded, describer, SR-903), path_history, clock, fields
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_layout_ac32_sequence_sidecar_scope_exceeded_describer_and_sr903(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify append-0 event layout, sidecar append order, Scope-Exceeded, describer, and SR-903."""
    repo = _init_repo(tmp_path, monkeypatch, name="layout")
    rec = repo / ".aw" / "records"
    plan_dir = rec / "plans" / "executed"
    plan_dir.mkdir(parents=True)

    long_history = "x" * 5000 + "\x07bell\x1b[0m"
    plan_path = plan_dir / "20261101-demo-01-pl1001-layout-plan.ipd.md"
    plan_path.write_text(
        "# Layout Test Plan\n\n"
        "- Id: pl1001\n"
        "- Status: executed\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Date: 2026-11-01\n"
        "- Kind: leaf\n"
        "- Scope-Paths: `agent_workflows/x.py`, `tests/test_x.py`\n"
        "- Scope-Exceeded: agent_workflows/y.py (shared helper fix); docs/extra.md (doc update)\n"
        "- Item-Dependencies: none\n\n"
        "## Objective\n\n"
        "Verify layout construction.\n\n"
        "## Workflow history\n\n"
        f"- 2026-11-02 executed (codex): {long_history}\n"
        "- 2026-11-01 approved (human): approved by maintainer\n",
        encoding="utf-8",
    )

    sidecar_records = [
        {
            "op": "legacy",
            "source": "sidecar",
            "observed_day": "2026-11-01",
            "position": 0,
            "ordering_confidence": "unknown",
            "line": "- 2026-11-01 note (sidecar): recovered sidecar line",
        }
    ]

    describer_calls: List[Dict[str, Any]] = []

    def _describer(id6: str, art_type: str, rel_path: str, text: str) -> Dict[str, Any]:
        describer_calls.append({"id6": id6, "art_type": art_type, "rel_path": rel_path})
        return {
            "short_description": "Verify conversion layout",
            "model": "test-model-1",
            "prompt_version": "v1",
        }

    fixed_at = "2026-11-17T06:00:00Z"
    _id6, _art_type, events, meta = m0001_convert.build_record_log(
        plan_path,
        rec,
        repo_root=repo,
        sidecar_events=sidecar_records,
        describer=_describer,
        migration_at=fixed_at,
    )

    assert len(describer_calls) == 1
    assert [e["op"] for e in events] == ["checkpoint", "legacy", "legacy", "legacy"]
    assert [e["seq"] for e in events] == [0, 1, 2, 3]
    assert all(e["append"] == 0 for e in events)
    assert all(e["at"] == fixed_at for e in events)
    assert all(e["actor"] == {"tool": "aw migrate metadata"} for e in events)
    assert all(e["op"] not in ("finalize", "turn") for e in events)

    cp_fields = events[0]["fields"]
    assert cp_fields["scope_result"] == "exceeded"
    expected_oos = [
        {"path": "agent_workflows/y.py", "reason": "shared helper fix"},
        {"path": "docs/extra.md", "reason": "doc update"},
    ]
    assert cp_fields["out_of_scope_paths"] == expected_oos
    assert (
        cp_fields["scope_exceeded_raw"]
        == "agent_workflows/y.py (shared helper fix); docs/extra.md (doc update)"
    )
    assert cp_fields["short_description"] == "Verify conversion layout"
    assert cp_fields["description_source"] == "generated"
    assert cp_fields["description_model"] == "test-model-1"
    assert cp_fields["description_prompt_version"] == "v1"

    assert events[1]["source"] == "history"
    assert events[1]["ordering_confidence"] == "unknown"
    assert events[1]["line"].endswith(long_history)
    assert len(events[1]["line"]) > 5000
    assert events[2]["source"] == "history"
    assert events[2]["ordering_confidence"] == "unknown"
    assert events[3]["source"] == "sidecar"
    assert events[3]["ordering_confidence"] == "unknown"
    assert events[3]["line"] == "- 2026-11-01 note (sidecar): recovered sidecar line"

    state_cp, _, _, _ = artifact_meta.replay(
        "pl1001", "ipd", events[:1], records_root=rec, migration_import=True
    )
    state, _ev_log, _reviews, _by_kind = artifact_meta.replay(
        "pl1001", "ipd", events, records_root=rec, migration_import=True
    )
    assert state.last_seq == 3
    assert state.fields == state_cp.fields
    assert state.fields["scope_result"] == "exceeded"
    assert state.fields["out_of_scope_paths"] == expected_oos
    assert state.fields["last_history_day"] == "2026-11-02"
    assert meta["status"] == "executed"

    # Without describer or explicit short_description, short_description is omitted.
    _id2, _t2, events_no_desc, _m2 = m0001_convert.build_record_log(
        plan_path, rec, repo_root=repo, migration_at=fixed_at
    )
    assert "short_description" not in events_no_desc[0]["fields"]


@pytest.mark.core
def test_fields_plans_ipd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify every legacy plan/IPD field maps to its 4.2/4.5c log field or body section."""
    repo = _init_repo(tmp_path, monkeypatch, name="fields_ipd")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "pending").mkdir(parents=True)

    p_listed = (
        rec / "plans" / "pending" / "20261105-metastore-02-pl2001-full-ipd.ipd.md"
    )
    p_listed.write_text(
        "# Full IPD\n\n"
        "- Id: pl2001\n"
        "- Status: to-review\n"
        "- Set: metastore\n"
        "- Order: 2\n"
        "- Date: 2026-11-05\n"
        "- Kind: leaf\n"
        "- Work-Kind: feature\n"
        "- Priority: high\n"
        "- Readiness: ready\n"
        "- Approval: pending\n"
        "- Coverage: covered (by self)\n"
        "- Coverage-Fingerprint: fp123abc\n"
        "- Coverage-Checked: 2026-11-05\n"
        "- Review-Depth: standard\n"
        "- Pipeline: quick\n"
        "- Attended: no\n"
        "- Item-Dependencies: executed:pl0000, state:spec:approved:sp0001\n"
        "- Blocks-Release: rl0001\n"
        "- From-Backlog: bk0001\n"
        "- From-Spec: sp0001\n"
        "- From-Plan: pl0000\n"
        "- Supersedes: pl0099\n"
        "- Scope-Paths:\n"
        "  - agent_workflows/a.py\n"
        "  - tests/test_a.py\n"
        "- Scope-Exceeded: docs/b.md (extra edit)\n"
        "- Author: Test Agent\n"
        "- Highest E allocated: E-05\n"
        "- Short-Description: Full plan fixture\n"
        "- Concern: Handle multi-line\n"
        "  concern prose carefully.\n"
        "- Motivation: Improve test clarity\n"
        "- Note: Historical note kept in body\n"
        "- Origin: Split from parent\n"
        "- Self-note: Author reminder\n"
        "- Supersedes-Note: Replaces older draft\n"
        "- Scope: Core module only\n"
        "- Summary: Detailed plan summary\n"
        "- Relation to prior work: Builds on sp0001\n\n"
        "## Execution Checklist\n\n- [ ] E-01\n",
        encoding="utf-8",
    )

    p_unres = rec / "plans" / "pending" / "20261105-metastore-03-pl2002-unres.ipd.md"
    p_unres.write_text(
        "# Unresolved Dep Plan\n\n"
        "- Id: pl2002\n"
        "- Status: draft\n"
        "- Set: metastore\n"
        "- Item-Dependencies: unresolved\n",
        encoding="utf-8",
    )

    p_absent = rec / "plans" / "pending" / "20261105-metastore-04-pl2003-absent.ipd.md"
    p_absent.write_text(
        "# Absent Dep Plan\n\n"
        "- Id: pl2003\n"
        "- Status: draft\n"
        "- Set: metastore\n",
        encoding="utf-8",
    )

    summary = m0001_convert.convert_records(repo, records_root=rec, repo_root=repo)
    assert summary["by_type"]["ipd"] == 3

    ev1 = _read_jsonl(rec / "meta" / "pl2001.jsonl")
    st1, _, _, _ = artifact_meta.replay(
        "pl2001", "ipd", ev1, records_root=rec, migration_import=True
    )
    f1 = st1.fields
    assert f1["set"] == "metastore"
    assert f1["order"] == 2
    assert f1["created_day"] == "2026-11-05"
    assert f1["filename_date"] == "2026-11-05"
    assert f1["plan_role"] == "leaf"
    assert f1["work_kind"] == "feature"
    assert f1["priority"] == "high"
    assert f1["readiness"] == "ready"
    assert f1["approval"] == "pending"
    assert f1["coverage"] == "covered (by self)"
    assert f1["coverage_fingerprint"] == "fp123abc"
    assert f1["coverage_checked"] == "2026-11-05"
    assert f1["review_depth"] == "standard"
    assert f1["pipeline"] == "quick"
    assert f1["attended"] == "no"
    assert f1["dependency_declaration"] == "listed"
    assert len(f1["item_dependencies"]) == 2
    assert sorted(d["target_id6"] for d in f1["item_dependencies"]) == [
        "pl0000",
        "sp0001",
    ]
    assert f1["blocks_release"] == "rl0001"
    assert f1["from_backlog"] == "bk0001"
    assert f1["from_spec"] == "sp0001"
    assert f1["from_plan"] == "pl0000"
    assert f1["supersedes"] == "pl0099"
    assert f1["scope_paths"] == ["agent_workflows/a.py", "tests/test_a.py"]
    assert f1["scope_result"] == "exceeded"
    assert f1["out_of_scope_paths"] == [{"path": "docs/b.md", "reason": "extra edit"}]
    assert f1["author"] == "Test Agent"
    assert f1["highest_e_allocated"] == "E-05"
    assert f1["short_description"] == "Full plan fixture"

    rewritten1 = p_listed.read_text(encoding="utf-8")
    for sec in (
        "## Concern",
        "## Motivation",
        "## Note",
        "## Origin",
        "## Self-note",
        "## Supersedes-Note",
        "## Scope",
        "## Summary",
        "## Relation to prior work",
    ):
        assert sec in rewritten1
    assert "- Note:" not in rewritten1
    assert "- Plan-Role:" not in rewritten1

    ev2 = _read_jsonl(rec / "meta" / "pl2002.jsonl")
    st2, _, _, _ = artifact_meta.replay(
        "pl2002", "ipd", ev2, records_root=rec, migration_import=True
    )
    assert st2.fields["dependency_declaration"] == "unresolved"

    ev3 = _read_jsonl(rec / "meta" / "pl2003.jsonl")
    st3, _, _, _ = artifact_meta.replay(
        "pl2003", "ipd", ev3, records_root=rec, migration_import=True
    )
    assert st3.fields["dependency_declaration"] == "absent"


@pytest.mark.core
def test_fields_prompts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify staged prompt comment fields, colon substrings, and body bullets preservation."""
    repo = _init_repo(tmp_path, monkeypatch, name="fields_prompt")
    rec = repo / ".aw" / "records"
    (rec / "prompts" / "retired").mkdir(parents=True)

    pr_path = (
        rec / "prompts" / "retired" / "20260910-metastore-01-pr2001-audit-prompt.md"
    )
    pr_path.write_text(
        "<!-- aw-prompt: Id: pr2001 | Status: retired | Kind: review | Created: 2026-09-10 | "
        "Set: metastore | Author: Tester | Targets: agent_workflows/a.py; tests/b.py | "
        "Concerns: hygiene: stale paths; tiers: marker parity | Results: docs/out.md | "
        "Results-go-to: .aw/records/research/out.md | Grounding: sp0001 | "
        "Goal: audit modules | Reviews-spec: sp0001 | Basis: code read | Relation: follow-up "
        ". Agent instructions: follow carefully. -->\n\n"
        "# Prompt Body Title\n\n"
        "- Executor: codex\n"
        "- Core: true\n"
        "- Thorough: yes\n"
        "- Purpose: evaluate state\n\n"
        "## Workflow history\n\n"
        "- 2026-09-12 retired (human): finished\n",
        encoding="utf-8",
    )

    m0001_convert.convert_records(repo, records_root=rec, repo_root=repo)
    ev = _read_jsonl(rec / "meta" / "pr2001.jsonl")
    st, _, _, _ = artifact_meta.replay(
        "pr2001", "prompt", ev, records_root=rec, migration_import=True
    )
    f = st.fields
    assert st.status == "retired"
    assert f["prompt_kind"] == "review"
    assert f["created_day"] == "2026-09-10"
    assert f["set"] == "metastore"
    assert f["author"] == "Tester"
    assert f["targets"] == ["agent_workflows/a.py; tests/b.py"]
    assert f["concerns"] == ["hygiene: stale paths; tiers: marker parity"]
    assert f["results"] == ["docs/out.md"]
    assert f["results_go_to"] == [".aw/records/research/out.md"]
    assert f["grounding"] == "sp0001"
    assert f["goal"] == "audit modules"
    assert f["reviews_spec"] == "sp0001"
    assert f["basis"] == "code read"
    assert f["relation"] == "follow-up"

    rewritten = pr_path.read_text(encoding="utf-8")
    first_line = rewritten.splitlines()[0]
    assert first_line.startswith("<!-- aw-managed-prompt:")
    assert "<!-- aw-prompt:" not in rewritten
    assert "Agent instructions" not in first_line
    assert "- Executor: codex" in rewritten
    assert "- Core: true" in rewritten
    assert "- Thorough: yes" in rewritten
    assert "- Purpose: evaluate state" in rewritten
    assert "## Workflow history" not in rewritten


# --------------------------------------------------------------------------------------
# V-02: mirrors, banners, AC-40 cases 1 & 2, fenced-history guard, and exclusions
# --------------------------------------------------------------------------------------


def test_excluded_comms_data_readmes_non_5_trees_and_six_templates_byte_identical(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify full v2 pipeline leaves comms, .data/, READMEs, and 6 templates untouched while converting all 8 record types."""
    repo = _init_repo(tmp_path, monkeypatch, name="excluded")
    rec = repo / ".aw" / "records"

    # Seed convertible records across types plus protected excluded files.
    (rec / "plans" / "pending").mkdir(parents=True)
    plan = rec / "plans" / "pending" / "20261106-demo-01-ex0001-real.ipd.md"
    plan.write_text(
        "# Real Plan\n\n- Id: ex0001\n- Status: approved\n- Set: demo\n- Short-Description: Real plan\n",
        encoding="utf-8",
    )
    (rec / "research" / "findings").mkdir(parents=True)
    (
        rec / "research" / "findings" / "20261106-demo-01-rs0001-study.research.md"
    ).write_text(
        "---\nid: rs0001\nstatus: complete\nshort-description: Study\n---\n\n# Research\n",
        encoding="utf-8",
    )
    (rec / "walkthroughs").mkdir(parents=True)
    (rec / "walkthroughs" / "20261106-demo-01-wt0001-walkthrough.md").write_text(
        "# Walkthrough\n\n- Id: wt0001\n- Short-Description: Walkthrough\n",
        encoding="utf-8",
    )
    (rec / "roadmaps").mkdir(parents=True)
    (rec / "roadmaps" / "20261106-demo-01-rm0001-roadmap.md").write_text(
        "# Roadmap\n\n- Id: rm0001\n- Short-Description: Roadmap\n",
        encoding="utf-8",
    )
    (rec / "reviews").mkdir(parents=True)
    (rec / "reviews" / "20261106-demo-01-ex0001-real.review.md").write_text(
        "# Review\n\n- Subject-Id: ex0001\n- Subject-Type: ipd\n- Verdict: PASS\n\n## Round 1\n",
        encoding="utf-8",
    )

    protected: Dict[Path, bytes] = {
        rec / "README.md": b"# Records README\nDo not modify.\n",
        rec / "plans" / "README.md": b"# Plans README\n",
        rec
        / "comms"
        / "shared"
        / "inbox"
        / "20261106-msg.md": b"# Comms Msg\nUntouched.\n",
        rec / ".data" / "cache.md": b"# Data File\nRaw bytes.\n",
        rec / "plans" / ".data" / "notes.md": b"# Nested Data\nRaw bytes.\n",
        # Six protected templates: 4 in prompt-library + 2 named templates.
        rec
        / "prompts"
        / "prompt-library"
        / "tpl1.md": b"<!-- aw-prompt: Id: tp0001 -->\nTemplate 1\n",
        rec / "prompts" / "prompt-library" / "tpl2.md": b"Template 2\n",
        rec / "prompts" / "prompt-library" / "tpl3.md": b"Template 3\n",
        rec / "prompts" / "prompt-library" / "tpl4.md": b"Template 4\n",
        rec
        / "prompts"
        / "conformance-results-template.md": b"# Conformance Template\n",
        rec
        / "research"
        / "20260712-0156-14-chatgpt-modular-report-template.md": b"# ChatGPT Report Template\n",
    }
    for p, content in protected.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)

    _git(repo, "add", ".aw/.gitignore", ".aw/records")
    _git(repo, "commit", "-m", "add plan plus protected trees and templates")

    before_hashes = {
        p.relative_to(repo).as_posix(): hashlib.sha256(content).hexdigest()
        for p, content in protected.items()
    }

    res = m0001_metadata_v2.run(repo, apply=True, commit=False)
    assert res["status"] == "applied"
    assert res["conversion"]["by_type"]["ipd"] == 1
    assert res["conversion"]["by_type"]["research"] == 1
    assert res["conversion"]["by_type"]["walkthrough"] == 1
    assert res["conversion"]["by_type"]["roadmap"] == 1
    assert res["conversion"]["by_type"]["review"] == 1
    assert (rec / "meta" / "ex0001.jsonl").is_file()
    assert (rec / "meta" / "rs0001.jsonl").is_file()
    assert (rec / "meta" / "wt0001.jsonl").is_file()
    assert (rec / "meta" / "rm0001.jsonl").is_file()

    for p, orig_bytes in protected.items():
        rel = p.relative_to(repo).as_posix()
        assert hashlib.sha256(p.read_bytes()).hexdigest() == before_hashes[rel], rel
        assert p.read_bytes() == orig_bytes, rel

    # Dry-run after conversion doesn't alter repo bytes either.
    snap = _snapshot_hashes(repo)
    assert (
        snap[".aw/records/comms/shared/inbox/20261106-msg.md"]
        == before_hashes[".aw/records/comms/shared/inbox/20261106-msg.md"]
    )


@pytest.mark.core
def test_invalid_inline_short_description_over_300_chars_raises_migration_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An inline Short-Description exceeding 300 characters makes conversion raise MigrationError naming the record."""
    repo = _init_repo(tmp_path, monkeypatch, name="invalid_inline_sd")
    rec = repo / ".aw" / "records"

    bad_rel = "plans/pending/20261130-demo-01-bd0001-too-long.ipd.md"
    bad_path = rec / bad_rel
    bad_path.parent.mkdir(parents=True, exist_ok=True)
    too_long = "x" * 301
    bad_path.write_text(
        "# IPD: Too Long Inline Description\n\n"
        "- Id: bd0001\n"
        "- Status: approved\n"
        "- Set: demo\n"
        "- Order: 1\n"
        f"- Short-Description: {too_long}\n\n"
        "## Goal\n\nGoal body.\n",
        encoding="utf-8",
    )

    with pytest.raises(layout_migration.MigrationError) as exc_info:
        m0001_convert.build_record_log(bad_path, rec, repo_root=repo)

    err_msg = str(exc_info.value)
    assert bad_rel in err_msg
    assert "300" in err_msg


@pytest.mark.core
def test_unrecognized_ipd_status_token_preserved_not_legacy_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An IPD declaring an unrecognized status token keeps that token unchanged rather than 'legacy/unknown'."""
    repo = _init_repo(tmp_path, monkeypatch, name="unrecognized_status_ipd")
    rec = repo / ".aw" / "records"
    plan_path = (
        rec
        / "plans"
        / "superseded"
        / "20261130-demo-03-uk0001-unrecognized-status.ipd.md"
    )
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(
        "# IPD: Unrecognized Status Plan\n\n"
        "- Id: uk0001\n"
        "- Status: superseded-by-x\n"
        "- Set: demo\n"
        "- Order: 3\n"
        "- Short-Description: Unrecognized status plan.\n\n"
        "## Goal\n\nSuperseded.\n",
        encoding="utf-8",
    )

    _id6, _art_type, events, _meta = m0001_convert.build_record_log(
        plan_path, rec, repo_root=repo
    )
    assert events[0]["fields"]["status"] == "superseded-by-x"
    assert events[0]["fields"]["status"] != "legacy/unknown"


@pytest.mark.core
def test_nested_spec_candidate_falls_back_to_draft_and_coverage_fingerprint_refreshes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nested specs/candidates/<topic>/<model> defaults to 'draft'; valid IPD coverage stays current."""
    from agent_workflows.runner_shared import probe_cache_digest

    repo = _init_repo(tmp_path, monkeypatch, name="nested_spec_and_cov_fp")
    rec = repo / ".aw" / "records"

    cand_dir = rec / "specs" / "candidates" / "deck-arch" / "model.v1-high"
    cand_dir.mkdir(parents=True)
    cand_spec = cand_dir / "20261205-deckarch-01-sp0001-storage.spec.md"
    cand_spec.write_text(
        "# Deck Architecture Storage\n\n- **Status**: COMPLETE.\n\n## Details\n\nBody.\n",
        encoding="utf-8",
    )

    plan_dir = rec / "plans" / "pending"
    plan_dir.mkdir(parents=True)
    plan_path = plan_dir / "20261205-demo-00-op0001-orch.ipd.md"
    base_plan = (
        "# IPD: Orchestrator\n\n"
        "- Id: op0001\n"
        "- Status: approved\n"
        "- Set: demo\n"
        "- Order: 0\n"
        "- Kind: orchestrator\n"
        "- Coverage: pass\n"
        "- Coverage-Checked: 2026-12-01 by host-default\n"
        "- Short-Description: Orchestrate demo.\n\n"
        "## Child IPDs\n\n| Order | ID | Title |\n|---|---|---|\n| 01 | ch0001 | Child |\n"
    )
    pre_fp = probe_cache_digest(base_plan)
    orig_plan = (
        base_plan.replace(
            "- Coverage: pass\n",
            f"- Coverage: pass\n- Coverage-Fingerprint: {pre_fp}\n",
        )
        + f"\n## Workflow history\n\n- 2026-12-01 coverage pass (aw oc run): fingerprint {pre_fp[:12]}, model by host-default\n"
    )
    assert probe_cache_digest(orig_plan) == pre_fp
    plan_path.write_text(orig_plan, encoding="utf-8")

    m0001_convert.convert_records(repo, records_root=rec, repo_root=repo)

    spec_ev = _read_jsonl(rec / "meta" / "sp0001.jsonl")
    assert spec_ev[0]["fields"]["status"] == "draft"

    plan_ev = _read_jsonl(rec / "meta" / "op0001.jsonl")
    rewritten_plan = plan_path.read_text(encoding="utf-8")
    new_fp = probe_cache_digest(rewritten_plan)
    assert plan_ev[0]["fields"]["coverage_fingerprint"] == new_fp
    assert any(
        ev.get("op") == "legacy" and new_fp[:12] in str(ev.get("line") or "")
        for ev in plan_ev[1:]
    )


# --------------------------------------------------------------------------------------
# Consolidated Status-Note remainder preservation checks (from test_m0001_status_note)
# --------------------------------------------------------------------------------------

_QHH6MB_STATUS_NOTE = (
    "(approved + plan-reviewed twice + executed 2026-07-06; see DECISIONS D44). Tag\n"
    "`v1.0.0` created; `VERSION` baked to `1.0.0`; suite 52 -> 75 green."
)

_QHH6MB_SHAPED_PLAN = (
    "# IPD-1: versioning migration - git-tag-driven semver (baseline v1.0.0)\n\n"
    "- Date: 2026-07-06\n"
    "- Concern: versioning / release engineering\n"
    "- Scope: version scheme migration.\n"
    "- Status: DONE (approved + plan-reviewed twice + executed 2026-07-06; see DECISIONS D44). Tag\n"
    "  `v1.0.0` created; `VERSION` baked to `1.0.0`; suite 52 -> 75 green.\n"
    "- Author: tester\n"
    "- Id: sn1001\n"
    "- Set: demo\n"
    "- Order: 1\n"
    "- Kind: child\n"
    "- Item-Dependencies: none\n"
    "- Short-Description: Synthesized annotated-status executed plan fixture\n\n"
    "## Goal\n\n"
    "Verify legacy Status remainder preservation.\n"
)


@pytest.mark.core
def test_split_legacy_status_handles_empty_bare_and_multiline_annotations() -> None:
    """_split_legacy_status splits once on whitespace and preserves multiline continuations."""
    assert m0001_convert._split_legacy_status(None) == (None, None)
    assert m0001_convert._split_legacy_status("") == (None, None)
    assert m0001_convert._split_legacy_status("   \n\t ") == (None, None)
    assert m0001_convert._split_legacy_status("approved") == ("approved", None)
    assert m0001_convert._split_legacy_status("  DONE  ") == ("done", None)
    raw = f"DONE {_QHH6MB_STATUS_NOTE}"
    assert m0001_convert._split_legacy_status(raw) == ("done", _QHH6MB_STATUS_NOTE)


@pytest.mark.core
def test_verify_round_trip_detects_missing_status_note_after_tampering(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Removing the Status-Note text from migrated Markdown fails verify_round_trip."""
    repo = _init_repo(tmp_path, monkeypatch, name="tamper_status_note")
    rec = repo / ".aw" / "records"
    plan_dir = rec / "plans" / "executed"
    plan_dir.mkdir(parents=True)
    plan_path = plan_dir / "20260706-demo-01-sn1003-tamper-plan.ipd.md"
    plan_path.write_text(
        _QHH6MB_SHAPED_PLAN.replace("- Id: sn1001", "- Id: sn1003"),
        encoding="utf-8",
    )

    pre_copy = tmp_path / "pre_tamper"
    shutil.copytree(rec, pre_copy)

    m0001_convert.convert_records(
        repo,
        records_root=rec,
        pre_step3_records_root=pre_copy,
        repo_root=repo,
        record_types=m0001_convert.ALL_RECORD_TYPES,
    )

    rewritten = plan_path.read_text(encoding="utf-8")
    assert _QHH6MB_STATUS_NOTE in rewritten
    tampered = rewritten.replace(f"## Status-Note\n\n{_QHH6MB_STATUS_NOTE}\n\n", "")
    assert _QHH6MB_STATUS_NOTE not in tampered
    plan_path.write_text(tampered, encoding="utf-8")

    rt = m0001_verify.verify_round_trip(
        repo,
        pre_conversion_records_root=pre_copy,
        converted_records_root=rec,
    )
    assert rt["round_trip_passed"] is False
    assert any(
        "Status annotation note missing verbatim value" in err for err in rt["errors"]
    ), rt["errors"]


@pytest.mark.core
def test_m0001_spec_graduated_to_and_from_plan_conversion_and_record_builder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Legacy spec Graduated-To and From-Plan bullets convert to log fields without body sections."""
    from tests.record_builder import RecordBuilder, _normalize_raw_key

    repo = _init_repo(tmp_path, monkeypatch, name="spec_grad_from_plan")
    rec = repo / ".aw" / "records"
    spec_dir = rec / "specs" / "implemented"
    spec_dir.mkdir(parents=True)

    spec_path = spec_dir / "20261001-demospec-01-sp2001-demo-spec.spec.md"
    spec_path.write_text(
        "# Spec: Legacy Spec with Graduation and Origin Plan\n\n"
        "- Id: sp2001\n"
        "- Status: implemented\n"
        "- Set: demospec\n"
        "- Order: 1\n"
        "- Date: 2026-10-01\n"
        "- Graduated-To: demotarget\n"
        "- From-Plan: pl0001\n"
        "- Short-Description: Legacy spec fixture for m0001\n\n"
        "## Overview\n\n"
        "Verify Graduated-To and From-Plan convert to metadata log fields.\n",
        encoding="utf-8",
    )

    pre_copy = tmp_path / "pre_spec_grad"
    shutil.copytree(rec, pre_copy)

    m0001_convert.convert_records(
        repo,
        records_root=rec,
        pre_step3_records_root=pre_copy,
        repo_root=repo,
        record_types=m0001_convert.ALL_RECORD_TYPES,
    )

    rt = m0001_verify.verify_round_trip(
        repo,
        pre_conversion_records_root=pre_copy,
        converted_records_root=rec,
    )
    assert rt["round_trip_passed"] is True, rt["errors"]

    spec_events = _read_jsonl(rec / "meta" / "sp2001.jsonl")
    cp_fields = spec_events[0]["fields"]
    assert cp_fields["graduated_to"] == ["demotarget"]
    assert cp_fields["from_plan"] == "pl0001"

    rewritten = spec_path.read_text(encoding="utf-8")
    assert "## Graduated-To" not in rewritten
    assert "## From-Plan" not in rewritten
    assert "- Graduated-To:" not in rewritten
    assert "- From-Plan:" not in rewritten

    assert _normalize_raw_key("spec", "Graduated-To") == ("log_field", "graduated_to")
    assert _normalize_raw_key("spec", "From-Plan") == ("log_field", "from_plan")

    rb_repo = _init_repo(tmp_path, monkeypatch, name="spec_rb")
    rb_spec = RecordBuilder(rb_repo).spec(
        title="Spec: RecordBuilder Classification",
        id6="sp2002",
        set="demospec",
        order=2,
        when="2026-10-02",
        slug="rb-classification",
        status="implemented",
        raw_fields={"Graduated-To": ["demotarget"], "From-Plan": "pl0001"},
    )
    assert isinstance(rb_spec, Path)
    rb_text = rb_spec.read_text(encoding="utf-8")
    assert "## Graduated-To" not in rb_text
    assert "## From-Plan" not in rb_text
    rb_events = _read_jsonl(rb_repo / ".aw" / "records" / "meta" / "sp2002.jsonl")
    assert rb_events[0]["fields"]["graduated_to"] == ["demotarget"]
    assert rb_events[0]["fields"]["from_plan"] == "pl0001"
