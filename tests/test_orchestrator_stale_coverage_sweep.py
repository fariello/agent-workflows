"""Behavioral tests for post-review-sweep orchestrator coverage reconciliation and summary reporting.

Covers IPD 56cuq-wur40 (Set orchcovfix, Order 02):
- Preserved retirement gate (`dispatch_orchestrator_item`) on stale coverage when probe fails/outage.
- Preserved status-advancement gate (`aw ipd set reviewed` / `aw ipd set approved`) on stale coverage.
- Zero model probes and unchanged run summary when a landed review did not make parent coverage stale.
- Automatic post-sweep coverage refresh writing a current `Coverage: pass` record and `refreshed` event.
- Fallback deduplicated `post_sweep_stale_orchestrators` and `render_run_summary_table` next-step block
  on model outage, uncovered obligations, dirty-plan commit failure, or probe exception, with path redaction.
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

from agent_workflows import (
    artifact_meta,
    cli,
    coverage_record,
    meta_cli,
    orchestrator_readiness,
    render_stream,
    runner_shared,
)
from tests.record_builder import RecordBuilder
from tests.test_ipd_lint import _CONFORMING_CHILD_BODY


def _init_repo(tmp_dir: Path) -> Path:
    repo = tmp_dir.resolve()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.invalid"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    for rel in (
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/meta",
    ):
        (repo / rel).mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("initial\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "initial"], cwd=repo, check=True)
    return repo


def _commit_all(repo: Path, msg: str = "fixture") -> None:
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    proc = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=repo, check=False)
    if proc.returncode != 0:
        subprocess.run(["git", "commit", "-qm", msg], cwd=repo, check=True)


def _make_child(
    repo: Path,
    *,
    id6: str,
    setid: str,
    order: int = 1,
    status: str = "reviewed",
    in_executed: bool = False,
) -> Path:
    disposition = "executed" if in_executed else "pending"
    gated = status in ("reviewed", "approved", "auto-approved", "executed")
    readiness = "go-pending-approval" if gated else None
    approval = "2026-10-04, tester" if status in ("approved", "executed") else None
    history = [f"- 2026-10-04 {status} (tester): fixture"]
    if gated:
        history.append("- 2026-10-04 /plan-review (tester): APPROVE")
    return Path(
        RecordBuilder(repo).plan(
            disposition=disposition,
            id6=id6,
            title=f"Child {id6}",
            when="2026-10-04",
            set=setid,
            order=order,
            slug="child",
            status=status,
            kind="child",
            scope_paths="README.md",
            item_dependencies="none",
            priority="medium",
            work_kind="feature",
            readiness=readiness,
            approval=approval,
            history=history,
            body=_CONFORMING_CHILD_BODY,
        )
    )


def _make_orchestrator(
    repo: Path,
    *,
    id6: str,
    setid: str,
    child_rows: list[tuple[str, str, str]],
    status: str = "approved",
    checklist_extra: str = "",
) -> Path:
    gated = status in ("reviewed", "approved", "auto-approved")
    readiness = "go-pending-approval" if gated else None
    approval = "2026-10-04, tester" if status == "approved" else None
    history = [f"- 2026-10-04 {status} (tester): fixture"]
    if gated:
        history.append("- 2026-10-04 /plan-review (tester): APPROVE")

    e_items: list[str] = []
    v_items: list[str] = []
    for idx, (_ord_tok, c_id6, _c_path) in enumerate(child_rows, start=1):
        e_items.append(
            f"- [ ] E-{idx:02d} CONFIRM {c_id6} REACHED executed\n"
            "  - Depends on: none\n"
            f"  - Expected outcome: {c_id6} executed.\n"
            "  - Execution state: pending"
        )
        v_items.append(
            f"- [ ] V-{idx:02d} validates E-{idx:02d}\n"
            f"  - Required evidence: paste aw find plans {c_id6} output.\n"
            "  - Observed evidence:\n"
            "  - Result: pending"
        )
    if checklist_extra:
        e_items.append(checklist_extra)

    body_lines = [
        "## Goal",
        "",
        f"Coordinate Set {setid}.",
        "",
        "## Detailed Implementation Checklist (TODO)",
        "",
        "\n\n".join(e_items),
        "",
        "## Child IPDs, sequence, and dependencies",
        "",
        "| Order | Id | Status | Plan | Depends on |",
        "|---|---|---|---|---|",
    ]
    for ord_tok, c_id6, c_path in child_rows:
        body_lines.append(f"| {ord_tok} | {c_id6} | pending | {c_path} | none |")
    body_lines.extend(
        [
            "",
            "## Completion criteria (the whole Set is done only when)",
            "",
            "- All children executed.",
            "",
            "## Cross-IPD validation",
            "",
            "- None.",
            "",
            "## Deferred / out of scope (with reason)",
            "",
            "- None.",
            "",
            "## Scope check",
            "",
            "- None.",
            "",
            "## Required tests / validation",
            "",
            "- None.",
            "",
            "## Open questions",
            "",
            "- None.",
            "",
            "## Validation and cross-check (verify before reporting the Set complete)",
            "",
            "\n\n".join(v_items),
            "",
            "## Approval and execution gate",
            "",
            "- Size assessment: standard",
            "- Cohesion rationale: not required",
        ]
    )
    return Path(
        RecordBuilder(repo).plan(
            disposition="pending",
            id6=id6,
            title=f"Orchestrator {id6}",
            when="2026-10-04",
            set=setid,
            order=0,
            slug="orch",
            status=status,
            kind="orchestrator",
            scope_paths="README.md",
            item_dependencies="none",
            priority="medium",
            work_kind="feature",
            readiness=readiness,
            approval=approval,
            history=history,
            body="\n".join(body_lines),
        )
    )


def _make_stale_child_table(
    orch_path: Path, old: str = "| pending |", new: str = "| reviewed |"
) -> None:
    text = orch_path.read_text(encoding="utf-8")
    assert old in text, f"Expected {old!r} in {orch_path}"
    orch_path.write_text(text.replace(old, new, 1), encoding="utf-8")


def _make_state_store(run_dir: Path) -> tuple[Any, Any]:
    state_path = run_dir / "state.json"

    def save_state(rd: Path, st: dict[str, Any]) -> None:
        (rd / "state.json").write_text(
            json.dumps(st, indent=2) + "\n", encoding="utf-8"
        )

    def append_jsonl(path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload) + "\n")

    assert state_path.parent == run_dir
    return save_state, append_jsonl


def _read_events(run_dir: Path) -> list[dict[str, Any]]:
    path = run_dir / "events.jsonl"
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class TestPreservedStaleCoverageGates(unittest.TestCase):
    """Scenarios (a) and (b): retirement and status-advancement gates remain enforced on stale coverage."""

    def test_dispatch_orchestrator_item_refuses_retirement_on_stale_coverage_probe_failure(
        self,
    ) -> None:
        cases = [
            (
                "host-unavailable",
                lambda argv, cwd, timeout: (
                    runner_shared._PROBE_SPAWN_FAIL_EXIT,
                    "",
                    "spawn failed",
                ),
            ),
            (
                "uncovered-obligation",
                lambda argv, cwd, timeout: (
                    0,
                    f"{runner_shared.PROBE_SENTINEL_EXECUTIONS}\nQUOTE: Coordinate Set retset.",
                    "",
                ),
            ),
        ]
        for label, fake_runner in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                child = _make_child(
                    repo,
                    id6="chd101",
                    setid="retset",
                    order=1,
                    status="executed",
                    in_executed=True,
                )
                orch = _make_orchestrator(
                    repo,
                    id6="orc101",
                    setid="retset",
                    child_rows=[("01", "chd101", child.relative_to(repo).as_posix())],
                    status="approved",
                )
                coverage_record.write(
                    orch, "pass", model="fixture", tool="test", commit=False, repo=repo
                )
                _make_stale_child_table(orch, "| pending |", "| executed |")
                _commit_all(repo, "stale orchestrator ready to retire")
                meta_cli.index_rebuild(repo)

                run_dir = repo / ".aw" / "state" / "run-retire"
                run_dir.mkdir(parents=True, exist_ok=True)
                orch_item: dict[str, Any] = {
                    "id6": "orc101",
                    "setid": "retset",
                    "action": "orchestrate",
                    "status": "queued",
                    "configured_file": orch.relative_to(repo).as_posix(),
                }
                state: dict[str, Any] = {
                    "repo": str(repo),
                    "run_id": "run-retire",
                    "options": {"retry_budget": 0},
                    "queue": [orch_item],
                }
                decision = runner_shared.dispatch_orchestrator_item(
                    repo,
                    run_dir,
                    state,
                    orch_item,
                    actor="aw oc run model=test",
                    terminal_states={"failed-safely", "fail-depend"},
                    success_states={"executed"},
                    host="oc",
                    runner=fake_runner,
                )
                self.assertEqual(
                    decision.outcome, runner_shared.ORCH_DISPATCH_TERMINATE
                )
                self.assertEqual(
                    decision.reason, runner_shared.ORCH_REASON_FINALIZE_REFUSED
                )
                self.assertTrue(
                    orch.is_file(),
                    "Orchestrator must remain in pending/ when retirement coverage probe fails",
                )
                self.assertNotEqual(orch_item["status"], "executed")

    def test_aw_ipd_set_reviewed_and_approved_refuse_on_stale_coverage(self) -> None:
        cases = [
            ("reviewed", "to-review", ["ipd", "set", "reviewed", "orc201", "--yes"]),
            (
                "approved",
                "reviewed",
                [
                    "ipd",
                    "set",
                    "approved",
                    "orc201",
                    "--yes",
                    "--by-human",
                    "--message",
                    "approve attempt",
                ],
            ),
        ]
        for target_status, initial_status, base_argv in cases:
            with self.subTest(
                target=target_status
            ), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                child = _make_child(
                    repo,
                    id6="chd201",
                    setid="advset",
                    order=1,
                    status=target_status,
                )
                orch = _make_orchestrator(
                    repo,
                    id6="orc201",
                    setid="advset",
                    child_rows=[("01", "chd201", child.relative_to(repo).as_posix())],
                    status=initial_status,
                )
                coverage_record.write(
                    orch, "pass", model="fixture", tool="test", commit=False, repo=repo
                )
                _make_stale_child_table(orch, "| pending |", "| reviewed |")
                _commit_all(repo, "stale orchestrator for status gate")
                meta_cli.index_rebuild(repo)

                out = io.StringIO()
                err = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    rc = cli.main([*base_argv, "--dir", str(repo)])

                self.assertNotEqual(
                    rc,
                    0,
                    f"aw ipd set {target_status} must refuse stale orchestrator; stdout={out.getvalue()!r} stderr={err.getvalue()!r}",
                )
                combined = out.getvalue() + err.getvalue()
                self.assertIn(orchestrator_readiness.CODE_COVERAGE_STALE, combined)

                ctx = artifact_meta.legacy_context(repo)
                cur = artifact_meta.read("orc201", project_context=ctx)
                self.assertEqual(cur.status, initial_status)


class TestPostSweepOrchestratorCoverageReconciliation(unittest.TestCase):
    """Scenarios (c), (d), and (e): zero-probe clean sweep, auto-refresh, and fallback summary."""

    def test_clean_sweep_performs_zero_probes_and_leaves_summary_unchanged(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            child = _make_child(
                repo, id6="chd301", setid="clnset", order=1, status="reviewed"
            )
            orch = _make_orchestrator(
                repo,
                id6="orc301",
                setid="clnset",
                child_rows=[("01", "chd301", child.relative_to(repo).as_posix())],
                status="approved",
            )
            coverage_record.write(
                orch, "pass", model="fixture", tool="test", commit=False, repo=repo
            )
            _commit_all(repo, "current orchestrator coverage")
            meta_cli.index_rebuild(repo)

            run_dir = repo / ".aw" / "state" / "run-clean"
            run_dir.mkdir(parents=True, exist_ok=True)
            save_state, append_jsonl = _make_state_store(run_dir)
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-clean",
                "options": {"retry_budget": 0},
                "queue": [
                    {
                        "id6": "chd301",
                        "setid": "clnset",
                        "action": "review",
                        "status": "reviewed",
                        "review_integrated": True,
                    }
                ],
            }
            baseline_summary = render_stream.render_run_summary_table(
                state, run_dir, pal=render_stream.Palette(False), use_unicode=False
            )

            probe_calls: list[Any] = []

            def fail_if_called(*args: Any, **kwargs: Any) -> Any:
                probe_calls.append((args, kwargs))
                raise AssertionError(
                    "Probe must not be invoked when coverage is current"
                )

            result = runner_shared.reconcile_post_sweep_orchestrator_coverage(
                repo,
                run_dir,
                state,
                host="oc",
                save_state=save_state,
                append_jsonl=append_jsonl,
                runner=fail_if_called,
            )

            self.assertEqual(result, {"refreshed": [], "stale": []})
            self.assertEqual(probe_calls, [])
            self.assertNotIn("post_sweep_stale_orchestrators", state)
            self.assertNotIn("post_sweep_refreshed_orchestrators", state)
            self.assertEqual(_read_events(run_dir), [])

            after_summary = render_stream.render_run_summary_table(
                state, run_dir, pal=render_stream.Palette(False), use_unicode=False
            )
            self.assertEqual(after_summary, baseline_summary)
            self.assertNotIn(
                "Post-sweep orchestrator coverage refresh required:", after_summary
            )

    def test_stale_orchestrator_auto_refreshes_and_commits_current_coverage_pass(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            child = _make_child(
                repo, id6="chd401", setid="refset", order=1, status="reviewed"
            )
            orch = _make_orchestrator(
                repo,
                id6="orc401",
                setid="refset",
                child_rows=[("01", "chd401", child.relative_to(repo).as_posix())],
                status="approved",
            )
            coverage_record.write(
                orch, "pass", model="fixture", tool="test", commit=False, repo=repo
            )
            old_fp = coverage_record.read(
                orch.read_text(encoding="utf-8"), plan_path=orch, repo=repo
            ).fingerprint
            _make_stale_child_table(orch, "| pending |", "| reviewed |")
            _commit_all(repo, "child review edited parent child table")
            meta_cli.index_rebuild(repo)

            run_dir = repo / ".aw" / "state" / "run-refresh"
            run_dir.mkdir(parents=True, exist_ok=True)
            save_state, append_jsonl = _make_state_store(run_dir)
            # Omit setid on queue entry to also verify lazy membership resolution via id6.
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-refresh",
                "options": {"retry_budget": 0},
                "queue": [
                    {
                        "id6": "chd401",
                        "action": "review",
                        "status": "reviewed",
                        "review_integrated": True,
                    }
                ],
            }

            calls: list[list[str]] = []

            def passing_runner(
                argv: list[str], cwd: Path, timeout: float
            ) -> tuple[int, str, str]:
                calls.append(list(argv))
                return (0, runner_shared.PROBE_SENTINEL_NO_EXECUTIONS, "")

            result = runner_shared.reconcile_post_sweep_orchestrator_coverage(
                repo,
                run_dir,
                state,
                host="oc",
                save_state=save_state,
                append_jsonl=append_jsonl,
                runner=passing_runner,
            )

            self.assertEqual(len(calls), 1)
            self.assertEqual(len(result["refreshed"]), 1)
            self.assertEqual(result["stale"], [])
            refreshed_entry = result["refreshed"][0]
            self.assertEqual(refreshed_entry["id6"], "orc401")
            self.assertEqual(refreshed_entry["setid"], "refset")
            self.assertTrue(refreshed_entry["committed"])
            self.assertFalse(refreshed_entry["cached"])

            self.assertEqual(
                state["post_sweep_refreshed_orchestrators"], result["refreshed"]
            )
            self.assertNotIn("post_sweep_stale_orchestrators", state)

            # Verify persisted coverage record is now current with updated fingerprint.
            orch_text = orch.read_text(encoding="utf-8")
            rec = coverage_record.read(orch_text, plan_path=orch, repo=repo)
            self.assertEqual(rec.verdict, coverage_record.COVERAGE_PASS)
            self.assertNotEqual(rec.fingerprint, old_fp)
            self.assertTrue(
                coverage_record.is_current(orch_text, plan_path=orch, repo=repo)
            )

            events = _read_events(run_dir)
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["event"], "post-sweep-orchestrator-coverage")
            self.assertEqual(events[0]["outcome"], "refreshed")
            self.assertEqual(events[0]["id6"], "orc401")
            self.assertEqual(events[0]["setid"], "refset")
            self.assertTrue(events[0]["at"])

            summary = render_stream.render_run_summary_table(
                state, run_dir, pal=render_stream.Palette(False), use_unicode=False
            )
            self.assertNotIn(
                "Post-sweep orchestrator coverage refresh required:", summary
            )

    def test_fallback_next_step_block_on_unavailable_host_and_multiple_stale_orchestrators(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))

            chd_a = _make_child(
                repo, id6="chd501", setid="seta", order=1, status="reviewed"
            )
            orc_a = _make_orchestrator(
                repo,
                id6="orc501",
                setid="seta",
                child_rows=[("01", "chd501", chd_a.relative_to(repo).as_posix())],
                status="approved",
            )
            coverage_record.write(
                orc_a, "pass", model="fixture", tool="test", commit=False, repo=repo
            )
            _make_stale_child_table(orc_a, "| pending |", "| reviewed |")

            chd_b = _make_child(
                repo, id6="chd502", setid="setb", order=1, status="reviewed"
            )
            orc_b = _make_orchestrator(
                repo,
                id6="orc502",
                setid="setb",
                child_rows=[("01", "chd502", chd_b.relative_to(repo).as_posix())],
                status="approved",
            )
            coverage_record.write(
                orc_b, "pass", model="fixture", tool="test", commit=False, repo=repo
            )
            _make_stale_child_table(orc_b, "| pending |", "| reviewed |")

            _commit_all(repo, "two stale orchestrators")
            meta_cli.index_rebuild(repo)

            run_dir = repo / ".aw" / "state" / "run-outage"
            run_dir.mkdir(parents=True, exist_ok=True)
            save_state, append_jsonl = _make_state_store(run_dir)
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-outage",
                "options": {"retry_budget": 0},
                "queue": [
                    {
                        "id6": "chd501",
                        "setid": "seta",
                        "action": "review",
                        "status": "reviewed",
                        "review_integrated": True,
                    },
                    {
                        "id6": "chd502",
                        "setid": "setb",
                        "action": "review",
                        "status": "approved",
                    },
                ],
            }

            secret_abs = f"{repo}/secret/private-dir/probe.log"

            def outage_runner(
                argv: list[str], cwd: Path, timeout: float
            ) -> tuple[int, str, str]:
                return (
                    runner_shared._PROBE_SPAWN_FAIL_EXIT,
                    "",
                    f"spawn failed reading {secret_abs}",
                )

            result = runner_shared.reconcile_post_sweep_orchestrator_coverage(
                repo,
                run_dir,
                state,
                host="oc",
                save_state=save_state,
                append_jsonl=append_jsonl,
                runner=outage_runner,
            )

            self.assertEqual(result["refreshed"], [])
            self.assertEqual([e["id6"] for e in result["stale"]], ["orc501", "orc502"])
            for entry in result["stale"]:
                self.assertIn(
                    orchestrator_readiness.CODE_COVERAGE_COULD_NOT_ASK, entry["codes"]
                )
                self.assertEqual(entry["command"], f"aw ipd coverage {entry['id6']}")
                self.assertNotIn(str(repo), entry["reason"])
                self.assertNotIn("\n", entry["reason"])

            events = _read_events(run_dir)
            self.assertEqual(len(events), 2)
            for ev in events:
                self.assertEqual(ev["event"], "post-sweep-orchestrator-coverage")
                self.assertEqual(ev["outcome"], "needs-coverage")
                self.assertNotIn(str(repo), ev["detail"])
                self.assertTrue(ev["at"])

            # Inject a duplicate entry into state to confirm render deduplication preserves order.
            state["post_sweep_stale_orchestrators"].append(
                dict(state["post_sweep_stale_orchestrators"][0])
            )
            summary = render_stream.render_run_summary_table(
                state, run_dir, pal=render_stream.Palette(False), use_unicode=False
            )
            self.assertEqual(
                summary.count("Post-sweep orchestrator coverage refresh required:"), 1
            )
            self.assertEqual(summary.count("• orc501 (set seta):"), 1)
            self.assertEqual(summary.count("• orc502 (set setb):"), 1)
            self.assertIn("-> aw ipd coverage orc501", summary)
            self.assertIn("-> aw ipd coverage orc502", summary)
            self.assertIn("Next: aw ipd coverage orc501 orc502", summary)
            self.assertNotIn(str(repo), summary)

    def test_fallback_next_step_block_on_uncovered_obligations_single_orchestrator(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            child = _make_child(
                repo, id6="chd601", setid="uncset", order=1, status="reviewed"
            )
            orch = _make_orchestrator(
                repo,
                id6="orc601",
                setid="uncset",
                child_rows=[("01", "chd601", child.relative_to(repo).as_posix())],
                status="approved",
            )
            coverage_record.write(
                orch, "pass", model="fixture", tool="test", commit=False, repo=repo
            )
            _make_stale_child_table(orch, "| pending |", "| reviewed |")
            _commit_all(repo, "stale orchestrator with uncovered obligation")
            meta_cli.index_rebuild(repo)

            run_dir = repo / ".aw" / "state" / "run-uncovered"
            run_dir.mkdir(parents=True, exist_ok=True)
            save_state, append_jsonl = _make_state_store(run_dir)
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-uncovered",
                "options": {"retry_budget": 0},
                "queue": [
                    {
                        "id6": "chd601",
                        "setid": "uncset",
                        "action": "review",
                        "status": "reviewed",
                        "review_integrated": True,
                    }
                ],
            }

            def uncovered_runner(
                argv: list[str], cwd: Path, timeout: float
            ) -> tuple[int, str, str]:
                return (
                    0,
                    f"{runner_shared.PROBE_SENTINEL_EXECUTIONS}\nQUOTE: Coordinate Set uncset.",
                    "",
                )

            result = runner_shared.reconcile_post_sweep_orchestrator_coverage(
                repo,
                run_dir,
                state,
                host="oc",
                save_state=save_state,
                append_jsonl=append_jsonl,
                runner=uncovered_runner,
            )

            self.assertEqual(result["refreshed"], [])
            self.assertEqual(len(result["stale"]), 1)
            entry = result["stale"][0]
            self.assertEqual(entry["id6"], "orc601")
            self.assertEqual(entry["setid"], "uncset")
            self.assertIn(orchestrator_readiness.CODE_COVERAGE_FAIL, entry["codes"])
            self.assertIn("Coordinate Set uncset.", entry["reason"])

            summary = render_stream.render_run_summary_table(
                state, run_dir, pal=render_stream.Palette(False), use_unicode=False
            )
            self.assertIn("Post-sweep orchestrator coverage refresh required:", summary)
            self.assertIn("• orc601 (set uncset):", summary)
            self.assertIn("-> aw ipd coverage orc601", summary)
            self.assertIn("Next: aw ipd coverage orc601", summary)

    def test_reconcile_degrades_cleanly_on_probe_exception_with_redacted_path(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            child = _make_child(
                repo, id6="chd701", setid="excset", order=1, status="reviewed"
            )
            orch = _make_orchestrator(
                repo,
                id6="orc701",
                setid="excset",
                child_rows=[("01", "chd701", child.relative_to(repo).as_posix())],
                status="approved",
            )
            coverage_record.write(
                orch, "pass", model="fixture", tool="test", commit=False, repo=repo
            )
            _make_stale_child_table(orch, "| pending |", "| reviewed |")
            _commit_all(repo, "stale orchestrator for exception test")
            meta_cli.index_rebuild(repo)

            run_dir = repo / ".aw" / "state" / "run-exc"
            run_dir.mkdir(parents=True, exist_ok=True)
            save_state, append_jsonl = _make_state_store(run_dir)
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-exc",
                "options": {"retry_budget": 0},
                "queue": [
                    {
                        "id6": "chd701",
                        "setid": "excset",
                        "action": "review",
                        "status": "reviewed",
                        "review_integrated": True,
                    }
                ],
            }

            def exploding_asker(*args: Any, **kwargs: Any) -> Any:
                raise RuntimeError(f"boom at {repo}/internal/secret.txt\nsecond line")

            result = runner_shared.reconcile_post_sweep_orchestrator_coverage(
                repo,
                run_dir,
                state,
                host="oc",
                save_state=save_state,
                append_jsonl=append_jsonl,
                asker=exploding_asker,
            )

            self.assertEqual(result["refreshed"], [])
            self.assertEqual(len(result["stale"]), 1)
            entry = result["stale"][0]
            self.assertEqual(entry["codes"], ["coverage-refresh-error"])
            self.assertNotIn(str(repo), entry["reason"])
            self.assertNotIn("\n", entry["reason"])

            block = render_stream.format_stale_orchestrator_coverage_block(state)
            self.assertTrue(block)
            rendered = "\n".join(block)
            self.assertNotIn(str(repo), rendered)
            self.assertIn("Next: aw ipd coverage orc701", rendered)

    def test_dirty_plan_commit_failure_records_not_written_without_aborting(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            child = _make_child(
                repo, id6="chd801", setid="drtset", order=1, status="reviewed"
            )
            orch = _make_orchestrator(
                repo,
                id6="orc801",
                setid="drtset",
                child_rows=[("01", "chd801", child.relative_to(repo).as_posix())],
                status="approved",
            )
            coverage_record.write(
                orch, "pass", model="fixture", tool="test", commit=False, repo=repo
            )
            _commit_all(repo, "initial committed orchestrator")
            # Leave the stale edit uncommitted so coverage_record.write refuses to commit.
            _make_stale_child_table(orch, "| pending |", "| reviewed |")
            meta_cli.index_rebuild(repo)

            run_dir = repo / ".aw" / "state" / "run-dirty"
            run_dir.mkdir(parents=True, exist_ok=True)
            save_state, append_jsonl = _make_state_store(run_dir)
            state: dict[str, Any] = {
                "repo": str(repo),
                "run_id": "run-dirty",
                "options": {"retry_budget": 0},
                "queue": [
                    {
                        "id6": "chd801",
                        "setid": "drtset",
                        "action": "review",
                        "status": "reviewed",
                        "review_integrated": True,
                    }
                ],
            }

            result = runner_shared.reconcile_post_sweep_orchestrator_coverage(
                repo,
                run_dir,
                state,
                host="oc",
                save_state=save_state,
                append_jsonl=append_jsonl,
                asker=lambda _st, _ex, *, host, repo, runner=None: (
                    runner_shared.PROBE_ANSWER_NO_EXECUTIONS,
                    "clean",
                    (),
                ),
            )

            self.assertEqual(result["refreshed"], [])
            self.assertEqual(len(result["stale"]), 1)
            entry = result["stale"][0]
            self.assertEqual(entry["id6"], "orc801")
            self.assertEqual(
                entry["codes"], [orchestrator_readiness.CODE_COVERAGE_NOT_WRITTEN]
            )
            self.assertIn("uncommitted changes", entry["reason"])

    def test_format_stale_orchestrator_coverage_block_omits_empty_setid_and_handles_empty(
        self,
    ) -> None:
        self.assertEqual(render_stream.format_stale_orchestrator_coverage_block({}), [])
        self.assertEqual(
            render_stream.format_stale_orchestrator_coverage_block(
                {"post_sweep_stale_orchestrators": []}
            ),
            [],
        )
        lines = render_stream.format_stale_orchestrator_coverage_block(
            {
                "post_sweep_stale_orchestrators": [
                    {
                        "id6": "orc901",
                        "setid": "",
                        "reason": "stale at /home/user/repo/plan.md",
                        "command": "aw ipd coverage orc901",
                    },
                    {
                        "id6": "orc901",
                        "setid": "ignored-dup",
                        "reason": "duplicate",
                    },
                ]
            }
        )
        rendered = "\n".join(lines)
        self.assertIn("  • orc901:", rendered)
        self.assertNotIn("(set ", rendered)
        self.assertNotIn("/home/user/repo/plan.md", rendered)
        self.assertIn("  Next: aw ipd coverage orc901", rendered)


if __name__ == "__main__":
    unittest.main()
