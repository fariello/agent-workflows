"""Core-tier behavioral tests for installed documentation parity classification.

IPD: 95yaz-jec51 (Set doccleanup, Order 01).
Covers:
- Single-source ScaffoldReadmeSpec / scaffold_readme_retired_hashes / iter_scaffold_readme_specs
  in agent_workflows.engine.
- Advisory info-severity rule registration and contrastive exit-code neutrality for
  doctor.doc-stock-outdated and doctor.doc-customized-drift.
- Fresh aw install parity cleanliness (all current, zero drift).
- Unmodified retired stock READMEs classified as known-stale with doctor.doc-stock-outdated
  and upgraded cleanly by aw install.
- Customized drifted READMEs classified as user-owned with doctor.doc-customized-drift and
  doctor.dangling-doc-reference while aw install preserves customized files byte-for-byte.
- Healthy customized copies of every scaffold README (including .agents/skills/ references)
  producing zero parity drift, plus build_remediation fallback safety on AGENTS.md and
  synthetic locations.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from agent_workflows import artifact_core as core
from agent_workflows import check_engine, doctor, engine, manifest
from agent_workflows import term as T
from tests import support

pytestmark = pytest.mark.core

# Real historical retired stock templates whose normalized hashes belong to
# engine.RETIRED_SCAFFOLD_README_HASHES["plans_pending"] and engine.RETIRED_RESEARCH_README_HASHES.
_RETIRED_PLANS_PENDING_README = """\
# plans/pending/

Implementation Plan Documents (IPDs) that are queued or under review/implementation.

Named `YYYYMMDD-HHMM-NN-<slug>.md`. Reviewed (optionally with `/plan-review`) and approved
by a human before execution. **Move to `executed/` ONLY after the change is implemented,
verified, and tested** (with a post-execution summary). If a plan is dropped instead of
run, retire it to `superseded/` or `not-executed/` - never leave an abandoned plan here.
"""

_RETIRED_RESEARCH_README = """\
# .agents/docs/research/

Durable research, technology surveys, or structured analysis that an agent relied on to support design and architecture decisions.

Named `YYYYMMDD-HHMM-NN-<slug>.md` (local time).

Unlike plans, research files do not follow a strict lifecycle status and stay as free-form reference materials. They should include a short provenance header indicating where the research came from.
"""


def _assert_no_typographic_dashes(text: str, label: str) -> None:
    assert "\u2014" not in text, f"{label} must not contain em dashes: {text!r}"
    assert "\u2013" not in text, f"{label} must not contain en dashes: {text!r}"


@pytest.fixture(scope="module")
def fresh_installed_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create one freshly aw-installed git repo per module and clone per test for speed."""
    base_dir = tmp_path_factory.mktemp("aw_doc_parity_base")
    repo = support.init_repo(base_dir / "repo")
    res = support.run_cli_inproc(
        [
            "install",
            ".",
            "--preset",
            "private-target",
            "-y",
            "--no-interactive",
        ],
        cwd=repo,
    )
    assert res.returncode == 0, f"aw install failed:\n{res.stdout}\n{res.stderr}"
    # Clear setup reminder and commit all installed files so the repo starts clean.
    setup_needed = repo / ".aw" / "setup-repo-needed.md"
    if setup_needed.exists():
        setup_needed.unlink()
    support.git(repo, "add", "-A")
    status = support.git(repo, "status", "--porcelain").stdout.strip()
    if status:
        support.git(repo, "commit", "-q", "-m", "Install aw baseline")
    return repo


def _clone_installed_repo(template_repo: Path, dst: Path) -> Path:
    shutil.copytree(template_repo, dst, symlinks=True)
    return dst


def test_engine_scaffold_readme_specs_and_retired_hashes_single_source(
    fresh_installed_template: Path,
) -> None:
    """iter_scaffold_readme_specs and scaffold_readme_retired_hashes expose all scaffold READMEs."""
    aw_retired = engine.scaffold_readme_retired_hashes("aw")
    legacy_retired = engine.scaffold_readme_retired_hashes("legacy")

    assert aw_retired[".aw/records/README.md"] == (
        engine.RETIRED_RECORDS_ROOT_README_HASHES
        | engine.RETIRED_AW_RECORDS_ROOT_README_HASHES
    )
    assert (
        legacy_retired[".agents/README.md"] == engine.RETIRED_RECORDS_ROOT_README_HASHES
    )
    assert (
        aw_retired[".aw/records/research/README.md"]
        == engine.RETIRED_RESEARCH_README_HASHES
    )
    assert (
        aw_retired[".aw/records/specs/README.md"] == engine.RETIRED_SPECS_README_HASHES
    )
    assert (
        aw_retired[".aw/records/comms/README.md"] == engine.RETIRED_COMMS_README_HASHES
    )
    assert (
        aw_retired[".aw/records/plans/README.md"]
        == engine.RETIRED_SCAFFOLD_README_HASHES["plans"]
    )
    assert (
        aw_retired[".aw/records/reviews/README.md"]
        == engine.RETIRED_SCAFFOLD_README_HASHES["reviews"]
    )
    assert ".aw/records/reviews/README.md" not in legacy_retired
    assert ".agents/reviews/README.md" not in legacy_retired

    aw_specs = engine.iter_scaffold_readme_specs(
        fresh_installed_template,
        source_root=support.SOURCE_WORKFLOWS,
        target_layout="aw",
    )
    aw_by_path = {s.rel_path: s for s in aw_specs}

    # Verify required aw-layout READMEs, inline comms spec, and empty retired hash sets.
    assert ".aw/records/README.md" in aw_by_path
    assert ".aw/records/plans/README.md" in aw_by_path
    for bucket in engine.PLAN_LIFECYCLE_SUBDIRS:
        assert f".aw/records/plans/{bucket}/README.md" in aw_by_path
    assert (
        aw_by_path[".aw/records/plans/executed/README.md"].retired_hashes == frozenset()
    )
    assert ".aw/records/research/README.md" in aw_by_path
    assert ".aw/records/specs/README.md" in aw_by_path
    assert ".aw/records/walkthroughs/README.md" in aw_by_path
    assert ".aw/records/prompt-library/README.md" in aw_by_path
    assert ".aw/records/prompts/README.md" in aw_by_path
    for bucket in engine.PROMPT_LIFECYCLE_SUBDIRS:
        assert f".aw/records/prompts/{bucket}/README.md" in aw_by_path
    assert ".aw/records/reviews/README.md" in aw_by_path
    assert (
        aw_by_path[".aw/records/reviews/README.md"].template_name == "reviews-README.md"
    )
    assert aw_by_path[".aw/records/reviews/README.md"].expected_bytes
    assert (
        aw_by_path[".aw/records/reviews/README.md"].retired_hashes
        == engine.RETIRED_SCAFFOLD_README_HASHES["reviews"]
    )
    assert ".aw/records/comms/README.md" in aw_by_path
    assert aw_by_path[".aw/records/comms/README.md"].template_name == ""
    assert aw_by_path[".aw/records/comms/README.md"].expected_bytes
    assert (
        aw_by_path[".aw/records/comms/README.md"].retired_hashes
        == engine.RETIRED_COMMS_README_HASHES
    )
    assert ".aw/inbox/README.md" in aw_by_path
    assert aw_by_path[".aw/inbox/README.md"].template_name == "aw-inbox-README.md"
    assert aw_by_path[".aw/inbox/README.md"].retired_hashes == frozenset()

    legacy_specs = engine.iter_scaffold_readme_specs(
        fresh_installed_template,
        source_root=support.SOURCE_WORKFLOWS,
        target_layout="legacy",
    )
    legacy_by_path = {s.rel_path: s for s in legacy_specs}
    assert ".agents/README.md" in legacy_by_path
    assert ".agents/docs/README.md" in legacy_by_path
    assert (
        legacy_by_path[".agents/docs/README.md"].template_name
        == "agents-docs-README.md"
    )
    assert legacy_by_path[".agents/docs/README.md"].retired_hashes == frozenset()
    assert ".aw/inbox/README.md" not in legacy_by_path
    assert ".aw/records/reviews/README.md" not in legacy_by_path
    assert ".agents/reviews/README.md" not in legacy_by_path


def test_fresh_install_reports_all_doc_parity_current_and_zero_drift(
    fresh_installed_template: Path, tmp_path: Path
) -> None:
    """Behavior (a): fresh aw install reports all doc_parity entries current with zero drift."""
    repo = _clone_installed_repo(fresh_installed_template, tmp_path / "fresh")

    entries, parity_drifts = doctor.probe_installed_doc_parity(
        repo, source_root=support.SOURCE_WORKFLOWS
    )
    assert len(entries) >= 15
    assert all(e.classification == "current" for e in entries)
    assert all(e.recommended_action == "none" for e in entries)
    assert parity_drifts == []
    assert doctor.probe_installed_doc_references(repo) == []

    empty_report = doctor.DoctorReport(
        repo_root=repo,
        git=doctor.GitProbeResult(),
        env=doctor.EnvironmentProbeResult(),
        attention=doctor.AttentionProbeResult(),
        artifacts=doctor.ArtifactsProbeResult(),
        sanitizer=doctor.SanitizerProbeResult(),
        doc_parity=entries,
        all_drift=parity_drifts,
    )
    rendered = doctor.render_human_report(empty_report, T.Term(color=False))
    assert "Installed Documentation Parity" not in rendered

    proc_json = support.run_cli_inproc(["doctor", "--json"], cwd=repo)
    assert proc_json.returncode == 0, proc_json.stdout + proc_json.stderr
    data_json = json.loads(proc_json.stdout)
    diags = data_json.get("diagnostics", [])
    assert not any(
        d.get("rule")
        in {
            "doctor.doc-stock-outdated",
            "doctor.doc-customized-drift",
            "doctor.dangling-doc-reference",
        }
        for d in diags
    )
    parity_ev = next(
        (e for e in data_json.get("evidence", []) if e.get("key") == "doc_parity"),
        None,
    )
    assert parity_ev is not None
    assert parity_ev["status"] == "clean"
    assert parity_ev["value"]["counts"]["known-stale"] == 0
    assert parity_ev["value"]["counts"]["user-owned"] == 0
    assert parity_ev["value"]["drifted_files"] == []


def test_retired_stock_readmes_classify_known_stale_and_aw_install_upgrades(
    fresh_installed_template: Path, tmp_path: Path
) -> None:
    """Behavior (b): unmodified retired stock READMEs emit doctor.doc-stock-outdated (info)
    and aw install upgrades them cleanly back to current."""
    # Confirm fixtures really match hashes in engine's retired sets.
    assert (
        manifest.hash_content(_RETIRED_PLANS_PENDING_README)
        in engine.RETIRED_SCAFFOLD_README_HASHES["plans_pending"]
    )
    assert (
        manifest.hash_content(_RETIRED_RESEARCH_README)
        in engine.RETIRED_RESEARCH_README_HASHES
    )

    repo = _clone_installed_repo(fresh_installed_template, tmp_path / "stale_stock")
    plans_pending = repo / ".aw" / "records" / "plans" / "pending" / "README.md"
    research_readme = repo / ".aw" / "records" / "research" / "README.md"
    plans_pending.write_text(_RETIRED_PLANS_PENDING_README, encoding="utf-8")
    research_readme.write_text(_RETIRED_RESEARCH_README, encoding="utf-8")
    support.git(
        repo,
        "add",
        ".aw/records/plans/pending/README.md",
        ".aw/records/research/README.md",
    )
    support.git(repo, "commit", "-q", "-m", "Seed retired stock READMEs")

    # Verify rule registry severity and contrastive drift_exit_code proof.
    assert check_engine.rule_spec("doctor.doc-stock-outdated").severity == "info"
    entries, parity_drifts = doctor.probe_installed_doc_parity(
        repo, source_root=support.SOURCE_WORKFLOWS
    )
    by_path = {e.path: e for e in entries}
    for rel in (
        ".aw/records/plans/pending/README.md",
        ".aw/records/research/README.md",
    ):
        assert by_path[rel].classification == "known-stale"
        assert by_path[rel].recommended_action == "aw install"

    stock_drifts = [d for d in parity_drifts if d.rule == "doctor.doc-stock-outdated"]
    assert len(stock_drifts) == 2
    assert all(d.severity == "info" for d in stock_drifts)
    assert core.drift_exit_code(stock_drifts) == 0
    warning_swapped = [
        core.Drift(d.location, d.rule, d.detail, severity="warning")
        for d in stock_drifts
    ]
    assert core.drift_exit_code(warning_swapped) == 1

    # Verify CLI JSON, Agent verbose, and human outputs.
    proc_json = support.run_cli_inproc(["doctor", "--json"], cwd=repo)
    assert proc_json.returncode == 0, proc_json.stdout + proc_json.stderr
    data_json = json.loads(proc_json.stdout)
    stock_diags = [
        d
        for d in data_json.get("diagnostics", [])
        if d.get("rule") == "doctor.doc-stock-outdated"
    ]
    assert len(stock_diags) == 2
    for diag in stock_diags:
        assert diag["severity"] == "info"
        assert "aw install" in (diag.get("fix") or "")
        _assert_no_typographic_dashes(diag.get("fix") or "", "stock-outdated fix")

    proc_agent = support.run_cli_inproc(["doctor", "--agent", "--verbose"], cwd=repo)
    assert proc_agent.returncode == 0, proc_agent.stdout + proc_agent.stderr
    data_agent = json.loads(proc_agent.stdout)
    agent_stock = [
        d
        for d in data_agent.get("diagnostics", [])
        if d.get("rule") == "doctor.doc-stock-outdated"
    ]
    assert len(agent_stock) == 2
    assert all(d["severity"] == "info" for d in agent_stock)

    stock_report = doctor.DoctorReport(
        repo_root=repo,
        git=doctor.GitProbeResult(),
        env=doctor.EnvironmentProbeResult(),
        attention=doctor.AttentionProbeResult(),
        artifacts=doctor.ArtifactsProbeResult(),
        sanitizer=doctor.SanitizerProbeResult(),
        doc_parity=entries,
        all_drift=parity_drifts,
    )
    rendered = doctor.render_human_report(stock_report, T.Term(color=False))
    assert "Installed Documentation Parity" in rendered
    assert "known-stale" in rendered
    assert "aw install" in rendered
    _assert_no_typographic_dashes(rendered, "human report for known-stale")

    # Dangling reference remediation on a known-stale README points to aw install.
    dangling_rem = doctor.build_remediation(
        core.Drift(
            ".aw/records/research/README.md",
            "doctor.dangling-doc-reference",
            ".agents/docs/missing.md",
            severity="info",
        ),
        repo,
    )
    assert dangling_rem.command is None
    assert "aw install" in dangling_rem.summary_fix
    assert "aw install" in dangling_rem.detailed_fix
    _assert_no_typographic_dashes(dangling_rem.summary_fix, "known-stale summary_fix")
    _assert_no_typographic_dashes(dangling_rem.detailed_fix, "known-stale detailed_fix")

    # Re-running aw install upgrades both retired stock READMEs back to current.
    inst = support.run_cli_inproc(
        [
            "install",
            ".",
            "--preset",
            "private-target",
            "-y",
            "--no-interactive",
            "--no-backup",
        ],
        cwd=repo,
    )
    assert inst.returncode == 0, inst.stdout + inst.stderr
    after_entries, after_drifts = doctor.probe_installed_doc_parity(
        repo, source_root=support.SOURCE_WORKFLOWS
    )
    after_by_path = {e.path: e for e in after_entries}
    assert (
        after_by_path[".aw/records/plans/pending/README.md"].classification == "current"
    )
    assert after_by_path[".aw/records/research/README.md"].classification == "current"
    assert after_drifts == []


def test_customized_drifted_readme_emits_customized_drift_and_survives_aw_install(
    fresh_installed_template: Path, tmp_path: Path
) -> None:
    """Behavior (c): customized drifted README emits doctor.doc-customized-drift and
    doctor.dangling-doc-reference at info severity (exit 0) and aw install preserves it byte-for-byte."""
    repo = _clone_installed_repo(fresh_installed_template, tmp_path / "custom_drift")
    plans_readme = repo / ".aw" / "records" / "plans" / "README.md"
    custom_content = (
        "# Project Plans Guide\n\n"
        "Repository-specific note: release trains freeze every Friday.\n\n"
        "See `.agents/workflows/index.md` and `.agents/docs/legacy-missing.md` for details.\n\n"
        "Generated index files live at `INDEX.md` under `.aw/records/docs/plans/`.\n"
        "Name new plans `YYYYMMDD-HHMM-NN-<slug>.md`.\n\n"
        "## Workflow history\n\n"
        "- 2026-01-01: custom note.\n"
    )
    plans_readme.write_text(custom_content, encoding="utf-8")
    support.git(repo, "add", ".aw/records/plans/README.md")
    support.git(repo, "commit", "-q", "-m", "Add customized drifted plans README")

    # Verify rule registry severity and contrastive drift_exit_code proof.
    assert check_engine.rule_spec("doctor.doc-customized-drift").severity == "info"
    entries, parity_drifts = doctor.probe_installed_doc_parity(
        repo, source_root=support.SOURCE_WORKFLOWS
    )
    by_path = {e.path: e for e in entries}
    entry = by_path[".aw/records/plans/README.md"]
    assert entry.classification == "user-owned"
    assert entry.recommended_action == "doc-cleanup"
    assert ".agents/workflows/index.md" in entry.legacy_agents_references
    assert ".agents/docs/legacy-missing.md" in entry.legacy_agents_references
    assert ".agents/docs/legacy-missing.md" in entry.dangling_references
    assert any("INDEX.md" in sig for sig in entry.boilerplate_signals)
    assert any("YYYYMMDD-HHMM-NN-" in sig for sig in entry.boilerplate_signals)
    assert any(".aw/records/docs/" in sig for sig in entry.boilerplate_signals)
    assert any("## Workflow history" in sig for sig in entry.boilerplate_signals)

    custom_drifts = [
        d for d in parity_drifts if d.rule == "doctor.doc-customized-drift"
    ]
    assert len(custom_drifts) == 1
    assert custom_drifts[0].severity == "info"
    assert core.drift_exit_code(custom_drifts) == 0
    assert (
        core.drift_exit_code(
            [
                core.Drift(
                    custom_drifts[0].location,
                    custom_drifts[0].rule,
                    custom_drifts[0].detail,
                    severity="warning",
                )
            ]
        )
        == 1
    )

    # Backward compatibility: probe_installed_doc_references returns only dangling-doc-reference.
    ref_drifts = doctor.probe_installed_doc_references(repo)
    assert ref_drifts
    assert all(d.rule == "doctor.dangling-doc-reference" for d in ref_drifts)

    # Verify CLI --json and --agent --verbose outputs.
    for argv in (["doctor", "--json"], ["doctor", "--agent", "--verbose"]):
        proc = support.run_cli_inproc(argv, cwd=repo)
        assert proc.returncode == 0, f"{argv} failed:\n{proc.stdout}\n{proc.stderr}"
        payload = json.loads(proc.stdout)
        diags = payload.get("diagnostics", [])
        cd_diags = [d for d in diags if d.get("rule") == "doctor.doc-customized-drift"]
        dang_diags = [
            d
            for d in diags
            if d.get("rule") == "doctor.dangling-doc-reference"
            and d.get("location") == ".aw/records/plans/README.md"
        ]
        assert (
            len(cd_diags) == 1
        ), f"{argv}: expected 1 customized-drift diag, got {cd_diags}"
        assert cd_diags[0]["severity"] == "info"
        cd_fix = cd_diags[0].get("fix") or ""
        assert "/aw-setup-repo docs" in cd_fix
        assert "aw docs cleanup" in cd_fix
        _assert_no_typographic_dashes(cd_fix, f"{argv} customized-drift fix")

        assert len(dang_diags) >= 1, f"{argv}: expected dangling-doc-reference diag"
        for dd in dang_diags:
            assert dd["severity"] == "info"
            dd_fix = dd.get("fix") or ""
            assert "/aw-setup-repo docs" in dd_fix
            assert "aw docs cleanup" in dd_fix
            _assert_no_typographic_dashes(dd_fix, f"{argv} dangling fix")

    # Verify human report renders parity section with remediation guidance and no em/en dashes.
    report = doctor.collect_doctor_report(repo)
    report_dict = report.to_dict()
    assert "doc_parity" in report_dict
    rendered = doctor.render_human_report(report, T.Term(color=False))
    assert "Installed Documentation Parity" in rendered
    assert "user-owned" in rendered
    assert "/aw-setup-repo docs" in rendered
    assert "aw docs cleanup" in rendered
    _assert_no_typographic_dashes(rendered, "human report for customized drift")

    # Non-destructive aw install guarantee: customized file survives byte-for-byte.
    expected_bytes = plans_readme.read_bytes()
    inst = support.run_cli_inproc(
        [
            "install",
            ".",
            "--preset",
            "private-target",
            "-y",
            "--no-interactive",
        ],
        cwd=repo,
    )
    assert inst.returncode == 0, inst.stdout + inst.stderr
    assert plans_readme.read_bytes() == expected_bytes


def test_healthy_customized_copies_and_remediation_fallbacks_have_zero_false_positives(
    fresh_installed_template: Path, tmp_path: Path
) -> None:
    """Behavior (d): healthy customized copies of every scaffold README emit zero drift,
    and build_remediation handles AGENTS.md, synthetic paths, and current files cleanly."""
    repo = _clone_installed_repo(fresh_installed_template, tmp_path / "healthy_custom")
    specs = engine.iter_scaffold_readme_specs(
        repo, source_root=support.SOURCE_WORKFLOWS, target_layout="aw"
    )
    expected_subset = {
        ".aw/records/plans/README.md",
        ".aw/records/research/README.md",
        ".aw/records/specs/README.md",
        ".aw/records/prompts/README.md",
        ".aw/records/prompts/pending/README.md",
        ".aw/records/reviews/README.md",
        ".aw/records/comms/README.md",
    }
    spec_paths = {s.rel_path for s in specs}
    assert expected_subset.issubset(spec_paths)

    # Ensure live .agents/skills/ exists so referencing it is valid too.
    (repo / ".agents" / "skills").mkdir(parents=True, exist_ok=True)

    custom_appendix = (
        "\n## Repository Notes\n\n"
        "Local team convention: review skill definitions under `.agents/skills/`.\n"
        "Historical note: INDEX.md is retired and no command writes STATUS.md.\n"
        "Pre-cutover legacy YYYYMMDD-HHMM-NN- filenames are still read.\n"
        "Records carry no `## Workflow history` section.\n\n"
        "```markdown\n"
        "# Example inside fenced code block\n"
        "INDEX.md and .aw/records/docs/ and YYYYMMDD-HHMM-NN- and ## Workflow history\n"
        "```\n"
    )

    modified_paths: list[str] = []
    for spec in specs:
        p = repo / spec.rel_path
        if p.is_file():
            p.write_text(
                p.read_text(encoding="utf-8") + custom_appendix, encoding="utf-8"
            )
            modified_paths.append(spec.rel_path)

    assert expected_subset.issubset(set(modified_paths))
    support.git(repo, "add", *modified_paths)
    support.git(
        repo,
        "commit",
        "-q",
        "-m",
        "Append healthy custom notes to all scaffold READMEs",
    )

    entries, parity_drifts = doctor.probe_installed_doc_parity(
        repo, source_root=support.SOURCE_WORKFLOWS
    )
    assert len(entries) == len(modified_paths)
    for entry in entries:
        assert entry.classification == "user-owned", f"{entry.path} expected user-owned"
        assert (
            entry.recommended_action == "none"
        ), f"{entry.path} unexpected action: {entry}"
        assert (
            entry.boilerplate_signals == []
        ), f"{entry.path} boilerplate false positive: {entry.boilerplate_signals}"
        assert (
            entry.legacy_agents_references == []
        ), f"{entry.path} legacy ref false positive: {entry.legacy_agents_references}"
        assert (
            entry.dangling_references == []
        ), f"{entry.path} dangling ref false positive: {entry.dangling_references}"

    assert parity_drifts == []
    assert doctor.probe_installed_doc_references(repo) == []

    # Verify build_remediation handling of AGENTS.md, synthetic paths, and current files.
    agents_rem = doctor.build_remediation(
        core.Drift(
            "AGENTS.md",
            "doctor.dangling-doc-reference",
            ".aw/missing.md",
            severity="info",
        ),
        repo,
    )
    assert agents_rem.command is None
    assert "aw install" in agents_rem.summary_fix
    assert "aw docs cleanup" not in agents_rem.summary_fix
    _assert_no_typographic_dashes(agents_rem.summary_fix, "AGENTS.md summary_fix")
    _assert_no_typographic_dashes(agents_rem.detailed_fix, "AGENTS.md detailed_fix")

    synthetic_rem = doctor.build_remediation(
        core.Drift(
            "loc/registered_info",
            "doctor.dangling-doc-reference",
            "missing/path.md",
            severity="info",
        ),
        repo,
    )
    assert synthetic_rem.command is None
    assert "aw docs cleanup" not in synthetic_rem.summary_fix
    assert "aw install" not in synthetic_rem.summary_fix
    _assert_no_typographic_dashes(synthetic_rem.summary_fix, "synthetic summary_fix")
    _assert_no_typographic_dashes(synthetic_rem.detailed_fix, "synthetic detailed_fix")

    # Restore one README to current and verify generic fallback without error.
    current_repo = _clone_installed_repo(
        fresh_installed_template, tmp_path / "current_fallback"
    )
    current_rem = doctor.build_remediation(
        core.Drift(
            ".aw/records/plans/README.md",
            "doctor.dangling-doc-reference",
            "missing/other.md",
            severity="info",
        ),
        current_repo,
    )
    assert current_rem.command is None
    assert "aw docs cleanup" not in current_rem.summary_fix
    assert "aw install" not in current_rem.summary_fix
    _assert_no_typographic_dashes(current_rem.summary_fix, "current summary_fix")
    _assert_no_typographic_dashes(current_rem.detailed_fix, "current detailed_fix")
