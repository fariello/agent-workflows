"""Behavioral conformance sweep for CLI machine surfaces (aw.agent/v1).

Validates IPD 35fub-nar59 (backlog 90mec-pey54):
- Every declared read/check/bare leaf that declares agent_record_kind="result"
  must emit a schema-valid terminal record with exit code parity under --agent.
- Driven via subprocess; no static inspection of production source code (P16).
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any, List

import pytest

from agent_workflows import cli
from agent_workflows.agent_schema import validate_agent_record
from agent_workflows.command_surface import (
    discover_parser_leaves,
    get_all_declarations,
)
from tests.conformance_matrix import (
    EXEMPTION_REGISTRY,
    MUTATION_EXEMPTION_REGISTRY,
    RUNNABLE_ARGV,
    InstalledProjectTemplate,
    IsolatedProject,
    build_installed_project_template,
    clone_isolated_project,
    get_seeded_project_dir,
    run_cli,
    run_cli_inproc,
    semantic_facts_from_agent,
    stub_isolated_catalog_probes,
)


_PARSER = cli._build_parser()
_LEAVES = discover_parser_leaves(_PARSER)
_DECLS = {d.command: d for d in get_all_declarations()}


def compute_conformance_universe() -> List[str]:
    """Compute candidate leaves minus the justified exemption registry."""
    candidates = {
        leaf
        for leaf in _LEAVES
        if _DECLS.get(leaf)
        and _DECLS[leaf].command_class in ("read", "check", "bare")
        and _DECLS[leaf].agent_record_kind == "result"
    }
    universe = sorted(candidates - set(EXEMPTION_REGISTRY.keys()))
    return universe


UNIVERSE = compute_conformance_universe()


def compute_mutation_conformance_universe() -> List[str]:
    """Compute candidate mutation leaves minus the justified mutation exemption registry (E-02)."""
    candidates = {
        leaf
        for leaf in _LEAVES
        if _DECLS.get(leaf)
        and _DECLS[leaf].command_class == "mutation"
        and _DECLS[leaf].agent_record_kind == "result"
    }
    universe = sorted(candidates - set(MUTATION_EXEMPTION_REGISTRY.keys()))
    return universe


MUTATION_UNIVERSE = compute_mutation_conformance_universe()


@pytest.fixture(scope="session")
def seeded_project_dir() -> Path:
    """The session-scoped seeded fixture project template directory (66dom-few65 E-02)."""
    return get_seeded_project_dir()


@pytest.mark.parametrize("leaf", UNIVERSE)
def test_agent_surface_conformance(leaf: str, seeded_project_dir: Path) -> None:
    """Assert leaf emits non-empty stdout, a valid terminal record, and exit parity."""
    extra_argv = RUNNABLE_ARGV.get(leaf, [])
    full_argv = leaf.split() + extra_argv + ["--agent"]

    res = run_cli_inproc(full_argv, cwd=seeded_project_dir)

    # 1. Non-empty stdout
    assert res.stdout.strip(), (
        f"Leaf {leaf!r} emitted EMPTY stdout under --agent!\n"
        f"Argv: {full_argv}\n"
        f"Exit code: {res.returncode}\n"
        f"Stderr: {res.stderr[:500]}"
    )

    # 2. Terminal result/summary/error record present
    facts = semantic_facts_from_agent(res.stdout)
    assert facts, (
        f"Leaf {leaf!r} emitted no terminal result/summary/error record in JSONL!\n"
        f"Argv: {full_argv}\n"
        f"Exit code: {res.returncode}\n"
        f"Stdout: {res.stdout[:500]}\n"
        f"Stderr: {res.stderr[:500]}"
    )

    # Find the last terminal record for schema validation
    terminal_recs = []
    for line in res.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
            if isinstance(r, dict) and r.get("kind") in ("result", "summary", "error"):
                terminal_recs.append(r)
        except Exception:
            continue

    assert terminal_recs, (
        f"Leaf {leaf!r}: failed to parse terminal record from JSONL stdout.\n"
        f"Argv: {full_argv}\n"
        f"Stdout: {res.stdout[:500]}"
    )
    last_rec = terminal_recs[-1]

    # 3. validate_agent_record returns []
    val_errors = validate_agent_record(last_rec)
    assert not val_errors, (
        f"Leaf {leaf!r}: record failed schema validation: {val_errors}\n"
        f"Record: {last_rec}\n"
        f"Argv: {full_argv}"
    )

    # 4. Exit code parity: record['exit'] == process exit code
    assert last_rec.get("exit") == res.returncode, (
        f"Leaf {leaf!r}: record exit ({last_rec.get('exit')}) does not match "
        f"process returncode ({res.returncode})\n"
        f"Record: {last_rec}\n"
        f"Argv: {full_argv}"
    )


def test_attention_non_project_cwd(tmp_path: Path) -> None:
    """Pin the 90mec-pey54 defect: attention outside an AW project must emit cannot-run record (E-04)."""
    # Bare git repo with no .aw directory
    subprocess.run(["git", "init"], cwd=tmp_path, capture_output=True, check=True)

    # Machine path: attention --agent
    res = run_cli(["attention", "--agent"], cwd=tmp_path)
    assert (
        res.stdout.strip()
    ), "attention --agent in non-project dir emitted EMPTY stdout!"
    assert res.returncode == 2, f"Expected returncode 2, got {res.returncode}"

    # Verify JSONL lines: exactly one record
    lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
    assert len(lines) == 1, f"Expected exactly 1 line, got {len(lines)}: {lines}"
    rec = json.loads(lines[0])

    assert rec.get("kind") in ("result", "error"), f"Unexpected kind: {rec.get('kind')}"
    assert (
        rec.get("outcome") == "cannot-run"
    ), f"Unexpected outcome: {rec.get('outcome')}"
    assert rec.get("exit") == 2, f"Unexpected exit in record: {rec.get('exit')}"
    assert (
        validate_agent_record(rec) == []
    ), f"Validation errors: {validate_agent_record(rec)}"

    # Ensure temp path and /home/ are NOT leaked in stdout
    assert str(tmp_path) not in res.stdout, f"Temp path leaked in stdout: {res.stdout}"
    assert "/home/" not in res.stdout, f"/home/ path leaked in stdout: {res.stdout}"

    # Human path: attention without flags
    # Human exit 3 was retired to 2 by backlog 79cen-yus24 (IPD 68nix-tir73).
    res_human = run_cli(["attention"], cwd=tmp_path)
    assert (
        res_human.returncode == 2
    ), f"Expected human returncode 2, got {res_human.returncode}"
    assert (
        res_human.stdout == ""
    ), f"Expected empty stdout for human path, got: {res_human.stdout}"
    assert res_human.stderr.strip() != "", "Expected prose on stderr for human path"


def test_mutation_exemption_registry_contract() -> None:
    """Validate MUTATION_EXEMPTION_REGISTRY entry contract (99zab-zog87 E-02).

    Every entry must have a kind from the mutation set, non-empty citation and reason,
    and every owned_elsewhere / known_broken citation must resolve via aw find backlog.
    """
    valid_reason_kinds = (
        "arg_fixture_needed",
        "fixture_lifecycle",
        "owned_elsewhere",
        "known_broken",
    )
    # Fetch all backlog records in one `aw find backlog --agent` call rather than spawning
    # a separate subprocess per exemption entry, falling back to per-citation lookup on miss.
    bulk_res = run_cli(["find", "backlog", "--agent"])
    bulk_stdout = bulk_res.stdout if bulk_res.returncode == 0 else ""
    for cmd, entry in MUTATION_EXEMPTION_REGISTRY.items():
        assert (
            entry.reason_kind in valid_reason_kinds
        ), f"Exemption for {cmd!r} has invalid reason_kind {entry.reason_kind!r}"
        assert entry.citation.strip(), f"Exemption for {cmd!r} has empty citation"
        assert entry.reason.strip(), f"Exemption for {cmd!r} has empty reason"
        if entry.reason_kind in ("owned_elsewhere", "known_broken"):
            # Citation must be an id6 resolvable via aw find backlog
            if entry.citation not in bulk_stdout:
                res = run_cli(["find", "backlog", entry.citation])
                assert res.returncode == 0 and entry.citation in res.stdout, (
                    f"Exemption for {cmd!r} cites {entry.citation!r} which failed to resolve via aw find backlog:\n"
                    f"Exit: {res.returncode}\nStdout: {res.stdout}"
                )


@pytest.fixture(scope="session")
def installed_template(tmp_path_factory) -> InstalledProjectTemplate:
    """Session-scoped installed-project template (E-01)."""
    base = tmp_path_factory.mktemp("aw_installed_template")
    return build_installed_project_template(base)


@pytest.fixture
def isolated_mutation_project(
    tmp_path: Path,
    installed_template: InstalledProjectTemplate,
    monkeypatch: pytest.MonkeyPatch,
) -> IsolatedProject:
    """Per-leaf isolated clone of the installed project template (E-01)."""
    stub_isolated_catalog_probes(monkeypatch)
    return clone_isolated_project(installed_template, tmp_path / "leaf_iso")


@pytest.mark.parametrize("leaf", MUTATION_UNIVERSE)
def test_agent_surface_conformance_mutation(
    leaf: str, isolated_mutation_project: IsolatedProject
) -> None:
    """Assert mutation leaf emits non-empty stdout, a valid terminal record, exit parity,
    Section 11.3 preview/applied rules, path absence, and fixture isolation (E-03).
    """
    iso = isolated_mutation_project
    full_argv = leaf.split() + RUNNABLE_ARGV.get(leaf, []) + ["--agent"]

    res = run_cli_inproc(
        full_argv,
        cwd=iso.project_dir,
        env_overrides=iso.env_overrides,
    )

    # 1. Non-empty stdout
    assert res.stdout.strip(), (
        f"Leaf {leaf!r} emitted EMPTY stdout under --agent!\n"
        f"Argv: {full_argv}\n"
        f"Exit code: {res.returncode}\n"
        f"Stderr: {res.stderr[:500]}"
    )

    # 2. Terminal result/summary/error record present
    facts = semantic_facts_from_agent(res.stdout)
    assert facts, (
        f"Leaf {leaf!r} emitted no terminal result/summary/error record in JSONL!\n"
        f"Argv: {full_argv}\n"
        f"Exit code: {res.returncode}\n"
        f"Stdout: {res.stdout[:500]}\n"
        f"Stderr: {res.stderr[:500]}"
    )

    # Find the last terminal record for schema validation
    terminal_recs = []
    for line in res.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
            if isinstance(r, dict) and r.get("kind") in ("result", "summary", "error"):
                terminal_recs.append(r)
        except Exception:
            continue

    assert terminal_recs, (
        f"Leaf {leaf!r}: failed to parse terminal record from JSONL stdout.\n"
        f"Argv: {full_argv}\n"
        f"Stdout: {res.stdout[:500]}"
    )
    last_rec = terminal_recs[-1]

    # 3. validate_agent_record returns []
    val_errors = validate_agent_record(last_rec)
    assert not val_errors, (
        f"Leaf {leaf!r}: record failed schema validation: {val_errors}\n"
        f"Record: {last_rec}\n"
        f"Argv: {full_argv}"
    )

    # 4. Exit code parity: record['exit'] == process exit code
    assert last_rec.get("exit") == res.returncode, (
        f"Leaf {leaf!r}: record exit ({last_rec.get('exit')}) does not match "
        f"process returncode ({res.returncode})\n"
        f"Record: {last_rec}\n"
        f"Argv: {full_argv}"
    )

    # 5. Section 11.3 preview and applied rules (conditional checks)
    if last_rec.get("outcome") == "preview":
        assert last_rec.get("applied") is False, (
            f"Leaf {leaf!r}: preview record must have applied=False, got {last_rec.get('applied')}\n"
            f"Record: {last_rec}"
        )
        next_act = str(last_rec.get("next") or "")
        assert "--apply" in next_act, (
            f"Leaf {leaf!r}: preview record next action must contain '--apply', got {next_act!r}\n"
            f"Record: {last_rec}"
        )
    if last_rec.get("applied") is True:
        assert last_rec.get("complete") is True, (
            f"Leaf {leaf!r}: applied=True record must have complete=True, got {last_rec.get('complete')}\n"
            f"Record: {last_rec}"
        )

    # 6. No absolute path in stdout (F-08)
    assert (
        str(iso.project_dir) not in res.stdout
    ), f"Leaf {leaf!r}: project dir leaked in stdout: {res.stdout}"
    assert (
        str(iso.home_dir) not in res.stdout
    ), f"Leaf {leaf!r}: home dir leaked in stdout: {res.stdout}"
    assert (
        str(iso.xdg_config_home) not in res.stdout
    ), f"Leaf {leaf!r}: xdg config home leaked in stdout: {res.stdout}"
    assert (
        str(iso.project_dir.parent) not in res.stdout
    ), f"Leaf {leaf!r}: temp root leaked in stdout: {res.stdout}"
    assert (
        "/home/" not in res.stdout
    ), f"Leaf {leaf!r}: /home/ leaked in stdout: {res.stdout}"

    # 7. Fixture isolation (in-suite check)
    allowed_subdirs = {
        iso.project_dir.name,
        iso.home_dir.name,
        iso.xdg_config_home.name,
    }
    actual_subdirs = {p.name for p in iso.project_dir.parent.iterdir()}
    assert (
        actual_subdirs <= allowed_subdirs
    ), f"Leaf {leaf!r}: writes leaked outside isolation roots: {actual_subdirs - allowed_subdirs}"


def _install_catalog_subprocess_blocker(
    monkeypatch: pytest.MonkeyPatch,
) -> List[str]:
    """Wrap subprocess.run to fail immediately if opencode or agy is launched."""
    orig_subprocess_run = subprocess.run
    probe_launches: List[str] = []

    def _guarded_subprocess_run(*args: Any, **kwargs: Any) -> Any:
        cmd = args[0] if args else kwargs.get("args")
        exe_token = cmd[0] if isinstance(cmd, (list, tuple)) and cmd else cmd
        exe_name = Path(str(exe_token)).name if exe_token is not None else ""
        if exe_name in ("opencode", "agy"):
            probe_launches.append(str(exe_token))
            raise AssertionError(
                f"Unexpected live catalog subprocess launch in isolated fixture: {cmd!r}"
            )
        return orig_subprocess_run(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", _guarded_subprocess_run)
    return probe_launches


def test_synth_config_init_isolated_fixture_stubs_catalog_probes(
    isolated_mutation_project: IsolatedProject,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert synth config init in isolated_mutation_project skips live probes and finishes fast."""
    iso = isolated_mutation_project
    probe_launches = _install_catalog_subprocess_blocker(monkeypatch)

    t0 = time.perf_counter()
    res = run_cli_inproc(
        ["synth", "config", "init", "--agent"],
        cwd=iso.project_dir,
        env_overrides=iso.env_overrides,
    )
    elapsed = time.perf_counter() - t0

    assert res.returncode == 0, (
        f"synth config init --agent exited {res.returncode}\n"
        f"Stdout: {res.stdout}\nStderr: {res.stderr}"
    )
    assert probe_launches == []
    assert (
        elapsed < 2.0
    ), f"synth config init --agent took {elapsed:.3f}s (expected < 2.0s)"

    terminal_recs = []
    for line in res.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        if isinstance(rec, dict) and rec.get("kind") in ("result", "summary", "error"):
            terminal_recs.append(rec)

    assert terminal_recs, f"Expected a terminal aw.agent/v1 record, got: {res.stdout!r}"
    last_rec = terminal_recs[-1]
    assert validate_agent_record(last_rec) == []
    assert last_rec.get("exit") == 0
    assert last_rec.get("outcome") == "preview"
    assert last_rec.get("applied") is False


def test_isolated_catalog_probe_stubs_preserve_fallback_and_runner_delegation(
    isolated_mutation_project: IsolatedProject,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assert catalog probe stubs preserve isolated opencode.json fallback and runner delegation."""
    from agent_workflows import oc_models, synth_config

    iso = isolated_mutation_project
    probe_launches = _install_catalog_subprocess_blocker(monkeypatch)

    cfg_path = iso.xdg_config_home / "opencode" / "opencode.json"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        json.dumps(
            {
                "provider": {
                    "openai": {
                        "models": {
                            "gpt-6.1-sol": {"name": "GPT 6.1 Sol"},
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    fallback_catalog = oc_models.discover_models(
        env=iso.env_overrides,
        cwd=iso.project_dir,
    )
    assert fallback_catalog.models == ("openai/gpt-6.1-sol",)
    assert fallback_catalog.source == oc_models.CATALOG_SOURCE_CONFIG
    assert fallback_catalog.reason == oc_models.CATALOG_MISSING_BINARY
    assert probe_launches == []

    no_fallback_catalog = oc_models.discover_models(
        env=iso.env_overrides,
        cwd=iso.project_dir,
        allow_config_fallback=False,
    )
    assert no_fallback_catalog.models == ()
    assert no_fallback_catalog.source == oc_models.CATALOG_SOURCE_NONE
    assert no_fallback_catalog.reason == oc_models.CATALOG_MISSING_BINARY
    assert probe_launches == []

    oc_runner_calls: List[Any] = []

    def _fake_oc_runner(argv: Any, **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        oc_runner_calls.append(argv)
        return subprocess.CompletedProcess(
            args=argv,
            returncode=0,
            stdout="anthropic/claude-opus-5-5\nopenai/gpt-6.1-sol\n",
            stderr="",
        )

    delegated_oc = oc_models.discover_models(
        runner=_fake_oc_runner,
        env=iso.env_overrides,
        cwd=iso.project_dir,
    )
    assert oc_runner_calls == [["opencode", "models"]]
    assert delegated_oc.source == oc_models.CATALOG_SOURCE_CLI
    assert delegated_oc.models == (
        "anthropic/claude-opus-5-5",
        "openai/gpt-6.1-sol",
    )
    assert probe_launches == []

    assert synth_config.discover_agy_catalog() is None
    assert probe_launches == []

    agy_runner_calls: List[Any] = []

    def _fake_agy_runner(argv: Any, **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        agy_runner_calls.append(argv)
        return subprocess.CompletedProcess(
            args=argv,
            returncode=0,
            stdout="gemini-3.8-flash-high   Gemini 3.8 Flash High\n",
            stderr="",
        )

    delegated_agy = synth_config.discover_agy_catalog(runner=_fake_agy_runner)
    assert agy_runner_calls == [["agy", "models"]]
    assert delegated_agy == ("gemini-3.8-flash-high",)
    assert probe_launches == []
