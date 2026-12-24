"""Behavioral tests for the aw synth Metadata Store amendment (spec 37jip-mej96 R-130, R-131, AC-106).

Covers:
- Synth registry fields on research and spec records, research `supersedes`, and lineage
  projections (`assessment_subject`, `reused_from` with `<id6>@r<k>` -> `parent_id6`)
  across append, SQLite cache rebuild, and read.
- Value validation refusals in `artifact_meta.validate_event`.
- `reviews.record_review` for all seven synth refinement verdicts, custom `actor`, refusal of
  `readiness` on refinement events, and refusal of research subjects.
- `aw check meta` exemption for tracked research-assessment-backed refinement events (in
  `research/reference/` and `research/archive/`), fail-closed `meta.review-rounds-drift` on
  dangling, non-assessment, missing-ref, gate-kind assessment, and drifted file-backed gate
  reviews, plus `aw meta repair` non-interference.
- `aw specs set reviewed` / `aw set reviewed` refusal when only assessment-backed refinement
  events exist and no gate review record is present.
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import cli, meta_cli, reviews

pytestmark = pytest.mark.core

_SYNTH_REFINEMENT_VERDICTS = (
    "converged",
    "accepted",
    "capped-unverified",
    "capped-open",
    "oscillating",
    "failed",
    "skipped",
)

_LEGACY_REFINEMENT_VERDICTS = (
    "REVIEWED - MATERIAL CHANGES APPLIED",
    "REVIEWED - NO MATERIAL IMPROVEMENTS FOUND IN THIS ITERATION",
)


def _git(repo: Path, *args: str) -> None:
    proc = subprocess.run(
        ["git", *args], cwd=str(repo), capture_output=True, text=True, check=False
    )
    assert proc.returncode == 0, f"git {' '.join(args)} failed: {proc.stderr}"


def _init_migrated_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("AW_HOME", str(tmp_path / "aw_home"))
    repo = tmp_path / "repo"
    (repo / ".aw" / "records" / "meta").mkdir(parents=True)
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True)
    (cfg / "project.json").write_text(
        json.dumps({"metadata_schema": 2}) + "\n", encoding="utf-8"
    )
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "Test Agent")
    _git(repo, "config", "user.email", "test-agent@example.com")
    (repo / "README.md").write_text("fixture\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


def _create_record(
    repo: Path,
    id6: str,
    record_type: str,
    fields: Dict[str, Any],
    dest: str,
    body: str = "# Sample\n",
) -> None:
    res = meta.create(
        id6,
        record_type,
        fields,
        body,
        destination=dest,
        project_context=meta_cli.meta_context(repo),
        actor={"tool": "aw test"},
    )
    assert res.get("committed"), res


def _run_cli(argv: List[str]) -> tuple[int, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue() + err.getvalue()


def _base_set_event(fields: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "v": 1,
        "seq": 2,
        "append": 2,
        "at": "2026-12-22T06:00:00Z",
        "actor": {"tool": "aw synth"},
        "op": "set",
        "fields": fields,
    }


def _read_log_events(repo: Path, id6: str) -> List[Dict[str, Any]]:
    log_p = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    return [
        json.loads(line)
        for line in log_p.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


# --------------------------------------------------------------------------------------
# E-02 / V-02: Registry fields, lineage relations, cache rebuild, and validation
# --------------------------------------------------------------------------------------


def test_synth_fields_and_lineage_round_trip_through_cache_rebuild(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_migrated_repo(tmp_path, monkeypatch)
    ctx = meta_cli.meta_context(repo)

    spec_id = "43bim-tox82"
    cand1_id = "21fap-kux19"
    cand2_id = "88ren-wob41"
    assess_id = "55gom-vix73"

    _create_record(
        repo,
        spec_id,
        "spec",
        {
            "set": "awsyn",
            "order": 1,
            "status": "draft",
            "title": "Working spec",
            "revision": 0,
            "assurance": "thorough",
        },
        f"specs/draft/20261222-awsyn-01-{spec_id}-working-spec.spec.md",
    )
    _create_record(
        repo,
        cand1_id,
        "research",
        {
            "set": "awsyn",
            "order": 2,
            "status": "archive",
            "research_kind": "findings",
            "title": "Prior candidate",
            "run_kind": "spec",
            "run_role": "candidate",
            "participant": "p-alpha",
            "revision": 2,
            "identity_class": "echoed",
            "isolation": "instruction-only",
            "assurance": "quick",
        },
        f"research/archive/20261222-awsyn-02-{cand1_id}-prior-candidate.findings.md",
    )
    _create_record(
        repo,
        cand2_id,
        "research",
        {
            "set": "awsyn",
            "order": 3,
            "status": "reference",
            "research_kind": "findings",
            "title": "Regenerated candidate",
            "run_kind": "research",
            "run_role": "imported-candidate",
            "participant": "p-beta",
            "revision": 0,
            "identity_class": "confirmed",
            "isolation": "enforced",
            "assurance": "thorough",
            "supersedes": cand1_id,
            "reused_from": f"{cand1_id}@r2",
        },
        f"research/reference/20261222-awsyn-03-{cand2_id}-regenerated.findings.md",
    )
    _create_record(
        repo,
        assess_id,
        "research",
        {
            "set": "awsyn",
            "order": 4,
            "status": "reference",
            "research_kind": "assessment",
            "title": "Assessment round 1",
            "run_kind": "spec",
            "run_role": "assessment",
            "participant": "p-reviewer",
            "revision": 1,
            "identity_class": "confirmed",
            "isolation": "enforced",
            "assurance": "thorough",
            "assessment_subject": spec_id,
        },
        f"research/reference/20261222-awsyn-04-{assess_id}-round-1.assessment.md",
    )

    # Append a revision update on the working spec.
    res = meta.append(
        spec_id,
        [{"op": "set", "fields": {"revision": 3, "assurance": "quick"}}],
        project_context=ctx,
        actor={"tool": "aw synth", "run_id": "run-20261222T060000Z-10001"},
    )
    assert res.get("committed"), res

    # Delete SQLite cache to force a full rebuild from logs.
    db_path = ctx.state_root / "index.db"
    if db_path.exists():
        db_path.unlink()

    st_spec = meta.read(spec_id, project_context=ctx)
    assert st_spec.fields["revision"] == 3
    assert isinstance(st_spec.fields["revision"], int) and not isinstance(
        st_spec.fields["revision"], bool
    )
    assert st_spec.fields["assurance"] == "quick"

    st_cand2 = meta.read(cand2_id, project_context=ctx)
    assert st_cand2.fields["run_kind"] == "research"
    assert st_cand2.fields["run_role"] == "imported-candidate"
    assert st_cand2.fields["participant"] == "p-beta"
    assert st_cand2.fields["revision"] == 0
    assert isinstance(st_cand2.fields["revision"], int) and not isinstance(
        st_cand2.fields["revision"], bool
    )
    assert st_cand2.fields["identity_class"] == "confirmed"
    assert st_cand2.fields["isolation"] == "enforced"
    assert st_cand2.fields["assurance"] == "thorough"
    assert st_cand2.fields["supersedes"] == cand1_id
    assert st_cand2.fields["reused_from"] == f"{cand1_id}@r2"

    st_assess = meta.read(assess_id, project_context=ctx)
    assert st_assess.fields["assessment_subject"] == spec_id
    assert st_assess.fields["run_role"] == "assessment"

    # Verify lineage table rows directly in rebuilt SQLite cache.
    conn = meta.open_cache(ctx.records_root, ctx.state_root)
    try:
        lin_cand2 = conn.execute(
            "SELECT relation, parent_raw, parent_id6 FROM lineage "
            "WHERE child_id6 = ? ORDER BY relation, parent_raw",
            (cand2_id,),
        ).fetchall()
        assert lin_cand2 == [
            ("reused_from", f"{cand1_id}@r2", cand1_id),
            ("supersedes", cand1_id, cand1_id),
        ]

        lin_assess = conn.execute(
            "SELECT relation, parent_raw, parent_id6 FROM lineage "
            "WHERE child_id6 = ? ORDER BY relation, parent_raw",
            (assess_id,),
        ).fetchall()
        assert lin_assess == [("assessment_subject", spec_id, spec_id)]
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("artifact_type", "fields", "err_match"),
    [
        ("research", {"run_kind": "plan"}, "invalid run_kind"),
        ("research", {"run_kind": 1}, "invalid run_kind"),
        ("research", {"run_role": "draft"}, "invalid run_role"),
        ("research", {"run_role": "multi-synthesis"}, "invalid run_role"),
        ("research", {"identity_class": "verified"}, "invalid identity_class"),
        ("research", {"isolation": "sandboxed"}, "invalid isolation"),
        ("research", {"assurance": "deep"}, "invalid assurance"),
        ("spec", {"assurance": "standard"}, "invalid assurance"),
        (None, {"run_kind": "bogus"}, "invalid run_kind"),
        ("research", {"revision": -1}, "invalid revision"),
        ("research", {"revision": True}, "invalid revision"),
        ("research", {"revision": False}, "invalid revision"),
        ("research", {"revision": "1"}, "invalid revision"),
        ("spec", {"revision": -2}, "invalid revision"),
        ("spec", {"revision": True}, "invalid revision"),
        ("research", {"assessment_subject": "not-an-id"}, "invalid assessment_subject"),
        ("research", {"assessment_subject": "sp0001\n"}, "invalid assessment_subject"),
        ("research", {"assessment_subject": 42}, "invalid assessment_subject"),
        ("research", {"reused_from": "ab12cd"}, "invalid reused_from"),
        ("research", {"reused_from": "ab12cd@r"}, "invalid reused_from"),
        ("research", {"reused_from": "ab12cd@r-1"}, "invalid reused_from"),
        ("research", {"reused_from": "ab12cd@rxyz"}, "invalid reused_from"),
        ("research", {"reused_from": "bad-id@r0"}, "invalid reused_from"),
        ("research", {"reused_from": "ab12cd@r0\n"}, "invalid reused_from"),
        ("research", {"reused_from": " ab12cd@r0"}, "invalid reused_from"),
        ("research", {"reused_from": 123}, "invalid reused_from"),
    ],
)
def test_synth_field_validation_refuses_malformed_values(
    artifact_type: Optional[str], fields: Dict[str, Any], err_match: str
) -> None:
    ev = _base_set_event(fields)
    with pytest.raises(ValueError, match=err_match):
        meta.validate_event(ev, artifact_type=artifact_type)


def test_synth_field_validation_accepts_every_allowed_enum_and_valid_formats() -> None:
    for rk in ("spec", "research"):
        meta.validate_event(_base_set_event({"run_kind": rk}), artifact_type="research")
    for rr in (
        "brief",
        "candidate",
        "imported-candidate",
        "alternative-synthesis",
        "assessment",
        "reconciliation",
        "final",
    ):
        meta.validate_event(_base_set_event({"run_role": rr}), artifact_type="research")
    for ic in ("confirmed", "echoed", "unobservable", "mismatch", "unknown"):
        meta.validate_event(
            _base_set_event({"identity_class": ic}), artifact_type="research"
        )
    for iso in ("enforced", "instruction-only"):
        meta.validate_event(
            _base_set_event({"isolation": iso}), artifact_type="research"
        )
    for ass in ("quick", "thorough"):
        meta.validate_event(
            _base_set_event({"assurance": ass}), artifact_type="research"
        )
        meta.validate_event(_base_set_event({"assurance": ass}), artifact_type="spec")

    meta.validate_event(
        _base_set_event(
            {
                "revision": 0,
                "assessment_subject": "ab12cd",
                "reused_from": "ab12cd@r0",
            }
        ),
        artifact_type="research",
    )
    meta.validate_event(
        _base_set_event(
            {
                "revision": 12,
                "assessment_subject": "43bim-tox82",
                "reused_from": "43bim-tox82@r12",
            }
        ),
        artifact_type="research",
    )
    # None values remain allowed (no-op / clear sentinel).
    meta.validate_event(
        _base_set_event(
            {
                "run_kind": None,
                "revision": None,
                "assessment_subject": None,
                "reused_from": None,
            }
        ),
        artifact_type="research",
    )


def test_alternative_synthesis_run_role_round_trips_through_cache_rebuild(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_migrated_repo(tmp_path, monkeypatch)
    ctx = meta_cli.meta_context(repo)

    alt_id = "61vuk-nar28"
    _create_record(
        repo,
        alt_id,
        "research",
        {
            "set": "awsyn",
            "order": 5,
            "status": "active",
            "research_kind": "source-draft",
            "title": "Alternative synthesis from opus",
            "run_kind": "spec",
            "run_role": "alternative-synthesis",
            "participant": "opus",
            "revision": 0,
            "identity_class": "confirmed",
            "isolation": "enforced",
            "assurance": "thorough",
        },
        f"research/20261222-awsyn-05-{alt_id}-alt-synth.opencode.opus55high.source-draft.md",
    )

    db_path = ctx.state_root / "index.db"
    if db_path.exists():
        db_path.unlink()

    st = meta.read(alt_id, project_context=ctx)
    assert st.fields["run_role"] == "alternative-synthesis"
    assert st.fields["participant"] == "opus"
    assert st.fields["run_role"] not in ("candidate", "imported-candidate")


# --------------------------------------------------------------------------------------
# E-03 / V-03: Refinement review writer, check_meta round-count rule, and gate attestation
# --------------------------------------------------------------------------------------


def test_record_review_supports_synth_verdicts_custom_actor_and_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_migrated_repo(tmp_path, monkeypatch)
    spec_id = "sp1001"
    res_id = "as1001"

    _create_record(
        repo,
        spec_id,
        "spec",
        {"set": "awsyn", "order": 1, "status": "draft", "title": "Working spec"},
        f"specs/draft/20261222-awsyn-01-{spec_id}-working-spec.spec.md",
    )
    _create_record(
        repo,
        res_id,
        "research",
        {
            "set": "awsyn",
            "order": 2,
            "status": "reference",
            "research_kind": "assessment",
            "title": "Assessment",
        },
        f"research/reference/20261222-awsyn-02-{res_id}-assessment.assessment.md",
    )

    custom_actor = {"tool": "aw synth", "run_id": "run-20261222T060000Z-20001"}
    all_refinement = list(_SYNTH_REFINEMENT_VERDICTS) + list(
        _LEGACY_REFINEMENT_VERDICTS
    )
    for idx, verdict in enumerate(all_refinement, start=1):
        res = reviews.record_review(
            repo,
            spec_id,
            round_number=idx,
            review_kind="refinement",
            verdict=verdict,
            readiness=None,
            review_ref=res_id,
            actor=custom_actor if idx <= len(_SYNTH_REFINEMENT_VERDICTS) else None,
        )
        assert res.exit_code == 0, f"failed for verdict {verdict!r}: {res.summary}"

    events = [ev for ev in _read_log_events(repo, spec_id) if ev["op"] == "review"]
    assert len(events) == len(all_refinement)
    for idx, (ev, expected_verdict) in enumerate(zip(events, all_refinement), start=1):
        assert ev["review_kind"] == "refinement"
        assert ev["round"] == idx
        assert ev["verdict"] == expected_verdict
        assert ev["review_ref"] == res_id
        assert "readiness" not in ev
        if idx <= len(_SYNTH_REFINEMENT_VERDICTS):
            assert ev["actor"] == custom_actor
        else:
            assert ev["actor"] == {"tool": "aw meta log-review"}

    # Refuses readiness on refinement events (both in record_review and artifact_meta.validate_event).
    bad_ready = reviews.record_review(
        repo,
        spec_id,
        round_number=99,
        review_kind="refinement",
        verdict="converged",
        readiness="go",
        review_ref=res_id,
    )
    assert bad_ready.exit_code == 2
    assert any(
        d.rule == "meta-log-review.readiness-on-refinement"
        for d in bad_ready.diagnostics
    )

    with pytest.raises(ValueError, match="must not carry 'readiness'"):
        meta.validate_event(
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-22T06:00:00Z",
                "actor": {"tool": "aw synth"},
                "op": "review",
                "round": 1,
                "review_kind": "refinement",
                "verdict": "converged",
                "readiness": "go",
                "review_ref": res_id,
            },
            artifact_type="spec",
        )

    # Refuses recording review events on a research subject.
    bad_subj = reviews.record_review(
        repo,
        res_id,
        round_number=1,
        review_kind="refinement",
        verdict="converged",
        review_ref=res_id,
        actor=custom_actor,
    )
    assert bad_subj.exit_code == 2
    assert any(d.rule == "meta-log-review.subject-type" for d in bad_subj.diagnostics)


def test_check_meta_exempts_assessment_backed_refinement_events_across_shelves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_migrated_repo(tmp_path, monkeypatch)
    spec_id = "sp2001"
    ref_assess_id = "as2001"
    arch_assess_id = "as2002"

    _create_record(
        repo,
        spec_id,
        "spec",
        {"set": "awsyn", "order": 1, "status": "to-review", "title": "Working spec"},
        f"specs/to-review/20261222-awsyn-01-{spec_id}-working-spec.spec.md",
    )
    _create_record(
        repo,
        ref_assess_id,
        "research",
        {
            "set": "awsyn",
            "order": 2,
            "status": "reference",
            "research_kind": "assessment",
            "title": "Ref assessment",
            "assessment_subject": spec_id,
        },
        f"research/reference/20261222-awsyn-02-{ref_assess_id}-ref-assess.assessment.md",
    )
    _create_record(
        repo,
        arch_assess_id,
        "research",
        {
            "set": "awsyn",
            "order": 3,
            "status": "archive",
            "research_kind": "assessment",
            "title": "Archived assessment",
            "assessment_subject": spec_id,
        },
        f"research/archive/20261222-awsyn-03-{arch_assess_id}-arch-assess.assessment.md",
    )

    for aid, verdict in ((ref_assess_id, "converged"), (arch_assess_id, "capped-open")):
        rec = reviews.record_review(
            repo,
            spec_id,
            round_number=1,
            review_kind="refinement",
            verdict=verdict,
            review_ref=aid,
            actor={"tool": "aw synth", "run_id": "run-20261222T060000Z-30001"},
        )
        assert rec.exit_code == 0, rec.summary

    chk = meta_cli.check_meta(repo)
    assert chk.exit_code == 0, [f"{d.rule}: {d.detail}" for d in chk.diagnostics]
    assert not [d for d in chk.diagnostics if d.rule == "meta.review-rounds-drift"]

    # meta_repair must also treat valid assessment-backed refinement events as clean.
    rep = meta_cli.meta_repair(repo, spec_id, apply=False)
    assert rep.exit_code == 0, [f"{d.rule}: {d.detail}" for d in rep.diagnostics]


def test_check_meta_fails_closed_on_invalid_refinement_and_gate_bindings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_migrated_repo(tmp_path, monkeypatch)
    ctx = meta_cli.meta_context(repo)

    spec_dangling = "sp3001"
    spec_non_assess = "sp3002"
    spec_no_ref = "sp3003"
    spec_gate_assess = "sp3004"
    spec_file_drift = "sp3005"
    assess_id = "as3001"
    findings_id = "fn3001"

    for idx, sid in enumerate(
        (
            spec_dangling,
            spec_non_assess,
            spec_no_ref,
            spec_gate_assess,
            spec_file_drift,
        ),
        start=1,
    ):
        _create_record(
            repo,
            sid,
            "spec",
            {
                "set": "awsyn",
                "order": idx,
                "status": "to-review",
                "title": f"Spec {idx}",
            },
            f"specs/to-review/20261222-awsyn-{idx:02d}-{sid}-spec-{idx}.spec.md",
        )

    _create_record(
        repo,
        assess_id,
        "research",
        {
            "set": "awsyn",
            "order": 6,
            "status": "reference",
            "research_kind": "assessment",
            "title": "Assessment",
        },
        f"research/reference/20261222-awsyn-06-{assess_id}-assess.assessment.md",
    )
    _create_record(
        repo,
        findings_id,
        "research",
        {
            "set": "awsyn",
            "order": 7,
            "status": "reference",
            "research_kind": "findings",
            "title": "Findings",
        },
        f"research/reference/20261222-awsyn-07-{findings_id}-findings.findings.md",
    )

    # 1. Dangling review_ref on refinement event
    assert (
        reviews.record_review(
            repo,
            spec_dangling,
            round_number=1,
            review_kind="refinement",
            verdict="converged",
            review_ref="zz9999",
        ).exit_code
        == 0
    )

    # 2. Non-assessment research record as review_ref on refinement event
    assert (
        reviews.record_review(
            repo,
            spec_non_assess,
            round_number=1,
            review_kind="refinement",
            verdict="accepted",
            review_ref=findings_id,
        ).exit_code
        == 0
    )

    # 3. Missing review_ref on refinement event with no review file
    assert (
        reviews.record_review(
            repo,
            spec_no_ref,
            round_number=1,
            review_kind="refinement",
            verdict="oscillating",
            review_ref=None,
        ).exit_code
        == 0
    )

    # 4. Gate review event pointing at an assessment id6 (must NOT be exempted)
    assert (
        reviews.record_review(
            repo,
            spec_gate_assess,
            round_number=1,
            review_kind="gate",
            verdict="APPROVE",
            review_ref=assess_id,
        ).exit_code
        == 0
    )

    # 5. File-backed gate review with genuine round-count drift (2 rounds in file, 1 logged)
    reviews_dir = repo / ".aw" / "records" / "reviews"
    reviews_dir.mkdir(parents=True, exist_ok=True)
    review_file = (
        reviews_dir / f"20261222-awsyn-05-{spec_file_drift}-spec-review.review.md"
    )
    review_file.write_text(
        f"---\nsubject: {spec_file_drift}\nsubject_type: spec\n---\n"
        "# Review\n\n## Round 1\n\n## Round 2\n",
        encoding="utf-8",
    )
    assert (
        meta.append(
            spec_file_drift,
            [
                {
                    "op": "review",
                    "round": 1,
                    "review_kind": "gate",
                    "verdict": "APPROVE",
                }
            ],
            project_context=ctx,
            actor={"tool": "aw meta log-review"},
        ).get("committed")
        is True
    )

    chk = meta_cli.check_meta(repo)
    assert chk.exit_code == 1
    drift_diags = [d for d in chk.diagnostics if d.rule == "meta.review-rounds-drift"]
    details_blob = "\n".join(f"{d.location}: {d.detail}" for d in drift_diags)
    for expected_sid in (
        spec_dangling,
        spec_non_assess,
        spec_no_ref,
        spec_gate_assess,
        spec_file_drift,
    ):
        assert (
            expected_sid in details_blob
        ), f"expected meta.review-rounds-drift for {expected_sid}, got:\n{details_blob}"


def test_spec_set_reviewed_refused_with_only_assessment_backed_refinement_events(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-106: assessment-backed refinement events pass check meta but never satisfy ->reviewed."""
    repo = _init_migrated_repo(tmp_path, monkeypatch)
    spec_id = "sp4001"
    assess_id = "as4001"
    spec_rel = f"specs/to-review/20261222-awsyn-01-{spec_id}-working-spec.spec.md"

    _create_record(
        repo,
        spec_id,
        "spec",
        {"set": "awsyn", "order": 1, "status": "to-review", "title": "Working spec"},
        spec_rel,
    )
    _create_record(
        repo,
        assess_id,
        "research",
        {
            "set": "awsyn",
            "order": 2,
            "status": "reference",
            "research_kind": "assessment",
            "title": "Refinement assessment",
            "assessment_subject": spec_id,
        },
        f"research/reference/20261222-awsyn-02-{assess_id}-assessment.assessment.md",
    )

    rec = reviews.record_review(
        repo,
        spec_id,
        round_number=1,
        review_kind="refinement",
        verdict="converged",
        review_ref=assess_id,
        actor={"tool": "aw synth", "run_id": "run-20261222T060000Z-40001"},
    )
    assert rec.exit_code == 0, rec.summary

    # check meta must be completely clean.
    chk = meta_cli.check_meta(repo)
    assert chk.exit_code == 0, [f"{d.rule}: {d.detail}" for d in chk.diagnostics]

    spec_path = repo / ".aw" / "records" / spec_rel
    before_bytes = spec_path.read_bytes()

    # Flag spelling: `aw specs set <spec> --status reviewed` must refuse.
    rc1, out1 = _run_cli(
        [
            "specs",
            "set",
            str(spec_path),
            "--status",
            "reviewed",
            "--dir",
            str(repo),
            "--no-commit",
        ]
    )
    assert rc1 != 0, f"expected refusal, got rc=0:\n{out1}"
    assert spec_path.read_bytes() == before_bytes
    assert (
        meta.read(spec_id, project_context=meta_cli.meta_context(repo)).status
        == "to-review"
    )

    # Positional spelling: `aw set reviewed <spec-id6> --yes` must also refuse.
    rc2, out2 = _run_cli(
        ["set", "reviewed", spec_id, "--yes", "--no-commit", "--dir", str(repo)]
    )
    assert rc2 != 0, f"expected refusal, got rc=0:\n{out2}"
    assert spec_path.read_bytes() == before_bytes
    assert (
        meta.read(spec_id, project_context=meta_cli.meta_context(repo)).status
        == "to-review"
    )
