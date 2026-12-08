"""Behavioral tests for `aw research run` (multi-model fan-out + synthesis) and `aw research roster`."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
from pathlib import Path
from typing import Any, Tuple

import pytest

from agent_workflows import cli
from agent_workflows import research_contract as _rc
from agent_workflows import research_run
from agent_workflows import runner_profiles


def _init_meta_v2_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    cfg_dir = tmp_path / "aw-config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))

    # Write two saved profiles across runners (oc + agy) to test mixed profile + host:model specs.
    profiles_payload = {
        "schema_version": 1,
        "default_runner": "oc",
        "profiles": {
            "opus": {
                "runner": "oc",
                "model": "anthropic/claude-opus-5.5",
                "variant": "high",
            },
            "gem": {
                "runner": "agy",
                "model": "google/gemini-3-pro",
            },
        },
    }
    (cfg_dir / "runner-profiles.json").write_text(
        json.dumps(profiles_payload, indent=2) + "\n", encoding="utf-8"
    )

    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(
        ["git", "config", "user.email", "tester@example.com"], cwd=repo, check=True
    )
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=repo, check=True)
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
    )
    (repo / ".aw" / "records" / "research").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "prompts" / "pending").mkdir(
        parents=True, exist_ok=True
    )
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)
    return repo


def _run_aw(repo: Path, argv: list[str]) -> tuple[int, str, str]:
    old_cwd = os.getcwd()
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    try:
        os.chdir(repo)
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 1
    finally:
        os.chdir(old_cwd)
    return rc, out_buf.getvalue(), err_buf.getvalue()


def test_participant_spec_parsing_mixed_profiles_and_comma_separated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _init_meta_v2_repo(tmp_path, monkeypatch)
    cfg = runner_profiles.load()

    tokens = research_run.expand_spec_tokens(
        ["opus,gem", "sonnet=kiro:claude-sonnet-4@medium"]
    )
    assert tokens == ["opus", "gem", "sonnet=kiro:claude-sonnet-4@medium"]

    specs = research_run.deduplicate_participants(
        [research_run.parse_participant_spec(t, cfg) for t in tokens]
    )
    assert [(s.label, s.runner, s.model, s.effort) for s in specs] == [
        ("opus", "oc", "anthropic/claude-opus-5.5", "high"),
        ("gem", "agy", "google/gemini-3-pro", None),
        ("sonnet", "kiro", "claude-sonnet-4", "medium"),
    ]


def test_roster_crud_and_dry_run_with_require_web_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_meta_v2_repo(tmp_path, monkeypatch)

    # Save a 3-model cross-runner roster (oc + agy + kiro) + synthesizer.
    rc, out, err = _run_aw(
        repo,
        [
            "research",
            "roster",
            "set",
            "deep3",
            "--with",
            "opus,gem",
            "--with",
            "kiro:claude-sonnet-4@high",
            "--synthesizer",
            "opus",
            "--concurrency",
            "3",
        ],
    )
    assert rc == 0, out + err

    rc, out, err = _run_aw(repo, ["research", "roster", "list"])
    assert rc == 0, out + err
    assert "deep3" in out

    # Dry-run using the saved roster succeeds with zero files written.
    rc, out, err = _run_aw(
        repo,
        [
            "research",
            "run",
            "--text",
            "# Compare WebAssembly runtimes\nEvaluate Wasmtime vs WasmEdge.",
            "--roster",
            "deep3",
            "--dry-run",
        ],
    )
    assert rc == 0, out + err
    assert "DRY-RUN" in out
    assert "Researchers (3)" in out
    assert "Synthesizer: synthesizer -> oc:anthropic/claude-opus-5.5@high" in out
    assert list((repo / ".aw" / "records" / "research").glob("*.md")) == []

    # --require-web with --sandbox refuses fail-closed when kiro is in the roster.
    rc_blk, out_blk, err_blk = _run_aw(
        repo,
        [
            "research",
            "run",
            "--text",
            "Compare tools.",
            "--roster",
            "deep3",
            "--sandbox",
            "--require-web",
            "--dry-run",
        ],
    )
    assert rc_blk == 2, out_blk + err_blk
    assert "blocked" in (out_blk + err_blk).lower()

    # Remove roster cleanly.
    rc_rm, out_rm, err_rm = _run_aw(repo, ["research", "roster", "rm", "deep3"])
    assert rc_rm == 0, out_rm + err_rm


def test_research_run_three_models_parallel_and_synthesis_publishes_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_meta_v2_repo(tmp_path, monkeypatch)
    invoked: list[tuple[str, str, str, str]] = []

    def fake_turn_runner(
        *,
        participant: research_run.ParticipantSpec,
        work_dir: Path,
        prompt_file: Path,
        profile_cfg: Any,
        args: Any,
    ) -> Tuple[int, str]:
        prompt_text = prompt_file.read_text(encoding="utf-8")
        invoked.append(
            (
                participant.label,
                participant.runner,
                participant.model or "",
                prompt_text,
            )
        )
        outbox = work_dir / research_run.OUTBOX_REL_DIR / f"{participant.label}.md"
        outbox.parent.mkdir(parents=True, exist_ok=True)
        if participant.label == "synthesizer":
            # Verify the synthesizer received all 3 candidate reports with their minted id6s.
            assert "Candidate `opus`" in prompt_text
            assert "Candidate `gem`" in prompt_text
            assert "Candidate `kiro-sonnet`" in prompt_text
            outbox.write_text(
                "## Executive Summary\nSynthesized findings from 3 models.\n\n"
                "## Candidate Comparison Matrix\nAll three agree on core trade-offs.\n",
                encoding="utf-8",
            )
        else:
            outbox.write_text(
                f"## Executive Summary\nIndependent findings from {participant.label} "
                f"via {participant.runner}.\n\n## Sources\n- https://example.com/{participant.label}\n",
                encoding="utf-8",
            )
        return 0, ""

    monkeypatch.setattr(research_run, "_default_host_turn_runner", fake_turn_runner)

    rc, out, err = _run_aw(
        repo,
        [
            "research",
            "run",
            "--text",
            "# Evaluate SQLite vs DuckDB\nCompare analytical query latency and embeddability.",
            "--with",
            "opus,gem,kiro-sonnet=kiro:claude-sonnet-4@high",
            "--synthesizer",
            "opus",
            "--concurrency",
            "3",
            "--topic",
            "databases,perf",
        ],
    )
    assert rc == 0, out + err

    # 3 researchers + 1 synthesizer = 4 turns; worktrees must all be cleaned up.
    assert len(invoked) == 4
    wt_root = repo / ".aw" / "worktrees"
    if wt_root.is_dir():
        leftovers = [p for p in wt_root.iterdir() if p.name != ".owners"]
        assert leftovers == [], f"expected zero leftover worktrees, got {leftovers}"

    # Verify 5 tracked research files published in ONE shared Set:
    # 00 prompt + 01..03 candidate reports + 04 reconciliation synthesis!
    research_files = sorted((repo / ".aw" / "records" / "research").glob("*.md"))
    assert len(research_files) == 5, [p.name for p in research_files]

    parsed_names = []
    for rf in research_files:
        parsed, perr = _rc.parse_name(rf.name)
        assert perr is None and parsed is not None, f"invalid name {rf.name}: {perr}"
        parsed_names.append(parsed)
        assert (repo / ".aw" / "records" / "meta" / f"{parsed.id6}.jsonl").is_file()

    assert (
        len({p.set_id for p in parsed_names}) == 1
    ), "all 5 records must share one Set"
    kinds = [p.kind for p in parsed_names]
    assert kinds == [
        "research-prompt",
        "research-report",
        "research-report",
        "research-report",
        "reconciliation-report",
    ]

    # Run manifest exists and lists all 5 published records.
    manifests = list(
        (repo / ".aw" / "records" / "runs").glob("research-*/research-run.json")
    )
    assert len(manifests) == 1
    mdata = json.loads(manifests[0].read_text(encoding="utf-8"))
    assert len(mdata["researchers"]) == 3
    assert all(r["ok"] for r in mdata["researchers"])
    assert mdata["synthesizer"]["ok"] is True
    assert len(mdata["published"]) == 5


def test_research_run_partial_failure_and_allow_partial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_meta_v2_repo(tmp_path, monkeypatch)

    def flaky_turn_runner(
        *,
        participant: research_run.ParticipantSpec,
        work_dir: Path,
        prompt_file: Path,
        profile_cfg: Any,
        args: Any,
    ) -> Tuple[int, str]:
        if participant.label == "gem":
            return 1, ""
        outbox = work_dir / research_run.OUTBOX_REL_DIR / f"{participant.label}.md"
        outbox.parent.mkdir(parents=True, exist_ok=True)
        outbox.write_text(
            f"# Report by {participant.label}\nVerified facts.\n", encoding="utf-8"
        )
        return 0, ""

    monkeypatch.setattr(research_run, "_default_host_turn_runner", flaky_turn_runner)

    # Without --allow-partial: fails exit 1, saves the 1 succeeded candidate, skips synthesis.
    rc, out, err = _run_aw(
        repo,
        [
            "research",
            "run",
            "--text",
            "# Partial Failure Test\nCheck partial handling.",
            "--with",
            "opus,gem",
            "--synthesizer",
            "opus",
        ],
    )
    assert rc == 1, out + err
    files_after_fail = sorted((repo / ".aw" / "records" / "research").glob("*.md"))
    # 00 prompt + 01 opus report (no reconciliation-report)
    assert len(files_after_fail) == 2
    assert not any("reconciliation-report" in p.name for p in files_after_fail)

    # With --allow-partial: synthesizes surviving report and exits 0.
    rc2, out2, err2 = _run_aw(
        repo,
        [
            "research",
            "run",
            "--text",
            "# Partial Allowed Test\nCheck synthesis with surviving report.",
            "--with",
            "opus,gem",
            "--synthesizer",
            "opus",
            "--allow-partial",
        ],
    )
    assert rc2 == 0, out2 + err2
    reconciliations = list(
        (repo / ".aw" / "records" / "research").glob("*reconciliation-report.md")
    )
    assert len(reconciliations) == 1
    assert "Failed participants" in reconciliations[0].read_text(encoding="utf-8")


def test_research_run_reuses_existing_research_prompt_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_meta_v2_repo(tmp_path, monkeypatch)

    # Create an unrun NN=00 research-prompt via `aw research new`.
    rc, out, err = _run_aw(
        repo,
        [
            "research",
            "new",
            "--research-kind",
            "research-prompt",
            "--set",
            "wasmstudy",
            "--slug",
            "wasm-runtimes",
            "--summary",
            "Compare Wasm runtimes",
            "--apply",
        ],
    )
    assert rc == 0, out + err
    prompts = list((repo / ".aw" / "records" / "research").glob("*.research-prompt.md"))
    assert len(prompts) == 1
    prompt_path = prompts[0]
    prompt_path.write_text(
        prompt_path.read_text(encoding="utf-8").rstrip("\n")
        + "\n\nCompare Wasmtime and WasmEdge startup latency.\n",
        encoding="utf-8",
    )
    parsed_prompt, perr = _rc.parse_name(prompt_path.name)
    assert perr is None and parsed_prompt is not None

    def fake_turn_runner(
        *,
        participant: research_run.ParticipantSpec,
        work_dir: Path,
        prompt_file: Path,
        profile_cfg: Any,
        args: Any,
    ) -> Tuple[int, str]:
        outbox = work_dir / research_run.OUTBOX_REL_DIR / f"{participant.label}.md"
        outbox.parent.mkdir(parents=True, exist_ok=True)
        outbox.write_text(
            f"# Output from {participant.label}\nDetails.\n", encoding="utf-8"
        )
        return 0, ""

    monkeypatch.setattr(research_run, "_default_host_turn_runner", fake_turn_runner)

    rc2, out2, err2 = _run_aw(
        repo,
        [
            "research",
            "run",
            parsed_prompt.id6,
            "--with",
            "opus,gem",
            "--synthesizer",
            "opus",
        ],
    )
    assert rc2 == 0, out2 + err2

    # Existing 00 prompt reused + 2 candidate reports + 1 synthesis = 4 files in set `wasmstudy`.
    all_files = sorted((repo / ".aw" / "records" / "research").glob("*.md"))
    assert len(all_files) == 4, [p.name for p in all_files]
    names = [_rc.parse_name(p.name)[0] for p in all_files]
    assert all(n is not None and n.set_id == "wasmstudy" for n in names)
    assert [n.kind for n in names if n is not None] == [
        "research-prompt",
        "research-report",
        "research-report",
        "reconciliation-report",
    ]


def test_research_run_commit_flag_creates_path_scoped_commit_without_sweeping_unrelated_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End-to-end regression test for `aw research run --commit` path_argv boundary."""
    repo = _init_meta_v2_repo(tmp_path, monkeypatch)

    # Plant both an unrelated pre-staged file and an unrelated untracked file to prove
    # path-scoped staging via work_cmd.run_commit never sweeps unrelated changes.
    unrelated_staged = repo / "unrelated_staged.txt"
    unrelated_staged.write_text("do not commit me\n", encoding="utf-8")
    subprocess.run(["git", "add", "unrelated_staged.txt"], cwd=repo, check=True)

    unrelated_untracked = repo / "unrelated_untracked.txt"
    unrelated_untracked.write_text("leave me untracked\n", encoding="utf-8")

    head_before = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()

    def fake_turn_runner(
        *,
        participant: research_run.ParticipantSpec,
        work_dir: Path,
        prompt_file: Path,
        profile_cfg: Any,
        args: Any,
    ) -> Tuple[int, str]:
        outbox = work_dir / research_run.OUTBOX_REL_DIR / f"{participant.label}.md"
        outbox.parent.mkdir(parents=True, exist_ok=True)
        outbox.write_text(
            f"## Summary\nFindings from {participant.label}.\n", encoding="utf-8"
        )
        return 0, ""

    monkeypatch.setattr(research_run, "_default_host_turn_runner", fake_turn_runner)

    rc, out, err = _run_aw(
        repo,
        [
            "research",
            "run",
            "--text",
            "# Commit Regression Test\nVerify opt-in --commit publishes and commits cleanly.",
            "--with",
            "opus,gem",
            "--synthesizer",
            "opus",
            "--set",
            "rschcommit",
            "--commit",
        ],
    )
    assert rc == 0, out + err
    assert "--commit failed" not in (out + err)

    head_after = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    assert head_after != head_before
    commit_count = subprocess.check_output(
        ["git", "rev-list", "--count", f"{head_before}..{head_after}"],
        cwd=repo,
        text=True,
    ).strip()
    assert commit_count == "1"

    subject = subprocess.check_output(
        ["git", "log", "-1", "--format=%s"], cwd=repo, text=True
    ).strip()
    assert subject == "research(rschcommit): add 4 multi-model research record(s)"

    # Expected committed paths: 4 research markdown records + 4 companion metadata logs.
    research_files = sorted((repo / ".aw" / "records" / "research").glob("*.md"))
    assert len(research_files) == 4
    expected_paths: set[str] = set()
    for rf in research_files:
        parsed, perr = _rc.parse_name(rf.name)
        assert perr is None and parsed is not None
        expected_paths.add(rf.relative_to(repo).as_posix())
        meta_path = repo / ".aw" / "records" / "meta" / f"{parsed.id6}.jsonl"
        assert meta_path.is_file()
        expected_paths.add(meta_path.relative_to(repo).as_posix())

    committed_paths = set(
        subprocess.check_output(
            ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"],
            cwd=repo,
            text=True,
        ).splitlines()
    )
    assert committed_paths == expected_paths
    assert "unrelated_staged.txt" not in committed_paths
    assert "unrelated_untracked.txt" not in committed_paths

    # Published research records and meta logs must be clean in git status, while the
    # unrelated pre-staged and untracked files remain untouched in their original states.
    porcelain = subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=repo, text=True
    ).splitlines()
    assert porcelain == [
        "A  unrelated_staged.txt",
        "?? unrelated_untracked.txt",
    ]
