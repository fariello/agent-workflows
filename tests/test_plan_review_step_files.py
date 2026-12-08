"""Tests asserting on installed plan-review step files and workflow contracts (IPD 17wuj-buc76)."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import pytest

from agent_workflows import engine, manifest, plan_readiness
from tests.support import git, init_repo, run_cli, run_cli_inproc

pytestmark = pytest.mark.core

ROUTED_ASKME_WORKFLOWS = (
    "spec-review/spec-review.md",
    "plan-review/steps/s5-questions.md",
    "plan-review-long/03-resolve-and-finalize.md",
    "spec/spec.md",
    "advise/advise.md",
    "release-review/00-run-protocol.md",
    "release-review/07-implementation.md",
    "release-review/09-release-execution.md",
    "getting-started/getting-started.md",
    "assess/assess.md",
    "assess-all/assess-all.md",
    "assess/lenses/local-leaks.md",
    "assess/lenses/accessibility.md",
    "assess/lenses/prose.md",
    "migrate/migrate.md",
    "whatnext/whatnext.md",
    "setup-repo/setup-repo.md",
    "benchmark/benchmark.md",
    "scaffold/scaffold.md",
    "release-notes/release-notes.md",
    "incident/incident.md",
    "research-prompt/research-prompt.md",
    "handoff/handoff.md",
)


@pytest.fixture(scope="module")
def installed_repo():
    with tempfile.TemporaryDirectory() as tmp_str:
        tmp_dir = Path(tmp_str)
        repo = init_repo(tmp_dir / "target")
        (repo / "README.md").write_text("initial\n", encoding="utf-8")
        git(repo, "add", "README.md")
        git(repo, "commit", "-m", "initial")

        env = os.environ.copy()
        env["HOME"] = str(tmp_dir)
        env["AW_NO_REEXEC"] = "1"

        proc = run_cli("install", "-y", str(repo), env=env)
        assert proc.returncode == 0, f"aw install failed: {proc.stderr}\n{proc.stdout}"

        yield repo


def test_installed_plan_review_step_files_exist(installed_repo: Path) -> None:
    """Property (a): every step file named in installed plan-review.md exists under plan-review/steps/."""
    workflows_dir = installed_repo / ".aw" / "system" / "workflows"
    plan_review_file = workflows_dir / "plan-review" / "plan-review.md"
    assert plan_review_file.is_file(), f"Missing installed {plan_review_file}"

    content = plan_review_file.read_text(encoding="utf-8")
    step_refs = re.findall(r"steps/([a-z0-9_-]+\.md)", content)
    assert (
        len(step_refs) > 0
    ), "No step file references found in installed plan-review.md"

    unique_steps = sorted(set(step_refs))
    steps_dir = workflows_dir / "plan-review" / "steps"
    assert steps_dir.is_dir(), f"Missing steps directory {steps_dir}"

    for step_file in unique_steps:
        target_path = steps_dir / step_file
        assert (
            target_path.is_file()
        ), f"Named step file {step_file} not found at {target_path}"


def test_installed_tier_and_rereview_markers(installed_repo: Path) -> None:
    """Property (b): steps/t-tier.md ends with AW-TIER: and steps/s6-rereview.md names both AW-REVIEW markers."""
    workflows_dir = installed_repo / ".aw" / "system" / "workflows"
    t_tier = workflows_dir / "plan-review" / "steps" / "t-tier.md"
    assert t_tier.is_file(), f"Missing {t_tier}"
    tier_content = t_tier.read_text(encoding="utf-8").strip()
    assert re.search(
        r"AW-TIER:\s*<simple\|standard\|complex>", tier_content
    ), f"AW-TIER marker format not found in {t_tier}"

    s6_rereview = workflows_dir / "plan-review" / "steps" / "s6-rereview.md"
    assert s6_rereview.is_file(), f"Missing {s6_rereview}"
    rereview_content = s6_rereview.read_text(encoding="utf-8")
    assert (
        "AW-REVIEW: AGAIN" in rereview_content
    ), f"AW-REVIEW: AGAIN marker not found in {s6_rereview}"
    assert (
        "AW-REVIEW: DONE" in rereview_content
    ), f"AW-REVIEW: DONE marker not found in {s6_rereview}"


def test_installed_finalize_contains_verdicts(installed_repo: Path) -> None:
    """Property (c): steps/s7-finalize.md contains each token of plan_readiness.VERDICTS."""
    workflows_dir = installed_repo / ".aw" / "system" / "workflows"
    s7_finalize = workflows_dir / "plan-review" / "steps" / "s7-finalize.md"
    assert s7_finalize.is_file(), f"Missing {s7_finalize}"
    finalize_content = s7_finalize.read_text(encoding="utf-8")

    for verdict_token in plan_readiness.VERDICTS:
        assert (
            verdict_token in finalize_content
        ), f"Verdict token {verdict_token!r} from plan_readiness.VERDICTS not found in {s7_finalize}"


def test_installed_askme_contains_five_level_recommendations(
    installed_repo: Path,
) -> None:
    """Property (d): installed askme/askme.md contains very weak and very strong."""
    workflows_dir = installed_repo / ".aw" / "system" / "workflows"
    askme_file = workflows_dir / "askme" / "askme.md"
    assert askme_file.is_file(), f"Missing {askme_file}"
    askme_content = askme_file.read_text(encoding="utf-8")

    assert "very weak" in askme_content, f"'very weak' not found in {askme_file}"
    assert "very strong" in askme_content, f"'very strong' not found in {askme_file}"


def test_installed_workflows_route_through_askme_with_resolving_links(
    installed_repo: Path,
) -> None:
    """Every routed workflow installed under .aw/system/workflows/ links to askme/askme.md via a resolving relative path."""
    assert (
        len(ROUTED_ASKME_WORKFLOWS) == 23
    ), f"Expected 23 routed workflows, got {len(ROUTED_ASKME_WORKFLOWS)}"
    workflows_dir = installed_repo / ".aw" / "system" / "workflows"
    expected_askme = (workflows_dir / "askme" / "askme.md").resolve()
    assert (
        expected_askme.is_file()
    ), f"Missing installed askme workflow: {expected_askme}"

    for rel_path in ROUTED_ASKME_WORKFLOWS:
        wf_file = workflows_dir / rel_path
        assert wf_file.is_file(), f"Missing installed workflow: {wf_file}"

        content = wf_file.read_text(encoding="utf-8")
        refs = re.findall(r"`([^`]*askme/askme\.md)`", content)
        assert (
            len(refs) >= 1
        ), f"No backticked askme/askme.md reference found in installed {rel_path}"

        for ref in refs:
            assert (
                not Path(ref).is_absolute() and ref.startswith("../")
            ), f"Expected relative '../' path to askme/askme.md in {rel_path}, got {ref!r}"
            resolved = (wf_file.parent / ref).resolve()
            assert (
                resolved == expected_askme
            ), f"Reference {ref!r} in {rel_path} resolved to {resolved}, expected {expected_askme}"


def test_installed_review_workflows_drop_batching_and_keep_ownership_rules(
    installed_repo: Path,
) -> None:
    """Installed spec-review, plan-review, and plan-review-long drop 'one to three' batching while keeping ownership and non-interactive rules."""
    workflows_dir = installed_repo / ".aw" / "system" / "workflows"
    review_expectations = (
        (
            "spec-review/spec-review.md",
            (
                "Reversible: no",
                "### Decisions",
                "### 3.3 Non-interactive exception",
                "REVIEWED - OPEN QUESTIONS",
            ),
        ),
        (
            "plan-review/steps/s5-questions.md",
            (
                "Reversible: no",
                "### Decisions",
                "### 3.3 Non-interactive exception",
                "REVIEWED - OPEN QUESTIONS",
                "NO-GO",
            ),
        ),
        (
            "plan-review-long/03-resolve-and-finalize.md",
            (
                "Reversible: no",
                "- Blocking: yes",
                "non-interactive",
                "REVIEWED - OPEN QUESTIONS",
                "NO-GO",
            ),
        ),
    )

    for rel_path, required_markers in review_expectations:
        wf_file = workflows_dir / rel_path
        assert wf_file.is_file(), f"Missing installed workflow: {wf_file}"
        content = wf_file.read_text(encoding="utf-8")
        assert (
            "one to three" not in content.lower()
        ), f"Conflicting 'one to three' batching text still present in installed {rel_path}"
        assert (
            "one decision at a time" in content.lower()
        ), f"Missing single-decision askme routing text in installed {rel_path}"
        for marker in required_markers:
            assert (
                marker in content
            ), f"Expected rule marker {marker!r} missing from installed {rel_path}"


def test_install_update_refreshes_agents_pointer_and_review_workflow_routing() -> None:
    """Updating an installed target repo refreshes both AGENTS.md#aw:pointer (consent case 1) and stale review workflows."""
    with tempfile.TemporaryDirectory() as tmp_str:
        tmp_dir = Path(tmp_str)
        repo = init_repo(tmp_dir / "target")
        (repo / "README.md").write_text("initial\n", encoding="utf-8")
        git(repo, "add", "README.md")
        git(repo, "commit", "-m", "initial")

        env = os.environ.copy()
        env["HOME"] = str(tmp_dir)
        env["AW_NO_REEXEC"] = "1"

        initial_proc = run_cli_inproc("install", "-y", str(repo), env=env)
        assert (
            initial_proc.returncode == 0
        ), f"Initial aw install failed: {initial_proc.stderr}\n{initial_proc.stdout}"

        agents_md = repo / "AGENTS.md"
        manifest_path = manifest.resolve_manifest_path(repo)
        spec_review_file = (
            repo / ".aw" / "system" / "workflows" / "spec-review" / "spec-review.md"
        )
        s5_questions_file = (
            repo
            / ".aw"
            / "system"
            / "workflows"
            / "plan-review"
            / "steps"
            / "s5-questions.md"
        )

        # Seed pre-change AGENTS.md#aw:pointer and matching recorded hash (consent case 1)
        pre_change_pointer = (
            "## Agent workflows\n\n"
            "### Guidelines for Antigravity & Other Agents\n"
            'When the user says "use /askme", read and apply `.aw/system/workflows/askme/askme.md`.\n'
        )
        parsed = engine.parse_aw_block(agents_md.read_text(encoding="utf-8"))
        assert parsed.found, "Initial AGENTS.md must contain an aw:block"
        seeded_sections = [
            engine.AwSection(
                slug=sec.slug,
                lines=(
                    pre_change_pointer.splitlines()
                    if sec.slug == "pointer"
                    else sec.body.splitlines()
                ),
            )
            for sec in parsed.sections
        ]
        rendered_block = engine.render_aw_block(seeded_sections).rstrip("\n")
        pieces = []
        if parsed.before.strip("\n"):
            pieces.append(parsed.before.rstrip("\n"))
        pieces.append(rendered_block)
        if parsed.after.strip("\n"):
            pieces.append(parsed.after.lstrip("\n").rstrip("\n"))
        seeded_agents = "\n\n".join(pieces) + "\n"
        agents_md.write_text(seeded_agents, encoding="utf-8")

        parsed_seeded = engine.parse_aw_block(seeded_agents)
        seeded_pointer_sec = next(
            s for s in parsed_seeded.sections if s.slug == "pointer"
        )
        m = manifest.load(manifest_path)
        m.record(
            "AGENTS.md#aw:pointer",
            seeded_pointer_sec.body,
            kind="section",
            host="",
            logical_id="pointer",
        )
        manifest.save(m, manifest_path)

        # Seed pre-change review workflow bodies with legacy "one to three" batching text
        spec_review_file.write_text(
            "# Spec Review\n\n### 3.2 Ask interactively\nIn an interactive run, ask one to three related questions per prompt.\n",
            encoding="utf-8",
        )
        s5_questions_file.write_text(
            "# Check S5: Resolve Open Questions\n\n### 3.2 Ask interactively\nIn an interactive run, ask one to three related questions per prompt.\n",
            encoding="utf-8",
        )

        # Sanity-check seeded pre-change state
        assert "mandatory shared procedure" not in agents_md.read_text(encoding="utf-8")
        assert "one to three" in spec_review_file.read_text(encoding="utf-8").lower()
        assert "one to three" in s5_questions_file.read_text(encoding="utf-8").lower()

        # Run update install via CLI
        update_proc = run_cli_inproc("install", "-y", str(repo), env=env)
        assert (
            update_proc.returncode == 0
        ), f"Update aw install failed: {update_proc.stderr}\n{update_proc.stdout}"

        updated_agents = agents_md.read_text(encoding="utf-8")
        updated_spec_review = spec_review_file.read_text(encoding="utf-8")
        updated_s5_questions = s5_questions_file.read_text(encoding="utf-8")

        assert (
            "`.aw/system/workflows/askme/askme.md` is the mandatory shared procedure whenever you ask the human a substantive project question"
            in updated_agents
        ), "Updated AGENTS.md must carry mandatory proactive askme routing"
        assert (
            "The user must not have to invoke `/askme`" in updated_agents
        ), "Updated AGENTS.md must state the user need not invoke /askme"
        assert (
            "`../askme/askme.md`" in updated_spec_review
        ), "Updated spec-review/spec-review.md must route through ../askme/askme.md"
        assert (
            "one to three" not in updated_spec_review.lower()
        ), "Updated spec-review/spec-review.md must remove 'one to three' batching"
        assert (
            "`../../askme/askme.md`" in updated_s5_questions
        ), "Updated plan-review/steps/s5-questions.md must route through ../../askme/askme.md"
        assert (
            "one to three" not in updated_s5_questions.lower()
        ), "Updated plan-review/steps/s5-questions.md must remove 'one to three' batching"
        assert (
            "has manual modifications" not in update_proc.stdout
        ), f"Consent-case-1 update should not report manual modifications:\n{update_proc.stdout}"
