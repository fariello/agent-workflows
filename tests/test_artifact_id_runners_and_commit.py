"""Behavioral core tests for dual-format artifact ID support in runner core, commit identity, and completion.

Covers spec ``76yeh-wib20`` R1, R4.1, R4.2, R4.3, R5.1-R5.3, AC-1, AC-2, and AC-3 across:
- ``agent_workflows.runner_shared`` (E-01: ``ID6_RE`` and host re-exports, ``validate_manifest``,
  ``_read_state_for_path``, ``_plan_record_from_state``, ``validate_questions``,
  ``_highlight_known_id6_contexts``, ``_open_backlog_id6_from_path``, ``_extract_carrier_id6s``,
  ``_build_lane_carrier_index``, ``check_review_lane_artifacts`` backlog fallback, and ``landed_verdict``
  ``YYYYMM`` shard preservation),
- ``agent_workflows.runner_shared`` (E-05: ``expand_selectors``, ``match_spec_selector``,
  ``_describe_unresolved_plan_selector_impl``, and ``run_order_rationale``),
- ``agent_workflows.git_commit_helper`` (E-02: ``agent_commit_identity`` ``AW_ITEM_ID6`` validation), and
- ``agent_workflows.completion`` (E-02: ``plan_id6_candidates``, ``entity_id6_candidates``, and
  ``complete_query``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    artifact_meta,
    completion,
    git_commit_helper,
    runner_shared,
)
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from agent_workflows.render_stream import Palette

pytestmark = pytest.mark.core

ID10_PRIMARY = "43bim-tox82"
ID10_COMPACT_UPPER = "43BIMTOX82"
ID10_COMPACT_LOWER = "43bimtox82"
ID10_ALT = "10pev-diw99"
ID10_BACKLOG = "24gop-rux73"
ID6_LEGACY = "99mu2h"
ID6_SPEC = "sp1234"
ID6_BACKLOG = "bk5678"

_LABELS = runner_shared.OC_HOST_LABELS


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
    body: str = "\n# Sample\n\nBody text.\n",
) -> Path:
    """Write one metadata-v2 record and its companion meta/<id>.jsonl log."""
    records_root = Path(ctx.logical_roots["records"])
    dest = records_root / rel_under_records
    dest.parent.mkdir(parents=True, exist_ok=True)
    fields: dict[str, Any] = {
        "status": status,
        "set": set_id,
        "title": title,
        "short_description": "Sample description",
        "filename_date": "20261204",
        "created_day": "2026-12-04",
        "last_history_day": "2026-12-04",
    }
    if record_type == "ipd":
        fields["order"] = order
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


# --------------------------------------------------------------------------------------
# E-01: runner_shared validation, filename fallbacks, board/carrier/backlog, YYYYMM
# --------------------------------------------------------------------------------------


class TestE01RunnerSharedDualFormat:
    """E-01: dual-format ID6_RE, validators, filename fallbacks, extraction, and YYYYMM shards."""

    @pytest.mark.parametrize(
        "valid_id",
        [ID10_PRIMARY, ID10_ALT, ID6_LEGACY, "000000", "abcdef"],
    )
    def test_id6_re_accepts_canonical_forms_and_reexports_match(
        self, valid_id: str
    ) -> None:
        assert oc_runipd.ID6_RE is runner_shared.ID6_RE
        assert agy_runipd.ID6_RE is runner_shared.ID6_RE
        assert runner_shared.ID6_RE.fullmatch(valid_id) is not None

    @pytest.mark.parametrize(
        "invalid_id",
        [
            "03bim-tox82",  # leading zero (M must be 1-9)
            "43lim-tox82",  # excluded consonant 'l'
            "43bim-tox02",  # trailing M digit cannot be 0
            "43BIM-TOX82",  # uppercase ASCII
            "43bimtox82",  # compact without hyphen
            "abc123\n",  # trailing newline
            f"{ID10_PRIMARY}\n",  # trailing newline on id10
            "\uff143bim-tox82",  # fullwidth digit
            "43bim\u2010tox82",  # non-ASCII hyphen
        ],
    )
    def test_id6_re_rejects_malformed_and_trailing_newline(
        self, invalid_id: str
    ) -> None:
        assert runner_shared.ID6_RE.fullmatch(invalid_id) is None
        assert runner_shared.ID6_RE.match(invalid_id) is None

    def test_validate_manifest_accepts_dual_format_and_rejects_malformed(self) -> None:
        manifest = {
            "schema_version": runner_shared.SCHEMA_VERSION,
            "plans": {
                ID6_LEGACY: {
                    "file": f".aw/records/plans/pending/20261204-artifact-ids-01-{ID6_LEGACY}-legacy.ipd.md",
                    "set": "artifact-ids",
                    "dependencies": [],
                },
                ID10_PRIMARY: {
                    "file": f".aw/records/plans/pending/20261204-artifact-ids-02-{ID10_PRIMARY}-dual.ipd.md",
                    "set": "artifact-ids",
                    "dependencies": [f"executed:{ID6_LEGACY}", ID6_LEGACY],
                },
            },
            "sets": {
                "artifact-ids": {"order": [ID6_LEGACY, ID10_PRIMARY]},
            },
        }
        runner_shared.validate_manifest(
            manifest,
            parse_dependency_token=runner_shared.parse_dependency_token,
        )

        for bad_key in ("03bim-tox82", "43BIM-TOX82", f"{ID10_PRIMARY}\n", "abc123\n"):
            bad_manifest = {
                "schema_version": runner_shared.SCHEMA_VERSION,
                "plans": {
                    bad_key: {
                        "file": ".aw/records/plans/pending/bad.ipd.md",
                        "set": "artifact-ids",
                        "dependencies": [],
                    }
                },
                "sets": {"artifact-ids": {"order": [bad_key]}},
            }
            with pytest.raises(runner_shared.DriverError, match="Invalid id6"):
                runner_shared.validate_manifest(
                    bad_manifest,
                    parse_dependency_token=runner_shared.parse_dependency_token,
                )

    def test_plan_record_from_state_preserves_hyphenated_id10_from_filename(
        self, tmp_path: Path
    ) -> None:
        plans_dir = tmp_path / ".aw" / "records" / "plans" / "pending"
        plans_dir.mkdir(parents=True, exist_ok=True)
        body = "# IPD: Sample\n\nBody text without front matter.\n"

        clustered = (
            plans_dir / f"20261204-artifact-ids-01-{ID10_PRIMARY}-sample-slug.ipd.md"
        )
        clustered.write_text(body, encoding="utf-8")
        empty_state = artifact_meta.read_text(body, record_type="ipd")
        rec_clustered = runner_shared._plan_record_from_state(
            empty_state, clustered, tmp_path, raw_text=body
        )
        assert rec_clustered.id6 == ID10_PRIMARY
        assert rec_clustered.setid == "artifact-ids"
        assert rec_clustered.order == 1

        # Non-clustered filename where identity_parts returns None must fall back to
        # iter_artifact_ids_in_text instead of splitting on '-'.
        unclustered = plans_dir / f"draft-{ID10_PRIMARY}-notes.ipd.md"
        unclustered.write_text(body, encoding="utf-8")
        rec_unclustered = runner_shared._plan_record_from_state(
            empty_state, unclustered, tmp_path, raw_text=body
        )
        assert rec_unclustered.id6 == ID10_PRIMARY

    def test_read_state_for_path_resolves_id10_log_for_clustered_and_unclustered_names(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        rel_clustered = (
            f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-sample.ipd.md"
        )
        p_clustered = _write_v2_record(
            ctx,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            rel_under_records=rel_clustered,
            status="approved",
        )
        st, _ = runner_shared._read_state_for_path(
            tmp_path, p_clustered, record_type="ipd"
        )
        assert st is not None
        assert st.id6 == ID10_PRIMARY
        assert st.status == "approved"

        rel_unclustered = f"plans/pending/custom-{ID10_ALT}-notes.ipd.md"
        p_unclustered = _write_v2_record(
            ctx,
            artifact_id=ID10_ALT,
            record_type="ipd",
            rel_under_records=rel_unclustered,
            status="to-review",
        )
        st_alt, _ = runner_shared._read_state_for_path(
            tmp_path, p_unclustered, record_type="ipd"
        )
        assert st_alt is not None
        assert st_alt.id6 == ID10_ALT
        assert st_alt.status == "to-review"

    def test_validate_questions_accepts_id10_and_legacy_and_rejects_malformed(
        self,
    ) -> None:
        base_v2_q: dict[str, Any] = {
            "schema": "aw.question/v2",
            "qid": "q-scope",
            "set_id": "artifact-ids",
            "question_kind": "free_text",
            "subject_and_purpose": "Should this runner accept dual-format IDs?",
            "blocking": True,
            "evidence": ["spec 76yeh-wib20 AC-1"],
            "options": [],
            "recommendation": None,
            "recommendation_strength": "none",
            "recommendation_absence_reason": "Operator preference on dual-format handling.",
            "uncertainty": None,
        }
        v_id10 = runner_shared.validate_questions(
            {"questions": [dict(base_v2_q, artifact_id=ID10_PRIMARY)]},
            item_id6=ID10_PRIMARY,
        )
        assert not v_id10.is_malformed
        assert len(v_id10.questions) == 1
        assert v_id10.questions[0]["artifact_id"] == ID10_PRIMARY

        v_legacy = runner_shared.validate_questions(
            {"questions": [dict(base_v2_q, artifact_id=ID6_LEGACY)]},
            item_id6=ID6_LEGACY,
        )
        assert not v_legacy.is_malformed
        assert len(v_legacy.questions) == 1
        assert v_legacy.questions[0]["artifact_id"] == ID6_LEGACY

        # Legacy v1 shape with dual-format artifact_id6 also normalizes cleanly
        base_v1_q = {
            "question_id": "q-scope",
            "text": "Should this runner accept dual-format IDs?",
            "gates_verdict": True,
            "evidence": ["spec 76yeh-wib20 AC-1"],
        }
        v_v1_id10 = runner_shared.validate_questions(
            {"questions": [dict(base_v1_q, artifact_id6=ID10_PRIMARY)]},
            item_id6=ID10_PRIMARY,
        )
        assert not v_v1_id10.is_malformed
        assert v_v1_id10.questions[0]["artifact_id"] == ID10_PRIMARY

        for bad_id in ("03bim-tox82", "43BIM-TOX82", f"{ID10_PRIMARY}\n", "not_valid"):
            v_bad = runner_shared.validate_questions(
                {"questions": [dict(base_v2_q, artifact_id=bad_id)]},
                item_id6=ID10_PRIMARY,
            )
            assert v_bad.is_malformed
            assert "artifact_id" in v_bad.violations[0]
            assert "valid canonical artifact ID" in v_bad.violations[0]
            assert "must be a valid 6-char id6" not in v_bad.violations[0]

    def test_highlight_known_id6_contexts_highlights_full_id10_and_legacy(self) -> None:
        pal = Palette(enabled=True)
        styled_id10 = pal(ID10_PRIMARY, "bold", "yellow")
        styled_id6 = pal(ID6_LEGACY, "bold", "yellow")

        text = (
            f"Check aw/lane/{ID10_PRIMARY}, plan {ID10_PRIMARY}, "
            f"backlog {ID6_LEGACY}, and ignore plan {ID10_PRIMARY}0."
        )
        out = runner_shared._highlight_known_id6_contexts(text, pal)
        assert f"aw/lane/{styled_id10}" in out
        assert f"plan {styled_id10}" in out
        assert f"backlog {styled_id6}" in out
        # Adjacent word char ('0') must not be partially highlighted.
        assert f"plan {ID10_PRIMARY}0." in out

    def test_open_backlog_id6_from_path_supports_id10_and_legacy(
        self, tmp_path: Path
    ) -> None:
        id10_rel = f".aw/records/backlog/open/20261204-artifact-ids-01-{ID10_PRIMARY}-sample.backlog.md"
        id10_3digit = f".aw/records/backlog/open/20261204-artifact-ids-100-{ID10_ALT}-three-digit.backlog.md"
        legacy_rel = f".aw/records/backlog/open/20261204-artifact-ids-02-{ID6_LEGACY}-legacy.backlog.md"
        closed_rel = f".aw/records/backlog/done/20261204-artifact-ids-03-{ID10_PRIMARY}-done.backlog.md"

        assert runner_shared._open_backlog_id6_from_path(tmp_path, id10_rel) == (
            ID10_PRIMARY
        )
        assert runner_shared._open_backlog_id6_from_path(tmp_path, id10_3digit) == (
            ID10_ALT
        )
        assert runner_shared._open_backlog_id6_from_path(tmp_path, legacy_rel) == (
            ID6_LEGACY
        )
        assert runner_shared._open_backlog_id6_from_path(tmp_path, closed_rel) is None

    def test_extract_carrier_id6s_handles_bare_clustered_and_fallback_id10(
        self,
    ) -> None:
        reason = (
            f"IPD carrier(s) not executed: {ID10_PRIMARY}, "
            f".aw/records/plans/pending/20261204-artifact-ids-01-{ID10_ALT}-slug.ipd.md, "
            f"custom-03-{ID10_BACKLOG}-fallback.md, {ID6_LEGACY}; retry later"
        )
        assert runner_shared._extract_carrier_id6s(reason) == [
            ID10_PRIMARY,
            ID10_ALT,
            ID10_BACKLOG,
            ID6_LEGACY,
        ]

    def test_build_lane_carrier_index_includes_staged_id10_backlog_item(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        wt = tmp_path / "wt"
        _make_v2_repo(repo)
        wt_ctx = _make_v2_repo(wt)
        _write_v2_record(
            wt_ctx,
            artifact_id=ID10_PRIMARY,
            record_type="backlog",
            rel_under_records=(
                f"backlog/open/20261204-artifact-ids-01-{ID10_PRIMARY}-carrier.backlog.md"
            ),
            status="open",
        )
        idx = runner_shared._build_lane_carrier_index(repo, wt)
        assert ID10_PRIMARY in idx
        assert idx[ID10_PRIMARY][0][0] == "backlog"
        assert idx[ID10_PRIMARY][0][1] == "open"

    def test_check_review_lane_artifacts_backlog_fallback_preserves_id10(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        # Graduated backlog file with no front-matter id6: check_review_lane_artifacts
        # must recover the full id10 from the filename via identity_parts instead of
        # truncating stem[:6].
        backlog_rel = (
            f".aw/records/backlog/graduated/"
            f"20261204-artifact-ids-01-{ID10_PRIMARY}-sample.backlog.md"
        )
        backlog_path = tmp_path / backlog_rel
        backlog_path.parent.mkdir(parents=True, exist_ok=True)
        backlog_path.write_text(
            "# Graduated backlog without front matter\n", encoding="utf-8"
        )

        handle = type("Handle", (), {"path": str(tmp_path), "branch": None})()
        ok_before, detail_before = runner_shared.check_review_lane_artifacts(
            tmp_path, handle, [backlog_rel]
        )
        assert not ok_before
        assert ID10_PRIMARY in detail_before

        # Add a matching plan linked via from_backlog=ID10_PRIMARY so handoff succeeds
        # only when the full id10 (not stem[:6]) is passed to evaluate_handoff_ready.
        plan_rel = f"plans/pending/20261204-artifact-ids-01-{ID10_ALT}-linked.ipd.md"
        plan_fields: dict[str, Any] = {
            "status": "to-review",
            "set": "artifact-ids",
            "order": 1,
            "author": "pytest",
            "title": "Linked plan",
            "short_description": "Linked plan description",
            "filename_date": "20261204",
            "created_day": "2026-12-04",
            "last_history_day": "2026-12-04",
            "from_backlog": ID10_PRIMARY,
            "plan_role": "child",
            "scope_paths": ["agent_workflows/runner_shared.py"],
            "highest_e_allocated": "01",
            "item_dependencies": "none",
        }
        plan_body = (
            "\n# IPD: Linked plan\n\n"
            "## Concern\n\nConcern.\n\n"
            "## Scope\n\nScope.\n\n"
            "## Goal\n\nGoal.\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            "- [ ] E-01 Do work.\n"
            "  - Depends on: none\n"
            "  - Expected outcome: done.\n"
            "  - Execution state: pending\n\n"
            "## Project conventions discovered (Step 0)\n\n- None.\n\n"
            "## Findings\n\n- None.\n\n"
            "## Proposed changes (ordered, validatable)\n\n1. Do work.\n\n"
            "## Deferred / out of scope (with reason)\n\nNone.\n\n"
            "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
            "## Required tests / validation\n\n- pytest.\n\n"
            "## Spec / documentation sync\n\n- None.\n\n"
            "## Open questions\n\nNone blocking.\n\n"
            "## Validation and cross-check (verify before reporting done)\n\n"
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: paste output.\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n\n"
            "## Approval and execution gate\n\n- Size assessment: standard\n"
        )
        res = artifact_meta.create(
            ID10_ALT,
            "ipd",
            plan_fields,
            plan_body,
            destination=Path(ctx.logical_roots["records"]) / plan_rel,
            dry_run=False,
            project_context=ctx,
            actor={"tool": "pytest"},
        )
        assert res.get("committed"), res

        ok_after, detail_after = runner_shared.check_review_lane_artifacts(
            tmp_path, handle, [backlog_rel]
        )
        assert ok_after, detail_after

    def test_landed_verdict_preserves_yyyymm_shard_handling(self) -> None:
        shard_id10 = Path(
            f".aw/records/plans/executed/202612/20261204-artifact-ids-01-{ID10_PRIMARY}-sample.ipd.md"
        )
        shard_dir = Path(".aw/records/plans/executed/202612")
        shard_str = f".aw/records/plans/executed/202612/20261204-artifact-ids-01-{ID6_LEGACY}-sample.ipd.md"
        pending_id10 = Path(
            f".aw/records/plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-sample.ipd.md"
        )

        assert runner_shared.landed_verdict(shard_id10) == runner_shared.LANDED_YES
        assert runner_shared.landed_verdict(shard_dir) == runner_shared.LANDED_YES
        assert runner_shared.landed_verdict(shard_str) == runner_shared.LANDED_YES
        assert runner_shared.landed_verdict(pending_id10) == runner_shared.LANDED_NO


# --------------------------------------------------------------------------------------
# E-05: runner_shared selector dispatch normalization
# --------------------------------------------------------------------------------------


class TestE05RunnerSharedSelectors:
    """E-05: normalized explicit ID selector dispatch and run_order_rationale."""

    @staticmethod
    def _sample_manifest() -> dict[str, Any]:
        return {
            "schema_version": runner_shared.SCHEMA_VERSION,
            "plans": {
                ID10_PRIMARY: {
                    "set": "artifact-ids",
                    "file": f".aw/records/plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-dual.ipd.md",
                    "status": "approved",
                    "order": 1,
                    "dependencies": [],
                },
                ID6_LEGACY: {
                    "set": "artifact-ids",
                    "file": f".aw/records/plans/pending/20261204-artifact-ids-02-{ID6_LEGACY}-legacy.ipd.md",
                    "status": "approved",
                    "order": 2,
                    "dependencies": [],
                },
            },
            "sets": {
                "artifact-ids": {"order": [ID10_PRIMARY, ID6_LEGACY]},
            },
        }

    @pytest.mark.parametrize(
        "selector_token",
        [
            ID10_PRIMARY,
            ID10_COMPACT_UPPER,
            ID10_COMPACT_LOWER,
            f" {ID10_COMPACT_UPPER}\t",
        ],
    )
    def test_expand_selectors_normalizes_id10_plan_selectors_to_canonical(
        self, tmp_path: Path, selector_token: str
    ) -> None:
        manifest = self._sample_manifest()
        result = runner_shared.expand_selectors(
            manifest, [selector_token], repo=tmp_path, labels=_LABELS
        )
        assert result == [ID10_PRIMARY]

    def test_expand_selectors_legacy_and_set_selectors_unchanged(
        self, tmp_path: Path
    ) -> None:
        manifest = self._sample_manifest()
        assert runner_shared.expand_selectors(
            manifest, [ID6_LEGACY], repo=tmp_path, labels=_LABELS
        ) == [ID6_LEGACY]
        assert runner_shared.expand_selectors(
            manifest, [ID6_LEGACY.upper()], repo=tmp_path, labels=_LABELS
        ) == [ID6_LEGACY]
        assert runner_shared.expand_selectors(
            manifest, ["artifact-ids"], repo=tmp_path, labels=_LABELS
        ) == [ID10_PRIMARY, ID6_LEGACY]
        assert runner_shared.expand_selectors(
            manifest, ["artifact-i"], repo=tmp_path, labels=_LABELS
        ) == [ID10_PRIMARY, ID6_LEGACY]

    def test_expand_selectors_resolves_compact_spec_and_backlog_ids(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        _write_v2_record(
            ctx,
            artifact_id=ID10_ALT,
            record_type="spec",
            rel_under_records=(
                f"specs/approved/20261204-artifact-ids-01-{ID10_ALT}-dual-spec.spec.md"
            ),
            status="approved",
        )
        _write_v2_record(
            ctx,
            artifact_id=ID10_BACKLOG,
            record_type="backlog",
            rel_under_records=(
                f"backlog/open/20261204-artifact-ids-01-{ID10_BACKLOG}-dual-backlog.backlog.md"
            ),
            status="open",
        )
        manifest = self._sample_manifest()
        assert runner_shared.expand_selectors(
            manifest, ["10PEVDIW99"], repo=tmp_path, labels=_LABELS
        ) == [ID10_ALT]
        assert ID10_ALT in manifest.get("specs", {})

        assert runner_shared.expand_selectors(
            manifest, ["24GOPRUX73"], repo=tmp_path, labels=_LABELS
        ) == [ID10_BACKLOG]
        assert ID10_BACKLOG in manifest.get("backlog", {})

    def test_match_spec_selector_normalizes_and_rejects_malformed(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        _write_v2_record(
            ctx,
            artifact_id=ID10_ALT,
            record_type="spec",
            rel_under_records=(
                f"specs/approved/20261204-artifact-ids-01-{ID10_ALT}-dual-spec.spec.md"
            ),
            status="approved",
        )
        for token in (ID10_ALT, "10PEVDIW99", "10pevdiw99", " 10PEVDIW99\t"):
            matched = runner_shared.match_spec_selector(tmp_path, token, {})
            assert matched is not None
            assert matched.id6 == ID10_ALT

        assert runner_shared.match_spec_selector(tmp_path, f"{ID10_ALT}\n", {}) is None
        assert runner_shared.match_spec_selector(tmp_path, "10pe-vdiw99", {}) is None

    def test_describe_unresolved_plan_selector_uses_normalized_id(
        self, tmp_path: Path
    ) -> None:
        _make_v2_repo(tmp_path)
        msg = runner_shared._describe_unresolved_plan_selector_impl(
            tmp_path, ID10_COMPACT_UPPER
        )
        assert (
            msg
            == f"No IPD plan found with id6 '{ID10_PRIMARY}' under .aw/records/plans/."
        )

    def test_run_order_rationale_reports_typed_for_compact_id10_selectors(self) -> None:
        queue = [
            {
                "id6": ID10_PRIMARY,
                "position": 1,
                "setid": "artifact-ids",
                "order": 1,
                "dependencies": [],
            },
            {
                "id6": ID6_LEGACY,
                "position": 2,
                "setid": "artifact-ids",
                "order": 2,
                "dependencies": [],
            },
        ]
        typed = runner_shared.run_order_rationale(
            queue, [ID10_COMPACT_UPPER, ID6_LEGACY]
        )
        assert typed["request_kind"] == "typed"
        assert typed["requested"] == [ID10_PRIMARY, ID6_LEGACY]

        expanded = runner_shared.run_order_rationale(queue, ["artifact-ids"])
        assert expanded["request_kind"] == "expanded"


# --------------------------------------------------------------------------------------
# E-02: git_commit_helper.agent_commit_identity and completion
# --------------------------------------------------------------------------------------


class TestE02CommitIdentityAndCompletion:
    """E-02: AW_ITEM_ID6 trailer validation and dual-format tab completion."""

    @staticmethod
    def _base_env(item_id6: str) -> dict[str, str]:
        return {
            "GIT_AUTHOR_NAME": "Jane Dev",
            "GIT_AUTHOR_EMAIL": "jane@example.com",
            git_commit_helper.ITEM_ID6_ENV: item_id6,
        }

    @pytest.mark.parametrize(
        ("env_value", "expected_trailer"),
        [
            (ID10_PRIMARY, f"AW-Item: {ID10_PRIMARY}"),
            (f"{ID10_PRIMARY}\n", f"AW-Item: {ID10_PRIMARY}"),
            (ID6_LEGACY, f"AW-Item: {ID6_LEGACY}"),
        ],
    )
    def test_agent_commit_identity_emits_aw_item_for_canonical_and_stripped_newline(
        self, tmp_path: Path, env_value: str, expected_trailer: str
    ) -> None:
        ident = git_commit_helper.agent_commit_identity(
            tmp_path, base_env=self._base_env(env_value)
        )
        assert expected_trailer in ident.trailers

    @pytest.mark.parametrize(
        "bad_env_value",
        [
            "43BIM-TOX82",  # uppercase
            "43bimtox82",  # compact without hyphen
            "43bim-\ntox82",  # internally malformed newline
            "03bim-tox82",  # leading zero
            "\uff143bim-tox82",  # non-ASCII digit
        ],
    )
    def test_agent_commit_identity_omits_aw_item_for_invalid_env_values(
        self, tmp_path: Path, bad_env_value: str
    ) -> None:
        ident = git_commit_helper.agent_commit_identity(
            tmp_path, base_env=self._base_env(bad_env_value)
        )
        assert not any(t.startswith("AW-Item:") for t in ident.trailers)

    def test_completion_returns_and_prefix_matches_id10_and_legacy_handles(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        _write_v2_record(
            ctx,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            rel_under_records=(
                f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-dual.ipd.md"
            ),
            status="approved",
        )
        _write_v2_record(
            ctx,
            artifact_id=ID6_LEGACY,
            record_type="ipd",
            rel_under_records=(
                f"plans/pending/20261204-artifact-ids-02-{ID6_LEGACY}-legacy.ipd.md"
            ),
            status="approved",
        )
        _write_v2_record(
            ctx,
            artifact_id=ID10_ALT,
            record_type="spec",
            rel_under_records=(
                f"specs/approved/20261204-artifact-ids-01-{ID10_ALT}-dual-spec.spec.md"
            ),
            status="approved",
        )
        _write_v2_record(
            ctx,
            artifact_id=ID6_SPEC,
            record_type="spec",
            rel_under_records=(
                f"specs/approved/20261204-artifact-ids-02-{ID6_SPEC}-legacy-spec.spec.md"
            ),
            status="approved",
        )
        _write_v2_record(
            ctx,
            artifact_id=ID10_BACKLOG,
            record_type="backlog",
            rel_under_records=(
                f"backlog/open/20261204-artifact-ids-01-{ID10_BACKLOG}-dual-backlog.backlog.md"
            ),
            status="open",
        )
        _write_v2_record(
            ctx,
            artifact_id=ID6_BACKLOG,
            record_type="backlog",
            rel_under_records=(
                f"backlog/open/20261204-artifact-ids-02-{ID6_BACKLOG}-legacy-backlog.backlog.md"
            ),
            status="open",
        )

        plan_cands = completion.plan_id6_candidates(tmp_path)
        assert ID10_PRIMARY in plan_cands
        assert ID6_LEGACY in plan_cands

        spec_cands = completion.entity_id6_candidates("specs", tmp_path)
        assert ID10_ALT in spec_cands
        assert ID6_SPEC in spec_cands

        backlog_cands = completion.entity_id6_candidates("backlog", tmp_path)
        assert ID10_BACKLOG in backlog_cands
        assert ID6_BACKLOG in backlog_cands

        assert completion.complete_query(
            ["aw", "ipd", "lint", "43bi"], 3, repo_root=tmp_path
        ) == [ID10_PRIMARY]
        assert completion.complete_query(
            ["aw", "ipd", "lint", "99mu"], 3, repo_root=tmp_path
        ) == [ID6_LEGACY]
        assert completion.complete_query(
            ["aw", "specs", "check", "10pe"], 3, repo_root=tmp_path
        ) == [ID10_ALT]
        assert completion.complete_query(
            ["aw", "specs", "check", "sp12"], 3, repo_root=tmp_path
        ) == [ID6_SPEC]
        assert completion.complete_query(
            ["aw", "backlog", "check", "24go"], 3, repo_root=tmp_path
        ) == [ID10_BACKLOG]
        assert completion.complete_query(
            ["aw", "backlog", "check", "bk56"], 3, repo_root=tmp_path
        ) == [ID6_BACKLOG]
