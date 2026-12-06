"""Behavioral, call-count, parity, and timing tests for attention selector resolution (IPD 20xap-hop99).

Verifies:
- Additive parameterized filters on ``artifact_meta.query`` (``types``, ``statuses``,
  ``match_legacy_raw_set``, ``path_contains``, ``include_invalid``) and empty-sequence short-circuits.
- Single-pass SQLite cross-type resolution in ``selectors.resolve_tokens_across_types`` with
  zero ``_iter_paths`` walks, standalone read-only purity (no ``index.db`` created on disk),
  exact per-type precedence, ``plans.LEGACY_MAP`` / ``LEGACY_GROUP``, ``@repo/`` paths, companion
  ``records_root``, Python-side ``st.type`` / predicate guards, and legacy fallback deduplication.
- Deduplicated selector resolution in ``attention.py`` (0 ``resolve_selectors`` calls on SQLite,
  at most 8 on legacy fallback instead of 24) and zero per-item ``Path.resolve()`` calls across
  ``filter_items_by_selectors``, ``selector_match_facts``, ``prune_drift_to_selection``, and
  ``directly_named_item_paths``.
- Sub-50 ms warm-cache selector resolution and filtering timing regression check.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import sqlite3
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_core as core
from agent_workflows import artifact_meta as meta
from agent_workflows import attention as att
from agent_workflows import plans as plans_mod
from agent_workflows import project_context as proj_ctx
from agent_workflows import selectors as sel
from agent_workflows.migrations import chain as _chain
from tests.record_builder import RecordBuilder


def _run_attention(root: Path, **kw) -> tuple[int, str, str]:
    base = dict(
        dir=str(root),
        format=None,
        check=False,
        selectors=[],
        no_color=True,
        all=False,
        long=False,
        types=[],
        status=[],
        priority=[],
        blocking=[],
        readiness=[],
        open_questions=False,
        agent=False,
        json=False,
        id6_only=False,
        paths=False,
        filenames=False,
        details=False,
        order_by=None,
        runs=False,
        active=False,
        not_active=False,
        run_status=[],
        arcive_state=[],
        active_state=[],
    )
    base.update(kw)
    args = argparse.Namespace(**base)
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = att.run(args)
    return rc, out.getvalue(), err.getvalue()


def _make_v2_repo(root: Path, *, num_extra_plans: int = 0) -> Path:
    """Create a metadata-v2 repository with plans, specs, backlog, walkthrough, roadmap, and comms."""
    cfg = root / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text(
        json.dumps({"schema_version": 2, "metadata_schema": 2}) + "\n",
        encoding="utf-8",
    )
    for sub in (
        "plans/pending",
        "plans/executed",
        "specs/draft",
        "backlog/open",
        "walkthroughs",
        "roadmaps",
        "comms/shared/inbox",
        "reviews",
    ):
        (root / ".aw" / "records" / sub).mkdir(parents=True, exist_ok=True)

    rb = RecordBuilder(root)
    rb.plan(
        title="Alpha Plan",
        when="2026-11-01",
        set="alphaset",
        order=1,
        slug="alpha-work",
        status="to-review",
        priority="high",
        id6="pln001",
        history=["- 2026-11-01 to-review (t): created."],
    )
    rb.plan(
        title="Beta Plan",
        when="2026-11-02",
        set="betaset",
        order=1,
        slug="beta-work",
        status="executed",
        disposition="executed",
        priority="low",
        id6="pln002",
        history=["- 2026-11-02 executed (t): done."],
    )
    rb.spec(
        title="Alpha Spec",
        when="2026-11-01",
        set="alphaset",
        order=1,
        slug="alpha-spec",
        status="draft",
        id6="spc001",
        history=["- 2026-11-01 draft (t): created."],
    )
    rb.backlog(
        id6="bkl001",
        status="open",
        set="alphaset",
        priority="medium",
        work_kind="bug",
        summary="Alpha backlog bug",
        when="2026-11-01",
        slug="alpha-bug",
    )
    rb.walkthrough(
        id6="wlk001",
        when="2026-11-01",
        set="alphaset",
        order=1,
        slug="alpha-walkthrough",
        body="# Walkthrough: alpha\n\nNarrative record.\n",
    )
    meta.create(
        "rdm001",
        "roadmap",
        {"set": "alphaset", "order": 1, "target_id": "pln001"},
        "# Roadmap: alpha\n\nRoadmap draft.\n",
        destination="roadmaps/20261101-alphaset-01-rdm001-alpha-roadmap.roadmap.md",
        project_context=meta.legacy_context(root),
        dry_run=False,
    )

    for idx in range(num_extra_plans):
        pid = f"p{idx:05d}"
        set_name = "alphaset" if idx % 10 == 0 else f"set{idx % 20}"
        rb.plan(
            title=f"Extra Plan {idx}",
            when="2026-11-03",
            set=set_name,
            order=(idx % 90) + 2,
            slug=f"extra-plan-{idx}",
            status="draft" if idx % 2 == 0 else "approved",
            priority="low",
            id6=pid,
            history=["- 2026-11-03 draft (t): created."],
        )

    return root


def _warm_cache(root: Path) -> None:
    """Populate the repository's on-disk `.aw/state/index.db` via the public query path."""
    ctx = meta.legacy_context(root)
    meta.query(project_context=ctx)


def _make_legacy_repo(root: Path) -> Path:
    """Create a pre-cutover legacy repository (no .aw/records/meta/ directory)."""
    _chain.write_metadata_schema(root, 2)
    plans_dir = root / ".agents" / "plans" / "pending"
    specs_dir = root / ".agents" / "docs" / "specs"
    plans_dir.mkdir(parents=True, exist_ok=True)
    specs_dir.mkdir(parents=True, exist_ok=True)

    (plans_dir / "20261101-legset-01-leg001-legacy-plan.ipd.md").write_text(
        "# IPD: Legacy Plan\n\n"
        "- Id: leg001\n"
        "- Status: draft\n"
        "- Set: legset\n"
        "- Order: 01\n\n"
        "## Workflow history\n"
        "- 2026-11-01 draft (t): created.\n",
        encoding="utf-8",
    )
    (specs_dir / "20261101-legset-01-lsp001-legacy-spec.spec.md").write_text(
        "# Spec: Legacy Spec\n\n"
        "- Id: lsp001\n"
        "- Status: draft\n"
        "- Set: legset\n\n"
        "## Workflow history\n"
        "- 2026-11-01 draft (t): created.\n",
        encoding="utf-8",
    )
    return root


def _make_companion_repo(base: Path) -> tuple[Path, Path]:
    """Create a target repo backed by an external companion records_root."""
    target = (base / "target_repo").resolve()
    companion = (base / "companion_store").resolve()
    records = companion / "records"
    (target / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (target / ".git").mkdir(parents=True, exist_ok=True)
    for sub in ("plans/pending", "specs/draft", "meta"):
        (records / sub).mkdir(parents=True, exist_ok=True)

    (target / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "metadata_schema": 2,
                "records_backend": "companion",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (target / ".aw" / "config" / "local.json").write_text(
        json.dumps({"companion_dir": str(companion)}) + "\n",
        encoding="utf-8",
    )
    ctx = proj_ctx.resolve_project_context(target_repo=str(target))
    meta.create(
        "cmp001",
        "ipd",
        {
            "title": "Companion Plan",
            "status": "draft",
            "set": "cmpset",
            "order": 1,
            "priority": "high",
        },
        "# IPD: Companion Plan\n\nCompanion body.\n",
        destination="plans/pending/20261101-cmpset-01-cmp001-companion.ipd.md",
        project_context=ctx,
        dry_run=False,
    )
    return target, records


class ArtifactMetaQueryFilterTests(unittest.TestCase):
    """E-01 / V-01: additive parameterized filters on artifact_meta.query."""

    def test_types_statuses_set_path_contains_and_include_invalid(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_v2_repo(Path(td))
            ctx = meta.legacy_context(root)

            # Seed an invalid (valid=0) orphan row and legacy_raw_status / legacy_raw_set values
            # directly in index.db after building it to verify exact SQLite filter semantics.
            _warm_cache(root)
            db_path = Path(ctx.logical_roots["state"]) / "index.db"
            conn = sqlite3.connect(str(db_path))
            try:
                conn.execute(
                    "UPDATE artifacts SET legacy_raw_status = ?, legacy_raw_set = ? WHERE id6 = ?",
                    ("pending", "`btset`", "pln001"),
                )
                conn.execute(
                    "INSERT INTO artifacts (id6, type, path, status, set_id, valid, id_derived) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        "inv001",
                        "ipd",
                        "plans/pending/20261101-invset-01-inv001-broken-case.ipd.md",
                        None,
                        "invset",
                        0,
                        0,
                    ),
                )
                conn.commit()
            finally:
                conn.close()

            with mock.patch.object(meta, "check_freshness", lambda *a, **kw: None):
                # Multi-type filter
                res_types = meta.query(project_context=ctx, types=["ipd", "spec"])
                self.assertEqual(
                    {r.id6 for r in res_types.rows}, {"pln001", "pln002", "spc001"}
                )
                self.assertIn("inv001", res_types.incomplete)

                # Empty types / statuses short-circuit to empty QueryResult with incomplete preserved
                res_empty_types = meta.query(project_context=ctx, types=[])
                self.assertEqual(res_empty_types.rows, [])
                self.assertIn("inv001", res_empty_types.incomplete)

                res_empty_statuses = meta.query(project_context=ctx, statuses=[])
                self.assertEqual(res_empty_statuses.rows, [])
                self.assertIn("inv001", res_empty_statuses.incomplete)

                # Multi-status matches both status and legacy_raw_status
                res_st = meta.query(
                    project_context=ctx,
                    statuses=["pending", "draft"],
                    types=["ipd", "spec"],
                )
                self.assertEqual({r.id6 for r in res_st.rows}, {"pln001", "spc001"})

                # match_legacy_raw_set=False vs True on verbatim backticked legacy_raw_set
                res_set_default = meta.query(project_context=ctx, set_id="`btset`")
                self.assertEqual(res_set_default.rows, [])
                res_set_legacy = meta.query(
                    project_context=ctx, set_id="`btset`", match_legacy_raw_set=True
                )
                self.assertEqual({r.id6 for r in res_set_legacy.rows}, {"pln001"})

                # path_contains is case-sensitive via INSTR(a.path, ?) > 0
                res_path = meta.query(project_context=ctx, path_contains="alpha-work")
                self.assertEqual({r.id6 for r in res_path.rows}, {"pln001"})
                res_path_case = meta.query(
                    project_context=ctx, path_contains="ALPHA-WORK"
                )
                self.assertEqual(res_path_case.rows, [])

                # include_invalid=False hides valid=0, include_invalid=True returns valid=0
                res_no_inv = meta.query(
                    project_context=ctx,
                    path_contains="broken-case",
                    include_invalid=False,
                )
                self.assertEqual(res_no_inv.rows, [])
                res_with_inv = meta.query(
                    project_context=ctx,
                    path_contains="broken-case",
                    include_invalid=True,
                )
                self.assertEqual({r.id6 for r in res_with_inv.rows}, {"inv001"})


class BatchSelectorResolverTests(unittest.TestCase):
    """E-02 / V-02: single-pass SQLite batch resolver, purity, precedence, and fallback."""

    def test_roadmaps_is_indexed_and_standalone_call_is_readonly_pure(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_v2_repo(Path(td))
            state_dir = root / ".aw" / "state"
            if state_dir.exists():
                shutil.rmtree(state_dir)
            db_path = state_dir / "index.db"
            self.assertFalse(db_path.exists())

            with (
                mock.patch.object(
                    sel, "resolve_selectors", wraps=sel.resolve_selectors
                ) as spy_rs,
                mock.patch.object(
                    sel, "_iter_paths", wraps=sel._iter_paths
                ) as spy_iter,
            ):
                batch = sel.resolve_tokens_across_types(
                    root, att._SELECTOR_RECORD_TYPES, ["rdm001", "alphaset", "rdm001"]
                )

            self.assertTrue(batch.used_sqlite)
            self.assertEqual(batch.tokens, ("rdm001", "alphaset"))
            self.assertEqual(spy_rs.call_count, 0)
            self.assertEqual(spy_iter.call_count, 0)
            # Read-only purity: index.db must not be created on disk by standalone calls
            self.assertFalse(db_path.exists())
            self.assertIn(
                ".aw/records/roadmaps/20261101-alphaset-01-rdm001-alpha-roadmap.roadmap.md",
                batch.by_token["rdm001"].rel_paths_by_type.get("roadmaps", ()),
            )
            self.assertIn("rdm001", batch.by_token["rdm001"].matched_ids)
            self.assertFalse(batch.by_token["rdm001"].all_raised)

            # Standalone attention helpers also stay read-only pure
            items, drift = att.scan(root)
            self.assertFalse(db_path.exists())
            att.filter_items_by_selectors(items, ["alphaset"], root)
            att.selector_match_facts(items, ["alphaset"], root, drift=drift)
            self.assertFalse(db_path.exists())

    def test_empty_record_types_sets_all_raised_false(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_v2_repo(Path(td))
            batch = sel.resolve_tokens_across_types(root, (), ["pln001"])
            self.assertFalse(batch.used_sqlite)
            self.assertFalse(batch.by_token["pln001"].all_raised)
            self.assertEqual(batch.by_token["pln001"].rel_paths, frozenset())

    def test_precedence_and_plans_legacy_status_and_monkeypatch_guards(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_v2_repo(Path(td))
            ctx = meta.legacy_context(root)
            _warm_cache(root)

            # Inject legacy_raw_status values and an unrecognized status for LEGACY_GROUP
            db_path = Path(ctx.logical_roots["state"]) / "index.db"
            conn = sqlite3.connect(str(db_path))
            try:
                conn.execute(
                    "UPDATE artifacts SET status = NULL, legacy_raw_status = ? WHERE id6 = ?",
                    ("pending", "pln001"),
                )
                conn.execute(
                    "UPDATE artifacts SET status = NULL, legacy_raw_status = ? WHERE id6 = ?",
                    ("done", "pln002"),
                )
                conn.execute(
                    "INSERT INTO artifacts (id6, type, path, status, legacy_raw_status, set_id, valid, id_derived) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        "leg999",
                        "ipd",
                        "plans/pending/20261101-unrec-01-leg999-mystery.ipd.md",
                        None,
                        "unrecognized-state",
                        "unrec",
                        1,
                        0,
                    ),
                )
                # Add a @repo/ stored path record
                conn.execute(
                    "INSERT INTO artifacts (id6, type, path, status, set_id, valid, id_derived) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        "rpo001",
                        "ipd",
                        "@repo/.agents/plans/pending/20261101-rposet-01-rpo001-repo-stored.ipd.md",
                        "draft",
                        "rposet",
                        1,
                        0,
                    ),
                )
                # Add stem vs substring pair in specs
                conn.execute(
                    "INSERT INTO artifacts (id6, type, path, status, set_id, valid, id_derived) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        "stm001",
                        "spec",
                        "specs/draft/20261101-stms-01-stm001-exact.spec.md",
                        "draft",
                        "stms",
                        0,
                        0,
                    ),
                )
                conn.execute(
                    "INSERT INTO artifacts (id6, type, path, status, set_id, valid, id_derived) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        "stm002",
                        "spec",
                        "specs/draft/20261101-stms-02-stm002-exact-extra.spec.md",
                        "draft",
                        "stms",
                        0,
                        0,
                    ),
                )
                conn.commit()
            finally:
                conn.close()

            with mock.patch.object(meta, "check_freshness", lambda *a, **kw: None):
                # plans.LEGACY_MAP aliases: pending -> to-review, done -> executed, plus LEGACY_GROUP
                batch = sel.resolve_tokens_across_types(
                    root,
                    ("plans", "specs"),
                    [
                        "to-review",
                        "executed",
                        plans_mod.LEGACY_GROUP,
                        "rpo001",
                        "20261101-stms-01-stm001-exact.spec",
                        "exact-extra",
                    ],
                )
                self.assertTrue(batch.used_sqlite)
                self.assertIn(
                    ".aw/records/plans/pending/20261101-alphaset-01-pln001-alpha-work.ipd.md",
                    batch.by_token["to-review"].rel_paths_by_type.get("plans", ()),
                )
                self.assertIn(
                    ".aw/records/plans/executed/20261102-betaset-01-pln002-beta-work.ipd.md",
                    batch.by_token["executed"].rel_paths_by_type.get("plans", ()),
                )
                self.assertIn(
                    ".aw/records/plans/pending/20261101-unrec-01-leg999-mystery.ipd.md",
                    batch.by_token[plans_mod.LEGACY_GROUP].rel_paths_by_type.get(
                        "plans", ()
                    ),
                )
                self.assertEqual(
                    batch.by_token["rpo001"].rel_paths_by_type.get("plans"),
                    (
                        ".agents/plans/pending/20261101-rposet-01-rpo001-repo-stored.ipd.md",
                    ),
                )
                # Stem beats substring on valid=0 rows
                self.assertEqual(
                    batch.by_token[
                        "20261101-stms-01-stm001-exact.spec"
                    ].rel_paths_by_type.get("specs"),
                    (".aw/records/specs/draft/20261101-stms-01-stm001-exact.spec.md",),
                )
                self.assertEqual(
                    batch.by_token["exact-extra"].rel_paths_by_type.get("specs"),
                    (
                        ".aw/records/specs/draft/20261101-stms-02-stm002-exact-extra.spec.md",
                    ),
                )

                # Monkeypatched query ignoring types/statuses/path_contains must not leak across types
                real_query = meta.query
                leaked_row = meta.State(
                    id6="lek001",
                    type="backlog",
                    status="open",
                    set_id="alphaset",
                    path="backlog/open/20261101-alphaset-01-lek001-leaked.backlog.md",
                    valid=1,
                )

                def _leaky_query(
                    *, project_context=None, include_fields=False, **filters
                ):
                    res = real_query(
                        project_context=project_context,
                        include_fields=include_fields,
                        **filters,
                    )
                    return meta.QueryResult(
                        list(res.rows) + [leaked_row], list(res.incomplete)
                    )

                with mock.patch.object(meta, "query", side_effect=_leaky_query):
                    guarded = sel.resolve_tokens_across_types(
                        root, ("plans",), ["alphaset"]
                    )
                self.assertNotIn(
                    "backlog", guarded.by_token["alphaset"].rel_paths_by_type
                )
                self.assertNotIn(
                    ".aw/records/backlog/open/20261101-alphaset-01-lek001-leaked.backlog.md",
                    guarded.by_token["alphaset"].rel_paths,
                )

    def test_traversal_override_and_malformed_selector_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_v2_repo(Path(td))
            with sel.search_limits(include_ignored=True):
                batch_ov = sel.resolve_tokens_across_types(root, ("plans",), ["pln001"])
            self.assertFalse(batch_ov.used_sqlite)
            self.assertIn(
                ".aw/records/plans/pending/20261101-alphaset-01-pln001-alpha-work.ipd.md",
                batch_ov.by_token["pln001"].rel_paths,
            )

            # When resolution raises for every record type -> all_raised=True and facts.invalid carries token
            with (
                mock.patch.object(meta, "query", side_effect=ValueError("malformed")),
                mock.patch.object(
                    sel, "resolve_selectors", side_effect=ValueError("malformed")
                ),
            ):
                batch_bad = sel.resolve_tokens_across_types(
                    root, att._SELECTOR_RECORD_TYPES, ["bad-selector"]
                )
            self.assertTrue(batch_bad.by_token["bad-selector"].all_raised)

            items, drift = att.scan(root)
            with (
                mock.patch.object(meta, "query", side_effect=ValueError("malformed")),
                mock.patch.object(
                    sel, "resolve_selectors", side_effect=ValueError("malformed")
                ),
            ):
                facts = att.selector_match_facts(
                    items, ["bad-selector"], root, drift=drift
                )
            self.assertIn("bad-selector", facts.invalid)
            self.assertIn("bad-selector", facts.unmatched)

            # Raising for only one record type (not all) keeps all_raised=False
            spec_file = (
                root
                / ".aw"
                / "records"
                / "specs"
                / "draft"
                / "20261101-alphaset-01-spc001-alpha-spec.spec.md"
            )

            def _fail_plans_only(repo_root, rt, toks):
                if rt == "plans":
                    raise ValueError("plans failed")
                return [spec_file]

            with (
                mock.patch.object(
                    meta, "query", side_effect=ValueError("query failed")
                ),
                mock.patch.object(
                    sel, "resolve_selectors", side_effect=_fail_plans_only
                ),
            ):
                batch_partial = sel.resolve_tokens_across_types(
                    root, ("plans", "specs"), ["spc001"]
                )
            self.assertFalse(batch_partial.by_token["spc001"].all_raised)


class AttentionDeduplicationAndPathResolveTests(unittest.TestCase):
    """E-03, E-04 / V-03, V-04: call-count deduplication, zero per-item Path.resolve, parity."""

    def test_attention_run_sqlite_zero_resolve_selectors_and_zero_iter_paths(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_v2_repo(Path(td))
            with (
                mock.patch.object(
                    sel, "resolve_selectors", wraps=sel.resolve_selectors
                ) as spy_rs,
                mock.patch.object(
                    sel, "_iter_paths", wraps=sel._iter_paths
                ) as spy_iter,
            ):
                rc, out, err = _run_attention(root, selectors=["alphaset"])
            self.assertEqual(rc, 0, msg=err)
            self.assertIn("pln001", out)
            self.assertIn("spc001", out)
            self.assertIn("bkl001", out)
            self.assertEqual(spy_rs.call_count, 0)
            self.assertEqual(spy_iter.call_count, 0)

    def test_attention_run_legacy_fallback_resolves_once_per_type(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_legacy_repo(Path(td))
            with mock.patch.object(
                sel, "resolve_selectors", wraps=sel.resolve_selectors
            ) as spy_rs:
                rc, out, err = _run_attention(root, selectors=["legset"])
            self.assertIn(rc, (0, 1), msg=err)
            self.assertEqual(err, "")
            self.assertIn("leg001", out)
            self.assertIn("lsp001", out)
            # Exactly 8 calls (1 per record type), never 24
            self.assertEqual(spy_rs.call_count, len(att._SELECTOR_RECORD_TYPES))

    def test_excluded_trees_indexed_and_non_indexed_plus_vocab_and_drift(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_v2_repo(Path(td))
            # Add a non-indexed excluded record in comms and reviews
            comms_file = (
                root
                / ".aw"
                / "records"
                / "comms"
                / "shared"
                / "inbox"
                / "20261101-cmm001-msg.md"
            )
            comms_file.write_text(
                "# Comm\n\n- Id: cmm001\n\nHello.\n", encoding="utf-8"
            )
            rev_file = (
                root / ".aw" / "records" / "reviews" / "20261101-rev001-plan.review.md"
            )
            rev_file.write_text("# Review\n\n- Subject-Id: pln001\n", encoding="utf-8")

            # Excluded indexed tree (walkthroughs) reuses batch without resolve_selectors on indexed trees
            called_types: list[str] = []
            orig_rs = sel.resolve_selectors

            def _track_rs(repo_root, rt, toks):
                called_types.append(rt)
                return orig_rs(repo_root, rt, toks)

            with mock.patch.object(sel, "resolve_selectors", side_effect=_track_rs):
                rc_wlk, _out_wlk, err_wlk = _run_attention(root, selectors=["wlk001"])
            self.assertEqual(rc_wlk, 0)
            self.assertIn("walkthroughs", err_wlk)
            # Only non-indexed excluded trees (comms, docs-prompts, reviews) may hit resolve_selectors
            for indexed_rt in att._SELECTOR_RECORD_TYPES:
                self.assertNotIn(indexed_rt, called_types)

            # Excluded non-indexed tree (comms) still explains cleanly
            rc_cmm, _out_cmm, err_cmm = _run_attention(root, selectors=["cmm001"])
            self.assertEqual(rc_cmm, 0)
            self.assertIn("comms", err_cmm)

            # Excluded non-indexed tree (reviews) still explains cleanly
            rc_rev, _out_rev, err_rev = _run_attention(root, selectors=["rev001"])
            self.assertEqual(rc_rev, 0)
            self.assertIn("reviews", err_rev)

            # Standing vocabulary exemption
            rc_voc, _out_voc, err_voc = _run_attention(root, selectors=["reusable"])
            self.assertEqual(rc_voc, 0)
            self.assertEqual(err_voc, "")

            # Unresolved selector refusal (exit 2)
            rc_bad, _out_bad, err_bad = _run_attention(root, selectors=["zzzzzz"])
            self.assertEqual(rc_bad, att.EXIT_UNRESOLVED_SELECTOR)
            self.assertIn("zzzzzz", err_bad)

            # Malformed-artifact drift location matching
            items, _ = att.scan(root)
            fake_drift = [
                core.Drift(
                    ".aw/records/plans/pending/20261101-brk-01-brk999-missing-status.ipd.md",
                    "attention.missing-status",
                    "missing status",
                )
            ]
            facts = att.selector_match_facts(items, ["brk999"], root, drift=fake_drift)
            self.assertIn("brk999", facts.matched)
            self.assertEqual(facts.unmatched, ())

            # Tree, attention class, priority, relative path, and multi-token union parity
            self.assertEqual(
                {it.id for it in att.filter_items_by_selectors(items, ["specs"], root)},
                {"spc001"},
            )
            self.assertEqual(
                {it.id for it in att.filter_items_by_selectors(items, ["done"], root)},
                {"pln002"},
            )
            self.assertEqual(
                {it.id for it in att.filter_items_by_selectors(items, ["high"], root)},
                {"pln001"},
            )
            self.assertEqual(
                {
                    it.id
                    for it in att.filter_items_by_selectors(
                        items,
                        [
                            ".aw/records/specs/draft/20261101-alphaset-01-spc001-alpha-spec.spec.md"
                        ],
                        root,
                    )
                },
                {"spc001"},
            )
            self.assertEqual(
                {
                    it.id
                    for it in att.filter_items_by_selectors(
                        items, ["pln001", "bkl001"], root
                    )
                },
                {"pln001", "bkl001"},
            )

    def test_zero_per_item_path_resolve_calls_constant_across_5_vs_50_items(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            real_root = _make_v2_repo(base / "small", num_extra_plans=5)
            link_root = base / "small_link"
            os.symlink(real_root, link_root)

            large_root = _make_v2_repo(base / "large", num_extra_plans=50)
            # Warm both caches so we measure selector/filter/prune/direct path operations cleanly
            for r in (real_root, large_root):
                _warm_cache(r)

            items_small, _ = att.scan(link_root)
            items_large, _ = att.scan(large_root)
            self.assertGreaterEqual(len(items_small), 5)
            self.assertGreaterEqual(len(items_large), 50)

            drift_small = [
                core.Drift(it.path, "attention.missing-status", "test")
                for it in items_small
            ]
            drift_large = [
                core.Drift(it.path, "attention.missing-status", "test")
                for it in items_large
            ]

            def _measure_resolves(
                repo: Path, items: list[att.Item], drift: list[core.Drift]
            ):
                batch = sel.resolve_tokens_across_types(
                    repo, att._SELECTOR_RECORD_TYPES, ["alphaset"]
                )
                abs_target = str((repo / items[0].path).resolve())
                counts: dict[str, int] = {}
                orig_resolve = Path.resolve

                def _count_fn(label: str, fn):
                    c = 0

                    def _wrapped(self_p, *a, **kw):
                        nonlocal c
                        c += 1
                        return orig_resolve(self_p, *a, **kw)

                    with mock.patch.object(Path, "resolve", _wrapped):
                        res = fn()
                    counts[label] = c
                    return res

                f_items = _count_fn(
                    "filter",
                    lambda: att.filter_items_by_selectors(
                        items, ["alphaset"], repo, resolved=batch
                    ),
                )
                facts = _count_fn(
                    "facts",
                    lambda: att.selector_match_facts(
                        items, ["alphaset"], repo, drift=drift, resolved=batch
                    ),
                )
                pruned = _count_fn(
                    "prune",
                    lambda: att.prune_drift_to_selection(drift, f_items, repo),
                )
                direct_rel = _count_fn(
                    "direct_rel",
                    lambda: att.directly_named_item_paths(
                        items, ["./" + items[0].path.replace("/", "\\")], repo
                    ),
                )
                direct_abs = _count_fn(
                    "direct_abs",
                    lambda: att.directly_named_item_paths(items, [abs_target], repo),
                )
                return counts, f_items, facts, pruned, direct_rel, direct_abs

            c_small, f_small, facts_small, p_small, dr_small, da_small = (
                _measure_resolves(link_root, items_small, drift_small)
            )
            c_large, f_large, facts_large, p_large, dr_large, da_large = (
                _measure_resolves(large_root, items_large, drift_large)
            )

            # filter_items_by_selectors, selector_match_facts, and prune_drift_to_selection
            # execute ZERO Path.resolve() calls for repo-relative items regardless of item count
            self.assertEqual(c_small["filter"], 0)
            self.assertEqual(c_large["filter"], 0)
            self.assertEqual(c_small["facts"], 0)
            self.assertEqual(c_large["facts"], 0)
            self.assertEqual(c_small["prune"], 0)
            self.assertEqual(c_large["prune"], 0)

            # directly_named_item_paths executes O(1) root/token resolves independent of item count
            self.assertEqual(c_small["direct_rel"], c_large["direct_rel"])
            self.assertEqual(c_small["direct_abs"], c_large["direct_abs"])
            self.assertLessEqual(c_large["direct_abs"], 4)

            # Behavioral assertions on symlinked repo_root, ./ prefix, and backslashes
            self.assertGreaterEqual(len(f_small), 3)
            self.assertGreaterEqual(len(f_large), 3)
            self.assertIn("alphaset", facts_small.matched)
            self.assertIn("alphaset", facts_large.matched)
            self.assertEqual(len(p_small), len(drift_small))
            self.assertEqual(len(p_large), len(drift_large))
            self.assertIn(items_small[0].path, dr_small)
            self.assertIn(items_small[0].path, da_small)
            self.assertIn(items_large[0].path, dr_large)
            self.assertIn(items_large[0].path, da_large)

    def test_companion_external_records_root_sqlite_and_fallback_and_direct_paths(self):
        with tempfile.TemporaryDirectory() as td:
            target, records = _make_companion_repo(Path(td))
            items, _drift = att.scan(target)
            self.assertEqual(len(items), 1)
            expected_rel = (
                ".aw/records/plans/pending/20261101-cmpset-01-cmp001-companion.ipd.md"
            )
            self.assertEqual(items[0].path, expected_rel)

            # SQLite path on companion records_root
            batch_sql = sel.resolve_tokens_across_types(
                target, att._SELECTOR_RECORD_TYPES, ["cmpset"]
            )
            self.assertTrue(batch_sql.used_sqlite)
            self.assertIn(expected_rel, batch_sql.by_token["cmpset"].rel_paths)

            filtered = att.filter_items_by_selectors(
                items, ["cmpset"], target, resolved=batch_sql
            )
            self.assertEqual([it.id for it in filtered], ["cmp001"])

            # Fallback path on companion records_root (triggered via traversal override)
            with sel.search_limits(include_ignored=True):
                batch_fb = sel.resolve_tokens_across_types(
                    target, ("plans",), ["cmpset"]
                )
            self.assertFalse(batch_fb.used_sqlite)
            self.assertIn(expected_rel, batch_fb.by_token["cmpset"].rel_paths)

            # directly_named_item_paths matches absolute companion file path with zero per-item resolves
            comp_abs = str(
                (
                    records / "plans/pending/20261101-cmpset-01-cmp001-companion.ipd.md"
                ).resolve()
            )
            direct = att.directly_named_item_paths(items, [comp_abs], target)
            self.assertEqual(direct, {expected_rel})


class SelectorTimingRegressionTests(unittest.TestCase):
    """E-05 / V-05: warm-cache selector resolution + filtering stays well under < 50 ms."""

    def test_warm_cache_selection_and_filtering_under_50ms(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_v2_repo(Path(td), num_extra_plans=120)
            ctx = meta.legacy_context(root)
            _warm_cache(root)
            items, drift = att.scan(root)
            self.assertGreaterEqual(len(items), 120)

            with meta.scan_once(), meta.ephemeral_if_uninitialized():
                # Prime connection & freshness inside scan_once
                _ = meta.query(project_context=ctx, id6="pln001")

                t0 = time.perf_counter()
                batch = sel.resolve_tokens_across_types(
                    root, att._SELECTOR_RECORD_TYPES, ["alphaset"]
                )
                facts = att.selector_match_facts(
                    items, ["alphaset"], root, drift=drift, resolved=batch
                )
                filtered = att.filter_items_by_selectors(
                    items, ["alphaset"], root, resolved=batch
                )
                _ = att.prune_drift_to_selection(drift, filtered, root)
                _ = att.directly_named_item_paths(filtered, ["alphaset"], root)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0

            self.assertTrue(batch.used_sqlite)
            self.assertIn("alphaset", facts.matched)
            self.assertGreaterEqual(len(filtered), 12)
            self.assertLess(
                elapsed_ms,
                50.0,
                f"Warm-cache selector resolution + filtering took {elapsed_ms:.2f} ms (>= 50 ms)",
            )


if __name__ == "__main__":
    unittest.main()
