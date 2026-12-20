"""End-to-end tests for opt-in `aw migrate artifact-ids` and mixed-format repository transition.

Covers spec 76yeh-wib20 R6.1-R6.4 and AC-6 (IPD 79soz-mad25 E-02 / V-02):
- Preview-only default with deterministic preview token and zero-rewrite notice.
- Bare `aw migrate` and group-level `aw migrate --apply artifact-ids` never enable `id10`.
- Fail-closed prerequisite refusals (metadata_schema, legacy .agents/ layout, malformed/unwritable
  project.json, behavioral reader readiness, linked worktree, held integration lock, missing/stale
  preview token, allocation lock timeout).
- Malformed `artifact_ids.issuance_mode` safe fallback to `id6` with warning and repair via apply/pause.
- Full mixed-format repository rehearsal across specs, plans, backlog, releases, prompts, research,
  reviews, and dependencies proving SHA-256 byte-identical preservation of all legacy records and logs.
- Pause safety: future mints revert to `id6`, issued `id10` records remain readable/checkable, and
  mnemonic `<setid>` enforcement stays active.
- CLI `--agent`, `--json`, `--help`, and `--commit` path-scoped behavior.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import sys
from typing import Any, Dict, List, Tuple

import pytest

from agent_workflows import (
    agent_schema,
    artifact_core,
    artifact_meta,
    artifact_naming,
    platform_lock,
    project_context,
    runner_shared,
)
from tools.migrations import artifact_ids as mig_artifact_ids
from tests.record_builder import RecordBuilder
from tests.test_migrate_cli import (
    _commit_all,
    _git,
    _init_git_repo,
    _run_cli_inproc,
    _seed_legacy_agents_repo,
    _seed_legacy_aw_repo,
    _tree_sha256,
)


def _extract_id_from_meta(repo: Path, before_ids: set[str]) -> str:
    """Return the single newly created artifact ID under `.aw/records/meta/`."""
    meta_dir = repo / ".aw" / "records" / "meta"
    after_ids = {p.stem for p in meta_dir.glob("*.jsonl")}
    created = sorted(after_ids - before_ids)
    assert len(created) == 1, f"Expected 1 newly created meta log, got {created}"
    return created[0]


def _meta_ids(repo: Path) -> set[str]:
    meta_dir = repo / ".aw" / "records" / "meta"
    if not meta_dir.is_dir():
        return set()
    return {p.stem for p in meta_dir.glob("*.jsonl")}


def _parse_agent_terminal(stdout: str) -> Dict[str, Any]:
    """Parse the final terminal aw.agent/v1 record from JSONL stdout."""
    terminal: List[Dict[str, Any]] = []
    for raw_line in stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        rec = json.loads(line)
        if isinstance(rec, dict) and rec.get("kind") in ("result", "summary", "error"):
            terminal.append(rec)
    assert terminal, f"No terminal agent record found in stdout:\n{stdout}"
    return terminal[-1]


def _seed_v2_legacy_repo(repo: Path, aw_home: Path) -> Dict[str, Any]:
    """Seed one committed v2 repository containing legacy id6 records across all types."""
    _init_git_repo(repo)
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "metadata_schema": 2,
                "preset": "private-target",
                "role": "target",
                "records_backend": "repository",
                "placements": {
                    "system": "target-tracked",
                    "config_project": "target-tracked",
                    "config_local": "target-ignored",
                    "state_durable": "target-tracked",
                    "state_runtime": "target-ignored",
                    "records": "target-tracked",
                },
                "custom_policy": {"keep": True, "order": [1, 2]},
                "cutovers": {
                    "mnemonic_setid": "2026-01-01",
                    "setid_length": "2026-01-01",
                },
                "artifact_ids": {
                    "custom_nested": "preserve-me",
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (repo / ".aw" / ".gitignore").write_text("/state/\n", encoding="utf-8")
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    _commit_all(repo, "init v2 repo config")

    legacy_ids: Dict[str, str] = {}

    def _run_ok(argv: List[str]) -> Tuple[int, str, str]:
        rc, out, err = _run_cli_inproc(repo, argv, aw_home=aw_home)
        msg = f"Seed command {argv!r} failed (rc={rc}):\nOUT:\n{out}\nERR:\n{err}"
        assert rc == 0, msg
        return rc, out, err

    # 1. Legacy spec
    before = _meta_ids(repo)
    _run_ok(
        [
            "specs",
            "new",
            "--title",
            "Legacy baseline spec",
            "--slug",
            "legacy-baseline-spec",
            "--set",
            "legacy",
            "--apply",
        ]
    )
    legacy_ids["spec"] = _extract_id_from_meta(repo, before)

    # 2. Legacy backlog item
    before = _meta_ids(repo)
    _run_ok(
        [
            "backlog",
            "new",
            "--summary",
            "Legacy baseline backlog item",
            "--priority",
            "medium",
            "--work-kind",
            "feature",
            "--set",
            "legacy",
            "--apply",
        ]
    )
    legacy_ids["backlog"] = _extract_id_from_meta(repo, before)

    # 3. Legacy plan 1 (from backlog)
    before = _meta_ids(repo)
    _run_ok(
        [
            "ipd",
            "scaffold",
            "--kind",
            "child",
            "--title",
            "Legacy baseline plan one",
            "--set",
            "legacy",
            "--order",
            "1",
            "--priority",
            "medium",
            "--work-kind",
            "feature",
            "--author",
            "tester",
            "--from-backlog",
            legacy_ids["backlog"],
            "--apply",
        ]
    )
    legacy_ids["plan1"] = _extract_id_from_meta(repo, before)

    # 4. Legacy plan 2 depending on plan 1
    before = _meta_ids(repo)
    _run_ok(
        [
            "ipd",
            "scaffold",
            "--kind",
            "child",
            "--title",
            "Legacy baseline plan two",
            "--set",
            "legacy",
            "--order",
            "2",
            "--priority",
            "medium",
            "--work-kind",
            "feature",
            "--author",
            "tester",
            "--apply",
        ]
    )
    legacy_ids["plan2"] = _extract_id_from_meta(repo, before)
    artifact_meta.append(
        legacy_ids["plan2"],
        [
            {
                "op": "set",
                "fields": {"item_dependencies": f"executed:{legacy_ids['plan1']}"},
                "message": "link legacy plan dependency",
            }
        ],
        project_context=project_context.resolve_project_context(target_repo=str(repo)),
        actor={"tool": "test_artifact_id_transition"},
    )

    # 5. Legacy review targeting plan 1
    rb = RecordBuilder(repo)
    rb.review(
        subject=legacy_ids["plan1"],
        subject_type="ipd",
        set="legacy",
        order=1,
        verdict="APPROVE",
    )

    # 6. Legacy release
    before = _meta_ids(repo)
    _run_ok(
        [
            "releases",
            "new",
            "--version",
            "1.0.0",
            "--summary",
            "Legacy baseline release",
            "--apply",
        ]
    )
    legacy_ids["release"] = _extract_id_from_meta(repo, before)

    # 7. Legacy prompt
    before = _meta_ids(repo)
    _run_ok(
        [
            "prompts",
            "new",
            "--slug",
            "legacy-baseline-prompt",
            "--set",
            "legacy",
            "--prompt-kind",
            "research",
            "--apply",
        ]
    )
    legacy_ids["prompt"] = _extract_id_from_meta(repo, before)

    # 8. Legacy research report
    before = _meta_ids(repo)
    _run_ok(
        [
            "research",
            "new",
            "--kind",
            "survey",
            "--slug",
            "legacy-baseline-research",
            "--set",
            "legacy",
            "--summary",
            "Legacy baseline research survey",
            "--apply",
        ]
    )
    legacy_ids["research"] = _extract_id_from_meta(repo, before)

    for label, aid in legacy_ids.items():
        msg = f"Expected legacy id6 for {label}, got {aid!r}"
        assert artifact_core.is_valid_id6(aid), msg

    _commit_all(repo, "seed legacy id6 mixed-record corpus")
    return {"legacy_ids": legacy_ids}


@pytest.fixture(scope="module")
def seeded_v2_template(
    tmp_path_factory: pytest.TempPathFactory,
) -> Tuple[Path, Dict[str, Any]]:
    """Build one shared seeded v2 repository copied per test to stay fast."""
    base = tmp_path_factory.mktemp("artifact_ids_v2_template")
    repo = base / "repo"
    aw_home = base / "aw_home"
    aw_home.mkdir(parents=True, exist_ok=True)
    meta = _seed_v2_legacy_repo(repo, aw_home)
    return repo, meta


@pytest.fixture()
def v2_repo(
    tmp_path: Path, seeded_v2_template: Tuple[Path, Dict[str, Any]]
) -> Tuple[Path, Path, Dict[str, Any]]:
    template_repo, meta = seeded_v2_template
    repo = tmp_path / "repo"
    shutil.copytree(template_repo, repo)
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir(parents=True, exist_ok=True)
    return repo, aw_home, meta


@pytest.mark.core
def test_preview_default_reports_token_zero_rewrite_and_preserves_tree(
    v2_repo: Tuple[Path, Path, Dict[str, Any]],
) -> None:
    repo, aw_home, _meta = v2_repo
    before_digests = _tree_sha256(repo)

    rc_def, out_def, err_def = _run_cli_inproc(
        repo, ["migrate", "artifact-ids"], aw_home=aw_home
    )
    assert rc_def == 0, f"Preview failed: {out_def}\n{err_def}"
    assert (
        "Zero legacy records or append-only history logs will be rewritten." in out_def
    )
    assert "--apply --preview-token" in out_def

    rc_json, out_json, err_json = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--preview", "--json"], aw_home=aw_home
    )
    assert rc_json == 0, f"JSON preview failed: {out_json}\n{err_json}"
    payload = json.loads(out_json)
    assert payload["command"] == "migrate artifact-ids"
    assert payload["exit_code"] == 0
    assert payload["status"] == "preview"
    assert payload["data"]["preview_token"]
    assert payload["data"]["effective_issuance_mode"] == "id6"
    assert (
        payload["data"]["zero_rewrite_notice"]
        == "Zero legacy records or append-only history logs will be rewritten."
    )

    rc_dry, out_dry, err_dry = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--dry-run", "--json"], aw_home=aw_home
    )
    assert rc_dry == 0, f"Dry-run preview failed: {out_dry}\n{err_dry}"
    assert (
        json.loads(out_dry)["data"]["preview_token"] == payload["data"]["preview_token"]
    )

    # Aborting after preview before any issuance leaves every file SHA-256 byte-identical.
    assert _tree_sha256(repo) == before_digests


def test_bare_migrate_and_group_level_apply_never_enable_id10(
    v2_repo: Tuple[Path, Path, Dict[str, Any]],
) -> None:
    repo, aw_home, _meta = v2_repo
    before_digests = _tree_sha256(repo)
    proj_path = repo / ".aw" / "config" / "project.json"
    before_proj = proj_path.read_bytes()

    rc_bare, out_bare, err_bare = _run_cli_inproc(repo, ["migrate"], aw_home=aw_home)
    assert rc_bare == 0, f"Bare migrate failed: {out_bare}\n{err_bare}"
    assert "nothing to migrate" in out_bare.lower()
    assert proj_path.read_bytes() == before_proj
    assert _tree_sha256(repo) == before_digests

    # Group-level `aw migrate --apply artifact-ids` must stay a preview and never enable id10.
    rc_grp, out_grp, err_grp = _run_cli_inproc(
        repo, ["migrate", "--apply", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc_grp == 0, f"Group-level --apply preview failed: {out_grp}\n{err_grp}"
    grp_payload = json.loads(out_grp)
    assert grp_payload["status"] == "preview"
    assert grp_payload["data"]["applied"] is False
    assert grp_payload["data"]["changed"] is False
    assert proj_path.read_bytes() == before_proj
    assert _tree_sha256(repo) == before_digests


@pytest.mark.core
def test_preflight_refuses_metadata_schema_below_current_and_pending_m0001(
    v2_repo: Tuple[Path, Path, Dict[str, Any]], tmp_path: Path
) -> None:
    repo, aw_home, _meta = v2_repo
    proj_path = repo / ".aw" / "config" / "project.json"
    data = json.loads(proj_path.read_text(encoding="utf-8"))
    data["metadata_schema"] = 1
    proj_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    before_proj = proj_path.read_bytes()

    rc, out, _err = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc == 1
    payload = json.loads(out)
    failed = {c["name"] for c in payload["data"]["conditions"] if not c["passed"]}
    assert "METADATA_SCHEMA" in failed
    assert proj_path.read_bytes() == before_proj

    # Also test a legacy pre-v2 repository with pending m0001.
    legacy_repo = tmp_path / "legacy_m0001"
    _seed_legacy_aw_repo(legacy_repo)
    legacy_proj = legacy_repo / ".aw" / "config" / "project.json"
    legacy_before = legacy_proj.read_bytes()
    rc_leg, out_leg, _err_leg = _run_cli_inproc(
        legacy_repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc_leg == 1
    leg_payload = json.loads(out_leg)
    leg_failed = {
        c["name"] for c in leg_payload["data"]["conditions"] if not c["passed"]
    }
    assert "METADATA_SCHEMA" in leg_failed
    assert legacy_proj.read_bytes() == legacy_before


@pytest.mark.core
def test_preflight_refuses_legacy_agents_layout(tmp_path: Path) -> None:
    repo = tmp_path / "legacy_agents"
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir(parents=True, exist_ok=True)
    _seed_legacy_agents_repo(repo)
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    proj_path = cfg_dir / "project.json"
    proj_path.write_text(
        json.dumps({"schema_version": 2, "metadata_schema": 2}, indent=2) + "\n",
        encoding="utf-8",
    )
    before_proj = proj_path.read_bytes()

    rc, out, _err = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc == 1
    payload = json.loads(out)
    failed = {c["name"] for c in payload["data"]["conditions"] if not c["passed"]}
    assert "LAYOUT" in failed
    assert proj_path.read_bytes() == before_proj


@pytest.mark.core
def test_preflight_refuses_non_object_project_json(
    v2_repo: Tuple[Path, Path, Dict[str, Any]],
) -> None:
    repo, aw_home, _meta = v2_repo
    proj_path = repo / ".aw" / "config" / "project.json"
    proj_path.write_text('["not", "an", "object"]\n', encoding="utf-8")
    before_proj = proj_path.read_bytes()

    rc, out, _err = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc == 1
    payload = json.loads(out)
    failed = {c["name"] for c in payload["data"]["conditions"] if not c["passed"]}
    assert "CONFIG" in failed
    assert proj_path.read_bytes() == before_proj


@pytest.mark.core
@pytest.mark.skipif(
    sys.platform.startswith("win") or (hasattr(os, "geteuid") and os.geteuid() == 0),
    reason="POSIX chmod read-only check is ineffective on Windows or as root",
)
def test_preflight_refuses_unwritable_project_json(
    v2_repo: Tuple[Path, Path, Dict[str, Any]],
) -> None:
    repo, aw_home, _meta = v2_repo
    proj_path = repo / ".aw" / "config" / "project.json"
    before_proj = proj_path.read_bytes()
    orig_mode = proj_path.stat().st_mode
    proj_path.chmod(0o444)
    try:
        rc, out, _err = _run_cli_inproc(
            repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
        )
        assert rc == 1
        payload = json.loads(out)
        failed = {c["name"] for c in payload["data"]["conditions"] if not c["passed"]}
        assert "CONFIG" in failed
        assert proj_path.read_bytes() == before_proj
    finally:
        proj_path.chmod(orig_mode)


@pytest.mark.core
def test_preflight_refuses_reader_readiness_failure(
    v2_repo: Tuple[Path, Path, Dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, aw_home, _meta = v2_repo
    proj_path = repo / ".aw" / "config" / "project.json"
    before_proj = proj_path.read_bytes()

    monkeypatch.setattr(artifact_core, "is_valid_artifact_id", lambda _val: False)
    rc1, out1, _err1 = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc1 == 1
    p1 = json.loads(out1)
    assert "READER_READINESS" in {
        c["name"] for c in p1["data"]["conditions"] if not c["passed"]
    }
    assert proj_path.read_bytes() == before_proj

    monkeypatch.undo()
    monkeypatch.setattr(artifact_naming, "identity_parts", lambda _name: None)
    rc2, out2, _err2 = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc2 == 1
    p2 = json.loads(out2)
    assert "READER_READINESS" in {
        c["name"] for c in p2["data"]["conditions"] if not c["passed"]
    }
    assert proj_path.read_bytes() == before_proj


@pytest.mark.core
def test_preflight_refuses_linked_worktree(
    v2_repo: Tuple[Path, Path, Dict[str, Any]], tmp_path: Path
) -> None:
    repo, aw_home, _meta = v2_repo
    wt_dir = tmp_path / "linked_wt"
    _git(repo, "worktree", "add", "-b", "wt-branch", str(wt_dir), "HEAD")
    wt_proj = wt_dir / ".aw" / "config" / "project.json"
    before_proj = wt_proj.read_bytes()

    rc, out, _err = _run_cli_inproc(
        wt_dir, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc == 1
    payload = json.loads(out)
    failed_map = {
        c["name"]: c for c in payload["data"]["conditions"] if not c["passed"]
    }
    assert "WORKTREE" in failed_map
    assert "--force-worktree" not in failed_map["WORKTREE"]["detail"]
    assert "--force-worktree" not in failed_map["WORKTREE"].get("remedy", "")
    assert wt_proj.read_bytes() == before_proj

    # Pause must also refuse inside a linked worktree (prerequisite 5).
    rc_pause, out_pause, _err_pause = _run_cli_inproc(
        wt_dir, ["migrate", "artifact-ids", "--pause", "--json"], aw_home=aw_home
    )
    assert rc_pause == 1
    assert "WORKTREE" in {
        c["name"]
        for c in json.loads(out_pause)["data"]["conditions"]
        if not c["passed"]
    }
    assert wt_proj.read_bytes() == before_proj


@pytest.mark.core
def test_preflight_refuses_held_integration_lock(
    v2_repo: Tuple[Path, Path, Dict[str, Any]],
) -> None:
    repo, aw_home, _meta = v2_repo
    proj_path = repo / ".aw" / "config" / "project.json"
    before_proj = proj_path.read_bytes()

    lock_path = runner_shared.integration_lock_path(repo)
    handle = platform_lock.acquire(lock_path, blocking=False)
    assert handle is not None, "Expected to acquire test integration lock"
    try:
        rc, out, _err = _run_cli_inproc(
            repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
        )
        assert rc == 1
        payload = json.loads(out)
        failed_map = {
            c["name"]: c for c in payload["data"]["conditions"] if not c["passed"]
        }
        assert "LOCK" in failed_map
        assert "--force" not in failed_map["LOCK"]["detail"]
        assert "--force" not in failed_map["LOCK"].get("remedy", "")
        assert proj_path.read_bytes() == before_proj

        rc_pause, out_pause, _err_pause = _run_cli_inproc(
            repo, ["migrate", "artifact-ids", "--pause", "--json"], aw_home=aw_home
        )
        assert rc_pause == 1
        assert "LOCK" in {
            c["name"]
            for c in json.loads(out_pause)["data"]["conditions"]
            if not c["passed"]
        }
        assert proj_path.read_bytes() == before_proj
    finally:
        handle.release()


def test_apply_requires_preview_token_and_refuses_stale_token(
    v2_repo: Tuple[Path, Path, Dict[str, Any]],
) -> None:
    repo, aw_home, _meta = v2_repo
    proj_path = repo / ".aw" / "config" / "project.json"
    before_proj = proj_path.read_bytes()

    # Missing --preview-token is a usage error (exit 2).
    rc_missing, _out_m, err_m = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--apply"], aw_home=aw_home
    )
    assert rc_missing == 2
    assert "--preview-token" in err_m
    assert proj_path.read_bytes() == before_proj

    # Obtain a fresh preview token, then mutate project.json to simulate drift.
    rc_prev, out_prev, _err_prev = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc_prev == 0
    stale_token = json.loads(out_prev)["data"]["preview_token"]
    assert stale_token

    drifted = json.loads(proj_path.read_text(encoding="utf-8"))
    drifted["drift_marker"] = "edited-after-preview"
    proj_path.write_text(json.dumps(drifted, indent=2) + "\n", encoding="utf-8")
    after_drift_bytes = proj_path.read_bytes()

    rc_stale, out_stale, _err_stale = _run_cli_inproc(
        repo,
        [
            "migrate",
            "artifact-ids",
            "--apply",
            "--preview-token",
            stale_token,
            "--json",
        ],
        aw_home=aw_home,
    )
    assert rc_stale == 1
    stale_payload = json.loads(out_stale)
    assert stale_payload["data"]["stale_token"] is True
    assert stale_payload["data"]["applied"] is False
    assert proj_path.read_bytes() == after_drift_bytes


@pytest.mark.core
def test_apply_refuses_when_allocation_lock_times_out(
    v2_repo: Tuple[Path, Path, Dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, aw_home, _meta = v2_repo
    proj_path = repo / ".aw" / "config" / "project.json"
    before_proj = proj_path.read_bytes()

    rc_prev, out_prev, _err_prev = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc_prev == 0
    token = json.loads(out_prev)["data"]["preview_token"]

    def _raise_lock(*_args: Any, **_kwargs: Any) -> Any:
        raise artifact_core.ArtifactIdAllocationError("allocation lock busy")

    monkeypatch.setattr(artifact_core, "artifact_allocation_lock", _raise_lock)
    report = mig_artifact_ids.apply_enable(repo, preview_token=token)
    assert report.exit_code == 1
    assert report.ok is False
    assert report.changed is False
    assert "ALLOCATION_LOCK" in {c.name for c in report.failed_conditions()}
    assert proj_path.read_bytes() == before_proj


def test_malformed_issuance_mode_falls_back_to_id6_warns_and_repairs(
    v2_repo: Tuple[Path, Path, Dict[str, Any]],
) -> None:
    repo, aw_home, _meta = v2_repo
    proj_path = repo / ".aw" / "config" / "project.json"

    data = json.loads(proj_path.read_text(encoding="utf-8"))
    data["artifact_ids"]["issuance_mode"] = "bogus-mode"
    proj_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    # 1. Creating a new artifact under malformed config falls back to id6 and prints a warning.
    before = _meta_ids(repo)
    rc_new, out_new, err_new = _run_cli_inproc(
        repo,
        [
            "backlog",
            "new",
            "--summary",
            "Malformed mode fallback check",
            "--priority",
            "low",
            "--work-kind",
            "chore",
            "--set",
            "fallback",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_new == 0, f"backlog new failed: {out_new}\n{err_new}"
    minted_id = _extract_id_from_meta(repo, before)
    msg = f"Expected id6 fallback, got {minted_id!r}"
    assert artifact_core.is_valid_id6(minted_id), msg
    assert "WARNING:" in err_new and "bogus-mode" in err_new

    # 2. Preview reports both the raw malformed value and the effective fallback mode 'id6'.
    rc_prev, out_prev, _err_prev = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc_prev == 0
    prev_payload = json.loads(out_prev)
    assert prev_payload["data"]["raw_issuance_mode"] == "bogus-mode"
    assert prev_payload["data"]["effective_issuance_mode"] == "id6"
    assert prev_payload["data"]["raw_issuance_mode_malformed"] is True
    assert prev_payload["data"]["warnings"]

    # 3. --pause replaces the malformed value with 'id6'.
    rc_pause, out_pause, _err_pause = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--pause", "--json"], aw_home=aw_home
    )
    assert rc_pause == 0
    assert json.loads(out_pause)["data"]["changed"] is True
    assert (
        json.loads(proj_path.read_text(encoding="utf-8"))["artifact_ids"][
            "issuance_mode"
        ]
        == "id6"
    )

    # 4. --apply replaces a malformed value with 'id10'.
    data["artifact_ids"]["issuance_mode"] = "bogus-mode"
    proj_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    rc_prev2, out_prev2, _err_prev2 = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc_prev2 == 0
    tok2 = json.loads(out_prev2)["data"]["preview_token"]
    rc_app, out_app, _err_app = _run_cli_inproc(
        repo,
        ["migrate", "artifact-ids", "--apply", "--preview-token", tok2, "--json"],
        aw_home=aw_home,
    )
    assert rc_app == 0
    assert json.loads(out_app)["data"]["changed"] is True
    updated = json.loads(proj_path.read_text(encoding="utf-8"))
    assert updated["artifact_ids"]["issuance_mode"] == "id10"
    assert updated["artifact_ids"]["custom_nested"] == "preserve-me"


def test_end_to_end_mixed_format_rehearsal(
    v2_repo: Tuple[Path, Path, Dict[str, Any]],
) -> None:
    repo, aw_home, meta = v2_repo
    legacy_ids: Dict[str, str] = meta["legacy_ids"]
    proj_path = repo / ".aw" / "config" / "project.json"

    # Snapshot SHA-256 digests of every legacy record file and every legacy meta/<id6>.jsonl log.
    pre_tree = _tree_sha256(repo)
    legacy_record_digests = {
        rel: digest
        for rel, digest in pre_tree.items()
        if rel.startswith(".aw/records/")
    }
    assert any(
        rel == f".aw/records/meta/{legacy_ids['plan1']}.jsonl"
        for rel in legacy_record_digests
    )

    # 1. Preview and enable id10 issuance.
    rc_prev, out_prev, _err_prev = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc_prev == 0
    token = json.loads(out_prev)["data"]["preview_token"]

    rc_apply, out_apply, err_apply = _run_cli_inproc(
        repo,
        ["migrate", "artifact-ids", "--apply", "--preview-token", token, "--json"],
        aw_home=aw_home,
    )
    assert rc_apply == 0, f"apply failed: {out_apply}\n{err_apply}"
    apply_payload = json.loads(out_apply)
    assert apply_payload["data"]["applied"] is True
    assert apply_payload["data"]["changed"] is True
    assert apply_payload["data"]["effective_issuance_mode"] == "id10"

    # Verify project.json preserves unrelated top-level and nested keys and key order.
    cfg_after = json.loads(proj_path.read_text(encoding="utf-8"))
    assert cfg_after["preset"] == "private-target"
    assert cfg_after["role"] == "target"
    assert cfg_after["custom_policy"] == {"keep": True, "order": [1, 2]}
    assert cfg_after["artifact_ids"]["custom_nested"] == "preserve-me"
    assert cfg_after["artifact_ids"]["issuance_mode"] == "id10"
    assert list(cfg_after.keys()) == [
        "schema_version",
        "metadata_schema",
        "preset",
        "role",
        "records_backend",
        "placements",
        "custom_policy",
        "cutovers",
        "artifact_ids",
    ]

    # 2. Repeat --apply is an idempotent byte-identical no-op.
    after_apply_bytes = proj_path.read_bytes()
    rc_prev_noop, out_prev_noop, _ = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc_prev_noop == 0
    noop_token = json.loads(out_prev_noop)["data"]["preview_token"]
    rc_apply2, out_apply2, _ = _run_cli_inproc(
        repo,
        ["migrate", "artifact-ids", "--apply", "--preview-token", noop_token, "--json"],
        aw_home=aw_home,
    )
    assert rc_apply2 == 0
    p_apply2 = json.loads(out_apply2)
    assert p_apply2["data"]["idempotent_noop"] is True
    assert p_apply2["data"]["changed"] is False
    assert proj_path.read_bytes() == after_apply_bytes

    # 3. Create new MNCuVCu-CuVCuMN (id10) artifacts with all real creators.
    creator_cmds = [
        (
            "spec",
            [
                "specs",
                "new",
                "--title",
                "Mixed format id10 spec",
                "--slug",
                "mixed-id10-spec",
                "--set",
                "mixdemo",
                "--apply",
            ],
        ),
        (
            "plan",
            [
                "ipd",
                "scaffold",
                "--kind",
                "child",
                "--title",
                "Mixed format id10 plan",
                "--set",
                "mixdemo",
                "--order",
                "1",
                "--priority",
                "medium",
                "--work-kind",
                "feature",
                "--author",
                "tester",
                "--apply",
            ],
        ),
        (
            "backlog",
            [
                "backlog",
                "new",
                "--summary",
                "Mixed format id10 backlog",
                "--priority",
                "medium",
                "--work-kind",
                "feature",
                "--set",
                "mixdemo",
                "--apply",
            ],
        ),
        (
            "release",
            [
                "releases",
                "new",
                "--version",
                "2.0.0",
                "--summary",
                "Mixed format id10 release",
                "--apply",
            ],
        ),
        (
            "prompt",
            [
                "prompts",
                "new",
                "--slug",
                "mixed-id10-prompt",
                "--set",
                "mixdemo",
                "--prompt-kind",
                "research",
                "--apply",
            ],
        ),
        (
            "research",
            [
                "research",
                "new",
                "--kind",
                "survey",
                "--slug",
                "mixed-id10-research",
                "--set",
                "mixdemo",
                "--summary",
                "Mixed format id10 research",
                "--apply",
            ],
        ),
    ]

    new_ids: Dict[str, str] = {}
    for label, argv in creator_cmds:
        before = _meta_ids(repo)
        rc_c, out_c, err_c = _run_cli_inproc(repo, argv, aw_home=aw_home)
        err_msg = f"Creator {label} ({argv}) failed (rc={rc_c}):\n{out_c}\n{err_c}"
        assert rc_c == 0, err_msg
        minted = _extract_id_from_meta(repo, before)
        id_msg = f"Expected id10 from {label} after enablement, got {minted!r}"
        assert artifact_core.is_valid_id10(minted), id_msg
        new_ids[label] = minted

    # 4. Verify find, show, check, attention, and index rebuild on the mixed-format repository.
    rc_idx, out_idx, err_idx = _run_cli_inproc(
        repo, ["index", "rebuild"], aw_home=aw_home
    )
    assert rc_idx == 0, f"index rebuild failed: {out_idx}\n{err_idx}"

    rc_chk, out_chk, err_chk = _run_cli_inproc(repo, ["check"], aw_home=aw_home)
    assert rc_chk == 0, f"aw check failed in mixed-format repo: {out_chk}\n{err_chk}"

    rc_att, out_att, err_att = _run_cli_inproc(
        repo, ["attention", "--all"], aw_home=aw_home
    )
    assert rc_att == 0, f"aw attention failed: {out_att}\n{err_att}"
    # Actionable artifacts (spec, plan, backlog, release) appear in attention.
    for label in ("spec", "plan", "backlog", "release"):
        att_msg = f"Missing {label} {new_ids[label]} in attention"
        assert new_ids[label] in out_att, att_msg

    for label, nid in new_ids.items():
        rc_f, out_f, err_f = _run_cli_inproc(repo, ["find", nid], aw_home=aw_home)
        find_msg = f"aw find {nid} ({label}) failed: {out_f}\n{err_f}"
        assert rc_f == 0 and nid in out_f, find_msg
        rc_s, out_s, err_s = _run_cli_inproc(repo, ["show", nid], aw_home=aw_home)
        show_msg = f"aw show {nid} ({label}) failed: {out_s}\n{err_s}"
        assert rc_s == 0 and nid in out_s, show_msg

    # 5. Verify EVERY legacy record and meta/<id6>.jsonl log is SHA-256 byte-identical.
    post_mixed_tree = _tree_sha256(repo)
    for rel, expected_digest in legacy_record_digests.items():
        leg_msg = f"Legacy file {rel} was modified during id10 transition!"
        assert post_mixed_tree.get(rel) == expected_digest, leg_msg


def test_pause_safety_reverts_future_mints_keeps_id10_reads_and_mnemonic_rules(
    v2_repo: Tuple[Path, Path, Dict[str, Any]],
) -> None:
    repo, aw_home, _meta = v2_repo
    proj_path = repo / ".aw" / "config" / "project.json"
    pre_tree = _tree_sha256(repo)
    legacy_record_digests = {
        rel: digest
        for rel, digest in pre_tree.items()
        if rel.startswith(".aw/records/")
    }

    # Enable id10 and mint mixed-type id10 records before pausing.
    rc_prev, out_prev, _ = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc_prev == 0
    token = json.loads(out_prev)["data"]["preview_token"]
    rc_apply, out_apply, err_apply = _run_cli_inproc(
        repo,
        ["migrate", "artifact-ids", "--apply", "--preview-token", token, "--json"],
        aw_home=aw_home,
    )
    assert rc_apply == 0, f"apply failed: {out_apply}\n{err_apply}"

    issued_id10: Dict[str, str] = {}
    for label, argv in (
        (
            "spec",
            [
                "specs",
                "new",
                "--title",
                "Pre-pause id10 spec",
                "--slug",
                "pre-pause-spec",
                "--set",
                "pausedemo",
                "--apply",
            ],
        ),
        (
            "plan",
            [
                "ipd",
                "scaffold",
                "--kind",
                "child",
                "--title",
                "Pre-pause id10 plan",
                "--set",
                "pausedemo",
                "--order",
                "1",
                "--priority",
                "medium",
                "--work-kind",
                "feature",
                "--author",
                "tester",
                "--apply",
            ],
        ),
        (
            "backlog",
            [
                "backlog",
                "new",
                "--summary",
                "Pre-pause id10 backlog",
                "--priority",
                "medium",
                "--work-kind",
                "feature",
                "--set",
                "pausedemo",
                "--apply",
            ],
        ),
    ):
        before = _meta_ids(repo)
        rc_c, out_c, err_c = _run_cli_inproc(repo, argv, aw_home=aw_home)
        err_msg = f"Pre-pause {label} failed: {out_c}\n{err_c}"
        assert rc_c == 0, err_msg
        minted = _extract_id_from_meta(repo, before)
        id_msg = f"Expected id10 before pause for {label}, got {minted!r}"
        assert artifact_core.is_valid_id10(minted), id_msg
        issued_id10[label] = minted

    # Pause issuance back to id6 and verify idempotent repeat --pause.
    rc_pause, out_pause, err_pause = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--pause", "--json"], aw_home=aw_home
    )
    assert rc_pause == 0, f"pause failed: {out_pause}\n{err_pause}"
    pause_payload = json.loads(out_pause)
    assert pause_payload["data"]["applied"] is True
    assert pause_payload["data"]["changed"] is True
    assert pause_payload["data"]["effective_issuance_mode"] == "id6"

    after_pause_bytes = proj_path.read_bytes()
    rc_pause2, out_pause2, _ = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--pause", "--json"], aw_home=aw_home
    )
    assert rc_pause2 == 0
    assert json.loads(out_pause2)["data"]["idempotent_noop"] is True
    assert json.loads(out_pause2)["data"]["changed"] is False
    assert proj_path.read_bytes() == after_pause_bytes

    # After pause, newly created artifact mints a six-character id6.
    before_post_pause = _meta_ids(repo)
    rc_pp, out_pp, err_pp = _run_cli_inproc(
        repo,
        [
            "backlog",
            "new",
            "--summary",
            "Post-pause id6 backlog item",
            "--priority",
            "low",
            "--work-kind",
            "chore",
            "--set",
            "postpause",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_pp == 0, f"post-pause backlog new failed: {out_pp}\n{err_pp}"
    post_pause_id = _extract_id_from_meta(repo, before_post_pause)
    pp_msg = f"Expected id6 after --pause, got {post_pause_id!r}"
    assert artifact_core.is_valid_id6(post_pause_id), pp_msg

    # Every already-issued id10 artifact stays readable, checkable, and resolvable after pause.
    rc_idx2, out_idx2, err_idx2 = _run_cli_inproc(
        repo, ["index", "rebuild"], aw_home=aw_home
    )
    assert rc_idx2 == 0, f"post-pause index rebuild failed: {out_idx2}\n{err_idx2}"

    rc_chk2, out_chk2, err_chk2 = _run_cli_inproc(repo, ["check"], aw_home=aw_home)
    assert rc_chk2 == 0, f"post-pause aw check failed: {out_chk2}\n{err_chk2}"

    rc_att2, out_att2, err_att2 = _run_cli_inproc(
        repo, ["attention", "--all"], aw_home=aw_home
    )
    assert rc_att2 == 0, f"post-pause aw attention failed: {out_att2}\n{err_att2}"
    for label, nid in issued_id10.items():
        att_msg = f"Missing {label} {nid} in post-pause attention"
        assert nid in out_att2, att_msg
        rc_f, out_f, err_f = _run_cli_inproc(repo, ["find", nid], aw_home=aw_home)
        find_msg = f"post-pause find {nid} ({label}) failed: {out_f}\n{err_f}"
        assert rc_f == 0 and nid in out_f, find_msg
        rc_s, out_s, err_s = _run_cli_inproc(repo, ["show", nid], aw_home=aw_home)
        show_msg = f"post-pause show {nid} ({label}) failed: {out_s}\n{err_s}"
        assert rc_s == 0 and nid in out_s, show_msg

    # Mnemonic <setid> enforcement remains active after --pause (spec 76yeh-wib20 R6.4).
    rc_bad_id10_set, _out_b1, _err_b1 = _run_cli_inproc(
        repo,
        [
            "specs",
            "new",
            "--title",
            "Rejected id-shaped setid after pause",
            "--slug",
            "rejected-setid",
            "--set",
            "43bim-tox82",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_bad_id10_set != 0

    rc_bad_digit_set, _out_b2, _err_b2 = _run_cli_inproc(
        repo,
        [
            "specs",
            "new",
            "--title",
            "Rejected digit-leading setid after pause",
            "--slug",
            "rejected-digit-setid",
            "--set",
            "123abc",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_bad_digit_set != 0

    # Legacy files still byte-identical after pause and post-pause operations.
    final_tree = _tree_sha256(repo)
    for rel, expected_digest in legacy_record_digests.items():
        fin_msg = f"Legacy file {rel} changed after --pause!"
        assert final_tree.get(rel) == expected_digest, fin_msg


def test_cli_agent_json_help_and_path_scoped_commit(
    v2_repo: Tuple[Path, Path, Dict[str, Any]],
) -> None:
    repo, aw_home, _meta = v2_repo

    # `aw migrate --help` lists `artifact-ids`.
    rc_mhelp, out_mhelp, _ = _run_cli_inproc(
        repo, ["migrate", "--help"], aw_home=aw_home
    )
    assert rc_mhelp == 0
    assert "artifact-ids" in out_mhelp

    # `aw migrate artifact-ids --help` documents flags with zero em/en dashes.
    rc_ahelp, out_ahelp, _ = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--help"], aw_home=aw_home
    )
    assert rc_ahelp == 0
    for flag in ("--preview", "--dry-run", "--apply", "--pause", "--preview-token"):
        assert flag in out_ahelp
    assert "\u2013" not in out_ahelp and "\u2014" not in out_ahelp

    # `--agent` emits schema-valid terminal result record with exit parity and no absolute paths.
    rc_ag, out_ag, _ = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--agent"], aw_home=aw_home
    )
    assert rc_ag == 0
    rec = _parse_agent_terminal(out_ag)
    assert rec["kind"] == "result"
    assert rec["exit"] == rc_ag
    assert rec["outcome"] == "preview"
    assert rec["applied"] is False
    assert "--apply --preview-token" in str(rec.get("next") or "")
    assert agent_schema.validate_agent_record(rec) == []
    assert str(repo) not in out_ag

    # Extract preview token from `--agent` next command.
    m = re.search(r"--preview-token\s+([0-9a-f]{64})", str(rec.get("next") or ""))
    assert m is not None, f"Could not find preview token in agent next: {rec}"
    token = m.group(1)

    # `--json` emits valid structured JSON matching exit code and token.
    rc_js, out_js, _ = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--json"], aw_home=aw_home
    )
    assert rc_js == 0
    js = json.loads(out_js)
    assert js["command"] == "migrate artifact-ids"
    assert js["exit_code"] == rc_js
    assert js["data"]["preview_token"] == token

    # Missing token under --agent -> exit 2 error record.
    rc_e2, out_e2, _ = _run_cli_inproc(
        repo, ["migrate", "artifact-ids", "--apply", "--agent"], aw_home=aw_home
    )
    assert rc_e2 == 2
    rec_e2 = _parse_agent_terminal(out_e2)
    assert rec_e2["exit"] == 2
    assert agent_schema.validate_agent_record(rec_e2) == []

    # Stale token under --agent -> exit 1 result record.
    rc_e1, out_e1, _ = _run_cli_inproc(
        repo,
        [
            "migrate",
            "artifact-ids",
            "--apply",
            "--preview-token",
            "0" * 64,
            "--agent",
        ],
        aw_home=aw_home,
    )
    assert rc_e1 == 1
    rec_e1 = _parse_agent_terminal(out_e1)
    assert rec_e1["kind"] == "result"
    assert rec_e1["exit"] == 1
    assert agent_schema.validate_agent_record(rec_e1) == []

    # `--commit` commits ONLY `.aw/config/project.json`, leaving unrelated untracked/dirty files alone.
    unrelated = repo / "UNRELATED.txt"
    unrelated.write_text("leave me unstaged\n", encoding="utf-8")
    rc_c, out_c, err_c = _run_cli_inproc(
        repo,
        [
            "migrate",
            "artifact-ids",
            "--apply",
            "--preview-token",
            token,
            "--commit",
            "--agent",
        ],
        aw_home=aw_home,
    )
    assert rc_c == 0, f"apply --commit failed: {out_c}\n{err_c}"
    assert "warning: self-commit skipped" not in err_c, f"self-commit skipped:\n{err_c}"
    rec_c = _parse_agent_terminal(out_c)
    assert rec_c["kind"] == "result"
    assert rec_c["exit"] == 0
    assert rec_c["applied"] is True
    assert agent_schema.validate_agent_record(rec_c) == []

    committed_files = [
        ln.strip()
        for ln in _git(
            repo, "show", "--name-only", "--pretty=format:", "HEAD"
        ).stdout.splitlines()
        if ln.strip()
    ]
    status_out = _git(repo, "status", "--porcelain").stdout
    assert committed_files == [".aw/config/project.json"], (
        f"Expected commit of ['.aw/config/project.json'], got {committed_files!r}\n"
        f"status:\n{status_out}\n"
        f"stderr:\n{err_c}\n"
        f"log:\n{_git(repo, 'log', '--oneline', '-n', '5').stdout}"
    )
    assert "?? UNRELATED.txt" in status_out
