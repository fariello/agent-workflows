#!/usr/bin/env python3
"""Behavioral tests for filtering pre-executed skip items from runner startup output (72dem-qic85).

Covers all four startup surfaces and durable run logs across both `agent_workflows.runners.agy`
(`aw agy run`) and `agent_workflows.runners.oc` (`aw oc run`):

1. `spec_impacts_for_queue`, `queue_with_plan_paths`, and `enforce_spec_edit_ack_gate`
2. `format_run_order_announcement` and `announce_run_order` (run order + `SPEC CHANGES:`)
3. `format_slated_artifacts_table` (default omission and `include_skipped=True`)
4. `print_status` on both `agy` and `oc` host wrappers and `runner_shared.print_status`
5. End-to-end `initialize_run` with `--prepare-only` on both `agy` and `oc`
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

from agent_workflows import render_stream, runner_shared
from agent_workflows.runners import agy as agy_runipd
from agent_workflows.runners import oc as oc_runipd
from tests.record_builder import RecordBuilder


def _make_repo(root: Path) -> Path:
    """Create a minimal git repository layout for runner startup tests."""
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (root / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (root / ".aw" / "records" / "plans" / "executed").mkdir(parents=True, exist_ok=True)
    (root / ".aw" / "records" / "runs").mkdir(parents=True, exist_ok=True)
    return root


def _write_plan(
    repo: Path,
    *,
    id6: str,
    setid: str = "mixset",
    order: int = 1,
    slug: str = "plan",
    status: str = "approved",
    scope_paths: str = "src/work.py",
    item_dependencies: str = "none",
) -> Path:
    eff_approval = (
        "2026-12-09, human: approved"
        if status in ("approved", "auto-approved")
        else None
    )
    eff_readiness = (
        "go-pending-approval"
        if status in ("reviewed", "approved", "auto-approved")
        else None
    )
    eff_disposition = "executed" if status == "executed" else None
    return Path(
        RecordBuilder(repo).plan(
            title=f"Plan {id6}",
            when="2026-12-09",
            plan_role="child",
            scope_paths=scope_paths,
            item_dependencies=item_dependencies,
            status=status,
            disposition=eff_disposition,
            set=setid,
            order=order,
            slug=slug,
            priority="medium",
            work_kind="chore",
            approval=eff_approval,
            readiness=eff_readiness,
            author="test",
            id6=id6,
        )
    )


def _make_run_dir(repo: Path, run_id: str, state: dict[str, Any]) -> Path:
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    for sub in ("sessions", "outcomes", "prompts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
    return run_dir


def _read_events(run_dir: Path) -> list[dict[str, Any]]:
    events_path = run_dir / "events.jsonl"
    if not events_path.exists():
        return []
    return [
        json.loads(line)
        for line in events_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class SpecEditStartupFilterTests(unittest.TestCase):
    """E-01: spec_impacts_for_queue, queue_with_plan_paths, and enforce_spec_edit_ack_gate."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _make_repo(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _dummy_write_report(self, run_dir: Path, state: dict[str, Any]) -> None:
        pass

    def test_spec_impacts_for_queue_skips_pre_executed_and_keeps_minimal_dicts(
        self,
    ) -> None:
        done_path = _write_plan(
            self.repo,
            id6="don001",
            order=1,
            slug="done-plan",
            status="executed",
            scope_paths="docs/done.spec.md",
        )
        run_path = _write_plan(
            self.repo,
            id6="run001",
            order=2,
            slug="run-plan",
            status="approved",
            scope_paths="docs/run.spec.md",
        )
        min_path = _write_plan(
            self.repo,
            id6="min001",
            order=3,
            slug="min-plan",
            status="approved",
            scope_paths="docs/min.spec.md",
        )
        rev_path = _write_plan(
            self.repo,
            id6="rev001",
            order=4,
            slug="rev-plan",
            status="reviewed",
            scope_paths="docs/rev.spec.md",
        )

        queue = [
            {
                "id6": "don001",
                "setid": "mixset",
                "path": str(done_path),
                "status": "executed",
                "initial_status": "executed",
                "action": "skip",
                "attempts": [],
            },
            {
                "id6": "run001",
                "setid": "mixset",
                "path": str(run_path),
                "status": "queued",
                "initial_status": "approved",
                "action": "execute",
                "attempts": [],
            },
            # Minimal dictionary omitting status/action/initial_status keys
            {
                "id6": "min001",
                "setid": "mixset",
                "path": str(min_path),
            },
            # Reviewed awaiting approval must remain visible
            {
                "id6": "rev001",
                "setid": "mixset",
                "path": str(rev_path),
                "status": "reviewed",
                "initial_status": "reviewed",
                "action": "execute",
                "attempts": [],
            },
        ]

        impacts = runner_shared.spec_impacts_for_queue(self.repo, queue)
        impact_ids = [imp["id6"] for imp in impacts]
        self.assertEqual(impact_ids, ["run001", "min001", "rev001"])

    def test_queue_with_plan_paths_preserves_skip_classification_keys(self) -> None:
        done_path = _write_plan(
            self.repo,
            id6="don002",
            order=1,
            slug="done-preserve",
            status="executed",
            scope_paths="docs/done.spec.md",
        )
        rel = str(done_path.relative_to(self.repo))
        resolved = runner_shared.queue_with_plan_paths(
            self.repo,
            [
                {
                    "id6": "don002",
                    "setid": "mixset",
                    "configured_file": rel,
                    "status": "executed",
                    "initial_status": "executed",
                    "action": "skip",
                    "attempts": [],
                }
            ],
        )
        self.assertEqual(len(resolved), 1)
        entry = resolved[0]
        self.assertEqual(entry["status"], "executed")
        self.assertEqual(entry["initial_status"], "executed")
        self.assertEqual(entry["action"], "skip")
        self.assertEqual(entry["attempts"], [])

    def test_gate_pre_executed_only_spec_edits_proceeds_without_prompt_or_refusal(
        self,
    ) -> None:
        done_path = _write_plan(
            self.repo,
            id6="don003",
            order=1,
            slug="done-spec",
            status="executed",
            scope_paths="docs/done.spec.md",
        )
        run_path = _write_plan(
            self.repo,
            id6="run003",
            order=2,
            slug="run-code",
            status="approved",
            scope_paths="src/only_code.py",
        )

        for interactive in (True, False):
            state = {
                "schema_version": 1,
                "run_id": f"run-done-only-{interactive}",
                "repo": str(self.repo),
                "queue": [
                    {
                        "position": 1,
                        "id6": "don003",
                        "setid": "mixset",
                        "configured_file": str(done_path.relative_to(self.repo)),
                        "status": "executed",
                        "initial_status": "executed",
                        "action": "skip",
                        "attempts": [],
                    },
                    {
                        "position": 2,
                        "id6": "run003",
                        "setid": "mixset",
                        "configured_file": str(run_path.relative_to(self.repo)),
                        "status": "queued",
                        "initial_status": "approved",
                        "action": "execute",
                        "attempts": [],
                    },
                ],
                "options": {},
            }
            run_dir = _make_run_dir(self.repo, state["run_id"], state)

            def _fail_prompt(_q: str) -> str:
                raise AssertionError(
                    "Interactive prompt must not fire for pre-executed-only spec edits"
                )

            decision = runner_shared.enforce_spec_edit_ack_gate(
                run_dir,
                state,
                repo=self.repo,
                interactive=interactive,
                write_report_fn=self._dummy_write_report,
                prompt=_fail_prompt,
            )
            self.assertTrue(decision.proceed)
            self.assertEqual(decision.impacts, ())
            self.assertEqual(len(state["queue"]), 2)
            events = [
                e
                for e in _read_events(run_dir)
                if e.get("event") == "spec-edit-ack-gate"
            ]
            self.assertEqual(len(events), 1)
            self.assertTrue(events[0]["proceed"])
            self.assertEqual(events[0]["declared"], [])

    def test_gate_mixed_queue_prompts_and_refuses_only_runnable_plans(self) -> None:
        done_path = _write_plan(
            self.repo,
            id6="don004",
            order=1,
            slug="done-spec-mixed",
            status="executed",
            scope_paths="docs/done.spec.md",
        )
        run_path = _write_plan(
            self.repo,
            id6="run004",
            order=2,
            slug="run-spec-mixed",
            status="approved",
            scope_paths="docs/runnable.spec.md",
        )

        def _make_mixed_state(run_id: str) -> tuple[Path, dict[str, Any]]:
            state = {
                "schema_version": 1,
                "run_id": run_id,
                "repo": str(self.repo),
                "queue": [
                    {
                        "position": 1,
                        "id6": "don004",
                        "setid": "mixset",
                        "configured_file": str(done_path.relative_to(self.repo)),
                        "status": "executed",
                        "initial_status": "executed",
                        "action": "skip",
                        "attempts": [],
                    },
                    {
                        "position": 2,
                        "id6": "run004",
                        "setid": "mixset",
                        "configured_file": str(run_path.relative_to(self.repo)),
                        "status": "queued",
                        "initial_status": "approved",
                        "action": "execute",
                        "attempts": [],
                    },
                ],
                "options": {},
            }
            return _make_run_dir(self.repo, run_id, state), state

        # Interactive TTY prompt
        run_dir_i, state_i = _make_mixed_state("run-mixed-tty")
        prompts: list[str] = []
        with contextlib.redirect_stderr(io.StringIO()):
            dec_i = runner_shared.enforce_spec_edit_ack_gate(
                run_dir_i,
                state_i,
                repo=self.repo,
                interactive=True,
                write_report_fn=self._dummy_write_report,
                prompt=lambda q: (prompts.append(q), "y")[1],
            )
        self.assertTrue(dec_i.proceed)
        self.assertEqual([imp["id6"] for imp in dec_i.impacts], ["run004"])
        self.assertEqual(len(prompts), 1)
        self.assertIn("run004", prompts[0])
        self.assertIn("docs/runnable.spec.md", prompts[0])
        self.assertNotIn("don004", prompts[0])
        self.assertNotIn("docs/done.spec.md", prompts[0])
        ev_i = [
            e for e in _read_events(run_dir_i) if e.get("event") == "spec-edit-ack-gate"
        ][0]
        self.assertEqual([d["id6"] for d in ev_i["declared"]], ["run004"])

        # Unattended refusal
        run_dir_u, state_u = _make_mixed_state("run-mixed-unattended")
        dec_u = runner_shared.enforce_spec_edit_ack_gate(
            run_dir_u,
            state_u,
            repo=self.repo,
            interactive=False,
            write_report_fn=self._dummy_write_report,
        )
        self.assertFalse(dec_u.proceed)
        self.assertEqual([imp["id6"] for imp in dec_u.impacts], ["run004"])
        self.assertIn("run004", dec_u.message)
        self.assertNotIn("don004", dec_u.message)
        self.assertIsNone(render_stream.refusal_of_item(state_u["queue"][0]))
        self.assertIsNotNone(render_stream.refusal_of_item(state_u["queue"][1]))
        ev_u = [
            e for e in _read_events(run_dir_u) if e.get("event") == "spec-edit-ack-gate"
        ][0]
        self.assertEqual([d["id6"] for d in ev_u["declared"]], ["run004"])

    def test_gate_ignores_missing_pre_executed_plan_but_refuses_missing_runnable_plan(
        self,
    ) -> None:
        run_path = _write_plan(
            self.repo,
            id6="run005",
            order=2,
            slug="run-ok",
            status="approved",
            scope_paths="src/ok.py",
        )
        # Pre-executed item points to a missing/archived path -> must NOT refuse
        state_ok = {
            "schema_version": 1,
            "run_id": "run-missing-preexec",
            "repo": str(self.repo),
            "queue": [
                {
                    "position": 1,
                    "id6": "don005",
                    "setid": "mixset",
                    "configured_file": ".aw/records/plans/executed/does-not-exist-don005.ipd.md",
                    "status": "executed",
                    "initial_status": "executed",
                    "action": "skip",
                    "attempts": [],
                },
                {
                    "position": 2,
                    "id6": "run005",
                    "setid": "mixset",
                    "configured_file": str(run_path.relative_to(self.repo)),
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "attempts": [],
                },
            ],
            "options": {},
        }
        run_dir_ok = _make_run_dir(self.repo, state_ok["run_id"], state_ok)
        dec_ok = runner_shared.enforce_spec_edit_ack_gate(
            run_dir_ok,
            state_ok,
            repo=self.repo,
            interactive=False,
            write_report_fn=self._dummy_write_report,
        )
        self.assertTrue(dec_ok.proceed)

        # Missing runnable plan -> MUST still fail closed
        run_path.unlink()
        state_bad = {
            "schema_version": 1,
            "run_id": "run-missing-runnable",
            "repo": str(self.repo),
            "queue": [
                {
                    "position": 1,
                    "id6": "don005",
                    "setid": "mixset",
                    "configured_file": ".aw/records/plans/executed/does-not-exist-don005.ipd.md",
                    "status": "executed",
                    "initial_status": "executed",
                    "action": "skip",
                    "attempts": [],
                },
                {
                    "position": 2,
                    "id6": "run005",
                    "setid": "mixset",
                    "configured_file": str(run_path.relative_to(self.repo)),
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "attempts": [],
                },
            ],
            "options": {},
        }
        run_dir_bad = _make_run_dir(self.repo, state_bad["run_id"], state_bad)
        dec_bad = runner_shared.enforce_spec_edit_ack_gate(
            run_dir_bad,
            state_bad,
            repo=self.repo,
            interactive=False,
            write_report_fn=self._dummy_write_report,
        )
        self.assertFalse(dec_bad.proceed)
        self.assertIn("run005", dec_bad.message)
        self.assertNotIn("don005", dec_bad.message)


class RunOrderAnnouncementFilterTests(unittest.TestCase):
    """E-02 & E-03: format_run_order_announcement and announce_run_order filtering."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _make_repo(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_run_order_omitted_ids_none_or_empty_preserves_prior_output(self) -> None:
        rationale = {
            "requested": ["aaa111", "bbb222"],
            "executed": ["bbb222", "aaa111"],
            "reordered": True,
            "causes": {
                "bbb222": "dependency depth 0",
                "aaa111": "depends on bbb222",
            },
            "request_kind": "typed",
            "selectors": ["aaa111", "bbb222"],
        }
        baseline = render_stream.format_run_order_announcement(
            rationale, pal=render_stream.Palette(False)
        )
        with_none = render_stream.format_run_order_announcement(
            rationale, pal=render_stream.Palette(False), omitted_ids=None
        )
        with_empty = render_stream.format_run_order_announcement(
            rationale, pal=render_stream.Palette(False), omitted_ids=[]
        )
        self.assertEqual(baseline, with_none)
        self.assertEqual(baseline, with_empty)
        self.assertEqual(baseline[0], "Run order (2 item(s)): 01 bbb222  02 aaa111")
        self.assertTrue(
            any("WARNING: the execution order DIFFERS" in line for line in baseline)
        )

    def test_run_order_pre_executed_only_reorder_suppresses_warning(self) -> None:
        rationale = {
            "requested": ["don001", "don002", "run001", "run002"],
            "executed": ["don002", "don001", "run001", "run002"],
            "reordered": True,
            "causes": {
                "don002": "dependency depth 0",
                "don001": "depends on don002",
            },
            "request_kind": "expanded",
            "selectors": ["mixset"],
        }
        lines = render_stream.format_run_order_announcement(
            rationale,
            pal=render_stream.Palette(False),
            omitted_ids={"don001", "don002"},
        )
        text = "\n".join(lines)
        self.assertEqual(lines[0], "Run order (2 item(s)): 01 run001  02 run002")
        self.assertEqual(lines[1], "  Omitted 2 already-executed item(s) from display.")
        self.assertNotIn("WARNING: the execution order DIFFERS", text)
        self.assertNotIn("don001", text)
        self.assertNotIn("don002", text)
        self.assertIn("Matches the requested order; nothing was reordered.", text)

    def test_run_order_mixed_runnable_reorder_shows_only_visible_changed_causes(
        self,
    ) -> None:
        # run003 stays at visible index 2; run001 & run002 swap visible indices 0 and 1;
        # ext004 is absent from visible_requested (tests visible_req_idx.get(id6) != idx).
        rationale = {
            "requested": ["don001", "run001", "run002", "run003"],
            "executed": ["don001", "run002", "run001", "run003", "ext004"],
            "reordered": True,
            "causes": {
                "don001": "omitted cause",
                "run002": "dependency depth 0",
                "run001": "depends on run002",
                "run003": "unchanged visible index cause",
                "ext004": "added via dependency closure",
            },
            "request_kind": "expanded",
            "selectors": ["mixset"],
        }
        lines = render_stream.format_run_order_announcement(
            rationale,
            pal=render_stream.Palette(False),
            omitted_ids={"don001"},
        )
        text = "\n".join(lines)
        self.assertEqual(
            lines[0],
            "Run order (4 item(s)): 01 run002  02 run001  03 run003  04 ext004",
        )
        self.assertEqual(lines[1], "  Omitted 1 already-executed item(s) from display.")
        self.assertIn("WARNING: the execution order DIFFERS", text)
        self.assertIn("requested order:  01 run001  02 run002  03 run003", text)
        self.assertIn(
            "execution order: 01 run002  02 run001  03 run003  04 ext004", text
        )
        self.assertIn("  - run002: dependency depth 0", text)
        self.assertIn("  - run001: depends on run002", text)
        self.assertIn("  - ext004: added via dependency closure", text)
        self.assertNotIn("don001", text)
        self.assertNotIn("unchanged visible index cause", text)

    def test_run_order_all_omitted_renders_none_and_omitted_count(self) -> None:
        rationale = {
            "requested": ["don001", "don002"],
            "executed": ["don002", "don001"],
            "reordered": True,
            "causes": {"don002": "depth 0", "don001": "depends on don002"},
            "request_kind": "expanded",
            "selectors": ["mixset"],
        }
        lines = render_stream.format_run_order_announcement(
            rationale,
            pal=render_stream.Palette(False),
            omitted_ids={"don001", "don002"},
        )
        text = "\n".join(lines)
        self.assertEqual(lines[0], "Run order (0 item(s)): (none)")
        self.assertEqual(lines[1], "  Omitted 2 already-executed item(s) from display.")
        self.assertNotIn("WARNING: the execution order DIFFERS", text)
        self.assertNotIn("don001", text)
        self.assertNotIn("don002", text)

    def test_run_order_empty_executed_falls_back_to_requested_for_omitted_count(
        self,
    ) -> None:
        rationale = {
            "requested": ["don001", "don002"],
            "executed": [],
            "reordered": False,
            "causes": {},
            "request_kind": "expanded",
            "selectors": ["mixset"],
        }
        lines = render_stream.format_run_order_announcement(
            rationale,
            pal=render_stream.Palette(False),
            omitted_ids={"don001", "don002"},
        )
        self.assertEqual(lines[0], "Run order (0 item(s)): (none)")
        self.assertEqual(lines[1], "  Omitted 2 already-executed item(s) from display.")

    def test_announce_run_order_filters_stdout_but_preserves_durable_rationale_and_spec_changes(
        self,
    ) -> None:
        done_path = _write_plan(
            self.repo,
            id6="don010",
            order=1,
            slug="done-ann",
            status="executed",
            scope_paths="docs/old.spec.md",
        )
        run_path = _write_plan(
            self.repo,
            id6="run010",
            order=2,
            slug="run-ann",
            status="approved",
            scope_paths="docs/live.spec.md",
        )
        full_rationale = {
            "requested": ["don010", "run010"],
            "executed": ["run010", "don010"],
            "reordered": True,
            "causes": {"don010": "pre-exec cause", "run010": "runnable cause"},
            "request_kind": "expanded",
            "selectors": ["mixset"],
        }
        state = {
            "schema_version": 1,
            "run_id": "run-announce-mixed",
            "repo": str(self.repo),
            "selectors": ["mixset"],
            "run_order": dict(full_rationale),
            "queue": [
                {
                    "position": 1,
                    "id6": "don010",
                    "setid": "mixset",
                    "configured_file": str(done_path.relative_to(self.repo)),
                    "status": "executed",
                    "initial_status": "executed",
                    "action": "skip",
                    "attempts": [],
                },
                {
                    "position": 2,
                    "id6": "run010",
                    "setid": "mixset",
                    "configured_file": str(run_path.relative_to(self.repo)),
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "attempts": [],
                },
            ],
            "options": {},
        }
        run_dir = _make_run_dir(self.repo, state["run_id"], state)
        buf = io.StringIO()
        returned = runner_shared.announce_run_order(run_dir, state, stream=buf)
        output = buf.getvalue()

        # Terminal output omits pre-executed item across all startup blocks
        self.assertIn("Run order (1 item(s)): 01 run010", output)
        self.assertIn("Omitted 1 already-executed item(s) from display.", output)
        self.assertNotIn("WARNING: the execution order DIFFERS", output)
        self.assertIn("SPEC CHANGES: 1 queued plan(s) declare edits to 1", output)
        self.assertIn("docs/live.spec.md", output)
        self.assertNotIn("docs/old.spec.md", output)
        self.assertNotIn("don010", output)
        self.assertIn("Omitted 1 already-executed item(s).", output)

        # Durable rationale and return value stay complete and unfiltered
        self.assertEqual(returned["requested"], ["don010", "run010"])
        self.assertEqual(returned["executed"], ["run010", "don010"])
        self.assertTrue(returned["reordered"])
        self.assertEqual(state["run_order"]["requested"], ["don010", "run010"])
        events = [e for e in _read_events(run_dir) if e.get("event") == "run-order"]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["requested"], ["don010", "run010"])
        self.assertEqual(events[0]["executed"], ["run010", "don010"])
        self.assertTrue(events[0]["reordered"])
        self.assertEqual(events[0]["causes"], full_rationale["causes"])

    def test_announce_run_order_omits_spec_changes_block_when_only_pre_executed_declares_spec(
        self,
    ) -> None:
        done_path = _write_plan(
            self.repo,
            id6="don011",
            order=1,
            slug="done-spec-only",
            status="executed",
            scope_paths="docs/old.spec.md",
        )
        run_path = _write_plan(
            self.repo,
            id6="run011",
            order=2,
            slug="run-code-only",
            status="approved",
            scope_paths="src/only_code.py",
        )
        state = {
            "schema_version": 1,
            "run_id": "run-announce-no-spec",
            "repo": str(self.repo),
            "selectors": ["mixset"],
            "queue": [
                {
                    "position": 1,
                    "id6": "don011",
                    "setid": "mixset",
                    "configured_file": str(done_path.relative_to(self.repo)),
                    "status": "executed",
                    "initial_status": "executed",
                    "action": "skip",
                    "attempts": [],
                },
                {
                    "position": 2,
                    "id6": "run011",
                    "setid": "mixset",
                    "configured_file": str(run_path.relative_to(self.repo)),
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "attempts": [],
                },
            ],
            "options": {},
        }
        run_dir = _make_run_dir(self.repo, state["run_id"], state)
        buf = io.StringIO()
        runner_shared.announce_run_order(run_dir, state, stream=buf)
        output = buf.getvalue()
        self.assertNotIn("SPEC CHANGES:", output)
        self.assertNotIn("docs/old.spec.md", output)
        self.assertNotIn("don011", output)


class StartupTableAndStatusTests(unittest.TestCase):
    """E-03: format_slated_artifacts_table and host print_status omission behavior."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _make_repo(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_format_slated_artifacts_table_default_omission_and_include_skipped(
        self,
    ) -> None:
        done_path = _write_plan(
            self.repo, id6="don020", order=1, slug="done-tbl", status="executed"
        )
        run_path = _write_plan(
            self.repo, id6="run020", order=2, slug="run-tbl", status="approved"
        )
        rev_path = _write_plan(
            self.repo, id6="rev020", order=3, slug="rev-tbl", status="reviewed"
        )
        queue = [
            {
                "position": 1,
                "id6": "don020",
                "setid": "mixset",
                "configured_file": str(done_path.relative_to(self.repo)),
                "status": "executed",
                "initial_status": "executed",
                "action": "skip",
                "attempts": [],
            },
            {
                "position": 2,
                "id6": "run020",
                "setid": "mixset",
                "configured_file": str(run_path.relative_to(self.repo)),
                "status": "queued",
                "initial_status": "approved",
                "action": "execute",
                "attempts": [],
            },
            {
                "position": 3,
                "id6": "rev020",
                "setid": "mixset",
                "configured_file": str(rev_path.relative_to(self.repo)),
                "status": "reviewed",
                "initial_status": "reviewed",
                "action": "execute",
                "attempts": [],
            },
        ]

        # Default omits pre-executed skip item, keeps runnable and reviewed items
        rendered = runner_shared.format_slated_artifacts_table(self.repo, queue)
        self.assertIn("run020", rendered)
        self.assertIn("rev020", rendered)
        self.assertNotIn("don020", rendered)
        self.assertIn("Omitted 1 already-executed item(s).\n", rendered)

        # include_skipped=True retains all rows and emits no omitted summary line
        full = runner_shared.format_slated_artifacts_table(
            self.repo, queue, include_skipped=True
        )
        self.assertIn("don020", full)
        self.assertIn("run020", full)
        self.assertIn("rev020", full)
        self.assertNotIn("Omitted ", full)

        # All-pre-executed queue renders the concise empty-runnable summary line
        all_done = runner_shared.format_slated_artifacts_table(self.repo, [queue[0]])
        self.assertEqual(
            all_done,
            "Omitted 1 already-executed item(s); no runnable items in queue.\n",
        )

    def test_format_slated_artifacts_table_never_hides_item_with_recorded_refusal(
        self,
    ) -> None:
        done_path = _write_plan(
            self.repo, id6="don021", order=1, slug="done-refused", status="executed"
        )
        refused_item: dict[str, Any] = {
            "position": 1,
            "id6": "don021",
            "setid": "mixset",
            "configured_file": str(done_path.relative_to(self.repo)),
            "status": "executed",
            "initial_status": "executed",
            "action": "skip",
            "attempts": [],
        }
        runner_shared.record_refusal(
            refused_item,
            code="test-refusal",
            reason="recorded refusal must remain visible",
            remedy="inspect item",
        )
        rendered = runner_shared.format_slated_artifacts_table(
            self.repo, [refused_item]
        )
        self.assertIn("don021", rendered)
        self.assertNotIn("Omitted ", rendered)

    def test_print_status_host_wrappers_omit_pre_executed_and_include_skipped_retains(
        self,
    ) -> None:
        state = {
            "schema_version": 1,
            "run_id": "run-status-mix",
            "repo": str(self.repo),
            "queue": [
                {
                    "position": 1,
                    "id6": "don030",
                    "setid": "mixset",
                    "status": "executed",
                    "initial_status": "executed",
                    "action": "skip",
                    "attempts": [],
                },
                {
                    "position": 2,
                    "id6": "run030",
                    "setid": "mixset",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "attempts": [],
                },
            ],
            "options": {},
        }
        run_dir = _make_run_dir(self.repo, state["run_id"], state)

        for host_mod, label in (
            (agy_runipd, "antigravity"),
            (oc_runipd, "opencode"),
        ):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                host_mod.print_status(run_dir)
            out = buf.getvalue()
            self.assertIn("run030", out)
            self.assertNotIn("don030", out)
            self.assertIn("1 already executed skipped", out)

            buf_all = io.StringIO()
            with contextlib.redirect_stdout(buf_all):
                runner_shared.print_status(
                    run_dir, driver_label=label, include_skipped=True
                )
            out_all = buf_all.getvalue()
            self.assertIn("don030", out_all)
            self.assertIn("run030", out_all)
            self.assertNotIn("already executed skipped", out_all)


class EndToEndInitializeRunTests(unittest.TestCase):
    """E-04: End-to-end initialize_run across both agy and oc hosts with --prepare-only."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _make_repo(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_initialize_run_prepare_only_both_hosts_filter_stdout_keep_durable_logs(
        self,
    ) -> None:
        # Two already-executed plans (one declaring a .spec.md edit!) and two runnable plans
        # (one declaring a .spec.md edit acknowledged via --ack-spec-edits).
        _write_plan(
            self.repo,
            id6="don101",
            setid="e2eset",
            order=1,
            slug="done-one",
            status="executed",
            scope_paths="docs/already-done.spec.md",
        )
        _write_plan(
            self.repo,
            id6="don102",
            setid="e2eset",
            order=2,
            slug="done-two",
            status="executed",
            scope_paths="src/done_two.py",
        )
        _write_plan(
            self.repo,
            id6="run101",
            setid="e2eset",
            order=3,
            slug="run-one",
            status="approved",
            scope_paths="docs/live-change.spec.md",
        )
        _write_plan(
            self.repo,
            id6="run102",
            setid="e2eset",
            order=4,
            slug="run-two",
            status="approved",
            scope_paths="src/live_two.py",
        )

        for host_name, host_mod in (("agy", agy_runipd), ("oc", oc_runipd)):
            parser = host_mod.build_parser()
            args = parser.parse_args(
                [
                    "start",
                    "e2eset",
                    "--repo",
                    str(self.repo),
                    "--prepare-only",
                    "--unattended",
                    "--ack-spec-edits",
                    "reviewed runnable spec edit",
                    "--run-id",
                    f"run-e2e-{host_name}",
                ]
            )
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with (
                contextlib.redirect_stdout(stdout_buf),
                contextlib.redirect_stderr(stderr_buf),
            ):
                run_dir = host_mod.initialize_run(args)
                host_mod.print_status(run_dir)

            stdout_text = stdout_buf.getvalue()
            stderr_text = stderr_buf.getvalue()

            # Terminal startup output excludes pre-executed items across all surfaces
            self.assertIn("Run order (2 item(s)): 01 run101  02 run102", stdout_text)
            self.assertIn(
                "Omitted 2 already-executed item(s) from display.", stdout_text
            )
            self.assertIn(
                "SPEC CHANGES: 1 queued plan(s) declare edits to 1", stdout_text
            )
            self.assertIn("docs/live-change.spec.md", stdout_text)
            self.assertNotIn("docs/already-done.spec.md", stdout_text)
            self.assertNotIn("don101", stdout_text)
            self.assertNotIn("don102", stdout_text)
            self.assertIn("Omitted 2 already-executed item(s).", stdout_text)
            self.assertIn("2 already executed skipped", stdout_text)
            # Spec-edit override message on stderr mentions only runnable plan
            override_lines = [
                line
                for line in stderr_text.splitlines()
                if "spec-edit acknowledgement override:" in line
            ]
            self.assertEqual(len(override_lines), 1)
            self.assertIn("run101", override_lines[0])
            self.assertNotIn("don101", override_lines[0])

            # Durable state.json and events.jsonl retain the complete 4-item queue & rationale
            state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            queue_ids = [item["id6"] for item in state["queue"]]
            self.assertEqual(set(queue_ids), {"don101", "don102", "run101", "run102"})
            self.assertEqual(
                set(state["run_order"]["executed"]),
                {"don101", "don102", "run101", "run102"},
            )
            events = _read_events(run_dir)
            run_order_events = [e for e in events if e.get("event") == "run-order"]
            self.assertEqual(len(run_order_events), 1)
            self.assertEqual(
                set(run_order_events[0]["executed"]),
                {"don101", "don102", "run101", "run102"},
            )
            ack_events = [e for e in events if e.get("event") == "spec-edit-ack-gate"]
            self.assertEqual(len(ack_events), 1)
            self.assertEqual([d["id6"] for d in ack_events[0]["declared"]], ["run101"])

    def test_initialize_run_prepare_only_both_hosts_unattended_succeeds_when_only_pre_executed_declares_spec(
        self,
    ) -> None:
        _write_plan(
            self.repo,
            id6="don201",
            setid="e2enospec",
            order=1,
            slug="done-spec",
            status="executed",
            scope_paths="docs/done-only.spec.md",
        )
        _write_plan(
            self.repo,
            id6="run201",
            setid="e2enospec",
            order=2,
            slug="run-code",
            status="approved",
            scope_paths="src/code_only.py",
        )

        for host_name, host_mod in (("agy", agy_runipd), ("oc", oc_runipd)):
            parser = host_mod.build_parser()
            args = parser.parse_args(
                [
                    "start",
                    "e2enospec",
                    "--repo",
                    str(self.repo),
                    "--prepare-only",
                    "--unattended",
                    "--run-id",
                    f"run-e2e-nospec-{host_name}",
                ]
            )
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with (
                contextlib.redirect_stdout(stdout_buf),
                contextlib.redirect_stderr(stderr_buf),
            ):
                run_dir = host_mod.initialize_run(args)
                host_mod.print_status(run_dir)

            stdout_text = stdout_buf.getvalue()
            self.assertIn("Run order (1 item(s)): 01 run201", stdout_text)
            self.assertIn(
                "Omitted 1 already-executed item(s) from display.", stdout_text
            )
            self.assertNotIn("SPEC CHANGES:", stdout_text)
            self.assertNotIn("don201", stdout_text)
            self.assertNotIn("docs/done-only.spec.md", stdout_text)
            self.assertIn("1 already executed skipped", stdout_text)

            state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(
                {item["id6"] for item in state["queue"]}, {"don201", "run201"}
            )
            events = _read_events(run_dir)
            ack_events = [e for e in events if e.get("event") == "spec-edit-ack-gate"]
            self.assertEqual(len(ack_events), 1)
            self.assertTrue(ack_events[0]["proceed"])
            self.assertEqual(ack_events[0]["declared"], [])


if __name__ == "__main__":
    unittest.main()
