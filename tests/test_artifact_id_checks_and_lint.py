"""Behavioral core tests for dual-format artifact ID checks, research contract, and IPD schema/lint.

Covers spec ``76yeh-wib20`` R1, R4.3, R5.1-R5.3, AC-1, and AC-2 across:
- ``agent_workflows.check_engine`` (``parse_cited_spec_ids``, ``find_from_backlog_plans``,
  ``find_from_backlog_specs``, ``resolve_gate_ref``, ``check_review_dangling``,
  ``check_id_outside_metadata_region``, ``_normalize_id6_filter``, ``_declared_id6``),
- ``agent_workflows.research_contract`` (``iter_id6_citations``, ``validate_frontmatter``,
  and the preserved six-character ``is_valid_id6`` compatibility re-export),
- ``agent_workflows.ipd_schema`` (``classify_source_link``, ``validate_metadata``,
  ``parse_item_dependencies``, ``parse_carrier_ids``), and
- ``agent_workflows.ipd_lint`` (``orchestrator_row_conformance``, ``_ORCH_ROW_RE``,
  ``_overlay_state_into_meta_fields``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    artifact_meta,
    check_engine,
    ipd_lint,
    ipd_schema,
    research_contract,
)

pytestmark = pytest.mark.core

ID10_PRIMARY = "43bim-tox82"
ID10_ALT = "10pev-diw99"
ID6_LEGACY = "99mu2h"
ID6_RESEARCH = "rsch01"

# Shared malformed ID set from IPD 64hiw-mat56 E-03 / spec 76yeh-wib20 AC-1 and AC-2.
MALFORMED_IDS = (
    "03bim-tox82",  # leading zero (M must be 1-9)
    "43lim-tox82",  # excluded consonant 'l'
    "43BIM-TOX82",  # uppercase ASCII
    "43bim_tox82",  # underscore instead of hyphen
    "\uff143bim-tox82",  # fullwidth digit '４'
    "43bim\u2010tox82",  # non-ASCII hyphen '‐'
)

TRAILING_NEWLINE_ID = f"{ID10_PRIMARY}\n"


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


def _valid_research_frontmatter(artifact_id: str) -> dict[str, object]:
    return {
        "id": artifact_id,
        "created": "20261204",
        "set": "artifact-ids",
        "order": "01",
        "topic": ["artifact-ids"],
        "model": "sonnet5high",
        "kind": "research-report",
        "status": "active",
    }


def _valid_ipd_meta_fields(plan_id: str) -> dict[str, str]:
    return {
        "Kind": "child",
        "Status": "pending",
        "Set": "artifact-ids",
        "Order": "01",
        "Id": plan_id,
        "Date": "2026-12-04",
        "Author": "test-author",
        "Scope-Paths": "agent_workflows/check_engine.py",
        "Concern": "Dual-format artifact ID validation.",
        "Scope": "Bounded validation scope.",
        "Goal": "Accept both canonical ID forms.",
        "Item-Dependencies": "none",
    }


# --------------------------------------------------------------------------------------
# 1. check_engine: cited spec extraction and whole-token dual-format checks
# --------------------------------------------------------------------------------------


class TestCheckEngineDualFormatIds:
    def test_parse_cited_spec_ids_accepts_id10_and_legacy_skips_hex_and_extended(
        self,
    ) -> None:
        plan_text = (
            "---\n"
            "id: 10pev-diw99\n"
            "status: pending\n"
            "---\n"
            "# Plan\n\n"
            "## Concern\n\n"
            f"Implements spec `{ID10_PRIMARY}` and legacy spec `{ID6_LEGACY}`.\n"
            "Unbroken 10-char hex `43badcab82` and extended `43bim-tox820` must not match.\n"
        )
        known = {ID10_PRIMARY, ID6_LEGACY, "43badcab82", "43bim-tox820"}
        assert check_engine.parse_cited_spec_ids(plan_text, known) == [
            ID10_PRIMARY,
            ID6_LEGACY,
        ]

    @pytest.mark.parametrize("bad_id", MALFORMED_IDS)
    def test_parse_cited_spec_ids_rejects_malformed_tokens(self, bad_id: str) -> None:
        plan_text = f"## Concern\n\nMentions `{bad_id}` and `43badcab82`.\n"
        assert (
            check_engine.parse_cited_spec_ids(plan_text, {bad_id, "43badcab82"}) == []
        )

    def test_find_from_backlog_plans_and_specs_accept_id10_and_legacy(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        plan_id10_path = _write_v2_record(
            ctx,
            artifact_id=ID10_ALT,
            record_type="ipd",
            rel_under_records=f"plans/pending/20261204-artifact-ids-01-{ID10_ALT}-from-id10.ipd.md",
            status="pending",
            extra_fields={"from_backlog": ID10_PRIMARY, "blocks_release": "next"},
        )
        plan_id6_path = _write_v2_record(
            ctx,
            artifact_id="pl0001",
            record_type="ipd",
            rel_under_records="plans/pending/20261204-artifact-ids-02-pl0001-from-id6.ipd.md",
            status="pending",
            extra_fields={"from_backlog": ID6_LEGACY},
        )
        spec_id10_path = _write_v2_record(
            ctx,
            artifact_id="52kav-mor71",
            record_type="spec",
            rel_under_records="specs/approved/20261204-artifact-ids-01-52kav-mor71-from-id10.spec.md",
            status="approved",
            extra_fields={"from_backlog": ID10_PRIMARY},
        )

        plans_for_id10 = check_engine.find_from_backlog_plans(tmp_path, ID10_PRIMARY)
        assert [(p.resolve(), rel) for p, rel in plans_for_id10] == [
            (plan_id10_path.resolve(), "next")
        ]

        plans_for_id6 = check_engine.find_from_backlog_plans(tmp_path, ID6_LEGACY)
        assert [(p.resolve(), rel) for p, rel in plans_for_id6] == [
            (plan_id6_path.resolve(), "")
        ]

        specs_for_id10 = check_engine.find_from_backlog_specs(tmp_path, ID10_PRIMARY)
        assert [(p.resolve(), rel) for p, rel in specs_for_id10] == [
            (spec_id10_path.resolve(), "")
        ]

    @pytest.mark.parametrize("bad_id", (*MALFORMED_IDS, TRAILING_NEWLINE_ID))
    def test_find_from_backlog_plans_rejects_malformed_and_trailing_newline(
        self, tmp_path: Path, bad_id: str
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        _write_v2_record(
            ctx,
            artifact_id=ID10_ALT,
            record_type="ipd",
            rel_under_records=f"plans/pending/20261204-artifact-ids-01-{ID10_ALT}-sample.ipd.md",
            status="pending",
            extra_fields={"from_backlog": ID10_PRIMARY},
        )
        assert check_engine.find_from_backlog_plans(tmp_path, bad_id) == []
        assert check_engine.find_from_backlog_specs(tmp_path, bad_id) == []

    def test_normalize_id6_filter_accepts_dual_format_and_drops_malformed(self) -> None:
        result = check_engine._normalize_id6_filter(
            [ID10_PRIMARY, ID6_LEGACY, *MALFORMED_IDS]
        )
        assert result == frozenset({ID10_PRIMARY, ID6_LEGACY})

    def test_resolve_gate_ref_recognizes_id10_and_legacy_shape(
        self, tmp_path: Path
    ) -> None:
        index = check_engine._DepIndex(
            owners={
                ID10_ALT: [
                    ("ipd", "pending", ".aw/records/plans/pending/sample.ipd.md")
                ],
                ID6_LEGACY: [
                    ("ipd", "executed", ".aw/records/plans/executed/legacy.ipd.md")
                ],
            }
        )
        resolved = check_engine.resolve_gate_ref(
            tmp_path, "todo", ID10_ALT, index=index
        )
        assert resolved.verdict == "resolved"
        assert resolved.route == "id6"
        assert resolved.status == "pending"

        # Absent but canonical id10 and legacy id6 tokens are id-shaped -> "unresolved".
        unresolved_id10 = check_engine.resolve_gate_ref(
            tmp_path, "todo", ID10_PRIMARY, index=index
        )
        assert unresolved_id10.verdict == "unresolved"

        unresolved_id6 = check_engine.resolve_gate_ref(
            tmp_path, "todo", "abc123", index=index
        )
        assert unresolved_id6.verdict == "unresolved"

    @pytest.mark.parametrize("bad_id", (*MALFORMED_IDS, TRAILING_NEWLINE_ID))
    def test_resolve_gate_ref_rejects_malformed_and_trailing_newline_shape(
        self, tmp_path: Path, bad_id: str
    ) -> None:
        index = check_engine._DepIndex(
            owners={
                ID6_LEGACY: [
                    ("ipd", "executed", ".aw/records/plans/executed/legacy.ipd.md")
                ]
            }
        )
        res = check_engine.resolve_gate_ref(tmp_path, "todo", bad_id, index=index)
        assert res.verdict == "unknown"

    def test_check_review_dangling_resolves_id10_and_legacy_and_flags_missing(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        _write_v2_record(
            ctx,
            artifact_id=ID10_PRIMARY,
            record_type="ipd",
            rel_under_records=f"plans/pending/20261204-artifact-ids-01-{ID10_PRIMARY}-target.ipd.md",
            status="pending",
        )
        _write_v2_record(
            ctx,
            artifact_id=ID6_LEGACY,
            record_type="ipd",
            rel_under_records=f"plans/pending/20261204-artifact-ids-02-{ID6_LEGACY}-legacy.ipd.md",
            status="pending",
        )

        reviews_dir = tmp_path / ".aw" / "records" / "reviews"
        reviews_dir.mkdir(parents=True, exist_ok=True)
        # Valid id10 subject -> resolves cleanly.
        (
            reviews_dir
            / f"20261204-artifact-ids-01-{ID10_PRIMARY}-plan-review.review.md"
        ).write_text(
            f"---\nsubject: {ID10_PRIMARY}\nsubject_type: ipd\n---\n# Review\n",
            encoding="utf-8",
        )
        # Valid legacy id6 subject -> resolves cleanly.
        (
            reviews_dir / f"20261204-artifact-ids-02-{ID6_LEGACY}-plan-review.review.md"
        ).write_text(
            f"---\nsubject: {ID6_LEGACY}\nsubject_type: ipd\n---\n# Review\n",
            encoding="utf-8",
        )
        # Absent valid id10 subject -> flagged as dangling.
        dangling_review = (
            reviews_dir / f"20261204-artifact-ids-03-{ID10_ALT}-plan-review.review.md"
        )
        dangling_review.write_text(
            f"---\nsubject: {ID10_ALT}\nsubject_type: ipd\n---\n# Review\n",
            encoding="utf-8",
        )
        # Malformed subjects are skipped by check_review_dangling (parser owns them).
        for idx, bad_id in enumerate(MALFORMED_IDS, start=10):
            (reviews_dir / f"20261204-artifact-ids-{idx}-bad.review.md").write_text(
                f"---\nsubject: {bad_id}\nsubject_type: ipd\n---\n# Review\n",
                encoding="utf-8",
            )

        findings = check_engine.check_review_dangling(tmp_path)
        assert len(findings) == 1
        assert findings[0].rule == "check.review-dangling"
        assert Path(findings[0].location).resolve() == dangling_review.resolve()
        assert ID10_ALT in findings[0].detail

    def test_check_id_outside_metadata_region_flags_id10_and_legacy_skips_malformed(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        id10_plan = _write_v2_record(
            ctx,
            artifact_id=ID10_ALT,
            record_type="ipd",
            rel_under_records=f"plans/pending/20261204-artifact-ids-01-{ID10_ALT}-outside.ipd.md",
            status="pending",
            body=f"\n# Plan\n\n## Concern\n\n- Id: {ID10_PRIMARY}\n",
        )
        legacy_plan = _write_v2_record(
            ctx,
            artifact_id="pl0002",
            record_type="ipd",
            rel_under_records="plans/pending/20261204-artifact-ids-02-pl0002-outside.ipd.md",
            status="pending",
            body=f"\n# Plan\n\n## Concern\n\n- Id: {ID6_LEGACY}\n",
        )
        malformed_lines = "\n".join(f"- Id: {bad}" for bad in MALFORMED_IDS)
        _write_v2_record(
            ctx,
            artifact_id="pl0003",
            record_type="ipd",
            rel_under_records="plans/pending/20261204-artifact-ids-03-pl0003-malformed.ipd.md",
            status="pending",
            body=f"\n# Plan\n\n## Concern\n\n{malformed_lines}\n",
        )

        findings = check_engine.check_id_outside_metadata_region(tmp_path)
        assert len(findings) == 2
        by_loc = {Path(f.location).resolve(): f for f in findings}
        assert set(by_loc.keys()) == {id10_plan.resolve(), legacy_plan.resolve()}
        assert by_loc[id10_plan.resolve()].rule == "check.id6-outside-metadata-region"
        assert ID10_PRIMARY in by_loc[id10_plan.resolve()].detail
        assert ID6_LEGACY in by_loc[legacy_plan.resolve()].detail


# --------------------------------------------------------------------------------------
# 2. research_contract: RSCH-<id> citations, frontmatter validation, preserved re-export
# --------------------------------------------------------------------------------------


class TestResearchContractDualFormatIds:
    def test_iter_id6_citations_extracts_id10_and_legacy_filters_examples_and_extended(
        self,
    ) -> None:
        # k7m2xq is filtered out by EXAMPLE_ID6S while 43bim-tox82 is returned.
        assert research_contract.iter_id6_citations(
            f"RSCH-{ID10_PRIMARY}, RSCH-k7m2xq"
        ) == [ID10_PRIMARY]
        assert research_contract.iter_id6_citations(
            f"See RSCH-{ID10_PRIMARY} and RSCH-{ID6_RESEARCH}."
        ) == [ID10_PRIMARY, ID6_RESEARCH]
        assert research_contract.iter_id6_citations(f"RSCH-{ID10_PRIMARY}0") == []

    @pytest.mark.parametrize("bad_id", MALFORMED_IDS)
    def test_iter_id6_citations_rejects_malformed_ids(self, bad_id: str) -> None:
        assert research_contract.iter_id6_citations(f"See RSCH-{bad_id} here.") == []

    @pytest.mark.parametrize("valid_id", (ID10_PRIMARY, ID6_RESEARCH))
    def test_validate_frontmatter_accepts_id10_and_legacy(self, valid_id: str) -> None:
        errors = research_contract.validate_frontmatter(
            _valid_research_frontmatter(valid_id)
        )
        assert [e for e in errors if e.field == "id"] == []

    @pytest.mark.parametrize("bad_id", (*MALFORMED_IDS, TRAILING_NEWLINE_ID))
    def test_validate_frontmatter_rejects_malformed_and_trailing_newline(
        self, bad_id: str
    ) -> None:
        errors = research_contract.validate_frontmatter(
            _valid_research_frontmatter(bad_id)
        )
        id_errors = [e for e in errors if e.field == "id"]
        assert len(id_errors) == 1
        assert "MNCuVCu-CuVCuMN" in id_errors[0].message

    def test_is_valid_id6_reexport_remains_strictly_six_character(self) -> None:
        assert research_contract.is_valid_id6(ID6_RESEARCH) is True
        assert research_contract.is_valid_id6(ID10_PRIMARY) is False


# --------------------------------------------------------------------------------------
# 3. ipd_schema: source links, metadata Id, Item-Dependencies, Carrier IDs
# --------------------------------------------------------------------------------------


class TestIpdSchemaDualFormatIds:
    @pytest.mark.parametrize("valid_id", (ID10_PRIMARY, ID6_LEGACY))
    def test_classify_source_link_accepts_id10_and_legacy(self, valid_id: str) -> None:
        res = ipd_schema.classify_source_link(valid_id)
        assert res.verdict == ipd_schema.SOURCE_LINK_USABLE
        assert res.id6 == valid_id

    @pytest.mark.parametrize("bad_id", MALFORMED_IDS)
    def test_classify_source_link_rejects_malformed(self, bad_id: str) -> None:
        res = ipd_schema.classify_source_link(bad_id)
        assert res.verdict == ipd_schema.SOURCE_LINK_MALFORMED
        assert res.id6 is None

    @pytest.mark.parametrize("valid_id", (ID10_PRIMARY, ID6_LEGACY))
    def test_validate_metadata_id_accepts_id10_and_legacy(self, valid_id: str) -> None:
        errors = ipd_schema.validate_metadata(
            _valid_ipd_meta_fields(valid_id), directory="pending"
        )
        assert [e for e in errors if e.field == "Id"] == []

    @pytest.mark.parametrize("bad_id", MALFORMED_IDS)
    def test_validate_metadata_id_rejects_malformed(self, bad_id: str) -> None:
        errors = ipd_schema.validate_metadata(
            _valid_ipd_meta_fields(bad_id), directory="pending"
        )
        id_errors = [e for e in errors if e.field == "Id"]
        assert len(id_errors) == 1
        assert "MNCuVCu-CuVCuMN" in id_errors[0].message

    def test_parse_item_dependencies_accepts_mixed_executed_exists_and_state(
        self,
    ) -> None:
        mixed = (
            f"executed:{ID10_PRIMARY}, executed:{ID6_LEGACY}, "
            f"exists:spec:{ID10_ALT}, state:spec:approved:{ID10_PRIMARY}, "
            f"state:backlog:open:{ID6_LEGACY}"
        )
        edges, ready, err = ipd_schema.parse_item_dependencies(mixed)
        assert err is None
        assert ready is True
        rendered = {e.canonical() for e in edges}
        assert rendered == {
            f"executed:{ID10_PRIMARY}",
            f"executed:{ID6_LEGACY}",
            f"exists:spec:{ID10_ALT}",
            f"state:spec:approved:{ID10_PRIMARY}",
            f"state:backlog:open:{ID6_LEGACY}",
        }

    @pytest.mark.parametrize("bad_id", MALFORMED_IDS)
    @pytest.mark.parametrize(
        "prefix",
        ("executed:", "exists:spec:", "state:spec:approved:"),
    )
    def test_parse_item_dependencies_rejects_malformed_targets(
        self, prefix: str, bad_id: str
    ) -> None:
        edges, _ready, err = ipd_schema.parse_item_dependencies(f"{prefix}{bad_id}")
        assert edges == []
        assert err is not None
        assert "MNCuVCu-CuVCuMN" in err

    def test_parse_carrier_ids_accepts_dual_format_and_partitions_malformed(
        self,
    ) -> None:
        good, bad = ipd_schema.parse_carrier_ids(f"{ID10_PRIMARY}, 93day-tot39")
        assert good == (ID10_PRIMARY, "93day-tot39")
        assert bad == ()

    @pytest.mark.parametrize("bad_id", MALFORMED_IDS)
    def test_parse_carrier_ids_rejects_malformed(self, bad_id: str) -> None:
        good, bad = ipd_schema.parse_carrier_ids(bad_id)
        assert good == ()
        assert bad == (bad_id,)


# --------------------------------------------------------------------------------------
# 4. ipd_lint: orchestrator child table, CONFIRM rows, and state Id overlay
# --------------------------------------------------------------------------------------


class TestIpdLintDualFormatIds:
    def test_orchestrator_row_conformance_accepts_id10_and_legacy_children(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_v2_repo(tmp_path)
        orch_body = (
            "\n# IPD: Sample orchestrator\n\n"
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Id | File | What it does | Depends on |\n"
            "|---|---|---|---|---|\n"
            f"| 01 | `{ID10_PRIMARY}` | 20261204-artifact-ids-01-{ID10_PRIMARY}-first.ipd.md | first child | none |\n"
            f"| 02 | `{ID6_LEGACY}` | 20261204-artifact-ids-02-{ID6_LEGACY}-second.ipd.md | second child | executed:{ID10_PRIMARY} |\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            f"- [ ] E-01 CONFIRM {ID10_PRIMARY} REACHED executed\n"
            "  - Depends on: none\n"
            f"- [ ] E-02 CONFIRM {ID6_LEGACY} REACHED executed\n"
            "  - Depends on: E-01\n"
        )
        orch_path = _write_v2_record(
            ctx,
            artifact_id=ID10_ALT,
            record_type="ipd",
            rel_under_records=f"plans/pending/20261204-artifact-ids-00-{ID10_ALT}-orch.ipd.md",
            status="approved",
            order=0,
            extra_fields={"plan_role": "orchestrator"},
            body=orch_body,
        )
        text = orch_path.read_text(encoding="utf-8")
        st = artifact_meta.read(ID10_ALT, project_context=ctx)
        doc = ipd_lint.parse(text, state=st, path=orch_path)
        assert doc.meta_fields.get("Id") == ID10_ALT

        result = ipd_lint.orchestrator_row_conformance(text, doc=doc)
        assert result.applies is True
        assert result.conforming is True, result.findings
        assert [(r.ident, r.child_id6, r.status) for r in result.rows] == [
            ("E-01", ID10_PRIMARY, "executed"),
            ("E-02", ID6_LEGACY, "executed"),
        ]

    @pytest.mark.parametrize("bad_id", MALFORMED_IDS)
    def test_orch_row_regex_and_conformance_reject_malformed_ids(
        self, tmp_path: Path, bad_id: str
    ) -> None:
        row = f"- [ ] E-01 CONFIRM {bad_id} REACHED executed"
        assert ipd_lint._ORCH_ROW_RE.match(row) is None

        ctx = _make_v2_repo(tmp_path)
        orch_body = (
            "\n# IPD: Sample orchestrator\n\n"
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Id | File | What it does | Depends on |\n"
            "|---|---|---|---|---|\n"
            f"| 01 | `{ID10_PRIMARY}` | 20261204-artifact-ids-01-{ID10_PRIMARY}-first.ipd.md | first child | none |\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            f"{row}\n"
            "  - Depends on: none\n"
        )
        orch_path = _write_v2_record(
            ctx,
            artifact_id=ID10_ALT,
            record_type="ipd",
            rel_under_records=f"plans/pending/20261204-artifact-ids-00-{ID10_ALT}-orch.ipd.md",
            status="approved",
            order=0,
            extra_fields={"plan_role": "orchestrator"},
            body=orch_body,
        )
        text = orch_path.read_text(encoding="utf-8")
        st = artifact_meta.read(ID10_ALT, project_context=ctx)
        result = ipd_lint.orchestrator_row_conformance(
            text, doc=ipd_lint.parse(text, state=st, path=orch_path)
        )
        assert result.conforming is False
        assert len(result.findings) == 1
        assert result.findings[0].reason == ipd_lint.ORCH_ROW_NOT_TYPED
