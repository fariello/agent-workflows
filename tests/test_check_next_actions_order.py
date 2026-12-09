"""Behavioral regression tests for deterministic severity-first aw check next_actions.

Covers IPD 71pij-gek38 / backlog item 68tax-veh22:
- (a) End-to-end subprocess PYTHONHASHSEED determinism across --agent, --json, and human output
- (b) Severity-first ordering from reverse-severity drift input
- (c) Within-tier encounter-order preservation across error, warning, and info tiers
- (d) Cross-severity deduplication promoting shared fixes to the highest severity tier
- (e) Conservative error-tier ranking for empty and unknown severities
- (f) Preserved fallbacks for empty-fix failures and info-only clean runs
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_core as core
from agent_workflows import check_engine as ce
from agent_workflows import cli
from agent_workflows import doctor as _doctor
from agent_workflows.migrations import chain
from agent_workflows.term import Term
from tests.record_builder import RecordBuilder
from tests.support import REPO_ROOT, init_repo


def _make_check_args(
    repo: Path,
    *,
    check_type: str = "all",
    as_json: bool = False,
    as_agent: bool = False,
    strict_setid_length: bool = False,
) -> argparse.Namespace:
    return argparse.Namespace(
        command="check",
        type=check_type,
        dir=str(repo),
        all=False,
        agent=as_agent,
        json=as_json,
        selector=[],
        strict_setid_length=strict_setid_length,
        grandfathered=False,
    )


def _run_check_capture(args: argparse.Namespace) -> tuple[int, str]:
    term = Term(color=False)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli._run_check(args, term)
    return rc, buf.getvalue()


def _parse_agent_record(stdout: str) -> dict:
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        parsed = json.loads(line)
        if parsed.get("cmd") == "check":
            return parsed
    raise AssertionError(f"No check agent record found in output:\n{stdout}")


def _extract_human_next_lines(stdout: str) -> list[str]:
    return [
        line.split("Next  ", 1)[1]
        for line in stdout.splitlines()
        if line.startswith("Next  ")
    ]


class TestCheckNextActionsOrder(unittest.TestCase):
    """Behavioral tests verifying deterministic severity-first next_actions ordering."""

    def _setup_three_severity_repo(self, root: Path) -> Path:
        """Create a schema-2 repo with distinct error, warning, and info findings."""
        repo = init_repo(root)
        chain.write_metadata_schema(repo, 2)
        rb = RecordBuilder(repo)

        # 1. Info finding (check.ipd-lint-diagnostic): pending plan with minimal body
        rb.plan(
            title="Info Diagnostic Plan",
            slug="info-diag",
            when="2026-10-01",
            status="draft",
            set="infset",
            order=1,
            id6="inf001",
            body="# Incomplete Plan\n",
        )

        # 2. Error finding (check.scope-path-target-stale): lint-clean pending plan
        #    declaring a scope_path pointing to a moved-terminal plan path
        rb.plan(
            title="Executed Target Plan",
            slug="target",
            when="2026-09-01",
            status="executed",
            disposition="executed",
            set="tgtset",
            order=1,
            id6="tst001",
        )
        stale_target = (
            ".aw/records/plans/pending/20260901-tgtset-01-tst001-target.ipd.md"
        )
        rb.plan(
            title="Stale Scope Plan",
            slug="stale-scope",
            when="2026-10-02",
            status="to-review",
            set="errset",
            order=1,
            id6="err001",
            scope_paths=stale_target,
        )

        # 3. Warning finding (check.setid-length-warn): spec with 15-char setid
        rb.spec(
            title="Long Setid Spec",
            slug="long-setid",
            when="2026-10-03",
            status="draft",
            set="abcdefghijklmno",
            order=1,
            id6="wrn001",
        )

        return repo

    def test_a_subprocess_pythonhashseed_determinism_all_modes(self) -> None:
        """(a) Subprocess runs across PYTHONHASHSEED values yield identical priority-ordered output."""
        seeds = ("1", "2", "3", "7", "42")
        with tempfile.TemporaryDirectory() as td:
            repo = self._setup_three_severity_repo(Path(td))

            json_sequences: list[list[str]] = []
            agent_nexts: list[str] = []
            human_next_sequences: list[list[str]] = []
            first_json_payload: dict | None = None

            base_env = os.environ.copy()
            base_env["AW_NO_REEXEC"] = "1"
            existing_pp = base_env.get("PYTHONPATH", "")
            base_env["PYTHONPATH"] = (
                f"{REPO_ROOT}{os.pathsep}{existing_pp}"
                if existing_pp
                else str(REPO_ROOT)
            )

            jobs = [
                (seed, flag)
                for seed in seeds
                for flag in ("--json", "--agent", "--no-color")
            ]

            def _run_job(
                job: tuple[str, str],
            ) -> tuple[str, str, subprocess.CompletedProcess[str]]:
                seed, flag = job
                proc = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "agent_workflows",
                        "check",
                        "all",
                        "--strict-setid-length",
                        flag,
                    ],
                    cwd=repo,
                    env=dict(base_env, PYTHONHASHSEED=seed),
                    capture_output=True,
                    text=True,
                    check=False,
                )
                return seed, flag, proc

            results_by_key: dict[tuple[str, str], subprocess.CompletedProcess[str]] = {}
            with ThreadPoolExecutor(max_workers=8) as pool:
                for seed, flag, proc in pool.map(_run_job, jobs):
                    results_by_key[(seed, flag)] = proc

            for seed in seeds:
                res_json = results_by_key[(seed, "--json")]
                self.assertEqual(
                    res_json.returncode,
                    1,
                    f"seed={seed} --json stderr={res_json.stderr}",
                )
                payload = json.loads(res_json.stdout)
                if first_json_payload is None:
                    first_json_payload = payload
                json_sequences.append(
                    [act["command"] for act in payload["next_actions"]]
                )

                res_agent = results_by_key[(seed, "--agent")]
                self.assertEqual(
                    res_agent.returncode,
                    1,
                    f"seed={seed} --agent stderr={res_agent.stderr}",
                )
                agent_rec = _parse_agent_record(res_agent.stdout)
                agent_nexts.append(agent_rec["next"])

                res_human = results_by_key[(seed, "--no-color")]
                self.assertEqual(
                    res_human.returncode,
                    1,
                    f"seed={seed} --no-color stderr={res_human.stderr}",
                )
                human_next_sequences.append(_extract_human_next_lines(res_human.stdout))

            assert first_json_payload is not None
            diagnostics = first_json_payload["diagnostics"]
            error_fixes = [
                d["fix"]
                for d in diagnostics
                if d["rule"] == "check.scope-path-target-stale"
                and d["severity"] == "error"
                and d.get("fix")
            ]
            warning_fixes = [
                d["fix"]
                for d in diagnostics
                if d["rule"] == "check.setid-length-warn"
                and d["severity"] == "warning"
                and d.get("fix")
            ]
            info_fixes = [
                d["fix"]
                for d in diagnostics
                if d["rule"] == "check.ipd-lint-diagnostic"
                and d["severity"] == "info"
                and d.get("fix")
            ]

            self.assertTrue(error_fixes, "fixture must emit error fix")
            self.assertTrue(warning_fixes, "fixture must emit warning fix")
            self.assertTrue(info_fixes, "fixture must emit info fix")
            self.assertEqual(
                len(info_fixes),
                1,
                "only the first pending plan should emit check.ipd-lint-diagnostic",
            )

            error_fix = error_fixes[0]
            warning_fix = warning_fixes[0]
            info_fix = info_fixes[0]
            self.assertEqual(
                len({error_fix, warning_fix, info_fix}),
                3,
                "fixture must produce three distinct fix strings",
            )

            # Byte-identical next_actions across every PYTHONHASHSEED
            expected_actions = json_sequences[0]
            for seed, seq in zip(seeds, json_sequences):
                self.assertEqual(
                    seq, expected_actions, f"--json differed for seed={seed}"
                )

            # Error fix precedes warning fix, which precedes info fixes
            err_idx = expected_actions.index(error_fix)
            warn_idx = expected_actions.index(warning_fix)
            info_idx = expected_actions.index(info_fix)
            self.assertLess(err_idx, warn_idx)
            self.assertLess(warn_idx, info_idx)
            self.assertEqual(expected_actions[0], error_fix)

            # Byte-identical --agent next equal to the error fix
            for seed, nxt in zip(seeds, agent_nexts):
                self.assertEqual(nxt, error_fix, f"--agent next wrong for seed={seed}")
                self.assertNotEqual(nxt, warning_fix)
                self.assertNotEqual(nxt, info_fix)

            # Identical Next line order in human --no-color output
            for seed, h_seq in zip(seeds, human_next_sequences):
                self.assertEqual(
                    h_seq, expected_actions, f"--no-color Next differed for seed={seed}"
                )

    def test_b_severity_first_ordering_from_reverse_severity_drift(self) -> None:
        """(b) Reverse-severity drift (info, warning, error) emits error -> warning -> info."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td))
            chain.write_metadata_schema(repo, 2)

            drifts = [
                core.Drift(
                    location="info.md",
                    rule="check.test-info",
                    detail="advisory",
                    severity="info",
                ),
                core.Drift(
                    location="warn.md",
                    rule="check.test-warn",
                    detail="warning",
                    severity="warning",
                ),
                core.Drift(
                    location="err.md",
                    rule="check.test-error",
                    detail="error",
                    severity="error",
                ),
            ]
            fix_map = {
                "info.md": "fix-info",
                "warn.md": "fix-warn",
                "err.md": "fix-error",
            }

            def fake_categorize(d: core.Drift, _root: Path):
                return ("title", ".", d.location, "", fix_map[d.location])

            with (
                mock.patch.object(ce, "check_types", return_value=drifts),
                mock.patch.object(
                    _doctor, "_categorize_drift", side_effect=fake_categorize
                ),
            ):
                rc_json, out_json = _run_check_capture(
                    _make_check_args(repo, check_type="plans", as_json=True)
                )
                rc_agent, out_agent = _run_check_capture(
                    _make_check_args(repo, check_type="plans", as_agent=True)
                )

            self.assertEqual(rc_json, 1)
            payload = json.loads(out_json)
            commands = [a["command"] for a in payload["next_actions"]]
            self.assertEqual(commands, ["fix-error", "fix-warn", "fix-info"])

            self.assertEqual(rc_agent, 1)
            agent_rec = _parse_agent_record(out_agent)
            self.assertEqual(agent_rec["next"], "fix-error")

    def test_c_within_tier_encounter_order_preserved(self) -> None:
        """(c) Multiple distinct fixes within each tier preserve exact encounter order."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td))
            chain.write_metadata_schema(repo, 2)

            drifts = [
                core.Drift(
                    location="i1.md", rule="check.t", detail="d", severity="info"
                ),
                core.Drift(
                    location="w1.md", rule="check.t", detail="d", severity="warning"
                ),
                core.Drift(
                    location="e1.md", rule="check.t", detail="d", severity="error"
                ),
                core.Drift(
                    location="i2.md", rule="check.t", detail="d", severity="info"
                ),
                core.Drift(
                    location="e2.md", rule="check.t", detail="d", severity="error"
                ),
                core.Drift(
                    location="w2.md", rule="check.t", detail="d", severity="warning"
                ),
            ]
            fix_map = {
                "i1.md": "info-1",
                "i2.md": "info-2",
                "w1.md": "warn-1",
                "w2.md": "warn-2",
                "e1.md": "err-1",
                "e2.md": "err-2",
            }

            def fake_categorize(d: core.Drift, _root: Path):
                return ("title", ".", d.location, "", fix_map[d.location])

            with (
                mock.patch.object(ce, "check_types", return_value=drifts),
                mock.patch.object(
                    _doctor, "_categorize_drift", side_effect=fake_categorize
                ),
            ):
                rc, out = _run_check_capture(
                    _make_check_args(repo, check_type="plans", as_json=True)
                )

            self.assertEqual(rc, 1)
            payload = json.loads(out)
            commands = [a["command"] for a in payload["next_actions"]]
            self.assertEqual(
                commands,
                ["err-1", "err-2", "warn-1", "warn-2", "info-1", "info-2"],
            )

    def test_d_cross_severity_deduplication_promotes_to_error_tier(self) -> None:
        """(d) A fix seen on info then error appears once at its error-tier encounter position."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td))
            chain.write_metadata_schema(repo, 2)

            drifts = [
                core.Drift(
                    location="i1.md", rule="check.t", detail="d", severity="info"
                ),
                core.Drift(
                    location="e1.md", rule="check.t", detail="d", severity="error"
                ),
                core.Drift(
                    location="e2.md", rule="check.t", detail="d", severity="error"
                ),
                core.Drift(
                    location="w1.md", rule="check.t", detail="d", severity="warning"
                ),
            ]
            fix_map = {
                "i1.md": "shared-fix",
                "e1.md": "err-1",
                "e2.md": "shared-fix",
                "w1.md": "warn-1",
            }

            def fake_categorize(d: core.Drift, _root: Path):
                return ("title", ".", d.location, "", fix_map[d.location])

            with (
                mock.patch.object(ce, "check_types", return_value=drifts),
                mock.patch.object(
                    _doctor, "_categorize_drift", side_effect=fake_categorize
                ),
            ):
                rc, out = _run_check_capture(
                    _make_check_args(repo, check_type="plans", as_json=True)
                )

            self.assertEqual(rc, 1)
            payload = json.loads(out)
            commands = [a["command"] for a in payload["next_actions"]]
            self.assertEqual(commands, ["err-1", "shared-fix", "warn-1"])

    def test_e_empty_and_unknown_severities_rank_in_error_tier(self) -> None:
        """(e) Empty ('') and unknown ('critical') severities rank conservatively as error tier."""
        for odd_severity in ("", "critical"):
            with self.subTest(severity=odd_severity):
                with tempfile.TemporaryDirectory() as td:
                    repo = init_repo(Path(td))
                    chain.write_metadata_schema(repo, 2)

                    drifts = [
                        core.Drift(
                            location="i1.md",
                            rule="check.custom-info",
                            detail="d",
                            severity="info",
                        ),
                        core.Drift(
                            location="w1.md",
                            rule="check.custom-warn",
                            detail="d",
                            severity="warning",
                        ),
                        core.Drift(
                            location="u1.md",
                            rule="check.custom-unknown",
                            detail="d",
                            severity=odd_severity,
                        ),
                    ]
                    fix_map = {
                        "i1.md": "fix-info",
                        "w1.md": "fix-warn",
                        "u1.md": "fix-conservative-error",
                    }

                    def fake_categorize(d: core.Drift, _root: Path):
                        return ("title", ".", d.location, "", fix_map[d.location])

                    with (
                        mock.patch.object(ce, "check_types", return_value=drifts),
                        mock.patch.object(
                            _doctor, "_categorize_drift", side_effect=fake_categorize
                        ),
                    ):
                        rc_json, out_json = _run_check_capture(
                            _make_check_args(repo, check_type="plans", as_json=True)
                        )
                        rc_agent, out_agent = _run_check_capture(
                            _make_check_args(repo, check_type="plans", as_agent=True)
                        )

                    self.assertEqual(rc_json, 1)
                    payload = json.loads(out_json)
                    commands = [a["command"] for a in payload["next_actions"]]
                    self.assertEqual(
                        commands,
                        ["fix-conservative-error", "fix-warn", "fix-info"],
                    )

                    self.assertEqual(rc_agent, 1)
                    agent_rec = _parse_agent_record(out_agent)
                    self.assertEqual(agent_rec["next"], "fix-conservative-error")

    def test_f_preserved_fallbacks_empty_fixes_and_info_only_clean_run(self) -> None:
        """(f) Empty-fix failures fall back to aw check <norm>; info-only runs keep static actions."""
        with tempfile.TemporaryDirectory() as td:
            repo = init_repo(Path(td))
            chain.write_metadata_schema(repo, 2)

            # Part 1: exit_code != 0 with empty fixes falls back to `aw check plans`
            drifts = [
                core.Drift(
                    location="e1.md",
                    rule="check.custom-error",
                    detail="broken",
                    severity="error",
                ),
            ]
            with (
                mock.patch.object(ce, "check_types", return_value=drifts),
                mock.patch.object(
                    _doctor,
                    "_categorize_drift",
                    return_value=("title", ".", "e1.md", "", ""),
                ),
            ):
                rc_fail, out_fail = _run_check_capture(
                    _make_check_args(repo, check_type="plans", as_json=True)
                )

            self.assertEqual(rc_fail, 1)
            fail_payload = json.loads(out_fail)
            self.assertEqual(
                [a["command"] for a in fail_payload["next_actions"]],
                ["aw check plans"],
            )

            # Part 2: exit_code == 0 on an info-only repository keeps static `aw ipd board`
            RecordBuilder(repo).plan(
                title="Info Only Plan",
                slug="info-only",
                when="2026-10-01",
                status="draft",
                set="infoset",
                order=1,
                id6="inf002",
                body="# Draft\n",
            )
            for target in ("plans", "all"):
                with self.subTest(target=target):
                    rc_ok, out_ok = _run_check_capture(
                        _make_check_args(repo, check_type=target, as_json=True)
                    )
                    self.assertEqual(rc_ok, 0)
                    ok_payload = json.loads(out_ok)
                    rules_ev = next(
                        e for e in ok_payload["evidence"] if e["key"] == "rules"
                    )
                    self.assertGreater(rules_ev["value"]["info"], 0)
                    self.assertEqual(rules_ev["value"]["errors"], 0)
                    self.assertEqual(rules_ev["value"]["warnings"], 0)
                    self.assertEqual(
                        [a["command"] for a in ok_payload["next_actions"]],
                        ["aw ipd board"],
                    )


if __name__ == "__main__":
    unittest.main()
