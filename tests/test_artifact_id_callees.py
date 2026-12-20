"""Behavioral core tests for dual-format artifact ID support across review, release, attention, plan, and citation callees.

Covers spec ``76yeh-wib20`` R1, R4.1, R4.2, R4.3, R5.1-R5.3, AC-1, and AC-2 across:
- ``agent_workflows.review_findings`` (``_cached_subject_review_files``, ``_cached_gate_review_in_reviews_table``),
- ``agent_workflows.reviews`` (``_resolve_selector_paths``, ``record_review``),
- ``agent_workflows.ipd_set_plan`` (``_dep_tokens``),
- ``agent_workflows.plans`` (``_resolve_companion_state``),
- ``agent_workflows.releases`` (read sites and ``resolve_release_outcome``),
- ``agent_workflows.attention`` (``_scan_db_first``, ``_extract_dependency_id6s``, ``_run_with_scan_once``), and
- ``agent_workflows.spec_citations`` (``stale_spec_anchors``).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    artifact_meta,
    attention,
    check_engine,
    ipd_set_plan,
    plans,
    releases,
    result_types,
    review_findings,
    reviews,
    selectors,
    spec_citations,
)

pytestmark = pytest.mark.core

ID10_PRIMARY = "43bim-tox82"
ID10_ALT = "10pev-diw99"
ID10_COMPACT_UPPER = "43BIMTOX82"
ID10_HYPHEN_UPPER = "43BIM-TOX82"
ID6_LEGACY = "99mu2h"
ID6_ALT = "64hiw-mat56"

MALFORMED_STORED_IDS = (
    "03bim-tox82",  # leading zero (M must be 1-9)
    "43lim-tox82",  # excluded consonant 'l'
    "43BIM-TOX82",  # uppercase ASCII (non-canonical for stored values)
    "43bimtox82",  # compact without hyphen (non-canonical for stored values)
    "43bim-tox82\n",  # trailing newline
)

MALFORMED_LOOKUP_IDS = (
    "03bim-tox82",  # leading zero
    "43lim-tox82",  # excluded consonant 'l'
    "43bim-tox82\n",  # trailing newline
)


def _make_v2_repo(repo_root: Path) -> Any:
    """Create a minimal metadata-v2 repository layout and project context."""
    records_root = repo_root / ".aw" / "records"
    state_root = repo_root / ".aw" / "state"
    config_root = repo_root / ".aw" / "config"
    records_root.mkdir(parents=True, exist_ok=True)
    state_root.mkdir(parents=True, exist_ok=True)
    config_root.mkdir(parents=True, exist_ok=True)
    (config_root / "project.json").write_text(
        json.dumps({"metadata_schema": 2}), encoding="utf-8"
    )
    return type(
        "Ctx",
        (),
        {
            "logical_roots": {
                "records": str(records_root),
                "state": str(state_root),
            },
            "repo_root": repo_root,
        },
    )()


def _write_v2_record(
    ctx: Any,
    *,
    artifact_id: str,
    record_type: str,
    rel_under_records: str,
    status: str,
    set_id: str = "artifact-ids",
    order: int = 1,
    title: str = "Sample record",
    extra_fields: dict[str, Any] | None = None,
    body: str = "\n# Sample\n\nBody text.\n",
) -> Path:
    """Create one metadata-v2 record and its companion meta/<id>.jsonl log."""
    records_root = Path(ctx.logical_roots["records"])
    dest = records_root / rel_under_records
    dest.parent.mkdir(parents=True, exist_ok=True)
    fields: dict[str, Any] = {
        "status": status,
        "set": set_id,
        "order": order,
        "title": title,
        "short_description": "Sample description",
        "filename_date": "20261204",
        "created_day": "2026-12-04",
        "last_history_day": "2026-12-04",
    }
    if extra_fields:
        fields.update(extra_fields)
    res = artifact_meta.create(
        artifact_id,
        record_type,
        fields,
        body,
        destination=dest,
        dry_run=False,
        project_context=ctx,
        actor={"tool": "pytest"},
    )
    assert res.get("committed"), res
    return dest


def _write_review_file(
    repo_root: Path,
    *,
    subject_id: str,
    subject_type: str = "ipd",
    slug: str = "sample-plan",
    review_kind: str = "gate",
    verdict: str = "APPROVE",
) -> Path:
    """Create one conforming .review.md file under .aw/records/reviews/."""
    reviews_dir = repo_root / ".aw" / "records" / "reviews"
    reviews_dir.mkdir(parents=True, exist_ok=True)
    suffix = "plan-review" if review_kind == "gate" else "spec-refinement"
    path = (
        reviews_dir / f"20261204-artifact-ids-01-{subject_id}-{slug}-{suffix}.review.md"
    )
    text = (
        "---\n"
        f"subject: {subject_id}\n"
        f"subject_type: {subject_type}\n"
        "---\n"
        f"# Review findings: {subject_type} {subject_id}\n\n"
        f"- Subject-Id: {subject_id}\n"
        f"- Subject-Type: {subject_type}\n"
        "- Reviewed-At: 2026-12-04\n"
        "- Reviewer: pytest\n"
        f"- Verdict: {verdict}\n\n"
        "## Round 1\n\n"
        "No findings.\n"
    )
    path.write_text(text, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# 1. review_findings
# ---------------------------------------------------------------------------


def test_review_findings_cached_subject_files_dual_format_and_rejects_malformed(
    tmp_path: Path,
) -> None:
    _make_v2_repo(tmp_path)
    rev_id10 = _write_review_file(
        tmp_path, subject_id=ID10_PRIMARY, subject_type="ipd", slug="id10-plan"
    )
    rev_id6 = _write_review_file(
        tmp_path, subject_id=ID6_LEGACY, subject_type="ipd", slug="id6-plan"
    )

    paths_id10, kinds_id10 = review_findings._cached_subject_review_files(
        tmp_path, ID10_PRIMARY
    )
    assert paths_id10 == [rev_id10]
    assert kinds_id10[rev_id10] == "gate"

    paths_id6, kinds_id6 = review_findings._cached_subject_review_files(
        tmp_path, ID6_LEGACY
    )
    assert paths_id6 == [rev_id6]
    assert kinds_id6[rev_id6] == "gate"

    for bad_id in MALFORMED_STORED_IDS:
        bad_paths, bad_kinds = review_findings._cached_subject_review_files(
            tmp_path, bad_id
        )
        assert bad_paths == [], f"expected no cached review files for {bad_id!r}"
        assert bad_kinds == {}


def test_review_findings_cached_gate_review_table_dual_format_and_rejects_malformed(
    tmp_path: Path,
) -> None:
    ctx = _make_v2_repo(tmp_path)
    _write_v2_record(
        ctx,
        artifact_id=ID10_PRIMARY,
        record_type="spec",
        rel_under_records=f"specs/20261204-artifact-ids-01-{ID10_PRIMARY}-id10-spec.spec.md",
        status="to-review",
    )
    _write_v2_record(
        ctx,
        artifact_id=ID6_LEGACY,
        record_type="spec",
        rel_under_records=f"specs/20261204-artifact-ids-02-{ID6_LEGACY}-id6-spec.spec.md",
        status="to-review",
    )
    for sid in (ID10_PRIMARY, ID6_LEGACY):
        res = reviews.record_review(
            tmp_path,
            sid,
            round_number=1,
            review_kind="gate",
            verdict="APPROVE",
            reviewer="pytest",
        )
        assert res.exit_code == 0, res.summary

    assert review_findings._cached_gate_review_in_reviews_table(
        tmp_path, ID10_PRIMARY, "spec"
    )
    assert review_findings._cached_gate_review_in_reviews_table(
        tmp_path, ID6_LEGACY, "spec"
    )
    for bad_id in MALFORMED_STORED_IDS:
        assert not review_findings._cached_gate_review_in_reviews_table(
            tmp_path, bad_id, "spec"
        ), f"expected False for malformed stored ID {bad_id!r}"


# ---------------------------------------------------------------------------
# 2. reviews (_resolve_selector_paths and record_review)
# ---------------------------------------------------------------------------


def test_reviews_resolve_selector_paths_normalizes_lookup_and_preserves_fallback(
    tmp_path: Path,
) -> None:
    _make_v2_repo(tmp_path)
    rev_id10 = _write_review_file(
        tmp_path, subject_id=ID10_PRIMARY, subject_type="ipd", slug="id10-plan"
    )
    rev_id6 = _write_review_file(
        tmp_path, subject_id=ID6_LEGACY, subject_type="ipd", slug="id6-plan"
    )

    for lookup in (
        ID10_PRIMARY,
        ID10_COMPACT_UPPER,
        ID10_HYPHEN_UPPER,
        f" {ID10_COMPACT_UPPER}\t",
    ):
        paths, note = reviews._resolve_selector_paths(tmp_path, lookup)
        assert paths == [rev_id10], f"lookup {lookup!r} failed: note={note!r}"
        assert note == ""

    paths_legacy, note_legacy = reviews._resolve_selector_paths(tmp_path, ID6_LEGACY)
    assert paths_legacy == [rev_id6]
    assert note_legacy == ""

    # Non-ID fallback token passes unmodified to selectors.resolve_selectors.
    paths_sub, note_sub = reviews._resolve_selector_paths(tmp_path, "id10-plan")
    assert paths_sub == [rev_id10]
    assert note_sub == ""

    for bad_lookup in MALFORMED_LOOKUP_IDS:
        paths_bad, _ = reviews._resolve_selector_paths(tmp_path, bad_lookup)
        assert paths_bad == [], f"expected no match for malformed lookup {bad_lookup!r}"


def test_reviews_record_review_normalizes_subject_writes_canonical_log_and_refuses_bad_ids(
    tmp_path: Path,
) -> None:
    ctx = _make_v2_repo(tmp_path)
    _write_v2_record(
        ctx,
        artifact_id=ID10_PRIMARY,
        record_type="ipd",
        rel_under_records=f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-id10-plan.ipd.md",
        status="to-review",
    )
    _write_v2_record(
        ctx,
        artifact_id=ID6_LEGACY,
        record_type="ipd",
        rel_under_records=f"plans/pending/20261204-artifact-ids-02-{ID6_LEGACY}-id6-plan.ipd.md",
        status="to-review",
    )
    meta_dir = tmp_path / ".aw" / "records" / "meta"

    # Compact uppercase lookup writes ONLY meta/43bim-tox82.jsonl and records canonical subject.
    res_compact = reviews.record_review(
        tmp_path,
        ID10_COMPACT_UPPER,
        round_number=1,
        review_kind="gate",
        verdict="APPROVE",
        readiness="go-pending-approval",
        reviewer="pytest",
    )
    assert res_compact.exit_code == 0, res_compact.summary
    assert res_compact.data["subject"] == ID10_PRIMARY
    assert res_compact.target == ID10_PRIMARY
    assert (meta_dir / f"{ID10_PRIMARY}.jsonl").is_file()
    meta_names = {p.name for p in meta_dir.iterdir()}
    assert f"{ID10_PRIMARY}.jsonl" in meta_names
    assert f"{ID10_COMPACT_UPPER}.jsonl" not in meta_names

    # Hyphenated uppercase lookup also targets ONLY meta/43bim-tox82.jsonl.
    res_upper = reviews.record_review(
        tmp_path,
        ID10_HYPHEN_UPPER,
        round_number=2,
        review_kind="gate",
        verdict="APPROVE",
        readiness="go-pending-approval",
        reviewer="pytest",
    )
    assert res_upper.exit_code == 0, res_upper.summary
    assert res_upper.data["subject"] == ID10_PRIMARY
    meta_names_after = {p.name for p in meta_dir.iterdir()}
    assert f"{ID10_PRIMARY}.jsonl" in meta_names_after
    assert f"{ID10_HYPHEN_UPPER}.jsonl" not in meta_names_after

    # Legacy id6 continues to work unchanged.
    res_legacy = reviews.record_review(
        tmp_path,
        ID6_LEGACY,
        round_number=1,
        review_kind="gate",
        verdict="APPROVE",
        readiness="go-pending-approval",
        reviewer="pytest",
    )
    assert res_legacy.exit_code == 0, res_legacy.summary
    assert res_legacy.data["subject"] == ID6_LEGACY

    # Malformed lookup inputs are refused with rule meta-log-review.invalid-id6 (the relocated
    # `aw meta log-review` writer from plan `66kos-fij26`) and updated message.
    for bad_subject in MALFORMED_LOOKUP_IDS:
        res_bad = reviews.record_review(
            tmp_path,
            bad_subject,
            round_number=3,
            review_kind="gate",
            verdict="APPROVE",
            reviewer="pytest",
        )
        assert res_bad.exit_code == 2
        assert res_bad.diagnostics[0].rule == "meta-log-review.invalid-id6"
        assert "43bim-tox82" in res_bad.summary
        assert "id6" in res_bad.summary.lower()
        assert not (meta_dir / f"{bad_subject}.jsonl").exists()


# ---------------------------------------------------------------------------
# 3. ipd_set_plan (_dep_tokens)
# ---------------------------------------------------------------------------


def test_ipd_set_plan_dep_tokens_dual_format_and_rejects_malformed() -> None:
    order_to_id = {
        "1": ID10_PRIMARY,
        "2": ID6_LEGACY,
        "3": ID10_ALT,
    }

    # Bare id10 sibling maps to its Order and is NOT treated as an Order range.
    assert ipd_set_plan._dep_tokens(ID10_PRIMARY, order_to_id) == ["1"]
    assert ipd_set_plan._dep_tokens(f"`{ID10_PRIMARY}`", order_to_id) == ["1"]
    assert ipd_set_plan._dep_tokens(
        f"{ID10_PRIMARY}, {ID6_LEGACY}, executed:{ID10_ALT}", order_to_id
    ) == ["1", "2", "3"]
    # Real numeric range still works.
    assert ipd_set_plan._dep_tokens("01-03", order_to_id) == ["1", "2", "3"]

    # Malformed stored IDs are rejected (return None).
    for bad_id in MALFORMED_STORED_IDS:
        res = ipd_set_plan._dep_tokens(bad_id, order_to_id)
        assert res is None, f"expected None for {bad_id!r}"


# ---------------------------------------------------------------------------
# 4. plans (_resolve_companion_state)
# ---------------------------------------------------------------------------


def test_plans_resolve_companion_state_dual_format_and_rejects_malformed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx = _make_v2_repo(tmp_path)
    p_id10 = _write_v2_record(
        ctx,
        artifact_id=ID10_PRIMARY,
        record_type="ipd",
        rel_under_records=f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-id10-plan.ipd.md",
        status="approved",
    )
    p_id6 = _write_v2_record(
        ctx,
        artifact_id=ID6_LEGACY,
        record_type="ipd",
        rel_under_records=f"plans/pending/20261204-artifact-ids-02-{ID6_LEGACY}-id6-plan.ipd.md",
        status="approved",
    )

    st_id10 = plans._resolve_companion_state(p_id10, p_id10.read_text(encoding="utf-8"))
    assert st_id10 is not None
    assert getattr(st_id10, "id6", None) == ID10_PRIMARY

    st_id6 = plans._resolve_companion_state(p_id6, p_id6.read_text(encoding="utf-8"))
    assert st_id6 is not None
    assert getattr(st_id6, "id6", None) == ID6_LEGACY

    for bad_id in MALFORMED_STORED_IDS:
        if "\n" in bad_id:
            with monkeypatch.context() as mp:
                mp.setattr(artifact_meta, "read_mirror_id6", lambda _t, _v=bad_id: _v)
                st_bad = plans._resolve_companion_state(p_id10, "")
                assert st_bad is None, f"expected None for {bad_id!r}"
        else:
            bad_text = f"---\nid: {bad_id}\nstatus: approved\n---\n# Bad\n"
            st_bad = plans._resolve_companion_state(p_id10, bad_text)
            assert st_bad is None, f"expected None for {bad_id!r}"


# ---------------------------------------------------------------------------
# 5. releases (read sites and resolve_release_outcome)
# ---------------------------------------------------------------------------


def test_releases_readers_and_resolve_release_outcome_dual_format_and_rejects_malformed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx = _make_v2_repo(tmp_path)
    rel_id10 = _write_v2_record(
        ctx,
        artifact_id=ID10_PRIMARY,
        record_type="release",
        rel_under_records=f"releases/20261204-artifact-ids-01-{ID10_PRIMARY}-v2-0-0.release.md",
        status="planned",
        extra_fields={"version": "2.0.0"},
    )
    rel_id6 = _write_v2_record(
        ctx,
        artifact_id=ID6_LEGACY,
        record_type="release",
        rel_under_records=f"releases/20261204-artifact-ids-02-{ID6_LEGACY}-v1-9-0.release.md",
        status="shipped",
        extra_fields={"version": "1.9.0"},
    )
    plan_id10 = _write_v2_record(
        ctx,
        artifact_id=ID10_ALT,
        record_type="ipd",
        rel_under_records=f"plans/pending/20261204-artifact-ids-03-{ID10_ALT}-gated-plan.ipd.md",
        status="approved",
        extra_fields={"blocks_release": ID10_PRIMARY},
    )
    plan_id6 = _write_v2_record(
        ctx,
        artifact_id=ID6_ALT,
        record_type="ipd",
        rel_under_records=f"plans/pending/20261204-artifact-ids-04-{ID6_ALT}-legacy-gated.ipd.md",
        status="approved",
        extra_fields={"blocks_release": ID6_LEGACY},
    )

    # _read_release_fields (bullet/YAML text read)
    for valid_id in (ID10_PRIMARY, ID6_LEGACY):
        rf = releases._read_release_fields(
            f"# Release\n\n- Id: {valid_id}\n- Status: planned\n- Version: 2.0.0\n"
        )
        assert rf.id6 == valid_id

    for bad_id in MALFORMED_STORED_IDS:
        if "\n" in bad_id:
            with monkeypatch.context() as mp:
                mp.setattr(
                    artifact_meta,
                    "read_text",
                    lambda *_a, _v=bad_id, **_kw: type(
                        "FakeRead",
                        (),
                        {"fields": {"id": _v, "status": "planned", "version": "2.0.0"}},
                    )(),
                )
                rf_nl = releases._read_release_fields("")
                assert rf_nl.id6 is None, f"expected id6=None for {bad_id!r}"
        else:
            rf_bad = releases._read_release_fields(
                f"# Release\n\n- Id: {bad_id}\n- Status: planned\n- Version: 2.0.0\n"
            )
            assert rf_bad.id6 is None, f"expected id6=None for {bad_id!r}"

    # _release_fields_from_state
    for valid_id in (ID10_PRIMARY, ID6_LEGACY):
        st = type(
            "FakeState",
            (),
            {
                "id6": valid_id,
                "status": "planned",
                "fields": {"version": "2.0.0", "summary": "ok"},
            },
        )()
        assert releases._release_fields_from_state(st).id6 == valid_id

    for bad_id in MALFORMED_STORED_IDS:
        st_bad = type(
            "FakeState",
            (),
            {
                "id6": bad_id,
                "status": "planned",
                "fields": {"version": "2.0.0", "summary": "bad"},
            },
        )()
        rf_state_bad = releases._release_fields_from_state(st_bad)
        assert rf_state_bad.id6 is None, f"expected id6=None for {bad_id!r}"

    # _read_release_state
    st_r10, ev_r10, err_r10 = releases._read_release_state(
        rel_id10, rel_id10.read_text(encoding="utf-8"), repo_root=tmp_path
    )
    assert err_r10 is None and st_r10 is not None and st_r10.id6 == ID10_PRIMARY
    assert ev_r10 is not None

    st_r6, ev_r6, err_r6 = releases._read_release_state(
        rel_id6, rel_id6.read_text(encoding="utf-8"), repo_root=tmp_path
    )
    assert err_r6 is None and st_r6 is not None and st_r6.id6 == ID6_LEGACY
    assert ev_r6 is not None

    for bad_id in MALFORMED_STORED_IDS:
        if "\n" in bad_id:
            with monkeypatch.context() as mp:
                mp.setattr(artifact_meta, "read_mirror_id6", lambda _t, _v=bad_id: _v)
                assert releases._read_release_state(
                    rel_id10, "", repo_root=tmp_path
                ) == (None, None, None)
        else:
            bad_text = f"---\nid: {bad_id}\nstatus: planned\n---\n"
            assert releases._read_release_state(
                rel_id10, bad_text, repo_root=tmp_path
            ) == (None, None, None)

    # _read_artifact_state_for_path
    st_p10, is_log10 = releases._read_artifact_state_for_path(
        plan_id10, plan_id10.read_text(encoding="utf-8"), tmp_path, {}
    )
    assert is_log10 and st_p10 is not None and st_p10.id6 == ID10_ALT

    st_p6, is_log6 = releases._read_artifact_state_for_path(
        plan_id6, plan_id6.read_text(encoding="utf-8"), tmp_path, {}
    )
    assert is_log6 and st_p6 is not None and st_p6.id6 == ID6_ALT

    for bad_id in MALFORMED_STORED_IDS:
        if "\n" in bad_id:
            with monkeypatch.context() as mp:
                mp.setattr(artifact_meta, "read_mirror_id6", lambda _t, _v=bad_id: _v)
                assert releases._read_artifact_state_for_path(
                    plan_id10, "", tmp_path, {}
                ) == (None, False)
        else:
            bad_text = f"---\nid: {bad_id}\nstatus: approved\n---\n"
            assert releases._read_artifact_state_for_path(
                plan_id10, bad_text, tmp_path, {}
            ) == (None, False)

    # resolve_release_outcome: canonical stored IDs resolve; non-canonical stored IDs stay absent.
    out_id10 = releases.resolve_release_outcome(tmp_path, ID10_PRIMARY)
    assert out_id10.outcome == releases.SENTINEL_RESOLVED
    assert out_id10.paths == [rel_id10]

    out_id6 = releases.resolve_release_outcome(tmp_path, ID6_LEGACY)
    assert out_id6.outcome == releases.SENTINEL_RESOLVED
    assert out_id6.paths == [rel_id6]

    for non_canonical in (ID10_COMPACT_UPPER, *MALFORMED_STORED_IDS):
        out_bad = releases.resolve_release_outcome(tmp_path, non_canonical)
        assert out_bad.outcome == releases.SENTINEL_ABSENT, non_canonical
        assert out_bad.paths == []

    # _declared_blocks_release reads companion log for both formats and ignores malformed IDs.
    rel_plan10 = plan_id10.relative_to(tmp_path).as_posix()
    rel_plan6 = plan_id6.relative_to(tmp_path).as_posix()
    assert releases._declared_blocks_release(tmp_path, rel_plan10) == ID10_PRIMARY
    assert releases._declared_blocks_release(tmp_path, rel_plan6) == ID6_LEGACY
    for bad_id in MALFORMED_STORED_IDS:
        with monkeypatch.context() as mp:
            mp.setattr(artifact_meta, "read_mirror_id6", lambda _t, _v=bad_id: _v)
            assert releases._declared_blocks_release(tmp_path, rel_plan10) is None


# ---------------------------------------------------------------------------
# 6. attention (_scan_db_first, _extract_dependency_id6s, _run_with_scan_once)
# ---------------------------------------------------------------------------


def test_attention_scan_db_first_normalizes_compact_selector_to_canonical_id(
    tmp_path: Path,
) -> None:
    ctx = _make_v2_repo(tmp_path)
    _write_v2_record(
        ctx,
        artifact_id=ID10_PRIMARY,
        record_type="ipd",
        rel_under_records=f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-id10-plan.ipd.md",
        status="approved",
    )
    _write_v2_record(
        ctx,
        artifact_id=ID6_LEGACY,
        record_type="ipd",
        rel_under_records=f"plans/pending/20261204-artifact-ids-02-{ID6_LEGACY}-id6-plan.ipd.md",
        status="approved",
    )

    # Supply an empty SQLite TokenResolution so _scan_db_first's own normalize_artifact_id_lookup
    # path is what adds canonical 43bim-tox82 to matched_ids for selector 43BIMTOX82.
    empty_batch = selectors.BatchSelectorResolution(
        record_types=("plans",),
        tokens=(ID10_COMPACT_UPPER,),
        by_token={
            ID10_COMPACT_UPPER: selectors.TokenResolution(
                token=ID10_COMPACT_UPPER,
                rel_paths_by_type={},
                rel_paths=frozenset(),
                matched_ids=frozenset(),
                all_raised=False,
            )
        },
        used_sqlite=True,
    )
    items_id10, drift_id10, _ = attention._scan_db_first(
        tmp_path,
        type_filters={"plans"},
        resolved_selectors=empty_batch,
        selectors_arg=[ID10_COMPACT_UPPER],
    )
    assert drift_id10 == []
    assert [it.id for it in items_id10] == [ID10_PRIMARY]

    # Legacy id6 selector resolves as before.
    legacy_batch = selectors.BatchSelectorResolution(
        record_types=("plans",),
        tokens=(ID6_LEGACY,),
        by_token={
            ID6_LEGACY: selectors.TokenResolution(
                token=ID6_LEGACY,
                rel_paths_by_type={},
                rel_paths=frozenset(),
                matched_ids=frozenset(),
                all_raised=False,
            )
        },
        used_sqlite=True,
    )
    items_id6, _, _ = attention._scan_db_first(
        tmp_path,
        type_filters={"plans"},
        resolved_selectors=legacy_batch,
        selectors_arg=[ID6_LEGACY],
    )
    assert [it.id for it in items_id6] == [ID6_LEGACY]

    # Trailing newline selector must not normalize to 43bim-tox82.
    nl_tok = f"{ID10_PRIMARY}\n"
    nl_batch = selectors.BatchSelectorResolution(
        record_types=("plans",),
        tokens=(nl_tok,),
        by_token={
            nl_tok: selectors.TokenResolution(
                token=nl_tok,
                rel_paths_by_type={},
                rel_paths=frozenset(),
                matched_ids=frozenset(),
                all_raised=False,
            )
        },
        used_sqlite=True,
    )
    items_nl, _, _ = attention._scan_db_first(
        tmp_path,
        type_filters={"plans"},
        resolved_selectors=nl_batch,
        selectors_arg=[nl_tok],
    )
    assert items_nl == []


def test_attention_extract_dependency_id6s_dual_format_and_clustered_gate_ref() -> None:
    def _item(
        *,
        deps: tuple[str, ...] | None = None,
        gate: dict[str, str] | None = None,
    ) -> attention.Item:
        return attention.Item(
            id=ID10_ALT,
            path=f".aw/records/plans/pending/20261204-artifact-ids-02-{ID10_ALT}-child.ipd.md",
            tree="plans",
            native_status="approved",
            attention_class="ready",
            gate=gate,
            last_history_at="2026-12-04",
            item_dependencies=deps,
        )

    # Item-Dependencies + bare gate ref in mixed formats.
    mixed = _item(
        deps=(f"executed:{ID10_PRIMARY}", f"executed:{ID6_LEGACY}"),
        gate={"kind": "plan", "ref": ID10_PRIMARY},
    )
    assert attention._extract_dependency_id6s(mixed) == [ID10_PRIMARY, ID6_LEGACY]

    # Hyphenated clustered filename in gate ref (even with a 6-char set ID "planid") extracts full 43bim-tox82.
    clustered_gate = _item(
        gate={
            "kind": "plan",
            "ref": f".aw/records/plans/pending/20261204-planid-01-{ID10_PRIMARY}-sample-slug.ipd.md",
        }
    )
    assert attention._extract_dependency_id6s(clustered_gate) == [ID10_PRIMARY]

    # Non-clustered filename fallback also extracts full 43bim-tox82 without truncating at the internal hyphen.
    fallback_gate = _item(
        gate={"kind": "plan", "ref": f"custom-{ID10_PRIMARY}-note.md"}
    )
    assert attention._extract_dependency_id6s(fallback_gate) == [ID10_PRIMARY]

    # Malformed stored IDs are rejected in both item_dependencies and gate refs.
    for bad_id in MALFORMED_STORED_IDS:
        bad_item = _item(
            deps=(f"executed:{bad_id}",),
            gate={"kind": "plan", "ref": bad_id},
        )
        deps_bad = attention._extract_dependency_id6s(bad_item)
        assert deps_bad == [], f"expected [] for {bad_id!r}"


def test_attention_run_with_scan_once_passes_dual_format_ids_and_rejects_malformed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _make_v2_repo(tmp_path)

    fake_items = (
        [
            attention.Item(
                id=ID10_PRIMARY,
                path=f".aw/records/backlog/open/20261204-artifact-ids-01-{ID10_PRIMARY}-open-b.backlog.md",
                tree="backlog",
                native_status="open",
                attention_class="ready",
                gate=None,
                last_history_at="2026-12-04",
                blocks_release="next",
            ),
            attention.Item(
                id=ID6_LEGACY,
                path=f".aw/records/backlog/open/20261204-artifact-ids-02-{ID6_LEGACY}-open-leg.backlog.md",
                tree="backlog",
                native_status="open",
                attention_class="ready",
                gate=None,
                last_history_at="2026-12-04",
                blocks_release="next",
            ),
            attention.Item(
                id=ID10_ALT,
                path=f".aw/records/backlog/graduated/20261204-artifact-ids-03-{ID10_ALT}-grad-b.backlog.md",
                tree="backlog",
                native_status="graduated",
                attention_class="active",
                gate=None,
                last_history_at="2026-12-04",
            ),
            attention.Item(
                id=ID6_ALT,
                path=f".aw/records/backlog/graduated/20261204-artifact-ids-04-{ID6_ALT}-grad-leg.backlog.md",
                tree="backlog",
                native_status="graduated",
                attention_class="active",
                gate=None,
                last_history_at="2026-12-04",
            ),
        ]
        + [
            attention.Item(
                id=bad_id,
                path=f".aw/records/backlog/open/20261204-artifact-ids-9{idx}-bad-open.backlog.md",
                tree="backlog",
                native_status="open",
                attention_class="ready",
                gate=None,
                last_history_at="2026-12-04",
                blocks_release="next",
            )
            for idx, bad_id in enumerate(MALFORMED_STORED_IDS)
        ]
        + [
            attention.Item(
                id=bad_id,
                path=f".aw/records/backlog/graduated/20261204-artifact-ids-8{idx}-bad-grad.backlog.md",
                tree="backlog",
                native_status="graduated",
                attention_class="active",
                gate=None,
                last_history_at="2026-12-04",
            )
            for idx, bad_id in enumerate(MALFORMED_STORED_IDS)
        ]
    )

    seen_gate_ids: list[frozenset[str]] = []
    seen_closable_ids: list[frozenset[str]] = []

    monkeypatch.setattr(attention, "scan", lambda *_a, **_kw: (list(fake_items), []))
    monkeypatch.setattr(
        attention,
        "filter_items_by_selectors",
        lambda items, *_a, **_kw: list(items),
    )

    def _fake_release_gate_warnings(_root, *, item_ids=None):
        if item_ids is not None:
            seen_gate_ids.append(frozenset(item_ids))
        return []

    def _fake_graduated_closable_warnings(_root, *, item_ids=None):
        if item_ids is not None:
            seen_closable_ids.append(frozenset(item_ids))
        return []

    monkeypatch.setattr(
        check_engine, "release_gate_warnings", _fake_release_gate_warnings
    )
    monkeypatch.setattr(
        check_engine, "graduated_closable_warnings", _fake_graduated_closable_warnings
    )

    args = argparse.Namespace(
        selectors=["backlog"],
        types=[],
        status=[],
        status_not=[],
        all=True,
        format="text",
        order_by=None,
        long=False,
        details=False,
        no_legend=True,
        runs=False,
        no_color=True,
        color=False,
        agent=False,
        json=False,
        quiet=False,
    )
    ctx = result_types.select_output(args)
    rc = attention._run_with_scan_once(args, tmp_path, False, ctx, set())
    assert rc == 0
    assert seen_gate_ids == [frozenset({ID10_PRIMARY, ID6_LEGACY})]
    assert seen_closable_ids == [frozenset({ID10_ALT, ID6_ALT})]


# ---------------------------------------------------------------------------
# 7. spec_citations (stale_spec_anchors)
# ---------------------------------------------------------------------------


def test_spec_citations_stale_spec_anchors_dual_format_and_ignores_hex(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    specs_dir = tmp_path / ".aw" / "records" / "specs"
    specs_dir.mkdir(parents=True, exist_ok=True)

    spec_body = (
        "# Spec Title\n\n"
        "## 1. Overview\n\n"
        "Intro text.\n\n"
        "## 2. Requirements\n\n"
        "Details here.\n"
    )
    (
        specs_dir / f"20261204-artifact-ids-01-{ID10_PRIMARY}-id10-spec.spec.md"
    ).write_text(
        f"---\nid: {ID10_PRIMARY}\nstatus: approved\n---\n{spec_body}",
        encoding="utf-8",
    )
    (
        specs_dir / f"20261204-artifact-ids-02-{ID6_LEGACY}-legacy-spec.spec.md"
    ).write_text(
        f"---\nid: {ID6_LEGACY}\nstatus: approved\n---\n{spec_body}",
        encoding="utf-8",
    )
    # Malformed spec IDs must not be accepted into spec_map.
    for idx, bad_id in enumerate(b for b in MALFORMED_STORED_IDS if "\n" not in b):
        (specs_dir / f"20261204-artifact-ids-9{idx}-bad-spec.spec.md").write_text(
            f"---\nid: {bad_id}\nstatus: approved\n---\n{spec_body}",
            encoding="utf-8",
        )

    tq = '"' * 3
    src_file = tmp_path / "sample.py"
    src_file.write_text(
        (
            f"{tq}Module citing spec `{ID10_PRIMARY}` section 2 (`:999`) and hex 43badcab82.{tq}\n"
            "\n"
            "def f():\n"
            f"    {tq}Multi-line docstring citing spec {ID10_PRIMARY}.\n"
            "    See section 2 `:995` and hex 43badcab82.\n"
            f"    {tq}\n"
            f'    return "spec {ID10_PRIMARY} section 2 :994"\n'
            "\n"
            f"# Comment citing spec {ID10_PRIMARY} section 2 :998\n"
            f"# Comment citing legacy spec {ID6_LEGACY} section 2 :997\n"
            "# Unbroken hex 43badcab82 is not an artifact ID; valid spec line is below.\n"
            f"# Valid citation for spec {ID10_PRIMARY} section 2 :13\n"
            f"# Malformed spec 03bim-tox82 section 2 :996 must not match\n"
            "HEX_TOKEN = '43badcab82'\n"
        ),
        encoding="utf-8",
    )

    findings = spec_citations.stale_spec_anchors(tmp_path, [src_file])
    found_pairs = [(f.id6, f.offset, f.validity) for f in findings]

    assert (ID10_PRIMARY, 999, "past_eof") in found_pairs
    assert (ID10_PRIMARY, 995, "past_eof") in found_pairs
    assert (ID10_PRIMARY, 994, "past_eof") in found_pairs
    assert (ID10_PRIMARY, 998, "past_eof") in found_pairs
    assert (ID6_LEGACY, 997, "past_eof") in found_pairs
    # Valid anchor on line 13 ("Details here." under "## 2. Requirements") is NOT reported.
    assert all(f.offset != 13 for f in findings)
    # Unbroken 10-character hex string and malformed spec IDs produce no findings.
    assert all(f.id6 not in ("43badcab82", "03bim-tox82") for f in findings)
    assert len(findings) == 5

    # Trailing-newline raw_id from metadata parser is also rejected by is_valid_artifact_id.
    nl_repo = tmp_path / "nl-repo"
    nl_specs = nl_repo / ".aw" / "records" / "specs"
    nl_specs.mkdir(parents=True, exist_ok=True)
    (nl_specs / f"20261204-artifact-ids-01-{ID10_PRIMARY}-nl-spec.spec.md").write_text(
        f"---\nid: {ID10_PRIMARY}\nstatus: approved\n---\n{spec_body}",
        encoding="utf-8",
    )
    nl_src = nl_repo / "sample_nl.py"
    nl_src.write_text(
        f"# Comment citing spec {ID10_PRIMARY} section 2 :999\n",
        encoding="utf-8",
    )
    with monkeypatch.context() as mp:
        mp.setattr(
            artifact_meta,
            "read_text",
            lambda *_a, **_kw: type("FakeRead", (), {"id6": f"{ID10_PRIMARY}\n"})(),
        )
        assert spec_citations.stale_spec_anchors(nl_repo, [nl_src]) == []
