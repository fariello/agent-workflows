"""Behavioral tests for IPD 67ras-gic15 (spec 37jip-mej96 R-11, R-81b, R-91, OQ-8).

Covers:
- Antigravity (`agy`) profile `variant` support (AGY_VARIANTS closed vocabulary on both
  `parse_profile` and `resolve`, `aw agy profile add --variant`, schema-2 backward compatibility)
- Starter research model tokens (`opus55high`, `gpt61solmedium`, `gemini38flashhigh`) in
  shipped package data without a repo override file
- `aw specs set --from-spec` (both positional and `--status` spellings) and `aw set --from-spec`,
  including clearing with `-` and exit-2 refusal (with structured `--agent` envelope) on
  unresolvable spec IDs
- `aw specs new --set <setid> --order <NN> --apply` writing matching order in filename and
  metadata log, setid length guard, and exit-2 refusal on out-of-range `--order`
- `aw runs` viewer tolerance for synth `action: dispatch` queue items (`driver.id == "synth"`,
  `id6: null`, published `id6`, `stage`/`participant`, `Landed: n/a`, zero missing-artifact
  findings, and `audit_row_is_issue == audit.has_discrepancy`)
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from agent_workflows import (
    artifact_audit,
    artifact_meta,
    cli,
    model_vocab,
    run_viewer,
    runner_profiles,
    runner_shared,
)
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _run_cli(
    argv: list[str],
    *,
    env_overrides: dict[str, str] | None = None,
    cwd: Path | None = None,
) -> tuple[int, str, str]:
    """Invoke ``cli.main`` in-process, capturing stdout, stderr, and exit code."""
    buf_out = io.StringIO()
    buf_err = io.StringIO()
    old_cwd = os.getcwd()
    try:
        if cwd is not None:
            os.chdir(cwd)
        env_ctx = (
            mock.patch.dict(os.environ, env_overrides, clear=False)
            if env_overrides
            else contextlib.nullcontext()
        )
        with (
            env_ctx,
            contextlib.redirect_stdout(buf_out),
            contextlib.redirect_stderr(buf_err),
        ):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 1
    finally:
        os.chdir(old_cwd)
    return rc, buf_out.getvalue(), buf_err.getvalue()


def _init_git_repo(repo_root: Path) -> None:
    subprocess.run(["git", "init"], cwd=repo_root, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.name", "Tester"],
        cwd=repo_root,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "tester@example.com"],
        cwd=repo_root,
        check=True,
        capture_output=True,
    )
    (repo_root / ".aw" / "records" / "specs" / "draft").mkdir(
        parents=True, exist_ok=True
    )
    (repo_root / ".aw" / "records" / "plans" / "pending").mkdir(
        parents=True, exist_ok=True
    )
    (repo_root / ".aw" / "records" / "runs").mkdir(parents=True, exist_ok=True)


# --------------------------------------------------------------------------------------
# E-01 / V-01: agy profile variants and shipped starter model tokens (37jip-mej96 R-11, OQ-8)
# --------------------------------------------------------------------------------------


def test_agy_profile_add_with_variant_and_resolve(tmp_path: Path) -> None:
    """`aw agy profile add ... --variant high` stores, loads, and resolves cleanly."""
    cfg_dir = tmp_path / "xdg-config"
    env = {
        "XDG_CONFIG_HOME": str(cfg_dir),
        "AW_CONFIG_DIR": str(cfg_dir / "aw"),
    }
    rc, out, err = _run_cli(
        [
            "agy",
            "profile",
            "add",
            "agy-gem",
            "--model",
            "gemini-3.8-flash-high",
            "--variant",
            "high",
        ],
        env_overrides=env,
    )
    assert rc == 0, f"stdout={out!r} stderr={err!r}"

    store_file = cfg_dir / "aw" / runner_profiles.STORE_NAME
    assert store_file.is_file()
    raw_doc = json.loads(store_file.read_text(encoding="utf-8"))
    assert raw_doc["schema_version"] == 3
    assert runner_profiles.SCHEMA_VERSION == 3
    assert raw_doc["profiles"]["agy-gem"] == {
        "runner": "agy",
        "model": "gemini-3.8-flash-high",
        "variant": "high",
    }

    loaded = runner_profiles.load(store_file)
    resolved = runner_profiles.resolve(loaded, runner="agy", profile="agy-gem")
    assert resolved.runner == "agy"
    assert resolved.model == "gemini-3.8-flash-high"
    assert resolved.variant == "high"
    assert resolved.validate is True


def test_agy_variant_validation_and_schema2_compat(tmp_path: Path) -> None:
    """Invalid agy variants fail on both parse_profile and resolve; schema-2 loads unchanged."""
    assert runner_profiles.AGY_VARIANTS == ("low", "medium", "high", "xhigh", "max")

    for good in runner_profiles.AGY_VARIANTS:
        prof = runner_profiles.parse_profile(
            "agy-ok",
            {"runner": "agy", "model": "gemini-3.8-flash-high", "variant": good},
        )
        assert prof.variant == good
        res = runner_profiles.resolve(
            runner_profiles.empty_config(), runner="agy", variant=good
        )
        assert res.variant == good

    for bad in ("invalid", "ultra", "HIGH", "extreme"):
        with pytest.raises(runner_profiles.ProfileSchemaError):
            runner_profiles.parse_profile(
                "agy-bad",
                {"runner": "agy", "model": "gemini-3.8-flash-high", "variant": bad},
            )
        with pytest.raises(runner_profiles.ProfileSchemaError):
            runner_profiles.resolve(
                runner_profiles.empty_config(), runner="agy", variant=bad
            )

    cfg_dir = tmp_path / "xdg-bad"
    env = {
        "XDG_CONFIG_HOME": str(cfg_dir),
        "AW_CONFIG_DIR": str(cfg_dir / "aw"),
    }
    rc, _out, err = _run_cli(
        [
            "agy",
            "profile",
            "add",
            "agy-bad",
            "--model",
            "gemini-3.8-flash-high",
            "--variant",
            "ultra",
        ],
        env_overrides=env,
    )
    assert rc == 2
    assert "agy" in err
    assert not (cfg_dir / "aw" / runner_profiles.STORE_NAME).exists()

    # Schema-2 profile store loads unchanged without bumping schema_version.
    schema2_file = tmp_path / "runner-profiles.json"
    schema2_doc = {
        "schema_version": 2,
        "defaults": {"profiles": {"oc": "gem"}, "validate": False},
        "profiles": {
            "gem": {
                "runner": "oc",
                "model": "google/gemini-3.8-flash",
                "variant": "high",
            },
            "agy-v2": {
                "runner": "agy",
                "model": "gemini-3.8-flash-high",
                "variant": "medium",
            },
        },
    }
    schema2_file.write_text(json.dumps(schema2_doc), encoding="utf-8")
    loaded = runner_profiles.load(schema2_file)
    assert loaded.schema_version == 2
    res_agy = runner_profiles.resolve(loaded, runner="agy", profile="agy-v2")
    assert res_agy.model == "gemini-3.8-flash-high"
    assert res_agy.variant == "medium"


def test_starter_model_tokens_in_package_data_without_repo_override(
    tmp_path: Path,
) -> None:
    """`model_vocab.load()` recognizes opus55high, gpt61solmedium, and gemini38flashhigh cleanly."""
    clean_repo = tmp_path / "clean-repo"
    clean_repo.mkdir()
    user_cfg = tmp_path / "empty-user-cfg"
    user_cfg.mkdir()

    model_vocab.invalidate_cache()
    try:
        pkg_models, _ = model_vocab.load(None, user_config_dir=user_cfg)
        repo_models, _ = model_vocab.load(clean_repo, user_config_dir=user_cfg)
    finally:
        model_vocab.invalidate_cache()

    for token in ("opus55high", "gpt61solmedium", "gemini38flashhigh"):
        assert token in pkg_models
        assert token in repo_models


# --------------------------------------------------------------------------------------
# E-02 / V-02: aw specs set --from-spec, aw set --from-spec, aw specs new --order (R-91)
# --------------------------------------------------------------------------------------


def test_specs_set_and_aw_set_from_spec_lineage_and_refusals(tmp_path: Path) -> None:
    """Both `aw specs set` spellings and `aw set` persist/clear `from_spec` and refuse bad IDs."""
    _init_git_repo(tmp_path)
    rb = RecordBuilder(tmp_path)
    rb.spec(
        id6="inc001",
        set="synthset",
        order=1,
        slug="incumbent-spec",
        status="approved",
        title="Incumbent Spec",
        when="2026-12-19",
    )
    child_path = rb.spec(
        id6="wrk002",
        set="synthset",
        order=2,
        slug="working-spec",
        status="draft",
        title="Working Spec",
        when="2026-12-19",
    )
    assert isinstance(child_path, Path)

    # 1. Positional `aw specs set draft <id6> --from-spec <incumbent-id6>`
    rc, out, err = _run_cli(
        [
            "specs",
            "set",
            "draft",
            "wrk002",
            "--from-spec",
            "inc001",
            "--dir",
            str(tmp_path),
        ]
    )
    assert rc == 0, f"stdout={out!r} stderr={err!r}"
    ctx = artifact_meta.legacy_context(tmp_path)
    with artifact_meta.ephemeral_if_uninitialized():
        st = artifact_meta.read("wrk002", project_context=ctx)
    assert st.fields.get("from_spec") == "inc001"

    # Readable via `aw show wrk002 --format json`
    rc_show, out_show, err_show = _run_cli(
        ["show", "wrk002", "--format", "json", "--dir", str(tmp_path)]
    )
    assert rc_show == 0, f"stderr={err_show!r}"
    show_doc = json.loads(out_show)
    assert show_doc["data"]["records"][0]["fields"]["from_spec"] == "inc001"

    # Clear with `--from-spec -`
    rc, out, err = _run_cli(
        [
            "specs",
            "set",
            "draft",
            "wrk002",
            "--from-spec",
            "-",
            "--dir",
            str(tmp_path),
        ]
    )
    assert rc == 0, f"stdout={out!r} stderr={err!r}"
    with artifact_meta.ephemeral_if_uninitialized():
        st = artifact_meta.read("wrk002", project_context=ctx)
    assert st.fields.get("from_spec") is None

    # 2. `--status` spelling: `aw specs set <spec-path> --status draft --from-spec <incumbent-id6>`
    rc, out, err = _run_cli(
        [
            "specs",
            "set",
            str(child_path),
            "--status",
            "draft",
            "--from-spec",
            "inc001",
            "--dir",
            str(tmp_path),
        ]
    )
    assert rc == 0, f"stdout={out!r} stderr={err!r}"
    with artifact_meta.ephemeral_if_uninitialized():
        st = artifact_meta.read("wrk002", project_context=ctx)
    assert st.fields.get("from_spec") == "inc001"

    # Clear with `aw set draft wrk002 --from-spec -`
    rc, out, err = _run_cli(
        [
            "set",
            "draft",
            "wrk002",
            "--from-spec",
            "-",
            "--dir",
            str(tmp_path),
        ]
    )
    assert rc == 0, f"stdout={out!r} stderr={err!r}"
    with artifact_meta.ephemeral_if_uninitialized():
        st = artifact_meta.read("wrk002", project_context=ctx)
    assert st.fields.get("from_spec") is None

    # 3. `aw set draft <spec-id6> --from-spec <incumbent-id6>`
    rc, out, err = _run_cli(
        [
            "set",
            "draft",
            "wrk002",
            "--from-spec",
            "inc001",
            "--dir",
            str(tmp_path),
        ]
    )
    assert rc == 0, f"stdout={out!r} stderr={err!r}"
    with artifact_meta.ephemeral_if_uninitialized():
        st = artifact_meta.read("wrk002", project_context=ctx)
    assert st.fields.get("from_spec") == "inc001"

    # 4. Unresolvable `--from-spec` exits 2 (human and --agent)
    rc_bad, _out_bad, _err_bad = _run_cli(
        [
            "specs",
            "set",
            "draft",
            "wrk002",
            "--from-spec",
            "zzz999",
            "--dir",
            str(tmp_path),
        ]
    )
    assert rc_bad == 2

    rc_agent, out_agent, _err_agent = _run_cli(
        [
            "specs",
            "set",
            "draft",
            "wrk002",
            "--from-spec",
            "zzz999",
            "--agent",
            "--dir",
            str(tmp_path),
        ]
    )
    assert rc_agent == 2
    records = [json.loads(line) for line in out_agent.splitlines() if line.strip()]
    assert len(records) == 1
    assert records[0]["schema"] == "aw.agent/v1"
    assert records[0]["kind"] == "error"
    assert records[0]["outcome"] == "cannot-run"
    assert records[0]["exit"] == 2

    rc_json, out_json, _err_json = _run_cli(
        [
            "specs",
            "set",
            "draft",
            "wrk002",
            "--from-spec",
            "zzz999",
            "--json",
            "--dir",
            str(tmp_path),
        ]
    )
    assert rc_json == 2
    json_doc = json.loads(out_json)
    assert json_doc["exit_code"] == 2
    assert "zzz999" in json_doc["summary"]


def test_specs_new_order_and_setid_validation(tmp_path: Path) -> None:
    """`aw specs new --set <setid> --order 9 --apply` writes order 09 in filename and log."""
    _init_git_repo(tmp_path)

    rc, out, err = _run_cli(
        [
            "specs",
            "new",
            "--title",
            "Cache Layer Contract",
            "--set",
            "cachelyr",
            "--order",
            "9",
            "--date",
            "2026-12-19",
            "--apply",
            "--json",
            "--dir",
            str(tmp_path),
        ]
    )
    assert rc == 0, f"stdout={out!r} stderr={err!r}"
    rec = json.loads(out.strip())
    created_id = rec["data"]["id"]
    created_path = Path(rec["data"]["path"])
    assert created_path.is_file()
    assert f"20261219-cachelyr-09-{created_id}-" in created_path.name

    ctx = artifact_meta.legacy_context(tmp_path)
    with artifact_meta.ephemeral_if_uninitialized():
        st = artifact_meta.read(created_id, project_context=ctx)
    assert st.fields.get("order") == 9
    assert st.fields.get("set") == "cachelyr"

    # Out-of-range --order exits 2 without writing any file.
    before_files = set((tmp_path / ".aw" / "records" / "specs").rglob("*.md"))
    for bad_order in ("-1", "1000"):
        rc_bad, _out_bad, err_bad = _run_cli(
            [
                "specs",
                "new",
                "--title",
                "Bad Order Spec",
                "--set",
                "cachelyr",
                "--order",
                bad_order,
                "--apply",
                "--dir",
                str(tmp_path),
            ]
        )
        assert rc_bad == 2
        assert "--order" in err_bad
    assert set((tmp_path / ".aw" / "records" / "specs").rglob("*.md")) == before_files

    # Setid length guard (> 24 chars) still refuses with exit 2.
    rc_long, _out_long, _err_long = _run_cli(
        [
            "specs",
            "new",
            "--title",
            "Long Setid Spec",
            "--set",
            "thissetidiswaytoolongmorethan24chars",
            "--order",
            "2",
            "--apply",
            "--dir",
            str(tmp_path),
        ]
    )
    assert rc_long == 2
    assert set((tmp_path / ".aw" / "records" / "specs").rglob("*.md")) == before_files


# --------------------------------------------------------------------------------------
# E-03 / V-03: aw runs tolerance for synth action: dispatch queue items (R-81a, R-81b)
# --------------------------------------------------------------------------------------


def test_synth_dispatch_run_loads_and_renders_without_missing_artifacts(
    tmp_path: Path,
) -> None:
    """A synth run-* directory loads via load_state and renders cleanly in aw runs."""
    _init_git_repo(tmp_path)

    run_id = "run-20261219T120000Z-55101"
    run_dir = tmp_path / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    state_payload = {
        "run_id": run_id,
        "created_at": "2026-12-19T12:00:00Z",
        "updated_at": "2026-12-19T12:05:00Z",
        "driver": {"id": "synth"},
        "queue": [
            {
                "position": 1,
                "action": "dispatch",
                "stage": "generate",
                "participant": "opus",
                "status": "completed",
                "id6": None,
                "setid": "cachelyr",
            },
            {
                "position": 2,
                "action": "dispatch",
                "stage": "synthesize",
                "participant": "gem",
                "status": "completed",
                "id6": "h4ty6e",
                "setid": "cachelyr",
            },
        ],
    }
    (run_dir / "state.json").write_text(
        json.dumps(state_payload, indent=2), encoding="utf-8"
    )

    # 1. runner_shared.load_state loads the synth state cleanly.
    loaded_state = runner_shared.load_state(run_dir)
    assert loaded_state["driver"] == {"id": "synth"}
    assert len(loaded_state["queue"]) == 2
    assert loaded_state["queue"][0]["id6"] is None

    # 2. load_run_summary handles driver_id="synth", id6=None, stage, and participant.
    summary = run_viewer.load_run_summary(run_dir, tmp_path)
    assert summary is not None
    assert summary.driver == "Synth"
    assert len(summary.steps) == 2
    assert summary.steps[0].id6 == ""
    assert summary.steps[0].stage == "generate"
    assert summary.steps[0].participant == "opus"
    assert summary.steps[0].stem == "generate:opus"
    assert summary.steps[1].id6 == "h4ty6e"
    assert summary.steps[1].stage == "synthesize"
    assert summary.steps[1].participant == "gem"

    # 3. artifact_audit short-circuits action=="dispatch" with zero discrepancy,
    #    preserving audit_row_is_issue == audit.has_discrepancy.
    for step in summary.steps:
        audit = run_viewer.audit_step_artifact(step, tmp_path)
        assert audit.has_discrepancy is False
        assert audit.missing_entirely is False
        assert audit.location_mismatch is False
        assert audit.status_mismatch is False
        assert audit.action == "dispatch"
        assert run_viewer.audit_row_is_issue(audit) is False
        assert run_viewer.audit_row_is_issue(audit) == audit.has_discrepancy

    # Parity check on arbitrary boolean combinations remains intact.
    for m in (False, True):
        for loc in (False, True):
            for st_m in (False, True):
                sample = artifact_audit.ArtifactAudit(
                    id6="abc123",
                    stem="abc123",
                    run_status="executed",
                    missing_entirely=m,
                    location_mismatch=loc,
                    status_mismatch=st_m,
                )
                assert run_viewer.audit_row_is_issue(sample) == sample.has_discrepancy

    # 4. `aw runs --agent` lists the synth run with zero findings.
    rc_ag, out_ag, err_ag = _run_cli(["runs", "--agent", "--dir", str(tmp_path)])
    assert rc_ag == 0, f"stderr={err_ag!r}"
    ag_records = [json.loads(line) for line in out_ag.splitlines() if line.strip()]
    item_recs = [r for r in ag_records if r.get("kind") == "item"]
    summary_recs = [r for r in ag_records if r.get("kind") == "summary"]
    assert len(item_recs) == 1
    assert item_recs[0]["run_id"] == run_id
    assert item_recs[0]["driver"] == "Synth"
    assert item_recs[0]["steps"][0]["stage"] == "generate"
    assert item_recs[0]["steps"][0]["participant"] == "opus"
    assert item_recs[0]["steps"][0]["id6"] == ""
    assert item_recs[0]["steps"][1]["id6"] == "h4ty6e"
    assert len(summary_recs) == 1
    assert summary_recs[0]["findings"] == 0

    # 5. `aw runs <run-id>` (human, --no-color) displays stage, participant, Landed: n/a,
    #    `-` for null id6, published id6, and zero missing-artifact findings.
    rc_hu, out_hu, err_hu = _run_cli(
        ["runs", run_id, "--no-color", "--dir", str(tmp_path)]
    )
    assert rc_hu == 0, f"stderr={err_hu!r}"
    assert run_id in out_hu
    assert "dispatch (generate/opus)" in out_hu
    assert "dispatch (synthesize/gem)" in out_hu
    assert "n/a" in out_hu
    assert "h4ty6e" in out_hu
    assert "missing" not in out_hu.lower()
    assert "YES" not in out_hu

    # 6. `aw runs <run-id> --issues` confirms zero discrepancies.
    rc_iss, out_iss, err_iss = _run_cli(
        ["runs", run_id, "--issues", "--no-color", "--dir", str(tmp_path)]
    )
    assert rc_iss == 0, f"stderr={err_iss!r}"
    assert "no artifact or status discrepancies found" in out_iss
