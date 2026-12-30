"""Core-tier behavioral tests for agent_workflows.doc_cleanup and `aw docs cleanup`.

IPD: 83pem-tug85 (Set doccleanup, Order 02).
Covers:
(a) Customized drifted READMEs with stale `.agents/` and `.aw/records/docs/` links,
    retired stock boilerplate (`INDEX.md`, `.aw/records/docs/`, `YYYYMMDD-HHMM-NN-`),
    and repository-specific notes: `aw doctor --json` classification and read-only
    `aw docs cleanup --json` preview without modifying disk.
(b) `aw docs cleanup --apply --yes --json` updates stale links and retired boilerplate,
    preserves repository-specific notes, live `.agents/skills/` links, and fenced blocks
    verbatim, leaves edits in `git diff` without committing, and reaches zero
    `doctor.dangling-doc-reference` findings in `aw doctor --json`.
(c) Idempotent second `aw docs cleanup --apply --yes --json` invocation produces
    `changed_files == []` and preserves bytes identically.
(d) Ambiguous broken links and custom-mixed sections (including custom-mixed paragraphs
    and `## Workflow history` with custom entries) are emitted in `ambiguous_items` and
    left untouched on disk; healthy customized copies of current templates (including
    `plans/README.md`, `research/README.md`, and inline `comms/README.md`) produce zero
    mechanical changes and zero ambiguous items.
(e) Unmodified retired stock READMEs appear in `stock_outdated` pointing to `aw install`
    without being overwritten by `doc_cleanup`, and `aw install` preserves customized
    READMEs byte-for-byte.
(f) Safety gates: dirty, untracked, and non-git targets fail closed at exit 1 with zero
    writes; `--apply --agent` and `--apply --json` without `--yes` refuse at exit 2 with
    zero writes; bare `aw docs --agent` emits schema-valid `cannot-run` at exit 2; zero
    em/en dashes and zero raw host paths in CLI output.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from agent_workflows import agent_schema, doc_cleanup, engine, manifest
from tests import support

pytestmark = pytest.mark.core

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


def _assert_no_raw_host_paths(text: str, repo: Path, label: str) -> None:
    assert str(repo) not in text, f"{label} leaked repo path: {text!r}"
    assert (
        str(repo.resolve()) not in text
    ), f"{label} leaked resolved repo path: {text!r}"
    assert "/home/" not in text, f"{label} leaked /home/ path: {text!r}"


@pytest.fixture(scope="module")
def fresh_installed_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create one freshly aw-installed git repo per module and clone per test for speed."""
    base_dir = tmp_path_factory.mktemp("aw_doc_cleanup_base")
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
    setup_needed = repo / ".aw" / "setup-repo-needed.md"
    if setup_needed.exists():
        setup_needed.unlink()
    (repo / ".agents" / "skills").mkdir(parents=True, exist_ok=True)
    (repo / ".agents" / "skills" / ".gitkeep").write_text("", encoding="utf-8")
    support.git(repo, "add", "-A")
    status = support.git(repo, "status", "--porcelain").stdout.strip()
    if status:
        support.git(repo, "commit", "-q", "-m", "Install aw baseline")
    return repo


def _clone_installed_repo(template_repo: Path, dst: Path) -> Path:
    shutil.copytree(template_repo, dst, symlinks=True)
    return dst


def test_mechanical_preview_apply_zero_dangling_and_idempotent_rerun(
    fresh_installed_template: Path, tmp_path: Path
) -> None:
    """Groups (a), (b), and (c): preview without writes, apply mechanical fixes keeping
    custom notes and fenced blocks verbatim, reach 0 dangling refs, and confirm idempotency."""
    repo = _clone_installed_repo(fresh_installed_template, tmp_path / "mech_cleanup")
    plans_readme = repo / ".aw" / "records" / "plans" / "README.md"
    research_readme = repo / ".aw" / "records" / "research" / "README.md"

    custom_plans = (
        "# Project Plans Guide\n\n"
        "Repository-specific note: release trains freeze every Friday at 15:00 UTC.\n\n"
        "See `.agents/workflows/index.md`, `.agents/plans/pending/README.md`, "
        "`.agents/docs/prompts/README.md`, and `.aw/records/docs/prompts/README.md`.\n"
        "Also consult `.agents/README.md` and live skills in `.agents/skills/`.\n\n"
        "Generated index files live at `INDEX.md` under `.aw/records/docs/plans/`.\n"
        "Name new plans `YYYYMMDD-HHMM-NN-<slug>.md`.\n\n"
        "## Workflow history\n\n"
        "- YYYY-MM-DD: <workflow> - <summary>\n\n"
        "## Local Examples\n\n"
        "```markdown\n"
        "Fenced example must stay untouched: `.agents/workflows/index.md` and `INDEX.md`.\n"
        "```\n"
    )
    custom_research = (
        "# Team Research Archive\n\n"
        "Custom team note: benchmark reports must link to hardware specs.\n\n"
        "See `.agents/docs/research/README.md`, `.agents/docs/specs/README.md`, "
        "`.agents/docs/walkthroughs/README.md`, `.agents/prompts/README.md`, "
        "`.agents/comms/README.md`, `.agents/inbox/README.md`, and "
        "`.aw/records/docs/specs/README.md`.\n"
    )
    plans_readme.write_text(custom_plans, encoding="utf-8")
    research_readme.write_text(custom_research, encoding="utf-8")
    support.git(
        repo,
        "add",
        ".aw/records/plans/README.md",
        ".aw/records/research/README.md",
    )
    support.git(repo, "commit", "-q", "-m", "Seed customized drifted READMEs")
    head_before = support.git(repo, "rev-parse", "HEAD").stdout.strip()

    # (a) aw doctor --json classifies drift and points to cleanup.
    doc_before = support.run_cli_inproc(["doctor", "--json"], cwd=repo)
    assert doc_before.returncode == 0, doc_before.stdout + doc_before.stderr
    doc_before_data = json.loads(doc_before.stdout)
    diags_before = doc_before_data.get("diagnostics", [])
    assert any(d.get("rule") == "doctor.doc-customized-drift" for d in diags_before)
    assert any(d.get("rule") == "doctor.dangling-doc-reference" for d in diags_before)
    for d in diags_before:
        if d.get("rule") == "doctor.doc-customized-drift":
            assert "/aw-setup-repo docs" in (d.get("fix") or "")
            assert "aw docs cleanup" in (d.get("fix") or "")

    # (a) Preview via aw docs cleanup --json does NOT modify disk.
    plans_bytes_before = plans_readme.read_bytes()
    research_bytes_before = research_readme.read_bytes()

    prev_json = support.run_cli_inproc(["docs", "cleanup", "--json"], cwd=repo)
    assert prev_json.returncode == 1, prev_json.stdout + prev_json.stderr
    _assert_no_typographic_dashes(prev_json.stdout, "preview --json")
    _assert_no_raw_host_paths(prev_json.stdout, repo, "preview --json")
    prev_payload = json.loads(prev_json.stdout)
    prev_data = prev_payload["data"]
    assert prev_data["applied"] is False
    assert sorted(prev_data["planned_files"]) == [
        ".aw/records/plans/README.md",
        ".aw/records/research/README.md",
    ]
    assert prev_data["changed_files"] == []
    assert prev_data["ambiguous_items"] == []
    assert prev_data["dangling_before"] > 0
    assert plans_readme.read_bytes() == plans_bytes_before
    assert research_readme.read_bytes() == research_bytes_before

    # Also verify --agent preview honors Section 11.3 (applied=False, --apply in next).
    prev_agent = support.run_cli_inproc(["docs", "cleanup", "--agent"], cwd=repo)
    assert prev_agent.returncode == 1, prev_agent.stdout + prev_agent.stderr
    _assert_no_raw_host_paths(prev_agent.stdout, repo, "preview --agent")
    prev_rec = json.loads(prev_agent.stdout.strip().splitlines()[-1])
    assert agent_schema.validate_agent_record(prev_rec) == []
    assert prev_rec["outcome"] == "preview"
    assert prev_rec["applied"] is False
    assert "--apply" in str(prev_rec.get("next") or "")

    # (b) Apply mechanical cleanup via aw docs cleanup --apply --yes --json.
    apply_res = support.run_cli_inproc(
        ["docs", "cleanup", "--apply", "--yes", "--json"], cwd=repo
    )
    assert apply_res.returncode == 0, apply_res.stdout + apply_res.stderr
    _assert_no_typographic_dashes(apply_res.stdout, "apply --json")
    _assert_no_raw_host_paths(apply_res.stdout, repo, "apply --json")
    apply_payload = json.loads(apply_res.stdout)
    apply_data = apply_payload["data"]
    assert apply_data["applied"] is True
    assert apply_data["changed_files"] == [
        ".aw/records/plans/README.md",
        ".aw/records/research/README.md",
    ]
    assert apply_data["ambiguous_items"] == []
    assert apply_data["dangling_before"] > 0
    assert apply_data["dangling_after"] == 0

    # Verify custom notes, live .agents/skills/, and fenced blocks survived verbatim,
    # while stale links and boilerplate were reconciled.
    updated_plans = plans_readme.read_text(encoding="utf-8")
    assert (
        "Repository-specific note: release trains freeze every Friday at 15:00 UTC."
        in updated_plans
    )
    assert "`.aw/system/workflows/index.md`" in updated_plans
    assert "`.aw/records/plans/pending/README.md`" in updated_plans
    assert "`.aw/records/prompt-library/README.md`" in updated_plans
    assert "`.aw/records/README.md`" in updated_plans
    assert "`.agents/skills/`" in updated_plans
    assert (
        "Fenced example must stay untouched: `.agents/workflows/index.md` and `INDEX.md`."
        in updated_plans
    )
    assert "Generated index files live at" not in updated_plans
    assert "Name new plans `YYYYMMDD-HHMM-NN-<slug>.md`." not in updated_plans
    assert "YYYYMMDD-<setid>-NN-<id6>-<slug>.ipd.md" in updated_plans
    assert "## Workflow history" not in updated_plans

    updated_research = research_readme.read_text(encoding="utf-8")
    assert (
        "Custom team note: benchmark reports must link to hardware specs."
        in updated_research
    )
    for expected_live in (
        "`.aw/records/research/README.md`",
        "`.aw/records/specs/README.md`",
        "`.aw/records/walkthroughs/README.md`",
        "`.aw/records/prompts/README.md`",
        "`.aw/records/comms/README.md`",
        "`.aw/inbox/README.md`",
    ):
        assert expected_live in updated_research

    # Edits remain in working tree for git diff review; no auto-commit happened.
    assert support.git(repo, "rev-parse", "HEAD").stdout.strip() == head_before
    diff_names = support.git(repo, "diff", "--name-only").stdout.strip().splitlines()
    assert sorted(diff_names) == [
        ".aw/records/plans/README.md",
        ".aw/records/research/README.md",
    ]

    # aw doctor --json confirms zero doctor.dangling-doc-reference and zero customized drift
    # (exit 1 here is solely from doctor.git-dirty on the two uncommitted working-tree edits).
    doc_after = support.run_cli_inproc(["doctor", "--json"], cwd=repo)
    assert doc_after.returncode in (0, 1), doc_after.stdout + doc_after.stderr
    diags_after = json.loads(doc_after.stdout).get("diagnostics", [])
    assert not any(
        d.get("rule") == "doctor.dangling-doc-reference" for d in diags_after
    ), f"Unexpected dangling refs after cleanup: {diags_after}"
    assert not any(
        d.get("rule") == "doctor.doc-customized-drift" for d in diags_after
    ), f"Unexpected customized drift after cleanup: {diags_after}"
    assert all(d.get("rule") == "doctor.git-dirty" for d in diags_after)

    # (c) Second invocation is idempotent: zero file changes, identical bytes.
    plans_after_first = plans_readme.read_bytes()
    research_after_first = research_readme.read_bytes()
    second_res = support.run_cli_inproc(
        ["docs", "cleanup", "--apply", "--yes", "--json"], cwd=repo
    )
    assert second_res.returncode == 0, second_res.stdout + second_res.stderr
    second_data = json.loads(second_res.stdout)["data"]
    assert second_data["applied"] is True
    assert second_data["changed_files"] == []
    assert second_data["mechanical_changes"] == []
    assert second_data["ambiguous_items"] == []
    assert second_data["dangling_after"] == 0
    assert plans_readme.read_bytes() == plans_after_first
    assert research_readme.read_bytes() == research_after_first


def test_ambiguous_items_preserved_and_healthy_customized_templates_untouched(
    fresh_installed_template: Path, tmp_path: Path
) -> None:
    """Group (d): healthy customized copies of current templates (including inline comms)
    produce zero mechanical changes and zero ambiguous items; ambiguous broken links and
    custom-mixed sections stay untouched and are reported in ambiguous_items."""
    repo = _clone_installed_repo(
        fresh_installed_template, tmp_path / "ambiguous_and_healthy"
    )

    # Part 1: Healthy customized copies of current templates (including inline comms/README.md).
    custom_note = (
        "\n## Repository Notes\n\n"
        "Local team note: check `.agents/skills/` for active project skills.\n"
    )
    targets = [
        ".aw/records/plans/README.md",
        ".aw/records/research/README.md",
        ".aw/records/comms/README.md",
    ]
    before_bytes = {}
    for rel in targets:
        p = repo / rel
        p.write_text(p.read_text(encoding="utf-8") + custom_note, encoding="utf-8")
        before_bytes[rel] = p.read_bytes()
    support.git(repo, "add", *targets)
    support.git(repo, "commit", "-q", "-m", "Add healthy custom notes")

    report = doc_cleanup.plan_doc_cleanup(repo, source_root=support.SOURCE_WORKFLOWS)
    assert report.planned_files == []
    assert report.mechanical_changes == []
    assert report.ambiguous_items == []
    assert report.stock_outdated == []
    assert report.dangling_before == 0

    healthy_cli = support.run_cli_inproc(["docs", "cleanup", "--json"], cwd=repo)
    assert healthy_cli.returncode == 0, healthy_cli.stdout + healthy_cli.stderr
    for rel, raw in before_bytes.items():
        assert (repo / rel).read_bytes() == raw

    # Part 2: Ambiguous broken links and custom-mixed sections in the same repo.
    plans_readme = repo / ".aw" / "records" / "plans" / "README.md"
    mixed_content = (
        "# Custom Plans Policy\n\n"
        "See `.agents/workflows/index.md` for live workflows.\n"
        "Broken legacy link `.agents/docs/legacy-missing.md` and missing `.aw/records/ghost.md`.\n\n"
        "Our release team checks `INDEX.md` every Friday before tagging production.\n\n"
        "## Workflow history\n\n"
        "- 2026-01-01: custom team freeze note.\n"
    )
    plans_readme.write_text(mixed_content, encoding="utf-8")
    support.git(repo, "add", ".aw/records/plans/README.md")
    support.git(
        repo, "commit", "-q", "-m", "Add ambiguous links and custom-mixed prose"
    )

    res = support.run_cli_inproc(
        ["docs", "cleanup", "--apply", "--yes", "--json"], cwd=repo
    )
    # Exit 1 because ambiguous items remain even though the safe link updated.
    assert res.returncode == 1, res.stdout + res.stderr
    data = json.loads(res.stdout)["data"]
    assert data["applied"] is True
    assert data["changed_files"] == [".aw/records/plans/README.md"]

    amb_items = data["ambiguous_items"]
    amb_kinds = {item["kind"] for item in amb_items}
    assert "custom-mixed-section" in amb_kinds
    assert "unmapped-legacy-link" in amb_kinds
    assert "dangling-link" in amb_kinds
    assert all(item["template_reference"] == "plans-README.md" for item in amb_items)

    # Mechanical rewrite happened on the resolvable link, while ambiguous prose stayed verbatim.
    after_text = plans_readme.read_text(encoding="utf-8")
    assert "`.aw/system/workflows/index.md`" in after_text
    assert "`.agents/docs/legacy-missing.md`" in after_text
    assert "`.aw/records/ghost.md`" in after_text
    assert (
        "Our release team checks `INDEX.md` every Friday before tagging production."
        in after_text
    )
    assert "## Workflow history\n\n- 2026-01-01: custom team freeze note." in after_text


def test_stock_outdated_separation_and_non_destructive_aw_install(
    fresh_installed_template: Path, tmp_path: Path
) -> None:
    """Group (e): unmodified retired stock READMEs report in stock_outdated pointing to
    aw install without being overwritten by doc_cleanup, and aw install preserves customized READMEs."""
    assert (
        manifest.hash_content(_RETIRED_PLANS_PENDING_README)
        in engine.RETIRED_SCAFFOLD_README_HASHES["plans_pending"]
    )
    assert (
        manifest.hash_content(_RETIRED_RESEARCH_README)
        in engine.RETIRED_RESEARCH_README_HASHES
    )

    repo = _clone_installed_repo(fresh_installed_template, tmp_path / "stock_sep")
    pending_readme = repo / ".aw" / "records" / "plans" / "pending" / "README.md"
    research_readme = repo / ".aw" / "records" / "research" / "README.md"
    plans_readme = repo / ".aw" / "records" / "plans" / "README.md"

    pending_readme.write_text(_RETIRED_PLANS_PENDING_README, encoding="utf-8")
    research_readme.write_text(_RETIRED_RESEARCH_README, encoding="utf-8")
    custom_plans = (
        plans_readme.read_text(encoding="utf-8")
        + "\n## Custom Release Notes\n\nKeep this section across `aw install` runs.\n"
    )
    plans_readme.write_text(custom_plans, encoding="utf-8")
    support.git(
        repo,
        "add",
        ".aw/records/plans/pending/README.md",
        ".aw/records/research/README.md",
        ".aw/records/plans/README.md",
    )
    support.git(repo, "commit", "-q", "-m", "Seed retired stock and customized READMEs")

    pending_before = pending_readme.read_bytes()
    research_before = research_readme.read_bytes()
    custom_before = plans_readme.read_bytes()

    # doc_cleanup reports stock_outdated pointing to aw install and does NOT overwrite them.
    report = doc_cleanup.apply_doc_cleanup(repo, source_root=support.SOURCE_WORKFLOWS)
    assert report.applied is True
    assert report.changed_files == []
    assert [s.path for s in report.stock_outdated] == [
        ".aw/records/plans/pending/README.md",
        ".aw/records/research/README.md",
    ]
    assert all(s.recommended_action == "aw install" for s in report.stock_outdated)
    assert pending_readme.read_bytes() == pending_before
    assert research_readme.read_bytes() == research_before
    assert plans_readme.read_bytes() == custom_before

    # aw install upgrades the retired stock READMEs while preserving the customized README.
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
    assert plans_readme.read_bytes() == custom_before
    after_report = doc_cleanup.plan_doc_cleanup(
        repo, source_root=support.SOURCE_WORKFLOWS
    )
    assert after_report.stock_outdated == []
    assert after_report.planned_files == []


def test_safety_gates_dirty_untracked_non_git_and_machine_confirmation(
    fresh_installed_template: Path, tmp_path: Path
) -> None:
    """Group (f): dirty, untracked, and non-git targets fail closed at exit 1 with zero writes;
    --apply without --yes under --agent/--json refuses at exit 2; bare `aw docs --agent`
    emits schema-valid cannot-run at exit 2."""
    repo = _clone_installed_repo(fresh_installed_template, tmp_path / "gates")
    plans_readme = repo / ".aw" / "records" / "plans" / "README.md"
    drifted_text = (
        "# Dirty Plans Guide\n\n" "See `.agents/workflows/index.md` for workflows.\n"
    )
    plans_readme.write_text(drifted_text, encoding="utf-8")
    dirty_bytes = plans_readme.read_bytes()

    # 1. Dirty target file (uncommitted local edits) -> exit 1, zero files modified.
    dirty_res = support.run_cli_inproc(
        ["docs", "cleanup", "--apply", "--yes", "--json"], cwd=repo
    )
    assert dirty_res.returncode == 1, dirty_res.stdout + dirty_res.stderr
    _assert_no_raw_host_paths(dirty_res.stdout, repo, "dirty refusal --json")
    dirty_data = json.loads(dirty_res.stdout)["data"]
    assert dirty_data["applied"] is False
    assert dirty_data["changed_files"] == []
    assert dirty_data["blocked_reason"]
    assert ".aw/records/plans/README.md" in dirty_data["dirty_paths"]
    assert plans_readme.read_bytes() == dirty_bytes

    # 2. Commit drifted file, then verify --apply without --yes refuses at exit 2 (zero writes).
    support.git(repo, "add", ".aw/records/plans/README.md")
    support.git(repo, "commit", "-q", "-m", "Commit drifted README")

    ref_agent = support.run_cli_inproc(
        ["docs", "cleanup", "--apply", "--agent"], cwd=repo
    )
    assert ref_agent.returncode == 2, ref_agent.stdout + ref_agent.stderr
    _assert_no_raw_host_paths(ref_agent.stdout, repo, "confirm refusal --agent")
    ref_rec = json.loads(ref_agent.stdout.strip().splitlines()[-1])
    assert agent_schema.validate_agent_record(ref_rec) == []
    assert ref_rec["kind"] == "error"
    assert ref_rec["outcome"] == "cannot-run"
    assert ref_rec["exit"] == 2
    assert plans_readme.read_bytes() == dirty_bytes

    ref_json = support.run_cli_inproc(
        ["docs", "cleanup", "--apply", "--json"], cwd=repo
    )
    assert ref_json.returncode == 2, ref_json.stdout + ref_json.stderr
    assert plans_readme.read_bytes() == dirty_bytes

    # 3. Bare `aw docs --agent` emits schema-valid cannot-run error at exit 2,
    # and help text contains zero em or en dashes.
    bare_agent = support.run_cli_inproc(["docs", "--agent"], cwd=repo)
    assert bare_agent.returncode == 2, bare_agent.stdout + bare_agent.stderr
    bare_rec = json.loads(bare_agent.stdout.strip().splitlines()[-1])
    assert agent_schema.validate_agent_record(bare_rec) == []
    assert bare_rec["kind"] == "error"
    assert bare_rec["outcome"] == "cannot-run"
    assert bare_rec["next"] == "aw docs cleanup"

    for help_argv in (["docs", "--help"], ["docs", "cleanup", "--help"]):
        help_res = support.run_cli_inproc(help_argv, cwd=repo)
        assert help_res.returncode == 0
        _assert_no_typographic_dashes(help_res.stdout, " ".join(help_argv))

    # 4. Untracked target file -> exit 1, zero files modified.
    support.git(repo, "rm", "--cached", "-q", ".aw/records/plans/README.md")
    support.git(repo, "commit", "-q", "-m", "Untrack plans README")
    untracked_res = support.run_cli_inproc(
        ["docs", "cleanup", "--apply", "--yes", "--json"], cwd=repo
    )
    assert untracked_res.returncode == 1, untracked_res.stdout + untracked_res.stderr
    untracked_data = json.loads(untracked_res.stdout)["data"]
    assert untracked_data["applied"] is False
    assert untracked_data["changed_files"] == []
    assert ".aw/records/plans/README.md" in untracked_data["dirty_paths"]
    assert plans_readme.read_bytes() == dirty_bytes

    # 5. Non-git directory (remove .git) -> exit 1, zero files modified.
    support.rmtree_readonly(repo / ".git")
    nongit_res = support.run_cli_inproc(
        ["docs", "cleanup", "--apply", "--yes", "--json"], cwd=repo
    )
    assert nongit_res.returncode == 1, nongit_res.stdout + nongit_res.stderr
    nongit_data = json.loads(nongit_res.stdout)["data"]
    assert nongit_data["applied"] is False
    assert nongit_data["changed_files"] == []
    assert ".aw/records/plans/README.md" in nongit_data["dirty_paths"]
    assert plans_readme.read_bytes() == dirty_bytes
