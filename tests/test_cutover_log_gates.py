"""Behavioral tests for the dormant post-cutover gates on log-format records (IPD `28wum-fon85`).

Spec `45xew-rij49` 4.3 ("Gate rules change as follows"), 5.2 step 4a, AC-16 case 2 and OQ-30. Each
log-format fixture is a real `git init` repository under `tmp_path` whose plan has a
`.aw/records/meta/<id6>.jsonl` log and whose `project.json` carries `metadata_schema: 2`; each
legacy-format fixture has no log, which is the state of every repository before the cutover. The
tests drive the real `check_engine` rules and the real hooks and assert on their findings.

Node names carry `check_engine`, `executed` or `terminal` so the plan's `-k` selections pick them.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

import pytest

from agent_workflows import artifact_meta as meta, check_engine, runner_shared
from agent_workflows.hooks import executed_transition_gate, meta_log_append_gate
from tests import support
from tests.record_builder import RecordBuilder


_AT = "2026-11-09T12:00:00Z"
_PENDING = "plans/pending/20261109-demo-01-{id6}-sample.ipd.md"
_EXECUTED = "plans/executed/20261109-demo-01-{id6}-sample.ipd.md"
_ORCH_PENDING = "plans/pending/20261109-demo-00-{id6}-sample.ipd.md"
_ORCH_EXECUTED = "plans/executed/20261109-demo-00-{id6}-sample.ipd.md"
_ARCHIVED = "plans/executed/2026/w45/20261109-demo-01-{id6}-sample.ipd.md"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, f"git {' '.join(args)} failed: {proc.stderr}"
    return proc


def _init_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, schema: Optional[int] = 2
) -> Path:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    repo = tmp_path / "repo"
    (repo / ".aw" / "records" / "meta").mkdir(parents=True)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (repo / ".aw" / "records" / "plans" / "executed").mkdir(parents=True)
    support.clone_template_git_repo(repo, with_commit=False)
    if schema is not None:
        cfg = repo / ".aw" / "config"
        cfg.mkdir(parents=True)
        (cfg / "project.json").write_text(
            json.dumps({"metadata_schema": schema}) + "\n", encoding="utf-8"
        )
    (repo / "README.md").write_text("fixture\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


class _Log:
    """Builds a plan's event log one append at a time with consecutive seq and shared envelopes."""

    def __init__(self, id6: str) -> None:
        self.id6 = id6
        self.events: List[Dict[str, Any]] = []

    @property
    def seq(self) -> int:
        return self.events[-1]["seq"] if self.events else 0

    def append(self, *payloads: Dict[str, Any]) -> "_Log":
        first = self.seq + 1
        for i, payload in enumerate(payloads):
            ev = {
                "v": 1,
                "seq": first + i,
                "append": first,
                "at": _AT,
                "actor": {"tool": "aw test"},
            }
            ev.update(payload)
            self.events.append(ev)
        return self

    def text(self) -> str:
        return "".join(meta.encode_event(e) for e in self.events)


def _approved_log(id6: str) -> _Log:
    log = _Log(id6)
    log.append(
        {
            "op": "create",
            "path": _PENDING.format(id6=id6),
            "fields": {
                "id": id6,
                "type": "ipd",
                "status": "draft",
                "plan_role": "child",
                "set": "demo",
                "order": 1,
            },
        }
    )
    for frm, to in (
        ("draft", "to-review"),
        ("to-review", "reviewed"),
        ("reviewed", "approved"),
    ):
        log.append({"op": "transition", "from": frm, "to": to})
    return log


def _approved_orchestrator_log(id6: str, *, omit_plan_role: bool = False) -> _Log:
    fields: Dict[str, Any] = {
        "id": id6,
        "type": "ipd",
        "status": "draft",
        "set": "demo",
        "order": 0,
    }
    if not omit_plan_role:
        fields["plan_role"] = "orchestrator"
    log = _Log(id6)
    log.append(
        {
            "op": "create",
            "path": _ORCH_PENDING.format(id6=id6),
            "fields": fields,
        }
    )
    for frm, to in (
        ("draft", "to-review"),
        ("to-review", "reviewed"),
        ("reviewed", "approved"),
    ):
        log.append({"op": "transition", "from": frm, "to": to})
    return log


def _finalize_payloads(
    id6: str, *, exec_template: str = _EXECUTED
) -> List[Dict[str, Any]]:
    return [
        {
            "op": "transition",
            "from": "approved",
            "to": "executed",
            "path": exec_template.format(id6=id6),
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
    ]


def _rollup_payloads(
    id6: str, *, exec_template: str = _ORCH_EXECUTED
) -> List[Dict[str, Any]]:
    return [
        {
            "op": "transition",
            "from": "approved",
            "to": "executed",
            "path": exec_template.format(id6=id6),
        }
    ]


def _plan_text(id6: str, status: str) -> str:
    return meta.render_in_file_mirror(id6, "ipd", status) + "# IPD: sample\n\nbody\n"


def _write(repo: Path, rel: str, text: str) -> str:
    path = repo / ".aw" / "records" / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return f".aw/records/{rel}"


def _write_log(repo: Path, log: _Log) -> str:
    return _write(repo, f"meta/{log.id6}.jsonl", log.text())


def _commit(repo: Path, *paths: str, msg: str = "seed") -> None:
    _git(repo, "add", "--", *paths)
    _git(repo, "commit", "-q", "-m", msg)


def _seed(repo: Path, log: _Log, rel_md: str, status: str) -> str:
    md = _write(repo, rel_md, _plan_text(log.id6, status))
    _commit(repo, _write_log(repo, log), md)
    return md


def _seed_executed(repo: Path, id6: str) -> _Log:
    log = _approved_log(id6).append(*_finalize_payloads(id6))
    _seed(repo, log, _EXECUTED.format(id6=id6), "executed")
    return log


def _move_to_executed(
    repo: Path,
    id6: str,
    *,
    pending_template: str = _PENDING,
    exec_template: str = _EXECUTED,
) -> str:
    _git(
        repo,
        "mv",
        f".aw/records/{pending_template.format(id6=id6)}",
        f".aw/records/{exec_template.format(id6=id6)}",
    )
    return _write(repo, exec_template.format(id6=id6), _plan_text(id6, "executed"))


def _rules(drift: List[Any]) -> List[str]:
    return [d.rule for d in drift]


# --------------------------------------------------------------------------------------
# E-02 / V-02: the two check_engine rules
# --------------------------------------------------------------------------------------


def test_check_engine_append_violation_is_reported(tmp_path, monkeypatch):
    """A staged log that rewrites a HEAD event is reported under `check.meta-log-append`."""
    repo = _init_repo(tmp_path, monkeypatch)
    log = _approved_log("ab12cg")
    _seed(repo, log, _PENDING.format(id6="ab12cg"), "approved")
    log.events[0]["fields"]["order"] = 9
    rel_log = _write_log(repo, log)
    _git(repo, "add", "--", rel_log)

    drift = check_engine.check_staged_meta_log_append(repo)
    assert _rules(drift) == ["check.meta-log-append"]
    assert drift[0].location == rel_log
    assert "rewrote" in drift[0].detail.lower()
    assert drift[0].severity == "error"
    assert "check.meta-log-append" in _rules(check_engine.check_commit_invariants(repo))


def test_check_engine_terminal_append_violation_is_reported(tmp_path, monkeypatch):
    """The OQ-30 terminal rules reach `aw check` through the same predicate as the hook."""
    repo = _init_repo(tmp_path, monkeypatch)
    log = _seed_executed(repo, "ab12ch")
    log.append({"op": "set", "fields": {"blocks_release": "next"}})
    _git(repo, "add", "--", _write_log(repo, log))

    drift = check_engine.check_staged_meta_log_append(repo)
    assert _rules(drift) == ["check.meta-log-append"]
    assert "blocks_release" in drift[0].detail
    rc, msgs = meta_log_append_gate.check(repo)
    assert rc == 1 and [m.split(": ", 1)[1] for m in msgs] == [drift[0].detail]


@pytest.mark.core
def test_check_engine_rules_are_registered_errors():
    """Both rule ids are registered, so their severity is a decision and not the default."""
    for rule in ("check.meta-mirror-drift", "check.meta-log-append"):
        assert check_engine.RULE_REGISTRY[rule].severity == "error"
        assert check_engine.RULE_REGISTRY[rule].invariant == "I-03"


# --------------------------------------------------------------------------------------
# E-03 / V-03: executed_transition_gate log-format branch
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("id6", "omit_plan_role"),
    [
        pytest.param("cd12ae", False, id="explicit-orchestrator"),
        pytest.param("cd12af", True, id="absent-role-order-0"),
    ],
)
def test_executed_rollup_retirement_append_on_log_format_is_accepted(
    tmp_path, monkeypatch, id6: str, omit_plan_role: bool
):
    """An orchestrator rollup-retirement append (transition with `path`, no op: finalize) is accepted."""
    repo = _init_repo(tmp_path, monkeypatch)
    log = _approved_orchestrator_log(id6, omit_plan_role=omit_plan_role)
    _seed(repo, log, _ORCH_PENDING.format(id6=id6), "approved")
    log.append(*_rollup_payloads(id6))
    md = _move_to_executed(
        repo, id6, pending_template=_ORCH_PENDING, exec_template=_ORCH_EXECUTED
    )
    _git(repo, "add", "--", md, _write_log(repo, log))

    assert executed_transition_gate.check(repo) == (0, [])


@pytest.mark.parametrize(
    ("id6", "is_orchestrator"),
    [
        pytest.param("cd12ba", False, id="child"),
        pytest.param("cd12bb", True, id="orchestrator"),
    ],
)
def test_executed_finalize_append_on_log_format_is_accepted(
    tmp_path, monkeypatch, id6: str, is_orchestrator: bool
):
    """A staged transition -> executed paired with op: finalize is accepted for both child and orchestrator plans."""
    repo = _init_repo(tmp_path, monkeypatch)
    if is_orchestrator:
        log = _approved_orchestrator_log(id6)
        p_tpl, e_tpl = _ORCH_PENDING, _ORCH_EXECUTED
    else:
        log = _approved_log(id6)
        p_tpl, e_tpl = _PENDING, _EXECUTED
    _seed(repo, log, p_tpl.format(id6=id6), "approved")
    log.append(*_finalize_payloads(id6, exec_template=e_tpl))
    md = _move_to_executed(repo, id6, pending_template=p_tpl, exec_template=e_tpl)
    _git(repo, "add", "--", md, _write_log(repo, log))

    assert executed_transition_gate.check(repo) == (0, [])


def test_executed_child_transition_with_path_without_finalize_is_refused(
    tmp_path, monkeypatch
):
    """A non-orchestrator transition -> executed carrying path without op: finalize is refused (34yef-mak44 R-09)."""
    repo = _init_repo(tmp_path, monkeypatch)
    log = _approved_log("cd12ca")
    _seed(repo, log, _PENDING.format(id6="cd12ca"), "approved")
    log.append(*_rollup_payloads("cd12ca", exec_template=_EXECUTED))
    md = _move_to_executed(repo, "cd12ca")
    _git(repo, "add", "--", md, _write_log(repo, log))

    rc, msgs = executed_transition_gate.check(repo)
    assert rc == 1 and len(msgs) == 1
    assert "non-orchestrator" in msgs[0]
    assert "op: finalize" in msgs[0]


@pytest.mark.parametrize(
    ("id6", "path_value"),
    [
        pytest.param("cd12da", None, id="missing-path"),
        pytest.param("cd12db", "   ", id="whitespace-path"),
    ],
)
def test_executed_orchestrator_transition_without_finalize_or_path_is_refused(
    tmp_path, monkeypatch, id6: str, path_value: Optional[str]
):
    """An orchestrator transition -> executed with neither op: finalize nor a non-empty trimmed path is refused."""
    repo = _init_repo(tmp_path, monkeypatch)
    log = _approved_orchestrator_log(id6)
    _seed(repo, log, _ORCH_PENDING.format(id6=id6), "approved")
    trans: Dict[str, Any] = {"op": "transition", "from": "approved", "to": "executed"}
    if path_value is not None:
        trans["path"] = path_value
    log.append(trans)
    md = _move_to_executed(
        repo, id6, pending_template=_ORCH_PENDING, exec_template=_ORCH_EXECUTED
    )
    _git(repo, "add", "--", md, _write_log(repo, log))

    rc, msgs = executed_transition_gate.check(repo)
    assert rc == 1 and len(msgs) == 1
    assert "op: finalize" in msgs[0]


@pytest.mark.parametrize(
    ("id6", "is_orchestrator"),
    [
        pytest.param("cd12ea", False, id="child-scope-set"),
        pytest.param("cd12eb", True, id="orchestrator-path-plus-scope-set"),
    ],
)
def test_executed_staged_scope_set_without_finalize_is_refused(
    tmp_path, monkeypatch, id6: str, is_orchestrator: bool
):
    """Staged op: set of scope fields without op: finalize is refused for both child and orchestrator carrying path."""
    repo = _init_repo(tmp_path, monkeypatch)
    if is_orchestrator:
        log = _approved_orchestrator_log(id6)
        p_tpl, e_tpl = _ORCH_PENDING, _ORCH_EXECUTED
    else:
        log = _approved_log(id6)
        p_tpl, e_tpl = _PENDING, _EXECUTED
    _seed(repo, log, p_tpl.format(id6=id6), "approved")
    log.append(
        {
            "op": "transition",
            "from": "approved",
            "to": "executed",
            "path": e_tpl.format(id6=id6),
        },
        {
            "op": "set",
            "fields": {
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
            },
        },
    )
    md = _move_to_executed(repo, id6, pending_template=p_tpl, exec_template=e_tpl)
    _git(repo, "add", "--", md, _write_log(repo, log))

    rc, msgs = executed_transition_gate.check(repo)
    assert rc == 1 and len(msgs) == 1
    assert "op: finalize" in msgs[0]


def test_executed_multi_append_second_invalid_transition_is_refused(
    tmp_path, monkeypatch
):
    """Every staged append group transitioning to executed is validated; a valid first group cannot mask an invalid second group."""
    repo = _init_repo(tmp_path, monkeypatch)
    id6 = "cd12fa"
    log = _approved_log(id6)
    _seed(repo, log, _PENDING.format(id6=id6), "approved")
    log.append(*_finalize_payloads(id6))
    log.append(
        {
            "op": "transition",
            "from": "executed",
            "to": "approved",
            "overrides": ["allow-terminal-reopen"],
        }
    )
    log.append(*_rollup_payloads(id6, exec_template=_EXECUTED))
    md = _move_to_executed(repo, id6)
    _git(repo, "add", "--", md, _write_log(repo, log))

    rc, msgs = executed_transition_gate.check(repo)
    assert rc == 1 and len(msgs) == 1
    assert "non-orchestrator" in msgs[0]


def test_executed_corrupt_staged_log_only_ipd_fails_closed(tmp_path, monkeypatch):
    """A corrupt staged meta/<id6>.jsonl for a HEAD ipd log with no .md change staged fails closed."""
    repo = _init_repo(tmp_path, monkeypatch)
    id6 = "cd12ga"
    log = _approved_log(id6)
    _seed(repo, log, _PENDING.format(id6=id6), "approved")

    rel_log = _write(repo, f"meta/{id6}.jsonl", log.text() + "{not valid json\n")
    _git(repo, "add", "--", rel_log)

    rc, msgs = executed_transition_gate.check(repo)
    assert rc == 1 and len(msgs) == 1
    assert msgs[0].startswith(f"{rel_log} ({id6}): raw plan->executed transition")
    assert "does not replay" in msgs[0]


# --------------------------------------------------------------------------------------
# E-04 / V-04: OQ-30 terminal-log rules of meta_log_append_gate
# --------------------------------------------------------------------------------------


def _terminal_case(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, id6: str, *payloads: Dict[str, Any]
):
    repo = _init_repo(tmp_path, monkeypatch)
    log = _seed_executed(repo, id6)
    log.append(*payloads)
    _git(repo, "add", "--", _write_log(repo, log))
    return meta_log_append_gate.check(repo)


def test_terminal_accepts_note(tmp_path, monkeypatch):
    assert _terminal_case(
        tmp_path, monkeypatch, "ef12aa", {"op": "note", "message": "post-run note"}
    ) == (0, [])


def test_terminal_accepts_rename_with_set_and_order(tmp_path, monkeypatch):
    assert _terminal_case(
        tmp_path,
        monkeypatch,
        "ef12ad",
        {
            "op": "rename",
            "verb": "group",
            "path": "plans/executed/20261109-other-03-ef12ad-sample.ipd.md",
        },
        {"op": "set", "fields": {"set": "other", "order": 3}},
    ) == (0, [])


def test_terminal_refuses_coverage_event(tmp_path, monkeypatch):
    rc, msgs = _terminal_case(
        tmp_path,
        monkeypatch,
        "ef12aj",
        {"op": "coverage", "coverage": "covered", "coverage_fingerprint": "abc"},
    )
    assert rc == 1 and "`coverage` event" in msgs[0]


def test_terminal_refuses_review_carrying_readiness(tmp_path, monkeypatch):
    rc, msgs = _terminal_case(
        tmp_path,
        monkeypatch,
        "ef12ak",
        {
            "op": "review",
            "round": 2,
            "review_kind": "gate",
            "verdict": meta.GATE_VERDICTS[0],
            "readiness": "go",
        },
    )
    assert rc == 1 and "readiness" in msgs[0]


def test_terminal_reopen_with_override_is_accepted(tmp_path, monkeypatch):
    """The recorded `allow-terminal-reopen` escape hatch is not frozen by these rules."""
    assert _terminal_case(
        tmp_path,
        monkeypatch,
        "ef12am",
        {
            "op": "transition",
            "from": "executed",
            "to": "to-review",
            "overrides": ["allow-terminal-reopen"],
        },
    ) == (0, [])


# --------------------------------------------------------------------------------------
# IPD 96wev-not32 / E-06: log-judging callers use _read_log_state_at despite mirror faults
# --------------------------------------------------------------------------------------


def test_check_engine_staged_log_with_invalid_or_drifted_mirror_reports_drift(
    tmp_path, monkeypatch
):
    """Staging a valid log alongside a broken/status-disagreeing mirror still reports check.meta-mirror-drift."""
    repo = _init_repo(tmp_path, monkeypatch)
    log = _approved_log("gh12aa")
    rel_md = _PENDING.format(id6="gh12aa")
    md = _write(repo, rel_md, "---\nid: gh12aa\n---\n# IPD: missing status\n")
    _commit(repo, _write_log(repo, log), md)

    # Stage a valid log append without fixing the broken 1-key mirror (where read_at fails closed).
    log.append({"op": "note", "message": "log-only progress"})
    _git(repo, "add", "--", _write_log(repo, log))

    ctx = check_engine._git_read_at_context(repo)
    assert meta.read_at("gh12aa", ":0:", project_context=ctx).kind == "corrupt"

    drift = check_engine.check_staged_meta_mirror_drift(repo)
    assert _rules(drift) == ["check.meta-mirror-drift"]
    assert drift[0].location == md
    assert "'approved'" in drift[0].detail

    # Also verify staging a valid log with a status-drifted 2-key mirror reports drift.
    _write(repo, rel_md, _plan_text("gh12aa", "reviewed"))
    _git(repo, "add", "--", md)
    drift_2 = check_engine.check_staged_meta_mirror_drift(repo)
    assert _rules(drift_2) == ["check.meta-mirror-drift"]
    assert "'reviewed'" in drift_2[0].detail and "'approved'" in drift_2[0].detail


def test_executed_log_transition_with_drifted_or_invalid_mirror_is_refused(
    tmp_path, monkeypatch
):
    """A log appending a transition to executed with a status-drifted or invalid mirror is refused."""
    repo = _init_repo(tmp_path, monkeypatch)
    log = _approved_log("gh12ab")
    rel_md = _PENDING.format(id6="gh12ab")
    # Seed a broken 1-key mirror (disagreeing status and invalid v2 mirror).
    md = _write(repo, rel_md, "---\nid: gh12ab\n---\n# IPD: broken mirror\n")
    _commit(repo, _write_log(repo, log), md)

    # Stage ONLY a log transition to executed (even carrying finalize scope fields).
    log.append(*_finalize_payloads("gh12ab"))
    rel_log = _write_log(repo, log)
    _git(repo, "add", "--", rel_log)

    rc, msgs = executed_transition_gate.check(repo)
    assert rc == 1 and len(msgs) == 1
    assert msgs[0].startswith(f"{rel_log} (gh12ab): raw plan->executed transition")

    # Contrast with a valid 2-key mirror whose status drifted (stays 'reviewed') and a bare
    # log transition to executed: executed_transition_gate must also refuse.
    repo2 = _init_repo(tmp_path / "drifted", monkeypatch)
    log2 = _approved_log("gh12ac")
    _seed(repo2, log2, _PENDING.format(id6="gh12ac"), "reviewed")
    log2.append({"op": "transition", "from": "approved", "to": "executed"})
    rel_log2 = _write_log(repo2, log2)
    rel_readme = ".aw/records/plans/README.md"
    (repo2 / rel_readme).write_text("# Plans\n", encoding="utf-8")
    _git(repo2, "add", "--", rel_log2, rel_readme)

    rc2, msgs2 = executed_transition_gate.check(repo2)
    assert rc2 == 1 and len(msgs2) == 1
    assert msgs2[0].startswith(f"{rel_log2} (gh12ac): raw plan->executed transition")


def test_check_review_lane_artifacts_loads_log_state_for_plans(
    tmp_path: Path,
) -> None:
    """check_review_lane_artifacts passes author lint on log-format pending plans in a worktree and on a branch."""
    repo = support.clone_template_git_repo(tmp_path / "lane_repo", with_commit=False)
    for rel in (
        ".aw/records/backlog/open",
        ".aw/records/backlog/graduated",
        ".aw/records/plans/pending",
    ):
        (repo / rel).mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("seed\n", encoding="utf-8")
    rb = RecordBuilder(repo)
    plan_path = rb.plan(
        id6="pl2222",
        title="Log-format review lane plan",
        set="lane22",
        order=1,
        status="to-review",
        priority="high",
        work_kind="feature",
        scope_paths="README.md",
        item_dependencies="none",
        body=(
            "## Goal\nValidate log-format plan.\n\n"
            "## Detailed Implementation Checklist (TODO)\n"
            "### Task group 1: work\n"
            "- [ ] E-01 Do work\n"
            "  - Depends on: none\n"
            "  - Expected outcome: done\n"
            "  - Execution state: pending\n\n"
            "## Project conventions discovered (Step 0)\nNone.\n\n"
            "## Findings\nNone.\n\n"
            "## Proposed changes (ordered, validatable)\nNone.\n\n"
            "## Deferred / out of scope (with reason)\nNone.\n\n"
            "## Scope check\n- Over-scope: none.\n- Under-scope: none.\n\n"
            "## Required tests / validation\nNone.\n\n"
            "## Spec / documentation sync\nN/A.\n\n"
            "## Open questions\nNone.\n\n"
            "## Validation and cross-check (verify before reporting done)\n"
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: diff\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n\n"
            "## Approval and execution gate\nReady.\n"
        ),
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add log plan")
    rel_plan = plan_path.relative_to(repo).as_posix()

    ok_wt, reason_wt = runner_shared.check_review_lane_artifacts(
        repo, SimpleNamespace(path=repo, branch="HEAD"), [rel_plan]
    )
    assert ok_wt, f"Expected worktree plan check to pass, got: {reason_wt}"

    ok_br, reason_br = runner_shared.check_review_lane_artifacts(
        repo, SimpleNamespace(path=None, branch="HEAD"), [rel_plan]
    )
    assert ok_br, f"Expected branch plan check to pass, got: {reason_br}"
