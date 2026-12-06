"""Core behavioral tests for log-aware selectors and artifact_rename --to-id6 (89jor-wif76)."""

from __future__ import annotations

import argparse
import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import artifact_rename, cli, selectors

pytestmark = pytest.mark.core


def _init_log_repo(tmp_path: Path, *, name: str = "repo", git: bool = False) -> Path:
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
        ".aw/records/research",
        ".aw/records/releases",
        ".aw/records/prompts/pending",
        ".aw/records/walkthroughs",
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
    if git:
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    return repo


def _git_commit_all(repo: Path, msg: str = "fixture") -> None:
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", msg], cwd=repo, check=True)


def _create_log_record(
    repo: Path,
    id6: str,
    art_type: str,
    rel_path: str,
    fields: dict,
    body: str,
    *,
    bom: bool = False,
) -> Path:
    ctx = meta.legacy_context(repo)
    res = meta.create(
        id6,
        art_type,
        fields,
        body,
        destination=rel_path,
        dry_run=False,
        overwrite=True,
        project_context=ctx,
        actor={"tool": "test"},
    )
    assert res.get("committed") is True, res
    path = repo / ".aw" / "records" / rel_path
    if bom:
        path.write_text("\ufeff" + path.read_text(encoding="utf-8"), encoding="utf-8")
    return path


def _run_cli(repo: Path, argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main([*argv, "--dir", str(repo)])
        except SystemExit as exc:
            rc = int(exc.code or 0)
    return rc, out.getvalue(), err.getvalue()


def test_selectors_resolve_and_aw_find_status_across_log_format_types(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path)

    p_plan = _create_log_record(
        repo,
        "pln101",
        "ipd",
        "plans/pending/20261126-alph01-01-pln101-first-plan.ipd.md",
        {
            "status": "approved",
            "plan_role": "child",
            "set": "alph01",
            "order": 1,
            "title": "First Plan",
        },
        "# IPD: First Plan\n\n## Goal\n\nTest plan.\n",
        bom=True,
    )
    p_spec = _create_log_record(
        repo,
        "spc101",
        "spec",
        "specs/to-review/20261126-spc101-01-spc101-core.spec.md",
        {
            "status": "to-review",
            "set": "spc101",
            "order": 1,
            "title": "Core Spec",
        },
        "# Spec: Core Spec\n\n## Overview\n\nSpec body.\n",
    )
    p_backlog = _create_log_record(
        repo,
        "bkl101",
        "backlog",
        "backlog/open/20261126-bklset-01-bkl101-bug.backlog.md",
        {
            "status": "open",
            "set": "bklset",
            "priority": "high",
            "work_kind": "bug",
            "title": "Open Bug",
        },
        "# Open Bug\n\nDetails.\n",
    )
    p_research = _create_log_record(
        repo,
        "res101",
        "research",
        "research/20261126-resset-01-res101-study.research-report.md",
        {
            "status": "reference",
            "set": "resset",
            "order": 1,
            "research_kind": "research-report",
            "title": "Study",
        },
        "# Study\n\nFindings.\n",
    )
    p_release = _create_log_record(
        repo,
        "rel101",
        "release",
        "releases/20261126-relset-01-rel101-v1.release.md",
        {
            "status": "planned",
            "set": "relset",
            "order": 1,
            "title": "v1.0",
        },
        "# Release v1.0\n\nNotes.\n",
    )
    p_prompt = _create_log_record(
        repo,
        "prm101",
        "prompt",
        "prompts/pending/20261126-prmset-01-prm101-ask.prompt.md",
        {
            "status": "pending",
            "set": "prmset",
            "order": 1,
            "prompt_kind": "research",
            "title": "Ask",
        },
        "# Research Prompt\n\nInvestigate.\n",
    )

    cases = [
        ("plans", "approved", "pln101", "alph01", p_plan),
        ("specs", "to-review", "spc101", "spc101", p_spec),
        ("backlog", "open", "bkl101", "bklset", p_backlog),
        ("research", "reference", "res101", "resset", p_research),
        ("releases", "planned", "rel101", "relset", p_release),
        ("prompts", "pending", "prm101", "prmset", p_prompt),
    ]
    for rec_type, status_tok, id6, setid, expected_path in cases:
        res_st = selectors.resolve(repo, rec_type, status_tok)
        assert res_st.kind == selectors.MATCH_STATUS, (rec_type, res_st)
        assert res_st.paths == [expected_path.resolve()], (rec_type, res_st)

        res_id = selectors.resolve(repo, rec_type, id6)
        assert res_id.kind == selectors.MATCH_ID6, (rec_type, res_id)
        assert res_id.paths == [expected_path.resolve()], (rec_type, res_id)

        if setid != id6:
            res_set = selectors.resolve(repo, rec_type, setid)
            assert res_set.kind == selectors.MATCH_SETID, (rec_type, res_set)
            assert res_set.paths == [expected_path.resolve()], (rec_type, res_set)

        rc, out, err = _run_cli(repo, ["find", rec_type, status_tok, "--paths"])
        assert rc == 0, (rec_type, status_tok, out, err)
        assert expected_path.name in out, (rec_type, out)

    # _read_status on BOM-prefixed YAML mirror, managed prompt mirror, and legacy multi-word status
    assert selectors._read_status(p_plan.read_text(encoding="utf-8")) == "approved"
    assert selectors._read_status(p_prompt.read_text(encoding="utf-8")) == "pending"
    legacy_multi = (
        "# IPD: Old\n\n"
        "- Id: old101\n"
        "- Status: EXECUTED (approved by maintainer)\n\n"
        "## Goal\n\nLegacy.\n"
    )
    assert selectors._read_status(legacy_multi) == "executed"
    assert (
        selectors._read_status(
            "---\nKind: session-handoff\nStatus: draft\n---\n\n# Handoff\n"
        )
        is None
    )


def test_selectors_uncached_staged_prompt_fallback_and_legacy_multiword_plan(
    tmp_path: Path,
) -> None:
    # Repo without meta/ or index.db forces resolve._states() onto its read_text fallback.
    repo = tmp_path / "uncached_repo"
    prompts_dir = repo / ".aw" / "records" / "prompts" / "pending"
    plans_dir = repo / ".aw" / "records" / "plans" / "executed"
    prompts_dir.mkdir(parents=True)
    plans_dir.mkdir(parents=True)

    p_prompt = prompts_dir / "20261126-prset1-01-pr7701-staged.prompt.md"
    p_prompt.write_text(
        meta.render_in_file_mirror("pr7701", "prompt", "pending")
        + "# Prompt body\n\nAsk away.\n",
        encoding="utf-8",
    )
    p_legacy = plans_dir / "20260710-oldset-01-lg7701-old.ipd.md"
    p_legacy.write_text(
        "# IPD: Old\n\n- Id: lg7701\n- Status: EXECUTED (approved)\n\n## Goal\n\nDone.\n",
        encoding="utf-8",
    )

    res_pid = selectors.resolve(repo, "prompts", "pr7701")
    assert res_pid.kind == selectors.MATCH_ID6
    assert res_pid.paths == [p_prompt.resolve()]

    res_pst = selectors.resolve(repo, "prompts", "pending")
    assert res_pst.kind == selectors.MATCH_STATUS
    assert res_pst.paths == [p_prompt.resolve()]

    res_leg = selectors.resolve(repo, "plans", "executed")
    assert res_leg.kind == selectors.MATCH_STATUS
    assert res_leg.paths == [p_legacy.resolve()]


def test_selectors_declared_id6_and_id6_ownership_on_mirrors_reviews_and_log_refs(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path)

    p_plan = _create_log_record(
        repo,
        "ab12cd",
        "ipd",
        "plans/pending/20261126-demo-01-ab12cd-target.ipd.md",
        {"status": "to-review", "plan_role": "child", "set": "demo", "order": 1},
        "# IPD: Target\n\n## Goal\n\nTarget.\n",
        bom=True,
    )
    p_prompt = _create_log_record(
        repo,
        "pr12cd",
        "prompt",
        "prompts/pending/20261126-demo-01-pr12cd-staged.prompt.md",
        {"status": "pending", "set": "demo", "order": 1},
        "# Staged Prompt\n\nRun checks.\n",
    )
    p_foreign = _create_log_record(
        repo,
        "fg34hi",
        "ipd",
        "plans/pending/20261126-demo-02-fg34hi-other.ipd.md",
        {"status": "draft", "plan_role": "child", "set": "demo", "order": 2},
        "# IPD: Other\n\nMentions ab12cd in prose only.\n",
    )

    # Staged prompt and BOM-prefixed YAML mirror declare their own id6 -> OWNERSHIP_DECLARED
    assert selectors.declared_id6(p_prompt) == "pr12cd"
    assert selectors.declares_id6(p_prompt, "pr12cd") is True
    assert selectors.id6_ownership(p_prompt, "pr12cd") == selectors.OWNERSHIP_DECLARED

    assert selectors.declared_id6(p_plan) == "ab12cd"
    assert selectors.id6_ownership(p_plan, "ab12cd") == selectors.OWNERSHIP_DECLARED

    # Foreign mirror with no typed reference -> OWNERSHIP_FOREIGN_ID
    assert (
        selectors.id6_ownership(p_foreign, "ab12cd") == selectors.OWNERSHIP_FOREIGN_ID
    )

    # Spec 45xew-rij49 Section 4.1a .review.md YAML mirror -> OWNERSHIP_REFERENCE (not SLOT_ONLY)
    p_review = (
        repo
        / ".aw"
        / "records"
        / "reviews"
        / "20261126-demo-01-ab12cd-target.review.md"
    )
    p_review.write_text(
        "\ufeff"
        + meta.render_review_mirror("ab12cd", "ipd", review_ref="20261126-demo-01")
        + "# Plan Review\n\n## Round 1\n",
        encoding="utf-8",
    )
    assert selectors.declared_id6(p_review) is None
    assert selectors._declares_typed_subject(p_review, "ab12cd") is True
    assert selectors.id6_ownership(p_review, "ab12cd") == selectors.OWNERSHIP_REFERENCE

    # Unmirrored file with foreign id6 in filename slot and no typed subject -> OWNERSHIP_SLOT_ONLY
    p_slot_only = (
        repo
        / ".aw"
        / "records"
        / "walkthroughs"
        / "20261126-demo-01-ab12cd-stray.walkthrough.md"
    )
    p_slot_only.write_text("# Stray note\n\nNo mirror, no subject.\n", encoding="utf-8")
    assert (
        selectors.id6_ownership(p_slot_only, "ab12cd") == selectors.OWNERSHIP_SLOT_ONLY
    )

    # Log-backed typed references under tmp_path (resolved from path's owning repo, not CWD)
    p_wt_ref = _create_log_record(
        repo,
        "wk56jk",
        "walkthrough",
        "walkthroughs/20261126-demo-01-wk56jk-walk.walkthrough.md",
        {
            "set": "demo",
            "order": 1,
            "target_id": "[ab12cd](plans/pending/target.ipd.md)",
        },
        "# Walkthrough\n\nNotes.\n",
    )
    assert selectors._declares_typed_subject(p_wt_ref, "ab12cd") is True
    assert selectors.id6_ownership(p_wt_ref, "ab12cd") == selectors.OWNERSHIP_REFERENCE
    assert selectors._declares_typed_subject(p_wt_ref, "fg34hi") is False
    assert selectors.id6_ownership(p_wt_ref, "fg34hi") == selectors.OWNERSHIP_FOREIGN_ID

    p_plan_from_spec = _create_log_record(
        repo,
        "pl78mn",
        "ipd",
        "plans/pending/20261126-demo-03-pl78mn-child.ipd.md",
        {
            "status": "draft",
            "plan_role": "child",
            "set": "demo",
            "order": 3,
            "from_spec": "ab12cd",
        },
        "# IPD: Child\n\n## Goal\n\nImplements spec.\n",
    )
    assert selectors._declares_typed_subject(p_plan_from_spec, "ab12cd") is True
    assert (
        selectors.id6_ownership(p_plan_from_spec, "ab12cd")
        == selectors.OWNERSHIP_REFERENCE
    )


def test_artifact_rename_to_id6_spec_walkthrough_prompt_and_idempotence(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path, git=True)
    specs_dir = repo / ".aw" / "records" / "specs"
    wt_dir = repo / ".aw" / "records" / "walkthroughs"
    prompts_dir = repo / ".aw" / "records" / "prompts" / "pending"

    # 1. Legacy spec with bullets
    legacy_spec = specs_dir / "20260701-1200-01-legacy-spec.spec.md"
    legacy_spec.write_text(
        "# Spec: Legacy Spec\n\n"
        "- Date: 2026-07-01\n"
        "- Status: reviewed\n"
        "- Author: reviewer\n\n"
        "## Overview\n\n"
        "Spec body stays intact.\n",
        encoding="utf-8",
    )

    # 2. Dated walkthrough with bullets
    dated_wt = wt_dir / "20260821-probe-rescope.walkthrough.md"
    dated_wt.write_text(
        "# Probe Walkthrough\n\n"
        "- Date: 2026-08-21\n"
        "- Author: tester\n\n"
        "## Why\n\n"
        "Walkthrough body.\n",
        encoding="utf-8",
    )

    # 3. Bulletless walkthrough
    bulletless_body = (
        "# Decision Log\n\nAuthor: tester\nDate: 2026-08-23\n\n## Decisions\n\nx\n"
    )
    bulletless_wt = wt_dir / "20260823-bulletless-notes.walkthrough.md"
    bulletless_wt.write_text(bulletless_body, encoding="utf-8")

    # 4. Legacy prompt with aw-prompt comment
    legacy_prompt = prompts_dir / "20260701-1200-01-legacy-ask.prompt.md"
    legacy_prompt.write_text(
        "<!-- aw-prompt: Kind: research | Status: pending | Created: 2026-07-01 . "
        + meta.PROMPT_METADATA_TRAILER
        + " -->\n# Prompt Title\n\nPrompt instructions.\n",
        encoding="utf-8",
    )

    # 5. Commentless prompt
    commentless_body = "# Bare Prompt\n\nJust prose.\n"
    commentless_prompt = prompts_dir / "20260701-1200-02-bare-ask.prompt.md"
    commentless_prompt.write_text(commentless_body, encoding="utf-8")

    # 6. Already-clustered log-format spec
    clustered_spec = _create_log_record(
        repo,
        "o3bq8p",
        "spec",
        "specs/20260701-o3bq8p-01-o3bq8p-already.spec.md",
        {"status": "reviewed", "set": "o3bq8p", "order": 1, "title": "Already"},
        "# Spec: Already\n\n## Overview\n\nUnchanged.\n",
    )
    clustered_before = clustered_spec.read_text(encoding="utf-8")
    clustered_log_before = (
        repo / ".aw" / "records" / "meta" / "o3bq8p.jsonl"
    ).read_text(encoding="utf-8")

    _git_commit_all(repo)

    # Preview on legacy spec prints "would inject" and makes no changes
    rc, out, err = _run_cli(repo, ["rename", "specs", legacy_spec.name, "--to-id6"])
    assert rc == 0, out + err
    assert "would inject" in out
    assert legacy_spec.exists()

    # Apply on legacy spec via run_rename_generic to inspect MutationResult.touched_paths + output
    buf = io.StringIO()
    with redirect_stdout(buf):
        spec_res = artifact_rename.run_rename_generic(
            argparse.Namespace(
                dir=str(repo),
                id=legacy_spec.name,
                to_id6=True,
                apply=True,
                no_refs=False,
                yes=True,
                emit_human=True,
            ),
            "specs",
        )
    spec_out = buf.getvalue()
    assert spec_res.rc == 0, (spec_res, spec_out)
    assert "FILENAME ONLY" not in spec_out
    assert not legacy_spec.exists()
    spec_id6 = spec_res.targets[0].id6
    assert spec_id6
    new_spec = specs_dir / f"20260701-legacy-spec-01-{spec_id6}-legacy-spec.spec.md"
    assert new_spec.is_file()
    new_spec_text = new_spec.read_text(encoding="utf-8")
    assert meta.read_mirror_id6(new_spec_text) == spec_id6
    assert "\n- Date:" not in new_spec_text
    assert "\n- Status:" not in new_spec_text
    assert "\n- Author:" not in new_spec_text
    assert "Spec body stays intact." in new_spec_text
    spec_log_rel = f".aw/records/meta/{spec_id6}.jsonl"
    assert spec_log_rel in spec_res.touched_paths
    spec_log = repo / spec_log_rel
    assert spec_log.is_file()
    spec_state = meta.read(spec_id6, project_context=meta.legacy_context(repo))
    assert spec_state.type == "spec"
    assert spec_state.status == "reviewed"
    assert spec_state.set_id == "legacy-spec"
    assert spec_state.fields.get("author") == "reviewer"

    # Apply on dated bulleted walkthrough: creates type == "walkthrough" with NO status field
    buf = io.StringIO()
    with redirect_stdout(buf):
        wt_res = artifact_rename.run_rename_generic(
            argparse.Namespace(
                dir=str(repo),
                id=str(dated_wt),
                to_id6=True,
                apply=True,
                no_refs=False,
                yes=True,
                emit_human=True,
            ),
            "walkthroughs",
        )
    wt_out = buf.getvalue()
    assert wt_res.rc == 0, (wt_res, wt_out)
    assert "FILENAME ONLY" not in wt_out
    wt_id6 = wt_res.targets[0].id6
    new_wt = wt_dir / f"20260821-probe-rescope-01-{wt_id6}-probe-rescope.walkthrough.md"
    assert new_wt.is_file()
    new_wt_text = new_wt.read_text(encoding="utf-8")
    assert meta.read_mirror_id6(new_wt_text) == wt_id6
    assert "status:" not in new_wt_text.split("---", 2)[1]
    assert "\n- Date:" not in new_wt_text
    assert "\n- Author:" not in new_wt_text
    assert "Walkthrough body." in new_wt_text
    wt_log_rel = f".aw/records/meta/{wt_id6}.jsonl"
    assert wt_log_rel in wt_res.touched_paths
    wt_state = meta.read(wt_id6, project_context=meta.legacy_context(repo))
    assert wt_state.type == "walkthrough"
    assert wt_state.status is None
    assert wt_state.set_id == "probe-rescope"
    assert "status" not in wt_state.fields

    # Bulletless walkthrough: prints FILENAME ONLY, renames filename-only, no body edit, no log
    rc, bl_prev, err = _run_cli(
        repo, ["rename", "walkthroughs", str(bulletless_wt), "--to-id6"]
    )
    assert rc == 0, bl_prev + err
    assert "FILENAME ONLY" in bl_prev
    assert "would inject" not in bl_prev

    buf = io.StringIO()
    with redirect_stdout(buf):
        bl_res = artifact_rename.run_rename_generic(
            argparse.Namespace(
                dir=str(repo),
                id=str(bulletless_wt),
                to_id6=True,
                apply=True,
                no_refs=False,
                yes=True,
                emit_human=True,
            ),
            "walkthroughs",
        )
    bl_out = buf.getvalue()
    assert bl_res.rc == 0, (bl_res, bl_out)
    assert "FILENAME ONLY" in bl_out
    bl_id6 = bl_res.targets[0].id6
    new_bl = wt_dir / f"20260823-bulletless-01-{bl_id6}-bulletless-notes.walkthrough.md"
    assert new_bl.is_file()
    assert new_bl.read_text(encoding="utf-8") == bulletless_body
    assert not (repo / ".aw" / "records" / "meta" / f"{bl_id6}.jsonl").exists()

    # Legacy prompt with aw-prompt comment: initializes log, replaces comment cleanly (no duplicate)
    buf = io.StringIO()
    with redirect_stdout(buf):
        pr_res = artifact_rename.run_rename_generic(
            argparse.Namespace(
                dir=str(repo),
                id=legacy_prompt.name,
                to_id6=True,
                apply=True,
                no_refs=False,
                yes=True,
                emit_human=True,
            ),
            "prompts",
        )
    assert pr_res.rc == 0, (pr_res, buf.getvalue())
    pr_id6 = pr_res.targets[0].id6
    new_pr = prompts_dir / f"20260701-legacy-ask-01-{pr_id6}-legacy-ask.prompt.md"
    assert new_pr.is_file()
    new_pr_text = new_pr.read_text(encoding="utf-8")
    assert meta.read_mirror_id6(new_pr_text) == pr_id6
    assert new_pr_text.count("<!--") == 1
    assert "Prompt instructions." in new_pr_text
    assert f".aw/records/meta/{pr_id6}.jsonl" in pr_res.touched_paths
    pr_state = meta.read(pr_id6, project_context=meta.legacy_context(repo))
    assert pr_state.type == "prompt"
    assert pr_state.status == "pending"
    assert pr_state.set_id == "legacy-ask"

    # Commentless prompt: filename-only, body untouched, no log created
    buf = io.StringIO()
    with redirect_stdout(buf):
        cp_res = artifact_rename.run_rename_generic(
            argparse.Namespace(
                dir=str(repo),
                id=commentless_prompt.name,
                to_id6=True,
                apply=True,
                no_refs=False,
                yes=True,
                emit_human=True,
            ),
            "prompts",
        )
    assert cp_res.rc == 0, (cp_res, buf.getvalue())
    assert "FILENAME ONLY" in buf.getvalue()
    cp_id6 = cp_res.targets[0].id6
    new_cp = prompts_dir / f"20260701-bare-ask-01-{cp_id6}-bare-ask.prompt.md"
    assert new_cp.read_text(encoding="utf-8") == commentless_body
    assert not (repo / ".aw" / "records" / "meta" / f"{cp_id6}.jsonl").exists()

    # Already-clustered log-format spec: preview reports "no re-mint", apply leaves files unchanged
    rc, idemp_prev, err = _run_cli(repo, ["rename", "specs", "o3bq8p", "--to-id6"])
    assert rc == 0, idemp_prev + err
    assert "no re-mint" in idemp_prev
    rc, idemp_apply, err = _run_cli(
        repo, ["rename", "specs", "o3bq8p", "--to-id6", "--apply", "--no-commit"]
    )
    assert rc == 0, idemp_apply + err
    assert clustered_spec.read_text(encoding="utf-8") == clustered_before
    assert (repo / ".aw" / "records" / "meta" / "o3bq8p.jsonl").read_text(
        encoding="utf-8"
    ) == clustered_log_before


def test_artifact_rename_to_id6_rolls_back_git_mv_on_create_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_log_repo(tmp_path, git=True)
    specs_dir = repo / ".aw" / "records" / "specs"
    legacy_spec = specs_dir / "20260701-1200-01-rollback-spec.spec.md"
    orig_text = "# Spec: Rollback\n\n- Date: 2026-07-01\n- Status: draft\n\n## Overview\n\nKeep me.\n"
    legacy_spec.write_text(orig_text, encoding="utf-8")
    _git_commit_all(repo)

    # Case 1: artifact_meta.create raises an exception -> git_mv is rolled back, exit 2
    def _raise_create(*_args, **_kwargs):
        raise ValueError("simulated log refusal")

    monkeypatch.setattr(meta, "create", _raise_create)
    res_exc = artifact_rename.run_rename_generic(
        argparse.Namespace(
            dir=str(repo),
            id=legacy_spec.name,
            to_id6=True,
            apply=True,
            no_refs=True,
            yes=True,
            emit_human=False,
        ),
        "specs",
    )
    assert res_exc.rc == 2
    assert res_exc.diagnostics[0].rule == "meta-validation-error"
    assert legacy_spec.is_file()
    assert legacy_spec.read_text(encoding="utf-8") == orig_text
    assert list(specs_dir.glob("*.spec.md")) == [legacy_spec]

    # Case 2: artifact_meta.create returns committed=False -> git_mv is rolled back, exit 2
    monkeypatch.setattr(
        meta, "create", lambda *_a, **_kw: {"committed": False, "error": "busy"}
    )
    res_uncommitted = artifact_rename.run_rename_generic(
        argparse.Namespace(
            dir=str(repo),
            id=legacy_spec.name,
            to_id6=True,
            apply=True,
            no_refs=True,
            yes=True,
            emit_human=False,
        ),
        "specs",
    )
    assert res_uncommitted.rc == 2
    assert res_uncommitted.diagnostics[0].rule == "meta-validation-error"
    assert legacy_spec.is_file()
    assert list(specs_dir.glob("*.spec.md")) == [legacy_spec]


def test_artifact_rename_existing_type_id6s_and_read_existing_id6_cover_mirrors(
    tmp_path: Path,
) -> None:
    repo = _init_log_repo(tmp_path)
    specs_dir = repo / ".aw" / "records" / "specs"
    prompts_dir = repo / ".aw" / "records" / "prompts" / "pending"

    # Unclustered filenames whose only id6 declaration is in the YAML or managed-prompt mirror
    sp_yaml = specs_dir / "20260701-1200-01-yaml-only.spec.md"
    sp_yaml.write_text(
        "\ufeff" + meta.render_in_file_mirror("ym1234", "spec", "draft") + "# Spec\n",
        encoding="utf-8",
    )
    sp_bullet = specs_dir / "20260701-1200-02-bullet-only.spec.md"
    sp_bullet.write_text("# Spec\n\n- Id: bl5678\n- Status: draft\n", encoding="utf-8")

    pr_managed = prompts_dir / "20260701-1200-01-managed.prompt.md"
    pr_managed.write_text(
        meta.render_in_file_mirror("pm1234", "prompt", "pending") + "# Prompt\n",
        encoding="utf-8",
    )
    pr_legacy = prompts_dir / "20260701-1200-02-legacy.prompt.md"
    pr_legacy.write_text(
        "<!-- aw-prompt: Kind: research | Id: pl5678 | Status: pending -->\n# Prompt\n",
        encoding="utf-8",
    )

    assert artifact_rename._read_existing_id6(sp_yaml, "specs") == "ym1234"
    assert artifact_rename._read_existing_id6(sp_bullet, "specs") == "bl5678"
    assert artifact_rename._read_existing_id6(pr_managed, "prompts") == "pm1234"
    assert artifact_rename._read_existing_id6(pr_legacy, "prompts") == "pl5678"

    spec_ids = artifact_rename._existing_type_id6s(repo, "specs")
    assert {"ym1234", "bl5678"}.issubset(spec_ids)

    prompt_ids = artifact_rename._existing_type_id6s(repo, "prompts")
    assert {"pm1234", "pl5678"}.issubset(prompt_ids)
