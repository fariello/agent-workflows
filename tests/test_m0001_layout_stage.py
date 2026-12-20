"""Behavioral fixture tests for m0001 embedded stage-one layout migration, external backends, and cross-stage rollback.

IPD 54fem-qug23 (E-01..E-05 / V-01..V-05). Spec 45xew-rij49 Sections 5.1, 5.2, 5.2a items 2, 3, 5, and AC-18.
Every test operates on isolated ``tmp_path`` git repositories with zero source-code inspection.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, Sequence, Tuple

import pytest

from agent_workflows import (
    attention,
    cli,
    ipd_lifecycle,
    layout_inventory,
    project_context,
    runner_shared,
)
from tools.migrations import layout_migration
from tools.migrations import m0001_discover
from tools.migrations import m0001_metadata_v2
from tests import migration_corpus, support


def _clean_git_env() -> Dict[str, str]:
    env = dict(os.environ)
    for k in list(env):
        if k.startswith("GIT_"):
            del env[k]
    return env


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        env=_clean_git_env(),
        capture_output=True,
        text=True,
        check=True,
    )


def _tree_sha256(
    root: Path, *, ignore_prefixes: Tuple[str, ...] = (".git/", ".aw/state/")
) -> Dict[str, str]:
    digests: Dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_dir() and not p.is_symlink():
            continue
        rel = p.relative_to(root).as_posix()
        if any(rel.startswith(pref) for pref in ignore_prefixes):
            continue
        if p.is_symlink():
            digests[rel] = f"symlink:{os.readlink(p)}"
        else:
            digests[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return digests


def _run_cli_inproc(
    repo: Path,
    argv: Sequence[str],
    *,
    aw_home: Path,
) -> Tuple[int, str, str]:
    res = support.run_cli_inproc(
        list(argv),
        cwd=repo,
        no_color=True,
        env_overrides={
            "AW_HOME": str(aw_home),
            "HOME": str(aw_home),
            "XDG_CONFIG_HOME": str(aw_home / "xdg"),
            "AW_NONINTERACTIVE": "1",
        },
    )
    return res.returncode, res.stdout, res.stderr


def _seed_journal_descriptions(
    repo: Path, text: str = "Synthetic record summary."
) -> None:
    """Populate ``journal.json['descriptions']`` after a dry run for CLI --apply tests."""
    jpath = repo / ".aw" / "state" / "durable" / "migrations" / "m0001" / "journal.json"
    data = json.loads(jpath.read_text(encoding="utf-8"))
    descs = dict(data.get("descriptions") or {})
    missing = (
        (data.get("steps") or {}).get("census", {}).get("missing_description_paths")
    )
    if isinstance(missing, list):
        for rel in missing:
            descs.setdefault(str(rel), text)
    else:
        records_root = Path(data["records_root"])
        scratch_recs = Path(jpath.parent / "scratch" / "repo" / ".aw" / "records")
        scan_dir = scratch_recs if scratch_recs.is_dir() else records_root
        if scan_dir.is_dir():
            for md in sorted(scan_dir.rglob("*.md")):
                rel = md.relative_to(scan_dir).as_posix()
                descs.setdefault(rel, text)
    for old_rel, id6 in (data.get("minted_ids") or {}).items():
        descs.setdefault(id6, text)
        descs.setdefault(old_rel, text)
    for old_rel, new_rel in (data.get("rename_map") or {}).items():
        descs.setdefault(new_rel, text)
        descs.setdefault(old_rel, text)
    data["descriptions"] = descs
    jpath.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _stub_describer(*_args: Any) -> str:
    return "Synthetic migrated record description."


# --------------------------------------------------------------------------------------
# E-01 / V-01: embedded stage-one planning, scratch projection, apply, and rollback
# --------------------------------------------------------------------------------------


def test_stage1_embedded_apply_backfill_false_and_snapshot_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Embedded apply keeps caller keys/lock, mints 0 plan IDs, and snapshot rollback restores bytes."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    dest = tmp_path / "mixed_b"
    dest.mkdir()
    repo = migration_corpus.mixed_layout(dest)

    # Seed pre-existing config.json, project.json, .aw/.gitignore, and an id-less .agents plan
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    orig_cfg = b'{\n  "custom_key": "keep"\n}\n'
    orig_proj = b'{\n  "schema_version": 2,\n  "custom_proj": true\n}\n'
    orig_gi = b"/state/\n# custom comment\n"
    (cfg_dir / "config.json").write_bytes(orig_cfg)
    (cfg_dir / "project.json").write_bytes(orig_proj)
    (repo / ".aw" / ".gitignore").write_bytes(orig_gi)
    idless_plan = repo / ".agents" / "plans" / "pending" / "20260711-0900-01-idless.md"
    idless_plan.parent.mkdir(parents=True, exist_ok=True)
    idless_plan.write_text("# IPD: No Id Yet\n\n- Status: draft\n", encoding="utf-8")
    _git(repo, "add", ".aw", ".agents")
    _git(repo, "commit", "-q", "-m", "seed pre-existing configs and idless plan")

    before = _tree_sha256(repo)
    jdir = repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
    mgr = layout_migration.MigrationManager(str(repo), aw_home=str(aw_home))
    mgr.transaction_file = jdir / "journal.json"
    mgr.lock_file = jdir / "writer.lock"
    mgr._acquire_lock("caller-tx-1")
    try:
        tx_data: Dict[str, Any] = {
            "migration_id": "m0001",
            "transaction_id": "caller-tx-1",
            "status": "applying",
            "timestamps": {"started_at": "2026-11-17T00:00:00Z", "updated_at": ""},
            "minted_ids": {"sentinel": "abc123"},
        }
        ls = mgr.apply_embedded_stage_one(
            tx_data, backfill_ids=False, caller_holds_lock=True
        )
        assert ls["status"] == "completed"
        assert ls["id_backfill"] == []
        # Caller top-level keys and lock are untouched
        assert tx_data["migration_id"] == "m0001"
        assert tx_data["transaction_id"] == "caller-tx-1"
        assert tx_data["status"] == "applying"
        assert tx_data["minted_ids"] == {"sentinel": "abc123"}
        assert mgr.lock_file.is_file()

        moved_idless = (
            repo
            / ".aw"
            / "records"
            / "plans"
            / "pending"
            / "20260711-0900-01-idless.md"
        )
        assert moved_idless.is_file()
        assert "- Id:" not in moved_idless.read_text(encoding="utf-8")

        rb = mgr.rollback_embedded_stage_one(tx_data, caller_holds_lock=True)
        assert rb["status"] == "rolled_back"
        assert mgr.lock_file.is_file()
        assert not mgr.switch_receipt_file.exists()
        assert not mgr.retention_manifest_file.exists()
        assert (cfg_dir / "config.json").read_bytes() == orig_cfg
        assert (cfg_dir / "project.json").read_bytes() == orig_proj
        assert (repo / ".aw" / ".gitignore").read_bytes() == orig_gi
        assert _tree_sha256(repo) == before
        assert _git(repo, "status", "--porcelain").stdout.strip() == ""
    finally:
        mgr._release_lock()


@pytest.mark.core
def test_stage1_embedded_preserves_configured_companion_backend(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Configured companion backend is preserved instead of forced to repository."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    dest = tmp_path / "comp"
    dest.mkdir()
    target = migration_corpus.companion_backend(dest)
    plan_file = target / ".agents" / "plans" / "pending" / "20260825-comp.md"
    plan_file.parent.mkdir(parents=True, exist_ok=True)
    plan_file.write_text("# IPD: Comp\n\n- Status: approved\n", encoding="utf-8")
    _git(target, "add", ".agents")
    _git(target, "commit", "-q", "-m", "add agents plan")

    mgr = layout_migration.MigrationManager(str(target), aw_home=str(aw_home))
    plan_doc = mgr.plan_embedded_stage_one()
    assert plan_doc["target_backend"] == "companion"


# --------------------------------------------------------------------------------------
# E-02..E-05 / V-02..V-05: two-stage dry run, apply, rollback, resume, and external roots
# --------------------------------------------------------------------------------------


def test_legacy_agents_two_stage_dry_run_id_stability_apply_and_skills_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two-stage dry run & apply on legacy_agents_layout: IDs stable, 0 .agents record .md, skills kept."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    dest = tmp_path / "legacy_agents"
    dest.mkdir()
    repo = migration_corpus.legacy_agents_layout(dest)
    skill_md = repo / ".agents" / "skills" / "demo" / "SKILL.md"
    skill_md.parent.mkdir(parents=True, exist_ok=True)
    skill_md.write_text("# Demo skill\n", encoding="utf-8")
    _git(repo, "add", ".agents/skills")
    _git(repo, "commit", "-q", "-m", "add preserved skill")

    before = _tree_sha256(repo)
    rc_dry, out_dry, _ = _run_cli_inproc(
        repo, ["migrate", "metadata", "--dry-run"], aw_home=aw_home
    )
    assert rc_dry == 0, out_dry
    assert "Layout stage:" in out_dry
    assert "no sidecar (none expected)" in out_dry
    assert _tree_sha256(repo) == before
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""

    rc_json, out_json, _ = _run_cli_inproc(
        repo, ["migrate", "metadata", "--dry-run", "--json"], aw_home=aw_home
    )
    assert rc_json == 0, out_json
    dry_json = json.loads(out_json)
    dry_minted = dict(dry_json["minted_ids"])
    assert len(dry_minted) == 3

    rc_agent, out_agent, _ = _run_cli_inproc(
        repo, ["migrate", "metadata", "--dry-run", "--agent"], aw_home=aw_home
    )
    assert rc_agent == 0, out_agent
    agent_doc = json.loads(out_agent)
    assert agent_doc["outcome"] == "preview"
    ev_text = " ".join(str(ev) for ev in agent_doc["evidence"])
    assert "layout_stage" in ev_text
    assert "census" in ev_text

    applied = m0001_metadata_v2.run(
        repo, apply=True, describer=_stub_describer, commit=True
    )
    assert applied["status"] == "applied"
    assert applied["minted_ids"] == dry_minted
    assert applied["layout_stage"]["status"] == "completed"
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""

    # Zero record .md files remain under .agents/, while .agents/skills/SKILL.md is preserved
    remaining_agents_md = [
        p.relative_to(repo).as_posix()
        for p in (repo / ".agents").rglob("*.md")
        if p.is_file()
    ]
    assert remaining_agents_md == [".agents/skills/demo/SKILL.md"]
    assert skill_md.is_file()

    # Every migrated record has meta/<id6>.jsonl under .aw/records/meta/
    meta_dir = repo / ".aw" / "records" / "meta"
    assert meta_dir.is_dir()
    for id6 in dry_minted.values():
        assert (meta_dir / f"{id6}.jsonl").is_file()
    assert (meta_dir / "qa1z01.jsonl").is_file()
    assert (meta_dir / "qa1z02.jsonl").is_file()


def test_m0001_two_stage_routes_legacy_workflow_artifacts_untracked_and_validates_attention(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two-stage m0001 projects and moves legacy workflow-artifacts to .aw/workflow-artifacts/ untracked."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    dest = tmp_path / "legacy_wa_apply"
    dest.mkdir()
    repo = migration_corpus.legacy_agents_layout(dest)

    # Give the corpus research note a canonical frontmatter status so attention --check
    # validates the entire migrated repo rather than tripping on the pre-existing statusless note.
    survey = repo / ".agents" / "docs" / "research" / "20260708-survey-notes.md"
    survey.write_text(
        "---\nstatus: reference\n---\n" + survey.read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    wa_files = {
        "workflow-artifacts/assess-bugs/20260726-115243/report.md": b"# Assess bugs report\n",
        "workflow-artifacts/plan-review/20260728-090000/review.md": b"# Plan review notes\n",
    }
    for rel, content in wa_files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
    _git(
        repo,
        "add",
        "workflow-artifacts",
        ".agents/docs/research/20260708-survey-notes.md",
    )
    _git(repo, "commit", "-q", "-m", "add tracked legacy workflow-artifacts")

    mgr = layout_migration.MigrationManager(str(repo), aw_home=str(aw_home))
    plan_doc = mgr.plan_embedded_stage_one()
    assert plan_doc["valid"] is True

    scratch = tmp_path / "scratch_wa"
    proj = mgr.project_stage_one_to_scratch(plan_doc, scratch, backfill_ids=False)
    assert proj["status"] == "planned"
    for rel, content in wa_files.items():
        projected = scratch / ".aw" / rel
        assert projected.is_file(), f"Expected scratch artifact at {projected}"
        assert projected.read_bytes() == content
    assert not (scratch / ".aw" / "records" / "assess-bugs").exists()
    assert not (scratch / ".aw" / "records" / "plan-review").exists()

    applied = m0001_metadata_v2.run(
        repo, apply=True, describer=_stub_describer, commit=True
    )
    assert applied["status"] == "applied"
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""
    assert (
        _git(
            repo, "ls-files", "--", ".aw/workflow-artifacts", "workflow-artifacts"
        ).stdout.strip()
        == ""
    )

    ign = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "check-ignore",
            "-v",
            ".aw/workflow-artifacts/assess-bugs/20260726-115243/report.md",
        ],
        env=_clean_git_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert ign.returncode == 0, ign.stderr
    assert ".aw/.gitignore" in ign.stdout

    for rel, content in wa_files.items():
        dst = repo / ".aw" / rel
        assert dst.is_file(), f"Missing migrated artifact {dst}"
        assert dst.read_bytes() == content
    assert not (repo / "workflow-artifacts").exists()
    assert not (repo / ".aw" / "records" / "assess-bugs").exists()
    assert not (repo / ".aw" / "records" / "plan-review").exists()

    att_doc = json.loads(attention.render_json(*attention.scan(repo), repo_root=repo))
    uninventoried = [
        v
        for v in att_doc.get("violations", [])
        if v.get("rule") == "attention.uninventoried-tree"
    ]
    assert uninventoried == [], att_doc
    assert cli.main(["attention", "--check", "--dir", str(repo)]) == 0


def test_m0001_stage2_failure_rollback_restores_workflow_artifacts_and_prunes_aw_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """stage2-failure rollback restores legacy workflow-artifacts/ byte-identically and removes .aw/workflow-artifacts/."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    dest = tmp_path / "legacy_wa_rollback"
    dest.mkdir()
    repo = migration_corpus.legacy_agents_layout(dest)

    wa_files = {
        "workflow-artifacts/assess-bugs/20260726-115243/report.md": b"# Assess bugs report\n",
        "workflow-artifacts/plan-review/20260728-090000/review.md": b"# Plan review notes\n",
    }
    for rel, content in wa_files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
    _git(repo, "add", "workflow-artifacts")
    _git(repo, "commit", "-q", "-m", "add tracked legacy workflow-artifacts")
    before = _tree_sha256(repo)

    with pytest.raises(layout_migration.MigrationError, match="stage2-failure"):
        m0001_metadata_v2.run(
            repo,
            apply=True,
            describer=_stub_describer,
            fault_injection="stage2-failure",
            commit=True,
        )

    for rel, content in wa_files.items():
        assert (repo / rel).read_bytes() == content
    assert not (repo / ".aw" / "workflow-artifacts").exists()
    assert _tree_sha256(repo) == before
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""


# --------------------------------------------------------------------------------------
# IPD 46zov-jok45 (backlog 73juf-yun82): integration lock runs/ info/exclude across backends
# --------------------------------------------------------------------------------------


def test_home_backend_apply_skips_runs_info_exclude_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Home backend (record_git_root(lock_path) is None) writes no runs/ lock-dir entry to repo info/exclude."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = support.clone_template_git_repo(
        tmp_path / "home_exclude_target", with_commit=False
    )
    (repo / ".aw" / "config").mkdir(parents=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"schema_version": 2, "records_backend": "home"}, indent=2) + "\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".aw/config/project.json")
    _git(repo, "commit", "-q", "-m", "init home-backend target")

    home_records = project_context.project_records_dir(repo, aw_home=aw_home)
    (home_records / "plans" / "pending").mkdir(parents=True)
    (
        home_records
        / "plans"
        / "pending"
        / "20260901-zeta-01-hm0002-home-exclude.ipd.md"
    ).write_text(
        "# IPD: Home backend exclude check\n\n"
        "- Date: 2026-09-01\n"
        "- Kind: child\n"
        "- Set: zeta\n"
        "- Order: 01\n"
        "- Status: approved\n"
        "- Id: hm0002\n\n"
        "## Goal\n\n"
        "Verify home backend skips info/exclude for external runs directory.\n",
        encoding="utf-8",
    )

    lock_path = runner_shared.integration_lock_path(repo)
    assert project_context.record_git_root(lock_path) is None

    repo_common = ipd_lifecycle.checkout_git_common_dir(repo)
    assert repo_common is not None
    exclude_path = repo_common / "info" / "exclude"

    applied = m0001_metadata_v2.run(
        repo, apply=True, describer=_stub_describer, commit=True
    )
    assert applied["status"] == "applied"
    exclude_lines = (
        exclude_path.read_text(encoding="utf-8").splitlines()
        if exclude_path.is_file()
        else []
    )
    assert not any("runs" in line for line in exclude_lines), exclude_lines
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""


# --------------------------------------------------------------------------------------
# IPD 57bad-cow21 E-02 / E-03 (V-02 / V-03): switched layout authority & installer backups
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_discover_switched_authority_non_record_agents_assets_vs_remaining_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Switched layout authority skips Stage 1 when .agents/ holds only non-record host assets, and requires it when records remain."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = support.clone_template_git_repo(
        tmp_path / "switched_repo", with_commit=False
    )
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261101-demo-01-sw0001-switched-plan.ipd.md"
    ).write_text(
        "# IPD: Switched plan\n\n- Id: sw0001\n- Status: approved\n- Set: demo\n- Order: 1\n",
        encoding="utf-8",
    )
    (repo / ".aw" / "config").mkdir(parents=True)
    (repo / ".aw" / "config" / "config.json").write_text(
        json.dumps({"records_backend": "repository"}, indent=2) + "\n",
        encoding="utf-8",
    )

    # Plant non-record host assets under .agents/ plus ignored manifests/runtime dirs.
    (repo / ".agents" / "skills" / "demo").mkdir(parents=True)
    (repo / ".agents" / "skills" / "demo" / "SKILL.md").write_text(
        "# Demo skill\n", encoding="utf-8"
    )
    (repo / ".agents" / "README.md").write_text("# Legacy README\n", encoding="utf-8")
    (repo / ".agents" / "AGENTS.md").write_text("# Pointer\n", encoding="utf-8")
    (repo / ".agents" / "workflows").mkdir(parents=True)
    (repo / ".agents" / "workflows" / "index.md").write_text(
        "# Workflows\n", encoding="utf-8"
    )
    (repo / ".agents" / "docs").mkdir(parents=True)
    (repo / ".agents" / "docs" / "README.md").write_text(
        "# Docs README\n", encoding="utf-8"
    )
    (repo / ".agents" / "plans" / "pending").mkdir(parents=True)
    (repo / ".agents" / "plans" / "pending" / ".gitkeep").write_text(
        "", encoding="utf-8"
    )
    (repo / ".agents" / "plans" / "README.md").write_text(
        "# Plans README\n", encoding="utf-8"
    )
    (repo / ".agents" / "plans" / "untracked").mkdir(parents=True)
    (repo / ".agents" / "plans" / "untracked" / "scratch.md").write_text(
        "# Untracked scratch\n", encoding="utf-8"
    )
    _git(repo, "add", ".aw", ".agents")
    _git(repo, "commit", "-q", "-m", "seed repo with non-record .agents assets")

    # Without switch_receipt or switched transaction, layout stage is still needed.
    inv_unswitched = m0001_discover.discover(repo)
    assert inv_unswitched.layout_stage_needed is True

    # Corrupt, non-dict, or authority="legacy" switch receipts must fail closed (never crash).
    receipt = repo / ".aw" / "state" / "durable" / "migrations" / "switch_receipt.json"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    for bad_payload in ("{not-json", "[]", json.dumps({"authority": "legacy"})):
        receipt.write_text(bad_payload, encoding="utf-8")
        inv_bad = m0001_discover.discover(repo)
        assert inv_bad.layout_stage_needed is True

    # Valid switched receipt with zero legacy record trees -> layout_stage_needed is False.
    receipt.write_text(
        json.dumps({"transaction_id": "tx-1", "authority": "switched"}, indent=2),
        encoding="utf-8",
    )
    inv_switched = m0001_discover.discover(repo)
    assert inv_switched.layout_stage_needed is False
    assert (
        inv_switched.layout_stage_reason
        == "layout authority switched and no legacy record trees remain in .agents/"
    )

    # Transaction status in ("switched", "retained", "completed") also clears when receipt absent.
    receipt.unlink()
    tx_file = (
        repo
        / ".aw"
        / "state"
        / "runtime"
        / "transactions"
        / "migration_transaction.json"
    )
    tx_file.parent.mkdir(parents=True, exist_ok=True)
    tx_file.write_text(
        json.dumps({"transaction_id": "tx-2", "status": "completed"}, indent=2),
        encoding="utf-8",
    )
    inv_tx_completed = m0001_discover.discover(repo)
    assert inv_tx_completed.layout_stage_needed is False

    # Adding a real record under .agents/plans/pending/ flips layout_stage_needed back to True.
    rem_plan = (
        repo
        / ".agents"
        / "plans"
        / "pending"
        / "20261102-demo-02-sw0002-remaining.ipd.md"
    )
    rem_plan.write_text(
        "# IPD: Remaining legacy plan\n\n- Id: sw0002\n- Status: approved\n",
        encoding="utf-8",
    )
    inv_remaining = m0001_discover.discover(repo)
    assert inv_remaining.layout_stage_needed is True
    assert "plans" in inv_remaining.layout_stage_reason


def test_installer_backups_excluded_from_map_stage_one_and_scratch_while_agents_state_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`.agent-workflows-installer-backups/` stays valid in inventory with disposition='skip' and never copies to `.aw/state/`."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    dest = tmp_path / "legacy_with_backups"
    dest.mkdir()
    repo = migration_corpus.legacy_agents_layout(dest)

    backup_file = (
        repo
        / ".agent-workflows-installer-backups"
        / "20261101-120000"
        / "AGENTS.md.bak"
    )
    backup_file.parent.mkdir(parents=True, exist_ok=True)
    backup_file.write_text("# Old backup\n", encoding="utf-8")

    agents_state_file = repo / ".agents" / "state" / "prefs.json"
    agents_state_file.parent.mkdir(parents=True, exist_ok=True)
    agents_state_file.write_text('{"keep": true}\n', encoding="utf-8")
    _git(repo, "add", ".agents/state")
    _git(repo, "commit", "-q", "-m", "add legacy agents state")

    # 1. layout_inventory.inventory recognizes installer-backups as valid with disposition="skip".
    roots = layout_inventory._default_roots(repo)
    assert any(label == "installer-backups" for label, _ in roots)
    inv_res = layout_inventory.inventory(repo, roots, False)
    assert inv_res["valid"] is True, inv_res["errors"]
    ib_items = [
        item for item in inv_res["items"] if item["source_root"] == "installer-backups"
    ]
    assert ib_items
    assert all(item["disposition"] == "skip" for item in ib_items)

    # 2. build_migration_map excludes installer-backups while preserving .agents/state/ mapping.
    map_res = layout_inventory.build_migration_map(repo, inv_res)
    assert map_res["valid"] is True, map_res["errors"]
    assert not any(m["source_root"] == "installer-backups" for m in map_res["items"])
    assert not any(
        "AGENTS.md.bak" in m["destination_relpath"] for m in map_res["items"]
    )
    state_maps = [
        m
        for m in map_res["items"]
        if m["source_root"] == "agents" and m["source_relpath"] == "state/prefs.json"
    ]
    assert len(state_maps) == 1
    assert state_maps[0]["disposition"] == "preserve"
    assert state_maps[0]["destination_relpath"] == "state/durable/prefs.json"

    # 3. Stage 1 planning and scratch projection exclude installer-backups completely.
    mgr = layout_migration.MigrationManager(str(repo), aw_home=str(aw_home))
    plan_doc = mgr.plan_embedded_stage_one()
    assert plan_doc["valid"] is True
    assert not any(
        item["source_root"] == "installer-backups"
        for item in plan_doc["inventory"]["items"]
    )
    assert not any(
        m["source_root"] == "installer-backups"
        for m in plan_doc["migration_map"]["items"]
    )
    assert not any(
        ".agent-workflows-installer-backups" in grp for grp in plan_doc["groups"]
    )

    scratch = tmp_path / "scratch_no_backups"
    proj = mgr.project_stage_one_to_scratch(plan_doc, scratch, backfill_ids=False)
    assert proj["status"] == "planned"
    assert (scratch / ".aw" / "state" / "durable" / "prefs.json").is_file()
    assert not list((scratch / ".aw" / "state").rglob("*AGENTS.md.bak*"))

    # 4. Defensive skip: even if an installer-backups mapping is injected into a plan_doc,
    #    _summarize_planned_groups and project_stage_one_to_scratch skip it cleanly.
    synthetic_plan = json.loads(json.dumps(plan_doc))
    synthetic_item_id = "synthetic-installer-backup-file"
    synthetic_plan["inventory"]["items"].append(
        {
            "item_id": synthetic_item_id,
            "source_root": "installer-backups",
            "source_relpath": "20261101-120000/AGENTS.md.bak",
            "repo_relpath": ".agent-workflows-installer-backups/20261101-120000/AGENTS.md.bak",
            "kind": "file",
            "sha256": "deadbeef",
        }
    )
    synthetic_plan["migration_map"]["items"].append(
        {
            "item_id": synthetic_item_id,
            "source_root": "installer-backups",
            "source_relpath": "20261101-120000/AGENTS.md.bak",
            "destination_root_class": "durable_state",
            "destination_relpath": "state/durable/20261101-120000/AGENTS.md.bak",
            "disposition": "preserve",
        }
    )
    planned_cnt, groups = mgr._summarize_planned_groups(synthetic_plan)
    assert planned_cnt == plan_doc["planned_count"]
    assert not any(".agent-workflows-installer-backups" in g for g in groups)

    scratch_def = tmp_path / "scratch_defensive"
    mgr.project_stage_one_to_scratch(synthetic_plan, scratch_def, backfill_ids=False)
    assert not list((scratch_def / ".aw" / "state").rglob("*AGENTS.md.bak*"))


# --------------------------------------------------------------------------------------
# IPD 47rom-jep80 E-04 (V-02 / V-04): dry run removes scratch/, keeps gitignored journal.json
# --------------------------------------------------------------------------------------


def test_m0001_cli_dry_run_removes_scratch_keeps_journal_and_apply_reuses_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`aw migrate metadata --dry-run` deletes scratch/, keeps gitignored journal.json, and apply reuses its minted IDs."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    dest = tmp_path / "legacy_agents_journal"
    dest.mkdir()
    repo = migration_corpus.legacy_agents_layout(dest)
    jdir = repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
    before = _tree_sha256(repo)

    rc, out, err = _run_cli_inproc(
        repo, ["migrate", "metadata", "--dry-run"], aw_home=aw_home
    )
    assert rc == 0, err or out
    assert "zero tracked files were modified" in out
    assert ".aw/state/durable/migrations/m0001/journal.json" in out
    assert "temporary scratch/ removed" in out
    assert str(tmp_path) not in out
    assert _tree_sha256(repo) == before
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""
    assert not (jdir / "scratch").exists()
    journal = json.loads((jdir / "journal.json").read_text(encoding="utf-8"))
    assert journal["status"] == "dry_run"
    dry_minted = dict(journal["minted_ids"])
    assert dry_minted
    check_ignore = subprocess.run(
        ["git", "-C", str(repo), "check-ignore", "-q", str(jdir / "journal.json")],
        env=_clean_git_env(),
    )
    assert check_ignore.returncode == 0

    applied = m0001_metadata_v2.run(
        repo, apply=True, describer=_stub_describer, commit=True
    )
    assert applied["status"] == "applied"
    assert applied["minted_ids"] == dry_minted
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""
