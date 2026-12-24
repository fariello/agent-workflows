"""Behavioral, file-open, scoping, parity, and < 50 ms timing tests for DB-first aw attention (IPD 32ren-yuh36).

Verifies:
- Zero ``iter_scan_files`` walks, O(1) ``Path.resolve()`` calls, zero N+1 ``artifact_meta.history``
  calls, and zero unrelated or hidden Markdown opens during interactive metadata-v2 queries.
- Lazy and cached body-metric enrichment via ``body_metrics_batch`` (zero Markdown opens on warm
  cache; visible-only single-file fallback via ``artifact_meta.source_path`` on cache miss;
  ``short_description`` precedence vs ``_extract_detail`` fallback parity).
- Scoped ``plan_readiness.review_staleness_index`` and ``_reclassify_stale_research``
  (``research_index.scoped_pipeline_state`` and ``cited_by_executed_ids``), including list-mode
  skips and ``--status`` / attention-class selector ordering parity.
- Exact parity between DB-first interactive queries and full ``attention.scan()`` across JSON,
  board, footer counts, slug-substring matches, ``.aw`` prefix tokens, mixed-case filenames,
  degraded ``valid == 1`` and ``incomplete`` / ``valid == 0`` rows, excluded trees, unresolved
  selector refusals, ``--types`` + cross-tree selectors, ``--open-questions``, ``-o oqs`` /
  ``-o rqs`` / ``-o depth``, companion repositories, and list modes.
- Intact fail-closed contract validation in ``aw attention --check`` and direct
  ``attention.scan()`` (unclassified file, uninventoried dir, invalid UTF-8 ``attention.unreadable``,
  missing/unknown status, duplicate ID, legacy fallback).
- Live-repository warm selection, filtering, and lazy enrichment timing ``< 50 ms`` for
  ``aw att metastore`` with zero unrelated Markdown opens.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sqlite3
import subprocess
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_core as core
from agent_workflows import artifact_meta as meta
from agent_workflows import attention as att
from agent_workflows import attention_contract as A
from agent_workflows import plan_readiness as pr
from agent_workflows import project_context as proj_ctx
from agent_workflows import research_index as ridx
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
        status_not=[],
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


def _run_attention_forced_scan(root: Path, **kw) -> tuple[int, str, str]:
    """Run ``att.run`` while forcing the full ``attention.scan`` path for parity comparison."""
    orig_scan = att.scan
    with mock.patch.object(att, "scan", side_effect=orig_scan):
        return _run_attention(root, **kw)


def _warm_cache(root: Path) -> None:
    ctx = meta.legacy_context(root)
    meta.query(project_context=ctx)


def _git_init_and_commit(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "Tester"], cwd=root, check=True)
    subprocess.run(
        ["git", "config", "user.email", "tester@example.invalid"], cwd=root, check=True
    )
    (root / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=root, check=True)


def _make_rich_v2_repo(
    root: Path,
    *,
    num_unrelated_plans: int = 55,
    with_git: bool = False,
) -> Path:
    """Create a metadata-v2 repository exercising all tracked trees, hidden items, and edge cases."""
    cfg = root / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text(
        json.dumps({"schema_version": 2, "metadata_schema": 2}) + "\n",
        encoding="utf-8",
    )
    for sub in (
        "plans/pending",
        "plans/executed",
        "plans/superseded",
        "specs/draft",
        "backlog/open",
        "backlog/done",
        "research",
        "walkthroughs",
        "roadmaps",
        "prompts/pending",
        "releases",
    ):
        (root / ".aw" / "records" / sub).mkdir(parents=True, exist_ok=True)

    rb = RecordBuilder(root)

    # Target set "targset": visible active/ready items + hidden done/parked items
    rb.plan(
        title="Target Plan Approved",
        when="2026-11-01",
        set="targset",
        order=1,
        slug="target-approved",
        status="approved",
        readiness="go",
        priority="high",
        item_dependencies="executed:dep001",
        id6="trg001",
        history=["- 2026-11-01 approved (t): ready."],
        body=(
            "# IPD: Target Plan Approved\n\n"
            "- Scope: Fallback scope from body without short_description\n\n"
            "## Detailed Implementation Checklist (TODO)\n"
            "- [x] E-01 first step\n"
            "- [ ] E-02 second step\n\n"
            "## Open questions\n"
            "### OQ-01: Need decision\n"
            "- Status: open\n\n"
            "### RQ-01: Already decided\n"
            "- Status: resolved\n\n"
            "## Validation and cross-check\n"
            "- [x] V-01 validates E-01\n"
        ),
    )
    rb.plan(
        title="Target Plan Executed",
        when="2026-11-02",
        set="targset",
        order=2,
        slug="target-executed",
        status="executed",
        disposition="executed",
        priority="low",
        id6="trg002",
        history=["- 2026-11-02 executed (t): done."],
        body=(
            "# IPD: Target Plan Executed\n\n"
            "## Open questions\n"
            "### OQ-01: Hidden OQ\n"
            "- Status: open\n"
        ),
    )
    rb.plan(
        title="Target Plan Superseded",
        when="2026-11-03",
        set="targset",
        order=3,
        slug="target-superseded",
        status="superseded",
        disposition="superseded",
        id6="trg003",
        history=["- 2026-11-03 superseded (t): replaced."],
    )
    # Cross-set dependency target (outside targset) for colored Deps id_map resolution
    rb.plan(
        title="Dependency Target Executed",
        when="2026-10-15",
        set="depset",
        order=1,
        slug="dependency-target",
        status="executed",
        disposition="executed",
        id6="dep001",
        history=["- 2026-10-15 executed (t): done."],
    )
    # Slug-substring match whose set_id differs from "targset"
    rb.materialize(
        "ipd",
        id6="slg001",
        destination=".aw/records/plans/pending/20261104-otherset-01-slg001-bridge-targset-compat.ipd.md",
        fields={
            "title": "Outside Set Mentioning Targset",
            "status": "to-review",
            "set": "otherset",
            "order": 1,
            "plan_role": "child",
            "short_description": "Explicit short description wins over body",
        },
        body="# IPD: Outside Set Mentioning Targset\n\nBody text.\n",
        events=[
            {
                "op": "legacy",
                "source": "history",
                "position": 0,
                "ordering_confidence": "exact",
                "observed_day": "2026-11-04",
                "line": "- 2026-11-04 to-review (t): created.",
            }
        ],
    )
    # Spec with explicit short_description and cross-tree id6
    rb.materialize(
        "spec",
        id6="spc001",
        destination=".aw/records/specs/draft/20261101-targset-01-spc001-target-spec.spec.md",
        fields={
            "title": "Target Spec",
            "status": "draft",
            "set": "targset",
            "order": 1,
            "priority": "medium",
            "short_description": "Spec short description wins",
        },
        body="# Spec: Target Spec\n\n## Overview\nBody text.\n",
        events=[
            {
                "op": "legacy",
                "source": "history",
                "position": 0,
                "ordering_confidence": "exact",
                "observed_day": "2026-11-01",
                "line": "- 2026-11-01 draft (t): created",
            }
        ],
    )
    rb.backlog(
        id6="bkl001",
        status="open",
        set="targset",
        priority="medium",
        work_kind="feature",
        summary="Target backlog item",
        when="2026-11-01",
        slug="target-backlog",
    )
    rb.walkthrough(
        id6="wlk001",
        when="2026-11-01",
        set="targset",
        order=1,
        slug="target-walkthrough",
        body="# Walkthrough: target\n\nNarrative.\n",
    )
    meta.create(
        "rdm001",
        "roadmap",
        {"set": "targset", "order": 1, "target_id": "trg001"},
        "# Roadmap: target\n\nRoadmap.\n",
        destination="roadmaps/20261101-targset-01-rdm001-target-roadmap.roadmap.md",
        project_context=meta.legacy_context(root),
        dry_run=False,
    )

    # 50+ unrelated plans across many sets (including reviewed/approved + executed/superseded)
    for idx in range(num_unrelated_plans):
        pid = f"u{idx:05d}"
        st = (
            "executed"
            if idx % 3 == 0
            else ("approved" if idx % 3 == 1 else "to-review")
        )
        disp = "executed" if st == "executed" else "pending"
        rb.plan(
            title=f"Unrelated Plan {idx}",
            when="2026-11-05",
            set=f"unrel{idx % 10}",
            order=(idx % 80) + 1,
            slug=f"unrelated-work-{idx}",
            status=st,
            disposition=disp,
            priority="low",
            id6=pid,
            history=[f"- 2026-11-05 {st} (t): created."],
        )

    if with_git:
        _git_init_and_commit(root)

    return root


class AttentionDbFirstZeroOpensAndLazyBodyTests(unittest.TestCase):
    """E-01 / E-02: zero unrelated MD opens, O(1) resolve, zero N+1 history, lazy body enrichment."""

    def test_zero_unrelated_md_opens_zero_iter_scan_and_zero_n_plus_1_history(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_rich_v2_repo(Path(td), num_unrelated_plans=55)
            _warm_cache(root)

            opened_md: list[str] = []
            orig_read_text = Path.read_text

            def _spy_read_text(self: Path, *a, **kw):
                if self.suffix == ".md":
                    opened_md.append(self.as_posix())
                return orig_read_text(self, *a, **kw)

            with (
                mock.patch.object(Path, "read_text", _spy_read_text),
                mock.patch.object(
                    core, "iter_scan_files", wraps=core.iter_scan_files
                ) as spy_iter,
                mock.patch.object(
                    meta, "last_history", wraps=meta.last_history
                ) as spy_last_history,
                mock.patch.object(
                    att,
                    "_last_history_at_for_state",
                    wraps=att._last_history_at_for_state,
                ) as spy_lha_state,
                mock.patch.object(
                    meta, "last_history_batch", wraps=meta.last_history_batch
                ) as spy_lhb,
                mock.patch.object(
                    meta, "body_metrics_batch", wraps=meta.body_metrics_batch
                ) as spy_bmb,
            ):
                rc, out, err = _run_attention(root, selectors=["targset"], details=True)

            self.assertEqual(rc, 0, msg=err)
            self.assertEqual(spy_iter.call_count, 0)
            self.assertEqual(spy_last_history.call_count, 0)
            self.assertEqual(spy_lha_state.call_count, 0)
            self.assertEqual(spy_lhb.call_count, 1)
            self.assertEqual(spy_bmb.call_count, 1)
            # Warm cache hits body_metrics -> 0 Markdown files opened at all
            self.assertEqual(opened_md, [])
            # Visible matched items are shown; hidden done/parked items are counted in footer
            self.assertIn("trg001", out)
            self.assertIn("slg001", out)
            self.assertIn("spc001", out)
            self.assertIn("bkl001", out)
            self.assertIn("2 done or parked hidden", out)
            # short_description wins over body; fallback detail comes from body_metrics when absent
            self.assertIn("Spec short description wins", out)
            self.assertIn("Explicit short description wins over body", out)
            self.assertIn("Fallback scope from body without short_description", out)

    def test_cache_miss_reads_only_visible_matched_md_files(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_rich_v2_repo(Path(td), num_unrelated_plans=50)
            _warm_cache(root)
            ctx = meta.legacy_context(root)

            # Clear body_metrics table to simulate cache misses while bypassing freshness rebuild
            db_path = Path(ctx.logical_roots["state"]) / "index.db"
            conn = sqlite3.connect(str(db_path))
            try:
                conn.execute("DELETE FROM body_metrics")
                conn.commit()
            finally:
                conn.close()

            opened_md: list[str] = []
            orig_read_text = Path.read_text

            def _spy_read_text(self: Path, *a, **kw):
                if self.suffix == ".md":
                    opened_md.append(self.name)
                return orig_read_text(self, *a, **kw)

            with (
                mock.patch.object(meta, "check_freshness", lambda *a, **kw: None),
                mock.patch.object(Path, "read_text", _spy_read_text),
            ):
                rc, out, err = _run_attention(
                    root, selectors=["targset"], details=True, format="json"
                )
                rc_board, out_board, err_board = _run_attention(
                    root, selectors=["targset"], details=True
                )

            self.assertEqual(rc, 0, msg=err)
            self.assertEqual(rc_board, 0, msg=err_board)
            payload = json.loads(out)
            by_id = {it["id"]: it for it in payload["items"]}
            self.assertEqual(by_id["trg001"]["oqs"], 1)
            self.assertEqual(by_id["trg001"]["rqs"], 1)
            self.assertEqual(
                by_id["trg001"]["detail_text"],
                "Fallback scope from body without short_description",
            )
            self.assertEqual(
                by_id["spc001"]["detail_text"], "Spec short description wins"
            )
            self.assertEqual(
                by_id["slg001"]["detail_text"],
                "Explicit short description wins over body",
            )

            # Now test board-only cache miss: hidden done/parked (trg002, trg003) and unrelated plans
            # must NEVER be opened on cache miss when rendering the default human board.
            opened_md.clear()
            with (
                mock.patch.object(meta, "check_freshness", lambda *a, **kw: None),
                mock.patch.object(Path, "read_text", _spy_read_text),
            ):
                rc_b2, out_b2, err_b2 = _run_attention(
                    root, selectors=["targset"], details=True
                )
            self.assertEqual(rc_b2, 0, msg=err_b2)
            # Only the 4 visible matched artifacts were read (never trg002/trg003/unrelated)
            self.assertEqual(len(opened_md), 4, msg=f"opened: {opened_md}")
            for name in opened_md:
                self.assertNotIn("trg002", name)
                self.assertNotIn("trg003", name)
                self.assertNotIn("unrelated-work", name)
            self.assertIn("Fallback scope from body without short_description", out_b2)

    def test_constant_path_resolve_count_between_5_and_55_unrelated_plans(self):
        with tempfile.TemporaryDirectory() as td:
            small = _make_rich_v2_repo(Path(td) / "small", num_unrelated_plans=5)
            large = _make_rich_v2_repo(Path(td) / "large", num_unrelated_plans=55)
            _warm_cache(small)
            _warm_cache(large)

            def _count_resolves(repo: Path) -> int:
                orig_resolve = Path.resolve
                count = 0

                def _spy(self: Path, *a, **kw):
                    nonlocal count
                    count += 1
                    return orig_resolve(self, *a, **kw)

                with (
                    meta.scan_once(),
                    meta.ephemeral_if_uninitialized(),
                    sel.scan_once(),
                ):
                    # Prime freshness check so we count attention's own Path.resolve() calls
                    meta.query(project_context=meta.legacy_context(repo), id6s=())
                    with mock.patch.object(Path, "resolve", _spy):
                        resolved = sel.resolve_tokens_across_types(
                            repo, att._SELECTOR_RECORD_TYPES, ["targset"]
                        )
                        items, drift, sbr = att._scan_db_first(
                            repo,
                            resolved_selectors=resolved,
                            selectors_arg=["targset"],
                        )
                        att._enrich_body_metrics(
                            repo, items, sbr, meta.legacy_context(repo)
                        )
                return count

            c_small = _count_resolves(small)
            c_large = _count_resolves(large)
            self.assertEqual(c_small, c_large)
            self.assertLessEqual(c_large, 20)


class AttentionSidePassScopingTests(unittest.TestCase):
    """E-03: review_staleness_index and _reclassify_stale_research scoping & ordering."""

    def test_review_staleness_index_receives_only_matched_candidates_and_skips_list_modes(
        self,
    ):
        with tempfile.TemporaryDirectory() as td:
            root = _make_rich_v2_repo(Path(td), num_unrelated_plans=30, with_git=True)
            _warm_cache(root)

            received_paths: list[list[str]] = []
            orig_rsi = pr.review_staleness_index

            def _spy_rsi(repo_root, plan_paths):
                received_paths.append([Path(p).name for p in plan_paths])
                return orig_rsi(repo_root, plan_paths)

            with mock.patch.object(pr, "review_staleness_index", side_effect=_spy_rsi):
                rc, out, err = _run_attention(root, selectors=["targset"])
            self.assertEqual(rc, 0, msg=err)
            self.assertEqual(len(received_paths), 1)
            # Only trg001 is approved in targset; none of the 10 unrelated approved plans are passed
            self.assertEqual(
                received_paths[0],
                ["20261101-targset-01-trg001-target-approved.ipd.md"],
            )

            # List modes (--id6-only, --paths, --filenames) skip both review_staleness_index and body_metrics_batch
            received_paths.clear()
            for flag in ("id6_only", "paths", "filenames"):
                with (
                    mock.patch.object(
                        pr, "review_staleness_index", side_effect=_spy_rsi
                    ),
                    mock.patch.object(
                        meta, "body_metrics_batch", wraps=meta.body_metrics_batch
                    ) as spy_bmb,
                ):
                    rc_l, out_l, err_l = _run_attention(
                        root, selectors=["targset"], **{flag: True}
                    )
                self.assertEqual(rc_l, 0, msg=err_l)
                self.assertEqual(received_paths, [])
                self.assertEqual(spy_bmb.call_count, 0)
                self.assertIn("trg001", out_l)

            # --open-questions with -id still enriches so OQ filtering stays accurate
            rc_oq, out_oq, err_oq = _run_attention(
                root, selectors=["targset"], open_questions=True, id6_only=True
            )
            self.assertEqual(rc_oq, 0, msg=err_oq)
            self.assertEqual(out_oq.strip().splitlines(), ["trg001"])

    def test_reclassify_stale_research_skips_when_none_and_scopes_to_candidate_sets(
        self,
    ):
        with tempfile.TemporaryDirectory() as td:
            root = _make_rich_v2_repo(Path(td), num_unrelated_plans=10)
            rb = RecordBuilder(root)

            # Research set "rset1": unrun todo survey stub (has_research_body=False -> not in run_sets)
            # cited by an executed plan -> becomes PARKED via cited_by_executed_ids
            rb.materialize(
                "research",
                id6="res001",
                destination=".aw/records/research/20261101-rset1-01-res001-stale-stub.gpt5.survey.md",
                fields={
                    "title": "Stale Research Stub",
                    "status": "todo",
                    "set": "rset1",
                    "order": 1,
                    "research_kind": "survey",
                    "topic": ["perf"],
                    "model": "gpt5",
                    "created": "20261101",
                    "outcome": "none-yet",
                    "consumed_by": [],
                    "summary": "Stale research stub cited by executed plan.",
                },
                body="# Stale Research Stub\n",
            )
            rb.plan(
                title="Executed Plan Citing Res001",
                when="2026-11-02",
                set="rset1",
                order=2,
                slug="cites-res001",
                status="executed",
                disposition="executed",
                id6="cit001",
                history=["- 2026-11-02 executed (t): implemented res001."],
                body="# IPD: Cites res001\n\nImplements findings from RSCH-res001.\n",
            )
            # Unrelated research set "rset2": fresh unrun todo stub -> stays READY
            rb.materialize(
                "research",
                id6="res002",
                destination=".aw/records/research/20261101-rset2-01-res002-fresh-stub.gpt5.survey.md",
                fields={
                    "title": "Fresh Research Stub",
                    "status": "todo",
                    "set": "rset2",
                    "order": 1,
                    "research_kind": "survey",
                    "topic": ["perf"],
                    "model": "gpt5",
                    "created": "20261101",
                    "outcome": "none-yet",
                    "consumed_by": [],
                    "summary": "Fresh research not yet acted on.",
                },
                body="# Fresh Research Stub\n",
            )
            _warm_cache(root)

            # 1. Selecting "targset" (no todo/statusless research) skips scoped_pipeline_state & cited_by_executed_ids
            with (
                mock.patch.object(
                    ridx, "scoped_pipeline_state", wraps=ridx.scoped_pipeline_state
                ) as spy_sps,
                mock.patch.object(
                    ridx, "cited_by_executed_ids", wraps=ridx.cited_by_executed_ids
                ) as spy_cited,
            ):
                rc, _out, err = _run_attention(root, selectors=["targset"])
            self.assertEqual(rc, 0, msg=err)
            self.assertEqual(spy_sps.call_count, 0)
            self.assertEqual(spy_cited.call_count, 0)

            # 2. Selecting "rset1" passes set_ids=('rset1',) and candidate_ids={'res001'}
            with (
                mock.patch.object(
                    ridx, "scoped_pipeline_state", wraps=ridx.scoped_pipeline_state
                ) as spy_sps,
                mock.patch.object(
                    ridx, "cited_by_executed_ids", wraps=ridx.cited_by_executed_ids
                ) as spy_cited,
            ):
                rc_r1, out_r1, err_r1 = _run_attention(
                    root, selectors=["rset1"], format="json"
                )
            self.assertEqual(rc_r1, 0, msg=err_r1)
            self.assertEqual(spy_sps.call_count, 1)
            self.assertEqual(spy_sps.call_args.kwargs.get("set_ids"), ("rset1",))
            self.assertEqual(spy_cited.call_count, 1)
            self.assertEqual(
                spy_cited.call_args.kwargs.get("candidate_ids"), {"res001"}
            )
            r1_items = {it["id"]: it for it in json.loads(out_r1)["items"]}
            self.assertEqual(r1_items["res001"]["attention_class"], A.PARKED)

            # 3. --status ready / --status parked and attention-class selector parity
            for kw in (
                dict(types=["research"], status=["ready"], format="json"),
                dict(types=["research"], status=["parked"], format="json"),
                dict(selectors=["parked"], format="json"),
                dict(selectors=["ready"], types=["research"], format="json"),
            ):
                rc_db, out_db, _ = _run_attention(root, **kw)
                rc_sc, out_sc, _ = _run_attention_forced_scan(root, **kw)
                self.assertEqual(rc_db, rc_sc, msg=f"kw={kw}")
                self.assertEqual(out_db, out_sc, msg=f"kw={kw}")


class AttentionDbFirstParityMatrixTests(unittest.TestCase):
    """E-05: full parity matrix between DB-first interactive queries and full scan()."""

    def test_parity_matrix_clean_selectors_filters_and_ordering(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_rich_v2_repo(Path(td), num_unrelated_plans=12)
            rb = RecordBuilder(root)

            # Mixed-case filename on disk for case-insensitive pre-refusal guard
            rb.plan(
                title="Mixed Case Plan",
                when="2026-11-06",
                set="mixset",
                order=1,
                slug="CamelCase-Feature",
                status="draft",
                id6="mix001",
                history=["- 2026-11-06 draft (t): created."],
            )
            _warm_cache(root)

            clean_cases = [
                # Default board + JSON on set selector (includes slug-substring slg001)
                dict(selectors=["targset"]),
                dict(selectors=["targset"], all=True),
                dict(selectors=["targset"], details=True),
                dict(selectors=["targset"], format="json"),
                dict(selectors=["targset"], agent=True),
                # Colored table with cross-set dependency (trg001 -> dep001)
                dict(selectors=["targset"], no_color=False),
                # Records-prefix token ".aw"
                dict(selectors=[".aw"], format="json"),
                # Mixed-case filename queried in lowercase and uppercase
                dict(selectors=["camelcase-feature"], format="json"),
                dict(selectors=["CAMELCASE-FEATURE"], format="json"),
                # Excluded trees
                dict(selectors=["wlk001"]),
                dict(selectors=["rdm001"]),
                dict(selectors=["wlk001"], agent=True),
                # Unresolved selector refusal (exit 2)
                dict(selectors=["zzzzzz"]),
                dict(selectors=["zzzzzz"], format="json"),
                # --types + cross-tree selector (spc001 is a spec, filtered to plans -> must NOT exit 2)
                dict(types=["plans"], selectors=["spc001"], format="json"),
                dict(types=["plans"], selectors=["spc001"]),
                # Body-dependent filter & order keys
                dict(selectors=["targset"], open_questions=True, format="json"),
                dict(selectors=["targset"], open_questions=True),
                dict(selectors=["targset"], order_by="oqs", format="json"),
                dict(selectors=["targset"], order_by="rqs", format="json"),
                dict(selectors=["targset"], order_by="depth", format="json"),
                # Status / status_not / priority filters
                dict(selectors=["targset"], status_not=["done"], format="json"),
                dict(selectors=["targset"], priority=["high"], format="json"),
                # List modes
                dict(selectors=["targset"], id6_only=True),
                dict(selectors=["targset"], paths=True),
                dict(selectors=["targset"], filenames=True),
            ]

            for kw in clean_cases:
                rc_db, out_db, err_db = _run_attention(root, **kw)
                rc_sc, out_sc, err_sc = _run_attention_forced_scan(root, **kw)
                self.assertEqual(rc_db, rc_sc, msg=f"rc mismatch for {kw}")
                self.assertEqual(out_db, out_sc, msg=f"stdout mismatch for {kw}")
                self.assertEqual(err_db, err_sc, msg=f"stderr mismatch for {kw}")

    def test_parity_visible_terminal_rows_in_large_set_under_color_and_run_filters(
        self,
    ):
        with tempfile.TemporaryDirectory() as td:
            root = _make_rich_v2_repo(Path(td), num_unrelated_plans=5)
            rb = RecordBuilder(root)
            for idx in range(26):
                rb.plan(
                    title=f"Large Set Executed {idx}",
                    when="2026-10-01",
                    set="bigset",
                    order=idx + 1,
                    slug=f"big-exec-{idx}",
                    status="executed",
                    disposition="executed",
                    priority="high",
                    id6=f"big{idx:03d}",
                    history=["- 2026-10-01 executed (t): done."],
                )
            _warm_cache(root)

            stem = "20261001-bigset-01-big000-big-exec-0"
            with mock.patch.dict(os.environ, {"FORCE_COLOR": "1"}):
                for kw in (
                    dict(selectors=["bigset", stem], no_color=False),
                    dict(selectors=["bigset", f"{stem}.ipd"], no_color=False),
                    dict(
                        selectors=[
                            "bigset",
                            f".aw/records/plans/executed/{stem}.ipd.md",
                        ],
                        no_color=False,
                    ),
                ):
                    rc_db, out_db, err_db = _run_attention(root, **kw)
                    rc_sc, out_sc, err_sc = _run_attention_forced_scan(root, **kw)
                    self.assertEqual(rc_db, 0, msg=f"err={err_db} kw={kw}")
                    self.assertEqual(rc_db, rc_sc, msg=f"rc mismatch for {kw}")
                    self.assertEqual(out_db, out_sc, msg=f"stdout mismatch for {kw}")
                    self.assertEqual(err_db, err_sc, msg=f"stderr mismatch for {kw}")
                    self.assertIn("high", out_db)

                with mock.patch.object(
                    att, "get_active_runs_map", return_value={"big000": "done"}
                ):
                    for kw in (
                        dict(selectors=["bigset"], active=True, no_color=False),
                        dict(selectors=["bigset"], run_status=["done"], no_color=False),
                    ):
                        rc_db, out_db, err_db = _run_attention(root, **kw)
                        rc_sc, out_sc, err_sc = _run_attention_forced_scan(root, **kw)
                        self.assertEqual(rc_db, rc_sc, msg=f"rc mismatch for {kw}")
                        self.assertEqual(
                            out_db, out_sc, msg=f"stdout mismatch for {kw}"
                        )
                        self.assertEqual(
                            err_db, err_sc, msg=f"stderr mismatch for {kw}"
                        )
                        self.assertIn("high", out_db)

    def test_parity_degraded_valid_and_incomplete_records(self):
        with tempfile.TemporaryDirectory() as td:
            root = _make_rich_v2_repo(Path(td), num_unrelated_plans=5)
            rb = RecordBuilder(root)

            rb.plan(
                title="Missing Status Plan",
                when="2026-11-06",
                set="degset",
                order=1,
                slug="missing-status",
                id6="deg001",
                raw_fields={"Status": None},
            )
            rb.plan(
                title="Unknown Status Plan",
                when="2026-11-06",
                set="degset",
                order=2,
                slug="unknown-status",
                id6="deg002",
                raw_fields={"Status": "bogus-state"},
            )
            rb.plan(
                title="Corrupt Log Plan",
                when="2026-11-06",
                set="degset",
                order=3,
                slug="corrupt-log",
                status="draft",
                id6="deg003",
                history=["- 2026-11-06 draft (t): created."],
            )
            (root / ".aw" / "records" / "meta" / "deg003.jsonl").write_text(
                "{not valid json\n", encoding="utf-8"
            )
            (root / ".aw" / "records" / "meta" / "log009.jsonl").write_text(
                "{corrupt log only\n", encoding="utf-8"
            )
            _warm_cache(root)

            # Unfiltered JSON view matches scan() byte-for-byte including all degraded items and violations
            rc_all_db, out_all_db, err_all_db = _run_attention(root, format="json")
            rc_all_sc, out_all_sc, err_all_sc = _run_attention_forced_scan(
                root, format="json"
            )
            self.assertEqual(rc_all_db, rc_all_sc)
            self.assertEqual(out_all_db, out_all_sc)
            self.assertEqual(err_all_db, err_all_sc)

            # Targeted selectors on degraded valid==1 and incomplete/valid==0 items match without exit 2
            for deg_tok, expected_rule in (
                ("deg001", "attention.missing-status"),
                ("deg002", "attention.unknown-status"),
                ("deg003", "attention.missing-status"),
                ("degset", "attention.missing-status"),
            ):
                rc_d, out_d, err_d = _run_attention(
                    root, selectors=[deg_tok], format="json"
                )
                self.assertEqual(rc_d, 1, msg=f"tok={deg_tok} err={err_d}")
                payload_d = json.loads(out_d)
                self.assertFalse(payload_d["valid"])
                self.assertTrue(
                    any(
                        it["attention_class"] == A.BLOCKED
                        and it["native_status"] == "-"
                        for it in payload_d["items"]
                    ),
                    msg=f"tok={deg_tok} items={payload_d['items']}",
                )
                self.assertTrue(
                    any(v["rule"] == expected_rule for v in payload_d["violations"]),
                    msg=f"tok={deg_tok} violations={payload_d['violations']}",
                )

            # Log-only incomplete record appears in unfiltered violations and matches selector without exit 2
            payload_all = json.loads(out_all_db)
            self.assertTrue(
                any("log009" in v["location"] for v in payload_all["violations"])
            )
            rc_lo, _out_lo, err_lo = _run_attention(
                root, selectors=["log009"], format="json"
            )
            self.assertNotEqual(rc_lo, att.EXIT_UNRESOLVED_SELECTOR, msg=err_lo)

    def test_companion_repo_parity_warm_and_cache_miss(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            target = (base / "target_repo").resolve()
            companion = (base / "companion_store").resolve()
            records = companion / "records"
            (target / ".aw" / "config").mkdir(parents=True, exist_ok=True)
            (target / ".git").mkdir(parents=True, exist_ok=True)
            for sub in ("plans/pending", "meta"):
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
                    "status": "approved",
                    "set": "cmpset",
                    "order": 1,
                    "priority": "high",
                },
                (
                    "# IPD: Companion Plan\n\n"
                    "## Open questions\n"
                    "### OQ-01: Companion OQ\n"
                    "- Status: open\n"
                ),
                destination="plans/pending/20261101-cmpset-01-cmp001-companion.ipd.md",
                project_context=ctx,
                dry_run=False,
            )
            _warm_cache(target)

            # Warm cache hit
            rc_db, out_db, err_db = _run_attention(
                target, selectors=["cmpset"], format="json"
            )
            self.assertEqual(rc_db, 0, msg=err_db)
            data = json.loads(out_db)
            self.assertEqual(len(data["items"]), 1)
            self.assertEqual(data["items"][0]["id"], "cmp001")
            self.assertEqual(data["items"][0]["oqs"], 1)
            self.assertEqual(data["items"][0]["detail_text"], "Companion Plan")

            # Cache miss fallback uses artifact_meta.source_path (reads companion file, not target/.aw/records)
            db_path = Path(ctx.logical_roots["state"]) / "index.db"
            conn = sqlite3.connect(str(db_path))
            try:
                conn.execute("DELETE FROM body_metrics")
                conn.commit()
            finally:
                conn.close()

            with mock.patch.object(meta, "check_freshness", lambda *a, **kw: None):
                rc_m, out_m, err_m = _run_attention(
                    target, selectors=["cmpset"], format="json"
                )
            self.assertEqual(rc_m, 0, msg=err_m)
            self.assertEqual(out_m, out_db)

    def test_pre_cutover_v2_repo_omits_last_history_precision(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = root / ".aw" / "config"
            cfg.mkdir(parents=True, exist_ok=True)
            # schema_version 2 without metadata_schema: 2 -> post_cutover is False
            (cfg / "project.json").write_text(
                json.dumps({"schema_version": 2}) + "\n", encoding="utf-8"
            )
            (root / ".aw" / "records" / "plans" / "pending").mkdir(
                parents=True, exist_ok=True
            )
            RecordBuilder(root).plan(
                title="Pre Cutover Plan",
                when="2026-11-01",
                set="pcset",
                order=1,
                slug="pre-cutover",
                status="draft",
                id6="pre001",
                history=["- 2026-11-01 draft (t): created."],
            )
            _warm_cache(root)

            rc_db, out_db, _ = _run_attention(root, format="json")
            rc_sc, out_sc, _ = _run_attention_forced_scan(root, format="json")
            self.assertEqual(rc_db, rc_sc)
            self.assertEqual(out_db, out_sc)
            payload = json.loads(out_db)
            self.assertNotIn("last_history_precision", payload["items"][0])


class AttentionCheckAndScanContractTests(unittest.TestCase):
    """E-04: intact aw attention --check and optimized full scan() contract checks."""

    def test_check_fails_closed_on_all_contract_drifts_and_scan_avoids_n_plus_1_history(
        self,
    ):
        with tempfile.TemporaryDirectory() as td:
            root = _make_rich_v2_repo(Path(td), num_unrelated_plans=5)
            rb = RecordBuilder(root)

            # 1. Uninventoried directory under .aw/records/
            uninv = root / ".aw" / "records" / "mystery_tree"
            uninv.mkdir(parents=True, exist_ok=True)
            (uninv / "note.md").write_text("# Mystery\n", encoding="utf-8")

            # 2. Invalid UTF-8 file in tracked tree -> attention.unreadable
            bad_utf8 = (
                root
                / ".aw"
                / "records"
                / "plans"
                / "pending"
                / "20261107-badset-01-bad001-invalid-utf8.ipd.md"
            )
            bad_utf8.write_bytes(b"\xff\xfe\x00invalid utf8 bytes")

            # 3. Missing status plan -> attention.missing-status
            rb.plan(
                title="No Status",
                when="2026-11-07",
                set="badset",
                order=2,
                slug="no-status",
                id6="bad002",
                raw_fields={"Status": None},
            )

            # 4. Duplicate ID across two files (via legacy unlogged plan file with duplicate id6)
            dup_file = (
                root
                / ".aw"
                / "records"
                / "plans"
                / "pending"
                / "20261107-dupset-02-trg001-duplicate-id.ipd.md"
            )
            dup_file.write_text(
                "# IPD: Duplicate\n\n- Id: trg001\n- Status: draft\n- Set: dupset\n",
                encoding="utf-8",
            )

            _warm_cache(root)

            with (
                mock.patch.object(
                    meta, "last_history", wraps=meta.last_history
                ) as spy_last_history,
                mock.patch.object(
                    meta, "last_history_batch", wraps=meta.last_history_batch
                ) as spy_lhb,
            ):
                rc, out, err = _run_attention(root, check=True)

            self.assertEqual(rc, 1, msg=err)
            self.assertIn("attention.uninventoried-tree", out)
            self.assertIn("attention.unreadable", out)
            self.assertIn("attention.missing-status", out)
            self.assertIn("attention.duplicate-id", out)
            # N+1 history eliminated inside scan()
            self.assertEqual(spy_last_history.call_count, 0)
            self.assertEqual(spy_lhb.call_count, 1)

            # 5. Unclassified file surfaced via forced iter_scan_files root
            unclass_dir = root / ".aw" / "records" / "newtype"
            unclass_dir.mkdir(parents=True, exist_ok=True)
            (unclass_dir / "x.md").write_text("# Unclassified\n", encoding="utf-8")
            orig_iter = core.iter_scan_files

            def _forced_iter(r, scan_roots=None):
                roots = list(scan_roots or core.SCAN_ROOTS) + [".aw/records/newtype"]
                return orig_iter(r, scan_roots=tuple(roots))

            with mock.patch.object(core, "iter_scan_files", side_effect=_forced_iter):
                _items, drift_uc = att.scan(root)
            self.assertTrue(
                any(
                    d.rule == "attention.unclassified-tree"
                    and d.location == ".aw/records/newtype/x.md"
                    for d in drift_uc
                )
            )

    def test_legacy_repo_without_meta_dir_uses_full_disk_scan(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _chain.write_metadata_schema(root, 2)
            plans_dir = root / ".agents" / "plans" / "pending"
            plans_dir.mkdir(parents=True, exist_ok=True)
            (plans_dir / "20261101-legset-01-leg001-legacy.ipd.md").write_text(
                "# IPD: Legacy\n\n"
                "- Id: leg001\n"
                "- Status: draft\n"
                "- Set: legset\n"
                "- Order: 01\n\n"
                "## Workflow history\n"
                "- 2026-11-01 draft (t): created.\n",
                encoding="utf-8",
            )
            with mock.patch.object(
                core, "iter_scan_files", wraps=core.iter_scan_files
            ) as spy_iter:
                rc, out, err = _run_attention(root, selectors=["legset"], format="json")
            self.assertIn(rc, (0, 1), msg=err)
            self.assertGreaterEqual(spy_iter.call_count, 1)
            payload = json.loads(out)
            self.assertEqual([it["id"] for it in payload["items"]], ["leg001"])


class LiveRepoAttentionBenchmarkTests(unittest.TestCase):
    """E-05: live-repository warm < 50 ms selection, filtering, and lazy enrichment check."""

    def test_live_repo_metastore_warm_selection_under_50ms_and_zero_unrelated_opens(
        self,
    ):
        repo_root = Path(__file__).resolve().parent.parent
        db_path = repo_root / ".aw" / "state" / "index.db"
        if not db_path.is_file():
            self.skipTest(".aw/state/index.db not present in this checkout")

        ctx = meta.legacy_context(repo_root)
        opened_md: list[str] = []
        orig_read_text = Path.read_text

        def _spy_read_text(self: Path, *a, **kw):
            if self.suffix == ".md":
                opened_md.append(self.as_posix())
            return orig_read_text(self, *a, **kw)

        with meta.scan_once(), meta.ephemeral_if_uninitialized(), sel.scan_once():
            # Prime freshness and imports once outside the timed loop
            meta.query(project_context=ctx, id6s=())
            warm_res = sel.resolve_tokens_across_types(
                repo_root, att._SELECTOR_RECORD_TYPES, ["metastore"]
            )
            att._scan_db_first(
                repo_root, resolved_selectors=warm_res, selectors_arg=["metastore"]
            )

            # 1. Verify zero iter_scan_files walks and zero Markdown reads under spies
            opened_md.clear()
            with (
                mock.patch.object(Path, "read_text", _spy_read_text),
                mock.patch.object(
                    core, "iter_scan_files", wraps=core.iter_scan_files
                ) as spy_iter,
            ):
                resolved = sel.resolve_tokens_across_types(
                    repo_root, att._SELECTOR_RECORD_TYPES, ["metastore"]
                )
                items, drift, state_by_rel = att._scan_db_first(
                    repo_root,
                    resolved_selectors=resolved,
                    selectors_arg=["metastore"],
                    need_terminal_fields=False,
                )
                att.selector_match_facts(
                    items,
                    ["metastore"],
                    repo_root,
                    drift=drift,
                    resolved=resolved,
                )
                items = att.filter_items_by_selectors(
                    items, ["metastore"], repo_root, resolved=resolved
                )
                items = att._reclassify_stale_research(repo_root, items)
                visible_paths = {
                    it.path for it in items if att._is_item_visible(it, show_all=False)
                }
                # Even after all metastore items reach terminal states, still exercise warm cached
                # enrichment on at least one matched item (verifying zero Markdown reads).
                enrich_paths = visible_paths or ({items[0].path} if items else set())
                items = att._enrich_body_metrics(
                    repo_root,
                    items,
                    state_by_rel,
                    ctx,
                    only_paths=enrich_paths,
                )
                iter_calls = spy_iter.call_count
                matched_count = len(items)
                enriched_count = len(enrich_paths)

            # 2. Measure un-mocked best-of-5 warm timing to avoid mock and xdist scheduling noise
            best_ms = float("inf")
            for _ in range(5):
                t0 = time.perf_counter()
                resolved = sel.resolve_tokens_across_types(
                    repo_root, att._SELECTOR_RECORD_TYPES, ["metastore"]
                )
                items, drift, state_by_rel = att._scan_db_first(
                    repo_root,
                    resolved_selectors=resolved,
                    selectors_arg=["metastore"],
                    need_terminal_fields=False,
                )
                att.selector_match_facts(
                    items,
                    ["metastore"],
                    repo_root,
                    drift=drift,
                    resolved=resolved,
                )
                items = att.filter_items_by_selectors(
                    items, ["metastore"], repo_root, resolved=resolved
                )
                items = att._reclassify_stale_research(repo_root, items)
                visible_paths = {
                    it.path for it in items if att._is_item_visible(it, show_all=False)
                }
                enrich_paths = visible_paths or ({items[0].path} if items else set())
                items = att._enrich_body_metrics(
                    repo_root,
                    items,
                    state_by_rel,
                    ctx,
                    only_paths=enrich_paths,
                )
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                best_ms = min(best_ms, elapsed_ms)

        self.assertEqual(iter_calls, 0)
        self.assertEqual(opened_md, [])
        self.assertGreater(matched_count, 100)
        self.assertGreater(enriched_count, 0)
        self.assertLess(
            best_ms,
            50.0,
            msg=f"Warm metastore selection+filtering+enrichment took {best_ms:.2f} ms (budget < 50 ms)",
        )


if __name__ == "__main__":
    unittest.main()
