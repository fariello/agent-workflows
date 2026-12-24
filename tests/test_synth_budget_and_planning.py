"""Behavioral tests for agent_workflows/synth_budget.py (IPD 28quq-num96, E-03)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, List, Sequence

import pytest

from agent_workflows import host_sandbox_profile as hsp
from agent_workflows import synth_budget as sb
from agent_workflows import synth_config as sc

pytestmark = pytest.mark.core


# --------------------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------------------


def _write_trio_profiles(path: Path) -> Path:
    doc = {
        "schema_version": 3,
        "profiles": {
            "opus-high": {
                "runner": "oc",
                "model": "anthropic/claude-opus-5.5",
                "variant": "high",
            },
            "agy-gem": {
                "runner": "agy",
                "model": "gemini-3.8-flash-high",
                "variant": "high",
            },
            "sol-med": {
                "runner": "oc",
                "model": "openai/gpt-6.1-sol",
                "variant": "medium",
            },
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return path


def _ok_ro_checker(runner: str) -> hsp.ActionCapabilityVerdict:
    host = sc.RUNNER_TO_HOST.get(runner, runner)
    return hsp.ActionCapabilityVerdict(
        host=host,
        action=hsp.ACTION_READ_ONLY,
        satisfied=True,
        missing=(),
        unrepresented=("complete_diff_capture",),
    )


def _resolve_trio(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    kind: str = "spec",
    mode: str = "thorough",
    gates: str = "exceptions",
    only: str | None = None,
    refine_cap: int | None = None,
    synth_refine_cap: int | None = None,
    max_dispatches: int | None = None,
    retry_budget: int | None = None,
    has_hidden_incumbent: bool = False,
) -> tuple[Path, sc.ResolvedSynthConfig]:
    cfg_dir = tmp_path / "xdg-cfg"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_trio_profiles(cfg_dir / "runner-profiles.json")
    repo = tmp_path / "repo"
    (repo / ".aw" / "records" / "research").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "specs" / "draft").mkdir(parents=True, exist_ok=True)

    resolved = sc.resolve_synth_config(
        repo_root=repo,
        kind=kind,
        mode=mode,
        gates=gates,
        with_participants=[
            "opus=opus-high:opus55high",
            "gem=agy-gem:gemini38flashhigh",
            "sol=sol-med:gpt61solmedium",
        ],
        only=only,
        refine_cap=refine_cap,
        synth_refine_cap=synth_refine_cap,
        max_dispatches=max_dispatches,
        retry_budget=retry_budget,
        has_hidden_incumbent=has_hidden_incumbent,
        prefs_path=cfg_dir / "synth-preferences.json",
        profiles_path=profiles_path,
        oc_catalog_probe=lambda: ("anthropic/claude-opus-5.5", "openai/gpt-6.1-sol"),
        agy_catalog_probe=lambda: ("gemini-3.8-flash-high",),
        host_capability_checker=_ok_ro_checker,
    )
    return repo, resolved


# --------------------------------------------------------------------------------------------------
# V-03 (a): Exact dispatch math (AC-2), worked examples, quick-as-costly, zero writes on preview
# --------------------------------------------------------------------------------------------------


def test_dispatch_arithmetic_worked_examples_and_preview_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, resolved = _resolve_trio(tmp_path, monkeypatch, kind="spec", mode="thorough")
    before_files = sorted(p.relative_to(repo).as_posix() for p in repo.rglob("*"))

    plan = sb.build_synth_plan(
        resolved,
        set_id="cachelyr",
        slug="cache-layer",
        date_str="20261102",
        repo_root=repo,
        prompt_bytes=4000,
        obligation_count=8,
        opencode_limits_probe=lambda _m: sb.DiscoveredLimits(None, None, "fallback"),
    )
    preview_text = sb.format_plan_preview(plan)

    # 3-participant thorough spec: Q=29, W=87, ceiling=40, M=6
    assert plan.dispatches.quality_dispatches == 29
    assert plan.dispatches.worst_case_dispatches == 87
    assert plan.dispatches.effective_ceiling == 40
    assert plan.dispatches.minimum_dispatches == 6
    assert "Q=29" in preview_text
    assert "W=87" in preview_text
    assert "ceiling 40" in preview_text
    assert "M=6" in preview_text
    assert "anthropic" in preview_text
    assert "google" in preview_text
    assert "openai" in preview_text
    assert "isolation enforced" in preview_text
    assert "isolation instruction-only" in preview_text

    # Preview writes nothing to the repository
    after_files = sorted(p.relative_to(repo).as_posix() for p in repo.rglob("*"))
    assert after_files == before_files

    # Quick spec N=3: Q=6, W=18, ceiling=12, M=5
    d_q3 = sb.compute_dispatch_plan(
        participant_count=3,
        mode="quick",
        kind="spec",
        refine_cap=0,
        synth_refine_cap=1,
        max_dispatches=12,
        retry_budget=2,
        verify=False,
    )
    assert (
        d_q3.quality_dispatches,
        d_q3.worst_case_dispatches,
        d_q3.effective_ceiling,
        d_q3.minimum_dispatches,
    ) == (6, 18, 12, 5)
    assert "quick-as-costly" not in d_q3.warnings

    # Quick spec N=1: Q=3, W=9, ceiling=9, M=2
    d_q1 = sb.compute_dispatch_plan(
        participant_count=1,
        mode="quick",
        kind="spec",
        refine_cap=0,
        synth_refine_cap=1,
        max_dispatches=12,
        retry_budget=2,
        verify=False,
    )
    assert (
        d_q1.quality_dispatches,
        d_q1.worst_case_dispatches,
        d_q1.effective_ceiling,
        d_q1.minimum_dispatches,
    ) == (3, 9, 9, 2)

    # Thorough research N=3: Q=31, W=93, ceiling=40, M=8
    d_r3 = sb.compute_dispatch_plan(
        participant_count=3,
        mode="thorough",
        kind="research",
        refine_cap=3,
        synth_refine_cap=3,
        max_dispatches=40,
        retry_budget=2,
        verify=True,
    )
    assert (
        d_r3.quality_dispatches,
        d_r3.worst_case_dispatches,
        d_r3.effective_ceiling,
        d_r3.minimum_dispatches,
    ) == (31, 93, 40, 8)

    # quick-as-costly warning when explicit quick caps reach W >= W_thorough (87)
    d_costly = sb.compute_dispatch_plan(
        participant_count=3,
        mode="quick",
        kind="spec",
        refine_cap=3,
        synth_refine_cap=4,
        max_dispatches=100,
        retry_budget=2,
        verify=False,
    )
    assert d_costly.worst_case_dispatches == 90
    assert d_costly.thorough_worst_case == 87
    assert "quick-as-costly" in d_costly.warnings


# --------------------------------------------------------------------------------------------------
# V-03 (b): M > ceiling exits 2 ceiling-below-minimum showing M and ceiling (AC-95)
# --------------------------------------------------------------------------------------------------


def test_ceiling_below_minimum_refuses_showing_m_and_ceiling() -> None:
    with pytest.raises(sb.SynthBudgetError) as exc_info:
        sb.compute_dispatch_plan(
            participant_count=3,
            mode="thorough",
            kind="spec",
            refine_cap=3,
            synth_refine_cap=3,
            max_dispatches=5,
            retry_budget=2,
            verify=True,
        )
    assert exc_info.value.exit_code == 2
    assert exc_info.value.code == "ceiling-below-minimum"
    assert "6" in exc_info.value.message
    assert "5" in exc_info.value.message


# --------------------------------------------------------------------------------------------------
# V-03 (c): fallback 32000/8000, OpenCode --verbose discovery, over-limit refusal, --budget, heuristic, unsplit
# --------------------------------------------------------------------------------------------------


def test_opencode_verbose_discovery_fallback_over_limit_and_heuristic_splitting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Parse real header+JSON opencode models --verbose output (including input and context-output fallback)
    verbose_stdout = """
\x1b[1mopenai/gpt-6.1-sol\x1b[0m
{
  "id": "gpt-6.1-sol",
  "providerID": "openai",
  "limit": {
    "context": 1050000,
    "input": 922000,
    "output": 128000
  }
}
anthropic/claude-opus-5.5
{
  "id": "claude-opus-5.5",
  "providerID": "anthropic",
  "limit": {
    "context": 200000,
    "output": 32000
  }
}
"""
    calls: List[tuple[Sequence[str], bool]] = []

    def fake_runner(
        argv: Sequence[str], **kwargs: Any
    ) -> subprocess.CompletedProcess[str]:
        calls.append((list(argv), bool(kwargs.get("shell", False))))
        return subprocess.CompletedProcess(
            args=list(argv), returncode=0, stdout=verbose_stdout, stderr=""
        )

    sol_lim = sb.discover_opencode_limits("openai/gpt-6.1-sol", runner=fake_runner)
    assert sol_lim.available is True
    assert sol_lim.input_tokens == 922000
    assert sol_lim.output_tokens == 128000
    assert sol_lim.source == "discovered"
    assert calls[0] == (["opencode", "models", "--verbose"], False)
    assert "--refresh" not in calls[0][0]

    opus_lim = sb.discover_opencode_limits(
        "anthropic/claude-opus-5.5", runner=fake_runner
    )
    assert opus_lim.available is True
    assert opus_lim.input_tokens == 168000  # 200000 - 32000
    assert opus_lim.output_tokens == 32000

    # Also supports JSON list fixture format
    list_limits = sb.parse_opencode_verbose_limits(
        json.dumps(
            [
                {
                    "providerID": "openai",
                    "id": "gpt-6.1-sol",
                    "limit": {"input": 500000, "output": 64000},
                }
            ]
        )
    )
    assert list_limits["openai/gpt-6.1-sol"] == (500000, 64000)

    # Undiscoverable / failing probe -> fallback 32000/8000 (fallback) (AC-35)
    def failing_runner(
        argv: Sequence[str], **kwargs: Any
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=list(argv), returncode=1, stdout="", stderr="err"
        )

    repo, resolved = _resolve_trio(tmp_path, monkeypatch, kind="spec", mode="thorough")
    plan_fb = sb.build_synth_plan(
        resolved,
        set_id="cachelyr",
        slug="cache-layer",
        date_str="20261102",
        repo_root=repo,
        budget_flags=["gem:task_size=small"],
        prompt_bytes=4000,
        inline_bytes=1200,
        repo_files_bytes=8000,
        obligation_count=12,
        subprocess_runner=failing_runner,
    )
    assert plan_fb.budgets["opus"].format_limits_display() == "32000/8000 (fallback)"
    assert plan_fb.budgets["gem"].format_limits_display() == "32000/8000 (fallback)"
    assert plan_fb.budgets["gem"].task_size == "small"
    assert plan_fb.budgets["gem"].sources["task_size"] == "flag"
    preview_fb = sb.format_plan_preview(plan_fb)
    assert "32000/8000 (fallback)" in preview_fb
    assert "task_size small (flag)" in preview_fb
    assert "heuristic" in preview_fb

    # Heuristic estimate: ceil((4000 + 1200 + 0.25 * 8000) / 4) = ceil(7200 / 4) = 1800 tokens
    gem_pkt = plan_fb.packets["gem"]
    assert gem_pkt.estimated_tokens == 1800
    assert gem_pkt.estimate_label == "heuristic"
    assert gem_pkt.fits is True
    # <= 12 fitting obligations stay unsplit even for task_size=small (AC-67)
    assert gem_pkt.should_split is False
    assert gem_pkt.planned_units == 1

    # > 12 obligations with task_size=small triggers split; synthesis/verify never split
    pkt_13 = sb.plan_participant_packet(
        plan_fb.budgets["gem"], stage="generate", prompt_bytes=4000, obligation_count=13
    )
    assert pkt_13.should_split is True
    assert pkt_13.planned_units == 2

    pkt_synth = sb.plan_participant_packet(
        plan_fb.budgets["gem"],
        stage="synthesize",
        prompt_bytes=100000,
        obligation_count=20,
    )
    assert pkt_synth.fits is False
    assert pkt_synth.should_split is False
    assert pkt_synth.planned_units == 1

    # Configured budget exceeding discovered OpenCode limit is refused with exit 2
    with pytest.raises(sb.SynthBudgetError) as exc_over:
        sb.build_synth_plan(
            resolved,
            set_id="cachelyr",
            slug="cache-layer",
            date_str="20261102",
            repo_root=repo,
            budget_flags=["opus:max_input_tokens=200000"],  # exceeds discovered 168000
            subprocess_runner=fake_runner,
        )
    assert exc_over.value.exit_code == 2
    assert exc_over.value.code == "budget-exceeds-limit"


# --------------------------------------------------------------------------------------------------
# V-03 (d): NN bound check (AC-51) without subtracting reused candidates
# --------------------------------------------------------------------------------------------------


def test_nn_capacity_check_refuses_n4_accepts_n3_and_never_subtracts_reused(
    tmp_path: Path,
) -> None:
    # Existing Set at NN 70 across research/specs trees
    repo = tmp_path / "repo"
    specs_dir = repo / ".aw" / "records" / "specs" / "draft"
    specs_dir.mkdir(parents=True)
    (specs_dir / "20261102-bigset-70-28quq-num96-existing.spec.md").write_text(
        "---\nid: 28quq-num96\nstatus: draft\n---\n", encoding="utf-8"
    )
    assert sb.find_highest_existing_nn(repo, "bigset") == 70

    # N=4 -> 6*4+7 = 31; 70 + 31 = 101 > 99 -> nn-exhausted
    with pytest.raises(sb.SynthBudgetError) as exc_n4:
        sb.check_nn_capacity(4, set_id="bigset", repo_root=repo)
    assert exc_n4.value.exit_code == 2
    assert exc_n4.value.code == "nn-exhausted"

    # Reused candidates are NOT subtracted (still 70 + 31 = 101 > 99 -> nn-exhausted)
    with pytest.raises(sb.SynthBudgetError) as exc_reused:
        sb.check_nn_capacity(
            4, set_id="bigset", highest_existing_nn=70, reused_candidates=4
        )
    assert exc_reused.value.exit_code == 2
    assert exc_reused.value.code == "nn-exhausted"

    # N=3 -> 6*3+7 = 25; 70 + 25 = 95 <= 99 -> accepted
    nn_n3 = sb.check_nn_capacity(3, set_id="bigset", repo_root=repo)
    assert nn_n3.max_records == 25
    assert nn_n3.start_nn == 71
    assert nn_n3.end_nn == 95

    # Empty Set accepts starting at 00 (including N=12 -> 79 records)
    nn_empty = sb.check_nn_capacity(12, set_id="freshset", highest_existing_nn=None)
    assert nn_empty.start_nn == 0
    assert nn_empty.end_nn == 78

    # Solo bounds: 3 without incumbent, 10 with hidden incumbent
    assert sb.max_records_for_run(1, has_hidden_incumbent=False) == 3
    assert sb.max_records_for_run(1, has_hidden_incumbent=True) == 10


# --------------------------------------------------------------------------------------------------
# V-03 (e): Derived filename > 240 UTF-8 bytes refused with filename-too-long (AC-98)
# --------------------------------------------------------------------------------------------------


def test_derived_filename_over_240_bytes_refused_naming_shorter_slug() -> None:
    # Base prefix + "-matrix.reconciliation.reconciliation-report.md" (47 bytes)
    # Date(8)+1+set(12)+1+NN(2)+1+id(11)+1 = 37 bytes; 37 + 160 + 47 = 244 > 240 bytes
    long_slug = "a" * 160
    with pytest.raises(sb.SynthBudgetError) as exc_info:
        sb.check_derived_filenames(
            date_str="20261102",
            set_id="longsetname1",
            slug=long_slug,
            kind="spec",
            participants=[
                ("opencode", "opus55high"),
                ("agy", "gemini38flashhigh"),
            ],
        )
    assert exc_info.value.exit_code == 2
    assert exc_info.value.code == "filename-too-long"
    assert "--slug" in exc_info.value.message

    # Short slug passes and checks all derived patterns including .data, -synth-review, and matrix
    ok = sb.check_derived_filenames(
        date_str="20261102",
        set_id="cachelyr",
        slug="cache-layer",
        kind="spec",
        participants=[
            ("opencode", "opus55high"),
            ("agy", "gemini38flashhigh"),
        ],
    )
    assert ok.max_byte_length <= 240
    assert ok.checked_count >= 9


# --------------------------------------------------------------------------------------------------
# V-03 (f): --gates each preview lists 2 gates (N=3), 1 gate (solo no incumbent), 0 (exceptions) (AC-102)
# --------------------------------------------------------------------------------------------------


def test_stage_gate_preview_counts_and_awaited_slots(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # N=3, --gates each -> 2 gates (before-synthesize waiting on 3 candidates; before-finalize waiting on working spec)
    repo, resolved_3 = _resolve_trio(
        tmp_path / "g3", monkeypatch, kind="spec", mode="thorough", gates="each"
    )
    plan_3 = sb.build_synth_plan(
        resolved_3,
        set_id="cachelyr",
        slug="cache-layer",
        date_str="20261102",
        repo_root=repo,
        opencode_limits_probe=lambda _m: sb.DiscoveredLimits(None, None, "fallback"),
    )
    assert len(plan_3.gates) == 2
    assert plan_3.gates[0].name == "before-synthesize"
    assert plan_3.gates[0].awaited_slots == (
        "candidate:opus",
        "candidate:gem",
        "candidate:sol",
    )
    assert plan_3.gates[1].name == "before-finalize"
    assert plan_3.gates[1].awaited_slots == ("working-spec",)
    assert "2 stage-gate pause(s)" in sb.format_plan_preview(plan_3)

    # N=1 without incumbent, --gates each -> 1 gate (before-finalize only)
    gates_solo = sb.plan_stage_gates(
        gates="each",
        participant_labels=["opus"],
        kind="spec",
        has_hidden_incumbent=False,
    )
    assert len(gates_solo) == 1
    assert gates_solo[0].name == "before-finalize"
    assert gates_solo[0].awaited_slots == ("working-spec",)

    # N=1 WITH hidden incumbent -> synthesis runs -> 2 gates
    gates_solo_inc = sb.plan_stage_gates(
        gates="each",
        participant_labels=["opus"],
        kind="spec",
        has_hidden_incumbent=True,
    )
    assert len(gates_solo_inc) == 2

    # --gates exceptions -> 0 gates
    gates_exc = sb.plan_stage_gates(
        gates="exceptions",
        participant_labels=["opus", "gem", "sol"],
        kind="spec",
    )
    assert gates_exc == ()


def test_cap_bounds_budget_bounds_and_companion_excluded_from_nn_scan(
    tmp_path: Path,
) -> None:
    # Out-of-range caps exit 2
    with pytest.raises(sb.SynthBudgetError) as exc_md:
        sb.validate_caps(
            refine_cap=3,
            synth_refine_cap=3,
            max_dispatches=201,
            retry_budget=2,
            concurrency=3,
        )
    assert exc_md.value.exit_code == 2

    with pytest.raises(sb.SynthBudgetError) as exc_conc:
        sb.validate_caps(
            refine_cap=3,
            synth_refine_cap=3,
            max_dispatches=40,
            retry_budget=2,
            concurrency=9,
        )
    assert exc_conc.value.exit_code == 2

    # Out-of-range budget flags exit 2
    for bad_flag in (
        "opus:reserve_fraction=0.05",
        "opus:reserve_fraction=0.95",
        "opus:max_input_tokens=0",
        "opus:max_output_tokens=-10",
        "opus:task_size=huge",
    ):
        with pytest.raises(sb.SynthBudgetError) as exc_b:
            sb.parse_budget_flags([bad_flag], ["opus"])
        assert exc_b.value.exit_code == 2

    # Companion .data/ directory files are excluded from find_highest_existing_nn
    repo = tmp_path / "repo"
    research_dir = repo / ".aw" / "records" / "research"
    comp_dir = (
        research_dir / "20261102-myset-10-28quq-num96-topic-brief.research-prompt.data"
    )
    comp_dir.mkdir(parents=True)
    (
        research_dir / "20261102-myset-10-28quq-num96-topic-brief.research-prompt.md"
    ).write_text("# brief\n", encoding="utf-8")
    # Companion file carrying NN 95 must be ignored
    (comp_dir / "20261102-myset-95-28quq-num96-ignored.source-draft.md").write_text(
        "# inside companion\n", encoding="utf-8"
    )
    assert sb.find_highest_existing_nn(repo, "myset") == 10


# --------------------------------------------------------------------------------------------------
# Multi-synthesizer dispatch arithmetic, NN bounds, unsplit select-synthesis, and preview (37ker-jap79)
# --------------------------------------------------------------------------------------------------


def test_multi_synthesizer_dispatch_arithmetic_nn_bounds_packet_and_preview(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Dispatch arithmetic for K=2 with and without selector dispatch (N=3 thorough spec)
    # Single-synth baseline: Q=29, W=87, M=6
    d_auto = sb.compute_dispatch_plan(
        participant_count=3,
        mode="thorough",
        kind="spec",
        refine_cap=3,
        synth_refine_cap=3,
        max_dispatches=40,
        retry_budget=2,
        verify=True,
        synthesizer_count=2,
        selector_dispatch=True,
    )
    assert (
        d_auto.quality_dispatches,
        d_auto.worst_case_dispatches,
        d_auto.effective_ceiling,
        d_auto.minimum_dispatches,
    ) == (31, 93, 40, 8)
    assert d_auto.synthesizer_count == 2
    assert d_auto.selector_dispatch is True
    assert d_auto.to_dict()["synthesizer_count"] == 2
    assert d_auto.to_dict()["selector_dispatch"] is True

    d_human = sb.compute_dispatch_plan(
        participant_count=3,
        mode="thorough",
        kind="spec",
        refine_cap=3,
        synth_refine_cap=3,
        max_dispatches=40,
        retry_budget=2,
        verify=True,
        synthesizer_count=2,
        selector_dispatch=False,
    )
    assert (
        d_human.quality_dispatches,
        d_human.worst_case_dispatches,
        d_human.effective_ceiling,
        d_human.minimum_dispatches,
    ) == (30, 90, 40, 7)
    assert d_human.synthesizer_count == 2
    assert d_human.selector_dispatch is False

    # quick-as-costly propagates synthesizer_count & selector_dispatch into thorough baseline (93)
    d_quick_under = sb.compute_dispatch_plan(
        participant_count=3,
        mode="quick",
        kind="spec",
        refine_cap=3,
        synth_refine_cap=3,
        max_dispatches=100,
        retry_budget=2,
        verify=False,
        synthesizer_count=2,
        selector_dispatch=True,
    )
    assert d_quick_under.worst_case_dispatches == 90  # Q=30 * 3
    assert d_quick_under.thorough_worst_case == 93  # Q_thorough=31 * 3
    assert "quick-as-costly" not in d_quick_under.warnings

    d_quick_costly = sb.compute_dispatch_plan(
        participant_count=3,
        mode="quick",
        kind="spec",
        refine_cap=3,
        synth_refine_cap=4,
        max_dispatches=100,
        retry_budget=2,
        verify=False,
        synthesizer_count=2,
        selector_dispatch=True,
    )
    assert d_quick_costly.worst_case_dispatches == 96
    assert d_quick_costly.thorough_worst_case == 93
    assert "quick-as-costly" in d_quick_costly.warnings

    # Ceiling below multi-synth M=8 refused with ceiling-below-minimum
    with pytest.raises(sb.SynthBudgetError) as exc_ceil:
        sb.compute_dispatch_plan(
            participant_count=3,
            mode="thorough",
            kind="spec",
            refine_cap=3,
            synth_refine_cap=3,
            max_dispatches=7,
            retry_budget=2,
            verify=True,
            synthesizer_count=2,
            selector_dispatch=True,
        )
    assert exc_ceil.value.exit_code == 2
    assert exc_ceil.value.code == "ceiling-below-minimum"

    # Invalid synthesizer_count refused fail-closed with invalid-cap
    for bad_k in (True, False, 0, -1, 13, 4):
        with pytest.raises(sb.SynthBudgetError) as exc_k:
            sb.compute_dispatch_plan(
                participant_count=3,
                mode="thorough",
                kind="spec",
                refine_cap=3,
                synth_refine_cap=3,
                max_dispatches=40,
                retry_budget=2,
                verify=True,
                synthesizer_count=bad_k,  # type: ignore[arg-type]
            )
        assert exc_k.value.exit_code == 2
        assert exc_k.value.code == "invalid-cap"

        with pytest.raises(sb.SynthBudgetError) as exc_nn_k:
            sb.max_records_for_run(3, synthesizer_count=bad_k)  # type: ignore[arg-type]
        assert exc_nn_k.value.exit_code == 2
        assert exc_nn_k.value.code == "invalid-cap"

    # 2. NN capacity formula: 6*N + 7 + 3*K + 3 for K >= 2
    assert sb.max_records_for_run(3, synthesizer_count=1) == 25
    assert sb.max_records_for_run(3, synthesizer_count=2) == 34  # 18 + 7 + 6 + 3
    assert sb.max_records_for_run(3, synthesizer_count=3) == 37  # 18 + 7 + 9 + 3

    # Existing NN=70: K=1 fits (95 <= 99), K=2 exceeds 99 (70 + 34 = 104 > 99 -> nn-exhausted)
    nn_ok = sb.check_nn_capacity(
        3, set_id="bigset", highest_existing_nn=70, synthesizer_count=1
    )
    assert nn_ok.end_nn == 95
    with pytest.raises(sb.SynthBudgetError) as exc_nn:
        sb.check_nn_capacity(
            3, set_id="bigset", highest_existing_nn=70, synthesizer_count=2
        )
    assert exc_nn.value.exit_code == 2
    assert exc_nn.value.code == "nn-exhausted"

    # 3. select-synthesis packet is never split (R-54)
    small_budget = sb.ParticipantBudget(
        label="gem",
        max_input_tokens=32000,
        max_output_tokens=8000,
        reserve_fraction=0.5,
        task_size="small",
        sources={
            "max_input_tokens": "fallback",
            "max_output_tokens": "fallback",
            "reserve_fraction": "builtin",
            "task_size": "flag",
        },
    )
    pkt_sel = sb.plan_participant_packet(
        small_budget,
        stage="select-synthesis",
        prompt_bytes=120000,
        obligation_count=25,
    )
    assert pkt_sel.fits is False
    assert pkt_sel.should_split is False
    assert pkt_sel.planned_units == 1

    # 4. build_synth_plan & format_plan_preview for auto selector and human mode
    cfg_dir = tmp_path / "xdg-cfg-multi"
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    profiles_path = _write_trio_profiles(cfg_dir / "runner-profiles.json")
    repo = tmp_path / "repo-multi"
    (repo / ".aw" / "records" / "research").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "specs" / "draft").mkdir(parents=True, exist_ok=True)

    resolved_auto = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=[
            "opus=opus-high:opus55high",
            "gem=agy-gem:gemini38flashhigh",
            "sol=sol-med:gpt61solmedium",
        ],
        synthesizers="opus,sol",
        prefs_path=cfg_dir / "synth-preferences.json",
        profiles_path=profiles_path,
        oc_catalog_probe=lambda: ("anthropic/claude-opus-5.5", "openai/gpt-6.1-sol"),
        agy_catalog_probe=lambda: ("gemini-3.8-flash-high",),
        host_capability_checker=_ok_ro_checker,
    )
    plan_auto = sb.build_synth_plan(
        resolved_auto,
        set_id="multiset",
        slug="multi-synth",
        date_str="20261224",
        repo_root=repo,
        opencode_limits_probe=lambda _m: sb.DiscoveredLimits(None, None, "fallback"),
    )
    assert plan_auto.dispatches.quality_dispatches == 31
    assert plan_auto.dispatches.worst_case_dispatches == 93
    assert plan_auto.dispatches.minimum_dispatches == 8
    assert plan_auto.dispatches.synthesizer_count == 2
    assert plan_auto.dispatches.selector_dispatch is True
    assert plan_auto.nn_plan.max_records == 34
    preview_auto = sb.format_plan_preview(plan_auto)
    assert "Synthesizers opus, sol" in preview_auto
    assert "gem (blind selector)" in preview_auto

    resolved_human = sc.resolve_synth_config(
        repo_root=repo,
        with_participants=[
            "opus=opus-high:opus55high",
            "gem=agy-gem:gemini38flashhigh",
            "sol=sol-med:gpt61solmedium",
        ],
        synthesizers="opus,sol",
        selection_mode="human",
        prefs_path=cfg_dir / "synth-preferences.json",
        profiles_path=profiles_path,
        oc_catalog_probe=lambda: ("anthropic/claude-opus-5.5", "openai/gpt-6.1-sol"),
        agy_catalog_probe=lambda: ("gemini-3.8-flash-high",),
        host_capability_checker=_ok_ro_checker,
    )
    plan_human = sb.build_synth_plan(
        resolved_human,
        set_id="multiset",
        slug="multi-synth",
        date_str="20261224",
        repo_root=repo,
        opencode_limits_probe=lambda _m: sb.DiscoveredLimits(None, None, "fallback"),
    )
    assert plan_human.dispatches.quality_dispatches == 30
    assert plan_human.dispatches.worst_case_dispatches == 90
    assert plan_human.dispatches.minimum_dispatches == 7
    assert plan_human.dispatches.selector_dispatch is False
    assert plan_human.nn_plan.max_records == 34
    preview_human = sb.format_plan_preview(plan_human)
    assert "Synthesizers opus, sol" in preview_human
    assert "human (aw synth decide)" in preview_human
