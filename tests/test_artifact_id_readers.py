"""Behavioral core tests for dual-format artifact ID grammar, normalizer, and core readers.

Covers spec ``76yeh-wib20`` R1, R4.1, R4.3, R4.4, R5.1-R5.3, and AC-1, AC-2, AC-3 across:
- ``agent_workflows.artifact_core`` (validators, pattern constants, normalizer, free-text extractor,
  repository-wide inventory alias),
- ``agent_workflows.artifact_naming`` (clustered, uniform, core, prefix, no-slug, attributed parsers
  and builder),
- ``agent_workflows.artifact_meta`` (validation, logs, SQLite rebuild, review subjects, lineage,
  structured item_dependencies, resolve, prompt metadata injection, file_id6),
- ``agent_workflows.artifact_adopt`` (body identity scanning, prompt comment case sensitivity,
  repository_id6s across live/terminal/archived records),
- ``agent_workflows.artifact_refs`` (make_cite_matcher, dead_filename_citations,
  plan_reference_rewrites), and
- ``agent_workflows.selectors`` (resolve, SQLite-backed resolve_tokens_across_types, precedence
  preservation, declares_id6, filename_slot_id6, id6_ownership).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    artifact_adopt,
    artifact_core,
    artifact_meta,
    artifact_naming,
    artifact_refs,
    selectors,
)

pytestmark = pytest.mark.core


def _make_ctx(repo_root: Path) -> Any:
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
    repo_root: Path,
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
    records_root = Path(ctx.logical_roots["records"])
    dest = records_root / rel_under_records
    dest.parent.mkdir(parents=True, exist_ok=True)
    fields: dict[str, Any] = {
        "status": status,
        "set": set_id,
        "order": order,
        "title": title,
        "short_description": "Sample description",
        "filename_date": "20261127",
        "created_day": "2026-11-27",
        "last_history_day": "2026-11-27",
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


# --------------------------------------------------------------------------------------
# 1. artifact_core: canonical validation, lookup normalization, free-text extraction
# --------------------------------------------------------------------------------------


class TestArtifactCoreGrammarAndNormalization:
    @pytest.mark.parametrize(
        "token",
        ["43bim-tox82", "10pev-diw99", "99mu2h", "000000", "abcdef"],
    )
    def test_canonical_accepts_valid_id10_and_id6(self, token: str) -> None:
        assert artifact_core.is_valid_artifact_id(token) is True
        if "-" in token:
            assert artifact_core.is_valid_id10(token) is True
            assert artifact_core.is_valid_id6(token) is False
        else:
            assert artifact_core.is_valid_id6(token) is True
            assert artifact_core.is_valid_id10(token) is False

    @pytest.mark.parametrize(
        "token",
        [
            "03bim-tox82",  # leading zero in M
            "43lim-tox82",  # excluded consonant l (left half)
            "43bim-lox82",  # excluded consonant l (right half)
            "43bim-tox02",  # leading zero in trailing M
            "43BIM-TOX82",  # uppercase
            "43bimtox82",  # compact without hyphen is not canonical
            "43bim-tox82\n",  # trailing newline rejected (\A...\Z)
            "99mu2h\n",  # trailing newline rejected for id6
            "\u0664\u0663bim-tox\u0668\u0662",  # non-ASCII Arabic-Indic digits
            "43bim\u2010tox82",  # Unicode hyphen U+2010
            "43bim\u2013tox82",  # en dash
            "../43bim-tox82",  # path traversal
            "43bim/tox82",  # slash
            "43bim-tox82\x00",  # NUL byte
            "",
        ],
    )
    def test_canonical_rejects_invalid_tokens(self, token: str) -> None:
        assert artifact_core.is_valid_id10(token) is False
        assert artifact_core.is_valid_artifact_id(token) is False

    def test_validators_reject_non_string_inputs(self) -> None:
        for bad in (None, 123456, b"43bim-tox82", ["43bim-tox82"]):
            assert artifact_core.is_valid_id6(bad) is False  # type: ignore[arg-type]
            assert artifact_core.is_valid_id10(bad) is False  # type: ignore[arg-type]
            assert artifact_core.is_valid_artifact_id(bad) is False  # type: ignore[arg-type]
            assert artifact_core.normalize_artifact_id_lookup(bad) is None  # type: ignore[arg-type]

    def test_pattern_constants_and_inventory_alias_exported(self) -> None:
        assert artifact_core.ID10_PATTERN.startswith("[1-9][0-9]")
        assert artifact_core.ID6_PATTERN == r"[0-9a-z]{6}"
        assert artifact_core.ID10_PATTERN in artifact_core.ARTIFACT_ID_PATTERN
        assert artifact_core.ID6_PATTERN in artifact_core.ARTIFACT_ID_PATTERN
        assert artifact_core.ARTIFACT_ID_PATTERN.index(
            artifact_core.ID10_PATTERN
        ) < artifact_core.ARTIFACT_ID_PATTERN.index(artifact_core.ID6_PATTERN)
        assert callable(artifact_core.global_artifact_ids)

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("43bim-tox82", "43bim-tox82"),
            ("43BIM-TOX82", "43bim-tox82"),
            ("43BIMTOX82", "43bim-tox82"),
            ("43bimtox82", "43bim-tox82"),
            (" 43bim-tox82\t", "43bim-tox82"),
            ("\t 43BIMTOX82 ", "43bim-tox82"),
            ("99MU2H", "99mu2h"),
            (" 99mu2h\t", "99mu2h"),
        ],
    )
    def test_normalize_artifact_id_lookup_accepts_expected_forms(
        self, raw: str, expected: str
    ) -> None:
        assert artifact_core.normalize_artifact_id_lookup(raw) == expected

    @pytest.mark.parametrize(
        "raw",
        [
            "43bi-mtox82",  # misplaced hyphen
            "43bim--tox82",  # double hyphen
            "43bim-tox82-",  # trailing hyphen
            "-43bimtox82",  # leading hyphen
            "43bim tox82",  # internal whitespace
            "43bim-tox82.",  # trailing punctuation
            "43bim-tox82,",  # trailing comma
            "43bim-tox82\n",  # trailing LF
            "43bim-tox82\r",  # trailing CR
            "\u00a043bim-tox82",  # non-ASCII NBSP
            "43bim\u2010tox82",  # Unicode hyphen
            "\u0664\u0663bim-tox\u0668\u0662",  # non-ASCII digits
            "../43bim-tox82",  # path traversal
            "03bimtox82",  # compact with M=0
            "43limtox82",  # compact with excluded l
            "43bimtox02",  # compact with trailing M=0
            "",
            "   \t  ",
        ],
    )
    def test_normalize_artifact_id_lookup_rejects_invalid_forms(self, raw: str) -> None:
        assert artifact_core.normalize_artifact_id_lookup(raw) is None

    def test_iter_artifact_ids_in_text_boundary_and_hyphen_rules(self) -> None:
        assert artifact_core.iter_artifact_ids_in_text("43bim-tox82, 10pev-diw99") == [
            "43bim-tox82",
            "10pev-diw99",
        ]
        assert artifact_core.iter_artifact_ids_in_text("See PLAN-43bim-tox82.") == [
            "43bim-tox82"
        ]
        assert artifact_core.iter_artifact_ids_in_text(
            "20261127-artifact-ids-01-43bim-tox82-scan.ipd.md"
        ) == ["43bim-tox82"]
        assert artifact_core.iter_artifact_ids_in_text(
            "Mixed 43bim-tox82 and 99mu2h."
        ) == ["43bim-tox82", "99mu2h"]
        # Unbroken 10-character hex must never false-match id10 or id6.
        assert artifact_core.iter_artifact_ids_in_text("43badcab82") == []
        # Adjacent ASCII or Unicode word characters prevent matching 43bim-tox82.
        assert "43bim-tox82" not in artifact_core.iter_artifact_ids_in_text(
            "43bim-tox820"
        )
        assert "43bim-tox82" not in artifact_core.iter_artifact_ids_in_text(
            "x43bim-tox82"
        )
        assert artifact_core.iter_artifact_ids_in_text("43bim-tox82\u00e9") == []


# --------------------------------------------------------------------------------------
# 2. artifact_naming: clustered, uniform, core, prefix, no-slug, attributed, reviews
# --------------------------------------------------------------------------------------


class TestArtifactNamingDualFormat:
    def test_parse_and_build_clustered_with_id10_and_hyphenated_set(self) -> None:
        name = "20261127-artifact-ids-01-43bim-tox82-sample-slug.ipd.md"
        m = artifact_naming.parse_clustered(name)
        assert m is not None
        assert m.group("date") == "20261127"
        assert m.group("set") == "artifact-ids"
        assert m.group("nn") == "01"
        assert m.group("id6") == "43bim-tox82"
        assert m.group("slug") == "sample-slug"
        assert m.group("type") == "ipd"

        rebuilt = artifact_naming.build_clustered_name(
            date=m.group("date"),
            set_id=m.group("set"),
            order=int(m.group("nn")),
            id6=m.group("id6"),
            slug=m.group("slug"),
            artifact_type=m.group("type"),
        )
        assert rebuilt == name

    def test_all_naming_helpers_handle_id10_three_digit_nn_and_reviews(self) -> None:
        review_name = "20261127-artifact-ids-01-43bim-tox82-sample-slug.review.md"
        m_rev = artifact_naming.parse_clustered(review_name)
        assert m_rev is not None
        assert m_rev.group("id6") == "43bim-tox82"
        assert m_rev.group("type") == "review"

        three_digit = "20261127-artifact-ids-100-43bim-tox82-scan.ipd.md"
        m_100 = artifact_naming.parse_clustered(three_digit)
        assert m_100 is not None
        assert m_100.group("nn") == "100"
        assert m_100.group("id6") == "43bim-tox82"

        m_pre = artifact_naming.parse_clustered_prefix(
            "20261127-artifact-ids-01-43bim-tox82-notes.gemini.findings.md"
        )
        assert m_pre is not None
        assert m_pre.group("set") == "artifact-ids"
        assert m_pre.group("nn") == "01"
        assert m_pre.group("id6") == "43bim-tox82"

        m_uni = artifact_naming.parse_uniform_permissive(
            "20261127-artifact-ids-01-43bim-tox82-notes.custom.facet.md"
        )
        assert m_uni is not None
        assert m_uni.group("id6") == "43bim-tox82"
        assert m_uni.group("facet") == "custom.facet"

        attr = artifact_naming.parse_attributed(
            "20261127-artifact-ids-01-43bim-tox82-notes.agy.gemini.findings.md"
        )
        assert attr is not None
        assert attr.id6 == "43bim-tox82"
        assert attr.set == "artifact-ids"
        assert attr.ace == "agy"
        assert attr.model == "gemini"
        assert attr.type == "findings"

        assert artifact_naming.identity_parts(three_digit) == (
            "20261127",
            "artifact-ids",
            "100",
            "43bim-tox82",
        )
        assert artifact_naming.identity_parts(
            "20261127-artifact-ids-01-43bim-tox82.ipd.md"
        ) == ("20261127", "artifact-ids", "01", "43bim-tox82")
        assert artifact_naming.identity_parts(
            "20261127-artifact-ids-01-43bim-tox82"
        ) == ("20261127", "artifact-ids", "01", "43bim-tox82")

    def test_legacy_filenames_parse_without_regression(self) -> None:
        m_leg = artifact_naming.parse_clustered(
            "20261109-metastore-105-93day-tot39-legacy-slug.ipd.md"
        )
        assert m_leg is not None
        assert m_leg.group("set") == "metastore"
        assert m_leg.group("nn") == "105"
        assert m_leg.group("id6") == "93day-tot39"
        assert m_leg.group("slug") == "legacy-slug"
        assert m_leg.group("type") == "ipd"

        # Legacy timestamp filenames remain rejected by parse_clustered and parsed by legacy parser.
        ts_name = "20260701-1200-01-old-plan.ipd.md"
        assert artifact_naming.parse_clustered(ts_name) is None
        m_ts = artifact_naming.parse_legacy_timestamp(ts_name)
        assert m_ts is not None
        assert m_ts.group("hhmm") == "1200"


# --------------------------------------------------------------------------------------
# 3. artifact_meta: logs, SQLite rebuild, reviews, lineage, item_dependencies, resolve
# --------------------------------------------------------------------------------------


class TestArtifactMetaDualFormat:
    def test_validate_id6_path_confinement(self) -> None:
        artifact_meta.validate_id6("43bim-tox82")
        artifact_meta.validate_id6("99mu2h")
        for bad in ("../43bim-tox82", "43bim-tox82\n", "43BIMTOX82", "43lim-tox82"):
            with pytest.raises(ValueError):
                artifact_meta.validate_id6(bad)

    def test_log_read_replay_rebuild_lineage_deps_review_and_resolve(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_ctx(tmp_path)
        records_root = Path(ctx.logical_roots["records"])

        # Seed a legacy id6 spec and record its log digest before any id10 operations.
        _write_v2_record(
            tmp_path,
            ctx,
            artifact_id="99mu2h",
            record_type="spec",
            rel_under_records="specs/approved/20261127-artifact-ids-01-99mu2h-legacy-spec.spec.md",
            status="approved",
            title="Legacy spec",
        )
        legacy_log = records_root / "meta" / "99mu2h.jsonl"
        legacy_sha_before = hashlib.sha256(legacy_log.read_bytes()).hexdigest()

        # Create an id10 spec and an id10 plan referencing it via lineage and structured deps.
        _write_v2_record(
            tmp_path,
            ctx,
            artifact_id="10pev-diw99",
            record_type="spec",
            rel_under_records="specs/approved/20261127-artifact-ids-02-10pev-diw99-id10-spec.spec.md",
            status="approved",
            order=2,
            title="ID10 spec",
        )
        dep_edge = {
            "condition": "executed",
            "target_type": "ipd",
            "required_status": None,
            "target_id6": "43bim-tox82",
            "raw": "executed:43bim-tox82",
        }
        decl, parsed_edges = artifact_meta.parse_item_dependencies_field([dep_edge])
        assert decl == "listed"
        assert parsed_edges[0]["target_id6"] == "43bim-tox82"

        plan_rel = (
            "plans/pending/20261127-artifact-ids-01-43bim-tox82-sample-plan.ipd.md"
        )
        plan_file = _write_v2_record(
            tmp_path,
            ctx,
            artifact_id="43bim-tox82",
            record_type="ipd",
            rel_under_records=plan_rel,
            status="approved",
            order=1,
            title="ID10 plan",
            extra_fields={
                "from_spec": "10pev-diw99",
                "item_dependencies": [dep_edge],
                "dependency_declaration": "listed",
            },
        )

        # Write a YAML-mirror review targeting 43bim-tox82 and verify subject reading + rebuild.
        review_dir = records_root / "reviews"
        review_dir.mkdir(parents=True, exist_ok=True)
        review_file = (
            review_dir / "20261127-artifact-ids-01-43bim-tox82-sample-plan.review.md"
        )
        review_text = (
            "---\n"
            "subject: 43bim-tox82\n"
            "subject_type: ipd\n"
            "---\n"
            "# Plan review\n\n"
            "## Round 1\n"
            "- Verdict: APPROVE\n"
        )
        review_file.write_text(review_text, encoding="utf-8")
        assert artifact_meta.read_review_subject_id(review_text) == "43bim-tox82"
        assert (
            artifact_meta.read_review_subject_id(
                "# Legacy Review\n\n- Subject-Id: 43bim-tox82\n"
            )
            == "43bim-tox82"
        )

        # Force full SQLite rebuild from logs and review files on disk, then read back state.
        index_db = Path(ctx.logical_roots["state"]) / "index.db"
        if index_db.exists():
            index_db.unlink()
        artifact_meta.query(project_context=ctx)
        st = artifact_meta.read("43bim-tox82", project_context=ctx)
        assert st.id6 == "43bim-tox82"
        assert st.status == "approved"
        assert st.fields["from_spec"] == "10pev-diw99"
        assert st.fields["item_dependencies"][0]["target_id6"] == "43bim-tox82"

        lineage_rows = artifact_meta.query_lineage(
            relation="from_spec", project_context=ctx
        )
        assert any(
            r["child_id6"] == "43bim-tox82" and r["parent_id6"] == "10pev-diw99"
            for r in lineage_rows
        )

        rev_files = artifact_meta.query_review_files(
            subject_id6="43bim-tox82", project_context=ctx
        )
        assert len(rev_files) == 1
        assert rev_files[0]["subject_id6"] == "43bim-tox82"

        # resolve accepts canonical, compact, uppercase, ASCII horizontal spaces/tabs, and paths.
        assert artifact_meta.resolve("43bim-tox82", project_context=ctx) == plan_rel
        assert artifact_meta.resolve("43BIMTOX82", project_context=ctx) == plan_rel
        assert artifact_meta.resolve(" 43bim-tox82\t", project_context=ctx) == plan_rel
        assert (
            artifact_meta.resolve("99MU2H", project_context=ctx)
            == "specs/approved/20261127-artifact-ids-01-99mu2h-legacy-spec.spec.md"
        )
        assert artifact_meta.resolve(plan_rel, project_context=ctx) == plan_rel
        assert artifact_meta.resolve("43bim-tox82\n", project_context=ctx) is None

        # Auxiliary readers: file_id6, read_mirror_id6, read_text(loose_id), prompt injection, last_history_batch.
        assert artifact_meta.file_id6(plan_file) == "43bim-tox82"
        assert (
            artifact_meta.file_id6(plan_file, declared="43bim-tox82") == "43bim-tox82"
        )
        assert (
            artifact_meta.read_mirror_id6("---\nid: 43bim-tox82\n---\n")
            == "43bim-tox82"
        )
        assert (
            artifact_meta.read_mirror_id6(
                "<!-- aw-managed-prompt: id: 43bim-tox82 | status: draft -->\nBody\n"
            )
            == "43bim-tox82"
        )
        assert (
            artifact_meta.read_text("# Legacy\n\n-  Id: 43bim-tox82\n").loose_id
            == "43bim-tox82"
        )

        prompt_line = "<!-- aw-prompt: Kind: research | Id: 43bim-tox82 | Status: draft -->\nBody\n"
        assert (
            artifact_meta.inject_prompt_metadata_id6(prompt_line, id6="10pev-diw99")
            == prompt_line
        )
        hist_map = artifact_meta.last_history_batch(
            ["43bim-tox82", "99mu2h"], project_context=ctx
        )
        assert hist_map["43bim-tox82"][0] is not None
        assert hist_map["99mu2h"][0] is not None

        # Existing legacy id6 log bytes are strictly unchanged.
        legacy_sha_after = hashlib.sha256(legacy_log.read_bytes()).hexdigest()
        assert legacy_sha_after == legacy_sha_before


# --------------------------------------------------------------------------------------
# 4. artifact_adopt & artifact_core.global_artifact_ids
# --------------------------------------------------------------------------------------


class TestArtifactAdoptAndInventoryDualFormat:
    def test_scan_body_identities_dual_format(self) -> None:
        text = (
            "---\n"
            "id: 43bim-tox82\n"
            "---\n"
            "# Report\n\n"
            "- Id: 10pev-diw99\n\n"
            "Prose mentions 22bak-fep77, 99mu2h, and ignores hex 43badcab82.\n"
        )
        found = artifact_adopt.scan_body_identities(text)
        assert found.yaml_declared == ("43bim-tox82",)
        assert found.bullet_declared == ("10pev-diw99",)
        assert "22bak-fep77" in found.prose_tokens
        assert "99mu2h" in found.prose_tokens
        assert "43badcab82" not in found.prose_tokens

    def test_repository_id6s_and_global_artifact_ids_across_live_terminal_archived(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_ctx(tmp_path)
        records_root = Path(ctx.logical_roots["records"])

        # Live plan (id10)
        _write_v2_record(
            tmp_path,
            ctx,
            artifact_id="43bim-tox82",
            record_type="ipd",
            rel_under_records="plans/pending/20261127-artifact-ids-01-43bim-tox82-live.ipd.md",
            status="approved",
        )
        # Terminal executed plan (id10)
        _write_v2_record(
            tmp_path,
            ctx,
            artifact_id="10pev-diw99",
            record_type="ipd",
            rel_under_records="plans/executed/20261127-artifact-ids-02-10pev-diw99-done.ipd.md",
            status="executed",
            order=2,
        )
        # Archived plan in monthly shard (id10) + legacy id6 archived plan
        arch_dir = records_root / "plans" / "archived" / "202611"
        arch_dir.mkdir(parents=True, exist_ok=True)
        (arch_dir / "20261127-artifact-ids-03-22bak-fep77-archived.ipd.md").write_text(
            "---\nid: 22bak-fep77\nstatus: executed\n---\n# Archived\n",
            encoding="utf-8",
        )
        (
            arch_dir / "20261127-artifact-ids-04-99mu2h-legacy-archived.ipd.md"
        ).write_text(
            "---\nid: 99mu2h\nstatus: executed\n---\n# Legacy\n", encoding="utf-8"
        )

        # Prompt comment: case-insensitive `Id:` key, case-sensitive ID value.
        prompts_dir = records_root / "prompts" / "pending"
        prompts_dir.mkdir(parents=True, exist_ok=True)
        (prompts_dir / "20261127-1200-01-valid-prompt.prompt.md").write_text(
            "<!-- aw-prompt: id: 55cod-mep44 | Status: draft -->\nPrompt body\n",
            encoding="utf-8",
        )
        (prompts_dir / "20261127-1200-02-upper-id.prompt.md").write_text(
            "<!-- aw-prompt: Id: 66DAC-FEP55 | Status: draft -->\nPrompt body\n",
            encoding="utf-8",
        )

        # Unindexed scan (remove index.db created by artifact_meta.create to exercise raw walk)
        index_db = tmp_path / ".aw" / "state" / "index.db"
        if index_db.exists():
            index_db.unlink()
        assert not index_db.exists()
        ids_unindexed = artifact_core.global_artifact_ids(tmp_path)
        assert {
            "43bim-tox82",
            "10pev-diw99",
            "22bak-fep77",
            "99mu2h",
            "55cod-mep44",
        }.issubset(ids_unindexed)
        assert "66dac-fep55" not in ids_unindexed
        assert "66DAC-FEP55" not in ids_unindexed

        # Indexed scan (after building index.db)
        artifact_meta.query(project_context=ctx)
        assert index_db.is_file()
        ids_indexed = artifact_adopt.repository_id6s(tmp_path)
        assert {"43bim-tox82", "10pev-diw99", "22bak-fep77", "99mu2h"}.issubset(
            ids_indexed
        )


# --------------------------------------------------------------------------------------
# 5. artifact_refs: make_cite_matcher, dead_filename_citations, plan_reference_rewrites
# --------------------------------------------------------------------------------------


class TestArtifactRefsDualFormat:
    def test_make_cite_matcher_dual_format(self) -> None:
        plan_matcher = artifact_refs.make_cite_matcher("PLAN")
        rsch_matcher = artifact_refs.make_cite_matcher("RSCH")

        assert plan_matcher("PLAN-43bim-tox82, PLAN-10pev-diw99, PLAN-99mu2h") == [
            "43bim-tox82",
            "10pev-diw99",
            "99mu2h",
        ]
        assert rsch_matcher("See RSCH-43bim-tox82 for details.") == ["43bim-tox82"]
        # Unbroken 10-char hex, adjacent word characters, and uppercase IDs are skipped.
        assert plan_matcher("PLAN-43badcab82") == []
        assert plan_matcher("PLAN-43bim-tox820") == []
        assert plan_matcher("PLAN-43bim-tox82\u00e9") == []
        assert plan_matcher("XPLAN-43bim-tox82") == []
        assert plan_matcher("PLAN-43BIM-TOX82") == []

    def test_dead_filename_citations_and_rewrites_with_id10_filenames(
        self, tmp_path: Path
    ) -> None:
        plans_pending = tmp_path / ".aw" / "records" / "plans" / "pending"
        plans_pending.mkdir(parents=True, exist_ok=True)
        live_name = "20261127-artifact-ids-01-43bim-tox82-live-plan.ipd.md"
        dead_name = "20261127-artifact-ids-02-10pev-diw99-missing-plan.ipd.md"
        renamed_name = "20261127-artifact-ids-01-43bim-tox82-renamed-plan.ipd.md"

        (plans_pending / live_name).write_text(
            "---\nid: 43bim-tox82\nstatus: approved\n---\n# Live\n",
            encoding="utf-8",
        )
        readme = tmp_path / "README.md"
        readme.write_text(
            f"Live: {live_name}\nStem: {live_name[:-7]}\nDead: {dead_name}\n",
            encoding="utf-8",
        )

        danglers = artifact_refs.dead_filename_citations(
            tmp_path, record_type="plans", scan_roots=("README.md",)
        )
        assert [d.id6 for d in danglers] == [dead_name]

        edits = artifact_refs.plan_reference_rewrites(
            tmp_path, {live_name: renamed_name}, scan_roots=("README.md",)
        )
        assert {e.kind for e in edits} >= {
            artifact_refs.FULL_NAME,
            artifact_refs.FACETLESS_STEM,
        }
        artifact_refs.apply_reference_rewrites(edits)
        updated = readme.read_text(encoding="utf-8")
        assert renamed_name in updated
        assert renamed_name[:-7] in updated
        assert live_name not in updated


# --------------------------------------------------------------------------------------
# 6. selectors: resolve, SQLite-backed resolution, precedence, ownership
# --------------------------------------------------------------------------------------


class TestSelectorsDualFormat:
    def test_resolve_and_sqlite_resolution_canonical_compact_and_precedence(
        self, tmp_path: Path
    ) -> None:
        ctx = _make_ctx(tmp_path)
        (tmp_path / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".aw" / "config" / "project.json").write_text(
            json.dumps({"metadata_schema": 2}), encoding="utf-8"
        )

        id10_rel = (
            "plans/pending/20261127-artifact-ids-01-43bim-tox82-core-readers.ipd.md"
        )
        id6_rel = "plans/pending/20261127-legacy-topic-01-99mu2h-legacy-plan.ipd.md"
        p_id10 = _write_v2_record(
            tmp_path,
            ctx,
            artifact_id="43bim-tox82",
            record_type="ipd",
            rel_under_records=id10_rel,
            status="approved",
            set_id="artifact-ids",
            order=1,
            title="ID10 core readers",
        )
        p_id6 = _write_v2_record(
            tmp_path,
            ctx,
            artifact_id="99mu2h",
            record_type="ipd",
            rel_under_records=id6_rel,
            status="draft",
            set_id="LegacySet",
            order=1,
            title="Legacy plan",
        )
        index_db = Path(ctx.logical_roots["state"]) / "index.db"
        if index_db.exists():
            index_db.unlink()
        artifact_meta.query(project_context=ctx)

        # Direct resolve() across canonical, compact, uppercase, horizontal whitespace, and scan_once()
        for raw_sel, expected_path in (
            ("43bim-tox82", p_id10),
            ("43bimtox82", p_id10),
            ("43BIMTOX82", p_id10),
            (" 43bim-tox82\t", p_id10),
            ("99MU2H", p_id6),
        ):
            res = selectors.resolve(tmp_path, "plans", raw_sel)
            assert res.kind == selectors.MATCH_ID6, raw_sel
            assert [p.resolve() for p in res.paths] == [expected_path.resolve()]

        with selectors.scan_once():
            res_cached = selectors.resolve(tmp_path, "plans", " 43BIMTOX82\t")
            assert res_cached.kind == selectors.MATCH_ID6
            assert [p.resolve() for p in res_cached.paths] == [p_id10.resolve()]

        # Invalid explicit IDs (trailing newline, misplaced/double hyphens) must not match.
        for bad_sel in ("43bim-tox82\n", "43bi-mtox82", "43bim--tox82"):
            res_bad = selectors.resolve(tmp_path, "plans", bad_sel)
            assert not res_bad.is_match, bad_sel

        # Unmutated fallback to setid, status, stem, and substring rungs.
        res_set = selectors.resolve(tmp_path, "plans", "LegacySet")
        assert res_set.kind == selectors.MATCH_SETID
        assert [p.resolve() for p in res_set.paths] == [p_id6.resolve()]

        res_status = selectors.resolve(tmp_path, "plans", "approved")
        assert res_status.kind == selectors.MATCH_STATUS
        assert [p.resolve() for p in res_status.paths] == [p_id10.resolve()]

        stem = "20261127-artifact-ids-01-43bim-tox82-core-readers.ipd"
        res_stem = selectors.resolve(tmp_path, "plans", stem)
        assert res_stem.kind == selectors.MATCH_STEM
        assert [p.resolve() for p in res_stem.paths] == [p_id10.resolve()]

        res_sub = selectors.resolve(tmp_path, "plans", "core-readers")
        assert res_sub.kind == selectors.MATCH_SUBSTRING
        assert [p.resolve() for p in res_sub.paths] == [p_id10.resolve()]

        # SQLite-backed resolve_tokens_across_types (_resolve_token_sqlite path)
        batch = selectors.resolve_tokens_across_types(
            tmp_path,
            ["plans"],
            [
                "43bim-tox82",
                "43BIMTOX82",
                " 43bimtox82\t",
                "99MU2H",
                "LegacySet",
                "43bim-tox82\n",
            ],
        )
        assert batch.used_sqlite is True
        expected_rel_id10 = f".aw/records/{id10_rel}"
        expected_rel_id6 = f".aw/records/{id6_rel}"

        for tok in ("43bim-tox82", "43BIMTOX82", "43bimtox82"):
            tr = batch.by_token[tok]
            assert tr.rel_paths == frozenset({expected_rel_id10}), tok
            assert tr.matched_ids == frozenset({"43bim-tox82"}), tok

        assert batch.by_token["99MU2H"].rel_paths == frozenset({expected_rel_id6})
        assert batch.by_token["99MU2H"].matched_ids == frozenset({"99mu2h"})
        assert batch.by_token["LegacySet"].rel_paths == frozenset({expected_rel_id6})
        assert batch.by_token["43bim-tox82\n"].rel_paths == frozenset()

    def test_declares_id6_filename_slot_and_review_ownership(
        self, tmp_path: Path
    ) -> None:
        plans_dir = tmp_path / ".aw" / "records" / "plans" / "pending"
        reviews_dir = tmp_path / ".aw" / "records" / "reviews"
        plans_dir.mkdir(parents=True, exist_ok=True)
        reviews_dir.mkdir(parents=True, exist_ok=True)

        plan = plans_dir / "20261127-artifact-ids-01-43bim-tox82-sample.ipd.md"
        plan.write_text(
            "---\nid: 43bim-tox82\nstatus: approved\n---\n# Plan\n",
            encoding="utf-8",
        )
        review = reviews_dir / "20261127-artifact-ids-01-43bim-tox82-sample.review.md"
        review.write_text(
            "---\nsubject: 43bim-tox82\nsubject_type: ipd\n---\n# Review\n",
            encoding="utf-8",
        )
        legacy_trap = (
            plans_dir / "20260817-1357-01-assess-bugs-leftover-remove-dataloss.ipd.md"
        )
        legacy_trap.write_text("# Legacy\n\n- Id: 97huf-for50\n", encoding="utf-8")

        assert selectors.declares_id6(plan, "43bim-tox82") is True
        assert selectors.declares_id6(plan, "43BIMTOX82") is False
        assert selectors.filename_slot_id6(plan) == "43bim-tox82"
        assert selectors.filename_slot_id6(review) == "43bim-tox82"
        # Preserve the legacy all-letter slug guard ("assess" has no digits).
        assert selectors.filename_slot_id6(legacy_trap) is None

        assert (
            selectors.id6_ownership(plan, "43bim-tox82") == selectors.OWNERSHIP_DECLARED
        )
        assert (
            selectors.id6_ownership(review, "43bim-tox82")
            == selectors.OWNERSHIP_REFERENCE
        )
