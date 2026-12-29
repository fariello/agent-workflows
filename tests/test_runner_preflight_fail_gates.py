"""Multi-host behavioral end-to-end tests for guaranteed-fail-gate runner preflight.

Covers IPD 67gaq-zij25 (Set runpreflight, Order 02):
- E-01 / V-01: `runner_shared.execute_item_core` worktree-relative filtering of
  advisory `release_gate_warnings` so sibling warnings inside `.aw/worktrees/<id6>/`
  are not falsely emitted.
- E-02 / V-02: Freeze-time whole-run refusal in `runner_shared.enforce_freeze_time_refusal`
  across `aw agy run`, `aw oc run`, and `aw kiro run` (including `--prepare-only`) for
  ungated live bugs, uncarried `execute` IPD obligations, quarantined IPDs, and active
  foreign merges (`MERGE_HEAD`), with zero run dirs, zero worktrees, and zero turns.
- E-03 / V-03: Pre-dispatch Category A circuit-breaker (`preflight-repo-refused`, zero
  cascading dispatches) and Category B item-local refusal (`preflight-item-refused`,
  including dirty orchestrator refusal before `dispatch_orchestrator_item`) in
  `runner_shared.run_queue_core` across `agy`, `oc`, and `kiro`.
- E-04 / V-04: Category C positive pass-through across `agy` and `oc`.

All tests assert strictly on observable behavior, exit codes, `state.json`,
`events.jsonl`, stderr messages, Git worktrees, and patched launcher calls
(no production source inspection per `GUIDING_PRINCIPLES.md` P16).
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    host_capability_registry as hcr,
    host_sandbox_profile as hsp,
    ipd_lifecycle,
    run_preflight,
    runner_shared,
)
from agent_workflows.runners import (
    agy as agy_runner,
    kiro as kiro_runner,
    oc as oc_runner,
)
from tests import support
from tests.record_builder import RecordBuilder

_GIT_TRANSIENT_IGNORE = shutil.ignore_patterns(
    "maintenance.lock", "gc.pid", "auto-gc.pid"
)
_BASE_REPO_TEMPLATES: dict[bool, Path] = {}


@pytest.fixture(autouse=True)
def _fast_preflight_fail_gates_runtime() -> Iterator[None]:
    """Use in-process pinned CLI dispatch and skip real suite baseline runs."""
    with (
        support.inproc_pinned_cli(),
        mock.patch.object(
            runner_shared,
            "start_suite_baseline",
            return_value=(
                None,
                runner_shared.suite_baseline_absent(
                    "disabled in unit fixture", base_commit=""
                ),
            ),
        ),
    ):
        yield


# Core marks are applied per test: single-host freeze-time refusal, circuit-breaker,
# item-local refusal, and clean pass-through invariants stay in `core`, while full
# multi-host (`agy`/`oc`/`kiro`) and isolated-worktree matrices remain in thorough.

ALL_HOSTS = ("agy", "oc", "kiro")
AGY_OC_HOSTS = ("agy", "oc")
ALL_HOSTS_CORE_AGY = (pytest.param("agy", marks=pytest.mark.core), "oc", "kiro")
ALL_HOSTS_CORE_OC = ("agy", pytest.param("oc", marks=pytest.mark.core), "kiro")
AGY_OC_CORE_AGY = (pytest.param("agy", marks=pytest.mark.core), "oc")


def _host_module(host: str) -> Any:
    if host == "agy":
        return agy_runner
    if host == "oc":
        return oc_runner
    if host == "kiro":
        return kiro_runner
    raise ValueError(f"Unknown host: {host}")


def _host_launcher_attr(host: str) -> str:
    if host == "agy":
        return "run_agy_turn"
    if host == "oc":
        return "run_opencode"
    if host == "kiro":
        return "run_kiro_turn"
    raise ValueError(f"Unknown host: {host}")


def _fake_host_capabilities(host: str) -> hsp.HostSandboxCapabilities:
    return hsp.HostSandboxCapabilities(
        supports_inline_permissions=True,
        supports_read_only_phase=True,
        supports_session_resume=True,
        emits_structured_tool_events=True,
        emits_child_permission_events=True,
        supports_process_tree_kill=True,
        supports_os_sandbox=False,
        supports_commit_gateway=True,
        supports_fresh_verifier_session=True,
        supports_deny_tcp_port=False,
        supports_egress_filtering=False,
        supports_kiro_v3_contract=(host == "kiro"),
        platform="linux",
        sandbox_mechanism="none",
        host_version="3.0.0" if host == "kiro" else "1.0.0",
        host_qualification_status="qualified" if host == "kiro" else "native",
        probe_notes={},
    )


def _fake_kiro_qualification(
    *_args: Any, **_kwargs: Any
) -> tuple[hsp.HostSandboxCapabilities, hcr.KiroQualificationVerdict]:
    caps = _fake_host_capabilities("kiro")
    verdict = hcr.KiroQualificationVerdict(
        qualified=True,
        status="qualified",
        version="3.0.0",
        reasons=(),
        capability_statuses={},
    )
    return caps, verdict


@contextlib.contextmanager
def _patch_host_env(
    host: str,
    *,
    launcher: Any,
):
    """Patch the host turn launcher (and offline capability/Kiro V3 stubs)."""
    mod = _host_module(host)
    attr = _host_launcher_attr(host)

    def _normalized_launcher(*args: Any, **kwargs: Any) -> Any:
        # oc.run_opencode(state, run_dir, item, plan_path, prompt_path, attempt_no, ...)
        # agy.run_agy_turn(state, run_dir, item, prompt_path, attempt_no, ...)
        # kiro.run_kiro_turn(state, run_dir, item, prompt_path, attempt_no, ...)
        state = args[0]
        rdir = args[1]
        item = args[2]
        if host == "oc":
            prompt_path = args[4]
            attempt_no = args[5]
        else:
            prompt_path = args[3]
            attempt_no = args[4]
        return launcher(state, rdir, item, prompt_path, attempt_no, **kwargs)

    with contextlib.ExitStack() as stack:
        patched_launcher = stack.enter_context(
            mock.patch.object(mod, attr, side_effect=_normalized_launcher)
        )
        stack.enter_context(
            mock.patch.object(
                hsp,
                "detect_host_capabilities",
                side_effect=lambda h, **_kw: _fake_host_capabilities(str(h)),
            )
        )
        if host == "kiro":
            stack.enter_context(
                mock.patch.object(
                    kiro_runner,
                    "preflight_kiro_qualification",
                    side_effect=_fake_kiro_qualification,
                )
            )
            stack.enter_context(
                mock.patch.object(
                    kiro_runner,
                    "resolve_kiro",
                    return_value="/usr/bin/fake-kiro-cli",
                )
            )
        yield patched_launcher


def _fail_fast_launcher(*_args: Any, **_kwargs: Any) -> Any:
    raise AssertionError(
        "Agent turn launcher must not be called when preflight refuses"
    )


def _git(
    cwd: Path,
    *args: str,
    check: bool = True,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=check,
        env=env,
    )


def _worktree_count(repo: Path) -> int:
    out = _git(repo, "worktree", "list", "--porcelain").stdout
    return sum(1 for line in out.splitlines() if line.startswith("worktree "))


def _run_dir_names(repo: Path) -> list[str]:
    sr = runner_shared.state_root(repo)
    if not sr.is_dir():
        return []
    return sorted(p.name for p in sr.iterdir() if p.is_dir())


def _ensure_schema2(repo: Path) -> None:
    cfg_path = repo / ".aw" / "config" / "project.json"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {}
    if cfg_path.is_file():
        try:
            loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            pass
    data["metadata_schema"] = 2
    cfg_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _get_base_repo_template(*, with_planned_release: bool) -> Path:
    """Build one worker-cached committed base repo per ``with_planned_release`` flag."""
    cached = _BASE_REPO_TEMPLATES.get(with_planned_release)
    if cached is not None and (cached / ".git").is_dir():
        return cached

    from tests.repo_template import copy_template_repo

    tmp_root = Path(
        tempfile.mkdtemp(prefix=f"aw-preflight-tpl-{int(with_planned_release)}-")
    )
    support.register_process_tempdir(
        tmp_root,
        reset=lambda k=with_planned_release: _BASE_REPO_TEMPLATES.pop(k, None),
    )
    tpl = copy_template_repo(tmp_root / "repo")
    _ensure_schema2(tpl)
    (tpl / "README.md").write_text("# Runner Preflight Test Repo\n", encoding="utf-8")
    if with_planned_release:
        RecordBuilder(tpl).release(
            version="1.0.0",
            id6="rel001",
            status="planned",
            when="2026-09-01",
            slug="v1",
        )
    c_env = support.clean_git_env()
    _git(tpl, "add", ".", env=c_env)
    _git(tpl, "commit", "-qm", "initial commit", env=c_env)
    _BASE_REPO_TEMPLATES[with_planned_release] = tpl
    return tpl


def _make_repo(root: Path, *, with_planned_release: bool = True) -> Path:
    tpl = _get_base_repo_template(with_planned_release=with_planned_release)
    root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        tpl,
        root,
        symlinks=True,
        dirs_exist_ok=True,
        copy_function=shutil.copy,
        ignore=_GIT_TRANSIENT_IGNORE,
    )
    return root


def _commit_all(repo: Path, msg: str) -> None:
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", msg)


def _add_backlog(
    repo: Path,
    *,
    id6: str,
    status: str = "open",
    work_kind: str = "feature",
    blocks_release: str | None = None,
    setid: str | None = None,
    slug: str = "item",
    summary: str = "Test backlog item",
) -> Path:
    extra: dict[str, str] = {}
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    p = RecordBuilder(repo).backlog(
        id6=id6,
        status=status,
        set=id6 if setid is None else setid,
        priority="high",
        work_kind=work_kind,
        summary=summary,
        when="2026-10-15",
        slug=slug,
        history=[f"- 2026-10-15 {status} (tester): created"],
        **extra,
    )
    assert isinstance(p, Path)
    return p


def _add_plan(
    repo: Path,
    *,
    id6: str,
    status: str = "approved",
    setid: str = "demo",
    order: int = 1,
    slug: str = "plan",
    when: str = "2026-10-15",
    deferred_section: str = "None.",
    plan_role: str | None = None,
    from_backlog: str | None = None,
    blocks_release: str | None = None,
    disposition: str = "pending",
    extra_body: str = "",
    body_prefix: str = "",
    raw_fields: dict[str, str] | None = None,
    child_table_rows: list[str] | None = None,
) -> Path:
    gated = status in ("reviewed", "approved", "auto-approved")
    history = [f"- {when} {status} (tester): {status}"]
    if gated:
        history.append(f"- {when} /plan-review (tester): APPROVE")
    extra: dict[str, str] = {}
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    if plan_role is not None:
        extra["plan_role"] = plan_role

    if plan_role == "orchestrator":
        rows = child_table_rows or [
            "| 01 | `chd001` | `20261015-orch-01-chd001-child.ipd.md` | child work | `none` |"
        ]
        child_block = (
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Id | File | What it does | Depends on |\n"
            "|---|---|---|---|---|\n" + "\n".join(rows) + "\n\n"
            "## Completion criteria (the whole Set is done only when)\n\n"
            "- All children reach executed.\n\n"
            "## Cross-IPD validation\n\n"
            "- Children validate their own outputs.\n\n"
        )
        checklist = (
            "### Task group 1: Children\n\n"
            "- [ ] E-01 CONFIRM chd001 REACHED executed\n"
            "  - Depends on: none\n"
            "  - Expected outcome: chd001 is under executed/\n"
            "  - Execution state: pending\n"
        )
        validation = (
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: paste aw find plans chd001 output.\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n"
        )
        proposed = "Orchestrate child plans.\n"
        scope_paths = f".aw/records/plans/pending/{when.replace('-', '')}-{setid}-{order:02d}-{id6}-{slug}.ipd.md"
    else:
        child_block = ""
        checklist = (
            "### Task group 1: work\n\n"
            "- [ ] E-01 Perform step\n"
            "  - Depends on: none\n"
            "  - Expected outcome: step done\n"
            "  - Execution state: pending\n"
        )
        validation = (
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: paste verification output.\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n"
        )
        proposed = "1. Update README.md.\n"
        scope_paths = "README.md"

    body = (
        f"{body_prefix}"
        f"## Goal\n\nGoal for {id6}.\n\n"
        f"## Detailed Implementation Checklist (TODO)\n\n{checklist}\n"
        f"{child_block}"
        "## Project conventions discovered (Step 0)\n\nNone.\n\n"
        "## Findings\n\nNone.\n\n"
        f"## Proposed changes (ordered, validatable)\n\n{proposed}\n"
        f"## Deferred / out of scope (with reason)\n\n{deferred_section}\n\n"
        "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
        "## Required tests / validation\n\n- None.\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\nNone.\n\n"
        f"## Validation and cross-check (verify before reporting done)\n\n{validation}\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
        f"{extra_body}"
    )

    p = RecordBuilder(repo).plan(
        id6=id6,
        title=f"Plan {id6}",
        when=when,
        set=setid,
        order=order,
        slug=slug,
        status=status,
        disposition=disposition,
        scope_paths=scope_paths,
        item_dependencies="none",
        priority="medium",
        work_kind="feature",
        author="tester",
        highest_e_allocated="01",
        readiness="go-pending-approval" if gated else None,
        approval=f"{when}, tester" if status == "approved" else None,
        history=history,
        body=body,
        raw_fields=raw_fields,
        **extra,
    )
    assert isinstance(p, Path)
    return p


def _parse_start_args(
    host: str,
    repo: Path,
    selectors: list[str],
    *,
    extra_flags: list[str] | None = None,
) -> Any:
    mod = _host_module(host)
    argv = ["start", *selectors, "--repo", str(repo), "--quiet"]
    if host == "kiro":
        argv.extend(["--kiro", "/usr/bin/fake-kiro-cli"])
    if extra_flags:
        argv.extend(extra_flags)
    return mod.build_parser().parse_args(argv)


def _create_prebuilt_run(
    repo: Path,
    *,
    host: str,
    run_id: str,
    queue: list[dict[str, Any]],
    isolate_worktree: bool = True,
) -> Path:
    run_dir = runner_shared.state_root(repo) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    options: dict[str, Any] = {
        "isolate_worktree": isolate_worktree,
        "retry_budget": 0,
        "no_verify": True,
        "validate": False,
        "timeout": 60,
        "stall_timeout": 60,
        "quiet": True,
    }
    if host == "kiro":
        options["kiro_executable"] = "/usr/bin/fake-kiro-cli"
        options["model"] = "kiro-default"
    state: dict[str, Any] = {
        "schema_version": 1,
        "run_id": run_id,
        "host": host,
        "repo": str(repo),
        "created_at": runner_shared.utc_now(),
        "options": options,
        "host_capabilities": {
            "host": host,
            "observed_at": runner_shared.utc_now(),
            "descriptor": _fake_host_capabilities(host).to_dict(),
        },
        "queue": queue,
        "execution_order": [],
        "set_sessions": {},
    }
    (run_dir / "state.json").write_text(
        json.dumps(state, indent=2) + "\n", encoding="utf-8"
    )
    (run_dir / "events.jsonl").write_text("", encoding="utf-8")
    return run_dir


def _read_events(run_dir: Path) -> list[dict[str, Any]]:
    events_path = run_dir / "events.jsonl"
    if not events_path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for line in events_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


# =============================================================================
# E-02 / V-02: Freeze-time whole-run refusal across agy, oc, and kiro
# =============================================================================


@pytest.mark.parametrize("host", ALL_HOSTS_CORE_AGY)
def test_freeze_time_refusal_87hum_dez85_backlog_set(tmp_path: Path, host: str) -> None:
    """3 open ungated bugs + 3 clean features refuse upfront with zero durable state."""
    repo = _make_repo(tmp_path / f"repo-{host}", with_planned_release=True)
    for idx in range(1, 4):
        _add_backlog(
            repo,
            id6=f"bug00{idx}",
            work_kind="bug",
            blocks_release=None,
            setid="mixset",
            slug=f"bug-{idx}",
            summary=f"Ungated bug {idx}",
        )
    for idx in range(1, 4):
        _add_backlog(
            repo,
            id6=f"ftr00{idx}",
            work_kind="feature",
            blocks_release=None,
            setid="mixset",
            slug=f"feature-{idx}",
            summary=f"Clean feature {idx}",
        )
    _commit_all(repo, "add 3 ungated bugs and 3 features")

    mod = _host_module(host)
    args = _parse_start_args(
        host,
        repo,
        ["bug001", "bug002", "bug003", "ftr001", "ftr002", "ftr003"],
        extra_flags=["--type", "backlog"],
    )
    worktrees_before = _worktree_count(repo)

    with _patch_host_env(host, launcher=_fail_fast_launcher) as launcher_mock:
        with pytest.raises(runner_shared.DriverError) as exc_info:
            mod.initialize_run(args)

    msg = str(exc_info.value)
    assert "[RUN-PREFLIGHT-GATE]" in msg
    assert "check.live-bug-ungated" in msg
    for bid in ("bug001", "bug002", "bug003"):
        assert bid in msg
    assert "aw backlog set open" in msg
    assert "--blocks-release next" in msg
    assert "No work started, and nothing durable was created." in msg
    assert _run_dir_names(repo) == []
    assert _worktree_count(repo) == worktrees_before
    assert launcher_mock.call_count == 0


@pytest.mark.parametrize("host", ALL_HOSTS)
def test_freeze_time_refusal_prepare_only_backlog_set(
    tmp_path: Path, host: str
) -> None:
    """--prepare-only refuses guaranteed fail-gates identically with zero durable state."""
    repo = _make_repo(tmp_path / f"repo-{host}", with_planned_release=True)
    _add_backlog(
        repo,
        id6="bug010",
        work_kind="bug",
        blocks_release=None,
        setid="prepset",
        slug="bug-10",
    )
    _add_backlog(
        repo,
        id6="ftr010",
        work_kind="feature",
        blocks_release=None,
        setid="prepset",
        slug="ftr-10",
    )
    _commit_all(repo, "add prep set")

    mod = _host_module(host)
    args = _parse_start_args(
        host,
        repo,
        ["bug010", "ftr010"],
        extra_flags=["--type", "backlog", "--prepare-only"],
    )
    worktrees_before = _worktree_count(repo)

    with _patch_host_env(host, launcher=_fail_fast_launcher) as launcher_mock:
        with pytest.raises(runner_shared.DriverError) as exc_info:
            mod.initialize_run(args)

    msg = str(exc_info.value)
    assert "[RUN-PREFLIGHT-GATE]" in msg
    assert "check.live-bug-ungated" in msg
    assert "bug010" in msg
    assert "No work started, and nothing durable was created." in msg
    assert _run_dir_names(repo) == []
    assert _worktree_count(repo) == worktrees_before
    assert launcher_mock.call_count == 0


@pytest.mark.parametrize("host", ALL_HOSTS)
def test_freeze_time_refusal_single_feature_with_ungated_sibling_bug(
    tmp_path: Path, host: str
) -> None:
    """Single clean feature queued when a sibling open bug is ungated refuses upfront."""
    repo = _make_repo(tmp_path / f"repo-{host}", with_planned_release=True)
    _add_backlog(
        repo,
        id6="sibbug",
        work_kind="bug",
        blocks_release=None,
        setid="sibbug",
        slug="sibling-bug",
    )
    _add_backlog(
        repo,
        id6="clnftr",
        work_kind="feature",
        blocks_release=None,
        setid="clnftr",
        slug="clean-feature",
    )
    _commit_all(repo, "add sibling ungated bug and clean feature")

    mod = _host_module(host)
    args = _parse_start_args(host, repo, ["clnftr"], extra_flags=["--type", "backlog"])
    worktrees_before = _worktree_count(repo)

    with _patch_host_env(host, launcher=_fail_fast_launcher) as launcher_mock:
        with pytest.raises(runner_shared.DriverError) as exc_info:
            mod.initialize_run(args)

    msg = str(exc_info.value)
    assert "[RUN-PREFLIGHT-GATE]" in msg
    assert "check.live-bug-ungated" in msg
    assert "sibbug" in msg
    assert "No work started, and nothing durable was created." in msg
    assert _run_dir_names(repo) == []
    assert _worktree_count(repo) == worktrees_before
    assert launcher_mock.call_count == 0


@pytest.mark.parametrize("host", ALL_HOSTS)
def test_freeze_time_refusal_execute_ipd_uncarried_obligation(
    tmp_path: Path, host: str
) -> None:
    """Approved execute IPD with uncarried deferred row, dangling carrier, or abandoned
    terminal carrier refuses upfront; finished done/executed carrier passes cleanly."""
    # Case 1: uncarried deferred row
    repo1 = _make_repo(tmp_path / f"uncarried-{host}")
    _add_plan(
        repo1,
        id6="unc001",
        status="approved",
        setid="uncset",
        deferred_section="- Deferred follow-up work with no carrier declared.",
    )
    _commit_all(repo1, "add uncarried execute plan")

    mod = _host_module(host)
    args1 = _parse_start_args(host, repo1, ["unc001"])
    with _patch_host_env(host, launcher=_fail_fast_launcher) as launcher_mock:
        with pytest.raises(runner_shared.DriverError) as exc1:
            mod.initialize_run(args1)
    msg1 = str(exc1.value)
    assert "[RUN-PREFLIGHT-GATE]" in msg1
    assert "check.ipd-uncarried-obligation" in msg1
    assert "- Carrier" in msg1
    assert "No work started, and nothing durable was created." in msg1
    assert _run_dir_names(repo1) == []
    assert launcher_mock.call_count == 0

    # Case 2: dangling carrier + abandoned terminal carriers (superseded, not-executed, parked)
    repo2 = _make_repo(tmp_path / f"carriers-{host}")
    _add_plan(
        repo2,
        id6="sup001",
        status="superseded",
        setid="sup001",
        disposition="superseded",
    )
    _add_plan(
        repo2,
        id6="nex001",
        status="not-executed",
        setid="nex001",
        disposition="not-executed",
    )
    _add_backlog(repo2, id6="prk001", status="parked", work_kind="feature")
    _add_backlog(repo2, id6="don001", status="done", work_kind="feature")
    _add_plan(
        repo2,
        id6="exe001",
        status="executed",
        setid="exe001",
        disposition="executed",
    )

    _add_plan(
        repo2,
        id6="dng001",
        status="approved",
        setid="dngset",
        deferred_section="- Dangling follow-up.\n  - Carrier: nosuch",
    )
    _add_plan(
        repo2,
        id6="abn001",
        status="approved",
        setid="abnset",
        deferred_section=(
            "- Abandoned superseded carrier.\n  - Carrier: sup001\n"
            "- Abandoned not-executed carrier.\n  - Carrier: nex001\n"
            "- Abandoned parked carrier.\n  - Carrier: prk001"
        ),
    )
    _add_plan(
        repo2,
        id6="fin001",
        status="approved",
        setid="finset",
        deferred_section=(
            "- Finished backlog carrier.\n  - Carrier: don001\n"
            "- Finished plan carrier.\n  - Carrier: exe001"
        ),
    )
    _commit_all(repo2, "add carrier scenarios")

    for bad_id in ("dng001", "abn001"):
        args_bad = _parse_start_args(host, repo2, [bad_id])
        with _patch_host_env(host, launcher=_fail_fast_launcher) as launcher_mock:
            with pytest.raises(runner_shared.DriverError) as exc_bad:
                mod.initialize_run(args_bad)
        msg_bad = str(exc_bad.value)
        assert "[RUN-PREFLIGHT-GATE]" in msg_bad
        assert "check.ipd-uncarried-obligation" in msg_bad
        assert "- Carrier" in msg_bad
        assert "No work started, and nothing durable was created." in msg_bad
        assert _run_dir_names(repo2) == []
        assert launcher_mock.call_count == 0

    # Finished carrier (done / executed) emits only info advisory -> passes cleanly.
    args_fin = _parse_start_args(
        host, repo2, ["fin001"], extra_flags=["--prepare-only"]
    )
    with _patch_host_env(host, launcher=_fail_fast_launcher):
        run_dir = mod.initialize_run(args_fin)
    assert run_dir.is_dir()


@pytest.mark.parametrize("host", ALL_HOSTS_CORE_AGY)
def test_freeze_time_refusal_quarantined_ipd_execute(tmp_path: Path, host: str) -> None:
    """Pending quarantined IPD queued for execute refuses upfront at freeze time."""
    repo = _make_repo(tmp_path / f"quar-{host}")
    _add_plan(
        repo,
        id6="qur001",
        status="approved",
        setid="qurset",
        body_prefix=(
            "- Quarantine: blocked on external dependency\n"
            "- Quarantine owner: tester\n"
            "- Quarantine follow-up: revisit after unblock\n\n"
        ),
    )
    _commit_all(repo, "add quarantined plan")

    mod = _host_module(host)
    args = _parse_start_args(host, repo, ["qur001"])
    worktrees_before = _worktree_count(repo)

    with _patch_host_env(host, launcher=_fail_fast_launcher) as launcher_mock:
        with pytest.raises(runner_shared.DriverError) as exc_info:
            mod.initialize_run(args)

    msg = str(exc_info.value)
    assert "[RUN-STRUCTURE-PREFLIGHT]" in msg
    assert "quarantined" in msg.lower()
    assert "aw check plans" in msg
    assert "No work started, and nothing durable was created." in msg
    assert _run_dir_names(repo) == []
    assert _worktree_count(repo) == worktrees_before
    assert launcher_mock.call_count == 0


@pytest.mark.parametrize("host", ALL_HOSTS)
def test_freeze_time_refusal_foreign_merge_head(tmp_path: Path, host: str) -> None:
    """Active foreign MERGE_HEAD on main refuses upfront with preflight.foreign-merge."""
    repo = _make_repo(tmp_path / f"merge-{host}")
    _add_plan(repo, id6="mrg001", status="approved", setid="mrgset")
    _commit_all(repo, "add clean execute plan")

    head_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    git_dir = Path(_git(repo, "rev-parse", "--git-dir").stdout.strip())
    if not git_dir.is_absolute():
        git_dir = repo / git_dir
    (git_dir / "MERGE_HEAD").write_text(head_sha + "\n", encoding="utf-8")

    mod = _host_module(host)
    args = _parse_start_args(host, repo, ["mrg001"])
    worktrees_before = _worktree_count(repo)

    with _patch_host_env(host, launcher=_fail_fast_launcher) as launcher_mock:
        with pytest.raises(runner_shared.DriverError) as exc_info:
            mod.initialize_run(args)

    msg = str(exc_info.value)
    assert "[RUN-PREFLIGHT-GATE]" in msg
    assert "preflight.foreign-merge" in msg
    assert "No work started, and nothing durable was created." in msg
    assert _run_dir_names(repo) == []
    assert _worktree_count(repo) == worktrees_before
    assert launcher_mock.call_count == 0


# =============================================================================
# E-03 / V-03: run_queue_core Category A circuit-breaker & Category B item refusal
# =============================================================================


@pytest.mark.parametrize("host", ALL_HOSTS_CORE_AGY)
def test_circuit_breaker_backlog_queue_zero_turns_and_worktrees(
    tmp_path: Path, host: str
) -> None:
    """Pre-built 6-item backlog queue (3 ungated bugs + 3 features) circuit-breaks on
    resume with 0 turns, 0 worktrees, all 6 marked fail-gate, and one preflight-repo-refused event."""
    repo = _make_repo(tmp_path / f"cb6-{host}", with_planned_release=True)
    queue: list[dict[str, Any]] = []
    pos = 0
    for idx in range(1, 4):
        pos += 1
        p = _add_backlog(
            repo,
            id6=f"bug10{idx}",
            work_kind="bug",
            blocks_release=None,
            setid="cbset",
            slug=f"bug-{idx}",
        )
        queue.append(
            {
                "position": pos,
                "id6": f"bug10{idx}",
                "setid": "cbset",
                "configured_file": str(p.relative_to(repo)),
                "artifact_type": "backlog",
                "dependencies": [],
                "kind": None,
                "order": None,
                "from_backlog": None,
                "initial_status": "open",
                "action": "plan",
                "status": "queued",
                "attempts": [],
            }
        )
    for idx in range(1, 4):
        pos += 1
        p = _add_backlog(
            repo,
            id6=f"ftr10{idx}",
            work_kind="feature",
            blocks_release=None,
            setid="cbset",
            slug=f"ftr-{idx}",
        )
        queue.append(
            {
                "position": pos,
                "id6": f"ftr10{idx}",
                "setid": "cbset",
                "configured_file": str(p.relative_to(repo)),
                "artifact_type": "backlog",
                "dependencies": [],
                "kind": None,
                "order": None,
                "from_backlog": None,
                "initial_status": "open",
                "action": "plan",
                "status": "queued",
                "attempts": [],
            }
        )
    _commit_all(repo, "add 6-item mixed backlog set")

    run_dir = _create_prebuilt_run(
        repo, host=host, run_id=f"run-cb6-{host}", queue=queue, isolate_worktree=True
    )
    mod = _host_module(host)
    worktrees_before = _worktree_count(repo)
    err_buf = io.StringIO()
    out_buf = io.StringIO()

    with _patch_host_env(host, launcher=_fail_fast_launcher) as launcher_mock:
        with (
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(err_buf),
        ):
            rc = mod.run_queue(run_dir, retry_incomplete=False)

    assert rc != 0
    assert launcher_mock.call_count == 0
    assert _worktree_count(repo) == worktrees_before
    assert "[RUN-PREFLIGHT-GATE]" in err_buf.getvalue()

    state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    assert "preflight_repo_refusal" in state
    assert (
        state["preflight_repo_refusal"]["code"]
        == run_preflight.RUN_PREFLIGHT_REPO_REFUSAL_CODE
    )
    for entry in state["queue"]:
        assert entry["status"] == "fail-gate"
        assert entry["attempts"] == []
        refusal = entry.get("refusal") or {}
        assert refusal.get("code") == run_preflight.RUN_PREFLIGHT_REPO_REFUSAL_CODE

    repo_events = [
        ev
        for ev in _read_events(run_dir)
        if ev.get("event") == "preflight-repo-refused"
    ]
    assert len(repo_events) == 1
    assert set(repo_events[0]["affected_ids"]) == {
        "bug101",
        "bug102",
        "bug103",
        "ftr101",
        "ftr102",
        "ftr103",
    }
    assert "check.live-bug-ungated" in repo_events[0]["rules"]


@pytest.mark.parametrize("host", ALL_HOSTS)
def test_circuit_breaker_mid_run_sibling_bug_halts_feature_queue(
    tmp_path: Path, host: str
) -> None:
    """Clean feature queue frozen in state.json halts with 0 turns when an ungated
    sibling bug is introduced on main before resume."""
    repo = _make_repo(tmp_path / f"cbdrift-{host}", with_planned_release=True)
    queue: list[dict[str, Any]] = []
    for idx in range(1, 4):
        p = _add_backlog(
            repo,
            id6=f"ftr20{idx}",
            work_kind="feature",
            blocks_release=None,
            setid="ftrset",
            slug=f"ftr-{idx}",
        )
        queue.append(
            {
                "position": idx,
                "id6": f"ftr20{idx}",
                "setid": "ftrset",
                "configured_file": str(p.relative_to(repo)),
                "artifact_type": "backlog",
                "dependencies": [],
                "kind": None,
                "order": None,
                "from_backlog": None,
                "initial_status": "open",
                "action": "plan",
                "status": "queued",
                "attempts": [],
            }
        )
    _commit_all(repo, "add clean feature set")

    run_dir = _create_prebuilt_run(
        repo,
        host=host,
        run_id=f"run-cbdrift-{host}",
        queue=queue,
        isolate_worktree=True,
    )

    # Introduce an ungated open bug on main after queue freeze (simulating mid-run drift / resume).
    _add_backlog(
        repo,
        id6="newbug",
        work_kind="bug",
        blocks_release=None,
        setid="newbug",
        slug="drifted-bug",
    )
    _commit_all(repo, "introduce ungated sibling bug")

    mod = _host_module(host)
    worktrees_before = _worktree_count(repo)
    buf = io.StringIO()

    with _patch_host_env(host, launcher=_fail_fast_launcher) as launcher_mock:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = mod.run_queue(run_dir, retry_incomplete=False)

    assert rc != 0
    assert launcher_mock.call_count == 0
    assert _worktree_count(repo) == worktrees_before

    state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    for entry in state["queue"]:
        assert entry["status"] == "fail-gate"
        assert (entry.get("refusal") or {}).get(
            "code"
        ) == run_preflight.RUN_PREFLIGHT_REPO_REFUSAL_CODE
    repo_events = [
        ev
        for ev in _read_events(run_dir)
        if ev.get("event") == "preflight-repo-refused"
    ]
    assert len(repo_events) == 1
    assert set(repo_events[0]["affected_ids"]) == {"ftr201", "ftr202", "ftr203"}


@pytest.mark.parametrize("host", ALL_HOSTS)
@pytest.mark.parametrize("defect_kind", ("abandoned-carrier", "wedged-journal"))
def test_item_local_refusal_skips_bad_item_and_runs_clean_item(
    tmp_path: Path, host: str, defect_kind: str
) -> None:
    """Category B pre-dispatch refusal rejects only the bad item (0 turns, 0 worktree,
    preflight-item-refused) while an independent clean item proceeds to the launcher."""
    repo = _make_repo(tmp_path / f"catb-{host}-{defect_kind}")
    if defect_kind == "abandoned-carrier":
        _add_plan(
            repo,
            id6="sup999",
            status="superseded",
            setid="sup999",
            disposition="superseded",
        )
        p_bad = _add_plan(
            repo,
            id6="bad001",
            status="approved",
            setid="setbad",
            deferred_section="- Abandoned follow-up.\n  - Carrier: sup999",
        )
        expected_rule = "check.ipd-uncarried-obligation"
    else:
        p_bad = _add_plan(repo, id6="bad001", status="approved", setid="setbad")
        expected_rule = "preflight.finalize-journal-wedged"

    p_cln = _add_plan(repo, id6="cln002", status="approved", setid="setcln")
    _commit_all(repo, "add bad and clean execute plans")

    if defect_kind == "wedged-journal":
        jpath = ipd_lifecycle.finalize_journal_path(repo, "bad001")
        jpath.parent.mkdir(parents=True, exist_ok=True)
        jpath.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "id6": "bad001",
                    "phase": ipd_lifecycle.PHASE_UNKNOWN_OUTCOME,
                }
            )
            + "\n",
            encoding="utf-8",
        )

    queue = [
        {
            "position": 1,
            "id6": "bad001",
            "setid": "setbad",
            "configured_file": str(p_bad.relative_to(repo)),
            "artifact_type": "ipd",
            "dependencies": [],
            "kind": "child",
            "order": 1,
            "from_backlog": None,
            "initial_status": "approved",
            "action": "execute",
            "status": "queued",
            "attempts": [],
        },
        {
            "position": 2,
            "id6": "cln002",
            "setid": "setcln",
            "configured_file": str(p_cln.relative_to(repo)),
            "artifact_type": "ipd",
            "dependencies": [],
            "kind": "child",
            "order": 1,
            "from_backlog": None,
            "initial_status": "approved",
            "action": "execute",
            "status": "queued",
            "attempts": [],
        },
    ]
    run_dir = _create_prebuilt_run(
        repo,
        host=host,
        run_id=f"run-catb-{host}-{defect_kind}",
        queue=queue,
        isolate_worktree=True,
    )

    launched_ids: list[str] = []
    bad_worktree_existed_at_launch: list[bool] = []

    def recording_launcher(
        _state: Any,
        _rdir: Path,
        item: dict[str, Any],
        *_args: Any,
        **_kwargs: Any,
    ) -> tuple[int, str, Path, list[str]]:
        launched_ids.append(item["id6"])
        bad_worktree_existed_at_launch.append(
            (repo / ".aw" / "worktrees" / "bad001").exists()
        )
        # Stop cleanly right after proving the clean item reached the host launcher
        # (avoids zero-work retry and post-turn suite checks).
        raise runner_shared.DriverError("stub-launched-clean-item")

    mod = _host_module(host)
    buf = io.StringIO()
    with _patch_host_env(host, launcher=recording_launcher):
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            mod.run_queue(run_dir, retry_incomplete=False)

    assert launched_ids == ["cln002"]
    assert bad_worktree_existed_at_launch == [False]

    state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    by_id = {e["id6"]: e for e in state["queue"]}
    assert by_id["bad001"]["status"] == "fail-gate"
    assert by_id["bad001"]["attempts"] == []
    assert (by_id["bad001"].get("refusal") or {}).get(
        "code"
    ) == run_preflight.RUN_PREFLIGHT_ITEM_REFUSAL_CODE
    assert by_id["cln002"]["status"] == "failed-safely"
    assert by_id["cln002"].get("driver_error") == "stub-launched-clean-item"

    item_events = [
        ev
        for ev in _read_events(run_dir)
        if ev.get("event") == "preflight-item-refused"
    ]
    assert len(item_events) == 1
    assert item_events[0]["id6"] == "bad001"
    assert expected_rule in item_events[0]["rules"]


@pytest.mark.parametrize("host", ALL_HOSTS_CORE_OC)
def test_item_local_refusal_dirty_orchestrator_refused_before_dispatch(
    tmp_path: Path, host: str
) -> None:
    """Dirty orchestrator plan on resume is refused fail-gate with
    preflight.orchestrator-dirty-file before dispatch_orchestrator_item runs."""
    repo = _make_repo(tmp_path / f"orch-{host}")
    _add_plan(
        repo,
        id6="chd001",
        status="executed",
        setid="orchset",
        order=1,
        slug="child",
        disposition="executed",
    )
    p_orch = _add_plan(
        repo,
        id6="orc000",
        status="approved",
        setid="orchset",
        order=0,
        slug="orchestrator",
        plan_role="orchestrator",
        child_table_rows=[
            "| 01 | `chd001` | `20261015-orchset-01-chd001-child.ipd.md` | child work | `none` |"
        ],
    )
    _commit_all(repo, "add orchestrator and executed child")

    # Introduce an uncommitted edit on the orchestrator plan file before resume.
    p_orch.write_text(
        p_orch.read_text(encoding="utf-8") + "\n<!-- uncommitted dirty edit -->\n",
        encoding="utf-8",
    )

    queue = [
        {
            "position": 1,
            "id6": "orc000",
            "setid": "orchset",
            "configured_file": str(p_orch.relative_to(repo)),
            "artifact_type": "ipd",
            "dependencies": [],
            "kind": "orchestrator",
            "order": 0,
            "from_backlog": None,
            "initial_status": "approved",
            "action": "orchestrate",
            "status": "queued",
            "attempts": [],
        }
    ]
    run_dir = _create_prebuilt_run(
        repo,
        host=host,
        run_id=f"run-orch-{host}",
        queue=queue,
        isolate_worktree=True,
    )

    mod = _host_module(host)
    buf = io.StringIO()
    with (
        _patch_host_env(host, launcher=_fail_fast_launcher),
        mock.patch.object(
            runner_shared,
            "dispatch_orchestrator_item",
            side_effect=AssertionError("dispatch_orchestrator_item must not run"),
        ) as orch_dispatch_mock,
    ):
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = mod.run_queue(run_dir, retry_incomplete=False)

    assert rc != 0
    assert orch_dispatch_mock.call_count == 0

    state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    item = state["queue"][0]
    assert item["status"] == "fail-gate"
    assert (item.get("refusal") or {}).get(
        "code"
    ) == run_preflight.RUN_PREFLIGHT_ITEM_REFUSAL_CODE
    item_events = [
        ev
        for ev in _read_events(run_dir)
        if ev.get("event") == "preflight-item-refused"
    ]
    assert len(item_events) == 1
    assert item_events[0]["id6"] == "orc000"
    assert "preflight.orchestrator-dirty-file" in item_events[0]["rules"]


# =============================================================================
# E-04 / V-04: Category C positive pass-through across agy and oc
# =============================================================================


@pytest.mark.parametrize("host", AGY_OC_HOSTS)
def test_category_c_clean_open_feature_passes_and_reaches_launcher(
    tmp_path: Path, host: str
) -> None:
    """Clean open feature backlog item passes initialize_run and reaches launcher."""
    repo = _make_repo(tmp_path / f"catc-ftr-{host}", with_planned_release=True)
    _add_backlog(
        repo,
        id6="ftr301",
        status="open",
        work_kind="feature",
        blocks_release=None,
        setid="ftr301",
        slug="clean-feature",
    )
    _commit_all(repo, "add clean open feature")

    mod = _host_module(host)
    args = _parse_start_args(
        host,
        repo,
        ["ftr301"],
        extra_flags=[
            "--type",
            "backlog",
            "--no-isolate-worktree",
            "--retry-budget",
            "0",
        ],
    )
    launched: list[str] = []

    def stub_launcher(
        _state: Any,
        rdir: Path,
        item: dict[str, Any],
        *_args: Any,
        **_kwargs: Any,
    ) -> tuple[int, str, Path, list[str]]:
        launched.append(item["id6"])
        log_path = rdir / "turn.log"
        log_path.write_text("reached launcher\n", encoding="utf-8")
        return 1, "sess-1", log_path, ["stub"]

    buf = io.StringIO()
    with _patch_host_env(host, launcher=stub_launcher):
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            run_dir = mod.initialize_run(args)
            mod.run_queue(run_dir, retry_incomplete=False)

    assert run_dir.is_dir()
    assert launched == ["ftr301"]


@pytest.mark.parametrize("host", AGY_OC_CORE_AGY)
def test_category_c_clean_gated_bug_passes_initialize_run(
    tmp_path: Path, host: str
) -> None:
    """Clean open gated Work-Kind: bug item (- Blocks-Release: next + planned release)
    passes initialize_run cleanly."""
    repo = _make_repo(tmp_path / f"catc-bug-{host}", with_planned_release=True)
    _add_backlog(
        repo,
        id6="bug301",
        status="open",
        work_kind="bug",
        blocks_release="next",
        setid="bug301",
        slug="gated-bug",
    )
    _commit_all(repo, "add gated bug")

    mod = _host_module(host)
    args = _parse_start_args(
        host,
        repo,
        ["bug301"],
        extra_flags=["--type", "backlog", "--prepare-only"],
    )
    with _patch_host_env(host, launcher=_fail_fast_launcher):
        run_dir = mod.initialize_run(args)

    assert run_dir.is_dir()
    state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    assert state["queue"][0]["id6"] == "bug301"
    assert state["queue"][0]["status"] == "queued"


@pytest.mark.parametrize("host", AGY_OC_HOSTS)
def test_category_c_to_review_ipd_with_uncarried_deferred_passes(
    tmp_path: Path, host: str
) -> None:
    """Clean to-review IPD with an uncarried deferred row passes initialize_run for review."""
    repo = _make_repo(tmp_path / f"catc-rev-{host}", with_planned_release=True)
    _add_plan(
        repo,
        id6="rev301",
        status="to-review",
        setid="revset",
        deferred_section="- Deferred work that review will assign a carrier for.",
    )
    _commit_all(repo, "add to-review plan with uncarried deferred row")

    mod = _host_module(host)
    args = _parse_start_args(
        host,
        repo,
        ["rev301"],
        extra_flags=["--prepare-only"],
    )
    with _patch_host_env(host, launcher=_fail_fast_launcher):
        run_dir = mod.initialize_run(args)

    assert run_dir.is_dir()
    state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    assert state["queue"][0]["id6"] == "rev301"
    assert state["queue"][0]["action"] == "review"


# =============================================================================
# E-01 / V-01: execute_item_core worktree-relative release_gate_warnings filter
# =============================================================================


@pytest.mark.parametrize("host", AGY_OC_HOSTS)
def test_warning_worktree_relative_execute_item_core_isolates_sibling_warnings(
    tmp_path: Path, host: str
) -> None:
    """In an isolated lane `.aw/worktrees/<ftr_id6>/`, execute_item_core does not print
    spurious `[BACKLOG-CROSS-TREE] Warning:` lines belonging to a sibling item."""
    repo = _make_repo(tmp_path / f"wt-warn-{host}", with_planned_release=True)
    # Sibling open gated backlog item that already has a pending gated From-Backlog plan
    # triggers `check.orphaned-live-blocker` in `check_engine.release_gate_warnings`.
    _add_backlog(
        repo,
        id6="sib701",
        status="open",
        work_kind="feature",
        blocks_release="next",
        setid="sib701",
        slug="sibling-orphaned",
    )
    _add_plan(
        repo,
        id6="psb701",
        status="to-review",
        setid="sib701",
        order=1,
        slug="sib-plan",
        from_backlog="sib701",
        blocks_release="next",
    )
    # Clean ungated target feature item to graduate in an isolated lane `.aw/worktrees/ftr701/`.
    _add_backlog(
        repo,
        id6="ftr701",
        status="open",
        work_kind="feature",
        blocks_release=None,
        setid="ftr701",
        slug="clean-feature",
    )
    _commit_all(repo, "add orphaned sibling and clean target feature")

    mod = _host_module(host)
    args = _parse_start_args(
        host,
        repo,
        ["ftr701"],
        extra_flags=["--type", "backlog", "--retry-budget", "0"],
    )

    observed_work_dirs: list[Path] = []

    def fake_backlog_turn(
        _state: Any,
        rdir: Path,
        _item: dict[str, Any],
        _prompt_path: Any,
        _attempt_no: int,
        **kwargs: Any,
    ) -> tuple[int, str, Path, list[str]]:
        work_dir = Path(kwargs["work_dir"])
        observed_work_dirs.append(work_dir)
        _add_plan(
            work_dir,
            id6="pft701",
            status="to-review",
            setid="ftr701",
            order=1,
            slug="feature-plan",
            from_backlog="ftr701",
            blocks_release=None,
        )
        log_path = rdir / "backlog-turn.log"
        log_path.write_text("authored pft701\n", encoding="utf-8")
        return 0, "sess-wt", log_path, ["stub"]

    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with _patch_host_env(host, launcher=fake_backlog_turn):
        with (
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(err_buf),
        ):
            run_dir = mod.initialize_run(args)
            rc = mod.run_queue(run_dir, retry_incomplete=False)

    assert rc == 0
    assert observed_work_dirs and "ftr701" in str(observed_work_dirs[0])
    stderr_text = err_buf.getvalue()
    assert "[BACKLOG-CROSS-TREE] Warning:" not in stderr_text
    assert "sib701" not in stderr_text

    state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    assert state["queue"][0]["status"] == "executed"


@pytest.mark.parametrize("host", AGY_OC_HOSTS)
def test_warning_worktree_relative_execute_item_core_keeps_own_warning(
    tmp_path: Path, host: str
) -> None:
    """When the target item itself triggers a release_gate_warnings drift inside its
    isolated lane `.aw/worktrees/<id6>/`, execute_item_core still emits its own
    `[BACKLOG-CROSS-TREE] Warning:` while excluding sibling warnings."""
    repo = _make_repo(tmp_path / f"wt-own-{host}", with_planned_release=True)
    # Sibling orphaned blocker (must NOT be emitted for target item).
    _add_backlog(
        repo,
        id6="sib702",
        status="open",
        work_kind="feature",
        blocks_release="next",
        setid="sib702",
        slug="sibling-orphaned",
    )
    _add_plan(
        repo,
        id6="psb702",
        status="to-review",
        setid="sib702",
        order=1,
        slug="sib-plan",
        from_backlog="sib702",
        blocks_release="next",
    )
    # Target gated feature (still open when advisory warnings run after producing a gated plan).
    _add_backlog(
        repo,
        id6="ftr702",
        status="open",
        work_kind="feature",
        blocks_release="next",
        setid="ftr702",
        slug="gated-feature",
    )
    _commit_all(repo, "add orphaned sibling and gated target feature")

    mod = _host_module(host)
    args = _parse_start_args(
        host,
        repo,
        ["ftr702"],
        extra_flags=["--type", "backlog", "--retry-budget", "0"],
    )

    def fake_backlog_turn(
        _state: Any,
        rdir: Path,
        _item: dict[str, Any],
        _prompt_path: Any,
        _attempt_no: int,
        **kwargs: Any,
    ) -> tuple[int, str, Path, list[str]]:
        work_dir = Path(kwargs["work_dir"])
        _add_plan(
            work_dir,
            id6="pft702",
            status="to-review",
            setid="ftr702",
            order=1,
            slug="gated-feature-plan",
            from_backlog="ftr702",
            blocks_release="next",
        )
        log_path = rdir / "backlog-turn.log"
        log_path.write_text("authored pft702\n", encoding="utf-8")
        return 0, "sess-wt-own", log_path, ["stub"]

    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with _patch_host_env(host, launcher=fake_backlog_turn):
        with (
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(err_buf),
        ):
            run_dir = mod.initialize_run(args)
            rc = mod.run_queue(run_dir, retry_incomplete=False)

    assert rc == 0
    stderr_text = err_buf.getvalue()
    assert "[BACKLOG-CROSS-TREE] Warning: check.orphaned-live-blocker:" in stderr_text
    assert "sib702" not in stderr_text

    state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    assert state["queue"][0]["status"] == "executed"
