"""End-to-end integration tests proving a run that changes its own linter retires its orchestrator.

Covers Set runfresh, IPD 33nun-dah77 (Order 05):
Validates spec 76hik-sih74 5.3b and 4.1:
- A run whose child modifies the linter schema in agent_workflows/ipd_schema.py and updates
  the orchestrator front matter with a newly recognized field restarts between items on new code.
- Resuming into the updated codebase allows the orchestrator's retirement to lint conforming
  and succeed.
- Disabling the restart via AW_NO_DRIVER_RESTART=1 leaves the driver running on stale in-memory code,
  causing orchestrator retirement to be refused with IPD-M103 unknown field and ending fail-depend.
- Process identity and nested-call pinning are re-established across os.execv.
"""

from __future__ import annotations

import compileall
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import filelock
import pytest

from agent_workflows import artifact_meta, coverage_record, host_sandbox_profile
from agent_workflows.runners import oc as oc_runner
from tests.record_builder import RecordBuilder, assert_field
from tests.support import (
    REPO_ROOT,
    clean_git_env,
    clone_template_git_repo,
    make_fake_executable,
    register_process_tempdir,
    run_cli_inproc,
)

pytestmark = pytest.mark.slow

_PROBE_FIELD = "Runfresh-Probe"


def _orchestrator_body(setid: str, child_id6: str) -> str:
    return (
        "## Goal\nTest orchestrator goal.\n\n"
        "## Detailed Implementation Checklist (TODO)\n"
        "Execution-state rule: mark performed only after doing it.\n"
        "### Task group 1: orchestrate\n"
        f"- [ ] E-01 CONFIRM {child_id6} REACHED executed\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Child IPDs, sequence, and dependencies\n\n"
        "| Order | Id | Status | Plan | Depends on |\n"
        "|---|---|---|---|---|\n"
        f"| 01 | {child_id6} | pending | .aw/records/plans/pending/20261006-{setid}-01-{child_id6}-child.ipd.md | none |\n\n"
        "## Completion criteria (the whole Set is done only when)\n"
        f"- {child_id6} reached executed\n\n"
        "## Cross-IPD validation\n- None.\n\n"
        "## Deferred / out of scope (with reason)\n- None.\n\n"
        "## Scope check\n- None.\n\n"
        "## Required tests / validation\n- None.\n\n"
        "## Spec / documentation sync\n- None.\n\n"
        "## Open questions\n- None.\n\n"
        "## Validation and cross-check (verify before reporting the Set complete)\n"
        "Validation-state rule: inspect evidence.\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: check.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n- None."
    )


def _child_body(child_id6: str) -> str:
    return (
        f"## Goal\nTest child {child_id6} goal.\n\n"
        "## Detailed Implementation Checklist (TODO)\n"
        "Execution-state rule: mark performed only after doing it.\n"
        "### Task group 1: work\n"
        "- [ ] E-01 Work item\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n- None.\n\n"
        "## Findings\n- None.\n\n"
        "## Proposed changes (ordered, validatable)\n1. E-01 do work.\n\n"
        "## Deferred / out of scope (with reason)\n- None.\n\n"
        "## Scope check\n- None.\n\n"
        "## Required tests / validation\n- None.\n\n"
        "## Spec / documentation sync\n- None.\n\n"
        "## Open questions\n- None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n"
        "Validation-state rule: inspect evidence.\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: check.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n- None."
    )


_FAKE_HOST_SCRIPT = r"""#!/usr/bin/env python3
import json
import os
import pathlib
import re
import subprocess
import sys

args = sys.argv[1:]
if not any(flag in args for flag in ("--", "-p")):
    sys.stdout.write("{}\n")
    sys.stdout.flush()
    sys.exit(0)
if "--" in args:
    prompt = args[args.index("--") + 1]
    is_oc = True
elif "-p" in args:
    prompt = args[args.index("-p") + 1]
    is_oc = False
else:
    prompt = ""
    is_oc = True

if "--conversation" in args:
    session = args[args.index("--conversation") + 1]
elif "--session" in args:
    session = args[args.index("--session") + 1]
else:
    session = "fake_session_rf"

if is_oc:
    sys.stdout.write(json.dumps({"type": "step_start", "part": {}, "sessionID": session}) + "\n")
    sys.stdout.write(json.dumps({"type": "tool_use", "part": {"type": "tool", "tool": "bash", "state": {"status": "completed"}}, "sessionID": session}) + "\n")
    sys.stdout.flush()
else:
    sys.stdout.write(json.dumps({"event": "init", "conversation_id": session, "init": {"model": "antigravity"}}) + "\n")
    sys.stdout.write(json.dumps({"type": "step_update", "step_update": {"state": "DONE", "step_type": "tool", "tool_info": {"name": "bash"}}}) + "\n")
    sys.stdout.flush()

id6_m = re.search(r"Assigned IPD: (\S+)", prompt)
id6 = id6_m.group(1) if id6_m else ""

plan_m = re.search(r"Plan file at launch: (\S+)", prompt)
plan_rel = plan_m.group(1).strip() if plan_m else ""

outcome_m = re.search(r"Required JSON outcome: (\S+)", prompt)
outcome_rel = outcome_m.group(1).strip() if outcome_m else ""

repo = pathlib.Path.cwd()

# (a) add "Runfresh-Probe" to META_RECOGNIZED in <fixture>/agent_workflows/ipd_schema.py
schema_path = repo / "agent_workflows" / "ipd_schema.py"
schema_text = schema_path.read_text(encoding="utf-8")
if '"Runfresh-Probe"' not in schema_text:
    schema_text = schema_text.replace(
        "META_COVERAGE_CHECKED,\n",
        "META_COVERAGE_CHECKED,\n        \"Runfresh-Probe\",\n",
    )
    schema_path.write_text(schema_text, encoding="utf-8")

# (b) insert - Runfresh-Probe: x into the orchestrator's front matter
pending_dir = repo / ".aw" / "records" / "plans" / "pending"
for p in pending_dir.glob("*.ipd.md"):
    if "-orchestrator.ipd.md" in p.name:
        text = p.read_text(encoding="utf-8")
        if "- Runfresh-Probe:" not in text:
            set_m = re.match(r"^\d{8}-([a-z0-9_-]+)-00-", p.name)
            set_val = set_m.group(1) if set_m else "rfset1"
            text = re.sub(
                r"(?m)^(# IPD:[^\n]*\n)",
                (
                    r"\1\n"
                    "- Concern: Test orchestrator concern.\n"
                    "- Scope: Test orchestrator scope.\n"
                    f"- Set: {set_val}\n"
                    "- Order: 0\n"
                    "- Runfresh-Probe: x\n"
                ),
                text,
                count=1,
            )
            p.write_text(text, encoding="utf-8")

# (c) move the child plan to executed/ and transition its companion metadata log
if plan_rel:
    src = repo / plan_rel
    dst = repo / plan_rel.replace("/pending/", "/executed/")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_file():
        child_text = src.read_text(encoding="utf-8")
        child_text = re.sub(
            r"(?m)^status:\s*approved\s*$", "status: executed", child_text, count=1
        )
        dst.write_text(child_text, encoding="utf-8")
        src.unlink()
        if str(repo) not in sys.path:
            sys.path.insert(0, str(repo))
        from agent_workflows import artifact_meta as _am
        _ctx = _am.legacy_context(repo)
        _res = _am.append(
            id6,
            [
                {"op": "unset", "fields": ["approval"]},
                {
                    "op": "transition",
                    "from": "approved",
                    "to": "executed",
                    "path": f"plans/executed/{dst.name}",
                    "message": "executed",
                },
                {
                    "op": "finalize",
                    "changed_paths": [],
                    "scope_result": "within",
                    "out_of_scope_paths": [],
                    "widened_paths": [],
                    "items": [],
                    "turns": [],
                },
            ],
            project_context=_ctx,
            actor={"tool": "tester"},
        )
        if not _res.get("committed"):
            raise RuntimeError(f"failed to transition child {id6}: {_res!r}")

# (d) stage only mutated paths and commit in the fixture
subprocess.run(
    ["git", "add", "-A", "--", "agent_workflows/ipd_schema.py", ".aw/records"],
    cwd=repo,
    check=True,
)
st = subprocess.run(
    [
        "git",
        "status",
        "--porcelain",
        "--",
        "agent_workflows/ipd_schema.py",
        ".aw/records",
    ],
    cwd=repo,
    capture_output=True,
    text=True,
)
if st.stdout.strip():
    commit_msg = f"lifecycle({id6}): finalize {id6} -> executed" if id6 else "child turn executed"
    subprocess.run(["git", "commit", "-qm", commit_msg], cwd=repo, check=True)


# (e) write the Required JSON outcome: file with disposition: executed
if outcome_rel:
    out_file = repo / outcome_rel
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps({
        "schema_version": 1,
        "id6": id6,
        "disposition": "executed",
        "defect_report": {"state": "none-found", "findings": []},
        "pushed": False,
    }), encoding="utf-8")

if is_oc:
    sys.stdout.write(json.dumps({"type": "text", "part": {"text": "done"}, "sessionID": session}) + "\n")
    sys.stdout.flush()
else:
    sys.stdout.write(json.dumps({"event": "result", "result": {"status": "SUCCESS"}}) + "\n")
    sys.stdout.flush()

sys.exit(0)
"""

_NESTED_PIN_SCRIPT = r"""#!/usr/bin/env python3
import os
import sys
from pathlib import Path

phase = sys.argv[1]
events_path = Path(sys.argv[2])
fixture_root = Path(sys.argv[3])

from agent_workflows import runner_shared

if phase == "phase1":
    runner_shared.assert_child_tool_identity(events_path, cwd=fixture_root)
    runner_shared._default_replace([sys.executable, __file__, "phase2", str(events_path), str(fixture_root)], dict(os.environ))
elif phase == "phase2":
    runner_shared.assert_child_tool_identity(events_path, cwd=fixture_root)
    sys.exit(0)
else:
    sys.exit(1)
"""


_RUNFRESH_BASE_TEMPLATE: Path | None = None
_RUNFRESH_SESSION_CACHE_DIR: Path | None = None
_RUNFRESH_FIXTURE_TEMPLATES: dict[
    tuple[str, str, str, bool], tuple[Path, Path, Path, Path]
] = {}
_PREPARE_ONLY_OPTIONS_CACHE: dict[str, dict[str, Any]] = {}
_ORIG_DETECT_HOST_CAPABILITIES = host_sandbox_profile.detect_host_capabilities
_WORKER_HOST_CAPABILITIES_CACHE: dict[
    tuple[str, str | None], host_sandbox_profile.HostSandboxCapabilities
] = {}


def _cached_detect_host_capabilities(
    host: str,
    platform_name: str | None = None,
    *,
    kiro_registry: Any = None,
    kiro_version_runner: Any = None,
    now: Any = None,
) -> host_sandbox_profile.HostSandboxCapabilities:
    """Memoize real OS sandbox capability probes once per worker, returning a fresh copy."""
    if kiro_registry is not None or kiro_version_runner is not None or now is not None:
        return _ORIG_DETECT_HOST_CAPABILITIES(
            host,
            platform_name,
            kiro_registry=kiro_registry,
            kiro_version_runner=kiro_version_runner,
            now=now,
        )
    key = (host, platform_name)
    cached = _WORKER_HOST_CAPABILITIES_CACHE.get(key)
    if cached is None:
        cached = _ORIG_DETECT_HOST_CAPABILITIES(host, platform_name)
        _WORKER_HOST_CAPABILITIES_CACHE[key] = cached
    return host_sandbox_profile.HostSandboxCapabilities.from_dict(cached.to_dict())


def _reset_runfresh_caches() -> None:
    global _RUNFRESH_BASE_TEMPLATE
    _RUNFRESH_BASE_TEMPLATE = None
    _RUNFRESH_FIXTURE_TEMPLATES.clear()
    _PREPARE_ONLY_OPTIONS_CACHE.clear()
    _WORKER_HOST_CAPABILITIES_CACHE.clear()


@pytest.fixture(scope="module", autouse=True)
def _bind_runfresh_session_cache(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Share the read-only precompiled base template across xdist workers in one run."""
    global _RUNFRESH_SESSION_CACHE_DIR
    root = (
        tmp_path_factory.getbasetemp().parent
        if os.environ.get("PYTEST_XDIST_WORKER")
        else tmp_path_factory.getbasetemp()
    )
    _RUNFRESH_SESSION_CACHE_DIR = root / "aw_runfresh_base_template"


def _ignore_non_matching_pyc(directory: str, entries: list[str]) -> set[str]:
    """Preserve only complete .pyc files matching this interpreter's cache tag."""
    if os.path.basename(directory) == "__pycache__":
        tag = sys.implementation.cache_tag
        if not tag:
            return set(entries)
        suffix = f".{tag}.pyc"
        return {name for name in entries if not name.endswith(suffix)}
    return {name for name in entries if name.endswith(".pyc")}


def _build_runfresh_base_template(target: Path) -> Path:
    """Populate and precompile one base toolkit git repository at ``target``."""
    tpl = clone_template_git_repo(target, with_commit=False, branch="main")
    (tpl / ".gitignore").write_text(
        ".aw/records/runs/\n.aw/state/\n.aw/worktrees/\n__pycache__/\n*.pyc\n",
        encoding="utf-8",
    )
    shutil.copytree(
        REPO_ROOT / "agent_workflows",
        tpl / "agent_workflows",
        ignore=_ignore_non_matching_pyc,
    )
    c_env = clean_git_env()
    subprocess.run(["git", "add", "-A"], cwd=tpl, env=c_env, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "base toolkit snapshot"],
        cwd=tpl,
        env=c_env,
        check=True,
    )
    compileall.compile_dir(str(tpl / "agent_workflows"), quiet=1, workers=1)
    return tpl


def _get_runfresh_base_template() -> Path:
    """Build one read-only git repo containing precompiled ``agent_workflows/`` at HEAD.

    Reuses one locked template per pytest session across xdist workers (falling back to
    a per-process tempdir outside pytest), avoiding repeated copying, git hashing, and
    bytecode compilation while keeping every fixture a 100% isolated real git repo.
    """
    global _RUNFRESH_BASE_TEMPLATE
    if _RUNFRESH_BASE_TEMPLATE is not None and _RUNFRESH_BASE_TEMPLATE.is_dir():
        return _RUNFRESH_BASE_TEMPLATE

    if _RUNFRESH_SESSION_CACHE_DIR is not None:
        cache_dir = _RUNFRESH_SESSION_CACHE_DIR
        cache_dir.mkdir(parents=True, exist_ok=True)
        tpl = cache_dir / "repo"
        ready = cache_dir / ".ready"
        if ready.is_file() and tpl.is_dir():
            _RUNFRESH_BASE_TEMPLATE = tpl
            return tpl
        with filelock.FileLock(str(cache_dir / ".build.lock")):
            if ready.is_file() and tpl.is_dir():
                _RUNFRESH_BASE_TEMPLATE = tpl
                return tpl
            staging = Path(tempfile.mkdtemp(dir=cache_dir, prefix="staging_"))
            try:
                built = _build_runfresh_base_template(staging / "repo")
                if tpl.exists():
                    shutil.rmtree(tpl)
                os.replace(built, tpl)
                ready.write_text("ok\n", encoding="utf-8")
            finally:
                shutil.rmtree(staging, ignore_errors=True)
        _RUNFRESH_BASE_TEMPLATE = tpl
        return tpl

    tmp_root = Path(tempfile.mkdtemp(prefix="aw_runfresh_tpl_"))
    register_process_tempdir(tmp_root, reset=_reset_runfresh_caches)
    tpl = _build_runfresh_base_template(tmp_root / "repo")
    _RUNFRESH_BASE_TEMPLATE = tpl
    return tpl


def _seed_runfresh_plans(
    repo: Path,
    *,
    setid: str,
    orch_id6: str,
    child_id6: str,
) -> tuple[Path, Path]:
    """Seed approved orchestrator and child plans, review records, and passing coverage."""
    pending_dir = repo / ".aw" / "records" / "plans" / "pending"
    pending_dir.mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "executed").mkdir(parents=True, exist_ok=True)

    builder = RecordBuilder(repo)
    orch_path = Path(
        builder.plan(
            id6=orch_id6,
            title=f"Test Orchestrator {orch_id6}",
            when="2026-10-06",
            plan_role="orchestrator",
            set=setid,
            order=0,
            slug="orchestrator",
            status="approved",
            approval="2026-10-06, recorded via aw ipd set: status set to approved",
            readiness="go",
            priority="high",
            work_kind="bug",
            author="test",
            highest_e_allocated="01",
            scope_paths="tests/test_runfresh_end_to_end.py",
            item_dependencies="none",
            history=[
                "- 2026-10-06 approved (test): status set to approved",
                "- 2026-10-06 reviewed (test): plan-review passed with verdict APPROVE",
                "- 2026-10-06 created (test): created",
            ],
            raw_fields={
                "Concern": "Test orchestrator concern.",
                "Scope": "Test orchestrator scope.",
            },
            body=_orchestrator_body(setid, child_id6),
        )
    )

    child_path = Path(
        builder.plan(
            id6=child_id6,
            title=f"Test Child Plan {child_id6}",
            when="2026-10-06",
            plan_role="child",
            set=setid,
            order=1,
            slug="child",
            status="approved",
            approval="2026-10-06, recorded via aw ipd set: status set to approved",
            readiness="go",
            priority="high",
            work_kind="bug",
            author="test",
            highest_e_allocated="01",
            scope_paths="agent_workflows/ipd_schema.py",
            item_dependencies="none",
            history=[
                "- 2026-10-06 approved (test): status set to approved",
                "- 2026-10-06 reviewed (test): plan-review passed with verdict APPROVE",
                "- 2026-10-06 created (test): created",
            ],
            raw_fields={
                "Concern": f"Test child {child_id6} concern.",
                "Scope": f"Test child {child_id6} scope.",
            },
            body=_child_body(child_id6),
        )
    )

    builder.review(
        orch_id6,
        when="2026-10-06",
        set=setid,
        order=0,
        slug="orchestrator",
        reviewer="test",
        verdict="APPROVE",
        readiness="go",
    )
    builder.review(
        child_id6,
        when="2026-10-06",
        set=setid,
        order=1,
        slug="child",
        reviewer="test",
        verdict="APPROVE",
        readiness="go",
    )

    coverage_record.write(
        str(orch_path), verdict=coverage_record.COVERAGE_PASS, commit=False
    )
    return orch_path, child_path


def _build_runfresh_fixture_template(
    target: Path,
    *,
    setid: str,
    orch_id6: str,
    child_id6: str,
    mutate_active: bool,
) -> tuple[Path, Path, Path, Path]:
    """Populate and commit one fixture template repository at ``target``."""
    base_tpl = _get_runfresh_base_template()
    shutil.copytree(
        base_tpl,
        target,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
    )

    if mutate_active:
        rs_path = target / "agent_workflows" / "runner_shared.py"
        rs_text = rs_path.read_text(encoding="utf-8")
        rs_text = rs_text.replace(
            "def restart_decision(",
            'def restart_decision(*_args, **_kwargs):\n    return "none"\n\ndef _orig_restart_decision(',
        )
        rs_path.write_text(rs_text, encoding="utf-8")

    orch_path, child_path = _seed_runfresh_plans(
        target,
        setid=setid,
        orch_id6=orch_id6,
        child_id6=child_id6,
    )
    fake_host = make_fake_executable(target / "fake_agent", _FAKE_HOST_SCRIPT)

    c_env = clean_git_env()
    stage_paths = [".aw", fake_host.name]
    if mutate_active:
        stage_paths.append("agent_workflows/runner_shared.py")
    subprocess.run(
        ["git", "add", "--", *stage_paths], cwd=target, env=c_env, check=True
    )
    subprocess.run(
        ["git", "commit", "-qm", "initial fixture commit"],
        cwd=target,
        env=c_env,
        check=True,
    )

    return (
        target,
        fake_host.relative_to(target),
        orch_path.relative_to(target),
        child_path.relative_to(target),
    )


def _get_runfresh_fixture_template(
    *,
    setid: str,
    orch_id6: str,
    child_id6: str,
    mutate_active: bool,
) -> tuple[Path, Path, Path, Path]:
    """Build or reuse one cached committed fixture template per parameter tuple.

    Shares read-only templates across xdist workers via ``_RUNFRESH_SESSION_CACHE_DIR``
    under pytest and falls back to a process tempdir registered with
    :func:`register_process_tempdir` outside pytest.
    """
    key = (setid, orch_id6, child_id6, mutate_active)
    cached = _RUNFRESH_FIXTURE_TEMPLATES.get(key)
    if cached is not None and cached[0].is_dir():
        return cached

    if _RUNFRESH_SESSION_CACHE_DIR is not None:
        cache_dir = (
            _RUNFRESH_SESSION_CACHE_DIR
            / f"fix_{setid}_{orch_id6}_{child_id6}_{int(mutate_active)}"
        )
        cache_dir.mkdir(parents=True, exist_ok=True)
        tpl = cache_dir / "repo"
        ready = cache_dir / ".ready.json"
        if ready.is_file() and tpl.is_dir():
            rels = json.loads(ready.read_text(encoding="utf-8"))
            entry = (tpl, Path(rels["fake"]), Path(rels["orch"]), Path(rels["child"]))
            _RUNFRESH_FIXTURE_TEMPLATES[key] = entry
            return entry
        with filelock.FileLock(str(cache_dir / ".build.lock")):
            if ready.is_file() and tpl.is_dir():
                rels = json.loads(ready.read_text(encoding="utf-8"))
                entry = (
                    tpl,
                    Path(rels["fake"]),
                    Path(rels["orch"]),
                    Path(rels["child"]),
                )
                _RUNFRESH_FIXTURE_TEMPLATES[key] = entry
                return entry
            staging = Path(tempfile.mkdtemp(dir=cache_dir, prefix="staging_"))
            try:
                built, fake_rel, orch_rel, child_rel = _build_runfresh_fixture_template(
                    staging / "repo",
                    setid=setid,
                    orch_id6=orch_id6,
                    child_id6=child_id6,
                    mutate_active=mutate_active,
                )
                if tpl.exists():
                    shutil.rmtree(tpl)
                os.replace(built, tpl)
                ready.write_text(
                    json.dumps(
                        {
                            "fake": str(fake_rel),
                            "orch": str(orch_rel),
                            "child": str(child_rel),
                        }
                    ),
                    encoding="utf-8",
                )
            finally:
                shutil.rmtree(staging, ignore_errors=True)
        entry = (tpl, fake_rel, orch_rel, child_rel)
        _RUNFRESH_FIXTURE_TEMPLATES[key] = entry
        return entry

    tpl_root = Path(tempfile.mkdtemp(prefix="aw_runfresh_fix_tpl_")).resolve()
    register_process_tempdir(tpl_root, reset=_reset_runfresh_caches)
    entry = _build_runfresh_fixture_template(
        tpl_root / "repo",
        setid=setid,
        orch_id6=orch_id6,
        child_id6=child_id6,
        mutate_active=mutate_active,
    )
    _RUNFRESH_FIXTURE_TEMPLATES[key] = entry
    return entry


def make_runfresh_fixture(
    root: Path,
    *,
    setid: str = "rfset1",
    orch_id6: str = "orc001",
    child_id6: str = "chd001",
    mutate_restart_decision: bool = False,
) -> tuple[Path, Path, Path, Path]:
    """Create a temporary git repository toolkit checkout holding a runfresh Set."""
    fixture = root.resolve()
    mutate_active = (
        mutate_restart_decision
        or os.environ.get("RUNFRESH_MUTATE_RESTART_DECISION") == "1"
    )
    tpl_repo, fake_rel, orch_rel, child_rel = _get_runfresh_fixture_template(
        setid=setid,
        orch_id6=orch_id6,
        child_id6=child_id6,
        mutate_active=mutate_active,
    )
    shutil.copytree(
        tpl_repo,
        fixture,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
    )
    return (
        fixture,
        fixture / fake_rel,
        fixture / orch_rel,
        fixture / child_rel,
    )


def _clean_driver_env(
    fixture_root: Path, *, disable_restart: bool = False
) -> dict[str, str]:
    """Build environment for driving the driver as a subprocess pinned to the fixture."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(fixture_root)
    env.pop("AW_NO_REEXEC", None)
    env.pop("AW_REEXEC_FROM", None)
    env.pop("AW_EXECUTION_ROLE", None)
    env.pop("AW_PINNED_CHILD", None)
    env.pop("AW_PIN_KEEP_ROOT", None)
    if disable_restart:
        env["AW_NO_DRIVER_RESTART"] = "1"
    else:
        env.pop("AW_NO_DRIVER_RESTART", None)
    return env


def _find_single_run_dir(fixture_root: Path) -> Path:
    """Locate the single run directory created under .aw/records/runs/."""
    runs_dir = fixture_root / ".aw" / "records" / "runs"
    subdirs = [
        p for p in runs_dir.iterdir() if p.is_dir() and p.name.startswith("run-")
    ]
    assert len(subdirs) == 1, f"Expected 1 run dir, found: {subdirs}"
    return subdirs[0]


class RunfreshEndToEndTests(unittest.TestCase):
    """Integration suite proving restart behavior and linter drift resolution."""

    def test_e01_pre_run_linter_drift(self) -> None:
        """Validate Task group 1: pre-run lint reproduces the 2026-10-06 unknown field failure."""
        with tempfile.TemporaryDirectory() as td:
            fixture_root, _fake_host, orch_path, _child_path = make_runfresh_fixture(
                Path(td)
            )

            # Make a scratch copy of the orchestrator under executed/ with Runfresh-Probe added
            builder = RecordBuilder(fixture_root)
            scratch_orch = Path(
                builder.plan(
                    id6="orc002",
                    title="Test Orchestrator orc002",
                    when="2026-10-06",
                    plan_role="orchestrator",
                    set="rfset1",
                    order=0,
                    slug="orchestrator",
                    disposition="executed",
                    status="approved",
                    approval=None,
                    readiness="go",
                    priority="high",
                    work_kind="bug",
                    author="test",
                    highest_e_allocated="01",
                    scope_paths="tests/test_runfresh_end_to_end.py",
                    item_dependencies="none",
                    raw_fields={
                        "Concern": "Test orchestrator concern.",
                        "Scope": "Test orchestrator scope.",
                    },
                    body=_orchestrator_body("rfset1", "chd001"),
                )
            )
            builder.review(
                "orc002",
                when="2026-10-06",
                set="rfset1",
                order=0,
                slug="orchestrator",
                reviewer="test",
                verdict="APPROVE",
                readiness="go",
            )
            ctx = artifact_meta.legacy_context(fixture_root)
            tr_res = artifact_meta.append(
                "orc002",
                [
                    {
                        "op": "transition",
                        "from": "approved",
                        "to": "executed",
                        "message": "executed",
                    },
                    {
                        "op": "finalize",
                        "changed_paths": [],
                        "scope_result": "within",
                        "out_of_scope_paths": [],
                        "widened_paths": [],
                        "items": [],
                        "turns": [],
                    },
                ],
                project_context=ctx,
                actor={"tool": "tester"},
            )
            self.assertTrue(tr_res.get("committed"), f"transition failed: {tr_res!r}")
            scratch_text = scratch_orch.read_text(encoding="utf-8")
            scratch_text = scratch_text.replace(
                "# IPD: Test Orchestrator orc002\n",
                (
                    "# IPD: Test Orchestrator orc002\n\n"
                    "- Concern: Test orchestrator concern.\n"
                    "- Scope: Test orchestrator scope.\n"
                    "- Set: rfset1\n"
                    "- Order: 0\n"
                    f"- {_PROBE_FIELD}: x\n"
                ),
                1,
            )
            scratch_orch.write_text(scratch_text, encoding="utf-8")

            env = _clean_driver_env(fixture_root)

            # Pre-run lint with ORIGINAL package -> reports IPD-M103 unknown field
            lint_orig = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "agent_workflows",
                    "ipd",
                    "lint",
                    "--phase",
                    "post-transition",
                    str(scratch_orch),
                ],
                cwd=fixture_root,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(
                lint_orig.returncode,
                0,
                f"Expected lint failure with original package:\n{lint_orig.stdout}\n{lint_orig.stderr}",
            )
            combined_orig = lint_orig.stdout + lint_orig.stderr
            self.assertIn("IPD-M103", combined_orig)
            self.assertIn(f"{_PROBE_FIELD}: unknown field", combined_orig)

            # Edit the package in the fixture to recognize the field (Step a)
            schema_path = fixture_root / "agent_workflows" / "ipd_schema.py"
            schema_text = schema_path.read_text(encoding="utf-8")
            schema_text = schema_text.replace(
                "META_COVERAGE_CHECKED,\n",
                f'META_COVERAGE_CHECKED,\n        "{_PROBE_FIELD}",\n',
            )
            schema_path.write_text(schema_text, encoding="utf-8")

            # Pre-run lint with EDITED package -> reports no IPD-M103 finding
            lint_edited = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "agent_workflows",
                    "ipd",
                    "lint",
                    "--phase",
                    "post-transition",
                    str(scratch_orch),
                ],
                cwd=fixture_root,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                lint_edited.returncode,
                0,
                f"Expected conforming lint with edited package:\n{lint_edited.stdout}\n{lint_edited.stderr}",
            )
            self.assertNotIn("IPD-M103", lint_edited.stdout + lint_edited.stderr)

    def _drive_host_run(
        self,
        host: str,
        *,
        disable_restart: bool = False,
    ) -> tuple[
        subprocess.CompletedProcess[str],
        Path,
        dict[str, Any],
        list[dict[str, Any]],
        str,
        str,
    ]:
        """Execute a full driver run for host in a fresh temporary repository."""
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        setid = f"rf{host}"
        orch_id6 = "orcoc1" if host == "oc" else "oragy1"
        child_id6 = "chdoc1" if host == "oc" else "chagy1"

        fixture_root, fake_host, _orch_path, _child_path = make_runfresh_fixture(
            Path(td.name),
            setid=setid,
            orch_id6=orch_id6,
            child_id6=child_id6,
        )

        host_flag = "--opencode" if host == "oc" else "--agy"
        cmd = [
            sys.executable,
            "-m",
            "agent_workflows",
            host,
            "run",
            "start",
            setid,
            "--no-isolate-worktree",
            "--no-self-finalize",
            "--no-validate",
            host_flag,
            str(fake_host),
        ]
        env = _clean_driver_env(fixture_root, disable_restart=disable_restart)
        proc = subprocess.run(
            cmd, cwd=fixture_root, env=env, capture_output=True, text=True
        )
        if not (fixture_root / ".aw" / "records" / "runs").is_dir():
            raise AssertionError(
                f"Driver failed early (returncode={proc.returncode}):\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
            )

        run_dir = _find_single_run_dir(fixture_root)
        state_file = run_dir / "state.json"
        state = (
            json.loads(state_file.read_text(encoding="utf-8"))
            if state_file.is_file()
            else {}
        )
        events_file = run_dir / "events.jsonl"
        events: list[dict[str, Any]] = []
        if events_file.is_file():
            events = [
                json.loads(line)
                for line in events_file.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]

        return proc, fixture_root, state, events, orch_id6, child_id6

    def _get_prepare_only_options(self, host: str, fake_host: Path) -> dict[str, Any]:
        """Obtain state['options'] from a --prepare-only start of an identical fixture.

        Cached per worker keyed by host; returns a deep copy with only the host binary
        path updated to ``str(fake_host)`` so shared cache state is never mutated.
        """
        cached = _PREPARE_ONLY_OPTIONS_CACHE.get(host)
        if cached is None:
            with tempfile.TemporaryDirectory() as td:
                setid = f"rf{host}"
                orch_id6 = "orcoc1" if host == "oc" else "oragy1"
                child_id6 = "chdoc1" if host == "oc" else "chagy1"
                light_repo = clone_template_git_repo(
                    Path(td) / "repo", with_commit=True, branch="main"
                )
                (light_repo / ".gitignore").write_text(
                    ".aw/records/runs/\n.aw/state/\n.aw/worktrees/\n",
                    encoding="utf-8",
                )
                _seed_runfresh_plans(
                    light_repo,
                    setid=setid,
                    orch_id6=orch_id6,
                    child_id6=child_id6,
                )
                c_env = clean_git_env()
                subprocess.run(
                    ["git", "add", "--", ".gitignore", ".aw/records"],
                    cwd=light_repo,
                    env=c_env,
                    check=True,
                )
                subprocess.run(
                    ["git", "commit", "-qm", "seed plans"],
                    cwd=light_repo,
                    env=c_env,
                    check=True,
                )
                host_flag = "--opencode" if host == "oc" else "--agy"
                argv = [
                    host,
                    "run",
                    "start",
                    setid,
                    "--no-isolate-worktree",
                    "--no-self-finalize",
                    "--no-validate",
                    "--prepare-only",
                    host_flag,
                    str(fake_host),
                ]
                env = dict(os.environ)
                for key in (
                    "AW_NO_REEXEC",
                    "AW_REEXEC_FROM",
                    "AW_EXECUTION_ROLE",
                    "AW_PINNED_CHILD",
                    "AW_PIN_KEEP_ROOT",
                    "AW_NO_DRIVER_RESTART",
                ):
                    env.pop(key, None)
                with (
                    mock.patch.object(
                        host_sandbox_profile,
                        "detect_host_capabilities",
                        _cached_detect_host_capabilities,
                    ),
                    mock.patch.object(
                        oc_runner,
                        "detect_host_capabilities",
                        _cached_detect_host_capabilities,
                    ),
                ):
                    proc = run_cli_inproc(argv, cwd=light_repo, env=env)
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"prepare-only failed:\n{proc.stdout}\n{proc.stderr}",
                )
                run_dir = _find_single_run_dir(light_repo)
                state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
                cached = state.get("options", {})
                _PREPARE_ONLY_OPTIONS_CACHE[host] = copy.deepcopy(cached)
        result = copy.deepcopy(cached)
        host_opt_key = "opencode" if host == "oc" else "agy_executable"
        if host_opt_key in result:
            result[host_opt_key] = str(fake_host)
        return result

    def _verify_restart_enabled(self, host: str) -> None:
        """Run and assert restart-enabled case for the given host (E-02)."""
        proc, fixture_root, state, events, orch_id6, child_id6 = self._drive_host_run(
            host, disable_restart=False
        )
        fake_host = fixture_root / "fake_agent"
        expected_options = self._get_prepare_only_options(host, fake_host)
        self.assertEqual(
            proc.returncode,
            0,
            f"Driver run failed for {host} (restart enabled):\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}",
        )

        # 1. Exactly one driver-restarted event
        restarted_events = [e for e in events if e.get("event") == "driver-restarted"]
        self.assertEqual(
            len(restarted_events),
            1,
            f"Expected exactly 1 driver-restarted event for {host}, got {len(restarted_events)}",
        )
        restarted = restarted_events[0]
        self.assertEqual(restarted.get("previous_id6"), child_id6)
        self.assertIn(
            "agent_workflows/ipd_schema.py", restarted.get("changed_files", [])
        )

        # 2. state['driver']['loaded_code'] has two entries with different fingerprints
        loaded_code = state.get("driver", {}).get("loaded_code", [])
        self.assertEqual(
            len(loaded_code),
            2,
            f"Expected 2 loaded_code entries, got {len(loaded_code)}",
        )
        self.assertNotEqual(
            loaded_code[0].get("fingerprint"), loaded_code[1].get("fingerprint")
        )

        # 3. Orchestrator file under executed/ with - Status: executed
        executed_plans = list(
            (fixture_root / ".aw" / "records" / "plans" / "executed").glob(
                f"*-{orch_id6}-*.ipd.md"
            )
        )
        self.assertEqual(
            len(executed_plans),
            1,
            f"Expected orchestrator in executed/, found: {executed_plans}",
        )
        assert_field(executed_plans[0], "status", "executed")

        # 4. No refusal on orchestrator item
        orch_item = next(
            (it for it in state.get("queue", []) if it.get("id6") == orch_id6), None
        )
        self.assertIsNotNone(orch_item, "Orchestrator item not found in queue")
        assert orch_item is not None
        self.assertEqual(orch_item.get("status"), "executed")
        self.assertIsNone(
            orch_item.get("refusal"),
            f"Unexpected refusal on orchestrator: {orch_item.get('refusal')}",
        )

        # 5. stdout of resumed process shows 'Restarts: 1'
        self.assertIn("Restarts: 1", proc.stdout)

        # 6. Child item executed with exactly one attempt
        child_item = next(
            (it for it in state.get("queue", []) if it.get("id6") == child_id6), None
        )
        self.assertIsNotNone(child_item, "Child item not found in queue")
        assert child_item is not None
        self.assertEqual(child_item.get("status"), "executed")
        self.assertEqual(len(child_item.get("attempts", [])), 1)

        # 7. state['options'] equals state['options'] from --prepare-only
        self.assertEqual(state.get("options"), expected_options)

        # 8. state['set_sessions'] maps setid to child attempt's session id
        setid = f"rf{host}"
        child_session = child_item["attempts"][0].get("session_id") or child_item[
            "attempts"
        ][0].get("session")
        self.assertEqual(state.get("set_sessions", {}).get(setid), child_session)

    def _verify_restart_disabled(self, host: str) -> None:
        """Run and assert restart-disabled case (AW_NO_DRIVER_RESTART=1) for the given host (E-02)."""
        _proc, _fixture_root, state, events, orch_id6, _child_id6 = (
            self._drive_host_run(host, disable_restart=True)
        )

        # 1. No driver-restarted event
        restarted_events = [e for e in events if e.get("event") == "driver-restarted"]
        self.assertEqual(
            len(restarted_events),
            0,
            f"Expected 0 driver-restarted events when restart is disabled, got {len(restarted_events)}",
        )

        # 2. Orchestrator ends fail-depend with refusal.code == 'finalize-refused'
        orch_item = next(
            (it for it in state.get("queue", []) if it.get("id6") == orch_id6), None
        )
        self.assertIsNotNone(orch_item, "Orchestrator item not found in queue")
        assert orch_item is not None
        self.assertEqual(orch_item.get("status"), "fail-depend")
        refusal = orch_item.get("refusal") or {}
        self.assertEqual(refusal.get("code"), "finalize-refused")
        reason = refusal.get("reason", "")
        self.assertIn("IPD-M103", reason)
        self.assertIn(_PROBE_FIELD, reason)

    def test_e02_oc_restart_enabled(self) -> None:
        """E-02 oc host: restart enabled retires orchestrator cleanly on reloaded schema."""
        self._verify_restart_enabled("oc")

    def test_e02_oc_restart_disabled(self) -> None:
        """E-02 oc host: restart disabled (AW_NO_DRIVER_RESTART=1) refuses orchestrator retirement."""
        self._verify_restart_disabled("oc")

    def test_e02_agy_restart_enabled(self) -> None:
        """E-02 agy host: restart enabled retires orchestrator cleanly on reloaded schema."""
        self._verify_restart_enabled("agy")

    def test_e02_agy_restart_disabled(self) -> None:
        """E-02 agy host: restart disabled (AW_NO_DRIVER_RESTART=1) refuses orchestrator retirement."""
        self._verify_restart_disabled("agy")

    def test_e05_nested_call_pin_reestablished_after_exec(self) -> None:
        """E-05: nested-call pin re-established after a restart via os.execv."""
        with tempfile.TemporaryDirectory() as td:
            fixture_root, _fake_host, _orch, _child = make_runfresh_fixture(Path(td))
            script_path = fixture_root / "nested_pin_script.py"
            script_path.write_text(_NESTED_PIN_SCRIPT, encoding="utf-8")
            events_path = fixture_root / "events.jsonl"

            env = _clean_driver_env(fixture_root)
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script_path),
                    "phase1",
                    str(events_path),
                    str(fixture_root),
                ],
                cwd=fixture_root,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"Nested pin script failed:\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}",
            )

            self.assertTrue(events_path.is_file(), "events.jsonl not written")
            events = [
                json.loads(line)
                for line in events_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            verified = [e for e in events if e.get("event") == "tool-identity-verified"]
            self.assertEqual(
                len(verified),
                2,
                f"Expected 2 tool-identity-verified events, got {len(verified)}",
            )

            expected_module = os.path.realpath(
                str(fixture_root / "agent_workflows" / "__init__.py")
            )
            for idx, ev in enumerate(verified, start=1):
                self.assertEqual(
                    ev.get("expected_module"),
                    expected_module,
                    f"Event {idx} expected_module mismatch",
                )
                self.assertEqual(
                    ev.get("child_module"),
                    expected_module,
                    f"Event {idx} child_module mismatch",
                )
                self.assertEqual(
                    ev.get("child_module"),
                    ev.get("expected_module"),
                    f"Event {idx} child_module does not equal expected_module",
                )
