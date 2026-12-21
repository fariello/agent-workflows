"""P16-compliant inventory-policing test suite for lifecycle automation policy (plan 54rus-hug83, E-04).

Verifies spec 96neb-muh63 Sections 3.9, 3.10, and Criteria 4 and 14 using strictly runtime and
behavioral assertions (zero source-file inspection: no inspect.getsource, ast.parse, read_text,
or regex scans over agent_workflows/*.py, per GUIDING_PRINCIPLES.md P16):
- Every row in AUTOMATED_TRANSITION_INVENTORY has a unique site_id, canonical artifact_type,
  legal transition pair key(s), runtime-resolvable callable via importlib + getattr, and valid
  parenthesis-free non-human-looking automated actor_shape.
- AUTOMATED_TRANSITION_INVENTORY and INVENTORY_EXCLUDED_OPERATIONS are disjoint and cover every
  Section 3.1-3.7, 3.10 (A-1..A-5), and HEAD 6249c9c8a / 4ea3f09a5 site and exclusion.
- perform_policy_transition and assert_registered_site refuse unregistered site_ids fail-closed.
- validate_inventory_completeness fails naming any simulated/unlisted automated site or table defect.
- Behavioral spy invocations across every entrypoint in AUTOMATED_TRANSITION_INVENTORY prove
  every registered site invokes lifecycle_policy under its declared site_id at runtime.
"""

from __future__ import annotations

import argparse
import importlib
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import (
    artifact_meta,
    attention_contract as ac,
    autoclose,
    ipd_lifecycle,
    lifecycle_policy as lp,
    production_checks,
    prompt_run,
    review_split,
    runner_shared,
    split_coverage,
)
from agent_workflows.runners import oc as oc_runner
from agent_workflows.term import Term
from tests import support
from tests.record_builder import RecordBuilder


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _init_git_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "README.md").write_text("# Test repo\n", encoding="utf-8")
    (repo / "src.txt").write_text("seed\n", encoding="utf-8")
    _git(repo, "add", "README.md", "src.txt")
    _git(repo, "commit", "-m", "initial commit")
    return repo


class InventoryDataContractTests(unittest.TestCase):
    """Runtime schema, symbol resolution, disjointness, and actor validity checks."""

    EXPECTED_SITE_IDS = frozenset(
        {
            "full_auto.set_plan_approved",
            "runner.driver_finalize",
            "runner.retire_orchestrator",
            "runner.close_backlog_item",
            "runner.spec_implementing",
            "runner.backlog_graduated",
            "runner.backlog_rollback_open",
            "runner.review_orchestrator_demote",
            "runner.promote_reviewed_plan",
            "runner.rereview_demote",
            "review_split.retire_original",
            "prompt_run.mark_executed",
            "oc.finalize_orchestrator_legacy",
            "autoclose.close_backlog_item",
            "autoclose.spec_implementing",
            "autoclose.spec_implemented",
        }
    )

    EXPECTED_EXCLUDED_IDS = frozenset(
        {
            "runner.driver_begin",
            "runner.perform_coordinator_proposal_file",
            "runner.spec_note",
            "work_cmd.run_finish",
            "ipd_lifecycle.finalize_transaction",
            "release_readiness.gate_leak_scan",
            "release_readiness.gate_ipd_lint",
            "upgrade_rehearsal.run_install",
        }
    )

    def test_every_inventory_row_has_valid_type_keys_callable_symbol_and_actor(
        self,
    ) -> None:
        seen_ids: set[str] = set()
        for site in lp.AUTOMATED_TRANSITION_INVENTORY:
            self.assertNotIn(
                site.site_id, seen_ids, f"duplicate site_id: {site.site_id}"
            )
            seen_ids.add(site.site_id)

            self.assertIn(site.artifact_type, ac.CANONICAL_ARTIFACT_TYPES)
            self.assertTrue(site.transitions, f"{site.site_id} has empty transitions")
            for key in site.transitions:
                parsed = lp.parse_transition_key(key)
                self.assertIsNotNone(
                    parsed, f"illegal transition key {key!r} on {site.site_id}"
                )
                assert parsed is not None
                self.assertEqual(parsed[0], site.artifact_type)

            mod = importlib.import_module(site.module)
            target = getattr(mod, site.symbol, None)
            self.assertTrue(
                callable(target),
                f"{site.site_id} symbol {site.module}.{site.symbol} is not callable",
            )

            self.assertIsNone(
                ac.actor_refusal(site.actor_shape),
                f"{site.site_id} actor_shape {site.actor_shape!r} failed actor_refusal",
            )
            self.assertFalse(
                lp.actor_is_human_looking(site.actor_shape),
                f"{site.site_id} actor_shape {site.actor_shape!r} looks human",
            )
            self.assertIs(lp.assert_registered_site(site.site_id), site)

        self.assertEqual(seen_ids, self.EXPECTED_SITE_IDS)

    def test_excluded_operations_are_disjoint_callable_and_documented(self) -> None:
        reg_ids = {s.site_id for s in lp.AUTOMATED_TRANSITION_INVENTORY}
        exc_ids = [o.operation_id for o in lp.INVENTORY_EXCLUDED_OPERATIONS]
        self.assertEqual(
            len(exc_ids), len(set(exc_ids)), "duplicate excluded operation_id"
        )
        self.assertFalse(reg_ids & set(exc_ids), "inventory and exclusions collide")
        self.assertTrue(self.EXPECTED_EXCLUDED_IDS.issubset(set(exc_ids)))

        for op in lp.INVENTORY_EXCLUDED_OPERATIONS:
            self.assertTrue(op.reason.strip(), f"empty reason on {op.operation_id}")
            mod = importlib.import_module(op.module)
            self.assertTrue(
                callable(getattr(mod, op.symbol, None)),
                f"excluded {op.operation_id} symbol {op.module}.{op.symbol} not callable",
            )


class FailClosedPolicingTests(unittest.TestCase):
    """Fail-closed site registration and validate_inventory_completeness negative proofs."""

    def test_assert_registered_site_refuses_unregistered_and_empty_ids(self) -> None:
        for bad in ("runner.unregistered_site", "", "   ", None):
            with self.assertRaises(ValueError) as ctx:
                lp.assert_registered_site(bad)  # type: ignore[arg-type]
            self.assertIn(
                "unregistered automated transition site_id", str(ctx.exception)
            )

    def test_perform_policy_transition_refuses_unregistered_site_without_running_command(
        self,
    ) -> None:
        argv_spy = mock.Mock(side_effect=AssertionError("argv_builder must not run"))
        exec_spy = mock.Mock(side_effect=AssertionError("run_checked must not run"))
        with tempfile.TemporaryDirectory(prefix="aw_lp_unreg_") as td:
            outcome = lp.perform_policy_transition(
                "runner.never_registered_advance",
                Path(td),
                "ipd",
                "reviewed",
                "auto-approved",
                "abc123",
                actor="aw oc run --full-auto",
                message="attempt",
                condition_state=lp.ConditionState(is_automated=True),
                argv_builder=argv_spy,
                run_checked=exec_spy,
            )
        self.assertFalse(outcome.permitted)
        self.assertEqual(outcome.closure_kind, lp.CLOSURE_INVALID_INPUT)
        self.assertIn("runner.never_registered_advance", outcome.reason)
        argv_spy.assert_not_called()
        exec_spy.assert_not_called()

    def test_validate_inventory_completeness_passes_on_known_and_fails_on_unlisted_site(
        self,
    ) -> None:
        all_known = [
            *(s.site_id for s in lp.AUTOMATED_TRANSITION_INVENTORY),
            *(o.operation_id for o in lp.INVENTORY_EXCLUDED_OPERATIONS),
        ]
        validated = lp.validate_inventory_completeness(all_known)
        self.assertEqual(set(validated), set(all_known))

        simulated_new_site = "runner.new_unlisted_automated_advance"
        with self.assertRaises(ValueError) as ctx:
            lp.validate_inventory_completeness([*all_known, simulated_new_site])
        self.assertIn(simulated_new_site, str(ctx.exception))

    def test_validate_inventory_completeness_catches_table_collision_and_duplicates(
        self,
    ) -> None:
        # Simulated collision between AUTOMATED_TRANSITION_INVENTORY and INVENTORY_EXCLUDED_OPERATIONS
        colliding = lp.ExcludedOperation(
            "runner.driver_finalize",
            "agent_workflows.runner_shared",
            "driver_finalize",
            "simulated collision",
        )
        with mock.patch.object(
            lp,
            "INVENTORY_EXCLUDED_OPERATIONS",
            (*lp.INVENTORY_EXCLUDED_OPERATIONS, colliding),
        ):
            with self.assertRaises(ValueError) as ctx:
                lp.validate_inventory_completeness(["runner.driver_finalize"])
            self.assertIn("overlapping", str(ctx.exception))
            self.assertIn("runner.driver_finalize", str(ctx.exception))

        # Simulated duplicate site_id in AUTOMATED_TRANSITION_INVENTORY
        dup_site = lp.AUTOMATED_TRANSITION_INVENTORY[0]
        with mock.patch.object(
            lp,
            "AUTOMATED_TRANSITION_INVENTORY",
            (*lp.AUTOMATED_TRANSITION_INVENTORY, dup_site),
        ):
            with self.assertRaises(ValueError) as ctx2:
                lp.validate_inventory_completeness([dup_site.site_id])
            self.assertIn("duplicate site_id", str(ctx2.exception))
            self.assertIn(dup_site.site_id, str(ctx2.exception))


class BehavioralLiveEntrypointSpyTests(unittest.TestCase):
    """Criterion 4: behavioral spy proves EVERY inventory site invokes lifecycle_policy under its declared site_id."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory(prefix="aw_lp_spy_")
        self.addCleanup(self._tmp.cleanup)
        self.repo = _init_git_repo(Path(self._tmp.name))
        self.run_dir = Path(self._tmp.name) / "run"
        self.run_dir.mkdir(parents=True, exist_ok=True)

    def test_every_inventory_site_invokes_lifecycle_policy_under_its_declared_site_id(
        self,
    ) -> None:
        observed_sites: set[str] = set()
        orig_perform = lp.perform_policy_transition
        orig_assert = lp.assert_registered_site

        def spy_perform(site_id: str, *a: Any, **kw: Any) -> Any:
            observed_sites.add(site_id)
            return orig_perform(site_id, *a, **kw)

        def spy_assert(site_id: str) -> Any:
            observed_sites.add(site_id)
            return orig_assert(site_id)

        # Seed minimal artifacts for all 13 sites.
        RecordBuilder(self.repo).plan(
            title="Reviewed plan",
            when="2026-12-10",
            id6="spy001",
            set="spyset",
            order=1,
            slug="reviewed-plan",
            status="reviewed",
            readiness="go-pending-approval",
            scope_paths="src.txt",
        )
        plan_app = Path(
            RecordBuilder(self.repo).plan(
                title="Approved plan",
                when="2026-12-10",
                id6="spy002",
                set="spyset2",
                order=1,
                slug="approved-plan",
                status="approved",
                scope_paths="src.txt",
            )
        )
        orch_child = Path(
            RecordBuilder(self.repo).plan(
                title="Orch child",
                when="2026-12-10",
                id6="spy004",
                set="spyset3",
                order=1,
                slug="orch-child",
                status="executed",
                disposition="executed",
                scope_paths="src.txt",
            )
        )
        orch_body = "\n".join(
            [
                "## Goal",
                "",
                "Coordinate Set execution across children.",
                "",
                "## Detailed Implementation Checklist (TODO)",
                "",
                "- [ ] E-01 CONFIRM spy004 REACHED executed",
                "  - Depends on: none",
                "  - Expected outcome: `spy004` is under `.aw/records/plans/executed/`.",
                "  - Execution state: pending",
                "",
                "## Child IPDs, sequence, and dependencies",
                "",
                "| Order | Id | File | What it does | Depends on |",
                "|---|---|---|---|---|",
                f"| 01 | `spy004` | `{orch_child.name}` | Orch child. | none |",
                "",
                "## Completion criteria (the whole Set is done only when)",
                "",
                "- Child `spy004` reaches `executed`.",
                "",
                "## Cross-IPD validation",
                "",
                "- Run `python3 -m pytest`.",
                "",
                "## Deferred / out of scope (with reason)",
                "",
                "- None.",
                "",
                "## Scope check",
                "",
                "- Over-scope: none.",
                "- Under-scope: none.",
                "",
                "## Required tests / validation",
                "",
                "- `python3 -m pytest`",
                "",
                "## Open questions",
                "",
                "- None.",
                "",
                "## Validation and cross-check (verify before reporting the Set complete)",
                "",
                "- [ ] V-01 validates E-01",
                "  - Required evidence: paste path of executed `spy004`.",
                "  - Observed evidence:",
                "  - Result: pending",
                "",
                "## Approval and execution gate",
                "",
                "- Execute only after explicit approval.",
            ]
        )
        orch_plan = Path(
            RecordBuilder(self.repo).plan(
                title="Orch plan",
                when="2026-12-10",
                id6="spy003",
                set="spyset3",
                order=0,
                slug="orch-plan",
                status="approved",
                plan_role="orchestrator",
                scope_paths="src.txt",
                body=orch_body,
            )
        )
        bkl_close = Path(
            RecordBuilder(self.repo).backlog(
                id6="spy005",
                set="spyset5",
                order=1,
                slug="bkl-close",
                status="graduated",
                summary="Close spy",
            )
        )
        spec_prod = Path(
            RecordBuilder(self.repo).spec(
                title="Spec prod",
                when="2026-12-10",
                id6="spy006",
                set="spyset6",
                order=1,
                slug="spec-prod",
                status="approved",
            )
        )
        bkl_prod = Path(
            RecordBuilder(self.repo).backlog(
                id6="spy007",
                set="spyset7",
                order=1,
                slug="bkl-prod",
                status="open",
                summary="Grad spy",
            )
        )
        orch_demote = Path(
            RecordBuilder(self.repo).plan(
                title="Orch demote",
                when="2026-12-10",
                id6="spy008",
                set="spyset8",
                order=0,
                slug="orch-demote",
                status="reviewed",
                plan_role="orchestrator",
                readiness="go-pending-approval",
                scope_paths="src.txt",
            )
        )
        plan_promote = Path(
            RecordBuilder(self.repo).plan(
                title="Promote plan",
                when="2026-12-10",
                id6="spy009",
                set="spyset9",
                order=1,
                slug="promote-plan",
                status="to-review",
                readiness="go-pending-approval",
                scope_paths="src.txt",
            )
        )
        artifact_meta.append(
            "spy009",
            [
                {
                    "op": "review",
                    "round": 1,
                    "reviewer": "reviewer",
                    "verdict": "APPROVE WITH REVISIONS APPLIED",
                    "readiness": "go-pending-approval",
                    "review_kind": "gate",
                }
            ],
            project_context=artifact_meta.legacy_context(self.repo),
            actor={"tool": "aw reviews record"},
        )
        plan_rerev = Path(
            RecordBuilder(self.repo).plan(
                title="Rereview plan",
                when="2026-12-10",
                id6="spy010",
                set="spyset10",
                order=1,
                slug="rereview-plan",
                status="approved",
                scope_paths="src.txt",
            )
        )
        split_orig = Path(
            RecordBuilder(self.repo).plan(
                title="Split orig",
                when="2026-12-10",
                id6="spy011",
                set="spyset11",
                order=1,
                slug="split-orig",
                status="to-review",
                scope_paths="src.txt",
            )
        )
        split_orch = Path(
            RecordBuilder(self.repo).plan(
                title="Split new orch",
                when="2026-12-10",
                id6="spy110",
                set="spynew11",
                order=0,
                slug="split-new-orch",
                status="to-review",
                plan_role="orchestrator",
                scope_paths="src.txt",
            )
        )
        split_child = Path(
            RecordBuilder(self.repo).plan(
                title="Split new child",
                when="2026-12-10",
                id6="spy111",
                set="spynew11",
                order=1,
                slug="split-new-child",
                status="to-review",
                scope_paths="src.txt",
            )
        )
        RecordBuilder(self.repo).prompt(
            id6="spy012",
            set="spyset12",
            order=1,
            slug="spy-prompt",
            status="pending",
            prompt_kind="run-once",
            body="Hello.\n",
        )
        RecordBuilder(self.repo).backlog(
            id6="spy013",
            set="spyset13",
            order=1,
            slug="spy-autoclose-bkl",
            status="graduated",
            summary="Autoclose backlog spy",
        )
        RecordBuilder(self.repo).plan(
            title="Spy autoclose backlog plan",
            when="2026-12-10",
            id6="spy131",
            set="spyset13",
            order=1,
            slug="spy-autoclose-bkl-plan",
            status="executed",
            disposition="executed",
            from_backlog="spy013",
            scope_paths="src.txt",
        )
        RecordBuilder(self.repo).spec(
            title="Spy autoclose spec",
            when="2026-12-10",
            id6="spy014",
            set="spyset14",
            order=1,
            slug="spy-autoclose-spec",
            status="approved",
        )
        RecordBuilder(self.repo).plan(
            title="Spy autoclose spec plan",
            when="2026-12-10",
            id6="spy141",
            set="spyset14",
            order=1,
            slug="spy-autoclose-spec-plan",
            status="executed",
            disposition="executed",
            from_spec="spy014",
            scope_paths="src.txt",
        )
        _git(self.repo, "add", ".aw")
        _git(self.repo, "commit", "-m", "seed spy fixtures")

        real_subproc = subprocess.run

        def ok_proc(argv: list[str], **_kw: Any) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(
                argv,
                0,
                stdout=json.dumps(
                    {"schema": "aw.agent/v1", "summary": "ok", "diagnostics": []}
                ),
                stderr="",
            )

        with (
            mock.patch.object(lp, "perform_policy_transition", side_effect=spy_perform),
            mock.patch.object(lp, "assert_registered_site", side_effect=spy_assert),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            # 1. full_auto.set_plan_approved
            runner_shared.set_plan_approved(
                self.repo,
                "spy001",
                "auto-approved",
                labels=runner_shared.OC_HOST_LABELS,
                argv_builder=lambda a: ["aw-pin", *a],
                run_checked=lambda _cmd, cwd=None: "ok",
            )

            # 2. runner.driver_finalize
            with (
                mock.patch.object(
                    runner_shared, "compute_scope_reconciliation", return_value=({}, {})
                ),
                mock.patch.object(
                    runner_shared.subprocess,
                    "run",
                    side_effect=lambda argv, *a, **kw: ok_proc(argv)
                    if (argv and argv[0] == "aw-pin")
                    else real_subproc(argv, *a, **kw),
                ),
            ):
                runner_shared.driver_finalize(
                    self.repo,
                    plan_app,
                    "spy002",
                    "aw oc run model=test",
                    "done",
                    labels=runner_shared.OC_HOST_LABELS,
                    env_builder=lambda: {},
                    argv_builder=lambda a: ["aw-pin", *a],
                )

            # 3. runner.retire_orchestrator
            orch_item: dict[str, Any] = {
                "id6": "spy003",
                "setid": "spyset3",
                "action": "orchestrate",
                "status": "queued",
                "configured_file": str(orch_plan.relative_to(self.repo)),
            }
            orch_state: dict[str, Any] = {
                "run_id": "run-spy",
                "repo": str(self.repo),
                "host": "oc",
                "options": {"model": "test"},
                "queue": [
                    orch_item,
                    {
                        "id6": "spy004",
                        "setid": "spyset3",
                        "action": "execute",
                        "status": "executed",
                    },
                ],
            }
            with (
                mock.patch(
                    "agent_workflows.orchestrator_readiness.review_readiness",
                    return_value=mock.Mock(ready=True, findings=()),
                ),
                mock.patch.object(
                    ipd_lifecycle,
                    "retire_orchestrator",
                    return_value=ipd_lifecycle.FinalizeResult(0, "abc", "ok", {}, ()),
                ),
            ):
                orch_decision = runner_shared.dispatch_orchestrator_item(
                    self.repo,
                    self.run_dir,
                    orch_state,
                    orch_item,
                    actor="aw oc run model=test",
                    terminal_states={"executed", "fail-depend"},
                    success_states={"executed"},
                )
            self.assertEqual(
                orch_decision.outcome,
                runner_shared.ORCH_DISPATCH_RETIRE,
                orch_decision.detail,
            )

            # 4. runner.close_backlog_item
            runner_shared.close_backlog_item(
                self.repo,
                bkl_close,
                "spy005",
                "",
                "closed",
                run_checked=lambda _cmd, cwd=None: "ok",
                actor="aw oc run model=test",
            )

            # 5. runner.spec_implementing (execute_item_core A-1)
            log_file = self.run_dir / "logs" / "spy.log"
            log_file.parent.mkdir(parents=True, exist_ok=True)
            log_file.write_text("ok\n", encoding="utf-8")
            spec_item: dict[str, Any] = {
                "id6": "spy006",
                "position": 1,
                "setid": "spyset6",
                "artifact_type": "spec",
                "action": "plan",
                "status": "queued",
                "configured_file": str(spec_prod.relative_to(self.repo)),
                "attempts": [],
            }
            spec_state: dict[str, Any] = {
                "run_id": "run-spy-spec",
                "repo": str(self.repo),
                "host": "oc",
                "options": {
                    "model": "test",
                    "isolate_worktree": False,
                    "no_verify": True,
                },
                "queue": [spec_item],
            }

            def _spawn_spec(
                *_a: Any, **_kw: Any
            ) -> tuple[int, str | None, Path, list[str]]:
                RecordBuilder(self.repo).plan(
                    title="Spy spec child",
                    when="2026-12-10",
                    id6="spy601",
                    set="spyset6",
                    order=1,
                    slug="spy-spec-child",
                    status="to-review",
                    from_spec="spy006",
                    scope_paths="src.txt",
                )
                return 0, None, log_file, []

            real_oc_run_checked = oc_runner.run_checked

            def _fast_oc_run_checked(cmd: list[str], *a: Any, **kw: Any) -> str:
                if cmd and cmd[0] == "git":
                    return real_oc_run_checked(cmd, *a, **kw)
                return "ok"

            with (
                mock.patch.object(
                    oc_runner, "run_checked", side_effect=_fast_oc_run_checked
                ),
                mock.patch.object(
                    runner_shared,
                    "commit_spec_production_output",
                    return_value=(None, [], []),
                ),
                mock.patch.object(
                    runner_shared,
                    "commit_spec_transition_output",
                    return_value=(None, []),
                ),
                mock.patch.object(
                    production_checks, "spec_plan_count", return_value=[]
                ),
                mock.patch.object(production_checks, "spec_plan_set", return_value=[]),
                mock.patch.object(
                    production_checks, "spec_plan_conformance", return_value=[]
                ),
                mock.patch.object(
                    production_checks, "spec_plan_gate_carry", return_value=[]
                ),
            ):
                runner_shared.execute_item_core(
                    self.run_dir,
                    spec_state,
                    spec_item,
                    False,
                    driver_module=oc_runner,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_spawn_spec,
                    spawn_verifier=_spawn_spec,
                    raw_launcher=_spawn_spec,
                    run_suite_check=lambda _r, _id: None,
                    process_backlog_close=lambda *_a, **_k: None,
                )

            # 6 & 7. runner.backlog_graduated (A-2) and runner.backlog_rollback_open (A-3)
            bkl_item: dict[str, Any] = {
                "id6": "spy007",
                "position": 1,
                "setid": "spyset7",
                "artifact_type": "backlog",
                "action": "plan",
                "status": "queued",
                "configured_file": str(bkl_prod.relative_to(self.repo)),
                "attempts": [],
            }
            bkl_state: dict[str, Any] = {
                "run_id": "run-spy-bkl",
                "repo": str(self.repo),
                "host": "oc",
                "options": {
                    "model": "test",
                    "isolate_worktree": False,
                    "no_verify": True,
                },
                "queue": [bkl_item],
            }

            def _spawn_bkl(
                *_a: Any, **_kw: Any
            ) -> tuple[int, str | None, Path, list[str]]:
                RecordBuilder(self.repo).plan(
                    title="Spy bkl child",
                    when="2026-12-10",
                    id6="spy701",
                    set="spyset7",
                    order=1,
                    slug="spy-bkl-child",
                    status="to-review",
                    from_backlog="spy007",
                    scope_paths="src.txt",
                )
                return 0, None, log_file, []

            def _fast_bkl_subproc(argv: list[str], *a: Any, **kw: Any) -> Any:
                if argv and argv[0] != "git":
                    return subprocess.CompletedProcess(
                        argv, 0, stdout="ok\n", stderr=""
                    )
                return real_subproc(argv, *a, **kw)

            with (
                mock.patch.object(
                    runner_shared.subprocess, "run", side_effect=_fast_bkl_subproc
                ),
                mock.patch.object(
                    runner_shared,
                    "commit_backlog_production_output",
                    return_value=(None, [], []),
                ),
                mock.patch.object(
                    runner_shared,
                    "commit_backlog_transition_output",
                    return_value=(None, []),
                ),
                mock.patch.object(
                    production_checks, "backlog_graduate_count", return_value=[]
                ),
                mock.patch.object(
                    production_checks, "backlog_graduate_set", return_value=[]
                ),
                mock.patch.object(
                    production_checks, "backlog_graduate_ipd", return_value=[]
                ),
                mock.patch.object(
                    production_checks, "backlog_gate_handoff", return_value=[]
                ),
                mock.patch.object(
                    production_checks, "backlog_graduate_legitimacy", return_value=[]
                ),
                mock.patch.object(
                    production_checks,
                    "backlog_cross_tree",
                    return_value=[("SPY-ROLLBACK", "spy007", "trigger A-3")],
                ),
            ):
                runner_shared.execute_item_core(
                    self.run_dir,
                    bkl_state,
                    bkl_item,
                    False,
                    driver_module=oc_runner,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_spawn_bkl,
                    spawn_verifier=_spawn_bkl,
                    raw_launcher=_spawn_bkl,
                    run_suite_check=lambda _r, _id: None,
                    process_backlog_close=lambda *_a, **_k: None,
                )

            # 8. runner.review_orchestrator_demote (A-4)
            with (
                mock.patch(
                    "agent_workflows.orchestrator_readiness.review_readiness",
                    return_value=mock.Mock(
                        ready=False,
                        findings=(mock.Mock(subject="spy008", detail="uncovered"),),
                    ),
                ),
                mock.patch.object(
                    runner_shared,
                    "review_orchestrator_retry_decision",
                    return_value=mock.Mock(retry=False, cap=None, attempts=0, key="k"),
                ),
                mock.patch.object(runner_shared, "run_checked", return_value="ok"),
                mock.patch.object(
                    runner_shared.subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess(
                        [], 0, stdout="", stderr=""
                    ),
                ),
            ):
                runner_shared.handle_review_orchestrator_readiness(
                    tree=self.repo,
                    item={
                        "id6": "spy008",
                        "setid": "spyset8",
                        "entry_type": "ipd",
                        "action": "review",
                        "configured_file": str(orch_demote.relative_to(self.repo)),
                    },
                    attempt={},
                    state={
                        "run_id": "run-spy-a4",
                        "repo": str(self.repo),
                        "host": "oc",
                        "options": {"model": "test"},
                        "queue": [],
                    },
                    run_dir=self.run_dir,
                    attempt_no=1,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    tracker=None,
                    work_dir=None,
                    wt_handle=None,
                    plan_path=orch_demote,
                    disposition="reviewed",
                    exit_code=0,
                    save_state=lambda _rd, _s: None,
                    append_jsonl=lambda *_a, **_k: None,
                )

            # 9. runner.promote_reviewed_plan
            with mock.patch.object(runner_shared, "run_checked", return_value="ok"):
                runner_shared._promote_reviewed_plan(
                    self.repo,
                    {
                        "id6": "spy009",
                        "configured_file": str(plan_promote.relative_to(self.repo)),
                    },
                    plan_promote.read_text(encoding="utf-8"),
                )

            # 10. runner.rereview_demote
            class _StopRereview(Exception):
                pass

            rr_item: dict[str, Any] = {
                "id6": "spy010",
                "position": 1,
                "setid": "spyset10",
                "entry_type": "ipd",
                "action": "review",
                "rereview": True,
                "status": "queued",
                "configured_file": str(plan_rerev.relative_to(self.repo)),
                "attempts": [],
            }
            rr_state: dict[str, Any] = {
                "run_id": "run-spy-rr",
                "repo": str(self.repo),
                "host": "oc",
                "options": {"model": "test", "isolate_worktree": False},
                "queue": [rr_item],
            }
            with (
                mock.patch.object(
                    oc_runner, "run_checked", side_effect=_fast_oc_run_checked
                ),
                self.assertRaises(_StopRereview),
            ):
                runner_shared.execute_item_core(
                    self.run_dir,
                    rr_state,
                    rr_item,
                    False,
                    driver_module=oc_runner,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=mock.Mock(side_effect=_StopRereview()),
                    spawn_verifier=mock.Mock(side_effect=_StopRereview()),
                    raw_launcher=mock.Mock(side_effect=_StopRereview()),
                    run_suite_check=lambda _r, _id: None,
                    process_backlog_close=lambda *_a, **_k: None,
                )

            # 11. review_split.retire_original
            review_split.apply_split_graph_and_retire(
                self.repo,
                "spy011",
                "spynew11",
                [split_orch, split_child],
                "spy110",
                actor="review-split",
                coverage_evidence=split_coverage.SplitCoverageEvidence(
                    answer="covered",
                    original_id6="spy011",
                    original_digest=split_coverage.original_digest(
                        split_orig.read_text(encoding="utf-8")
                    ),
                    host="oc",
                    detail="SPLIT: PRESERVES ORIGINAL",
                ),
            )

            # 12. prompt_run.mark_executed
            prompt_run.run_prompt_command(
                argparse.Namespace(
                    target="spy012",
                    file=None,
                    text=None,
                    dir=str(self.repo),
                    host="oc",
                    profile=None,
                    model=None,
                    variant=None,
                    effort=None,
                    isolate_worktree=False,
                    add_dir=[],
                    audit=False,
                    verify_only=False,
                    session=None,
                    continue_session=False,
                    timeout=None,
                    stall_timeout=None,
                    quiet=True,
                    raw=False,
                    verbose=0,
                    title_style=None,
                    dry_run=False,
                    allow_terminal=False,
                    mark_executed=True,
                    message="spy prompt run",
                    policy_allow=None,
                    policy_deny=None,
                ),
                repo_root=self.repo,
                term=Term(),
                adapter_resolver=lambda _r: (lambda _argv: 0),
            )

            # 13. oc.finalize_orchestrator_legacy
            with mock.patch.object(oc_runner, "run_checked", return_value="ok"):
                oc_runner.finalize_orchestrator(self.repo, "spy003", "legacy rollup")

            # 14. autoclose.close_backlog_item
            bkl_ac_res = autoclose.close_backlog_autoclose(
                self.repo,
                "spy013",
                triggering_plan_id6="spy131",
                commit_mode="defer",
            )
            self.assertTrue(bkl_ac_res.closed, bkl_ac_res.reason)

            # 15 & 16. autoclose.spec_implementing and autoclose.spec_implemented
            spec_ac_res = autoclose.close_spec_autoclose(
                self.repo,
                "spy014",
                triggering_plan_id6="spy141",
                commit_mode="defer",
            )
            self.assertTrue(spec_ac_res.closed, spec_ac_res.reason)

        declared = {s.site_id for s in lp.AUTOMATED_TRANSITION_INVENTORY}
        self.assertEqual(
            observed_sites,
            declared,
            f"Missing sites: {declared - observed_sites}; unexpected: {observed_sites - declared}",
        )
        validated = lp.validate_inventory_completeness(observed_sites)
        self.assertEqual(set(validated), declared)


if __name__ == "__main__":
    unittest.main()
