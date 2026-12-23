"""Behavioral tests for pre-migration review baselines in the review-staleness advisory.

IPD 99dob-kab27 (backlog 42nik-xuq14). Exercises real git repositories migrated with
``tools.migrations.m0001_metadata_v2.run(repo, apply=True, commit=True)`` and asserts on
returned ``ReviewStaleness`` verdicts and baseline commit SHAs.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Sequence, Tuple

import pytest

from agent_workflows import artifact_meta
from agent_workflows.plan_readiness import (
    clear_review_staleness_cache,
    review_staleness_from_texts,
    review_staleness_index,
)
from tests.test_m0001_roundtrip import _commit_all, _git, _init_git_repo
from tools.migrations import m0001_metadata_v2

REPO_ROOT = Path(__file__).resolve().parent.parent
PLAN_ID6 = "lg0001"
PLAN_FILENAME = f"20261101-demo-01-{PLAN_ID6}-legacy-baseline.ipd.md"


def _legacy_plan_text(
    *,
    status: str,
    e01_text: str,
    history_lines: Sequence[str],
    id6: str = PLAN_ID6,
    scope_paths: str = "README.md",
) -> str:
    history_block = "\n".join(history_lines)
    return (
        f"# IPD: Legacy baseline fixture ({id6})\n\n"
        f"- Id: {id6}\n"
        f"- Status: {status}\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Kind: child\n"
        "- Priority: medium\n"
        "- Work-Kind: chore\n"
        "- Item-Dependencies: none\n"
        f"- Scope-Paths: {scope_paths}\n"
        "- Short-Description: Legacy plan migrated to metadata v2\n\n"
        "## Goal\n\n"
        "Verify pre-migration review baselines survive metadata migration.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: work\n\n"
        f"- [ ] E-01 {e01_text}\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: check.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Workflow history\n\n"
        f"{history_block}\n"
    )


def _head_sha(repo: Path) -> str:
    return _git(repo, "rev-parse", "HEAD").stdout.strip().lower()


def _schema_hash_for_loader(loader_version: str) -> str:
    items = []
    for t in sorted(artifact_meta.REGISTRY.keys()):
        field_items = []
        for f in sorted(artifact_meta.REGISTRY[t].keys()):
            fdef = artifact_meta.REGISTRY[t][f]
            vals = sorted(list(fdef.allowed_values)) if fdef.allowed_values else []
            field_items.append((f, fdef.value_type, fdef.ownership, vals))
        items.append((t, field_items))
    return hashlib.sha256(
        json.dumps(
            {
                "version": artifact_meta.LAYOUT_VERSION,
                "loader": loader_version,
                "registry": items,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()


def _setup_migrated_approval_fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str,
    edit_e01_in_approval: bool = False,
) -> Tuple[Path, Path, str, str, str]:
    repo = _init_git_repo(tmp_path, monkeypatch, name=name)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    plan_dir = repo / ".aw" / "records" / "plans" / "pending"
    plan_dir.mkdir(parents=True, exist_ok=True)
    plan_path = plan_dir / PLAN_FILENAME
    rel_posix = plan_path.relative_to(repo).as_posix()

    plan_path.write_text(
        _legacy_plan_text(
            status="reviewed",
            e01_text="Original item",
            history_lines=["- 2026-11-01 /plan-review (reviewer): APPROVE"],
        ),
        encoding="utf-8",
    )
    _commit_all(repo, f"plan-review: review {PLAN_ID6}")
    pr_sha = _head_sha(repo)

    approved_e01 = "Approved change" if edit_e01_in_approval else "Original item"
    plan_path.write_text(
        _legacy_plan_text(
            status="approved",
            e01_text=approved_e01,
            history_lines=[
                "- 2026-11-02 approved (aw set, --by-human): human approval",
                "- 2026-11-01 /plan-review (reviewer): APPROVE",
            ],
        ),
        encoding="utf-8",
    )
    _commit_all(repo, f"chore(records): approve {PLAN_ID6}")
    approval_sha = _head_sha(repo)

    applied = m0001_metadata_v2.run(repo, apply=True, commit=True)
    assert applied["applied"] is True
    return repo, plan_path, rel_posix, pr_sha, approval_sha


def _edit_e01_and_commit(repo: Path, plan_path: Path, old: str, new: str) -> None:
    text = plan_path.read_text(encoding="utf-8")
    assert old in text
    plan_path.write_text(text.replace(old, new, 1), encoding="utf-8")
    _commit_all(repo, f"chore(plans): edit E-01 in {PLAN_ID6}")


def test_migrated_approval_only_not_stale_then_detects_later_edit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 test 1: pre-migration approval is not stale after migration; later E-01 edit cites approval SHA."""
    repo, plan_path, rel_posix, _pr_sha, approval_sha = (
        _setup_migrated_approval_fixture(tmp_path, monkeypatch, name="approval_only")
    )

    clear_review_staleness_cache(repo)
    stale_after_migration = review_staleness_index(repo, [plan_path])
    assert rel_posix not in stale_after_migration

    _edit_e01_and_commit(repo, plan_path, "Original item", "Edited after migration")
    clear_review_staleness_cache(repo)
    stale_after_edit = review_staleness_index(repo, [plan_path])
    assert rel_posix in stale_after_edit
    assert stale_after_edit[rel_posix].reasons == ("substantive-edit",)
    assert stale_after_edit[rel_posix].reviewed_commit == approval_sha


def test_migrated_reviewed_change_approved_not_stale_then_detects_later_edit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 test 2: pre-migration approval that also edited E-01 stays the baseline after migration."""
    repo, plan_path, rel_posix, _pr_sha, approval_sha = (
        _setup_migrated_approval_fixture(
            tmp_path,
            monkeypatch,
            name="reviewed_change_approved",
            edit_e01_in_approval=True,
        )
    )

    clear_review_staleness_cache(repo)
    stale_after_migration = review_staleness_index(repo, [plan_path])
    assert rel_posix not in stale_after_migration

    _edit_e01_and_commit(repo, plan_path, "Approved change", "Edited after migration")
    clear_review_staleness_cache(repo)
    stale_after_edit = review_staleness_index(repo, [plan_path])
    assert rel_posix in stale_after_edit
    assert stale_after_edit[rel_posix].reasons == ("substantive-edit",)
    assert stale_after_edit[rel_posix].reviewed_commit == approval_sha


def test_migrated_reviewed_only_not_stale_then_detects_later_edit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 test 3: pre-migration plan-review baseline is not stale after migration; later edit cites review SHA."""
    repo = _init_git_repo(tmp_path, monkeypatch, name="reviewed_only")
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    plan_dir = repo / ".aw" / "records" / "plans" / "pending"
    plan_dir.mkdir(parents=True, exist_ok=True)
    plan_path = plan_dir / PLAN_FILENAME
    rel_posix = plan_path.relative_to(repo).as_posix()

    plan_path.write_text(
        _legacy_plan_text(
            status="reviewed",
            e01_text="Original item",
            history_lines=["- 2026-11-01 /plan-review (reviewer): APPROVE"],
        ),
        encoding="utf-8",
    )
    _commit_all(repo, f"plan-review: review {PLAN_ID6}")
    pr_sha = _head_sha(repo)

    applied = m0001_metadata_v2.run(repo, apply=True, commit=True)
    assert applied["applied"] is True

    clear_review_staleness_cache(repo)
    stale_after_migration = review_staleness_index(repo, [plan_path])
    assert rel_posix not in stale_after_migration

    _edit_e01_and_commit(repo, plan_path, "Original item", "Edited after migration")
    clear_review_staleness_cache(repo)
    stale_after_edit = review_staleness_index(repo, [plan_path])
    assert rel_posix in stale_after_edit
    assert stale_after_edit[rel_posix].reasons == ("substantive-edit",)
    assert stale_after_edit[rel_posix].reviewed_commit == pr_sha


def test_migrated_approval_detects_later_scope_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 test 4: adding a scope path post-migration reports substantive-edit against the approval SHA."""
    repo, plan_path, rel_posix, _pr_sha, approval_sha = (
        _setup_migrated_approval_fixture(
            tmp_path, monkeypatch, name="later_scope_change"
        )
    )

    env = dict(os.environ)
    prev_py = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{REPO_ROOT}{os.pathsep}{prev_py}" if prev_py else str(REPO_ROOT)
    )
    env["AW_NO_REEXEC"] = "1"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agent_workflows",
            "ipd",
            "scope",
            "add",
            PLAN_ID6,
            "docs/x.md",
            "--yes",
            "--dir",
            str(repo),
        ],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"

    if _git(repo, "status", "--porcelain").stdout.strip():
        _commit_all(repo, f"chore(records): add docs/x.md scope to {PLAN_ID6}")

    clear_review_staleness_cache(repo)
    stale = review_staleness_index(repo, [plan_path])
    assert rel_posix in stale
    assert stale[rel_posix].reasons == ("substantive-edit",)
    assert stale[rel_posix].reviewed_commit == approval_sha


@pytest.mark.core
def test_stale_pre_fix_cache_row_ignored_and_not_served(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 test 5: pre-fix schema_hash cache rows are ignored by direct reads and review_staleness_index."""
    repo, plan_path, rel_posix, pr_sha, _approval_sha = (
        _setup_migrated_approval_fixture(tmp_path, monkeypatch, name="stale_cache_row")
    )
    clear_review_staleness_cache(repo)

    state_root = repo / ".aw" / "state"
    state_root.mkdir(parents=True, exist_ok=True)
    db_file = state_root / "index.db"
    log_path = repo / ".aw" / "records" / "meta" / f"{PLAN_ID6}.jsonl"
    plan_st = plan_path.stat()
    log_st = log_path.stat()
    head_sha = _head_sha(repo)
    ctx = artifact_meta.legacy_context(repo)

    def _seed_stale_staleness_db(loader_version: str) -> None:
        for suffix in ("", "-wal", "-shm"):
            cand = Path(f"{db_file}{suffix}")
            if cand.exists():
                cand.unlink()
        conn = sqlite3.connect(str(db_file))
        try:
            conn.executescript(
                """
                CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE review_staleness_cache (
                    rel_posix TEXT PRIMARY KEY,
                    head_sha TEXT NOT NULL,
                    plan_mtime_ns INTEGER NOT NULL,
                    plan_size INTEGER NOT NULL,
                    log_mtime_ns INTEGER NOT NULL,
                    log_size INTEGER NOT NULL,
                    reviewed_commit TEXT,
                    reasons_json TEXT NOT NULL,
                    question_ids_json TEXT NOT NULL
                );
                """
            )
            conn.execute(
                "INSERT INTO meta (key, value) VALUES ('schema_hash', ?)",
                (_schema_hash_for_loader(loader_version),),
            )
            conn.execute(
                """
                INSERT INTO review_staleness_cache (
                    rel_posix, head_sha, plan_mtime_ns, plan_size,
                    log_mtime_ns, log_size, reviewed_commit,
                    reasons_json, question_ids_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rel_posix,
                    head_sha,
                    plan_st.st_mtime_ns,
                    plan_st.st_size,
                    log_st.st_mtime_ns,
                    log_st.st_size,
                    pr_sha,
                    json.dumps(["substantive-edit"]),
                    json.dumps([]),
                ),
            )
            conn.commit()
        finally:
            conn.close()

    # Check both the log_v7 hash named in the plan and the immediately preceding log_v9 hash.
    _seed_stale_staleness_db("log_v9")
    assert (
        artifact_meta.read_review_staleness_cache([rel_posix], project_context=ctx)
        == {}
    )

    _seed_stale_staleness_db("log_v7")
    assert (
        artifact_meta.read_review_staleness_cache([rel_posix], project_context=ctx)
        == {}
    )

    # Without clearing the cache and without any prior artifact_meta read, review_staleness_index
    # must ignore the stale log_v7 row and compute that the migrated plan is not stale.
    stale = review_staleness_index(repo, [plan_path])
    assert rel_posix not in stale
    assert artifact_meta.LOADER_VERSION.startswith("log_v")
    assert int(artifact_meta.LOADER_VERSION.removeprefix("log_v")) >= 10


@pytest.mark.core
def test_review_staleness_from_texts_with_and_without_states(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-04 test 6: pure predicate honors per-side states and preserves state-less caller behavior."""
    repo, plan_path, rel_posix, _pr_sha, approval_sha = (
        _setup_migrated_approval_fixture(tmp_path, monkeypatch, name="pure_predicate")
    )

    approval_blob = _git(repo, "show", f"{approval_sha}:{rel_posix}").stdout
    migrated_text = plan_path.read_text(encoding="utf-8")
    ctx = artifact_meta.legacy_context(repo)
    with artifact_meta.ephemeral_if_uninitialized():
        cur_state = artifact_meta.read(PLAN_ID6, project_context=ctx)

    # With current_state supplied, legacy approval blob vs migrated text matches cleanly.
    assert (
        review_staleness_from_texts(
            approval_blob,
            migrated_text,
            approval_sha,
            current_state=cur_state,
        )
        is None
    )

    # With neither state supplied, existing callers still observe substantive-edit.
    stateless = review_staleness_from_texts(approval_blob, migrated_text, approval_sha)
    assert stateless is not None
    assert stateless.reasons == ("substantive-edit",)

    # Identical post-migration text with two States whose scope_paths differ reports substantive-edit
    # even when reviewed_scope_paths and current_scope_paths are omitted.
    expanded_fields = dict(cur_state.fields)
    expanded_fields["scope_paths"] = ["README.md", "docs/x.md"]
    expanded_state = dataclasses.replace(cur_state, fields=expanded_fields)
    same_text_diff_state = review_staleness_from_texts(
        migrated_text,
        migrated_text,
        approval_sha,
        reviewed_state=cur_state,
        current_state=expanded_state,
    )
    assert same_text_diff_state is not None
    assert same_text_diff_state.reasons == ("substantive-edit",)
