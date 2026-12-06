"""Behavioral tests for preserving legacy Status bullet remainders as Status-Note (IPD 37qom-kiy51).

Covers spec 45xew-rij49 AC-10 (every legacy field value remains recoverable after m0001
migration) and AC-40 (staged prompts remain upload-ready without injected body sections).
Uses only self-contained tmp_path fixtures so tests pass on both pre-cutover schema-1
and post-cutover schema-2 trees.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

import pytest

from agent_workflows import artifact_meta
from tools.migrations import m0001_convert, m0001_verify

pytestmark = pytest.mark.core

_DEFAULT_GITIGNORE = (
    "/state/\n"
    "/config/local.json\n"
    "records/history.jsonl\n"
    "records/plans/INDEX.json\n"
    "records/runs/\n"
)

_QHH6MB_STATUS_NOTE = (
    "(approved + plan-reviewed twice + executed 2026-07-06; see DECISIONS D44). Tag\n"
    "`v1.0.0` created; `VERSION` baked to `1.0.0`; suite 52 -> 75 green."
)

_QHH6MB_SHAPED_PLAN = (
    "# IPD-1: versioning migration - git-tag-driven semver (baseline v1.0.0)\n\n"
    "- Date: 2026-07-06\n"
    "- Concern: versioning / release engineering\n"
    "- Scope: version scheme migration.\n"
    "- Status: DONE (approved + plan-reviewed twice + executed 2026-07-06; see DECISIONS D44). Tag\n"
    "  `v1.0.0` created; `VERSION` baked to `1.0.0`; suite 52 -> 75 green.\n"
    "- Author: tester\n"
    "- Id: sn1001\n"
    "- Set: demo\n"
    "- Order: 1\n"
    "- Kind: child\n"
    "- Item-Dependencies: none\n"
    "- Short-Description: Synthesized annotated-status executed plan fixture\n\n"
    "## Goal\n\n"
    "Verify legacy Status remainder preservation.\n"
)


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _init_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str = "repo",
) -> Path:
    """Create a fresh isolated git repo with AW_HOME pointed into tmp_path."""
    aw_home = tmp_path / f"aw_home_{name}"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.setenv("HOME", str(aw_home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(aw_home / "xdg"))

    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / ".aw" / "records").mkdir(parents=True)
    (repo / ".aw" / ".gitignore").write_text(_DEFAULT_GITIGNORE, encoding="utf-8")
    return repo


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    return [
        artifact_meta.decode_line(line)
        for line in path.read_text(encoding="utf-8").splitlines(keepends=True)
        if line.strip()
    ]


def test_split_legacy_status_handles_empty_bare_and_multiline_annotations() -> None:
    """_split_legacy_status splits once on whitespace and preserves multiline continuations."""
    assert m0001_convert._split_legacy_status(None) == (None, None)
    assert m0001_convert._split_legacy_status("") == (None, None)
    assert m0001_convert._split_legacy_status("   \n\t ") == (None, None)
    assert m0001_convert._split_legacy_status("approved") == ("approved", None)
    assert m0001_convert._split_legacy_status("  DONE  ") == ("done", None)
    raw = f"DONE {_QHH6MB_STATUS_NOTE}"
    assert m0001_convert._split_legacy_status(raw) == ("done", _QHH6MB_STATUS_NOTE)


def test_annotated_multiline_status_preserved_as_status_note_and_verified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Synthesized 71nat-juq34-shaped plan converts status to executed and preserves Status-Note."""
    repo = _init_repo(tmp_path, monkeypatch, name="annotated_status")
    rec = repo / ".aw" / "records"
    plan_dir = rec / "plans" / "executed"
    plan_dir.mkdir(parents=True)
    plan_path = plan_dir / "20260706-demo-01-sn1001-versioning-migration.ipd.md"
    plan_path.write_text(_QHH6MB_SHAPED_PLAN, encoding="utf-8")

    # Direct build_record_log check
    id6, art_type, events, parsed_meta = m0001_convert.build_record_log(
        plan_path, rec, repo_root=repo
    )
    assert id6 == "sn1001"
    assert art_type == "ipd"
    assert events[0]["fields"]["status"] == "executed"
    assert ("Status-Note", _QHH6MB_STATUS_NOTE) in parsed_meta["body_sections"]

    # Full convert_records + verify_round_trip check
    pre_copy = tmp_path / "pre_annotated"
    shutil.copytree(rec, pre_copy)

    m0001_convert.convert_records(
        repo,
        records_root=rec,
        pre_step3_records_root=pre_copy,
        repo_root=repo,
        record_types=m0001_convert.ALL_RECORD_TYPES,
    )

    log_events = _read_jsonl(rec / "meta" / "sn1001.jsonl")
    assert log_events[0]["fields"]["status"] == "executed"

    rewritten = plan_path.read_text(encoding="utf-8")
    assert "## Status-Note\n" in rewritten
    assert _QHH6MB_STATUS_NOTE in rewritten
    assert "D44" in rewritten
    assert (
        "`v1.0.0` created; `VERSION` baked to `1.0.0`; suite 52 -> 75 green."
        in rewritten
    )

    rt = m0001_verify.verify_round_trip(
        repo,
        pre_conversion_records_root=pre_copy,
        converted_records_root=rec,
    )
    assert rt["round_trip_passed"] is True, rt["errors"]
    assert rt["errors"] == []


def test_bare_status_token_emits_no_status_note_and_verifies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A bare single-token Status bullet emits no Status-Note section and passes round-trip."""
    repo = _init_repo(tmp_path, monkeypatch, name="bare_status")
    rec = repo / ".aw" / "records"
    plan_dir = rec / "plans" / "pending"
    plan_dir.mkdir(parents=True)
    plan_path = plan_dir / "20261101-demo-02-sn1002-bare-status.ipd.md"
    plan_path.write_text(
        "# Bare Status Plan\n\n"
        "- Id: sn1002\n"
        "- Status: approved\n"
        "- Set: demo\n"
        "- Order: 2\n"
        "- Kind: child\n"
        "- Item-Dependencies: none\n"
        "- Short-Description: Plan with bare status token\n\n"
        "## Goal\n\n"
        "Confirm no Status-Note is added.\n",
        encoding="utf-8",
    )

    _, _, events, parsed_meta = m0001_convert.build_record_log(
        plan_path, rec, repo_root=repo
    )
    assert events[0]["fields"]["status"] == "approved"
    assert all(heading != "Status-Note" for heading, _ in parsed_meta["body_sections"])

    pre_copy = tmp_path / "pre_bare"
    shutil.copytree(rec, pre_copy)

    m0001_convert.convert_records(
        repo,
        records_root=rec,
        pre_step3_records_root=pre_copy,
        repo_root=repo,
        record_types=m0001_convert.ALL_RECORD_TYPES,
    )

    rewritten = plan_path.read_text(encoding="utf-8")
    assert "## Status-Note" not in rewritten

    rt = m0001_verify.verify_round_trip(
        repo,
        pre_conversion_records_root=pre_copy,
        converted_records_root=rec,
    )
    assert rt["round_trip_passed"] is True, rt["errors"]
    assert rt["errors"] == []


def test_verify_round_trip_detects_missing_status_note_after_tampering(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Removing the Status-Note text from migrated Markdown fails verify_round_trip."""
    repo = _init_repo(tmp_path, monkeypatch, name="tamper_status_note")
    rec = repo / ".aw" / "records"
    plan_dir = rec / "plans" / "executed"
    plan_dir.mkdir(parents=True)
    plan_path = plan_dir / "20260706-demo-01-sn1003-tamper-plan.ipd.md"
    plan_path.write_text(
        _QHH6MB_SHAPED_PLAN.replace("- Id: sn1001", "- Id: sn1003"),
        encoding="utf-8",
    )

    pre_copy = tmp_path / "pre_tamper"
    shutil.copytree(rec, pre_copy)

    m0001_convert.convert_records(
        repo,
        records_root=rec,
        pre_step3_records_root=pre_copy,
        repo_root=repo,
        record_types=m0001_convert.ALL_RECORD_TYPES,
    )

    rewritten = plan_path.read_text(encoding="utf-8")
    assert _QHH6MB_STATUS_NOTE in rewritten
    tampered = rewritten.replace(f"## Status-Note\n\n{_QHH6MB_STATUS_NOTE}\n\n", "")
    assert _QHH6MB_STATUS_NOTE not in tampered
    plan_path.write_text(tampered, encoding="utf-8")

    rt = m0001_verify.verify_round_trip(
        repo,
        pre_conversion_records_root=pre_copy,
        converted_records_root=rec,
    )
    assert rt["round_trip_passed"] is False
    assert any(
        "Status annotation note missing verbatim value" in err for err in rt["errors"]
    ), rt["errors"]


def test_staged_prompt_with_annotated_status_stays_upload_ready_ac40(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Staged prompt with trailing Status text gets no Status-Note injection and passes AC-40."""
    repo = _init_repo(tmp_path, monkeypatch, name="prompt_status_note")
    rec = repo / ".aw" / "records"
    prompt_dir = rec / "prompts" / "pending"
    prompt_dir.mkdir(parents=True)
    prompt_path = prompt_dir / "20261101-demo-01-sn1004-audit.prompt.md"
    prompt_path.write_text(
        "<!-- aw-prompt: Id: sn1004 | Status: pending (awaiting reviewer note) | "
        "Kind: research | Created: 2026-11-01 | Set: demo | "
        "Short-Description: Staged prompt with annotated status -->\n\n"
        "# Upload-Ready Prompt\n\n"
        "Analyze the target design and return a downloadable markdown report.\n",
        encoding="utf-8",
    )

    id6, art_type, events, parsed_meta = m0001_convert.build_record_log(
        prompt_path, rec, repo_root=repo
    )
    assert id6 == "sn1004"
    assert art_type == "prompt"
    assert events[0]["fields"]["status"] == "pending"
    assert all(heading != "Status-Note" for heading, _ in parsed_meta["body_sections"])

    pre_copy = tmp_path / "pre_prompt"
    shutil.copytree(rec, pre_copy)

    m0001_convert.convert_records(
        repo,
        records_root=rec,
        pre_step3_records_root=pre_copy,
        repo_root=repo,
        record_types=m0001_convert.ALL_RECORD_TYPES,
    )

    rewritten = prompt_path.read_text(encoding="utf-8")
    first_line = rewritten.splitlines()[0]
    assert first_line.startswith("<!-- aw-managed-prompt:")
    assert "## Status-Note" not in rewritten
    assert "(awaiting reviewer note)" not in rewritten
    assert "# Upload-Ready Prompt" in rewritten

    rt = m0001_verify.verify_round_trip(
        repo,
        pre_conversion_records_root=pre_copy,
        converted_records_root=rec,
    )
    assert rt["round_trip_passed"] is True, rt["errors"]
    assert rt["errors"] == []
