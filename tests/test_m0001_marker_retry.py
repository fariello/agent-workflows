"""Behavioral tests for m0001 terminal commit marker refresh on non-record hook retry.

IPD 96tex-xic75 (E-01..E-03 / V-01..V-03). Spec 45xew-rij49 Section 5.2 steps 4a and 7.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

from agent_workflows import commit_lock, git_commit_helper
from tools.migrations import m0001_metadata_v2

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
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "commit.gpgsign", "false")
    (repo / ".aw" / "records").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / ".gitignore").write_text(_DEFAULT_GITIGNORE, encoding="utf-8")
    return repo


def _commit_all(repo: Path, msg: str) -> str:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg)
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _stage_m0001_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, name: str
) -> Tuple[Path, Path, Dict[str, Any]]:
    """Create a legacy repo with executed + not-executed plans and a tracked Python file, then run m0001 apply without commit."""
    repo = _init_git_repo(tmp_path, monkeypatch, name=name)
    rec = repo / ".aw" / "records"
    (rec / "plans" / "executed").mkdir(parents=True)
    (rec / "plans" / "not-executed").mkdir(parents=True)
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"schema_version": 2, "preset": "private-target"}, indent=2) + "\n",
        encoding="utf-8",
    )

    legacy_exec_name = "20261101-0900-01-legacy-exec.ipd.md"
    (rec / "plans" / "executed" / legacy_exec_name).write_text(
        "# IPD: Legacy Executed\n\n"
        "- Id: pl9101\n"
        "- Status: executed\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Short-Description: Executed legacy plan\n\n"
        "## Workflow history\n\n"
        "- 2026-11-01 executed (tester): done\n",
        encoding="utf-8",
    )
    (
        rec / "plans" / "not-executed" / "20261101-0900-02-legacy-retired.ipd.md"
    ).write_text(
        "# IPD: Legacy Retired\n\n"
        "- Id: pl9102\n"
        "- Status: not-executed\n"
        "- Set: demo\n"
        "- Order: 2\n"
        "- Short-Description: Retired legacy plan without terminal history line\n\n"
        "## Workflow history\n\n"
        "- 2026-11-01 draft (tester): created\n",
        encoding="utf-8",
    )
    (repo / "tests").mkdir(parents=True, exist_ok=True)
    (repo / "tests" / "sample_citations.py").write_text(
        f'PLAN_REF = ".aw/records/plans/executed/{legacy_exec_name}"\n',
        encoding="utf-8",
    )
    _commit_all(repo, "seed legacy m0001 retry fixture")

    report = m0001_metadata_v2.run(repo, apply=True, commit=False)
    assert report["status"] == "applied"
    assert "tests/sample_citations.py" in report["staged_paths"]
    journal_dir = Path(report["journal_dir"])
    assert (journal_dir / "terminal_commit_marker.json").is_file()
    return repo, journal_dir, report


def _install_python_precommit_hook(repo: Path, script_body: str) -> Path:
    """Install a `.git/hooks/pre-commit` hook that executes ``script_body`` via ``sys.executable``."""
    hook_py = repo / ".git" / "hooks" / "_test_precommit_driver.py"
    hook_py.parent.mkdir(parents=True, exist_ok=True)
    hook_py.write_text(script_body, encoding="utf-8")

    pkg_root = Path(__file__).resolve().parent.parent
    hook = repo / ".git" / "hooks" / "pre-commit"
    hook.write_text(
        "#!/usr/bin/env sh\n"
        "set -eu\n"
        f'export PYTHONPATH="{pkg_root}${{PYTHONPATH:+:$PYTHONPATH}}"\n'
        f'exec "{sys.executable}" "{hook_py}"\n',
        encoding="utf-8",
    )
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return hook


# --------------------------------------------------------------------------------------
# Step-7 m0001 marker refresh and fail-closed tests
# --------------------------------------------------------------------------------------


def test_non_record_hook_rewrite_refreshes_marker_and_succeeds_on_attempt_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A mutating hook touching only a non-record Python file succeeds on Attempt 2 with gates active."""
    repo, journal_dir, _report = _stage_m0001_repo(
        tmp_path, monkeypatch, name="non_record_retry"
    )
    attempt_log = tmp_path / "attempts_non_record.txt"
    formatted_bytes = 'PLAN_REF = (\n    ".aw/records/plans/executed/20261101-demo-01-pl9101-legacy-exec.ipd.md"\n)\n'

    _install_python_precommit_hook(
        repo,
        "from pathlib import Path\n"
        "import subprocess, sys\n"
        f"attempt_file = Path({str(attempt_log)!r})\n"
        "attempt = len(attempt_file.read_text(encoding='utf-8').splitlines()) + 1 if attempt_file.exists() else 1\n"
        "with attempt_file.open('a', encoding='utf-8') as fh:\n"
        "    fh.write(f'{attempt}\\n')\n"
        "for gate in ('ipd-executed-gate', 'ipd-status-untooled-gate'):\n"
        "    rc = subprocess.run([sys.executable, '-m', 'agent_workflows', gate]).returncode\n"
        "    if rc != 0:\n"
        "        raise SystemExit(rc)\n"
        "if attempt == 1:\n"
        f"    Path('tests/sample_citations.py').write_text({formatted_bytes!r}, encoding='utf-8')\n"
        "    sys.stderr.write('simulated ruff-format rewrite on attempt 1\\n')\n"
        "    raise SystemExit(1)\n",
    )

    outcome = m0001_metadata_v2.commit_staged(repo)
    assert outcome.status == git_commit_helper.STATUS_COMMITTED, outcome.message
    assert outcome.commit is not None
    assert "tests/sample_citations.py" in outcome.hook_fixed

    committed_blob = _git(repo, "show", "HEAD:tests/sample_citations.py").stdout
    assert committed_blob == formatted_bytes
    assert (repo / "tests" / "sample_citations.py").read_text(
        encoding="utf-8"
    ) == formatted_bytes
    assert not (journal_dir / "terminal_commit_marker.json").exists()
    journal_data = json.loads(
        (journal_dir / "journal.json").read_text(encoding="utf-8")
    )
    assert journal_data["terminal_commit_marker"] is None
    assert attempt_log.read_text(encoding="utf-8").splitlines() == ["1", "2"]


def test_record_path_hook_rewrite_fails_closed_on_attempt_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A mutating hook rewriting a file under .aw/records/ fails closed on Attempt 2 with tree_id mismatch."""
    repo, journal_dir, report = _stage_m0001_repo(
        tmp_path, monkeypatch, name="record_path_retry"
    )
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()
    marker_file = journal_dir / "terminal_commit_marker.json"
    orig_tree_id = json.loads(marker_file.read_text(encoding="utf-8"))["tree_id"]
    target_record = (
        ".aw/records/"
        + report["rename_map"]["plans/executed/20261101-0900-01-legacy-exec.ipd.md"]
    )
    attempt_log = tmp_path / "attempts_record_path.txt"

    _install_python_precommit_hook(
        repo,
        "from pathlib import Path\n"
        "import subprocess, sys\n"
        f"attempt_file = Path({str(attempt_log)!r})\n"
        "attempt = len(attempt_file.read_text(encoding='utf-8').splitlines()) + 1 if attempt_file.exists() else 1\n"
        "with attempt_file.open('a', encoding='utf-8') as fh:\n"
        "    fh.write(f'{attempt}\\n')\n"
        "for gate in ('ipd-executed-gate', 'ipd-status-untooled-gate'):\n"
        "    rc = subprocess.run([sys.executable, '-m', 'agent_workflows', gate]).returncode\n"
        "    if rc != 0:\n"
        "        raise SystemExit(rc)\n"
        "if attempt == 1:\n"
        f"    target = Path({target_record!r})\n"
        "    target.write_text(target.read_text(encoding='utf-8') + '\\n# hook mutation\\n', encoding='utf-8')\n"
        "    sys.stderr.write('simulated record rewrite on attempt 1\\n')\n"
        "    raise SystemExit(1)\n",
    )

    outcome = m0001_metadata_v2.commit_staged(repo)
    assert outcome.status == git_commit_helper.STATUS_ERROR
    assert "mismatch" in outcome.message.lower()
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head_before
    assert (
        json.loads(marker_file.read_text(encoding="utf-8"))["tree_id"] == orig_tree_id
    )
    assert attempt_log.read_text(encoding="utf-8").splitlines() == ["1", "2"]


def test_missing_marker_fails_closed_on_attempt_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Deleting terminal_commit_marker.json and clearing journal marker fails closed and never mints a marker."""
    repo, journal_dir, _report = _stage_m0001_repo(
        tmp_path, monkeypatch, name="missing_marker_retry"
    )
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()

    marker_file = journal_dir / "terminal_commit_marker.json"
    marker_file.unlink()
    journal_file = journal_dir / "journal.json"
    jdata = json.loads(journal_file.read_text(encoding="utf-8"))
    jdata["terminal_commit_marker"] = None
    journal_file.write_text(
        json.dumps(jdata, indent=2, sort_keys=True), encoding="utf-8"
    )

    attempt_log = tmp_path / "attempts_missing_marker.txt"
    _install_python_precommit_hook(
        repo,
        "from pathlib import Path\n"
        "import subprocess, sys\n"
        f"attempt_file = Path({str(attempt_log)!r})\n"
        "attempt = len(attempt_file.read_text(encoding='utf-8').splitlines()) + 1 if attempt_file.exists() else 1\n"
        "with attempt_file.open('a', encoding='utf-8') as fh:\n"
        "    fh.write(f'{attempt}\\n')\n"
        "if attempt == 1:\n"
        "    p = Path('tests/sample_citations.py')\n"
        "    p.write_text(p.read_text(encoding='utf-8') + '# formatted\\n', encoding='utf-8')\n"
        "    raise SystemExit(1)\n"
        "for gate in ('ipd-executed-gate', 'ipd-status-untooled-gate'):\n"
        "    rc = subprocess.run([sys.executable, '-m', 'agent_workflows', gate]).returncode\n"
        "    if rc != 0:\n"
        "        raise SystemExit(rc)\n",
    )

    outcome = m0001_metadata_v2.commit_staged(repo)
    assert outcome.status == git_commit_helper.STATUS_ERROR
    assert not marker_file.exists()
    assert (
        json.loads(journal_file.read_text(encoding="utf-8"))["terminal_commit_marker"]
        is None
    )
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head_before


def test_post_step_4a_tampered_record_fails_closed_on_attempt_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Tampering with a staged record after step 4a (pre_tree != expected_tree) fails closed without refreshing marker."""
    repo, journal_dir, report = _stage_m0001_repo(
        tmp_path, monkeypatch, name="tampered_after_4a"
    )
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()
    marker_file = journal_dir / "terminal_commit_marker.json"
    orig_tree_id = json.loads(marker_file.read_text(encoding="utf-8"))["tree_id"]

    tampered_rel = (
        ".aw/records/"
        + report["rename_map"]["plans/executed/20261101-0900-01-legacy-exec.ipd.md"]
    )
    tampered_path = repo / tampered_rel
    tampered_path.write_text(
        tampered_path.read_text(encoding="utf-8") + "\nTampered after step 4a.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "--", tampered_rel)

    attempt_log = tmp_path / "attempts_tampered.txt"
    _install_python_precommit_hook(
        repo,
        "from pathlib import Path\n"
        "import subprocess, sys\n"
        f"attempt_file = Path({str(attempt_log)!r})\n"
        "attempt = len(attempt_file.read_text(encoding='utf-8').splitlines()) + 1 if attempt_file.exists() else 1\n"
        "with attempt_file.open('a', encoding='utf-8') as fh:\n"
        "    fh.write(f'{attempt}\\n')\n"
        "if attempt == 1:\n"
        "    p = Path('tests/sample_citations.py')\n"
        "    p.write_text(p.read_text(encoding='utf-8') + '# formatted\\n', encoding='utf-8')\n"
        "    raise SystemExit(1)\n"
        "for gate in ('ipd-executed-gate', 'ipd-status-untooled-gate'):\n"
        "    rc = subprocess.run([sys.executable, '-m', 'agent_workflows', gate]).returncode\n"
        "    if rc != 0:\n"
        "        raise SystemExit(rc)\n",
    )

    outcome = m0001_metadata_v2.commit_staged(repo)
    assert outcome.status == git_commit_helper.STATUS_ERROR
    assert "mismatch" in outcome.message.lower()
    assert (
        json.loads(marker_file.read_text(encoding="utf-8"))["tree_id"] == orig_tree_id
    )
    journal_data = json.loads(
        (journal_dir / "journal.json").read_text(encoding="utf-8")
    )
    assert journal_data["terminal_commit_marker"]["tree_id"] == orig_tree_id
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head_before


def test_failed_attempt_2_restores_prior_marker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When Attempt 2 fails after marker refresh, commit_staged restores the prior marker atomically."""
    repo, journal_dir, _report = _stage_m0001_repo(
        tmp_path, monkeypatch, name="restore_prior_marker"
    )
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()
    marker_file = journal_dir / "terminal_commit_marker.json"
    orig_marker_bytes = marker_file.read_bytes()
    orig_tree_id = json.loads(orig_marker_bytes.decode("utf-8"))["tree_id"]
    observed_file = tmp_path / "observed_attempt2_tree.txt"
    attempt_log = tmp_path / "attempts_restore.txt"

    _install_python_precommit_hook(
        repo,
        "from pathlib import Path\n"
        "import json, subprocess, sys\n"
        f"attempt_file = Path({str(attempt_log)!r})\n"
        "attempt = len(attempt_file.read_text(encoding='utf-8').splitlines()) + 1 if attempt_file.exists() else 1\n"
        "with attempt_file.open('a', encoding='utf-8') as fh:\n"
        "    fh.write(f'{attempt}\\n')\n"
        "if attempt == 1:\n"
        "    p = Path('tests/sample_citations.py')\n"
        "    p.write_text(p.read_text(encoding='utf-8') + '# formatted\\n', encoding='utf-8')\n"
        "    raise SystemExit(1)\n"
        f"marker = json.loads(Path({str(marker_file)!r}).read_text(encoding='utf-8'))\n"
        "wt_tree = subprocess.run(['git', 'write-tree'], capture_output=True, text=True, check=True).stdout.strip()\n"
        f"Path({str(observed_file)!r}).write_text(json.dumps({{'marker_tree': marker['tree_id'], 'wt_tree': wt_tree}}), encoding='utf-8')\n"
        "sys.stderr.write('simulated secondary hook refusal on attempt 2\\n')\n"
        "raise SystemExit(1)\n",
    )

    outcome = m0001_metadata_v2.commit_staged(repo)
    assert outcome.status == git_commit_helper.STATUS_ERROR
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head_before

    observed = json.loads(observed_file.read_text(encoding="utf-8"))
    assert observed["marker_tree"] == observed["wt_tree"]
    assert observed["marker_tree"] != orig_tree_id

    assert marker_file.read_bytes() == orig_marker_bytes
    journal_data = json.loads(
        (journal_dir / "journal.json").read_text(encoding="utf-8")
    )
    assert journal_data["terminal_commit_marker"]["tree_id"] == orig_tree_id


# --------------------------------------------------------------------------------------
# Boundary helper and direct commit_isolated / offer_commit contract tests
# --------------------------------------------------------------------------------------


def test_is_path_outside_records_boundary_cases(tmp_path: Path) -> None:
    """Verify path-containment, symlink, traversal, and companion records_root edge cases."""
    repo = tmp_path / "repo"
    rec = repo / ".aw" / "records"
    wt = tmp_path / "wt"
    (rec / "plans").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)
    (repo / ".aw" / "records_extra").mkdir(parents=True)
    (wt / "tests").mkdir(parents=True)
    (wt / ".aw" / "records" / "plans").mkdir(parents=True)

    (repo / "tests" / "ok.py").write_text("x = 1\n", encoding="utf-8")
    (wt / "tests" / "ok.py").write_text("x = 1\n", encoding="utf-8")
    (repo / ".aw" / "records_extra" / "helper.py").write_text(
        "y = 2\n", encoding="utf-8"
    )
    (rec / "plans" / "plan.ipd.md").write_text("# Plan\n", encoding="utf-8")

    assert m0001_metadata_v2._is_path_outside_records(repo, rec, "tests/ok.py", wt=wt)
    assert m0001_metadata_v2._is_path_outside_records(
        repo, rec, ".aw/records_extra/helper.py", wt=wt
    )

    for bad in (
        "",
        "   ",
        "tests/ok\x00.py",
        "/etc/passwd",
        "\\windows\\system32",
        "C:\\repo\\file.py",
        "C:file.py",
        "../outside.py",
        "tests/../../outside.py",
        ".",
        "./",
        ".aw/records",
        ".aw/records/plans/plan.ipd.md",
        ".aw\\records\\plans\\plan.ipd.md",
    ):
        assert not m0001_metadata_v2._is_path_outside_records(
            repo, rec, bad, wt=wt
        ), f"expected False for {bad!r}"

    if os.name == "posix":
        sym_in_repo = repo / "tests" / "link_to_rec.py"
        sym_in_repo.symlink_to(rec / "plans" / "plan.ipd.md")
        assert not m0001_metadata_v2._is_path_outside_records(
            repo, rec, "tests/link_to_rec.py", wt=wt
        )

        sym_in_wt = wt / "tests" / "wt_link_to_rec.py"
        sym_in_wt.symlink_to(rec / "plans" / "plan.ipd.md")
        (repo / "tests" / "wt_link_to_rec.py").write_text("z = 3\n", encoding="utf-8")
        assert not m0001_metadata_v2._is_path_outside_records(
            repo, rec, "tests/wt_link_to_rec.py", wt=wt
        )

        dir_sym = repo / "link_dir"
        dir_sym.symlink_to(rec)
        assert not m0001_metadata_v2._is_path_outside_records(
            repo, rec, "link_dir/plans/plan.ipd.md", wt=wt
        )

    # External companion records_root outside repo_path (spec 45xew-rij49 5.2a(3)) must not raise ValueError.
    companion_rec = tmp_path / "companion_records"
    (companion_rec / "plans").mkdir(parents=True)
    (companion_rec / "plans" / "ext.ipd.md").write_text("# Ext\n", encoding="utf-8")
    assert m0001_metadata_v2._is_path_outside_records(
        repo, companion_rec, "tests/ok.py", wt=wt
    )
    if os.name == "posix":
        sym_companion = repo / "tests" / "link_companion.py"
        sym_companion.symlink_to(companion_rec / "plans" / "ext.ipd.md")
        assert not m0001_metadata_v2._is_path_outside_records(
            repo, companion_rec, "tests/link_companion.py", wt=wt
        )


def test_commit_isolated_callback_invocation_and_exception_handling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Direct commit_isolated contract: callback skipped on pass/refusal, invoked once on rewrite, exception -> ISO_ERROR."""
    # Case 1: Attempt 1 succeeds -> callback not called.
    repo_ok = _init_git_repo(tmp_path, monkeypatch, name="iso_cb_ok")
    (repo_ok / "a.txt").write_text("v1\n", encoding="utf-8")
    _commit_all(repo_ok, "init")
    (repo_ok / "a.txt").write_text("v2\n", encoding="utf-8")

    calls_ok: List[Tuple[Path, Tuple[str, ...], str]] = []
    res_ok = commit_lock.commit_isolated(
        repo_ok,
        ["a.txt"],
        message="update a",
        on_retry_restaged=lambda wt, fixed, tree: calls_ok.append((wt, fixed, tree)),
    )
    assert res_ok.status == commit_lock.ISO_COMMITTED
    assert calls_ok == []

    # Case 2: Attempt 1 fails with zero hook rewrites -> callback not called.
    repo_refuse = _init_git_repo(tmp_path, monkeypatch, name="iso_cb_refuse")
    (repo_refuse / "a.txt").write_text("v1\n", encoding="utf-8")
    _commit_all(repo_refuse, "init")
    _install_python_precommit_hook(repo_refuse, "raise SystemExit(1)\n")
    (repo_refuse / "a.txt").write_text("v2\n", encoding="utf-8")

    calls_refuse: List[Tuple[Path, Tuple[str, ...], str]] = []
    res_refuse = commit_lock.commit_isolated(
        repo_refuse,
        ["a.txt"],
        message="refused update",
        on_retry_restaged=lambda wt, fixed, tree: calls_refuse.append(
            (wt, fixed, tree)
        ),
    )
    assert res_refuse.status == commit_lock.ISO_HOOK_REJECTED
    assert calls_refuse == []

    # Case 3: Attempt 1 rewrites a staged file -> callback called once with (wt, hook_fixed, pre_tree).
    repo_rewrite = _init_git_repo(tmp_path, monkeypatch, name="iso_cb_rewrite")
    (repo_rewrite / "a.txt").write_text("v1\n", encoding="utf-8")
    _commit_all(repo_rewrite, "init")
    (repo_rewrite / "a.txt").write_text("v2_unformatted\n", encoding="utf-8")
    _git(repo_rewrite, "add", "--", "a.txt")
    expected_pre_tree = _git(repo_rewrite, "write-tree").stdout.strip()
    _git(repo_rewrite, "reset", "-q", "HEAD", "--", "a.txt")

    attempt_rewrite = tmp_path / "iso_rewrite_attempts.txt"
    _install_python_precommit_hook(
        repo_rewrite,
        "from pathlib import Path\n"
        f"af = Path({str(attempt_rewrite)!r})\n"
        "n = len(af.read_text(encoding='utf-8').splitlines()) + 1 if af.exists() else 1\n"
        "with af.open('a', encoding='utf-8') as fh:\n"
        "    fh.write(f'{n}\\n')\n"
        "if n == 1:\n"
        "    Path('a.txt').write_text('v2_formatted\\n', encoding='utf-8')\n"
        "    raise SystemExit(1)\n",
    )

    observed_calls: List[Tuple[bool, Tuple[str, ...], str, str]] = []

    def _record_cb(wt: Path, fixed: Tuple[str, ...], pre_tree: str) -> None:
        post_tree = _git(wt, "write-tree").stdout.strip()
        observed_calls.append((wt.is_dir(), fixed, pre_tree, post_tree))

    res_rw = commit_lock.commit_isolated(
        repo_rewrite,
        ["a.txt"],
        message="rewrite update",
        on_retry_restaged=_record_cb,
    )
    assert res_rw.status == commit_lock.ISO_COMMITTED, res_rw.detail
    assert len(observed_calls) == 1
    wt_exists, fixed, pre_tree, post_tree = observed_calls[0]
    assert wt_exists is True
    assert fixed == ("a.txt",)
    assert pre_tree == expected_pre_tree
    assert post_tree != pre_tree

    # Case 4: Callback exception converts cleanly to ISO_ERROR.
    repo_exc = _init_git_repo(tmp_path, monkeypatch, name="iso_cb_exc")
    (repo_exc / "a.txt").write_text("v1\n", encoding="utf-8")
    _commit_all(repo_exc, "init")
    (repo_exc / "a.txt").write_text("v2\n", encoding="utf-8")
    attempt_exc = tmp_path / "iso_exc_attempts.txt"
    _install_python_precommit_hook(
        repo_exc,
        "from pathlib import Path\n"
        f"af = Path({str(attempt_exc)!r})\n"
        "n = len(af.read_text(encoding='utf-8').splitlines()) + 1 if af.exists() else 1\n"
        "with af.open('a', encoding='utf-8') as fh:\n"
        "    fh.write(f'{n}\\n')\n"
        "if n == 1:\n"
        "    Path('a.txt').write_text('v2_rewritten\\n', encoding='utf-8')\n"
        "    raise SystemExit(1)\n",
    )

    def _boom(_wt: Path, _fixed: Tuple[str, ...], _pre_tree: str) -> None:
        raise RuntimeError("callback exploded")

    res_exc = commit_lock.commit_isolated(
        repo_exc,
        ["a.txt"],
        message="exc update",
        on_retry_restaged=_boom,
    )
    assert res_exc.status == commit_lock.ISO_ERROR
    assert "on_retry_restaged callback failed: callback exploded" in res_exc.detail
    assert res_exc.hook_fixed == ("a.txt",)


def test_offer_commit_forwards_callback_and_preserves_minimal_stub_compat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """offer_commit forwards on_retry_restaged independently of model and stays compatible with minimal stubs."""
    repo = _init_git_repo(tmp_path, monkeypatch, name="offer_stub_compat")
    (repo / "f.txt").write_text("v1\n", encoding="utf-8")
    _commit_all(repo, "init")
    (repo / "f.txt").write_text("v2\n", encoding="utf-8")

    def _cb(_wt: Path, _fixed: Tuple[str, ...], _pre_tree: str) -> None:
        return None

    # Stub omitting both `model` and `on_retry_restaged`.
    minimal_calls: List[Tuple[Path, list, str]] = []

    def _minimal_stub(
        repo_root: Path, paths: list, *, message: str
    ) -> commit_lock.IsolatedCommitResult:
        minimal_calls.append((repo_root, list(paths), message))
        return commit_lock.IsolatedCommitResult(
            commit_lock.ISO_COMMITTED, "deadbeef1234", "stub committed"
        )

    monkeypatch.setattr(commit_lock, "commit_isolated", _minimal_stub)
    out_min = git_commit_helper.offer_commit(
        repo,
        ["f.txt"],
        message="minimal stub",
        assume_yes=True,
        on_retry_restaged=_cb,
    )
    assert out_min.status == git_commit_helper.STATUS_COMMITTED
    assert len(minimal_calls) == 1

    # Stub accepting `on_retry_restaged` without `model`.
    cb_received: List[Any] = []

    def _cb_only_stub(
        repo_root: Path,
        paths: list,
        *,
        message: str,
        on_retry_restaged: Any = None,
    ) -> commit_lock.IsolatedCommitResult:
        cb_received.append(on_retry_restaged)
        return commit_lock.IsolatedCommitResult(
            commit_lock.ISO_COMMITTED, "cafe12345678", "cb-only stub committed"
        )

    monkeypatch.setattr(commit_lock, "commit_isolated", _cb_only_stub)
    out_cb = git_commit_helper.offer_commit(
        repo,
        ["f.txt"],
        message="cb only stub",
        assume_yes=True,
        on_retry_restaged=_cb,
    )
    assert out_cb.status == git_commit_helper.STATUS_COMMITTED
    assert cb_received == [_cb]
