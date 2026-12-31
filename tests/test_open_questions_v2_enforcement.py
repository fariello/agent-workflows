"""Behavioral tests for post-cutover aw.question/v2 enforcement and non-human OQ owner rejection.

Covers IPD `54suy-gox90` (Set `oqv2scaffold`, Order 02):
- `config.KNOWN_FEATURE_CUTOVERS["open_questions_v2"]` registration and `sync_cutovers_on_install`
- `open_questions.NON_HUMAN_OQ_OWNERS`, `is_non_human_oq_owner`, and `plan_requires_v2_open_questions`
- `IPD-Q503` enforcement in `ipd_lint` (`aw ipd lint`) and `status_set` (`aw ipd set` / `aw set`)
- `IPD-Q502` remediation guidance pointing to `aw oq add <id6> --from-json <FILE|->`
- Grandfathering of pre-cutover plans, terminal plans, and unstamped repositories
- Backward compatibility of `aw specs check` (`specs._check_spec_v2_open_questions`)
"""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import cli
from agent_workflows import config as cfg
from agent_workflows import ipd_lint
from agent_workflows import open_questions as oq
from agent_workflows import question_schema as qschema
from tests.record_builder import RecordBuilder


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )


def _run_cli(argv: List[str]) -> Tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _init_repo(
    tmp_path: Path,
    *,
    name: str = "repo",
    cutover_date: Optional[str] = "2026-12-31",
) -> Path:
    repo = (tmp_path / name).resolve()
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "commit.gpgsign", "false")
    _git(repo, "branch", "-M", "main")
    (repo / ".gitignore").write_text(".aw/state/\n.aw/worktrees/\n", encoding="utf-8")

    cutovers: Dict[str, str] = {
        "carrier_obligations": "2026-09-19",
        "dependency_schema": "2026-09-01",
    }
    if cutover_date is not None:
        cutovers["open_questions_v2"] = cutover_date

    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "metadata_schema": 2,
                "cutovers": cutovers,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    for sub in ("pending", "executed", "superseded", "not-executed", "reusable"):
        (repo / ".aw" / "records" / "plans" / sub).mkdir(parents=True, exist_ok=True)
    for sub in (
        "draft",
        "to-review",
        "reviewed",
        "approved",
        "implementing",
        "implemented",
        "deferred",
        "parked",
        "superseded",
    ):
        (repo / ".aw" / "records" / "specs" / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "reviews").mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    return repo


def _plan_body(
    *,
    open_questions_body: str = "None.",
    extra_gate_prose: str = "Execute after approval.",
) -> str:
    return (
        "## Goal\n\n"
        "Exercise open_questions_v2 enforcement.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "Execution-state rule: mark after performing.\n\n"
        "### Task group 1: Work\n\n"
        "- [ ] E-01 Update README.md.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: README.md updated.\n"
        "  - Action receipt:\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "- Follow repo conventions.\n\n"
        "## Findings\n\n"
        "- None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. Apply E-01.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "- None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "- `python3 -m pytest`\n\n"
        "## Spec / documentation sync\n\n"
        "- N/A.\n\n"
        "## Open questions\n\n"
        f"{open_questions_body}\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "Validation-state rule: inspect evidence in a separate pass.\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: Paste pytest output.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: single focused change.\n\n"
        f"{extra_gate_prose}\n"
    )


def _create_plan(
    repo: Path,
    *,
    id6: str,
    when: str,
    status: str = "draft",
    disposition: str = "pending",
    open_questions_body: str = "None.",
    extra_gate_prose: str = "Execute after approval.",
) -> Path:
    path = RecordBuilder(repo).plan(
        title=f"Plan {id6}",
        slug=f"plan-{id6}",
        when=when,
        plan_role="child",
        status=status,
        disposition=disposition,
        work_kind="feature",
        priority="medium",
        set="oqdemo",
        order=1,
        id6=id6,
        scope_paths="README.md",
        item_dependencies="none",
        body=_plan_body(
            open_questions_body=open_questions_body,
            extra_gate_prose=extra_gate_prose,
        ),
    )
    assert isinstance(path, Path)
    return path


def _v2_payload(
    artifact_id: str,
    *,
    qid: str = "OQ-01",
    set_id: str = "oqdemo",
    blocking: bool = False,
    owner: Optional[str] = "maintainer",
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "schema": qschema.QUESTION_SCHEMA_V2,
        "qid": qid,
        "artifact_id": artifact_id,
        "set_id": set_id,
        "question_kind": "choice",
        "subject_and_purpose": "Choose the default output format for reports.",
        "evidence": ["Measured existing CLI callers in the repository."],
        "options": [
            {
                "label": "Keep plain text default",
                "description": "Matches existing terminal workflows.",
            },
            {
                "label": "Switch default to JSON",
                "description": "Improves script parsing at the cost of human readability.",
            },
        ],
        "recommendation": {
            "option": 1,
            "reason": "Preserves backward compatibility for terminal users.",
            "strength": "strong",
        },
        "uncertainty": None,
        "blocking": blocking,
        "allow_free_text": True,
        "clarifies_question_id": None,
    }
    if owner is not None:
        payload["owner"] = owner
    return payload


@pytest.mark.core
def test_open_questions_v2_cutover_registration_and_sync(tmp_path: Path) -> None:
    assert "open_questions_v2" in cfg.KNOWN_FEATURE_CUTOVERS
    assert cfg.KNOWN_FEATURE_CUTOVERS["open_questions_v2"] == "2026-12-31"

    repo = _init_repo(tmp_path, name="sync_repo", cutover_date=None)
    assert cfg.resolve_cutover_date(repo, "open_questions_v2", compact=True) is None

    stamped = cfg.sync_cutovers_on_install(repo, install_timestamp="2026-12-31")
    assert stamped["open_questions_v2"] == "2026-12-31"
    assert (
        cfg.resolve_cutover_date(repo, "open_questions_v2", compact=True) == "20261231"
    )

    # Re-running sync must never move an already-established cutover boundary.
    again = cfg.sync_cutovers_on_install(repo, install_timestamp="2027-02-15")
    assert again["open_questions_v2"] == "2026-12-31"
    assert (
        cfg.resolve_cutover_date(repo, "open_questions_v2", compact=True) == "20261231"
    )


@pytest.mark.parametrize(
    "owner",
    [
        "executor",
        "Executor",
        "agent",
        "AGENT",
        "worker",
        "runner",
        "bot",
        "automation",
        "executor (agent)",
        "agent/executor",
        "executor / worker",
        "`executor`",
    ],
)
def test_is_non_human_oq_owner_rejects_automated_actors(owner: str) -> None:
    assert oq.is_non_human_oq_owner(owner) is True


@pytest.mark.parametrize(
    "owner",
    [
        "human",
        "maintainer",
        "user",
        "plan author",
        "ops team",
        "test author",
        "agent-workflows maintainer",
        "human (not agent)",
        "none",
        "None",
        "",
        "   ",
        None,
    ],
)
def test_is_non_human_oq_owner_accepts_human_and_empty_owners(
    owner: Optional[str],
) -> None:
    assert oq.is_non_human_oq_owner(owner) is False


@pytest.mark.core
def test_plan_requires_v2_open_questions_cutover_boundaries(tmp_path: Path) -> None:
    stamped_repo = _init_repo(tmp_path, name="stamped", cutover_date="2026-12-31")
    unstamped_repo = _init_repo(tmp_path, name="unstamped", cutover_date=None)

    # Post-cutover (on or after boundary), both hyphenated and compact formats.
    assert oq.plan_requires_v2_open_questions(stamped_repo, "2026-12-31") is True
    assert oq.plan_requires_v2_open_questions(stamped_repo, "20261231") is True
    assert oq.plan_requires_v2_open_questions(stamped_repo, "2027-01-05") is True
    assert oq.plan_requires_v2_open_questions(stamped_repo, "20270105") is True

    # Pre-cutover is grandfathered.
    assert oq.plan_requires_v2_open_questions(stamped_repo, "2026-12-30") is False
    assert oq.plan_requires_v2_open_questions(stamped_repo, "20261230") is False

    # Missing repo_root, missing/unparseable date, and unstamped repos fail open (False).
    assert oq.plan_requires_v2_open_questions(None, "2026-12-31") is False
    assert oq.plan_requires_v2_open_questions(stamped_repo, None) is False
    assert oq.plan_requires_v2_open_questions(stamped_repo, "") is False
    assert oq.plan_requires_v2_open_questions(stamped_repo, "not-a-date") is False
    assert oq.plan_requires_v2_open_questions(stamped_repo, "2026-12") is False
    assert oq.plan_requires_v2_open_questions(unstamped_repo, "2026-12-31") is False
    assert oq.plan_requires_v2_open_questions(unstamped_repo, "20261231") is False


def test_pre_cutover_and_unstamped_repos_remain_grandfathered(tmp_path: Path) -> None:
    legacy_oq = (
        "### OQ-01: Implementation note\n\n"
        "- Blocking: no\n"
        "- Status: open\n"
        "- Owner: executor\n"
        "- Resolution or deferral rationale: Executor can pick either helper.\n"
    )

    # Pre-cutover plan in a stamped repository.
    stamped_repo = _init_repo(tmp_path, name="pre_cutover", cutover_date="2026-12-31")
    pre_plan = _create_plan(
        stamped_repo,
        id6="pre001",
        when="2026-12-30",
        status="draft",
        open_questions_body=legacy_oq,
    )
    res_pre = ipd_lint.lint_file(pre_plan, checkpoint="author")
    assert all(
        d.code != ipd_lint.C_OQ_V2_REQUIRED for d in res_pre.diagnostics
    ), res_pre.diagnostics

    rc_pre, out_pre, err_pre = _run_cli(
        [
            "ipd",
            "set",
            "to-review",
            "pre001",
            "--dir",
            str(stamped_repo),
            "--yes",
            "--no-commit",
            "--no-color",
        ]
    )
    assert rc_pre == 0, f"stdout={out_pre}\nstderr={err_pre}"

    # Post-cutover date in an unstamped repository (fail-open).
    unstamped_repo = _init_repo(tmp_path, name="unstamped_lint", cutover_date=None)
    un_plan = _create_plan(
        unstamped_repo,
        id6="uns002",
        when="2026-12-31",
        status="draft",
        open_questions_body=legacy_oq,
    )
    res_un = ipd_lint.lint_file(un_plan, checkpoint="author")
    assert all(
        d.code != ipd_lint.C_OQ_V2_REQUIRED for d in res_un.diagnostics
    ), res_un.diagnostics

    rc_un, out_un, err_un = _run_cli(
        [
            "ipd",
            "set",
            "to-review",
            "uns002",
            "--dir",
            str(unstamped_repo),
            "--yes",
            "--no-commit",
            "--no-color",
        ]
    )
    assert rc_un == 0, f"stdout={out_un}\nstderr={err_un}"


@pytest.mark.core
def test_post_cutover_legacy_markdown_oq_fails_lint_and_both_set_spellings(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path, name="post_legacy", cutover_date="2026-12-31")
    legacy_oq = (
        "### OQ-01: Which retention window should be default?\n\n"
        "- Blocking: no\n"
        "- Status: open\n"
        "- Owner: maintainer\n"
        "- Resolution or deferral rationale: Leaning toward 30 days.\n"
    )
    plan_path = _create_plan(
        repo,
        id6="leg001",
        when="2026-12-31",
        status="draft",
        open_questions_body=legacy_oq,
    )

    # 1. aw ipd lint refuses with IPD-Q503 pointing to `aw oq add <id6> --from-json <FILE|->`.
    rc_lint, out_lint, err_lint = _run_cli(
        ["ipd", "lint", "--phase", "author", str(plan_path)]
    )
    combined_lint = out_lint + "\n" + err_lint
    assert rc_lint == 1, combined_lint
    assert ipd_lint.C_OQ_V2_REQUIRED in combined_lint
    assert "aw oq add leg001 --from-json <FILE|->" in combined_lint

    # 2. aw ipd set to-review refuses with exit 1 and IPD-Q503 without mutating status.
    rc_ipd_set, out_ipd_set, err_ipd_set = _run_cli(
        [
            "ipd",
            "set",
            "to-review",
            "leg001",
            "--dir",
            str(repo),
            "--yes",
            "--no-commit",
            "--no-color",
        ]
    )
    combined_ipd_set = out_ipd_set + "\n" + err_ipd_set
    assert rc_ipd_set == 1, combined_ipd_set
    assert ipd_lint.C_OQ_V2_REQUIRED in combined_ipd_set
    assert "aw oq add leg001 --from-json <FILE|->" in combined_ipd_set

    # 3. aw set plans to-review refuses identically and --json stays clean valid JSON.
    rc_aw_set, out_aw_set, err_aw_set = _run_cli(
        [
            "set",
            "plans",
            "to-review",
            "leg001",
            "--dir",
            str(repo),
            "--yes",
            "--no-commit",
            "--json",
        ]
    )
    assert rc_aw_set == 1, f"stdout={out_aw_set}\nstderr={err_aw_set}"
    parsed = json.loads(out_aw_set)
    serialized = json.dumps(parsed)
    assert ipd_lint.C_OQ_V2_REQUIRED in serialized
    assert "aw oq add leg001 --from-json <FILE|->" in serialized

    # Verify plan remained `draft` (refused before writing).
    ctx = meta.legacy_context(repo)
    st = meta.read("leg001", project_context=ctx)
    assert st.status == "draft"

    # 4. Transitions into `reviewed`, `approved`, and `auto-approved` also refuse IPD-Q503.
    from agent_workflows import status_set
    import argparse

    for pid, cur_st, target_st in (
        ("trr001", "to-review", "reviewed"),
        ("tra002", "reviewed", "approved"),
        ("trb003", "reviewed", "auto-approved"),
    ):
        p = _create_plan(
            repo,
            id6=pid,
            when="2026-12-31",
            status=cur_st,
            open_questions_body=legacy_oq,
        )
        if target_st in ("approved", "auto-approved"):
            meta.append(
                pid,
                [
                    {
                        "op": "review",
                        "round": 1,
                        "review_kind": "gate",
                        "verdict": "APPROVE",
                        "readiness": "go-pending-approval",
                        "observed_day": "2026-12-31",
                        "reviewer": "agent/test",
                        "message": "APPROVE",
                    }
                ],
                dry_run=False,
                project_context=ctx,
                actor={"tool": "test"},
            )
        rec = status_set.read_artifact_record(p, repo, "plans")
        assert rec is not None
        ok, reason = status_set.validate_transition_allowed(
            rec,
            target_st,
            argparse.Namespace(by_human=True, allow_open_questions=False),
            repo_root=repo,
        )
        assert not ok, f"expected refusal for {cur_st} -> {target_st}"
        assert reason is not None
        assert ipd_lint.C_OQ_V2_REQUIRED in reason
        assert f"aw oq add {pid} --from-json <FILE|->" in reason


@pytest.mark.parametrize("bad_owner", ["executor", "agent", "agent/executor"])
def test_post_cutover_non_human_owner_fails_for_v2_and_legacy(
    tmp_path: Path, bad_owner: str
) -> None:
    repo = _init_repo(
        tmp_path,
        name=f"nonhuman_{bad_owner.replace('/', '_')}",
        cutover_date="2026-12-31",
    )
    ctx = meta.legacy_context(repo)

    # (a) Structured v2 question carrying a non-human owner fails lint and status_set with IPD-Q503.
    v2_id = "v2n001"
    v2_plan = _create_plan(
        repo,
        id6=v2_id,
        when="2026-12-31",
        status="draft",
        open_questions_body="None.",
    )
    oq.add_question(
        repo,
        v2_id,
        _v2_payload(v2_id, qid="OQ-01", blocking=False, owner=bad_owner),
        actor="agent/test",
        project_context=ctx,
    )

    res_v2 = ipd_lint.lint_file(v2_plan, checkpoint="author")
    q503_v2 = [d for d in res_v2.diagnostics if d.code == ipd_lint.C_OQ_V2_REQUIRED]
    assert (
        q503_v2
    ), f"expected IPD-Q503 for v2 owner={bad_owner!r}: {res_v2.diagnostics}"
    assert any("human decision-makers" in d.message for d in q503_v2)

    rc_set, out_set, err_set = _run_cli(
        [
            "ipd",
            "set",
            "to-review",
            v2_id,
            "--dir",
            str(repo),
            "--yes",
            "--no-commit",
            "--no-color",
        ]
    )
    combined_set = out_set + "\n" + err_set
    assert rc_set == 1, combined_set
    assert ipd_lint.C_OQ_V2_REQUIRED in combined_set
    assert f"aw oq add {v2_id} --from-json <FILE|->" in combined_set

    # (b) Legacy Markdown entry carrying a non-human owner emits both format and owner IPD-Q503 diagnostics.
    leg_id = "lgh002"
    leg_plan = _create_plan(
        repo,
        id6=leg_id,
        when="2026-12-31",
        status="draft",
        open_questions_body=(
            "### OQ-01: Should we cache the lookup?\n\n"
            "- Blocking: no\n"
            "- Status: open\n"
            f"- Owner: {bad_owner}\n"
            "- Resolution or deferral rationale: Executor decides during coding.\n"
        ),
    )
    res_leg = ipd_lint.lint_file(leg_plan, checkpoint="author")
    q503_leg = [d for d in res_leg.diagnostics if d.code == ipd_lint.C_OQ_V2_REQUIRED]
    assert len(q503_leg) == 2, q503_leg
    assert any("legacy Markdown" in d.message for d in q503_leg)
    assert any("non-human Owner" in d.message for d in q503_leg)


@pytest.mark.core
def test_post_cutover_valid_human_owned_v2_question_passes_lint_and_set(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path, name="valid_v2", cutover_date="2026-12-31")
    ctx = meta.legacy_context(repo)

    plan_id = "val001"
    plan_path = _create_plan(
        repo,
        id6=plan_id,
        when="2026-12-31",
        status="draft",
        open_questions_body="None.",
    )
    # Record a valid human-owned aw.question/v2 open question via `aw oq add`.
    payload_file = tmp_path / "oq01.json"
    payload_file.write_text(
        json.dumps(
            _v2_payload(plan_id, qid="OQ-01", blocking=False, owner="maintainer")
        ),
        encoding="utf-8",
    )
    rc_add, out_add, err_add = _run_cli(
        [
            "oq",
            "add",
            plan_id,
            "--dir",
            str(repo),
            "--from-json",
            str(payload_file),
            "--yes",
            "--no-commit",
        ]
    )
    assert rc_add == 0, f"stdout={out_add}\nstderr={err_add}"

    res = ipd_lint.lint_file(plan_path, checkpoint="author")
    assert res.disposition == "conforming", res.diagnostics
    assert not any(d.code == ipd_lint.C_OQ_V2_REQUIRED for d in res.diagnostics)

    rc_set, out_set, err_set = _run_cli(
        [
            "ipd",
            "set",
            "to-review",
            plan_id,
            "--dir",
            str(repo),
            "--yes",
            "--no-commit",
            "--no-color",
        ]
    )
    assert rc_set == 0, f"stdout={out_set}\nstderr={err_set}"
    assert meta.read(plan_id, project_context=ctx).status == "to-review"


def test_newly_scaffolded_post_cutover_plan_passes_v2_enforcement(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path, name="scaffold_v2", cutover_date="2026-12-31")
    rc_sc, out_sc, err_sc = _run_cli(
        [
            "ipd",
            "scaffold",
            "--dir",
            str(repo),
            "--plan-role",
            "child",
            "--title",
            "Post cutover scaffolded child",
            "--set",
            "oqscaf",
            "--order",
            "1",
            "--priority",
            "medium",
            "--work-kind",
            "feature",
            "--author",
            "agent/test",
            "--scope-paths",
            "README.md",
            "--apply",
        ]
    )
    assert rc_sc == 0, f"stdout={out_sc}\nstderr={err_sc}"

    plan_files = list((repo / ".aw/records/plans/pending").glob("*-oqscaf-01-*.ipd.md"))
    assert len(plan_files) == 1
    plan_path = plan_files[0]
    plan_id = meta.file_id6(plan_path)
    assert plan_id

    res = ipd_lint.lint_file(plan_path, checkpoint="author")
    assert all(
        d.code != ipd_lint.C_OQ_V2_REQUIRED for d in res.diagnostics
    ), res.diagnostics

    rc_set, out_set, err_set = _run_cli(
        [
            "ipd",
            "set",
            "to-review",
            plan_id,
            "--dir",
            str(repo),
            "--dependencies",
            "none",
            "--yes",
            "--no-commit",
            "--no-color",
        ]
    )
    assert rc_set == 0, f"stdout={out_set}\nstderr={err_set}"


def test_disguised_oq_remediation_points_to_aw_oq_add_and_terminal_plans_skipped(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path, name="disguised_and_term", cutover_date="2026-12-31")

    # IPD-Q502 remediation points to `aw oq add <id6> --from-json <FILE|->` (`blocking: true`).
    disguised_plan = _create_plan(
        repo,
        id6="dis001",
        when="2026-12-31",
        status="draft",
        open_questions_body="None.",
        extra_gate_prose=(
            "Execute Path A if owner supplies key, or Path B if owner signs waiver; "
            "if neither is provided, stop immediately."
        ),
    )
    res_dis = ipd_lint.lint_file(disguised_plan, checkpoint="author")
    q502 = [d for d in res_dis.diagnostics if d.code == ipd_lint.C_DISGUISED_OQ]
    assert q502, res_dis.diagnostics
    assert "aw oq add dis001 --from-json <FILE|->" in q502[0].message
    assert "blocking: true" in q502[0].message

    # Terminal plan in executed/ is not retroactively flagged with IPD-Q503.
    exec_plan = _create_plan(
        repo,
        id6="trm002",
        when="2026-12-31",
        status="executed",
        disposition="executed",
        open_questions_body=(
            "### OQ-01: Historical note\n\n"
            "- Blocking: no\n"
            "- Status: resolved\n"
            "- Owner: executor\n"
            "- Resolution or deferral rationale: Done.\n"
        ),
    )
    res_exec = ipd_lint.lint_file(exec_plan, checkpoint="author")
    assert all(
        d.code != ipd_lint.C_OQ_V2_REQUIRED for d in res_exec.diagnostics
    ), res_exec.diagnostics

    # Pure lint_text without a metadata id falls back to `<id6>` cleanly.
    pure_text = (
        "# IPD: Pure text plan\n\n"
        "- Kind: child\n"
        "- Date: 2026-12-31\n"
        "- Status: draft\n\n"
        + _plan_body(
            open_questions_body=(
                "### OQ-01: Legacy block\n\n"
                "- Blocking: no\n"
                "- Status: open\n"
                "- Owner: maintainer\n"
                "- Resolution or deferral rationale: Note.\n"
            )
        )
    )
    res_pure = ipd_lint.lint_text(pure_text, checkpoint="author", enforce_v2=True)
    q503_pure = [d for d in res_pure.diagnostics if d.code == ipd_lint.C_OQ_V2_REQUIRED]
    assert q503_pure, res_pure.diagnostics
    assert "aw oq add <id6> --from-json <FILE|->" in q503_pure[0].message


def test_specs_check_remains_compatible_with_check_open_questions_list(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path, name="specs_compat", cutover_date="2026-12-31")
    ctx = meta.legacy_context(repo)

    spec_id = "spc001"
    RecordBuilder(repo).spec(
        title="Spec with v2 open question",
        slug="spec-with-v2-oq",
        when="2026-12-31",
        status="draft",
        set="oqdemo",
        id6=spec_id,
        body=(
            "## Scope\n\n"
            "Verify `specs._check_spec_v2_open_questions` compatibility.\n\n"
            "## Requirements\n\n"
            "- R-01: Keep spec checks compatible with `ipd_lint.check_open_questions_list`.\n\n"
            "## Acceptance criteria\n\n"
            "- AC-01: `aw specs check` passes on a spec with a valid human-owned v2 open question.\n"
        ),
    )
    oq.add_question(
        repo,
        spec_id,
        _v2_payload(spec_id, qid="OQ-01", blocking=False, owner="maintainer"),
        actor="agent/test",
        project_context=ctx,
    )

    rc_sp, out_sp, err_sp = _run_cli(
        ["specs", "check", "--dir", str(repo), "--no-color"]
    )
    assert rc_sp == 0, f"stdout={out_sp}\nstderr={err_sp}"
