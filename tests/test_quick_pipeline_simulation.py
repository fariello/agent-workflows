"""End-to-end Part 2 runner simulation tests for the quick pipeline (plan `47rut-naz27`, spec `96kuv-bif43`).

Drives scratch git repositories with stubbed host turns (zero live LLM spawns, zero network
calls) through the real `aw ipd quick` CLI, `aw meta log-review`, `aw ipd set`,
`runner_shared.initialize_run_core`, `runner_shared.run_queue_core`, `runner_shared.execute_item_core`,
real `git worktree` lane isolation, and `ipd_lifecycle.finalize`.

Covers specification `96kuv-bif43`:
- `AC-04` (`R-04`, `R-05`): `standard`-tier fallback preservation (`review_depth`, event-log
  workflow history, and review record unchanged by quick-pipeline code).
- `AC-06` (`R-08`): Part 2 auto-approval matrix under resolved 2026-12-12 `OQ-05` Option (a)
  (`quickpipe.auto_approve_without_full_auto: true` without `--full-auto`, keeping `--full-auto`
  unchanged), including opt-in absent/false, `no-go` readiness, `standard` tier, non-quick plan,
  post-creation Section 3.2 violations (3 `E-*` items, excluded path, unresolved `format: v2`
  metadata-log blocking open question), and `lifecycle_policy` denial (`ipd-auto-approve-refused`,
  no `action: execute` re-dispatch).
- `AC-07` (`R-09`, `R-10`): Contiguous review-then-execute run ledger (`state.json` `attempts`
  showing separate review and execution attempts), isolated lane worktree execution, and full
  retained `.ipd.md`, event-log workflow history, review record, and `E-*`/`V-*` evidence.
"""

from __future__ import annotations

import io
import json
import os
import socket
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
from unittest import mock

import pytest

from agent_workflows import artifact_meta
from agent_workflows import cli
from agent_workflows import config as cfg
from agent_workflows import ipd_lifecycle
from agent_workflows import open_questions as oq
from agent_workflows import question_schema as qschema
from agent_workflows import runner_shared
from agent_workflows.migrations import chain as migration_chain
from agent_workflows.runners import oc as oc_runner
from tests.record_builder import RecordBuilder


# --------------------------------------------------------------------------------------
# Scratch repository, CLI, and stubbed-host simulation helpers
# --------------------------------------------------------------------------------------


def _clean_env() -> dict[str, str]:
    return {
        k: v
        for k, v in os.environ.items()
        if k not in ("AW_EXECUTION_ROLE", "AW_RUN_ID", "AW_ITEM_ID6")
    }


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _run_cli(argv: Sequence[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(list(argv))
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else 2
    return rc, out.getvalue(), err.getvalue()


def _no_network(*_args: Any, **_kwargs: Any) -> Any:
    raise AssertionError("network call forbidden during offline runner simulation")


def _passing_suite(cwd: Path) -> runner_shared.SuiteCheckResult:
    return runner_shared.SuiteCheckResult(
        passing=True,
        exit_code=0,
        summary="1 passed",
        reason="suite passed",
        cwd=str(cwd),
        timeout_seconds=10.0,
        elapsed_seconds=0.05,
    )


def _in_process_finalize_stub(
    target_repo: Path,
    plan_path: Path,
    id6: str,
    actor: str,
    message: str,
    *,
    run_id: str | None = None,
    evidence_out: dict[str, Any] | None = None,
    policy_override: Any = None,
) -> tuple[int, str]:
    """Run real ipd_lifecycle.finalize in-process inside the isolated lane worktree."""
    del policy_override
    if evidence_out is not None:
        evidence_out.clear()
    res = ipd_lifecycle.finalize(
        target_repo,
        plan_path,
        actor,
        message,
        apply=True,
        auto_close=False,
        without_receipt="quick-pipeline runner simulation",
        run_id=run_id,
    )
    if evidence_out is not None and isinstance(res.evidence, dict):
        evidence_out.update(res.evidence)
    return res.exit_code, res.message


def _init_sim_repo(
    root: Path,
    *,
    project_cfg: Optional[Dict[str, Any]] = None,
) -> Path:
    """Create a schema-2 scratch git repository ready for real runner simulation."""
    repo = (root / "repo").resolve()
    repo.mkdir(parents=True, exist_ok=True)
    migration_chain.write_metadata_schema(repo, 2)

    cfg_path = repo / ".aw" / "config" / "project.json"
    merged_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    if project_cfg:
        merged_cfg.update(project_cfg)
    cfg_path.write_text(json.dumps(merged_cfg, indent=2) + "\n", encoding="utf-8")

    for sub in ("pending", "executed", "superseded", "not-executed", "reusable"):
        (repo / ".aw" / "records" / "plans" / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "reviews").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)

    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/runs/\n.aw/records/runs/\n.aw/worktrees/\n", encoding="utf-8"
    )
    (repo / "README.md").write_text(
        "# Quick Pipeline Simulation Repo\n", encoding="utf-8"
    )
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Sim Tester")
    _git(repo, "config", "user.email", "sim@example.com")
    _git(
        repo, "add", ".gitignore", "README.md", "src/app.py", ".aw/config/project.json"
    )
    _git(repo, "commit", "-qm", "initial commit")
    return repo


def _conforming_body(
    *,
    title: str,
    id6: str,
    e_items: int = 1,
    performed: bool = False,
) -> str:
    """Build a lint-conforming IPD body (with optional performed E/V evidence)."""
    box = "x" if performed else " "
    exec_state = "performed" if performed else "pending"
    val_result = "pass" if performed else "pending"

    exec_blocks: List[str] = ["### Task group 1: Apply small change\n"]
    val_blocks: List[str] = []
    for i in range(1, e_items + 1):
        receipt_line = "  - Action receipt: src/app.py\n" if performed else ""
        exec_blocks.append(
            f"- [{box}] E-{i:02d} Update `src/app.py` for step {i}.\n"
            "  - Depends on: none\n"
            f"  - Expected outcome: `src/app.py` reflects step {i}.\n"
            + receipt_line
            + f"  - Execution state: {exec_state}\n"
        )
        obs = (
            f"Observed `src/app.py` updated (`VALUE = 2`) with exit code 0 for step {i}."
            if performed
            else ""
        )
        obs_line = (
            f"  - Observed evidence: {obs}\n" if obs else "  - Observed evidence:\n"
        )
        val_blocks.append(
            f"- [{box}] V-{i:02d} validates E-{i:02d}\n"
            f"  - Required evidence: paste the observed output verifying `src/app.py` step {i}.\n"
            + obs_line
            + f"  - Result: {val_result}\n"
        )

    return (
        f"# IPD: {title}\n\n"
        "## Goal\n\n"
        f"Exercise Part 2 quick-pipeline simulation for plan `{id6}`.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "Execution-state rule: mark after performing.\n\n"
        + "\n".join(exec_blocks)
        + "\n## Project conventions discovered (Step 0)\n\n"
        "- Target file `src/app.py` holds `VALUE = 1`.\n\n"
        "## Findings\n\n"
        "| Id | Evidence | Finding |\n"
        "|---|---|---|\n"
        "| F-01 | `src/app.py` | Baseline value is `1`. |\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. Update `VALUE` in `src/app.py` from `1` to `2`.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "- Verify `src/app.py` sets `VALUE = 2`.\n\n"
        "## Spec / documentation sync\n\n"
        "- None.\n\n"
        "## Open questions\n\n"
        "No open questions.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "Validation-state rule: inspect evidence separately.\n\n"
        + "\n".join(val_blocks)
        + "\n## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n\n"
        "Execute only after approval or authorized automated clearance.\n"
    )


def _rewrite_plan_body_preserving_front_matter(plan_path: Path, body: str) -> None:
    """Replace everything from `# IPD:` onward while keeping front matter and marker intact."""
    text = plan_path.read_text(encoding="utf-8")
    marker = "# IPD:"
    idx = text.index(marker)
    plan_path.write_text(text[:idx] + body, encoding="utf-8")


def _create_plan_via_cli(
    repo: Path,
    *,
    quick: bool = True,
    title: str = "Update app value",
    set_name: str = "qsim",
    scope: str = "src/app.py",
    work_kind: str = "chore",
    priority: str = "low",
) -> Tuple[str, Path]:
    """Create a pending plan via `aw ipd quick` (or `aw ipd scaffold`), make it review-ready, and commit."""
    if quick:
        argv = [
            "ipd",
            "quick",
            "--dir",
            str(repo),
            "--title",
            title,
            "--set",
            set_name,
            "--work-kind",
            work_kind,
            "--priority",
            priority,
            "--author",
            "sim-author",
            "--scope",
            scope,
            "--apply",
        ]
    else:
        argv = [
            "ipd",
            "scaffold",
            "--dir",
            str(repo),
            "--kind",
            "child",
            "--title",
            title,
            "--set",
            set_name,
            "--order",
            "1",
            "--work-kind",
            work_kind,
            "--priority",
            priority,
            "--author",
            "sim-author",
            "--scope",
            scope,
            "--apply",
        ]
    rc, out, err = _run_cli(argv)
    assert rc == 0, f"CLI authoring failed: {out}\n{err}"

    pending = sorted((repo / ".aw" / "records" / "plans" / "pending").glob("*.ipd.md"))
    assert len(pending) == 1, f"Expected 1 pending plan, got {pending}"
    plan_path = pending[0]
    id6 = artifact_meta.read_mirror_id6(plan_path.read_text(encoding="utf-8"))
    assert id6 is not None

    _rewrite_plan_body_preserving_front_matter(
        plan_path,
        _conforming_body(title=title, id6=id6, e_items=1, performed=False),
    )

    rc_dep, out_dep, err_dep = _run_cli(
        [
            "ipd",
            "dependencies",
            "set",
            id6,
            "none",
            "--dir",
            str(repo),
            "--yes",
        ]
    )
    assert rc_dep == 0, f"dependencies set failed: {out_dep}\n{err_dep}"

    rc_set, out_set, err_set = _run_cli(
        [
            "ipd",
            "set",
            "to-review",
            id6,
            "--dir",
            str(repo),
            "--no-commit",
            "--yes",
            "--message",
            "Ready for review",
        ]
    )
    assert rc_set == 0, f"set to-review failed: {out_set}\n{err_set}"

    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-qm", f"add to-review plan {id6}")
    return id6, plan_path


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _read_meta_state(repo: Path, id6: str) -> Any:
    artifact_meta.drop_scan_freshness()
    ctx = artifact_meta.legacy_context(repo)
    with artifact_meta.ephemeral_if_uninitialized():
        return artifact_meta.read(id6, project_context=ctx)


def _event_actor_text(ev: Dict[str, Any]) -> str:
    actor = ev.get("actor")
    if isinstance(actor, dict):
        return str(actor.get("tool") or actor.get("raw") or "")
    return str(actor or "")


def _add_v2_blocking_oq(work_dir: Path, id6: str, set_id: str = "qsim") -> None:
    payload = {
        "schema": qschema.QUESTION_SCHEMA_V2,
        "qid": "OQ-01",
        "artifact_id": id6,
        "set_id": set_id,
        "question_kind": "choice",
        "subject_and_purpose": "Decide the target constant value in src/app.py before execution.",
        "evidence": ["Inspected src/app.py; VALUE is currently 1."],
        "options": [
            {"label": "Set VALUE to 2", "description": "Increments VALUE to 2."},
            {"label": "Set VALUE to 3", "description": "Increments VALUE to 3."},
        ],
        "recommendation": {
            "option": 1,
            "reason": "Matches the plan goal.",
            "strength": "medium",
        },
        "uncertainty": None,
        "blocking": True,
        "allow_free_text": True,
        "clarifies_question_id": None,
    }
    oq.add_question(work_dir, id6, payload, actor="sim-reviewer")


def _write_review_record(
    work_dir: Path,
    id6: str,
    *,
    set_id: str,
    review_depth: str,
    readiness: str,
    verdict: str,
) -> Path:
    reviews_dir = work_dir / ".aw" / "records" / "reviews"
    reviews_dir.mkdir(parents=True, exist_ok=True)
    review_path = reviews_dir / f"20261212-{set_id}-01-{id6}-sim-review.review.md"
    rendered = RecordBuilder(work_dir).review(
        subject=id6,
        subject_type="ipd",
        when="2026-12-12",
        set=set_id,
        order=1,
        slug="sim-review",
        verdict=verdict,
        reviewer="sim-reviewer",
        readiness=readiness,
        review_depth=review_depth,
        text_only=True,
    )
    assert isinstance(rendered, str)
    review_path.write_text(rendered, encoding="utf-8")
    return review_path


def _outcome_target_path(
    repo: Path,
    run_dir: Path,
    work_dir: Path,
    run_id: str,
    item: Dict[str, Any],
    attempt_no: int,
) -> Path:
    pos = int(item.get("position") or 1)
    id6 = str(item["id6"])
    if work_dir.resolve() != repo.resolve():
        out_path = (
            work_dir
            / ".aw"
            / "state"
            / "lane-submissions"
            / run_id
            / f"{pos:02d}-{id6}"
            / f"attempt-{attempt_no}"
            / "outcomes"
            / f"{pos:02d}-{id6}.json"
        )
    else:
        out_path = run_dir / "outcomes" / f"{pos:02d}-{id6}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    return out_path


def _simulate_run(
    repo: Path,
    id6: str,
    *,
    full_auto: bool = False,
    isolate_worktree: bool = True,
    review_depth: str = "simple",
    readiness: str = "go-pending-approval",
    post_creation_mutate: Optional[Callable[[Path, Path, str], None]] = None,
    add_v2_blocking_oq: bool = False,
) -> Tuple[int, Path, List[Dict[str, Any]], Optional[Path]]:
    """Run real `oc.initialize_run` + `oc.run_queue` with stubbed review and execute turns."""
    start_argv = [
        "start",
        id6,
        "--prepare-only",
        "--no-verify",
        "--no-validate",
        "--repo",
        str(repo),
    ]
    if full_auto:
        start_argv.append("--full-auto")
    if not isolate_worktree:
        start_argv.append("--no-isolate-worktree")

    args = oc_runner.build_parser().parse_args(start_argv)
    with mock.patch.dict(os.environ, _clean_env(), clear=True):
        run_dir = oc_runner.initialize_run(args)

    recorded_turns: List[Dict[str, Any]] = []
    review_rel_holder: List[Optional[Path]] = [None]

    def _stub_run_opencode(
        state: dict[str, Any],
        r_dir: Path,
        item: dict[str, Any],
        plan_path: Path | None = None,
        prompt_path: Path | None = None,
        attempt_no: int = 1,
        fresh_session: bool = False,
        log_suffix: str = "",
        label_suffix: str = "",
        tracker: Any = None,
        work_dir: str | None = None,
        use_verifier_launch: bool = False,
        telemetry_phase: str = runner_shared.TELEMETRY_PHASE_EXECUTE,
        resume_session: str | None = None,
        use_continue: bool = False,
    ) -> tuple[int, str | None, Path, list[str]]:
        del (
            prompt_path,
            fresh_session,
            log_suffix,
            label_suffix,
            tracker,
            use_verifier_launch,
            telemetry_phase,
            resume_session,
            use_continue,
        )
        wd = Path(work_dir).resolve() if work_dir else repo.resolve()
        action = str(item.get("action") or "")
        run_id = str(state.get("run_id") or "")
        recorded_turns.append(
            {
                "action": action,
                "attempt_no": attempt_no,
                "work_dir": wd,
                "plan_path": plan_path,
            }
        )
        log_path = r_dir / "logs" / f"attempt-{attempt_no}-{action}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(f"stub {action} attempt {attempt_no}\n", encoding="utf-8")

        out_path = _outcome_target_path(repo, r_dir, wd, run_id, item, attempt_no)

        if action == "review":
            pending_plans = sorted(
                (wd / ".aw" / "records" / "plans" / "pending").glob(f"*{id6}*.ipd.md")
            )
            assert (
                len(pending_plans) == 1
            ), f"Expected plan {id6} in {wd}: {pending_plans}"
            local_plan = pending_plans[0]

            if post_creation_mutate is not None:
                post_creation_mutate(wd, local_plan, id6)

            verdict = (
                "REJECT - NEEDS REPLAN"
                if readiness == "no-go"
                else "APPROVE WITH REVISIONS APPLIED"
            )
            rev_path = _write_review_record(
                wd,
                id6,
                set_id=str(item.get("setid") or "qsim"),
                review_depth=review_depth,
                readiness=readiness,
                verdict=verdict,
            )
            rev_rel = rev_path.relative_to(wd)
            review_rel_holder[0] = rev_rel

            rc_log, out_log, err_log = _run_cli(
                [
                    "meta",
                    "log-review",
                    id6,
                    "--dir",
                    str(wd),
                    "--round",
                    "1",
                    "--kind",
                    "gate",
                    "--verdict",
                    verdict,
                    "--readiness",
                    readiness,
                    "--review-depth",
                    review_depth,
                    "--reviewer",
                    "sim-reviewer",
                ]
            )
            assert rc_log == 0, f"meta log-review failed: {out_log}\n{err_log}"

            if add_v2_blocking_oq:
                _add_v2_blocking_oq(wd, id6, set_id=str(item.get("setid") or "qsim"))

            rc_set, out_set, err_set = _run_cli(
                [
                    "ipd",
                    "set",
                    "reviewed",
                    id6,
                    "--dir",
                    str(wd),
                    "--no-commit",
                    "--yes",
                    "--message",
                    f"Simulated review ({review_depth}, {readiness})",
                ]
            )
            assert rc_set == 0, f"set reviewed failed: {out_set}\n{err_set}"

            _git(wd, "add", ".aw/records")
            _git(wd, "commit", "-qm", f"review({id6}): record {review_depth} review")

            out_path.write_text(
                json.dumps(
                    {
                        "disposition": "reviewed",
                        "verdict": verdict,
                        "defect_report": {"state": "none-found", "findings": []},
                        "pushed": False,
                    }
                ),
                encoding="utf-8",
            )
            return 0, f"sess-review-{attempt_no}", log_path, ["stub-review"]

        if action == "execute":
            pending_plans = sorted(
                (wd / ".aw" / "records" / "plans" / "pending").glob(f"*{id6}*.ipd.md")
            )
            assert (
                len(pending_plans) == 1
            ), f"Expected plan {id6} in {wd}: {pending_plans}"
            local_plan = pending_plans[0]
            start_head = _git(wd, "rev-parse", "HEAD")

            (wd / "src" / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
            _rewrite_plan_body_preserving_front_matter(
                local_plan,
                _conforming_body(
                    title="Update app value",
                    id6=id6,
                    e_items=1,
                    performed=True,
                ),
            )
            _git(wd, "add", "src/app.py", str(local_plan.relative_to(wd)))
            _git(
                wd,
                "commit",
                "-qm",
                f"feat({id6}): update VALUE to 2 and record E/V evidence",
            )
            end_head = _git(wd, "rev-parse", "HEAD")

            out_path.write_text(
                json.dumps(
                    {
                        "disposition": "executed",
                        "starting_head": start_head,
                        "ending_head": end_head,
                        "defect_report": {"state": "none-found", "findings": []},
                        "pushed": False,
                    }
                ),
                encoding="utf-8",
            )
            return 0, f"sess-execute-{attempt_no}", log_path, ["stub-execute"]

        raise AssertionError(f"Unexpected simulated action: {action!r}")

    passing_suite = _passing_suite(repo)
    with (
        mock.patch.dict(os.environ, _clean_env(), clear=True),
        mock.patch.object(socket, "create_connection", side_effect=_no_network),
        mock.patch.object(oc_runner, "run_opencode", side_effect=_stub_run_opencode),
        mock.patch.object(oc_runner, "driver_begin", lambda *a, **k: (0, "ok")),
        mock.patch.object(
            oc_runner, "driver_finalize", side_effect=_in_process_finalize_stub
        ),
        mock.patch.object(
            oc_runner, "run_suite_check", lambda *_a, **_k: passing_suite
        ),
    ):
        rc = oc_runner.run_queue(run_dir, retry_incomplete=False, output_mode="quiet")

    return rc, run_dir, recorded_turns, review_rel_holder[0]


# --------------------------------------------------------------------------------------
# E-01.1 / V-01 (a) / AC-04: standard-tier fallback preservation
# --------------------------------------------------------------------------------------


def test_simulation_standard_tier_fallback_preserves_depth_history_and_review_record(
    tmp_path: Path,
) -> None:
    """AC-04: quick plan rated `standard` stops at `reviewed` with depth, history, and review intact."""
    repo = _init_sim_repo(
        tmp_path,
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    id6, plan_path = _create_plan_via_cli(
        repo, quick=True, title="Quick plan rated standard"
    )

    rc, run_dir, turns, rev_rel = _simulate_run(
        repo,
        id6,
        full_auto=False,
        isolate_worktree=True,
        review_depth="standard",
        readiness="go-pending-approval",
    )
    assert rc == 0
    assert [t["action"] for t in turns] == ["review"]

    state = runner_shared.load_state(run_dir)
    q_item = state["queue"][0]
    assert q_item["status"] == "reviewed"
    assert q_item["action"] == "review"
    assert not q_item.get("auto_approved", False)
    assert not q_item.get(runner_shared.NEEDS_INPUT_KEY, False)

    # Verify plan metadata, event-log workflow history, and review record remain intact.
    st = _read_meta_state(repo, id6)
    assert st.status == "reviewed"
    assert st.fields.get("pipeline") == "quick"
    assert st.fields.get("review_depth") == "standard"

    meta_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    assert rev_rel is not None
    rev_path = repo / rev_rel
    assert rev_path.is_file()

    meta_events = _read_jsonl(meta_path)
    transitions = [e for e in meta_events if e.get("op") == "transition"]
    assert [e.get("to") for e in transitions] == ["to-review", "reviewed"]
    assert all(e.get("to") not in ("auto-approved", "approved") for e in transitions)

    # Snapshot exact bytes after review and confirm a subsequent non---full-auto queue build
    # leaves review_depth, event-log workflow history, plan file, and review record untouched.
    meta_bytes_before = meta_path.read_bytes()
    rev_bytes_before = rev_path.read_bytes()
    plan_bytes_before = plan_path.read_bytes()

    args_recheck = oc_runner.build_parser().parse_args(
        ["start", id6, "--prepare-only", "--repo", str(repo)]
    )
    with mock.patch.dict(os.environ, _clean_env(), clear=True):
        recheck_dir = oc_runner.initialize_run(args_recheck)
    recheck_item = runner_shared.load_state(recheck_dir)["queue"][0]
    assert recheck_item["initial_status"] == "reviewed"
    assert recheck_item["status"] == "reviewed"
    assert meta_path.read_bytes() == meta_bytes_before
    assert rev_path.read_bytes() == rev_bytes_before
    assert plan_path.read_bytes() == plan_bytes_before

    # Standard --full-auto still clears this standard-tier plan through normal --full-auto.
    args_fa = oc_runner.build_parser().parse_args(
        ["start", id6, "--full-auto", "--prepare-only", "--repo", str(repo)]
    )
    with mock.patch.dict(os.environ, _clean_env(), clear=True):
        fa_dir = oc_runner.initialize_run(args_fa)
    fa_item = runner_shared.load_state(fa_dir)["queue"][0]
    assert fa_item["initial_status"] == "auto-approved"
    assert fa_item["action"] == "execute"
    fa_transitions = [e for e in _read_jsonl(meta_path) if e.get("op") == "transition"]
    assert fa_transitions[-1]["to"] == "auto-approved"
    assert (
        _event_actor_text(fa_transitions[-1])
        == runner_shared.OC_HOST_LABELS.full_auto_actor
    )
    assert "quick-pipeline" not in _event_actor_text(fa_transitions[-1])


# --------------------------------------------------------------------------------------
# E-01.2 / V-01 (b) / AC-06: Part 2 auto-approval matrix under resolved OQ-05 Option (a)
# --------------------------------------------------------------------------------------


def _mutate_add_three_e_items(work_dir: Path, plan_path: Path, id6: str) -> None:
    _rewrite_plan_body_preserving_front_matter(
        plan_path,
        _conforming_body(
            title="Expanded plan with 3 E items",
            id6=id6,
            e_items=3,
            performed=False,
        ),
    )
    ctx = artifact_meta.legacy_context(work_dir)
    with artifact_meta.ephemeral_if_uninitialized():
        artifact_meta.append(
            id6,
            [{"op": "set", "fields": {"highest_e_allocated": "03"}}],
            actor={"tool": "sim-reviewer"},
            project_context=ctx,
        )


def _mutate_add_excluded_scope(work_dir: Path, plan_path: Path, id6: str) -> None:
    del plan_path
    ctx = artifact_meta.legacy_context(work_dir)
    with artifact_meta.ephemeral_if_uninitialized():
        artifact_meta.append(
            id6,
            [
                {
                    "op": "set",
                    "fields": {
                        "scope_paths": ["src/app.py", "agent_workflows/commit_lock.py"]
                    },
                }
            ],
            actor={"tool": "sim-reviewer"},
            project_context=ctx,
        )


def test_simulation_part2_qualifying_simple_quick_plan_auto_approves_without_full_auto(
    tmp_path: Path,
) -> None:
    """AC-06: qualifying simple quick plan with opt-in enabled sets auto-approved via quick-pipeline."""
    repo = _init_sim_repo(
        tmp_path,
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    id6, _ = _create_plan_via_cli(
        repo, quick=True, title="Qualifying simple quick plan"
    )

    rc, run_dir, turns, _ = _simulate_run(
        repo,
        id6,
        full_auto=False,
        isolate_worktree=True,
        review_depth="simple",
        readiness="go-pending-approval",
    )
    assert rc == 0
    assert [t["action"] for t in turns] == ["review", "execute"]

    meta_events = _read_jsonl(repo / ".aw" / "records" / "meta" / f"{id6}.jsonl")
    transitions = [e for e in meta_events if e.get("op") == "transition"]
    assert all(e.get("to") != "approved" for e in transitions)
    auto_ev = [e for e in transitions if e.get("to") == "auto-approved"]
    assert len(auto_ev) == 1
    assert _event_actor_text(auto_ev[0]) == "aw oc run quick-pipeline"
    assert "--full-auto" not in _event_actor_text(auto_ev[0])
    assert (
        auto_ev[0].get("message") == runner_shared.QUICK_PIPELINE_AUTO_APPROVAL_MESSAGE
    )

    run_events = _read_jsonl(run_dir / "events.jsonl")
    assert any(
        e.get("event") == "ipd-auto-approved"
        and e.get("id6") == id6
        and e.get("mode") == "quick-pipeline"
        for e in run_events
    )


@pytest.mark.parametrize(
    "case_id,project_cfg,quick,review_depth,readiness,mutate_fn,add_v2_oq",
    [
        (
            "opt_in_absent",
            None,
            True,
            "simple",
            "go-pending-approval",
            None,
            False,
        ),
        (
            "opt_in_false",
            {"quickpipe": {"auto_approve_without_full_auto": False}},
            True,
            "simple",
            "go-pending-approval",
            None,
            False,
        ),
        (
            "readiness_no_go",
            {"quickpipe": {"auto_approve_without_full_auto": True}},
            True,
            "simple",
            "no-go",
            None,
            False,
        ),
        (
            "review_depth_standard",
            {"quickpipe": {"auto_approve_without_full_auto": True}},
            True,
            "standard",
            "go-pending-approval",
            None,
            False,
        ),
        (
            "without_pipeline_quick",
            {"quickpipe": {"auto_approve_without_full_auto": True}},
            False,
            "simple",
            "go-pending-approval",
            None,
            False,
        ),
        (
            "post_creation_3_e_items",
            {"quickpipe": {"auto_approve_without_full_auto": True}},
            True,
            "simple",
            "go-pending-approval",
            _mutate_add_three_e_items,
            False,
        ),
        (
            "post_creation_excluded_path",
            {
                "quickpipe": {
                    "auto_approve_without_full_auto": True,
                    "excluded_paths": ["agent_workflows/commit_lock.py"],
                }
            },
            True,
            "simple",
            "go-pending-approval",
            _mutate_add_excluded_scope,
            False,
        ),
        (
            "post_creation_v2_blocking_oq",
            {"quickpipe": {"auto_approve_without_full_auto": True}},
            True,
            "simple",
            "go-pending-approval",
            None,
            True,
        ),
    ],
)
def test_simulation_part2_disqualifying_matrix_remains_reviewed_without_execute(
    tmp_path: Path,
    case_id: str,
    project_cfg: Optional[Dict[str, Any]],
    quick: bool,
    review_depth: str,
    readiness: str,
    mutate_fn: Optional[Callable[[Path, Path, str], None]],
    add_v2_oq: bool,
) -> None:
    """AC-06: every non-qualifying branch stays `reviewed` with zero `execute` dispatches."""
    repo = _init_sim_repo(tmp_path / case_id, project_cfg=project_cfg)
    id6, _ = _create_plan_via_cli(
        repo, quick=quick, title=f"Disqualified case {case_id}"
    )

    rc, run_dir, turns, _ = _simulate_run(
        repo,
        id6,
        full_auto=False,
        isolate_worktree=True,
        review_depth=review_depth,
        readiness=readiness,
        post_creation_mutate=mutate_fn,
        add_v2_blocking_oq=add_v2_oq,
    )
    assert rc == 0
    assert [t["action"] for t in turns] == [
        "review"
    ], f"{case_id} unexpectedly dispatched execute"

    state = runner_shared.load_state(run_dir)
    q_item = state["queue"][0]
    assert q_item["status"] == "reviewed"
    assert q_item["action"] == "review"
    assert not q_item.get("auto_approved", False)

    st = _read_meta_state(repo, id6)
    assert st.status == "reviewed"

    run_events = _read_jsonl(run_dir / "events.jsonl")
    assert not any(e.get("event") == "ipd-auto-approved" for e in run_events)


def test_simulation_lifecycle_policy_denial_logs_refusal_and_blocks_execute(
    tmp_path: Path,
) -> None:
    """AC-06: denying `ipd:reviewed->auto-approved` stays `reviewed`, logs refusal, and never executes."""
    repo = _init_sim_repo(
        tmp_path,
        project_cfg={
            "quickpipe": {"auto_approve_without_full_auto": True},
            cfg.LIFECYCLE_AUTOMATION_POLICY_KEY: {
                "transitions": {"ipd:reviewed->auto-approved": "deny"},
                "conditions": {},
            },
        },
    )
    id6, _ = _create_plan_via_cli(repo, quick=True, title="Quick plan denied by policy")

    rc, run_dir, turns, _ = _simulate_run(
        repo,
        id6,
        full_auto=False,
        isolate_worktree=True,
        review_depth="simple",
        readiness="go-pending-approval",
    )
    assert rc == 0
    assert [t["action"] for t in turns] == ["review"]

    state = runner_shared.load_state(run_dir)
    q_item = state["queue"][0]
    assert q_item["status"] == "reviewed"
    assert q_item["action"] == "review"
    assert not q_item.get("auto_approved", False)
    assert q_item.get(runner_shared.NEEDS_INPUT_KEY) is True
    assert q_item["auto_approve_refused"]["closure_kind"] == "policy-closed"

    st = _read_meta_state(repo, id6)
    assert st.status == "reviewed"

    run_events = _read_jsonl(run_dir / "events.jsonl")
    assert any(
        e.get("event") == "ipd-auto-approve-refused"
        and e.get("id6") == id6
        and e.get("mode") == "quick-pipeline"
        and e.get("closure_kind") == "policy-closed"
        for e in run_events
    )
    assert not any(e.get("event") == "ipd-auto-approved" for e in run_events)


def test_simulation_full_auto_behavior_unchanged_with_quick_opt_in_disabled(
    tmp_path: Path,
) -> None:
    """OQ-05 Option (a): `--full-auto` continues to auto-approve standard plans when quick opt-in is false."""
    repo = _init_sim_repo(
        tmp_path,
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": False}},
    )
    id6, _ = _create_plan_via_cli(
        repo, quick=False, title="Standard plan under full-auto"
    )

    rc, run_dir, turns, _ = _simulate_run(
        repo,
        id6,
        full_auto=True,
        isolate_worktree=True,
        review_depth="standard",
        readiness="go-pending-approval",
    )
    assert rc == 0
    assert [t["action"] for t in turns] == ["review", "execute"]
    assert _read_meta_state(repo, id6).status == "executed"

    meta_events = _read_jsonl(repo / ".aw" / "records" / "meta" / f"{id6}.jsonl")
    auto_ev = [
        e
        for e in meta_events
        if e.get("op") == "transition" and e.get("to") == "auto-approved"
    ]
    assert len(auto_ev) == 1
    assert _event_actor_text(auto_ev[0]) == runner_shared.OC_HOST_LABELS.full_auto_actor
    assert "quick-pipeline" not in _event_actor_text(auto_ev[0])


# --------------------------------------------------------------------------------------
# E-01.3 / V-01 (c) / AC-07 / R-09 / R-10: Contiguous review-then-execute run ledger,
# isolated lane worktree execution, and full artifact retention
# --------------------------------------------------------------------------------------


def test_simulation_contiguous_review_then_execute_ledger_worktree_and_retention(
    tmp_path: Path,
) -> None:
    """AC-07 / R-09 / R-10: contiguous run records two distinct attempts, isolates execute in a lane worktree, and retains all artifacts."""
    repo = _init_sim_repo(
        tmp_path,
        project_cfg={"quickpipe": {"auto_approve_without_full_auto": True}},
    )
    id6, pending_path = _create_plan_via_cli(
        repo, quick=True, title="Contiguous quick run"
    )
    plan_filename = pending_path.name

    rc, run_dir, turns, rev_rel = _simulate_run(
        repo,
        id6,
        full_auto=False,
        isolate_worktree=True,
        review_depth="simple",
        readiness="go-pending-approval",
    )
    assert rc == 0
    assert [t["action"] for t in turns] == ["review", "execute"]

    # Execution attempt ran in its own isolated lane worktree, distinct from main checkout and review lane.
    review_wd = turns[0]["work_dir"]
    execute_wd = turns[1]["work_dir"]
    assert execute_wd != repo.resolve()
    assert execute_wd != review_wd
    assert ".aw/worktrees" in execute_wd.as_posix()

    # Run ledger (`state.json`) records two distinct attempts: review followed by execute.
    state = runner_shared.load_state(run_dir)
    q_item = state["queue"][0]
    assert q_item["status"] == "executed"
    assert q_item["action"] == "execute"
    attempts = q_item["attempts"]
    assert len(attempts) == 2
    assert attempts[0]["number"] == 1
    assert attempts[0]["action"] == "review"
    assert attempts[0]["disposition"] == "reviewed"
    assert attempts[1]["number"] == 2
    assert attempts[1]["action"] == "execute"
    assert attempts[1]["disposition"] == "executed"
    assert attempts[0]["session_id"] != attempts[1]["session_id"]
    assert attempts[1].get("worktree_branch")
    assert attempts[1].get("worktree")
    assert Path(attempts[1]["worktree"]).resolve() == execute_wd

    # Finalized `.ipd.md` exists under executed/ with E-01/V-01 evidence intact.
    assert not pending_path.exists()
    executed_path = repo / ".aw" / "records" / "plans" / "executed" / plan_filename
    assert executed_path.is_file()
    executed_text = executed_path.read_text(encoding="utf-8")
    assert "- [x] E-01" in executed_text
    assert "Execution state: performed" in executed_text
    assert "- [x] V-01 validates E-01" in executed_text
    assert "Observed `src/app.py` updated (`VALUE = 2`)" in executed_text
    assert "Result: pass" in executed_text

    # Event-log workflow history is complete and never writes `approved`.
    meta_events = _read_jsonl(repo / ".aw" / "records" / "meta" / f"{id6}.jsonl")
    transitions = [e for e in meta_events if e.get("op") == "transition"]
    assert [e.get("to") for e in transitions] == [
        "to-review",
        "reviewed",
        "auto-approved",
        "executed",
    ]
    assert all(e.get("to") != "approved" for e in transitions)
    auto_trans = transitions[2]
    assert _event_actor_text(auto_trans) == "aw oc run quick-pipeline"
    review_events = [e for e in meta_events if e.get("op") == "review"]
    assert len(review_events) == 1
    assert review_events[0].get("review_depth") == "simple"
    assert review_events[0].get("readiness") == "go-pending-approval"

    # Review record is retained intact.
    assert rev_rel is not None
    assert (repo / rev_rel).is_file()

    # Code change landed cleanly on main with no leftover dirt.
    assert (repo / "src" / "app.py").read_text(encoding="utf-8") == "VALUE = 2\n"
    assert _git(repo, "status", "--porcelain") == ""
