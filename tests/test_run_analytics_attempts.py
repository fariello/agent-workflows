"""Behavioral tests for agent_workflows.run_analytics_attempts."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest

from agent_workflows import run_analytics_attempts as raa
from agent_workflows import run_analytics_statistics as stats_mod

pytestmark = pytest.mark.core


class AttemptsPathAndLoadTests(unittest.TestCase):
    """Pin attempts_path resolution and load_attempt_rows JSONL parsing."""

    def test_attempts_path_prefers_latest_and_falls_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report_dir = Path(tmp)
            with mock.patch(
                "agent_workflows.run_analytics_report.resolve_report_dir",
                return_value=report_dir,
            ):
                # Without latest/attempts.jsonl, falls back to report_dir/attempts.jsonl.
                self.assertEqual(
                    raa.attempts_path(report_dir),
                    report_dir / "attempts.jsonl",
                )

                # Once latest/attempts.jsonl exists, prefers it.
                latest_file = report_dir / "latest" / "attempts.jsonl"
                latest_file.parent.mkdir(parents=True)
                latest_file.write_text("", encoding="utf-8")
                self.assertEqual(raa.attempts_path(report_dir), latest_file)

    def test_load_attempt_rows_missing_file_returns_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report_dir = Path(tmp)
            with mock.patch(
                "agent_workflows.run_analytics_report.resolve_report_dir",
                return_value=report_dir,
            ):
                rows, info = raa.load_attempt_rows(report_dir)
                self.assertEqual(rows, [])
                self.assertEqual(info, {})

    def test_load_attempt_rows_parses_header_and_rows_skipping_bad_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report_dir = Path(tmp)
            target = report_dir / "attempts.jsonl"
            lines = [
                "{not valid json",
                "",
                json.dumps([1, 2, 3]),
                json.dumps("bare-string"),
                json.dumps(42),
                json.dumps({"record": "unknown", "ignored": True}),
                json.dumps(
                    {
                        "record": "header",
                        "schema": "aw.attempts/v1",
                        "info": {"runs": 3, "generated_at": "2026-12-06"},
                    }
                ),
                json.dumps(
                    {"record": "row", "id6": "aaa11-bbb22", "role": "main", "steps": 4}
                ),
                json.dumps(
                    {
                        "record": "row",
                        "id6": "ccc33-ddd44",
                        "role": "verifier",
                        "steps": 2,
                    }
                ),
            ]
            target.write_text("\n".join(lines) + "\n", encoding="utf-8")

            with mock.patch(
                "agent_workflows.run_analytics_report.resolve_report_dir",
                return_value=report_dir,
            ):
                rows, info = raa.load_attempt_rows(report_dir)

            self.assertEqual(
                info,
                {
                    "runs": 3,
                    "generated_at": "2026-12-06",
                    "schema": "aw.attempts/v1",
                },
            )
            self.assertEqual(len(rows), 2)
            self.assertEqual([r["id6"] for r in rows], ["aaa11-bbb22", "ccc33-ddd44"])


class AttemptQueryParsingTests(unittest.TestCase):
    """Pin parse_attempt_filters, parse_attempt_group, parse_attempt_metrics, and parse_attempt_stat."""

    def test_parse_attempt_filters_valid_and_errors(self) -> None:
        self.assertEqual(raa.parse_attempt_filters(None), {})
        self.assertEqual(raa.parse_attempt_filters([]), {})
        self.assertEqual(
            raa.parse_attempt_filters([" role = main ", "label=a=b"]),
            {"role": "main", "label": "a=b"},
        )

        with self.assertRaisesRegex(raa.AttemptQueryError, "name=value"):
            raa.parse_attempt_filters(["role"])
        with self.assertRaisesRegex(raa.AttemptQueryError, "unknown filter field"):
            raa.parse_attempt_filters(["bogus_field=1"])
        with self.assertRaisesRegex(raa.AttemptQueryError, "given twice"):
            raa.parse_attempt_filters(["role=main", "role=verifier"])

    def test_parse_attempt_group_valid_deduped_and_errors(self) -> None:
        self.assertEqual(raa.parse_attempt_group(None), ())
        self.assertEqual(
            raa.parse_attempt_group(" phase , model, , phase "),
            ("phase", "model"),
        )
        self.assertEqual(
            raa.parse_attempt_group(["host,model", "model,action"]),
            ("host", "model", "action"),
        )
        # Filter-only unbounded field `run` must be rejected as a grouping field.
        with self.assertRaisesRegex(raa.AttemptQueryError, "unknown grouping field"):
            raa.parse_attempt_group("run")
        with self.assertRaisesRegex(raa.AttemptQueryError, "unknown grouping field"):
            raa.parse_attempt_group("not_a_field")

    def test_parse_attempt_metrics_defaults_dedupe_and_errors(self) -> None:
        self.assertEqual(raa.parse_attempt_metrics(None), raa.DEFAULT_ATTEMPT_METRICS)
        self.assertEqual(raa.parse_attempt_metrics(""), raa.DEFAULT_ATTEMPT_METRICS)
        self.assertEqual(
            raa.parse_attempt_metrics(" , , "), raa.DEFAULT_ATTEMPT_METRICS
        )
        self.assertEqual(
            raa.parse_attempt_metrics(" cost , steps, cost "),
            ("cost", "steps"),
        )
        with self.assertRaisesRegex(raa.AttemptQueryError, "unknown attempt metric"):
            raa.parse_attempt_metrics("cost,nonexistent_metric")

    def test_parse_attempt_stat_defaults_and_errors(self) -> None:
        self.assertEqual(raa.parse_attempt_stat(None), "median")
        self.assertEqual(raa.parse_attempt_stat(""), "median")
        self.assertEqual(raa.parse_attempt_stat(" p90 "), "p90")
        with self.assertRaisesRegex(raa.AttemptQueryError, "unknown attempt stat"):
            raa.parse_attempt_stat("stddev")


class SummarizeGroupTests(unittest.TestCase):
    """Pin summarize_group refusal threshold, bool rejection, shares, and coverage tallies."""

    def test_below_minimum_sample_size_refuses_distribution_but_keeps_count_and_sum(
        self,
    ) -> None:
        minimum = stats_mod.MINIMUM_SAMPLE_SIZE
        members = [
            {
                "steps": i + 1,
                "cost": 0.12345,
                "cost_input": 0.10,
                "cost_cache_read": 0.01,
                "cost_output": 0.01,
                "cost_reasoning": 0.00345,
                "total_tokens": 100,
                "input": 50,
                "cache_read": 20,
                "cache_write": 10,
                "output": 15,
                "reasoning": 5,
                "model_source": "log",
            }
            for i in range(minimum - 1)
        ]

        # Distribution stat is withheld when n < MINIMUM_SAMPLE_SIZE.
        med = raa.summarize_group(members, ("steps", "cost"), "median")
        self.assertEqual(med["n"], minimum - 1)
        self.assertIsNone(med["steps"])
        self.assertIsNone(med["cost"])
        self.assertIn(f"below minimum n={minimum}", med["refused"])
        self.assertIn("steps", med["refused"])
        self.assertIn("cost", med["refused"])

        # count and sum are always reported at any n with no refusal.
        cnt = raa.summarize_group(members, ("steps", "cost"), "count")
        self.assertNotIn("refused", cnt)
        self.assertEqual(cnt["steps"], minimum - 1)
        self.assertEqual(cnt["cost"], float(minimum - 1))

        total = raa.summarize_group(members, ("steps", "cost"), "sum")
        self.assertNotIn("refused", total)
        expected_steps = sum(range(1, minimum))
        self.assertEqual(total["steps"], expected_steps)
        self.assertEqual(total["cost"], round(0.12345 * (minimum - 1), 4))

    def test_at_minimum_sample_size_computes_distribution_and_shares(self) -> None:
        minimum = stats_mod.MINIMUM_SAMPLE_SIZE
        members = [
            {
                "steps": i + 1,
                "cost": 0.20,
                "cost_input": 0.10,
                "cost_cache_read": 0.02,
                "cost_output": 0.06,
                "cost_reasoning": 0.02,
                "total_tokens": 200,
                "input": 100,
                "cache_read": 40,
                "cache_write": 20,
                "output": 30,
                "reasoning": 10,
                "model_source": "session" if i < 10 else "none",
            }
            for i in range(minimum)
        ]

        summary = raa.summarize_group(members, ("steps", "cost"), "median")
        self.assertNotIn("refused", summary)
        self.assertEqual(summary["n"], minimum)
        self.assertEqual(summary["steps"], 6.5)
        self.assertEqual(summary["cost"], 0.2)
        self.assertEqual(
            summary["token_share"],
            {
                "input": 0.5,
                "cache_read": 0.2,
                "cache_write": 0.1,
                "output": 0.15,
                "reasoning": 0.05,
            },
        )
        self.assertEqual(
            summary["cost_share"],
            {
                "input": 0.5,
                "cache_read": 0.1,
                "output": 0.3,
                "reasoning": 0.1,
            },
        )
        self.assertEqual(summary["with_cost"], minimum)
        self.assertEqual(summary["with_model"], 10)
        self.assertNotIn("with_value", summary)

    def test_bool_and_non_numeric_values_rejected_and_coverage_recorded(self) -> None:
        members = [
            {
                "steps": True,  # bool must be rejected even though isinstance(True, int)
                "cost": False,
                "total_tokens": True,
                "model_source": "unrecorded",
            },
            {
                "steps": "5",
                "cost": None,
                "total_tokens": 0,
                "model_source": "",
            },
            {
                "steps": 10,
                "cost": 1.25,
                "cost_input": None,  # excluded from cost_share denominator
                "total_tokens": 0,
                "model_source": "explicit",
            },
        ]

        summary = raa.summarize_group(members, ("steps", "cost"), "sum")
        self.assertEqual(summary["steps"], 10)
        self.assertEqual(summary["cost"], 1.25)
        self.assertEqual(summary["with_value"], {"steps": 1, "cost": 1})
        self.assertEqual(summary["with_cost"], 1)
        self.assertEqual(summary["with_model"], 1)
        self.assertNotIn("token_share", summary)
        self.assertNotIn("cost_share", summary)


class ViewsTests(unittest.TestCase):
    """Pin view_attempts, view_tools, and view_experiment filtering and aggregation."""

    def test_view_attempts_default_main_role_and_overrides(self) -> None:
        rows = [
            {
                "role": "main",
                "phase": "execute",
                "model": "m1",
                "steps": 5,
                "review_step": "",
                "review_checks": [],
            },
            {
                "role": "verifier",
                "phase": "verifier",
                "model": "m1",
                "steps": 3,
                "review_step": "audit",
                "review_checks": ["lint", "tests"],
            },
            {
                "role": "corrective",
                "phase": "execute",
                "model": "m2",
                "steps": 2,
                "review_step": None,
                "review_checks": ["LINT"],
            },
        ]

        # Default keeps only MAIN_ROLE.
        out_default, meta_default = raa.view_attempts(
            rows,
            filters={},
            group_by=(),
            metrics=("steps",),
            stat="sum",
        )
        self.assertEqual(meta_default, {"selected": 1})
        self.assertEqual(out_default[0]["group"], "all")
        self.assertEqual(out_default[0]["steps"], 5)

        # Filtering by role overrides MAIN_ROLE default.
        out_role, meta_role = raa.view_attempts(
            rows,
            filters={"role": "verifier"},
            group_by=(),
            metrics=("steps",),
            stat="sum",
        )
        self.assertEqual(meta_role, {"selected": 1})
        self.assertEqual(out_role[0]["steps"], 3)

        # Filtering by phase overrides MAIN_ROLE default and reaches corrective row too.
        out_phase, meta_phase = raa.view_attempts(
            rows,
            filters={"phase": "execute"},
            group_by=("model",),
            metrics=("steps",),
            stat="sum",
        )
        self.assertEqual(meta_phase, {"selected": 2, "groups": 2})
        by_model = {r["model"]: r["steps"] for r in out_phase}
        self.assertEqual(by_model, {"m1": 5, "m2": 2})

        # Grouping by review_step includes non-main rows and skips rows with empty review_step.
        out_step, meta_step = raa.view_attempts(
            rows,
            filters={},
            group_by=("review_step",),
            metrics=("steps",),
            stat="sum",
        )
        self.assertEqual(meta_step, {"selected": 1, "groups": 1})
        self.assertEqual(out_step[0]["review_step"], "audit")
        self.assertEqual(out_step[0]["steps"], 3)

        # Case-insensitive list filter match on review_checks.
        out_checks, meta_checks = raa.view_attempts(
            rows,
            filters={"review_checks": "lint"},
            group_by=(),
            metrics=("steps",),
            stat="sum",
        )
        self.assertEqual(meta_checks, {"selected": 2})
        self.assertEqual(out_checks[0]["steps"], 5)

    def test_view_tools_truncation_and_zero_bytes_share(self) -> None:
        rows = [
            {
                "role": "main",
                "tools": {"read": 6, "bash": 2, "edit": 2},
                "tool_bytes": {"read": 300, "bash": 100, "edit": 100},
                "families": {"git": 4, "pytest": 2, "grep": 1},
                "read_counts": {"a.py": 5, "b.py": 3, "c.py": 1},
            },
            {
                "role": "main",
                "tools": {"read": 4, "bash": 2},
                "tool_bytes": {"read": 500},
                "families": {"git": 1, "pytest": 4},
                "read_counts": {"b.py": 4},
            },
            # Non-main row excluded by default.
            {
                "role": "verifier",
                "tools": {"read": 999},
                "tool_bytes": {"read": 99999},
                "families": {"other": 99},
                "read_counts": {"z.py": 99},
            },
        ]

        out, payload = raa.view_tools(rows, filters={}, top=2)
        self.assertEqual(
            payload,
            {
                "selected": 2,
                "tool_names": 3,
                "command_families": 3,
                "files_read_distinct": 3,
                "tool_output_bytes_total": 1000,
                "top_per_section": 2,
            },
        )
        tool_rows = [r for r in out if r["section"] == "tool"]
        self.assertEqual([r["name"] for r in tool_rows], ["read", "bash"])
        self.assertEqual(tool_rows[0]["calls"], 10)
        self.assertEqual(tool_rows[0]["attempts_using"], 2)
        self.assertEqual(tool_rows[0]["median_calls_per_using_attempt"], 5)
        self.assertEqual(tool_rows[0]["output_bytes"], 800)
        self.assertEqual(tool_rows[0]["output_bytes_share"], 0.8)

        cmd_rows = [r for r in out if r["section"] == "command"]
        self.assertEqual([r["name"] for r in cmd_rows], ["pytest", "git"])
        file_rows = [r for r in out if r["section"] == "file_read"]
        self.assertEqual([r["name"] for r in file_rows], ["b.py", "a.py"])

        # Zero output bytes produces output_bytes_share=None without division errors.
        zero_rows = [{"role": "main", "tools": {"read": 3}, "tool_bytes": {}}]
        zero_out, zero_payload = raa.view_tools(zero_rows, filters={}, top=5)
        self.assertEqual(zero_payload["tool_output_bytes_total"], 0)
        self.assertEqual(len(zero_out), 1)
        self.assertIsNone(zero_out[0]["output_bytes_share"])

    def test_view_experiment_folds_support_spend_skips_orphan_and_tallies_outcomes(
        self,
    ) -> None:
        rows = [
            # Item 1 (run-1, plan-a): two main attempts + verifier + corrective spend folded in.
            {
                "run": "run-1",
                "id6": "aaa11-bbb22",
                "role": "main",
                "attempt": 1,
                "review_variant": "v1",
                "model": "m1",
                "cost": 1.0,
                "total_tokens": 1000,
                "steps": 5,
                "wall": 10.0,
                "redo_total": 1,
                "disposition": "fail-gate",
                "readiness": "needs-rework",
            },
            {
                "run": "run-1",
                "id6": "aaa11-bbb22",
                "role": "main",
                "attempt": 2,
                "review_variant": "v1",
                "model": "m1",
                "cost": 0.5,
                "total_tokens": 500,
                "steps": 3,
                "wall": 8.0,
                "redo_total": 0,
                "disposition": "reviewed",
                "readiness": "go-pending-approval",
            },
            {
                "run": "run-1",
                "id6": "aaa11-bbb22",
                "role": "verifier",
                "attempt": 2,
                "review_variant": "v1",
                "model": "m1",
                "cost": 0.25,
                "total_tokens": 300,
                "steps": 2,
                "wall": 99.0,  # wall is summed over mains only
                "redo_total": 9,  # redos summed over mains only
            },
            {
                "run": "run-1",
                "id6": "aaa11-bbb22",
                "role": "corrective",
                "attempt": 2,
                "review_variant": "v1",
                "model": "m1",
                "cost": 0.25,
                "total_tokens": 200,
                "steps": 1,
                "wall": 50.0,
            },
            # Item 2 (run-2, plan-a): unpriced main row with missing disposition and readiness.
            {
                "run": "run-2",
                "id6": "aaa11-bbb22",
                "role": "main",
                "attempt": 1,
                "review_variant": "v1",
                "model": "m1",
                "cost": None,
                "total_tokens": 400,
                "steps": 4,
                "wall": 6.0,
                "redo_total": 0,
                "disposition": None,
                "readiness": "",
            },
            # Orphan item (run-3, plan-b): verifier only, no main row -> skipped.
            {
                "run": "run-3",
                "id6": "zzz99-yyy88",
                "role": "verifier",
                "attempt": 1,
                "review_variant": "v1",
                "model": "m1",
                "cost": 9.99,
                "total_tokens": 9999,
                "steps": 99,
            },
        ]

        out, meta = raa.view_experiment(rows, filters={}, group_by=())
        self.assertEqual(
            meta,
            {"grouped_by": ["id6", "review_variant", "model"], "items": 2},
        )
        self.assertEqual(len(out), 1)
        row = out[0]
        self.assertEqual(row["id6"], "aaa11-bbb22")
        self.assertEqual(row["items"], 2)
        self.assertEqual(row["attempts"], 3)
        self.assertEqual(row["with_cost"], 1)
        # Item 1 total folded cost = 1.0 + 0.5 + 0.25 + 0.25 = 2.0
        self.assertEqual(row["cost_median"], 2.0)
        self.assertEqual(row["cost_sum"], 2.0)
        # Item 1 tokens = 2000, Item 2 tokens = 400 -> median = 1200
        self.assertEqual(row["tokens_median"], 1200)
        # Item 1 steps = 5+3+2+1 = 11, Item 2 steps = 4 -> median = 7.5
        self.assertEqual(row["steps_median"], 7.5)
        # Item 1 wall (mains only) = 18.0, Item 2 wall = 6.0 -> median = 12
        self.assertEqual(row["wall_median"], 12)
        self.assertEqual(row["redos"], 1)
        # Outcome/readiness come from highest attempt main row for each item.
        self.assertEqual(row["outcome"], {"(none)": 1, "reviewed": 1})
        self.assertEqual(
            row["readiness"],
            {"(not recorded)": 1, "go-pending-approval": 1},
        )


if __name__ == "__main__":
    unittest.main()
