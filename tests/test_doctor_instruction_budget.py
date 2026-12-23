"""End-to-end behavioral tests for read-only instruction truncation diagnostics in aw doctor.

Covers backlog ``40web-nos22`` (R4, A5) and IPD ``25ceq-cav71``:
- Rule registration in ``check_engine.RULE_REGISTRY`` at ``warning`` severity
- Backward compatibility of ``doctor.DoctorReport`` default fields
- Clean repository with the shortened AW managed block under 32,768 bytes
- Truncation warning cases: AW-excess (loaded from frozen ``baseline_control.json``),
  project-owned excess, combined AW + project excess, nested subproject ``cwd`` omitting
  a later file after exact exhaustion, and unreadable eligible files via a simulated
  ``PermissionError`` reader seam (never skipped on root or Windows)
- Fact parity across human, ``--json``, compact ``--agent``, and ``--agent --verbose``
- Cause-specific, placeholder-free remedies and zero em/en dashes in human output
- Privacy (no sentinel private user prose, no raw injected ``home_dir`` paths) and
  read-only guarantees (byte-identical files and ``git status``)
- Limit states: ``verified`` (raised and exceeded), ``disabled``, ``estimated``, and
  ``unknown``-cap host (non-failing exit 0).
"""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from agent_workflows import artifact_core as core
from agent_workflows import check_engine, doctor, engine, instruction_budget, versioning
from agent_workflows import term as T
from agent_workflows.renderers import AgentRenderer, HumanRenderer, JsonRenderer
from agent_workflows.result_types import CommandResult, OutputContext, OutputMode
from tests.conformance_matrix import run_cli_inproc

REPO_ROOT = Path(__file__).resolve().parent.parent
BASELINE_CONTROL_PATH = (
    REPO_ROOT / "tests" / "fixtures" / "instrdiscovery" / "baseline_control.json"
)
PRIVATE_PROSE_SENTINEL = "CONFIDENTIAL_PRIVATE_INSTRUCTION_TOKEN_QXZ9182"


@dataclass
class _RenderedMode:
    returncode: int
    stdout: str
    stderr: str = ""


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(root),
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout


def _init_healthy_repo(root: Path) -> Path:
    """Create a minimal clean git repository with matching installed AW metadata."""
    root.mkdir(parents=True, exist_ok=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test User")
    (root / ".aw" / "records").mkdir(parents=True, exist_ok=True)
    (root / ".aw" / "system").mkdir(parents=True, exist_ok=True)
    packaged = versioning.resolve_version(engine.resolve_source_root(None))
    (root / ".aw" / "system" / "VERSION").write_text(packaged + "\n", encoding="utf-8")
    engine.emit_layout_artifacts(root)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "init healthy repo")
    return root


def _commit_all(root: Path, message: str = "update files") -> None:
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", message)


def _isolate_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str) -> Path:
    home = tmp_path / name
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(home / ".local" / "share"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    return home


def _make_aw_block_bytes(total_block_bytes: int) -> bytes:
    """Build a valid ``<!-- aw:block --> ... <!-- /aw:block -->`` of exact byte length."""
    opener = b"<!-- aw:block -->\n<!-- aw:pointer -->\n"
    closer = b"\n<!-- /aw:block -->"
    overhead = len(opener) + len(closer)
    assert total_block_bytes >= overhead
    return opener + (b"a" * (total_block_bytes - overhead)) + closer


def _snapshot_tree(root: Path) -> Dict[str, str]:
    snap: Dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if ".git" in p.parts:
            continue
        rel = p.relative_to(root).as_posix()
        if p.is_file():
            snap[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
        elif p.is_dir():
            snap[rel] = "<dir>"
    return snap


def _render_result_all_modes(result: CommandResult) -> Dict[str, Any]:
    """Render one ``CommandResult`` through all four real renderers (human, JSON, agent, verbose)."""
    human_ctx = OutputContext(mode=OutputMode.HUMAN, color=False, stdout=io.StringIO())
    json_ctx = OutputContext(mode=OutputMode.JSON, color=False, stdout=io.StringIO())
    agent_ctx = OutputContext(
        mode=OutputMode.AGENT, color=False, verbose=False, stdout=io.StringIO()
    )
    agent_v_ctx = OutputContext(
        mode=OutputMode.AGENT, color=False, verbose=True, stdout=io.StringIO()
    )

    human_text = HumanRenderer().render(result, human_ctx)
    json_text = JsonRenderer().render(result, json_ctx)
    agent_text = AgentRenderer().render(result, agent_ctx)
    agent_v_text = AgentRenderer().render(result, agent_v_ctx)

    return {
        "human": _RenderedMode(returncode=result.exit_code, stdout=human_text),
        "json": _RenderedMode(returncode=result.exit_code, stdout=json_text),
        "json_payload": json.loads(json_text),
        "agent": _RenderedMode(returncode=result.exit_code, stdout=agent_text),
        "agent_payload": json.loads(agent_text.strip()),
        "agent_verbose": _RenderedMode(
            returncode=result.exit_code, stdout=agent_v_text
        ),
        "agent_verbose_payload": json.loads(agent_v_text.strip()),
    }


def _inspect_all_modes(repo: Path, *, cwd: Optional[Path] = None) -> Dict[str, Any]:
    """Run ``doctor.inspect_repo`` once and render across all four real output surfaces."""
    term = T.Term(stream=io.StringIO(), color=False)
    res = doctor.inspect_repo(repo, term=term, cwd=cwd)
    return _render_result_all_modes(res)


def _run_cli_all_modes(cwd: Path) -> Dict[str, Any]:
    """Run ``aw doctor`` via CLI across human, ``--json``, ``--agent``, and ``--agent --verbose``."""
    human_res = run_cli_inproc(["doctor", "--no-color"], cwd=cwd)
    json_res = run_cli_inproc(["doctor", "--json"], cwd=cwd)
    agent_res = run_cli_inproc(["doctor", "--agent"], cwd=cwd)
    agent_verbose_res = run_cli_inproc(["doctor", "--agent", "--verbose"], cwd=cwd)
    return {
        "human": human_res,
        "json": json_res,
        "json_payload": json.loads(json_res.stdout),
        "agent": agent_res,
        "agent_payload": json.loads(agent_res.stdout.strip()),
        "agent_verbose": agent_verbose_res,
        "agent_verbose_payload": json.loads(agent_verbose_res.stdout.strip()),
    }


def _find_evidence(payload: Dict[str, Any], key: str) -> Dict[str, Any]:
    for item in payload.get("evidence", []):
        if isinstance(item, dict) and item.get("key") == key:
            return item
    raise AssertionError(f"Missing evidence key {key!r} in {payload.get('evidence')}")


def _assert_no_leaks(
    outputs: Dict[str, Any],
    *,
    forbidden_tokens: List[str],
) -> None:
    for mode_name in ("human", "json", "agent", "agent_verbose"):
        stdout_text = outputs[mode_name].stdout
        stderr_text = outputs[mode_name].stderr
        for token in forbidden_tokens:
            assert (
                token not in stdout_text
            ), f"Forbidden token {token!r} leaked in {mode_name} stdout"
            assert (
                token not in stderr_text
            ), f"Forbidden token {token!r} leaked in {mode_name} stderr"


def _assert_no_em_or_en_dashes(text: str) -> None:
    assert "\u2014" not in text, "Human output must not contain em dashes"
    assert "\u2013" not in text, "Human output must not contain en dashes"


# ---------------------------------------------------------------------------
# 1. Rule registration and backward compatibility
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_instruction_budget_rules_registered_at_warning_severity() -> None:
    """Both doctor instruction-budget rules are registered as deterministic warnings."""
    for rule_id in (
        "doctor.instruction-truncation-risk",
        "doctor.instruction-file-unreadable",
    ):
        assert rule_id in check_engine.RULE_REGISTRY
        spec = check_engine.rule_spec(rule_id)
        assert spec.severity == "warning"
        assert spec.assurance == check_engine.ASSURANCE_REPOSITORY
        assert spec.determinism == check_engine.DET_DETERMINISTIC
        assert spec.invariant == ""


@pytest.mark.core
def test_doctor_report_backward_compatible_without_instruction_budget(
    tmp_path: Path,
) -> None:
    """Existing callers constructing DoctorReport without instruction_budget still work."""
    report = doctor.DoctorReport(
        repo_root=tmp_path,
        git=doctor.GitProbeResult(available=True, branch="main"),
        env=doctor.EnvironmentProbeResult(layout=".aw"),
        attention=doctor.AttentionProbeResult(),
        artifacts=doctor.ArtifactsProbeResult(),
        sanitizer=doctor.SanitizerProbeResult(),
        all_drift=[],
    )
    as_dict = report.to_dict()
    assert "instruction_budget" in as_dict
    assert as_dict["instruction_budget"]["drift"] == []
    rendered = doctor.render_human_report(report, T.Term(color=False))
    assert "Instruction Budget" in rendered
    _assert_no_em_or_en_dashes(rendered)


# ---------------------------------------------------------------------------
# 2. Clean repository with shortened AW block (< 32,768 bytes)
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_clean_repo_shortened_aw_block_parity_across_all_modes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Shortened AW block fits under 32,768 bytes: exit 0, clean, parity across modes."""
    home_marker = "isolated_clean_home_701"
    _isolate_home(monkeypatch, tmp_path, home_marker)
    repo = _init_healthy_repo(tmp_path / "clean_repo")

    managed_block = engine.agents_managed_block(target_layout="aw")
    expected_aw_bytes = len(managed_block.rstrip("\n").encode("utf-8"))
    assert expected_aw_bytes <= instruction_budget.AW_TARGET_BLOCK_BYTES

    agents_text = (
        "# AGENTS\n\n"
        + managed_block
        + "\n## Local Rules\n\n"
        + f"Keep {PRIVATE_PROSE_SENTINEL} private.\n"
    )
    (repo / "AGENTS.md").write_text(agents_text, encoding="utf-8")
    _commit_all(repo, "add compact AGENTS.md")

    expected_total = len((repo / "AGENTS.md").read_bytes())
    expected_project = expected_total - expected_aw_bytes
    expected_remaining = instruction_budget.CODEX_DEFAULT_MAX_BYTES - expected_total

    before_tree = _snapshot_tree(repo)
    before_status = _git(repo, "status", "--porcelain=v1")

    res = doctor.inspect_repo(repo, term=T.Term(stream=io.StringIO(), color=False))
    assert res.exit_code == 0
    assert res.status == "clean"
    instr_diags = [
        d
        for d in res.diagnostics
        if d.rule
        in ("doctor.instruction-truncation-risk", "doctor.instruction-file-unreadable")
    ]
    assert instr_diags == []

    outputs = _render_result_all_modes(res)
    for mode_name in ("human", "json", "agent", "agent_verbose"):
        assert outputs[mode_name].returncode == 0

    # Also verify live CLI invocation returns clean exit 0 with identical evidence
    cli_json = run_cli_inproc(["doctor", "--json"], cwd=repo)
    assert cli_json.returncode == 0
    cli_ev = _find_evidence(json.loads(cli_json.stdout), "instruction_budget")

    json_ev = _find_evidence(outputs["json_payload"], "instruction_budget")
    verbose_ev = _find_evidence(outputs["agent_verbose_payload"], "instruction_budget")
    report_ib = outputs["json_payload"]["data"]["report"]["instruction_budget"]

    assert json_ev["status"] == "clean"
    assert verbose_ev["status"] == "clean"
    assert json_ev["value"] == verbose_ev["value"] == cli_ev["value"]

    for surface in (json_ev["value"], report_ib):
        assert surface["host"] == "codex"
        assert surface["cwd"] == "."
        assert surface["codex_spec_version"] == instruction_budget.CODEX_SPEC_VERSION
        assert surface["total_bytes"] == expected_total
        assert surface["aw_block_bytes"] == expected_aw_bytes
        assert surface["project_owned_bytes"] == expected_project
        assert (
            surface["effective_limit_bytes"]
            == instruction_budget.CODEX_DEFAULT_MAX_BYTES
        )
        assert surface["limit_state"] == instruction_budget.LIMIT_STATE_ESTIMATED
        assert "32768" in surface["limit_source_note"]
        assert surface["excess_bytes"] == 0
        assert surface["remaining_bytes"] == expected_remaining
        assert surface["first_affected_file"] is None
        assert surface["omitted_later_files"] == []
        assert surface["primary_cause"] == instruction_budget.PRIMARY_CAUSE_NONE
        assert len(surface["eligible_files"]) == 1
        assert surface["eligible_files"][0]["path"] == "AGENTS.md"
        assert surface["eligible_files"][0]["total_bytes"] == expected_total

    assert outputs["agent_payload"]["outcome"] == "clean"
    assert outputs["agent_payload"]["exit"] == 0
    assert "instruction_budget" in outputs["agent_payload"]["evidence"]

    human_out = outputs["human"].stdout
    assert "Instruction Budget" in human_out
    assert f"{expected_total} bytes" in human_out
    assert f"AW block: {expected_aw_bytes}" in human_out
    assert f"remaining: {expected_remaining} bytes" in human_out
    assert "32768 bytes (estimated)" in human_out
    _assert_no_em_or_en_dashes(human_out)
    _assert_no_leaks(outputs, forbidden_tokens=[PRIVATE_PROSE_SENTINEL, home_marker])

    assert _snapshot_tree(repo) == before_tree
    assert _git(repo, "status", "--porcelain=v1") == before_status


# ---------------------------------------------------------------------------
# 3. Warning cases: AW-excess, project-owned, combined, nested cwd, unreadable
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_warning_aw_excess_frozen_baseline_parity_privacy_and_readonly(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Frozen overweight baseline AW block triggers aw_excess warning with full parity."""
    home_marker = "secret_home_aw_excess_742"
    _isolate_home(monkeypatch, tmp_path, home_marker)
    repo = _init_healthy_repo(tmp_path / "aw_excess_repo")

    baseline_data = json.loads(BASELINE_CONTROL_PATH.read_text(encoding="utf-8"))
    frozen_aw_block = baseline_data["managed_blocks"]["aw"]["block"]
    expected_aw_bytes = len(frozen_aw_block.encode("utf-8"))
    assert expected_aw_bytes > instruction_budget.CODEX_DEFAULT_MAX_BYTES

    agents_text = (
        "# AGENTS\n\n"
        + frozen_aw_block
        + "\n\n## Project Rules\n"
        + f"Do not print {PRIVATE_PROSE_SENTINEL}.\n"
    )
    (repo / "AGENTS.md").write_text(agents_text, encoding="utf-8")
    _commit_all(repo, "commit overweight frozen AW block")

    expected_total = len((repo / "AGENTS.md").read_bytes())
    expected_project = expected_total - expected_aw_bytes
    expected_excess = expected_total - instruction_budget.CODEX_DEFAULT_MAX_BYTES

    before_tree = _snapshot_tree(repo)
    before_status = _git(repo, "status", "--porcelain=v1")

    outputs = _inspect_all_modes(repo)
    for mode_name in ("human", "json", "agent", "agent_verbose"):
        assert outputs[mode_name].returncode == 1

    # Check --json and --agent --verbose evidence parity
    json_ev = _find_evidence(outputs["json_payload"], "instruction_budget")
    verbose_ev = _find_evidence(outputs["agent_verbose_payload"], "instruction_budget")
    assert json_ev["status"] == "findings"
    assert verbose_ev["status"] == "findings"
    assert json_ev["value"] == verbose_ev["value"]
    ib_val = json_ev["value"]
    assert ib_val["total_bytes"] == expected_total
    assert ib_val["aw_block_bytes"] == expected_aw_bytes
    assert ib_val["project_owned_bytes"] == expected_project
    assert ib_val["excess_bytes"] == expected_excess
    assert ib_val["remaining_bytes"] == 0
    assert ib_val["first_affected_file"] == "AGENTS.md"
    assert ib_val["primary_cause"] == instruction_budget.PRIMARY_CAUSE_AW_EXCESS

    # Check diagnostics across --json, --agent --verbose, and compact --agent
    for payload in (outputs["json_payload"], outputs["agent_verbose_payload"]):
        diags = [
            d
            for d in payload["diagnostics"]
            if d["rule"] == "doctor.instruction-truncation-risk"
        ]
        assert len(diags) == 1
        d0 = diags[0]
        assert d0["location"] == "AGENTS.md"
        assert d0["severity"] == "warning"
        assert f"Codex may omit {expected_excess} bytes from AGENTS.md." in d0["detail"]
        assert f"The file contains {expected_total} bytes." in d0["detail"]
        assert f"AW supplies {expected_aw_bytes}." in d0["detail"]
        assert "The default allowance is 32768." in d0["detail"]
        assert "aw install" in d0["fix"]
        assert "<" not in d0["fix"] and ">" not in d0["fix"]

    compact = outputs["agent_payload"]
    assert compact["outcome"] == "findings"
    assert compact["exit"] == 1
    assert compact["findings_by_severity"]["warning"] >= 1
    assert any(
        d["rule"] == "doctor.instruction-truncation-risk"
        and d["location"] == "AGENTS.md"
        for d in compact["diagnostics"]
    )
    assert compact["next"] == "aw install"

    # Direct remediation check (placeholder-free runnable command)
    trunc_diag = next(
        d
        for d in outputs["json_payload"]["diagnostics"]
        if d["rule"] == "doctor.instruction-truncation-risk"
    )
    drift_item = core.Drift(
        location="AGENTS.md",
        rule="doctor.instruction-truncation-risk",
        detail=trunc_diag["detail"],
        severity="warning",
    )
    rem = doctor.build_remediation(drift_item, repo)
    assert rem.command == "aw install"
    assert "<" not in rem.command and ">" not in rem.command

    human_out = outputs["human"].stdout
    assert "Instruction Budget (1 finding(s))" in human_out
    assert f"Codex may omit {expected_excess} bytes from AGENTS.md." in human_out
    assert "aw install" in human_out
    _assert_no_em_or_en_dashes(human_out)
    _assert_no_leaks(outputs, forbidden_tokens=[PRIVATE_PROSE_SENTINEL, home_marker])

    assert _snapshot_tree(repo) == before_tree
    assert _git(repo, "status", "--porcelain=v1") == before_status


@pytest.mark.core
def test_warning_project_owned_excess_remedy_and_parity(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Long project-owned text with compact AW block triggers project_owned remedy."""
    home_marker = "secret_home_project_owned_811"
    _isolate_home(monkeypatch, tmp_path, home_marker)
    repo = _init_healthy_repo(tmp_path / "project_excess_repo")

    aw_block = _make_aw_block_bytes(4096).decode("utf-8")
    project_padding = f"{PRIVATE_PROSE_SENTINEL}\n" + ("p" * 30000) + "\n"
    (repo / "AGENTS.md").write_text(
        "# AGENTS\n\n" + aw_block + "\n\n" + project_padding,
        encoding="utf-8",
    )
    _commit_all(repo, "add long project-owned AGENTS.md")

    expected_total = len((repo / "AGENTS.md").read_bytes())
    expected_excess = expected_total - instruction_budget.CODEX_DEFAULT_MAX_BYTES
    assert expected_excess > 0

    before_tree = _snapshot_tree(repo)
    before_status = _git(repo, "status", "--porcelain=v1")

    outputs = _inspect_all_modes(repo)
    for mode_name in ("human", "json", "agent", "agent_verbose"):
        assert outputs[mode_name].returncode == 1

    json_ev = _find_evidence(outputs["json_payload"], "instruction_budget")
    verbose_ev = _find_evidence(outputs["agent_verbose_payload"], "instruction_budget")
    assert json_ev["value"] == verbose_ev["value"]
    assert (
        json_ev["value"]["primary_cause"]
        == instruction_budget.PRIMARY_CAUSE_PROJECT_OWNED
    )
    assert json_ev["value"]["aw_block_bytes"] == 4096
    assert json_ev["value"]["total_bytes"] == expected_total
    assert json_ev["value"]["excess_bytes"] == expected_excess

    diag = next(
        d
        for d in outputs["json_payload"]["diagnostics"]
        if d["rule"] == "doctor.instruction-truncation-risk"
    )
    assert diag["severity"] == "warning"
    assert "project_doc_max_bytes" in diag["fix"]
    assert "shorten project-owned" in diag["fix"]

    rem = doctor.build_remediation(
        core.Drift("AGENTS.md", "doctor.instruction-truncation-risk", diag["detail"]),
        repo,
    )
    assert rem.command is None
    assert "project_doc_max_bytes" in rem.detailed_fix

    compact = outputs["agent_payload"]
    assert compact["findings_by_severity"]["warning"] == 1
    assert compact["next"] is None

    _assert_no_em_or_en_dashes(outputs["human"].stdout)
    _assert_no_leaks(outputs, forbidden_tokens=[PRIVATE_PROSE_SENTINEL, home_marker])
    assert _snapshot_tree(repo) == before_tree
    assert _git(repo, "status", "--porcelain=v1") == before_status


@pytest.mark.core
def test_warning_combined_excess_remedy_and_parity(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Overweight AW block plus large project prose triggers combined remedy."""
    home_marker = "secret_home_combined_915"
    _isolate_home(monkeypatch, tmp_path, home_marker)
    repo = _init_healthy_repo(tmp_path / "combined_excess_repo")

    # aw_block = 12,000 bytes (overage = 3,808 bytes); project = ~26,000 bytes;
    # total ~38,000 bytes (excess ~5,232 > 3,808) -> primary_cause == "combined".
    aw_block = _make_aw_block_bytes(12000).decode("utf-8")
    project_body = f"{PRIVATE_PROSE_SENTINEL}\n" + ("q" * 26000) + "\n"
    (repo / "AGENTS.md").write_text(
        "# AGENTS\n\n" + aw_block + "\n\n" + project_body,
        encoding="utf-8",
    )
    _commit_all(repo, "add combined excess AGENTS.md")

    expected_total = len((repo / "AGENTS.md").read_bytes())
    expected_excess = expected_total - instruction_budget.CODEX_DEFAULT_MAX_BYTES

    before_tree = _snapshot_tree(repo)
    before_status = _git(repo, "status", "--porcelain=v1")

    outputs = _inspect_all_modes(repo)
    for mode_name in ("human", "json", "agent", "agent_verbose"):
        assert outputs[mode_name].returncode == 1

    json_ev = _find_evidence(outputs["json_payload"], "instruction_budget")
    verbose_ev = _find_evidence(outputs["agent_verbose_payload"], "instruction_budget")
    assert json_ev["value"] == verbose_ev["value"]
    assert (
        json_ev["value"]["primary_cause"] == instruction_budget.PRIMARY_CAUSE_COMBINED
    )
    assert json_ev["value"]["aw_block_bytes"] == 12000
    assert json_ev["value"]["total_bytes"] == expected_total
    assert json_ev["value"]["excess_bytes"] == expected_excess

    diag = next(
        d
        for d in outputs["agent_verbose_payload"]["diagnostics"]
        if d["rule"] == "doctor.instruction-truncation-risk"
    )
    assert diag["severity"] == "warning"
    assert "aw install" in diag["fix"]
    assert "shorten project-owned" in diag["fix"]
    assert "project_doc_max_bytes" in diag["fix"]

    rem = doctor.build_remediation(
        core.Drift("AGENTS.md", "doctor.instruction-truncation-risk", diag["detail"]),
        repo,
    )
    assert rem.command == "aw install"
    assert "<" not in rem.command and ">" not in rem.command

    assert outputs["agent_payload"]["next"] == "aw install"
    assert outputs["agent_payload"]["findings_by_severity"]["warning"] == 1

    _assert_no_em_or_en_dashes(outputs["human"].stdout)
    _assert_no_leaks(outputs, forbidden_tokens=[PRIVATE_PROSE_SENTINEL, home_marker])
    assert _snapshot_tree(repo) == before_tree
    assert _git(repo, "status", "--porcelain=v1") == before_status


def test_warning_nested_subproject_cwd_omits_later_file_after_exact_exhaustion(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Running aw doctor CLI in a nested subproject cwd reports omitted later files across all 4 modes."""
    home_marker = "secret_home_nested_319"
    _isolate_home(monkeypatch, tmp_path, home_marker)
    repo = _init_healthy_repo(tmp_path / "nested_repo")
    sub = repo / "packages" / "service"
    sub.mkdir(parents=True)

    # Root file consumes exact 32,768 bytes; subproject file is completely omitted.
    (repo / "AGENTS.md").write_bytes(b"r" * instruction_budget.CODEX_DEFAULT_MAX_BYTES)
    sub_bytes = f"# Service rules\n{PRIVATE_PROSE_SENTINEL}\n".encode("utf-8")
    (sub / "AGENTS.md").write_bytes(sub_bytes)
    _commit_all(repo, "add exact root and nested subproject AGENTS.md")

    expected_total = instruction_budget.CODEX_DEFAULT_MAX_BYTES + len(sub_bytes)
    expected_excess = len(sub_bytes)

    before_tree = _snapshot_tree(repo)
    before_status = _git(repo, "status", "--porcelain=v1")

    # Exercise full CLI dispatch (doctor.run -> cwd resolution -> inspect_repo -> all 4 renderers)
    outputs = _run_cli_all_modes(sub)
    for mode_name in ("human", "json", "agent", "agent_verbose"):
        assert outputs[mode_name].returncode == 1

    json_ev = _find_evidence(outputs["json_payload"], "instruction_budget")
    verbose_ev = _find_evidence(outputs["agent_verbose_payload"], "instruction_budget")
    assert json_ev["value"] == verbose_ev["value"]
    ib_val = json_ev["value"]
    assert ib_val["cwd"] == "packages/service"
    assert [f["path"] for f in ib_val["eligible_files"]] == [
        "AGENTS.md",
        "packages/service/AGENTS.md",
    ]
    assert ib_val["total_bytes"] == expected_total
    assert ib_val["excess_bytes"] == expected_excess
    assert ib_val["first_affected_file"] == "packages/service/AGENTS.md"
    assert ib_val["omitted_later_files"] == ["packages/service/AGENTS.md"]

    for payload in (outputs["json_payload"], outputs["agent_verbose_payload"]):
        diag = next(
            d
            for d in payload["diagnostics"]
            if d["rule"] == "doctor.instruction-truncation-risk"
        )
        assert diag["location"] == "packages/service/AGENTS.md"
        assert diag["severity"] == "warning"
        assert (
            f"Codex may omit {expected_excess} bytes starting at packages/service/AGENTS.md."
            in diag["detail"]
        )
        assert (
            f"Eligible instruction files contain {expected_total} bytes across 2 files."
            in diag["detail"]
        )
        assert "Omitted later files: packages/service/AGENTS.md." in diag["detail"]

    compact = outputs["agent_payload"]
    assert compact["findings_by_severity"]["warning"] == 1
    assert any(
        d["rule"] == "doctor.instruction-truncation-risk"
        and d["location"] == "packages/service/AGENTS.md"
        for d in compact["diagnostics"]
    )

    human_out = outputs["human"].stdout
    assert "packages/service/AGENTS.md" in human_out
    assert "Omitted:     packages/service/AGENTS.md" in human_out
    _assert_no_em_or_en_dashes(human_out)
    _assert_no_leaks(outputs, forbidden_tokens=[PRIVATE_PROSE_SENTINEL, home_marker])
    assert _snapshot_tree(repo) == before_tree
    assert _git(repo, "status", "--porcelain=v1") == before_status


@pytest.mark.core
def test_warning_unreadable_instruction_file_via_reader_seam(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Simulated PermissionError reader seam surfaces doctor.instruction-file-unreadable."""
    home_marker = "secret_home_unreadable_604"
    home = _isolate_home(monkeypatch, tmp_path, home_marker)
    repo = _init_healthy_repo(tmp_path / "unreadable_repo")
    target = repo / "AGENTS.md"
    target.write_text(f"# Unreadable\n{PRIVATE_PROSE_SENTINEL}\n", encoding="utf-8")
    _commit_all(repo, "add AGENTS.md")

    def _failing_reader(path: Path) -> bytes:
        if path.resolve() == target.resolve():
            raise PermissionError(
                13, f"Permission denied accessing {home / 'private_key'}"
            )
        return path.read_bytes()

    # Direct probe test using read_bytes_fn seam
    probe = doctor.probe_instruction_budget(
        repo, home_dir=home, env={}, read_bytes_fn=_failing_reader
    )
    assert len(probe.unreadable_files) == 1
    assert probe.unreadable_files[0]["path"] == "AGENTS.md"
    assert home_marker not in probe.unreadable_files[0]["error"]
    assert "$HOME" in probe.unreadable_files[0]["error"]
    assert len(probe.drift) == 1
    assert probe.drift[0].rule == "doctor.instruction-file-unreadable"
    assert probe.drift[0].severity == "warning"

    # End-to-end parity across all 4 output modes
    real_eval = instruction_budget.evaluate_instruction_budget

    def _wrapped_eval(*args: Any, **kwargs: Any) -> Any:
        if kwargs.get("read_bytes_fn") is None:
            kwargs["read_bytes_fn"] = _failing_reader
        return real_eval(*args, **kwargs)

    monkeypatch.setattr(
        instruction_budget, "evaluate_instruction_budget", _wrapped_eval
    )

    before_tree = _snapshot_tree(repo)
    before_status = _git(repo, "status", "--porcelain=v1")

    outputs = _inspect_all_modes(repo)
    for mode_name in ("human", "json", "agent", "agent_verbose"):
        assert outputs[mode_name].returncode == 1

    json_ev = _find_evidence(outputs["json_payload"], "instruction_budget")
    verbose_ev = _find_evidence(outputs["agent_verbose_payload"], "instruction_budget")
    assert json_ev["status"] == "findings"
    assert json_ev["value"] == verbose_ev["value"]
    assert len(json_ev["value"]["unreadable_files"]) == 1
    assert json_ev["value"]["unreadable_files"][0]["path"] == "AGENTS.md"

    for payload in (outputs["json_payload"], outputs["agent_verbose_payload"]):
        diag = next(
            d
            for d in payload["diagnostics"]
            if d["rule"] == "doctor.instruction-file-unreadable"
        )
        assert diag["location"] == "AGENTS.md"
        assert diag["severity"] == "warning"
        assert "permissions" in diag["fix"]
        assert "frontmatter" not in diag["fix"]

    rem = doctor.build_remediation(probe.drift[0], repo)
    assert rem.command is None
    assert "permissions" in rem.detailed_fix
    assert "frontmatter" not in rem.detailed_fix

    compact = outputs["agent_payload"]
    assert compact["findings_by_severity"]["warning"] == 1
    assert any(
        d["rule"] == "doctor.instruction-file-unreadable"
        and d["location"] == "AGENTS.md"
        for d in compact["diagnostics"]
    )
    assert compact["next"] is None

    _assert_no_em_or_en_dashes(outputs["human"].stdout)
    _assert_no_leaks(outputs, forbidden_tokens=[PRIVATE_PROSE_SENTINEL, home_marker])
    assert _snapshot_tree(repo) == before_tree
    assert _git(repo, "status", "--porcelain=v1") == before_status


# ---------------------------------------------------------------------------
# 4. Limit states: verified (raised & exceeded), disabled, estimated, unknown
# ---------------------------------------------------------------------------


@pytest.mark.core
def test_limit_states_verified_raised_and_configured_exceeded(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Raised verified limit exits 0; exceeded verified limit uses 'configured' wording."""
    home_marker = "secret_home_verified_412"
    home = _isolate_home(monkeypatch, tmp_path, home_marker)
    repo = _init_healthy_repo(tmp_path / "verified_repo")

    (repo / "AGENTS.md").write_bytes(b"v" * 40000)
    _commit_all(repo, "add 40000-byte AGENTS.md")

    codex_cfg = home / ".codex" / "config.toml"
    codex_cfg.parent.mkdir(parents=True, exist_ok=True)
    codex_cfg.write_text("project_doc_max_bytes = 65536\n", encoding="utf-8")

    outputs_ok = _inspect_all_modes(repo)
    for mode_name in ("human", "json", "agent", "agent_verbose"):
        assert outputs_ok[mode_name].returncode == 0
    ev_ok = _find_evidence(outputs_ok["json_payload"], "instruction_budget")
    assert ev_ok["status"] == "clean"
    assert ev_ok["value"]["limit_state"] == instruction_budget.LIMIT_STATE_VERIFIED
    assert ev_ok["value"]["effective_limit_bytes"] == 65536
    assert ev_ok["value"]["excess_bytes"] == 0
    assert ev_ok["value"]["remaining_bytes"] == 25536
    assert "$HOME/.codex/config.toml" in ev_ok["value"]["limit_source_note"]
    _assert_no_leaks(outputs_ok, forbidden_tokens=[home_marker])

    # Now lower verified limit below file size -> exit 1 with "configured allowance"
    codex_cfg.write_text("project_doc_max_bytes = 16384\n", encoding="utf-8")
    outputs_warn = _inspect_all_modes(repo)
    for mode_name in ("human", "json", "agent", "agent_verbose"):
        assert outputs_warn[mode_name].returncode == 1
    diag = next(
        d
        for d in outputs_warn["json_payload"]["diagnostics"]
        if d["rule"] == "doctor.instruction-truncation-risk"
    )
    assert "The configured allowance is 16384." in diag["detail"]
    _assert_no_leaks(outputs_warn, forbidden_tokens=[home_marker])


@pytest.mark.core
def test_limit_state_disabled_exits_clean(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Disabled project_doc_max_bytes (<= 0) records disabled state and exits 0."""
    home_marker = "secret_home_disabled_523"
    home = _isolate_home(monkeypatch, tmp_path, home_marker)
    repo = _init_healthy_repo(tmp_path / "disabled_repo")

    (repo / "AGENTS.md").write_bytes(b"d" * 45000)
    _commit_all(repo, "add 45000-byte AGENTS.md")

    codex_cfg = home / ".codex" / "config.toml"
    codex_cfg.parent.mkdir(parents=True, exist_ok=True)
    codex_cfg.write_text("project_doc_max_bytes = 0\n", encoding="utf-8")

    outputs = _inspect_all_modes(repo)
    for mode_name in ("human", "json", "agent", "agent_verbose"):
        assert outputs[mode_name].returncode == 0

    ev = _find_evidence(outputs["json_payload"], "instruction_budget")
    assert ev["status"] == "clean"
    assert ev["value"]["limit_state"] == instruction_budget.LIMIT_STATE_DISABLED
    assert ev["value"]["effective_limit_bytes"] == 0
    assert ev["value"]["excess_bytes"] == 0
    assert ev["value"]["remaining_bytes"] is None
    assert ev["value"]["primary_cause"] == instruction_budget.PRIMARY_CAUSE_NONE
    assert "Allowance:   disabled (0 bytes)" in outputs["human"].stdout
    _assert_no_em_or_en_dashes(outputs["human"].stdout)
    _assert_no_leaks(outputs, forbidden_tokens=[home_marker])


@pytest.mark.core
def test_limit_state_unknown_host_does_not_fail_installation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """An unknown-cap host reports measurable bytes without failing aw doctor."""
    home_marker = "secret_home_unknown_634"
    home = _isolate_home(monkeypatch, tmp_path, home_marker)
    repo = _init_healthy_repo(tmp_path / "unknown_host_repo")

    (repo / "CLAUDE.md").write_bytes(b"c" * 42000)
    _commit_all(repo, "add 42000-byte CLAUDE.md")

    # Direct probe check
    direct = doctor.probe_instruction_budget(repo, host="claude", home_dir=home, env={})
    assert direct.host == "claude"
    assert direct.limit_state == instruction_budget.LIMIT_STATE_UNKNOWN
    assert direct.effective_limit_bytes is None
    assert direct.total_bytes == 42000
    assert direct.excess_bytes == 0
    assert direct.remaining_bytes is None
    assert direct.drift == []

    # End-to-end doctor check with host="claude"
    real_probe = doctor.probe_instruction_budget
    monkeypatch.setattr(
        doctor,
        "probe_instruction_budget",
        lambda repo_root, cwd=None: real_probe(
            repo_root, cwd=cwd, host="claude", home_dir=home, env={}
        ),
    )

    outputs = _inspect_all_modes(repo)
    for mode_name in ("human", "json", "agent", "agent_verbose"):
        assert outputs[mode_name].returncode == 0

    ev = _find_evidence(outputs["json_payload"], "instruction_budget")
    assert ev["status"] == "clean"
    assert ev["value"]["host"] == "claude"
    assert ev["value"]["limit_state"] == instruction_budget.LIMIT_STATE_UNKNOWN
    assert ev["value"]["effective_limit_bytes"] is None
    assert ev["value"]["total_bytes"] == 42000
    assert ev["value"]["excess_bytes"] == 0
    assert outputs["agent_payload"]["outcome"] == "clean"
    assert "unknown (no verified host cap)" in outputs["human"].stdout
    _assert_no_em_or_en_dashes(outputs["human"].stdout)
    _assert_no_leaks(outputs, forbidden_tokens=[home_marker])
