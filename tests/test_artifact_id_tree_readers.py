"""Behavioral core tests for dual-format artifact ID support across prompt, research, set-record, status, and meta CLI readers.

Covers spec ``76yeh-wib20`` R1, R4.1, R4.2, R5.1-R5.3, AC-1, AC-2, and AC-8 across:
- ``agent_workflows.prompts`` (``_existing_id6s``),
- ``agent_workflows.prompts_index`` (``_scan_prompts_with_states``, ``scan_prompts``),
- ``agent_workflows.research_cmd`` (``_resolved_research_id6``, ``_outcome_update_fields``, ``plan_set_outcome``, ``run_set_outcome``),
- ``agent_workflows.research_index`` (``_state_to_frontmatter``, ``query``, ``_query_research_db_first``, ``run_find``),
- ``agent_workflows.set_records`` (``new_walkthrough``),
- ``agent_workflows.status_set`` (``match_selector``, ``_prepare_status_change``, ``run_set_command``), and
- ``agent_workflows.meta_cli`` (``resolve_selector``, ``check_meta``, ``meta_repair``).
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    artifact_meta,
    meta_cli,
    prompts,
    prompts_index,
    research_cmd,
    research_contract,
    research_index,
    set_records,
    status_set,
)


ID10_PRIMARY = "43bim-tox82"
ID10_PRIMARY_COMPACT = "43BIMTOX82"
ID10_PRIMARY_PADDED = " 43bim-tox82\t"
ID10_ALT = "10pev-diw99"
ID10_ALT_COMPACT = "10PEVDIW99"
ID10_RELEASE = "22kaf-pod34"
ID10_RELEASE_COMPACT = "22KAFPOD34"
ID10_PLAN = "44mib-zen56"
ID10_PLAN_COMPACT = "44MIBZEN56"

ID6_LEGACY = "99mu2h"
ID6_LEGACY_UPPER = "99MU2H"
ID6_ALT = "ab12cd"
ID6_RELEASE = "c3d4e5"

MALFORMED_FILE_IDS = (
    "43BIM-TOX82",  # uppercase non-canonical for stored file values
    "43bimtox82",  # compact without hyphen (non-canonical for stored file values)
    "03bim-tox82",  # leading zero (M must be 1-9)
    "43lim-tox82",  # excluded consonant 'l'
)


def _git(repo_root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout


def _init_git_repo(repo_root: Path) -> None:
    _git(repo_root, "init", "-q", "-b", "main")
    _git(repo_root, "config", "user.email", "tester@example.invalid")
    _git(repo_root, "config", "user.name", "Test Agent")
    (repo_root / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "init")


def _make_v2_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str = "repo",
    with_git: bool = False,
) -> Path:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    repo = (tmp_path / name).resolve()
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "state").mkdir(parents=True, exist_ok=True)
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
    )
    if with_git:
        _init_git_repo(repo)
    return repo


def _create_record(
    repo: Path,
    *,
    artifact_id: str,
    record_type: str,
    dest_rel: str,
    fields: dict[str, Any],
    body: str = "# Sample\n\nBody text.\n",
) -> Path:
    ctx = meta_cli.meta_context(repo)
    dest = ctx.records_root / dest_rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    res = artifact_meta.create(
        artifact_id,
        record_type,
        fields,
        body,
        destination=dest_rel,
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res.get("committed"), res
    return dest


def _write_research_doc(
    repo: Path,
    *,
    artifact_id: str,
    set_id: str = "artifact-ids",
    order: int = 1,
    slug: str = "sample-note",
    status: str = "todo",
    outcome: str = "none-yet",
    consumed_by: list[str] | None = None,
) -> Path:
    fname = f"20261204-{set_id}-{order:02d}-{artifact_id}-{slug}.claude.findings.md"
    fields: dict[str, Any] = {
        "created": "20261204",
        "set": set_id,
        "order": order,
        "topic": ["artifact-ids"],
        "model": "claude",
        "research_kind": "findings",
        "status": status,
        "outcome": outcome,
        "summary": f"Research note {artifact_id}",
        "consumed_by": list(consumed_by or []),
    }
    return _create_record(
        repo,
        artifact_id=artifact_id,
        record_type="research",
        dest_rel=f"research/{fname}",
        fields=fields,
        body="\n# Findings\n\nDetailed findings body.\n",
    )


def _snapshot(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
        and ".git" not in p.relative_to(root).parts
        and ".aw/state" not in p.relative_to(root).as_posix()
    }


# --------------------------------------------------------------------------------------
# 1. prompts._existing_id6s
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_prompts_existing_id6s_accepts_canonical_id10_and_legacy_id6_rejects_malformed(
    tmp_path: Path,
) -> None:
    pdir = tmp_path / ".aw" / "records" / "prompts" / "pending"
    pdir.mkdir(parents=True)

    # Clustered filename id10 + legacy id6
    (
        pdir / f"20261204-artifact-ids-01-{ID10_PRIMARY}-clustered-id10.prompt.md"
    ).write_text(
        f"<!-- aw-prompt: Kind: research | Set: artifact-ids | Order: 01 | Id: {ID10_PRIMARY} | Status: pending -->\nPrompt body.\n",
        encoding="utf-8",
    )
    (
        pdir / f"20261204-artifact-ids-02-{ID6_LEGACY}-clustered-id6.prompt.md"
    ).write_text(
        f"<!-- aw-prompt: Kind: research | Set: artifact-ids | Order: 02 | Id: {ID6_LEGACY} | Status: pending -->\nLegacy body.\n",
        encoding="utf-8",
    )

    # Leading metadata comment only (legacy timestamp filename) with canonical id10 and legacy id6
    (pdir / "20261204-1200-01-comment-only-id10.prompt.md").write_text(
        f"<!-- aw-prompt: Kind: research | Set: demo | Order: 01 | Id: {ID10_ALT} | Status: pending -->\nComment id10.\n",
        encoding="utf-8",
    )
    (pdir / "20261204-1200-02-comment-only-id6.prompt.md").write_text(
        f"<!-- aw-prompt: Kind: research | Set: demo | Order: 02 | Id: {ID6_ALT} | Status: pending -->\nComment id6.\n",
        encoding="utf-8",
    )

    # Non-canonical / malformed IDs in metadata comments must be ignored
    for idx, bad_id in enumerate(MALFORMED_FILE_IDS, start=1):
        (pdir / f"20261204-1205-0{idx}-bad-id.prompt.md").write_text(
            f"<!-- aw-prompt: Kind: research | Set: demo | Order: 01 | Id: {bad_id} | Status: pending -->\nBad.\n",
            encoding="utf-8",
        )

    found = prompts._existing_id6s(pdir.parent)
    assert ID10_PRIMARY in found
    assert ID10_ALT in found
    assert ID6_LEGACY in found
    assert ID6_ALT in found
    for bad_id in MALFORMED_FILE_IDS:
        assert bad_id not in found
    assert (
        "43bim-tox82" in found
    )  # primary still present, never folded from bad comments


# --------------------------------------------------------------------------------------
# 2. prompts_index._scan_prompts_with_states and scan_prompts
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_prompts_index_scan_normal_and_fallback_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_v2_repo(tmp_path, monkeypatch, name="prompts_repo")
    p_id10 = _create_record(
        repo,
        artifact_id=ID10_PRIMARY,
        record_type="prompt",
        dest_rel=f"prompts/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-id10-prompt.prompt.md",
        fields={
            "prompt_kind": "research",
            "set": "artifact-ids",
            "order": 1,
            "status": "pending",
            "created_day": "2026-12-04",
        },
        body="Prompt body.\n",
    )
    p_id6 = _create_record(
        repo,
        artifact_id=ID6_LEGACY,
        record_type="prompt",
        dest_rel=f"prompts/pending/20261204-artifact-ids-02-{ID6_LEGACY}-id6-prompt.prompt.md",
        fields={
            "prompt_kind": "research",
            "set": "artifact-ids",
            "order": 2,
            "status": "pending",
            "created_day": "2026-12-04",
        },
        body="Legacy prompt body.\n",
    )
    prompts_dir = repo / ".aw" / "records" / "prompts"

    # Normal indexed path
    entries, drift = prompts_index.scan_prompts(prompts_dir)
    assert drift == []
    by_name = {Path(e.path).name: e for e in entries}
    assert by_name[p_id10.name].id6 == ID10_PRIMARY
    assert by_name[p_id6.name].id6 == ID6_LEGACY

    # Add an unindexed non-canonical prompt file and force st is None text-fallback branch
    bad_prompt = prompts_dir / "pending" / "20261204-1210-01-upper-id10.prompt.md"
    bad_prompt.write_text(
        "<!-- aw-prompt: Kind: research | Set: demo | Order: 01 | Id: 43BIM-TOX82 | Status: pending -->\nUpper.\n",
        encoding="utf-8",
    )
    compact_prompt = prompts_dir / "pending" / "20261204-1210-02-compact-id10.prompt.md"
    compact_prompt.write_text(
        "<!-- aw-prompt: Kind: research | Set: demo | Order: 02 | Id: 43bimtox82 | Status: pending -->\nCompact.\n",
        encoding="utf-8",
    )
    fallback_id10 = prompts_dir / "pending" / "20261204-1210-03-fallback-id10.prompt.md"
    fallback_id10.write_text(
        f"<!-- aw-prompt: Kind: research | Set: demo | Order: 03 | Id: {ID10_ALT} | Status: pending -->\nFallback id10.\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(prompts_index, "_cached_prompt_states", lambda *a, **kw: {})
    fb_entries, fb_drift, fb_states = prompts_index._scan_prompts_with_states(
        prompts_dir
    )
    assert fb_drift == []
    assert fb_states == {}
    fb_by_name = {Path(e.path).name: e for e in fb_entries}
    assert fb_by_name[p_id10.name].id6 == ID10_PRIMARY
    assert fb_by_name[p_id6.name].id6 == ID6_LEGACY
    assert fb_by_name[fallback_id10.name].id6 == ID10_ALT
    assert fb_by_name[bad_prompt.name].id6 is None
    assert fb_by_name[compact_prompt.name].id6 is None


# --------------------------------------------------------------------------------------
# 3. research_cmd._resolved_research_id6, _outcome_update_fields, plan_set_outcome, run_set_outcome
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_research_cmd_resolved_id6_dual_format_and_strict_fallback(
    tmp_path: Path,
) -> None:
    parsed_id10 = (
        tmp_path / f"20261204-artifact-ids-01-{ID10_PRIMARY}-demo.claude.findings.md"
    )
    parsed_id6 = (
        tmp_path / f"20261204-artifact-ids-02-{ID6_LEGACY}-demo.claude.findings.md"
    )
    unparsed = tmp_path / "unparsed-research-note.md"

    assert research_cmd._resolved_research_id6(parsed_id10, "ignored") == ID10_PRIMARY
    assert research_cmd._resolved_research_id6(parsed_id6, "ignored") == ID6_LEGACY
    assert research_cmd._resolved_research_id6(unparsed, ID10_PRIMARY) == ID10_PRIMARY
    assert research_cmd._resolved_research_id6(unparsed, ID6_LEGACY) == ID6_LEGACY

    for bad in (*MALFORMED_FILE_IDS, f"{ID10_PRIMARY}\n", f"../{ID10_PRIMARY}"):
        assert research_cmd._resolved_research_id6(unparsed, bad) is None


def test_research_cmd_set_outcome_canonicalizes_consumed_by_preview_and_apply(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = _make_v2_repo(tmp_path, monkeypatch, name="research_outcome")
    _write_research_doc(repo, artifact_id=ID10_PRIMARY, order=1)
    _write_research_doc(repo, artifact_id=ID6_LEGACY, order=2)
    rroot = repo / ".aw" / "records" / "research"

    # Direct unit behavior of _outcome_update_fields
    fields = research_cmd._outcome_update_fields(
        "adopted",
        [ID10_ALT_COMPACT, f" {ID10_PRIMARY}\t", ID6_LEGACY_UPPER],
        False,
    )
    assert fields == {
        "outcome": "adopted",
        "consumed_by": [ID10_ALT, ID10_PRIMARY, ID6_LEGACY],
    }

    # plan_set_outcome with compact target & compact --consumed-by
    target, new_text, err = research_cmd.plan_set_outcome(
        rroot,
        ID10_PRIMARY_COMPACT,
        "adopted",
        [ID10_ALT_COMPACT],
        repo_root=repo,
    )
    assert err is None
    assert target is not None and ID10_PRIMARY in target.name
    assert new_text is not None

    # run_set_outcome dry-run summary line shows canonical consumed-by
    rc_dry = research_cmd.run_set_outcome(
        argparse.Namespace(
            dir=str(repo),
            id=ID10_PRIMARY_COMPACT,
            to="adopted",
            consumed_by=ID10_ALT_COMPACT,
            apply=False,
        )
    )
    out_dry = capsys.readouterr().out
    assert rc_dry == 0
    assert f"consumed-by=[{ID10_ALT}]" in out_dry
    assert ID10_ALT_COMPACT not in out_dry

    # Verify dry-run did not mutate log
    ctx = meta_cli.meta_context(repo)
    assert (
        artifact_meta.read(ID10_PRIMARY, project_context=ctx).fields["consumed_by"]
        == []
    )

    # run_set_outcome --apply serializes canonical id10 in metadata log
    rc_apply = research_cmd.run_set_outcome(
        argparse.Namespace(
            dir=str(repo),
            id=ID10_PRIMARY_COMPACT,
            to="adopted",
            consumed_by=f"{ID10_ALT_COMPACT},{ID6_LEGACY_UPPER}",
            apply=True,
        )
    )
    assert rc_apply == 0
    capsys.readouterr()
    st_id10 = artifact_meta.read(ID10_PRIMARY, project_context=ctx)
    assert st_id10.fields["outcome"] == "adopted"
    assert st_id10.fields["consumed_by"] == [ID10_ALT, ID6_LEGACY]

    # Legacy id6 doc also updates cleanly
    rc_legacy = research_cmd.run_set_outcome(
        argparse.Namespace(
            dir=str(repo),
            id=ID6_LEGACY,
            to="adopted",
            consumed_by=ID10_PRIMARY_COMPACT,
            apply=True,
        )
    )
    assert rc_legacy == 0
    capsys.readouterr()
    st_legacy = artifact_meta.read(ID6_LEGACY, project_context=ctx)
    assert st_legacy.fields["consumed_by"] == [ID10_PRIMARY]


# --------------------------------------------------------------------------------------
# 4. research_index._state_to_frontmatter, query, _query_research_db_first, run_find
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_research_index_state_to_frontmatter_strict_validation() -> None:
    def _legacy_doc(doc_id: str) -> str:
        return (
            "---\n"
            f"id: {doc_id}\n"
            "created: 20261204\n"
            "set: artifact-ids\n"
            "order: 01\n"
            "topic: [artifact-ids]\n"
            "model: claude\n"
            "kind: findings\n"
            "status: todo\n"
            "outcome: none-yet\n"
            "summary: Sample summary\n"
            "consumed-by: []\n"
            "---\n\nBody.\n"
        )

    fm_id10 = research_index._state_to_frontmatter(None, _legacy_doc(ID10_PRIMARY))
    assert fm_id10 is not None
    assert fm_id10["id"] == ID10_PRIMARY
    assert research_contract.validate_frontmatter(fm_id10) == []

    fm_id6 = research_index._state_to_frontmatter(None, _legacy_doc(ID6_LEGACY))
    assert fm_id6 is not None
    assert fm_id6["id"] == ID6_LEGACY
    assert research_contract.validate_frontmatter(fm_id6) == []

    # Non-canonical raw id passes through unchanged so validate_frontmatter rejects it
    for bad_id in ("43BIM-TOX82", "43bimtox82", "03bim-tox82"):
        fm_bad = research_index._state_to_frontmatter(None, _legacy_doc(bad_id))
        assert fm_bad is not None
        assert fm_bad["id"] == bad_id
        errs = research_contract.validate_frontmatter(fm_bad)
        assert any(e.field == "id" for e in errs)


@pytest.mark.core
def test_research_index_query_and_run_find_compact_lookup_and_newline_rejection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = _make_v2_repo(tmp_path, monkeypatch, name="research_find")
    _write_research_doc(repo, artifact_id=ID10_PRIMARY, order=1, slug="id10-doc")
    _write_research_doc(repo, artifact_id=ID6_LEGACY, order=2, slug="id6-doc")
    rroot = repo / ".aw" / "records" / "research"

    entries, drift = research_index._scan_docs(rroot, repo_root=repo)
    assert drift == []
    assert {e.id6 for e in entries} == {ID10_PRIMARY, ID6_LEGACY}

    # Direct query() normalization
    for lookup in (ID10_PRIMARY, ID10_PRIMARY_COMPACT, ID10_PRIMARY_PADDED):
        hits = research_index.query(entries, id6=lookup)
        assert [h.id6 for h in hits] == [ID10_PRIMARY]
    assert research_index.query(entries, id6=f"{ID10_PRIMARY}\n") == []
    assert [h.id6 for h in research_index.query(entries, id6=ID6_LEGACY)] == [
        ID6_LEGACY
    ]
    assert [h.id6 for h in research_index.query(entries, id6=ID6_LEGACY_UPPER)] == [
        ID6_LEGACY
    ]

    # DB-first query & run_find
    db_hits = research_index._query_research_db_first(
        repo, rroot, id6=ID10_PRIMARY_COMPACT
    )
    assert db_hits is not None
    assert [h.id6 for h in db_hits] == [ID10_PRIMARY]
    assert (
        research_index._query_research_db_first(repo, rroot, id6=f"{ID10_PRIMARY}\n")
        == []
    )

    rc = research_index.run_find(
        argparse.Namespace(dir=str(repo), id=ID10_PRIMARY_COMPACT)
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert out.startswith(f"{ID10_PRIMARY}\t")

    rc_nl = research_index.run_find(
        argparse.Namespace(dir=str(repo), id=f"{ID10_PRIMARY}\n")
    )
    out_nl = capsys.readouterr().out
    assert rc_nl == 0
    assert f"{ID10_PRIMARY}\t" not in out_nl

    rc_legacy = research_index.run_find(
        argparse.Namespace(dir=str(repo), id=ID6_LEGACY)
    )
    out_legacy = capsys.readouterr().out
    assert rc_legacy == 0
    assert out_legacy.startswith(f"{ID6_LEGACY}\t")


# --------------------------------------------------------------------------------------
# 5. set_records.new_walkthrough
# --------------------------------------------------------------------------------------


def test_set_records_new_walkthrough_dual_format_and_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_v2_repo(tmp_path, monkeypatch, name="walkthrough_repo", with_git=True)
    _create_record(
        repo,
        artifact_id=ID10_PRIMARY,
        record_type="ipd",
        dest_rel=f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-target-plan.ipd.md",
        fields={
            "status": "draft",
            "title": "Target plan id10",
            "set": "artifact-ids",
            "order": 1,
        },
    )
    _create_record(
        repo,
        artifact_id=ID6_LEGACY,
        record_type="ipd",
        dest_rel=f"plans/pending/20261204-artifact-ids-02-{ID6_LEGACY}-target-legacy.ipd.md",
        fields={
            "status": "draft",
            "title": "Target plan id6",
            "set": "artifact-ids",
            "order": 2,
        },
    )

    # Canonical id10 target
    res_canon = set_records.new_walkthrough(
        repo,
        set_id="artifact-ids",
        order=1,
        target_id6=ID10_PRIMARY,
        slug="id10-walkthrough",
        summary="Canonical id10 walkthrough",
    )
    assert res_canon.exit_code == 0
    assert res_canon.data["target_id"] == ID10_PRIMARY
    wt_state = artifact_meta.read(
        res_canon.data["id6"], project_context=meta_cli.meta_context(repo)
    )
    assert wt_state.fields["target_id"] == ID10_PRIMARY

    # Compact uppercase id10 target -> serialized canonically
    res_compact = set_records.new_walkthrough(
        repo,
        set_id="artifact-ids",
        order=2,
        target_id6=ID10_PRIMARY_COMPACT,
        slug="compact-id10-walkthrough",
        summary="Compact id10 walkthrough",
    )
    assert res_compact.exit_code == 0
    assert res_compact.data["target_id"] == ID10_PRIMARY
    wt_compact_state = artifact_meta.read(
        res_compact.data["id6"], project_context=meta_cli.meta_context(repo)
    )
    assert wt_compact_state.fields["target_id"] == ID10_PRIMARY

    # Legacy id6 target
    res_legacy = set_records.new_walkthrough(
        repo,
        set_id="artifact-ids",
        order=3,
        target_id6=ID6_LEGACY,
        slug="legacy-id6-walkthrough",
        summary="Legacy id6 walkthrough",
    )
    assert res_legacy.exit_code == 0
    assert res_legacy.data["target_id"] == ID6_LEGACY

    # Malformed / newline / path-traversal targets refuse before touching disk
    before = _snapshot(repo)
    for bad_target in (
        f"{ID10_PRIMARY}\n",
        f"{ID10_PRIMARY}\r",
        "03bim-tox82",
        "43lim-tox82",
        "43bi-mtox82",
        "43bim--tox82",
        f"../{ID10_PRIMARY}",
    ):
        res_bad = set_records.new_walkthrough(
            repo,
            set_id="artifact-ids",
            order=4,
            target_id6=bad_target,
            slug="should-not-write",
        )
        assert res_bad.exit_code == 2
        assert res_bad.diagnostics[0].rule == "walkthrough-new.invalid-target"
        assert "expected 6 lowercase base36 characters" not in res_bad.summary
        assert "43bim-tox82" in res_bad.summary
    assert _snapshot(repo) == before


# --------------------------------------------------------------------------------------
# 6. status_set.match_selector, _prepare_status_change, and run_set_command
# --------------------------------------------------------------------------------------


def test_status_set_match_selector_dual_format_type_guards_and_fallthrough(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_v2_repo(tmp_path, monkeypatch, name="status_match")
    _create_record(
        repo,
        artifact_id=ID10_PRIMARY,
        record_type="backlog",
        dest_rel=f"backlog/open/20261204-artifact-ids-01-{ID10_PRIMARY}-backlog-item.backlog.md",
        fields={
            "status": "open",
            "set": "artifact-ids",
            "priority": "medium",
            "work_kind": "feature",
            "summary": "Backlog item with id10",
        },
    )
    _create_record(
        repo,
        artifact_id=ID10_ALT,
        record_type="ipd",
        dest_rel=f"plans/pending/20261204-43bim-tox8-01-{ID10_ALT}-non-id-set.ipd.md",
        fields={
            "status": "draft",
            "title": "Plan in set 43bim-tox8",
            "set": "43bim-tox8",
            "order": 1,
        },
    )
    _create_record(
        repo,
        artifact_id=ID6_LEGACY,
        record_type="ipd",
        dest_rel=f"plans/pending/20261204-artifact-ids-02-{ID6_LEGACY}-legacy-plan.ipd.md",
        fields={
            "status": "draft",
            "title": "Legacy plan",
            "set": "artifact-ids",
            "order": 2,
        },
    )

    all_records = status_set.inventory_all_artifacts(repo)

    # Canonical, compact, horizontal-padded id10 and legacy id6 resolve
    for sel in (ID10_PRIMARY, ID10_PRIMARY_COMPACT, ID10_PRIMARY_PADDED):
        hits = status_set.match_selector(sel, all_records, repo)
        assert [r.id6 for r in hits] == [ID10_PRIMARY]
    assert [
        r.id6 for r in status_set.match_selector(ID6_LEGACY, all_records, repo)
    ] == [ID6_LEGACY]

    # Fast-path scoped_type guard: plans-scoped lookup for a backlog id10 returns []
    assert (
        status_set.match_selector(ID10_PRIMARY, all_records, repo, scoped_type="plans")
        == []
    )
    assert (
        status_set.match_selector(
            ID10_PRIMARY_COMPACT, all_records, repo, scoped_type="plans"
        )
        == []
    )

    # Resolver scoped_type guard (empty all_records forces _sel.resolve fallback)
    assert status_set.match_selector(ID10_PRIMARY, [], repo, scoped_type="plans") == []
    assert [
        r.id6
        for r in status_set.match_selector(
            ID10_PRIMARY, [], repo, scoped_type="backlog"
        )
    ] == [ID10_PRIMARY]

    # Newline-bearing selectors are rejected on both fast path and resolver path
    assert status_set.match_selector(f"{ID10_PRIMARY}\n", all_records, repo) == []
    assert status_set.match_selector(f"{ID10_PRIMARY}\r", all_records, repo) == []
    assert status_set.match_selector(f"{ID10_PRIMARY}\n", [], repo) == []

    # Unmutated non-ID token passes through to set_id / resolver
    set_hits = status_set.match_selector("43bim-tox8", all_records, repo)
    assert [r.id6 for r in set_hits] == [ID10_ALT]


def test_status_set_prepare_status_change_loads_head_state_for_canonical_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_v2_repo(tmp_path, monkeypatch, name="status_head", with_git=True)
    plan_id10 = _create_record(
        repo,
        artifact_id=ID10_PRIMARY,
        record_type="ipd",
        dest_rel=f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-head-check.ipd.md",
        fields={
            "status": "draft",
            "title": "Head check id10",
            "set": "artifact-ids",
            "order": 1,
        },
        body="\n# IPD: Head check id10\n",
    )
    plan_id6 = _create_record(
        repo,
        artifact_id=ID6_LEGACY,
        record_type="ipd",
        dest_rel=f"plans/pending/20261204-artifact-ids-02-{ID6_LEGACY}-head-check-legacy.ipd.md",
        fields={
            "status": "draft",
            "title": "Head check id6",
            "set": "artifact-ids",
            "order": 2,
        },
        body="\n# IPD: Head check id6\n",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "add plans at draft")

    # Simulate untooled working-tree mirror edit from draft -> to-review
    for p in (plan_id10, plan_id6):
        txt = p.read_text(encoding="utf-8")
        p.write_text(
            txt.replace("status: draft", "status: to-review", 1), encoding="utf-8"
        )

    read_at_calls: list[str] = []
    orig_read_at = artifact_meta.read_at

    def _spy_read_at(id6: str, *args: Any, **kwargs: Any) -> Any:
        read_at_calls.append(id6)
        return orig_read_at(id6, *args, **kwargs)

    monkeypatch.setattr(artifact_meta, "read_at", _spy_read_at)

    # Canonical id10 loads HEAD via read_at
    rec_id10 = status_set.ArtifactRecord(
        path=plan_id10,
        record_type="plans",
        id6=ID10_PRIMARY,
        set_id="artifact-ids",
        status="to-review",
        raw_text=plan_id10.read_text(encoding="utf-8"),
    )
    args = argparse.Namespace(dry_run=True, message=None)
    prep_id10 = status_set._prepare_status_change(
        rec_id10, "to-review", repo, args, quiet=True
    )
    assert ID10_PRIMARY in read_at_calls
    assert prep_id10.message == "status set to to-review"

    # Legacy id6 loads HEAD via read_at
    read_at_calls.clear()
    rec_id6 = status_set.ArtifactRecord(
        path=plan_id6,
        record_type="plans",
        id6=ID6_LEGACY,
        set_id="artifact-ids",
        status="to-review",
        raw_text=plan_id6.read_text(encoding="utf-8"),
    )
    prep_id6 = status_set._prepare_status_change(
        rec_id6, "to-review", repo, args, quiet=True
    )
    assert ID6_LEGACY in read_at_calls
    assert prep_id6.message == "status set to to-review"

    # Non-canonical uppercase id10 skips read_at HEAD id lookup
    read_at_calls.clear()
    rec_bad = status_set.ArtifactRecord(
        path=plan_id10,
        record_type="plans",
        id6="43BIM-TOX82",
        set_id="artifact-ids",
        status="to-review",
        raw_text=plan_id10.read_text(encoding="utf-8"),
    )
    status_set._prepare_status_change(rec_bad, "to-review", repo, args, quiet=True)
    assert "43BIM-TOX82" not in read_at_calls


def test_status_set_run_set_command_canonicalizes_id_flags(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_v2_repo(tmp_path, monkeypatch, name="status_flags")
    _create_record(
        repo,
        artifact_id=ID10_PRIMARY,
        record_type="backlog",
        dest_rel=f"backlog/open/20261204-artifact-ids-01-{ID10_PRIMARY}-item.backlog.md",
        fields={
            "status": "open",
            "set": "artifact-ids",
            "priority": "medium",
            "work_kind": "feature",
            "summary": "Backlog item",
        },
    )
    _create_record(
        repo,
        artifact_id=ID10_ALT,
        record_type="spec",
        dest_rel=f"specs/draft/20261204-artifact-ids-01-{ID10_ALT}-spec.spec.md",
        fields={
            "status": "draft",
            "title": "Sample spec",
            "set": "artifact-ids",
            "order": 1,
        },
    )
    _create_record(
        repo,
        artifact_id=ID10_RELEASE,
        record_type="release",
        dest_rel=f"releases/planned/20261204-v1-0-0-01-{ID10_RELEASE}-v1-0-0.release.md",
        fields={
            "status": "planned",
            "version": "1.0.0",
            "set": "v1-0-0",
            "order": 1,
            "title": "Release 1.0.0",
        },
    )
    _create_record(
        repo,
        artifact_id=ID10_PLAN,
        record_type="ipd",
        dest_rel=f"plans/pending/20261204-artifact-ids-01-{ID10_PLAN}-plan.ipd.md",
        fields={
            "status": "draft",
            "title": "Sample plan",
            "set": "artifact-ids",
            "order": 1,
        },
    )

    ns = argparse.Namespace(
        dir=str(repo),
        from_backlog=ID10_PRIMARY_COMPACT,
        from_spec=ID10_ALT_COMPACT,
        blocks_release=ID10_RELEASE_COMPACT,
        yes=True,
        message="link provenance flags",
    )
    rc = status_set.run_set_command(
        ["draft", ID10_PLAN_COMPACT], repo_root=repo, args=ns
    )
    assert rc == 0

    ctx = meta_cli.meta_context(repo)
    st = artifact_meta.read(ID10_PLAN, project_context=ctx)
    assert st.fields["from_backlog"] == ID10_PRIMARY
    assert st.fields["from_spec"] == ID10_ALT
    assert st.fields["blocks_release"] == ID10_RELEASE

    # Sentinels '-' and 'next' stay intact
    ns_sent = argparse.Namespace(
        dir=str(repo),
        from_backlog="-",
        from_spec="-",
        blocks_release="next",
        yes=True,
        message="set sentinels",
    )
    rc_sent = status_set.run_set_command(
        ["draft", ID10_PLAN], repo_root=repo, args=ns_sent
    )
    assert rc_sent == 0
    st_sent = artifact_meta.read(ID10_PLAN, project_context=ctx)
    assert st_sent.fields.get("from_backlog") is None
    assert st_sent.fields.get("from_spec") is None
    assert st_sent.fields["blocks_release"] == "next"

    # Malformed newline-bearing flag values fail existing refusals with exit 2
    for flag_kwargs in (
        {"from_backlog": f"{ID10_PRIMARY}\n"},
        {"from_spec": f"{ID10_ALT}\n"},
        {"blocks_release": f"{ID10_RELEASE}\n"},
    ):
        bad_ns = argparse.Namespace(dir=str(repo), yes=True, **flag_kwargs)
        assert (
            status_set.run_set_command(
                ["draft", ID10_PLAN], repo_root=repo, args=bad_ns
            )
            == 2
        )


# --------------------------------------------------------------------------------------
# 7. meta_cli.resolve_selector, check_meta, and meta_repair
# --------------------------------------------------------------------------------------


def test_meta_cli_resolve_selector_check_meta_and_meta_repair(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_v2_repo(tmp_path, monkeypatch, name="meta_cli_repo", with_git=True)
    plan_id10 = _create_record(
        repo,
        artifact_id=ID10_PRIMARY,
        record_type="ipd",
        dest_rel=f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-meta-plan.ipd.md",
        fields={
            "status": "draft",
            "title": "Meta plan id10",
            "set": "artifact-ids",
            "order": 1,
        },
    )
    _create_record(
        repo,
        artifact_id=ID6_LEGACY,
        record_type="backlog",
        dest_rel=f"backlog/parked/20261204-PARKEDSET-01-{ID6_LEGACY}-parked-item.backlog.md",
        fields={
            "status": "parked",
            "set": "PARKEDSET",
            "priority": "low",
            "work_kind": "chore",
            "summary": "Parked item",
        },
    )
    ctx = meta_cli.meta_context(repo)

    # resolve_selector: canonical, compact, horizontal-padded id10 and legacy id6
    assert meta_cli.resolve_selector(ctx, ID10_PRIMARY) == [ID10_PRIMARY]
    assert meta_cli.resolve_selector(ctx, ID10_PRIMARY_COMPACT) == [ID10_PRIMARY]
    assert meta_cli.resolve_selector(ctx, ID10_PRIMARY_PADDED) == [ID10_PRIMARY]
    assert meta_cli.resolve_selector(ctx, ID6_LEGACY) == [ID6_LEGACY]

    # Newline-bearing and unknown 6-char tokens return []
    assert meta_cli.resolve_selector(ctx, f"{ID10_PRIMARY}\n") == []
    assert meta_cli.resolve_selector(ctx, f"{ID10_PRIMARY}\r") == []
    assert meta_cli.resolve_selector(ctx, "zzzzzz") == []

    # Uppercase 6-letter status token ("PARKED") and non-ID tokens still resolve via fallthrough
    assert meta_cli.resolve_selector(ctx, "PARKED") == [ID6_LEGACY]
    assert meta_cli.resolve_selector(ctx, "PARKEDSET") == [ID6_LEGACY]
    assert meta_cli.resolve_selector(ctx, "meta-plan") == [ID10_PRIMARY]

    # check_meta passes on clean mixed-format repo
    chk = meta_cli.check_meta(repo)
    assert chk.exit_code == 0, chk.diagnostics
    assert chk.status == "clean"

    # Introduce mirror drift on the id10 plan and repair via compact ID
    log_path = repo / ".aw" / "records" / "meta" / f"{ID10_PRIMARY}.jsonl"
    app = artifact_meta.append(
        ID10_PRIMARY,
        [{"op": "transition", "from": "draft", "to": "to-review"}],
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert app.get("committed")
    log_bytes_before = log_path.read_bytes()
    plan_id10.write_text(
        plan_id10.read_text(encoding="utf-8").replace(
            "status: to-review", "status: draft", 1
        ),
        encoding="utf-8",
    )

    # Preview via canonical, horizontal-padded, and compact IDs returns canonical data["id6"]
    for lookup in (ID10_PRIMARY, ID10_PRIMARY_PADDED, ID10_PRIMARY_COMPACT):
        prev = meta_cli.meta_repair(repo, lookup, apply=False)
        assert prev.exit_code == 0
        assert prev.data["id6"] == ID10_PRIMARY
    assert "status: draft" in plan_id10.read_text(encoding="utf-8")

    # Apply via compact ID repairs mirror and keeps log byte-identical
    rep = meta_cli.meta_repair(repo, ID10_PRIMARY_COMPACT, apply=True)
    assert rep.exit_code == 0
    assert rep.data["id6"] == ID10_PRIMARY
    assert "status: to-review" in plan_id10.read_text(encoding="utf-8")
    assert log_path.read_bytes() == log_bytes_before

    # Legacy id6 repair still works cleanly
    rep_legacy = meta_cli.meta_repair(repo, ID6_LEGACY, apply=False)
    assert rep_legacy.exit_code == 0
    assert rep_legacy.data["id6"] == ID6_LEGACY

    # Malformed / newline / misplaced-hyphen / path-traversal inputs refuse before touching disk
    before = _snapshot(repo)
    for bad_id in (
        f"{ID10_PRIMARY}\n",
        f"{ID10_PRIMARY}\r",
        "43bi-mtox82",
        "43bim--tox82",
        "03bim-tox82",
        "43lim-tox82",
        f"../{ID10_PRIMARY}",
    ):
        bad_res = meta_cli.meta_repair(repo, bad_id, apply=True)
        assert bad_res.exit_code == 2
        assert bad_res.diagnostics[0].rule == "invalid-id6"
        assert bad_res.summary.startswith("invalid id6 ")
        assert "expected 6 lowercase base36 characters" not in bad_res.summary
        assert "43bim-tox82" in bad_res.summary
    assert _snapshot(repo) == before
