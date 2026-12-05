"""Behavioral core tests for dual-format artifact ID support in runner companions, question inbox, and partition.

Covers spec ``2aqq1c`` R1, R4.1, R4.3, R5.1-R5.3, AC-1, and AC-2 across:
- ``agent_workflows.work_cmd`` (E-01: ``_plan_id6_from_state``, ``_read_plan_state``,
  ``_trailers_from_args`` strict canonical ``AW_ITEM_ID6`` handling, and
  ``_default_commit_message``),
- ``agent_workflows.agy_run`` (E-01: ``_is_id6``, ``resolve_ipd``, ``resolve_spec``,
  and ``stable_id_from_filename``),
- ``agent_workflows.partition`` (E-01: ``_read_plan_state``),
- ``agent_workflows.review_sequence`` (E-02: ``check_S5`` clustered and non-clustered
  plan-ID extraction), and
- ``agent_workflows.question_inbox`` (E-02: ``QID_PATTERN``, ``QID_RE``,
  ``is_valid_qid``, ``resolve_question_path``, ``write_question``, and ``write_answer``).
"""

from __future__ import annotations

import argparse
import io
import json
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from agent_workflows import (
    agy_run,
    artifact_meta,
    check_engine,
    git_commit_helper,
    partition,
    question_inbox,
    review_sequence,
    work_cmd,
)

pytestmark = pytest.mark.core

ID10_PRIMARY = "43bim-tox82"
ID10_COMPACT_UPPER = "43BIMTOX82"
ID10_PADDED = " 43bim-tox82\t"
ID10_ALT = "10pev-diw99"
ID6_LEGACY = "99mu2h"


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
    order: int = 11,
    title: str = "Sample record",
    body: str = "\n# IPD: Sample record\n\nBody text.\n",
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
# E-01: work_cmd, agy_run, and partition dual-format support
# --------------------------------------------------------------------------------------


class TestE01WorkCmdDualFormat:
    """E-01: work_cmd state reading, AW_ITEM_ID6 trailers, and default commit messages."""

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID10_ALT, ID6_LEGACY])
    def test_plan_id6_from_state_accepts_canonical_ids(self, artifact_id: str) -> None:
        st_primary = SimpleNamespace(id_derived=False, id6=artifact_id, loose_id=None)
        assert work_cmd._plan_id6_from_state(st_primary) == artifact_id

        st_loose = SimpleNamespace(
            id_derived=True, id6=artifact_id, loose_id=artifact_id
        )
        assert work_cmd._plan_id6_from_state(st_loose) == artifact_id

    @pytest.mark.parametrize(
        "bad_id",
        [
            "03bim-tox82",
            "43lim-tox82",
            "43BIM-TOX82",
            "43bimtox82",
            f"{ID10_PRIMARY}\n",
            "../43bim-tox82",
            "43bim-tox\u0668\u0662",
        ],
    )
    def test_plan_id6_from_state_rejects_noncanonical_ids(self, bad_id: str) -> None:
        st = SimpleNamespace(id_derived=False, id6=bad_id, loose_id=bad_id)
        assert work_cmd._plan_id6_from_state(st) is None

    def test_read_plan_state_loads_id10_and_id6_metadata_logs(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        p_id10 = _write_v2_record(
            ctx,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            rel_under_records=(
                f"plans/pending/20261204-artifact-ids-11-{ID10_PRIMARY}-sample.ipd.md"
            ),
            status="approved",
            title="Dual-format companion work",
        )
        p_id6 = _write_v2_record(
            ctx,
            artifact_id=ID6_LEGACY,
            record_type="ipd",
            rel_under_records=(
                f"plans/pending/20261204-artifact-ids-11-{ID6_LEGACY}-legacy.ipd.md"
            ),
            status="approved",
            title="Legacy companion work",
        )

        st10 = work_cmd._read_plan_state(tmp_path, p_id10)
        assert st10.id6 == ID10_PRIMARY
        assert st10.status == "approved"
        assert st10.title == "Dual-format companion work"

        st6 = work_cmd._read_plan_state(tmp_path, p_id6)
        assert st6.id6 == ID6_LEGACY
        assert st6.status == "approved"
        assert st6.title == "Legacy companion work"

    @pytest.mark.parametrize("artifact_id", [ID10_PRIMARY, ID6_LEGACY])
    def test_trailers_from_args_accepts_canonical_item_env(
        self, monkeypatch: pytest.MonkeyPatch, artifact_id: str
    ) -> None:
        monkeypatch.delenv(git_commit_helper.RUN_ID_ENV, raising=False)
        monkeypatch.setenv(git_commit_helper.ITEM_ID6_ENV, artifact_id)
        args = argparse.Namespace(trailers=None, run_id=None, item_id6=None)

        err = io.StringIO()
        with redirect_stderr(err):
            trailers = work_cmd._trailers_from_args(args)

        assert trailers == [f"AW-Item: {artifact_id}"]
        assert err.getvalue() == ""

    @pytest.mark.parametrize(
        "malformed_id",
        [
            "43BIM-TOX82",
            "43bimtox82",
            f"{ID10_PRIMARY}\n",
            f" {ID10_PRIMARY} ",
            "03bim-tox82",
            "43lim-tox82",
            "43bim-tox\u0668\u0662",
        ],
    )
    def test_trailers_from_args_warns_and_omits_noncanonical_item_env(
        self, monkeypatch: pytest.MonkeyPatch, malformed_id: str
    ) -> None:
        monkeypatch.delenv(git_commit_helper.RUN_ID_ENV, raising=False)
        monkeypatch.setenv(git_commit_helper.ITEM_ID6_ENV, malformed_id)
        args = argparse.Namespace(trailers=None, run_id=None, item_id6=None)

        err = io.StringIO()
        with redirect_stderr(err):
            trailers = work_cmd._trailers_from_args(args)

        assert trailers == []
        assert f"ignoring malformed {git_commit_helper.ITEM_ID6_ENV}" in err.getvalue()

    def test_default_commit_message_supports_id10_and_id6(self) -> None:
        plan_rel_10 = f".aw/records/plans/pending/20261204-artifact-ids-11-{ID10_PRIMARY}-sample-slug.ipd.md"
        plan_text_10 = (
            f"---\nid: {ID10_PRIMARY}\nstatus: approved\n---\n"
            "# IPD: Companion dual-format support\n"
        )
        assert (
            work_cmd._default_commit_message(plan_text_10, plan_rel_10)
            == f"work({ID10_PRIMARY}): Companion dual-format support"
        )

        # Filename prefix fallback when plan text omits mirror id and title.
        assert (
            work_cmd._default_commit_message(
                "Body without mirror or heading\n", plan_rel_10
            )
            == f"work({ID10_PRIMARY}): sample-slug"
        )

        plan_rel_6 = f".aw/records/plans/pending/20261204-artifact-ids-11-{ID6_LEGACY}-legacy-slug.ipd.md"
        plan_text_6 = (
            f"---\nid: {ID6_LEGACY}\nstatus: approved\n---\n"
            "# IPD: Legacy companion support\n"
        )
        assert (
            work_cmd._default_commit_message(plan_text_6, plan_rel_6)
            == f"work({ID6_LEGACY}): Legacy companion support"
        )

        # Non-clustered file without valid id falls back to repo-relative path.
        assert (
            work_cmd._default_commit_message(
                "---\nid: 03bim-tox82\nstatus: approved\n---\n",
                "draft-unclustered.ipd.md",
            )
            == "work: draft-unclustered.ipd.md"
        )


class TestE01AgyRunDualFormat:
    """E-01: agy_run _is_id6, resolve_ipd, resolve_spec, and stable_id_from_filename."""

    @pytest.mark.parametrize("valid_id", [ID10_PRIMARY, ID10_ALT, ID6_LEGACY])
    def test_is_id6_accepts_canonical_forms(self, valid_id: str) -> None:
        assert agy_run._is_id6(valid_id) is True

    @pytest.mark.parametrize(
        "invalid_id",
        [
            "03bim-tox82",
            "43lim-tox82",
            "43BIM-TOX82",
            "43bimtox82",
            ID10_PADDED,
            f"{ID10_PRIMARY}\n",
            "43bim-tox\u0668\u0662",
            "ab123",
            "ab12345",
        ],
    )
    def test_is_id6_rejects_noncanonical_forms(self, invalid_id: str) -> None:
        assert agy_run._is_id6(invalid_id) is False

    def test_resolve_ipd_supports_canonical_compact_padded_and_legacy_lookups(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        p_id10 = _write_v2_record(
            ctx,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            rel_under_records=(
                f"plans/pending/20261204-artifact-ids-11-{ID10_PRIMARY}-sample.ipd.md"
            ),
            status="approved",
        ).resolve()
        p_id6 = _write_v2_record(
            ctx,
            artifact_id=ID6_LEGACY,
            record_type="ipd",
            rel_under_records=(
                f"plans/pending/20261204-artifact-ids-11-{ID6_LEGACY}-legacy.ipd.md"
            ),
            status="approved",
        ).resolve()

        assert agy_run.resolve_ipd(tmp_path, ID10_PRIMARY, ("pending",)) == p_id10
        assert agy_run.resolve_ipd(tmp_path, ID10_COMPACT_UPPER, ("pending",)) == p_id10
        assert agy_run.resolve_ipd(tmp_path, ID10_PADDED, ("pending",)) == p_id10
        assert agy_run.resolve_ipd(tmp_path, p_id10.name, ("pending",)) == p_id10
        assert agy_run.resolve_ipd(tmp_path, ID6_LEGACY, ("pending",)) == p_id6

        for bad_selector in (
            "03bim-tox82",
            "43lim-tox82",
            f"{ID10_PRIMARY}\n",
            f"../{ID10_PRIMARY}",
        ):
            with pytest.raises(agy_run.ScriptError):
                agy_run.resolve_ipd(tmp_path, bad_selector, ("pending",))

    def test_resolve_spec_supports_canonical_compact_padded_legacy_and_substrings(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        s_id10 = _write_v2_record(
            ctx,
            artifact_id=ID10_PRIMARY,
            record_type="spec",
            rel_under_records=(
                f"specs/approved/20261204-artifact-ids-01-{ID10_PRIMARY}-runner-companions.spec.md"
            ),
            status="approved",
            body="\n# Spec: Runner companions\n",
        ).resolve()
        s_id6 = _write_v2_record(
            ctx,
            artifact_id=ID6_LEGACY,
            record_type="spec",
            rel_under_records=(
                f"specs/approved/20261204-legacy-01-{ID6_LEGACY}-classic-spec.spec.md"
            ),
            status="approved",
            body="\n# Spec: Classic spec\n",
        ).resolve()

        assert agy_run.resolve_spec(tmp_path, ID10_PRIMARY) == s_id10
        assert agy_run.resolve_spec(tmp_path, ID10_COMPACT_UPPER) == s_id10
        assert agy_run.resolve_spec(tmp_path, ID10_PADDED) == s_id10
        assert agy_run.resolve_spec(tmp_path, ID6_LEGACY) == s_id6
        # Non-ID substring and exact filename lookups remain preserved.
        assert agy_run.resolve_spec(tmp_path, "runner-companions") == s_id10
        assert agy_run.resolve_spec(tmp_path, s_id10.name) == s_id10
        assert agy_run.resolve_spec(tmp_path, "classic-spec") == s_id6

        for bad_selector in ("03bim-tox82", "43lim-tox82", f"{ID10_PRIMARY}\n"):
            with pytest.raises(agy_run.ScriptError):
                agy_run.resolve_spec(tmp_path, bad_selector)

    def test_stable_id_from_filename_handles_id10_id6_and_error_text(self) -> None:
        assert (
            agy_run.stable_id_from_filename(
                Path(f"20261204-artifact-ids-11-{ID10_PRIMARY}-sample.ipd.md")
            )
            == ID10_PRIMARY
        )
        assert (
            agy_run.stable_id_from_filename(
                Path(f"20261204-artifact-ids-11-{ID6_LEGACY}-legacy.ipd.md")
            )
            == ID6_LEGACY
        )
        with pytest.raises(
            agy_run.ScriptError,
            match=r"Cannot determine artifact ID from unclustered\.ipd\.md\.",
        ):
            agy_run.stable_id_from_filename(Path("unclustered.ipd.md"))


class TestE01PartitionDualFormat:
    """E-01: partition._read_plan_state dual-format validation and log resolution."""

    def test_read_plan_state_loads_id10_and_id6_and_rejects_malformed(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        p_id10 = _write_v2_record(
            ctx,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            rel_under_records=(
                f"plans/pending/20261204-artifact-ids-11-{ID10_PRIMARY}-sample.ipd.md"
            ),
            status="approved",
            title="Partition id10 plan",
        )
        p_id6 = _write_v2_record(
            ctx,
            artifact_id=ID6_LEGACY,
            record_type="ipd",
            rel_under_records=(
                f"plans/pending/20261204-artifact-ids-11-{ID6_LEGACY}-legacy.ipd.md"
            ),
            status="approved",
            title="Partition id6 plan",
        )

        # Via explicit item_id and via YAML mirror head_text/file fallback.
        st10_explicit = partition._read_plan_state(
            p_id10, tmp_path, item_id=ID10_PRIMARY
        )
        assert st10_explicit is not None
        assert st10_explicit.id6 == ID10_PRIMARY
        assert st10_explicit.title == "Partition id10 plan"

        st10_mirror = partition._read_plan_state(p_id10, tmp_path)
        assert st10_mirror is not None
        assert st10_mirror.id6 == ID10_PRIMARY

        st6_explicit = partition._read_plan_state(p_id6, tmp_path, item_id=ID6_LEGACY)
        assert st6_explicit is not None
        assert st6_explicit.id6 == ID6_LEGACY

        st6_mirror = partition._read_plan_state(p_id6, tmp_path)
        assert st6_mirror is not None
        assert st6_mirror.id6 == ID6_LEGACY

        for bad_id in (
            "03bim-tox82",
            "43lim-tox82",
            "43BIM-TOX82",
            "43bimtox82",
            f"{ID10_PRIMARY}\n",
            f"../{ID10_PRIMARY}",
        ):
            assert (
                partition._read_plan_state(
                    tmp_path / "missing.ipd.md",
                    tmp_path,
                    item_id=bad_id,
                    head_text="",
                )
                is None
            )

        for bad_mirror_id in (
            "03bim-tox82",
            "43lim-tox82",
            "43BIM-TOX82",
            "43bimtox82",
            f"../{ID10_PRIMARY}",
        ):
            assert (
                partition._read_plan_state(
                    tmp_path / "missing.ipd.md",
                    tmp_path,
                    item_id=None,
                    head_text=f"---\nid: {bad_mirror_id}\nstatus: approved\n---\n",
                )
                is None
            )


# --------------------------------------------------------------------------------------
# E-02: review_sequence.check_S5 and question_inbox dual-format support
# --------------------------------------------------------------------------------------

_REVIEW_WITH_UNESCALATED_HIGH = """## Round 1

### Findings
| Id | Severity | Scope | Area | Evidence | Finding | Remediation risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-01 | high | Scope | Area | Evidence | Unescalated high finding | Low | open | Pending |
"""


def _minimal_plan_text(
    *,
    artifact_id: str | None = None,
    escalate_f01: bool = False,
) -> str:
    header = (
        f"---\nid: {artifact_id}\nstatus: to-review\n---\n"
        if artifact_id is not None
        else ""
    )
    oq_section = (
        "## Open questions\n\n"
        "### OQ-01: Escalate F-01\n\n"
        "- Blocking: yes\n"
        "- Status: open\n"
        "- Finding: F-01\n"
        "- Rationale: Escalated.\n"
        if escalate_f01
        else "## Open questions\n\nNone blocking.\n"
    )
    return (
        f"{header}# IPD: Sample plan\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 Do work\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        f"{oq_section}\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: pass\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n"
    )


class TestE02ReviewSequenceCheckS5DualFormat:
    """E-02: review_sequence.check_S5 plan-ID extraction for clustered and non-clustered names."""

    @pytest.mark.parametrize(
        ("filename", "expected_id"),
        [
            (f"20261204-artifact-ids-11-{ID10_PRIMARY}-sample.ipd.md", ID10_PRIMARY),
            (f"draft-custom-{ID10_PRIMARY}-notes.ipd.md", ID10_PRIMARY),
            (f"20261204-artifact-ids-11-{ID6_LEGACY}-legacy.ipd.md", ID6_LEGACY),
            (f"draft-{ID6_LEGACY}-notes.ipd.md", ID6_LEGACY),
        ],
    )
    def test_check_s5_extracts_whole_id_without_truncation_or_shadowing(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        filename: str,
        expected_id: str,
    ) -> None:
        seen_keys: list[list[str]] = []
        real_eval = check_engine.evaluate_review_finding_escalation

        def _spy_eval(*args: Any, **kwargs: Any) -> Any:
            rev_idx = kwargs.get("review_index")
            if isinstance(rev_idx, dict):
                seen_keys.append(list(rev_idx.keys()))
            return real_eval(*args, **kwargs)

        monkeypatch.setattr(
            check_engine, "evaluate_review_finding_escalation", _spy_eval
        )

        plan_path = tmp_path / filename
        # Mirror declares expected_id: if check_S5 truncated id10 or picked "custom",
        # review_index would mismatch the mirror id and silently miss the unescalated finding.
        unescalated = _minimal_plan_text(artifact_id=expected_id, escalate_f01=False)
        res_fail = review_sequence.check_S5(
            unescalated,
            unescalated,
            _REVIEW_WITH_UNESCALATED_HIGH,
            "",
            plan_path=plan_path,
            repo_root=tmp_path,
        )
        assert res_fail == "`check.review-finding-unescalated` passes."
        assert seen_keys[-1] == [expected_id]

        # Escalating F-01 clears the finding cleanly.
        escalated = _minimal_plan_text(artifact_id=expected_id, escalate_f01=True)
        res_pass = review_sequence.check_S5(
            escalated,
            escalated,
            _REVIEW_WITH_UNESCALATED_HIGH,
            "",
            plan_path=plan_path,
            repo_root=tmp_path,
        )
        assert res_pass is None
        assert seen_keys[-1] == [expected_id]

        # Plan without any in-file mirror relies solely on plan_path filename extraction.
        mirrorless = _minimal_plan_text(artifact_id=None, escalate_f01=False)
        res_mirrorless = review_sequence.check_S5(
            mirrorless,
            mirrorless,
            _REVIEW_WITH_UNESCALATED_HIGH,
            "",
            plan_path=plan_path,
            repo_root=tmp_path,
        )
        assert res_mirrorless == "`check.review-finding-unescalated` passes."
        assert seen_keys[-1] == [expected_id]


class TestE02QuestionInboxDualFormat:
    """E-02: question_inbox dual-format QID validation, path confinement, and write round-trips."""

    @pytest.mark.parametrize(
        "valid_qid",
        [
            f"01-{ID10_PRIMARY}-a1-topic",
            f"12-{ID10_ALT}-a3-scope_choice.v1",
            f"01-{ID6_LEGACY}-a1-topic",
        ],
    )
    def test_valid_qids_accepted_and_resolved_inside_questions_dir(
        self, tmp_path: Path, valid_qid: str
    ) -> None:
        assert question_inbox.is_valid_qid(valid_qid) is True
        resolved = question_inbox.resolve_question_path(tmp_path, valid_qid)
        assert resolved == (tmp_path / "questions" / f"{valid_qid}.json").resolve()
        assert resolved.parent == (tmp_path / "questions").resolve()

    @pytest.mark.parametrize(
        "invalid_qid",
        [
            "01-03bim-tox82-a1-topic",
            "01-43lim-tox82-a1-topic",
            "01-43BIM-TOX82-a1-topic",
            "01-43bimtox82-a1-topic",
            f"01-{ID10_PRIMARY}-a1-topic\n",
            f"../01-{ID10_PRIMARY}-a1-topic",
            f"01-{ID10_PRIMARY}-a1-../escape",
            f"\u0660\u0661-{ID10_PRIMARY}-a1-topic",
            f"01-{ID10_PRIMARY}-a\u0661-topic",
            "01-43bim-tox\u0668\u0662-a1-topic",
        ],
    )
    def test_invalid_qids_rejected_by_validator_path_resolver_and_answer_writer(
        self, tmp_path: Path, invalid_qid: str
    ) -> None:
        assert question_inbox.is_valid_qid(invalid_qid) is False
        with pytest.raises(ValueError):
            question_inbox.resolve_question_path(tmp_path, invalid_qid)
        ans_res = question_inbox.write_answer(
            tmp_path,
            invalid_qid,
            answer="Option A",
            channel="cli",
            sender="maintainer",
            actor="human",
        )
        assert ans_res.rejected is True
        assert "malformed question_id" in ans_res.reason

    @pytest.mark.parametrize(
        ("artifact_id", "expected_qid"),
        [
            (ID10_PRIMARY, f"01-{ID10_PRIMARY}-a1-topic"),
            (ID6_LEGACY, f"01-{ID6_LEGACY}-a1-topic"),
        ],
    )
    def test_write_question_and_write_answer_round_trip_both_id_formats(
        self, tmp_path: Path, artifact_id: str, expected_qid: str
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        plan_path = _write_v2_record(
            ctx,
            artifact_id=artifact_id,
            record_type="ipd",
            rel_under_records=(
                f"plans/pending/20261204-artifact-ids-11-{artifact_id}-sample.ipd.md"
            ),
            status="approved",
            title="Question inbox plan",
        )
        run_dir = tmp_path / "run-20261204T190000Z-1"
        run_dir.mkdir(parents=True, exist_ok=True)
        item = {
            "position": 1,
            "id6": artifact_id,
            "current_attempt": 1,
            "action": "execute",
            "repo": str(tmp_path),
            "configured_file": str(plan_path.relative_to(tmp_path)),
        }
        question = {
            "question_id": "topic",
            "text": "Which mode should be used?",
            "options": ["Option A", "Option B"],
            "allow_free_text": True,
        }

        q_path = question_inbox.write_question(run_dir, item, question, repo=tmp_path)
        assert q_path.name == f"{expected_qid}.json"
        assert q_path.is_file()
        q_payload = json.loads(q_path.read_text(encoding="utf-8"))
        assert q_payload["question_id"] == expected_qid
        assert q_payload["artifact_id6"] == artifact_id

        ans_res = question_inbox.write_answer(
            run_dir,
            expected_qid,
            choice=1,
            channel="cli",
            sender="maintainer",
            actor="human",
        )
        assert ans_res.recorded is True
        assert ans_res.path is not None
        assert ans_res.path.name == f"{expected_qid}.json"
        assert ans_res.path.is_file()
