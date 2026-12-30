"""Behavioral tests for read-only eligible instruction-byte budget calculation.

Covers backlog ``40web-nos22`` (R4, A5) and IPD ``12ced-top60``:
- Exact 32,768-byte boundaries (32,767, 32,768, 32,769, and second file after exhaustion)
- Multibyte UTF-8 characters and LF/CRLF ``aw:block`` byte attribution
- Codex directory discovery (``.git`` directory, ``.git`` worktree file, non-git fallback),
  ``AGENTS.override.md`` precedence, 0-byte fallthrough, ``project_doc_fallback_filenames``,
  and rejection of path-traversal / separator / absolute fallback entries
- Missing and unreadable eligible files (unconditional simulated ``PermissionError`` seam
  plus isolated non-root POSIX ``chmod 0o000`` check)
- All four ``primary_cause`` classifications (``none``, ``aw_excess``, ``project_owned``,
  ``combined``) and all four ``limit_state`` values (``verified``, ``estimated``,
  ``disabled``, ``unknown``)
- Read-only user and repo-local ``config.toml`` resolution, Python 3.9/3.10 stdlib TOML
  fallback parser edge cases, privacy/home-path redaction, and read-only invariants.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Dict

import pytest

from agent_workflows import instruction_budget as ib

REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_git_repo(root: Path, *, worktree_file: bool = False) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    if worktree_file:
        (root / ".git").write_text("gitdir: /nonexistent/worktree\n", encoding="utf-8")
    else:
        (root / ".git").mkdir(exist_ok=True)
    return root


def _make_aw_block_bytes(total_block_bytes: int, *, crlf: bool = False) -> bytes:
    """Build a valid ``<!-- aw:block --> ... <!-- /aw:block -->`` of exact byte length."""
    eol = b"\r\n" if crlf else b"\n"
    opener = b"<!-- aw:block -->" + eol + b"<!-- aw:pointer -->" + eol
    closer = eol + b"<!-- /aw:block -->"
    overhead = len(opener) + len(closer)
    assert total_block_bytes >= overhead
    body_len = total_block_bytes - overhead
    return opener + (b"a" * body_len) + closer


def _make_exact_bytes(size: int, *, fill: bytes = b"x") -> bytes:
    assert size >= 0
    return fill * size


def _snapshot_tree(root: Path) -> Dict[str, str]:
    snap: Dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_file():
            snap[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
        elif p.is_dir():
            snap[rel] = "<dir>"
    return snap


# ---------------------------------------------------------------------------
# 1. Exact boundary conditions against 32,768 bytes
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_codex_exact_32768_byte_boundaries(tmp_path: Path) -> None:
    """Verify 32,767 (clean), 32,768 (exact clean), and 32,769 (1-byte excess)."""
    home = tmp_path / "isolated_home"
    home.mkdir()

    # 32,767 bytes: 1 byte below default limit -> clean
    repo_below = _make_git_repo(tmp_path / "repo_below")
    (repo_below / "AGENTS.md").write_bytes(_make_exact_bytes(32767))
    res_below = ib.evaluate_instruction_budget(repo_below, home_dir=home, env={})
    assert res_below.limit_state == ib.LIMIT_STATE_ESTIMATED
    assert res_below.effective_limit_bytes == 32768
    assert res_below.total_bytes == 32767
    assert res_below.excess_bytes == 0
    assert res_below.remaining_bytes == 1
    assert res_below.first_affected_file is None
    assert res_below.omitted_later_files == ()
    assert res_below.primary_cause == ib.PRIMARY_CAUSE_NONE
    assert res_below.has_truncation_risk is False

    # 32,768 bytes: exact limit -> clean, 0 remaining
    repo_exact = _make_git_repo(tmp_path / "repo_exact")
    (repo_exact / "AGENTS.md").write_bytes(_make_exact_bytes(32768))
    res_exact = ib.evaluate_instruction_budget(repo_exact, home_dir=home, env={})
    assert res_exact.total_bytes == 32768
    assert res_exact.excess_bytes == 0
    assert res_exact.remaining_bytes == 0
    assert res_exact.first_affected_file is None
    assert res_exact.omitted_later_files == ()
    assert res_exact.primary_cause == ib.PRIMARY_CAUSE_NONE
    assert res_exact.has_truncation_risk is False

    # 32,769 bytes: 1 byte above limit -> truncation risk
    repo_above = _make_git_repo(tmp_path / "repo_above")
    (repo_above / "AGENTS.md").write_bytes(_make_exact_bytes(32769))
    res_above = ib.evaluate_instruction_budget(repo_above, home_dir=home, env={})
    assert res_above.total_bytes == 32769
    assert res_above.excess_bytes == 1
    assert res_above.remaining_bytes == 0
    assert res_above.first_affected_file == "AGENTS.md"
    assert res_above.omitted_later_files == ()
    assert res_above.primary_cause == ib.PRIMARY_CAUSE_PROJECT_OWNED
    assert res_above.has_truncation_risk is True


@pytest.mark.core
def test_second_nested_file_after_exact_32768_exhaustion(tmp_path: Path) -> None:
    """A second nested file starting at offset == 32,768 is first_affected and omitted."""
    home = tmp_path / "home"
    home.mkdir()
    repo = _make_git_repo(tmp_path / "repo")
    sub = repo / "packages" / "service"
    sub.mkdir(parents=True)
    (repo / "AGENTS.md").write_bytes(_make_exact_bytes(32768))
    (sub / "AGENTS.md").write_bytes(_make_exact_bytes(140))

    res = ib.evaluate_instruction_budget(repo, cwd=sub, home_dir=home, env={})
    assert [f.path for f in res.eligible_files] == [
        "AGENTS.md",
        "packages/service/AGENTS.md",
    ]
    assert res.eligible_files[0].start_offset == 0
    assert res.eligible_files[0].end_offset == 32768
    assert res.eligible_files[1].start_offset == 32768
    assert res.eligible_files[1].end_offset == 32908
    assert res.total_bytes == 32908
    assert res.excess_bytes == 140
    assert res.remaining_bytes == 0
    assert res.first_affected_file == "packages/service/AGENTS.md"
    assert res.omitted_later_files == ("packages/service/AGENTS.md",)
    assert res.has_truncation_risk is True


@pytest.mark.core
def test_multi_file_partial_truncation_and_multiple_omitted_files(
    tmp_path: Path,
) -> None:
    """When file 1 crosses the limit, file 1 is first_affected and later files are omitted."""
    home = tmp_path / "home"
    home.mkdir()
    repo = _make_git_repo(tmp_path / "repo")
    mid = repo / "a"
    leaf = mid / "b"
    leaf.mkdir(parents=True)
    (repo / "AGENTS.md").write_bytes(_make_exact_bytes(32770))
    (mid / "AGENTS.md").write_bytes(_make_exact_bytes(50))
    (leaf / "AGENTS.md").write_bytes(_make_exact_bytes(80))

    res = ib.evaluate_instruction_budget(repo, cwd=leaf, home_dir=home, env={})
    assert res.first_affected_file == "AGENTS.md"
    assert res.omitted_later_files == ("a/AGENTS.md", "a/b/AGENTS.md")
    assert res.excess_bytes == 132


# ---------------------------------------------------------------------------
# 2. Encoding, CRLF attribution, discovery precedence, worktrees, and security
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_multibyte_utf8_counts_bytes_not_characters(tmp_path: Path) -> None:
    """3-byte CJK and 4-byte emoji characters count by raw UTF-8 byte length."""
    home = tmp_path / "home"
    home.mkdir()
    repo = _make_git_repo(tmp_path / "repo")
    # 8,000 * 3 bytes (24,000) + 2,500 * 4 bytes (10,000) = 34,000 bytes, only 10,500 chars
    text = ("漢" * 8000) + ("🚀" * 2500)
    assert len(text) == 10500
    assert len(text.encode("utf-8")) == 34000
    (repo / "AGENTS.md").write_text(text, encoding="utf-8")

    res = ib.evaluate_instruction_budget(repo, home_dir=home, env={})
    assert res.total_bytes == 34000
    assert res.excess_bytes == 34000 - 32768
    assert res.first_affected_file == "AGENTS.md"
    assert res.has_truncation_risk is True


@pytest.mark.core
def test_lf_and_crlf_aw_block_attribution_and_inline_marker_safety(
    tmp_path: Path,
) -> None:
    """LF and CRLF preserve aw_block_bytes + project_owned_bytes == total_bytes."""
    home = tmp_path / "home"
    home.mkdir()

    prefix = "# AGENTS\n\n"
    aw_block_lf = (
        "<!-- aw:block -->\n"
        "<!-- aw:pointer -->\n"
        "Line one with inline mention `<!-- /aw:block -->` kept inside.\n"
        "Line two.\n"
        "<!-- /aw:block -->"
    )
    suffix = "\n\n## Project rules\nKeep prose mentioning `<!-- /aw:block -->` safe.\n"
    full_lf = (prefix + aw_block_lf + suffix).encode("utf-8")
    full_crlf = full_lf.replace(b"\n", b"\r\n")
    expected_aw_lf = len(aw_block_lf.encode("utf-8"))
    expected_aw_crlf = len(aw_block_lf.replace("\n", "\r\n").encode("utf-8"))
    # 4 internal newlines inside aw_block_lf -> CRLF adds exactly 4 '\r' bytes.
    assert expected_aw_crlf == expected_aw_lf + 4

    repo_lf = _make_git_repo(tmp_path / "repo_lf")
    (repo_lf / "AGENTS.md").write_bytes(full_lf)
    res_lf = ib.evaluate_instruction_budget(repo_lf, home_dir=home, env={})
    assert res_lf.total_bytes == len(full_lf)
    assert res_lf.aw_block_bytes == expected_aw_lf
    assert res_lf.project_owned_bytes == len(full_lf) - expected_aw_lf
    assert res_lf.aw_block_bytes + res_lf.project_owned_bytes == res_lf.total_bytes
    assert res_lf.eligible_files[0].line_ending_style == "lf"
    assert res_lf.eligible_files[0].aw_block_status == "ok"

    repo_crlf = _make_git_repo(tmp_path / "repo_crlf")
    (repo_crlf / "AGENTS.md").write_bytes(full_crlf)
    res_crlf = ib.evaluate_instruction_budget(repo_crlf, home_dir=home, env={})
    assert res_crlf.total_bytes == len(full_crlf)
    assert res_crlf.aw_block_bytes == expected_aw_crlf
    assert res_crlf.project_owned_bytes == len(full_crlf) - expected_aw_crlf
    assert (
        res_crlf.aw_block_bytes + res_crlf.project_owned_bytes == res_crlf.total_bytes
    )
    assert res_crlf.eligible_files[0].line_ending_style == "crlf"
    assert res_crlf.eligible_files[0].aw_block_status == "ok"


@pytest.mark.core
def test_missing_instruction_files_reported_cleanly(tmp_path: Path) -> None:
    """A repo with no instruction files yields zero bytes and clean state."""
    home = tmp_path / "home"
    home.mkdir()
    repo = _make_git_repo(tmp_path / "empty_repo")

    res = ib.evaluate_instruction_budget(repo, home_dir=home, env={})
    assert res.eligible_files == ()
    assert res.unreadable_files == ()
    assert res.total_bytes == 0
    assert res.aw_block_bytes == 0
    assert res.project_owned_bytes == 0
    assert res.excess_bytes == 0
    assert res.remaining_bytes == 32768
    assert res.primary_cause == ib.PRIMARY_CAUSE_NONE
    assert res.has_truncation_risk is False


@pytest.mark.core
def test_unreadable_eligible_file_simulated_permission_error(tmp_path: Path) -> None:
    """Simulated PermissionError records unreadable_files cleanly without crashing."""
    home = tmp_path / "secret_home_user_4411"
    home.mkdir()
    repo = _make_git_repo(home / "repo")
    sub = repo / "sub"
    sub.mkdir()
    root_agents = repo / "AGENTS.md"
    sub_agents = sub / "AGENTS.md"
    root_agents.write_text("root instructions\n", encoding="utf-8", newline="\n")
    sub_agents.write_text("sub instructions\n", encoding="utf-8", newline="\n")

    def fake_reader(path: Path) -> bytes:
        if path.resolve() == root_agents.resolve():
            raise PermissionError(13, "Permission denied", str(path))
        return path.read_bytes()

    res = ib.evaluate_instruction_budget(
        repo, cwd=sub, home_dir=home, env={}, read_bytes_fn=fake_reader
    )
    assert [u.path for u in res.unreadable_files] == ["AGENTS.md"]
    assert "PermissionError" in res.unreadable_files[0].error
    assert [f.path for f in res.eligible_files] == ["sub/AGENTS.md"]
    assert res.total_bytes == len(b"sub instructions\n")
    serialized = json.dumps(res.to_dict())
    assert "secret_home_user_4411" not in serialized


@pytest.mark.core
@pytest.mark.skipif(
    sys.platform == "win32" or (hasattr(os, "geteuid") and os.geteuid() == 0),
    reason="POSIX chmod 0o000 enforcement requires non-root POSIX process",
)
def test_unreadable_eligible_file_posix_chmod_000(tmp_path: Path) -> None:
    """Real POSIX chmod 0o000 file is recorded in unreadable_files without crashing."""
    home = tmp_path / "home"
    home.mkdir()
    repo = _make_git_repo(tmp_path / "repo")
    agents = repo / "AGENTS.md"
    agents.write_text("cannot read me\n", encoding="utf-8")
    agents.chmod(0o000)
    try:
        res = ib.evaluate_instruction_budget(repo, home_dir=home, env={})
        assert [u.path for u in res.unreadable_files] == ["AGENTS.md"]
        assert res.eligible_files == ()
        assert res.total_bytes == 0
    finally:
        agents.chmod(stat.S_IRUSR | stat.S_IWUSR)


@pytest.mark.core
def test_override_precedence_and_zero_byte_fallthrough(tmp_path: Path) -> None:
    """Non-empty AGENTS.override.md supersedes AGENTS.md; 0-byte override falls through."""
    home = tmp_path / "home"
    home.mkdir()

    # Non-empty override wins without double-counting AGENTS.md
    repo1 = _make_git_repo(tmp_path / "repo_override")
    (repo1 / "AGENTS.override.md").write_bytes(_make_exact_bytes(500))
    (repo1 / "AGENTS.md").write_bytes(_make_exact_bytes(40000))
    res1 = ib.evaluate_instruction_budget(repo1, home_dir=home, env={})
    assert [f.path for f in res1.eligible_files] == ["AGENTS.override.md"]
    assert res1.total_bytes == 500
    assert res1.has_truncation_risk is False

    # 0-byte AGENTS.override.md falls through to non-empty AGENTS.md
    repo2 = _make_git_repo(tmp_path / "repo_zero_override")
    (repo2 / "AGENTS.override.md").write_bytes(b"")
    (repo2 / "AGENTS.md").write_bytes(_make_exact_bytes(750))
    res2 = ib.evaluate_instruction_budget(repo2, home_dir=home, env={})
    assert [f.path for f in res2.eligible_files] == ["AGENTS.md"]
    assert res2.total_bytes == 750


@pytest.mark.core
def test_git_worktree_dot_git_file_root_and_no_git_fallback(tmp_path: Path) -> None:
    """Walk stops at a worktree .git file (not parent .git dir) and falls back to [cwd]."""
    home = tmp_path / "home"
    home.mkdir()

    # Outer git repo containing a worktree with a `.git` file
    outer = _make_git_repo(tmp_path / "outer", worktree_file=False)
    (outer / "AGENTS.md").write_bytes(_make_exact_bytes(20000))
    wt = _make_git_repo(outer / ".aw" / "worktrees" / "lane1", worktree_file=True)
    sub = wt / "src" / "pkg"
    sub.mkdir(parents=True)
    (wt / "AGENTS.md").write_bytes(_make_exact_bytes(300))
    (sub / "AGENTS.md").write_bytes(_make_exact_bytes(200))

    res_wt = ib.evaluate_instruction_budget(wt, cwd=sub, home_dir=home, env={})
    assert [f.path for f in res_wt.eligible_files] == [
        "AGENTS.md",
        "src/pkg/AGENTS.md",
    ]
    assert res_wt.total_bytes == 500
    assert res_wt.cwd == "src/pkg"

    # Directory with no .git ancestor anywhere falls back to [cwd] only
    no_git_root = tmp_path / "plain_dir"
    no_git_sub = no_git_root / "child"
    no_git_sub.mkdir(parents=True)
    (no_git_root / "AGENTS.md").write_bytes(_make_exact_bytes(1000))
    (no_git_sub / "AGENTS.md").write_bytes(_make_exact_bytes(250))

    res_plain = ib.evaluate_instruction_budget(
        no_git_root, cwd=no_git_sub, home_dir=home, env={}
    )
    assert [f.path for f in res_plain.eligible_files] == ["child/AGENTS.md"]
    assert res_plain.total_bytes == 250


@pytest.mark.core
def test_fallback_filenames_and_traversal_rejection(tmp_path: Path) -> None:
    """Valid fallbacks load when primary files are absent; traversal/absolute entries rejected."""
    home = tmp_path / "home"
    home.mkdir()
    outside_secret = tmp_path / "outside.md"
    outside_secret.write_bytes(_make_exact_bytes(9999))

    repo = _make_git_repo(tmp_path / "repo")
    (repo / ".codex").mkdir()
    (repo / ".codex" / "config.toml").write_text(
        "project_doc_fallback_filenames = [\n"
        '  "../outside.md",\n'
        '  "/etc/passwd",\n'
        '  "sub/nested.md",\n'
        '  "..\\\\outside.md",\n'
        '  "C:\\\\Windows\\\\win.ini",\n'
        '  "..",\n'
        '  ".",\n'
        '  "TEAM_GUIDE.md",\n'
        "]\n",
        encoding="utf-8",
    )
    (repo / "TEAM_GUIDE.md").write_bytes(_make_exact_bytes(420))
    # Also create sub/nested.md so we prove the separator entry is rejected, not read.
    (repo / "sub").mkdir()
    (repo / "sub" / "nested.md").write_bytes(_make_exact_bytes(888))

    res = ib.evaluate_instruction_budget(repo, home_dir=home, env={})
    assert [f.path for f in res.eligible_files] == ["TEAM_GUIDE.md"]
    assert res.total_bytes == 420
    assert "Rejected" in res.limit_source_note

    # Adding non-empty AGENTS.md takes precedence over TEAM_GUIDE.md without combining
    (repo / "AGENTS.md").write_bytes(_make_exact_bytes(150))
    res_primary = ib.evaluate_instruction_budget(repo, home_dir=home, env={})
    assert [f.path for f in res_primary.eligible_files] == ["AGENTS.md"]
    assert res_primary.total_bytes == 150


@pytest.mark.core
def test_primary_cause_all_four_outcomes(tmp_path: Path) -> None:
    """Verify none, aw_excess (both branches), project_owned, and combined causes."""
    home = tmp_path / "home"
    home.mkdir()

    # 1. aw_excess via aw_overage >= excess_bytes
    repo_aw = _make_git_repo(tmp_path / "repo_aw")
    aw_35k = _make_aw_block_bytes(35000)
    (repo_aw / "AGENTS.md").write_bytes(aw_35k + b"\n" + _make_exact_bytes(1000))
    res_aw = ib.evaluate_instruction_budget(repo_aw, home_dir=home, env={})
    assert res_aw.excess_bytes == 36001 - 32768
    assert res_aw.primary_cause == ib.PRIMARY_CAUSE_AW_EXCESS

    # 2. aw_excess via aw_block_bytes > 0 and project_owned_bytes == 0 (low custom cap)
    repo_aw_only = _make_git_repo(tmp_path / "repo_aw_only")
    (repo_aw_only / ".codex").mkdir()
    (repo_aw_only / ".codex" / "config.toml").write_text(
        "project_doc_max_bytes = 4000\n", encoding="utf-8"
    )
    (repo_aw_only / "AGENTS.md").write_bytes(_make_aw_block_bytes(5000))
    res_aw_only = ib.evaluate_instruction_budget(repo_aw_only, home_dir=home, env={})
    assert res_aw_only.aw_block_bytes == 5000
    assert res_aw_only.project_owned_bytes == 0
    assert res_aw_only.primary_cause == ib.PRIMARY_CAUSE_AW_EXCESS

    # 3. project_owned (aw_block_bytes <= 8192 -> aw_overage == 0)
    repo_proj = _make_git_repo(tmp_path / "repo_proj")
    (repo_proj / "AGENTS.md").write_bytes(
        _make_aw_block_bytes(6000) + b"\n" + _make_exact_bytes(30000)
    )
    res_proj = ib.evaluate_instruction_budget(repo_proj, home_dir=home, env={})
    assert res_proj.aw_block_bytes == 6000
    assert res_proj.excess_bytes == 36001 - 32768
    assert res_proj.primary_cause == ib.PRIMARY_CAUSE_PROJECT_OWNED

    # 4. combined (0 < aw_overage < excess_bytes and project_owned_bytes > 0)
    repo_comb = _make_git_repo(tmp_path / "repo_comb")
    (repo_comb / "AGENTS.md").write_bytes(
        _make_aw_block_bytes(12000) + b"\n" + _make_exact_bytes(28000)
    )
    res_comb = ib.evaluate_instruction_budget(repo_comb, home_dir=home, env={})
    # aw_overage = 12000 - 8192 = 3808; excess = 40001 - 32768 = 7233 -> combined
    assert res_comb.aw_block_bytes == 12000
    assert res_comb.project_owned_bytes == 28001
    assert res_comb.excess_bytes == 7233
    assert res_comb.primary_cause == ib.PRIMARY_CAUSE_COMBINED

    # 5. none (within limit)
    repo_ok = _make_git_repo(tmp_path / "repo_ok")
    (repo_ok / "AGENTS.md").write_bytes(_make_aw_block_bytes(4000))
    res_ok = ib.evaluate_instruction_budget(repo_ok, home_dir=home, env={})
    assert res_ok.primary_cause == ib.PRIMARY_CAUSE_NONE


# ---------------------------------------------------------------------------
# 3. Config resolution, fallback TOML parser, unknown hosts, privacy, read-only
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_codex_config_precedence_raised_disabled_and_malformed(tmp_path: Path) -> None:
    """User $CODEX_HOME, repo-local override, disabled (0), and malformed fallback states."""
    home = tmp_path / "home"
    codex_home = tmp_path / "custom_codex_home"
    home.mkdir()
    codex_home.mkdir()

    repo = _make_git_repo(tmp_path / "repo")
    sub = repo / "app"
    sub.mkdir()
    (repo / "AGENTS.md").write_bytes(_make_exact_bytes(40000))

    # Raised limit in $CODEX_HOME/config.toml -> verified, clean
    (codex_home / "config.toml").write_text(
        "project_doc_max_bytes = 65_536\n", encoding="utf-8"
    )
    res_raised = ib.evaluate_instruction_budget(
        repo, cwd=sub, home_dir=home, env={"CODEX_HOME": str(codex_home)}
    )
    assert res_raised.limit_state == ib.LIMIT_STATE_VERIFIED
    assert res_raised.effective_limit_bytes == 65536
    assert res_raised.excess_bytes == 0
    assert res_raised.remaining_bytes == 25536
    assert res_raised.primary_cause == ib.PRIMARY_CAUSE_NONE
    assert "$CODEX_HOME/config.toml" in res_raised.limit_source_note

    # Repo-local .codex/config.toml overrides user $CODEX_HOME config
    (repo / ".codex").mkdir()
    (repo / ".codex" / "config.toml").write_text(
        "project_doc_max_bytes = 35000\n", encoding="utf-8"
    )
    res_repo_override = ib.evaluate_instruction_budget(
        repo, cwd=sub, home_dir=home, env={"CODEX_HOME": str(codex_home)}
    )
    assert res_repo_override.limit_state == ib.LIMIT_STATE_VERIFIED
    assert res_repo_override.effective_limit_bytes == 35000
    assert res_repo_override.excess_bytes == 5000
    assert ".codex/config.toml" in res_repo_override.limit_source_note

    # Nearer sub/.codex/config.toml overrides root .codex/config.toml to disabled (0)
    (sub / ".codex").mkdir()
    (sub / ".codex" / "config.toml").write_text(
        "project_doc_max_bytes = 0\n", encoding="utf-8"
    )
    res_disabled = ib.evaluate_instruction_budget(
        repo, cwd=sub, home_dir=home, env={"CODEX_HOME": str(codex_home)}
    )
    assert res_disabled.limit_state == ib.LIMIT_STATE_DISABLED
    assert res_disabled.effective_limit_bytes == 0
    assert res_disabled.total_bytes == 40000
    assert res_disabled.excess_bytes == 0
    assert res_disabled.remaining_bytes is None
    assert res_disabled.first_affected_file is None
    assert res_disabled.omitted_later_files == ()
    assert res_disabled.primary_cause == ib.PRIMARY_CAUSE_NONE
    assert res_disabled.has_truncation_risk is False

    # Malformed config falls back to estimated 32,768 with non-empty limit_source_note
    (sub / ".codex" / "config.toml").write_text(
        "project_doc_max_bytes = [not valid\n", encoding="utf-8"
    )
    res_malformed = ib.evaluate_instruction_budget(
        repo, cwd=sub, home_dir=home, env={"CODEX_HOME": str(codex_home)}
    )
    assert res_malformed.limit_state == ib.LIMIT_STATE_ESTIMATED
    assert res_malformed.effective_limit_bytes == 32768
    assert res_malformed.limit_source_note != ""
    assert "Malformed TOML" in res_malformed.limit_source_note

    # Unreadable config falls back cleanly to estimated 32,768
    sub_cfg = sub / ".codex" / "config.toml"

    def unreadable_cfg_reader(path: Path) -> bytes:
        if path.resolve() == sub_cfg.resolve():
            raise PermissionError(13, "Permission denied", str(path))
        return path.read_bytes()

    res_unreadable_cfg = ib.evaluate_instruction_budget(
        repo,
        cwd=sub,
        home_dir=home,
        env={"CODEX_HOME": str(codex_home)},
        read_bytes_fn=unreadable_cfg_reader,
    )
    assert res_unreadable_cfg.limit_state == ib.LIMIT_STATE_ESTIMATED
    assert res_unreadable_cfg.effective_limit_bytes == 32768
    assert "Could not read" in res_unreadable_cfg.limit_source_note


@pytest.mark.core
def test_python_39_310_fallback_toml_parser_directly(tmp_path: Path) -> None:
    """Direct tests of parse_codex_config_toml_fallback across valid and malformed TOML."""
    valid_toml = (
        "# Leading comment\n"
        'model = "o3" # unrelated key\n'
        'other_list = [\n  "ignore_me",\n]\n'
        "project_doc_max_bytes = 65_536 # underscore int with comment\n"
        "project_doc_fallback_filenames = [\n"
        '  "TEAM#1.md", # hash inside string preserved\n'
        "  'GUIDE.md',\n"
        "] # trailing comment\n"
        "\n"
        "[profiles.dev]\n"
        "project_doc_max_bytes = 999999\n"
        'project_doc_fallback_filenames = ["SHOULD_NOT_LOAD.md"]\n'
    )
    parsed = ib.parse_codex_config_toml_fallback(valid_toml)
    assert parsed == {
        "project_doc_max_bytes": 65536,
        "project_doc_fallback_filenames": ["TEAM#1.md", "GUIDE.md"],
    }

    # Keys only inside a [table] header must be ignored
    table_only = (
        "[section]\n"
        "project_doc_max_bytes = 1024\n"
        'project_doc_fallback_filenames = ["IN_SECTION.md"]\n'
    )
    assert ib.parse_codex_config_toml_fallback(table_only) == {}

    # Single-line empty and non-empty arrays, zero and negative ints
    assert ib.parse_codex_config_toml_fallback(
        "project_doc_max_bytes = 0\nproject_doc_fallback_filenames = []\n"
    ) == {"project_doc_max_bytes": 0, "project_doc_fallback_filenames": []}
    assert ib.parse_codex_config_toml_fallback("project_doc_max_bytes = -1\n") == {
        "project_doc_max_bytes": -1
    }

    # Malformed syntax must raise ValueError
    malformed_samples = [
        "project_doc_max_bytes = 65__536\n",
        "project_doc_max_bytes = 65536_\n",
        "project_doc_max_bytes = _65536\n",
        "project_doc_max_bytes = true\n",
        "project_doc_max_bytes = 32.5\n",
        "project_doc_max_bytes =\n",
        'project_doc_fallback_filenames = ["unclosed.md"\n',
        'project_doc_fallback_filenames = ["a.md" "b.md"]\n',
        "project_doc_fallback_filenames = [123]\n",
        "project_doc_max_bytes = 10\nproject_doc_max_bytes = 20\n",
        "not_a_valid_assignment\n",
        "[unclosed_header\n",
    ]
    for sample in malformed_samples:
        with pytest.raises(ValueError):
            ib.parse_codex_config_toml_fallback(sample)

    # End-to-end evaluation using the fallback parser explicitly
    home = tmp_path / "home"
    (home / ".codex").mkdir(parents=True)
    (home / ".codex" / "config.toml").write_text(valid_toml, encoding="utf-8")
    repo = _make_git_repo(tmp_path / "repo")
    (repo / "GUIDE.md").write_bytes(_make_exact_bytes(500))

    res_fb = ib.evaluate_instruction_budget(
        repo, home_dir=home, env={}, use_fallback_parser=True
    )
    res_std = ib.evaluate_instruction_budget(
        repo, home_dir=home, env={}, use_fallback_parser=False
    )
    assert res_fb == res_std
    assert res_fb.limit_state == ib.LIMIT_STATE_VERIFIED
    assert res_fb.effective_limit_bytes == 65536
    assert [f.path for f in res_fb.eligible_files] == ["GUIDE.md"]


@pytest.mark.core
def test_unknown_cap_host_reports_bytes_without_inventing_threshold(
    tmp_path: Path,
) -> None:
    """Unknown-cap hosts classify as unknown with None cap and measurable bytes."""
    home = tmp_path / "home"
    home.mkdir()
    repo = _make_git_repo(tmp_path / "repo")
    aw_part = _make_aw_block_bytes(4000)
    proj_part = b"\n" + _make_exact_bytes(35000)
    (repo / "AGENTS.md").write_bytes(aw_part + proj_part)

    for host in ("opencode", "claude", "gemini", "agy", "kiro", "custom-host"):
        res = ib.evaluate_instruction_budget(repo, host=host, home_dir=home, env={})
        assert res.host == host
        assert res.limit_state == ib.LIMIT_STATE_UNKNOWN
        assert res.effective_limit_bytes is None
        assert res.remaining_bytes is None
        assert res.excess_bytes == 0
        assert res.first_affected_file is None
        assert res.omitted_later_files == ()
        assert res.primary_cause == ib.PRIMARY_CAUSE_NONE
        assert res.has_truncation_risk is False
        assert res.total_bytes == 39001
        assert res.aw_block_bytes == 4000
        assert res.project_owned_bytes == 35001
        assert "no verified documented instruction byte cap" in res.limit_source_note


@pytest.mark.core
def test_privacy_redaction_and_read_only_invariants(tmp_path: Path) -> None:
    """Result never exposes private prose, config secrets, or raw home_dir, and writes nothing."""
    home_marker = "private_home_marker_8831"
    prose_sentinel = "CONFIDENTIAL_INSTRUCTION_PROSE_9942"
    config_sentinel = "SECRET_CONFIG_TOKEN_7715"

    home = tmp_path / home_marker
    (home / ".codex").mkdir(parents=True)
    # Valid config with unrelated secret token + malformed repo config with secret token
    (home / ".codex" / "config.toml").write_text(
        f'api_hint = "{config_sentinel}"\nproject_doc_max_bytes = 32768\n',
        encoding="utf-8",
    )
    repo = _make_git_repo(home / "workspace_repo")
    (repo / ".codex").mkdir()
    (repo / ".codex" / "config.toml").write_text(
        f'broken = "{config_sentinel}\n', encoding="utf-8"
    )
    (repo / "AGENTS.md").write_text(
        f"# Local Rules\n\n{prose_sentinel}\n" + ("z" * 34000),
        encoding="utf-8",
    )

    before_snap = _snapshot_tree(home)
    res = ib.evaluate_instruction_budget(repo, home_dir=home, env={})
    after_snap = _snapshot_tree(home)

    assert before_snap == after_snap
    serialized = json.dumps(res.to_dict(), sort_keys=True)
    assert prose_sentinel not in serialized
    assert config_sentinel not in serialized
    assert home_marker not in serialized
    assert str(home) not in serialized
    assert "$HOME" in res.repo_root
    assert res.cwd == "."


def test_current_checkout_read_only_and_git_status_unchanged(tmp_path: Path) -> None:
    """Evaluating this repository leaves git status byte-identical and leaks no home path."""
    iso_home = tmp_path / "isolated_home_sentinel_6610"
    iso_home.mkdir()

    status_before = subprocess.run(
        ["git", "--no-optional-locks", "status", "--porcelain"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    res = ib.evaluate_instruction_budget(REPO_ROOT, home_dir=iso_home, env={})
    status_after = subprocess.run(
        ["git", "--no-optional-locks", "status", "--porcelain"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    assert status_before == status_after
    assert res.codex_spec_version == ib.CODEX_SPEC_VERSION
    assert res.limit_state == ib.LIMIT_STATE_ESTIMATED
    assert res.effective_limit_bytes == ib.CODEX_DEFAULT_MAX_BYTES
    assert res.aw_block_bytes + res.project_owned_bytes == res.total_bytes
    serialized = json.dumps(res.to_dict())
    assert "isolated_home_sentinel_6610" not in serialized
    assert "Repository development contract" not in serialized
