"""Behavioral tests for ``aw synth`` CLI subcommands, aw.agent/v1 protocol, epilogs, and completion.

Validates IPD ``12boz-zix68`` (Set ``awsynth`` Order 12) and specification ``37jip-mej96``
requirements R-09, R-19a, R-88, R-100, R-101, R-102, R-103, R-104 (AC-53, AC-59, AC-107).
All tests exercise the real CLI parser, dispatchers, and engine/state paths without static
source inspection (P16).
"""

from __future__ import annotations

import atexit
import contextlib
import io
import json
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

from agent_workflows import (
    agent_schema,
    cli,
    command_surface,
    completion,
    runner_shared,
    synth_cli,
    synth_config,
    synth_engine,
    synth_finalize,
    synth_state,
    term as term_mod,
)

# Per-test @pytest.mark.core on 3 fast in-process invariants (driving all 19 synth leaves,
# declarations/epilogs, and <50ms dynamic completion with zero git subprocesses) per AGENTS.md
# Core-Tier Marker Authoring so synth_cli retains strong core coverage, leaf_probe stays 100%,
# and bare `python3 -m pytest` stays strictly under the 30.00s core-tier wall-time budget.
# Remaining git-backed round-trip/protocol/latency tests run in targeted pytest and thorough tier.

_ANSI_RE_STR = "\x1b["

_EXPECTED_SYNTH_LEAVES = frozenset(
    {
        "synth spec",
        "synth research",
        "synth import",
        "synth status",
        "synth list",
        "synth findings",
        "synth resume",
        "synth accept",
        "synth reject",
        "synth decide",
        "synth cancel",
        "synth finalize",
        "synth config show",
        "synth config init",
        "synth config set",
        "synth config unset",
        "synth config roster set",
        "synth config roster rm",
        "synth prune",
    }
)


# --------------------------------------------------------------------------------------
# Test fixture helpers
# --------------------------------------------------------------------------------------


_TEMPLATE_REPO: Optional[Path] = None


def _get_template_git_repo() -> Path:
    """Create one reusable committed fixture git repository per worker process."""
    global _TEMPLATE_REPO
    if _TEMPLATE_REPO is not None and _TEMPLATE_REPO.is_dir():
        return _TEMPLATE_REPO
    base = Path(tempfile.mkdtemp(prefix="aw_synth_cli_tpl_"))
    atexit.register(shutil.rmtree, base, True)
    repo = base / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    for subdir in (
        ".aw/records/research/active",
        ".aw/records/research/reference",
        ".aw/records/research/archive",
        ".aw/records/specs/draft",
        ".aw/records/specs/to-review",
        ".aw/records/specs/parked",
        ".aw/records/specs/superseded",
        ".aw/records/meta",
        ".aw/config",
        ".aw/state",
    ):
        (repo / subdir).mkdir(parents=True, exist_ok=True)
    (repo / ".aw/config/project.json").write_text(
        json.dumps({"schema_version": 1, "records_backend": "repository"}) + "\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text("# Fixture Repo\n", encoding="utf-8")

    env = {"GIT_CONFIG_NOSYSTEM": "1"}
    subprocess.run(
        ["git", "init", "-b", "main"],
        cwd=repo,
        check=True,
        capture_output=True,
        env=env,
    )
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "add", "README.md", ".aw/config/project.json"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-m", "init fixture"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    _TEMPLATE_REPO = repo
    return repo


def _init_git_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    repo = tmp_path / "repo"
    shutil.copytree(_get_template_git_repo(), repo)

    cfg_root = tmp_path / "xdg_config"
    cfg_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg_root))
    monkeypatch.delenv("AW_HOME", raising=False)
    monkeypatch.chdir(repo)
    return repo


def _write_profiles(tmp_path: Path) -> Path:
    cfg_dir = tmp_path / "xdg_config" / "agent-workflows"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    prof_path = cfg_dir / "runner-profiles.json"
    doc = {
        "schema_version": 2,
        "profiles": {
            "opus-high": {
                "runner": "oc",
                "model": "anthropic/claude-opus-5-5",
                "variant": "high",
            },
            "sol-med": {
                "runner": "oc",
                "model": "openai/gpt-6.1-sol",
                "variant": "medium",
            },
            "agy-gem": {
                "runner": "agy",
                "model": "gemini-3.8-flash-high",
                "variant": "high",
            },
        },
    }
    prof_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return prof_path


def _patch_synth_catalog_probes(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub external CLI catalog/limit probes so tests stay deterministic and fast."""

    def _fake_catalog(runner_name: str, **_kwargs: Any) -> Tuple[str, ...]:
        if runner_name == "oc":
            return ("anthropic/claude-opus-5-5", "openai/gpt-6.1-sol")
        if runner_name == "agy":
            return ("gemini-3.8-flash-high",)
        return ()

    monkeypatch.setattr(synth_config, "discover_runner_catalog", _fake_catalog)

    from agent_workflows import synth_budget

    def _fake_limits(*_args: Any, **_kwargs: Any) -> synth_budget.DiscoveredLimits:
        return synth_budget.DiscoveredLimits(
            input_tokens=128000,
            output_tokens=16000,
            source="discovered",
        )

    monkeypatch.setattr(synth_budget, "discover_participant_limits", _fake_limits)


def _run_aw(
    argv: List[str],
    *,
    cwd: Optional[Path] = None,
) -> Tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    prev_cwd = Path.cwd()
    if cwd is not None:
        import os

        os.chdir(cwd)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 2
    finally:
        if cwd is not None:
            import os

            os.chdir(prev_cwd)
    return rc, out.getvalue(), err.getvalue()


def _parse_single_agent_line(stdout: str) -> Dict[str, Any]:
    lines = [ln for ln in stdout.splitlines() if ln.strip()]
    assert (
        len(lines) == 1
    ), f"expected exactly 1 JSONL line on stdout, got {len(lines)}: {stdout!r}"
    assert _ANSI_RE_STR not in stdout, f"ANSI escape found in agent stdout: {stdout!r}"
    assert "/home/" not in stdout, f"/home/ path leaked in agent stdout: {stdout!r}"
    rec = json.loads(lines[0])
    assert isinstance(rec, dict)
    errs = agent_schema.validate_agent_record(rec)
    assert errs == [], f"invalid aw.agent/v1 record: {errs}\nrec={rec}"
    return rec


# --------------------------------------------------------------------------------------
# 1. Grammar, command declarations, epilogs (AC-107, R-104, V-02)
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_synth_help_grammar_declarations_and_cross_noun_epilogs() -> None:
    """AC-107 / R-104: all 19 leaves declared, zero undeclared, cross-noun epilogs exact."""
    parser = cli._build_parser()
    leaves = command_surface.discover_parser_leaves(parser)
    assert _EXPECTED_SYNTH_LEAVES <= leaves
    assert command_surface.find_undeclared_leaves(parser) == set()

    # Every synth declaration has exit_contract subset of (0, 1, 2) containing 0 and 2
    for leaf in sorted(_EXPECTED_SYNTH_LEAVES):
        decl = command_surface.get_declaration(leaf)
        assert decl is not None, f"missing CommandDeclaration for {leaf}"
        assert set(decl.exit_contract) <= {0, 1, 2}
        assert 0 in decl.exit_contract and 2 in decl.exit_contract

    # aw synth --help lists every top-level verb; nested config/roster list their subverbs
    rc, out, _ = _run_aw(["synth", "--help"])
    assert rc == 0
    for verb in (
        "spec",
        "research",
        "import",
        "status",
        "list",
        "findings",
        "resume",
        "accept",
        "reject",
        "decide",
        "cancel",
        "finalize",
        "config",
        "prune",
    ):
        assert verb in out, f"missing {verb!r} in aw synth --help"

    rc_cfg, out_cfg, _ = _run_aw(["synth", "config", "--help"])
    assert rc_cfg == 0
    for sub in ("show", "init", "set", "unset", "roster"):
        assert sub in out_cfg

    rc_ros, out_ros, _ = _run_aw(["synth", "config", "roster", "--help"])
    assert rc_ros == 0
    for sub in ("set", "rm"):
        assert sub in out_ros

    # Every leaf --help carries EXAMPLES, SAFETY & DEFAULTS, and OUTPUT & EXITS
    for leaf in sorted(_EXPECTED_SYNTH_LEAVES):
        out_l_buf = io.StringIO()
        err_l_buf = io.StringIO()
        with contextlib.redirect_stdout(out_l_buf), contextlib.redirect_stderr(
            err_l_buf
        ):
            try:
                parser.parse_args([*leaf.split(), "--help"])
            except SystemExit as exc:
                assert exc.code == 0, f"{leaf} --help exited {exc.code}"
        out_l = out_l_buf.getvalue()
        for heading in ("EXAMPLES", "SAFETY & DEFAULTS", "OUTPUT & EXITS"):
            assert heading in out_l, f"{leaf} --help missing {heading}"

    # Cross-noun epilogs on specs, research, and run (AC-107)
    expected_epilog = "Multi-model drafting: aw synth spec|research --help"
    for noun in ("specs", "research", "run"):
        rc_n, out_n, _ = _run_aw([noun, "--help"])
        assert rc_n == 0
        assert expected_epilog in out_n, f"aw {noun} --help missing cross-noun epilog"


# --------------------------------------------------------------------------------------
# 2. aw.agent/v1 protocol, outcomes, redaction, --fields, --json, --progress jsonl (AC-53)
# --------------------------------------------------------------------------------------


def test_agent_protocol_outcomes_fields_json_progress_and_empty_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-53 / R-88 / R-100..R-103: single redacted result/error, outcome mapping, --fields, --json, --progress jsonl."""
    repo = _init_git_repo(tmp_path, monkeypatch)
    _write_profiles(tmp_path)
    _patch_synth_catalog_probes(monkeypatch)

    brief = repo / "brief.md"
    brief.write_text(
        "# Retry Policy\n\n## Objectives\n- Bound retries safely.\n\n## Acceptance\n- Cap retries at 3.\n",
        encoding="utf-8",
    )

    # Empty-state read leaves: list (0), status (2), config show (0)
    rc_list, out_list, _ = _run_aw(["synth", "list", "--agent"], cwd=repo)
    assert rc_list == 0
    rec_list = _parse_single_agent_line(out_list)
    assert rec_list["kind"] == "result"
    assert rec_list["outcome"] == "ok"
    assert rec_list["exit"] == 0
    assert rec_list["next"] and rec_list["next_actions"]

    rc_st_empty, out_st_empty, _ = _run_aw(["synth", "status", "--agent"], cwd=repo)
    assert rc_st_empty == 2
    rec_st_empty = _parse_single_agent_line(out_st_empty)
    assert rec_st_empty["kind"] == "error"
    assert rec_st_empty["outcome"] == "cannot-run"
    assert rec_st_empty["complete"] is False
    assert rec_st_empty["exit"] == 2
    assert rec_st_empty["next"] and rec_st_empty["next_actions"]

    rc_cfg, out_cfg, _ = _run_aw(["synth", "config", "show", "--agent"], cwd=repo)
    assert rc_cfg == 0
    rec_cfg = _parse_single_agent_line(out_cfg)
    assert rec_cfg["kind"] == "result"
    assert rec_cfg["outcome"] == "ok"
    assert rec_cfg["data"]["preferences_present"] is False
    assert str(tmp_path) not in out_cfg

    # Preview: applied=False, outcome=preview, complete=False, verified=True, exit=0
    rc_prev, out_prev, _ = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            "--set",
            "retrypol",
            "--with",
            "opus=opus-high:opus55high",
            "--mode",
            "quick",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_prev == 0
    rec_prev = _parse_single_agent_line(out_prev)
    assert rec_prev["kind"] == "result"
    assert rec_prev["outcome"] == "preview"
    assert rec_prev["applied"] is False
    assert rec_prev["verified"] is True
    assert rec_prev["complete"] is False
    assert rec_prev["exit"] == 0
    assert rec_prev["next"] and "--apply" in rec_prev["next"]
    assert rec_prev["next_actions"]

    # --fields projection keeps mandatory envelope fields and selected keys
    rc_fld, out_fld, _ = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            "--set",
            "retrypol",
            "--with",
            "opus=opus-high:opus55high",
            "--mode",
            "quick",
            "--agent",
            "--fields",
            "set_id,state",
        ],
        cwd=repo,
    )
    assert rc_fld == 0
    rec_fld = _parse_single_agent_line(out_fld)
    assert rec_fld["set_id"] == "retrypol"
    assert "data" not in rec_fld
    assert "next" in rec_fld

    # --json emits valid pretty-printed JSON
    rc_js, out_js, _ = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            "--set",
            "retrypol",
            "--with",
            "opus=opus-high:opus55high",
            "--mode",
            "quick",
            "--json",
        ],
        cwd=repo,
    )
    assert rc_js == 0
    js_obj = json.loads(out_js)
    assert js_obj["outcome"] == "preview"
    assert js_obj["applied"] is False

    # Refusal: --synthesizers with a single participant and no incumbent -> synthesizers-requires-multiple-sources
    rc_syn, out_syn, _ = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            "--with",
            "opus=opus-high:opus55high",
            "--synthesizers",
            "opus,sol",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_syn == 2
    rec_syn = _parse_single_agent_line(out_syn)
    assert rec_syn["kind"] == "error"
    assert rec_syn["outcome"] == "cannot-run"
    assert rec_syn["code"] == "synthesizers-requires-multiple-sources"
    assert rec_syn["complete"] is False

    # Capped run + --progress jsonl emits valid item JSONL on stderr and single result on stdout
    def _fake_capped_start(repo_root: Path, **kwargs: Any) -> synth_engine.EngineResult:
        pfn = kwargs.get("progress_fn")
        if callable(pfn):
            pfn(
                {
                    "run": "run-20261222T070000Z-10001",
                    "stage": "generate",
                    "doc": "m8kd4s",
                    "participant": "opus",
                    "event": "finished",
                }
            )
            pfn(
                {
                    "run": "run-20261222T070000Z-10001",
                    "stage": "synth-refine",
                    "doc": "m8kd4s",
                    "participant": "opus",
                    "event": "capped-open",
                }
            )
        return synth_engine.EngineResult(
            cmd="synth spec",
            exit_code=1,
            outcome="partial",
            state="capped",
            reason="max-dispatches",
            applied=True,
            verified=True,
            complete=False,
            run_id="run-20261222T070000Z-10001",
            set_id="retrypol",
            next="aw synth findings run-20261222T070000Z-10001 --open",
            next_actions=(
                "aw synth findings run-20261222T070000Z-10001 --open",
                "aw synth cancel run-20261222T070000Z-10001 --reason cap --apply",
            ),
            warnings=(),
            message="Capped at max-dispatches (10/10).",
            data={
                "dispatches": {"used": 10, "limit": 10},
                "loops": [
                    {"doc": "m8kd4s", "outcome": "capped-open", "open_material": 1}
                ],
            },
        )

    monkeypatch.setattr(synth_engine, "run_start", _fake_capped_start)
    rc_cap, out_cap, err_cap = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            "--with",
            "opus=opus-high:opus55high",
            "--max-dispatches",
            "10",
            "--progress",
            "jsonl",
            "--agent",
            "--apply",
        ],
        cwd=repo,
    )
    assert rc_cap == 1
    rec_cap = _parse_single_agent_line(out_cap)
    assert rec_cap["kind"] == "result"
    assert rec_cap["outcome"] == "partial"
    assert rec_cap["complete"] is False
    assert rec_cap["exit"] == 1
    assert rec_cap["state"] == "capped"
    assert rec_cap["loops"][0]["outcome"] == "capped-open"
    assert rec_cap["dispatches"] == {"used": 10, "limit": 10}
    assert rec_cap["next"] and len(rec_cap["next_actions"]) == 2

    # Stderr carries validated aw.agent/v1 item records
    err_lines = [ln for ln in err_cap.splitlines() if ln.strip()]
    assert len(err_lines) == 2
    for ln in err_lines:
        item = json.loads(ln)
        assert agent_schema.validate_agent_record(item) == []
        assert item["kind"] == "item"
        assert item["schema"] == "aw.agent/v1"
        assert item["cmd"] == "synth spec"
        for field_name in ("run", "stage", "doc", "participant", "event"):
            assert field_name in item

    # Ready-to-finalize with limitations -> findings, exit 1; finalized-clean -> ok, exit 0
    def _fake_rtf_warn(repo_root: Path, **kwargs: Any) -> synth_engine.EngineResult:
        return synth_engine.EngineResult(
            cmd="synth spec",
            exit_code=1,
            outcome="findings",
            state="ready-to-finalize",
            applied=True,
            verified=True,
            complete=True,
            run_id="run-20261222T070000Z-10002",
            set_id="retrypol",
            next="aw synth finalize run-20261222T070000Z-10002 --apply",
            next_actions=("aw synth finalize run-20261222T070000Z-10002 --apply",),
            warnings=("fixes-unverified",),
            message="Ready with 1 limitation.",
            data={"soft_limitations": ["fixes-unverified"]},
        )

    monkeypatch.setattr(synth_engine, "run_start", _fake_rtf_warn)
    rc_rtf, out_rtf, _ = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            "--with",
            "opus=opus-high:opus55high",
            "--agent",
            "--apply",
        ],
        cwd=repo,
    )
    assert rc_rtf == 1
    rec_rtf = _parse_single_agent_line(out_rtf)
    assert rec_rtf["outcome"] == "findings"
    assert rec_rtf["verified"] is True
    assert rec_rtf["complete"] is True
    assert rec_rtf["exit"] == 1

    def _fake_fin_clean(*_args: Any, **_kwargs: Any) -> synth_engine.EngineResult:
        return synth_engine.EngineResult(
            cmd="synth finalize",
            exit_code=0,
            outcome="ok",
            state="finalized-clean",
            applied=True,
            verified=True,
            complete=True,
            run_id="run-20261222T070000Z-10002",
            set_id="retrypol",
            next="/aw-spec-review m8kd4s",
            next_actions=("/aw-spec-review m8kd4s",),
            message="Finalized cleanly.",
            data={"auto_advance": "multi-model"},
        )

    monkeypatch.setattr(synth_finalize, "run_finalize", _fake_fin_clean)
    rc_fin, out_fin, _ = _run_aw(
        ["synth", "finalize", "last", "--apply", "--agent"], cwd=repo
    )
    assert rc_fin == 0
    rec_fin = _parse_single_agent_line(out_fin)
    assert rec_fin["outcome"] == "ok"
    assert rec_fin["state"] == "finalized-clean"
    assert rec_fin["verified"] is True
    assert rec_fin["complete"] is True
    assert rec_fin["exit"] == 0
    assert rec_fin["next"] == "/aw-spec-review m8kd4s"
    assert rec_fin["next_actions"] == ["/aw-spec-review m8kd4s"]
    rendered_fin = synth_cli.render_human_record(
        rec_fin, term=term_mod.Term(color=False)
    )
    assert "Next  /aw-spec-review m8kd4s" in rendered_fin
    rc_fin_human, out_fin_human, _ = _run_aw(
        ["synth", "finalize", "last", "--apply", "--no-color"], cwd=repo
    )
    assert rc_fin_human == 0
    assert "Next  /aw-spec-review m8kd4s" in out_fin_human

    # Reused run-family error code (e.g. exit 5) maps to exit 2 and preserves data.engine_exit
    def _fake_run_family_err(*_args: Any, **_kwargs: Any) -> synth_engine.EngineResult:
        raise synth_engine.SynthEngineError(
            "run-family-failure",
            "host runner failed with exit 5",
            exit_code=5,
        )

    monkeypatch.setattr(synth_engine, "run_start", _fake_run_family_err)
    rc_rf, out_rf, _ = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            "--with",
            "opus=opus-high:opus55high",
            "--agent",
            "--apply",
        ],
        cwd=repo,
    )
    assert rc_rf == 2
    rec_rf = _parse_single_agent_line(out_rf)
    assert rec_rf["kind"] == "error"
    assert rec_rf["outcome"] == "cannot-run"
    assert rec_rf["exit"] == 2
    assert rec_rf["data"]["engine_exit"] == 5


# --------------------------------------------------------------------------------------
# 3. Dual-mode import, triple-mode decide, brief sources, TTY W > 40 guard (V-01(b))
# --------------------------------------------------------------------------------------


def test_dual_mode_import_triple_mode_decide_and_brief_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R-01 / R-06 / R-06a / R-46 / R-86a: brief sources, dual import, triple decide validation."""
    repo = _init_git_repo(tmp_path, monkeypatch)
    _write_profiles(tmp_path)
    _patch_synth_catalog_probes(monkeypatch)

    brief = repo / "brief.md"
    brief.write_text("# Brief\n\n## Objectives\n- Ship clean CLI.\n", encoding="utf-8")
    cand = repo / "cand.md"
    cand.write_text("# Candidate A\n\n## Objectives\n- Clean CLI.\n", encoding="utf-8")

    # --brief-text works without positional <brief>
    rc_bt, out_bt, _ = _run_aw(
        [
            "synth",
            "spec",
            "--brief-text",
            "Design clean retry policy",
            "--with",
            "opus=opus-high:opus55high",
            "--mode",
            "quick",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_bt == 0
    assert _parse_single_agent_line(out_bt)["outcome"] == "preview"

    # Both positional <brief> and --brief-text -> exit 2 brief-source-ambiguous
    rc_amb, out_amb, _ = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            "--brief-text",
            "extra",
            "--with",
            "opus=opus-high:opus55high",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_amb == 2
    assert _parse_single_agent_line(out_amb)["code"] == "brief-source-ambiguous"

    # Neither -> exit 2 brief-missing
    rc_miss, out_miss, _ = _run_aw(
        ["synth", "spec", "--with", "opus=opus-high:opus55high", "--agent"],
        cwd=repo,
    )
    assert rc_miss == 2
    assert _parse_single_agent_line(out_miss)["code"] == "brief-missing"

    # Dual-mode import refusals: missing, ambiguous, incomplete returns
    rc_im0, out_im0, _ = _run_aw(["synth", "import", "--agent"], cwd=repo)
    assert rc_im0 == 2
    assert _parse_single_agent_line(out_im0)["code"] == "import-mode-missing"

    rc_im_amb, out_im_amb, _ = _run_aw(
        [
            "synth",
            "import",
            "last",
            "--returns",
            "ret.json",
            "--kind",
            "spec",
            "--brief",
            "brief.md",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_im_amb == 2
    assert _parse_single_agent_line(out_im_amb)["code"] == "import-mode-ambiguous"

    rc_im_inc, out_im_inc, _ = _run_aw(["synth", "import", "last", "--agent"], cwd=repo)
    assert rc_im_inc == 2
    assert _parse_single_agent_line(out_im_inc)["code"] == "import-mode-invalid"

    # Valid candidates preview
    rc_im_ok, out_im_ok, _ = _run_aw(
        [
            "synth",
            "import",
            "--kind",
            "spec",
            "--brief",
            "brief.md",
            "--candidate",
            "a=cand.md",
            "--with",
            "opus=opus-high:opus55high",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_im_ok == 0
    assert _parse_single_agent_line(out_im_ok)["outcome"] == "preview"

    # Valid returns dispatch
    seen_returns: List[Tuple[str, str, bool]] = []

    def _fake_import_returns(
        repo_root: Path, run_sel: str, manifest_path: Any, *, apply: bool = False
    ) -> synth_engine.EngineResult:
        seen_returns.append((run_sel, str(manifest_path), apply))
        return synth_engine.EngineResult(
            cmd="synth import",
            exit_code=0,
            outcome="ok" if apply else "preview",
            state="prepared",
            applied=apply,
            verified=True,
            complete=apply,
            run_id=run_sel,
            next=f"aw synth resume {run_sel} --apply",
            next_actions=(f"aw synth resume {run_sel} --apply",),
            message="Adopted returns.",
        )

    monkeypatch.setattr(synth_engine, "run_import_returns", _fake_import_returns)
    rc_ret, out_ret, _ = _run_aw(
        [
            "synth",
            "import",
            "run-20261222T070000Z-10001",
            "--returns",
            "ret.json",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_ret == 0
    assert seen_returns == [("run-20261222T070000Z-10001", "ret.json", True)]

    # Triple-mode decide: 0 modes and >1 modes exit 2 invalid-decide-mode
    rc_d0, out_d0, _ = _run_aw(["synth", "decide", "last", "X-1", "--agent"], cwd=repo)
    assert rc_d0 == 2
    assert _parse_single_agent_line(out_d0)["code"] == "invalid-decide-mode"

    rc_d2, out_d2, _ = _run_aw(
        [
            "synth",
            "decide",
            "last",
            "X-1",
            "--choose",
            "a",
            "--abandon-attempt",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_d2 == 2
    assert _parse_single_agent_line(out_d2)["code"] == "invalid-decide-mode"

    # Each valid decide mode dispatches cleanly
    seen_decides: List[Dict[str, Any]] = []

    def _fake_decide(
        repo_root: Path, run_sel: str, target_id: str, **kw: Any
    ) -> synth_engine.EngineResult:
        seen_decides.append({"run": run_sel, "target": target_id, **kw})
        return synth_engine.EngineResult(
            cmd="synth decide",
            exit_code=0,
            outcome="ok",
            state="waiting-for-human",
            applied=True,
            verified=True,
            complete=True,
            run_id=run_sel,
            next=f"aw synth resume {run_sel} --apply",
            next_actions=(f"aw synth resume {run_sel} --apply",),
            message="Decision recorded.",
        )

    monkeypatch.setattr(synth_engine, "run_decide", _fake_decide)
    assert _run_aw(
        [
            "synth",
            "decide",
            "last",
            "X-2",
            "--choose",
            "recommendation",
            "--message",
            "ok",
            "--by-human",
            "--agent",
        ],
        cwd=repo,
    )[0] in (0, 1)
    assert _run_aw(
        [
            "synth",
            "decide",
            "last",
            "d003",
            "--recover-result",
            "out.json",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )[0] in (0, 1)
    assert _run_aw(
        [
            "synth",
            "decide",
            "last",
            "d003",
            "--abandon-attempt",
            "--reason",
            "ended",
            "--by-human",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )[0] in (0, 1)
    assert [d["choose"] for d in seen_decides] == ["recommendation", None, None]
    assert [d["recover_result"] for d in seen_decides] == [None, "out.json", None]
    assert [d["abandon_attempt"] for d in seen_decides] == [False, False, True]


def test_tty_high_dispatch_confirmation_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Section 8.3: TTY start with --apply and W > 40 prompts [y/N]; declining creates no run; flags skip."""
    repo = _init_git_repo(tmp_path, monkeypatch)
    _write_profiles(tmp_path)
    _patch_synth_catalog_probes(monkeypatch)

    brief = repo / "brief.md"
    brief.write_text(
        "# High W Spec\n\n## Objectives\n- Test TTY guard.\n", encoding="utf-8"
    )

    started_calls: List[bool] = []

    def _fake_start(repo_root: Path, **kwargs: Any) -> synth_engine.EngineResult:
        started_calls.append(bool(kwargs.get("apply")))
        return synth_engine.EngineResult(
            cmd="synth spec",
            exit_code=0,
            outcome="ok",
            state="ready-to-finalize",
            applied=True,
            verified=True,
            complete=True,
            run_id="run-20261222T070100Z-20001",
            set_id="highw",
            next="aw synth finalize run-20261222T070100Z-20001 --apply",
            next_actions=("aw synth finalize run-20261222T070100Z-20001 --apply",),
            message="Started.",
        )

    monkeypatch.setattr(synth_engine, "run_start", _fake_start)

    base_args = [
        "synth",
        "spec",
        "brief.md",
        "--set",
        "highw",
        "--mode",
        "thorough",
        "--with",
        "opus=opus-high:opus55high",
        "--with",
        "sol=sol-med:gpt61solmedium",
        "--with",
        "gem=agy-gem:gemini38flashhigh",
        "--apply",
    ]

    # Interactive TTY declining "n": prompts with W=87, exits 1, creates NO run, calls run_start 0 times
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("AW_NONINTERACTIVE", raising=False)

    class _TtyStringIO(io.StringIO):
        def isatty(self) -> bool:
            return True

    def _run_aw_tty(argv: List[str], stdin_text: str) -> Tuple[int, str, str]:
        out = _TtyStringIO()
        err = _TtyStringIO()
        monkeypatch.setattr(sys, "stdin", _TtyStringIO(stdin_text))
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 2
        return rc, out.getvalue(), err.getvalue()

    rc_no, _, err_no = _run_aw_tty(base_args, "n\n")
    assert rc_no == 1
    assert "Start run with up to 87 dispatches? [y/N]" in err_no
    assert started_calls == []
    assert synth_state.list_synth_runs(repo) == []

    # Interactive TTY accepting "y": prompts and starts
    rc_y, _, err_y = _run_aw_tty(base_args, "y\n")
    assert rc_y == 0
    assert "Start run with up to 87 dispatches? [y/N]" in err_y
    assert len(started_calls) == 1

    # --yes skips prompt
    rc_yes, _, err_yes = _run_aw_tty([*base_args, "--yes"], "n\n")
    assert rc_yes == 0
    assert "Start run with up to" not in err_yes
    assert len(started_calls) == 2

    # --no-interactive skips prompt
    rc_ni, _, err_ni = _run_aw_tty([*base_args, "--no-interactive"], "n\n")
    assert rc_ni == 0
    assert "Start run with up to" not in err_ni
    assert len(started_calls) == 3

    # --agent skips prompt
    rc_ag, out_ag, err_ag = _run_aw_tty([*base_args, "--agent"], "n\n")
    assert rc_ag == 0
    assert "Start run with up to" not in err_ag
    assert _parse_single_agent_line(out_ag)["outcome"] == "ok"
    assert len(started_calls) == 4


# --------------------------------------------------------------------------------------
# 4. AC-59: status --explicit and status --export-config -> --config identical request_digest
# --------------------------------------------------------------------------------------


def test_status_explicit_and_export_config_reproduce_identical_request_digest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-59 / R-09 / R-19a / R-103: --explicit and --export-config -> --config yield identical request_digest."""
    repo = _init_git_repo(tmp_path, monkeypatch)
    _write_profiles(tmp_path)
    _patch_synth_catalog_probes(monkeypatch)

    brief = repo / "brief.md"
    brief.write_text(
        "# Cache Layer\n\n## Objectives\n- Add LRU cache.\n\n## Acceptance\n- Hit rate > 90%.\n",
        encoding="utf-8",
    )

    # Configure a named roster WITH participant budgets via CLI
    rc_rs, out_rs, _ = _run_aw(
        [
            "synth",
            "config",
            "roster",
            "set",
            "trio",
            "--participant",
            "opus=opus-high:opus55high",
            "--participant",
            "gem=agy-gem:gemini38flashhigh",
            "--budget",
            "gem:task_size=small",
            "--budget",
            "gem:max_input_tokens=60000",
            "--default",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_rs == 0
    rec_rs = _parse_single_agent_line(out_rs)
    assert rec_rs["applied"] is True

    # Run 1: concise --roster trio --prepare-only --apply
    rc1, out1, _ = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            "--set",
            "cachelyr",
            "--roster",
            "trio",
            "--prepare-only",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc1 == 1  # prepared -> partial, exit 1
    rec1 = _parse_single_agent_line(out1)
    assert rec1["state"] == "prepared"
    assert rec1["outcome"] == "partial"
    assert rec1["next"] and rec1["next_actions"]
    run1_id = rec1["run"]
    entry1 = synth_state.resolve_run_selector(repo, run1_id, mutating=False)
    doc1 = json.loads((entry1.run_dir / "run.json").read_text(encoding="utf-8"))
    digest1 = doc1["request_digest"]
    slug1 = doc1["slug"]

    # Capture `aw synth status <run1> --explicit` and `--export-config`
    rc_exp, out_exp, _ = _run_aw(["synth", "status", run1_id, "--explicit"], cwd=repo)
    assert rc_exp in (0, 1)
    explicit_cmd = out_exp.strip()
    assert explicit_cmd.startswith("aw synth spec ")
    assert "--budget gem:max_input_tokens=60000" in explicit_cmd

    rc_xc, out_xc, _ = _run_aw(
        ["synth", "status", run1_id, "--export-config"], cwd=repo
    )
    assert rc_xc in (0, 1)
    exported_cfg = json.loads(out_xc)
    gem_entry = next(p for p in exported_cfg["participants"] if p["label"] == "gem")
    assert gem_entry["budget"]["max_input_tokens"] == 60000
    assert gem_entry["budget"]["task_size"] == "small"

    # Cancel Run 1 so set 'cachelyr' can be frozen again cleanly
    rc_c1, out_c1, _ = _run_aw(
        [
            "synth",
            "cancel",
            run1_id,
            "--reason",
            "roundtrip-explicit",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_c1 in (0, 1)
    _parse_single_agent_line(out_c1)

    # Run 2: execute the --explicit command with --prepare-only --apply
    explicit_tokens = shlex.split(explicit_cmd)[1:]  # drop leading 'aw'
    if "--prepare-only" not in explicit_tokens:
        explicit_tokens.append("--prepare-only")
    explicit_tokens.append("--agent")
    rc2, out2, _ = _run_aw(explicit_tokens, cwd=repo)
    assert rc2 == 1
    rec2 = _parse_single_agent_line(out2)
    run2_id = rec2["run"]
    entry2 = synth_state.resolve_run_selector(repo, run2_id, mutating=False)
    doc2 = json.loads((entry2.run_dir / "run.json").read_text(encoding="utf-8"))
    assert doc2["request_digest"] == digest1

    # Cancel Run 2
    _run_aw(
        [
            "synth",
            "cancel",
            run2_id,
            "--reason",
            "roundtrip-export",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )

    # Run 3: feed exported config JSON to --config with --prepare-only --apply
    cfg_file = tmp_path / "frozen.json"
    cfg_file.write_text(out_xc, encoding="utf-8")
    rc3, out3, _ = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            "--set",
            "cachelyr",
            "--slug",
            slug1,
            "--config",
            str(cfg_file),
            "--prepare-only",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc3 == 1
    rec3 = _parse_single_agent_line(out3)
    run3_id = rec3["run"]
    entry3 = synth_state.resolve_run_selector(repo, run3_id, mutating=False)
    doc3 = json.loads((entry3.run_dir / "run.json").read_text(encoding="utf-8"))
    assert doc3["request_digest"] == digest1
    assert doc3["budgets"]["gem"]["max_input_tokens"] == 60000
    assert doc3["budgets"]["gem"]["task_size"] == "small"


# --------------------------------------------------------------------------------------
# 5. Performance (<300 ms status/list on 50 dispatches) and completion (<50 ms)
# --------------------------------------------------------------------------------------


def test_warm_cache_status_and_list_under_300ms_for_50_dispatches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Section 8.2 / V-01(c): warm-cache status and list complete under 300 ms for 50 dispatches."""
    repo = _init_git_repo(tmp_path, monkeypatch)
    run_id, run_dir = synth_state.create_run_dir(
        repo,
        set_id="perfset",
        kind="spec",
        state="ready-to-finalize",
    )
    brief_path = (
        repo
        / ".aw/records/research/active/20261222-perfset-00-11aaa-bbb22-perf.prompt.md"
    )
    brief_path.write_text("# Perf Brief\n", encoding="utf-8")
    comp = brief_path.parent / (brief_path.stem + ".companion")
    comp.mkdir(parents=True, exist_ok=True)
    dispatches_dir = run_dir / "dispatches"
    dispatches_dir.mkdir(parents=True, exist_ok=True)

    for i in range(1, 51):
        did = f"d{i:03d}"
        synth_state.append_event(
            run_dir,
            "dispatch-launched",
            {"dispatch_id": did, "stage": "generate", "participant": "opus"},
            run_id=run_id,
        )
        synth_state.append_event(
            run_dir,
            "dispatch-finished",
            {"dispatch_id": did, "stage": "generate", "participant": "opus"},
            run_id=run_id,
        )
        (dispatches_dir / f"{did}.json").write_text(
            json.dumps(
                {
                    "dispatch_id": did,
                    "stage": "generate",
                    "participant": "opus",
                    "exit_code": 0,
                    "timings": {
                        "queue_seconds": 0.1,
                        "dispatch_seconds": 1.0,
                        "validation_seconds": 0.05,
                    },
                    "metrics": {"cost_usd": 0.01},
                }
            ),
            encoding="utf-8",
        )

    synth_state.append_event(
        run_dir,
        "state-changed",
        {"to": "ready-to-finalize"},
        run_id=run_id,
    )
    (run_dir / "run.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "kind": "spec",
                "set_id": "perfset",
                "slug": "perf",
                "brief": {
                    "id6": "11aaa-bbb22",
                    "path": str(brief_path.relative_to(repo)),
                },
                "resolved_config": {
                    "kind": "spec",
                    "mode": "thorough",
                    "gates": "exceptions",
                    "max_dispatches": 60,
                    "participants": [
                        {
                            "label": "opus",
                            "profile": "opus-high",
                            "model": "opus55high",
                            "isolation": "enforced",
                        }
                    ],
                },
                "candidates": {
                    "opus": {"id6": "22ccc-ddd33", "failed": False, "rejected": False}
                },
                "loops": {},
                "conflicts": [],
            }
        ),
        encoding="utf-8",
    )

    # Warm pass
    rc_w, out_w, _ = _run_aw(["synth", "status", run_id, "--agent"], cwd=repo)
    assert rc_w == 0
    _parse_single_agent_line(out_w)
    _run_aw(["synth", "list", "--agent"], cwd=repo)

    # Measured warm-cache pass
    t0 = time.perf_counter()
    rc_st, out_st, _ = _run_aw(["synth", "status", run_id, "--agent"], cwd=repo)
    st_ms = (time.perf_counter() - t0) * 1000.0
    assert rc_st == 0
    rec_st = _parse_single_agent_line(out_st)
    assert rec_st["dispatches"]["used"] == 50
    assert st_ms < 300.0, f"aw synth status took {st_ms:.1f} ms (>= 300 ms target)"

    t1 = time.perf_counter()
    rc_ls, out_ls, _ = _run_aw(["synth", "list", "--agent"], cwd=repo)
    ls_ms = (time.perf_counter() - t1) * 1000.0
    assert rc_ls == 0
    assert _parse_single_agent_line(out_ls)["data"]["count"] == 1
    assert ls_ms < 300.0, f"aw synth list took {ls_ms:.1f} ms (>= 300 ms target)"


@pytest.mark.core
def test_dynamic_completion_active_synth_runs_only_within_50ms(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Section 3.6 / V-02: <run> completion lists active synth runs only within 50 ms."""
    repo = tmp_path / "repo"
    (repo / ".aw/state").mkdir(parents=True, exist_ok=True)
    (repo / ".aw/config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw/config/project.json").write_text(
        json.dumps({"schema_version": 1, "records_backend": "repository"}) + "\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(repo)

    active1, _ = synth_state.create_run_dir(
        repo,
        set_id="s1",
        kind="spec",
        run_id="run-20261222T070001Z-00001",
        state="prepared",
    )
    active2, _ = synth_state.create_run_dir(
        repo,
        set_id="s2",
        kind="research",
        run_id="run-20261222T070002Z-00002",
        state="waiting-for-human",
    )
    term1, _ = synth_state.create_run_dir(
        repo,
        set_id="s3",
        kind="spec",
        run_id="run-20261222T070003Z-00003",
        state="finalized-clean",
    )
    term2, _ = synth_state.create_run_dir(
        repo,
        set_id="s4",
        kind="spec",
        run_id="run-20261222T070004Z-00004",
        state="cancelled",
    )
    # Non-synth oc run directory
    non_synth = runner_shared.state_root(repo) / "run-20261222T070005Z-00005"
    non_synth.mkdir(parents=True, exist_ok=True)
    (non_synth / "state.json").write_text(
        json.dumps(
            {
                "run_id": non_synth.name,
                "driver": {"id": "oc"},
                "state": "running",
                "queue": [],
            }
        ),
        encoding="utf-8",
    )

    for verb in (
        "status",
        "findings",
        "resume",
        "accept",
        "reject",
        "decide",
        "cancel",
        "finalize",
        "import",
    ):
        t0 = time.perf_counter()
        cands = completion.complete_query(["aw", "synth", verb, ""], 3, repo_root=repo)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert cands == sorted(
            [active1, active2]
        ), f"unexpected candidates for {verb}: {cands}"
        assert term1 not in cands
        assert term2 not in cands
        assert non_synth.name not in cands
        assert (
            elapsed_ms < 50.0
        ), f"completion for synth {verb} took {elapsed_ms:.2f} ms (>= 50 ms)"

    # Prefix filtering works
    pref = completion.complete_query(
        ["aw", "synth", "status", "run-20261222T070002"], 3, repo_root=repo
    )
    assert pref == [active2]


# --------------------------------------------------------------------------------------
# 6. Remaining leaves coverage + accessible human output (E-01.4, leaf_probe)
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_config_lifecycle_leaves_and_accessible_human_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise all 19 synth leaves (driving 100% leaf_probe) plus accessible --no-color human rendering."""
    repo = tmp_path / "repo"
    for subdir in (".aw/config", ".aw/state", ".aw/records/research/active"):
        (repo / subdir).mkdir(parents=True, exist_ok=True)
    (repo / ".aw/config/project.json").write_text(
        json.dumps({"schema_version": 1, "records_backend": "repository"}) + "\n",
        encoding="utf-8",
    )
    cfg_root = tmp_path / "xdg_config"
    cfg_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg_root))
    monkeypatch.delenv("AW_HOME", raising=False)
    monkeypatch.chdir(repo)
    _write_profiles(tmp_path)
    _patch_synth_catalog_probes(monkeypatch)

    # config show + init preview/apply + set + unset + roster set + rm
    rc_sh, out_sh, _ = _run_aw(["synth", "config", "show", "--agent"], cwd=repo)
    assert rc_sh == 0
    _parse_single_agent_line(out_sh)

    rc_i0, out_i0, _ = _run_aw(["synth", "config", "init", "--agent"], cwd=repo)
    assert rc_i0 == 0
    assert _parse_single_agent_line(out_i0)["outcome"] == "preview"

    rc_i1, out_i1, _ = _run_aw(
        ["synth", "config", "init", "--apply", "--agent"], cwd=repo
    )
    assert rc_i1 == 0
    assert _parse_single_agent_line(out_i1)["applied"] is True

    rc_s, out_s, _ = _run_aw(
        ["synth", "config", "set", "mode", "quick", "--apply", "--agent"], cwd=repo
    )
    assert rc_s == 0
    assert _parse_single_agent_line(out_s)["applied"] is True

    rc_u, out_u, _ = _run_aw(
        ["synth", "config", "unset", "mode", "--apply", "--agent"], cwd=repo
    )
    assert rc_u == 0
    assert _parse_single_agent_line(out_u)["applied"] is True

    rc_rs, out_rs, _ = _run_aw(
        [
            "synth",
            "config",
            "roster",
            "set",
            "solo",
            "--participant",
            "opus=opus-high:opus55high",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_rs == 0
    assert _parse_single_agent_line(out_rs)["applied"] is True

    rc_rm, out_rm, _ = _run_aw(
        ["synth", "config", "roster", "rm", "solo", "--apply", "--agent"], cwd=repo
    )
    assert rc_rm == 0
    assert _parse_single_agent_line(out_rm)["applied"] is True

    # Human --no-color rendering (explicit state words, no ANSI) on list + empty status
    rc_lh, out_lh, _ = _run_aw(["synth", "list", "--no-color"], cwd=repo)
    assert rc_lh == 0
    assert _ANSI_RE_STR not in out_lh
    assert "OK" in out_lh.upper()
    assert "Next" in out_lh

    # Drive every remaining synth leaf through cli.main (ensures 100% leaf_probe coverage)
    for argv, expected_rc in (
        (["synth", "spec", "--agent"], 2),
        (["synth", "research", "--agent"], 2),
        (["synth", "import", "--agent"], 2),
        (["synth", "status", "--agent"], 2),
        (["synth", "list", "--agent"], 0),
        (["synth", "findings", "last", "--agent"], 2),
        (["synth", "resume", "last", "--agent"], 2),
        (["synth", "accept", "last", "11aaa-bbb22", "--agent"], 2),
        (["synth", "reject", "last", "11aaa-bbb22", "--reason", "bad", "--agent"], 2),
        (["synth", "decide", "last", "X-1", "--agent"], 2),
        (["synth", "cancel", "last", "--agent"], 2),
        (["synth", "finalize", "last", "--agent"], 2),
        (["synth", "prune", "--agent"], 1),
    ):
        rc_x, out_x, _ = _run_aw(argv, cwd=repo)
        assert (
            rc_x == expected_rc
        ), f"{argv} exited {rc_x}, expected {expected_rc}: {out_x}"
        rec_x = _parse_single_agent_line(out_x)
        assert rec_x["exit"] == expected_rc


# --------------------------------------------------------------------------------------
# 7. Multi-synthesizer CLI flags, selection decide, import parity, and refusals (20pox-cox59)
# --------------------------------------------------------------------------------------


def test_multisyn_cli_flags_help_preview_import_decide_and_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03.1: --synthesizers, --selection-mode, --role select, decide selection, import parity, refusals, human render."""
    repo = _init_git_repo(tmp_path, monkeypatch)
    _write_profiles(tmp_path)
    _patch_synth_catalog_probes(monkeypatch)

    brief = repo / "brief.md"
    brief.write_text(
        "# Multi-Synth Spec\n\n## Objectives\n- Support alternative syntheses.\n",
        encoding="utf-8",
    )
    q_brief = repo / "questions.md"
    q_brief.write_text(
        "# Multi-Synth Research\n\n## Questions\n- Which cache eviction policy fits best?\n",
        encoding="utf-8",
    )
    cand_a = repo / "cand_a.md"
    cand_a.write_text(
        "# Candidate A\n\n## Overview\n- R-01: Proposal A.\n", encoding="utf-8"
    )
    cand_b = repo / "cand_b.md"
    cand_b.write_text(
        "# Candidate B\n\n## Overview\n- R-02: Proposal B.\n", encoding="utf-8"
    )

    # 1. Help text on spec, research, import, decide has zero em/en dashes and documents all flags
    for verb in ("spec", "research", "import"):
        rc_h, out_h, _ = _run_aw(["synth", verb, "--help"], cwd=repo)
        assert rc_h == 0, out_h
        assert "\u2014" not in out_h and "\u2013" not in out_h
        assert "--synthesizers" in out_h
        assert "--selection-mode" in out_h
        assert "{auto,human}" in out_h
        assert "select" in out_h
        assert "deferred-feature" not in out_h

    rc_dh, out_dh, _ = _run_aw(["synth", "decide", "--help"], cwd=repo)
    assert rc_dh == 0, out_dh
    assert "\u2014" not in out_dh and "\u2013" not in out_dh
    assert "CONFLICT-ID|selection|DID" in out_dh
    assert "<alt-id6|label|S-A|recommendation>" in out_dh
    assert "aw synth decide last selection --choose" in out_dh

    trio_with = [
        "--with",
        "opus=opus-high:opus55high",
        "--with",
        "sol=sol-med:gpt61solmedium",
        "--with",
        "gem=agy-gem:gemini38flashhigh",
    ]

    # 2. Preview: --synthesizers opus,sol --selection-mode auto --role select=gem (--agent and human)
    rc_pa, out_pa, _ = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            "--set",
            "msauto",
            *trio_with,
            "--synthesizers",
            "opus,sol",
            "--selection-mode",
            "auto",
            "--role",
            "select=gem",
            "--mode",
            "quick",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_pa == 0, out_pa
    rec_pa = _parse_single_agent_line(out_pa)
    assert rec_pa["outcome"] == "preview"
    cfg_pa = rec_pa["data"]["plan"]["config"]
    assert cfg_pa["synthesizers"] == ["opus", "sol"]
    assert cfg_pa["selection_mode"] == "auto"
    assert cfg_pa["roles"]["select"] == "gem"

    rc_pah, out_pah, _ = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            "--set",
            "msauto",
            *trio_with,
            "--synthesizers",
            "opus,sol",
            "--selection-mode",
            "auto",
            "--role",
            "select=gem",
            "--mode",
            "quick",
            "--no-color",
        ],
        cwd=repo,
    )
    assert rc_pah == 0, out_pah
    assert "Synthesizers opus, sol" in out_pah
    assert "selector gem (blind selector)" in out_pah

    # Preview with --selection-mode human on research
    rc_ph, out_ph, _ = _run_aw(
        [
            "synth",
            "research",
            "questions.md",
            "--set",
            "mshuman",
            *trio_with,
            "--synthesizers",
            "opus,sol",
            "--selection-mode",
            "human",
            "--mode",
            "quick",
            "--no-color",
        ],
        cwd=repo,
    )
    assert rc_ph == 0, out_ph
    assert "Synthesizers opus, sol" in out_ph
    assert "selector human (aw synth decide)" in out_ph

    # 3. Candidate import accepts --synthesizers and --selection-mode (no deferred-feature refusal)
    rc_imp, out_imp, _ = _run_aw(
        [
            "synth",
            "import",
            "--kind",
            "spec",
            "--brief",
            "brief.md",
            "--candidate",
            "opus=cand_a.md",
            "--candidate",
            "sol=cand_b.md",
            "--set",
            "msimp",
            *trio_with,
            "--synthesizers",
            "opus,sol",
            "--selection-mode",
            "auto",
            "--role",
            "select=gem",
            "--mode",
            "quick",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_imp == 0, out_imp
    rec_imp = _parse_single_agent_line(out_imp)
    assert rec_imp["outcome"] == "preview"
    assert rec_imp["data"]["plan"]["config"]["synthesizers"] == ["opus", "sol"]
    assert rec_imp["data"]["plan"]["config"]["selection_mode"] == "auto"

    # Confirm apply path of run_import_cmd forwards both synthesizers and selection_mode
    seen_import_kw: List[Dict[str, Any]] = []

    def _fake_import_cands(repo_root: Path, **kw: Any) -> synth_engine.EngineResult:
        seen_import_kw.append(dict(kw))
        return synth_engine.EngineResult(
            cmd="synth import",
            exit_code=0,
            outcome="ok" if kw.get("apply") else "preview",
            state="ready-to-finalize",
            applied=bool(kw.get("apply")),
            verified=True,
            complete=bool(kw.get("apply")),
            run_id="run-20261224T090000Z-30001",
            set_id="msimp",
            next="aw synth finalize run-20261224T090000Z-30001 --apply",
            next_actions=("aw synth finalize run-20261224T090000Z-30001 --apply",),
            message="Imported candidates.",
        )

    monkeypatch.setattr(synth_engine, "run_import_candidates", _fake_import_cands)
    rc_impa, out_impa, _ = _run_aw(
        [
            "synth",
            "import",
            "--kind",
            "spec",
            "--brief",
            "brief.md",
            "--candidate",
            "opus=cand_a.md",
            "--candidate",
            "sol=cand_b.md",
            *trio_with,
            "--synthesizers",
            "opus,sol",
            "--selection-mode",
            "human",
            "--apply",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_impa == 0, out_impa
    _parse_single_agent_line(out_impa)
    assert seen_import_kw[-1]["synthesizers"] == ["opus", "sol"]
    assert seen_import_kw[-1]["selection_mode"] == "human"

    # 4. Fail-closed exit-2 refusal envelopes on start flags and frozen config
    refusal_cases = [
        (
            [
                "synth",
                "spec",
                "brief.md",
                *trio_with,
                "--synthesizers",
                "opus,ghost",
                "--agent",
            ],
            "invalid-synthesizers",
        ),
        (
            [
                "synth",
                "spec",
                "brief.md",
                *trio_with,
                "--synthesizers",
                "opus,sol",
                "--role",
                "synthesize=opus",
                "--agent",
            ],
            "conflicting-synthesizer-flags",
        ),
        (
            [
                "synth",
                "spec",
                "brief.md",
                *trio_with,
                "--synthesizers",
                "opus,sol",
                "--selection-mode",
                "human",
                "--role",
                "select=gem",
                "--agent",
            ],
            "conflicting-selection-flags",
        ),
        (
            [
                "synth",
                "spec",
                "brief.md",
                "--with",
                "opus=opus-high:opus55high",
                "--synthesizers",
                "opus,sol",
                "--agent",
            ],
            "synthesizers-requires-multiple-sources",
        ),
    ]
    for argv_r, expected_code in refusal_cases:
        rc_r, out_r, _ = _run_aw(argv_r, cwd=repo)
        assert rc_r == 2, f"{argv_r} expected rc=2, got {rc_r}: {out_r}"
        rec_r = _parse_single_agent_line(out_r)
        assert rec_r["kind"] == "error"
        assert rec_r["outcome"] == "cannot-run"
        assert rec_r["code"] == expected_code
        assert rec_r["next"] and rec_r["next_actions"]

    # invalid-selection-mode: both CLI parser refusal and frozen config JSON refusal
    rc_bad_cli, _, err_bad_cli = _run_aw(
        [
            "synth",
            "spec",
            "brief.md",
            *trio_with,
            "--synthesizers",
            "opus,sol",
            "--selection-mode",
            "bogus",
        ],
        cwd=repo,
    )
    assert rc_bad_cli == 2
    assert "invalid choice" in err_bad_cli

    bad_cfg = tmp_path / "bad_selection_mode.json"
    bad_cfg.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "kind": "spec",
                "mode": "quick",
                "participants": [
                    {"label": "opus", "profile": "opus-high", "model": "opus55high"},
                    {"label": "sol", "profile": "sol-med", "model": "gpt61solmedium"},
                ],
                "synthesizers": ["opus", "sol"],
                "selection_mode": "bogus",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    rc_ism, out_ism, _ = _run_aw(
        ["synth", "spec", "brief.md", "--config", str(bad_cfg), "--agent"],
        cwd=repo,
    )
    assert rc_ism == 2, out_ism
    rec_ism = _parse_single_agent_line(out_ism)
    assert rec_ism["code"] == "invalid-selection-mode"
    assert any("--selection-mode auto" in act for act in rec_ism["next_actions"])

    # 5. aw synth decide <run> selection + selection-pending / selection-not-pending / selection-already-decided
    seen_sel_decide: List[Dict[str, Any]] = []

    def _fake_decide_sel(
        repo_root: Path, run_sel: str, target_id: str, **kw: Any
    ) -> synth_engine.EngineResult:
        seen_sel_decide.append({"run": run_sel, "target": target_id, **kw})
        return synth_engine.EngineResult(
            cmd="synth decide",
            exit_code=0,
            outcome="ok",
            state="waiting-for-human",
            applied=True,
            verified=True,
            complete=True,
            run_id=run_sel,
            next=f"aw synth resume {run_sel} --apply",
            next_actions=(f"aw synth resume {run_sel} --apply",),
            message="Recorded synthesis selection: chose 11aaa-bbb22 (sol).",
        )

    monkeypatch.setattr(synth_engine, "run_decide", _fake_decide_sel)
    rc_ds, out_ds, _ = _run_aw(
        [
            "synth",
            "decide",
            "run-20261224T090000Z-30001",
            "selection",
            "--choose",
            "recommendation",
            "--message",
            "Accept blind selector recommendation",
            "--by-human",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_ds == 0, out_ds
    _parse_single_agent_line(out_ds)
    assert seen_sel_decide[-1]["target"] == "selection"
    assert seen_sel_decide[-1]["choose"] == "recommendation"
    assert seen_sel_decide[-1]["by_human"] is True

    # Verify _next_for_error_code and error envelopes for selection-pending, selection-not-pending, selection-already-decided
    def _raise_code(code: str):
        def _fn(*_a: Any, **_kw: Any) -> synth_engine.EngineResult:
            raise synth_engine.SynthEngineError(code, f"error {code}", exit_code=2)

        return _fn

    monkeypatch.setattr(synth_engine, "run_resume", _raise_code("selection-pending"))
    rc_sp, out_sp, _ = _run_aw(
        ["synth", "resume", "last", "--apply", "--agent"], cwd=repo
    )
    assert rc_sp == 2
    rec_sp = _parse_single_agent_line(out_sp)
    assert rec_sp["code"] == "selection-pending"
    assert "aw synth decide <run> selection --choose" in rec_sp["next"]

    monkeypatch.setattr(
        synth_engine, "run_decide", _raise_code("selection-not-pending")
    )
    rc_snp, out_snp, _ = _run_aw(
        [
            "synth",
            "decide",
            "last",
            "selection",
            "--choose",
            "opus",
            "--message",
            "pick",
            "--by-human",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_snp == 2
    rec_snp = _parse_single_agent_line(out_snp)
    assert rec_snp["code"] == "selection-not-pending"
    assert "aw synth status <run>" in rec_snp["next"]

    monkeypatch.setattr(
        synth_engine, "run_decide", _raise_code("selection-already-decided")
    )
    rc_sad, out_sad, _ = _run_aw(
        [
            "synth",
            "decide",
            "last",
            "selection",
            "--choose",
            "opus",
            "--message",
            "pick",
            "--by-human",
            "--agent",
        ],
        cwd=repo,
    )
    assert rc_sad == 2
    rec_sad = _parse_single_agent_line(out_sad)
    assert rec_sad["code"] == "selection-already-decided"
    assert "aw synth resume <run> --apply" in rec_sad["next"]

    # 6. Human rendering of waiting-for-human (synthesis-selection-needed) + alternative_syntheses + synthesis_selection
    waiting_rec = {
        "schema": "aw.agent/v1",
        "kind": "result",
        "cmd": "synth spec",
        "outcome": "partial",
        "exit": 1,
        "verified": True,
        "complete": False,
        "applied": True,
        "run": "run-20261224T090000Z-30001",
        "set_id": "msauto",
        "state": "waiting-for-human",
        "reason": "synthesis-selection-needed",
        "warnings": [],
        "message": "Blind selector escalated synthesis selection to maintainer.",
        "next": "aw synth decide run-20261224T090000Z-30001 selection --choose recommendation --message <text> --by-human",
        "next_actions": [
            "aw synth decide run-20261224T090000Z-30001 selection --choose recommendation --message <text> --by-human",
            "aw synth resume run-20261224T090000Z-30001 --apply",
        ],
        "data": {
            "pending_alternatives": [
                {"id6": "11aaa-bbb22", "participant": "opus"},
                {"id6": "33ccc-ddd44", "participant": "sol"},
            ],
            "selector_recommendation": "S-B",
            "alternative_syntheses": {
                "opus": {"id6": "11aaa-bbb22", "model_token": "opus-model"},
                "sol": {"id6": "33ccc-ddd44", "model_token": "sol-model"},
            },
            "synthesis_selection": {
                "selected_id6": None,
                "mode": "selector",
                "needs": "maintainer",
                "recommendation": "S-B",
                "recommendation_id6": "33ccc-ddd44",
                "selector_label": "gem",
                "assessment_id6": "55eee-fff66",
                "rationale": "Both cover all obligations; S-B has tighter error handling.",
            },
        },
    }
    rendered_wait = synth_cli.render_human_record(
        waiting_rec, term=term_mod.Term(color=False)
    )
    assert "synthesis-selection-needed" in rendered_wait
    assert "alternative 11aaa-bbb22 (opus)" in rendered_wait
    assert "selector recommendation: S-B" in rendered_wait
    assert "tighter error handling" in rendered_wait
    assert "Alternative opus" in rendered_wait
    assert "Alternative sol" in rendered_wait
    assert "Selector recommendation  S-B / 33ccc-ddd44" in rendered_wait
    assert "assessment=55eee-fff66" in rendered_wait
