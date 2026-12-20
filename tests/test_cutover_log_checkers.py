"""Core behavioral tests for log-aware specs, releases, spec-link, search, and dep-gate (53fon-jax57)."""

from __future__ import annotations

import argparse
import io
import json
import shutil
import subprocess
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

from agent_workflows import (
    artifact_meta as meta,
    check_engine,
    cli,
    ipd_lint,
    ipd_schema,
    releases,
    runner_shared,
    specs,
)
from agent_workflows.hooks import ipd_dependency_statement_gate as dep_gate
from agent_workflows.migrations.chain import MetadataSchemaError
from agent_workflows.term import Term
from tests import support


def _init_repo(tmp_path: Path, *, name: str = "repo", git: bool = True) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    if git:
        support.clone_template_git_repo(repo, with_commit=False)
        (repo / ".gitignore").write_text(
            ".aw/state/\n.aw/worktrees/\n.aw/runs/\n", encoding="utf-8"
        )
    for sub in (
        "meta",
        "specs",
        "plans/pending",
        "releases",
        "backlog/open",
        "research",
        "prompts/pending",
        "reviews",
    ):
        (repo / ".aw" / "records" / sub).mkdir(parents=True, exist_ok=True)
    return repo


def _git_commit_all(repo: Path, msg: str = "commit") -> None:
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", msg], cwd=repo, check=True)


def _search_json(
    repo: Path, pattern: str, *, full: bool = False, types: list[str] | None = None
) -> tuple[int, dict]:
    buf = io.StringIO()
    ns = argparse.Namespace(
        type=pattern,
        selector=[],
        types=types or [],
        status=[],
        status_not=[],
        full=full,
        line_numbers=False,
        short=False,
        files_only=False,
        paths=False,
        limit=None,
        dir=str(repo),
        json=True,
        agent=False,
    )
    with redirect_stdout(buf):
        rc = cli._run_search(ns, Term(color=False))
    return rc, json.loads(buf.getvalue())


# --------------------------------------------------------------------------------------
# 1. Specs: validation, transition gates, check_engine, runner_shared callers
# --------------------------------------------------------------------------------------


def test_specs_new_check_and_transition_refusals(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
    )
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc_new = specs.run_new(
            SimpleNamespace(
                dir=str(repo),
                title="Token Verification Spec",
                slug="token-verification",
                summary="Verify signed tokens cleanly",
                apply=True,
                json=True,
                agent=False,
            )
        )
    assert rc_new == 0
    new_payload = json.loads(buf.getvalue())
    spec_id = new_payload["data"]["id"]
    spec_path = Path(new_payload["data"]["path"])
    assert spec_path.is_file()

    # aw specs check exits 0 with zero findings
    chk_buf = io.StringIO()
    with redirect_stdout(chk_buf):
        rc_chk = specs.run_check(
            SimpleNamespace(dir=str(repo), path=None, json=True, agent=False)
        )
    assert rc_chk == 0
    chk_payload = json.loads(chk_buf.getvalue())
    assert chk_payload["status"] == "clean"
    assert chk_payload["data"]["checked"] == 1
    assert chk_payload["data"]["violations"] == 0

    # check_engine.check_content(..., "specs") reports no error findings
    ce_drifts = [
        d for d in check_engine.check_content(repo, "specs") if d.severity == "error"
    ]
    assert ce_drifts == []

    # _review_attestation_refusal resolves YAML mirror id6 (refuses without review, passes with review)
    spec_text = spec_path.read_text(encoding="utf-8")
    refusal = specs._review_attestation_refusal(spec_path, spec_text)
    assert refusal is not None
    assert spec_id in refusal

    from agent_workflows import review_findings

    review_file = (
        repo
        / ".aw"
        / "records"
        / "reviews"
        / f"20261125-{spec_id}-01-{spec_id}-token-verification.review.md"
    )
    review_findings.write_review(
        review_file,
        subject_id=spec_id,
        subject_type="spec",
        reviewed_at="2026-11-25",
        reviewer="test-reviewer",
        verdict="APPROVE",
        rounds=[
            review_findings.Round(
                number=1,
                findings=[],
                decisions=[],
            )
        ],
    )
    assert specs._review_attestation_refusal(spec_path, spec_text) is None

    # _deferred_ids_refusal resolves YAML mirror id6
    deferred_text = spec_text + "\n- **R-1** [Deferred] Deferred requirement.\n"
    def_refusal = specs._deferred_ids_refusal(spec_path, deferred_text)
    assert def_refusal is not None
    assert spec_id in def_refusal
    assert "R-1" in def_refusal
    assert specs._deferred_ids_refusal(spec_path, spec_text) is None


@pytest.mark.core
def test_specs_validate_negatives_legacy_parity_and_no_index_db(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, git=False)
    ctx = meta.legacy_context(repo)

    # 1. Deferred missing gate + invalid priority + invalid work_kind
    meta.create(
        "sp0001",
        "spec",
        {
            "status": "deferred",
            "title": "Bad Spec",
            "priority": "urgent",
            "work_kind": "unknown-kind",
        },
        "# Spec: Bad Spec\n",
        destination="specs/20261125-sp0001-01-sp0001-bad.spec.md",
        project_context=ctx,
    )
    sp1 = repo / ".aw" / "records" / "specs" / "20261125-sp0001-01-sp0001-bad.spec.md"

    # Remove .aw/state completely to prove read-only validate_spec does NOT create index.db
    state_dir = repo / ".aw" / "state"
    if state_dir.exists():
        shutil.rmtree(state_dir)

    rules = {
        d.rule
        for d in specs.validate_spec(
            sp1, sp1.read_text(encoding="utf-8"), repo_root=repo
        )
    }
    assert "attention.gate-missing" in rules
    assert "spec.priority-invalid" in rules
    assert "spec.work-kind-invalid" in rules
    assert not (state_dir / "index.db").exists()

    # 2. Empty history on explicit state
    st_empty = meta.State(id6="sp0001", type="spec", status="draft", fields={})
    d_empty = specs.validate_spec(
        sp1,
        meta.render_in_file_mirror("sp0001", "spec", "draft") + "# Spec\n",
        state=st_empty,
        has_history=False,
    )
    assert [d.rule for d in d_empty] == ["attention.history-missing"]

    # 3. YAML mirror id / status mismatch and malformed mirror
    mirror_bad_status = (
        meta.render_in_file_mirror("sp0001", "spec", "approved") + "# Spec\n"
    )
    d_mismatch = specs.validate_spec(
        sp1,
        mirror_bad_status,
        state=meta.State(id6="sp0001", type="spec", status="draft", fields={}),
        has_history=True,
    )
    assert "attention.unknown-status" in [d.rule for d in d_mismatch]

    mirror_bad_id = meta.render_in_file_mirror("sp9999", "spec", "draft") + "# Spec\n"
    d_id_mis = specs.validate_spec(
        sp1,
        mirror_bad_id,
        state=meta.State(id6="sp0001", type="spec", status="draft", fields={}),
        has_history=True,
    )
    assert "attention.missing-status" in [d.rule for d in d_id_mis]

    d_mal_mirror = specs.validate_spec(
        sp1,
        "---\nid: sp0001\n---\n# Spec\n",
        state=meta.State(id6="sp0001", type="spec", status="draft", fields={}),
        has_history=True,
    )
    assert "attention.missing-status" in [d.rule for d in d_mal_mirror]

    # 4. Corrupt companion log fails closed with attention.unreadable
    (repo / ".aw" / "records" / "meta" / "cor001.jsonl").write_text(
        "{corrupt json\n", encoding="utf-8"
    )
    sp_cor = (
        repo / ".aw" / "records" / "specs" / "20261125-cor001-01-cor001-cor.spec.md"
    )
    sp_cor.write_text(
        meta.render_in_file_mirror("cor001", "spec", "draft") + "# Spec: Corrupt\n",
        encoding="utf-8",
    )
    d_cor = specs.validate_spec(
        sp_cor, sp_cor.read_text(encoding="utf-8"), repo_root=repo
    )
    assert [d.rule for d in d_cor] == ["attention.unreadable"]
    assert not (state_dir / "index.db").exists()

    # 5. MetadataSchemaError propagates untouched
    with mock.patch.object(
        meta, "read", side_effect=MetadataSchemaError("schema-2 required")
    ):
        with pytest.raises(MetadataSchemaError):
            specs.validate_spec(sp1, sp1.read_text(encoding="utf-8"), repo_root=repo)

    # 6. Legacy bullet-format parity
    legacy_ok = (
        "# Legacy Spec\n\n"
        "- Id: leg001\n"
        "- Status: draft\n\n"
        "## Workflow history\n\n"
        "- 2026-11-25 draft (test): created\n"
    )
    assert specs.validate_spec(Path("specs/leg001.spec.md"), legacy_ok) == []


def test_runner_shared_spec_review_lane_and_freeze_cache(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)

    # Create valid log-backed spec on main
    rel_spec = ".aw/records/specs/20261125-sp1001-01-sp1001-good.spec.md"
    meta.create(
        "sp1001",
        "spec",
        {"status": "draft", "title": "Good Spec"},
        "# Spec: Good Spec\n",
        destination="specs/20261125-sp1001-01-sp1001-good.spec.md",
        project_context=ctx,
    )
    _git_commit_all(repo, "add valid spec")

    # 1. check_review_lane_artifacts with worktree path
    wt_handle = SimpleNamespace(path=str(repo), branch="main")
    ok, msg = runner_shared.check_review_lane_artifacts(repo, wt_handle, [rel_spec])
    assert ok is True, msg

    # 2. check_review_lane_artifacts with branch-only (wt_path=None)
    br_handle = SimpleNamespace(path=None, branch="main")
    ok_br, msg_br = runner_shared.check_review_lane_artifacts(
        repo, br_handle, [rel_spec]
    )
    assert ok_br is True, msg_br

    # Branch-only invalid spec (deferred without gate) on a feature branch
    subprocess.run(
        ["git", "checkout", "-q", "-b", "bad-spec-lane"], cwd=repo, check=True
    )
    meta.append(
        "sp1001",
        [
            {
                "op": "transition",
                "from": "draft",
                "to": "deferred",
                "message": "defer without gate",
            }
        ],
        project_context=ctx,
    )
    _git_commit_all(repo, "bad deferred spec")
    subprocess.run(["git", "checkout", "-q", "main"], cwd=repo, check=True)

    bad_br_handle = SimpleNamespace(path=None, branch="bad-spec-lane")
    ok_bad, msg_bad = runner_shared.check_review_lane_artifacts(
        repo, bad_br_handle, [rel_spec]
    )
    assert ok_bad is False
    assert "attention.gate-missing" in msg_bad

    # 3. enforce_freeze_time_refusal cache invalidation when meta/<id6>.jsonl changes or is deleted
    runner_shared._FREEZE_GATE_CACHE.clear()
    spec_abs = repo / rel_spec
    log_path = repo / ".aw" / "records" / "meta" / "sp1001.jsonl"
    orig_log = log_path.read_bytes()

    queue = [
        {
            "id6": "sp1001",
            "artifact_type": "spec",
            "initial_status": "draft",
            "action": "review",
            "configured_file": rel_spec,
            "dependencies": [],
        }
    ]
    # Valid log -> passes
    runner_shared.enforce_freeze_time_refusal(queue, repo=repo, color=False)

    # Modify meta/<id6>.jsonl to invalid priority without touching .spec.md bytes -> must fail (no stale cache hit)
    meta.append(
        "sp1001",
        [{"op": "set", "fields": {"priority": "bogus-priority"}}],
        project_context=ctx,
    )
    with pytest.raises(runner_shared.DriverError) as exc_mod:
        runner_shared.enforce_freeze_time_refusal(queue, repo=repo, color=False)
    assert "spec.priority-invalid" in str(exc_mod.value)

    # Delete meta/<id6>.jsonl -> must fail closed (no stale cache hit)
    log_path.unlink()
    with pytest.raises(runner_shared.DriverError) as exc_del:
        runner_shared.enforce_freeze_time_refusal(queue, repo=repo, color=False)
    assert "attention.missing-status" in str(
        exc_del.value
    ) or "attention.history-missing" in str(exc_del.value)

    # Restore valid meta/<id6>.jsonl -> passes again
    log_path.write_bytes(orig_log)
    runner_shared.enforce_freeze_time_refusal(queue, repo=repo, color=False)
    assert spec_abs.is_file()


# --------------------------------------------------------------------------------------
# 2. Releases: validation, parsing, resolution, listing, link/gate checks, run_new
# --------------------------------------------------------------------------------------


def test_releases_crud_validation_resolution_and_dry_run(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)

    # aw releases new dry-run (--json) populates version, status, summary, history
    dry_buf = io.StringIO()
    with redirect_stdout(dry_buf):
        rc_dry = releases.run_new(
            SimpleNamespace(
                dir=str(repo),
                version="4.1.0",
                summary="Cutover dry run preview",
                status="planned",
                apply=False,
                json=True,
                agent=False,
            )
        )
    assert rc_dry == 0
    dry_rel = json.loads(dry_buf.getvalue())["data"]["release"]
    assert dry_rel["version"] == "4.1.0"
    assert dry_rel["status"] == "planned"
    assert dry_rel["summary"] == "Cutover dry run preview"
    assert len(dry_rel["history"]) >= 1
    assert releases.list_releases(repo) == []

    # aw releases new --apply (--json) writes log-backed release and populates fields
    app_buf = io.StringIO()
    with redirect_stdout(app_buf):
        rc_app = releases.run_new(
            SimpleNamespace(
                dir=str(repo),
                version="4.1.0",
                summary="Cutover applied release",
                status="planned",
                apply=True,
                json=True,
                agent=False,
            )
        )
    assert rc_app == 0
    app_rel = json.loads(app_buf.getvalue())["data"]["release"]
    rel_id = app_rel["id"]
    rel_path = repo / app_rel["path"]
    assert app_rel["version"] == "4.1.0"
    assert app_rel["status"] == "planned"
    assert len(app_rel["history"]) >= 1

    # Readers and validators on log-backed release
    rel_text = rel_path.read_text(encoding="utf-8")
    assert releases.validate_release(rel_path, rel_text, repo_root=repo) == []
    assert check_engine.check_content(repo, "releases") == []

    parsed = releases.parse_release(rel_path, rel_text, repo_root=repo)
    assert parsed.id6 == rel_id
    assert parsed.version == "4.1.0"
    assert parsed.status == "planned"
    assert parsed.summary == "Cutover applied release"
    assert len(parsed.history) >= 1

    assert releases.resolve_release(repo, "4.1.0") == rel_path
    assert releases.resolve_release(repo, "v4.1.0") == rel_path
    assert releases.resolve_release(repo, rel_id) == rel_path
    assert releases.resolve_release(repo, "next") == rel_path
    assert releases.describe_planned_release(repo) == (rel_id, "4.1.0")
    assert [r.version for r in releases.list_releases(repo)] == ["4.1.0"]
    got = releases.get_release(repo, "4.1.0")
    assert got is not None and got.id6 == rel_id

    # create_release helper directly (second shipped release)
    rel2 = releases.create_release(
        repo, "4.0.0", "Prior shipped release", status="shipped"
    )
    assert (
        releases.validate_release(
            rel2, rel2.read_text(encoding="utf-8"), repo_root=repo
        )
        == []
    )
    assert releases.resolve_release(repo, "4.0.0") == rel2
    assert len(releases.list_releases(repo)) == 2

    # Negative release validation: missing version, mirror mismatch, corrupt log
    ctx = meta.legacy_context(repo)
    meta.create(
        "relbad",
        "release",
        {"status": "planned"},
        "# Release: Missing Version\n",
        destination="releases/20261125-relbad-01-relbad-missing-ver.release.md",
        project_context=ctx,
    )
    bad_p = (
        repo
        / ".aw"
        / "records"
        / "releases"
        / "20261125-relbad-01-relbad-missing-ver.release.md"
    )
    assert [
        d.rule
        for d in releases.validate_release(
            bad_p, bad_p.read_text(encoding="utf-8"), repo_root=repo
        )
    ] == ["release.version-missing"]
    assert "release.version-missing" in [
        d.rule for d in check_engine.check_content(repo, "releases")
    ]

    # Mirror status contradiction
    d_mir = releases.validate_release(
        rel_path,
        meta.render_in_file_mirror(rel_id, "release", "shipped") + "# Release\n",
        repo_root=repo,
    )
    assert "release.status-invalid" in [d.rule for d in d_mir]

    # Corrupt log fails closed
    (repo / ".aw" / "records" / "meta" / "relcor.jsonl").write_text(
        "{not-json\n", encoding="utf-8"
    )
    cor_p = (
        repo
        / ".aw"
        / "records"
        / "releases"
        / "20261125-relcor-01-relcor-corrupt.release.md"
    )
    cor_p.write_text(
        meta.render_in_file_mirror("relcor", "release", "planned") + "# Release\n",
        encoding="utf-8",
    )
    assert [
        d.rule
        for d in releases.validate_release(
            cor_p, cor_p.read_text(encoding="utf-8"), repo_root=repo
        )
    ] == ["release.id-missing"]


def test_releases_links_graduated_to_sentinels_and_blockers(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)

    rel_path = releases.create_release(repo, "5.0.0", "Release 5.0.0", status="planned")
    assert rel_path.is_file()

    # Log-format backlog item: valid + graduated_to with valid, repeated, dangling, and malformed entries
    meta.create(
        "bk1001",
        "backlog",
        {
            "status": "open",
            "set": "corefix",
            "priority": "high",
            "work_kind": "bug",
            "short_description": "Release blocker backlog",
            "blocks_release": "next",
            "graduated_to": ["corefix", "corefix", "missing-set", "BAD SET"],
        },
        "# Backlog: Release blocker\n",
        destination="backlog/open/20261125-corefix-01-bk1001-blocker.backlog.md",
        project_context=ctx,
    )

    # Log-format plans: one valid from_backlog + blocks_release=next, one dangling, one malformed, one dangling blocks_release
    meta.create(
        "pl1001",
        "ipd",
        {
            "status": "draft",
            "set": "corefix",
            "from_backlog": "bk1001",
            "blocks_release": "next",
        },
        "# IPD: Valid link\n",
        destination="plans/pending/20261125-corefix-01-pl1001-valid.ipd.md",
        project_context=ctx,
    )
    meta.create(
        "pl1002",
        "ipd",
        {
            "status": "draft",
            "set": "corefix",
            "from_backlog": "zz9999",
            "blocks_release": "9.9.9",
        },
        "# IPD: Dangling links\n",
        destination="plans/pending/20261125-corefix-02-pl1002-dangling.ipd.md",
        project_context=ctx,
    )
    meta.create(
        "pl1003",
        "ipd",
        {
            "status": "draft",
            "set": "corefix",
            "from_backlog": "bk1001, not-an-id",
        },
        "# IPD: Malformed from-backlog\n",
        destination="plans/pending/20261125-corefix-03-pl1003-malformed.ipd.md",
        project_context=ctx,
    )

    # check_from_backlog detects malformed and dangling, accepts valid bk1001
    fb_drifts = releases.check_from_backlog(repo)
    assert sorted(d.rule for d in fb_drifts) == [
        "check.from-backlog-dangling",
        "check.from-backlog-malformed",
    ]

    # build_plan_setid_index populates log-format plan setids, so check_graduated_to works WITHOUT plan_setids override
    plan_setids = check_engine.build_plan_setid_index(repo)
    assert "corefix" in plan_setids
    gt_drifts = releases.check_graduated_to(repo)
    assert sorted(d.rule for d in gt_drifts) == [
        "check.graduated-to-dangling",
        "check.graduated-to-malformed",
        "check.graduated-to-repeated",
    ]

    # count_blocks_release_sentinel, check_blocks_release, _declared_blocks_release, get_release_blockers
    assert releases.count_blocks_release_sentinel(repo) == 2
    br_drifts = releases.check_blocks_release(repo)
    assert [d.rule for d in br_drifts] == ["check.blocks-release-dangling"]
    assert (
        releases._declared_blocks_release(
            repo,
            ".aw/records/backlog/open/20261125-corefix-01-bk1001-blocker.backlog.md",
        )
        == "next"
    )
    blockers = releases.get_release_blockers(repo, "next")
    blocker_ids = {b["id"] for b in blockers}
    assert "bk1001" in blocker_ids
    assert "pl1001" in blocker_ids


# --------------------------------------------------------------------------------------
# 3. Spec-link checks: parse_cited_spec_ids and check_plan_spec_link_missing
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_parse_cited_spec_ids_and_plan_spec_link_missing_log_format(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)

    # Pure function unit checks: ## Concern, ## Scope, fenced code blocks ignored, list scope_paths
    plan_md = (
        "---\nid: pl2001\nstatus: draft\n---\n"
        "# IPD: Log Plan\n\n"
        "## Concern\n\n"
        "Implements spec sp2001.\n\n"
        "```text\n"
        "Example only: sp9999\n"
        "```\n\n"
        "## Scope\n\n"
        "Aligns with sp2002.\n\n"
        "## Notes\n\n"
        "Mentions sp8888 outside concern/scope.\n"
    )
    st_with_sp = meta.State(
        id6="pl2001",
        type="ipd",
        status="draft",
        fields={
            "scope_paths": [".aw/records/specs/20261125-sp2003-01-sp2003-third.spec.md"]
        },
    )
    cited = check_engine.parse_cited_spec_ids(
        plan_md, {"sp2001", "sp2002", "sp2003", "sp8888", "sp9999"}, state=st_with_sp
    )
    assert cited == ["sp2001", "sp2002", "sp2003"]

    # End-to-end check_plan_spec_link_missing on log-format plans
    spec_rel = ".aw/records/specs/20261125-sp2001-01-sp2001-auth.spec.md"
    meta.create(
        "sp2001",
        "spec",
        {"status": "approved", "title": "Auth Spec"},
        "# Spec: Auth Spec\n",
        destination="specs/20261125-sp2001-01-sp2001-auth.spec.md",
        project_context=ctx,
    )
    # Plan A: cites sp2001 in ## Concern without from_spec -> flagged
    meta.create(
        "pl2001",
        "ipd",
        {"status": "draft", "set": "auth", "scope_paths": ["src/auth.py"]},
        "# IPD: Unlinked\n\n## Concern\n\nImplements sp2001.\n",
        destination="plans/pending/20261125-auth-01-pl2001-unlinked.ipd.md",
        project_context=ctx,
    )
    # Plan B: cites sp2001 in ## Concern, exempt because list-valued scope_paths edits the spec file
    meta.create(
        "pl2002",
        "ipd",
        {"status": "draft", "set": "auth", "scope_paths": [spec_rel]},
        "# IPD: Edits Spec\n\n## Concern\n\nUpdates sp2001 wording.\n",
        destination="plans/pending/20261125-auth-02-pl2002-edits.ipd.md",
        project_context=ctx,
    )
    # Plan C: cites sp2001 in ## Scope and carries from_spec=sp2001 -> clean
    meta.create(
        "pl2003",
        "ipd",
        {
            "status": "draft",
            "set": "auth",
            "from_spec": "sp2001",
            "scope_paths": ["src/other.py"],
        },
        "# IPD: Linked\n\n## Scope\n\nCovers sp2001.\n",
        destination="plans/pending/20261125-auth-03-pl2003-linked.ipd.md",
        project_context=ctx,
    )

    drifts = check_engine.check_plan_spec_link_missing(repo)
    assert [Path(d.location).name for d in drifts] == [
        "20261125-auth-01-pl2001-unlinked.ipd.md"
    ]
    assert [d.rule for d in drifts] == ["check.plan-spec-link-missing"]


# --------------------------------------------------------------------------------------
# 4. aw search: banner-preceded H1 + log-stored metadata in default and --full modes
# --------------------------------------------------------------------------------------


def test_aw_search_banner_h1_and_log_metadata_superset(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)

    fixtures = [
        (
            "pl3001",
            "ipd",
            {
                "status": "draft",
                "set": "srchplan",
                "title": "PlanMetaTitleTok",
                "short_description": "PlanMetaDescTok",
            },
            "# IPD: PlanBannerH1Tok\n\n## Body\n\nPlanBodyOnlyTok\n",
            "plans/pending/20261125-srchplan-01-pl3001-p.ipd.md",
        ),
        (
            "sp3001",
            "spec",
            {
                "status": "draft",
                "title": "SpecMetaTitleTok",
                "short_description": "SpecMetaDescTok",
            },
            "# Spec: SpecBannerH1Tok\n\n## Body\n\nSpecBodyOnlyTok\n",
            "specs/20261125-sp3001-01-sp3001-s.spec.md",
        ),
        (
            "bk3001",
            "backlog",
            {
                "status": "open",
                "set": "srchbk",
                "priority": "medium",
                "work_kind": "chore",
                "short_description": "BacklogMetaSummaryTok",
            },
            "# Backlog: BacklogBannerH1Tok\n\n## Details\n\nBacklogBodyOnlyTok\n",
            "backlog/open/20261125-srchbk-01-bk3001-b.backlog.md",
        ),
        (
            "rs3001",
            "research",
            {
                "status": "reference",
                "title": "ResearchMetaTitleTok",
                "short_description": "ResearchMetaSummaryTok",
            },
            "# Research: ResearchBannerH1Tok\n\n## Findings\n\nResearchBodyOnlyTok\n",
            "research/20261125-rs3001-01-rs3001-r.research.md",
        ),
        (
            "pr3001",
            "prompt",
            {
                "status": "pending",
                "title": "PromptMetaTitleTok",
                "short_description": "PromptMetaSummaryTok",
            },
            "# Prompt: PromptBannerH1Tok\n\n## Instructions\n\nPromptBodyOnlyTok\n",
            "prompts/pending/20261125-pr3001-01-pr3001-pr.prompt.md",
        ),
    ]
    for id6, atype, fields, body, dest in fixtures:
        meta.create(id6, atype, fields, body, destination=dest, project_context=ctx)

    # Every banner-preceded H1 and log-stored metadata token matches in default mode AND --full mode
    for token in (
        "PlanBannerH1Tok",
        "PlanMetaTitleTok",
        "PlanMetaDescTok",
        "SpecBannerH1Tok",
        "SpecMetaTitleTok",
        "SpecMetaDescTok",
        "BacklogBannerH1Tok",
        "BacklogMetaSummaryTok",
        "ResearchBannerH1Tok",
        "ResearchMetaTitleTok",
        "ResearchMetaSummaryTok",
        "PromptBannerH1Tok",
        "PromptMetaTitleTok",
        "PromptMetaSummaryTok",
    ):
        rc_def, data_def = _search_json(repo, token, full=False)
        assert rc_def == 0, f"default search missed {token}"
        assert data_def["data"]["hits"] >= 1
        rc_full, data_full = _search_json(repo, token, full=True)
        assert rc_full == 0, f"--full search missed {token}"
        assert set(data_def["data"]["files"]).issubset(set(data_full["data"]["files"]))

    # Body-only tokens are excluded in default mode and matched in --full mode
    for body_tok in (
        "PlanBodyOnlyTok",
        "SpecBodyOnlyTok",
        "BacklogBodyOnlyTok",
        "ResearchBodyOnlyTok",
        "PromptBodyOnlyTok",
    ):
        rc_def, data_def = _search_json(repo, body_tok, full=False)
        assert rc_def == 1, f"default search unexpectedly matched body token {body_tok}"
        assert data_def["data"]["hits"] == 0
        rc_full, data_full = _search_json(repo, body_tok, full=True)
        assert rc_full == 0, f"--full search missed body token {body_tok}"
        assert data_full["data"]["hits"] == 1

    # Searching an id6 already present in the YAML mirror does not emit a duplicate line: 0 match
    rc_id, data_id = _search_json(repo, "pl3001", full=False)
    assert rc_id == 0
    lines_for_pl = [
        m["line"] for m in data_id["data"]["matches"] if "pl3001" in m["path"]
    ]
    assert 0 not in lines_for_pl


# --------------------------------------------------------------------------------------
# 5. Consolidated check_engine log-dep & dep-gate hook tests (from test_cutover_log_check_engine_and_dep_hook)
# --------------------------------------------------------------------------------------


def _dep_git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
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
    return proc


def _minimal_plan_body(title: str = "Sample Plan") -> str:
    return (
        f"# IPD: {title}\n\n"
        "## Goal\n\n"
        "Deliver the sample change cleanly.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 Perform sample change.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: sample change complete.\n"
        "  - Execution state: pending\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: paste sample check output.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n"
    )


def _create_log_plan(
    repo: Path,
    *,
    id6: str,
    rel_dest: str,
    status: str = "draft",
    set_val: str = "demo",
    order: int = 1,
    item_dependencies: str | None = "none",
    ctx=None,
) -> Path:
    use_ctx = ctx or meta.legacy_context(repo)
    fields: dict = {
        "title": f"Plan {id6}",
        "plan_role": "child",
        "status": status,
        "set": set_val,
        "order": order,
        "scope_paths": ["x.py"],
        "priority": "medium",
        "work_kind": "bug",
    }
    if item_dependencies is not None:
        fields["item_dependencies"] = item_dependencies
    meta.create(
        id6,
        "ipd",
        fields,
        _minimal_plan_body(f"Plan {id6}"),
        destination=rel_dest,
        project_context=use_ctx,
    )
    return Path(use_ctx.logical_roots["records"]) / rel_dest


def _write_corrupt_ipd_log(
    repo: Path, id6: str, rel_md: str, dep_value: str
) -> tuple[Path, Path]:
    md_path = repo / ".aw" / "records" / rel_md
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(
        meta.render_in_file_mirror(id6, "ipd", "draft")
        + _minimal_plan_body(f"Corrupt {id6}"),
        encoding="utf-8",
    )
    log_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    ev = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-11-27T12:00:00Z",
        "actor": {"tool": "aw test"},
        "op": "create",
        "path": rel_md,
        "fields": {
            "id": id6,
            "type": "ipd",
            "plan_role": "child",
            "status": "draft",
            "set": "demo",
            "order": 1,
            "item_dependencies": dep_value,
        },
    }
    log_path.write_text(meta.encode_event(ev), encoding="utf-8")
    return md_path, log_path


def test_ipd_lint_and_evaluate_ipd_dependencies_read_log_deps_when_plans_passed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    repo = _init_repo(tmp_path, name="dep_eval_repo", git=False)
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps(
            {"metadata_schema": 2, "cutovers": {"dependency_schema": "2026-08-25"}},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    ctx = meta.legacy_context(repo)

    _create_log_plan(
        repo,
        id6="sib111",
        rel_dest="plans/pending/20261127-demo-01-sib111-sibling.ipd.md",
        status="approved",
        set_val="demo",
        order=1,
        item_dependencies="none",
        ctx=ctx,
    )
    valid_plan = _create_log_plan(
        repo,
        id6="val222",
        rel_dest="plans/pending/20261127-demo-02-val222-valid-dep.ipd.md",
        status="to-review",
        set_val="demo",
        order=2,
        item_dependencies="executed:sib111",
        ctx=ctx,
    )
    dangling_plan = _create_log_plan(
        repo,
        id6="dng333",
        rel_dest="plans/pending/20261127-demo-03-dng333-dangling-dep.ipd.md",
        status="to-review",
        set_val="demo",
        order=3,
        item_dependencies="executed:zzzzzz",
        ctx=ctx,
    )
    self_edge_plan = _create_log_plan(
        repo,
        id6="slf444",
        rel_dest="plans/pending/20261127-demo-04-slf444-self-dep.ipd.md",
        status="to-review",
        set_val="demo",
        order=4,
        item_dependencies="executed:slf444",
        ctx=ctx,
    )
    missing_dep_plan = _create_log_plan(
        repo,
        id6="mis555",
        rel_dest="plans/pending/20261127-demo-05-mis555-missing-dep.ipd.md",
        status="to-review",
        set_val="demo",
        order=5,
        item_dependencies=None,
        ctx=ctx,
    )

    valid_res = ipd_lint.lint_file(valid_plan, checkpoint="review-finalize")
    assert all(
        d.code != ipd_schema.RULE_IPD_DEP_DANGLING for d in valid_res.diagnostics
    ), valid_res.diagnostics

    dangling_res = ipd_lint.lint_file(dangling_plan, checkpoint="review-finalize")
    assert any(
        d.code == ipd_schema.RULE_IPD_DEP_DANGLING for d in dangling_res.diagnostics
    ), dangling_res.diagnostics

    direct_dangling = check_engine.evaluate_ipd_dependencies(
        repo,
        phase="pre-execution",
        plans=[(dangling_plan, dangling_plan.read_text(encoding="utf-8"))],
    )
    assert [d.rule for d in direct_dangling] == [ipd_schema.RULE_IPD_DEP_DANGLING]
    assert "zzzzzz" in direct_dangling[0].detail

    direct_self_malformed = check_engine.evaluate_ipd_dependencies(
        repo,
        phase="pre-execution",
        plans=[(self_edge_plan, self_edge_plan.read_text(encoding="utf-8"))],
    )
    malformed_hits = [
        d for d in direct_self_malformed if d.rule == ipd_schema.RULE_IPD_DEP_MALFORMED
    ]
    assert len(malformed_hits) == 1, direct_self_malformed
    assert "slf444" in malformed_hits[0].detail

    inline_malformed_text = (
        "# IPD: Inline Malformed\n\n"
        "- Date: 2026-11-27\n"
        "- Status: to-review\n"
        "- Set: demo\n"
        "- Order: 6\n"
        "- Id: inl666\n"
        "- Item-Dependencies: not-a-valid-edge\n"
    )
    direct_inline_malformed = check_engine.evaluate_ipd_dependencies(
        repo,
        phase="pre-execution",
        plans=[(valid_plan, inline_malformed_text)],
    )
    assert [d.rule for d in direct_inline_malformed] == [
        ipd_schema.RULE_IPD_DEP_MALFORMED
    ]

    direct_missing = check_engine.evaluate_ipd_dependencies(
        repo,
        phase="pre-execution",
        plans=[(missing_dep_plan, missing_dep_plan.read_text(encoding="utf-8"))],
    )
    assert [d.rule for d in direct_missing] == [ipd_schema.RULE_IPD_DEP_MISSING]


def test_dep_gate_refuses_corrupt_staged_meta_log_deduplicated_and_allows_valid_commits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    repo = _init_repo(tmp_path, name="dep_gate_repo", git=True)
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps({"metadata_schema": 2}, indent=2) + "\n", encoding="utf-8"
    )
    (repo / "README.md").write_text("fixture\n", encoding="utf-8")
    _git_commit_all(repo, "init")
    ctx = meta.legacy_context(repo)

    rel_md = "plans/pending/20261127-demo-01-cor111-corrupt.ipd.md"
    md_path, log_path = _write_corrupt_ipd_log(
        repo, "cor111", rel_md, "executed:cor111, executed:cor111"
    )
    _dep_git(
        repo,
        "add",
        "--",
        str(md_path.relative_to(repo)),
        str(log_path.relative_to(repo)),
    )
    rc_both, msgs_both = dep_gate.check(repo)
    assert rc_both == 1
    assert len(msgs_both) == 1, msgs_both
    assert ipd_schema.RULE_IPD_DEP_MALFORMED in msgs_both[0]
    assert "cor111" in msgs_both[0]

    _dep_git(repo, "reset", "-q", "HEAD", "--", str(md_path.relative_to(repo)))
    rc_log_only, msgs_log_only = dep_gate.check(repo)
    assert rc_log_only == 1
    assert len(msgs_log_only) == 1, msgs_log_only
    assert ipd_schema.RULE_IPD_DEP_MALFORMED in msgs_log_only[0]
    assert "cor111" in msgs_log_only[0]

    _dep_git(repo, "reset", "-q")
    unparseable_log = repo / ".aw" / "records" / "meta" / "bad222.jsonl"
    unparseable_log.write_text("{not valid json\n", encoding="utf-8")
    _dep_git(repo, "add", "--", str(unparseable_log.relative_to(repo)))
    rc_unp, msgs_unp = dep_gate.check(repo)
    assert rc_unp == 1
    assert len(msgs_unp) == 1, msgs_unp
    assert ipd_schema.RULE_IPD_DEP_MALFORMED in msgs_unp[0]
    assert "bad222.jsonl" in msgs_unp[0]

    _dep_git(repo, "reset", "-q")
    spec_log = repo / ".aw" / "records" / "meta" / "spc333.jsonl"
    spec_log.write_text(
        meta.encode_event(
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-11-27T12:00:00Z",
                "actor": {"tool": "aw test"},
                "op": "create",
                "path": "specs/draft/20261127-demo-01-spc333-spec.spec.md",
                "fields": {"id": "spc333", "type": "spec", "status": "draft"},
            }
        )
        + "{broken second line\n",
        encoding="utf-8",
    )
    unrelated = repo / "notes.txt"
    unrelated.write_text("hello\n", encoding="utf-8")
    _dep_git(
        repo,
        "add",
        "--",
        str(spec_log.relative_to(repo)),
        str(unrelated.relative_to(repo)),
    )
    rc_non_ipd, msgs_non_ipd = dep_gate.check(repo)
    assert rc_non_ipd == 0
    assert msgs_non_ipd == []

    _dep_git(repo, "reset", "-q")
    valid_md = _create_log_plan(
        repo,
        id6="ok0111",
        rel_dest="plans/pending/20261127-demo-02-ok0111-valid.ipd.md",
        status="draft",
        set_val="demo",
        order=2,
        item_dependencies="none",
        ctx=ctx,
    )
    valid_log = repo / ".aw" / "records" / "meta" / "ok0111.jsonl"
    _dep_git(
        repo,
        "add",
        "--",
        str(valid_md.relative_to(repo)),
        str(valid_log.relative_to(repo)),
    )
    rc_ok, msgs_ok = dep_gate.check(repo)
    assert rc_ok == 0
    assert msgs_ok == []
