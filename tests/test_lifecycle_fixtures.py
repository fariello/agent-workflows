"""Lifecycle-matrix fixture tests for awoptimize Order 18 (`96bac-ruy11`) E-04.

Every named lifecycle fixture runs from a clean isolated environment and PASSES; the
fail-before-mutation fixtures (``no-credential``, ``unsupported-host``) fail BEFORE any
mutation (assert ``mutated is False``); and a rerun shows no unmanaged drift (the migrator's
own idempotent no-op preview, asserted by the fixtures that mutate).

Restored from trim commit `19313eed` to resolve backlog item `36qec-fuy70` and findings
`73zom-mat56` and `66sat-soq82`.

Stdlib ``unittest`` (repository convention).
"""

from __future__ import annotations

import os
import unittest
from unittest import mock

import pytest

from agent_workflows import lifecycle_fixtures as lf


@pytest.mark.core
class LifecycleFixtureRegistryTests(unittest.TestCase):
    def test_all_eleven_named_fixtures_present(self):
        expected = {
            "clean-install",
            "legacy-update",
            "partial-state",
            "customized-file",
            "interrupted-update",
            "rollback",
            "downgrade-warning",
            "no-network",
            "no-credential",
            "multi-host-discovery",
            "unsupported-host",
        }
        self.assertEqual(set(lf.ALL_FIXTURES), expected)
        self.assertEqual(len(lf.ALL_FIXTURES), 11)

    def test_every_fixture_has_a_runner(self):
        for name in lf.ALL_FIXTURES:
            self.assertIn(name, lf.FIXTURE_RUNNERS)


class LifecycleFixturePassTests(unittest.TestCase):
    """Every named fixture passes from a clean isolated environment."""

    def test_clean_install_passes(self):
        self.assertTrue(lf.run_fixture("clean-install").passed)

    def test_legacy_update_passes(self):
        self.assertTrue(lf.run_fixture("legacy-update").passed)

    def test_partial_state_passes(self):
        o = lf.run_fixture("partial-state")
        self.assertTrue(o.passed, o.evidence)

    def test_customized_file_passes(self):
        o = lf.run_fixture("customized-file")
        self.assertTrue(o.passed, o.evidence)

    def test_interrupted_update_passes(self):
        o = lf.run_fixture("interrupted-update")
        self.assertTrue(o.passed, o.evidence)

    def test_rollback_passes(self):
        self.assertTrue(lf.run_fixture("rollback").passed)

    def test_no_network_passes(self):
        o = lf.run_fixture("no-network")
        self.assertTrue(o.passed, o.evidence)

    @pytest.mark.core
    def test_multi_host_discovery_passes(self):
        self.assertTrue(lf.run_fixture("multi-host-discovery").passed)


@pytest.mark.core
class FailBeforeMutationTests(unittest.TestCase):
    """The unsupported / no-credential cases fail BEFORE any mutation."""

    def test_no_credential_fails_before_mutation(self):
        o = lf.run_fixture("no-credential")
        # It "passes" as a fixture (correct refusal) but MUST NOT have mutated anything.
        self.assertTrue(o.passed)
        self.assertFalse(o.mutated)

    def test_unsupported_host_refused_before_mutation(self):
        o = lf.run_fixture("unsupported-host")
        self.assertTrue(o.passed)
        self.assertFalse(o.mutated)

    def test_fail_before_mutation_set(self):
        self.assertIn("no-credential", lf.FAIL_BEFORE_MUTATION_FIXTURES)
        self.assertIn("unsupported-host", lf.FAIL_BEFORE_MUTATION_FIXTURES)


class DowngradeWarningTests(unittest.TestCase):
    def test_downgrade_warns_and_is_refused_without_corruption(self):
        o = lf.run_fixture("downgrade-warning")
        self.assertTrue(o.passed, o.evidence)
        # Refused, not mutated; a warning was produced (the data left intact).
        self.assertFalse(o.mutated)
        self.assertEqual(o.evidence["status"], "refused")
        self.assertTrue(o.evidence["warnings"])


class NoUnmanagedDriftTests(unittest.TestCase):
    def test_clean_install_rerun_is_no_op(self):
        o = lf.run_fixture("clean-install")
        # Evidence records the rerun planned ZERO further changes (no unmanaged drift).
        self.assertEqual(o.evidence["rerun_changes"], 0)


class RunAllTests(unittest.TestCase):
    def test_run_all_fixtures_pass(self):
        outcomes = lf.run_all_fixtures()
        self.assertEqual(len(outcomes), len(lf.ALL_FIXTURES))
        failed = [o.name for o in outcomes if not o.passed]
        self.assertEqual(failed, [], f"lifecycle fixtures failed: {failed}")
        # Fail-before-mutation fixtures did not mutate.
        by_name = {o.name: o for o in outcomes}
        for name in lf.FAIL_BEFORE_MUTATION_FIXTURES:
            self.assertFalse(by_name[name].mutated, f"{name} mutated before refusal")


@pytest.mark.core
class IsolationTests(unittest.TestCase):
    def test_env_isolated_from_real_home(self):
        # make_isolated_env must never yield a base that is (or contains) the real HOME.
        env = lf.make_isolated_env()
        try:
            from pathlib import Path

            real_home = Path.home().resolve()
            self.assertNotEqual(env.base_dir.resolve(), real_home)
            self.assertNotIn(env.base_dir.resolve(), real_home.parents)
        finally:
            env.cleanup()


class IsolatedEnvLifecycleTests(unittest.TestCase):
    @pytest.mark.core
    def test_unknown_fixture_name_is_refused(self):
        with self.assertRaises(ValueError) as ctx:
            lf.run_fixture("no-such-fixture")
        self.assertIn("clean-install", str(ctx.exception))

    @pytest.mark.core
    def test_activate_then_cleanup_restores_prior_aw_home(self):
        prior = os.environ.get("AW_HOME")

        def _restore():
            if prior is None:
                os.environ.pop("AW_HOME", None)
            else:
                os.environ["AW_HOME"] = prior

        self.addCleanup(_restore)
        sentinel = "/sentinel-aw-home-path"
        os.environ["AW_HOME"] = sentinel
        env = lf.make_isolated_env()
        env.activate_aw_home()
        self.assertEqual(os.environ["AW_HOME"], str(env.aw_home))
        env.cleanup()
        self.assertEqual(os.environ["AW_HOME"], sentinel)
        self.assertFalse(env.base_dir.exists())

    def test_run_fixture_removes_its_isolated_tree(self):
        created_envs = []
        real_make_env = lf.make_isolated_env

        def spy(*args, **kwargs):
            env = real_make_env(*args, **kwargs)
            created_envs.append(env)
            return env

        with mock.patch.object(lf, "make_isolated_env", side_effect=spy):
            outcome = lf.run_fixture("clean-install")
        self.assertTrue(outcome.passed)
        self.assertEqual(len(created_envs), 1)
        self.assertFalse(created_envs[0].base_dir.exists())

    @pytest.mark.core
    def test_a_refusal_that_mutated_the_repo_is_reported_as_mutated(self):
        env = lf.make_isolated_env()
        self.addCleanup(env.cleanup)

        def _mutating_render(**kwargs):
            (env.target_repo / "stray.txt").write_text("stray", encoding="utf-8")
            raise ValueError("simulated probe failure after stray write")

        with mock.patch.object(
            lf.hcr, "render_probe_commands", side_effect=_mutating_render
        ):
            outcome = lf.run_unsupported_host(env)

        self.assertTrue(outcome.mutated)
        self.assertFalse(outcome.passed)
        self.assertFalse(outcome.evidence["no_mutation"])


if __name__ == "__main__":
    unittest.main()
