"""Behavioral tests for Codex runner profiles, wizard discovery, and host dispatch (`14yif-qoj11`).

Verifies:
- `runner_profiles.py` Codex registration (`RUNNER_REGISTRY`, `FLAT_MODEL_RE`, `HOST_BINARIES`,
  effort validation, variant/agent refusal, `FORBIDDEN_PROFILE_KEYS`, CRUD, Tier-5 detection).
- `runner_profile_wizard.py` offline Codex model discovery (`models_cache.json` via `_probe_codex`
  and `codex debug models --bundled` fallback), scripted Codex interviews (manual fallback,
  effort selection from metadata and custom entry, cancel-writes-nothing, preview/dict, atomic save).
- `run_dispatch.py` lazy `_dispatch_codex` routing (`aw run as`, `aw run ipd`, `aw review`/`exec`/`plan`)
  without duplicating flags and without importing `agent_workflows.runners.codex` on non-Codex routes.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, List, Optional, Sequence, Tuple
from unittest import mock

import pytest

from agent_workflows import oc_models, run_dispatch, runner_profile_wizard as wiz
from agent_workflows import runner_profiles as rp
from tests import fake_codex_cli, support

pytestmark = pytest.mark.core


class _Script:
    """Scripted TTY for offline wizard interviews (no terminal, no live API)."""

    def __init__(self, answers: Sequence[str], interrupt_at: Optional[int] = None):
        self.answers = list(answers)
        self.prompts: List[str] = []
        self.lines: List[str] = []
        self.events: List[Tuple[str, str]] = []
        self.interrupt_at = interrupt_at
        self._asked = 0

    def ask(self, prompt: str) -> str:
        self.prompts.append(prompt)
        self.events.append(("ask", prompt))
        self._asked += 1
        if self.interrupt_at is not None and self._asked == self.interrupt_at:
            raise KeyboardInterrupt
        if not self.answers:
            raise EOFError
        return self.answers.pop(0)

    def emit(self, line: str) -> None:
        self.lines.append(line)
        self.events.append(("emit", line))

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


class _MemStore:
    """In-memory injected profile store that counts atomic save calls."""

    def __init__(self, cfg: Optional[rp.ProfileConfig] = None):
        self.cfg = cfg if cfg is not None else rp.empty_config()
        self.writes: List[rp.ProfileConfig] = []

    def load(self) -> rp.ProfileConfig:
        return self.cfg

    def save(self, cfg: rp.ProfileConfig) -> Path:
        self.writes.append(cfg)
        self.cfg = cfg
        return Path("/injected/runner-profiles.json")


def _make_which(*present: str) -> Callable[[str], Optional[str]]:
    present_set = set(present)

    def _which(binary: str) -> Optional[str]:
        return f"/usr/bin/{binary}" if binary in present_set else None

    return _which


class CodexRunnerProfilesTests(unittest.TestCase):
    """V-01: Codex registration in `runner_profiles.py`, flat models, effort, CRUD, and Tier-5."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_codex_registry_spec_aliases_and_host_binaries(self) -> None:
        self.assertIn("codex", rp.RUNNER_REGISTRY)
        spec = rp.RUNNER_REGISTRY["codex"]
        self.assertEqual(spec.name, "codex")
        self.assertEqual(spec.aliases, ("openai-codex",))
        self.assertFalse(spec.supports_variant)
        self.assertFalse(spec.supports_agent)
        self.assertTrue(spec.supports_effort)
        self.assertTrue(spec.validate_default)

        self.assertEqual(rp.canonical_runner("codex"), "codex")
        self.assertEqual(rp.canonical_runner("openai-codex"), "codex")
        self.assertEqual(rp.canonical_runner("OPENAI-CODEX"), "codex")

        self.assertEqual(rp.HOST_BINARIES.get("codex"), "codex")
        self.assertEqual(rp.HOST_BINARIES.get("oc"), "opencode")
        self.assertEqual(rp.HOST_BINARIES.get("agy"), "agy")
        self.assertNotIn("kiro", rp.HOST_BINARIES)

    def test_flat_model_re_accepts_codex_slugs_without_weakening_oc(self) -> None:
        for slug in ("gpt-6.1-sol", "gpt-5.3-codex", "o3", "openai/gpt-5.3-codex"):
            with self.subTest(slug=slug):
                self.assertEqual(rp.validate_model(slug, runner="codex"), slug)
                self.assertEqual(rp.validate_model(slug, runner="openai-codex"), slug)

        # OpenCode and omitted runner still enforce strict provider/model MODEL_RE
        for flat_slug in ("gpt-6.1-sol", "gpt-5.3-codex", "o3"):
            with self.subTest(flat_slug=flat_slug):
                with self.assertRaises(rp.ProfileSchemaError):
                    rp.validate_model(flat_slug, runner="oc")
                with self.assertRaises(rp.ProfileSchemaError):
                    rp.validate_model(flat_slug)

        # Shell-unsafe model values remain refused on codex
        for bad_model in ("", "o3; rm -rf /", "gpt 5", "$(whoami)", "a`b`"):
            with self.subTest(bad_model=bad_model):
                with self.assertRaises(rp.ProfileSchemaError):
                    rp.validate_model(bad_model, runner="codex")

    def test_effort_validation_variant_agent_refusal_and_forbidden_keys(self) -> None:
        # Valid effort tokens accepted
        for eff in ("low", "medium", "high", "xhigh", "max", "ultra"):
            prof = rp.parse_profile(
                "cdx-fast",
                {"runner": "codex", "model": "gpt-5.3-codex", "effort": eff},
            )
            self.assertEqual(prof.runner, "codex")
            self.assertEqual(prof.model, "gpt-5.3-codex")
            self.assertEqual(prof.effort, eff)

        # Invalid effort values refused by FIELD_RE
        for bad_eff in ("", "high; whoami", "very high", "$(id)", "a/b"):
            with self.subTest(bad_eff=bad_eff):
                with self.assertRaises(rp.ProfileSchemaError):
                    rp.parse_profile(
                        "cdx-bad",
                        {"runner": "codex", "model": "o3", "effort": bad_eff},
                    )
                with self.assertRaises(rp.ProfileSchemaError):
                    rp.resolve(rp.empty_config(), runner="codex", effort=bad_eff)

        # variant and agent refused on codex on BOTH parse_profile and resolve
        with self.assertRaises(rp.ProfileSchemaError):
            rp.parse_profile(
                "cdx-var",
                {"runner": "codex", "model": "o3", "variant": "high"},
            )
        with self.assertRaises(rp.ProfileSchemaError):
            rp.resolve(rp.empty_config(), runner="codex", variant="high")
        with self.assertRaises(rp.ProfileSchemaError):
            rp.parse_profile(
                "cdx-agent",
                {"runner": "codex", "model": "o3", "agent": "build"},
            )
        with self.assertRaises(rp.ProfileSchemaError):
            rp.resolve(rp.empty_config(), runner="codex", agent="build")

        # FORBIDDEN_PROFILE_KEYS remain enforced by name
        for key in (
            "api_key",
            "args",
            "argv",
            "command",
            "env",
            "permissions",
            "token",
        ):
            with self.subTest(key=key):
                with self.assertRaises(rp.ProfileSchemaError) as ctx:
                    rp.parse_profile(
                        "cdx-forbid",
                        {"runner": "codex", "model": "o3", key: "secret"},
                    )
                self.assertIn("BY DESIGN", str(ctx.exception))

    def test_codex_profile_crud_persistence_and_resolution_replay(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            store = Path(td) / "runner-profiles.json"

            # Create
            p_fast = rp.parse_profile(
                "cdx-fast",
                {
                    "runner": "openai-codex",
                    "model": "gpt-5.3-codex",
                    "effort": "medium",
                },
            )
            p_deep = rp.parse_profile(
                "cdx-deep",
                {
                    "runner": "codex",
                    "model": "gpt-6.1-sol",
                    "effort": "xhigh",
                    "validate": False,
                },
            )
            cfg = rp.add_profile(rp.empty_config(), "cdx-fast", p_fast)
            cfg = rp.add_profile(cfg, "cdx-deep", p_deep)
            cfg = rp.set_default_profile(cfg, "cdx-fast")
            cfg = rp.set_default_runner(cfg, "codex")
            cfg = rp.set_state_profile(cfg, "execute", "cdx-deep")
            rp.save(cfg, store)

            # Read back and verify round-trip
            loaded = rp.load(store)
            self.assertEqual(loaded.default_runner, "codex")
            self.assertEqual(loaded.default_profile_for("codex"), "cdx-fast")
            self.assertEqual(loaded.profile_for_state("execute"), "cdx-deep")
            self.assertEqual(loaded.get("cdx-fast").runner, "codex")
            self.assertEqual(loaded.get("cdx-fast").effort, "medium")

            # Resolve default profile, named profile, and explicit override
            r_def = rp.resolve(loaded, runner="codex")
            self.assertEqual(r_def.model, "gpt-5.3-codex")
            self.assertEqual(r_def.effort, "medium")
            self.assertTrue(r_def.validate)
            self.assertEqual(r_def.provenance["validate"], rp.PROVENANCE_SHIPPED)
            self.assertEqual(r_def.provenance["effort"], rp.PROVENANCE_DEFAULT_PROFILE)

            r_named = rp.resolve(loaded, profile="cdx-deep")
            self.assertEqual(r_named.runner, "codex")
            self.assertEqual(r_named.model, "gpt-6.1-sol")
            self.assertEqual(r_named.effort, "xhigh")
            self.assertFalse(r_named.validate)
            self.assertEqual(r_named.provenance["effort"], rp.PROVENANCE_PROFILE)

            r_override = rp.resolve(loaded, profile="cdx-deep", effort="low")
            self.assertEqual(r_override.effort, "low")
            self.assertEqual(r_override.provenance["effort"], rp.PROVENANCE_EXPLICIT)

            r_bare = rp.resolve(rp.empty_config(), runner="codex")
            self.assertIsNone(r_bare.effort)
            self.assertTrue(r_bare.validate)
            self.assertEqual(r_bare.provenance["effort"], rp.PROVENANCE_HOST_DEFAULT)

            # Update via replace=True
            p_updated = rp.parse_profile(
                "cdx-fast",
                {"runner": "codex", "model": "o3", "effort": "high"},
            )
            with self.assertRaises(rp.ProfileExistsError):
                rp.add_profile(loaded, "cdx-fast", p_updated, replace=False)
            updated = rp.add_profile(loaded, "cdx-fast", p_updated, replace=True)
            rp.save(updated, store)
            reloaded = rp.load(store)
            self.assertEqual(reloaded.get("cdx-fast").model, "o3")
            self.assertEqual(reloaded.get("cdx-fast").effort, "high")

            # Delete (requires explicit clear/replacement when referenced)
            with self.assertRaises(rp.ProfileResolutionError):
                rp.remove_profile(reloaded, "cdx-fast")
            removed = rp.remove_profile(reloaded, "cdx-fast", clear_default=True)
            rp.save(removed, store)
            final = rp.load(store)
            self.assertNotIn("cdx-fast", final.profiles)
            self.assertIsNone(final.default_profile_for("codex"))

    def test_tier5_host_binaries_single_multi_and_zero_binary_detection(self) -> None:
        cfg = rp.empty_config()

        # Codex-only machine selects codex via Tier 5
        r_codex = rp.resolve_for_state(
            cfg, "execute", env={}, which=_make_which("codex")
        )
        self.assertEqual(r_codex.runner, "codex")
        self.assertTrue(r_codex.validate)
        self.assertEqual(r_codex.provenance["runner"], rp.PROVENANCE_PATH_DETECTED)

        # Multi-host combinations refuse ambiguously
        for pair in (
            ("codex", "opencode"),
            ("codex", "agy"),
            ("codex", "agy", "opencode"),
        ):
            with self.subTest(pair=pair):
                with self.assertRaises(rp.ProfileResolutionError) as ctx:
                    rp.resolve_for_state(
                        cfg, "execute", env={}, which=_make_which(*pair)
                    )
                msg = str(ctx.exception)
                self.assertIn("multiple host binaries", msg)
                self.assertIn("codex (codex)", msg)

        # Zero binaries found refuses with "no host binary" naming all three
        with self.assertRaises(rp.ProfileResolutionError) as ctx_none:
            rp.resolve_for_state(cfg, "execute", env={}, which=_make_which())
        msg_none = str(ctx_none.exception)
        self.assertIn("no host binary", msg_none)
        self.assertIn("agy (agy)", msg_none)
        self.assertIn("codex (codex)", msg_none)
        self.assertIn("opencode (oc)", msg_none)


class CodexWizardDiscoveryAndInterviewTests(unittest.TestCase):
    """V-02: Offline Codex discovery, reasoning-effort wizard interview, preview, and atomic save."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_discover_codex_models_reads_models_cache_json_and_reasoning_levels(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            codex_dir = home / ".codex"
            codex_dir.mkdir()
            cache_payload = {
                "models": [
                    {
                        "slug": "gpt-6.1-sol",
                        "display_name": "GPT-6.1 Sol",
                        "supported_reasoning_levels": [
                            {"effort": "low", "description": "Fast"},
                            {"effort": "high", "description": "Deep"},
                            {"effort": "xhigh", "description": "Extra deep"},
                        ],
                    },
                    {
                        "slug": "o3",
                        "display_name": "o3",
                        "supported_reasoning_levels": ["medium", "high"],
                    },
                ]
            }
            (codex_dir / "models_cache.json").write_text(
                json.dumps(cache_payload), encoding="utf-8"
            )

            called_runner = False

            def _should_not_run(*_args: Any, **_kwargs: Any) -> Any:
                nonlocal called_runner
                called_runner = True
                raise AssertionError(
                    "bundled fallback should not run when cache has models"
                )

            cat = wiz.discover_codex_models(
                which_fn=_make_which("codex"),
                runner=_should_not_run,
                homedir=home,
            )
            self.assertFalse(called_runner)
            self.assertIsInstance(cat, oc_models.ModelCatalog)
            self.assertTrue(cat.available)
            self.assertEqual(cat.source, wiz.CATALOG_SOURCE_CODEX_CACHE)
            self.assertEqual(cat.models, ("gpt-6.1-sol", "o3"))
            self.assertEqual(
                cat.reasoning_levels["gpt-6.1-sol"], ("low", "high", "xhigh")
            )
            self.assertEqual(cat.reasoning_levels["o3"], ("medium", "high"))

    def test_discover_codex_models_falls_back_to_bundled_cli_and_fake_codex(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            empty_home = root / "empty-home"
            empty_home.mkdir()

            # 1. Via injectable runner callable
            seen_argv: List[List[str]] = []

            def _fake_runner(argv: Sequence[str], **_kwargs: Any) -> Any:
                seen_argv.append(list(argv))
                return SimpleNamespace(
                    returncode=0,
                    stdout=json.dumps(
                        {
                            "models": [
                                {
                                    "slug": "gpt-5.3-codex",
                                    "supported_reasoning_levels": [
                                        {"effort": "low"},
                                        {"effort": "medium"},
                                        {"effort": "high"},
                                        {"effort": "xhigh"},
                                    ],
                                },
                                {"slug": "o3"},
                            ]
                        }
                    ),
                    stderr="",
                )

            cat = wiz.discover_codex_models(
                which_fn=_make_which("codex"),
                runner=_fake_runner,
                homedir=empty_home,
            )
            self.assertEqual(
                seen_argv, [["/usr/bin/codex", "debug", "models", "--bundled"]]
            )
            self.assertTrue(cat.available)
            self.assertEqual(cat.source, wiz.CATALOG_SOURCE_CODEX_BUNDLED)
            self.assertEqual(cat.models, ("gpt-5.3-codex", "o3"))
            self.assertEqual(
                cat.reasoning_levels["gpt-5.3-codex"],
                ("low", "medium", "high", "xhigh"),
            )

            # 2. Against the real offline fake_codex_cli executable
            install = fake_codex_cli.install_fake_codex_cli(
                root / "fake-codex-bin",
                fake_codex_cli.codex_qualified_scenario(),
            )
            cat_real = wiz.discover_codex_models(
                codex=str(install.executable),
                homedir=empty_home,
            )
            self.assertTrue(cat_real.available)
            self.assertEqual(cat_real.source, wiz.CATALOG_SOURCE_CODEX_BUNDLED)
            self.assertIn("gpt-5.3-codex", cat_real.models)
            self.assertIn("o3", cat_real.models)
            self.assertEqual(
                cat_real.reasoning_levels["gpt-5.3-codex"],
                ("low", "medium", "high", "xhigh"),
            )

    def test_discover_codex_models_reports_named_unavailability_reasons(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            empty_home = Path(td)

            # Missing binary
            cat_missing = wiz.discover_codex_models(
                which_fn=_make_which(), homedir=empty_home
            )
            self.assertFalse(cat_missing.available)
            self.assertEqual(cat_missing.reason, oc_models.CATALOG_MISSING_BINARY)

            # Timeout
            def _timeout_runner(*_args: Any, **_kwargs: Any) -> Any:
                raise subprocess.TimeoutExpired(cmd=["codex"], timeout=5.0)

            cat_timeout = wiz.discover_codex_models(
                which_fn=_make_which("codex"),
                runner=_timeout_runner,
                homedir=empty_home,
            )
            self.assertFalse(cat_timeout.available)
            self.assertEqual(cat_timeout.reason, oc_models.CATALOG_TIMED_OUT)

            # Nonzero exit
            cat_nonzero = wiz.discover_codex_models(
                which_fn=_make_which("codex"),
                runner=lambda *_a, **_kw: SimpleNamespace(
                    returncode=2, stdout="", stderr="boom"
                ),
                homedir=empty_home,
            )
            self.assertFalse(cat_nonzero.available)
            self.assertEqual(cat_nonzero.reason, oc_models.CATALOG_NONZERO_EXIT)
            self.assertIn("boom", cat_nonzero.detail)

            # Unparseable JSON
            cat_bad_json = wiz.discover_codex_models(
                which_fn=_make_which("codex"),
                runner=lambda *_a, **_kw: SimpleNamespace(
                    returncode=0, stdout="not json", stderr=""
                ),
                homedir=empty_home,
            )
            self.assertFalse(cat_bad_json.available)
            self.assertEqual(cat_bad_json.reason, oc_models.CATALOG_UNPARSEABLE)

            # Empty model list
            cat_empty = wiz.discover_codex_models(
                which_fn=_make_which("codex"),
                runner=lambda *_a, **_kw: SimpleNamespace(
                    returncode=0, stdout=json.dumps({"models": []}), stderr=""
                ),
                homedir=empty_home,
            )
            self.assertFalse(cat_empty.available)
            self.assertEqual(cat_empty.reason, oc_models.CATALOG_NO_MODELS)

    def test_validate_optional_field_enforces_codex_contract(self) -> None:
        self.assertEqual(
            wiz.validate_optional_field(
                "effort", "xhigh", "gpt-5.3-codex", runner="codex"
            ),
            "xhigh",
        )
        with self.assertRaises(rp.ProfileSchemaError):
            wiz.validate_optional_field(
                "effort", "high; whoami", "gpt-5.3-codex", runner="codex"
            )
        with self.assertRaises(rp.ProfileSchemaError):
            wiz.validate_optional_field(
                "variant", "high", "gpt-5.3-codex", runner="codex"
            )
        with self.assertRaises(rp.ProfileSchemaError):
            wiz.validate_optional_field(
                "agent", "build", "gpt-5.3-codex", runner="codex"
            )

    def test_codex_argv_fields_preview_and_profile_dict(self) -> None:
        prof = rp.LaunchProfile(runner="codex", model="gpt-5.3-codex", effort="xhigh")
        self.assertEqual(
            wiz.codex_argv_fields(prof),
            ["-m", "gpt-5.3-codex", "-c", 'model_reasoning_effort="xhigh"'],
        )
        lines = wiz.preview_lines("sol", prof)
        preview = "\n".join(lines)
        self.assertIn("runner:  codex", preview)
        self.assertIn("model:   gpt-5.3-codex", preview)
        self.assertIn("effort:  xhigh", preview)
        self.assertNotIn("variant:", preview)
        self.assertNotIn("agent:", preview)
        self.assertIn("Equivalent Codex launch:", preview)
        self.assertIn(
            'codex exec -m gpt-5.3-codex -c model_reasoning_effort="xhigh"', preview
        )

        pdict = wiz.profile_dict("sol", prof)
        self.assertEqual(pdict["runner"], "codex")
        self.assertEqual(pdict["model"], "gpt-5.3-codex")
        self.assertEqual(pdict["effort"], "xhigh")
        self.assertIsNone(pdict["opencode_args"])
        self.assertEqual(
            pdict["codex_args"],
            ["-m", "gpt-5.3-codex", "-c", 'model_reasoning_effort="xhigh"'],
        )

        # Without effort: no -c flag, effort shown as (host default)
        prof_min = rp.LaunchProfile(runner="codex", model="o3")
        self.assertEqual(wiz.codex_argv_fields(prof_min), ["-m", "o3"])
        self.assertIn(
            "effort:  (host default)", "\n".join(wiz.preview_lines("mini", prof_min))
        )
        self.assertIsNone(wiz.profile_dict("mini", prof_min)["effort"])
        self.assertEqual(wiz.profile_dict("mini", prof_min)["codex_args"], ["-m", "o3"])

    def test_scripted_codex_wizard_discovered_model_effort_and_atomic_save(
        self,
    ) -> None:
        cat = wiz.CodexModelCatalog(
            models=("gpt-5.3-codex", "o3"),
            source=wiz.CATALOG_SOURCE_CODEX_CACHE,
            reasoning_levels={"gpt-5.3-codex": ("low", "medium", "high", "xhigh")},
        )
        # Prompts: name -> model pick [1] -> effort pick [5] (xhigh) -> save [Y] ->
        # default Codex profile [Y] -> default IPD runner [n]
        script = _Script(["sol", "1", "5", "", "", "n"])

        with tempfile.TemporaryDirectory() as td:
            store_file = Path(td) / "runner-profiles.json"
            io = wiz.WizardIO(
                ask=script.ask,
                emit=script.emit,
                discover=lambda: cat,
                load=lambda: rp.load(store_file),
                save=lambda cfg: rp.save(cfg, store_file),
            )
            result = wiz.run_wizard(io, runner="codex")

            self.assertTrue(result.saved)
            self.assertEqual(result.name, "sol")
            assert result.profile is not None
            self.assertEqual(result.profile.runner, "codex")
            self.assertEqual(result.profile.model, "gpt-5.3-codex")
            self.assertEqual(result.profile.effort, "xhigh")
            self.assertIsNone(result.profile.variant)
            self.assertIsNone(result.profile.agent)
            self.assertTrue(result.made_default_profile)
            self.assertFalse(result.made_default_runner)

            # OpenCode-only prompts skipped; Codex-accurate prompts and guidance emitted
            joined_prompts = "\n".join(script.prompts)
            self.assertNotIn("Variant", joined_prompts)
            self.assertNotIn("OpenCode agent", joined_prompts)
            self.assertIn("Reasoning effort", joined_prompts)
            self.assertIn("default Codex profile", joined_prompts)
            self.assertIn("Make Codex the default IPD runner?", joined_prompts)
            self.assertIn("aw codex run as sol", script.text)
            self.assertIn(
                'codex exec -m gpt-5.3-codex -c model_reasoning_effort="xhigh"',
                script.text,
            )

            # Atomically saved to real file
            loaded = rp.load(store_file)
            self.assertEqual(loaded.get("sol").model, "gpt-5.3-codex")
            self.assertEqual(loaded.get("sol").effort, "xhigh")
            self.assertEqual(loaded.default_profile_for("codex"), "sol")
            self.assertIsNone(loaded.default_runner)

    def test_scripted_codex_wizard_unavailable_discovery_manual_fallback_and_custom_effort(
        self,
    ) -> None:
        dead_cat = wiz.CodexModelCatalog(
            source=oc_models.CATALOG_SOURCE_NONE,
            reason=oc_models.CATALOG_MISSING_BINARY,
            detail="codex CLI not found on PATH",
        )
        # Name -> manual flat slug -> effort custom choice [8] (6 common + default + custom) ->
        # invalid effort rejected -> valid custom effort "ultra" -> save Y -> default profile Y ->
        # default runner Y
        script = _Script(
            ["sol", "gpt-6.1-sol", "8", "bad effort!", "ultra", "y", "y", "y"]
        )
        store = _MemStore()
        io = wiz.WizardIO(
            ask=script.ask,
            emit=script.emit,
            discover=lambda: dead_cat,
            load=store.load,
            save=store.save,
        )
        result = wiz.run_wizard(io, runner="codex")

        self.assertTrue(result.saved)
        assert result.profile is not None
        self.assertEqual(result.profile.runner, "codex")
        self.assertEqual(result.profile.model, "gpt-6.1-sol")
        self.assertEqual(result.profile.effort, "ultra")
        self.assertTrue(result.made_default_profile)
        self.assertTrue(result.made_default_runner)
        self.assertEqual(len(store.writes), 1)
        self.assertIn(oc_models.CATALOG_MISSING_BINARY, script.text)
        self.assertIn("invalid effort 'bad effort!'", script.text)
        self.assertIn("Codex is now your default IPD runner.", script.text)

    def test_scripted_codex_wizard_cancel_and_decline_leave_store_byte_identical(
        self,
    ) -> None:
        cat = wiz.CodexModelCatalog(
            models=("gpt-5.3-codex",),
            source=wiz.CATALOG_SOURCE_CODEX_BUNDLED,
        )
        with tempfile.TemporaryDirectory() as td:
            store_file = Path(td) / "runner-profiles.json"
            initial = rp.add_profile(
                rp.empty_config(),
                "existing",
                rp.LaunchProfile(runner="codex", model="o3", effort="medium"),
            )
            rp.save(initial, store_file)
            before_bytes = store_file.read_bytes()

            # 1. Decline at save prompt
            decline_script = _Script(["sol2", "1", "1", "n"])
            io_decline = wiz.WizardIO(
                ask=decline_script.ask,
                emit=decline_script.emit,
                discover=lambda: cat,
                load=lambda: rp.load(store_file),
                save=lambda cfg: rp.save(cfg, store_file),
            )
            res_decline = wiz.run_wizard(io_decline, runner="codex")
            self.assertFalse(res_decline.saved)
            self.assertEqual(res_decline.reason, "declined")
            self.assertEqual(store_file.read_bytes(), before_bytes)

            # 2. Quit at effort prompt
            cancel_script = _Script(["sol2", "1", "q"])
            io_cancel = wiz.WizardIO(
                ask=cancel_script.ask,
                emit=cancel_script.emit,
                discover=lambda: cat,
                load=lambda: rp.load(store_file),
                save=lambda cfg: rp.save(cfg, store_file),
            )
            res_cancel = wiz.run_wizard(io_cancel, runner="codex")
            self.assertFalse(res_cancel.saved)
            self.assertTrue(res_cancel.cancelled)
            self.assertEqual(store_file.read_bytes(), before_bytes)

    def test_run_session_propagates_codex_runner(self) -> None:
        cat = wiz.CodexModelCatalog(
            models=("gpt-5.3-codex", "o3"),
            source=wiz.CATALOG_SOURCE_CODEX_CACHE,
        )
        # Round 1: name=sol1, model=1, effort=1 (default), save=y, default_profile=y, default_runner=n, another=n
        script = _Script(["sol1", "1", "1", "y", "y", "n", "n"])
        store = _MemStore()
        io = wiz.WizardIO(
            ask=script.ask,
            emit=script.emit,
            discover=lambda: cat,
            load=store.load,
            save=store.save,
        )
        results = wiz.run_session(io, runner="codex")
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0].saved)
        assert results[0].profile is not None
        self.assertEqual(results[0].profile.runner, "codex")
        self.assertEqual(results[0].profile.model, "gpt-5.3-codex")


class CodexRunDispatchTests(unittest.TestCase):
    """V-03: Lazy `_dispatch_codex` routing across `as`, `ipd`, `review`, `exec`, `plan`."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_runner_adapters_and_verb_route_help_include_codex(self) -> None:
        self.assertIn("codex", run_dispatch.RUNNER_ADAPTERS)
        self.assertIn("codex", run_dispatch.registered_runners())
        self.assertIs(
            run_dispatch.adapter_for("openai-codex"),
            run_dispatch.RUNNER_ADAPTERS["codex"],
        )
        for verb in ("review", "exec", "plan"):
            with self.subTest(verb=verb):
                text = run_dispatch.verb_route_help(verb)
                self.assertIn("--host <oc|agy|kiro|codex>", text)
                self.assertIn("aw codex run --help", text)

    def test_non_codex_dispatch_does_not_import_codex_runner_module(self) -> None:
        saved_codex_mod = sys.modules.pop("agent_workflows.runners.codex", None)
        try:
            seen: List[List[str]] = []

            def _fake_oc_main(argv: Sequence[str]) -> int:
                seen.append(list(argv))
                return 0

            with tempfile.TemporaryDirectory() as td:
                cfg = rp.add_profile(
                    rp.empty_config(),
                    "ocprof",
                    rp.parse_profile(
                        "ocprof", {"runner": "oc", "model": "vendor/model-1"}
                    ),
                )
                rp.save(cfg, Path(td) / "runner-profiles.json")
                env = {**os.environ, "AW_CONFIG_DIR": td}
                with (
                    mock.patch.dict(os.environ, env, clear=True),
                    mock.patch(
                        "agent_workflows.runners.oc.main", side_effect=_fake_oc_main
                    ),
                ):
                    rc = run_dispatch.dispatch("as", ["ocprof", "14yif-qoj11"])
                    self.assertEqual(rc, 0)
                    self.assertEqual(seen, [["as", "ocprof", "14yif-qoj11"]])
                    self.assertNotIn("agent_workflows.runners.codex", sys.modules)
        finally:
            if saved_codex_mod is not None:
                sys.modules["agent_workflows.runners.codex"] = saved_codex_mod

    def test_codex_dispatch_routes_named_default_and_verbs_without_flag_duplication(
        self,
    ) -> None:
        seen: List[List[str]] = []

        def _fake_codex_main(argv: Sequence[str]) -> int:
            seen.append(list(argv))
            return 0

        with tempfile.TemporaryDirectory() as td:
            store_file = Path(td) / "runner-profiles.json"
            cfg = rp.add_profile(
                rp.empty_config(),
                "sol",
                rp.parse_profile(
                    "sol",
                    {
                        "runner": "codex",
                        "model": "gpt-5.3-codex",
                        "effort": "xhigh",
                    },
                ),
            )
            cfg = rp.set_default_runner(cfg, "codex")
            cfg = rp.set_state_profile(cfg, "execute", "sol")
            rp.save(cfg, store_file)

            env = {**os.environ, "AW_CONFIG_DIR": td}
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch(
                    "agent_workflows.runners.codex.main", side_effect=_fake_codex_main
                ),
            ):
                # 1. `aw run as sol <selector>` forwards `as sol` without duplicating --model/--effort
                rc_as = run_dispatch.dispatch(
                    "as", ["sol", "14yif-qoj11", "--prepare-only"]
                )
                self.assertEqual(rc_as, 0)
                self.assertEqual(
                    seen[-1], ["as", "sol", "14yif-qoj11", "--prepare-only"]
                )
                self.assertNotIn("--model", seen[-1])
                self.assertNotIn("--effort", seen[-1])

                # 2. `aw run ipd <selector>` with default_runner="codex"
                rc_ipd = run_dispatch.dispatch("ipd", ["14yif-qoj11", "--prepare-only"])
                self.assertEqual(rc_ipd, 0)
                self.assertEqual(seen[-1], ["14yif-qoj11", "--prepare-only"])
                self.assertNotIn("--model", seen[-1])
                self.assertNotIn("--effort", seen[-1])

                # 3. `aw review --host codex`
                rc_rev = run_dispatch.dispatch_verb(
                    "review",
                    ["--host", "codex", "14yif-qoj11", "--yes"],
                    env={},
                    which=_make_which(),
                )
                self.assertEqual(rc_rev, 0)
                self.assertEqual(
                    seen[-1], ["14yif-qoj11", "--yes", "--action", "review"]
                )
                self.assertNotIn("--model", seen[-1])
                self.assertNotIn("--effort", seen[-1])

                # 4. `aw exec --host codex` (also applies same-host execute state profile `sol`)
                rc_exec = run_dispatch.dispatch_verb(
                    "exec",
                    ["--host", "codex", "14yif-qoj11", "--effort", "low"],
                    env={},
                    which=_make_which(),
                )
                self.assertEqual(rc_exec, 0)
                self.assertEqual(
                    seen[-1],
                    [
                        "as",
                        "sol",
                        "14yif-qoj11",
                        "--effort",
                        "low",
                        "--action",
                        "execute",
                    ],
                )
                # Explicit --effort passed once (from user), never duplicated
                self.assertEqual(seen[-1].count("--effort"), 1)
                self.assertNotIn("--model", seen[-1])

                # 5. `aw plan --host codex`
                rc_plan = run_dispatch.dispatch_verb(
                    "plan",
                    ["--host", "codex", "14yif-qoj11"],
                    env={},
                    which=_make_which(),
                )
                self.assertEqual(rc_plan, 0)
                self.assertEqual(seen[-1], ["14yif-qoj11", "--action", "plan"])
                self.assertNotIn("--model", seen[-1])
                self.assertNotIn("--effort", seen[-1])


if __name__ == "__main__":
    unittest.main()
