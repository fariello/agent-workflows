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


def test_research_run_synthesis_over_200kib_candidates_uses_worktree_input_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E2BIG regression: >200 KiB combined candidate reports are materialized under .aw-research-inputs/."""
    repo = _init_meta_v2_repo(tmp_path, monkeypatch)
    per_candidate_blob = (
        "Evidence line with verifiable benchmark metrics and citations.\n" * 1300
    )
    assert len(per_candidate_blob.encode("utf-8")) > 75_000  # 3x > 225 KiB (> 200 KiB)

    synth_observations: dict[str, Any] = {}

    def fake_turn_runner(
        *,
        participant: research_run.ParticipantSpec,
        work_dir: Path,
        prompt_file: Path,
        profile_cfg: Any,
        args: Any,
    ) -> Tuple[int, str]:
        prompt_text = prompt_file.read_text(encoding="utf-8")
        outbox = work_dir / research_run.OUTBOX_REL_DIR / f"{participant.label}.md"
        outbox.parent.mkdir(parents=True, exist_ok=True)
        if participant.label == "synthesizer":
            synth_observations["prompt_bytes"] = len(prompt_text.encode("utf-8"))
            synth_observations["prompt_text"] = prompt_text
            inputs_dir = work_dir / research_run.INPUTS_REL_DIR
            assert (
                inputs_dir.is_dir()
            ), "expected .aw-research-inputs/ in synthesizer worktree"
            materialized = sorted(inputs_dir.glob("*.md"))
            synth_observations["materialized_count"] = len(materialized)
            synth_observations["materialized_total_bytes"] = sum(
                p.stat().st_size for p in materialized
            )
            # Every materialized relative path must be listed in the prompt and readable on disk.
            for mat in materialized:
                rel_posix = mat.relative_to(work_dir).as_posix()
                assert rel_posix in prompt_text
                content = mat.read_text(encoding="utf-8")
                assert "Evidence line with verifiable benchmark metrics" in content
            outbox.write_text(
                "## Executive Summary\nSynthesized >200 KiB of candidate reports from disk.\n",
                encoding="utf-8",
            )
        else:
            outbox.write_text(
                f"## Detailed Findings ({participant.label})\n"
                f"MARKER-{participant.label}-UNIQUE\n\n" + per_candidate_blob,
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
            "# Large Synthesis E2BIG Regression\nCompare 3 verbose candidate reports.",
            "--with",
            "opus,gem,kiro-sonnet=kiro:claude-sonnet-4@high",
            "--synthesizer",
            "opus",
            "--set",
            "bigsynth",
        ],
    )
    assert rc == 0, out + err
    assert synth_observations["materialized_count"] == 3
    assert synth_observations["materialized_total_bytes"] > 200 * 1024
    # Synthesizer prompt must remain tiny (well under 64 KiB) with no inlined candidate bodies.
    assert synth_observations["prompt_bytes"] < 8_192
    assert "MARKER-opus-UNIQUE" not in synth_observations["prompt_text"]
    assert "MARKER-gem-UNIQUE" not in synth_observations["prompt_text"]
    assert "MARKER-kiro-sonnet-UNIQUE" not in synth_observations["prompt_text"]
    assert "Candidate `opus`" in synth_observations["prompt_text"]
    assert "Candidate `gem`" in synth_observations["prompt_text"]
    assert "Candidate `kiro-sonnet`" in synth_observations["prompt_text"]

    # Ephemeral .aw-research-inputs/ never leaks into the primary checkout or leftover worktrees.
    assert not (repo / research_run.INPUTS_REL_DIR).exists()
    wt_root = repo / ".aw" / "worktrees"
    if wt_root.is_dir():
        leftovers = [p for p in wt_root.iterdir() if p.name != ".owners"]
        assert leftovers == []


def test_research_run_re_synthesize_existing_set_without_rerunning_researchers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`aw research run --re-synthesize <set-id>` reconciles saved candidates without re-running researchers."""
    repo = _init_meta_v2_repo(tmp_path, monkeypatch)
    large_body = "Detailed saved candidate findings line.\n" * 2800
    assert len(large_body.encode("utf-8")) > 105_000  # 2x > 210 KiB

    turns_seen: list[str] = []

    def fake_turn_runner(
        *,
        participant: research_run.ParticipantSpec,
        work_dir: Path,
        prompt_file: Path,
        profile_cfg: Any,
        args: Any,
    ) -> Tuple[int, str]:
        turns_seen.append(participant.label)
        outbox = work_dir / research_run.OUTBOX_REL_DIR / f"{participant.label}.md"
        outbox.parent.mkdir(parents=True, exist_ok=True)
        if participant.label == "synthesizer":
            prompt_text = prompt_file.read_text(encoding="utf-8")
            assert len(prompt_text.encode("utf-8")) < 8_192
            inputs = sorted((work_dir / research_run.INPUTS_REL_DIR).glob("*.md"))
            assert len(inputs) == 2
            assert sum(p.stat().st_size for p in inputs) > 200 * 1024
            outbox.write_text(
                "## Executive Summary\nRe-synthesized from saved candidate reports.\n",
                encoding="utf-8",
            )
        else:
            outbox.write_text(
                f"## Findings from {participant.label}\n\n{large_body}",
                encoding="utf-8",
            )
        return 0, ""

    monkeypatch.setattr(research_run, "_default_host_turn_runner", fake_turn_runner)

    # Step 1: Run researchers only (--no-synthesize) to publish prompt + 2 large candidate reports.
    rc1, out1, err1 = _run_aw(
        repo,
        [
            "research",
            "run",
            "--text",
            "# Re-synthesis Test\nVerify --re-synthesize reconciles saved reports.",
            "--with",
            "opus,gem",
            "--no-synthesize",
            "--set",
            "resynth01",
            "--commit",
        ],
    )
    assert rc1 == 0, out1 + err1
    assert sorted(turns_seen) == ["gem", "opus"]

    # Step 2: Re-synthesize saved set without re-running any researcher.
    turns_seen.clear()
    head_before = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()

    rc2, out2, err2 = _run_aw(
        repo,
        [
            "research",
            "run",
            "--re-synthesize",
            "resynth01",
            "--synthesizer",
            "opus",
            "--commit",
        ],
    )
    assert rc2 == 0, out2 + err2
    assert turns_seen == ["synthesizer"]

    recons = list(
        (repo / ".aw" / "records" / "research").glob("*reconciliation-report.md")
    )
    assert len(recons) == 1
    head_after = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    assert head_after != head_before
    committed = set(
        subprocess.check_output(
            ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"],
            cwd=repo,
            text=True,
        ).splitlines()
    )
    parsed_recon, perr = _rc.parse_name(recons[0].name)
    assert perr is None and parsed_recon is not None
    assert committed == {
        recons[0].relative_to(repo).as_posix(),
        f".aw/records/meta/{parsed_recon.id6}.jsonl",
    }


def test_runner_prompt_dispatch_bounds_argv_under_64kib_across_agy_oc_and_kiro(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """All runner prompt adapters keep every CLI argv element <= 64 KiB for >200 KiB prompts."""
    from agent_workflows import runner_shared
    from agent_workflows.runners import agy as agy_runner
    from agent_workflows.runners import kiro as kiro_runner
    from agent_workflows.runners import oc as oc_runner
    from tests import support

    repo = _init_meta_v2_repo(tmp_path, monkeypatch)
    big_prompt = "# Huge Prompt Payload\n" + ("0123456789abcdef" * 4 + "\n") * 3300
    assert len(big_prompt.encode("utf-8")) > 210_000

    prompt_file = tmp_path / "huge-prompt.md"
    prompt_file.write_text(big_prompt, encoding="utf-8")

    # Helper creating a fake host CLI that records argv sizes and verifies the materialized
    # prompt file exists in cwd and holds the exact 210+ KiB payload.
    def _make_probe_cli(name: str, capture_file: Path, stdout_line: str) -> Path:
        body = f"""import json, re, sys
from pathlib import Path

args = sys.argv[1:]
if args == ["--version"]:
    print("1.0.0")
    raise SystemExit(0)
if args[:2] == ["debug", "config"]:
    print("{{}}")
    raise SystemExit(0)

max_arg_bytes = max(len(a.encode("utf-8")) for a in sys.argv)
joined = "\\n".join(args)
m = re.search(r"`(\\.aw/state/prompt-dispatch/prompt-[^`]+\\.md)`", joined)
rel_path = m.group(1) if m else None
file_exists = bool(rel_path and (Path.cwd() / rel_path).is_file())
file_len = len((Path.cwd() / rel_path).read_bytes()) if file_exists else 0
Path({str(capture_file)!r}).write_text(
    json.dumps({{
        "max_arg_bytes": max_arg_bytes,
        "rel_path": rel_path,
        "file_exists": file_exists,
        "file_len": file_len,
    }}),
    encoding="utf-8",
)
print({stdout_line!r})
"""
        return support.make_fake_executable(tmp_path / name, body)

    run_dir = repo / ".aw" / "records" / "runs" / "run-test-e2big"
    for sub in ("logs", "outcomes", "prompts", "sessions"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    item = {"position": 1, "id6": "e2b001", "setid": "e2big", "action": "execute"}

    # 1. Antigravity (`runners/agy.py::run_agy_turn`)
    agy_cap = tmp_path / "agy-capture.json"
    fake_agy = _make_probe_cli(
        "fake-agy",
        agy_cap,
        json.dumps({"type": "result", "subtype": "success", "result": "ok"}),
    )
    agy_state = {
        "run_id": "run-test-e2big",
        "repo": str(repo),
        "queue": [item],
        "options": {
            "agy_executable": str(fake_agy),
            "output_mode": "quiet",
            "timeout": 30,
            "stall_timeout": 30,
        },
    }
    rc_agy, _, _, argv_agy = agy_runner.run_agy_turn(
        agy_state, run_dir, item, prompt_file, 1, None, False, work_dir=str(repo)
    )
    assert rc_agy == 0
    assert (
        max(len(a.encode("utf-8")) for a in argv_agy)
        <= runner_shared.MAX_ARGV_PROMPT_BYTES
    )
    agy_rec = json.loads(agy_cap.read_text(encoding="utf-8"))
    assert agy_rec["max_arg_bytes"] <= runner_shared.MAX_ARGV_PROMPT_BYTES
    assert agy_rec["file_exists"] is True
    assert agy_rec["file_len"] == len(big_prompt.encode("utf-8"))
    assert not (repo / agy_rec["rel_path"]).exists()

    # 2. OpenCode (`runners/oc.py::run_opencode`)
    oc_cap = tmp_path / "oc-capture.json"
    fake_oc = _make_probe_cli(
        "fake-oc",
        oc_cap,
        json.dumps({"type": "text", "part": {"text": "ok"}}),
    )
    oc_state = {
        "run_id": "run-test-e2big",
        "repo": str(repo),
        "queue": [item],
        "options": {
            "opencode": str(fake_oc),
            "output_mode": "quiet",
            "auto": True,
            "stall_timeout": 30,
            "no_model_fallback": True,
        },
    }
    rc_oc, _, _, argv_oc = oc_runner.run_opencode(
        oc_state,
        run_dir,
        item,
        plan_path=None,
        prompt_path=prompt_file,
        attempt_no=1,
        work_dir=str(repo),
    )
    assert rc_oc == 0
    assert (
        max(len(a.encode("utf-8")) for a in argv_oc)
        <= runner_shared.MAX_ARGV_PROMPT_BYTES
    )
    oc_rec = json.loads(oc_cap.read_text(encoding="utf-8"))
    assert oc_rec["max_arg_bytes"] <= runner_shared.MAX_ARGV_PROMPT_BYTES
    assert oc_rec["file_exists"] is True
    assert oc_rec["file_len"] == len(big_prompt.encode("utf-8"))
    assert not (repo / oc_rec["rel_path"]).exists()

    # 3. Kiro (`runners/kiro.py::run_kiro_turn`)
    kiro_cap = tmp_path / "kiro-capture.json"
    fake_kiro = _make_probe_cli(
        "fake-kiro",
        kiro_cap,
        json.dumps(
            {
                "type": "result",
                "subtype": "completed",
                "status": "completed",
                "sessionId": "ks-e2big",
            }
        ),
    )
    kiro_state = {
        "run_id": "run-test-e2big",
        "repo": str(repo),
        "queue": [item],
        "options": {
            "kiro_executable": str(fake_kiro),
            "output_mode": "quiet",
            "timeout": 30,
            "stall_timeout": 30,
        },
    }
    monkeypatch.setattr(
        kiro_runner, "preflight_kiro_qualification", lambda *a, **k: None
    )
    rc_kiro, _, _, argv_kiro = kiro_runner.run_kiro_turn(
        kiro_state, run_dir, item, prompt_file, 1, work_dir=str(repo)
    )
    assert rc_kiro == 0
    assert (
        max(len(a.encode("utf-8")) for a in argv_kiro)
        <= runner_shared.MAX_ARGV_PROMPT_BYTES
    )
    kiro_rec = json.loads(kiro_cap.read_text(encoding="utf-8"))
    assert kiro_rec["max_arg_bytes"] <= runner_shared.MAX_ARGV_PROMPT_BYTES
    assert kiro_rec["file_exists"] is True
    assert kiro_rec["file_len"] == len(big_prompt.encode("utf-8"))
    assert not (repo / kiro_rec["rel_path"]).exists()


def test_default_host_turn_runner_translates_exit_prompt_transport_ok(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`_default_host_turn_runner` translates `EXIT_PROMPT_TRANSPORT_OK` (10) to 0 and preserves non-ok failures."""
    import argparse

    from agent_workflows import prompt_run, runner_shared

    repo = _init_meta_v2_repo(tmp_path, monkeypatch)
    cfg = runner_profiles.load()
    participant = research_run.parse_participant_spec("opus", cfg)
    prompt_file = tmp_path / "research-turn.md"
    prompt_file.write_text("Research prompt body.\n", encoding="utf-8")
    ns = argparse.Namespace(
        sandbox=False,
        add_dir=[],
        timeout=None,
        stall_timeout=None,
    )

    def fake_ok_adapter(argv: list[str]) -> int:
        assert "--file" in argv
        print("Transport: ok (unverified; exit 10, no lifecycle transition)")
        return runner_shared.EXIT_PROMPT_TRANSPORT_OK

    monkeypatch.setattr(
        prompt_run, "_prompt_adapter_for", lambda _runner: fake_ok_adapter
    )
    rc_ok, out_ok = research_run._default_host_turn_runner(
        participant=participant,
        work_dir=repo,
        prompt_file=prompt_file,
        profile_cfg=cfg,
        args=ns,
    )
    assert rc_ok == 0
    assert "Transport: ok (unverified; exit 10, no lifecycle transition)" in out_ok

    def fake_fail_adapter(_argv: list[str]) -> int:
        print("host turn failed")
        return 1

    monkeypatch.setattr(
        prompt_run, "_prompt_adapter_for", lambda _runner: fake_fail_adapter
    )
    rc_fail, out_fail = research_run._default_host_turn_runner(
        participant=participant,
        work_dir=repo,
        prompt_file=prompt_file,
        profile_cfg=cfg,
        args=ns,
    )
    assert rc_fail == 1
    assert "host turn failed" in out_fail
