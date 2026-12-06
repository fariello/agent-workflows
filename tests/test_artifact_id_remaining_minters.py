"""Behavioral core tests for remaining artifact minters, rename mnemonics, and check.setid-mnemonic.

Covers spec ``76yeh-wib20`` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, and AC-5 across:
- ``agent_workflows.releases`` (``plan_release``, ``create_release``, ``run_new``)
- ``agent_workflows.prompts`` (``_resolve_set_id``, ``run_new``)
- ``agent_workflows.research_cmd`` (``plan_new``, ``plan_new_comparison``, ``run_new``, ``run_new_comparison``)
- ``agent_workflows.set_records`` (``write_walkthrough``, ``new_walkthrough``, ``promote_question_to_backlog``)
- ``agent_workflows.ipd_authoring`` (``backfill_plan_ids``, ``_backfill_id``, ``run_sync``)
- ``agent_workflows.artifact_rename`` (``compute_target_name``, ``run_rename_generic``, ``run_group_generic``)
- ``agent_workflows.check_engine`` (``RULE_SPECS["check.setid-mnemonic"]``, ``check_setid_mnemonic``, full sweep)
"""

from __future__ import annotations

import argparse
import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, Optional

import pytest

from agent_workflows import (
    artifact_core,
    artifact_meta,
    artifact_naming,
    artifact_rename,
    check_engine,
    cli,
    ipd_authoring,
    ipd_lifecycle,
    platform_lock,
    releases,
    research_contract,
    set_records,
)

pytestmark = pytest.mark.core


def _init_repo(
    tmp_path: Path,
    *,
    name: str = "repo",
    issuance_mode: Optional[str] = None,
    cutovers: Optional[Dict[str, str]] = None,
    git: bool = False,
) -> Path:
    repo = tmp_path / name
    for sub in (
        ".aw/config",
        ".aw/state",
        ".aw/records/meta",
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/specs/draft",
        ".aw/records/specs/approved",
        ".aw/records/backlog/open",
        ".aw/records/backlog/blocked",
        ".aw/records/research",
        ".aw/records/releases",
        ".aw/records/prompts/pending",
        ".aw/records/walkthroughs",
        ".aw/records/reviews",
    ):
        (repo / sub).mkdir(parents=True, exist_ok=True)
    cfg: Dict[str, Any] = {
        "metadata_schema": 2,
        "records_backend": "repository",
        "placements": {"records": "target-tracked"},
    }
    if issuance_mode is not None:
        cfg["artifact_ids"] = {"issuance_mode": issuance_mode}
    if cutovers is not None:
        cfg["cutovers"] = dict(cutovers)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(cfg, indent=2) + "\n", encoding="utf-8"
    )
    if git:
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    return repo


def _git_commit_all(repo: Path, msg: str = "fixture") -> None:
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", msg], cwd=repo, check=True)


def _alloc_lock_path(repo: Path) -> Path:
    return (
        ipd_lifecycle.checkout_control_root(repo)
        / "state"
        / "runtime"
        / "locks"
        / "artifact_id_alloc.lock"
    )


def _create_log_record(
    repo: Path,
    art_id: str,
    art_type: str,
    rel_dest: str,
    fields: Dict[str, Any],
    body: str,
) -> Path:
    ctx = artifact_meta.legacy_context(repo)
    res = artifact_meta.create(
        art_id,
        art_type,
        fields,
        body,
        destination=rel_dest,
        dry_run=False,
        overwrite=True,
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res.get("committed") is True, res
    return repo / ".aw" / "records" / rel_dest


def _run_cli(
    repo: Path, argv: list[str], *, pass_dir: bool = True
) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    full_argv = [*argv, "--dir", str(repo)] if pass_dir else list(argv)
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(full_argv)
        except SystemExit as exc:
            rc = int(exc.code or 0)
    return rc, out.getvalue(), err.getvalue()


# --------------------------------------------------------------------------------------
# 1. releases (plan_release, create_release, run_new)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["id6", "id10"])
def test_releases_allocation_modes_mnemonics_and_dry_run(
    tmp_path: Path, mode: str
) -> None:
    repo = _init_repo(tmp_path, name=f"rel_{mode}", issuance_mode=mode)
    lock_file = _alloc_lock_path(repo)

    # Dry-run writes no release files, no metadata logs, and creates no allocation lock file.
    preview_path, preview_text = releases.plan_release(
        repo, "1.2.0", "Release preview summary"
    )
    assert not preview_path.exists()
    assert list((repo / ".aw" / "records" / "releases").glob("*.release.md")) == []
    assert list((repo / ".aw" / "records" / "meta").glob("*.jsonl")) == []
    assert not lock_file.exists()

    m_prev = artifact_naming.parse_clustered(preview_path.name)
    assert m_prev is not None, preview_path.name
    assert m_prev.group("set") == "release"
    if mode == "id10":
        assert artifact_core.is_valid_id10(m_prev.group("id6"))
    else:
        assert artifact_core.is_valid_id6(m_prev.group("id6"))

    # Apply creates the release record with matching mnemonic set in filename and metadata log.
    created = releases.create_release(repo, "1.2.0", "Release preview summary")
    assert created.is_file()
    m_apply = artifact_naming.parse_clustered(created.name)
    assert m_apply is not None, created.name
    created_id = m_apply.group("id6")
    assert m_apply.group("set") == "release"
    assert m_apply.group("set") != created_id
    if mode == "id10":
        assert artifact_core.is_valid_id10(created_id)
    else:
        assert artifact_core.is_valid_id6(created_id)

    st = artifact_meta.read(
        created_id, project_context=artifact_meta.legacy_context(repo)
    )
    assert st.set_id == "release"
    assert created.read_text(encoding="utf-8").replace(created_id, "ID") == (
        preview_text.replace(m_prev.group("id6"), "ID")
    )

    # Explicit mnemonic set_id is honored; ID-shaped, digit-leading, and colliding explicit set_id are refused.
    v_rel = releases.create_release(repo, "v2.3.0", "Second release")
    m_v = artifact_naming.parse_clustered(v_rel.name)
    assert m_v is not None and m_v.group("set") == "v2-3-0"

    # Seed an existing letter-first id6 record so collision detection fires in both id6 and id10 modes.
    _create_log_record(
        repo,
        "ab12cd",
        "ipd",
        "plans/pending/20261204-demo-01-ab12cd-seed.ipd.md",
        {"status": "draft", "plan_role": "child", "set": "demo", "order": 1},
        "# IPD: Seed\n",
    )

    with pytest.raises(ValueError, match="id10"):
        releases.create_release(repo, "2.4.0", "Bad id10 set", set_id="43bim-tox82")
    with pytest.raises(ValueError, match="lowercase ASCII letter"):
        releases.create_release(repo, "2.4.0", "Bad digit set", set_id="123abc")
    with pytest.raises(ValueError, match="collides"):
        releases.create_release(repo, "2.4.0", "Colliding set", set_id="ab12cd")
    with pytest.raises(ValueError):
        releases.create_release(repo, "2.4.0", "Own/existing set", set_id=created_id)


def test_releases_create_holds_allocation_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, name="rel_lock", issuance_mode="id10")
    lock_file = _alloc_lock_path(repo)
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    orig_lock = artifact_core.artifact_allocation_lock
    monkeypatch.setattr(
        artifact_core,
        "artifact_allocation_lock",
        lambda r, **kw: orig_lock(r, timeout=0.05),
    )
    handle = platform_lock.acquire(lock_file)
    try:
        with pytest.raises(artifact_core.ArtifactIdAllocationError):
            releases.create_release(repo, "1.0.0", "Blocked by lock")
    finally:
        handle.release()
    assert list((repo / ".aw" / "records" / "releases").glob("*.release.md")) == []


# --------------------------------------------------------------------------------------
# 2. prompts (run_new)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["id6", "id10"])
def test_prompts_new_modes_mnemonics_refusals_and_dry_run(
    tmp_path: Path, mode: str
) -> None:
    repo = _init_repo(tmp_path, name=f"prm_{mode}", issuance_mode=mode)
    lock_file = _alloc_lock_path(repo)
    pending = repo / ".aw" / "records" / "prompts" / "pending"

    # Dry-run writes nothing and creates no lock file.
    rc, out, err = _run_cli(
        repo, ["prompts", "new", "--slug", "2026-audit-notes", "--date", "2026-12-04"]
    )
    assert rc == 0, out + err
    assert list(pending.glob("*.md")) == []
    assert list((repo / ".aw" / "records" / "meta").glob("*.jsonl")) == []
    assert not lock_file.exists()

    # Apply with digit-leading slug derives letter-first mnemonic `audit-notes`.
    rc, out, err = _run_cli(
        repo,
        [
            "prompts",
            "new",
            "--slug",
            "2026-audit-notes",
            "--date",
            "2026-12-04",
            "--apply",
        ],
    )
    assert rc == 0, out + err
    (created,) = list(pending.glob("*.prompt.md"))
    m = artifact_naming.parse_clustered(created.name)
    assert m is not None, created.name
    created_id = m.group("id6")
    assert m.group("set") == "audit-notes"
    assert m.group("slug") == "2026-audit-notes"
    if mode == "id10":
        assert artifact_core.is_valid_id10(created_id)
    else:
        assert artifact_core.is_valid_id6(created_id)

    # All-digit slug falls back to deterministic letter-first "prompt".
    rc, out, err = _run_cli(
        repo,
        ["prompts", "new", "--slug", "2026-999", "--date", "2026-12-04", "--apply"],
    )
    assert rc == 0, out + err
    names = sorted(p.name for p in pending.glob("*.prompt.md"))
    digit_file = [n for n in names if "2026-999" in n][0]
    m_dig = artifact_naming.parse_clustered(digit_file)
    assert m_dig is not None and m_dig.group("set") == "prompt"

    # Over-24-char slug derives <= 14-char letter-first mnemonic (never id).
    long_slug = "extremely-verbose-research-investigation-prompt-slug"
    rc, out, err = _run_cli(
        repo,
        ["prompts", "new", "--slug", long_slug, "--date", "2026-12-04", "--apply"],
    )
    assert rc == 0, out + err
    long_file = [p.name for p in pending.glob("*.prompt.md") if long_slug in p.name][0]
    m_long = artifact_naming.parse_clustered(long_file)
    assert m_long is not None
    assert len(m_long.group("set")) <= 14
    assert artifact_naming.is_valid_mnemonic_set_id(m_long.group("set"))
    assert m_long.group("set") != m_long.group("id6")

    # Explicit ID-shaped, digit-leading, and colliding --set values are refused before writing.
    before_count = len(list(pending.glob("*.prompt.md")))
    for bad_set in ("43bim-tox82", "123abc", created_id):
        rc_bad, out_bad, err_bad = _run_cli(
            repo,
            [
                "prompts",
                "new",
                "--slug",
                "bad-set",
                "--set",
                bad_set,
                "--date",
                "2026-12-04",
                "--apply",
            ],
        )
        assert rc_bad == 2, (bad_set, out_bad + err_bad)
    assert len(list(pending.glob("*.prompt.md"))) == before_count


def test_prompts_new_holds_allocation_lock_on_apply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, name="prm_lock", issuance_mode="id10")
    lock_file = _alloc_lock_path(repo)
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    orig_lock = artifact_core.artifact_allocation_lock
    monkeypatch.setattr(
        artifact_core,
        "artifact_allocation_lock",
        lambda r, **kw: orig_lock(r, timeout=0.05),
    )
    handle = platform_lock.acquire(lock_file)
    try:
        rc, out, err = _run_cli(
            repo,
            [
                "prompts",
                "new",
                "--slug",
                "locked-prompt",
                "--date",
                "2026-12-04",
                "--apply",
            ],
        )
    finally:
        handle.release()
    assert rc == 2, out + err
    assert list((repo / ".aw" / "records" / "prompts" / "pending").glob("*.md")) == []


# --------------------------------------------------------------------------------------
# 3. research_cmd (run_new, plan_new, run_new_comparison, plan_new_comparison)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["id6", "id10"])
def test_research_new_and_comparison_modes_mnemonics_and_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    repo = _init_repo(tmp_path, name=f"res_{mode}", issuance_mode=mode)
    monkeypatch.chdir(repo)
    research_dir = repo / ".aw" / "records" / "research"
    lock_file = _alloc_lock_path(repo)

    # Dry-run single research doc writes nothing and acquires no lock.
    rc, out, err = _run_cli(
        repo,
        [
            "research",
            "new",
            "--research-kind",
            "findings",
            "--slug",
            "2026-very-long-research-slug-for-derivation",
            "--summary",
            "Dry run test",
            "--date",
            "20261204",
        ],
        pass_dir=False,
    )
    assert rc == 0, out + err
    assert list(research_dir.glob("*.md")) == []
    assert not lock_file.exists()

    # Apply single research doc with omitted --set derives letter-first mnemonic <= 14 chars.
    rc, out, err = _run_cli(
        repo,
        [
            "research",
            "new",
            "--research-kind",
            "findings",
            "--slug",
            "2026-very-long-research-slug-for-derivation",
            "--summary",
            "Apply test",
            "--date",
            "20261204",
            "--apply",
        ],
        pass_dir=False,
    )
    assert rc == 0, out + err
    (doc,) = list(research_dir.glob("*.md"))
    parsed, perr = research_contract.parse_name(doc.name)
    assert perr is None and parsed is not None
    assert len(parsed.set_id) <= 14
    assert artifact_naming.is_valid_mnemonic_set_id(parsed.set_id)
    assert parsed.set_id != parsed.id6
    if mode == "id10":
        assert artifact_core.is_valid_id10(parsed.id6)
    else:
        assert artifact_core.is_valid_id6(parsed.id6)

    # Comparison set dry-run vs apply in configured issuance mode.
    rc, out, err = _run_cli(
        repo,
        [
            "research",
            "new-comparison",
            "--set",
            "bench-cmp",
            "--slug",
            "latency",
            "--models",
            "gpt56,sonnet5",
            "--summary",
            "Latency comparison",
            "--date",
            "20261204",
        ],
        pass_dir=False,
    )
    assert rc == 0, out + err
    assert len(list(research_dir.glob("*.md"))) == 1

    rc, out, err = _run_cli(
        repo,
        [
            "research",
            "new-comparison",
            "--set",
            "bench-cmp",
            "--slug",
            "latency",
            "--models",
            "gpt56,sonnet5",
            "--summary",
            "Latency comparison",
            "--date",
            "20261204",
            "--apply",
        ],
        pass_dir=False,
    )
    assert rc == 0, out + err
    cmp_docs = sorted(p for p in research_dir.glob("*.md") if "bench-cmp" in p.name)
    assert len(cmp_docs) == 4
    cmp_ids = set()
    for p in cmp_docs:
        cp, cerr = research_contract.parse_name(p.name)
        assert cerr is None and cp is not None
        assert cp.set_id == "bench-cmp"
        cmp_ids.add(cp.id6)
        if mode == "id10":
            assert artifact_core.is_valid_id10(cp.id6)
        else:
            assert artifact_core.is_valid_id6(cp.id6)
    assert len(cmp_ids) == 4

    # Refusal of ID-shaped, digit-leading, and colliding explicit --set in both verbs.
    for bad_set in ("43bim-tox82", "123bad", parsed.id6):
        rc1, _, _ = _run_cli(
            repo,
            [
                "research",
                "new",
                "--research-kind",
                "findings",
                "--slug",
                "bad",
                "--set",
                bad_set,
                "--summary",
                "s",
            ],
            pass_dir=False,
        )
        assert rc1 == 2, bad_set
        rc2, _, _ = _run_cli(
            repo,
            [
                "research",
                "new-comparison",
                "--set",
                bad_set,
                "--slug",
                "bad",
                "--models",
                "gpt56",
            ],
            pass_dir=False,
        )
        assert rc2 == 2, bad_set


def test_research_apply_holds_allocation_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, name="res_lock", issuance_mode="id10")
    monkeypatch.chdir(repo)
    lock_file = _alloc_lock_path(repo)
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    orig_lock = artifact_core.artifact_allocation_lock
    monkeypatch.setattr(
        artifact_core,
        "artifact_allocation_lock",
        lambda r, **kw: orig_lock(r, timeout=0.05),
    )
    handle = platform_lock.acquire(lock_file)
    try:
        rc1, _, _ = _run_cli(
            repo,
            [
                "research",
                "new",
                "--research-kind",
                "findings",
                "--slug",
                "blocked",
                "--summary",
                "s",
                "--apply",
            ],
            pass_dir=False,
        )
        rc2, _, _ = _run_cli(
            repo,
            [
                "research",
                "new-comparison",
                "--set",
                "blocked-set",
                "--slug",
                "blocked",
                "--models",
                "gpt56",
                "--apply",
            ],
            pass_dir=False,
        )
    finally:
        handle.release()
    assert rc1 == 2
    assert rc2 == 2
    assert list((repo / ".aw" / "records" / "research").glob("*.md")) == []


# --------------------------------------------------------------------------------------
# 4. set_records (write_walkthrough, new_walkthrough, promote_question_to_backlog)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["id6", "id10"])
def test_set_records_walkthrough_and_promote_question_modes(
    tmp_path: Path, mode: str
) -> None:
    repo = _init_repo(tmp_path, name=f"sr_{mode}", issuance_mode=mode)
    target_id = "ab12cd"
    _create_log_record(
        repo,
        target_id,
        "ipd",
        f"plans/pending/20261204-demo-01-{target_id}-sample.ipd.md",
        {"status": "draft", "plan_role": "child", "set": "demo", "order": 1},
        "# IPD: Sample\n",
    )

    # new_walkthrough + write_walkthrough allocate in configured mode
    wt_res = set_records.new_walkthrough(
        repo,
        set_id="demo",
        order=1,
        target_id6=target_id,
        slug="execution-notes",
        summary="Recorded walkthrough",
    )
    assert wt_res.exit_code == 0, wt_res
    wt_id = wt_res.data["id6"]
    if mode == "id10":
        assert artifact_core.is_valid_id10(wt_id)
    else:
        assert artifact_core.is_valid_id6(wt_id)

    # promote_question_to_backlog derives letter-first mnemonic set_id (never set == id)
    promo = set_records.promote_question_to_backlog(
        repo,
        decision_number=5,
        summary="2026 Should we keep strict caching enabled?",
        resume_command="aw oc run all",
    )
    assert promo.path.is_file()
    m_promo = artifact_naming.parse_clustered(promo.path.name)
    assert m_promo is not None, promo.path.name
    assert m_promo.group("id6") == promo.backlog_id
    assert artifact_naming.is_valid_mnemonic_set_id(m_promo.group("set"))
    assert len(m_promo.group("set")) <= 14
    assert m_promo.group("set") != promo.backlog_id
    if mode == "id10":
        assert artifact_core.is_valid_id10(promo.backlog_id)
    else:
        assert artifact_core.is_valid_id6(promo.backlog_id)
    promo_st = artifact_meta.read(
        promo.backlog_id, project_context=artifact_meta.legacy_context(repo)
    )
    assert promo_st.set_id == m_promo.group("set")

    # Explicit invalid set_id on promote_question_to_backlog is refused.
    with pytest.raises(ValueError):
        set_records.promote_question_to_backlog(
            repo,
            decision_number=6,
            summary="Bad set test",
            resume_command="aw oc run",
            set_id="43bim-tox82",
        )
    with pytest.raises(ValueError):
        set_records.promote_question_to_backlog(
            repo,
            decision_number=7,
            summary="Bad digit set test",
            resume_command="aw oc run",
            set_id="123abc",
        )


def test_new_walkthrough_r26_grandfathered_target_setid_inheritance(
    tmp_path: Path,
) -> None:
    repo = _init_repo(
        tmp_path,
        name="wt_r26",
        issuance_mode="id10",
        cutovers={"mnemonic_setid": "2026-12-01"},
    )
    # Pre-cutover target with legacy id6 set == id6
    _create_log_record(
        repo,
        "lg1234",
        "ipd",
        "plans/executed/20260901-lg1234-01-lg1234-old-plan.ipd.md",
        {"status": "executed", "plan_role": "child", "set": "lg1234", "order": 1},
        "# IPD: Old Plan\n",
    )
    # Pre-cutover target with digit-leading set
    _create_log_record(
        repo,
        "dg5678",
        "spec",
        "specs/approved/20260915-2026-legacy-01-dg5678-old-spec.spec.md",
        {"status": "approved", "set": "2026-legacy", "order": 1, "title": "Old Spec"},
        "# Spec: Old\n",
    )
    # Post-cutover target carrying non-mnemonic set (should NOT be grandfathered)
    _create_log_record(
        repo,
        "nw9012",
        "ipd",
        "plans/pending/20261204-nw9012-01-nw9012-new-plan.ipd.md",
        {"status": "draft", "plan_role": "child", "set": "nw9012", "order": 1},
        "# IPD: New Plan\n",
    )

    # Inheriting grandfathered pre-cutover target's own setid succeeds (both id6 and digit-leading).
    res_ok1 = set_records.new_walkthrough(
        repo,
        set_id="lg1234",
        order=1,
        target_id6="lg1234",
        slug="legacy-walkthrough",
    )
    assert res_ok1.exit_code == 0, res_ok1
    assert res_ok1.data["set"] == "lg1234"
    assert artifact_core.is_valid_id10(res_ok1.data["id6"])

    res_ok2 = set_records.new_walkthrough(
        repo,
        set_id="2026-legacy",
        order=1,
        target_id6="dg5678",
        slug="digit-legacy-walkthrough",
    )
    assert res_ok2.exit_code == 0, res_ok2
    assert res_ok2.data["set"] == "2026-legacy"

    # Unrelated non-mnemonic --set against the same pre-cutover target is refused.
    res_bad_unrel = set_records.new_walkthrough(
        repo,
        set_id="99other",
        order=2,
        target_id6="lg1234",
        slug="unrelated-bad-set",
    )
    assert res_bad_unrel.exit_code == 2
    assert res_bad_unrel.diagnostics[0].rule == "walkthrough-new.bad-set"

    res_bad_id10 = set_records.new_walkthrough(
        repo,
        set_id="43bim-tox82",
        order=2,
        target_id6="lg1234",
        slug="id10-bad-set",
    )
    assert res_bad_id10.exit_code == 2
    assert res_bad_id10.diagnostics[0].rule == "walkthrough-new.bad-set"

    # Non-mnemonic --set targeting a POST-cutover record is refused.
    res_bad_post = set_records.new_walkthrough(
        repo,
        set_id="nw9012",
        order=1,
        target_id6="nw9012",
        slug="post-cutover-bad",
    )
    assert res_bad_post.exit_code == 2
    assert res_bad_post.diagnostics[0].rule == "walkthrough-new.bad-set"


# --------------------------------------------------------------------------------------
# 5. ipd_authoring (backfill_plan_ids, _backfill_id, run_sync)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["id6", "id10"])
def test_ipd_authoring_backfill_and_run_sync_modes_and_dry_run(
    tmp_path: Path, mode: str
) -> None:
    repo = _init_repo(tmp_path, name=f"ipd_{mode}", issuance_mode=mode)
    pending = repo / ".aw" / "records" / "plans" / "pending"
    lock_file = _alloc_lock_path(repo)

    raw_plan = (
        "# IPD: Legacy Plan Without Id\n\n"
        "- Status: draft\n"
        "- Date: 2026-07-01\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 Do work\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n"
    )
    p1 = pending / "20260701-1200-01-plan-one.ipd.md"
    p2 = pending / "20260701-1200-02-plan-two.ipd.md"
    p1.write_text(raw_plan, encoding="utf-8")
    p2.write_text(raw_plan, encoding="utf-8")

    # 2-argument _backfill_id caller compatibility stays intact.
    text_2arg, id_2arg = ipd_authoring._backfill_id(raw_plan, set())
    assert id_2arg is not None and artifact_core.is_valid_id6(id_2arg)
    assert f"- Id: {id_2arg}\n" in text_2arg

    # Dry-run single-file run_sync writes nothing, creates no lock file, and previews mode ID.
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc_dry = ipd_authoring.run_sync(argparse.Namespace(path=str(p1), apply=False))
    assert rc_dry == 0, buf.getvalue()
    assert p1.read_text(encoding="utf-8") == raw_plan
    assert not lock_file.exists()
    preview_ids = artifact_core.iter_artifact_ids_in_text(buf.getvalue())
    assert preview_ids
    if mode == "id10":
        assert any(artifact_core.is_valid_id10(tok) for tok in preview_ids)
    else:
        assert any(artifact_core.is_valid_id6(tok) for tok in preview_ids)

    # Apply single-file run_sync backfills ID in configured issuance mode.
    buf_apply = io.StringIO()
    with redirect_stdout(buf_apply):
        rc_apply = ipd_authoring.run_sync(argparse.Namespace(path=str(p1), apply=True))
    assert rc_apply == 0, buf_apply.getvalue()
    p1_after = p1.read_text(encoding="utf-8")
    p1_id = ipd_authoring._declared_plan_id(p1_after)
    assert p1_id is not None
    if mode == "id10":
        assert artifact_core.is_valid_id10(p1_id)
    else:
        assert artifact_core.is_valid_id6(p1_id)

    # backfill_plan_ids skips p1 (already has Id) and backfills p2 in configured mode.
    written = ipd_authoring.backfill_plan_ids([p1, p2], repo)
    assert len(written) == 1
    assert written[0][0] == p2
    p2_id = written[0][1]
    assert p2_id != p1_id
    if mode == "id10":
        assert artifact_core.is_valid_id10(p2_id)
    else:
        assert artifact_core.is_valid_id6(p2_id)
    assert f"- Id: {p2_id}\n" in p2.read_text(encoding="utf-8")


def test_ipd_authoring_backfill_holds_allocation_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, name="ipd_lock", issuance_mode="id10")
    pending = repo / ".aw" / "records" / "plans" / "pending"
    p1 = pending / "20260701-1200-01-locked.ipd.md"
    raw = "# IPD: Locked\n\n- Status: draft\n- Date: 2026-07-01\n"
    p1.write_text(raw, encoding="utf-8")

    lock_file = _alloc_lock_path(repo)
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    orig_lock = artifact_core.artifact_allocation_lock
    monkeypatch.setattr(
        artifact_core,
        "artifact_allocation_lock",
        lambda r, **kw: orig_lock(r, timeout=0.05),
    )
    handle = platform_lock.acquire(lock_file)
    try:
        with pytest.raises(artifact_core.ArtifactIdAllocationError):
            ipd_authoring.backfill_plan_ids([p1], repo)
        rc = ipd_authoring.run_sync(argparse.Namespace(path=str(p1), apply=True))
    finally:
        handle.release()
    assert rc == 2
    assert p1.read_text(encoding="utf-8") == raw


# --------------------------------------------------------------------------------------
# 6. artifact_rename (--to-id6, --set, aw group --set, R2.6 non---set preservation)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["id6", "id10"])
def test_artifact_rename_to_id6_and_group_modes_and_mnemonics(
    tmp_path: Path, mode: str
) -> None:
    repo = _init_repo(tmp_path, name=f"ren_{mode}", issuance_mode=mode, git=True)
    specs_dir = repo / ".aw" / "records" / "specs"
    wt_dir = repo / ".aw" / "records" / "walkthroughs"
    lock_file = _alloc_lock_path(repo)

    # Legacy timestamp spec and dated non-clustered walkthrough
    leg_spec = specs_dir / "20260701-1200-01-2026-cache-design.spec.md"
    leg_spec.write_text(
        "# Spec: Cache Design\n\n- Date: 2026-07-01\n- Status: reviewed\n\n## Scope\n\nBody.\n",
        encoding="utf-8",
    )
    dated_wt = wt_dir / "20260821-123-long-dated-walkthrough-notes.walkthrough.md"
    dated_wt.write_text(
        "# Walkthrough\n\n- Date: 2026-08-21\n- Author: a\n\n## Notes\n\nBody.\n",
        encoding="utf-8",
    )
    _git_commit_all(repo)

    # Preview --to-id6 writes nothing, creates no lock file, and proposes canonical mode ID + mnemonic set.
    prev_res = artifact_rename.run_rename_generic(
        argparse.Namespace(
            dir=str(repo),
            id=leg_spec.name,
            to_id6=True,
            apply=False,
            no_refs=True,
            emit_human=False,
        ),
        "specs",
    )
    assert prev_res.rc == 0
    assert leg_spec.is_file()
    assert not lock_file.exists()
    prev_id = prev_res.targets[0].id6
    if mode == "id10":
        assert artifact_core.is_valid_id10(prev_id)
    else:
        assert artifact_core.is_valid_id6(prev_id)

    # Apply --to-id6 on legacy timestamp spec without --set: derives `cache-design` and syncs filename + log.
    apply_spec = artifact_rename.run_rename_generic(
        argparse.Namespace(
            dir=str(repo),
            id=leg_spec.name,
            to_id6=True,
            apply=True,
            no_refs=True,
            yes=True,
            emit_human=False,
        ),
        "specs",
    )
    assert apply_spec.rc == 0, apply_spec
    spec_id = apply_spec.targets[0].id6
    if mode == "id10":
        assert artifact_core.is_valid_id10(spec_id)
    else:
        assert artifact_core.is_valid_id6(spec_id)
    new_spec = (
        specs_dir / f"20260701-cache-design-01-{spec_id}-2026-cache-design.spec.md"
    )
    assert new_spec.is_file()
    spec_st = artifact_meta.read(
        spec_id, project_context=artifact_meta.legacy_context(repo)
    )
    assert spec_st.set_id == "cache-design"

    # Apply --to-id6 on dated walkthrough WITH explicit --set and --order.
    apply_wt = artifact_rename.run_rename_generic(
        argparse.Namespace(
            dir=str(repo),
            id=str(dated_wt),
            to_id6=True,
            set="wt-topic",
            order=3,
            apply=True,
            no_refs=True,
            yes=True,
            emit_human=False,
        ),
        "walkthroughs",
    )
    assert apply_wt.rc == 0, apply_wt
    wt_id = apply_wt.targets[0].id6
    if mode == "id10":
        assert artifact_core.is_valid_id10(wt_id)
    else:
        assert artifact_core.is_valid_id6(wt_id)
    new_wt = (
        wt_dir
        / f"20260821-wt-topic-03-{wt_id}-123-long-dated-walkthrough-notes.walkthrough.md"
    )
    assert new_wt.is_file()
    wt_st = artifact_meta.read(
        wt_id, project_context=artifact_meta.legacy_context(repo)
    )
    assert wt_st.set_id == "wt-topic"
    assert wt_st.order_nn == 3

    # Refuse ID-shaped, digit-leading, and colliding --set on both rename and group.
    for bad_set in ("43bim-tox82", "123bad", spec_id, wt_id):
        res_ren = artifact_rename.run_rename_generic(
            argparse.Namespace(
                dir=str(repo),
                id=spec_id,
                set=bad_set,
                apply=True,
                no_refs=True,
                emit_human=False,
            ),
            "specs",
        )
        assert res_ren.rc == 2, (bad_set, res_ren)

        res_grp = artifact_rename.run_group_generic(
            argparse.Namespace(
                dir=str(repo),
                ids=[spec_id],
                set=bad_set,
                rename=True,
                apply=True,
                no_refs=True,
                emit_human=False,
            ),
            "specs",
            emit_human=False,
        )
        assert res_grp.rc == 2, (bad_set, res_grp)

    # Valid mnemonic `aw group --set` succeeds.
    res_grp_ok = artifact_rename.run_group_generic(
        argparse.Namespace(
            dir=str(repo),
            ids=[spec_id],
            set="cache-v2",
            rename=True,
            apply=True,
            no_refs=True,
            emit_human=False,
        ),
        "specs",
        emit_human=False,
    )
    assert res_grp_ok.rc == 0, res_grp_ok
    spec_st_after = artifact_meta.read(
        spec_id, project_context=artifact_meta.legacy_context(repo)
    )
    assert spec_st_after.set_id == "cache-v2"


def test_artifact_rename_r26_preserves_grandfathered_setid_on_non_set_rename_and_holds_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(
        tmp_path,
        name="ren_r26",
        issuance_mode="id10",
        cutovers={"mnemonic_setid": "2026-12-01"},
        git=True,
    )
    old_spec = _create_log_record(
        repo,
        "ab12cd",
        "spec",
        "specs/approved/20260901-ab12cd-01-ab12cd-old-slug.spec.md",
        {"status": "approved", "set": "ab12cd", "order": 1, "title": "Old Spec"},
        "# Spec: Old\n",
    )
    leg_spec = repo / ".aw" / "records" / "specs" / "20260701-1200-01-locked.spec.md"
    leg_spec.write_text(
        "# Spec: Locked\n\n- Date: 2026-07-01\n- Status: draft\n\n## Scope\n\nx\n",
        encoding="utf-8",
    )
    _git_commit_all(repo)

    # Non-`--set` (`--slug` and `--order`) rename preserves grandfathered `ab12cd` setid unchanged.
    res_slug = artifact_rename.run_rename_generic(
        argparse.Namespace(
            dir=str(repo),
            id="ab12cd",
            slug="renamed-slug",
            order=2,
            apply=True,
            no_refs=True,
            yes=True,
            emit_human=False,
        ),
        "specs",
    )
    assert res_slug.rc == 0, res_slug
    expected = (
        repo
        / ".aw"
        / "records"
        / "specs"
        / "approved"
        / "20260901-ab12cd-02-ab12cd-renamed-slug.spec.md"
    )
    assert expected.is_file()
    assert not old_spec.exists()
    st = artifact_meta.read(
        "ab12cd", project_context=artifact_meta.legacy_context(repo)
    )
    assert st.set_id == "ab12cd"
    assert st.order_nn == 2

    # `--to-id6 --apply` holds artifact_allocation_lock across the transaction.
    lock_file = _alloc_lock_path(repo)
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    orig_lock = artifact_core.artifact_allocation_lock
    monkeypatch.setattr(
        artifact_core,
        "artifact_allocation_lock",
        lambda r, **kw: orig_lock(r, timeout=0.05),
    )
    handle = platform_lock.acquire(lock_file)
    try:
        res_locked = artifact_rename.run_rename_generic(
            argparse.Namespace(
                dir=str(repo),
                id=leg_spec.name,
                to_id6=True,
                apply=True,
                no_refs=True,
                yes=True,
                emit_human=False,
            ),
            "specs",
        )
    finally:
        handle.release()
    assert res_locked.rc == 2
    assert res_locked.diagnostics[0].rule == "id-allocation-error"
    assert leg_spec.is_file()


# --------------------------------------------------------------------------------------
# 7. check_engine.check_setid_mnemonic & RULE_SPECS["check.setid-mnemonic"]
# --------------------------------------------------------------------------------------


def test_check_setid_mnemonic_rule_spec_and_fail_open_when_unstamped(
    tmp_path: Path,
) -> None:
    spec = check_engine.RULE_SPECS["check.setid-mnemonic"]
    assert spec == check_engine.RuleSpec(
        "error",
        check_engine.ASSURANCE_REPOSITORY,
        check_engine.DET_DETERMINISTIC,
        "I-16",
    )

    repo = _init_repo(tmp_path, name="chk_unstamped")
    _create_log_record(
        repo,
        "ab12cd",
        "ipd",
        "plans/pending/20261205-ab12cd-01-ab12cd-bad-set.ipd.md",
        {"status": "draft", "plan_role": "child", "set": "ab12cd", "order": 1},
        "# IPD: Unstamped\n",
    )
    assert check_engine.check_setid_mnemonic(repo) == []


def test_check_setid_mnemonic_post_cutover_grandfathering_and_companion_exemptions(
    tmp_path: Path,
) -> None:
    repo = _init_repo(
        tmp_path,
        name="chk_stamped",
        cutovers={
            "mnemonic_setid": "2026-12-01",
            "setid_length": "2026-12-01",
        },
    )

    # 1. Pre-cutover grandfathered records (legacy id6 set and digit-leading set) -> 0 findings.
    _create_log_record(
        repo,
        "old101",
        "spec",
        "specs/approved/20260901-old101-01-old101-legacy-spec.spec.md",
        {"status": "approved", "set": "old101", "order": 1, "title": "Legacy"},
        "# Spec: Legacy\n",
    )
    _create_log_record(
        repo,
        "old202",
        "ipd",
        "plans/executed/20260915-2026-legacy-01-old202-legacy-plan.ipd.md",
        {"status": "executed", "plan_role": "child", "set": "2026-legacy", "order": 1},
        "# IPD: Legacy Plan\n",
    )

    # 2. Post-cutover valid long mnemonic (16 chars) -> owned by check.setid-length-warn ONLY, NOT check.setid-mnemonic.
    _create_log_record(
        repo,
        "ok1001",
        "ipd",
        "plans/pending/20261204-long-valid-setid-01-ok1001-long-ok.ipd.md",
        {
            "status": "draft",
            "plan_role": "child",
            "set": "long-valid-setid",
            "order": 1,
        },
        "# IPD: Long Valid Mnemonic\n",
    )

    # 3. Post-cutover derived companions inheriting grandfathered pre-cutover subjects -> 0 findings.
    _create_log_record(
        repo,
        "wt1001",
        "walkthrough",
        "walkthroughs/20261204-old101-01-wt1001-legacy-spec-wt.walkthrough.md",
        {"set": "old101", "order": 1, "target_id": "old101"},
        "# Walkthrough\n",
    )
    _create_log_record(
        repo,
        "wt1002",
        "walkthrough",
        "walkthroughs/20261204-2026-legacy-01-wt1002-legacy-plan-wt.walkthrough.md",
        {"set": "2026-legacy", "order": 1, "target_id": "old202"},
        "# Walkthrough\n",
    )
    ok_review = (
        repo
        / ".aw"
        / "records"
        / "reviews"
        / "20261204-old101-01-old101-legacy-review.review.md"
    )
    ok_review.write_text(
        artifact_meta.render_review_mirror(
            "old101", "spec", review_ref="20261204-old101-01"
        )
        + "# Spec Review\n",
        encoding="utf-8",
    )
    ok_review_digit = (
        repo
        / ".aw"
        / "records"
        / "reviews"
        / "20261204-2026-legacy-01-old202-plan-review.review.md"
    )
    ok_review_digit.write_text(
        artifact_meta.render_review_mirror(
            "old202", "ipd", review_ref="20261204-2026-legacy-01"
        )
        + "# Plan Review\n",
        encoding="utf-8",
    )

    # Clean so far under check.setid-mnemonic (and check_setid_length flags the 16-char setid).
    assert check_engine.check_setid_mnemonic(repo) == []
    len_findings = check_engine.check_setid_length(repo)
    assert any(
        d.rule == "check.setid-length-warn" and "long-valid-setid" in d.detail
        for d in len_findings
    )

    # 4. Post-cutover violations that MUST be flagged by check.setid-mnemonic:
    # (a) id10-shaped setid
    bad_id10 = _create_log_record(
        repo,
        "bd1001",
        "ipd",
        "plans/pending/20261204-43bim-tox82-01-bd1001-bad-id10.ipd.md",
        {"status": "draft", "plan_role": "child", "set": "43bim-tox82", "order": 1},
        "# IPD: Bad id10 set\n",
    )
    # (b) digit-leading setid
    bad_digit = _create_log_record(
        repo,
        "bd1002",
        "backlog",
        "backlog/open/20261204-123bad-01-bd1002-bad-digit.backlog.md",
        {
            "status": "open",
            "set": "123bad",
            "priority": "medium",
            "work_kind": "chore",
            "summary": "Bad digit set",
        },
        "# Backlog\n",
    )
    # (c) own-id setid
    bad_own = _create_log_record(
        repo,
        "bd1003",
        "spec",
        "specs/draft/20261204-bd1003-01-bd1003-bad-own.spec.md",
        {"status": "draft", "set": "bd1003", "order": 1, "title": "Bad Own"},
        "# Spec: Bad Own\n",
    )
    # (d) colliding with another existing issued repository artifact ID (`ok1001`)
    bad_existing = _create_log_record(
        repo,
        "bd1004",
        "prompt",
        "prompts/pending/20261204-ok1001-01-bd1004-bad-existing.prompt.md",
        {
            "status": "pending",
            "set": "ok1001",
            "order": 1,
            "prompt_kind": "research",
        },
        "",
    )
    # (e) post-cutover walkthrough with unrelated non-mnemonic setid
    bad_wt = _create_log_record(
        repo,
        "bd1005",
        "walkthrough",
        "walkthroughs/20261204-99other-01-bd1005-bad-wt.walkthrough.md",
        {"set": "99other", "order": 1, "target_id": "old101"},
        "# Bad Walkthrough\n",
    )
    # (f) post-cutover review targeting a post-cutover non-mnemonic subject (NOT grandfathered)
    bad_rev = (
        repo
        / ".aw"
        / "records"
        / "reviews"
        / "20261204-bd1003-01-bd1003-bad-review.review.md"
    )
    bad_rev.write_text(
        artifact_meta.render_review_mirror(
            "bd1003", "spec", review_ref="20261204-bd1003-01"
        )
        + "# Bad Review\n",
        encoding="utf-8",
    )

    findings = check_engine.check_setid_mnemonic(repo)
    assert all(d.rule == "check.setid-mnemonic" for d in findings)
    assert all(d.severity == "error" for d in findings)
    flagged_paths = {Path(d.location).resolve() for d in findings}
    expected_flagged = {
        bad_id10.resolve(),
        bad_digit.resolve(),
        bad_own.resolve(),
        bad_existing.resolve(),
        bad_wt.resolve(),
        bad_rev.resolve(),
    }
    assert flagged_paths == expected_flagged, [
        (Path(d.location).name, d.detail) for d in findings
    ]

    # Full-sweep seam (`check_types(repo, ["all"])`) surfaces `check.setid-mnemonic`.
    full_drift = check_engine.check_types(repo, ["all"])
    mnemonic_in_full = [d for d in full_drift if d.rule == "check.setid-mnemonic"]
    assert {Path(d.location).resolve() for d in mnemonic_in_full} == expected_flagged
