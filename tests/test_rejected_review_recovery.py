"""Behavioral tests for manual recovery after a rejected plan review (IPDs 50zuw-hom86 and 12sid-qiw71).

Exercises the shipped CLI verbs and ``runner_shared.dependency_status`` on real temporary
log-format repositories to verify every claim labeled Implemented in
``.aw/system/workflows/plan-review/rejected-plan-recovery.md``, including the
retired-plan release-gate and dependency orphan checks from backlog ``93cak-vah64``.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import artifact_meta, runner_shared
from tests.record_builder import RecordBuilder
from tests.support import run_cli_inproc
from tests.test_review_split import (
    _create_plan_record,
    _git_commit_all,
    _init_git_repo,
)


def _run_aw(repo: Path, *args: str) -> Any:
    return run_cli_inproc(*args, "--dir", str(repo), no_color=True)


def _write_project_config(repo: Path) -> None:
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg = {
        "metadata_schema": 2,
        "cutovers": {
            "graduation_ready": "2026-01-01",
            "release_gate_at_rest": "2026-01-01",
            "retired_plan_gate": "2026-01-01",
        },
    }
    (cfg_dir / "project.json").write_text(
        json.dumps(cfg, indent=2) + "\n", encoding="utf-8"
    )


def _seed_rejected_fixture(
    repo: Path,
    *,
    with_backlog: bool = True,
) -> Path:
    """Create a log-format repo with planned release rel001, optional backlog bkl001, and rejected orig01."""
    repo.mkdir(parents=True, exist_ok=True)
    _init_git_repo(repo)
    _write_project_config(repo)
    rb = RecordBuilder(repo)
    rb.release(
        id6="rel001",
        version="2.0.0",
        status="planned",
        summary="Next planned release",
        when="2026-12-08",
        set_name="rel",
        slug="next-release",
    )
    if with_backlog:
        rb.backlog(
            id6="bkl001",
            summary="Graduated release-blocking work item",
            priority="high",
            work_kind="feature",
            status="graduated",
            when="2026-12-08",
            set_name="revrec",
            slug="release-blocking-item",
            blocks_release="next",
            graduated_to="revrec",
        )
    orig_path = _create_plan_record(
        repo,
        id6="orig01",
        set_id="revrec",
        order=1,
        slug="original-rejected-plan",
        status="reviewed",
        from_backlog="bkl001" if with_backlog else None,
        blocks_release="next",
        readiness="no-go",
    )
    _git_commit_all(repo, "seed rejected review fixture")
    return orig_path


def _release_blockers_section(repo: Path) -> str:
    res = _run_aw(repo, "attention")
    assert res.returncode == 0, f"aw attention failed: {res.stdout}\n{res.stderr}"
    lines = res.stdout.splitlines()
    captured: list[str] = []
    in_section = False
    for line in lines:
        if line.startswith("## release-blockers"):
            in_section = True
            continue
        if in_section:
            if line.startswith("## ") or not line.startswith("- "):
                break
            captured.append(line)
    return "\n".join(captured)


@pytest.fixture(scope="module")
def _base_fixtures(tmp_path_factory: pytest.TempPathFactory) -> dict[bool, Path]:
    root = tmp_path_factory.mktemp("revrecover_templates")
    with_bkl = root / "with_backlog"
    _seed_rejected_fixture(with_bkl, with_backlog=True)
    gate_only = root / "gate_only"
    _seed_rejected_fixture(gate_only, with_backlog=False)
    return {True: with_bkl, False: gate_only}


def _copy_fixture(
    base_fixtures: dict[bool, Path],
    dest: Path,
    *,
    with_backlog: bool = True,
) -> Path:
    shutil.copytree(base_fixtures[with_backlog], dest)
    return dest


def test_only_a_new_review_clears_a_rejected_plan(
    tmp_path: Path, _base_fixtures: dict[bool, Path]
) -> None:
    repo = _copy_fixture(_base_fixtures, tmp_path / "repo")

    recheck = _run_aw(repo, "ipd", "recheck-readiness", "orig01")
    combined_recheck = recheck.stdout + "\n" + recheck.stderr
    assert "negative-review-verdict" in combined_recheck
    assert "REFUSED" in combined_recheck

    recheck_apply = _run_aw(repo, "ipd", "recheck-readiness", "orig01", "--apply")
    combined_apply = recheck_apply.stdout + "\n" + recheck_apply.stderr
    assert "negative-review-verdict" in combined_apply
    assert "REFUSED" in combined_apply

    approve_1 = _run_aw(
        repo,
        "ipd",
        "set",
        "approved",
        "orig01",
        "--by-human",
        "--message",
        "attempt approve rejected plan",
    )
    assert approve_1.returncode != 0
    assert "NO override" in (approve_1.stdout + "\n" + approve_1.stderr)

    to_review = _run_aw(
        repo, "ipd", "set", "to-review", "orig01", "--message", "move back"
    )
    assert to_review.returncode == 0, to_review.stdout + "\n" + to_review.stderr

    back_reviewed = _run_aw(
        repo, "ipd", "set", "reviewed", "orig01", "--message", "move forward"
    )
    assert back_reviewed.returncode == 0, (
        back_reviewed.stdout + "\n" + back_reviewed.stderr
    )

    approve_2 = _run_aw(
        repo,
        "ipd",
        "set",
        "approved",
        "orig01",
        "--by-human",
        "--message",
        "attempt approve after round-trip",
    )
    assert approve_2.returncode != 0
    assert "NO override" in (approve_2.stdout + "\n" + approve_2.stderr)

    log_review = _run_aw(
        repo,
        "meta",
        "log-review",
        "orig01",
        "--round",
        "2",
        "--kind",
        "gate",
        "--verdict",
        "APPROVE WITH REVISIONS APPLIED",
        "--readiness",
        "go-pending-approval",
        "--review-depth",
        "standard",
    )
    assert log_review.returncode == 0, log_review.stdout + "\n" + log_review.stderr

    approve_3 = _run_aw(
        repo,
        "ipd",
        "set",
        "approved",
        "orig01",
        "--by-human",
        "--message",
        "approve after positive round 2 review",
    )
    assert approve_3.returncode == 0, approve_3.stdout + "\n" + approve_3.stderr


@pytest.mark.core
def test_superseding_the_original_does_not_close_its_source(
    tmp_path: Path, _base_fixtures: dict[bool, Path]
) -> None:
    repo = _copy_fixture(_base_fixtures, tmp_path / "repo")

    sup = _run_aw(
        repo,
        "ipd",
        "set",
        "superseded",
        "orig01",
        "--message",
        "superseded without replacement",
    )
    assert sup.returncode == 0, sup.stdout + "\n" + sup.stderr

    close_1 = _run_aw(
        repo, "backlog", "set", "done", "bkl001", "--message", "try closing source"
    )
    combined_1 = close_1.stdout + "\n" + close_1.stderr
    assert close_1.returncode != 0
    assert "orig01" in combined_1

    superseded_paths = list(
        (repo / ".aw" / "records" / "plans" / "superseded").glob("*orig01*.ipd.md")
    )
    assert len(superseded_paths) == 1
    rel_sup = superseded_paths[0].relative_to(repo).as_posix()

    close_2 = _run_aw(
        repo,
        "backlog",
        "set",
        "done",
        "bkl001",
        "--evidence",
        rel_sup,
        "--message",
        "try closing with superseded evidence",
    )
    assert close_2.returncode != 0


def test_manual_replacement_stays_traceable_until_it_ships(
    tmp_path: Path, _base_fixtures: dict[bool, Path]
) -> None:
    repo = _copy_fixture(_base_fixtures, tmp_path / "repo")

    _create_plan_record(
        repo,
        id6="repl01",
        set_id="revrec",
        order=2,
        slug="manual-replacement-plan",
        status="approved",
        from_backlog="bkl001",
        blocks_release="next",
        readiness="go",
    )
    _create_plan_record(
        repo,
        id6="dep001",
        set_id="downstream",
        order=1,
        slug="downstream-dependent-plan",
        status="to-review",
        item_dependencies="executed:orig01",
    )
    _git_commit_all(repo, "add replacement and dependent")

    search = _run_aw(repo, "search", "executed:orig01", "--files-with-matches")
    assert search.returncode == 0, search.stdout + "\n" + search.stderr
    assert "dep001" in search.stdout

    ctx = artifact_meta.legacy_context(repo)
    dep_state_before = artifact_meta.read("dep001", project_context=ctx)
    raw_deps_before = dep_state_before.fields.get("item_dependencies")
    deps_before = (
        [raw_deps_before]
        if isinstance(raw_deps_before, str)
        else list(raw_deps_before or [])
    )
    satisfied, unsatisfied = runner_shared.dependency_status(
        {"id6": "dep001", "action": "execute", "dependencies": deps_before},
        {"repo": str(repo), "queue": []},
    )
    assert satisfied is False
    assert "executed:orig01" in unsatisfied

    retarget = _run_aw(repo, "ipd", "dependencies", "set", "dep001", "executed:repl01")
    assert retarget.returncode == 0, retarget.stdout + "\n" + retarget.stderr

    sup = _run_aw(
        repo,
        "ipd",
        "set",
        "superseded",
        "orig01",
        "--from-backlog",
        "-",
        "--message",
        "superseded by repl01",
    )
    assert sup.returncode == 0, sup.stdout + "\n" + sup.stderr

    # Stranded edge pointing at the retired original remains unsatisfied.
    stranded_ok, stranded_missing = runner_shared.dependency_status(
        {"id6": "dep001", "action": "execute", "dependencies": ["executed:orig01"]},
        {"repo": str(repo), "queue": []},
    )
    assert stranded_ok is False
    assert "executed:orig01" in stranded_missing

    dep_state_after = artifact_meta.read("dep001", project_context=ctx)
    raw_deps_after = dep_state_after.fields.get("item_dependencies")
    deps_after = (
        [raw_deps_after]
        if isinstance(raw_deps_after, str)
        else list(raw_deps_after or [])
    )
    assert deps_after == ["executed:repl01"]

    blockers = _release_blockers_section(repo)
    assert "bkl001" in blockers
    assert "repl01" in blockers
    assert "orig01" not in blockers

    close_attempt = _run_aw(
        repo, "backlog", "set", "done", "bkl001", "--message", "try closing early"
    )
    combined_close = close_attempt.stdout + "\n" + close_attempt.stderr
    assert close_attempt.returncode != 0
    assert "repl01" in combined_close


def test_source_closes_once_the_replacement_is_executed(
    tmp_path: Path, _base_fixtures: dict[bool, Path]
) -> None:
    repo = _copy_fixture(_base_fixtures, tmp_path / "repo")

    _create_plan_record(
        repo,
        id6="repl01",
        set_id="revrec",
        order=2,
        slug="executed-replacement-plan",
        status="executed",
        disposition="executed",
        from_backlog="bkl001",
        blocks_release="next",
        readiness="go",
    )
    _git_commit_all(repo, "add executed replacement")

    sup = _run_aw(
        repo,
        "ipd",
        "set",
        "superseded",
        "orig01",
        "--from-backlog",
        "-",
        "--message",
        "superseded by repl01",
    )
    assert sup.returncode == 0, sup.stdout + "\n" + sup.stderr

    close_ok = _run_aw(
        repo, "backlog", "set", "done", "bkl001", "--message", "replacement shipped"
    )
    assert close_ok.returncode == 0, close_ok.stdout + "\n" + close_ok.stderr


def test_rollback_restores_the_original_as_a_release_blocker(
    tmp_path: Path, _base_fixtures: dict[bool, Path]
) -> None:
    repo = _copy_fixture(_base_fixtures, tmp_path / "repo")

    sup = _run_aw(
        repo,
        "ipd",
        "set",
        "superseded",
        "orig01",
        "--from-backlog",
        "-",
        "--message",
        "superseded before rollback",
    )
    assert sup.returncode == 0, sup.stdout + "\n" + sup.stderr
    assert "orig01" not in _release_blockers_section(repo)

    reopen = _run_aw(
        repo,
        "ipd",
        "set",
        "to-review",
        "orig01",
        "--allow-terminal-reopen",
        "--from-backlog",
        "bkl001",
        "--blocks-release",
        "next",
        "--message",
        "rollback retirement",
    )
    assert reopen.returncode == 0, reopen.stdout + "\n" + reopen.stderr

    pending_matches = list(
        (repo / ".aw" / "records" / "plans" / "pending").glob("*orig01*.ipd.md")
    )
    assert len(pending_matches) == 1
    assert "orig01" in _release_blockers_section(repo)


def test_abandonment_keeps_the_gate_visible(
    tmp_path: Path, _base_fixtures: dict[bool, Path]
) -> None:
    # Part 1: retiring as not-executed while keeping from_backlog blocks closing the source.
    repo_kept = _copy_fixture(_base_fixtures, tmp_path / "repo_kept")

    retire_kept = _run_aw(
        repo_kept,
        "ipd",
        "set",
        "not-executed",
        "orig01",
        "--message",
        "abandoned with link kept",
    )
    assert retire_kept.returncode == 0, retire_kept.stdout + "\n" + retire_kept.stderr

    close_kept = _run_aw(
        repo_kept, "backlog", "set", "done", "bkl001", "--message", "try closing source"
    )
    assert close_kept.returncode != 0

    # Part 2: fresh fixture where the only carrier is retired and unlinked.
    repo_unlinked = _copy_fixture(_base_fixtures, tmp_path / "repo_unlinked")

    retire_unlinked = _run_aw(
        repo_unlinked,
        "ipd",
        "set",
        "not-executed",
        "orig01",
        "--from-backlog",
        "-",
        "--message",
        "abandoned and unlinked",
    )
    assert retire_unlinked.returncode == 0, (
        retire_unlinked.stdout + "\n" + retire_unlinked.stderr
    )

    check_err = _run_aw(repo_unlinked, "check", "all")
    assert check_err.returncode != 0
    assert "check.graduation-incomplete" in (check_err.stdout + "\n" + check_err.stderr)

    reopen_bkl = _run_aw(
        repo_unlinked,
        "backlog",
        "set",
        "open",
        "bkl001",
        "--message",
        "reopened after plan abandonment",
    )
    assert reopen_bkl.returncode == 0, reopen_bkl.stdout + "\n" + reopen_bkl.stderr

    check_ok = _run_aw(repo_unlinked, "check", "all")
    assert check_ok.returncode == 0, check_ok.stdout + "\n" + check_ok.stderr
    assert "bkl001" in _release_blockers_section(repo_unlinked)

    close_reopened = _run_aw(
        repo_unlinked,
        "backlog",
        "set",
        "done",
        "bkl001",
        "--message",
        "try closing reopened release blocker",
    )
    assert close_reopened.returncode != 0


def test_superseded_gate_only_plan_is_flagged_until_replacement_links_with_supersedes(
    tmp_path: Path, _base_fixtures: dict[bool, Path]
) -> None:
    """Superseding a gate-only plan triggers check.superseded-plan-release-gate-dropped until a replacement links via --supersedes."""
    repo = _copy_fixture(_base_fixtures, tmp_path / "repo", with_backlog=False)
    assert "orig01" in _release_blockers_section(repo)

    sup = _run_aw(
        repo,
        "ipd",
        "set",
        "superseded",
        "orig01",
        "--message",
        "superseded gate-only plan",
        "--no-commit",
    )
    assert sup.returncode == 0, sup.stdout + "\n" + sup.stderr

    assert "orig01" not in _release_blockers_section(repo)
    check_err = _run_aw(repo, "check", "all")
    combined_err = check_err.stdout + "\n" + check_err.stderr
    assert check_err.returncode != 0, combined_err
    assert "check.superseded-plan-release-gate-dropped" in combined_err
    assert "orig01" in combined_err
    assert "next" in combined_err

    _create_plan_record(
        repo,
        id6="repl01",
        set_id="revrec",
        order=2,
        slug="gate-only-replacement-plan",
        status="draft",
    )

    link = _run_aw(
        repo,
        "ipd",
        "set",
        "to-review",
        "repl01",
        "--supersedes",
        "orig01",
        "--message",
        "replace gate-only plan",
        "--no-commit",
    )
    assert link.returncode == 0, link.stdout + "\n" + link.stderr

    ctx = artifact_meta.legacy_context(repo)
    repl_state = artifact_meta.read("repl01", project_context=ctx)
    assert repl_state.fields.get("supersedes") == "orig01"
    assert repl_state.fields.get("blocks_release") == "next"
    assert "repl01" in _release_blockers_section(repo)

    check_ok = _run_aw(repo, "check", "all")
    assert check_ok.returncode == 0, check_ok.stdout + "\n" + check_ok.stderr


def test_retired_dependency_target_is_flagged_until_dependent_retargets(
    tmp_path: Path, _base_fixtures: dict[bool, Path]
) -> None:
    """Live dependents carrying executed:<retired> (superseded or not-executed) fail aw check all until retargeted."""
    repo = _copy_fixture(_base_fixtures, tmp_path / "repo", with_backlog=False)

    _create_plan_record(
        repo,
        id6="orig02",
        set_id="revrec",
        order=2,
        slug="abandoned-prerequisite-plan",
        status="to-review",
    )
    _create_plan_record(
        repo,
        id6="repl01",
        set_id="revrec",
        order=3,
        slug="live-replacement-plan",
        status="draft",
    )
    _create_plan_record(
        repo,
        id6="dep001",
        set_id="downstream",
        order=1,
        slug="downstream-superseded-dependent",
        status="to-review",
        item_dependencies="executed:orig01",
    )
    _create_plan_record(
        repo,
        id6="dep002",
        set_id="downstream",
        order=2,
        slug="downstream-abandoned-dependent",
        status="to-review",
        item_dependencies="executed:orig02",
    )

    link = _run_aw(
        repo,
        "ipd",
        "set",
        "to-review",
        "repl01",
        "--supersedes",
        "orig01",
        "--message",
        "prepare replacement",
        "--no-commit",
    )
    assert link.returncode == 0, link.stdout + "\n" + link.stderr

    retire_sup = _run_aw(
        repo,
        "ipd",
        "set",
        "superseded",
        "orig01",
        "--message",
        "retired as superseded",
        "--no-commit",
    )
    assert retire_sup.returncode == 0, retire_sup.stdout + "\n" + retire_sup.stderr

    retire_ne = _run_aw(
        repo,
        "ipd",
        "set",
        "not-executed",
        "orig02",
        "--message",
        "retired as not-executed",
        "--no-commit",
    )
    assert retire_ne.returncode == 0, retire_ne.stdout + "\n" + retire_ne.stderr

    check_json = _run_aw(repo, "check", "all", "--json")
    assert check_json.returncode != 0, check_json.stdout + "\n" + check_json.stderr
    payload = json.loads(check_json.stdout)
    retired_diags = [
        d
        for d in (payload.get("diagnostics") or [])
        if d.get("rule") == "check.ipd-dependency-retired-target"
    ]
    assert len(retired_diags) == 2, payload
    by_loc = {d["location"]: d["detail"] for d in retired_diags}
    dep1_detail = next(v for k, v in by_loc.items() if "dep001" in k)
    dep2_detail = next(v for k, v in by_loc.items() if "dep002" in k)
    assert "executed:orig01" in dep1_detail and "superseded" in dep1_detail
    assert "executed:orig02" in dep2_detail and "not-executed" in dep2_detail

    for dep_id in ("dep001", "dep002"):
        retarget = _run_aw(
            repo, "ipd", "dependencies", "set", dep_id, "executed:repl01"
        )
        assert retarget.returncode == 0, retarget.stdout + "\n" + retarget.stderr

    check_ok = _run_aw(repo, "check", "all")
    assert check_ok.returncode == 0, check_ok.stdout + "\n" + check_ok.stderr


@pytest.mark.core
def test_unavailable_record_is_reported_not_guessed(
    tmp_path: Path, _base_fixtures: dict[bool, Path]
) -> None:
    repo = _copy_fixture(_base_fixtures, tmp_path / "repo")

    res = _run_aw(repo, "show", "39yif-yiv88")
    assert res.returncode != 0
    assert "no artifact matched selector" in (res.stdout + "\n" + res.stderr)
