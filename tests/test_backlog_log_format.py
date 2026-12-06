"""Core behavioral tests for log-aware backlog validation, readers, and production callers (82gam-yox19)."""

from __future__ import annotations

import argparse
import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import pytest

from agent_workflows import (
    artifact_core as core,
    artifact_meta as meta,
    backlog,
    check_engine,
    runner_shared,
    set_records,
)
from tests.support import coordinator_role

pytestmark = pytest.mark.core


def _init_git_repo(root: Path, *, with_release: bool = False) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "commit.gpgsign", "false"], cwd=repo, check=True)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/runs/\n", encoding="utf-8"
    )
    (repo / ".aw" / "records" / "backlog" / "open").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "backlog" / "open" / ".gitkeep").write_text(
        "", encoding="utf-8"
    )
    (repo / ".aw" / "records" / "plans" / "pending" / ".gitkeep").write_text(
        "", encoding="utf-8"
    )
    if with_release:
        rel_dir = repo / ".aw" / "records" / "releases"
        rel_dir.mkdir(parents=True, exist_ok=True)
        ctx = meta.legacy_context(repo)
        meta.create(
            "rel001",
            "release",
            {
                "status": "planned",
                "set": "rel001",
                "order": 1,
                "version": "1.0.0",
                "short_description": "Release 1.0.0",
            },
            "\n# Release 1.0.0\n",
            destination="releases/20261127-rel001-01-rel001-v1.release.md",
            dry_run=False,
            project_context=ctx,
            actor={"tool": "test"},
            message="create release",
        )
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "initial commit"], cwd=repo, check=True)
    return repo


def _new_backlog_args(repo: Path, **overrides) -> argparse.Namespace:
    defaults = {
        "dir": str(repo),
        "status": "open",
        "set": None,
        "priority": "high",
        "work_kind": "chore",
        "kind": None,
        "summary": "Default summary for log-format test",
        "slug": None,
        "gate_kind": None,
        "gate_ref": None,
        "blocks_release": None,
        "release_exempt_kind": None,
        "release_exempt_ref": None,
        "message": None,
        "body": "",
        "apply": True,
        "agent": False,
        "json": False,
    }
    defaults.update(overrides)
    return argparse.Namespace(**defaults)


def _check_args(repo: Path, *, as_json: bool = False) -> argparse.Namespace:
    return argparse.Namespace(
        dir=str(repo),
        agent=False,
        json=as_json,
        no_color=True,
    )


def _create_log_backlog(
    records_root: Path,
    owner_repo: Path,
    id6: str,
    *,
    status: str = "open",
    set_id: str = "demo",
    priority: str = "high",
    work_kind: str = "chore",
    summary: str | None = "Log-backed summary",
    short_description: str | None = None,
    body: str = "\nBody prose.\n",
    extra_fields: dict | None = None,
    slug: str = "item",
) -> Path:
    ctx = backlog._records_context(records_root, owner_repo)
    fields: dict = {
        "status": status,
        "set": set_id,
        "priority": priority,
        "work_kind": work_kind,
    }
    if summary is not None:
        fields["summary"] = summary
    if short_description is not None:
        fields["short_description"] = short_description
    elif summary is not None:
        fields["short_description"] = summary
    if extra_fields:
        fields.update(extra_fields)
    rel_dest = f"backlog/{status}/20261127-{set_id}-01-{id6}-{slug}.backlog.md"
    res = meta.create(
        id6,
        "backlog",
        fields,
        body,
        destination=rel_dest,
        dry_run=False,
        project_context=ctx,
        actor={"tool": "test"},
        message="created in test",
    )
    assert res.get("committed") is True
    return Path(res["destination"])


def test_backlog_new_emits_writing_standard_pointer_once_and_survives_set(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    pointer = core.writing_standard_pointer("backlog item")

    # 1. Dry-run emits pointer once without creating files
    dry_out = io.StringIO()
    with redirect_stdout(dry_out), redirect_stderr(io.StringIO()):
        rc = backlog.run_new(
            _new_backlog_args(
                repo,
                summary="Dry-run pointer check",
                body="Extra context paragraph.\n",
                apply=False,
            )
        )
    assert rc == 0
    assert dry_out.getvalue().count(pointer) == 1
    assert (
        list((repo / ".aw" / "records" / "backlog" / "open").glob("*.backlog.md")) == []
    )

    # 2. Apply with empty body emits pointer once
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        rc = backlog.run_new(
            _new_backlog_args(
                repo, summary="Empty body pointer check", body="", apply=True
            )
        )
    assert rc == 0
    created_files = sorted(
        (repo / ".aw" / "records" / "backlog" / "open").glob("*.backlog.md")
    )
    assert len(created_files) == 1
    text_empty = created_files[0].read_text(encoding="utf-8")
    assert text_empty.count(pointer) == 1

    # 3. Apply when body already includes pointer does not duplicate it
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        rc = backlog.run_new(
            _new_backlog_args(
                repo,
                summary="Pre-existing pointer body check",
                body=f"{pointer}\n\nDetails follow.\n",
                apply=True,
            )
        )
    assert rc == 0
    all_open = sorted(
        (repo / ".aw" / "records" / "backlog" / "open").glob("*.backlog.md")
    )
    assert len(all_open) == 2
    second = [p for p in all_open if p != created_files[0]][0]
    text_second = second.read_text(encoding="utf-8")
    assert text_second.count(pointer) == 1
    assert "Details follow." in text_second

    # 4. Pointer survives aw backlog set transition
    id6 = meta.read_mirror_id6(text_second)
    assert id6 is not None
    set_args = argparse.Namespace(
        dir=str(repo),
        status="blocked",
        args=[id6],
        path=None,
        actor="test",
        message="waiting on decision D1",
        gate_kind="decision",
        gate_ref="D1",
        gate_summary=None,
        priority=None,
        work_kind=None,
        kind=None,
        blocks_release=None,
        release_exempt_kind=None,
        release_exempt_ref=None,
        close_evidence=None,
        from_backlog=None,
        from_spec=None,
        graduated_to=None,
        gate_dir=None,
        gate_root=None,
        lane_carrier_ref=None,
        lane_carrier_path=None,
        by_human=False,
        apply=True,
        agent=False,
        json=False,
    )
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        rc_set = backlog.run_set(set_args)
    assert rc_set == 0
    moved = repo / ".aw" / "records" / "backlog" / "blocked" / second.name
    assert moved.is_file()
    moved_text = moved.read_text(encoding="utf-8")
    assert moved_text.count(pointer) == 1
    assert "status: blocked" in moved_text
    assert backlog.validate_item(moved, moved_text) == []


def test_backlog_check_and_validate_item_conformant_log_format_variants(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path, with_release=True)
    rec_root = repo / ".aw" / "records"

    # Open item created via CLI
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        assert (
            backlog.run_new(
                _new_backlog_args(
                    repo,
                    summary="Open CLI item",
                    work_kind="chore",
                    priority="medium",
                    apply=True,
                )
            )
            == 0
        )

    # Blocked item with valid gate created via CLI
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        assert (
            backlog.run_new(
                _new_backlog_args(
                    repo,
                    status="blocked",
                    summary="Blocked CLI item",
                    work_kind="feature",
                    priority="high",
                    gate_kind="decision",
                    gate_ref="D42",
                    apply=True,
                )
            )
            == 0
        )

    # Release-exempt bug item created via CLI
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        assert (
            backlog.run_new(
                _new_backlog_args(
                    repo,
                    summary="Release-exempt bug item",
                    work_kind="bug",
                    priority="low",
                    release_exempt_kind="decision",
                    release_exempt_ref="D99",
                    apply=True,
                )
            )
            == 0
        )

    # Blocks-release bug item created via CLI
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        assert (
            backlog.run_new(
                _new_backlog_args(
                    repo,
                    summary="Release-gating bug item",
                    work_kind="bug",
                    priority="high",
                    blocks_release="next",
                    apply=True,
                )
            )
            == 0
        )

    # short_description-only log-format item (no legacy summary field)
    sd_only = _create_log_backlog(
        rec_root,
        repo,
        "sd0001",
        status="open",
        summary=None,
        short_description="Post-cutover short description without legacy summary",
        slug="sd-only",
    )

    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        rc_chk = backlog.run_check(_check_args(repo, as_json=True))
    assert rc_chk == 0
    payload = json.loads(out.getvalue())
    assert payload["status"] == "clean"
    assert payload["data"]["checked"] == 5
    assert payload["data"]["violations"] == 0

    # Direct validate_item with and without repo_root
    for p in backlog._iter_items(repo):
        txt = p.read_text(encoding="utf-8")
        assert backlog.validate_item(p, txt) == []
        assert backlog.validate_item(p, txt, repo_root=repo) == []

    # Verify short_description fallback populated item.summary
    found_sd = backlog.find_item(repo, "sd0001")
    assert found_sd is not None
    assert found_sd.summary == "Post-cutover short description without legacy summary"
    assert sd_only.is_file()


def test_validate_item_and_state_negative_cases(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    rec_root = repo / ".aw" / "records"

    def _rules(drifts: list[core.Drift]) -> set[str]:
        return {d.rule for d in drifts}

    base_path = (
        rec_root / "backlog" / "open" / "20261127-demo-01-neg001-case.backlog.md"
    )

    # 1. Status-dir mismatch
    st_mismatch = meta.State(
        id6="neg001",
        type="backlog",
        status="done",
        set_id="demo",
        short_description="Mismatch item",
        fields={"priority": "high", "work_kind": "chore"},
    )
    assert "backlog.status-dir-mismatch" in _rules(
        backlog.validate_item_state(base_path, st_mismatch, has_history=True)
    )

    # 2. Missing gate on blocked + invalid gate kind / ref
    blocked_path = (
        rec_root / "backlog" / "blocked" / "20261127-demo-01-neg002-blocked.backlog.md"
    )
    st_no_gate = meta.State(
        id6="neg002",
        type="backlog",
        status="blocked",
        set_id="demo",
        short_description="Blocked missing gate",
        fields={"priority": "high", "work_kind": "bug"},
    )
    assert "backlog.gate-missing" in _rules(
        backlog.validate_item_state(blocked_path, st_no_gate, has_history=True)
    )

    st_bad_gate_kind = meta.State(
        id6="neg002",
        type="backlog",
        status="blocked",
        set_id="demo",
        short_description="Bad gate kind",
        fields={
            "priority": "high",
            "work_kind": "bug",
            "gate_kind": "bogus",
            "gate_ref": "D1",
        },
    )
    assert "backlog.gate-kind-invalid" in _rules(
        backlog.validate_item_state(blocked_path, st_bad_gate_kind, has_history=True)
    )

    st_bad_gate_ref = meta.State(
        id6="neg002",
        type="backlog",
        status="blocked",
        set_id="demo",
        short_description="Bad gate ref",
        fields={
            "priority": "high",
            "work_kind": "bug",
            "gate_kind": "decision",
            "gate_ref": "not-a-decision",
        },
    )
    assert "backlog.gate-ref-invalid" in _rules(
        backlog.validate_item_state(blocked_path, st_bad_gate_ref, has_history=True)
    )

    # 3. Unexpected gate and gate_summary on non-blocked + unsafe gate_summary
    st_unexp_gate = meta.State(
        id6="neg003",
        type="backlog",
        status="open",
        set_id="demo",
        short_description="Open with gate",
        fields={
            "priority": "high",
            "work_kind": "chore",
            "gate_kind": "decision",
            "gate_ref": "D5",
            "gate_summary": "bad\nmultiline",
        },
    )
    rules_unexp = _rules(
        backlog.validate_item_state(base_path, st_unexp_gate, has_history=True)
    )
    assert "backlog.gate-unexpected" in rules_unexp
    assert "backlog.gate-summary-unexpected" in rules_unexp
    assert "backlog.gate-descriptive-unsafe" in rules_unexp

    # 4. Incomplete and contradictory release exemption
    st_incomp_ex = meta.State(
        id6="neg004",
        type="backlog",
        status="open",
        set_id="demo",
        short_description="Incomplete exemption",
        fields={
            "priority": "high",
            "work_kind": "bug",
            "release_exempt_kind": "decision",
        },
    )
    assert "backlog.release-exempt-incomplete" in _rules(
        backlog.validate_item_state(base_path, st_incomp_ex, has_history=True)
    )

    st_contra_ex = meta.State(
        id6="neg004",
        type="backlog",
        status="open",
        set_id="demo",
        short_description="Contradictory exemption",
        fields={
            "priority": "high",
            "work_kind": "bug",
            "release_exempt_kind": "decision",
            "release_exempt_ref": "D10",
            "blocks_release": "next",
        },
    )
    assert "backlog.release-exempt-contradicts-gate" in _rules(
        backlog.validate_item_state(base_path, st_contra_ex, has_history=True)
    )

    # 5. Unsafe summary, unsafe close_evidence, empty history
    st_unsafe = meta.State(
        id6="neg005",
        type="backlog",
        status="open",
        set_id="demo",
        short_description="line1\nline2",
        fields={
            "priority": "high",
            "work_kind": "chore",
            "close_evidence": "bad\x07bell",
        },
    )
    rules_unsafe = _rules(
        backlog.validate_item_state(base_path, st_unsafe, has_history=False)
    )
    assert "backlog.summary-unsafe" in rules_unsafe
    assert "backlog.close-evidence-unsafe" in rules_unsafe
    assert "backlog.history-empty" in rules_unsafe

    # 6. Orphan YAML-mirror file without meta/<id6>.jsonl fails closed
    orphan_path = (
        rec_root / "backlog" / "open" / "20261127-demo-01-orp001-orphan.backlog.md"
    )
    orphan_text = meta.render_in_file_mirror("orp001", "backlog", "open") + "\nBody.\n"
    orphan_path.write_text(orphan_text, encoding="utf-8")
    orphan_rules = _rules(backlog.validate_item(orphan_path, orphan_text))
    assert "backlog.priority-invalid" in orphan_rules
    assert "backlog.history-empty" in orphan_rules

    # 7. Corrupt meta/<id6>.jsonl fails closed with Drift without crashing
    corrupt_path = (
        rec_root / "backlog" / "open" / "20261127-demo-01-crp001-corrupt.backlog.md"
    )
    corrupt_text = meta.render_in_file_mirror("crp001", "backlog", "open") + "\nBody.\n"
    corrupt_path.write_text(corrupt_text, encoding="utf-8")
    (rec_root / "meta" / "crp001.jsonl").write_text(
        "{not-valid-json\n", encoding="utf-8"
    )
    corrupt_drifts = backlog.validate_item(corrupt_path, corrupt_text)
    assert _rules(corrupt_drifts) == {"backlog.id-invalid"}

    # 8. YAML mirror malformed, id mismatch, and status mismatch against valid state
    good_path = _create_log_backlog(
        rec_root, repo, "mir001", status="open", slug="mirror-check"
    )
    good_state = meta.read("mir001", project_context=meta.legacy_context(repo))

    bad_mirror_text = "---\nid: mir001\nstatus: open\nextra: nope\n---\n\nBody.\n"
    assert "backlog.id-invalid" in _rules(
        backlog.validate_item(good_path, bad_mirror_text)
    )

    id_mismatch_text = "---\nid: zzz999\nstatus: open\n---\n\nBody.\n"
    assert "backlog.id-invalid" in _rules(
        backlog.validate_item_state(
            good_path, good_state, has_history=True, text=id_mismatch_text
        )
    )

    status_mismatch_text = "---\nid: mir001\nstatus: done\n---\n\nBody.\n"
    assert "backlog.status-invalid" in _rules(
        backlog.validate_item(good_path, status_mismatch_text)
    )


def test_legacy_bullet_format_parity(tmp_path: Path) -> None:
    p = tmp_path / "backlog" / "open" / "20261127-demo-01-leg001-legacy.backlog.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    valid_legacy = (
        "- Id: leg001\n"
        "- Status: open\n"
        "- Set: demo\n"
        "- Priority: medium\n"
        "- Work-Kind: chore\n"
        "- Summary: Legacy bullet item\n"
        "\n"
        "## Workflow history\n"
        "- 2026-11-27 open (test): created\n"
        "\n"
        "Body prose.\n"
    )
    assert backlog.validate_item(p, valid_legacy) == []

    dup_bullet = valid_legacy.replace(
        "- Work-Kind: chore\n", "- Work-Kind: chore\n- Kind: bug\n"
    )
    assert "backlog.metadata-bullet-repeated" in {
        d.rule for d in backlog.validate_item(p, dup_bullet)
    }

    no_history = valid_legacy.split("## Workflow history")[0] + "\nBody prose.\n"
    assert "backlog.history-empty" in {
        d.rule for d in backlog.validate_item(p, no_history)
    }


def test_mixed_aw_records_and_agents_backlog_resolution_note_and_close(
    tmp_path: Path,
) -> None:
    from agent_workflows.migrations.chain import MetadataSchemaError

    repo = _init_git_repo(tmp_path)
    aw_rec = repo / ".aw" / "records"
    agents_rec = repo / ".agents"
    (agents_rec / "backlog" / "open").mkdir(parents=True, exist_ok=True)
    (agents_rec / "backlog" / "blocked").mkdir(parents=True, exist_ok=True)
    (agents_rec / "meta").mkdir(parents=True, exist_ok=True)

    _create_log_backlog(aw_rec, repo, "mix001", status="open", slug="in-aw")
    agents_open = _create_log_backlog(
        agents_rec, repo, "mix002", status="open", slug="in-agents"
    )
    agents_blocked = _create_log_backlog(
        agents_rec,
        repo,
        "mix003",
        status="blocked",
        extra_fields={"gate_kind": "decision", "gate_ref": "D7"},
        slug="agents-blocked",
    )

    # 0. Without a schema-2 stamp, MetadataSchemaError propagates untouched (spec 45xew-rij49 AC-11)
    with pytest.raises(MetadataSchemaError):
        backlog.validate_item(
            agents_open, agents_open.read_text(encoding="utf-8"), repo_root=repo
        )

    # Stamp schema 2 as a migrated mixed-layout repository (spec 45xew-rij49 C12(b))
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps({"metadata_schema": 2}), encoding="utf-8"
    )

    # 1. aw backlog check validates both trees cleanly
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        assert backlog.run_check(_check_args(repo)) == 0
    assert backlog.existing_backlog_ids(repo) == {"mix001", "mix002", "mix003"}

    # 2. aw backlog note appends to .agents/meta/mix002.jsonl (not .aw/records/meta/)
    note_args = argparse.Namespace(
        dir=str(repo),
        path=str(agents_open),
        selector=None,
        message="mixed layout note recorded",
    )
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        assert backlog.run_note(note_args) == 0
    agents_ctx = backlog._records_context(agents_rec, repo)
    hist = meta.history("mix002", project_context=agents_ctx)
    assert any(
        ev.get("op") == "note" and ev.get("message") == "mixed layout note recorded"
        for ev in hist
    )
    assert not (aw_rec / "meta" / "mix002.jsonl").exists()

    # 3. set_records.close_on_answer closes .agents/backlog/blocked item into .agents/backlog/done/
    closed_dest = set_records.close_on_answer(repo, agents_blocked)
    assert closed_dest == agents_rec / "backlog" / "done" / agents_blocked.name
    assert closed_dest.is_file()
    assert not agents_blocked.exists()
    closed_text = closed_dest.read_text(encoding="utf-8")
    assert backlog.validate_item(closed_dest, closed_text, repo_root=repo) == []
    closed_state = meta.read("mix003", project_context=agents_ctx)
    assert closed_state.status == "done"
    assert not closed_state.fields.get("gate_kind")


def test_read_only_validation_and_find_do_not_create_index_db_in_uninitialized_dir(
    tmp_path: Path,
) -> None:
    uninit = tmp_path / "uninit_dir"
    (uninit / ".aw" / "records" / "backlog" / "open").mkdir(parents=True, exist_ok=True)
    (uninit / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    item_path = _create_log_backlog(
        uninit / ".aw" / "records",
        uninit,
        "uni001",
        status="open",
        summary="Uninitialized dir item",
        slug="uninit",
    )
    # Remove any state dir created by meta.create so we start completely uninitialized
    state_dir = uninit / ".aw" / "state"
    if state_dir.exists():
        import shutil

        shutil.rmtree(state_dir)
    assert not (state_dir / "index.db").exists()

    text = item_path.read_text(encoding="utf-8")
    assert backlog.validate_item(item_path, text) == []
    found = backlog.find_item(uninit, "uni001")
    assert found is not None and found.summary == "Uninitialized dir item"
    assert backlog.existing_backlog_ids(uninit) == {"uni001"}
    assert backlog.blocks_release_of_item(uninit, "uni001") is None
    assert not (state_dir / "index.db").exists()
    assert not state_dir.exists()


def test_backlog_readers_and_duplicate_detection_on_log_format_items(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path, with_release=True)
    rec_root = repo / ".aw" / "records"

    _create_log_backlog(
        rec_root,
        repo,
        "dup001",
        status="open",
        set_id="alpha",
        priority="high",
        work_kind="bug",
        summary="Regression in alpha_parser_engine module",
        body="\nReproduced via test_alpha_parser_roundtrip in CI.\n",
        extra_fields={"blocks_release": "next"},
        slug="alpha-parser",
    )
    _create_log_backlog(
        rec_root,
        repo,
        "dup002",
        status="open",
        set_id="beta",
        priority="low",
        work_kind="chore",
        summary="Cleanup helper_gamma_runner",
        body="\nNo distinctive test token here.\n",
        slug="beta-cleanup",
    )

    assert backlog.existing_backlog_ids(repo) == {"dup001", "dup002"}
    assert backlog.blocks_release_of_item(repo, "dup001") == "next"
    assert backlog.blocks_release_of_item(repo, "dup002") is None
    assert backlog.blocks_release_of_item(repo, "missing") is None

    found = backlog.find_item(repo, "dup001")
    assert found is not None
    assert found.id == "dup001"
    assert found.status == "open"
    assert found.set == "alpha"
    assert found.priority == "high"
    assert found.kind == "bug"
    assert found.summary == "Regression in alpha_parser_engine module"
    assert found.blocks_release == "next"

    # Cross-summary-and-body co-occurrence: summary has no distinctive token,
    # body carries one token from log-stored summary (alpha_parser_engine) +
    # one token from .backlog.md body (test_alpha_parser_roundtrip).
    co_cands = backlog.find_duplicate_candidates(
        repo,
        summary="General follow-up note",
        body="Investigate alpha_parser_engine and test_alpha_parser_roundtrip failures",
    )
    assert [c.id for c in co_cands] == ["dup001"]
    assert co_cands[0].reason == "co-occurring tokens"
    assert co_cands[0].shared_tokens == {
        "alpha_parser_engine",
        "test_alpha_parser_roundtrip",
    }

    # run_new duplicate advisory detection on log-format corpus
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        rc = backlog.run_new(
            _new_backlog_args(
                repo,
                summary="Another issue in alpha_parser_engine",
                body="",
                apply=False,
                json=True,
            )
        )
    assert rc == 0
    payload = json.loads(out.getvalue())
    assert payload["data"]["duplicate_candidate_count"] == 1
    assert payload["data"]["duplicate_candidates"][0]["id"] == "dup001"


def test_check_engine_check_content_backlog_log_format(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    rec_root = repo / ".aw" / "records"
    _create_log_backlog(
        rec_root,
        repo,
        "chk001",
        status="open",
        summary="Clean log-format item for check_engine",
        slug="clean",
    )

    drifts = check_engine.check_content(repo, "backlog")
    errors = [d for d in drifts if (d.severity or "error") != "info"]
    assert errors == []

    # Add corrupt log-backed item and confirm check_content fails closed
    bad_path = (
        rec_root / "backlog" / "open" / "20261127-demo-01-chk002-corrupt.backlog.md"
    )
    bad_path.write_text(
        meta.render_in_file_mirror("chk002", "backlog", "open") + "\nBody.\n",
        encoding="utf-8",
    )
    (rec_root / "meta" / "chk002.jsonl").write_text("not-json\n", encoding="utf-8")
    drifts_bad = check_engine.check_content(repo, "backlog")
    assert any(d.rule == "backlog.id-invalid" for d in drifts_bad)


def test_enforce_freeze_time_refusal_cache_invalidation_on_meta_log_lifecycle(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    rec_root = repo / ".aw" / "records"
    item_path = _create_log_backlog(
        rec_root,
        repo,
        "frz001",
        status="open",
        summary="Freeze gate cache test item",
        slug="freeze-cache",
    )
    log_path = rec_root / "meta" / "frz001.jsonl"
    valid_log_bytes = log_path.read_bytes()
    rel_file = item_path.relative_to(repo).as_posix()
    queue = [
        {
            "id6": "frz001",
            "artifact_type": "backlog",
            "status": "open",
            "initial_status": "open",
            "action": "execute",
            "configured_file": rel_file,
            "dependencies": [],
        }
    ]

    # 1. Valid log present -> passes
    runner_shared.enforce_freeze_time_refusal(queue, repo=repo, color=False)

    # 2. Delete meta/<id6>.jsonl without touching .backlog.md -> cache invalidates -> refuses
    log_path.unlink()
    with pytest.raises(runner_shared.DriverError) as exc_deleted:
        runner_shared.enforce_freeze_time_refusal(queue, repo=repo, color=False)
    assert "RUN-STRUCTURE-PREFLIGHT" in str(exc_deleted.value)

    # 3. Re-create valid meta/<id6>.jsonl without touching .backlog.md -> cache invalidates -> passes
    log_path.write_bytes(valid_log_bytes)
    runner_shared.enforce_freeze_time_refusal(queue, repo=repo, color=False)

    # 4. Modify meta/<id6>.jsonl to corrupt JSON without touching .backlog.md -> cache invalidates -> refuses
    log_path.write_text("{corrupt\n", encoding="utf-8")
    with pytest.raises(runner_shared.DriverError) as exc_corrupt:
        runner_shared.enforce_freeze_time_refusal(queue, repo=repo, color=False)
    assert "backlog.id-invalid" in str(exc_corrupt.value)


def _populate_lane_branch(
    repo: Path,
    branch_name: str,
    mutate_fn,
) -> str:
    base_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    wt = repo.parent / f"wt-{branch_name.replace('/', '-')}"
    subprocess.run(
        ["git", "worktree", "add", "-b", branch_name, str(wt), base_sha],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    try:
        mutate_fn(wt)
        subprocess.run(["git", "add", "."], cwd=wt, check=True)
        subprocess.run(
            ["git", "commit", "-qm", "lane defect backlogs"], cwd=wt, check=True
        )
    finally:
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(wt)],
            cwd=repo,
            check=True,
            capture_output=True,
        )
    return base_sha


def test_perform_coordinator_proposal_file_recovers_log_backed_lane_backlog(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path, with_release=True)
    plan_path = _create_log_backlog(
        repo / ".aw" / "records", repo, "prp000", status="open", slug="seed"
    )
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "seed"], cwd=repo, check=True)

    valid_rel_holder: list[str] = []
    missing_rel_holder: list[str] = []
    corrupt_rel_holder: list[str] = []

    def _mutate(wt: Path) -> None:
        rec = wt / ".aw" / "records"
        # Valid log-backed lane defect backlog
        valid_p = _create_log_backlog(
            rec,
            wt,
            "rec001",
            status="open",
            set_id="rec001",
            priority="high",
            work_kind="bug",
            summary="Recovered log-backed lane defect",
            extra_fields={"blocks_release": "next"},
            slug="recovered-log",
        )
        valid_rel_holder.append(valid_p.relative_to(wt).as_posix())

        # YAML-mirror lane backlog missing companion log
        missing_p = (
            rec / "backlog" / "open" / "20261127-mis001-01-mis001-no-log.backlog.md"
        )
        missing_p.write_text(
            meta.render_in_file_mirror("mis001", "backlog", "open") + "\nBody.\n",
            encoding="utf-8",
        )
        missing_rel_holder.append(missing_p.relative_to(wt).as_posix())

        # YAML-mirror lane backlog with invalid companion log
        corrupt_p = (
            rec / "backlog" / "open" / "20261127-bad001-01-bad001-bad-log.backlog.md"
        )
        corrupt_p.write_text(
            meta.render_in_file_mirror("bad001", "backlog", "open") + "\nBody.\n",
            encoding="utf-8",
        )
        (rec / "meta" / "bad001.jsonl").write_text("{invalid\n", encoding="utf-8")
        corrupt_rel_holder.append(corrupt_p.relative_to(wt).as_posix())

    lane_branch = "aw/lane/prp001"
    base_sha = _populate_lane_branch(repo, lane_branch, _mutate)

    run_dir = tmp_path / "run_dir"
    run_dir.mkdir(parents=True, exist_ok=True)
    proposal = {
        "kind": "tool-defect",
        "blocked_by": "validator blocked on lane defect",
        "why": "needs coordinator triage",
        "proposed_change": "update backlog validator",
        "paths": ["agent_workflows/backlog.py"],
        "size": "material",
    }
    item = {"id6": "prp001", "configured_file": str(plan_path)}
    state = {"repo": str(repo), "run_id": "run-82gam-yox19-test"}

    with coordinator_role():
        res = runner_shared.perform_coordinator_proposal_file(
            run_dir=run_dir,
            state=state,
            item=item,
            proposal=proposal,
            lane_branch=lane_branch,
            lane_base_commit=base_sha,
        )

    assert res.filed is True
    assert res.commit is not None
    # recovered_backlog_paths carries ONLY .backlog.md paths (no .jsonl)
    assert res.recovered_backlog_paths == (valid_rel_holder[0],)
    skipped_map = dict(res.skipped_backlog_reasons)
    assert skipped_map[missing_rel_holder[0]] == "missing-companion-log"
    assert skipped_map[corrupt_rel_holder[0]].startswith("companion-log-invalid:")

    # Both the recovered .backlog.md AND its companion meta/rec001.jsonl were committed on main
    committed_files = set(
        subprocess.run(
            ["git", "show", "--pretty=", "--name-only", res.commit],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        )
        .stdout.strip()
        .splitlines()
    )
    assert valid_rel_holder[0] in committed_files
    assert ".aw/records/meta/rec001.jsonl" in committed_files
    assert res.record_path in committed_files
    assert f".aw/records/meta/{res.record_id6}.jsonl" in committed_files

    # Main passes aw backlog check cleanly
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        assert backlog.run_check(_check_args(repo)) == 0


def test_perform_coordinator_proposal_file_hook_reject_rollback_keeps_proposal_log(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path, with_release=True)

    def _mutate(wt: Path) -> None:
        _create_log_backlog(
            wt / ".aw" / "records",
            wt,
            "rbk001",
            status="open",
            set_id="rbk001",
            priority="high",
            work_kind="bug",
            summary="Lane defect rejected by commit hook",
            extra_fields={"blocks_release": "next"},
            slug="hook-reject",
        )

    lane_branch = "aw/lane/prp002"
    base_sha = _populate_lane_branch(repo, lane_branch, _mutate)

    run_dir = tmp_path / "run_dir_rb"
    run_dir.mkdir(parents=True, exist_ok=True)
    proposal = {
        "kind": "tool-defect",
        "blocked_by": "hook rejection rollback test",
        "why": "verify proposal log retained on fallback retry",
        "proposed_change": "retain proposal companion log on rollback",
        "paths": ["agent_workflows/runner_shared.py"],
        "size": "material",
    }
    item = {"id6": "prp002"}
    state = {"repo": str(repo), "run_id": "run-82gam-yox19-rb"}

    from agent_workflows import git_commit_helper as _gch

    real_offer_commit = _gch.offer_commit
    call_paths: list[list[str]] = []

    def _reject_first_then_commit(repo_root, paths, **kwargs):
        call_paths.append(list(paths))
        if len(call_paths) == 1:
            raise RuntimeError("simulated pre-commit hook failure on lane backlog")
        return real_offer_commit(repo_root, paths, **kwargs)

    with (
        mock.patch.object(_gch, "offer_commit", side_effect=_reject_first_then_commit),
        coordinator_role(),
    ):
        res = runner_shared.perform_coordinator_proposal_file(
            run_dir=run_dir,
            state=state,
            item=item,
            proposal=proposal,
            lane_branch=lane_branch,
            lane_base_commit=base_sha,
        )

    assert res.filed is True
    assert res.commit is not None
    assert res.recovered_backlog_paths == ()
    assert any(
        reason == "commit-hook-rejected" for _, reason in res.skipped_backlog_reasons
    )
    assert len(call_paths) == 2
    # Retry commit must include BOTH new_record_rel AND the proposal's own meta/<record_id6>.jsonl
    assert res.record_path in call_paths[1]
    assert f".aw/records/meta/{res.record_id6}.jsonl" in call_paths[1]

    committed_files = set(
        subprocess.run(
            ["git", "show", "--pretty=", "--name-only", res.commit],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        )
        .stdout.strip()
        .splitlines()
    )
    assert res.record_path in committed_files
    assert f".aw/records/meta/{res.record_id6}.jsonl" in committed_files
    assert ".aw/records/meta/rbk001.jsonl" not in committed_files
    assert not (repo / ".aw" / "records" / "meta" / "rbk001.jsonl").exists()


def test_set_records_promote_question_to_backlog_and_close_on_answer(
    tmp_path: Path,
) -> None:
    repo = _init_git_repo(tmp_path)
    _create_log_backlog(
        repo / ".aw" / "records",
        repo,
        "exi001",
        status="open",
        summary="Pre-existing log-format backlog item",
        slug="existing",
    )

    promo = set_records.promote_question_to_backlog(
        repo,
        decision_number=17,
        summary="Blocking question requiring maintainer decision",
        resume_command="aw oc run all",
        context="Context for decision 17",
    )
    assert promo.path.is_file()
    assert promo.backlog_id != "exi001"
    assert promo.decision_ref == "D17"
    promo_text = promo.path.read_text(encoding="utf-8")
    assert backlog.validate_item(promo.path, promo_text, repo_root=repo) == []

    closed_path = set_records.close_on_answer(repo, promo.path)
    assert closed_path.is_file()
    assert closed_path.parent.name == "done"
    assert not promo.path.exists()
    closed_text = closed_path.read_text(encoding="utf-8")
    assert backlog.validate_item(closed_path, closed_text, repo_root=repo) == []
    closed_item = backlog.find_item(repo, promo.backlog_id)
    assert closed_item is not None
    assert closed_item.status == "done"
    assert closed_item.gate_kind is None
    assert closed_item.gate_ref is None
