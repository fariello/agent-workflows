"""Behavioral tests for spec 50wuq-buw14 prompt purity, escape hatch, and R4.6 ordering.

Covers specification `50wuq-buw14` acceptance criteria:
  - A1 (R1.1, R1.2): isolated execute and recovery prompts emit zero absolute paths outside the
    lane root and zero exception-authorizing clauses across both `oc` and `agy` drivers, with
    negative controls for injected out-of-lane paths and reworded exception clauses.
  - A17 (R1.4, R3.1): isolated prompts state the plain-language working-directory workspace rule,
    publish the exact `AW_MISSING_INPUT` escape-hatch token form, and project lane-relative
    submission paths without external-directory or driver-report labels; non-isolated prompts omit
    the isolation section.
  - A20 (R4.6): OpenCode's isolated permission policy denies `external_directory` and `question`;
    contrasts a pre-R1.1 prompt with out-of-lane paths (which fails purity and triggers refusal and
    lane pause under active `external_directory` denial) against shipped isolated prompts from both
    drivers (which keep every target inside the lane and trigger no denial).
"""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import Any

from agent_workflows import lane_containment
from agent_workflows.runners import agy as agy_runner
from agent_workflows.runners import oc as oc_runner

_EXCEPTION_CLAUSE_PATTERNS = (
    re.compile(
        r"\b(?:only\s+exceptions?|exception\s+applies|as\s+an\s+exception|exempt(?:ed|ion)?|"
        r"carve[- ]?out|permitted\s+outside|allowed\s+outside|authorized\s+outside)\b"
        r"[^.\n]*\b(?:outside|external|driver[- ]owned|control\s+path|main\s+checkout|paths?\s+above)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:outside\s+the\s+lane|external\s+control|driver[- ]owned\s+control\s+paths?|"
        r"paths?\s+outside\s+the\s+lane|paths?\s+above)\b"
        r"[^.\n]*\b(?:only\s+exceptions?|exception|exempt|permitted|allowed|authorized|"
        r"write\s+them\s+exactly\s+as\s+given)\b",
        re.IGNORECASE,
    ),
)


def _find_exception_clauses(text: str) -> list[str]:
    """Return any sentences or clauses authorizing out-of-lane path exceptions."""
    matches: list[str] = []
    for pattern in _EXCEPTION_CLAUSE_PATTERNS:
        for hit in pattern.finditer(text):
            snippet = hit.group(0).strip()
            if snippet not in matches:
                matches.append(snippet)
    return matches


def _check_prompt_signal_purity(text: str, lane_root: Path) -> list[str]:
    """Composite A1 purity check: out-of-lane absolute paths plus exception-authorizing clauses."""
    violations: list[str] = []
    for bad_path in lane_containment.absolute_paths_outside_lane(text, lane_root):
        violations.append(f"out-of-lane absolute path: {bad_path}")
    for clause in _find_exception_clauses(text):
        violations.append(f"exception-authorizing clause: {clause}")
    return violations


def _build_fixture(
    tmp_root: Path, *, recovery: bool = False
) -> tuple[Path, Path, Path, Path, dict[str, Any], dict[str, Any]]:
    """Build synthetic main checkout, lane worktree, run dir, plan path, state, and item."""
    main_repo = tmp_root / "main-checkout"
    lane = main_repo / ".aw" / "worktrees" / "abc123"
    prior_lane = main_repo / ".aw" / "worktrees" / "abc123-prior"
    run_id = "run-20261207T120000Z-111111"
    run_dir = main_repo / ".aw" / "runs" / run_id
    plan_rel = Path(".aw/records/plans/pending/20261207-demo-01-abc123-sample.ipd.md")
    lane_plan = lane / plan_rel

    lane_plan.parent.mkdir(parents=True, exist_ok=True)
    lane_plan.write_text(
        "---\nid: abc123\nstatus: approved\n---\n# Demo\n", encoding="utf-8"
    )
    prior_lane.mkdir(parents=True, exist_ok=True)
    run_dir.mkdir(parents=True, exist_ok=True)

    state: dict[str, Any] = {
        "run_id": run_id,
        "repo": str(main_repo),
        "options": {"self_finalize": True},
    }
    item: dict[str, Any] = {
        "position": 1,
        "id6": "abc123",
        "setid": "demo",
        "action": "execute",
        "configured_file": plan_rel.as_posix(),
        "attempts": [],
    }
    if recovery:
        item["preserved_branch"] = "aw/lane/abc123"
        item["preserved_worktree"] = str(prior_lane)
        item["preserved_lane_id"] = "abc123"
        item["preserved_base"] = "HEAD"
        item["attempts"] = [
            {
                "number": 1,
                "disposition": "interrupted",
                "exit_code": 143,
                "prompt": str(run_dir / "prompts" / "01-abc123-attempt-1.md"),
                "log": str(run_dir / "logs" / "01-abc123-attempt-1.log"),
                "worktree": str(prior_lane),
                "worktree_branch": "aw/lane/abc123",
                "worktree_lane_id": "abc123",
                "worktree_base": "HEAD",
            }
        ]
    return main_repo, lane, run_dir, lane_plan, state, item


class _DriverPromptPurityMixin:
    """Shared A1 and A17 behavioral assertions parameterized per host driver."""

    driver_name: str
    driver_module: Any

    def test_a1_isolated_execute_prompt_contains_no_out_of_lane_paths_or_exceptions(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, lane, run_dir, lane_plan, state, item = _build_fixture(
                Path(tmp), recovery=False
            )
            prompt = self.driver_module.build_prompt(
                item, state, run_dir, lane_plan, recovery=False, lane_root=lane
            )
            self.assertEqual(
                lane_containment.absolute_paths_outside_lane(prompt, lane),
                [],
                f"{self.driver_name} isolated execute prompt leaked out-of-lane paths",
            )
            self.assertEqual(
                _find_exception_clauses(prompt),
                [],
                f"{self.driver_name} isolated execute prompt emitted an exception clause",
            )
            self.assertEqual(_check_prompt_signal_purity(prompt, lane), [])

    def test_a1_isolated_recovery_prompt_scrubs_prior_attempt_and_worktree_paths(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, lane, run_dir, lane_plan, state, item = _build_fixture(
                Path(tmp), recovery=True
            )
            prior = item["attempts"][0]
            prompt = self.driver_module.build_prompt(
                item, state, run_dir, lane_plan, recovery=True, lane_root=lane
            )
            self.assertIn("## You are continuing an INTERRUPTED attempt", prompt)
            self.assertIn("aw/lane/abc123", prompt)
            self.assertNotIn(prior["prompt"], prompt)
            self.assertNotIn(prior["log"], prompt)
            self.assertNotIn(prior["worktree"], prompt)
            self.assertEqual(
                lane_containment.absolute_paths_outside_lane(prompt, lane),
                [],
                f"{self.driver_name} isolated recovery prompt leaked out-of-lane paths",
            )
            self.assertEqual(_check_prompt_signal_purity(prompt, lane), [])

    def test_a1_negative_controls_catch_injected_path_and_reworded_exception_clause(
        self,
    ) -> None:
        """Non-tabular negative control verifying the A1 checks fail when purity is sabotaged."""
        with tempfile.TemporaryDirectory() as tmp:
            main_repo, lane, run_dir, lane_plan, state, item = _build_fixture(
                Path(tmp), recovery=False
            )
            prompt = self.driver_module.build_prompt(
                item, state, run_dir, lane_plan, recovery=False, lane_root=lane
            )

            # Control (a): injecting an out-of-lane absolute path must be reported.
            injected_path = str(main_repo / "DECISIONS.md")
            mutated_path_prompt = f"{prompt}\nRead {injected_path} before finishing.\n"
            detected = lane_containment.absolute_paths_outside_lane(
                mutated_path_prompt, lane
            )
            self.assertIn(injected_path, detected)
            self.assertTrue(_check_prompt_signal_purity(mutated_path_prompt, lane))

            # Control (b): a reworded exception clause paired with the out-of-lane paths it
            # excepts must fail the composite purity check.
            excepted_outcome = str(run_dir / "outcomes" / "01-abc123.json")
            reworded_clause = (
                "Driver-owned control paths outside the lane are permitted as an exception: "
                f"write your outcome to {excepted_outcome} exactly as given."
            )
            mutated_clause_prompt = f"{prompt}\n{reworded_clause}\n"
            violations = _check_prompt_signal_purity(mutated_clause_prompt, lane)
            self.assertTrue(
                any(excepted_outcome in v for v in violations),
                f"Expected out-of-lane path violation in {violations}",
            )
            self.assertTrue(
                any(v.startswith("exception-authorizing clause:") for v in violations),
                f"Expected exception-clause violation in {violations}",
            )

    def test_a17_isolated_prompt_states_workspace_rule_escape_hatch_and_relative_paths(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            main_repo, lane, run_dir, lane_plan, state, item = _build_fixture(
                Path(tmp), recovery=False
            )
            prompt = self.driver_module.build_prompt(
                item, state, run_dir, lane_plan, recovery=False, lane_root=lane
            )
            for required_phrase in (
                "COMPLETE authorized workspace",
                "it is your working directory",
                "ISOLATED GIT WORKTREE",
                "do NOT climb out with a relative path",
                "AW_MISSING_INPUT:<repo-relative-path>:<why it is required>",
            ):
                self.assertIn(required_phrase, prompt)

            projected = lane_containment.project_worker_paths(
                item=item,
                run_id=state["run_id"],
                run_dir=run_dir,
                plan_path=lane_plan,
                lane_root=lane,
                repo=main_repo,
            )
            for rel_path in (
                projected.prompt_run_dir,
                projected.prompt_decisions,
                projected.prompt_outcome,
            ):
                self.assertFalse(Path(rel_path).is_absolute(), rel_path)
                self.assertIn(rel_path, prompt)

            self.assertNotIn("External run directory", prompt)
            self.assertNotIn("Driver report:", prompt)

    def test_a17_non_isolated_prompt_omits_work_here_section(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, _, run_dir, lane_plan, state, item = _build_fixture(
                Path(tmp), recovery=False
            )
            prompt = self.driver_module.build_prompt(
                item, state, run_dir, lane_plan, recovery=False, lane_root=None
            )
            self.assertNotIn("## Work here", prompt)


class OcLanePromptPurityTests(_DriverPromptPurityMixin, unittest.TestCase):
    """A1 and A17 behavioral prompt purity tests for agent_workflows.runners.oc."""

    driver_name = "oc"
    driver_module = oc_runner


class AgyLanePromptPurityTests(_DriverPromptPurityMixin, unittest.TestCase):
    """A1 and A17 behavioral prompt purity tests for agent_workflows.runners.agy."""

    driver_name = "agy"
    driver_module = agy_runner


class OrderingUnderHostDenialTests(unittest.TestCase):
    """A20 (R4.6) behavioral verification of prompt purity ordering under active host denial."""

    def test_a20_isolated_opencode_policy_denies_external_directory_and_question(
        self,
    ) -> None:
        req = lane_containment.build_permission_policy_env(None)
        parsed = json.loads(req.env_value)
        self.assertEqual(parsed["permission"]["external_directory"], "deny")
        self.assertEqual(parsed["permission"]["question"], "deny")
        self.assertEqual(req.source, "runner")

    def test_a20_pre_r1_out_of_lane_prompt_triggers_denial_while_shipped_prompts_do_not(
        self,
    ) -> None:
        """Non-tabular contrast test: pre-R1.1 out-of-lane prompt fails under active denial while shipped R1.1 prompts do not."""
        with tempfile.TemporaryDirectory() as tmp:
            main_repo, lane, run_dir, lane_plan, state, item = _build_fixture(
                Path(tmp), recovery=False
            )

            # Active host denial policy for isolated OpenCode turns.
            policy_req = lane_containment.build_permission_policy_env(None)
            policy_doc = json.loads(policy_req.env_value)
            self.assertEqual(policy_doc["permission"]["external_directory"], "deny")
            self.assertEqual(policy_doc["permission"]["question"], "deny")

            # State A: a pre-R1.1 prompt naming absolute driver-owned paths outside the lane.
            driver_decisions = str(run_dir / "decisions-and-questions.md")
            driver_outcome = str(run_dir / "outcomes" / "01-abc123.json")
            driver_report = str(run_dir / "execution-report.md")
            pre_r1_prompt = (
                f"External run directory: {run_dir}\n"
                f"Decisions/questions register: {driver_decisions}\n"
                f"Required JSON outcome: {driver_outcome}\n"
                f"Driver report: {driver_report}\n"
            )
            offenders = lane_containment.absolute_paths_outside_lane(
                pre_r1_prompt, lane
            )
            self.assertEqual(
                offenders,
                [str(run_dir), driver_decisions, driver_outcome, driver_report],
            )
            observer_state_a = lane_containment.MissingInputObserver(checkout=main_repo)
            for out_of_lane_path in offenders:
                decision = observer_state_a.observe_denied_permission(
                    out_of_lane_path, "opencode external_directory denied"
                )
                self.assertEqual(decision.verdict, "refused")
                self.assertEqual(decision.rule, "absolute-path")
                self.assertEqual(decision.source, "denied-permission-event")
            self.assertTrue(observer_state_a.paused)
            self.assertEqual(len(observer_state_a.decisions), len(offenders))

            # State B: shipped isolated prompts from both oc and agy keep every target inside lane.
            lane_resolved = lane.resolve()
            for driver_name, driver_mod in (("oc", oc_runner), ("agy", agy_runner)):
                shipped_prompt = driver_mod.build_prompt(
                    item, state, run_dir, lane_plan, recovery=False, lane_root=lane
                )
                shipped_offenders = lane_containment.absolute_paths_outside_lane(
                    shipped_prompt, lane
                )
                self.assertEqual(
                    shipped_offenders,
                    [],
                    f"{driver_name} shipped isolated prompt leaked paths: {shipped_offenders}",
                )
                projected = lane_containment.project_worker_paths(
                    item=item,
                    run_id=state["run_id"],
                    run_dir=run_dir,
                    plan_path=lane_plan,
                    lane_root=lane,
                    repo=main_repo,
                )
                for target_rel in (
                    projected.prompt_run_dir,
                    projected.prompt_decisions,
                    projected.prompt_outcome,
                    projected.prompt_report,
                    projected.prompt_plan,
                ):
                    target_abs = (lane / target_rel).resolve()
                    self.assertIn(
                        lane_resolved,
                        target_abs.parents,
                        f"{driver_name} target {target_rel!r} resolved outside lane",
                    )
                observer_state_b = lane_containment.MissingInputObserver(
                    checkout=main_repo
                )
                for leaked in shipped_offenders:
                    observer_state_b.observe_denied_permission(
                        leaked, "opencode external_directory denied"
                    )
                self.assertFalse(observer_state_b.paused)
                self.assertEqual(observer_state_b.decisions, [])

    def test_isolated_aw_review_and_validate_prompts_stay_inside_the_lane(self) -> None:
        """Set `awnamespace` (D178): the leading `/aw-<verb>` command is not an absolute path.

        Each isolated review/validate prompt leads with `/aw-plan-review`, `/aw-spec-review`, or
        `/aw-verify-execution`; containment must accept that token while still catching a real
        out-of-lane path appended to the same prompt.
        """
        from agent_workflows import runner_shared

        cases = (
            ("ipd", "review", "/aw-plan-review ", "plan-review"),
            ("spec", "review", "/aw-spec-review ", "spec-review"),
            ("ipd", "validate", "/aw-verify-execution ", None),
        )
        with tempfile.TemporaryDirectory() as tmp:
            main_repo, lane, run_dir, lane_plan, state, item = _build_fixture(
                Path(tmp), recovery=False
            )
            for atype, action, prefix, handler in cases:
                with self.subTest(artifact_type=atype, action=action):
                    case_item = dict(item, action=action, artifact_type=atype)
                    build = (
                        runner_shared.build_review_prompt
                        if action == "review"
                        else runner_shared.build_validate_prompt
                    )
                    prompt = build(
                        case_item, state, run_dir, lane_plan, main_repo, lane_root=lane
                    )
                    self.assertTrue(prompt.startswith(prefix), prompt.splitlines()[0])
                    if handler is not None:
                        self.assertEqual(
                            runner_shared.review_handler_for(case_item), handler
                        )
                    self.assertEqual(
                        lane_containment.absolute_paths_outside_lane(prompt, lane), []
                    )
                    injected = str(run_dir / "outcomes" / "01-abc123.json")
                    self.assertEqual(
                        lane_containment.absolute_paths_outside_lane(
                            prompt + f"\nWrite {injected}\n", lane
                        ),
                        [injected],
                    )

    def test_windows_drive_paths_detected_and_scrubbed_outside_lane(self) -> None:
        """Windows drive paths outside lane_root are detected and scrubbed on all platforms."""
        lane = r"C:\Temp\work~1\tmp1234\main-checkout\.aw\worktrees\abc123"
        in_lane = rf"{lane}\docs\guide.md"
        out_of_lane = r"C:\Temp\work~1\tmp1234\main-checkout\DECISIONS.md"
        prior_lane = r"C:\Temp\work~1\tmp1234\main-checkout\.aw\worktrees\abc123-prior"
        text = (
            f"Work inside {lane} and read {in_lane}.\n"
            f"Do not read {out_of_lane} or `{prior_lane}`.\n"
        )
        detected = lane_containment.absolute_paths_outside_lane(text, lane)
        self.assertEqual(detected, [out_of_lane, prior_lane])

        scrubbed = lane_containment.scrub_out_of_lane_paths(text, lane)
        self.assertIn(lane, scrubbed)
        self.assertIn(in_lane, scrubbed)
        self.assertNotIn(out_of_lane, scrubbed)
        self.assertNotIn(prior_lane, scrubbed)


if __name__ == "__main__":
    unittest.main()
