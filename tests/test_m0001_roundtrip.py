"""Outcome tests for m0001 step-6 census, round-trip verifier, stamp, and step-7 commit.

IPD 71xug-hej68 (E-12, E-13, E-14 / V-12, V-13, V-14). Spec 45xew-rij49 Sections 5.2 steps 6-7,
5.2a items 1/3/5, AC-10, AC-16, AC-20, and AC-41.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest

from agent_workflows import artifact_meta, attention_contract, cli, git_commit_helper
from tools.migrations import layout_migration
from agent_workflows.migrations import chain
from tools.migrations import (
    m0001_convert,
    m0001_describe,
    m0001_metadata_v2,
    m0001_verify,
)

pytestmark = pytest.mark.core


_DEFAULT_GITIGNORE = (
    "/state/\n"
    "/config/local.json\n"
    "records/history.jsonl\n"
    "records/plans/INDEX.json\n"
    "records/runs/\n"
)


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def _init_git_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, name: str = "repo"
) -> Path:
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


def _commit_all(repo: Path, msg: str) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg)


def _install_precommit_gates_hook(repo: Path) -> Path:
    hook = repo / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(parents=True, exist_ok=True)
    py_exe = sys.executable
    pkg_root = Path(__file__).resolve().parent.parent
    hook.write_text(
        "#!/usr/bin/env sh\n"
        "set -eu\n"
        f'export PYTHONPATH="{pkg_root}${{PYTHONPATH:+:$PYTHONPATH}}"\n'
        f'"{py_exe}" -m agent_workflows ipd-executed-gate\n'
        f'"{py_exe}" -m agent_workflows ipd-status-untooled-gate\n'
        f'"{py_exe}" -m agent_workflows backlog-blocking-close-gate\n',
        encoding="utf-8",
    )
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return hook


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    return [
        artifact_meta.decode_line(line)
        for line in path.read_text(encoding="utf-8").splitlines(keepends=True)
        if line.strip()
    ]


# --------------------------------------------------------------------------------------
# AC-20: Census ("no sidecar (none expected)", unknown-field, unparseable, missing desc)
# --------------------------------------------------------------------------------------


def test_census_no_sidecar_none_expected_skips_absent_templates_and_lists_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-20 / 5.2a(5): repository with no id6 spec/backlog reports 'no sidecar (none expected)'."""
    repo = _init_git_repo(tmp_path, monkeypatch, name="census_no_sidecar")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "pending").mkdir(parents=True)
    (rec / "walkthroughs").mkdir(parents=True)
    (rec / "prompts" / "pending").mkdir(parents=True)
    (rec / "research").mkdir(parents=True)

    (rec / "plans" / "pending" / "20261101-demo-01-pl1001-plan.ipd.md").write_text(
        "# Plan\n\n"
        "- Id: pl1001\n"
        "- Status: approved\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Kind: child\n"
        "- Item-Dependencies: none\n"
        "- Short-Description: Plan description\n\n"
        "## Goal\n\nTest census.\n",
        encoding="utf-8",
    )
    (rec / "walkthroughs" / "20261101-demo-01-wt1001-walk.md").write_text(
        "# Walkthrough\n\n- Id: wt1001\n- Short-Description: Walk description\n\n## Notes\n\nOk.\n",
        encoding="utf-8",
    )
    # Staged prompt with no leading aw-prompt comment
    (
        rec
        / "prompts"
        / "pending"
        / "20261101-demo-01-pr1001-no-comment.agy.gemini38.prompt.md"
    ).write_text("# Prompt body without leading comment\n", encoding="utf-8")
    # Research with non-leading aw-prompt comment (body prose per OQ-04)
    (rec / "research" / "20261101-demo-01-rs1001-study.findings.md").write_text(
        "---\n"
        "id: rs1001\n"
        "status: complete\n"
        "created: 2026-11-01\n"
        "kind: findings\n"
        "set: demo\n"
        "order: 1\n"
        "summary: Study summary\n"
        "short-description: Research description\n"
        "---\n\n"
        "# Study\n\n"
        "<!-- aw-prompt: Id: pr9999 | Status: executed -->\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed no-sidecar census fixture")

    dry = m0001_metadata_v2.run(repo, apply=False)
    assert dry["status"] == "dry_run"
    census = dry["census"]
    assert census["sidecar_status"] == "no sidecar (none expected)"
    assert census["orphan_counts"] == {}
    assert census["orphan_record_count"] == 0
    assert census["unknown_field_refusal_count"] == 0
    assert census["unparseable_value_refusal_count"] == 0
    assert census["excluded_templates"] == []
    assert census["plan_role_counts"] == {"child": 1}
    assert census["absent_kind_count"] == 0
    assert census["prompts_without_comment"] == [
        "prompts/pending/20261101-demo-01-pr1001-no-comment.agy.gemini38.prompt.md"
    ]
    assert census["non_leading_research_prompt_comments"] == [
        "research/20261101-demo-01-rs1001-study.findings.md"
    ]
    # Prompt without comment lacks short_description until describer runs
    assert census["with_description_count"] == 3
    assert census["without_description_count"] == 1
    assert dry["round_trip"]["round_trip_passed"] is True

    formatted = m0001_verify.format_census(census)
    assert "no sidecar (none expected)" in formatted
    assert "Unknown-field refusals: 0" in formatted


def test_census_refuses_unknown_field_unparseable_dep_and_missing_description_on_apply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Step-6 --apply refuses unknown-field, unparseable Item-Dependencies, and missing descriptions."""
    repo = _init_git_repo(tmp_path, monkeypatch, name="census_refusals")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "pending").mkdir(parents=True)
    (rec / "walkthroughs").mkdir(parents=True)

    plan = rec / "plans" / "pending" / "20261101-demo-01-pl2001-bad.ipd.md"
    plan.write_text(
        "# Plan\n\n"
        "- Id: pl2001\n"
        "- Status: approved\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Mystery-Key: unexpected\n"
        "- Item-Dependencies: totally-broken-grammar\n\n"
        "## Goal\n\nBroken.\n",
        encoding="utf-8",
    )
    walk = rec / "walkthroughs" / "20261101-demo-01-wt2001-walk.md"
    walk.write_text(
        "# Walk\n\n- Id: wt2001\n\n## Notes\n\nNo description.\n", encoding="utf-8"
    )
    _commit_all(repo, "seed census refusal fixture")

    dry = m0001_metadata_v2.run(repo, apply=False)
    census = dry["census"]
    assert census["unknown_field_refusal_count"] == 1
    assert census["unparseable_value_refusal_count"] == 1
    assert census["without_description_count"] == 2
    assert {r["kind"] for r in census["refusals"]} == {
        "unknown-field",
        "unparseable-value",
    }

    with pytest.raises(layout_migration.PreflightGateError) as exc_refuse:
        m0001_metadata_v2.run(repo, apply=True)
    msg = str(exc_refuse.value)
    assert "unknown-field" in msg
    assert "unparseable-value" in msg
    assert "short_description" in msg
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""


# --------------------------------------------------------------------------------------
# AC-10 & AC-16: Long history line, control char, writer refusal, and sanitizer refusal
# --------------------------------------------------------------------------------------


def test_roundtrip_long_and_control_char_history_lines_and_writer_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-10: >4300 char & control-char history lines round-trip byte-for-byte; writer refuses same."""
    repo = _init_git_repo(tmp_path, monkeypatch, name="rt_long_ctrl")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "executed").mkdir(parents=True)

    long_tail = "L" * (attention_contract.MAX_PROSE_DESCRIPTIVE_LEN + 250)
    long_line = f"- 2026-11-01 executed (tester): {long_tail}"
    ctrl_line = "- 2026-11-02 note (tester): bell \x07 and ansi \x1b[31mred\x1b[0m"

    plan = rec / "plans" / "executed" / "20261101-demo-01-pl3001-long-ctrl.ipd.md"
    plan.write_text(
        "# Plan\n\n"
        "- Id: pl3001\n"
        "- Status: executed\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Note: Preserved body note\n"
        "- Short-Description: Long history test\n\n"
        "## Goal\n\nTest byte-for-byte round trip.\n\n"
        "## Workflow history\n\n"
        f"{long_line}\n"
        f"{ctrl_line}\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed long and control-char history fixture")

    dry = m0001_metadata_v2.run(repo, apply=False)
    assert dry["round_trip"]["passed"] is True
    assert dry["round_trip"]["replayed_count"] == 1
    assert not Path(dry["scratch_dir"]).exists()

    # Apply (without commit) and verify post-cutover writer validation refuses the same long & ctrl lines.
    applied = m0001_metadata_v2.run(repo, apply=True, commit=False)
    assert applied["status"] == "applied"
    log_path = rec / "meta" / "pl3001.jsonl"
    events = _read_jsonl(log_path)
    hist_lines = [
        ev["line"]
        for ev in events
        if ev.get("op") == "legacy" and ev.get("source") == "history"
    ]
    assert hist_lines == [long_line, ctrl_line]

    with pytest.raises(ValueError):
        artifact_meta.validate_new_events(
            "ipd",
            events,
            records_root=rec,
            repo_root=repo,
            migration_import=False,
        )


def test_roundtrip_leak_sanitizer_fail_refuses_apply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-16 / step 6: planted home-directory path fails leak_sanitizer and refuses --apply."""
    repo = _init_git_repo(tmp_path, monkeypatch, name="rt_leak")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "pending").mkdir(parents=True)

    planted_leak = "/ho" + "me/janedoe/secret/file.txt"
    (rec / "plans" / "pending" / "20261101-demo-01-pl4001-leak.ipd.md").write_text(
        "# Plan\n\n"
        "- Id: pl4001\n"
        "- Status: approved\n"
        "- Set: demo\n"
        "- Order: 1\n"
        f"- Note: leaked path {planted_leak}\n"
        "- Short-Description: Leak test plan\n\n"
        "## Goal\n\nBody.\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed leak fixture")

    dry = m0001_metadata_v2.run(repo, apply=False)
    assert dry["round_trip"]["round_trip_passed"] is True
    assert dry["round_trip"]["leak_fail_count"] >= 1
    assert dry["round_trip"]["passed"] is False

    with pytest.raises(layout_migration.PreflightGateError, match="leak_sanitizer"):
        m0001_metadata_v2.run(repo, apply=True)

    # Explicit opt-in --no-leak-gate allows apply via chain.MIGRATIONS while preserving diagnostics.
    from agent_workflows.migrations import chain as _chain

    applied = _chain.MIGRATIONS[0].run(repo, apply=True, no_leak_gate=True)
    assert applied["applied"] is True
    assert applied["round_trip"]["leak_fail_count"] >= 1
    assert (repo / ".aw" / "records" / "meta" / "pl4001.jsonl").is_file()


# --------------------------------------------------------------------------------------
# Step-6 stamp + rollback, step-7 hook-verified commit + marker consumption, idempotence
# --------------------------------------------------------------------------------------


def test_step6_stamp_and_rollback_restores_project_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Step-6 writes metadata_schema=2; rollback restores pre-apply project.json bytes or absence."""
    # Case A: pre-existing project.json restored byte-for-byte
    repo_a = _init_git_repo(tmp_path, monkeypatch, name="stamp_rb_existing")
    cfg_a = repo_a / ".aw" / "config"
    cfg_a.mkdir(parents=True)
    proj_a = cfg_a / "project.json"
    orig_proj_bytes = (
        json.dumps(
            {"schema_version": 2, "preset": "private-target", "role": "target"},
            indent=2,
        )
        + "\n"
    )
    proj_a.write_text(orig_proj_bytes, encoding="utf-8")
    (repo_a / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (
        repo_a
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261101-demo-01-pl5001-p.ipd.md"
    ).write_text(
        "# Plan\n\n- Id: pl5001\n- Status: approved\n- Set: demo\n- Order: 1\n- Short-Description: Desc\n",
        encoding="utf-8",
    )
    _commit_all(repo_a, "seed existing project.json fixture")

    res_a = m0001_metadata_v2.run(repo_a, apply=True, commit=False)
    assert res_a["status"] == "applied"
    assert chain.read_metadata_schema(repo_a) == 2
    assert ".aw/config/project.json" in res_a["staged_paths"]

    rb_a = m0001_metadata_v2.rollback(repo_a)
    assert rb_a["status"] == "rolled_back"
    assert proj_a.read_text(encoding="utf-8") == orig_proj_bytes
    assert _git(repo_a, "status", "--porcelain").stdout.strip() == ""

    # Case B: absent project.json unlinked on rollback
    repo_b = _init_git_repo(tmp_path, monkeypatch, name="stamp_rb_absent")
    proj_b = repo_b / ".aw" / "config" / "project.json"
    assert not proj_b.exists()
    (repo_b / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (
        repo_b
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261101-demo-01-pl5002-p.ipd.md"
    ).write_text(
        "# Plan\n\n- Id: pl5002\n- Status: approved\n- Set: demo\n- Order: 1\n- Short-Description: Desc\n",
        encoding="utf-8",
    )
    _commit_all(repo_b, "seed absent project.json fixture")

    res_b = m0001_metadata_v2.run(repo_b, apply=True, commit=False)
    assert res_b["status"] == "applied"
    assert chain.read_metadata_schema(repo_b) == 2
    assert proj_b.is_file()

    m0001_metadata_v2.rollback(repo_b)
    assert not proj_b.exists()
    assert _git(repo_b, "status", "--porcelain").stdout.strip() == ""


def test_step7_commit_with_installed_precommit_hooks_and_second_apply_idempotence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E2E apply(commit=True) with .git/hooks/pre-commit (commit_isolated) + marker consumption + no-op re-apply."""
    repo = _init_git_repo(tmp_path, monkeypatch, name="e2e_hooks_commit")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "executed").mkdir(parents=True)
    (rec / "plans" / "not-executed").mkdir(parents=True)
    (rec / "backlog" / "done").mkdir(parents=True)
    (rec / "config").mkdir(parents=True, exist_ok=True)
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps({"schema_version": 2, "preset": "private-target"}, indent=2) + "\n",
        encoding="utf-8",
    )

    # Legacy-timestamp executed plan, legacy not-executed plan without matching history line,
    # and release-blocking done backlog item
    exec_plan = rec / "plans" / "executed" / "20261101-0900-01-legacy-exec.ipd.md"
    exec_plan.write_text(
        "# IPD: Legacy Executed\n\n"
        "- Id: pl9001\n"
        "- Status: executed\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Short-Description: Executed legacy plan\n\n"
        "## Workflow history\n\n"
        "- 2026-11-01 executed (tester): done\n",
        encoding="utf-8",
    )
    retired_plan = (
        rec / "plans" / "not-executed" / "20261101-0900-02-legacy-retired.ipd.md"
    )
    retired_plan.write_text(
        "# IPD: Legacy Retired\n\n"
        "- Id: pl9002\n"
        "- Status: not-executed\n"
        "- Set: demo\n"
        "- Order: 2\n"
        "- Short-Description: Retired legacy plan without terminal history line\n\n"
        "## Workflow history\n\n"
        "- 2026-11-01 draft (tester): created\n",
        encoding="utf-8",
    )
    done_bk = rec / "backlog" / "done" / "20261101-demo-01-bk9001-blocking.backlog.md"
    done_bk.write_text(
        "- Id: bk9001\n"
        "- Status: done\n"
        "- Set: demo\n"
        "- Blocks-Release: next\n"
        "- Summary: Release-blocking item\n"
        "- Short-Description: Blocking done item\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed executed plan and blocking done backlog")

    # Sidecar for bk9001
    (rec / "history.jsonl").write_text(
        json.dumps(
            {
                "id6": "bk9001",
                "date": "20261101",
                "tree": "backlog",
                "workflow": "backlog",
                "actor": "tester",
                "message": "done",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    _install_precommit_gates_hook(repo)
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()

    applied = m0001_metadata_v2.run(repo, apply=True, commit=True)
    assert applied["status"] == "applied"
    assert applied["commit"]["status"] == git_commit_helper.STATUS_COMMITTED
    head_after = _git(repo, "rev-parse", "HEAD").stdout.strip()
    assert head_after != head_before
    assert chain.read_metadata_schema(repo) == 2

    # Marker consumed; working tree clean
    journal_dir = repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
    assert not (journal_dir / "terminal_commit_marker.json").exists()
    jdata = json.loads((journal_dir / "journal.json").read_text(encoding="utf-8"))
    assert jdata["terminal_commit_marker"] is None
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""

    # Second apply is an immediate idempotent no-op with zero writes or commits
    second = m0001_metadata_v2.run(repo, apply=True, commit=True)
    assert second["status"] == "already_migrated"
    assert second["message"] == "metadata_schema is 2; nothing to do"
    assert second["applied"] is False
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head_after

    # CLI also prints "metadata_schema is 2; nothing to do"
    old_cwd = os.getcwd()
    try:
        os.chdir(repo)
        from io import StringIO
        import contextlib

        buf = StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(["migrate", "metadata", "--apply"])
        assert rc == 0
        assert "metadata_schema is 2; nothing to do" in buf.getvalue()
    finally:
        os.chdir(old_cwd)


def test_roundtrip_step3_rewritten_citations_and_prompt_hr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Step-3 rewrites in fields/body round-trip while protected history stays pre-Step-3 verbatim; body --- in prompts is allowed."""
    repo = _init_git_repo(tmp_path, monkeypatch, name="rt_step3_hr")
    rec = repo / ".aw" / "records"
    (rec / "specs" / "implemented").mkdir(parents=True)
    (rec / "plans" / "executed").mkdir(parents=True)
    (rec / "prompts" / "executed").mkdir(parents=True)

    legacy_spec = "20260802-1904-01-sample-spec.spec.md"
    (rec / "specs" / "implemented" / legacy_spec).write_text(
        "# Spec: Sample\n\n"
        "- Status: implemented\n"
        "- Priority: medium\n"
        "- Summary: Legacy spec without id.\n"
        "- Short-Description: Sample legacy spec\n\n"
        "## Body\n\nSpec body.\n",
        encoding="utf-8",
    )
    (rec / "plans" / "executed" / "20261101-demo-01-pl5555-citer.ipd.md").write_text(
        "# IPD: Citer\n\n"
        "- Id: pl5555\n"
        "- Status: executed\n"
        "- Set: demo\n"
        "- Order: 1\n"
        f"- Concern: Implements `.aw/records/specs/implemented/{legacy_spec}` cleanly.\n"
        f"- Scope-Paths: agent_workflows/cli.py, .aw/records/specs/implemented/{legacy_spec}\n"
        "- Short-Description: Plan citing legacy spec\n\n"
        "## Goal\n\nVerify Step-3 citation rewrite round-trip.\n\n"
        "## Workflow history\n\n"
        f"- 2026-11-01 executed (tester): covered .aw/records/specs/implemented/{legacy_spec}\n",
        encoding="utf-8",
    )
    (
        rec / "prompts" / "executed" / "20261101-demo-01-pr5555-hr-body.prompt.md"
    ).write_text(
        "<!-- aw-prompt: Kind: research | Id: pr5555 | Status: executed | Created: 2026-11-01 | Concerns: hr test | Short-Description: Prompt with thematic break -->\n"
        "# Prompt with thematic break\n\n"
        "Intro paragraph.\n\n"
        "---\n\n"
        "## Section 1\n\n"
        "Body after horizontal rule.\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed legacy spec citation + prompt horizontal rule fixture")

    dry = m0001_metadata_v2.run(repo, apply=False)
    assert dry["round_trip"]["round_trip_passed"] is True, dry["round_trip"]["errors"]
    assert dry["round_trip"]["replayed_count"] == 3
    assert not Path(dry["scratch_dir"]).exists()
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""

    applied = m0001_metadata_v2.run(repo, apply=True, commit=False)
    assert applied["status"] == "applied"

    # History log op keeps pre-Step-3 legacy citation verbatim while scope_paths uses new name.
    log_path = rec / "meta" / "pl5555.jsonl"
    events = _read_jsonl(log_path)
    hist_lines = [
        ev["line"]
        for ev in events
        if ev.get("op") == "legacy" and ev.get("source") == "history"
    ]
    assert any(legacy_spec in line for line in hist_lines)

    new_spec_name = Path(applied["rename_map"][f"specs/implemented/{legacy_spec}"]).name
    replayed_state, _, _, _ = artifact_meta.replay(
        "pl5555",
        "ipd",
        log_path.read_text(encoding="utf-8").splitlines(keepends=True),
        records_root=rec,
    )
    assert any(new_spec_name in sp for sp in replayed_state.fields["scope_paths"])


def test_roundtrip_preserves_inline_short_description_against_conflicting_journal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """verify_round_trip reports zero short_description mismatches when bullet, prompt, and research records have inline descriptions and conflicting journal entries."""
    repo = _init_git_repo(tmp_path, monkeypatch, name="rt_inline_sd")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "pending").mkdir(parents=True)
    (rec / "prompts" / "pending").mkdir(parents=True)
    (rec / "research" / "findings").mkdir(parents=True)

    plan_text = (
        "# IPD: Inline Round-Trip Plan\n\n"
        "- Id: rt1001\n"
        "- Status: approved\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Short-Description: Plan inline short description.\n\n"
        "## Goal\n\nVerify round-trip keeps inline description.\n"
    )
    prompt_text = (
        "<!-- aw-prompt: Kind: research | Id: rt1002 | Status: pending | Set: demo | "
        "Short-Description: Prompt inline short description. -->\n"
        "# Prompt Body\n\nPrompt body text.\n"
    )
    research_text = (
        "---\n"
        "id: rt1003\n"
        "status: complete\n"
        "kind: study\n"
        "short-description: Research inline short description.\n"
        "---\n\n"
        "# Research Body\n\nResearch findings.\n"
    )

    plan_path = rec / "plans" / "pending" / "20261130-demo-01-rt1001-inline.ipd.md"
    prompt_path = (
        rec / "prompts" / "pending" / "20261130-demo-02-rt1002-inline.prompt.md"
    )
    research_path = (
        rec / "research" / "findings" / "20261130-demo-03-rt1003-inline.research.md"
    )
    plan_path.write_text(plan_text, encoding="utf-8")
    prompt_path.write_text(prompt_text, encoding="utf-8")
    research_path.write_text(research_text, encoding="utf-8")
    _commit_all(repo, "seed inline short descriptions across three formats")

    # Pre-seed conflicting entries in descriptions.jsonl with matching source digests.
    import hashlib

    journal = m0001_describe.DescriptionJournal.for_repo(repo)
    for key, text in (
        ("rt1001", plan_text),
        ("rt1002", prompt_text),
        ("rt1003", research_text),
    ):
        journal.append(
            {
                "v": 1,
                "key": key,
                "status": "ok",
                "text": f"Conflicting cached description for {key}.",
                "model": "fake/model",
                "prompt_version": 1,
                "prompt_digest": m0001_describe.load_prompt()[1],
                "source_digest": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "at": "2026-11-30T00:00:00Z",
            }
        )

    # Full dry run must preserve inline values and pass step-6 round-trip with 0 mismatches.
    dry = m0001_metadata_v2.run(
        repo,
        apply=False,
        describer=m0001_describe.Describer(limit=0),
    )
    assert dry["round_trip"]["round_trip_passed"] is True, dry["round_trip"]["errors"]
    assert dry["round_trip"]["replayed_count"] == 3
    assert dry["descriptions_summary"]["inline_kept"] == 3
    assert dry["descriptions_summary"]["reused"] == 0

    # Also verify m0001_verify.verify_round_trip directly after convert_records with conflicting descriptions.
    pre_copy = tmp_path / "pre_records"
    import shutil

    shutil.copytree(rec, pre_copy)
    conflicting = {
        "rt1001": {
            "text": "Conflicting plan desc.",
            "model": "m",
            "prompt_version": "1",
        },
        "rt1002": {
            "text": "Conflicting prompt desc.",
            "model": "m",
            "prompt_version": "1",
        },
        "rt1003": {
            "text": "Conflicting research desc.",
            "model": "m",
            "prompt_version": "1",
        },
    }
    m0001_convert.convert_records(
        repo,
        records_root=rec,
        pre_step3_records_root=pre_copy,
        repo_root=repo,
        descriptions=conflicting,
        record_types=m0001_convert.ALL_RECORD_TYPES,
        include_reviews=True,
    )
    rt = m0001_verify.verify_round_trip(
        repo,
        pre_conversion_records_root=pre_copy,
        converted_records_root=rec,
    )
    assert rt["round_trip_passed"] is True, rt["errors"]
    assert not any("short_description" in err for err in rt["errors"])
    for id6, expected_sd in (
        ("rt1001", "Plan inline short description."),
        ("rt1002", "Prompt inline short description."),
        ("rt1003", "Research inline short description."),
    ):
        cp_fields = _read_jsonl(rec / "meta" / f"{id6}.jsonl")[0]["fields"]
        assert cp_fields["short_description"] == expected_sd
        assert "description_source" not in cp_fields
        assert "description_model" not in cp_fields
        assert "description_prompt_version" not in cp_fields


def test_apply_and_rollback_preserve_executable_file_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """m0001 preserves POSIX 0755 file mode across apply and rollback with clean git status."""
    if os.name != "posix":
        pytest.skip("POSIX file modes required")

    repo = _init_git_repo(tmp_path, monkeypatch, name="mode_preserve_0755")
    rec = repo / ".aw" / "records"
    (rec / "research").mkdir(parents=True)

    res_path = rec / "research" / "20261101-demo-01-rs7550-exec-research.findings.md"
    orig_text = (
        "---\n"
        "id: rs7550\n"
        "status: complete\n"
        "created: 2026-11-01\n"
        "kind: findings\n"
        "set: demo\n"
        "order: 1\n"
        "summary: Executable research note\n"
        "short-description: Executable research record mode test\n"
        "---\n\n"
        "# Executable Research\n\n"
        "Body text.\n"
    )
    res_path.write_text(orig_text, encoding="utf-8")
    os.chmod(res_path, 0o755)
    assert stat.S_IMODE(res_path.stat().st_mode) == 0o755
    _commit_all(repo, "seed executable 0755 research record")

    rel = res_path.relative_to(repo).as_posix()
    assert _git(repo, "ls-files", "--stage", "--", rel).stdout.startswith("100755 ")

    applied = m0001_metadata_v2.run(repo, apply=True, commit=False)
    assert applied["status"] == "applied"
    assert stat.S_IMODE(res_path.stat().st_mode) == 0o755
    assert _git(repo, "ls-files", "--stage", "--", rel).stdout.startswith("100755 ")

    rb = m0001_metadata_v2.rollback(repo)
    assert rb["status"] == "rolled_back"
    assert stat.S_IMODE(res_path.stat().st_mode) == 0o755
    assert res_path.read_text(encoding="utf-8") == orig_text
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""


def test_no_leak_gate_allows_legacy_history_handle_during_apply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Explicit no_leak_gate=True bypasses event-writer leak refusal on legacy history lines."""
    from tools.migrations import m0001_describe

    repo = _init_git_repo(tmp_path, monkeypatch, name="leak_legacy_hist")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "executed").mkdir(parents=True)
    plan = rec / "plans" / "executed" / "20260715-demo-01-lh1001-demo.ipd.md"
    planted_path = "/" + "Users" + "/alice/private-dir"
    plan.write_text(
        "# IPD: Legacy History Handle Test\n\n"
        "- Id: lh1001\n"
        "- Status: executed\n"
        "- Set: demo\n"
        "- Order: 1\n\n"
        "## Goal\nBody.\n\n"
        "## Workflow history\n"
        f"- 2026-07-15: executed by {planted_path} on host.\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed plan with legacy history path leak")

    describer = m0001_describe.Describer(fallback="title")

    with pytest.raises(layout_migration.MigrationError, match="leak sanitizer refusal"):
        m0001_metadata_v2.run(
            repo, apply=True, commit=False, describer=describer, no_leak_gate=False
        )

    applied = m0001_metadata_v2.run(
        repo, apply=True, commit=False, describer=describer, no_leak_gate=True
    )
    assert applied["status"] == "applied"
    assert (rec / "meta" / "lh1001.jsonl").is_file()


def test_mismatched_filename_and_body_id_resolves_offline_description(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When filename id6 and body - Id: differ, offline fallback descriptions still resolve."""
    from tools.migrations import m0001_describe

    repo = _init_git_repo(tmp_path, monkeypatch, name="mismatch_id_desc")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "executed").mkdir(parents=True)
    plan = rec / "plans" / "executed" / "20260813-eval360-01-ipd360-eval-system.ipd.md"
    plan.write_text(
        "# Anonymous Evaluation System\n\n"
        "- Id: rj9tmn\n"
        "- Status: executed\n"
        "- Set: eval360\n"
        "- Order: 1\n\n"
        "## Goal\nBody.\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed plan with mismatched filename and body id6")

    describer = m0001_describe.Describer(fallback="title")
    applied = m0001_metadata_v2.run(
        repo, apply=True, commit=False, describer=describer, no_leak_gate=True
    )
    assert applied["status"] == "applied"
    meta_files = list((rec / "meta").glob("*.jsonl"))
    assert len(meta_files) == 1
    cp_fields = _read_jsonl(meta_files[0])[0]["fields"]
    assert cp_fields["short_description"] == "Anonymous Evaluation System"


def test_legacy_narrative_headers_and_annotated_order_preserve_verbatim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Narrative review/walkthrough/roadmap bullets, spec Roadmap/Depends on, and annotated Order migrate cleanly."""
    from tools.migrations import m0001_describe

    repo = _init_git_repo(tmp_path, monkeypatch, name="legacy_narrative_order")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "executed").mkdir(parents=True)
    (rec / "specs" / "approved").mkdir(parents=True)
    (rec / "roadmaps").mkdir(parents=True)
    (rec / "walkthroughs").mkdir(parents=True)
    (rec / "reviews").mkdir(parents=True)

    (rec / "plans" / "executed" / "20260725-0048-01-companion-plan.ipd.md").write_text(
        "# Companion Plan\n\n"
        "- Status: executed\n"
        "- Set: demo\n"
        "- Order: (assessment companion to Phase 4)\n\n"
        "## Goal\nBody.\n",
        encoding="utf-8",
    )
    (rec / "plans" / "executed" / "20260805-2056-04-slice-plan.ipd.md").write_text(
        "# Slice Plan\n\n"
        "- Status: executed\n"
        "- Set: demo\n"
        "- Order: 4 (hot-path domain slice)\n\n"
        "## Goal\nBody.\n",
        encoding="utf-8",
    )
    (
        rec / "specs" / "approved" / "20261103-sp1001-01-sp1001-pipeline.spec.md"
    ).write_text(
        "# Pipeline Spec\n\n"
        "- Id: sp1001\n"
        "- Status: approved\n"
        "- Audience: engineers\n"
        "- Authoring agent: claude\n"
        "- Companion: sibling-spec\n"
        "- From-Prompt: pr1001\n"
        "- Roadmap: rm1001\n"
        "- Depends on: prior-work\n\n"
        "## Scope\nBody.\n",
        encoding="utf-8",
    )
    (rec / "roadmaps" / "20261103-rm1001-01-rm1001-program.roadmap.md").write_text(
        "# Program Roadmap\n\n"
        "- Id: rm1001\n"
        "- Owner: Maintainer\n"
        "- Authorization: Approved\n\n"
        "## Milestones\nBody.\n",
        encoding="utf-8",
    )
    (rec / "walkthroughs" / "20261106-demo-01-wt1001-walkthrough.md").write_text(
        "# Walkthrough\n\n"
        "- Id: wt1001\n"
        "- Prompt: handoff prompt\n"
        "- Reconciliation record: rec-01\n\n"
        "## Notes\nBody.\n",
        encoding="utf-8",
    )
    (rec / "reviews" / "20261103-sp1001-01-sp1001-pipeline.review.md").write_text(
        "# Review\n\n"
        "- Subject-Id: sp1001\n"
        "- Subject-Type: spec\n"
        "- Verdict: PASS\n"
        "- Base: main\n"
        "- Mode: thorough\n\n"
        "## Findings\nNone.\n",
        encoding="utf-8",
    )
    (
        rec / "reviews" / "20261027-marketing-review-01-target-audiences.review.md"
    ).write_text(
        "# Standalone Marketing Review\n\n"
        "- Date: 2026-10-27\n"
        "- Base: main\n\n"
        "## Verdict\nGood.\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed legacy narrative headers and annotated orders")

    describer = m0001_describe.Describer(fallback="title")
    applied = m0001_metadata_v2.run(
        repo,
        apply=True,
        force=True,
        commit=False,
        describer=describer,
        no_leak_gate=True,
    )
    assert applied["status"] == "applied"
    slice_files = list((rec / "plans" / "executed").glob("*slice-plan.ipd.md"))
    assert len(slice_files) == 1
    assert "(hot-path domain slice)" in slice_files[0].read_text(encoding="utf-8")
    comp_files = list((rec / "plans" / "executed").glob("*companion-plan.ipd.md"))
    assert len(comp_files) == 1
    assert "(assessment companion to Phase 4)" in comp_files[0].read_text(
        encoding="utf-8"
    )


def test_annotated_date_tail_shared_prefix_warning_and_digit_slug_verify(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """m0001 accepts trailing text after parenthetical Date notes, shared legacy prefix warnings, and digit-bearing 6-char slugs."""
    from tools.migrations import m0001_describe

    repo = _init_git_repo(tmp_path, monkeypatch, name="date_tail_prefix_round2")
    rec = repo / ".aw" / "records"
    (rec / "plans" / "executed").mkdir(parents=True)
    (rec / "research").mkdir(parents=True)

    # 1. Trailing text after parenthetical Date annotation
    (rec / "plans" / "executed" / "20260714-2103-01-setup-keys-plan.ipd.md").write_text(
        "# Setup Keys\n\n"
        "- Date: 2026-07-10 (spec); implementation shipped 2026-07-11\n"
        "- Status: executed\n"
        "- Set: setup-keys\n"
        "- Order: 1\n\n"
        "## Goal\nBody.\n",
        encoding="utf-8",
    )
    # 2. Shared YYYYMMDD-HHMM-01 prefix across plan + research (emits ambiguity warning)
    (rec / "plans" / "executed" / "20261112-1800-01-speaking-gov.ipd.md").write_text(
        "# Speaking Governance\n\n"
        "- Status: executed\n"
        "- Set: speaking\n"
        "- Order: 1\n\n"
        "## Goal\nBody.\n",
        encoding="utf-8",
    )
    (rec / "research" / "20261112-1800-01-speaking-notes.md").write_text(
        "---\nstatus: complete\ncreated: 2026-11-12\nkind: findings\n---\n\n"
        "# Speaking Notes\n\nBody.\n",
        encoding="utf-8",
    )
    # 3. 4-digit HHMM + 6-char digit-bearing slug word ('round2') classified as clustered
    (rec / "plans" / "executed" / "20260619-1519-01-round2-sources.ipd.md").write_text(
        "# Round-2 Sources\n\n" "- Status: executed\n\n" "## Goal\nBody.\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed date tail, shared prefix, and round2 slug fixtures")

    describer = m0001_describe.Describer(fallback="title")
    applied = m0001_metadata_v2.run(
        repo,
        apply=True,
        force=True,
        commit=False,
        describer=describer,
        no_leak_gate=True,
    )
    assert applied["status"] == "applied"
    assert applied["citations"]["warning_count"] >= 1
    setup_files = list((rec / "plans" / "executed").glob("*setup-keys-plan.ipd.md"))
    assert len(setup_files) == 1
    assert "implementation shipped 2026-07-11" in setup_files[0].read_text(
        encoding="utf-8"
    )


def test_legacy_prompt_yaml_frontmatter_and_research_custom_yaml_migrate_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Legacy prompts with YAML frontmatter and research files with custom/quoted YAML fields migrate cleanly."""
    from tools.migrations import m0001_describe

    repo = _init_git_repo(tmp_path, monkeypatch, name="prompt_yaml_research_custom")
    rec = repo / ".aw" / "records"
    (rec / "prompts" / "pending").mkdir(parents=True)
    (rec / "research").mkdir(parents=True)

    (rec / "prompts" / "pending" / "20260710-1800-04-gen-prompt.prompt.md").write_text(
        "---\n"
        "title: Generator Prompt 04\n"
        "execution_order: 04\n"
        "---\n\n"
        "# Generator Prompt 04\n\n"
        "Do the thing.\n",
        encoding="utf-8",
    )
    (
        rec / "prompts" / "pending" / "20261115-demo-01-pr1001-slug-test.prompt.md"
    ).write_text(
        "<!-- aw-prompt: Id: pr1001 | Status: pending | Slug: slug-test -->\n\n"
        "# Prompt With Slug\n\nBody.\n",
        encoding="utf-8",
    )
    (rec / "research" / "20261116-vpath1-01-e2p13a-pathway.research.md").write_text(
        "---\n"
        'title: "E-2 pathway"\n'
        "kind: research\n"
        "project: DemoProj\n"
        "setid: vpath1\n"
        "id6: e2p13a\n"
        "status: review-required\n"
        'created: "2026-11-16"\n'
        "legal_review_status: pending\n"
        "remaining_follow_up_documents: 0\n"
        "---\n\n"
        "# E-2 Pathway\n\nBody.\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed prompt YAML and custom research YAML")

    describer = m0001_describe.Describer(fallback="title")
    applied = m0001_metadata_v2.run(
        repo,
        apply=True,
        force=True,
        commit=False,
        describer=describer,
        no_leak_gate=True,
    )
    assert applied["status"] == "applied"
    gen_files = list((rec / "prompts" / "pending").glob("*gen-prompt.prompt.md"))
    assert len(gen_files) == 1
    gen_text = gen_files[0].read_text(encoding="utf-8")
    assert gen_text.startswith("<!-- aw-managed-prompt:")
    assert "execution_order: 04" in gen_text
    assert "## Legacy frontmatter" in gen_text
    res_text = (
        rec / "research" / "20261116-vpath1-01-e2p13a-pathway.research.md"
    ).read_text(encoding="utf-8")
    assert "DemoProj" in res_text


def test_roundtrip_accepts_replaced_self_setid_and_nested_candidate_spec_status(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Step-6 round-trip verification accepts LLM-replaced self-setids and nested specs/candidates draft fallback."""
    from tools.migrations import m0001_describe, m0001_renames

    repo = _init_git_repo(tmp_path, monkeypatch, name="verify_self_setid_nested_spec")
    rec = repo / ".aw" / "records"
    (rec / "backlog" / "open").mkdir(parents=True)
    (rec / "specs" / "candidates" / "deck-arch" / "model.v1-high").mkdir(parents=True)

    (
        rec / "backlog" / "open" / "20261103-fip6mp-01-fip6mp-guided-design.backlog.md"
    ).write_text(
        "# Guided System Design\n\n"
        "- Id: fip6mp\n"
        "- Status: open\n"
        "- Set: fip6mp\n\n"
        "## Problem\nBody.\n",
        encoding="utf-8",
    )
    (
        rec
        / "specs"
        / "candidates"
        / "deck-arch"
        / "model.v1-high"
        / "01-deck-storage.model.v1-high.md"
    ).write_text(
        "# Deck Storage Candidate\n\n- **Status**: COMPLETE.\n\n## Details\nBody.\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed self-setid backlog and nested candidate spec")

    orig_build = m0001_renames.build_rename_map

    def _patched_build(r, j=None, **kw):
        def _fake_chat(messages, _temp):
            user_text = messages[1]["content"]
            return "guideddes" if "guided-design" in user_text else "deckstorage"

        kw.setdefault("setid_chat_fn", _fake_chat)
        kw.setdefault("setid_max_workers", 1)
        return orig_build(r, j, **kw)

    monkeypatch.setattr(m0001_renames, "build_rename_map", _patched_build)

    describer = m0001_describe.Describer(fallback="title")
    applied = m0001_metadata_v2.run(
        repo,
        apply=True,
        force=True,
        commit=False,
        describer=describer,
        no_leak_gate=True,
    )
    assert applied["status"] == "applied"
    bl_files = list((rec / "backlog" / "open").glob("*fip6mp*.backlog.md"))
    assert len(bl_files) == 1
    assert "guideddes" in bl_files[0].name
    cand_files = list(
        (rec / "specs" / "candidates" / "deck-arch" / "model.v1-high").glob("*.spec.md")
    )
    assert len(cand_files) == 1
    assert "status: draft" in cand_files[0].read_text(encoding="utf-8")


def test_roundtrip_replaces_shared_id6_set_across_backlog_plan_review_and_graduated_to(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A backlog+plan+review group sharing the backlog id6 as SetID gets ONE shared mnemonic SetID."""
    from tools.migrations import m0001_describe, m0001_renames

    repo = _init_git_repo(tmp_path, monkeypatch, name="shared_id6_set_group")
    rec = repo / ".aw" / "records"
    (rec / "backlog" / "done").mkdir(parents=True)
    (rec / "plans" / "executed").mkdir(parents=True)
    (rec / "reviews").mkdir(parents=True)

    (
        rec / "backlog" / "done" / "20261128-xshjlg-01-xshjlg-filter-runs.backlog.md"
    ).write_text(
        "# Filter Runs Validation\n\n"
        "- Id: xshjlg\n"
        "- Status: done\n"
        "- Graduated-To: xshjlg\n"
        "- Set: xshjlg\n\n"
        "## Problem\nValidate inputs.\n",
        encoding="utf-8",
    )
    (
        rec
        / "plans"
        / "executed"
        / "20261128-xshjlg-01-5bzyp0-validate-filter-runs.ipd.md"
    ).write_text(
        "# IPD: Validate filter runs\n\n"
        "- Id: 5bzyp0\n"
        "- Status: executed\n"
        "- From-Backlog: xshjlg\n"
        "- Set: xshjlg\n"
        "- Order: 1\n\n"
        "## Goal\nBody.\n",
        encoding="utf-8",
    )
    (
        rec / "reviews" / "20261128-xshjlg-01-5bzyp0-validate-filter-runs.review.md"
    ).write_text(
        "# Review\n\n- Subject-Id: 5bzyp0\n- Subject-Type: ipd\n- Verdict: PASS\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed shared id6 set group")

    llm_calls: list[str] = []
    orig_build = m0001_renames.build_rename_map

    def _patched_build(r, j=None, **kw):
        def _fake_chat(messages, _temp):
            llm_calls.append(messages[1]["content"])
            return "filterrunsval"

        kw.setdefault("setid_chat_fn", _fake_chat)
        kw.setdefault("setid_max_workers", 1)
        return orig_build(r, j, **kw)

    monkeypatch.setattr(m0001_renames, "build_rename_map", _patched_build)

    describer = m0001_describe.Describer(fallback="title")
    applied = m0001_metadata_v2.run(
        repo,
        apply=True,
        force=True,
        commit=False,
        describer=describer,
        no_leak_gate=True,
    )
    assert applied["status"] == "applied"
    # Only ONE LLM call for the entire group.
    assert len(llm_calls) == 1

    bl = list((rec / "backlog" / "done").glob("*xshjlg*.backlog.md"))
    pl = list((rec / "plans" / "executed").glob("*5bzyp0*.ipd.md"))
    rv = list((rec / "reviews").glob("*5bzyp0*.review.md"))
    assert len(bl) == 1 and "filterrunsval" in bl[0].name
    assert len(pl) == 1 and "filterrunsval" in pl[0].name
    assert len(rv) == 1 and "filterrunsval" in rv[0].name

    bl_fields = _read_jsonl(rec / "meta" / "xshjlg.jsonl")[0]["fields"]
    pl_fields = _read_jsonl(rec / "meta" / "5bzyp0.jsonl")[0]["fields"]
    assert bl_fields["set"] == "filterrunsval"
    assert bl_fields["graduated_to"] == ["filterrunsval"]
    assert pl_fields["set"] == "filterrunsval"
    # From-Backlog remains the artifact id6 (not rewritten to the SetID).
    assert pl_fields["from_backlog"] == "xshjlg"


def test_roundtrip_resolves_graduated_to_plan_id6_to_plan_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Legacy backlog Graduated-To naming a plan's id6 resolves to that plan's SetID."""
    repo = _init_git_repo(tmp_path, monkeypatch, name="graduated_to_plan_id")
    rec = repo / ".aw" / "records"
    (rec / "backlog" / "done").mkdir(parents=True)
    (rec / "plans" / "executed").mkdir(parents=True)

    (
        rec
        / "backlog"
        / "done"
        / "20261124-pytestpath-01-mux2cz-fix-pythonpath.backlog.md"
    ).write_text(
        "# Backlog: Fix pythonpath\n\n"
        "- Id: mux2cz\n"
        "- Status: done\n"
        "- Graduated-To: f7wvxe\n"
        "- Set: pytestpath\n\n"
        "## Problem\nFix pytest path.\n",
        encoding="utf-8",
    )
    (
        rec
        / "plans"
        / "executed"
        / "20261124-pytestpath-01-f7wvxe-fix-pythonpath.ipd.md"
    ).write_text(
        "# IPD: Fix pythonpath\n\n"
        "- Id: f7wvxe\n"
        "- Status: executed\n"
        "- From-Backlog: mux2cz\n"
        "- Set: pytestpath\n"
        "- Order: 1\n\n"
        "## Goal\nBody.\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed backlog with plan id6 in Graduated-To")

    describer = m0001_describe.Describer(fallback="title")
    applied = m0001_metadata_v2.run(
        repo,
        apply=True,
        force=True,
        commit=False,
        describer=describer,
        no_leak_gate=True,
    )
    assert applied["status"] == "applied"
    bl_fields = _read_jsonl(rec / "meta" / "mux2cz.jsonl")[0]["fields"]
    assert bl_fields["graduated_to"] == ["pytestpath"]


def test_roundtrip_records_research_kind_from_filename_when_yaml_omits_kind(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Legacy status-less research-prompt without YAML kind records research_kind='research-prompt' from filename."""
    repo = _init_git_repo(tmp_path, monkeypatch, name="research_kind_from_name")
    rec = repo / ".aw" / "records"
    (rec / "research").mkdir(parents=True)
    (
        rec / "research" / "20260713-1254-01-opencode-runtime-research-prompt.md"
    ).write_text(
        "# Deep-research prompt: OpenCode runtime\n\nPrompt body.\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed bare research prompt")

    describer = m0001_describe.Describer(fallback="title")
    applied = m0001_metadata_v2.run(
        repo,
        apply=True,
        force=True,
        commit=False,
        describer=describer,
        no_leak_gate=True,
    )
    assert applied["status"] == "applied"
    logs = list((rec / "meta").glob("*.jsonl"))
    assert len(logs) == 1
    fields = _read_jsonl(logs[0])[0]["fields"]
    assert fields["research_kind"] == "research-prompt"
    assert "status" not in fields
