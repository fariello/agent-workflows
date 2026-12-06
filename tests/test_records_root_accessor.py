"""Subprocess and unit tests for records root accessor and home records backend.

Validates IPD 45jic-huq42 (Set cleantgt).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import pytest

from agent_workflows import artifact_meta, meta_cli, project_context
from tests.record_builder import RecordBuilder

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_aw(
    args: list[str],
    *,
    cwd: Path,
    home: Path,
    aw_home: Path,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run `agent_workflows` in a subprocess with isolated environment."""
    run_env = os.environ.copy()
    run_env["HOME"] = str(home)
    run_env["AW_HOME"] = str(aw_home)
    run_env.pop("XDG_CONFIG_HOME", None)
    run_env.pop("AW_CONFIG_DIR", None)
    run_env["AW_NO_REEXEC"] = "1"
    existing_pp = run_env.get("PYTHONPATH", "")
    run_env["PYTHONPATH"] = (
        f"{REPO_ROOT}:{existing_pp}" if existing_pp else str(REPO_ROOT)
    )
    if env:
        run_env.update(env)

    cmd = [sys.executable, "-m", "agent_workflows", *args]
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        env=run_env,
        capture_output=True,
        text=True,
    )


@pytest.fixture
def home_records_env(tmp_path: Path):
    """Set up a target repo with stored records_backend: home and isolated AW_HOME."""
    target = tmp_path / "target"
    target.mkdir()
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    home = tmp_path / "home"
    home.mkdir()

    cfg_dir = target / ".aw" / "config"
    cfg_dir.mkdir(parents=True)
    (cfg_dir / "project.json").write_text(
        json.dumps(
            {
                "preset": "private-target",
                "delivery_mode": "tracked",
                "records_backend": "home",
            }
        ),
        encoding="utf-8",
    )

    subprocess.run(
        ["git", "init", "-b", "main"], cwd=target, check=True, capture_output=True
    )
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=target, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=target, check=True
    )
    subprocess.run(["git", "add", ".aw/config/project.json"], cwd=target, check=True)
    subprocess.run(
        ["git", "commit", "-m", "initial commit"],
        cwd=target,
        check=True,
        capture_output=True,
    )

    return target, home, aw_home


def test_home_records_reproduction_specs(home_records_env):
    """Specs writer already respects resolver and writes to AW_HOME (proving fixture sound)."""
    target, home, aw_home = home_records_env
    res = run_aw(
        [
            "specs",
            "new",
            "--title",
            "Foo",
            "--slug",
            "foo",
            "--apply",
            "--dir",
            str(target),
        ],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert res.returncode == 0, f"stdout: {res.stdout}\nstderr: {res.stderr}"

    # Target tree must be clean of records
    assert not (target / ".aw" / "records").exists()
    assert not (target / ".agents" / "specs").exists()

    # Spec must exist under AW_HOME
    projects_dir = aw_home / "projects"
    spec_files = list(projects_dir.glob("*/records/specs/*/*.spec.md"))
    assert len(spec_files) == 1, f"Expected 1 spec under AW_HOME, found: {spec_files}"


def test_home_records_reproduction_backlog(home_records_env):
    """Backlog writer must land under AW_HOME and leave target tree clean."""
    target, home, aw_home = home_records_env
    res = run_aw(
        [
            "backlog",
            "new",
            "--summary",
            "x-thing",
            "--work-kind",
            "chore",
            "--priority",
            "low",
            "--slug",
            "x-thing",
            "--apply",
            "--dir",
            str(target),
        ],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert res.returncode == 0, f"stdout: {res.stdout}\nstderr: {res.stderr}"

    # Target tree must have no .agents or .aw/records
    st = subprocess.run(
        ["git", "status", "--porcelain", "--ignored"],
        cwd=target,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "??" not in st.stdout, f"Target working tree not clean:\n{st.stdout}"
    assert not (target / ".agents").exists(), "Found .agents in target"
    assert not (target / ".aw" / "records").exists(), "Found .aw/records in target"

    # Backlog item must exist under AW_HOME
    projects_dir = aw_home / "projects"
    backlog_files = list(projects_dir.glob("*/records/backlog/*/*.backlog.md"))
    assert (
        len(backlog_files) == 1
    ), f"Expected 1 backlog file under AW_HOME, found: {backlog_files}"


def test_home_records_reproduction_history_sidecar(home_records_env):
    """Record history sidecar must not be written into target."""
    target, home, aw_home = home_records_env
    res = run_aw(
        [
            "backlog",
            "new",
            "--summary",
            "history-check",
            "--work-kind",
            "chore",
            "--priority",
            "low",
            "--slug",
            "history-check",
            "--apply",
            "--dir",
            str(target),
        ],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert res.returncode == 0, f"stdout: {res.stdout}\nstderr: {res.stderr}"

    # History/metadata logs must not be in target
    assert not (
        target / ".aw" / "records" / "history.jsonl"
    ).exists(), "Found target/.aw/records/history.jsonl"
    assert not (
        target / ".aw" / "records" / "meta"
    ).exists(), "Found target/.aw/records/meta"

    # Per-artifact metadata history log must exist under AW_HOME
    projects_dir = aw_home / "projects"
    meta_files = list(projects_dir.glob("*/records/meta/*.jsonl"))
    assert (
        len(meta_files) == 1
    ), f"Expected 1 metadata history log under AW_HOME, found: {meta_files}"


def test_home_records_reproduction_prompts_index(home_records_env):
    """aw index prompts must succeed on a home-backed project, not fail with FileNotFoundError.

    It is an alias of `aw index rebuild` (IPD `37koj-qic33`), so it writes no INDEX file in the
    target or under AW_HOME.

    The home-backed prompts directory is pre-created first, exactly where the resolver
    places it (as `aw install` does), because index writes refuse on an absent records
    directory by design (plan 16dod-nop82). The refusal itself is pinned by
    test_home_records_prompts_index_refuses_absent_dir.
    """
    target, home, aw_home = home_records_env
    (project_context.project_records_dir(target, aw_home=aw_home) / "prompts").mkdir(
        parents=True
    )
    res = run_aw(
        ["index", "prompts", "--dir", str(target)],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert res.returncode == 0, f"stdout: {res.stdout}\nstderr: {res.stderr}"
    assert not (
        target / ".aw" / "records" / "prompts"
    ).exists(), "Found target/.aw/records/prompts"
    assert "is an alias of `aw index rebuild`" in res.stderr
    projects_dir = aw_home / "projects"
    index_files = list(projects_dir.glob("*/records/prompts/INDEX.*"))
    assert (
        index_files == []
    ), f"Expected no INDEX file under AW_HOME, found: {index_files}"
    assert [p for p in target.rglob("INDEX.*") if p.name.startswith("INDEX.")] == []


def test_home_records_prompts_index_refuses_absent_dir(home_records_env):
    """With no prompts directory anywhere, aw index prompts refuses and creates nothing.

    Pins the 16dod-nop82 contract on a home-backed project: exit 2 (cannot-run), a
    records-dir-missing diagnostic naming the home-resolved directory (not an in-repo
    .aw/records path), no traceback, and no directory created in the target or AW_HOME.
    """
    target, home, aw_home = home_records_env
    res = run_aw(
        ["index", "prompts", "--dir", str(target), "--agent"],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert res.returncode == 2, f"stdout: {res.stdout}\nstderr: {res.stderr}"
    assert "Traceback" not in res.stderr, res.stderr
    lines = [ln for ln in res.stdout.splitlines() if ln.strip()]
    assert lines, f"no agent output; stderr: {res.stderr}"
    record = json.loads(lines[-1])
    assert record.get("outcome") == "cannot-run", record
    missing = [
        d
        for d in record.get("diagnostics", [])
        if d.get("rule") == "records-dir-missing"
    ]
    assert missing, f"no records-dir-missing diagnostic: {record}"
    for diag in missing:
        assert not str(diag.get("location", "")).startswith(".aw/records/"), diag
    assert not (target / ".aw" / "records").exists(), "Found target/.aw/records"
    projects_dir = aw_home / "projects"
    created = list(projects_dir.glob("*/records/prompts"))
    assert created == [], f"Refusal created a home prompts dir: {created}"


def test_accessor_unconfigured(tmp_path: Path):
    target = tmp_path / "unconfigured"
    target.mkdir()
    assert project_context.has_stored_records_placement(target) is False
    assert project_context.project_records_dir(target) == target / ".aw" / "records"


def test_accessor_repository(tmp_path: Path):
    target = tmp_path / "target"
    cfg = target / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "project.json").write_text(
        json.dumps({"records_backend": "repository"}), encoding="utf-8"
    )
    assert project_context.has_stored_records_placement(target) is True
    assert project_context.project_records_dir(target) == target / ".aw" / "records"


def test_accessor_repository_untracked(tmp_path: Path):
    target = tmp_path / "target"
    cfg = target / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "project.json").write_text(
        json.dumps({"records_backend": "repository-untracked"}), encoding="utf-8"
    )
    assert project_context.has_stored_records_placement(target) is True
    assert project_context.project_records_dir(target) == target / ".aw" / "records"


def test_accessor_home(tmp_path: Path):
    target = tmp_path / "target"
    aw_home = tmp_path / "aw_home"
    cfg = target / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "project.json").write_text(
        json.dumps({"records_backend": "home"}), encoding="utf-8"
    )
    assert project_context.has_stored_records_placement(target, aw_home=aw_home) is True
    res = project_context.project_records_dir(target, aw_home=aw_home)
    assert (
        res
        == aw_home
        / "projects"
        / project_context._derive_project_id(str(target.resolve()))
        / "records"
    )


def test_accessor_companion(tmp_path: Path):
    target = tmp_path / "target"
    companion = tmp_path / "comp"
    companion.mkdir()
    cfg = target / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "project.json").write_text(
        json.dumps({"records_backend": "companion"}),
        encoding="utf-8",
    )
    (cfg / "local.json").write_text(
        json.dumps({"companion_dir": str(companion)}),
        encoding="utf-8",
    )
    assert project_context.has_stored_records_placement(target) is True
    assert project_context.project_records_dir(target) == companion / "records"


def test_accessor_local_json_only_home(tmp_path: Path):
    target = tmp_path / "target"
    aw_home = tmp_path / "aw_home"
    cfg = target / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "local.json").write_text(
        json.dumps({"records_backend": "home"}), encoding="utf-8"
    )
    assert project_context.has_stored_records_placement(target, aw_home=aw_home) is True
    res = project_context.project_records_dir(target, aw_home=aw_home)
    assert (
        res
        == aw_home
        / "projects"
        / project_context._derive_project_id(str(target.resolve()))
        / "records"
    )


def test_accessor_stored_completely_clean_target_no_records_key(tmp_path: Path):
    target = tmp_path / "target"
    aw_home = tmp_path / "aw_home"
    cfg = target / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "project.json").write_text(
        json.dumps({"preset": "completely-clean-target"}), encoding="utf-8"
    )
    assert project_context.has_stored_records_placement(target, aw_home=aw_home) is True
    res = project_context.project_records_dir(target, aw_home=aw_home)
    assert (
        res
        == aw_home
        / "projects"
        / project_context._derive_project_id(str(target.resolve()))
        / "records"
    )


def test_accessor_stored_project_json_no_records_backend_no_preset(tmp_path: Path):
    target = tmp_path / "target"
    cfg = target / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "project.json").write_text(json.dumps({"role": "target"}), encoding="utf-8")
    # Must stay in-tree
    assert project_context.has_stored_records_placement(target) is False
    assert project_context.project_records_dir(target) == target / ".aw" / "records"


def test_accessor_home_stored_config(tmp_path: Path):
    target = tmp_path / "target"
    target.mkdir()
    aw_home = tmp_path / "aw_home"
    project_id = project_context._derive_project_id(str(target.resolve()))
    home_cfg = aw_home / "projects" / project_id / "config"
    home_cfg.mkdir(parents=True)
    (home_cfg / "project.json").write_text(
        json.dumps({"records_backend": "home"}), encoding="utf-8"
    )
    assert project_context.has_stored_records_placement(target, aw_home=aw_home) is True
    res = project_context.project_records_dir(target, aw_home=aw_home)
    assert res == aw_home / "projects" / project_id / "records"


def test_accessor_cache_invalidation(tmp_path: Path):
    target = tmp_path / "target"
    aw_home = tmp_path / "aw_home"
    cfg = target / ".aw" / "config"
    cfg.mkdir(parents=True)
    p_json = cfg / "project.json"
    p_json.write_text(json.dumps({"role": "target"}), encoding="utf-8")

    assert (
        project_context.project_records_dir(target, aw_home=aw_home)
        == target / ".aw" / "records"
    )

    # Now update project.json to records_backend: home
    p_json.write_text(
        json.dumps({"role": "target", "records_backend": "home"}), encoding="utf-8"
    )
    res = project_context.project_records_dir(target, aw_home=aw_home)
    project_id = project_context._derive_project_id(str(target.resolve()))
    assert res == aw_home / "projects" / project_id / "records"


def test_bare_unconfigured_repo_parity(tmp_path: Path):
    """PR-002 parity guard: bare unconfigured repo resolves specs to AW_HOME and backlog in-tree."""
    target = tmp_path / "bare"
    target.mkdir()
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    home = tmp_path / "home"
    home.mkdir()

    subprocess.run(
        ["git", "init", "-b", "main"], cwd=target, check=True, capture_output=True
    )

    res_specs = run_aw(
        [
            "specs",
            "new",
            "--title",
            "BareSpec",
            "--slug",
            "bare-spec",
            "--apply",
            "--dir",
            str(target),
        ],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert (
        res_specs.returncode == 0
    ), f"stdout: {res_specs.stdout}\nstderr: {res_specs.stderr}"
    # Specs land under AW_HOME
    projects_dir = aw_home / "projects"
    specs = list(projects_dir.glob("*/records/specs/*/*.spec.md"))
    assert len(specs) == 1

    res_backlog = run_aw(
        [
            "backlog",
            "new",
            "--summary",
            "bare-item",
            "--work-kind",
            "chore",
            "--priority",
            "low",
            "--slug",
            "bare-item",
            "--apply",
            "--dir",
            str(target),
        ],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert (
        res_backlog.returncode == 0
    ), f"stdout: {res_backlog.stdout}\nstderr: {res_backlog.stderr}"
    # Backlog lands in-tree under .agents/backlog (preserving HEAD behavior for unconfigured repo)
    assert (target / ".agents" / "backlog" / "open").is_dir()
    backlog_files = list((target / ".agents" / "backlog" / "open").glob("*.backlog.md"))
    assert len(backlog_files) == 1


def test_is_ignored_path_external_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from agent_workflows import artifact_core, project_context

    target = tmp_path / "target"
    target.mkdir()
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))
    cfg = target / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "project.json").write_text(
        json.dumps({"records_backend": "home"}), encoding="utf-8"
    )

    rec_dir = project_context.project_records_dir(target, aw_home=aw_home)
    plan_path = rec_dir / "plans" / "pending" / "20261015-test-01-xxxxxx-test.ipd.md"
    untracked_prompt = rec_dir / "prompts" / "untracked" / "foo.prompt.md"

    # plan_path should NOT be ignored even though tmp is an ancestor!
    assert not artifact_core.is_ignored_path(plan_path, target)

    # untracked prompt SHOULD still be ignored
    assert artifact_core.is_ignored_path(untracked_prompt, target)


def test_home_records_find_attention_check(
    home_records_env, monkeypatch: pytest.MonkeyPatch
):
    target, home, aw_home = home_records_env

    # 1. Create a backlog item
    res = run_aw(
        [
            "backlog",
            "new",
            "--summary",
            "item1",
            "--work-kind",
            "bug",
            "--priority",
            "high",
            "--slug",
            "item1",
            "--apply",
            "--dir",
            str(target),
        ],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert res.returncode == 0, f"backlog new failed: {res.stdout}\n{res.stderr}"

    # 2. Create a plan under the external records dir
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("AW_HOME", str(aw_home))
    projects_dir = aw_home / "projects"
    rec_dirs = list(projects_dir.glob("*/records"))
    assert len(rec_dirs) == 1
    RecordBuilder(target).plan(
        id6="abcdef",
        set="test (Test)",
        order=1,
        when="2026-10-15",
        slug="my-plan",
        plan_role="child",
        status="draft",
        body="## Summary\nTest plan.",
    )

    # 3. Verify git status of target has no records files
    git_st = subprocess.run(
        ["git", "status", "--porcelain", "--ignored"],
        cwd=target,
        check=True,
        capture_output=True,
        text=True,
    )
    for line in git_st.stdout.splitlines():
        rel = line[3:].strip()
        assert not rel.startswith(".aw/records"), f"Found in git status: {line}"
        assert not rel.startswith(".agents"), f"Found in git status: {line}"

    # 4. Run `aw find all --json`
    res_find = run_aw(
        ["find", "all", "--json", "--dir", str(target)],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert (
        res_find.returncode == 0
    ), f"find failed: {res_find.stdout}\n{res_find.stderr}"
    find_data = json.loads(res_find.stdout)
    all_paths = find_data.get("data", {}).get("paths", [])
    assert any(
        "abcdef" in p for p in all_paths
    ), f"Plan abcdef not found in {all_paths}"
    assert any(
        "item1" in p for p in all_paths
    ), f"Backlog item1 not found in {all_paths}"

    # 5. Run `aw attention --format json`
    res_att = run_aw(
        ["attention", "--format", "json", "--dir", str(target)],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert (
        res_att.returncode == 0
    ), f"attention failed: {res_att.stdout}\n{res_att.stderr}"
    att_data = json.loads(res_att.stdout)
    att_ids = [it.get("id") for it in att_data.get("items", [])]
    assert "abcdef" in att_ids, f"abcdef not in attention items: {att_ids}"

    # No uninventoried-tree
    violations = att_data.get("violations", [])
    uninventoried = [
        v for v in violations if v.get("rule") == "attention.uninventoried-tree"
    ]
    assert not uninventoried, f"Found uninventoried-tree: {uninventoried}"

    # 6. Run `aw check all`
    res_check = run_aw(
        ["check", "all", "--dir", str(target)],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert "attention.uninventoried-tree" not in res_check.stdout
    assert "missing-tree" not in res_check.stdout


_DISCOVERY_FIXTURE_BODY = (
    "## Goal\n\n"
    "Synthetic fixture plan for home records runner discovery tests.\n\n"
    "## Detailed Implementation Checklist (TODO)\n\n"
    "- [ ] E-01 Synthetic execution step.\n"
    "  - Depends on: none\n"
    "  - Expected outcome: synthetic step complete.\n"
    "  - Execution state: pending\n\n"
    "## Project conventions discovered (Step 0)\n\n"
    "- Fixture convention.\n\n"
    "## Findings\n\n"
    "- Fixture finding.\n\n"
    "## Proposed changes (ordered, validatable)\n\n"
    "1. Fixture change.\n\n"
    "## Deferred / out of scope (with reason)\n\n"
    "- None.\n\n"
    "## Scope check\n\n"
    "- In scope.\n\n"
    "## Required tests / validation\n\n"
    "- Fixture validation.\n\n"
    "## Spec / documentation sync\n\n"
    "- None.\n\n"
    "## Open questions\n\n"
    "- None.\n\n"
    "## Validation and cross-check (verify before reporting done)\n\n"
    "- [ ] V-01 validates E-01\n"
    "  - Required evidence: fixture evidence.\n"
    "  - Observed evidence:\n"
    "  - Result: pending\n\n"
    "## Approval and execution gate\n\n"
    "- Gate info."
)


def test_home_records_runner_discovery(
    home_records_env, monkeypatch: pytest.MonkeyPatch
):
    target, home, aw_home = home_records_env

    # Write a conforming plan into the external records dir
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("AW_HOME", str(aw_home))
    RecordBuilder(target).plan(
        title="Fixture plan for runner discovery test",
        when="2026-01-01",
        slug="fixture-plan",
        plan_role="child",
        scope_paths="tests/test_records_root_accessor.py",
        item_dependencies="none",
        status="approved",
        readiness="go-pending-approval",
        approval="2026-01-01, recorded via aw ipd set: status set to approved",
        work_kind="chore",
        priority="low",
        set="fixtset",
        order=1,
        highest_e_allocated="01",
        author="pytest",
        id6="zq9fx1",
        history=[
            "- 2026-01-01 /plan-review (tester test/model): APPROVE; none",
            "- 2026-01-01 approved (aw set): status set to approved",
        ],
        raw_fields={
            "Concern": "Runner discovery fixture concern.",
            "Scope": "Runner discovery fixture scope.",
        },
        body=_DISCOVERY_FIXTURE_BODY,
    )

    # 1. aw show zq9fx1
    res_show = run_aw(
        ["show", "zq9fx1", "--dir", str(target)],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert (
        res_show.returncode == 0
    ), f"show failed: {res_show.stdout}\n{res_show.stderr}"
    assert "20260101-fixtset-01-zq9fx1" in res_show.stdout

    # 2. aw oc run start --prepare-only zq9fx1
    res_prep = run_aw(
        ["oc", "run", "start", "--prepare-only", "zq9fx1"],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert (
        res_prep.returncode == 0
    ), f"prepare-only failed: {res_prep.stdout}\n{res_prep.stderr}"
    assert "Run order (1 item(s)): 01 zq9fx1" in res_prep.stdout
    assert "fixtset 01 zq9fx1" in res_prep.stdout


def _assert_target_clean_and_no_state(target: Path) -> None:
    st = subprocess.run(
        ["git", "status", "--porcelain", "--ignored"],
        cwd=target,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "??" not in st.stdout, f"Target working tree not clean:\n{st.stdout}"
    assert not (
        target / ".aw" / "state"
    ).exists(), f"Unexpected target/.aw/state created under {target}"


def test_home_records_backlog_new_lock_under_aw_home(home_records_env):
    """aw backlog new places meta-<id6>.lock under AW_HOME state and leaves target/.aw/state absent."""
    target, home, aw_home = home_records_env
    res = run_aw(
        [
            "backlog",
            "new",
            "--summary",
            "lock-check",
            "--work-kind",
            "chore",
            "--priority",
            "low",
            "--slug",
            "lock-check",
            "--apply",
            "--dir",
            str(target),
        ],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert res.returncode == 0, f"stdout: {res.stdout}\nstderr: {res.stderr}"
    _assert_target_clean_and_no_state(target)

    meta_files = list((aw_home / "projects").glob("*/records/meta/*.jsonl"))
    assert len(meta_files) == 1, f"Expected 1 meta log, found: {meta_files}"
    id6 = meta_files[0].stem
    lock_files = list((aw_home / "projects").glob(f"*/state/locks/meta-{id6}.lock"))
    assert (
        len(lock_files) == 1
    ), f"Expected meta-{id6}.lock under AW_HOME state/locks, found: {lock_files}"


def test_home_records_backlog_note_clean_target_and_lock(home_records_env):
    """aw backlog note keeps target clean and places its lock under AW_HOME state/locks."""
    target, home, aw_home = home_records_env
    res_new = run_aw(
        [
            "backlog",
            "new",
            "--summary",
            "note-check",
            "--work-kind",
            "chore",
            "--priority",
            "low",
            "--slug",
            "note-check",
            "--apply",
            "--dir",
            str(target),
        ],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert (
        res_new.returncode == 0
    ), f"stdout: {res_new.stdout}\nstderr: {res_new.stderr}"
    meta_files = list((aw_home / "projects").glob("*/records/meta/*.jsonl"))
    assert len(meta_files) == 1
    id6 = meta_files[0].stem

    # Remove lock created by `backlog new` so we prove `backlog note` creates its lock under AW_HOME.
    for existing_lock in (aw_home / "projects").glob("*/state/locks/meta-*.lock"):
        existing_lock.unlink()

    res_note = run_aw(
        [
            "backlog",
            "note",
            id6,
            "--message",
            "follow-up note recorded",
            "--dir",
            str(target),
        ],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert (
        res_note.returncode == 0
    ), f"stdout: {res_note.stdout}\nstderr: {res_note.stderr}"
    _assert_target_clean_and_no_state(target)

    lock_files = list((aw_home / "projects").glob(f"*/state/locks/meta-{id6}.lock"))
    assert (
        len(lock_files) == 1
    ), f"Expected meta-{id6}.lock under AW_HOME after backlog note, found: {lock_files}"


def test_home_records_specs_new_clean_target(home_records_env):
    """aw specs new keeps target clean and places its lock under AW_HOME state/locks."""
    target, home, aw_home = home_records_env
    res_spec = run_aw(
        [
            "specs",
            "new",
            "--title",
            "Alpha Spec",
            "--slug",
            "alpha-spec",
            "--apply",
            "--dir",
            str(target),
        ],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert (
        res_spec.returncode == 0
    ), f"stdout: {res_spec.stdout}\nstderr: {res_spec.stderr}"
    _assert_target_clean_and_no_state(target)

    meta_files = list((aw_home / "projects").glob("*/records/meta/*.jsonl"))
    assert len(meta_files) == 1
    id6 = meta_files[0].stem
    lock_files = list((aw_home / "projects").glob(f"*/state/locks/meta-{id6}.lock"))
    assert (
        len(lock_files) == 1
    ), f"Expected meta-{id6}.lock under AW_HOME after specs new, found: {lock_files}"


def test_home_records_show_and_index_rebuild_clean_target(
    home_records_env, monkeypatch: pytest.MonkeyPatch
):
    """aw show and aw index rebuild keep target clean and write index.db under AW_HOME."""
    target, home, aw_home = home_records_env
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("AW_CONFIG_DIR", raising=False)

    RecordBuilder(target).plan(
        id6="abc123",
        set="test",
        order=1,
        when="2026-10-15",
        slug="alpha-plan",
        plan_role="child",
        status="draft",
        body="## Summary\nPlan fixture.",
    )

    res_show = run_aw(
        ["show", "abc123", "--dir", str(target)],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert (
        res_show.returncode == 0
    ), f"stdout: {res_show.stdout}\nstderr: {res_show.stderr}"
    assert "abc123" in res_show.stdout
    assert not (
        target / ".aw" / "state" / "index.db"
    ).exists(), "aw show created target/.aw/state/index.db"
    _assert_target_clean_and_no_state(target)
    dbs_after_show = list((aw_home / "projects").glob("*/state/index.db"))
    assert (
        len(dbs_after_show) == 1
    ), f"Expected index.db under AW_HOME after aw show, found: {dbs_after_show}"

    # Remove index.db to prove `aw index rebuild` recreates it under AW_HOME, not target/.aw/state.
    for db in (aw_home / "projects").glob("*/state/index.db*"):
        db.unlink()

    res_rebuild = run_aw(
        ["index", "rebuild", "--dir", str(target)],
        cwd=target,
        home=home,
        aw_home=aw_home,
    )
    assert (
        res_rebuild.returncode == 0
    ), f"stdout: {res_rebuild.stdout}\nstderr: {res_rebuild.stderr}"
    _assert_target_clean_and_no_state(target)
    dbs_after_rebuild = list((aw_home / "projects").glob("*/state/index.db"))
    assert (
        len(dbs_after_rebuild) == 1
    ), f"Expected index.db under AW_HOME after index rebuild, found: {dbs_after_rebuild}"


def test_home_records_direct_project_context_query_uses_aw_home_state(
    home_records_env, monkeypatch: pytest.MonkeyPatch
):
    """Direct ProjectContext passed to artifact_meta.query writes index.db under AW_HOME, not target."""
    target, home, aw_home = home_records_env
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("AW_CONFIG_DIR", raising=False)

    RecordBuilder(target).plan(
        id6="def456",
        set="test",
        order=1,
        when="2026-10-15",
        slug="beta-plan",
        plan_role="child",
        status="draft",
        body="## Summary\nDirect context fixture.",
    )

    ctx = project_context.resolve_project_context(target_repo=str(target))
    # resolve_project_context itself stays unchanged for tracked delivery_mode (spec 20260810-22moq-row81-01).
    assert (
        Path(ctx.logical_roots["state"]).resolve()
        == (target / ".aw" / "state").resolve()
    )

    rows = artifact_meta.query(project_context=ctx)
    assert (
        len(rows) == 1 and rows[0].id6 == "def456"
    ), f"Unexpected queried rows: {rows}"
    assert not (
        target / ".aw" / "state" / "index.db"
    ).exists(), "artifact_meta.query created target/.aw/state/index.db"
    _assert_target_clean_and_no_state(target)

    expected_db = aw_home / "projects" / ctx.project_id / "state" / "index.db"
    assert expected_db.is_file(), f"Expected {expected_db} to exist"


def test_legacy_and_meta_context_state_parity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """legacy_context, meta_context, and _meta_state_root agree across all backends and overrides."""
    home = tmp_path / "home"
    home.mkdir()
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("AW_CONFIG_DIR", raising=False)

    def _assert_parity(target: Path, expected_state: Path) -> None:
        leg = artifact_meta.legacy_context(target)
        mctx = meta_cli.meta_context(target)
        resolved = project_context.resolve_project_context(target_repo=str(target))
        expected = expected_state.resolve()

        assert Path(leg.logical_roots["state"]).resolve() == expected
        assert mctx.state_root.resolve() == expected
        assert (
            Path(leg.logical_roots["records"]).resolve() == mctx.records_root.resolve()
        )
        assert artifact_meta._meta_state_root(resolved).resolve() == expected

    # 1. Stored project.json records_backend: "home" (delivery_mode: "tracked")
    t_home = tmp_path / "t_home"
    (t_home / ".aw" / "config").mkdir(parents=True)
    (t_home / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "home"}),
        encoding="utf-8",
    )
    pid_home = project_context._derive_project_id(str(t_home.resolve()))
    _assert_parity(t_home, aw_home / "projects" / pid_home / "state")

    # 2. local.json-only records_backend: "home"
    t_local_home = tmp_path / "t_local_home"
    (t_local_home / ".aw" / "config").mkdir(parents=True)
    (t_local_home / ".aw" / "config" / "local.json").write_text(
        json.dumps({"records_backend": "home"}),
        encoding="utf-8",
    )
    pid_local = project_context._derive_project_id(str(t_local_home.resolve()))
    _assert_parity(t_local_home, aw_home / "projects" / pid_local / "state")

    # 3. AW_HOME-stored project.json records_backend: "home"
    t_aw_cfg = tmp_path / "t_aw_cfg"
    t_aw_cfg.mkdir()
    pid_aw_cfg = project_context._derive_project_id(str(t_aw_cfg.resolve()))
    aw_cfg_dir = aw_home / "projects" / pid_aw_cfg / "config"
    aw_cfg_dir.mkdir(parents=True)
    (aw_cfg_dir / "project.json").write_text(
        json.dumps({"records_backend": "home"}),
        encoding="utf-8",
    )
    _assert_parity(t_aw_cfg, aw_home / "projects" / pid_aw_cfg / "state")

    # 4. Explicit local.json state_root override (external) on home
    t_home_ext = tmp_path / "t_home_ext"
    ext_state_home = tmp_path / "ext_state_home"
    (t_home_ext / ".aw" / "config").mkdir(parents=True)
    (t_home_ext / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "home"}),
        encoding="utf-8",
    )
    (t_home_ext / ".aw" / "config" / "local.json").write_text(
        json.dumps({"state_root": str(ext_state_home)}),
        encoding="utf-8",
    )
    _assert_parity(t_home_ext, ext_state_home)

    # 5. Explicit local.json state_root override (custom in-target path) on home
    t_home_in = tmp_path / "t_home_in"
    in_state_home = t_home_in / "custom-in-target-state"
    (t_home_in / ".aw" / "config").mkdir(parents=True)
    (t_home_in / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "home"}),
        encoding="utf-8",
    )
    (t_home_in / ".aw" / "config" / "local.json").write_text(
        json.dumps({"state_root": str(in_state_home)}),
        encoding="utf-8",
    )
    _assert_parity(t_home_in, in_state_home)

    # 6. records_backend: "companion" without explicit state_root (must NOT return <companion>/state)
    t_comp = tmp_path / "t_comp"
    comp_dir = tmp_path / "comp_repo"
    comp_dir.mkdir()
    (t_comp / ".aw" / "config").mkdir(parents=True)
    (t_comp / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "companion"}),
        encoding="utf-8",
    )
    (t_comp / ".aw" / "config" / "local.json").write_text(
        json.dumps({"companion_dir": str(comp_dir)}),
        encoding="utf-8",
    )
    _assert_parity(t_comp, t_comp / ".aw" / "state")
    assert (
        Path(artifact_meta.legacy_context(t_comp).logical_roots["state"]).resolve()
        != (comp_dir / "state").resolve()
    )

    # 7. Explicit local.json state_root override (external) on companion
    t_comp_ext = tmp_path / "t_comp_ext"
    comp_ext_dir = tmp_path / "comp_ext_repo"
    comp_ext_dir.mkdir()
    ext_state_comp = tmp_path / "ext_state_comp"
    (t_comp_ext / ".aw" / "config").mkdir(parents=True)
    (t_comp_ext / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "companion"}),
        encoding="utf-8",
    )
    (t_comp_ext / ".aw" / "config" / "local.json").write_text(
        json.dumps(
            {
                "companion_dir": str(comp_ext_dir),
                "state_root": str(ext_state_comp),
            }
        ),
        encoding="utf-8",
    )
    _assert_parity(t_comp_ext, ext_state_comp)

    # 8. Explicit local.json state_root override (custom in-target path) on companion
    t_comp_in = tmp_path / "t_comp_in"
    comp_in_dir = tmp_path / "comp_in_repo"
    comp_in_dir.mkdir()
    in_state_comp = t_comp_in / "custom-comp-state"
    (t_comp_in / ".aw" / "config").mkdir(parents=True)
    (t_comp_in / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "companion"}),
        encoding="utf-8",
    )
    (t_comp_in / ".aw" / "config" / "local.json").write_text(
        json.dumps(
            {
                "companion_dir": str(comp_in_dir),
                "state_root": str(in_state_comp),
            }
        ),
        encoding="utf-8",
    )
    _assert_parity(t_comp_in, in_state_comp)

    # 9. records_backend: "repository"
    t_repo = tmp_path / "t_repo"
    (t_repo / ".aw" / "config").mkdir(parents=True)
    (t_repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"records_backend": "repository"}),
        encoding="utf-8",
    )
    _assert_parity(t_repo, t_repo / ".aw" / "state")

    # 10. Unconfigured repository (no project.json or local.json)
    t_unconf = tmp_path / "t_unconf"
    t_unconf.mkdir()
    _assert_parity(t_unconf, t_unconf / ".aw" / "state")
