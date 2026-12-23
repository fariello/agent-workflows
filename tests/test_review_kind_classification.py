"""Behavioral regression tests for metadata-first review_kind classification (IPD 12yaz-paj27)."""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
from pathlib import Path

import pytest

from agent_workflows import artifact_meta as am
from agent_workflows import cli
from agent_workflows import lane_containment
from agent_workflows import review_findings as rf
from agent_workflows import runner_shared
from tests.record_builder import RecordBuilder, assert_field
from tests.test_companion_runner_integration import (
    _add_lane_worktree,
    _patched_env,
    _provision_companion_repos,
    _transition_staged_record,
    _write_sample_plan,
)

SLUG_32FIR = "add-aw-synth-refinement-loops-unit-splitting-and-assembly-an"
FILENAME_32FIR = f"20261219-awsynth-08-32fir-xak20-{SLUG_32FIR}.review.md"


def _init_repo(tmp_path: Path, name: str = "repo") -> Path:
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    return root


def _sample_round(number: int = 1) -> rf.Round:
    return rf.Round(
        number=number,
        findings=(
            rf.Finding(
                id=f"PR-{number:03d}",
                severity="low",
                scope="in-scope",
                area="B",
                evidence="artifact.md:1",
                finding="fixture finding",
                remediation_risk="Overall:Low",
                decision="fixed",
                resolution="resolved",
            ),
        ),
        decisions=(),
    )


def _run_cli(root: Path, argv: list[str]) -> tuple[int, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue() + err.getvalue()


def _write_staged_review_file(
    wt: Path,
    *,
    subject_id: str,
    subject_type: str,
    file_id6: str,
    set_id: str,
    slug: str,
    verdict: str,
    subdir: str = "",
    review_ref: str | None = None,
) -> Path:
    filename = rf.build_review_name(
        date="20261219",
        set_id=set_id,
        order=8,
        subject_id6=file_id6,
        slug=slug,
    )
    base_dir = wt / ".aw" / "records" / "reviews"
    rev_path = (base_dir / subdir / filename) if subdir else (base_dir / filename)
    rev_path.parent.mkdir(parents=True, exist_ok=True)
    if review_ref is not None:
        header = am.render_review_mirror(
            subject_id=subject_id,
            subject_type=subject_type,
            review_ref=review_ref,
        )
        body = (
            f"# Review: {subject_id}\n\n"
            "## Round 1\n\n"
            "| ID | Severity | Scope | Area | Evidence | Finding | Remediation risk | Decision | Resolution |\n"
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
            "| R-001 | low | in-scope | B | spec.md:1 | fixture | Overall:Low | fixed | handled |\n"
        )
        rev_path.write_text(header + body, encoding="utf-8")
    else:
        rev_path.write_text(
            rf.render_review(
                subject_id=subject_id,
                subject_type=subject_type,
                reviewed_at="2026-12-19",
                reviewer="test-reviewer",
                verdict=verdict,
                rounds=[rf.Round(number=1, findings=(), decisions=())],
            ),
            encoding="utf-8",
        )
    parsed = rf.parse_review_file(rev_path)
    assert not parsed.diagnostics, parsed.diagnostics
    return rev_path


def _append_review_event_to_log(
    records_root: Path,
    *,
    subject_id: str,
    review_kind: str,
    round_num: int = 1,
    review_ref: str | None = None,
    verdict: str | None = None,
    create_if_missing: bool = False,
) -> Path:
    meta_dir = records_root / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    log_path = meta_dir / f"{subject_id}.jsonl"
    if not log_path.is_file():
        if not create_if_missing:
            raise AssertionError(f"missing metadata log {log_path}")
        create_ev = {
            "v": 1,
            "seq": 1,
            "append": 0,
            "at": "2026-12-19T00:00:00+00:00",
            "actor": "tester",
            "op": "create",
            "fields": {
                "id": subject_id,
                "type": "spec",
                "status": "to-review",
                "title": f"Fixture {subject_id}",
            },
        }
        log_path.write_text(
            json.dumps(create_ev, sort_keys=True, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )

    existing_lines = [
        ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()
    ]
    next_seq = len(existing_lines) + 1
    ev: dict[str, object] = {
        "v": 1,
        "seq": next_seq,
        "append": 0,
        "at": "2026-12-19T01:00:00+00:00",
        "actor": "tester",
        "op": "review",
        "round": round_num,
        "review_kind": review_kind,
        "observed_day": "2026-12-19",
        "reviewer": "tester",
        "verdict": verdict
        or (
            "APPROVE"
            if review_kind == "gate"
            else "REVIEWED - MATERIAL CHANGES APPLIED"
        ),
    }
    if review_ref is not None:
        ev["review_ref"] = review_ref
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(ev, sort_keys=True, separators=(",", ":")) + "\n")
    return log_path


# --------------------------------------------------------------------------------------
# 1. Pure fallback classifier: review_kind_of_file
# --------------------------------------------------------------------------------------


@pytest.mark.core
@pytest.mark.parametrize(
    "path",
    [
        FILENAME_32FIR,
        f"reviews/{FILENAME_32FIR}",
        f".aw/records/reviews/{FILENAME_32FIR}",
        f"/tmp/refinement/repo/.aw/records/reviews/{FILENAME_32FIR}",
        f"/tmp/reviews/refinement/repo/.aw/records/reviews/{FILENAME_32FIR}",
        rf"D:\work\refinement\repo\.aw\records\reviews\{FILENAME_32FIR}",
        "20261219-myset-01-12yaz-paj27-refinement-loops.review.md",
        "20261219-myset-01-12yaz-paj27-prompt-refinement.review.md",
        "20261219-myset-01-12yaz-paj27-fix-spec-refinement-parser.review.md",
        ".aw/records/reviews/20261219-myset-01-12yaz-paj27-refinement-loops.review.md",
        "refinement-loops.review.md",
        "prompt-refinement.review.md",
    ],
)
def test_review_kind_of_file_eliminates_descriptive_slug_and_ancestor_false_positives(
    path: str,
) -> None:
    assert am.review_kind_of_file(path) == "gate"
    assert am.review_kind_of_file(Path(path)) == "gate"


@pytest.mark.core
@pytest.mark.parametrize(
    "path",
    [
        "20261024-specflow-04-94mud-rif85-spec-refinement.agy.gemini38flashhigh.review.md",
        "20261209-specflow-01-rf0901-spec-refinement.review.md",
        "20261209-specflow-01-sp3002-spec-refinement-sp3002.review.md",
        "20261209-myset-01-12yaz-paj27-auth-spec-refinement.review.md",
        "20261209-specflow-01-rf0902-refinement.review.md",
        "spec-refinement.review.md",
        "spec-refinement-round2.review.md",
        "auth-spec-refinement.review.md",
        "refinement.review.md",
        "20261209-myset-01-12yaz-paj27-my-plan.refinement.review.md",
        "20261209-myset-01-12yaz-paj27-my-plan.spec-refinement.review.md",
        "my-plan.refinement.md",
        "my-plan.spec-refinement.md",
        "reviews/refinement/20261209-myset-01-12yaz-paj27-neutral.review.md",
        ".aw/records/reviews/spec-refinement/20261209-myset-01-12yaz-paj27-neutral.review.md",
        ".aw/records/reviews/REFINEMENT/nested/20261209-myset-01-12yaz-paj27-neutral.review.md",
        r".aw\records\reviews\refinement\20261209-myset-01-12yaz-paj27-neutral.review.md",
    ],
)
def test_review_kind_of_file_recognizes_explicit_refinement_markers(path: str) -> None:
    assert am.review_kind_of_file(path) == "refinement"
    assert am.review_kind_of_file(Path(path)) == "refinement"


# --------------------------------------------------------------------------------------
# 2. Metadata-first precedence in artifact_meta and review_findings
# --------------------------------------------------------------------------------------


def test_descriptive_refinement_slug_passes_rows_query_attestation_and_cli(
    tmp_path: Path,
) -> None:
    root = _init_repo(tmp_path)
    plan_id = "32fir-xak20"
    spec_id = "32fir-sap20"

    rb = RecordBuilder(root)
    rb.plan(
        title="Add aw synth refinement loops",
        id6=plan_id,
        set="awsynth",
        order=8,
        slug=SLUG_32FIR,
        when="2026-12-19",
        status="to-review",
    )
    rb.review(
        plan_id,
        subject_type="ipd",
        when="2026-12-19",
        verdict="APPROVE",
        review_kind="gate",
        set="awsynth",
        order=8,
        slug=SLUG_32FIR,
        rounds=[_sample_round(1)],
    )

    spec_path = rb.spec(
        title="Refinement loops spec",
        id6=spec_id,
        set="awsynth",
        order=1,
        slug=SLUG_32FIR,
        when="2026-12-19",
        status="to-review",
    )
    assert isinstance(spec_path, Path)
    rb.review(
        spec_id,
        subject_type="spec",
        when="2026-12-19",
        verdict="APPROVE WITH REVISIONS APPLIED",
        review_kind="gate",
        set="awsynth",
        order=1,
        slug=SLUG_32FIR,
        rounds=[_sample_round(1)],
    )

    ctx = am.legacy_context(root)
    plan_rows = am.review_rows(plan_id, project_context=ctx)
    assert len(plan_rows) == 1
    assert plan_rows[0]["review_kind"] == "gate"

    queried_by_subj = am.query_review_files(subject_id6=plan_id, project_context=ctx)
    assert len(queried_by_subj) == 1
    assert queried_by_subj[0]["review_kind"] == "gate"

    queried_by_path = am.query_review_files(
        path_contains="refinement-loops", project_context=ctx
    )
    assert len(queried_by_path) == 2
    assert {r["review_kind"] for r in queried_by_path} == {"gate"}

    queried_all = am.query_review_files(project_context=ctx)
    assert len(queried_all) == 2
    assert {r["review_kind"] for r in queried_all} == {"gate"}

    assert rf.review_attestation_missing(root, plan_id, "ipd") is None
    assert rf.review_attestation_missing(root, spec_id, "spec") is None
    assert (
        runner_shared._review_attestation_missing_in_tree(root, root, plan_id, "ipd")
        is None
    )

    rc, out = _run_cli(
        root,
        [
            "specs",
            "set",
            str(spec_path),
            "--status",
            "reviewed",
            "--dir",
            str(root),
            "--no-commit",
        ],
    )
    assert rc == 0, out
    assert_field(
        root / ".aw/records/specs/reviewed" / spec_path.name, "status", "reviewed"
    )


def test_logged_gate_event_overrides_spec_refinement_filename_marker(
    tmp_path: Path,
) -> None:
    root = _init_repo(tmp_path)
    spec_id = "rk0101"
    rb = RecordBuilder(root)
    spec_path = rb.spec(
        title="Spec with refinement filename but gate log event",
        id6=spec_id,
        set="rkset",
        order=1,
        slug="spec-refinement",
        when="2026-12-19",
        status="to-review",
    )
    assert isinstance(spec_path, Path)
    rev_path = rb.review(
        spec_id,
        subject_type="spec",
        when="2026-12-19",
        verdict="APPROVE",
        review_kind="gate",
        set="rkset",
        order=1,
        slug="spec-refinement",
        rounds=[_sample_round(1)],
    )
    assert isinstance(rev_path, Path)

    ctx = am.legacy_context(root)
    records_root = Path(ctx.logical_roots["records"])
    assert am.review_kind_of_file(rev_path) == "refinement"
    assert (
        am.review_kind_for_file(
            rev_path, subject_id6=spec_id, records_root=records_root
        )
        == "gate"
    )
    assert am.review_rows(spec_id, project_context=ctx)[0]["review_kind"] == "gate"
    assert (
        am.query_review_files(subject_id6=spec_id, project_context=ctx)[0][
            "review_kind"
        ]
        == "gate"
    )
    assert rf.review_attestation_missing(root, spec_id, "spec") is None

    rc, out = _run_cli(
        root, ["set", "reviewed", spec_id, "--yes", "--no-commit", "--dir", str(root)]
    )
    assert rc == 0, out


def test_logged_refinement_event_overrides_neutral_filename_and_refuses_attestation(
    tmp_path: Path,
) -> None:
    root = _init_repo(tmp_path)
    spec_id = "rk0102"
    rb = RecordBuilder(root)
    spec_path = rb.spec(
        title="Spec with neutral filename and refinement-only log event",
        id6=spec_id,
        set="rkset",
        order=1,
        slug="neutral-spec",
        when="2026-12-19",
        status="to-review",
    )
    assert isinstance(spec_path, Path)
    rev_path = rb.review(
        spec_id,
        subject_type="spec",
        when="2026-12-19",
        verdict="REVIEWED - MATERIAL CHANGES APPLIED",
        review_kind="refinement",
        set="rkset",
        order=1,
        slug="neutral-spec",
        rounds=[_sample_round(1)],
    )
    assert isinstance(rev_path, Path)

    ctx = am.legacy_context(root)
    records_root = Path(ctx.logical_roots["records"])
    assert am.review_kind_of_file(rev_path) == "gate"
    assert (
        am.review_kind_for_file(
            rev_path, subject_id6=spec_id, records_root=records_root
        )
        == "refinement"
    )
    assert (
        am.review_rows(spec_id, project_context=ctx)[0]["review_kind"] == "refinement"
    )
    assert (
        am.query_review_files(subject_id6=spec_id, project_context=ctx)[0][
            "review_kind"
        ]
        == "refinement"
    )
    missing = rf.review_attestation_missing(root, spec_id, "spec")
    assert missing is not None
    assert "REFINEMENT" in missing

    rc, out = _run_cli(
        root,
        [
            "specs",
            "set",
            str(spec_path),
            "--status",
            "reviewed",
            "--dir",
            str(root),
            "--no-commit",
        ],
    )
    assert rc != 0
    assert "REFINEMENT" in out


@pytest.mark.core
def test_mixed_gate_and_higher_seq_backfilled_refinement_resolves_as_gate(
    tmp_path: Path,
) -> None:
    root = _init_repo(tmp_path)
    spec_id = "rk0103"
    rb = RecordBuilder(root)
    rb.spec(
        title="Spec with gate round then higher-seq backfilled refinement round",
        id6=spec_id,
        set="rkset",
        order=1,
        slug="mixed-rounds",
        when="2026-12-19",
        status="to-review",
    )
    rev_path = rb.review(
        spec_id,
        subject_type="spec",
        when="2026-12-19",
        verdict="APPROVE",
        review_kind="gate",
        set="rkset",
        order=1,
        slug="mixed-rounds",
        rounds=[_sample_round(2)],
    )
    assert isinstance(rev_path, Path)

    ctx = am.legacy_context(root)
    records_root = Path(ctx.logical_roots["records"])
    _append_review_event_to_log(
        records_root,
        subject_id=spec_id,
        review_kind="refinement",
        round_num=1,
        review_ref=None,
    )

    assert (
        am.review_kind_for_file(
            rev_path, subject_id6=spec_id, records_root=records_root
        )
        == "gate"
    )
    assert am.review_rows(spec_id, project_context=ctx)[0]["review_kind"] == "gate"
    assert (
        am.query_review_files(subject_id6=spec_id, project_context=ctx)[0][
            "review_kind"
        ]
        == "gate"
    )
    assert rf.review_attestation_missing(root, spec_id, "spec") is None


def test_distinct_review_refs_resolve_independently_and_ephemeral_query_writes_no_state(
    tmp_path: Path,
) -> None:
    root = _init_repo(tmp_path)
    spec_id = "rk0104"
    rb = RecordBuilder(root)
    rb.spec(
        title="Multi-review spec",
        id6=spec_id,
        set="rkset",
        order=1,
        slug="multi-review",
        when="2026-12-19",
        status="to-review",
    )
    ref_rev = rb.review(
        spec_id,
        subject_type="spec",
        when="2026-12-19",
        verdict="REVIEWED - MATERIAL CHANGES APPLIED",
        review_kind="refinement",
        set="rkset",
        order=1,
        slug="first-pass",
        review_ref="rf0001",
        rounds=[_sample_round(1)],
    )
    gate_rev = rb.review(
        spec_id,
        subject_type="spec",
        when="2026-12-19",
        verdict="APPROVE",
        review_kind="gate",
        set="rkset",
        order=2,
        slug="second-pass",
        review_ref=None,
        rounds=[_sample_round(1)],
    )
    assert isinstance(ref_rev, Path) and isinstance(gate_rev, Path)

    # Remove .aw/state so we can assert ephemeral_if_uninitialized() creates nothing under .aw/state/.
    state_dir = root / ".aw" / "state"
    if state_dir.exists():
        import shutil

        shutil.rmtree(state_dir)
    assert not state_dir.exists()

    ctx = am.legacy_context(root)
    records_root = Path(ctx.logical_roots["records"])

    with am.ephemeral_if_uninitialized():
        queried = am.query_review_files(subject_id6=spec_id, project_context=ctx)
    assert not state_dir.exists()

    by_name = {Path(r["path"]).name: r["review_kind"] for r in queried}
    assert by_name == {
        ref_rev.name: "refinement",
        gate_rev.name: "gate",
    }

    rows = am.review_rows(spec_id, project_context=ctx)
    rows_by_name = {Path(r["path"]).name: r["review_kind"] for r in rows}
    assert rows_by_name == {
        ref_rev.name: "refinement",
        gate_rev.name: "gate",
    }

    assert (
        am.review_kind_for_file(ref_rev, subject_id6=spec_id, records_root=records_root)
        == "refinement"
    )
    assert (
        am.review_kind_for_file(
            gate_rev, subject_id6=spec_id, records_root=records_root
        )
        == "gate"
    )


def test_review_kind_for_file_fails_open_when_log_absent_or_corrupt(
    tmp_path: Path,
) -> None:
    records_root = tmp_path / ".aw" / "records"
    meta_dir = records_root / "meta"
    meta_dir.mkdir(parents=True)
    subject_id = "rk0105"

    gate_file = records_root / "reviews" / FILENAME_32FIR
    ref_file = (
        records_root
        / "reviews"
        / "refinement"
        / "20261219-rkset-01-rk0105-neutral.review.md"
    )
    gate_file.parent.mkdir(parents=True, exist_ok=True)
    ref_file.parent.mkdir(parents=True, exist_ok=True)
    gate_file.write_text("# placeholder\n", encoding="utf-8")
    ref_file.write_text("# placeholder\n", encoding="utf-8")

    # Absent log -> fallback to review_kind_of_file.
    assert (
        am.review_kind_for_file(
            gate_file, subject_id6=subject_id, records_root=records_root
        )
        == "gate"
    )
    assert (
        am.review_kind_for_file(
            ref_file, subject_id6=subject_id, records_root=records_root
        )
        == "refinement"
    )

    # Corrupt JSONL log -> fail open to review_kind_of_file.
    (meta_dir / f"{subject_id}.jsonl").write_text("{not valid json\n", encoding="utf-8")
    assert (
        am.review_kind_for_file(
            gate_file, subject_id6=subject_id, records_root=records_root
        )
        == "gate"
    )
    assert (
        am.review_kind_for_file(
            ref_file, subject_id6=subject_id, records_root=records_root
        )
        == "refinement"
    )


# --------------------------------------------------------------------------------------
# 3. Legacy uncached .agents/reviews/ fallback in review_findings
# --------------------------------------------------------------------------------------


def test_uncached_legacy_reviews_dir_respects_subdir_and_ancestor_and_log(
    tmp_path: Path,
) -> None:
    # Put the repo under a parent directory literally named "refinement" to verify ancestor safety.
    root = _init_repo(tmp_path / "refinement", name="repo")
    spec_id = "rk0201"
    rb = RecordBuilder(root)
    rb.spec(
        title="Legacy fallback spec",
        id6=spec_id,
        set="rkset",
        order=1,
        slug="legacy-spec",
        when="2026-12-19",
        status="to-review",
    )
    retention_manifest = (
        root / ".aw" / "state" / "durable" / "migrations" / "retention_manifest.json"
    )
    retention_manifest.parent.mkdir(parents=True, exist_ok=True)
    retention_manifest.write_text("{}\n", encoding="utf-8")

    legacy_dir = root / ".agents" / "reviews" / "refinement"
    legacy_dir.mkdir(parents=True, exist_ok=True)
    assert (root / ".agents" / "reviews") in rf.review_dirs(root)
    sub_rev = legacy_dir / "20261219-rkset-01-rk0201-neutral.review.md"
    sub_rev.write_text(
        rf.render_review(
            subject_id=spec_id,
            subject_type="spec",
            reviewed_at="2026-12-19",
            reviewer="tester",
            verdict="REVIEWED - MATERIAL CHANGES APPLIED",
            rounds=[_sample_round(1)],
        ),
        encoding="utf-8",
    )

    # Without a logged review event, reviews/refinement/ classifies as refinement and refuses.
    missing = rf.review_attestation_missing(root, spec_id, "spec")
    assert missing is not None
    assert "REFINEMENT" in missing
    kinds = rf._attestation_review_kinds(root, spec_id, [sub_rev])
    assert kinds[sub_rev] == "refinement"

    # Adding a gate review with 32fir's descriptive slug under .agents/reviews/ passes even under /refinement/repo/.
    gate_rev = (
        root / ".agents" / "reviews" / FILENAME_32FIR.replace("32fir-xak20", spec_id)
    )
    gate_rev.write_text(
        rf.render_review(
            subject_id=spec_id,
            subject_type="spec",
            reviewed_at="2026-12-19",
            reviewer="tester",
            verdict="APPROVE",
            rounds=[_sample_round(1)],
        ),
        encoding="utf-8",
    )
    assert rf.review_attestation_missing(root, spec_id, "spec") is None
    kinds_both = rf._attestation_review_kinds(root, spec_id, [sub_rev, gate_rev])
    assert kinds_both[sub_rev] == "refinement"
    assert kinds_both[gate_rev] == "gate"

    # A logged refinement event in records_root/meta/<id6>.jsonl overrides a neutral uncached file.
    spec_id_log = "rk0202"
    rb.spec(
        title="Legacy log override spec",
        id6=spec_id_log,
        set="rkset",
        order=2,
        slug="legacy-log-spec",
        when="2026-12-19",
        status="to-review",
    )
    _append_review_event_to_log(
        root / ".aw" / "records",
        subject_id=spec_id_log,
        review_kind="refinement",
        create_if_missing=False,
    )
    neutral_legacy = (
        root / ".agents" / "reviews" / "20261219-rkset-02-rk0202-neutral-spec.review.md"
    )
    neutral_legacy.write_text(
        rf.render_review(
            subject_id=spec_id_log,
            subject_type="spec",
            reviewed_at="2026-12-19",
            reviewer="tester",
            verdict="REVIEWED - MATERIAL CHANGES APPLIED",
            rounds=[_sample_round(1)],
        ),
        encoding="utf-8",
    )
    missing_log = rf.review_attestation_missing(root, spec_id_log, "spec")
    assert missing_log is not None
    assert "REFINEMENT" in missing_log
    assert (
        rf._attestation_review_kinds(root, spec_id_log, [neutral_legacy])[
            neutral_legacy
        ]
        == "refinement"
    )


# --------------------------------------------------------------------------------------
# 4. Companion-records attestation (with and without companion-staged-baseline.json)
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("with_baseline", [True, False])
def test_companion_staged_gate_review_with_32fir_slug_passes_attestation(
    tmp_path: Path, with_baseline: bool
) -> None:
    # Nest under a "refinement" ancestor directory to verify ancestor paths never poison classification.
    base = tmp_path / "refinement"
    base.mkdir(parents=True, exist_ok=True)
    target, companion, env = _provision_companion_repos(base)
    records_root = companion / "records"
    plan_id = "32fir-xak20"

    with _patched_env(env):
        plan_src = _write_sample_plan(target, id6=plan_id, slug=SLUG_32FIR)
        wt, _handle = _add_lane_worktree(target, plan_id, env)
        if with_baseline:
            staged_plan = lane_containment.stage_companion_lane_artifact(
                wt, plan_src, records_root
            )
            _transition_staged_record(
                wt, staged_plan, plan_id, readiness="go-pending-approval"
            )
            assert (wt / ".aw" / "state" / "companion-staged-baseline.json").is_file()
        else:
            assert not (
                wt / ".aw" / "state" / "companion-staged-baseline.json"
            ).exists()

        _write_staged_review_file(
            wt,
            subject_id=plan_id,
            subject_type="ipd",
            file_id6=plan_id,
            set_id="awsynth",
            slug=SLUG_32FIR,
            verdict="APPROVE",
        )

        if with_baseline:
            assert rf.review_attestation_missing(wt, plan_id, "ipd") is None
        assert (
            runner_shared._review_attestation_missing_in_tree(
                target, wt, plan_id, "ipd"
            )
            is None
        )


@pytest.mark.parametrize("with_baseline", [True, False])
def test_companion_staged_log_refinement_refuses_neutral_slug(
    tmp_path: Path, with_baseline: bool
) -> None:
    target, companion, env = _provision_companion_repos(tmp_path)
    records_root = companion / "records"
    spec_id = "cmp301"

    with _patched_env(env):
        spec_src = Path(
            RecordBuilder(target).spec(
                title="Companion neutral spec",
                id6=spec_id,
                set=spec_id,
                slug="neutral-spec",
                when="2026-12-19",
                status="to-review",
            )
        )
        wt, _handle = _add_lane_worktree(target, spec_id, env)
        if with_baseline:
            staged_spec = lane_containment.stage_companion_lane_artifact(
                wt, spec_src, records_root
            )
            _transition_staged_record(wt, staged_spec, spec_id, readiness=None)
        else:
            # Stage a metadata log with only a refinement review event and no baseline file.
            _append_review_event_to_log(
                wt / ".aw" / "records",
                subject_id=spec_id,
                review_kind="refinement",
                create_if_missing=True,
            )

        if with_baseline:
            _append_review_event_to_log(
                wt / ".aw" / "records",
                subject_id=spec_id,
                review_kind="refinement",
                create_if_missing=False,
            )

        _write_staged_review_file(
            wt,
            subject_id=spec_id,
            subject_type="spec",
            file_id6=spec_id,
            set_id=spec_id,
            slug="neutral-spec",
            verdict="REVIEWED - MATERIAL CHANGES APPLIED",
        )

        if with_baseline:
            base_missing = rf.review_attestation_missing(wt, spec_id, "spec")
            assert base_missing is not None
            assert "REFINEMENT" in base_missing

        missing = runner_shared._review_attestation_missing_in_tree(
            target, wt, spec_id, "spec"
        )
        assert missing is not None

        if with_baseline:
            run_dir = tmp_path / "run-refinement-log"
            run_dir.mkdir(parents=True, exist_ok=True)
            spec_rel = (
                ".aw/records/"
                + spec_src.resolve().relative_to(records_root.resolve()).as_posix()
            )
            item: dict[str, object] = {
                "position": 1,
                "id6": spec_id,
                "action": "review",
                "artifact_type": "spec",
                "configured_file": spec_rel,
            }
            disp, _ = runner_shared.reconcile_disposition(
                target, item, run_dir, exit_code=0, plan_repo=wt
            )
            assert disp == "fail-gate"


def test_companion_fallback_honors_companion_log_when_staged_log_absent(
    tmp_path: Path,
) -> None:
    target, companion, env = _provision_companion_repos(tmp_path)
    records_root = companion / "records"
    spec_id = "cmp302"

    with _patched_env(env):
        RecordBuilder(target).spec(
            title="Companion log refinement spec",
            id6=spec_id,
            set=spec_id,
            slug="neutral-spec",
            when="2026-12-19",
            status="to-review",
        )
        _append_review_event_to_log(
            records_root,
            subject_id=spec_id,
            review_kind="refinement",
            create_if_missing=False,
        )
        wt, _handle = _add_lane_worktree(target, spec_id, env)
        assert not (wt / ".aw" / "records" / "meta" / f"{spec_id}.jsonl").exists()
        _write_staged_review_file(
            wt,
            subject_id=spec_id,
            subject_type="spec",
            file_id6=spec_id,
            set_id=spec_id,
            slug="neutral-spec",
            verdict="REVIEWED - MATERIAL CHANGES APPLIED",
        )

        missing = runner_shared._review_attestation_missing_in_tree(
            target, wt, spec_id, "spec"
        )
        assert missing is not None


@pytest.mark.parametrize("with_baseline", [True, False])
def test_companion_staged_log_gate_passes_spec_refinement_slug(
    tmp_path: Path, with_baseline: bool
) -> None:
    target, companion, env = _provision_companion_repos(tmp_path)
    records_root = companion / "records"
    spec_id = "cmp303"

    with _patched_env(env):
        spec_src = Path(
            RecordBuilder(target).spec(
                title="Companion gate override spec",
                id6=spec_id,
                set=spec_id,
                slug="spec-refinement",
                when="2026-12-19",
                status="to-review",
            )
        )
        wt, _handle = _add_lane_worktree(target, spec_id, env)
        if with_baseline:
            staged_spec = lane_containment.stage_companion_lane_artifact(
                wt, spec_src, records_root
            )
            _transition_staged_record(wt, staged_spec, spec_id, readiness=None)
            _append_review_event_to_log(
                wt / ".aw" / "records",
                subject_id=spec_id,
                review_kind="gate",
                create_if_missing=False,
            )
        else:
            _append_review_event_to_log(
                wt / ".aw" / "records",
                subject_id=spec_id,
                review_kind="gate",
                create_if_missing=True,
            )

        _write_staged_review_file(
            wt,
            subject_id=spec_id,
            subject_type="spec",
            file_id6=spec_id,
            set_id=spec_id,
            slug="spec-refinement",
            verdict="APPROVE",
        )

        if with_baseline:
            assert rf.review_attestation_missing(wt, spec_id, "spec") is None
        assert (
            runner_shared._review_attestation_missing_in_tree(
                target, wt, spec_id, "spec"
            )
            is None
        )


@pytest.mark.parametrize("with_baseline", [True, False])
def test_companion_staged_refinement_subdir_refused_without_log(
    tmp_path: Path, with_baseline: bool
) -> None:
    target, companion, env = _provision_companion_repos(tmp_path)
    records_root = companion / "records"
    spec_id = "cmp304"

    with _patched_env(env):
        spec_src = Path(
            RecordBuilder(target).spec(
                title="Companion subdir refinement spec",
                id6=spec_id,
                set=spec_id,
                slug="neutral-spec",
                when="2026-12-19",
                status="to-review",
            )
        )
        wt, _handle = _add_lane_worktree(target, spec_id, env)
        if with_baseline:
            staged_spec = lane_containment.stage_companion_lane_artifact(
                wt, spec_src, records_root
            )
            _transition_staged_record(wt, staged_spec, spec_id, readiness=None)

        _write_staged_review_file(
            wt,
            subject_id=spec_id,
            subject_type="spec",
            file_id6=spec_id,
            set_id=spec_id,
            slug="neutral-spec",
            verdict="REVIEWED - MATERIAL CHANGES APPLIED",
            subdir="refinement",
        )

        if with_baseline:
            base_missing = rf.review_attestation_missing(wt, spec_id, "spec")
            assert base_missing is not None
            assert "REFINEMENT" in base_missing

        missing = runner_shared._review_attestation_missing_in_tree(
            target, wt, spec_id, "spec"
        )
        assert missing is not None
