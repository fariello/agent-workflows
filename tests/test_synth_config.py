"""Behavioral tests for agent_workflows/synth_config.py (IPD 28quq-num96, E-01 & E-02)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, List, Optional, Sequence

import pytest

from agent_workflows import host_sandbox_profile as hsp
from agent_workflows import runner_profiles as rp
from agent_workflows import synth_config as sc

pytestmark = pytest.mark.core


# --------------------------------------------------------------------------------------------------
# Helpers / fixtures
# --------------------------------------------------------------------------------------------------


def _write_profiles(
    path: Path,
    *,
    include_codex: bool = False,
    include_roles: bool = False,
    agy_variant: Optional[str] = "high",
    agy_model: str = "gemini-3.8-flash-high",
    extra_profiles: Optional[dict[str, dict[str, Any]]] = None,
) -> Path:
    profiles: dict[str, dict[str, Any]] = {
        "opus-high": {
            "runner": "oc",
            "model": "anthropic/claude-opus-5.5",
            "variant": "high",
        },
        "agy-gem": {
            "runner": "agy",
            "model": agy_model,
            **({"variant": agy_variant} if agy_variant is not None else {}),
        },
        "sol-med": {
            "runner": "oc",
            "model": "openai/gpt-6.1-sol",
            "variant": "medium",
        },
    }
    if include_codex:
        profiles["codex-pro"] = {
            "runner": "codex",
            "model": "gpt-6-astra",
            "effort": "medium",
        }
    if extra_profiles:
        profiles.update(extra_profiles)

    doc: dict[str, Any] = {
        "schema_version": 3,
        "profiles": profiles,
    }
    if include_roles:
        doc["roles"] = {"write-prose": "opus-high", "verify": "sol-med"}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _ok_ro_checker(runner: str) -> hsp.ActionCapabilityVerdict:
    host = sc.RUNNER_TO_HOST.get(runner, runner)
    return hsp.ActionCapabilityVerdict(
        host=host,
        action=hsp.ACTION_READ_ONLY,
        satisfied=True,
        missing=(),
        unrepresented=("complete_diff_capture",),
    )


def _refused_ro_checker(runner: str) -> hsp.ActionCapabilityVerdict:
    host = sc.RUNNER_TO_HOST.get(runner, runner)
    return hsp.ActionCapabilityVerdict(
        host=host,
        action=hsp.ACTION_READ_ONLY,
        satisfied=False,
        missing=("supports_read_only_phase",),
        unrepresented=("complete_diff_capture",),
    )


def _default_oc_catalog() -> Sequence[str]:
    return (
        "anthropic/claude-opus-5.5",
        "openai/gpt-6.1-sol",
    )


def _default_agy_catalog() -> Sequence[str]:
    return (
        "gemini-3.8-flash-high",
        "gemini-3.8-flash",
    )


def _make_repo(tmp_path: Path, synth_policy: Optional[dict[str, Any]] = None) -> Path:
    repo = tmp_path / "repo"
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    if synth_policy is not None:
        project_doc = {
            "schema_version": 1,
            "synth": synth_policy,
        }
        (repo / ".aw" / "config" / "project.json").write_text(
            json.dumps(project_doc, indent=2) + "\n", encoding="utf-8"
        )
    return repo


# --------------------------------------------------------------------------------------------------
# V-01 (a): missing preferences file without --with vs --with succeeding (AC-9b, R-99)
# --------------------------------------------------------------------------------------------------


def test_missing_prefs_without_with_refuses_no_roster_configured_and_with_succeeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(cfg_dir / "runner-profiles.json")
    prefs_path = cfg_dir / "synth-preferences.json"
    repo = _make_repo(tmp_path)

    with pytest.raises(sc.SynthConfigError) as exc_info:
        sc.resolve_synth_config(
            repo_root=repo,
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            agy_catalog_probe=_default_agy_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    err = exc_info.value
    assert err.exit_code == 2
    assert err.code == "no-roster-configured"
    assert "aw synth config init --apply" in err.message
    assert "--with" in err.message

    # With --with, succeeds even with no synth-preferences.json on disk.
    resolved = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=[
            "opus=opus-high:opus55high",
            "gem=agy-gem:gemini38flashhigh",
        ],
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert not prefs_path.exists()
    assert [p.label for p in resolved.participants] == ["opus", "gem"]
    assert resolved.value_sources["roster"] == "flag"
    assert resolved.roles.synthesize == "opus"
    assert resolved.roles.synth_refine == "gem"
    assert resolved.roles.verify == "gem"


# --------------------------------------------------------------------------------------------------
# V-01 (b): config set preview/apply, user-file-only write, schema_version 2 refusal (AC-14)
# --------------------------------------------------------------------------------------------------


def test_config_set_previews_writes_user_file_and_refuses_newer_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    repo = _make_repo(tmp_path)
    prefs_path = cfg_dir / "synth-preferences.json"

    # Preview writes nothing
    preview = sc.config_set(
        "mode", "quick", prefs_path=prefs_path, repo_root=repo, apply=False
    )
    assert preview.applied is False
    assert not prefs_path.exists()
    assert preview.preferences.defaults["mode"] == "quick"

    # Apply writes ONLY the user file, never inside the repo
    applied = sc.config_set(
        "mode", "quick", prefs_path=prefs_path, repo_root=repo, apply=True
    )
    assert applied.applied is True
    assert prefs_path.is_file()
    assert not (repo / ".aw" / "config" / "synth-preferences.json").exists()
    assert sc.load_preferences(prefs_path).defaults["mode"] == "quick"

    # Dotted paths + type coercion
    res_gates = sc.config_set(
        "defaults.gates", "each", prefs_path=prefs_path, repo_root=repo, apply=True
    )
    assert res_gates.preferences.defaults["gates"] == "each"
    res_conc = sc.config_set(
        "concurrency", "4", prefs_path=prefs_path, repo_root=repo, apply=True
    )
    assert res_conc.preferences.defaults["concurrency"] == 4
    res_mode_cap = sc.config_set(
        "modes.thorough.max_dispatches",
        "50",
        prefs_path=prefs_path,
        repo_root=repo,
        apply=True,
    )
    assert res_mode_cap.preferences.modes["thorough"]["max_dispatches"] == 50

    # Dangling defaults.roster is refused with exit 2
    with pytest.raises(sc.SynthConfigError) as dangling_err:
        sc.config_set(
            "defaults.roster",
            "nonexistent",
            prefs_path=prefs_path,
            repo_root=repo,
            apply=True,
        )
    assert dangling_err.value.exit_code == 2

    # Unset removes key cleanly
    unset_res = sc.config_unset(
        "defaults.gates", prefs_path=prefs_path, repo_root=repo, apply=True
    )
    assert "gates" not in unset_res.preferences.defaults

    # Newer schema_version: 2 is refused on load, config_set, and save without modifying bytes
    v2_bytes = (
        json.dumps({"schema_version": 2, "future_field": [1, 2, 3]}, indent=2) + "\n"
    )
    prefs_path.write_text(v2_bytes, encoding="utf-8")

    with pytest.raises(sc.SynthConfigError) as v2_load:
        sc.load_preferences(prefs_path)
    assert v2_load.value.exit_code == 2
    assert v2_load.value.code == "schema-unsupported"
    assert prefs_path.read_text(encoding="utf-8") == v2_bytes

    with pytest.raises(sc.SynthConfigError) as v2_set:
        sc.config_set("mode", "thorough", prefs_path=prefs_path, apply=True)
    assert v2_set.value.exit_code == 2
    assert v2_set.value.code == "schema-unsupported"
    assert prefs_path.read_text(encoding="utf-8") == v2_bytes

    with pytest.raises(sc.SynthConfigError) as v2_save:
        sc.save_preferences(sc.empty_preferences(), prefs_path)
    assert v2_save.value.exit_code == 2
    assert v2_save.value.code == "schema-unsupported"
    assert prefs_path.read_text(encoding="utf-8") == v2_bytes


def test_config_roster_rm_clears_default_and_forbids_forbidden_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(cfg_dir / "runner-profiles.json")
    prefs_path = cfg_dir / "synth-preferences.json"
    repo = _make_repo(tmp_path)

    # Save roster as default
    res = sc.config_roster_set(
        "trio",
        [
            "opus=opus-high:opus55high",
            "gem=agy-gem:gemini38flashhigh",
            "sol=sol-med:gpt61solmedium",
        ],
        roles={"synthesize": "opus"},
        set_default=True,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        repo_root=repo,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
        apply=True,
    )
    assert res.preferences.defaults["roster"] == "trio"
    assert "trio" in res.preferences.rosters

    # Removing the default roster clears defaults.roster so file stays valid
    rm_res = sc.config_roster_rm(
        "trio", prefs_path=prefs_path, repo_root=repo, apply=True
    )
    assert "trio" not in rm_res.preferences.rosters
    assert "roster" not in rm_res.preferences.defaults
    reloaded = sc.load_preferences(prefs_path, repo_root=repo)
    assert "roster" not in reloaded.defaults

    # Forbidden credential / launch-override keys refused
    bad_doc = {"schema_version": 1, "api_key": "secret-123"}
    prefs_path.write_text(json.dumps(bad_doc), encoding="utf-8")
    with pytest.raises(sc.SynthConfigError) as bad_err:
        sc.load_preferences(prefs_path)
    assert bad_err.value.exit_code == 2
    assert "api_key" in bad_err.value.message


def test_config_init_proposes_sol_and_sets_gemini38flash_hints_without_mutating_profiles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(
        cfg_dir / "runner-profiles.json", include_roles=True
    )
    before_profiles = profiles_path.read_text(encoding="utf-8")
    prefs_path = cfg_dir / "synth-preferences.json"
    repo = _make_repo(tmp_path)

    res = sc.config_init(
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        repo_root=repo,
        oc_catalog_probe=_default_oc_catalog,
        apply=False,
    )
    assert res.applied is False
    assert not prefs_path.exists()
    assert profiles_path.read_text(encoding="utf-8") == before_profiles

    # Proposes OpenCode openai/gpt-6.1-sol (variant medium), explicitly labelled as proposal
    assert len(res.proposals) == 1
    prop = res.proposals[0]
    assert prop.runner == "oc"
    assert prop.model == "openai/gpt-6.1-sol"
    assert prop.variant == "medium"
    assert "proposal" in prop.note.lower()
    assert "codex" in prop.note.lower()

    # Starter hints for agy gemini38flash* participant
    default_roster = res.preferences.rosters["default"]
    gem_entries = [
        p for p in default_roster.participants if p.model.startswith("gemini38flash")
    ]
    assert len(gem_entries) == 1
    assert gem_entries[0].budget["task_size"] == "small"
    assert gem_entries[0].budget["max_input_tokens"] == 60000


# --------------------------------------------------------------------------------------------------
# V-01 (c): project policy ceilings, allowed_providers (including agy -> google), template_dir (AC-15)
# --------------------------------------------------------------------------------------------------


def test_project_policy_enforces_ceilings_allowed_providers_and_template_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(cfg_dir / "runner-profiles.json")
    prefs_path = cfg_dir / "synth-preferences.json"

    # 1. max_participants: 2 refuses 3 participants naming the key
    repo_maxp = _make_repo(tmp_path / "p1", {"max_participants": 2})
    with pytest.raises(sc.SynthConfigError) as exc_maxp:
        sc.resolve_synth_config(
            repo_root=repo_maxp,
            with_participants=[
                "opus=opus-high:opus55high",
                "gem=agy-gem:gemini38flashhigh",
                "sol=sol-med:gpt61solmedium",
            ],
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            agy_catalog_probe=_default_agy_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_maxp.value.exit_code == 2
    assert exc_maxp.value.code == "policy-ceiling"
    assert "max_participants" in exc_maxp.value.message

    # 2. max_dispatches_ceiling refuses exceeding max_dispatches naming the key
    repo_maxd = _make_repo(tmp_path / "p2", {"max_dispatches_ceiling": 20})
    with pytest.raises(sc.SynthConfigError) as exc_maxd:
        sc.resolve_synth_config(
            repo_root=repo_maxd,
            with_participants=["opus=opus-high:opus55high"],
            max_dispatches=30,
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            agy_catalog_probe=_default_agy_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_maxd.value.exit_code == 2
    assert exc_maxd.value.code == "policy-ceiling"
    assert "max_dispatches_ceiling" in exc_maxd.value.message

    # 3. allowed_providers enforces both provider/model and single-segment agy -> google
    repo_prov = _make_repo(tmp_path / "p3", {"allowed_providers": ["anthropic"]})
    with pytest.raises(sc.SynthConfigError) as exc_prov:
        sc.resolve_synth_config(
            repo_root=repo_prov,
            with_participants=[
                "opus=opus-high:opus55high",
                "gem=agy-gem:gemini38flashhigh",
            ],
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            agy_catalog_probe=_default_agy_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_prov.value.exit_code == 2
    assert exc_prov.value.code == "provider-not-allowed"
    assert "google" in exc_prov.value.message
    assert "allowed_providers" in exc_prov.value.message

    # Adding google permits agy participant
    repo_prov_ok = _make_repo(
        tmp_path / "p4", {"allowed_providers": ["anthropic", "google"]}
    )
    resolved_ok = sc.resolve_synth_config(
        repo_root=repo_prov_ok,
        with_participants=[
            "opus=opus-high:opus55high",
            "gem=agy-gem:gemini38flashhigh",
        ],
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert set(resolved_ok.providers) == {"anthropic", "google"}

    # 4. template_dir escaping repo_root (absolute, .., or symlink) is rejected
    for bad_td in ("/etc/templates", "../outside", "sub/../../outside"):
        repo_td = _make_repo(
            tmp_path / f"td_{abs(hash(bad_td))}", {"template_dir": bad_td}
        )
        with pytest.raises(sc.SynthConfigError) as exc_td:
            sc.load_project_policy(repo_td)
        assert exc_td.value.exit_code == 2
        assert exc_td.value.code == "invalid-policy"

    # Symlink escape inside repo_root is also rejected
    outside = tmp_path / "outside_dir"
    outside.mkdir()
    repo_sym = _make_repo(tmp_path / "p_sym", {"template_dir": "tpl_link"})
    (repo_sym / "tpl_link").symlink_to(outside)
    with pytest.raises(sc.SynthConfigError) as exc_sym:
        sc.load_project_policy(repo_sym)
    assert exc_sym.value.exit_code == 2
    assert exc_sym.value.code == "invalid-policy"

    # Inline model_id or provider/model in roster_templates is rejected
    repo_rt = _make_repo(
        tmp_path / "p_rt",
        {
            "roster_templates": {
                "bad": {
                    "participants": [
                        {
                            "label": "opus",
                            "profile": "opus-high",
                            "model": "opus55high",
                            "model_id": "anthropic/claude-opus-5.5",
                        }
                    ]
                }
            }
        },
    )
    with pytest.raises(sc.SynthConfigError) as exc_rt:
        sc.load_project_policy(repo_rt)
    assert exc_rt.value.exit_code == 2
    assert exc_rt.value.code == "invalid-policy"


# --------------------------------------------------------------------------------------------------
# V-01 (d): runner-profiles.json roles map untouched & --role generate=x exits 2 (AC-60, R-14)
# --------------------------------------------------------------------------------------------------


def test_runner_profiles_roles_untouched_and_role_generate_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(
        cfg_dir / "runner-profiles.json", include_roles=True
    )
    before_bytes = profiles_path.read_text(encoding="utf-8")
    prefs_path = cfg_dir / "synth-preferences.json"
    repo = _make_repo(tmp_path)

    # Roster set + resolve never touches runner-profiles.json or its roles map
    sc.config_roster_set(
        "duo",
        ["opus=opus-high:opus55high", "sol=sol-med:gpt61solmedium"],
        roles={"synthesize": "opus", "verify": "sol"},
        set_default=True,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        repo_root=repo,
        oc_catalog_probe=_default_oc_catalog,
        host_capability_checker=_ok_ro_checker,
        apply=True,
    )
    assert profiles_path.read_text(encoding="utf-8") == before_bytes
    loaded_profiles = rp.load(profiles_path)
    assert dict(loaded_profiles.roles) == {
        "write-prose": "opus-high",
        "verify": "sol-med",
    }

    # --role generate=x exits 2
    with pytest.raises(sc.SynthConfigError) as exc_gen:
        sc.resolve_synth_config(
            repo_root=repo,
            roles=["generate=opus"],
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_gen.value.exit_code == 2
    assert exc_gen.value.code == "invalid-role"

    # --only subset recomputes default stage roles and refuses explicit --role naming dropped label
    res_only = sc.resolve_synth_config(
        repo_root=repo,
        only="sol",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert [p.label for p in res_only.participants] == ["sol"]
    assert res_only.roles.synthesize is None
    assert res_only.roles.synth_refine == "sol"
    assert res_only.roles.verify == "sol"

    with pytest.raises(sc.SynthConfigError) as exc_dropped:
        sc.resolve_synth_config(
            repo_root=repo,
            only="sol",
            roles=["verify=opus"],
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_dropped.value.exit_code == 2
    assert exc_dropped.value.code == "invalid-role"


# --------------------------------------------------------------------------------------------------
# V-01 (e): --config ignores synth-preferences.json, preserves budgets, flags override (R-19a)
# --------------------------------------------------------------------------------------------------


def test_frozen_config_ignores_prefs_preserves_budgets_and_allows_flag_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(cfg_dir / "runner-profiles.json")
    prefs_path = cfg_dir / "synth-preferences.json"
    repo = _make_repo(tmp_path)

    # First build a resolved config with custom budgets and allow_reduced=True
    sc.config_roster_set(
        "trio",
        [
            "opus=opus-high:opus55high",
            "gem=agy-gem:gemini38flashhigh",
        ],
        budgets={"gem": {"task_size": "small", "max_input_tokens": 60000}},
        set_default=True,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        repo_root=repo,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
        apply=True,
    )
    initial = sc.resolve_synth_config(
        repo_root=repo,
        mode="thorough",
        gates="each",
        allow_reduced=True,
        max_dispatches=35,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    exported = sc.export_frozen_config(initial)
    frozen_path = tmp_path / "frozen.json"
    frozen_path.write_text(json.dumps(exported, indent=2) + "\n", encoding="utf-8")

    # Corrupt / break synth-preferences.json with unsupported schema_version: 99!
    # --config MUST NOT read synth-preferences.json at all.
    prefs_path.write_text(json.dumps({"schema_version": 99}), encoding="utf-8")

    replayed = sc.resolve_synth_config(
        repo_root=repo,
        config_file=frozen_path,
        max_dispatches=25,  # explicit flag override
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert replayed.from_frozen_config is True
    assert replayed.mode == "thorough"
    assert replayed.value_sources["mode"] == "config"
    assert replayed.gates == "each"
    assert replayed.value_sources["gates"] == "config"
    assert replayed.allow_reduced is True
    assert replayed.value_sources["allow_reduced"] == "config"
    assert replayed.max_dispatches == 25
    assert replayed.value_sources["max_dispatches"] == "flag"
    gem_p = next(p for p in replayed.participants if p.label == "gem")
    assert gem_p.budget_overrides["task_size"] == "small"
    assert gem_p.budget_overrides["max_input_tokens"] == 60000
    assert gem_p.budget_source == "config"


def test_model_diversity_computed_for_shared_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(cfg_dir / "runner-profiles.json")
    repo = _make_repo(tmp_path)

    resolved = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=[
            "a=opus-high:opus55high",
            "b=opus-high:opus55high",
        ],
        prefs_path=cfg_dir / "synth-preferences.json",
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert resolved.distinct_model_count == 1
    assert resolved.model_diversity == "1 of 2"


# --------------------------------------------------------------------------------------------------
# V-02 (a): nonexistent/model-less profile & uncataloged model refusal unless --allow-uncataloged (AC-9)
# --------------------------------------------------------------------------------------------------


def test_profile_unresolved_and_catalog_missing_behavior(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(cfg_dir / "runner-profiles.json")
    repo = _make_repo(tmp_path)

    # Nonexistent profile fails at preview with profile-unresolved
    with pytest.raises(sc.SynthConfigError) as exc_missing:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=["opus=does-not-exist:opus55high"],
            prefs_path=cfg_dir / "synth-preferences.json",
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_ok_ro_checker,
            apply=False,
        )
    assert exc_missing.value.exit_code == 2
    assert exc_missing.value.code == "profile-unresolved"

    # Model-less resolved launch fails with profile-unresolved
    empty_model_launch = rp.ResolvedLaunch(
        runner="oc",
        model=None,
        variant=None,
        agent=None,
        validate=False,
        requested_profile="opus-high",
        applied_profile="opus-high",
        config_source=str(profiles_path),
        config_present=True,
        config_digest="deadbeef",
        provenance={"runner": "profile", "model": "host-default"},
    )
    monkeypatch.setattr(rp, "resolve", lambda cfg, **kw: empty_model_launch)
    with pytest.raises(sc.SynthConfigError) as exc_modelless:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=["opus=opus-high:opus55high"],
            prefs_path=cfg_dir / "synth-preferences.json",
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_ok_ro_checker,
            apply=False,
        )
    assert exc_modelless.value.exit_code == 2
    assert exc_modelless.value.code == "profile-unresolved"
    monkeypatch.undo()

    # Uncataloged model is marked catalog-missing in preview, refused on --apply, allowed with --allow-uncataloged
    preview = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=["opus=opus-high:opus55high"],
        prefs_path=cfg_dir / "synth-preferences.json",
        profiles_path=profiles_path,
        oc_catalog_probe=lambda: ("openai/gpt-6.1-sol",),
        host_capability_checker=_ok_ro_checker,
        apply=False,
    )
    assert preview.participants[0].capability.verdict == "catalog-missing"
    assert "catalog-missing" in preview.warnings

    with pytest.raises(sc.SynthConfigError) as exc_uncat:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=["opus=opus-high:opus55high"],
            prefs_path=cfg_dir / "synth-preferences.json",
            profiles_path=profiles_path,
            oc_catalog_probe=lambda: ("openai/gpt-6.1-sol",),
            host_capability_checker=_ok_ro_checker,
            apply=True,
        )
    assert exc_uncat.value.exit_code == 2
    assert exc_uncat.value.code == "catalog-missing"
    assert "--allow-uncataloged opus" in exc_uncat.value.message

    allowed = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=["opus=opus-high:opus55high"],
        allow_uncataloged=["opus"],
        prefs_path=cfg_dir / "synth-preferences.json",
        profiles_path=profiles_path,
        oc_catalog_probe=lambda: ("openai/gpt-6.1-sol",),
        host_capability_checker=_ok_ro_checker,
        apply=True,
    )
    assert allowed.participants[0].capability.uncataloged_allowed is True
    assert allowed.participants[0].capability.verdict == "confirmable"


# --------------------------------------------------------------------------------------------------
# V-02 (b): codex participant refused with ace-unsupported naming deferral & import --returns (AC-11)
# --------------------------------------------------------------------------------------------------


def test_codex_participant_refused_with_ace_unsupported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(
        cfg_dir / "runner-profiles.json", include_codex=True
    )
    repo = _make_repo(tmp_path)

    with pytest.raises(sc.SynthConfigError) as exc_info:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=["sol=codex-pro:gpt61solmedium"],
            prefs_path=cfg_dir / "synth-preferences.json",
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_ok_ro_checker,
            apply=False,
        )
    assert exc_info.value.exit_code == 2
    assert exc_info.value.code == "ace-unsupported"
    assert "release 1" in exc_info.value.message.lower()
    assert "--prepare-only" in exc_info.value.message
    assert "import --returns" in exc_info.value.message


# --------------------------------------------------------------------------------------------------
# V-02 (c): agy effort requested-unconfirmable, effort-ambiguous, R-80 fields, read_only refused
# --------------------------------------------------------------------------------------------------


def test_agy_effort_warnings_r80_fields_and_read_only_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    repo = _make_repo(tmp_path)

    # Matching suffix ('high') and variant ('high'): NO effort-ambiguous warning
    profiles_match = _write_profiles(
        cfg_dir / "profiles-match.json",
        agy_model="gemini-3.8-flash-high",
        agy_variant="high",
    )
    res_match = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=[
            "opus=opus-high:opus55high",
            "gem=agy-gem:gemini38flashhigh",
        ],
        prefs_path=cfg_dir / "synth-preferences.json",
        profiles_path=profiles_match,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    opus_cap = res_match.participants[0].capability
    gem_cap = res_match.participants[1].capability

    assert opus_cap.verdict == "confirmable"
    assert opus_cap.isolation == "enforced"
    assert opus_cap.out_of_worktree_access == "denied"
    assert opus_cap.worktree_isolation == "enforced"
    assert opus_cap.write_confinement == "detected (tracked paths and inputs only)"
    assert opus_cap.network == "not-controlled"
    assert opus_cap.provider == "anthropic"

    assert gem_cap.verdict == "requested-unconfirmable"
    assert gem_cap.effort_verdict == "requested-unconfirmable"
    assert gem_cap.isolation == "instruction-only"
    assert gem_cap.out_of_worktree_access == "not-controlled"
    assert gem_cap.worktree_isolation == "enforced"
    assert gem_cap.write_confinement == "detected (tracked paths and inputs only)"
    assert gem_cap.network == "not-controlled"
    assert gem_cap.provider == "google"
    assert "effort-ambiguous" not in gem_cap.warnings
    assert "effort-ambiguous" not in res_match.warnings

    # Mismatched suffix ('high') and variant ('low'): emits effort-ambiguous and records both
    profiles_mismatch = _write_profiles(
        cfg_dir / "profiles-mismatch.json",
        agy_model="gemini-3.8-flash-high",
        agy_variant="low",
    )
    res_mismatch = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=["gem=agy-gem:gemini38flashhigh"],
        prefs_path=cfg_dir / "synth-preferences.json",
        profiles_path=profiles_mismatch,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    gem_mis = res_mismatch.participants[0].capability
    assert "effort-ambiguous" in gem_mis.warnings
    assert "effort-ambiguous" in res_mismatch.warnings
    assert gem_mis.requested_model_effort == "high"
    assert gem_mis.requested_variant == "low"

    # Unsatisfied host_sandbox_profile read_only verdict produces refused & exits 2
    p_cfg = rp.load(profiles_match)
    launch = sc.resolve_participant_launch(p_cfg, "opus-high")
    cap_refused = sc.assess_participant_capability(
        sc.ParticipantSpec(label="opus", profile="opus-high", model="opus55high"),
        launch,
        catalog_models=_default_oc_catalog(),
        host_capability_checker=_refused_ro_checker,
    )
    assert cap_refused.verdict == "refused"
    assert cap_refused.read_only_satisfied is False

    with pytest.raises(sc.SynthConfigError) as exc_ro:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=["opus=opus-high:opus55high"],
            prefs_path=cfg_dir / "synth-preferences.json",
            profiles_path=profiles_match,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_refused_ro_checker,
        )
    assert exc_ro.value.exit_code == 2
    assert exc_ro.value.code == "capability-refused"


def test_agy_catalog_probe_uses_shell_false_and_strips_ansi() -> None:
    calls: List[tuple[Sequence[str], bool]] = []

    def fake_runner(
        argv: Sequence[str], **kwargs: Any
    ) -> subprocess.CompletedProcess[str]:
        calls.append((list(argv), bool(kwargs.get("shell", False))))
        return subprocess.CompletedProcess(
            args=list(argv),
            returncode=0,
            stdout="\x1b[32mgemini-3.8-flash-high\x1b[0m  Gemini 3.8 Flash High\n",
            stderr="",
        )

    models = sc.discover_agy_catalog("agy", runner=fake_runner)
    assert models == ("gemini-3.8-flash-high",)
    assert calls == [(["agy", "models"], False)]


# --------------------------------------------------------------------------------------------------
# V-02 (d) & (e): unknown/reconciliation/ACE model tokens (AC-42) and --synthesizers (AC-64)
# --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_token",
    [
        "brandnewmodel99",
        "reconciliation",
        "opencode",
        "agy",
        "codex",
        "claude",
        "BAD_TOKEN!",
    ],
)
def test_unknown_reconciliation_or_ace_model_token_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad_token: str
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(cfg_dir / "runner-profiles.json")
    repo = _make_repo(tmp_path)

    with pytest.raises(sc.SynthConfigError) as exc_info:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=[f"opus=opus-high:{bad_token}"],
            prefs_path=cfg_dir / "synth-preferences.json",
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_info.value.exit_code == 2
    assert exc_info.value.code == "token-unknown"
    assert "aw research add-model" in exc_info.value.message
    assert "--apply" in exc_info.value.message


def test_with_missing_token_refused_without_deriving() -> None:
    with pytest.raises(sc.SynthConfigError) as exc_info:
        sc.parse_participant_spec("opus=opus-high")
    assert exc_info.value.exit_code == 2
    assert exc_info.value.code == "token-unknown"


def test_parse_synthesizers_and_multi_synthesizer_resolution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(cfg_dir / "runner-profiles.json")
    prefs_path = cfg_dir / "synth-preferences.json"
    repo = _make_repo(tmp_path)

    # parse_synthesizers happy paths
    assert sc.parse_synthesizers(None) == ()
    assert sc.parse_synthesizers("opus,sol") == ("opus", "sol")
    assert sc.parse_synthesizers(" sol , opus ") == ("sol", "opus")
    assert sc.parse_synthesizers(["opus", "sol"]) == ("opus", "sol")
    assert sc.parse_synthesizers(["opus,gem", "sol"]) == ("opus", "gem", "sol")

    # parse_synthesizers refusals -> exit 2 invalid-synthesizers
    for bad_syn in (
        "",
        "   ",
        [],
        [""],
        "opus,,sol",
        "opus,opus",
        "BAD!,sol",
        "1bad,sol",
    ):
        with pytest.raises(sc.SynthConfigError) as exc_bad:
            sc.parse_synthesizers(bad_syn)
        assert exc_bad.value.exit_code == 2
        assert exc_bad.value.code == "invalid-synthesizers"

    # Single label points caller to --role synthesize=<label>
    with pytest.raises(sc.SynthConfigError) as exc_one:
        sc.parse_synthesizers("opus")
    assert exc_one.value.exit_code == 2
    assert exc_one.value.code == "invalid-synthesizers"
    assert "--role synthesize=" in exc_one.value.message

    trio = [
        "opus=opus-high:opus55high",
        "gem=agy-gem:gemini38flashhigh",
        "sol=sol-med:gpt61solmedium",
    ]

    # 1. Auto selection mode defaults select and synth-refine to first non-synthesizer ('gem')
    res_auto = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=trio,
        synthesizers="opus,sol",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert res_auto.synthesizers == ("opus", "sol")
    assert res_auto.selection_mode == "auto"
    assert res_auto.value_sources["synthesizers"] == "flag"
    assert res_auto.value_sources["selection_mode"] == "builtin"
    assert res_auto.roles.synthesize is None
    assert res_auto.roles.select == "gem"
    assert res_auto.value_sources["roles.select"] == "builtin"
    assert res_auto.roles.synth_refine == "gem"
    assert res_auto.roles.verify == "gem"
    as_dict = res_auto.to_dict()
    assert as_dict["synthesizers"] == ["opus", "sol"]
    assert as_dict["selection_mode"] == "auto"
    assert as_dict["roles"]["select"] == "gem"

    # 2. Explicit --role select=<label> overrides default selector (even if in synthesizers)
    res_exp_sel = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=trio,
        synthesizers="opus,sol",
        roles=["select=opus"],
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert res_exp_sel.roles.select == "opus"
    assert res_exp_sel.value_sources["roles.select"] == "flag"

    # 3. All active participants in synthesizers (2-participant roster) -> select=None human fallback
    res_all_syn = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=[
            "opus=opus-high:opus55high",
            "sol=sol-med:gpt61solmedium",
        ],
        synthesizers="opus,sol",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert res_all_syn.synthesizers == ("opus", "sol")
    assert res_all_syn.selection_mode == "auto"
    assert res_all_syn.roles.synthesize is None
    assert res_all_syn.roles.select is None
    assert res_all_syn.roles.synth_refine == "opus"

    # 4. --selection-mode human and --gates each leave roles.select=None
    res_human = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=trio,
        synthesizers="opus,sol",
        selection_mode="human",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert res_human.selection_mode == "human"
    assert res_human.value_sources["selection_mode"] == "flag"
    assert res_human.roles.select is None

    res_each = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=trio,
        synthesizers="opus,sol",
        gates="each",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert res_each.selection_mode == "auto"
    assert res_each.roles.select is None

    # 5. Saved preferences roster roles.synthesize is superseded cleanly; roster roles.select applies
    sc.config_roster_set(
        "trio-roles",
        trio,
        roles={"synthesize": "opus", "select": "sol"},
        set_default=True,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        repo_root=repo,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
        apply=True,
    )
    res_from_roster = sc.resolve_synth_config(
        repo_root=repo,
        roster="trio-roles",
        synthesizers="opus,gem",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert res_from_roster.roles.synthesize is None
    assert res_from_roster.roles.select == "sol"
    assert res_from_roster.value_sources["roles.select"] == "roster:trio-roles"

    # CLI --selection-mode human or --gates each ignores saved roster roles.select
    res_roster_human = sc.resolve_synth_config(
        repo_root=repo,
        roster="trio-roles",
        synthesizers="opus,gem",
        selection_mode="human",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert res_roster_human.roles.select is None

    res_roster_each = sc.resolve_synth_config(
        repo_root=repo,
        roster="trio-roles",
        synthesizers="opus,gem",
        gates="each",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert res_roster_each.roles.select is None

    # Single-synthesizer resolution with saved roster remains unchanged
    res_single = sc.resolve_synth_config(
        repo_root=repo,
        roster="trio-roles",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert res_single.synthesizers == ()
    assert res_single.selection_mode == "auto"
    assert res_single.roles.synthesize == "opus"
    assert res_single.roles.select is None


def test_multi_synthesizer_validation_order_refusals_and_frozen_round_trip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(cfg_dir / "runner-profiles.json")
    prefs_path = cfg_dir / "synth-preferences.json"
    repo = _make_repo(tmp_path)

    trio = [
        "opus=opus-high:opus55high",
        "gem=agy-gem:gemini38flashhigh",
        "sol=sol-med:gpt61solmedium",
    ]
    solo = ["opus=opus-high:opus55high"]

    # Invalid selection_mode -> exit 2 invalid-selection-mode
    with pytest.raises(sc.SynthConfigError) as exc_sm:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=trio,
            synthesizers="opus,sol",
            selection_mode="majority",
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            agy_catalog_probe=_default_agy_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_sm.value.exit_code == 2
    assert exc_sm.value.code == "invalid-selection-mode"

    # (b) Active synthesizers + explicit --role synthesize -> conflicting-synthesizer-flags
    # Even with solo participant, (b) fires before (d)
    with pytest.raises(sc.SynthConfigError) as exc_conf_syn:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=solo,
            synthesizers="opus,sol",
            roles=["synthesize=opus"],
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_conf_syn.value.exit_code == 2
    assert exc_conf_syn.value.code == "conflicting-synthesizer-flags"

    # (c) selection_mode == "human" + explicit --role select -> conflicting-selection-flags
    with pytest.raises(sc.SynthConfigError) as exc_conf_sel:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=trio,
            synthesizers="opus,sol",
            selection_mode="human",
            roles=["select=gem"],
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            agy_catalog_probe=_default_agy_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_conf_sel.value.exit_code == 2
    assert exc_conf_sel.value.code == "conflicting-selection-flags"

    # (d) N == 1 without hidden incumbent -> synthesizers-requires-multiple-sources (before (e))
    with pytest.raises(sc.SynthConfigError) as exc_src:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=solo,
            synthesizers="opus,sol",
            has_hidden_incumbent=False,
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_src.value.exit_code == 2
    assert exc_src.value.code == "synthesizers-requires-multiple-sources"

    # (e) With hidden incumbent (2 sources) on solo roster, (d) passes and (e) refuses unknown 'sol'
    with pytest.raises(sc.SynthConfigError) as exc_inc_unk:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=solo,
            synthesizers="opus,sol",
            has_hidden_incumbent=True,
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_inc_unk.value.exit_code == 2
    assert exc_inc_unk.value.code == "invalid-synthesizers"

    # (e) Unknown label or label excluded by --only -> invalid-synthesizers
    with pytest.raises(sc.SynthConfigError) as exc_only_miss:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=trio,
            only="opus,gem",
            synthesizers="opus,sol",
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            agy_catalog_probe=_default_agy_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_only_miss.value.exit_code == 2
    assert exc_only_miss.value.code == "invalid-synthesizers"

    # Frozen config round-trip: single-synthesizer export omits synthesizers/selection_mode/roles.select
    res_single = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=trio,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    exp_single = sc.export_frozen_config(res_single)
    assert "synthesizers" not in exp_single
    assert "selection_mode" not in exp_single
    assert "select" not in exp_single["roles"]

    # Multi-synthesizer frozen config round-trip + CLI override precedence
    res_multi = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=trio,
        synthesizers="opus,sol",
        selection_mode="auto",
        roles=["select=gem"],
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    exp_multi = sc.export_frozen_config(res_multi)
    assert exp_multi["synthesizers"] == ["opus", "sol"]
    assert exp_multi["selection_mode"] == "auto"
    assert exp_multi["roles"]["select"] == "gem"
    assert "synthesize" not in exp_multi["roles"]

    frozen_path = tmp_path / "frozen-multi.json"
    frozen_path.write_text(json.dumps(exp_multi, indent=2) + "\n", encoding="utf-8")
    loaded = sc.load_frozen_config(frozen_path, repo_root=repo)
    assert loaded["synthesizers"] == ("opus", "sol")
    assert loaded["selection_mode"] == "auto"
    assert loaded["roster"].roles["select"] == "gem"

    re_resolved = sc.resolve_synth_config(
        repo_root=repo,
        config_file=frozen_path,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert re_resolved.synthesizers == ("opus", "sol")
    assert re_resolved.selection_mode == "auto"
    assert re_resolved.roles.select == "gem"
    assert re_resolved.value_sources["synthesizers"] == "config"
    assert re_resolved.value_sources["selection_mode"] == "config"
    assert re_resolved.value_sources["roles.select"] == "config"

    # CLI overrides on frozen config: --selection-mode human ignores frozen roles.select
    re_human = sc.resolve_synth_config(
        repo_root=repo,
        config_file=frozen_path,
        selection_mode="human",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert re_human.selection_mode == "human"
    assert re_human.value_sources["selection_mode"] == "flag"
    assert re_human.roles.select is None

    # CLI --gates each ignores frozen roles.select
    re_each = sc.resolve_synth_config(
        repo_root=repo,
        config_file=frozen_path,
        gates="each",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert re_each.roles.select is None

    # CLI --role synthesize against frozen multi-synth config refused
    with pytest.raises(sc.SynthConfigError) as exc_frz_syn:
        sc.resolve_synth_config(
            repo_root=repo,
            config_file=frozen_path,
            roles=["synthesize=opus"],
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            agy_catalog_probe=_default_agy_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_frz_syn.value.exit_code == 2
    assert exc_frz_syn.value.code == "conflicting-synthesizer-flags"

    # Frozen config containing BOTH synthesizers and roles.synthesize refused on load
    bad_both_path = tmp_path / "frozen-conflict.json"
    bad_both_doc = dict(exp_multi)
    bad_both_doc["roles"] = dict(exp_multi["roles"], synthesize="opus")
    bad_both_path.write_text(json.dumps(bad_both_doc), encoding="utf-8")
    with pytest.raises(sc.SynthConfigError) as exc_bad_both:
        sc.load_frozen_config(bad_both_path, repo_root=repo)
    assert exc_bad_both.value.exit_code == 2
    assert exc_bad_both.value.code == "conflicting-synthesizer-flags"

    # Frozen config with invalid selection_mode refused on load
    bad_sm_path = tmp_path / "frozen-bad-sm.json"
    bad_sm_doc = dict(exp_multi, selection_mode="bogus")
    bad_sm_path.write_text(json.dumps(bad_sm_doc), encoding="utf-8")
    with pytest.raises(sc.SynthConfigError) as exc_bad_sm:
        sc.load_frozen_config(bad_sm_path, repo_root=repo)
    assert exc_bad_sm.value.exit_code == 2
    assert exc_bad_sm.value.code == "invalid-selection-mode"

    # Frozen config with selection_mode: human + CLI --role select -> conflicting-selection-flags
    exp_human = sc.export_frozen_config(re_human)
    assert exp_human["selection_mode"] == "human"
    assert "select" not in exp_human["roles"]
    frozen_human_path = tmp_path / "frozen-human.json"
    frozen_human_path.write_text(json.dumps(exp_human), encoding="utf-8")
    with pytest.raises(sc.SynthConfigError) as exc_frz_sel:
        sc.resolve_synth_config(
            repo_root=repo,
            config_file=frozen_human_path,
            roles=["select=gem"],
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            agy_catalog_probe=_default_agy_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_frz_sel.value.exit_code == 2
    assert exc_frz_sel.value.code == "conflicting-selection-flags"


def test_precedence_rotation_roster_bounds_config_show_and_kiro_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_profiles(
        cfg_dir / "runner-profiles.json",
        extra_profiles={
            "kiro-pro": {
                "runner": "kiro",
                "model": "claude-sonnet-4",
                "effort": "high",
            }
        },
    )
    prefs_path = cfg_dir / "synth-preferences.json"
    repo = _make_repo(tmp_path)

    # kiro participant refused with ace-unsupported
    with pytest.raises(sc.SynthConfigError) as exc_kiro:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=["k=kiro-pro:sonnet5high"],
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_kiro.value.exit_code == 2
    assert exc_kiro.value.code == "ace-unsupported"

    # --roster and --with together refused
    with pytest.raises(sc.SynthConfigError) as exc_both:
        sc.resolve_synth_config(
            repo_root=repo,
            roster="trio",
            with_participants=["opus=opus-high:opus55high"],
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_both.value.exit_code == 2

    # Save trio roster, set user defaults and modes.thorough overrides
    sc.config_roster_set(
        "trio",
        [
            "opus=opus-high:opus55high",
            "gem=agy-gem:gemini38flashhigh",
            "sol=sol-med:gpt61solmedium",
        ],
        set_default=True,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        repo_root=repo,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
        apply=True,
    )
    sc.config_set(
        "defaults.gates", "each", prefs_path=prefs_path, repo_root=repo, apply=True
    )
    sc.config_set(
        "modes.thorough.refine_cap",
        2,
        prefs_path=prefs_path,
        repo_root=repo,
        apply=True,
    )

    # Verify precedence sources: flag > roster:trio > user-defaults > modes.thorough > builtin
    res = sc.resolve_synth_config(
        repo_root=repo,
        max_dispatches=33,  # flag
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert res.value_sources["max_dispatches"] == "flag"
    assert res.value_sources["roster"] == "roster:trio"
    assert res.value_sources["gates"] == "user-defaults"
    assert res.value_sources["refine_cap"] == "modes.thorough"
    assert res.value_sources["retry_budget"] == "builtin"
    # Cross-review rotation (i + 1) mod N in thorough mode with N=3
    assert dict(res.roles.refine_reviewers) == {
        "opus": "gem",
        "gem": "sol",
        "sol": "opus",
    }

    # --review self sets self-review
    res_self = sc.resolve_synth_config(
        repo_root=repo,
        review="self",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert dict(res_self.roles.refine_reviewers) == {
        "opus": "opus",
        "gem": "gem",
        "sol": "sol",
    }

    # --role refine=sol routes all candidate reviews to sol
    res_ref = sc.resolve_synth_config(
        repo_root=repo,
        roles=["refine=sol"],
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert dict(res_ref.roles.refine_reviewers) == {
        "opus": "sol",
        "gem": "sol",
        "sol": "sol",
    }

    # Explicit --review cross flag overrides a roster-level roles.refine binding (flag > roster)
    sc.config_roster_set(
        "trio-fixed-refine",
        [
            "opus=opus-high:opus55high",
            "gem=agy-gem:gemini38flashhigh",
            "sol=sol-med:gpt61solmedium",
        ],
        roles={"refine": "sol"},
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        repo_root=repo,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
        apply=True,
    )
    res_roster_refine = sc.resolve_synth_config(
        repo_root=repo,
        roster="trio-fixed-refine",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert dict(res_roster_refine.roles.refine_reviewers) == {
        "opus": "sol",
        "gem": "sol",
        "sol": "sol",
    }
    res_flag_cross = sc.resolve_synth_config(
        repo_root=repo,
        roster="trio-fixed-refine",
        review="cross",
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert dict(res_flag_cross.roles.refine_reviewers) == {
        "opus": "gem",
        "gem": "sol",
        "sol": "opus",
    }
    assert res_flag_cross.value_sources["roles.refine"] == "flag"

    # config_show inspects resolved roster read-only
    shown = sc.config_show(
        repo_root=repo,
        prefs_path=prefs_path,
        profiles_path=profiles_path,
        oc_catalog_probe=_default_oc_catalog,
        agy_catalog_probe=_default_agy_catalog,
        host_capability_checker=_ok_ro_checker,
    )
    assert shown["preferences_present"] is True
    assert shown["resolved"]["roster_name"] == "trio"

    # Unknown --only label and empty --only refused
    with pytest.raises(sc.SynthConfigError) as exc_only:
        sc.resolve_synth_config(
            repo_root=repo,
            only="missing",
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            agy_catalog_probe=_default_agy_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_only.value.exit_code == 2

    with pytest.raises(sc.SynthConfigError) as exc_empty_only:
        sc.parse_only_labels("")
    assert exc_empty_only.value.exit_code == 2

    # Roster count > 12 refused
    too_many = [f"p{i}=opus-high:opus55high" for i in range(13)]
    with pytest.raises(sc.SynthConfigError) as exc_13:
        sc.resolve_synth_config(
            repo_root=repo,
            with_participants=too_many,
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_13.value.exit_code == 2

    # --config STILL enforces project policy ceilings
    exported = sc.export_frozen_config(res)
    frozen_path = tmp_path / "frozen-policy.json"
    frozen_path.write_text(json.dumps(exported), encoding="utf-8")
    strict_repo = _make_repo(tmp_path / "strict", {"max_participants": 2})
    with pytest.raises(sc.SynthConfigError) as exc_fpol:
        sc.resolve_synth_config(
            repo_root=strict_repo,
            config_file=frozen_path,
            prefs_path=prefs_path,
            profiles_path=profiles_path,
            oc_catalog_probe=_default_oc_catalog,
            agy_catalog_probe=_default_agy_catalog,
            host_capability_checker=_ok_ro_checker,
        )
    assert exc_fpol.value.exit_code == 2
    assert exc_fpol.value.code == "policy-ceiling"
