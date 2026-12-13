"""Behavioral tests for the quick-pipeline admission foundation (plan `90bof-xow27`, spec `96kuv-bif43`).

Covers the `Pipeline` metadata field, the `quickpipe.excluded_paths` config reader, the pure admission
evaluator in `agent_workflows/quick_pipeline.py` (all eight mechanical rules of spec Section 3.2), and
the advisory-only `IPD-M114` lint fallback. Test names carry the `-k` selectors the plan's
validation items use: `pipeline_metadata`, `excluded_paths`, `admission`, and `lint_fallback`.
"""

from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import pytest

from agent_workflows import config as cfg
from agent_workflows import ipd_lint as L
from agent_workflows import ipd_schema as S
from agent_workflows import open_questions as oq
from agent_workflows import project_schema
from agent_workflows import question_schema as qschema
from agent_workflows import quick_pipeline as qp
from tests.record_builder import RecordBuilder
from tests.support import REPO_ROOT

pytestmark = pytest.mark.core

SEEDED_EXCLUDED = (
    "agent_workflows/leak_sanitizer.py",
    "agent_workflows/local_leaks.py",
    "agent_workflows/git_commit_helper.py",
    "agent_workflows/commit_lock.py",
    "agent_workflows/lane_containment.py",
    "agent_workflows/egress_policy.py",
    "agent_workflows/host_sandbox_profile.py",
)


# --------------------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------------------


def _repo(tmp_path: Path, project: Optional[Dict[str, Any]] = None) -> Path:
    root = (tmp_path / "repo").resolve()
    (root / ".aw" / "config").mkdir(parents=True)
    data: Dict[str, Any] = {"schema_version": 2}
    if project:
        data.update(project)
    (root / ".aw" / "config" / "project.json").write_text(
        json.dumps(data), encoding="utf-8"
    )
    for sub in ("pending", "executed", "superseded", "not-executed", "reusable"):
        (root / ".aw" / "records" / "plans" / sub).mkdir(parents=True)
    (root / ".aw" / "records" / "meta").mkdir(parents=True)
    return root


def _body(
    *,
    e_items: int = 1,
    task_groups: int = 1,
    open_questions: str = "No open questions.",
) -> str:
    """A conforming child-plan body with ``e_items`` E/V pairs split over ``task_groups`` groups."""
    exec_lines: List[str] = []
    for g in range(1, task_groups + 1):
        exec_lines.append(f"### Task group {g}: work\n")
        ids = [i for i in range(1, e_items + 1) if (i - 1) % task_groups == g - 1]
        for i in ids:
            exec_lines.append(
                f"- [ ] E-{i:02d} Do step {i}.\n"
                "  - Depends on: none\n"
                f"  - Expected outcome: step {i} is done.\n"
                "  - Execution state: pending\n"
            )
    valid_lines = [
        f"- [ ] V-{i:02d} validates E-{i:02d}\n"
        f"  - Required evidence: paste the output showing step {i}.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n"
        for i in range(1, e_items + 1)
    ]
    return (
        "## Goal\n\nExercise quick-pipeline admission.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "Execution-state rule: mark after performing.\n\n"
        + "\n".join(exec_lines)
        + "\n## Project conventions discovered (Step 0)\n\n- x\n\n"
        "## Findings\n\n- x\n\n"
        "## Proposed changes (ordered, validatable)\n\n- x\n\n"
        "## Deferred / out of scope (with reason)\n\n- x\n\n"
        "## Scope check\n\n- x\n\n"
        "## Required tests / validation\n\n- x\n\n"
        "## Spec / documentation sync\n\n- x\n\n"
        f"## Open questions\n\n{open_questions}\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "Validation-state rule: inspect evidence separately.\n\n"
        + "\n".join(valid_lines)
        + "\n## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n\n"
        "Gate prose.\n"
    )


_BLOCKING_MD_OQ = (
    "### OQ-01: choose a retention window\n\n"
    "- Blocking: yes\n"
    "- Status: open\n"
    "- Owner: plan author\n"
    "- Resolution or deferral rationale:\n"
)


def _plan(
    root: Path,
    *,
    id6: str,
    pipeline: Optional[str] = "quick",
    scope_paths: str = "agent_workflows/demo.py",
    attended: Optional[str] = None,
    e_items: int = 1,
    task_groups: int = 1,
    open_questions: str = "No open questions.",
) -> Path:
    extra: Dict[str, Any] = {"highest_e_allocated": f"{e_items:02d}"}
    if pipeline is not None:
        extra["pipeline"] = pipeline
    if attended is not None:
        extra["attended"] = attended
    path = RecordBuilder(root).plan(
        id6=id6,
        title=f"plan {id6} (Set qp, Order 1)",
        slug=f"plan-{id6}",
        when="2026-12-01",
        plan_role="child",
        status="to-review",
        work_kind="chore",
        priority="medium",
        set="qp",
        order=1,
        author="tester",
        scope_paths=scope_paths,
        item_dependencies="none",
        body=_body(
            e_items=e_items, task_groups=task_groups, open_questions=open_questions
        ),
        **extra,
    )
    assert isinstance(path, Path)
    return path


def _codes(diags: Sequence[Any], code: str) -> List[Any]:
    return [d for d in diags if d.code == code]


# --------------------------------------------------------------------------------------
# E-01: Pipeline metadata
# --------------------------------------------------------------------------------------


def test_pipeline_metadata_is_a_recognized_field() -> None:
    assert S.META_PIPELINE == "Pipeline"
    assert S.META_PIPELINE in S.META_RECOGNIZED
    assert S.PIPELINE_VALUES == frozenset({"standard", "quick"})


@pytest.mark.parametrize("value", [None, "standard", "quick"])
def test_pipeline_metadata_accepts_absent_and_legal_values(
    value: Optional[str],
) -> None:
    fields: Dict[str, str] = {}
    if value is not None:
        fields[S.META_PIPELINE] = value
    errs = [e for e in S.validate_metadata(fields) if e.field == S.META_PIPELINE]
    assert errs == []


@pytest.mark.parametrize("value", ["fast", "Quick", ""])
def test_pipeline_metadata_rejects_out_of_vocabulary_values(value: str) -> None:
    errs = [
        e
        for e in S.validate_metadata({S.META_PIPELINE: value})
        if e.field == S.META_PIPELINE
    ]
    assert len(errs) == 1


def test_pipeline_metadata_invalid_value_fails_lint_with_m104(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    bad = _plan(root, id6="pm0001", pipeline="fast")
    good = _plan(root, id6="pm0002", pipeline="standard")

    res_bad = L.lint_file(bad, checkpoint="author")
    assert res_bad.disposition == S.DISPOSITION_ERROR
    m104 = _codes(res_bad.diagnostics, L.C_META_FIELD)
    assert m104 and all("Pipeline" in d.message for d in m104)

    res_good = L.lint_file(good, checkpoint="author")
    assert res_good.disposition == S.DISPOSITION_CONFORMING
    assert _codes(res_good.advisories, L.C_QUICK_PIPELINE_FALLBACK) == []

    rc = _run_lint(bad)[0]
    assert rc == 1


# --------------------------------------------------------------------------------------
# E-02: quickpipe.excluded_paths config reader
# --------------------------------------------------------------------------------------


def _write_project(tmp_path: Path, data: Any) -> Path:
    root = tmp_path / "cfgrepo"
    (root / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    text = data if isinstance(data, str) else json.dumps(data)
    (root / ".aw" / "config" / "project.json").write_text(text, encoding="utf-8")
    return root


def test_excluded_paths_default_is_empty_without_warning(tmp_path: Path) -> None:
    warnings: List[str] = []
    no_file = tmp_path / "nofile"
    no_file.mkdir()
    assert cfg.quickpipe_excluded_paths(no_file, warn=warnings.append) == ()
    root = _write_project(tmp_path, {"schema_version": 2})
    assert cfg.quickpipe_excluded_paths(root, warn=warnings.append) == ()
    root = _write_project(tmp_path, {"schema_version": 2, "quickpipe": {}})
    assert cfg.quickpipe_excluded_paths(root, warn=warnings.append) == ()
    assert warnings == []


@pytest.mark.parametrize(
    "data",
    [
        {"quickpipe": ["agent_workflows/x.py"]},
        {"quickpipe": {"excluded_paths": "agent_workflows/x.py"}},
        {"quickpipe": {"excluded_paths": {"a": 1}}},
        "{not json",
    ],
)
def test_excluded_paths_malformed_config_warns_and_returns_empty(
    tmp_path: Path, data: Any
) -> None:
    root = _write_project(tmp_path, data)
    warnings: List[str] = []
    assert cfg.quickpipe_excluded_paths(root, warn=warnings.append) == ()
    assert len(warnings) == 1
    assert "WARNING" in warnings[0]


def test_excluded_paths_drops_non_string_items_with_warning(tmp_path: Path) -> None:
    root = _write_project(
        tmp_path, {"quickpipe": {"excluded_paths": ["a.py", 7, None, "", "b/"]}}
    )
    warnings: List[str] = []
    assert cfg.quickpipe_excluded_paths(root, warn=warnings.append) == ("a.py", "b/")
    assert len(warnings) == 2


def test_excluded_paths_warn_defaults_to_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _write_project(tmp_path, {"quickpipe": "nope"})
    assert cfg.quickpipe_excluded_paths(root) == ()
    assert "quickpipe" in capsys.readouterr().err


def test_excluded_paths_normalizes_entries(tmp_path: Path) -> None:
    root = _write_project(
        tmp_path,
        {
            "quickpipe": {
                "excluded_paths": [
                    "./agent_workflows/x.py",
                    "agent_workflows\\y.py",
                    "agent_workflows//z.py",
                    "agent_workflows/./w.py",
                    "guarded//dir/",
                    "agent_workflows/x.py",
                ]
            }
        },
    )
    assert cfg.quickpipe_excluded_paths(root, warn=lambda m: None) == (
        "agent_workflows/x.py",
        "agent_workflows/y.py",
        "agent_workflows/z.py",
        "agent_workflows/w.py",
        "guarded/dir/",
    )


def test_excluded_paths_reads_the_seven_seeded_modules_from_this_repo() -> None:
    assert (
        cfg.quickpipe_excluded_paths(REPO_ROOT, warn=lambda m: None) == SEEDED_EXCLUDED
    )
    for rel in SEEDED_EXCLUDED:
        assert (REPO_ROOT / rel).is_file(), rel


def test_excluded_paths_round_trips_through_portable_policy() -> None:
    raw = {
        "schema_version": 2,
        "role": "target",
        "quickpipe": {"excluded_paths": ["agent_workflows/x.py", "dir/"]},
    }
    policy = project_schema.parse_portable_policy(raw)
    assert policy.unknown_fields["quickpipe"] == raw["quickpipe"]
    assert policy.to_dict()["quickpipe"] == raw["quickpipe"]


# --------------------------------------------------------------------------------------
# E-03: admission evaluator
# --------------------------------------------------------------------------------------


def _rules(result: qp.AdmissionResult) -> List[int]:
    return [v.rule for v in result.violations]


@pytest.mark.parametrize(
    "scope",
    [
        "agent_workflows/demo.py",
        ["agent_workflows/demo.py", "tests/test_demo.py"],
        "a.py, b.py, c.py",
        "docs/",
    ],
)
def test_admission_creation_admits_small_literal_scope(scope: Any) -> None:
    res = qp.evaluate_creation_admission(scope, SEEDED_EXCLUDED)
    assert res.admitted, res.violations
    assert res.violations == ()


@pytest.mark.parametrize(
    "scope",
    [
        None,
        "",
        "   ",
        [],
        ["  "],
        "TODO",
        "TODO (comma-separated paths)",
        ["TODO"],
        "grandfathered",
        ["grandfathered"],
    ],
)
def test_admission_rule6_missing_todo_or_grandfathered_scope(scope: Any) -> None:
    res = qp.evaluate_creation_admission(scope)
    assert not res.admitted
    assert _rules(res) == [qp.RULE_SCOPE_MISSING]


@pytest.mark.parametrize(
    "entry",
    [
        "agent_workflows/*.py",
        "agent_workflows/mod?.py",
        "agent_workflows/[ab].py",
        "agent_workflows/a].py",
        ":(glob)agent_workflows/x.py",
        "/etc/passwd",
        "C:/x.py",
        "../outside.py",
        "agent_workflows/../../outside.py",
    ],
)
def test_admission_rule8_rejects_globs_pathspecs_and_illegal_paths(entry: str) -> None:
    res = qp.evaluate_creation_admission([entry])
    assert not res.admitted
    assert qp.RULE_PATH_COUNT in _rules(res)
    assert any(v.path == entry for v in res.violations)


def test_admission_rule8_counts_distinct_normalized_paths() -> None:
    four = "a.py, b.py, c.py, d.py"
    res = qp.evaluate_creation_admission(four)
    assert _rules(res) == [qp.RULE_PATH_COUNT]
    # Spelling variants of one path count once.
    same = ["a.py", "./a.py", "b//c.py", "b/c.py", "d.py"]
    assert qp.evaluate_creation_admission(same).admitted


@pytest.mark.parametrize(
    "entry",
    [".aw/records/specs/approved/x.spec.md", "./docs//y.spec.md"],
)
def test_admission_rule4_rejects_spec_files(entry: str) -> None:
    res = qp.evaluate_creation_admission(["agent_workflows/a.py", entry])
    assert _rules(res) == [qp.RULE_SPEC_FILE]
    assert res.violations[0].path == entry


@pytest.mark.parametrize(
    "entry",
    [
        "agent_workflows/commit_lock.py",
        "./agent_workflows/commit_lock.py",
        "agent_workflows//commit_lock.py",
        "agent_workflows/./commit_lock.py",
        "agent_workflows\\commit_lock.py",
        "agent_workflows/",
        "agent_workflows",
        "guarded/sub/file.py",
        "guarded",
        "guarded/",
    ],
)
def test_admission_rule5_rejects_excluded_paths_and_bypass_spellings(
    entry: str,
) -> None:
    excluded = ("agent_workflows/commit_lock.py", "guarded/")
    res = qp.evaluate_creation_admission([entry], excluded)
    assert qp.RULE_EXCLUDED_PATH in _rules(res), res
    assert any(
        v.path == entry and v.rule == qp.RULE_EXCLUDED_PATH for v in res.violations
    )


@pytest.mark.parametrize(
    "entry",
    [
        "agent_workflows/commit_lock.pyc",
        "agent_workflows/commit_lock_extra.py",
        "guardedness/file.py",
        "other/guarded/file.py",
    ],
)
def test_admission_rule5_matches_only_exact_path_or_directory_boundary(
    entry: str,
) -> None:
    excluded = ("agent_workflows/commit_lock.py", "./guarded//")
    assert qp.evaluate_creation_admission([entry], excluded).admitted


def test_admission_rule5_traversal_cannot_reach_excluded_path() -> None:
    res = qp.evaluate_creation_admission(
        ["tests/../agent_workflows/commit_lock.py"], ("agent_workflows/commit_lock.py",)
    )
    assert not res.admitted


def test_admission_reports_every_violation_with_rule_and_path() -> None:
    res = qp.evaluate_creation_admission(
        "x.spec.md, agent_workflows/commit_lock.py, a/*.py, b.py, c.py",
        SEEDED_EXCLUDED,
    )
    pairs = {(v.rule, v.path) for v in res.violations}
    assert (qp.RULE_SPEC_FILE, "x.spec.md") in pairs
    assert (qp.RULE_EXCLUDED_PATH, "agent_workflows/commit_lock.py") in pairs
    assert (qp.RULE_PATH_COUNT, "a/*.py") in pairs
    assert (qp.RULE_PATH_COUNT, None) in pairs
    assert all(v.rule_name for v in res.violations)


def _plan_text(
    *,
    kind: str = "child",
    attended: Optional[str] = None,
    scope: Optional[str] = "agent_workflows/demo.py",
    e_items: int = 1,
    task_groups: int = 1,
    open_questions: str = "No open questions.",
    pipeline: str = "quick",
) -> str:
    lines = [
        "# IPD: sample (Set qp, Order 1)",
        "",
        f"- Kind: {kind}",
        f"- Pipeline: {pipeline}",
    ]
    if attended is not None:
        lines.append(f"- Attended: {attended}")
    if scope is not None:
        lines.append(f"- Scope-Paths: {scope}")
    return (
        "\n".join(lines)
        + "\n\n"
        + _body(e_items=e_items, task_groups=task_groups, open_questions=open_questions)
    )


def test_admission_plan_admits_a_small_child_plan() -> None:
    res = qp.evaluate_plan_admission(
        _plan_text(e_items=2), excluded_paths=SEEDED_EXCLUDED
    )
    assert res.admitted, res.violations


@pytest.mark.parametrize(
    "kwargs, rule",
    [
        ({"kind": "orchestrator"}, qp.RULE_ORCHESTRATOR),
        ({"open_questions": _BLOCKING_MD_OQ}, qp.RULE_BLOCKING_QUESTION),
        (
            {"open_questions": "### OQ-01: unreadable\n\n- Owner: x\n"},
            qp.RULE_BLOCKING_QUESTION,
        ),
        ({"attended": "required"}, qp.RULE_ATTENDED),
        ({"scope": "docs/x.spec.md"}, qp.RULE_SPEC_FILE),
        ({"scope": "agent_workflows/egress_policy.py"}, qp.RULE_EXCLUDED_PATH),
        ({"scope": None}, qp.RULE_SCOPE_MISSING),
        ({"scope": "TODO (paths)"}, qp.RULE_SCOPE_MISSING),
        ({"scope": "grandfathered"}, qp.RULE_SCOPE_MISSING),
        ({"e_items": 3}, qp.RULE_ITEM_COUNT),
        ({"e_items": 2, "task_groups": 2}, qp.RULE_ITEM_COUNT),
        ({"scope": "a.py, b.py, c.py, d.py"}, qp.RULE_PATH_COUNT),
        ({"scope": "agent_workflows/*.py"}, qp.RULE_PATH_COUNT),
        ({"scope": ":(glob)a.py"}, qp.RULE_PATH_COUNT),
    ],
)
def test_admission_plan_rejects_each_mechanical_rule(
    kwargs: Dict[str, Any], rule: int
) -> None:
    res = qp.evaluate_plan_admission(
        _plan_text(**kwargs), excluded_paths=SEEDED_EXCLUDED
    )
    assert not res.admitted
    assert _rules(res) == [rule], res.violations


def test_admission_plan_ignores_items_inside_fences_and_quotes() -> None:
    text = _plan_text(e_items=2).replace(
        "## Project conventions discovered",
        "```\n- [ ] E-09 quoted\n### Task group 9: quoted\n```\n\n> - [ ] E-08 quoted\n\n"
        "## Project conventions discovered",
    )
    # The injected lines sit inside the execution section, but fenced or quoted.
    assert qp.evaluate_plan_admission(text).admitted


def test_admission_plan_uses_supplied_open_questions_and_v2_supersedes_legacy() -> None:
    text = _plan_text(open_questions=_BLOCKING_MD_OQ)
    v2_open = [{"id": "OQ-02", "format": "v2", "Blocking": "yes", "Status": "open"}]
    res = qp.evaluate_plan_admission(text, open_questions=v2_open)
    assert _rules(res) == [qp.RULE_BLOCKING_QUESTION]
    assert "OQ-02" in res.violations[0].message

    resolved = [
        {"id": "OQ-01", "format": "legacy", "Blocking": "yes", "Status": "open"},
        {"id": "OQ-01", "format": "v2", "Blocking": "yes", "Status": "resolved"},
    ]
    assert qp.evaluate_plan_admission(text, open_questions=resolved).admitted

    nonblocking = [{"id": "OQ-03", "format": "v2", "Blocking": "no", "Status": "open"}]
    assert qp.evaluate_plan_admission(text, open_questions=nonblocking).admitted


def test_admission_plan_reads_state_and_parsed_doc(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    p = _plan(root, id6="ad0001", attended="required", e_items=3)
    state, _ctx = L._lookup_tracked_state(p)
    assert state is not None and state.fields["attended"] == "required"
    text = p.read_text(encoding="utf-8")
    doc = L.parse(text, state=state, path=p)
    res = qp.evaluate_plan_admission(
        text, state=state, doc=doc, open_questions=doc.open_questions
    )
    assert _rules(res) == [qp.RULE_ATTENDED, qp.RULE_ITEM_COUNT]
    # The evaluator never mutates the plan.
    assert p.read_text(encoding="utf-8") == text


def test_admission_module_imports_no_runner_or_lint_module() -> None:
    code = (
        "import sys, json\n"
        "import agent_workflows.quick_pipeline\n"
        "print(json.dumps(sorted(m for m in sys.modules if m.startswith('agent_workflows'))))\n"
    )
    out = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    loaded = json.loads(out.stdout)
    assert "agent_workflows.quick_pipeline" in loaded
    banned = [
        m
        for m in loaded
        if m == "agent_workflows.ipd_lint"
        or m == "agent_workflows.runner_shared"
        or m.startswith("agent_workflows.runners")
        or m.split(".")[-1].startswith("run_")
    ]
    assert banned == []


# --------------------------------------------------------------------------------------
# E-04: IPD-M114 lint fallback
# --------------------------------------------------------------------------------------


def _run_lint(path: Path, *, agent: bool = False) -> "tuple[int, str]":
    ns = argparse.Namespace(
        phase="author", all=False, legacy=False, agent=agent, path=str(path)
    )
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = L.run_lint(ns)
    return rc, buf.getvalue()


def test_lint_fallback_clean_quick_plan_has_no_m114(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    p = _plan(root, id6="lf0000", e_items=2)
    res = L.lint_file(p, checkpoint="author")
    assert res.disposition == S.DISPOSITION_CONFORMING
    assert _codes(res.advisories, L.C_QUICK_PIPELINE_FALLBACK) == []


@pytest.mark.parametrize(
    "kwargs, rule",
    [
        ({"e_items": 3}, qp.RULE_ITEM_COUNT),
        ({"e_items": 2, "task_groups": 2}, qp.RULE_ITEM_COUNT),
        ({"attended": "required"}, qp.RULE_ATTENDED),
        ({"scope_paths": ".aw/records/specs/approved/x.spec.md"}, qp.RULE_SPEC_FILE),
        ({"scope_paths": "agent_workflows/guarded.py"}, qp.RULE_EXCLUDED_PATH),
        ({"scope_paths": "a.py, b.py, c.py, d.py"}, qp.RULE_PATH_COUNT),
        ({"scope_paths": "agent_workflows/*.py"}, qp.RULE_PATH_COUNT),
    ],
)
def test_lint_fallback_standard_legal_violation_is_advisory_only(
    tmp_path: Path, kwargs: Dict[str, Any], rule: int
) -> None:
    root = _repo(
        tmp_path, {"quickpipe": {"excluded_paths": ["agent_workflows/guarded.py"]}}
    )
    quick = _plan(root, id6="lf0001", **kwargs)
    standard = _plan(root, id6="lf0002", pipeline="standard", **kwargs)

    res = L.lint_file(quick, checkpoint="author")
    assert res.disposition == S.DISPOSITION_CONFORMING, res.diagnostics
    assert res.diagnostics == []
    m114 = _codes(res.advisories, L.C_QUICK_PIPELINE_FALLBACK)
    assert len(m114) == 1
    assert f"rule {rule}" in m114[0].message
    assert "standard pipeline" in m114[0].message
    assert _codes(res.diagnostics, L.C_QUICK_PIPELINE_FALLBACK) == []

    # The same plan on the standard pipeline lints identically, minus the advisory.
    res_std = L.lint_file(standard, checkpoint="author")
    assert res_std.disposition == res.disposition
    assert _codes(res_std.advisories, L.C_QUICK_PIPELINE_FALLBACK) == []

    rc, out = _run_lint(quick)
    assert rc == 0
    assert "IPD-M114" in out


def test_lint_fallback_orchestrator_is_advisory_only(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    p = RecordBuilder(root).plan(
        id6="lf0003",
        kind="orchestrator",
        title="orch (Set qp, Order 0)",
        when="2026-12-01",
        set="qp",
        order=0,
        status="draft",
        author="tester",
        slug="orch",
        pipeline="quick",
    )
    assert isinstance(p, Path)
    res = L.lint_file(p, checkpoint="author")
    assert res.disposition == S.DISPOSITION_CONFORMING, res.diagnostics
    m114 = _codes(res.advisories, L.C_QUICK_PIPELINE_FALLBACK)
    assert [f"rule {qp.RULE_ORCHESTRATOR}" in d.message for d in m114] == [True]


def _v2_payload(artifact_id: str, qid: str) -> Dict[str, Any]:
    return {
        "schema": qschema.QUESTION_SCHEMA_V2,
        "qid": qid,
        "artifact_id": artifact_id,
        "set_id": "qp",
        "question_kind": "choice",
        "subject_and_purpose": "Choose the retention window for audit entries.",
        "evidence": ["Measured current retention behavior."],
        "options": [
            {"label": "Keep 30 days", "description": "Matches current defaults."},
            {"label": "Extend to 90 days", "description": "Keeps longer history."},
        ],
        "recommendation": {
            "option": 1,
            "reason": "Covers release cycles.",
            "strength": "medium",
        },
        "uncertainty": None,
        "blocking": True,
        "allow_free_text": True,
        "owner": "plan author",
    }


@pytest.mark.parametrize("fmt", ["markdown", "v2"])
def test_lint_fallback_blocking_question_keeps_q501_unchanged(
    tmp_path: Path, fmt: str
) -> None:
    root = _repo(tmp_path)
    oq_body = (
        _BLOCKING_MD_OQ if fmt == "markdown" else "Tracked in metadata log via aw oq."
    )
    quick = _plan(root, id6="lf0004", open_questions=oq_body)
    standard = _plan(root, id6="lf0005", pipeline="standard", open_questions=oq_body)
    if fmt == "v2":
        for id6 in ("lf0004", "lf0005"):
            oq.add_question(root, id6, _v2_payload(id6, "OQ-01"), actor="test")

    res = L.lint_file(quick, checkpoint="author")
    res_std = L.lint_file(standard, checkpoint="author")

    q501 = _codes(res.diagnostics, L.C_OQ)
    assert q501, res.diagnostics
    assert [d.code for d in res.diagnostics] == [d.code for d in res_std.diagnostics]
    assert {d.code for d in res.diagnostics} == {L.C_OQ}
    m114 = _codes(res.advisories, L.C_QUICK_PIPELINE_FALLBACK)
    assert len(m114) == 1 and f"rule {qp.RULE_BLOCKING_QUESTION}" in m114[0].message
    assert _codes(res_std.advisories, L.C_QUICK_PIPELINE_FALLBACK) == []


def test_lint_fallback_agent_output_carries_m114(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    p = _plan(root, id6="lf0006", e_items=3)
    rc, out = _run_lint(p, agent=True)
    assert rc == 0
    assert "IPD-M114" in out
