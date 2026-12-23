"""Tests for authoring coverage guidance (IPD 81qib-foj41 E-05).

Asserts outcomes of generated guidance and templates:
1. Rendered backlog and spec production prompts contain the orchestrator rule items and aw ipd coverage.
2. aw ipd scaffold subprocess output emits the new orchestrator placeholders and keeps child distinct.
3. authoring_placeholders_resolved identifies newly scaffolded orchestrator and partially-resolved orchestrator with one placeholder left as stubs.
4. engine.agents_pointer_prose for both layouts routes to plans/README.md and exec-set/exec-set.md and never contains "The verdict is CACHED", while installed exec-set/exec-set.md contains the "may RETIRE" scope and the quote sentence.
5. aw install into a fresh temp repository installs AGENTS.md with the step (5) precondition in its managed block.

P16 compliant: asserts generated outputs only, never reads production source or docstrings.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from agent_workflows import engine, ipd_authoring, ipd_schema, runner_shared
from tests.support import init_repo, run_installer
from tests.record_builder import RecordBuilder


class ProductionPromptCoverageGuidanceTests(unittest.TestCase):
    def test_rendered_prompts_contain_orchestrator_coverage_rules(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            repo = Path(tmp_dir)
            run_dir = repo / "run-001"
            run_dir.mkdir(parents=True, exist_ok=True)
            spec_path = (
                repo
                / ".aw"
                / "records"
                / "specs"
                / "approved"
                / "20261001-demo-01-demo-test.spec.md"
            )
            spec_path.parent.mkdir(parents=True, exist_ok=True)
            spec_path.write_text(
                RecordBuilder().spec(id6="demo01", text_only=True), encoding="utf-8"
            )
            backlog_path = (
                repo
                / ".aw"
                / "records"
                / "backlog"
                / "open"
                / "20261001-bkl01-01-bkl01-test.backlog.md"
            )
            backlog_path.parent.mkdir(parents=True, exist_ok=True)
            backlog_path.write_text(
                RecordBuilder().backlog(id6="bkl001", text_only=True), encoding="utf-8"
            )

            state = {"repo": str(repo)}
            spec_item = {"id6": "demo01"}
            backlog_item = {"id6": "bkl001"}

            prompt_spc = runner_shared.build_spec_production_prompt(
                spec_item, state, run_dir, spec_path, repo
            )
            prompt_bkl = runner_shared.build_backlog_production_prompt(
                backlog_item, state, run_dir, backlog_path, repo
            )

            for prompt_name, prompt in (("spec", prompt_spc), ("backlog", prompt_bkl)):
                self.assertIn("## Orchestrator plans (when you write a Set)", prompt)
                self.assertIn("aw ipd coverage <orchestrator-id6>", prompt)
                self.assertIn(
                    "1. Every item under `## Completion criteria`, `## Cross-IPD validation` and `## Required tests / validation` names, by id6, the child plan in this Set's `## Child IPDs` table that performs it.",
                    prompt,
                )
                self.assertIn(
                    "2. Work no existing child performs gets a NEW child plan and a table row, never a step on the orchestrator.",
                    prompt,
                )
                self.assertIn(
                    "3. The orchestrator's checklist contains only `CONFIRM <child-id6> REACHED <status>` rows, and you never delete it.",
                    prompt,
                )
                self.assertIn(
                    "4. Before you finish, run `aw ipd coverage <orchestrator-id6>` and fix every quoted finding it prints; it records its answer in the orchestrator plan, and the runner checks the whole Set again after your turn (`BACKLOG-GRADUATE-SET` / `SPEC-PLAN-SET`, Order 06), so an unfixed finding fails the item.",
                    prompt,
                )

                pos_contract = prompt.find("## Production Contract")
                pos_orch = prompt.find("## Orchestrator plans (when you write a Set)")
                pos_prohib = prompt.find("## Prohibitions")
                self.assertTrue(
                    pos_contract < pos_orch < pos_prohib,
                    f"{prompt_name} prompt section ordering expected contract < orch < prohib, got {pos_contract}, {pos_orch}, {pos_prohib}",
                )


class ScaffoldPlaceholderOutputTests(unittest.TestCase):
    def test_scaffold_subprocess_emits_expected_placeholders(self):
        # Orchestrator scaffold dry run
        cmd_orch = [
            sys.executable,
            "-m",
            "agent_workflows",
            "ipd",
            "scaffold",
            "--kind",
            "orchestrator",
            "--title",
            "Test Orchestrator",
            "--set",
            "testset",
            "--author",
            "tester",
            "--order",
            "0",
            "--priority",
            "high",
            "--work-kind",
            "feature",
        ]
        res_orch = subprocess.run(cmd_orch, capture_output=True, text=True, check=True)
        out_orch = res_orch.stdout

        self.assertIn(
            '- TODO: each whole-Set criterion, ending with "Owner: <child-id6>" naming the child plan that performs it.',
            out_orch,
        )
        self.assertIn(
            "- TODO: each cross-child consistency check, naming the child plan (by id6) that performs it; a check no child performs needs a new child plan.",
            out_orch,
        )
        self.assertIn(
            "TODO: this plan runs no tests; name the child plan (by id6) that performs the whole-Set measurement.",
            out_orch,
        )

        # Child scaffold dry run
        cmd_child = [
            sys.executable,
            "-m",
            "agent_workflows",
            "ipd",
            "scaffold",
            "--kind",
            "child",
            "--title",
            "Test Child",
            "--set",
            "testset",
            "--author",
            "tester",
            "--order",
            "1",
            "--priority",
            "high",
            "--work-kind",
            "feature",
        ]
        res_child = subprocess.run(
            cmd_child, capture_output=True, text=True, check=True
        )
        out_child = res_child.stdout

        self.assertNotIn(
            "TODO: this plan runs no tests; name the child plan (by id6) that performs the whole-Set measurement.",
            out_child,
        )
        self.assertIn("TODO: how the executed plan is verified.", out_child)


class AuthoringPlaceholdersStubPredicateTests(unittest.TestCase):
    def test_orchestrator_scaffold_is_stub(self):
        orch_text = ipd_authoring.build_skeleton(
            kind="orchestrator",
            title="Test Orchestrator",
            author="tester",
            when="2026-10-06",
            set_name="testset",
            order=0,
            plan_id="tmp1d6",
        )
        self.assertFalse(
            ipd_authoring.authoring_placeholders_resolved(orch_text),
            "Freshly scaffolded orchestrator must be reported as a stub",
        )

    def test_orchestrator_with_one_placeholder_left_is_stub(self):
        orch_text = ipd_authoring.build_skeleton(
            kind="orchestrator",
            title="Test Orchestrator",
            author="tester",
            when="2026-10-06",
            set_name="testset",
            order=0,
            plan_id="tmp1d6",
        )
        # Replace every listed placeholder except the new ones
        cleaned = orch_text
        for ph in ipd_authoring._AUTHORING_PLACEHOLDERS:
            if ph not in (
                ipd_authoring._SECTION_BODY[ipd_schema.H_COMPLETION],
                ipd_authoring._SECTION_BODY[ipd_schema.H_CROSS_IPD],
                ipd_authoring._ORCH_SECTION_BODY[ipd_schema.H_REQUIRED_TESTS],
            ):
                cleaned = cleaned.replace(ph, "RESOLVED")

        # Also replace two of the three new placeholders
        cleaned = cleaned.replace(
            ipd_authoring._SECTION_BODY[ipd_schema.H_COMPLETION], "RESOLVED"
        )
        cleaned = cleaned.replace(
            ipd_authoring._SECTION_BODY[ipd_schema.H_CROSS_IPD], "RESOLVED"
        )

        # Leaving only the third new placeholder (H_REQUIRED_TESTS)
        self.assertFalse(
            ipd_authoring.authoring_placeholders_resolved(cleaned),
            "Orchestrator with one new placeholder left must still be reported as a stub",
        )

        # Once that final placeholder is resolved, it should report resolved
        cleaned = cleaned.replace(
            ipd_authoring._ORCH_SECTION_BODY[ipd_schema.H_REQUIRED_TESTS], "RESOLVED"
        )
        self.assertTrue(
            ipd_authoring.authoring_placeholders_resolved(cleaned),
            "Orchestrator with all placeholders replaced must be reported resolved",
        )


class AgentsPointerProseGuidanceTests(unittest.TestCase):
    def test_agents_pointer_prose_contains_coverage_guidance(self):
        expected_scope = (
            "a run that may RETIRE an orchestrator asks a MODEL once per orchestrator "
            "it could retire, and asks again immediately before retiring it"
        )
        expected_quote = "The refusal QUOTES each uncovered passage."
        cached_sentence = "The verdict is CACHED"
        from tests import support

        for layout, expected_readme, expected_exec_set in (
            (
                "aw",
                ".aw/records/plans/README.md",
                ".aw/system/workflows/exec-set/exec-set.md",
            ),
            (
                "legacy",
                ".agents/plans/README.md",
                ".agents/workflows/exec-set/exec-set.md",
            ),
        ):
            with self.subTest(layout=layout):
                prose = engine.agents_pointer_prose(target_layout=layout)
                self.assertIn(
                    "aw ipd coverage <id6>",
                    prose,
                    f"Layout {layout} missing concise coverage trigger",
                )
                self.assertIn(
                    "`graduated` (not `done`)",
                    prose,
                    f"Layout {layout} missing concise graduated trigger",
                )
                self.assertIn(
                    expected_readme,
                    prose,
                    f"Layout {layout} missing plans README pointer",
                )
                self.assertIn(
                    expected_exec_set,
                    prose,
                    f"Layout {layout} missing exec-set workflow pointer",
                )
                self.assertIn(
                    "aw host capabilities",
                    prose,
                    f"Layout {layout} missing aw host capabilities pointer",
                )
                self.assertIn(
                    "terminal-child orchestrator retirement",
                    prose,
                    f"Layout {layout} missing terminal-child orchestrator retirement trigger",
                )
                self.assertNotIn(
                    cached_sentence,
                    prose,
                    f"Layout {layout} must not contain CACHED sentence",
                )

                with tempfile.TemporaryDirectory() as tmp_dir:
                    repo = init_repo(Path(tmp_dir) / layout)
                    if layout == "legacy":
                        wf_dir = repo / ".agents" / "workflows"
                        wf_dir.mkdir(parents=True)
                        (wf_dir / "index.md").write_text(
                            "# Workflows\n", encoding="utf-8"
                        )
                        support.git(repo, "add", ".")
                        support.git(repo, "commit", "-m", "seed legacy layout")
                    res = engine.install_into_repo(
                        repo,
                        support.SOURCE_WORKFLOWS,
                        dry_run=False,
                        backup=False,
                        prune=False,
                        yes=True,
                        no_color=True,
                        target_layout=layout,
                    )
                    self.assertFalse(res.get("errors"), res)
                    exec_set_raw = (repo / expected_exec_set).read_text(
                        encoding="utf-8"
                    )
                    exec_set_norm = " ".join(exec_set_raw.split())
                    self.assertIn(
                        expected_scope,
                        exec_set_norm,
                        f"Layout {layout} installed {expected_exec_set} missing 'may RETIRE' scope",
                    )
                    self.assertIn(
                        expected_quote,
                        exec_set_norm,
                        f"Layout {layout} installed {expected_exec_set} missing quote sentence",
                    )
                    self.assertIn(
                        "aw ipd coverage <id6>",
                        exec_set_norm,
                        f"Layout {layout} installed {expected_exec_set} missing aw ipd coverage",
                    )
                    self.assertIn(
                        "--allow-uncovered-orchestrator-work",
                        exec_set_norm,
                        f"Layout {layout} installed {expected_exec_set} missing override flag",
                    )
                    self.assertNotIn(
                        cached_sentence,
                        exec_set_norm,
                        f"Layout {layout} installed {expected_exec_set} must not contain CACHED sentence",
                    )
                    self.assertNotIn(
                        "\u2014",
                        exec_set_raw,
                        f"em dash forbidden in {expected_exec_set}",
                    )
                    self.assertNotIn(
                        "\u2013",
                        exec_set_raw,
                        f"en dash forbidden in {expected_exec_set}",
                    )


class FreshInstallManagedBlockTests(unittest.TestCase):
    def test_fresh_install_writes_agents_md_with_precondition(self):
        expected_precondition = (
            "only once every plan you wrote is `to-review` or later, lints, and, for an "
            "orchestrator, passes `aw ipd coverage <id6>`: `aw backlog set graduated` refuses otherwise."
        )
        cached_sentence = "The verdict is CACHED"
        from tests import support

        with tempfile.TemporaryDirectory() as tmp_dir:
            repo_aw = init_repo(Path(tmp_dir) / "aw")
            proc = run_installer(repo_aw)
            self.assertEqual(
                proc.returncode,
                0,
                f"Installer failed: {proc.stderr}\n{proc.stdout}",
            )
            agents_aw = (repo_aw / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("aw ipd coverage <id6>", agents_aw)
            self.assertIn("`graduated` (not `done`)", agents_aw)
            self.assertIn(".aw/records/plans/README.md", agents_aw)
            self.assertNotIn(cached_sentence, agents_aw)
            plans_readme_aw = " ".join(
                (repo_aw / ".aw" / "records" / "plans" / "README.md")
                .read_text(encoding="utf-8")
                .split()
            )
            self.assertIn(expected_precondition, plans_readme_aw)

            repo_legacy = init_repo(Path(tmp_dir) / "legacy")
            wf_dir = repo_legacy / ".agents" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "index.md").write_text("# Workflows\n", encoding="utf-8")
            support.git(repo_legacy, "add", ".")
            support.git(repo_legacy, "commit", "-m", "seed legacy layout")
            res_legacy = engine.install_into_repo(
                repo_legacy,
                support.SOURCE_WORKFLOWS,
                dry_run=False,
                backup=False,
                prune=False,
                yes=True,
                no_color=True,
                target_layout="legacy",
            )
            self.assertFalse(res_legacy.get("errors"), res_legacy)
            agents_legacy = (repo_legacy / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("aw ipd coverage <id6>", agents_legacy)
            self.assertIn("`graduated` (not `done`)", agents_legacy)
            self.assertIn(".agents/plans/README.md", agents_legacy)
            self.assertNotIn(cached_sentence, agents_legacy)
            plans_readme_legacy = " ".join(
                (repo_legacy / ".agents" / "plans" / "README.md")
                .read_text(encoding="utf-8")
                .split()
            )
            self.assertIn(expected_precondition, plans_readme_legacy)


if __name__ == "__main__":
    unittest.main()
