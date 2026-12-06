"""Behavioral regression tests for check_engine._with_scan_once cache reuse.

Pins the single-connection, single-freshness-scan contract on
``agent_workflows.check_engine.check_types`` and ``check_type``
(Implementation Plan Document 75yiv-tuq43, backlog item 83hif-zac57). Every test runs
real functions or the command-line interface (``cli.main``) against
repository-backed ``tmp_path`` fixtures without inspecting source code.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from agent_workflows import (
    agent_schema,
    artifact_meta,
    check_engine,
    cli,
    project_context,
)
from agent_workflows.artifact_core import Drift
from tests.record_builder import RecordBuilder


pytestmark = pytest.mark.core


def _drift_signature(drifts: list[Drift]) -> set[tuple[str, str, str, str]]:
    """Return a comparable set of observable Drift tuples."""
    return {(d.path, d.rule, d.detail, d.severity) for d in drifts}


def _index_db_path(repo: Path) -> Path:
    return repo / ".aw" / "state" / "index.db"


def _clear_index_db(repo: Path) -> None:
    state_dir = repo / ".aw" / "state"
    for suffix in ("", "-wal", "-shm"):
        candidate = state_dir / f"index.db{suffix}"
        if candidate.exists():
            candidate.unlink()


def _initialize_index_db(repo: Path) -> None:
    ctx = project_context.resolve_project_context(repo)
    records_root = Path(ctx.logical_roots["records"])
    state_root = Path(ctx.logical_roots["state"])
    conn = artifact_meta.open_cache(records_root, state_root, in_memory=False)
    try:
        artifact_meta.check_freshness(
            conn,
            records_root,
            project_context=ctx,
            repo_root=repo,
        )
    finally:
        conn.close()


def _build_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    initialized: bool = False,
    name: str = "repo",
) -> Path:
    """Create a repository-backed metadata-v2 fixture with multi-type records."""
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))

    repo = tmp_path / name
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "metadata_schema": 2,
                "records_backend": "repository",
                "placements": {
                    "records": "target-tracked",
                    "state_runtime": "target-ignored",
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )

    builder = RecordBuilder(repo)
    builder.backlog(
        id6="bl0001",
        summary="Graduated backlog item for scan-once tests",
        status="graduated",
        set="demo",
        graduated_to=["demo"],
    )
    builder.backlog(
        id6="bl0002",
        summary="Open backlog item for scan-once tests",
        status="open",
        set="bl0002",
    )
    builder.plan(
        id6="pl0001",
        title="Scan-once regression test plan",
        set="demo",
        order=1,
        status="approved",
        readiness="go-pending-approval",
        approval="2026-11-19, recorded via aw ipd set",
        from_backlog="bl0001",
    )
    builder.spec(
        id6="sp0001",
        title="Scan-once regression test spec",
        set="demo",
        order=1,
        status="draft",
    )

    meta_dir = repo / ".aw" / "records" / "meta"
    for expected_id in ("bl0001", "bl0002", "pl0001", "sp0001"):
        assert (meta_dir / f"{expected_id}.jsonl").exists()

    ctx = project_context.resolve_project_context(repo)
    assert (
        Path(ctx.logical_roots["records"]).resolve()
        == (repo / ".aw" / "records").resolve()
    )
    assert (
        Path(ctx.logical_roots["state"]).resolve() == (repo / ".aw" / "state").resolve()
    )

    if initialized:
        _initialize_index_db(repo)
        assert _index_db_path(repo).exists()
    else:
        _clear_index_db(repo)
        assert not _index_db_path(repo).exists()

    return repo


def test_check_types_uninitialized_single_in_memory_cache_and_drift_parity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Uninitialized check_types('all') uses one in-memory cache and matches initialized Drift."""
    repo = _build_repo(tmp_path, monkeypatch, initialized=False)

    with (
        patch.object(
            artifact_meta, "open_cache", wraps=artifact_meta.open_cache
        ) as mock_open,
        patch.object(
            artifact_meta, "check_freshness", wraps=artifact_meta.check_freshness
        ) as mock_fresh,
    ):
        drifts_uninit = check_engine.check_types(repo, ["all"])

    assert not _index_db_path(repo).exists()
    assert mock_open.call_count == 1
    assert mock_open.call_args.kwargs.get("in_memory") is True
    assert mock_fresh.call_count == 1

    _initialize_index_db(repo)
    assert _index_db_path(repo).exists()
    drifts_init = check_engine.check_types(repo, ["all"])

    assert _drift_signature(drifts_uninit) == _drift_signature(drifts_init)


def test_check_types_initialized_reuses_single_persistent_cache(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Initialized check_types('all') opens persistent index.db and scans freshness once."""
    repo = _build_repo(tmp_path, monkeypatch, initialized=True)

    with (
        patch.object(
            artifact_meta, "open_cache", wraps=artifact_meta.open_cache
        ) as mock_open,
        patch.object(
            artifact_meta, "check_freshness", wraps=artifact_meta.check_freshness
        ) as mock_fresh,
    ):
        check_engine.check_types(repo, ["all"])

    assert _index_db_path(repo).exists()
    assert mock_open.call_count == 1
    assert mock_open.call_args.kwargs.get("in_memory") is False
    assert mock_fresh.call_count == 1


def test_check_types_consecutive_calls_surface_new_defect_without_persisting_cache(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Consecutive check_types calls observe new defects after scope exit without creating index.db."""
    repo = _build_repo(tmp_path, monkeypatch, initialized=False)

    first_drifts = check_engine.check_types(repo, ["all"])
    assert not any(d.rule == "check.id6-collision" for d in first_drifts)
    assert not _index_db_path(repo).exists()

    dup_path = (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261119-demo-02-pl0001-duplicate-id.ipd.md"
    )
    dup_path.write_text(
        "---\n"
        "id: pl0001\n"
        "status: draft\n"
        "---\n"
        "# IPD: Duplicate id6 fixture\n",
        encoding="utf-8",
    )

    second_drifts = check_engine.check_types(repo, ["all"])
    collision_drifts = [d for d in second_drifts if d.rule == "check.id6-collision"]
    assert collision_drifts
    assert any("pl0001" in d.detail for d in collision_drifts)
    assert not _index_db_path(repo).exists()


def test_check_types_nested_inside_outer_scan_once_keeps_outer_connection_open(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nested check_types('plans') leaves an outer scan_once connection open and usable."""
    repo = _build_repo(tmp_path, monkeypatch, initialized=False)
    ctx = project_context.resolve_project_context(repo)
    records_root = Path(ctx.logical_roots["records"])
    state_root = Path(ctx.logical_roots["state"])

    with (
        patch.object(
            artifact_meta, "open_cache", wraps=artifact_meta.open_cache
        ) as mock_open,
        patch.object(
            artifact_meta, "check_freshness", wraps=artifact_meta.check_freshness
        ) as mock_fresh,
    ):
        with artifact_meta.scan_once(), artifact_meta.ephemeral_if_uninitialized():
            before = artifact_meta.query(project_context=ctx)
            assert {s.id6 for s in before} >= {"bl0001", "bl0002", "pl0001", "sp0001"}

            outer_conn, should_close = artifact_meta._open_for_read(
                records_root, state_root
            )
            assert should_close is False

            check_engine.check_types(repo, ["plans"])

            assert outer_conn.execute("SELECT 1").fetchone() == (1,)
            after = artifact_meta.query(project_context=ctx)
            assert {s.id6 for s in after} == {s.id6 for s in before}

    assert mock_open.call_count == 1
    assert mock_open.call_args.kwargs.get("in_memory") is True
    assert mock_fresh.call_count == 1
    assert not _index_db_path(repo).exists()


def test_check_type_single_type_reuses_single_in_memory_cache(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Single-type check_type('plans') uses one in-memory cache without creating index.db."""
    repo = _build_repo(tmp_path, monkeypatch, initialized=False)

    with (
        patch.object(
            artifact_meta, "open_cache", wraps=artifact_meta.open_cache
        ) as mock_open,
        patch.object(
            artifact_meta, "check_freshness", wraps=artifact_meta.check_freshness
        ) as mock_fresh,
    ):
        check_engine.check_type(repo, "plans")

    assert not _index_db_path(repo).exists()
    assert mock_open.call_count == 1
    assert mock_open.call_args.kwargs.get("in_memory") is True
    assert mock_fresh.call_count == 1


def test_check_types_unwrapped_mutation_triggers_multiple_cache_opens(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Bypassing @_with_scan_once via check_types.__wrapped__ triggers multiple open_cache calls."""
    repo = _build_repo(tmp_path, monkeypatch, initialized=False)
    unwrapped = getattr(check_engine.check_types, "__wrapped__")

    with patch.object(
        artifact_meta, "open_cache", wraps=artifact_meta.open_cache
    ) as mock_open:
        unwrapped(repo, ["all"])

    assert mock_open.call_count > 1


def test_cli_check_all_agent_mode_emits_valid_json_without_creating_index_db(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Command-line interface check emits valid aw.agent/v1 JSON and keeps index.db absent."""
    repo = _build_repo(tmp_path, monkeypatch, initialized=False)

    rc = cli.main(["check", "all", "--agent", "--dir", str(repo)])
    captured = capsys.readouterr()

    assert isinstance(rc, int)
    assert not _index_db_path(repo).exists()

    json_records: list[dict[str, Any]] = []
    for line in captured.out.splitlines():
        stripped = line.strip()
        if stripped.startswith("{") and stripped.endswith("}"):
            json_records.append(json.loads(stripped))

    assert json_records, f"expected aw.agent/v1 JSON output, got: {captured.out!r}"
    agent_records = [r for r in json_records if r.get("schema") == "aw.agent/v1"]
    assert agent_records, f"no aw.agent/v1 record found in: {json_records!r}"
    for rec in agent_records:
        errors = agent_schema.validate_agent_record(rec)
        assert errors == [], f"schema validation failed: {errors}"
