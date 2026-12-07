"""Behavioral tests for per-state runner profiles, PATH host fallback, and `aw profile`.

Validates `cliverbs` Order 01 (`38xan-quv61`, spec `12com-duv52` R-07, R-08, AC-04):
(a) Per-state profile schema, mutators, aliases (`plan` -> `graduate`), schema v3 bump,
    v1/v2 digest stability, and `remove_profile` explicit-decision enforcement for state bindings.
(b) `runner_profiles.resolve_for_state` precedence tiers (`--as` > `--host` > `AW_HOST` >
    `states` > `default_runner` > single-host `PATH`) and provenance invariants.
(c) Both-on-PATH and neither-on-PATH refusals with actionable remediation text.
(d) `run_dispatch.dispatch_for_state` routing across `oc` and `agy` without duplicating
    `--model`/`--variant`, missing-adapter exit-2 refusal, and PATH-ambiguity exit-2 refusal.
(e) Host-neutral `aw profile` CLI verbs (`list`, `show`, `add`, `remove`, `default`,
    `default-runner`, `set-state`, `clear-state`, `set-role`, `clear-role`) and `aw.agent/v1`
    result records.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
from unittest import mock

import pytest

from agent_workflows import agent_schema, cli, run_dispatch, runner_profiles as rp

pytestmark = pytest.mark.core


_OC_FLASH = "google/gemini-3.7-flash"
_OC_SONNET = "anthropic/claude-sonnet-4-5"
_AGY_OPUS = "claude-opus-5-5-medium"
_AGY_GEM = "gemini-4-neon-high"


def _run_cli(argv: Sequence[str]) -> Tuple[int, str, str]:
    """Execute `cli.main(list(argv))` in-process, capturing exit code, stdout, and stderr."""
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    try:
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            code = cli.main(list(argv))
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
    return int(code), stdout_buf.getvalue(), stderr_buf.getvalue()


def _parse_agent_record(stdout: str) -> Dict[str, Any]:
    """Parse and schema-validate the terminal `aw.agent/v1` JSONL record from stdout."""
    lines = [line.strip() for line in stdout.splitlines() if line.strip()]
    assert lines, "expected JSONL agent output, got empty stdout"
    rec = json.loads(lines[-1])
    errs = agent_schema.validate_agent_record(rec)
    assert errs == [], f"agent record schema validation failed: {errs}\nrec={rec}"
    return rec


def _make_which(*present_binaries: str) -> Callable[[str], Optional[str]]:
    """Build an injected `which` callable reporting only `present_binaries` as installed."""
    present = set(present_binaries)

    def _which(binary: str) -> Optional[str]:
        if binary in present:
            return f"/usr/local/bin/{binary}"
        return None

    return _which


def _assert_all_provenance_valid(resolved: rp.ResolvedLaunch) -> None:
    """Every provenance entry in a resolved launch must belong to `PROVENANCE_VALUES`."""
    for key, val in resolved.provenance.items():
        assert (
            val in rp.PROVENANCE_VALUES
        ), f"provenance[{key!r}]={val!r} is outside PROVENANCE_VALUES"


class _IsolatedStoreTestCase(unittest.TestCase):
    """Test base isolating `XDG_CONFIG_HOME` and `NO_COLOR` to a temp directory."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self._old_xdg = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = str(self.base / "cfg")
        self._old_nocolor = os.environ.get("NO_COLOR")
        os.environ["NO_COLOR"] = "1"
        self.store_path = self.base / "cfg" / "agent-workflows" / "runner-profiles.json"

    def tearDown(self) -> None:
        if self._old_xdg is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = self._old_xdg
        if self._old_nocolor is None:
            os.environ.pop("NO_COLOR", None)
        else:
            os.environ["NO_COLOR"] = self._old_nocolor
        self._tmp.cleanup()

    def _seed_two_host_profiles(self) -> rp.ProfileConfig:
        cfg = rp.empty_config(source=self.store_path)
        cfg = rp.add_profile(
            cfg,
            "oc-fast",
            rp.LaunchProfile(runner="oc", model=_OC_FLASH, variant="high"),
        )
        cfg = rp.add_profile(
            cfg,
            "oc-rev",
            rp.LaunchProfile(runner="oc", model=_OC_SONNET, variant="medium"),
        )
        cfg = rp.add_profile(
            cfg,
            "agy-main",
            rp.LaunchProfile(runner="agy", model=_AGY_OPUS),
        )
        cfg = rp.add_profile(
            cfg,
            "agy-alt",
            rp.LaunchProfile(runner="agy", model=_AGY_GEM),
        )
        rp.save(cfg, self.store_path)
        return rp.load(self.store_path)


# ==================================================================================================
# (a) Schema, mutators, aliases, v1/v2 stability, schema v3 bump, remove_profile state bindings
# ==================================================================================================


class TestPerStateSchemaAndMutators(_IsolatedStoreTestCase):
    def test_state_bindings_round_trip_and_plan_alias_normalizes_to_graduate(
        self,
    ) -> None:
        cfg = self._seed_two_host_profiles()
        cfg = rp.set_state_profile(cfg, "plan", "agy-main")
        cfg = rp.set_state_profile(cfg, "review", "oc-rev")
        cfg = rp.set_state_profile(cfg, "execute", "oc-fast")
        cfg = rp.set_state_profile(cfg, "validate", "agy-alt")
        rp.save(cfg, self.store_path)

        raw = json.loads(self.store_path.read_text(encoding="utf-8"))
        self.assertEqual(raw["schema_version"], 3)
        self.assertEqual(
            raw["states"],
            {
                "execute": "oc-fast",
                "graduate": "agy-main",
                "review": "oc-rev",
                "validate": "agy-alt",
            },
        )
        self.assertNotIn("plan", raw["states"])

        loaded = rp.load(self.store_path)
        self.assertEqual(loaded.profile_for_state("plan"), "agy-main")
        self.assertEqual(loaded.profile_for_state("graduate"), "agy-main")
        self.assertEqual(loaded.profile_for_state("review"), "oc-rev")
        self.assertEqual(loaded.profile_for_state("execute"), "oc-fast")
        self.assertEqual(loaded.profile_for_state("validate"), "agy-alt")

        cleared = rp.clear_state_profile(loaded, "plan")
        self.assertIsNone(cleared.profile_for_state("graduate"))
        # Idempotent clear on already-unset state
        cleared_again = rp.clear_state_profile(cleared, "graduate")
        self.assertEqual(dict(cleared_again.states), dict(cleared.states))

    def test_refuses_unknown_state_stored_plan_key_and_dangling_reference(
        self,
    ) -> None:
        cfg = self._seed_two_host_profiles()

        with self.assertRaises(rp.ProfileSchemaError) as ctx:
            rp.validate_state_name("deploy")
        msg = str(ctx.exception)
        for name in rp.STATE_NAMES:
            self.assertIn(name, msg)

        with self.assertRaises(rp.ProfileSchemaError):
            rp.set_state_profile(cfg, "bogus", "oc-fast")
        with self.assertRaises(rp.ProfileSchemaError):
            rp.clear_state_profile(cfg, "bogus")

        # Stored 'plan' key must be refused with instruction to write 'graduate'
        stored_plan_doc = {
            "schema_version": 3,
            "states": {"plan": "oc-fast"},
            "profiles": {"oc-fast": {"runner": "oc", "model": _OC_FLASH}},
        }
        with self.assertRaises(rp.ProfileSchemaError) as ctx_plan:
            rp.from_document(stored_plan_doc)
        self.assertIn("graduate", str(ctx_plan.exception))

        # Dangling state reference in document
        dangling_doc = {
            "schema_version": 3,
            "states": {"review": "ghost"},
            "profiles": {"oc-fast": {"runner": "oc", "model": _OC_FLASH}},
        }
        with self.assertRaises(rp.ProfileSchemaError) as ctx_dangling:
            rp.from_document(dangling_doc)
        self.assertIn("ghost", str(ctx_dangling.exception))

        # Dangling profile in set_state_profile
        with self.assertRaises(rp.ProfileNotFoundError):
            rp.set_state_profile(cfg, "review", "ghost")

    def test_v1_and_v2_documents_keep_digest_and_set_state_bumps_to_v3(self) -> None:
        for version in (1, 2):
            doc = {
                "schema_version": version,
                "default_runner": "oc",
                "defaults": {"profiles": {"oc": "oc-fast"}},
                "profiles": {
                    "oc-fast": {"runner": "oc", "model": _OC_FLASH},
                },
            }
            path = self.base / f"store-v{version}.json"
            canonical_before = json.dumps(doc, indent=2, sort_keys=True) + "\n"
            path.write_text(canonical_before, encoding="utf-8")

            loaded = rp.load(path)
            self.assertEqual(loaded.schema_version, version)
            self.assertEqual(dict(loaded.states), {})
            # Omitting empty states keeps serialized bytes and digest identical
            self.assertEqual(rp.dumps(loaded), canonical_before)
            self.assertNotIn("states", loaded.to_document())

            # Mutating a non-state setting preserves the loaded version
            updated_default = rp.set_default_profile(loaded, "oc-fast")
            self.assertEqual(updated_default.schema_version, version)
            self.assertEqual(updated_default.digest, loaded.digest)

            # Adding a state binding MUST bump schema_version to 3
            with_state = rp.set_state_profile(loaded, "review", "oc-fast")
            self.assertEqual(with_state.schema_version, 3)
            rp.save(with_state, path)
            reloaded_raw = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(reloaded_raw["schema_version"], 3)
            self.assertEqual(reloaded_raw["states"], {"review": "oc-fast"})

            # An older aw (understanding only v1/v2) refuses with upgrade guidance
            with mock.patch.object(rp, "SUPPORTED_SCHEMA_VERSIONS", frozenset((1, 2))):
                with self.assertRaises(rp.ProfileSchemaError) as ctx_old:
                    rp.from_document(reloaded_raw)
            self.assertIn("unsupported schema_version 3", str(ctx_old.exception))
            self.assertIn("Upgrade aw", str(ctx_old.exception))

    def test_remove_profile_referenced_by_state_requires_explicit_decision(
        self,
    ) -> None:
        cfg = self._seed_two_host_profiles()
        cfg = rp.set_state_profile(cfg, "review", "oc-rev")
        cfg = rp.set_state_profile(cfg, "execute", "oc-rev")

        # Refuses without clear_default or replacement
        with self.assertRaises(rp.ProfileResolutionError) as ctx:
            rp.remove_profile(cfg, "oc-rev")
        self.assertIn("execute", str(ctx.exception))
        self.assertIn("review", str(ctx.exception))

        # Succeeds with clear_default=True
        cleared = rp.remove_profile(cfg, "oc-rev", clear_default=True)
        self.assertNotIn("oc-rev", cleared.profiles)
        self.assertEqual(dict(cleared.states), {})

        # Succeeds with cross-runner replacement for state-only bindings
        repointed = rp.remove_profile(cfg, "oc-rev", replacement="agy-main")
        self.assertNotIn("oc-rev", repointed.profiles)
        self.assertEqual(
            dict(repointed.states), {"execute": "agy-main", "review": "agy-main"}
        )

        # When ALSO a per-runner default, same-runner check still applies for the default
        both_cfg = rp.set_default_profile(cfg, "oc-rev")
        with self.assertRaises(rp.ProfileResolutionError):
            rp.remove_profile(both_cfg, "oc-rev", replacement="agy-main")
        ok_both = rp.remove_profile(both_cfg, "oc-rev", replacement="oc-fast")
        self.assertEqual(ok_both.default_profile_for("oc"), "oc-fast")
        self.assertEqual(
            dict(ok_both.states), {"execute": "oc-fast", "review": "oc-fast"}
        )


# ==================================================================================================
# (b) & (c) resolve_for_state precedence tiers, provenance, and PATH refusals
# ==================================================================================================


class TestResolveForStatePrecedence(_IsolatedStoreTestCase):
    def test_tier1_explicit_as_profile_and_host_agreement_and_disagreement(
        self,
    ) -> None:
        cfg = self._seed_two_host_profiles()
        cfg = rp.set_state_profile(cfg, "review", "agy-main")

        # --as alone ignores AW_HOST and states
        res = rp.resolve_for_state(
            cfg,
            "review",
            profile="oc-fast",
            env={"AW_HOST": "agy"},
            which=_make_which(),
        )
        self.assertEqual(res.runner, "oc")
        self.assertEqual(res.requested_profile, "oc-fast")
        self.assertEqual(res.applied_profile, "oc-fast")
        self.assertEqual(res.model, _OC_FLASH)
        self.assertEqual(res.provenance["runner"], rp.PROVENANCE_PROFILE)
        self.assertEqual(res.provenance["model"], rp.PROVENANCE_PROFILE)
        _assert_all_provenance_valid(res)

        # --as with agreeing --host sets runner provenance to explicit
        res_agree = rp.resolve_for_state(
            cfg,
            "review",
            host="opencode",
            profile="oc-fast",
            env={},
            which=_make_which(),
        )
        self.assertEqual(res_agree.runner, "oc")
        self.assertEqual(res_agree.requested_profile, "oc-fast")
        self.assertEqual(res_agree.provenance["runner"], rp.PROVENANCE_EXPLICIT)
        self.assertEqual(res_agree.provenance["model"], rp.PROVENANCE_PROFILE)
        _assert_all_provenance_valid(res_agree)

        # --as with disagreeing --host refuses
        with self.assertRaises(rp.ProfileResolutionError):
            rp.resolve_for_state(
                cfg,
                "review",
                host="agy",
                profile="oc-fast",
                env={},
                which=_make_which(),
            )

    def test_tier2_explicit_host_matching_and_non_matching_state_profile(self) -> None:
        cfg = self._seed_two_host_profiles()
        cfg = rp.set_default_profile(cfg, "oc-fast")
        cfg = rp.set_default_profile(cfg, "agy-alt")
        cfg = rp.set_state_profile(cfg, "review", "oc-rev")

        # --host oc matches state profile oc-rev -> state-profile field provenance
        res_match = rp.resolve_for_state(
            cfg,
            "review",
            host="oc",
            env={"AW_HOST": "agy"},
            which=_make_which(),
        )
        self.assertEqual(res_match.runner, "oc")
        self.assertEqual(res_match.requested_profile, "oc-rev")
        self.assertEqual(res_match.applied_profile, "oc-rev")
        self.assertEqual(res_match.model, _OC_SONNET)
        self.assertEqual(res_match.variant, "medium")
        self.assertEqual(res_match.provenance["runner"], rp.PROVENANCE_EXPLICIT)
        self.assertEqual(res_match.provenance["model"], rp.PROVENANCE_STATE_PROFILE)
        self.assertEqual(res_match.provenance["variant"], rp.PROVENANCE_STATE_PROFILE)
        _assert_all_provenance_valid(res_match)

        # Explicit model override stays explicit while state profile variant stays state-profile
        res_override = rp.resolve_for_state(
            cfg,
            "review",
            host="oc",
            model=_OC_FLASH,
            env={},
            which=_make_which(),
        )
        self.assertEqual(res_override.model, _OC_FLASH)
        self.assertEqual(res_override.provenance["model"], rp.PROVENANCE_EXPLICIT)
        self.assertEqual(
            res_override.provenance["variant"], rp.PROVENANCE_STATE_PROFILE
        )
        _assert_all_provenance_valid(res_override)

        # --host agy does NOT match oc-rev -> falls back to agy's per-runner default (agy-alt)
        res_nomatch = rp.resolve_for_state(
            cfg,
            "review",
            host="agy",
            env={},
            which=_make_which(),
        )
        self.assertEqual(res_nomatch.runner, "agy")
        self.assertIsNone(res_nomatch.requested_profile)
        self.assertEqual(res_nomatch.applied_profile, "agy-alt")
        self.assertEqual(res_nomatch.model, _AGY_GEM)
        self.assertEqual(res_nomatch.provenance["runner"], rp.PROVENANCE_EXPLICIT)
        self.assertEqual(res_nomatch.provenance["model"], rp.PROVENANCE_DEFAULT_PROFILE)
        _assert_all_provenance_valid(res_nomatch)

    def test_tier2_aw_host_aliases_empty_invalid_and_state_interaction(self) -> None:
        cfg = self._seed_two_host_profiles()
        cfg = rp.set_default_profile(cfg, "agy-alt")
        cfg = rp.set_state_profile(cfg, "review", "oc-rev")

        # AW_HOST=opencode matches oc-rev -> runner env-host, fields state-profile
        res_oc = rp.resolve_for_state(
            cfg,
            "review",
            env={"AW_HOST": "opencode"},
            which=_make_which(),
        )
        self.assertEqual(res_oc.runner, "oc")
        self.assertEqual(res_oc.requested_profile, "oc-rev")
        self.assertEqual(res_oc.provenance["runner"], rp.PROVENANCE_ENV_HOST)
        self.assertEqual(res_oc.provenance["model"], rp.PROVENANCE_STATE_PROFILE)
        _assert_all_provenance_valid(res_oc)

        # AW_HOST=antigravity does not match oc-rev -> uses agy default profile
        res_agy = rp.resolve_for_state(
            cfg,
            "review",
            env={"AW_HOST": "antigravity"},
            which=_make_which(),
        )
        self.assertEqual(res_agy.runner, "agy")
        self.assertIsNone(res_agy.requested_profile)
        self.assertEqual(res_agy.applied_profile, "agy-alt")
        self.assertEqual(res_agy.provenance["runner"], rp.PROVENANCE_ENV_HOST)
        self.assertEqual(res_agy.provenance["model"], rp.PROVENANCE_DEFAULT_PROFILE)
        _assert_all_provenance_valid(res_agy)

        # Empty AW_HOST counts as unset -> falls through to Tier 3 state profile
        res_empty = rp.resolve_for_state(
            cfg,
            "review",
            env={"AW_HOST": "   "},
            which=_make_which(),
        )
        self.assertEqual(res_empty.runner, "oc")
        self.assertEqual(res_empty.provenance["runner"], rp.PROVENANCE_STATE_PROFILE)
        _assert_all_provenance_valid(res_empty)

        # Invalid AW_HOST refuses naming AW_HOST rather than being ignored
        with self.assertRaises(rp.ProfileResolutionError) as ctx:
            rp.resolve_for_state(
                cfg,
                "review",
                env={"AW_HOST": "not-a-runner"},
                which=_make_which("opencode"),
            )
        self.assertIn("AW_HOST", str(ctx.exception))

    def test_tier3_state_profile_tier4_default_runner_and_tier5_path_fallback(
        self,
    ) -> None:
        cfg = self._seed_two_host_profiles()
        cfg = rp.set_default_profile(cfg, "oc-fast")
        cfg = rp.set_default_profile(cfg, "agy-alt")
        cfg = rp.set_state_profile(cfg, "graduate", "agy-main")

        # Tier 3: state profile (also via 'plan' alias)
        res_state = rp.resolve_for_state(
            cfg,
            "plan",
            env={},
            which=_make_which(),
        )
        self.assertEqual(res_state.runner, "agy")
        self.assertEqual(res_state.requested_profile, "agy-main")
        self.assertEqual(res_state.applied_profile, "agy-main")
        self.assertEqual(res_state.model, _AGY_OPUS)
        self.assertEqual(res_state.provenance["runner"], rp.PROVENANCE_STATE_PROFILE)
        self.assertEqual(res_state.provenance["model"], rp.PROVENANCE_STATE_PROFILE)
        _assert_all_provenance_valid(res_state)

        # Tier 4: default_runner when state is unset
        cfg_dr = rp.set_default_runner(cfg, "oc")
        res_dr = rp.resolve_for_state(
            cfg_dr,
            "execute",
            env={},
            which=_make_which("agy"),
        )
        self.assertEqual(res_dr.runner, "oc")
        self.assertIsNone(res_dr.requested_profile)
        self.assertEqual(res_dr.applied_profile, "oc-fast")
        self.assertEqual(res_dr.provenance["runner"], rp.PROVENANCE_DEFAULT_RUNNER)
        self.assertEqual(res_dr.provenance["model"], rp.PROVENANCE_DEFAULT_PROFILE)
        _assert_all_provenance_valid(res_dr)

        # Tier 5a: PATH fallback with opencode-only
        res_path_oc = rp.resolve_for_state(
            cfg,
            "execute",
            env={},
            which=_make_which("opencode"),
        )
        self.assertEqual(res_path_oc.runner, "oc")
        self.assertIsNone(res_path_oc.requested_profile)
        self.assertEqual(res_path_oc.applied_profile, "oc-fast")
        self.assertEqual(res_path_oc.provenance["runner"], rp.PROVENANCE_PATH_DETECTED)
        self.assertEqual(res_path_oc.provenance["model"], rp.PROVENANCE_DEFAULT_PROFILE)
        _assert_all_provenance_valid(res_path_oc)

        # Tier 5b: PATH fallback with agy-only
        res_path_agy = rp.resolve_for_state(
            cfg,
            "execute",
            env={},
            which=_make_which("agy"),
        )
        self.assertEqual(res_path_agy.runner, "agy")
        self.assertIsNone(res_path_agy.requested_profile)
        self.assertEqual(res_path_agy.applied_profile, "agy-alt")
        self.assertEqual(res_path_agy.provenance["runner"], rp.PROVENANCE_PATH_DETECTED)
        self.assertEqual(
            res_path_agy.provenance["model"], rp.PROVENANCE_DEFAULT_PROFILE
        )
        _assert_all_provenance_valid(res_path_agy)

    def test_path_refusal_when_both_or_neither_binary_present(self) -> None:
        cfg = self._seed_two_host_profiles()

        with self.assertRaises(rp.ProfileResolutionError) as ctx_both:
            rp.resolve_for_state(
                cfg,
                "execute",
                env={},
                which=_make_which("opencode", "agy"),
            )
        msg_both = str(ctx_both.exception)
        self.assertIn("multiple host binaries", msg_both)
        self.assertIn("aw profile default-runner", msg_both)
        self.assertIn("--host", msg_both)
        self.assertIn("AW_HOST", msg_both)
        self.assertIn("aw profile set-state", msg_both)

        with self.assertRaises(rp.ProfileResolutionError) as ctx_neither:
            rp.resolve_for_state(
                cfg,
                "execute",
                env={},
                which=_make_which(),
            )
        msg_neither = str(ctx_neither.exception)
        self.assertIn("neither host binary", msg_neither)
        self.assertIn("aw profile default-runner", msg_neither)
        self.assertIn("--host", msg_neither)
        self.assertIn("AW_HOST", msg_neither)
        self.assertIn("aw profile set-state", msg_neither)


# ==================================================================================================
# (d) run_dispatch.dispatch_for_state routing and refusals
# ==================================================================================================


class TestDispatchForState(_IsolatedStoreTestCase):
    def test_routes_oc_and_agy_without_duplicating_model_or_variant(self) -> None:
        cfg = self._seed_two_host_profiles()
        cfg = rp.set_default_profile(cfg, "oc-fast")
        cfg = rp.set_default_profile(cfg, "agy-alt")
        cfg = rp.set_state_profile(cfg, "review", "oc-rev")
        cfg = rp.set_state_profile(cfg, "graduate", "agy-main")
        rp.save(cfg, self.store_path)

        calls: List[Tuple[str, List[str]]] = []

        def _rec(host: str) -> Callable[[Sequence[str]], int]:
            def _adapter(argv: Sequence[str]) -> int:
                calls.append((host, list(argv)))
                return 0

            return _adapter

        patched_adapters = {"oc": _rec("oc"), "agy": _rec("agy")}

        with mock.patch.dict(
            run_dispatch.RUNNER_ADAPTERS, patched_adapters, clear=True
        ):
            # 1. State profile -> oc: forwards ["as", "oc-rev", *tail] without injecting --model/--variant
            rc = run_dispatch.dispatch_for_state(
                "review",
                ["38xan-quv61", "--action", "review"],
                env={},
                which=_make_which(),
            )
            self.assertEqual(rc, 0)
            self.assertEqual(
                calls[-1], ("oc", ["as", "oc-rev", "38xan-quv61", "--action", "review"])
            )
            self.assertNotIn("--model", calls[-1][1])
            self.assertNotIn("--variant", calls[-1][1])

            # 2. State profile ('plan' alias) -> agy: forwards ["as", "agy-main", *tail]
            rc = run_dispatch.dispatch_for_state(
                "plan", ["73zeb-gar31", "--action", "plan"], env={}, which=_make_which()
            )
            self.assertEqual(rc, 0)
            self.assertEqual(
                calls[-1],
                ("agy", ["as", "agy-main", "73zeb-gar31", "--action", "plan"]),
            )
            self.assertNotIn("--model", calls[-1][1])

            # 3. Explicit --as -> forwards ["as", <profile>, *tail] verbatim
            rc = run_dispatch.dispatch_for_state(
                "execute",
                ["38xan-quv61", "--variant", "max"],
                profile="oc-fast",
                env={},
                which=_make_which(),
            )
            self.assertEqual(rc, 0)
            self.assertEqual(
                calls[-1], ("oc", ["as", "oc-fast", "38xan-quv61", "--variant", "max"])
            )
            self.assertEqual(calls[-1][1].count("--variant"), 1)
            self.assertNotIn("--model", calls[-1][1])

            # 4. Per-runner default only (no state profile for execute, PATH detects agy) -> tail unchanged
            rc = run_dispatch.dispatch_for_state(
                "execute",
                ["38xan-quv61"],
                env={},
                which=_make_which("agy"),
            )
            self.assertEqual(rc, 0)
            self.assertEqual(calls[-1], ("agy", ["38xan-quv61"]))
            self.assertNotIn("as", calls[-1][1])
            self.assertNotIn("--model", calls[-1][1])

            # 5. --host overrides state profile on another host -> tail unchanged (per-runner default)
            rc = run_dispatch.dispatch_for_state(
                "review",
                ["38xan-quv61"],
                host="agy",
                env={},
                which=_make_which(),
            )
            self.assertEqual(rc, 0)
            self.assertEqual(calls[-1], ("agy", ["38xan-quv61"]))

    def test_missing_adapter_and_path_ambiguity_return_exit_2(self) -> None:
        cfg = self._seed_two_host_profiles()
        rp.save(cfg, self.store_path)

        # Runner omitted from RUNNER_ADAPTERS -> exit 2 with "no dispatch adapter"
        stderr_buf = io.StringIO()
        with mock.patch.dict(
            run_dispatch.RUNNER_ADAPTERS,
            {"oc": lambda argv: 0},
            clear=True,
        ):
            with redirect_stderr(stderr_buf):
                rc = run_dispatch.dispatch_for_state(
                    "execute",
                    ["38xan-quv61"],
                    host="agy",
                    env={},
                    which=_make_which(),
                )
        self.assertEqual(rc, 2)
        self.assertIn("no dispatch adapter", stderr_buf.getvalue())

        # Both binaries on PATH -> exit 2 with remediation message
        stderr_both = io.StringIO()
        with redirect_stderr(stderr_both):
            rc_both = run_dispatch.dispatch_for_state(
                "execute",
                ["38xan-quv61"],
                env={},
                which=_make_which("opencode", "agy"),
            )
        self.assertEqual(rc_both, 2)
        self.assertIn("aw profile default-runner", stderr_both.getvalue())
        self.assertIn("--host", stderr_both.getvalue())

        # Neither binary on PATH -> exit 2 with remediation message
        stderr_none = io.StringIO()
        with redirect_stderr(stderr_none):
            rc_none = run_dispatch.dispatch_for_state(
                "execute",
                ["38xan-quv61"],
                env={},
                which=_make_which(),
            )
        self.assertEqual(rc_none, 2)
        self.assertIn("aw profile default-runner", stderr_none.getvalue())
        self.assertIn("--host", stderr_none.getvalue())


# ==================================================================================================
# (e) Host-neutral `aw profile` CLI verbs and `--agent` output records
# ==================================================================================================


class TestHostNeutralProfileCli(_IsolatedStoreTestCase):
    def test_add_show_list_default_default_runner_state_and_remove_cli(self) -> None:
        # 1. Missing --host on `aw profile add` refuses exit 2 with valid aw.agent/v1 record
        rc, out, _ = _run_cli(
            ["profile", "add", "gem", "--model", _OC_FLASH, "--yes", "--agent"]
        )
        self.assertEqual(rc, 2)
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile add")
        self.assertEqual(rec["outcome"], "cannot-run")
        self.assertEqual(rec["exit"], 2)

        # Invalid --host also refuses exit 2 with valid agent record
        rc, out, _ = _run_cli(
            [
                "profile",
                "add",
                "gem",
                "--host",
                "unknown-host",
                "--model",
                _OC_FLASH,
                "--yes",
                "--agent",
            ]
        )
        self.assertEqual(rc, 2)
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile add")
        self.assertEqual(rec["exit"], 2)

        # 2. Add oc and agy profiles via `aw profile add --host`
        rc, out, err = _run_cli(
            [
                "profile",
                "add",
                "gem",
                "--host",
                "oc",
                "--model",
                _OC_FLASH,
                "--variant",
                "high",
                "--set-default",
                "--yes",
                "--agent",
            ]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile add")
        self.assertEqual(rec["outcome"], "ok")
        self.assertEqual(rec["exit"], 0)

        rc, out, err = _run_cli(
            [
                "profile",
                "add",
                "opus",
                "--host",
                "agy",
                "--model",
                _AGY_OPUS,
                "--yes",
                "--agent",
            ]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile add")
        self.assertEqual(rec["outcome"], "ok")
        self.assertEqual(rec["exit"], 0)

        # 3. `aw profile show` works for BOTH oc and agy profiles with accurate is_default
        rc, out, err = _run_cli(["profile", "show", "gem", "--agent"])
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile show")
        self.assertEqual(rec["outcome"], "clean")

        rc, out, err = _run_cli(["profile", "show", "gem", "--json"])
        self.assertEqual(rc, 0, f"stderr={err}")
        payload = json.loads(out)
        self.assertEqual(payload["command"], "profile show")
        self.assertEqual(payload["data"]["profile"]["runner"], "oc")
        self.assertTrue(payload["data"]["profile"]["is_default"])

        rc, out, err = _run_cli(["profile", "show", "opus", "--json"])
        self.assertEqual(rc, 0, f"stderr={err}")
        payload = json.loads(out)
        self.assertEqual(payload["command"], "profile show")
        self.assertEqual(payload["data"]["profile"]["runner"], "agy")
        self.assertFalse(payload["data"]["profile"]["is_default"])

        # 4. `aw profile default` sets agy default, refuses disagreeing --host, clears with --host
        rc, out, _ = _run_cli(["profile", "default", "opus", "--host", "oc", "--agent"])
        self.assertEqual(rc, 2)
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile default")
        self.assertEqual(rec["outcome"], "cannot-run")

        rc, out, err = _run_cli(["profile", "default", "opus", "--agent"])
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile default")
        self.assertEqual(rec["outcome"], "ok")

        rc, out, _ = _run_cli(["profile", "show", "opus", "--json"])
        self.assertEqual(rc, 0)
        self.assertTrue(json.loads(out)["data"]["profile"]["is_default"])

        # --clear without --host refuses exit 2
        rc, out, _ = _run_cli(["profile", "default", "--clear", "--agent"])
        self.assertEqual(rc, 2)
        self.assertEqual(_parse_agent_record(out)["cmd"], "profile default")

        # --clear --host agy succeeds
        rc, out, err = _run_cli(
            ["profile", "default", "--clear", "--host", "agy", "--json"]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        payload = json.loads(out)
        self.assertEqual(payload["command"], "profile default")
        self.assertIsNone(payload["data"]["default_profile"])
        self.assertIsNone(rp.load(self.store_path).default_profile_for("agy"))

        # 5. `aw profile default-runner` set, --clear, and missing/both refusal
        rc, out, _ = _run_cli(["profile", "default-runner", "--agent"])
        self.assertEqual(rc, 2)
        self.assertEqual(_parse_agent_record(out)["cmd"], "profile default-runner")

        rc, out, _ = _run_cli(["profile", "default-runner", "oc", "--clear", "--agent"])
        self.assertEqual(rc, 2)
        self.assertEqual(_parse_agent_record(out)["cmd"], "profile default-runner")

        rc, out, err = _run_cli(["profile", "default-runner", "opencode", "--agent"])
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile default-runner")
        self.assertEqual(rec["outcome"], "ok")
        self.assertEqual(rp.load(self.store_path).default_runner, "oc")

        # 6. `aw profile set-state` (including 'plan' alias -> 'graduate') and `clear-state`
        rc, out, err = _run_cli(["profile", "set-state", "plan", "opus", "--agent"])
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile set-state")
        self.assertEqual(rec["outcome"], "ok")
        self.assertEqual(dict(rp.load(self.store_path).states), {"graduate": "opus"})

        rc, out, err = _run_cli(["profile", "set-state", "review", "gem", "--json"])
        self.assertEqual(rc, 0, f"stderr={err}")
        payload = json.loads(out)
        self.assertEqual(payload["command"], "profile set-state")
        self.assertEqual(
            payload["data"]["states"], {"graduate": "opus", "review": "gem"}
        )

        # Unknown state refuses exit 2
        rc, out, _ = _run_cli(["profile", "set-state", "deploy", "gem", "--agent"])
        self.assertEqual(rc, 2)
        self.assertEqual(_parse_agent_record(out)["cmd"], "profile set-state")

        # 7. `aw profile list` shows BOTH runners, default_profiles, default_runner, and states
        rc, out, err = _run_cli(["profile", "list", "--agent"])
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile list")
        self.assertEqual(rec["outcome"], "clean")

        rc, out, err = _run_cli(["profile", "list", "--json"])
        self.assertEqual(rc, 0, f"stderr={err}")
        payload = json.loads(out)
        self.assertEqual(payload["command"], "profile list")
        self.assertEqual(payload["data"]["count"], 2)
        self.assertEqual(
            {p["name"]: p["runner"] for p in payload["data"]["profiles"]},
            {"gem": "oc", "opus": "agy"},
        )
        self.assertEqual(payload["data"]["default_profiles"], {"oc": "gem"})
        self.assertEqual(payload["data"]["default_runner"], "oc")
        self.assertEqual(
            payload["data"]["states"], {"graduate": "opus", "review": "gem"}
        )

        # Human `aw profile list` includes runner column, default_runner, and state bindings
        rc, human_out, err = _run_cli(["profile", "list"])
        self.assertEqual(rc, 0, f"stderr={err}")
        self.assertIn("RUNNER", human_out)
        self.assertIn("gem", human_out)
        self.assertIn("opus", human_out)
        self.assertIn("default_runner: oc", human_out)
        self.assertIn("graduate -> opus (agy)", human_out)
        self.assertIn("review -> gem (oc)", human_out)

        # 8. `aw profile remove` of state-referenced profile refuses without decision, succeeds with both
        rc, out, _ = _run_cli(["profile", "remove", "opus", "--yes", "--agent"])
        self.assertEqual(rc, 2)
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile remove")
        self.assertEqual(rec["outcome"], "cannot-run")

        # Repoint state binding with --replacement
        rc, out, err = _run_cli(
            [
                "profile",
                "remove",
                "opus",
                "--replacement",
                "gem",
                "--yes",
                "--agent",
            ]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile remove")
        self.assertEqual(rec["outcome"], "ok")
        self.assertEqual(
            dict(rp.load(self.store_path).states), {"graduate": "gem", "review": "gem"}
        )

        # Clear state binding via `aw profile clear-state plan`
        rc, out, err = _run_cli(["profile", "clear-state", "plan", "--agent"])
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile clear-state")
        self.assertEqual(rec["outcome"], "ok")
        self.assertEqual(dict(rp.load(self.store_path).states), {"review": "gem"})

        # Remove remaining profile (both default and state-bound) with --clear-default
        rc, out, err = _run_cli(
            ["profile", "remove", "gem", "--clear-default", "--yes", "--agent"]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile remove")
        self.assertEqual(rec["outcome"], "ok")
        loaded = rp.load(self.store_path)
        self.assertEqual(dict(loaded.states), {})
        self.assertEqual(dict(loaded.profiles), {})

        # Clear default-runner
        rc, out, err = _run_cli(["profile", "default-runner", "--clear", "--agent"])
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile default-runner")
        self.assertEqual(rec["outcome"], "ok")
        self.assertIsNone(rp.load(self.store_path).default_runner)


class TestProfileRoleVerbs(_IsolatedStoreTestCase):
    """Behavioral tests for `aw profile set-role`, `clear-role`, list display, and v3 bump."""

    def test_set_role_bumps_v1_and_v2_to_v3_and_clear_preserves_version(self) -> None:
        for version in (1, 2):
            doc = {
                "schema_version": version,
                "default_runner": "oc",
                "defaults": {"profiles": {"oc": "oc-fast"}},
                "profiles": {
                    "oc-fast": {"runner": "oc", "model": _OC_FLASH},
                },
            }
            self.store_path.parent.mkdir(parents=True, exist_ok=True)
            canonical_before = json.dumps(doc, indent=2, sort_keys=True) + "\n"
            self.store_path.write_text(canonical_before, encoding="utf-8")

            loaded = rp.load(self.store_path)
            self.assertEqual(loaded.schema_version, version)

            # Clearing a role with None preserves cfg.schema_version.
            cleared_unset = rp.set_role(loaded, "verify", None)
            self.assertEqual(cleared_unset.schema_version, version)
            doc_with_role = dict(doc, roles={"verify": "oc-fast"})
            loaded_with_role = rp.from_document(doc_with_role)
            self.assertEqual(loaded_with_role.schema_version, version)
            cleared_existing = rp.set_role(loaded_with_role, "verify", None)
            self.assertEqual(cleared_existing.schema_version, version)
            self.assertEqual(dict(cleared_existing.roles), {})

            # Setting a role via CLI bumps schema_version to 3 on disk.
            rc, out, err = _run_cli(["profile", "set-role", "verify", "oc-fast"])
            self.assertEqual(rc, 0, f"stderr={err}")
            self.assertIn("role 'verify' now uses profile 'oc-fast' (oc).", out)
            reloaded_raw = json.loads(self.store_path.read_text(encoding="utf-8"))
            self.assertEqual(reloaded_raw["schema_version"], 3)
            self.assertEqual(reloaded_raw["roles"], {"verify": "oc-fast"})

            # An older aw understanding only v1/v2 refuses with upgrade guidance.
            with mock.patch.object(rp, "SUPPORTED_SCHEMA_VERSIONS", frozenset((1, 2))):
                with self.assertRaises(rp.ProfileSchemaError) as ctx_old:
                    rp.from_document(reloaded_raw)
            self.assertIn("unsupported schema_version 3", str(ctx_old.exception))
            self.assertIn("Upgrade aw", str(ctx_old.exception))

    def test_set_role_clear_role_and_list_across_output_modes(self) -> None:
        self._seed_two_host_profiles()

        # 1. Human mode set-role
        rc, out, err = _run_cli(["profile", "set-role", "verify", "oc-fast"])
        self.assertEqual(rc, 0, f"stderr={err}")
        self.assertIn("role 'verify' now uses profile 'oc-fast' (oc).", out)
        self.assertEqual(dict(rp.load(self.store_path).roles), {"verify": "oc-fast"})

        # 2. JSON mode set-role
        rc, out, err = _run_cli(
            ["profile", "set-role", "write-prose", "agy-main", "--json"]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        payload = json.loads(out)
        self.assertEqual(payload["command"], "profile set-role")
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["data"]["role"], "write-prose")
        self.assertEqual(payload["data"]["profile"], "agy-main")
        self.assertEqual(payload["data"]["runner"], "agy")
        self.assertEqual(
            payload["data"]["roles"],
            {"verify": "oc-fast", "write-prose": "agy-main"},
        )
        self.assertTrue(payload["data"]["store"])

        # 3. Agent mode set-role
        rc, out, err = _run_cli(
            ["profile", "set-role", "write-code", "oc-rev", "--agent"]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile set-role")
        self.assertEqual(rec["outcome"], "ok")
        self.assertEqual(rec["exit"], 0)

        # 4. `aw profile list` reports role bindings in human, --json, and clean --agent envelope
        rc, human_out, err = _run_cli(["profile", "list"])
        self.assertEqual(rc, 0, f"stderr={err}")
        self.assertIn("role bindings:", human_out)
        self.assertIn("  verify -> oc-fast (oc)", human_out)
        self.assertIn("  write-code -> oc-rev (oc)", human_out)
        self.assertIn("  write-prose -> agy-main (agy)", human_out)

        rc, json_out, err = _run_cli(["profile", "list", "--json"])
        self.assertEqual(rc, 0, f"stderr={err}")
        list_payload = json.loads(json_out)
        self.assertEqual(list_payload["command"], "profile list")
        self.assertEqual(
            list_payload["data"]["roles"],
            {"verify": "oc-fast", "write-code": "oc-rev", "write-prose": "agy-main"},
        )

        rc, agent_out, err = _run_cli(["profile", "list", "--agent"])
        self.assertEqual(rc, 0, f"stderr={err}")
        list_rec = _parse_agent_record(agent_out)
        self.assertEqual(list_rec["cmd"], "profile list")
        self.assertEqual(list_rec["outcome"], "clean")
        self.assertEqual(list_rec["exit"], 0)

        # 5. `aw profile clear-role` removes binding and is idempotent across modes
        rc, out, err = _run_cli(["profile", "clear-role", "write-prose"])
        self.assertEqual(rc, 0, f"stderr={err}")
        self.assertIn("cleared role binding for 'write-prose'.", out)
        self.assertEqual(
            dict(rp.load(self.store_path).roles),
            {"verify": "oc-fast", "write-code": "oc-rev"},
        )

        # Idempotent clear on already-cleared role in --json mode
        rc, out, err = _run_cli(["profile", "clear-role", "write-prose", "--json"])
        self.assertEqual(rc, 0, f"stderr={err}")
        clear_payload = json.loads(out)
        self.assertEqual(clear_payload["command"], "profile clear-role")
        self.assertEqual(clear_payload["status"], "ok")
        self.assertEqual(clear_payload["data"]["role"], "write-prose")
        self.assertEqual(
            clear_payload["data"]["roles"],
            {"verify": "oc-fast", "write-code": "oc-rev"},
        )

        # Agent mode clear-role
        rc, out, err = _run_cli(["profile", "clear-role", "write-code", "--agent"])
        self.assertEqual(rc, 0, f"stderr={err}")
        clear_rec = _parse_agent_record(out)
        self.assertEqual(clear_rec["cmd"], "profile clear-role")
        self.assertEqual(clear_rec["outcome"], "ok")
        self.assertEqual(clear_rec["exit"], 0)

        # Clear remaining role and verify `role bindings:` disappears from human output
        rc, _, err = _run_cli(["profile", "clear-role", "verify"])
        self.assertEqual(rc, 0, f"stderr={err}")
        rc, human_empty, err = _run_cli(["profile", "list"])
        self.assertEqual(rc, 0, f"stderr={err}")
        self.assertNotIn("role bindings:", human_empty)
        rc, json_empty, err = _run_cli(["profile", "list", "--json"])
        self.assertEqual(rc, 0, f"stderr={err}")
        self.assertEqual(json.loads(json_empty)["data"]["roles"], {})

    def test_set_role_and_clear_role_refusals_leave_store_unchanged(self) -> None:
        self._seed_two_host_profiles()
        bytes_before = self.store_path.read_bytes()

        # Unknown role on set-role (human, --json, --agent) names every role in ROLE_NAMES
        rc, out, err = _run_cli(["profile", "set-role", "bogus-role", "oc-fast"])
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        for known_role in rp.ROLE_NAMES:
            self.assertIn(known_role, err)
        self.assertEqual(self.store_path.read_bytes(), bytes_before)

        rc, out, _ = _run_cli(
            ["profile", "set-role", "bogus-role", "oc-fast", "--json"]
        )
        self.assertEqual(rc, 2)
        payload = json.loads(out)
        self.assertEqual(payload["status"], "cannot-run")
        self.assertEqual(payload["exit_code"], 2)
        for known_role in rp.ROLE_NAMES:
            self.assertIn(known_role, payload["summary"])
        self.assertEqual(self.store_path.read_bytes(), bytes_before)

        rc, out, _ = _run_cli(
            ["profile", "set-role", "bogus-role", "oc-fast", "--agent"]
        )
        self.assertEqual(rc, 2)
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile set-role")
        self.assertEqual(rec["outcome"], "cannot-run")
        self.assertEqual(rec["exit"], 2)
        self.assertEqual(self.store_path.read_bytes(), bytes_before)

        # Dangling profile on set-role (human, --json, --agent) leaves disk bytes unchanged
        rc, out, err = _run_cli(["profile", "set-role", "verify", "ghost"])
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("ghost", err)
        self.assertEqual(self.store_path.read_bytes(), bytes_before)

        rc, out, _ = _run_cli(["profile", "set-role", "verify", "ghost", "--agent"])
        self.assertEqual(rc, 2)
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile set-role")
        self.assertEqual(rec["outcome"], "cannot-run")
        self.assertEqual(rec["exit"], 2)
        self.assertEqual(self.store_path.read_bytes(), bytes_before)

        # Unknown role on clear-role (human, --agent) names ROLE_NAMES and leaves disk bytes unchanged
        rc, out, err = _run_cli(["profile", "clear-role", "bogus-role"])
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        for known_role in rp.ROLE_NAMES:
            self.assertIn(known_role, err)
        self.assertEqual(self.store_path.read_bytes(), bytes_before)

        rc, out, _ = _run_cli(["profile", "clear-role", "bogus-role", "--agent"])
        self.assertEqual(rc, 2)
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile clear-role")
        self.assertEqual(rec["outcome"], "cannot-run")
        self.assertEqual(rec["exit"], 2)
        self.assertEqual(self.store_path.read_bytes(), bytes_before)


class TestAgyRealAdapterDispatch(_IsolatedStoreTestCase):
    """End-to-end routing through the real `_dispatch_agy` adapter into `agy_runipd.main`."""

    def _make_plan_repo(self, root: Path, id6: str = "agyd01") -> Path:
        from tests.record_builder import RecordBuilder
        from tests.repo_template import copy_template_repo

        repo = copy_template_repo(root / "repo")
        RecordBuilder(repo).plan(
            id6=id6,
            set_name="demo",
            order=1,
            slug="agy-dispatch-demo",
            status="approved",
            approval="2026-08-24, human",
            readiness="go-pending-approval",
            title="IPD: Agy dispatch demo",
            scope_paths="src/demo.py",
        )
        return repo

    def test_dispatch_for_state_and_run_as_preserve_model_and_validate_on_agy(
        self,
    ) -> None:
        cfg = rp.ProfileConfig()
        cfg = rp.add_profile(
            cfg,
            "agy-fast",
            rp.LaunchProfile(
                runner="agy",
                model="gemini-3-flash-preview",
                validate=False,
            ),
        )
        cfg = rp.set_state_profile(cfg, "execute", "agy-fast")
        rp.save(cfg, self.store_path)

        with tempfile.TemporaryDirectory() as td:
            repo = self._make_plan_repo(Path(td), id6="agyd01")
            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with redirect_stdout(out_buf), redirect_stderr(err_buf):
                rc_state = run_dispatch.dispatch_for_state(
                    "execute",
                    ["agyd01", "--repo", str(repo), "--prepare-only"],
                    env={},
                    which=_make_which(),
                )
            self.assertEqual(
                rc_state, 0, f"stdout={out_buf.getvalue()} stderr={err_buf.getvalue()}"
            )

            runs_dir = repo / ".aw" / "records" / "runs"
            run_dirs = sorted(
                p
                for p in runs_dir.iterdir()
                if p.is_dir() and p.name.startswith("run-")
            )
            self.assertEqual(len(run_dirs), 1)
            state1 = json.loads(
                (run_dirs[0] / "state.json").read_text(encoding="utf-8")
            )
            self.assertEqual(state1["options"]["model"], "gemini-3-flash-preview")
            self.assertIs(state1["options"]["no_verify"], True)
            self.assertNotIn("launch_profile", state1["options"])

            out_buf2 = io.StringIO()
            err_buf2 = io.StringIO()
            with redirect_stdout(out_buf2), redirect_stderr(err_buf2):
                rc_as = run_dispatch.dispatch(
                    "as",
                    ["agy-fast", "agyd01", "--repo", str(repo), "--prepare-only"],
                )
            self.assertEqual(
                rc_as, 0, f"stdout={out_buf2.getvalue()} stderr={err_buf2.getvalue()}"
            )
            run_dirs2 = sorted(
                p
                for p in runs_dir.iterdir()
                if p.is_dir() and p.name.startswith("run-")
            )
            self.assertEqual(len(run_dirs2), 2)
            newest = [p for p in run_dirs2 if p != run_dirs[0]][0]
            state2 = json.loads((newest / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state2["options"]["model"], "gemini-3-flash-preview")
            self.assertIs(state2["options"]["no_verify"], True)
            self.assertNotIn("launch_profile", state2["options"])


class TestProfileAddRemoveDirectAndDryRunUX(_IsolatedStoreTestCase):
    """Direct flag execution without mandatory --yes, --dry-run preview, and interactive --model."""

    def test_replace_across_hosts_and_set_default_without_yes(self) -> None:
        # Seed an oc profile named 'gem' (not oc's default)
        rc, out, err = _run_cli(
            [
                "profile",
                "add",
                "gem",
                "--host",
                "oc",
                "--model",
                _OC_FLASH,
                "--variant",
                "high",
            ]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        loaded = rp.load(self.store_path)
        self.assertEqual(loaded.profiles["gem"].runner, "oc")
        self.assertEqual(loaded.profiles["gem"].variant, "high")

        # Dry-run replacing 'gem' onto agy previews without mutating the store
        orig_bytes = self.store_path.read_bytes()
        rc, out, err = _run_cli(
            [
                "profile",
                "add",
                "gem",
                "--host",
                "agy",
                "--model",
                _AGY_GEM,
                "--replace",
                "--set-default",
                "--dry-run",
            ]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        self.assertIn("Dry run: nothing was written.", out)
        self.assertIn("Would set 'gem' as the default Antigravity profile.", out)
        self.assertEqual(self.store_path.read_bytes(), orig_bytes)

        # Same dry-run in --agent mode emits a schema-valid preview record with applied=False
        rc, out, err = _run_cli(
            [
                "profile",
                "add",
                "gem",
                "--host",
                "agy",
                "--model",
                _AGY_GEM,
                "--replace",
                "--set-default",
                "--dry-run",
                "--agent",
            ]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile add")
        self.assertEqual(rec["outcome"], "preview")
        self.assertIs(rec.get("applied"), False)
        self.assertEqual(self.store_path.read_bytes(), orig_bytes)

        # Executing without --yes applies the cross-host replacement and sets agy default
        rc, out, err = _run_cli(
            [
                "profile",
                "add",
                "gem",
                "--host",
                "agy",
                "--model",
                _AGY_GEM,
                "--replace",
                "--set-default",
            ]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        updated = rp.load(self.store_path)
        self.assertEqual(updated.profiles["gem"].runner, "agy")
        self.assertEqual(updated.profiles["gem"].model, _AGY_GEM)
        self.assertIsNone(updated.profiles["gem"].variant)
        self.assertEqual(updated.default_profile_for("agy"), "gem")

        # Dry-run without --replace still refuses an existing profile (exit 2)
        rc, out, err = _run_cli(
            [
                "profile",
                "add",
                "gem",
                "--host",
                "agy",
                "--model",
                _AGY_OPUS,
                "--dry-run",
            ]
        )
        self.assertEqual(rc, 2)
        self.assertIn("already exists", err)

    def test_interactive_tty_with_model_and_missing_name_prompts_instead_of_refusing(
        self,
    ) -> None:
        from agent_workflows import term as term_mod

        with (
            mock.patch.object(term_mod, "is_interactive", return_value=True),
            mock.patch("builtins.input", return_value="gem") as mock_input,
        ):
            rc, out, err = _run_cli(
                [
                    "profile",
                    "add",
                    "--host",
                    "agy",
                    "--model",
                    _AGY_GEM,
                    "--set-default",
                ]
            )
        self.assertEqual(rc, 0, f"stdout={out} stderr={err}")
        self.assertTrue(mock_input.called)
        loaded = rp.load(self.store_path)
        self.assertEqual(loaded.profiles["gem"].runner, "agy")
        self.assertEqual(loaded.profiles["gem"].model, _AGY_GEM)
        self.assertEqual(loaded.default_profile_for("agy"), "gem")

        # Non-TTY with --model and no NAME still refuses cleanly (exit 2)
        with mock.patch.object(term_mod, "is_interactive", return_value=False):
            rc, out, err = _run_cli(
                ["profile", "add", "--host", "agy", "--model", _AGY_OPUS]
            )
        self.assertEqual(rc, 2)
        self.assertIn("NAME is required", err)

    def test_remove_without_yes_and_dry_run_preview(self) -> None:
        self._seed_two_host_profiles()
        orig_bytes = self.store_path.read_bytes()

        # Dry-run remove previews in human and --agent modes without writing
        rc, out, err = _run_cli(["profile", "remove", "agy-alt", "--dry-run"])
        self.assertEqual(rc, 0, f"stderr={err}")
        self.assertIn("Dry run: would remove profile 'agy-alt'.", out)
        self.assertEqual(self.store_path.read_bytes(), orig_bytes)

        rc, out, err = _run_cli(
            ["profile", "remove", "agy-alt", "--dry-run", "--agent"]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        rec = _parse_agent_record(out)
        self.assertEqual(rec["cmd"], "profile remove")
        self.assertEqual(rec["outcome"], "preview")
        self.assertIs(rec.get("applied"), False)
        self.assertEqual(self.store_path.read_bytes(), orig_bytes)

        # Direct remove without --yes removes unreferenced profile
        rc, out, err = _run_cli(["profile", "remove", "agy-alt"])
        self.assertEqual(rc, 0, f"stderr={err}")
        self.assertNotIn("agy-alt", rp.load(self.store_path).profiles)

        # Compatibility: --yes is still accepted as a no-op on both add and remove
        rc, out, err = _run_cli(
            ["oc", "profile", "add", "compat", "--model", _OC_FLASH, "--yes"]
        )
        self.assertEqual(rc, 0, f"stderr={err}")
        rc, out, err = _run_cli(["oc", "profile", "remove", "compat", "--yes"])
        self.assertEqual(rc, 0, f"stderr={err}")
        self.assertNotIn("compat", rp.load(self.store_path).profiles)


class TestActionStateProfileAndLiveStatuslineModel(_IsolatedStoreTestCase):
    """Direct host `--action plan` honors matching state profile and agy init updates live Statusline."""

    def test_state_profile_for_action_and_direct_agy_plan_resolution(self) -> None:
        from agent_workflows import agy_models
        from agent_workflows.runners import agy as agy_runner
        from tests.record_builder import RecordBuilder
        from tests.repo_template import copy_template_repo

        cfg = self._seed_two_host_profiles()
        cfg = rp.set_state_profile(cfg, "graduate", "agy-alt")
        rp.save(cfg, self.store_path)

        # Helper maps 'plan' -> 'graduate' only for matching runner
        self.assertEqual(rp.state_profile_for_action(cfg, "agy", "plan"), "agy-alt")
        self.assertIsNone(rp.state_profile_for_action(cfg, "oc", "plan"))
        self.assertIsNone(rp.state_profile_for_action(cfg, "agy", None))

        with tempfile.TemporaryDirectory() as td:
            repo = copy_template_repo(Path(td) / "repo")
            RecordBuilder(repo).backlog(
                id6="bkl001",
                set_name="pubrun",
                slug="demo-backlog",
                status="open",
                title="Backlog: Demo backlog item",
            )
            with mock.patch.object(
                agy_models,
                "resolve_agy_default_model",
                return_value=(None, "host-default"),
            ):
                out_buf = io.StringIO()
                err_buf = io.StringIO()
                with redirect_stdout(out_buf), redirect_stderr(err_buf):
                    rc = agy_runner.main(
                        [
                            "--repo",
                            str(repo),
                            "--action",
                            "plan",
                            "--prepare-only",
                            "bkl001",
                        ]
                    )
            self.assertEqual(
                rc, 0, f"stdout={out_buf.getvalue()} stderr={err_buf.getvalue()}"
            )
            runs_dir = repo / ".aw" / "records" / "runs"
            run_dirs = sorted(
                p
                for p in runs_dir.iterdir()
                if p.is_dir() and p.name.startswith("run-")
            )
            self.assertEqual(len(run_dirs), 1)
            st = json.loads((run_dirs[0] / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(st["options"]["model"], _AGY_GEM)
            self.assertEqual(st["options"]["explicit_model"], _AGY_GEM)

            # Direct `aw agy run <backlog-id6>` WITHOUT `--action plan` ALSO infers the graduate state profile
            with mock.patch.object(
                agy_models,
                "resolve_agy_default_model",
                return_value=(None, "host-default"),
            ):
                out_buf_inf = io.StringIO()
                err_buf_inf = io.StringIO()
                with redirect_stdout(out_buf_inf), redirect_stderr(err_buf_inf):
                    rc_inf = agy_runner.main(
                        [
                            "--repo",
                            str(repo),
                            "--prepare-only",
                            "bkl001",
                        ]
                    )
            self.assertEqual(
                rc_inf,
                0,
                f"stdout={out_buf_inf.getvalue()} stderr={err_buf_inf.getvalue()}",
            )
            run_dirs_inf = sorted(
                p
                for p in runs_dir.iterdir()
                if p.is_dir() and p.name.startswith("run-")
            )
            newest_inf = [p for p in run_dirs_inf if p not in run_dirs][0]
            st_inf = json.loads((newest_inf / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(st_inf["options"]["model"], _AGY_GEM)
            self.assertEqual(st_inf["options"]["explicit_model"], _AGY_GEM)

            # Rebind graduate state to an oc profile: direct `aw agy run --action plan` ignores it
            cfg2 = rp.set_state_profile(cfg, "graduate", "oc-rev")
            rp.save(cfg2, self.store_path)
            with mock.patch.object(
                agy_models,
                "resolve_agy_default_model",
                return_value=(None, "host-default"),
            ):
                out_buf2 = io.StringIO()
                err_buf2 = io.StringIO()
                with redirect_stdout(out_buf2), redirect_stderr(err_buf2):
                    rc2 = agy_runner.main(
                        [
                            "--repo",
                            str(repo),
                            "--action",
                            "plan",
                            "--prepare-only",
                            "bkl001",
                        ]
                    )
            self.assertEqual(
                rc2, 0, f"stdout={out_buf2.getvalue()} stderr={err_buf2.getvalue()}"
            )
            run_dirs2 = sorted(
                p
                for p in runs_dir.iterdir()
                if p.is_dir() and p.name.startswith("run-")
            )
            newest = [p for p in run_dirs2 if p not in run_dirs_inf][0]
            st2 = json.loads((newest / "state.json").read_text(encoding="utf-8"))
            self.assertIsNone(st2["options"]["model"])

    def test_agy_turn_updates_active_statusline_model_from_init_event(self) -> None:
        import stat
        import sys as _sys
        from agent_workflows import render_stream as rs
        from agent_workflows.runners import agy as agy_runner

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake_agy = root / "fake-agy.py"
            fake_agy.write_text(
                f"#!{_sys.executable}\n"
                "import json\n"
                'print(json.dumps({"event": "init", "conversation_id": "conv-12345678", '
                '"init": {"model": "gemini-4-neon-high"}}), flush=True)\n'
                'print(json.dumps({"event": "result", "result": {"status": "SUCCESS"}}), flush=True)\n',
                encoding="utf-8",
            )
            fake_agy.chmod(fake_agy.stat().st_mode | stat.S_IXUSR)

            run_dir = root / "run-20261206T151758Z-111111"
            run_dir.mkdir(parents=True)
            prompt_path = run_dir / "prompt.md"
            prompt_path.write_text("demo prompt\n", encoding="utf-8")
            item = {
                "position": 1,
                "id6": "21viy-far27",
                "setid": "pubrun-scripts",
                "action": "plan",
                "from_backlog": True,
                "status": "running",
            }
            state = {
                "run_id": "run-20261206T151758Z-111111",
                "repo": str(root),
                "options": {
                    "agy_executable": str(fake_agy),
                    "model": None,
                    "explicit_model": None,
                    "output_mode": "clean",
                    "timeout": "1m",
                    "stall_timeout": 30.0,
                },
                "queue": [item],
            }
            buf = io.StringIO()
            with rs.item_statusline(
                run_dir,
                state,
                item,
                pal=rs.Palette(False, use_unicode=True),
                runner="agy",
                stream=buf,
            ) as sl:
                self.assertIsNone(sl.model)
                self.assertIn(
                    "agy › model not detected", sl.render_line().splitlines()[0]
                )
                out_buf = io.StringIO()
                err_buf = io.StringIO()
                with redirect_stdout(out_buf), redirect_stderr(err_buf):
                    rc, conv_id, _log_path, _err = agy_runner.run_agy_turn(
                        state,
                        run_dir,
                        item,
                        prompt_path=prompt_path,
                        attempt_no=1,
                        session_id=None,
                        use_continue=False,
                    )
                self.assertEqual(rc, 0, f"stderr={err_buf.getvalue()}")
                self.assertEqual(conv_id, "conv-12345678")
                self.assertEqual(sl.model, "gemini-4-neon-high")
                self.assertEqual(state.get("_observed_model"), "gemini-4-neon-high")
                self.assertIn(
                    "agy › gemini-4-neon-high", sl.render_line().splitlines()[0]
                )

            final_buf = io.StringIO()
            rs.print_final_statusline(
                state,
                run_dir,
                pal=rs.Palette(False, use_unicode=True),
                runner="agy",
                stream=final_buf,
                width=120,
            )
            self.assertIn(
                "agy › gemini-4-neon-high", final_buf.getvalue().splitlines()[0]
            )


if __name__ == "__main__":
    unittest.main()
